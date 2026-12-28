"""Halaman simulasi untuk nasabah (tanpa fee / FBI)."""
import pandas as pd
import streamlit as st
from dateutil.relativedelta import relativedelta as rd
from rumus import CCY

def tampil(data, a, b, j, n, nominal, settle, harga_beli, uang, tabel, sim):
    rp = lambda v: uang(v, sim)
    tgl = lambda v: f"{v:%d %b %Y}"
    lama, baru = data[a], data[b]
    JB = [f"Jual - {a}", f"Beli - {b}"]
    tabel("Produk", JB, [
        ("Harga hari ini (%)", f"{j['harga']:.2f}", f"{n['harga']:.2f}"),
        ("Jatuh tempo", tgl(lama["Jatuh Tempo"]), tgl(baru["Jatuh Tempo"])),
        ("Nominal obligasi (pokok)", rp(nominal), rp(nominal)),
        ("Nominal beli (uang pokok saat beli)", rp(nominal * harga_beli / 100), rp(n["pokok"])),
        ("Nominal sekarang (nilai jual hari ini)", rp(j["pokok"]),
         rp(nominal * baru["SELL (nasabah jual)"] / 100))])
    tabel("Kupon bersih", JB, [(t, rp(j["kupon_thn"] / k), rp(n["kupon_thn"] / k))
                               for t, k in (("Per bulan", 12), ("Per 6 bulan", 2), ("Per tahun", 1))])

    # jadwal kupon produk yang dibeli
    ritel = baru["Tipe"] == "RITEL"
    step, freq = (1, 12) if ritel else (6, 2)
    tempo = baru["Jatuh Tempo"]
    tanggal = sorted(t for t in (tempo - rd(months=step * k) for k in range(800)) if t > settle)
    per = round(n["kupon_thn"] / freq)
    st.markdown(f"**Jadwal kupon {b}**")
    st.dataframe(pd.DataFrame({
        "Periode": range(1, len(tanggal) + 1), "Kupon": f"{baru['Kupon']:.3%}",
        "Tanggal": [tgl(t) for t in tanggal], "Jumlah kupon": rp(per),
        "Akumulasi": [rp(per * i) for i in range(1, len(tanggal) + 1)]}), hide_index=True)

    total_kupon = per * len(tanggal)
    pajak_diskon = CCY[baru["Grup"]][0] * max(0, nominal - n["pokok"])
    terima = nominal + total_kupon - pajak_diskon
    tambah = terima - n["total"]
    tahun = (tempo - settle).days / 365
    tabel(f"Jika {b} dipegang sampai jatuh tempo ({tahun:.1f} tahun)", ["Nilai"], [
        ("Pengembalian pokok", rp(nominal)), ("Total kupon bersih", rp(total_kupon)),
        ("Pajak atas diskon", rp(-pajak_diskon)), ("Total diterima", rp(terima)),
        ("Total yang dibayar sekarang", rp(n["total"])), ("Tambahan", rp(tambah)),
        ("% tambahan selama periode", f"{tambah / n['total']:.2%}"),
        ("Rata-rata per tahun (tanpa bunga berbunga)", f"{tambah / n['total'] / tahun:.2%}")])
    tabel("Perbandingan", ["Nilai"], [
        ("Modal dari hasil jual", rp(j["total"])), ("Harga beli baru", rp(n["total"])),
        ("Sisa (+) / Tambah dana (-)", rp(j["total"] - n["total"])),
        (f"Kupon per bulan lama ({a})", rp(j["kupon_thn"] / 12)),
        (f"Kupon per bulan baru ({b})", rp(n["kupon_thn"] / 12)),
        ("Selisih kupon per bulan", rp((n["kupon_thn"] - j["kupon_thn"]) / 12)),
        ("Untung / rugi harga dari yang dijual", rp(j["gain"]))])
    st.caption("Indikatif, bukan penawaran. Asumsi dipegang sampai jatuh tempo dan penerbit membayar penuh. "
               "Jika dijual sebelumnya, harga bisa lebih rendah. Kupon rata-rata per bulan/6 bulan "
               "tidak selalu sama dengan jadwal cair.")
