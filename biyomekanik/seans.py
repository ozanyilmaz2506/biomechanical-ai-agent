"""Seans JSON dosyalarını okur ve yapısını doğrular."""
import json
from dataclasses import dataclass, field
from pathlib import Path

BILINMIYOR = "belirtilmemiş"


class SeansHatasi(Exception):
    """Seans dosyası değerlendirilemeyecek kadar bozuk."""


@dataclass
class Seans:
    dosya: str
    sporcu_kodu: str
    tarih: str
    hareket: str
    kaynak: str
    tekrarlar: list[dict]
    uyarilar: list[str] = field(default_factory=list)


def _metin(veri: dict, alan: str) -> str | None:
    deger = veri.get(alan)
    return deger.strip() if isinstance(deger, str) and deger.strip() else None


def seans_oku(yol: Path) -> Seans:
    try:
        # utf-8-sig, BOM'lu ve BOM'suz UTF-8 dosyaların ikisini de okur.
        veri = json.loads(yol.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as hata:
        raise SeansHatasi(f"JSON bozuk (satır {hata.lineno}, sütun {hata.colno})") from hata
    except UnicodeDecodeError as hata:
        raise SeansHatasi("dosya UTF-8 değil, UTF-8 olarak kaydedin") from hata
    except (OSError, RecursionError, ValueError) as hata:
        raise SeansHatasi(f"dosya okunamadı: {hata}") from hata

    if not isinstance(veri, dict):
        raise SeansHatasi("dosyanın en üstünde bir JSON nesnesi ({...}) olmalı")
    hareket = _metin(veri, "hareket")
    if hareket is None:
        raise SeansHatasi("'hareket' alanı eksik, hangi standardın uygulanacağı bilinmiyor")
    tekrarlar = veri.get("tekrarlar")
    if not isinstance(tekrarlar, list) or not all(isinstance(t, dict) for t in tekrarlar):
        raise SeansHatasi("'tekrarlar' alanı eksik ya da nesne listesi değil")

    uyarilar = []
    bilgi = {}
    for alan in ("sporcu_kodu", "tarih", "kaynak"):
        bilgi[alan] = _metin(veri, alan)
        if bilgi[alan] is None:
            bilgi[alan] = BILINMIYOR
            uyarilar.append(f"'{alan}' alanı eksik")

    if not tekrarlar:
        uyarilar.append("seansta hiç tekrar kaydı yok")
    gorulen = set()
    for sira, tekrar in enumerate(tekrarlar, 1):
        kimlik = (tekrar.get("set"), tekrar.get("tekrar"))
        if not all(isinstance(k, int) and not isinstance(k, bool) and k > 0 for k in kimlik):
            uyarilar.append(f"{sira}. kayıtta set ya da tekrar numarası eksik veya hatalı")
        elif kimlik in gorulen:
            uyarilar.append(f"set {kimlik[0]}, {kimlik[1]}. tekrar birden fazla kez kaydedilmiş")
        else:
            gorulen.add(kimlik)

    return Seans(dosya=yol.name, hareket=hareket, tekrarlar=tekrarlar, uyarilar=uyarilar, **bilgi)
