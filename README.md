# Biyomekanik Koçluk Sistemi — Agent Ön İnceleme Modülü

**Ders:** Yenilikçi Yapay Zeka Uygulamaları (Final Projesi)

## Proje Amacı
OpenCV, YOLOv8-pose ve NumPy tabanlı biyomekanik açı analizi çıktılarının yerel bir **Agent** katmanı tarafından incelenerek form bozukluklarının ve olası sakatlık risklerinin erken tespit edilmesini sağlamak.

## Agent Tasarım Şablonu
- **Kim:** Antrenör / Fizyoterapist / Sporcu
- **Tetik:** `seanslar/` klasörüne yeni seans kaydı (JSON) eklendiğinde
- **Veri:** Kişisel (tüm analiz yerelde çalışır, dışarıya veri gönderilmez)
- **Onay Sınırı:** **Seviye 3 — Yalnızca öneri** (Sistem tıbbi teşhis koymaz; nihai karar antrenörde/uzmandadır.)

## Klasör Yapısı
- `seanslar/` : YOLOv8-pose + NumPy kaynaklı örnek eklem açısı verileri (`squat_seans_01.json`)
- `standartlar.md` : Referans alınan güvenli eklem açısı sınırları
- `agent.py` : Verileri okuyup standartlarla karşılaştıran ve sapmaları `(!)` ile işaretleyen Python agent kodu
- `rapor_ciktisi.md` : Agent tarafından otomatik üretilen risk ve koçluk önerisi raporu

## Nasıl Çalıştırılır?
```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python agent.py
```