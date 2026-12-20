# Faz 3 — Güvenli iOS reklam politikası

## Kapsam ve sonuç

Başlangıç HEAD: cb40aa71bdc31065be987625ac4710db79ac501a. Mevcut yerel raporlar, .vs/ ve store_assets/ korundu.

Güvenli uygulanabilen kısım tamamlandı: merkezi iOS politika kararı, QA görünürlüğü ve SDK başlangıcından hemen önce yeniden izin kontrolü.

**ATT denied/restricted reklamları etkinleştirilmedi.** verifiedNonTracking yalnız gelecekte doğrulanmış uygulama için ayrılmış bir moddur; mevcut evaluator bu modu hiçbir durumda üretmez. Runtime flag veya test-mode ile bu güvenlik kararı aşılamaz. Bu çalışma reddeden kullanıcılara reklam sunumunun tamamlandığı veya Apple uygunluğunun garanti edildiği iddiasını taşımaz.

## Arşiv kanıtı

C:/Users/beril/Downloads/Oynika (2).ipa salt okunur incelendi:

- Runner Info.plist: com.oynika.app, 1.0.0, build 7.
- GADDelayAppMeasurementInit true; NSUserTrackingUsageDescription mevcut.
- GoogleMobileAdsResources.bundle/Info.plist: 13.13.0.
- UserMessagingPlatformResources.bundle/Info.plist: 3.1.0.
- GMA manifestinde Device ID Linked=true, Tracking=true.
- UMP manifestinde Coarse Location, Performance Data, Product Interaction için Linked=false, Tracking=false; amaç App Functionality.
- Runner manifestinde UserDefaults CA92.1 mevcut.
- Frameworks envanterinde App, Flutter, package_info_plus, sensors_plus, url_launcher_ios, webview_flutter_wkwebview var; ayrı üçüncü taraf reklam framework'ü görünmedi. Bu, statik linklenmiş kodun veya AdMob ağ alıcılarının yokluğunu kanıtlamaz.

Flutter google_mobile_ads 9.2.0 kaynak/lock üzerinden doğrulandı. IPA içinden kaynak commit bağımsız doğrulanmadı; cb40aa7 ilişkisi kullanıcının Codemagic kaydına dayanıyor. Uygulama ile SDK manifestlerinin bulunması denied yolunun runtime veri davranışının testi değildir.

AdMob panel bulguları (198/355 ortak, 407 alıcı, PLA açık, IP paylaşımı/TCF special feature 2 kapalı, mediation grubu yok, hazır uygulama) kullanıcı tarafından sağlandı; bu oturumda panel açılıp yeniden doğrulanmadı. Hiçbir panel ayarı değiştirilmedi.

## Teknik kararlar

| Politika | Şimdiki uygulama |
| --- | --- |
| consented | Tamamlanmış UMP + geçerli authorized revision; önceki istek davranışı korunur. canRequestAds ayrıca zorunludur. |
| verifiedNonTracking | Tanımlı fakat etkin değil. Belgeler ve mevcut panel bilgileri bütün alıcıların denied/restricted veri kullanımını tek başına kesinleştirmiyor. |
| disabled | Denied/restricted, bilinmeyen/geçersiz snapshot veya tamamlanmamış rıza. Yeni initialization/load/show uygunluğu verilmez. |

Google ATT reddinde IDFA olmadan reklam isteğini destekler. Bu, bütün SDK/alıcı veri kullanımının tracking içermediğinin kanıtı değildir. NPA cookie/kimlik ile frekans ve toplu raporlama kullanımını bütünüyle kapatmaz. PLA sahte trafik önleme depolaması kullanabilir.

- https://developers.google.com/admob/flutter/privacy/idfa
- https://developers.google.com/admob/ios/privacy/ad-serving-modes
- https://developer.apple.com/support/user-privacy-and-data-use/

FPF ID false ayarı korunur. NPA veya PPT eklenerek doğrulanmış güvenli mod varmış izlenimi oluşturulmadı; kapalı moda zaten reklam isteği çıkmıyor. PPT/PLA için hesap genelinde değişiklik yapılmadı. Android'in başlangıç/istek dalı korunur.

Yeni initialization kontrolü, FPF ID opt-out veya debug konfigürasyonu beklenirken izin kaldırılırsa SDK start çağrısını engeller. Başarılı initialize future'ının memoize edilmesi korunur. Mevcut service generation/revision kontrolleri cache'i ve geç callback'leri eski izinle kullanmayı engellemeye devam eder; bunlar ilgili regresyon testlerinde doğrulandı.

Başlamış SDK'nın bütün telemetry/ağ işlemlerini durdurma veya native SDK'yı unload etme garantisi yoktur. Bu değişiklik böyle bir garanti vermez. Aktif reklam, native lifecycle ve izin iptali fiziksel iOS testine ihtiyaç duyar.

## Dosyalar

- lib/core/ads/ios_ad_policy.dart — yeni politika modeli/evaluator.
- lib/core/ads/google_ads_backend.dart — evaluator entegrasyonu, başlangıç öncesi son izin kontrolü.
- lib/core/ads/ads_diagnostics.dart — QA içinde politika ve güvenli neden alanı.
- test/ios_ad_policy_test.dart — eksik rıza, hatalı snapshot, revoke ve güvenli kapama.
- test/google_ads_initialization_test.dart — bekleyen konfigürasyon sırasında revoke ve güvenli retry.
- docs/ios_ads_policy_phase3.md — bu rapor.

Oyun/tur fırsatları, ortak servis, 90 saniye aralığı, kimlikler, Android yapılandırması, UI, kartlar, sürüm ve privacy HTML dosyaları değiştirilmedi.

## Doğrulama

İlgili test komutu:

`fvm flutter test --concurrency=1 test/ios_ad_policy_test.dart test/google_ads_initialization_test.dart test/ios_att_backend_test.dart test/ios_att_consent_test.dart test/round_ads_test.dart test/admob_phase2_test.dart`

Sonuç: **87 test başarılı**. Yeni eklenen test sayısı 10. Mevcut testler silinmedi veya gevşetilmedi. Kapsam: Android fallback/konfigürasyon, iOS UMP/ATT, init retry, cache/revoke/late callback, dört oyunun tur geçişleri, 90 saniye, QA/test kimlikleri ve navigasyon.

`fvm flutter analyze`: **No issues found**. Native iOS derleme, cihaz ağ/depolama ölçümü veya yeni mağaza testi yapılmadı. Bütün genel/responsive matris tekrar çalıştırılmış gibi sunulmadı.

## Açık işler

Denied/restricted reklam modunu açmadan önce gerçek 13.13.0/3.1.0 runtime davranışı, IDFV/diğer tanımlayıcılar, telemetry, alıcıların amaçları ve revoke geçişi için yeterli kanıt gerekir. Resmî belgelerin desteklediği kontroller sürüme uygun uygulanmalı; kanıt yetersiz kalan yol disabled kalmalı. Özel destek yanıtı tek zorunlu yöntem değildir; fakat NPA/IDFA yokluğu yeterli kanıt değildir.

Fiziksel iPhone/iPad, Türkiye/Avrupa, temiz kurulum/güncelleme, GDPR kabul/ret/özel tercihler, ATT deny/restricted ve sonradan iptal testleri bekliyor. SDK manifestleri elle değiştirilmedi. Reklamsız politika korunduğundan mevcut gizlilik politikalarına yeni ve doğrulanmamış reklam vaadi eklenmedi.

Commit, push, build, sürüm artırımı, Codemagic veya mağaza gönderimi yapılmadı.
