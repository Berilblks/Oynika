# Faz 3.4.1 — Codemagic glob ZIP içindeki QA raporlarının bulunması

## Kesin bulgular ve hata nedeni

Başarısız upload-only çalışması: `6b2cfadc2ec2fb6a1d4439d3`.
Kaynak kod: `e5b3f091543bcdcceec590f1b88bcd8ab0f22330`.
Hata `authenticated-source-discovery` aşamasında:
`Missing or ambiguous source artifact: report.json`.

Eski seçici, üç dosyanın da API `data.artifacts` listesinde ayrı ve tam
basename ile bulunduğunu varsayıyordu. İstenen build'in kimliği/provenance ve
ilk IPA seçimi kontrollerinden sonra rapor seçimi durdu. Yükleme veya inceleme
isteği gönderilmedi. Eski rapor envanteri kaydetmediğinden API'deki eşleşme
sayısının sıfır mı birden fazla mı olduğu o rapordan tek başına okunamaz.

Windows Downloads içindeki gerçek **`Oynika_2_artifacts.zip`** salt okunur
incelendi: 18.482 bayt, 24 ZIP girdisi. İki geçerli rapor ayrı indirilebilir
basename yerine şu paket yollarında mevcut:

- `build/ios_testflight_qa/report.json` — 1.678 bayt.
- `build/ios_testflight_qa/entitlements-summary.json` — 2.210 bayt.

İki rapor da `PASS`; kaynak SHA
`4da28dfe565c7baad9e77caa6d7121dfec5694d8`.
Raporlar yeni okuyucuyla yerel ZIP'ten okundu ve **mevcut `validate_reports`
fonksiyonu değiştirilmeden PASS verdi**. Dolayısıyla kanıt dosyaları kayıp değil;
seçicinin ZIP paketlemesini desteklememesi somut uygulama hatasıdır.

Yerel `Oynika_1_artifacts (2).zip` içindeki başarısız upload raporu da kullanıcının
paylaştığı stage/hata ile eşleşiyor. Ham build logları, profil veya sertifika
içerikleri yeni fixture/rapora kopyalanmadı.

## Resmî API ve paketleme doğrulaması

Codemagic'in resmî çoklu-makine test belgesi, `artifacts` desenlerinin eşleştiği
dosyaların `<app>_<n>_artifacts.zip` içinde paketlenebildiğini ve ZIP içindeki
dosyaların okunması gerektiğini açıklar. Aynı belge v3 API'nin ürettiği kısa
ömürlü URL'lerin token olmadan çalıştığını, gizli tutulması gerektiğini belirtir.

Resmî OpenAPI şeması salt okunur kontrol edildi: `Artifact` alanları `name`,
`size_in_bytes`, `type`, `short_lived_download_url`, `version_code`,
`version_name`; `glob_matched` geçerli türdür. ZIP üyeleri bu üst seviye
artifact listesinde ayrı dosyalar olmak zorunda değildir.

Bu aşamada kimlik doğrulamalı canlı API çağrısı yapılmadı; ilgili token yalnız
Codemagic panelindedir. Başarısız çalışmanın ham API envanteri elde bulunmuyor.
Yeni testlerin API nesneleri resmî v3 şemayı temsil eder; **canlı API dump'ı
oldukları iddia edilmez**. ZIP yolu/uzunluk fixture'ı ise gerçekten indirilen
24 girdili dosyadan ölçüldü. Sonraki denemede gerçek ad/tür envanteri güvenli
rapordan görülebilecek.

## Yapılan düzeltme

- Sabit başarılı kaynak build/commit doğrulandıktan sonra IPA yine ayrı,
  tam kimliği belirli artifact olarak seçiliyor. ZIP içinden alternatif IPA
  seçme veya farklı build'e/son build'e fallback eklenmedi.
- Ayrı JSON raporları desteklenmeye devam ediyor. Raporlar yoksa `glob_matched`
  ZIP artifact'ları mevcut kimlik doğrulamalı v3 keşfinden alınan kısa ömürlü
  URL'lerle okunuyor. Token CDN/redirect adreslerine gönderilmiyor; URL, HTTPS,
  host ve redirect kontrolleri aynen korunuyor. Public URL oluşturulmuyor.
