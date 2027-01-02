# Alat penerjemah Ren'Py · Panduan pengguna

[README](README.md) · [Unduh](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

**Impor**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

ZIP dapat berisi folder, ZIP game lain di dalamnya atau APK beserta file RPA. File RPA terpisah juga bisa dipilih bersama paket utama. Jika terdeteksi beberapa game atau platform, ekstrak ZIP terluar lalu pilih satu edisi.

Paket asli versi yang sama untuk platform tujuan (opsional) · ZIP / APK / XAPK / APKS

**Ekspor**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Eksperimental)

Gunakan alat penerjemah Ren'Py untuk mengimpor folder gim atau arsip ZIP ke proyek lokal, periksa terjemahannya, lalu ekspor salinan gim untuk diuji.

> Impor hanya gim dari sumber tepercaya yang boleh Anda proses. Permintaan ke model dapat memuat teks sumber, terjemahan, dan konteks, serta dapat dikenai biaya. Uji terjemahan dengan sedikit teks terlebih dahulu.

**Pemakaian pertama** — Pilih bahasa aplikasi di “Preferensi”, lalu uji koneksi di “Konfigurasi model”. Tombol “?” di samping judul halaman akan membuka bab yang sesuai. Tangkapan layar hanya menunjukkan letak kontrol, sedangkan teks tombol mengikuti antarmuka saat ini.

Konfigurasi model → Proyek baru → Nama dan karakter → String UI → Dialog → Konfigurasi font → Ekspor gim

## 1. Konfigurasi model

Beranda → Pengaturan → Konfigurasi model

![Konfigurasi model](../screenshots/07-settings.png)

Pilih penyedia atau antarmuka kompatibel buatan sendiri, isi kunci dan ID model, lalu periksa jendela konteks serta panjang keluaran maksimum. Uji koneksi, simpan, lalu aktifkan konfigurasinya.

Mengeklik “Ambil daftar model” akan membaca secara daring model yang tersedia bagi akun saat ini dan menggabungkannya ke kotak tarik-turun. Tindakan ini hanya membaca katalog model dan tidak mengirim konten yang akan diterjemahkan. Untuk platform dengan banyak model seperti SiliconFlow dan OpenRouter, daftar dapat diambil secara daring lalu dipilih. Saat memilih “Antarmuka kompatibel OpenAI buatan sendiri”, Anda dapat mengisi Base URL dan ID model secara manual agar cara kompatibilitas gateway khusus tetap dipertahankan.

- **Jendela konteks** Total kapasitas jendela yang benar-benar disediakan layanan model (1 K = 1.024 Token, 1 M = 1.048.576 Token). Untuk model lokal, isi sesuai nilai yang benar-benar dimuat.
- **Panjang keluaran maksimum** Jumlah Token keluaran maksimum yang diizinkan untuk satu permintaan (termasuk konsumsi penalaran yang dihitung penyedia layanan ke dalam kuota), dipakai untuk batas atas pembangkitan dan pembatas batch dinamis.
- Isi penalaran dihitung dalam panjang keluaran maksimum. Semua fungsi terjemahan dan tinjauan memakai pengaturan ini.

Pengaturan lanjutan dapat menyesuaikan suhu dan mode penalaran. Cache eksplisit dinonaktifkan secara bawaan dan hanya tersedia untuk kombinasi alamat layanan dan model tertentu. Penulisan atau penyimpanan cache dapat dikenai biaya.

Setelah mengganti penyedia atau model, periksa kembali kapasitas dan harga satuannya. Jendela konteks model versi lama akan berubah dari K menjadi Token. Versi lama memakai 1000 untuk menyatakan batas keluaran yang tidak ditentukan. Setelah peningkatan, nilai itu menjadi kosong dan perlu diisi sesuai kapasitas sebenarnya. Konfigurasi baru dapat mengisi 1000 secara eksplisit.

Konfigurasi yang diaktifkan berlaku untuk semua proyek. SDK dan direktori data lihat Bab 2, akses MCP lihat Bab 16, statistik pemakaian lihat Bab 19.

## 2. Konfigurasi path

![Konfigurasi path](../screenshots/11-paths.png)

### Ren'Py SDK

Saat membuat, memperbarui, dan mengekspor proyek, SDK dicocokkan secara persis dengan versi mesin gim. Versi persis yang tidak tersedia akan diunduh otomatis. Jika versi persis tidak dapat diperoleh, sistem kembali ke versi terbaru dalam seri mayor yang sama dan mencatatnya di log tugas. SDK dipasang tetap di `tools/` di dalam direktori data.

### Direktori data

Di sini tersimpan proyek, konfigurasi, log, file hasil ekspor, dan lain-lain. Sebelum memindahkan data, tunggu sampai tugas selesai, simpan salinan lengkap, dan pilih direktori kosong. Jangan menghentikan layanan selama pemindahan. Mengganti lokasi cadangan gim asli di luar tidak akan memindahkan cadangan lama.

Sebelum meningkatkan aplikasi, ekspor paket proyek, hentikan layanan latar belakang, lalu salin seluruh direktori data. Simpan cadangan gim asli secara terpisah di luar. Untuk kembali ke versi sebelumnya, buka salinan sebelum peningkatan dengan aplikasi versi lama, dan simpan secara terpisah terjemahan yang dibuat oleh versi baru.

> Sebelum memindahkan data, simpan cadangan lengkap di luar direktori lama dan baru, serta sediakan ruang tambahan untuk seluruh data. Aplikasi menyalin dan memvalidasi file lebih dulu, dan baru membersihkan salinan lama yang konsisten setelah pergantian berhasil. Peningkatan aplikasi sendiri tidak memerlukan pemindahan manual.

## 3. Manajemen proyek

![Manajemen proyek](../screenshots/01-projects.png)

Sebelum memperbaiki atau memperbarui proyek, simpan perubahan dan tutup tab proyek tersebut di semua jendela.

Di Beranda, Anda dapat mengelola proyek, mengatur model, serta melihat statistik pemakaian dan log aplikasi. Dari pustaka proyek di Beranda, Anda dapat membuka beberapa proyek sekaligus dan mengerjakan tiap proyek di tab tersendiri.

Untuk melihat dua proyek berdampingan, seret salah satu tab ke luar jendela. Jika jendela baru gagal dibuka, tab semula tetap terbuka. Tab mengikuti penunjuk mouse saat diseret.

Secara default, proyek menggunakan model global. Pilih konfigurasi lain di bagian “Mode terjemahan” dalam proyek. Jika konfigurasi itu dihapus, pilih penggantinya sebelum mengirim permintaan baru.

Seret tab proyek ke bilah tab jendela lain untuk memindahkannya ke sana. Jendela tambahan akan tertutup otomatis saat tab terakhirnya dipindahkan atau ditutup. Draf lokal tersimpan otomatis. Pilih Simpan untuk menerapkan perubahan ke proyek. Di pustaka proyek, pilih Draf · Ekspor untuk mengambil draf lokal, termasuk yang disimpan saat menghapus proyek. Melalui LAN, draf hanya tersimpan selama sesi peramban saat ini.

Paket proyek menyimpan pekerjaan terjemahan, cadangan gim asli dipakai untuk perbaikan atau membuat proyek lain, sedangkan gim hasil ekspor dipakai untuk uji jalankan. Ketiganya tidak dapat saling menggantikan.

### Proyek baru

![Proyek baru](../screenshots/08-new-project.png)

Saat membuat proyek baru, pilih satu dari 41 sasaran. Sasaran bawaan mengikuti bahasa antarmuka dan juga dapat ditentukan di preferensi. Untuk menerjemahkan ke bahasa lain, buat proyek lain dari gim asli.

Pilih direktori akar gim asli yang memuat subdirektori `game/`, ZIP, atau cadangan gim asli. Paket proyek yang sudah ada dapat diimpor di pustaka proyek. Saat pembuatan, aplikasi mengekstrak `.rpa` bila perlu, memanggil unrpyc untuk `.rpyc` yang tidak memiliki sumber, lalu membuat templat terjemahan dengan Ren'Py SDK dan mengimpornya ke SQLite. Paket rilis Windows menyertakan komponen dekompilasi.

Jika terjemahan yang sudah ada ditemukan saat proyek dibuat atau diperbarui di latar belakang, dialog konfirmasi akan muncul lagi.

Saat membuat atau memperbarui proyek, aplikasi mengenali alias umum untuk semua 41 bahasa target. Misalnya, `chinese` dan `schinese` berarti Mandarin Sederhana. Jika “Terjemahan yang sudah ada ditemukan” menampilkan satu terjemahan target yang sudah teridentifikasi dengan jelas, pilih **Impor terjemahan yang sudah ada**, **Hapus terjemahan dan terjemahkan ulang**, atau **Batal**.

Jika ada beberapa terjemahan, lihat pratinjau, centang yang diinginkan, lalu klik **Impor terjemahan yang dipilih**. Untuk varian regional atau kode tak dikenal, centang hanya jika sesuai dengan bahasa target saat ini. Jika tidak ada yang jelas cocok, pilih **Lewati impor**. Jika komentar teks sumber tidak ada, aplikasi memulihkan terjemahan dialog yang cocok dengan templat gim.

Penghapusan hanya tersedia jika folder jelas milik terjemahan target. Hanya terjemahan itu yang dihapus dari salinan gim, lalu templat dibuat ulang. Gim asli, terjemahan bahasa lain, dan terjemahan manual dalam proyek tetap utuh. Tidak ada permintaan berbayar yang dikirim otomatis.

