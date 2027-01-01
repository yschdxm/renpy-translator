# Ren'Py Çeviri Aracı · Kullanım kılavuzu

[README](README.md) · [İndir](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

**İçe aktarma**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

ZIP, klasörler, iç içe bir oyun ZIP dosyası veya RPA dosyalarıyla birlikte bir APK içerebilir. Ayrı RPA dosyalarını da ana paketle birlikte seçebilirsiniz. Birden çok oyun veya platform algılanırsa dış ZIP dosyasını açıp tek bir sürüm seçin.

Hedef platform için aynı sürümün özgün paketi (isteğe bağlı) · ZIP / APK / XAPK / APKS

**Dışa aktarma**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Deneysel)

Ren'Py Çeviri Aracı ile oyun klasörünü veya ZIP'ini yerel bir projeye aktarın, çevirileri gözden geçirin ve test edilebilir bir oyun kopyası dışa aktarın.

> Yalnızca güvendiğiniz ve işleme izniniz olan oyunları içe aktarın. Model istekleri kaynak metni, çeviriyi ve bağlamı içerebilir ve ücret doğurabilir. Önce az sayıda metni deneme çevirisiyle çevirin.

**İlk kullanım** Önce “Tercihler” bölümünden yazılım dilini seçin, ardından “Model yapılandırması” sayfasında bağlantıyı sınayın. Sayfa başlığının yanındaki “?” ilgili bölümü açar. Ekran görüntüleri yalnızca işlem konumunu gösterir; düğme metinleri için geçerli arayüz esas alınır.

Model yapılandırması → Yeni proje → Kişi adları ve karakterler → UI dizeleri → Diyalog → Yazı tipi yapılandırması → Oyunu dışa aktar

## 1. Model yapılandırması

Ana sayfa → Ayarlar → Model yapılandırması

![Model yapılandırması](../screenshots/07-settings.png)

Sağlayıcıyı veya özel uyumlu arayüzü seçin, anahtarı ve model kimliğini girin, bağlam penceresini ve en fazla çıktı uzunluğunu denetleyin. Bağlantıyı sınayın, yapılandırmayı kaydedin ve etkinleştirin.

“Model listesini al” düğmesi, geçerli hesapta kullanılabilen modelleri çevrimiçi okuyup açılır kutuya ekler. Bu işlem yalnızca model kataloğunu okur, çevrilecek içeriği göndermez. SiliconFlow ve OpenRouter gibi modeli bol platformlardan çevrimiçi alıp seçebilirsiniz. “Özel OpenAI uyumlu arayüz” seçilince Base URL ve model kimliğini elle girebilirsiniz; böylece özel ağ geçitleriyle uyumluluk korunur.

- **Bağlam penceresi** Model hizmetinin gerçekten sunduğu toplam pencere kapasitesi (1 K = 1,024 Tokens, 1 M = 1,048,576 Tokens); yerel modellerde gerçek yüklenen değeri yazın.
- **En fazla çıktı uzunluğu** Tek istekte izin verilen en fazla çıktı Token sayısı (sağlayıcının kotaya saydığı düşünme tüketimi dahil); üretim üst sınırı ve dinamik parti kısıtı için kullanılır.
- Düşünme içeriği en fazla çıktı uzunluğuna sayılır; tüm çeviri ve inceleme işlevleri bu ayarı kullanır.

Gelişmiş ayarlardan sıcaklığı ve düşünme kipini değiştirebilirsiniz. Açık önbellek varsayılan olarak kapalıdır ve yalnızca bazı hizmet adresi ile model birleşimlerinde kullanılabilir. Önbellek yazma veya saklama ücretli olabilir.

Sağlayıcıyı veya modeli değiştirdikten sonra kapasiteyi ve birim fiyatı yeniden denetleyin. Eski sürüm modellerde bağlam penceresi K biriminden Token'a çevrilir. Eski sürümlerde çıktı üst sınırı belirtilmemişse 1000 kullanılırdı; yükseltmeden sonra bu değer boş bırakılır ve gerçek kapasiteye göre doldurulmalıdır. Yeni yapılandırmada 1000 açıkça yazılabilir.

Etkinleştirilen yapılandırma tüm projeler için geçerlidir. SDK ve veri klasörü için 2. bölüme, MCP bağlantısı için 16. bölüme, kullanım istatistikleri için 19. bölüme bakın.

## 2. Yol yapılandırması

![Yol yapılandırması](../screenshots/11-paths.png)

### Ren'Py SDK

Proje oluşturulurken, güncellenirken ve dışa aktarılırken SDK oyun motoru sürümüyle tam eşleştirilir; eksik tam sürüm otomatik indirilir. Tam sürüm alınamazsa aynı ana sürümün en yenisine dönülür ve görev günlüğünde belirtilir. SDK, veri klasöründeki tools/ altına sabit kurulur.

### Veri klasörü

Burada projeler, yapılandırmalar, günlükler ve dışa aktarılan dosyalar saklanır. Taşımadan önce görevlerin bitmesini bekleyin, tam bir kopya alın ve boş bir klasör seçin. Taşıma sırasında hizmetten çıkmayın. Dış özgün oyun yedeği konumunu değiştirmek eski yedekleri taşımaz.

Yazılımı yükseltmeden önce proje paketini dışa aktarın, arka plan hizmetinden çıkın ve veri klasörünün tamamını kopyalayın. Dış oyun yedeklerini ayrıca saklayın. Geri dönerken eski programla yükseltme öncesi kopyayı açın ve yeni sürümde üretilen çevirileri ayrı tutun.

> Taşımadan önce eski ve yeni klasörlerin dışında tam bir yedek bırakın ve tüm veri için ek alan ayırın. Program önce dosyaları kopyalar ve doğrular, yalnızca geçiş başarılı olduktan sonra tutarlı eski kopyayı temizler. Yazılımı yükseltmek kendiliğinden elle taşıma gerektirmez.

## 3. Proje yönetimi

![Proje yönetimi](../screenshots/01-projects.png)

Projeyi onarmadan veya güncellemeden önce değişiklikleri kaydedin ve tüm pencerelerde projenin sekmelerini kapatın.

Ana sayfada projeleri yönetebilir, modelleri yapılandırabilir, kullanım istatistiklerini ve uygulama günlüğünü inceleyebilirsiniz. Ana sayfadaki proje kitaplığından aynı anda birden fazla proje açabilir ve her biri üzerinde ayrı bir sekmede çalışabilirsiniz.

Etkin sekmeyi ayrı bir pencerede açmak için `Ctrl+Shift+M`, ana pencereye geri taşımak için `Ctrl+Shift+Alt+M` tuşlarına basın. Yeni pencere açılamazsa mevcut sekme açık kalır. Sekmeyi sürüklerken sekme fare işaretçisini izler.

Projeler varsayılan olarak genel modeli kullanır. Projedeki “Çeviri kipi” bölümünde başka bir yapılandırma seçebilirsiniz. Bunu silerseniz yeni istek göndermeden önce başka bir yapılandırma seçin.

Proje sekmesini başka bir pencereye taşımak için o pencerenin sekme çubuğuna sürükleyin. İkincil pencere, son sekmesini taşıdığınızda veya kapattığınızda otomatik olarak kapanır. Yeni pencere açmak için sekmeyi dışarı sürükleyebilirsiniz. Yerel taslaklar otomatik kaydedilir. Değişiklikleri projeye uygulamak için Kaydet’i seçin. Proje kitaplığında Taslak · Dışa aktar’ı seçerek proje silinirken saklananlar dahil yerel taslakları alabilirsiniz. LAN üzerinden erişimde taslaklar yalnızca geçerli tarayıcı oturumunda kalır.

Proje paketi çeviri çalışmasını, özgün oyun yedeği onarımı veya yeni proje kurmayı, dışa aktarılan oyun ise deneme çalıştırmasını saklar. Üçü birbirinin yerine geçmez.

### Yeni proje

![Yeni proje](../screenshots/08-new-project.png)

Yeni proje oluştururken 41 hedeften birini seçin. Varsayılan hedef arayüz dilini izler; tercihlerden de belirleyebilirsiniz. Başka bir dile çevirmek için özgün oyunla ayrı bir proje kurun.

`game/` alt klasörünü içeren özgün oyun kök klasörünü, ZIP'ini veya özgün oyun yedeğini seçin. Mevcut proje paketlerini proje kitaplığından içe aktarabilirsiniz. Oluştururken program gerektiğinde `.rpa` arşivini açar, kaynağı olmayan `.rpyc` dosyaları için unrpyc çağırır, ardından Ren'Py SDK ile çeviri şablonu üretip SQLite'a aktarır. Windows dağıtım paketi derleme geri alma bileşenini birlikte sunar.

Proje arka planda oluşturulurken veya güncellenirken mevcut bir çeviri bulunursa onay penceresi yeniden açılır.

Proje oluşturulurken veya güncellenirken 41 hedef dilin yaygın alternatif adları tanınır. Örneğin `chinese` ve `schinese` Basitleştirilmiş Çince anlamına gelir. “Mevcut çeviriler bulundu” penceresinde tek bir hedef çeviri kesin olarak tanınmışsa **Mevcut çevirileri içe aktar**, **Çeviriyi sil ve yeniden çevir** veya **İptal** seçeneğini kullanabilirsiniz.

Birden fazla çeviri varsa önizlemeyi inceleyin, istediklerinizi işaretleyin ve **Seçili çevirileri içe aktar** seçeneğine tıklayın. Bölgesel dil çeşitleri veya bilinmeyen kodlar için çevirinin geçerli hedef dilde kullanılacağını onaylayın. Net bir eşleşme yoksa **İçe aktarmayı atla** seçeneğini kullanın. Özgün metni içeren yorumlar yoksa oyun şablonlarıyla eşleşen diyalogların çevirileri geri yüklenir.

Silme seçeneği yalnızca klasörün hedef çeviriye ait olduğu kesinse sunulur. Oyun kopyasından yalnızca bu çeviri silinir ve şablonlar yeniden oluşturulur. Orijinal oyun, diğer diller ve projedeki elle yapılmış çeviriler korunur. Otomatik olarak ücretli istek gönderilmez.

