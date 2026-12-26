# Faz 3.4.3 — Salt okunur Apple SDK/API tanılaması

## Mevcut kanıt ve sınır

Başlangıç HEAD: `45f2961d255395050839fdfff77327f9da1037fe`.
Dal: `qa/ios-denied-ads`.

Son yerel `Oynika_3_artifacts.zip` raporunda imza, entitlement ve internal-only
kontrolleri başarılı; aşama `apple-automatic-distribution-check`.
`safe_detail` ve `upload_attempted` yok, `uploaded=false`. Açık otomatik-grup
reddi bir `UploadCheckError` üretip safe_detail yazacağı için, önceki rapor
otomatik dağıtım kuralının reddettiğini kanıtlamıyor. SDK/API/istemci kaynaklı
başka bir istisnanın sınıfı ve alt işlemi eksikti.

Windows Python ortamında `codemagic-cli-tools` kurulu değil. Codemagic macOS
worker'ının kurulu sürümü eldeki artifact'ta bulunmuyor. Bu fazda Codemagic veya
gerçek Apple API bağlantısı çalıştırılmadı: **üretim hatasının gerçek istisna
sınıfı ve HTTP kodu henüz bilinmiyor**. Yeni tanılama bu kanıtı elde etmek için
hazırlandı; yerel testler gerçek worker doğrulaması gibi sunulmaz.

## SDK/CLI uyumluluk incelemesi

Codemagic'in incelenen resmî kaynaklarında:

- `AppStoreConnectApiClient` constructor'ı `key_identifier`, `issuer_id`,
  `private_key`, `log_requests`, `enable_jwt_cache`, `request_timeout` alıyor.
  Yerel kod bu biçimle uyumlu görünüyor; worker'daki kurulu sürüm için kesin
  uyumluluk iddiası yapılmaz.
- Doğrudan SDK istemcisi private_key metnini JWT üreticisine aktarır. CLI ise
  `@env:` ve `@file:` başvuru biçimlerini destekler. Eski CLI app/build okuması
  başarılı olsa bile, aynı environment değerinin ham Python SDK çağrısıyla
  çalıştığı sonucu çıkarılamaz.
- SDK hata metni yöntem, URL ve API hata cevabını içerebilir. `str(error)` veya
  traceback yazdırılmıyor.
- SDK HTTP oturumu başarısız cevaplarda ham request audit dosyası yazabilir.
  Yeni kontrollü SDK bağlamında bu audit fonksiyonu geçici olarak no-op yapılır;
  SDK dosyası değiştirilmez. Loglar ve stdout/stderr de bu bağlamda bastırılır.
  Hook kurulu sürümde bulunamazsa korunmasız sorguya devam edilmez.

Yeni runtime raporu Python/platform, `codemagic-cli-tools` dağıtım sürümü,
`app-store-connect --version` ve iki sürümün eşleşmesini ayrı kaydeder.
Constructor güvenlik parametreleri introspection ile kontrol edilir;
uyumsuzlukta log/cache/timeout korumalarını düşüren fallback yoktur. CLI version
çıktısından yalnız beklenen sürüm biçimi alınır; ham stdout/stderr yayınlanmaz.

## Upload kontrolüne eklenen sınırlı tanı

Mevcut `assert_no_automatic_distribution()` içindeki constructor, sorgu,
credential kullanımı ve `validate_groups()` kuralı aynı kalır. Yalnız işlem
işaretleri ve dıştaki güvenli capture bağlamı eklendi. Capture hatayı yutup
devam etmez; orijinal istisnayı yeniden yükseltir.

`upload-report.json → apple_distribution_diagnostic` alanı artık:

- SDK dağıtım sürümü (okunabiliyorsa).
- İşlem: `legacy.sdk_import`, `legacy.client_init`, `legacy.groups_list` veya
  `legacy.automatic_distribution_policy`.
- İstisna sınıfı; bilinen AttributeError alanı varsa sınırlı attribute adı.
- Varsa sayısal HTTP durum kodu.
- İzin listesindeki Apple hata kodları. Bilinmeyen kodlar
  `UNRECOGNIZED_REDACTED` olur; hata başlığı/detail/source kopyalanmaz.

Authorization header, key/token değerleri, hassas URL, exception mesajı,
traceback ve ham HTTP cevabı rapora/loga eklenmez. Aktif SDK log/audit ayarları
kontrollü çağrı sonunda geri yüklenir. JWT disk cache kapalı tutulur.

## Bağımsız diagnostic-only workflow

Yeni workflow: **`ios-denied-qa-apple-diagnostic`**.

Mevcut `Oynika Codemagic API` integration ve `oynika_ios_ads_qa_upload` grubu
kullanılır. Xcode 26.6 macOS M2 worker, süre sınırı 10 dakika. Trigger,
publishing, code signing, Flutter/Pods kurulumu, derleme, IPA indirme veya upload
adımı yoktur. Script upload helper'ını import etmez. Tek subprocess komutu CLI
sürüm sorgusudur. Apple transport'unda yalnız sabit kapsamdaki **GET** vardır.

