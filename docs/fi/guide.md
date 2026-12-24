# Ren'Py-käännöstyökalu · Käyttöopas

[README](README.md) · [Lataa](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Tuo pelikansio tai ZIP-tiedosto paikalliseen projektiin Ren'Py-käännöstyökalulla, tarkista käännökset ja vie pelistä testattava kopio.

> Tuo vain pelejä, joihin luotat ja joiden käsittelyyn sinulla on lupa. Mallille lähetettävät pyynnöt voivat sisältää lähdetekstiä, käännöksiä ja kontekstia, ja niistä voi aiheutua kuluja. Kokeile kääntää ensin pieni määrä tekstiä.

Mallin asetukset → Projektien hallinta → Nimet ja hahmot → Käyttöliittymän tekstit → Vuoropuhelu → Fonttiasetukset → Pelin vienti

## 1. Mallin asetukset

![Mallin asetukset](../screenshots/07-settings.png)

Valitse palveluntarjoaja tai määritä oma yhteensopiva päätepiste. Anna avain ja mallin ID sekä tarkista konteksti-ikkuna ja tulosteen enimmäispituus. Testaa yhteys, tallenna määritys ja ota se käyttöön.

Aktiiviset asetukset koskevat kaikkia projekteja. Malliluetteloa haettaessa tehdään kysely vain mallihakemistoon. Anna palvelun todelliset rajat. Päättelyyn käytetyt tokenit voivat kuluttaa tulostekiintiötä. Jos tulosteen enimmäispituuden kenttä on päivityksen jälkeen tyhjä, täytä se uudelleen.

Lisäasetuksissa voit säätää lämpötilaa ja päättelytilaa. Eksplisiittinen välimuisti on oletuksena pois käytöstä ja toimii vain tietyillä päätepisteen ja mallin yhdistelmillä. Välimuistiin kirjoittaminen tai tietojen säilyttäminen siellä voi olla maksullista.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Polkuasetukset

![Polkuasetukset](../screenshots/11-paths.png)

Ohjelma etsii pelimoottorin versiota vastaavan SDK:n ja yrittää ladata sen tarvittaessa. Jos käytössä on korvaava versio, tarkista tehtäväloki. Odota ennen tietojen siirtoa, että tehtävät ovat valmistuneet, ja valitse tyhjä kansio. Älä sulje ohjelmaa siirron aikana.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Vie ennen päivitystä projektipaketti, sulje taustapalvelu ja kopioi koko tietokansio. Ota pelitiedostoista erillinen varmuuskopio. Kun palaat vanhaan versioon, avaa päivitystä edeltävä kopio vanhalla ohjelmaversiolla ja säilytä uudessa versiossa tehdyt käännökset erikseen.

> Tallenna varmuuskopio molempien kansioiden ulkopuolelle ja varaa tilaa täydelle kopiolle. Sovellus kopioi ja tarkistaa tiedostot ennen vaihtoa ja poistaa sitten vain samanlaiset alkuperäistiedostot. Päivitys ei edellytä siirtoa.

## 3. Projektien hallinta

![Projektien hallinta](../screenshots/01-projects.png)

Valitse projektia luodessasi yksi 41 kohdekielestä. Oletuksena kohdekieli määräytyy käyttöliittymän kielen mukaan. Voit määrittää sen myös asetuksissa. Jos haluat kääntää pelin toiselle kielelle, luo alkuperäisestä pelistä uusi projekti.

Valitse alkuperäisen pelin kansio, jossa on game-alikansio. Voit myös ladata ZIP-tiedoston tai luoda projektin varmuuskopiosta. Jos lähdekoodi puuttuu, unrpyc voi olla tarpeen. Jos kohdekielinen käännös löytyy, voit säilyttää sen, poistaa sen vain työkopiosta tai peruuttaa toiminnon.

![Projektien hallinta](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Projektipaketti säilyttää käännöstyön. Alkuperäisen pelin varmuuskopiota käytetään korjaamiseen tai uuden projektin luomiseen. Viety peli on testausta varten. Nämä kolme eivät korvaa toisiaan.

### Pelien varmuuskopiot

Projektin poistaminen säilyttää alkuperäisen pelin varmuuskopion. Voit lisätä vanhaan projektiin saman version varmuuskopion. Ulkoisen varmuuskopiokansion vaihtaminen jättää vanhat kopiot alkuperäiseen sijaintiinsa. Tarkista niihin liitetyt projektit ennen siivousta.

`backups/originals/` · SHA-256

## 4. Nimet ja hahmot

![Nimet ja hahmot](../screenshots/02-names.png)

Päätä ensin päähenkilöiden käännetyt nimet. Joukkotoiminnot täydentävät vain puuttuvat tiedot. Alkuperäisen nimen säilyttäminen vaikuttaa teksteihin, jotka on jo linkitetty hahmoon. Käännettyjen nimien tyhjennys poistaa valittujen hahmojen käsin määritetyt nimet. Analyysin tyhjennys poistaa ainoastaan hahmoprofiilit.

### Nimien linkitysten tarkistus

Vertaa alkuperäistä tekstiä ja käännöstä. Vahvista linkitys, tee se käsin tai ohita kohde. Voit kumota jo käsitellyille kohteille tehdyt toimet. Taulukon otsikkoriviltä tehty valinta kattaa kaikki suodatettujen tulosten sivut. Tarkista valittujen kohteiden määrä ennen lähettämistä.

Varmista ensin, mitä lähetetään tarkistettavaksi ja miten aiempia tuloksia käsitellään. Henkilönnimien tarkistuksessa voit pyytää pelkkiä ehdotuksia tai ottaa ehdot täyttävät tulokset käyttöön automaattisesti. Erän kumoaminen säilyttää myöhemmät muutokset.

> Tuo vain pelejä, joihin luotat ja joiden käsittelyyn sinulla on lupa. Mallille lähetettävät pyynnöt voivat sisältää lähdetekstiä, käännöksiä ja kontekstia, ja niistä voi aiheutua kuluja. Kokeile kääntää ensin pieni määrä tekstiä.

## 5. Käyttöliittymän tekstit

![Käyttöliittymän tekstit](../screenshots/03-strings.png)

Hae alkuperäisestä tekstistä tai käännöksestä. Voit valita nykyisen sivun taulukon otsikkoriviltä tai kaikki suodatetut tulokset valikosta. Valittujen kohteiden kääntäminen täydentää vain tyhjät kentät. Muokkaa napsauttamalla käännöstä ja tallenna painamalla Ctrl/⌘+Enter. Tarkista muuttujat ja merkinnät esikatselussa ennen joukkokorvausta.

### Upotetut tekstit

Paikallinen tarkistus ei kutsu mallia. Tarkista lähdekoodista, ettei pelilogiikan avaimia tulkita näytettäviksi teksteiksi. Tekoälytarkistuksessa lähetetään asiaankuuluva koodi. Kun otat poimitut tekstit käyttöön, toiminto käsittelee kaikki odottavat kohteet nykyisestä suodatuksesta riippumatta.

Tarkista virheen tai keskeytyksen jälkeen ensin alkuperäinen tehtävä tehtäväkeskuksesta. Jos tehtävää voi yrittää uudelleen, käsitellään vain alkuperäisen rajauksen keskeneräiset kohteet. Jos rajausta ei voi varmistaa, palaa alkuperäiselle sivulle ja tee valinta uudelleen. Jo lähetetyistä pyynnöistä voidaan silti veloittaa.

## 6. Vuoropuhelu

![Vuoropuhelu](../screenshots/04-dialogue.png)

Suodata hahmon mukaan. Lisätoimintojen valikossa voit kirjoittaa tai luoda tyylioppaan. Perusteellinen tila käyttää kaikkea viiteaineistoa. Kevyt tila säilyttää termit, nimet ja käännösehdotukset. Pelkkä erätila ei liitä mukaan viiteaineistoa.

### Hienosäätö ja pysäyttäminen

Viitekohteiden määräksi voi asettaa 0–200. Eräkäsittely käyttää vain kunkin erän ensimmäistä kohdetta edeltävää kontekstia. Erän koko säätyy automaattisesti. Kun valitset pysäytyksen nykyisen erän jälkeen, ohjelma odottaa vastauksia jo lähetettyihin pyyntöihin ja tallentaa kelvolliset käännökset.

Tarkista virheen tai keskeytyksen jälkeen ensin alkuperäinen tehtävä tehtäväkeskuksesta. Jos tehtävää voi yrittää uudelleen, käsitellään vain alkuperäisen rajauksen keskeneräiset kohteet. Jos rajausta ei voi varmistaa, palaa alkuperäiselle sivulle ja tee valinta uudelleen. Jo lähetetyistä pyynnöistä voidaan silti veloittaa.

## 7. Sanasto

![Sanasto](../screenshots/05-glossary.png)

Lisää alkuperäinen teksti, käännös ja tyyppi. Suodata lähteen mukaan ja muokkaa käännöstä napsauttamalla sitä. Kun valinta ulottuu usealle sivulle, tyhjennys poistaa vain käännökset. Poistotoiminto poistaa valitut termit pysyvästi.

Kun sanasto on käytössä, asiaankuuluvia termejä voi käyttää myöhempien käännösten tukena. Termien muuttaminen ei kirjoita aiempia käännöksiä uudelleen.

## 8. Käännösten vienti ja tuonti

Voit viedä käännökset Excel-, Word-, TXT- tai JSON-muodossa. Kun tuot JSON-tiedoston takaisin, kohteet yhdistetään alkuperäisen tekstin perusteella. Kääntämiseen tarkoitettu Word-tiedosto tuodaan takaisin rivi kerrallaan. Säilytä tyyppi, laajuus, rivimäärä ja järjestys. Projektien välisessä tuonnissa kohdekielen on oltava sama. Esikatsele ristiriidat ensin.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Projektipaketti säilyttää käännöstyön. Alkuperäisen pelin varmuuskopiota käytetään korjaamiseen tai uuden projektin luomiseen. Viety peli on testausta varten. Nämä kolme eivät korvaa toisiaan.

## 9. Juonen haarautumiskaavio

![Juonen haarautumiskaavio](../screenshots/09-story-graph.png)

Kun kaavio on luotu, voit avata haaroja, etsiä kohtauksia tai siirtyä suoraan loppuratkaisuun. Kaavion luominen uudelleen voi kutsua mallia uudestaan. Dynaamisia siirtymiä voi puuttua. Tekoälyn yhteenvedot on tarkoitettu suuntaa antaviksi. Kokeellinen renderöinti pelimoottorilla suorittaa pelin koodia. Ota se käyttöön vain peleissä, joihin luotat.

## 10. Hahmojen suhdekaavio

![Hahmojen suhdekaavio](../screenshots/10-relations.png)

Suodata ryhmittymän mukaan tai tarkastele, mitkä hahmot esiintyvät yhdessä. Tekoäly voi päätellä suhteita väärin. Voit lisätä suhteita käsin, ja ne säilyvät kaaviota luotaessa uudelleen. Pelimoottorilla renderöinnin asetus on yhteinen juonikaavion kanssa.

## 11. Pelin vienti

![Pelin vienti](../screenshots/06-export.png)

Lisää ensin fontit ja tarkista kääntämättömät kohteet ja vientivaroitukset. Pelin tuesta riippuen voit valita oletuskielen, kelluvan kuvakkeen tai peliin upotetun painikkeen. Jos pelissä on jo kielivalikko, testaa viety peli sen kautta.

Korjaa rikkoutuneet muuttujat tai tunnisteet kohde kerrallaan. Muuten kyseisissä kohteissa säilyy vietäessä lähdeteksti. Jos kohteen käännös on ristiriidassa samannimisen termin tai henkilönnimen kanssa, kohteen käännös on etusijalla.

Viennin yhteydessä tarkistetaan käännösvirheet ohjelmakoodissa. Automaattinen korjaus voi tehdä mallikutsuja, muokata käännöksiä tai ohittaa ongelmallisen upotetun tekstin. Jos vienti ei vieläkään onnistu, etsi tarkistettava skripti tehtävälokista.

`exports/<project>/<project>-translated.zip`

Tarkista ensin henkilönnimet, termit ja tyyli. Käännä sitten käyttöliittymä ja vuoropuhelut erissä. Tarkista fontit, muuttujat ja tunnisteet ennen vientiä. Pura viety peli ja testaa valikot, tallennukset ja tarinan haarat itse pelissä.

## 12. Peliversion päivitys ja projektin korjaus

Kun pelistä on saatavilla uusi versio, valitse version päivitys, osoita alkuperäisen pelin uusi versio ja tarkista päivitysraportti. Tavallinen ohjelmapäivitys päivittää projektitietokannan automaattisesti. Jos vanhan projektin vienti ei onnistu, korjaa projekti alkuperäisen pelin samalla versiolla tai projektiin liitetyllä varmuuskopiolla. Vältä jo käännetyn vientipaketin käyttämistä.

### Päivitys ja paluu aiempaan versioon

Vie ennen päivitystä projektipaketti, sulje taustapalvelu ja kopioi koko tietokansio. Ota pelitiedostoista erillinen varmuuskopio. Kun palaat vanhaan versioon, avaa päivitystä edeltävä kopio vanhalla ohjelmaversiolla ja säilytä uudessa versiossa tehdyt käännökset erikseen.

> Voit valita asennuskielen. Ensimmäisellä kerralla oletuksena on Windowsin näyttökieli tai englanti, jos näyttökieltä ei tueta. Päivityksessä ehdotetaan edellistä valintaa ja asennuksen poistossa käytetään asennuskieltä. Windowsissa tiedot säilytetään oletusarvoisesti asennusta poistettaessa. Vuorovaikutteisessa poistossa voit vahvistaa sovelluksen tietojen, myös projektien ja paikallisten varmuuskopioiden, poistamisen näytetystä kansiosta. Hiljaisessa poistossa tiedot säilytetään aina.

**Windows · v0.1.0–v0.5.16**　Windowsissa asennuksen poistaminen poistaa koko asennuskansion. Säilytä tiedot ja varmuuskopiot sen ulkopuolella.

Kun avaat vanhan projektin ensimmäistä kertaa, tarkista kohdekieli ja taso, jolle muutokset tallennetaan. Kielen vahvistaminen ei muunna käännöksiä. Esikatsele asianomaiset kohteet ennen kuin päätät niiden siirtämisestä, arkistoinnista tai palauttamisesta.

## 13. Kehoteasetukset

Projektikohtaiset pohjat ohittavat yleiset pohjat. Käyttöliittymän kieli määrää, mitä pohjia käytetään. Vanhat yksinkertaistetun kiinan mukautukset säilyvät kyseisen kielen alla. Jos kohdemuuttujia puuttuu, tarkista pohja ennen kuin vahvistat sen käytön tai vaihdat sisäiseen pohjaan. Esikatselu ilman verkkoyhteyttä käyttää synteettisiä esimerkkejä.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Sovellusloki

Suodata hakusanan, lokitason ja moduulin mukaan. Lokiasetuksissa voit viedä diagnostiikkapaketin, josta arkaluonteiset tiedot on peitetty, tai ottaa yksityiskohtaisen lokituksen tilapäisesti käyttöön. Oletussäilytysaika on 30 päivää. Säilytysajan lyhentäminen poistaa vanhentuneet lokit pysyvästi. Mallipyyntöjen lokia hallitaan erikseen.

`logs/` · `app.log`

### Pyyntöloki

Noin 500 uusimman pyynnön tiedoissa voi olla alkuperäistä tekstiä ja käännöksiä. Tietojen tyhjentäminen poistaa kaikkien projektien pyynnöt ja vastaukset. Käyttöyhteenveto säilyy.

## 15. Ajoitetut tehtävät

Valitse projekti ja laajuus ja määritä ajastin, kellonaika tai aikaväli. Aikaväli voi jatkua yli keskiyön. Kun aikaväli päättyy, käynnissä olevat tehtävät peruutetaan. Palvelun ollessa pysäytettynä väliin jääneitä ajoja ei suoriteta jälkikäteen. Tarkista vahvistusta odottavat pohjat käsin ennen käynnistämistä.

`23:00–05:00`

Selaimen sulkemisen jälkeen tehtävät jatkuvat, kunhan taustapalvelu on käynnissä. Voit seurata edistymistä avaamalla käyttöliittymän uudelleen. Palvelun sulkeminen keskeyttää tehtävät.

Tarkista virheen tai keskeytyksen jälkeen ensin alkuperäinen tehtävä tehtäväkeskuksesta. Jos tehtävää voi yrittää uudelleen, käsitellään vain alkuperäisen rajauksen keskeneräiset kohteet. Jos rajausta ei voi varmistaa, palaa alkuperäiselle sivulle ja tee valinta uudelleen. Jo lähetetyistä pyynnöistä voidaan silti veloittaa.

## 16. MCP-yhteys

![MCP-yhteys](../screenshots/12-mcp.png)

Kopioi toiminnon käyttöönoton jälkeen käytössä oleva päätepiste ja valitse asiakasohjelmassa Streamable HTTP. Muodosta yhteys uudelleen, kun vaihdat valikoitujen työkalujen ja kaikkien työkalujen välillä. Käyttötunniste suojaa ainoastaan MCP-päätepistettä. Paikallinen Web API ei kuulu suojauksen piiriin. Salli käyttö vain luotetuille asiakasohjelmille.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Ohjelman fontit

Lisää fontteja, joissa on tarvittavat merkit ja joiden jakelu on sallittu. Voit valita useita tiedostoja kerralla. Vienti keskeytyy, jos käyttökelpoista fonttia ei ole. Tarkista ennen fontin poistamista, mitkä projektit käyttävät sitä.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Fonttiasetukset

Määritä nykyiselle projektille oletusarvoinen korvaava fontti. Voit myös säilyttää alkuperäisen fontin tai valita muun korvaavan fontin kullekin fontille erikseen. Vie peli uudelleen muutosten jälkeen ja tarkista pelissä puuttuvat merkit, merkkien liittyminen toisiinsa, rivinvaihdot ja oikealta vasemmalle ladottu teksti.

Tarkista ensin henkilönnimet, termit ja tyyli. Käännä sitten käyttöliittymä ja vuoropuhelut erissä. Tarkista fontit, muuttujat ja tunnisteet ennen vientiä. Pura viety peli ja testaa valikot, tallennukset ja tarinan haarat itse pelissä.

## 19. Käyttötilastot

Suodata ajanjakson, projektin, palveluntarjoajan ja mallin mukaan. Katso pyynnön tiedot napsauttamalla sitä. Hinta annetaan miljoonaa tokenia kohti. Tyhjä kenttä tarkoittaa tuntematonta hintaa ja nolla maksutonta käyttöä. Hintoja voi määrittää ajanjaksoittain. Aiempien kustannusten laskeminen uudelleen edellyttää erillistä vahvistusta.

### Pyyntöloki

Noin 500 uusimman pyynnön tiedoissa voi olla alkuperäistä tekstiä ja käännöksiä. Tietojen tyhjentäminen poistaa kaikkien projektien pyynnöt ja vastaukset. Käyttöyhteenveto säilyy.

`data/app.db`

> Kun päivität versiosta v0.5.16, aiempien pyyntöjen tallennetut tiedot näkyvät edelleen, mutta niitä ei lasketa kokonaiskäyttöön. Tarkista aiemmat veloitukset palveluntarjoajan laskuista.

## 20. Asetukset

Ohjelma käyttää oletuksena järjestelmän kieltä. Kielivalinta vaikuttaa myös kehotteisiin ja uusiin analyyseihin. Käyttöliittymän kielen vaihtaminen säilyttää olemassa olevat käännökset. Asetukset tallennetaan automaattisesti. Jos tallennus epäonnistuu, voit yrittää uudelleen. Tietokansion siirtäminen edellyttää erillistä vahvistusta.

Valitse projektia luodessasi yksi 41 kohdekielestä. Oletuksena kohdekieli määräytyy käyttöliittymän kielen mukaan. Voit määrittää sen myös asetuksissa. Jos haluat kääntää pelin toiselle kielelle, luo alkuperäisestä pelistä uusi projekti.

## 21. Projektin kieli

Lähdekieli voidaan tunnistaa automaattisesti tai määrittää käsin. Rivikohtaiset korjaukset ohittavat tiedosto- ja kohtausasetukset. Kirjoituskohteena olevan käännöskerroksen nimessä isot ja pienet kirjaimet erotetaan toisistaan. Siirto täydentää vain puuttuvat tiedot ja säilyttää käsin tehdyt linkitykset. Kun käytöstä poistetut käännöskerrokset on arkistoitu, voit esikatsella palautusta eräkohtaisesti.

Kun avaat vanhan projektin ensimmäistä kertaa, tarkista kohdekieli ja taso, jolle muutokset tallennetaan. Kielen vahvistaminen ei muunna käännöksiä. Esikatsele asianomaiset kohteet ennen kuin päätät niiden siirtämisestä, arkistoinnista tai palauttamisesta.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Projektin yleiskatsaus

Katso käännöstyön edistyminen ja ehdotukset seuraaviksi toimiksi. Ennen kääntämistä tehtävästä tarkistuksesta voit siirtyä nimien linkityksiin tai upotettujen tekstien tarkistukseen. Voit avata aloitusoppaan uudelleen milloin tahansa Ohje-valikosta.

Tarkista ensin henkilönnimet, termit ja tyyli. Käännä sitten käyttöliittymä ja vuoropuhelut erissä. Tarkista fontit, muuttujat ja tunnisteet ennen vientiä. Pura viety peli ja testaa valikot, tallennukset ja tarinan haarat itse pelissä.

### Tehtäväkeskus

Päivitä sivu, niin näet tehtävät uudelleen. Jos tehtävä vaatii vahvistuksen, avaa se ja tarkista, mikä asia pitää selvittää ennen jatkamista.

Selaimen sulkemisen jälkeen tehtävät jatkuvat, kunhan taustapalvelu on käynnissä. Voit seurata edistymistä avaamalla käyttöliittymän uudelleen. Palvelun sulkeminen keskeyttää tehtävät.

Tarkista virheen tai keskeytyksen jälkeen ensin alkuperäinen tehtävä tehtäväkeskuksesta. Jos tehtävää voi yrittää uudelleen, käsitellään vain alkuperäisen rajauksen keskeneräiset kohteet. Jos rajausta ei voi varmistaa, palaa alkuperäiselle sivulle ja tee valinta uudelleen. Jo lähetetyistä pyynnöistä voidaan silti veloittaa.
