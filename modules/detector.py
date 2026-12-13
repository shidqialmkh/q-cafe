"""Deteksi jumlah orang dalam area antrean (ROI) menggunakan OpenCV dan YOLOv8."""

from __future__ import annotations

import math
import cv2
import numpy as np

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False


def normalisasi_roi(
    roi_ratios: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    """Pastikan koordinat rasio ROI berada dalam rentang [0.0, 1.0] dengan lebar dan tinggi minimal 0.1."""
    x1, y1, x2, y2 = roi_ratios
    x1 = max(0.0, min(0.85, float(x1)))
    y1 = max(0.0, min(0.85, float(y1)))
    x2 = max(x1 + 0.10, min(1.0, float(x2)))
    y2 = max(y1 + 0.10, min(1.0, float(y2)))
    return (x1, y1, x2, y2)


class QueueDetector:
    """Pendeteksi objek kelas 'person' (COCO class 0) yang dibatasi pada kotak Region of Interest."""

    def __init__(self, model_name: str = "yolov8n.pt", confidence: float = 0.4) -> None:
        self.confidence = confidence
        self.model = None
        self.load_error: str | None = None
        if YOLO_AVAILABLE:
            try:
                self.model = YOLO(model_name)
            except Exception as exc:
                self.model = None
                self.load_error = str(exc)

    def deteksi_frame(
        self,
        frame_bgr: np.ndarray,
        roi_ratios: tuple[float, float, float, float] = (0.10, 0.12, 0.90, 0.92),
    ) -> tuple[np.ndarray, int]:
        """Kembalikan tuple (frame_rgb_beranotasi, jumlah_orang_di_dalam_roi)."""
        roi = normalisasi_roi(roi_ratios)
        tinggi, lebar = frame_bgr.shape[:2]

        rx1 = int(lebar * roi[0])
        ry1 = int(tinggi * roi[1])
        rx2 = int(lebar * roi[2])
        ry2 = int(tinggi * roi[3])

        # Jalankan inferensi pada frame_bgr murni sebelum garis ROI digambar agar tidak menutupi siluet orang.
        deteksi_orang: list[tuple[int, int, int, int, float]] = []
        if self.model is not None:
            results = self.model(
                frame_bgr,
                classes=[0],
                conf=self.confidence,
                verbose=False,
            )
            for result in results:
                if result.boxes is None:
                    continue
                for box in result.boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                    conf_val = float(box.conf[0])
                    deteksi_orang.append((x1, y1, x2, y2, conf_val))

        annotated = frame_bgr.copy()
        cv2.rectangle(annotated, (rx1, ry1), (rx2, ry2), (0, 175, 255), 2)
        label_y = ry1 - 8 if ry1 >= 72 else min(tinggi - 10, ry2 + 18)
        cv2.putText(
            annotated,
            "ZONA HITUNG ANTREAN (ROI)",
            (rx1 + 6, label_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (0, 175, 255),
            2,
        )

        jumlah_antrean = 0
        for x1, y1, x2, y2, conf_val in deteksi_orang:
            # Gunakan titik 80% tinggi kotak (area kaki/berdiri) agar sesuai dengan batas lantai antrean.
            cx = (x1 + x2) // 2
            cy = int(y1 + 0.80 * (y2 - y1))
            di_dalam_roi = (rx1 <= cx <= rx2) and (ry1 <= cy <= ry2)

            if di_dalam_roi:
                jumlah_antrean += 1
                warna_kotak = (40, 210, 90)
                label = f"Antre {conf_val:.2f}"
            else:
                warna_kotak = (145, 145, 145)
                label = f"Luar {conf_val:.2f}"

            cv2.rectangle(annotated, (x1, y1), (x2, y2), warna_kotak, 2)
            cv2.circle(annotated, (cx, cy), 4, warna_kotak, -1)
            cv2.putText(
                annotated,
                label,
                (x1, max(20, y1 - 6)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                warna_kotak,
                2,
            )

        cv2.rectangle(annotated, (12, 12), (335, 52), (20, 22, 26), -1)
        cv2.putText(
            annotated,
            f"Terhitung di ROI: {jumlah_antrean} orang",
            (22, 38),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.62,
            (120, 245, 170),
            2,
        )

        annotated_rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
        return annotated_rgb, jumlah_antrean


def buat_frame_simulasi(
    jumlah_orang: int = 7,
    roi_ratios: tuple[float, float, float, float] = (0.18, 0.15, 0.92, 0.90),
    lebar: int = 760,
    tinggi: int = 420,
) -> np.ndarray:
    """Bangun pratinjau visual ROI dan kotak deteksi sintetis hingga 25 orang untuk uji coba tanpa kamera."""
    roi = normalisasi_roi(roi_ratios)
    kanvas = np.full((tinggi, lebar, 3), 32, dtype=np.uint8)

    # Meja kasir sebagai patokan arah antrean di sisi kiri.
    cv2.rectangle(kanvas, (20, 115), (105, 345), (72, 82, 96), -1)
    cv2.rectangle(kanvas, (20, 115), (105, 345), (150, 160, 175), 1)
    cv2.putText(
        kanvas,
        "KASIR",
        (32, 235),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.58,
        (240, 242, 245),
        2,
    )

    rx1 = int(lebar * roi[0])
    ry1 = int(tinggi * roi[1])
    rx2 = int(lebar * roi[2])
    ry2 = int(tinggi * roi[3])

    cv2.rectangle(kanvas, (rx1, ry1), (rx2, ry2), (0, 175, 255), 2)
    sim_label_y = ry1 - 8 if ry1 >= 72 else min(tinggi - 10, ry2 + 18)
    cv2.putText(
        kanvas,
        "PRATINJAU SIMULASI ROI",
        (rx1 + 6, sim_label_y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.52,
        (0, 175, 255),
        2,
    )

    total = max(0, min(int(jumlah_orang), 25))
    if total > 0:
        kolom_maks = max(1, min(9, int((rx2 - rx1 - 16) // 56)))
        baris_total = math.ceil(total / kolom_maks)
        ruang_x = max(1, rx2 - rx1 - 24)
        ruang_y = max(1, ry2 - ry1 - 28)
        langkah_x = ruang_x / max(1, min(total, kolom_maks))
        langkah_y = ruang_y / max(1, baris_total)
        lebar_kotak = max(24, min(42, int(langkah_x * 0.72)))
        tinggi_kotak = max(44, min(78, int(langkah_y * 0.76)))

        for idx in range(total):
            baris = idx // kolom_maks
            kolom = idx % kolom_maks
            px = int(rx1 + 12 + kolom * langkah_x)
            py = int(ry1 + 18 + baris * langkah_y)
            x_end = min(rx2 - 6, px + lebar_kotak)
            y_end = min(ry2 - 6, py + tinggi_kotak)

            cv2.rectangle(kanvas, (px, py), (x_end, y_end), (40, 210, 90), 2)
            radius_kepala = max(5, min(9, (x_end - px) // 4))
            cv2.circle(
                kanvas,
                ((px + x_end) // 2, py + radius_kepala + 6),
                radius_kepala,
                (40, 210, 90),
                -1,
            )
            cv2.putText(
                kanvas,
                f"#{idx + 1}",
                (px + 2, max(ry1 + 14, py - 4)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.38,
                (150, 245, 180),
                1,
            )

    cv2.rectangle(kanvas, (12, 12), (345, 50), (18, 20, 24), -1)
    cv2.putText(
        kanvas,
        f"Simulasi ROI: {total} orang mengantre",
        (22, 37),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.58,
        (120, 245, 170),
        2,
    )

    return cv2.cvtColor(kanvas, cv2.COLOR_BGR2RGB)
