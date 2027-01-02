# Alat Terjemahan Ren'Py · Panduan Pengguna

[README](README.md) · [Releases](https://github.com/yschdxm/renpy-translator/releases)

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

ZIP boleh mengandungi folder, ZIP permainan di dalamnya atau APK bersama fail RPA. Anda juga boleh memilih fail RPA berasingan dengan pakej utama. Jika beberapa permainan atau platform dikesan, ekstrak ZIP luar dan pilih satu edisi.

Pakej asal versi yang sama untuk platform sasaran (pilihan) · ZIP / APK / XAPK / APKS

**Eksport**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Percubaan)

Gunakan Alat Terjemahan Ren'Py untuk mengimport folder permainan atau arkib ZIP ke dalam projek setempat, menyemak terjemahan, kemudian mengeksport salinan permainan yang boleh diuji.

Import hanya permainan daripada sumber yang dipercayai dan yang anda dibenarkan untuk memproses. Permintaan kepada model mungkin mengandungi teks asal, terjemahan dan konteks, serta mungkin dikenakan caj. Cuba terjemahkan sedikit teks terlebih dahulu.

**Penggunaan pertama**　Pilih bahasa perisian melalui 「Keutamaan」, dan uji sambungan dalam 「Konfigurasi Model」. Ikon 「?」 di sebelah tajuk halaman akan membuka bab yang sepadan. Tangkapan skrin hanya menunjukkan kedudukan kawalan; teks butang tertakluk kepada antara muka semasa.

Konfigurasi model → Projek baharu → Nama dan watak → Rentetan UI → Dialog → Konfigurasi fon → Eksport permainan

**Bahasa lain · Languages**

