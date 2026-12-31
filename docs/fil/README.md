<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logo ng Tool sa Pagsasalin ng Larong Ren'Py">

# Tool sa Pagsasalin ng Larong Ren'Py

**Kumpletong AI workspace para sa pagsasalin ng mga visual novel**
<br>
<sub>Mula sa pag-import at awtomatikong pag-unpack, masusing pagsasalin gamit ang mga profile ng tauhan, at maayos na paglilipat ng salin sa bagong bersyon, hanggang sa awtomatikong pagkumpuni ng compilation at pagbuo ng package sa isang click</sub>

<br>

[![Pinakabagong bersyon](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Pinakabagong%20bersyon)](https://github.com/yschdxm/renpy-translator/releases)
[![Kabuuang bilang ng download](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Kabuuang%20bilang%20ng%20download)](https://github.com/yschdxm/renpy-translator/releases)
[![Mga sinusuportahang platform](https://img.shields.io/badge/Mga%20sinusuportahang%20platform-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py engine](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Suportahan%20ang%20development-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Mga problemang tinutugunan](#bakit-kailangan-ito) · [Pangunahing kakayahan](#buod-ng-pangunahing-kakayahan) · [Proseso ng pagsasalin](#kumpletuhin-ang-pagsasalin-sa-limang-hakbang) · [Mabilisang pag-download](#mabilisang-pagsisimula) · [Kumpletong gabay sa paggamit](guide.md) · [Development at arkitektura](#development-at-teknikal-na-arkitektura) · [Suportahan ang development](#-suportahan-ang-development)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Panimulang animasyon na nagpapakita sa Tool sa Pagsasalin ng Larong Ren'Py" width="100%">
</picture>

</div>

**Pag-import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Pag-export**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Eksperimental)

I-extract ang buong Android ZIP at sundin ang README.txt para i-install ang APK. Sa unang pagbukas, piliin ang folder o sabay-sabay na piliin ang lahat ng .rtdata file. Ang gabay sa pag-install at mga mensahe sa app para sa pagpili ng mga bahagi ay nasa target na wika ng proyekto. Ginagamit ng tagapili ng file ng system ang wika ng device.

- **ZIP sa orihinal na ayos**　Kapag matagumpay, mapapalitan ang file na kapangalan nito.
- **Pakete bawat platform**　Itatabi ang mga pakete bawat batch at platform.

<br>

## Bakit kailangan ito

Sa tradisyonal na pagsasalin ng visual novel na Ren'Py, karaniwang nauubos ang 80% ng pagsisikap sa **mga error sa pag-unpack, salin ng makina na sumisira sa karanasan, pag-uulit ng trabaho kapag may update, at pag-crash pagkatapos mag-export**. Muling idinisenyo ang tool na ito upang tugunan ang mga aktuwal na problema sa buong proseso ng pagsasalin.

| Mga sakit ng ulo sa tradisyonal na pagsasalin ng Ren'Py | Solusyon ng Tool sa Pagsasalin ng Larong Ren'Py |
| :--- | :--- |
| **Mga problema sa pag-unpack at pag-set up**<br>Naka-package na `.rpa`, `.rpyc` na walang source code, at hindi tugmang bersyon ng Ren'Py 7.x / 8.x SDK | **Gumawa ng proyekto sa isang click mula sa folder o sa pag-drag ng zip**. Awtomatikong tinutukoy ang bersyon ng engine, inuuna ang pag-download ng tugmang SDK, at awtomatikong nag-a-unpack at nagde-decompile para magamit agad. |
| **Putol-putol ang karanasan dahil sa salin ng makina**<br>Pabago-bagong salin ng pangalan, hindi pare-parehong terminolohiya, at magkakatulad na pananalita ng lahat ng tauhan | **Masusing pagsasalin ng AI na gumagamit ng konteksto**. Sa isang tawag, tinutukoy kapwa ang salin ng mga pangalan at ang personalidad at nakagawiang pananalita ng mga tauhan. Awtomatikong nadaragdagan ang glosaryo at isinisingit ang eksaktong kailangang konteksto sa bawat batch para makatipid sa Token. |
| **Naiiwang walang salin ang ilan at nagka-crash ang engine sa pag-export**<br>Hindi nasasalin ang mga button na hindi binalot sa `_()` sa source code, nagdudulot ng error ang hindi na-escape na `%`, at lumilitaw na kahon ang mga letra dahil sa hard-coded na font para sa Ingles. | **Pag-scan ng nakapaloob na teksto, awtomatikong pagkumpuni ng compilation at pagbuo ng package**. Lokal na sini-scan ang nakapaloob na teksto sa source at puwedeng ipasuri sa AI. Awtomatikong ine-escape ang hindi protektadong `%` at pinapalitan ang font ng salin. Sa pag-export, ginagamit ang SDK upang mag-validate at subukang awtomatikong ayusin ang mga error sa compilation. |
| **Isang update ng laro, sayang na ang lahat ng salin**<br>Kapag naglabas ang may-akda ng bagong bersyon, mahirap ilipat at itugma ang libo-libong dati nang naisaling linya. | **Direktang mag-upgrade sa isang click gamit ang “I-update ang bersyon”**. Namamana ang mga salin ayon sa eksaktong tugma ng orihinal na teksto. Para sa bahagyang binagong linya, gumagamit ng malapit na tugma upang paunang punan ang salin at gumawa ng listahang susuriin. Awtomatikong ibinabalik ang lumang bersyon kapag pumalya o kinansela ang upgrade. |
| **Nakakapagod ang pagsasalin ng libo-libong linya at napuputol kapag isinara ang window**<br>Napapatigil ang gawain kapag isinara ang interface, walang magbabantay sa diskuwentong kalahating presyo ng API sa hatinggabi, at mahirap ipagawa ito sa isang AI assistant. | **Tatlong interface na laging magagamit, mga iskedyul at direktang koneksyon sa MCP**. Independiyente ang system tray, desktop at WebUI sa serbisyong tumatakbo sa background. Maaaring mag-iskedyul ng mga batch na tatawid sa hatinggabi at kumonekta sa Claude Code / Cursor upang sila mismo ang direktang magpatakbo. |

---

## Buod ng pangunahing kakayahan

Sa paggawa ng proyekto, makapipili sa 41 target na wika, kabilang ang Simplified at Traditional Chinese. Iisa ang nakatakdang target sa bawat proyekto. Para sa iisang laro, maaaring gumawa ng magkakahiwalay na salin mula sa backup ng orihinal. Maaaring sundin ng interface ang wika ng system o manu-manong palitan ito. Nilo-load ng mga prompt ang mga patakarang naaayon sa wika ng interface at target ng proyekto. Sa unang paggamit ng lumang pasadyang template, maaari itong suriin at panatilihin.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Limang pangunahing kakayahan sa isang tingin" width="100%">
  </picture>
</div>

<br>

### Mapa ng mga sangay ng kuwento at ugnayan ng mga tauhan (eksperimental)

Bukod sa pangunahing proseso ng pagsasalin at pag-export, may dalawang pantulong na visualization para sa malalaking visual novel.

- **Mapa ng mga sangay ng kuwento**. Gumagamit ng static na pagsusuri ng script ng laro, kasama ang mga opsyon sa menu, jump, call at static na pagtukoy sa mga dinamikong jump. Gumagawa ang AI ng buod ng bawat eksena. May thumbnail ang bawat scene card at kulay para sa progreso ng pagsasalin (`berde=kumpleto` / `dilaw=bahagya` / `abo=walang salin`). Puwedeng lumipat sa wakas, awtomatikong buksan ang path ng tugma sa paghahanap, mag-filter ayon sa file at magsagawa ng incremental na update.
- **Mapa ng ugnayan ng mga tauhan**. Binabasa ng AI ang buong diyalogo upang mahinuha ang mga kampo at network ng ugnayan. Puwedeng mag-filter ayon sa kampo, ipakita o itago ang mga koneksyong nagpapakitang magkasamang lumabas ang mga tauhan, at manu-manong magdagdag, mag-alis o mag-edit. Nananatili ang mga manu-manong ugnayan kapag muling kinalkula ng AI. Makikita sa card ng tauhan ang larawang mula sa sprite at listahan ng mga ugnayan.
- **Pag-render gamit ang engine (eksperimental)**. Bilang default, binubuo ng Pillow ang mga thumbnail at sprite. Kapag in-enable ito, tatakbo ang code ng laro, kaya gamitin lamang sa mapagkakatiwalaang laro. Muling pinapatakbo at nire-render ng programa ang laro sa sandbox gamit ang sarili nitong Ren'Py engine, na sumusuporta sa aktuwal na ATL animation, mga layeredimage sprite at CG.

> [!WARNING]
> **Tungkol sa mga eksperimental na feature**. Nabubuo ang mapa ng kuwento mula sa static na pagsusuri ng script at mga buod ng AI, at hinuhula ng AI mula sa diyalogo ang mapa ng relasyon. **Hindi pa lubos na nabeberipika ang mga ito at walang katiyakang ganap silang tugma sa aktuwal na kuwento o ugnayan sa laro**. Gabay lamang ang mga ito at hindi nakaaapekto sa pangunahing proseso ng pagsasalin at pag-export.
> Lalong eksperimental ang pag-render gamit ang engine. Sa mga larong may lubos na pasadyang initialization, maaaring pumalya o maging kulang ang render. May malinaw na mensahe kapag pumalya at walang tahimik na pagbabalik sa ibang mode. Maaaring i-off ang opsyon anumang oras upang bumalik sa pagbuo ng larawan gamit ang Pillow.

<details>
<summary><b>📋 Buksan ang buong listahan ng mga feature (pamamahala ng proyekto / pagpino ng salin / mga modelong AI / diagnostics ng gawain)</b></summary>

<br>

- **Pamamahala ng proyekto**
  - Sa Mga Proyekto sa Home, puwede kang magbukas ng ilang proyekto nang sabay-sabay at magtrabaho sa magkakahiwalay na tab. Para makita nang magkatabi ang dalawang proyekto, i-drag ang isang tab palabas ng window.
  - Ginagamit ng mga proyekto ang pandaigdigang modelo bilang default. Pumili ng ibang configuration sa “Mode ng Pagsasalin” ng proyekto. Kung buburahin mo ito, pumili muna ng kapalit bago magpadala ng mga bagong kahilingan.
  - I-drag ang tab ng proyekto sa tab bar ng ibang window para ilipat ito roon. Awtomatikong magsasara ang pangalawang window kapag inilipat o isinara mo ang huling tab nito. Awtomatikong sine-save ang mga lokal na draft. Piliin ang I-save para mailapat ang mga pagbabago sa proyekto.
  - Bago mag-update, magpalit ng pangalan, o magtanggal ng proyekto, i-save ang mga pagbabago at isara ang tab nito.
  - Gumawa ng proyekto sa isang click mula sa folder ng laro o zip package, awtomatikong i-unpack ang `.rpa` at i-decompile ang `.rpyc` (kailangan lang ang `unrpyc` sa mga larong puro rpyc)
  - Awtomatikong tinutukoy kung Ren'Py 8.x o 7.x at eksaktong itinutugma ang SDK. Nagda-download kung wala ito. Kung walang eksaktong bersyon, gumagamit ng SDK na kapareho ang major version at naglalagay ng abiso sa log.
  - Awtomatikong nakikita ang kasamang salin sa target na wika at nagpapakita ng dialog para mapili ang gagawin, upang maiwasan ang dobleng pag-import kasama ng mga template ng SDK
  - I-export o i-import ang buong package ng proyekto, o gamitin muli ang mga salin sa mga proyektong may parehong target na wika sa pamamagitan ng pagtutugma sa orihinal at paghahambing sa bawat salungatan
- **Pagsasalin ng pangalan at pagsusuri ng tauhan**
  - Awtomatikong kinukuha ang mga depinisyon ng tauhan, kabilang ang `DynamicCharacter` at mga placeholder para sa mga pangalang maaaring palitan ng manlalaro
  - Kapag natukoy ang default na pangalan para sa blangkong field, iyon lang ang isasalin. Hindi babaguhin ang pangalang itina-type ng manlalaro.
  - Isang tawag sa AI para isalin ang mga pangalan at suriin ang personalidad, estilo ng pagsasalita at mga mungkahi sa pagsasalin. Awtomatikong hinahati ang napakahabang diyalogo at inaangkop ang laki ng batch sa context window ng modelo.
- **Masusing pagsasalin at pagwawasto ng mga string at diyalogo**
  - Paghahanap, pag-filter ayon sa status (lahat / wala pang salin / naisalin na / pumalya), pagination, pag-uuri at pag-filter ayon sa tauhan
  - Pinuhin ang salin sa editor na may maraming linya, i-preview ang saklaw ng filter at sabayang magpalit, o i-clear sa isang click ang napiling mga item o isang linya upang ibalik sa status na wala pang salin
  - Mga saklaw ng pagsasalin gaya ng isang item, mga naka-check, kasalukuyang pahina, lahat ng wala pang salin, kasalukuyang filter o partikular na tauhan. Kumpirmahin bago simulan at ihinto anumang oras.
  - Lumipat sa isang click sa tatlong mode (masusing mode na may lahat ng sanggunian / magaan na mode na may mga termino, pangalan at mungkahi / purong batch mode) at isaayos ang 5 magkakahiwalay na setting ng konteksto
  - Maaaring sulatin nang mano-mano ang gabay sa estilo o ipabuo sa AI mula sa mga halimbawang diyalogo. May visual na pagdagdag, pagtanggal, pag-edit, pagtingin sa pinagmulan ng teksto at pag-filter ayon sa paraan ng pagdagdag sa glosaryo.
  - Sa pagkuha ng naka-embed na teksto, masusundan mo kung paano ipinapasa ang nakapirming teksto para ipakita sa interface. Suriin ang konteksto nito sa source code at kumpirmahin kung alin ang idaragdag sa talahanayan ng salin.
- **Pag-export ng laro**
  - Punan sa isang click ang mga salin ng diyalogo at string, isulat ang `translate python` override block para sa mga pangalan, idagdag ang mga font ng salin (kabilang ang `font_replacement_map`) at maglaan ng paraan sa pagpili ng wika
  - Awtomatikong hinahawakan ang mga problema sa pag-format ng `%` sa Ren'Py (ine-escape ang nakahiwalay na `%`, pinapanatili ang `strftime`/`%(name)s`)
  - Awtomatikong inaalis ang `.rpy` na nabuo sa decompilation upang patakbuhin ng huling package ang orihinal na bytecode ng laro. Kung walang backup ng orihinal na bytecode ang lumang proyekto, isinasama sa export package ang bytecode na muling kino-compile ng SDK at may malinaw na paalala sa pahina ng export at task log.
- **Configuration ng modelong AI**
  - Sinusuportahan ang mga interface na compatible sa OpenAI at mga protocol gaya ng Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go at iba pa). Maaaring magpalit ng configuration anumang oras nang may agarang epekto at hindi naaantala ang kasalukuyang gawain. May “Subukan ang koneksyon.”
  - Tatlong setting sa reasoning mode (sundin ang default / i-on / i-off, compatible sa kahawig na thinking parameter ng DeepSeek V4, GLM, Doubao at iba pa). Kapag blangko ang temperature, hindi ito ipinapadala.
  - Awtomatikong naglalagay ang OpenCode Go (`opencode.ai`) ng pare-parehong `x-opencode-session` header
  - Palitan ang tema sa tab bar. Sa Mga Kagustuhan, makikita ang impormasyon tungkol sa app at puwedeng maghanap ng mga update sa GitHub Release nang manu-mano o awtomatiko sa background sa pagsisimula.
- **Sistema ng gawain at diagnostics**
  - Buksan ang Sentro ng Gawain mula sa sidebar ng Home. Nananatili sa background ang mahahabang gawain at may real-time na SSE log. Sa proyekto, may drawer ng mga gawain, status bar at badge habang tumatakbo. Awtomatikong kumokonekta muli at nire-replay ang mga event pagkaraang mag-refresh o mag-restart.
  - Tuloy ang mga gawain sa background kapag bumalik ka sa Home o isinara mo ang tab ng proyekto.
  - Makikita sa log sa ilalim ng progress bar ang oras ng bawat yugto, batch at resulta. Tinatanggihan ang mga bagong gawain at karaniwang pag-edit na sumasalungat sa kasalukuyang gawain. Habang nagsasalin ang modelo, puwede mong manu-manong i-save ang mga salin. Hinaharang ang mga pagkilos na makakabura ng data, gaya ng sabay-sabay na pagbura sa mga kaugnay na salin. Subukan muli kapag natapos na ang kasalukuyang gawain.
  - Maaari kang mag-iskedyul ng 15 uri ng gawain. Lokal na mga tuntunin lang ang ginagamit ng awtomatikong pag-scan ng naka-embed na teksto. Hindi ito tumatawag sa modelo o humihingi ng kumpirmasyon. Ang backup lang ng orihinal na laro na nakaugnay na sa target na proyekto ang sinusuri.
  - Maaaring suspindihin ang interactive na gawain habang naghihintay ng manu-manong kumpirmasyon, gaya ng pagtukoy sa umiiral na salin o pagsusuri ng nakapaloob na teksto. Awtomatikong nagbubukas muli ang dialog pagkatapos i-refresh ang pahina.
  - Maaaring ihinto ang pagsasalin pagkatapos ng kasalukuyang batch o agad kanselahin. Sa retry, tanging mga hindi pa tapos sa matitiyak na saklaw ng orihinal na gawain ang pinoproseso.
  - Kapag naputol ang daloy ng tugon habang nagsasalin ng mga diyalogo o teksto ng interface nang pangkatan, awtomatikong susubok muli ang app. Hanggang 3 beses susubok sa bawat kahilingan kasama ang una, at maaaring masingil nang paulit-ulit. Hihinto ang gawain kapag lumampas sa takdang oras ang paghihintay sa simula o kasunod na bahagi ng tugon.
  - Makikita sa pahina ng paggamit ang mga trend ayon sa modelo, uri ng Token at proyekto, may pagpepresyo ayon sa oras at muling pagkalkula ng mga dating gastos, at makikita ang detalye sa log ng request. Maaaring i-filter ang log ng application ayon sa keyword, level at module. Itinatago ito nang 30 araw bilang default.
  - **Home → Mga Setting → Mga Istatistika ng Paggamit → Mga quota at badyet · Lokal na access lang** Paalala lang ang babala sa badyet. Hinaharang ng mahigpit na badyet ang kahilingan kung kulang ang balanse, walang presyo, o hindi beripikado ang pinakamataas na singil.

</details>

---

## Kumpletuhin ang pagsasalin sa limang hakbang

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Ganap na awtomatikong proseso ng pagsasalin sa limang hakbang" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Para sa detalyadong paglilibot sa interface, pagpino ng parameter, pagsusuri ng nakapaloob na teksto at configuration ng MCP client, tingnan ang kumpletong [**Gabay sa Paggamit**](guide.md) na may mga larawan.

---

## Mabilisang pagsisimula

### 1. I-download at i-install

Pumunta sa [**pahina ng Releases**](https://github.com/yschdxm/renpy-translator/releases) upang i-download ang installer o portable na bersyon para sa iyong system.

| Platform | Inirerekomendang format | Paliwanag |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Hindi kailangan ng admin privilege ang installer at kasama na ang environment sa pag-decompile. I-extract lang ang portable na bersyon para magamit. |
| **macOS** | `*.dmg` | Native na `.app` package (nakabatay ang arkitektura sa inilabas na package) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Available ang `x86_64` at `ARM64` |

### 2. Magsimula sa tatlong hakbang

Sa Home, puwede mong pamahalaan ang mga proyekto, i-configure ang mga modelo, at tingnan ang paggamit at mga log ng app.

1. **Simulan ang app**. Mananatili ito sa system tray pagkabukas. I-right-click ang tray menu upang piliin ang `Buksan ang interface`, `Buksan sa browser`, o `Ihinto ang serbisyo` anumang oras. Ang default na WebUI address ay `http://localhost:7861`. **Mga Kagustuhan → Serbisyo sa LAN** · Naka-off bilang default. Kumonekta sa HTTPS kapag naka-on.
   Bilang default, port 7861 ang unang sinusubukan ng lokal na serbisyo at 7862 naman ang sa LAN. Kung ginagamit na o nakalaan sa system ang gustong port, awtomatikong pipili ang serbisyo ng libreng port at ipapakita ang gustong address at ang aktwal na ginagamit. Hindi magbabago ang mga setting. Sa susunod na pagsisimula ng serbisyo, susubukan muna nitong muli ang orihinal na port.
   Tingnan ang kasalukuyang HTTPS address sa mga setting ng serbisyo sa LAN. Ginagamit ng MCP ang aktwal na port ng lokal na serbisyo. Kapag nagbago ang address, kopyahin ang bagong MCP URL mula sa mga setting sa isang click at i-update ito sa mga panlabas na client.
2. **I-configure ang modelong AI**. Sa “Configuration ng modelo,” magdagdag ng provider o pasadyang interface na compatible sa OpenAI (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go at iba pa). Suriin ang context window at maximum na haba ng output, i-click ang “Subukan ang koneksyon,” saka i-save at i-activate.
3. **I-import ang laro at magsimulang magsalin**. Sa “Pamamahala ng proyekto,” pumili ng folder ng laro, mag-drag ng `.zip` archive o gumamit ng backup ng orihinal na laro, at piliin ang target na wika. Dina-download ang tugmang Ren'Py SDK kung kailangan sa paggawa ng proyekto. Puwede rin itong i-download nang manu-mano nang maaga sa “Configuration ng mga path.”

<details>
<summary><b>📁 Paglipat ng folder ng data at mga dependency sa pag-decompile ng larong puro rpyc</b></summary>

<br>

#### Folder ng data
- **Portable na bersyon**. Kung walang pasadyang path at nasusulatan ang folder, nasa folder ng executable ang data bilang default. Bago mag-upgrade, tiyakin ang aktuwal na path, ihinto ang serbisyo at magtabi ng kumpletong backup.
- **Naka-install na bersyon**. Bilang default, ginagamit ng Windows installer ang `%LOCALAPPDATA%\renpy-translator`. Maaaring baguhin ito sa installer o sa “Configuration ng mga path → Folder ng data” sa app. Bago maglipat mula sa app, ilagay ang backup sa labas ng luma at bagong folder pati ng folder ng installation. Awtomatikong nakikilala ng muling pagpapatakbo ng installer ang kasalukuyang bersyon at sumusuporta sa **direktang pag-update sa dating path** (gamit ang dating folder ng data) o bagong installation. Maaari mong piliin ang wika ng installer. Sa unang pag-install, ang default ay ang wika ng Windows o Ingles kung hindi ito available. Iminumungkahi sa pag-update ang huling pinili at ginagamit sa pag-uninstall ang wika ng pag-install. Sa Windows, pinapanatili ang data bilang default kapag nag-uninstall. Sa interactive na pag-uninstall, maaari mong kumpirmahin ang pagbura ng data ng app sa ipinapakitang folder, kasama ang mga proyekto at lokal na backup. Palaging pinapanatili ang data sa silent na pag-uninstall.

#### Mga dependency sa pag-decompile (kailangan lang para sa mga larong puro rpyc at walang source)
- Kasama sa Windows installer at portable ZIP ang `unrpyc` at `python-embed`. Tinatawag lamang ang mga ito kapag nakakita ng `.rpyc` na walang kaukulang source code.
- Sa development environment o lumang Windows portable package na kulang sa component, i-download ang source ng [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), i-extract at palitan ang pangalan bilang `tools/unrpyc/`. Para sa frozen runtime environment, i-extract din ang [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) sa `tools/python-embed/`. Kung hindi pa ito naka-configure at puro rpyc ang laro, malinaw na ibibigay ang paraan ng pag-install sa paggawa ng proyekto.

</details>

---

## Development at teknikal na arkitektura

Bago mag-ambag, basahin ang [Gabay sa pagsisimula ng development](../../CONTRIBUTING.md). Saklaw nito ang nakahiwalay na pagpapatakbo, tungkulin ng mga folder, [frontend at UI](../../contributing/ui.md), [test matrix](../../contributing/testing.md) at [pag-commit at pag-release](../../contributing/delivery.md).

**Mga teknolohiyang ginagamit**. `FastAPI + SSE + SQLite (Python 3.12)` sa backend, `Vue 3 + TypeScript + Naive UI + Pinia` sa frontend, at `pywebview + pystray` para sa tatlong interface (system tray / desktop window / WebUI sa browser).

<details>
<summary><b>🛠️ Pagpapatakbo mula sa source at pagsubok</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Mga mode ng pagpapatakbo** (default na WebUI sa `http://localhost:7861`, maaaring palitan sa environment variable na `PORT`. Pagkatapos baguhin ang frontend, pumunta sa `web/` at ulitin ang `npm run build`).

```bash
uv run python run.py              # Tray mode (default, awtomatikong binubuksan ang interface at may log console sa development)
uv run python run.py --mode gui   # Desktop window lang (lumalabas ang interface kapag isinara ang window at naiiwan sa background ang serbisyo)
uv run python run.py --mode web   # Browser lang ang binubuksan
uv run python run.py --mode server # Serbisyo sa foreground (para sa debugging)
uv run python run.py --mode stop  # Ihinto ang serbisyo sa background
```

**Patakbuhin ang mga test**:

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Cross-platform na pag-package at release sa CI</b></summary>

<br>

Hindi kayang mag-cross-compile ng PyInstaller. Awtomatikong bumubuo ang GitHub Actions (`.github/workflows/build.yml`) ayon sa matrix ng platform kapag nag-push ng `v*` tag o manu-manong nag-trigger ng build.

```text
renpy-translator-setup-<ver>-windows.exe          Windows installer (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows na hindi kailangang i-install
renpy-translator-<ver>-macos.dmg                  macOS (.app package, nakabatay ang arkitektura sa inilabas na package)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Linux na pangkalahatan at hindi kailangang i-install (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Linux na pangkalahatan at hindi kailangang i-install (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Portable na Linux (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Portable na Linux (ARM64)
```

> Awtomatikong kinukuha ang numero ng bersyon mula sa tag (halimbawa, pag-push ng `v0.3.0` → `0.3.0`). Ginagamit ang `dev` bilang placeholder sa manu-manong test build.

**Lokal na build (Windows)**

Ihanda ang `staging/tools/unrpyc` at `staging/tools/python-embed` sa malinis na build workspace. Huwag mag-package sa portable na folder na may nakalagay nang mga proyekto, configuration o log ng user. Buuin muna ang installer bago idagdag ang mga component sa parsing sa portable ZIP. Tingnan ang [build workflow](../../.github/workflows/build.yml) para sa buong paghahanda ng dependency at mga hakbang para sa bawat platform.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Mga dependency ng desktop window sa Linux**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (nakadeklara para sa awtomatikong pag-install sa `.deb` / `.rpm`. Kapag kulang ang mga dependency ng desktop, puwedeng gamitin ang foreground na serbisyo at browser).

</details>

<details>
<summary><b>🏗️ Pangunahing disenyo, puno ng mga folder ng proyekto at istruktura ng mga table sa database</b></summary>

<br>

#### Pangunahing disenyo
- **Hiwalay na frontend at backend** · FastAPI REST + SSE. Gumagamit ang bawat window ng isang koneksiyong SSE para sa live na progreso at tugon ng modelo. Kapag nakakonekta muli, ibinabalik ang mga naka-save na kaganapan nang hindi inuulit ang mga kahilingan sa modelo.
- **Palaging nasa system tray**. Magkakahiwalay na proseso ang serbisyo, desktop window at browser. Patuloy ang mga gawain sa background kahit sarado ang lahat ng interface.
- **Permanenteng pagtatala ng gawain**. Isinusulat sa `data/app.db` ang mga gawain at event stream, at awtomatikong nire-replay sa muling pagkonekta pagkatapos ng refresh. Hindi maaaring magsabay ang mga gawaing magkasalungat. Pare-pareho ang status ng pagkansela (ang `cancelled` ay hindi maling minamarkahang `failed`).
- **Paghihiwalay sa SQLite**. May sariling `project.db` ang bawat proyekto. Pinagsusunod-sunod ang sabayang pagbasa at pagsulat gamit ang WAL mode at reentrant lock sa antas ng instance. Isinusulat ang mga salin sa database nang paisa-isa.
- **Pag-diagnose ng error**. Ipinapakita ng interface ang error, itinatala ng app log ang kontekstong inalisan ng sensitibong impormasyon, at maaaring mag-export ng diagnostic package kung kailangan.
- **Pagtukoy sa root ng data**. Ang prayoridad ng `rt_home` ay `RT_HOME` → pointer ng platform → pointer sa tabi ng programa → nasusulatang portable na folder o folder ng data ng platform.

#### Istruktura ng proyekto

```text
renpy-translator/
├── run.py                     # Iisang entry point (tray/gui/web/server/stop)
├── renpy-translator.spec      # Configuration ng PyInstaller packaging (kasama ang mga tala sa listahan ng lazy loading)
├── installer/                 # Inno script / RPM spec / desktop / pagbuo ng icon
├── .github/workflows/         # Cross-platform na CI build (kasama sa smoke test ang mga pagsusuri sa lazy dependency sa health/deep)
├── tests/                     # Mga test sa pytest (pagkumpuni sa pag-export / batch retry / precheck sa migration)
├── server/                    # FastAPI backend
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Kasaysayan ng gawain, progreso, kumpirmasyon, pagkansela at pag-iwas sa salungatan
│   ├── mcp_service/           # Layer ng integrasyon ng MCP (Streamable HTTP @ /mcp + piling tool o buong hanay)
│   └── api/                   # Mga REST route (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Vue 3 + Vite + TS + Naive UI frontend
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Core na puro lohika (hiwalay sa UI)
│   ├── db/                    # Database ng proyekto (mga repository ng pangunahing table, nilalaman, tauhan, termino, nakapaloob na teksto, update at mga mapa)
│   ├── database.py            # Facade ng db package (from db import ProjectDatabase)
│   ├── translator.py          # Facade ng pagsasalin gamit ang AI (batch / isang item / pangalan / pagsusuri)
│   ├── llm_client.py          # Client na compatible sa OpenAI (retry / pag-uuri ng error)
│   ├── prompts.py / prompt_data.py   # Mga prompt template at static na reference data
│   ├── token_budget.py        # Iisang pagkalkula ng token budget (batch / konteksto / limitasyon ng output)
│   ├── translation_service.py # Orkestrasyon ng pagsasalin (paghahati sa batch / konteksto / pagsulat sa database)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Static na pagsusuri sa daloy ng kuwento (mga sangay / eksena / pagtukoy sa mga dinamikong jump, eksperimental)
│   ├── scene_builder.py / scene_composer.py   # Pagbuo ng mapa ng kuwento / pagbuo ng thumbnail ng eksena gamit ang Pillow
│   ├── render_sandbox.py      # Sandbox sa pag-render gamit ang Ren'Py engine (lubos na eksperimental)
│   ├── ai_screener.py         # Pagsusuri ng nakapaloob na teksto gamit ang AI
│   ├── source_tree.py         # Cache ng puno ng source code (muling paggamit ng I/O para sa paunang pagsala at masusing pagsusuri)
│   ├── embedded_strings.py    # Pagkuha at pagmamarka ng nakapaloob na teksto
│   ├── rt_home.py             # Pagtukoy sa root ng data
│   ├── proc_registry.py       # Registry ng mga child process (sabay-sabay na winawakasan ang mga process tree sa paglabas upang maiwasan ang mga orphan process)
│   ├── services/              # Layer ng mga serbisyo ng app (pagbuo ng proyekto / pag-update / pag-export / mga pangalan / nakapaloob na teksto / mapa ng kuwento / mapa ng ugnayan + iisang orkestrasyon ng game_pipeline)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Data ng user (hindi kino-commit)
```

#### Istruktura ng mga table sa database

| Table | Paliwanag |
| :--- | :--- |
| `project_meta` | Metadata ng proyekto (mga pares ng key at value) |
| `dialogues` | Salin ng diyalogo (kasama ang kinabibilangang label) |
| `ui_texts` | Salin ng mga string sa UI |
| `characters` | Impormasyon ng tauhan (pangalan + profile + bilang ng diyalogo, ang `id` ang primary key) |
| `glossary` | Glosaryo |
| `embedded_candidates` | Mga posibleng nakapaloob na teksto (permanenteng itinatala ang hatol ng AI) |
| `story_nodes` / `story_edges` | Mga node ng eksena at mga edge ng jump sa mapa ng kuwento (eksperimental) |
| `story_scenes` / `story_scene_edges` | Mga scene card, posibleng thumbnail at kinabibilangang eksena (eksperimental) |
| `char_relations` / `char_avatars` | Mga ugnayan ng tauhan at mga avatar mula sa sprite (eksperimental) |
| `data/app.db: jobs / job_events / settings` | Mga gawain / event stream / pangkalahatang setting |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Mga naka-iskedyul na gawain / mga bakas ng tawag sa LLM / pang-araw-araw na paggamit |

</details>

---

## Pasasalamat, lisensya at pahayag sa pagsunod

Inilalabas ang proyektong ito sa ilalim ng **lisensyang MIT** (tingnan ang [LICENSE](../../LICENSE)). Espesyal na pasasalamat sa sumusunod na mga open-source na proyekto:

- **[Ren'Py](https://github.com/renpy/renpy)** ([opisyal na website](https://www.renpy.org/)). Ginagamit ng tool ang SDK nito upang bumuo ng mga template sa pagsasalin at bilang engine na nagpapatakbo sa na-export na laro. Pangunahing lisensyang MIT, may ilang component na LGPL, at kay Tom Rothamel at sa mga contributor ang copyright. Hindi ipinamamahagi ng tool ang SDK. Ginagabayan ng app ang user na mag-download mula sa opisyal na website.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)** ang decompiler ng `.rpyc` (lisensyang MIT, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Kasama sa distribution package ang kumpletong teksto ng lisensya sa `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (lisensyang PSF, `tools/python-embed/LICENSE.txt`). Kasama lang ito sa Windows distribution, para sa subprocess na nagde-decompile sa frozen environment.

> [!CAUTION]
> **Tiyaking kumpirmahin bago gamitin**:
> 1. Ang tool na ito ay para lamang sa **pag-aaral, pananaliksik at personal na paggamit**. Isalin lamang ang mga larong may legal kang karapatan o malinaw na pahintulot mula sa orihinal na may-akda. Huwag itong gamitin para sa lumalabag na pamamahagi o komersyal na layunin.
> 2. Inirerekomendang mag-backup muna ng mga orihinal na file ng laro bago magsalin o mag-upgrade ng bersyon.
> 3. Sa paggamit ng tool, kinikilala mong nabasa mo at sinasang-ayunan ang kumpletong disclaimer sa ibaba, at tinatanggap mo ang kaugnay na legal na pananagutan at pananagutan sa paggamit.

<details>
<summary><b>📜 Buksan ang buong disclaimer (9 na kumpletong legal na probisyon)</b></summary>

<br>

#### 1. Layunin ng tool
Ang tool na ito (Tool sa Pagsasalin ng Larong Ren'Py) ay para lamang sa **pag-aaral, pananaliksik at personal na paggamit**. Dinisenyo ito upang tulungan ang mga user na magsalin ng mga larong **mayroon silang legal na karapatan** o **malinaw na pahintulot mula sa orihinal na may-akda**.

#### 2. Pananagutan ng user
Dapat gawin ng mga gumagamit ng tool ang sumusunod:
- **Sumunod sa mga lokal na batas at regulasyon**. Tiyaking alinsunod ang paggamit mo sa mga batas at regulasyon ng iyong bansa o rehiyon.
- **Igalang ang intellectual property**. Isalin lamang ang mga larong may legal kang karapatan o pahintulot.
- **Kumuha ng legal na pahintulot**. Bago isalin ang anumang laro, tiyaking may malinaw na pahintulot mula sa orihinal na may-akda o may-hawak ng copyright.
- **Akuin ang pananagutan sa paggamit**. Pananagutan nang buo ng user ang lahat ng bunga ng paggamit ng tool.

#### 3. Pagsunod sa batas
Tandaan na magkakaiba ang mga batas sa bawat bansa at rehiyon para sa sumusunod:
- **Batas sa copyright**. Bahagi ng copyright ang karapatang magsalin. Maaaring paglabag ang pagsasalin nang walang pahintulot.
- **Mga regulasyon sa nilalaman**. May magkakaibang tuntunin ang mga bansa sa pagpapakalat ng digital na nilalaman.
- **Digital na copyright**. May mga natatanging tuntunin para sa digital na nilalaman sa mga batas gaya ng DMCA.
- **Kontrol sa pag-export**. Maaaring sumailalim ang ilang nilalaman sa mga limitasyon ng mga regulasyong kumokontrol sa pag-export.

**Pananagutan ng user na alamin at sundin ang mga kaugnay na batas at regulasyon sa sariling rehiyon.**

#### 4. Pagkakait ng pananagutan ng developer
Ang mga developer ng tool:
- **Hindi gumagawa, nag-iimbak o nagpapakalat** ng anumang nilalaman ng laro
- **Hindi naghihikayat o sumusuporta sa anumang uri ng paglabag sa mga karapatan**
- **Hindi umaako ng anumang legal na pananagutan sa paggamit ng mga user**
- **Hindi mananagot sa anumang direkta o hindi direktang pagkaluging dulot ng paggamit ng tool**
- **May karapatang baguhin, i-update o ihinto ang tool anumang oras**

#### 5. Pahayag sa copyright
- Ang copyright ng Ren'Py engine ay pag-aari ng [Tom Rothamel](https://www.renpy.org/)
- Isa lamang itong pantulong na tool sa pagsasalin at wala itong copyright sa anumang laro
- Nananatili sa orihinal na may-akda ang copyright ng larong isinalin
- Dapat igalang ng mga user ang intellectual property at pinaghirapan ng orihinal na may-akda

#### 6. Mga ipinagbabawal na gawain
Mahigpit na ipinagbabawal ang paggamit ng tool para sa:
- Pagsasalin ng gawang protektado ng copyright nang walang pahintulot
- Pamamahagi ng saling walang pahintulot
- Paglabag sa intellectual property ng ibang tao
- Pagpapakalat ng labag sa batas na nilalaman
- Anumang ilegal na gawain

#### 7. Mga tuntunin sa pagkakait ng pananagutan
**Ibinibigay ang tool kung ano ito, nang walang anumang tahasan o ipinahihiwatig na garantiya. Sa anumang sitwasyon, hindi mananagot ang mga developer para sa:**
- Anumang direkta, hindi direkta, incidental, espesyal, punitive o consequential na pinsala
- Anumang kahihinatnan ng paglabag sa lokal na batas
- Anumang paghahabol na nagmula sa paglabag sa copyright

#### 8. Ang paggamit ay nangangahulugan ng pagsang-ayon
Sa paggamit ng tool, ikaw ay:
- Nakapagbasa, nakaunawa at pumayag sa lahat ng tuntunin ng disclaimer na ito
- Nagkukumpirmang pinapayagan ang paggamit ng tool sa iyong rehiyon
- Nangangakong susunod sa lahat ng naaangkop na batas at regulasyon

#### 9. Naaangkop na batas
Ang pagpapakahulugan at pagpapatupad ng disclaimer na ito ay sasailalim sa mga batas sa rehiyon ng developer. Ang anumang hindi pagkakaunawaan ay dapat lutasin sa maayos na pag-uusap.

*Huling paalala: Igalang ang pinaghirapan ng mga developer ng laro at suportahan ang mga lehitimong kopya ng laro. Sumunod sa lokal na batas at regulasyon at igalang ang intellectual property. Ang tool ay para lamang sa pag-aaral at pananaliksik at hindi dapat gamitin sa komersyal na layunin.*

</details>

---

## 💝 Suportahan ang development

Libre at open source ang tool. Maaaring magkaroon ng gastos sa paggamit ng third-party na modelo. Kung nakatipid ka ng maraming oras sa pagsasalin, maaari kang magbigay ng **Star** o maglibre ng kape sa may-akda sa mga paraang nasa ibaba. Ang bawat suporta ay nakatutulong sa mga susunod na update at pag-aayos ng problema.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Bigyan ng Star~" width="660">
</a>

<sub>🐳 Ang larawan ng suporta ay mula sa <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>, serbisyo ng Whale Star para sa larawan ng suporta sa README na awtomatikong itinataas ang antas ayon sa bilang ng GitHub Star. Puwede ka ring maglagay nito sa sarili mong repository.</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Suportahan ako sa Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Alipay QR code para sa pagtanggap ng bayad" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="WeChat Pay QR code para sa pagtanggap ng bayad" height="320"> |

</div>
