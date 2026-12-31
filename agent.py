"""seanslar/ klasöründeki kayıtları standartlar.md ile karşılaştırıp rapor üretir."""
import argparse
import sys
from datetime import datetime
from pathlib import Path

from biyomekanik import rapor, yorum
from biyomekanik.analiz import tekrar_analiz_et
from biyomekanik.seans import SeansHatasi, seans_oku
from biyomekanik.standartlar import StandartHatasi, hareket_anahtari, standartlari_oku

# Klasör ve dosya yolları
BASE_DIR = Path(__file__).parent
SEANSLAR_DIR = BASE_DIR / "seanslar"
STANDART_DOSYASI = BASE_DIR / "standartlar.md"
CIKTI_DOSYASI = BASE_DIR / "rapor_ciktisi.md"


def agent_calistir(yorum_modeli: str | None = None) -> int:
    """Raporu üretir. 0: sorunsuz, 1: okunamayan seans var, 2: standartlar hatalı."""
    try:
        standartlar = standartlari_oku(STANDART_DOSYASI)
    except StandartHatasi as hata:
        print(f"Hata: {hata}. Rapor oluşturulmadı.", file=sys.stderr)
        return 2

    dosyalar = sorted(SEANSLAR_DIR.glob("*.json"))
    if not dosyalar:
        print("Uyarı: seanslar/ klasöründe JSON dosyası bulunamadı.")
        return 0

    satirlar = rapor.baslik(datetime.now())
    atlananlar = []
    for dosya in dosyalar:
        try:
            seans = seans_oku(dosya)
        except SeansHatasi as hata:
            print(f"Uyarı: {dosya.name} atlandı: {hata}", file=sys.stderr)
            atlananlar.append((dosya.name, str(hata)))
            continue
        for uyari in seans.uyarilar:
            print(f"Uyarı: {dosya.name}: {uyari}", file=sys.stderr)

        sinirlar = standartlar.get(hareket_anahtari(seans.hareket))
        if sinirlar is None:
            print(f"Uyarı: {dosya.name}: '{seans.hareket}' için standart yok, değerlendirilmedi", file=sys.stderr)
            satirlar += rapor.seans_bolumu(seans, None)
            continue

        sonuclar = [tekrar_analiz_et(t, sinirlar) for t in seans.tekrarlar]
        metin = None
        if yorum_modeli and sonuclar:
            try:
                metin = yorum.yorum_uret(seans.hareket, sonuclar, yorum_modeli)
            except yorum.YorumHatasi as hata:
                print(f"Uyarı: {dosya.name}: yapay zekâ yorumu eklenmedi: {hata}", file=sys.stderr)
        satirlar += rapor.seans_bolumu(seans, sonuclar, metin)

    satirlar += rapor.atlanan_bolumu(atlananlar)
    CIKTI_DOSYASI.write_text("\n".join(satirlar), encoding="utf-8")
    print(f"Başarılı! Rapor oluşturuldu: {CIKTI_DOSYASI.name}")
    return 1 if atlananlar else 0


def main() -> int:
    # Türkçe karakter desteklemeyen konsollarda çökmek yerine '?' yazılır.
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(errors="replace")

    ayrac = argparse.ArgumentParser(description=__doc__)
    ayrac.add_argument("--yorum", action="store_true", help="yerel Ollama modeliyle sözel yorum ekle")
    ayrac.add_argument("--model", default=yorum.VARSAYILAN_MODEL, help="Ollama model adı (varsayılan: %(default)s)")
    secenek = ayrac.parse_args()
    return agent_calistir(secenek.model if secenek.yorum else None)


if __name__ == "__main__":
    sys.exit(main())
