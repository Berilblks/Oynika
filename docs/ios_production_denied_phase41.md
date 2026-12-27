# Faz 4.1 — Varsayılanı kapalı production ATT denied hazırlığı

> Tarihsel hazırlık raporudur. Kullanıcının sonraki etkinleştirme onayıyla iki
> kapı açılmıştır; güncel davranış ve testler `ios_production_denied_activation.md`
> dosyasındadır. Aşağıdaki kapalı-kapı sonuçları hazırlık aşamasına aittir.

Başlangıç commit: `e8153d3bae8844a0430e8943e3251b51299467a0`.
Dal: `qa/ios-denied-ads`. Main değiştirilmedi.

## Teslim edilen davranış ve sınırı

Denied/restricted için ayrı `nonPersonalized` production politikası hazırlandı.
Bu ad, Apple açısından doğrulanmış takip içermeyen davranış iddiası değildir.
`verifiedNonTracking` modu yine üretilmiyor.

**Gerçek production denied reklamları etkinleştirilmedi.** İki bağımsız,
kaynak kodunda kapalı kapı var:

- Dart: `iosProductionNpaEnabled = false`.
- Swift: `private let productionNpaEnabled = false`.

Bunlar dart-define, Info.plist, environment, UMP tercihi veya QA handshake ile
açılamaz. Testlerdeki getter override'ı ve native channel double'ları yalnız
yerel otomatik senaryolar içindir. Etkinleştirme, bu rapordaki açık kontroller
tamamlandıktan sonra ayrıca onaylanacak kaynak değişikliği gerektirir.

## Politika tablosu

| Durum | Bugünkü production | Hazırlanan production yolu, iki kapı ileride açılırsa |
| --- | --- | --- |
| Authorized, tamamlanmış UMP / canRequestAds=true | Mevcut AdRequest; SDK bölgesel tercihlerle uygun modu belirler | Başlangıçta aynı davranış |
| Denied / restricted, UMP uygun | Yeni SDK başlangıcı/reklam isteği yok | Native kontroller başarılıysa NPA; mevcut production birimi |
| NotDetermined / unknown / geçersiz snapshot | Kapalı | Kapalı |
| UMP tamamlanmamış / hata / canRequestAds=false | Kapalı | Kapalı |
| FPF-ID / native PPT / konum kontrolü hatalı | Yeni reklam isteği yok | SDK başlangıcı, yükleme veya gösterim aşamasına göre fail closed |
| Denied → authorized, aynı işlem oturumu | Mevcut politika | PPT oturumluk olduğundan NPA korunur; yeni işlemde güncel izinlerle baştan değerlendirilir |
| Release QA / debug adayı | Mevcut test-only yol | Yine yalnız resmî Google test birimi; production yolu kullanılamaz |

SDK'nın `canRequestAds()` sonucu kişiselleştirme izni olarak yorumlanmıyor.
ATT reddinden TCF/GPP/depolama rızası üretilmiyor, rıza string'leri yazılmıyor.
NPA/Limited Ads seçimini Google geçerli bölgesel sinyallerle belirlemeye devam eder.

## Dar kapsamlı kaynak değişiklikleri

### Dart politika ve backend

`ios_ad_policy.dart` yeni modu ve kapalı sabiti içerir. Revision'lar
`denied:N|production-npa` / `restricted:N|production-npa` biçiminde ayrı tutulur.
Authorized önbellekle veya QA revision'larıyla karışmaz.

`google_ads_backend.dart`:

- Üretim yolunu yalnız iOS, QA olmayan backend ve açık kaynak kapısı birlikte
  sağlarsa değerlendirebilir. Varsayılan çağırıcıda kapı kapalıdır.
- Production NPA modunda `AdRequest(nonPersonalizedAds: true)` kullanır.
- UMP/form akışı tamamlanmadan ve SDK izin vermeden initialization yapılmaz.
- SDK initialization öncesi mevcut await edilen FPF-ID opt-out korunur.
- Production native ayarları SDK başlangıcından önce, her yeni yüklemeden önce
  ve gösterimden önce uygulanır/doğrulanır. Native false/exception/timeout veya
  değişmiş snapshot durumunda yeni istek/gösterim engellenir.
- Başlatılmamış SDK ile production-adayı yükleme yapılmaz. Initialization
  Future'ı tekrar kullanılmaya devam eder; kontrollü retry korunur.
- Yükleme sırasında gelen geç callback ve gösterim öncesi değişen ATT/rıza
  revision'ı reklamı dispose eder. Mevcut AdsService generation/cache ve
  yaşam döngüsü korumaları değişmedi.