Kaynak metin dilini düzeltmek çeviri hedefini değiştirmez. Sürüm güncelleme, onarım ve proje paketi içe aktarma projenin özgün hedefini kullanır. Projeler arası içe aktarma yalnızca hedefi aynı olan projeler için geçerlidir; basitleştirilmiş ve geleneksel Çince birbirine doğrudan aktarılamaz. Eski projede tanınamayan bir çeviri katmanı çıkarsa önce yedek alın, sonra proje dili panelinden mevcut çevirilerin dilini denetleyin. Onaylamak mevcut çevirileri dönüştürmez.

### Oyun yedeği

“Oyun yedeği” işlemden önceki özgün oyun dosyalarını saklar. “Proje paketini dışa aktar” çeviri projesini saklar; özgün oyun yedeği proje paketiyle dışa aktarılmaz.
Proje oluşturma ve güncellemede yedekleme ayrı ayrı açılıp kapatılabilir. Yedek sıkıştırmasız ZIP kullanır, yaklaşık bir oyun boyutundadır; ZIP yükleniyorsa ayrıca geçici açma alanı gerekir.
Varsayılan konum veri klasöründeki `backups/originals` yoludur; dış klasör de kullanabilirsiniz. Konumu değiştirmek mevcut dış yedekleri taşımaz.
Aynı arşivden yalnızca bir kopya saklanır; proje oluşturma veya güncelleme yarıda kaldıysa tamamlanan yedekleri “İlişkilendirilmemiş” bölümünde bulabilirsiniz.

- Eski projede “Projeye yedek ekle”ye tıklayıp projeyi seçin ve aynı sürümdeki özgün oyun klasörünü veya ZIP'ini verin.
- “Projeyi onar” önce ilişkili yedeği seçer, kullanmadan önce SHA-256 doğrular; “Yedekten proje oluştur” da seçilebilir. Yedek doğrulanırken ve açılırken işlenen ve toplam veri miktarı gösterilir.
- Proje silindiğinde özgün oyun yedeği korunur. Varsayılan olarak son iki geçmiş sürüm tutulur, daha eskileri “Temizlenebilir geçmiş” olarak işaretlenir. Temizlemeden önce ilişkili tüm projeleri denetleyin, işaretleyin ve silmeyi onaylayın. Özgün oyun yedeğini silmek çevirileri silmez.
- Yedek doğrulaması başarısız olursa özgün oyunu yeniden sağlayabilirsiniz. Yedek kaynağı sembolik bağlantı veya dizin bağlantısı içeriyorsa dosyaları kendiniz koruyun ve bu yedeklemeyi kapatın.

### Proje yönetimi

Ana sayfaya döndüğünüzde veya bir proje sekmesini kapattığınızda arka plandaki görevler devam eder. Bir projeyi güncellemeden, yeniden adlandırmadan veya silmeden önce değişiklikleri kaydedip projenin sekmesini kapatın.

| Düğme | Açıklama |
|---|---|
| Aç | Projeyi ayrı bir sekmede açar veya zaten açıksa ilgili sekmeye geçer |
| Yeniden adlandır | Proje adını değiştir, hedef dili değiştirme |
| Sürümü güncelle | Oyunun yeni sürümü çıkınca projeyi yerinde yükselt (12. bölüme bakın) |
| Projeyi onar | Yazılım yükseltmesinden sonra özgün oyunla eski projeyi yenile, mevcut çeviri verileri korunur |
| Dışa aktar | Proje paketini dışa aktar (yedekleme ve taşıma için; başka bir makinede “Projeyi içe aktar” ile kullanılır) |
| Sil | Proje verilerini sil (özgün oyunu etkilemez) |

## 4. Kişi adları ve karakterler

![Kişi adları ve karakterler](../screenshots/02-names.png)

Ad çevirisi ve karakter analizi, diyaloglardan ve UI dizelerinden çıkarılan proje terimlerini kullanır. Yalnızca yerleşik UI dizeleri kaynağı atlanır.

Kişi adı ve karakter analizi adım adım tamamlanabilir; hepsini bitirmeden çeviriye başlayabilirsiniz. Tutarsızlığı azaltmak için önce ana karakterlerin çeviri adlarını belirlemeniz önerilir.

- **Karakterleri partiler hâlinde işle** İşlemek istediğiniz karakterleri işaretleyin, üstteki “Seçilenleri çevir (kişi sayısı)” düğmesine tıklayın ve çevir ve analiz et, yalnızca kişi adlarını çevir veya yalnızca analiz et seçeneklerinden birini seçin. Başlık onay kutusu yalnızca bu sayfayı değiştirir; yanındaki açılır menüden “Süzgeç sonuçlarının tümünü seç” seçilebilir. Görüntü adı olmayan karakterler işaretlenemez. Sayfa değişince seçim korunur; arama veya süzgeç değişirse seçim silinir. “Seçimi kaldır”a tıklayarak veya Esc ile tam menüye dönebilirsiniz. Toplu işlemler yalnızca eksikleri tamamlar; girilmiş çeviri adları, özgün ad ayarı ve mevcut portreler korunur.

- **Çeviriyi temizle** Seçili karakterlerin çeviri adlarını, elle girilenler dahil, temizler. Özgün ad anahtarı, analiz ve mevcut diyalog çevirileri değişmez.
- **Analizi temizle** Seçili karakterlerin analiz dosyasını temizler. Çeviri adları ve mevcut diyalog çevirileri değişmez.

Çeviriyi temizlemeden önce aynı adlı grubun tüm üyelerini seçin.

**Olası not**　Değişken açıklamalarını kontrol etmek için kayıtlı adları filtreleyin. İşaretlenen yeni adlar kaydedilmez ve otomatik olarak yeniden çevrilmez.

**Çeviri denetimi**　“Kişi adları ve karakterler”, “UI dizeleri” ve “Diyalog” sayfalarında yalnızca çevrilmiş kayıtlar denetlenir. İncelenmesi gereken kayıt sayısı “Genel bakış” sayfasında gösterilir. Çeviriyi düzeltip kaydedin. Uyarıları ve ipuçlarını yok sayabilirsiniz, hatalar yok sayılamaz. Kaynak veya çeviri değiştiğinde denetim tekrarlanır. Kayıtları seçip “AI yeniden çevirsin” işlemini onaylayın. Yalnızca taslak oluşturulur. Ücret alınabilir. Dışa aktarmadan önce son bir güvenlik denetimi yapılır.

### Özgün adı koru

Girilmiş çeviri adları korunur. İlişkilendirilmiş diyaloglar ve dizeler anahtarla birlikte değişir. Eski projelerde ilişkileri “Kişi adı ilişki incelemesi” bölümünden onaylayabilirsiniz.

Yeni çevrilen diyalog ve arayüz dizeleri, açıkça tanınabilen kişi adlarıyla ilişkilendirilir. Çeviri adı değiştirildiğinde veya anahtar değiştirildiğinde ilişkili metinler de değişir. Bir konumdaki kişi adını elle lakap olarak değiştirirseniz o konum bağımsız yazımı koruyabilir. Dışa aktarılmış oyunda değişikliği görmek için yeniden dışa aktarmanız gerekir.

Çeviri adı özgün adla aynı → Eski sürümde özgün adı korumaya çevir

Süzgeçledikten sonra yalnızca dönüştürülecek karakterleri işaretleyin, korunması gereken elle girilmiş aynı adlı değerleri çıkarın. Onaylandığında bu aynı adlı değerler temizlenir, özgün ad anahtarı açılır ve tüm projedeki mevcut çeviriler ilişkilendirilir.

### Kişi adı ilişki incelemesi

Uygulama varsayılan olarak aynı adı taşıyan karakterleri aramadan önce `you` ve `woman` gibi küçük harflerle yazılmış yaygın sözcükleri eler. Büyük ve küçük harf ayrımı olmayan yazılarda ilgili dilin hitap biçimlerini ve sözcük sınırlarını denetler.

Varsayılan olarak yalnızca çeviride geçen genel bir hitap, satır incelemesi gerektirmez. Uygulama, cümle başındaki zamirleri tanımak için devamındaki metni de inceler. Hitap bir karakterin adıysa özel ad olarak işaretleyin.

Yalnızca çeviride geçen bazı betimlemeler, meslekler ve medya etiketleri karaktere göre gruplanır. Örnekleri inceleyin ve satır satır kontrol için otomatik modu onaylayın. Bekleyen satırları karaktere göre süzebilirsiniz. Ad aynı zamanda sıradan bir sözcükse veya yalnızca tanımlığın büyük küçük harfleri farklıysa tek bir eşleşen çeviri bağlantı önerisi sağlayabilir. Onaylamadan önce kontrol edin. Yalnızca çeviride bulunan bilinen adlar, incelenmek üzere turuncu renkle vurgulanır.

Uygulama olası yeni adları ararken sık kullanılan görev sözcüklerini, tümü büyük harfle yazılmış haykırışları ve genel etiketleri eler. Almancada ve büyük harf ile küçük harf ayrımı olmayan yazı sistemlerinde adları belirlemek için büyük harf kullanımına bakmaz. “Karakterler ve hitaplar” bölümünde kaynak dile göre meslek adlarını diğer hitap biçimlerinden ve genel etiketlerden ayırır. Zamirleri ve grupları belirten ifadeleri meslek adı saymaz.

Genel bakıştan doğrudan karar gerektiren kayıtlara geçebilirsiniz. Birkaç karakter aynı değişkenden ad alıyorsa “Karakterler ve hitaplar” bölümünde gövdede kimin çeviri adının kullanılacağını belirleyebilirsiniz; karakterler yine bağımsız kalır.

