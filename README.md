# Biyomekanik Koçluk Sistemi

Egzersiz sırasındaki eklem açısı verilerini (YOLOv8-pose çıktısı JSON formatında) okuyup belirlenen güvenli sınırlarla karşılaştıran ve sapmaları raporlayan bir Python scripti.

İlk aşamada örnek olarak squat hareketi üzerinde test edildi. Sistem tamamen yerelde çalışıyor, dışarıya veri göndermiyor. Çıktılar sadece antrenör veya kullanıcı için öneri niteliğinde, tıbbi teşhis yerine geçmez.

## Dosyalar
- `seanslar/` : Örnek seans verileri (JSON)
- `standartlar.md` : Referans alınan güvenli eklem açısı sınırları
- `agent.py` : Verileri okuyup sınırlarla kıyaslayan ve raporu üreten kod
- `rapor_ciktisi.md` : Script çalıştıktan sonra oluşan sonuç tablosu

## Çalıştırma
```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python agent.py
```