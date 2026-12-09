# Oynika — Build 7 kaynak ve yayın engellerinin giderilmesi

Tarih: **9 Aralık 2026**. Başlangıç/korunan HEAD: `865426991ab78da0a4320f0051319beaf2ba3408`.
Ortam: Windows, FVM Flutter **3.38.10**, Dart **3.10.9**.
Sürüm: **1.0.0+6** — değiştirilmedi.

## Sonuç ve kapsam

Android upload signing yapılandırması doğrulandı; Runner required-reason manifesti eklendi ve rıza okuması uygulamanın kendi preference domain'iyle sınırlandı. Screenshot workflow'unun eski Build 6 pin'i kaldırıldı; seçilen checkout SHA'sı artık zorunlu ve doğrulanıyor.

Bu bir **kaynak/statik doğrulama** teslimidir. Native iOS derlemesi, XCTest çalıştırması, gerçek ATT penceresi, iPad ekran görüntüsü, Play sertifika eşleşmesi ve mağaza gönderimi tamamlanmış sayılmaz.

`docs/release_readiness_build_7.md` önceki denetimin tarihsel kaydı olarak değiştirilmeden korundu; oradaki manifest/source pin bulgularının güncel çözümü bu rapordadır. Canlı politika yayını ve GitHub'a gönderim, kullanıcının bu görevdeki sınırları nedeniyle hâlâ bekliyor.

## Giderilen engeller / durum tablosu

| Kontrol | Durum | Sonuç / kapsam |
|---|---|---|
| Yerel release upload signing | PASS | Var olan düzenleme doğru; mevcut upload key kullanılıyor, debug fallback yok. Ek Gradle kodu değişikliği gerekmedi. |
| Eksik signing bilgileriyle güvenli durma | PASS | Ayrı, sır içermeyen test kopyasında eksik properties, boş parola alanları ve bulunamayan keystore senaryoları beklenen hatayla durdu. |
| Debug akışının signing'den bağımsız yapılandırılması | PASS | Properties/anahtar bulunmayan kopyada `assembleDebug --dry-run` başarılı. Bu sonuç yeni debug APK derlemesi demek değildir. |
| Gerçek upload key erişimi | PASS | Mevcut store ve key parolalarıyla private key açılabildi; sertifika SHA-256 aşağıda. Değerler değiştirilmedi veya görüntülenmedi. |
| Play Console upload sertifikası eşleşmesi | MANUAL CHECK REQUIRED | Public fingerprint Console'daki **upload key certificate** ile karşılaştırılmalı. Play App Signing sertifikası ayrı olabilir. |
| Gerçek signing dosyalarının Git dışında olması | PASS | `key.properties` izlenmiyor ve ignored; `.jks/.keystore` ignore kuralları var; gerçek anahtar proje dışında. |
| Güvenli örnek properties | PASS | Gerçek parola yok; kaynak yayınına dahil edilebilecek gerekli kurulum şablonu. Bu görevde stage/commit yapılmadı. |
| Runner UserDefaults erişim kapsamı | PASS | Global/managed/registration domain araması kaldırıldı; yalnızca `Bundle.main.bundleIdentifier` domain'i ve IAB rıza namespace'leri snapshot'a alınır. |
| Required-reason manifest / resource bağlantısı | PASS | XML plist parse edildi; UserDefaults/CA92.1 ve Runner resource bağlantısı statik testlerle doğrulandı. |
| Tracking/collection hakkında asılsız No/False eklenmemesi | PASS | Manifest yalnızca required-reason bölümünü içeriyor. SDK manifestlerine dokunulmadı. |
| Native Swift/XCTest / arşiv | MANUAL CHECK REQUIRED | 5 yeni native test eklendi; Mac/Xcode olmadığı için çalıştırılmadı. Native archive içeriği ayrıca kontrol edilmeli. |
| Screenshot kaynak seçimi | PASS | Tam seçilmiş SHA = gerçek checkout HEAD şartı. Eksik/kısa/farklı SHA durdurulur; eski commit pin'i/fetch/fallback yok. |
| iPad model/runtime/ölçü korumaları | PASS | M4/M5/12.9 fallback, inventory, doğal 2064×2752 veya 2048×2732 kontrolleri korundu. |
| Screenshot helper testleri | PASS | Mevcut 25 test korunarak 5 kaynak testi eklendi: toplam **30 başarılı**. |
| Gerçek simulator/VNC görüntüleri | MANUAL CHECK REQUIRED | Codemagic veya simulator çalıştırılmadı; sentetik test PNG header'ları gerçek screenshot değildir. |
| Yerel TR/EN politikalar | PASS | Yeni ATT açıklamaları değiştirilmedi; manifest ve native değişiklikle tutarlı. |
| Pages source doğrulaması | PASS | Canlı GitHub API: source branch `main`, path `/docs`, status `built`. Ayarlar değiştirilmedi. |
| Güncel politikaların canlı yayını | MANUAL CHECK REQUIRED | Henüz push yok; canlı sitenin eski içeriği bu görevde yayımlanarak değiştirilmedi. |
| Analyze / genel / ATT testleri | PASS | Analyze temiz; **585 genel**, ayrıca yeniden çalıştırılan **77 ATT/reklam** testi başarılı. |
| Responsive matris | PASS | **5.904/5.904**, 0 başarısız; önceki denetimle aynı 40 ekran/senaryo anahtarı. |
| Ek Python güvenlik/resource testleri | PASS | **6 başarılı**; signing şablonu, debug fallback yasağı, manifest ve Runner resource bağlantıları. |
| Diff / sürüm / checkpoint koruması | PASS | Diff whitespace hatası yok; sürüm +6, HEAD ve önceki üç checkpoint korundu. |

