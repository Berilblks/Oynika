# Oynika — Build 7 yayın öncesi denetimi

Denetim tarihi: **9 Aralık 2026**. Kaynak HEAD: `865426991ab78da0a4320f0051319beaf2ba3408`.
Ortam: Windows; FVM Flutter **3.38.10 stable**, Dart **3.10.9**.

## Karar ve kapsam

**Genel sonuç: FAIL — henüz koşulsuz yayın onayı verilemez.** Otomatik testlerde başarısızlık yok; aşağıdaki kaynak/yayın uyumsuzlukları ve manuel kapılar çözülmelidir. Bu sonuç oyunların çalışmadığı anlamına gelmez.

- **PASS:** 585 genel test, ayrıca yeniden koşulan 77 ATT/reklam regresyon testi ve 5.904 responsive ölçüm başarılı.
- **FAIL:** Commit edilmiş Android release yapılandırması hâlâ debug signing kullanıyor. Doğru upload signing düzenlemesi yalnızca yerel çalışma ağacında.
- **FAIL:** Yeni native `UserDefaults` kullanımı için Runner'a ait required-reason privacy manifest beyanı kaynaklarda yok.
- **FAIL:** Canlı gizlilik politikaları yeni ATT davranışını henüz açıklamıyor; yerel güncel politikalar uzak dala gönderilmemiş.
- **MANUAL CHECK REQUIRED:** Yeni native iOS kaynaklarının derlenmesi, gerçek iPhone/iPad ve Android cihaz doğrulaması, App Privacy/AdMob paneli, mağazalardaki en yüksek build ve Play upload sertifikası.

Bu görevde yalnızca bu rapor eklendi. Test kayıtları yok sayılan `build/` altına yazıldı. Üretim kodu, sürüm, signing anahtarı ve mağaza ayarı değiştirilmedi; commit, push, AAB/IPA üretimi ve Codemagic çalıştırması yapılmadı.

Durumların anlamı: **PASS** incelenen kanıt kapsamındaki başarı; **FAIL** somut eksik/uyumsuzluk; **MANUAL CHECK REQUIRED** Windows/kaynak incelemesiyle kesinleştirilemeyen yayın koşulu. Bir kaynak kontrolünün PASS olması native cihaz doğrulamasının da yapıldığı anlamına gelmez.

## Git kontrolü

| Kontrol | Sonuç | Kanıt / açıklama |
|---|---|---|
| İstenen HEAD | PASS | `865426991ab78da0a4320f0051319beaf2ba3408` |
| Responsive A/B checkpoint | PASS | `6b9932db06e303642cb559b57897a24ddf40f964`, HEAD'in atası |
| ATT checkpoint | PASS | `506498cc47b8855cff61ae043e713d14b3921398`, HEAD'in atası |
| Responsive C checkpoint | PASS | `865426991ab78da0a4320f0051319beaf2ba3408` |
| Dal ve uzak durum | PASS | Yerel `main`, `origin/main` karşısında 3 commit ileride. GitHub API üzerinden canlı uzak `main` de `0c18a901c103d79bf3b7fdc7746a348cfb0a0cab`; beklenmedik uzak ayrışma görülmedi. |
| Yeni kaynakların GitHub/CI'da bulunması | FAIL | Üç checkpoint henüz push edilmemiş; mevcut uzak checkout yeni ATT/responsive kodunu içermez. Push bu görevde yapılmadı. |
| Commit dışı dosyaların korunması | PASS | Mevcut Gradle signing farkı, `.vs/`, `android/key.properties.example`, `store_assets/` korundu. |
| Hassas signing dosyaları | PASS | Gerçek `android/key.properties` ve keystore Git tarafından izlenmiyor; ignore kuralları geçerli. Anahtar proje dışında. İçerikleri rapora alınmadı. |
| Whitespace kontrolü | PASS | `git diff --check` başarılı. Mevcut Gradle dosyasında LF→CRLF uyarısı var; whitespace hatası değil. |

Başlangıç çalışma ağacı:

```text
 M android/app/build.gradle.kts
?? .vs/
?? android/key.properties.example
?? store_assets/
```

Rapordan sonra buna yalnızca `?? docs/release_readiness_build_7.md` eklenir. `build/` test/kanıt dosyaları commit kapsamı değildir. Ignore edilmemiş çalışma dosyalarının varlığı, hepsinin yayın commit'ine eklenmesi gerektiği anlamına gelmez.

## Sürüm numarası önerisi

| Kontrol | Sonuç | Bulgular |
|---|---|---|
| `pubspec.yaml` | PASS | Mevcut değer **`1.0.0+6`**, değiştirilmedi. |
| Android sürüm kaynağı | PASS | `android/app/build.gradle.kts`: `versionCode = flutter.versionCode`, `versionName = flutter.versionName`. Varsayılan temel değerler 6 / 1.0.0. |
| iOS sürüm kaynağı | PASS | Info.plist: `$(FLUTTER_BUILD_NAME)` / `$(FLUTTER_BUILD_NUMBER)`; Runner `CURRENT_PROJECT_VERSION` Flutter değişkenini kullanıyor. |
| Build 6 yerine yeni binary numarası | MANUAL CHECK REQUIRED | Kullanıcının bildirdiği mevcut mağaza değeri 1.0.0 (6). **1.0.0+7 uygundur**, ancak iki panelde de daha yüksek/kullanılmış numara bulunmadığı doğrulanmalı. |
| Store/CI override değerleri | MANUAL CHECK REQUIRED | Workflow Editor build arguments, `--build-number`, ortam değişkenleri ve mağaza upload geçmişi bu repodan doğrulanamaz. |

Eski release merged manifest 1.0.0 / 6 gösteriyor. Mevcut x86_64 debug split manifestindeki **4006**, Flutter'ın ABI çarpanı ×1000 + temel build kodu kuralından gelir; Play'e 4006 yüklendiğini kanıtlamaz. Yeni AAB'nin temel versionCode'u ayrıca doğrulanmalıdır. Bu denetimde build 7 oluşturulmadı.

## Android yayın hazırlığı