- ZIP **diske çıkarılmıyor**. Üye yolları ve metadata doğrulandıktan sonra yalnız
  yukarıdaki iki tam rapor yolu belleğe okunuyor. Keyfî basename araması,
  recursive/nested ZIP açma, ilk bulunan dosyayı alma veya bozuk rapordan
  başka kaynağa fallback yok.
- Ayrı dosya + ZIP, iki ZIP veya ZIP içindeki ikinci bir dosya aynı raporu
  sağlarsa içerikleri aynı olsa bile belirsizlik olarak duruluyor.
- `report.json` ve `entitlements-summary.json` için tam birer eşleşme zorunlu.
  JSON bozuksa veya nesne değilse, ya da mevcut PASS kontrollerinden biri
  sağlanmıyorsa yükleme yapılmıyor.

## ZIP güvenlik sınırları

| Kontrol | Sınır/davranış |
| --- | --- |
| API artifact envanteri | En fazla 100 girdi; tanı envanteri sınırlı |
| Rapor ZIP sayısı | En fazla 4; toplam indirilen ZIP metadata boyutu en fazla 16 MiB |
| Tek ZIP indirme | En fazla 16 MiB; gerçek byte uzunluğu API boyutuyla aynı olmalı |
| ZIP girdisi | En fazla 256 |
| Toplam açılmış metadata boyutu | En fazla 32 MiB / ZIP |
| Tek üye | En fazla 8 MiB |
| Tek JSON raporu | En fazla 2 MiB; okuma da bu sınırla yapılır |
| Sıkıştırma oranı | En fazla 200:1 |
| Sıkıştırma biçimi | Stored veya Deflated |
| Şifreli/link/special-file girdileri | Reddedilir; şifre çözülmez |
| Yol kontrolleri | Absolute, `..`, `.`, boş bileşen, ters slash, Windows drive, NUL ve file/directory çakışmaları reddedilir |
| Duplicate/alias | API adı ve ZIP yollarında case alias dahil reddedilir |
| Bütünlük | Seçilen JSON üyelerinde ZIP okuyucusunun CRC kontrolü; bozuk ZIP güvenli hata |

Rapor yolu kökte veya başka klasördeyse kabul edilmez. İki ölçülmüş tam yol
zorunludur. Diğer logların içerikleri okunmaz, yazılmaz veya yayınlanmaz.

## Güvenli tanı raporu

Mevcut tek artifact `build/ios_qa_upload/upload-report.json` korunur.
Yeni `artifact_discovery` alanı şunları içerir:

- `inventory`: sınırlı dosya adı, tür ve boyut; URL alanı yok.
- `inventory_truncated`: aşırı envanter bilgisini açıklar; aşırı envanter kabul edilmez.
- `zip_checks`: ZIP artifact adı/türü, kontrol durumu, kontrol edilen üye sayısı
  ve eşleşen iki güvenli rapor yolu.
- `report_match_counts`: her raporun ayrı dosya/ZIP toplam eşleşme sayısı.
- Başarısız kontrolde stage ve sabit, hassas veri içermeyen `safe_detail`.

Geçersiz/URL benzeri adlar maskelenir. Token, signed URL, header, özel anahtar,
ham API cevabı, profil ve ham JSON raporu yeni artifact'a yazılmaz. Bir ZIP
indirme/kontrol hatası veya rapor belirsizliği sonraki imza/Apple/upload
aşamalarına geçişi engeller.

## Korunan doğrulamalar

Kaynak build `6b2c2d9e2ec2fb6a1d43e0e6`, kaynak SHA
`4da28dfe565c7baad9e77caa6d7121dfec5694d8`, bundle `com.oynika.app`, hedef
**1.0.1 (8)** ve aşağıdaki IPA SHA-256 değişmedi:

`65a58550806a15191046f38cf83c9f509032bac2bd1dec7efa19d75302062f4a`