## Android signing düzenlemeleri ve doğrulama

`android/app/build.gradle.kts` içindeki önceden mevcut yerel signing farkı ayrıntılı incelendi ve korundu:

- `android/key.properties` Java Properties olarak okunur; gerçek değerler dosyaya/koda gömülmez.
- Release build yalnızca ayrı `release` signing config'ini kullanır. `getByName("debug")` fallback'i yoktur.
- Release görevleri `validateReleaseSigning` doğrulamasına bağlıdır. Dosya okunamıyorsa, dört gerekli alandan biri boşsa veya store dosyası yoksa işlem durur.
- Debug/configuration görevleri doğrulamaya bağlanmaz; release credentials eksikliği debug kullanımını bloklamaz.
- Mevcut upload anahtarı, alias ve parolalar değiştirilmedi. Yeni anahtar üretilmedi.

Bu dosya HEAD'e göre zaten değişikti; bu aşamada üzerine ek bir Gradle değişikliği yapılmadı. Sonraki onaylı commit'te gerekli yayın kaynağı olarak değerlendirilmelidir; temiz checkout'taki eski debug signing'e dönülmemelidir.

### Gerçek sertifika kontrolü

Mevcut store ve private key, yerel bir Java denetiminde açıldı. Parolalar süreç argümanına konmadı; yalnızca properties dosyasının yolu geçirildi. Kod exception mesajı/stack trace basmaz. Sertifika digest'i public bilgidir; özel anahtar veya parola değildir.

**Upload sertifikası SHA-256:**

```text
3C:09:5A:06:71:8B:8B:29:FC:DA:50:75:E9:61:7D:99:55:19:02:FA:8A:93:B5:D9:D4:14:19:CF:C2:A4:4B:40
```

**MANUAL CHECK REQUIRED:** Google Play Console → App integrity / Uygulama bütünlüğü → **Upload key certificate / Yükleme anahtarı sertifikası** SHA-256 değeriyle karşılaştırın. App signing key certificate değeri farklı olabilir; bu tek başına hata değildir. Bu görevde Play Console sertifikasına erişilip eşleşme doğrulanmadı. Yeni AAB imzası da henüz üretilmedi.

### Sırların Git güvenliği

- `git ls-files` gerçek `android/key.properties`, `.jks`, `.keystore`, `.p12`, `.p8` için kayıt döndürmedi.
- `git check-ignore -v`: `android/.gitignore:12` properties'i, satır 13–14 keystore uzantılarını yok sayıyor.
- Gerçek upload store dosyası proje dışındadır. Git'e eklenmedi.
- `android/key.properties.example` iki boş parola alanı, örnek store yolu ve şablon alias içerir; gerçek signing sırrı içermez. Bu şablon gerekli ve yayın hazırlığı kapsamına uygundur.
- `.vs/`, `store_assets/` ve diğer yerel dosyalar değiştirilmedi/silinmedi. `git add` kullanılmadı.

