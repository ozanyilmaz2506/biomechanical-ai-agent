"""Açıları bilinen yapay vücutla ölçüm ve tekrar bulma testleri."""
import random
import unittest

from biyomekanik import poz
from biyomekanik.poz import Kare, PozHatasi, gorunum_olc, seti_olc

from .ortak import cekim


def yan(*hareketler, **ortak):
    return cekim(*hareketler, **{"kamera": 90, **ortak})


class AciTesti(unittest.TestCase):
    def test_dikeyle_aci(self):
        for ust, beklenen in {(0, -1): 0, (1, -1): 45, (-1, -1): 45, (1, 0): 90, (0, 1): 180}.items():
            self.assertAlmostEqual(poz.dikeyle_aci((0, 0, 1), (*ust, 1)), beklenen)

    def test_yandan_egim_ve_derinlik(self):
        hareketler = [{"uyluk": u, "egim": e} for u, e in ((60, 20), (90, 35), (105, 45), (120, 10))]
        for kamera in (90, -90):  # Sağdan ve soldan çekim
            olcumler, uyarilar = gorunum_olc(yan(*hareketler, kamera=kamera), onden=False)
            self.assertEqual(uyarilar, [])
            self.assertEqual(len(olcumler), 4)
            for olcum, gercek in zip(olcumler, hareketler):
                self.assertAlmostEqual(olcum["kalca_derinlik_aci"], gercek["uyluk"], delta=1)
                self.assertAlmostEqual(olcum["govde_egim_aci"], gercek["egim"], delta=1)

    def test_onden_valgus(self):
        for derece in (0, 5, 10, 20):
            for kamera in (0, 180):  # Önden ve arkadan
                with self.subTest(derece=derece, kamera=kamera):
                    olcumler, uyarilar = gorunum_olc(cekim({"valgus": (derece, derece)}, kamera=kamera), onden=True)
                    self.assertAlmostEqual(olcumler[0]["diz_valgus_aci"], derece, delta=1)
                    self.assertEqual(uyarilar, [])

    def test_disa_acilan_dizde_en_ice_konum_alinir(self):
        deger = gorunum_olc(cekim({"valgus": (-20, -20)}), onden=True)[0][0]["diz_valgus_aci"]
        self.assertTrue(-20 <= deger <= -15, deger)

    def test_genis_durus_valgus_sayilmaz(self):
        olcumler, _ = gorunum_olc(cekim({"valgus": (0, 0)}, ayak_yari=0.35), onden=True)
        self.assertAlmostEqual(olcumler[0]["diz_valgus_aci"], 0, delta=1)

    def test_kamera_biraz_donukse_ortalama_hatayi_siler(self):
        for kamera in (-10, 10):
            olcumler, _ = gorunum_olc(cekim({"valgus": (12, 12)}, kamera=kamera), onden=True)
            self.assertAlmostEqual(olcumler[0]["diz_valgus_aci"], 12, delta=1.5)

    def test_tek_diz_kacarsa_uygun_denmez(self):
        olcumler, uyarilar = gorunum_olc(cekim({"valgus": (20, 0)}), onden=True)
        self.assertIsNone(olcumler[0]["diz_valgus_aci"])
        self.assertIn("iki diz arasında 20° fark", uyarilar[0])

    def test_capraz_cekimden_valgus_verilmez(self):
        for kamera in (-60, -45, -30, 30, 45, 60):
            olcumler, uyarilar = gorunum_olc(cekim({}, kamera=kamera), onden=True)
            self.assertIsNone(olcumler[0]["diz_valgus_aci"], kamera)
            self.assertIn("Kamera tam önde değil", uyarilar[0])

    def test_kamera_kayarsa_tekrarlar_kaybolmaz(self):
        kareler = [
            Kare(k.zaman, tuple((x, y * (1 - 0.02 * k.zaman), g) for x, y, g in k.noktalar))
            for k in yan(*[{}] * 5)
        ]
        self.assertEqual(len(gorunum_olc(kareler, onden=False)[0]), 5)

    def test_yanlis_kamera_acisi_reddedilir(self):
        for kamera, onden in ((90, True), (45, False), (0, False)):
            with self.subTest(kamera=kamera, onden=onden), self.assertRaisesRegex(PozHatasi, "çekilmemiş"):
                gorunum_olc(cekim({}, kamera=kamera), onden)