[简体中文](../使用说明.md) · [English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Konfigurasi model

Laman utama → Tetapan → Model

![Konfigurasi model](../screenshots/07-settings.png)

Pilih penyedia perkhidmatan atau antara muka serasi tersuai, isikan kunci API dan ID model, kemudian semak tetingkap konteks dan panjang output maksimum. Uji sambungan, simpan dan aktifkan konfigurasi.

Klik 「Dapatkan senarai model」 untuk membaca model yang tersedia pada akaun semasa secara dalam talian dan menggabungkannya ke dalam menu lungsur. Tindakan ini hanya membaca katalog model dan tidak menghantar kandungan untuk diterjemahkan. Untuk platform yang mempunyai banyak model seperti SiliconFlow atau OpenRouter, anda boleh mendapatkan senarai secara dalam talian dan memilihnya. Apabila memilih 「Antara muka serasi OpenAI tersuai」, anda boleh memasukkan Base URL dan ID model secara manual untuk mengekalkan keserasian bagi get laluan khas.

- **Tetingkap konteks**: jumlah kapasiti tetingkap sebenar yang disediakan oleh perkhidmatan model (`1 K = 1,024 Tokens`, `1 M = 1,048,576 Tokens`); bagi model setempat, isi mengikut nilai yang benar-benar dimuatkan.
- **Panjang output maksimum**: bilangan token output maksimum yang dibenarkan bagi satu permintaan (termasuk penggunaan pemikiran yang dikira dalam kuota oleh penyedia), digunakan untuk had penjanaan dan kekangan kelompok dinamik.
- Kandungan pemikiran dikira dalam panjang output maksimum. Semua fungsi terjemahan dan semakan mengikut tetapan ini.

Tetapan lanjutan membolehkan anda melaraskan suhu dan mod berfikir. Pencachean eksplisit dimatikan secara lalai dan hanya tersedia untuk gabungan alamat perkhidmatan dan model tertentu. Penulisan atau penyimpanan cache mungkin dikenakan caj.

Selepas menukar penyedia atau model, semak semula kapasiti dan harga per unit. Tetingkap konteks bagi konfigurasi lama ditukar daripada unit K kepada Token. Versi lama menggunakan `1000` untuk menunjukkan tiada had output ditetapkan. Selepas naik taraf, nilai ini dibiarkan kosong dan perlu diisi semula mengikut kapasiti sebenar. Konfigurasi baharu boleh menetapkan `1000` secara eksplisit.

Konfigurasi yang aktif digunakan untuk semua projek. Untuk SDK dan folder data, lihat Bab 2; untuk sambungan MCP, lihat Bab 16; untuk statistik penggunaan, lihat Bab 19.

## 2. Konfigurasi laluan

![Konfigurasi laluan](../screenshots/11-paths.png)

### Ren'Py SDK

Semasa mencipta, mengemas kini dan mengeksport projek, aplikasi akan memadankan SDK mengikut versi enjin permainan dengan tepat dan memuat turun versi tepat yang tiada secara automatik. Jika versi tepat tidak dapat diperoleh, ia akan berundur kepada versi terkini dalam versi utama yang sama dan memaklumkan dalam log tugas. SDK dipasang tetap dalam `tools/` di dalam folder data.

### Folder data

Di sini disimpan projek, konfigurasi, log, fail eksport dan sebagainya. Sebelum memindahkan data, tunggu sehingga semua tugas selesai, simpan salinan lengkap di lokasi lain dan pilih folder kosong. Jangan tutup perkhidmatan semasa pemindahan. Menukar lokasi sandaran permainan asal luaran tidak akan memindahkan sandaran lama.

Sebelum menaik taraf perisian, eksport pakej projek, hentikan perkhidmatan latar belakang, kemudian salin keseluruhan folder data. Simpan sandaran permainan luaran secara berasingan. Untuk kembali ke versi lama, buka salinan sebelum naik taraf menggunakan versi lama dan simpan secara berasingan terjemahan yang terhasil dalam versi baharu.

> Sebelum memindahkan data, simpan sandaran lengkap di luar kedua-dua folder lama dan baharu, serta sediakan ruang tambahan untuk keseluruhan data. Aplikasi menyalin dan mengesahkan fail terlebih dahulu, dan hanya membersihkan salinan lama yang sepadan selepas pertukaran berjaya. Menaik taraf perisian sahaja tidak memerlukan pemindahan data secara manual.

## 3. Pengurusan projek

![Pengurusan projek](../screenshots/01-projects.png)

Sebelum membaiki atau mengemas kini projek, simpan perubahan dan tutup tab projek itu dalam semua tetingkap.

Di laman utama, anda boleh mengurus projek, menetapkan model serta menyemak statistik penggunaan dan log aplikasi. Daripada pustaka projek di laman utama, anda boleh membuka beberapa projek serentak dan mengerjakan setiap projek dalam tab berasingan.

Untuk melihat dua projek bersebelahan, seret satu tab keluar dari tetingkap. Jika tetingkap baharu tidak dapat dibuka, tab asal kekal terbuka. Tab mengikut penuding tetikus semasa diseret.

Secara lalai, projek menggunakan model global. Pilih konfigurasi lain dalam “Mod Terjemahan” pada projek. Jika anda memadamkannya, pilih pengganti sebelum menghantar permintaan baharu.

Seret tab projek ke bar tab tetingkap lain untuk mengalihkannya ke sana. Tetingkap tambahan ditutup secara automatik apabila tab terakhirnya dialihkan atau ditutup. Draf setempat disimpan secara automatik. Pilih Simpan untuk menggunakan perubahan pada projek. Dalam pustaka projek, pilih Draf · Eksport untuk mendapatkan draf setempat, termasuk yang dikekalkan semasa memadam projek. Melalui LAN, draf hanya kekal dalam sesi pelayar semasa.

Pakej projek menyimpan kerja terjemahan, sandaran permainan asal digunakan untuk pembaikan atau mencipta projek baharu, dan permainan yang dieksport digunakan untuk uji lari. Ketiga-tiganya tidak boleh saling menggantikan.

### Projek baharu

![Projek baharu](../screenshots/08-new-project.png)

Semasa mencipta projek baharu, pilih satu daripada 41 bahasa sasaran. Sasaran lalai mengikut bahasa antara muka dan juga boleh ditetapkan dalam Keutamaan. Untuk menterjemah ke bahasa lain, cipta projek berasingan daripada permainan asal.

Pilih folder akar permainan asal yang mengandungi subfolder `game/`, fail ZIP atau sandaran permainan asal. Pakej projek sedia ada boleh diimport dalam pustaka projek. Semasa penciptaan, aplikasi mengekstrak `.rpa` mengikut keperluan, memanggil unrpyc untuk `.rpyc` yang tiada kod sumber, kemudian menggunakan Ren'Py SDK untuk menjana templat terjemahan dan mengimportnya ke SQLite. Pakej keluaran Windows menyertakan komponen nyahkompil.

Jika terjemahan sedia ada dikesan semasa projek dibuat atau dikemas kini di latar belakang, dialog pengesahan muncul semula.

Semasa mencipta atau mengemas kini projek, aplikasi mengenali nama alternatif lazim untuk kesemua 41 bahasa sasaran. Contohnya, `chinese` dan `schinese` merujuk kepada Bahasa Cina Ringkas. Jika “Terjemahan sedia ada dikesan” memaparkan satu terjemahan sasaran yang dikenal pasti dengan jelas, pilih **Import terjemahan sedia ada**, **Padam terjemahan dan terjemah semula** atau **Batal**.

Jika terdapat beberapa terjemahan, lihat pratonton, tandakan yang dikehendaki dan klik **Import terjemahan yang dipilih**. Untuk variasi serantau atau kod yang tidak dikenali, tandakan hanya jika terjemahan sesuai dengan bahasa sasaran semasa. Jika tiada padanan yang jelas, pilih **Langkau import**. Jika tiada komen teks asal, aplikasi memulihkan terjemahan dialog yang sepadan dengan templat permainan.

Pemadaman hanya tersedia jika folder dikenal pasti sebagai milik terjemahan sasaran. Hanya terjemahan itu dipadam daripada salinan permainan dan templat dijana semula. Permainan asal, versi bahasa lain dan terjemahan manual projek kekal utuh. Tiada permintaan berbayar dihantar secara automatik.

Membetulkan bahasa pengecaman teks asal tidak mengubah sasaran terjemahan. Kemas kini versi, pembaikan dan import pakej projek mengekalkan sasaran asal projek. Import antara projek hanya tersedia untuk sasaran yang sama. Bahasa Cina Ringkas dan Tradisional tidak boleh diimport terus antara satu sama lain. Jika projek lama mempunyai lapisan terjemahan yang tidak dapat dikenal pasti, sandarkan dahulu dan semak bahasa terjemahan sedia ada dalam panel bahasa projek. Pengesahan tidak menukar bahasa terjemahan sedia ada.

### Sandaran permainan

「Sandaran permainan」 menyimpan fail permainan asal sebelum diproses. «Eksport pakej projek» menyimpan projek terjemahan dan sandaran permainan asal tidak disertakan dalam pakej projek.
Sandaran boleh dihidupkan atau dimatikan secara berasingan semasa penciptaan dan kemas kini projek. Sandaran menggunakan ZIP tanpa mampatan, kira-kira sebesar saiz permainan, dan memuat naik ZIP turut memerlukan ruang pengekstrakan sementara.
Lokasi lalai ialah `backups/originals` di dalam folder data, dan boleh ditukar kepada folder luaran. Menukar lokasi tidak memindahkan sandaran luaran sedia ada.
Arkib yang sama hanya disimpan sekali. Jika penciptaan atau kemas kini projek tidak selesai, sandaran yang telah siap boleh ditemui dalam 「Tidak dikaitkan」.

- Untuk projek lama, anda boleh mengklik 「Tambah sandaran untuk projek」, pilih projek dan sediakan folder atau ZIP permainan asal versi yang sama.
- «Baiki projek» mengutamakan sandaran berkaitan dan mengesahkan SHA-256 sebelum digunakan. Anda juga boleh memilih «Cipta projek daripada sandaran». Pengesahan dan pengekstrakan sandaran memaparkan saiz data yang diproses dan jumlah saiz.
- Memadam projek mengekalkan sandaran permainan asal. Dua versi sejarah terkini dikekalkan secara lalai dan versi lebih awal ditanda «Sejarah boleh dikosongkan». Sebelum mengosongkan, semak semua projek berkaitan, tandakan dan sahkan pemadaman. Memadam sandaran permainan asal tidak memadam terjemahan.
- Jika pengesahan sandaran gagal, berikan semula permainan asal. Jika sumber sandaran mengandungi pautan simbolik atau simpang direktori, simpan salinan asal sendiri dan matikan sandaran untuk operasi ini.

### Pengurusan projek

Tugas latar belakang terus berjalan apabila anda kembali ke laman utama atau menutup tab projek. Sebelum mengemas kini, menamakan semula atau memadamkan projek, simpan perubahan dan tutup tab projek tersebut.

| Butang | Penerangan |
|---|---|
| Buka | Membuka projek dalam tab berasingan atau beralih ke tab tersebut jika sudah dibuka |
| Namakan semula | Tukar nama projek tanpa mengubah bahasa sasaran |
| Kemas kini versi | Naik taraf projek di tempat yang sama apabila versi baharu permainan dikeluarkan (lihat Bab 12) |
| Baiki projek | Segarkan semula projek lama menggunakan permainan asal selepas naik taraf perisian sambil mengekalkan data terjemahan sedia ada |
| Eksport | Eksport pakej projek (untuk sandaran/pemindahan; gunakan 「Import projek」 pada komputer lain) |
| Padam | Padam data projek (tidak menjejaskan permainan asal) |

## 4. Nama dan watak

![Nama dan watak](../screenshots/02-names.png)

Terjemahan nama dan analisis watak menggunakan istilah projek daripada dialog dan rentetan UI. Hanya rujukan rentetan UI terbina dalam dilangkau.

Nama dan analisis watak boleh dilengkapi secara berperingkat. Anda boleh menterjemah tanpa menyiapkan semua watak. Tetapkan nama terjemahan watak utama dahulu untuk mengurangkan ketidakkonsistenan.

- **Proses watak secara berkelompok**. Tandakan watak yang hendak diproses, klik «Terjemahkan yang dipilih (bilangan watak)» di atas dan pilih terjemah serta analisis, terjemahkan nama watak sahaja atau analisis sahaja. Kotak semak pengepala hanya menukar pilihan halaman ini dan menu di sebelahnya boleh «Pilih semua hasil penapisan». Watak tanpa nama paparan tidak boleh ditanda. Penomboran halaman mengekalkan pilihan, tetapi menukar carian atau penapis mengosongkannya. Klik «Batalkan pilihan» atau tekan Esc untuk kembali kepada menu penuh. Operasi pukal hanya melengkapkan bahagian yang kosong. Nama terjemahan yang telah diisi, tetapan kekalkan nama asal dan profil sedia ada dikekalkan.

- **Kosongkan terjemahan** mengosongkan nama terjemahan watak dipilih, termasuk nama terjemahan manual. Suis kekalkan nama asal, analisis dan terjemahan dialog sedia ada tidak berubah.
- **Kosongkan analisis**: memadam profil analisis bagi watak yang dipilih. Nama terjemahan dan terjemahan dialog sedia ada tidak berubah.

Sila pilih semua ahli kumpulan senama sebelum mengosongkan terjemahan.

**Kemungkinan nota**　Tapis nama yang disimpan untuk menyemak penerangan pemboleh ubah. Nama baharu yang ditandai tidak disimpan atau diterjemahkan semula secara automatik.

**Semakan terjemahan**　Di halaman “Nama dan watak”, “Rentetan UI” dan “Dialog”, hanya entri yang telah diterjemahkan disemak. “Gambaran Keseluruhan” memaparkan bilangan entri yang perlu disemak. Betulkan dan simpan terjemahan. Anda boleh mengabaikan amaran dan petua tetapi ralat tidak boleh diabaikan. Semakan diulang apabila teks asal atau terjemahan berubah. Pilih entri dan sahkan “Terjemah semula dengan AI”. Hanya draf dijana. Caj mungkin dikenakan. Semakan keselamatan diulang sebelum eksport.

### Kekalkan nama asal

Nama terjemahan yang telah diisi akan dikekalkan. Dialog dan rentetan yang dikaitkan akan mengikut suis ini. Untuk projek lama, perkaitan boleh disahkan dalam 「Semakan Perkaitan Nama」.

Dialog dan rentetan UI yang baru diterjemahkan akan dikaitkan dengan nama yang dapat dikenal pasti dengan jelas. Menukar nama terjemahan atau menogol suis akan mengemas kini teks yang dikaitkan. Jika sesuatu tempat diubah secara manual kepada nama panggilan, tempat tersebut boleh mengekalkan bentuk tersendiri. Permainan yang telah dieksport perlu dieksport semula untuk melihat perubahan.

Nama terjemahan sama dengan nama asal → Tukar kepada mod kekalkan nama asal versi lama

Selepas menapis, tanda hanya watak yang perlu ditukar dan kecualikan nilai senama manual yang perlu dikekalkan. Selepas disahkan, nilai senama tersebut akan dikosongkan, suis kekalkan nama asal akan dihidupkan dan terjemahan sedia ada di seluruh projek akan dikaitkan.

### Semakan perkaitan nama

Secara lalai, aplikasi menapis perkataan biasa berhuruf kecil seperti `you` dan `woman` sebelum menyemak nama yang sama. Bagi tulisan tanpa huruf besar dan kecil, aplikasi menyemak bentuk sapaan dan sempadan perkataan dalam bahasa tersebut.

Secara lalai, panggilan umum yang hanya muncul dalam terjemahan tidak memerlukan semakan baris. Aplikasi turut menyemak teks seterusnya untuk mengenal pasti kata ganti nama pada awal ayat. Jika panggilan itu nama watak, tandakannya sebagai kata nama khas.

Sesetengah keterangan, pekerjaan dan label media yang hanya muncul dalam terjemahan dikumpulkan mengikut watak. Semak contoh dan sahkan mod automatik untuk menyemak setiap baris. Tapis baris tertunda mengikut watak. Terjemahan yang sepadan secara unik boleh menghasilkan cadangan pautan bagi kata umum atau perbezaan huruf besar pada kata sandang. Semak sebelum mengesahkan. Nama yang dikenali dan hanya ditemui dalam terjemahan diserlahkan dengan warna jingga untuk semakan.

Semasa mencari perkataan yang mungkin merupakan nama baharu, aplikasi menapis kata tugas yang lazim, laungan yang ditulis sepenuhnya dengan huruf besar dan label umum. Bagi bahasa Jerman dan sistem tulisan yang tidak membezakan huruf besar dengan huruf kecil, aplikasi tidak bergantung pada huruf besar untuk mengenal pasti nama. Dalam «Watak dan sapaan», aplikasi membezakan nama pekerjaan daripada sapaan lain dan label umum berdasarkan bahasa sumber. Kata ganti nama dan sebutan untuk kumpulan tidak dikira sebagai nama pekerjaan.

Dalam gambaran keseluruhan, anda boleh membuka terus entri yang perlu dinilai. Jika beberapa watak memperoleh nama daripada pemboleh ubah yang sama, tentukan dalam «Watak dan sapaan» nama terjemahan yang digunakan dalam teks. Watak kekal berasingan.

1. Dalam **Boleh dipautkan terus**, pilih satu ayat di sebelah kiri dan bandingkan teks asal, terjemahan semasa serta kesan perkaitan di sebelah kanan. Selepas satu entri disahkan, tumpuan beralih secara automatik kepada entri seterusnya.
2. Dalam **Perlu pertimbangan**, lihat sebab dan konteks. Jika nama tersebut benar-benar merujuk kepada seorang watak, klik **Kaitkan secara manual**, pilih watak dan isi nama sebenar yang muncul dalam ayat. Hanya apabila serpihan yang sama muncul beberapa kali barulah anda perlu memilih kemunculan yang mana. Menyimpan akan menggantikan semua perkaitan bagi ayat tersebut. Untuk perkataan biasa atau nama panggilan yang tidak mahu dikaitkan, klik **Abaikan ayat ini**.
3. **Cadangan untuk diabaikan** memaparkan secara berpusat entri yang dinilai AI dengan keyakinan tinggi sebagai perkataan biasa, kata ganti nama atau penghilangan. Tandakan dan klik **Abaikan yang dipilih**. **Terdapat konflik** memaparkan terjemahan salah disyaki atau perkaitan tidak sah yang perlu disemak sebelum membuat keputusan.
4. **Petunjuk lain** mengandungi teks yang tidak sepadan dengan watak diketahui. **Diproses** membolehkan anda menyemak ayat yang telah dipautkan dan diabaikan. «Batalkan perkaitan dan abaikan» memulihkan terjemahan tersimpan.

Dalam 「Telah diproses」, tanda merentas halaman dan klik 「Buat asal pilihan」 untuk membatalkan perkaitan dan memulihkan terjemahan yang disimpan tanpa mengubah nama terjemahan dalam jadual watak.

Dalam **Telah diproses**, tapis **Diabaikan**, pilih ayat dan klik **Buat asal pengabaian**. Jika perkaitan asal masih sah dan teks tidak berubah, perkaitan asal akan dipulihkan. Bagi rekod lama yang tidak menyimpan perkaitan, watak yang tidak lagi sah atau teks yang telah diubah, teks semasa akan dikekalkan dan dipadankan semula.

Penandaan pada baris dikekalkan merentas halaman. Kotak semak pengepala hanya menukar pilihan halaman ini. «Pilih semua hasil penapisan» di sebelahnya merangkumi semua halaman. Sebelum memulakan semakan AI, semak bilangan entri yang dihantar, cara mengendalikan hasil sedia ada dan bajet Token dalam pilihan lanjutan. Semakan nama boleh menjana cadangan sahaja atau menggunakan hasil yang memenuhi syarat secara automatik. Membuat asal kelompok akan mengekalkan perubahan yang dibuat selepasnya.

- Jana cadangan sahaja
- Seimbang (disyorkan) · Hasil berkeyakinan tinggi digunakan secara automatik; selebihnya kekal sebagai cadangan atau menunggu pengesahan manual.
- Guna automatik · Menggunakan hasil secara automatik dalam batasan keselamatan sambil mengekalkan kelompok yang boleh dibuat asal.

Selepas kegagalan atau gangguan, semak tugas asal dalam Pusat Tugas terlebih dahulu. Jika boleh dicuba semula, hanya entri yang belum selesai dalam skop asal akan dilengkapi. Jika skop tidak dapat disahkan, kembali ke halaman asal dan pilih semula. Permintaan yang telah dihantar masih mungkin dikenakan caj.

## 5. Rentetan UI

![Rentetan UI](../screenshots/03-strings.png)

Mula menterjemah → Terjemah semua yang belum diterjemahkan / Terjemah penapis semasa / Terjemah halaman ini

- Dalam jadual, **klik terjemahan untuk membuka tetingkap suntingan berbilang baris** dan melihat teks asal pada masa sama. Enter menambah baris baharu. Klik Simpan atau tekan Ctrl/⌘+Enter untuk menyimpan. Jika penyimpanan gagal, draf dikekalkan dan Batal membuang suntingan ini.
- **Terjemah dan kosongkan pilihan berganda**. Penandaan pada baris dikekalkan merentas halaman. Kotak semak pengepala hanya menukar pilihan halaman ini. «Pilih semua hasil penapisan» di sebelahnya merangkumi semua halaman. Klik «Terjemahkan yang dipilih» dan sahkan. Hanya entri belum diterjemahkan dalam pilihan diproses dan terjemahan sedia ada dikekalkan. Untuk menterjemah semula, semak skop pilihan dahulu, kemudian klik «Kosongkan terjemahan yang dipilih» dan sahkan.
- **Cari dan ganti terjemahan**. Gantikan terjemahan secara literal dan peka huruf besar serta kecil dalam semua halaman yang sepadan dengan penapis semasa. Pratonton bilangan entri sepadan, bilangan kemunculan serta perbandingan sebelum dan selepas bagi 30 entri pertama, kemudian sahkan penggunaan. Teks asal tidak berubah. Perubahan pada terjemahan berkaitan selepas pratonton memerlukan pratonton baharu. Penggantian turut memadankan pemboleh ubah/penanda dalam terjemahan, jadi semak pratonton.
- Setiap baris mempunyai 「Terjemahan AI」 untuk menterjemah semula satu entri dan 「Konteks」 untuk melihat kedudukannya dalam kod sumber.

### Semakan teks terbenam

Tugas mencipta projek menunjukkan kemajuan imbasan teks terbenam dan pemadanan nama. Kedua-dua langkah selesai secara setempat tanpa memanggil model sebelum tugas tamat. Selepas kemas kini versi, aplikasi akan mengimbas teks terbenam di latar belakang menggunakan peraturan setempat secara automatik tanpa memanggil model. Lihat kemajuan dalam Gambaran Keseluruhan atau buka **Semakan Teks Terbenam** dari halaman Rentetan. Untuk projek lama dan projek yang kod sumbernya diubah secara manual, klik **Imbas semula**.

Selepas mengimbas semula projek lama, anda boleh menyemak teks tetap yang dihantar melalui beberapa skrip ke antara muka, seperti kandungan SMS, pilihan balasan dan tajuk senarai. Pastikan teks itu untuk paparan sebelum menggunakan hasil pengekstrakan. Argumen tetap ini hanya dimasukkan ke dalam jadual terjemahan. Kekalkan destinasi lompatan, nama sumber dan nilai yang digunakan dalam logik permainan. Imbasan tidak meliputi teks dalam imej.

1. Pilih teks di sebelah kiri. Bahagian kanan memaparkan asas penilaian, konteks kod sumber dan cara penggunaannya secara automatik. Tapis mengikut teks, fail atau jenis.
2. **Cadangan: ekstrak** boleh ditambah merentas halaman mengikut hasil penapisan. **Perlu penilaian** menyokong pemprosesan manual atau semakan awal AI apabila diperlukan. Teks yang hanya digunakan untuk sumber atau logik serta dinilai perlu dilangkau dikumpulkan dalam **Cadangan: langkau**. **Risiko** mungkin mengandungi kegunaan paparan dan logik, jadi semak kod sumber. Entri ditanda boleh dilangkau atau ditambah ke senarai menunggu penggunaan merentas halaman. Peringatan tambahan dipaparkan apabila item berisiko ditambah.
3. **Tambah untuk digunakan** dan **Langkau** disimpan secara automatik. Buka **Menunggu penggunaan** untuk menyemak senarai atau mengalih keluar calon. Mengklik **Gunakan pengekstrakan** memproses semua item menunggu penggunaan tanpa mengikut penapis. Entri baharu muncul pada halaman rentetan selepas tugas berjaya.
4. Dalam **Diproses**, tapis mengikut diekstrak atau dilangkau, tandakan dan klik **Buat asal yang dipilih**. Pilihan bercampur dan tindakan merentas halaman disokong. Membuat asal pengekstrakan membina semula jadual terjemahan sambil mengekalkan rentetan dan terjemahan sedia ada. Teks sama mungkin masih digunakan di lokasi lain.

Padanan jadual terjemahan mengekalkan skrip asal. Penanda terjemahan kod sumber dan templat teks dinamik hanya ditulis semula dalam salinan eksport. Semakan AI akan menghantar calon dan kod sumber berkaitan; skop akan disahkan sebelum digunakan.

## 6. Dialog

![Dialog](../screenshots/04-dialogue.png)

Dalam 「Mula Menterjemah」, pilih halaman ini, hasil tapisan, semua yang belum diterjemahkan atau watak tertentu. Tandakan dan gunakan 「Terjemah pilihan」 untuk melengkapkan entri yang belum diterjemahkan sahaja. Klik terjemahan untuk menyunting secara manual dan tekan Ctrl/⌘+Enter untuk menyimpan.

Nama dan analisis watak boleh dilengkapi secara berperingkat. Anda boleh menterjemah tanpa menyiapkan semua watak. Tetapkan nama terjemahan watak utama dahulu untuk mengurangkan ketidakkonsistenan.

### Mod terjemahan

- Mendalam · Kesan penuh: ciri watak + pengekstrakan istilah + panduan gaya + konteks (kualiti diutamakan)
- Ringan · Glosari + jadual nama + cadangan terjemahan sahaja
- Pukal sahaja · Memproses kelompok semasa sahaja tanpa menyertakan rujukan tambahan.

### Panduan gaya

Buka panduan gaya dalam «Lain-lain» untuk menulis keperluan secara manual atau meminta AI menjananya daripada sampel dialog. Selepas disimpan, hidupkan suis panduan gaya dalam «Halus» supaya ia dihantar bersama permintaan.

### Halus

- **Bilangan dialog rujukan** boleh ditetapkan dari 0 hingga 200. Nilai 0 tidak menyertakan dialog rujukan. Terjemahan satu ayat mengambil sehingga bilangan yang ditetapkan sebelum dan selepas, manakala kelompok hanya mengambil konteks sebelum entri pertama. Bilangan dikurangkan apabila ruang tidak mencukupi.
- **Bilangan ayat setiap kelompok** dilaraskan secara automatik mengikut tetingkap konteks, had output dan panjang teks sebenar.

- **Konteks** memaparkan tag skrip dan konteks sebelum serta selepas ayat untuk membantu menilai nada.

Memilih 「Berhenti selepas kelompok ini」 akan menunggu permintaan yang telah dihantar kembali dan menyimpan hasilnya tanpa memulakan kelompok baharu atau cuba semula. 「Henti serta-merta」 akan memutuskan permintaan, tetapi penyedia perkhidmatan masih mungkin mengenakan caj.

Selepas kegagalan atau gangguan, semak tugas asal dalam Pusat Tugas terlebih dahulu. Jika boleh dicuba semula, hanya entri yang belum selesai dalam skop asal akan dilengkapi. Jika skop tidak dapat disahkan, kembali ke halaman asal dan pilih semula. Permintaan yang telah dihantar masih mungkin dikenakan caj.

Jika aliran respons terputus semasa terjemahan kelompok dialog atau teks antara muka, aplikasi akan mencuba semula secara automatik. Setiap permintaan mempunyai maksimum 3 percubaan termasuk yang pertama dan mungkin dikenakan caj berulang. Tugas berhenti jika masa menunggu bahagian pertama atau seterusnya tamat.

## 7. Glosari

![Glosari](../screenshots/05-glossary.png)

Selepas glosari diaktifkan, istilah berkaitan boleh dirujuk oleh terjemahan seterusnya. Mengubah istilah tidak akan menulis semula terjemahan sedia ada.

- **Tambah**　Teks asal (wajib) · Terjemahan · Sumber teks (Dialog / Rentetan UI / Tidak dinyatakan)
- **Cara ditambah**　AI / Manual / Import / Semakan nama watak
- **Carian** menggunakan carian kabur mengikut teks asal/terjemahan. Pengepala «Teks asal», «Terjemahan», «Cara ditambah» dan «Masa penciptaan» boleh diklik untuk mengisih.
- **Klik terjemahan untuk menyunting** membetulkan istilah yang diterjemahkan dengan tidak tepat oleh AI. Perubahan digunakan serta-merta dalam terjemahan berikutnya.
- **Padam** memerlukan pengesahan kedua.

Penandaan pada baris dikekalkan merentas halaman. Kotak semak pengepala hanya menukar pilihan halaman ini. «Pilih semua hasil penapisan» di sebelahnya merangkumi semua halaman.

- **Kosongkan terjemahan yang dipilih**　Hanya terjemahan yang dipilih dikosongkan. Teks asal, sumber teks dan cara ditambah dikekalkan.
- **Padam entri yang dipilih**: akan memadam entri yang dipilih beserta terjemahannya secara kekal dan tidak boleh dibuat asal.

## 8. Eksport / Import

Bar alat bagi empat halaman, iaitu terjemahan dialog, terjemahan rentetan, terjemahan nama watak dan glosari, mempunyai butang **Eksport** dan **Import**. Halaman dialog/rentetan/nama turut mempunyai **Import daripada projek lain** (lihat di bawah).

**Eksport**. Tandakan kandungan eksport daripada empat kategori yang boleh digabungkan. Jenis halaman semasa ditandakan terlebih dahulu. Pilih format dan lajur eksport. Fail disimpan dalam `exports/<nama projek>/` dan boleh dimuat turun atau dibuka foldernya secara terus dalam dialog.

- **Excel (.xlsx)**: satu lembaran kerja bagi setiap kategori, pengepala tebal dan baris pertama dibekukan
- **Word (.docx)**: satu bahagian dan satu jadual bagi setiap kategori
- **Word terjemahan (.docx)** hanya mengandungi teks asal, satu entri setiap baris, tanpa kandungan lain. Hantar kepada penterjemah, kemudian import semula (lihat Import di bawah).
- **Teks (.txt)**: teks biasa mengikut bahagian, boleh terus dibuka dengan Notepad Windows
- **JSON (.json)**: data berstruktur yang boleh diproses oleh program atau diimport semula

Pada halaman Dialog/Rentetan, anda juga boleh memilih 「Hasil penapisan semasa sahaja」 untuk mengeksport mengikut penapis/watak/carian semasa.

**Import**. Selepas fail dipilih, data ditulis semula dan bilangan setiap jenis entri yang ditulis semula dipaparkan bersama bilangan yang tidak sepadan.

- **JSON** (format yang dieksport oleh alat ini) dipadankan mengikut teks asal tanpa mengira susunan. Semua entri dengan teks asal sama ditulis semula dan istilah yang tiada dalam pangkalan data ditambah secara automatik.
- **Word terjemahan**. Penterjemah menggantikan teks asal pada setiap baris dengan terjemahan, kemudian mengimportnya semula. Baris dipadankan satu demi satu dengan entri pangkalan data mengikut turutan. **Jenis kandungan dan skop yang dipilih semasa import mesti sama sepenuhnya seperti semasa eksport.** Ralat dipaparkan jika bilangan baris tidak sepadan. Baris yang sama dengan teks asal dianggap belum diterjemahkan dan dilangkau. ⚠️ Memilih jenis atau skop yang salah menyebabkan terjemahan tidak sepadan, jadi sahkan dahulu sebelum import.

**Import daripada projek lain** pada halaman dialog/rentetan/nama berguna apabila permainan dalam siri sama atau versi dibuat semula mempunyai banyak teks berulang. Gunakan terus terjemahan siap daripada projek lain melalui tiga langkah, iaitu pilih projek sumber dan jenis kandungan → pratonton kumpulan → sahkan import.

- **Boleh diimport terus** ialah entri belum diterjemahkan dalam projek semasa dan ditanda secara lalai.
- **Konflik** bermaksud terjemahan kedua-dua pihak berbeza. Bandingkan satu demi satu (teks asal / terjemahan semasa / terjemahan projek sumber) dan pilih «Gunakan sumber» atau «Kekalkan semasa». Butang operasi pukal tersedia.
- **Padanan disyaki** ialah teks asal serupa tetapi mempunyai perbezaan ketara, selain perubahan nama pemboleh ubah atau penanda. Peratus persamaan dipaparkan dan **pengesahan manual sentiasa diperlukan**. Entri tidak diimport secara lalai.
Entri dengan terjemahan sama dilangkau secara automatik. Import dilakukan dalam dua langkah. Selepas pratonton selesai, jika data projek telah berubah, jana semula pratonton sebelum mengesahkan.

## 9. Graf cabang cerita

![Graf cabang cerita](../screenshots/09-story-graph.png)

> ⚠️ **Ciri eksperimen belum disahkan sepenuhnya dan ketepatannya tidak dapat dijamin.** Graf cerita dijana melalui penghuraian statik skrip dan ringkasan AI. Lompatan dinamik dalam permainan kompleks, seperti beg peristiwa dan navigasi berprogram, hanya boleh dipulihkan melalui kaedah statik dan **hasil mungkin tidak sepadan dengan cerita sebenar permainan**, termasuk cabang tertinggal, padanan adegan salah dan penilaian akhir tidak tepat. Halaman ini hanya untuk rujukan semasa menterjemah dan jangan gunakan sebagai sumber fakta cerita.

Menghuraikan skrip permainan secara statik dan menyusun cerita sebagai graf mengikut adegan. Setiap adegan ialah kad dengan tajuk ringkasan AI, imej kecil adegan, watak yang muncul dan warna kemajuan terjemahan, iaitu hijau = lengkap diterjemahkan / kuning = separa / kelabu = belum diterjemahkan. Garis antara kad mewakili lompatan cerita.

- **Bina graf cerita** menggunakan penghuraian statik, ringkasan AI setiap adegan dan gabungan imej kecil. Pembinaan pertama mengambil masa lebih lama. **Bina semula** ialah pembinaan penuh dengan analisis semula AI, manakala **Kemas kini tambahan** hanya melengkapkan kandungan baharu tanpa menjalankan semula AI.
- **Kembangkan setiap peringkat**. Klik `+` di sebelah kanan kad untuk mengembangkan cabang berikutnya. **Carian** tajuk, ringkasan atau penanda mengembangkan laluan terpendek secara automatik apabila sepadan. **Lompat ke akhir cerita** membolehkan pilihan daripada senarai juntai bawah dan graf menumpukan paparan serta mengembangkan laluan secara automatik.
- **Tapis mengikut fail** ialah penapisan sahaja. Suis **Lompatan belum selesai** menentukan sama ada garis lompatan dinamik yang tidak dapat dipastikan melalui penghuraian statik dipaparkan.
- **Tukar lakaran kecil**: setiap adegan mempunyai beberapa calon bingkai yang boleh dipilih secara manual pada kad

**Pemaparan enjin (eksperimen)** menggunakan suis di bahagian atas halaman dan dikongsi dengan halaman graf hubungan watak. Menghidupkannya di satu tempat menghidupkannya di kedua-duanya.

> ⚠️ **Pemaparan enjin menjalankan kod permainan**, jadi aktifkan hanya untuk permainan yang dipercayai. Permainan dengan permulaan yang diubah suai secara mendalam mungkin gagal dipaparkan atau menghasilkan imej tidak lengkap. Kegagalan **dilaporkan dengan jelas** tanpa peralihan senyap. Mematikan suis kembali kepada penggabungan Pillow dan fungsi lain tidak terjejas.

## 10. Graf hubungan watak

![Graf hubungan watak](../screenshots/10-relations.png)

> ⚠️ **Ciri eksperimen belum disahkan sepenuhnya dan ketepatannya tidak dapat dijamin.** Hubungan disimpulkan oleh AI daripada dialog dan **mungkin tidak sepadan dengan hubungan sebenar dalam permainan** kerana penilaian tertinggal, keputusan salah atau berat sebelah, untuk rujukan sahaja.

- **Jana graf hubungan dengan AI** menggunakan bacaan menyeluruh dialog untuk menyimpulkan hubungan watak, dengan warna mengikut legenda kategori. Menyokong penapisan mengikut **puak** dan suis garis **kemunculan bersama**.
- **Jana semula dengan AI** menggantikan hasil automatik sebelumnya dan **hubungan yang ditambah secara manual dikekalkan**.
- **Tambah hubungan** melengkapkannya secara manual. Klik avatar watak untuk membuka kad watak dengan imej watak, bilangan dialog dan senarai hubungan. Avatar imej watak boleh ditukar secara manual daripada calon.
- Suis **Pemaparan enjin (eksperimen)** dikongsi dengan halaman graf cerita. Apabila dihidupkan, imej watak dipaparkan oleh kotak pasir enjin. Hidupkan hanya untuk permainan yang dipercayai dan matikan suis jika gagal.

## 11. Eksport permainan

Jika nama lalai untuk medan kosong dikenal pasti, hanya nama itu diterjemahkan. Nama yang ditaip pemain dikekalkan. Terjemahkan nama lalai dan eksport semula. Dalam simpanan lama tanpa rekod pilihan, nama yang ditaip sama seperti nama lalai juga mungkin dipaparkan dalam terjemahan.

- **ZIP berstruktur asal**　Jika berjaya, fail dengan nama sama diganti.
- **Pakej mengikut platform**　Pilih sekurang-kurangnya satu platform (PC / macOS / Android). Pakej disimpan mengikut kelompok dan platform.
- **Semakan sebelum eksport → Pratonton eksport**　Pembaikan automatik boleh mengubah terjemahan dan mengenakan caj model.

Semasa mengeksport untuk Android, muat turun dikira dalam kemajuan keseluruhan. Jumlah data yang dipindahkan dipaparkan di atas bar. Jika jumlah saiz tidak diketahui, hanya jumlah data yang diukur semasa muat turun dipaparkan tanpa peratusan. Semasa menyalin, membina pakej dan menyemak sumber APK, jumlah data yang telah diproses dipaparkan di atas bar yang sama. Semasa menandatangani dan mengesahkan tandatangan, masa yang berlalu dipaparkan dalam saat.

Ekstrak keseluruhan ZIP Android dan pasang APK mengikut README.txt. Pada pelancaran pertama, pilih folder atau semua fail .rtdata serentak. Panduan pemasangan dan arahan pemilihan bahagian dalam aplikasi menggunakan bahasa sasaran projek. Pemilih fail sistem menggunakan bahasa peranti.

![Eksport permainan](../screenshots/06-export.png)

**Selesaikan konflik nama sama** · Ditanda → Terjemah semula dengan AI → Sahkan → Simpan

Hanya draf dijana. Caj mungkin dikenakan.

Betulkan pemboleh ubah atau penanda yang rosak satu demi satu, kerana teks asal bagi entri ini akan dikekalkan semasa eksport. Jika terjemahan bercanggah dengan istilah atau nama watak bernama sama, terjemahan entri digunakan.

Semakan terjemahan → Nama watak / Rentetan / Dialog → Semak terjemahan → Simpan

Teks asal: `%dHP` · Kesalahan `HP` · Semak terjemahan `%d HP`

### Cara penukaran bahasa

- **Bahasa sasaran lalai** memulakan permainan buat kali pertama dalam bahasa dipilih tanpa menambah butang.
- **Penanda terapung** memaparkan butang bahasa asal serta sasaran yang boleh diseret di penjuru kiri atas menu utama dan antara muka tetapan, tanpa mengubah antara muka permainan sendiri. Kedudukan selepas diseret diingat.
- **Butang terbenam** menambah butang pada antara muka tetapan permainan sendiri. Pilihan ini tidak tersedia jika lokasi suntikan tidak ditemui dalam permainan.
Jika permainan sudah mempunyai butang penukaran bahasa sendiri, **Bahasa sasaran lalai** dan **Penanda terapung** kedua-duanya tidak boleh dipilih. Semak sama ada menu asal boleh bertukar kepada terjemahan baharu.

Untuk projek daripada sumber macOS, anda boleh menanda **Dengan shell aplikasi macOS** yang ditanda secara lalai. Selepas diekstrak, pakej eksport ialah `.app` yang boleh dijalankan dengan klik dua kali. Jika tidak ditanda, pakej hanya mengandungi projek permainan seperti versi PC.

### Mula mengeksport

1. Isi terjemahan dialog/rentetan
2. Tulis blok gantian `translate python` nama watak
3. Tambah pemetaan fon bagi terjemahan mengikut 「Konfigurasi Fon」
4. Tambah pilihan penukaran bahasa mengikut kaedah yang dipilih

Ralat kompilasi akan diperiksa semasa eksport. Pembaikan automatik mungkin memanggil model, menulis semula terjemahan atau melangkau teks terbenam yang bermasalah. Jika masih gagal, semak skrip yang berkenaan berdasarkan log tugas.

Fail `.rpy` hasil penyahkompilan dialih keluar secara automatik dan pakej eksport menjalankan bytecode skrip asal permainan. Fail terjemahan dikompilkan oleh enjin permainan ketika dimulakan buat kali pertama. Projek yang dicipta oleh versi lama aplikasi tidak mempunyai sandaran ini. Pakej eksport membawa bytecode yang dikompilkan semula oleh SDK dan halaman eksport serta log tugas memaparkan notanya.

**ZIP berstruktur asal**　ZIP output berada di `exports/<nama projek>/<nama projek>-translated.zip`. Ekstrak untuk menjalankannya dan klik «Buka folder eksport» pada halaman untuk pergi terus ke folder.

Semak contoh bahasa sasaran dan amaran aksara tiada dahulu. Pratonton hanya menyemak sebahagian aksara. Selepas eksport, semak pemisahan baris, susun atur kanan ke kiri, huruf bersambung, pemotongan menu dan kesan bertukar kembali kepada permainan asal.

## 12. Kemas kini versi / Baiki projek

### Kemas kini versi

Simpan perubahan, tutup tab projek dan cari projek dalam pustaka projek di laman utama.

Pilih versi baharu permainan dalam folder atau ZIP. Terjemahan, nama watak, istilah dan panduan gaya sedia ada dikekalkan. Teks diterjemahkan diwarisi secara automatik berdasarkan teks asal dan hanya teks baharu atau berubah perlu diterjemahkan. Sandaran automatik dibuat sebelum kemas kini dan boleh digunakan untuk kembali kepada keadaan sebelumnya.

Anda boleh mengemas kini menggunakan versi permainan yang sama untuk platform lain. Semak pakej projek sebelum berkongsi kerana teks asal yang dibuang dan terjemahannya masih disimpan. Terjemahan dipulihkan secara automatik hanya jika teks asal muncul semula dalam unit skrip dan lapisan bahasa yang sama dengan satu padanan sahaja.

Pengurusan Projek → Laporan Kemas Kini

### Naik taraf dan berundur

Sebelum menaik taraf perisian, eksport pakej projek, hentikan perkhidmatan latar belakang, kemudian salin keseluruhan folder data. Simpan sandaran permainan luaran secara berasingan. Untuk kembali ke versi lama, buka salinan sebelum naik taraf dengan versi lama dan simpan secara berasingan terjemahan yang terhasil dalam versi baharu.

Bahasa boleh dipilih secara manual semasa pemasangan. Kali pertama, bahasa paparan Windows digunakan secara lalai dan bahasa Inggeris digunakan jika tiada padanan. Naik taraf mengekalkan pilihan terakhir secara lalai dan penyahpasangan menggunakan bahasa pemasangan. Penyahpasangan Windows mengekalkan data secara lalai. Semasa penyahpasangan interaktif, anda boleh mengesahkan pemadaman data aplikasi dalam folder yang dipaparkan, termasuk projek dan sandaran setempat. Penyahpasangan senyap sentiasa mengekalkan data.

**Windows · v0.1.0–v0.5.16**　Penyahpasang Windows pada versi ini akan memadam keseluruhan folder pemasangan. Sila simpan data dan sandaran di luar folder tersebut.

Selepas naik taraf, semak folder data sebenar dalam 「Konfigurasi Laluan」 terlebih dahulu, kemudian periksa terjemahan, bilangan watak dan kapasiti model. Jika watak hilang atau pengecam lapisan terjemahan hanya berbeza pada huruf besar/kecil, simpan kedua-dua salinan sebelum dan selepas naik taraf serta hentikan penulisan pukal buat sementara waktu.

Apabila membuka projek lama buat pertama kali, semak bahasa sasaran dan lapisan penulisan terlebih dahulu. Mengesahkan bahasa tidak akan menukar terjemahan. Pratonton entri yang terjejas sebelum memutuskan sama ada untuk memindahkan, mengarkibkan atau memulihkan.

### Baiki projek

Struktur pangkalan data dipindahkan secara automatik apabila projek dibuka tanpa memerlukan permainan asal. Naik taraf perisian biasa tidak memerlukan pembaikan. Projek yang dijana sebelum v0.5.12 atau tanpa rekod versi mungkin menggunakan susun atur sumber lama dan Gambaran Keseluruhan akan mencadangkan uji lari. Jika permainan asal tidak ditemui, anda boleh terus menterjemah, mengeksport pakej projek sebagai sandaran terlebih dahulu, kemudian mengeksport permainan untuk ujian. Kod bait asal dan susun atur pakej sumber yang tidak disimpan dalam projek lama tidak boleh dipulihkan daripada terjemahan. Jika permainan yang dieksport berjalan tidak normal, utamakan penggunaan sandaran yang dikaitkan atau dapatkan semula permainan asal versi yang sama sebelum membaiki.

Anda juga boleh mengklik «Baiki projek» bagi projek berkaitan pada halaman pengurusan projek pada bila-bila masa atau klik terus «Baiki projek» dalam «Tindakan projek» pada gambaran keseluruhan. Pilih **folder atau ZIP permainan asal**. Versi permainan boleh kekal sama dan jangan gunakan permainan yang dieksport oleh alat ini. Terjemahan, nama watak, istilah dan panduan gaya sedia ada dikekalkan tanpa mencipta projek baharu atau menterjemah semula semua kandungan. Pembaikan dan kemas kini versi menggunakan mekanisme sandaran, pewarisan dan pemulihan apabila gagal yang sama.

## 13. Tetapan arahan

Bahasa antara muka menentukan set arahan yang digunakan pada masa ini. Ruang kerja membolehkan anda melihat pratonton templat bahasa lain, menyalin ke draf, mengimport/mengeksport templat tunggal serta melihat sejarah mengikut bahasa. Sebelum menyimpan, semak bahasa suntingan dan skop projek. Peraturan bahasa sasaran dikongsi merentas semua bahasa antara muka. Menukar bahasa tidak akan menterjemah secara automatik atau memadam templat tersuai sedia ada.

`[[target_language]]` akan diisi dengan bahasa sasaran projek dan `[[target_language_rules]]` akan diisi dengan peraturan tersendiri bagi bahasa tersebut. Masuk ke kategori 「Peraturan Bahasa」 untuk mencari, menyunting, membandingkan atau memulihkan peraturan bagi sesuatu bahasa. Menukar bahasa pratonton luar talian hanya menjejaskan contoh dan tidak mengubah projek.

Apabila templat tersuai lama yang kekurangan pemboleh ubah sasaran digunakan buat pertama kali, program akan berhenti seketika dan menyenaraikan item yang hilang. Anda boleh menyuntingnya, menggunakan salinan templat terbina dalam untuk projek ini sahaja, mengesahkan untuk terus menggunakannya, atau membatalkan. Jika terus digunakan, teks lama dikekalkan seperti asal dan pemboleh ubah yang hilang tidak akan dimasukkan secara automatik. Selepas menyimpan pilihan, mulakan semula operasi. Pengesahan semula mungkin diperlukan jika kandungan atau sumber templat berubah.

Tugas berjadual membaca peraturan daripada projek milik tugas tersebut. Apabila menemui templat yang belum disahkan, permintaan model tidak akan dihantar kali ini. Semak status terakhir dalam Pusat Tugas, buka projek berkaitan untuk memulakan operasi yang sama secara manual dan semak templat.

- **Templat tugas terjemahan** boleh disunting secara terus. Tulis arahan tetap dan format output dahulu, kemudian letakkan bahan rujukan dan teks asal pada bahagian akhir.
- **Templat protokol** memerlukan anda mengklik 「Buka kunci suntingan lanjutan」 terlebih dahulu. Jika pemboleh ubah wajib atau penanda tetap tiada, betulkan mengikut makluman sebelum menyimpan.
- **Peraturan baca sahaja** termasuk alat penghantaran terjemahan kelompok, alat semakan terperinci, perlindungan penanda nama watak dan ujian sambungan. Alat ini tidak boleh diganti melalui import dan tidak terjejas oleh pemulihan lalai.

Klik «Pratonton permintaan» untuk melihat mesej dan alat bagi sampel sintetik. Pratonton dijalankan setempat tanpa menggunakan teks permainan atau menghantar permintaan kepada model. Input dan awalan sepunya berterusan dianggarkan daripada dua sampel. Rujuk statistik penggunaan dan bil penyedia untuk cache hit dan kos sebenar. Pertanyaan susulan tidak menyertakan respons model di tengah perbualan.

Sebelum menyimpan, bandingkan perbezaan dengan teks terbina dalam, global atau projek. Eksport JSON menyertakan draf semasa, jadi berhati-hati dengan kandungan tersuai. Import mengesahkan ID dan versi templat. Import dan pemulihan sejarah hanya menggantikan kandungan ruang penyuntingan. Klik «Simpan» untuk menggunakan perubahan. Bagi setiap templat, 10 versi tersuai terakhir yang diganti atau dikosongkan disimpan pada peringkat global dan projek semasa pada komputer ini. Jika tetingkap lain telah membuat perubahan atau projek bertukar, eksport draf dahulu sebelum memuat semula.

- **Global (semua projek)** berkuat kuasa untuk semua projek
- **Projek ini** hanya berkuat kuasa untuk projek semasa dan mengatasi tetapan global. Entri yang tidak ditindih masih menggunakan tetapan global.

### Penanda tetap

Mengubah protokol mungkin menjejaskan penghuraian dan cache. Kekalkan pemboleh ubah wajib dan penanda tetap sebelum menyimpan.

- `[[x]]` **Suntikan sahaja** memasukkan nilai `x` secara terus. Jika kosong, ia dibiarkan kosong dan teks di sekeliling dihantar seperti biasa.
- `[[?x]]` menandakan perenggan pilihan. Jika nilainya kosong, seluruh perenggan beserta satu baris kosong akan hilang.
- Baris ulasan `#` digugurkan secara automatik sebelum dihantar kepada AI

Gunakan pemisah baris biasa dalam templat dan penanda tidak mengubah susun atur. Klik butang pemegang tempat di bawah untuk menyisipkan penanda pada kedudukan kursor. Memadam pemegang tempat menyebabkan kandungan berkaitan tidak lagi disuntik, jadi beri perhatian kepada gesaan pengesahan draf.

## 14. Log aplikasi

Laman utama → Tetapan → Log aplikasi

Dalam 「Log Aplikasi」, cari log dalam tempoh penyimpanan dan tapis mengikut tahap serta modul. Klik peristiwa pada garis masa atau senarai untuk melihat butiran. Hidupkan 「Ikut log terkini」 untuk muat semula secara automatik.

Log aplikasi disimpan secara setempat mengikut hari. Tempoh lalai ialah 30 hari dan boleh dilaraskan dalam Tetapan Log.

Memendekkan tempoh penyimpanan akan memadam log aplikasi yang tamat tempoh dan tidak boleh dibuat asal.

Dalam 「Tetapan Log」, anda boleh melihat folder log, mengeksport pakej diagnostik tanpa maklumat sensitif atau mengaktifkan log terperinci buat sementara waktu. Log terperinci akan dimatikan secara automatik apabila perkhidmatan dimulakan semula. Suis ini tidak menjejaskan rekod panggilan model.

Garis masa bagi log aplikasi dan log permintaan menyokong zum menggunakan roda tetikus, menggerakkan paparan dengan menyeret dan menatal dengan Shift. Gunakan kekunci anak panah untuk memilih peristiwa, kemudian klik «Lokasi» untuk kembali kepada item dipilih.

## 15. Tugas berjadual

Jalankan tugas secara automatik pada masa ditetapkan. Kegunaan lazim ialah terjemahan pukal semasa penyedia model menawarkan harga rendah. Tetapkan sebelum tidur dan semak hasilnya keesokan harinya. Cipta melalui «Laman utama → Aliran Kerja → Tugas berjadual» di bar sisi dengan parameter sama seperti pelaksanaan terus, termasuk skop terjemahan, mod nama watak dan pilihan eksport. Tentukan **projek sasaran** kerana pada masa ditetapkan sumber dibina dan dijalankan secara berasingan untuk projek tersebut tanpa bergantung pada projek yang sedang dibuka dalam antara muka.

Apabila nama projek ditukar, jadualnya menggunakan nama projek baharu dan dijeda. Anda boleh mengaktifkannya semula selepas menyemaknya. Apabila projek dipadamkan, jadualnya tidak lagi sah. Projek baharu dengan nama yang sama tidak mewarisi jadual tersebut.

- **Kira detik** menetapkan kelewatan mengikut minit, jam atau hari. Tugas dinyahaktifkan secara automatik selepas dijalankan sekali.
- **Masa tertentu** dicetuskan sekali pada masa ditetapkan atau ditetapkan sebagai **ulang setiap hari**.
- **Tempoh harian** bermula secara automatik dalam tetingkap `HH:MM–HH:MM` setiap hari, termasuk merentas tengah malam seperti `23:00–05:00`. **Tugas yang sedang berjalan dibatalkan secara automatik apabila tempoh tamat** selepas kelompok semasa selesai. Pilih sekali sahaja atau ulang setiap hari.

- Masa atau tempoh yang terlepas **tidak dijalankan kemudian** dan dilangkau jika komputer tidak dihidupkan atau perkhidmatan tidak berjalan.
- Tugas yang dicetuskan masuk ke pusat tugas. Kemajuan, kegagalan dan pengesahan semuanya dikendalikan di sana. Tugas yang memerlukan pengesahan manual, seperti pengekstrakan teks terbenam, kekal dalam status «Menunggu pengesahan» dalam pusat tugas.
- Anda boleh menjadualkan 15 jenis tugas. Imbasan automatik teks terbenam hanya menggunakan peraturan setempat, tanpa memanggil model atau meminta pengesahan. Semakan hanya melibatkan sandaran permainan asal yang sudah dipautkan kepada projek sasaran.
- Jenis tugas disokong ialah terjemahan pukal dialog/UI, terjemahan nama dan analisis watak secara berasingan atau bersama, eksport permainan, pengekstrakan teks terbenam, pembinaan semula sumber teks UI, pembinaan graf cerita/hubungan, eksport pakej projek dan percubaan semula entri gagal.

Tugas berjadual membaca peraturan daripada projek milik tugas tersebut. Apabila menemui templat yang belum disahkan, permintaan model tidak akan dihantar kali ini. Semak status terakhir dalam Pusat Tugas, buka projek berkaitan untuk memulakan operasi yang sama secara manual dan semak templat.

## 16. Sambungan MCP

![Sambungan MCP](../screenshots/12-mcp.png)

Hidupkan pada halaman «Tetapan → Akses MCP» di sebelah kiri. Contoh titik akhir ialah

```
http://127.0.0.1:7861/mcp/
```

Pemboleh ubah persekitaran `PORT` menetapkan port pilihan perkhidmatan setempat (nilai lalai 7861). MCP menggunakan port sebenar perkhidmatan setempat. Jika alamat berubah, salin URL MCP yang baharu daripada tetapan dengan satu klik dan kemas kini URL dalam klien luaran.

Bagi klien MCP umum, pilih `Streamable HTTP` untuk transport dan isi alamat semasa yang dipaparkan dalam tetapan sebagai URL. Jika token ditetapkan, sertakan pengepala permintaan `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Skop alat

「Terpilih」 menyediakan alat aliran kerja peringkat tinggi secara lalai. 「Penuh」 turut membolehkan penggunaan alat yang dijana berdasarkan API.

Selepas menukar skop, sambung semula klien untuk memuat semula senarai alat.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Aliran kerja tugas panjang

1. Panggil alat `start_*` dan terima `{job_id}`.
2. Panggil `wait_job(job_id)` untuk menunggu. Had lalai ialah 60 saat dan tempoh menunggu boleh dilanjutkan.
3. Jika `waiting_input` dikembalikan, seperti pengesahan terjemahan sedia ada atau semakan teks terbenam, bina jawapan berdasarkan `question.type`, panggil `answer_job` dan teruskan `wait_job`.
4. `succeeded` → `result` → `path` / `download_url`

### Operasi berbahaya dan keselamatan

- Memadam projek dan import secara menimpa memerlukan `confirm=true` secara eksplisit. Jika tidak, alat menolak tindakan dan menerangkan akibatnya.
- Titik akhir MCP hanya mendengar pada komputer setempat dan token pilihan hanya mengesahkan `/mcp`. **`/api` tidak disekat** kerana WebUI dan proses lain pada komputer ini masih boleh menyambung terus kepada API dengan tahap kepercayaan yang sama seperti apabila MCP tidak didayakan.
- Selepas token ditetapkan, permintaan tanpa `Bearer` yang betul mengembalikan `401`. Permintaan dengan pengepala `Origin` pelayar sentiasa ditolak untuk menghalang laman web berniat jahat daripada mengakses MCP setempat.

## 17. Fon dalam perisian

Perisian tidak menyertakan fon. Sila tambah fon yang menyokong aksara terjemahan dan dibenarkan untuk diedarkan.

- Senarai memaparkan semua fon dalam perisian, termasuk nama, format, saiz dan lokasi. Pratonton setiap fon sistem menggunakan teks contoh dalam bahasa antara muka aplikasi semasa.
- **Tambah fon**. Pilih fail `.ttf`, `.otf` atau `.ttc` pada komputer dan beberapa fail boleh dipilih sekali gus. Fon disimpan dalam folder `fonts` di bawah folder data.
- **Padam**. Fon dalam folder data boleh dipadam. Jika digunakan sebagai fon pengganti oleh projek, projek berkaitan disenaraikan dahulu dan pemadaman memerlukan pengesahan. Fon dalam folder program tidak boleh dipadam.
- Bagi fon yang tidak dapat dipaparkan secara langsung oleh pelayar, termasuk `.ttc`, sistem mencuba pratonton imej daripada enjin. Tidak semua glif dijamin dipaparkan. Fon ini masih boleh digunakan sebagai pengganti semasa eksport.

Sekurang-kurangnya satu fon mesti wujud dalam perisian semasa mengeksport permainan. Jika tiada, eksport dihentikan dengan pemberitahuan.

## 18. Konfigurasi fon

Konfigurasi fon projek dan pratonton eksport yang mempunyai fail fon memaparkan bahasa sasaran dan bahasa antara muka bersama-sama, sekali sahaja jika kedua-duanya sama. Jika bahasa asal permainan diketahui dan berbeza daripada kedua-duanya, tetapan fon projek turut memaparkan sampel teks dalam bahasa tersebut. Pratonton hanya memaparkan sebahagian aksara. Semak dahulu contoh dan amaran aksara tiada. Selepas eksport, semak pemisahan baris, susun atur kanan ke kiri, huruf bersambung, pemotongan menu dan kesan bertukar kembali kepada permainan asal.

Di sini anda menentukan penggantian bagi setiap fon permainan semasa eksport. Konfigurasi disimpan dalam projek dan perubahan hanya berkuat kuasa selepas eksport semula.

- **Fon pengganti lalai** menggantikan setiap fon yang dikesan dengan fon ini secara lalai semasa eksport.
- **Fon dikesan** datang daripada tiga sumber, iaitu fon terbina dalam enjin, fail fon dalam folder permainan dan fon dalam pakej permainan. Setiap baris memaparkan pratonton fon asal, pilihan pengganti dan pratonton selepas penggantian.
- Setiap fon boleh menggunakan salah satu daripada tiga cara berikut.
- **Ikuti fon lalai** menggunakan fon pengganti lalai yang dipilih di atas.
- **Jangan ganti** mengekalkan fon asal permainan dan sesuai apabila fon asal sudah mengandungi glif yang diperlukan.
- **Fon khusus** menggunakan fon lain dalam perisian.
- Apabila cara skrip permainan merujuk fon tidak sepadan dengan nama fail, seperti huruf besar dan kecil berbeza atau mempunyai garis miring pada permulaan, penggantian tetap dilakukan dengan betul semasa eksport.

Jika tiada fail fon boleh dipratonton, halaman menyatakannya secara terus. Bagi fon yang tidak dapat dihurai secara langsung oleh pelayar, termasuk `.ttc`, sistem mencuba pratonton imej enjin tanpa jaminan semua glif. Penggantian fon tidak terjejas.

## 19. Statistik penggunaan

Laman utama → Tetapan → Statistik penggunaan

Muat semula automatik mengekalkan halaman, susunan dan kedudukan tatal. Laporan menyenaraikan kadar yang dikenal pasti belum diisi dan bilangan permintaan yang terjejas bagi setiap kadar.

Pilih tarikh mula dan tamat, kemudian tapis mengikut projek, penyedia, model, tugas atau status. Lihat trend mengikut jam, hari, bulan atau tahun. Warna boleh dibezakan mengikut model, jenis token atau projek. Tuding untuk melihat penggunaan dan klik bar untuk meneliti tempoh tersebut.

Garis masa dalam «Log permintaan» merangkumi semua rekod tersimpan yang sepadan dengan penapis. Klik garis masa atau baris jadual untuk memeriksa permintaan, respons, penggunaan dan tempoh dalam dialog. Hidupkan «Ikut terkini» untuk memuat semula secara automatik dan pemilihan manual akan menjeda ikutan.

Rekod panggilan model disimpan secara setempat dalam `app.db`. Kira-kira 500 butiran permintaan terkini mungkin mengandungi teks asal dan terjemahan permainan, jadi berhati-hati semasa berkongsi. Mengosongkan butiran akan memadam semua permintaan dan respons bagi semua projek tetapi masih mengekalkan ringkasan penggunaan.

Input dibahagikan kepada input biasa, bacaan cache dan penulisan cache. Bahagian yang tidak dapat dipastikan jenisnya dipaparkan sebagai input tidak terperinci, dan metrik yang tidak dilaporkan dipaparkan sebagai tidak diketahui.

Dalam «Konfigurasi harga», pilih mata wang dan isi harga setiap sejuta token untuk input biasa, output, pembacaan cache dan penulisan cache. Biarkan kosong jika tidak diketahui atau isi sifar jika percuma bagi komponen berkaitan sahaja. Setiap mata wang diringkaskan secara berasingan.

Selepas mengaktifkan pengebilan mengikut masa, anda boleh memilih waktu tempatan permintaan atau ofset UTC tetap. Tempoh boleh merentas tengah malam, termasuk minit mula dan tidak termasuk minit tamat, serta tidak boleh bertindih. Tempoh yang tidak diliputi menggunakan harga lalai. Rekod sejarah yang kekurangan ketepatan masa dan tidak dapat ditentukan harga yang sesuai akan mengekalkan caj asal.

Secara lalai, harga hanya digunakan untuk permintaan yang dihantar selepas disimpan. Apabila menandakan 「Ganti kos sejarah」 dan mengesahkan, rekod yang boleh dikira harganya dengan tepat di bawah konfigurasi, titik akhir dan model semasa akan dikira semula menggunakan harga baharu. Rekod yang tidak dapat dipastikan akan mengekalkan nilai asal dan rekod pengebilan asal tetap disimpan.

Selepas menukar penyedia atau alamat API, sila tetapkan semula harga seunit.

**Laman utama → Tetapan → Statistik penggunaan → Kuota dan belanjawan · Akses setempat sahaja**

- **Had bersama untuk permintaan serentak · RPM · TPM** Semua projek berkongsi had ini. RPM mengehadkan permintaan seminit dan TPM mengehadkan token seminit. 0 bermaksud tanpa had.
- **Had perbelanjaan harian** Amaran belanjawan hanya memberi peringatan. Belanjawan ketat menyekat permintaan jika baki tidak cukup, kadar tiada atau had caj belum disahkan. Tetapkan had harian mengikut mata wang dan beza waktu UTC. Sebelum setiap percubaan termasuk percubaan semula, belanjawan ketat memperuntukkan kos maksimum input dan output yang boleh dibilkan. Permintaan turut disekat jika mata wang tidak diliputi atau baki tidak diketahui.
- **Had input boleh bil bagi setiap model (Token)** Masukkan had setiap permintaan yang disahkan oleh penyedia, termasuk mesej, alat dan cache.
- **Perlu disemak → Sahkan kos** Rujuk bil penyedia. Jangan masukkan 0 bagi kos yang tidak diketahui. Jangan sertakan kunci atau kandungan mesej. Jika kos melebihi peruntukan, sahkan kos di “Diselesaikan” sebelum menghantar permintaan lain.

> Selepas naik taraf daripada v0.5.16, butiran permintaan lama yang dikekalkan boleh dilihat tetapi tidak akan dimasukkan ke dalam ringkasan penggunaan. Untuk menyemak caj sejarah, rujuk bil penyedia perkhidmatan.

## 20. Keutamaan

**Keutamaan → Perkhidmatan LAN** · Dimatikan secara lalai. Gunakan HTTPS selepas pengaktifan. Aktifkan hanya pada rangkaian dipercayai. Pengguna yang log masuk boleh menyunting projek, menjalankan tugas dan menggunakan model berbayar yang dikonfigurasi.

Secara lalai, perkhidmatan setempat mengutamakan port 7861 dan perkhidmatan LAN mengutamakan port 7862. Jika port pilihan sedang digunakan atau dikhaskan oleh sistem, perkhidmatan berkenaan memilih port yang tersedia secara automatik dan memaparkan alamat pilihan serta alamat sebenar. Tetapan tidak berubah. Apabila dimulakan semula, perkhidmatan akan mencuba port pilihan dahulu. Semak alamat HTTPS semasa dalam tetapan perkhidmatan LAN.

Jika alamat lama tidak lagi berfungsi selepas anda bertukar rangkaian, pastikan alamat IPv4 setempat yang dicadangkan untuk komputer ini betul, kemudian klik «Gunakan tetapan». Jika medan kata laluan dibiarkan kosong, kata laluan semasa dikekalkan.

- Benarkan akses LAN → LAN IPv4 → Port (7862) → Kata laluan (Sekurang-kurangnya 12 aksara) → Gunakan tetapan
- `https://192.168.1.10:7862` · Nama pengguna `rt` · Sahkan cap jari SHA-256 sijil yang ditandatangani sendiri sebelum log masuk.
- Diurus oleh pemboleh ubah persekitaran · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Sekurang-kurangnya 12 aksara)
- **Pilih fail** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Laluan → Baca terus tanpa memuat naik. Pilih pakej utama dan bahagian lain bersama-sama.
  - LAN → HTTPS

