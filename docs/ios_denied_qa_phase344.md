# Faz 3.4.4 — Codemagic CLI / Python ortamının doğrulanması

## Kapsam ve gerçek hata kanıtı

Başlangıç HEAD: `afa9d124160a41ee56c44cf88dbc083cc2d42c4b`, dal
`qa/ios-denied-ads`. Başarısız çalışma: `6b2f9d472ec2fb6a1d454dd6`.
Kullanıcının verdiği sonuçlar, yerelde bulunan `Oynika_1_artifacts (3).zip`
içindeki tanılama raporuyla karşılaştırıldı.

- Python 3.12.7 / Darwin altında `readonly.sdk_import` işlemi
  `ModuleNotFoundError` ile durdu. Bu interpreter'da
  `codemagic-cli-tools` dağıtım metadata'sı da bulunamadı.
- HTTP durum kodu yok; legacy kontrol çalışmadı. Bu rapor Apple API yetki
  hatası veya grubun otomatik dağıtım ayarının reddi olarak yorumlanamaz.
- Eski rapor `ModuleNotFoundError.name` kaydetmediği için eksik modülün **tam
  adı geriye dönük kesinleştirilemiyor**. Ana SDK dağıtımının eksikliği ile
  import arızası tutarlı; tam modül adı yeni sınırlı probda kaydedilecek.
- CLI sürümü bilinmiyor. `CLI_VERSION_FORMAT_UNKNOWN`, CLI'nın bulunmadığını
  veya sürümünün uyumsuz olduğunu kanıtlamıyor.

## Resmî kaynaklar ve sürüm ayrıştırıcısındaki kesin sorun

