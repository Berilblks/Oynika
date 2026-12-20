# Faz 3.3 revizyonu — Mevcut Oynika kaydıyla internal TestFlight QA

## Sonuç

Yeni mimari kaynak koduna uygulandı. QA ve production aynı `com.oynika.app`
Bundle ID, mevcut App Store Connect kaydı, mevcut AdMob App ID ve UMP mesajlarını
kullanır. Yeni Apple/AdMob uygulama kaydı gerekmiyor. Ayrım uygulama kimliğiyle
**değil**, QA configuration, native derleme koşulu, artifact işaretleri ve Dart
parametrelerinin birlikte doğrulanmasıyla sağlanır.

Dal `qa/ios-denied-ads`; HEAD `d6626c1e3f43017367c2201bd49ee68bd1394455`.
Main değiştirilmedi. Değişiklikler yereldir; commit/push/build/yükleme yapılmadı.
Faz 3.2'nin kullanıcı tarafından bildirilen Debug native PASS sonucu korunur;
bu sonuç yeni Release QA varyantının native derlendiği veya cihazda çalıştığı
anlamına gelmez.

Bu rapor önceki ayrı uygulama mimarisinin teslim raporunun yerine geçer.
`ios_denied_qa_phase33_plan.md` tarihsel plan olarak, açık superseded işaretiyle
saklanır. Güncel uygulanabilir adımlar bu belgededir.

## Temizlenen ayrı uygulama parçaları

- Aktif kaynak/workflow'daki `.adsqa` Bundle ID ve ayrı RunnerTests kimliği kaldırıldı.
- `Oynika Ads QA` uygulama adı kaldırıldı; QA artifact'inin uygulama adı da Oynika.
- Ayrı QA AdMob App ID, generated kimlik xcconfig include'u ve bu dosyanın ignore
  kuralı kaldırıldı. Gerçek bir generated dosya oluşturulmadığından silinecek
  kimlik dosyası yoktu. `.gitignore` bu değişiklik bakımından HEAD ile aynı.
- `OYNIKA_QA_ADMOB_APP_ID` artık kullanılmaz; eski variable group'ta varsa helper
  açık hata vererek kaldırılmasını ister, sessizce başka kimliği kullanmaz.
- Yeni paket/bağımlılık eklenmedi; pubspec/lock değişmedi.
- Ayrı QA scheme, Release xcconfig ve QA Info.plist **gereksiz değil**: aynı kimlik
  altında QA artifact'ini production'dan ayıran kontroller için korundu.

QA Info.plist production Info.plist ile birebir aynı kimlik, izin ve SDK ayarlarını
korur; yalnız üç QA işareti ekler. Helper bu eşitliği build'den önce doğrular.
AdMob App ID için başka uygulama kimliği veya sample App ID fallback'i yoktur.
Reklam **birimi** ise bütün QA durumlarında yalnız Google'ın resmî sample birimidir.

## Güvenlik kontrolleri

### Native ve Dart kapıları

- Scheme `iosAdsQa`, configuration `Release-iosAdsQa`, Flutter Release/AOT.
- Yalnız QA config: `OYNIKA_INTERNAL_ADS_QA`; genel `DEBUG` açılmıyor.
- Dart'ta Release + QA + test mode + explicit TestFlight QA parametresi zorunlu.
- Native kontrol: mevcut Bundle ID ve AdMob App ID ile tam eşleşme, QA bool işareti,
  `internalTestflightQa` varyantı, tam configuration adı ve Dart argümanları.
- Capability cevabında varyant, Bundle ID, configuration ve resmî test unit bilgisi
  doğrulanır. **Aynı Bundle ID tek başına QA yetkisi sağlamaz.**
- `isTestflightQaArtifact` Bundle ID'ye bakmaz; yalnız artifact QA işaretlerine
  bakar. Normal production'ın yanlışlıkla `unknown:0` ile kapanması engellendi.
- QA işaretli artifact'te handshake/flag eksikse reklam uygunluğu verilmez;
  production authorized reklam yoluna fallback yapılmaz.
- Production native derlemesinde yeni köprü uygulanmaz, çağrılar reddedilir.
  Mevcut debug-only yol ve güvenlik koşulları korundu.

QA uygulama parametreleri:

```text
OYNIKA_ADS_QA=true
OYNIKA_ADS_TEST_MODE=true
OYNIKA_IOS_TESTFLIGHT_QA=true
```