Bahasa perisian mengikut sistem secara lalai. Anda boleh menukar bahasa antara muka, arahan penuh dan penerangan analisis yang baru dijana dalam Keutamaan. Sasaran terjemahan lalai projek baharu mengikut perisian dan juga boleh dipilih dalam Keutamaan atau semasa mencipta projek. Projek sedia ada mengekalkan sasaran tetapnya. Menukar bahasa antara muka tidak akan menulis semula terjemahan permainan, analisis sejarah atau tugas yang sedang berjalan. Tugas berjadual seterusnya akan menggunakan bahasa perisian semasa apabila dicetuskan.

Keutamaan disimpan secara automatik. Jika gagal disimpan, klik 「Cuba semula simpan」. Memindahkan folder data masih memerlukan pengesahan berasingan. Dalam Keutamaan, anda boleh melihat maklumat tentang aplikasi dan menyemak kemas kini.

Pengguna versi lama yang menaik taraf pada sistem bukan berbahasa Cina perlu menyemak bahasa perisian dahulu. Templat tersuai Cina Ringkas lama masih disimpan di bawah Cina Ringkas. Untuk terus menggunakannya, tukar kembali kepada Cina Ringkas atau salin ke draf bahasa semasa dalam tetapan gesaan, semak dan simpan.