| Kontrol | Sonuç | Bulgular / kanıt |
|---|---|---|
| Package ID / namespace | PASS | İkisi de `com.oynika.app`; `android/app/build.gradle.kts`. |
| SDK seviyeleri | PASS | Sabitlenmiş Flutter SDK varsayılanları: compileSdk **36**, targetSdk **36**, minSdk **24**. `FlutterExtension.kt:23–34`; mevcut release merged manifest de 24/36. |
| Güncel Play target gereksinimi | PASS | Denetimde erişilen resmî gereksinim yeni/güncelleme için API 36; mevcut hedef karşılıyor. Yükleme gününde Console tekrar kontrol edilmeli. |
| Android araç zinciri | PASS | Kaynakta AGP 8.13.2, Kotlin 2.3.0, NDK 27.0.12077973, Java/Kotlin hedefi 11. Bu denetimde release derlemesi yapılmadı. |
| Release signing — commit edilmiş kaynak | FAIL | HEAD dosyasının `release` bloğu `signingConfigs.getByName("debug")` kullanıyor. Temiz checkout'tan bu haliyle üretim AAB oluşturulmamalı. |
| Release signing — yerel düzenleme | PASS | Yerel fark `android/key.properties` okuyor, ayrı release signing tanımlıyor, eksik bilgi/keystore'da doğrulamayla duruyor; debug fallback kaldırılmış. Yayına alınması ayrı onay gerektiriyor. |
| İzinler | PASS | Aşağıdaki eski release merged manifest listesi incelendi; konum, kamera, mikrofon veya depolama izni görülmedi. Yeni AAB manifesti ayrıca kontrol edilecek. |
| AD_ID | PASS | SDK birleşimiyle `com.google.android.gms.permission.AD_ID` mevcut. İzin varlığı tek başına her kullanıcıda kimlik işlendiğinin kanıtı değildir; Data Safety/Ads ID formu SDK davranışını da kapsamalı. |
| Üretim AdMob seçimi | PASS | Release + QA/test flag yokken gerçek Android birimi seçiliyor; değerler aşağıda. Banner yükleme/gösterimi yok. |
| UMP / GDPR | PASS | Açılışta update, gerekli form, `canRequestAds`, required gizlilik seçenekleri mevcut. Android'de update hatasında yalnızca SDK'nın geçerli önceki uygunluğu varsa devam ediliyor. Hata rıza verilmiş sayılmıyor. |
| Android kişiselleştirme | PASS | Güncel `AdRequest()` zorunlu NPA işareti taşımaz; UMP/TCF, bölge ve AdMob ayarları reklam modunu belirler. Android'e iOS ATT kapısı eklenmemiş. |
| Telefon/tablet yönü | PASS | Native fiziksel cihaz profili + merkezi yön politikası: telefon dikey, tablet OS varsayılan yönleri. Pencere döndürülünce cihaz sınıfı yeniden hesaplanmıyor. Manifestte sabit portrait kilidi yok. |
| Android 16 büyük ekran | MANUAL CHECK REQUIRED | OS yön isteğini uygulamayabilir; esnek layout ve Hazırım fallback'i var. Native/foldable/OEM davranışı fiziksel cihazda tekrar test edilmeli. |
| Release QA/debug | PASS | Varsayılan QA/test flag'leri false; debug geography `kDebugMode` ile sınırlı. Test cihazı env listesi release'te yok sayılır. Sensör teknik paneli release'te açılmaz. |
| Kapalı test üzerine güncelleme | MANUAL CHECK REQUIRED | Paket aynı; daha yüksek versionCode ve Play'in beklediği upload sertifikası zorunlu. Play App Signing sertifikası ile upload sertifikasını karıştırmadan panel karşılaştırması gerekli. |
| 16 KB native uyumluluğu | MANUAL CHECK REQUIRED | Eski AAB'deki dört ELF64 kütüphanede PT_LOAD hizalaması 65.536 byte. Olumlu ön kanıt; yeni AAB, üretilen APK zip hizalaması ve 16 KB cihaz çalışması için kesin onay değil. |

### Android izinleri ve SDK'lar

`android/app/src/main/AndroidManifest.xml` ile mevcut `build/app/intermediates/merged_manifests/release/processReleaseManifest/AndroidManifest.xml` karşılaştırıldı. Birleşmiş release artifactindeki izinler:

```text
android.permission.INTERNET
android.permission.ACCESS_NETWORK_STATE
com.google.android.gms.permission.AD_ID
android.permission.ACCESS_ADSERVICES_AD_ID
android.permission.ACCESS_ADSERVICES_ATTRIBUTION
android.permission.ACCESS_ADSERVICES_TOPICS
android.permission.WAKE_LOCK
android.permission.FOREGROUND_SERVICE
com.oynika.app.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION
```

Bu artifact önceki derlemeden kalmadır; yeni HEAD için yeni bir release manifest üretilmedi. Son iki servis/özel receiver satırının varlığı kullanıcıya foreground bildirim gösterildiğini tek başına kanıtlamaz. Nihai AAB'de kullanılan SDK manifest kaynakları ve gereklilikleri yeniden incelenmeli.

Flutter plugin **google_mobile_ads 9.2.0**. Pluginin varsayılan Android dalında GMA **25.5.0**, UMP **4.0.0** bağımlılıkları ve yerel cache kayıtları görüldü. `USE_NEXT_GEN_SDK` etkinleştirilirse farklı SDK yolu var; mevcut repo workflow'unda bu flag yok. Son release dependency graph'ı yayın artifacti üzerinde kaydedilmeli. `pubspec` içinde Firebase Analytics/Crashlytics veya ayrı üçüncü taraf mediation adapter'ı yok; bu, AdMob sunucu iş ortaklarının veri işlemediği anlamına gelmez.

### Üretim reklam kimlikleri

Bunlar herkese açık AdMob yapılandırma kimlikleridir; signing sırrı değildir.

| Platform | App ID | Interstitial |
|---|---|---|
| Android | `ca-app-pub-8170413007027196~1748552045` | `ca-app-pub-8170413007027196/4528638952` |
| iOS | `ca-app-pub-8170413007027196~9161134058` | `ca-app-pub-8170413007027196/3293392996` |