1. **Doğrudan ilişkilendirilebilir** bölümünde soldan bir cümle seçin, sağda kaynak metni, geçerli çeviriyi ve ilişki etkisini karşılaştırın. Bir kaydı onaylayınca otomatik olarak sonrakine geçilir.
2. **Karar gerekiyor** bölümünde nedeni ve bağlamı görün. Ad gerçekten bir karakteri gösteriyorsa **Elle ilişkilendir**e tıklayın, karakteri seçin ve cümlede gerçekten geçen adı yazın. Yalnızca aynı parça birden çok kez geçiyorsa kaçıncı yerin seçileceğini belirtmeniz gerekir. Kaydetmek bu cümlenin tüm ilişkilerini değiştirir. Sıradan sözcükler veya birlikte değişmesini istemediğiniz lakaplar için **Bu cümleyi yok say**a tıklayın.
3. **Yok sayılması önerilir** bölümü, AI'nin yüksek güvenle sıradan sözcük, zamir veya eksilti saydığı kayıtları topluca gösterir. İşaretledikten sonra **Seçilenleri yok say**a tıklayabilirsiniz. **Çakışma var** bölümü şüpheli yanlış çevirileri veya geçersiz ilişkileri topluca gösterir; denetledikten sonra karar vermeniz gerekir.
4. **Diğer ipuçları** bilinen hiçbir karakterle eşleşmeyen metinleri içerir. **İşlenmiş** bölümünde ilişkilendirilmiş ve yok sayılmış cümleleri denetleyebilirsiniz; ilişkiyi kaldırıp yok saymak kaydedilen çeviriyi geri yükler.

“İşlenmiş” bölümünde sayfalar arasında işaretleyip “Seçilenleri geri al”a tıklarsanız ilişki kaldırılır ve kaydedilen çeviri geri yüklenir; karakter tablosundaki çeviri adları değişmez.

**İşlenmiş** bölümünde **Yok sayıldı** süzgecini seçip cümleleri işaretledikten sonra **Yok saymayı geri al**a tıklayın. Özgün ilişki hâlâ geçerliyse ve metin değişmediyse özgün ilişki geri yüklenir. Eski sürümde ilişkiler kaydedilmemişse, karakter geçersizse veya metin değişmişse geçerli metin korunur ve yeniden eşleştirilir.

Satır başındaki işaret sayfalar arasında korunur. Başlık onay kutusu yalnızca bu sayfayı değiştirir; yanındaki “Süzgeç sonuçlarının tümünü seç” tüm sayfaları kapsar. AI incelemesini başlatmadan önce gönderilecek sayıyı, mevcut sonuçların işlenme biçimini ve gelişmiş seçeneklerdeki Token bütçesini denetleyin. Kişi adı incelemesi yalnızca öneri üretebilir veya koşulları karşılayan sonuçları otomatik uygulayabilir. Partiyi geri alırken sonraki değişiklikler korunur.

- Yalnızca öneri üret
- Dengeli (önerilen) · Yüksek güvenli sonuçlar otomatik uygulanır; kalanlar öneri olarak kalır veya elle onay bekler.
- Otomatik uygula · Güvenlik sınırları içinde mümkün olduğunca otomatik uygulanır; yine de geri alınabilir partiler korunur.

Başarısızlık veya kesintiden sonra önce görev merkezinde özgün görevi denetleyin. Yeniden denenebiliyorsa yalnızca özgün kapsamdaki tamamlanmamış kayıtlar tamamlanır. Kapsam doğrulanamıyorsa özgün sayfaya dönüp yeniden seçin. Gönderilmiş istekler yine de ücretlendirilebilir.

## 5. UI dizeleri

![UI dizeleri](../screenshots/03-strings.png)

Çeviriyi başlat → Tüm çevrilmemişleri çevir / Geçerli süzgeci çevir / Bu sayfayı çevir

- Tabloda **çeviriye tıklayınca çok satırlı düzenleme penceresi açılır**, kaynak metni de görebilirsiniz; Enter satır sonu, Kaydet'e tıklayınca veya Ctrl/⌘+Enter ile kaydedilir. Kaydetme başarısız olursa taslak korunur; iptal ederseniz bu düzenleme bırakılır.
- **Çoklu seçimde çeviri ve temizleme** Satır başındaki işaret sayfalar arasında korunur. Başlık onay kutusu yalnızca bu sayfayı değiştirir; yanındaki “Süzgeç sonuçlarının tümünü seç” tüm sayfaları kapsar. “Seçilenleri çevir”e tıklayıp onaylayın; yalnızca seçili kayıtlardaki çevrilmemiş öğeler çevrilir, mevcut çeviriler korunur. Yeniden çevirmek için önce seçim aralığını doğrulayın, ardından “Seçili çevirileri temizle” düğmesine basıp onaylayın.
- **Çeviride bul ve değiştir**: geçerli süzgeç kapsamındaki tüm sayfalarda çevirileri birebir ve büyük/küçük harfe duyarlı olarak değiştirir. Önce eşleşen kayıt sayısını, geçiş sayısını ve ilk 30 kaydın öncesi/sonrası karşılaştırmasını önizleyin, sonra uygulamayı onaylayın. Kaynak metin değişmez. Önizlemeden sonra ilgili çeviri değişirse yeniden önizleme istenir; değiştirme çevirideki değişken ve etiketleri de eşleştirir, lütfen önizlemeyi denetleyin.
- Her satırda “AI çevirisi” ile tek kaydı yeniden çevirebilirsiniz; “Bağlam” ile o kaydın kaynak koddaki konumunu görürsünüz

### Gömülü metin incelemesi

Proje oluşturma görevi, gömülü metin taramasının ve ad eşleştirmenin ilerlemesini gösterir. İki adım da model çağrısı olmadan yerel olarak tamamlandığında görev sona erer. Sürüm güncellenince uygulama gömülü metni arka planda yerel kurallarla otomatik tarar, model çağırmaz. İlerlemeyi genel bakıştan izleyin veya dize sayfasından **Gömülü metin incelemesi**ni açın. Eski projelerde ve kaynak kodu elle değiştirilmiş projelerde **Yeniden tara**ya tıklayabilirsiniz.

Eski bir projeyi yeniden taradıktan sonra farklı betikler üzerinden arayüze iletilen SMS içerikleri, yanıt seçenekleri ve liste başlıkları gibi sabit metinleri inceleyebilirsiniz. Çıkarma işlemini uygulamadan önce metnin ekranda gösterildiğini doğrulayın. Bu sabit değerler yalnızca çeviri tablosuna yazılır. Atlama hedeflerini, kaynak adlarını ve oyun mantığında kullanılan değerleri değiştirmeyin. Görsellerdeki metinler taranmaz.

1. Soldan bir metin seçin; sağda karar gerekçesi, kaynak kod bağlamı ve uygulama biçimi otomatik gösterilir. Metne, dosyaya ve türe göre süzgeçleyebilirsiniz.
2. **Çıkarılması önerilir** bölümüne süzgeç sonuçlarına göre sayfalar arasında ekleyebilirsiniz. **Karar gerekiyor** bölümü elle işlemeyi veya gerektiğinde AI ön incelemesi çağırmayı destekler. Yalnızca kaynak veya mantık için kullanılan ve atlandığına karar verilen metinler **Atlanması önerilir** bölümüne alınır. **Risk var** bölümünde hem görüntüleme hem mantık amaçlı kullanımlar bulunabilir, lütfen kaynak kodu doğrulayın. İşaretledikten sonra sayfalar arasında atlayabilir veya uygulanacaklara ekleyebilirsiniz; riskli kayıtları eklerken ayrıca uyarılır.
3. **Uygulanacaklara ekle** ve **Atla** otomatik kaydedilir. **Uygulanacak** bölümünde listeyi denetleyin veya adaylardan çıkarın. **Çıkarmayı uygula**ya tıkladığınızda tüm uygulanacak öğeler işlenir, süzgeçten etkilenmez. Görev başarılı olunca dize sayfasında yeni kayıtlar görünür.
4. **İşlenmiş** bölümünde çıkarılmış ve atlanmışlara göre süzgeçleyebilir, sayfalar arasında işaretleyip **Seçilenleri geri al**a tıklayabilirsiniz; karışık seçim ve sayfalar arası işlem desteklenir. Çıkarmayı geri almak çeviri tablosunu yeniden kurar; mevcut dizeler ve çeviriler korunur. Aynı metin başka konumlarda hâlâ geçerli olabilir.

Çeviri tablosu eşleşmesi betiği olduğu gibi bırakır. Kaynak kod çeviri işaretleri ve dinamik metin şablonları yalnızca dışa aktarılan kopyada yeniden yazılır. AI incelemesi adayları ve ilgili kaynak kodu gönderir; kullanmadan önce kapsamı doğrular.

## 6. Diyalog

![Diyalog](../screenshots/04-dialogue.png)

“Çeviriyi başlat” bölümünde bu sayfayı, süzgeç sonucunu, tüm çevrilmemişleri veya belirli bir karakteri seçin. İşaretledikten sonra “Seçilenleri çevir” ile yalnızca seçili çevrilmemiş öğeler tamamlanır. Çeviriye tıklayıp elle düzenleyebilir, Ctrl/⌘+Enter ile kaydedebilirsiniz.

Kişi adı ve karakter analizi adım adım tamamlanabilir; hepsini bitirmeden çeviriye başlayabilirsiniz. Tutarsızlığı azaltmak için önce ana karakterlerin çeviri adlarını belirlemeniz önerilir.

### Çeviri kipi

- Derin · tam etki: karakter özellikleri + terim çıkarma + stil rehberi + bağlam (kalite öncelikli)
- Hafif · terim tablosu + kişi adı tablosu + yalnızca çeviri önerisi
- Yalnızca toplu · yalnızca geçerli partiyi işler, ek başvuru eklemez.

### Stil rehberi

“Diğer” menüsünden stil rehberini açın, gereksinimleri elle yazın veya AI'nin repliklerden örnekleyip üretmesini sağlayın. Kaydettikten sonra, istekle birlikte gönderilmesi için “İnce ayar” bölümünde stil rehberi anahtarını açın.

### İnce ayar

- **Başvurulan replik sayısı** 0 ile 200 arasında ayarlanabilir. 0 olduğunda başvuru repliği eklenmez. Tek cümle çevirisinde öncesinden ve sonrasından belirtilen sayıda replik alınır; toplu çeviride yalnızca partinin başındaki önceki metin alınır. Alan yetmezse azaltılır.
- **Parti başına replik sayısı** bağlam penceresine, çıktı üst sınırına ve gerçek metin uzunluğuna göre otomatik ayarlanır.

