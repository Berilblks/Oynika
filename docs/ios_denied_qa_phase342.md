# Faz 3.4.2 — Gerçek bundle artifact türü ve workflow çağrı zinciri

## Kesin kök neden

Başarısız çalışma `6b2d10be2ec2fb6a1d4444d5`, kaynak kod HEAD'i
`795843b3ddc545fae112fbbdfeaafdc052a95a4e`.

Kullanıcının paylaştığı gerçek ve güvenli API envanteri:

| Ad | Tür | Boyut (bayt) |
| --- | --- | --- |
| verified-qa.ipa | ipa | 35.642.164 |
| Oynika_2_artifacts.zip | **bundle** | 18.482 |

`source_artifacts()` ZIP adayını yalnızca `type == "glob_matched"` koşuluyla
seçiyordu. Gerçek `bundle` girdisi sessizce atlanıyordu. `report_archives`
boş kaldığı ve raporlar da ayrı artifact olmadığı için rapor varlık kontrolü
duruyordu. Bu hata ZIP açma, indirme veya JSON okuma hatası değildir:
**ZIP okuyucusuna hiç ulaşılmıyordu**.

Önceki testlerin API örneği `glob_matched` varsayımını kullanıyordu. Gerçek
ZIP'in bağımsız okuyucu testini geçmesi, workflow seçicisinin aynı ZIP'i
seçtiğini kanıtlamıyordu. Bu test kapsamı eksikliği düzeltildi; yalnızca
bağımsız ZIP testiyle yetinilmedi.

## Düzeltmeden önce yeniden üretim

Üretim koduna dokunmadan önce `main()` çağrı zinciri yerelde çalıştırıldı:

- Gerçek envanterdeki ad/tür/boyut değerleri kullanıldı; metadata'nın uygulama
  ID'si ve URL'leri test amaçlı temsili değerlerdi. Gerçek API çağrısı yapılmadı.
- Gerçek `C:/Users/beril/Downloads/Oynika_2_artifacts.zip` ve
  `C:/Users/beril/Downloads/verified-qa.ipa` byte'ları kullanıldı.
- Ağ, macOS platform bildirimi ve native/Apple sınırları mock idi. Native
  doğrulama veya yükleme yapılmadı.

| Gözlem | Eski kod |
| --- | --- |
| stage | authenticated-source-discovery |
| safe_detail | Missing or ambiguous source artifact: report.json |
| zip_reports çağrısı | **0** |
| Native doğrulama sınırı çağrısı | 0 |
| Dış komut/yükleme | 0 |

Bu, paylaşılan Codemagic hatasını aynı inventory ve gerçek ZIP ile yeniden
üretir; düzeltme bir tahmine dayanmaz.

## Sınırlı düzeltme

ZIP seçimi artık şu koşulların **tamamını** ister:

1. Sabit kaynak build, commit, branch, uygulama ve başarılı kaynak workflow
   eşleşmesi (önceki kontroller aynen korunur).
2. Artifact adının `.zip` uzantısıyla bitmesi.
3. Türün yalnızca **`bundle` veya `glob_matched`** olması.
4. Önceki HTTPS/host, boyut, adet ve duplicate kontrollerinin tamamının geçmesi.

Herhangi bir türde dosya kabulü, `.bundle` adlı dosyayı ZIP sayma veya yeni bir
fallback eklenmedi. Ayrı JSON raporunun tür koşulu değiştirilmedi. Bilinmeyen
türler aday tanısında açıkça `REJECTED/unsupported_artifact_type` olur; raporlar
başka güvenli kaynaktan sağlanamıyorsa yükleme durur.

ZIP okuyucusundaki path traversal, symlink/special-file, duplicate/case alias,
boyut/adet/sıkıştırma, tam rapor yolu, CRC ve JSON kontrolleri korunur.
`validate_reports`, `validate_ipa`, `fetch`, `inputs`, `manifest`, mevcut Apple
uygulama/build kontrolü, otomatik dağıtım kontrolü ve upload komutu değiştirilmedi.
Bu guard fonksiyonlarının AST eşitliği regresyon testiyle de kontrol edilir.

## Ayrı tanılama aşamaları

Üst seviye `stage` artık şunları ayırır:

- `authenticated-source-discovery`: metadata erişimi.
- `source-artifact-selection`: envanter/provenance ve ZIP seçimi.
- `source-report-resolution`: indirme, ZIP açma, dosya eşleştirme.
- `source-report-validation`: iki raporun mevcut PASS/QA kanıt kontrolleri.

`artifact_discovery` içinde ayrıca:

- `zip_selection.status` ve adayların güvenli `name/type/status/reason` alanları.
- Her ZIP için `download_status`, `open_status`, `validation_status`,
  `report_matching_status`.
- Toplam `report_matching.status` ve her raporun kesin eşleşme sayısı.

Bir aşama başlamadıysa `NOT_RUN`, sürüyorsa `RUNNING/CHECKING`, bittiyse
`PASS`, hata olduysa ilgili aktif aşamada `FAIL` görünür. Raporların kayıp/çift
olması ile indirme/açma hataları birbirinden ayrılır. Kontroller başarısız
olduğunda yüklemeye devam edilmez. Tanılara URL, token, header, özel anahtar veya
ham rapor içeriği eklenmez.

