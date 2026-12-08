# Oynika — Faz B: Ekran yönü ve ortak responsive altyapı

Çalışma: 7 Aralık 2026; sonuç raporu: 8 Aralık 2026. Başlangıç commit'i: `0c18a90`.
Faz A ve daha önce mevcut yerel çalışmalar korundu. Bu çalışma ekran bazlı
tasarım yenilemesi değildir. Commit, push veya mağaza yayını yapılmadı.

## Yön mimarisi

`DeviceProfile` cihaz türünü açılışta bir kez belirler; `ResponsiveMetrics`
ise her LayoutBuilder çalışmasında yerel pencere/constraint bilgisini hesaplar.
Pencerenin daralması tablet kimliğini telefona dönüştürmez.

- Android: API 30+ `maximumWindowMetrics`, daha eski sürümlerde tam ekran
  metriklerinin kısa kenarı/density; tablet sınırı 600 dp.
- iOS: `UIDevice.userInterfaceIdiom == .pad`.
- Yerel kanal kullanılamazsa FlutterView **display** ölçüsü kullanılır;
  MediaQuery pencere genişliğiyle cihaz türü belirlenmez.
- Katlanabilir/harici ekran bölümleri için işletim sisteminin sunduğu maksimum
  alanın fiziksel panelin tamamına eşit olması garanti değildir. Cihaz profili
  oturum boyunca sabittir; ekran donanımı değişirse yeniden başlatma gerekir.
- `AppOrientation` mevcut sıra ve lease sahipliğini korur; eski bir ekranın
  cleanup isteği yeni ekranın yön isteğini geçersiz kılamaz. Yerel istek 3 saniye
  içinde yanıt vermezse kuyruk serbest kalır. Açılışta hata uygulamayı engellemez.

| Cihaz | Genel ekranlar | Ben Kimim? aktif oyun | Oyun sonrası/çıkış |
|---|---|---|---|
| Android telefon | PortraitUp isteği | İki landscape yönü | Telefon varsayılanı |
| iPhone | PortraitUp isteği | İki landscape yönü | Telefon varsayılanı |
| Android tablet | OS varsayılanı, boş yön listesi | İki landscape yönü isteği | Serbest yön |
| iPad | OS varsayılanı, boş yön listesi | Desteklenirse landscape isteği | Serbest yön |