class TekrarTesti(unittest.TestCase):
    def test_yerden_agirlik_alma_sayilmaz(self):
        olcumler, uyarilar = gorunum_olc(yan({"uyluk": 120, "egim": 75}, {}, {"uyluk": 120, "egim": 75}), onden=False)
        self.assertEqual(len(olcumler), 1)
        self.assertEqual(sum("öne eğilme" in u for u in uyarilar), 2)

    def test_onden_egik_gorunen_squat_atlanmaz(self):
        olcumler, uyarilar = gorunum_olc(cekim({"uyluk": 120, "egim": 75}), onden=True)
        self.assertEqual((len(olcumler), uyarilar), (1, []))

    def test_asiri_egik_squat_atlanmaz(self):
        olcumler, uyarilar = gorunum_olc(yan({"uyluk": 90, "egim": 70}), onden=False)
        self.assertEqual(uyarilar, [])
        self.assertAlmostEqual(olcumler[0]["govde_egim_aci"], 70, delta=1)

    def test_yarim_kalan_tekrarlar_bildirilir(self):
        olcumler, uyarilar = gorunum_olc(yan({}, {}, {}, bas_ayakta=False, son_ayakta=False), onden=False)
        self.assertEqual(len(olcumler), 1)
        self.assertTrue(any("başlangıcı görünmüyor" in u for u in uyarilar))
        self.assertTrue(any("tamamlanmamış" in u for u in uyarilar))

    def test_tam_dogrulmayan_sporcunun_tekrarlari_birlesmez(self):
        def sinyal(*oranlar):
            noktalar = [o for a, b in zip(oranlar, oranlar[1:]) for o in (a + (b - a) * i / 10 for i in range(10))]
            return [(i / 15, o) for i, o in enumerate([*noktalar, oranlar[-1]])]
        for oranlar, beklenen in {
            (1, .5, .84, .5, 1): 2,      # Arada %84'e kadar doğrulmuş
            (1, .5, .70, .5, 1): 1,      # Dipte yaylanma, tek tekrar
            (1, .5, 1, .95, 1, .5, 1): 2,  # Ayakta salınım
            (1, .5, .6): 0, (1, .5, .86): 0, (.5, 1): 0, (1, .86, 1): 0, (1, .82, 1): 1,
        }.items():
            with self.subTest(oranlar=oranlar):
                self.assertEqual(len(poz.tekrarlari_bul(sinyal(*oranlar))[0]), beklenen)

    def test_yarim_squat_sayilir_ve_sigligi_olculur(self):
        olcumler, _ = gorunum_olc(yan({"uyluk": 140}), onden=False)
        self.assertAlmostEqual(olcumler[0]["kalca_derinlik_aci"], 140, delta=1)

    def test_cok_sig_inis_bildirilir(self):
        olcumler, uyarilar = gorunum_olc(yan({"uyluk": 90}, {"uyluk": 145}), onden=False)
        self.assertEqual(len(olcumler), 1)
        self.assertTrue(any("çok sığ" in u for u in uyarilar))

    def test_hareketsiz_video(self):
        ayakta = [k for k in yan({}) if k.zaman < 0.9]
        with self.assertRaisesRegex(PozHatasi, "tekrarı bulunamadı"):
            gorunum_olc(ayakta, onden=False)

    def test_kisi_gorunmuyorsa(self):
        for kareler in ([], [Kare(i / 15, None) for i in range(60)],
                        [Kare(k.zaman, tuple((x, y, 0.1) for x, y, _ in k.noktalar)) for k in yan({})]):
            with self.assertRaises(PozHatasi):
                gorunum_olc(kareler, onden=False)

    def test_tekrar_ortasinda_goruntu_koparsa_sayilmaz(self):
        # İnişin başı, dibi, kalkışı ve tekrarın tamamı
        for bas, son in ((1.1, 1.9), (1.4, 2.4), (2.6, 3.4), (0.8, 3.7)):
            with self.subTest(bas=bas, son=son):
                kareler = [Kare(k.zaman, None) if bas < k.zaman < son else k for k in yan({}, {}, {})]
                olcumler, uyarilar = gorunum_olc(kareler, onden=False)
                self.assertEqual(len(olcumler), 2)
                self.assertTrue(any("görüntü koptu" in u for u in uyarilar))

    def test_titreme_ve_tek_karelik_hatalar(self):
        rastgele = random.Random(1)
        kareler = []
        for i, k in enumerate(yan({"uyluk": 95, "egim": 30}, {"uyluk": 95, "egim": 30})):
            sicrama = 300 if i % 20 == 7 else 0
            kareler.append(Kare(k.zaman, tuple(
                (x + rastgele.gauss(0, 2) + sicrama * (e in (11, 12)), y + rastgele.gauss(0, 2), g)
                for e, (x, y, g) in enumerate(k.noktalar)
            )))
        olcumler, _ = gorunum_olc(kareler, onden=False)
        self.assertEqual(len(olcumler), 2)
        for olcum in olcumler:
            self.assertAlmostEqual(olcum["kalca_derinlik_aci"], 95, delta=4)
            self.assertAlmostEqual(olcum["govde_egim_aci"], 30, delta=4)


