"""Agregasi riwayat antrean per jam dan per hari untuk analisis jam sibuk."""

from __future__ import annotations

import pandas as pd
from modules.database import HISTORY_FILE

URUTAN_HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
KOLOM_WAJIB = {"timestamp", "cafe_id", "nama_cafe", "hari", "jam", "jumlah_antrean"}


def load_history_df_safe(cafe_id: str | None = None) -> tuple[pd.DataFrame, str | None]:
    """Baca CSV riwayat antrean dan kembalikan pesan galat jika skema berkas tidak sesuai."""
    kolom_default = ["timestamp", "cafe_id", "nama_cafe", "hari", "jam", "jumlah_antrean"]
    if not HISTORY_FILE.exists():
        return pd.DataFrame(columns=kolom_default), None

    try:
        df = pd.read_csv(HISTORY_FILE)
    except Exception as exc:
        return pd.DataFrame(columns=kolom_default), f"Gagal membaca data/queue_history.csv: {exc}"

    if not KOLOM_WAJIB.issubset(set(df.columns)):
        kurang = ", ".join(sorted(KOLOM_WAJIB - set(df.columns)))
        return (
            pd.DataFrame(columns=kolom_default),
            f"Kolom wajib tidak ditemukan pada data/queue_history.csv: {kurang}",
        )

    df = df.copy()
    df["jam"] = pd.to_numeric(df["jam"], errors="coerce")
    df["jumlah_antrean"] = pd.to_numeric(df["jumlah_antrean"], errors="coerce")
    df = df.dropna(subset=["jam", "jumlah_antrean", "hari", "cafe_id"])
    df["jam"] = df["jam"].astype(int)

    if cafe_id and cafe_id != "SEMUA":
        df = df[df["cafe_id"] == cafe_id]

    return df, None


def load_history_df(cafe_id: str | None = None) -> pd.DataFrame:
    df, _ = load_history_df_safe(cafe_id=cafe_id)
    return df


def _normalisasi_slot_per_jam(df: pd.DataFrame) -> pd.DataFrame:
    """Dirata-ratakan per (cafe_id, tanggal, jam) lebih dulu agar klik simpan beruntun tidak mendistorsi rata-rata."""
    if df.empty:
        return df
    kerja = df.copy()
    parsed_ts = pd.to_datetime(kerja["timestamp"], errors="coerce")
    kerja["slot_tanggal"] = parsed_ts.dt.strftime("%Y-%m-%d").fillna(kerja["hari"].astype(str))
    slot = kerja.groupby(
        ["cafe_id", "slot_tanggal", "hari", "jam"],
        as_index=False,
    )["jumlah_antrean"].mean()
    return slot


def ringkasan_peak_hour(df: pd.DataFrame) -> dict[str, str | float | int]:
    if df.empty:
        return {
            "jam_tersibuk": "-",
            "jam_terlengang": "-",
            "rata_antrean_jam_tersibuk": 0.0,
            "hari_terpadat": "-",
            "rata_antrean_keseluruhan": 0.0,
            "jumlah_catatan": 0,
        }

    slot = _normalisasi_slot_per_jam(df)
    rata_per_jam = slot.groupby("jam")["jumlah_antrean"].mean()
    jam_max = int(rata_per_jam.idxmax())
    jam_min = int(rata_per_jam.idxmin())
    nilai_jam_max = float(rata_per_jam.max())

    rata_per_hari = slot.groupby("hari")["jumlah_antrean"].mean()
    hari_max = str(rata_per_hari.idxmax())

    return {
        "jam_tersibuk": f"{jam_max:02d}:00",
        "jam_terlengang": f"{jam_min:02d}:00",
        "rata_antrean_jam_tersibuk": round(nilai_jam_max, 1),
        "hari_terpadat": hari_max,
        "rata_antrean_keseluruhan": round(float(slot["jumlah_antrean"].mean()), 1),
        "jumlah_catatan": int(len(df)),
    }


def agregasi_antrean_per_jam(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["jam", "jam_label", "rata_rata_antrean", "puncak_antrean"])

    slot = _normalisasi_slot_per_jam(df)
    grouped = (
        slot.groupby("jam", as_index=False)["jumlah_antrean"]
        .agg(rata_rata_antrean="mean", puncak_antrean="max")
        .sort_values("jam")
    )
    grouped["rata_rata_antrean"] = grouped["rata_rata_antrean"].round(1)
    grouped["puncak_antrean"] = grouped["puncak_antrean"].round(0).astype(int)
    grouped["jam_label"] = grouped["jam"].apply(lambda h: f"{int(h):02d}:00")
    return grouped


def agregasi_antrean_per_hari(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["hari", "rata_rata_antrean", "puncak_antrean"])

    slot = _normalisasi_slot_per_jam(df)
    grouped = (
        slot.groupby("hari", as_index=False)["jumlah_antrean"]
        .agg(rata_rata_antrean="mean", puncak_antrean="max")
    )
    grouped["rata_rata_antrean"] = grouped["rata_rata_antrean"].round(1)
    grouped["puncak_antrean"] = grouped["puncak_antrean"].round(0).astype(int)
    grouped["urutan"] = grouped["hari"].apply(
        lambda h: URUTAN_HARI.index(h) if h in URUTAN_HARI else 99
    )
    grouped = grouped.sort_values("urutan").drop(columns=["urutan"])
    return grouped
