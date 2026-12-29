# Kanıt toplama

**Soru:** Kimin ölümü nasıl anlatılıyor? Aynı ağırlıktaki olaylarda büyük yayınlar başlıkta hangi kelimeyi kullanıyor, faili yazıyor mu?

Herkes yalnızca kendi dosyasını doldurur: `tuna.csv`, `ufuk.csv`. Böylece GitHub'da çakışma olmaz.

## Nasıl çalışıyoruz

1. Önce **olayı** seç, sonra o olayı veren yayınlara bak. İşimize yarayan başlığı arayıp olayı ona göre seçme.
2. Her olay için aynı yayınlara bak: CNN, New York Times, Washington Post, Guardian, Reuters, AP, Sky News, Fox News, Daily Mail, BBC.
3. Bulduğun **her** başlığı yaz, tezimize uymayanları da. Haber bulamadıysan `baslik` sütununa `haber bulunamadı` yaz.
4. Başlığı aynen kopyala, çevirme ve kısaltma.
5. Başlıklar sonradan değişebiliyor. Sayfanın web.archive.org kaydı varsa bağlantısını `arsiv` sütununa ekle.
6. BBC sayfalarına yalnızca kendin girip oku. Sitenin kuralları otomatik toplamayı yasaklıyor, program kullanma.

## Başlangıç olayları

| Olay | Tarih | Kim bakıyor |
|---|---|---|
| Nova festivali ve kibbutz saldırıları | 7 Ekim 2023 | Tuna |
| El Ehli Hastanesi patlaması (sorumlusu tartışmalı, notlara yaz) | 17 Ekim 2023 | Ufuk |
| Gazze'de un kuyruğunda ölenler | 29 Şubat 2024 | Ufuk |
| Refah'ta çadır kampı | 26 Mayıs 2024 | Tuna |
| Vad en-Nura köyü (Sudan, RSF) | 5 Haziran 2024 | Tuna |
| Ürdün sınır kapısında vurulan İsrailliler | 8 Eylül 2024 | Ufuk |
| Tel Aviv (Yafa) saldırısı | 1 Ekim 2024 | Tuna |
| Refah'ta öldürülen sağlıkçılar | 23 Mart 2025 | Ufuk |
| Gazze'de yardım noktalarında vurulanlar | Haziran – Temmuz 2025 | Tuna |
| El Faşir'in düşüşü ve Suudi Doğum Hastanesi (Sudan, RSF) | Ekim 2025 | Ufuk |

İkinizde de Gazze, İsrail ve Sudan'dan olay var; böylece aradaki fark kimin baktığından kaynaklanmaz. Eski dağılıma göre yazılmış satırlar geçerli, silmeyin.

Tarihleri ve ölü sayılarını kaynağından kontrol edin. Yeni olay eklemek serbest, ama her iki taraftan da ekleyin.

## Sütunlar

| Sütun | Ne yazılacak |
|---|---|
| `olay`, `olay_tarihi` | Olayın adı ve günü (2025-03-23 biçiminde) |
| `yayin`, `haber_tarihi` | Yayının adı ve haberin günü |
| `baslik`, `baglanti`, `arsiv` | Başlığın aynısı, haberin adresi, arşiv adresi |
| `oldurulenler`, `olduren` | Örnek: Filistinliler, İsrail |
| `oldurme_bicimi` | silah / bombardıman / diğer |
| `fail_yazilmis` | evet / hayır / yalnızca türü (“paramilitary”, “gunman”, “militants” buraya) |
| `guclu_kelime` | massacre, murder, slaughter, execute, atrocity gibi; yoksa `yok` |
| `kimin_sozu` | yayının kendisi / alıntı / iddia; kelime yoksa boş |
| `not` | Eklemek istediğin |

## Hazır başlık listesi

- [`reports/paper_word_headlines.csv`](../reports/paper_word_headlines.csv): büyük Batı yayınlarının ölüm başlıkları (7 Ekim 2023 sonrası). `site` = hastane, okul, kamp, yardım kuyruğu; `aid_fire` = yardım beklerken vurulanlar.
- [`reports/paper_evidence.json`](../reports/paper_evidence.json): bu listeden çıkan oranlar.

Bu liste kodla sınıflandı ve **hatalar içeriyor**. Başlıklar bağlantı adresinden alındı, haberin gerçek başlığı farklı olabilir. Buradan bir şey kullanırken haberi açıp başlığı kontrol edin.

Buradaki örnekler makaleyi anlatmaya yarar. Oranları ise bütün başlıkların elle etiketlenmesinden çıkaracağız. Etiketleme listesi (`etiketleme_*.xlsx`) ayrı gönderiliyor; onu yaparken `reports/` altındaki kod cevaplarına bakmayın.
