"""İsteğe bağlı yapay zekâ yorumu. Bilgisayarda çalışan Ollama'yı kullanır.

Dil modeli risk puanını değiştiremez ve öneri uyduramaz:
- Her setin riskini doğru okuduğunu göstermek zorundadır, yanlışsa yorum alınmaz.
- Önceliği yalnızca standartlar.md'deki, bu seansta çıkmış öneriler arasından seçer.
- Kendi cümlelerinde yeni sayı ya da tıbbi ifade geçerse yorum alınmaz.
- Ölçülemeyen değerleri görmez; bunlardan söz ederse yorum alınmaz.
- Setlerin riskine açıkça ters düşen bir cümle yazarsa yorum alınmaz.
"""
import json
import re
import urllib.error
import urllib.request

from .analiz import ORTA, UYGUN, YUKSEK, TekrarSonucu

# Adres bilerek sabit: seans verisi bu bilgisayardan dışarı çıkmamalı.
ADRES = "http://127.0.0.1:11434"
VARSAYILAN_MODEL = "gemma3:4b"
ZAMAN_ASIMI_SN = 300  # İlk istekte modelin belleğe yüklenmesi uzun sürebilir
EN_UZUN = 600

RISK_SOZU = {YUKSEK: "Yüksek", ORTA: "Orta", UYGUN: "Uygun", None: "Değerlendirilemedi"}
SISTEM = (
    "Sen bir kuvvet antrenörünün asistanısın. Verilen bulguları Türkçe özetle.\n"
    "- setler: her setin numarasını ve riskini bulgulardaki gibi yaz.\n"
    "- degisim: formun setler boyunca nasıl değiştiğini en fazla iki kısa cümleyle anlat. Yalnızca "
    "verilen bulguları kullan. Hangi sette hangi ölçümün sınırı aştığını söyle. Öneri verme, teşhis "
    "koyma, tekrar sayısından söz etme.\n"
    "- oncelik: sporcunun önce uygulaması gereken öneriyi listeden seç."
)
YASAK = re.compile(
    r"teşhis|tedavi|ilaç|hastalı|yırtı[kğ]|kopma|ameliyat|fıtı[kğ]"
    r"|sakat|yaralan|zedelen|menisk|travma|\bincin|\bağrı",
    re.IGNORECASE,
)
SAYI = re.compile(r"\d+(?:[.,]\d+)?")
TEKRAR_SAYISI = re.compile(r"\d+\s+tekrar", re.IGNORECASE)

# Çelişki denetimi küçük harfe çevrilmiş metinde yapılır.
SIRA_SOZU = ("birinci", "ikinci", "üçüncü", "dördüncü", "beşinci", "altıncı", "yedinci", "sekizinci", "dokuzuncu", "onuncu")
SET_SOZU = re.compile(rf"\b(ilk|son|{'|'.join(SIRA_SOZU)}|\d+\.)\s+set|\bset\s+(\d+)")
CUMLECIK = re.compile(r"(?<!\d)[.!?]\s+|;\s*|,\s+|\b(?:ancak|ama|fakat|iken)\b")
HEPSI_UYGUN = re.compile(
    r"\bhiçbir\b.*(?:aşma|aşılma|çıkma|taşma|yok|görülme|gözlenme)"
    r"|\b(?:sorun|sapma|aşım|problem)\w*\s+(?:yok|görülme|gözlenme|bulunma)"
    r"|\b(?:tüm|bütün|her)\b.*(?:uygun|güvenli|normal|sınır\w* içinde)(?!.*değil)"
)
SINIR_ASILDI = re.compile(r"\baştı|\başmış|\başıldı|\başılmış|dışına (?:çıktı|çıkmış|taştı|taşmış)")
DUZELDI = re.compile(r"\bdüzeldi|\bdüzelmiş|\biyileş(?!medi|memiş)|\btoparlandı")
BOZULDU = re.compile(r"\bbozuldu|\bbozulmuş|\bkötüleş(?!medi|memiş)")


class YorumHatasi(Exception):
    """Yorum üretilemedi ya da güvenlik kontrolünden geçmedi."""


def set_riskleri(sonuclar: list[TekrarSonucu]) -> dict[str, str]:
    """Her setin en kötü tekrarının riski."""
    kotuden_iyiye = [YUKSEK, ORTA, None, UYGUN]
    riskler: dict[str, int | None] = {}
    for s in sonuclar:
        ad = str(s.set_no)
        riskler[ad] = min(riskler.get(ad, UYGUN), s.risk, key=kotuden_iyiye.index)
    return {ad: RISK_SOZU[r] for ad, r in riskler.items()}


