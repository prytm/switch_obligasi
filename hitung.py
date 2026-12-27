"""Semua rumus obligasi. Ubah aturan di sini saja."""
from calendar import monthrange
from datetime import date
from dateutil.relativedelta import relativedelta as rd

# pajak, safekeeping p.a., biaya, kelipatan, day count (1=actual, 0=30/360)
CCY = {"IDR": (0.10, 0.000111, 50000, 1_000_000, 1), "USD": (0, 0.000444, 10, 1000, 0),
       "AUD": (0, 0.00025, 10, 1000, 1), "USD KORP": (0, 0.00066, 15, 1000, 0)}
FBI = {("beli", True): .0075, ("beli", False): .01, ("jual", True): .0025, ("jual", False): .005}

def kupon_dates(p, settle):
    """(kupon terakhir, kupon terdekat)"""
    mat = p["Jatuh Tempo"]
    if p["Tipe"] == "RITEL":  # kupon bulanan
        prev = settle + rd(day=mat.day)
        if prev > settle:
            prev = settle - rd(months=1) + rd(day=mat.day)
        return prev, prev + rd(months=1)
    eom = mat.day == monthrange(mat.year, mat.month)[1]
    def at(k):
        d = mat - rd(months=6 * k)
        return d + rd(day=31) if eom else d
    k = 0
    while at(k) > settle:
        k += 1
    return at(k), at(k - 1)

def days360(a, b):
    d1 = min(a.day, 30)
    d2 = 30 if b.day == 31 and d1 == 30 else b.day
    return (b.year - a.year) * 360 + (b.month - a.month) * 30 + d2 - d1

def hitung(p, sisi, nominal, settle, fbi=None, perolehan=None):
    """sisi = 'beli' atau 'jual' (dari sudut nasabah)."""
    ritel = p["Tipe"] == "RITEL"
    tax, safe, fee, _, actual = CCY[p["Grup"]]
    freq = 12 if ritel else 2
    default = FBI[(sisi, ritel)]
    fbi = default if fbi is None else fbi
    prev, nxt = kupon_dates(p, settle)
    frac = ((settle - prev).days / (nxt - prev).days / freq
            if ritel or actual else days360(prev, settle) / 360)
    accrued = nominal * p["Kupon"] * frac
    pajak = safekeeping = gain = 0
    if sisi == "beli":
        harga = p["BUY (nasabah beli)"] + (fbi - default) * 100
        total = nominal * harga / 100 + accrued + fee
    else:
        harga = p["SELL (nasabah jual)"] + (default - fbi) * 100
        gain = nominal * (harga - (perolehan or harga)) / 100
        total = (nominal * harga / 100 + accrued - tax * (accrued + max(0, gain))
                 - nominal * safe * (settle - prev).days / 360 - fee)
        pajak = tax * (accrued + max(0, gain))
        safekeeping = nominal * safe * (settle - prev).days / 360
    safe_periode = 1 / freq if p["CCY"] == "IDR" else (nxt - prev).days / 360
    kupon_thn = (nominal * p["Kupon"] / freq * (1 - tax) - nominal * safe * safe_periode) * freq
    return dict(pokok=nominal * harga / 100, biaya=fee, pajak=pajak, safekeeping=safekeeping, gain=gain, harga=harga, accrued=accrued, total=total, kupon_thn=kupon_thn,
                terakhir=prev, terdekat=nxt, tempo=p["Jatuh Tempo"], fbi=fbi)

def top5(produk, lama, jual, nominal, settle, maks_tenor=3, include=True):
    hasil = []
    for p in produk:
        if (p["Produk"] == lama["Produk"] or p["CCY"] != lama["CCY"] or p["Jatuh Tempo"] <= settle
                or not p["BUY (nasabah beli)"] > 0 or p["Kupon"] <= lama["Kupon"]):
            continue
        b = hitung(p, "beli", nominal, settle)
        tambah = (p["Jatuh Tempo"] - lama["Jatuh Tempo"]).days / 365
        sisa = jual["total"] - b["total"]
        naik = b["kupon_thn"] - jual["kupon_thn"]
        lolos = sisa >= 0 if include else sisa + b["accrued"] >= 0
        if lolos and naik > 0 and tambah <= maks_tenor:
            hasil.append({"Produk": p["Produk"], "Kupon naik/thn": round(naik),
                          "Tambah tenor (thn)": round(tambah, 1),
                          "Sisa (+) / Nombok (-)": round(sisa), "Accrued": round(b["accrued"])})
    return sorted(hasil, key=lambda x: -x["Kupon naik/thn"])[:5]
