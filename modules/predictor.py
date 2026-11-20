"""
Modul Waiting Time Prediction (modules/predictor.py)
----------------------------------------------------
Menghitung estimasi waktu tunggu pelanggan dan menentukan tingkat kepadatan
antrean berdasarkan jumlah orang mengantre, rata-rata waktu layanan, dan
jumlah kasir yang sedang aktif.
"""


def hitung_waktu_tunggu(
    jumlah_antrean: int,
    rata_waktu_layanan_menit: float,
    kasir_aktif: int,
) -> float:
    """
    Menghitung estimasi waktu tunggu (dalam menit).

    Rumus:
        Waktu Tunggu = (Jumlah Antrean * Rata-rata Waktu Layanan) / Jumlah Kasir Aktif
    """
    if jumlah_antrean <= 0:
        return 0.0
    kasir_efektif = max(1, kasir_aktif)
    estimasi = (jumlah_antrean * rata_waktu_layanan_menit) / kasir_efektif
    return round(estimasi, 1)


def tentukan_status_kepadatan(
    jumlah_antrean: int,
    kapasitas_maks: int = 20,
) -> dict:
    """
    Menentukan kategori kepadatan antrean beserta indikator warna untuk UI.
    Mengembalikan dictionary berisi:
    - label: 'Sepi / Lancar', 'Sedang', atau 'Padat'
    - rasio: persentase kepadatan (0.0 - 1.0)
    - badge_color: warna indikator ('green', 'orange', 'red')
    """
    kapasitas = max(1, kapasitas_maks)
    rasio = min(1.0, jumlah_antrean / kapasitas)

    if rasio < 0.4:
        return {
            "label": "Sepi / Lancar",
            "rasio": round(rasio, 2),
            "badge_color": "green",
            "emoji": "🟢",
        }
    elif rasio < 0.75:
        return {
            "label": "Sedang",
            "rasio": round(rasio, 2),
            "badge_color": "orange",
            "emoji": "🟡",
        }
    else:
        return {
            "label": "Padat",
            "rasio": round(rasio, 2),
            "badge_color": "red",
            "emoji": "🔴",
        }


def perkaya_info_cafe(cafe: dict) -> dict:
    """
    Menggabungkan data mentah cafe dengan hasil perhitungan Waiting Time Prediction
    dan status kepadatan antrean.
    """
    estimasi_menit = hitung_waktu_tunggu(
        jumlah_antrean=cafe["jumlah_antrean"],
        rata_waktu_layanan_menit=cafe["rata_waktu_layanan_menit"],
        kasir_aktif=cafe["kasir_aktif"],
    )
    kepadatan = tentukan_status_kepadatan(
        jumlah_antrean=cafe["jumlah_antrean"],
        kapasitas_maks=cafe.get("kapasitas_maks_antrean", 20),
    )

    cafe_lengkap = dict(cafe)
    cafe_lengkap["estimasi_tunggu_menit"] = estimasi_menit
    cafe_lengkap["status_kepadatan"] = kepadatan["label"]
    cafe_lengkap["rasio_kepadatan"] = kepadatan["rasio"]
    cafe_lengkap["emoji_kepadatan"] = kepadatan["emoji"]
    return cafe_lengkap
