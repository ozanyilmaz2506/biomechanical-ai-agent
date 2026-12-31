"""Analiz sonuçlarını Markdown rapora dönüştürür."""
from datetime import datetime

from .analiz import ORTA, RISK_ADI, UYGUN, YUKSEK, TekrarSonucu
from .seans import Seans


def md(deger) -> str:
    """Dosyadan gelen metnin tabloyu ya da sayfayı bozmasını önler."""
    metin = " ".join(str(deger).split())
    return metin.replace("&", "&amp;").replace("<", "&lt;").replace("|", "\\|")


def baslik(simdi: datetime) -> list[str]:
    return [
        "# Biyomekanik Koçluk — Agent Ön İnceleme Raporu",
        "",
        f"- **Oluşturulma Tarihi:** {simdi:%Y-%m-%d %H:%M}",
        "- **Onay Seviyesi:** Seviye 3 — Yalnızca öneri (nihai karar antrenörde). Risk puanından bağımsızdır.",
        "- **Risk puanı:** 1 = Yüksek öncelikli, 2 = Orta, 3 = Uygun. "
        "Ölçüm eksik ya da geçersizse \"Değerlendirilemedi\" yazılır.",
        "- **Uyarı:** Bu rapor tıbbi teşhis yerine geçmez.",
        "",
    ]


def _satir(sonuc: TekrarSonucu) -> str:
    set_no = "?" if sonuc.set_no is None else md(sonuc.set_no)
    tekrar_no = "?" if sonuc.tekrar_no is None else md(sonuc.tekrar_no)
    olcumler = " · ".join(f"{md(o.ad)}: {o.deger}" for o in sonuc.olcumler)
    aciklama = "<br>".join(md(o.aciklama) for o in sonuc.olcumler if o.aciklama) or "Sapma yok"
    # Aynı öneri iki ölçümden gelirse bir kez yazılır.
    oneri = "; ".join(dict.fromkeys(md(o.oneri) for o in sonuc.olcumler if o.oneri))
    oneri = oneri or "Form stabil, devam edilebilir"
    return f"| Set {set_no}, {tekrar_no}. tekrar | {olcumler} | {RISK_ADI[sonuc.risk]} | {aciklama} | {oneri} |"


def ozet(sonuclar: list[TekrarSonucu]) -> str:
    riskler = [s.risk for s in sonuclar]
    metin = (
        f"{len(riskler)} tekrar kaydı incelendi: {riskler.count(YUKSEK)} yüksek, "
        f"{riskler.count(ORTA)} orta, {riskler.count(UYGUN)} uygun"
    )
    if None in riskler:
        metin += f", {riskler.count(None)} değerlendirilemedi"
    return metin + "."


def seans_bolumu(seans: Seans, sonuclar: list[TekrarSonucu] | None, yorum: str | None = None) -> list[str]:
    """sonuclar None ise hareket için standart tanımlı değildir."""
    satirlar = [
        f"## Seans: {md(seans.dosya)} ({md(seans.sporcu_kodu)} — {md(seans.hareket)})",
        f"*Kaynak:* {md(seans.kaynak)} | *Tarih:* {md(seans.tarih)}",
        "",
    ]
    if seans.uyarilar:
        satirlar += [f"- **Veri uyarısı:** {md(u)}" for u in seans.uyarilar] + [""]
    if sonuclar is None:
        return satirlar + [
            f"**Değerlendirilmedi:** `standartlar.md` içinde \"{md(seans.hareket)}\" için standart tanımlı değil.",
            "",
        ]
    if sonuclar:
        satirlar += [
            "| Set / Tekrar | Ölçümler | Risk | Sapmalar | Koçluk Önerisi |",
            "| :--- | :--- | :--- | :--- | :--- |",
            *(_satir(s) for s in sonuclar),
            "",
        ]
    satirlar += [f"**Özet:** {ozet(sonuclar)}", ""]
    if yorum:
        satirlar += [f"**Yerel yapay zekâ yorumu** (hata içerebilir, tablo esastır): {md(yorum)}", ""]
    return satirlar


def atlanan_bolumu(atlananlar: list[tuple[str, str]]) -> list[str]:
    if not atlananlar:
        return []
    return [
        "## Okunamayan dosyalar",
        "",
        *(f"- **{md(dosya)}:** {md(neden)}" for dosya, neden in atlananlar),
        "",
    ]
