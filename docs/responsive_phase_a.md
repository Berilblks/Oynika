# Oynika — Faz A: Ölçüm ve regresyon test altyapısı

Tarih: 7 Aralık 2026. Kaynak başlangıcı: `0c18a90`.
Bu fazda üretim UI, yön politikası, controller, kart havuzları, reklamlar,
kimlikler, sürüm veya signing değiştirilmedi. Commit/push/yayın yapılmadı.

## Başlangıç

- `fvm flutter analyze`: temiz, No issues found (53.7 saniye).
- `fvm flutter test --concurrency=1`: **465 başarılı test**, 1:50.
- Ham kayıtlar: `build/phase_a_baseline_analyze.log`, `build/phase_a_baseline_test.log`.
- Önceden mevcut `android/app/build.gradle.kts`, `.vs/`,
  `android/key.properties.example`, `store_assets/` korundu.

## Yeni dosyalar ve tekrar çalıştırma

- `test/support/responsive_harness.dart`: logical viewport, SafeArea/çentik,
  klavye, metin ölçeği, Nunito + MaterialIcons yükleme ve geometri ölçümleri.
- `test/support/responsive_fixtures.dart`: gerçek JSON havuzları, en uzun hedef/
  yasaklı kelime/yapım/kişi adı, uzun Türkçe isimler ve 20 oyunculu durumlar.
- `test/responsive_harness_test.dart`: ölçüm altyapısının sentetik hata ve
  hatasız örneklerle doğrulanması.
- `test/responsive_matrix_test.dart`: 40 ekran/aşama için parametrik ölçümler.
- `test/responsive_state_test.dart`: dört oyunun gerçek controller'larıyla
  skor/kart/sıra/süre korunması, Ben Kimim? portrait güvenli duraklatma/devam.
- `test/responsive_evidence_test.dart`: güncel kaynaktan Flutter test-renderer PNG'leri.
- `tool/summarize_responsive_phase_a.py`: JSON sonuçlarını CSV ve özet tabloya çevirir.

```powershell
fvm flutter analyze
fvm flutter test --concurrency=4 --reporter expanded
python tool/summarize_responsive_phase_a.py
git diff --check
```

Yalnızca bir ekran için:

```powershell
fvm flutter test test/responsive_matrix_test.dart --plain-name "responsive matrix tabu-playing-long-target" --reporter expanded
```

`--concurrency=4` ayrı test dosyalarını paralelleştirir; tek matris dosyasındaki
ekranlar sıralı çalışır. JSON dosyaları her kombinasyondan sonra güncellenir;
kesilmiş/iptal edilmiş çalışmanın kısmi sonuçları olabilir. Tam raporda beklenen
ekran sayısı ve satır sayısı kontrol edilmelidir. Testler, raporu tamamlayabilmek
için framework hatalarını kombinasyon sırasında toplar, ekran matrisi sonunda
normal `expect` ile **başarısız** olur. `skip`, eşiği sonuca göre değiştirme veya
bilinen hata için pass beklentisi yoktur.

## Matris

Boyutlar logical pixel: 320×568, 360×800, 390×844, 430×932, 600×960,
800×1280, 1280×800, 1024×1366, 1366×1024.
Metin ölçekleri: 1.0, 1.3, 1.5, 2.0. İki tema ve Android/iOS Material davranışı.
Her genel ekran için 144 kombinasyon. Tabu/Sinema aktif ekranlarına dört telefonun
yatay karşılığı da eklenir: 208 kombinasyon. Ben Kimim? aktif kartı yalnızca
landscape ürün davranışında ölçülür; portrait hazırlık/yön kapısı ayrı test edilir.
Tabletler için üst 24, alt 20; telefonlarda çentik/alt sistem boşluğu uygulanır.
Klavye senaryosunda kullanılabilir yüksekliğin %38'i IME olarak ayrılır.

20 oyunculu kurulumlarda gerçek artı kontrolü kullanılır; son isim alanı
`Şule Çağrı Yıldız` ile düzenlenip klavye açıkken görünürlük ve hit-test ölçülür.
20 kişilik sonuç/oylama ve canlı oturumlarda uzun Türkçe isim fixture'ları kullanılır.
Test reklam backend'i yalnızca testte kapalıdır; gerçek reklam yapılandırması değişmez.
Yön API'si testte taklit edilir; bu native tablet rotasyonu doğrulaması değildir.

## Ölçümlerin anlamı

