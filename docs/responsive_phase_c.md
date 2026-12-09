# Oynika — Responsive Faz C

Çalışma: 8–9 Aralık 2026.
Başlangıç checkpoint'leri: responsive A/B `6b9932d`, ATT `506498c`.
Bu fazda commit/push, sürüm artırımı, Codemagic veya mağaza gönderimi yapılmadı.

## Sonuç ve karşılaştırma

| Faz | Ölçüm | Başarılı | Başarısız |
|---|---:|---:|---:|
| A | 5.904 | 5.212 | 692 |
| B | 5.904 | 5.212 | 692 |
| C | 5.904 | **5.904** | **0** |

40 ekran/aşama ve orijinal senaryo kimlikleri korunarak bütün matris tekrar
çalıştırıldı. Faz B ile karşılaştırma: 692 düzelen, 0 yeni başarısız, 0 eksik/ek
kombinasyon. Ölçüm yardımcılarının geometri, hit-test, kırpılma veya metin
küçültme kriterleri değiştirilmedi; başarısız senaryolar silinmedi/atlanmadı.

Son veri:

- `build/responsive_phase_c_full/summary.json`
- `build/responsive_phase_c_full/comparison.json`
- `build/responsive_phase_c_full/combinations.csv`
- `build/responsive_phase_c_full/screen_summary.md`

Bellek birikimini sınırlamak için aynı test dosyası ekran gruplarıyla ayrı
süreçlerde çalıştırıldı. İlk tam koşunun kayıtları `build/phase_c_matrix_0.log`
… `phase_c_matrix_4.log`. Son oyun/kart değişikliklerinden etkilenen gruplar
`build/phase_c_matrix_verified.log` ile tekrar ölçüldü ve aynı ekran JSON'ları
yenilendi. Toplam 5.904 benzersiz ekran/senaryo anahtarı var; tekrarlar sayıyı artırmaz.

## Kök nedenler ve düzenlemeler

### Ana Sayfa

Hero metni FittedBox içinde iki satıra zorlanıyordu. Normal yazıda onaylanan
iki satırlı slogan korunuyor. Dar ekran + büyük sistem yazısında metin doğal
olarak ek satırlara akıyor, banner içeriğe göre büyüyor. Fontu geometrik olarak
küçültme, kesme veya global TextScaler kapatma yok. Renkler, çizim, slogan,
Oyunlar yönlendirmesi ve kartlar korunuyor.

Eski 12 hero testi korunarak davranışa uygun güçlendirildi: normal yazıda
aynı iki satır beklentisi; büyük yazıda tam metin, doğal wrap, en az 25 sp
taban font, FittedBox bulunmaması, didExceedMaxLines false ve banner sınırları.
Bu değişiklik, büyük yazıda da sabit iki satır isteyen eski yapısal beklentinin
yeni erişilebilirlik gereksinimiyle çatışmasını açıkça çözer. Matris beklentileri
gevşetilmedi.

### Tabu / Sessiz Sinema aktif oyun

Önceden skor, süre, sabit minimum yüksekliğe sahip kart ve kontroller tek uzun
scroll sayfasındaydı. Özellikle kısa pencerelerde aksiyonlar ekran dışında kalıyordu.

- Yeni `AdaptiveGameFrame`, Faz B `ResponsiveLayout` ve pencere sınıflarını kullanır.
- Dar dikey pencerede durum, sabit sayaç, esnek kart ve sabit aksiyonlar sıralanır.
- Medium/Expanded veya kısa yatay pencerede durum/aksiyonlar solda,
  sayaç/kart sağda yer alır. Azami içerik genişliği 1.200 logical pixel.
- Uzun takım isimleri durum alanında gerektiğinde kaydırılır; **süre ve oyun
  aksiyonları bu alanla birlikte kaybolmaz**.
- Kart dış boyutu kullanılabilir alanla sınırlıdır. Kartın içeriği gerektiğinde
  kendi scrollbar'ıyla kayar; oyun kontrolleri yer değiştirmez.
- Tabu başlığındaki 82 px sabit yükseklik ve FittedBox kaldırıldı. Uzun ifadeler
  satırlara bölünür; <360 px kartta 30 karakterden uzun hedefler için okunabilir
  20 sp başlık kullanılır. Diğer başlıklar 31 sp, yasaklı kelimeler 22–24 sp.
  TextScaler uygulanmaya devam eder. Aşırı uzun hedef + büyük yazıda bütün kartı
  aynı anda gösterme garantisi yerine kontrollü içerik kaydırması vardır.