Selepas naik taraf, pilih «Kekalkan konfigurasi asal» atau «Buka wizard tetapan». Mengekalkan konfigurasi asal tidak menghidupkan sandaran automatik permainan asal.

Tempoh penyimpanan log boleh diubah dalam 「Log Aplikasi → Tetapan Log」.

## 21. Bahasa projek

Apabila membuka projek lama buat pertama kali, semak bahasa sasaran dan lapisan penulisan terlebih dahulu. Mengesahkan bahasa tidak akan menukar terjemahan. Pratonton entri yang terjejas sebelum memutuskan sama ada untuk memindahkan, mengarkibkan atau memulihkan.

Membetulkan bahasa pengecaman teks asal tidak mengubah sasaran terjemahan. Kemas kini versi, pembaikan dan import pakej projek mengekalkan sasaran asal projek. Import antara projek hanya tersedia untuk sasaran yang sama. Bahasa Cina Ringkas dan Tradisional tidak boleh diimport terus antara satu sama lain. Jika projek lama mempunyai lapisan terjemahan yang tidak dapat dikenal pasti, sandarkan dahulu dan semak bahasa terjemahan sedia ada dalam panel bahasa projek. Pengesahan bahasa tidak menukar bahasa terjemahan sedia ada.

### Mod bahasa sumber