Memperbaiki bahasa hasil pengenalan teks asli tidak akan mengubah sasaran terjemahan. Pembaruan versi, perbaikan, dan impor paket proyek tetap memakai sasaran awal proyek. Impor antarproyek hanya berlaku bagi proyek dengan sasaran yang sama, dan Tionghoa sederhana serta tradisional tidak dapat saling diimpor secara langsung. Jika proyek lama memiliki layer terjemahan yang tidak dapat dikenali, cadangkan lebih dulu, lalu periksa bahasa terjemahan yang sudah ada di panel bahasa proyek. Pastikan tidak ada konversi terhadap terjemahan yang sudah ada.

### Cadangan gim

“Cadangan gim” menyimpan file gim asli sebelum diproses. “Ekspor paket proyek” menyimpan proyek terjemahan, dan cadangan gim asli tidak ikut diekspor bersama paket proyek.

Pembuatan dan pembaruan dapat menyalakan atau mematikan cadangan secara terpisah. Cadangan memakai ZIP tanpa kompresi, memakan ruang sekitar satu salinan gim, dan mengunggah ZIP juga memerlukan ruang ekstraksi sementara.

Lokasi bawaan berada di `backups/originals` di dalam direktori data, dan dapat diganti ke direktori luar. Mengganti lokasi tidak memindahkan cadangan luar yang sudah ada.

Arsip yang sama hanya disimpan satu salinan. Jika pembuatan atau pembaruan belum selesai, cadangan yang sudah selesai dapat ditemukan di “Belum ditautkan”.

- Untuk proyek lama, klik “Buat cadangan untuk proyek”, pilih proyek, lalu sediakan direktori atau ZIP gim asli versi yang sama.
- “Perbaiki proyek” akan memprioritaskan cadangan yang tertaut dan memvalidasi SHA-256 sebelum dipakai. Anda juga dapat memilih “Buat proyek dari cadangan”. Verifikasi dan ekstraksi cadangan menampilkan ukuran data yang diproses dan ukuran total.
- Menghapus proyek tetap mempertahankan cadangan gim asli. Secara bawaan dua versi riwayat terakhir dipertahankan, dan versi yang lebih lama ditandai sebagai “Riwayat yang dapat dibersihkan”. Sebelum membersihkan, periksa semua proyek tertaut, centang, lalu konfirmasi penghapusan. Menghapus cadangan gim asli tidak menghapus terjemahan.
- Jika validasi cadangan gagal, Anda dapat menyediakan kembali gim asli. Bila sumber cadangan memuat symbolic link atau junction direktori, simpan sendiri file aslinya dan matikan pencadangan kali ini.

### Manajemen proyek

Tugas latar belakang tetap berjalan saat Anda kembali ke Beranda atau menutup tab proyek. Sebelum memperbarui, mengganti nama, atau menghapus proyek, simpan perubahan dan tutup tab proyek tersebut.

| Tombol | Keterangan |
|---|---|
| Buka | Membuka proyek di tab tersendiri atau beralih ke tab tersebut jika sudah terbuka |
| Ganti nama | Ubah nama proyek tanpa mengubah bahasa sasaran |
| Perbarui versi | Tingkatkan proyek di tempat setelah gim memiliki versi baru (lihat Bab 12) |
| Perbaiki proyek | Segarkan proyek lama dengan gim asli setelah peningkatan aplikasi, dengan tetap memakai data terjemahan yang ada |
| Ekspor | Ekspor paket proyek (untuk cadangan atau migrasi, dapat “Impor proyek” di mesin lain) |
| Hapus | Hapus data proyek (tidak memengaruhi gim asli) |

## 4. Nama dan karakter

![Nama dan karakter](../screenshots/02-names.png)

Terjemahan nama dan analisis karakter menggunakan istilah proyek dari dialog dan string UI. Hanya referensi bawaan string UI yang dilewati.

Analisis nama dan karakter dapat dilengkapi bertahap, dan tidak harus selesai semua sebelum menerjemahkan. Disarankan menetapkan nama terjemahan tokoh utama lebih dulu untuk mengurangi nama yang tidak konsisten.

- **Proses karakter secara batch** — Centang karakter yang akan diproses, klik “Terjemahkan yang dipilih (jumlah)” di bagian atas, lalu pilih terjemahkan dan analisis, hanya terjemahkan nama karakter, atau hanya analisis. Kotak centang header hanya mengubah halaman ini, sedangkan menu tarik-turun di sampingnya dapat “Pilih semua hasil filter”. Karakter tanpa nama tampilan tidak ikut dicentang. Berpindah halaman mempertahankan pilihan, sedangkan mengubah pencarian atau filter akan menghapus pilihan. Klik “Batalkan pilihan” atau tekan Esc untuk mengembalikan menu penuh. Operasi batch hanya melengkapi item yang kurang, dan nama terjemahan yang sudah diisi, pengaturan simpan nama asli, serta profil yang sudah ada akan dipertahankan.
- **Bersihkan terjemahan** — Bersihkan nama terjemahan karakter yang dipilih, termasuk nama terjemahan manual. Sakelar simpan nama asli, analisis, dan terjemahan dialog yang sudah ada tetap tidak berubah.
- **Bersihkan analisis** — Bersihkan profil analisis karakter yang dipilih. Nama terjemahan dan terjemahan dialog yang sudah ada tetap tidak berubah.

Pilih semua anggota grup nama yang sama sebelum membersihkan terjemahan.

**Dugaan catatan**　Filter nama tersimpan untuk memeriksa penjelasan variabel. Nama baru yang ditandai tidak disimpan atau diterjemahkan ulang secara otomatis.

**Pemeriksaan terjemahan**　Di halaman “Nama karakter dan peran”, “String UI”, dan “Dialog”, hanya entri yang sudah diterjemahkan yang diperiksa. “Ringkasan” menampilkan jumlah entri yang perlu ditinjau. Perbaiki lalu simpan terjemahan. Anda dapat mengabaikan peringatan dan info, tetapi kesalahan tidak bisa diabaikan. Perubahan teks sumber atau terjemahan memicu pemeriksaan ulang. Pilih entri dan konfirmasikan “Terjemahkan ulang dengan AI”. Hanya draf yang dihasilkan. Biaya mungkin berlaku. Keamanan diperiksa kembali sebelum ekspor.

### Simpan nama asli

Pertahankan nama terjemahan yang sudah diisi. Dialog dan string yang tertaut akan ikut berubah mengikuti sakelar. Proyek lama dapat mengonfirmasi tautan di “Tinjauan tautan nama”.

Dialog dan string UI yang baru diterjemahkan akan ditautkan ke nama karakter yang dapat dikenali dengan jelas. Setelah nama terjemahan diubah atau sakelar dialihkan, teks yang sudah ditautkan akan ikut berubah. Jika Anda mengubah nama karakter di suatu posisi menjadi nama panggilan secara manual, posisi itu dapat mempertahankan penulisannya sendiri. Gim yang sudah diekspor perlu diekspor ulang agar perubahannya terlihat.

Nama terjemahan sama dengan nama asli → Konversi simpan nama asli versi lama

Setelah disaring, centang hanya karakter yang perlu dikonversi dan kecualikan nilai nama yang sama buatan manual yang perlu dipertahankan. Setelah dikonfirmasi, nilai nama yang sama itu akan dikosongkan dan sakelar nama asli diaktifkan, sekaligus menautkan terjemahan yang sudah ada di seluruh proyek.

### Tinjauan tautan nama

Secara default, aplikasi menyaring kata umum berhuruf kecil seperti `you` dan `woman` sebelum memeriksa nama yang sama. Untuk aksara tanpa huruf besar dan kecil, aplikasi memeriksa sapaan dan batas kata dalam bahasa tersebut.

Secara default, sebutan umum yang hanya muncul dalam terjemahan tidak memicu peninjauan baris. Aplikasi juga memeriksa teks berikutnya untuk mengenali kata ganti di awal kalimat. Jika sebutan itu nama karakter, tandai sebagai nama diri.

Beberapa deskripsi, profesi, dan label media yang hanya ditemukan dalam terjemahan dikelompokkan menurut karakter. Periksa contoh dan konfirmasikan mode otomatis untuk meninjau tiap baris. Filter baris tertunda menurut karakter. Terjemahan yang cocok secara unik dapat menghasilkan saran tautan untuk kata umum atau perbedaan kapitalisasi kata sandang. Periksa sebelum mengonfirmasi. Nama yang dikenal dan hanya ditemukan dalam terjemahan disorot dengan warna oranye untuk ditinjau.

Saat mencari kemungkinan nama baru, aplikasi menyaring kata tugas yang umum, teriakan yang ditulis seluruhnya dengan huruf kapital, dan label umum. Untuk bahasa Jerman dan aksara yang tidak membedakan huruf besar dan kecil, aplikasi tidak menebak nama berdasarkan huruf kapital. Di bagian “Karakter dan sapaan”, aplikasi membedakan nama profesi dari sapaan lain dan label umum berdasarkan bahasa sumber. Kata ganti dan sebutan untuk kelompok tidak dianggap sebagai nama profesi.

Dari ringkasan Anda dapat langsung membuka entri yang perlu dinilai. Jika beberapa karakter mengambil nama dari variabel yang sama, Anda dapat menentukan di “Karakter dan sapaan” nama terjemahan siapa yang dipakai di dalam teks, dan karakter tetap berdiri sendiri.

