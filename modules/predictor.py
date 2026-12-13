"""Perhitungan estimasi waktu tunggu dan klasifikasi kepadatan antrean gerai."""

from __future__ import annotations


def hitung_waktu_tunggu(
    jumlah_antrean: int,
    rata_waktu_layanan_menit: float,
    kasir_aktif: int,
) -> float:
    """Estimasi menit tunggu dengan asumsi antrean terbagi rata ke seluruh kasir aktif."""
    if jumlah_antrean <= 0 or rata_waktu_layanan_menit <= 0:
        return 0.0
    kasir_efektif = max(1, int(kasir_aktif))
    estimasi = (jumlah_antrean * float(rata_waktu_layanan_menit)) / kasir_efektif
    return round(estimasi, 1)


def tentukan_status_kepadatan(
    jumlah_antrean: int,
    kapasitas_maks: int = 20,
) -> dict[str, str | float]:
    """Klasifikasi kepadatan berbasis rasio terhadap kapasitas jalur antrean (0.0 sampai 1.0)."""
    kapasitas = max(1, int(kapasitas_maks))
    rasio = max(0.0, min(1.0, max(0, int(jumlah_antrean)) / kapasitas))

    if rasio < 0.4:
        return {
            "label": "Sepi / Lancar",
            "kode": "LANCAR",
            "tone": "lancar",
            "rasio": round(rasio, 2),
        }
    if rasio < 0.75:
        return {
            "label": "Sedang",
            "kode": "SEDANG",
            "tone": "sedang",
            "rasio": round(rasio, 2),
        }
    return {
        "label": "Padat",
        "kode": "PADAT",
        "tone": "padat",
        "rasio": round(rasio, 2),
    }


def perkaya_info_cafe(cafe: dict) -> dict:
    """Tambahkan metrik waktu tunggu dan status kepadatan ke salinan data gerai."""
    jumlah_antrean = max(0, int(cafe.get("jumlah_antrean", 0)))
    kasir_aktif = max(1, int(cafe.get("kasir_aktif", 1)))
    rata_layanan = max(0.5, float(cafe.get("rata_waktu_layanan_menit", 2.5)))

    estimasi_menit = hitung_waktu_tunggu(
        jumlah_antrean=jumlah_antrean,
        rata_waktu_layanan_menit=rata_layanan,
        kasir_aktif=kasir_aktif,
    )
    kepadatan = tentukan_status_kepadatan(
        jumlah_antrean=jumlah_antrean,
        kapasitas_maks=int(cafe.get("kapasitas_maks_antrean", 20)),
    )

    cafe_lengkap = dict(cafe)
    cafe_lengkap["jumlah_antrean"] = jumlah_antrean
    cafe_lengkap["kasir_aktif"] = kasir_aktif
    cafe_lengkap["rata_waktu_layanan_menit"] = round(rata_layanan, 1)
    cafe_lengkap["estimasi_tunggu_menit"] = estimasi_menit
    cafe_lengkap["status_kepadatan"] = str(kepadatan["label"])
    cafe_lengkap["kode_kepadatan"] = str(kepadatan["kode"])
    cafe_lengkap["tone_kepadatan"] = str(kepadatan["tone"])
    cafe_lengkap["rasio_kepadatan"] = float(kepadatan["rasio"])
    cafe_lengkap["sumber_data"] = str(cafe.get("sumber_data", "simulasi"))
    return cafe_lengkap
