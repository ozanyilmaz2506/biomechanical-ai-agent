"""Eklem noktalarından tekrarları bulur ve açıları hesaplar.

Yalnızca geometri içerir, harici kütüphane gerektirmez. Açı tanımları standartlar.md
içindeki "Açılar nasıl tanımlanıyor?" bölümüyle aynıdır. Görüntü koordinatlarında y
aşağı doğru artar.
"""
import math
from dataclasses import dataclass
from statistics import median

# COCO eklem numaraları: (sol, sağ)
OMUZ, KALCA, DIZ, BILEK = (5, 6), (11, 12), (13, 14), (15, 16)
SOL, SAG = 0, 1

GUVEN_ESIGI = 0.5      # Bunun altındaki eklem noktaları görülmemiş sayılır
# Kalça yüksekliği, ayaktaki yüksekliğe oranla (1 = tam ayakta):
AYAKTA = 0.90          # Bunun üstü ayakta duruştur
DOGRULMA = 0.80        # Tekrarlar arasında en az bu kadar doğrulmak gerekir
TEKRAR_INISI = 0.15    # Bu kadar inip kalkmak bir tekrardır
SIG_INIS = 0.13        # Bundan küçük oynamalar yok sayılır, aradakiler "sığ iniş" olarak bildirilir
EN_KISA_TEKRAR_SN = 0.5
EN_UZUN_BOSLUK_SN = 0.5
PENCERE = 5            # Tek karelik sıçramaları eleyen medyan filtresi
# Yerden ağırlık alma: gövde yaklaşık 70°'den fazla eğilir ama kalça az iner. Kalça bu orandan
# fazla iniyorsa hareket squattır ve aşırı eğim atlanmaz, raporlanır.
EN_COK_EGILME = 0.35
SQUAT_INISI = 0.60
# Omuz genişliği / gövde boyu. Gerçek videolarda yandan 0,06-0,22, önden 0,41-0,75 ölçüldü.
# Çapraz çekim (0,39-0,62) bu oranla önden ayırt edilemez; onu iki diz arasındaki fark yakalar.
YAN_EN_COK_ORAN = 0.35
EN_COK_DIZ_FARKI = 15.0
CEVRE_SN = 5.0         # Ayakta duruş bu kadar öncesi ve sonrasına bakılarak bulunur (kamera kayabilir)
EN_COK_KISI_KAYMASI = 0.20  # Kişinin yerden bastığı nokta, boyunun bu oranından fazla kayarsa başkasıdır
EN_COK_GOVDE_FARKI = 0.30  # Gövde boyu ayaktakinden bu orandan fazla farklıysa omuz ya da kalça yanlış bulunmuştur
EN_COK_AYAK_KAYMASI = 0.15  # Squatta ayak yerinden oynamaz. Bacak boyunun bu oranından fazla kayan bilek yanlış bulunmuştur

Nokta = tuple[float, float, float]  # x, y, güven
Kutu = tuple[float, float, float, float]  # sol, üst, sağ, alt


class PozHatasi(Exception):
    """Görüntüden güvenilir ölçüm çıkarılamadı."""


@dataclass(frozen=True)
class Kare:
    zaman: float
    noktalar: tuple[Nokta, ...] | None  # None: karede kişi bulunamadı


@dataclass(frozen=True)
class Tekrar:
    bas: float
    son: float


def sporcuyu_sec(ham: list[tuple[float, list[tuple[Kutu, tuple[Nokta, ...]]]]]) -> list[Kare]:
    """Her karede bulunan kişiler arasından sporcuyu seçer.

    Sporcu, çevredeki karelerin çoğunda en büyük görünen kişidir ve ayakları yerinden oynamaz.
    O yerde kimse bulunamazsa kare boş bırakılır; arkadaki başka biri sporcunun yerine geçmez.
    """
    def alan(kisi):
        sol, ust, sag, alt = kisi[0]
        return (sag - sol) * (alt - ust)

    enler = [(z, max(kisiler, key=alan)[0]) for z, kisiler in ham if kisiler]
    kareler = []
    for zaman, kisiler in ham:
        yakin = [k for z, k in enler if abs(z - zaman) <= CEVRE_SN]
        secilen = None
        if kisiler:
            x, y = median((k[0] + k[2]) / 2 for k in yakin), median(k[3] for k in yakin)
            boy = median(k[3] - k[1] for k in yakin)

            def uzaklik(kisi):
                return math.dist(((kisi[0][0] + kisi[0][2]) / 2, kisi[0][3]), (x, y))

            aday = min(kisiler, key=uzaklik)
            if uzaklik(aday) <= EN_COK_KISI_KAYMASI * boy:
                secilen = aday[1]
        kareler.append(Kare(zaman, secilen))
    return kareler


