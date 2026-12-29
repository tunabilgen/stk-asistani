# Makale: yöntem sorunları ve düzeltme planı

**Durum:** Öneri, 29 Aralık 2026. Tuna, Ufuk ve hocanın onayı bekleniyor.
**Dayandığı sürüm:** taslak v2 ve `f0977aa` numaralı commit.

Bu belgede ön sonuç (adlandırma oranı) yoktur, etiketlemeye başlamadan önce okunabilir. Sayılar repodaki sonuç dosyalarından sayıldı; ham veriyle yeniden üretilmedi.

## 1. Kısaca

- Sudan–Filistin–Ukrayna karşılaştırması eldeki veriyle ana test olamıyor. Failin kim olduğu bu savaşlarda farklı yollarla belirleniyor.
- Çözüm: üç savaşta da faili aynı yöntemle, haber başlığı dışındaki kaynaklardan kendimiz belirlemek. Önce 30 olayla deneriz.
- Deneme tutmazsa ana test Sudan ile DR Kongo, Nijerya ve Sahel arasında kurulur. Filistin ve Ukrayna ayrı, betimleyici bir bölüm olur.
- Program "fail yazılmış mı" sorusunu her savaşta aynı ölçüyle cevaplamıyor. Bu düzelmeden hiçbir oran kullanılmamalı.
- Ölüm başına başlık sorusu (RQ3) çıkarılmalı.

## 2. Verilecek kararlar

| No | Karar | Öneri |
|---|---|---|
| 1 | Üç savaş için 30 olaylık deneme yapılsın mı? | Evet |
| 2 | Deneme hangi sonuçta başarılı sayılsın? | Üç savaşın her birinde 10 olayın en az 7'sinde fail belirlenirse |
| 3 | RQ3 kalsın mı? | Hayır |
| 4 | Etiketleme kılavuzuna 5. bölümdeki cümle eklensin mi? | Evet, etiketlemeden önce |

2. karar denemeden **önce** sabitlenmeli.

## 3. Asıl sorun: fail nasıl biliniyor?

RQ1, failin bilindiği olaylarda başlığın onu yazıp yazmadığını soruyor. UCDP'nin faili kendisinin yazdığı sivil öldürmeler (tek taraflı şiddet) şöyle:

| Savaş | Başlık | Olay | Set |
|---|---|---|---|
| Sudan | 33 | 26 | A |
| DR Kongo | 157 | 104 | A |
| Sahel | 85 | 67 | A |
| Nijerya | 64 | 44 | A |
| Filistin | 11 | 8 | A |
| Ukrayna | 1 | 1 | B |

- B setinde Filistin başlıklarının 1.002'sinde (toplam 1.057) ve Ukrayna başlıklarının 584'ünde (toplam 585) faili biz coğrafyadan çıkarıyoruz.
- Sudan'da bu yapılamaz, çünkü ordu ve RSF aynı yerde savaşıyor.
- Sudan'da B setindeki 266 başlığın 171'inde fail, UCDP'nin kaynak başlıklarından alınıyor ("reported"). Başlıkların faili yazıp yazmadığını, faili başlıktan öğrenerek ölçmek döngüseldir. Kaynak başlıkları faili yazmayan olaylar baştan eleniyor; bu, Sudan'daki oranı olduğundan yüksek gösterebilir.
- Olaylar da farklı: A setindeki 33 Sudan başlığının 30'u RSF, yani silahlı bir grup hakkında. Filistin ve Ukrayna'da çoğunlukla bir devletin saldırıları var.

## 4. Deneme: 30 olayda faili kendimiz belirleyelim

### Olay seçimi
1. Önce 6. bölümdeki 2. ve 3. düzeltme yapılır, çünkü ikisi de hangi olayın hangi başlıkla eşleştiğini etkiliyor.
2. Havuz: Sudan, Filistin ve Ukrayna'da, sivil veya kimliği belirsiz ölüsü olan ve B setinde ölü sayısı da tutan (`level == "event"`) en az bir başlıkla eşleşen olaylar.
3. **UCDP'nin faili yazıp yazmadığına bakılmaz.** Elenmiş olaylar da havuzdadır.
4. Her savaştan rastgele 10 olay çekilir. Kullanılan rastgelelik sayısı (seed) yazılır, olaylar sonradan değiştirilmez.

### Faili belirleme
1. Karar veren kişi eşleşen başlıkları ve programın cevabını görmez.
2. Haber başlığı kanıt sayılmaz. Bakılacak yerler:
   - Filistin: Airwars, B'Tselem, BM raporları
   - Ukrayna: BM İnsan Hakları İzleme Misyonu
   - Sudan: Sudan Witness, BM raporları, Human Rights Watch
