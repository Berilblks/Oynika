> **Tarihsel / superseded plan:** Ayrı uygulama kimliği kararı kullanıcı tarafından değiştirildi. Bu dosyadaki ayrı Apple/AdMob uygulaması adımlarını uygulamayın. Güncel mimari ve manuel işlemler [Faz 3.3 revizyon raporunda](ios_denied_qa_phase33.md) yer alır.

# Faz 3.3 — İzole TestFlight QA: uygulanabilirlik ve geliştirme planı

## Karar ve kapsam

**Teknik olarak uygulanabilir; mevcut debug adayını parametre vererek TestFlight'ta
açmak mümkün değildir.** Ayrı QA kimliği ve native/Dart karşılıklı doğrulaması olan
bir Release/AOT QA varyantı geliştirilmeli. Normal production, mevcut debug adayının
kapıları, Android ve main değişmemeli. Bu belge uygulama onayı değildir.

Çalışma dalı `qa/ios-denied-ads`, kaynak HEAD
`d6626c1e3f43017367c2201bd49ee68bd1394455`. Faz 3.2 için kullanıcı tarafından
bildirilen Codemagic build `6b27c3006ab779f54a446573` PASS: Flutter 3.38.10,
GMA 13.13.0, UMP 3.1.0, iphoneos Debug arm64 ve Swift DEBUG/native marker doğrulandı.
İmzalama, yayın ve runtime doğrulaması yapılmadı. Asıl report.json bu oturumda
bağımsız olarak indirilmedi; sonuçların kaynağı kullanıcının bildirimidir.

Windows debugger/Development IPA araştırması, kullanıcının son talimatıyla bu fazın
önerilen yolu olmaktan çıkarıldı. TestFlight Release/AOT için iPhone'a debugger
bağlamak gerekmez. Developer Mode veya cihaz UDID'sini provisioning profile'a
eklemek bu dağıtım yolunun ön koşulu değildir; Apple Distribution imzası ve
App Store Connect kaydı gerekir.

## Mevcut kaynakta aşılması gereken sınırlar

- `lib/core/ads/ios_denied_qa.dart`: deney `kDebugMode` gerektiriyor.
- `google_ads_backend.dart`: aday uygunluğu debug+QA+explicit flag; release'de
  test cihazı listesi boşaltılıyor, debug coğrafya zorlaması kapalı.
- `ios/Runner/AppDelegate.swift`: PPT/coarse-location köprüsü `#if DEBUG` içinde.
- `ads_diagnostics.dart`: mevcut QA görünürlük parametresi tek başına Release
  denied/restricted yolunu açmıyor.
- `codemagic.yaml`: yalnız screenshot ve imzasız Debug compile workflow'u var.

Release için global `DEBUG` tanımlamak, `kDebugMode` kontrolünü kaldırmak veya
mevcut production backend'e yalnız bir bool ile yetki vermek önerilmez. QA Release
yeni ve bağımsız uygunluk kapısı kullanmalı; mevcut debug kapısı korunmalı.

## Kimlik ve kurulum seçenekleri

| Seçenek | App Store kurulumuna etkisi | Karar |
| --- | --- | --- |
| Aynı `com.oynika.app` ile TestFlight | Ayrı yan yana uygulama değildir; mevcut kurulumun yerini alabilir. Kullanıcı verisini hiç etkilememe koşulunu karşılamaz. | Önerilmiyor. |
| Ayrı QA Bundle ID, ör. `com.oynika.app.adsqa` | Ayrı uygulama kimliği ve sandbox ile yan yana kurulum hedeflenir. | Önerilen. ID henüz ayrılmadı/onaylanmadı. |
| Aynı kimlik, ayrı iPhone | Ana telefondaki üretimi korur; ikinci fiziksel cihaz gerekir. | Alternatif. |

