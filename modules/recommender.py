"""
Modul Smart Cafe Recommendation (modules/recommender.py)
--------------------------------------------------------
Memberikan rekomendasi cafe alternatif berdasarkan estimasi waktu tunggu
dan jarak dari lokasi mahasiswa saat ini di lingkungan kampus.
"""

import math
from modules.predictor import perkaya_info_cafe

# Daftar titik lokasi populer mahasiswa di kampus (koordinat relatif dalam meter)
LOKASI_MAHASISWA_PRESET = {
    "Gedung Lama Fasilkom": (110, 140),
    "Gedung Baru Fasilkom": (145, 175),
    "Gedung RIK": (215, 115),
    "Perpustakaan Pusat UI": (310, 250),
    "Stasiun UI / Halte Bikun": (180, 220),
    "Fakultas Ilmu Pengetahuan Budaya (FIB)": (400, 290),
}

# Kecepatan rata-rata jalan kaki mahasiswa: ~70 meter per menit
KECEPATAN_JALAN_METER_PER_MENIT = 70.0


def hitung_jarak_meter(coord_a: tuple[float, float], coord_b: tuple[float, float]) -> float:
    """Menghitung jarak Euclidean (dalam meter) antara lokasi mahasiswa dan cafe."""
    dx = coord_a[0] - coord_b[0]
    dy = coord_a[1] - coord_b[1]
    return round(math.hypot(dx, dy), 1)


def rekomendasikan_cafe(
    cafes: list[dict],
    lokasi_user: tuple[float, float],
    radius_maks_meter: float = 500.0,
    bobot_waktu_tunggu: float = 1.0,
    bobot_waktu_jalan: float = 1.0,
) -> list[dict]:
    """
    Mengurutkan cafe terbaik berdasarkan total waktu efektif (waktu tunggu + waktu jalan kaki)
    di dalam radius pencarian pengguna.

    Parameter:
    - cafes: daftar dictionary data cafe
    - lokasi_user: tuple (x, y) posisi pengguna
    - radius_maks_meter: batas jarak pencarian cafe (meter)
    - bobot_waktu_tunggu: prioritas terhadap singkatnya antrean
    - bobot_waktu_jalan: prioritas terhadap dekatnya jarak cafe
    """
    hasil_rekomendasi = []

    for cafe in cafes:
        info = perkaya_info_cafe(cafe)
        coord_cafe = (info.get("x_coord", 0), info.get("y_coord", 0))
        jarak_m = hitung_jarak_meter(lokasi_user, coord_cafe)

        if jarak_m <= radius_maks_meter:
            waktu_jalan_menit = round(jarak_m / KECEPATAN_JALAN_METER_PER_MENIT, 1)
            total_waktu_menit = round(info["estimasi_tunggu_menit"] + waktu_jalan_menit, 1)

            # Skor semakin kecil semakin direkomendasikan
            skor = round(
                (info["estimasi_tunggu_menit"] * bobot_waktu_tunggu)
                + (waktu_jalan_menit * bobot_waktu_jalan),
                2,
            )

            info["jarak_meter"] = jarak_m
            info["waktu_jalan_menit"] = waktu_jalan_menit
            info["total_waktu_sampai_dilayani_menit"] = total_waktu_menit
            info["skor_rekomendasi"] = skor
            hasil_rekomendasi.append(info)

    # Urutkan dari skor terkecil (paling cepat dilayani & terdekat)
    hasil_rekomendasi.sort(key=lambda item: item["skor_rekomendasi"])
    return hasil_rekomendasi