1. Di **Dapat langsung ditautkan**, pilih satu kalimat dari kiri. Di kanan Anda dapat membandingkan teks asli, terjemahan saat ini, dan efek penautannya. Setelah mengonfirmasi satu entri, otomatis berpindah ke entri berikutnya.
2. Di **Perlu dinilai**, lihat alasan dan konteksnya. Jika nama itu memang merujuk ke sebuah karakter, klik **Tautkan manual**, pilih karakter, lalu isi nama yang benar-benar muncul di dalam kalimat. Pemilihan kemunculan ke berapa hanya perlu dilakukan bila potongan yang sama muncul beberapa kali. Menyimpan akan menggantikan semua tautan pada kalimat ini. Untuk kata biasa atau nama panggilan yang tidak ingin ditautkan, klik **Abaikan kalimat ini**.
3. **Saran diabaikan** menampilkan secara terpusat entri yang dinilai AI berkepastian tinggi sebagai kata biasa, kata ganti, atau elipsis. Setelah dicentang, Anda dapat mengeklik **Abaikan yang dipilih**. **Ada konflik** menampilkan secara terpusat terjemahan yang diduga keliru atau tautan yang tidak berlaku, yang perlu diperiksa sebelum diputuskan.
4. **Petunjuk lain** memuat teks yang tidak cocok dengan karakter mana pun yang sudah dikenal. **Sudah diproses** berguna untuk memeriksa kalimat yang sudah ditautkan maupun diabaikan. Melepas tautan dan mengabaikan akan memulihkan terjemahan yang tersimpan.

Di “Sudah diproses”, setelah mencentang lintas halaman, klik “Batalkan yang dipilih” untuk melepas tautan dan memulihkan terjemahan tersimpan tanpa mengubah nama terjemahan di tabel karakter.

Di **Sudah diproses**, saring **Diabaikan**, pilih kalimat, lalu klik **Batalkan pengabaian**. Jika tautan asli masih berlaku dan teks tidak berubah, tautan asli akan dipulihkan. Jika versi lama tidak menyimpan tautan, karakter tidak lagi berlaku, atau teks sudah diubah, teks saat ini dipertahankan dan dicocokkan ulang.

Centang di awal baris dapat dipertahankan lintas halaman. Kotak centang header hanya mengubah halaman ini, sedangkan “Pilih semua hasil filter” di sampingnya mencakup semua halaman. Sebelum memulai tinjauan AI, periksa jumlah yang dikirim untuk ditinjau, cara menangani hasil yang sudah ada, dan anggaran Token di opsi lanjutan. Tinjauan nama dapat hanya menghasilkan saran, atau otomatis menerapkan hasil yang memenuhi syarat. Saat membatalkan batch, perubahan setelahnya tetap dipertahankan.

- Hanya menghasilkan saran
- Seimbang (disarankan) · Hasil berkepastian tinggi diterapkan otomatis, sisanya disimpan sebagai saran atau menunggu konfirmasi manual.
- Penerapan otomatis · Diterapkan otomatis sebatas batas keamanan, dan tetap menyimpan batch yang dapat dibatalkan.

Setelah gagal atau terputus, periksa dulu tugas aslinya di pusat tugas. Bila dapat dicoba lagi, hanya entri yang belum selesai dalam cakupan aslinya yang dikerjakan. Jika cakupan tidak dapat dipastikan, kembali ke halaman asal dan pilih ulang. Permintaan yang sudah dikirim mungkin tetap ditagih.

## 5. String UI

![String UI](../screenshots/03-strings.png)

Mulai terjemahan → Terjemahkan semua yang belum diterjemahkan / Terjemahkan filter saat ini / Terjemahkan halaman ini

- Di dalam tabel, **klik terjemahan untuk membuka jendela edit multibaris**, dan teks aslinya dapat dilihat sekaligus. Enter untuk ganti baris, dan klik Simpan atau Ctrl/⌘+Enter untuk menyimpan. Jika gagal menyimpan, draf tetap disimpan. Membatalkan akan membuang suntingan ini.
- **Terjemahkan dan kosongkan pilihan** — Centang di awal baris dapat dipertahankan lintas halaman. Kotak centang header hanya mengubah halaman ini, sedangkan “Pilih semua hasil filter” di sampingnya mencakup semua halaman. Klik “Terjemahkan yang dipilih” lalu konfirmasi. Hanya entri yang belum diterjemahkan di antara entri terpilih yang diterjemahkan, dan terjemahan yang sudah ada dipertahankan. Jika ingin menerjemahkan ulang, periksa dulu cakupan pilihan, lalu klik “Kosongkan terjemahan yang dipilih” dan konfirmasi.
- **Cari dan ganti terjemahan**: mengganti terjemahan secara harfiah dan membedakan huruf besar-kecil di semua halaman dalam cakupan filter saat ini. Pratinjau dulu jumlah kecocokan, jumlah kemunculan, dan 30 entri pertama sebelum dan sesudah, lalu konfirmasi untuk menerapkan. Teks asli tidak berubah. Setelah pratinjau, perubahan pada terjemahan terkait akan meminta pratinjau ulang. Penggantian akan mencocokkan variabel atau tag di dalam terjemahan, jadi periksa pratinjaunya.
- Di setiap baris, “Terjemahan AI” menerjemahkan ulang satu entri, dan “Konteks” melihat posisi entri itu di dalam kode sumber

### Tinjauan teks tersemat

Tugas pembuatan proyek menampilkan kemajuan pemindaian teks tersemat dan pencocokan nama. Kedua langkah selesai secara lokal tanpa memanggil model sebelum tugas berakhir. Setelah pembaruan versi, aplikasi secara otomatis memindai teks tersemat di latar belakang dengan aturan lokal, tanpa memanggil model. Lihat kemajuannya di ringkasan, atau buka **Tinjauan teks tersemat** dari halaman string. Proyek lama dan proyek yang kode sumbernya diubah manual dapat mengeklik **Pindai ulang**.

Setelah memindai ulang proyek lama, Anda dapat memeriksa teks tetap yang diteruskan antarskrip ke antarmuka, seperti isi SMS, pilihan balasan, dan judul daftar. Pastikan teks memang untuk ditampilkan sebelum menerapkan hasil ekstraksi. Argumen tetap ini hanya ditambahkan ke tabel terjemahan. Biarkan tujuan lompatan, nama sumber daya, dan nilai yang digunakan dalam logika gim tetap seperti semula. Pemindaian tidak mencakup teks dalam gambar.

1. Pilih teks dari kiri, dan kanan otomatis menampilkan dasar penilaian, konteks kode sumber, serta cara penerapan. Anda dapat menyaring menurut teks, file, dan jenis.
2. **Saran diekstrak** dapat ditambahkan lintas halaman sesuai hasil filter. **Perlu dinilai** mendukung pemrosesan manual atau pemanggilan tinjauan awal AI sesuai kebutuhan. Teks yang hanya dipakai sebagai sumber daya atau logika dan dinilai dilewati dimasukkan ke **Saran dilewati**. Di **Ada risiko**, sebuah teks mungkin memuat kegunaan tampilan sekaligus logika, jadi periksa kode sumbernya. Setelah dicentang, entri dapat dilewati atau ditambahkan ke daftar tunggu lintas halaman, dan akan ada peringatan tambahan saat menambahkan item berisiko.
3. **Tambahkan ke daftar tunggu** dan **Lewati** disimpan otomatis. Buka **Menunggu diterapkan** untuk memeriksa daftar atau mengeluarkan kandidat. Mengeklik **Terapkan ekstraksi** akan memproses semua item yang menunggu diterapkan tanpa batas filter. Setelah tugas berhasil, halaman string akan menampilkan entri baru.
4. Di **Sudah diproses**, Anda dapat menyaring menurut sudah diekstrak atau dilewati, mencentang, lalu mengeklik **Batalkan yang dipilih**. Pilihan campuran dan operasi lintas halaman didukung. Membatalkan ekstraksi akan membangun ulang tabel terjemahan dengan tetap mempertahankan string dan terjemahan yang sudah ada. Teks yang sama mungkin masih berlaku di posisi lain.

Pencocokan tabel terjemahan membiarkan skrip apa adanya. Penanda terjemahan di kode sumber dan templat teks dinamis hanya ditulis ulang di dalam salinan ekspor. Tinjauan AI akan mengirim kandidat beserta kode sumber terkait, dan cakupannya dikonfirmasi sebelum dipakai.

## 6. Dialog

![Dialog](../screenshots/04-dialogue.png)

Di “Mulai terjemahan”, pilih halaman ini, hasil filter, semua entri yang belum diterjemahkan, atau karakter tertentu. Setelah dicentang, gunakan “Terjemahkan yang dipilih” untuk melengkapi hanya entri terpilih yang belum diterjemahkan. Klik terjemahan untuk menyuntingnya secara manual, dan tekan Ctrl/⌘+Enter untuk menyimpan.

Analisis nama dan karakter dapat dilengkapi bertahap, dan tidak harus selesai semua sebelum menerjemahkan. Disarankan menetapkan nama terjemahan tokoh utama lebih dulu untuk mengurangi nama yang tidak konsisten.

### Mode terjemahan

- Mendalam · Efek penuh: ciri tokoh + ekstraksi istilah + panduan gaya + konteks (utamakan kualitas)
- Ringan · Daftar istilah + tabel nama karakter + hanya saran terjemahan
- Murni batch · Hanya memproses batch saat ini, tanpa menyuntikkan acuan tambahan.

### Panduan gaya

Buka panduan gaya di “Lainnya”, tulis persyaratannya sendiri atau minta AI membuatnya dari sampel dialog. Setelah disimpan, sakelar panduan gaya di “Penyetelan” harus diaktifkan agar ikut dikirim bersama permintaan.

### Penyetelan

- **Jumlah baris dialog acuan** dapat diatur dari 0 sampai 200. Nilai 0 berarti tidak menyertakan dialog acuan. Terjemahan satu kalimat mengambil paling banyak jumlah tersebut sebelum dan sesudah, sedangkan batch hanya mengambil konteks di awal batch. Jumlahnya dikurangi bila ruang tidak cukup.
- **Jumlah kalimat per batch** disesuaikan otomatis mengikuti jendela konteks, batas keluaran, dan panjang teks sebenarnya.
- **Konteks**: melihat tag skrip milik kalimat itu beserta teks sebelum dan sesudahnya, sehingga nada bicaranya lebih mudah dinilai

