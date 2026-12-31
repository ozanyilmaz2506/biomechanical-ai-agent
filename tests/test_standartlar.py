import tempfile
import unittest
from pathlib import Path

from biyomekanik.standartlar import StandartHatasi, standartlari_oku

from .ortak import PROJE, STANDART


class StandartTesti(unittest.TestCase):
    def oku(self, metin, kodlama="utf-8"):
        with tempfile.TemporaryDirectory() as klasor:
            yol = Path(klasor) / "standartlar.md"
            yol.write_text(metin, encoding=kodlama)
            return standartlari_oku(yol)

    def test_degerler_dogru_okunur(self):
        valgus, egim, kalca = self.oku(STANDART)["squat"]
        self.assertEqual((valgus.alt, valgus.ust, valgus.yuksek), (-15, 10, 15))
        self.assertEqual((valgus.gecerli_alt, valgus.gecerli_ust), (-45, 45))
        self.assertEqual((egim.alt, egim.ust, egim.yuksek, egim.oneri_alt), (None, 35, 45, ""))
        self.assertEqual((kalca.alt, kalca.ust, kalca.yuksek), (85, 105, None))
        self.assertEqual((kalca.oneri_alt, kalca.oneri_ust), ("çok derin", "yeterince inilmiyor"))

    def test_farkli_yazimlar_kabul_edilir(self):
        metin = STANDART.replace("| 10° | 15° |", "| 10,5 | 15.5° |").replace("-15°", "−15°")
        valgus = self.oku(metin, "utf-8-sig")["squat"][0]
        self.assertEqual((valgus.alt, valgus.ust, valgus.yuksek), (-15, 10.5, 15.5))

    def test_ikinci_hareket_eklenebilir(self):
        bolum = STANDART.split("## Hareket: Squat")[1].split("## Başka")[0]
        standartlar = self.oku(STANDART + "\n## Hareket: Goblet  Squat\n" + bolum.replace("35°", "25°"))
        self.assertEqual(set(standartlar), {"squat", "goblet squat"})
        self.assertEqual(standartlar["goblet squat"][1].ust, 25)
        self.assertEqual(standartlar["squat"][1].ust, 35)

    def test_hatali_dosyalar_reddedilir(self):
        durumlar = {
            "boş dosya": "",
            "hareket başlığı yok": STANDART.replace("Hareket: Squat", "Squat"),
            "sınır tablosu yok": STANDART.replace("Güvenli üst |", "Üst |"),
            "sayı değil": STANDART.replace("| 35° |", "| otuz |"),
            "alt üstten büyük": STANDART.replace("| 85° | 105° |", "| 105° | 85° |"),
            "yüksek risk güvenli sınırın içinde": STANDART.replace("| 10° | 15° |", "| 10° | 8° |"),
            "yüksek risk geçerli aralığın dışında": STANDART.replace("| 10° | 15° |", "| 10° | 60° |"),
            "geçerli aralık yok": STANDART.replace("| 0° | 90° |", "| — | 90° |"),
            "hiç sınır yok": STANDART.replace("| — | 35° | 45° |", "| — | — | — |"),
            "öneri yok": STANDART.replace("| çok derin |", "| — |"),
            "eksik sütun": STANDART.replace("| 30° | 180° |", "| 30° |"),
            "alan iki kez": STANDART.replace("| Gövde eğimi | `govde_egim_aci`", "| Gövde eğimi | `diz_valgus_aci`"),
            "hareket iki kez": STANDART + "\n## Hareket: SQUAT\n",
        }
        for ad, metin in durumlar.items():
            with self.subTest(ad):
                self.assertNotEqual(metin, STANDART)
                with self.assertRaises(StandartHatasi):
                    self.oku(metin)

    def test_dosya_yoksa_anlasilir_hata(self):
        with self.assertRaises(StandartHatasi):
            standartlari_oku(PROJE / "olmayan.md")

    def test_projedeki_dosya_gecerli(self):
        alanlar = {s.alan for s in standartlari_oku(PROJE / "standartlar.md")["squat"]}
        self.assertEqual(alanlar, {"diz_valgus_aci", "govde_egim_aci", "kalca_derinlik_aci"})


if __name__ == "__main__":
    unittest.main()
