import tempfile
import unittest
from pathlib import Path

from biyomekanik.analiz import tekrar_analiz_et
from biyomekanik.standartlar import standartlari_oku

from .ortak import STANDART, tekrar


def ilk_surum(t):
    """Projenin ilk sürümündeki kural (c44d948). Yeni motor aynı risk kararlarını vermeli."""
    sapan, risk = [], 3
    if t["diz_valgus_aci"] > 10:
        sapan.append("Diz valgus")
        risk = min(risk, 1 if t["diz_valgus_aci"] >= 15 else 2)
    if t["govde_egim_aci"] > 35:
        sapan.append("Gövde eğimi")
        risk = min(risk, 1 if t["govde_egim_aci"] >= 45 else 2)
    if t["kalca_derinlik_aci"] < 85 or t["kalca_derinlik_aci"] > 105:
        sapan.append("Kalça derinliği")
        risk = min(risk, 2)
    return risk, sapan


class AnalizTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "standartlar.md"
            yol.write_text(STANDART, encoding="utf-8")
            cls.sinirlar = standartlari_oku(yol)["squat"]

    def analiz(self, *a, **k):
        return tekrar_analiz_et(tekrar(*a, **k), self.sinirlar)

    def test_ilk_surumle_ayni_risk_karari(self):
        for valgus in range(-15, 46):
            for egim in range(0, 91, 1):
                for kalca in (30, 60, 84, 85, 86, 95, 104, 105, 106, 150, 180):
                    t = tekrar(valgus, egim, kalca)
                    sonuc = tekrar_analiz_et(t, self.sinirlar)
                    sapan = [o.ad for o in sonuc.olcumler if o.risk != 3]
                    self.assertEqual((sonuc.risk, sapan), ilk_surum(t), t)

    def test_sinir_degerleri(self):
        for (valgus, egim, kalca), risk in {
            (10, 35, 85): 3, (10, 35, 105): 3, (-15, 0, 95): 3,
            (10.1, 30, 95): 2, (14.9, 30, 95): 2, (15, 30, 95): 1,
            (5, 35.1, 95): 2, (5, 44.9, 95): 2, (5, 45, 95): 1,
            (5, 30, 84.9): 2, (5, 30, 105.1): 2, (-15.1, 30, 95): 2,
        }.items():
            with self.subTest(valgus=valgus, egim=egim, kalca=kalca):
                self.assertEqual(self.analiz(valgus, egim, kalca).risk, risk)

    def test_zit_hatalara_farkli_oneri(self):
        self.assertEqual(self.analiz(kalca=60).olcumler[2].oneri, "çok derin")
        self.assertEqual(self.analiz(kalca=150).olcumler[2].oneri, "yeterince inilmiyor")
        self.assertEqual(self.analiz(valgus=-20).olcumler[0].oneri, "dizler dışa")
        self.assertEqual(self.analiz(valgus=20).olcumler[0].oneri, "dizler içe")

    def test_gecersiz_olcum_uygun_sayilmaz(self):
        for deger in (None, "13", "", True, [], {}, 999, -46, 10 ** 400, float("nan"), float("inf")):
            with self.subTest(deger=deger):
                sonuc = self.analiz(valgus=deger)
                self.assertIsNone(sonuc.risk)
                self.assertTrue(sonuc.olcumler[0].aciklama)
                self.assertTrue(sonuc.olcumler[0].oneri)

    def test_eksik_alan_uygun_sayilmaz(self):
        t = tekrar()
        del t["govde_egim_aci"]
        self.assertIsNone(tekrar_analiz_et(t, self.sinirlar).risk)
        self.assertIsNone(tekrar_analiz_et({}, self.sinirlar).risk)

    def test_eksik_olcum_diger_riski_gizlemez(self):
        self.assertEqual(self.analiz(valgus=None, egim=50).risk, 1)
        self.assertEqual(self.analiz(valgus=999, kalca=120).risk, 2)


if __name__ == "__main__":
    unittest.main()