- Klasik pastel başlık/lacivert yasaklı kelime alanı ve beş kelime korunur.
- Sessiz Sinema'daki 340 px minimum kart yüksekliği ve 54 px dekoratif boşluklar
  kaldırıldı/azaltıldı. Uzun yapım adı kesilmez; fontu otomatik küçültülmez.
- Sarı Pas ve diğer aksiyonların renkleri korunur; daha az dikey padding ve
  doğal metin wrap kullanılır. Pas sayısı/puanlama callback'leri değişmez.
- Sessiz Sinema AppBar başlığı büyük yazıda iki satır ve ölçeğe uygun toolbar
  yüksekliği kullanır.
- Kart scroll controller'ı `ReadableCardViewport` içinde sahiplenilir ve
  dispose edilir; kart değişiminde eski controller sızmaz.

### Ben Kimim?

- Oyuncu numarası rozetlerinde sabit 36×36 yerine minimum ölçü + padding
  kullanılır. 20 oyunculu kurulum, klavye ve kurallar ölçümleri artık başarılı.
- Countdown/yön bekleme sayfası FittedBox ile küçültülmez. Uzun isimler ve
  açıklamalar okunabilir, sayfa gerektiğinde dikey kaydırılabilir.
- Aktif oyunda bilgi çubuğu FittedBox kullanmaz. Ad doğal satırlara akar;
  süre/puan ve geri/duraklat/yeniden kalibrasyon erişimi korunur.
- Kısa yatay alanda bilgi yazısı 12 sp (normal alanda 14 sp) taban ölçüde,
  sistem ölçeğiyle gösterilir. Kısa alanda alternatif buton etiketleri 16 sp,
  diğer alanlarda 18 sp; kısa alanda dekoratif aksiyon ikonu çıkarılır.
  Sistem metin ölçeği azaltılmaz; bütün ekran küçültülmez.
- Kelime hâlâ geniş mor kartta, beyaz, ortalı, en fazla iki satırdır.
  Mevcut gerçek-font TextPainter ölçümüne satır genişliği kontrolü ve küçük
  çizim toleransı eklendi; yalnızca gerçekten sığmayan kelime boyutu uyarlanır.
- Aktif oyun ekranının tamamı kaymaz; Scrollable bulunmamasıyla ilgili mevcut
  iOS/Who testlerinin beklentileri korunur.
- Sensör servisi, eşikleri, filtreleme, kalibrasyon, sayaç, puan, router ve
  Faz B yön politikası değiştirilmedi.

### Diğer ekranlar

Ana Sayfa/Oyunlar/Ayarlar, bütün kurulumlar, kurallar, duraklatma, tur sonları,
kazanan/sonuç ekranları ve Casus'un gizli bilgi/oylama/eleme akışları matrisle
yeniden incelendi. Mevcut max-width, kaydırma ve wrap yapıları yeterli olan
ekranlarda sırf değişiklik yapmak için üretim kodu yenilenmedi.
Casus gizlilik davranışı ve ekranları değiştirilmedi.

## Testler ve font doğruluğu

- Orijinal 521 genel testin tamamı yeniden çalıştırıldı.
- 60 yeni görsel/geometri senaryosu ve dört bağımsız kart-kontrol kaydırma
  testi eklendi; matris dışı toplam **585** test.
- Who'nun 2,5× çentik testinde Ahem placeholder fontu kullanıldığı tespit edildi.
  Aynı test beklentileri korunarak Faz A'nın gerçek Nunito yükleyicisi eklendi.
  Böylece uygulamada bulunmayan eşit genişlikli Ahem glifleri yerine gerçek
  uygulama fontu test edilir; kırpılma ve aksiyon hit-test beklentileri aynıdır.
- Bir genel koşuda, uzun host çalışma aralığında test dosyası yüklenirken
  12 dakikalık timeout oluştu. Bu koşu başarılı sayılmadı; ilgili dosya ve ATT
  paketi yeniden çalıştırıldı: **83/83 başarılı**; bunun 77'si ATT/reklam paketi.
- Ardından son kaynakla bütün matris dışı paket tek koşuda tekrar çalıştırıldı:
  **585/585 başarılı**, 1:32. Kayıt: `build/phase_c_release_tests.log`.
