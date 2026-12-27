"""Baca PDF indikasi harga BNI (Nasabah Beli / Nasabah Jual)."""
import re
from datetime import datetime
import pdfplumber

BARIS = re.compile(r"^(.+?) (\d+\.\d+) (-?\d+\.\d+)% (\d+\.\d+) (\d{1,2}-\w{3}-\d{4}) (\d{1,2}-\w{3}-\d{4}) [\d.]+$")
tanggal = lambda s, f="%d-%b-%Y": datetime.strptime(s, f).date()

def baca(file, sisi):
    """sisi: 'BELI' atau 'JUAL'. Hasil: (info, {produk: data})"""
    with pdfplumber.open(file) as pdf:
        lines = [l.strip() for pg in pdf.pages for l in (pg.extract_text() or "").split("\n")]
    if f"NASABAH {sisi}" not in lines[:5]:
        raise ValueError(f"Ini bukan file Nasabah {sisi}.")
    teks = "\n".join(lines)
    info = {k: tanggal(re.search(rf"Tanggal {k} : \w+, (\d+ \w+ \d{{4}})", teks)[1], "%d %B %Y")
            for k in ("Transaksi", "Settlement")}
    data, judul, gagal = {}, "", []
    for l in lines:
        if l.startswith("SURAT BERHARGA"):
            judul = l
        elif m := BARIS.match(l):
            nama, harga, yld, kupon, _, jt = m.groups()
            grup = ("AUD" if " AUD " in judul else "USD KORP" if "KORPORASI" in judul
                    else "USD" if " USD " in judul else "IDR")
            data[nama] = {"Produk": nama, "Tipe": "RITEL" if "RITEL" in judul else "LAIN",
                          "CCY": grup[:3], "Grup": grup, "Kupon": float(kupon) / 100,
                          "Jatuh Tempo": tanggal(jt), "harga": float(harga), "yield": float(yld) / 100}
        elif re.search(r"-\w{3}-\d{4}", l):
            gagal.append(l)
    info["gagal"] = gagal
    return info, data

def gabung(file_beli, file_jual):
    ib, beli = baca(file_beli, "BELI")
    ij, jual = baca(file_jual, "JUAL")
    if ib["Transaksi"] != ij["Transaksi"]:
        raise ValueError("Tanggal file beli dan jual berbeda.")
    data, lewat = {}, sorted(set(beli) ^ set(jual))
    for n in [n for n in beli if n in jual]:
        p = beli[n]
        data[n] = {**p, "BUY (nasabah beli)": p["harga"], "SELL (nasabah jual)": jual[n]["harga"],
                   "Yield BUY": p["yield"]}
    return ib, data, lewat + ib["gagal"] + ij["gagal"]