def _nokta(kare: Kare, eklem: tuple[int, int], taraf: int) -> Nokta | None:
    if kare.noktalar is None:
        return None
    nokta = kare.noktalar[eklem[taraf]]
    return nokta if nokta[2] >= GUVEN_ESIGI else None


def dikeyle_aci(alt: Nokta, ust: Nokta) -> float:
    """alt→ust çizgisinin yukarı yönle açısı: 0° dik yukarı, 90° yatay, 180° dik aşağı."""
    return math.degrees(math.atan2(abs(ust[0] - alt[0]), alt[1] - ust[1]))


def govde_egimi(kare: Kare, taraf: int) -> float | None:
    kalca, omuz = _nokta(kare, KALCA, taraf), _nokta(kare, OMUZ, taraf)
    return dikeyle_aci(kalca, omuz) if kalca and omuz else None


def uyluk_acisi(kare: Kare, taraf: int) -> float | None:
    kalca, diz = _nokta(kare, KALCA, taraf), _nokta(kare, DIZ, taraf)
    return dikeyle_aci(kalca, diz) if kalca and diz else None


def diz_ice_acisi(kare: Kare, taraf: int) -> float | None:
    """Ayak bileği–diz çizgisinin dikeyden sapması; diz diğer bacağa doğruysa artı."""
    diz, bilek = _nokta(kare, DIZ, taraf), _nokta(kare, BILEK, taraf)
    diger = _nokta(kare, BILEK, 1 - taraf)
    if not (diz and bilek and diger) or diger[0] == bilek[0]:
        return None
    ice = 1 if diger[0] > bilek[0] else -1
    return math.degrees(math.atan2((diz[0] - bilek[0]) * ice, bilek[1] - diz[1]))


def govde_boyu(kare: Kare, taraf: int) -> float | None:
    """Omuz-kalça uzaklığı (piksel)."""
    omuz, kalca = _nokta(kare, OMUZ, taraf), _nokta(kare, KALCA, taraf)
    return math.dist(omuz[:2], kalca[:2]) if omuz and kalca else None


def ayak_yeri(kareler: list[Kare], taraf: int) -> tuple[float, float] | None:
    """Ayak bileğinin karelerdeki ortanca konumu."""
    bilekler = [b for k in kareler if (b := _nokta(k, BILEK, taraf))]
    return (median(b[0] for b in bilekler), median(b[1] for b in bilekler)) if bilekler else None


def govde_yuksekligi(kare: Kare) -> float | None:
    """Omzun kalçadan yüksekliği (piksel), görülen tarafların ortalaması."""
    degerler = []
    for taraf in (SOL, SAG):
        omuz, kalca = _nokta(kare, OMUZ, taraf), _nokta(kare, KALCA, taraf)
        if omuz and kalca:
            degerler.append(kalca[1] - omuz[1])
    return sum(degerler) / len(degerler) if degerler else None


def yumusat(degerler: list[float]) -> list[float]:
    yari = PENCERE // 2
    return [median(degerler[max(0, i - yari):i + yari + 1]) for i in range(len(degerler))]


