"""Videodan YOLOv8-pose ile eklem noktalarını çıkarır. Her şey bu bilgisayarda çalışır."""
import os
from pathlib import Path

from .poz import Kare, PozHatasi, sporcuyu_sec

# Ultralytics varsayılan olarak Google Analytics'e kullanım verisi yollar ve eksik paketleri
# kendiliğinden kurar. İkisi de kütüphane yüklenmeden önce kapatılmalıdır.
os.environ["YOLO_OFFLINE"] = "true"
os.environ["YOLO_AUTOINSTALL"] = "false"

MODELLER = ("yolov8n-pose", "yolov8s-pose", "yolov8m-pose")
MODEL_DIR = Path(__file__).parent.parent / "modeller"
HEDEF_FPS = 15


def model_yukle(ad: str):
    try:
        from ultralytics import YOLO
    except ImportError as hata:
        raise PozHatasi(
            "video işleme paketleri kurulu değil. Kurmak için: pip install -r requirements-video.txt"
        ) from hata
    MODEL_DIR.mkdir(exist_ok=True)
    yol = MODEL_DIR / f"{ad}.pt"
    if not yol.exists():
        print(f"{yol.name} ilk kullanım için indiriliyor...")
    try:
        return YOLO(str(yol))
    except Exception as hata:  # İndirme ve dosya hataları kütüphanede farklı türlerde gelir
        raise PozHatasi(f"modeller/{yol.name} yüklenemedi, dosya yarım inmiş olabilir; silip yeniden deneyin ({hata})") from hata


def _kisiler(sonuc) -> list:
    """Karedeki herkes: [(kutu, eklem noktaları), ...]"""
    if sonuc.keypoints is None or sonuc.boxes is None or len(sonuc.boxes) == 0:
        return []
    noktalar = [tuple(tuple(n) for n in kisi) for kisi in sonuc.keypoints.data.tolist()]
    return list(zip(map(tuple, sonuc.boxes.xyxy.tolist()), noktalar))


def kareleri_oku(yol: Path, model) -> list[Kare]:
    """Videodaki sporcunun kare kare eklem noktaları."""
    return sporcuyu_sec(kisileri_oku(yol, model))


def kisileri_oku(yol: Path, model) -> list[tuple[float, list]]:
    """Videoyu saniyede yaklaşık 15 kare örnekler, her karedeki herkesi döndürür."""
    import cv2

    if not yol.is_file():
        raise PozHatasi(f"video bulunamadı: {yol}")
    video = cv2.VideoCapture(str(yol))
    kareler = []
    try:
        fps = video.get(cv2.CAP_PROP_FPS) or 30
        sira, sonraki, onceki = 0, 0.0, -1.0
        while video.grab():
            zaman = video.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if zaman <= onceki:  # Bazı dosyalarda zaman bilgisi yoktur
                zaman = max(sira / fps, onceki + 1 / fps)
            onceki = zaman
            sira += 1
            if zaman < sonraki - 0.002:
                continue
            sonraki = zaman + 1 / HEDEF_FPS
            basarili, resim = video.retrieve()
            if basarili:
                sonuc = model.predict(resim, verbose=False)[0]
                kareler.append((zaman, _kisiler(sonuc)))
    finally:
        video.release()
    if not kareler:
        raise PozHatasi(f"video açılamadı ya da boş: {yol.name}")
    return kareler