Memilih “Hentikan setelah batch ini selesai” akan menunggu permintaan yang sudah dikirim kembali dan menyimpan hasilnya, tanpa mengirim batch baru atau percobaan ulang. Pembatalan sekarang akan memutus permintaan, dan penyedia layanan masih mungkin menagih.

Setelah gagal atau terputus, periksa dulu tugas aslinya di pusat tugas. Bila dapat dicoba lagi, hanya entri yang belum selesai dalam cakupan aslinya yang dikerjakan. Jika cakupan tidak dapat dipastikan, kembali ke halaman asal dan pilih ulang. Permintaan yang sudah dikirim mungkin tetap ditagih.

Saat menerjemahkan dialog atau teks antarmuka secara massal, aplikasi otomatis mencoba lagi jika aliran respons terputus. Setiap permintaan dicoba maksimal 3 kali termasuk percobaan pertama dan bisa dikenai biaya berulang. Tugas berhenti jika waktu tunggu untuk awal atau kelanjutan respons habis.

## 7. Daftar istilah

![Daftar istilah](../screenshots/05-glossary.png)

Setelah daftar istilah diaktifkan, istilah yang relevan dapat menjadi acuan bagi terjemahan berikutnya. Mengubah istilah tidak akan menulis ulang terjemahan yang sudah ada.

- **Tambahkan**　Teks asli (wajib) · Terjemahan · Sumber teks (Dialog / String UI / Belum ditentukan)
- **Cara penambahan**　AI / Manual / Impor / Tinjauan nama
- **Cari**: pencarian kabur menurut teks asli atau terjemahan. Header kolom “Teks asli”, “Terjemahan”, “Cara penambahan”, dan “Waktu dibuat” dapat diklik untuk mengurutkan
- **Klik terjemahan untuk menyunting**: saat menemukan istilah yang kurang tepat diterjemahkan AI, klik untuk mengubahnya langsung, dan terjemahan berikutnya langsung memakai perubahan itu
- **Hapus**: disertai konfirmasi kedua

Centang di awal baris dapat dipertahankan lintas halaman. Kotak centang header hanya mengubah halaman ini, sedangkan “Pilih semua hasil filter” di sampingnya mencakup semua halaman.

- **Kosongkan terjemahan yang dipilih**　Hanya terjemahan terpilih yang dikosongkan. Teks asli, sumber teks, dan cara penambahan dipertahankan.
- **Hapus entri yang dipilih** — Akan menghapus secara permanen entri yang dipilih beserta terjemahannya, dan tindakan ini tidak dapat dibatalkan.

## 8. Ekspor / Impor

Toolbar pada empat halaman Terjemahan dialog, Terjemahan string, Terjemahan nama karakter, dan Daftar istilah semuanya memiliki tombol **Ekspor** dan **Impor**. Halaman dialog, string, dan nama karakter juga memiliki **Impor dari proyek lain** (lihat di bawah).

**Ekspor**: centang isi ekspor (empat kategori dapat digabungkan sesuka hati, jenis halaman saat ini sudah dicentang), format, dan kolom ekspor. File disimpan ke `exports/<nama proyek>/`, dan di dalam dialog Anda dapat langsung mengunduh atau membuka direktori tempatnya:

- **Excel (.xlsx)**: satu lembar kerja per kategori, header ditebalkan dan baris pertama dibekukan
- **Word (.docx)**: satu bagian dan satu tabel per kategori
- **Word terjemahan (.docx)**: hanya memuat teks asli, satu baris per entri, tanpa isi lain. Kirimkan ke penerjemah, lalu impor kembali setelah selesai (lihat bagian impor di bawah)
- **Teks (.txt)**: teks biasa bersegmen, dapat langsung dibuka dengan Notepad di Windows
- **JSON (.json)**: data terstruktur, dapat diproses program atau diimpor kembali

Di halaman dialog dan string Anda juga dapat memilih “Hanya hasil filter saat ini” untuk mengekspor sesuai kondisi filter, karakter, dan pencarian saat ini.

**Impor**: setelah file dipilih, isinya langsung ditulis kembali dan jumlah penulisan tiap kategori akan diberitahukan (jumlah yang tidak cocok ikut diberitahukan):

- **JSON** (format yang diekspor alat ini): dicocokkan berdasarkan teks asli dan urutan tidak berpengaruh. Semua entri dengan teks asli yang sama akan ditulis kembali, dan istilah yang belum ada di pustaka ditambahkan otomatis
- **Word terjemahan**: penerjemah mengganti setiap baris teks asli dengan terjemahan lalu mengembalikannya, dan urutannya dicocokkan satu per satu dengan entri di pustaka. **Jenis dan cakupan konten yang dipilih saat mengimpor harus sama persis dengan saat mengekspor**, dan jumlah baris yang tidak cocok akan menghasilkan galat. Baris yang sama dengan teks asli dianggap belum diterjemahkan dan dilewati. ⚠️ Memilih jenis atau cakupan yang salah akan membuat terjemahan tidak selaras, jadi pastikan sebelum mengimpor.

**Impor dari proyek lain** (halaman dialog, string, dan nama karakter): gim dalam seri yang sama atau versi buat ulang sering memiliki banyak teks yang berulang, sehingga terjemahan yang sudah selesai di proyek lain dapat langsung dipakai ulang. Alurnya tiga langkah: pilih proyek sumber dan jenis konten → pratinjau pengelompokan → konfirmasi impor:

- **Dapat langsung diimpor**: entri proyek saat ini yang belum diterjemahkan, dicentang secara bawaan
- **Konflik**: terjemahan kedua sisi berbeda. Bandingkan satu per satu (teks asli / terjemahan saat ini / terjemahan proyek sumber) lalu pilih “Pakai sumber” atau “Pertahankan yang sekarang”. Tersedia tombol massal
- **Kemungkinan cocok**: teks aslinya mirip tetapi selisihnya besar (perubahan di luar perbedaan nama variabel atau penanda), tingkat kemiripannya ditampilkan, dan **semuanya wajib dikonfirmasi manual**, secara bawaan tidak diimpor
- Entri dengan terjemahan yang sama otomatis dilewati. Impor dilakukan dalam dua langkah: setelah pratinjau selesai, jika data proyek pernah berubah, Anda perlu mempratinjau ulang sebelum mengonfirmasi

## 9. Grafik cabang cerita

![Grafik cabang cerita](../screenshots/09-story-graph.png)

> ⚠️ **Fitur eksperimental yang belum diverifikasi sepenuhnya, keakuratannya tidak dapat dijamin**: grafik cerita dibuat dari penguraian statis skrip dan ringkasan AI. Lompatan dinamis pada gim kompleks (kantong peristiwa, navigasi prosedural, dan lain-lain) hanya dapat dipulihkan dengan cara statis, sehingga **hasilnya mungkin tidak sesuai dengan alur cerita gim yang sebenarnya** (cabang terlewat, adegan tidak cocok, akhir salah dinilai, dan lain-lain). Halaman ini hanya untuk ditelusuri sebagai acuan saat menerjemahkan, dan jangan dijadikan dasar fakta cerita.

Mengurai skrip gim secara statis dan menyusun cerita menjadi grafik menurut adegan. Setiap adegan menjadi satu kartu (judul ringkasan AI, thumbnail adegan, tokoh yang muncul, dan pewarnaan kemajuan terjemahan — hijau = diterjemahkan penuh / kuning = sebagian / abu-abu = belum diterjemahkan), dan garis penghubung antar kartu adalah lompatan cerita.

- **Bangun grafik cerita**: penguraian statis + ringkasan AI per adegan + penyusunan thumbnail. Pembangunannya pertama kali cukup lama. **Bangun ulang** adalah pembangunan ulang secara penuh (AI menganalisis ulang), sedangkan **Pembaruan bertahap** hanya menambahkan konten baru tanpa menjalankan ulang AI
- **Buka bertahap**: klik `+` di kanan kartu untuk membuka cabang berikutnya. **Cari** judul, ringkasan, atau tag, dan saat cocok otomatis membuka jalur terpendek. Setelah memilih dari menu tarik-turun **Lompat ke akhir**, grafik otomatis memposisikan diri dan membuka jalurnya
- **Saring menurut file** (hanya penyaringan). Sakelar **Lompatan belum ditentukan** mengatur apakah garis lompatan dinamis yang tidak dapat dipastikan oleh penguraian statis ditampilkan
- **Ganti thumbnail**: setiap adegan memiliki beberapa frame kandidat, dan Anda dapat memilihnya secara manual di kartu

**Render mesin (eksperimental)**: sakelar di bagian atas halaman (dipakai bersama halaman grafik relasi tokoh, jadi mengaktifkannya di satu tempat berlaku di dua tempat).

> ⚠️ **Render mesin akan menjalankan kode gim**, jadi aktifkan hanya untuk gim yang tepercaya. Gim dengan inisialisasi yang sangat dikustomisasi mungkin gagal dirender atau gambarnya tidak lengkap. Kegagalan **dilaporkan secara jelas** (tanpa mundur diam-diam). Mematikan sakelar akan kembali ke komposisi Pillow, dan fitur lain tidak terpengaruh.

## 10. Grafik relasi tokoh

![Grafik relasi tokoh](../screenshots/10-relations.png)

> ⚠️ **Fitur eksperimental yang belum diverifikasi sepenuhnya, keakuratannya tidak dapat dijamin**: relasi diduga AI dari dialog, sehingga **mungkin tidak sesuai dengan relasi tokoh sebenarnya di dalam gim** (terlewat, salah dinilai, bias posisi, dan lain-lain), dan hanya untuk acuan.