- Son analyze **temiz**, 4,1 saniye: `build/phase_c_final_analyze.log`.
  Son `git diff --check` başarılı (önceden mevcut signing dosyası için yalnızca
  Git LF/CRLF uyarısı var).
- 40 başarılı matris grubuyla birlikte etkin toplam **625 başarılı test**.
  Matris içindeki 5.904 kombinasyon ayrıca sayılır; 625 ile karıştırılmamalıdır.
- Dört oyunun canlı controller durumlarını, kart/skor/süre/sırayı resize sırasında
  koruyan mevcut `responsive_state_test.dart` testleri pakette korunur.
- Başarısız pilot kayıtları `build/phase_c_*pilot*.log` ve erken genel koşularda
  bulunabilir; son matris verileri ve son doğrulama kayıtları esas alınmalıdır.

## Görsel kanıtlar

Yapay görsel üretilmedi. İki kaynak sürümünden gerçek Flutter test-renderer
PNG'leri üretildi:

- **Önce:** `build/responsive_phase_c_before/widget_evidence/`
  — 60 PNG, `506498c` commit'i `git archive` ile yalnızca build altına açılarak.
- **Sonra:** `build/responsive_phase_c_full/widget_evidence/`
  — 60 PNG, güncel kaynaklardan.
- Orijinal Faz A'nın dört kanıtı ayrıca
  `build/responsive_phase_a_baseline/widget_evidence/` altında korunur.

Dosya anahtarları: `small` 320×568, `standard` 390×844, `large` 430×932,
`tablet-portrait` 800×1280, `tablet-landscape` 1280×800,
`large-type` 320×568/2× yazı; her biri açık/koyu tema ve beş ekran türü.
PNG'ler logical ölçünün 2 katında rasterlenir. `who-playing` görsellerinde
aktif oyunun landscape kuralı gereği portrait ölçünün yatay karşılığı kullanılır.
Örneğin `small-light-tabu-playing.png` ve
`tablet-landscape-light-tabu-playing.png` aynı isimlerle önce/sonra karşılaştırılabilir.

Yeni kanıt testi gerçek Nunito ile geometriyi de kontrol eder. Baseline kopyada
bilinen hatalı görünümü kaydedebilmek için yalnızca kanıt üretimi yapılmıştır;
baseline için başarı iddiası yoktur. Ana matrisin beklentilerine dokunulmamıştır.

## Android derlemesi ve gerçek emülatör doğrulaması

- Android debug APK başarılı. Son x86_64 paketi:
  `build/app/outputs/flutter-apk/app-x86_64-debug.apk`, **108.956.873 byte**;
  son derleme 56,6 saniye, `build/phase_c_apk_verified.log`.
  Bu emülatör paketidir; Redmi'ye uygun ARM paketi olarak sunulmuyor.
- Daha önce tam debug APK de üretildi (`build/phase_c_apk.log`). Release/AAB
  veya iOS archive oluşturulmadı; signing yapılandırması değiştirilmedi.
- İlk kontrolde cihaz bağlı değildi. Mevcut Pixel 3 başlatıldı: /data'da yalnızca
  344.608 KiB boş alan vardı. Android'in geçici cache trim isteği alan artırmadı.
  Split x86_64 APK ile veri koruyan `install -r` de **not enough space** hatası verdi.
  Pixel 3 uygulaması, userdata veya mevcut AVD silinmedi/büyütülmedi.
- Bu engeli eski veriyi değiştirmeden aşmak için **ayrı** bir AVD oluşturuldu:
  `Oynika_Responsive_API36`, `D:/AndroidAVD/Oynika_Responsive_API36.avd`.
  Mevcut API 36 Play Store x86_64 image kullanıldı; yeni SDK indirilmedi.
  Pixel C profili, 1600×2560 fiziksel / 320 dpi = 800×1280 logical,
  2 GB RAM, 8 GB data partition. Headless SwiftShader ile gerçek Android
  emülatörü çalıştırıldı; kurulum başarılı.
- Ana ekran 800×1280 ve 1280×800 logical yönlerde doğrulandı. Tablet uygulaması
  portrait'a zorlanmadan yataya geçti; kaynak içindeki Faz B politikası korunuyor.
