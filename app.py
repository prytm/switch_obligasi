from datetime import date
from dateutil.relativedelta import relativedelta as rd
import pandas as pd
import streamlit as st
from baca import gabung
from hitung import hitung, top5

st.set_page_config("Switching Obligasi", layout="centered")
st.title("Switching obligasi")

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

def tabel(judul, kolom, baris):
    """Tabel bergaris gelap ala Excel. baris = [(label, nilai, ...)]"""
    s = "border:1px solid #222;padding:6px 10px;"
    kepala = s + "background:#1F3A5F;color:#fff;"
    h = f'<th style="{kepala}text-align:left">{judul}</th>' + "".join(
        f'<th style="{kepala}text-align:right">{k}</th>' for k in kolom)
    isi = "".join("<tr>" + f'<td style="{s}">{r[0]}</td>' + "".join(
        f'<td style="{s}text-align:right">{v}</td>' for v in r[1:]) + "</tr>" for r in baris)
    st.html('<table style="width:100%;border-collapse:collapse;background:#fff;color:#111;'
            f'font:15px Arial;table-layout:fixed"><tr>{h}</tr>{isi}</table>')

def kartu(kolom, judul, x):
    warna = "#15803d" if round(x) > 0 else "#b91c1c" if round(x) < 0 else "#4b5563"
    kolom.html(f'<div style="border:1px solid #222;border-radius:8px;padding:12px 16px;background:#fff;font-family:Arial">'
               f'<div style="color:#111;font-size:14px">{judul}</div>'
               f'<div style="color:{warna};font-size:26px;font-weight:700">{uang(x, sim)}</div></div>')

opsi = [None] + [x / 10000 for x in range(10, 130, 5)]
label = lambda x: "Default" if x is None else f"{x:.2%}"
kiri, kanan = st.columns(2)
a = kiri.selectbox("Jual", list(data))
b = kanan.selectbox("Beli", list(data), index=1)
sim = MATA[data[a]["CCY"]]
st.session_state.setdefault("nom", "1.000.000.000")
kiri.text_input(f"Nominal ({sim}), jual = beli", key="nom", on_change=rapikan)
nominal = int("".join(c for c in st.session_state.nom if c.isdigit()) or 0)
harga_beli = kanan.number_input("Harga beli (%) produk yang dijual", 0.0, value=100.0, step=0.01)
fbi_jual = kiri.selectbox("FBI jual", opsi, format_func=label)
fbi_beli = kanan.selectbox("FBI beli", opsi, format_func=label)

if data[a]["CCY"] != data[b]["CCY"] or a == b or min(data[a]["Jatuh Tempo"], data[b]["Jatuh Tempo"]) <= settle:
    st.error("Pilih dua produk berbeda, mata uang sama, dan belum jatuh tempo.")
    st.stop()
j = hitung(data[a], "jual", nominal, settle, fbi_jual, harga_beli)
n = hitung(data[b], "beli", nominal, settle, fbi_beli)

x, y = st.columns(2)
kartu(x, "Sisa (+) / Nombok (-)", j["total"] - n["total"])
kartu(y, "Selisih kupon bersih / tahun", n["kupon_thn"] - j["kupon_thn"])

persen = lambda v: f"{v:.2f}"
rp = lambda v: uang(v, sim)
tgl = lambda v: f"{v:%d %b %Y}"
dua = lambda label, k, f: (label, f(j[k]), f(n[k]))
tabel("Harga & biaya", ["Jual", "Beli"], [
    ("Produk", a, b), dua("Harga (%)", "harga", persen), dua("Accrued interest", "accrued", rp),
    dua("Dana bersih / total bayar", "total", rp)])

def warna(x):
    c = "#15803d" if round(x) > 0 else "#b91c1c" if round(x) < 0 else "#4b5563"
    return f'<b style="color:{c}">{rp(x)}</b>'

tabel("Perbandingan kupon bersih", ["Jual", "Beli", "Selisih"], [
    (label, rp(j["kupon_thn"] / k), rp(n["kupon_thn"] / k), warna((n["kupon_thn"] - j["kupon_thn"]) / k))
    for label, k in (("Per bulan", 12), ("Per 6 bulan", 2), ("Per tahun", 1))])
jadwal_bayar = lambda p: "Bulanan" if p["Tipe"] == "RITEL" else "Per 6 bulan"
st.caption(f"Pembayaran asli: jual {jadwal_bayar(data[a]).lower()}, beli {jadwal_bayar(data[b]).lower()}. "
           "Angka periode lain adalah rata-rata, bukan uang yang cair.")

tabel("Tanggal", ["Jual", "Beli"], [
    dua("Kupon terakhir", "terakhir", tgl), dua("Kupon terdekat", "terdekat", tgl), dua("Jatuh tempo", "tempo", tgl)])

st.subheader("Top 5 kandidat")
include = st.radio("Accrued obligasi beli", ["Include", "Exclude"], horizontal=True) == "Include"
tenor = st.number_input("Maks tambah tenor (tahun)", 0.0, value=3.0)
hasil = top5(list(data.values()), data[a], j, nominal, settle, tenor, include)
if not hasil:
    st.write("Tidak ada kandidat. Coba longgarkan tenor.")
    st.stop()

st.caption("Centang kotak di kiri baris untuk lihat detail.")
df = pd.DataFrame(hasil)
gaya = (df.style
        .format({"Kupon naik/thn": rp, "Sisa (+) / Nombok (-)": rp, "Accrued": rp, "Tambah tenor (thn)": "{:.1f}"})
        .map(lambda v: "color: green" if v > 0 else "color: red" if v < 0 else "",
             subset=["Kupon naik/thn", "Sisa (+) / Nombok (-)"]))
pilih = st.dataframe(gaya, hide_index=True, on_select="rerun", selection_mode="single-row", key="top")
baris_pilih = pilih.selection.rows
if baris_pilih and baris_pilih[0] < len(hasil):
    nama = hasil[baris_pilih[0]]["Produk"]
    p = data[nama]
    d = hitung(p, "beli", nominal, settle)
    ritel = p["Tipe"] == "RITEL"
    if ritel:
        jadwal = f"Setiap bulan, tanggal {p['Jatuh Tempo'].day}"
    else:
        bulan = sorted([d["terdekat"], d["terdekat"] + rd(months=6)], key=lambda t: t.month)
        jadwal = "Setiap 6 bulan: " + " dan ".join(f"{t:%d %b}" for t in bulan)
    tabel(f"Detail {nama}", ["Nilai"], [
        ("Harga beli (%)", persen(d["harga"])), ("Total yang harus dibayar", rp(d["total"])),
        ("Accrued interest (sudah di total)", rp(d["accrued"]))])
    tabel("Kupon", ["Nilai"], [
        ("Pembagian kupon", jadwal), ("Kupon terdekat", tgl(d["terdekat"])),
        ("Rata-rata per bulan", rp(d["kupon_thn"] / 12)), ("Per 6 bulan", rp(d["kupon_thn"] / 2)),
        ("Jatuh tempo", tgl(p["Jatuh Tempo"]))])