- **Bağlam**: cümlenin ait olduğu betik etiketini ve öncesi/sonrası metni gösterir; üslubu değerlendirmeyi kolaylaştırır

“Bu parti tamamlandıktan sonra durdur” seçildiğinde gönderilmiş isteklerin dönüp kaydedilmesi beklenir; yeni parti ve yeniden deneme başlatılmaz. Hemen durdurma istekleri keser ve sağlayıcı yine de ücret alabilir.

Başarısızlık veya kesintiden sonra önce görev merkezinde özgün görevi denetleyin. Yeniden denenebiliyorsa yalnızca özgün kapsamdaki tamamlanmamış kayıtlar tamamlanır. Kapsam doğrulanamıyorsa özgün sayfaya dönüp yeniden seçin. Gönderilmiş istekler yine de ücretlendirilebilir.

Diyalog veya arayüz metinleri toplu çevrilirken yanıt akışı kesilirse uygulama otomatik olarak yeniden dener. Her istek için toplam en fazla 3 deneme yapılır ve birden fazla ücret alınabilir. İlk yanıtı veya devamını beklerken zaman aşımı olursa görev durur.

## 7. Terim tablosu

![Terim tablosu](../screenshots/05-glossary.png)

Terim tablosu etkinleştirildiğinde ilgili terimler sonraki çevirilerde başvuru olur. Terimi değiştirmek mevcut çevirileri yeniden yazmaz.

- **Ekle**　Kaynak metin (zorunlu) · Çeviri · Metin kaynağı (Diyalog / UI dizeleri / Belirtilmemiş)
- **Ekleme yöntemi**　AI / Elle / İçe aktar / Kişi adı incelemesi
- **Ara**: kaynak metin ve çeviride bulanık arama; “Kaynak metin”, “Çeviri”, “Ekleme yöntemi” ve “Oluşturulma zamanı” sütun başlıklarına tıklayarak sıralanır
- **Çeviriye tıklayıp düzenleyin**: AI'nin yanlış çevirdiği terimleri bulun, tıklayıp doğrudan düzeltin; sonraki çevirilerde hemen geçerli olur
- **Sil**: ikinci onay içerir

Satır başındaki işaret sayfalar arasında korunur. Başlık onay kutusu yalnızca bu sayfayı değiştirir; yanındaki “Süzgeç sonuçlarının tümünü seç” tüm sayfaları kapsar.

- **Seçili çevirileri temizle**　Yalnızca seçili çeviriler temizlenir. Özgün metin, metin kaynağı ve ekleme yöntemi korunur.
- **Seçili kayıtları sil** Seçili kayıtları ve çevirilerini kalıcı olarak siler. Bu işlem geri alınamaz.

## 8. Dışa / içe aktar

Diyalog çevirisi, dize çevirisi, kişi adı çevirisi ve terim tablosu sayfalarının araç çubuğunda **Dışa aktar** ve **İçe aktar** düğmeleri vardır; diyalog, dize ve kişi adı sayfalarında ayrıca **Diğer projelerden içe aktar** bulunur (aşağıya bakın).

**Dışa aktar**: dışa aktarılacak içeriği işaretleyin (dört tür serbestçe birleştirilebilir, geçerli sayfa türü önceden işaretlidir), biçimi ve dışa aktarma sütunlarını seçin; dosyalar `exports/<proje adı>/` altına kaydedilir, iletişim kutusundan doğrudan indirebilir veya bulunduğu klasörü açabilirsiniz:

- **Excel (.xlsx)**: her tür için bir çalışma sayfası; başlık kalın, ilk satır dondurulmuş
- **Word (.docx)**: her tür için bir bölüm ve bir tablo
- **Çeviri Word (.docx)**: yalnızca kaynak metni içerir, her kayıt bir satırdır, başka hiçbir şey yoktur; çevirmene gönderip çevirdikten sonra geri aktarın (aşağıdaki içe aktarma bölümüne bakın)
- **Metin (.txt)**: bölümlere ayrılmış düz metin; Windows Not Defteri ile doğrudan açılabilir
- **JSON (.json)**: yapılandırılmış veri; program işleyebilir veya geri aktarabilir

Diyalog ve dize sayfalarında ayrıca “Yalnızca geçerli süzgeç sonucu” seçilebilir; dışa aktarım geçerli süzgeç, karakter ve arama koşullarına göre yapılır.

**İçe aktar**: dosyayı seçince doğrudan geri yazar ve her türden geri yazılan kayıt sayısını bildirir (eşleşmeyen sayısı da bildirilir):

- **JSON** (bu aracın dışa aktardığı biçim): kaynak metne göre eşleştirir, sıra önemli değildir; aynı kaynak metne sahip tüm kayıtlar geri yazılır, tabloda olmayan terimler otomatik eklenir
- **Çeviri Word**: çevirmen her satırdaki kaynak metni çeviriyle değiştirip geri aktarır; satır sırası veritabanındaki kayıtlara birebir karşılık gelir. **İçe aktarırken seçilen içerik türü ve kapsam, dışa aktarımdakiyle birebir aynı olmalıdır**; satır sayısı uyuşmazsa hata verir; kaynak metinle aynı olan satırlar çevrilmemiş sayılır ve atlanır. ⚠️ Yanlış tür veya kapsam seçmek çevirilerin eşleşmemesine yol açar; içe aktarmadan önce onaylayın.

**Diğer projelerden içe aktar** (diyalog / dize / kişi adı sayfaları): aynı seriden veya yeniden yapılmış oyunlarda sık sık büyük metin tekrarları bulunur; diğer projelerde çevrilmiş metinleri doğrudan yeniden kullanın. Akış üç adımdır: kaynak projeyi ve içerik türünü seçin → gruplamayı önizleyin → içe aktarmayı onaylayın:

- **Doğrudan içe aktarılabilir**: geçerli projede henüz çevrilmemiş kayıtlar, varsayılan olarak işaretlidir
- **Çakışma**: iki tarafın çevirisi farklı — tek tek karşılaştırın (kaynak metin / geçerli çeviri / kaynak proje çevirisi) ve “Kaynağı kullan” ya da “Geçerli olanı koru” seçin; toplu düğmeler vardır
- **Şüpheli eşleşme**: kaynak metni benzer ama farkı büyük olanlar (değişken adı ve işaret farkları dışında değişiklik), benzerlik gösterilir, **her zaman elle onaylanır**, varsayılan olarak içe aktarılmaz
- Çevirisi aynı olan kayıtlar otomatik atlanır. İçe aktarma iki adımda yapılır: önizleme tamamlandıktan sonra proje verisi değiştiyse yeniden önizleyip onaylamanız gerekir

## 9. Öykü dal grafiği

![Öykü dal grafiği](../screenshots/09-story-graph.png)

> ⚠️ **Deneysel özellikler tam doğrulanmadı, doğruluk garanti edilemez**: öykü grafiği betiğin statik çözümlemesi ve AI özetiyle üretilir; karmaşık oyunlardaki dinamik geçişler (olay çantası, programatik gezinme vb.) yalnızca statik yöntemlerle geri kazanılabilir ve **sonuçlar oyundaki gerçek olay örgüsüyle uyuşmayabilir** (dal kaçırma, sahne eşleşmemesi, son yanlış kararı vb.). Bu sayfa yalnızca çeviri sırasında başvuru içindir; olay örgüsü için gerçeklik kaynağı saymayın.

Oyun betiğini statik olarak çözümler ve olay örgüsünü sahnelere göre grafiğe dizer: her sahne bir karttır (AI özet başlığı, sahne küçük resmi, sahnedeki karakterler, çeviri ilerlemesine göre renklendirme — yeşil = tam çeviri / sarı = kısmi / gri = çevrilmemiş); kartlar arası bağlantılar olay örgüsü atlamalarıdır.

- **Öykü grafiğini kur**: statik çözümleme + AI ile sahne sahne özet + küçük resim birleştirme; ilk kurulum uzun sürer. **Yeniden kur** tam yeniden kurulumdur (AI yeniden analiz eder), **Artımlı güncelleme** yalnızca yeni içeriği ekler ve AI'yi yeniden çalıştırmaz
- **Kademeli aç**: kartın sağındaki `+` ile sonraki dalları açın; **Arama** başlık, özet veya etiket içinde arar ve eşleşince en kısa yolu otomatik açar; **Sona atla** açılır kutusundan seçince grafik otomatik konumlanır ve yolu açar
- **Dosyaya göre süzgeçle** (yalnızca süzgeç); **Karar bekleyen atlama** anahtarı, statik çözümlemenin belirleyemediği dinamik atlama bağlantılarının gösterilip gösterilmeyeceğini denetler
- **Küçük resmi değiştir**: her sahnede birden çok aday kare vardır; karttan elle seçebilirsiniz

**Motor işleme (deneysel)**: sayfanın tepesindeki anahtar (karakter ilişki grafiği sayfasıyla ortaktır; bir yerde açınca iki yerde de geçerli olur).

> ⚠️ **Motor işleme oyun kodunu çalıştırır**; yalnızca güvendiğiniz oyunlarda etkinleştirin. Başlatmayı derinden özelleştirmiş oyunlarda işleme başarısız olabilir veya görüntü eksik olabilir. Başarısızlık **açıkça bildirilir** (sessizce geri dönülmez); anahtar kapatılınca Pillow birleştirmesine dönülür, diğer işlevler etkilenmez.

## 10. Karakter ilişki grafiği

![Karakter ilişki grafiği](../screenshots/10-relations.png)

> ⚠️ **Deneysel özellikler tam doğrulanmadı, doğruluk garanti edilemez**: ilişkileri AI repliklerden çıkarır ve **oyundaki gerçek karakter ilişkileriyle uyuşmayabilir** (kaçırma, yanlış karar, duruş sapması vb.); yalnızca başvuru içindir.