- **Hasilkan grafik relasi dengan AI**: AI membaca seluruh dialog untuk menduga relasi antar karakter, dan diwarnai menurut legenda kategori. Mendukung penyaringan menurut tag **faksi** dan sakelar garis **muncul bersama**
- **Hasilkan ulang dengan AI** akan menggantikan hasil otomatis sebelumnya, sedangkan **relasi yang ditambahkan manual dipertahankan**
- **Tambah relasi** untuk melengkapi secara manual. Klik avatar karakter untuk membuka kartu karakter (gambar tokoh, jumlah dialog, daftar relasi), dan avatar gambar tokoh dapat diganti manual dari kandidat
- Sakelar **Render mesin (eksperimental)** dipakai bersama halaman grafik cerita: setelah diaktifkan, gambar tokoh dirender oleh sandbox mesin. Aktifkan hanya untuk gim yang tepercaya, dan matikan sakelar ini bila gagal.

## 11. Ekspor gim

Jika nama bawaan untuk kolom kosong terdeteksi, hanya nama itu yang diterjemahkan. Nama yang diketik pemain tetap seperti semula. Terjemahkan nama bawaan lalu ekspor ulang. Dalam simpanan lama tanpa catatan pilihan, nama yang diketik persis sama dengan nama bawaan juga bisa tampil dalam terjemahan.

- **ZIP dengan struktur asli**　Jika berhasil, berkas bernama sama akan ditimpa.
- **Paket per platform**　Pilih setidaknya satu platform (PC / macOS / Android). Paket disimpan per batch dan platform.
- **Pemeriksaan sebelum ekspor → Pratinjau ekspor**　Perbaikan otomatis dapat mengubah terjemahan dan menimbulkan biaya model.

Saat mengekspor untuk Android, unduhan diperhitungkan dalam progres keseluruhan. Jumlah data yang ditransfer muncul di atas bilah. Jika ukuran total tidak diketahui, hanya jumlah unduhan yang terukur yang ditampilkan, tanpa persentase. Saat menyalin, mengemas, dan memeriksa sumber daya APK, jumlah data yang telah diproses ditampilkan di atas bilah yang sama. Saat menandatangani dan memverifikasi tanda tangan, waktu yang berlalu ditampilkan dalam detik.

Ekstrak seluruh ZIP Android dan instal APK sesuai petunjuk README.txt. Saat pertama kali dibuka, pilih folder atau semua file .rtdata sekaligus. Panduan instalasi dan petunjuk pemilihan bagian di aplikasi menggunakan bahasa target proyek. Pemilih berkas sistem menggunakan bahasa perangkat.

![Ekspor gim](../screenshots/06-export.png)

**Perbaiki konflik nama yang sama** · Sudah dicentang → Terjemahkan ulang dengan AI → Konfirmasi → Simpan

Hanya membuat draf. Biaya mungkin berlaku.

Perbaiki satu per satu variabel atau tag yang rusak, jika tidak entri tersebut akan tetap memakai teks asli saat diekspor. Bila terjemahan berbenturan dengan istilah atau nama karakter yang sama, terjemahan entri yang dipakai.

Pemeriksaan terjemahan → Nama karakter / String / Dialog → Revisi terjemahan → Simpan

Teks asli: `%dHP` · Kesalahan `HP` · Revisi terjemahan `%d HP`

### Cara pergantian bahasa

- **Bahasa sasaran bawaan** membuat gim pertama kali berjalan dalam bahasa yang dipilih, tanpa menambahkan tombol.
- **Pelampung**: di sudut kiri atas menu utama dan layar pengaturan ditampilkan tombol bahasa asli dan bahasa sasaran yang dapat digeser, tanpa mengubah antarmuka gim. Posisi setelah digeser akan diingat
- **Tombol tersemat**: menambahkan tombol ke layar pengaturan milik gim sendiri. Opsi ini tidak dapat dipilih bila tidak ditemukan posisi untuk menyuntikkan tombol di dalam gim
- Jika gim sudah memiliki tombol pergantian bahasa, bahasa sasaran bawaan dan pelampung tidak dapat dipilih. Pastikan menu aslinya dapat beralih ke terjemahan baru

Untuk proyek dari macOS, Anda dapat mencentang **Dengan kulit aplikasi macOS** (dicentang secara bawaan): setelah paket diekspor dan diekstrak, hasilnya berupa `.app` yang dapat dijalankan dengan klik ganda. Jika tidak dicentang, isinya sama dengan versi PC dan hanya memuat proyek gim.

### Mulai mengekspor

1. Isi terjemahan dialog dan string
2. Tulis blok penimpaan `translate python` untuk nama karakter
3. Tambahkan pemetaan font untuk terjemahan sesuai “Konfigurasi font”
4. Tambahkan pintu masuk pergantian sesuai cara pergantian bahasa yang dipilih

Saat mengekspor, kesalahan kompilasi akan diperiksa. Perbaikan otomatis mungkin memanggil model, menulis ulang terjemahan, atau melewati teks tersemat yang bermasalah. Jika masih gagal, periksa skrip terkait berdasarkan log tugas.

`.rpy` hasil dekompilasi dihapus otomatis, dan paket ekspor menjalankan bytecode skrip milik gim sendiri. File terjemahan dikompilasi sendiri oleh mesin gim saat pertama kali dijalankan. Proyek yang dibuat aplikasi versi lama tidak memiliki cadangan ini, sehingga paket ekspor membawa bytecode yang dikompilasi ulang oleh SDK, dan halaman ekspor serta log tugas akan memberitahukannya

**ZIP dengan struktur asli**　Hasil zip berada di `exports/<nama proyek>/<nama proyek>-translated.zip`, cukup diekstrak lalu dapat dijalankan. Di halaman ini tersedia pintasan “Buka direktori ekspor”.

Lihat dulu contoh bahasa sasaran dan peringatan huruf yang hilang. Pratinjau hanya memeriksa sebagian karakter. Setelah diekspor, Anda tetap harus memeriksa pergantian baris, tata letak kanan-ke-kiri, huruf bersambung, pemotongan menu, dan hasil saat kembali ke versi asli di dalam gim.

## 12. Perbarui versi / Perbaiki proyek

### Perbarui versi

Simpan perubahan, tutup tab proyek, lalu cari proyek di pustaka proyek di Beranda.

Pilih gim versi baru (direktori atau zip). Terjemahan, nama karakter, istilah, dan panduan gaya yang ada akan dipertahankan. Teks yang sudah diterjemahkan otomatis diwarisi berdasarkan teks aslinya, sehingga hanya teks yang baru atau berubah yang perlu diterjemahkan. Sebelum pembaruan, cadangan dibuat otomatis dan dapat dikembalikan.

Anda dapat memperbarui dengan versi gim yang sama untuk platform lain. Periksa paket proyek sebelum membagikannya karena teks asli yang dihapus beserta terjemahannya tetap tersimpan. Terjemahan dipulihkan otomatis hanya jika teks asli kembali ke unit skrip dan lapisan bahasa yang sama dengan satu kecocokan saja.

Manajemen proyek → Laporan pembaruan

### Peningkatan dan pengembalian

Sebelum meningkatkan aplikasi, ekspor paket proyek, hentikan layanan latar belakang, lalu salin seluruh direktori data. Simpan cadangan gim asli secara terpisah di luar. Untuk kembali ke versi sebelumnya, buka salinan sebelum peningkatan dengan aplikasi versi lama, dan simpan secara terpisah terjemahan yang dibuat oleh versi baru.

Saat memasang, bahasa dapat dipilih manual. Pertama kali dipasang, bahasa mengikuti bahasa tampilan Windows, dan memakai bahasa Inggris bila tidak cocok. Peningkatan secara bawaan memakai pilihan terakhir, sedangkan penghapusan instalasi memakai bahasa saat pemasangan. Penghapusan instalasi di Windows secara bawaan mempertahankan data. Saat menghapus secara interaktif, Anda dapat mengonfirmasi penghapusan data aplikasi di direktori yang ditampilkan (termasuk proyek dan cadangan lokal). Penghapusan secara senyap selalu mempertahankan data.

**Windows · v0.1.0–v0.5.16** — Program penghapus instalasi Windows akan menghapus seluruh direktori instalasi. Simpan data dan cadangan di luar direktori tersebut.

Setelah peningkatan, periksa dulu direktori data sebenarnya di “Konfigurasi path”, lalu periksa terjemahan, jumlah karakter, dan kapasitas model. Jika karakter hilang atau penanda layer terjemahan hanya berbeda huruf besar-kecil, simpan dulu pustaka asli dan salinan setelah peningkatan, serta jeda penulisan batch.

Saat pertama kali membuka proyek lama, periksa dulu bahasa sasaran dan layer penulisan. Pastikan bahasa tidak akan mengonversi terjemahan. Pratinjau entri yang terdampak lebih dulu, baru tentukan apakah akan memindahkan, mengarsipkan, atau memulihkan.

### Perbaiki proyek

Struktur basis data dimigrasikan otomatis saat proyek dibuka, tanpa memerlukan gim asli. Peningkatan aplikasi biasa tidak menuntut perbaikan. Proyek yang dibuat sebelum v0.5.12 atau tanpa versi tercatat mungkin memakai tata letak sumber daya lama, dan ringkasan akan menyarankan uji jalankan. Jika gim asli tidak ditemukan, Anda dapat melanjutkan terjemahan. Ekspor paket proyek sebagai cadangan lebih dulu, lalu ekspor gim untuk diuji. Pada proyek lama, bytecode skrip asli dan tata letak paket sumber daya yang tidak disimpan tidak dapat dipulihkan dari terjemahan. Jika gim hasil ekspor berjalan tidak normal, utamakan cadangan yang tertaut, atau cari kembali gim asli versi yang sama sebelum memperbaiki.