3. Üç savaşta aynı ölçek kullanılır:
   - **Kesin:** Kaynak kendi incelemesiyle tek bir faili yazıyor.
   - **Muhtemel:** Kaynak tek bir faili işaret ediyor ama kesin konuşmuyor.
   - **Belirlenemedi:** Kaynak yok, kaynaklar çelişiyor ya da birden çok fail var.
4. Denemede 30 olayın hepsine iki kişi ayrı ayrı bakar, sonra farkları konuşur. İlk cevaplar değiştirilmez.

### Doldurulacak tablo

| Sütun | Ne yazılacak |
|---|---|
| `olay_id`, `savas`, `tarih`, `yer` | UCDP'den, hazır gelir |
| `kim_bakti` | Tuna / Ufuk |
| `fail` | İsrail, Rusya, Ukrayna, RSF, Sudan ordusu, Filistinli grup, başka, belirlenemedi |
| `kesinlik` | kesin / muhtemel / belirlenemedi |
| `saldiri_turu` | hava, topçu, drone, silah/bıçak, başka, belli değil |
| `kaynak`, `baglanti` | Raporun adı ve adresi |
| `gerekce` | Bir cümle |
| `sure_dk` | Kaç dakika sürdü |

### Karar
- **Tutarsa** (her savaşta en az 7 olay "kesin" veya "muhtemel"): savaş başına 60 olaya çıkılır ve üç savaş ana testte kalır.
  - Sudan ordusunun hava saldırıları İsrail ve Rusya'nınkilerle, RSF ise Afrika'daki silahlı gruplarla karşılaştırılır.
  - Belirlenemeyen olaylar testten çıkar, sayıları makalede verilir. Ayrıca yalnızca "kesin" olaylarla tekrar bakılır.
- **Tutmazsa:** ana test A setinin sivil öldürmeleriyle Sudan ve üç Afrika savaşı arasında yapılır. Filistin ve Ukrayna betimleyici bölümde, Sudan'la fark testi olmadan verilir.

İsrailli–Filistinli kelime karşılaştırması (RQ2) iki durumda da kalır.

### İş yükü ve güç
Olay başına 15 dakika varsayıldı; gerçek süre denemede ölçülecek.

| Aşama | Kişi başı |
|---|---|
| Deneme: 30 olay, hepsine iki kişi | yaklaşık 7,5 saat |
| 180 olaya çıkış: kalan 150 olay, %20'sine iki kişi | yaklaşık 22,5 saat |

Görülebilecek en küçük fark (kaba hesap: %80 güç, %5 anlamlılık, olay başına tek değer, oran %50 civarı):

| Tasarım | Fark |
|---|---|
| Sudan 26 olay ile DR Kongo, Nijerya ve Sahel'in 215 olayı | yaklaşık 29 puan |
| Savaş başına 60 olay | yaklaşık 26 puan |

Yöntem karşılaştırmayı adil yapar, gücü ise az artırır. RSF ve ordu ayrılınca örneklem küçülür. A setine bütün savaşlar için AP gibi başka ajansların eklenmesi yardımcı olabilir; kaç olay kazandıracağı ham veride sayılmalı.

## 5. Etiketleme

- Çekilen 200 başlık değişmez, dosyalar yeniden üretilmez.
- Kılavuzun A bölümüne şu cümle eklenir:
  > Ülke veya taraf adı yalnızca yer, hedef ya da savaş adı olarak geçiyorsa fail sayılmaz: "Hamas attack on Israel", "Israel-Hamas war", "near the Israeli border" İsrail'i fail yapmaz.
- Başlık yanlış olaya bağlı görünüyorsa nota yazılır.
- Program, etiketleme bittikten sonra bu tanıma göre düzeltilir. Düzeltmede kullanılan etiketler doğruluğu ölçmek için yeniden kullanılmaz; bir kısmı baştan ayrılır.
- `evidence/` tablosunda "gunman" için `hayır`, kılavuzda "Yalnızca türü yazıyor" deniyor. İkisi de adlandırma sayılmıyor, ama tabloda da `yalnızca türü` yazmak daha tutarlı olur.

## 6. Kod düzeltmeleri