- **AI ilişki grafiği üretsin**: AI replikleri okuyup karakterler arasındaki ilişkileri çıkarır ve kategori göstergesine göre renklendirir; **Taraf** etiketine göre süzgeçlemeyi ve **Birlikte görünme** bağlantı anahtarını destekler
- **AI yeniden üretsin** son otomatik sonucu değiştirir; **elle eklenen ilişkiler korunur**
- **İlişki ekle** ile elle tamamlayın; karakter portresine tıklayınca karakter kartı açılır (portre, replik sayısı, ilişki listesi), portre görseli adaylar arasından elle değiştirilebilir
- **Motor işleme (deneysel)** anahtarı öykü grafiği sayfasıyla ortaktır: açılınca portreler motor sandbox'ında işlenir. Yalnızca güvendiğiniz oyunlarda etkinleştirin; başarısız olursa anahtarı kapatabilirsiniz.

## 11. Oyunu dışa aktar

Alan boş bırakıldığında kullanılan varsayılan ad algılanırsa yalnızca bu ad çevrilir. Oyuncunun yazdığı adlar korunur. Varsayılan adı çevirip tekrar dışa aktarın. Seçimin kaydedilmediği eski kayıtlarda, varsayılan adla birebir aynı olan elle girilmiş bir ad da çevrilmiş görünebilir.

- **Özgün yapıda ZIP**　Başarılı olursa aynı adlı dosyanın üzerine yazılır.
- **Platforma göre paketle**　En az bir platform seçin (PC / macOS / Android). Paketler her işlem ve platform için ayrı tutulur.
- **Dışa aktarma kontrolleri → Dışa aktarma önizlemesi**　Otomatik onarım çevirileri değiştirebilir ve model ücreti doğurabilir.

Android için dışa aktarımda indirmeler genel ilerlemeye dahildir. Aktarılan veri miktarı çubuğun üzerinde gösterilir. Toplam boyut bilinmiyorsa yüzde verilmez, yalnızca ölçülen indirme miktarı gösterilir. Kopyalama, paketleme ve APK kaynaklarını doğrulama sırasında aynı çubuğun üzerinde işlenen veri miktarı gösterilir. İmzalama ve imza doğrulama sırasında geçen süre saniye cinsinden gösterilir.

Android ZIP dosyasının tamamını çıkarın ve APK’yı README.txt dosyasındaki yönergelere göre yükleyin. İlk açılışta klasörü veya tüm .rtdata dosyalarını birlikte seçin. Kurulum kılavuzu ve uygulamadaki parça seçimi iletileri projenin hedef dilindedir. Sistemin dosya seçicisi cihazın dilini kullanır.

![Oyunu dışa aktar](../screenshots/06-export.png)

**Aynı ad çakışmalarını düzelt** · İşaretlendi → AI yeniden çevirsin → Onayla → Kaydet

Yalnızca taslak oluşturulur. Ücret alınabilir.

Bozuk değişken veya etiketleri tek tek düzeltin; aksi hâlde bu kayıtlar dışa aktarılırken kaynak metin olarak kalır. Çeviri, aynı adlı terim veya kişi adıyla çakışıyorsa kaydın çevirisi esas alınır.

Çeviri denetimi → Kişi adı / Dize / Diyalog → Çeviriyi düzelt → Kaydet

Kaynak metin: `%dHP` · Hata `HP` · Çeviriyi düzelt `%d HP`

### Dil değiştirme yöntemi

- **Varsayılan hedef dil** oyunun ilk kez seçilen dilde başlamasını sağlar, düğme eklenmez.
- **Balon**: ana menüde ve ayarlar arayüzünde sol üstte sürüklenebilir özgün ve hedef dil düğmeleri gösterilir; oyunun kendi arayüzü değiştirilmez ve sürüklenen konum hatırlanır
- **Gömülü düğme**: düğmeyi oyunun kendi ayarlar arayüzüne ekler; oyunda eklenebilecek bir yer bulunamazsa bu seçenek seçilemez
- Oyunda kendi dil değiştirme düğmesi varsa varsayılan hedef dil ve balon seçilemez; lütfen özgün menünün yeni çeviriye geçip geçemediğini denetleyin

macOS kaynaklı projelerde **macOS uygulama kabuğuyla** (varsayılan olarak işaretli) seçilebilir: dışa aktarılan paket açılınca çift tıklamayla çalışan bir `.app` olur; işaretlenmezse PC sürümüyle aynı olur ve yalnızca oyun projesini içerir.

### Dışa aktarmayı başlat

1. Diyalog ve dize çevirilerini doldurun
2. Karakter adlarını `translate python` geçersiz kılma bloğu olarak yazın
3. “Yazı tipi yapılandırması”na göre çeviriye yazı tipi eşlemesi ekleyin
4. Seçilen dil geçiş yöntemine göre geçiş girişi ekleyin

Dışa aktarırken derleme hataları denetlenir. Otomatik onarım modeli çağırabilir, çeviriyi yeniden yazabilir veya sorunlu gömülü metni atlayabilir. Yine başarısız olursa görev günlüğüne göre ilgili betiği denetleyin.

Derleme geri alma sonucu oluşan `.rpy` dosyaları otomatik kaldırılır; dışa aktarılan paket oyunun kendi betik bayt kodunu çalıştırır ve çeviri dosyalarını oyun motoru ilk açılışta kendisi derler. Eski sürüm uygulamaların oluşturduğu projelerde bu yedek yoktur; dışa aktarılan paket SDK'nın yeniden derlediği bayt kodunu taşır ve dışa aktarma sayfası ile görev günlüğü bunu bildirir

**Özgün yapıda ZIP**　Ürün zip dosyası `exports/<proje adı>/<proje adı>-translated.zip` yolundadır; arşivden çıkarınca çalışır. Sayfadaki “Dışa aktarma klasörünü aç” ile doğrudan gidebilirsiniz.

Önce hedef dil örneklerine ve eksik harf uyarılarına bakın. Önizleme karakterlerin yalnızca bir kısmını yoklar; dışa aktardıktan sonra oyun içinde satır kaydırmayı, sağdan sola dizgiyi, bağlantılı yazımı, menü kesilmesini ve özgün sürüme dönüşü de denetleyin.
## 12. Sürümü güncelle / Projeyi onar

### Sürümü güncelle

Değişiklikleri kaydedin, proje sekmesini kapatın ve ana sayfadaki proje kitaplığında projeyi bulun.

Yeni sürüm oyunu seçin (klasör veya zip). Mevcut çeviriler, kişi adları, terimler ve stil rehberi korunur. Çevrilmiş metinler kaynak metne göre otomatik devralınır; yalnızca yeni veya değişen metinlerin çevrilmesi gerekir. Güncellemeden önce otomatik yedek alınır ve geri alınabilir.

Aynı oyunun başka bir platforma ait sürümüyle güncelleme yapabilirsiniz. Kaldırılan metinler ve çevirileri proje paketinde saklandığı için paylaşmadan önce paketi kontrol edin. Çeviri yalnızca özgün metin aynı dil katmanındaki aynı betik birimine döner ve tek bir eşleşme bulunursa otomatik olarak geri yüklenir.

Proje yönetimi → Güncelleme raporu

### Yükseltme ve geri alma

Yazılımı yükseltmeden önce proje paketini dışa aktarın, arka plan hizmetinden çıkın ve veri klasörünün tamamını kopyalayın. Dış oyun yedeklerini ayrıca saklayın. Geri dönerken eski programla yükseltme öncesi kopyayı açın ve yeni sürümde üretilen çevirileri ayrı tutun.

Kurulumda dili elle seçebilirsiniz; ilk kurulumda varsayılan olarak Windows görüntüleme dili izlenir, eşleşme yoksa İngilizce kullanılır. Yükseltme varsayılan olarak önceki seçimi korur, kaldırma ise kurulumdaki dili kullanır. Windows kaldırması varsayılan olarak verileri korur. Etkileşimli kaldırmada gösterilen klasördeki uygulama verilerini (projeler ve yerel yedekler dahil) silmeyi onaylayabilirsiniz. Sessiz kaldırma her zaman verileri korur.

**Windows · v0.1.0–v0.5.16** Windows kaldırma programı kurulum klasörünün tamamını siler. Verileri ve yedekleri bu klasörün dışında saklayın.

Yükseltmeden sonra önce “Yol yapılandırması”ndaki gerçek veri klasörünü denetleyin, ardından çevirileri, karakter sayısını ve model kapasitesini kontrol edin. Karakterler kaybolduysa veya çeviri katmanı tanımlayıcıları yalnızca büyük/küçük harf farkıyla ayrılıyorsa önce özgün veritabanını ve yükseltme sonrası kopyayı koruyun, toplu yazmayı duraklatın.

Eski projeyi ilk kez açarken önce hedef dili ve yazma katmanını denetleyin. Dili onaylamak çevirileri dönüştürmez. Önce etkilenen kayıtları önizleyin, sonra taşıma, arşivleme veya geri yükleme kararı verin.

### Projeyi onar

Veritabanı yapısı proje açılırken otomatik taşınır, özgün oyun gerekmez. Sıradan yazılım yükseltmesi onarım gerektirmez. v0.5.12'den önce üretilen veya sürümü kaydedilmemiş projeler eski kaynak düzenini kullanabilir; genel bakış deneme çalıştırması önerir. Özgün oyun bulunamazsa çevirmeye devam edebilirsiniz; önce proje paketini dışa aktarıp yedekleyin, sonra oyunu dışa aktarıp deneyin. Eski projelerde kaydedilmemiş özgün bayt kodu ve kaynak paketi düzeni çeviriden geri elde edilemez. Dışa aktarılan oyun düzgün çalışmazsa önce ilişkili yedeği kullanın veya aynı sürümdeki özgün oyunu bulup onarın.

