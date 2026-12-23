import json
from pathlib import Path
from datetime import datetime

# Klasör ve dosya yolları
BASE_DIR = Path(__file__).parent
SEANSLAR_DIR = BASE_DIR / "seanslar"
CIKTI_DOSYASI = BASE_DIR / "rapor_ciktisi.md"

# standartlar.md ile uyumlu güvenli açı sınırları
STANDARTLAR = {
    "diz_valgus_max": 10,
    "govde_egim_max": 35,
    "kalca_derinlik_min": 85,
    "kalca_derinlik_max": 105,
}


def tekrar_analiz_et(tekrar: dict) -> tuple[str, int, str]:
    """Tek bir tekrarı biyomekanik standartlarla karşılaştırır."""
    sapmalar = []
    oneriler = []
    risk = 3  # 3 = Uygun / Düşük, 2 = Orta, 1 = Yüksek öncelikli

    valgus = tekrar["diz_valgus_aci"]
    egim = tekrar["govde_egim_aci"]
    derinlik = tekrar["kalca_derinlik_aci"]

    if valgus > STANDARTLAR["diz_valgus_max"]:
        sapmalar.append(f"(!) Diz valgus: {valgus}° (Std: ≤{STANDARTLAR['diz_valgus_max']}°)")
        oneriler.append("Dizleri dışa itmeye odaklan")
        risk = min(risk, 1 if valgus >= 15 else 2)

    if egim > STANDARTLAR["govde_egim_max"]:
        sapmalar.append(f"(!) Gövde eğimi: {egim}° (Std: ≤{STANDARTLAR['govde_egim_max']}°)")
        oneriler.append("Göğsü dik tut, topuklara eşit bas")
        risk = min(risk, 1 if egim >= 45 else 2)

    if derinlik < STANDARTLAR["kalca_derinlik_min"] or derinlik > STANDARTLAR["kalca_derinlik_max"]:
        sapmalar.append(
            f"(!) Kalça derinliği: {derinlik}° "
            f"(Std: {STANDARTLAR['kalca_derinlik_min']}°–{STANDARTLAR['kalca_derinlik_max']}°)"
        )
        oneriler.append("Ağırlığı düşürüp kontrollü derinlik çalış")
        risk = min(risk, 2)

    if not sapmalar:
        return "Uygun", 3, "Form stabil, devam edilebilir"

    return "<br>".join(sapmalar), risk, "; ".join(oneriler)


def agent_calistir():
    dosyalar = sorted(SEANSLAR_DIR.glob("*.json"))
    if not dosyalar:
        print("Uyarı: seanslar/ klasöründe JSON dosyası bulunamadı.")
        return

    satirlar = [
        "# Biyomekanik Koçluk — Agent Ön İnceleme Raporu",
        "",
        f"- **Oluşturulma Tarihi:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "- **Onay Seviyesi:** Seviye 3 — Yalnızca öneri (nihai karar antrenörde)",
        "- **Uyarı:** Bu rapor tıbbi teşhis yerine geçmez.",
        "",
    ]

    for dosya in dosyalar:
        veri = json.loads(dosya.read_text(encoding="utf-8"))
        satirlar.extend([
            f"## Seans: {dosya.name} ({veri['sporcu_kodu']} — {veri['hareket']})",
            f"*Kaynak:* {veri['kaynak']} | *Tarih:* {veri['tarih']}",
            "",
            "| Set / Tekrar | Ölçümler | Durum & Risk | Koçluk Önerisi |",
            "| :--- | :--- | :--- | :--- |",
        ])

        yuksek_risk = 0
        for t in veri["tekrarlar"]:
            durum, risk, oneri = tekrar_analiz_et(t)
            if risk == 1:
                yuksek_risk += 1
            olcum = (
                f"Valgus: {t['diz_valgus_aci']}° · "
                f"Eğim: {t['govde_egim_aci']}° · "
                f"Kalça: {t['kalca_derinlik_aci']}°"
            )
            satirlar.append(
                f"| Set {t['set']}, Tkr {t['tekrar']} | {olcum} | {durum} (Risk: {risk}) | {oneri} |"
            )

        satirlar.extend([
            "",
            f"**Özet:** Toplam {len(veri['tekrarlar'])} tekrar incelendi, **{yuksek_risk}** adet yüksek öncelikli (Risk: 1) sapma tespit edildi.",
            "",
        ])

    CIKTI_DOSYASI.write_text("\n".join(satirlar), encoding="utf-8")
    print(f"Başarılı! Rapor oluşturuldu: {CIKTI_DOSYASI.name}")


if __name__ == "__main__":
    agent_calistir()