from datetime import date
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
opsi = [None] + [x / 10000 for x in range(10, 130, 5)]
label = lambda x: "Default" if x is None else f"{x:.2%}"
kiri, kanan = st.columns(2)
a = kiri.selectbox("Jual", list(data))
b = kanan.selectbox("Beli", list(data), index=1)
nominal = kiri.number_input("Nominal (jual = beli)", 0, value=1_000_000_000, step=1_000_000)
perolehan = kiri.number_input("Harga perolehan (%)", 0.0, value=100.0, step=0.01)
dana = kanan.number_input("Dana tambahan", 0, step=1_000_000)
fbi_jual = kiri.selectbox("FBI jual", opsi, format_func=label)
fbi_beli = kanan.selectbox("FBI beli", opsi, format_func=label)

j = hitung(data[a], "jual", nominal, settle, fbi_jual, perolehan)
n = hitung(data[b], "beli", nominal, settle, fbi_beli)
if data[a]["CCY"] != data[b]["CCY"] or a == b or min(data[a]["Jatuh Tempo"], data[b]["Jatuh Tempo"]) <= settle:
    st.error("Pilih dua produk berbeda, mata uang sama, dan belum jatuh tempo.")
    st.stop()

sisa = j["total"] + dana - n["total"]
naik = n["kupon_thn"] - j["kupon_thn"]
x, y = st.columns(2)
x.metric("Sisa (+) / Nombok (-)", f"{sisa:,.0f}")
y.metric("Selisih kupon bersih / tahun", f"{naik:,.0f}")

baris = {"Harga (%)": ("harga", "{:.2f}"), "Accrued": ("accrued", "{:,.0f}"),
         "Dana bersih / total bayar": ("total", "{:,.0f}"), "Kupon bersih / tahun": ("kupon_thn", "{:,.0f}"),
         "Kupon terakhir": ("terakhir", "{:%d %b %Y}"), "Kupon terdekat": ("terdekat", "{:%d %b %Y}"),
         "Jatuh tempo": ("tempo", "{:%d %b %Y}")}
st.table(pd.DataFrame({s: [fm.format(h[k]) for k, fm in baris.values()] for s, h in (("Jual", j), ("Beli", n))},
                      index=list(baris)))

st.subheader("Top 5 kandidat")
include = st.radio("Accrued obligasi beli", ["Include", "Exclude"], horizontal=True) == "Include"
c, d = st.columns(2)
tenor = c.number_input("Maks tambah tenor (tahun)", 0.0, value=3.0)
yld = d.number_input("Yield minimum (%)", 0.0, value=4.0) / 100
hasil = top5(list(data.values()), data[a], j, nominal, settle, dana, tenor, yld, include)
if hasil:
    st.dataframe(pd.DataFrame(hasil), hide_index=True)
else:
    st.write("Tidak ada kandidat. Coba longgarkan tenor atau yield.")