### Gradle testleri

Gerçek projede yalnızca `:app:validateReleaseSigning --offline` çalıştırıldı: **başarılı**. AAB/IPA/packaging yapılmadı.

Eksik credential testleri `build/signing_guard_probe/` altında ayrı Android proje kopyasında yapıldı. Gerçek `key.properties` ve anahtarlar bu kopyaya **alınmadı**; gerçek dosyalar test için taşınmadı veya yeniden adlandırılmadı.

| İzole senaryo | Beklenen sonuç | Gerçek sonuç |
|---|---|---|
| key.properties yok | Guard hata vermeli | PASS — exit 1, okunabilir properties gerektiğini belirtti |
| Şablon/boş parolalar | Guard eksik alanları reddetmeli | PASS — exit 1, yalnızca eksik alan adlarını belirtti |
| Dört dummy alan var, keystore yok | Guard dosya yokluğunu reddetmeli | PASS — exit 1, keystore bulunmadığını belirtti |
| Credential yok, debug görev grafiği | Yapılandırma başarılı olmalı | PASS — exit 0, `:app:assembleDebug SKIPPED` dry-run; release guard debug grafiğinde yok |

Bu üç kontrollü exit 1, beklenmeyen test başarısızlığı değildir; güvenlik korumasının beklendiği gibi çalıştığı kanıtıdır. Tam debug/release derlemesi yapıldığı iddia edilmiyor. Gradle 9'a ilişkin mevcut deprecation uyarısı görüldü; kullanılan Gradle 8.13 altında doğrulama başarılı.

## UserDefaults erişiminin kapsamı

Eski `UserDefaults.standard.dictionaryRepresentation()` çağrısı bütün defaults arama alanlarından birleşmiş veri alabiliyordu. Yeni `adsConsentSignals(defaults:applicationID:)`:

1. Production'da applicationID'yi yalnızca `Bundle.main.bundleIdentifier` üzerinden alır. Kimlik yoksa `unknown:0` dönülür; reklam uygunluğu fail-closed kalır.
2. `persistentDomain(forName: applicationID)` ile yalnızca uygulamanın kendi kalıcı preferences alanını okur. Global, managed, registration veya başka app/app-group domain'i istenmez.
3. Snapshot'a yalnızca `IABTCF_`, `IABGPP_`, `IABUSPrivacy_` ailelerini alır. Dinamik GPP bölüm anahtarları ve TCF publisher restriction alanları dahil olduğundan eski değişiklik algılama kapsamı korunur.
4. ATT durumu + rıza snapshot'ı önceki değerle aynı şekilde karşılaştırılır. Değişim/silme revizyonu değiştirir; Dart tarafındaki reklam invalidation/generation kontrolleri değiştirilmemiştir.
5. Ham rıza metni, preferences sözlüğü veya kişisel kimlik Dart'a/loga gönderilmez; native kanal yalnızca ATT durumu ve oturum içi revizyon döndürür.

**Kapsam sınırı:** Bu çözüm, tek tek bilinen anahtarlar için ayrı disk okuması yaptığını iddia etmez. Foundation uygulamanın kendi domain'inin geçici sözlük kopyasını döndürür; diğer uygulama ayarları snapshot'a alınmaz veya saklanmaz. Sabit bir kısa anahtar listesi yerine namespace filtresi korunarak yeni/region-dependent IAB alanlarının değişikliklerini kaçırma riski önlendi. Sistem genelindeki preferences taraması kaldırılmıştır.

Google/IAB belgeleri uygulama içi TCF/GPP tercihlerini UserDefaults'ta tanımlar. Bu veriler UMP tarafından aynı uygulama sandbox'ına yazılır. Native helper bu değerleri hedefleme profili, fingerprint veya cihaz kimliği üretmek için kullanmaz; yalnızca izin değişince eski reklamın gösterilmesini engelleyen yerel durum karşılaştırmasını yapar. SDK'nın kendi reklam veri işleme davranışı ayrıca değerlendirilir.