class YanlisBilekTesti(unittest.TestCase):
    """Gerçek videolarda görüldü: çömelince bilek, ellerin ya da dizin üstünde bulunabiliyor."""

    def boz(self, kareler, bas, son):
        sonuc = []
        for k in kareler:
            n = list(k.noktalar)
            if bas < k.zaman < son:
                for diz, bilek in ((13, 15), (14, 16)):
                    n[bilek] = (n[diz][0], n[diz][1] + 10, 0.95)
            sonuc.append(Kare(k.zaman, tuple(n)))
        return sonuc

    def test_ayakta_kayan_bilek_sahte_tekrar_olusturmaz(self):
        olcumler, _ = gorunum_olc(self.boz(yan({}, {}), 0.1, 0.8), onden=False)
        self.assertEqual(len(olcumler), 2)

    def test_dipte_kayan_bilekten_olcum_verilmez(self):
        olcumler, uyarilar = gorunum_olc(self.boz(cekim({}, {}), 1.2, 3.3), onden=True)
        self.assertIsNone(olcumler[0]["diz_valgus_aci"])
        self.assertAlmostEqual(olcumler[1]["diz_valgus_aci"], 0, delta=1)
        self.assertIn("güvenilir bulunamadı", uyarilar[0])
        olcumler, _ = gorunum_olc(self.boz(yan({}, {}), 1.2, 3.3), onden=False)
        self.assertIsNone(olcumler[0]["kalca_derinlik_aci"])
        self.assertAlmostEqual(olcumler[1]["kalca_derinlik_aci"], 90, delta=1)

    def test_setler_arasi_adim_atmak_olcumu_bozmaz(self):
        kareler = [Kare(k.zaman, tuple((x + 90 * (k.zaman > 4), y, g) for x, y, g in k.noktalar)) for k in yan({}, {})]
        olcumler, _ = gorunum_olc(kareler, onden=False)
        for olcum in olcumler:
            self.assertAlmostEqual(olcum["kalca_derinlik_aci"], 90, delta=1)


