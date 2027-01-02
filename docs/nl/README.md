<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logo van de Ren'Py-spelvertaler">

# Ren'Py-spelvertaler

**Een complete AI-vertaalomgeving voor visual novels**
<br>
<sub>Van spelimport met automatisch uitpakken en nauwkeurig vertalen op basis van personageprofielen tot naadloos bijwerken naar een nieuwe versie en exporteren met één klik, met automatisch herstel van compilatiefouten</sub>

<br>

[![Nieuwste versie](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Nieuwste%20versie)](https://github.com/yschdxm/renpy-translator/releases)
[![Totaal aantal downloads](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Totaal%20aantal%20downloads)](https://github.com/yschdxm/renpy-translator/releases)
[![Ondersteunde platforms](https://img.shields.io/badge/Ondersteunde%20platforms-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py-engine](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Steun%20de%20ontwikkeling-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Veelvoorkomende knelpunten](#waarom-deze-tool) · [Kernfuncties](#kernfuncties-in-één-oogopslag) · [Vertaalproces](#vertalen-in-vijf-stappen) · [Snel downloaden](#snel-aan-de-slag) · [Volledige handleiding](guide.md) · [Ontwikkeling en architectuur](#ontwikkeling-en-technische-architectuur) · [Steun de ontwikkeling](#-steun-de-ontwikkeling)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Geanimeerde hoofddemo van de Ren'Py-spelvertaler" width="100%">
</picture>

</div>

**Importeren**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Exporteren**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimenteel)

Pak het Android-zipbestand volledig uit en installeer de APK volgens README.txt. Selecteer bij de eerste start de map of alle .rtdata-bestanden tegelijk. De installatiehandleiding en de meldingen in de app over het kiezen van delen gebruiken de doeltaal van het project. Het systeemvenster voor bestandsselectie gebruikt de taal van het apparaat.

- **ZIP met originele structuur**　Bij succes wordt het gelijknamige bestand vervangen.
- **Per platform**　Elke batch bewaart de pakketten per platform.

<br>

## Waarom deze tool?

Bij het lokaliseren van een Ren'Py-visual novel op de traditionele manier gaat vaak 80% van het werk op aan **uitpakfouten, storende machinevertalingen, dubbel werk na updates en crashes bij export**. Deze tool pakt de concrete knelpunten in het hele vertaalproces aan.

| De nachtmerrie van traditionele Ren'Py-lokalisatie | De aanpak van de Ren'Py-spelvertaler |
| :--- | :--- |
| **Problemen met uitpakken en de runtimeomgeving**<br>Archieven in `.rpa`, ontbrekende broncode bij `.rpyc` en niet-passende SDK-versies voor Ren'Py 7.x en 8.x | **Maak met één klik een project door een map te kiezen of een zipbestand te slepen**. De engineversie wordt automatisch herkend. De tool downloadt bij voorkeur de juiste SDK en pakt uit en decompileert automatisch, zodat je meteen kunt beginnen. |
| **Machinevertalingen halen je uit het verhaal**<br>Namen worden willekeurig vertaald, vaste termen wisselen en alle personages klinken hetzelfde. | **Nauwkeurig vertalen met contextgevoelige AI**. Eén aanroep vertaalt namen en maakt profielen van persoonlijkheden en spreekgewoonten. De woordenlijst wordt automatisch opgebouwd en relevante termen worden gericht per batch toegevoegd. Dat bespaart tokens. |
| **Gemiste vertalingen en enginecrashes bij export**<br>Knoppen zonder `_()` in de broncode worden gemist, losse `%` veroorzaken fouten en hard gecodeerde Engelse lettertypen geven blokjes weer. | **Ingesloten tekst scannen en compilatiefouten bij export automatisch herstellen**. De tool scant de broncode lokaal, biedt optionele AI-controle, ontsnapt losse `%` en vervangt lettertypen voor de vertaling. Bij export controleert de SDK het resultaat en probeert de tool compilatiefouten automatisch te verhelpen. |
| **Een spelupdate doet al het vertaalwerk teniet**<br>Na een nieuwe release van de maker zijn tienduizenden bestaande vertaalregels lastig over te zetten en te koppelen. | **Werk een project met één klik bij via ‘Versie bijwerken’**. Bestaande vertalingen worden overgenomen op basis van exact overeenkomende brontekst. Licht gewijzigde regels krijgen een voorlopige vertaling op basis van gelijkenis en komen op een controlelijst. Bij fouten of annulering wordt automatisch de vorige versie hersteld. |
| **Tienduizenden regels in batches vertalen kost veel aandacht en bij sluiten van het venster stopt alles**<br>Taken breken af bij het sluiten van de interface, niemand houdt toezicht op API-verzoeken tegen het halve nachttarief en bediening door een AI-assistent is lastig. | **Drie interfaces met achtergrondservice, geplande taken en directe MCP-koppeling**. Systeemvak, desktop en WebUI werken onafhankelijk van de achtergronddienst. Plan batchtaken die na middernacht doorlopen en laat Claude Code of Cursor de bediening rechtstreeks overnemen. |

---

## Kernfuncties in één oogopslag

Bij een nieuw project kun je uit 41 doeltalen kiezen, waaronder vereenvoudigd en traditioneel Chinees. Elk project heeft één vaste doeltaal. Voor hetzelfde spel kun je meerdere vertaalprojecten aanmaken vanuit de back-up van het origineel. De interfacetaal kan de systeemtaal volgen of handmatig worden gekozen. De toepasselijke promptregels worden geladen op basis van de interfacetaal en het projectdoel. Oudere aangepaste sjablonen kun je na controle bij het eerste gebruik behouden.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="De vijf kernfuncties in één oogopslag" width="100%">
  </picture>
</div>

<br>

### Verhaaltakkenkaart en relatiegrafiek van personages (experimenteel)

Naast het reguliere vertaal- en exportproces bevat de tool twee aanvullende visualisaties voor grote visual novels.

- **Verhaaltakkenkaart**. Analyseert spelscripts statisch, met menuopties, sprongen, aanroepen en statische reconstructie van dynamische sprongen. AI vat elke scène samen. Scènekaarten hebben miniaturen en voortgangskleuren (`groen=volledig` / `geel=gedeeltelijk` / `grijs=onvertaald`). Je kunt naar eindes springen, bij zoeken automatisch paden naar treffers uitklappen, op bestand filteren en incrementeel bijwerken.
- **Relatiegrafiek van personages**. AI leest de dialogen en leidt daaruit facties en relaties af. Je kunt op factie filteren, lijnen voor gezamenlijk optreden aan- en uitzetten en relaties handmatig toevoegen, verwijderen en wijzigen. Handmatige relaties blijven behouden als AI het diagram opnieuw berekent. Personagekaarten tonen portretten uit het spel en een lijst met relaties.
- **Engine-rendering (experimenteel)**. Pillow stelt standaard de miniaturen en personageafbeeldingen samen. Als je engine-rendering inschakelt, wordt spelcode uitgevoerd. Gebruik dit alleen voor vertrouwde spellen. De tool laat de Ren'Py-engine van het spel scènes opnieuw afspelen en renderen in een sandbox. Dit ondersteunt echte ATL-animaties, gelaagde personageafbeeldingen met layeredimage en CG-afbeeldingen.

> [!WARNING]
> **Over de experimentele functies**. De verhaaltakkenkaart is gebaseerd op statische scriptanalyse en AI-samenvattingen. De relatiegrafiek volgt uit AI-analyse van de dialogen. Beide zijn **nog niet volledig gevalideerd en hoeven niet exact overeen te komen met het werkelijke verhaal of de relaties in het spel**. Ze dienen ter oriëntatie en beïnvloeden het vertalen en exporteren niet.
> Engine-rendering is in het bijzonder experimenteel. Bij spellen met sterk aangepaste initialisatie kan de weergave mislukken of onvolledig zijn. Fouten worden expliciet gemeld, zonder stilzwijgende terugval. Je kunt de optie altijd uitschakelen om weer Pillow te gebruiken.

<details>
<summary><b>📋 Klap alle functies uit (projectbeheer, vertaling bijwerken, AI-modellen en taakdiagnose)</b></summary>

<br>

- **Projectbeheer**
  - Vanuit de projectbibliotheek op de startpagina kun je meerdere projecten tegelijk openen. Je werkt aan elk project op een eigen tabblad. Wil je twee projecten naast elkaar zien, sleep dan een tabblad uit het venster.
  - Projecten gebruiken standaard het algemene model. Kies eventueel een andere configuratie onder ‘Vertaalmodus’ in het project. Als u deze verwijdert, kiest u een nieuwe voordat u weer aanvragen verzendt.
  - Sleep het projecttabblad naar de tabbladbalk van een ander venster om het daarheen te verplaatsen. Een extra venster sluit automatisch zodra je het laatste tabblad verplaatst of sluit. Lokale concepten worden automatisch bewaard. Kies Opslaan om de wijzigingen in het project toe te passen.
  - Sla je wijzigingen op en sluit het tabblad van het project voordat je het project bijwerkt, hernoemt of verwijdert.
  - Maak met één klik een project uit een spelmap of zipbestand, pak `.rpa` automatisch uit en decompileer `.rpyc`. Alleen spellen die uitsluitend rpyc-bestanden bevatten, hebben `unrpyc` nodig.
  - Automatische detectie van Ren'Py 8.x en 7.x en selectie van de exacte SDK. Ontbreekt die, dan wordt ze automatisch gedownload. Zo nodig wordt een SDK uit dezelfde hoofdversie gebruikt en in het logboek vermeld.
  - Detecteert automatisch een bestaande vertaling in de doeltaal en vraagt via een dialoogvenster wat ermee moet gebeuren om dubbele import met SDK-sjablonen te voorkomen.
  - Exporteer en importeer complete projecten. Hergebruik vertalingen tussen projecten met dezelfde doeltaal door de brontekst te vergelijken en bekijk conflicten per item.
- **Namen vertalen en personages analyseren**
  - Haalt personagedefinities automatisch op, inclusief `DynamicCharacter` en tijdelijke namen die spelers kunnen wijzigen
  - Als de standaardnaam voor een leeg veld wordt herkend, wordt alleen die naam vertaald. Zelf ingevoerde namen blijven ongewijzigd.
  - Eén AI-aanroep vertaalt namen en geeft een analyse van persoonlijkheid, spreekstijl en vertaaladviezen. Te lange dialogen worden automatisch opgesplitst. De batchgrootte wordt dynamisch berekend op basis van het contextvenster van het model.
- **Interfaceteksten en dialogen vertalen en nakijken**
  - Zoeken, filteren op status (alles, onvertaald, vertaald of mislukt), pagineren, sorteren en filteren op personage
  - Verfijn vertalingen in een meerregelige editor, bekijk het gefilterde bereik vooraf en vervang tekst in bulk. Wis vertalingen met één klik via meervoudige selectie of in de regel zelf om items weer op onvertaald te zetten.
  - Vertaal één item, de aangevinkte items, de huidige pagina, alle onvertaalde items, het huidige filter of bepaalde personages. Bevestig de selectie vooraf en stop op elk moment.
  - Schakel met één klik tussen drie modi (uitgebreid met alle functies, licht met termen, namen en suggesties, en alleen batchverwerking) en stel vijf gedetailleerde contextopties afzonderlijk in.
  - Schrijf zelf een stijlgids of laat AI er een maken op basis van een steekproef uit de dialogen. Voeg woordenlijstitems toe, verwijder of wijzig ze in de interface, bekijk de tekstbron en filter op invoermethode.
  - Bij het extraheren van ingesloten tekst kun je nagaan hoe vaste teksten voor weergave aan de interface worden doorgegeven en ze in de context van de broncode beoordelen. Na je bevestiging worden ze aan de vertaaltabel toegevoegd.
- **Spel exporteren**
  - Vul met één klik dialogen en interfaceteksten in, schrijf een `translate python`-blok dat de personagenamen overschrijft en voeg vertaallettertypen toe, inclusief `font_replacement_map`, samen met een optie om de taal te kiezen.
  - Handelt problemen met de Ren'Py-opmaakcode `%` automatisch af. Losse `%` worden ontsnapt, terwijl `strftime` en `%(name)s` behouden blijven.
  - Verwijdert automatisch `.rpy` die door decompilatie zijn gemaakt, zodat het pakket de oorspronkelijke bytecode van het spel uitvoert. Bij oude projecten zonder back-up vermeldt de app uitdrukkelijk dat het exportpakket bytecode bevat die de SDK opnieuw heeft gecompileerd.
- **AI-modelconfiguratie**
  - Ondersteunt OpenAI-compatibele interfaces en protocollen zoals Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go en meer). Wissel op elk moment tussen configuraties. De wijziging gaat direct in en onderbreekt geen lopende taken. Een verbindingstest is beschikbaar.
  - Drie standen voor de redeneermodus (standaard volgen, aan of uit), compatibel met gelijkvormige thinking-parameters van onder meer DeepSeek V4, GLM en Doubao. Een lege temperatuurinstelling wordt niet verzonden.
  - Voor OpenCode Go (`opencode.ai`) wordt automatisch een stabiele sessieheader `x-opencode-session` toegevoegd.
  - Wissel van thema op de tabbladbalk. In Voorkeuren vind je informatie over de app en kun je via GitHub Releases op updates controleren, handmatig of automatisch op de achtergrond bij het opstarten.
- **Taaksysteem en diagnose**
  - Open het takencentrum via de zijbalk op de startpagina. Langlopende achtergrondtaken worden opgeslagen en leveren live SSE-logs. In een project heb je een uitschuifbaar takenpaneel, een statusbalk en een indicator voor lopende taken. Na vernieuwen of herstarten volgt automatisch opnieuw verbinding en wordt de geschiedenis weergegeven.
  - Achtergrondtaken gaan door als je teruggaat naar de startpagina of een projecttabblad sluit.
  - Het logboek onder de voortgangsbalk toont fasen, batches en resultaten met tijdstempels. De app weigert nieuwe taken en gewone wijzigingen die botsen met een lopende taak. Terwijl het model vertaalt, kun je vertalingen handmatig opslaan. Destructieve acties zoals het in één keer wissen van de betrokken vertalingen zijn dan geblokkeerd. Probeer het opnieuw zodra de huidige taak is beëindigd.
  - Je kunt 15 soorten taken plannen. Automatisch zoeken naar ingesloten tekst gebruikt alleen lokale regels, zonder het model aan te roepen of om bevestiging te vragen. Alleen de back-up van het oorspronkelijke spel die al aan het doelproject is gekoppeld, wordt gecontroleerd.
  - Interactieve taken kunnen wachten op handmatige bevestiging, bijvoorbeeld bij bestaande vertalingen of controle van ingesloten tekst. Na vernieuwen van de pagina opent het dialoogvenster opnieuw.
  - Stop vertalingen na de huidige batch of breek onmiddellijk af. Bij opnieuw proberen worden alleen onafgeronde items binnen het vaststelbare bereik van de oorspronkelijke taak verwerkt.
  - Als de antwoordstream tijdens het in batches vertalen van dialogen of interfacetekst wegvalt, probeert de app het automatisch opnieuw. Per verzoek zijn er in totaal maximaal 3 pogingen, die elk kosten kunnen opleveren. Bij een time-out voor het eerste antwoord of de verdere uitvoer stopt de taak.
  - Gebruiksstatistieken tonen trends per model, tokentype en project, met tijdsafhankelijke tarieven en herberekening van eerdere kosten. Bekijk details in het verzoeklogboek. Filter het applicatielogboek op trefwoord, niveau en module. De standaardbewaartermijn is 30 dagen.
  - **Startpagina → Instellingen → Gebruiksstatistieken → Quota en budgetten · Alleen lokaal** Een budgetwaarschuwing geeft alleen een melding. Een strikt budget blokkeert aanvragen bij onvoldoende saldo, ontbrekende tarieven of een onbevestigde kostengrens.

</details>

---

## Vertalen in vijf stappen

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Volledig geautomatiseerde vertaalworkflow in vijf stappen" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Raadpleeg de uitgebreide geïllustreerde [**handleiding**](guide.md) voor de rondleiding, het afstellen van parameters, de controle van ingesloten tekst en de configuratie van MCP-clients.

---

## Snel aan de slag

### 1. Downloaden en installeren

Haal het installatiepakket of de draagbare versie voor je systeem op via de [**Releases-pagina**](https://github.com/yschdxm/renpy-translator/releases).

| Platform | Aanbevolen formaat | Toelichting |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Het installatiepakket vereist geen beheerdersrechten en bevat de decompileeromgeving. De draagbare versie werkt direct na het uitpakken. |
| **macOS** | `*.dmg` | Native `.app`-pakket. De architectuur hangt af van het releasepakket. |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Beschikbaar voor `x86_64` en `ARM64` |

### 2. In drie stappen aan de slag

Op de startpagina beheer je projecten, stel je modellen in en bekijk je het gebruik en de app-logboeken.

1. **Start de app**. De app blijft actief in het systeemvak. Via het contextmenu kies je `Interface openen`, `In browser openen` of `Service afsluiten`. Het standaardadres van de WebUI is `http://localhost:7861`. **Voorkeuren → LAN-service** · Standaard uit. Na inschakelen is de dienst bereikbaar via HTTPS.
   Standaard heeft de lokale dienst een voorkeur voor poort 7861 en de LAN-dienst voor poort 7862. Als de voorkeurspoort in gebruik is of door het systeem is gereserveerd, kiest de dienst automatisch een vrije poort en toont hij zowel het voorkeursadres als het werkelijke adres. De instellingen blijven ongewijzigd. Bij de volgende start probeert de dienst eerst weer de voorkeurspoort.
   Bekijk het huidige HTTPS-adres in de instellingen van de LAN-dienst. MCP gebruikt de poort waarop de lokale dienst daadwerkelijk luistert. Als het adres verandert, kopieer je de nieuwe MCP-URL met één klik uit de instellingen en werk je de URL bij in je externe clients.
2. **Configureer het AI-model**. Voeg bij Modelinstellingen een aanbieder of een eigen OpenAI-compatibele interface toe, zoals DeepSeek, Claude, GPT, OpenRouter of OpenCode Go. Controleer het contextvenster en de maximale uitvoerlengte, test de verbinding en sla de configuratie op en activeer deze.
3. **Importeer het spel en begin te vertalen**. Kies in Projectbeheer een spelmap, sleep er een `.zip`-archief naartoe of gebruik een back-up van het originele spel. Kies de doeltaal. Bij het aanmaken van het project wordt zo nodig de passende Ren'Py SDK gedownload. Je kunt die ook vooraf handmatig downloaden in Padinstellingen.

<details>
<summary><b>📁 Gegevensmap verplaatsen en vereisten voor het decompileren van spellen met alleen rpyc-bestanden</b></summary>

<br>

#### Gegevensmap
- **Draagbare versie**. Als er geen aangepast pad is ingesteld en de map beschrijfbaar is, staan de gegevens standaard naast het uitvoerbare bestand. Controleer het werkelijke pad vóór een upgrade, sluit de dienst af en bewaar een volledige back-up op een aparte locatie.
- **Geïnstalleerde versie**. De Windows-installatiewizard gebruikt standaard `%LOCALAPPDATA%\renpy-translator`. Je kunt het pad aanpassen in de wizard en in de app onder ‘Padinstellingen → Gegevensmap’. Bewaar vóór migratie via de app een back-up buiten de oude en nieuwe gegevensmap en de installatiemap. Als je het installatiepakket opnieuw uitvoert, wordt de bestaande versie automatisch gevonden. Je kunt **op dezelfde locatie bijwerken** met behoud van de gegevensmap of een nieuwe installatie uitvoeren. Je kunt de installatietaal kiezen. De eerste keer is de weergavetaal van Windows voorgeselecteerd of anders Engels. Updates stellen de laatste keuze voor en bij het verwijderen wordt de installatietaal gebruikt. In Windows blijven de gegevens bij het verwijderen standaard behouden. In de interactieve modus kun je bevestigen dat de appgegevens in de getoonde map mogen worden verwijderd, inclusief projecten en lokale back-ups. Bij stille verwijdering blijven de gegevens altijd behouden.

#### Decompileervereisten (alleen voor spellen met uitsluitend rpyc-bestanden en zonder broncode)
- Het Windows-installatiepakket en de draagbare ZIP bevatten `unrpyc` en `python-embed`. Ze worden alleen aangeroepen als de bijbehorende broncode van een `.rpyc` ontbreekt.
- In een ontwikkelomgeving of een oudere draagbare Windows-versie zonder deze componenten kun je de broncode van [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4) downloaden, uitpakken en de map hernoemen naar `tools/unrpyc/`. Pak voor een bevroren runtimeomgeving ook [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) uit naar `tools/python-embed/`. Als dit niet is geconfigureerd, legt de app bij het aanmaken van een project voor een spel met alleen rpyc-bestanden uit wat je moet installeren.

</details>

---

## Ontwikkeling en technische architectuur

Lees de [ontwikkelhandleiding](../../CONTRIBUTING.md) voordat je bijdraagt. Daarin staan geïsoleerd starten, de rol van elke map, [frontend en UI](../../contributing/ui.md), de [testmatrix](../../contributing/testing.md) en [commits en releases](../../contributing/delivery.md).

**Technische stack**. Backend in `FastAPI + SSE + SQLite (Python 3.12)`, frontend in `Vue 3 + TypeScript + Naive UI + Pinia` en drie weergaven met `pywebview + pystray` (systeemvak, desktopvenster en WebUI in de browser).

<details>
<summary><b>🛠️ Uitvoeren en testen vanuit de broncode</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Uitvoermodi**. Het standaardadres van de WebUI is `http://localhost:7861` en kan met omgevingsvariabele `PORT` worden aangepast. Voer na een frontendwijziging in `web/` opnieuw `npm run build` uit.

```bash
uv run python run.py              # Systeemvakmodus (standaard, opent automatisch de interface, met logconsole bij ontwikkeling)
uv run python run.py --mode gui   # Alleen desktopvenster (de interface stopt bij sluiten, de dienst blijft op de achtergrond draaien)
uv run python run.py --mode web   # Alleen browser openen
uv run python run.py --mode server # Dienst op de voorgrond (voor foutopsporing)
uv run python run.py --mode stop  # Achtergronddienst stoppen
```

**Tests uitvoeren**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Platformoverschrijdende pakketten en CI-releases</b></summary>

<br>

PyInstaller ondersteunt geen crosscompilatie. GitHub Actions (`.github/workflows/build.yml`) bouwt automatisch volgens de platformmatrix wanneer een tag `v*` wordt gepusht of de workflow handmatig wordt gestart.

```text
renpy-translator-setup-<ver>-windows.exe          Windows-installatiepakket (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows-versie zonder installatie
renpy-translator-<ver>-macos.dmg                  macOS (.app-pakket, architectuur afhankelijk van het releasepakket)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Algemene Linux-versie zonder installatie (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Algemene Linux-versie zonder installatie (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Draagbare Linux-versie (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Draagbare Linux-versie (ARM64)
```

> Het versienummer volgt automatisch uit de tag, bijvoorbeeld `v0.3.0` → `0.3.0`. Een handmatig gestarte testbuild gebruikt `dev` als tijdelijke aanduiding.

**Lokaal bouwen (Windows)**

Bereid `staging/tools/unrpyc` en `staging/tools/python-embed` voor in een schone buildwerkruimte. Bouw geen pakketten in een draagbare map met gebruikersprojecten, configuratie of logs. Maak eerst het installatiepakket en voeg daarna de analysecomponenten toe aan de draagbare ZIP. Zie de [buildworkflow](../../.github/workflows/build.yml) voor alle stappen en vereisten voor de verschillende platforms.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Vereisten voor het Linux-desktopvenster**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` zijn in `.deb` en `.rpm` opgenomen als automatisch te installeren afhankelijkheden. Zonder desktopafhankelijkheden kun je de dienst op de voorgrond en de browser gebruiken.

</details>

<details>
<summary><b>🏗️ Kernontwerp, projectstructuur en databasetabellen</b></summary>

<br>

#### Kernontwerp
- **Gescheiden frontend en backend** · FastAPI REST + SSE. Elk venster toont de voortgang en modeluitvoer in realtime via één SSE-verbinding. Na herstel van de verbinding worden opgeslagen gebeurtenissen opgehaald zonder de modelaanvragen opnieuw te versturen.
- **Actief in het systeemvak**. Dienst, desktopvenster en browser zijn afzonderlijke processen. Achtergrondtaken gaan door als alle interfaces gesloten zijn.
- **Persistente taken**. Taken en gebeurtenissen worden opgeslagen in `data/app.db`. Na vernieuwen en opnieuw verbinden verschijnt de geschiedenis automatisch. Conflicterende taken kunnen niet tegelijk worden uitgevoerd. Annuleringsstatussen zijn gestandaardiseerd, zodat `cancelled` niet per ongeluk `failed` wordt.
- **SQLite-isolatie**. Elk project heeft een eigen `project.db`. WAL-modus en een herintreedbaar slot per instantie serialiseren gelijktijdig lezen en schrijven. Vertalingen worden per item opgeslagen.
- **Foutdiagnose**. De interface toont fouten, het app-logboek legt context vast met gevoelige gegevens afgeschermd, en je kunt zo nodig een diagnosepakket exporteren.
- **Bepaling van de gegevenshoofdmap**. Volgorde voor `rt_home`: `RT_HOME` → locatieverwijzing van het platform → locatieverwijzing naast het programma → beschrijfbare draagbare map of platformgegevensmap.

#### Projectstructuur

```text
renpy-translator/
├── run.py                     # Gemeenschappelijk toegangspunt (tray/gui/web/server/stop)
├── renpy-translator.spec      # PyInstaller-configuratie met opmerkingen bij de lijst van uitgesteld geladen onderdelen
├── installer/                 # Inno-script, RPM-spec, desktopbestand en pictogramgeneratie
├── .github/workflows/         # CI-build voor verschillende platforms, met rooktest van health/deep en uitgesteld geladen afhankelijkheden
├── tests/                     # pytest-tests voor exportherstel, opnieuw proberen van batches en voorafgaande migratiecontrole
├── server/                    # FastAPI-backend
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Taakgeschiedenis, voortgang, bevestiging, annulering en wederzijdse uitsluiting
│   ├── mcp_service/           # MCP-laag (Streamable HTTP @ /mcp met een selectie of alle tools)
│   └── api/                   # REST-routes (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend met Vue 3, Vite, TS en Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Kernlogica zonder UI-afhankelijkheid
│   ├── db/                    # Projectdatabase met repositories voor basistabellen, inhoud, personages, woordenlijst, ingesloten tekst, updates en diagrammen
│   ├── database.py            # Façade van het db-pakket (from db import ProjectDatabase)
│   ├── translator.py          # AI-vertaalfaçade voor batches, losse items, namen en analyse
│   ├── llm_client.py          # OpenAI-compatibele client met nieuwe pogingen en foutclassificatie
│   ├── prompts.py / prompt_data.py   # Promptsjablonen en statische referentiegegevens
│   ├── token_budget.py        # Uniforme berekening van tokenbudgetten voor batches, context en uitvoerlimiet
│   ├── translation_service.py # Vertaalorkestratie voor batches, context en opslag in de database
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Statische analyse van het verhaalverloop, met vertakkingen, scènes en reconstructie van dynamische sprongen (experimenteel)
│   ├── scene_builder.py / scene_composer.py   # Verhaaltakkenkaart opbouwen en scèneminiaturen samenstellen met Pillow
│   ├── render_sandbox.py      # Sandbox voor Ren'Py-engineweergave (bijzonder experimenteel)
│   ├── ai_screener.py         # AI-controle van ingesloten tekst
│   ├── source_tree.py         # Cache van de broncodeboom om I/O tussen voorselectie en detailcontrole te hergebruiken
│   ├── embedded_strings.py    # Ingesloten tekst extraheren en markeren
│   ├── rt_home.py             # Gegevenshoofdmap bepalen
│   ├── proc_registry.py       # Register van subprocessen dat bij afsluiten volledige procesbomen beëindigt om verweesde processen te voorkomen
│   ├── services/              # Servicelaag voor projecten aanmaken, updates, export, namen, ingesloten tekst, verhaaltakkenkaarten en relaties, met gemeenschappelijke orkestratie via game_pipeline
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Gebruikersgegevens (worden niet gecommit)
```

#### Databasetabellen

| Tabel | Toelichting |
| :--- | :--- |
| `project_meta` | Projectmetadata als sleutel-waardeparen |
| `dialogues` | Dialoogvertalingen met labeltoewijzing |
| `ui_texts` | Vertalingen van interfaceteksten |
| `characters` | Personagegegevens met naam, profiel en aantal dialoogregels. Primaire sleutel is `id`. |
| `glossary` | Woordenlijst |
| `embedded_candidates` | Kandidaten voor ingesloten tekst met opgeslagen AI-beslissingen |
| `story_nodes` / `story_edges` | Scèneknooppunten en sprongverbindingen van de verhaaltakkenkaart (experimenteel) |
| `story_scenes` / `story_scene_edges` | Scènekaarten, miniatuurkandidaten en hun toewijzingen (experimenteel) |
| `char_relations` / `char_avatars` | Personagerelaties en portretten (experimenteel) |
| `data/app.db: jobs / job_events / settings` | Taken, gebeurtenissenstroom en algemene instellingen |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Geplande taken, geschiedenis van LLM-aanroepen en dagelijks gebruik |

</details>

---

## Dankwoord, licentie en nalevingsverklaring

Dit project is uitgebracht onder de **MIT-licentie** (zie [LICENSE](../../LICENSE)). Met dank aan de volgende opensourceprojecten.

- **[Ren'Py](https://github.com/renpy/renpy)** ([officiële website](https://www.renpy.org/)). Deze tool gebruikt hun SDK om vertaalsjablonen te genereren en als runtime voor geëxporteerde spellen. De licentie is voornamelijk MIT, met enkele LGPL-onderdelen. Het auteursrecht berust bij Tom Rothamel en bijdragers. De tool distribueert de SDK niet en verwijst in de app naar de officiële download.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. Decompiler voor `.rpyc` (MIT-licentie, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). De distributiepakketten bevatten de volledige licentietekst in `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (PSF-licentie, `tools/python-embed/LICENSE.txt`). Alleen opgenomen in Windows-pakketten voor het decompileersubproces in een bevroren runtimeomgeving.

> [!CAUTION]
> **Controleer het volgende vóór gebruik**
> 1. Deze tool is uitsluitend bedoeld voor **studie, onderzoek en persoonlijk gebruik**. Vertaal alleen spellen waarop je wettelijke rechten hebt of waarvoor de oorspronkelijke maker uitdrukkelijk toestemming heeft gegeven. Gebruik de tool niet voor inbreukmakende verspreiding of commerciële doeleinden.
> 2. Maak bij voorkeur een back-up van de originele spelbestanden voordat je gaat vertalen of bijwerken.
> 3. Door deze tool te gebruiken verklaar je de volledige disclaimer hieronder te hebben gelezen en aanvaard en zelf de juridische verantwoordelijkheid en de verantwoordelijkheid voor het gebruik te dragen.

<details>
<summary><b>📜 Klap de volledige disclaimer uit (9 volledige juridische bepalingen)</b></summary>

<br>

#### 1. Doel van de tool
Deze tool (Ren'Py-spelvertaler) is uitsluitend bedoeld voor **studie, onderzoek en persoonlijk gebruik**. De tool helpt gebruikers spellen te vertalen **waarop zij wettelijke rechten hebben** of **waarvoor zij uitdrukkelijk toestemming van de oorspronkelijke maker hebben gekregen**.

#### 2. Verantwoordelijkheid van de gebruiker
Gebruikers van deze tool moeten zich aan het volgende houden.
- **Leef lokale wetten en regels na**. Zorg ervoor dat je gebruik voldoet aan de wet- en regelgeving van je land en regio.
- **Respecteer intellectuele eigendom**. Vertaal alleen spellen waarop je wettelijke rechten hebt of waarvoor je toestemming hebt gekregen.
- **Verkrijg rechtsgeldige toestemming**. Zorg vóór het vertalen van een spel dat je uitdrukkelijke toestemming hebt van de oorspronkelijke maker of auteursrechthebbende.
- **Neem verantwoordelijkheid voor het gebruik**. Gebruikers dragen de volledige verantwoordelijkheid voor alle gevolgen van hun gebruik van deze tool.

#### 3. Naleving van de wet
Houd er rekening mee dat de wettelijke bepalingen over de volgende onderwerpen per land en regio verschillen.
- **Auteursrecht**. Het vertaalrecht maakt deel uit van het auteursrecht. Vertalen zonder toestemming kan inbreuk opleveren.
- **Inhoudsregels**. De regels voor het verspreiden van digitale inhoud verschillen per land.
- **Digitaal auteursrecht**. Wetten zoals de DMCA bevatten bijzondere regels voor digitale inhoud.
- **Exportcontrole**. Bepaalde inhoud kan onder exportcontroleregels vallen.

**Gebruikers zijn verantwoordelijk voor het kennen en naleven van de toepasselijke wetten en regels in hun regio.**

#### 4. Uitsluiting van aansprakelijkheid van de ontwikkelaars
De ontwikkelaars van deze tool verklaren het volgende.
- Zij **produceren, bewaren en verspreiden geen** spelinhoud.
- **Zij moedigen geen enkele vorm van inbreuk aan en ondersteunen die ook niet.**
- **Zij dragen geen juridische verantwoordelijkheid voor het gebruik door gebruikers.**
- **Zij zijn niet aansprakelijk voor directe of indirecte verliezen door het gebruik van deze tool.**
- **Zij behouden zich het recht voor de tool op elk moment te wijzigen, bij te werken of stop te zetten.**

#### 5. Auteursrechtverklaring
- Het auteursrecht op de Ren'Py-engine berust bij [Tom Rothamel](https://www.renpy.org/)
- De tool dient alleen als vertaalhulpmiddel en bezit geen auteursrechten op spellen.
- Het auteursrecht op vertaalde spellen blijft bij de oorspronkelijke maker.
- Gebruikers moeten de intellectuele eigendom en het werk van de oorspronkelijke maker respecteren.

#### 6. Verboden handelingen
Het is verboden de tool te gebruiken voor de volgende handelingen.
- Auteursrechtelijk beschermde werken zonder toestemming vertalen
- Niet-geautoriseerde vertalingen verspreiden
- Inbreuk maken op intellectuele eigendom van anderen
- Onwettige inhoud verspreiden
- Enige andere onwettige handeling

#### 7. Disclaimer
**Deze tool wordt geleverd zoals hij is, zonder uitdrukkelijke of impliciete garanties. De ontwikkelaars zijn onder geen beding aansprakelijk voor het volgende.**
- Directe, indirecte, incidentele, bijzondere, punitieve of gevolgschade
- Gevolgen van overtredingen van lokale wetgeving
- Vorderingen wegens inbreuk op auteursrecht

#### 8. Gebruik geldt als aanvaarding
Door deze tool te gebruiken verklaar je het volgende.
- Je hebt alle bepalingen van deze disclaimer gelezen en begrepen en gaat ermee akkoord.
- Je bevestigt dat het gebruik van deze tool is toegestaan in je regio.
- Je verbindt je ertoe alle toepasselijke wet- en regelgeving na te leven.

#### 9. Toepasselijk recht
Op de uitleg en uitvoering van deze disclaimer is het recht van de regio van de ontwikkelaars van toepassing. Geschillen worden in der minne opgelost.

*Tot slot: respecteer het werk van spelontwikkelaars en steun officiële versies van spellen. Leef de lokale wetten en regels na en respecteer intellectuele eigendom. Deze tool is alleen bedoeld voor studie en onderzoek. Gebruik hem niet voor commerciële doeleinden.*

</details>

---

## 💝 Steun de ontwikkeling

Deze tool is gratis en opensource. Het gebruik van modellen van derden kan kosten meebrengen. Bespaart de tool je veel vertaalwerk, geef dan een **Star** of trakteer de maker via een van de onderstaande opties op een kop koffie. Elke bijdrage helpt toekomstige functies en bugfixes mogelijk te maken.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Geef het project een Star!" width="660">
</a>

<sub>🐳 De steunbanner komt van <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>. De README-bannerservice van Dafeiyu past het niveau automatisch aan het aantal GitHub Stars aan. Voeg er ook een toe aan je eigen repository.</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Steun me op Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Alipay-betaalcode" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="WeChat Pay-betaalcode" height="320"> |

</div>