Android 16 büyük ekranlarda yön isteğini uygulamayabilir. iPad multitasking
açıkken de yön kilidi uygulanmayabilir. `UIRequiresFullScreen` eklenmedi;
mevcut Info.plist iPad yönleri ve Android manifest korunuyor.
Kaynaklar: [Flutter yön API'si](https://api.flutter.dev/flutter/services/SystemChrome/setPreferredOrientations.html),
[Android maksimum pencere metrikleri](https://developer.android.com/reference/android/view/WindowManager#getMaximumWindowMetrics()).

## Ben Kimim? ve gizlilik

- Normal çalışan landscape/sensör yolu korunur. Eşik, hareket yönü, sayaç,
  kart havuzu, skor ve reklam servisi değiştirilmedi.
- OS yanıtı ile pencerenin gerçekten yatay olması ayrı kontrol edilir.
  3 saniye sonra hâlâ yön hazır değilse kullanıcı açıkça dokunmatik devamı
  seçebilir; yön beklerken tur sayacı başlamaz.
- Bu özel kurtarma yolunda landscape oyun tahtası gerekirse RotatedBox ile
  döndürülür ve sensör yerine dokunmatik kontrol kullanılır. Bu, OS'nin fiziksel
  yönü değiştirdiği anlamına gelmez; sessizce otomatik oyun başlatılmaz.
- Arka plan, duraklatma ve çıkışta gizleme/temizlik korunur. Normal yolda
  portrait'a dönen aktif oyun güvenli biçimde duraklar; devam aynı kart/süreyle olur.
- Aramızdaki Casus'ta metrik değişince basılı tutulan kelime ve açık gizli oy
  pusulası kapanır. Oyuncu, oy kaydı, oturum veya oyun kuralları değiştirilmez.
- Router, ProviderScope, controller ve oturum kimliklerini değiştiren yeni bir
  yapı eklenmedi. Dört oyunun canlı controller durumları resize testleriyle izlenir.

## Ortak responsive API

`lib/core/responsive/responsive_layout.dart`:

- Compact <600, Medium 600–839, Expanded >=840; tek merkezden yönetilir.
- Yerel bounded constraints, genişlik/yükseklik, yön, TextScaler, SafeArea,
  viewPadding, klavye inset'i, kısa yatay pencere (<480 yükseklik).
- Dar/geniş içerik üst sınırı ve sınıfa göre boşluk önerileri.
- `rootUsableSize` yalnızca kök viewport içindir; SafeArea/Scaffold zaten inset
  düşürdüyse ikinci kez kullanılmamalıdır.

Henüz mevcut sayfaların yerleşimleri bu API'ye taşınmadı. Bu bilinçli olarak
Faz C'ye bırakıldı. Global metin ölçeği kapatılmadı; ekranı küçülten FittedBox eklenmedi.

## Dosyalar

Yeni:

- `lib/core/utils/device_profile.dart`
- `lib/core/responsive/responsive_layout.dart`
- `test/adaptive_infrastructure_test.dart`
- `test/adaptive_privacy_test.dart`
- `docs/responsive_phase_b.md`

Güncellenen:

- `lib/main.dart`, `lib/core/utils/app_orientation.dart`
- `android/app/src/main/kotlin/com/oynika/app/MainActivity.kt`
- `ios/Runner/AppDelegate.swift`
- `lib/features/games/who_am_i/presentation/who_game_screen.dart`
- `lib/features/games/undercover/presentation/undercover_distribution_screen.dart`
- `lib/features/games/undercover/presentation/undercover_round_screen.dart`
- `test/who_landscape_test.dart`, `test/who_widget_test.dart`
- `test/support/responsive_harness.dart`
- `tool/summarize_responsive_phase_a.py`

Son iki Faz A dosyasına ayrı çıktı klasörü ve baseline karşılaştırması eklendi;
ölçüm kriterleri gevşetilmedi. Eski Who widget testine yerel yön bağımlılığı için
deterministik provider taklidi eklendi; beklentileri aynen korundu. İlk toplu
çalıştırmada eksik native taklit nedeniyle kalan timeout timer'ı böyle giderildi.

## Emülatör ve cihaz hazırlığı

- Pixel 3 AVD pointer'ı `Pixel_3_2.avd` klasörüne gider; başka eski AVD klasörleri
  silinmedi. Aktif AVD API 36, Play Store x86_64, RAM 2 GB, data partition 6 GB.
- `/data` yaklaşık 337 MiB boş (%5); userdata qcow dosyası host üzerinde yaklaşık
  8,15 GiB. C: yaklaşık 8,9 GiB, D: yaklaşık 386,9 GiB boş ölçüldü.
- Uygulama özel dizinleri için `du` erişimi yok; alanı hangi uygulamanın
  tükettiği kesinleştirilmedi. Kullanıcı verisi, snapshot veya AVD silinmedi.
- Redmi mağaza kurulumu korundu; debug imzası farklı olduğu için yerine kurulum
  yapılmadı. Signing, uygulama kimliği ve sürüm değiştirilmedi.
- API 35 platformu var, emulator system image yok. API 36 Play Store x86_64
  image hazır. Emulator 36.2.12; sdkmanager XML şeması uyarısı veriyor.
- Android 15 tablet için güncel command-line tools ve API 35 x86_64 image gerekir.
  Android 16 tablet mevcut API 36 image ile hazırlanabilir. Öneri: D: üzerinde
  1600×2560 / 320 dpi (800×1280 logical), 3–4 GB RAM, 8–12 GB userdata;
  her AVD için yaklaşık 12–20 GB host alanı ayırmak. Yeni AVD oluşturulmadı.
- Bu fazda yeni native APK'nın fiziksel/tablet cihazda yön davranışı doğrulanmış
  değildir. Android derleme ve Flutter testleri, gerçek Android 15/16 tablet,
  iPad multitasking veya iPhone/Mac testinin yerine geçmez.

## Doğrulama kayıtları

- Başlangıç: Faz A öncesi 465 regresyon testi başarılı; Faz A'nın 15 altyapı,
  durum ve kanıt testi korundu. Bu fazda 14 test eklendi.
- Son matris dışı paket: **494/494 başarılı**, 1:48.
  `build/phase_b_regression_final.log`.
- Yön/fallback/gizlilik ve Who ayar testleri: **41/41 başarılı**.
  `build/phase_b_targeted_final.log`.
- `fvm flutter analyze --no-pub`: temiz, 19,6 saniye.
  `build/phase_b_analyze_final.log`.
- Android x86_64 debug APK: başarılı, 91,6 saniye;
  `build/app/outputs/flutter-apk/app-debug.apk` (171.213.212 byte).
  Native Android kanalının derlendiği doğrulandı; bu APK Redmi'ye uygun ARM
  doğrulama paketi değildir ve cihaza kurulmadı.
- `git diff --check`: başarılı (yalnızca Git'in CRLF dönüşüm uyarıları var).
- İlk toplu test kaydı test taklidi hatası içerir; bu kayıt başarı kaydı olarak
  kullanılmaz. Tek süreçte geniş matris yaklaşık 8 GB belleğe ulaştığından,
  tamamlanan ölçümler korunarak Who grupları ayrı süreçte yeniden çalıştırıldı.
  Kesilen ilk çalıştırmadaki `did not complete` satırları layout sonucu değildir.
- Faz A ölçümleri `build/responsive_phase_a_baseline/` altında korundu.
  Faz B ölçümleri `build/responsive_phase_b/` altında tutulur. Ölçüm grupları
  benzersiz ekran/senaryo anahtarıyla karşılaştırılır; tekrar koşulan gruplar
  toplam sayıyı artırmaz.

Tekrar çalıştırma:

```powershell
$env:OYNIKA_RESPONSIVE_OUTPUT = 'build/responsive_phase_b'
fvm flutter test --no-pub test/responsive_matrix_test.dart --reporter expanded
Remove-Item Env:OYNIKA_RESPONSIVE_OUTPUT
python tool/summarize_responsive_phase_a.py --input build/responsive_phase_b --baseline build/responsive_phase_a_baseline
```

Belleği sınırlı hostlarda ekran adları `--plain-name` ile ayrı süreçlerde
çalıştırılabilir; aynı çıktı klasörü kullanılır. Son summary'de 40 ekran ve 5.904
benzersiz ölçüm tamamlanmadan tüm matrisin bittiği kabul edilmemelidir.

## Git ve kapsam

Stage/commit/push yapılmadı. Önceden mevcut `android/app/build.gradle.kts`
signing farkı, `android/key.properties.example`, `.vs/` ve `store_assets/`
korundu; bu faz kapsamında değiştirilmedi. Faz A dosyaları da korunuyor.
`pubspec.yaml`, `pubspec.lock`, manifest izinleri/yön tanımları, kart JSON'ları,
reklam kodu/kimlikleri ve Tabu/Sessiz Sinema üretim kodunda değişiklik yok.
iOS Swift kanalının Mac/Xcode derlemesi ve gerçek iPad doğrulaması bekliyor.

## Tamamlanan matris karşılaştırması

| Ölçüm | Faz A | Faz B |
|---|---:|---:|
| Ekran/aşama | 40 | 40 |
| Benzersiz kombinasyon | 5.904 | 5.904 |
| Başarılı | 5.212 | 5.212 |
| Başarısız | 692 | 692 |

Yeni başarısızlık **0**, çözülen kombinasyon **0**, eksik/ek kombinasyon **0**,
hata türü değişen kombinasyon **0**. Bu faz yerleşim düzeltmesi olmadığından
mevcut 692 başarısız ölçüm korunuyor; tüm testler başarılı diye raporlanmıyor.
40 matris grubunun 30'u başarılı, 10'u bilinen layout beklentilerinde başarısız.
Matris dışındaki 494 testle birlikte etkin sonuç: **524 başarılı / 10 bilinen
başarısız grup**. Matris içi kombinasyon sayısı Dart test sayısıyla karıştırılmamalı.

Who gruplarının ayrı süreçteki son kaydı `build/phase_b_matrix_who.log`:
4 başarılı / 6 bilinen başarısız grup, 4:24. İlk sürecin tamamlanan diğer
30 ekran ölçümüyle birlikte tüm 40 ekranın JSON kayıtları mevcut.

Karşılaştırma ve detaylar:

- `build/responsive_phase_b/comparison.json`
- `build/responsive_phase_b/summary.json`
- `build/responsive_phase_b/combinations.csv`
- `build/responsive_phase_b/screen_summary.md`

Faz A test-renderer ve cihaz ekran görüntüleri baseline kopyasında korundu.
Bu fazda güncel native sürümden gerçek cihaz ekran görüntüsü alınmadı; eski
kurulum görüntüleri Faz B doğrulaması olarak sunulmuyor.

## Faz C için öneri

Önce ana ekranın taşan hero/aksiyonları, Tabu ve Sessiz Sinema aktif kartları,
ardından Ben Kimim? 20 oyunculu form/kurallar ve kısa pencere hazırlık ekranları
ele alınmalı. Bilinen FittedBox metin küçültmesi, kart kırpılması ve görünmeyen
aksiyonlar içerik bazında çözülmeli. Tablet iki kolon/azami içerik genişliği kararları
yerel LayoutBuilder constraints ile verilmeli; cihaz türü layout breakpoint'i
yerine kullanılmamalı. Mevcut matrisin başarısız beklentileri korunmalı.
