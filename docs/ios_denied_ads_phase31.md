# Faz 3.1 — ATT reddinde debug QA reklam adayı

## Sonuç ve kapsam

Faz 3 değişiklikleri korundu. Denied/restricted için fiziksel cihazda denenebilen **debug QA adayı** eklendi. Bu mod doğrulanmış takip içermeyen üretim modu değildir. Normal release/profile sürümlerinde deney kapalıdır; bütün define'lar verilse bile Dart `kDebugMode` ve native `#if DEBUG` sınırları korunur.

Başlangıç HEAD cb40aa71bdc31065be987625ac4710db79ac501a. Önceki yerel raporlar, .vs/ ve store_assets/ korundu. Kimlikler, sürüm, signing, Android reklam yolu, oyunlar ve yayın ayarları değiştirilmedi.

## Adayın etkinleşmesi

Üç koşul birlikte gerekir:

- Debug Flutter derlemesi.
- `OYNIKA_ADS_QA=true`.
- `OYNIKA_IOS_DENIED_QA=true`.

Backend yalnız iOS'ta bu adayı etkinleştirir. QA zaten Google test birimini seçer. Ek backend kontrolü, deney açıkken `ca-app-pub-3940256099942544/4411468910` dışındaki bütün birimlerle yüklemeyi reddeder. Android veya üretim birimiyle deneysel istek oluşturulmaz.

`verifiedNonTracking` hâlâ etkin değildir. Deneysel politika ayrı `qaCandidate` adını ve `|qa-npa` revision etiketini kullanır. QA ekranı bunun deneysel/test amaçlı olduğunu açıkça gösterir. Hiçbir ortam değişkeni bir SDK davranışını doğrulanmış ilan etmez.

| Durum | Normal sürüm | Debug QA adayı |
| --- | --- | --- |
| Authorized + UMP izinli | Mevcut davranış | İlk durumda mevcut davranış; oturum daha önce NPA'ya geçtiyse NPA korunur. |
| Denied/restricted + UMP izinli | Reklamsız | Native kontroller başarılıysa yalnız test reklamı. |
| NotDetermined/unknown/geçersiz snapshot | Reklamsız | Reklamsız. |
| UMP tamamlanmamış, hata veya canRequestAds=false | Reklamsız | Reklamsız. |
| PPT/FPF-ID kontrolü başarısız | Reklamsız | Yeni SDK başlangıcı veya aday reklam isteği yok. |

## Yapılandırma sırası

UMP update ve gerekli formlar tamamlanır; bölgesel tercihler korunur. ATT durumu ve yerel consent revision okunur. `canRequestAds()` her durumda zorunludur; kişiselleştirme rızasına dönüştürülmez.

Aday ilk kez denied/restricted görürse oturum NPA'ya kilitlenir:

1. Mevcut `setSameAppKeyEnabled(false)` çağrısı await edilir.
2. İzin yeniden kontrol edilir.
3. Debug native kanalına beklenen ATT/rıza snapshot'ı gönderilir. Native taraf uygulamanın aktif olduğunu ve snapshot'ın hâlâ aynı olduğunu doğrular.
4. GMA requestConfiguration üzerinde `publisherPrivacyPersonalizationState = .disabled` ve `coarseLocationCollectionEnabled = false` uygulanır; PPT değeri geri okunur.
5. İzin tekrar kontrol edilir; SDK initialization tek memoized future ile yürür.
6. Aday yükleme için SDK başlangıcının tamamlanmış olması gerekir. Test birimi doğrulanır, canRequestAds/revision tekrar değerlendirilir ve `AdRequest(nonPersonalizedAds: true)` kullanılır.

Authorized oturumdan denied'e geçişte SDK zaten başlamış olabilir. Servisin memoized initialization'ı nedeniyle backend initialize tekrar çağrılmasa bile yükleme yolu, eksik PPT yapılandırmasını ilk yeni istekten önce uygular. Eski reklamlar service revision/generation kontrollerinden geçemez.

NPA oturum kilidi yetki sonradan authorized olduğunda kendiliğinden kaldırılmaz; PPT'nin oturum kapsamındaki kısıtlayıcı etkisi korunur. Uygulama işlemi yeniden başladığında politika güncel izinlerden hesaplanır. Normal authorized üretim yolu değiştirilmedi.

## Sağlanan ve sağlanmayan güvenceler

