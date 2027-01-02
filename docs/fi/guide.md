# Ren'Py-käännöstyökalu · Käyttöopas

[README](README.md) · [Lataa](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

**Tuonti**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

ZIP voi sisältää kansioita, pelin ZIP-tiedoston tai APK:n ja sen RPA-tiedostot. Voit valita myös erilliset RPA-tiedostot pääpaketin kanssa. Jos pelejä tai alustoja löytyy useita, pura ulompi ZIP ja valitse yksi versio.

Kohdealustan saman version alkuperäinen paketti (valinnainen) · ZIP / APK / XAPK / APKS

**Vienti**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Kokeellinen)

Tuo Ren'Py-käännöstyökalulla pelikansio tai ZIP-tiedosto paikalliseen projektiin, tarkista käännökset ja vie pelistä testattava kopio.

> Tuo vain pelejä, joihin luotat ja joiden käsittelyyn sinulla on lupa. Mallille lähetettävät pyynnöt voivat sisältää lähdetekstiä, käännöksiä ja kontekstia, ja niistä voi aiheutua kuluja. Kokeile kääntää ensin pieni määrä tekstiä.

**Ensimmäinen käyttökerta**　Valitse ohjelmiston kieli kohdasta ”Asetukset” ja testaa yhteys kohdasta ”Mallimääritykset”. Sivun otsikon vieressä oleva ”?” avaa vastaavan luvun. Kuvakaappaukset ovat vain suuntaa-antavia, ja painikkeiden tekstit voivat poiketa omasta versiostasi.

Mallimääritykset → Uusi projekti → Nimet ja hahmot → Käyttöliittymämerkkijonot → Dialogit → Fonttimääritykset → Pelin vienti

**Muut kielet · Languages**