- Authorized oturum denied olursa yeni istek NPA'ya geçer. Aynı işlemde geri
  izin verilmesi PPT kısıtını kaldırdığı varsayımına yol açmaz.
- QA intent ve native handshake varsa test-birimi zorlaması aynen önceliklidir;
  production kimliğine fallback eklenmedi.

`ad_units.dart` ve `ads_service.dart` değiştirilmedi. Üretim iOS birimi hâlâ
`ca-app-pub-8170413007027196/3293392996`; reklam fırsatları, Android,
oyunlar ve ortak 90 saniyelik cooldown aynıdır.

### Native iOS

`AppDelegate.swift` içinde normal Release için `configureProductionNpa`
metodu hazırlanmıştır. `DEBUG` ve `OYNIKA_INTERNAL_ADS_QA` derlemelerinde bu
metot production yapılandırmasını kabul etmez. Kapalı native sabit, doğru
Bundle ID, QA olmayan artifact, foreground uygulama ve aynı ATT/rıza
snapshot'ı birlikte zorunludur.

Native işlem:

1. `setPublisherFirstPartyIDEnabled(false)`.
2. `publisherPrivacyPersonalizationState = .disabled`.
3. `coarseLocationCollectionEnabled = false`.
4. PPT/konum ayarlarını geri okuma; Dart tarafında UMP/snapshot tekrar kontrolü.

FPF-ID API'sinin başarılı tamamlanması bütün diğer kimliklerin kapandığı
anlamına gelmez; API bütün IDFV/alıcılara ait veri kullanımını geri bildirmez.
Yeni ATT istemi, IDFA/IDFV okuyucusu, fingerprint veya kalıcı kimlik eklenmedi.
Mevcut UMP-owned ATT akışı, UserDefaults revision kapsamı ve manifestler korundu.

## Fiziksel kanıt ile yeni hazırlığın ayrımı

Kullanıcı TestFlight 1.0.1 (8)'de denied test reklamı, dört oyun, cooldown,
yeniden başlatma ve izin değişikliklerini başarılı bildirdi. Bu, Faz 3.6 QA
yolunun kullanıcı doğrulamasıdır. Bu fazdaki **normal Release native dalı**
henüz Codemagic'te derlenmedi veya iPhone'da çalıştırılmadı.

Önceki yerel doğrulanmış QA IPA ve raporlarda GMA 13.13.0 / UMP 3.1.0;
Flutter kaynağında google_mobile_ads 9.2.0 görülmüştü. Yeni arşiv
oluşturulmadığından yeni binary/SDK manifest doğrulaması yapılmış sayılmaz.
Paket güncellemesi yapılmadı.

## AdMob bulguları ve kapanmamış riskler

Aşağıdaki panel değerleri kullanıcı tarafından doğrulanmıştır; bu görevde
hesaba bağlanılmadı ve panel ayarı değiştirilmedi.

| Bulgu | Sağladığı bilgi / kalan risk |
| --- | --- |
| Programmatic Limited Ads açık | ATT denied isteğinin otomatik Limited Ads olduğu anlamına gelmez. Google bu modda sahte trafik önleme depolaması ve reklam iletimi için IP kullanımı açıklıyor. |
| Tam IP paylaşımı kapalı | IP'nin ağ iletişiminde veya sunucu tarafında hiç kullanılmadığını kanıtlamaz. |
| Birinci taraf kimlikler açık | Uygulamadaki SDK opt-out korunur; ama bu tek ayarın bütün IDFV/RTB paylaşımını kapattığı belgelenmiş değil. |
| App analytics / kullanıcı anketleri kapalı | İlgili isteğe bağlı zenginleştirme özellikleri kapalı; tüm SDK telemetry'sinin kapandığı anlamına gelmez. |
| RTB kreatif rıza kontrolü açık | Olumlu bir GDPR/LGPD filtresi; her vendor'ı yakalama veya bütün bölgelerde Apple tracking uyumu garantisi değil. |
| IAB TCF özel özellik 2 kapalı | İlgili rıza kapsamını daraltır; tüm alıcıların fingerprint uygulamadığını tek başına kanıtlamaz. |
| 198 GDPR ortağı / 407 yetkili alıcı, veri toplama izni | Alıcıların toplama ve ölçüm amaçları incelenmeli. Toplama izni tek başına tracking gerçekleştiğini de tracking olmadığını da göstermez. |
| Özel mediation / şelale yok | Ayrı native adapter'lar yönünden daha küçük kapsam; RTB alıcıları ve kreatif içi üçüncü taraflar yok sayılmaz. |
| Yeni sertifikalı kaynaklara otomatik izin | İleride alıcı kapsamı değişebilir; mevcut sayılar sabit bir gizlilik allowlist'i değildir. |