- Google ATT reddinde IDFA olmadan reklam isteğini destekler: https://developers.google.com/admob/flutter/privacy/idfa
- NPA, reklamlarda bütün veri toplamanın veya ölçümün kapatılması değildir: https://developers.google.com/admob/flutter/privacy/ad-serving-modes
- PPT kişiselleştirmeyi kapatır; evrensel tracking-off anahtarı değildir. Global istek kontrolleri SDK başlangıcından önce ayarlanmalıdır: https://developers.google.com/admob/ios/targeting
- UMP/TCF ve ABD tercihleri SDK tarafından uygulanmaya devam eder. IAB/TCF/GPP değerleri uygulama tarafından yazılmaz: https://developers.google.com/admob/flutter/privacy
- FPF ID SDK düzeyinde kapatılmaya devam eder. Hesap panelindeki açık değer gerekçe gösterilerek yerel opt-out kaldırılmadı; bu override'ın gerçek cihaz etkisi ayrıca incelenmelidir: https://developers.google.com/admob/ios/privacy/strategies
- Apple tracking tanımı IDFA ile sınırlı değildir: https://developer.apple.com/support/user-privacy-and-data-use/

Uygulama yeni IDFV, alternatif cihaz kimliği veya fingerprint üretmez/göndermez. Buna karşılık SDK'nın bütün alıcıları ve telemetry davranışının takip içermediği bu koddan kanıtlanamaz. Coarse Location API toplamasını kapatmak IP kullanımını kapatmaz. Bu nedenle aday yalnız test trafiği içindir; üretime açılmadı.

SDK'yı dispose/unload eden genel bir işlem eklenmedi. Başlamış SDK'nın oturumu, aktif reklamı veya yola çıkmış ağ isteği uygulama cache'ini bırakmakla geri alınamaz. QA bu sınırı doğrulamak içindir, yok saymak için değildir.

## Ad Inspector

Yalnız deney destekleyen QA backend için QA ekranında **Ad Inspector aç** düğmesi vardır. SDK hazır değilse, UMP/politika uygun değilse, servis başka yükleme/gösterimle meşgulse işlem yapılamaz. Normal üretim ve Android yolu için bu deney aracı etkin değildir.

Inspector'ın kapanmasından sonra servis cache'i bırakıp UMP/politikayı yeniden değerlendirir. Oyun/tur sayaçları ve 90 saniyelik cooldown değiştirilmez. Inspector ayrı SDK aracıdır; test cihazı kaydı gerekir. Hata mesajları mevcut güvenli domain/kod sınıflandırmasıyla sınırlandırılır.

Google'ın ön koşulları: https://developers.google.com/admob/flutter/ad-inspector/launch-ad-inspector

## Fiziksel cihaz kontrol listesi

Bu komut **bu görevde çalıştırılmadı**. Mac/Xcode ve geliştirme imzasıyla, ayrı onaylı debug cihaz testinde kullanılabilir; TestFlight/App Store workflow'u değildir:

```text
fvm flutter run --debug -d <iphone-device-id> --dart-define=OYNIKA_ADS_QA=true --dart-define=OYNIKA_ADS_TEST_MODE=true --dart-define=OYNIKA_IOS_DENIED_QA=true --dart-define=OYNIKA_ADMOB_TEST_DEVICE_IDS=<sdk-test-device-hash>
```

Test cihazı hash'i SDK'nın debug çıktısından veya yetkili AdMob test cihazı kaydından alınır; repoya/log raporuna gerçek kimlik eklenmez. Fiziksel cihazın test cihazı olarak tanınması ve test reklamı etiketinin görünmesi doğrulanır. Mevcut mağaza kurulumunu korumak için ayrılmış test cihazı tercih edilir; kullanıcı verisi izinsiz silinmez.