Pengesanan automatik → Ditetapkan secara manual / Tidak diketahui (konservatif)

Pengecaman semula hanya mengemas kini hasil dan bukti pengesanan luar talian. Bahasa yang dikunci secara manual dan tindihan manual dikekalkan. Pratonton kesan sebelum menukar mod atau bahasa.

Keutamaan satu baris mengatasi gantian manual fail/adegan, kemudian mewarisi tetapan projek atau pengesanan automatik setempat.

### Lapisan penulisan aktif

Lapisan aktif membezakan huruf besar dan kecil. Lapisan lama baca sahaja boleh disemak dan dipindahkan. Lapisan tidak aktif boleh dipratonton untuk pengarkiban dan pemulihan.

- Tambah hanya entri belum diterjemahkan ke lapisan aktif. Terjemahan sedia ada dan perkaitan manual tidak diganti. Entri khusus lapisan sumber dan fail yang asalnya bukan lapisan sasaran dikekalkan sebagai baca sahaja.
- Pengarkiban hanya memindahkan baris lama lapisan tidak aktif yang telah disahkan keluar dari jadual utama sambil menyimpan petikan pemulihan lengkap. Lapisan aktif tidak diubah dan imbasan semula biasa tidak akan melaksanakan pengarkiban.
Pemulihan mengembalikan ID, templat, terjemahan, pengesahan manual dan rujukan perkaitan mengikut petikan kelompok asal. Data yang ditambah kemudian tidak ditimpa.