def goreli_yukseklik(kareler: list[Kare]) -> tuple[list[tuple[float, float]], float]:
    """Her kare için (zaman, kalça yüksekliği / ayaktaki yükseklik) ve ayaktaki yükseklik (piksel).

    Yükseklik, o karedeki bilekten değil ayağın sabit yerinden ölçülür; böylece bileğin
    bir an yanlış bulunması sahte tekrar oluşturmaz.
    """
    gorulen = sum(
        any(_nokta(k, KALCA, t) and _nokta(k, BILEK, t) for t in (SOL, SAG)) for k in kareler
    )
    if gorulen < PENCERE or gorulen < len(kareler) / 2:
        raise PozHatasi("kalça ve ayak bilekleri videonun en az yarısında net görünmüyor")

    def cevre(dizi, zaman):
        return [d for d in dizi if abs(d[0] - zaman) <= CEVRE_SN]

    bilekler = [[(k.zaman, b[1]) for k in kareler if (b := _nokta(k, BILEK, t))] for t in (SOL, SAG)]
    ham = []
    for kare in kareler:
        degerler = []
        for t in (SOL, SAG):
            kalca, yakin = _nokta(kare, KALCA, t), cevre(bilekler[t], kare.zaman)
            if kalca and yakin:
                degerler.append(median(y for _, y in yakin) - kalca[1])
        if degerler:
            ham.append((kare.zaman, sum(degerler) / len(degerler)))
    boylar = list(zip([z for z, _ in ham], yumusat([y for _, y in ham])))

    def ayakta(dizi):
        sirali = sorted(y for _, y in dizi)
        return sirali[int(0.9 * (len(sirali) - 1))]

    genel = ayakta(boylar)
    if genel <= 0:
        raise PozHatasi("ayakta duruş bulunamadı")
    # Uzun süre çömelik kalınırsa çevrede ayakta kare olmaz; referans genelin çok altına inmemeli.
    return [(z, y / max(ayakta(cevre(boylar, z)), 0.7 * genel)) for z, y in boylar], genel


def durus_noktalari(sinyal: list[tuple[float, float]]) -> list[int]:
    """Kalçanın yeniden alçalmadan önce ulaştığı tepe noktalarının sıra numaraları.

    Sabit bir "ayakta" eşiği yerine iniş-kalkış dönüşlerine bakılır; böylece tekrarlar
    arasında tam doğrulmayan sporcunun iki tekrarı birleşmez.
    """
    tepeler = []
    tepe = dip = 0
    yukseliyor = True
    for i, (_, oran) in enumerate(sinyal):
        if yukseliyor:
            if oran >= sinyal[tepe][1]:
                tepe = i
            elif sinyal[tepe][1] - oran >= SIG_INIS:
                tepeler.append(tepe)
                yukseliyor, dip = False, i
        elif oran <= sinyal[dip][1]:
            dip = i
        elif oran - sinyal[dip][1] >= SIG_INIS:
            yukseliyor, tepe = True, i
    # Video kalkış sırasında biterse son nokta duruş değildir, tekrar yarım kalmıştır.
    if yukseliyor and sinyal and (tepe < len(sinyal) - 1 or sinyal[tepe][1] >= AYAKTA):
        tepeler.append(tepe)
    return [t for t in tepeler if sinyal[t][1] >= DOGRULMA]


def tekrarlari_bul(sinyal: list[tuple[float, float]]) -> tuple[list[Tekrar], list[str]]:
    """İki duruş arasındaki inişleri bulur. Sayılmayan inişler uyarı olarak döner."""
    tekrarlar, uyarilar = [], []
    bosluklar = [(a, b) for (a, _), (b, _) in zip(sinyal, sinyal[1:]) if b - a > EN_UZUN_BOSLUK_SN]
    tepeler = durus_noktalari(sinyal)
    for sol, sag in zip(tepeler, tepeler[1:]):
        dip = min(range(sol, sag + 1), key=lambda i: sinyal[i][1])
        inis = min(sinyal[sol][1], sinyal[sag][1]) - sinyal[dip][1]
        # Tekrar, duruştan son ayrılışla duruşa ilk dönüş arasıdır.
        ust_sol, ust_sag = (min(AYAKTA, sinyal[t][1] - 0.02) for t in (sol, sag))
        bas = next(sinyal[i][0] for i in range(dip, sol - 1, -1) if sinyal[i][1] >= ust_sol)
        son = next(sinyal[i][0] for i in range(dip, sag + 1) if sinyal[i][1] >= ust_sag)
        if any(a < son and b > bas for a, b in bosluklar):
            continue  # Aşağıda bildirilir
        if inis < TEKRAR_INISI:
            uyarilar.append(f"{bas:.1f}. saniyedeki iniş çok sığ, tekrar sayılmadı")
        elif son - bas >= EN_KISA_TEKRAR_SN:
            tekrarlar.append(Tekrar(bas, son))
    uyarilar += [f"{a:.1f}-{b:.1f}. saniyeler arasında görüntü koptu, o aradaki tekrar sayılmadı" for a, b in bosluklar]
    if tepeler:
        ilk, son_tepe = tepeler[0], tepeler[-1]
        if sinyal[ilk][1] - min(o for _, o in sinyal[:ilk + 1]) >= TEKRAR_INISI:
            uyarilar.append("videonun başındaki tekrarın başlangıcı görünmüyor, sayılmadı")
        if sinyal[son_tepe][1] - min(o for _, o in sinyal[son_tepe:]) >= TEKRAR_INISI:
            uyarilar.append("videonun sonundaki tekrar tamamlanmamış, sayılmadı")
    return tekrarlar, uyarilar


