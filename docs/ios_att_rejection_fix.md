# iOS ATT — Apple 5.1.2(i) ret düzeltmesi

Tarih: 8 Aralık 2026. Başlangıç checkpoint'i: `6b9932d`.
Bu belge uygulanmış kaynak değişikliklerini, otomatik kanıtları ve henüz cihazda
doğrulanmayan adımları ayırır. Commit/push/build/yayın yetkisi kullanılmadı.

## Bulgular ve karar

Başlangıçta google_mobile_ads **9.2.0** kullanılıyordu. iOS reklam isteği
`nonPersonalizedAds: true` olarak sabitti; ATT açıklaması/framework bağlantısı
ve durum okuması yoktu. iOS Publisher First-Party ID kapalıydı.
UMP zaten her açılışta güncelleniyor, gerekli formları gösteriyor ve gizlilik
seçenekleri required olduğunda Ayarlar'da giriş noktası sağlıyordu.

Kullanıcının AdMob'da GDPR ve iki dilli IDFA mesajlarını yayımladığı bilgisi esas
alındı; panelin bu görevde bağımsız erişimle doğrulandığı iddia edilmiyor.

ATT izni olmayan iOS kullanıcısında reklam göstermeme seçeneği uygulanmıştır.
Bu, istenen “takip içermeyen reklam güvenle sağlanamıyorsa reklam gösterme”
koludur. NPA'nın kendisi tüm ölçüm/kimlik işleme veya tracking için garanti değildir.
ATT reddi, GDPR reddi ve `canRequestAds` birbirinin yerine kullanılmaz.

## İzin akışı

1. Splash/oyun UI'ından bağımsız mevcut başlatma noktasında UMP güncellenir.
2. `loadAndShowConsentFormIfRequired` tamamlanır. Google UMP gerekli GDPR/IDFA
   açıklamasını ve sistem ATT isteğini yönetir. Uygulama ikinci bir
   `requestTrackingAuthorization` çağrısı yapmaz.
3. iOS kanalından **yalnızca ATT durumu ve oturum içi rıza revizyonu** okunur.
   `ATTrackingManager.trackingAuthorizationStatus` kullanılır; IDFA okunmaz.
4. iOS'ta başarılı güncelleme/form tamamlanması + UMP `canRequestAds` + ATT
   authorized koşulları birlikte aranır. `ConsentStatus.obtained` kişiselleştirme
   kararı olarak yorumlanmaz.
5. Publisher First-Party ID kapatma çağrısı beklenir; başarılı olmadan SDK
   başlatılmaz. SDK initialization Future'ı tekilleştirilir; hata sonrası yeniden
   denenebilir. Zaman aşımına uğrayıp hâlâ süren native başlatma ikinci kez çağrılmaz.
6. iOS isteğindeki zorunlu NPA kaldırılmıştır. `AdRequest()` kullanılır; bu
   “kişiselleştirmeye otomatik izin” anlamına gelmez. Google SDK yerel UMP/TCF
   sinyallerini okuyarak izin verilen modu seçer. Purpose/vendor koşulları
   gerçekleşmezse NPA/limited/no-fill kararı Google'a aittir.
7. Yükleme öncesi, yükleme sonucu ve gösterim öncesinde uygunluk yeniden
   kontrol edilir. ATT veya IAB rıza sinyalleri değişirse eski reklam bırakılır.
8. Gerçek arka plan geçişinde iOS reklam önbelleği ve ready durumu geçersizleşir;
   dönüşte UMP yeniden değerlendirilir. UMP/ATT penceresinin geçici inactive/resumed
   olayı yeni izin isteği döngüsü oluşturmaz. Android'in mevcut resume/retry
   davranışı korunur.

`GADDelayAppMeasurementInit=true` iOS Info.plist'e eklendi. Bu başlangıç
ölçümünü erteleme yapılandırmasıdır; cihazda ağ/SDK ölçümü yapılmadığından
“hiç veri paketi gönderilmedi” garantisi değildir. UMP izin mesajını almak için
kendi ağ iletişimini yapar. Daha önce başlatılmış SDK'yı kapatan bir API
eklenmedi; geri alma sonrası uygulama yeni reklam isteklerini ve eski reklam
gösterimlerini engeller. Google SDK'nın tüm iç telemetrisi kaynak kodumuzdan
bağımsız olarak cihaz/ağ testi ve SDK belgeleriyle ayrıca doğrulanmalıdır.

## Reklam karar matrisi

