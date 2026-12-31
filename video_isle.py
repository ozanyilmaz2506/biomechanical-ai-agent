"""Squat videosundan eklem açılarını ölçüp seanslar/ klasörüne JSON kaydeder.

Diz valgus yalnızca önden, gövde eğimi ve kalça derinliği yalnızca yandan ölçülebilir.
Üç açı için aynı setin iki videosu da verilmelidir.
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

from biyomekanik import video
from biyomekanik.poz import PozHatasi, seti_olc
from biyomekanik.seans import SeansHatasi, seans_oku

SEANSLAR_DIR = Path(__file__).parent / "seanslar"
HAREKET = "Squat"  # Tekrar bulma ve açı tanımları squata özeldir


def pozitif(metin: str) -> int:
    if not metin.isascii() or not metin.isdigit() or int(metin) == 0:
        raise argparse.ArgumentTypeError("1 ya da daha büyük bir tam sayı olmalı")
    return int(metin)


def ad(metin: str) -> str:
    """Dosya adı ve sporcu kodu: klasör dışına yazılmasını ve bozuk dosya adlarını önler."""
    if not re.fullmatch(r"[\w-]{1,60}", metin):
        raise argparse.ArgumentTypeError("yalnızca harf, rakam, - ve _ kullanılabilir")
    return metin


def tarih(metin: str) -> str:
    try:
        return date.fromisoformat(metin).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError("YYYY-AA-GG biçiminde olmalı") from None


def hedefi_hazirla(yol: Path, secenek) -> dict:
    """Yeni seans ya da --ekle ile mevcut seans. Uzun video işlemeden önce denetlenir."""
    if not yol.exists():
        return {
            "sporcu_kodu": secenek.sporcu,
            "tarih": secenek.tarih or date.today().isoformat(),
            "hareket": HAREKET,
            "kaynak": f"YOLOv8-pose ({secenek.model})",
            "tekrarlar": [],
        }
    if not secenek.ekle:
        raise PozHatasi(f"{yol.name} zaten var. Aynı seansa set eklemek için --ekle, yeni seans için başka --cikti verin")
    mevcut = seans_oku(yol)
    if mevcut.sporcu_kodu != secenek.sporcu or mevcut.hareket != HAREKET:
        raise PozHatasi(f"{yol.name} başka bir seansa ait ({mevcut.sporcu_kodu} — {mevcut.hareket})")
    if secenek.tarih and mevcut.tarih != secenek.tarih:
        raise PozHatasi(f"{yol.name} başka bir güne ait ({mevcut.tarih})")
    if any(t.get("set") == secenek.set for t in mevcut.tekrarlar):
        raise PozHatasi(f"{yol.name} içinde set {secenek.set} zaten var")
    return json.loads(yol.read_text(encoding="utf-8-sig"))


def calistir(secenek) -> int:
    cikti = SEANSLAR_DIR / f"{secenek.cikti or f'squat_{secenek.sporcu}'}.json"
    try:
        veri = hedefi_hazirla(cikti, secenek)
        for yol in (secenek.on, secenek.yan):
            if yol and not yol.is_file():
                raise PozHatasi(f"video bulunamadı: {yol}")
        model = video.model_yukle(secenek.model)
        kareler = {}
        for gorunum, yol in (("ön", secenek.on), ("yan", secenek.yan)):
            if yol:
                print(f"{gorunum} video işleniyor (işlemciyle birkaç dakika sürebilir)...", flush=True)
                kareler[gorunum] = video.kareleri_oku(yol, model)
        tekrarlar, uyarilar = seti_olc(kareler.get("ön"), kareler.get("yan"), secenek.set)
    except (PozHatasi, SeansHatasi) as hata:
        print(f"Hata: {hata}. Seans kaydedilmedi.", file=sys.stderr)
        return 1

    for uyari in uyarilar:
        print(f"Uyarı: {uyari}", file=sys.stderr)
    veri["tekrarlar"] += tekrarlar
    SEANSLAR_DIR.mkdir(exist_ok=True)
    cikti.write_text(json.dumps(veri, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Başarılı! {len(tekrarlar)} tekrar kaydedildi: seanslar/{cikti.name}")
    print("Rapor için: python agent.py")
    return 0


def main(argumanlar: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(errors="replace")
    ayrac = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ayrac.add_argument("--on", type=Path, help="önden çekilmiş video (diz valgus)")
    ayrac.add_argument("--yan", type=Path, help="yandan çekilmiş video (gövde eğimi, kalça derinliği)")
    ayrac.add_argument("--sporcu", type=ad, required=True, help="anonim sporcu kodu, örn. SPORCU-03")
    ayrac.add_argument("--set", type=pozitif, default=1, help="set numarası (varsayılan: 1)")
    ayrac.add_argument("--tarih", type=tarih, help="YYYY-AA-GG (varsayılan: bugün)")
    ayrac.add_argument("--cikti", type=ad, help="seans dosyasının adı, uzantısız (varsayılan: squat_<sporcu>)")
    ayrac.add_argument("--ekle", action="store_true", help="mevcut seansa yeni set ekle")
    ayrac.add_argument("--model", choices=video.MODELLER, default=video.MODELLER[0],
                       help="n hızlı, m daha isabetli ama yavaş (varsayılan: %(default)s)")
    secenek = ayrac.parse_args(argumanlar)
    if not secenek.on and not secenek.yan:
        ayrac.error("--on ve --yan seçeneklerinden en az biri gerekli")
    return calistir(secenek)


if __name__ == "__main__":
    sys.exit(main())
