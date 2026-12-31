# Örnek videolar

Videodan ölçümü denemek için kısa çekimler. Ana klasörde çalıştırın:

```bash
python video_isle.py --on ornek_videolar/sporcu_A_on.mp4 --yan ornek_videolar/sporcu_A_yan.mp4 --sporcu ORNEK-A
python agent.py
```

| Dosya | Görünüm | Veri setindeki adı | Tekrar |
| :--- | :--- | :--- | :--- |
| `sporcu_A_on.mp4` | Ön | `subject_019_squat_bad_front` | 4 |
| `sporcu_A_yan.mp4` | Yan | `subject_019_squat_good_side` | 4 |
| `sporcu_B_on.mp4` | Ön | `subject_017_squat_bad_front` | 3 |
| `sporcu_B_yan.mp4` | Yan | `subject_017_squat_good_side` | 3 |

Ön ve yan çekimler aynı kişinin ayrı denemeleridir, aynı anda kaydedilmemiştir. Bu yüzden birlikte işlendiğinde çıkan rapor yalnızca akışı gösterir, gerçek bir değerlendirme değildir.

## Kaynak ve lisans

Duddela S.P. ve ark. *A Multi-View Raw Video Dataset of Seven Fitness Exercises with Good/Bad Form Labels*, sürüm 3. Mendeley Data, 2026. [doi:10.17632/kgbb3yn47p.3](https://doi.org/10.17632/kgbb3yn47p.3)

Lisans: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Yapılan değişiklikler: videolar kısaltıldı ve 540×960 boyutuna küçültüldü. Yüzler veri setinde zaten bulanıktır.