**PASS:** `lib/core/ads/ad_units.dart` release ve hiçbir QA/test override'ı yokken bu birimleri seçer. Debug/profile veya açık QA/test modunda resmî Google test birimleri seçilir. **MANUAL CHECK REQUIRED:** Panelde bu kimliklerin ilgili doğru uygulama, mağaza kaydı ve aktif birimlere bağlı olması; hesap/reklam sunumu kısıtlamaları ve ödeme/uygulama doğrulaması kaynak kodundan kesinleşmez.

## Signing durumu

| Kontrol | Sonuç | Kanıt / sınır |
|---|---|---|
| Yerel properties alanları | PASS | Gerekli dört alan mevcut, Gradle'ın beklediği alan adlarıyla uyumlu. Değerler görüntülenmedi. |
| Upload keystore | PASS | Dosya var, proje dışında; keytool store/alias erişimi başarılı ve PrivateKeyEntry bulundu. |
| Eski AAB / yerel sertifika | PASS | Önceden oluşturulmuş `build/app/outputs/bundle/release/app-release.aab` sertifikası yerel upload anahtarının sertifikasıyla eşleşiyor. |
| Eski artifactin güncelliği | FAIL | AAB 23 Kasım 2026 tarihli, 60.570.905 byte; yeni responsive/ATT HEAD'ini temsil ettiği iddia edilemez. Yayın için kullanılmamalı. |
| Google Play upload key eşleşmesi | MANUAL CHECK REQUIRED | Console → App integrity → upload certificate ile karşılaştırılmalı. Eski yerel AAB eşleşmesi Console onayı yerine geçmez. |
| Özel anahtar parolasıyla yeni imzalama | MANUAL CHECK REQUIRED | Store/sertifika okunması gerçek yeni release imzalama işlemi değildir; ayrı keyPassword'un private key açması bu görevde denenmedi. |
| Sırların korunması | PASS | Gerçek properties ve anahtar izlenmiyor. `.jks` / `.keystore` ignore kuralları var. Örnek dosyada gerçek parola yok. Hiçbir parola, özel anahtar veya dosya içeriği raporlanmadı. |

Yeni Android yayınında **yerel signing değişikliği gereklidir**; uygulama kimliğini veya anahtarı değiştirmek gerekmez. Bu farkı ilgisiz dosya diye atlamak temiz checkout'ta debug imzasını geri getirir. Buna karşılık `.vs/`, gerçek properties/keystore, build çıktıları ve mağaza görselleri bu teknik yayın commit'ine otomatik eklenmemeli.

## iOS yayın hazırlığı

| Kontrol | Sonuç | Bulgular / kanıt |
|---|---|---|
| Runner Bundle ID | PASS | Debug/Profile/Release: `com.oynika.app`; RunnerTests ayrı test kimliği. |
| iPhone/iPad | PASS | `TARGETED_DEVICE_FAMILY = "1,2"`. iPad için portrait/upside-down/landscape yönleri mevcut. `UIRequiresFullScreen` ile multitasking zorlanmamış. |
| Minimum iOS | PASS | Podfile, Runner proje hedefleri ve AppFrameworkInfo.plist 15.0 ile tutarlı. |
| ATT açıklaması | PASS | Info.plist `NSUserTrackingUsageDescription` içeriyor; `tr.lproj/InfoPlist.strings` ve `en.lproj/InfoPlist.strings` sağlanan tam metinleri içeriyor. |
| ATT framework / kaynak bağlantıları | PASS | AppTrackingTransparency import ve Frameworks build phase bağlantısı var; iki dil resource variant olarak bağlı. |
| Native derleme / metinlerin pakete alınması | MANUAL CHECK REQUIRED | Windows'ta Swift/Xcode derlemesi ve `.app` resource incelemesi yapılamadı. `knownRegions` içinde tekrarlanan `tr` kaydı var; düşük riskli proje temizliği konusu, bu görevde değiştirilmedi. |
| UMP → ATT → reklam sırası | PASS | Kod ve regresyon testleri gereken form tamamlanması + UMP uygunluğu + ATT authorized koşulunu arıyor. Ayrı ikinci ATT request çağrısı yok. |
| ATT olmadan ilk initialize / preload | PASS | `GoogleAdsBackend.canRequestAds`, `privacyRevision` ve `AdsService` kapıları; authorized olmayan kullanıcıda SDK ilk başlangıcı ve yeni reklam yükleme/gösterim isteği engelleniyor. |
| GADDelayAppMeasurementInit | PASS | Info.plist değeri **true**. Bu ayar tek başına tüm üçüncü taraf telemetrisinin durduğunu kanıtlamaz. |
| Publisher First-Party ID | PASS | iOS'ta `setSameAppKeyEnabled(false)` tamamlanmadan initialize yok; ayar hatasında reklam başlangıcı kapalı kalıyor. Android değiştirilmemiş. |
| İzin değişince eski reklam | PASS | Revizyon değişimi, gerçek background/resume ve gizlilik formu sırasında cache/generation kontrolleri eski reklamı geçersiz kılıyor; gösterim öncesi tekrar doğrulama var. |
| Başlatılmış SDK'nın sonraki davranışı | MANUAL CHECK REQUIRED | İzin geri alındığında SDK uygulamadan unload edilmez; yeni istekler engellenir. SDK'nın kendi tüm ağ/ölçüm faaliyetleri native cihaz/ağ/Google belgeleriyle ayrıca incelenmeli. |
| Üretim seçimi / debug geography | PASS | Varsayılan release üretim birimi; QA/test false; EEA debug zorlaması release'te etkisiz. CI'ın dışarıdan override vermemesi ayrıca kontrol edilmeli. |
| SKAdNetwork | PASS | Info.plist 50 giriş içeriyor, Google `cstr6suwn9.skadnetwork` mevcut. |
| Tüm buyer/partner SKAdNetwork kapsamı | MANUAL CHECK REQUIRED | AdMob panelindeki fiilî iş ortakları ve son Google listesi ile arşiv karşılaştırılmalı. Eksik bir buyer kimliği bütün reklamları otomatik kapatan bir durum değildir. |
| Ben Kimim? yönleri | PASS | Merkezi orientation lease; oyunda landscape, çıkışta telefon portrait/tablet OS varsayılanı geri yükleniyor. OS reddederse Hazırım dokunmatik fallback'i var. Oturum/rotasyon testleri başarılı. |
| iPad multitasking / native sensörler | MANUAL CHECK REQUIRED | iPad windowing, landscapeLeft/Right ve gerçek iPhone sensörü bu HEAD ile cihazda doğrulanmadı. Eski Build 6 testi yeni kaynak için yeterli değil. |
| Export compliance plist anahtarı | MANUAL CHECK REQUIRED | `ITSAppUsesNonExemptEncryption` **yok**. Önceki ASC No cevabı yeni paketin içine gömülü bir değer değildir. Özel kriptoya ilişkin kaynak bulgusu yok; SDK binary ve yeni export yanıtı nihai arşivde doğrulanmalı. Yokluk tek başına zorunlu ret değildir. |

