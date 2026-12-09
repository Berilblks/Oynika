# Oynika — 13 inç iPad screenshot workflow

## Kapsam ve durum

Workflow: `ipad-store-screenshots`, kökteki `codemagic.yaml` içinde. Yalnızca manuel
başlatılır; store publishing, IPA export, imzalama ve otomatik tetikleyici yoktur.
Mevcut Workflow Editor production ayarları değiştirilmez. Production uygulamasını
YAML'a taşımayın; screenshot için YAML workflow'unu ayrı seçin. Hesabın arayüzü bunu
aynı app kaydında sunmuyorsa aynı GitHub reposuna bağlı ayrı Codemagic app kaydı
kullanın; mevcut production kaydının yapılandırma türünü değiştirmeyin.

Uygulama kaynakları Codemagic'te **seçilen checkout commit'inden** `git archive`
ile `build/ipad-screenshot-source/` dizinine alınır. `CM_COMMIT` tam 40 karakterli
SHA olarak `--source-commit` ile geçirilir ve gerçek checkout `HEAD` ile eşleşmesi
zorunludur. Eksik/kısa SHA veya farklı checkout durumunda işlem durur; geçmiş
sürüme dönüş, otomatik fetch veya eski Build 6 pin'i yoktur. Değiştirilmiş,
izlenmeyen ve ignored yerel dosyalar archive'a katılmaz. Aynı commit tekrar
seçilerek kaynaklar yeniden üretilebilir; `session.json` ve `result.json` bu SHA'yı
kaydeder. Versiyon bu çalışma için `1.0.0+6` kalır. Flutter 3.38.10,
Xcode 26.6 ve M2 macOS builder seçilidir. Xcode sürümü ilgili hesapta yoksa
başlatmadan önce uygun makine imajı kontrol edilmelidir; otomatik Xcode/runtime
indirme yapılmaz.

İlk adım `xcrun simctl list devicetypes/devices/runtimes --json` envanterlerini
ayrı ayrı loglar ve `simulator-inventory.json` artifact'ine yazar. Öncelik sırası:
13 inç iPad Pro M4 → M5 → 12.9 inç iPad Pro 6./5./4./3. nesil. Gerçek cihaz
tipinin adı ve identifier'ı noktalama farkları normalleştirilerek aynı modele
işaret etmeli; iPhone ve 11 inç iPad seçilmez. Identifier sabit bir yazıma bağlı değildir.
Uygun mevcut cihaz varsa type identifier üzerinden yeniden kullanılır; yoksa
kurulu device type ile bir cihaz oluşturulur. Runtime'ın kullanılabilirliği ve
device type'ın minimum/maksimum runtime sınırları denetlenir.

13 inç M4/M5 için **2064 × 2752**, 12.9 inç modeller için **2048 × 2732** doğal
portrait PNG beklenir. Flutter derlenmeden önce boot edilen cihazdan geçici bir
framebuffer PNG alınır ve gerçek çözünürlük kontrol edilir. Yatay tutulmuş mevcut
cihaz bu kontrolden geçebilir; asıl beşli çekimde portrait zorunludur. Ekran görüntüsü
esnetilmez/kırpılmaz. Desteklenen model/runtime yoksa açıklayıcı hata ve envanterle
erken durulur; runtime indirme veya Flutter build başlatılmaz.

**Bu dosya hazırlanırken Codemagic/Mac/Simulator çalıştırılmadı.** Windows kontrolleri
gerçek iPad görüntüsünün, VNC bağlantısının veya native build'in başarılı olduğunu
kanıtlamaz. Kaynak SHA sabitlenmiş olsa da seçilen commit'te iOS Podfile.lock yoksa
native SDK çözümlemesinin başka bir çalışmayla bire bir aynı olacağı garanti edilmez. Çözülen
Podfile.lock sonuç JSON'una eklenir. Bu bir simulator debug çekimidir; release IPA'nın
yeniden üretilmesi değildir. Mevcut UI kodu ve asset'ler değiştirilmez.

## Onaydan sonra Codemagic'te başlatma