[English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Mallimääritykset

Aloitussivu → Asetukset → Mallimääritykset

![Mallimääritykset](../screenshots/07-settings.png)

Valitse palveluntarjoaja tai mukautettu yhteensopiva päätepiste, syötä avain ja mallin tunnus sekä tarkista konteksti-ikkuna ja suurin tulosteen pituus. Testaa yhteys, tallenna määritys ja ota se käyttöön.

Napsauttamalla ”Hae malliluettelo” voit lukea tilillesi käytettävissä olevat mallit verkosta ja yhdistää ne avattavaan valikkoon. Toiminto lukee vain malliluettelon eikä lähetä käännettävää sisältöä. Alustoilla, joissa on paljon malleja, kuten SiliconFlow ja OpenRouter, voit hakea luettelon verkosta ja valita mallin. Valitsemalla ”Mukautettu OpenAI-yhteensopiva päätepiste” voit syöttää Base URL -osoitteen ja mallin tunnuksen käsin, jolloin erityisten yhdyskäytävien yhteensopivuus säilyy.

- **Konteksti-ikkuna** Mallipalvelun tarjoama ikkunan kokonaiskapasiteetti (1 K = 1 024 tokenia, 1 M = 1 048 576 tokenia). Paikallisilla malleilla syötä todellinen ladattu arvo.
- **Suurin tulosteen pituus** Yksittäisen pyynnön suurin sallittu tulosteen tokenmäärä (mukaan lukien palveluntarjoajan kiintiöön laskema ajattelun kulutus). Arvo rajoittaa tuottamista ja ohjaa dynaamista eräkokoa.
- Ajattelusisältö lasketaan suurimpaan tulosteen pituuteen, ja kaikki käännös- ja tarkistustoiminnot noudattavat tätä asetusta.

Lisäasetuksissa voit säätää lämpötilaa ja ajattelutilaa. Nimenomainen välimuisti on oletuksena pois käytöstä ja toimii vain joillakin palveluosoitteen ja mallin yhdistelmillä. Välimuistiin kirjoittaminen tai tietojen säilyttäminen siellä voi olla maksullista.

Kun vaihdat palveluntarjoajaa tai mallia, tarkista kapasiteetti ja yksikköhinnat uudelleen. Vanhojen mallien konteksti-ikkuna muunnetaan K-arvoista tokeneiksi. Vanhoissa versioissa arvo 1000 tarkoitti, ettei tulosteen rajaa ollut määritetty, ja päivityksen jälkeen kenttä jätetään tyhjäksi, joten se on täydennettävä todellisen kapasiteetin mukaan. Uusissa määrityksissä arvon 1000 voi syöttää nimenomaisesti.

Aktiivinen määritys koskee kaikkia projekteja. SDK ja datakansio käsitellään luvussa 2, MCP-integraatio luvussa 16 ja käyttötilastot luvussa 19.

## 2. Polkuasetukset

![Polkuasetukset](../screenshots/11-paths.png)

### Ren'Py SDK

Projektia luotaessa, päivitettäessä ja vietäessä sovellus etsii SDK-version, joka vastaa tarkasti pelin moottoriversiota, ja lataa sen, jos se puuttuu. Jos tarkkaa versiota ei ole saatavilla, käytetään saman pääversion uusinta julkaisua ja tästä kerrotaan tehtävälokissa. SDK asennetaan aina datakansion tools/-hakemistoon.

### Datakansio

Tänne tallennetaan projektit, määritykset, lokit, vientitiedostot ja niin edelleen. Odota ennen siirtoa, että tehtävät ovat valmistuneet, tallenna täydellinen kopio ja valitse tyhjä kansio. Älä sulje palvelua siirron aikana. Ulkoisen alkuperäisen pelin varmuuskopion sijainnin vaihtaminen ei siirrä vanhoja varmuuskopioita.

Ennen ohjelmiston päivitystä vie projektipaketti, sulje taustapalvelu ja kopioi koko datakansio. Tallenna myös ulkoiset pelivarmuuskopiot. Jos palaat vanhaan versioon, avaa päivitystä edeltävä kopio vanhalla ohjelmaversiolla ja säilytä uudessa versiossa syntyneet käännökset erikseen.

> Säilytä ennen siirtoa täydellinen varmuuskopio vanhan ja uuden kansion ulkopuolella ja varaa lisätilaa koko datalle. Ohjelma kopioi ja tarkistaa tiedostot ensin ja poistaa yhtenevät vanhat kopiot vasta, kun vaihto on onnistunut. Itse ohjelmiston päivitys ei vaadi manuaalista siirtoa.

## 3. Projektien hallinta

![Projektien hallinta](../screenshots/01-projects.png)

Tallenna muutokset ja sulje projektin välilehdet kaikissa ikkunoissa ennen projektin korjaamista tai päivittämistä.

Aloitussivulla voit hallita projekteja, määrittää malleja sekä tarkastella käyttötilastoja ja sovelluslokeja. Aloitussivun Projektit-kohdasta voit avata useita projekteja samanaikaisesti ja käsitellä kutakin omalla välilehdellään.

Voit tarkastella kahta projektia rinnakkain vetämällä toisen välilehden ulos ikkunasta. Jos uuden ikkunan avaaminen epäonnistuu, alkuperäinen välilehti pysyy auki. Välilehti seuraa hiiren osoitinta vetämisen aikana.

Projektit käyttävät oletuksena yleistä mallia. Voit valita eri määrityksen projektin kohdasta ”Käännöstila”. Jos poistat sen, valitse uusi ennen seuraavien pyyntöjen lähettämistä.

Siirrä projektin välilehti vetämällä se toisen ikkunan välilehtipalkkiin. Lisäikkuna sulkeutuu automaattisesti, kun siirrät tai suljet sen viimeisen välilehden. Paikalliset luonnokset tallentuvat automaattisesti. Siirrä muutokset projektiin valitsemalla Tallenna. Valitse projektikirjastossa Luonnos · Vie. Saat myös projektia poistaessa säilyttämäsi luonnokset. Lähiverkossa luonnokset säilyvät vain nykyisen selainistunnon ajan.

Projektipaketti tallentaa käännöstyön, alkuperäisen pelin varmuuskopiota käytetään korjaamiseen tai uuden projektin luomiseen, ja vietyä peliä käytetään koeajoon. Ne eivät korvaa toisiaan.

### Uusi projekti

![Uusi projekti](../screenshots/08-new-project.png)

Kun luot uuden projektin, valitse yksi 41 kohteesta. Oletuskohde seuraa käyttöliittymän kieltä, ja sen voi määrittää myös asetuksissa. Jos haluat kääntää pelin toiselle kielelle, luo uusi projekti alkuperäisestä pelistä.

Valitse alkuperäisen pelin juurikansio, jossa on game/-alikansio, ZIP-tiedosto tai alkuperäisen pelin varmuuskopio. Olemassa olevan projektipaketin voi tuoda projektikirjastosta. Luotaessa ohjelma purkaa .rpa-paketit tarvittaessa, kutsuu unrpyc-ohjelmaa .rpyc-tiedostoille, joista puuttuu lähdekoodi, ja luo sitten Ren'Py SDK:lla käännösmallit sekä tuo ne SQLite-tietokantaan. Windows-julkaisupaketti sisältää dekompilointikomponentit.

Jos projektia luotaessa tai päivitettäessä taustalla löytyy aiempi käännös, vahvistusikkuna avautuu uudelleen.

Projektia luotaessa ja päivitettäessä sovellus tunnistaa kaikkien 41 kohdekielen yleiset vaihtoehtoiset nimet. Esimerkiksi `chinese` ja `schinese` tarkoittavat yksinkertaistettua kiinaa. Jos ”Aiemmat käännökset löytyivät” näyttää yhden selvästi tunnistetun kohdekielen käännöksen, valitse **Tuo aiemmat käännökset**, **Poista käännös ja käännä uudelleen** tai **Peruuta**.

Jos käännöksiä on useita, esikatsele niitä, merkitse haluamasi ja valitse **Tuo valitut käännökset**. Jos kyseessä on alueellinen kielimuoto tai tuntematon tunnus, vahvista ensin käännöksen käyttö nykyiselle kohdekielelle. Jos selvää vastaavuutta ei löydy, valitse **Ohita tuonti**. Jos lähdetekstin sisältävät kommentit puuttuvat, sovellus palauttaa pelin käännöspohjiin täsmäävien repliikkien käännökset.

Poisto on mahdollista vain, jos kansio kuuluu selvästi kohdekielen käännökselle. Vain tämä käännös poistetaan pelin kopiosta ja pohjat luodaan uudelleen. Alkuperäinen peli, muut kieliversiot ja projektin käsin tehdyt käännökset säilyvät. Maksullisia pyyntöjä ei lähetetä automaattisesti.

Lähdekielen tunnistuksen korjaaminen ei muuta käännöksen kohdetta. Version päivitys, korjaus ja tuotu projektipaketti säilyttävät projektin alkuperäisen kohteen. Projektien välinen tuonti on mahdollista vain, kun kohteet ovat samat, eikä yksinkertaistetun ja perinteisen kiinan projekteja voi tuoda suoraan toisiinsa. Jos vanhassa projektissa on tunnistamaton käännöskerros, varmuuskopioi se ensin ja tarkista sitten olemassa olevien käännösten kieli projektin kielipaneelista. Vahvistus ei muunna olemassa olevia käännöksiä.

### Pelivarmuuskopiot

”Pelivarmuuskopiot” tallentaa alkuperäiset pelitiedostot ennen käsittelyä. ”Vie projektipaketti” tallentaa käännösprojektin, eikä alkuperäisen pelin varmuuskopiota viedä projektipaketin mukana.
Varmuuskopioinnin voi ottaa käyttöön erikseen projektin luontia ja päivitystä varten. Varmuuskopio on pakkaamaton ZIP, joka vie suunnilleen pelin verran tilaa, ja ZIP-tiedoston lähettäminen vaatii lisäksi tilapäistä tilaa purkamiseen.
Oletussijainti on datakansion backups/originals, ja sen voi vaihtaa ulkoiseen kansioon. Sijainnin vaihtaminen ei siirrä olemassa olevia ulkoisia varmuuskopioita.
Sama arkisto säilytetään vain kerran. Jos projektin luonti tai päivitys jäi kesken, valmiit varmuuskopiot löytyvät kohdasta ”Yhdistämättömät”.

- Vanhassa projektissa voit napsauttaa ”Lisää projektille varmuuskopio”, valita projektin ja antaa saman version alkuperäisen pelin kansion tai ZIP-tiedoston.
- ”Korjaa projekti” valitsee ensisijaisesti yhdistetyn varmuuskopion ja tarkistaa sen SHA-256-tarkistussumman ennen käyttöä. Voit myös valita ”Luo projekti varmuuskopiosta”. Varmuuskopion tarkistus ja purku näyttävät käsitellyn ja koko tietomäärän.
- Projektin poistaminen säilyttää alkuperäisen pelin varmuuskopion. Oletuksena säilytetään kaksi uusinta historiallista versiota, ja vanhemmat merkitään ”Siivottavissa oleva historia” -merkinnällä. Tarkista ennen siivousta kaikki yhdistetyt projektit, valitse poistettavat varmuuskopiot ja vahvista poisto. Alkuperäisen pelin varmuuskopion poistaminen ei poista käännöksiä.
- Jos varmuuskopion tarkistus epäonnistuu, voit toimittaa alkuperäisen pelin uudelleen. Jos lähteessä on symbolisia linkkejä tai hakemistoliitoksia, säilytä oma kopiosi ja poista varmuuskopiointi käytöstä tällä kertaa.

### Projektien hallinta

Taustatehtävät jatkuvat, vaikka palaisit aloitussivulle tai sulkisit projektin välilehden. Tallenna muutokset ja sulje projektin välilehti ennen kuin päivität projektin, nimeät sen uudelleen tai poistat sen.

| Painike | Kuvaus |
|---|---|
| Avaa | Avaa projektin omalla välilehdellään tai siirtyy jo avoimelle välilehdelle |
| Nimeä uudelleen | Muuta projektin nimeä, kohdekieli ei muutu |
| Päivitä versio | Päivitä projekti paikallaan, kun pelistä julkaistaan uusi versio (katso luku 12) |
| Korjaa projekti | Päivitä vanha projekti alkuperäisestä pelistä ohjelmiston päivityksen jälkeen säilyttäen olemassa olevat käännöstiedot |
| Vie | Vie projektipaketti (varmuuskopiointia tai siirtoa varten, voit toisella koneella käyttää ”Tuo projekti” -toimintoa) |
| Poista | Poista projektin tiedot (alkuperäiseen peliin ei kosketa) |

## 4. Nimet ja hahmot

![Nimet ja hahmot](../screenshots/02-names.png)

Nimien kääntäminen ja hahmoanalyysi käyttävät projektin termejä sekä dialogista että käyttöliittymästä. Vain sisäänrakennettu käyttöliittymätekstien malli jätetään pois.

Nimiä ja hahmoanalyysia voi täydentää vähitellen, eikä käännöstä tarvitse aloittaa vasta, kun kaikki hahmot ovat valmiita. Aseta ensin päähahmojen käännetyt nimet, niin epäjohdonmukaisuudet vähenevät.

- **Käsittele hahmot erissä**　Valitse käsiteltävät hahmot, napsauta yläreunan ”Käännä valitut (määrä)” -painiketta ja valitse käännä ja analysoi, vain nimien käännös tai vain analyysi. Otsikon valintaruutu koskee vain tätä sivua, ja vieressä olevasta avattavasta valikosta voi valita ”Valitse kaikki suodatustulokset”. Hahmoja, joilla ei ole näyttönimeä, ei voi valita. Valinnat säilyvät sivun vaihtuessa, mutta haun tai suodattimien muuttaminen tyhjentää ne. Napsauta ”Tyhjennä valinnat” tai paina Esc palataksesi koko valikkoon. Erätoiminnot täyttävät vain puuttuvat tiedot, ja jo täytetyt käännetyt nimet, ”Säilytä alkuperäinen nimi” -asetukset ja olemassa olevat profiilit säilytetään.

- **Tyhjennä käännös**　Tyhjentää valittujen hahmojen käännetyt nimet, mukaan lukien käsin tehdyt käännökset. Alkuperäisen nimen säilytyskytkin, analyysi ja olemassa olevat dialogikäännökset pysyvät ennallaan.
- **Tyhjennä analyysi**　Tyhjentää valittujen hahmojen analyysiprofiilit. Käännetyt nimet ja olemassa olevat dialogikäännökset pysyvät ennallaan.

Valitse kaikki samannimisen ryhmän jäsenet ennen käännöksen tyhjentämistä.

**Mahdollinen huomautus**　Suodata tallennetut nimet tarkistaaksesi muuttujien selitykset. Merkittyjä uusia nimiä ei tallenneta eikä käännetä automaattisesti uudelleen.

**Käännösten tarkistus**　Sivuilla Nimet ja hahmot, Käyttöliittymämerkkijonot ja Dialogi tarkistetaan vain käännetyt kohteet. Yleiskatsaus näyttää tarkistusta vaativien kohteiden määrän. Korjaa ja tallenna käännös tai ohita varoitukset ja vihjeet. Virheitä ei voi ohittaa. Alkutekstin tai käännöksen muutos käynnistää uuden tarkistuksen. Valitse kohteet ja vahvista ”Käännä uudelleen tekoälyllä”. Toiminto luo vain luonnoksen. Se voi olla maksullinen. Ennen vientiä tehdään vielä turvatarkistus.

### Säilytä alkuperäinen nimi

Säilytä jo täytetyt käännetyt nimet. Yhdistetyt dialogit ja merkkijonot noudattavat tätä kytkintä. Vanhoissa projekteissa voit vahvistaa yhteydet kohdassa ”Nimiyhteyksien tarkistus”.

Uudet käännetyt dialogit ja käyttöliittymämerkkijonot yhdistetään nimiin, jotka sovellus pystyy tunnistamaan yksiselitteisesti. Kun käännettyä nimeä muutetaan tai kytkintä vaihdetaan, yhdistetty teksti päivittyy. Jos vaihdat nimen lempinimeksi yhdessä paikassa, voit säilyttää siinä oman kirjoitusasun. Jos olet jo vienyt pelin, vie se uudelleen nähdäksesi muutoksen.

Käännetty nimi on sama kuin alkuperäinen → Muunna vanhan version ”Säilytä alkuperäinen nimi” -asetukset

Valitse suodatuksen jälkeen vain ne hahmot, jotka haluat muuntaa, ja jätä pois käsin syötetyt samannimiset arvot, jotka haluat säilyttää. Vahvistus tyhjentää nämä arvot, ottaa ”Säilytä alkuperäinen nimi” -asetuksen käyttöön ja yhdistää koko projektin olemassa olevat käännökset.

### Nimiyhteyksien tarkistus

Oletusarvoisesti sovellus suodattaa pienillä kirjaimilla kirjoitetut yleissanat kuten `you` ja `woman` ennen samannimisten hahmojen tarkistusta. Jos kirjoitusjärjestelmässä ei erotella isoja ja pieniä kirjaimia, sovellus tarkistaa kielen puhuttelumuodot ja sanarajat.

Vain käännöksessä esiintyvä yleisnimitys ei oletusarvoisesti käynnistä rivin tarkistusta. Sovellus tunnistaa virkkeen alussa olevat pronominit myös seuraavan tekstin perusteella. Jos nimitys on hahmon nimi, merkitse se erisnimeksi.

Eräät vain käännöksessä esiintyvät kuvaukset, ammatit ja medianimitykset ryhmitellään hahmoittain. Tarkista esimerkit ja vahvista automaattitila rivikohtaista tarkistusta varten. Voit suodattaa odottavia rivejä hahmon mukaan. Yksiselitteinen käännös voi tuottaa linkitysehdotuksen yleissanalle tai artikkelin kirjainkoon poiketessa. Tarkista ehdotus ennen vahvistamista. Vain käännöksessä esiintyvät tunnetut nimet korostetaan oranssilla tarkistusta varten.

Uusia nimiehdokkaita etsiessään sovellus suodattaa pois yleiset funktiosanat, kokonaan isoilla kirjaimilla kirjoitetut huudahdukset ja yleisluonteiset nimitykset. Saksan kielessä ja kirjoitusjärjestelmissä, joissa ei erotella isoja ja pieniä kirjaimia, sovellus ei päättele nimiä kirjainkoon perusteella. Kohdassa ”Hahmot ja puhuttelumuodot” se erottaa lähdekielen perusteella ammattinimikkeet muista puhuttelumuodoista ja yleisluonteisista nimityksistä. Pronomineja ja ryhmien nimityksiä ei luokitella ammattinimikkeiksi.

Yleiskatsauksesta pääset suoraan kohteisiin, jotka vaativat arviointia. Jos useat hahmot saavat nimensä samasta muuttujasta, voit määrittää kohdassa ”Hahmot ja puhuttelumuodot”, kenen käännettyä nimeä tekstissä käytetään, ja hahmot pysyvät silti erillisinä.

1. Valitse kohdassa **Suoraan yhdistettävät** vasemmalta lause, niin oikealla voit verrata lähdetekstiä, nykyistä käännöstä ja yhdistämisen tulosta. Kun vahvistat yhden, siirryt automaattisesti seuraavaan.
2. Katso kohdassa **Vaatii arviointia** syy ja konteksti. Jos nimi todella viittaa hahmoon, napsauta **Yhdistä manuaalisesti**, valitse hahmo ja kirjoita lauseessa todellisuudessa esiintyvä nimi. Esiintymä täytyy valita vain, kun sama pätkä esiintyy useammin kuin kerran. Tallennus korvaa tämän lauseen kaikki yhteydet. Tavallisille sanoille tai lempinimille, joita et halua yhdistää, voit napsauttaa **Ohita tämä lause**.
3. **Suositellaan ohitettavaksi** kokoaa kohteet, jotka tekoäly tunnisti suurella varmuudella tavallisiksi sanoiksi, pronomineiksi tai poisjätöiksi. Valitse kohteet ja napsauta **Ohita valitut**. **Ristiriitoja löytyi** kokoaa epäillyt virheelliset käännökset tai virheelliset yhteydet, jotka on tarkistettava ennen päätöstä.
4. **Muut vihjeet** sisältää tekstin, joka ei osu yhteenkään tunnettuun hahmoon. **Käsitellyt**-kohdassa voit tarkistaa yhdistetyt ja ohitetut lauseet, ja ”Poista yhteys ja ohita” palauttaa tallennetun käännöksen.

Valitse kohdassa ”Käsitellyt” kohteita useilta sivuilta ja napsauta ”Kumoa valitut”, jolloin yhteydet poistetaan ja tallennettu käännös palautetaan, mutta hahmotaulukon käännettyjä nimiä ei muuteta.

Suodata kohdassa **Käsitellyt** tila **Ohitettu**, valitse lauseet ja napsauta **Kumoa ohitus**. Jos aiempi yhteys on yhä voimassa eikä teksti ole muuttunut, aiempi yhteys palautetaan. Jos vanhempi versio ei tallentanut yhteyksiä, hahmo ei ole enää voimassa tai teksti on muuttunut, säilytä nykyinen teksti ja täsmäytä nimet uudelleen.

Rivien valinnat säilyvät sivun vaihtuessa. Otsikon valintaruutu koskee vain tätä sivua, ja sen vieressä oleva ”Valitse kaikki suodatustulokset” kattaa kaikki sivut. Tarkista ennen tekoälytarkistuksen aloittamista lähetettävä määrä, olemassa olevien tulosten käsittelytapa ja lisäasetusten tokenbudjetti. Nimien tarkistus voi joko luoda vain ehdotuksia tai ottaa ehdot täyttävät tulokset automaattisesti käyttöön. Erän kumoaminen säilyttää sen jälkeen tehdyt muutokset.

- Luo vain ehdotukset
- Tasapainoinen (suositus) · Korkean varmuuden tulokset otetaan käyttöön automaattisesti, ja muut jäävät ehdotuksiksi tai odottamaan manuaalista vahvistusta.
- Käytä automaattisesti · Turvarajojen puitteissa muutoksia sovelletaan mahdollisimman paljon automaattisesti, ja erät voi silti kumota.

Jos tehtävä epäonnistuu tai keskeytyy, tarkista ensin alkuperäinen tehtävä tehtäväkeskuksessa. Kun uudelleenyritys on mahdollinen, käsitellään vain alkuperäisen laajuuden keskeneräiset kohteet. Jos laajuutta ei voi varmistaa, palaa alkuperäiselle sivulle ja valitse kohteet uudelleen. Jo lähetetyt pyynnöt voivat yhä veloittaa.

## 5. Käyttöliittymämerkkijonot

![Käyttöliittymämerkkijonot](../screenshots/03-strings.png)

Aloita käännös → Käännä kaikki kääntämättömät / Käännä nykyiset suodatustulokset / Käännä tämä sivu

- **Avaa monirivinen muokkausikkuna napsauttamalla käännöstä**, jolloin näet samalla lähdetekstin. Enter tekee rivinvaihdon, ja tallenna napsauttamalla Tallenna tai painamalla Ctrl/⌘+Enter. Jos tallennus epäonnistuu, luonnos säilytetään, ja Peruuta hylkää tämän muokkauksen.
- **Käännä tai tyhjennä valitut kohteet**　Rivien valinnat säilyvät sivun vaihtuessa. Otsikon valintaruutu koskee vain tätä sivua, ja sen vieressä oleva ”Valitse kaikki suodatustulokset” kattaa kaikki sivut. Napsauta ”Käännä valitut” ja vahvista, niin käännetään vain valittujen kohteiden kääntämättömät osat ja olemassa olevat käännökset säilytetään. Jos haluat kääntää uudelleen, tarkista ensin valinta ja napsauta sitten ”Tyhjennä valitut käännökset” ja vahvista.
- **Etsi ja korvaa käännöksiä**: korvaa käännökset kirjaimellisesti ja kirjainkoon huomioiden nykyisen suodatuksen kaikilla sivuilla. Esikatsele ensin osumien määrä, esiintymien määrä ja 30 ensimmäisen kohteen ennen-jälkeen-vertailu, ja vahvista sitten käyttöönotto. Lähdeteksti ei muutu. Jos jokin vaikutuksen alainen käännös muuttuu esikatselun jälkeen, esikatselu on tehtävä uudelleen. Korvaukset voivat osua käännösten muuttujiin tai tunnisteisiin, joten tarkista esikatselu.
- Jokaisen rivin ”Käännä tekoälyllä” kääntää kyseisen kohteen uudelleen, ja ”Konteksti” näyttää sen paikan lähdekoodissa

### Upotetun tekstin tarkistus

Projektin luontitehtävä näyttää upotetun tekstin haun ja nimien yhdistämisen edistymisen. Molemmat vaiheet valmistuvat paikallisesti ilman mallikutsuja ennen tehtävän päättymistä. Kun projektin versio on päivitetty, sovellus skannaa upotetun tekstin taustalla paikallisilla säännöillä eikä käytä mallia. Näet edistymisen yleiskatsauksesta tai avaat **Upotetun tekstin tarkistus** -näkymän merkkijonosivulta. Vanhoissa projekteissa ja projekteissa, joiden lähdekoodia on muokattu käsin, voit napsauttaa **Skannaa uudelleen**.

Kun olet skannannut vanhan projektin uudelleen, voit tarkistaa usean skriptin kautta käyttöliittymään välitettyjä kiinteitä tekstejä, kuten tekstiviestien sisältöä, vastausvaihtoehtoja ja luetteloiden otsikoita. Varmista ennen poiminnan hyväksymistä, että teksti näkyy käyttäjälle. Nämä kiinteät arvot tallennetaan vain käännöstaulukkoon. Jätä hyppyjen kohteet, resurssien nimet ja pelilogiikan käyttämät arvot ennalleen. Kuvissa olevaa tekstiä ei skannata.

1. Valitse teksti vasemmalta, niin oikealla näkyvät automaattisesti arvioinnin perusteet, lähdekoodin konteksti ja käyttötapa. Voit suodattaa tekstin, tiedoston ja tyypin mukaan.
2. **Suositellaan poimittavaksi** -kohteita voi lisätä suodatustulosten perusteella useilta sivuilta. **Vaatii arviointia** tukee manuaalista käsittelyä tai tekoälyn alustavaa tarkistusta tarvittaessa. Teksti, jota käytetään vain resursseissa tai logiikassa ja joka on merkitty ohitettavaksi, siirretään kohtaan **Suositellaan ohitettavaksi**. **Riskejä löytyi** -kohdassa voi olla sekä näyttö- että logiikkakäyttöä, joten tarkista lähdekoodi. Valinnan jälkeen voit ohittaa kohteita tai lisätä ne odottaviin useilta sivuilta, ja riskikohteita lisättäessä näytetään lisävaroitus.
3. **Lisää odottaviin** ja **Ohita** tallennetaan automaattisesti. Siirry kohtaan **Odottaa käyttöönottoa** tarkistaaksesi luettelon tai poistaaksesi ehdokkaita. Napsauttamalla **Käytä poimintaa** käsitellään kaikki odottavat kohteet suodattimista riippumatta. Kun tehtävä onnistuu, merkkijonosivulla näkyy uusia kohteita.
4. **Käsitellyt**-kohdassa voit suodattaa poimittuihin tai ohitettuihin, valita kohteet ja napsauttaa **Kumoa valitut**, ja valintoja voi yhdistellä eri luokista ja sivuilta. Poiminnan kumoaminen rakentaa käännöstaulukon uudelleen säilyttäen olemassa olevat merkkijonot ja käännökset. Sama teksti voi yhä olla käytössä muissa paikoissa.

Käännöstaulukon täsmäys jättää skriptit ennalleen. Lähdekoodin käännösmerkinnät ja dynaamiset tekstimallit kirjoitetaan uudelleen vain viedyssä kopiossa. Tekoälyn tarkistus lähettää ehdokkaat ja niihin liittyvän lähdekoodin, kun olet vahvistanut laajuuden.

## 6. Dialogit

![Dialogit](../screenshots/04-dialogue.png)

Valitse kohdassa ”Aloita käännös” tämä sivu, suodatustulokset, kaikki kääntämättömät kohteet tai tietyt hahmot. Valinnan jälkeen ”Käännä valitut” täydentää vain valitut kääntämättömät kohteet. Napsauta käännöstä muokataksesi sitä käsin, ja tallenna painamalla Ctrl/⌘+Enter.

Nimiä ja hahmoanalyysia voi täydentää vähitellen, eikä käännöstä tarvitse aloittaa vasta, kun kaikki hahmot ovat valmiita. Aseta ensin päähahmojen käännetyt nimet, niin epäjohdonmukaisuudet vähenevät.

### Käännöstila

- Syvä · täydet tehosteet: hahmojen piirteet + termien poiminta + tyyliopas + konteksti (laatu ensin)
- Kevyt · sanasto + nimitaulukko + vain käännösehdotukset
- Vain erä · käsittelee vain nykyisen erän lisäämättä ylimääräistä viiteaineistoa.

### Tyyliopas

Avaa tyyliopas kohdasta ”Lisää”, kirjoita vaatimukset itse tai anna tekoälyn luoda ne repliikkinäytteistä. Tallennuksen jälkeen tyyliopas lähetetään pyyntöjen mukana vasta, kun otat sen käyttöön kohdassa ”Hienosäätö”.

### Hienosäätö

- **Viite-repliikkien määrä** voidaan asettaa välille 0–200. Arvolla 0 viiterepliikkejä ei liitetä. Yksittäisen lauseen käännöksessä otetaan enintään määritetty määrä rivejä ennen ja jälkeen, ja erässä vain erän alun edeltävä teksti. Jos tilaa ei ole riittävästi, rivejä vähennetään.
- **Rivejä erää kohden** säätyy automaattisesti konteksti-ikkunan, tulosteen rajan ja tekstin todellisen pituuden mukaan.

- **Konteksti**: näet lauseen skriptitunnisteen ja ympäröivän tekstin, mikä helpottaa sävyn arvioimista

Valitsemalla ”Pysäytä nykyisen erän jälkeen” sovellus odottaa lähetettyjen pyyntöjen palaamista ja tallentaa tulokset eikä aloita uusia eriä tai uudelleenyrityksiä. ”Keskeytä heti” katkaisee pyynnöt, mutta palveluntarjoaja voi silti veloittaa.

Jos tehtävä epäonnistuu tai keskeytyy, tarkista ensin alkuperäinen tehtävä tehtäväkeskuksessa. Kun uudelleenyritys on mahdollinen, käsitellään vain alkuperäisen laajuuden keskeneräiset kohteet. Jos laajuutta ei voi varmistaa, palaa alkuperäiselle sivulle ja valitse kohteet uudelleen. Jo lähetetyt pyynnöt voivat yhä veloittaa.

Jos vastausvirta katkeaa vuoropuhelun tai käyttöliittymätekstien eräkäännöksen aikana, sovellus yrittää automaattisesti uudelleen. Pyyntöä kohti on yhteensä enintään 3 yritystä, joista voidaan veloittaa erikseen. Tehtävä pysähtyy, jos ensimmäisen vastauksen tai jatkon odotusaika päättyy.

## 7. Sanasto

![Sanasto](../screenshots/05-glossary.png)

Kun sanasto on käytössä, sen termejä voi käyttää myöhempien käännösten viitteenä. Termien muuttaminen ei kirjoita olemassa olevia käännöksiä uudelleen.

- **Lisää**　Lähdeteksti (pakollinen) · Käännös · Tekstilähde (Dialogi / Käyttöliittymämerkkijonot / Ei määritetty)
- **Lisäystapa**　AI / Manuaalinen / Tuo / Nimien tarkistus
- **Hae**: hae epätarkoilla osumilla lähdetekstistä tai käännöksestä. Napsauta sarakkeen otsikkoa ”Lähdeteksti”, ”Käännös”, ”Lisäystapa” tai ”Luontiaika” järjestääksesi.
- **Muokkaa käännöstä napsauttamalla**: kun huomaat tekoälyn kääntäneen termin väärin, napsauta sitä ja korjaa suoraan, jolloin muutos tulee voimaan heti seuraavissa käännöksissä
- **Poista**: vaatii toisen vahvistuksen

Rivien valinnat säilyvät sivun vaihtuessa. Otsikon valintaruutu koskee vain tätä sivua, ja sen vieressä oleva ”Valitse kaikki suodatustulokset” kattaa kaikki sivut.

- **Tyhjennä valitut käännökset**　Vain valitut käännökset tyhjennetään. Alkuperäinen teksti, tekstilähde ja lisäystapa säilyvät.
- **Poista valitut kohteet**　Poistaa valitut kohteet ja niiden käännökset pysyvästi, eikä toimintoa voi kumota.

## 8. Vienti ja tuonti

Dialogien kääntämisen, merkkijonojen kääntämisen, nimien kääntämisen ja sanaston sivujen työkalupalkeissa on kaikissa **Vie**- ja **Tuo**-painikkeet. Dialogi-, merkkijono- ja nimisivuilla on lisäksi **Tuo toisesta projektista** (katso alla).

**Vienti**: valitse vietävä sisältö (neljä luokkaa voi yhdistää vapaasti, ja nykyisen sivun luokka on valittu valmiiksi), muoto ja vietävät sarakkeet. Tiedostot tallennetaan hakemistoon exports/<projektin nimi>/, ja valintaikkunassa voit ladata tiedoston tai avata sen kansion:

- **Excel (.xlsx)**: jokaiselle luokalle oma työarkki, jossa otsikot on lihavoitu ja ensimmäinen rivi on jäädytetty
- **Word (.docx)**: jokaiselle luokalle oma osio ja taulukko
- **Käännettävä Word (.docx)**: sisältää vain lähdetekstin, yhden kohteen riviä kohden eikä mitään muuta. Lähetä se kääntäjälle ja tuo käännetty tiedosto takaisin (katso alla oleva tuonti)
- **Teksti (.txt)**: jäsennelty pelkkä teksti, jonka voi avata suoraan Windowsin Muistiolla
- **JSON (.json)**: jäsenneltyä tietoa, jota voi käsitellä ohjelmallisesti tai tuoda takaisin

Dialogi- ja merkkijonosivuilla voi lisäksi valita ”Vain nykyiset suodatustulokset”, jolloin viedään nykyisiä suodattimia, hahmoa ja hakua vastaavat kohteet.

**Tuonti**: valitse tiedosto, niin käännökset kirjoitetaan heti takaisin ja näet kunkin luokan kirjoitettujen kohteiden määrät (myös täsmäämättömät kohteet ilmoitetaan):

- **JSON** (tämän työkalun viemä muoto): kohteet täsmäytetään lähdetekstin mukaan järjestyksestä riippumatta, kaikki saman lähdetekstin kohteet kirjoitetaan takaisin, ja sanastosta puuttuvat termit lisätään automaattisesti
- **Käännettävä Word**: kääntäjä korvaa jokaisen lähderivin käännöksellä ja tuo tiedoston takaisin, jolloin rivit täsmäytetään tietokannan kohteisiin järjestyksessä. **Tuonnissa valitun sisällön tyypin ja laajuuden on oltava täsmälleen samat kuin viennissä**, ja rivimäärän poikkeama aiheuttaa virheen. Lähdetekstin kanssa identtiset rivit katsotaan kääntämättömiksi ja ohitetaan. ⚠️ Väärän tyypin tai laajuuden valinta voi johtaa käännösten virheelliseen kohdistumiseen, joten tarkista ne ennen tuontia.

**Tuo toisesta projektista** (dialogi-, merkkijono- ja nimisivut): saman sarjan pelit ja uudelleenjulkaisut sisältävät usein pitkiä toistuvia tekstijaksoja, joten voit käyttää suoraan toisen projektin valmiita käännöksiä. Kulku on kolmivaiheinen: valitse lähdeprojekti ja sisältötyyppi → esikatsele ryhmät → vahvista tuonti:

- **Suoraan tuotavat**: nykyisen projektin kääntämättömät kohteet, valittu oletuksena
- **Ristiriidat**: käännökset eroavat, joten vertaa jokaista kohdetta (lähdeteksti, nykyinen käännös ja lähdeprojektin käännös) ja valitse ”Käytä lähdettä” tai ”Säilytä nykyinen”. Käytettävissä on myös eräpainikkeet.
- **Epäillyt osumat**: lähdetekstiltään samankaltaiset mutta selvästi muuttuneet kohteet (muutakin kuin muuttujien nimien tai merkintöjen erot), joille näytetään samankaltaisuus. Ne **vahvistetaan aina manuaalisesti**, eikä niitä tuoda oletuksena.
- Kohteet, joissa on sama käännös, ohitetaan automaattisesti. Tuonti on kaksivaiheinen: jos projektin tiedot muuttuvat esikatselun jälkeen, esikatselu on tehtävä uudelleen ennen vahvistusta.

## 9. Juonen haarautumiskaavio

![Juonen haarautumiskaavio](../screenshots/09-story-graph.png)

> ⚠️ **Kokeellista ominaisuutta ei ole täysin varmistettu, eikä sen tarkkuutta voida taata**: tarinakartta syntyy skriptin staattisesta jäsennyksestä ja tekoälyn tiivistelmistä. Monimutkaisten pelien dynaamisia siirtymiä (tapahtumasäkit, ohjelmallinen navigointi jne.) voidaan palauttaa vain staattisilla menetelmillä, joten **tulokset voivat poiketa pelin todellisesta juonesta** (puuttuvia haaroja, väärin yhdistettyjä kohtauksia, virheellisesti tunnistettuja loppuja jne.). Tätä sivua käytetään vain viitteenä käännettäessä, äläkä käytä sitä tarinan tosiasiallisena lähteenä.

Sovellus jäsentää peliskriptit ajamatta niitä ja järjestää tarinan kohtauksittain kartaksi. Jokainen kohtaus on kortti (tekoälyn tiivistelmäotsikko, kohtauksen pikkukuva, mukana olevat hahmot ja käännöksen edistyminen väreillä: vihreä = täysin käännetty / keltainen = osittain / harmaa = kääntämätön), ja korttien väliset viivat ovat tarinan siirtymiä.

- **Rakenna tarinakartta**: staattinen jäsennys, tekoälyn kohtauskohtaiset tiivistelmät ja pikkukuvien koostaminen. Ensimmäinen rakentaminen kestää kauemmin. **Rakenna uudelleen** tarkoittaa täydellistä uudelleenrakennusta (tekoäly analysoi kaiken uudelleen), ja **Lisäpäivitys** lisää vain uuden sisällön ajamatta tekoälyä uudelleen.
- **Laajenna taso kerrallaan**: napsauta kortin oikealla puolella olevaa `+`-merkkiä laajentaaksesi seuraavat haarat. **Hae** otsikoita, tiivistelmiä tai tunnisteita, jolloin osuman löytyessä lyhin polku laajenee automaattisesti. Valitse **Siirry loppuun** -valikosta loppu, jolloin kaavio keskittyy siihen ja polku laajenee.
- **Suodata tiedoston mukaan** (vain suodatus). **Ratkaisemattomat siirtymät** -kytkin määrää, näytetäänkö dynaamisten siirtymien viivat, joita staattinen jäsennys ei ole pystynyt varmistamaan.
- **Vaihda pikkukuva**: jokaisella kohtauksella on useita ehdokaskuvia, joista voi valita kortilla.

**Moottorirenderöinti (kokeellinen)**: sivun yläreunan kytkin (jaettu hahmojen suhdekarttasivun kanssa, eli muutos kummalla tahansa sivulla vaikuttaa molempiin).

> ⚠️ **Moottorirenderöinti suorittaa pelin koodia**, joten ota se käyttöön vain luotettavilla peleillä. Syvästi mukautetun alustuksen peleissä renderöinti voi epäonnistua tai kuva voi jäädä keskeneräiseksi. Epäonnistumisesta **ilmoitetaan selkeästi** (ei hiljaista varajärjestelmää). Kun kytkin suljetaan, palataan Pillow-koostamiseen, eivätkä muut toiminnot muutu.

## 10. Hahmojen suhdekartta

![Hahmojen suhdekartta](../screenshots/10-relations.png)

> ⚠️ **Kokeellista ominaisuutta ei ole täysin varmistettu, eikä sen tarkkuutta voida taata**: suhteet päättelee tekoäly repliikeistä, joten ne **voivat poiketa pelin todellisista hahmosuhteista** (ohimenneet tapaukset, virheelliset tunnistukset, painotukset jne.). Ne ovat vain suuntaa-antavia.

- **Luo suhdekartta tekoälyllä**: tekoäly lukee repliikit ja päättelee hahmojen väliset suhteet sekä värittää ne luokkakaavion mukaan. Voit suodattaa **Leiri**-tunnisteen mukaan ja ottaa käyttöön **Yhteisesiintymiset**-yhteydet.
- **Luo uudelleen tekoälyllä** korvaa edellisen automaattisen tuloksen, ja **manuaalisesti lisätyt suhteet säilytetään**.
- **Lisää suhde** täydentää suhteita käsin. Napsauta hahmon profiilikuvaa avataksesi hahmokortin (hahmokuva, repliikkien määrä ja suhteiden luettelo), ja hahmokuvan voi vaihtaa manuaalisesti ehdokkaiden joukosta.
- **Moottorirenderöinti (kokeellinen)** -kytkin on jaettu tarinakarttasivun kanssa: kun se on käytössä, hahmokuvat renderöidään moottorin hiekkalaatikossa. Ota se käyttöön vain luotettavilla peleillä, ja sulje kytkin, jos renderöinti epäonnistuu.

## 11. Pelin vienti

Jos tyhjälle kentälle määritetty oletusnimi tunnistetaan, vain se käännetään. Pelaajan kirjoittamat nimet säilyvät ennallaan. Käännä oletusnimi ja vie peli uudelleen. Vanhoissa tallennuksissa, joissa valintaa ei ole kirjattu, myös oletusnimen kanssa identtinen itse kirjoitettu nimi voi näkyä käännettynä.

- **Alkuperäinen ZIP-rakenne**　Onnistunut vienti korvaa samannimisen tiedoston.
- **Paketit alustoittain**　Valitse vähintään yksi alusta (PC / macOS / Android). Paketit säilyvät erän ja alustan mukaan.
- **Viennin tarkistukset → Viennin esikatselu**　Automaattikorjaus voi muuttaa käännöksiä ja aiheuttaa mallin käyttökuluja.

Android-viennissä lataukset sisältyvät kokonaisedistymiseen. Siirretty tietomäärä näkyy palkin yläpuolella. Jos kokonaiskokoa ei tiedetä, vain ladatun tiedon mitattu määrä näytetään ilman prosenttiosuutta. Kopioinnin, pakkaamisen ja APK:n resurssien tarkistuksen aikana saman palkin yläpuolella näkyy käsitelty tietomäärä. Allekirjoituksen ja sen tarkistuksen aikana näkyy kulunut aika sekunteina.

Pura Androidin ZIP-paketti kokonaan ja asenna APK tiedoston README.txt ohjeiden mukaan. Valitse ensimmäisellä käynnistyskerralla kansio tai kaikki .rtdata-tiedostot kerralla. Asennusohjeet ja sovelluksen osatiedostoja koskevat kehotteet näkyvät projektin kohdekielellä. Järjestelmän tiedostonvalitsin käyttää laitteen kieltä.

![Pelin vienti](../screenshots/06-export.png)

**Ratkaise nimiristiriidat** · Valittu → Käännä uudelleen tekoälyllä → Vahvista → Tallenna

Luo vain luonnoksen. Toiminto voi olla maksullinen.

Korjaa vioittuneet muuttujat tai tunnisteet yksitellen, muuten nämä kohteet säilyttävät lähdetekstin viennissä. Kun käännös on ristiriidassa samannimisen termin tai nimen kanssa, kohteen oma käännös on etusijalla.

Käännösten tarkistus → Nimet / Merkkijonot / Dialogi → Tarkista käännös → Tallenna

Lähdeteksti: `%dHP` · Virhe `HP` · Tarkista käännös `%d HP`

### Kielenvaihtotapa

- **Oletuskohdekieli** saa pelin käynnistymään ensimmäisellä kerralla valitulla kielellä ilman painiketta.
- **Kelluva painike**: päävalikon ja asetusnäytön vasemmassa yläkulmassa näkyy vedettävä painike, jolla voi vaihtaa alkuperäisen ja kohdekielen välillä. Pelin omaa käyttöliittymää ei muuteta, ja painikkeen paikka muistetaan.
- **Upotettu painike**: lisää painikkeen pelin omaan asetusnäyttöön. Vaihtoehto ei ole valittavissa, jos pelistä ei löydy sopivaa paikkaa painikkeelle.
- Jos pelissä on oma kielenvaihtopainike, oletuskohdekieli ja kelluva painike eivät ole valittavissa. Tarkista, että alkuperäisestä valikosta voi vaihtaa uuteen käännökseen.

macOS-lähteisissä projekteissa voi valita **Sisällytä macOS-sovelluskuori** (valittu oletuksena): kun viedyn paketin purkaa, sen voi käynnistää kaksoisnapsautuksella `.app`-tiedostosta. Jos et valitse, paketti sisältää vain peliprojektin kuten PC-versiossa.

### Aloita vienti

1. Täytä dialogien ja merkkijonojen käännökset
2. Kirjoita hahmojen nimet `translate python` -korvauslohkoon
3. Lisää käännökselle fonttikuvaukset kohdassa ”Fonttimääritykset”
4. Lisää kielenvaihtopainike valitulla tavalla

Viennissä tarkistetaan käännösvirheet. Automaattinen korjaus voi kutsua mallia, kirjoittaa käännöksiä uudelleen tai ohittaa ongelmallisen upotetun tekstin. Jos vienti epäonnistuu silti, tarkista tehtävälokin perusteella vastaava skripti.

Dekompiloinnin tuottamat `.rpy`-tiedostot poistetaan automaattisesti, ja viety paketti käyttää pelin omia skriptien tavukoodeja. Pelimoottori kääntää käännöstiedostot itse ensimmäisellä käynnistyksellä. Vanhemmilla sovellusversioilla luoduissa projekteissa ei ole tätä varmuuskopiota, joten viedyssä paketissa on SDK:n uudelleenkääntämät tavukoodit, ja vientisivu sekä tehtäväloki ilmoittavat tästä.

**Alkuperäinen ZIP-rakenne**　Valmis zip on hakemistossa `exports/<projektin nimi>/<projektin nimi>-translated.zip`, ja sen voi purkaa ja käynnistää suoraan. Sivun ”Avaa vientikansio” -painike vie sinne suoraan.

Tarkista ensin kohdekielen esimerkit ja puuttuvien merkkien varoitukset. Esikatselu kattaa vain osan merkeistä. Tarkista viennin jälkeen pelissä rivinvaihdot, oikealta vasemmalle kirjoitus, kirjainten yhdistäminen, valikoiden katkaisu ja paluu alkuperäiseen kieleen.

## 12. Version päivitys / projektin korjaus

### Päivitä versio

Tallenna muutokset, sulje projektin välilehti ja etsi projekti aloitussivun Projektit-kohdasta.

Valitse uusi peliversio (kansio tai zip). Olemassa olevat käännökset, nimet, termit ja tyyliopas säilytetään. Lähdetekstiltään vastaava teksti perii käännöksensä automaattisesti, joten vain uusi tai muuttunut teksti tarvitsee kääntää. Ennen päivitystä tehdään automaattinen varmuuskopio, josta voi palata.

Voit päivittää käyttämällä saman pelin toiselle alustalle tehtyä versiota. Tarkista projektipaketti ennen jakamista, sillä se säilyttää poistetut lähdetekstit ja niiden käännökset. Käännös palautuu automaattisesti vain, jos alkuperäinen teksti palaa samaan skriptin yksikköön samassa kielikerroksessa ja osumia on täsmälleen yksi.

Projektien hallinta → Päivitysraportti

### Päivitys ja paluu aiempaan versioon

Ennen ohjelmiston päivitystä vie projektipaketti, sulje taustapalvelu ja kopioi koko datakansio. Tallenna myös ulkoiset pelivarmuuskopiot. Jos palaat vanhaan versioon, avaa päivitystä edeltävä kopio vanhalla ohjelmaversiolla ja säilytä uudessa versiossa syntyneet käännökset erikseen.

Asennuksessa kielen voi valita käsin. Ensimmäisellä kerralla se seuraa Windowsin näyttökieltä, ja jos kieltä ei löydy, käytetään englantia. Päivitys säilyttää oletuksena edellisen valinnan, ja asennuksen poisto käyttää asennuksenaikaista kieltä. Windowsin asennuksen poisto säilyttää oletuksena tiedot. Vuorovaikutteisessa poistossa voit vahvistaa näytetyn kansion sovellustietojen poistamisen (mukaan lukien projektit ja paikalliset varmuuskopiot). Äänetön poisto säilyttää tiedot aina.

**Windows · v0.1.0–v0.5.16**　Windowsin asennuksenpoisto-ohjelma poistaa koko asennuskansion. Säilytä tiedot ja varmuuskopiot tämän kansion ulkopuolella.

Tarkista päivityksen jälkeen ensin kohdan ”Polkuasetukset” todellinen datakansio ja tarkista sitten käännökset, hahmojen määrä ja mallin kapasiteetti. Jos hahmoja katoaa tai käännöskerrosten tunnisteet eroavat vain kirjainkooltaan, säilytä alkuperäinen tietokanta ja päivityksen jälkeinen kopio ja keskeytä eräkirjoitukset.

Kun avaat vanhan projektin ensimmäisen kerran, tarkista ensin kohdekieli ja kirjoituskerros. Vahvistus ei muunna käännöksiä. Esikatsele ensin vaikutuksen alaiset kohteet ja päätä sitten, siirrätkö, arkistoitko vai palautatko ne.

### Korjaa projekti

Tietokannan rakenne päivittyy automaattisesti, kun projekti avataan, eikä alkuperäistä peliä tarvita. Tavallinen ohjelmistopäivitys ei vaadi korjausta. Projektit, jotka on luotu ennen v0.5.12-versiota tai joiden versiota ei ole tallennettu, voivat käyttää vanhaa resurssirakennetta, ja yleiskatsaus ehdottaa koeajoa. Jos et löydä alkuperäistä peliä, voit jatkaa kääntämistä: vie ensin projektipaketti varmuuskopioksi ja vie sitten peli testattavaksi. Käännöksistä ei voi palauttaa vanhassa projektissa tallentamatta jäänyttä alkuperäistä tavukoodia tai resurssipakettien rakennetta. Jos viety peli ei toimi odotetusti, käytä ensisijaisesti yhdistettyä varmuuskopiota tai etsi saman version alkuperäinen peli ennen korjausta.

Voit myös milloin tahansa napsauttaa projektien hallintasivulla kyseisen projektin ”Korjaa projekti” tai napsauttaa suoraan yleiskatsauksen ”Projektitoiminnot”-kohdassa ”Korjaa projekti”. Valitse **alkuperäisen pelin kansio tai zip**, ja pelin versio voi pysyä samana. Älä käytä tällä työkalulla vietyä peliä. Olemassa olevat käännökset, nimet, termit ja tyyliopas säilytetään, joten uutta projektia ei tarvita eikä kaikkea tarvitse kääntää uudelleen. Korjaus ja version päivitys käyttävät samoja varmuuskopiointi-, perintö- ja palautusmekanismeja.

## 13. Kehoteasetukset

Käyttöliittymän kieli määrää, mitä kehotesarjaa käytetään. Työtilassa voit esikatsella muiden kielten malleja, kopioida ne luonnoksiin, tuoda tai viedä yksittäisiä malleja ja tarkastella historiaa kielen mukaan. Tarkista ennen tallennusta muokkauskieli ja projektin laajuus. Kaikki käyttöliittymäkielet jakavat samat kohdekielisäännöt. Kielen vaihtaminen ei käännä eikä poista mukautettuja malleja.

`[[target_language]]` täytetään projektin kohdekielellä ja `[[target_language_rules]]` kyseisen kielen omilla säännöillä. Luokassa ”Kielisäännöt” voit hakea, muokata, verrata tai palauttaa tietyn kielen sääntöjä. Offline-esikatselukielen vaihtaminen vaikuttaa vain esimerkkiin eikä muuta projektia.

Kun käytät ensimmäisen kerran vanhaa mukautettua mallia, josta puuttuvat kohdekielimuuttujat, sovellus keskeyttää ja luettelee puuttuvat kohdat. Voit muokata mallia, käyttää vain tälle projektille sisäänrakennetun mallin kopiota, jatkaa sellaisenaan tai peruuttaa. Jatkamalla vanha teksti pysyy ennallaan, eikä puuttuvia muuttujia lisätä automaattisesti. Kun olet tallentanut valintasi, käynnistä toiminto uudelleen. Jos mallin sisältö tai lähde muuttuu, vahvistus voidaan joutua tekemään uudelleen.

Ajastetut tehtävät käyttävät tehtävän oman projektin sääntöjä. Jos malli vaatii vahvistusta, tällä kertaa ei lähetetä mallipyyntöä. Tarkista tehtäväkeskuksesta edellisen ajon tila, avaa projekti ja käynnistä sama toiminto manuaalisesti tarkistaaksesi mallin.

- **Tehtävämalleja** voi muokata suoraan. Kirjoita ensin kiinteät ohjeet ja tulosteen muoto ja lisää viiteaineisto sekä lähdeteksti loppuun.
- **Protokollamallit** vaativat ensin ”Avaa lisämuokkaus” -painikkeen napsauttamisen. Jos pakollisia muuttujia tai kiinteitä merkintöjä puuttuu, korjaa ne ohjeiden mukaan ja tallenna.
- **Vain luku -säännöt** sisältävät eräkäännöksen lähetystyökalun, tarkat tarkistustyökalut, nimimerkkien suojauksen ja yhteyden testauksen. Tuonti ei voi korvata niitä, eikä oletusten palautus vaikuta niihin.

Napsauta ”Esikatsele pyyntöä”, niin näet synteettisen esimerkin viestit ja työkalut. Esikatselu tehdään paikallisesti käyttämättä pelin tekstiä ja lähettämättä pyyntöjä mallille. Syötteen koko ja yhteisen etuliitteen pituus arvioidaan kahden esimerkin perusteella. Todelliset välimuistiosumat ja kustannukset löytyvät käyttötilastoista ja palveluntarjoajan laskulta. Jatkoesikatseluissa välimallin vastaukset jätetään pois.

Ennen tallennusta voit verrata luonnosta sisäänrakennettuun, yleiseen tai projektin versioon. Viety JSON sisältää nykyisen luonnoksen, joten tarkista mukautettu sisältö. Tuonti tarkistaa mallin tunnuksen ja version. Tuonti ja historian palautus korvaavat vain muokkauskentän sisällön, ja muutokset tulevat voimaan vasta, kun napsautat ”Tallenna”. Jokaiselle mallille säilytetään yleisellä ja nykyisen projektin tasolla erikseen 10 viimeisintä korvattua tai tyhjennettyä mukautettua versiota, ja historia tallennetaan tälle tietokoneelle. Jos toinen ikkuna on muuttanut mallia tai projekti on vaihtunut, vie luonnos ennen päivitystä.

- **Yleinen (kaikki projektit)**: koskee kaikkia projekteja
- **Tämä projekti**: koskee vain nykyistä projektia ja on etusijalla yleisiin asetuksiin nähden (kohteet, joissa ei ole projektiohitusta, käyttävät yhä yleisiä asetuksia)

### Kiinteät merkinnät

Protokollan muuttaminen voi vaikuttaa jäsennykseen ja välimuistiin. Säilytä pakolliset muuttujat ja kiinteät merkinnät ennen tallennusta.

- `[[x]]` **suora lisäys**: lisää x:n arvon sellaisenaan. Jos arvo on tyhjä, se jätetään tyhjäksi ja ympäröivä teksti lähetetään normaalisti.
- `[[?x]]` tarkoittaa valinnaista kappaletta. Jos arvo on tyhjä, koko kappale ja yksi tyhjä rivi poistuvat.
- `#`-kommenttirivi: poistetaan automaattisesti ennen lähettämistä tekoälylle

Käytä mallissa tavallisia rivinvaihtoja, tunnisteet eivät vaikuta taittoon. Napsauta alla olevaa paikkamerkkipainiketta lisätäksesi tunnisteen kursorin kohtaan. Jos poistat paikkamerkin, vastaavaa sisältöä ei enää lisätä, joten tarkista luonnoksen tarkistushuomautukset.

## 14. Sovellusloki

Aloitussivu → Asetukset → Sovelluslokit

Hae kohdassa ”Sovellusloki” säilytysajan sisällä olevia lokeja ja suodata tason ja moduulin mukaan. Napsauta aikajanan tai luettelon tapahtumaa nähdäksesi tiedot. Ota ”Seuraa uusimpia lokeja” käyttöön, niin näkymä päivittyy automaattisesti.

Sovelluslokit tallennetaan päivittäin tälle tietokoneelle. Oletussäilytysaika on 30 päivää, ja sitä voi muuttaa lokiasetuksissa.

Säilytysajan lyhentäminen poistaa vanhentuneet sovelluslokit pysyvästi, eikä sitä voi kumota.

Kohdassa ”Lokiasetukset” voit tarkastella lokikansiota, viedä arkaluonteiset tiedot poistavan diagnostiikkapaketin tai ottaa yksityiskohtaisen lokituksen tilapäisesti käyttöön. Yksityiskohtainen lokitus sulkeutuu automaattisesti, kun palvelu käynnistetään uudelleen. Tämä kytkin ei vaikuta mallikutsujen tietueisiin.

Sovelluslokin ja pyyntölokin aikajanat tukevat zoomausta rullalla, siirtämistä vetämällä ja vieritystä Shift pohjassa. Valitse tapahtuma nuolinäppäimillä ja palaa valittuun kohteeseen napsauttamalla ”Paikanna”.

## 15. Ajastetut tehtävät

Anna tehtävien suoritua automaattisesti määritettynä aikana. Tyypillinen käyttötapa on eräkäännös silloin, kun mallipalvelun hinnat ovat edullisimmillaan: ajasta tehtävä ennen nukkumaanmenoa ja katso tulokset seuraavana päivänä. Luo tehtävä sivupalkin kohdassa ”Aloitussivu → Työnkulku → Ajastetut tehtävät”. Käytettävissä ovat samat asetukset kuin suoraan suoritettaessa (käännöksen laajuus, nimien käsittely, vientivaihtoehdot jne.), ja lisäksi määritetään **kohdeprojekti**: ajastettuna aikana tehtävä suoritetaan kohdeprojektille itsenäisesti rakennetuilla resursseilla riippumatta siitä, mikä projekti sovelluksessa on avoinna.

Kun nimeät projektin uudelleen, sen ajastetut tehtävät siirtyvät käyttämään uutta nimeä ja ne keskeytetään. Voit ottaa ne uudelleen käyttöön tarkistuksen jälkeen. Projektin poistaminen mitätöi sen ajastukset. Samanniminen uusi projekti ei peri niitä.

- **Lähtölaskenta**: aseta viive minuutteina, tunteina tai päivinä, ja tehtävä suoritetaan kerran, minkä jälkeen se poistuu automaattisesti käytöstä.
- **Aika**: suoritetaan kerran määritettynä ajankohtana tai asetetaan **toistumaan päivittäin**.
- **Aikaikkuna**: käynnistyy automaattisesti joka päivä ikkunassa HH:MM–HH:MM (voi ylittää keskiyön, esimerkiksi 23:00–05:00), ja **ikkunan päättyessä käynnissä olevat tehtävät peruutetaan automaattisesti** (nykyinen erä viedään loppuun). Voit valita joko kerran tai päivittäisen toiston.

- Ohitettua ajankohtaa tai ikkunaa **ei ajeta jälkikäteen** (ohitetaan, jos tietokone on sammutettu tai palvelu ei ole käynnissä).
- Ajastetut tehtävät näkyvät tehtäväkeskuksessa, jossa käsitellään edistyminen, epäonnistumiset ja vahvistukset. Tehtävät, jotka vaativat manuaalista vahvistusta, kuten upotetun tekstin poiminta, pysähtyvät tehtäväkeskuksessa tilaan ”Odottaa vahvistusta”.
- Voit ajastaa 15 tehtävätyyppiä. Upotetun tekstin automaattinen haku käyttää vain paikallisia sääntöjä eikä kutsu mallia tai pyydä vahvistusta. Tarkistus koskee vain kohdeprojektiin jo liitettyä alkuperäisen pelin varmuuskopiota.
- Tuetut tehtävätyypit: dialogien ja käyttöliittymän eräkäännös, nimien käännös ja hahmojen analyysi erikseen tai yhdessä, pelin vienti, upotetun tekstin poiminta, käyttöliittymätekstien lähteiden uudelleenrakentaminen, tarina- tai suhdekarttojen rakentaminen, projektipaketin vienti ja epäonnistuneiden kohteiden uudelleenyritys.

Ajastetut tehtävät käyttävät tehtävän oman projektin sääntöjä. Jos malli vaatii vahvistusta, tällä kertaa ei lähetetä mallipyyntöä. Tarkista tehtäväkeskuksesta edellisen ajon tila, avaa projekti ja käynnistä sama toiminto manuaalisesti tarkistaaksesi mallin.

## 16. MCP-integraatio

![MCP-integraatio](../screenshots/12-mcp.png)

Ota se käyttöön vasemman reunan kohdassa ”Asetukset → MCP-integraatio”. Päätepiste on muotoa:

```
http://127.0.0.1:7861/mcp/
```

Ympäristömuuttuja `PORT` määrittää paikallisen palvelun ensisijaisen portin (oletus 7861). MCP käyttää samaa porttia kuin käynnissä oleva paikallinen palvelu. Jos osoite muuttuu, kopioi uusi MCP-osoite asetuksista yhdellä napsautuksella ja päivitä se ulkoisiin asiakasohjelmiin.

Yleisellä MCP-asiakkaalla valitse siirtotavaksi Streamable HTTP ja syötä URL-osoitteeksi asetuksissa näkyvä nykyinen osoite. Jos token on asetettu, lisää pyyntöotsikkoon `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Työkalujen laajuus

Oletuksena ”Valikoidut” tarjoaa korkean tason työnkulkutyökalut. ”Täysi” tarjoaa lisäksi rajapinnasta luodut työkalut.

Vaihda laajuutta ja yhdistä asiakas uudelleen, jotta työkaluluettelo päivittyy.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Pitkien tehtävien työnkulku

1. Kutsu `start_*`-työkalua → palauttaa `{job_id}`.
2. Kutsu `wait_job(job_id)` ja odota (oletus enintään 60 sekuntia, voit jatkaa odottamista).
3. Jos palautuu `waiting_input` (kuten mukana toimitettavan käännöksen vahvistus tai upotetun tekstin tarkistus), rakenna vastaus `question.type`-kentän mukaan ja kutsu `answer_job`, minkä jälkeen jatka `wait_job`-kutsulla.
4. `succeeded` → `result` → `path` / `download_url`

### Vaaralliset toiminnot ja turvallisuus

- Projektin poistaminen ja päällekirjoittava tuonti vaativat nimenomaisen `confirm=true`-arvon, muuten työkalu kieltäytyy toiminnosta ja kertoo seuraukset.
- MCP-päätepiste kuuntelee vain tätä tietokonetta, ja valinnainen token tarkistaa vain `/mcp`-päätepisteen eikä **estä `/api`-rajapintaa** (WebUI ja muut paikalliset prosessit voivat yhä käyttää APIa suoraan, samalla luottamustasolla kuin silloin, kun MCP ei ole käytössä).
- Kun token on asetettu, pyynnöt ilman oikeaa Bearer-tunnusta palauttavat 401, ja pyynnöt, joissa on selaimen Origin-otsikko, hylätään aina (estää haitallisia verkkosivustoja käyttämästä paikallista MCP-palvelua).

## 17. Sovelluksen fontit

Sovelluksessa ei ole valmiita fontteja. Lisää fontti, joka kattaa käännetyn tekstin merkit ja jonka jakaminen on sallittua.

- Luettelossa näkyvät sovelluksen kaikki fontit: nimi, muoto, koko ja tallennuspaikka. Kunkin järjestelmäfontin esikatselu käyttää esimerkkitekstiä sovelluksen käyttöliittymän nykyisellä kielellä.
- **Lisää fontti**: valitse tietokoneeltasi `.ttf`-, `.otf`- tai `.ttc`-tiedostoja. Voit valita useita kerralla. Fontit tallennetaan datakansion `fonts`-kansioon.
- **Poista**: datakansion fontit voi poistaa. Jos jokin projekti käyttää fonttia korvaajana, sovellus luettelee nämä projektit ensin ja pyytää vahvistuksen ennen poistoa. Ohjelmakansion fontteja ei voi poistaa.
- Fonteista, joita selain ei voi näyttää suoraan, myös `.ttc`-fonteista, yritetään näyttää moottorin luoma kuva. Kaikkia merkkejä ei välttämättä näytetä. Näitä fontteja voi edelleen käyttää korvaamiseen viennissä.

Sovelluksessa on oltava vähintään yksi fontti, jotta pelin voi viedä. Jos fontteja ei ole, vienti keskeytyy ja näytetään ilmoitus.

## 18. Fonttimääritykset

Projektin fonttimääritykset ja fonttitiedostoa käyttävät vientiesikatselut näyttävät sekä kohdekielen että käyttöliittymän kielen, vain kerran jos kielet ovat samat. Jos pelin alkuperäinen kieli on tiedossa ja eroaa molemmista kielistä, projektin fonttiasetuksissa näkyy näyte myös sillä kielellä. Esikatselu näyttää vain osan merkeistä. Tarkista ensin esimerkit ja puuttuvien merkkien varoitukset. Tarkista viennin jälkeen pelissä rivinvaihdot, oikealta vasemmalle kirjoitus, kirjainten yhdistäminen, valikoiden katkaisu ja paluu alkuperäiseen kieleen.

Täällä päätät, mikä fontti korvaa kunkin pelin fontin viennissä. Asetukset tallennetaan projektiin, ja ne tulevat voimaan vasta, kun viet pelin uudelleen.

- **Oletuskorvaava fontti**: viennissä jokainen havaittu fontti korvataan oletuksena tällä fontilla
- **Havaitut fontit**: fontit ovat peräisin kolmesta paikasta: moottorin sisäänrakennetut fontit, pelikansion fonttitiedostot ja pelipaketin fontit. Jokaisella rivillä näkyvät alkuperäisen fontin esikatselu, korvaajan valinta ja korvauksen esikatselu.
- Voit valita jokaiselle fontille erikseen jonkin seuraavista tavoista.
- **Käytä oletusfonttia**: korvaa yllä valitulla oletuskorvaavalla fontilla
- **Älä korvaa**: säilytä pelin alkuperäinen fontti, jos se sisältää jo kaikki tarvittavat merkit
- **Määritä fontti**: korvaa sovelluksen toisella fontilla
- Jos peliskripti viittaa fonttiin eri kirjoitusasulla kuin tiedostonimessä, esimerkiksi eri kirjainkoolla tai alkuvinoviivalla, viennissä korvaus tehdään silti oikein.

Jos esikatseltavia fonttitiedostoja ei ole, sivu kertoo sen suoraan. Fonteista, joita selain ei pysty jäsentämään suoraan, myös `.ttc`-fonteista, yritetään näyttää moottorin luoma kuva, mutta kaikkien merkkien näyttämistä ei taata. Itse korvaamiseen tämä ei vaikuta.

## 19. Käyttötilastot

Aloitussivu → Asetukset → Käyttötilastot

Automaattinen päivitys säilyttää sivun, lajittelun ja vierityskohdan. Raportti näyttää tunnistetut puuttuvat yksikköhinnat ja kunkin hinnan vaikutuspiiriin kuuluvien pyyntöjen määrän.

Valitse alkamis- ja päättymispäivät ja suodata projektin, palveluntarjoajan, mallin, tehtävän tai tilan mukaan. Voit tarkastella trendejä tunneittain, päivittäin, kuukausittain tai vuosittain. Valitse värit mallin, tokenin tyypin tai projektin mukaan ja vie kursori päälle nähdäksesi kunkin käytön. Napsauta palkkia tarkastellaksesi ajanjaksoa tarkemmin.

”Pyyntölokit”-näkymän aikajana kattaa kaikki suodattimia vastaavat säilytetyt tietueet. Napsauta aikajanaa tai taulukon riviä, niin näet valintaikkunassa pyynnön, vastauksen, käytön ja keston. Ota ”Seuraa uusimpia” käyttöön automaattista päivitystä varten, ja manuaalinen valinta keskeyttää seurannan.

Mallikutsujen tietueet tallennetaan paikallisesti app.db-tiedostoon. Noin 500 viimeisintä pyyntötietuetta voivat sisältää pelin tekstiä ja käännöksiä, joten jaa niitä varoen. Tietojen tyhjentäminen poistaa kaikkien projektien pyynnöt ja vastaukset, mutta käyttöyhteenveto säilyy.

Syöte jaetaan tavalliseen syötteeseen, välimuistin lukuun ja välimuistin kirjoitukseen. Osat, joiden luokkaa ei voida määrittää, näytetään erittelemättömänä syötteenä, ja raportoimattomat mittarit näytetään tuntemattomina.

Valitse kohdassa ”Määritä hinnat” valuutta ja syötä miljoonaa tokenia kohden yksikköhinnat tavalliselle syötteelle, tulosteelle, välimuistin lukemiselle ja välimuistin kirjoittamiselle. Jätä tyhjäksi, jos hinta on tuntematon, tai syötä 0, jos käyttö on ilmaista. Eri valuutat summataan erikseen.

Kun aikaperusteinen hinnoittelu on käytössä, voit valita pyynnön paikallisen ajan tai kiinteän UTC-poikkeaman. Aikajaksot voivat ylittää keskiyön, sisältävät alkuminuutin mutta eivät päättymisminuuttia, eivätkä saa olla päällekkäisiä. Kattamattomina aikoina käytetään oletushintaa. Jos historiatiedosta puuttuu aikatarkkuus eikä sovellettavaa hintaa voida määrittää, alkuperäinen kustannus säilytetään.

Oletuksena vain tallennuksen jälkeen lähetetyt pyynnöt hinnoitellaan. Kun valitset ”Korvaa aiemmat kustannukset” ja vahvistat, nykyisen määrityksen, päätepisteen ja mallin tarkasti hinnoiteltavat tietueet lasketaan uudelleen uusilla hinnoilla. Epävarmat tietueet säilyttävät alkuperäiset arvonsa, ja alkuperäiset hintatiedot säilytetään.

Vaihda yksikköhinnat uudelleen, kun vaihdat palveluntarjoajaa tai API-osoitetta.

**Aloitussivu → Asetukset → Käyttötilastot → Kiintiöt ja budjetit · Vain paikallisesti**

- **Samanaikaisten pyyntöjen yhteinen enimmäismäärä · RPM · TPM** Rajat ovat yhteisiä kaikille projekteille. RPM rajoittaa pyyntöjen ja TPM tokenien määrää minuutissa. 0 tarkoittaa rajatonta.
- **Päivittäinen kuluraja** Budjettivaroitus vain ilmoittaa tilanteesta. Tiukka budjetti estää pyynnöt, jos saldo ei riitä, hinta puuttuu tai enimmäisveloitusta ei ole varmistettu. Määritä päiväkohtainen raja valuutan ja UTC-aikaeron mukaan. Tiukka budjetti varaa laskutettavan syötteen ja tulosteen enimmäiskulun ennen jokaista yritystä, myös uusintayritystä. Se estää pyynnöt myös, jos valuutta ei kuulu budjettiin tai saldoa ei tiedetä.
- **Mallin laskutettavan syötteen yläraja (Token)** Anna palveluntarjoajalta varmistettu pyyntökohtainen raja, joka kattaa viestit, työkalut ja välimuistin.
- **Tarkistettava → Vahvista kulu** Käytä palveluntarjoajan laskua. Älä merkitse tuntematonta kulua nollaksi (0). Älä syötä avaimia tai viestien sisältöä. Jos varaus ylittyy, vahvista kulu kohdassa ”Tilitetty” ennen uusia pyyntöjä.

> Jos päivität versiosta v0.5.16, säilyneet vanhat pyyntötiedot ovat nähtävillä, mutta niitä ei lisätä käyttöyhteenvetoon. Tarkista historialliset kustannukset palveluntarjoajan laskusta.

## 20. Asetukset

**Mieltymykset → Lähiverkkopalvelu** · Oletuksena pois käytöstä. Yhdistä HTTPS-yhteydellä käyttöönoton jälkeen. Ota käyttöön vain luotetussa verkossa. Kirjautuneet voivat muokata projekteja, käynnistää tehtäviä ja käyttää määritettyjä maksullisia malleja.

Paikallinen palvelu käyttää ensisijaisesti porttia 7861 ja lähiverkkopalvelu porttia 7862, ellet muuta oletuksia. Jos ensisijainen portti on käytössä tai järjestelmän varaama, palvelu valitsee automaattisesti vapaan portin ja näyttää sekä ensisijaisen että käytössä olevan osoitteen. Asetukset säilyvät ennallaan. Seuraavalla käynnistyskerralla palvelu kokeilee ensin alkuperäistä porttia. Tarkista käytössä oleva HTTPS-osoite lähiverkkopalvelun asetuksista.

Jos vanha osoite ei enää toimi verkon vaihtamisen jälkeen, tarkista ehdotettu tietokoneen paikallinen IPv4-osoite ja valitse sitten ”Käytä asetuksia”. Jos jätät salasanakentän tyhjäksi, nykyinen salasana säilyy.

- Salli lähiverkkoyhteydet → LAN IPv4 → Portti (7862) → Salasana (Vähintään 12 merkkiä) → Käytä asetuksia
- `https://192.168.1.10:7862` · Käyttäjänimi `rt` · Tarkista itse allekirjoitetun varmenteen SHA-256-sormenjälki ennen kirjautumista.
- Ympäristömuuttujien hallinnassa · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Vähintään 12 merkkiä)
- **Valitse tiedosto** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Polku → Suora luku ilman lähetystä. Valitse pääpaketti ja sen osat yhdessä.
  - LAN → HTTPS

