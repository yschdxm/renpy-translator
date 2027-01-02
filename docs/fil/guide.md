# Tool sa Pagsasalin ng Ren'Py · Gabay sa Paggamit

[README](README.md) · [Releases](https://github.com/yschdxm/renpy-translator/releases)

**Pag-import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

Maaaring maglaman ang ZIP ng mga folder, isa pang ZIP ng laro o APK kasama ang mga RPA file nito. Puwede ring piliin ang mga hiwalay na RPA file kasama ng pangunahing pakete. Kung maraming laro o platform ang makita, i-extract ang panlabas na ZIP at pumili ng isang bersiyon.

Orihinal na pakete ng parehong bersyon para sa target na platform (opsyonal) · ZIP / APK / XAPK / APKS

**Pag-export**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Eksperimental)

Gamitin ang Tool sa Pagsasalin ng Ren'Py upang mag-import ng folder ng laro o ZIP sa isang lokal na proyekto, suriin at pinuhin ang mga salin, at mag-export ng kopya ng laro na maaaring subukan.

Mag-import lamang ng mga pinagkakatiwalaan at awtorisadong laro. Maaaring maglaman ang mga request sa modelo ng orihinal na teksto, salin, at konteksto, at maaaring magkaroon ng bayad. Subukan munang magsalin ng kaunting teksto.

**Unang paggamit**　Piliin ang wika ng app sa «Mga Kagustuhan» at subukan ang koneksiyon sa «Mga Setting ng Modelo». Binubuksan ng «?» sa tabi ng pamagat ng pahina ang kaukulang kabanata. Gabay lamang sa lokasyon ang mga screenshot; ang nakasaad sa kasalukuyang interface ang susundin.

Mga Setting ng Modelo → Bagong Proyekto → Mga Pangalan at Karakter → Mga UI String → Diyalogo → Mga Setting ng Font → I-export ang Laro

**Iba pang mga wika · Languages**