### İzin karar matrisi

| Durum | Bu sürümün kod davranışı | Sonuç |
|---|---|---|
| UMP henüz bitmedi / iOS update-form hatası | İlk SDK başlangıcı ve reklam isteği yok; oyunlar açılır | PASS |
| ATT denied / restricted / notDetermined / durum okunamıyor | Reklam yok; oyunlar ücretsiz ve kullanılabilir | PASS |
| ATT authorized, UMP `canRequestAds=false` | Reklam yok | PASS |
| ATT authorized, UMP form tamamlandı ve `canRequestAds=true` | SDK başlatılabilir; normal `AdRequest()`; bölgesel TCF/GPP sinyalleri Google tarafından uygulanır | PASS |
| Bölgesel kişiselleştirme tercihleri izin vermiyor | ATT tek başına kişiselleştirmeye yetmez; SDK uygun NPA/limited/no-fill modunu belirler | MANUAL CHECK REQUIRED — gerçek mesaj/sinyal testleri |
| Kullanıcı sonradan izni değiştiriyor | Eski reklam dispose edilir; uygunluk yeniden değerlendirilir | PASS — otomatik test; native tekrar MANUAL CHECK REQUIRED |
| Android UMP update hatası | Yalnızca SDK geçerli önceki uygunluk bildiriyorsa reklam; aksi halde reklamsız oyun | PASS |

**Eski NPA-only mimarisi artık geçerli değil:** iOS'ta sabit `nonPersonalizedAds: true` kaldırılmıştır. Bu, onaylanan ATT fazının bilinçli değişikliğidir. Yetkili kullanıcı için kişiselleştirme mümkün; `canRequestAds` kişiselleştirme izni olarak yorumlanmıyor. Uygulamanın kendi native kodu IDFA değerini okumaz; ATT durumunu okur. Google SDK'nın yetkili kullanıcıda IDFA işlemesi mümkündür.

Google plugininin native `_init` dalı reklam nesnelerini temizler; SDK `startWithCompletionHandler` çağrısı ayrı `MobileAds#initialize` dalındadır. Bu ayrım kaynakta görüldü. Bununla birlikte plugin registration / framework yüklenmesinin tüm native yan etkileri Windows testiyle kesinleştirilemez.

### Privacy manifest: somut eksik

**FAIL:** `ios/Runner/AppDelegate.swift:30` doğrudan `UserDefaults.standard.dictionaryRepresentation()` kullanıyor. Runner'a ait `PrivacyInfo.xcprivacy` bulunamadı; Xcode projesinde bu dosya için resource bağlantısı da yok. Apple, uygulamanın required-reason API kullanımının manifestte açıklanmasını ister. Bir SDK'nın kendi manifesti uygulamanın yeni native kullanımını kendiliğinden beyan etmiş sayılmaz.

Onay sonrası öneri: Runner manifestine `NSPrivacyAccessedAPICategoryUserDefaults` kullanımını gerçek amaca uygun gerekçeyle eklemek ve target resource'una bağlamak. **CA92.1**, yalnızca uygulamanın kendi preferences erişimi koşulları karşılanıyorsa adaydır; uygulanan erişim kapsamı Apple'ın tam gerekçe tanımıyla kontrol edilmelidir. SDK manifestlerini elle değiştirmeyin. Bu görevde eksik düzeltilmedi.

**MANUAL CHECK REQUIRED:** Mac'te tüm arşivin Xcode Privacy Report'u çıkarılmalı. Windows package cache'inde sensors_plus, package_info_plus, url_launcher_ios ve webview_flutter_wkwebview manifest kaynakları var. Google'ın native Pod manifestleri final framework paketlerinden incelenmeli. `google_mobile_ads` Flutter paketinde bağımsız manifest görülmemesi, native Google framework'ünde manifest bulunmadığı anlamına gelmez.

iOS plugin podspec'i GMA `~> 13.11` istiyor; repoda `ios/Podfile.lock` yok. Önceki IPA için bildirilen **GMA 13.12.0 / UMP 3.1.0**, yeni arşivin kesin sürüm kanıtı değildir. Son `Podfile.lock`, framework sürümleri, SDK imzaları ve orijinal tracking/data declarations Mac'te kaydedilmeli. Device ID Tracking Yes bildirimi yok sayılmamalı.

## Codemagic hazırlığı