- `framework_error`: RenderFlex dahil Flutter'ın kaydettiği hata ve stack.
- `text_overlap`: görünür metin kutularının kesişmesi. Scroll/ClipRect paint
  sınırları uygulanır, ikon glifleri ve modalın arkasındaki sayfa sayılmaz.
- `text_truncated`: RenderParagraph maxLines sınırını aşmış.
- `text_paint_clipped`: ölçülen satır yüksekliği/genişliği ayrılan metin kutusunu
  aşıyor. Tipografik alan yetersizliğidir; her harfin görünür biçimde kesildiğinin
  tek başına kanıtı değildir. PNG/görsel kontrol ile birlikte değerlendirilir.
- `accessibility_text_shrunk`: büyük yazı istenmişken FittedBox metni %5'ten fazla
  küçültüyor. Flutter'ın kasıtlı floating input-label dönüşümü dışarıda tutulur.
- `required_target_outside_viewport`: temel aktif oyun kartı/aksiyonu mevcut
  SafeArea içerisinde bütünüyle görünmüyor. Dikey scroll bulunması bu kontrolü geçirmez.
- `action_not_hit_testable`: gerekli aksiyon mevcut görünümde dokunulamıyor.
- `scenario_exception`: test senaryosu kurulurken/alınırken hata; ürün hatası diye
  otomatik sınıflandırılmamalı. Önce fixture/otomasyon sorunu olup olmadığı incelenir.

Formlar ve uzun sonuç listelerindeki normal scroll ekran dışına taşma sayılmaz.
Kurallar modalının hem üstü hem onay butonunun bulunduğu sonu ölçülür.
Aktif oyunda kart ve temel kontrollerin aynı görünümde erişilmesi daha sıkı bir
kullanılabilirlik beklentisidir. Bütün bir ekranın geçmesi tüm butonların bütün
etkileşimlerinin test edildiği anlamına gelmez. Tam router/oyun regresyonları
önceden mevcut 465 testle birlikte korunur.

## Yeniden üretilebilir bulgular

1. Ana Sayfa sloganı: 320 genişlikte 1.5/2.0 ve 360 genişlikte 2.0 yazıda
   FittedBox gerçek paint ölçeğini düşürüyor. Kaynak: `party_banner.dart:56`.
2. Tabu: aktif kartın doğal yüksekliği + skor/sayaç + üç buton, küçük telefon
   veya yatay kısa pencerede bütünüyle sığmıyor. `tabu_screen.dart:331`,
   `tabu_widgets.dart:293`. Uzun gerçek deyim başlığı ayrıca küçültülüyor.
3. Sinema: minHeight 340 ve iki 54 boşluğu, uzun yapım adlarıyla birleşince
   aktif kart/alt kontroller ekrana sığmıyor. `charades_card_widget.dart:12`.
   AppBar başlığı bazı dar/büyük yazı kombinasyonlarında tek satıra sığmıyor.
4. Ben Kimim?: sabit 36×36 numara rozetlerinde 2.0 metin ölçeğiyle ölçülen
   satır alanı yetersiz. `who_screen.dart:127`. Kurulum ve kurallar etkileniyor.
5. Ben Kimim? hazırlık ve aktif oyun FittedBox alanları, büyük yazıyı yerleşim
   sınırına göre tekrar küçültebilir. Tam kombinasyonlar JSON/CSV'de tutulur.

Bu bulgular Faz B ve sonraki UI fazlarında düzeltilecek; Faz A'da üretim kodu
değiştirilmedi. Kullanıcının bildirdiği tüm Android telefon çakışmalarının aynısı
her cihazda yeniden üretildiği iddia edilmez.

## Cihaz doğrulaması ve sınırlamalar

| Cihaz | Durum | Kanıt / sınır |
|---|---|---|
| Pixel 3 AVD, Android 16 | Çalışıyor; /data yaklaşık %95 dolu | Güncel debug yüklemesi alan yetersizliğinden reddedildi. Cache trim yeterli olmadı. Eski 0.1.0 kurulumu silinmedi. |
| Redmi Note 8, Android 11 | Bağlı; 1.0.0 (6) açıldı | Güncel debug yüklemesi `INSTALL_FAILED_UPDATE_INCOMPATIBLE` ile reddedildi. Kurulu sürüm/veriler kaldırılmadı. |
| Küçük/standart telefon AVD | Ayrı AVD yok | 320×568 ve 360×800 widget matrisiyle ölçüldü; gerçek emülatör kanıtı değil. |
| Tablet AVD | Mevcut değil | 600–1366 genişlikler widget matrisiyle ölçüldü; native rotation doğrulanmadı. |
| iOS | Bu görevde native çalıştırma yok | iOS platformlu widget testi iPhone/iPad simülatörü yerine geçmez. |