Google ATT reddinde IDFA olmadan reklam isteğini destekler. Buna karşılık:

- NPA, bütün veri toplama/ölçümü kapatmaz.
- PPT kişiselleştirmeyi sınırlar; tek başına üçüncü taraf reklam takibini
  yasaklayan genel bir anahtar değildir. NPA ile birlikte kullanılması bu
  ayarların kapsamını genişletir, fakat tüm alıcılar için mutlak kanıt oluşturmaz.
- Google, IDFV'nin RTB talebine isteğe bağlı paylaşılabileceğini açıklıyor.
- IDFV'nin aynı sağlayıcı kapsamındaki analitik kullanımı ile başka şirket
  verilerine bağlanması farklıdır. İkincisi reklam hedefleme/ölçüm amaçlıysa
  ATT açısından değerlendirilmelidir. Fingerprinting Apple tarafından yasaktır.
- Toplu ölçüm ve sahte trafik önleme otomatik olarak tracking sayılmaz; gerçek
  eşleştirme amacı ve üçüncü taraf kullanımı belirleyicidir.

## Etkinleştirmeden önce somut kabul kriterleri

1. **IDFV ve talep kaynakları:** Publisher data / bidding sources alanlarında
   iOS'a uygulanan kimlik paylaşım kapsamı ve alıcı amaçları doğrulanmalı.
   SDK FPF opt-out'u bütün IDFV kullanımı için genel opt-out sayılmamalı.
   Denied trafiğin kullanıcı/cihaz bazlı başka şirket verileriyle reklam
   hedefleme/ölçüm için eşleştirilmediği, etkin kaynaklar ve belgeleri üzerinden
   değerlendirilmelidir. Her tanımlayıcının yokluğu şart koşulmuyor; kullanım
   kapsamının Apple tracking tanımına uymaması gerekiyor.
2. **Alıcı kapsamı:** NPA/PPT/ATT sinyallerinin izin verdiği veri kullanımı,
   non-Google talep ve kreatif vendor'ları için incelenmeli. RTB rıza filtresi
   özellikle EEA/UK/İsviçre/Brezilya kapsamındadır; Türkiye için genel ATT
   güvencesi yerine geçmez. Yeni alıcıların otomatik eklenmesi de değerlendirilir.
3. **Android'i koruma:** Hesap genelindeki kimlik/partner/PLA ayarları bu
   çalışmada değiştirilmez. Gerekli bir kısıtlama yalnız iOS'a uygulanamıyorsa
   etkisi ayrıca onaylanana kadar production kapısı kapalı kalır.
4. **Bölgesel testler:** QA'daki `ConsentStatus.notRequired` senaryosuna ek
   EEA kabul, ret ve özel tercihler; ABD opt-out; UMP hata/offline; denied ve
   restricted durumları kontrol edilmeli. CanRequestAds=false iken istek yok;
   true iken NPA/Limited Ads ve vendor/depolama koşulları Google tarafından
   gerçek tercihlerle belirlenmeli. Rıza string'leri sahte değerlerle yazılmaz.
5. **Native production doğrulaması:** Ayrı onay sonrasında normal Release
   dalının compile, imza, nihai privacy report ve izin değişikliği davranışı
   doğrulanmalı. Test reklamının görünmesi veya App Privacy Report'ta sorun
   görülmemesi sunucu tarafı eşleştirme yapılmadığının kanıtı değildir.
6. **Etkinleştirme onayı:** Yukarıdaki değerlendirmeler, App Privacy ve politika
   güncellemesi tamamlanınca Dart ve Swift kapıları birlikte, ayrı onayla
   açılabilir. Mevcut QA flag'leri bu amaçla kullanılmaz. Destek cevabı tek
   zorunlu yöntem değil; belgelerle veya panelde kesinleştirilemeyen alıcı/IDFV
   davranışı varsa uygun açıklama elde edilene kadar kapılar açık bırakılamaz.

Bu nedenle **mevcut bilgiler tüm gerçek reklam talebi için koşulsuz tracking
uyumluluğu onayı vermeye yetmiyor**. Engel SDK'nın denied reklamı teknik olarak
desteklememesi değil; alıcı/kimlik ve bölgesel kullanım kapsamının eksik
doğrulanması. Hazırlık bu doğrulama olmadan gelir getiren yolu açmaz.

## Gizlilik politikası ve App Privacy