def onerileri_topla(sonuclar: list[TekrarSonucu]) -> list[str]:
    """Sapmaların önerileri. Sapma yoksa eksik ölçümlerin önerileri, o da yoksa olumlu sonuç."""
    olcumler = [o for s in sonuclar for o in s.olcumler if o.oneri]
    sapmalar = [o for o in olcumler if o.risk is not None]
    return list(dict.fromkeys(o.oneri for o in sapmalar or olcumler)) or ["Form stabil, devam edilebilir"]


def olculemeyenler(sonuclar: list[TekrarSonucu]) -> list[str]:
    return list(dict.fromkeys(o.ad for s in sonuclar for o in s.olcumler if o.risk is None))


def bulgulari_yaz(hareket: str, sonuclar: list[TekrarSonucu]) -> str:
    """Modele giden metin. Sporcu kodu, tarih ve dosya adı bilerek eklenmez."""
    eksik = olculemeyenler(sonuclar)
    satirlar = [f"Hareket: {hareket}"]
    for ad, risk in set_riskleri(sonuclar).items():
        satirlar.append(f"Set {ad} - risk: {risk}")
        for s in sonuclar:
            if str(s.set_no) == ad:
                olcumler = ", ".join(
                    f"{o.ad} {o.deger} ({'uygun' if o.risk == UYGUN else 'sınır dışında'})"
                    for o in s.olcumler if o.ad not in eksik
                )
                satirlar.append(f"  {s.tekrar_no}. tekrar: {olcumler}")
    satirlar += ["Öneriler:", *(f"  - {o}" for o in onerileri_topla(sonuclar))]
    return "\n".join(satirlar)


def _sema(sonuclar: list[TekrarSonucu]) -> dict:
    """Ollama'nın yanıtı uymaya zorladığı JSON şeması."""
    riskler = set_riskleri(sonuclar)
    return {
        "type": "object",
        "required": ["setler", "degisim", "oncelik"],
        "properties": {
            "setler": {
                "type": "array",
                "minItems": len(riskler),
                "maxItems": len(riskler),
                "items": {
                    "type": "object",
                    "required": ["set", "risk"],
                    "properties": {
                        "set": {"type": "string", "enum": list(riskler)},
                        "risk": {"type": "string", "enum": list(RISK_SOZU.values())},
                    },
                },
            },
            "degisim": {"type": "string"},
            "oncelik": {"type": "string", "enum": onerileri_topla(sonuclar)},
        },
    }


def kucuk(metin: str) -> str:
    """Türkçe küçük harf: İ→i, I→ı."""
    return metin.replace("İ", "i").replace("I", "ı").lower()


def olcumden_soz_ediyor(metin: str, ad: str) -> bool:
    """'Diz valgus' için 'valgus', 'dizler', 'dizde' gibi kısaltılmış ya da ek almış biçimleri de bulur."""
    kokler = [k[:-1] if len(k) > 4 and k[-1] in "ıiuü" else k for k in kucuk(ad).split()]
    return any(re.search(rf"\b{re.escape(kok)}", kucuk(metin)) for kok in kokler)


def celiski_bul(metin: str, riskler: dict[str, str]) -> str | None:
    """Set risklerine açıkça ters düşen ilk ifade. Her yanlışı bulamaz, yalnızca bilinen kalıplara bakar."""
    adlar, uygun = list(riskler), RISK_SOZU[UYGUN]

    def set_adi(eslesme):
        soz = eslesme[1] or eslesme[2]
        if soz in ("ilk", "son"):
            return adlar[0 if soz == "ilk" else -1]
        return str(SIRA_SOZU.index(soz) + 1) if soz in SIRA_SOZU else soz.rstrip(".")

    metin = kucuk(metin)
    for parca in CUMLECIK.split(metin):
        anilan = [riskler[ad] for e in SET_SOZU.finditer(parca) if (ad := set_adi(e)) in riskler]
        if HEPSI_UYGUN.search(parca):
            if any(r != uygun for r in anilan or riskler.values()):
                return "sapma olan bir set için sorun yok diyor"
        elif SINIR_ASILDI.search(parca) and all(r == uygun for r in anilan or riskler.values()):
            return "uygun bir sette sınır aşıldı diyor"

    sira = [RISK_SOZU[r] for r in (YUKSEK, ORTA, UYGUN)]
    puanlar = [sira.index(r) for r in riskler.values() if r in sira]
    farklar = [b - a for a, b in zip(puanlar, puanlar[1:])]
    if DUZELDI.search(metin) and min(farklar, default=0) < 0 and max(farklar) <= 0:
        return "form bozulurken düzeldi diyor"
    if BOZULDU.search(metin) and max(farklar, default=0) > 0 and min(farklar) >= 0:
        return "form düzelirken bozuldu diyor"
    return None