def _seri(kareler: list[Kare], olcum, taraf: int) -> list[float]:
    """Kareler boyunca yumuşatılmış ölçüm. Karelerin yarısından azı görülüyorsa boş."""
    degerler = [d for k in kareler if (d := olcum(k, taraf)) is not None]
    return yumusat(degerler) if len(degerler) >= max(3, len(kareler) / 2) else []


def dip_kareleri(kareler: list[Kare], sinyal: list[tuple[float, float]]) -> list[Kare]:
    """Tekrarın alt yarısındaki kareler.

    Sporcunun bulunamadığı bitişik kareler de alınır; yoksa dibin görülmediği fark edilmez.
    """
    oranlar = dict(sinyal)
    bilinen = [oranlar[k.zaman] for k in kareler if k.zaman in oranlar]
    if not bilinen:
        return []
    orta = (1 + min(bilinen)) / 2
    altta = [i for i, k in enumerate(kareler) if oranlar.get(k.zaman, 2) <= orta]
    bas, son = altta[0], altta[-1]
    while bas > 0 and kareler[bas - 1].zaman not in oranlar:
        bas -= 1
    while son < len(kareler) - 1 and kareler[son + 1].zaman not in oranlar:
        son += 1
    return [k for k in kareler[bas:son + 1] if oranlar.get(k.zaman, 0) <= orta]


def gorunen_taraf(kareler: list[Kare]) -> int:
    """Yan görünümde kameraya yakın (daha güvenle görülen) taraf."""
    def guven(taraf):
        return sum(
            k.noktalar[eklem[taraf]][2]
            for k in kareler if k.noktalar
            for eklem in (OMUZ, KALCA, DIZ, BILEK)
        )
    return SOL if guven(SOL) >= guven(SAG) else SAG


def omuz_orani(kareler: list[Kare]) -> float | None:
    """Omuz genişliği / gövde boyu. Önden bakışta büyük, yandan bakışta küçüktür."""
    oranlar = []
    for kare in kareler:
        noktalar = [_nokta(kare, eklem, t) for eklem in (OMUZ, KALCA) for t in (SOL, SAG)]
        if not all(noktalar):
            continue
        o_sol, o_sag, k_sol, k_sag = noktalar
        govde = math.dist(
            ((o_sol[0] + o_sag[0]) / 2, (o_sol[1] + o_sag[1]) / 2),
            ((k_sol[0] + k_sag[0]) / 2, (k_sol[1] + k_sag[1]) / 2),
        )
        if govde > 0:
            oranlar.append(abs(o_sol[0] - o_sag[0]) / govde)
    return median(oranlar) if oranlar else None


def _arasi(kareler: list[Kare], tekrar: Tekrar) -> list[Kare]:
    return [k for k in kareler if tekrar.bas <= k.zaman <= tekrar.son]