Önce onaylı güncel değişikliklerin GitHub'a gönderilmiş olması gerekir. Bu görevde
commit/push veya Codemagic çalıştırılmadı. Build başlatırken doğru branch ve güncel
tam commit'i seçin; logdaki `Selected source ready` SHA'sını seçiminizle karşılaştırın.
Başka bir eski kaynak için otomatik fallback yoktur. Terminalden `prepare` kullanımı
da `--source-commit <tam-SHA>` veya geçerli `CM_COMMIT` gerektirir. Workflow'u yerel
henüz commit edilmemiş düzeltmelerin ekranını alıyormuş gibi değerlendirmeyin.

1. Bu workflow ve yardımcı dosyalar onayla commit/push edildikten sonra onları içeren
   güncel branch/commit'i seçin. Workflow o checkout'un tam SHA'sını doğrular ve
   yalnızca aynı commit'teki uygulamayı çıkarır; eski sürümü kendiliğinden seçmez.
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
Bu yardımcı beş dosyanın varlığını ve seçilen cihazın **2064 × 2752** veya
**2048 × 2732** boyutlarını doğrular; aynı sette farklı boyutları kabul etmez;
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
- Envanter komutları 30 saniye, simülatör boot beklemesi 180 saniye ve oturum
  sonu shutdown 20 saniye ile sınırlıdır. Büyük `$HOME/.pub-cache` cache kaydı
  kaldırılmıştır; cache hazırlama/kaydetme için ek adım yoktur. Bu tercih sonraki
  pub indirmelerini artırabilir, ama erken seçim hatasında cache paketlenmesini önler.
- İlk kurulumun süresi hesaba/imaja bağlıdır. 15 dakikalık çekim penceresi için
  başlamadan ekran listesini ve VNC Viewer'ı hazırlayın. Gereksiz yere ikinci build
  başlatmayın. Uygulama açılmazsa canlı adımın loguna bakıp oturumu sonlandırın.

## İndirme ve artifacts

Workflow bitince build sayfasının Artifacts bölümünden:

- `01-home.png` … `05-who-am-i.png`
- `ipad_screenshots.zip`
- `session.json`: kaynak SHA, simulator/runtime ve araç sürümleri
- `simulator-inventory.json`: kurulu cihaz tipleri, cihazlar ve runtime listeleri;
  uyumlu model bulunamadığında da log ve JSON olarak elde edilir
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

## İlk hata ve Cleaning up değerlendirmesi

Build `6b115912620e0c1c9d75171c` (commit `4725b4d`) için iletilen hata, tek bir
M4 identifier'ının bire bir aranması sırasında oluşmuştur. Gerçek builder envanteri
o çalışmada loglanmadığından, M4'ün hiç kurulu olmaması ile identifier yazımının
farklı olması henüz ayırt edilemez. Yeni seçim ve envanter kayıtları ikisini de ele alır.

Bu hata kaynak çıkarma, simulator boot, Flutter build ve 15 dakikalık capture
beklemesinden **önce** oluşur; dolayısıyla bildirilen **9 dakika 53 saniye Cleaning up**
süresi bu capture döngüsünden kaynaklanamaz. Codemagic belgesi, build tamamlandıktan
sonra makineye bağlantı için 10 dakika erişim penceresi olduğunu belirtir. Sürenin
buna yakın olması VNC/SSH erişim beklemesini olası kılar; kesin kök neden veya
bu sürenin faturalandırılması tam cleanup logu/hesap görünümü olmadan doğrulanamaz.
Platform temizliği, cache işlemleri veya aktif uzak oturum da ayrıca incelenmelidir.

VNC altyapısı korunmuştur; YAML'ın Codemagic'in kendi uzak erişim bekleme süresini
kaldırdığı iddia edilmez. Başarılı çekimde `finish` kullanın. Erken hata olursa
otomatik yeniden build başlatmayın; önce envanter artifact'ini alın, uzak oturumu
kapatın ve gerekirse devam eden debug erişimini Codemagic UI'dan sonlandırın.
Ham cleanup logu gerekirse Codemagic desteğine yukarıdaki Build ID ile iletilmelidir.

## Resmî kaynaklar

- [Apple screenshot ölçüleri](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications)
- [Codemagic Windows üzerinden VNC erişimi](https://docs.codemagic.io/troubleshooting/accessing-builder-machine-via-ssh/)
- [Codemagic screenshot seçenekleri](https://help.codemagic.io/articles/9521456866-how-can-i-take-app-store-screenshots-without-a-mac-using-codemagic)
- [Codemagic YAML yapılandırması](https://docs.codemagic.io/yaml-basic-configuration/yaml-getting-started/)