| Kontrol | Sonuç | Bulgular |
|---|---|---|
| YAML incelemesi | PASS | `codemagic.yaml` yalnızca bağımsız `ipad-store-screenshots` içeriyor. Production workflow tanımı bu dosyada yok. |
| Production Workflow Editor | MANUAL CHECK REQUIRED | Flutter/Xcode/CocoaPods, signing, ASC publishing ve dış ortam değişkenlerinin güncel panel değerleri bu görevde doğrulanamadı. YAML yorumları panel ayarlarının doğrulandığı anlamına gelmez. |
| Flutter uyumu | PASS | Kaynak/testler sabit 3.38.10 ile geçti. Production Editor aynı sürüme ayarlanmalı. |
| Xcode / CocoaPods native uyumu | MANUAL CHECK REQUIRED | Yeni ATT Swift/resources ve Pod çözümü Mac'te derlenmeli. Screenshot YAML'ında Xcode 26.6, CocoaPods default; production değerleri ayrı. |
| Apple signing / ASC upload | MANUAL CHECK REQUIRED | Distribution sertifikası, provisioning profile, team, bundle ID, API key rolü ve expiration panelden doğrulanmalı. Gizli bilgi repoya yazılmamalı. |
| Production QA/test override yokluğu | MANUAL CHECK REQUIRED | Kaynak varsayılanları güvenli; Editor scripts/Build arguments, `DART_DEFINES` ve ortamda QA/test flag bulunmaması ayrıca doğrulanmalı. |
| Build number çakışması | MANUAL CHECK REQUIRED | Editor otomatik numarası veya script override'ı +7'yi değiştirebilir. ASC/Play son numara ve gerçek artifact birlikte kontrol edilmeli. |
| Screenshot VNC/artifacts altyapısı | PASS | mac_mini_m2, en çok 35 dakika; 15 dakikalık bounded session; VNC/SSH panel seçimi; PNG/JSON/ZIP artifact yolları; helper **25 testi geçti**. |
| Screenshot cihaz seçimi | PASS | M4/M5/uygun 12.9 Pro fallback; doğal 2064×2752 veya 2048×2732 kabulü; uygun runtime yoksa inventory ile duruyor. |
| Yeni sürüm için screenshot kaynakları | FAIL | Yardımcı hâlâ **`8eba67423fe6d95bd666917f7f71f76bfe0a5c9b`** Build 6 kodunu çıkarıyor. Yeni ATT/responsive ekranlarını kanıtlamak için ayrı onayla pin değişmeli. Eski workflow'un amacı bozulmadı. |
| Bu görevde build / yayın yapılmaması | PASS | Workflow tetiklenmedi, VNC oturumu açılmadı, IPA veya screenshot üretilmedi. |

Screenshot workflow debug simulator build yapar; release ATT/reklam uygunluğunun veya App Store imzasının kanıtı değildir. İndirme bitmeden helper'ın finish kontrolünü kullanmak ve hazır olunca oturumu kapatmak build dakikasını sınırlar. Yeni kaynak pin'i ve gerçek iPad görüntüleri olmadan eski screenshot'ları yeni sürüm doğrulaması diye sunmayın.

## Gizlilik ve ATT kontrolü

| Kontrol | Sonuç | Bulgular |
|---|---|---|
| Yerel Türkçe/İngilizce politika | PASS | `docs/privacy.html:57`, `docs/privacy-en.html:57` ATT + bölgesel izinle kişiselleştirme, izin yokken reklamsızlık, FPF ID kapalı ve eski cache'in bırakılmasını tutarlı açıklıyor. |
| Geliştirici / destek / saklama | PASS | Beril Bölükbaşı; support.berilapps@gmail.com; destek yazışmaları çözümden sonra en çok 6 ay. Bu süre Google reklam verisine uygulanmış gibi yazılmıyor. |
| Yerel CSS/logo/dil yolları | PASS | Göreli referanslar mevcut; TR/EN sayfalar ve destek bağlantıları doğru. |
| Canlı sayfaların erişimi | PASS | TR privacy, EN privacy ve support URL'leri HTTP **200** döndürdü. |
| Canlı politika / yeni kaynak uyumu | FAIL | Canlı TR/EN içerik hâlâ iOS NPA ve uygulama kodunda ATT istemi olmaması açıklamasını taşıyor. Yerel güncel ATT politikaları henüz yayımlanmamış. HTTP 200 içerik uyumunu kanıtlamaz. |
| GitHub Pages | PASS | Canlı API: status built, legacy publishing, source main `/docs`, hedef https://berilblks.github.io/Oynika/ . Ayarlar değiştirilmedi. |
| Uygulamadaki giriş noktaları | PASS | Merkezi privacy TR/EN URL'leri, gerçek destek mailto, UMP required olduğunda gizlilik seçenekleri; ATT değişikliği sistem Ayarlar'ından. |
| Apple 5.1.2(i) kaynak düzeltmesi | PASS | ATT açıklaması/framework/yerelleştirme, UMP'nin tek prompt akışı ve authorized reklam kapıları mevcut. Kullanıcıyı izin vermeye zorlayan ücret/oyun engeli yok. |
| Ret düzeltmesinin gerçek build'de doğrulanması | MANUAL CHECK REQUIRED | Yeni iOS binary henüz yok. Build 6 eski ret sürümüdür; kaynak onayı Apple cihaz testi veya yeni review onayı değildir. |
| Review Notes taslağı | PASS | `docs/ios_att_rejection_fix.md` İngilizce taslak doğru koşulları ve bölgesel farklılığı açıklıyor. Gönderim öncesi gerçek yeni build/cihaz/test bilgisiyle tamamlanmalı. |

Canlı adresler:

- Türkçe: https://berilblks.github.io/Oynika/privacy.html
- İngilizce: https://berilblks.github.io/Oynika/privacy-en.html
- Destek: https://berilblks.github.io/Oynika/support.html

### App Privacy çalışma tablosu

**MANUAL CHECK REQUIRED — formun tamamına kesin onay değildir.** Hesap bulunmaması Linked to User için otomatik No gerekçesi değildir; cihaz kimliğiyle ilişkilendirme de önemlidir. Onaylı kullanıcılardaki SDK/iş ortağı davranışları da uygulamanın beyanına dahildir. ATT verilmesi GDPR tercihinin yerini almaz. SDK'nın Device ID Tracking Yes bildirimi korunmalıdır.