## Privacy Manifest ve Apple gerekçesi

`ios/Runner/PrivacyInfo.xcprivacy` eklendi. İçeriği:

```xml
<dict>
    <key>NSPrivacyAccessedAPITypes</key>
    <array>
        <dict>
            <key>NSPrivacyAccessedAPIType</key>
            <string>NSPrivacyAccessedAPICategoryUserDefaults</string>
            <key>NSPrivacyAccessedAPITypeReasons</key>
            <array>
                <string>CA92.1</string>
            </array>
        </dict>
    </array>
</dict>
```

**CA92.1 dayanağı:** Apple bu gerekçeyi uygulamanın yalnızca kendi erişebildiği preferences bilgileri için tanımlar; başka uygulama veya sistem tarafından yazılan bilgileri okumaya yetki vermez. Yeni kod, sistem/başka app domain'i yerine kendi bundle domain'ini okuduğu ve yerel rıza kontrolü yaptığı için bu koşula göre sınırlandırıldı. SDK wrapper'larına özel C56D.1, App Group gerekçesi 1C8F.1 veya MDM gerekçesi AC6B.1 seçilmedi.

Manifestin yeni dosya referansı Runner grubuna, build-file referansı **Runner PBXResourcesBuildPhase** listesine bağlandı. XML parse ve bu target bağlantıları Python testlerinde başarılı. RunnerTests target'ına yanlışlıkla eklenmedi.

`NSPrivacyTracking=false`, boş tracking domains veya boş collected-data listesi eklenmedi. Bu manifest yalnızca Runner'ın required-reason kullanımını bildirir; uygulama/SDK'lar için toplu “tracking yok / veri toplanmıyor” beyanı değildir. Google'ın orijinal SDK manifestleri değiştirilmedi. App Privacy formu ve SDK Tracking Yes bilgileri ayrı sorumluluk olarak kalır.

### Native testler ve arşivde kontrol edilecekler

`ios/RunnerTests/RunnerTests.swift` içindeki 3 yön testi korundu, şu 5 test eklendi:

- TCF/GPP/USPrivacy ve dinamik bölüm anahtarlarının alınması; oyuncu adı gibi ilgisiz alanların alınmaması.
- Her rıza ailesindeki değer değişikliği/silmenin farklı snapshot üretmesi.
- İlgisiz uygulama preferences değişikliğinin rıza snapshot'ını değiştirmemesi.
- Registration domain'deki sahte rıza değerinin uygulama kalıcı domain'inden okunmuş sayılmaması.
- Başka uygulama domain'inin rıza kaynağı olamaması.

**MANUAL CHECK REQUIRED:** Toplam 8 XCTest, Windows'ta çalıştırılmadı. Mac'te Swift derlemesi ve bu testler çalıştırılmalı; yeni `.app` kökünde Runner manifestinin ve SDK manifestlerinin bulunduğu Xcode Privacy Report ile doğrulanmalı. Gerçek UMP tercihi değişimi/geri alma, app background/resume ve izin değişince cached ad'in bırakılması native cihazda tekrar test edilmeli. SDK'nın kendi telemetrisinin tamamına ilişkin ağ garantisi verilmez.

## iPad screenshot workflow değişiklikleri

Yalnızca bağımsız `ipad-store-screenshots` düzenlendi; production Workflow Editor ayarlarına dokunulmadı.

