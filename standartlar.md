# Biyomekanik Koçluk Standartları

`agent.py` sınırları ve önerileri doğrudan bu dosyadan okur. Aşağıdaki tablolarda bir değeri değiştirip `python agent.py` komutunu yeniden çalıştırmak yeterlidir, koda dokunmak gerekmez.

> **Onay Sınırı:** Seviye 3 — Yalnızca öneri. Sistem tıbbi teşhis koymaz; nihai karar antrenördedir.

## Hareket: Squat

| Ölçüm | JSON alanı | Güvenli alt | Güvenli üst | Yüksek risk (≥) | Geçerli alt | Geçerli üst |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Diz valgus | `diz_valgus_aci` | -15° | 10° | 15° | -45° | 45° |
| Gövde eğimi | `govde_egim_aci` | — | 35° | 45° | 0° | 90° |
| Kalça derinliği | `kalca_derinlik_aci` | 85° | 105° | — | 30° | 180° |

| JSON alanı | Güvenli altın altında | Güvenli üstün üstünde |
| :--- | :--- | :--- |
| `diz_valgus_aci` | Ayak ucu yönünü ve kamera açısını kontrol et | Dizleri dışa itmeye odaklan |
| `govde_egim_aci` | — | Göğsü dik tut, topuklara eşit bas |
| `kalca_derinlik_aci` | Bel pozisyonu bozuluyorsa derinliği paralelde sınırla | Paralele kadar inmeyi hedefle, gerekirse ağırlığı düşür |

- **Güvenli alt / üst:** Bu aralığın dışı "Orta" risktir. Sınır değerin kendisi güvenlidir.
- **Yüksek risk (≥):** Bu değer ve üstü "Yüksek" risktir.
- **Geçerli alt / üst:** Bu aralığın dışındaki değer ölçüm hatası sayılır ve değerlendirilmez.
- **—:** Sınır yok.

Yeni bir hareket eklemek için aynı iki tabloyu `## Hareket: <ad>` başlığı altında tekrarlayın. Standardı olmayan hareketler değerlendirilmez.

## Açılar nasıl tanımlanıyor?

| Ölçüm | Tanım | Kamera |
| :--- | :--- | :--- |
| Diz valgus | Ayak bileği–diz çizgisinin dikeyden sapması. Artı değer dizin içe, eksi değer dışa kaçtığını gösterir. Her dizin, tekrarın alt yarısındaki en içe konumu ölçülür ve iki dizin ortalaması alınır; aralarındaki fark 15°'yi geçerse değer verilmez. | Ön |
| Gövde eğimi | Kalça–omuz çizgisinin dikeyden sapması. Dik duruş 0°'dir. Tekrar içindeki en büyük değer alınır. En alt bölümde omuz güvenilir görülmüyorsa değer verilmez. | Yan |
| Kalça derinliği | Kalça–diz çizgisinin (uyluk) yukarı yönle açısı. Ayakta 180°, uyluk yere paralelken 90°'dir. Tekrar içindeki en küçük değer alınır. | Yan |

Kalça derinliği, omuz–kalça–diz arasındaki eklem açısı **değildir**. Gövde 35° öne eğikken paralel squatta o eklem açısı yaklaşık 55° olur ve 85°–105° aralığına uymaz. Bu aralık ancak uyluk açısı olarak okunduğunda "paralel derinlik" anlamına gelir.

## Sınırların dayanağı

Aşağıdaki yayınlar ölçümlerin neden izlendiğini destekler. **Hiçbiri tablodaki sayıları doğrudan önermez.** Sayılar projenin seçtiği başlangıç değerleridir ve bir uzman tarafından gözden geçirilmelidir. -15° alt sınırı ile geçerli ölçüm aralıkları da proje varsayımıdır.

| Konu | Yayının söylediği | Bu projedeki anlamı |
| :--- | :--- | :--- |
| Diz valgus | Sıçrama-iniş testinde, sonradan ön çapraz bağı kopan sporcuların diz abdüksiyon açısı kopmayanlardan 8° fazlaydı (Hewett 2005) [1] | Valgusu izlemek anlamlı. Ancak çalışma kadın sporcularda ve inişte yapıldı, squatta değil. |
| 2B valgus ölçümü | 2B ölçümde fark edilebilir en küçük değişim 7,5°–8,9° (Munro 2012) [2]. Tek bacak squatta 2B ve 3B açı arasında ilişki bulunmadı (Lopes 2018) [3] | Videodan gelen valgus kesin değer değil, kaba bir işarettir. Birkaç derecelik fark yorumlanmamalıdır. |
| Gövde eğimi | Dizin öne gitmesi engellendiğinde gövde eğimi arttı ve kalça torku yaklaşık 28'den 303 N·m'ye çıktı (Fry 2003) [4] | Aşırı eğim yükü kalça ve bele kaydırır. |
| Derinlik | Doğru teknikle yapılan derin squatın pasif dokularda sakatlık riskini artırdığı görüşü desteklenmiyor (Hartmann 2013) [5] | 85° altı "tehlikeli" değil, "hedef aralığın dışında" demektir. |
| Genel | Squat kinematiği ve kinetiği derlemesi (Schoenfeld 2010) [6] | Genel başvuru |
| Tek kamerayla ölçüm | Tek kamera kalça ve diz açılarını yaklaşık 11° düşük ölçtü (Iizuka 2026) [7] | Video sonuçları sınıra yakınsa antrenör gözüyle doğrulanmalıdır. |

Kaynaklar (PubMed üzerinden doğrulandı):

1. Hewett TE ve ark. *Am J Sports Med* 2005;33(4):492-501. [doi:10.1177/0363546504269591](https://doi.org/10.1177/0363546504269591)
2. Munro A ve ark. *J Sport Rehabil* 2012;21(1):7-11. [doi:10.1123/jsr.21.1.7](https://doi.org/10.1123/jsr.21.1.7)
3. Lopes TJA ve ark. *J Orthop Sports Phys Ther* 2018;48(10):812-822. [doi:10.2519/jospt.2018.8006](https://doi.org/10.2519/jospt.2018.8006)
4. Fry AC ve ark. *J Strength Cond Res* 2003;17(4):629-633. [doi:10.1519/1533-4287(2003)017<0629:eokpoh>2.0.co;2](https://doi.org/10.1519/1533-4287%282003%29017%3C0629%3Aeokpoh%3E2.0.co%3B2)
5. Hartmann H ve ark. *Sports Med* 2013;43(10):993-1008. [doi:10.1007/s40279-013-0073-6](https://doi.org/10.1007/s40279-013-0073-6)
6. Schoenfeld BJ. *J Strength Cond Res* 2010;24(12):3497-3506. [doi:10.1519/JSC.0b013e3181bac2d7](https://doi.org/10.1519/JSC.0b013e3181bac2d7)
7. Iizuka R ve ark. *Front Sports Act Living* 2026;8:1831625. [doi:10.3389/fspor.2026.1831625](https://doi.org/10.3389/fspor.2026.1831625)
