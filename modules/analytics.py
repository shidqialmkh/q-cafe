"""
Modul Peak Hour Analytics (modules/analytics.py)
------------------------------------------------
Menganalisis data riwayat antrean dari queue_history.csv untuk mengidentifikasi:
1. Jam dengan antrean paling panjang (Peak Hour)
2. Hari dengan tingkat kepadatan tertinggi (Peak Day)
3. Rata-rata jumlah orang yang mengantre pada setiap periode
4. Perbandingan tingkat keramaian antar hari
"""

import pandas as pd
from modules.database import HISTORY_FILE

URUTAN_HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]


def load_history_df(cafe_id: str | None = None) -> pd.DataFrame:
    """Membaca data riwayat antrean ke dalam Pandas DataFrame."""
    if not HISTORY_FILE.exists():
        return pd.DataFrame(
            columns=["timestamp", "cafe_id", "nama_cafe", "hari", "jam", "jumlah_antrean"]
        )

    df = pd.read_csv(HISTORY_FILE)
    if cafe_id and cafe_id != "SEMUA":
        df = df[df["cafe_id"] == cafe_id]
    return df


def ringkasan_peak_hour(df: pd.DataFrame) -> dict:
    """
    Menghasilkan metrik utama Peak Hour Analytics:
    - jam_tersibuk: jam (misal '12:00') dengan rata-rata antrean tertinggi
    - rata_antrean_jam_tersibuk: rata-rata orang pada jam tersibuk
    - hari_terpadat: nama hari dengan rata-rata antrean tertinggi
    - rata_antrean_keseluruhan: rata-rata antrean sepanjang waktu
    """
    if df.empty:
        return {
            "jam_tersibuk": "-",
            "rata_antrean_jam_tersibuk": 0.0,
            "hari_terpadat": "-",
            "rata_antrean_keseluruhan": 0.0,
        }

    rata_per_jam = df.groupby("jam")["jumlah_antrean"].mean()
    jam_max = int(rata_per_jam.idxmax())
    nilai_jam_max = float(rata_per_jam.max())

    rata_per_hari = df.groupby("hari")["jumlah_antrean"].mean()
    hari_max = str(rata_per_hari.idxmax())

    return {
        "jam_tersibuk": f"{jam_max:02d}:00",
        "rata_antrean_jam_tersibuk": round(nilai_jam_max, 1),
        "hari_terpadat": hari_max,
        "rata_antrean_keseluruhan": round(float(df["jumlah_antrean"].mean()), 1),
    }


def agregasi_antrean_per_jam(df: pd.DataFrame) -> pd.DataFrame:
    """Menghitung rata-rata jumlah antrean untuk setiap jam operasional."""
    if df.empty:
        return pd.DataFrame(columns=["jam_label", "rata_rata_antrean"])

    grouped = (
        df.groupby("jam", as_index=False)["jumlah_antrean"]
        .mean()
        .rename(columns={"jumlah_antrean": "rata_rata_antrean"})
    )
    grouped["rata_rata_antrean"] = grouped["rata_rata_antrean"].round(1)
    grouped["jam_label"] = grouped["jam"].apply(lambda h: f"{int(h):02d}:00")
    return grouped


def agregasi_antrean_per_hari(df: pd.DataFrame) -> pd.DataFrame:
    """Menghitung rata-rata dan puncak antrean untuk setiap hari."""
    if df.empty:
        return pd.DataFrame(columns=["hari", "rata_rata_antrean", "puncak_antrean"])

    grouped = (
        df.groupby("hari", as_index=False)["jumlah_antrean"]
        .agg(rata_rata_antrean="mean", puncak_antrean="max")
    )
    grouped["rata_rata_antrean"] = grouped["rata_rata_antrean"].round(1)
    grouped["urutan"] = grouped["hari"].apply(
        lambda h: URUTAN_HARI.index(h) if h in URUTAN_HARI else 99
    )
    grouped = grouped.sort_values("urutan").drop(columns=["urutan"])
    return grouped