def ayaklari_denetle(
    kareler: list[Kare], tekrar: Tekrar, sinyal: list[tuple[float, float]], bacak_boyu: float
) -> list[Kare]:
    """Tekrarın kareleri. Tekrarın hemen öncesi ve sonrasındaki yerinden kayan bilekler görülmemiş sayılır."""
    duruslar = {
        z for z, o in sinyal
        if o >= DOGRULMA and (tekrar.bas - 1 <= z <= tekrar.bas or tekrar.son <= z <= tekrar.son + 1)
    }
    cevre = [k for k in kareler if k.zaman in duruslar]
    yerler = [ayak_yeri(cevre, t) for t in (SOL, SAG)]
    sonuc = []
    for kare in _arasi(kareler, tekrar):
        if kare.noktalar:
            noktalar = list(kare.noktalar)
            for eklem, yer in zip(BILEK, yerler):
                x, y, _ = noktalar[eklem]
                if yer is None or math.dist((x, y), yer) > EN_COK_AYAK_KAYMASI * bacak_boyu:
                    noktalar[eklem] = (x, y, 0.0)
            kare = Kare(kare.zaman, tuple(noktalar))
        sonuc.append(kare)
    return sonuc


def one_egilme_mi(
    kareler: list[Kare], tekrar: Tekrar, sinyal: list[tuple[float, float]], ayakta_boy: float
) -> bool:
    """Yerden ağırlık alıp bırakmayı squattan ayırır.

    Yalnızca yan görünümde kullanılır: önden bakan kamera yüksekteyse gerçek squat da böyle görünür.
    """
    if min(o for z, o in sinyal if tekrar.bas <= z <= tekrar.son) < SQUAT_INISI:
        return False
    boylar = [b for k in _arasi(kareler, tekrar) if (b := govde_yuksekligi(k)) is not None]
    return bool(boylar) and min(yumusat(boylar)) < EN_COK_EGILME * ayakta_boy


def yan_olc(
    kareler: list[Kare], taraf: int, sinyal: list[tuple[float, float]], ayakta_govde: float | None
) -> dict[str, float | None]:
    """Gövde eğimini ve kalça derinliğini ölçer.

    İki açı da en uç değerini dipte alır. Dipteki karelerin yarısından azı görülüyorsa kalan
    karelerden çıkan değer olduğundan iyi görüneceği için verilmez.
    """
    def egim_olc(kare, t):
        # Omuz kapanınca (örn. bulanık yüz) model yerini tahmin eder ve gövde kısalmış görünür.
        boy = govde_boyu(kare, t)
        if boy is None or (ayakta_govde and abs(boy / ayakta_govde - 1) > EN_COK_GOVDE_FARKI):
            return None
        return govde_egimi(kare, t)

    # Bileği yanlış bulunan karede diz de güvenilir değildir.
    saglam = [k if _nokta(k, BILEK, taraf) else Kare(k.zaman, None) for k in kareler]
    dip = dip_kareleri(saglam, sinyal)
    egim, uyluk = (
        _seri(saglam, olcum, taraf) if _seri(dip, olcum, taraf) else [] for olcum in (egim_olc, uyluk_acisi)
    )
    return {
        "govde_egim_aci": round(max(egim), 1) if egim else None,
        "kalca_derinlik_aci": round(min(uyluk), 1) if uyluk else None,
    }


def on_olc(
    kareler: list[Kare], sinyal: list[tuple[float, float]]
) -> tuple[dict[str, float | None], str | None]:
    """Valgusu ölçer; ölçülemezse nedenini de döndürür.

    Yalnızca inişin alt yarısına bakılır, çünkü geniş duruşta düz bacak da içe eğik görünür.
    Her diz için bu bölümdeki en içe konum alınır.
    Kamera biraz yana dönükse öne giden dizler bir bacakta içe, diğerinde dışa kaçmış görünür.
    Ortalama bu hatayı siler. Fark büyükse nedenin kamera mı, tek dizin kaçması mı olduğu
    bilinemez; bu yüzden değer verilmez.
    """
    secilen = dip_kareleri(kareler, sinyal)
    sol, sag = (_seri(secilen, diz_ice_acisi, t) for t in (SOL, SAG))
    if not sol or not sag:
        return {"diz_valgus_aci": None}, "dizler ve ayaklar güvenilir bulunamadı, valgus ölçülmedi"
    fark = abs(max(sol) - max(sag))
    if fark > EN_COK_DIZ_FARKI:
        return {"diz_valgus_aci": None}, (
            f"iki diz arasında {fark:.0f}° fark var (sol {max(sol):.0f}°, sağ {max(sag):.0f}°), valgus ölçülmedi. "
            "Kamera tam önde değil ya da tek diz kaçıyor olabilir, videoyu gözle kontrol edin"
        )
    return {"diz_valgus_aci": round((max(sol) + max(sag)) / 2, 1)}, None