Anda juga dapat kapan saja mengeklik “Perbaiki proyek” pada proyek terkait di halaman Manajemen Proyek, atau mengeklik langsung “Perbaiki proyek” di “Operasi proyek” pada ringkasan. Pilih **direktori atau zip gim asli**. Versi gim boleh tetap sama, dan jangan gunakan gim yang diekspor alat ini. Terjemahan, nama karakter, istilah, dan panduan gaya yang ada akan dipertahankan, tanpa perlu membuat proyek baru atau menerjemahkan ulang semua isi. Perbaikan dan pembaruan versi memakai mekanisme cadangan, pewarisan, dan pengembalian saat gagal yang sama.

## 13. Pengaturan prompt

Bahasa antarmuka menentukan set prompt yang sedang dipakai. Ruang kerja memungkinkan Anda mempratinjau templat bahasa lain, menyalinnya ke draf, mengimpor dan mengekspor templat tunggal, serta melihat riwayat per bahasa. Sebelum menyimpan, periksa bahasa penyuntingan dan cakupan proyek. Aturan bahasa sasaran dipakai bersama oleh semua bahasa antarmuka. Mengganti bahasa tidak akan otomatis menerjemahkan atau menghapus templat khusus yang sudah ada.

`[[target_language]]` akan diisi bahasa sasaran proyek, dan `[[target_language_rules]]` akan diisi aturan khusus bahasa tersebut. Buka kategori “Aturan bahasa” untuk mencari, mengedit, membandingkan, atau memulihkan aturan suatu bahasa. Mengganti bahasa pratinjau luring hanya memengaruhi contoh dan tidak mengubah proyek.

Saat pertama kali memakai templat khusus lama yang tidak memiliki variabel sasaran, program akan menjeda dan menampilkan daftar item yang kurang. Anda dapat mengeditnya, memakai salinan templat bawaan hanya untuk proyek ini, mengonfirmasi untuk tetap memakai, atau membatalkan. Jika tetap dipakai, teks lama dibiarkan apa adanya dan variabel yang kurang tidak akan ditambahkan otomatis. Setelah pilihan disimpan, mulai ulang operasinya. Templat mungkin perlu dikonfirmasi ulang bila isinya atau sumbernya berubah.

Tugas terjadwal membaca aturan dari proyek pemilik tugas. Jika menemukan templat yang belum dikonfirmasi, permintaan model tidak akan dikirim kali ini. Periksa status terakhir di pusat tugas, buka proyek terkait, jalankan operasi yang sama secara manual, lalu periksa templatnya.

- **Templat bisnis** dapat langsung disunting. Disarankan menulis instruksi tetap dan format keluaran lebih dulu, lalu menaruh bahan acuan dan teks asli di bagian akhir.
- **Templat protokol** memerlukan klik “Buka kunci penyuntingan lanjutan” lebih dulu. Jika variabel wajib atau penanda tetap tidak ada, perbaiki sesuai petunjuk lalu simpan.
- **Aturan baca-saja** memuat alat pengiriman terjemahan batch, alat tinjauan halus, pelindung penanda nama karakter, dan uji koneksi. Semuanya tidak dapat ditimpa lewat impor dan tidak terpengaruh oleh pemulihan ke bawaan.

Klik “Pratinjau permintaan” untuk melihat pesan dan alat dari contoh sintetis. Pratinjau dibuat di mesin ini, tanpa teks gim dan tanpa mengirim permintaan ke model. Jumlah input dan awalan umum berurutan diperkirakan dari dua contoh. Cache hit dan biaya sebenarnya lihat statistik pemakaian serta tagihan penyedia. Pertanyaan lanjutan akan menghilangkan balasan model di tengah.

Sebelum menyimpan, Anda dapat membandingkan perbedaan terhadap teks bawaan, global, atau proyek. Ekspor JSON memuat draf saat ini, harap perhatikan isi khusus Anda. Impor akan memverifikasi ID dan versi templat. Impor dan pemulihan riwayat hanya mengganti isi kotak edit, dan baru berlaku setelah mengeklik “Simpan”. Setiap templat menyimpan 10 versi khusus terakhir yang diganti atau dihapus pada tingkat global dan proyek saat ini, dan riwayatnya disimpan di mesin ini. Jika jendela lain sudah mengubah atau proyek berganti, ekspor draf lebih dulu lalu segarkan.

- **Global (semua proyek)**: berlaku untuk semua proyek
- **Proyek ini**: hanya berlaku untuk proyek saat ini dan lebih diprioritaskan daripada global (entri yang tidak ditimpa tetap mengikuti global)

### Penanda tetap

Mengubah protokol dapat memengaruhi penguraian dan cache. Sebelum menyimpan, pertahankan variabel wajib dan penanda tetap.

- `[[x]]` **penyuntikan murni**: nilai x disisipkan apa adanya. Jika nilainya kosong, dibiarkan kosong dan teks di sekitarnya tetap dikirim seperti biasa.
- `[[?x]]` menandai paragraf opsional. Jika nilainya kosong, seluruh paragraf hilang bersama satu baris kosong.
- Baris komentar `#`: dihapus otomatis sebelum dikirim ke AI

Ganti baris memakai ganti baris biasa di dalam templat, dan tag tidak ikut memengaruhi tata letak. Klik tombol placeholder di bawah untuk menyisipkan tag di posisi kursor. Menghapus placeholder membuat konten terkait tidak lagi disuntikkan, jadi harap perhatikan petunjuk validasi draf.

## 14. Log aplikasi

Beranda → Pengaturan → Log aplikasi

Di “Log aplikasi”, cari log dalam periode penyimpanan, lalu saring menurut tingkat dan modul. Klik peristiwa di linimasa atau daftar untuk melihat detailnya. Aktifkan “Ikuti log terbaru” untuk menyegarkan otomatis.

Log aplikasi disimpan per hari di mesin ini. Secara bawaan disimpan selama 30 hari dan dapat diubah di pengaturan log.

Mempersingkat periode akan menghapus log aplikasi yang kedaluwarsa, dan tindakan itu tidak dapat dibatalkan.

Di “Pengaturan log” Anda dapat melihat direktori log, mengekspor paket diagnostik tersanitasi, atau mengaktifkan log rinci sementara. Log rinci otomatis dimatikan setelah layanan dimulai ulang. Sakelar ini tidak memengaruhi catatan panggilan model.

Linimasa pada log aplikasi dan log permintaan sama-sama mendukung zoom dengan roda gulir, geser dengan menyeret, dan gulir sambil menahan Shift. Gunakan tombol panah untuk memilih peristiwa, lalu klik “Lokasi” untuk kembali ke item terpilih.

## 15. Tugas terjadwal

Membuat tugas berjalan otomatis pada waktu yang ditentukan. Pemakaian yang khas adalah terjemahan massal pada jam-jam murah layanan model: atur sebelum tidur, lalu lihat hasilnya keesokan hari. Buat di bilah sisi “Beranda → Alur → Tugas terjadwal”. Parameternya dapat dibuat sama dengan yang dijalankan langsung (cakupan terjemahan, mode nama karakter, opsi ekspor, dan lain-lain), dan tentukan **proyek sasaran**: pada waktunya, tugas dijalankan sebagai pembangunan sumber daya terpisah untuk proyek itu, tanpa bergantung pada proyek mana yang sedang dibuka di antarmuka.

Jika nama proyek diubah, jadwalnya menggunakan nama proyek yang baru dan dijeda. Anda dapat mengaktifkannya kembali setelah memeriksanya. Menghapus proyek membuat jadwalnya tidak berlaku lagi. Proyek baru dengan nama yang sama tidak mewarisi jadwal tersebut.

- **Hitung mundur**: atur penundaan dalam menit, jam, atau hari. Setelah dijalankan sekali, tugas otomatis dinonaktifkan.
- **Titik waktu**: dipicu sekali pada waktu tertentu, atau diatur sebagai **berulang setiap hari**.
- **Rentang waktu**: berjalan otomatis setiap hari dalam jendela HH:MM–HH:MM (mendukung lewat tengah malam, misalnya 23:00–05:00). **Jendela berakhir dan tugas yang sedang berjalan otomatis dibatalkan** (batch saat ini diselesaikan). Dapat dipilih hanya sekali atau berulang setiap hari.

- Melewati titik waktu atau jendela **tidak dijalankan ulang** (dilewati bila komputer mati atau layanan tidak berjalan).
- Tugas yang dipicu masuk ke pusat tugas, dan kemajuan, kegagalan, serta konfirmasi ditangani di sana. Tugas yang memerlukan konfirmasi manual seperti ekstraksi teks tersemat akan berhenti di pusat tugas pada status “Menunggu konfirmasi”.
- Anda dapat menjadwalkan 15 jenis tugas. Pemindaian otomatis teks tersemat hanya menggunakan aturan lokal, tanpa memanggil model atau meminta konfirmasi. Verifikasi hanya memeriksa cadangan gim asli yang sudah ditautkan ke proyek tujuan.
- Jenis tugas yang didukung: terjemahan massal dialog/UI, penerjemahan nama dan analisis karakter secara terpisah atau bersamaan, ekspor gim, ekstraksi teks tersemat, pembangunan ulang asal teks antarmuka, pembangunan grafik cerita atau grafik relasi, ekspor paket proyek, dan percobaan ulang entri yang gagal.

Tugas terjadwal membaca aturan dari proyek pemilik tugas. Jika menemukan templat yang belum dikonfirmasi, permintaan model tidak akan dikirim kali ini. Periksa status terakhir di pusat tugas, buka proyek terkait, jalankan operasi yang sama secara manual, lalu periksa templatnya.

## 16. Akses MCP

![Akses MCP](../screenshots/12-mcp.png)

Aktifkan di halaman “Pengaturan → Akses MCP” di sisi kiri. Bentuk endpoint:

```
http://127.0.0.1:7861/mcp/
```