## 22. Gambaran keseluruhan projek

Buka Pusat tugas dari bar sisi laman utama. Dalam projek, buka Pusat tugas dari bar atas. Pilihan ini tiada pada bar sisi projek. Tukar tema pada bar tab dan lihat versi serta semak kemas kini dalam Keutamaan.

Semakan sebelum terjemahan → Semakan perkaitan nama / Semakan teks terbenam

Semak nama watak, istilah dan gaya dahulu, kemudian terjemahkan UI dan dialog secara berkelompok. Sebelum eksport, semak fon, pemboleh ubah dan penanda. Selepas mengekstrak output, uji menu, simpanan dan cabang cerita dalam permainan sebenar.

### Pusat tugas

Dalam projek, terdapat bar status dan laci tugas. Tugas latar belakang terus berjalan apabila anda kembali ke laman utama atau menutup tab projek.

Jika projek asal sesuatu tugas lama dapat disahkan, tugas itu dipaparkan dalam mod baca sahaja dalam projek tersebut. Jika projek asalnya tidak dapat disahkan, anda boleh melihat rekodnya di Pusat tugas pada laman utama.

Bagi langkah yang boleh diukur, jumlah yang telah diproses dan jumlah keseluruhan dipaparkan di atas bar kemajuan utama, misalnya `12/30` atau `80/200 MiB`.