## Düzeltmeden sonra aynı gerçek dosyalarla sonuç

Yerel `main()` probu aynı gerçek ZIP/IPA ve bildirilen inventory ile tekrarlandı.
Gerçek native doğrulama yerine hash'i kontrol edip bilerek duran bir sınır
kullanıldı. Sonuç **gerçek iOS veya yükleme başarısı olarak değerlendirilmez**:

| Gözlem | Düzeltilmiş kod |
| --- | --- |
| ZIP seçimi | PASS — bundle seçildi |
| zip_reports çağrısı | **1**, gerçek kaynak ZIP byte'larıyla |
| ZIP indirme/açma/güvenlik/eşleştirme aşamaları | PASS |
| Rapor eşleşmeleri | report.json: 1; entitlements-summary.json: 1 |
| Değişmeyen PASS raporu doğrulayıcısı | Geçildi |
| IPA byte kimliği | Sabit SHA-256 ile eşleşti |
| Ulaşılan sınır | ipa-signature-and-entitlements |
| Bilinçli durma nedeni | LOCAL_PROBE_STOP_BEFORE_NATIVE |
| Dış komut/yükleme | **0**; uploaded=false |

Güvenli yerel probe özeti: `build/phase342_local_probe.json` (Git dışında).
Bu dosya bir Codemagic/native imza doğrulama raporu değildir.

## Regresyon kapsamı ve sonuçlar

- Gerçek inventory iki satırı fixture'a eklendi; bu alanlar kullanıcının
  paylaştığı güvenli yanıttan alınmıştır. URL ve uygulama ID'si uydurularak
  gerçek API kaydı gibi sunulmaz; test metadata zarfı temsili olarak belirtilir.
- Workflow `main()` testi artık **`bundle`** kullanır ve
  `zip_reports(..., wraps=gerçek_fonksiyon)` çağrısını sayar. Tam olarak bir
  çağrı ve indirilen ZIP byte'larının okuyucuya aktarılması zorunludur.
  `load_source_reports` ve `validate_reports` bu testte gerçek fonksiyonlardır.
  Native/Apple/upload sınırları yerel testte mock kalır.
- `glob_matched` uyumluluğu için ayrı tam workflow testi vardır.
- Bilinmeyen türde workflow'un ZIP okuyucusuna/yüklemeye ulaşmadığı test edilir.
- `bundle` ama ZIP olmayan adlar, bilinmeyen/bozuk türler, indirme başarısızlığı,
  açma başarısızlığı ve ayrı aşama tanıları kontrol edilir.
- Önceki 148 test korunur; 5 yeni test eklendi.

| Kontrol | Sonuç |
| --- | --- |
| Eski kodda bildirilen hatanın yerel main() ile yeniden üretimi | PASS — aynı hata, okuyucu 0 çağrı |
| Yeni kodda gerçek ZIP ile main() çağrı zinciri | PASS — okuyucu 1 çağrı, native sınırına ulaştı; orada bilinçli durdu |
| Flutter analyze (`--no-pub`) | PASS — No issues found |
| İlgili Flutter reklam/ATT/QA regresyonları | PASS — 120 test |
| Python güvenlik/QA/screenshot/release testleri | PASS — 153 test |
| git diff --check / kapsam ve hassas bilgi kontrolü | PASS |
| Gerçek Codemagic/native/Apple akışı | MANUAL CHECK REQUIRED — çalıştırılmadı |

Loglar: `build/phase342_analyze.log`, `build/phase342_flutter.log`,
`build/phase342_python.log` (Git dışında).

## Dosyalar ve korunan durum

- `tool/ios_qa_upload.py`
- `tool/test_ios_qa_upload.py`
- `tool/test_ios_qa_upload_artifacts.py`
- `tool/fixtures/ios_build8_qa_artifact_layout.json`
- `docs/ios_denied_qa_phase342.md`

Kaynak build `6b2c2d9e2ec2fb6a1d43e0e6`, commit
`4da28dfe565c7baad9e77caa6d7121dfec5694d8`, hedef **1.0.1 (8)**,
Bundle ID `com.oynika.app`, internal-only/production izolasyonu ve IPA
SHA-256 aşağıdaki değerle değişmeden korunur:

`65a58550806a15191046f38cf83c9f509032bac2bd1dec7efa19d75302062f4a`

Dal `qa/ios-denied-ads`, HEAD hâlâ
`795843b3ddc545fae112fbbdfeaafdc052a95a4e`.
Main `cb40aa71bdc31065be987625ac4710db79ac501a`; değişmedi.
Workflow YAML, Android, oyunlar, production reklam politikası, signing ve sürüm
dosyaları değiştirilmedi. Önceki ilgisiz yerel dosyalar korundu; stage boş.

Commit, push, Codemagic çalıştırma, yeniden derleme, imzalama, export veya
TestFlight yüklemesi yapılmadı. Onay sonrası aynı upload-only workflow
kullanılabilir. Sonraki native/Apple aşamalarının canlı sonucu bu yerel testlerle
garanti edilmez; bu düzeltme doğrulanan artifact türü/seçim hatasını giderir.