1. Mac'te GMA 13.13.0 / UMP 3.1.0 çözümlemesini ve native bridge derlemesini doğrula. `coarseLocationCollectionEnabled` GMA 13.12+ API'sidir; kullanılan native sürüm değişirse yeniden kontrol et. Bu görevde bağımlılık sürümleri değiştirilmedi.
2. QA ekranında birim türünün **test**, politika nedeninin debugTestAdsOnly/conservativeQaSession, kontrollerin FPF ID kapalı/PPT disabled/NPA olduğunu doğrula.
3. Türkiye: ATT deny; UMP gerekli değilse olmayan bir GDPR formunu hata sayma. canRequestAds sonucunu kaydet; yalnız SDK izinliyse yükle/göster.
4. Avrupa: ayrı debug test cihazı koşullarında `OYNIKA_UMP_DEBUG_EEA=true` kullanılabilir. Kabul/ret/özel amaç ve tedarikçi tercihlerini ayrı dene. Bölge zorlaması yalnız debug/test cihazında etkilidir.
5. Restricted gerçek cihazda üretilemiyorsa yalnız otomatik mock testini gerçekleşmiş say; fiziksel restricted testi yapılmış gibi raporlama. Bu durumdan kullanıcının yaşını türetme.
6. NotDetermined, global takip isteği kapalı, offline, UMP hata ve native kontrol hatasında reklam akışının kapalı kaldığını doğrula.
7. Inspector privacy bölümündeki ATT, TCF/GPP ve sunum kısıtlarını incele. Destekleniyorsa NPA/PPT sinyallerini kaydet; araçta görünmeyen sinyali görüldü diye yazma. Paylaşılan ekran görüntülerindeki kimlik ve rıza metinlerini maskele.
8. Authorized → sistem ayarlarından deny → uygulamaya dönüş: eski cache yok, yeni revision ve NPA politika; deny → authorized dönüşünde aynı QA oturumunda NPA sürmeli.
9. GDPR/ABD privacy options üzerinden tercih değişikliği ve Inspector kapanışı: cache yenilenmeli; eski callback'in reklamı gösterilmemeli.
10. İlk/sonraki tur geçişleri, tekrar oyna/ana menü, hazır reklam yokken navigasyon, dört oyunun ortak 90 saniyesi test edilmeli. Üretim reklamına tıklama/yapay trafik oluşturma.
11. iPhone ve iPad; temiz kurulum yalnız test cihazında kullanıcı onayıyla, ayrıca güncelleme senaryosu. Üretimde consent reset veya sahte IAB string kullanılmaz.
12. Native ağ/depolama incelemesi ile IDFA yokluğu, diğer tanımlayıcı/telemetry kullanımı, cookie amaçları ve devam eden SDK davranışı ayrı incelenmeli. Domain listesi veya şifreli paket sayımı sunucu tarafındaki kullanım amacını tek başına kanıtlamaz. Üretim TLS/ATS ayarları gevşetilmez.

## Testler ve dosyalar

Değişiklikler önceki Faz 3'ün üzerine eklendi:

- ios_denied_qa.dart: debug+QA+deney kapısı ve test birimi sabiti.
- ios_ad_policy.dart: açıkça doğrulanmamış QA modu ve oturum NPA etiketi.
- google_ads_backend.dart: kontrollü istek, PPT hazırlığı, init/revoke kontrolleri, Inspector çağrısı.
- ads_service.dart: yalnız QA Inspector işlemi ve kapanışta consent/cache yenilemesi.
- ads_diagnostics.dart, ads_qa_screen.dart: güvenli durumlar ve QA aracı.
- ios/Runner/AppDelegate.swift: yalnız #if DEBUG kapsamında native PPT/coarse-location kontrolleri; release/profile bu işlemi reddeder.
- ios_ad_policy_test.dart, ios_denied_qa_backend_test.dart, ads_inspector_test.dart: kapılar, NPA isteği, sıra, hata/revoke, Inspector UI/cache/sayaç testleri.

İlgili regresyon komutu sekiz dosyayı kapsar: ios_ad_policy_test, ios_denied_qa_backend_test, ads_inspector_test, google_ads_initialization_test, ios_att_backend_test, ios_att_consent_test, round_ads_test, admob_phase2_test. Son koşuda 104 test geçti; flutter analyze temiz. Mock testleri native SDK veri davranışının veya Swift derlemesinin doğrulaması değildir. İlk koşudaki yeni statik testin Windows CRLF/LF farkı ve iki lint bildirimi düzeltildi; mevcut doğrulamalar gevşetilmedi.

## Üretime geçiş engelleri

1. Native Swift/GMA köprüsü Mac/Xcode ile henüz derlenmedi ve fiziksel cihazda çalıştırılmadı. Windows analyze bunu doğrulamaz.
2. Test reklamlarının çalışması, gerçek AdMob ağındaki 407 alıcının denied/restricted veri işlemesini doğrulamaz.
3. NPA/PPT/FPF opt-out, SDK telemetry ve izin sonradan kaldırıldıktan sonraki bütün otonom davranışlar için mutlak takip yokluğu kanıtı değildir.
4. Restricted/yaşa ilişkin şartlar, Programmatic Limited Ads depolaması ve bölgesel tercihlerin gerçek sunum moduna etkisi cihaz/panel kanıtıyla değerlendirilmelidir. Panel bu çalışmada değiştirilmedi.
5. Privacy Labels, SDK manifestleri ve politika metinleri, üretim davranışı değişmeden önce aynı gerçek arşivle tekrar karşılaştırılmalıdır. Üretim denied yolu kapalı kaldığından mevcut politikalara yeni iddia eklenmedi.

Özel Google destek yanıtı bekleme koşulu eklenmedi. Resmî dokümanların desteklediği deney uygulandı; doğrulanamayan üretim yolu kapalı kaldı. Apple onayı veya mutlak güvenlik garantisi verilmez.

Commit, push, sürüm artırma, native build, Codemagic veya mağaza gönderimi yapılmadı.
