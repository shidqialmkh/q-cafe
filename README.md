# Q-Cafe

Q-Cafe adalah aplikasi web berbasis Streamlit untuk memantau panjang antrean gerai makan kampus, menghitung perkiraan waktu tunggu pelayanan, serta merekomendasikan gerai tercepat berdasarkan kombinasi jarak jalan kaki dan durasi antre.

## Cara Kerja

Aplikasi menggabungkan empat komponen yang saling terhubung melalui penyimpanan JSON dan CSV lokal:

1. `modules/detector.py` mendeteksi orang (`person`, kelas COCO 0) menggunakan OpenCV dan YOLOv8 pada rekaman video (`.mp4`, `.mov`, `.avi`) atau tangkapan webcam. Inferensi dijalankan pada citra murni sebelum batas *Region of Interest* (ROI) digambar, lalu posisi berdiri dihitung pada titik 80% tinggi kotak deteksi. Untuk pemrosesan video, jumlah akhir dihaluskan menggunakan median dari 10 sampel frame terakhir agar hasil tidak terdistorsi oleh kedipan deteksi pada satu frame.
2. `modules/predictor.py` memperkirakan waktu tunggu dalam satuan menit dari jumlah orang mengantre, durasi rata-rata pelayanan per orang, dan jumlah kasir aktif:
   ```text
   waktu_tunggu_menit = (jumlah_antrean * rata_waktu_layanan_menit) / kasir_aktif
   ```
3. `modules/recommender.py` menghitung jarak Euclidean dari titik keberangkatan pengguna ke setiap gerai (kecepatan jalan kaki 70 meter/menit) dan mengurutkan gerai dalam batas radius berdasarkan bobot waktu jalan serta waktu antre.
4. `modules/analytics.py` menormalisasi catatan `data/queue_history.csv` ke dalam slot `(cafe_id, tanggal, jam)` sebelum menghitung jam tersibuk, jam paling lengang, serta perbandingan rata-rata dan puncak antrean harian di Plotly.

## Struktur Direktori

```text
q-cafe/
├── app.py                     # Antarmuka web Streamlit (mode terang & gelap)
├── DESIGN.md                  # Spesifikasi visual Clean Transit Board & rasio kontras WCAG AA
├── requirements.txt           # Daftar dependensi Python
├── README.md                  # Dokumentasi repositori
├── .streamlit/
│   └── config.toml            # Konfigurasi tema dasar Streamlit
├── data/
│   ├── cafes.json             # Status antrean, kasir aktif, durasi layanan, dan sumber data
│   └── queue_history.csv      # Catatan riwayat antrean per jam
└── modules/
    ├── __init__.py
    ├── analytics.py           # Agregasi jam sibuk dan perbandingan harian
    ├── database.py            # Pembacaan/penulisan atomik JSON, pencatatan CSV, dan reset sampel
    ├── detector.py            # Deteksi YOLOv8 dalam batas ROI serta kanvas simulasi
    ├── predictor.py           # Estimasi menit tunggu dan kategori kepadatan
    └── recommender.py         # Perhitungan jarak jalan kaki dan skor rekomendasi
```

## Dataset Contoh & Label Sumber Data

Secara bawaan, `data/cafes.json` dan `data/queue_history.csv` memuat data simulasi awal untuk lima lokasi gerai di lingkungan kampus (225 baris baseline Senin sampai Jumat pukul 08:00 hingga 16:00). Setiap gerai menampilkan label asal angkanya secara terbuka di papan jadwal:

- `SIMULASI` menandakan angka bawaan contoh atau hasil uji coba dari slider simulasi ROI.
- `KAMERA` menandakan angka hasil perhitungan YOLOv8 dari berkas video atau tangkapan webcam.
- `PENGELOLA` menandakan angka yang diperbarui melalui Panel Operasional Gerai.

Tombol **Pulihkan Data Contoh** di panel samping dapat digunakan kapan saja untuk mengembalikan `data/cafes.json` ke kondisi awal.

## Menjalankan Aplikasi

1. Buat dan aktifkan *virtual environment*:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
   Pada Windows PowerShell, jalankan `.venv\Scripts\Activate.ps1`.

2. Pasang seluruh paket yang dibutuhkan:
   ```bash
   pip install -r requirements.txt
   ```
   Saat fitur deteksi dijalankan pertama kali dengan `ultralytics` terpasang, bobot `yolov8n.pt` akan dimuat otomatis. Jika `ultralytics` belum terpasang, aplikasi tetap berjalan menggunakan mode simulasi ROI.

3. Jalankan server Streamlit:
   ```bash
   streamlit run app.py
   ```
   Buka alamat lokal yang ditampilkan di terminal (umumnya `http://localhost:8501`).
