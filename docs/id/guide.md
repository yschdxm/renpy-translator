# Alat penerjemah Ren'Py · Panduan pengguna

[README](README.md) · [Unduh](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Gunakan alat penerjemah Ren'Py untuk mengimpor folder gim atau arsip ZIP ke proyek lokal, periksa terjemahannya, lalu ekspor salinan gim untuk diuji.

> Impor hanya gim dari sumber tepercaya yang boleh Anda proses. Permintaan ke model dapat memuat teks sumber, terjemahan, dan konteks, serta dapat dikenai biaya. Uji terjemahan dengan sedikit teks terlebih dahulu.

Konfigurasi model → Pengelolaan proyek → Nama dan karakter → Teks antarmuka → Dialog → Konfigurasi fon → Ekspor gim

## 1. Konfigurasi model

![Konfigurasi model](../screenshots/07-settings.png)

Pilih penyedia atau atur API kompatibel sendiri, masukkan kunci dan ID model, lalu periksa ukuran jendela konteks serta panjang keluaran maksimum. Uji koneksi, simpan, lalu aktifkan konfigurasi.

Konfigurasi aktif berlaku untuk semua proyek. Pengambilan daftar model hanya membaca katalog. Masukkan kapasitas berdasarkan batas aktual layanan. Token penalaran dapat mengurangi kuota keluaran. Jika panjang keluaran maksimum kosong setelah pemutakhiran, isi kembali.

Di pengaturan lanjutan, Anda dapat menyesuaikan suhu dan mode penalaran. Cache eksplisit dinonaktifkan secara bawaan dan hanya tersedia untuk kombinasi alamat layanan dan model tertentu. Penulisan atau penyimpanan data di cache dapat dikenai biaya.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Konfigurasi jalur

![Konfigurasi jalur](../screenshots/11-paths.png)

Program mencari SDK sesuai versi engine dan mencoba mengunduhnya jika belum tersedia. Jika program menggunakan versi pengganti, periksa log tugas. Sebelum memindahkan data, tunggu hingga tugas selesai dan pilih folder kosong. Jangan tutup program selama pemindahan.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Sebelum memperbarui aplikasi, ekspor paket proyek, hentikan layanan latar belakang, lalu salin seluruh direktori data. Simpan cadangan gim asli secara terpisah. Untuk kembali ke versi sebelumnya, buka salinan sebelum pembaruan dengan aplikasi versi lama dan simpan secara terpisah terjemahan yang dibuat dengan versi baru.

> Simpan cadangan lengkap di luar kedua folder dan sediakan ruang untuk salinan seluruh data. Aplikasi menyalin dan memeriksa berkas sebelum beralih, lalu hanya menghapus berkas asli yang cocok. Pembaruan aplikasi saja tidak memerlukan pemindahan data.

## 3. Pengelolaan proyek

![Pengelolaan proyek](../screenshots/01-projects.png)

Saat membuat proyek, pilih satu dari 41 bahasa sasaran. Secara bawaan, bahasa sasaran mengikuti bahasa antarmuka, tetapi dapat ditentukan di preferensi. Untuk menerjemahkan ke bahasa lain, buat proyek terpisah dari gim asli.

Pilih folder gim asli yang berisi subfolder game, unggah ZIP, atau buat proyek dari cadangan. Jika kode sumber tidak tersedia, Anda mungkin memerlukan unrpyc. Jika terjemahan dalam bahasa target terdeteksi, Anda dapat mempertahankan terjemahan tersebut, menghapus terjemahan lama hanya dari salinan kerja, atau membatalkan proses.

![Pengelolaan proyek](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Paket proyek menyimpan hasil pekerjaan penerjemahan, cadangan gim asli digunakan untuk perbaikan atau pembuatan proyek baru, dan gim hasil ekspor digunakan untuk uji coba. Ketiganya tidak dapat saling menggantikan.

### Cadangan gim

Menghapus proyek tetap menyisakan cadangan gim asli. Anda dapat menambahkan cadangan dengan versi yang sama untuk proyek lama. Mengubah folder cadangan eksternal tidak memindahkan cadangan lama. Periksa proyek terkait sebelum membersihkan cadangan.

`backups/originals/` · SHA-256

## 4. Nama dan karakter

![Nama dan karakter](../screenshots/02-names.png)

Tentukan dahulu terjemahan nama karakter utama. Operasi massal hanya mengisi entri yang kosong. Opsi untuk mempertahankan nama asli memengaruhi teks yang sudah ditautkan. Mengosongkan terjemahan nama akan membuang nama yang dimasukkan secara manual untuk karakter yang dipilih. Menghapus analisis hanya membuang profil karakter.

### Peninjauan tautan nama

Bandingkan teks sumber dan terjemahan untuk mengonfirmasi, menautkan secara manual, atau mengabaikan entri. Tindakan pada entri yang telah diproses dapat dibatalkan. Kotak centang di kepala tabel peninjauan memilih hasil penyaringan di semua halaman. Periksa jumlahnya sebelum mengirim.

Pastikan dulu cakupan yang akan ditinjau dan cara menangani hasil yang sudah ada. Untuk peninjauan nama orang, Anda dapat memilih untuk hanya menghasilkan saran atau menerapkan secara otomatis hasil yang memenuhi syarat. Membatalkan pemrosesan satu kelompok akan mempertahankan perubahan yang dibuat setelahnya.

> Impor hanya gim dari sumber tepercaya yang boleh Anda proses. Permintaan ke model dapat memuat teks sumber, terjemahan, dan konteks, serta dapat dikenai biaya. Uji terjemahan dengan sedikit teks terlebih dahulu.

## 5. Teks antarmuka

![Teks antarmuka](../screenshots/03-strings.png)

Cari teks sumber atau terjemahan. Kotak centang di kepala tabel memilih halaman saat ini. Gunakan menu untuk memilih seluruh hasil penyaringan. Menerjemahkan entri terpilih hanya mengisi kolom yang kosong. Klik terjemahan untuk mengeditnya, lalu tekan Ctrl/⌘+Enter untuk menyimpan. Periksa variabel dan tag di pratinjau sebelum mengganti teks secara massal.

### Teks tersemat

Pemindaian lokal tidak memanggil model. Periksa kode sumber agar kunci logika tidak dianggap sebagai teks tampilan. Peninjauan dengan AI mengirimkan kode yang relevan. Saat hasil ekstraksi diterapkan, seluruh entri yang menunggu akan diproses, apa pun filter yang sedang aktif.

Jika tugas gagal atau terhenti, periksa tugas awal di pusat tugas terlebih dahulu. Jika dapat dicoba lagi, proses hanya item yang belum selesai dalam cakupan awal. Jika cakupan tidak dapat dipastikan, kembali ke halaman awal tugas dan pilih ulang. Permintaan yang sudah dikirim masih dapat dikenai biaya.

## 6. Dialog

![Dialog](../screenshots/04-dialogue.png)

Saring berdasarkan karakter. Di menu lainnya, Anda dapat menulis atau membuat panduan gaya. Mode mendalam memakai referensi lengkap. Mode ringan tetap menyertakan istilah, nama, dan saran terjemahan. Mode batch murni tidak menyertakan referensi.

### Penyetelan dan penghentian

Jumlah entri referensi dapat diatur dari 0–200. Setiap batch hanya mengambil konteks sebelum entri pertamanya. Jumlah entri per batch disesuaikan secara otomatis. Pilih berhenti setelah batch saat ini selesai agar respons atas permintaan yang sudah dikirim dapat diterima dan terjemahan yang valid dapat disimpan.

Jika tugas gagal atau terhenti, periksa tugas awal di pusat tugas terlebih dahulu. Jika dapat dicoba lagi, proses hanya item yang belum selesai dalam cakupan awal. Jika cakupan tidak dapat dipastikan, kembali ke halaman awal tugas dan pilih ulang. Permintaan yang sudah dikirim masih dapat dikenai biaya.

## 7. Glosarium

![Glosarium](../screenshots/05-glossary.png)

Tambahkan teks sumber, terjemahan, dan jenis istilah. Saring berdasarkan sumber dan klik terjemahan untuk menyuntingnya. Saat memilih entri lintas halaman, tindakan kosongkan hanya menghapus terjemahan, sedangkan tindakan hapus membuang istilah terpilih secara permanen.

Setelah glosarium diaktifkan, istilah yang relevan dapat dijadikan acuan untuk terjemahan berikutnya. Mengubah istilah tidak menimpa terjemahan yang sudah ada.

## 8. Ekspor dan impor terjemahan

Ekspor tersedia dalam format Excel, Word, TXT, atau JSON. Saat mengimpor kembali JSON, entri dicocokkan berdasarkan teks sumber. Isi kembali terjemahan di Word baris demi baris dengan mempertahankan jenis, cakupan, jumlah baris, dan urutannya. Impor antarproyek memerlukan bahasa target yang sama. Tinjau konflik terlebih dahulu.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Paket proyek menyimpan hasil pekerjaan penerjemahan, cadangan gim asli digunakan untuk perbaikan atau pembuatan proyek baru, dan gim hasil ekspor digunakan untuk uji coba. Ketiganya tidak dapat saling menggantikan.

## 9. Peta percabangan cerita

![Peta percabangan cerita](../screenshots/09-story-graph.png)

Setelah peta dibuat, Anda dapat membuka cabang, mencari adegan, atau menuju akhir cerita. Pembuatan ulang dapat memanggil model lagi. Lompatan dinamis mungkin terlewat. Ringkasan AI hanya untuk referensi. Perenderan eksperimental dengan engine menjalankan kode gim, jadi aktifkan hanya untuk gim tepercaya.

## 10. Peta hubungan karakter

![Peta hubungan karakter](../screenshots/10-relations.png)

Saring berdasarkan faksi atau lihat karakter yang muncul bersama. Inferensi AI bisa keliru. Anda dapat menambahkan hubungan secara manual. Hubungan yang ditambahkan secara manual tetap ada saat peta dibuat ulang. Pengaturan perenderan engine digunakan bersama dengan peta cerita.

## 11. Ekspor gim

![Ekspor gim](../screenshots/06-export.png)

Tambahkan fon terlebih dahulu, lalu periksa entri yang belum diterjemahkan dan peringatan ekspor. Sesuai dukungan gim, pilih bahasa bawaan, tombol mengambang, atau tombol tersemat. Jika gim sudah memiliki menu bahasa, gunakan menu aslinya untuk menguji hasil ekspor.

Perbaiki variabel atau tag yang rusak pada setiap item. Jika tidak diperbaiki, item tersebut akan tetap menggunakan teks sumber saat diekspor. Jika terjemahan bertentangan dengan istilah atau nama orang yang sama, terjemahan pada item tersebut diutamakan.

Saat mengekspor, aplikasi memeriksa kesalahan kompilasi. Perbaikan otomatis dapat memanggil model, menulis ulang terjemahan, atau melewati teks tersemat yang bermasalah. Jika ekspor masih gagal, periksa skrip terkait dengan merujuk pada log tugas.

`exports/<project>/<project>-translated.zip`

Periksa nama karakter, istilah, dan gaya terlebih dahulu, lalu terjemahkan antarmuka dan dialog secara bertahap. Periksa fon, variabel, dan tag sebelum mengekspor. Ekstrak hasil ekspor, lalu jalankan gim untuk menguji menu, simpanan, dan percabangan cerita.

## 12. Pembaruan versi dan perbaikan proyek

Saat ada versi gim baru, pilih pembaruan versi, sediakan gim asli versi baru, lalu periksa laporan pembaruan. Pemutakhiran perangkat lunak biasa akan memigrasikan basis data proyek secara otomatis. Jika ekspor proyek lama bermasalah, perbaiki dengan gim asli versi yang sama atau cadangan yang sudah ditautkan. Hindari paket ekspor yang sudah diterjemahkan.

### Memperbarui dan kembali ke versi sebelumnya

Sebelum memperbarui aplikasi, ekspor paket proyek, hentikan layanan latar belakang, lalu salin seluruh direktori data. Simpan cadangan gim asli secara terpisah. Untuk kembali ke versi sebelumnya, buka salinan sebelum pembaruan dengan aplikasi versi lama dan simpan secara terpisah terjemahan yang dibuat dengan versi baru.

> Anda dapat memilih bahasa penginstal. Saat pertama kali, bahasa tampilan Windows dipilih secara default atau bahasa Inggris jika tidak tersedia. Pembaruan menyarankan pilihan terakhir dan pencopotan menggunakan bahasa instalasi. Di Windows, pencopotan aplikasi secara default mempertahankan data. Dalam mode interaktif, Anda dapat mengonfirmasi penghapusan data aplikasi di folder yang ditampilkan, termasuk proyek dan cadangan lokal. Pencopotan dalam mode senyap selalu mempertahankan data.

**Windows · v0.1.0–v0.5.16**　Di Windows, penghapusan aplikasi menghapus seluruh folder instalasi. Simpan data dan cadangan di luar folder tersebut.

Saat pertama kali membuka proyek lama, periksa bahasa sasaran dan lapisan tempat perubahan ditulis. Mengonfirmasi bahasa tidak mengonversi terjemahan. Tinjau item yang terdampak sebelum memutuskan untuk memigrasikan, mengarsipkan, atau memulihkannya.

## 13. Pengaturan prompt

Templat proyek didahulukan daripada templat global. Bahasa antarmuka menentukan kumpulan templat yang digunakan. Konten kustom lama dalam bahasa Mandarin Sederhana tetap tersedia di bagian bahasa tersebut. Jika variabel target tidak ada, periksa templat sebelum mengonfirmasi penggunaannya atau beralih ke templat bawaan. Pratinjau luring menggunakan contoh sintetis.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Log aplikasi

Saring berdasarkan kata kunci, tingkat, dan modul. Di pengaturan log, Anda dapat mengekspor paket diagnostik yang telah disamarkan atau mengaktifkan log terperinci untuk sementara. Log disimpan selama 30 hari secara bawaan. Memperpendek masa penyimpanan menghapus log kedaluwarsa secara permanen. Log permintaan model dikelola secara terpisah.

`logs/` · `app.log`

### Log permintaan

Detail sekitar 500 permintaan terbaru dapat berisi teks sumber dan terjemahan. Mengosongkan detail akan menghapus permintaan dan respons dari semua proyek serta mempertahankan ringkasan penggunaan.

## 15. Tugas terjadwal

Pilih proyek dan cakupan, lalu atur hitung mundur, waktu mulai, atau rentang waktu. Rentang waktu dapat melewati tengah malam. Saat rentang berakhir, tugas yang masih berjalan akan dibatalkan. Jadwal yang terlewat saat layanan berhenti tidak dijalankan kembali. Jika templat menunggu konfirmasi, periksa secara manual sebelum memulai.

`23:00–05:00`

Setelah peramban ditutup, tugas akan terus berjalan selama layanan latar belakang masih aktif. Buka kembali antarmuka untuk melihat kemajuan. Menghentikan layanan akan menyela tugas yang sedang berjalan.

Jika tugas gagal atau terhenti, periksa tugas awal di pusat tugas terlebih dahulu. Jika dapat dicoba lagi, proses hanya item yang belum selesai dalam cakupan awal. Jika cakupan tidak dapat dipastikan, kembali ke halaman awal tugas dan pilih ulang. Permintaan yang sudah dikirim masih dapat dikenai biaya.

## 16. Koneksi MCP

![Koneksi MCP](../screenshots/12-mcp.png)

Setelah diaktifkan, salin endpoint yang sebenarnya dan pilih Streamable HTTP di klien. Sambungkan kembali setelah beralih antara perangkat pilihan dan perangkat lengkap. Token hanya melindungi endpoint MCP. Web API lokal tidak dilindungi oleh token tersebut. Izinkan hanya klien tepercaya untuk beroperasi.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Fon dalam aplikasi

Tambahkan fon yang mendukung aksara target dan boleh didistribusikan. Anda dapat memilih beberapa berkas sekaligus. Ekspor akan berhenti jika tidak ada fon yang dapat digunakan. Sebelum menghapus fon, lihat proyek mana yang menggunakannya.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Konfigurasi fon

Tentukan fon pengganti bawaan untuk proyek saat ini. Untuk setiap fon, Anda juga dapat mempertahankan fon asli atau menentukan pengganti lain. Setelah mengubah pengaturan, ekspor ulang dan periksa apakah ada karakter yang hilang atau masalah sambungan huruf, pemenggalan baris, atau tata letak kanan ke kiri di dalam gim.

Periksa nama karakter, istilah, dan gaya terlebih dahulu, lalu terjemahkan antarmuka dan dialog secara bertahap. Periksa fon, variabel, dan tag sebelum mengekspor. Ekstrak hasil ekspor, lalu jalankan gim untuk menguji menu, simpanan, dan percabangan cerita.

## 19. Statistik penggunaan

Saring berdasarkan waktu, proyek, penyedia, dan model. Klik permintaan untuk melihat detailnya. Tentukan harga per sejuta Token. Kolom kosong berarti harga belum diketahui, dan nol berarti gratis. Harga dapat diatur berdasarkan rentang waktu. Penghitungan ulang biaya sebelumnya memerlukan konfirmasi tersendiri.

### Log permintaan

Detail sekitar 500 permintaan terbaru dapat berisi teks sumber dan terjemahan. Mengosongkan detail akan menghapus permintaan dan respons dari semua proyek serta mempertahankan ringkasan penggunaan.

`data/app.db`

> Setelah memperbarui dari v0.5.16, detail permintaan lama yang tersimpan tetap terlihat tetapi tidak masuk dalam total penggunaan. Periksa biaya sebelumnya pada tagihan penyedia.

## 20. Preferensi

Bahasa aplikasi mengikuti bahasa sistem secara bawaan. Bahasa ini juga memengaruhi prompt dan analisis yang baru dibuat. Mengubah bahasa antarmuka tidak menulis ulang terjemahan yang sudah ada. Preferensi disimpan secara otomatis. Jika penyimpanan gagal, coba lagi. Pemindahan folder data memerlukan konfirmasi tersendiri.

Saat membuat proyek, pilih satu dari 41 bahasa sasaran. Secara bawaan, bahasa sasaran mengikuti bahasa antarmuka, tetapi dapat ditentukan di preferensi. Untuk menerjemahkan ke bahasa lain, buat proyek terpisah dari gim asli.

## 21. Bahasa proyek

Bahasa sumber dapat dideteksi secara otomatis atau ditentukan secara manual. Koreksi pada satu baris didahulukan daripada pengaturan berkas dan adegan. Nama lapisan terjemahan tujuan peka terhadap huruf besar dan kecil. Migrasi hanya mengisi bagian kosong dan mempertahankan tautan yang dibuat secara manual. Setelah lapisan yang tidak aktif diarsipkan, Anda dapat melihat pratinjau pemulihan per batch.

Saat pertama kali membuka proyek lama, periksa bahasa sasaran dan lapisan tempat perubahan ditulis. Mengonfirmasi bahasa tidak mengonversi terjemahan. Tinjau item yang terdampak sebelum memutuskan untuk memigrasikan, mengarsipkan, atau memulihkannya.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Ringkasan proyek

Lihat progres penerjemahan dan saran langkah berikutnya. Dari pemeriksaan praterjemahan, buka penautan nama atau peninjauan teks tersemat. Panduan awal dapat dibuka kembali kapan saja melalui menu bantuan.

Periksa nama karakter, istilah, dan gaya terlebih dahulu, lalu terjemahkan antarmuka dan dialog secara bertahap. Periksa fon, variabel, dan tag sebelum mengekspor. Ekstrak hasil ekspor, lalu jalankan gim untuk menguji menu, simpanan, dan percabangan cerita.

### Pusat tugas

Muat ulang halaman untuk melihat kembali tugas. Jika perlu konfirmasi, buka tugas yang bersangkutan dan periksa masalahnya sebelum melanjutkan.

Setelah peramban ditutup, tugas akan terus berjalan selama layanan latar belakang masih aktif. Buka kembali antarmuka untuk melihat kemajuan. Menghentikan layanan akan menyela tugas yang sedang berjalan.

Jika tugas gagal atau terhenti, periksa tugas awal di pusat tugas terlebih dahulu. Jika dapat dicoba lagi, proses hanya item yang belum selesai dalam cakupan awal. Jika cakupan tidak dapat dipastikan, kembali ke halaman awal tugas dan pilih ulang. Permintaan yang sudah dikirim masih dapat dikenai biaya.
