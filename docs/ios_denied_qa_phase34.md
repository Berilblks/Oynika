# Faz 3.4 — Var olan IPA için upload-only TestFlight hazırlığı

## Hazırlanan yöntem

Dal: `qa/ios-denied-ads`. Başlangıç HEAD:
`4da28dfe565c7baad9e77caa6d7121dfec5694d8`.

Yeni workflow: **`ios-denied-qa-upload`**. Mevcut üç workflow'un ayarları
değiştirilmedi. Yeni workflow'un `triggering`, `publishing`, `ios_signing`,
Flutter/Pods derleme, export veya yeniden imzalama adımı yoktur. Yalnızca
macOS/Xcode araçları ve mevcut Codemagic CLI kullanılır. Süre sınırı 15 dakikadır.

Bu aşamada workflow çalıştırılmadı; Apple veya kimlik doğrulamalı Codemagic
hesabına istek yapılmadı. Testler yerel sahte HTTP/native/Apple yanıtlarıyla
çalışır. Gerçek API erişimi, IPA imzasının macOS üzerinde tekrar doğrulanması ve
Apple işlemesi henüz beklemektedir.

## Sabitlenmiş kaynak ve yerel dosya kanıtı

| Alan | Değer |
| --- | --- |
| Kaynak Codemagic Build ID | `6b2c2d9e2ec2fb6a1d43e0e6` |
| Kaynak commit | `4da28dfe565c7baad9e77caa6d7121dfec5694d8` |
| Kaynak workflow | `ios-denied-qa-testflight` |
| Artifact | `verified-qa.ipa` |
| Bundle ID | `com.oynika.app` |
| Sürüm/build | `1.0.1 (8)` |
| Boyut | `35,642,164` bayt |
| SHA-256 | `65a58550806a15191046f38cf83c9f509032bac2bd1dec7efa19d75302062f4a` |

Hash, kullanıcının Windows'a indirdiği
`C:/Users/beril/Downloads/verified-qa.ipa` dosyasından salt okunur hesaplandı.
ZIP içindeki Info.plist'te sürüm/bundle, üç QA işareti ve
`TFInternalTestingOnly=true` doğrulandı. Windows'taki bu inceleme native
`codesign` doğrulaması yerine geçmez. IPA projeye/Git'e kopyalanmadı.

Beklenen kimlik, boyut ve hash
`tool/fixtures/ios_build8_qa_upload.json` içinde tutulur; farklı build veya
"latest" artifact seçeneğine fallback yoktur. Panel hash değeri de aynı
olmalıdır. Beklenen değeri değiştirerek başka IPA yüklemeye izin verilmez.

## Doğrulama ve yükleme sırası

1. QA dalı, workflow adı, onaylı sürüm/build, Windows hash'i, mevcut Team ID,
   App Store uygulamasının sayısal Apple ID'si ve gerekli kimlik bilgileri
   zorunludur. Codemagic `CM_TRIGGER_SOURCE=api` kullanır: elle UI veya açık API
   başlangıcı kabul edilir; `webhook`/`schedule` reddedilir. UI ile API çağrısını
   ayıran bir garanti iddia edilmez; panelde schedule/harici otomasyon eklenmemelidir.
2. `GET https://codemagic.io/api/v3/builds/<sabit-build-id>` çağrısı
   `x-auth-token` ile yapılır. Resmî v3 `data` şemasında ID, mevcut Codemagic
   uygulaması (`CM_PROJECT_ID`), `finished`, branch, commit ve workflow eşleşir.
3. Yalnızca bu kaydın `verified-qa.ipa`, `report.json` ve
   `entitlements-summary.json` girdileri seçilir. Eksik veya birden fazla aynı
   isimli artifact, yanlış boyut/tür ve desteklenmeyen URL reddedilir.
   API'nin kısa ömürlü indirme URL'leri kullanılır; public URL oluşturma isteği
   yapılmaz. API token indirme/CDN adreslerine veya redirect'lere aktarılmaz.
   HTTPS, host izin listesi, redirect/adet/boyut sınırları uygulanır.
4. İki PASS raporu, kaynak SHA, imza/entitlement/export başarı alanları,
   üç QA define'ı, resmî Google test birimi, Inspector kapalı durumu,
   Release-iosAdsQa/native bayrak ve GMA `13.13.0` / UMP `3.1.0` doğrulanır.