Ayrıca proje yönetimi sayfasında ilgili projenin “Projeyi onar” düğmesine tıklayarak elle çalıştırabilir veya genel bakıştaki “Proje işlemleri” bölümünden doğrudan “Projeyi onar”a tıklayabilirsiniz. **Özgün oyun klasörünü veya zip'ini** seçin; oyun sürümü değişmeyebilir. Bu araçtan dışa aktarılan oyunu kullanmayın. Mevcut çeviriler, kişi adları, terimler ve stil rehberi korunur; yeni proje kurmaya veya her şeyi yeniden çevirmeye gerek yoktur. Onarım ve sürüm güncelleme aynı yedekleme, devralma ve başarısızlıkta geri alma düzeneğini kullanır.

## 13. İstem ayarları

Arayüz dili hangi istem setinin kullanılacağını belirler. Çalışma masası diğer dillerin şablonlarını önizlemeye, taslağa kopyalamaya, tek şablonu içe ve dışa aktarmaya ve dile göre geçmişi görmeye izin verir. Kaydetmeden önce düzenleme dilini ve proje kapsamını denetleyin. Hedef dil kuralları tüm arayüz dillerinde ortaktır. Dil değiştirmek mevcut özel şablonları otomatik çevirmez veya silmez.

`[[target_language]]` projenin hedef dilini, `[[target_language_rules]]` o dilin kendi kurallarını doldurur. “Dil kuralları” kategorisine girerek bir dilin kurallarını arayabilir, düzenleyebilir, karşılaştırabilir veya geri yükleyebilirsiniz. Çevrimdışı önizleme dilini değiştirmek yalnızca örneği etkiler, projeyi değiştirmez.

Hedef değişkeni eksik eski bir özel şablon ilk kez kullanıldığında program önce duraklar ve eksikleri listeler. Düzenleyebilir, yalnızca bu proje için yerleşik şablon kopyasına geçebilir, kullanmaya devam etmeyi onaylayabilir veya iptal edebilirsiniz. Kullanmaya devam ederseniz eski metin aynı kalır ve eksik değişkenler otomatik eklenmez. Seçimi kaydettikten sonra işlemi yeniden başlatın. Şablon içeriği veya kaynağı değişince yeniden onay gerekebilir.

Zamanlanmış görev, görevin ait olduğu projeden kuralları okur. Onaylanmamış şablonla karşılaşırsa bu kez model isteği göndermez. Lütfen görev merkezindeki son duruma bakın, ilgili projeyi açıp aynı işlemi elle başlatın ve şablonu denetleyin.

- **İş şablonları** doğrudan düzenlenebilir. Önce sabit yönergeleri ve çıktı biçimini yazmanız, başvuru metinlerini ve kaynak metni en sona bırakmanız önerilir.
- **Protokol şablonları** için önce “Gelişmiş düzenlemeyi aç”a tıklamanız gerekir. Zorunlu değişken veya sabit işaret eksikse ipucuna göre düzeltip kaydedin.
- **Salt okunur kurallar** parti çevirisi gönderme aracını, hassas inceleme aracını, kişi adı işaretleme korumasını ve bağlantı testini içerir. Bunlar içe aktarılarak üzerine yazılamaz ve varsayılana döndürmekten etkilenmez.

“İsteği önizle”ye tıklayarak birleştirilmiş örneğin iletilerini ve araçlarını görün. Önizleme bu makinede yapılır; oyun metni kullanılmaz ve modele istek gönderilmez. Giriş boyutu ve ardışık ortak önek iki örneğe göre tahmin edilir; gerçek önbellek isabeti ve ücretler için kullanım istatistikleri ile sağlayıcı faturasını esas alın. Takip sorularında ara model yanıtları atlanır.

Kaydetmeden önce yerleşik, genel veya proje metniyle karşılaştırıp farkları görebilirsiniz. JSON dışa aktarımı geçerli taslağı içerir, özel içeriğe dikkat edin. İçe aktarma şablon kimliğini ve sürümünü doğrular. İçe aktarma ve geçmişten geri yükleme yalnızca düzenleme kutusunu değiştirir; “Kaydet”e tıklayınca geçerli olur. Her şablon için genel ve geçerli projede değiştirilen veya silinen en son 10 özel sürüm saklanır; geçmiş bu makinede tutulur. Başka bir pencere değişiklik yaptıysa veya proje değiştiyse önce taslağı dışa aktarıp sonra yenileyin.

- **Genel (tüm projeler)**: tüm projeler için geçerlidir
- **Bu proje**: yalnızca geçerli projede geçerlidir ve genel ayara göre önceliklidir (geçersiz kılınmayan kayıtlar yine genel ayarı kullanır)

### Sabit işaretler

Protokolü değiştirmek çözümlemeyi ve önbelleği etkileyebilir. Kaydetmeden önce zorunlu değişkenleri ve sabit işaretleri koruyun.

- `[[x]]` **Yalnızca ekleme**: x değerini aynen yerleştirir. Değer boşsa boş bırakılır, çevredeki metin her zamanki gibi gönderilir.
- `[[?x]]` isteğe bağlı bölümü gösterir. Değer boşsa tüm paragraf bir boş satırla birlikte kaybolur.
- `#` yorum satırı: AI'ye gönderilmeden önce otomatik ayıklanır

Satır sonu için şablondaki sıradan satır sonu kullanılır; etiketler dizgiye katılmaz. Aşağıdaki yer tutucu düğmesine tıklayarak etiketi imleç konumuna ekleyebilirsiniz. Yer tutucuyu silmek ilgili içeriğin artık eklenmemesine yol açar; taslak doğrulama uyarılarına dikkat edin.

## 14. Uygulama günlüğü

Ana sayfa → Ayarlar → Uygulama günlüğü

“Uygulama günlüğü” bölümünde saklama süresi içindeki günlükleri arayın, düzeye ve modüle göre süzgeçleyin. Ayrıntıları görmek için zaman çizelgesindeki veya listedeki bir olaya tıklayın. “En son günlükleri takip et” açıkken otomatik yenilenir.

Uygulama günlükleri bu makinede günlük olarak saklanır. Varsayılan saklama süresi 30 gündür, günlük ayarlarından değiştirilebilir.

Saklama süresini kısaltmak süresi dolmuş uygulama günlüklerini siler ve bu geri alınamaz.

“Günlük ayarları”nda günlük klasörünü görüntüleyin, maskelenmiş tanılama paketini dışa aktarın veya ayrıntılı günlüğü geçici olarak açın. Hizmet yeniden başlatılınca ayrıntılı günlük otomatik kapanır. Bu anahtar model çağrı kayıtlarını etkilemez.

Uygulama günlüğü ve istek günlüğü zaman çizelgeleri fare tekerleğiyle yakınlaştırmayı, sürükleyerek kaydırmayı ve Shift basılıyken kaydırmayı destekler. Olayları ok tuşlarıyla seçin, seçili öğeye dönmek için “Konumla”ya tıklayın.

## 15. Zamanlanmış görevler

Görevlerin belirtilen zamanda otomatik çalışmasını sağlar. Tipik kullanım, model hizmetinin ucuz saatlerinde toplu çeviri yapmaktır: gece yatmadan önce ayarlayın, ertesi gün sonucu görün. Kenar çubuğundaki “Ana sayfa → Akış → Zamanlanmış görevler” bölümünden yeni görev oluşturabilir, parametreleri doğrudan çalıştırmayla aynı ayarlayabilirsiniz (çeviri kapsamı, kişi adı kipi, dışa aktarma seçenekleri vb.) ve **hedef projeyi** belirleyebilirsiniz: saati gelince kaynaklar o proje için bağımsız derlenir ve arayüzde hangi projenin açık olduğuna bağlı kalmaz.

Projenin adını değiştirdiğinizde zamanlamalar yeni proje adını kullanır ve duraklatılır. Kontrol ettikten sonra bunları yeniden etkinleştirebilirsiniz. Projeyi sildiğinizde zamanlamaları geçersiz olur. Aynı adla yeni bir proje oluştursanız bile eski zamanlamalar aktarılmaz.

- **Geri sayım**: dakika, saat veya gün olarak gecikme ayarlayın; bir kez çalıştıktan sonra otomatik devre dışı kalır.
- **Zaman noktası**: belirtilen anda bir kez tetiklenir veya **her gün yinele** olarak ayarlanır;
- **Zaman aralığı**: her gün HH:MM–HH:MM penceresinde otomatik başlar (23:00–05:00 gibi gece yarısını aşabilir), **pencere bitince süren görevler otomatik iptal edilir** (geçerli parti tamamlanır); yalnızca bir kez veya her gün yinelenecek şekilde seçilebilir.

- Kaçırılan zaman noktası veya pencere için **tamamlama çalıştırılmaz** (bilgisayar kapalıysa veya hizmet çalışmıyorsa atlanır);
- Tetiklenen görevler görev merkezine girer. İlerleme, başarısızlık ve onay orada işlenir. Gömülü metin çıkarma gibi elle onay gerektiren görevler görev merkezinde “Onay bekliyor” durumunda durur.
- 15 görev türünü zamanlayabilirsiniz. Otomatik gömülü metin taraması yalnızca yerel kuralları kullanır, modeli çağırmaz ve onay gerektirmez. Yalnızca hedef projeye önceden bağlanmış orijinal oyun yedeği doğrulanır.
- Desteklenen görev türleri: diyalog ve arayüz toplu çevirisi, ad çevirisi ve karakter analizi (ayrı ayrı veya birlikte), oyunu dışa aktarma, gömülü metin çıkarma, arayüz metni kaynağını yeniden kurma, öykü ve ilişki grafiği oluşturma, proje paketini dışa aktarma, başarısız kayıtları yeniden deneme.

Zamanlanmış görev, görevin ait olduğu projeden kuralları okur. Onaylanmamış şablonla karşılaşırsa bu kez model isteği göndermez. Lütfen görev merkezindeki son duruma bakın, ilgili projeyi açıp aynı işlemi elle başlatın ve şablonu denetleyin.

## 16. MCP bağlantısı

![MCP bağlantısı](../screenshots/12-mcp.png)

Soldaki “Ayarlar → MCP bağlantısı” sayfasından açın. Uç nokta şu biçimdedir:

```
http://127.0.0.1:7861/mcp/
```

