"""
Aplikasi Web Utama: Q-Cafe (Smart Campus Cafe Queue System)
Proyek Kelompok 2 | DDP1 - D | Fakultas Ilmu Komputer Universitas Indonesia

Jalankan aplikasi ini dari terminal dengan perintah:
    streamlit run app.py
"""

import tempfile
import cv2
import numpy as np
import streamlit as st
import plotly.express as px

from modules.database import load_cafes, update_cafe_queue
from modules.predictor import perkaya_info_cafe, hitung_waktu_tunggu
from modules.recommender import LOKASI_MAHASISWA_PRESET, rekomendasikan_cafe
from modules.analytics import (
    load_history_df,
    ringkasan_peak_hour,
    agregasi_antrean_per_jam,
    agregasi_antrean_per_hari,
)
from modules.detector import QueueDetector, YOLO_AVAILABLE, buat_frame_simulasi

st.set_page_config(
    page_title="Q-Cafe | Smart Campus Queue",
    page_icon="☕",
    layout="wide",
)


@st.cache_resource
def get_detector() -> QueueDetector:
    """Inisialisasi model YOLOv8 sekali saja selama aplikasi berjalan."""
    return QueueDetector(model_name="yolov8n.pt", confidence=0.4)


def render_sidebar() -> str:
    """Menampilkan navigasi utama di sidebar."""
    st.sidebar.title("☕ Q-Cafe UI")
    st.sidebar.caption("Sistem Pemantauan & Prediksi Antrean Kantin/Cafe Kampus")
    st.sidebar.markdown("---")

    menu = st.sidebar.radio(
        "Pilih Halaman:",
        [
            "🎓 Portal Mahasiswa (Live & Rekomendasi)",
            "📹 Automatic Queue Detection (Kamera/Video)",
            "📊 Peak Hour Analytics & Pengelola Cafe",
        ],
    )

    st.sidebar.markdown("---")
    st.sidebar.info(
        "**Kelompok 2 | DDP1 - D**\n\n"
        "Fitur Utama:\n"
        "1. Automatic Queue Detection\n"
        "2. Waiting Time Prediction\n"
        "3. Smart Cafe Recommendation\n"
        "4. Peak Hour Analytics"
    )
    return menu


