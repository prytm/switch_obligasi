from datetime import date
from dateutil.relativedelta import relativedelta as rd
import pandas as pd
import streamlit as st
from baca import gabung
from nasabah import tampil
from rumus import hitung, top5

st.set_page_config("Switching Obligasi", layout="centered")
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

    if data[a]["CCY"] != data[b]["CCY"] or a == b or min(data[a]["Jatuh Tempo"], data[b]["Jatuh Tempo"]) <= settle:
        st.error("Pilih dua produk berbeda, mata uang sama, dan belum jatuh tempo.")
        st.stop()
    j = hitung(data[a], "jual", nominal, settle, fbi_jual, harga_beli)
    n = hitung(data[b], "beli", nominal, settle, fbi_beli)

    include = st.toggle("Include accrued interest obligasi beli", value=True)
    beli_dibayar = n["total"] if include else n["total"] - n["accrued"]
    with tab_nasabah:
        tampil(data, a, b, j, n, nominal, settle, harga_beli, uang, sim)

    x, y = st.columns(2)
    kartu(x, "Sisa (+) / Nombok (-)", j["total"] - beli_dibayar)
    kartu(y, "Selisih kupon bersih / tahun", n["kupon_thn"] - j["kupon_thn"])

    persen = lambda v: f"{v:.2f}"
    rp = lambda v: uang(v, sim)
    tgl = lambda v: f"{v:%d %b %Y}"
    dua = lambda label, k, f: (label, f(j[k]), f(n[k]))
    if not include:
        st.warning(f"Accrued {uang(n['accrued'], sim)} belum masuk hitungan sisa/nombok. Nasabah tetap membayarnya terpisah."
                   .replace("$", chr(92) + "$"))
    JB = [f"Jual - {a}", f"Beli - {b}"]
    tabel("Produk", JB, [("Seri", a, b), ("Nominal", rp(nominal), rp(nominal)),
        ("Kupon p.a.", f"{data[a]['Kupon']:.3%}", f"{data[b]['Kupon']:.3%}")])
    tabel("Tanggal", JB, [
        ("Settlement", tgl(settle), tgl(settle)), dua("Kupon terakhir", "terakhir", tgl),
        dua("Kupon terdekat", "terdekat", tgl), dua("Jatuh tempo", "tempo", tgl)])
    tabel("Harga & FBI", JB, [
        dua("Harga dipakai (%)", "harga", persen), dua("FBI dipakai", "fbi", "{:.2%}".format)])
    tabel("Biaya & pajak", JB, [
        dua("Nilai pokok", "pokok", rp), dua("Accrued interest", "accrued", rp),
        dua("Biaya transaksi", "biaya", rp), dua("Capital gain / loss", "gain", rp),
        dua("Pajak", "pajak", rp), dua("Safekeeping", "safekeeping", rp),
        dua("Dana bersih / total bayar", "total", rp)])

    jadwal_bayar = lambda p: "Bulanan" if p["Tipe"] == "RITEL" else "Per 6 bulan"
    warna = lambda v: "color: red" if v.startswith("-") else "color: green" if v.strip("RpUSA$0.") else ""
    tabel("Kupon bersih", JB + ["Selisih"], [
        ("Dibayar", jadwal_bayar(data[a]), jadwal_bayar(data[b]), ""),
        *[(label, rp(j["kupon_thn"] / k), rp(n["kupon_thn"] / k), rp((n["kupon_thn"] - j["kupon_thn"]) / k))
          for label, k in (("Per bulan", 12), ("Per 6 bulan", 2), ("Per tahun", 1))]], warna)
    st.caption("Periode yang beda dari jadwal bayar asli adalah rata-rata, bukan uang yang cair.")

    if st.toggle("Tampilkan fee based (internal, jangan di depan nasabah)", value=False):
        fee_j, fee_b = nominal * j["fbi"], nominal * n["fbi"]
        tabel("Fee based transaksi", JB + ["Total"], [
            ("FBI (%)", f"{j['fbi']:.2%}", f"{n['fbi']:.2%}", ""),
            ("Fee based", rp(fee_j), rp(fee_b), rp(fee_j + fee_b))])
        st.caption("Perkiraan: nominal x FBI. Cocokkan dengan cara bank mengakui fee untuk RM.")

    st.subheader("Top 5 kandidat")
    tenor = st.number_input("Maks tambah tenor (tahun)", 0.0, value=3.0)
    hasil = top5(list(data.values()), data[a], j, nominal, settle, tenor, include)
    if not hasil:
        st.write("Tidak ada kandidat. Coba longgarkan tenor.")
        st.stop()

    st.caption("Centang kotak di kiri baris: produk langsung masuk ke Beli di atas.")
    st.session_state.kandidat = [h["Produk"] for h in hasil]

    def pakai_kandidat():
        baris = st.session_state.top.selection.rows
        if baris:
            st.session_state.beli = st.session_state.kandidat[baris[0]]
    df = pd.DataFrame(hasil)
    gaya = (df.style
            .format({"Kupon naik/thn": rp, "Sisa (+) / Nombok (-)": rp, "Accrued": rp, "Tambah tenor (thn)": "{:.1f}"})
            .map(lambda v: "color: green" if v > 0 else "color: red" if v < 0 else "",
                 subset=["Kupon naik/thn", "Sisa (+) / Nombok (-)"]))
    st.dataframe(gaya, hide_index=True, on_select=pakai_kandidat, selection_mode="single-row", key="top")
    if b in st.session_state.kandidat:
        nama, p, d = b, data[b], n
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