İşleyiş:

1. QA dalı ve elle/UI/API başlatılan doğru workflow zorunludur;
   schedule/webhook reddedilir. Codemagic UI ve REST başlangıcı aynı `api`
   trigger türünü kullandığından ikisi arasında ayrı bir garanti iddia edilmez.
2. Runtime sürümleri ve mevcut Apple ID girdisi kontrol edilir.
3. Salt okunur karşılaştırma istemcisi CLI'nın desteklediği `@env:` / `@file:`
   başvurularını sınırlı derinlik, döngü ve boyut kontrolleriyle **bellekte**
   çözer. Referansın hangi değişkene veya dosyaya işaret ettiği yazdırılmaz.
   Mevcut upload istemcisinin credential çözümlemesi değiştirilmez.
4. Mevcut uygulama Apple ID'si ve `com.oynika.app` kimliği GET ile doğrulanır.
5. Internal grupların durumları ve membership ilişkileri bütün sayfalardan
   okunur. Sonra uygulama kimliği doğrulanmışsa mevcut ham-credential SDK
   çağrısı ayrıca yeniden denenir; sonuçlar birbirine fallback sayılmaz.

İki probun ayrılığı, örneğin çözülmüş referansla okuma başarılıyken ham SDK
çağrısının JWT/anahtar hatası vermesini veya ham SDK modelinin eksik alanla
bozulmasını görünür kılar. Bu senaryolar şu anda **olasılık**; gerçek neden
olarak raporlanmaz. Diagnostic-only probun başarılı olması upload'a izin vermez.

## Pagination, üyelik ve gizlilik

Okunan kaynaklar:

- `/v1/apps/{existingAppleId}` — uygulama kimliği.
- `/v1/betaGroups?filter[app]={existingAppleId}` — bütün grup sayfaları.
- `/v1/betaGroups/{groupId}/relationships/betaTesters` — internal grup üyelik
  ilişkileri; bütün sayfalar. Tester kişisel profilini okumaya ihtiyaç yoktur.

Her next URL HTTPS, aynı Apple host'u, aynı endpoint ve aynı app filtre
kapsamında kalmalıdır. Redirect yoktur. Döngü/duplicate resource kontrolü,
50 sayfa, cevap başına 2 MiB, 200 grup ve 10.000 üyelik üst sınırı uygulanır.
Bu sınırlar aşılırsa kısmi sonuç tam veri gibi sunulmaz.

Rapor grup sıra numarası ve hash'lenmiş grup referansı, is_internal,
automatic_distribution, üyelik sayısı, sayfa sayısı ve complete alanını içerir.
Grup adları, tester adları/e-postaları ve ham tester/grup ID'leri yayınlanmaz.
Membership sayısı ilişki kaydı sayısıdır; davet kabulü veya cihazda kurulum
durumu anlamına gelmez. Eksik API alanı False/manuel gibi yorumlanmaz.

**Otomatik grup boş olsa bile mevcut upload politikası uygun sayılmaz.**
Sorgular başarılı olup otomatik grup bulunduğunda `upload_policy_eligible=false`
olur. Herhangi bir eksik/kısmi/başarısız okumada da false kalır. Kullanıcı,
grup, build ilişkileri veya üyelikler değiştirilmez; POST/PATCH/DELETE yoktur.

## Raporu yorumlama ve manuel işlemler

Yeni artifact:
`build/ios_qa_apple_diagnostic/apple-diagnostic-report.json`.

| Sonuç | Anlam |
| --- | --- |
| LEGACY_AND_READONLY_PASS | İki okuma yolu da geçti; bu, upload yapıldığı anlamına gelmez |
| POLICY_BLOCKED_AS_EXPECTED | Teknik sorgular geçti, mevcut otomatik dağıtım politikası bilinçli olarak engelliyor |
| LEGACY_FAILED_READONLY_SUCCEEDED | Karşılaştırma sorgusu geçti, mevcut SDK yolu hata verdi; legacy_probe.error incelenmeli |
| READONLY_PROBE_FAILED | Bağlantı, SDK, schema veya üyelik/pagination sorgusu tamamlanamadı; error.operation/status/code incelenmeli |

HTTP kodu olmayan TypeError/ModuleNotFoundError/AttributeError bir 403 gibi
yorumlanmaz. HTTP 401/403 ve bilinen Apple kodları varsa yetkilendirme boyutu
somutlaşır. Credential input kind yalnız türdür: inline_pem,
environment_reference, file_reference, other veya missing; değeri değildir.

Yeni environment variable, sertifika veya provisioning profile gerekmez.
Mevcut integration ve `OYNIKA_QA_APP_STORE_APPLE_ID` kullanılır. Bu diagnostic
workflow Codemagic API token'ını kullanmaz; mevcut gruptaki diğer değişkenleri
değiştirmeyin. Özel anahtarı rapora veya sohbete göndermeyin.