| Platform / durum | SDK ilk başlatma ve yeni istek | Kişiselleştirme |
|---|---|---|
| iOS, UMP süreci sürüyor/hatalı/çevrimdışı | Yok | Yok |
| iOS, ATT notDetermined/restricted/denied/unknown | Yok | Yok |
| iOS, ATT authorized; UMP canRequestAds false | Yok | Yok |
| iOS, ATT authorized; UMP tamam; canRequestAds true; bölgesel tam izin | Var | Google TCF/vendor koşulları uygunsa mümkün |
| iOS, ATT authorized; özel/kısmi GDPR tercihleri; canRequestAds true | Var | SDK yalnızca izin verilen modu seçer; uygulama zorlamaz |
| iOS, GDPR gerekmeyen bölge | Yine ATT + UMP tamamlanması gerekir | Google/bölgesel cihaz ve panel kısıtlarına bağlı |
| Android | Önceki UMP ve reklam davranışı | Önceki davranış korunur |

iOS'ta önceki oturum rızası SDK tarafından geçerli sayılsa bile **başarısız yeni
güncelleme/formdan sonra reklam başlatılmaz**. Android'in önceki geçerli rıza
durumuyla hata dayanıklılığı korunmuştur. Hiçbir izin hatası oyunları engellemez.
Tur sonu doğal geçişler, 90 saniyelik ortak sınır, QA test birimleri ve üretim
AdMob kimlikleri değiştirilmedi. Canlı reklamlarla test yapılmadı.

## Native iOS hazırlığı

- `NSUserTrackingUsageDescription`: İngilizce fallback + `tr.lproj` ve
  `en.lproj/InfoPlist.strings` içinde kullanıcının verdiği birebir açıklamalar.
- Xcode projesinde AppTrackingTransparency.framework bağlantısı ve lokalize
  InfoPlist.strings Resources kaydı eklendi.
- Yeni Dart bağımlılığı veya ATT istem paketi eklenmedi.
- SDK PrivacyInfo.xcprivacy dosyaları değiştirilmedi. Paket sürümü, bundle ID,
  build numarası, orientation checkpoint'i ve oyun kodları korunuyor.
- Native kanal ATT + IABTCF/IABGPP/IABUSPrivacy sinyallerindeki değişimi cihaz
  belleğinde izler. TC string ve kullanıcı tanımlayıcılarını Dart'a/loga göndermez.
- QA tanılamasında yalnızca ATT durum etiketi gösterilir; ham rıza dizeleri
  ve reklam tanımlayıcıları gösterilmez. Normal üretimde QA girişi gizli kalır.
- Production'da ortam değişkeninden test cihazı listesi alınması kapatıldı.
  Coğrafya zorlama yalnızca debug koşulunda; consent reset çağrısı eklenmedi.
  Açık QA/test-mode define'ları mevcut işlevlerini korur; mağaza derlemesine verilmemelidir.

## Gizlilik ve geri alma

Mevcut Ayarlar → Reklam gizlilik seçenekleri, UMP requirement **required**
olduğunda görünür ve `showPrivacyOptionsForm` açar. Form açılırken yüklenmiş
reklam bırakılır; kapanınca yeni sinyallerle karar verilir. ATT izni uygulama
içinde tekrar sorulmaz; iOS Ayarlar → Gizlilik ve Güvenlik → Takip veya Oynika'nın
uygulama ayarlarından değiştirilir. Sistem izinleri kısıtlıysa seçenek bulunmayabilir.

`docs/privacy.html` ve `docs/privacy-en.html` yerelde güncellendi; henüz GitHub
Pages'e yayımlanmadı. Geliştirici adı, destek adresi, destek yazışmalarının talep
çözümünden sonra en fazla 6 ay saklanması ve Android açıklamaları korunur.

## App Store Connect App Privacy önerileri

Yeni izinli kişiselleştirme yolu nedeniyle uygulama düzeyinde “tracking yok”
yanıtı uygun değildir. Kullanıcıların bir bölümü izin vermese de form, uygulamanın
izinli kullanıcılar için bütün uygulamalarını kapsar. Aşağıdaki tablo otomatik
form doldurma değildir; native arşiv Privacy Report ve gerçek reklam partnerleriyle
son kontrol gereklidir.