Log di bawah bar kemajuan memaparkan peringkat, kelompok dan hasil berserta masa. Aplikasi menolak tugas baharu dan suntingan biasa yang bercanggah dengan tugas yang sedang berjalan. Semasa model menterjemah, anda boleh menyimpan terjemahan secara manual. Tindakan yang memusnahkan data seperti memadam terjemahan berkaitan secara pukal disekat. Cuba lagi setelah tugas semasa tamat.

Selepas pelayar ditutup, tugas terus berjalan selagi perkhidmatan latar belakang masih aktif. Buka semula antara muka untuk melihat kemajuan. Menghentikan perkhidmatan mengganggu tugas.

Selepas kegagalan atau gangguan, semak tugas asal dalam Pusat Tugas terlebih dahulu. Jika boleh dicuba semula, hanya entri yang belum selesai dalam skop asal akan dilengkapi. Jika skop tidak dapat disahkan, kembali ke halaman asal dan pilih semula. Permintaan yang telah dihantar masih mungkin dikenakan caj.

### Statistik penggunaan

Rekod panggilan model disimpan dalam `app.db` pada komputer ini. Kira-kira 500 butiran permintaan terkini mungkin mengandungi teks permainan dan terjemahan, jadi kongsikan dengan berhati-hati. Mengosongkan butiran memadam permintaan dan respons bagi semua projek sambil mengekalkan ringkasan penggunaan.

### Soalan lazim

- **Senarai projek kosong selepas naik taraf.** Semak folder data dan cakera luaran dalam «Tetapan laluan» dahulu. Kekalkan folder baharu dan lama serta sahkan lokasi projek lama sebelum memindahkan. Jangan timpa data asal dengan folder kosong.
- **Terjemahan wujud, tetapi teks asal dipaparkan selepas eksport.** Dalam «Bahasa projek», bandingkan pengecam bahasa pada lapisan aktif dan skrip, beri perhatian kepada huruf besar serta kecil, kemudian semak entri yang lokasinya tidak dapat dikenal pasti dan amaran pemboleh ubah serta penanda. Sandarkan dan pratonton entri terjejas dahulu untuk mengelakkan caj berulang bagi terjemahan yang sama.
- **Tugas lama tiada butang cuba semula.** Jika skop tugas asal tiada, kandungan projek telah berubah atau tiada lagi item yang perlu diterjemahkan, semak hasil tersimpan dahulu, kemudian kembali ke halaman asal untuk memilih entri yang masih memerlukan terjemahan.
