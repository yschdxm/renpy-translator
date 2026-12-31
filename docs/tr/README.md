<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Ren'Py Oyun Çeviri Aracı logosu">

# Ren'Py Oyun Çeviri Aracı

**Görsel romanları Çinceye çevirmek için yapay zekâ destekli, hepsi bir arada çalışma ortamı**
<br>
<sub>Oyunu içe aktarıp arşivleri otomatik açmaktan karakter profilleriyle bağlama uygun, özenli çeviri yapmaya, çevirileri sürümler arasında sorunsuz devralmaya ve derleme hatalarını otomatik onarıp tek tıkla paket çıkarmaya kadar</sub>

<br>

[![En son sürüm](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=En%20son%20s%C3%BCr%C3%BCm)](https://github.com/yschdxm/renpy-translator/releases)
[![Toplam indirme](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Toplam%20indirme)](https://github.com/yschdxm/renpy-translator/releases)
[![Desteklenen platformlar](https://img.shields.io/badge/Desteklenen%20platformlar-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py motoru](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Geli%C5%9Ftirmeyi%20destekleyin-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Çözdüğü sorunlar](#neden-bu-araç) · [Temel özellikler](#temel-özelliklere-genel-bakış) · [Çince yerelleştirme süreci](#beş-adımda-çince-yerelleştirme) · [Hızlı indirme](#hızlı-başlangıç) · [Eksiksiz kullanım kılavuzu](guide.md) · [Geliştirme ve mimari](#geliştirme-ve-teknik-mimari) · [Geliştirmeyi destekleyin](#-geliştirmeyi-destekleyin)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Ren'Py Oyun Çeviri Aracı ana tanıtım animasyonu" width="100%">
</picture>

</div>

**İçe aktarma**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Dışa aktarma**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Deneysel)

Android ZIP dosyasının tamamını çıkarın ve APK’yı README.txt dosyasındaki yönergelere göre yükleyin. İlk açılışta klasörü veya tüm .rtdata dosyalarını birlikte seçin. Kurulum kılavuzu ve uygulamadaki parça seçimi iletileri projenin hedef dilindedir. Sistemin dosya seçicisi cihazın dilini kullanır.

- **Özgün yapıda ZIP**　Başarılı olursa aynı adlı dosyanın üzerine yazılır.
- **Platforma göre paketle**　Paketler her işlem ve platform için ayrı tutulur.

<br>

## Neden bu araç?

Bir Ren'Py görsel romanını geleneksel yöntemle Çinceye çevirirken emeğin çoğu zaman %80'i **arşiv açma hatalarına, okuru hikâyeden koparan makine çevirisine, sürüm güncellemelerinden sonra yeniden çalışmaya ve dışa aktarma sırasında aniden kapanmalara** harcanır. Bu araç çeviri sürecinin her aşamasında karşılaşılan gerçek sorunlar temel alınarak yeniden tasarlandı:

| Geleneksel Ren'Py Çince yerelleştirmesinin kâbusu | Ren'Py Oyun Çeviri Aracı'nın çözümleri |
| :--- | :--- |
| **Arşiv açma ve ortam kurma çilesi**<br>`.rpa` paketleri, kaynak kodu bulunmayan `.rpyc` dosyaları, Ren'Py 7.x / 8.x ile uyuşmayan SDK sürümleri | **Klasör seçerek veya zip dosyasını sürükleyip bırakarak tek tıkla proje oluşturma**: motor sürümünü otomatik algılar, öncelikle eşleşen SDK'yı indirir, arşivleri otomatik açar ve tersine derler. Kurulur kurulmaz kullanıma hazırdır |
| **Hikâyeden koparan tutarsız makine çevirisi**<br>Kişi adları gelişigüzel çevrilir, özel terimlerin karşılıkları birbiriyle çelişir ve tüm karakterler aynı şekilde konuşur | **Bağlama duyarlı, özenli yapay zekâ çevirisi**: tek çağrıda hem kişi adları çevrilir hem karakterlerin kişiliklerine ve konuşma alışkanlıklarına ilişkin profiller oluşturulur. Terim sözlüğü otomatik birikir ve ilgili terimler her gruba doğru biçimde eklenir (daha az Token kullanılır) |
| **Atlanan çeviriler ve dışa aktarımda motorun çökmesi**<br>Kaynak kodda `_()` ile sarmalanmamış düğmeler çevrilmez, kaçış uygulanmamış `%` hata verir ve koda sabitlenmiş İngilizce yazı tipleri karakterleri kutu olarak gösterir | **Gömülü metin taraması ve otomatik derleme onarımıyla paket üretme**: kaynak koddaki gömülü metni yerel olarak tarar, isteğe bağlı yapay zekâ incelemesi yapar, kaçış uygulanmamış `%` karakterlerini otomatik işler ve çeviri yazı tiplerini değiştirir. Dışa aktarırken SDK ile doğrular ve derleme hatalarını otomatik onarmayı dener |
| **Oyun güncellenince bütün çeviri emeği boşa gider**<br>Yapımcı yeni sürümü yayımladığında daha önce çevrilmiş on binlerce cümleyi taşımak ve eşleştirmek güçtür | **«Sürümü güncelle» ile tek tıkla yerinde yükseltme**: mevcut çeviriler kaynak metinle tam eşleşmeye göre devralınır. Biraz değişmiş cümleler yaklaşık eşleşmeyle önceden doldurulur ve gözden geçirme tablosu oluşturulur. Yükseltme başarısız olursa veya iptal edilirse eski sürüme otomatik dönülür |
| **On binlerce cümleyi topluca çevirmek yorucu ve pencere kapanınca işlem kesiliyor**<br>Arayüz kapanınca görev kesilir, gece yarısı yarı fiyatlı API'yi izleyecek kimse yoktur ve işlemleri bir yapay zekâ asistanına bırakmak zordur | **Üç sürekli arayüz, zamanlanmış görevler ve doğrudan MCP bağlantısı**: sistem tepsisi, masaüstü ve WebUI ile bağımsız arka plan çalışması, gece yarısını aşan zamanlanmış toplu çalıştırma ve Claude Code ya da Cursor üzerinden doğrudan kontrol |

---

## Temel özelliklere genel bakış

Yeni proje oluştururken Basitleştirilmiş Çince ve Geleneksel Çince de dahil olmak üzere 41 çeviri hedefinden birini seçebilirsiniz. Her projenin tek ve sabit bir hedefi vardır. Aynı oyunun özgün yedeğinden ayrı ayrı birden çok çeviri oluşturulabilir. Arayüz dili sistem dilini izleyebilir veya elle değiştirilebilir. İstem kuralları arayüz diline ve proje hedefine göre yüklenir. Eski özelleştirilmiş şablonlar ilk kullanımda kontrol edildikten sonra korunabilir.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Beş temel özelliğe genel bakış" width="100%">
  </picture>
</div>

<br>

### Hikâye dallanma şeması ve karakter ilişkileri haritası (deneysel özellikler)

Temel çeviri ve dışa aktarma akışının yanında büyük görsel romanlara yönelik iki yardımcı görselleştirme sunulur:

- **Hikâye dallanma şeması**: oyun betiklerini statik olarak çözümler (menü seçenekleri, atlamalar, çağrılar ve dinamik atlamaların statik olarak çıkarılması) ve yapay zekâ her sahne için özet oluşturur. Sahne kartlarında küçük resim ve çeviri ilerlemesine göre renk kodu bulunur (`yeşil=tamamı` / `sarı=kısmen` / `gri=çevrilmemiş`). Sonlara atlama, aramada eşleşen yolları otomatik genişletme, dosyaya göre filtreleme ve artımlı güncelleme desteklenir.
- **Karakter ilişkileri haritası**: yapay zekâ tüm replikleri okuyarak karakterlerin taraflarını ve ilişki ağını çıkarır. Tarafa göre filtreleme, birlikte görünme bağlantılarını açıp kapatma ve elle ekleme, silme ve düzenleme desteklenir. Yapay zekâ yeniden hesapladığında elle eklenen ilişkiler korunur. Karakter kartlarında karakter çiziminden alınan portre ve ilişki listesi görünür.
- **Motorla görüntüleme (deneysel)**: küçük resimler ve karakter çizimleri varsayılan olarak Pillow ile birleştirilir. Bu seçenek açıldığında oyun kodu çalıştırılır. Yalnızca güvendiğiniz oyunlarda kullanın. Program, sahneleri korumalı bir ortamda yeniden oynatıp görüntülemek için oyunun kendi Ren'Py motorunu kullanır. Gerçek ATL animasyonlarını, layeredimage katmanlı karakter çizimlerini ve CG görsellerini destekler.

> [!WARNING]
> **Deneysel özellikler hakkında**: hikâye şeması, betiklerin statik çözümlenmesi ve yapay zekâ özetlerinden oluşturulur. Karakter ilişkileri haritası ise yapay zekâ tarafından repliklerden çıkarılır. **Sonuçlar tam olarak doğrulanmamıştır, dolayısıyla oyunun gerçek hikâyesiyle veya karakter ilişkileriyle tamamen örtüşmesi garanti edilemez**. Bunlar yalnızca göz atmak ve başvurmak içindir. Temel çeviri ve dışa aktarma akışını etkilemezler.
> «Motorla görüntüleme», deneysel özellikler arasında bile özellikle deneysel bir özelliktir. Başlatma süreci kapsamlı biçimde özelleştirilmiş oyunlarda görüntüleme başarısız veya eksik olabilir. Başarısızlık açıkça hatayla bildirilir ve sessizce geri dönüş yapılmaz. Seçeneği istediğiniz zaman kapatıp Pillow ile birleştirmeye dönebilirsiniz.

<details>
<summary><b>📋 Ayrıntılı özellik listesinin tamamını açın (proje yönetimi, çeviri iyileştirme, yapay zekâ modelleri ve görev tanılama)</b></summary>

<br>

- **Proje yönetimi**
  - Ana sayfadaki proje kitaplığından aynı anda birden fazla proje açabilir ve her biri üzerinde ayrı bir sekmede çalışabilirsiniz.
  - Projeler varsayılan olarak genel modeli kullanır. Projedeki “Çeviri kipi” bölümünde başka bir yapılandırma seçebilirsiniz. Bunu silerseniz yeni istek göndermeden önce başka bir yapılandırma seçin.
  - Proje sekmesini başka bir pencereye taşımak için o pencerenin sekme çubuğuna sürükleyin. İkincil pencere, son sekmesini taşıdığınızda veya kapattığınızda otomatik olarak kapanır. Yeni pencere açmak için sekmeyi dışarı sürükleyebilirsiniz. Yerel taslaklar otomatik kaydedilir. Değişiklikleri projeye uygulamak için Kaydet’i seçin.
  - Bir projeyi güncellemeden, yeniden adlandırmadan veya silmeden önce değişiklikleri kaydedip projenin sekmesini kapatın.
  - Oyun klasöründen veya zip paketinden tek tıkla proje oluşturma, `.rpa` arşivlerini otomatik açma ve `.rpyc` dosyalarını tersine derleme (yalnızca rpyc-only oyunlar için `unrpyc` gerekir)
  - Ren'Py 8.x ve 7.x motorlarını otomatik algılama ve SDK'yı tam eşleştirme (eksikse otomatik indirilir, tam sürüm yoksa aynı ana sürümden bir alternatif kullanılır ve günlüğe yazılır)
  - Oyunun kendi hedef dil çevirisini otomatik algılama ve nasıl işleneceğini soran pencereyle SDK şablonlarıyla birlikte yinelenen içe aktarmayı önleme
  - Projeyi tam paket olarak dışa ve içe aktarma, aynı hedef dildeki projeler arasında kaynak metni eşleştirerek çevirileri yeniden kullanma (çakışmalar tek tek karşılaştırılır)
- **Kişi adlarını çevirme ve karakter analizi**
  - Karakter tanımlarını otomatik çıkarma (`DynamicCharacter` ve oyuncunun değiştirebildiği ad yer tutucuları dahil)
  - Alan boş bırakıldığında kullanılan varsayılan ad algılanırsa yalnızca bu ad çevrilir. Oyuncunun yazdığı adlar korunur.
  - Tek yapay zekâ çağrısında kişi adlarını çevirme ve kişilik, konuşma tarzı ve çeviri önerilerini analiz etme. Çok uzun replikler otomatik bölünür, grup boyutu modelin bağlam penceresine göre dinamik hesaplanır
- **Arayüz dizelerini ve diyalogları özenle çevirme ve düzeltme**
  - Arama, duruma göre filtreleme (tümü, çevrilmemiş, çevrilmiş, başarısız), sayfalama, sıralama ve karaktere göre filtreleme
  - Çok satırlı düzenleyicide iyileştirme, filtre kapsamını önizleme ve toplu değiştirme, birden çok seçimi veya tek satırı bir tıkla temizleyip çevrilmemiş durumuna döndürme
  - Tek öğe, işaretli öğeler, bu sayfa, tüm çevrilmemişler, geçerli filtre veya belirli karakter gibi çeviri kapsamları, başlamadan önce onay ve her an durdurma
  - Üç çeviri modu arasında tek tıkla geçiş (tüm özelliklerle ayrıntılı, terimler, kişi adları ve önerilerle hafif, yalnızca toplu işlem) ve bağlamı ayrıntılı denetleyen 5 seçenek
  - Üslup kılavuzu elle yazılabilir veya yapay zekâ tarafından örnek repliklerden oluşturulabilir. Terim sözlüğünde arayüz üzerinden ekleme, silme, düzenleme, metin kaynağını görüntüleme ve ekleme yöntemine göre filtreleme yapılabilir
  - Gömülü metinleri çıkarırken arayüzde gösterilmek üzere iletilen sabit metinleri izleyebilir ve kaynak koddaki bağlamlarıyla birlikte inceleyebilirsiniz. Onayladığınız metinler çeviri tablosuna eklenir.
- **Oyunu dışa aktarma**
  - Tek tıkla diyalog ve dize çevirilerini doldurma, karakter adları için `translate python` geçersiz kılma bloğunu yazma, çeviri yazı tiplerini (`font_replacement_map` dahil) ve dil seçimi denetimini ekleme
  - Ren'Py `%` biçimlendirme sorunlarını otomatik çözme (kaçış uygulanmamış `%` karakterlerini kaçırma, `strftime` ve `%(name)s` yapılarını koruma)
  - Son paketin oyunun özgün bayt kodunu çalıştırabilmesi için tersine derleme sonucu oluşan `.rpy` dosyalarını otomatik kaldırma (eski projede yedek yoksa bayt kodunu SDK ile yeniden derleme yönergesi açıkça gösterilir)
- **Yapay zekâ modeli yapılandırması**
  - OpenAI uyumlu arayüzler ve Anthropic Messages gibi protokoller (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go ve diğerleri). Birden çok yapılandırma arasında her an geçiş yapılabilir ve değişiklik etkin görevi kesmeden hemen uygulanır. «Bağlantıyı test et» desteklenir
  - Akıl yürütme için üç konumlu anahtar (varsayılanı izle, açık, kapalı), DeepSeek V4, GLM, Doubao ve benzerlerinin aynı yapıdaki thinking parametresiyle uyumlu. Sıcaklık boş bırakılırsa gönderilmez
  - OpenCode Go (`opencode.ai`) tutarlı bir `x-opencode-session` oturum başlığını otomatik ekler
  - Temayı sekme çubuğundan değiştirebilirsiniz. Tercihler bölümünde «Hakkında» ve «Güncellemeleri denetle» seçenekleri bulunur. GitHub Releases üzerinden güncellemeleri elle denetleyebilir veya uygulama başlatıldığında arka planda otomatik olarak denetlenmesini sağlayabilirsiniz.
- **Görev sistemi ve tanılama**
  - Uzun süren arka plan görevlerinin durumu kaydedilir. Gerçek zamanlı SSE günlükleri ve çalışma rozeti gösterilir. Yenileme veya yeniden başlatma sonrasında bağlantı otomatik olarak kurulur ve olaylar yeniden oynatılır.
  - Ana sayfanın kenar çubuğundan Görev merkezini açın. Projede Görev merkezini üst çubuktan açın. Projenin kenar çubuğunda bu seçenek yoktur. Ana sayfaya döndüğünüzde veya bir proje sekmesini kapattığınızda arka plandaki görevler devam eder.
  - İlerleme çubuğunun altındaki günlükte aşamalar, gruplar ve sonuçlar zaman damgalarıyla gösterilir. Uygulama, çalışan bir görevle çakışan yeni görevleri ve normal düzenlemeleri reddeder. Model çeviri yaparken çevirileri elle kaydedebilirsiniz. İlgili çevirileri topluca temizlemek gibi veri kaybına yol açan işlemler bu sırada engellenir. Geçerli görev sona erdiğinde yeniden deneyin.
  - 15 görev türünü zamanlayabilirsiniz. Otomatik gömülü metin taraması yalnızca yerel kuralları kullanır, modeli çağırmaz ve onay gerektirmez. Yalnızca hedef projeye önceden bağlanmış orijinal oyun yedeği doğrulanır.
  - Etkileşimli görevler kullanıcı onayı beklemek üzere askıya alınabilir (mevcut çeviri algılama ve gömülü metin inceleme). Sayfa yenilenince iletişim kutusu yeniden açılır
  - Çeviri mevcut grup tamamlandıktan sonra durdurulabilir veya hemen kesilebilir. Yeniden deneme yalnızca özgün görevin doğrulanabilir kapsamındaki tamamlanmamış öğeleri işler
  - Diyalog veya arayüz metinleri toplu çevrilirken yanıt akışı kesilirse uygulama otomatik olarak yeniden dener. Her istek için toplam en fazla 3 deneme yapılır ve birden fazla ücret alınabilir. İlk yanıtı veya devamını beklerken zaman aşımı olursa görev durur.
  - Kullanım istatistikleri sayfasında modele, Token türüne ve projeye göre eğilimler görülebilir. Zaman dilimine göre ücretlendirme ve geçmiş maliyetleri yeniden hesaplama desteklenir. İstek günlüğünde ayrıntılar incelenebilir. Uygulama günlüğü anahtar sözcük, düzey ve modüle göre filtrelenebilir ve varsayılan olarak 30 gün saklanır
  - **Ana sayfa → Ayarlar → Kullanım istatistikleri → Kotalar ve bütçeler · Yalnızca yerel erişim** Bütçe uyarısı yalnızca bildirim verir. Katı bütçe, bakiye yetersizse, fiyat eksikse veya ücret üst sınırı doğrulanmamışsa istekleri engeller.

</details>

---

## Beş adımda Çince yerelleştirme

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Beş adımlı tam otomatik Çince yerelleştirme iş akışı" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Ayrıntılı arayüz turu, parametre ince ayarları, gömülü metin inceleme süreci ve MCP istemcisi yapılandırması için [**resimli kullanım kılavuzunun tamamına**](guide.md) bakın.

---

## Hızlı başlangıç

### 1. İndirin ve kurun

Sisteminize uygun kurulum paketini veya taşınabilir sürümü indirmek için [**Releases sayfasına**](https://github.com/yschdxm/renpy-translator/releases) gidin:

| Platform | Önerilen biçim | Açıklama |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Kurulum paketi yönetici yetkisi istemez ve tersine derleme ortamını içerir. Taşınabilir sürüm arşivden çıkar çıkmaz kullanılabilir |
| **macOS** | `*.dmg` | Yerel `.app` paketi (mimari yayımlanan pakete bağlıdır) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Hem `x86_64` hem `ARM64` mimarisi sunulur |

### 2. Üç adımda başlayın

Ana sayfada projeleri yönetebilir, modelleri yapılandırabilir, kullanım istatistiklerini ve uygulama günlüğünü inceleyebilirsiniz.

1. **Uygulamayı başlatın**: çalıştıktan sonra sistem tepsisinde kalır. Tepsi simgesine sağ tıklayarak istediğiniz zaman `Arayüzü aç`, `Tarayıcıda aç` veya `Hizmeti durdur` seçeneklerinden birini kullanın. WebUI'nin varsayılan adresi `http://localhost:7861` şeklindedir. **Tercihler → LAN hizmeti** · Varsayılan olarak kapalıdır. Açtıktan sonra HTTPS ile bağlanın.
   Varsayılan olarak yerel hizmet önce 7861, LAN hizmeti ise 7862 numaralı bağlantı noktasını dener. Tercih edilen bağlantı noktası kullanımdaysa veya sistem tarafından ayrılmışsa hizmet otomatik olarak boş bir bağlantı noktası seçer ve hem tercih edilen adresi hem de kullanılan adresi gösterir. Ayarlar değişmez. Hizmet bir sonraki başlatılışında yine önce tercih edilen bağlantı noktasını dener.
   Güncel HTTPS adresini LAN hizmeti ayarlarında bulabilirsiniz. MCP, yerel hizmetin fiilen kullandığı bağlantı noktasını kullanır. Adres değişirse yeni MCP URL’sini ayarlardan tek tıklamayla kopyalayıp harici istemcilerde güncelleyin.
2. **Yapay zekâ modelini yapılandırın**: «Model yapılandırması» bölümünden bir sağlayıcı veya özel OpenAI uyumlu arayüz ekleyin (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go ve diğerleri). Bağlam penceresini ve azami çıktı uzunluğunu kontrol edin, «Bağlantıyı test et» seçeneğine tıklayın, ardından kaydedip etkinleştirin.
3. **Oyunu içe aktarın ve çeviriye başlayın**: «Proje yönetimi» bölümünde oyun klasörünü seçin, bir `.zip` arşivini sürükleyip bırakın veya özgün oyunun yedeğini kullanın ve hedef dili seçin. Proje oluşturulurken gereken Ren'Py SDK sürümü indirilir. «Yol ayarları» bölümünden önceden elle de indirebilirsiniz.

<details>
<summary><b>📁 Veri klasörünü taşıma ve rpyc-only tersine derleme bağımlılıkları</b></summary>

<br>

#### Veri klasörü
- **Taşınabilir sürüm**: özel bir yol belirlenmemişse ve klasör yazılabilirse veriler varsayılan olarak yürütülebilir dosyayla aynı klasörde saklanır. Yükseltmeden önce gerçek yolu kontrol edin, hizmeti kapatın ve tam bir yedeği ayrı yerde saklayın.
- **Kurulu sürüm**: Windows kurulum sihirbazı varsayılan olarak `%LOCALAPPDATA%\renpy-translator` yolunu kullanır. Hem sihirbazdan hem uygulamadaki «Yol ayarları → Veri klasörü» üzerinden değiştirilebilir. Uygulama içinden taşımadan önce yedeği eski ve yeni klasörlerin ve kurulum klasörünün dışında saklayın. Kurulum paketi yeniden çalıştırıldığında mevcut sürümü otomatik algılar ve **aynı yolda yerinde güncelleme** (mevcut veri klasörünü kullanarak) veya temiz kurulum sunar. Kurulum dilini seçebilirsiniz. İlk kurulumda varsayılan dil Windows görüntüleme dilidir, desteklenmiyorsa İngilizce kullanılır. Güncellemelerde son seçiminiz önerilir ve kaldırma işlemi kurulum dilini kullanır. Windows’ta kaldırma işlemi varsayılan olarak verileri korur. Etkileşimli kaldırma sırasında, projeler ve yerel yedekler de dahil olmak üzere gösterilen klasördeki uygulama verilerinin silinmesini onaylayabilirsiniz. Sessiz kaldırma her zaman verileri korur.

#### Tersine derleme bağımlılıkları (yalnızca kaynak kodsuz rpyc-only oyunlar için)
- Windows kurulum paketi ve taşınabilir ZIP, `unrpyc` ve `python-embed` içerir. Bunlar yalnızca karşılık gelen kaynağı bulunmayan `.rpyc` dosyası tespit edildiğinde çağrılır.
- Geliştirme ortamında veya bileşenleri eksik eski bir Windows taşınabilir paketinde [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4) kaynak kodunu indirip arşivden çıkarın ve klasörü `tools/unrpyc/` olarak yeniden adlandırın. Dondurulmuş çalışma ortamı için ayrıca [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) paketini `tools/python-embed/` konumuna çıkarın. Bunlar yapılandırılmamışsa rpyc-only oyun için proje oluşturma aşamasında kurulum yönergeleri açıkça gösterilir.

</details>

---

## Geliştirme ve teknik mimari

Katkıda bulunmadan önce [geliştirmeye giriş kılavuzunu](../../CONTRIBUTING.md) okuyun. Kılavuz yalıtılmış başlatmayı, klasörlerin görevlerini, [ön yüz ve kullanıcı arayüzünü](../../contributing/ui.md), [test matrisini](../../contributing/testing.md) ve [commit ve sürüm yayımlamayı](../../contributing/delivery.md) kapsar.

**Teknoloji yığını**: arka uç `FastAPI + SSE + SQLite (Python 3.12)`, ön yüz `Vue 3 + TypeScript + Naive UI + Pinia`, üç arayüz için `pywebview + pystray` (sistem tepsisi, masaüstü penceresi ve tarayıcıda WebUI).

<details>
<summary><b>🛠️ Kaynak koddan çalıştırma ve test etme</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Çalıştırma modları** (WebUI'nin varsayılan adresi `http://localhost:7861` olup `PORT` ortam değişkeniyle değiştirilebilir. Ön yüzü değiştirdikten sonra `web/` içinde yeniden `npm run build` çalıştırın):

```bash
uv run python run.py              # Tepsi modu (varsayılan, arayüzü otomatik açar ve geliştirme sırasında günlük konsolu içerir)
uv run python run.py --mode gui   # Yalnızca masaüstü penceresi (pencere kapanınca arayüzden çıkılır, hizmet arka planda kalır)
uv run python run.py --mode web   # Yalnızca tarayıcıyı aç
uv run python run.py --mode server # Ön planda hizmet (hata ayıklama için)
uv run python run.py --mode stop  # Arka plan hizmetini durdur
```

**Testleri çalıştırma**:

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Platformlar arası paketleme ve CI üzerinden yayımlama</b></summary>

<br>

PyInstaller çapraz derlemeyi desteklemez. GitHub Actions (`.github/workflows/build.yml`) bir `v*` etiketi gönderildiğinde veya elle tetiklendiğinde platform matrisine göre otomatik derler:

```text
renpy-translator-setup-<ver>-windows.exe          Windows kurulum paketi (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Kurulum gerektirmeyen Windows sürümü
renpy-translator-<ver>-macos.dmg                  macOS (.app paketi, mimari yayımlanan pakete bağlıdır)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Genel Linux, kurulum gerektirmez (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Genel Linux, kurulum gerektirmez (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Taşınabilir Linux (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Taşınabilir Linux (ARM64)
```

> Sürüm numarası otomatik olarak etiketten alınır (örneğin `v0.3.0` gönderilince `0.3.0`). Elle tetiklenen test derlemeleri `dev` yer tutucusunu kullanır.

**Yerel derleme (Windows)**

Temiz bir derleme çalışma alanında `staging/tools/unrpyc` ve `staging/tools/python-embed` dizinlerini hazırlayın. Kullanıcı projeleri, yapılandırma veya günlükler içeren taşınabilir klasörde paketleme yapmayın. Önce kurulum paketini oluşturun, ardından çözümleme bileşenlerini taşınabilir ZIP'e ekleyin. Bağımlılıkların eksiksiz hazırlanması ve platformlar arası adımlar için [derleme iş akışına](../../.github/workflows/build.yml) bakın.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Linux masaüstü penceresi bağımlılıkları**: `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (`.deb` ve `.rpm` bunları otomatik kurulum için bildirir. Masaüstü bağımlılıkları yoksa ön plan hizmetini ve tarayıcıyı kullanabilirsiniz).

</details>

<details>
<summary><b>🏗️ Temel tasarım, proje dizin ağacı ve veritabanı tablo yapısı</b></summary>

<br>

#### Temel tasarım
- **Ön yüz ve arka uç ayrımı** · FastAPI REST + SSE. Her pencere ilerlemeyi ve model çıktısını tek bir SSE bağlantısıyla anlık olarak gösterir. Yeniden bağlanıldığında kayıtlı olaylar alınır ve modele tekrar istek gönderilmez.
- **Tepside sürekli çalışma**: hizmet, masaüstü penceresi ve tarayıcı bağımsız süreçlerdir. Tüm arayüzler kapansa da arka plan görevleri çalışmayı sürdürür.
- **Görev kalıcılığı**: görevler ve olay akışları `data/app.db` dosyasına yazılır. Yenileyip yeniden bağlandıktan sonra olaylar otomatik olarak yeniden oynatılır. Çakışan görevler eşzamanlı çalışmaz. İptal durumları ortak biçime dönüştürülür (`cancelled` yanlışlıkla `failed` olarak işaretlenmez).
- **SQLite yalıtımı**: her projeye ayrı `project.db`. WAL modu ve örnek düzeyinde yeniden girişli kilit, eşzamanlı okuma ve yazmaları sıraya koyar. Çeviriler teker teker veritabanına yazılır.
- **Hata tanılama**: arayüz hatayı bildirir, uygulama günlüğü hassas verilerden arındırılmış bağlamı kaydeder. Gerektiğinde tanılama paketi dışa aktarılabilir.
- **Veri kökünü belirleme**: `rt_home` önceliği sırasıyla `RT_HOME`, platform işaretçisi, programın yanındaki işaretçi ve yazılabilir taşınabilir klasör veya platform veri klasörüdür.

#### Proje yapısı

```text
renpy-translator/
├── run.py                     # Birleşik giriş noktası (tray/gui/web/server/stop)
├── renpy-translator.spec      # PyInstaller paketleme yapılandırması (istek üzerine yükleme listesiyle ilgili açıklamalar dahil)
├── installer/                 # Inno betiği, RPM spec, desktop dosyası ve simge oluşturma
├── .github/workflows/         # Platformlar arası CI derlemesi (duman testlerinde health/deep ile isteğe bağlı yüklenen bağımlılıkların denetimi)
├── tests/                     # pytest testleri (dışa aktarım onarma, grup yeniden denemesi, taşıma ön denetimi)
├── server/                    # FastAPI arka ucu
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Görev geçmişi, ilerleme, onay, iptal ve karşılıklı dışlama
│   ├── mcp_service/           # MCP bağlantı katmanı (Streamable HTTP @ /mcp, seçili veya tüm araçlar)
│   └── api/                   # REST rotaları (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Vue 3, Vite, TS ve Naive UI ön yüzü
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Saf mantık çekirdeği (kullanıcı arayüzünden bağımsız)
│   ├── db/                    # Proje veritabanı (temel tablolar, içerik, karakterler, terimler, gömülü metin, güncellemeler, grafikler ve diğerleri için depolar)
│   ├── database.py            # db paketi cephesi (from db import ProjectDatabase)
│   ├── translator.py          # Yapay zekâ çeviri cephesi (grup, tek öğe, kişi adları ve analiz)
│   ├── llm_client.py          # OpenAI uyumlu istemci (yeniden deneme ve hata sınıflandırma)
│   ├── prompts.py / prompt_data.py   # prompt şablonları ve statik başvuru verileri
│   ├── token_budget.py        # Birleşik token bütçesi hesabı (gruplar, bağlam ve çıktı üst sınırı)
│   ├── translation_service.py # Çeviri orkestrasyonu (gruplara ayırma, bağlam, veritabanına yazma)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Hikâye akışının statik çözümlenmesi (dallar, sahneler, dinamik atlamaları çıkarma, deneysel)
│   ├── scene_builder.py / scene_composer.py   # Hikâye grafiğini oluşturma ve sahne küçük resimlerini Pillow ile birleştirme
│   ├── render_sandbox.py      # Ren'Py motoruyla görüntüleme korumalı ortamı (deneysel özellikler arasında özellikle deneysel)
│   ├── ai_screener.py         # Gömülü metnin yapay zekâ ile incelenmesi
│   ├── source_tree.py         # Kaynak ağacı önbelleği (ön eleme ve ayrıntılı değerlendirmede giriş/çıkışı yeniden kullanma)
│   ├── embedded_strings.py    # Gömülü metin çıkarma ve işaretleme
│   ├── rt_home.py             # Veri kökünü belirleme
│   ├── proc_registry.py       # Alt süreç kayıt defteri (yetim süreçleri önlemek için çıkışta tüm süreç ağaçlarını sonlandırma)
│   ├── services/              # Uygulama hizmet katmanı (proje oluşturma, güncelleme, dışa aktarma, kişi adları, gömülü metin, hikâye grafiği, ilişki grafiği ve ortak game_pipeline orkestrasyonu)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Kullanıcı verileri (depoya gönderilmez)
```

#### Veritabanı tablo yapısı

| Tablo | Açıklama |
| :--- | :--- |
| `project_meta` | Proje üst verileri (anahtar-değer çiftleri) |
| `dialogues` | Diyalog çevirileri (ait oldukları label dahil) |
| `ui_texts` | Arayüz dizesi çevirileri |
| `characters` | Karakter bilgileri (ad, profil ve replik sayısı, birincil anahtar `id`) |
| `glossary` | Terim sözlüğü |
| `embedded_candidates` | Gömülü metin adayları (yapay zekâ kararlarının kalıcı kaydı) |
| `story_nodes` / `story_edges` | Hikâye grafiği sahne düğümleri ve atlama kenarları (deneysel) |
| `story_scenes` / `story_scene_edges` | Sahne kartları, küçük resim adayları ve ait oldukları sahneler (deneysel) |
| `char_relations` / `char_avatars` | Karakter ilişkileri ve karakter çizimlerinden alınan portreler (deneysel) |
| `data/app.db: jobs / job_events / settings` | Görevler, olay akışları ve genel ayarlar |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Zamanlanmış görevler, LLM çağrı izleri ve günlük kullanım |

</details>

---

## Teşekkür, lisans ve uygunluk beyanları

Bu proje **MIT lisansı** ile yayımlanır (bkz. [LICENSE](../../LICENSE)). Aşağıdaki açık kaynaklı projelere özellikle teşekkür ederiz:

- **[Ren'Py](https://github.com/renpy/renpy)** ([resmî site](https://www.renpy.org/)) — araç, çeviri şablonlarını üretmek ve dışa aktarılan oyunları çalıştırmak için bunun SDK'sını kullanır. Büyük ölçüde MIT lisanslıdır ve bazı LGPL bileşenleri içerir. Telif hakkı Tom Rothamel ve katkıda bulunanlara aittir. Araç SDK'yı dağıtmaz ve uygulama içinden resmî siteden indirmeye yönlendirir.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)** — `.rpyc` tersine derleyicisi (MIT lisansı, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Dağıtım paketi tam lisans metni `tools/unrpyc/LICENSE` dosyasını içerir.
- **Python Embeddable Package** (PSF lisansı, `tools/python-embed/LICENSE.txt`) — yalnızca Windows dağıtım paketine eklenir ve dondurulmuş çalışma ortamında tersine derleme alt süreci için kullanılır.

> [!CAUTION]
> **Kullanmadan önce mutlaka onaylayın**:
> 1. Bu araç yalnızca **öğrenme, araştırma ve kişisel kullanım** içindir. Yalnızca yasal haklarına sahip olduğunuz veya özgün yapımcıdan açık izin aldığınız oyunları çevirin. Hak ihlali oluşturan dağıtımda veya ticari amaçlarla kullanmayın.
> 2. Çeviriye veya sürüm yükseltmesine başlamadan önce özgün oyun dosyalarını yedeklemeniz önerilir.
> 3. Aracı kullanmanız, aşağıdaki tam sorumluluk reddini okuyup kabul ettiğiniz ve ilgili hukuki sorumluluğu ve kullanım sorumluluğunu üstlendiğiniz anlamına gelir.

<details>
<summary><b>📜 Tam sorumluluk reddini açın (9 hukuki maddenin tamamı)</b></summary>

<br>

#### 1. Aracın amacı
Bu araç (Ren'Py Oyun Çeviri Aracı) yalnızca **öğrenme, araştırma ve kişisel kullanım** içindir. Kullanıcıların **yasal haklarına sahip oldukları** veya **özgün yapımcıdan açık izin aldıkları** oyunları çevirmelerine yardımcı olmak için tasarlanmıştır.

#### 2. Kullanıcının sorumluluğu
Bu aracı kullananlar:
- **Yerel yasa ve düzenlemelere uymalıdır**: kullanımınızın ülkenizde ve bölgenizde geçerli yasa ve düzenlemelere uygunluğunu sağlayın
- **Fikrî mülkiyete saygı göstermelidir**: yalnızca yasal haklarına sahip olduğunuz veya çeviri izni aldığınız oyunları çevirin
- **Yasal izin almalıdır**: herhangi bir oyunu çevirmeden önce özgün yapımcıdan veya telif hakkı sahibinden açık izin aldığınızdan emin olun
- **Kullanım sorumluluğunu üstlenmelidir**: aracı kullanmanın tüm sonuçlarından kullanıcı tamamen sorumludur

#### 3. Yasal uygunluk
Ülke ve bölgelerin aşağıdaki konulardaki yasal düzenlemelerinin farklı olduğunu unutmayın:
- **Telif hakkı hukuku**: çeviri hakkı telif hakkının bir parçasıdır ve izinsiz çeviri hak ihlali oluşturabilir
- **İçerik düzenlemeleri**: dijital içeriğin yayılmasına ilişkin kurallar ülkeden ülkeye değişir
- **Dijital telif hakkı**: DMCA gibi kanunlar dijital içeriğe özel hükümler içerir
- **İhracat kontrolleri**: bazı içerikler ihracat kontrol düzenlemelerinin sınırlamalarına tabi olabilir

**Kullanıcı kendi bölgesindeki ilgili yasa ve düzenlemeleri bilmek ve bunlara uymakla sorumludur.**

#### 4. Geliştiricinin sorumluluk reddi
Bu aracın geliştiricisi:
- Hiçbir oyun içeriğini **üretmez, saklamaz ve yaymaz**
- **Hiçbir hak ihlalini teşvik etmez veya desteklemez**
- **Kullanıcıların aracı kullanma biçimiyle ilgili hukuki sorumluluk üstlenmez**
- **Aracın kullanımından doğan doğrudan veya dolaylı kayıplardan sorumlu değildir**
- **Aracı istediği zaman değiştirme, güncelleme veya sonlandırma hakkını saklı tutar**

#### 5. Telif hakkı bildirimi
- Ren'Py motorunun telif hakkı [Tom Rothamel](https://www.renpy.org/) sahibine aittir
- Bu araç yalnızca çeviriye yardımcı olur ve hiçbir oyunun telif hakkına sahip değildir
- Çevrilen oyunun telif hakkı özgün yapımcıya aittir
- Kullanıcı özgün yapımcının fikrî mülkiyetine ve emeğine saygı göstermelidir

#### 6. Yasaklanan davranışlar
Aracı aşağıdaki amaçlarla kullanmak kesinlikle yasaktır:
- Telif hakkıyla korunan eserleri izinsiz çevirmek
- İzinsiz çevrilmiş eserleri dağıtmak
- Başkalarının fikrî mülkiyet haklarını ihlal etmek
- Yasa dışı içerik yaymak
- Herhangi bir yasa dışı eylem

#### 7. Sorumluluk reddi hükümleri
**Araç açık veya zımni hiçbir garanti olmaksızın «olduğu gibi» sunulur. Geliştirici hiçbir durumda aşağıdakilerden sorumlu tutulamaz:**
- Doğrudan, dolaylı, arızi, özel, cezai veya sonuç olarak ortaya çıkan herhangi bir zarar
- Yerel yasaların ihlalinden kaynaklanan her türlü sonuç
- Telif hakkı ihlalinden kaynaklanan her türlü talep

#### 8. Kullanım kabul anlamına gelir
Bu aracı kullanarak:
- Bu sorumluluk reddinin tüm hükümlerini okuduğunuzu, anladığınızı ve kabul ettiğinizi
- Bölgenizde bu aracın kullanımına izin verildiğini doğruladığınızı
- Geçerli tüm yasa ve düzenlemelere uymayı taahhüt ettiğinizi beyan edersiniz

#### 9. Uygulanacak hukuk
Bu sorumluluk reddinin yorumlanması ve uygulanması, geliştiricinin bulunduğu bölgenin hukukuna tabidir. Her türlü uyuşmazlık dostane müzakereyle çözülmelidir.

*Son hatırlatma: Oyun geliştiricilerinin emeğine saygı gösterin ve orijinal oyunları destekleyin. Yerel yasa ve düzenlemelere uyun, fikrî mülkiyete saygı gösterin. Bu araç yalnızca öğrenme ve araştırma içindir, ticari amaçlarla kullanmayın.*

</details>

---

## 💝 Geliştirmeyi destekleyin

Bu araç ücretsiz ve açık kaynaklıdır. Üçüncü taraf modellerinin kullanımı ücret doğurabilir. Çince yerelleştirme çalışmalarınızda size çok zaman kazandırdıysa bir **Star** verin veya aşağıdaki yollardan biriyle yazara bir kahve ısmarlayın. Her desteğiniz gelecekteki özellik güncellemelerine ve sorunların çözülmesine katkı sağlar:

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Bir yıldız verin" width="660">
</a>

<sub>🐳 Destek görseli <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a> kaynaklıdır. «Whale Star» tarafından sunulan README destek görseli hizmeti, GitHub yıldızı sayısına göre kademeyi otomatik yükseltir. Siz de kendi deponuza ekleyebilirsiniz</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Afdian'da bana destek olun"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Alipay ödeme alma kodu" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="WeChat Pay ödeme alma kodu" height="320"> |

</div>