| No | Sorun | Dosya | Düzeltme |
|---|---|---|---|
| 1 | "Airstrike kills five civilians" Nijerya ve Mali için "yazılmış", Sudan ve İsrail için "yazılmamış" sayılıyor. "Hamas attack on Israel" İsrail'i adlandırmış sayılıyor | `paper_compare.py` `level`, `paper_code.py` `names` | Bütün savaşlarda tek ölçü: açıkça yazılmış / yalnızca türü / yazılmamış. Yalnız silah, yer, hedef ve savaş adı sayılmaz |
| 2 | B setinde faili İsrail sayılan yaklaşık 37 başlık, Hamas'ın öldürdüğü kişileri veya bulunan rehine cenazelerini anlatıyor | `paper_long.py` `israelis_died` | "after Hamas attack", "bodies of hostages", "Israelis killed" gibi kalıplar eklenir, yakalananlar elle onaylanır. Filtre C setine de uygulanır |
| 3 | "Gaza City" yer adı "gaza"ya kısalıyor, "Gaza" geçen her başlık bu olaylara yakın sayılıyor. Bu yere bağlı 302 başlıktan 18'inde "Gaza City" geçiyor; kaçının yanlış olduğu bilinmiyor | `paper_long.py` ve `paper_match.py` `events` | Yalnız "gaza" yer eşleşmesi sayılmaz; "Gaza City" aranır ya da konuma bakılır |
| 4 | C setinde aynı başlığın farklı sitelerdeki kopyaları kalıyor (14 satır) | `paper_analysis.py` `load` | B'deki gibi olay ve başlığa göre tekilleştirilir |
| 5 | Güven aralıkları başlık başına hesaplanıyor, oysa bir olayın başlıkları birbirine bağlı | `paper_compare.py`, `paper_long.py` | Olayları bütün olarak yeniden örnekleyen (bootstrap) aralık |
| 6 | "Paramilitary" iki şekilde yalnızca A setinde raporlanıyor | `paper_long.py`, `paper_analysis.py` | B ve C'ye de eklenir |

Her düzeltmeyle birlikte hatalı örnek koda test olarak yazılır. Sonuçları Tuna yeniden üretir, çünkü ham veri onda.

## 7. RQ3 neden çıkmalı?

- Kodu yok. Filistin ve Ukrayna 6.000 başlıklık örneklemle sınırlı.
- Örneklemi çarpanla düzeltmek yetmez. Eşleşme için başlıkta tutan bir ölü sayısı gerekiyor ve bunun ne kadar başarılı olduğu savaştan savaşa değişebilir.
- UCDP'nin ölü sayıları da kısmen haberlere dayanıyor. Az haber olan savaşta ölüm kaydı da eksik kalabilir.

## 8. Taslakta değişecek yerler

- **Başlık, özet ve RQ1:** deneme sonucuna göre yazılır.
- **RQ3:** soru, 4.4'teki "Coverage" ve 5.5 çıkar.
- **4.1:** "Reported" olaylar ana testten çıkar, ayrı satırda verilir.
- **4.3, sayı koşulu:** "The number must also lie between half and twice UCDP's best estimate."
- **4.3, süre:** "Events lasting more than three days are excluded from Datasets B and C." El Faşir kayıtlarının bu yüzden düşüp düşmediği kontrol edilir.
- **4.3, filtre ve kopyalar:** Metin şu an İsrail filtresinin ve tekilleştirmenin C setinde de çalıştığını söylüyor. 2. ve 4. kod düzeltmesinden sonra doğru olur.
- **Kaynaklar:** DOI'si olan 30 kaynağın 29'unun künyesi Crossref'te bulundu; AlShebli vd. (arXiv) elle kontrol edilmeli. Yalnızca özeti görülen 13 çalışma ve genel bilgiden yazılan 3 çalışma okunmalı.

## 9. Sıra

| Adım | Kim |
|---|---|
| 1. 2. bölümdeki kararlar, hocayla görüşme | Tuna, Ufuk |
| 2. Kılavuza cümlenin eklenmesi | Tuna |
| 3. 200 başlığın etiketlenmesi | Tuna, Ufuk (ayrı ayrı) |
| 4. Kod düzeltmesi 2 ve 3, eşleşmenin yeniden çalıştırılması, 30 olayın çekilmesi | Tuna |
| 5. 30 olayda failin belirlenmesi | Tuna, Ufuk (ayrı ayrı) |
| 6. Denemeye göre karar | Tuna, Ufuk, hoca |
| 7. Kalan kod düzeltmeleri ve sonuçların yeniden üretilmesi | Tuna |
| 8. 60'ar olaya çıkış ya da Afrika karşılaştırması | Tuna, Ufuk |
| 9. Sonuç bölümünün yazılması | Tuna, Ufuk |

## Bu belge nasıl hazırlandı?

Belgeyi Claude yazdı. Yöntem sorunları Gemini ve GPT modelleriyle de iki tur tartışıldı; kod ve sayılarla ilgili iddialar repodaki dosyalarda kontrol edildi. Modellerin anlaşması kanıt sayılmaz. 4. bölümdeki kaynakların olay bazında yeterli bilgi verip vermediği henüz denenmedi; deneme bunun için var.