5. İndirilen IPA, Windows dosyasıyla boyut ve SHA-256 olarak birebir eşleşir.
   Paket güvenli biçimde geçici klasöre açılır. QA/ATT/plist alanları,
   **`TFInternalTestingOnly=true`**, native QA köprü işareti ve SDK sürüm/manifest
   dosyaları kontrol edilir.
6. `codesign --verify --deep --strict` çalışır; imzalı entitlement'lar ve profil
   salt okunur çıkarılır. Build 7 Keychain baseline kuralları yeniden uygulanır;
   iki sınırlı entitlement özeti kaynak PASS raporuyla eşleşmelidir. Süresi
   dolmuş, Development, Ad Hoc veya Enterprise profil kabul edilmez.
7. Mevcut Apple bağlantısıyla uygulamanın sayısal ID'si ve bundle doğrulanır.
   iOS `1.0.1 (8)` için build listesi sorgulanır. Herhangi bir eşleşme
   (processing/expired/failed dahil) yüklemeyi durdurur. API hatası veya bozuk
   JSON "build yok" sayılmaz. Yeni sürüm/build numarası üretilmez.
8. Aynı bağlantının salt okunur SDK istemcisiyle tüm beta grupları sayfalanarak
   sorgulanır. Internal grupta `hasAccessToAllBuilds` yalnızca açık `false`
   olduğunda devam edilir; `true` veya bilinmeyen durum yüklemeyi durdurur.
   Workflow grupları, tester'ları veya panel ayarlarını değiştirmez.
9. Dosya hash'i yüklemeden hemen önce tekrar kontrol edilir. Tek upload komutu:

   ```sh
   app-store-connect publish --path <temporary-verified-qa.ipa> \
     --enable-package-validation --disable-jwt-cache --altool-retries 1
   ```

   `--testflight` (external beta review), `--app-store`, `--beta-group`, review,
   release veya tester davet komutu kullanılmaz. İşlem yeniden derleme,
   imzalama veya export yapmaz. CLI'nın sınırlı transport retry ayarı dışında
   script düzeyinde tekrar upload döngüsü yoktur.

Apple komutlarına yalnız gerekli platform ortamı ve mevcut üç Apple credential
değişkeni aktarılır. Başka gruptan gelen submit, beta group, release, verbose,
ek altool argümanı ve diğer CLI override değişkenleri aktarılmaz.

## Internal-only ve veri sürekliliği

Kaynak raporunun export kanıtı ile IPA'nın imzalı Info.plist işareti birlikte
zorunludur. Aynı IPA değişmeden yüklenir. Apple'da işleme tamamlanınca Build 8'in
**Internal** etiketi ayrıca kontrol edilmelidir; yalnızca upload komutunun
başarısı Apple işlemesinin veya etiketin doğrulandığı anlamına gelmez.

Panel ayarları ön kontrol ile upload arasında değiştirilmemelidir. Bir başka
yöneticinin eşzamanlı grup ayarı değişikliği CI tarafından atomik biçimde
engellenemez. Aynı build için paralel upload workflow'u başlatılmamalıdır.

Bundle ID, signing, Keychain, uygulama verileri veya izin tercihleri değişmez.
TestFlight kurulumu aynı bundle'a sahip mevcut App Store kurulumunu günceller;
ayrı uygulama olarak yanına kurulmaz. Silip yeniden kurma önerilmez. Gerçek
cihazda veri/izin sürekliliği yine kontrol edilmelidir.

## Codemagic paneli — gerekli değerler

**Mevcut integration:** `Oynika Codemagic API`.
`Team settings → Team integrations → Developer Portal` altında mevcut bağlantı
korunur. Yetkisi App Manager olmalı ve Oynika'ya erişmelidir. Yeni API key,
sertifika veya profil oluşturmak gerekmez. Upload workflow signing kurulumu
yapmaz; daha önce imzalanmış IPA'yı kullanır.

**Mevcut grup: `oynika_ios_ads_qa`**

| Değişken | Değer / kaynak |
| --- | --- |
| `OYNIKA_QA_VERSION` | `1.0.1` (mevcut) |
| `OYNIKA_QA_BUILD_NUMBER` | `8` (mevcut) |
| `OYNIKA_QA_APPLE_TEAM_ID` | Mevcut Apple Team ID; değiştirmeyin |