| Veri | Amaç önerisi | Linked | Tracking | Kanıt / kalan doğrulama |
|---|---|---|---|---|
| Device ID | Third-Party Advertising, Analytics | Yes | **Yes** | İzinli IDFA yolu artık açık; GMA'nın Device ID Tracking Yes manifesti göz ardı edilmemeli. First-party ID kapalı olması IDFA'yı kapatmaz. |
| Coarse Location | Third-Party Advertising; kullanılıyorsa Analytics | Kimlikle ilişkilendiriliyorsa Yes; henüz kesin değil | Hedefleme/çapraz uygulama ölçümüne bağlanıyorsa Yes; henüz kesin değil | GMA IP kaynaklı yaklaşık konum işleyebilir. İzinli kişiselleştirmede No varsayılmamalı; panel/SDK Privacy Report doğrulaması gerekir. |
| Product Interaction | Third-Party Advertising, Analytics | Kimlikle ilişkilendiriliyorsa Yes; doğrulanmalı | Çapraz uygulama reklam hedefleme/ölçümü için kullanılıyorsa Yes | SDK reklam/uygulama etkileşimleri; tüm kayıtların kullanıcıyla bağlantısı kaynak kodundan çıkarılamaz. |
| Advertising Data | Third-Party Advertising, Analytics | İzinli reklam kimliğiyle ilişkilendiriliyorsa Yes | Kişiselleştirme/çapraz uygulama ölçümünde Yes | Görülen/etkileşilen reklamlar. Partner bazlı kullanım doğrulanmalı; genel No seçimi desteklenmez. |
| Crash Data | Analytics; SDK reklam amacıyla da kullanıyorsa Third-Party Advertising | Google non-user-related crash logs açıklaması için No önerisi | No yalnızca reklam profiliyle birleştirilmediği doğrulanırsa | SDK belge beyanı ile arşiv manifestini karşılaştırın; bu uygulamada bağımsız Crashlytics yok. |
| Performance Data | Analytics, Third-Party Advertising | Yes önerisi (Google user-associated performance data açıklaması) | Çapraz uygulama bağlantısı kesinleşmedi; formdan önce doğrulanmalı | SDK performans ve reklam paylaşımı beyanı, tek başına her kaydın tracking olduğunu kanıtlamaz. |

Özel mediation grubu olmadığı kullanıcı bilgisidir; uygulamada yeni mediation
adapter'ı eklenmedi. AdMob ATP/RTB iş ortaklarının listesi ve izin kapsamı panelden
son kez kontrol edilmeli. 199 partnerin tüm veri kullanımları bu kaynak incelemesiyle
doğrulanmış değildir. Onaylı kullanıcıda kişiselleştirme bulunduğundan Device ID
Tracking **Yes** somut öneridir; diğer belirsiz sütunlar tahminle doldurulmamalıdır.
SDK manifestinden Tracking Yes işaretlerini silmeyin.

## Gerçek iPhone / Mac test planı ve engeller

Windows üzerinde iOS derlemesi veya ATT ekranı test edilmedi. Şunlar bekliyor:

1. Mac/Xcode: pod install, Runner archive, framework ve InfoPlist.strings'in
   `.app` içinde bulunduğu; TR/EN sistem dilinde doğru açıklama; SDK Privacy Report.
2. Yeni test kurulumu: sistemde “Allow Apps to Request to Track” açıkken UMP
   IDFA mesajı ve tek ATT penceresi. Önceden yanıt verilmiş cihazda pencereyi
   tekrar beklemeyin; yalnızca test cihazında temiz kurulum kullanın.
3. ATT Allow/Ask App Not to Track; sistem restricted/notDetermined; gerekli
   tüm oyunların reklamsız açılması ve sensör/orientation regresyonu.
4. Debug/test-device build ile AEA coğrafyası: kabul, ret, özel/vendor tercihleri;
   AEA dışı: gerekli olmayan GDPR formunun gösterilmemesi. Bu testlerin gerçek
   panel mesajını ve TCF sonucunu doğruladığı otomatik mock testleriyle karıştırılmamalı.
5. İnternet yok/hata → oyunlara erişim; kontrollü retry; iOS'ta SDK/preload yok.
6. İzinli reklam yüklüyken iOS ayarlarından ATT'yi geri alıp dönme; eski reklamın
   gösterilmemesi. Aynı kontrol UMP privacy options ile yapılmalı.
7. Test reklamlarıyla tur sonu, hata/no-fill, kapanış navigasyonu ve tekrar
   başlatmada tek initialization. Gerçek reklamlara test tıklaması yapmayın.
