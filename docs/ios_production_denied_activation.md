# Onaylanan production ATT denied NPA desteğinin etkinleştirilmesi

Dal: `qa/ios-denied-ads`; başlangıç HEAD:
`e8153d3bae8844a0430e8943e3251b51299467a0`.
Faz 4.1 yerel değişiklikleri korunmuştur. Bu çalışma kaynak düzeyindedir;
App Store'daki sürüm veya GitHub Pages henüz güncellenmedi.

## Etkinleştirilen politika

- Dart `iosProductionNpaEnabled = true`.
- Swift `private let productionNpaEnabled = true`.
- Normal iOS Release, ATT denied/restricted ve uygun UMP sonucunda mevcut
  `ca-app-pub-8170413007027196/3293392996` birimini NPA ile kullanabilir.
- SDK başlangıcı, yükleme ve gösterim öncesi önceki NPA/PPT/FPF-ID/otomatik
  konum kontrolleri korunur. Native kontrol hatası, değişmiş snapshot veya
  canRequestAds=false durumunda yeni reklam isteği/gösterim engellenir.
- NotDetermined, unknown ve geçersiz snapshot kapalıdır. UMP form süreci
  tamamlanmadan SDK initialization veya preload yapılmaz.
- ATT reddinden TCF/GPP/rıza sonucu üretilmez. Bölgesel sinyaller SDK'ya bırakılır.
  Limited Ads ile NPA'nın aynı olduğu varsayılmaz.
- Cache revision/generation, geç callback, SDK initialization memoization,
  duraklatma/geri dönüş ve kontrollü retry korumaları sürer.
- İlk durumu authorized olan kullanıcının isteğine zorunlu NPA eklenmez;
  mevcut Google/UMP kararı korunur. Aynı işlem oturumunda denied olduktan sonra
  geri authorized olsa bile PPT oturumluk olduğundan NPA korunur. Yeni işlem
  oturumunda izinler yeniden değerlendirilir; bu sınırlama gizlenmemiştir.
- Production yolu Debug veya QA varyantına açılmaz. QA native handshake,
  test-birimi zorlaması ve production'a fallback olmaması korunur.

## Production debug koruması

Normal iOS Release rıza parametrelerinden ConsentDebugSettings çıkarılır;
constructor'a test ID'leri verilse ve EEA debug define'ı açık olsa bile
production iOS'a uygulanmaz. Mevcut Android ve QA davranışı değiştirilmez.
Uygulama kodunda consent reset çağrısı eklenmedi. SDK'nın kendi reset API'sinin
pakette bulunması ile uygulamanın production'da onu çağırması farklıdır.

## Bölgesel testlerin kanıt düzeyi

Testler kurulu google_mobile_ads codec'i ve gerçek backend Dart koduyla,
native UMP/GMA kanal yanıtları test double'ları kullanılarak çalışır. TCF/GPP
hesaplaması taklit edilmez veya uygulama tarafından yazılmaz.

| Senaryo | Yerelde doğrulanan |
| --- | --- |
| EEA kabul | Form bitmeden istek yok; SDK uygunluk verince denied için NPA |
| EEA ret, uygun reklam yok | SDK false sonucunda initialization/yükleme yok |
| EEA ret, SDK limited delivery'ye izin veriyor | SDK true sonucunda NPA kısıtları korunur; gerçek Limited Ads seçimi SDK sunucusuna aittir |
| EEA özel tercihler, uygunluk true/false | Gizlilik formu açılır, revision değişir, önceki reklam gösterilemez; yeni SDK uygunluğu uygulanır |
| ABD opt-out | UMP privacy options sonrası GPP değişimini temsil eden revision eski cache'i geçersiz kılar; izinli yeni istek NPA kalır |
| Production debug geography / reset | EEA define'ı zorlanmış ayrı testte bile debug ayarları istekten çıkarılır; uygulama reset çağırmaz |