Türkçe/İngilizce sayfalar, hazırlanan özelliği ve mevcut production'da kapalı
olduğunu eş anlamlı açıklar. İleride etkinse bölgesel rıza, canRequestAds ve
gizlilik kontrolleri koşuluyla NPA istenebileceği; bunun sıfır veri toplama
anlamına gelmediği eklendi. FPF opt-out / IDFV ayrımı açıklandı.
Dil/CSS bağlantıları, iletişim bilgileri ve Android açıklaması korundu.
GitHub Pages'e yayın yapılmadı. Kapılar ileride açılırken "kapalı" açıklaması
son sürümün gerçek davranışına göre tekrar güncellenmelidir.

SDK manifestleri değiştirilmedi. GMA'nın genel Device ID Linked/Tracking=Yes
bildirimi yok sayılmaz; runtime denied tracking kanıtı olarak da okunmaz.
Authorized kişiselleştirilmiş yol korunacağından App Privacy Device ID
Tracking beyanını sırf bu hazırlık nedeniyle No yapmak desteklenmiyor.
Coarse Location, Advertising Data, Product Interaction, Crash/Performance ve
Other Diagnostic Data son production arşivi/etkin özelliklerle incelenmeli.
Google'ın genel açıklaması ile manifestteki linked/purpose alanları nihai
App Privacy formuna körlemesine aktarılmaz. Veri kullanımının kullanıcı
tercihine göre değiştiği politika ve Review Notes'ta açıklanabilir.

## Testler

Flutter analyze temiz; Python helper/production izolasyon regresyonları
203/203 PASS. Yeni backend/politika testleri test doubles ile hazırlanan
yolun sırasını ve hata durumlarını doğrular; gerçek reklam isteği göndermez.

Genel Flutter regresyon koşusu **643/643 PASS** tamamlandı (2 dakika 41 saniye).
Bu koşuya yeni production backend/politika kapsamındaki 15 test de dahildir.
5.904 kombinasyonluk `responsive_matrix_test.dart` yeniden çalıştırılmadı;
UI/oyun/yerleşim kodu değiştirilmedi. Diğer test dosyaları koşuya dahil edildi.
Mevcut test silinmedi, atlanacak şekilde değiştirilmedi veya beklentisi gevşetilmedi.

Yeni kapsam: kapalı iki gate; production denied/restricted NPA; native/FPF
hatası; unresolved ATT; UMP ret/offline; izin değişimi; geç callback/cache;
authorized → denied → authorized; SDK initialization'ın tekliği; QA test
birimi izolasyonu; Android değişmezliği. İlk yeni offline testindeki beklenen
hata sınıfı SDK'nın dönüştürdüğü `FormError` olacak şekilde düzeltildi. Analyze
uyarısı olan eksik test bloğu da düzeltildi; işlev kaldırılmadı.

Loglar (Git dışında): `build/phase41_analyze.log`, `build/phase41_general.log`,
`build/phase41_python.log`, `build/phase41_targeted.log`.

## Değişen dosyalar ve Git

1. `lib/core/ads/ios_ad_policy.dart`
2. `lib/core/ads/google_ads_backend.dart`
3. `ios/Runner/AppDelegate.swift`
4. `docs/privacy.html`
5. `docs/privacy-en.html`
6. `test/ios_ad_policy_test.dart`
7. `test/ios_production_npa_test.dart` (yeni)
8. `docs/ios_production_denied_phase41.md` (bu rapor)

Yeni workflow, Python helper, diagnostic altyapısı, paket veya sürüm değişikliği
yok. Android, oyunlar, ad unit'ler, cooldown, signing ve Main korunur. İlgisiz
`.vs/`, `store_assets/` ve eski yerel raporlar değiştirilmedi. Stage/commit,
push, native build, Codemagic, upload veya yayın yapılmadı.

## Resmî dayanaklar

- [Google: ATT reddinde IDFA olmadan istek](https://developers.google.com/admob/flutter/privacy/idfa)
- [Google: NPA / Limited Ads ve rıza](https://developers.google.com/admob/flutter/privacy/ad-serving-modes)
- [Google: UMP ve privacy options](https://developers.google.com/admob/flutter/privacy)
- [Google: PPT ve konum kontrolleri](https://developers.google.com/admob/ios/targeting)
- [Google: PPT'nin kapsam ve sınırları](https://support.google.com/admob/answer/14323214)
- [Google: FPF ID / IDFV ve RTB](https://support.google.com/admob/answer/14199649)
- [Google: RTB rıza kontrolü](https://support.google.com/admob/answer/10285218?hl=en)
- [Google: Limited Ads / PLA](https://support.google.com/admob/answer/10105530)
- [Google: iOS veri açıklaması](https://developers.google.com/admob/ios/privacy/data-disclosure)
- [Apple: tracking, IDFV, fingerprinting](https://developer.apple.com/support/user-privacy-and-data-use/)
- [Apple: App Privacy beyanları](https://developer.apple.com/app-store/app-privacy-details/)