Variabel lingkungan `PORT` menentukan port pilihan layanan lokal (default 7861). MCP menggunakan port yang sedang dipakai layanan lokal. Jika alamat berubah, salin URL MCP yang baru dari pengaturan dengan sekali klik dan perbarui URL di klien eksternal.

Klien MCP umum: pilih Streamable HTTP pada transport, dan isi URL dengan alamat saat ini yang ditampilkan di pengaturan. Jika token diatur, tambahkan header permintaan `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Cakupan alat

Secara bawaan, “Pilihan” menyediakan alat alur kerja tingkat tinggi. “Penuh” juga dapat memanggil alat yang dibuat berdasarkan antarmuka.

Setelah mengganti cakupan, hubungkan ulang klien dan segarkan daftar alat.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Alur kerja tugas panjang

1. Panggil alat `start_*` → mengembalikan `{job_id}`.
2. Panggil `wait_job(job_id)` untuk menunggu (secara bawaan paling lama 60 detik, dan dapat diperpanjang).
3. Jika hasilnya `waiting_input` (misalnya konfirmasi terjemahan bawaan atau tinjauan ulang tersemat), susun jawaban menurut `question.type` lalu panggil `answer_job`, kemudian lanjutkan dengan `wait_job`.
4. `succeeded` → `result` → `path` / `download_url`

### Tindakan berbahaya dan keamanan

- Menghapus proyek, impor timpa, dan lain-lain memerlukan `confirm=true` secara eksplisit. Jika tidak, alat akan menolak dan menjelaskan akibatnya.
- Endpoint MCP hanya memantau mesin lokal. Token opsional hanya memvalidasi `/mcp` dan **tidak memblokir `/api`** (WebUI dan proses lain di mesin ini tetap dapat langsung mengakses API, dengan tingkat kepercayaan yang sama seperti saat MCP tidak diaktifkan).
- Setelah token diatur, permintaan tanpa Bearer yang benar akan mengembalikan 401. Permintaan yang membawa Origin peramban selalu ditolak (mencegah halaman web berbahaya mengakses MCP di mesin ini).

## 17. Font di dalam aplikasi

Aplikasi tidak menyertakan font. Tambahkan font yang mendukung karakter bahasa terjemahan dan boleh didistribusikan.

- Daftar menampilkan semua font di dalam aplikasi: nama, format, ukuran, dan lokasi penyimpanan. Pratinjau setiap font sistem memakai teks contoh dalam bahasa antarmuka aplikasi yang sedang aktif.
- **Tambahkan font**: pilih file `.ttf`, `.otf`, atau `.ttc` di komputer, dan beberapa file dapat dipilih sekaligus. Font disimpan di folder `fonts` di dalam direktori data
- **Hapus**: font di direktori data dapat dihapus. Jika dipakai sebagai font pengganti oleh proyek, proyek-proyek itu akan ditampilkan lebih dulu dan baru dihapus setelah dikonfirmasi. Font di direktori program tidak dapat dihapus
- Untuk font yang tidak dapat ditampilkan langsung oleh peramban, termasuk `.ttc`, sistem mencoba membuat pratinjau gambar dari mesin gim. Tidak semua glif dijamin tampil. Font tersebut tetap dapat digunakan sebagai pengganti saat mengekspor.

Saat mengekspor gim, harus ada setidaknya satu font di dalam aplikasi. Jika tidak ada, ekspor akan berhenti dan memberi tahu Anda.

## 18. Konfigurasi font

Konfigurasi font proyek dan pratinjau ekspor dengan file font menampilkan bahasa sasaran dan bahasa antarmuka sekaligus, hanya sekali jika keduanya sama. Jika bahasa asli game diketahui dan berbeda dari keduanya, pengaturan font proyek juga menampilkan contoh teks dalam bahasa tersebut. Pratinjau hanya menampilkan sebagian karakter. Lihat dulu contoh dan peringatan huruf yang hilang. Setelah diekspor, Anda tetap harus memeriksa pergantian baris, tata letak kanan-ke-kiri, huruf bersambung, pemotongan menu, dan hasil saat kembali ke versi asli di dalam gim.

Di sini Anda menentukan font pengganti untuk setiap font gim saat mengekspor. Konfigurasi disimpan di dalam proyek dan baru berlaku setelah diekspor ulang.

- **Font pengganti bawaan**: saat mengekspor, setiap font yang terdeteksi secara bawaan diganti dengan font ini
- **Font yang terdeteksi**: berasal dari tiga tempat, yaitu font bawaan mesin, file font di direktori gim, dan font di dalam paket gim. Setiap baris menampilkan pratinjau font asli, pilihan pengganti, dan pratinjau setelah diganti
- Anda dapat memilih salah satu dari tiga cara berikut untuk setiap font.
- **Ikuti font bawaan**: ganti dengan font pengganti bawaan yang dipilih di atas
- **Jangan ganti**: pertahankan font asli gim, cocok untuk gim yang font aslinya sudah memuat glif yang dibutuhkan
- **Tentukan font**: ganti dengan font lain di dalam aplikasi
- Jika cara skrip gim merujuk font tidak sama dengan nama filenya, misalnya berbeda huruf besar-kecil atau memakai garis miring di depan, penggantian saat mengekspor tetap berjalan benar

Jika tidak ada file font yang dapat dipratinjau, halaman akan menjelaskannya secara langsung. Untuk font yang tidak dapat diurai langsung oleh peramban, termasuk `.ttc`, sistem mencoba membuat pratinjau gambar dari mesin gim tanpa menjamin semua glif. Penggantian font itu sendiri tidak terpengaruh.

## 19. Statistik pemakaian

Beranda → Pengaturan → Statistik pemakaian

Pembaruan otomatis mempertahankan halaman, urutan, dan posisi gulir. Laporan mencantumkan tarif yang terdeteksi belum diisi dan jumlah permintaan yang terdampak untuk setiap tarif.

Pilih tanggal mulai dan akhir, lalu saring menurut proyek, penyedia, model, tugas, atau status. Lihat tren per jam, hari, bulan, atau tahun. Warnai menurut model, jenis Token, atau proyek, lalu arahkan kursor untuk melihat pemakaian tiap bagian. Klik batang untuk memeriksa periode tersebut.

Linimasa di “Log permintaan” mencakup semua catatan tersimpan yang sesuai dengan filter. Klik item linimasa atau baris tabel untuk memeriksa permintaan, respons, pemakaian, dan durasi di dalam dialog. Aktifkan “Ikuti terbaru” untuk menyegarkan otomatis, dan pemilihan manual akan menjeda mode ikuti.

Catatan panggilan model disimpan di app.db pada mesin ini. Sekitar 500 detail permintaan terakhir mungkin memuat teks gim dan terjemahan, jadi bagikan dengan hati-hati. Mengosongkan detail akan menghapus permintaan dan respons semua proyek, tetapi ringkasan pemakaian tetap disimpan.

Input dipisahkan menjadi input biasa, pembacaan cache, dan penulisan cache. Bagian yang tidak dapat ditentukan kategorinya ditampilkan sebagai input tidak dirinci, dan metrik yang tidak dilaporkan ditampilkan sebagai tidak diketahui.

Di “Konfigurasi harga”, pilih mata uang lalu isi harga per juta Token untuk input biasa, keluaran, pembacaan cache, dan penulisan cache. Kosongkan bila tidak diketahui, dan isi 0 bila gratis. Mata uang berbeda dijumlahkan terpisah.

Setelah harga per periode waktu diaktifkan, Anda dapat memilih waktu lokal permintaan atau offset UTC tetap. Rentang waktu boleh melewati tengah malam, mencakup menit mulai dan tidak mencakup menit selesai, serta tidak boleh tumpang tindih. Rentang yang tidak tercakup memakai harga satuan bawaan. Jika catatan riwayat tidak memiliki presisi waktu sehingga harga yang berlaku tidak dapat dipastikan, biaya aslinya dipertahankan.

Secara bawaan hanya permintaan yang dikirim setelah disimpan yang dihargai. Setelah mencentang “Timpa biaya riwayat” dan mengonfirmasi, catatan yang dapat dihargai secara akurat untuk konfigurasi, endpoint, dan model saat ini akan dihitung ulang dengan harga baru. Catatan yang tidak dapat dipastikan tetap memakai nilai aslinya, dan catatan penetapan harga asli tetap disimpan.

Setelah mengganti penyedia atau alamat API, atur ulang harga satuannya.

**Beranda → Pengaturan → Statistik pemakaian → Kuota dan anggaran · Hanya akses lokal**

- **Batas bersama untuk permintaan serentak · RPM · TPM** Semua proyek berbagi batas ini. RPM membatasi permintaan per menit dan TPM membatasi token per menit. 0 berarti tanpa batas.
- **Batas biaya harian** Peringatan anggaran hanya memberi tahu. Anggaran ketat memblokir permintaan jika saldo tidak cukup, tarif tidak tersedia, atau batas biaya belum diverifikasi. Atur batas harian menurut mata uang dan selisih UTC. Sebelum setiap percobaan, termasuk percobaan ulang, anggaran ketat mencadangkan biaya maksimum input dan output yang dapat ditagih. Permintaan juga diblokir jika mata uang tidak tercakup atau saldo tidak diketahui.
- **Batas input yang ditagih per model (Token)** Masukkan batas per permintaan yang dikonfirmasi penyedia, termasuk pesan, alat, dan cache.
- **Menunggu pemeriksaan → Verifikasi biaya** Gunakan tagihan penyedia. Jangan isi 0 jika biaya tidak diketahui. Jangan masukkan kunci atau isi pesan. Jika biaya melebihi cadangan, verifikasi di “Diselesaikan” sebelum mengirim permintaan lain.

> Setelah peningkatan dari v0.5.16, rincian permintaan lama yang masih tersimpan dapat dilihat, tetapi tidak akan ditambahkan ke ringkasan pemakaian. Untuk memeriksa biaya riwayat, rujuk tagihan penyedia layanan.

## 20. Preferensi

**Preferensi → Layanan LAN** · Nonaktif secara default. Gunakan HTTPS setelah diaktifkan. Aktifkan hanya di jaringan tepercaya. Pengguna yang masuk dapat mengubah proyek, menjalankan tugas, dan memakai model berbayar yang dikonfigurasi.

Secara default, layanan lokal mengutamakan port 7861 dan layanan LAN mengutamakan port 7862. Jika port pilihan sedang digunakan atau dicadangkan oleh sistem, layanan otomatis memilih port yang tersedia dan menampilkan alamat pilihan serta alamat yang digunakan. Pengaturan tetap sama. Saat dijalankan kembali, layanan akan mencoba port pilihan terlebih dahulu. Lihat alamat HTTPS saat ini di pengaturan layanan LAN.

Jika alamat lama tidak berfungsi setelah Anda berganti jaringan, pastikan alamat IPv4 lokal yang disarankan untuk komputer ini sudah benar, lalu klik “Terapkan”. Jika kolom kata sandi dibiarkan kosong, kata sandi saat ini tetap berlaku.

- Izinkan akses LAN → LAN IPv4 → Port (7862) → Kata sandi (Minimal 12 karakter) → Terapkan
- `https://192.168.1.10:7862` · Nama pengguna `rt` · Periksa sidik jari SHA-256 sertifikat yang ditandatangani sendiri sebelum masuk.
- Dikelola variabel lingkungan · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Minimal 12 karakter)
- **Pilih file** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Path → Baca langsung tanpa mengunggah. Pilih paket utama beserta bagiannya sekaligus.
  - LAN → HTTPS

