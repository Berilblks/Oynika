# Faz 3.6 — Standart Codemagic QA build ve upload

Dal: `qa/ios-denied-ads`. Başlangıç commit:
`7a930e0b762c1dbee1524ef1d4004119a00a96cf`.

## Hazırlanan tek akış

Workflow: **ios-denied-qa-testflight-build-upload**.

Yalnız manuel başlatılır. Mevcut başarılı `ios-denied-qa-testflight`
workflow'unun Flutter 3.38.10 / Xcode 26.6 / CocoaPods, environment grubu,
App Store signing yapılandırması ve artifact listesi aynen kullanılır.
Eklenen mevcut entegrasyon: **Oynika Codemagic API**.

Sıra:

1. QA dalı, manuel tetik, workflow adı ve hedef sürüm/build için kullanıcı
   teyidi kontrol edilir. Eski publishable IPA temizlenir.
2. Önceki native PASS build'i üreten mevcut `tool/ios_testflight_qa.py`
   checkout commit'iyle çalıştırılır. Bu helper değiştirilmedi.
3. Flutter bağımlılıkları ve CocoaPods hazırlanır; mevcut distribution
   signing kullanılır. `iosAdsQa` Release/AOT IPA yeniden derlenir/export edilir.
4. Mevcut imza, native QA işaretleri, entitlement/Keychain baseline, SDK
   sürümleri, manifest ve internal-only kontrolleri çalışır. Bunlar
   geçmeden `verified-qa.ipa` oluşturulmaz. Script hata verirse kısmi IPA da silinir.
5. Doğrulanmış taze IPA Codemagic'in yerleşik publishing adımıyla Apple'a yüklenir.

Upload-only workflow'ları ve redirect hatası değiştirilmedi. Bu workflow
artifact indirmez ve önceki IPA'yı kullanmaz. Yeni Python helper, SDK keşfi,
diagnostic mekanizması veya bağımlılık eklenmedi. Diğer altı workflow değişmedi.

## Korunan QA güvenliği

- Bundle ID: `com.oynika.app`; mevcut AdMob App ID ve UMP mesajları korunur.
- Dart define'lar: `OYNIKA_ADS_QA=true`, `OYNIKA_ADS_TEST_MODE=true`,
  `OYNIKA_IOS_TESTFLIGHT_QA=true`.
- Release native koşulu: `OYNIKA_INTERNAL_ADS_QA`; normal production yolu değişmez.
- Bütün ATT durumlarında yalnız resmî iOS test birimi:
  `ca-app-pub-3940256099942544/4411468910`.
- Denied/restricted adayındaki NPA, PPT, First-Party ID opt-out, konum,
  canRequestAds ve consent revision/cache kontrollerine dokunulmadı.
- Ad Inspector kapalı; mevcut QA tanılama ekranı açık.
- Export: `testFlightInternalTestingOnly=true`, `destination=export`,
  `manageAppVersionAndBuildNumber=false`.
- Publishing: `auth=integration`, `submit_to_testflight=false`,
  `submit_to_app_store=false`. `beta_groups` tanımlı değil.
- External testing, beta review, App Review, eski build expire etme veya
  production release isteği yok.

Codemagic'te `submit_to_testflight=false` binary yüklemeyi kapatmaz; beta
review gönderimi yapılmamasını sağlar. Internal dağıtım Apple tarafındaki
grup ayarlarından bağımsız olarak garanti edilmiş değildir.

## Panelde gerekenler

Mevcut `oynika_ios_ads_qa` environment grubu kullanılır:

| Değişken | Yapılacak kontrol |
| --- | --- |
| `OYNIKA_QA_VERSION` | Hedef marketing sürümü; mevcut hazırlık `1.0.1`. |
| `OYNIKA_QA_BUILD_NUMBER` | Apple'da henüz kullanılmamış build; son bilinen hazırlık `8`, ancak panelden tekrar doğrulanmalı. |
| `OYNIKA_QA_APPLE_TEAM_ID` | Mevcut doğru Team ID korunur. |
| `OYNIKA_QA_OWNER_TESTFLIGHT_APPROVED` | Aşağıdaki kontrollerden sonra hedefin tam `sürüm(build)` değeri; örneğin `1.0.1(8)`. |

Yeni upload onayının verilmesi şu iki manuel kontrolü ifade eder:

1. Hedef sürüm/build Apple'a daha önce yüklenmemiş olmalı. Eğer Build 8
   mevcutsa tekrar kullanmayın; bir sonraki boş numarayı panelden seçip
   `OYNIKA_QA_BUILD_NUMBER` ve onay değerini birlikte değiştirin. Pubspec
   değişikliği gerekmez; helper explicit build-name/build-number kullanır.