Onaylı commit/push sonrasında, ayrıca çalıştırma izni verildiğinde panelden
`qa/ios-denied-ads` + **ios-denied-qa-apple-diagnostic** seçilmeli; upload veya
QA derleme workflow'u seçilmemelidir. Bu fazda çalıştırılmadı. Rapor alındıktan
sonra gerçek hata sınıfına göre dar bir sonraki düzeltme planlanabilir.
Hiçbir grup ayarını veya tester erişimini şimdi değiştirmeye gerek yoktur.

## Testler ve değişen dosyalar

| Kontrol | Sonuç |
| --- | --- |
| Flutter analyze (--no-pub) | PASS — No issues found |
| İlgili Flutter reklam/ATT/QA regresyonları | PASS — 120 test |
| Python regression/security/diagnostic testleri | PASS — 178 test (önceki 153 + 25 yeni) |
| git diff --check / sınırlı hassas bilgi taraması | PASS |
| Gerçek macOS CLI/SDK sürümü ve Apple sorguları | MANUAL CHECK REQUIRED — çalıştırılmadı |

Yeni testler SDK constructor uyumsuzluğu, ham/reference credential farkı,
HTTP 401/403 ve Apple kodu, eksik API alanı, CLI/SDK sürüm farkı, otomatik/boş
otomatik grup, grup/üyelik pagination, yetkisiz next URL, döngü/duplicate,
log/header/mesaj redaksiyonu, audit dosyasının bastırılması, doğru workflow
ve upload yeteneğinin yokluğunu kapsar. Fixture/test sonuçları gerçek Apple
çağrısı olarak gösterilmez.

Mevcut upload guard'ları AST ile karşılaştırılır; yalnızca üç işlem işareti
normalize edilir, constructor/query/policy AST'si değişmemelidir. Screenshot
testinde izin verilen workflow kümesine yeni manuel tanılama workflow'u
eklenmiştir; eski kontroller kaldırılmamıştır. Mevcut dört workflow ayarı aynıdır.

Dosyalar:

- `tool/apple_api_diagnostics.py`
- `tool/ios_qa_apple_diagnostic.py`
- `tool/test_apple_api_diagnostics.py`
- `tool/ios_qa_upload.py`
- `tool/test_ios_qa_upload.py`
- `tool/test_ios_qa_upload_artifacts.py`
- `tool/test_ipad_screenshots.py`
- `codemagic.yaml`
- `docs/ios_denied_qa_phase343.md`

Loglar Git dışında `build/phase343_analyze.log`, `build/phase343_flutter.log`,
`build/phase343_python.log` konumundadır.

## Korunan durum ve kalan işler

Doğrulanmış IPA, hash
`65a58550806a15191046f38cf83c9f509032bac2bd1dec7efa19d75302062f4a`,
kaynak build `6b2c2d9e2ec2fb6a1d43e0e6`, kaynak commit
`4da28dfe565c7baad9e77caa6d7121dfec5694d8`, hedef **1.0.1 (8)**,
internal-only ve production izolasyonu korundu. Gruba/tester'a yazma,
eski build erişiminde değişiklik veya güvenlik kuralı muafiyeti eklenmedi.

HEAD hâlâ `45f2961d255395050839fdfff77327f9da1037fe`; main
`cb40aa71bdc31065be987625ac4710db79ac501a`. İlgisiz yerel dosyalar korunur;
stage boş. Android, oyunlar, sürüm, signing ve reklam politikası değiştirilmedi.
Commit, push, Codemagic çalıştırma, derleme, export veya TestFlight yüklemesi
yapılmadı. Eski otomatik grubun yerinde manuel hale çevrilmesi bu fazın çözümü
değildir; gerçek hata raporundan sonra ayrıca değerlendirilmelidir.

## Kaynaklar

- [Codemagic — mevcut Apple integration](https://docs.codemagic.io/yaml-publishing/app-store-connect/)
- [Codemagic CLI — credential reference biçimleri](https://github.com/codemagic-ci-cd/cli-tools/blob/master/docs/app-store-connect/README.md)
- [SDK client constructor](https://github.com/codemagic-ci-cd/cli-tools/blob/master/src/codemagic/apple/app_store_connect/api_client.py)
- [SDK exception biçimi](https://github.com/codemagic-ci-cd/cli-tools/blob/master/src/codemagic/apple/app_store_connect/api_error.py)
- [SDK HTTP audit/log davranışı](https://github.com/codemagic-ci-cd/cli-tools/blob/master/src/codemagic/apple/app_store_connect/api_session.py)
- [SDK JWT/cache davranışı](https://github.com/codemagic-ci-cd/cli-tools/blob/master/src/codemagic/apple/app_store_connect/json_web_token_manager.py)
- [Apple Beta Groups ve üyelik ilişkileri](https://developer.apple.com/documentation/appstoreconnectapi/beta-groups)

İncelenen SDK kaynağı master sürümüdür; worker'ın kurulu SDK'sının aynı olduğu
varsayılmamıştır. Yeni rapordaki sürüm/capability verileri bu ayrımı kapatacaktır.