`PORT` ortam değişkeni, yerel hizmetin tercih ettiği bağlantı noktasını belirler (varsayılan 7861). MCP, yerel hizmetin fiilen kullandığı bağlantı noktasını kullanır. Adres değişirse yeni MCP URL’sini ayarlardan tek tıklamayla kopyalayıp harici istemcilerde güncelleyin.

Genel MCP istemcisi: transport olarak Streamable HTTP seçin, URL alanına ayarlarda gösterilen güncel adresi yazın; token ayarlıysa `Authorization: Bearer <token>` istek başlığını ekleyin.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Araç kapsamı

Varsayılan “Seçki” üst düzey iş akışı araçlarını sunar. “Tam” ayrıca arayüze göre üretilen araçları da çağırabilir.

Kapsamı değiştirdikten sonra istemciyi yeniden bağlayın ve araç listesini yenileyin.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Uzun görev akışı

1. `start_*` aracını çağırın → `{job_id}` döner;
2. Beklemek için `wait_job(job_id)` çağırın (varsayılan en fazla 60 saniye, uzatılabilir);
3. `waiting_input` dönerse (örneğin yerleşik çeviri onayı, gömülü inceleme), `question.type` alanına göre yanıt kurup `answer_job` çağırın, ardından `wait_job` ile devam edin;
4. `succeeded` → `result` → `path` / `download_url`

### Tehlikeli işlemler ve güvenlik

