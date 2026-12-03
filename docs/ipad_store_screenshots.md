# Oynika — 13 inç iPad screenshot workflow

## Kapsam ve durum

Workflow: `ipad-store-screenshots`, kökteki `codemagic.yaml` içinde. Yalnızca manuel
başlatılır; store publishing, IPA export, imzalama ve otomatik tetikleyici yoktur.
Mevcut Workflow Editor production ayarları değiştirilmez. Production uygulamasını
YAML'a taşımayın; screenshot için YAML workflow'unu ayrı seçin. Hesabın arayüzü bunu
aynı app kaydında sunmuyorsa aynı GitHub reposuna bağlı ayrı Codemagic app kaydı
kullanın; mevcut production kaydının yapılandırma türünü değiştirmeyin.

Uygulama kaynakları tam olarak
`8eba67423fe6d95bd666917f7f71f76bfe0a5c9b` commit'inden `git archive` ile
`build/ipad-screenshot-source/` dizinine alınır. Yeni workflow commit'indeki
uygulama dosyaları derlenmez. Versiyon `1.0.0+6` kalır. Flutter 3.38.10,
Xcode 26.6 ve M2 macOS builder seçilidir. Xcode sürümü ilgili hesapta yoksa
başlatmadan önce uygun makine imajı kontrol edilmelidir; otomatik Xcode/runtime
indirme yapılmaz.

Device type yalnızca `com.apple.CoreSimulator.SimDeviceType.iPad-Pro-13-inch-M4`.
Kurulu ve kullanılabilir iOS runtime seçilir; cihaz/runtime yoksa erken hata verir.
Başka iPad/iPhone modeliyle veya görsel ölçekleyerek devam etmez.

**Bu dosya hazırlanırken Codemagic/Mac/Simulator çalıştırılmadı.** Windows kontrolleri
gerçek iPad görüntüsünün, VNC bağlantısının veya native build'in başarılı olduğunu
kanıtlamaz. Tam source commit sabit olsa da bu commit'te iOS Podfile.lock yoktur:
native SDK çözümlemesi Build 6 ile bire bir aynı olacağı garantisi vermez. Çözülen
Podfile.lock sonuç JSON'una eklenir. Bu bir simulator debug çekimidir; release IPA'nın
yeniden üretilmesi değildir. Mevcut UI kodu ve asset'ler değiştirilmez.

## Onaydan sonra Codemagic'te başlatma

1. Bu workflow ve yardımcı dosyalar onayla commit/push edildikten sonra onları içeren
   branch/commit'i seçin. **Workflow için eski 8eba674'ü seçmeyin:** o commit'te bu
   workflow yoktur; workflow zaten uygulamayı eski commit'ten ayrıca çıkarır.
2. Ayrı `ipad-store-screenshots` workflow'unu seçin. Production workflow'unu seçmeyin.
3. Store publishing veya Apple API key bağlantısı eklemeyin. Production environment
   secret gruplarını bu workflow'a bağlamayın. QA/test/EEA dart-define eklemeyin.
4. `Start new build` penceresinde **Enable SSH/VNC access** kutusunu işaretleyin.
   Codemagic bunu güvenlik nedeniyle her build için elle ister; YAML tek başına
   VNC erişimini açamaz. VNC erişimini build biterken değil, çalışırken açın.
5. `Explore build machine via SSH or VNC/RDP client` bölümündeki o build'e özel
   Host, Port, Username ve Password bilgilerini Windows VNC Viewer'a girin.
   Adres biçimi `Host:Port`. Bu bilgileri repoya veya sohbet raporuna koymayın.
6. Mac masaüstü açılır. `Open Simulator and wait...` adımını bekleyin. Logdaki
   `VNC READY` yardımcıların kurulduğunu belirtir; uygulamanın splash'i bitip
   Ana Sayfa gerçekten görünene kadar çekime başlamayın. Simulator penceresi
   arka plandaysa Dock'tan Simulator'ı seçin.

## Beş görüntüyü alma

Simulator'a normal dokunma/tıklamalarla müdahale edin; gerçek ekranları açın.
Klavye, consent formu, splash, menü veya reklam ekranı açıkken çekim yapmayın.
UMP gerekli bir form açarsa normal kullanıcı akışıyla tamamlayın; rızayı zorla
verilmiş sayan bir ayar yoktur. Debug modunda mevcut resmi test reklam seçimi
kullanılır. Reklamın üstüne tıklamayın.

1. Simulator'ı portrait tutun. Varsayılan appearance açık temadır. Üst durum çubuğu
   9:41 ve dolu batarya olarak düzenlenir; uygulama tasarımına müdahale edilmez.
2. Ana Sayfa görünürken Mac masaüstündeki `Oynika-01-home.command` dosyasını çift
   tıklayın. `01-home.png` kaydedilir. VNC penceresinin fotoğrafı değil, simulator
   framebuffer'ı alınır; Terminal/masaüstü görüntüye dahil olmaz.
3. Simulator'a dönün, Tabu kartına girin. Ayar ekranı tamamen yerleşip klavye
   kapandıktan sonra `Oynika-02-tabu.command` dosyasını çalıştırın.
4. Geri dönüp Sessiz Sinema ayarlarını açın; `Oynika-03-charades.command` kullanın.
5. Aramızdaki Casus ayarlarını açın; `Oynika-04-undercover.command` kullanın.
6. Ben Kimim? ayarlarını açın; `Oynika-05-who-am-i.command` kullanın. Bu beşli set
   portrait ayar ekranlarını içerir. Aktif Ben Kimim? oyunu landscape'dir; landscape
   resmi bu portrait dosyanın yerine kaydetmeyin. İlave yatay set ayrı kapsamdır.