def halaman_portal_mahasiswa(cafes: list[dict]) -> None:
    """Halaman untuk Mahasiswa: Pantau antrean real-time, prediksi waktu tunggu, & rekomendasi cafe."""
    st.title("🎓 Portal Mahasiswa — Pantau Antrean & Rekomendasi Cafe")
    st.write(
        "Cek kondisi antrean cafe di lingkungan kampus secara *real-time* sebelum datang ke lokasi "
        "dan temukan rekomendasi cafe tercepat dari posisimu saat ini."
    )

    # --- BAGIAN 1: Overview Seluruh Cafe & Waiting Time Prediction ---
    st.subheader("1. Kondisi Antrean & Estimasi Waktu Tunggu Real-Time")
    cols = st.columns(len(cafes))

    for idx, cafe_raw in enumerate(cafes):
        cafe = perkaya_info_cafe(cafe_raw)
        with cols[idx]:
            st.markdown(f"#### {cafe['emoji_kepadatan']} {cafe['nama']}")
            st.caption(f"📍 {cafe['lokasi_gedung']}")
            st.metric(
                label="Estimasi Waktu Tunggu",
                value=f"{cafe['estimasi_tunggu_menit']} menit",
                delta=f"{cafe['jumlah_antrean']} orang mengantre",
                delta_color="inverse",
            )
            st.progress(cafe["rasio_kepadatan"])
            st.write(f"**Status:** {cafe['status_kepadatan']}")
            st.write(f"**Kasir Aktif:** {cafe['kasir_aktif']} / {cafe['total_kasir']} kasir")
            st.write(f"**Rata-rata Layanan:** {cafe['rata_waktu_layanan_menit']} mnt/orang")
            st.caption(f"Update: {cafe['terakhir_diperbarui']}")

    st.markdown("---")

    # --- BAGIAN 2: Smart Cafe Recommendation ---
    st.subheader("2. Smart Cafe Recommendation (Berdasarkan Lokasi & Waktu Tunggu)")
    col_input1, col_input2, col_input3 = st.columns([2, 2, 2])

    with col_input1:
        nama_lokasi = st.selectbox(
            "📍 Lokasi Kamu Saat Ini:",
            options=list(LOKASI_MAHASISWA_PRESET.keys()),
        )
        koordinat_user = LOKASI_MAHASISWA_PRESET[nama_lokasi]

    with col_input2:
        radius_cari = st.slider(
            "📏 Radius Pencarian Maksimal (meter):",
            min_value=100,
            max_value=600,
            value=450,
            step=50,
        )

    with col_input3:
        prioritas = st.selectbox(
            "⚖️ Prioritas Rekomendasi:",
            options=[
                "Seimbang (Waktu Antre + Jarak Jalan)",
                "Utamakan Antrean Paling Cepat",
                "Utamakan Jarak Paling Dekat",
            ],
        )

    if prioritas == "Utamakan Antrean Paling Cepat":
        bobot_tunggu, bobot_jalan = 1.8, 0.6
    elif prioritas == "Utamakan Jarak Paling Dekat":
        bobot_tunggu, bobot_jalan = 0.6, 1.8
    else:
        bobot_tunggu, bobot_jalan = 1.0, 1.0

    rekomendasi_list = rekomendasikan_cafe(
        cafes=cafes,
        lokasi_user=koordinat_user,
        radius_maks_meter=float(radius_cari),
        bobot_waktu_tunggu=bobot_tunggu,
        bobot_waktu_jalan=bobot_jalan,
    )

    if not rekomendasi_list:
        st.warning("Tidak ada cafe dalam radius tersebut. Coba perbesar radius pencarian.")
    else:
        terbaik = rekomendasi_list[0]
        st.success(
            f"🏆 **Rekomendasi Terbaik Saat Ini: {terbaik['nama']}** — "
            f"Estimasi total waktu sampai dilayani **{terbaik['total_waktu_sampai_dilayani_menit']} menit** "
            f"({terbaik['waktu_jalan_menit']} menit jalan kaki + {terbaik['estimasi_tunggu_menit']} menit antre)."
        )

        # Tampilkan tabel perbandingan seluruh cafe dalam radius
        tabel_rekomendasi = [
            {
                "Peringkat": f"#{i + 1}",
                "Nama Cafe": item["nama"],
                "Status": f"{item['emoji_kepadatan']} {item['status_kepadatan']}",
                "Antrean (Orang)": item["jumlah_antrean"],
                "Kasir Aktif": item["kasir_aktif"],
                "Estimasi Antre (Menit)": item["estimasi_tunggu_menit"],
                "Jarak (Meter)": item["jarak_meter"],
                "Waktu Jalan (Menit)": item["waktu_jalan_menit"],
                "Total Waktu Efektif (Menit)": item["total_waktu_sampai_dilayani_menit"],
            }
            for i, item in enumerate(rekomendasi_list)
        ]
        st.dataframe(tabel_rekomendasi, use_container_width=True, hide_index=True)


