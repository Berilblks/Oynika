# Faz 3.5 — Mevcut QA IPA için sade, upload-only workflow

Dal: `qa/ios-denied-ads`. Başlangıç HEAD:
`36e5c5e5a2513a16f46db0fe5996f0e006658436`.

## Hazırlanan akış

Workflow: **ios-denied-qa-simple-upload**. Yalnız manuel başlatılır.
Mevcut **Oynika Codemagic API** entegrasyonu kullanılır.

Akış: kimlik doğrulamalı doğrudan IPA indirme → sabit boyut/SHA-256 kontrolü →
Codemagic yerleşik App Store Connect publishing. Python helper, SDK keşfi,
paket kurulumu, Flutter/Xcode build, signing veya export adımı yoktur.
Diğer beş workflow değiştirilmedi. Main ve uygulama kaynakları değiştirilmedi.

Değişmeyen kaynak:

- Build: `6b2c2d9e2ec2fb6a1d43e0e6`.
- Commit: `4da28dfe565c7baad9e77caa6d7121dfec5694d8`.
- Dosya: `verified-qa.ipa`, 35.642.164 bayt.
- Bundle ID / hedef: `com.oynika.app`, **1.0.1 (8)**.
- SHA-256: `65a58550806a15191046f38cf83c9f509032bac2bd1dec7efa19d75302062f4a`.

Sabit hash, önceden PASS raporlarıyla doğrulanmış imzalı/internal-only paketin
aynı baytlarını zorunlu tutar. Yeni export yapılmaz; bağımsız bir native
imza doğrulaması bu fazda yapılmış gibi sunulmaz. Apple işlemesi sonrası
**Internal** işareti ayrıca panelde kontrol edilmelidir.

## Yayınlama güvenliği

- `submit_to_testflight: false`, `submit_to_app_store: false`.
- `beta_groups` ve otomatik tetikleyici tanımlı değil.
- Yalnız `build/ios_qa_simple_upload/verified-qa.ipa` artifact olarak tanımlı.
- İndirme geçici, `.ipa` uzantısı olmayan dosyaya yapılır. Boyut/hash başarılı
  olmadan atomik olarak publishable konuma taşınmaz. Eski hedef IPA başlangıçta
  temizlenir; hata çıkışında hedef ve geçici dosya silinir.
- Hash, indirme, HTTP, onay veya branch hatasında script nonzero çıkar ve
  yayınlanabilir IPA bulunmaz. Bu nedenle yayıncıya hatalı paket verilmez.
- Token ve URL curl argümanına yazılmaz; stdin config kullanılır. Shell trace,
  curl varsayılan config'i ve hata/verbose çıktıları kapalıdır. Secret header
  başka hosta taşınmasın diye yönlendirme izlenmez; yalnız HTTP 200 kabul edilir.
- URL yalnız authenticated `https://api.codemagic.io/artifacts/.../verified-qa.ipa`
  biçiminde kabul edilir. ZIP, public signed URL veya başka domain kullanılmaz.

Codemagic'in gerçek publishing aşaması yerelde çalıştırılmadı. Yerel testler
scriptin hash hatasında durduğunu, stale artifact bırakmadığını ve takip eden
yayıncı temsiline ulaşmadığını doğrular. Platformun gerçek yayınlama işlemi
ilk onaylı manuel çalışmada doğrulanacak; bu rapor bir upload başarı kanıtı değildir.

## Otomatik internal dağıtım: zorunlu manuel kontrol

Codemagic'in grup atama/beta review isteği kapalıdır. Apple tarafındaki mevcut
"Automatic for Xcode Builds" grubu ise bundan bağımsızdır. Bu IPA'nın bu gruba
hiç dağıtılmayacağı kesinleştirilmiş değildir. Yeni manuel grup oluşturmak
eski otomatik grubun etkisini kaldırmaz.

Her çalıştırmadan önce App Store Connect'te 1.0.1 (8)'in bulunmadığı ve mevcut
otomatik grupların üyelerinin QA için onaylanan erişim kapsamıyla uyumlu olduğu
kontrol edilmelidir. İstenmeyen tester varsa veya durum belirsizse çalıştırmayın.
Eski grup/tester/build erişimleri otomatik değiştirilmez. Bu manuel kontrolün
yerine SDK tabanlı yeni bir kontrol eklenmedi; değişiklik açıkça bu plana dayanır.

## Codemagic panelinde gerekenler

Mevcut `oynika_ios_ads_qa_upload` environment grubunda:

| Değişken | Değer / kaynak |
| --- | --- |
| `OYNIKA_CODEMAGIC_API_TOKEN` | Mevcut kaynak artifact'ı okuyabilen token; Secret. Yenisi gerekmez. |
| `OYNIKA_QA_IPA_ARTIFACT_URL` | Yukarıdaki başarılı build'in Artifacts bölümündeki doğrudan authenticated `verified-qa.ipa` API adresi; Secret. Buraya veya Git'e yapıştırmayın. |
| `OYNIKA_QA_SIMPLE_UPLOAD_APPROVED` | Panelde build yokluğu ve internal erişim kapsamı kontrol edildikten sonra tam `1.0.1(8)`; her denemeden önce kontrolü yenileyin, işlem sonrası kaldırın. |

Bu onay başka sürüm/build için geçerli değildir. Kimlik doğrulama mevcut
Apple entegrasyonundan alınır; kaynak koda Apple anahtarı eklenmez.

Commit/push için ayrıca onay verildikten sonra Codemagic'te QA dalını ve
**ios-denied-qa-simple-upload** workflow'unu seçin. Eski upload/diagnostic
workflow'larını bu işlem için başlatmayın. Yükleme işlendikten sonra App Store
Connect'te 1.0.1 (8) / Internal bilgisini doğrulayın; gerekirse yalnız onaylı
internal grubunuza elle ekleyin. External testing veya App Review başlatmayın.

## Testler ve dosyalar

- 198 Python testi PASS; mevcut test dosyasında 7 yeni shell/workflow testi.
- Flutter analyze: temiz.
- Reklam/ATT Flutter regresyonları: 120 PASS.
- `git diff --check`: temiz.
- Yeni testler gerçek Apple/Codemagic API çağırmaz. Başarılı/yanlış hash,
  yanlış boyut, indirme hatası, HTTP redirect, eksik onay, main branch,
  eksik token ve yabancı URL senaryolarını kapsar. SHA karar dalları shell'de
  kontrollü sahte araçlarla çalıştırıldı; gerçek yerel IPA hash'i ayrıca kontrol edildi.

Değişen dosyalar: `codemagic.yaml`, `tool/test_ios_qa_upload.py`,
`tool/test_ipad_screenshots.py`, `docs/ios_denied_qa_phase35.md`.
Yeni Python helper veya yeni Python dosyası yoktur.

Kaynaklar: [Codemagic yayınlama](https://docs.codemagic.io/yaml-publishing/app-store-connect/),
[Artifact API](https://docs.codemagic.io/rest-api/artifacts/),
[Apple internal tester yönetimi](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/).

Commit, push, Codemagic çalıştırma, yeniden derleme, imzalama, export, upload veya
grup/tester değişikliği yapılmadı. Üretim politikası, Android, oyunlar ve IPA korundu.