- Canlı Tabu turunda doğru yanıtla skor 1/20 yapıldı; duraklatma, tablet
  landscape→portrait ve devam işlemlerinde **MUTLULUK** kartı, beş yasaklı kelime
  ve skor aynı kaldı. Süre yeni tura dönmedi: landscape kaydı 01:17,
  sonraki paused kaydı 01:08, portrait devam kaydı 01:05. Aradaki aktif geçen
  süre beklenir; pause/resume sonrası 90 saniyeye reset olmadı.
- Aynı bağımsız test AVD'sinde `wm size` ile 320×568 logical telefon görünümü
  ve 2× font kontrol edildi. Bu gerçek küçük telefon donanımı testi değildir;
  Android emülatörü display override testidir. Ardından boyut/font tablet
  varsayılanlarına geri alındı.
- Redmi bu fazda bağlı değildi. Mağaza sürümü silinmedi; önceki imza
  uyuşmazlığı üretim signing değiştirilerek aşılmadı.

Gerçek Android PNG ve UI XML kanıtları:

`build/responsive_phase_c_full/devices/`

- `tablet-portrait-home.png`
- `tablet-landscape-home.png`
- `tablet-landscape-tabu-paused.png`
- `tablet-landscape-tabu-playing.png`
- `tablet-portrait-tabu-paused.png`
- `tablet-portrait-tabu-playing.png`
- `phone-small-home.png`
- `phone-small-tabu-playing.png`
- `phone-small-font2-home.png`

Başarısız eski cihaz kurulum kaydı: `build/phase_c_emulator_install.log`.
Yeni AVD oluşturma/boot kayıtları: `build/phase_c_avd_create.log`,
`phase_c_tablet_stdout.log`, `phase_c_tablet_stderr.log`.
Test amaçlı AVD ve git archive snapshot'ı geçici test altyapısıdır; uygulama
kaynak değişikliği veya mağaza yayını değildir.

## Değiştirilen / eklenen dosyalar

- `lib/core/responsive/adaptive_game_frame.dart` (yeni)
- `lib/core/responsive/readable_card_viewport.dart` (yeni)
- `lib/features/home/presentation/widgets/party_banner.dart`
- `lib/features/games/tabu/presentation/tabu_screen.dart`
- `lib/features/games/tabu/presentation/tabu_widgets.dart`
- `lib/features/games/charades/presentation/charades_screen.dart`
- `lib/features/games/charades/presentation/charades_card_widget.dart`
- `lib/features/games/who_am_i/presentation/who_screen.dart`
- `lib/features/games/who_am_i/presentation/who_game_screen.dart`
- `lib/features/games/who_am_i/presentation/who_landscape_board.dart`
- `test/launch_home_test.dart`
- `test/who_quality_test.dart`
- `test/adaptive_game_frame_test.dart` (yeni)
- `test/responsive_phase_c_evidence_test.dart` (yeni)
- `docs/responsive_phase_c.md` (yeni)

Bazı mevcut dosyalarda geçerli Dart formatter'ın satır düzeni de değişir.
İlgisiz mevcut Android signing farkı bu listeye dahil değildir.

## Korunanlar ve yayın sınırları

ATT/UMP/AdMob akışları, kimlikleri, reklam aralığı ve politika dosyalarında
checkpoint'e göre fark yok. Kart JSON'ları, paket/sürüm, signing yapılandırması,
router ve yön politikası da bu fazda değiştirilmedi. `6b9932d` ve `506498c`
commit'leri korunuyor. Önceden mevcut Android signing farkı, `.vs/`,
`android/key.properties.example` ve `store_assets/` silinmedi/stage edilmedi.

Gerçek iPhone/iPad testi ve ATT/App Privacy doğrulaması hâlâ bekliyor.
5904 başarılı widget ölçümü bütün fiziksel cihaz/OEM davranışlarını veya Apple
incelemesinin sonucunu garanti etmez. Çok uzun kart + büyük yazıda kart içi
kaydırma, tasarımın açıkça görülebilen erişilebilirlik geri dönüş yoludur.
Çok büyük yazı/uzun takım adında takım adı ve skorun tamamı durum alanında
kaydırma gerektirebilir; sayaç ve aksiyonlar sabit kalır. Bu uç durumda bütün
metinlerin aynı anda görünmesi iddia edilmiyor.

Git: `main`, HEAD `506498c`; önceki iki checkpoint korunuyor. Bu fazın UI,
test ve rapor dosyaları çalışma ağacında bırakıldı. Stage/commit/push yapılmadı.
