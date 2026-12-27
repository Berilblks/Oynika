# Oynika 1.0.1 (9) production kaynak aktarımı

## Kaynak ve kapsam

Kullanıcının bildirdiği başarılı Codemagic production build:
- Build ID: `6b30efc32ec2fb6a1d45e16a`, Default Workflow, status finished.
- Kaynak: `e2c28ace9c4da9370a90b86880ed6293e39e940f`, `qa/ios-denied-ads`.
- App Store Connect durumu kullanıcı tarafından Ready to Submit olarak bildirildi.
- Main başlangıcı: `cb40aa71bdc31065be987625ac4710db79ac501a`.

Tam dal merge'i yapılmadı. Normal Release için gereken production politika,
backend ve native NPA kontrolleri seçilerek aktarıldı. QA dalındaki Release-iosAdsQa
scheme/xcconfig/plist, Xcode proje ekleri, Podfile ekleri, QA workflow'ları,
upload/diagnostic/SDK keşif helper'ları, fixture'lar, QA'ya özel testler ve
Ad Inspector eklemeleri Main'e taşınmadı. Main'de önceden bulunan QA tanılama
özelliği değiştirilmedi. Yanlışlıkla QA işaretleriyle çalıştırılan bir artifact'ın
production reklama düşmesini önleyen kapalı davranış kontrolleri korundu;
bunlar QA reklam yolunu veya QA dağıtım yapılandırmasını etkinleştirmez.

## Production davranışı ve Build 9 eşleşmesi

- Normal iOS Release: authorized kullanıcının mevcut UMP/SDK reklam seçimi korunur.
- Denied/restricted: bölgesel izin akışı tamamlanır, canRequestAds true olur ve
  native kontroller başarılı olursa NPA istenir. PPT disabled, First-Party ID
  opt-out ve otomatik coarse location collection kapalıdır.
- NotDetermined/unknown/geçersiz snapshot ve eksik rıza süreci reklamı engeller.
- İzin/revision değişiklikleri eski reklamı ve geç callback'leri geçersiz kılar.
- Oturum içinde NPA'ya geçildikten sonra authorized olsa da konservatif NPA
  oturum sonuna kadar korunur; yeni süreçte izinler yeniden değerlendirilir.
- Native configureProductionNpa bloğu, Dart _applyProductionPrivacy metodu ve
  placement/show callback sınıfları Build 9 kaynaklarıyla birebir karşılaştırıldı.
- QA seçenekleri kapalıyken politika sonuçları kaynak commit'indeki politika ile
  80 rıza/ATT/oturum/gate kombinasyonunda karşılaştırıldı.
- Reklam birimleri, ATT snapshot köprüsü, Info.plist, Runner privacy manifesti
  ve pubspec.lock Build 9 kaynaklarıyla aynıdır. Ortak AdsService'deki tek QA
  dalı farkı Ad Inspector uzantısıdır; production sayaç/90 saniye/yükleme/gösterim
  ve navigasyon kodu Main'de değiştirilmedi.
- Android, oyunlar, asset/kart havuzları ve signing yapılandırması değiştirilmedi.
- Bu, normal Release davranışının kaynak düzeyi karşılaştırmasıdır. Main ağacı
  QA araçları çıkarıldığı için Build 9 commit ağacının birebir kopyası değildir.
  Kaynak karşılaştırması IPA binary eşitliği veya üçüncü taraf veri işlemesinin
  tümü için takip yapılmadığı garantisi değildir.

## Sürüm

pubspec.yaml: `1.0.1+9`. Android versionName/versionCode Flutter'dan; iOS
CFBundleShortVersionString/CFBundleVersion FLUTTER_BUILD_NAME/NUMBER'dan alınır.
Yeni AAB/IPA veya Codemagic build oluşturulmadı. Android mağaza sürümüne
herhangi bir yükleme yapılmadı.

## Aktarılan dosyalar

- lib/core/ads/ios_ad_policy.dart
- lib/core/ads/google_ads_backend.dart
- ios/Runner/AppDelegate.swift
- docs/privacy.html
- docs/privacy-en.html
- pubspec.yaml
- test/google_ads_initialization_test.dart
- test/ios_ad_policy_test.dart
- test/ios_production_npa_test.dart
- docs/production_release_101_build9.md

## Doğrulama

- Flutter analyze: PASS (no issues).
- Genel Flutter testi: PASS, 656 test; mevcut testler silinmedi/atlatılmadı.
- Odaklı production NPA/politika/SDK başlangıç regresyonları: PASS, 35 test.
- Responsive matris: PASS, 5.904 / 5.904 kombinasyon, 0 hata.
- Build 9 politika eşleşmesi: PASS, 80 kombinasyon (geçici test build/ altında).
- Mevcut Main Python/static güvenlik testleri: PASS, 36 test.
- Yerel HTML kontrolleri: PASS; CSS/logo/dil yolları ve gerçek destek adresi korundu.
- Git diff --check: PASS.
- Gizli imzalama dosyaları: key.properties ignore edilir, izlenen gerçek
  key.properties/JKS/keystore bulunmadı. Hassas değerler rapora yazılmadı.

## Gizlilik politikası yayını

Türkçe ve İngilizce HTML içerikleri onaylı Build 9 kaynaklarıyla aynıdır.
GitHub API ile Pages kaynağı main /docs olarak doğrulandı. Mevcut CSS, logo,
support sayfası ve bağlantı yolları değiştirilmedi.
Bu rapor commit öncesi hazırlanmıştır. Yeni main commit'inin Pages deployment
ve canlı içerik doğrulaması push sonrasında yapılıp işlem sonu mesajında bildirilir.

- https://berilblks.github.io/Oynika/privacy.html
- https://berilblks.github.io/Oynika/privacy-en.html
- https://berilblks.github.io/Oynika/support.html

## IPA ve native doğrulama sınırı

MANUAL CHECK REQUIRED: Downloads içindeki Oynika IPA'ları 0.1.0 (4), 1.0.0 (6),
1.0.0 (7) ve QA 1.0.1 (8) olarak incelendi. Production 1.0.1 (9) IPA bulunamadı.
Bu dosyalar Build 9 native binary, SDK manifesti veya export kanıtı yapılmadı.
Kullanıcıdan mevcut başarılı production build'in IPA'sı ve mümkünse export
options/build raporu istenmiştir. IPA ile gerçek bundle/version, QA işaretleri,
SDK/app privacy manifestleri ve gömülü provisioning/entitlement alanları
incelenebilir. Internal-only export seçiminin tam doğrulaması ayrıca kullanılan
ExportOptions.plist veya Codemagic export kaydını gerektirebilir. Windows'ta
Apple codesign native doğrulaması yapılmış sayılmaz.

## Yayın öncesi kalan işlemler

- Mevcut Build 9 IPA/export kanıtı incelemesi.
- App Privacy yanıtları ve Review Notes'un yeni denied/restricted NPA
  davranışıyla tutarlılığının panelde son kontrolü; NPA takip garantisi sayılmaz.
- Resmi test app/test device yöntemiyle güvenli cihaz testi; ATT denied için
  IDFA ile test cihazı eşleşmesine güvenilmez. Gerçek reklamlara tıklanmaz.
- Mevcut Build 9'un Apple incelemesine gönderilmesi kullanıcı tarafından ayrı
  yapılacaktır. Bu çalışmada inceleme, upload veya yayın isteği gönderilmedi.