8. Ret alan **Build 6 değişmedi**. Kod, politika yayını ve App Privacy bilgileri
   onaylandıktan sonra ileride yeni build numarasıyla ayrı bir derleme gerekir.
   Bu görevde sürüm artırılmadı ve build başlatılmadı.

## İngilizce Review Notes taslağı

> This update addresses Guideline 5.1.2(i). Oynika now uses Google's User Messaging
> Platform to present the applicable regional consent messages and the configured
> IDFA explanation, followed by Apple's system App Tracking Transparency prompt
> when the system permits it and the authorization status is not determined.
> The app does not make a duplicate ATT permission request.
>
> On iOS, advertising initialization and ad requests are gated on completion of
> the consent flow, UMP eligibility and ATT authorization. If ATT is denied or
> restricted, this version does not request ads. All four games remain free and
> fully available regardless of the user's permission choices. Where authorized,
> Google applies the applicable regional consent signals to ad serving.
>
> To test, launch a fresh installation while tracking permission requests are
> enabled in iOS Settings. The GDPR message is region dependent; its absence
> outside applicable regions is expected. ATT also does not reappear after a prior
> system decision. Required privacy options are available in Oynika Settings;
> ATT permission can be changed in iOS Settings. No account or payment is required.

Göndermeden önce bu taslağı gerçekten doğrulanmış yeni build numarası, cihaz ve
test sonuçlarıyla tamamlayın. Test edilmeyen ekranın çalıştığını Apple'a yazmayın.

## Resmî kaynaklar