### Reklam ve izin davranışı

| Durum | Internal QA | Normal production |
| --- | --- | --- |
| Authorized + tamam UMP + canRequestAds | Yalnız resmî sample, konservatif NPA/PPT | Mevcut authorized davranışı |
| Denied/restricted + tamam UMP + canRequestAds | Native kontroller başarılıysa NPA sample | Deneysel yol kapalı |
| NotDetermined/unknown/eksik rıza | Reklamsız | Mevcut davranış |
| Eksik/yanlış QA yapılandırması | Reklamsız; gerçek birime fallback yok | Deney açılmaz |

Tek QA unit: `ca-app-pub-3940256099942544/4411468910`.
Authorized dahil diğer birimler load sınırında reddedilir. FPF-ID opt-out await
edilir; PPT disabled ve coarse-location false native olarak uygulanıp ilgili
property'ler geri okunur. SDK init/load/show öncesi UMP ve revision kontrolleri,
eski cache'in geçersizleşmesi ve geç callback güvenliği korundu. SDK initialization
memoization/retry, ortak servis ve 90 saniyelik aralık değişmedi.

QA tanılama açık, Release QA Ad Inspector hem görünürlük hem çağrı sınırında kapalı.
Tanılama kimliği `Oynika / Internal QA / test-only`. Kayıtlar sınırlı ve bellek içi;
ham IDFA/IDFV/TCF/GPP veya test cihazı hash'i gösterilmiyor/gönderilmiyor.

NPA/PPT/FPF opt-out/coarse kontrolü bütün üçüncü taraf davranışının tracking
içermediğinin kanıtı değildir. Coarse API kapalı olması IP türetimini kapatmaz.
Sample reklamın görünmesi privacy veya Apple production onayı kanıtı sayılmaz.

## Codemagic ve signing

`ios-denied-qa-testflight` elle başlatılan, artifact-only workflow olarak kalır.
Mevcut screenshot/Debug compile workflow'ları ve production Workflow Editor ayarları
korundu. Yeni workflow artık **mevcut Oynika** App Store distribution profilini
seçer. Yeni sertifika/profil/anahtar oluşturan komut yoktur. Mevcut profil ve
sertifikanın geçerliliği Codemagic'te manuel kontrol edilmelidir.

Korunan export kuralları:

- `testFlightInternalTestingOnly=true`
- `destination=export` (örtülü upload yok)
- `manageAppVersionAndBuildNumber=false`
- App Store distribution yöntemi ve yalnız mevcut Oynika Bundle ID profili.

Artifact kabulü: kaynak SHA/Flutter/SDK sürümleri, QA native koşulu ve DEBUG yokluğu,
aynı App ID/izinler, QA marker, gerçek IPA sürüm/bundle değerleri, signature,
SDK/Runner privacy manifestleri ve distribution entitlements/profile kontrolü.
Yalnız doğrulanan IPA `build/ios_testflight_qa/verified-qa.ipa` olarak artifacts'e
alınır; hata durumunda stale/başarısız IPA doğrulanmış artifact olarak sunulmaz.
Ham profile/entitlements ve özel signing bilgileri log/artifact raporuna yazılmaz.

### Sürüm/build seçimi

Kaynak `pubspec.yaml` değiştirilmedi. Yeni numara seçilmedi.
QA ve nihai production aynı App Store Connect kaydını kullandığından numaralar
bağımsız QA sayacı değildir. Workflow şunları açıkça gerektirir:

- `OYNIKA_QA_BUILD_NUMBER`: App Store Connect'te birlikte doğrulanacak yeni sayı.
- `OYNIKA_QA_VERSION`: yükleme için uygun marketing sürümü, birlikte seçilecek.
- `OYNIKA_QA_APPLE_TEAM_ID`: mevcut signing Team ID.

