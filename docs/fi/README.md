<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Ren'Py-pelikääntimen logo">

# Ren'Py-pelikäännin

**Kattava tekoälyavusteinen työtila visuaalisten romaanien kääntämiseen**
<br>
<sub>Tuo ja pura peli automaattisesti, käännä tarkasti hahmoprofiilien avulla, siirrä käännökset vaivatta uuteen versioon ja vie peli yhdellä napsautuksella niin, että ohjelma yrittää korjata käännösvirheet automaattisesti</sub>

<br>

[![Uusin versio](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Uusin%20versio)](https://github.com/yschdxm/renpy-translator/releases)
[![Latauksia yhteensä](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Latauksia%20yhteens%C3%A4)](https://github.com/yschdxm/renpy-translator/releases)
[![Tuetut alustat](https://img.shields.io/badge/Tuetut%20alustat-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py-pelimoottori](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Tue%20kehityst%C3%A4-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Kääntämisen tavalliset ongelmat](#miksi-työkalua-tarvitaan) · [Keskeiset ominaisuudet](#keskeiset-ominaisuudet-yhdellä-silmäyksellä) · [Käännöstyön kulku](#käännä-viidessä-vaiheessa) · [Pikalataus](#pika-aloitus) · [Kattava käyttöohje](guide.md) · [Kehitys ja arkkitehtuuri](#kehitys-ja-tekninen-arkkitehtuuri) · [Tue kehitystä](#-tue-kehitystä)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Ren'Py-pelikääntimen animoitu pääesittely" width="100%">
</picture>

</div>

**Tuonti**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Vienti**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Kokeellinen)

Pura Androidin ZIP-paketti kokonaan ja asenna APK tiedoston README.txt ohjeiden mukaan. Valitse ensimmäisellä käynnistyskerralla kansio tai kaikki .rtdata-tiedostot kerralla. Asennusohjeet ja sovelluksen osatiedostoja koskevat kehotteet näkyvät projektin kohdekielellä. Järjestelmän tiedostonvalitsin käyttää laitteen kieltä.

- **Alkuperäinen ZIP-rakenne**　Onnistunut vienti korvaa samannimisen tiedoston.
- **Paketit alustoittain**　Paketit säilyvät erän ja alustan mukaan.

<br>

## Miksi työkalua tarvitaan?

Kun Ren'Py-visuaalinen romaani lokalisoidaan perinteisin menetelmin, usein 80 % työstä kuluu **purkuvirheisiin, tunnelman rikkoviin konekäännöksiin, päivitysten aiheuttamaan uusintatyöhön ja viennin kaatumiseen**. Työkalu on suunniteltu ratkaisemaan käännösprosessin todellisia ongelmia alusta loppuun.

| Perinteisen Ren'Py-lokalisoinnin painajainen | Ren'Py-pelikääntimen ratkaisu |
| :--- | :--- |
| **Hankala purku ja ajoympäristö**<br>`.rpa`-arkistot, lähdekoodittomat `.rpyc`-tiedostot ja Ren'Py 7.x- ja 8.x -versioihin sopimattomat SDK-versiot | **Luo projekti yhdellä napsautuksella valitsemalla kansio tai vetämällä zip-tiedosto ohjelmaan**. Ohjelma tunnistaa moottoriversion, lataa ensisijaisesti sitä vastaavan SDK:n ja purkaa arkistot ja tavukoodin automaattisesti. Pääset heti alkuun. |
| **Konekäännös rikkoo tunnelman**<br>Nimet käännetään miten sattuu, samat erikoistermit vaihtelevat, ja kaikki hahmot puhuvat samalla tavalla. | **Kontekstia hyödyntävä huolellinen tekoälykäännös**. Yksi mallikutsu kääntää nimet ja muodostaa profiilit hahmojen luonteista ja puhetavoista. Sanasto karttuu automaattisesti, ja kuhunkin erään liitetään täsmälleen tarvittavat termit, mikä säästää tokeneita. |
| **Kääntämättä jääviä tekstejä ja pelimoottorin kaatumisia viennin yhteydessä**<br>Painikkeet, joiden tekstiä ei ole kääritty lähdekoodissa `_()`-kutsuun, jäävät kääntämättä. Suojaamattomat `%` aiheuttavat virheitä, ja kovakoodatut englanninkieliset fontit näyttävät neliöitä. | **Upotettujen tekstien haku ja automaattinen käännösvirheiden korjaus viennissä**. Ohjelma etsii upotettuja tekstejä paikallisesti lähdekoodista, tarjoaa valinnaisen tekoälytarkistuksen, suojaa paljaat `%`-merkit ja vaihtaa käännösten fontit. Viennin aikana ohjelma tarkistaa tuloksen SDK:lla ja yrittää korjata käännösvirheet automaattisesti. |
| **Pelipäivitys tekee käännöstyön tyhjäksi**<br>Kun tekijä julkaisee uuden version, kymmenientuhansien vanhojen käännösrivien siirtäminen ja kohdistaminen on hankalaa. | **Päivitä versio yhdellä napsautuksella nykyiseen projektiin**. Vanhat käännökset siirretään, kun alkuperäisteksti vastaa täsmälleen. Hieman muuttuneille riveille ehdotetaan aiempaa käännöstä samankaltaisuuden perusteella, ja ne listataan tarkistettaviksi. Epäonnistunut tai peruttu päivitys palauttaa edellisen version automaattisesti. |
| **Kymmenientuhansien rivien eräkäännös vaatii valvontaa ja päättyy ikkunan sulkemiseen**<br>Tehtävät keskeytyvät käyttöliittymän sulkeutuessa, kukaan ei valvo puoleen hintaan ajettavia öisiä API-pyyntöjä, ja tehtävien antaminen tekoälyavustajalle on hankalaa. | **Kolme käyttöliittymää, taustapalvelu, ajastetut tehtävät ja suora MCP-yhteys**. Ilmaisinalue, työpöytä ja WebUI toimivat taustapalvelusta erillään. Eräajon voi ajoittaa jatkumaan yli keskiyön, ja ohjelmaa voi ohjata suoraan Claude Codella tai Cursorilla. |

---

## Keskeiset ominaisuudet yhdellä silmäyksellä

Uudelle projektille voi valita yhden 41 kohdekielestä, myös yksinkertaistetun tai perinteisen kiinan. Jokaisella projektilla on yksi kiinteä kohdekieli. Samasta pelistä voi luoda useita käännösprojekteja alkuperäisen pelin varmuuskopiosta. Käyttöliittymän kieli voi seurata järjestelmää tai sen voi valita käsin. Kehotesäännöt ladataan käyttöliittymän kielen ja projektin kohdekielen mukaan. Vanhat mukautetut pohjat voi tarkistaa ensimmäisellä käyttökerralla ja säilyttää sen jälkeen.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Viisi keskeistä ominaisuutta yhdellä silmäyksellä" width="100%">
  </picture>
</div>

<br>

### Juonen haarautumiskaavio ja hahmojen suhdekaavio (kokeellisia)

Kääntämisen ja viennin lisäksi tarjolla on kaksi laajoille visuaalisille romaaneille tarkoitettua havainnollistavaa näkymää.

- **Juonen haarautumiskaavio**. Analysoi peliskriptit staattisesti, mukaan lukien valikkovalinnat, hypyt, kutsut ja dynaamisten hyppyjen staattinen rekonstruointi. Tekoäly tiivistää jokaisen kohtauksen. Kohtauskorteissa on pikkukuvat ja käännöksen etenemistä kuvaavat värit (`vihreä=valmis` / `keltainen=osittain` / `harmaa=kääntämättä`). Voit siirtyä loppuratkaisuihin, avata hakutuloksiin johtavat polut automaattisesti, suodattaa tiedoston mukaan ja päivittää kaaviota vaiheittain.
- **Hahmojen suhdekaavio**. Tekoäly käy vuoropuhelun läpi ja päättelee hahmojen ryhmittymät ja suhteet. Voit suodattaa ryhmittymän mukaan, näyttää tai piilottaa yhteisesiintymisten yhteydet ja lisätä, poistaa tai muokata suhteita käsin. Käsin lisätyt suhteet säilyvät, kun tekoäly laskee kaavion uudelleen. Hahmokorteissa näytetään pelin hahmokuvista otetut muotokuvat ja suhdeluettelo.
- **Renderöinti pelimoottorilla (kokeellinen)**. Pillow koostaa pikkukuvat ja hahmokuvat oletuksena. Pelimoottorilla renderöinti suorittaa pelin koodia, joten käytä sitä vain peleihin, joihin luotat. Ohjelma toistaa ja renderöi kohtauksia pelin omalla Ren'Py-moottorilla hiekkalaatikossa. Se tukee aitoja ATL-animaatioita, layeredimage-kerroshahmokuvia ja CG-kuvia.

> [!WARNING]
> **Tietoa kokeellisista ominaisuuksista**. Haarautumiskaavio perustuu skriptien staattiseen analyysiin ja tekoälyn tiivistelmiin. Suhdekaavion suhteet päätellään vuoropuhelusta. Ominaisuuksia **ei ole validoitu kattavasti, eikä niiden voida taata vastaavan täysin pelin todellista juonta tai hahmosuhteita**. Ne ovat apuna selailussa, eivätkä vaikuta kääntämiseen tai vientiin.
> Pelimoottorilla renderöinti on erityisen kokeellista. Pelit, joissa on pitkälle mukautettu alustus, voivat renderöityä puutteellisesti tai eivät lainkaan. Virheestä ilmoitetaan selvästi ilman hiljaista paluuta oletukseen. Voit aina poistaa ominaisuuden käytöstä ja palata Pillow-koostamiseen.

<details>
<summary><b>📋 Avaa koko ominaisuusluettelo (projektien hallinta, käännösten viimeistely, tekoälymallit ja tehtävien diagnostiikka)</b></summary>

<br>

- **Projektien hallinta**
  - Aloitussivun Projektit-kohdasta voit avata useita projekteja samanaikaisesti ja käsitellä kutakin omalla välilehdellään. Voit tarkastella kahta projektia rinnakkain vetämällä toisen välilehden ulos ikkunasta.
  - Projektit käyttävät oletuksena yleistä mallia. Voit valita eri määrityksen projektin kohdasta ”Käännöstila”. Jos poistat sen, valitse uusi ennen seuraavien pyyntöjen lähettämistä.
  - Siirrä projektin välilehti vetämällä se toisen ikkunan välilehtipalkkiin. Lisäikkuna sulkeutuu automaattisesti, kun siirrät tai suljet sen viimeisen välilehden. Paikalliset luonnokset tallentuvat automaattisesti. Siirrä muutokset projektiin valitsemalla Tallenna.
  - Tallenna muutokset ja sulje projektin välilehti ennen kuin päivität projektin, nimeät sen uudelleen tai poistat sen.
  - Luo projekti yhdellä napsautuksella pelikansiosta tai zip-arkistosta ja pura `.rpa`-arkistot ja `.rpyc`-tavukoodi automaattisesti. Vain pelkkiä rpyc-tiedostoja sisältävät pelit tarvitsevat `unrpyc`-työkalun.
  - Tunnistaa Ren'Py 8.x- ja 7.x -moottorit automaattisesti ja valitsee täsmälleen oikean SDK:n. Puuttuva SDK ladataan automaattisesti. Jos täsmällistä versiota ei ole, valitaan saman pääversion SDK ja valinta ilmoitetaan lokissa.
  - Tunnistaa pelin mukana tulevan kohdekielisen käännöksen automaattisesti ja kysyy valintaikkunassa, miten se käsitellään. Näin samoja kohteita ei tuoda kahdesti SDK-pohjien kanssa.
  - Vie ja tuo kokonaisia projekteja. Käytä käännöksiä uudelleen saman kohdekielen projekteissa alkuperäisen tekstin perusteella ja vertaile ristiriitoja yksi kerrallaan.
- **Nimien kääntäminen ja hahmoanalyysi**
  - Poimii hahmomääritykset automaattisesti, mukaan lukien `DynamicCharacter` ja pelaajan muutettavissa olevien nimien paikkamerkit.
  - Jos tyhjälle kentälle määritetty oletusnimi tunnistetaan, vain se käännetään. Pelaajan kirjoittamat nimet säilyvät ennallaan.
  - Yhdellä tekoälykutsulla käännetään nimet ja analysoidaan luonnetta, puhetyyliä ja käännösehdotuksia. Ylipitkät repliikit jaetaan automaattisesti. Eräkoko lasketaan dynaamisesti mallin konteksti-ikkunan mukaan.
- **Käyttöliittymätekstien ja vuoropuhelun kääntäminen ja oikoluku**
  - Haku, tilasuodatin (kaikki, kääntämättömät, käännetyt ja epäonnistuneet), sivutus, lajittelu ja suodatus hahmon mukaan
  - Viimeistele käännöksiä monirivisessä editorissa, esikatsele suodatettu alue ja korvaa tekstiä joukossa. Tyhjennä käännöksiä yhdellä napsautuksella useasta valitusta kohteesta tai suoraan riviltä, jolloin ne palaavat kääntämättömiksi.
  - Käännä yksittäinen kohde, valitut kohteet, nykyinen sivu, kaikki kääntämättömät kohteet, nykyisen suodatuksen tulokset tai tietyt hahmot. Vahvista rajaus ennen aloitusta ja pysäytä milloin tahansa.
  - Vaihda yhdellä napsautuksella kolmen tilan välillä (perusteellinen kaikilla ominaisuuksilla, kevyt termeillä, nimillä ja ehdotuksilla, tai pelkkä eräkäsittely) ja hallitse kontekstia viidellä erillisellä valinnalla.
  - Kirjoita tyyliopas itse tai anna tekoälyn luoda se repliikkiotoksesta. Lisää, poista ja muokkaa sanastokohtia käyttöliittymässä, tarkista tekstilähde ja suodata lisäystavan mukaan.
  - Kun poimit upotettua tekstiä, voit seurata, miten kiinteät tekstit välitetään käyttöliittymään näytettäviksi, ja tarkistaa ne lähdekoodin asiayhteydessä. Kun vahvistat valinnan, tekstit lisätään käännöstaulukkoon.
- **Pelin vienti**
  - Täytä vuoropuhelun ja käyttöliittymän käännökset yhdellä napsautuksella, kirjoita hahmonimet ohittava `translate python` -lohko ja lisää käännöksen fontit, mukaan lukien `font_replacement_map`, sekä pääsy kielivalintaan.
  - Käsittelee automaattisesti Ren'Pyn `%`-muotoilun ongelmat. Paljaat `%`-merkit suojataan, ja `strftime` ja `%(name)s` säilytetään.
  - Poistaa automaattisesti tavukoodin purussa syntyneet `.rpy`-tiedostot, jotta valmis paketti käyttää pelin alkuperäistä tavukoodia. Jos vanhalle projektille ei ole varmuuskopiota, ohjelma kehottaa nimenomaisesti kääntämään tavukoodin uudelleen SDK:lla.
- **Tekoälymallien asetukset**
  - Tukee OpenAI-yhteensopivia rajapintoja sekä esimerkiksi Anthropic Messagesn protokollia (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go ja muut). Asetuskokonaisuutta voi vaihtaa milloin tahansa. Muutos tulee voimaan heti keskeyttämättä käynnissä olevia tehtäviä. Yhteyden voi testata.
  - Kolme päättelytilan asetusta (käytä oletusta, päällä tai pois). Toimii samassa muodossa olevien thinking-parametrien kanssa esimerkiksi DeepSeek V4:ssä, GLM:ssä ja Doubaossa. Tyhjää lämpötila-asetusta ei lähetetä.
  - OpenCode Golle (`opencode.ai`) lisätään automaattisesti vakaa istunto-otsake `x-opencode-session`.
  - Vaihda teemaa välilehtipalkissa. Asetuksista löydät ohjelman tiedot ja voit tarkistaa päivitykset GitHub Releasesista käsin tai automaattisesti taustalla käynnistyksen yhteydessä.
- **Tehtäväjärjestelmä ja diagnostiikka**
  - Avaa tehtäväkeskus aloitussivun sivupalkista. Pitkät taustatehtävät tallennetaan, ja niistä välitetään reaaliaikaista SSE-lokia. Projektissa on esiin vedettävä tehtäväpaneeli, tilarivi ja käynnissä olevan tehtävän ilmaisin. Sivu- tai ohjelmapäivityksen jälkeen yhteys muodostetaan automaattisesti uudelleen ja tapahtumahistoria näytetään.
  - Taustatehtävät jatkuvat, vaikka palaisit aloitussivulle tai sulkisit projektin välilehden.
  - Edistymispalkin alla oleva loki näyttää vaiheet, erät ja tulokset aikaleimoineen. Sovellus hylkää uudet tehtävät ja tavalliset muokkaukset, jotka ovat ristiriidassa käynnissä olevan tehtävän kanssa. Voit tallentaa käännöksiä käsin mallin kääntäessä. Tietoja tuhoavat toimet, kuten kyseisten käännösten tyhjentäminen kerralla, on tällöin estetty. Yritä uudelleen, kun nykyinen tehtävä on päättynyt.
  - Voit ajastaa 15 tehtävätyyppiä. Upotetun tekstin automaattinen haku käyttää vain paikallisia sääntöjä eikä kutsu mallia tai pyydä vahvistusta. Tarkistus koskee vain kohdeprojektiin jo liitettyä alkuperäisen pelin varmuuskopiota.
  - Vuorovaikutteiset tehtävät voivat odottaa käyttäjän vahvistusta, esimerkiksi olemassa olevan käännöksen tunnistuksessa tai upotetun tekstin tarkistuksessa. Valintaikkuna avautuu uudelleen sivun päivityksen jälkeen.
  - Kääntämisen voi pysäyttää nykyisen erän jälkeen tai keskeyttää heti. Uusi yritys käsittelee vain alkuperäisen tehtävän varmennettuun rajaukseen kuuluvat keskeneräiset kohteet.
  - Jos vastausvirta katkeaa vuoropuhelun tai käyttöliittymätekstien eräkäännöksen aikana, sovellus yrittää automaattisesti uudelleen. Pyyntöä kohti on yhteensä enintään 3 yritystä, joista voidaan veloittaa erikseen. Tehtävä pysähtyy, jos ensimmäisen vastauksen tai jatkon odotusaika päättyy.
  - Käyttötilastot näyttävät kehityksen mallin, tokenlajin ja projektin mukaan. Käytettävissä ovat ajanjaksokohtainen hinnoittelu ja aiempien kulujen uudelleenlaskenta. Tarkat tiedot näkyvät pyyntölokissa. Sovelluslokia voi suodattaa hakusanan, tason ja moduulin perusteella, ja sitä säilytetään oletuksena 30 päivää.
  - **Aloitussivu → Asetukset → Käyttötilastot → Kiintiöt ja budjetit · Vain paikallisesti** Budjettivaroitus vain ilmoittaa tilanteesta. Tiukka budjetti estää pyynnöt, jos saldo ei riitä, hinta puuttuu tai enimmäisveloitusta ei ole varmistettu.

</details>

---

## Käännä viidessä vaiheessa

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Täysin automaattinen viisivaiheinen käännöstyönkulku" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Katso kuvitetusta [**käyttöohjeesta**](guide.md) käyttöliittymän esittely, asetusten hienosäätö, upotetun tekstin tarkistus ja MCP-asiakasohjelman määritys.

---

## Pika-aloitus

### 1. Lataa ja asenna

Lataa käyttöjärjestelmäsi asennuspaketti tai siirrettävä versio [**Releases-sivulta**](https://github.com/yschdxm/renpy-translator/releases).

| Alusta | Suositeltu pakettimuoto | Kuvaus |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Asennuspaketti ei vaadi järjestelmänvalvojan oikeuksia, ja tavukoodin purkuympäristö sisältyy siihen. Siirrettävä versio toimii heti purkamisen jälkeen. |
| **macOS** | `*.dmg` | Natiivi `.app`-paketti. Arkkitehtuuri määräytyy julkaisupaketin mukaan. |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Saatavilla arkkitehtuureille `x86_64` ja `ARM64` |

### 2. Aloita kolmella vaiheella

Aloitussivulla voit hallita projekteja, määrittää malleja sekä tarkastella käyttötilastoja ja sovelluslokeja.

1. **Käynnistä ohjelma**. Ohjelma jää ilmaisinalueelle. Avaa hiiren oikealla painikkeella valikko, josta voit valita `Avaa käyttöliittymä`, `Avaa selaimessa` tai `Sulje palvelu`. WebUI:n oletusosoite on `http://localhost:7861`. **Mieltymykset → Lähiverkkopalvelu** · Oletuksena pois käytöstä. Yhdistä HTTPS-yhteydellä käyttöönoton jälkeen.
   Paikallinen palvelu käyttää ensisijaisesti porttia 7861 ja lähiverkkopalvelu porttia 7862, ellet muuta oletuksia. Jos ensisijainen portti on käytössä tai järjestelmän varaama, palvelu valitsee automaattisesti vapaan portin ja näyttää sekä ensisijaisen että käytössä olevan osoitteen. Asetukset säilyvät ennallaan. Seuraavalla käynnistyskerralla palvelu kokeilee ensin alkuperäistä porttia.
   Tarkista käytössä oleva HTTPS-osoite lähiverkkopalvelun asetuksista. MCP käyttää samaa porttia kuin käynnissä oleva paikallinen palvelu. Jos osoite muuttuu, kopioi uusi MCP-osoite asetuksista yhdellä napsautuksella ja päivitä se ulkoisiin asiakasohjelmiin.
2. **Määritä tekoälymalli**. Lisää mallin asetuksissa palveluntarjoaja tai mukautettu OpenAI-yhteensopiva rajapinta, kuten DeepSeek, Claude, GPT, OpenRouter tai OpenCode Go. Varmista konteksti-ikkuna ja tulosteen enimmäispituus, testaa yhteys, tallenna asetukset ja ota ne käyttöön.
3. **Tuo peli ja aloita kääntäminen**. Valitse projektien hallinnassa pelikansio, vedä ohjelmaan `.zip`-arkisto tai käytä alkuperäisen pelin varmuuskopiota. Valitse kohdekieli. Sopiva Ren'Py SDK ladataan projektia luotaessa tarvittaessa. Voit myös ladata sen käsin etukäteen polkuasetuksissa.

<details>
<summary><b>📁 Tietokansion siirto ja pelkkiä rpyc-tiedostoja sisältävien pelien purkuriippuvuudet</b></summary>

<br>

#### Tietokansio
- **Siirrettävä versio**. Jos mukautettua polkua ei ole ja kansio on kirjoitettavissa, tiedot tallennetaan oletuksena samaan kansioon kuin suoritettava tiedosto. Tarkista todellinen polku, pysäytä palvelu ja tallenna täydellinen varmuuskopio erilliseen paikkaan ennen päivitystä.
- **Asennettava versio**. Windowsin ohjattu asennus käyttää oletuksena kansiota `%LOCALAPPDATA%\renpy-translator`. Voit muuttaa sitä asennusohjelmassa ja sovelluksen kohdassa Polkuasetukset → Tietokansio. Ennen sovelluksessa tehtävää siirtoa tallenna varmuuskopio vanhan ja uuden tietokansion sekä asennuskansion ulkopuolelle. Kun asennuspaketti suoritetaan uudelleen, se tunnistaa olemassa olevan version automaattisesti. Valitse **päivitys nykyiseen sijaintiin**, jolloin tietokansio säilyy, tai uusi asennus. Voit valita asennuskielen. Ensimmäisellä kerralla oletuksena on Windowsin näyttökieli tai englanti, jos näyttökieltä ei tueta. Päivityksessä ehdotetaan edellistä valintaa ja asennuksen poistossa käytetään asennuskieltä. Windowsissa tiedot säilytetään oletusarvoisesti asennusta poistettaessa. Vuorovaikutteisessa poistossa voit vahvistaa sovelluksen tietojen, myös projektien ja paikallisten varmuuskopioiden, poistamisen näytetystä kansiosta. Hiljaisessa poistossa tiedot säilytetään aina.

#### Tavukoodin purun riippuvuudet (vain peleille, joissa on pelkkiä rpyc-tiedostoja ilman lähdekoodia)
- Windowsin asennuspakettiin ja siirrettävään ZIP-arkistoon sisältyvät `unrpyc` ja `python-embed`. Niitä kutsutaan vain, jos `.rpyc`-tiedostoa vastaava lähdekoodi puuttuu.
- Kehitysympäristössä tai vanhassa siirrettävässä Windows-versiossa, josta osat puuttuvat, lataa lähdekoodi kohteesta [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), pura se ja nimeä kansio muotoon `tools/unrpyc/`. Jäädytettyyn ajoympäristöön on lisäksi purettava [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) kansioon `tools/python-embed/`. Jos tarvittavia osia puuttuu, ohjelma antaa selkeät asennusohjeet, kun aloitat projektin pelille, jossa on vain rpyc-tiedostoja.

</details>

---

## Kehitys ja tekninen arkkitehtuuri

Lue [kehittäjän aloitusohje](../../CONTRIBUTING.md) ennen osallistumista. Siinä käsitellään eristettyä käynnistystä, kansioiden tehtäviä, [käyttöliittymäkehitystä](../../contributing/ui.md), [testimatriisia](../../contributing/testing.md) sekä [commit-käytäntöjä ja julkaisuja](../../contributing/delivery.md).

**Teknologiat**. Taustapalvelu `FastAPI + SSE + SQLite (Python 3.12)`, käyttöliittymä `Vue 3 + TypeScript + Naive UI + Pinia` ja kolme käyttötapaa tekniikoilla `pywebview + pystray` (ilmaisinalue, työpöytäikkuna ja WebUI selaimessa).

<details>
<summary><b>🛠️ Suorita ja testaa lähdekoodista</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Suoritustilat**. WebUI:n oletusosoite on `http://localhost:7861`, ja sitä voi muuttaa ympäristömuuttujalla `PORT`. Kun käyttöliittymän koodi muuttuu, siirry kansioon `web/` ja suorita `npm run build` uudelleen.

```bash
uv run python run.py              # Ilmaisualueen tila (oletus, avaa käyttöliittymän automaattisesti, kehitystilassa mukana lokikonsoli)
uv run python run.py --mode gui   # Vain työpöytäikkuna (ikkunan sulkeminen lopettaa käyttöliittymän, palvelu jatkaa taustalla)
uv run python run.py --mode web   # Avaa vain selain
uv run python run.py --mode server # Palvelu etualalla (vianmääritykseen)
uv run python run.py --mode stop  # Pysäytä taustapalvelu
```

**Suorita testit**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Alustakohtaiset paketit ja CI-julkaisut</b></summary>

<br>

PyInstaller ei tue ristiinkääntämistä. GitHub Actions (`.github/workflows/build.yml`) rakentaa paketit automaattisesti alustamatriisin mukaan, kun `v*`-tunniste lähetetään tai työnkulku käynnistetään käsin.

```text
renpy-translator-setup-<ver>-windows.exe          Windowsin asennuspaketti (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows-versio ilman asennusta
renpy-translator-<ver>-macos.dmg                  macOS (.app-paketti, arkkitehtuuri julkaisupaketin mukaan)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Yleinen Linux-versio ilman asennusta (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Yleinen Linux-versio ilman asennusta (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Siirrettävä Linux-versio (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Siirrettävä Linux-versio (ARM64)
```

> Versionumero johdetaan automaattisesti tunnisteesta, esimerkiksi `v0.3.0` → `0.3.0`. Käsin käynnistetty testikoonti käyttää paikkamerkkiä `dev`.

**Paikallinen paketointi (Windows)**

Valmistele `staging/tools/unrpyc` ja `staging/tools/python-embed` puhtaalla koontityöalueella. Älä kokoa paketteja siirrettävän version kansiossa, jossa on käyttäjäprojekteja, asetuksia tai lokeja. Luo ensin asennuspaketti ja lisää sen jälkeen analysointikomponentit siirrettävään ZIP-arkistoon. Katso kaikki riippuvuudet ja alustakohtaiset vaiheet [koontityönkulusta](../../.github/workflows/build.yml).

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Linuxin työpöytäikkunan riippuvuudet**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` on määritetty asentumaan automaattisesti `.deb`- ja `.rpm`-paketeissa. Jos työpöytäriippuvuudet puuttuvat, voit käyttää etualalla toimivaa palvelua ja selainta.

</details>

<details>
<summary><b>🏗️ Ydinsuunnittelu, projektin hakemistopuu ja tietokantataulut</b></summary>

<br>

#### Ydinsuunnittelu
- **Erillinen käyttöliittymä ja taustapalvelu** · FastAPI REST + SSE. Jokainen ikkuna näyttää tehtävien etenemisen ja mallin vastauksen reaaliajassa yhden SSE-yhteyden kautta. Kun yhteys palautuu, tallennetut tapahtumat haetaan lähettämättä pyyntöjä mallille uudelleen.
- **Jatkuva toiminta ilmaisinalueella**. Palvelu, työpöytäikkuna ja selain ovat erillisiä prosesseja. Taustatehtävät jatkuvat, vaikka kaikki käyttöliittymät suljettaisiin.
- **Tehtävien pysyvä tallennus**. Tehtävät ja tapahtumavirta tallennetaan tiedostoon `data/app.db`. Sivun päivityksen ja yhteyden palauttamisen jälkeen historia näytetään automaattisesti. Keskenään ristiriitaisia tehtäviä ei voi ajaa rinnakkain. Peruutustilat yhdenmukaistetaan niin, ettei `cancelled`-tilaa merkitä virheellisesti `failed`-tilaksi.
- **SQLite-eristys**. Jokaisella projektilla on oma `project.db`. WAL-tila ja instanssikohtainen uudelleensisäänpääsyn salliva lukko sarjallistavat samanaikaisen luku- ja kirjoituskäytön. Käännökset tallennetaan yksitellen.
- **Virhediagnostiikka**. Käyttöliittymä näyttää virheet. Sovellusloki tallentaa kontekstin niin, että arkaluonteiset tiedot on peitetty, ja diagnostiikkapaketin voi viedä tarvittaessa.
- **Tietojen juurihakemiston määritys**. `rt_home` käyttää järjestystä `RT_HOME` → alustakohtainen polkuosoitin → ohjelman vieressä oleva polkuosoitin → kirjoitettava siirrettävän version kansio tai alustan tietokansio.

#### Projektin rakenne

```text
renpy-translator/
├── run.py                     # Yhteinen käynnistyspiste (tray/gui/web/server/stop)
├── renpy-translator.spec      # PyInstaller-paketointimääritykset, joissa on kommentit viiveellä ladattavien osien luettelossa
├── installer/                 # Inno-skripti, RPM-määritys, työpöytätiedosto ja kuvakkeiden luonti
├── .github/workflows/         # Monialustainen CI-koonti, jonka savutesti kattaa health/deep-tarkistukset ja viiveellä ladattavat riippuvuudet
├── tests/                     # pytest-testit viennin korjaukselle, erien uusintayrityksille ja tietosiirron ennakkotarkistukselle
├── server/                    # FastAPI-taustapalvelu
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Tehtävähistoria, eteneminen, vahvistukset, peruutus ja keskinäinen poissulkeminen
│   ├── mcp_service/           # MCP-yhteyskerros (Streamable HTTP @ /mcp ja valitut tai kaikki työkalut)
│   └── api/                   # REST-reitit (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Vue 3-, Vite-, TS- ja Naive UI -käyttöliittymä
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Puhdas sovelluslogiikka ilman käyttöliittymäriippuvuutta
│   ├── db/                    # Projektitietokanta, jossa on tallennusrajapinnat perustauluille, sisällölle, hahmoille, sanastolle, upotetulle tekstille, päivityksille ja kaavioille
│   ├── database.py            # db-paketin julkisivu (from db import ProjectDatabase)
│   ├── translator.py          # Tekoälykäännöksen julkisivu erille, yksittäisille kohteille, nimille ja analyysille
│   ├── llm_client.py          # OpenAI-yhteensopiva asiakasohjelma, jossa on uusintayritykset ja virheluokittelu
│   ├── prompts.py / prompt_data.py   # Kehotepohjat ja staattinen viiteaineisto
│   ├── token_budget.py        # Yhtenäinen tokenbudjetin laskenta erille, kontekstille ja tulosteen enimmäiskoolle
│   ├── translation_service.py # Käännöstyön ohjaus, mukaan lukien erät, konteksti ja tietokantatallennus
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Juonenkulun staattinen analyysi, mukaan lukien haarat, kohtaukset ja dynaamisten hyppyjen rekonstruointi (kokeellinen)
│   ├── scene_builder.py / scene_composer.py   # Juonikaavion luonti ja kohtausten pikkukuvien koostaminen Pillow'lla
│   ├── render_sandbox.py      # Hiekkalaatikko Ren'Py-moottorilla renderöintiin (erityisen kokeellinen)
│   ├── ai_screener.py         # Upotetun tekstin tekoälytarkistus
│   ├── source_tree.py         # Lähdekoodipuun välimuisti, jotta I/O voidaan käyttää uudelleen esikarsinnassa ja tarkassa arvioinnissa
│   ├── embedded_strings.py    # Upotetun tekstin poiminta ja merkintä
│   ├── rt_home.py             # Tietojen juurihakemiston määritys
│   ├── proc_registry.py       # Aliprosessirekisteri, joka sulkee kokonaiset prosessipuut ohjelman sulkeutuessa irrallisten prosessien ehkäisemiseksi
│   ├── services/              # Palvelukerros projektien luomiseen, päivitykseen, vientiin, nimiin, upotettuun tekstiin sekä juoni- ja suhdekaavioihin, ja yhteinen työnkulun ohjaus game_pipeline-moduulissa
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Käyttäjätiedot (ei viedä versionhallintaan)
```

#### Tietokantataulut

| Taulu | Kuvaus |
| :--- | :--- |
| `project_meta` | Projektin metatiedot avain-arvopareina |
| `dialogues` | Vuoropuhelun käännökset ja niiden label-kohdistus |
| `ui_texts` | Käyttöliittymätekstien käännökset |
| `characters` | Hahmotiedot, kuten nimi, profiili ja repliikkien määrä. Pääavain on `id`. |
| `glossary` | Sanasto |
| `embedded_candidates` | Upotetun tekstin ehdokkaat ja tallennetut tekoälypäätökset |
| `story_nodes` / `story_edges` | Juonikaavion kohtaussolmut ja hyppy-yhteydet (kokeellinen) |
| `story_scenes` / `story_scene_edges` | Kohtauskortit, pikkukuvaehdokkaat ja niiden kohdistus (kokeellinen) |
| `char_relations` / `char_avatars` | Hahmojen suhteet ja muotokuvat (kokeellinen) |
| `data/app.db: jobs / job_events / settings` | Tehtävät, tapahtumavirta ja yleiset asetukset |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Ajoitetut tehtävät, LLM-kutsujen historia ja päivittäinen käyttö |

</details>

---

## Kiitokset, lisenssi ja vaatimustenmukaisuus

Projekti julkaistaan **MIT-lisenssillä** (katso [LICENSE](../../LICENSE)). Erityiskiitos seuraaville avoimen lähdekoodin projekteille.

- **[Ren'Py](https://github.com/renpy/renpy)** ([virallinen verkkosivusto](https://www.renpy.org/)). Työkalu käyttää projektin SDK:ta käännöspohjien luomiseen ja vietyjen pelien ajamiseen. Lisenssi on pääosin MIT, ja osa komponenteista on LGPL-lisensoitu. Tekijänoikeus kuuluu Tom Rothamelille ja muille osallistujille. Työkalu ei jakele SDK:ta, vaan ohjaa sovelluksessa lataamaan sen viralliselta verkkosivustolta.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. Tavukoodin purkutyökalu `.rpyc`-tiedostoille (MIT-lisenssi, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Jakelupaketit sisältävät koko lisenssitekstin tiedostossa `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (PSF-lisenssi, `tools/python-embed/LICENSE.txt`). Sisältyy vain Windows-jakelupaketteihin, joissa sitä käyttää tavukoodin purun aliprosessi jäädytetyssä ajoympäristössä.

> [!CAUTION]
> **Varmista seuraavat asiat ennen käyttöä**
> 1. Työkalu on tarkoitettu vain **opiskeluun, tutkimukseen ja henkilökohtaiseen käyttöön**. Käännä vain pelejä, joihin sinulla on lailliset oikeudet tai joiden kääntämiseen alkuperäinen tekijä on antanut nimenomaisen luvan. Älä käytä sitä oikeuksia loukkaavaan jakeluun tai kaupalliseen tarkoitukseen.
> 2. Varmuuskopioi alkuperäisen pelin tiedostot mielellään ennen kääntämistä tai version päivittämistä.
> 3. Käyttämällä työkalua vahvistat lukeneesi ja hyväksyneesi alla olevan täydellisen vastuuvapauslausekkeen ja vastaat itse käytöstä ja sen oikeudellisista seurauksista.

<details>
<summary><b>📜 Avaa täydellinen vastuuvapauslauseke (9 täydellistä oikeudellista kohtaa)</b></summary>

<br>

#### 1. Työkalun käyttötarkoitus
Työkalu (Ren'Py-pelikäännin) on tarkoitettu ainoastaan **opiskeluun, tutkimukseen ja henkilökohtaiseen käyttöön**. Työkalun tarkoitus on auttaa käyttäjiä kääntämään pelejä, **joihin heillä on lailliset oikeudet** tai **joiden kääntämiseen alkuperäinen tekijä on antanut nimenomaisen luvan**.

#### 2. Käyttäjän vastuu
Työkalun käyttäjien on noudatettava seuraavia ehtoja.
- **Noudata paikallisia lakeja ja määräyksiä**. Varmista, että käyttösi on maasi ja alueesi lakien ja määräysten mukaista.
- **Kunnioita immateriaalioikeuksia**. Käännä vain pelejä, joihin sinulla on lailliset oikeudet tai lupa.
- **Hanki laillinen lupa**. Varmista ennen minkään pelin kääntämistä, että olet saanut alkuperäisen tekijän tai tekijänoikeuden haltijan nimenomaisen luvan.
- **Vastaa käytöstäsi**. Käyttäjä kantaa täyden vastuun kaikista työkalun käytöstä aiheutuvista seurauksista.

#### 3. Lakien noudattaminen
Huomaa, että seuraaviin aiheisiin sovellettavat lait vaihtelevat maittain ja alueittain.
- **Tekijänoikeuslaki**. Käännösoikeus kuuluu tekijänoikeuteen. Luvaton kääntäminen voi loukata tekijänoikeutta.
- **Sisältösääntely**. Digitaalisen sisällön levittämistä koskevat säännöt vaihtelevat maittain.
- **Digitaalinen tekijänoikeus**. Esimerkiksi DMCA-laissa on digitaalista sisältöä koskevia erityissäännöksiä.
- **Vientivalvonta**. Tietty sisältö voi kuulua vientivalvontasäännösten piiriin.

**Käyttäjä vastaa alueensa sovellettavien lakien ja määräysten tuntemisesta ja noudattamisesta.**

#### 4. Kehittäjien vastuuvapaus
Työkalun kehittäjät ilmoittavat seuraavaa.
- He **eivät tuota, tallenna eivätkä levitä** pelisisältöä.
- **He eivät kannusta oikeuksien loukkaamiseen missään muodossa eivätkä tue sitä.**
- **He eivät ota oikeudellista vastuuta käyttäjien toiminnasta.**
- **He eivät vastaa työkalun käytöstä johtuvista välittömistä tai välillisistä menetyksistä.**
- **He pidättävät oikeuden muuttaa, päivittää tai lopettaa työkalun milloin tahansa.**

#### 5. Tekijänoikeusilmoitus
- Ren'Py-moottorin tekijänoikeus kuuluu taholle [Tom Rothamel](https://www.renpy.org/)
- Työkalu on ainoastaan kääntämisen apuväline, eikä sillä ole tekijänoikeutta mihinkään peliin.
- Käännettyjen pelien tekijänoikeus kuuluu alkuperäiselle tekijälle.
- Käyttäjän tulee kunnioittaa alkuperäisen tekijän immateriaalioikeuksia ja työtä.

#### 6. Kielletty toiminta
Työkalua ei saa käyttää seuraaviin tarkoituksiin.
- Tekijänoikeudella suojattujen teosten luvaton kääntäminen
- Luvattomien käännösten levittäminen
- Muiden immateriaalioikeuksien loukkaaminen
- Laittoman sisällön levittäminen
- Mikä tahansa muu lainvastainen toiminta

#### 7. Vastuuvapauslauseke
**Työkalu toimitetaan sellaisenaan, ilman nimenomaisia tai oletettuja takuita. Kehittäjät eivät missään oloissa vastaa seuraavista.**
- Välittömät, välilliset, satunnaiset, erityiset, rangaistusluonteiset tai seurannaisvahingot
- Paikallisten lakien rikkomisesta aiheutuvat seuraukset
- Tekijänoikeuksien loukkaamisesta johtuvat vaatimukset

#### 8. Käyttö merkitsee hyväksymistä
Käyttämällä työkalua vahvistat seuraavat asiat.
- Olet lukenut ja ymmärtänyt kaikki vastuuvapauslausekkeen ehdot ja hyväksyt ne.
- Vahvistat, että työkalun käyttö on sallittua alueellasi.
- Sitoudut noudattamaan kaikkia sovellettavia lakeja ja määräyksiä.

#### 9. Sovellettava laki
Vastuuvapauslausekkeen tulkintaan ja täytäntöönpanoon sovelletaan kehittäjien kotipaikan lakia. Riidat ratkaistaan sovinnollisesti neuvottelemalla.

*Lopuksi muistutus: kunnioita pelinkehittäjien työtä ja tue laillisia pelijulkaisuja. Noudata paikallisia lakeja ja määräyksiä ja kunnioita immateriaalioikeuksia. Työkalu on vain opiskeluun ja tutkimukseen. Älä käytä sitä kaupallisiin tarkoituksiin.*

</details>

---

## 💝 Tue kehitystä

Työkalu on maksuton ja avointa lähdekoodia. Kolmansien osapuolten mallien käytöstä voi koitua kuluja. Jos työkalu on säästänyt paljon käännöstyötä, voit antaa projektille **Star**-merkinnän tai tarjota tekijälle kahvit jollakin alla olevista tavoista. Jokainen tuenosoitus auttaa toteuttamaan uusia ominaisuuksia ja korjaamaan virheitä.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Anna projektille Star-merkintä!" width="660">
</a>

<sub>🐳 Tukikuva on peräisin kohteesta <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>. Dafeiyun README-tukikuvapalvelu nostaa tasoa automaattisesti GitHub-tähtien määrän mukaan. Voit lisätä tukikuvan omaankin repositorioosi.</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Tue minua Afdianissa"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Alipayn maksukoodi" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="WeChat Payn maksukoodi" height="320"> |

</div>