[Codemagic Xcode 26.6 image envanteri](https://docs.codemagic.io/specs-macos/xcode-26-6/)
Python / Python3 3.12.7 bilgisini veriyor. CLI'nın her zaman bu Python'ın
site-packages alanında bulunduğu veya sabit bir kurulum yolunda olduğu
sonucu buradan çıkarılamaz.

[Codemagic CLI araçları resmî deposu](https://github.com/codemagic-ci-cd/cli-tools)
`uv tool install`, pipx ve pip kurulum seçeneklerini ve Python API kullanımını
belgeliyor. İzole araç kurulumunda konsol komutu PATH üzerinde bulunurken
genel `python3` SDK'yı import edemeyebilir. Gerçek worker'ın uv/pipx kullandığı
eldeki raporda kanıtlanmış değil; kurulum yöntemi tahmin edilmiyor.

[Resmî show_version kaynak kodu](https://github.com/codemagic-ci-cd/cli-tools/blob/master/src/codemagic/cli/cli_app.py)
iki satır yazıyor: önce `AppStoreConnect installed at ...`, sonra
`app-store-connect <version>`. Eski ayrıştırıcı stdout'un tamamının tek sürüm
satırıyla eşleşmesini bekliyordu. **Bu resmî çıktı biçimini okuyamaması kesin
bir kod kusuru.** Eski çalışmanın ham stdout'u elde olmadığı için oradaki
çıktının birebir biçimi veya kurulu sürüm numarası uydurulmadı.

Yeni ayrıştırıcı stdout/stderr içinde tek, tam eşleşen sürüm satırını okur;
ANSI renk kodlarını temizler. Çift sürüm satırı, belirsiz biçim ve 16 KB üzeri
çıktı reddedilir. Kurulum yolu ve ham çıktı rapora aktarılmaz.

## Seçeneklerin karşılaştırılması

| Yöntem | Avantaj | Sınır / karar |
| --- | --- | --- |
| Kurulu CLI'nın Python interpreter'ını doğrulayıp kullanma | Paket kurulmaz; CLI/SDK aynı ortamdan gelir; mevcut Apple entegrasyonu korunur | **Uygulandı.** Shebang, importlar ve metadata sürümü doğrulanmadan devam edilmez. Worker testi bekliyor. |
| İzole, sürümü/hashes sabit SDK venv'i | Image değişikliklerinden bağımsız sürüm seçimi sağlar | İleride gerekebilir. Uyumluluğu gerçek worker'da bilinmeyen bir sürüm bu fazda tahminen sabitlenmedi; global pip kurulumu eklenmedi. |
| Doğrudan salt okunur Apple REST | CLI SDK nesne modeline bağımlılığı azaltır | Mevcut GET-only transport zaten REST kullanıyor; JWT başlık üretimi SDK'ya bağlı. Bunu kaldırmak ayrıca doğrulanmış ES256/JWT bağımlılığı ve credential/audit incelemesi gerektirir. Bu fazda özel kriptografi veya yeni bağımlılık yazılmadı. |

## Uygulanan çözüm

`tool/ios_qa_runtime.py`, iki workflow için ortak, stdlib tabanlı bir başlatıcıdır:

1. macOS, QA branch, manuel tetik ve task/workflow eşleşmesini doğrular.
2. PATH üzerindeki `app-store-connect` giriş noktasını bulur. Repository
   içindeki gölgelenmiş komut/interpreter kabul edilmez.
3. Python shebang'ini okur. Mutlak Python yolu veya sade
   `/usr/bin/env python3` biçimleri desteklenir. Binary/shell shim veya
   çözümlenemeyen giriş noktası sessiz fallback yerine hata üretir.
4. CLI sürümünü, launcher Python ve CLI Python import/metadata sonuçlarını
   ayrı ayrı toplar. CLI interpreter'ının venv yolu çalıştırma sırasında
   korunur; symlink çözerek yanlışlıkla sistem Python'ına geçilmez.
5. CLI ortamında `codemagic`, `codemagic.apple` ve
   `codemagic.utilities.auditing` importlarını zorunlu tutar. CLI/SDK
   sürümleri eşleşmeli; yardımcıların `hashlib.file_digest` kullanımı için
   Python en az 3.11 olmalı.
6. Yalnızca eşleşen mevcut diagnostic veya upload scriptini bu interpreter
   ile `-I` altında çalıştırır. Yerel tool modülleri açıkça sys.path'e eklenir;
   PYTHONPATH/PYTHONHOME/başlangıç enjeksiyonları kullanılmaz.

Shebang'i desteklenmeyen veya yalnızca user-site üzerinden kurulu bir CLI'da
izole prob başarısız olabilir. Bu durum açık bir engeldir; gizli kurulum,
başka interpreter'a tahmini geçiş veya API güvenlik kontrolünü atlama yoktur.

### Güvenli tanılama

- Modülün `name` alanı yalnızca paket adı sözdizimi ve tanınan SDK/bağımlılık
  kökleriyle uyumluysa kaydedilir. Diğer değerler `UNRECOGNIZED_REDACTED` olur.
- Versiyon ve import probları Apple credential environment değerlerini
  almaz. Asıl çocuk script, mevcut Apple entegrasyon environment'ını alır.
- Probların, CLI'nın ve çocuk işlemin stdout/stderr çıktıları ham olarak
  yazılmaz. Token, özel anahtar, header, erişim URL'si, API yanıtı veya
  kurulum yolu yeni rapora taşınmaz.
- `runtime-bootstrap-report.json`: seçilen giriş noktası türü, iki Python
  probu, güvenli sürümler, sınırlı hata nedeni, çocuk çıkış kodu ve rapor
  varlığı. Başarısız ortam keşfinde de üretilir.
- Mevcut SDK audit engelleme, credential çözümleme, GET-only pagination,
  otomatik dağıtım ve üyelik kontrolleri korunur.

## Upload workflow üzerindeki etkisi

Upload workflow da genel `python3` altında aynı SDK importunu yapıyordu;
dolayısıyla aynı ortam ayrışmasından etkilenebilirdi. Upload scriptinin
doğrulama veya yayın fonksiyonları değiştirilmedi. Yalnızca başlatıcı ve
ek güvenli runtime artifact'ı her iki workflow'a uygulandı.

Upload task'i upload yeteneklidir; diagnostic task'i değildir. Başlatıcı bu
ayrımı workflow adıyla bağlar. Diagnostic workflow upload scriptini çağırmaz.
Internal-only, exact hash, kaynak commit, iki PASS raporu, imza/entitlement,
duplicate build, grup ve otomatik dağıtım kontrolleri aynen zorunludur.
Otomatik dağıtım sorununun çözüldüğü iddia edilmiyor; SDK importu sonrasında
gerçek API yanıtıyla değerlendirilmesi gerekiyor.

## Değişen dosyalar

1. `codemagic.yaml` — yalnız upload/diagnostic script komutu ve runtime artifact.
2. `tool/ios_qa_runtime.py` — yeni doğrulanmış interpreter başlatıcısı.
3. `tool/apple_api_diagnostics.py` — çok satırlı sürüm ayrıştırma ve güvenli modül adı.
4. `tool/test_ios_qa_runtime.py` — yeni offline pozitif/negatif testler.
5. `tool/test_apple_api_diagnostics.py` — dar kapsamlı workflow beklentisi.
6. `tool/test_ios_qa_upload.py` — dar kapsamlı workflow beklentisi.
7. `tool/test_ios_testflight_qa.py` — diğer workflow'ların değişmediğinin kontrolü.
8. `docs/ios_denied_qa_phase344.md` — bu rapor.

Workflow regresyonlarında geniş bir istisna uygulanmadı: yalnız iki script
satırı ve iki ek artifact için beklenen dönüşüm hesaplanıp diğer bütün
alanlar önceki config ile karşılaştırılıyor. Üretim, iPad screenshot,
compile ve TestFlight artifact üretim workflow'ları değiştirilmedi.

## Yerel doğrulama

| Kontrol | Sonuç |
| --- | --- |
| Flutter analyze --no-pub | PASS — sorun yok |
| Reklam/ATT/QA Flutter regresyonları | PASS — 120 test |
| Python helper/güvenlik regresyonları | PASS — 191 test (13 yeni) |
| git diff --check | PASS |
| Gerçek macOS worker CLI interpreter / Apple API | MANUAL CHECK REQUIRED |

Python paketi interpreter keşfi, çok satırlı/ANSI/stderr sürüm çıktısı,
belirsiz sürüm, credential ayrımı, paket yokluğu, sürüm uyumsuzluğu,
desteklenmeyen Python/shebang, repository shadowing, çocuk işlem başarısızlığı
ve diagnostic/upload workflow karışıklığını kapsar. Apple/network/upload
işlemleri mock edilmiştir; gerçek API testi yapılmış gibi sunulmaz.

İlk toplu Python koşusunda testlerin kullandığı daraltılmış environment ile
oturumun `GIT_CONFIG_COUNT` değişkeni uyuşmadığından Git okuma testleri hata
verdi; ayrıca Windows yol biçimi yeni shebang fixture'ında düzeltildi. İkinci
koşu, yalnız test sürecindeki Git override'ı kaldırılarak 191/191 geçti.
Repository/global Git ayarları değiştirilmedi, senaryolar atlanmadı.

Loglar: `build/phase344_analyze.log`, `build/phase344_flutter.log`,
`build/phase344_python.log` (Git dışında).

## Korunan hedef ve kalan manuel işlemler

- Main: `cb40aa71bdc31065be987625ac4710db79ac501a`, değişmedi.
- Kaynak QA build: `6b2c2d9e2ec2fb6a1d43e0e6`.
- Kaynak QA commit: `4da28dfe565c7baad9e77caa6d7121dfec5694d8`.
- Hedef: `com.oynika.app`, **1.0.1 (8)**.
- `verified-qa.ipa` yeniden hash'lendi; SHA-256 değişmedi:
  `65a58550806a15191046f38cf83c9f509032bac2bd1dec7efa19d75302062f4a`.
- Yeni dependency, sertifika, provisioning veya environment secret gerekmedi.
  Mevcut `Oynika Codemagic API` bağlantısı/gruplar korunur.
- Kullanıcı onayından ve ayrı commit/push işleminden **sonra** önce
  `ios-denied-qa-apple-diagnostic` manuel çalıştırılmalı. Runtime artifact'ında
  CLI Python importları/sürümler; Apple raporunda GET/pagination/grup/üyelik
  sonuçları incelenmeli. Başarısız veya otomatik dağıtım engelli sonuç upload
  izni anlamına gelmez.
- Bu çalışma sırasında Codemagic çalıştırılmadı; Apple API çağrısı, grup/tester
  değişikliği, derleme, imzalama, export, yükleme, commit veya push yapılmadı.
- `.vs/`, `store_assets/` ve önceki ilgisiz yerel raporlar korundu.

Gerçek worker kurulumu ve Apple API sonucu henüz doğrulanmadı. İlk yeni
diagnostic artifact'ı CLI'nın nasıl kurulduğunu kanıtlayana kadar ortam
eşleşmesi olası kök neden olarak, eski ayrıştırıcının iki satırlı resmî
çıktıyı reddetmesi ise kesin kaynak kodu kusuru olarak değerlendirilmelidir.
