<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logo for Ren'Py-spiloversætteren">

# Ren'Py-spiloversætteren

**Et samlet AI-værktøj til lokalisering af visuelle romaner**
<br>
<sub>Fra spilimport med automatisk udpakning og kontekstbaseret oversættelse med figurprofiler til problemfri overførsel ved versionsskift og eksport med ét klik og automatisk rettelse af kompileringsfejl</sub>

<br>

[![Seneste version](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Seneste%20version)](https://github.com/yschdxm/renpy-translator/releases)
[![Samlet antal downloads](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Samlet%20antal%20downloads)](https://github.com/yschdxm/renpy-translator/releases)
[![Understøttede platforme](https://img.shields.io/badge/Underst%C3%B8ttede%20platforme-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py-motoren](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-St%C3%B8t%20udviklingen-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Typiske problemer](#hvorfor-bruge-værktøjet) · [Kernefunktioner](#kernefunktioner-i-overblik) · [Oversættelsesforløb](#oversæt-i-fem-trin) · [Hurtig download](#kom-hurtigt-i-gang) · [Komplet brugervejledning](guide.md) · [Udvikling og arkitektur](#udvikling-og-teknisk-arkitektur) · [Støt udviklingen](#-støt-udviklingen)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animeret hoveddemo af Ren'Py-spiloversætteren" width="100%">
</picture>

</div>

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Eksport**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Eksperimentel)

Pak hele Android-ZIP-filen ud, og installer APK-filen som beskrevet i README.txt. Vælg mappen eller alle .rtdata-filerne på én gang ved første start. Installationsvejledningen og beskeder om delfiler i appen vises på projektets målsprog. Systemets filvælger bruger enhedens sprog.

- **ZIP med original struktur**　Ved vellykket eksport erstattes filen med samme navn.
- **Pakker pr. platform**　Pakker gemmes pr. kørsel og platform.

<br>

## Hvorfor bruge værktøjet?

Ved traditionel lokalisering af en visuel Ren'Py-roman går ofte 80 % af arbejdet med **udpakningsfejl, forstyrrende maskinoversættelse, dobbeltarbejde ved versionsopdateringer og nedbrud ved eksport**. Værktøjet er bygget til at håndtere de konkrete problemer i hele oversættelsesforløbet.

| Mareridtet ved traditionel Ren'Py-lokalisering | Sådan løser Ren'Py-spiloversætteren problemerne |
| :--- | :--- |
| **Problemer med udpakning og kørselsmiljø**<br>`.rpa`-arkiver, `.rpyc`-filer uden kildekode og forkerte SDK-versioner til Ren'Py 7.x og 8.x | **Opret et projekt med ét klik ved at vælge en mappe eller trække en zip-fil ind**. Værktøjet genkender motorversionen, henter helst det matchende SDK og pakker ud og dekompilerer automatisk, så du kan gå i gang med det samme. |
| **Maskinoversættelse bryder indlevelsen**<br>Navne oversættes tilfældigt, de samme fagudtryk oversættes forskelligt, og alle figurer lyder ens. | **Kontekstbaseret AI-oversættelse**. Ét kald oversætter navnene og danner profiler af figurernes personlighed og talemønstre. Ordlisten bygges automatisk op, og relevante termer tilføjes målrettet pr. batch for at spare tokens. |
| **Manglende oversættelser og nedbrud ved eksport**<br>Knapper uden `_()` i kildekoden overses, ubeskyttede `%` giver fejl, og hårdkodede engelske skrifttyper giver firkanter. | **Scan indlejret tekst og ret automatisk kompileringsfejl ved eksport**. Værktøjet scanner kildekoden lokalt, tilbyder valgfri AI-gennemgang, beskytter ubeskyttede `%` og erstatter skrifttyper til oversættelsen. Ved eksport kontrolleres resultatet med SDK'et, og værktøjet forsøger at rette kompileringsfejl automatisk. |
| **En spilopdatering gør oversættelsesarbejdet omsonst**<br>Når udvikleren udgiver en ny version, er det svært at overføre og matche titusindvis af eksisterende oversættelser. | **Opdatér projektet dér, hvor det ligger, med ét klik på Opdatér version**. Eksisterende oversættelser overføres ved nøjagtigt match af originalteksten. Let ændrede linjer forudfyldes ud fra lighed og kommer på en gennemgangsliste. Ved fejl eller annullering gendannes den tidligere version automatisk. |
| **Batchoversættelse af titusindvis af linjer kræver opsyn, og opgaven afbrydes, når vinduet lukkes**<br>Opgaven stopper, når brugerfladen lukkes, ingen holder øje med API-kørsler til halv pris om natten, og det er svært at overlade arbejdet til en AI-assistent. | **Tre brugerflader med baggrundsdrift, planlagte opgaver og direkte MCP-forbindelse**. Systembakke, skrivebord og WebUI fungerer uafhængigt af baggrundstjenesten. Batchkørsler kan planlægges hen over midnat, og Claude Code eller Cursor kan overtage betjeningen direkte. |

---

## Kernefunktioner i overblik

Når du opretter et projekt, kan du vælge mellem 41 målsprog, herunder forenklet og traditionelt kinesisk. Hvert projekt har ét fast målsprog. Du kan oprette flere oversættelser af samme spil ud fra sikkerhedskopien af originalspillet. Brugerfladens sprog kan følge systemet eller vælges manuelt. Promptreglerne indlæses efter brugerfladens sprog og projektets mål. Ældre tilpassede skabeloner kan bevares efter kontrol første gang, de bruges.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Fem kernefunktioner i overblik" width="100%">
  </picture>
</div>

<br>

### Diagram over historiens forgreninger og figurernes relationer (eksperimentelt)

Ud over det primære oversættelses- og eksportforløb tilbyder værktøjet to supplerende visualiseringer til store visuelle romaner.

- **Forgreningsdiagram**. Analyserer spillets scripts statisk, inklusive menupunkter, spring, kald og statisk rekonstruktion af dynamiske spring. AI opsummerer hver scene. Scenekort har miniaturebilleder og farver for oversættelsesstatus (`grøn=fuldt oversat` / `gul=delvist oversat` / `grå=ikke oversat`). Du kan springe til slutninger, automatisk folde stier til søgeresultater ud, filtrere efter fil og opdatere trinvist.
- **Relationsdiagram for figurer**. AI gennemlæser replikkerne og udleder grupper og relationer. Du kan filtrere på gruppe, slå forbindelser for fælles optrædener til eller fra og tilføje, slette eller redigere relationer manuelt. Manuelle relationer bevares, når AI genberegner diagrammet. Figurkort viser portrætter baseret på spillets figurbilleder og en liste over relationer.
- **Gengivelse med spilmotoren (eksperimentelt)**. Pillow sammensætter som standard miniaturebilleder og figurbilleder. Når funktionen aktiveres, køres der spilkode. Brug den kun til spil, du har tillid til. Programmet afspiller og gengiver scener med spillets egen Ren'Py-motor i en sandkasse og understøtter ægte ATL-animationer, figurbilleder i flere lag med layeredimage og CG-billeder.

> [!WARNING]
> **Om de eksperimentelle funktioner**. Forgreningsdiagrammet skabes ud fra statisk scriptanalyse og AI-resuméer. Figurernes relationer udledes af AI ud fra replikkerne. Funktionerne er **ikke fuldt valideret og stemmer ikke nødvendigvis helt overens med spillets faktiske handling og relationer**. De er til orientering og påvirker hverken oversættelse eller eksport.
> Gengivelse med spilmotoren er særligt eksperimentel. Spil med stærkt tilpasset initialisering kan give fejl eller ufuldstændige billeder. Fejl vises tydeligt uden automatisk, lydløs tilbagevenden. Du kan altid slå tilvalget fra og vende tilbage til Pillow.

<details>
<summary><b>📋 Fold hele funktionslisten ud (projektstyring, oversættelsesarbejde, AI-modeller og opgavediagnostik)</b></summary>

<br>

- **Projektstyring**
  - Fra projektbiblioteket på startsiden kan du åbne flere projekter samtidig og arbejde med hvert projekt på sin egen fane. Træk en projektfane ud af vinduet, eller tryk på `Ctrl+Shift+M` for at se to projekter side om side. Tryk på `Ctrl+Shift+Alt+M` for at flytte den aktive fane tilbage til hovedvinduet.
  - Projekter bruger som standard den globale model. Du kan vælge en anden konfiguration under »Oversættelsestilstand« i projektet. Hvis du sletter den, skal du vælge en ny, før du sender flere anmodninger.
  - Træk en projektfane til fanelinjen i et andet vindue for at flytte den dertil. Et ekstra vindue lukker automatisk, når du flytter eller lukker dets sidste fane. Lokale kladder gemmes automatisk. Vælg Gem for at anvende ændringerne i projektet.
  - Gem ændringerne, og luk projektets fane, før du opdaterer, omdøber eller sletter projektet.
  - Opret et projekt med ét klik fra en spilmappe eller zip-fil, og udpak `.rpa` og dekompilér `.rpyc` automatisk. Kun spil med rpyc-filer uden kildekode kræver `unrpyc`.
  - Genkender automatisk Ren'Py 8.x og 7.x og finder det nøjagtigt matchende SDK. Manglende SDK'er hentes automatisk. Hvis den præcise version ikke findes, anvendes samme hovedversion, og det noteres i loggen.
  - Registrerer automatisk en eksisterende oversættelse til målsproget og spørger i en dialog, hvordan den skal håndteres, så den ikke importeres dobbelt sammen med SDK-skabelonerne.
  - Eksportér og importér komplette projekter. Genbrug oversættelser mellem projekter med samme målsprog ved at matche originaltekst og sammenligne konflikter enkeltvis.
- **Navneoversættelse og figuranalyse**
  - Udtrækker automatisk figurdefinitioner, herunder `DynamicCharacter` og pladsholdere for navne, som spilleren kan ændre.
  - Når standardnavnet for et tomt felt genkendes, oversættes kun det. Navne, som spilleren selv skriver, bevares.
  - Ét AI-kald oversætter navne og analyserer personlighed, talestil og oversættelsesforslag. Meget lange replikker deles automatisk op. Batchstørrelsen beregnes dynamisk ud fra modellens kontekstvindue.
- **Oversæt og korrekturlæs brugerfladetekster og dialog**
  - Søgning, statusfilter (alle, uoversat, oversat og mislykket), sideinddeling, sortering og filtrering efter figur
  - Finpuds i en redigering med flere linjer, se en forhåndsvisning af det filtrerede udvalg, og erstat tekst i flere poster. Ryd oversættelser med ét klik via flervalg eller direkte på rækken for at sætte dem tilbage til uoversat.
  - Oversæt én post, markerede poster, den aktuelle side, alle uoversatte poster, det aktuelle filter eller bestemte figurer. Bekræft omfanget før start, og stop når som helst.
  - Skift med ét klik mellem tre tilstande (grundig med alle funktioner, let med termer, navne og forslag eller ren batchbehandling). Der er fem separate kontekstindstillinger.
  - Skriv en stilguide selv, eller lad AI generere en ud fra et uddrag af replikkerne. Tilføj, slet og redigér ordlisteposter i brugerfladen, se tekstkilden og filtrér efter tilføjelsesmetode.
  - Når du udtrækker indlejret tekst, kan du spore faste tekster, der sendes til visning i brugerfladen, og gennemgå dem i deres sammenhæng i kildekoden. Når du bekræfter, føjes de til oversættelsestabellen.
- **Spileksport**
  - Udfyld dialog- og brugerfladeoversættelser med ét klik, skriv en `translate python`-blok, der tilsidesætter figurnavne, og tilføj skrifttyper til oversættelsen, inklusive `font_replacement_map`, samt adgang til sprogvalg.
  - Håndterer automatisk Ren'Pys formateringsproblemer med `%`. Ubeskyttede `%` beskyttes, og `strftime` og `%(name)s` bevares.
  - Fjerner automatisk `.rpy` fra dekompileringen, så den færdige pakke kører spillets originale bytekode. Ved ældre projekter uden sikkerhedskopi bliver du udtrykkeligt bedt om at genkompilere bytekoden med SDK'et.
- **AI-modelkonfiguration**
  - Understøtter OpenAI-kompatible grænseflader og protokoller som Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go m.fl.). Skift mellem konfigurationer når som helst med øjeblikkelig virkning og uden at afbryde igangværende opgaver. Forbindelsen kan testes.
  - Tre valgmuligheder for ræsonnering (følg standard, til og fra), kompatible med thinking-parametre i samme format fra bl.a. DeepSeek V4, GLM og Doubao. En tom temperaturindstilling sendes ikke.
  - For OpenCode Go (`opencode.ai`) tilføjes automatisk en stabil sessionsheader `x-opencode-session`.
  - Åbn Om i Præferencer, eller søg manuelt efter opdateringer via GitHub Releases samme sted. Programmet kan også søge automatisk i baggrunden ved opstart.
- **Opgavesystem og diagnostik**
  - Længerevarende baggrundsopgaver gemmes og leverer realtidslogge via SSE. Åbn Opgavecenter fra startsidens sidepanel, og skift tema på fanelinjen. I projekter er der et opgavepanel, en statuslinje og en indikator for kørende opgaver. Efter opdatering af siden eller genstart genoprettes forbindelsen automatisk, og historikken vises.
  - Baggrundsopgaver fortsætter, når du går tilbage til startsiden eller lukker en projektfane.
  - Loggen under statuslinjen viser tidspunkter for trin, partier og resultater. Appen afviser nye opgaver og almindelige ændringer, der er i konflikt med en igangværende opgave. Mens modellen oversætter, kan du gemme oversættelser manuelt. Destruktive handlinger som at slette de berørte oversættelser på én gang er blokeret. Prøv igen, når den aktuelle opgave er afsluttet.
  - Du kan planlægge 15 opgavetyper. Automatisk scanning efter indlejret tekst bruger kun lokale regler, kalder ikke modellen og kræver ingen bekræftelse. Kun den sikkerhedskopi af det oprindelige spil, der allerede er knyttet til målprojektet, kontrolleres.
  - Interaktive opgaver kan vente på manuel bekræftelse, fx ved registrering af eksisterende oversættelse eller gennemgang af indlejret tekst. Dialogboksen åbnes igen efter opdatering af siden.
  - Oversættelse kan stoppes efter den aktuelle batch eller afbrydes straks. Et nyt forsøg behandler kun uafsluttede poster inden for det oprindelige omfang, der kan bekræftes.
  - Hvis svarstrømmen afbrydes under batchoversættelse af dialog eller brugerfladetekst, prøver appen automatisk igen. Der er højst 3 forsøg i alt pr. anmodning, og du kan blive opkrævet betaling flere gange. Opgaven stopper, hvis ventetiden på første svar eller flere data udløber.
  - Forbrugsstatistik viser udviklingen pr. model, tokentype og projekt med tidsopdelte priser og genberegning af historiske omkostninger. Se detaljer i forespørgselsloggen. Programloggen kan filtreres efter søgeord, niveau og modul. Den opbevares som standard i 30 dage.
  - **Startside → Indstillinger → Forbrugsstatistik → Kvoter og budgetter · Kun lokal adgang** En budgetadvarsel giver kun besked. Et strengt budget blokerer anmodninger ved utilstrækkelig saldo, manglende priser eller ubekræftet prisloft.

</details>

---

## Oversæt i fem trin

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Fuldautomatisk oversættelsesforløb i fem trin" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Se den fulde illustrerede [**brugervejledning**](guide.md) for en rundtur i brugerfladen, finjustering af indstillinger, gennemgang af indlejret tekst og opsætning af MCP-klienter.

---

## Kom hurtigt i gang

### 1. Download og installér

Hent installationspakken eller den bærbare udgave til dit system på [**Releases-siden**](https://github.com/yschdxm/renpy-translator/releases).

| Platform | Anbefalet format | Beskrivelse |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Installationspakken kræver ikke administratorrettigheder og har indbygget dekompileringsmiljø. Den bærbare udgave er klar til brug efter udpakning. |
| **macOS** | `*.dmg` | Indbygget `.app`-pakke. Arkitekturen fremgår af udgivelsespakken. |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Fås til både `x86_64` og `ARM64` |

### 2. Kom i gang i tre trin

På startsiden kan du administrere projekter, konfigurere modeller og se forbrug og programlogfiler.

1. **Start programmet**. Det bliver kørende i systembakken. Højreklik dér for at vælge `Åbn brugerfladen` (åbn skrivebordsvindue), `Åbn i browser` eller `Afslut tjenesten`. Standardadressen for WebUI er `http://localhost:7861`. **Præferencer → LAN-tjeneste** · Slået fra som standard. Opret forbindelse via HTTPS efter aktivering.
   Som standard foretrækker den lokale tjeneste port 7861 og LAN-tjenesten port 7862. Hvis den foretrukne port er i brug eller reserveret af systemet, vælger tjenesten automatisk en ledig port og viser både den foretrukne og den faktiske adresse. Indstillingerne ændres ikke. Næste gang tjenesten starter, prøver den først den foretrukne port igen.
   Se den aktuelle HTTPS-adresse i indstillingerne for LAN-tjenesten. MCP bruger den port, som den lokale tjeneste faktisk lytter på. Hvis adressen ændres, skal du kopiere den nye MCP-URL med ét klik i indstillingerne og opdatere den i dine eksterne klienter.
2. **Konfigurér AI-modellen**. Tilføj en udbyder eller en tilpasset OpenAI-kompatibel grænseflade i modelkonfigurationen, fx DeepSeek, Claude, GPT, OpenRouter eller OpenCode Go. Kontrollér kontekstvinduet og den maksimale outputlængde, test forbindelsen, og gem og aktivér konfigurationen.
3. **Importér spillet og begynd at oversætte**. Vælg en spilmappe i Projektstyring, træk en `.zip`-fil ind, eller brug en sikkerhedskopi af originalspillet. Vælg målsprog. Det matchende Ren'Py SDK hentes efter behov ved projektoprettelse. Det kan også hentes manuelt på forhånd i Stiindstillinger.

<details>
<summary><b>📁 Flytning af datamappen og afhængigheder ved dekompilering af spil med kun rpyc-filer</b></summary>

<br>

#### Datamappe
- **Bærbar udgave**. Hvis der ikke er angivet en tilpasset sti, og mappen er skrivbar, gemmes data som standard ved siden af den eksekverbare fil. Kontrollér den faktiske sti, afslut tjenesten, og gem en komplet sikkerhedskopi et andet sted inden opgradering.
- **Installeret udgave**. Windows-installationsguiden bruger som standard `%LOCALAPPDATA%\renpy-translator`. Stien kan tilpasses både i installationsguiden og under Stiindstillinger → Datamappe i programmet. Inden flytning fra programmet skal sikkerhedskopien ligge uden for den gamle og nye datamappe og installationsmappen. Når installationspakken køres igen, bliver den nuværende version registreret automatisk. Vælg mellem **opdatering på den eksisterende placering** med samme datamappe og en ny installation. Du kan vælge installationssprog. Første gang er visningssproget i Windows valgt som standard, ellers engelsk. Ved opdatering foreslås det seneste valg, og ved afinstallation bruges installationssproget. I Windows bevares data som standard ved afinstallation. Ved interaktiv afinstallation kan du bekræfte sletning af appdata i den viste mappe, herunder projekter og lokale sikkerhedskopier. Ved lydløs afinstallation bevares data altid.

#### Afhængigheder til dekompilering (kun nødvendige for spil med rpyc-filer uden kildekode)
- Installationspakken og den bærbare ZIP til Windows indeholder `unrpyc` og `python-embed`. De bruges kun, hvis den tilhørende kildekode til en `.rpyc`-fil mangler.
- I et udviklingsmiljø eller i en gammel bærbar Windows-pakke uden komponenterne kan du hente kildekoden fra [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), pakke den ud og omdøbe mappen til `tools/unrpyc/`. Ved frossent kørselsmiljø pakkes også [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) ud i `tools/python-embed/`. Hvis komponenterne mangler, når du opretter et projekt til et spil med kun rpyc-filer, vises en præcis installationsvejledning.

</details>

---

## Udvikling og teknisk arkitektur

Læs [udviklervejledningen](../../CONTRIBUTING.md) inden du bidrager. Her finder du isoleret opstart, mappernes ansvar, [frontend og UI](../../contributing/ui.md), [testmatrix](../../contributing/testing.md) samt [commits og udgivelser](../../contributing/delivery.md).

**Teknologier**. Backend med `FastAPI + SSE + SQLite (Python 3.12)`, frontend med `Vue 3 + TypeScript + Naive UI + Pinia` og tre brugerflader via `pywebview + pystray` (systembakke, skrivebordsvindue og WebUI i browseren).

<details>
<summary><b>🛠️ Kør og test fra kildekoden</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Kørselstilstande**. WebUI bruger som standard `http://localhost:7861`. Adressen kan ændres med miljøvariablen `PORT`. Efter ændringer af frontend skal du gå til `web/` og køre `npm run build` igen.

```bash
uv run python run.py              # Systembakketilstand (standard, åbner automatisk brugerfladen, med logkonsol under udvikling)
uv run python run.py --mode gui   # Kun skrivebordsvindue (brugerfladen afsluttes ved lukning, tjenesten kører videre i baggrunden)
uv run python run.py --mode web   # Åbn kun browseren
uv run python run.py --mode server # Tjeneste i forgrunden (til fejlfinding)
uv run python run.py --mode stop  # Stop baggrundstjenesten
```

**Kør test**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Pakker til flere platforme og CI-udgivelser</b></summary>

<br>

PyInstaller understøtter ikke krydskompilering. GitHub Actions (`.github/workflows/build.yml`) bygger automatisk efter platformsmatricen, når et `v*`-tag pushes, eller arbejdsgangen startes manuelt.

```text
renpy-translator-setup-<ver>-windows.exe          Windows-installationspakke (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows-udgave uden installation
renpy-translator-<ver>-macos.dmg                  macOS (.app-pakke, arkitektur afhænger af udgivelsespakken)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Generel Linux-udgave uden installation (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Generel Linux-udgave uden installation (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Bærbar Linux-udgave (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Bærbar Linux-udgave (ARM64)
```

> Versionsnummeret udledes automatisk af tagget, fx `v0.3.0` → `0.3.0`. Manuelt startede testbuilds bruger `dev` som pladsholder.

**Lokalt build (Windows)**

Klargør `staging/tools/unrpyc` og `staging/tools/python-embed` i et rent build-arbejdsområde. Byg ikke pakker i en bærbar mappe med brugerprojekter, konfiguration eller logge. Lav først installationspakken, og tilføj derefter analysekomponenterne til den bærbare ZIP. Se [build-arbejdsgangen](../../.github/workflows/build.yml) for alle afhængigheder og trin på tværs af platforme.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Afhængigheder for skrivebordsvinduet på Linux**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` er angivet til automatisk installation i `.deb` og `.rpm`. Hvis skrivebordsafhængighederne mangler, kan du bruge tjenesten i forgrunden og browseren.

</details>

<details>
<summary><b>🏗️ Kernedesign, projekttræ og databasetabeller</b></summary>

<br>

#### Kernedesign
- **Adskilt frontend og backend** · FastAPI REST + SSE. Hvert vindue viser fremskridt og modeloutput i realtid via én SSE-forbindelse. Når forbindelsen genoprettes, hentes gemte hændelser uden at sende anmodninger til modellen igen.
- **Vedvarende drift i systembakken**. Tjenesten, skrivebordsvinduet og browseren er separate processer. Baggrundsopgaver fortsætter, når alle brugerflader er lukket.
- **Vedvarende opgaver**. Opgaver og hændelsesstrømme gemmes i `data/app.db`. Efter opdatering og genforbindelse vises historikken automatisk. Opgaver i konflikt kan ikke køre samtidig. Annulleringsstatus er ensrettet, så `cancelled` ikke fejlagtigt markeres som `failed`.
- **SQLite-isolering**. Hvert projekt har sin egen `project.db`. WAL-tilstand og en genindtrædelig lås pr. instans serialiserer samtidige læsninger og skrivninger. Oversættelser gemmes enkeltvis.
- **Fejldiagnostik**. Brugerfladen viser fejl. Programloggen gemmer kontekst med slørede følsomme oplysninger, og der kan eksporteres en diagnostikpakke efter behov.
- **Bestemmelse af dataroden**. Rækkefølgen for `rt_home` er `RT_HOME` → platformens stihenvisning → stihenvisningen ved programmet → skrivbar bærbar mappe eller platformens datamappe.

#### Projektstruktur

```text
renpy-translator/
├── run.py                     # Fælles startpunkt (tray/gui/web/server/stop)
├── renpy-translator.spec      # PyInstaller-pakkekonfiguration med kommentarer til listen over komponenter, der indlæses efter behov
├── installer/                 # Inno-script, RPM-specifikation, desktopfil og ikongenerering
├── .github/workflows/         # CI-build på tværs af platforme med smoke-test for health/deep og afhængigheder, der indlæses efter behov
├── tests/                     # pytest-test af eksportreparation, batchforsøg og forhåndskontrol af migrering
├── server/                    # FastAPI-backend
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Opgavehistorik, fremskridt, bekræftelse, annullering og gensidig udelukkelse
│   ├── mcp_service/           # MCP-lag (Streamable HTTP @ /mcp med udvalgte eller alle værktøjer)
│   └── api/                   # REST-ruter (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend med Vue 3, Vite, TS og Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Ren kernelogik uden afhængighed af brugerfladen
│   ├── db/                    # Projektdatabase med repositories til grundtabeller, indhold, figurer, ordliste, indlejret tekst, opdateringer og diagrammer
│   ├── database.py            # Facade til db-pakken (from db import ProjectDatabase)
│   ├── translator.py          # Facade til AI-oversættelse af batches, enkeltposter, navne og analyser
│   ├── llm_client.py          # OpenAI-kompatibel klient med nye forsøg og fejlklassificering
│   ├── prompts.py / prompt_data.py   # Promptskabeloner og statiske referencedata
│   ├── token_budget.py        # Fælles beregning af tokenbudget til batches, kontekst og outputgrænse
│   ├── translation_service.py # Orkestrering af oversættelse med batches, kontekst og databaselagring
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Statisk analyse af historiens forløb med forgreninger, scener og rekonstruktion af dynamiske spring (eksperimentelt)
│   ├── scene_builder.py / scene_composer.py   # Opbygning af historiediagram og sammensætning af sceneminiaturer med Pillow
│   ├── render_sandbox.py      # Sandkasse til gengivelse med Ren'Py-motoren (særligt eksperimentel)
│   ├── ai_screener.py         # AI-gennemgang af indlejret tekst
│   ├── source_tree.py         # Cache for kildekodetræet til genbrug af I/O ved forudvælgelse og detailgennemgang
│   ├── embedded_strings.py    # Udtræk og markering af indlejret tekst
│   ├── rt_home.py             # Bestemmelse af dataroden
│   ├── proc_registry.py       # Register over underprocesser, der afslutter hele procestræet ved lukning og forhindrer forældreløse processer
│   ├── services/              # Tjenestelag til projektoprettelse, opdatering, eksport, navne, indlejret tekst, historie- og relationsdiagrammer samt fælles orkestrering med game_pipeline
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Brugerdata (committes ikke)
```

#### Databasetabeller

| Tabel | Beskrivelse |
| :--- | :--- |
| `project_meta` | Projektmetadata som nøgle-værdi-par |
| `dialogues` | Dialogoversættelser med label-tilknytning |
| `ui_texts` | Oversættelser af brugerfladetekster |
| `characters` | Figuroplysninger med navn, profil og antal replikker. Primærnøglen er `id`. |
| `glossary` | Ordliste |
| `embedded_candidates` | Kandidater til indlejret tekst med gemte AI-afgørelser |
| `story_nodes` / `story_edges` | Sceneknuder og springkanter i historiediagrammet (eksperimentelt) |
| `story_scenes` / `story_scene_edges` | Scenekort, miniaturekandidater og tilknytninger (eksperimentelt) |
| `char_relations` / `char_avatars` | Figurrelationer og portrætter (eksperimentelt) |
| `data/app.db: jobs / job_events / settings` | Opgaver, hændelsesstrøm og globale indstillinger |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Planlagte opgaver, historik for LLM-kald og dagligt forbrug |

</details>

---

## Tak, licens og overholdelse af regler

Projektet udgives under **MIT-licensen** (se [LICENSE](../../LICENSE)). En særlig tak til disse open source-projekter.

- **[Ren'Py](https://github.com/renpy/renpy)** ([officielt websted](https://www.renpy.org/)). Værktøjet bruger projektets SDK til at generere oversættelsesskabeloner og som motor for eksporterede spil. Licensen er primært MIT med enkelte LGPL-komponenter. Ophavsretten tilhører Tom Rothamel og bidragyderne. Værktøjet distribuerer ikke SDK'et, men henviser til download fra det officielle websted.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. Dekompiler til `.rpyc` (MIT-licens, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Distributionspakkerne indeholder hele licensteksten i `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (PSF-licens, `tools/python-embed/LICENSE.txt`). Følger kun med Windows-pakkerne og bruges af dekompileringens underproces i det frosne kørselsmiljø.

> [!CAUTION]
> **Kontrollér dette før brug**
> 1. Værktøjet er kun til **læring, forskning og personlig brug**. Oversæt kun spil, som du har lovlige rettigheder til, eller som den oprindelige ophavsmand udtrykkeligt har givet tilladelse til. Brug ikke værktøjet til krænkende distribution eller kommercielle formål.
> 2. Tag helst en sikkerhedskopi af spillets originalfiler før oversættelse eller versionsopgradering.
> 3. Ved at bruge værktøjet bekræfter du, at du har læst og accepteret hele ansvarsfraskrivelsen nedenfor, og at du selv bærer det juridiske ansvar og ansvaret for brugen.

<details>
<summary><b>📜 Fold den fulde ansvarsfraskrivelse ud (9 fuldstændige juridiske bestemmelser)</b></summary>

<br>

#### 1. Værktøjets formål
Værktøjet (Ren'Py-spiloversætteren) er kun til **læring, forskning og personlig brug**. Det skal hjælpe med at oversætte spil, **som brugeren har lovlige rettigheder til**, eller **som den oprindelige ophavsmand udtrykkeligt har givet tilladelse til at oversætte**.

#### 2. Brugerens ansvar
Brugere af dette værktøj skal følge nedenstående krav.
- **Overhold lokale love og regler**. Sørg for, at brugen overholder lovgivningen i dit land og din region.
- **Respektér intellektuel ejendomsret**. Oversæt kun spil, som du har lovlige rettigheder eller tilladelse til.
- **Indhent gyldig tilladelse**. Sørg inden enhver oversættelse for at få udtrykkelig tilladelse fra den oprindelige ophavsmand eller rettighedshaveren.
- **Tag ansvar for brugen**. Brugeren bærer det fulde ansvar for alle følger af at bruge værktøjet.

#### 3. Overholdelse af lovgivningen
Vær opmærksom på, at landes og regioners regler om følgende emner varierer.
- **Ophavsret**. Retten til at oversætte er en del af ophavsretten. Oversættelse uden tilladelse kan udgøre en krænkelse.
- **Indholdsregler**. Lande har forskellige regler om spredning af digitalt indhold.
- **Digital ophavsret**. Love som DMCA har særlige bestemmelser om digitalt indhold.
- **Eksportkontrol**. Visse typer indhold kan være omfattet af regler om eksportkontrol.

**Brugeren er ansvarlig for at kende og overholde relevante love og regler i sin region.**

#### 4. Udviklernes ansvarsfraskrivelse
Udviklerne af værktøjet erklærer følgende.
- De **producerer, opbevarer eller distribuerer ikke** noget spilindhold.
- **De opfordrer ikke til og støtter ikke nogen form for krænkelse.**
- **De bærer intet juridisk ansvar for brugernes anvendelse af værktøjet.**
- **De hæfter ikke for direkte eller indirekte tab som følge af brugen.**
- **De forbeholder sig ret til når som helst at ændre, opdatere eller ophøre med at levere værktøjet.**

#### 5. Ophavsretsmeddelelse
- Ophavsretten til Ren'Py-motoren tilhører [Tom Rothamel](https://www.renpy.org/)
- Værktøjet er alene et hjælpemiddel til oversættelse og har ingen ophavsret til noget spil.
- Ophavsretten til oversatte spil tilhører den oprindelige ophavsmand.
- Brugeren skal respektere ophavsmandens intellektuelle ejendomsret og arbejde.

#### 6. Forbudte handlinger
Værktøjet må ikke anvendes til følgende.
- Oversættelse uden tilladelse af ophavsretligt beskyttede værker
- Distribution af oversættelser, der ikke er godkendt
- Krænkelse af andres intellektuelle ejendomsrettigheder
- Spredning af ulovligt indhold
- Enhver anden ulovlig handling

#### 7. Ansvarsfraskrivelse
**Værktøjet leveres, som det er, uden udtrykkelige eller underforståede garantier. Udviklerne er under ingen omstændigheder ansvarlige for følgende.**
- Direkte, indirekte, hændelige, særlige, pønale skader eller følgeskader
- Eventuelle følger af overtrædelser af lokal lovgivning
- Eventuelle krav som følge af ophavsretskrænkelser

#### 8. Brug indebærer accept
Når du bruger værktøjet, bekræfter du følgende.
- Du har læst og forstået vilkårene i ansvarsfraskrivelsen og accepterer dem alle.
- Du bekræfter, at det er tilladt at bruge værktøjet i din region.
- Du forpligter dig til at overholde alle gældende love og regler.

#### 9. Lovvalg
Fortolkning og håndhævelse af denne ansvarsfraskrivelse er underlagt lovgivningen i udviklernes region. Tvister skal løses i mindelighed gennem forhandling.

*Til sidst en påmindelse: Respektér spiludviklernes arbejde, og støt officielle spiludgivelser. Overhold lokale love og regler, og respektér intellektuel ejendomsret. Værktøjet er kun til læring og forskning. Brug det ikke kommercielt.*

</details>

---

## 💝 Støt udviklingen

Værktøjet er gratis og open source. Brug af tredjepartsmodeller kan medføre omkostninger. Hvis værktøjet har sparet dig for meget oversættelsesarbejde, må du gerne give projektet en **Star** eller byde udvikleren på en kop kaffe på en af måderne nedenfor. Al støtte bidrager til kommende funktioner og fejlrettelser.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Giv gerne projektet en Star!" width="660">
</a>

<sub>🐳 Støttebilledet kommer fra <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>. Dafeiyus README-bannertjeneste hæver automatisk niveauet efter antallet af GitHub Stars. Du kan også føje et banner til dit eget repository.</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Støt mig på Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Alipay QR-kode" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="WeChat Pay QR-kode" height="320"> |

</div>