- Sabit eski commit kaldırıldı. `CM_COMMIT` tam 40 karakterli SHA olarak `--source-commit` ile verilir.
- `resolve_source_commit`, seçilen SHA'yı gerçek `git rev-parse --verify HEAD^{commit}` çıktısıyla karşılaştırır.
- Eksik/kısa/geçersiz SHA, checkout uyuşmazlığı veya Git hatasında işlem durur. Eski commit fetch'i veya alternatif source fallback'i yoktur.
- `git archive` doğrulanmış aynı SHA'dan export yapar. Dirty/untracked/ignored çalışma dosyaları alınmaz.
- `session.json` ve `result.json` doğrulanmış kaynak SHA'sını kaydeder; session açılırken checkout tekrar doğrulanır.
- M4/M5/uygun 12.9 iPad fallback'i, envanter, runtime uyumluluğu, gerçek framebuffer ölçüsü ve doğal PNG doğrulaması korundu.
- VNC yardımcıları, 15 dakikalık çekim penceresi, 35 dakika üst sınırı ve PNG/JSON/ZIP artifacts yolları korundu. Yapay görüntü üretimi veya resize eklenmedi.
- Documentation artık güncel checkout seçimini anlatıyor; kaynak tekrarlanabilirliği ile Podfile.lock yokken native dependency çözümünün bire bir tekrarlanabilirliği birbirine karıştırılmıyor.

**30 helper testi başarılı:** Eski 25 senaryo korunmuştur; sabit commit'e özgü eski source assertion'ı yeni zorunlu checkout sözleşmesini denetleyecek şekilde güncellendi. Eklenen 5 senaryo full-SHA zorunluluğu, mismatch, Git hata durumunda fallback olmaması, gerçek geçici Git reposunda doğru commit/dirty dosya ayrımı ve `prepare` export + provenance kontrolüdür. Model/runtime/ölçü/VNC/artifact beklentileri gevşetilmedi.

Testlerin geçici fixture Git repolarındaki örnek commit'ler Oynika deposunda commit oluşturmaz; yalnızca kaynak seçimi ve archive davranışını ölçer.

**MANUAL CHECK REQUIRED:** Bu yerel değişiklikler onayla commit/push edilmeden Codemagic onları kullanamaz. Gerçek simulator/VNC çalışması ve beş ekranın görsel kontrolü henüz yapılmadı. Bu görevde workflow başlatılmadı, testte kullanılan sentetik PNG header'ları mağaza screenshot'ı olarak kaydedilmedi.

## Gizlilik politikaları ve korunan reklam davranışı

`docs/privacy.html` ve `docs/privacy-en.html` HEAD'teki güncel halleriyle aynen korundu. Her iki dilde ATT reddedildiğinde reklamsız kullanım, authorized + uygun bölgesel tercihlerde reklam, Publisher First-Party ID'nin kapalı kalması ve eski reklamların bırakılması açıklamaları mevcut. Yeni manifest bu beyanlarla çelişen bir No/False eklemiyor.

GitHub Pages canlı API sorgusu: **main /docs**, status **built**. Politika yayını veya Pages ayarı değişikliği yapılmadı. Dolayısıyla önceki rapordaki canlı eski politika içeriğinin güncellenmesi hâlâ sonraki onaylı push/publish adımıdır.

HEAD ile karşılaştırmada aşağıdakiler değiştirilmedi:

- `lib/core/ads/google_ads_backend.dart`: UMP/ATT kapıları ve FPF ID kapatma.
- `lib/core/ads/ads_service.dart`: izin revizyonu, cache invalidation, preload ve ortak 90 saniyelik sınır.
- `lib/core/ads/ad_units.dart`: Android/iOS üretim ve test reklam kimlikleri.
- Dört oyunun kaynakları, kart havuzları ve responsive A/B/C yerleşimleri.
- Telefon/tablet yön politikası ve Ben Kimim? sensörleri.
- iOS ATT açıklamaları/yerelleştirmeler, Android reklam davranışı, SDK bağımlılık sürümleri.
- `pubspec.yaml`: **1.0.0+6**.

ATT olmadan iOS reklam isteği engeli, izin hatasında ücretsiz oyun, Android'in kendi UMP davranışı ve QA/test modu ayrımı mevcut 77 regresyonda tekrar geçti. Kaynak/mock testini gerçek iOS izin penceresi testi olarak yorumlamayın.

## Test sonuçları

