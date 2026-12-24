# Alat terjemahan Ren'Py · Panduan pengguna

[README](README.md) · [Muat turun](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Gunakan alat penterjemahan Ren'Py untuk mengimport folder permainan atau arkib ZIP ke dalam projek setempat, semak terjemahan, kemudian eksport salinan permainan untuk diuji.

> Import hanya permainan daripada sumber yang dipercayai dan yang anda dibenarkan untuk memproses. Permintaan kepada model mungkin mengandungi teks asal, terjemahan dan konteks, serta mungkin dikenakan caj. Cuba terjemahkan sedikit teks dahulu.

Konfigurasi model → Pengurusan projek → Nama dan watak → Rentetan antara muka → Dialog → Konfigurasi fon → Eksport permainan

## 1. Konfigurasi model

![Konfigurasi model](../screenshots/07-settings.png)

Pilih penyedia perkhidmatan atau sediakan API serasi anda sendiri, masukkan kunci dan ID model, kemudian semak saiz tetingkap konteks dan panjang output maksimum. Uji sambungan, simpan dan aktifkan konfigurasi.

Konfigurasi aktif digunakan untuk semua projek. Pengambilan senarai model hanya menyemak katalog. Isikan kapasiti mengikut had sebenar perkhidmatan. Token penaakulan mungkin menggunakan sebahagian daripada kuota output. Jika panjang output maksimum kosong selepas naik taraf, isikan semula.

Dalam tetapan lanjutan, anda boleh melaraskan suhu dan mod penaakulan. Pencachean eksplisit dimatikan secara lalai dan hanya tersedia untuk gabungan alamat perkhidmatan dan model tertentu. Penulisan atau penyimpanan data dalam cache mungkin dikenakan caj.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Konfigurasi laluan

![Konfigurasi laluan](../screenshots/11-paths.png)

Program mencari SDK mengikut versi enjin dan cuba memuat turunnya jika tiada. Jika versi alternatif digunakan, semak log tugas. Sebelum memindahkan data, tunggu sehingga tugas selesai dan pilih folder kosong. Jangan tutup program semasa pemindahan.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Sebelum menaik taraf perisian, eksport pakej projek, hentikan perkhidmatan latar belakang, kemudian salin seluruh direktori data. Simpan salinan sandaran permainan asal secara berasingan. Untuk kembali ke versi terdahulu, buka salinan sebelum naik taraf dengan versi lama dan simpan secara berasingan terjemahan yang dihasilkan menggunakan versi baharu.

> Simpan sandaran penuh di luar kedua-dua folder dan sediakan ruang untuk salinan lengkap. Aplikasi menyalin dan menyemak fail sebelum bertukar folder, kemudian hanya memadamkan fail asal yang sepadan. Kemas kini sahaja tidak memerlukan pemindahan data.

## 3. Pengurusan projek

![Pengurusan projek](../screenshots/01-projects.png)

Apabila mencipta projek, pilih satu daripada 41 bahasa sasaran. Secara lalai, bahasa sasaran mengikut bahasa antara muka dan boleh ditetapkan dalam keutamaan. Untuk menterjemah ke bahasa lain, cipta projek berasingan daripada permainan asal.

Pilih folder permainan asal yang mengandungi subfolder game, muat naik ZIP atau cipta projek daripada sandaran. Jika kod sumber tiada, anda mungkin memerlukan unrpyc. Jika terjemahan dalam bahasa sasaran dikesan, anda boleh mengekalkannya, memadamkan terjemahan lama daripada salinan kerja sahaja atau membatalkan operasi.

![Pengurusan projek](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Pakej projek menyimpan kerja penterjemahan, sandaran permainan asal digunakan untuk pembaikan atau untuk mencipta projek baharu, dan permainan yang dieksport digunakan untuk ujian. Ketiga-tiganya tidak boleh saling menggantikan.

### Sandaran permainan

Apabila projek dipadamkan, sandaran permainan asal dikekalkan. Anda boleh menambah sandaran versi yang sama pada projek lama. Menukar folder sandaran luaran tidak memindahkan sandaran lama. Semak projek yang dipautkan sebelum membuat pembersihan.

`backups/originals/` · SHA-256

## 4. Nama dan watak

![Nama dan watak](../screenshots/02-names.png)

Tetapkan dahulu terjemahan nama watak utama. Operasi pukal hanya mengisi entri yang kosong. Pilihan untuk mengekalkan nama asal turut mempengaruhi teks yang sudah dipautkan. Apabila terjemahan nama dikosongkan, terjemahan yang dimasukkan secara manual untuk watak terpilih akan dibuang. Mengosongkan analisis hanya membuang profil watak.

### Semakan pautan nama

Bandingkan teks asal dengan terjemahan untuk mengesahkan, memautkan secara manual atau mengabaikan entri. Tindakan pada entri yang sudah diproses boleh dibuat asal. Kotak pilihan pada pengepala senarai semakan memilih hasil tapisan pada semua halaman. Semak bilangannya sebelum menghantar.

Sahkan dahulu skop semakan dan cara mengendalikan hasil yang sedia ada. Untuk semakan nama orang, anda boleh menjana cadangan sahaja atau menggunakan secara automatik hasil yang memenuhi syarat. Membatalkan operasi berkelompok akan mengekalkan perubahan yang dibuat selepasnya.

> Import hanya permainan daripada sumber yang dipercayai dan yang anda dibenarkan untuk memproses. Permintaan kepada model mungkin mengandungi teks asal, terjemahan dan konteks, serta mungkin dikenakan caj. Cuba terjemahkan sedikit teks dahulu.

## 5. Rentetan antara muka

![Rentetan antara muka](../screenshots/03-strings.png)

Cari teks asal atau terjemahan. Kotak pilihan dalam pengepala jadual memilih halaman semasa. Gunakan menu untuk memilih semua hasil tapisan. Penterjemahan entri terpilih hanya mengisi ruang kosong. Klik terjemahan untuk menyuntingnya dan tekan Ctrl/⌘+Enter untuk menyimpan. Semak pemboleh ubah dan tag dalam pratonton sebelum membuat penggantian pukal.

### Teks terbenam

Imbasan setempat tidak memanggil model. Semak kod sumber supaya kunci logik tidak disalah anggap sebagai teks paparan. Semakan AI menghantar kod yang berkaitan. Apabila hasil pengekstrakan digunakan, semua entri yang menunggu akan diproses tanpa mengira tapisan semasa.

Jika tugas gagal atau terganggu, semak tugas asal di pusat tugas terlebih dahulu. Jika boleh dicuba semula, proses hanya item yang belum selesai dalam skop asal. Jika skop tidak dapat disahkan, kembali ke halaman asal dan buat pilihan semula. Permintaan yang sudah dihantar masih mungkin dikenakan caj.

## 6. Dialog

![Dialog](../screenshots/04-dialogue.png)

Tapis mengikut watak. Dalam menu pilihan tambahan, anda boleh menulis atau menjana panduan gaya. Mod terperinci menggunakan rujukan lengkap. Mod ringan mengekalkan istilah, nama dan cadangan terjemahan. Mod kelompok sahaja tidak menyertakan bahan rujukan.

### Pelarasan dan pemberhentian

Bilangan entri rujukan boleh ditetapkan antara 0–200. Setiap kelompok hanya mengambil konteks sebelum entri pertamanya. Bilangan entri bagi setiap kelompok dilaraskan secara automatik. Pilih untuk berhenti selepas kelompok semasa selesai agar respons bagi permintaan yang sudah dihantar dapat diterima dan terjemahan yang sah dapat disimpan.

Jika tugas gagal atau terganggu, semak tugas asal di pusat tugas terlebih dahulu. Jika boleh dicuba semula, proses hanya item yang belum selesai dalam skop asal. Jika skop tidak dapat disahkan, kembali ke halaman asal dan buat pilihan semula. Permintaan yang sudah dihantar masih mungkin dikenakan caj.

## 7. Glosari

![Glosari](../screenshots/05-glossary.png)

Tambahkan teks asal, terjemahan dan jenis istilah. Tapis mengikut sumber dan klik terjemahan untuk menyuntingnya. Apabila entri dipilih merentas halaman, tindakan kosongkan hanya membuang terjemahan. Tindakan padam membuang istilah terpilih secara kekal.

Selepas glosari diaktifkan, istilah berkaitan boleh dijadikan rujukan untuk terjemahan seterusnya. Perubahan pada istilah tidak menulis ganti terjemahan yang sedia ada.

## 8. Eksport dan import terjemahan

Anda boleh mengeksport dalam format Excel, Word, TXT atau JSON. Apabila JSON diimport semula, entri dipadankan berdasarkan teks asal. Isikan terjemahan dalam Word mengikut baris dan kekalkan jenis, skop, bilangan baris serta susunannya. Import antara projek memerlukan bahasa sasaran yang sama. Pratonton konflik terlebih dahulu.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Pakej projek menyimpan kerja penterjemahan, sandaran permainan asal digunakan untuk pembaikan atau untuk mencipta projek baharu, dan permainan yang dieksport digunakan untuk ujian. Ketiga-tiganya tidak boleh saling menggantikan.

## 9. Peta cabang cerita

![Peta cabang cerita](../screenshots/09-story-graph.png)

Selepas peta dibina, anda boleh mengembangkan cabang, mencari babak atau melompat ke pengakhiran. Membina semula peta mungkin memanggil model sekali lagi. Lompatan dinamik mungkin tertinggal dan ringkasan AI hanya untuk rujukan. Perenderan eksperimen dengan enjin menjalankan kod permainan, jadi dayakannya hanya untuk permainan yang dipercayai.

## 10. Peta hubungan watak

![Peta hubungan watak](../screenshots/10-relations.png)

Tapis mengikut puak atau lihat watak yang muncul bersama. AI mungkin tersilap membuat inferens. Anda boleh menambah hubungan secara manual. Hubungan ini dikekalkan apabila peta dijana semula. Tetapan perenderan enjin dikongsi dengan peta cerita.

## 11. Eksport permainan

![Eksport permainan](../screenshots/06-export.png)

Tambahkan fon dahulu, kemudian semak entri yang belum diterjemahkan dan amaran eksport. Pilih bahasa lalai, butang terapung atau butang terbina dalam mengikut sokongan permainan. Jika permainan sudah mempunyai menu bahasa, gunakan menu asal untuk menguji hasil eksport.

Betulkan pemboleh ubah atau tag yang rosak bagi setiap item. Jika tidak dibetulkan, teks asal bagi item tersebut akan dikekalkan semasa eksport. Jika terjemahan bercanggah dengan istilah atau nama orang yang sepadan, terjemahan item diutamakan.

Semasa eksport, aplikasi menyemak ralat kompilasi. Pembaikan automatik mungkin memanggil model, menulis semula terjemahan atau melangkau teks terbenam yang bermasalah. Jika masih gagal, rujuk log tugas untuk menyemak skrip yang berkenaan.

`exports/<project>/<project>-translated.zip`

Semak nama watak, istilah dan gaya terlebih dahulu, kemudian terjemahkan antara muka dan dialog secara berkelompok. Semak fon, pemboleh ubah dan tag sebelum mengeksport. Ekstrak hasil eksport dan jalankan permainan untuk menguji menu, fail simpanan dan cabang jalan cerita.

## 12. Kemas kini versi dan pembaikan projek

Apabila versi permainan baharu tersedia, pilih kemas kini versi, sediakan permainan asal versi baharu dan semak laporan kemas kini. Naik taraf perisian biasa memindahkan pangkalan data projek secara automatik. Jika eksport projek lama bermasalah, baiki dengan permainan asal versi yang sama atau sandaran yang dipautkan. Elakkan pakej eksport yang sudah diterjemahkan.

### Naik taraf dan kembali ke versi terdahulu

Sebelum menaik taraf perisian, eksport pakej projek, hentikan perkhidmatan latar belakang, kemudian salin seluruh direktori data. Simpan salinan sandaran permainan asal secara berasingan. Untuk kembali ke versi terdahulu, buka salinan sebelum naik taraf dengan versi lama dan simpan secara berasingan terjemahan yang dihasilkan menggunakan versi baharu.

> Anda boleh memilih bahasa pemasang. Pada kali pertama, bahasa paparan Windows dipilih secara lalai atau bahasa Inggeris jika tidak tersedia. Kemas kini mencadangkan pilihan terakhir dan penyahpasangan menggunakan bahasa pemasangan. Di Windows, data dikekalkan secara lalai apabila aplikasi dinyahpasang. Dalam mod interaktif, anda boleh mengesahkan pemadaman data aplikasi dalam folder yang dipaparkan, termasuk projek dan sandaran setempat. Penyahpasangan senyap sentiasa mengekalkan data.

**Windows · v0.1.0–v0.5.16**　Pada Windows, penyahpasangan memadamkan seluruh folder pemasangan. Simpan data dan sandaran di luar folder itu.

Apabila membuka projek lama buat kali pertama, semak bahasa sasaran dan lapisan tempat perubahan ditulis. Pengesahan bahasa tidak menukar terjemahan. Pratonton item yang terjejas sebelum memutuskan sama ada untuk memindahkan, mengarkibkan atau memulihkannya.

## 13. Tetapan gesaan

Templat projek didahulukan daripada templat global. Bahasa antara muka menentukan set templat yang digunakan. Kandungan tersuai lama untuk bahasa Cina Ringkas kekal tersedia di bawah bahasa itu. Jika pemboleh ubah sasaran tiada, semak templat sebelum mengesahkan penggunaannya atau beralih kepada templat terbina dalam. Pratonton luar talian menggunakan contoh sintetik.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Log aplikasi

Tapis mengikut kata kunci, tahap dan modul. Dalam tetapan log, anda boleh mengeksport pakej diagnostik yang telah dibuang maklumat sensitifnya atau mendayakan log terperinci buat sementara waktu. Log disimpan selama 30 hari secara lalai. Memendekkan tempoh itu akan memadamkan log yang sudah luput secara kekal. Log permintaan model diurus secara berasingan.

`logs/` · `app.log`

### Log permintaan

Butiran kira-kira 500 permintaan terbaharu mungkin mengandungi teks asal dan terjemahan. Mengosongkan butiran akan memadamkan permintaan dan respons semua projek sambil mengekalkan ringkasan penggunaan.

## 15. Tugas berjadual

Pilih projek dan skop, kemudian tetapkan kira detik, waktu mula atau julat masa. Julat masa boleh merentasi tengah malam. Tugas yang masih berjalan akan dibatalkan apabila julat itu tamat. Jadual yang terlepas ketika perkhidmatan dihentikan tidak akan dijalankan semula. Jika templat menunggu pengesahan, semak secara manual sebelum memulakan tugas.

`23:00–05:00`

Selepas pelayar ditutup, tugas terus berjalan selagi perkhidmatan latar belakang masih aktif. Buka semula antara muka untuk melihat kemajuan. Menghentikan perkhidmatan akan mengganggu tugas yang sedang berjalan.

Jika tugas gagal atau terganggu, semak tugas asal di pusat tugas terlebih dahulu. Jika boleh dicuba semula, proses hanya item yang belum selesai dalam skop asal. Jika skop tidak dapat disahkan, kembali ke halaman asal dan buat pilihan semula. Permintaan yang sudah dihantar masih mungkin dikenakan caj.

## 16. Sambungan MCP

![Sambungan MCP](../screenshots/12-mcp.png)

Selepas didayakan, salin alamat titik akhir sebenar dan pilih Streamable HTTP dalam klien. Sambung semula selepas bertukar antara set alat terpilih dengan set penuh. Token hanya melindungi titik akhir MCP. Web API setempat tidak dilindungi oleh token itu. Benarkan hanya klien yang dipercayai untuk beroperasi.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Fon dalam aplikasi

Tambahkan fon yang mengandungi aksara sasaran dan dibenarkan untuk diedarkan. Anda boleh memilih beberapa fail serentak. Eksport akan berhenti jika tiada fon yang boleh digunakan. Sebelum memadamkan fon, semak projek yang sedang menggunakannya.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Konfigurasi fon

Tetapkan fon pengganti lalai untuk projek semasa. Bagi setiap fon, anda juga boleh mengekalkan fon asal atau memilih pengganti lain. Selepas mengubah tetapan, eksport semula dan semak dalam permainan jika ada aksara yang hilang atau masalah pada sambungan huruf, pemisahan baris dan susun atur kanan ke kiri.

Semak nama watak, istilah dan gaya terlebih dahulu, kemudian terjemahkan antara muka dan dialog secara berkelompok. Semak fon, pemboleh ubah dan tag sebelum mengeksport. Ekstrak hasil eksport dan jalankan permainan untuk menguji menu, fail simpanan dan cabang jalan cerita.

## 19. Statistik penggunaan

Tapis mengikut masa, projek, penyedia perkhidmatan dan model. Klik permintaan untuk melihat butiran. Tetapkan harga bagi setiap sejuta Token. Ruang kosong bermakna harga tidak diketahui, manakala sifar bermakna percuma. Harga boleh ditetapkan mengikut julat masa. Pengiraan semula kos terdahulu memerlukan pengesahan berasingan.

### Log permintaan

Butiran kira-kira 500 permintaan terbaharu mungkin mengandungi teks asal dan terjemahan. Mengosongkan butiran akan memadamkan permintaan dan respons semua projek sambil mengekalkan ringkasan penggunaan.

`data/app.db`

> Selepas naik taraf daripada v0.5.16, butiran permintaan lama yang disimpan masih boleh dilihat tetapi tidak termasuk dalam jumlah penggunaan. Semak caj terdahulu pada bil penyedia.

## 20. Keutamaan

Bahasa aplikasi mengikut bahasa sistem secara lalai. Bahasa ini turut mempengaruhi gesaan dan analisis yang baru dijana. Menukar bahasa antara muka tidak mengubah terjemahan sedia ada. Keutamaan disimpan secara automatik. Jika simpanan gagal, cuba lagi. Pemindahan folder data memerlukan pengesahan berasingan.

Apabila mencipta projek, pilih satu daripada 41 bahasa sasaran. Secara lalai, bahasa sasaran mengikut bahasa antara muka dan boleh ditetapkan dalam keutamaan. Untuk menterjemah ke bahasa lain, cipta projek berasingan daripada permainan asal.

## 21. Bahasa projek

Bahasa sumber boleh dikesan secara automatik atau ditetapkan secara manual. Pembetulan pada satu baris didahulukan daripada tetapan fail dan babak. Nama lapisan terjemahan destinasi peka huruf besar dan kecil. Pemindahan hanya mengisi ruang kosong dan mengekalkan pautan manual. Selepas lapisan tidak aktif diarkibkan, anda boleh mempratonton pemulihan mengikut kelompok.

Apabila membuka projek lama buat kali pertama, semak bahasa sasaran dan lapisan tempat perubahan ditulis. Pengesahan bahasa tidak menukar terjemahan. Pratonton item yang terjejas sebelum memutuskan sama ada untuk memindahkan, mengarkibkan atau memulihkannya.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Gambaran keseluruhan projek

Lihat kemajuan terjemahan dan langkah seterusnya yang dicadangkan. Melalui semakan praterjemahan, buka pemautan nama atau semakan teks terbenam. Panduan permulaan boleh dibuka semula pada bila-bila masa melalui menu bantuan.

Semak nama watak, istilah dan gaya terlebih dahulu, kemudian terjemahkan antara muka dan dialog secara berkelompok. Semak fon, pemboleh ubah dan tag sebelum mengeksport. Ekstrak hasil eksport dan jalankan permainan untuk menguji menu, fail simpanan dan cabang jalan cerita.

### Pusat tugas

Muat semula halaman untuk melihat tugas sekali lagi. Jika pengesahan diperlukan, buka tugas berkenaan dan semak isu sebelum meneruskan.

Selepas pelayar ditutup, tugas terus berjalan selagi perkhidmatan latar belakang masih aktif. Buka semula antara muka untuk melihat kemajuan. Menghentikan perkhidmatan akan mengganggu tugas yang sedang berjalan.

Jika tugas gagal atau terganggu, semak tugas asal di pusat tugas terlebih dahulu. Jika boleh dicuba semula, proses hanya item yang belum selesai dalam skop asal. Jika skop tidak dapat disahkan, kembali ke halaman asal dan buat pilihan semula. Permintaan yang sudah dihantar masih mungkin dikenakan caj.