Sürüm/build varsayılanı yok; eksikse hiçbir alt build/signing komutu çalışmaz.
QA artifact'i yalnız açıkça verilen değerleri alır; pubspec kaynak dosyası yazılmaz.
Mevcut 1.0.0 yayında olduğundan aynı marketing sürümüyle yeni yükleme kabul edileceği
varsayılmamalı; açık sürüm hattı ASC'de kontrol edilmeli. Bu oturumda ASC'ye girilmedi.
[Apple yeni sürüm işlemleri](https://developer.apple.com/help/app-store-connect/update-your-app/create-a-new-version)

## Production izolasyonu

Yeni `tool/ios_ads_production_guard.py` gelecekteki temiz production IPA'sını ve
aynı derlemeye ait settings/generated-xcconfig/export kanıtlarını salt okunur
kontrol eder. Şunlarda FAIL verir:

- QA configuration/Info.plist veya QA/DEBUG native koşulu.
- Etkin/hatalı QA, test-mode, deney veya debug geography Dart parametresi.
- QA flavor veya test cihazı listesi.
- Production plist'inde QA marker (false değeriyle bile olsa).
- Production executable'da QA/debug adayına özel native marker.
- Internal-only QA export'un production diye sunulması.

Örnek (gelecekte üretilmiş production artifact'i için; **çalıştırılmadı**):

```text
python tool/ios_ads_production_guard.py --ipa <production.ipa> --settings-json <runner-settings.json> --generated-xcconfig <Generated.xcconfig> --export-options <export-options.plist>
```

Bu araç build, signing, upload veya dosya değişikliği yapmaz. PASS yalnız QA
izolasyonunu kapsar; imza/runtime/privacy doğrulaması değildir. Verilen metadata'nın
aynı production build'inden geldiği CI kaydıyla ayrıca bağlanmalıdır. Mevcut
production workflow'una onaysız yeni adım eklenmedi.

Internal-only QA build Apple incelemesine çevrilmeyecek. QA doğrulamalarından sonra
ayrı, temiz production build gerekecek; bu adım deneysel denied/restricted yolunu
kendiliğinden açmaz. Production'a geçiş ve App Privacy kararı ayrıca onay gerektirir.

## Kullanıcı verileri ve izinler

Aynı kimlik nedeniyle TestFlight, test telefonundaki App Store kurulumunun yerini
alır; iki uygulama yan yana kurulmaz. QA aynı sandbox ve izin bağlamını kullanır.

- Uygulama silme, storage temizliği, migration, yeni depolama alanı veya consent
  reset eklenmedi. Native capability ve politika uygunluğu bellektedir.
- Mevcut UserDefaults/IAB rıza anahtarlarına okuma kapsamı değişmedi; QA modu
  kalıcı kullanıcı ayarına yazılmıyor. Production verisi QA'ya taşınmıyor/kopyalanmıyor.
- QA sırasında kullanıcının UMP/ATT tercihlerini değiştirmesi sonraki production
  kullanımını da etkileyebilir. Bu gerçek tercihler gizlice geri alınmayacak.
- İlk kurulum/NotDetermined testini mevcut veriyi silmeden aynı telefonda yeniden
  üretmek mümkün olmayabilir; ayrı cihaz veya sınırlamanın açık raporlanması gerekir.
- Güncellemeden önce aktif oyun bitirilmeli. Süreç yeniden başlayacağı için RAM'deki
  canlı turun sürmesi veya beta downgrade'da bütün verinin korunması garanti edilmez.
- Önemli veriler için önceden uygun yedek alınmalı; bu çalışma backup/restore yapmadı.

[Apple TestFlight kurulumun değiştirilmesi](https://testflight.apple.com/)

## Manuel işlemler — yeni uygulama oluşturmayın

1. Mevcut Oynika App Store Connect kaydında en yüksek build'i ve yükleme için uygun
   marketing sürümünü kontrol edelim; QA ve sonra temiz production numaralarını
   birlikte belirleyelim. Şimdilik hiçbir numara değiştirilmedi.
2. Mevcut Oynika App ID, AdMob App ID, UMP mesajları ve Store kaydını kullanın.
   Yeni Apple/ASC/AdMob uygulaması oluşturmayın; production mesaj/panel ayarlarını
   sırf QA için değiştirmeyin.
3. Codemagic'te mevcut `com.oynika.app` App Store distribution profilinin/sertifikasının
   geçerli ve erişilebilir olduğunu doğrulayın. Yeni anahtar veya sertifika üretmeyin.
4. `oynika_ios_ads_qa` variable group'u yalnız yukarıdaki Team ID/sürüm/build
   kontrolleri için kullanın. Varsa eski `OYNIKA_QA_ADMOB_APP_ID` değişkenini kaldırın.
   Sırlar repoya yazılmamalı; normal production Workflow Editor ayarları değiştirilmemeli.
5. Ayrı commit/push onayından sonra doğru QA commit'ini ve `ios-denied-qa-testflight`
   workflow'unu seçin. Ek parametre veya otomatik publishing eklemeyin.
6. Ayrı build onayı sonrasında artifacts/report.json içindeki SHA, kimlikler,
   test-only politika ve internal-only export PASS sonucunu inceleyin.
7. Yükleme için ayrıca onaydan sonra Codemagic/macOS upload altyapısıyla **mevcut**
   kayda gönderim yapılabilir. Bu workflow henüz otomatik yüklemez.
8. ASC'de internal-only işaretini doğrulayın; yalnız internal gruba elle atayın.
   Production otomatik dağıtımı, external test veya App Store review başlatmayın.
9. TestFlight'ın mevcut kurulumu değiştirdiğini kabul ederek veri ve rıza geçişini,
   authorized/denied/restricted/notDetermined, GDPR/ABD/UMP/offline, cache/revoke,
   dört oyunun tur sonları ve ortak 90 saniyeyi cihazda doğrulayın. Gerçekte
   üretilemeyen durumları mock sonucu olarak ayrı raporlayın.
10. Sonrasında production politikası, App Privacy, marketing sürümü ve yeni temiz
    production build için ayrıca karar/onay gerekir. QA'yı doğrudan yayına terfi ettirmeyin.

## Test sonuçları

| Kontrol | Sonuç |
| --- | --- |
| Flutter analyze | PASS — No issues found |
| Reklam/ATT ve aynı Bundle ID QA/production regresyonları | PASS — 120 test |
| Python QA, production guard, compile, screenshot ve statik testler | PASS — 77 test |
| git diff --check ve hassas bilgi taraması | PASS — whitespace hatası veya sır bulgusu yok |
| Eksik build/sürüm, eski kimlik değişkeni, yanlış kimlik/export kontrolleri | PASS — negatif/mock testler |
| Production'ın aynı Bundle ID ile normal authorized yolunu koruması | PASS — backend testi |
| Aynı Bundle ID + tüm QA parametreleriyle production native varyantını açamama | PASS — backend testi |
| Sadece Bundle ID'nin QA sayılmaması, production marker/flag/executable izolasyonu | PASS — statik/guard testleri |
| Yeni native Release derleme/signing/IPA ve TestFlight runtime | MANUAL CHECK REQUIRED — çalıştırılmadı |

Mock/sentetik IPA testleri gerçek iOS derlemesi veya signing değildir. Genel
responsive matris bu fazda yeniden çalıştırılmadı; oyun/UI kaynakları değişmedi.

## Dosya özeti

Revizyon: `ios/Runner/AppDelegate.swift`, QA Info.plist/Release scheme config'leri,
`ios/Runner.xcodeproj/project.pbxproj`, `lib/core/ads/ios_testflight_qa.dart`,
QA tanılama etiketi için `google_ads_backend.dart`, `codemagic.yaml`,
`tool/ios_testflight_qa.py`, QA Flutter/Python testleri ve bu rapor.

Yeni: `tool/ios_ads_production_guard.py`, `tool/test_ios_ads_production_guard.py`.
Önceki Faz 3.3'ün gerekli QA scheme/Podfile/politika/tanılama/cache güvenliği
korundu. Ayrı kimlik için eklenmiş generated xcconfig/ignore kuralı kaldırıldı;
başka yerel dosya silinmedi. Üretim Info.plist/Runner scheme/Debug-Profile-Release
ayar blokları, signing anahtarları, Android, oyunlar, reklam birimleri, pubspec ve
AdsService cooldown'u değişmedi. Önceki Faz 3.2 raporu ve ilgisiz yerel dosyalar korundu.

## Kalan doğrulamalar

- ASC sürüm/build hattı, signing geçerliliği ve yetkili internal tester grubu.
- Yeni QA Release native derleme ve gerçek artifact/signature/export incelemesi.
- UMP'nin gerçek bölgesel mesajları, izin değişikliği ve mevcut verilerle QA ↔ production geçişi.
- SDK/telemetry/alıcı davranışları ve Apple App Privacy; sample reklam tek başına kanıt değil.
- Nihai production için ayrı temiz arşiv, izolasyon guard'ı ve fiziksel test.

[Apple internal-only kuralı](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/)
[Codemagic internal-only export](https://docs.codemagic.io/yaml-code-signing/signing-ios/)

Commit, push, build, sertifika oluşturma, TestFlight yüklemesi veya mağaza işlemi
yapılmadı. Onay bekleniyor.