Sovellus seuraa oletuksena järjestelmän kieltä. Asetuksissa voit vaihtaa kieltä, jota käytetään käyttöliittymässä, koko kehotesarjassa ja uusissa analyysiselityksissä. Uusien projektien käännöksen kohde on oletuksena sovelluksen kieli, ja voit valita toisen kohteen asetuksissa tai projektia luotaessa. Olemassa olevat projektit säilyttävät kiinteän kohteensa. Kielen vaihtaminen ei kirjoita uudelleen pelin käännöksiä, aiempia analyyseja eikä käynnissä olevia tehtäviä. Seuraava ajastettu tehtävä käyttää käynnistyessään voimassa olevaa sovelluksen kieltä.

Asetukset tallennetaan automaattisesti. Jos tallennus epäonnistuu, napsauta ”Yritä tallentaa uudelleen”. Datakansion siirto vaatii yhä erillisen vahvistuksen. Asetuksista löydät ohjelman tiedot ja voit tarkistaa päivitykset.

Jos päivität vanhasta versiosta muussa kuin kiinalaisessa järjestelmässä, tarkista ensin ohjelmiston kieli. Vanhat yksinkertaistetun kiinan mukautetut mallit säilyvät yksinkertaistetun kiinan alla. Jos haluat jatkaa niiden käyttöä, palaa yksinkertaistettuun kiinaan tai kopioi ne kehoteasetuksissa nykyisen kielen luonnokseen, tarkista ne ja tallenna.

