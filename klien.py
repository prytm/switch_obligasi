"""Tab simulasi untuk nasabah, susunan mengikuti contoh Excel (tanpa fee / FBI)."""
import pandas as pd
import streamlit as st
from dateutil.relativedelta import relativedelta as rd
from rumus import CCY

def blok(judul, kolom, baris):
    st.markdown(f"**{judul}**")
    st.table(pd.DataFrame([r[1:] for r in baris], columns=kolom, index=[r[0] for r in baris]))

def tampil(data, a, b, j, n, nominal, settle, harga_beli, uang, sim):
    rp = lambda v: uang(v, sim)
    tgl = lambda v: f"{v:%d %b %Y}"
    lama, baru = data[a], data[b]
    tempo = baru["Jatuh Tempo"]
    tahun = (tempo - settle).days / 365

    blok("Produk", [f"Jual - {a}", f"Beli - {b}"], [
        ("Harga (%)", f"{j['harga']:.2f}", f"{n['harga']:.2f}"),
        ("Jatuh tempo", tgl(lama["Jatuh Tempo"]), tgl(tempo)),
        ("Nominal beli", rp(nominal * harga_beli / 100), rp(n["pokok"])),
        ("Nominal sekarang", rp(j["pokok"]), rp(nominal * baru["SELL (nasabah jual)"] / 100)),
        *[(f"Kupon {t}", rp(j["kupon_thn"] / k), rp(n["kupon_thn"] / k))
          for t, k in (("per bulan", 12), ("per 6 bulan", 2), ("per tahun", 1))]])

    step, freq = (1, 12) if baru["Tipe"] == "RITEL" else (6, 2)
    tanggal = sorted(t for t in (tempo - rd(months=step * k) for k in range(800)) if t > settle)
    per, N = round(n["kupon_thn"] / freq), len(tanggal)
    pilih = range(1, N + 1) if N <= 4 else [1, 2, 3, None, N]
    baris = [["...", "...", "...", "...", "..."] if i is None else
             [str(i), f"{baru['Kupon']:.3%}", tgl(tanggal[i - 1]), rp(per), rp(per * i)] for i in pilih]
    st.markdown(f"**{b}** · jangka waktu {tahun:.1f} tahun · modal awal {rp(nominal).replace('$', chr(92) + '$')}")
    st.dataframe(pd.DataFrame(baris, columns=["Periode", "Kupon", "Tanggal", "Jumlah kupon", "Akumulasi"]),
                 hide_index=True)

    total = per * N
    pajak = CCY[baru["Grup"]][0] * max(0, nominal - n["pokok"])
    terima = nominal + total - pajak
    tambah = terima - n["total"]
    blok("Perhitungan sampai jatuh tempo", ["Nilai"], [
        ("Pengembalian pokok", rp(nominal)), ("Total kupon", rp(total)),
        *([("Pajak atas diskon", rp(-pajak))] if pajak else []),
        ("Total diterima", rp(terima)), ("Nominal penambahan", rp(tambah)),
        ("% penambahan (total / per tahun)", f"{tambah / n['total']:.2%} / {tambah / n['total'] / tahun:.2%}")])

    kiri, kanan = st.columns(2)
    with kiri:
        blok("Dana", ["Nilai"], [("Modal (hasil jual)", rp(j["total"])), ("Harga beli baru", rp(n["total"])),
                                 ("Selisih", rp(j["total"] - n["total"]))])
    with kanan:
        blok("Kupon per bulan", ["Nilai"], [("Lama", rp(j["kupon_thn"] / 12)), ("Baru", rp(n["kupon_thn"] / 12)),
                                            ("Selisih", rp((n["kupon_thn"] - j["kupon_thn"]) / 12))])
    untung = "Untung" if j["gain"] >= 0 else "Rugi"
    st.caption(f"{untung} harga dari {a}: {rp(abs(j['gain']))}. Indikatif, dengan asumsi dipegang sampai "
               "jatuh tempo. Kupon per bulan/6 bulan bisa berupa rata-rata, bukan jadwal cair."
               .replace("$", chr(92) + "$"))
