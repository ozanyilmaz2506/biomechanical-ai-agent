"""agent.py'nin uçtan uca testleri: JSON dosyasından rapora."""
import json
import tempfile
import unittest
from pathlib import Path

from .ortak import PROJE, STANDART, calistir, komutla_calistir, proje_kur, seans, tekrar


class AgentTesti(unittest.TestCase):
    def setUp(self):
        klasor = tempfile.TemporaryDirectory()
        self.addCleanup(klasor.cleanup)
        self.klasor = Path(klasor.name)

    def kur(self, seanslar, standart=STANDART):
        return proje_kur(self.klasor / f"p{len(list(self.klasor.iterdir()))}", seanslar, standart)

    def dene(self, seanslar, *arguman, standart=STANDART):
        proje = self.kur(seanslar, standart)
        sonuc = calistir(proje, *arguman)
        yol = proje / "rapor_ciktisi.md"
        return sonuc, yol.read_text(encoding="utf-8") if yol.exists() else None

    def test_mevcut_seanslar_ayni_sonucu_verir(self):
        seanslar = {y.name: y.read_bytes() for y in (PROJE / "seanslar").glob("squat_seans_0[12].json")}
        self.assertEqual(len(seanslar), 2)
        proje = self.kur(seanslar)
        sonuc = komutla_calistir(proje)
        self.assertEqual((sonuc.returncode, sonuc.stderr), (0, ""))
        self.assertEqual(sonuc.stdout.strip(), "Başarılı! Rapor oluşturuldu: rapor_ciktisi.md")
        rapor = (proje / "rapor_ciktisi.md").read_text(encoding="utf-8")
        riskler = [s.split("|")[3].strip() for s in rapor.splitlines() if s.startswith("| Set ") and "tekrar |" in s]
        self.assertEqual(riskler, ["Uygun (3)", "Orta (2)", "Yüksek (1)"] * 2)
        self.assertEqual(rapor.count("3 tekrar kaydı incelendi: 1 yüksek, 1 orta, 1 uygun."), 2)

    def test_projenin_kendi_dosyalari_sorunsuz(self):
        seanslar = {y.name: y.read_bytes() for y in (PROJE / "seanslar").glob("*.json")}
        sonuc, _ = self.dene(seanslar, standart=(PROJE / "standartlar.md").read_text(encoding="utf-8"))
        self.assertEqual((sonuc.returncode, sonuc.stderr), (0, ""))

    def test_bozuk_dosya_saglam_seansi_engellemez(self):
        bozuklar = {
            "bozuk": "{bozuk", "bos": "", "liste": "[]", "sayi": "5", "null": "null",
            "tekrarsiz": json.dumps({"hareket": "Squat"}),
            "tekrar_metin": json.dumps(seans(tekrarlar="yok")),
            "tekrar_liste_degil": json.dumps(seans(tekrarlar=[1, 2])),
            "hareketsiz": json.dumps(seans(hareket=None)),
            "utf16": json.dumps(seans()).encode("utf-16"),
            "cp1254": json.dumps(seans(kaynak="ölçüm"), ensure_ascii=False).encode("cp1254"),
            "derin": "[" * 200_000,
        }
        sonuc, rapor = self.dene({**{f"{a}.json": i for a, i in bozuklar.items()}, "z_saglam.json": seans()})
        self.assertEqual(sonuc.returncode, 1)
        self.assertIn("## Seans: z_saglam.json", rapor)
        self.assertIn("1 tekrar kaydı incelendi: 0 yüksek, 0 orta, 1 uygun.", rapor)
        for ad in bozuklar:
            with self.subTest(ad):
                self.assertIn(f"- **{ad}.json:**", rapor)
                self.assertIn(f"{ad}.json atlandı", sonuc.stderr)

    def test_bomlu_dosya_okunur(self):
        sonuc, rapor = self.dene({"a.json": b"\xef\xbb\xbf" + json.dumps(seans()).encode()})
        self.assertEqual(sonuc.returncode, 0)
        self.assertIn("1 uygun", rapor)

    def test_eksik_bilgi_uyari_verir_ama_degerlendirilir(self):
        veri = seans(tekrarlar=[tekrar(no=1), tekrar(no=1), {**tekrar(), "set": None}])
        del veri["sporcu_kodu"]
        sonuc, rapor = self.dene({"a.json": veri})
        self.assertEqual(sonuc.returncode, 0)
        self.assertIn("'sporcu_kodu' alanı eksik", rapor)
        self.assertIn("birden fazla kez kaydedilmiş", rapor)
        self.assertIn("3. kayıtta set ya da tekrar numarası eksik", rapor)
        self.assertIn("3 uygun", rapor)

    def test_eksik_ve_gecersiz_olcum_raporda_gorunur(self):
        _, rapor = self.dene({"a.json": seans(tekrarlar=[tekrar(valgus=None), tekrar(valgus=999, no=2)])})
        self.assertIn("Diz valgus ölçülmemiş", rapor)
        self.assertIn("Diz valgus geçersiz: 999°", rapor)
        self.assertIn("0 uygun, 2 değerlendirilemedi", rapor)

    def test_bilinmeyen_hareket_squat_gibi_degerlendirilmez(self):
        sonuc, rapor = self.dene({"a.json": seans(hareket="Deadlift", tekrarlar=[tekrar(egim=70)])})
        self.assertEqual(sonuc.returncode, 0)
        self.assertIn('"Deadlift" için standart tanımlı değil', rapor)
        self.assertNotIn("Yüksek (1)", rapor)
        _, rapor = self.dene({"a.json": seans(hareket=" SQUAT ")})
        self.assertIn("1 uygun", rapor)

    def test_standart_degisince_sonuc_degisir(self):
        veri = {"a.json": seans(tekrarlar=[tekrar(valgus=13)])}
        self.assertIn("1 orta, 0 uygun", self.dene(veri)[1])
        self.assertIn("0 orta, 1 uygun", self.dene(veri, standart=STANDART.replace("| 10° | 15° |", "| 20° | 25° |"))[1])

    def test_hatali_standart_eski_raporu_ezmez(self):
        for standart in (None, "bozuk"):
            with self.subTest(standart=standart):
                proje = self.kur({"a.json": seans()}, standart)
                (proje / "rapor_ciktisi.md").write_text("eski rapor", encoding="utf-8")
                sonuc = calistir(proje)
                self.assertEqual(sonuc.returncode, 2)
                self.assertIn("Rapor oluşturulmadı", sonuc.stderr)
                self.assertEqual((proje / "rapor_ciktisi.md").read_text(encoding="utf-8"), "eski rapor")

    def test_bos_klasor_ve_bos_seans(self):
        sonuc, rapor = self.dene({})
        self.assertEqual((sonuc.returncode, rapor), (0, None))
        self.assertIn("JSON dosyası bulunamadı", sonuc.stdout)
        _, rapor = self.dene({"a.json": seans(tekrarlar=[])})
        self.assertIn("seansta hiç tekrar kaydı yok", rapor)

    def test_metin_alanlari_tabloyu_bozmaz(self):
        kotu = "a|b\n## Sahte <img src=x>"
        _, rapor = self.dene({"a.json": seans(sporcu_kodu=kotu, tekrarlar=[{**tekrar(), "set": kotu, "diz_valgus_aci": kotu}])})
        self.assertNotIn("<img", rapor)
        self.assertNotIn("\n## Sahte", rapor)
        satir = next(s for s in rapor.splitlines() if s.startswith("| Set a"))
        self.assertEqual(satir.replace("\\|", "").count("|"), 6)

    def test_turkce_desteklemeyen_konsolda_cokmez(self):
        proje = self.kur({"a.json": seans(), "b.json": "{bozuk"})
        sonuc = komutla_calistir(proje, "cp1252")
        self.assertEqual(sonuc.returncode, 1)
        self.assertNotIn("Traceback", sonuc.stderr)
        self.assertIn("1 uygun", (proje / "rapor_ciktisi.md").read_text(encoding="utf-8"))

    def test_ollama_yoksa_rapor_yine_olusur(self):
        # Bulut adı ağ denemesinden önce reddedilir; test, bilgisayarda Ollama olup olmamasından etkilenmez.
        sonuc, rapor = self.dene({"a.json": seans()}, "--yorum", "--model", "x-cloud")
        self.assertEqual(sonuc.returncode, 0)
        self.assertIn("yapay zekâ yorumu eklenmedi", sonuc.stderr)
        self.assertIn("1 uygun", rapor)
        self.assertNotIn("Yerel yapay zekâ yorumu", rapor)


if __name__ == "__main__":
    unittest.main()
