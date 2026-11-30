import numpy as np
import streamlit as st
from PIL import Image
import math

st.set_page_config(page_title="Hitung Orang", page_icon="👥")

@st.cache_resource(show_spinner="Memuat model YOLO...")
def load_model():
    from ultralytics import YOLO
    return YOLO("yolov8m.pt")

luas_ruang = {
    "K1.9675": 187.42,
    "K1.9676": 195.87,
    "K1.9677": 192.81,
    "K1.9678": 187.42,
    "K1.9679a": 240.20,
    "K1.9679b": 240.20,
    "K1.9680a": 240.20,
    "K1.9680b": 240.20,
    "K2.9653": 173.60,
    "K2.9654": 177.39,
    "K2.9655": 175.80,
    "K2.9656": 172.87,
}

FAKTOR_RUANG = 6       
FAKTOR_PENGALI = 37    
BTU_PER_ORANG = 600    
BTU_PER_PK = 9000
SUHU_SURVEI = 23
SUHU_DEFAULT = (23, 26)


with st.sidebar:
    st.header("Pengaturan")
    conf = st.slider("Confidence threshold", 0.05, 0.9, 0.30, 0.05)

    atur_suhu = st.toggle("Atur rentang suhu nyaman")
    if atur_suhu:
        st.subheader("Suhu nyaman")
        batas_bawah, batas_atas = st.slider(
            "Rentang setpoint (°C)", 20, 30, SUHU_DEFAULT)
    else:
        batas_bawah, batas_atas = SUHU_DEFAULT
    setpoint = round(min(max(SUHU_SURVEI, batas_bawah), batas_atas))
    st.sidebar.caption(f"Setpoint: {setpoint} °C (median survei {SUHU_SURVEI} °C, "
    f"disesuaikan ke rentang {batas_bawah}–{batas_atas} °C)")

st.title("❄️ Prediksi Penggunaan ac minimum")
photo = st.file_uploader("Unggah foto ruangan", type=["jpg", "jpeg", "png"])

if photo is None:
    st.info("Unggah foto untuk mulai.")
    st.stop()

image = Image.open(photo).convert("RGB")


if st.button("Hitung", type="primary"):
    try:
        model = load_model()
    except ModuleNotFoundError:
        st.error("Library `ultralytics` tidak ditemukan.")
        st.stop()

    result = model.predict(image, classes=[0], conf=conf, verbose=False)[0]
    st.session_state.hasil = {
        "n_deteksi": len(result.boxes),
        "gambar": result.plot()[:, :, ::-1],
    }
    st.session_state.n_koreksi = len(result.boxes)

jumlah_orang = None

if "hasil" in st.session_state:
    hasil = st.session_state.hasil
    st.metric("Jumlah orang terdeteksi", hasil["n_deteksi"])
    st.image(hasil["gambar"], caption="Hasil deteksi", use_container_width=True)

    if st.toggle("Koreksi jumlah orang"):
        if "n_koreksi" not in st.session_state:
            st.session_state.n_koreksi = hasil["n_deteksi"]
        jumlah_orang = st.number_input("Jumlah orang sebenarnya:", min_value=0, step=1, key="n_koreksi")
    else:
        jumlah_orang = hasil["n_deteksi"]

else:
    st.image(image, caption="Foto asli", use_container_width=True)

TINGGI_PLAFON = 4
OPSI_MANUAL = "Input manual"

def tampilkan_pilihan(kode):
    if kode == OPSI_MANUAL:
        return kode
    else:
        volume = luas_ruang[kode] * TINGGI_PLAFON
        return f"{kode} ({volume:.2f} m³)"

pilihan = st.selectbox(
    "Pilih ruangan",
    list(luas_ruang.keys()) + [OPSI_MANUAL],
    format_func=tampilkan_pilihan,
)

if pilihan == OPSI_MANUAL:
    kolom_luas, kolom_tinggi = st.columns(2)
    with kolom_luas:
        luas = st.number_input("Luas ruangan (m²):", min_value=0.0, step=1.0)
    with kolom_tinggi:
        tinggi = st.number_input("Tinggi ruangan (m):", min_value=0.0, value=float(TINGGI_PLAFON), step=0.1)
else:
    luas = luas_ruang[pilihan]
    tinggi = TINGGI_PLAFON

volume_ruangan = luas * tinggi
st.caption(f"Volume ruangan: {volume_ruangan:.2f} m³ (luas {luas} m² × tinggi {tinggi} m)")

# suhu_luar = st.number_input("Masukkan suhu outdoor (C):", min_value=0.0)
pakai_batas = st.toggle("Masukkan jumlah AC terpasang")
if pakai_batas:
    ac_terpasang = st.number_input("Jumlah AC terpasang di ruangan:", min_value=1, value=1, step=1)
else:
    ac_terpasang = None


def hitung_beban_pendinginan(volume, jumlah_orang):
    return volume * FAKTOR_RUANG * FAKTOR_PENGALI + jumlah_orang * BTU_PER_ORANG


def hitung_jumlah_ac(beban, kapasitas_ac, ac_terpasang=None):
    jumlah = math.ceil(beban / kapasitas_ac)
    if ac_terpasang is not None:
        jumlah = min(jumlah, ac_terpasang)
    return jumlah


def format_angka(x):
    """Format angka dengan titik ribuan, contoh: 190.429"""
    return f"{x:,.0f}".replace(",", ".")

satuan_ac = st.radio("Satuan kapasitas AC", ["PK", "BTU/hr"], horizontal=True)

if satuan_ac == "PK":
    pk_ac = st.number_input("Kapasitas 1 unit AC (PK):", min_value=0.5, step=0.5)
    daya_ac = pk_ac * BTU_PER_PK
    st.caption(f"= {format_angka(daya_ac)} BTU/hr (1 PK = 9.000 BTU/hr)")
else:
    daya_ac = st.number_input("Kapasitas 1 unit AC (BTU/hr):", min_value=1000.0, step=1000.0)

if jumlah_orang is None:
    st.info('Klik tombol "Hitung" untuk mendeteksi jumlah orang dulu.')
elif jumlah_orang == 0:
    st.success("Tidak ada orang di ruangan: semua AC dimatikan.")
else:
    beban = hitung_beban_pendinginan(volume_ruangan, jumlah_orang)
    jumlah_ac = hitung_jumlah_ac(beban, daya_ac, ac_terpasang)

kol1, kol2, kol3 = st.columns(3)
kol1.metric("🔥 Beban pendinginan (BTU/hr)", format_angka(beban), border=True)
if ac_terpasang:
    ac_mati = ac_terpasang - jumlah_ac
    kol2.metric("❄️ AC yang dinyalakan", f"{jumlah_ac} unit",
                delta=f"-{ac_mati} unit dimatikan", delta_color="inverse", border=True)
else:
    kol2.metric("❄️ AC yang dinyalakan", f"{jumlah_ac} unit", border=True)
kol3.metric("🌡️ Setpoint", f"{setpoint} °C", border=True)

beban_ruang = volume_ruangan * FAKTOR_RUANG * FAKTOR_PENGALI
beban_orang = jumlah_orang * BTU_PER_ORANG
st.markdown("**Komposisi beban pendinginan**")
st.bar_chart({"Sumber": ["Ruangan", "Orang"], "Beban (BTU/hr)": [beban_ruang, beban_orang]},
             x="Sumber", y="Beban (BTU/hr)")