def halaman_deteksi_kamera(cafes: list[dict]) -> None:
    """Halaman Automatic Queue Detection: Deteksi jumlah orang via Video (.mp4), Webcam, atau Simulasi."""
    st.title("📹 Automatic Queue Detection (Kamera & Computer Vision)")
    st.write(
        "Mendeteksi serta menghitung jumlah orang yang sedang mengantre secara otomatis menggunakan "
        "**OpenCV & YOLOv8**, lalu memperbarui data antrean dan estimasi waktu tunggu cafe secara *real-time*."
    )

    col_kiri, col_kanan = st.columns([1, 2])

    with col_kiri:
        nama_ke_id = {c["nama"]: c["id"] for c in cafes}
        pilihan_nama_cafe = st.selectbox("Pilih Cafe yang Dipantau Kamera:", list(nama_ke_id.keys()))
        cafe_id_aktif = nama_ke_id[pilihan_nama_cafe]
        cafe_obj = next(c for c in cafes if c["id"] == cafe_id_aktif)

        sumber_input = st.radio(
            "Pilih Sumber Input Kamera:",
            [
                "🎬 Upload / File Video Rekaman (.mp4)",
                "📷 Ambil Foto / Frame Webcam Laptop",
                "🧪 Mode Simulasi Cepat (Slider Uji Coba)",
            ],
        )

        st.markdown("##### Pengaturan Area Antrean (ROI)")
        roi_x1 = st.slider("Batas Kiri ROI", 0.0, 0.45, 0.10, 0.05)
        roi_x2 = st.slider("Batas Kanan ROI", 0.55, 1.0, 0.90, 0.05)
        roi_ratios = (roi_x1, 0.12, roi_x2, 0.92)

    with col_kanan:
        detector = get_detector()
        if not YOLO_AVAILABLE:
            st.warning(
                "Library `ultralytics` belum terinstal di environment ini. "
                "Jalankan `pip install ultralytics opencv-python` untuk mengaktifkan deteksi YOLOv8 asli."
            )

        jumlah_terdeteksi = cafe_obj["jumlah_antrean"]

        if sumber_input == "🎬 Upload / File Video Rekaman (.mp4)":
            uploaded_video = st.file_uploader(
                "Unggah video rekaman antrean cafe (.mp4 / .mov / .avi)",
                type=["mp4", "mov", "avi"],
            )
            if uploaded_video is not None:
                tfile = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
                tfile.write(uploaded_video.read())
                cap = cv2.VideoCapture(tfile.name)

                frame_placeholder = st.empty()
                metric_placeholder = st.empty()
                jalankan_video = st.button("▶️ Mulai Deteksi Video & Sinkronkan Antrean", type="primary")

                if jalankan_video:
                    frame_idx = 0
                    while cap.isOpened():
                        ret, frame = cap.read()
                        if not ret:
                            break
                        frame_idx += 1
                        # Proses setiap 5 frame agar pemutaran lancar
                        if frame_idx % 5 != 0:
                            continue

                        annotated_rgb, jumlah_terdeteksi = detector.deteksi_frame(
                            frame, roi_ratios=roi_ratios
                        )
                        frame_placeholder.image(
                            annotated_rgb,
                            caption=f"Frame #{frame_idx} — Terdeteksi {jumlah_terdeteksi} orang di area antrean",
                            use_container_width=True,
                        )
                        estimasi = hitung_waktu_tunggu(
                            jumlah_terdeteksi,
                            cafe_obj["rata_waktu_layanan_menit"],
                            cafe_obj["kasir_aktif"],
                        )
                        metric_placeholder.info(
                            f"📡 **Live Output:** {jumlah_terdeteksi} orang mengantre | "
                            f"**Estimasi Waktu Tunggu:** {estimasi} menit"
                        )

                    cap.release()
                    update_cafe_queue(cafe_id_aktif, jumlah_terdeteksi)
                    st.success(
                        f"Selesai memproses video! Data antrean **{pilihan_nama_cafe}** "
                        f"diperbarui menjadi **{jumlah_terdeteksi} orang**."
                    )
            else:
                st.info("Silakan unggah file video `.mp4` untuk menjalankan deteksi YOLOv8 per frame.")

        elif sumber_input == "📷 Ambil Foto / Frame Webcam Laptop":
            img_file = st.camera_input("Arahkan webcam ke area simulasi antrean:")
            if img_file is not None:
                file_bytes = np.asarray(bytearray(img_file.read()), dtype=np.uint8)
                frame_bgr = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
                annotated_rgb, jumlah_terdeteksi = detector.deteksi_frame(
                    frame_bgr, roi_ratios=roi_ratios
                )
                st.image(
                    annotated_rgb,
                    caption=f"Hasil Deteksi Webcam: {jumlah_terdeteksi} orang",
                    use_container_width=True,
                )
                if st.button("💾 Simpan Hasil Deteksi Webcam ke Database Cafe", type="primary"):
                    update_cafe_queue(cafe_id_aktif, jumlah_terdeteksi)
                    st.success(
                        f"Antrean **{pilihan_nama_cafe}** berhasil diperbarui menjadi **{jumlah_terdeteksi} orang**!"
                    )

        else:
            jumlah_simulasi = st.slider(
                "Simulasikan Jumlah Orang Terdeteksi Kamera:",
                min_value=0,
                max_value=25,
                value=int(cafe_obj["jumlah_antrean"]),
            )
            frame_sim = buat_frame_simulasi(jumlah_orang=jumlah_simulasi)
            st.image(frame_sim, caption="Preview Visualisasi ROI Kamera Antrean", use_container_width=True)

            if st.button("💾 Update Jumlah Antrean ke Platform", type="primary"):
                update_cafe_queue(cafe_id_aktif, jumlah_simulasi)
                st.success(
                    f"Data antrean **{pilihan_nama_cafe}** berhasil diperbarui menjadi **{jumlah_simulasi} orang**!"
                )