[简体中文](../使用说明.md) · [English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Mga Setting ng Modelo

Home → Mga Setting → Mga Modelo

![Mga Setting ng Modelo](../screenshots/07-settings.png)

Pumili ng provider o pasadyang OpenAI-compatible interface, ilagay ang API key at ID ng modelo, at tiyakin ang context window at maximum output length. Subukan ang koneksiyon, i-save, at i-activate ang setting.

I-click ang «Kunin ang listahan ng modelo» upang mabasa online ang mga modelong magagamit ng iyong account at maidadagdag sa dropdown. Direktoryo ng modelo lang ang binabasa nito at walang ipinapadalang tekstong isasalin. Para sa mga platform na maraming modelo gaya ng SiliconFlow o OpenRouter, maaari mong kunin online ang listahan bago pumili. Kapag pinili ang «Pasadyang OpenAI-compatible interface», maaaring manu-manong ilagay ang Base URL at ID ng modelo.

- **Context window**　Kabuuang kapasidad ng window na aktwal na ibinibigay ng serbisyo ng modelo (1 K = 1,024 Tokens, 1 M = 1,048,576 Tokens); para sa lokal na modelo, ilagay ang aktwal na naka-load na halaga.
- **Maximum output length**　Pinakamataas na bilang ng output Token sa bawat request (kasama ang paggamit sa pag-iisip na binibilang ng provider), na ginagamit bilang limitasyon sa pagbuo at dynamic batching.
- Kasama sa maximum output length ang nilalaman ng pag-iisip (thinking), at sinusunod ng lahat ng feature sa pagsasalin at pagsusuri ang setting na ito.

Maaaring baguhin sa mga advanced na setting ang temperature at thinking mode. Naka-off bilang default ang explicit caching at magagamit lamang sa piling kombinasyon ng endpoint at modelo. Maaaring may bayad ang pagsulat o pag-iimbak ng cache.

Kapag nagpalit ng provider o modelo, suriin ulit ang kapasidad at mga presyo. Ang context window ng mga lumang bersiyon ay kino-convert mula K patungong Token. Noong una, ginamit ang 1000 bilang tanda ng walang itinakdang limitasyon sa output; pagkatapos ng upgrade, magiging blangko ito at kailangang punan ayon sa aktwal na kapasidad. Sa bagong bersiyon, maaari nang malinaw na ilagay ang 1000.

Nalalapat sa lahat ng proyekto ang naka-activate na setting. Tingnan ang Kabanata 2 para sa SDK at data folder, Kabanata 16 para sa MCP Access, at Kabanata 19 para sa Mga Istatistika ng Paggamit.

## 2. Mga Path

![Mga Path](../screenshots/11-paths.png)

### Ren'Py SDK

Kapag gumagawa, nag-a-update, o nag-e-export ng proyekto, eksaktong itinutugma ng app ang SDK sa bersiyon ng engine ng laro at awtomatikong nagda-download kung wala ito. Kapag hindi makuha ang eksaktong bersiyon, bumabalik ito sa pinakabagong SDK na pareho ang major version at nagpapakita ng paalala sa task log. Naka-install ang SDK sa ilalim ng `tools/` sa data folder.

### Data folder

Dito nakaimbak ang mga proyekto, setting, log, at na-export na file. Bago maglipat ng data folder, hintaying matapos ang lahat ng gawain, magtabi ng buong backup sa labas, at pumili ng walang lamang folder. Huwag isara ang serbisyo habang naglilipat. Hindi ililipat ng pagpapalit ng panlabas na lokasyon ng backup ng orihinal na laro ang mga lumang backup.

Bago i-upgrade ang app, mag-export muna ng project package, isara ang background service, at kopyahin ang buong data folder. Magtabi rin ng kopya ng mga panlabas na backup ng laro. Upang bumalik sa lumang bersiyon, buksan ang kopya bago ang upgrade gamit ang lumang app at itabi nang hiwalay ang mga bagong salin.

> Bago maglipat, magtabi ng buong backup sa labas ng parehong luma at bagong folder at maglaan ng sapat na espasyo. Kinokopya at sinusuri muna ng app ang mga file bago linisin ang lumang kopya. Hindi kailangan ng manu-manong paglipat para sa karaniwang upgrade ng app.

## 3. Pamamahala ng Proyekto

![Pamamahala ng Proyekto](../screenshots/01-projects.png)

Bago ayusin o i-update ang proyekto, i-save ang mga pagbabago at isara ang mga tab nito sa lahat ng window.

Sa Home, puwede mong pamahalaan ang mga proyekto, i-configure ang mga modelo, at tingnan ang paggamit at mga log ng app. Sa Mga Proyekto sa Home, puwede kang magbukas ng ilang proyekto nang sabay-sabay at magtrabaho sa magkakahiwalay na tab.

Para makita nang magkatabi ang dalawang proyekto, i-drag ang isang tab palabas ng window. Kung hindi mabuksan ang bagong window, mananatiling bukas ang orihinal na tab. Sumusunod ang tab sa pointer ng mouse habang dina-drag mo ito.

Ginagamit ng mga proyekto ang pandaigdigang modelo bilang default. Pumili ng ibang configuration sa “Mode ng Pagsasalin” ng proyekto. Kung buburahin mo ito, pumili muna ng kapalit bago magpadala ng mga bagong kahilingan.

I-drag ang tab ng proyekto sa tab bar ng ibang window para ilipat ito roon. Awtomatikong magsasara ang pangalawang window kapag inilipat o isinara mo ang huling tab nito. Awtomatikong sine-save ang mga lokal na draft. Piliin ang I-save para mailapat ang mga pagbabago sa proyekto. Sa library ng proyekto, piliin ang Draft · I-export para makuha pati ang mga draft na itinabi noong nagtanggal ng proyekto. Sa LAN, nasa kasalukuyang session lang ng browser ang mga draft.

Iniimbak ng project package ang gawa sa pagsasalin, ginagamit ang backup ng orihinal na laro sa pag-aayos o paggawa ng bagong proyekto, at ginagamit ang na-export na laro para sa pagsubok. Hindi maaaring ipagpalit sa isa't isa ang tatlo.

### Bagong Proyekto

![Bagong Proyekto](../screenshots/08-new-project.png)

Sa paggawa ng bagong proyekto, pumili ng isa sa 41 target na wika. Sinusundan ng default na target ang wika ng app, o maaaring itakda sa Mga Kagustuhan. Para isalin sa ibang wika, gumawa ng hiwalay na proyekto mula sa orihinal na laro.

Piliin ang root folder ng orihinal na laro (na may `game/` subfolder), ZIP, o backup ng orihinal na laro. Maaaring i-import ang umiiral na project package mula sa library ng proyekto. Kapag gumagawa ng proyekto, awtomatikong ina-unpack ng app ang `.rpa`, tinatawag ang `unrpyc` para sa `.rpyc` na walang source code, at ginagamit ang Ren'Py SDK upang bumuo ng template ng salin at i-import sa SQLite. Kasama sa Windows release package ang mga component sa pag-decompile.

Kapag may nakitang dati nang salin habang gumagawa o nag-a-update ng proyekto sa background, muling lalabas ang dialog ng kumpirmasyon.

Kapag gumagawa o nag-a-update ng proyekto, nakikilala ng app ang mga karaniwang alternatibong pangalan para sa lahat ng 41 target na wika. Halimbawa, parehong Pinasimpleng Tsino ang `chinese` at `schinese`. Kung iisa ang tiyak na salin sa target na wika sa “May nakitang mga dati nang salin”, piliin ang **I-import ang mga dati nang salin**, **Burahin ang salin at isaling muli**, o **Kanselahin**.

Kung marami ang salin, tingnan ang preview, lagyan ng tsek ang gusto mo at pindutin ang **I-import ang mga napiling salin**. Para sa rehiyonal na baryante o di-kilalang code, lagyan lang ng tsek kung angkop sa kasalukuyang target na wika. Kung walang malinaw na tugma, puwedeng piliin ang **Laktawan ang pag-import**. Kung wala sa mga komento ang orihinal na teksto, mababawi ang mga salin ng diyalogong tumutugma sa mga template ng laro.

Puwede lang magbura kung tiyak na para sa target na salin ang folder. Ang saling iyon lang ang aalisin sa kopya ng laro at muling gagawin ang mga template. Mananatili ang orihinal na laro, ibang wika at mga manwal na salin sa proyekto. Walang awtomatikong ipapadalang kahilingang may bayad.

Hindi binabago ng pagwawasto sa natukoy na orihinal na wika ang target na wika ng pagsasalin. Pinapanatili ng pag-update ng bersiyon, pag-aayos, at pag-import ng project package ang orihinal na target ng proyekto. Para sa pag-import mula sa ibang proyekto, kailangang pareho ang target na wika; hindi maaaring direktang mag-import sa pagitan ng Simplified at Traditional Chinese. Kung may hindi makilalang translation layer sa lumang proyekto, mag-backup muna, pagkatapos ay suriin ang wika ng umiiral na salin sa panel ng Wika ng Proyekto. Hindi kino-convert ng kumpirmasyon ang umiiral na salin.

### Mga Backup ng Laro

Iniimbak ng «Mga Backup ng Laro» ang orihinal na file ng laro bago iproseso. Iniimbak ng «I-export ang project package» ang proyekto ng pagsasalin nang hindi isinasama ang backup ng orihinal na laro.
Maaaring i-on o i-off nang hiwalay ang backup sa paggawa at pag-update ng proyekto. Gumagamit ang backup ng uncompressed na ZIP (halos kasinglaki ng laro), at nangangailangan ng pansamantalang espasyo sa pag-extract ang pag-upload ng ZIP.
Ang default na lokasyon ay `backups/originals` sa data folder, o maaaring pumili ng panlabas na folder. Hindi ililipat ng pagbabago ng lokasyon ang mga umiiral na panlabas na backup.
Isang kopya lamang ang itinatago para sa bawat natatanging archive; kapag hindi natapos ang paggawa o pag-update, makikita ang tapos na backup sa «Hindi nakaugnay».

- Para sa mga lumang proyekto, i-click ang «Magdagdag ng backup ng proyekto», piliin ang proyekto, at ibigay ang folder o ZIP ng orihinal na laro na pareho ang bersiyon.
- Pinipili muna ng «Ayusin ang proyekto» ang nakaugnay na backup at sinusuri ang SHA-256 bago gamitin; maaari rin ang «Gumawa ng proyekto mula sa backup». Sa pagsusuri at pag-extract ng backup, makikita ang laki ng naprosesong data at ang kabuuang laki.
- Pinapanatili ang backup ng orihinal na laro kapag tinanggal ang proyekto. Bilang default, pinapanatili ang dalawang pinakabagong lumang bersiyon; ang mas luma ay minamarkahang «Maaaring linisin». Bago maglinis, suriin ang lahat ng nakaugnay na proyekto, piliin, at kumpirmahin ang pagtanggal. Hindi nabubura ang mga salin kapag tinanggal ang backup ng orihinal na laro.
- Kung nabigo ang beripikasyon ng backup, ibigay ulit ang orihinal na laro. Kung may symbolic link o directory junction ang pinagmulan, magtabi ng sariling kopya at i-off ang backup na ito.

### Mga Aksiyon sa Pamamahala ng Proyekto

Tuloy ang mga gawain sa background kapag bumalik ka sa Home o isinara mo ang tab ng proyekto. Bago mag-update, magpalit ng pangalan, o magtanggal ng proyekto, i-save ang mga pagbabago at isara ang tab nito.

| Button | Paliwanag |
|---|---|
| Buksan | Binubuksan ang proyekto sa sarili nitong tab o lumilipat sa tab na iyon kung bukas na |
| Palitan ng pangalan | Baguhin ang pangalan ng proyekto nang hindi binabago ang target na wika |
| I-update ang bersiyon | I-upgrade ang proyekto kapag may bagong bersiyon ang laro (tingnan ang Kabanata 12) |
| Ayusin ang proyekto | I-refresh ang lumang proyekto gamit ang orihinal na laro habang pinapanatili ang mga salin |
| I-export | I-export ang project package (para sa backup/paglipat; gamitin ang «I-import ang proyekto» sa ibang computer) |
| Tanggalin | Burahin ang data ng proyekto (hindi naaapektuhan ang orihinal na laro) |

## 4. Mga Pangalan at Karakter

![Mga Pangalan at Karakter](../screenshots/02-names.png)

Ginagamit sa pagsasalin ng pangalan at pagsusuri ng tauhan ang mga termino ng proyekto mula sa diyalogo at mga UI string. Ang kasamang sanggunian ng mga UI string lang ang nilalaktawan.

Maaaring unti-unting punan ang mga pangalan at pagsusuri ng karakter nang hindi kailangang tapusin ang lahat bago magsalin; inirerekomendang itakda muna ang pangalan ng mga pangunahing karakter upang maiwasan ang hindi pagkakapareho.

- **Bultuhang pagproseso ng karakter**　Lagyan ng tsek ang mga karakter at i-click ang «Isalin ang napili (bilang)» sa itaas; piliin ang isalin at suriin, isalin lamang ang pangalan, o suriin lamang. Ang checkbox sa header ay para lang sa pahinang ito; gamitin ang dropdown sa tabi para sa «Piliin lahat ng na-filter». Hindi maaaring piliin ang mga karakter na walang display name. Pinapanatili ang napili kapag lumilipat ng pahina, pero naki-clear kapag binago ang paghahanap o filter. I-click ang «Alisin ang pagpili» o pindutin ang Esc upang ibalik ang buong menu. Pinupunan lamang ng bultuhang aksiyon ang kulang na impormasyon; papanatilihin ang mga nailagay nang salin ng pangalan, setting na «Panatilihin ang orihinal na pangalan», at mga profile.

- **I-clear ang salin**　Kiniki-clear ang **lahat** ng isinaling pangalan ng mga napiling karakter, kabilang ang mga salin ng AI at manu-manong salin. Hindi nagbabago ang switch na «Panatilihin ang orihinal na pangalan», pagsusuri, at mga umiiral na salin ng diyalogo.
- **I-clear ang pagsusuri**　Kiniki-clear ang mga profile ng pagsusuri ng mga napiling karakter. Hindi nagbabago ang mga isinaling pangalan at umiiral na salin ng diyalogo.

Piliin muna ang **lahat ng miyembro ng grupong magkapareho ang pangalan** bago i-clear ang salin.

**Posibleng tala**　Salain ang mga naka-save na pangalan para suriin ang paliwanag sa mga variable. Hindi ise-save o awtomatikong isasaling muli ang mga bagong pangalang minarkahan.

**Pagsuri ng salin**　Sa “Mga Tauhan”, “Mga UI String” at “Diyalogo”, mga entry lang na naisalin na ang sinusuri. Makikita sa “Pangkalahatang-ideya” ang bilang ng mga entry na kailangang suriin. Itama at i-save ang salin. Puwedeng balewalain ang mga babala at tip, pero hindi ang mga error. Kapag nagbago ang orihinal o ang salin, susuriin itong muli. Piliin ang mga entry at kumpirmahin ang “Isalin muli gamit ang AI”. Draft lang ang gagawin at maaaring may bayad. Susuriin muli ang kaligtasan bago mag-export.

### Panatilihin ang orihinal na pangalan

Pinapanatili ang mga nailagay nang salin ng pangalan. Sumusunod sa switch ang mga nakaugnay na diyalogo at string. Sa mga lumang proyekto, maaaring kumpirmahin ang mga link sa «Pagsusuri ng Link ng Pangalan».

Ine-link ng mga bagong salin ng diyalogo at UI string ang mga malinaw na natukoy na pangalan. Kapag binago ang isinaling pangalan o switch, magbabago rin ang nakaugnay na teksto. Kung manu-manong pinalitan ng palayaw sa isang linya, mananatili ang hiwalay na baybay na iyon. Mag-export ulit upang makita ang pagbabago sa laro.

Isinaling pangalan = orihinal na pangalan → I-convert ang lumang setting na «Panatilihin ang orihinal na pangalan»

Pagkatapos mag-filter, piliin lamang ang mga karakter na kailangang i-convert at ibukod ang mga manu-manong magkapareho ang pangalan na dapat panatilihin. Kapag kinumpirma, iki-clear nito ang mga magkaparehong halaga, io-on ang switch na «Panatilihin ang orihinal na pangalan», at ili-link ang mga umiiral na salin sa buong proyekto.

### Pagsusuri ng Link ng Pangalan

Bilang default, inaalis muna ng app ang mga karaniwang salitang nakasulat sa maliliit na titik, gaya ng `you` at `woman`, bago tingnan kung may magkakapangalan na tauhan. Sa mga sistemang walang malalaki at maliliit na titik, ginagamit ang mga pantawag at hangganan ng salita sa wika.

Sa karaniwang setting, hindi kailangang suriin ang linya kung sa salin lang lumitaw ang pangkalahatang tawag. Tinitingnan din ng app ang kasunod na teksto para matukoy ang panghalip sa simula ng pangungusap. Kung pangalan ng tauhan ang tawag, markahan ito bilang pangngalang pantangi.

Pinapangkat ayon sa tauhan ang ilang paglalarawan, trabaho at label ng midya na nasa salin lang. Tingnan ang mga halimbawa at kumpirmahin ang awtomatikong mode para masuri ang bawat linya. Maaaring salain ang mga nakabinbing linya ayon sa tauhan. Kung karaniwang salita rin ang pangalan o laki lang ng titik ng pantukoy ang naiiba, maaaring magmungkahi ng ugnayan kapag iisa ang katugmang salin. Suriin muna bago kumpirmahin. Ang mga kilalang pangalan na sa salin lang nakita ay minamarkahan ng kulay kahel para masuri.

Kapag naghahanap ng mga posibleng bagong pangalan, sinasala ng app ang mga karaniwang salitang pangkayarian, mga sigaw na nakasulat sa malalaking titik lamang at mga pangkalahatang label. Sa wikang Aleman at sa mga sistema ng pagsulat na walang pagkakaiba ang malalaki at maliliit na titik, hindi nito ginagamit ang malalaking titik bilang palatandaan ng pangalan. Sa «Mga Karakter at Tawagan», batay sa orihinal na wika ang pagkilala sa mga pangalan ng propesyon at paghiwalay sa mga ito sa iba pang pantawag at pangkalahatang label. Hindi itinuturing na mga propesyon ang mga panghalip at tawag sa mga grupo.

Maaaring direktang pumunta mula sa Pangkalahatang-ideya sa mga entry na nangangailangan ng pasya. Kung maraming karakter ang kumukuha ng pangalan mula sa iisang variable, tukuyin sa «Mga Karakter at Tawagan» kung kaninong salin ang gagamitin sa teksto habang nananatiling hiwalay ang mga karakter.

1. Sa **Handa nang i-link**, pumili ng linya sa kaliwa. Sa kanan, ihambing ang orihinal, kasalukuyang salin, at epekto ng link. Kapag kinumpirma, awtomatiko itong lilipat sa susunod.
2. Sa **Nangangailangan ng pasya**, suriin ang dahilan at konteksto. Kung tumutukoy talaga sa karakter ang pangalan, i-click ang **I-link nang manu-mano**, piliin ang karakter, at ilagay ang pangalang lumilitaw sa linya. Piliin lang ang pang-ilang paglitaw kung higit sa isang beses ito lumitaw. Papalitan ng pag-save ang lahat ng link sa linyang ito. Para sa karaniwang salita o palayaw na ayaw i-link, i-click ang **Laktawan ang linyang ito**.
3. Pinagsasama-sama ng **Inirerekomendang laktawan** ang mga entry na may mataas na kumpiyansang tinukoy ng AI bilang karaniwang salita, panghalip, o pagkakaltas. Lagyan ng tsek at i-click ang **Laktawan ang napili**. Ipinapakita ng **May salungatan** ang posibleng maling salin o hindi wastong link na kailangang suriin.
4. Naglalaman ang **Iba pang palatandaan** ng tekstong hindi tumama sa kilalang karakter. Sa **Mga Naproseso**, maaaring suriin ang mga nakaugnay at nilaktawang linya; ibabalik ng pag-unlink at paglaktaw ang na-save na salin.

Sa «Mga Naproseso», maaaring pumili sa iba't ibang pahina at i-click ang «Bawiin ang napili» upang i-unlink at ibalik ang na-save na salin nang hindi binabago ang pangalan sa talahanayan ng karakter.

Sa **Mga Naproseso**, i-filter ayon sa **Nilaktawan**, piliin ang linya, at i-click ang **Bawiin ang paglaktaw**. Kung valid pa rin ang dating link at hindi nagbago ang teksto, ibabalik ang dating link. Kung walang na-save na link ang lumang bersiyon, hindi na valid ang karakter, o nagbago ang teksto, pananatilihin ang kasalukuyang teksto at itutugma ulit.

Pinapanatili ang pagkapili sa hilera sa iba't ibang pahina. Tanging ang pahinang ito lamang ang kinokontrol ng checkbox sa header; saklaw ng “Piliin lahat ng resulta ng filter” sa tabi nito ang lahat ng pahina. Bago simulan ang pagsusuri ng AI, suriin ang bilang ng ipapadala, kung paano haharapin ang umiiral na resulta, at ang budget ng Token sa advanced na opsiyon. Maaaring magmungkahi lamang o awtomatikong maglapat ng kwalipikadong resulta ang pagsusuri ng pangalan; papanatilihin ng pagbawi ng batch ang mga mas bagong pagbabago.

- Magbigay lamang ng mungkahi
- Balanse (inirerekomenda) · Awtomatikong inilalapat ang mga resultang may mataas na kumpiyansa; ang iba ay nananatiling mungkahi o naghihintay ng kumpirmasyon.
- Awtomatikong ilapat · Hangga't ligtas, awtomatikong inilalapat habang pinapanatili ang mababawing batch.

Pagkatapos ng kabiguan o pagkaputol, suriin muna ang orihinal na gawain sa Sentro ng Gawain. Kung maaaring subukan ulit, ang mga hindi pa natapos sa orihinal na saklaw lamang ang ipoproseso. Kung hindi matiyak ang saklaw, bumalik sa orihinal na pahina at pumili ulit. Maaaring singilin pa rin ang mga naipadalang request.

## 5. Mga UI String

![Mga UI String](../screenshots/03-strings.png)

Simulan ang pagsasalin → Isalin lahat ng hindi pa naisalin / Isalin ang kasalukuyang filter / Isalin ang pahinang ito

- Sa talahanayan, **i-click ang salin upang buksan ang multi-line editor**, habang nakikita ang orihinal na teksto; Enter para sa bagong linya, i-click ang I-save o Ctrl/⌘+Enter upang mag-save. Kapag nabigo ang pag-save, papanatilihin ang draft; itinatapon ng Kanselahin ang pag-edit.
- **Isalin o i-clear ang napili**　Pinapanatili ang napiling hilera sa iba't ibang pahina. Para lang sa pahinang ito ang checkbox sa header; saklaw ng «Piliin lahat ng na-filter» ang lahat ng pahina. I-click ang «Isalin ang napili» at kumpirmahin upang isalin lamang ang mga wala pang salin sa napili at panatilihin ang umiiral na salin. Kung nais isalin ulit, suriin muna ang napili, i-click ang «I-clear ang mga napiling salin», at kumpirmahin.
- **Hanapin at palitan ang salin**: Eksaktong literal at case-sensitive na pagpapalit sa lahat ng pahina ng kasalukuyang filter; i-preview muna ang bilang ng tugmang entry, dami ng paglitaw, at unang 30 paghahambing bago kumpirmahin. Hindi magbabago ang orihinal na teksto. Kung nagbago ang mga kaugnay na salin pagkatapos ng preview, hihilingin ng app na mag-preview ulit; suriin ang preview dahil tinutugma rin nito ang mga variable at tag.
- Sa bawat hilera, gamitin ang «Isalin gamit ang AI» upang isalin ulit ang isang entry, at «Konteksto» upang makita ang lokasyon sa source code.

### Pagsusuri ng Naka-embed na Teksto

Habang ginagawa ang proyekto, makikita ang progreso ng pag-scan ng naka-embed na teksto at pagtutugma ng mga pangalan. Parehong matatapos sa device nang walang tawag sa modelo bago matapos ang gawain. Pagkatapos mag-update ng proyekto, awtomatikong ini-scan sa background ang naka-embed na teksto gamit ang mga lokal na patakaran (walang tawag sa modelo). Tingnan ang progreso sa Pangkalahatang-ideya o buksan ang **Pagsusuri ng Naka-embed na Teksto** mula sa pahina ng Mga String. Para sa mga lumang proyekto o binagong source code, i-click ang **I-scan ulit**.

Pagkatapos i-scan ulit ang lumang proyekto, masusuri mo ang nakapirming tekstong dumadaan sa iba’t ibang script papunta sa interface, gaya ng nilalaman ng SMS, mga pagpipiliang sagot at pamagat ng listahan. Tiyaking para sa screen ang teksto bago ilapat ang mga pagbabago. Sa talahanayan ng salin lang idinaragdag ang mga nakapirming argumentong ito. Huwag baguhin ang mga target ng pagtalon, pangalan ng resource o halagang ginagamit sa lohika ng laro. Hindi sakop ng pag-scan ang teksto sa mga larawan.

1. Pumili ng teksto sa kaliwa; lalabas sa kanan ang dahilan ng pagtukoy, konteksto sa source code, at paraan ng paglapat. Maaaring mag-filter ayon sa teksto, file, at uri.
2. Maaaring idagdag sa iba't ibang pahina ang **Inirerekomendang i-extract**. Sinusuportahan ng **Nangangailangan ng pasya** ang manu-manong pagproseso o pagsusuri ng AI. Nasa **Inirerekomendang laktawan** ang mga tekstong ginagamit lang sa resource o lohika. Ang **May panganib** ay maaaring gamitin kapwa sa display at lohika; suriin muna ang source code at may dagdag na babala kung idaragdag.
3. Awtomatikong sine-save ang **Idagdag sa mga ilalapat** at **Laktawan**. Suriin ang listahan sa **Naghihintay ilapat**. Poprosesohin ng **Ilapat ang na-extract** ang lahat ng naghihintay na item anuman ang filter; lalabas ang mga bagong entry sa pahina ng Mga String kapag matagumpay.
4. Sa **Mga Naproseso**, i-filter ayon sa Na-extract o Nilaktawan at i-click ang **Bawiin ang napili** (suportado ang magkahalong pagpili at iba't ibang pahina). Binubuo ulit ng pagbawi ng extraction ang talahanayan ng salin habang pinapanatili ang mga umiiral na string at salin. Maaaring manatiling aktibo ang parehong teksto sa ibang lokasyon.

Hindi binabago ng pagtutugma ng talahanayan ng salin ang orihinal na script. Ang paglalagay ng marka sa source code at dynamic template ay ginagawa lamang sa kopya ng export. Ipapadala ng pagsusuri ng AI ang mga kandidato at kaugnay na source code; hihingi muna ng kumpirmasyon sa saklaw bago simulan.

## 6. Diyalogo

![Diyalogo](../screenshots/04-dialogue.png)

Sa «Simulan ang pagsasalin», piliin ang pahinang ito, mga resulta ng filter, lahat ng hindi pa naisalin, o partikular na karakter. Pagkatapos maglagay ng tsek, gamitin ang «Isalin ang napili» upang punan lamang ang mga wala pang salin. I-click ang salin upang mag-edit nang manu-mano; Ctrl/⌘+Enter upang mag-save.

Maaaring unti-unting punan ang mga pangalan at pagsusuri ng karakter; inirerekomendang itakda muna ang mga pangunahing karakter upang maiwasan ang hindi pagkakapareho.

### Mode ng Pagsasalin

- Malalim · Buong epekto: mga katangian ng karakter + pagkuha ng termino + gabay sa estilo + konteksto (priyoridad ang kalidad)
- Magaan · Glosaryo + talahanayan ng pangalan + mungkahi lamang sa pagsasalin
- Bultuhan lang · Pinoproseso lamang ang kasalukuyang batch nang walang dagdag na reference.

### Gabay sa Estilo

Buksan ang gabay sa estilo sa «Higit pa», isulat nang manu-mano o ipabuo sa AI mula sa sample ng diyalogo. Pagkatapos i-save, i-on ang switch ng gabay sa estilo sa «Fine-tune» upang maisama ito sa mga request.

### Fine-tune

- **Bilang ng reference line**　Maaaring itakda mula 0 hanggang 200 (0 = walang reference line). Para sa isang linya, kumukuha hanggang sa itinakdang bilang bago at pagkatapos; para sa batch, bago lang ang simula ng batch. Binabawasan ito kapag kulang ang espasyo.
- **Laki ng batch**　Awtomatikong inaangkop ayon sa context window, maximum output length, at aktwal na haba ng teksto.

- **Konteksto**: Tingnan ang script label at nakapalibot na linya upang masuri ang tono.

Hinihintay ng **«Ihinto pagkatapos ng batch na ito»** na bumalik at ma-save ang mga naipadalang request nang hindi nagbubukas ng bagong batch o muling pagsubok. Puputulin ng **«Itigil agad»** ang mga request, pero maaaring singilin pa rin ito ng provider.

Pagkatapos ng kabiguan o pagkaputol, suriin muna ang orihinal na gawain sa Sentro ng Gawain. Kung maaaring subukan ulit, ang mga hindi pa natapos sa orihinal na saklaw lamang ang ipoproseso. Kung hindi matiyak ang saklaw, bumalik sa orihinal na pahina at pumili ulit. Maaaring singilin pa rin ang mga naipadalang request.

Kapag naputol ang daloy ng tugon habang nagsasalin ng mga diyalogo o teksto ng interface nang pangkatan, awtomatikong susubok muli ang app. Hanggang 3 beses susubok sa bawat kahilingan kasama ang una, at maaaring masingil nang paulit-ulit. Hihinto ang gawain kapag lumampas sa takdang oras ang paghihintay sa simula o kasunod na bahagi ng tugon.

## 7. Glosaryo

![Glosaryo](../screenshots/05-glossary.png)

Kapag naka-enable ang glosaryo, ginagamit na reference ang mga kaugnay na termino sa mga susunod na pagsasalin. Hindi binabago ng pag-edit ng termino ang mga umiiral na salin.

- **Magdagdag**　Orihinal (kinakailangan) · Salin · Pinagmulan ng teksto (Diyalogo / Mga UI String / Hindi nakatakda)
- **Paraan ng pagdagdag**　AI / Manu-mano / I-import / Pagsusuri ng pangalan
- **Maghanap**: fuzzy search sa orihinal/salin; i-click ang ulo ng column na «Orihinal», «Salin», «Paraan ng pagdagdag», o «Oras ng paggawa» upang mag-uri.
- **I-click ang salin upang i-edit**: agad na baguhin ang hindi tumpak na termino ng AI; magkakabisa agad sa susunod na pagsasalin.
- **Tanggalin**: nangangailangan ng kumpirmasyon.

Pinapanatili ang napiling hilera sa iba't ibang pahina. Para lang sa pahinang ito ang checkbox sa header; saklaw ng «Piliin lahat ng na-filter» ang lahat ng pahina.

- **Burahin ang mga napiling salin**　Mga napiling salin lang ang buburahin. Mananatili ang orihinal, pinagmulan ng teksto at paraan ng pagdagdag.
- **Tanggalin ang mga napiling entry**　Permanenteng binubura ang mga napiling entry at salin nito; hindi na ito mababawi.

## 8. Pag-export / Pag-import

May mga button na **I-export** at **I-import** sa toolbar ng Diyalogo, Mga String, Mga Pangalan, at Glosaryo; mayroon ding **Mag-import mula sa ibang proyekto** sa Diyalogo, Mga String, at Mga Pangalan.

**Pag-export**: Piliin ang ie-export na nilalaman (alinmang kombinasyon ng apat na kategorya), format, at mga column. Sine-save ang file sa `exports/<pangalan-ng-proyekto>/`, kung saan maaaring i-download o buksan ang folder mula sa dialog:

- **Excel (.xlsx)**: isang worksheet bawat kategorya, naka-bold ang header at naka-freeze ang unang hilera.
- **Word (.docx)**: isang seksiyon at isang talahanayan bawat kategorya.
- **Translation Word (.docx)**: orihinal na teksto lamang, isang entry bawat linya, walang ibang nilalaman; ipadala sa tagasalin at i-import ulit (tingnan sa ibaba).
- **Teksto (.txt)**: plain text na hinati sa seksiyon, mabubuksan sa Windows Notepad.
- **JSON (.json)**: structured data para sa pagproseso ng programa o muling pag-import.

Sa Diyalogo at Mga String, maaari ring piliin ang «Mga resulta lamang ng kasalukuyang filter».

**Pag-import**: Direktang isinusulat pabalik ang napiling file at ipinapakita ang bilang ng na-update at hindi tumugmang entry:

- **JSON** (format na ini-export ng tool): itinutugma ayon sa orihinal na teksto anuman ang pagkakasunod-sunod; ina-update ang lahat ng entry na may parehong orihinal at awtomatikong idinaragdag ang mga bagong termino.
- **Translation Word**: Pinapalitan ng tagasalin ang bawat linya at ibinabalik. **Isinusulat ito pabalik nang ayon sa posisyon ng linya, kaya kailangang eksaktong tugma ang piniling uri ng nilalaman at saklaw sa ginamit noong nag-export**; magkakamali kahit pareho ang bilang ng linya kung mali ang uri o saklaw. Ang linyang kapareho ng orihinal ay itinuturing na hindi pa naisalin at nilalaktawan. ⚠️ Maaaring magdulot ng maling tugma ang maling uri o saklaw—kumpirmahin bago mag-import.

**Mag-import mula sa ibang proyekto** (Diyalogo / Mga String / Mga Pangalan): Tatlong hakbang—pumili ng source project at uri → i-preview ang mga grupo → kumpirmahin ang pag-import:

- **Handa nang i-import**: mga entry na wala pang salin sa kasalukuyang proyekto, naka-check bilang default.
- **Salungatan**: magkaiba ang salin—ihambing isa-isa (Orihinal / Kasalukuyan / Mula sa source) at piliin ang «Gamitin ang source» o «Panatilihin ang kasalukuyan».
- **Posibleng tugma**: magkahawig ngunit may malaking pagkakaiba lampas sa variable/tag; ipinapakita ang porsiyento ng pagkakatulad, **laging manu-manong kinukumpirma**, at nakabukod bilang default.
- Awtomatikong nilalaktawan ang magkaparehong salin. Kung nagbago ang data ng proyekto pagkatapos ng preview, hihilinging mag-preview ulit bago kumpirmahin.

## 9. Mapa ng mga Sangay ng Kuwento

![Mapa ng mga Sangay ng Kuwento](../screenshots/09-story-graph.png)

> ⚠️ **Eksperimental na feature na hindi pa lubos na nabeberipika**: Nabubuo ang mapa mula sa static na pagsusuri ng script at buod ng AI. Para sa kumplikadong laro, ang mga dynamic jump (event pools, procedural navigation, atbp.) ay sinusuri lamang nang static, kaya **maaaring hindi tugma ang resulta sa totoong kuwento**—kasama ang nawawalang sangay, maling pagtutugma ng eksena, at maling pagtukoy ng wakas. Para lamang sa gabay at hindi patunay ng totoong banghay.

Sinusuri nang static ang script ng laro at inaayos ang kuwento bilang mapa kada eksena: bawat eksena ay isang card (pamagat mula sa buod ng AI, thumbnail ng eksena, mga tauhang lumilitaw, at kulay ng progreso ng pagsasalin—berde=kumpleto / dilaw=bahagya / abo=walang salin), at ang mga linya sa pagitan ng mga card ay mga pagtalon ng kuwento.

- **Buuin ang mapa ng kuwento**: static na pagsusuri + buod ng AI sa bawat eksena + pagbuo ng thumbnail; maaaring tumagal sa unang pagbuo. **Buuin ulit** = buong pagbuo ulit gamit ang AI; **Incremental update** = idagdag lang ang bagong nilalaman nang hindi pinapatakbo ulit ang AI.
- **Palawakin nang paisa-isa**: i-click ang `+` sa kanan ng card upang buksan ang susunod na sangay; **Maghanap** sa pamagat, buod, o label upang awtomatikong buksan ang pinakamaikling landas; piliin ang **Pumunta sa wakas** sa dropdown upang awtomatikong hanapin at buksan ang landas.
- **I-filter ayon sa file**; **Hindi tiyak na pagtalon** switch upang ipakita o itago ang mga dynamic jump.
- **Palitan ang thumbnail**: pumili nang manu-mano mula sa mga kandidato sa card.

**Pag-render gamit ang engine (eksperimental)**: switch sa itaas ng pahina (ibinabahagi sa Mapa ng Ugnayan ng mga Karakter).

> ⚠️ **Pinapatakbo ng feature na ito ang code ng laro**—gamitin lamang sa mapagkakatiwalaang laro. Maaaring pumalya o maging kulang ang render sa mga larong may pasadyang initialization. Malinaw ang error message (walang tahimik na fallback); i-off ang switch upang bumalik sa Pillow compositing.

## 10. Mapa ng Ugnayan ng mga Karakter

![Mapa ng Ugnayan ng mga Karakter](../screenshots/10-relations.png)

> ⚠️ **Eksperimental na feature na hindi pa lubos na nabeberipika**: Hinuhulaan ng AI ang ugnayan mula sa diyalogo at **maaaring hindi tugma sa totoong relasyon sa laro**. Para lamang sa gabay.

- **Buuin gamit ang AI**: binabasa ng AI ang diyalogo upang mahinuha ang mga ugnayan at kampo; may filter sa kampo at switch para sa magkasamang paglitaw.
- Pinapalitan ng **Bumuo ulit gamit ang AI** ang huling awtomatikong resulta; **pinapanatili ang manu-manong idinagdag na ugnayan**.
- **Magdagdag ng ugnayan** nang manu-mano; i-click ang avatar upang buksan ang card ng karakter at palitan ang sprite avatar mula sa mga kandidato.
- Ibinabahagi ang switch na **Pag-render gamit ang engine (eksperimental)** sa Mapa ng Kuwento; gamitin lamang sa mapagkakatiwalaang laro.

## 11. I-export ang Laro

Kapag natukoy ang default na pangalan para sa blangkong field, iyon lang ang isasalin. Hindi babaguhin ang pangalang itina-type ng manlalaro. Isalin ang default na pangalan at i-export muli. Sa lumang save na walang tala ng pagpili, maaari ding maisalin ang pangalang itina-type kung kapareho ito ng default.

- **ZIP sa orihinal na ayos**　Kapag matagumpay, mapapalitan ang file na kapangalan nito.
- **Pakete bawat platform**　Pumili ng kahit isang platform (PC / macOS / Android). Itatabi ang mga pakete bawat batch at platform.
- **Mga pagsusuri bago mag-export → Preview ng export**　Maaaring baguhin ng awtomatikong pagwawasto ang salin at magdulot ng singil sa modelo.

Kapag nag-e-export para sa Android, kasama sa kabuuang progreso ang mga download. Makikita sa itaas ng bar ang dami ng nailipat na data. Kung hindi alam ang kabuuang laki, ang naitalang dami lang ng na-download ang ipinapakita, nang walang porsiyento. Sa pagkopya, pagbuo ng package at pagsuri sa mga resource ng APK, makikita sa itaas ng parehong bar ang dami ng naprosesong data. Sa paglagda at pagsuri sa lagda, makikita ang lumipas na oras sa segundo.

I-extract ang buong Android ZIP at sundin ang README.txt para i-install ang APK. Sa unang pagbukas, piliin ang folder o sabay-sabay na piliin ang lahat ng .rtdata file. Ang gabay sa pag-install at mga mensahe sa app para sa pagpili ng mga bahagi ay nasa target na wika ng proyekto. Ginagamit ng tagapili ng file ng system ang wika ng device.

![I-export ang Laro](../screenshots/06-export.png)

**Ayusin ang mga salungatan sa pangalan** · May tsek → Isalin muli gamit ang AI → Kumpirmahin → I-save

Draft lang ang gagawin. Maaaring may bayad.

Ayusin nang isa-isa ang mga sirang variable o tag; kung hindi, pananatilihin ang orihinal na teksto sa export. Kapag magkasalungat ang salin sa terminong magkapareho ang pangalan, ang salin ng entry ang masusunod.

Pagsuri ng salin → Mga Pangalan / Mga String / Diyalogo → Baguhin ang salin → I-save

Orihinal: `%dHP` · Error `HP` · Baguhin ang salin `%d HP`

### Paraan ng Pagpalit ng Wika

- **Default na target na wika**　Sinisimulan ang laro sa napiling wika sa unang bukas nang walang dagdag na button.
- **Lumulutang na button**: nagpapakita ng nadadala-dalang button para sa orihinal at target na wika sa kaliwang itaas ng main menu at settings nang hindi binabago ang UI ng laro; naaalala ang posisyon.
- **Naka-embed na button**: nagdadagdag ng button sa sariling settings screen ng laro; **naka-disable ito kapag walang mahanap na mapaglalagyan sa script ng laro**.
- **Kapag may sariling menu ng pagpalit ng wika ang laro**, naka-disable pareho ang **default na target na wika** at **lumulutang na button**; suriin kung lumilipat sa bagong salin ang orihinal na menu.

Para sa mga proyektong mula sa macOS, maaaring lagyan ng tsek ang **Isama ang macOS app bundle** (naka-check bilang default) upang maging `.app` na maaaring i-double-click pagkatapos ma-extract.

### Simulan ang Pag-export

1. Punan ang mga salin ng diyalogo at string
2. Isulat ang `translate python` override block para sa pangalan ng karakter
3. Idagdag ang font mapping ayon sa «Mga Setting ng Font»
4. Idagdag ang entrada sa pagpalit ng wika ayon sa napiling paraan

Sinusuri sa pag-export ang mga error sa compilation. Maaaring tumawag sa modelo, magbago ng salin, o lumaktaw ng problemadong naka-embed na teksto ang awtomatikong pag-aayos. Kung mabigo pa rin, suriin ang kaukulang script batay sa task log.

Awtomatikong tinatanggal ang na-decompile na `.rpy` upang gamitin ng laro ang orihinal nitong bytecode; ang mga file ng salin ay kino-compile ng engine sa unang bukas. Sa mga lumang proyektong walang backup ng orihinal na bytecode, isinasama sa export package ang bytecode na muling kino-compile ng SDK (may paalala sa pahina ng export at task log).

**ZIP sa orihinal na ayos**　Makikita ang ZIP sa `exports/<pangalan-ng-proyekto>/<pangalan-ng-proyekto>-translated.zip`; i-click ang «Buksan ang folder ng export» upang pumunta roon agad.

Suriin muna ang halimbawa ng target na wika at babala sa kulang na glyph. Bahagi lang ng karakter ang nasusuri ng preview; pagkatapos mag-export, subukan din sa laro ang line break, RTL layout, ligatures, naputol na menu, at pagbalik sa orihinal.

## 12. I-update ang Bersiyon / Ayusin ang Proyekto

### I-update ang Bersiyon

I-save ang mga pagbabago, isara ang tab ng proyekto, at hanapin ang proyekto sa Mga Proyekto sa Home.

Pumili ng bagong bersiyon ng laro (folder o ZIP). Pinapanatili ang umiiral na salin, pangalan, termino, at gabay sa estilo. Awtomatikong namamana ang mga naisalin nang linya ayon sa orihinal; ang mga bago o binagong linya lang ang kailangang isalin. Awtomatikong nagba-backup bago mag-update at maaaring i-rollback.

Puwede kang mag-update gamit ang bersiyon ng parehong laro para sa ibang platform. Suriin ang pakete ng proyekto bago ito ibahagi dahil kasama pa rin ang mga inalis na teksto at salin. Awtomatikong ibinabalik ang salin kung bumalik ang orihinal sa parehong yunit ng script at layer ng wika at iisa lang ang tugma.

Pamamahala ng Proyekto → Ulat ng Update

### Pag-upgrade at Pag-rollback

Bago i-upgrade ang app, mag-export muna ng project package, isara ang background service, at kopyahin ang buong data folder. Magtabi rin ng kopya ng mga panlabas na backup ng laro. Upang bumalik sa lumang bersiyon, buksan ang kopya bago ang upgrade gamit ang lumang app at itabi nang hiwalay ang mga bagong salin.

Sa pag-install, maaaring pumili ng wika nang manu-mano; sinusundan nito ang display language ng Windows bilang default (o Ingles kung walang tugma). Pinapanatili ng upgrade ang huling pinili at ginagamit ito sa pag-uninstall. Bilang default, pinapanatili ang data kapag nag-a-uninstall sa Windows; sa interactive na uninstall, maaaring kumpirmahing burahin ang data ng app (kasama ang mga proyekto at lokal na backup), ngunit laging pinapanatili ito sa silent uninstall.

**Windows · v0.1.0–v0.5.16**　Binubura ng uninstaller ng Windows ang buong installation folder. Itabi ang data at backup sa labas ng folder na iyon.

Pagkatapos mag-upgrade, **suriin muna ang aktwal na data folder sa «Mga Path»**, pagkatapos ay suriin ang mga salin, bilang ng karakter, at kapasidad ng modelo. **Kung nawala ang mga karakter o nagkakaiba lamang sa laki/liit ng titik ang identifier ng translation layer, panatilihin pareho ang orihinal at na-upgrade na kopya ng database at ihinto muna ang bultuhang pagsusulat.**

Sa unang pagbubukas ng lumang proyekto, suriin muna ang target na wika at aktibong layer. Hindi binabago ng kumpirmasyon ang umiiral na salin. I-preview muna ang mga maaapektuhang entry bago maglipat, mag-archive, o magbalik.

### Ayusin ang Proyekto

Awtomatikong ina-update ang schema ng database kapag binubuksan ang proyekto nang hindi kailangan ang orihinal na laro. Hindi kailangan ng pag-aayos ang karaniwang upgrade ng app. Para sa mga proyektong ginawa bago ang v0.5.12 o walang nakatalang bersiyon, maaaring magpakita ng paalala sa Pangkalahatang-ideya. Kung hindi mahanap ang orihinal na laro, magpatuloy sa pagsasalin, mag-export muna ng project package bilang backup, at mag-export ng laro para subukan. Kung may problema sa pagtakbo ng na-export na laro, gamitin ang nakaugnay na backup o hanapin ang orihinal na laro na pareho ang bersiyon bago ayusin.

Maaari ring i-click ang «Ayusin ang proyekto» sa Pamamahala ng Proyekto o Pangkalahatang-ideya at piliin ang **orihinal na folder ng laro o ZIP** (huwag gamitin ang larong na-export ng tool na ito). Pareho ang ginagamit na mekanismo ng backup, pagmamana, at rollback sa pag-update ng bersiyon.

## 13. Mga Setting ng Prompt

Itinatakda ng wika ng app kung aling hanay ng prompt ang ginagamit. Maaari mong i-preview ang template ng ibang wika, kopyahin sa draft, mag-import/mag-export ng iisang template, at tingnan ang history ayon sa wika. Suriin ang wika ng pag-edit at saklaw ng proyekto bago mag-save. Ibinabahagi ang mga patakaran ng target na wika sa lahat ng wika ng interface; hindi awtomatikong isinasalin o binubura ng pagpalit ng wika ang mga pasadyang template.

Ipinapasok ng `[[target_language]]` ang target na wika ng proyekto at ng `[[target_language_rules]]` ang mga patakaran nito. Sa kategoryang «Mga Patakaran ng Wika», maaaring maghanap, mag-edit, maghambing, o magbalik ng default para sa isang wika. Ang pagpalit ng wika ng offline na preview ay nakakaapekto lang sa halimbawa.

Kapag unang ginamit ang lumang pasadyang template na kulang sa target variable, hihinto muna ang app at ililista ang kulang. Maaari kang mag-edit, gumamit ng kopya ng built-in na template para sa proyektong ito, kumpirmahing patuloy na gamitin, o kanselahin. Kapag piniling patuloy na gamitin, hindi awtomatikong idaragdag ang kulang na variable. Patakbuhin ulit ang aksiyon pagkatapos mag-save.

Binabasa ng mga nakaiskedyul na gawain ang patakaran mula sa sarili nitong proyekto. Kapag may hindi pa nakumpirmang template, hindi magpapadala ng request sa modelo; buksan ang proyekto at patakbuhin nang manu-mano upang kumpirmahin ang template.

- **Mga template ng gawain**: direktang mae-edit. Ilagay muna ang nakapirming tagubilin at format ng output, at sa dulo ang reference at orihinal na teksto.
- **Mga template ng protocol**: i-click muna ang «I-unlock ang advanced na pag-edit». Ayusin ang kulang na variable o nakapirming marker bago i-save.
- **Mga read-only na patakaran**: kabilang ang batch translation tool, review tool, proteksiyon sa marker ng pangalan, at connection test. Hindi ito maaaring patungan sa import at hindi naaapektuhan ng Ibalik sa default.

I-click ang «I-preview ang request» upang makita ang mensahe at tool gamit ang halimbawang data (lokal, walang ipinapadalang teksto ng laro o request sa modelo). Tinataya ang haba ng input at common prefix gamit ang dalawang halimbawa; tingnan ang Mga Istatistika ng Paggamit at bill ng provider para sa aktwal na cache hit at gastos.

Pinapanatili ng bawat template ang huling 10 pinalitang pasadyang bersiyon sa global at sa kasalukuyang proyekto. Dalawa ang saklaw ng pag-save:

- **Global (lahat ng proyekto)**: nalalapat sa lahat ng proyekto.
- **Proyektong ito**: nalalapat lang sa kasalukuyang proyekto at pinapalitan ang global na setting.

### Mga Nakapirming Marker

Maaaring makaapekto ang pagbabago ng protocol sa pag-parse at cache. Panatilihin ang mga kinakailangang variable at nakapirming marker bago mag-save.

- `[[x]]` **Purong injection**: inilalagay nang eksakto ang halaga ng x. Kung walang laman, mananatiling blangko.
- `[[?x]]` Opsyonal na talata. Kung walang laman, mawawala ang buong talata at isang blangkong linya.
- `#` Linyang komento: awtomatikong tinatanggal bago ipadala sa AI.

Gamitin ang mga karaniwang line break sa template; hindi kasama ang mga tag sa pag-format. I-click ang mga button ng placeholder sa ibaba upang mai-insert ang tag sa cursor. Kapag tinanggal ang placeholder, hindi na maisasama ang kaugnay na nilalaman; tingnan ang babala ng draft validation.

## 14. Mga Log ng App

Home → Mga Setting → Mga Log ng App

Sa «Mga Log ng App», maaaring maghanap sa mga nakaimbak na log at mag-filter ayon sa level at module. I-click ang event sa timeline o listahan upang makita ang detalye. I-on ang «Sundan ang pinakabagong log» para sa awtomatikong pag-refresh.

Araw-araw na sine-save ang mga log ng app sa device na ito. 30 araw itong pinapanatili bilang default at maaaring baguhin sa mga setting ng log.

Permanenteng binubura ng pagpapaikli ng panahon ang mga nag-expire na log at hindi na ito mababawi.

Sa «Mga Setting ng Log», tingnan ang folder ng log, mag-export ng redacted diagnostics package, o pansamantalang i-enable ang detalyadong log (mag-o-off kapag na-restart ang serbisyo). Hindi naaapektuhan ng switch na ito ang mga record ng tawag sa modelo.

Suportado ng timeline ng app log at request log ang pag-zoom gamit ang scroll wheel, pag-pan gamit ang drag, at pag-scroll kapag hawak ang Shift. Piliin ang event gamit ang mga arrow key at i-click ang «Locate» upang bumalik sa napiling item.

## 15. Mga Nakaiskedyul na Gawain

Patakbuhin nang awtomatiko ang mga gawain sa nakatakdang oras (hal. sa mababang presyong oras ng API). Pumunta sa «Home → Daloy → Mga Iskedyul» upang gumawa, pumili ng parehong parameter tulad ng direktang pagtakbo, at tukuyin ang **target na proyekto**.

Kapag pinalitan ang pangalan ng proyekto, gagamitin ng mga iskedyul nito ang bagong pangalan at pansamantalang hihinto ang mga ito. Puwede mong muling paganahin ang mga ito pagkatapos suriin. Kapag binura ang proyekto, mawawalan ng bisa ang mga iskedyul nito. Hindi ito mamanahin ng bagong proyektong may parehong pangalan.

- **Countdown**: magtakda ng pagkaantala sa minuto, oras, o araw; tatakbo nang isang beses at awtomatikong mag-o-off.
- **Nakatakdang oras**: isang beses sa itinakdang oras, o **araw-araw**.
- **Time window**: awtomatikong tatakbo sa loob ng HH:MM–HH:MM araw-araw (suportado ang pagtawid sa hatinggabi gaya ng 23:00–05:00). **Awtomatikong kakanselahin ang tumatakbong gawain kapag natapos ang time window** (tatapusin lamang ang kasalukuyang batch).

- **Nilalaktawan** ang mga napalampas na oras/window (hal. nakapatay ang computer o hindi tumatakbo ang serbisyo).
- Pumapasok sa Sentro ng Gawain ang mga sinimulang gawain para sa progreso, kabiguan, at kumpirmasyon. Kapag kailangan ng kumpirmasyon sa pag-extract ng naka-embed na teksto, maghihintay ang gawain sa Sentro ng Gawain.
- Maaari kang mag-iskedyul ng 15 uri ng gawain. Lokal na mga tuntunin lang ang ginagamit ng awtomatikong pag-scan ng naka-embed na teksto. Hindi ito tumatawag sa modelo o humihingi ng kumpirmasyon. Ang backup lang ng orihinal na laro na nakaugnay na sa target na proyekto ang sinusuri.
- Mga sinusuportahang uri: bultuhang pagsasalin ng diyalogo/UI, pagsasalin ng mga pangalan at pagsusuri ng mga tauhan nang hiwalay o magkasama, export ng laro, pag-extract ng naka-embed na teksto, pagbuo ulit ng pinagmulan ng UI text, mapa ng kuwento/ugnayan, export ng project package, at muling pagsubok ng nabigong entry.

Binabasa ng nakaiskedyul na gawain ang patakaran mula sa sarili nitong proyekto; kung may hindi nakumpirmang template, hindi ito magpapadala ng request sa modelo.

## 16. MCP Access

![MCP Access](../screenshots/12-mcp.png)

I-enable sa «Mga Setting → MCP Access» sa kaliwa. Halimbawa ng endpoint:

```
http://127.0.0.1:7861/mcp/
```

Itinatakda ng environment variable na `PORT` ang gustong lokal na port (default na 7861). Ginagamit ng MCP ang aktwal na port ng lokal na serbisyo. Kapag nagbago ang address, kopyahin ang bagong MCP URL mula sa mga setting sa isang click at i-update ito sa mga panlabas na client.

Pangkalahatang MCP client: piliin ang Streamable HTTP bilang transport at ilagay ang kasalukuyang URL mula sa mga setting; kung may itinakdang token, idagdag ang header na `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Saklaw ng Tool

Nagbibigay ang default na «Pili» (curated) ng mga high-level workflow tool. Maaari ring tawagin ng «Lahat» (full) ang mga tool na nabuo mula sa API.

Muling ikonekta ang client pagkatapos palitan ang saklaw upang ma-refresh ang listahan ng tool.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Daloy ng Matagal na Gawain

1. Tawagin ang `start_*` tool → magbabalik ng `{job_id}`;
2. Tawagin ang `wait_job(job_id)` upang maghintay (default na hanggang 60 segundo, maaaring ipagpatuloy);
3. Kung bumalik ng `waiting_input` (hal. kumpirmasyon ng kasamang salin o pagsusuri ng naka-embed na teksto), buuin ang sagot ayon sa `question.type`, tawagin ang `answer_job`, at ipagpatuloy ang `wait_job`;
4. `succeeded` → `result` → `path` / `download_url`.

### Mapanganib na Aksiyon at Seguridad

- Nangangailangan ng malinaw na `confirm=true` ang pagtanggal ng proyekto, pag-overwrite sa pag-import, at iba pang mapanganib na aksiyon; kung wala, tatanggihan ng tool at ipapaliwanag ang epekto.
- Sa device na ito lang (localhost) nakikinig ang MCP endpoint; **ang opsyonal na token ay sumusuri lamang sa `/mcp` at hindi humaharang sa `/api`** (direkta pa ring makaka-access sa API ang WebUI at ibang lokal na proseso, tulad kapag naka-disable ang MCP).
- Kapag may itinakdang token, magbabalik ng `401` ang request na walang tamang Bearer token; laging tinatanggihan ang mga request na may browser `Origin` (bilang proteksiyon laban sa malisyosong web page).

## 17. Mga Font ng App

Walang kasamang font ang app. Magdagdag ng mga font na sumusuporta sa mga karakter ng salin at pinapayagang ipamahagi.

- Ipinapakita ng listahan ang pangalan, format, laki at lokasyon ng lahat ng font sa app. Sa ilalim ng bawat font ng system, sample text sa kasalukuyang wika ng interface ng app ang gamit sa preview.
- **Magdagdag ng font**: pumili ng `.ttf`, `.otf`, o `.ttc` file (maaaring marami nang sabay-sabay). Sine-save ang mga ito sa folder na `fonts` sa data folder.
- **Tanggalin**: maaaring burahin ang mga font sa data folder; kung ginagamit ito ng proyekto, ililista muna bago kumpirmahin. Hindi maaaring tanggalin ang mga font sa folder ng app.
- Para sa mga font na hindi direktang maipakita ng browser, kasama ang `.ttc`, susubuking gumamit ng preview na larawan mula sa engine. Hindi garantisadong makikita ang lahat ng glyph. Magagamit pa rin ang mga ito bilang kapalit sa pag-export.

Kailangan ng kahit isang font sa app kapag nag-e-export ng laro; kung wala, ihihinto ang export at magpapakita ng abiso.

## 18. Mga Setting ng Font

Ipinapakita ng configuration ng font sa proyekto at ng preview sa export kapag may file ng font ang parehong target na wika at wika ng interface, isang beses lang kung magkapareho. Kung alam ang orihinal na wika ng laro at iba ito sa dalawang wika, may halimbawa rin sa wikang iyon sa mga setting ng font ng proyekto. Bahagi lang ng karakter ang ipinapakita ng preview. Suriin muna ang mga halimbawa at babala sa kulang na glyph. Pagkatapos mag-export, suriin sa laro ang line break, RTL layout, ligatures, naputol na menu, at pagbalik sa orihinal.

Piliin dito ang ipapalit sa bawat font ng laro kapag nag-export. Sine-save ito sa proyekto; mag-export ulit upang magkabisa ang mga pagbabago.

- **Default na kapalit na font**: papalitan nito ang bawat natukoy na font kapag nag-export.
- **Mga natukoy na font**: mula sa tatlong pinagmulan—built-in na font ng engine, mga file ng font sa folder ng laro, at mga font sa archive ng laro. Ipapakita ng bawat hilera ang preview ng orihinal na font, ang napiling kapalit, at preview ng kapalit.
- Maaaring pumili ng tatlong paraan para sa bawat font.
- **Sundin ang default na font**: palitan gamit ang default na kapalit na font sa itaas.
- **Huwag palitan**: panatilihin ang orihinal na font ng laro; angkop ito sa mga larong may kailangang glyph na nasa orihinal nang font.
- **Pumili ng font**: palitan gamit ang ibang font sa app.
- Kapag hindi tugma ang paraan ng pag-refer ng script sa pangalan ng file (halimbawa, magkaibang case o leading slash), tama pa rin ang replacement sa export.

Kung walang font file na maaaring i-preview, diretsahang sasabihin ito ng pahina. Para sa mga font na hindi direktang ma-parse ng browser, kasama ang `.ttc`, susubuking gumamit ng preview na larawan mula sa engine, nang walang garantiya para sa lahat ng glyph. Hindi maapektuhan ang pagpapalit ng font.

## 19. Mga Istatistika ng Paggamit

Home → Mga Setting → Mga Istatistika ng Paggamit

Pinapanatili ng awtomatikong pag-refresh ang pahina, ayos at posisyon ng pag-scroll. Ipinapakita sa ulat ang mga natukoy na kulang na presyo at bilang ng mga kahilingang apektado ng bawat isa.

Pumili ng petsa ng simula at wakas at mag-filter ayon sa proyekto, provider, modelo, gawain, o status. Tingnan ang trend ayon sa oras, araw, buwan, o taon.

Sinasaklaw ng timeline sa «Mga Log ng Request» ang lahat ng nakaimbak na tala na tumutugma sa filter. I-click ang timeline o hilera upang suriin ang request, response, paggamit, at tagal.

Naka-save sa lokal na `app.db` ang mga tala ng tawag sa modelo. **Maaaring maglaman ng teksto ng laro at salin ang huling ~500 detalye ng request; mag-ingat sa pagbabahagi.** Binubura ng «I-clear ang mga detalye» ang lahat ng request at response pero pinapanatili ang buod ng paggamit.

Hinahati ang input sa karaniwang input, cache read, at cache write. Ang hindi matukoy ay ipinapakita bilang hindi nahating input; ang hindi iniulat na sukatan ay ipinapakita bilang hindi alam (hindi zero).

Sa «I-configure ang presyo», pumili ng currency at ilagay ang **apat na presyo bawat milyong Token** (karaniwang input, output, cache read, at cache write). **Ang blangko ay nangangahulugang hindi alam; ang zero ay nangangahulugang libre ang partikular na singil na iyon (hindi libre ang buong serbisyo).** Hiwalay na binubuod ang magkaibang currency.

Kapag naka-on ang time-of-use pricing, maaaring pumili ng lokal na oras ng request o fixed UTC offset. Hindi maaaring magpatong-patong ang mga time slot; ginagamit ang default na presyo sa mga hindi sakop na oras.

Bilang default, **sa mga request lamang na ipinadala pagkatapos mag-save nalalapat ang bagong presyo**. Kapag pinili at kinumpirma ang «Palitan ang mga dating gastos», muling kinakalkula lamang ang mga talang eksaktong matutuos sa ilalim ng kasalukuyang setting, endpoint, at modelo; pinapanatili ang orihinal na halaga para sa iba at pinapanatili ang orihinal na tala ng pagpepresyo.

Kapag nagpalit ng provider o API URL, itakda ulit ang presyo.

**Home → Mga Setting → Mga Istatistika ng Paggamit → Mga quota at badyet · Lokal na access lang**

- **Pinagsasaluhang limitasyon sa sabay-sabay na kahilingan · RPM · TPM** Iisa ang limitasyon para sa lahat ng proyekto. RPM ang bilang ng kahilingan at TPM ang bilang ng token kada minuto. Ang 0 ay walang limitasyon.
- **Limitasyon sa gastos bawat araw** Paalala lang ang babala sa badyet. Hinaharang ng mahigpit na badyet ang kahilingan kung kulang ang balanse, walang presyo, o hindi beripikado ang pinakamataas na singil. Itakda ang pang-araw-araw na limitasyon ayon sa currency at UTC offset. Bago ang bawat pagsubok, pati pag-ulit, inilalaan ng mahigpit na badyet ang pinakamataas na singil sa input at output. Hinaharang din nito ang kahilingan kung hindi sakop ang currency o di alam ang balanse.
- **Pinakamataas na masisingil na input bawat modelo (Token)** Ilagay ang limitasyon bawat kahilingan na kinumpirma ng provider, kasama ang mga mensahe, tool at cache.
- **Kailangang beripikahin → Beripikahin ang gastos** Sundin ang bill ng provider. Huwag ilagay ang 0 kung di alam ang gastos. Huwag ilagay ang mga key o nilalaman ng mensahe. Kapag lumampas sa reserba, beripikahin ang gastos sa “Nasingil na” bago magpadala ulit.

> Pagkatapos mag-upgrade mula sa v0.5.16, maaari pa ring tingnan ang mga lumang detalye ng request pero hindi ito idaragdag sa buod ng paggamit. Tingnan ang bill ng provider para sa pag-check ng dating gastos.

## 20. Mga Kagustuhan

**Mga Kagustuhan → Serbisyo sa LAN** · Naka-off bilang default. Kumonekta sa HTTPS kapag naka-on. I-on lang sa pinagkakatiwalaang network. Maaaring mag-edit ng proyekto, magpatakbo ng gawain at gumamit ng mga bayad na modelo ang naka-sign in.

Bilang default, port 7861 ang unang sinusubukan ng lokal na serbisyo at 7862 naman ang sa LAN. Kung ginagamit na o nakalaan sa system ang gustong port, awtomatikong pipili ang serbisyo ng libreng port at ipapakita ang gustong address at ang aktwal na ginagamit. Hindi magbabago ang mga setting. Sa susunod na pagsisimula ng serbisyo, susubukan muna nitong muli ang orihinal na port. Tingnan ang kasalukuyang HTTPS address sa mga setting ng serbisyo sa LAN.

Kung hindi na gumagana ang dating address pagkatapos mong lumipat ng network, tiyaking tama ang iminungkahing lokal na IPv4 address ng computer, saka i-click ang “Ilapat”. Mananatili ang kasalukuyang password kung iiwan mong blangko ang field ng password.

- Payagan ang access sa LAN → LAN IPv4 → Port (7862) → Password (Hindi bababa sa 12 character) → Ilapat
- `https://192.168.1.10:7862` · Username `rt` · Ihambing ang SHA-256 fingerprint ng self-signed na certificate bago mag-sign in.
- Pinapamahalaan ng mga environment variable · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Hindi bababa sa 12 character)
- **Pumili ng file** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Path → Direktang basahin nang walang upload. Piliin nang sabay ang pangunahing package at mga bahagi nito.
  - LAN → HTTPS

Sinusundan ng wika ng app ang wika ng system bilang default. Maaari itong palitan sa Mga Kagustuhan (para sa UI, kumpletong prompt, at mga bagong pagsusuri). Sinusundan din nito ang default na target ng bagong proyekto. Pinapanatili ng mga umiiral na proyekto ang kanilang nakapirming target. Hindi binabago ng pagpalit ng wika ang mga salin ng laro, lumang pagsusuri, o tumatakbong gawain. Gagamitin ng susunod na nakaiskedyul na gawain ang kasalukuyang wika ng app.

Awtomatikong sine-save ang mga kagustuhan. Kung nabigo, i-click ang «Subukan ulit i-save». Kailangan pa rin ng hiwalay na kumpirmasyon ang paglipat ng data folder. Sa Mga Kagustuhan, makikita ang impormasyon tungkol sa app at puwedeng maghanap ng mga update.

Para sa mga umiiral na gumagamit na nag-upgrade sa isang system na hindi Chinese, suriin muna ang wika ng app. Nanatili sa Simplified Chinese ang mga lumang custom na template ng Simplified Chinese; kung gusto mong magpatuloy, bumalik sa Simplified Chinese o kopyahin ang mga ito sa draft ng kasalukuyang wika sa Mga Setting ng Prompt at suriin bago i-save.

Pagkatapos mag-upgrade, maaaring piliin ang «Panatilihin ang kasalukuyang setting» o «Buksan ang setup wizard». Hindi io-on ng pagpapanatili ng setting ang awtomatikong backup ng orihinal na laro.

Baguhin ang bilang ng araw ng pagpapanatili ng log sa «Mga Log ng App → Mga Setting ng Log».

## 21. Wika ng Proyekto

Sa unang pagbubukas ng lumang proyekto, suriin muna ang target na wika at aktibong layer. Hindi binabago ng kumpirmasyon ang umiiral na salin. I-preview muna ang mga maaapektuhang entry bago maglipat, mag-archive, o magbalik.

Hindi binabago ng pagwawasto ng natukoy na orihinal na wika ang target na wika ng pagsasalin. Pinapanatili ng pag-update, pag-aayos, at pag-import ng project package ang orihinal na target. Para sa pag-import mula sa ibang proyekto, kailangang pareho ang target na wika (hindi maaaring direktang mag-import sa pagitan ng Simplified at Traditional Chinese).

### Mode ng Orihinal na Wika

Awtomatikong pagtukoy → Manu-manong itinakda / Hindi matukoy (konserbatibo)

Ina-update lamang ng muling pagtukoy ang offline na resulta at ebidensiya; pinapanatili ang mga naka-lock na wika at manu-manong override. I-preview ang mga epekto bago baguhin ang mode o wika.

Mas mataas ang priyoridad ng setting ng iisang linya kaysa sa override ng file/eksena, bago ang setting ng proyekto o lokal na awtomatikong pagtukoy.

### Aktibong Layer ng Pagsulat

Case-sensitive ang aktibong layer. Maaaring suriin at ilipat ang mga read-only na lumang layer, at i-preview ang pag-archive o pagbabalik ng mga hindi aktibong layer.

- Pinupunan lamang ang mga wala pang salin sa aktibong layer at hindi pinapalitan ang umiiral na salin o manu-manong link.
- Inililipat lamang ng pag-archive ang mga nakumpirmang lumang hilera sa labas ng pangunahing talahanayan nang may buong snapshot para maibalik.
- Eksaktong ibinabalik ng pag-restore mula sa snapshot ang orihinal na ID, template, salin, manu-manong kumpirmasyon, at mga reference nang hindi pinapalitan ang mas bagong data.

## 22. Pangkalahatang-ideya ng Proyekto

Buksan ang Sentro ng Gawain mula sa sidebar ng Home. Sa proyekto, buksan ang Sentro ng Gawain mula sa itaas na bar. Wala ito sa sidebar ng proyekto. Sa tab bar, palitan ang tema, at sa Mga Kagustuhan, tingnan ang bersyon at maghanap ng mga update.

Pagsusuri bago magsalin → Pagsusuri ng Link ng Pangalan / Pagsusuri ng Naka-embed na Teksto

Suriin muna ang mga pangalan, termino, at gabay sa estilo bago magsalin nang bultuhan ng UI at diyalogo. Bago mag-export, suriin ang font, variable, at tag. Pagkatapos i-extract ang na-export na laro, subukan sa aktuwal na laro ang menu, save files, at mga sangay ng kuwento.

### Sentro ng Gawain

Sa proyekto, may status bar at drawer ng mga gawain. Tuloy ang mga gawain sa background kapag bumalik ka sa Home o isinara mo ang tab ng proyekto.

Kung matitiyak kung saang proyekto kabilang ang isang lumang gawain, makikita ito sa proyektong iyon sa read-only na mode. Kung hindi ito matiyak, makikita ang tala sa Sentro ng Gawain sa Home.

Sa mga hakbang na nasusukat, makikita sa itaas ng pangkalahatang progress bar ang natapos at ang kabuuan, gaya ng `12/30` o `80/200 MiB`.

Makikita sa log sa ilalim ng progress bar ang oras ng bawat yugto, batch at resulta. Tinatanggihan ang mga bagong gawain at karaniwang pag-edit na sumasalungat sa kasalukuyang gawain. Habang nagsasalin ang modelo, puwede mong manu-manong i-save ang mga salin. Hinaharang ang mga pagkilos na makakabura ng data, gaya ng sabay-sabay na pagbura sa mga kaugnay na salin. Subukan muli kapag natapos na ang kasalukuyang gawain.

Kahit isara ang browser, magpapatuloy ang mga gawain hangga't tumatakbo ang background service. Buksan ulit ang interface upang makita ang progreso. Ihihinto ng pagsasara sa serbisyo ang gawain.

Pagkatapos ng kabiguan o pagkaputol, suriin muna ang orihinal na gawain sa Sentro ng Gawain. Kung maaaring subukan ulit, ang mga hindi pa natapos sa orihinal na saklaw lamang ang ipoproseso. Kung hindi matiyak ang saklaw, bumalik sa orihinal na pahina at pumili ulit. Maaaring singilin pa rin ang mga naipadalang request.

### Mga Istatistika ng Paggamit

Naka-save sa lokal na `app.db` ang mga tala ng tawag sa modelo. Maaaring maglaman ng teksto ng laro at salin ang huling ~500 detalye ng request; mag-ingat sa pagbabahagi. Binubura ng «I-clear ang mga detalye» ang lahat ng request at response pero pinapanatili ang buod ng paggamit.

### Mga Madalas Itanong

- **Walang laman ang listahan ng proyekto pagkatapos mag-upgrade.**　Suriin muna sa «Mga Path» ang aktwal na data folder at external drive. Panatilihin pareho ang luma at bagong folder at tiyakin ang lokasyon ng lumang proyekto bago maglipat. Huwag patungan ng walang lamang folder ang orihinal na data.
- **May salin, pero orihinal na teksto ang lumalabas pagkatapos mag-export.**　Sa «Wika ng Proyekto», ihambing ang aktibong layer at ang identifier ng wika sa script (pansinin ang laki/liit ng titik), pagkatapos ay suriin ang mga hindi natukoy na entry at babala sa variable/tag. Mag-backup muna at i-preview ang maaapektuhang entry upang maiwasan ang dobleng bayad sa pagsasalin.
- **Walang button na «Subukan ulit» ang lumang gawain.**　Kapag nawawala ang saklaw ng orihinal na gawain, nagbago na ang nilalaman ng proyekto, o wala nang natitirang kulang, suriin muna ang mga na-save na resulta, pagkatapos ay bumalik sa orihinal na pahina at piliin ang mga entry na kailangan pang isalin.
