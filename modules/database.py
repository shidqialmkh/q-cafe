"""Penyimpanan status gerai pada JSON serta pencatatan riwayat antrean pada CSV."""

from __future__ import annotations

import csv
import json
import os
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CAFES_FILE = DATA_DIR / "cafes.json"
HISTORY_FILE = DATA_DIR / "queue_history.csv"

HARI_INDONESIA = {
    0: "Senin",
    1: "Selasa",
    2: "Rabu",
    3: "Kamis",
    4: "Jumat",
    5: "Sabtu",
    6: "Minggu",
}

DEFAULT_CAFES: list[dict] = [
    {
        "id": "cafe_1",
        "nama": "Kantin Fasilkom (Pacil)",
        "lokasi_gedung": "Fakultas Ilmu Komputer",
        "x_coord": 100,
        "y_coord": 150,
        "jumlah_antrean": 14,
        "kasir_aktif": 2,
        "total_kasir": 3,
        "rata_waktu_layanan_menit": 2.5,
        "kapasitas_maks_antrean": 20,
        "sumber_data": "simulasi",
        "terakhir_diperbarui": "2026-11-20 12:15:00",
    },
    {
        "id": "cafe_2",
        "nama": "Kopi & Toast Gedung Baru",
        "lokasi_gedung": "Gedung Baru Fasilkom",
        "x_coord": 140,
        "y_coord": 180,
        "jumlah_antrean": 4,
        "kasir_aktif": 2,
        "total_kasir": 2,
        "rata_waktu_layanan_menit": 3.0,
        "kapasitas_maks_antrean": 15,
        "sumber_data": "simulasi",
        "terakhir_diperbarui": "2026-11-20 12:16:00",
    },
    {
        "id": "cafe_3",
        "nama": "Cafe Perpustakaan Pusat",
        "lokasi_gedung": "Perpustakaan Pusat UI",
        "x_coord": 320,
        "y_coord": 260,
        "jumlah_antrean": 18,
        "kasir_aktif": 2,
        "total_kasir": 4,
        "rata_waktu_layanan_menit": 3.5,
        "kapasitas_maks_antrean": 25,
        "sumber_data": "simulasi",
        "terakhir_diperbarui": "2026-11-20 12:14:00",
    },
    {
        "id": "cafe_4",
        "nama": "Kantin Rumpun Ilmu Kesehatan (RIK)",
        "lokasi_gedung": "Gedung RIK",
        "x_coord": 220,
        "y_coord": 110,
        "jumlah_antrean": 6,
        "kasir_aktif": 3,
        "total_kasir": 3,
        "rata_waktu_layanan_menit": 2.0,
        "kapasitas_maks_antrean": 20,
        "sumber_data": "simulasi",
        "terakhir_diperbarui": "2026-11-20 12:17:00",
    },
    {
        "id": "cafe_5",
        "nama": "Corner Cafe FIB",
        "lokasi_gedung": "Fakultas Ilmu Pengetahuan Budaya",
        "x_coord": 410,
        "y_coord": 300,
        "jumlah_antrean": 8,
        "kasir_aktif": 2,
        "total_kasir": 2,
        "rata_waktu_layanan_menit": 2.5,
        "kapasitas_maks_antrean": 15,
        "sumber_data": "simulasi",
        "terakhir_diperbarui": "2026-11-20 12:12:00",
    },
]


def load_cafes_safe() -> tuple[list[dict], str | None]:
    """Baca daftar gerai beserta pesan galat apabila berkas JSON rusak atau gagal diakses."""
    if not CAFES_FILE.exists():
        return [], None
    try:
        with open(CAFES_FILE, mode="r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, list):
            return [], "Format data/cafes.json bukan berupa daftar JSON yang valid."
        return data, None
    except (OSError, json.JSONDecodeError) as exc:
        return [], f"Gagal membaca data/cafes.json: {exc}"


def load_cafes() -> list[dict]:
    cafes, _ = load_cafes_safe()
    return cafes


def save_cafes(cafes: list[dict]) -> None:
    """Tulis berkas JSON secara atomik melalui berkas sementara agar pembacaan serentak tidak korup."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temp_path = CAFES_FILE.with_suffix(".json.tmp")
    with open(temp_path, mode="w", encoding="utf-8") as file:
        json.dump(cafes, file, indent=2, ensure_ascii=False)
    os.replace(temp_path, CAFES_FILE)


def reset_cafes_to_default() -> list[dict]:
    """Pulihkan data/cafes.json ke konfigurasi sampel awal."""
    salinan = [dict(item) for item in DEFAULT_CAFES]
    save_cafes(salinan)
    return salinan


def update_cafe_queue(
    cafe_id: str,
    jumlah_antrean_baru: int,
    kasir_aktif_baru: int | None = None,
    rata_waktu_layanan_baru: float | None = None,
    sumber_data: str = "pengelola",
    catat_riwayat: bool = True,
) -> dict | None:
    """Perbarui antrean, kasir aktif, atau waktu layanan suatu gerai dan catat ke CSV riwayat."""
    cafes = load_cafes()
    updated_cafe = None
    waktu_sekarang = datetime.now()
    timestamp_str = waktu_sekarang.strftime("%Y-%m-%d %H:%M:%S")

    for cafe in cafes:
        if cafe.get("id") == cafe_id:
            total_kasir = max(1, int(cafe.get("total_kasir", 1)))
            cafe["jumlah_antrean"] = max(0, int(jumlah_antrean_baru))
            if kasir_aktif_baru is not None:
                cafe["kasir_aktif"] = max(1, min(total_kasir, int(kasir_aktif_baru)))
            if rata_waktu_layanan_baru is not None:
                cafe["rata_waktu_layanan_menit"] = round(
                    max(0.5, min(30.0, float(rata_waktu_layanan_baru))),
                    1,
                )
            cafe["sumber_data"] = sumber_data
            cafe["terakhir_diperbarui"] = timestamp_str
            updated_cafe = cafe
            break

    if updated_cafe:
        save_cafes(cafes)
        if catat_riwayat:
            append_queue_history(
                cafe_id=updated_cafe["id"],
                nama_cafe=updated_cafe["nama"],
                jumlah_antrean=updated_cafe["jumlah_antrean"],
                waktu=waktu_sekarang,
            )

    return updated_cafe


def append_queue_history(
    cafe_id: str,
    nama_cafe: str,
    jumlah_antrean: int,
    waktu: datetime | None = None,
) -> None:
    if waktu is None:
        waktu = datetime.now()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    hari_str = HARI_INDONESIA.get(waktu.weekday(), "Senin")
    jam_int = waktu.hour
    timestamp_str = waktu.strftime("%Y-%m-%d %H:%M:%S")

    tulis_header = (not HISTORY_FILE.exists()) or HISTORY_FILE.stat().st_size == 0
    with open(HISTORY_FILE, mode="a", newline="", encoding="utf-8") as csvfile:
        writer = csv.writer(csvfile)
        if tulis_header:
            writer.writerow(
                ["timestamp", "cafe_id", "nama_cafe", "hari", "jam", "jumlah_antrean"]
            )
        writer.writerow(
            [timestamp_str, cafe_id, nama_cafe, hari_str, jam_int, max(0, int(jumlah_antrean))]
        )