Päivityksen jälkeen voit valita ”Säilytä nykyiset asetukset” tai ”Avaa asennusvelho”. Asetusten säilyttäminen ei ota alkuperäisen pelin automaattista varmuuskopiointia käyttöön.

Muuta lokien säilytyspäiviä kohdassa ”Sovellusloki → Lokiasetukset”.

## 21. Projektin kieli

Kun avaat vanhan projektin ensimmäisen kerran, tarkista ensin kohdekieli ja kirjoituskerros. Vahvistus ei muunna käännöksiä. Esikatsele ensin vaikutuksen alaiset kohteet ja päätä sitten, siirrätkö, arkistoitko vai palautatko ne.

Lähdekielen tunnistuksen korjaaminen ei muuta käännöksen kohdetta. Version päivitys, korjaus ja tuotu projektipaketti säilyttävät projektin alkuperäisen kohteen. Projektien välinen tuonti on mahdollista vain, kun kohteet ovat samat, eikä yksinkertaistetun ja perinteisen kiinan projekteja voi tuoda suoraan toisiinsa. Jos vanhassa projektissa on tunnistamaton käännöskerros, varmuuskopioi se ensin ja tarkista sitten olemassa olevien käännösten kieli projektin kielipaneelista. Vahvistus ei muunna olemassa olevia käännöksiä.

