"""video_isle.py testleri. YOLO yerine açıları bilinen yapay vücut kullanılır."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import video_isle
from biyomekanik.poz import PozHatasi

from .ortak import PROJE, Akis, calistir, cekim, proje_kur


class VideoIsleTesti(unittest.TestCase):
    def setUp(self):
        klasor = tempfile.TemporaryDirectory()
        self.addCleanup(klasor.cleanup)
        self.proje = proje_kur(Path(klasor.name) / "proje", {})
        self.seanslar = self.proje / "seanslar"
        self.on, self.yan = self.proje / "ön çekim.mp4", self.proje / "yan.mp4"
        self.on.touch()
        self.yan.touch()
        hareketler = [{"valgus": (5, 5), "uyluk": 95, "egim": 30}, {"valgus": (18, 18), "uyluk": 112, "egim": 47}]
        self.kareler = {self.on: cekim(*hareketler), self.yan: cekim(*hareketler, kamera=90)}

    def isle(self, *arguman):
        self.cikis, self.hata = Akis(), Akis()
        with mock.patch.object(video_isle, "SEANSLAR_DIR", self.seanslar), \
             mock.patch.object(video_isle.video, "model_yukle") as self.model, \
             mock.patch.object(video_isle.video, "kareleri_oku", side_effect=lambda yol, _: self.kareler[yol]), \
             redirect_stdout(self.cikis), redirect_stderr(self.hata):
            return video_isle.main([str(a) for a in arguman])

    def oku(self, ad="squat_SPORCU-03"):
        return json.loads((self.seanslar / f"{ad}.json").read_text(encoding="utf-8"))

    def test_videodan_rapora(self):
        self.assertEqual(self.isle("--on", self.on, "--yan", self.yan, "--sporcu", "SPORCU-03"), 0, self.hata.getvalue())
        sonuc = calistir(self.proje)
        self.assertEqual((sonuc.returncode, sonuc.stderr), (0, ""))
        rapor = (self.proje / "rapor_ciktisi.md").read_text(encoding="utf-8")
        self.assertIn("2 tekrar kaydı incelendi: 1 yüksek, 0 orta, 1 uygun.", rapor)

    def test_tek_video_uygun_sonucu_vermez(self):
        self.isle("--yan", self.yan, "--sporcu", "SPORCU-03")
        self.assertIsNone(self.oku()["tekrarlar"][0]["diz_valgus_aci"])
        calistir(self.proje)
        rapor = (self.proje / "rapor_ciktisi.md").read_text(encoding="utf-8")
        self.assertIn("1 yüksek, 0 orta, 0 uygun, 1 değerlendirilemedi", rapor)

    def test_mevcut_seansin_ustune_yazmaz(self):
        self.isle("--yan", self.yan, "--sporcu", "SPORCU-03")
        once = self.oku()
        for set_no in (1, 2):
            self.assertEqual(self.isle("--yan", self.yan, "--sporcu", "SPORCU-03", "--set", set_no), 1)
            self.assertIn("--ekle", self.hata.getvalue())
            self.model.assert_not_called()  # Dakikalar süren işlemden önce haber vermeli
        self.assertEqual(self.oku(), once)

    def test_set_ekleme(self):
        self.isle("--yan", self.yan, "--sporcu", "SPORCU-03", "--tarih", "2026-01-02")
        self.assertEqual(self.isle("--yan", self.yan, "--sporcu", "SPORCU-03", "--set", 2, "--ekle"), 0)
        veri = self.oku()
        self.assertEqual([(t["set"], t["tekrar"]) for t in veri["tekrarlar"]], [(1, 1), (1, 2), (2, 1), (2, 2)])
        self.assertEqual(veri["tarih"], "2026-01-02")
        for ek, neden in (
            (("--set", 2), "set 2 zaten var"),
            (("--set", 3, "--tarih", "2026-01-03"), "başka bir güne ait"),
            (("--set", 3, "--sporcu", "BASKA"), "başka bir seansa ait"),
        ):
            with self.subTest(neden):
                arguman = ("--yan", self.yan, "--sporcu", "SPORCU-03", "--cikti", "squat_SPORCU-03", "--ekle", *ek)
                self.assertEqual(self.isle(*arguman), 1)
                self.assertIn(neden, self.hata.getvalue())
        self.assertEqual(self.oku(), veri)

    def test_bozuk_seansa_eklenmez(self):
        (self.seanslar / "squat_X.json").write_text("{bozuk", encoding="utf-8")
        self.assertEqual(self.isle("--yan", self.yan, "--sporcu", "X", "--ekle"), 1)
        self.assertEqual((self.seanslar / "squat_X.json").read_text(encoding="utf-8"), "{bozuk")

    def test_hatali_videoda_dosya_olusmaz(self):
        self.kareler[self.yan] = cekim({}, kamera=45)
        self.assertEqual(self.isle("--yan", self.yan, "--sporcu", "SPORCU-03"), 1)
        self.assertEqual(self.isle("--yan", self.proje / "yok.mp4", "--sporcu", "SPORCU-03"), 1)
        self.assertIn("video bulunamadı", self.hata.getvalue())
        self.assertEqual(list(self.seanslar.iterdir()), [])

    def test_hatali_secenekler(self):
        for arguman in (
            ("--sporcu", "A"), ("--yan", self.yan), ("--yan", self.yan, "--sporcu", "../../kotu"),
            ("--yan", self.yan, "--sporcu", "A", "--cikti", "..\\x"), ("--yan", self.yan, "--sporcu", "A", "--set", "0"),
            ("--yan", self.yan, "--sporcu", "A", "--tarih", "30.12.2026"),
            ("--yan", self.yan, "--sporcu", "A", "--model", "kotu.pt"),
        ):
            with self.subTest(arguman[-2:]), self.assertRaises(SystemExit) as hata:
                self.isle(*arguman)
            self.assertEqual(hata.exception.code, 2)


class KutuphaneTesti(unittest.TestCase):
    def test_agent_ek_paket_yuklemez(self):
        kod = "import sys, agent; print([m for m in ('ultralytics', 'cv2', 'numpy', 'torch') if m in sys.modules])"
        sonuc = subprocess.run([sys.executable, "-c", kod], cwd=PROJE, capture_output=True, text=True, timeout=60)
        self.assertEqual(sonuc.stdout.strip(), "[]", sonuc.stderr)

    def test_paket_yoksa_ne_yapilacagini_soyler(self):
        with mock.patch.dict(sys.modules, {"ultralytics": None}):
            with self.assertRaisesRegex(PozHatasi, "requirements-video.txt"):
                video_isle.video.model_yukle("yolov8n-pose")

    @unittest.skipUnless(importlib.util.find_spec("ultralytics"), "ultralytics kurulu değil")
    def test_kullanim_verisi_gonderimi_kapali(self):
        kod = "import biyomekanik.video; from ultralytics.utils.events import events; print(events.enabled)"
        sonuc = subprocess.run([sys.executable, "-c", kod], cwd=PROJE, capture_output=True, text=True, timeout=120)
        self.assertEqual(sonuc.stdout.split()[-1:], ["False"], sonuc.stderr)

    @unittest.skipUnless(importlib.util.find_spec("cv2"), "opencv kurulu değil")
    def test_gercek_video_dosyasi_okunur(self):
        import cv2
        import numpy as np
        with tempfile.TemporaryDirectory() as klasor:
            bozuk = Path(klasor) / "bozuk.avi"
            bozuk.write_bytes(b"video degil")
            with self.assertRaisesRegex(PozHatasi, "açılamadı"):
                video_isle.video.kareleri_oku(bozuk, None)
            yol = Path(klasor) / "deneme.avi"
            yazici = cv2.VideoWriter(str(yol), cv2.VideoWriter_fourcc(*"MJPG"), 30, (64, 48))
            for _ in range(60):
                yazici.write(np.zeros((48, 64, 3), np.uint8))
            yazici.release()
            sonuc = mock.Mock(keypoints=None, boxes=None)
            model = mock.Mock(predict=mock.Mock(return_value=[sonuc]))
            kareler = video_isle.video.kareleri_oku(yol, model)
        self.assertEqual(len(kareler), 30)  # 2 saniye, saniyede 15 kare
        self.assertAlmostEqual(kareler[-1].zaman, 2, delta=0.1)


if __name__ == "__main__":
    unittest.main()
