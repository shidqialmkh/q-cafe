"""
Modul Automatic Queue Detection (modules/detector.py)
-----------------------------------------------------
Menggunakan OpenCV dan YOLOv8 (ultralytics) untuk mendeteksi dan menghitung
jumlah orang ('person', class ID 0 pada dataset COCO) yang berada di dalam
area antrean (Region of Interest / ROI) dari video (.mp4) maupun Webcam.
"""

from __future__ import annotations
import cv2
import numpy as np

# Coba import YOLO dari ultralytics; jika belum terinstal, sediakan mode fallback
try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False


class QueueDetector:
    """
    Kelas pendeteksi jumlah orang dalam antrean menggunakan YOLOv8.
    Mendukung pembatasan area hitung (Region of Interest / ROI) agar hanya
    orang yang berada di jalur antrean kasir yang dihitung.
    """

    def __init__(self, model_name: str = "yolov8n.pt", confidence: float = 0.4) -> None:
        self.confidence = confidence
        self.model = None
        if YOLO_AVAILABLE:
            try:
                self.model = YOLO(model_name)
            except Exception:
                self.model = None

    def deteksi_frame(
        self,
        frame_bgr: np.ndarray,
        roi_ratios: tuple[float, float, float, float] = (0.1, 0.15, 0.9, 0.9),
    ) -> tuple[np.ndarray, int]:
        """
        Mendeteksi orang di dalam satu frame video/kamera.

        Parameter:
        - frame_bgr: gambar frame dalam format BGR (OpenCV)
        - roi_ratios: (x1_ratio, y1_ratio, x2_ratio, y2_ratio) batas kotak area antrean

        Mengembalikan:
        - annotated_rgb: gambar frame beranotasi kotak deteksi (format RGB untuk Streamlit)
        - jumlah_orang_di_roi: jumlah orang yang terdeteksi di dalam area antrean
        """
        annotated = frame_bgr.copy()
        tinggi, lebar = annotated.shape[:2]

        # Hitung koordinat piksel area antrean (ROI)
        rx1 = int(lebar * roi_ratios[0])
        ry1 = int(tinggi * roi_ratios[1])
        rx2 = int(lebar * roi_ratios[2])
        ry2 = int(tinggi * roi_ratios[3])

        # Gambar kotak area antrean (ROI) berwarna biru/cyan
        cv2.rectangle(annotated, (rx1, ry1), (rx2, ry2), (255, 180, 0), 2)
        cv2.putText(
            annotated,
            "AREA ANTREAN (ROI)",
            (rx1 + 8, max(25, ry1 - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 180, 0),
            2,
        )

        jumlah_antrean = 0

        if self.model is not None:
            # Jalankan inferensi YOLOv8 khusus class 0 ('person')
            results = self.model(
                annotated,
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

                    # Titik tengah bawah (posisi berdiri orang) atau pusat badan
                    cx = (x1 + x2) // 2
                    cy = (y1 + y2) // 2

                    di_dalam_roi = (rx1 <= cx <= rx2) and (ry1 <= cy <= ry2)

                    if di_dalam_roi:
                        jumlah_antrean += 1
                        warna_kotak = (0, 220, 80)  # Hijau: terhitung dalam antrean
                        label = f"Mengantre ({conf_val:.2f})"
                    else:
                        warna_kotak = (140, 140, 140)  # Abu-abu: di luar area antrean
                        label = f"Luar Area ({conf_val:.2f})"

                    cv2.rectangle(annotated, (x1, y1), (x2, y2), warna_kotak, 2)
                    cv2.circle(annotated, (cx, cy), 4, warna_kotak, -1)
                    cv2.putText(
                        annotated,
                        label,
                        (x1, max(20, y1 - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        warna_kotak,
                        2,
                    )

        # Tampilkan banner total antrean di pojok kiri atas frame
        cv2.rectangle(annotated, (12, 12), (310, 56), (25, 25, 25), -1)
        cv2.putText(
            annotated,
            f"Terdeteksi Mengantre: {jumlah_antrean} orang",
            (22, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (0, 255, 150),
            2,
        )

        annotated_rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
        return annotated_rgb, jumlah_antrean


def buat_frame_simulasi(jumlah_orang: int = 7, lebar: int = 720, tinggi: int = 420) -> np.ndarray:
    """
    Membuat gambar visualisasi simulasi kamera antrean apabila pengguna belum
    mengunggah file video (.mp4) atau tidak menyalakan webcam.
    """
    kanvas = np.full((tinggi, lebar, 3), 38, dtype=np.uint8)

    # Gambar meja kasir di sebelah kiri
    cv2.rectangle(kanvas, (35, 110), (130, 340), (70, 120, 190), -1)
    cv2.putText(
        kanvas,
        "KASIR",
        (52, 230),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (255, 255, 255),
        2,
    )

    # Gambar kotak ROI area antrean
    rx1, ry1, rx2, ry2 = 150, 80, 680, 360
    cv2.rectangle(kanvas, (rx1, ry1), (rx2, ry2), (255, 180, 0), 2)
    cv2.putText(
        kanvas,
        "SIMULASI KAMERA CCTV - AREA ANTREAN (ROI)",
        (rx1 + 10, ry1 - 10),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (255, 180, 0),
        2,
    )

    # Gambar siluet/kotak bounding box pelanggan yang sedang mengantre
    kapasitas_tampil = min(jumlah_orang, 14)
    for idx in range(kapasitas_tampil):
        baris = idx // 7
        kolom = idx % 7
        px = 175 + kolom * 70
        py = 130 + baris * 115

        # Bounding box hijau ala YOLO
        cv2.rectangle(kanvas, (px, py), (px + 48, py + 88), (0, 220, 80), 2)
        cv2.circle(kanvas, (px + 24, py + 22), 11, (0, 220, 80), -1)
        cv2.putText(
            kanvas,
            f"P#{idx + 1}",
            (px + 6, py - 6),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (0, 255, 150),
            1,
        )

    cv2.rectangle(kanvas, (12, 12), (340, 52), (20, 20, 20), -1)
    cv2.putText(
        kanvas,
        f"Mode Simulasi: {jumlah_orang} orang mengantre",
        (22, 38),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 255, 150),
        2,
    )

    return cv2.cvtColor(kanvas, cv2.COLOR_BGR2RGB)