### Lähdekielen tila

Automaattinen tunnistus → Määritä manuaalisesti / Tuntematon (varovainen)

Uudelleentunnistus päivittää vain offline-tunnistuksen tulokset ja perusteet. Manuaalisesti lukitut kielet ja ohitukset säilytetään. Esikatsele vaikutukset ennen tilan tai kielen muuttamista.

Yksittäisen rivin asetukset ovat etusijalla tiedosto- tai kohtauskohtaisiin manuaalisiin ohituksiin nähden, ja niiden jälkeen peritään projektin asetukset tai paikallinen automaattinen tunnistus.

### Aktiivinen kirjoituskerros

Aktiivinen kerros erottaa kirjainkoon. Vain luku -oikeudella olevia vanhoja kerroksia voi tarkastella ja siirtää, ja ei-aktiivisille kerroksille voi esikatsella arkistoinnin ja palautuksen.

- Vain aktiivisen kerroksen kääntämättömät kohteet täydennetään, eikä olemassa olevia käännöksiä tai manuaalisia sidoksia korvata. Lähdekerroksen omat kohteet ja alkuperäiset muiden kuin kohdekerroksen tiedostot säilytetään vain lukuoikeudella.
- Arkistointi siirtää päätaulukosta vain vahvistetut, ei-aktiivisten kerrosten vanhat rivit ja tallentaa täydellisen palautustilannekuvan. Aktiivista kerrosta ei kirjoiteta uudelleen, eikä tavallinen uudelleenskannaus arkistoi rivejä.
- Palautus palauttaa erän tilannekuvan mukaisesti alkuperäiset tunnukset, mallit, käännökset, manuaaliset vahvistukset ja yhteysviittaukset. Myöhemmin lisättyjä tietoja ei korvata.

