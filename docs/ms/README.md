<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logo Alat Terjemahan Permainan Ren'Py">

# Alat Terjemahan Permainan Ren'Py

**Ruang kerja AI sehenti untuk penyetempatan novel visual**
<br>
<sub>Daripada mengimport dan mengekstrak permainan secara automatik, memperhalus terjemahan dengan konteks profil watak dan membawa terjemahan ke versi baharu dengan mudah, hinggalah membaiki ralat kompilasi secara automatik dan membina pakej dengan satu klik</sub>

<br>

[![Versi terkini](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Versi%20terkini)](https://github.com/yschdxm/renpy-translator/releases)
[![Jumlah muat turun](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Jumlah%20muat%20turun)](https://github.com/yschdxm/renpy-translator/releases)
[![Platform yang disokong](https://img.shields.io/badge/Platform%20yang%20disokong-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Enjin Ren'Py](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Sokong%20pembangunan-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Masalah yang ditangani](#mengapa-alat-ini-diperlukan) · [Keupayaan teras](#gambaran-keseluruhan-keupayaan-teras) · [Aliran kerja penyetempatan](#selesaikan-penyetempatan-dalam-lima-langkah) · [Muat turun segera](#mula-pantas) · [Panduan penggunaan lengkap](guide.md) · [Pembangunan dan seni bina](#pembangunan-dan-seni-bina-teknikal) · [Sokong pembangunan](#-sokong-pembangunan)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animasi demonstrasi pembuka Alat Terjemahan Permainan Ren'Py" width="100%">
</picture>

</div>

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Eksport**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Percubaan)

Ekstrak keseluruhan ZIP Android dan pasang APK mengikut README.txt. Pada pelancaran pertama, pilih folder atau semua fail .rtdata serentak. Panduan pemasangan dan arahan pemilihan bahagian dalam aplikasi menggunakan bahasa sasaran projek. Pemilih fail sistem menggunakan bahasa peranti.

- **ZIP berstruktur asal**　Jika berjaya, fail dengan nama sama diganti.
- **Pakej mengikut platform**　Pakej disimpan mengikut kelompok dan platform.

<br>

## Mengapa alat ini diperlukan

Apabila novel visual Ren'Py disetempatkan dengan kaedah tradisional, lazimnya 80% usaha dihabiskan untuk **ralat pengekstrakan, terjemahan mesin yang merosakkan penghayatan, kerja semula selepas kemas kini versi dan permainan yang ranap semasa eksport**. Alat ini direka semula untuk menangani masalah sebenar sepanjang proses penyetempatan.

| Mimpi ngeri penyetempatan Ren'Py secara tradisional | Penyelesaian Alat Terjemahan Permainan Ren'Py |
| :--- | :--- |
| **Kerumitan pengekstrakan dan persekitaran**<br>Pakej `.rpa`, `.rpyc` tanpa kod sumber dan versi SDK Ren'Py 7.x / 8.x yang tidak sepadan | **Cipta projek dengan satu klik daripada folder pilihan atau zip yang diseret masuk**. Alat mengesan versi enjin, mengutamakan muat turun SDK yang sepadan, mengekstrak dan menyahkompil secara automatik agar projek dapat digunakan terus. |
| **Terjemahan mesin yang tidak seragam merosakkan penghayatan**<br>Nama diterjemahkan sewenang-wenangnya, istilah khas tidak konsisten dan semua watak bercakap dengan gaya yang sama | **Terjemahan AI terperinci yang mengambil kira konteks**. Satu panggilan menterjemah nama sekali gus membina profil personaliti dan kebiasaan tutur watak. Istilah terkumpul secara automatik dalam glosari dan disertakan dengan tepat mengikut kelompok untuk menjimatkan Token. |
| **Terjemahan tertinggal dan enjin ranap semasa eksport**<br>Butang yang tidak dibalut dengan `_()` dalam kod sumber tidak diterjemah, tanda `%` tanpa aksara lepas mencetuskan ralat dan fon bahasa Inggeris yang ditetapkan dalam kod memaparkan petak. | **Imbas teks terbenam, baiki kompilasi dan bina pakej**. Imbas teks terbenam dalam kod sumber secara setempat dengan pilihan semakan AI. Alat melepaskan tanda `%` yang berdiri sendiri dan menggantikan fon terjemahan secara automatik. Semasa eksport, SDK digunakan untuk mengesahkan hasil dan mencuba membaiki ralat kompilasi secara automatik. |
| **Sekali permainan dikemas kini, kerja terjemahan seolah-olah sia-sia**<br>Selepas pencipta mengeluarkan versi baharu, puluhan ribu ayat terjemahan lama sukar dipindahkan dan dipadankan. | **Naik taraf di lokasi sama dengan satu klik pada «Kemas kini versi»**. Terjemahan sedia ada diwarisi apabila teks sumber sepadan tepat. Ayat yang berubah sedikit diisi awal melalui padanan hampir dan jadual semakan dijana. Jika naik taraf gagal atau dibatalkan, versi lama dipulihkan secara automatik. |
| **Menterjemah ribuan ayat dalam kelompok memenatkan dan menutup tetingkap memutuskan kerja**<br>Menutup antara muka mengganggu tugas, tiada siapa menunggu API separuh harga pada tengah malam dan tugas sukar diserahkan kepada pembantu AI. | **Tiga antara muka sentiasa tersedia, tugas berjadual dan sambungan terus MCP**. Dulang sistem, desktop dan WebUI berjalan dengan perkhidmatan latar belakang. Kelompok boleh dijadualkan merentasi tengah malam. Sambungkan Claude Code / Cursor untuk mengendalikan alat secara langsung. |

---

## Gambaran keseluruhan keupayaan teras

Semasa mencipta projek baharu, anda boleh memilih satu daripada 41 bahasa sasaran, termasuk bahasa Cina Ringkas dan Tradisional. Setiap projek mempunyai satu sasaran tetap. Beberapa terjemahan bagi permainan yang sama boleh dibuat berasingan daripada sandaran permainan asal. Bahasa antara muka boleh mengikut sistem atau ditukar secara manual. Gesaan memuatkan peraturan yang sepadan dengan bahasa antara muka dan sasaran projek. Templat tersuai lama boleh disemak dan dikekalkan ketika pertama kali digunakan.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Lima keupayaan teras sepintas lalu" width="100%">
  </picture>
</div>

<br>

### Peta cabang cerita dan peta hubungan watak (ciri eksperimen)

Selain aliran utama terjemahan dan eksport, terdapat dua paparan visual tambahan untuk novel visual berskala besar.

- **Graf cabang cerita**: menghuraikan skrip permainan secara statik, termasuk pilihan menu, lompatan, panggilan dan pemulihan statik lompatan dinamik. AI menjana ringkasan setiap adegan. Kad adegan disertakan imej kecil dan warna kemajuan terjemahan (`hijau=lengkap` / `kuning=separa` / `kelabu=belum diterjemahkan`). Anda boleh melompat ke akhir cerita, mengembangkan laluan sepadan secara automatik semasa mencari, menapis mengikut fail dan mengemas kini secara tambahan.
- **Peta hubungan watak**. AI membaca semua dialog untuk merumuskan puak dan rangkaian hubungan watak. Anda boleh menapis mengikut puak, memaparkan atau menyembunyikan garis kemunculan bersama serta menambah, membuang atau menyunting hubungan secara manual. Hubungan manual dikekalkan apabila AI mengira semula. Kad watak memaparkan avatar daripada sprite dan senarai hubungan.
- **Pemaparan enjin (eksperimen)**: imej kecil dan imej watak digabungkan dengan Pillow secara lalai. Menghidupkannya menjalankan kod permainan, jadi gunakan hanya dengan permainan yang dipercayai. Program menggunakan enjin Ren'Py permainan sendiri untuk memainkan semula dan memaparkan dalam kotak pasir, dengan animasi ATL sebenar, imej watak berlapis layeredimage dan CG.

> [!WARNING]
> **Perihal ciri eksperimen**. Peta cabang cerita dihasilkan daripada penghuraian skrip statik dan ringkasan AI. Peta hubungan watak dirumuskan oleh AI daripada dialog. **Kedua-duanya belum disahkan sepenuhnya dan tidak dijamin menepati jalan cerita atau hubungan watak sebenar**. Paparan ini hanya untuk rujukan dan tidak mempengaruhi aliran utama terjemahan dan eksport.
> «Pemaparan enjin» ialah ciri yang masih sangat eksperimen. Permainan dengan permulaan yang diubah suai secara mendalam mungkin gagal dipaparkan atau menghasilkan imej tidak lengkap. Kegagalan dilaporkan dengan jelas tanpa peralihan senyap. Anda boleh mematikan suis pada bila-bila masa untuk kembali kepada penggabungan Pillow.

<details>
<summary><b>📋 Kembangkan senarai lengkap ciri (pengurusan projek / penghalusan terjemahan / model AI / diagnostik tugas)</b></summary>

<br>

- **Pengurusan projek**
  - Daripada pustaka projek di laman utama, anda boleh membuka beberapa projek serentak dan mengerjakan setiap projek dalam tab berasingan. Untuk melihat dua projek bersebelahan, seret satu tab keluar dari tetingkap.
  - Secara lalai, projek menggunakan model global. Pilih konfigurasi lain dalam “Mod Terjemahan” pada projek. Jika anda memadamkannya, pilih pengganti sebelum menghantar permintaan baharu.
  - Seret tab projek ke bar tab tetingkap lain untuk mengalihkannya ke sana. Tetingkap tambahan ditutup secara automatik apabila tab terakhirnya dialihkan atau ditutup. Draf setempat disimpan secara automatik. Pilih Simpan untuk menggunakan perubahan pada projek.
  - Sebelum mengemas kini, menamakan semula atau memadamkan projek, simpan perubahan dan tutup tab projek tersebut.
  - Cipta projek dengan satu klik daripada folder permainan atau pakej zip. Ekstrak `.rpa` dan nyahkompil `.rpyc` secara automatik (`unrpyc` hanya diperlukan untuk permainan yang hanya mempunyai rpyc).
  - Kesan kedua-dua enjin Ren'Py 8.x / 7.x secara automatik dan padankan SDK dengan tepat. Muat turun SDK jika tiada. Jika versi tepat tiada, gunakan versi utama yang sama dan catat pemberitahuan dalam log.
  - Mengesan terjemahan bahasa sasaran yang sudah wujud dalam permainan secara automatik dan memaparkan pilihan tindakan supaya tidak diimport dua kali bersama templat SDK
  - Eksport atau import pakej projek lengkap, dan guna semula terjemahan antara projek dengan bahasa sasaran yang sama melalui padanan teks sumber dan perbandingan setiap konflik.
- **Terjemahan nama dan analisis watak**
  - Ekstrak takrif watak secara automatik, termasuk `DynamicCharacter` dan ruang letak untuk nama yang boleh diubah pemain.
  - Jika nama lalai untuk medan kosong dikenal pasti, hanya nama itu diterjemahkan. Nama yang ditaip pemain dikekalkan.
  - Satu panggilan AI menterjemah nama sekali gus menganalisis personaliti, gaya percakapan dan cadangan terjemahan. Dialog yang terlalu panjang dipecahkan secara automatik dan saiz kelompok dikira secara dinamik mengikut tetingkap konteks model.
- **Penghalusan dan penyuntingan rentetan serta dialog**
  - Carian, tapisan status (semua / belum diterjemah / diterjemah / gagal), penomboran halaman, pengisihan dan tapisan mengikut watak
  - Perhalus terjemahan dalam penyunting berbilang baris, pratonton skop tapisan dan ganti secara pukal, atau kosongkan entri terpilih atau satu entri pada barisnya dengan satu klik untuk mengembalikannya kepada status belum diterjemah.
  - Skop terjemahan termasuk satu entri, entri bertanda, halaman ini, semua yang belum diterjemah, hasil tapisan semasa dan watak tertentu. Buat pengesahan sebelum bermula dan hentikan pada bila-bila masa semasa berjalan.
  - Tukar antara tiga mod dengan satu klik (mendalam dengan kesan penuh / ringan dengan istilah, nama dan cadangan / kelompok sahaja) serta 5 suis konteks terperinci.
  - Panduan gaya boleh ditulis secara manual atau dijana oleh AI daripada sampel dialog. Glosari menyediakan antara muka untuk menambah, memadam dan menyunting entri, melihat sumber teks serta menapis mengikut cara entri ditambah.
  - Semasa mengekstrak teks terbenam, anda boleh menjejaki teks tetap yang dihantar untuk dipaparkan pada antara muka. Semak konteksnya dalam kod sumber dan sahkan entri yang hendak ditambahkan pada jadual terjemahan.
- **Eksport permainan**
  - Isikan terjemahan dialog dan rentetan dengan satu klik, tulis blok tindihan nama watak `translate python`, suntik fon terjemahan (termasuk `font_replacement_map`) dan tambah akses kepada pemilih bahasa.
  - Tangani masalah pemformatan `%` Ren'Py secara automatik (lepaskan tanda `%` yang berdiri sendiri dan kekalkan `strftime`/`%(name)s`).
  - Buang `.rpy` hasil penyahkompilan secara automatik supaya pakej akhir menjalankan kod bait asal permainan. Bagi projek lama yang tiada sandaran asal, pakej eksport membawa kod bait yang dikompil semula oleh SDK dan memaparkan makluman dengan jelas.
- **Konfigurasi model AI**
  - Menyokong antara muka serasi OpenAI dan protokol Anthropic Messages serta yang lain (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go). Konfigurasi boleh ditukar pada bila-bila masa dan berkuat kuasa serta-merta tanpa mengganggu tugas semasa, dengan «Uji sambungan».
  - Suis mod penaakulan tiga pilihan (ikut lalai / hidup / mati, serasi dengan parameter thinking yang serupa daripada DeepSeek V4, GLM, Doubao dan lain-lain). Parameter suhu tidak dihantar jika dibiarkan kosong.
  - OpenCode Go (`opencode.ai`) menyuntik pengepala sesi `x-opencode-session` yang stabil secara automatik.
  - Tukar tema pada bar tab. Dalam Keutamaan, anda boleh melihat maklumat tentang aplikasi dan menyemak kemas kini melalui GitHub Release secara manual atau secara automatik di latar semasa aplikasi bermula.
- **Sistem tugas dan diagnostik**
  - Buka Pusat tugas dari bar sisi laman utama. Tugas panjang kekal di latar dengan log SSE masa nyata. Dalam projek, terdapat laci tugas, bar status dan lencana tugas berjalan. Sambungan dipulihkan dan peristiwa dimainkan semula secara automatik selepas memuat semula atau memulakan semula.
  - Tugas latar belakang terus berjalan apabila anda kembali ke laman utama atau menutup tab projek.
  - Log di bawah bar kemajuan memaparkan peringkat, kelompok dan hasil berserta masa. Aplikasi menolak tugas baharu dan suntingan biasa yang bercanggah dengan tugas yang sedang berjalan. Semasa model menterjemah, anda boleh menyimpan terjemahan secara manual. Tindakan yang memusnahkan data seperti memadam terjemahan berkaitan secara pukal disekat. Cuba lagi setelah tugas semasa tamat.
  - Anda boleh menjadualkan 15 jenis tugas. Imbasan automatik teks terbenam hanya menggunakan peraturan setempat, tanpa memanggil model atau meminta pengesahan. Semakan hanya melibatkan sandaran permainan asal yang sudah dipautkan kepada projek sasaran.
  - Tugas interaktif boleh digantung sementara menunggu pengesahan manual, seperti pengesanan terjemahan sedia ada atau semakan teks terbenam. Dialog terbuka semula secara automatik selepas halaman dimuat semula.
  - Terjemahan boleh dihentikan selepas kelompok semasa selesai atau dihentikan serta-merta. Percubaan semula hanya melengkapkan entri belum selesai dalam skop asal tugas yang dapat disahkan
  - Jika aliran respons terputus semasa terjemahan kelompok dialog atau teks antara muka, aplikasi akan mencuba semula secara automatik. Setiap permintaan mempunyai maksimum 3 percubaan termasuk yang pertama dan mungkin dikenakan caj berulang. Tugas berhenti jika masa menunggu bahagian pertama atau seterusnya tamat.
  - Halaman statistik penggunaan menunjukkan trend mengikut model, jenis Token dan projek. Ia menyokong harga mengikut masa dan pengiraan semula kos terdahulu. Butiran boleh diperiksa dalam log permintaan. Log aplikasi boleh ditapis mengikut kata kunci, tahap dan modul, dengan tempoh simpanan lalai 30 hari.
  - **Laman utama → Tetapan → Statistik penggunaan → Kuota dan belanjawan · Akses setempat sahaja** Amaran belanjawan hanya memberi peringatan. Belanjawan ketat menyekat permintaan jika baki tidak cukup, kadar tiada atau had caj belum disahkan.

</details>

---

## Selesaikan penyetempatan dalam lima langkah

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Aliran kerja penyetempatan automatik sepenuhnya dalam lima langkah" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Untuk lawatan terperinci antara muka, penerangan tentang pelarasan parameter, aliran semakan teks terbenam dan konfigurasi klien MCP, rujuk [**Panduan Penggunaan**](guide.md) lengkap dengan ilustrasi.

---

## Mula pantas

### 1. Muat turun dan pasang

Pergi ke [**halaman Releases**](https://github.com/yschdxm/renpy-translator/releases) untuk memuat turun pemasang atau versi mudah alih bagi sistem anda.

| Platform | Format yang disyorkan | Penerangan |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Pemasang tidak memerlukan keistimewaan pentadbir dan sudah menyertakan persekitaran penyahkompilan. Versi mudah alih boleh terus digunakan selepas diekstrak. |
| **macOS** | `*.dmg` | Pakej `.app` asli (seni bina mengikut pakej keluaran) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Tersedia dalam seni bina `x86_64` dan `ARM64` |

### 2. Bermula dalam tiga langkah

Di laman utama, anda boleh mengurus projek, menetapkan model serta menyemak statistik penggunaan dan log aplikasi.

1. **Mulakan aplikasi**. Selepas dilancarkan, aplikasi kekal dalam dulang sistem. Klik kanan menu dulang untuk memilih `Buka antara muka` / `Buka dalam pelayar` / `Hentikan perkhidmatan` pada bila-bila masa (alamat WebUI lalai ialah `http://localhost:7861`). **Keutamaan → Perkhidmatan LAN** · Dimatikan secara lalai. Gunakan HTTPS selepas pengaktifan.
   Secara lalai, perkhidmatan setempat mengutamakan port 7861 dan perkhidmatan LAN mengutamakan port 7862. Jika port pilihan sedang digunakan atau dikhaskan oleh sistem, perkhidmatan berkenaan memilih port yang tersedia secara automatik dan memaparkan alamat pilihan serta alamat sebenar. Tetapan tidak berubah. Apabila dimulakan semula, perkhidmatan akan mencuba port pilihan dahulu.
   Semak alamat HTTPS semasa dalam tetapan perkhidmatan LAN. MCP menggunakan port sebenar perkhidmatan setempat. Jika alamat berubah, salin URL MCP yang baharu daripada tetapan dengan satu klik dan kemas kini URL dalam klien luaran.
2. **Konfigurasikan model AI**. Buka «Konfigurasi model» untuk menambah penyedia atau antara muka tersuai serasi OpenAI (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go dan lain-lain). Semak tetingkap konteks dan panjang output maksimum, klik «Uji sambungan», kemudian simpan dan aktifkan.
3. **Import permainan dan mula menterjemah**. Dalam «Pengurusan projek», pilih folder permainan, seret arkib `.zip` atau gunakan sandaran permainan asal, kemudian pilih bahasa sasaran. SDK Ren'Py yang sepadan dimuat turun apabila diperlukan semasa penciptaan projek. Anda juga boleh memuat turunnya secara manual terlebih dahulu dalam «Tetapan laluan».

<details>
<summary><b>📁 Pemindahan folder data dan kebergantungan penyahkompilan untuk permainan yang hanya mempunyai rpyc</b></summary>

<br>

#### Folder data
- **Versi mudah alih**. Jika tiada laluan tersuai dan folder boleh ditulis, data disimpan dalam folder yang sama dengan fail boleh laku secara lalai. Sebelum menaik taraf, semak laluan sebenar, hentikan perkhidmatan dan simpan sandaran lengkap secara berasingan.
- **Versi pemasangan**. Wizard pemasang Windows menggunakan `%LOCALAPPDATA%\renpy-translator` secara lalai. Laluan boleh disesuaikan dalam wizard atau melalui «Tetapan laluan → Folder data» dalam aplikasi. Sebelum pemindahan dalam aplikasi, letakkan sandaran di luar folder baharu, folder lama dan folder pemasangan. Menjalankan pemasang sekali lagi mengesan versi sedia ada secara automatik dan menyokong **kemas kini di lokasi asal** (menggunakan semula folder data) atau pemasangan baharu. Bahasa pemasang boleh dipilih secara manual. Kali pertama, bahasa paparan Windows digunakan secara lalai dan bahasa Inggeris digunakan jika tiada padanan. Naik taraf mengekalkan pilihan terakhir dan penyahpasangan menggunakan bahasa pemasangan. Penyahpasangan Windows mengekalkan data secara lalai. Dalam mod interaktif, anda boleh mengesahkan pemadaman data aplikasi dalam folder yang dipaparkan, termasuk projek dan sandaran setempat. Penyahpasangan senyap sentiasa mengekalkan data.

#### Kebergantungan penyahkompilan (hanya untuk permainan yang hanya mempunyai rpyc tanpa kod sumber)
- Pemasang Windows dan ZIP mudah alih kedua-duanya menyertakan `unrpyc` dan `python-embed`. Komponen ini hanya dipanggil jika `.rpyc` tanpa kod sumber yang sepadan dikesan.
- Dalam persekitaran pembangunan atau pakej mudah alih Windows lama yang kekurangan komponen, muat turun kod sumber [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), ekstrak dan namakan semula kepada `tools/unrpyc/`. Untuk persekitaran masa jalan yang dibekukan, ekstrak juga [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) ke `tools/python-embed/`. Jika belum dikonfigurasikan semasa membuka permainan yang hanya mempunyai rpyc, kaedah pemasangan dipaparkan dengan jelas ketika mencipta projek.

</details>

---

## Pembangunan dan seni bina teknikal

Sebelum menyumbang, baca [panduan permulaan pembangunan](../../CONTRIBUTING.md). Ia merangkumi pelancaran terasing, peranan folder, [frontend dan UI](../../contributing/ui.md), [matriks ujian](../../contributing/testing.md) dan [commit serta keluaran](../../contributing/delivery.md).

**Timbunan teknologi**: backend `FastAPI + SSE + SQLite (Python 3.12)`, frontend `Vue 3 + TypeScript + Naive UI + Pinia` dan `pywebview + pystray` untuk tiga bentuk antara muka (dulang sistem / tetingkap desktop / WebUI pelayar).

<details>
<summary><b>🛠️ Menjalankan daripada kod sumber dan menguji</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Mod operasi** (WebUI lalai di `http://localhost:7861`, boleh diubah menggunakan pemboleh ubah persekitaran `PORT`. Selepas mengubah frontend, masuk ke `web/` dan jalankan semula `npm run build`).

```bash
uv run python run.py              # Mod dulang (lalai, membuka antara muka secara automatik dan menyediakan konsol log ketika pembangunan)
uv run python run.py --mode gui   # Tetingkap desktop sahaja (menutup tetingkap menamatkan aplikasi, perkhidmatan kekal berjalan di latar)
uv run python run.py --mode web   # Buka pelayar sahaja
uv run python run.py --mode server # Perkhidmatan latar depan (untuk nyahpepijat)
uv run python run.py --mode stop  # Hentikan perkhidmatan latar
```

**Jalankan ujian**:

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Pembungkusan merentas platform dan keluaran CI</b></summary>

<br>

PyInstaller tidak menyokong kompilasi silang. GitHub Actions (`.github/workflows/build.yml`) membina secara automatik mengikut matriks platform apabila tag `v*` ditolak atau binaan dicetuskan secara manual.

```text
renpy-translator-setup-<ver>-windows.exe          Pemasang Windows (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows tanpa pemasangan
renpy-translator-<ver>-macos.dmg                  macOS (pakej .app, seni bina mengikut pakej keluaran)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu (x86_64)
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu (ARM64)
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE (x86_64)
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE (ARM64)
renpy-translator-<ver>-linux-x86_64.AppImage      Linux umum tanpa pemasangan (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Linux umum tanpa pemasangan (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Linux mudah alih (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Linux mudah alih (ARM64)
```

> Nombor versi diambil secara automatik daripada tag (contohnya menolak `v0.3.0` → `0.3.0`). Binaan ujian yang dicetuskan secara manual menggunakan `dev` sebagai ruang letak.

**Binaan setempat (Windows)**

Sediakan `staging/tools/unrpyc` dan `staging/tools/python-embed` dalam ruang kerja binaan yang bersih. Jangan jalankan pembungkusan dalam folder mudah alih yang sudah mengandungi projek pengguna, konfigurasi atau log. Bina pemasang dahulu, kemudian tambah komponen penghuraian ke ZIP mudah alih. Lihat [aliran kerja binaan](../../.github/workflows/build.yml) untuk penyediaan kebergantungan lengkap dan langkah merentas platform.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Kebergantungan tetingkap desktop Linux**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (pakej `.deb` / `.rpm` telah mengisytiharkan pemasangan automatik. Jika kebergantungan desktop tiada, gunakan perkhidmatan latar depan dan pelayar).

</details>

<details>
<summary><b>🏗️ Reka bentuk teras, pepohon folder projek dan struktur jadual pangkalan data</b></summary>

<br>

#### Reka bentuk teras
- **Pemisahan frontend dan backend** · FastAPI REST + SSE. Setiap tetingkap memaparkan kemajuan dan output model secara langsung melalui satu sambungan SSE. Apabila disambungkan semula, peristiwa yang disimpan dipulihkan tanpa menghantar semula permintaan kepada model.
- **Sentiasa aktif dalam dulang**. Perkhidmatan, tetingkap desktop dan pelayar ialah proses berasingan. Tugas latar terus berjalan walaupun semua antara muka ditutup.
- **Pengekalan tugas**. Tugas dan aliran peristiwa ditulis ke `data/app.db` dan dimainkan semula secara automatik selepas sambungan dipulihkan apabila halaman dimuat semula. Tugas yang bercanggah tidak boleh berjalan serentak. Status pembatalan diseragamkan (`cancelled` tidak disalah label sebagai `failed`).
- **Pengasingan SQLite**. Setiap projek mempunyai `project.db` sendiri. Mod WAL dan kunci masuk semula pada peringkat tika menyeragamkan bacaan dan tulisan serentak supaya berjalan mengikut turutan. Terjemahan disimpan satu demi satu.
- **Diagnostik ralat**. Antara muka memaklumkan ralat dan log aplikasi merekodkan konteks yang telah dibuang maklumat sensitifnya. Pakej diagnostik boleh dieksport apabila perlu.
- **Penentuan akar data**. Keutamaan `rt_home` ialah `RT_HOME` → penuding platform → penuding di sisi program → folder mudah alih boleh tulis atau folder data platform.

#### Struktur projek

```text
renpy-translator/
├── run.py                     # Titik masuk bersepadu (tray/gui/web/server/stop)
├── renpy-translator.spec      # Konfigurasi pembungkusan PyInstaller (dengan ulasan senarai pemuatan apabila diperlukan)
├── installer/                 # Skrip Inno / RPM spec / desktop / penjanaan ikon
├── .github/workflows/         # Binaan CI merentas platform (ujian asap merangkumi semakan kebergantungan yang dimuat apabila perlu melalui health/deep)
├── tests/                     # Ujian pytest (pembaikan eksport / percubaan semula kelompok / semakan awal pemindahan)
├── server/                    # Backend FastAPI
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Sejarah tugas, kemajuan, pengesahan, pembatalan dan pencegahan konflik
│   ├── mcp_service/           # Lapisan penyepaduan MCP (Streamable HTTP @ /mcp + set alat terpilih atau penuh)
│   └── api/                   # Laluan REST (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend Vue 3 + Vite + TS + Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Teras logik tulen (bebas daripada UI)
│   ├── db/                    # Pangkalan data projek (repositori jadual asas, kandungan, watak, istilah, teks terbenam, kemas kini, graf dan lain-lain)
│   ├── database.py            # Fasad pakej db (from db import ProjectDatabase)
│   ├── translator.py          # Fasad terjemahan AI (kelompok / entri tunggal / nama / analisis)
│   ├── llm_client.py          # Klien serasi OpenAI (percubaan semula / pengelasan ralat)
│   ├── prompts.py / prompt_data.py   # Templat prompt dan data rujukan statik
│   ├── token_budget.py        # Pengiraan bajet token bersepadu (kelompok / konteks / had output)
│   ├── translation_service.py # Pengaturan terjemahan (pembahagian kelompok / konteks / penyimpanan dalam pangkalan data)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Penghuraian statik aliran cerita (cabang / babak / pemulihan lompatan dinamik, eksperimen)
│   ├── scene_builder.py / scene_composer.py   # Pembinaan graf cerita / penggabungan imej kecil adegan dengan Pillow
│   ├── render_sandbox.py      # Kotak pasir perenderan enjin Ren'Py (sangat eksperimental)
│   ├── ai_screener.py         # Semakan AI untuk teks terbenam
│   ├── source_tree.py         # Cache pepohon kod sumber (guna semula I/O untuk pratapisan dan penilaian terperinci)
│   ├── embedded_strings.py    # Pengekstrakan dan penandaan teks terbenam
│   ├── rt_home.py             # Penentuan akar data
│   ├── proc_registry.py       # Daftar subproses (menamatkan semua pepohon proses ketika keluar supaya tiada proses yatim)
│   ├── services/              # Lapisan perkhidmatan aplikasi (penciptaan projek / kemas kini / eksport / nama / teks terbenam / graf cerita / graf hubungan + pengaturan bersama game_pipeline)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Data pengguna (tidak disertakan dalam repositori)
```

#### Struktur jadual pangkalan data

| Jadual | Penerangan |
| :--- | :--- |
| `project_meta` | Metadata projek (pasangan kekunci dan nilai) |
| `dialogues` | Terjemahan dialog (termasuk label yang menaunginya) |
| `ui_texts` | Terjemahan rentetan UI |
| `characters` | Maklumat watak (nama + profil + bilangan dialog, `id` sebagai kekunci utama) |
| `glossary` | Glosari |
| `embedded_candidates` | Calon teks terbenam (keputusan AI disimpan) |
| `story_nodes` / `story_edges` | Nod adegan dan sisi lompatan dalam graf cerita (ciri eksperimen) |
| `story_scenes` / `story_scene_edges` | Kad adegan, calon imej kecil dan kepemilikan (ciri eksperimen) |
| `char_relations` / `char_avatars` | Hubungan watak dan avatar daripada sprite (eksperimen) |
| `data/app.db: jobs / job_events / settings` | Tugas / aliran peristiwa / tetapan global |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Tugas berjadual / jejak panggilan LLM / penggunaan harian |

</details>

---

## Penghargaan, lesen dan pernyataan pematuhan

Projek ini dikeluarkan di bawah **lesen MIT** (lihat [LICENSE](../../LICENSE)). Terima kasih khas kepada projek sumber terbuka berikut.

- **[Ren'Py](https://github.com/renpy/renpy)** ([laman rasmi](https://www.renpy.org/)). Alat ini menggunakan SDK projek tersebut untuk menjana templat terjemahan dan sebagai enjin bagi permainan yang dieksport. Lesennya terutamanya MIT dengan beberapa komponen LGPL. Hak cipta milik Tom Rothamel dan para penyumbang. SDK tidak diedarkan bersama alat. Aplikasi membimbing pengguna memuat turunnya daripada laman rasmi.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)** ialah penyahkompil `.rpyc` (lesen MIT, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Pakej edaran mengandungi teks lesen penuh di `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (lesen PSF, `tools/python-embed/LICENSE.txt`). Hanya disertakan dalam edaran Windows untuk subproses penyahkompilan dalam persekitaran beku.

> [!CAUTION]
> **Pastikan anda mengesahkan perkara berikut sebelum menggunakan alat**
> 1. Alat ini hanya untuk **pembelajaran, penyelidikan dan penggunaan peribadi**. Terjemah hanya permainan yang hak sahnya anda miliki atau yang dibenarkan secara nyata oleh pencipta asal. Jangan gunakan untuk pengedaran yang melanggar hak atau tujuan komersial.
> 2. Anda disarankan membuat sandaran fail permainan asal sebelum menterjemah atau menaik taraf versi.
> 3. Dengan menggunakan alat ini, anda mengesahkan bahawa anda telah membaca dan bersetuju dengan penafian penuh di bawah serta menanggung sendiri tanggungjawab undang-undang dan penggunaan yang berkenaan.

<details>
<summary><b>📜 Buka penafian penuh (9 peruntukan undang-undang lengkap)</b></summary>

<br>

#### 1. Tujuan alat
Alat ini (Alat Terjemahan Permainan Ren'Py) hanya untuk **pembelajaran, penyelidikan dan penggunaan peribadi**. Alat ini direka untuk membantu pengguna menterjemah permainan yang **hak sahnya mereka miliki** atau yang **telah dibenarkan secara nyata oleh pencipta asal**.

#### 2. Tanggungjawab pengguna
Pengguna alat ini hendaklah:
- **Mematuhi undang-undang dan peraturan setempat**. Pastikan penggunaan anda mematuhi undang-undang dan peraturan negara dan wilayah anda.
- **Menghormati harta intelek**. Terjemah hanya permainan yang hak sahnya anda miliki atau yang telah diberikan kebenaran.
- **Mendapatkan kebenaran yang sah**. Sebelum menterjemah sebarang permainan, pastikan anda mendapat kebenaran nyata daripada pencipta asal atau pemegang hak cipta.
- **Bertanggungjawab atas penggunaan**. Pengguna menanggung sepenuhnya segala akibat daripada penggunaan alat ini.

#### 3. Pematuhan undang-undang
Perlu diingat bahawa negara dan wilayah mempunyai peruntukan undang-undang yang berbeza berkenaan perkara berikut:
- **Undang-undang hak cipta**. Hak terjemahan ialah sebahagian daripada hak cipta. Menterjemah tanpa kebenaran boleh menjadi pelanggaran.
- **Peraturan kandungan**. Setiap negara mempunyai peraturan tersendiri untuk penyebaran kandungan digital.
- **Hak cipta digital**. DMCA dan undang-undang seumpamanya mempunyai peruntukan khusus untuk kandungan digital.
- **Kawalan eksport**. Kandungan tertentu mungkin tertakluk pada sekatan di bawah peraturan kawalan eksport.

**Pengguna bertanggungjawab mengetahui dan mematuhi undang-undang dan peraturan yang berkaitan di wilayah masing-masing.**

#### 4. Penafian tanggungjawab pembangun
Pembangun alat ini:
- **Tidak menghasilkan, menyimpan atau menyebarkan** sebarang kandungan permainan
- **Tidak menggalakkan atau menyokong sebarang bentuk pelanggaran hak**
- **Tidak menanggung apa-apa liabiliti undang-undang atas tindakan pengguna**
- **Tidak bertanggungjawab terhadap apa-apa kerugian langsung atau tidak langsung akibat penggunaan alat ini**
- **Berhak mengubah, mengemas kini atau menghentikan alat ini pada bila-bila masa**

#### 5. Pernyataan hak cipta
- Hak cipta enjin Ren'Py milik [Tom Rothamel](https://www.renpy.org/)
- Alat ini hanyalah bantuan terjemahan dan tidak memiliki hak cipta terhadap mana-mana permainan
- Hak cipta permainan yang diterjemah kekal milik pencipta asal
- Pengguna hendaklah menghormati harta intelek dan hasil usaha pencipta asal

#### 6. Tindakan yang dilarang
Dilarang sama sekali menggunakan alat ini untuk:
- Menterjemah karya yang dilindungi hak cipta tanpa kebenaran
- Mengedarkan karya terjemahan tanpa kebenaran
- Melanggar hak harta intelek pihak lain
- Menyebarkan kandungan yang menyalahi undang-undang
- Melakukan sebarang perbuatan yang menyalahi undang-undang

#### 7. Klausa penafian tanggungjawab
**Alat ini disediakan “seadanya” tanpa sebarang jaminan nyata atau tersirat. Dalam apa jua keadaan, pembangun tidak bertanggungjawab atas perkara berikut.**
- Sebarang ganti rugi langsung, tidak langsung, sampingan, khas, punitif atau berbangkit
- Sebarang akibat daripada pelanggaran undang-undang setempat
- Sebarang tuntutan yang timbul daripada pelanggaran hak cipta

#### 8. Penggunaan menandakan persetujuan
Dengan menggunakan alat ini, anda mengakui perkara berikut.
- Telah membaca, memahami dan bersetuju dengan semua terma penafian ini
- Mengesahkan bahawa wilayah anda membenarkan penggunaan alat ini
- Berjanji untuk mematuhi semua undang-undang dan peraturan yang terpakai

#### 9. Undang-undang yang terpakai
Penafian ini hendaklah ditafsir dan dikuatkuasakan mengikut undang-undang wilayah pembangun. Sebarang pertikaian hendaklah diselesaikan melalui rundingan secara baik.

*Peringatan akhir. Hormati hasil usaha pembangun permainan dan sokong permainan asli. Patuhi undang-undang dan peraturan setempat serta hormati harta intelek. Alat ini hanya untuk pembelajaran dan penyelidikan. Jangan gunakan untuk tujuan komersial.*

</details>

---

## 💝 Sokong pembangunan

Alat ini percuma dan sumber terbuka. Penggunaan model pihak ketiga mungkin dikenakan bayaran. Jika alat ini menjimatkan banyak masa penyetempatan anda, berikan **Star** atau belanja penciptanya secawan kopi melalui cara di bawah. Setiap sokongan membantu kemas kini ciri dan pembaikan masalah pada masa akan datang.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Berikan Star~" width="660">
</a>

<sub>🐳 Gambar sokongan berasal daripada <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>, perkhidmatan gambar sokongan README oleh Whale Star yang menaikkan tahap secara automatik mengikut bilangan GitHub Star. Anda juga boleh memaparkannya dalam repositori sendiri.</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Sokong saya di Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Kod penerimaan bayaran Alipay" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="Kod penerimaan bayaran WeChat Pay" height="320"> |

</div>