Kullanıcı emülatör kurulumu silmek yerine Redmi'de açılmasını istedi. Redmi'deki
mevcut 1.0.0 (6) açıldı. Denetim sırasında `font_scale=2.0` ile ek görüntüler alındı;
orijinal `0.86` değeri finally bloğunda geri yüklendi. Display size/density veya
yön ayarı değiştirilmedi. Cihaz loglarında kişisel içerikler toplanmadı.

Gerçek cihaz ekran görüntüleri `build/responsive_phase_a/devices/`:

- `redmi_existing_build6_home.png`: kurulu sürümün açılmış Ana Sayfası.
- `redmi_existing_build6_home_font2.png`: gerçek Android 2.0 font görünümü.
- `redmi_existing_build6_home_font2_after_tap.png`: aynı ekran; Tabu'ya geçildiği
  iddia edilmez. Büyük fontta koordinat değiştiğinden dokunuş kartı açmamış.
- `pixel3_existing_old_build.png`: yalnızca eski emulator sürümü envanter kanıtı;
  güncel kaynak doğrulaması olarak kullanılmaz.
- İlgili JSON'lar cihaz Android sürümü, ekran çözünürlüğü, yoğunluk ve başlangıç font ayarını içerir.

Güncel kaynak Flutter test-renderer PNG'leri `build/responsive_phase_a/widget_evidence/`:
`home-font2.png`, `tabu-playing.png`, `charades-playing-font2.png`, `who-rules-font2.png`.
Bunlar 320×568 logical pixel görünümün 2× raster çıktısıdır; **gerçek emülatör
ekran görüntüsü veya App Store screenshot değildir.**

Önerilen AVD'ler (bu fazda oluşturulmadı):

- Küçük telefon: 640×1136 fiziksel, 320 dpi → 320×568 logical.
- Standart telefon: 720×1600, 320 dpi → 360×800 logical.
- Tablet: 1600×2560, 320 dpi → 800×1280; döndürünce 1280×800.
- Büyük tablet: 2048×2732, 320 dpi → 1024×1366.
- Google APIs x86_64, Android API 35 ve 36, RAM 2–4 GB; en az 8 GB data alanı
  ve kuruluma başlamadan yeterli boş disk. Yön kilidini native olarak ayırt etmek
  için Android 15/16 ayrı denenmeli. Play üretim reklamlarıyla tıklama yapılmamalı.

## Faz B için kesin öneriler

1. Genel tablet yön politikasını portrait kilidinden ayır; orientation lease
   bırakıldığında uygun adaptif politikaya dön. Native Android 15/16 ve iPad
   çoklu pencereyi widget testinden ayrı doğrula.
2. Layout değişirken route/ProviderScope/controller kimliklerini koru.
   Gerçek controller testleri skor/kart/süre korumasını sabit saatle doğruluyor;
   resize esnasında yeni oturum veya yeni timer oluşturma.
3. Ben Kimim? portrait olduğunda güvenli duraklatmayı ve kart gizlemeyi koru;
   yön isteğinin sistemce yok sayılmasını hata/sonsuz bekleme gibi ele alma.
4. Aktif Tabu/Sinema için kullanılabilir yüksekliğe göre alan bütçesi oluştur;
   metni küçültmeden önce dekoratif boşlukları ve geniş tablet düzenini ele al.
5. Nunito, renkler, kart tasarımları ve kurallar değişmeden; sabit numara rozeti
   boyutlarını metin ölçüsüne uyarla. Başlık ve büyük yazıyı genel FittedBox
   küçültmesine mahkûm etme.
6. Bu testlerin başarısız beklentilerini UI düzeltmesi olmadan gevşetme. Native
   cihaz testine erişim engelleri giderilmeden “tüm tabletler doğrulandı” deme.

## Sonuç dosyaları

Ekran bazında güncel sayılar `build/responsive_phase_a/screen_summary.md`,
bütün kombinasyonlar `combinations.csv`, makine özeti `summary.json` içinde.
Ham final runner logu `build/phase_a_final_test.log`; hedefli düzeltme tekrarları
ayrı loglarda tutulur. Son sayısal sonuçlar aşağıdaki bölüme tamamlanmış koşulardan eklenir.

## Son tamamlanmış koşular ve sayısal sonuçlar