Windows `verified-qa.ipa` dosyasının hash'i tekrar eşleştirildi; dosya değiştirilmedi.
İki PASS raporu, SDK/QA/test birimi kontrolleri, `codesign`, Build 7 Keychain
baseline, internal-only işareti/export kanıtı, mevcut build sorgusu, otomatik
tester erişimi kontrolü, upload komutu ve ortam izin listesi aynen korunuyor.
Regresyon testi bu güvenlik fonksiyonlarının AST'lerini önceki HEAD ile
karşılaştırıyor. Workflow YAML'i ve environment gereksinimleri değiştirilmedi.

## Testler

| Kontrol | Sonuç |
| --- | --- |
| Gerçek indirilen Build 8 ZIP'inin yerel okunması | PASS — 24 girdi, iki rapor, değişmeyen rapor doğrulayıcı |
| Windows IPA SHA-256 | PASS — sabit hash ile aynı |
| `fvm flutter analyze --no-pub` | PASS — No issues found |
| İlgili Flutter reklam/ATT/QA regresyonları | PASS — 120 test |
| Python güvenlik/QA/screenshot/release regresyonları | PASS — 148 test; önceki 123 + 25 yeni |
| `git diff --check` ve kapsam/hassas bilgi kontrolü | PASS |
| Gerçek Codemagic/API/native/Apple yükleme doğrulaması | MANUAL CHECK REQUIRED — çalıştırılmadı |

Pozitif testler: ölçülmüş 24 girdili ZIP dizilimi, tam rapor yolları, ayrı JSON
uyumluluğu ve paketli iki PASS raporundan aynı güvenli upload akışına geçiş.
Negatif testler: kaynak uyuşmazlığı, eksik/çift rapor, birden fazla ZIP, yanlış
klasör/case alias, duplicate API/ZIP adı, path traversal, link/special file,
boyut/adet/sıkıştırma bombası, encrypted/corrupt/eksik ZIP, bozuk JSON, başarısız
PASS kanıtı ve hassas URL'nin tanıya kopyalanmaması.

İlk yerel negatif testte Windows `zipfile` yazıcısı ters slash'i normalize
ediyordu; test fixture'ı gerçek zararlı header byte'larını koruyacak şekilde
düzeltildi. Güvenlik kontrolü gevşetilmedi. Son 148 test birlikte geçti.

Loglar Git dışında: `build/phase341_analyze.log`, `build/phase341_flutter.log`,
`build/phase341_python.log`.

## Değişen/eklenen dosyalar ve Git

- `tool/ios_qa_upload.py`
- `tool/test_ios_qa_upload.py`
- `tool/test_ios_qa_upload_artifacts.py`
- `tool/fixtures/ios_build8_qa_artifact_layout.json`
- `docs/ios_denied_qa_phase341.md`

HEAD hâlâ `e5b3f091543bcdcceec590f1b88bcd8ab0f22330`, dal
`qa/ios-denied-ads`. Main `cb40aa71bdc31065be987625ac4710db79ac501a`
olarak korundu. Stage edilen dosya yok; önceki `.vs/`, `store_assets/` ve ilgisiz
raporlar korundu. Commit, push, yeni derleme, imzalama, export, sürüm artırımı,
Codemagic çalıştırma veya yükleme yapılmadı. Android/oyunlar/reklam politikası
değişmedi.

Onay sonrası aynı upload-only workflow yeniden kullanılabilir; kaynak QA
build'i tekrar derlenmez. Gerçek API artifact türleri/isimleri veya sonraki
Apple kontrolleri beklenenden farklıysa işlem durmalıdır; bu yerel sonuçlar
yüklemenin tamamlandığı veya Apple tarafından kabul edildiği anlamına gelmez.

## Resmî kaynaklar

- [Codemagic — glob dosyalarının ZIP paketlenmesi ve artifact indirme](https://docs.codemagic.io/yaml-testing/parallel-testing/)
- [Codemagic Builds API](https://docs.codemagic.io/rest-api/builds/)
- [Codemagic v3 Artifact şeması](https://codemagic.io/api/v3/schema/openapi.json)
- [Codemagic artifact erişimi](https://docs.codemagic.io/rest-api/artifacts/)