- [Google Flutter IDFA / UMP ATT](https://developers.google.com/admob/flutter/privacy/idfa)
- [Google Flutter UMP](https://developers.google.com/admob/flutter/privacy)
- [Google TCF entegrasyonu](https://support.google.com/admob/answer/9760862?hl=en)
- [Google reklam sunum modları](https://developers.google.com/admob/ios/privacy/ad-serving-modes)
- [Google iOS SDK veri beyanı](https://developers.google.com/admob/ios/privacy/data-disclosure)
- [Apple Tracking ve ATT](https://developer.apple.com/app-store/user-privacy-and-data-use/)
- [Apple App Privacy](https://developer.apple.com/app-store/app-privacy-details/)
- [Google hangi mesajların gösterileceği](https://support.google.com/admob/answer/10114020)

Google UMP/IDFA belgeleri form sırasını ve ATT reddinde IDFA'nın istekten
çıkarıldığını açıklar; biz reddeden kullanıcı için daha sıkı reklamsız kolu
uyguluyoruz. Google TCF belgesi TC sinyalini SDK'nın yerel depodan otomatik
okuduğunu açıklar. Kaynaklar 8 Aralık 2026'da kontrol edildi.

AEA'daki ilk açılışta GDPR mesajı ATT öncesindeki açıklama olabilir; ayrıca
ayrı bir IDFA açıklayıcı ekranını her kullanıcıda beklemeyin. Google bölge,
önceki tercih ve panel hedeflemesine göre mesajı seçer.

## Değişen dosyalar

Üretim reklam akışı ve yaşam döngüsü:

- `lib/core/ads/google_ads_backend.dart`
- `lib/core/ads/ads_service.dart`
- `lib/core/ads/ads_diagnostics.dart`
- `lib/core/ads/ios_tracking_consent.dart` (yeni)
- `lib/app/app.dart`

iOS ve metinler:

- `ios/Runner/Info.plist`
- `ios/Runner/AppDelegate.swift`
- `ios/Runner.xcodeproj/project.pbxproj`
- `ios/Runner/tr.lproj/InfoPlist.strings` (yeni)
- `ios/Runner/en.lproj/InfoPlist.strings` (yeni)
- `docs/privacy.html`, `docs/privacy-en.html`
- `docs/ios_att_rejection_fix.md` (bu rapor)

Testler:

- `test/google_ads_initialization_test.dart`
- `test/ios_att_consent_test.dart` (yeni)
- `test/ios_att_backend_test.dart` (yeni)

## Otomatik doğrulamanın kapsamı

Yeni testler native ATT durumu okuma, dört ATT durumu, ilk açılış/form bekleme,
GDPR ret/özel tercihler/AEA dışı simüle SDK kararları, hatalı UMP formu,
önceki rıza olsa da iOS offline fail-closed, Android önceki rıza fallback,
yükleme/gösterim sırasında rıza revizyonu, arka plan/yeniden açılma,
tekrarlanan preload/initialization ve kaynak içi iOS bağlarını kapsar.
Mevcut dört oyunun, sensörlerin, navigasyonun ve reklam yokken devam etmenin
regresyon testleri korunur. Mock bölge senaryoları Google sunucularının gerçekten
o bölge formunu gösterdiğini veya üçüncü tarafın veriyi nasıl işlediğini kanıtlamaz.

Paket dosyasındaki podspec Google-Mobile-Ads-SDK `~> 13.11` ister; bu yeni bir
arşivde tam hangi native sürümün çözüleceğini kanıtlamaz. Önceki IPA'daki
13.12.0 / UMP 3.1.0 bilgisi yeni arşive otomatik taşınmış sayılmamalı; Mac'teki
Podfile.lock ve gerçek archive tekrar incelenmeli.

Yerel statik denetimde Info.plist XML, framework/resource ID bağlantıları,
korunan AdMob App ID/SKAdNetwork/build değişkenleri, TR/EN UTF-8 dosyaları,
sayfaların yerel CSS/logo/dil bağlantıları doğrulandı. Bu bir Xcode derlemesi
veya gerçek tarayıcı/cihaz görsel testi değildir.

## Yayın öncesi kalan engeller

- Yeni ATT binary'si henüz oluşturulmadı: Build 6'ya bu değişiklikler sonradan
  eklenmiş değildir. Gönderim için ileride farklı bir build numarası gerekir.
- Gerçek iPhone'da UMP/ATT sırası, TR/EN sistem metni, izin reddi, geri alma ve
  SDK ağ davranışı doğrulanmalı. Windows testleri bunu kanıtlamaz.
- Hazırlanan politika metinleri yeni binary gönderilmeden önce canlı Pages
  adreslerinde yayımlanmalı; bu görevde yayın yapılmadı.
- App Privacy'de Device ID Tracking Yes ve diğer veri türlerinin koşullu alanları
  gerçek arşiv Privacy Report/partner ayarlarıyla tamamlanmalı. Apple formunda
  belirsiz alanları tahminen No seçmeyin.
- Üretim build'inde QA/test-mode/coğrafya define'ları bulunmamalı. AdMob mesajlarının
  doğru iOS App ID'ye ve dillere bağlı olduğu panelden son kez kontrol edilmeli.

Önceki `android/app/build.gradle.kts` signing değişikliği, `.vs/`,
`android/key.properties.example`, `store_assets/` ve responsive checkpoint'i
korundu. Responsive üretim/test dosyaları, oyun kuralları, kartlar, reklam kimlikleri,
sürüm, paket bağımlılıkları ve SDK manifestleri bu görevde değiştirilmedi.

## Son doğrulama sonuçları

- `fvm flutter analyze --no-pub`: **temiz**, 7,0 saniye.
  Kayıt: `build/att_release_check_analyze.log`.
- Matris dışındaki bütün testler: **521/521 başarılı**, 1:40.
  Kayıt: `build/att_release_check_test.log`. Checkpoint'teki 494 teste 27 test eklendi.
- Reklam/UMP/ATT hedefli paket: **77/77 başarılı**.
  Kayıt: `build/att_final_targeted.log`.
- 40 ekranlık responsive testler ayrı süreç gruplarıyla yeniden çalıştırıldı:
  **5.904 kombinasyon = 5.212 başarılı / 692 bilinen başarısız**.
  Checkpoint Faz B'ye göre **0 yeni başarısız**, 0 eksik/ek kombinasyon,
  0 değişen hata türü. Test beklentileri değiştirilmedi.
- Matrisin Dart test grubu sonucu: 30 başarılı / 10 bilinen başarısız.
  Toplam etkin test sonucu **551 başarılı / 10 bilinen responsive başarısız grup**;
  tüm paketin tamamen yeşil olduğu iddia edilmiyor.
- Matris kayıtları `build/att_matrix_0.log` … `build/att_matrix_4.log` ve
  `build/att_matrix_secrets.log`; birleşik veri `build/att_responsive/summary.json`,
  `comparison.json` ve `combinations.csv`.
- `git diff --check`: başarılı. Git'in yalnızca LF/CRLF uyarıları var.
- Yeni Android/iOS uygulama build'i, Codemagic çalıştırması, native iPhone testi,
  App Store/Google Play gönderimi, commit ve push yapılmadı.
- Dal `main`, checkpoint `6b9932d` nedeniyle yerel remote referansından 1 commit
  ileride. Yeni ATT çalışması unstaged/untracked durumda bırakıldı. Uzak dalı
  değiştiren işlem yapılmadı.
