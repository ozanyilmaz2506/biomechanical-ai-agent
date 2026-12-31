"""Testlerin ortak malzemesi: sabit standartlar, örnek seans ve yapay vücut modeli."""
import io
import json
import math
import os
import shutil
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import agent
from biyomekanik.poz import Kare

PROJE = Path(__file__).parent.parent

# Testler projedeki standartlar.md'ye bağlı değildir; antrenör sınırları değiştirince bozulmazlar.
STANDART = """# Test standartları

## Hareket: Squat

| Ölçüm | JSON alanı | Güvenli alt | Güvenli üst | Yüksek risk (≥) | Geçerli alt | Geçerli üst |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Diz valgus | `diz_valgus_aci` | -15° | 10° | 15° | -45° | 45° |
| Gövde eğimi | `govde_egim_aci` | — | 35° | 45° | 0° | 90° |
| Kalça derinliği | `kalca_derinlik_aci` | 85° | 105° | — | 30° | 180° |

| JSON alanı | Güvenli altın altında | Güvenli üstün üstünde |
| :--- | :--- | :--- |
| `diz_valgus_aci` | dizler dışa | dizler içe |
| `govde_egim_aci` | — | göğsü dik tut |
| `kalca_derinlik_aci` | çok derin | yeterince inilmiyor |

## Başka bölüm

| JSON alanı | ilgisiz |
| :--- | :--- |
| `x` | y |
"""


def tekrar(valgus=5, egim=30, kalca=95, set_no=1, no=1) -> dict:
    return {"set": set_no, "tekrar": no, "diz_valgus_aci": valgus, "govde_egim_aci": egim, "kalca_derinlik_aci": kalca}


def seans(**degisen) -> dict:
    return {"sporcu_kodu": "SPORCU-T", "tarih": "2026-01-01", "hareket": "Squat", "kaynak": "test",
            "tekrarlar": [tekrar()], **degisen}


def proje_kur(hedef: Path, seanslar: dict, standart: str | None = STANDART) -> Path:
    """Gerçek dosyalara dokunmamak için geçici bir veri klasörü kurar."""
    (hedef / "seanslar").mkdir(parents=True)
    for ad, icerik in seanslar.items():
        if isinstance(icerik, dict):
            icerik = json.dumps(icerik, ensure_ascii=False)
        if isinstance(icerik, str):
            icerik = icerik.encode("utf-8")
        (hedef / "seanslar" / ad).write_bytes(icerik)
    if standart is not None:
        (hedef / "standartlar.md").write_text(standart, encoding="utf-8")
    return hedef


class Akis(io.StringIO):
    """Konsol yerine geçer; gerçek konsol gibi reconfigure kabul eder."""
    def reconfigure(self, **_):
        pass


def calistir(proje: Path, *arguman) -> subprocess.CompletedProcess:
    """agent.py'yi geçici klasör üzerinde, bu sürecin içinde çalıştırır (hızlı)."""
    cikis, hata = Akis(), Akis()
    with mock.patch.multiple(agent, SEANSLAR_DIR=proje / "seanslar", STANDART_DOSYASI=proje / "standartlar.md",
                             CIKTI_DOSYASI=proje / "rapor_ciktisi.md"), \
         mock.patch.object(sys, "argv", ["agent.py", *arguman]), redirect_stdout(cikis), redirect_stderr(hata):
        kod = agent.main()
    return subprocess.CompletedProcess(arguman, kod, cikis.getvalue(), hata.getvalue())


def komutla_calistir(proje: Path, kodlama="utf-8") -> subprocess.CompletedProcess:
    """Projenin kopyasını kullanıcının yaptığı gibi `python agent.py` ile çalıştırır."""
    shutil.copytree(PROJE / "biyomekanik", proje / "biyomekanik", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(PROJE / "agent.py", proje)
    ortam = {**os.environ, "PYTHONIOENCODING": kodlama, "PYTHONUTF8": "0"}
    return subprocess.run([sys.executable, str(proje / "agent.py")], capture_output=True, text=True,
                          encoding=kodlama, env=ortam, timeout=60)


# --- Yapay vücut: açıları bilinen üç boyutlu iskelet, istenen kamera açısından izdüşürülür ---
FPS, PIKSEL = 15, 400
GOVDE, UYLUK, BALDIR, OMUZ_YARI, KALCA_YARI = 0.50, 0.42, 0.42, 0.18, 0.12


def vucut(zaman, inis, *, uyluk=90.0, egim=30.0, valgus=(0.0, 0.0), kamera=0.0, ayak_yari=0.15) -> Kare:
    """inis: 0 ayakta, 1 en alt nokta. kamera: 0 tam ön, 90 tam yan. valgus: (sol, sağ)."""
    def yon(derece):
        return math.sin(math.radians(derece)), math.cos(math.radians(derece))

    noktalar = [(0.0, 0.0, 0.0)] * 17
    donus = math.radians(kamera)

    def koy(eklem, yana, one, yukari):
        x = yana * math.cos(donus) + one * math.sin(donus)
        noktalar[eklem] = (1000 + x * PIKSEL, 1000 - yukari * PIKSEL, 0.95)

    bald_one, bald_yuk = yon(25 * inis)
    uyl_one, uyl_yuk = yon(180 - (180 - uyluk) * inis)
    gov_one, gov_yuk = yon(egim * inis)
    diz = (BALDIR * bald_one, BALDIR * bald_yuk)
    kalca = (diz[0] - UYLUK * uyl_one, diz[1] - UYLUK * uyl_yuk)
    omuz = (kalca[0] + GOVDE * gov_one, kalca[1] + GOVDE * gov_yuk)
    # Kişinin solu, önden bakan kamerada sağda kalır.
    for taraf, isaret in ((0, 1), (1, -1)):
        ice = diz[1] * math.tan(math.radians(valgus[taraf])) * inis
        koy(5 + taraf, isaret * OMUZ_YARI, *omuz)
        koy(11 + taraf, isaret * KALCA_YARI, *kalca)
        koy(13 + taraf, isaret * (ayak_yari - ice), *diz)
        koy(15 + taraf, isaret * ayak_yari, 0, 0)
    return Kare(zaman, tuple(noktalar))


def cekim(*hareketler, bas_ayakta=True, son_ayakta=True, **ortak) -> list[Kare]:
    """Her hareket için ayakta 1 sn, iniş 1 sn, altta 0,5 sn, kalkış 1 sn."""
    kareler, zaman = [], 0.0

    def ekle(sure, egri, **secenek):
        nonlocal zaman
        for i in range(int(sure * FPS)):
            kareler.append(vucut(zaman, egri(i / (sure * FPS)), **{**ortak, **secenek}))
            zaman += 1 / FPS

    for sira, hareket in enumerate(hareketler):
        if sira or bas_ayakta:
            ekle(1, lambda p: 0, **hareket)
            ekle(1, lambda p: p, **hareket)
        ekle(0.5, lambda p: 1, **hareket)
        if sira < len(hareketler) - 1 or son_ayakta:
            ekle(1, lambda p: 1 - p, **hareket)
    if son_ayakta:
        ekle(1, lambda p: 0, **hareketler[-1])
    return kareler