| Veri türü | Kullanım amacı taslağı | Linked to User | Tracking | Kanıt ve açık kalan nokta |
|---|---|---|---|---|
| Coarse Location | Third-Party Advertising; Analytics kullanılıyorsa ayrıca | **MANUAL CHECK REQUIRED** — kimlikle eşleniyorsa Yes | **MANUAL CHECK REQUIRED** — hedefleme/çapraz uygulama ölçümünde kullanılıyorsa Yes | Google IP kaynaklı yaklaşık konumu açıklıyor. Konum izni olmaması IP konumunu ortadan kaldırmaz. Gerçek Google/ATP ilişkilendirme ve kullanım kapsamı doğrulanmalı. |
| Device ID | Third-Party Advertising, Analytics | **Yes önerisi** | **Yes önerisi** | Yeni authorized kişiselleştirme yolu, reklam tanımlayıcıları ve bildirilen GMA Tracking Yes beyanı birlikte değerlendirilir. Final framework manifestini teyit edin; FPF ID'nin kapalı olması IDFA/diğer kimlikleri kaldırmaz. |
| Product Interaction | Third-Party Advertising, Analytics | **MANUAL CHECK REQUIRED** — kimlik bağlantısı doğrulanmalı | **MANUAL CHECK REQUIRED** — çapraz uygulama kullanımına bağlı | Google etkileşim verisi bildiriyor; uygulamanın kendi bağımsız analytics SDK'sı bulunmaması AdMob verisini dışlamaz. |
| Advertising Data | Third-Party Advertising, Analytics | **MANUAL CHECK REQUIRED** — reklam kimliğine bağlıysa Yes | **MANUAL CHECK REQUIRED** — kişiselleştirme/çapraz uygulama ölçümünde Yes | Reklam görüntüleme/etkileşim kapsamı açıklanıyor; hangi partnerin nasıl bağladığı panel ve SDK beyanıyla netleştirilmeli. |
| Crash Data | Analytics; Third-Party Advertising kullanımı varsa ayrıca | **No yalnızca** kimlikle ilişkilendirilmeyen SDK logları için | **No yalnızca** tracking amacıyla birleştirme olmadığı doğrulanırsa | Google non-user-related crash logs diyor; tüm iş ortakları için aynı sonucu otomatik çıkarmayın. Mevcut formun kesin No onayı verilmedi. |
| Performance Data | Analytics, Third-Party Advertising | **Yes önerisi** | **MANUAL CHECK REQUIRED** — paylaşım tek başına tracking kanıtı değil | Google user-associated performance data açıklıyor. Çapraz şirket hedefleme/ölçüm bağı ayrıca doğrulanmalı. |

Bu tablo Google'ın genel SDK açıklaması ile uygulamada gözlenen çağrıları ayırır; final arşivin tüm verilerini paket yakalamasıyla ölçtüğümüz iddia edilmez. AdMob'da bildirilen 199 partnerin güncel listesi, GDPR/ABD mesajları, partner/vendor amaçları ve mediation/bidding ayarları panelden alınmalı. Kaynakta ayrı mediation adapter bulunmaması sunucu tarafındaki partnerleri dışlamaz. Belirsiz sütunlarda koşulsuz No işaretlemek yerine native Privacy Report ve partner açıklamalarıyla sonuç kesinleştirilmeli.

### Apple yeniden inceleme notları

Mevcut İngilizce taslağın ana mesajı korunmalı: UMP gerekli bölgesel mesajları ve koşullar uygunsa IDFA açıklaması/sistem ATT istemini yönetir; uygulama ikinci bir ATT isteği yapmaz. iOS reklam başlangıcı ve istekler form tamamlanması, UMP uygunluğu ve ATT yetkisine bağlıdır; izin vermeyen kullanıcı dört oyunu reklamsız oynar.

**MANUAL CHECK REQUIRED:** Test edilmiş yeni build numarası, gerçek iPhone/iOS sürümü, allow/deny sonucu ve gerekiyorsa ekran kaydı eklenmeden taslak final review kanıtı sayılmamalı. GDPR formunun AEA dışında görünmemesi ve ATT'nin önceden yanıtlanmış cihazda yeniden açılmaması normal olabilir. Reviewer'a ilk kurulum, sistem takip isteği açık olması, bölge koşulu ve Ayarlar'daki tercih yolu anlatılmalı. Production'a debug geography veya consent reset konmamalı.

## Test sonuçları

| Kontrol | Sonuç | Bu denetimdeki çıktı |
|---|---|---|
| `fvm flutter analyze --no-pub` | PASS | No issues found, 40 saniye |
| Genel test paketi, matris hariç | PASS | **585/585**, yaklaşık 1 dk 39 sn |
| ATT/reklam seçili regresyonları | PASS | **77/77**, yaklaşık 9 sn; genel 585'in alt kümesi, toplam sayıya yeniden eklenmez |
| Responsive matris | PASS | **40 ekran testi, 5.904/5.904 ölçüm**, 0 hata |
| Faz C baseline karşılaştırması | PASS | 5.904 aynı anahtar; 0 eksik, 0 ek, 0 yeni başarısız, 0 mevcut başarısız, 0 issue-kind değişimi |
| Screenshot helper Python testleri | PASS | **25/25** |
| `git diff --check` | PASS | Hata yok; mevcut Gradle LF/CRLF uyarısı ayrı |
| Yeni native iOS/Android release build | MANUAL CHECK REQUIRED | Görev sınırı gereği yapılmadı |
| Bu HEAD'in fiziksel Android/iPhone/iPad testi | MANUAL CHECK REQUIRED | Bu denetimde cihaz testi yapılmadı; geçmiş sürüm testleri yeni binary yerine geçmez |

585 genel + 40 matris ekran testi = **625 Flutter testi**; 5.904 sayısı ayrı ölçüm kombinasyonudur. 77 regresyon ve 25 Python testini bu sayıya ekleyerek şişirmeyin. Senaryo, beklenti veya test kaynağı değiştirilmedi; skip eklenmedi. Matris bellek kullanımını sınırlamak için aynı dosyanın 6/12/12/10 ekranlık gruplarıyla çalıştırıldı.

Matris: 320×568, 360×800, 390×844, 430×932, 600×960, 800×1280, 1280×800, 1024×1366, 1366×1024 ve ilgili telefon yatayları; 1.0/1.3/1.5/2.0 yazı ölçekleri; açık/koyu tema, platform, SafeArea/çentik/klavye senaryoları. Nunito fontu yüklenir; geometri, kırpılma, hit-test ve erişilebilir aksiyon ölçümleri korunur. Bu, her OEM cihazında görsel kusursuzluk garantisi değildir. Faz C'nin uzun içerikte kart içi kaydırma erişilebilirlik davranışı korunur.

