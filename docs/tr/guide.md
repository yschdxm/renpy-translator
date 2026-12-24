# Ren'Py Çeviri Aracı · Kullanım kılavuzu

[README](README.md) · [İndir](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Ren'Py çeviri aracıyla oyun klasörünü veya ZIP arşivini yerel bir projeye aktarın, çevirileri gözden geçirin ve oyunun test edilebilir bir kopyasını dışa aktarın.

> Yalnızca güvendiğiniz ve işleme izniniz olan oyunları içe aktarın. Model istekleri kaynak metni, çevirileri ve bağlamı içerebilir ve ücret doğurabilir. Önce az miktarda metinle çeviriyi deneyin.

Model yapılandırması → Proje yönetimi → Kişi adları ve karakterler → Arayüz dizeleri → Diyaloglar → Yazı tipi yapılandırması → Oyunu dışa aktarma

## 1. Model yapılandırması

![Model yapılandırması](../screenshots/07-settings.png)

Bir sağlayıcı veya uyumlu bir özel API seçin, anahtarı ve model ID değerini girin, bağlam penceresini ve azami çıktı uzunluğunu kontrol edin. Bağlantıyı sınayın, yapılandırmayı kaydedip etkinleştirin.

Etkin yapılandırma tüm projeler için geçerlidir. Model listesini almak yalnızca kataloğu sorgular. Kapasiteyi hizmetin gerçek sınırlarına göre girin. Akıl yürütme için harcanan belirteçler çıktı kotasından düşülebilir. Yükseltmeden sonra azami çıktı uzunluğu alanı boşsa değeri yeniden girin.

Gelişmiş ayarlarda sıcaklığı ve düşünme modunu değiştirebilirsiniz. Açık önbellekleme varsayılan olarak kapalıdır ve yalnızca bazı hizmet adresi ve model birleşimlerinde kullanılabilir. Önbelleğe yazma veya verileri orada saklama ücretli olabilir.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Yol ayarları

![Yol ayarları](../screenshots/11-paths.png)

Program, motor sürümüne uygun SDK paketini arar ve bulamazsa indirmeyi dener. Alternatif bir sürüm kullanıldığında görev günlüğüne bakın. Taşımadan önce görevlerin bitmesini bekleyip boş bir klasör seçin. Taşıma sırasında programı kapatmayın.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Yazılımı güncellemeden önce proje paketini dışa aktarın, arka plan hizmetini kapatın ve veri dizininin tamamını kopyalayın. Özgün oyunun yedeğini ayrı bir yerde saklayın. Önceki sürüme dönerken güncelleme öncesi kopyayı eski programla açın ve yeni sürümde üretilen çevirileri ayrı saklayın.

> İki klasörün dışında tam yedek alın ve tüm verilerin kopyası için yer ayırın. Uygulama geçişten önce dosyaları kopyalayıp doğrular, ardından yalnızca kopyasıyla aynı olan asılları siler. Güncelleme için taşıma gerekmez.

## 3. Proje yönetimi

![Proje yönetimi](../screenshots/01-projects.png)

Yeni proje oluştururken 41 hedef dilden birini seçin. Varsayılan hedef arayüz dilini izler ve tercihlerden değiştirilebilir. Başka bir dile çevirmek için özgün oyundan yeni bir proje oluşturun.

game alt klasörünü içeren özgün oyun klasörünü seçin. Bir ZIP dosyası yükleyebilir veya yedekten yeni bir proje oluşturabilirsiniz. Kaynak kod eksikse unrpyc gerekebilir. Hedef dilde bir çeviri bulunursa mevcut çeviriyi koruyabilir, eski çeviriyi yalnızca çalışma kopyasından kaldırabilir veya işlemi iptal edebilirsiniz.

![Proje yönetimi](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Proje paketi çeviri çalışmalarını saklar, özgün oyun yedeği onarım veya yeni proje için kullanılır, dışa aktarılan oyun ise deneme amaçlıdır. Bu üçü birbirinin yerine geçmez.

### Oyun yedekleri

Projeyi silmek özgün oyunun yedeğini kaldırmaz. Eski bir projeye aynı sürümden bir yedek ekleyebilirsiniz. Haricî yedek klasörünü değiştirmek eski yedekleri taşımaz. Temizlemeden önce ilişkili projeleri kontrol edin.

`backups/originals/` · SHA-256

## 4. Kişi adları ve karakterler

![Kişi adları ve karakterler](../screenshots/02-names.png)

Önce başlıca karakterlerin adlarının nasıl çevrileceğine karar verin. Toplu işlemler yalnızca eksik alanları doldurur. Özgün adı koruma seçeneği, önceden ilişkilendirilmiş metinleri de etkiler. Ad çevirilerini temizlemek seçili karakterlerin elle girilmiş ad çevirilerini kaldırır. Analizi temizlemek yalnızca karakter profillerini kaldırır.

### Ad eşleştirmelerini inceleme

Kaynak metinle çeviriyi karşılaştırın ve eşleştirmeyi onaylayın, elle yapın veya öğeyi yok sayın. İşlenen öğelerde yaptığınız işlemi geri alabilirsiniz. İnceleme tablosunun başlığından yapılan seçim, filtrelenen sonuçların tüm sayfalarını kapsar. Göndermeden önce öğe sayısını kontrol edin.

Önce inceleme kapsamını ve mevcut sonuçlara ne yapılacağını doğrulayın. Kişi adlarını incelerken yalnızca öneri üretebilir veya koşulları karşılayan sonuçları otomatik uygulayabilirsiniz. Bir toplu işlemi geri almak daha sonra yapılan değişiklikleri korur.

> Yalnızca güvendiğiniz ve işleme izniniz olan oyunları içe aktarın. Model istekleri kaynak metni, çevirileri ve bağlamı içerebilir ve ücret doğurabilir. Önce az miktarda metinle çeviriyi deneyin.

## 5. Arayüz dizeleri

![Arayüz dizeleri](../screenshots/03-strings.png)

Kaynak metinde veya çeviride arama yapın. Tablo başlığından geçerli sayfanın, menüden ise filtrelenen sonuçların tamamını seçebilirsiniz. Seçilen öğeleri çevirme işlemi yalnızca boşlukları doldurur. Düzenlemek için çeviriye tıklayın, kaydetmek için Ctrl/⌘+Enter tuşlarına basın. Toplu değiştirmeden önce önizlemede değişkenleri ve etiketleri kontrol edin.

### Gömülü metin

Yerel tarama modeli çağırmaz. Mantıksal anahtarları ekranda görünen metinle karıştırmamak için kaynak kodu kontrol edin. AI incelemesi ilgili kodu gönderir. Çıkarma sonuçlarını uygulamak, uygulanmayı bekleyen tüm öğeleri işler. Geçerli filtre kapsamı daraltmaz.

Bir hata veya kesinti sonrasında önce görev merkezinde ilk görevi kontrol edin. Yeniden deneme mümkünse yalnızca ilk kapsamdaki tamamlanmamış öğeleri işleyin. Kapsamı doğrulayamıyorsanız önceki sayfaya dönüp yeniden seçim yapın. Gönderilmiş istekler yine de ücretlendirilebilir.

## 6. Diyaloglar

![Diyaloglar](../screenshots/04-dialogue.png)

Karaktere göre filtreleyin. Diğer seçenekler menüsünden bir üslup kılavuzu yazın veya oluşturun. Ayrıntılı mod tüm başvuru malzemesini kullanır. Hafif mod terimleri, kişi adlarını ve çeviri önerilerini korur. Yalnızca toplu işlem modu başvuru malzemesi eklemez.

### İnce ayar ve durdurma

Başvuru öğesi sayısı 0–200 aralığında ayarlanabilir. Her grup yalnızca ilk öğesinden önceki bağlamı alır ve grup büyüklüğü otomatik ayarlanır. Geçerli grup tamamlandıktan sonra durdurmayı seçerseniz gönderilen isteklerin yanıtları beklenir ve geçerli çeviriler kaydedilir.

Bir hata veya kesinti sonrasında önce görev merkezinde ilk görevi kontrol edin. Yeniden deneme mümkünse yalnızca ilk kapsamdaki tamamlanmamış öğeleri işleyin. Kapsamı doğrulayamıyorsanız önceki sayfaya dönüp yeniden seçim yapın. Gönderilmiş istekler yine de ücretlendirilebilir.

## 7. Terim sözlüğü

![Terim sözlüğü](../screenshots/05-glossary.png)

Kaynak metni, çeviriyi ve türü ekleyin. Kaynağa göre filtreleyin ve düzeltmek için çeviriye tıklayın. Birden fazla sayfadan öğe seçtiğinizde temizleme yalnızca çevirileri kaldırır, silme ise seçilen terimleri kalıcı olarak kaldırır.

Terim sözlüğü etkinleştirildiğinde ilgili terimler sonraki çevirilerde başvuru kaynağı olur. Terimleri değiştirmek mevcut çevirileri yeniden yazmaz.

## 8. Çevirileri dışa ve içe aktarma

Excel, Word, TXT veya JSON biçiminde dışa aktarabilirsiniz. JSON yeniden içe aktarılırken eşleştirme kaynak metne göre yapılır. Çeviri için hazırlanan Word dosyasındaki çeviriler satır satır geri yazılır. Tür, kapsam, satır sayısı ve sıra korunmalıdır. Projeler arası içe aktarmada hedef dil aynı olmalıdır. Önce çakışmaları önizleyin.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Proje paketi çeviri çalışmalarını saklar, özgün oyun yedeği onarım veya yeni proje için kullanılır, dışa aktarılan oyun ise deneme amaçlıdır. Bu üçü birbirinin yerine geçmez.

## 9. Hikâye dallanma şeması

![Hikâye dallanma şeması](../screenshots/09-story-graph.png)

Şema oluşturulduktan sonra dalları genişletebilir, sahneleri arayabilir veya sonlara atlayabilirsiniz. Yeniden oluşturma modeli tekrar çağırabilir. Dinamik geçişler şemada eksik olabilir. AI özetleri yalnızca başvuru amaçlıdır. Deneysel motorla görüntüleme oyun kodunu çalıştırır. Bu seçeneği yalnızca güvendiğiniz oyunlarda açın.

## 10. Karakter ilişkileri haritası

![Karakter ilişkileri haritası](../screenshots/10-relations.png)

Gruplara göre filtreleyin veya birlikte görünen karakterleri inceleyin. AI ilişkileri yanlış çıkarabilir. İlişkileri elle ekleyebilirsiniz. Harita yeniden oluşturulduğunda elle eklenen ilişkiler korunur. Motorla görüntüleme ayarı hikâye şemasıyla ortaktır.

## 11. Oyunu dışa aktarma

![Oyunu dışa aktarma](../screenshots/06-export.png)

Önce yazı tiplerini ekleyin, ardından çevrilmemiş öğeleri ve dışa aktarma uyarılarını kontrol edin. Oyunun desteğine bağlı olarak varsayılan dil, yüzen denetim veya gömülü düğme seçin. Oyunun zaten bir dil menüsü varsa dışa aktardıktan sonra bu menüyle test edin.

Bozuk değişkenleri veya etiketleri tek tek düzeltin. Aksi halde bu öğeler dışa aktarılırken kaynak metin korunur. Çeviri aynı adlı bir terimle veya kişi adıyla çelişirse öğenin çevirisi önceliklidir.

Dışa aktarma sırasında derleme hataları denetlenir. Otomatik onarım modeli çağırabilir, çevirileri yeniden yazabilir veya sorunlu gömülü metni atlayabilir. Sorun sürerse görev günlüğüne bakarak ilgili betiği inceleyin.

`exports/<project>/<project>-translated.zip`

Önce kişi adlarını, terimleri ve üslubu gözden geçirin, ardından arayüzü ve diyalogları gruplar halinde çevirin. Dışa aktarmadan önce yazı tiplerini, değişkenleri ve etiketleri kontrol edin. Çıktı arşivini açtıktan sonra menüleri, kayıtları ve hikâye dallarını oyunda sınayın.

## 12. Sürümü güncelleme ve projeyi onarma

Oyunun yeni bir sürümü çıktığında sürüm güncellemesini seçin, özgün oyunun yeni sürümünü sağlayın ve güncelleme raporunu inceleyin. Olağan yazılım yükseltmeleri proje veritabanını otomatik olarak yeni yapıya taşır. Eski bir projeyi dışa aktarırken sorun yaşarsanız aynı sürümdeki özgün oyunu veya ilişkili yedeği kullanarak onarın. Çeviri içeren dışa aktarma paketini kullanmaktan kaçının.

### Güncelleme ve önceki sürüme dönme

Yazılımı güncellemeden önce proje paketini dışa aktarın, arka plan hizmetini kapatın ve veri dizininin tamamını kopyalayın. Özgün oyunun yedeğini ayrı bir yerde saklayın. Önceki sürüme dönerken güncelleme öncesi kopyayı eski programla açın ve yeni sürümde üretilen çevirileri ayrı saklayın.

> Kurulum dilini seçebilirsiniz. İlk kurulumda varsayılan dil Windows görüntüleme dilidir, desteklenmiyorsa İngilizce kullanılır. Güncellemelerde son seçiminiz önerilir ve kaldırma işlemi kurulum dilini kullanır. Windows’ta kaldırma işlemi varsayılan olarak verileri korur. Etkileşimli kaldırma sırasında, projeler ve yerel yedekler de dahil olmak üzere gösterilen klasördeki uygulama verilerinin silinmesini onaylayabilirsiniz. Sessiz kaldırma her zaman verileri korur.

**Windows · v0.1.0–v0.5.16**　Windows’ta kaldırma işlemi kurulum klasörünün tamamını siler. Verileri ve yedekleri bu klasörün dışında saklayın.

Eski bir projeyi ilk kez açarken önce hedef dili ve değişikliklerin yazılacağı katmanı kontrol edin. Dili onaylamak çevirileri dönüştürmez. Taşıma, arşivleme veya geri yükleme kararı vermeden önce etkilenen öğeleri önizleyin.

## 13. Model istemi ayarları

Proje şablonları genel şablonlardan önceliklidir. Kullanılacak şablon kümesini arayüz dili belirler. Basitleştirilmiş Çince için daha önce yapılan özelleştirmeler aynı dil altında korunur. Gerekli hedef değişkenler eksikse önce kontrol edin, ardından mevcut şablonu kullanmayı onaylayın veya yerleşik şablona geçin. Çevrimdışı önizlemede yapay örnekler kullanılır.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Uygulama günlüğü

Anahtar sözcüğe, düzeye ve modüle göre filtreleyin. Günlük ayarlarından hassas verileri ayıklanmış bir tanılama paketi dışa aktarabilir veya ayrıntılı günlük kaydını geçici olarak açabilirsiniz. Varsayılan saklama süresi 30 gündür. Süreyi kısaltmak, süresi dolan günlükleri kalıcı olarak siler. Model isteklerinin kayıtları ayrı yönetilir.

`logs/` · `app.log`

### İstek günlüğü

Son yaklaşık 500 isteğin ayrıntılarında kaynak metin ve çeviri yer alabilir. Ayrıntıları temizlemek tüm projelerin isteklerini ve yanıtlarını siler. Kullanım özetleri korunur.

## 15. Zamanlanmış görevler

Projeyi ve kapsamı seçip geri sayım, belirli bir saat veya zaman aralığı ayarlayın. Zaman aralığı gece yarısını aşabilir ve aralık bittiğinde çalışan görevler iptal edilir. Hizmet dururken zamanı kaçırılan görevler sonradan çalıştırılmaz. Onay bekleyen şablonları başlatmadan önce elle inceleyin.

`23:00–05:00`

Tarayıcı kapansa bile arka plan hizmeti çalıştığı sürece görevler devam eder. İlerlemeyi görmek için arayüzü yeniden açın. Hizmeti kapatmak görevleri kesintiye uğratır.

Bir hata veya kesinti sonrasında önce görev merkezinde ilk görevi kontrol edin. Yeniden deneme mümkünse yalnızca ilk kapsamdaki tamamlanmamış öğeleri işleyin. Kapsamı doğrulayamıyorsanız önceki sayfaya dönüp yeniden seçim yapın. Gönderilmiş istekler yine de ücretlendirilebilir.

## 16. MCP bağlantısı

![MCP bağlantısı](../screenshots/12-mcp.png)

Etkinleştirdikten sonra gerçek uç nokta adresini kopyalayın ve istemcide Streamable HTTP seçin. Seçili araçlarla tüm araçlar arasında geçiş yaptıktan sonra yeniden bağlanın. Erişim belirteci yalnızca MCP uç noktasını korur, yerel Web API için koruma sağlamaz. Yalnızca güvendiğiniz istemcilere işlem izni verin.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Uygulamadaki yazı tipleri

Hedef dilin karakterlerini içeren ve dağıtımına izin verilen yazı tiplerini ekleyin. Aynı anda birden fazla dosya seçebilirsiniz. Kullanılabilir bir yazı tipi yoksa dışa aktarma durur. Bir yazı tipini silmeden önce hangi projelerin onu kullandığını kontrol edin.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Yazı tipi yapılandırması

Geçerli proje için varsayılan bir ikame yazı tipi belirleyin. Ayrıca her özgün yazı tipini ayrı ayrı koruyabilir veya yerine başka bir yazı tipi seçebilirsiniz. Değişiklikten sonra yeniden dışa aktarın ve oyunda eksik karakterleri, harflerin birleşimini, satır kaydırmayı ve sağdan sola düzeni kontrol edin.

Önce kişi adlarını, terimleri ve üslubu gözden geçirin, ardından arayüzü ve diyalogları gruplar halinde çevirin. Dışa aktarmadan önce yazı tiplerini, değişkenleri ve etiketleri kontrol edin. Çıktı arşivini açtıktan sonra menüleri, kayıtları ve hikâye dallarını oyunda sınayın.

## 19. Kullanım istatistikleri

Zamana, projeye, sağlayıcıya ve modele göre filtreleyin. Ayrıntıları görmek için isteğe tıklayın. Fiyatı milyon Token başına belirleyin. Boş alan fiyatın bilinmediğini, sıfır ise kullanımın ücretsiz olduğunu gösterir. Zaman aralığına göre fiyat belirleyebilirsiniz. Geçmiş maliyetleri yeniden hesaplamak için ayrıca onay gerekir.

### İstek günlüğü

Son yaklaşık 500 isteğin ayrıntılarında kaynak metin ve çeviri yer alabilir. Ayrıntıları temizlemek tüm projelerin isteklerini ve yanıtlarını siler. Kullanım özetleri korunur.

`data/app.db`

> v0.5.16 sürümünden yükselttikten sonra eski isteklerin kayıtlı ayrıntıları görünür ancak toplam kullanıma dahil edilmez. Geçmiş ücretleri sağlayıcının faturalarından kontrol edin.

## 20. Tercihler

Yazılım dili varsayılan olarak sistem dilini izler. Model istemlerini ve yeni oluşturulan analizleri de etkiler. Arayüz dilini değiştirmek mevcut çevirileri değiştirmez. Tercihler otomatik kaydedilir. Kayıt başarısız olursa yeniden deneyebilirsiniz. Veri klasörünü taşımak için ayrıca onay gerekir.

Yeni proje oluştururken 41 hedef dilden birini seçin. Varsayılan hedef arayüz dilini izler ve tercihlerden değiştirilebilir. Başka bir dile çevirmek için özgün oyundan yeni bir proje oluşturun.

## 21. Proje dili

Kaynak dil otomatik algılanabilir veya elle belirlenebilir. Tek satırlık düzeltmeler dosya ve sahne ayarlarından önceliklidir. Yazılan çeviri katmanının adı büyük ve küçük harfe duyarlıdır. Taşıma yalnızca boş alanları doldurur ve elle yapılan eşleştirmeleri korur. Etkin olmayan katmanları arşivledikten sonra geri yüklemeyi gruplar hâlinde önizleyebilirsiniz.

Eski bir projeyi ilk kez açarken önce hedef dili ve değişikliklerin yazılacağı katmanı kontrol edin. Dili onaylamak çevirileri dönüştürmez. Taşıma, arşivleme veya geri yükleme kararı vermeden önce etkilenen öğeleri önizleyin.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Projeye genel bakış

Çevirinin ilerleyişini ve önerilen sonraki adımları görün. Çeviri öncesi kontrolden ad eşleştirmesine veya gömülü metin incelemesine geçin. Başlangıç kılavuzunu istediğiniz zaman Yardım menüsünden yeniden açabilirsiniz.

Önce kişi adlarını, terimleri ve üslubu gözden geçirin, ardından arayüzü ve diyalogları gruplar halinde çevirin. Dışa aktarmadan önce yazı tiplerini, değişkenleri ve etiketleri kontrol edin. Çıktı arşivini açtıktan sonra menüleri, kayıtları ve hikâye dallarını oyunda sınayın.

### Görev merkezi

Görevleri yeniden görüntülemek için sayfayı yenileyin. Onay gerektiğinde ilgili görevi açın ve devam etmeden önce sorunu inceleyin.

Tarayıcı kapansa bile arka plan hizmeti çalıştığı sürece görevler devam eder. İlerlemeyi görmek için arayüzü yeniden açın. Hizmeti kapatmak görevleri kesintiye uğratır.

Bir hata veya kesinti sonrasında önce görev merkezinde ilk görevi kontrol edin. Yeniden deneme mümkünse yalnızca ilk kapsamdaki tamamlanmamış öğeleri işleyin. Kapsamı doğrulayamıyorsanız önceki sayfaya dönüp yeniden seçim yapın. Gönderilmiş istekler yine de ücretlendirilebilir.