7. Tekrar çekmek için aynı yardımcıyı yeniden çalıştırın; yalnızca o PNG yenilenir.

Alternatif: Mac Terminal'de aşağıdaki komutu çalıştırın (`CM_BUILD_DIR` terminalde
boşsa workflow logunda görünen mutlak proje diziniyle değiştirin):

```sh
cd "$CM_BUILD_DIR"
python3 tool/ipad_screenshots.py capture --root "$PWD" --name 01-home
```

## Görsel kontrol ve bitirme

Finder → proje → `build/ipad_screenshots/` altındaki beş PNG'yi Preview ile açın.
Simulator penceresinin zoom oranı PNG çözünürlüğünü etkilemez.

- Her resim kendi dosya adıyla eşleşen ekranı göstermeli.
- Başlıklar, ikonlar, oyun kartları ve alt butonlar kırpılmamalı.
- SafeArea, boşluklar, kontrast ve alt navigasyon kontrol edilmeli.
- Kırmızı/sarı overflow işaretleri veya Flutter hata ekranı bulunmamalı.
- Uygulamanın bazı bölümleri genişlik sınırı nedeniyle iPad'de ortalanmış ve
  kenarları boş görünebilir; bu mevcut tasarımdır. Görsel olarak ayrıca değerlendirilmeli.
- Koyu tema kontrolü için Simulator → Features → Toggle Appearance kullanılabilir.
  Kontrol sonrasında aynı beşli set için açık temaya dönün. Koyu tema dosyalarını
  ayrı set olmadan açık tema dosyalarıyla karıştırmayın.
- İsim alanlarını düzenleyip yazılım klavyesi açıkken erişimi kontrol edin;
  screenshot çekmeden önce klavyeyi kapatın. Sorun varsa kodu değiştirmeden raporlayın.

Kontroller tamamlanınca `Oynika-finish.command` dosyasını çift tıklayın.
Bu yardımcı beş dosyanın varlığını ve **2064 × 2752** boyutlarını doğrular;
eksik/yanlış boyutlu dosya varsa bitirmez. **Ekranın doğru içerik olduğunu otomatik
anlamaz; görsel kontrol size aittir.** Yanlış portrait ölçüsü çıktığında simülatör
modelini/rotasyonu düzeltin; resimleri esnetmeyin.

Başarılı bitirmede workflow birkaç saniye içinde toparlanıp ZIP/artifact üretir.
Codemagic'teki **Cancel build** düğmesini normal bitirme için kullanmayın; artifact
toplama tamamlanmayabilir. VNC'yi kapatmak da bitirme işareti sayılmaz.

## Süre ve dakika kontrolü

- Çekim adımı en fazla **15 dakika** bekler; süre uzatılmaz/sonsuz döngü yoktur.
- Bitir yardımcı komutu başarılı olunca bekleme hemen sona erer.
- Toplam workflow limiti **35 dakika** (kurulum + build + çekim).
- Çekim tamamlanmadan normal başarıyla kapanmaz. Süre aşımı/hata/iptal halinde
  garanti verilemez: 15 dakika sonunda eksik çekim hata sayılır ve mevcut dosyalar
  paketlenir. Codemagic'in 35 dakikalık zorla sonlandırması final paketlemeyi kesebilir.
- Tek simulator build üretilir; capture sırasında tekrar build yapılmaz.
- İlk kurulumun süresi hesaba/imaja bağlıdır. 15 dakikalık çekim penceresi için
  başlamadan ekran listesini ve VNC Viewer'ı hazırlayın. Gereksiz yere ikinci build
  başlatmayın. Uygulama açılmazsa canlı adımın loguna bakıp oturumu sonlandırın.

## İndirme ve artifacts

Workflow bitince build sayfasının Artifacts bölümünden:

- `01-home.png` … `05-who-am-i.png`
- `ipad_screenshots.zip`
- `session.json`: kaynak SHA, simulator/runtime ve araç sürümleri
- `result.json`: tamamlanma durumu, bulunan dosyalar ve native Podfile.lock

dosyalarını indirin. `captured` sonucu insan tarafından görsel onay verildiği
anlamına gelmez. Kayıtlar gizli anahtar/VNC parolası içermez; ham SDK logları artifact
olarak yüklenmez. Flutter rendering overflow görülürse workflow hata verir, eldeki
resimler teşhis için saklanır. Bu kontrol bütün UIKit/yerleşim hatalarını yakalayamaz.

## Yerel teknik kontroller

```powershell
python -B -m unittest discover -s tool -p test_ipad_screenshots.py -v
git diff --check
```

Testlerde yalnızca PNG başlık/ölçü kontrolü için sentetik header kullanılır; test
dosyaları gerçek screenshot olarak sunulmaz. PyYAML yalnızca yerel YAML testinde
kullanılır; macOS capture helper'ı Python standart kütüphanesiyle çalışır.

## Resmî kaynaklar

- [Apple screenshot ölçüleri](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications)
- [Codemagic Windows üzerinden VNC erişimi](https://docs.codemagic.io/troubleshooting/accessing-builder-machine-via-ssh/)
- [Codemagic screenshot seçenekleri](https://help.codemagic.io/articles/9521456866-how-can-i-take-app-store-screenshots-without-a-mac-using-codemagic)
- [Codemagic YAML yapılandırması](https://docs.codemagic.io/yaml-basic-configuration/yaml-getting-started/)