def halaman_analytics_dan_pengelola(cafes: list[dict]) -> None:
    """Halaman Peak Hour Analytics & Panel Kontrol Operasional Pengelola Cafe."""
    st.title("📊 Peak Hour Analytics & Dashboard Pengelola Cafe")

    # --- BAGIAN 1: Panel Kontrol Operasional Kasir ---
    with st.expander("⚙️ Panel Operasional Pengelola Cafe (Update Kasir Aktif & Waktu Layanan)", expanded=False):
        nama_ke_obj = {c["nama"]: c for c in cafes}
        nama_dipilih = st.selectbox("Pilih Cafe Anda:", list(nama_ke_obj.keys()), key="manage_cafe")
        cafe_target = nama_ke_obj[nama_dipilih]

        c1, c2 = st.columns(2)
        with c1:
            kasir_baru = st.number_input(
                "Jumlah Kasir Aktif Saat Ini:",
                min_value=1,
                max_value=int(cafe_target["total_kasir"]),
                value=int(cafe_target["kasir_aktif"]),
            )
        with c2:
            antrean_manual = st.number_input(
                "Koreksi Jumlah Antrean Saat Ini:",
                min_value=0,
                max_value=100,
                value=int(cafe_target["jumlah_antrean"]),
            )

        if st.button("Simpan Perubahan Operasional"):
            update_cafe_queue(
                cafe_id=cafe_target["id"],
                jumlah_antrean_baru=int(antrean_manual),
                kasir_aktif_baru=int(kasir_baru),
            )
            st.success(f"Status operasional **{nama_dipilih}** berhasil diperbarui!")

    # --- BAGIAN 2: Peak Hour Analytics ---
    st.subheader("Analisis Pola Keramaian & Jam Sibuk (Peak Hour Analytics)")

    pilihan_filter = {"Semua Cafe (Gabungan Kampus)": "SEMUA"}
    for c in cafes:
        pilihan_filter[c["nama"]] = c["id"]

    label_filter = st.selectbox("Filter Data Analitik Cafe:", list(pilihan_filter.keys()))
    df_history = load_history_df(cafe_id=pilihan_filter[label_filter])
    ringkasan = ringkasan_peak_hour(df_history)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("⏰ Jam Tersibuk (Peak Hour)", ringkasan["jam_tersibuk"])
    m2.metric("👥 Rata-rata Antrean Jam Sibuk", f"{ringkasan['rata_antrean_jam_tersibuk']} orang")
    m3.metric("📅 Hari Terpadat (Peak Day)", ringkasan["hari_terpadat"])
    m4.metric("📈 Rata-rata Antrean Harian", f"{ringkasan['rata_antrean_keseluruhan']} orang")

    col_chart1, col_chart2 = st.columns(2)

    with col_chart1:
        df_jam = agregasi_antrean_per_jam(df_history)
        if not df_jam.empty:
            fig_jam = px.bar(
                df_jam,
                x="jam_label",
                y="rata_rata_antrean",
                title="Rata-rata Jumlah Antrean Berdasarkan Jam",
                labels={"jam_label": "Jam Operasional", "rata_rata_antrean": "Rata-rata Orang Mengantre"},
                color="rata_rata_antrean",
                color_continuous_scale="YlOrRd",
            )
            st.plotly_chart(fig_jam, use_container_width=True)

    with col_chart2:
        df_hari = agregasi_antrean_per_hari(df_history)
        if not df_hari.empty:
            fig_hari = px.line(
                df_hari,
                x="hari",
                y=["rata_rata_antrean", "puncak_antrean"],
                markers=True,
                title="Perbandingan Tingkat Keramaian Antar Hari",
                labels={"value": "Jumlah Orang", "hari": "Hari", "variable": "Metrik"},
            )
            st.plotly_chart(fig_hari, use_container_width=True)


def main() -> None:
    menu = render_sidebar()
    cafes = load_cafes()

    if menu == "🎓 Portal Mahasiswa (Live & Rekomendasi)":
        halaman_portal_mahasiswa(cafes)
    elif menu == "📹 Automatic Queue Detection (Kamera/Video)":
        halaman_deteksi_kamera(cafes)
    else:
        halaman_analytics_dan_pengelola(cafes)


if __name__ == "__main__":
    main()