**Yeni grup: `oynika_ios_ads_qa_upload`**

| Değişken | Değer / nereden alınacak | Secret |
| --- | --- | --- |
| `OYNIKA_CODEMAGIC_API_TOKEN` | Codemagic `Account settings → API token`; başarılı kaynak çalışmanın artifact'larını okuyabilen hesabın token'ı | **Evet** |
| `OYNIKA_QA_IPA_SHA256` | `65a58550806a15191046f38cf83c9f509032bac2bd1dec7efa19d75302062f4a` | Gerekmez |
| `OYNIKA_QA_APP_STORE_APPLE_ID` | App Store Connect → Apps → Oynika → General → App Information → **Apple ID** (sayısal); Bundle ID veya Team ID değildir | Gerekmez |

`App settings → Environment variables` üzerinden bu gruba değerleri ekleyin.
Token'ı Git'e, komut satırına, artifact'a veya sohbete yapıştırmayın.

Mevcut integration scriptlere `APP_STORE_CONNECT_KEY_IDENTIFIER`,
`APP_STORE_CONNECT_ISSUER_ID`, `APP_STORE_CONNECT_PRIVATE_KEY` sağlar; üçü de
zorunlu kontrol edilir. Panelde yeni kopya özel anahtar eklemeyin. Değerler
gelmiyorsa işlem preflight'ta durur; mevcut integration yetki/erişim ayarı
kontrol edilmelidir. Workflow bu durumda farklı hesaba veya parolaya fallback yapmaz.

