"""standartlar.md dosyasındaki sınır ve öneri tablolarını okur."""
import re
from dataclasses import dataclass
from pathlib import Path

BASLIK = re.compile(r"^##\s+Hareket:\s*(.+?)\s*$")
SAYI = re.compile(r"^-?\d+(?:\.\d+)?$")
BOS = {"", "-", "–", "—"}

SINIR_SUTUNLARI = (
    "Ölçüm", "JSON alanı", "Güvenli alt", "Güvenli üst",
    "Yüksek risk (≥)", "Geçerli alt", "Geçerli üst",
)
ONERI_SUTUNLARI = ("JSON alanı", "Güvenli altın altında", "Güvenli üstün üstünde")


class StandartHatasi(Exception):
    """standartlar.md eksik ya da hatalı."""


@dataclass(frozen=True)
class Sinir:
    """Tek bir ölçümün sınırları ve sınır aşılınca verilecek öneriler."""
    ad: str
    alan: str
    alt: float | None
    ust: float | None
    yuksek: float | None
    gecerli_alt: float
    gecerli_ust: float
    oneri_alt: str
    oneri_ust: str


def hareket_anahtari(ad: str) -> str:
    return " ".join(ad.split()).casefold()


def _sayi(metin: str, yer: str) -> float | None:
    temiz = metin.replace("°", "").replace("−", "-").replace(",", ".").strip()
    if temiz in BOS:
        return None
    if not SAYI.match(temiz):
        raise StandartHatasi(f"{yer}: '{metin}' bir sayı değil")
    return float(temiz)


def _tablolar(satirlar: list[str]) -> list[list[dict]]:
    """Markdown tablolarını, her satırı {sütun: değer} olacak şekilde döndürür."""
    tablolar, blok = [], []
    for satir in [*satirlar, ""]:
        if satir.strip().startswith("|"):
            blok.append([h.strip() for h in satir.strip().strip("|").split("|")])
            continue
        if len(blok) > 2:
            basliklar = blok[0]
            for hucreler in blok[2:]:
                if len(hucreler) != len(basliklar):
                    raise StandartHatasi(f"Tablo satırında sütun sayısı hatalı: {' | '.join(hucreler)}")
            tablolar.append([dict(zip(basliklar, h)) for h in blok[2:]])
        blok = []
    return tablolar


def _sinirlari_kur(hareket: str, satirlar: list[str]) -> list[Sinir]:
    sinir_tablosu, oneriler = None, {}
    for tablo in _tablolar(satirlar):
        sutunlar = set(tablo[0])
        if sutunlar >= set(SINIR_SUTUNLARI):
            sinir_tablosu = tablo
        elif sutunlar >= set(ONERI_SUTUNLARI):
            oneriler = {s["JSON alanı"].strip("`"): s for s in tablo}
    if sinir_tablosu is None:
        raise StandartHatasi(f"{hareket}: sınır tablosu yok. Beklenen sütunlar: {', '.join(SINIR_SUTUNLARI)}")

    sinirlar = []
    for satir in sinir_tablosu:
        alan = satir["JSON alanı"].strip("`")
        yer = f"{hareket} / {satir['Ölçüm']}"
        alt, ust, yuksek, g_alt, g_ust = (_sayi(satir[s], f"{yer} / {s}") for s in SINIR_SUTUNLARI[2:])

        if not alan or alan in {s.alan for s in sinirlar}:
            raise StandartHatasi(f"{yer}: JSON alanı boş ya da iki kez yazılmış")
        if g_alt is None or g_ust is None:
            raise StandartHatasi(f"{yer}: geçerli alt ve üst değer zorunlu")
        if alt is None and ust is None:
            raise StandartHatasi(f"{yer}: güvenli alt ya da üst sınırdan en az biri gerekli")
        # Değerler küçükten büyüğe gitmeli; yüksek risk eşiği güvenli üst sınırdan büyük olmalı.
        sirali = [d for d in (g_alt, alt, ust, g_ust) if d is not None]
        if sirali != sorted(sirali) or g_alt == g_ust:
            raise StandartHatasi(f"{yer}: sınırlar küçükten büyüğe sıralı değil")
        if yuksek is not None and (ust is None or not ust < yuksek <= g_ust):
            raise StandartHatasi(f"{yer}: yüksek risk eşiği güvenli üst ile geçerli üst arasında olmalı")

        oneri = oneriler.get(alan, {})
        metinler = [oneri.get(s, "") for s in ONERI_SUTUNLARI[1:]]
        oneri_alt, oneri_ust = ("" if m in BOS else m for m in metinler)
        if (alt is not None and not oneri_alt) or (ust is not None and not oneri_ust):
            raise StandartHatasi(f"{yer}: sınırı olan her yön için bir öneri yazılmalı")
        sinirlar.append(Sinir(satir["Ölçüm"], alan, alt, ust, yuksek, g_alt, g_ust, oneri_alt, oneri_ust))
    return sinirlar


def standartlari_oku(yol: Path) -> dict[str, list[Sinir]]:
    """{hareket anahtarı: [Sinir, ...]} döndürür. Sorun varsa StandartHatasi verir."""
    try:
        metin = yol.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as hata:
        raise StandartHatasi(f"{yol.name} okunamadı: {hata}") from hata

    bolumler: dict[str, list[str]] = {}
    adlar: dict[str, str] = {}
    aktif = None
    for satir in metin.splitlines():
        if satir.startswith(("# ", "## ")):
            eslesme = BASLIK.match(satir)
            aktif = hareket_anahtari(eslesme[1]) if eslesme else None
            if aktif in bolumler:
                raise StandartHatasi(f"'{eslesme[1]}' hareketi iki kez tanımlanmış")
            if aktif:
                bolumler[aktif], adlar[aktif] = [], eslesme[1]
        elif aktif:
            bolumler[aktif].append(satir)

    if not bolumler:
        raise StandartHatasi(f"{yol.name} içinde '## Hareket: <ad>' başlığı bulunamadı")
    return {anahtar: _sinirlari_kur(adlar[anahtar], satirlar) for anahtar, satirlar in bolumler.items()}
