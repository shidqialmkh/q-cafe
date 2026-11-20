# ☕ Q-Cafe — Smart Campus Cafe Queue & Recommendation System

**Proyek Dasar-Dasar Pemrograman 1 (DDP1 - D) | Kelompok 2**  
Fakultas Ilmu Komputer, Universitas Indonesia — Semester Gasal 2026/2027

---

## 📌 Latar Belakang Masalah
Di lingkungan kampus, cafe dan kantin sering mengalami penumpukan antrean pada jam istirahat dan makan siang. Mahasiswa kesulitan mengetahui kondisi antrean maupun estimasi waktu tunggu sebelum datang langsung ke lokasi. Di sisi lain, pengelola cafe kesulitan memantau kepadatan antrean secara *real-time* dan menganalisis pola jam sibuk (*peak hours*).

## 💡 Solusi & 4 Fitur Utama
1. **Automatic Queue Detection (`modules/detector.py`)**: Mendeteksi serta menghitung jumlah orang yang sedang mengantre secara otomatis menggunakan **OpenCV & YOLOv8** dari video rekaman (`.mp4`), webcam laptop, maupun simulasi area antrean (*Region of Interest / ROI*).
2. **Waiting Time Prediction (`modules/predictor.py`)**: Memperkirakan waktu tunggu pelayanan berdasarkan jumlah antrean, rata-rata waktu pelayanan per pelanggan, dan jumlah kasir aktif.
3. **Smart Cafe Recommendation (`modules/recommender.py`)**: Merekomendasikan cafe alternatif terbaik berdasarkan kombinasi jarak jalan kaki dari lokasi mahasiswa dan estimasi waktu tunggu.
4. **Peak Hour Analytics (`modules/analytics.py`)**: Menganalisis riwayat antrean menggunakan **Pandas & Plotly** untuk menampilkan jam tersibuk, hari terpadat, dan grafik perbandingan keramaian antar hari.

---

## 🗂️ Struktur Folder Proyek

```text
smart-cafe-queue/
├── app.py                     # Aplikasi Web utama berbasis Streamlit
├── requirements.txt           # Daftar library Python yang dibutuhkan
├── README.md                  # Dokumentasi proyek
├── data/
│   ├── cafes.json             # Data status real-time cafe & kasir aktif
│   └── queue_history.csv      # Data riwayat antrean untuk Peak Hour Analytics
└── modules/
    ├── __init__.py
    ├── detector.py            # Fitur 1: Automatic Queue Detection (OpenCV + YOLOv8)
    ├── predictor.py           # Fitur 2: Waiting Time Prediction & status kepadatan
    ├── recommender.py         # Fitur 3: Smart Cafe Recommendation (Jarak + Waktu)
    ├── analytics.py           # Fitur 4: Peak Hour Analytics (Pandas DataFrame)
    └── database.py            # Fungsi baca/simpan JSON dan pencatatan CSV
```

---

## 👥 Pembagian Tugas Kelompok (3 Anggota)

Agar setiap anggota berkontribusi aktif di GitHub (20% bobot penilaian) dan memahami kode secara mendalam:

| Anggota | Tanggung Jawab Modul & Fitur | File Utama yang Dikerjakan |
| :--- | :--- | :--- |
| **Anggota 1** | **Computer Vision & Camera Integration**: Deteksi orang dengan YOLOv8 + OpenCV, pembatasan kotak ROI antrean, pemrosesan input `.mp4` & webcam. | `modules/detector.py` & bagian halaman kamera di `app.py` |
| **Anggota 2** | **Core Algorithm & Data Management**: Rumus *Waiting Time Prediction*, algoritma *Smart Cafe Recommendation* (perhitungan jarak & skor), serta manajemen data JSON/CSV. | `modules/predictor.py`, `modules/recommender.py`, `modules/database.py`, `data/cafes.json` |
| **Anggota 3** | **Web UI & Peak Hour Analytics**: Pengolahan data historis dengan Pandas, visualisasi grafik jam/hari sibuk dengan Plotly, dan integrasi antarmuka Streamlit. | `modules/analytics.py`, `app.py`, `data/queue_history.csv` |

---

## 🚀 Cara Menjalankan Proyek di Laptop

1. **Buat dan aktifkan Virtual Environment (disarankan):**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate   # Untuk Mac/Linux
   # atau: .venv\Scripts\activate  (Untuk Windows)
   ```

2. **Instal semua library yang dibutuhkan:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Jalankan aplikasi Web Streamlit:**
   ```bash
   streamlit run app.py
   ```
   Aplikasi akan otomatis terbuka di browser pada alamat `http://localhost:8501`.