## 22. Projektin yleiskatsaus

Avaa tehtäväkeskus aloitussivun sivupalkista. Projektissa tehtäväkeskus avataan yläpalkista. Projektin sivupalkissa ei ole siihen linkkiä. Vaihda teemaa välilehtipalkissa ja tarkista versio sekä saatavilla olevat päivitykset asetuksista.

Tarkistukset ennen käännöstä → Nimiyhteyksien tarkistus / Upotetun tekstin tarkistus

Tarkista ensin nimet, termit ja tyyli, ja käännä sitten käyttöliittymä ja dialogit erissä. Tarkista ennen vientiä fontit, muuttujat ja tunnisteet. Kun olet purkanut valmiin paketin, testaa valikot, tallennukset ja haarat oikeasti.

### Tehtäväkeskus

Projektissa on tilarivi ja esiin vedettävä tehtäväpaneeli. Taustatehtävät jatkuvat, vaikka palaisit aloitussivulle tai sulkisit projektin välilehden.

Vanhat tehtävät näkyvät projektissa vain luku -tilassa, jos niiden voidaan varmistaa kuuluvan kyseiseen projektiin. Jos tehtävän projektia ei voida varmistaa, voit tarkastella sen tietoja aloitussivun tehtäväkeskuksessa.

Mitattavissa vaiheissa edistymispalkin yläpuolella näkyvät käsitelty määrä ja kokonaismäärä, esimerkiksi `12/30` tai `80/200 MiB`.