| Kontrol | Sonuç | Kanıt |
|---|---|---|
| FVM Flutter analyze | PASS | No issues found; `build/blockers_analyze.log` |
| Genel Flutter testleri | PASS | **585/585**, `build/blockers_general.log` |
| ATT/reklam regresyonları | PASS | **77/77**, `build/blockers_att.log`; 585'in alt kümesidir |
| Responsive matris | PASS | **40 ekran testi, 5.904/5.904 ölçüm**, 0 hata; `build/blockers_matrix_0.log` … `blockers_matrix_3.log` |
| Önceki denetimle matris karşılaştırması | PASS | 0 eksik/ek senaryo, 0 yeni/mevcut hata, 0 issue-kind değişimi; `build/blockers_responsive/comparison.json` |
| Screenshot helper | PASS | **30/30**, `build/blockers_screenshot_tests.log` |
| Güvenlik/manifest/resource Python testleri | PASS | **6/6**, `build/blockers_static_tests.log` |
| Native XCTest | MANUAL CHECK REQUIRED | 3 mevcut + 5 yeni = 8; Windows'ta çalıştırılamadı |
| Gerçek signing validation | PASS | `build/blockers_signing_valid.log`, yeni AAB üretimi yok |
| Private key erişimi / public digest | PASS | `build/blockers_signing_certificate.log`; secret içermez |
| Credential yok/boş/keystore yok | PASS | `blockers_signing_missing.log`, `blockers_signing_blank.log`, `blockers_signing_no_key.log` |
| Debug signing bağımsızlığı | PASS | `build/blockers_debug_no_signing.log`; yalnızca dry-run |
| `git diff --check` | PASS | Whitespace hatası yok; mevcut LF/CRLF uyarıları içerik hatası değil |

Test kaynakları veya matristeki ölçüm beklentileri silinmedi, skip eklenmedi. Yeni Flutter oyun/UI testi gerektiren bir davranış değişikliği yapılmadı; yeni davranış testleri native preferences ve Python kaynak/güvenlik kontrolleridir.

585 genel + 40 matris ekran testi = **625 Flutter testi**. 77 ATT/reklam testi bu genel paketin yeniden koşulan alt kümesidir; toplam sayıya ikinci kez eklenmez. 5.904 sayısı test metodu değil, ölçüm kombinasyonudur. Ayrıca **36 Python testi** (30 screenshot + 6 statik güvenlik) başarılıdır. Yeni **5 native XCTest** çalıştırılmayı bekler; başarılı test sayısına dahil edilmedi.

Tam matris kanıtı: `build/blockers_responsive/summary.json`, `comparison.json`, `combinations.csv`, `screen_summary.md`. Başlangıç karşılaştırması `build/readiness7_responsive` üzerinden yapıldı; aynı 5.904 kombinasyon korundu. Üretim UI veya matris ölçüm yardımcılarına değişiklik yapılmadı.

## Değiştirilen / kapsamına alınan dosyalar

| Dosya | Düzenleme |
|---|---|
| `android/app/build.gradle.kts` | Önceden mevcut güvenli upload signing düzenlemesi incelenip doğrulandı; bu görevde ilave değişiklik yok |
| `android/key.properties.example` | Önceden mevcut untracked şablon incelendi; secretsiz ve yayın hazırlığına uygun |
| `ios/Runner/AppDelegate.swift` | App-only domain snapshot helper'ı, geniş dictionaryRepresentation çağrısının kaldırılması |
| `ios/Runner/PrivacyInfo.xcprivacy` | Yeni UserDefaults/CA92.1 required-reason manifesti |
| `ios/Runner.xcodeproj/project.pbxproj` | Runner manifest file/build/resource referansları |
| `ios/RunnerTests/RunnerTests.swift` | 5 yeni app-domain/rıza snapshot testi |
| `codemagic.yaml` | Screenshot kaynağını seçilmiş CM_COMMIT'e bağlama |
| `tool/ipad_screenshots.py` | Tam SHA/checkout doğrulaması, eski source fallback'inin kaldırılması, provenance |
| `tool/test_ipad_screenshots.py` | Eski 25 testin korunması ve 5 yeni kaynak testi |
| `tool/test_release_blockers.py` | 6 yeni portatif güvenlik/manifest/resource sözleşme testi |
| `docs/ipad_store_screenshots.md` | Güncel kaynak seçimi ve yeniden üretim talimatları |
| `docs/release_blockers_fix.md` | Bu rapor |