Windows'ta hash'i tekrar görmek için (dosya yazmaz):

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\Users\beril\Downloads\verified-qa.ipa'
```

## Onaydan sonraki manuel yükleme adımları

1. Değişiklikler ayrıca commit/push için onaylanıp gönderildikten sonra yukarıdaki
   yeni environment grubunu hazırlayın. Bu aşamada commit/push yapılmadı.
2. App Store Connect'te `1.0.1 (8)` bulunmadığını kontrol edin. TestFlight internal
   gruplarında **automatic distribution / all new builds** ayarlarını kapalı
   tutun. Workflow bunları kendisi değiştirmez. Bilinmeyen/açık durum yüklemeyi durdurur.
3. Codemagic → Oynika → Start new build: dal `qa/ios-denied-ads`, workflow
   **`ios-denied-qa-upload`**. Eski `ios-denied-qa-testflight` seçilmemelidir;
   o workflow yeniden derleme yapar. Bu upload-only CI çalışması için de ayrıca
   kullanıcının çalıştırma/yükleme onayı gerekir.
4. İndirilebilir tek yeni artifact `build/ios_qa_upload/upload-report.json` olur.
   `PASS`, `uploaded=true` ve doğrulama alanlarını kontrol edin. Ham HTTP/Apple
   cevapları, signed URL, profil, IPA veya özel anahtar artifact olarak yayınlanmaz.
5. Sonuç `upload_result=UNKNOWN_OR_FAILED_CHECK_APP_STORE_CONNECT_BEFORE_RETRY`
   ise körlemesine tekrar çalıştırmayın. Apple upload'u kabul etmiş fakat cevap
   gelmemiş olabilir. App Store Connect ve bildirim e-postaları kontrol edilir.
6. Apple işleme tamamlanınca Oynika → TestFlight → iOS → **1.0.1 (8)**:
   Internal etiketini doğrulayın; ardından yalnız istediğiniz internal gruba
   **elle** ekleyin. External Testing, Beta Review veya App Review başlatmayın.
7. TestFlight ile mevcut kurulumu güncelleyin; verileri silmeyin. ATT, bölgesel
   UMP ve test reklamlarını fiziksel iPhone'da test edin. Test reklamının
   görünmesi tek başına tracking yapılmadığına kanıt değildir.

## Yerel testler ve dosyalar

| Kontrol | Sonuç |
| --- | --- |
| `fvm flutter analyze --no-pub` | PASS — No issues found |
| İlgili Flutter reklam/ATT/QA regresyonları | PASS — 120 test |
| Python QA/güvenlik/screenshot/release regresyonları | PASS — 123 test (29 yeni upload testi + önceki 94) |
| `git diff --check` | PASS |
| Windows'taki indirilen IPA kimliği/hash/internal-only alanı | PASS — salt okunur |
| Mevcut üç workflow'un değişmemesi | PASS — otomatik karşılaştırma testi |
| macOS codesign / gerçek API erişimi / upload | MANUAL CHECK REQUIRED — bu aşamada çalıştırılmadı |
| Apple internal-only etiketi / tester dağıtımı | MANUAL CHECK REQUIRED — yükleme sonrası kontrol edilecek |

Flutter komutu yalnız bu kapsamın 9 test dosyasını çalıştırdı: TestFlight QA,
iOS ad policy, denied QA backend, Ad Inspector, Google initialization, native
ATT backend, ATT consent, round ads ve AdMob Phase 2. Tüm oyunların tam Flutter
test paketinin bu aşamada yeniden çalıştırıldığı iddia edilmez.

Python paketi: `test_ios_qa_upload`, `test_ios_keychain_validation`,
`test_ios_ads_production_guard`, `test_ios_testflight_qa`,
`test_ios_denied_qa_compile`, `test_ipad_screenshots`, `test_release_blockers`.
Mevcut screenshot testinin izin verilen workflow kümesi yeni manuel workflow
için güncellendi; var olan trigger/publishing/yerleşim kontrolleri kaldırılmadı.

İlk toplu test çalışmasında yeni testin process ortamını değiştirmesi, Windows'ta
boş Git environment girdilerinin kaybolmasına yol açtı; yalnızca test harness'ı
global process ortamını değiştirmeyecek şekilde düzeltildi. Son 123 test birlikte
geçti. Üretim davranışı veya doğrulama beklentisi gevşetilmedi.

Yerel loglar Git dışında `build/phase34_analyze.log`, `build/phase34_flutter.log`
ve `build/phase34_python.log` konumundadır. Python 3.14 tarfile davranışına ilişkin
önceden mevcut screenshot testi uyarısı başarısızlık değildir.

Git: HEAD hâlâ `4da28dfe565c7baad9e77caa6d7121dfec5694d8`, yerel main
`cb40aa71bdc31065be987625ac4710db79ac501a`. Stage edilen dosya yok. Önceden mevcut
`.vs/`, `store_assets/` ve üç ilgisiz rapor değiştirilmedi.

Değişen/eklenen dosyalar:

- `codemagic.yaml` (yeni bağımsız workflow)
- `tool/ios_qa_upload.py`
- `tool/fixtures/ios_build8_qa_upload.json`
- `tool/test_ios_qa_upload.py`
- `tool/test_ipad_screenshots.py` (izin verilen workflow kümesine yeni manuel
  workflow eklendi; mevcut screenshot kontrolleri korundu)
- `docs/ios_denied_qa_phase34.md`

Main, Android, oyunlar, mevcut production reklam politikası, reklam kimlikleri,
90 saniye cooldown, native/Dart QA kapıları ve kaynak pubspec sürümü değişmedi.
İlgisiz yerel dosyalar korunuyor. Commit, push, Codemagic çalıştırma veya gerçek
App Store Connect yüklemesi yapılmadı.

## Resmî kaynaklar ve sınırlar

- [Codemagic Builds API](https://docs.codemagic.io/rest-api/builds/)
- [Codemagic v3 OpenAPI şeması](https://codemagic.io/api/v3/schema/openapi.json)
- [Codemagic artifact paylaşımı](https://help.codemagic.io/articles/5144299625-how-to-share-build-artifacts-between-separate-pipelines-using-codemagic-api)
- [Codemagic token erişimi](https://docs.codemagic.io/rest-api/codemagic-rest-api/)
- [Mevcut Apple integration ve internal-only export](https://docs.codemagic.io/yaml-publishing/app-store-connect/)
- [CLI publish / review seçenekleri](https://github.com/codemagic-ci-cd/cli-tools/blob/master/docs/app-store-connect/publish.md)
- [Apple internal tester kuralları](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers)

SDK araçları Codemagic macOS makinesinde mevcut olmalıdır; araç/API şeması veya
CDN host'u değişirse güvenli biçimde durulur, kontrol gevşetilmez. Native/API
doğrulaması Windows'ta başarılı yapılmış gibi raporlanmaz.