def yaniti_denetle(yanit: dict, sonuclar: list[TekrarSonucu], bulgular: str) -> str:
    try:
        okunan = {s["set"]: s["risk"] for s in yanit["setler"]}
        degisim, oncelik = " ".join(yanit["degisim"].split()), yanit["oncelik"]
    except (KeyError, TypeError, AttributeError) as hata:
        raise YorumHatasi("model beklenen biçimde yanıt vermedi") from hata

    if okunan != set_riskleri(sonuclar):
        raise YorumHatasi("model set risklerini yanlış okudu")
    if oncelik not in onerileri_topla(sonuclar):
        raise YorumHatasi("model listede olmayan bir öneri yazdı")
    if not degisim or len(degisim) > EN_UZUN:
        raise YorumHatasi("yanıt boş ya da çok uzun")
    if YASAK.search(degisim):
        raise YorumHatasi("yanıt tıbbi ifade içeriyor")
    if TEKRAR_SAYISI.search(degisim):
        # Modeller "5. tekrar" kaydını "5 tekrar yapıldı" diye yanlış okuyabiliyor.
        raise YorumHatasi("yanıt tekrar numarasını tekrar sayısı sanmış")

    eksik = olculemeyenler(sonuclar)
    if any(olcumden_soz_ediyor(degisim, ad) for ad in eksik):
        raise YorumHatasi("yanıt ölçülemeyen bir değerden söz ediyor")
    celiski = celiski_bul(degisim, set_riskleri(sonuclar))
    if celiski:
        raise YorumHatasi(f"yanıt tabloyla çelişiyor: {celiski}")

    def sayilar(metin):
        return {float(s.replace(",", ".")) for s in SAYI.findall(metin)}

    uydurma = sayilar(degisim) - sayilar(bulgular)
    if uydurma:
        raise YorumHatasi(f"yanıtta bulgularda olmayan sayı var: {', '.join(f'{s:g}' for s in sorted(uydurma))}")
    not_ = f" Eksik ölçüm: {', '.join(eksik)}." if eksik else ""
    return f"{degisim} Öncelik: {oncelik}.{not_}"


def yorum_uret(hareket: str, sonuclar: list[TekrarSonucu], model: str = VARSAYILAN_MODEL, adres: str = ADRES) -> str:
    if "cloud" in model.lower():
        # Ollama'nın bulut modelleri veriyi internete gönderir.
        raise YorumHatasi("bulut modelleri kullanılamaz, veri bilgisayardan dışarı çıkmamalı")

    bulgular = bulgulari_yaz(hareket, sonuclar)
    istek = urllib.request.Request(
        f"{adres}/api/chat",
        data=json.dumps({
            "model": model,
            "stream": False,
            "format": _sema(sonuclar),
            "options": {"temperature": 0},
            "messages": [
                {"role": "system", "content": SISTEM},
                {"role": "user", "content": bulgular},
            ],
        }).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    # Sistemde vekil sunucu (proxy) tanımlı olsa bile istek doğrudan bu bilgisayara gider.
    acici = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with acici.open(istek, timeout=ZAMAN_ASIMI_SN) as yanit:
            icerik = json.loads(json.loads(yanit.read())["message"]["content"])
    except urllib.error.HTTPError as hata:
        ipucu = f" ('ollama pull {model}' ile indirin)" if hata.code == 404 else ""
        raise YorumHatasi(f"Ollama hata verdi: {hata.code}{ipucu}") from hata
    except TimeoutError as hata:
        raise YorumHatasi(f"model {ZAMAN_ASIMI_SN} saniyede yanıt vermedi") from hata
    except OSError as hata:
        raise YorumHatasi("Ollama'ya ulaşılamadı, çalıştığından emin olun") from hata
    except (ValueError, KeyError, TypeError) as hata:
        raise YorumHatasi("Ollama'nın yanıtı anlaşılamadı") from hata
    return yaniti_denetle(icerik, sonuclar, bulgular)