Bu sonuçlar gerçek coğrafyada Google formunun yayımlandığı, TCF/GPP vendor
hesabının sunucuda nasıl sonuçlandığı veya bir kreatifin ne depoladığına dair
native kanıt değildir. Daha önce başarıyla tamamlanan fiziksel iPhone QA
testleri kabul edilir; yeniden istenmiyor. Bu fazdaki yeni normal Release
Swift dalı Windows üzerinde derlenmiş veya cihazda çalıştırılmış değildir.

## Apple Review Notes taslağı

Aşağıdaki metin yeni binary oluşturulup bu kaynakla eşleştirildikten sonra
kullanılmalıdır; henüz yüklenmemiş bir build için tamamlanmış native test
iddiası içermez:

> This update changes Oynika's advertising policy for users who decline App
> Tracking Transparency. All four games remain fully available regardless of
> consent choices.
>
> Google UMP handles applicable regional privacy choices separately from ATT.
> Advertising requests wait for the required consent flow and a resolved ATT
> status. Personalized advertising is permitted only where ATT authorization
> and applicable regional choices allow it.
>
> For denied or restricted ATT status, we request non-personalized ads, disable
> ad personalization through Publisher Privacy Treatment and disable
> Publisher First-Party ID and
> automatic coarse-location collection. Requests and presentations are blocked
> if the required privacy controls fail or the applicable SDK eligibility check
> does not permit them. Cached ads are invalidated when permissions change.
>
> Oynika does not read IDFA itself or implement fingerprinting or a replacement
> cross-app tracking identifier. We do not claim that non-personalized ads mean
> no data processing or no local storage. Regional storage choices remain
> subject to UMP; GDPR consent is not treated as ATT authorization.
>
> Our privacy and support pages contain no advertising or analytics scripts.
> Privacy options are accessible in Settings whenever required by UMP.
>
> To test, respond to ATT as desired, complete a round and leave its result
> screen. An interstitial may appear if ready. Ads do not appear during active
> gameplay, and a shared minimum interval of 90 seconds applies. No account or
> purchase is required. ATT can also be changed in iOS Settings.

12 Aralık ret mesajındaki web/çerez kaynağı Apple tarafından kesinleştirilmedi.
Bu nedenle "hata UMP'deydi" veya "uygulama hiç çerez/depolama kullanmaz"
iddiası yapılmaz. Önceki onay, yeni davranışa verilmiş ön onay sayılmaz.

## App Privacy kontrol listesi

| Alan | Kontrol |
| --- | --- |
| Device ID | Authorized yol korunur; GMA manifestindeki Linked/Tracking=Yes yok sayılmaz. NPA desteği gerekçesiyle genel Tracking cevabı No'ya indirilmez. |
| Coarse Location | UMP/IP ve authorized yol dahil değerlendirilir; otomatik konum opt-out'u tüm ağ/IP kullanımının yokluğu değildir. |
| Product Interaction / Advertising Data | SDK reklam gösterimleri, etkileşim ve ölçüm açıklamalarıyla eşleştirilir; NPA gerekçesiyle kaldırılmaz. |
| Crash Data / Performance Data | SDK tanılama/performance kullanımı ve nihai arşiv manifestleriyle eşleştirilir. |
| Other Diagnostic Data | GMA manifestindeki bu kategori mevcut formda ayrıca kontrol edilir. |
| Purposes | Third-Party Advertising ve Analytics SDK kullanımıyla karşılaştırılır; UMP için App Functionality de dikkate alınır. Developer Advertising/Marketing yalnız gerçekten uygulanıyorsa seçilir. |
| Linked / Tracking | Her veri türü için tüm uygulama yollarını ve üçüncü tarafları kapsamalıdır. Sadece denied yoluna göre tüm uygulamaya No denmez. |

App Store Connect'in canlı formu bu görevde açılmadı/değiştirilmedi.
Privacy Manifest dosyaları değiştirilmedi. Nihai native arşivin birleşik
privacy report'u son yayın kontrolünde kaynaklarla eşleştirilmeli.

## Gizlilik metinleri ve kalan sınırlar

