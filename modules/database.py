"""
Modul Database (modules/database.py)
------------------------------------
Bertanggung jawab untuk membaca dan menyimpan data kondisi antrean cafe
ke dalam file JSON dan mencatat riwayat antrean ke CSV untuk analitik.
"""

import json
import csv
from pathlib import Path
from datetime import datetime

# Path ke folder data
BASE_DIR = Path(__file__).resolve().parent.parent
CAFES_FILE = BASE_DIR / "data" / "cafes.json"
HISTORY_FILE = BASE_DIR / "data" / "queue_history.csv"

HARI_INDONESIA = {
    0: "Senin",
    1: "Selasa",
    2: "Rabu",
    3: "Kamis",
    4: "Jumat",
    5: "Sabtu",
    6: "Minggu",
}


def load_cafes() -> list[dict]:
    """Membaca daftar seluruh cafe beserta status antreannya dari file JSON."""
    if not CAFES_FILE.exists():
        return []
    with open(CAFES_FILE, mode="r", encoding="utf-8") as file:
        return json.load(file)


def save_cafes(cafes: list[dict]) -> None:
    """Menyimpan daftar seluruh cafe kembali ke file JSON."""
    with open(CAFES_FILE, mode="w", encoding="utf-8") as file:
        json.dump(cafes, file, indent=2, ensure_ascii=False)


def update_cafe_queue(
    cafe_id: str,
    jumlah_antrean_baru: int,
    kasir_aktif_baru: int | None = None,
    catat_riwayat: bool = True,
) -> dict | None:
    """
    Memperbarui jumlah antrean (dan opsional jumlah kasir aktif) pada suatu cafe.
    Fungsi ini dipanggil baik oleh modul kamera (Automatic Queue Detection)
    maupun oleh dashboard pengelola cafe.
    """
    cafes = load_cafes()
    updated_cafe = None
    waktu_sekarang = datetime.now()
    timestamp_str = waktu_sekarang.strftime("%Y-%m-%d %H:%M:%S")

    for cafe in cafes:
        if cafe["id"] == cafe_id:
            cafe["jumlah_antrean"] = max(0, int(jumlah_antrean_baru))
            if kasir_aktif_baru is not None:
                cafe["kasir_aktif"] = max(1, int(kasir_aktif_baru))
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
    """Menambahkan satu baris catatan baru ke file queue_history.csv."""
    if waktu is None:
        waktu = datetime.now()

    hari_str = HARI_INDONESIA.get(waktu.weekday(), "Senin")
    jam_int = waktu.hour
    timestamp_str = waktu.strftime("%Y-%m-%d %H:%M:%S")

    file_exists = HISTORY_FILE.exists()
    with open(HISTORY_FILE, mode="a", newline="", encoding="utf-8") as csvfile:
        writer = csv.writer(csvfile)
        if not file_exists:
            writer.writerow(
                ["timestamp", "cafe_id", "nama_cafe", "hari", "jam", "jumlah_antrean"]
            )
        writer.writerow(
            [timestamp_str, cafe_id, nama_cafe, hari_str, jam_int, jumlah_antrean]
        )
