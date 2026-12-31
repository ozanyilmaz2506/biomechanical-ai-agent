# Biyomekanik Koçluk Sistemi

Squat sırasındaki eklem açılarını belirlenen sınırlarla karşılaştırıp antrenöre öneri raporu hazırlayan bir Python projesi. Açılar hazır JSON kayıtlarından ya da doğrudan videodan (YOLOv8-pose) alınabilir.

Sistem tamamen yerelde çalışır, seans verisi ve videolar bilgisayardan dışarı çıkmaz. Çıktılar yalnızca antrenör veya kullanıcı için öneri niteliğindedir, tıbbi teşhis yerine geçmez.

## Hızlı başlangıç

Python 3.11 veya üstü yeterlidir, ek paket gerekmez.

```bash
python agent.py
```

`seanslar/` klasöründeki tüm kayıtlar değerlendirilir ve sonuç `rapor_ciktisi.md` dosyasına yazılır.

## Nasıl çalışır?

1. **Ölçüm (isteğe bağlı):** `video_isle.py`, YOLOv8-pose sinir ağıyla videodaki eklemleri bulur, tekrarları ayırır ve açıları hesaplar.
2. **Karar:** `agent.py` açıları `standartlar.md` ile karşılaştırır. Risk puanını her zaman bu kurallar belirler, yapay zekâ değiştiremez.
3. **Yorum (isteğe bağlı):** Bilgisayardaki bir dil modeli formun setler boyunca nasıl değiştiğini özetler ve hazır öneriler arasından önceliği seçer.

| Risk | Anlamı |
| :--- | :--- |
| Yüksek (1) | Yüksek risk eşiği aşıldı |
| Orta (2) | Güvenli aralığın dışında |
| Uygun (3) | Tüm ölçümler güvenli aralıkta |
| Değerlendirilemedi | Sapma yok ama en az bir ölçüm eksik ya da geçersiz |

## Seans dosyası

```json
{
  "sporcu_kodu": "SPORCU-01",
  "tarih": "2026-12-23",
  "hareket": "Squat",
  "kaynak": "YOLOv8-pose",
  "tekrarlar": [
    { "set": 1, "tekrar": 5, "diz_valgus_aci": 6, "govde_egim_aci": 28, "kalca_derinlik_aci": 94 }
  ]
}
```

- `tekrar`, setteki tekrar sayısı değil, o kaydın **kaçıncı tekrar** olduğudur. Örnekte 1. setin 5. tekrarı ölçülmüş.
- Ölçülmeyen açı `null` yazılabilir.
- Bozuk dosyalar atlanır, nedeni raporun sonunda yazar ve diğer seanslar değerlendirilir.

Açıların tanımı, sınırlar ve kaynakları [standartlar.md](standartlar.md) dosyasındadır. Sınırlar bu dosyadan okunur, değiştirmek için koda dokunmak gerekmez.

## Videodan ölçüm

Paketler yaklaşık 1 GB yer kaplar. İlk çalıştırmada 7 MB'lık model de bir kez indirilir.

```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-video.txt

python video_isle.py --on ornek_videolar/sporcu_A_on.mp4 --yan ornek_videolar/sporcu_A_yan.mp4 --sporcu ORNEK-A
python agent.py
```

Bu komut, klasördeki örnek çekimleri işler. Kendi videonuz için dosya yollarını değiştirin. Aynı seansa ikinci seti eklemek için komutu `--set 2 --ekle` ile yeniden çalıştırın. Tüm seçenekler: `python video_isle.py --help`

Çekim kuralları:

- **Ön video** diz valgusunu, **yan video** gövde eğimini ve kalça derinliğini verir. Tek video verilirse diğer açılar "ölçülmemiş" kalır.
- Kamera sabit, kalça hizasında ve tam önde ya da tam yanda olmalı. Çapraz çekimlerden açı verilmez.
- Ayaklar dahil tüm vücut kadrajda olmalı. Sporcu yerinden oynamamalı, ellerini yere koymamalı.
- Videonun ilk ve son karesinde sporcu ayakta olmalı. Yarım kalan tekrarlar sayılmaz.
- Ağırlığı yerden alma ve bırakma anlarını videodan kırpın.
- Kadrajda birden fazla kişi varsa en büyük görünen kişi sporcu sayılır ve video boyunca o izlenir.

Tek kamerayla ölçüm birkaç dereceden fazla yanılabilir. Sınıra yakın sonuçları gözle doğrulayın.

### Doğrulama

Program, 10 kişinin 16 salon videosunda denendi. Tekrarlar, sonuç görülmeden gözle sayıldı. 98 tekrarın 97'si bulundu, 1 fazla sayım yapıldı. Eklemlerin güvenilir bulunamadığı 9 tekrarda açı verilmedi. Bu deneme yalnızca tekrar sayımını doğrular. Açılar laboratuvar ölçümüyle karşılaştırılmadı. Ayrıntılar [proje raporundadır](belgeler/Proje_Raporu.pdf).

## Yapay zekâ yorumu

[Ollama](https://ollama.com) kurulu olmalıdır.

```bash
ollama pull gemma3:4b
python agent.py --yorum
```

Modele sporcu kodu, tarih ve dosya adı gönderilmez. Yorum şu durumlarda rapora alınmaz:

- Model bir setin riskini yanlış okursa
- `standartlar.md` içinde olmayan bir öneri yazarsa
- Ölçümlerde olmayan bir sayı ya da tıbbi ifade kullanırsa
- Ölçülemeyen bir değerden söz ederse
- Setlerin riskine açıkça ters düşerse (örneğin sınır aşılmışken "sorun yok" derse)

Bu kontroller her hatayı yakalayamaz. Yorum yardımcıdır, esas olan tablodur. Ollama çalışmıyorsa rapor yorumsuz oluşur.

## Testler

```bash
python -m unittest
```

Testler gerçek seanslara ve rapora dokunmaz. Video paketleri kurulu değilse onlara bağlı testler atlanır.

## Dosyalar

| Dosya | Görevi |
| :--- | :--- |
| `agent.py` | Seansları değerlendirir, raporu yazar |
| `video_isle.py` | Videodan seans dosyası üretir |
| `standartlar.md` | Sınırlar, öneriler, açı tanımları ve kaynaklar |
| `seanslar/` | Seans kayıtları (depodakiler simüle örnektir) |
| `ornek_videolar/` | Denemek için kısa ön ve yan çekimler, kaynağı ve lisansı |
| `rapor_ciktisi.md` | Son çalıştırmanın raporu |
| `biyomekanik/` | Standart okuma, seans doğrulama, analiz, rapor, poz, video ve yorum modülleri |
| `tests/` | Otomatik testler |
| `belgeler/` | Proje raporu ve sunum (PDF) |

Video işlemede kullanılan Ultralytics YOLO, AGPL-3.0 lisanslıdır. Projeyi kapalı kaynak dağıtacaksanız lisans koşullarını inceleyin.