TR/EN politikalarında kapalı/hazırlık ifadeleri kaldırıldı. Yeni kaynak
sürümünde denied/restricted için bölgesel izinler ve gizlilik kontrolleri
uygunsa NPA istenebileceği, kontrol hatasında reklamsız devam edileceği
açıklanır. FPF-ID opt-out ile diğer IDFV/SDK veri kullanımının ayrımı ve NPA'nın
sıfır veri işleme olmadığı korunur. Bağlantılar ve Android metni korunmuştur.

Resmî belgeler ATT reddinde IDFA olmadan reklam isteğini destekler. Google'ın
NPA/RTB belgesi kullanıcı/ad kimliklerinin ve IP'nin tekliflerden çıkarılmasını
ve User-Agent sadeleştirmesini açıklar; bu SDK'nın Google'a tüm iletişiminde
veri olmadığı veya her alıcının sunucu içi kullanımının bağımsız doğrulandığı
anlamına gelmez. IDFV/fingerprinting/ölçüm için desteklenmeyen mutlak garanti
verilmez. Tamamlanan AdMob panel ve iPhone testleri yeniden istenmiyor.

Yeni native kod için henüz doğrulanmayanlar: normal Release Swift/GMA compile,
son imza/manifest/export ve gerçek bölgedeki UMP/TCF/GPP/kreatif davranışları.
Bu kaynak hazırlığı mağazada yayınlandığı veya native doğrulama tamamlandığı
şeklinde raporlanmaz. Yeni workflow/helper/diagnostic eklenmedi.

## Değişen dosyalar

Faz 4.1'den biriken kapsam dahil:

1. `lib/core/ads/ios_ad_policy.dart`
2. `lib/core/ads/google_ads_backend.dart`
3. `ios/Runner/AppDelegate.swift`
4. `docs/privacy.html`
5. `docs/privacy-en.html`
6. `test/ios_ad_policy_test.dart`
7. `test/ios_production_npa_test.dart`
8. `test/ios_testflight_qa_test.dart`
9. `docs/ios_production_denied_phase41.md` (tarihsel rapora güncel rapor bağlantısı)
10. `docs/ios_production_denied_activation.md` (bu rapor / Review Notes)

Main, Android, oyunlar, reklam kimlikleri, 90 saniyelik cooldown, signing,
sürüm ve Codemagic workflow'ları değişmedi. İlgisiz yerel dosyalar korundu.
Commit/push/build/upload veya yayın yapılmadı.

## Test sonuçları

- Hedefli Flutter backend/politika/QA/ATT: 70 test PASS.
- EEA debug define'ı açık production gizlilik testi: 1 PASS.
- Flutter analyze: temiz.
- Mevcut Python helper/güvenlik/production izolasyon paketi: 203 PASS.
- Genel Flutter regresyonları: **650/650 PASS** (5 dakika 10 saniye).
  5.904 kombinasyonluk ayrı responsive matrisi UI kodu değişmediği için yeniden
  çalıştırılmadı; diğer test dosyaları koşuya dahil edildi.
- UTF-8, mevcut dil/CSS bağlantıları, iletişim bilgileri ve statik sayfa kontrolleri PASS.
- `git diff --check`: temiz. Kapsamdaki dosyaların hassas bilgi taramasında bulgu yok.

Kaynaklar:

- [Google: ATT / IDFA](https://developers.google.com/admob/flutter/privacy/idfa)
- [Google: UMP](https://developers.google.com/admob/flutter/privacy)
- [Google: ad serving modes](https://developers.google.com/admob/flutter/privacy/ad-serving-modes)
- [Google: PPT / location controls](https://developers.google.com/admob/ios/targeting)
- [Google: NPA bid requests](https://support.google.com/authorizedbuyers/answer/11121285)
- [Google: PPT scope](https://support.google.com/admob/answer/14323214)
- [Google: first-party identifiers](https://support.google.com/admob/answer/14199649)
- [Google: SDK data disclosure](https://developers.google.com/admob/ios/privacy/data-disclosure)
- [Apple: privacy and tracking](https://developer.apple.com/support/user-privacy-and-data-use/)
- [Apple: App Privacy details](https://developer.apple.com/app-store/app-privacy-details/)
