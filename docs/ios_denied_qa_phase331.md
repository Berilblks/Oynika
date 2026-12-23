# Faz 3.3.1 — Profil izinleri ve imzalı uygulama Keychain doğrulaması

## Kapsam ve sonuç

Çalışma dalı `qa/ios-denied-ads`, başlangıç HEAD'i
`e1a404d1d84966d590413d05ad1191c795306fbd`.
Bu düzeltme yalnızca QA artifact doğrulama aracını, testlerini ve tanı çıktısını
değiştirir. Sertifika, profil, entitlements dosyaları veya uygulama depolaması
değiştirilmedi. Yeni arşiv, IPA veya TestFlight yüklemesi oluşturulmadı.

Eski kontrol profilin izin verdiği grupları uygulamanın fiilen talep ettiği
gruplarla aynı izin listesine tabi tutuyordu. Apple'ın standart profil girdisi
`com.apple.token` bu listede bulunmadığından hata üretebiliyordu. Eski kontrolün
mevcut Build 7 profilini reddettiği yeniden üretildi.

Başarısız Codemagic kaydı `6b2800dd6ab779f54a44821c` için gerçek reddedilen
girdi henüz kesinleşmedi: Build 8 IPA'sı ve ayrıntılı entitlement çıktısı yok.
Dolayısıyla `com.apple.token`, eldeki Build 7 ile yeniden üretilen neden olup
Build 8 üzerinde henüz doğrulanmış girdi değildir. Sonraki çalıştırmada aşama ve
reddedilen değer yeni tanı artifact'ına yazılacaktır.

## Build 7 karşılaştırma kanıtı

Yerel dosya: `C:/Users/beril/Downloads/Oynika (2).ipa`.
Info.plist: `com.oynika.app`, sürüm `1.0.0`, build `7`.
IPA SHA-256:
`774ccc9f5280463bd3747e3815d7728abf108d72e16f23cef7c8019c034cbb27`.

Mach-O imza kapsayıcısındaki XML entitlements ve embedded profilin plist
alanları salt okunur çıkarıldı. Windows üzerinde native `codesign`/CMS imza
doğrulaması yapılmadı; bu sınırlama baseline fixture içinde de kayıtlıdır.

| Alan | Build 7 imzalı uygulama | Build 7 embedded profil |
| --- | --- | --- |
| application-identifier | MD4K9HY4UP.com.oynika.app | MD4K9HY4UP.com.oynika.app |
| Team ID | MD4K9HY4UP | MD4K9HY4UP |
| App ID Prefix | application-identifier üzerinden MD4K9HY4UP | MD4K9HY4UP |
| keychain-access-groups | Açık alan yok | MD4K9HY4UP.*, com.apple.token |
| Etkin varsayılan grup | MD4K9HY4UP.com.oynika.app | Profil izinleri uygulamanın fiilî erişimi değildir |
| get-task-allow | false | false |

Bu sınırlı, gizli bilgi içermeyen karşılaştırma verisi
`tool/fixtures/ios_build7_keychain_baseline.json` dosyasındadır. Sertifikalar,
özel anahtarlar, profil UUID'si, cihaz UDID'leri ve rıza verileri eklenmedi.

## Yeni doğrulama kuralları

1. Profil aşaması (`provisioning-profile`): Team ID, App ID Prefix ve açık
   uygulama kimliği Build 7 ile ayrı ayrı eşleşmelidir. Team ID ile Prefix'in
   aynı olduğu genel varsayımı yapılmaz. İlgili prefix'in `.*` izni, aynı
   prefix'e ait açık izinler ve profil içindeki tam `com.apple.token` girdisi
   kabul edilir. Yabancı prefix, beklenmeyen platform grubu ve bozuk wildcard
   reddedilir.
2. İmzalı uygulama aşaması (`signed-application`): fiilen talep edilen etkin
   grup listesi ve sırası Build 7 ile aynı olmalıdır. Eksik alan, varsayılan
   application-identifier grubu olarak değerlendirilir. Wildcard, yeni grup,
   grup kaybı/sıra değişimi ve yeni paylaşılan container reddedilir. Profilin
   `com.apple.token` yetkisi uygulamaya bu grubu ekleme hakkı tanımaz.
3. İmzalı uygulamanın etkin grupları profil tarafından da yetkilendirilmelidir.
   Yeni prefix'e sessiz geçiş, yeni Keychain grubu ekleme veya imzayı yeniden
   yazma yapılmaz. Mevcut erişimi değiştiren aday doğrulamayı geçemez.

Bu kontroller veri silmez ve Keychain taşımaya çalışmaz. Gerçek cihazda
güncelleme sonrası mevcut verilerin erişilebilirliği hâlâ manuel kontroldür.

Dayanaklar:

- [Apple TN3125 — profil yetkileri ile imzalı entitlement ayrımı](https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles)
- [Apple TN2415 — App ID Prefix ve entitlement sorunları](https://developer.apple.com/library/archive/technotes/tn2415/)
- [Apple — Keychain erişim grupları ve varsayılan erişim](https://developer.apple.com/documentation/security/sharing-access-to-keychain-items-among-a-collection-of-apps)

## Başarısızlık tanılaması

Yeni artifact: `build/ios_testflight_qa/entitlements-summary.json`.
Preflight hatasında da dosya oluşturulur; çalışmamış kontrol `NOT_RUN` olur.
İmzalı uygulama ve profil özetleri doğrulamadan önce kaydedilir. XML/profil
çıkarma hatası varsa erişilebilen kısmi özet korunur.

Örnek reddetme alanları:

```json
{
  "stage": "signed-application",
  "entitlement": "keychain-access-groups",
  "value": "com.apple.token",
  "reason": "App requests a group not claimed by Build 7; profile permission alone is insufficient"
}
```

Bu örnek bir negatif test senaryosudur; Build 8'de reddedilen gerçek değer
olduğu iddia edilmez. Tanı yalnızca sınırlı imzalama kimlikleri/grup adları ve
kontrol sonucunu içerir. Değerler tür, uzunluk ve biçim sınırlarına tabi tutulur;
bozuk değerler maskelenir. Ham profil, sertifika ve cihaz listesi kaydedilmez.

`report.json` artık başarılı aşamaları ayrı işaretler: `signature_verified`,
`signed`, `ipa_exported`, `internal_only_export`, `entitlements_verified`,
`failed_stage`, `rejected_entitlement`. Entitlement hatası, önceki başarılı imza
ve export aşamalarını yanlışlıkla `false` yapmaz. `internal_only_export`
doğrulanmış export ayarlarını ve tamamlanan export'u ifade eder; App Store
Connect dağıtımının gerçekleştiğini ifade etmez. Tüm kontroller geçmeden
`verified-qa.ipa` üretilmez; önceki doğrulanmış artifact yeniden kullanılmaz.

## Korunan güvenlik sınırları

- Bundle ID `com.oynika.app`, mevcut signing ve profil referansı değişmedi.
- QA parametreleri `OYNIKA_QA_VERSION=1.0.1` ve
  `OYNIKA_QA_BUILD_NUMBER=8` olarak panelde kalmalıdır; otomatik artırma yoktur.
- Kaynak `pubspec.yaml` sürümü `1.0.0+7` değiştirilmedi; QA sürümü environment
  üzerinden ayrı verilmeye devam eder.
- Yalnızca resmî Google test reklamları, native/Dart QA kapıları ve production
  denied/restricted izolasyonu korunuyor. Reklam kodu değiştirilmedi.
- `testFlightInternalTestingOnly=true`, yerel `destination=export` ve
  `manageAppVersionAndBuildNumber=false` kontrolleri korunuyor. Otomatik upload,
  publishing veya trigger eklenmedi.
- Production ve iPad screenshot workflow'ları değişmedi. QA workflow'una
  yalnızca yeni JSON artifact yolu eklendi.
- Android, oyunlar, depolama, ATT/UMP ve 90 saniye cooldown değişmedi.

## Değiştirilen/eklenen dosyalar

- `tool/ios_testflight_qa.py`
- `tool/ios_keychain_validation.py`
- `tool/fixtures/ios_build7_keychain_baseline.json`
- `tool/test_ios_testflight_qa.py`
- `tool/test_ios_keychain_validation.py`
- `codemagic.yaml` (yalnız QA tanı artifact yolu)
- `docs/ios_denied_qa_phase331.md`

## Doğrulama sonuçları

| Kontrol | Sonuç | Kapsam |
| --- | --- | --- |
| `fvm flutter analyze --no-pub` | PASS | No issues found |
| İlgili Flutter testleri | PASS | 120 test; QA, ATT, politika, backend, initialization, inspector, UMP, tur reklamları |
| Python regresyon/güvenlik testleri | PASS | 94 test; entitlement, QA helper, production guard, compile helper, iPad helper, release blocker |
| Son tanı assertion kontrolü | PASS | QA helper'ın 20 testi yeniden geçti |
| `git diff --check` | PASS | Whitespace hatası yok |
| Native iOS archive/export | MANUAL CHECK REQUIRED | Bu aşamada çalıştırılmadı |
| Fiziksel iPhone Keychain/veri sürekliliği | MANUAL CHECK REQUIRED | İmzalı QA artifact ve cihaz doğrulaması bekliyor |

Yeni pozitif/negatif senaryolar: profil token izni, varsayılan ve açık aynı
uygulama grubu, farklı fakat korunan legacy App ID Prefix, imzalı token/grup
ekleme, yabancı prefix, wildcard, grup kaybı/sıra değişimi, bozuk girdiler,
profil yetkisinin eksik olması, tanı maskelenmesi ve veri sınırları, başarısız
çıkarma ve kontrol aşamalarının doğru raporlanması. Önceki test beklentileri
gevşetilmedi; gerçek shared-group negatif senaryoları korunuyor.

Yerel loglar (Git dışında): `build/phase331_analyze.log`,
`build/phase331_flutter.log`, `build/phase331_python.log`,
`build/phase331_python_final.log`.

Git durumu: 3 izlenen dosya değişti, 4 yeni ilgili dosya eklendi. Hiçbiri
stage edilmedi. Önceden bulunan `.vs/`, `store_assets/`,
`docs/android_build_7_release.md`, `docs/ios_production_ads_analysis.md` ve
`docs/ios_second_rejection_analysis.md` korunuyor ve bu çalışmaya dahil değil.
HEAD `e1a404d1d84966d590413d05ad1191c795306fbd`; main
`cb40aa71bdc31065be987625ac4710db79ac501a` olarak kaldı.

## Kalan manuel kontroller

Onaydan sonra aynı bağımsız QA workflow'unun macOS üzerinde tekrar çalışması
gerekir. Gerçek imzalı artifact'ın yeni kurallardan geçeceği Windows testleriyle
kesinleştirilemez. Başarısız olursa `report.json` ve `entitlements-summary.json`
öncelikle incelenmelidir; ham profil veya özel anahtar paylaşılmamalıdır.
Internal-only export metadata'sı ve gerçek cihazda QA güncellemesi sonrası
Keychain/veri erişimi ayrıca doğrulanmalıdır. Başarılı test reklamı tracking
yapılmadığının kanıtı olarak değerlendirilmez.

Commit, push, yeni build, sertifika/profil oluşturma veya TestFlight yükleme
yapılmadı. Main dalı ve ilgisiz yerel dosyalar korundu.