def gorunum_olc(kareler: list[Kare], onden: bool) -> tuple[list[dict], list[str]]:
    """Tek bir videodaki tekrarların ölçümlerini ve uyarıları döndürür."""
    ad = "ön" if onden else "yan"
    sinyal, bacak_boyu = goreli_yukseklik(kareler)
    ayakta_zamanlar = {z for z, o in sinyal if o >= AYAKTA}
    ayakta = [k for k in kareler if k.zaman in ayakta_zamanlar]

    oran = omuz_orani(ayakta)
    if oran is None and onden:
        raise PozHatasi("ön videoda iki omuz ve iki kalça birlikte görünmüyor")
    if oran is not None and (oran <= YAN_EN_COK_ORAN) == onden:
        beklenen = "önden" if onden else "tam yandan"
        raise PozHatasi(f"{ad} video {beklenen} çekilmemiş görünüyor (omuz oranı {oran:.2f}), açılar yanlış çıkar")

    tekrarlar, uyarilar = tekrarlari_bul(sinyal)
    boylar = [b for k in ayakta if (b := govde_yuksekligi(k)) is not None]
    ayakta_boy = median(boylar) if boylar else 0
    olcumler = []
    taraf = gorunen_taraf(kareler)
    govdeler = [b for k in ayakta if (b := govde_boyu(k, taraf)) is not None]
    ayakta_govde = median(govdeler) if govdeler else None
    for tekrar in tekrarlar:
        if not onden and one_egilme_mi(kareler, tekrar, sinyal, ayakta_boy):
            uyarilar.append(f"{tekrar.bas:.1f}. saniyedeki hareket squat değil öne eğilme görünüyor, sayılmadı")
            continue
        neden = None
        denetli = ayaklari_denetle(kareler, tekrar, sinyal, bacak_boyu)
        if onden:
            olcum, neden = on_olc(denetli, sinyal)
        else:
            olcum = yan_olc(denetli, taraf, sinyal, ayakta_govde)
            if None in olcum.values():
                neden = "eklemler güvenilir bulunamadı, eksik ölçüm var"
        olcumler.append(olcum)
        if neden:
            uyarilar.append(f"{len(olcumler)}. tekrar: {neden}")
    if not olcumler:
        raise PozHatasi(f"{ad} videoda tamamlanmış squat tekrarı bulunamadı")
    return olcumler, [f"{ad} video: {u}" for u in uyarilar]


def seti_olc(on: list[Kare] | None, yan: list[Kare] | None, set_no: int) -> tuple[list[dict], list[str]]:
    """Bir setin ön ve/veya yan videosunu seans JSON'undaki tekrar kayıtlarına çevirir.

    Tek video varsa diğer açılar null yazılır; agent.py bunları "ölçülmemiş" sayar.
    """
    sonuclar, uyarilar = [], []
    for kareler, onden in ((on, True), (yan, False)):
        if kareler is not None:
            olcumler, yeni = gorunum_olc(kareler, onden)
            sonuclar.append(olcumler)
            uyarilar += yeni
    if len({len(o) for o in sonuclar}) > 1:
        raise PozHatasi(
            f"ön videoda {len(sonuclar[0])}, yan videoda {len(sonuclar[1])} tekrar bulundu. "
            "Tekrarlar eşleştirilemez; ağırlık alma anlarını çıkarıp iki videoyu aynı tekrarları içerecek şekilde kırpın"
        )
    bos = {"diz_valgus_aci": None, "govde_egim_aci": None, "kalca_derinlik_aci": None}
    tekrarlar = []
    for sira, parcalar in enumerate(zip(*sonuclar), 1):
        kayit = {"set": set_no, "tekrar": sira, **bos}
        for parca in parcalar:
            kayit.update(parca)
        tekrarlar.append(kayit)
    return tekrarlar, uyarilar
