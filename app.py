from datetime import date
from dateutil.relativedelta import relativedelta as rd
import pandas as pd
import streamlit as st
from baca import gabung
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

def top5(produk, lama, jual, nominal, settle, maks_tenor=3, dengan_accrued=True):
    hasil = []
    for p in produk:
        if (p["Produk"] == lama["Produk"] or p["CCY"] != lama["CCY"] or p["Jatuh Tempo"] <= settle
                or not p["BUY (nasabah beli)"] > 0 or p["Kupon"] <= lama["Kupon"]):
            continue
        b = hitung(p, "beli", nominal, settle)
        tambah = (p["Jatuh Tempo"] - lama["Jatuh Tempo"]).days / 365
        kunci = "total" if dengan_accrued else "pokok"
        sisa = jual[kunci] - b[kunci]
        naik = b["kupon_thn"] - jual["kupon_thn"]
        lolos = sisa >= 0
        sisa = jual["total"] - b["total"]  # yang ditampilkan selalu dana bersih
        if lolos and naik > 0 and tambah <= maks_tenor:
            hasil.append({"Produk": p["Produk"], "Kupon naik/thn": round(naik),
                          "Tambah tenor (thn)": round(tambah, 1),
                          "Sisa (+) / Nombok (-)": round(sisa), "Accrued": round(b["accrued"])})
    return sorted(hasil, key=lambda x: -x["Kupon naik/thn"])[:5]


def sisa_jt(tempo, settle):
    return f"{(tempo - settle).days / 365:.1f} tahun".replace(".", ",")


def tampil(data, a, b, j, n, nominal, settle, uang, sim, kartu):
    rp = lambda v: uang(v, sim)
    aman = lambda t: t.replace("$", chr(92) + "$")
    tgl = lambda v: f"{v:%d %b %Y}"
    lama, baru = data[a], data[b]
    JB = [f"Jual - {a}", f"Beli - {b}"]
    tempo = baru["Jatuh Tempo"]
    tahun = (tempo - settle).days / 365

    def blok(judul, kolom, baris):
        with st.container(border=True):
            st.markdown(f"**{judul}**")
            st.table(pd.DataFrame([r[1:] for r in baris], columns=kolom, index=[r[0] for r in baris]))

    pakai_accrued = st.toggle("Include accrued interest", value=True, key="accrued_nasabah")
    acc_j, acc_b = (j["accrued"], n["accrued"]) if pakai_accrued else (0, 0)
    pajak_j = j["pajak"] - (0 if pakai_accrued else CCY[lama["Grup"]][0] * j["accrued"])
    biaya_j, biaya_b = pajak_j + j["safekeeping"] + j["biaya"], n["biaya"]
    bersih_j, bersih_b = j["pokok"] + acc_j - biaya_j, n["pokok"] + acc_b + biaya_b

    blok("Harga & jatuh tempo", JB, [("Harga (%)", f"{j['harga']:.2f}", f"{n['harga']:.2f}"),
                                     ("Jatuh tempo", tgl(lama["Jatuh Tempo"]), tgl(tempo)),
                                     ("Sisa jatuh tempo", sisa_jt(lama["Jatuh Tempo"], settle), sisa_jt(tempo, settle))])
    blok("Nominal", JB, [
        ("Nominal beli (pokok)", rp(nominal), rp(nominal)),
        ("Nominal sekarang", rp(j["pokok"]), rp(n["pokok"])),
        ("Accrued interest", rp(acc_j), rp(acc_b)),
        ("Biaya & lain (jual: dipotong, beli: ditambah)", rp(biaya_j), rp(biaya_b)),
        ("Nominal bersih (jual: diterima, beli: dibayar)", rp(bersih_j), rp(bersih_b))])
    blok("Kupon bersih", JB + ["Selisih"], [
        (t, rp(j["kupon_thn"] / k), rp(n["kupon_thn"] / k), rp((n["kupon_thn"] - j["kupon_thn"]) / k))
        for t, k in (("Per bulan", 12), ("Per 6 bulan", 2), ("Per tahun", 1))])

    step, freq = (1, 12) if baru["Tipe"] == "RITEL" else (6, 2)
    tanggal = sorted(t for t in (tempo - rd(months=step * k) for k in range(800)) if t > settle)
    per, N = round(n["kupon_thn"] / freq), len(tanggal)
    pilih = range(1, N + 1) if N <= 4 else [1, 2, 3, None, N]
    baris = [["..."] * 5 if i is None else
             [str(i), f"{baru['Kupon']:.3%}", tgl(tanggal[i - 1]), rp(per), rp(per * i)] for i in pilih]
    st.markdown(f"**Jadwal kupon {b}** · {tahun:.1f} tahun")
    st.dataframe(pd.DataFrame(baris, columns=["Periode", "Kupon", "Tanggal", "Jumlah kupon", "Akumulasi"]),
                 hide_index=True)

    total = per * N
    blok("Perhitungan sampai jatuh tempo", ["Nilai"], [
        ("Pengembalian pokok", rp(nominal)), ("Total kupon", rp(total)),
        ("Total kupon + pokok", rp(nominal + total)),
        ("Nominal penambahan (dari pokok)", f"{rp(total)} ({total / nominal:.2%})")])
    x, y = st.columns(2)
    kartu(x, "Sisa (+) / Nombok (-)", bersih_j - bersih_b)
    kartu(y, "Penambahan kupon per tahun", n["kupon_thn"] - j["kupon_thn"])
    y.caption(aman(f"Rata-rata per bulan: {rp((n['kupon_thn'] - j['kupon_thn']) / 12)}"))
    if not pakai_accrued:
        st.warning(aman(f"Accrued belum dihitung. Dengan accrued, sisa/nombok: {rp(j['total'] - n['total'])}."))
    pajak = CCY[baru["Grup"]][0] * max(0, nominal - n["pokok"])
    st.caption(aman(
        f"Indikatif, asumsi dipegang sampai jatuh tempo. Yang dibayar sekarang {rp(n['total'])}; dibanding angka itu, "
        f"tambahan bersih sekitar {rp(nominal + total - pajak - n['total'])} (perkiraan pajak diskon {rp(pajak)}). "
        f"{'Untung' if j['gain'] >= 0 else 'Rugi'} harga dari {a}: {rp(abs(j['gain']))}."))