class KapaliDipTesti(unittest.TestCase):
    """Gerçek videoda görüldü: yüz bulanıklığı çömelince omzu kapatıyor, eğim olduğundan az çıkıyordu."""

    def degistir(self, bas, son, nokta):
        """İki tekrardan ilkinin bas-son saniyeleri arasında kareyi değiştirir."""
        return [nokta(k) if bas < k.zaman < son else k for k in yan({"egim": 50}, {"egim": 50})]

    def denetle(self, kareler, derinlik):
        olcumler, uyarilar = gorunum_olc(kareler, onden=False)
        self.assertEqual(len(olcumler), 2)
        self.assertIsNone(olcumler[0]["govde_egim_aci"])
        self.assertEqual(olcumler[0]["kalca_derinlik_aci"] is None, derinlik is None)
        self.assertAlmostEqual(olcumler[1]["govde_egim_aci"], 50, delta=1)
        self.assertIn("güvenilir bulunamadı", uyarilar[0])

    def test_omuz_gorunmezse(self):
        self.denetle(self.degistir(1.75, 2.6, lambda k: Kare(k.zaman, tuple(
            (x, y, 0.2 if e in (5, 6) else g) for e, (x, y, g) in enumerate(k.noktalar)))), 90)

    def test_omuz_yanlis_yerde_bulunursa(self):
        def kaydir(k):  # Omuz, gövdenin ortasında tahmin edilmiş
            n = list(k.noktalar)
            for omuz, kalca in ((5, 11), (6, 12)):
                n[omuz] = (n[kalca][0], (n[omuz][1] + n[kalca][1]) / 2, 0.8)
            return Kare(k.zaman, tuple(n))
        self.denetle(self.degistir(1.6, 2.9, kaydir), 90)

    def test_sporcu_dibin_cogunda_bulunamazsa(self):
        # Her boşluk 0,5 sn'den kısa olduğu için tekrar sayılır, ama dibin çoğu görülmez.
        bosluklar = ((1.55, 1.95), (2.05, 2.45), (2.55, 2.95))
        kareler = [
            Kare(k.zaman, None) if any(a < k.zaman < b for a, b in bosluklar) else k
            for k in yan({"egim": 50}, {"egim": 50})
        ]
        self.denetle(kareler, None)


class SporcuSecmeTesti(unittest.TestCase):
    """Gerçek videoda görüldü: sporcu bir an bulunamayınca arkadaki kişi ölçülüyordu."""
    SPORCU, ARKADAKI = ((0.0, 0.0, 0.9),) * 17, ((1.0, 1.0, 0.9),) * 17

    def sec(self, ham):
        return [{None: "-", self.SPORCU: "S", self.ARKADAKI: "A"}[k.noktalar] for k in poz.sporcuyu_sec(ham)]

    def test_sporcu_kaybolunca_baskasina_atlanmaz(self):
        sporcu, arkadaki = ((100, 100, 300, 700), self.SPORCU), ((420, 80, 520, 600), self.ARKADAKI)
        ham = [(i / 15, [arkadaki] if 20 <= i < 30 else [arkadaki, sporcu]) for i in range(60)]
        self.assertEqual(self.sec(ham), ["S"] * 20 + ["-"] * 10 + ["S"] * 30)

    def test_comelince_kuculen_sporcu_birakilmaz(self):
        arkadaki = ((420, 80, 640, 690), self.ARKADAKI)
        ham = [(i / 15, [((90, 400 if i % 30 > 20 else 100, 320, 700), self.SPORCU), arkadaki]) for i in range(60)]
        self.assertEqual(self.sec(ham), ["S"] * 60)

    def test_bos_kareler(self):
        self.assertEqual(self.sec([(0.0, []), (0.1, [((0, 0, 10, 20), self.SPORCU)])]), ["-", "S"])
        self.assertEqual(poz.sporcuyu_sec([]), [])


class SetTesti(unittest.TestCase):
    def test_iki_video_birlesir(self):
        h = [{"valgus": (5, 5), "uyluk": 90, "egim": 30}, {"valgus": (18, 18), "uyluk": 110, "egim": 45}]
        tekrarlar, _ = seti_olc(cekim(*h), yan(*h), set_no=2)
        self.assertEqual([(t["set"], t["tekrar"]) for t in tekrarlar], [(2, 1), (2, 2)])
        for t, valgus, egim, kalca in zip(tekrarlar, (5, 18), (30, 45), (90, 110)):
            self.assertAlmostEqual(t["diz_valgus_aci"], valgus, delta=1)
            self.assertAlmostEqual(t["govde_egim_aci"], egim, delta=1)
            self.assertAlmostEqual(t["kalca_derinlik_aci"], kalca, delta=1)

    def test_tek_videoda_diger_acilar_bos_kalir(self):
        self.assertIsNone(seti_olc(None, yan({}), 1)[0][0]["diz_valgus_aci"])
        self.assertIsNone(seti_olc(cekim({}), None, 1)[0][0]["kalca_derinlik_aci"])

    def test_tekrar_sayisi_tutmazsa_eslestirilmez(self):
        with self.assertRaisesRegex(PozHatasi, "ön videoda 1, yan videoda 2"):
            seti_olc(cekim({}), yan({}, {}), 1)


if __name__ == "__main__":
    unittest.main()