Kanıt dosyaları (yerel, Git dışı):

- `build/readiness7_analyze.log`
- `build/readiness7_general.log`
- `build/readiness7_att.log`
- `build/readiness7_matrix_0.log` … `readiness7_matrix_3.log`
- `build/readiness7_responsive/summary.json`, `comparison.json`, `combinations.csv`, `screen_summary.md`
- `build/readiness7_screenshot_tests.log`

## Yayını engelleyen sorunlar

| Öncelik | Durum | İşlem — bu görevde uygulanmadı |
|---|---|---|
| P0 Android | FAIL | Debug signing içeren HEAD yerine onaylı upload signing farkını güvenceye alın. |
| P0 iOS | FAIL | Runner required-reason UserDefaults manifest beyanını tamamlayın ve native archive'da doğrulayın. |
| P0 dağıtım | FAIL | Yeni checkpoint'ler GitHub'da yok. Onaylı son kaynakları yayın branch'ine göndermeden CI yeni sürümü oluşturamaz. |
| P0 politika | FAIL | Yeni ATT politikalarını Pages'e yayımlayıp canlı içerik uyumunu doğrulayın. |
| P0 binary numarası | MANUAL CHECK REQUIRED | Mağazalarda en yüksek kullanılan build'i doğrulayın, ardından uygun yeni numarayı onayla artırın. Mevcut +6'yı yeniden yüklemeyin. |
| P0 native/izin | MANUAL CHECK REQUIRED | Yeni iOS build'de gerçek ATT/UMP allow-deny, revoke ve çevrimdışı senaryolarını tamamlayın. |
| P0 beyan/signing | MANUAL CHECK REQUIRED | ASC App Privacy, Play Data Safety, upload sertifikası ve CI production ayarlarını doğrulayın. |
| P1 görüntüler | FAIL | Yeni UI için screenshot workflow eski kaynak pin'ini kullanıyor; güncel iPad görüntüleri için ayrı onaylı düzenleme gerekli. |

## Yayın öncesi zorunlu manuel kontroller

1. **MANUAL CHECK REQUIRED:** Play App bundle explorer / kapalı test upload geçmişi ve ASC tüm build geçmişinden numara 7'nin kullanılabilirliğini doğrulayın.
2. **MANUAL CHECK REQUIRED:** Play App integrity'deki upload sertifikasını mevcut anahtarla karşılaştırın; Play app-signing sertifikası ayrı olabilir. Anahtarı değiştirmeyin.
3. **MANUAL CHECK REQUIRED:** Codemagic production Editor'da doğru branch/commit, Flutter 3.38.10, uygun Xcode 26 sürümü, profile/team ve publishing hedefini kontrol edin. QA/test/device/EEA/reset override'larını production'dan çıkarılmış olarak doğrulayın; bu görevde ayarlar değiştirilmedi.
4. **MANUAL CHECK REQUIRED:** Mac'te Pod çözümü, InfoPlist.strings, framework, privacy manifests ve uygulama manifestinin arşive girdiğini doğrulayın; Xcode Privacy Report çıkarın.
5. **MANUAL CHECK REQUIRED:** AdMob GDPR/IDFA mesajlarının doğru iOS App ID'ye bağlı ve yayımlanmış olduğunu; partner/mediation/bidding kapsamını kontrol edin. Gerekli kullanıcı izinleri olmadan tracking yapılamayacağını panel ve SDK davranışıyla doğrulayın.
6. **MANUAL CHECK REQUIRED:** Yeni binary'de gerçek iPhone/iPad ve fiziksel Android telefon/tablet testlerini bitirin. Widget testleri native ATT penceresini veya fiziksel sensörü test etmez.
7. **MANUAL CHECK REQUIRED:** Son arşivin SDK sürümleriyle ASC App Privacy / Play Data Safety cevaplarını gözden geçirin; belirsiz alanları tahminle No yapmayın.
8. **MANUAL CHECK REQUIRED:** Güncel TR/EN Pages metni, destek URL'si, mağaza gizlilik/destek bağlantıları ve güncel screenshot'ları doğrulayın.

## Android AAB oluşturma adımları — yalnızca sonraki onaydan sonra

**MANUAL CHECK REQUIRED:** Önce yukarıdaki signing ve sürüm kapıları çözülmeli. Bu komutlar bu görevde çalıştırılmadı.

1. Gerekli kaynak/signing farklarını seçerek onaylı commit hazırlayın; gerçek key.properties, keystore ve `.vs/` eklemeyin. Yerel ilgisiz çalışmayı koruyun.
2. Numara 7 uygunsa sürümü onayla `1.0.0+7` yapın; Flutter analyze/test/diff kontrolünü tekrar gerçekleştirin.
3. Normal production build'de QA/test/EEA flag vermeden:

```powershell
fvm flutter build appbundle --release --build-name=1.0.0 --build-number=7
```

4. Yeni `build/app/outputs/bundle/release/app-release.aab` için bundletool ile paket/version/min-target SDK ve birleşmiş izinleri, jarsigner/keytool ile imzayı kontrol edin. Debug sertifikası olmamalı.
5. Dependency graph, ELF segmentleri, bundle/APK zip hizalaması ve mümkünse 16 KB emulator/device testi yapın. Eski AAB'nin hizalamasını yeni pakete mal etmeyin.
6. Artifact SHA-256, kaynak commit ve kullanılan build argümanlarını kayıt altına alın; şifre/anahtar içeriği kaydetmeyin.

## iOS IPA oluşturma adımları — yalnızca sonraki onaydan sonra

**MANUAL CHECK REQUIRED:** Windows'ta iOS build yapılmadı. Mac/Codemagic için önerilen sıra:

1. Onaylı manifest/signing/sürüm/politika işlemlerinden sonra doğru commit'i GitHub'a gönderin; screenshot workflow'u production için kullanmayın.
2. Production Workflow Editor'da Flutter 3.38.10, uygun Xcode 26 ve doğru signing/export profilini doğrulayın. Özel anahtar/ASC secret'larını yalnızca güvenli CI alanlarında tutun.
3. Paketleri lockfile'a uygun çözün, CocoaPods çalıştırın; son `Podfile.lock` / GMA / UMP sürümünü kaydedin. Yeni native kodun build ve resource hatası olmadığını doğrulayın.
4. Örnek release komutu; export plist yolu CI'nın kendi dosyasıdır:

```sh
flutter build ipa --release --build-name=1.0.0 --build-number=7 --export-options-plist=/Users/builder/export_options.plist
```

5. `OYNIKA_ADS_QA`, `OYNIKA_ADS_TEST_MODE`, debug geography veya consent reset kullanmayın. Ortamdan enjekte edilen define'ları da kontrol edin.
6. `.app` içinde gerçek Info.plist 1.0.0/7, bundle ID, DelayAppMeasurement, iki dil ATT metni, imza/entitlements ve tüm manifestleri doğrulayın. Privacy Report'u App Privacy ile karşılaştırın.
7. Export compliance için doğrulanmış muaf kullanım varsa ASC'de No yanıtını teyit edin; plist anahtarı olmamasını “şifreleme kullanılmıyor” diye yorumlamayın.
8. Ayrı upload onayı olmadan App Store Connect'e gönderim yapmayın. Bu denetimde yeni build veya upload yoktur.

## Google Play kapalı test güncelleme planı

**MANUAL CHECK REQUIRED:** İmzalı yeni AAB'yi önce mevcut kapalı test kanalında hazırlayın; package aynı, versionCode daha yüksek olmalı. Console'un upload key, target SDK, 16 KB, Ads ID ve Data Safety uyarılarını inceleyin. Mevcut mağaza uygulamasını kaldırmadan Play üzerinden güncelleyin; ayarlar/veri, dört oyun, tablet döndürme, küçük ekran/büyük yazı ve ortak 90 saniyelik reklam aralığını kontrol edin. İzin reddi/çevrimdışı durumda oyunların çalışmasını doğrulayın. Gerçek reklamlara test tıklaması yapmayın; reklam davranışı testini test cihazı/resmî test birimli ayrı QA artifactiyle yapın. Açık test/production rollout bu planın parçası olarak otomatik başlatılmamalı.

## TestFlight doğrulama planı

**MANUAL CHECK REQUIRED:** Yeni build'de ilk kurulum ve yeniden açılışı ayrı test edin. Takip istemleri sistemde açıkken ATT authorized/denied; kısıtlı hesap; notDetermined; AEA GDPR kabul/ret/özel vendor tercihleri; AEA dışı; çevrimdışı/update hatası; UMP privacy options; sistem Ayarlar'ından ATT geri alma senaryolarını tamamlayın. Önceden yanıtlanmış cihazda ATT'nin yeniden çıkmasını beklemeyin. İzinsiz ilk initialize/preload yokluğunu QA tanılama veya güvenli native kayıtlarla doğrulayın; production'a test reset/geography koymayın.

Reklam yüklüyken izin geri alıp dönme: eski reklam gösterilmemeli. İki tam ekran arasında en az 90 saniye, tur başına tek fırsat, erken çıkışta reklam yok, yüklenmezse kesintisiz navigasyon ve dört oyunun reklamsız kullanılabilirliği doğrulanmalı. iPhone landscapeLeft/Right, Ben Kimim? sensörleri, iPad portrait/landscape/multitasking ve büyük yazı da bu HEAD'in gerçek binary'sinde test edilmeli.

## Apple yeniden inceleme planı

**MANUAL CHECK REQUIRED:** Kaynak/politika/manifest düzeltmeleri ve native testlerden sonra yeni build'i seçin; eski Build 6'yı tekrar göndermeyin. App Privacy formunu fiilî SDK/partner davranışına göre tamamlayın, ATT tracking kapsamını açıkça belirtin. `docs/ios_att_rejection_fix.md` Review Notes taslağını test edilen build ve cihazla güncelleyin; UMP bölge koşulları, tek sistem ATT istemi ve reddeden kullanıcı için reklamsız oyun yolunu açıklayın. Gerçek ekran kaydı gerekiyorsa yeni fiziksel cihaz kaydı ekleyin. Güncel iPad screenshot'larını doğrulayın. Sonrasında ayrı kullanıcı onayıyla yeniden review gönderimi yapılabilir.

## Resmî dayanaklar

Kaynaklar 9 Aralık 2026 denetiminde kontrol edildi; mağaza/panelin son kararı ve gerçek artifact incelemesi yerine geçmez.

- [Google Flutter UMP / IDFA ve ATT](https://developers.google.com/admob/flutter/privacy/idfa)
- [Google Flutter UMP akışı](https://developers.google.com/admob/flutter/privacy)
- [Google TCF sinyalleri](https://support.google.com/admob/answer/9760862?hl=en)
- [Google iOS SDK veri açıklaması](https://developers.google.com/admob/ios/privacy/data-disclosure)
- [Apple privacy / tracking ve ATT](https://developer.apple.com/app-store/user-privacy-and-data-use/)
- [Apple App Privacy](https://developer.apple.com/app-store/app-privacy-details/)
- [Apple UserDefaults — manifest gereği](https://developer.apple.com/documentation/foundation/userdefaults)
- [Apple TN3183 — required-reason API manifest girişleri](https://developer.apple.com/documentation/technotes/tn3183-adding-required-reason-api-entries-to-your-privacy-manifest)
- [Google Play target API gereksinimi](https://developer.android.com/google/play/requirements/target-sdk)
- [Android 16 KB sayfa boyutu uyumluluğu](https://developer.android.com/guide/practices/page-sizes)
- [Codemagic Flutter build](https://docs.codemagic.io/yaml-quick-start/building-a-flutter-app/)
- [Codemagic iOS signing](https://docs.codemagic.io/flutter-code-signing/ios-code-signing/)

**Son durum:** Denetim ve raporlama tamamlandı. Düzeltme, sürüm artırımı, commit/push, AAB/IPA, Codemagic ve mağaza işlemleri için kullanıcı onayı bekleniyor.