st.set_page_config("Switching Obligasi", layout="centered", initial_sidebar_state="expanded")
st.title("Switching obligasi")
tab_switching, tab_nasabah = st.tabs(["Switching", "Untuk nasabah"])
with tab_switching:

    fb = st.file_uploader("PDF Nasabah Beli", type="pdf")
    fj = st.file_uploader("PDF Nasabah Jual", type="pdf")
    if not (fb and fj):
        st.info("Upload dua PDF harga dulu.")
        st.stop()
    try:
        info, data, masalah = gabung(fb, fj)
    except Exception as e:
        st.error(f"PDF tidak terbaca: {e}")
        st.stop()
    st.caption(f"Harga per {info['Transaksi']:%d %b %Y}, {len(data)} produk terbaca. Indikatif.")
    if info["Transaksi"] != date.today():
        st.warning("Harga ini bukan harga hari ini.")
    if masalah:
        st.warning(f"Cek manual, tidak terpakai: {', '.join(masalah)}")

    settle = st.date_input("Tanggal settlement", info["Settlement"])
    MATA = {"IDR": "Rp", "USD": "US$", "AUD": "A$"}

    def uang(x, simbol="Rp"):
        teks = f"{abs(x):,.0f}".replace(",", ".")
        return f"-{simbol}{teks}" if round(x) < 0 else f"{simbol}{teks}"

    def rapikan():
        angka = "".join(c for c in st.session_state.nom.split(",")[0] if c.isdigit())
        st.session_state.nom = uang(int(angka or 0), "")

    def tabel(judul, kolom, baris, gaya=None):
        """Satu blok = kotak bergaris + tabel Streamlit."""
        with st.container(border=True):
            st.markdown(f"**{judul}**")
            df = pd.DataFrame([r[1:] for r in baris], columns=kolom, index=[r[0] for r in baris])
            st.table(df.style.map(gaya, subset=["Selisih"]) if gaya else df)

    def kartu(kolom, judul, x):
        kotak = kolom.success if round(x) > 0 else kolom.error if round(x) < 0 else kolom.info
        nilai = uang(x, sim).replace("$", chr(92) + "$")
        kotak(f"{judul}\n\n### {nilai}")

    rek_accrued = st.sidebar.toggle("Rekomendasi: include accrued interest", value=True)
    atas = st.sidebar.container()  # pane kiri: jatem + rekomendasi
    opsi = [None] + [x / 10000 for x in range(10, 130, 5)]
    label = lambda x: "Default" if x is None else f"{x:.2%}"
    kiri, kanan = st.columns(2)
    a = kiri.selectbox("Jual", list(data))
    st.session_state.setdefault("beli", list(data)[1])
    b = kanan.selectbox("Beli", list(data), key="beli")
    sim = MATA[data[a]["CCY"]]
    st.session_state.setdefault("nom", "1.000.000.000")
    kiri.text_input(f"Nominal ({sim}), jual = beli", key="nom", on_change=rapikan)
    nominal = int("".join(c for c in st.session_state.nom if c.isdigit()) or 0)
    harga_beli = kanan.number_input("Harga beli (%) produk yang dijual", 0.0, value=100.0, step=0.01)
    fbi_jual = kiri.selectbox("FBI jual", opsi, format_func=label)
    fbi_beli = kanan.selectbox("FBI beli", opsi, format_func=label)

    persen = lambda v: f"{v:.2f}"
    rp = lambda v: uang(v, sim)
    tgl = lambda v: f"{v:%d %b %Y}"
    include = st.toggle("Perhitungan: include accrued interest", value=True)
    j_asli = hitung(data[a], "jual", nominal, settle, fbi_jual, harga_beli)
    n_asli = hitung(data[b], "beli", nominal, settle, fbi_beli)
    # exclude: semua hitungan pokok lawan pokok
    j, n = j_asli, n_asli
    if not include:
        j, n = ({**h, "accrued": 0, "total": h["pokok"]} for h in (j_asli, n_asli))

    with atas:
        st.subheader("Top 5 kandidat")
        tenor = st.number_input("Maks penambahan jatem (tahun)", 0.0, value=3.0)
        hasil = top5(list(data.values()), data[a], j_asli, nominal, settle, tenor, rek_accrued)
        if not hasil:
            st.write("Tidak ada kandidat. Coba longgarkan tenor.")
        if hasil:
            st.caption("Centang kotak di kiri baris: produk langsung masuk ke Beli di atas.")
            st.session_state.kandidat = [h["Produk"] for h in hasil]

            def pakai_kandidat():
                baris = st.session_state.top.selection.rows
                if baris:
                    st.session_state.beli = st.session_state.kandidat[baris[0]]
            df = pd.DataFrame(hasil)
            df["Sisa jatem"] = [sisa_jt(data[h["Produk"]]["Jatuh Tempo"], settle) for h in hasil]
            df["Tambah tenor (thn)"] = df["Tambah tenor (thn)"].map(lambda v: f"{v:.1f}".replace(".", ","))
            gaya = (df.style
                    .format({"Kupon naik/thn": rp, "Sisa (+) / Nombok (-)": rp, "Accrued": rp})
                    .map(lambda v: "color: green" if v > 0 else "color: red" if v < 0 else "",
                         subset=["Kupon naik/thn", "Sisa (+) / Nombok (-)"]))
            st.dataframe(gaya, hide_index=True, on_select=pakai_kandidat, selection_mode="single-row", key="top",
                         column_order=["Produk", "Sisa jatem", "Tambah tenor (thn)", "Kupon naik/thn", "Sisa (+) / Nombok (-)"])
            if b in st.session_state.kandidat:
                nama, p, d = b, data[b], n_asli  # detail ikut toggle pane kiri
                ritel = p["Tipe"] == "RITEL"
                if ritel:
                    jadwal = f"Setiap bulan, tanggal {p['Jatuh Tempo'].day}"
                else:
                    bulan = sorted([d["terdekat"], d["terdekat"] + rd(months=6)], key=lambda t: t.month)
                    jadwal = "Setiap 6 bulan: " + " dan ".join(f"{t:%d %b}" for t in bulan)
                tabel(f"Detail {nama}", ["Nilai"], [
                    ("Harga beli (%)", persen(d["harga"])), ("Total yang harus dibayar" if rek_accrued else "Total tanpa accrued", rp(d["total"] if rek_accrued else d["total"] - d["accrued"])),
                    ("Accrued interest (sudah di total)" if rek_accrued else "Accrued interest (dibayar terpisah)", rp(d["accrued"]))])
                tabel("Kupon", ["Nilai"], [
                    ("Pembagian kupon", jadwal), ("Kupon terdekat", tgl(d["terdekat"])),
                    ("Rata-rata per bulan", rp(d["kupon_thn"] / 12)), ("Per 6 bulan", rp(d["kupon_thn"] / 2)),
                    ("Jatuh tempo", tgl(p["Jatuh Tempo"])), ("Sisa jatuh tempo", sisa_jt(p["Jatuh Tempo"], settle))])
    if data[a]["CCY"] != data[b]["CCY"] or a == b or min(data[a]["Jatuh Tempo"], data[b]["Jatuh Tempo"]) <= settle:
        st.error("Pilih dua produk berbeda, mata uang sama, dan belum jatuh tempo.")
        st.stop()
    with tab_nasabah:
        tampil(data, a, b, j_asli, n_asli, nominal, settle, uang, sim, kartu)

    x, y = st.columns(2)
    kartu(x, "Sisa (+) / Nombok (-)" + ("" if include else ", pokok saja"), j["total"] - n["total"])
    kartu(y, "Selisih kupon bersih / tahun", n["kupon_thn"] - j["kupon_thn"])
    if not include:
        st.warning(f"Ini pokok lawan pokok. Uang riil (accrued, pajak, biaya): sisa/nombok {rp(j_asli['total'] - n_asli['total'])}."
                   .replace("$", chr(92) + "$"))
    JB = [f"Jual - {a}", f"Beli - {b}"]
    fee_j, fee_b = nominal * j["fbi"], nominal * n["fbi"]
    tabel("Fee based (internal)", JB + ["Total"], [("Fee based", rp(fee_j), rp(fee_b), rp(fee_j + fee_b))])
    dua = lambda label, k, f: (label, f(j[k]), f(n[k]))
    tabel("Produk", JB, [("Nominal", rp(nominal), rp(nominal)),
        ("Kupon p.a.", f"{data[a]['Kupon']:.3%}", f"{data[b]['Kupon']:.3%}"),
        dua("Harga (%)", "harga", persen)])
    tabel("Tanggal", JB, [
        ("Settlement", tgl(settle), tgl(settle)), dua("Kupon terakhir", "terakhir", tgl),
        dua("Kupon terdekat", "terdekat", tgl), dua("Jatuh tempo", "tempo", tgl),
        ("Sisa jatuh tempo", sisa_jt(j["tempo"], settle), sisa_jt(n["tempo"], settle))])
    biaya = [dua("Nilai pokok", "pokok", rp)]
    if include:
        biaya += [dua("Accrued interest", "accrued", rp), dua("Biaya transaksi", "biaya", rp),
                  dua("Capital gain / loss", "gain", rp), dua("Pajak", "pajak", rp),
                  dua("Safekeeping", "safekeeping", rp)]
    if not include:
        biaya += [dua("Total pokok saja", "total", rp)]
    biaya += [("Dana bersih (jual: diterima, beli: dibayar)", rp(j_asli["total"]), rp(n_asli["total"]))]
    tabel("Biaya & pajak", JB, biaya)

    jadwal_bayar = lambda p: "Bulanan" if p["Tipe"] == "RITEL" else "Per 6 bulan"
    warna = lambda v: "color: red" if v.startswith("-") else "color: green" if v.strip("RpUSA$0.") else ""
    tabel("Kupon bersih", JB + ["Selisih"], [
        ("Dibayar", jadwal_bayar(data[a]), jadwal_bayar(data[b]), ""),
        *[(label, rp(j["kupon_thn"] / k), rp(n["kupon_thn"] / k), rp((n["kupon_thn"] - j["kupon_thn"]) / k))
          for label, k in (("Per bulan", 12), ("Per 6 bulan", 2), ("Per tahun", 1))]], warna)
    st.caption("Periode yang beda dari jadwal bayar asli adalah rata-rata, bukan uang yang cair.")