2. Oynika → TestFlight → **bütün otomatik internal gruplar** incelenmeli.
   Otomatik erişim alabilecek tek tester kendi hesabınız olmalı. Başka
   üyeler veya belirsizlik varsa çalıştırmayın. Yeni manuel grup eski
   otomatik grubun etkisini kaldırmaz. Grup/üyelikler otomatik değiştirilmez.

Yalnız kendi internal hesabınıza otomatik dağıtım bu faz için onaylanmıştır.
Başka internal tester'lara erişim bu onayın kapsamında değildir. İşlem
sonrasında onay değişkenini kaldırın; yeniden denemeden önce kontrolü yenileyin.

Mevcut Apple Distribution sertifikası ve `com.oynika.app` App Store profili
yeniden kullanılır. Son bilinen profil referansı `oynika_app_store`;
başarılı eski workflow ile aynı `ios_signing` seçimi korunmuştur. Sertifika
ve profilin güncel geçerliliği/eşleşmesi Codemagic'te kontrol edilmelidir.
Yeni sertifika, profil, uygulama kaydı veya API anahtarı oluşturulmaz.

Eski `OYNIKA_CODEMAGIC_API_TOKEN`, artifact URL ve simple-upload onay değişkeni
bu yeni workflow'un girdileri değildir. Artifact indirme environment grubu
workflow'a bağlanmadı.

## Onay sonrası manuel çalıştırma

Commit/push ayrıca onaylandıktan sonra Codemagic'te:

1. Branch: `qa/ios-denied-ads`; ilgili son commit.
2. Workflow: **ios-denied-qa-testflight-build-upload**.
3. Sürüm/build, sertifika/profil ve yalnız kendi hesabınıza internal erişimi
   panelden kontrol edip onay değişkenini ayarlayın.
4. Workflow'u manuel başlatın. Native kontroller başarılı olduktan sonra
   yerleşik publishing otomatik yükleme yapacaktır.
5. Apple processing sonrası doğru sürüm/build ve **Internal** işaretini
   kontrol edin. Kendi hesabınızda görünmüyorsa yalnız kendi internal
   grubunuza elle ekleyin. External testing veya inceleme başlatmayın.

Build helper'ın `report.json` içindeki `uploaded=false`, helper'ın kendisinin
upload yapmadığını anlatır. Yükleme daha sonra Codemagic publishing'de olur;
başarı kanıtı publishing logu ve App Store Connect'teki işlenmiş build'dir.
Mevcut rapor formatı için yeni diagnostic eklenmedi.

## Doğrulama ve sınırlamalar

| Kontrol | Sonuç |
| --- | --- |
| Flutter analyze | PASS — temiz |
| Flutter reklam/ATT/QA regresyonları | PASS — 120 test |
| Python helper/güvenlik regresyonları | PASS — 203 test; 5 yeni workflow/preflight testi |
| Mevcut altı workflow'un eşitliği | PASS |
| git diff --check / kapsamlı dosyalarda hassas bilgi taraması | PASS |
| Yeni native build, imza/export, Apple upload | ÇALIŞTIRILMADI — onay bekleniyor |
| Fiziksel iPhone denied/restricted testi | MANUAL CHECK REQUIRED |

Yerel shell testleri doğru onay, yanlış onay/build, main dalı, otomatik tetik,
yanlış workflow ve kısmi IPA bırakan başarısız helper durumlarını kapsar.
Hatalarda yayıncı temsiline ulaşılmaz ve yayınlanabilir IPA kalmaz.
Mevcut helper testleri güvensiz export, yanlış QA işareti, imza/entitlement
ve profil reddini kapsar. Mac/Xcode gerçek native build'i yerelde yapılmadı.
Test reklamının görünmesi tek başına tracking yapılmadığını veya Apple
uyumluluğunu kanıtlamaz; fiziksel cihaz QA kontrol listesi geçerliliğini korur.

Değişen dosyalar:

- `codemagic.yaml`
- `tool/test_ios_testflight_qa.py`
- `tool/test_ipad_screenshots.py`
- `docs/ios_denied_qa_phase36.md`

Main, Android, üretim reklam politikası, oyunlar, 90 saniyelik cooldown,
pubspec ve mevcut kaynak IPA değişmedi. Yeni build'in IPA/hash'i doğal olarak
ayrı olacaktır; eski IPA/hash sabitlemesi bu workflow'a uygulanmaz.
Commit, push veya Codemagic çalıştırılmadı. Yerelde build, imzalama, export
ya da upload yapılmadı.

Resmî dayanaklar: [Codemagic App Store Connect publishing](https://docs.codemagic.io/yaml-publishing/app-store-connect/),
[Internal-only export](https://help.codemagic.io/articles/4364435118-how-do-i-upload-ios-builds-to-testflight-for-internal-testing-only),
[Apple internal tester yönetimi](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/).
