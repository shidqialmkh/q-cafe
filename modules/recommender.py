"""Perhitungan jarak jalan kaki dan pemeringkatan gerai berdasarkan waktu tunggu serta waktu tempuh."""

from __future__ import annotations

import math
from modules.predictor import perkaya_info_cafe

# Koordinat relatif dalam satuan meter untuk simulasi peta kampus.
LOKASI_MAHASISWA_PRESET: dict[str, tuple[float, float]] = {
    "Gedung Lama Fasilkom": (110.0, 140.0),
    "Gedung Baru Fasilkom": (145.0, 175.0),
    "Gedung RIK": (215.0, 115.0),
    "Perpustakaan Pusat UI": (310.0, 250.0),
    "Stasiun UI / Halte Bikun": (180.0, 220.0),
    "Fakultas Ilmu Pengetahuan Budaya (FIB)": (400.0, 290.0),
}

# Rata-rata kecepatan jalan kaki santai di jalur pejalan kaki kampus (~4.2 km/jam).
KECEPATAN_JALAN_METER_PER_MENIT = 70.0


def hitung_jarak_meter(coord_a: tuple[float, float], coord_b: tuple[float, float]) -> float:
    dx = coord_a[0] - coord_b[0]
    dy = coord_a[1] - coord_b[1]
    return round(math.hypot(dx, dy), 1)


def cari_gerai_terdekat(
    cafes: list[dict],
    lokasi_user: tuple[float, float],
) -> dict | None:
    """Kembalikan gerai dengan jarak terpendek tanpa batas radius untuk pesan panduan saat filter kosong."""
    if not cafes:
        return None
    kandidat = []
    for cafe in cafes:
        coord_cafe = (float(cafe.get("x_coord", 0)), float(cafe.get("y_coord", 0)))
        jarak_m = hitung_jarak_meter(lokasi_user, coord_cafe)
        salinan = dict(cafe)
        salinan["jarak_meter"] = jarak_m
        kandidat.append(salinan)
    return min(kandidat, key=lambda item: item["jarak_meter"])


def rekomendasikan_cafe(
    cafes: list[dict],
    lokasi_user: tuple[float, float],
    radius_maks_meter: float = 500.0,
    bobot_waktu_tunggu: float = 1.0,
    bobot_waktu_jalan: float = 1.0,
) -> list[dict]:
    """Urutkan gerai dalam radius berdasarkan skor terendah (kombinasi terbobot waktu jalan dan antre)."""
    hasil_rekomendasi: list[dict] = []

    for cafe in cafes:
        info = perkaya_info_cafe(cafe)
        coord_cafe = (float(info.get("x_coord", 0)), float(info.get("y_coord", 0)))
        jarak_m = hitung_jarak_meter(lokasi_user, coord_cafe)

        if jarak_m <= radius_maks_meter:
            waktu_jalan_menit = round(jarak_m / KECEPATAN_JALAN_METER_PER_MENIT, 1)
            total_waktu_menit = round(info["estimasi_tunggu_menit"] + waktu_jalan_menit, 1)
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

    hasil_rekomendasi.sort(
        key=lambda item: (item["skor_rekomendasi"], item["total_waktu_sampai_dilayani_menit"])
    )
    return hasil_rekomendasi