Apple Bundle ID'yi sistem genelinde uygulama kimliği olarak kullanır.
[Apple CFBundleIdentifier](https://developer.apple.com/documentation/BundleResources/Information-Property-List/CFBundleIdentifier)

QA uygulaması üretim App Group, Keychain access group, iCloud container veya ortak
dosya alanına bağlanmamalı. Yeni sandbox'a üretim verisi aktarılmamalı. Üretim
uygulaması silinmemeli, offload edilmemeli veya üzerine kurulum denenmemeli. QA
kimliği yeni ATT/UMP tercih bağlamı yaratır; production izinlerinin QA'ya
aktarılacağı varsayılmamalı. QA kurulumunun üretim verilerini koruduğu ilk cihaz
testinde ayrıca kontrol edilmeli.

## Önerilen izin ve reklam mimarisi

### Çok katmanlı QA uygunluğu

1. Ayrı iOS QA flavor/scheme ve `Release-iosAdsQa` gibi özel yapılandırma.
2. Yalnız bu yapılandırmada native `OYNIKA_INTERNAL_ADS_QA` derleme koşulu.
3. Ayrı, varsayılanı false Dart parametresi, ör. `OYNIKA_IOS_TESTFLIGHT_QA=true`.
4. Native köprüde allowlist'teki tam QA Bundle ID doğrulaması ve QA yetenek
   cevabı; Dart tarafında bu cevabın doğrulanması. QA kimliği tek başına yeterli değil.
5. QA artifact'inin test-only reklam yapılandırmasının doğrulanması.

Normal production native derlemesinde yeni QA köprüsü bulunmamalı. Yanlışlıkla QA
parametreleri production kimliğiyle verilirse denied yolu açılmamalı; QA kimliğinde
eksik koşul varsa reklamlar tamamen kapalı kalmalı, production birimine fallback
yapılmamalı. Uygulama ve oyunlar açılmaya devam etmeli.

TestFlight/sandbox receipt varlığı tek başına yetki veya güvenlik kanıtı yapılmamalı.
Bu yapılandırma kötü niyetli yeniden imzalamaya karşı mutlak koruma değil;
desteklenen workflow'larda yanlış production etkinleştirmesini engelleyen katmanlar.

### Test reklamı zorunluluğu

QA backend'in bütün ATT durumlarında kabul ettiği tek interstitial birimi:
`ca-app-pub-3940256099942544/4411468910`. Authorized QA da yalnız bu birimi kullanır.
Diğer bütün birimler yükleme sınırında reddedilmeli. Cache'e konan ve gösterilen
reklam aynı QA capability, politika revision ve test birimiyle ilişkilendirilmeli.
Production kimliklerinin yalnız QA tanılama ekranında maskelenmesi yeterli değil.
QA entrypoint/provider'ı production birim seçimine bağlanmamalı.

Google resmî sample birimlerinin test creatives döndürdüğünü ve yayıncı hesabının
gerçek reklam trafiğiyle ilişkilendirilmediğini açıklar. Test cihazı kaydı yardımcı
korumadır; bu projede gerçek birimi kabul etme gerekçesi yapılmayacak.
[Google test ads](https://developers.google.com/admob/flutter/test-ads)

"Gerçek reklam isteği yok" burada gerçek reklam birimine/production talebine izin
verilmemesidir. SDK, UMP ve test reklamının ağ iletişimi devam eder. Test modunun
telemetry veya bütün üçüncü taraf veri kullanımını kaldırdığı iddia edilmeyecek.

### Reklam karar matrisi

| Durum | İzole QA Release | Normal production |
| --- | --- | --- |
| Authorized + UMP tamam + canRequestAds | Yalnız resmî test birimi; mevcut izinli karar mantığı | Mevcut davranış korunur. |
| Denied/restricted + UMP tamam + canRequestAds | FPF-ID opt-out, PPT disabled ve konum kontrolü başarılıysa NPA test isteği | Kapalı kalır. |
| NotDetermined/unknown/hatalı snapshot | Reklamsız | Mevcut davranış. |
| UMP tamamlanmadı/canRequestAds=false | SDK init/preload yok | Mevcut davranış. |
| Native kontrol/QA kimlik doğrulaması başarısız | Reklamsız; production fallback yok | Deney etkinleşmez. |

Native QA kontrolü tamamlanıp izin revision'ı tekrar kontrol edilmeden yeni SDK
başlatma veya aday preload yapılmamalı. Başarılı SDK initialize bir kez paylaşılmalı.
Denial görülünce mevcut oturum NPA kilidi korunmalı; PPT'nin daha sonra güvenle
geri çevrilebildiği varsayılmamalı. SDK başladıktan sonra deny olursa sonraki isteğe
geçmeden kontroller uygulanmalı. Eski cache dispose edilmeli, generation/revision
uyumsuz geç callback'ler kullanılmamalı. Zaten başlamış SDK'yı unload ederek bütün
veri işlemeyi geri alma garantisi yok.

Coarse location kontrolü, SDK'nın uygulamanın konum izni üzerinden otomatik yaklaşık
konum toplamasına yöneliktir; IP türetimini veya bütün konum kullanımını kapattığı
iddia edilmemeli. PPT kişiselleştirme tedavisidir; genel tracking-off anahtarı
değildir. UMP/TCF/GPP sinyalleri korunmalı, uygulama tarafından uydurulmamalı.
[GMA RequestConfiguration](https://developers.google.com/admob/ios/api/reference/Classes/GADRequestConfiguration.html)
[PPT enum](https://developers.google.com/admob/ios/api/reference/Enums/GADPublisherPrivacyPersonalizationState.html)

## QA AdMob/UMP bağlamı

Ayrı Bundle ID için ayrı AdMob QA uygulama kaydı ve QA'ya özgü GDPR/IDFA/ABD
mesajları önerilir. QA kaydında uygulamaya ait gerçek reklam birimi oluşturulmasına
gerek yok; yükleme yalnız Google sample birimini kullanır. QA AdMob App ID yalnız
QA Info.plist'ine bağlanır; mevcut production App ID/ad unit ve Android kayıtları
değişmez. Yeni panel işlemlerinin tamamı ayrıca onay gerektirir.

Sample AdMob App ID kullanmak, production'a ait GDPR/IDFA mesajlarının aynı şekilde
gösterileceği anlamına gelmez. UMP mesajları yapılandırılmış AdMob App ID'ye
bağlıdır. Ayrı QA kimliğinin gerçek bölgesel akışı için bu panel eşleşmesi
doğrulanmadan "production UMP test edildi" denmemeli.
[Google UMP iOS](https://developers.google.com/admob/ios/privacy)

Üretim paneline hiç dokunmadan QA mesajları oluşturulabilir; yeni QA kaydının hazır
olduğu veya mesajların yayımlandığı bu raporda iddia edilmiyor. Gerekirse ilk test
reklamsız tanılama ile durur; UMP hatası izin kabul edilmez.

## Tanılama ve Ad Inspector

Bellek içi, sınırlı QA tanı ekranı TestFlight QA'da açılabilir: Bundle/varyant,
SDK sürümleri, ATT ve UMP durumları, canRequestAds, NPA/PPT/FPF kontrol sonuçları,
revision/generation, yükleme/gösterim hata kodları ve cooldown. Ham IDFA/IDFV,
TCF/GPP dizeleri, cihaz hash'leri veya kullanıcı verileri gösterilmemeli/gönderilmemeli.

Ad Inspector yalnız Google'ın test cihazlarında açılır. Mevcut kod release'de test
cihazı listesini kaldırdığı için gerekirse yalnız doğrulanmış QA varyantına özgü
kayıt yolu eklenir; normal release koruması kaldırılmaz.
[Google Ad Inspector](https://developers.google.com/admob/flutter/ad-inspector)

**Kısıt:** Inspector SDK içinden manuel reklam yükleme sunabilir. Uygulamanın
`loadInterstitial` allowlist'i bu iç çağrıları otomatik engellediği varsayılamaz.
Sadece resmî test birimi şartıyla uyumlu kullanım garanti edilemiyorsa ilk QA
Release'de Inspector kapalı tutulmalı; tanılama ekranı açık kalmalı. Belgelenmiş
bir read-only Inspector modu varsayılmamalı. Inspector'ın kullanıma alınması,
gerçek birim taleplerinin oluşmadığını ayrıca doğrulama kabul kriterine bağlıdır.

## Ayrı Codemagic taslağı (henüz oluşturulmadı)

Önerilen ad: `ios-denied-qa-testflight`. Elle başlatılır; production, screenshot
ve imzasız compile workflow'ları değişmez. QA kaynak SHA'sı ve sadece QA signing
profili doğrulanır. Flutter 3.38.10, doğrulanmış GMA/UMP sürümleri ve uygun Xcode
kullanılır. QA scheme Release/AOT derlenir; genel Swift DEBUG açılmaz.

QA'ya ait App Store distribution provisioning profile ve Apple Distribution
sertifikası kullanılır; Development/Ad Hoc değil. Export options'ta
`testFlightInternalTestingOnly=true` zorunlu, production'a review gönderimi kapalı
olmalı. Apple bu tür build'leri yalnız internal test gruplarıyla sınırlar; dış
teste/müşterilere gönderilemez. Export ve yükleme sonrasında internal işaretinin
varlığı doğrulanmadan koruma başarıyla uygulanmış sayılmayacak.
[Apple internal testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/)
[Apple distribution](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases/)

Codemagic bu export anahtarını `xcode-project use-profiles` özel export seçenekleri
üzerinden destekliyor. İlk aşamada otomatik publishing yerine doğrulanmış QA IPA
artifact'i hazırlanıp ayrı yükleme onayı beklenmesi önerilir. Sonraki yükleme yalnız
QA App Store Connect kaydına yapılır; internal gruba atama elle yapılabilir.
`submit_to_testflight=true` otomatik olarak "internal only" anlamına gelmez ve beta
review tetikleyebilir. `submit_to_app_store=false` tek başına export koruması değildir.
[Codemagic publishing](https://docs.codemagic.io/publishing-yaml/distribution/)

Artifact kontrolleri: QA Bundle ID, scheme/Release, native QA derleme koşulu,
beklenen Dart bayrakları, sample birim, SDK sürümleri, privacy manifestler, signing
takımı/profili, izin açıklamaları ve internal-only export kaydı. QA sürüm/build
sayacı ayrı App Store Connect kaydından belirlenir; production pubspec sürümü
ve numarası bu fazda değiştirilmez.

## Apple gereksinimleri ve kullanıcı işlemleri

1. QA Bundle ID/display name onayı; ör. `com.oynika.app.adsqa` / `Oynika Ads QA`.
2. Apple Developer'da bu App ID; App Store Connect'te ayrı iOS uygulama kaydı.
3. Uygun distribution profili/sertifikası; mevcut geçerli Distribution sertifikası
   yeniden kullanılabilir, gereksiz yenisi oluşturulmaz. Sırlar Codemagic'te tutulur.
4. Yalnız yetkili internal tester hesabı/grubu; App Store Connect erişimi gerekiyorsa
   sadece QA kaydıyla sınırlandırılır. TestFlight build süresi en fazla 90 gündür.
   [Apple TestFlight](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/)
5. QA uygulamasına özgü AdMob/UMP ayarları ve test cihazı kaydının onayı.
6. Beta test açıklamasında deneyin amacı, gerçek reklam olmadığı, denied modunun
   production'a kapalı olduğu ve henüz tracking yokluğu doğrulanmadığı belirtilir.
7. ATT açıklamaları ve privacy manifestler korunur. SDK manifesti elle değiştirilmez.
   QA olması Apple gizlilik gereksinimlerinden muafiyet sağlamaz. Yeni App Privacy
   cevapları gerekiyorsa gerçek SDK verisine dayanır; test reklamı nedeniyle
   "veri toplanmıyor/tracking yok" cevabı otomatik verilmez.

Internal-only planı Apple'ın işleme/doğrulama şartlarını atlatma yöntemi değildir.
External teste geçmek ayrıca beta review ve ayrı kapsam onayı gerektirir.

## Uygulama adımları ve dosya planı

1. QA flavor/kimlik/native capability modeli ve negatif testler.
2. `ios_denied_qa.dart`, `ios_ad_policy.dart`, backend/provider ve tanılama için ayrı
   QA Release uygunluk yolu; mevcut debug yolu korunur. Gerekirse ayrı QA entrypoint.
3. iOS proje QA scheme/xcconfig ve sadece QA'da derlenen native privacy köprüsü;
   production Info.plist/kimlik ve production native davranış korunur.
4. QA test-unit backend allowlist'i; cache/revision/late callback testleri.
5. Yeni Codemagic workflow/helper ve signing/export doğrulama testleri; mevcut
   compile helper'ın Debug/production-bundle varsayımları sessizce gevşetilmez.
6. Yerel analyze ve regresyonlar; onaylı QA Release derleme; artifact incelemesi;
   ayrı yükleme onayı; internal TestFlight cihaz testi.

## Kabul kriterleri ve fiziksel test matrisi

- Normal Release/Profile/Android: QA parametreleri tek tek ve tümü verilse bile
  denied/restricted üretim yolu açılmıyor. QA kodu yanlış Bundle ID ile başlamıyor.
- QA Release: eksik native flag/yanlış kimlik/eksik test flag/yanlış ad unit reklamı
  engelliyor; authorized dahil gerçek reklam birimi yükleme kabul edilmiyor.
- ATT authorized/denied/restricted/notDetermined; GDPR gerekli/değil,
  kabul/ret/özel tercihler; ABD tercihleri; offline/UMP hatası.
- Native kontrollerin sırası ve readback; init sırasında revoke; eski cache ve geç
  callback'ler; uygulamanın yeniden açılması/arka plan; aynı SDK bir kez init.
- 90 saniye dört oyunda ortak; gerçek oyun/tur sonu fırsatları, hazır reklam yokken
  navigasyon, double-show engeli ve manuel QA'nın sayaçları değiştirmemesi.
- TestFlight'ta QA ve App Store uygulaması yan yana; üretim verisine dokunulmuyor.
- SDK13.13.0/UMP3.1.0 gerçek arşivde doğrulanıyor; tüm yeni Release QA kontrolleri
  native olarak derleniyor; sadece Debug PASS buna kanıt sayılmıyor.
- Gerçek restricted durumu cihazda üretilemiyorsa yalnız mock sonucu raporlanır.
  QA Release'de bölge zorlaması gerekiyorsa yalnız QA+test cihazı için ayrı, açık
  kontrol tasarlanır; production ve mevcut debug kontrolü genişletilmez.

Test reklamının görünmesi entegrasyonun işlediğini gösterir; IDFA dışındaki
tanımlayıcılar, telemetry ve alıcı amaçları açısından tracking yapılmadığını veya
Apple production onayını kanıtlamaz. Bu çalışma yalnız kapalı QA testine geçiş
içindir; denied production reklamlarını açma kararı değildir.

## Bu oturumun sınırı

Yalnız bu plan ve Faz 3.2 rapor güncellemesi yazıldı. Üretim/QA kaynak kodu,
Codemagic yapılandırması, Android, main ve reklam davranışı değiştirilmedi.
Commit/push/build, sertifika/profil/App ID oluşturma, AdMob panel değişikliği,
TestFlight yükleme veya mağaza gönderimi yapılmadı. Uygulama için açık onay bekleniyor.