Bahasa aplikasi secara bawaan mengikuti sistem. Di preferensi Anda dapat mengganti bahasa yang dipakai antarmuka, prompt lengkap, dan keterangan analisis yang baru dibuat. Sasaran terjemahan bawaan proyek baru mengikuti aplikasi, dan juga dapat diubah di preferensi atau saat membuat proyek. Proyek yang sudah ada mempertahankan sasarannya. Mengganti antarmuka tidak akan menulis ulang terjemahan gim, analisis riwayat, atau tugas yang sedang berjalan. Saat tugas terjadwal berikutnya dipicu, bahasa aplikasi saat itu yang dipakai.

Preferensi disimpan otomatis. Jika gagal, klik “Coba simpan lagi”. Migrasi direktori data tetap memerlukan konfirmasi terpisah. Di Preferensi, Anda dapat melihat informasi tentang aplikasi dan memeriksa pembaruan.

Jika Anda pengguna versi lama dan meningkatkan pada sistem berbahasa non-Tionghoa, periksa dulu bahasa aplikasi. Templat khusus Tionghoa sederhana yang lama tetap tersimpan di bawah Tionghoa sederhana. Untuk terus memakainya, kembali ke Tionghoa sederhana, atau salin ke draf bahasa saat ini di pengaturan prompt, periksa, lalu simpan.

Setelah peningkatan, Anda dapat memilih “Pertahankan konfigurasi asli” atau “Masuk ke panduan pengaturan”. Mempertahankan konfigurasi asli tidak akan mengaktifkan pencadangan otomatis gim asli.

Jumlah hari penyimpanan log diubah di “Log aplikasi → Pengaturan log”.

## 21. Bahasa proyek

Saat pertama kali membuka proyek lama, periksa dulu bahasa sasaran dan layer penulisan. Pastikan bahasa tidak akan mengonversi terjemahan. Pratinjau entri yang terdampak lebih dulu, baru tentukan apakah akan memindahkan, mengarsipkan, atau memulihkan.

Memperbaiki bahasa hasil pengenalan teks asli tidak akan mengubah sasaran terjemahan. Pembaruan versi, perbaikan, dan impor paket proyek tetap memakai sasaran awal proyek. Impor antarproyek hanya berlaku bagi proyek dengan sasaran yang sama, dan Tionghoa sederhana serta tradisional tidak dapat saling diimpor secara langsung. Jika proyek lama memiliki layer terjemahan yang tidak dapat dikenali, cadangkan lebih dulu, lalu periksa bahasa terjemahan yang sudah ada di panel bahasa proyek. Pastikan tidak ada konversi terhadap terjemahan yang sudah ada.

### Mode bahasa sumber

Pengenalan otomatis → Tentukan manual / Tidak diketahui (konservatif)

Pengenalan ulang hanya memperbarui hasil dan bukti deteksi luring. Bahasa yang dikunci manual dan penimpaan manual tetap dipertahankan. Dampak perubahan mode atau bahasa selalu dipratinjau lebih dulu.

Koreksi manual per baris lebih diprioritaskan daripada penimpaan manual tingkat file atau adegan, lalu baru mengikuti pengaturan proyek atau pengenalan otomatis lokal.

### Layer penulisan aktif

Layer aktif membedakan huruf besar-kecil. Layer lama yang baca-saja dapat ditinjau dan dipindahkan, sedangkan layer nonaktif dapat dipratinjau untuk pengarsipan dan pemulihan.

- Hanya menambahkan entri yang belum diterjemahkan ke layer aktif, tanpa menimpa terjemahan yang sudah ada atau ikatan manual. Entri yang hanya ada di layer sumber dan file dari layer non-sasaran tetap dipertahankan sebagai baca-saja.
- Pengarsipan hanya memindahkan baris lama dari layer nonaktif yang sudah dikonfirmasi keluar dari tabel utama, dan menyimpan snapshot pemulihan lengkap. Layer aktif tidak ditulis ulang, dan pemindaian ulang biasa tidak akan menjalankan pengarsipan.
- Pemulihan akan mengembalikan ID, templat, terjemahan, konfirmasi manual, serta acuan tautan sesuai snapshot batch. Data yang ditambahkan setelahnya tidak akan ditimpa.

## 22. Ringkasan proyek

Buka Pusat tugas dari bilah samping Beranda. Di dalam proyek, buka Pusat tugas dari bilah atas. Bilah samping proyek tidak menyediakan akses ini. Gunakan bilah tab untuk mengganti tema dan Preferensi untuk melihat versi serta memeriksa pembaruan.

Pemeriksaan sebelum terjemahan → Tinjauan tautan nama / Tinjauan teks tersemat

Periksa dulu nama karakter, istilah, dan gaya, lalu terjemahkan antarmuka dan dialog secara bertahap. Sebelum mengekspor, periksa font, variabel, dan tag. Setelah mengekstrak hasil akhirnya, uji langsung menu, simpanan, dan cabang cerita.

### Pusat tugas

Di dalam proyek, tersedia bilah status dan panel tugas yang dapat ditarik keluar. Tugas latar belakang tetap berjalan saat Anda kembali ke Beranda atau menutup tab proyek.

Jika proyek asal suatu tugas lama dapat dipastikan, tugas tersebut ditampilkan dalam mode hanya baca di proyek itu. Jika proyek asalnya tidak dapat dipastikan, Anda dapat melihat catatannya di Pusat tugas di Beranda.

Untuk langkah yang dapat diukur, jumlah yang telah diproses dan totalnya tampil di atas bilah kemajuan keseluruhan, misalnya `12/30` atau `80/200 MiB`.

Log di bawah bilah kemajuan menampilkan tahapan, batch, dan hasil beserta waktunya. Aplikasi menolak tugas baru dan penyuntingan biasa yang bertentangan dengan tugas yang sedang berjalan. Saat model menerjemahkan, Anda dapat menyimpan terjemahan secara manual. Tindakan yang menghilangkan data seperti menghapus terjemahan terkait secara massal diblokir. Coba lagi setelah tugas yang sedang berjalan selesai.

Setelah peramban ditutup, tugas akan terus berjalan selama layanan latar belakang masih berjalan. Buka kembali antarmuka untuk melihat kemajuannya. Menghentikan layanan akan memutus tugas.

Setelah gagal atau terputus, periksa dulu tugas aslinya di pusat tugas. Bila dapat dicoba lagi, hanya entri yang belum selesai dalam cakupan aslinya yang dikerjakan. Jika cakupan tidak dapat dipastikan, kembali ke halaman asal dan pilih ulang. Permintaan yang sudah dikirim mungkin tetap ditagih.

### Statistik pemakaian

Catatan panggilan model disimpan di app.db pada mesin ini. Sekitar 500 detail permintaan terakhir mungkin memuat teks gim dan terjemahan, jadi bagikan dengan hati-hati. Mengosongkan detail akan menghapus permintaan dan respons semua proyek, tetapi ringkasan pemakaian tetap disimpan.

### Pertanyaan umum

- **Daftar proyek kosong setelah peningkatan.** Periksa dulu direktori data dan disk eksternal di “Konfigurasi path”. Simpan direktori lama dan baru, pastikan lokasi proyek lama, baru pindahkan. Jangan menimpa data asli dengan direktori kosong.
- **Ada terjemahan, tetapi setelah diekspor yang tampil justru teks asli.** Di “Bahasa proyek”, bandingkan penanda bahasa pada layer aktif dan di dalam skrip, perhatikan huruf besar-kecil, lalu periksa entri yang belum terlokasi serta peringatan variabel dan tag. Cadangkan dan pratinjau entri yang terdampak lebih dulu agar tidak membayar terjemahan dua kali.
- **Tugas lama tidak memiliki tombol coba lagi.** Jika cakupan tugas asli hilang, isi proyek sudah berubah, atau tidak ada lagi item yang perlu dilengkapi, periksa dulu hasil yang sudah disimpan, lalu kembali ke halaman asal dan pilih entri yang masih perlu diterjemahkan.