Edistymispalkin alla oleva loki näyttää vaiheet, erät ja tulokset aikaleimoineen. Sovellus hylkää uudet tehtävät ja tavalliset muokkaukset, jotka ovat ristiriidassa käynnissä olevan tehtävän kanssa. Voit tallentaa käännöksiä käsin mallin kääntäessä. Tietoja tuhoavat toimet, kuten kyseisten käännösten tyhjentäminen kerralla, on tällöin estetty. Yritä uudelleen, kun nykyinen tehtävä on päättynyt.

Kun suljet selaimen, tehtävät jatkuvat niin kauan kuin taustapalvelu on käynnissä. Avaa käyttöliittymä uudelleen nähdäksesi edistymisen. Palvelun sulkeminen keskeyttää tehtävät.

Jos tehtävä epäonnistuu tai keskeytyy, tarkista ensin alkuperäinen tehtävä tehtäväkeskuksessa. Kun uudelleenyritys on mahdollinen, käsitellään vain alkuperäisen laajuuden keskeneräiset kohteet. Jos laajuutta ei voi varmistaa, palaa alkuperäiselle sivulle ja valitse kohteet uudelleen. Jo lähetetyt pyynnöt voivat yhä veloittaa.

### Käyttötilastot

Mallikutsujen tietueet tallennetaan paikallisesti app.db-tiedostoon. Noin 500 viimeisintä pyyntötietuetta voivat sisältää pelin tekstiä ja käännöksiä, joten jaa niitä varoen. Tietojen tyhjentäminen poistaa kaikkien projektien pyynnöt ja vastaukset, mutta käyttöyhteenveto säilyy.

### Usein kysytyt kysymykset

- **Projektiluettelo on tyhjä päivityksen jälkeen.** Tarkista ensin kohdasta ”Polkuasetukset” datakansio ja ulkoinen levy. Säilytä vanha ja uusi kansio ja varmista vanhojen projektien sijainti ennen siirtoa. Älä korvaa alkuperäistä dataa tyhjällä kansiolla.
- **Käännös on olemassa, mutta viennin jälkeen näkyy lähdeteksti.** Vertaa kohdassa ”Projektin kieli” aktiivista kerrosta ja skriptin kielitunnistetta, huomioi kirjainkoko, ja tarkista sitten sijaintia vailla olevat kohteet sekä muuttuja- ja tunnistevaroitukset. Varmuuskopioi ensin ja esikatsele vaikutuksen alaiset kohteet, jotta vältyt maksulliselta uudelleenkäännökseltä.
- **Vanhassa tehtävässä ei ole uudelleenyrityspainiketta.** Kun alkuperäisen tehtävän laajuus puuttuu, projektin sisältö on muuttunut tai täydennettäviä kohteita ei enää ole, tarkista ensin tallennetut tulokset ja palaa sitten alkuperäiselle sivulle valitsemaan vielä käännettävät kohteet.