Signing denetimi Java kaynağı, izole Gradle kopyası ve test logları yalnızca ignored `build/` altındadır; kaynak commit'i için önerilmez. `docs/release_readiness_build_7.md`, `.vs/`, `store_assets/` ve önceden mevcut diğer yerel çalışmalar korunmuştur.

Git: `main`, HEAD `865426991ab78da0a4320f0051319beaf2ba3408`; mevcut tracking referansına göre 3 checkpoint ileride. Staged dosya yok. Yukarıdaki kaynak/test/dokümantasyon dosyaları çalışma ağacında bırakıldı; gerçek signing bilgileri ignored durumda. Bu görev uzak dala değişiklik göndermedi.

## Yayın öncesi kalan manuel kontroller

1. **MANUAL CHECK REQUIRED:** Console upload fingerprint karşılaştırması; mevcut anahtarı değiştirmeden doğru imza zincirini teyit edin.
2. **MANUAL CHECK REQUIRED:** Onaylı dosyalar için ayrı commit/push kararı. Şu anda HEAD `8654269` ve önceki A/B `6b9932d`, ATT `506498c` checkpoint'leri korunuyor; uzak dal değişmedi.
3. **MANUAL CHECK REQUIRED:** Mağazalarda daha yüksek numara kullanılmadığını doğrulayıp sonraki onayla +7'ye geçin. Bu görevde +6 korunmuştur.
4. **MANUAL CHECK REQUIRED:** Mac/Xcode native build + 8 XCTest; app bundle içindeki Runner ve SDK manifestleri, ATT TR/EN resource'ları, framework sürümleri ve Privacy Report.
5. **MANUAL CHECK REQUIRED:** Fiziksel iPhone/iPad'de ilk kurulum, ATT allow/deny/restricted/notDetermined, GDPR kabul/ret/özel tercih, çevrimdışı açılış, sonradan izin geri alma ve eski reklamın gösterilmemesi.
6. **MANUAL CHECK REQUIRED:** App Privacy/Play Data Safety ve AdMob partner/mesaj ayarları; SDK Device ID Tracking Yes beyanını yok saymadan kesinleşmeyen alanları panel/SDK kanıtıyla tamamlayın.
7. **MANUAL CHECK REQUIRED:** Onaylı güncel politikaların Pages'te yayımlanması ve canlı TR/EN metin kontrolü.
8. **MANUAL CHECK REQUIRED:** Yeni kaynak commit'iyle gerçek iPad VNC screenshot çalışması; doğal PNG ölçüsü ve beş ekranın insan tarafından görsel kontrolü.
9. **MANUAL CHECK REQUIRED:** Sonraki ayrı onayla üretilecek AAB/IPA'nın gerçek sürüm/imza/manifest/SDK incelemesi ve Android 16 KB/cihaz güncelleme testi. Bu görevde release artifact üretilmedi.

## Resmî dayanaklar

- [Apple — Required-reason API kullanımı](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api)
- [Apple — UserDefaults ve CA92.1 gerekçesi](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype)
- [Apple — persistentDomain(forName:) domain kapsamı](https://developer.apple.com/documentation/foundation/userdefaults/persistentdomain(forname:))
- [Apple — TN3183 manifest girişleri](https://developer.apple.com/documentation/technotes/tn3183-adding-required-reason-api-entries-to-your-privacy-manifest)
- [Google — iOS GDPR rızasının yerel depodan okunması](https://developers.google.com/admob/ios/privacy/gdpr)
- [Google — ABD/GPP sinyalleri](https://developers.google.com/admob/ios/privacy/us-states)
- [IAB — GPP in-app storage](https://github.com/InteractiveAdvertisingBureau/Global-Privacy-Platform/blob/main/Core/CMP%20API%20Specification.md)

CA92.1'in tam koşulları Apple'ın resmî documentation JSON içeriğinden de kontrol edildi; sadece örnek bir şablondan kopyalanarak gerekçe seçilmedi. Yerel snapshot'ın uygulama kapsamı daraltıldıktan sonra bu gerekçe kullanıldı.

**İşlem sınırları korundu:** Commit/push, sürüm artırımı, yeni keystore, release AAB/IPA, Codemagic veya mağaza gönderimi yok. Native iOS doğrulaması ve yayın için kullanıcı onayı bekleniyor.