- Proje silme ve üzerine yazarak içe aktarma gibi işlemler açıkça `confirm=true` gerektirir; aksi hâlde araç reddeder ve sonucunu açıklar;
- MCP uç noktası yalnızca bu makineyi dinler; isteğe bağlı token yalnızca `/mcp` adresini doğrular, **`/api` adresini engellemez** (WebUI ve bu makinedeki diğer süreçler API'ye yine doğrudan bağlanabilir; güven düzeyi MCP etkinleştirilmemiş hâliyle aynıdır);
- Token ayarlandıktan sonra doğru Bearer taşımayan istekler 401 döndürür; tarayıcı Origin taşıyan istekler her zaman reddedilir (kötü niyetli web sayfalarının yerel MCP'ye erişmesini önler).

## 17. Uygulama içi yazı tipleri

Yazılım kendiliğinden yazı tipi getirmez. Lütfen çeviri karakterlerini destekleyen ve dağıtımına izin verilen bir yazı tipi ekleyin.

- Liste, yazılımdaki tüm yazı tiplerini gösterir: ad, biçim, boyut, konum. Her sistem yazı tipinin önizlemesi, uygulamanın geçerli arayüz dilinde örnek metin kullanır
- **Yazı tipi ekle**: bilgisayarınızdaki `.ttf`, `.otf`, `.ttc` dosyalarını seçin; birden çok seçebilirsiniz. Yazı tipleri veri klasöründeki `fonts` klasöründe saklanır
- **Sil**: veri klasöründeki yazı tipleri silinebilir. Bir proje bunları değiştirme yazı tipi olarak kullanıyorsa önce o projeler listelenir ve onaydan sonra silinir. Program klasöründeki yazı tipleri silinemez
- Tarayıcının doğrudan gösteremediği yazı tipleri için, `.ttc` dahil, motordan görüntülü önizleme denenir. Tüm gliflerin görünmesi garanti edilmez. Bu yazı tipleri dışa aktarımda değiştirme için kullanılmaya devam edebilir

Oyunu dışa aktarırken yazılımda en az bir yazı tipi bulunmalıdır; yoksa dışa aktarma durur ve uyarır.

## 18. Yazı tipi yapılandırması

Proje yazı tipi yapılandırması ve yazı tipi dosyası bulunan dışa aktarma önizlemeleri hedef dili ve arayüz dilini birlikte gösterir, aynıysa bir kez. Oyunun özgün dili biliniyorsa ve her iki dilden de farklıysa proje yazı tipi ayarlarında bu dilde de bir metin örneği gösterilir. Önizleme karakterlerin yalnızca bir kısmını gösterir. Önce örneklere ve eksik harf uyarılarına bakın; dışa aktardıktan sonra oyun içinde satır kaydırmayı, sağdan sola dizgiyi, bağlantılı yazımı, menü kesilmesini ve özgün sürüme dönüşü de denetleyin.

Dışa aktarımda her oyun yazı tipinin neyle değiştirileceğine burada karar verirsiniz. Yapılandırma projede saklanır; değişiklik ancak yeniden dışa aktarınca geçerli olur.

- **Varsayılan değiştirme yazı tipi**: dışa aktarırken algılanan her yazı tipi varsayılan olarak bu yazı tipiyle değiştirilir
- **Algılanan yazı tipi**: üç yerden gelir: motorun yerleşik yazı tipleri, oyun klasöründeki yazı tipi dosyaları ve oyun paketindeki yazı tipleri. Her satır özgün yazı tipi önizlemesini, değiştirme seçimini ve değiştirme sonrası önizlemeyi gösterir
- Her yazı tipi için aşağıdaki üç yöntemden biri ayrı ayrı seçilebilir.
- **Varsayılan yazı tipini izle**: yukarıda seçilen varsayılan değiştirme yazı tipiyle değiştir
- **Değiştirme**: oyunun özgün yazı tipini korur; özgün yazı tipi gerekli harf biçimlerini zaten içeren oyunlar için uygundur
- **Yazı tipi belirle**: yazılımdaki başka bir yazı tipiyle değiştir
- Oyun betikleri yazı tipine dosya adından farklı bir yazımla başvuruyorsa, örneğin büyük/küçük harf farkı veya başta eğik çizgi varsa, dışa aktarım yine de doğru değiştirir

Önizlenebilir yazı tipi dosyası yoksa sayfa bunu doğrudan belirtir. Tarayıcının doğrudan işleyemediği yazı tipleri için, `.ttc` dahil, motordan görüntülü önizleme denenir, ancak tüm glifler garanti edilmez. Yazı tipini değiştirme işlemi etkilenmez.

## 19. Kullanım istatistikleri

Ana sayfa → Ayarlar → Kullanım istatistikleri

Otomatik yenileme sayfayı, sıralamayı ve kaydırma konumunu korur. Rapor, belirlenebilen eksik birim fiyatları ve her birinin etkilediği istek sayısını gösterir.

Başlangıç ve bitiş tarihlerini seçin; proje, sağlayıcı, model, görev veya duruma göre süzgeçleyin. Eğilimleri saatlik, günlük, aylık veya yıllık görüntüleyin. Model, Token türü veya projeye göre renklendirin ve kullanımları görmek için üzerine gelin. İlgili dönemi incelemek için çubuğa tıklayın.

“İstek günlüğü”ndeki zaman çizelgesi, süzgeçlerle eşleşen tüm saklanan kayıtları kapsar. Zaman çizelgesine veya tablo satırına tıklayarak isteği, yanıtı, kullanımı ve süreyi açılır pencerede inceleyin. “En sonu takip et” açıkken otomatik yenilenir; elle seçim izlemeyi duraklatır.

Model çağrı kayıtları bu makinedeki app.db dosyasında saklanır. Son yaklaşık 500 istek ayrıntısı oyun metni ve çeviri içerebilir; paylaşırken dikkatli olun. Ayrıntıları temizlemek tüm projelerin istek ve yanıtlarını siler, ancak kullanım özetini korur.

Girdi; sıradan girdi, önbellek okuma ve önbellek yazma olarak ayrılır. Ait olduğu belirlenemeyen kısım ayrıştırılmamış girdi, bildirilmeyen ölçütler ise bilinmiyor olarak gösterilir.

“Fiyat yapılandırması”nda para birimini seçin ve milyon Token başına sıradan girdi, çıktı, önbellek okuma ve önbellek yazma birim fiyatlarını girin. Boş bırakmak bilinmiyor, 0 girmek ücretsiz demektir. Farklı para birimleri ayrı ayrı toplanır.

Zamana göre fiyatlandırma açılınca isteğin yerel saati veya sabit bir UTC farkı seçilebilir. Aralıklar gece yarısını aşabilir; başlangıç dakikasını içerir, bitiş dakikasını içermez ve çakışamaz. Kapsanmayan aralıklar varsayılan birim fiyatı kullanır. Geçmiş kayıtlarda saat hassasiyeti eksikse ve geçerli fiyat belirlenemiyorsa mevcut ücret korunur.

Varsayılan olarak yalnızca kaydedildikten sonra gönderilen istekler fiyatlandırılır. “Geçmiş maliyetlerin üzerine yaz” işaretlenip onaylandığında, geçerli yapılandırma, uç nokta ve model altında doğru fiyatlandırılabilen kayıtlar yeni fiyatlarla yeniden hesaplanır. Belirlenemeyen kayıtlar eski değerini korur ve özgün fiyat kayıtları saklanır.

Sağlayıcıyı veya API adresini değiştirdikten sonra birim fiyatları yeniden ayarlayın.

**Ana sayfa → Ayarlar → Kullanım istatistikleri → Kotalar ve bütçeler · Yalnızca yerel erişim**

- **Ortak eşzamanlı istek sınırı · RPM · TPM** Tüm projeler bu sınırları paylaşır. RPM dakikadaki istek sayısını, TPM ise token sayısını sınırlar. 0 sınırsız demektir.
- **Günlük harcama sınırı** Bütçe uyarısı yalnızca bildirim verir. Katı bütçe, bakiye yetersizse, fiyat eksikse veya ücret üst sınırı doğrulanmamışsa istekleri engeller. Günlük sınırı para birimi ve UTC farkına göre ayarlayın. Katı bütçe, tekrarlar dahil her denemeden önce faturalanabilir girdi ve çıktının azami maliyetini ayırır. Kapsam dışı para biriminde veya bilinmeyen bakiyede de istekleri engeller.
- **Modelin faturalanabilir girdi üst sınırı (Token)** Mesajlar, araçlar ve önbellek dahil sağlayıcıyla doğruladığınız istek başına sınırı girin.
- **Denetlenecek → Maliyeti doğrula** Sağlayıcının faturasını kullanın. Bilinmeyen ücrete 0 yazmayın. Anahtar veya mesaj içeriği girmeyin. Ayrılan tutar aşılırsa yeni istek göndermeden önce “Hesaplandı” bölümünden maliyeti doğrulayın.

> v0.5.16 sürümünden yükseltildikten sonra korunan eski istek ayrıntıları görüntülenebilir, ancak kullanım özetine eklenmez. Geçmiş maliyetleri denetlerken sağlayıcı faturasını esas alın.

## 20. Tercihler

Tercihler bölümünde «Hakkında» ve «Güncellemeleri denetle» seçenekleri bulunur.

**Tercihler → LAN hizmeti** · Varsayılan olarak kapalıdır. Açtıktan sonra HTTPS ile bağlanın. Yalnızca güvenilir ağlarda açın. Oturum açanlar projeleri düzenleyebilir, görev başlatabilir ve ayarlanmış ücretli modelleri kullanabilir.

Varsayılan olarak yerel hizmet önce 7861, LAN hizmeti ise 7862 numaralı bağlantı noktasını dener. Tercih edilen bağlantı noktası kullanımdaysa veya sistem tarafından ayrılmışsa hizmet otomatik olarak boş bir bağlantı noktası seçer ve hem tercih edilen adresi hem de kullanılan adresi gösterir. Ayarlar değişmez. Hizmet bir sonraki başlatılışında yine önce tercih edilen bağlantı noktasını dener. Güncel HTTPS adresini LAN hizmeti ayarlarında bulabilirsiniz.

Ağ değiştirdikten sonra eski adres çalışmazsa önerilen yerel IPv4 adresini doğrulayın ve ardından «Ayarları uygula» düğmesine tıklayın. Mevcut parolayı korumak için parola alanını boş bırakın.

- LAN erişimine izin ver → LAN IPv4 → Bağlantı noktası (7862) → Parola (En az 12 karakter) → Ayarları uygula
- `https://192.168.1.10:7862` · Kullanıcı adı `rt` · Giriş yapmadan önce kendinden imzalı sertifikanın SHA-256 parmak izini doğrulayın.
- Ortam değişkenleriyle yönetiliyor · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (En az 12 karakter)
- **Dosya seçin** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Yol → Yüklemeden doğrudan okur. Ana paket ve parçalarını birlikte seçebilirsiniz.
  - LAN → HTTPS

Yazılım dili varsayılan olarak sistemi izler. Tercihlerden arayüz, tam istemler ve yeni üretilen analiz açıklamalarının dilini değiştirebilirsiniz. Yeni projelerin varsayılan çeviri hedefi yazılım dilini izler; tercihlerden veya proje oluştururken değiştirilebilir. Mevcut projeler sabit hedefini korur. Arayüzü değiştirmek oyun çevirilerini, geçmiş analizleri veya süren görevleri yeniden yazmaz. Bir sonraki zamanlanmış görev tetiklendiğinde geçerli yazılım dili kullanılır.

Tercihler otomatik kaydedilir. Kaydetme başarısız olursa “Kaydetmeyi yeniden dene”ye tıklayabilirsiniz. Veri klasörünü taşımak yine ayrı onay gerektirir.

Eski sürüm kullanıcıları Çince olmayan bir sistemde yükseltme yapıyorsa önce yazılım dilini denetleyin. Eski basitleştirilmiş Çince özel şablonlar yine basitleştirilmiş Çince altında korunur; kullanmaya devam etmek için basitleştirilmiş Çinceye dönün veya istem ayarlarında geçerli dilin taslağına kopyalayıp denetledikten sonra kaydedin.

Yükseltmeden sonra “Özgün yapılandırmayı koru” veya “Kurulum sihirbazına gir” seçilebilir. Özgün yapılandırmayı korumak özgün oyunun otomatik yedeklenmesini açmaz.

Günlük saklama gün sayısını “Uygulama günlüğü → Günlük ayarları” bölümünden değiştirin.

## 21. Proje dili

Eski projeyi ilk kez açarken önce hedef dili ve yazma katmanını denetleyin. Dili onaylamak çevirileri dönüştürmez. Önce etkilenen kayıtları önizleyin, sonra taşıma, arşivleme veya geri yükleme kararı verin.

Kaynak metin dilini düzeltmek çeviri hedefini değiştirmez. Sürüm güncelleme, onarım ve proje paketi içe aktarma projenin özgün hedefini kullanır. Projeler arası içe aktarma yalnızca hedefi aynı olan projeler için geçerlidir; basitleştirilmiş ve geleneksel Çince birbirine doğrudan aktarılamaz. Eski projede tanınamayan bir çeviri katmanı çıkarsa önce yedek alın, sonra proje dili panelinden mevcut çevirilerin dilini denetleyin. Onaylamak mevcut çevirileri dönüştürmez.

### Kaynak metin dili kipi

Otomatik tanıma → Elle belirle / Bilinmeyen (temkinli)

Yeniden tanıma yalnızca çevrimdışı algılama sonucunu ve kanıtları günceller; elle kilitlenen dil ve elle yapılan geçersiz kılmalar korunur. Kip veya dil değişiminden önce etki önizlenir.

Tek satır, dosya ve sahne düzeyindeki elle geçersiz kılmadan önce gelir; ardından proje ayarı veya yerel otomatik tanıma devralınır.

### Etkin yazma katmanı

Etkin katman büyük/küçük harfe duyarlıdır. Salt okunur eski katmanlar inceleme ve taşıma için kullanılabilir; etkin olmayan katmanlarda arşivleme ve geri yükleme provası yapılabilir.

- Yalnızca etkin katmanın çevrilmemiş kayıtlarını ekler; mevcut çevirilerin veya elle bağlamaların üzerine yazmaz. Kaynak katmana özgü kayıtlar ve özgün hedef dışı katman dosyaları salt okunur olarak korunur.
- Arşivleme yalnızca onaylanmış, etkin olmayan katmandaki eski satırları ana tablodan çıkarır ve tam bir geri yükleme anlık görüntüsü saklar; etkin katman yeniden yazılmaz ve sıradan yeniden tarama arşivleme yapmaz.
- Geri yükleme, parti anlık görüntüsüne göre özgün kimlikleri, şablonları, çevirileri, elle onayları ve ilişki başvurularını aynen geri getirir; sonradan eklenen verilerin üzerine yazmaz.

## 22. Proje genel bakışı

Ana sayfanın kenar çubuğundan Görev merkezini açın. Temayı sekme çubuğundan değiştirin. Tercihler bölümünde sürümü görüntüleyebilir ve güncellemeleri denetleyebilirsiniz.

Çeviri öncesi denetim → Kişi adı ilişki incelemesi / Gömülü metin incelemesi

Önce kişi adlarını, terimleri ve stili denetleyin, sonra arayüz ve diyalogları partiler hâlinde çevirin. Dışa aktarmadan önce yazı tiplerini, değişkenleri ve etiketleri denetleyin. Ürünü arşivden çıkardıktan sonra menüleri, kayıt dosyalarını ve dalları gerçekten test edin.

### Görev merkezi

Projede Görev merkezini üst çubuktan açın. Projenin kenar çubuğunda bu seçenek yoktur. Ana sayfaya döndüğünüzde veya bir proje sekmesini kapattığınızda arka plandaki görevler devam eder.

Hangi projeye ait olduğu doğrulanabilen eski görevler, ilgili projede salt okunur olarak gösterilir. Hangi projeye ait olduğu doğrulanamayan kayıtları ana sayfadaki Görev merkezinde görebilirsiniz.

Ölçülebilen adımlarda işlenen ve toplam miktar genel ilerleme çubuğunun üzerinde `12/30` veya `80/200 MiB` şeklinde gösterilir.

İlerleme çubuğunun altındaki günlükte aşamalar, gruplar ve sonuçlar zaman damgalarıyla gösterilir. Uygulama, çalışan bir görevle çakışan yeni görevleri ve normal düzenlemeleri reddeder. Model çeviri yaparken çevirileri elle kaydedebilirsiniz. İlgili çevirileri topluca temizlemek gibi veri kaybına yol açan işlemler bu sırada engellenir. Geçerli görev sona erdiğinde yeniden deneyin.

Tarayıcıyı kapattıktan sonra arka plan hizmeti çalıştığı sürece görevler devam eder. Arayüzü yeniden açınca ilerlemeyi görebilirsiniz. Hizmetten çıkmak görevleri keser.

Başarısızlık veya kesintiden sonra önce görev merkezinde özgün görevi denetleyin. Yeniden denenebiliyorsa yalnızca özgün kapsamdaki tamamlanmamış kayıtlar tamamlanır. Kapsam doğrulanamıyorsa özgün sayfaya dönüp yeniden seçin. Gönderilmiş istekler yine de ücretlendirilebilir.

### Kullanım istatistikleri

Model çağrı kayıtları bu makinedeki app.db dosyasında saklanır. Son yaklaşık 500 istek ayrıntısı oyun metni ve çeviri içerebilir; paylaşırken dikkatli olun. Ayrıntıları temizlemek tüm projelerin istek ve yanıtlarını siler, ancak kullanım özetini korur.

### Sık sorulanlar

- **Yükseltmeden sonra proje listesi boş.** Önce “Yol yapılandırması” bölümünden veri klasörünü ve dış diski denetleyin. Eski ve yeni klasörü koruyun, eski projelerin konumunu doğruladıktan sonra taşıyın. Özgün verilerin üzerine boş klasör yazmayın.
- **Çeviri var ama dışa aktarımdan sonra kaynak metin görünüyor.** “Proje dili” bölümünde etkin katmanı ve betikteki dil tanımlayıcısını karşılaştırın, büyük/küçük harfe dikkat edin; ardından konumlandırılmamış kayıtları ve değişken ile etiket uyarılarını denetleyin. Önce yedek alın ve etkilenen kayıtları önizleyin; yinelenen ücretli çeviriden kaçının.
- **Eski görevde yeniden dene düğmesi yok.** Özgün görev kapsamı eksikse, proje içeriği değiştiyse veya tamamlanacak kayıt kalmadıysa önce kaydedilen sonuçları denetleyin, sonra özgün sayfaya dönüp hâlâ çevrilmesi gereken kayıtları seçin.