| Koşu | Sonuç |
|---|---|
| Başlangıç analyze | No issues found |
| Başlangıç mevcut test paketi | 465 başarılı, 0 başarısız |
| Yeni altyapıyla tam paket (phase_a_final_test.log) | 505 başarılı, 11 başarısız; 8:48 |
| Casus hold otomasyonu düzeltildikten sonraki hedefli tekrar | 1 başarılı; 144/144 kombinasyon temiz |
| Son yardımcı, canlı state ve görsel kanıt testleri | 15 başarılı, 0 başarısız |
| Son analyze | No issues found |

Tam paket koşusunda Casus hold testi, küçük ekranda Bilgimi Gör butonuna scroll edilmeden dokunulduğu için bir test otomasyonu hatası da içeriyordu. Üretim kodu değiştirilmeden ensureVisible ile doğru kullanıcı kaydırma akışı eklendi ve o ekranın 144 kombinasyonu yeniden çalıştırılarak geçti. JSON/CSV özeti bu son hedefli sonucu içerir. Sonraki yardımcı değişiklikleriyle ölçüm self-testleri ve canlı state/evidence testleri tekrar geçti. Tek bir tam koşunun 510/10 verdiği iddia edilmez: aynı testleri mükerrer saymadan son sonuçlar 510 başarılı, 10 başarısız test grubuna karşılık gelir. Bilinen 10 ürün grubu başarısız kalmıştır; tüm paket yeşil değildir.

**Matris:** 40 ekran/aşama, 5904 ölçüm; 5212 başarılı, 692 başarısız. İki tema ve iki widget platform aynı sayıda sonuç verdi; bu native platformların eşdeğer çalıştığını kanıtlamaz.

### Başarısız ekran grupları

| Ekran | Başarısız / toplam |
|---|---:|
| charades-playing | 128 / 208 |
| home | 24 / 144 |
| tabu-playing-long-forbidden | 152 / 208 |
| tabu-playing-long-target | 176 / 208 |
| who-countdown | 16 / 144 |
| who-keyboard-20 | 36 / 144 |
| who-orienting | 16 / 144 |
| who-playing | 72 / 96 |
| who-rules | 36 / 144 |
| who-setup-20 | 36 / 144 |

### Boyut bazlı ölçümler

Bu satırlar gerçek cihaz testi değil, Flutter widget test pencereleridir. Yatay telefon boyutları yalnızca ilgili aktif oyun senaryolarında kullanılır.

| Logical boyut | Başarılı | Başarısız |
|---|---:|---:|
| 320x568 | 540 | 84 |
| 360x800 | 564 | 60 |
| 390x844 | 564 | 60 |
| 430x932 | 580 | 44 |
| 600x960 | 588 | 36 |
| 800x1280 | 592 | 32 |
| 1280x800 | 584 | 56 |
| 1024x1366 | 592 | 32 |
| 1366x1024 | 592 | 48 |
| 568x320 | 4 | 60 |
| 800x360 | 4 | 60 |
| 844x390 | 4 | 60 |
| 932x430 | 4 | 60 |

### Metin ölçeği

| Ölçek | Başarılı | Başarısız |
|---|---:|---:|
| 1.0 | 1416 | 60 |
| 1.3 | 1344 | 132 |
| 1.5 | 1296 | 180 |
| 2.0 | 1156 | 320 |

### Ölçüm türleri

Bir kombinasyonda birden fazla bulgu olabilir; aşağıdaki toplamlar 692 bağımsız hata veya 692 ayrı ekran anlamına gelmez. RenderFlex hatası ya da görünür metin kutu kesişmesi bu tamamlanmış matriste tespit edilmedi; kullanıcı geri bildiriminin bu kısmının bütün OEM cihazlarda yeniden üretildiği söylenemez.

- `required_target_outside_viewport`: 1280 ölçüm kaydı.
- `action_not_hit_testable`: 880 ölçüm kaydı.
- `text_truncated`: 44 ölçüm kaydı.
- `accessibility_text_shrunk`: 512 ölçüm kaydı.
- `text_paint_clipped`: 648 ölçüm kaydı.

### Git ve kapsam

- Üretim `lib/`, `ios/`, `pubspec.yaml`, `pubspec.lock` farkı yok.
- Yeni test/rapor/özet aracı dosyaları untracked; stage/commit/push yapılmadı.
- Mevcut Android signing değişikliği ve diğer yerel dosyalar korundu.
- Android debug APK üretildi; mağaza build veya yükleme yapılmadı. İki cihazda kurulum engeli açıkça raporlandı. Redmi mevcut kurulumla açık bırakıldı.
- Pixel 3 kurulumu kaldırılmadı, yeni tablet AVD oluşturulmadı.
