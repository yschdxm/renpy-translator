<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logo Alat Penerjemah Gim Ren'Py">

# Alat Penerjemah Gim Ren'Py

**Ruang kerja AI terpadu untuk pelokalan novel visual**
<br>
<sub>Mulai dari mengimpor dan mengekstrak gim secara otomatis, menyempurnakan terjemahan dengan konteks profil karakter, dan meneruskan terjemahan saat versi berganti, hingga memperbaiki kompilasi secara otomatis dan membuat paket dengan sekali klik</sub>

<br>

[![Versi terbaru](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Versi%20terbaru)](https://github.com/yschdxm/renpy-translator/releases)
[![Total unduhan](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Total%20unduhan)](https://github.com/yschdxm/renpy-translator/releases)
[![Platform yang didukung](https://img.shields.io/badge/Platform%20yang%20didukung-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Engine Ren'Py](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Dukung%20pengembangan-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Masalah yang diatasi](#mengapa-alat-ini-diperlukan) · [Kemampuan inti](#ringkasan-kemampuan-inti) · [Alur kerja pelokalan](#selesaikan-pelokalan-dalam-lima-langkah) · [Unduh cepat](#mulai-cepat) · [Panduan penggunaan lengkap](guide.md) · [Pengembangan dan arsitektur](#pengembangan-dan-arsitektur-teknis) · [Dukung pengembangan](#-dukung-pengembangan)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animasi demo pembuka Alat Penerjemah Gim Ren'Py" width="100%">
</picture>

</div>

**Impor**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Ekspor**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Eksperimental)

Ekstrak seluruh ZIP Android dan instal APK sesuai petunjuk README.txt. Saat pertama kali dibuka, pilih folder atau semua file .rtdata sekaligus. Panduan instalasi dan petunjuk pemilihan bagian di aplikasi menggunakan bahasa target proyek. Pemilih berkas sistem menggunakan bahasa perangkat.

- **ZIP dengan struktur asli**　Jika berhasil, berkas bernama sama akan ditimpa.
- **Paket per platform**　Paket disimpan per batch dan platform.

<br>

## Mengapa alat ini diperlukan

Saat melokalkan novel visual Ren'Py dengan cara tradisional, 80% upaya sering habis untuk **menangani galat ekstraksi, terjemahan mesin yang merusak imersi, pengerjaan ulang setelah pembaruan versi, dan gim yang berhenti mendadak saat diekspor**. Alat ini dirancang ulang untuk mengatasi kendala nyata di sepanjang proses pelokalan.

| Mimpi buruk pelokalan Ren'Py secara tradisional | Solusi dari Alat Penerjemah Gim Ren'Py |
| :--- | :--- |
| **Kerumitan ekstraksi dan lingkungan kerja**<br>Arsip `.rpa`, `.rpyc` tanpa kode sumber, dan versi SDK Ren'Py 7.x / 8.x yang tidak cocok | **Buat proyek dengan sekali klik dengan memilih folder atau menyeret zip**. Alat mendeteksi versi engine, mengutamakan pengunduhan SDK yang cocok, mengekstrak paket, dan melakukan dekompilasi secara otomatis agar proyek langsung siap digunakan. |
| **Terjemahan mesin tidak selaras dan merusak imersi**<br>Nama orang diterjemahkan sembarangan, istilah khusus berubah-ubah, dan semua karakter berbicara dengan gaya yang sama | **Terjemahan AI yang cermat dan peka konteks**. Satu panggilan sekaligus menerjemahkan nama dan menyusun profil kepribadian serta kebiasaan bicara karakter. Istilah otomatis terkumpul dalam glosarium dan dimasukkan secara tepat per batch agar lebih hemat Token. |
| **Entri terlewat dan engine berhenti saat ekspor**<br>Tombol yang tidak dibungkus `_()` di kode sumber tidak ikut diterjemahkan, tanda `%` tanpa escape memicu galat, dan font Inggris yang ditentukan langsung di kode menampilkan kotak. | **Pindai teks tersemat, perbaiki kompilasi, dan buat paket**. Alat memindai teks tersemat dalam kode sumber secara lokal, menyediakan peninjauan AI opsional, otomatis meng-escape tanda `%` yang lepas dan mengganti font terjemahan. Saat ekspor, alat menggunakan SDK untuk memvalidasi dan mencoba memperbaiki galat kompilasi secara otomatis. |
| **Sekali gim diperbarui, semua kerja terjemahan terasa sia-sia**<br>Setelah pengembang merilis versi baru, puluhan ribu kalimat terjemahan lama sulit dipindahkan dan dicocokkan. | **Tingkatkan versi langsung dengan sekali klik pada “Perbarui versi”**. Terjemahan disalin jika teks sumber cocok persis. Kalimat yang sedikit berubah diisi terlebih dahulu berdasarkan kecocokan perkiraan dan dimasukkan ke daftar peninjauan. Jika peningkatan gagal atau dibatalkan, versi lama otomatis dipulihkan. |
| **Menerjemahkan puluhan ribu kalimat melelahkan dan menutup jendela langsung menghentikan proses**<br>Menutup antarmuka memutus tugas, tidak ada yang berjaga saat harga API turun separuh pada tengah malam, dan tugas sulit diserahkan kepada asisten AI. | **Tiga antarmuka yang selalu tersedia, tugas terjadwal, dan koneksi MCP langsung**. Baki sistem, desktop, dan WebUI berjalan terpisah dari layanan latar belakang. Batch dapat dijadwalkan melewati tengah malam. Claude Code / Cursor dapat dihubungkan untuk mengoperasikan alat secara langsung. |

---

## Ringkasan kemampuan inti

Saat membuat proyek baru, Anda dapat memilih salah satu dari 41 bahasa target, termasuk bahasa Tionghoa Sederhana dan Tradisional. Setiap proyek memiliki satu bahasa target tetap. Anda dapat membuat beberapa terjemahan terpisah untuk gim yang sama dari cadangan gim asli. Bahasa antarmuka dapat mengikuti sistem atau dipilih secara manual. Prompt memuat aturan sesuai bahasa antarmuka dan target proyek. Saat pertama kali digunakan, templat kustom lama dapat diperiksa dan dipertahankan.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Ringkasan lima kemampuan inti" width="100%">
  </picture>
</div>

<br>

### Peta percabangan cerita dan peta hubungan karakter (fitur eksperimental)

Selain alur utama penerjemahan dan ekspor, tersedia dua tampilan visual tambahan untuk novel visual berskala besar.

- **Peta percabangan cerita**. Alat menganalisis skrip gim secara statis, termasuk pilihan menu, lompatan, pemanggilan, dan pemulihan lompatan dinamis secara statis. AI merangkum setiap adegan. Kartu adegan memuat gambar mini dan warna progres terjemahan (`hijau=lengkap` / `kuning=sebagian` / `abu-abu=belum diterjemahkan`). Anda dapat melompat ke akhir cerita, membuka jalur hasil pencarian secara otomatis, memfilter berdasarkan berkas, dan memperbarui peta secara inkremental.
- **Peta hubungan karakter**. AI membaca seluruh dialog untuk menyimpulkan faksi dan jejaring hubungan. Anda dapat memfilter faksi, menampilkan atau menyembunyikan sisi yang menandai kemunculan bersama, serta menambah, menghapus, dan menyunting hubungan secara manual. Penghitungan ulang oleh AI mempertahankan hubungan manual. Kartu karakter menampilkan avatar dari sprite dan daftar hubungan.
- **Perenderan dengan engine (eksperimental)**. Secara bawaan, Pillow merakit gambar mini dan sprite. Jika diaktifkan, fitur ini menjalankan kode gim, jadi gunakan hanya pada gim tepercaya. Alat menggunakan engine Ren'Py milik gim itu sendiri untuk memutar ulang dan merender di sandbox, dengan dukungan animasi ATL asli, sprite berlapis layeredimage, dan CG.

> [!WARNING]
> **Tentang fitur eksperimental**. Peta percabangan dibuat dari analisis skrip statis dan ringkasan AI. Peta hubungan karakter disimpulkan AI dari dialog. **Kedua peta belum diverifikasi sepenuhnya dan tidak dijamin cocok persis dengan alur atau hubungan karakter sebenarnya**. Keduanya hanya untuk rujukan dan tidak memengaruhi alur utama penerjemahan dan ekspor.
> Perenderan dengan engine masih sangat eksperimental. Inisialisasi gim yang sangat dikustomisasi dapat menghasilkan render yang gagal atau tidak lengkap. Kegagalan dilaporkan dengan jelas tanpa beralih otomatis secara diam-diam. Anda dapat menonaktifkan fitur ini kapan saja untuk kembali ke komposisi gambar dengan Pillow.

<details>
<summary><b>📋 Buka daftar lengkap fitur (pengelolaan proyek / penyempurnaan terjemahan / model AI / diagnostik tugas)</b></summary>

<br>

- **Pengelolaan proyek**
  - Dari pustaka proyek di Beranda, Anda dapat membuka beberapa proyek sekaligus dan mengerjakan tiap proyek di tab tersendiri. Untuk melihat dua proyek berdampingan, seret salah satu tab ke luar jendela.
  - Secara default, proyek menggunakan model global. Pilih konfigurasi lain di bagian “Mode terjemahan” dalam proyek. Jika konfigurasi itu dihapus, pilih penggantinya sebelum mengirim permintaan baru.
  - Seret tab proyek ke bilah tab jendela lain untuk memindahkannya ke sana. Jendela tambahan akan tertutup otomatis saat tab terakhirnya dipindahkan atau ditutup. Draf lokal tersimpan otomatis. Pilih Simpan untuk menerapkan perubahan ke proyek.
  - Sebelum memperbarui, mengganti nama, atau menghapus proyek, simpan perubahan dan tutup tab proyek tersebut.
  - Buat proyek dengan sekali klik dari folder atau paket zip gim. Ekstrak `.rpa` dan dekompilasi `.rpyc` secara otomatis (`unrpyc` hanya diperlukan untuk gim yang hanya berisi rpyc).
  - Deteksi otomatis kedua engine Ren'Py 8.x / 7.x dan cocokkan SDK secara tepat. Unduh SDK jika belum ada. Jika versi yang tepat tidak tersedia, gunakan versi mayor yang sama dan catat pemberitahuannya di log.
  - Deteksi otomatis terjemahan bawaan gim dalam bahasa target dan tampilkan dialog untuk menanganinya, agar tidak diimpor dua kali bersama templat SDK.
  - Ekspor atau impor paket proyek lengkap, dan gunakan ulang terjemahan antarproyek dengan bahasa target yang sama melalui pencocokan teks sumber, dengan perbandingan konflik satu per satu.
- **Penerjemahan nama dan analisis karakter**
  - Ekstrak definisi karakter secara otomatis, termasuk `DynamicCharacter` dan penampung nama yang dapat diubah pemain.
  - Jika nama bawaan untuk kolom kosong terdeteksi, hanya nama itu yang diterjemahkan. Nama yang diketik pemain tetap seperti semula.
  - Satu panggilan AI menerjemahkan nama dan menganalisis kepribadian, gaya bicara, serta saran penerjemahan. Dialog yang terlalu panjang dibagi otomatis, dan ukuran batch dihitung secara dinamis berdasarkan jendela konteks model.
- **Penyempurnaan dan penyuntingan terjemahan teks antarmuka dan dialog**
  - Pencarian, filter status (semua / belum diterjemahkan / sudah diterjemahkan / gagal), paginasi, pengurutan, dan filter karakter
  - Sempurnakan terjemahan di editor multibaris, lihat pratinjau cakupan filter lalu ganti teks secara massal, atau kosongkan dengan sekali klik beberapa entri terpilih maupun satu entri langsung di barisnya untuk mengembalikan status belum diterjemahkan.
  - Pilih cakupan seperti satu entri, entri tercentang, halaman ini, semua yang belum diterjemahkan, hasil filter saat ini, atau karakter tertentu. Konfirmasikan sebelum memulai dan hentikan kapan saja selama proses.
  - Beralih dengan sekali klik di antara tiga mode (mendalam dengan semua konteks / ringan dengan istilah, nama, dan saran / batch murni) serta 5 sakelar konteks terperinci.
  - Panduan gaya dapat ditulis sendiri atau dibuat oleh AI dari sampel dialog. Glosarium mendukung penambahan, penghapusan, penyuntingan secara visual, tampilan sumber teks, dan penyaringan berdasarkan cara penambahan.
  - Saat mengekstrak teks tersemat, Anda dapat melacak teks tetap yang diteruskan untuk ditampilkan di antarmuka. Tinjau konteksnya dalam kode sumber, lalu konfirmasikan entri yang akan ditambahkan ke tabel terjemahan.
- **Ekspor gim**
  - Isi terjemahan dialog dan teks antarmuka dengan sekali klik, tulis blok penimpaan nama karakter `translate python`, sisipkan font terjemahan (termasuk `font_replacement_map`), dan tambahkan akses ke pemilih bahasa.
  - Tangani jebakan format `%` Ren'Py secara otomatis (escape tanda `%` yang lepas, pertahankan `strftime`/`%(name)s`).
  - Hapus `.rpy` hasil dekompilasi secara otomatis agar paket jadi menjalankan bytecode asli gim. Jika proyek lama tidak memiliki cadangan bytecode skrip asli, paket ekspor akan membawa bytecode yang dikompilasi ulang oleh SDK, dan halaman ekspor serta log tugas akan memberitahukannya.
- **Konfigurasi model AI**
  - Mendukung antarmuka yang kompatibel dengan OpenAI dan protokol seperti Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go, dan lain-lain). Konfigurasi dapat diganti kapan saja, langsung berlaku tanpa memutus tugas yang sedang berjalan, dan dapat diuji melalui “Uji koneksi.”
  - Sakelar mode penalaran tiga posisi (ikuti bawaan / aktif / nonaktif, kompatibel dengan parameter thinking yang bentuknya serupa di DeepSeek V4, GLM, Doubao, dan lain-lain). Parameter temperature tidak dikirim jika dikosongkan.
  - OpenCode Go (`opencode.ai`) secara otomatis menyisipkan header sesi `x-opencode-session` yang stabil.
  - Ganti tema di bilah tab. Di Preferensi, Anda dapat melihat informasi tentang aplikasi dan memeriksa pembaruan melalui GitHub Release secara manual atau otomatis di latar belakang saat aplikasi dimulai.
- **Sistem tugas dan diagnostik**
  - Buka Pusat tugas dari bilah samping Beranda. Tugas panjang disimpan dan dijalankan di latar dengan log SSE waktu nyata. Di dalam proyek, tersedia panel tugas yang dapat ditarik keluar, bilah status, dan lencana proses aktif. Setelah halaman dimuat ulang atau aplikasi dimulai ulang, koneksi pulih dan peristiwa diputar kembali secara otomatis.
  - Tugas latar belakang tetap berjalan saat Anda kembali ke Beranda atau menutup tab proyek.
  - Log di bawah bilah kemajuan menampilkan tahapan, batch, dan hasil beserta waktunya. Aplikasi menolak tugas baru dan penyuntingan biasa yang bertentangan dengan tugas yang sedang berjalan. Saat model menerjemahkan, Anda dapat menyimpan terjemahan secara manual. Tindakan yang menghilangkan data seperti menghapus terjemahan terkait secara massal diblokir. Coba lagi setelah tugas yang sedang berjalan selesai.
  - Anda dapat menjadwalkan 15 jenis tugas. Pemindaian otomatis teks tersemat hanya menggunakan aturan lokal, tanpa memanggil model atau meminta konfirmasi. Verifikasi hanya memeriksa cadangan gim asli yang sudah ditautkan ke proyek tujuan.
  - Tugas interaktif dapat dijeda untuk menunggu konfirmasi manual, misalnya setelah terjemahan bawaan terdeteksi atau untuk meninjau teks tersemat. Setelah halaman dimuat ulang, dialog terbuka kembali secara otomatis.
  - Penerjemahan dapat dihentikan setelah batch ini selesai atau langsung dibatalkan. Percobaan ulang hanya mengisi entri yang belum selesai dalam cakupan tugas semula yang dapat dipastikan.
  - Saat menerjemahkan dialog atau teks antarmuka secara massal, aplikasi otomatis mencoba lagi jika aliran respons terputus. Setiap permintaan dicoba maksimal 3 kali termasuk percobaan pertama dan bisa dikenai biaya berulang. Tugas berhenti jika waktu tunggu untuk awal atau kelanjutan respons habis.
  - Halaman statistik penggunaan menampilkan tren berdasarkan model, jenis Token, dan proyek. Halaman ini mendukung harga per rentang waktu dan penghitungan ulang biaya historis. Detail dapat diperiksa di log permintaan. Log aplikasi dapat difilter berdasarkan kata kunci, tingkat, dan modul, dengan retensi bawaan 30 hari.
  - **Beranda → Pengaturan → Statistik pemakaian → Kuota dan anggaran · Hanya akses lokal** Peringatan anggaran hanya memberi tahu. Anggaran ketat memblokir permintaan jika saldo tidak cukup, tarif tidak tersedia, atau batas biaya belum diverifikasi.

</details>

---

## Selesaikan pelokalan dalam lima langkah

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Alur pelokalan lima langkah yang sepenuhnya otomatis" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Untuk tur antarmuka terperinci, penyetelan parameter, alur peninjauan teks tersemat, dan konfigurasi klien MCP, lihat [**Panduan Penggunaan**](guide.md) lengkap dengan ilustrasi.

---

## Mulai cepat

### 1. Unduh dan instal

Buka [**halaman Releases**](https://github.com/yschdxm/renpy-translator/releases) untuk mengunduh penginstal atau versi portabel sesuai sistem Anda.

| Platform | Format yang disarankan | Keterangan |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Penginstal tidak memerlukan hak administrator dan sudah menyertakan lingkungan dekompilasi. Versi portabel siap digunakan setelah diekstrak. |
| **macOS** | `*.dmg` | Paket `.app` asli (arsitektur sesuai paket yang dirilis) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Tersedia untuk `x86_64` dan `ARM64` |

### 2. Mulai dalam tiga langkah

Di Beranda, Anda dapat mengelola proyek, mengatur model, serta melihat statistik pemakaian dan log aplikasi.

1. **Jalankan aplikasi**. Setelah dijalankan, aplikasi tetap aktif di baki sistem. Klik kanan menu baki untuk memilih `Buka antarmuka`, `Buka di peramban`, atau `Hentikan layanan` kapan saja. Alamat bawaan WebUI adalah `http://localhost:7861`. **Preferensi → Layanan LAN** · Nonaktif secara default. Gunakan HTTPS setelah diaktifkan.
   Secara default, layanan lokal mengutamakan port 7861 dan layanan LAN mengutamakan port 7862. Jika port pilihan sedang digunakan atau dicadangkan oleh sistem, layanan otomatis memilih port yang tersedia dan menampilkan alamat pilihan serta alamat yang digunakan. Pengaturan tetap sama. Saat dijalankan kembali, layanan akan mencoba port pilihan terlebih dahulu.
   Lihat alamat HTTPS saat ini di pengaturan layanan LAN. MCP menggunakan port yang sedang dipakai layanan lokal. Jika alamat berubah, salin URL MCP yang baru dari pengaturan dengan sekali klik dan perbarui URL di klien eksternal.
2. **Konfigurasikan model AI**. Buka “Konfigurasi model” untuk menambahkan penyedia atau antarmuka kustom yang kompatibel dengan OpenAI (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go, dan lain-lain). Periksa jendela konteks dan panjang keluaran maksimum, klik “Uji koneksi,” lalu simpan dan aktifkan.
3. **Impor gim dan mulai menerjemahkan**. Di “Pengelolaan proyek,” pilih folder gim, seret paket `.zip`, atau gunakan cadangan gim asli, lalu pilih bahasa target. Ren'Py SDK yang cocok diunduh sesuai kebutuhan saat proyek dibuat. Anda juga dapat mengunduhnya secara manual terlebih dahulu di “Konfigurasi jalur.”

<details>
<summary><b>📁 Pemindahan folder data dan dependensi dekompilasi gim yang hanya berisi rpyc</b></summary>

<br>

#### Folder data
- **Versi portabel**. Jika tidak ada jalur kustom dan folder dapat ditulisi, data secara bawaan disimpan di folder yang sama dengan berkas executable. Sebelum meningkatkan versi, periksa jalur sebenarnya, keluar dari layanan, dan simpan cadangan lengkap di lokasi terpisah.
- **Versi terinstal**. Penginstal Windows secara bawaan menggunakan `%LOCALAPPDATA%\renpy-translator`. Jalur dapat diubah melalui penginstal atau “Konfigurasi jalur → Folder data” di aplikasi. Sebelum memindahkan data melalui aplikasi, letakkan cadangan di luar folder lama, folder baru, dan direktori instalasi. Menjalankan ulang penginstal akan mendeteksi versi saat ini secara otomatis dan mendukung **pembaruan langsung di jalur semula** (tetap memakai folder data yang sama) atau instalasi baru. Anda dapat memilih bahasa penginstal. Saat pertama kali, bahasa tampilan Windows dipilih secara default atau bahasa Inggris jika tidak tersedia. Pembaruan menyarankan pilihan terakhir dan pencopotan menggunakan bahasa instalasi. Di Windows, pencopotan aplikasi secara default mempertahankan data. Dalam mode interaktif, Anda dapat mengonfirmasi penghapusan data aplikasi di folder yang ditampilkan, termasuk proyek dan cadangan lokal. Pencopotan dalam mode senyap selalu mempertahankan data.

#### Dependensi dekompilasi (hanya untuk gim tanpa kode sumber yang hanya berisi rpyc)
- Penginstal Windows dan ZIP portabel sama-sama menyertakan `unrpyc` dan `python-embed`. Keduanya hanya dipanggil ketika `.rpyc` tanpa kode sumber yang sesuai terdeteksi.
- Di lingkungan pengembangan atau paket portabel Windows lama yang kekurangan komponen, unduh kode sumber [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), ekstrak dan beri nama `tools/unrpyc/`. Untuk lingkungan runtime yang dibekukan, ekstrak juga [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) ke `tools/python-embed/`. Jika belum dikonfigurasi saat membuka gim yang hanya berisi rpyc, petunjuk instalasi ditampilkan dengan jelas saat membuat proyek.

</details>

---

## Pengembangan dan arsitektur teknis

Sebelum berkontribusi, baca [panduan awal pengembangan](../../CONTRIBUTING.md). Isinya mencakup cara menjalankan aplikasi secara terisolasi, peran folder, [frontend dan UI](../../contributing/ui.md), [matriks pengujian](../../contributing/testing.md), dan [commit serta rilis](../../contributing/delivery.md).

**Tumpukan teknologi**. Backend `FastAPI + SSE + SQLite (Python 3.12)`, frontend `Vue 3 + TypeScript + Naive UI + Pinia`, dan `pywebview + pystray` untuk tiga antarmuka (baki sistem / jendela desktop / WebUI di peramban).

<details>
<summary><b>🛠️ Menjalankan dari kode sumber dan menguji</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Mode eksekusi** (WebUI bawaan di `http://localhost:7861`, dapat diubah melalui variabel lingkungan `PORT`. Setelah mengubah frontend, masuk ke `web/` dan jalankan kembali `npm run build`).

```bash
uv run python run.py              # Mode baki (bawaan, antarmuka terbuka otomatis, dengan konsol log saat pengembangan)
uv run python run.py --mode gui   # Hanya jendela desktop (menutup jendela mengakhiri antarmuka, layanan tetap berjalan di latar)
uv run python run.py --mode web   # Hanya buka peramban
uv run python run.py --mode server # Layanan di latar depan (untuk debugging)
uv run python run.py --mode stop  # Hentikan layanan latar belakang
```

**Jalankan pengujian**:

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Pengemasan lintas platform dan rilis CI</b></summary>

<br>

PyInstaller tidak mendukung kompilasi silang. GitHub Actions (`.github/workflows/build.yml`) otomatis membangun sesuai matriks platform saat tag `v*` didorong atau build dipicu secara manual:

```text
renpy-translator-setup-<ver>-windows.exe          Penginstal Windows (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows tanpa instalasi
renpy-translator-<ver>-macos.dmg                  macOS (paket .app, arsitektur sesuai paket rilis)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Linux generik tanpa instalasi (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Linux generik tanpa instalasi (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Linux portabel (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Linux portabel (ARM64)
```

> Nomor versi otomatis diambil dari tag (misalnya, mendorong `v0.3.0` → `0.3.0`). Build pengujian yang dipicu secara manual memakai `dev` sebagai penampung.

**Build lokal (Windows)**

Siapkan `staging/tools/unrpyc` dan `staging/tools/python-embed` di ruang kerja build yang bersih. Jangan mengemas dari folder portabel yang telah berisi proyek pengguna, konfigurasi, atau log. Buat penginstal terlebih dahulu, lalu tambahkan komponen penguraian ke ZIP portabel. Lihat [alur kerja build](../../.github/workflows/build.yml) untuk persiapan dependensi lengkap dan langkah lintas platform.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Dependensi jendela desktop Linux**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (paket `.deb` / `.rpm` sudah mendeklarasikannya untuk pemasangan otomatis. Jika dependensi desktop tidak tersedia, gunakan layanan latar depan dan peramban).

</details>

<details>
<summary><b>🏗️ Desain inti, pohon direktori proyek, dan struktur tabel basis data</b></summary>

<br>

#### Desain inti
- **Pemisahan frontend dan backend** · FastAPI REST + SSE. Setiap jendela menampilkan progres dan keluaran model secara langsung melalui satu koneksi SSE. Saat tersambung kembali, riwayat dipulihkan tanpa mengirim ulang permintaan ke model.
- **Selalu aktif di baki**. Layanan, jendela desktop, dan peramban adalah proses terpisah. Tugas latar tetap berjalan ketika semua antarmuka ditutup.
- **Persistensi tugas**. Tugas dan aliran peristiwa disimpan ke `data/app.db`, lalu diputar ulang otomatis ketika koneksi pulih setelah halaman dimuat ulang. Tugas yang saling bertentangan tidak dapat berjalan bersamaan. Status pembatalan dinormalisasi (`cancelled` tidak keliru ditandai `failed`).
- **Isolasi SQLite**. Setiap proyek memiliki `project.db` sendiri. Mode WAL dan kunci reentran per instans menserialkan baca tulis serentak. Terjemahan disimpan satu per satu.
- **Diagnostik galat**. Antarmuka menampilkan galat, log aplikasi menyimpan konteks yang telah disamarkan, dan paket diagnostik dapat diekspor sesuai kebutuhan.
- **Resolusi direktori akar data**. Prioritas `rt_home` adalah `RT_HOME` → penunjuk platform → penunjuk di samping program → folder portabel yang dapat ditulisi atau folder data platform.

#### Struktur proyek

```text
renpy-translator/
├── run.py                     # Titik masuk terpadu (tray/gui/web/server/stop)
├── renpy-translator.spec      # Konfigurasi pengemasan PyInstaller (dengan komentar daftar pemuatan sesuai kebutuhan)
├── installer/                 # Skrip Inno / RPM spec / desktop / pembuatan ikon
├── .github/workflows/         # Build CI lintas platform (uji asap mencakup pemeriksaan dependensi yang dimuat sesuai kebutuhan melalui health/deep)
├── tests/                     # Pengujian pytest (pemulihan ekspor / percobaan ulang batch / pemeriksaan awal migrasi)
├── server/                    # Backend FastAPI
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Riwayat tugas, progres, konfirmasi, pembatalan dan pencegahan konflik
│   ├── mcp_service/           # Lapisan integrasi MCP (Streamable HTTP @ /mcp + perangkat pilihan atau lengkap)
│   └── api/                   # Rute REST (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend Vue 3 + Vite + TS + Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Inti logika murni (independen dari UI)
│   ├── db/                    # Basis data proyek (repositori tabel dasar, konten, karakter, istilah, teks tersemat, pembaruan, peta, dan lainnya)
│   ├── database.py            # Fasad paket db (from db import ProjectDatabase)
│   ├── translator.py          # Fasad penerjemahan AI (batch / entri tunggal / nama / analisis)
│   ├── llm_client.py          # Klien kompatibel dengan OpenAI (percobaan ulang / klasifikasi galat)
│   ├── prompts.py / prompt_data.py   # Templat prompt dan data rujukan statis
│   ├── token_budget.py        # Penghitungan anggaran token terpadu (batch / konteks / batas keluaran)
│   ├── translation_service.py # Orkestrasi penerjemahan (pembagian batch / konteks / penyimpanan ke basis data)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Analisis statis alur cerita (cabang / adegan / pemulihan lompatan dinamis, eksperimental)
│   ├── scene_builder.py / scene_composer.py   # Pembuatan peta cerita / komposisi gambar mini adegan dengan Pillow
│   ├── render_sandbox.py      # Sandbox perenderan engine Ren'Py (sangat eksperimental)
│   ├── ai_screener.py         # Peninjauan teks tersemat oleh AI
│   ├── source_tree.py         # Cache pohon kode sumber (penggunaan ulang I/O untuk penyaringan awal dan penilaian terperinci)
│   ├── embedded_strings.py    # Ekstraksi dan penandaan teks tersemat
│   ├── rt_home.py             # Resolusi direktori akar data
│   ├── proc_registry.py       # Registri subproses (menghentikan seluruh pohon proses saat keluar agar tidak ada proses yatim)
│   ├── services/              # Lapisan layanan bisnis (pembuatan proyek / pembaruan / ekspor / nama / teks tersemat / peta cerita / peta hubungan + orkestrasi bersama game_pipeline)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Data pengguna (tidak di-commit)
```

#### Struktur tabel basis data

| Tabel | Keterangan |
| :--- | :--- |
| `project_meta` | Metadata proyek (pasangan kunci dan nilai) |
| `dialogues` | Terjemahan dialog (termasuk label tempat dialog berada) |
| `ui_texts` | Terjemahan string UI |
| `characters` | Informasi karakter (nama + profil + jumlah dialog, `id` sebagai kunci primer) |
| `glossary` | Glosarium |
| `embedded_candidates` | Kandidat teks tersemat (hasil penilaian AI disimpan) |
| `story_nodes` / `story_edges` | Simpul adegan dan sisi lompatan pada peta cerita (eksperimental) |
| `story_scenes` / `story_scene_edges` | Kartu adegan, kandidat gambar mini, dan adegan terkait (eksperimental) |
| `char_relations` / `char_avatars` | Hubungan karakter dan avatar dari sprite (eksperimental) |
| `data/app.db: jobs / job_events / settings` | Tugas / aliran peristiwa / pengaturan global |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Tugas terjadwal / jejak panggilan LLM / penggunaan harian |

</details>

---

## Ucapan terima kasih, lisensi, dan pernyataan kepatuhan

Proyek ini dirilis dengan **lisensi MIT** (lihat [LICENSE](../../LICENSE)). Terima kasih khusus kepada proyek sumber terbuka berikut:

- **[Ren'Py](https://github.com/renpy/renpy)** ([situs resmi](https://www.renpy.org/)). Alat ini membutuhkan SDK proyek tersebut untuk membuat templat terjemahan dan sebagai engine yang menjalankan gim hasil ekspor. Lisensinya terutama MIT dengan sejumlah komponen LGPL. Hak cipta milik Tom Rothamel dan para kontributor. Alat ini tidak mendistribusikan SDK dan memandu pengguna mengunduhnya dari situs resmi melalui aplikasi.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)** adalah dekompilator `.rpyc` (lisensi MIT, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Paket distribusi memuat teks lisensi lengkap di `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (lisensi PSF, `tools/python-embed/LICENSE.txt`). Hanya disertakan dalam distribusi Windows untuk subproses dekompilasi di lingkungan yang dibekukan.

> [!CAUTION]
> **Harap pastikan sebelum menggunakan**:
> 1. Alat ini hanya untuk **pembelajaran, penelitian, dan penggunaan pribadi**. Terjemahkan hanya gim yang hak sahnya Anda miliki atau yang diizinkan secara tegas oleh pembuat aslinya. Jangan gunakan untuk distribusi yang melanggar hak atau tujuan komersial.
> 2. Sebaiknya cadangkan berkas gim asli sebelum menerjemahkan atau meningkatkan versi.
> 3. Dengan menggunakan alat ini, Anda menyatakan telah membaca dan menyetujui penyangkalan lengkap di bawah dan menanggung sendiri tanggung jawab hukum serta tanggung jawab penggunaan terkait.

<details>
<summary><b>📜 Buka penyangkalan lengkap (9 ketentuan hukum lengkap)</b></summary>

<br>

#### 1. Tujuan alat
Alat ini (Alat Penerjemah Gim Ren'Py) hanya untuk **pembelajaran, penelitian, dan penggunaan pribadi**. Alat ini dirancang untuk membantu pengguna menerjemahkan gim yang **hak sahnya mereka miliki** atau yang **telah diizinkan secara tegas oleh pembuat aslinya**.

#### 2. Tanggung jawab pengguna
Pengguna alat ini wajib:
- **Mematuhi hukum dan peraturan setempat**. Pastikan penggunaan Anda mematuhi hukum dan peraturan negara atau wilayah Anda.
- **Menghormati kekayaan intelektual**. Terjemahkan hanya gim yang hak sahnya Anda miliki atau yang penggunaannya telah diizinkan.
- **Memperoleh izin yang sah**. Sebelum menerjemahkan gim apa pun, pastikan Anda memperoleh izin tegas dari pembuat asli atau pemegang hak cipta.
- **Bertanggung jawab atas penggunaan**. Pengguna bertanggung jawab sepenuhnya atas segala akibat penggunaan alat ini.

#### 3. Kepatuhan hukum
Perlu diperhatikan bahwa berbagai negara dan wilayah memiliki aturan hukum berbeda mengenai hal-hal berikut:
- **Hukum hak cipta**. Hak penerjemahan merupakan bagian dari hak cipta. Penerjemahan tanpa izin dapat menjadi pelanggaran.
- **Peraturan konten**. Setiap negara memiliki aturan berbeda untuk penyebaran konten digital.
- **Hak cipta digital**. DMCA dan peraturan sejenis memiliki ketentuan khusus mengenai konten digital.
- **Pengendalian ekspor**. Konten tertentu dapat dikenai pembatasan peraturan pengendalian ekspor.

**Pengguna wajib memahami dan mematuhi hukum serta peraturan terkait di wilayahnya.**

#### 4. Penyangkalan tanggung jawab pengembang
Pengembang alat ini:
- **Tidak membuat, menyimpan, maupun menyebarkan** konten gim apa pun
- **Tidak mendorong atau mendukung bentuk pelanggaran apa pun**
- **Tidak menanggung tanggung jawab hukum apa pun atas tindakan penggunaan oleh pengguna**
- **Tidak bertanggung jawab atas kerugian langsung maupun tidak langsung akibat penggunaan alat ini**
- **Berhak mengubah, memperbarui, atau menghentikan alat ini kapan saja**

#### 5. Pernyataan hak cipta
- Hak cipta engine Ren'Py adalah milik [Tom Rothamel](https://www.renpy.org/)
- Alat ini hanya membantu penerjemahan dan tidak memiliki hak cipta atas gim apa pun
- Hak cipta gim yang telah diterjemahkan tetap menjadi milik pembuat aslinya
- Pengguna harus menghormati kekayaan intelektual dan hasil kerja pembuat asli

#### 6. Tindakan yang dilarang
Dilarang keras menggunakan alat ini untuk:
- Menerjemahkan karya berhak cipta tanpa izin
- Mendistribusikan karya terjemahan tanpa izin
- Melanggar hak kekayaan intelektual orang lain
- Menyebarkan konten yang melanggar hukum
- Melakukan tindakan melanggar hukum apa pun

#### 7. Ketentuan penyangkalan tanggung jawab
**Alat ini disediakan “sebagaimana adanya” tanpa jaminan tersurat maupun tersirat. Dalam keadaan apa pun, pengembang tidak bertanggung jawab atas:**
- Kerugian langsung, tidak langsung, insidental, khusus, bersifat menghukum, atau konsekuensial apa pun
- Segala akibat dari pelanggaran hukum setempat
- Segala klaim yang muncul akibat pelanggaran hak cipta

#### 8. Penggunaan berarti persetujuan
Dengan menggunakan alat ini, Anda menyatakan bahwa Anda:
- Telah membaca, memahami, dan menyetujui seluruh ketentuan penyangkalan ini
- Memastikan bahwa wilayah Anda mengizinkan penggunaan alat ini
- Berkomitmen mematuhi semua hukum dan peraturan yang berlaku

#### 9. Hukum yang berlaku
Penyangkalan ini ditafsirkan dan dilaksanakan berdasarkan hukum wilayah pengembang. Perselisihan apa pun harus diselesaikan secara musyawarah.

*Pengingat terakhir: Hormati hasil kerja pengembang gim dan dukung gim resmi. Patuhi hukum serta peraturan setempat dan hormati kekayaan intelektual. Alat ini hanya untuk pembelajaran dan penelitian. Jangan gunakan untuk tujuan komersial.*

</details>

---

## 💝 Dukung pengembangan

Alat ini gratis dan bersumber terbuka. Pemakaian model pihak ketiga mungkin dikenai biaya. Jika alat ini menghemat banyak waktu pelokalan Anda, Anda dapat memberikan **Star** atau mentraktir pembuatnya kopi dengan cara di bawah ini. Setiap dukungan membantu pembaruan fitur dan perbaikan masalah berikutnya.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Beri Star, yuk~" width="660">
</a>

<sub>🐳 Gambar dukungan berasal dari <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>, layanan gambar dukungan README milik Whale Star yang otomatis menaikkan tingkat sesuai jumlah GitHub Star. Anda juga dapat menambahkannya ke repositori sendiri.</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Dukung saya di Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Kode penerimaan pembayaran Alipay" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="Kode penerimaan pembayaran WeChat Pay" height="320"> |

</div>
