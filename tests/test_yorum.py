"""Yapay zekâ yorumu, Ollama'nın yerine geçen yerel bir sahte sunucuyla sınanır."""
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from biyomekanik import yorum
from biyomekanik.analiz import Olcum, TekrarSonucu
from biyomekanik.rapor import seans_bolumu
from biyomekanik.seans import Seans

SONUCLAR = [
    TekrarSonucu(1, 5, [Olcum("Diz valgus", "6°", 3)]),
    TekrarSonucu(2, 4, [Olcum("Diz valgus", "13.5°", 2, "sapma", "Dizleri dışa it")]),
]


class SahteOllama(BaseHTTPRequestHandler):
    durum, govde, istekler, gecikme = 200, b"", [], 0

    def do_POST(self):
        veri = self.rfile.read(int(self.headers["Content-Length"]))
        self.istekler.append((self.path, json.loads(veri)))
        time.sleep(self.gecikme)
        try:
            self.send_response(self.durum)
            self.end_headers()
            self.wfile.write(self.govde)
        except ConnectionError:
            pass  # İstemci zaman aşımıyla ayrıldı

    def log_message(self, *_):
        pass


class YorumTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sunucu = HTTPServer(("127.0.0.1", 0), SahteOllama)
        cls.adres = f"http://127.0.0.1:{cls.sunucu.server_port}"
        threading.Thread(target=cls.sunucu.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.sunucu.shutdown()
        cls.sunucu.server_close()

    def uret(self, degisim="Diz valgus ikinci sette sınırı aştı.", *, durum=200, govde=None, model="m", **alanlar):
        yanit = {"setler": [{"set": "1", "risk": "Uygun"}, {"set": "2", "risk": "Orta"}],
                 "degisim": degisim, "oncelik": "Dizleri dışa it", **alanlar}
        SahteOllama.durum = durum
        SahteOllama.govde = govde if govde is not None else json.dumps({"message": {"content": json.dumps(yanit)}}).encode()
        SahteOllama.istekler.clear()
        return yorum.yorum_uret("Squat", SONUCLAR, model, self.adres)

    def test_uygun_yorum_kabul_edilir(self):
        metin = self.uret("İlk sette valgus 6° iken\n\nikinci sette 13,5° oldu.")
        self.assertEqual(metin, "İlk sette valgus 6° iken ikinci sette 13,5° oldu. Öncelik: Dizleri dışa it.")
        yol, istek = SahteOllama.istekler[0]
        self.assertEqual((yol, istek["model"], istek["stream"]), ("/api/chat", "m", False))
        self.assertIn("Set 2 - risk: Orta\n  4. tekrar: Diz valgus 13.5° (sınır dışında)", istek["messages"][1]["content"])
        self.assertEqual(istek["format"]["properties"]["oncelik"]["enum"], ["Dizleri dışa it"])

    def test_guvensiz_metin_reddedilir(self):
        for metin in ("Valgus 27° ölçüldü.", "Menisküs yırtığı olabilir.", "Teşhis: valgus",
                      "Sakatlık riski çok yüksek.", "Bağ zedelenmesi olabilir.",
                      "İkinci sette (4 tekrar) valgus arttı.", "", "  ", "a" * 601, None, 5):
            with self.subTest(metin=str(metin)[:30]), self.assertRaises(yorum.YorumHatasi):
                self.uret(metin)

    def test_bulgulari_yanlis_okuyan_model_reddedilir(self):
        for setler in ([{"set": "1", "risk": "Uygun"}, {"set": "2", "risk": "Uygun"}], [{"set": "1", "risk": "Uygun"}], [], None, "x"):
            with self.subTest(setler=setler), self.assertRaises(yorum.YorumHatasi):
                self.uret(setler=setler)

    def test_uydurma_oneri_reddedilir(self):
        with self.assertRaisesRegex(yorum.YorumHatasi, "listede olmayan"):
            self.uret(oncelik="Ağırlığı artır")

    def test_olculemeyen_deger_yorumlanmaz(self):
        eksikli = [TekrarSonucu(1, 1, [Olcum("Diz valgus", "—", None, oneri="Eksik ölçümü tamamla"), Olcum("Gövde eğimi", "50°", 1, oneri="Dik dur")])]
        bulgular = yorum.bulgulari_yaz("Squat", eksikli)
        self.assertEqual(yorum.onerileri_topla(eksikli), ["Dik dur"])
        self.assertNotIn("Diz valgus", bulgular)
        yanit = {"setler": [{"set": "1", "risk": "Yüksek"}], "degisim": "Gövde eğimi sınırı aştı.", "oncelik": "Dik dur"}
        self.assertEqual(yorum.yaniti_denetle(yanit, eksikli, bulgular),
                         "Gövde eğimi sınırı aştı. Öncelik: Dik dur. Eksik ölçüm: Diz valgus.")
        for metin in ("Diz valgus uygundu.", "Valgus sınırı aştı.", "DİZLER içe kaçtı."):
            with self.subTest(metin=metin), self.assertRaisesRegex(yorum.YorumHatasi, "ölçülemeyen"):
                yorum.yaniti_denetle({**yanit, "degisim": metin}, eksikli, bulgular)

    def test_tabloyla_celisen_yorum_reddedilir(self):
        bozulan = {"1": "Uygun", "2": "Orta", "3": "Yüksek"}
        for metin in ("Son sette hiçbir ölçüm sınırı aşmadı.", "Form setler boyunca düzeldi.", "Tüm ölçümler uygundu.",
                      "İlk set uygundu, 3. sette sorun yoktu.", "Set 1 içinde valgus sınırı aştı.", "Formda sapma görülmedi."):
            with self.subTest(metin=metin):
                self.assertIsNotNone(yorum.celiski_bul(metin, bozulan))
        self.assertIsNotNone(yorum.celiski_bul("Form giderek bozuldu.", {"1": "Yüksek", "2": "Uygun"}))
        with self.assertRaisesRegex(yorum.YorumHatasi, "çelişiyor"):
            self.uret("Setlerin hiçbirinde sorun yoktu.")

    def test_dogru_yorum_celiski_sayilmaz(self):
        bozulan = {"1": "Uygun", "2": "Orta", "3": "Yüksek"}
        for metin in (
            # gemma3:4b'nin proje raporundaki gerçek yorumu
            "İlk sette formda belirgin bir sorun yoktu. Ancak ikinci sette diz valgus ve gövde eğimi değerleri sınırın "
            "ötesine geçmeye başladı. Üçüncü sette ise tüm ölçümler sınırın dışına taşmış durumda.",
            "İlk sette tüm ölçümler uygundu, ikinci sette valgus sınırı aştı.",
            "İkinci sette valgus sınırı aştı, diğer ölçümler uygundu.",
            "Form setler boyunca bozuldu.", "Son sette tüm ölçümler uygun değildi.", "Form düzelmedi.",
        ):
            with self.subTest(metin=metin):
                self.assertIsNone(yorum.celiski_bul(metin, bozulan))
        self.assertIsNone(yorum.celiski_bul("Son sette form düzeldi.", {"1": "Yüksek", "2": "Orta"}))

    def test_set_riski_en_kotu_tekrardan_gelir(self):
        def s(no, risk):
            return TekrarSonucu(no, 1, [Olcum("x", "1°", risk)])
        self.assertEqual(yorum.set_riskleri([s(1, 3), s(1, 1), s(2, 3), s(2, None), s(3, None), s(3, 2)]),
                         {"1": "Yüksek", "2": "Değerlendirilemedi", "3": "Orta"})

    def test_sunucu_hatalari(self):
        with self.assertRaisesRegex(yorum.YorumHatasi, "ollama pull m"):
            self.uret(durum=404, govde=b"{}")
        for durum, govde in ((500, b""), (200, b"html"), (200, b"{}"), (200, b"[]")):
            with self.subTest(durum=durum, govde=govde), self.assertRaises(yorum.YorumHatasi):
                self.uret(durum=durum, govde=govde)
        with mock.patch.object(yorum, "ZAMAN_ASIMI_SN", 0.2), mock.patch.object(SahteOllama, "gecikme", 0.6):
            with self.assertRaisesRegex(yorum.YorumHatasi, "yanıt vermedi"):
                self.uret("Dizleri dışa it.")
        with self.assertRaisesRegex(yorum.YorumHatasi, "ulaşılamadı"):
            yorum.yorum_uret("Squat", SONUCLAR, "m", "http://127.0.0.1:1")

    def test_veri_disari_cikmaz(self):
        self.assertTrue(yorum.ADRES.startswith("http://127.0.0.1:"))
        with self.assertRaisesRegex(yorum.YorumHatasi, "bulut"):
            self.uret("Dizleri dışa it.", model="gpt-oss:120b-Cloud")
        self.assertEqual(SahteOllama.istekler, [])

    def test_yorum_risk_tablosunu_degistirmez(self):
        seans = Seans("a.json", "S", "2026-01-01", "Squat", "test", [])
        yorumsuz = seans_bolumu(seans, SONUCLAR)
        yorumlu = seans_bolumu(seans, SONUCLAR, "Dizleri dışa it.")
        self.assertEqual(yorumlu[:len(yorumsuz)], yorumsuz)
        self.assertIn("tablo esastır", yorumlu[len(yorumsuz)])


if __name__ == "__main__":
    unittest.main()
