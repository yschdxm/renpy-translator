<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logo for Ren'Py-spilloversetteren">

# Ren'Py-spilloversetteren

**En samlet AI-arbeidsflate for oversettelse av visuelle romaner**
<br>
<sub>Fra spillimport med automatisk utpakking og kontekstbasert oversettelse med figurprofiler til sømløs videreføring ved versjonsoppdatering og eksport med ett klikk og automatisk retting av kompileringsfeil</sub>

<br>

[![Nyeste versjon](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Nyeste%20versjon)](https://github.com/yschdxm/renpy-translator/releases)
[![Totalt antall nedlastinger](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Totalt%20antall%20nedlastinger)](https://github.com/yschdxm/renpy-translator/releases)
[![Støttede plattformer](https://img.shields.io/badge/St%C3%B8ttede%20plattformer-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py-motoren](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-St%C3%B8tt%20utviklingen-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Vanlige utfordringer](#hvorfor-trengs-dette-verktøyet) · [Kjernefunksjoner](#kjernefunksjoner-i-korte-trekk) · [Oversettelsesflyt](#oversett-på-fem-trinn) · [Hurtig nedlasting](#kom-raskt-i-gang) · [Fullstendig brukerveiledning](guide.md) · [Utvikling og arkitektur](#utvikling-og-teknisk-arkitektur) · [Støtt utviklingen](#-støtt-utviklingen)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animert hoveddemo av Ren'Py-spilloversetteren" width="100%">
</picture>

</div>

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Eksport**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Eksperimentell)

Pakk ut hele ZIP-filen for Android og installer APK-filen som beskrevet i README.txt. Ved første oppstart velger du mappen eller alle .rtdata-filene samtidig. Installasjonsveiledningen og meldingene om valg av deler i appen vises på prosjektets målspråk. Systemets filvelger bruker enhetens språk.

- **ZIP med originalstruktur**　Ved vellykket eksport erstattes filen med samme navn.
- **Pakker per plattform**　Pakkene lagres per kjøring og plattform.

<br>

## Hvorfor trengs dette verktøyet?

Når en visuell Ren'Py-roman lokaliseres på tradisjonelt vis, går ofte 80 % av arbeidet med til **utpakkingsfeil, maskinoversettelser som bryter innlevelsen, dobbeltarbeid ved versjonsoppdateringer og krasj ved eksport**. Verktøyet er bygget rundt konkrete problemer i hele oversettelsesprosessen.

| Marerittet ved tradisjonell Ren'Py-lokalisering | Slik løser Ren'Py-spilloversetteren problemene |
| :--- | :--- |
| **Problemer med utpakking og kjøremiljø**<br>`.rpa`-arkiver, `.rpyc`-filer uten kildekode og SDK-versjoner som ikke passer til Ren'Py 7.x eller 8.x | **Opprett et prosjekt med ett klikk ved å velge en mappe eller dra inn en zip-fil**. Programmet gjenkjenner motorversjonen, laster fortrinnsvis ned riktig SDK og pakker ut og dekompilerer automatisk, slik at du kan starte med én gang. |
| **Maskinoversettelse ødelegger innlevelsen**<br>Navn oversettes vilkårlig, de samme faguttrykkene får ulike oversettelser, og alle figurene høres like ut. | **Kontekstbevisst AI-oversettelse**. Ett kall oversetter navn og lager profiler av figurenes personlighet og talemønstre. Ordlisten bygges opp automatisk, og relevante termer legges inn for hver batch for å spare tokener. |
| **Uoversatte tekster og motorkrasj ved eksport**<br>Knapper uten `_()` i kildekoden blir oversett, ubeskyttede `%` gir feil, og hardkodede engelske skrifttyper gir firkanter. | **Søk etter innebygd tekst og rett kompileringsfeil automatisk ved eksport**. Programmet søker lokalt i kildekoden, tilbyr valgfri AI-gjennomgang, beskytter ubeskyttede `%` og erstatter skrifttyper for oversettelsen. Ved eksport validerer det med SDK-et og forsøker å rette kompileringsfeil automatisk. |
| **En spilloppdatering gjør oversettelsesarbeidet bortkastet**<br>Når opphavspersonen gir ut en ny versjon, er det vanskelig å overføre og matche titusenvis av eksisterende oversettelser. | **Oppdater prosjektet på stedet med ett klikk på Oppdater versjon**. Oversettelser overføres ved nøyaktig samsvar med originalteksten. Linjer med små endringer forhåndsutfylles ut fra likhet og føres opp på en gjennomgangsliste. Ved feil eller avbrudd rulles prosjektet automatisk tilbake til forrige versjon. |
| **Batchoversettelse av titusenvis av linjer krever tilsyn, og lukking av vinduet stopper oppgaven**<br>Oppgaver avbrytes når grensesnittet lukkes, ingen følger med på API-kjøringer til halv pris om natten, og det er vanskelig å overlate arbeidet til en AI-assistent. | **Tre grensesnitt med bakgrunnsdrift, planlagte oppgaver og direkte MCP-tilkobling**. Bakgrunnstjenesten kjører videre når du lukker systemstatusfeltet, skrivebordsvinduet eller WebUI. Batchkjøringer kan planlegges over midnatt, og Claude Code eller Cursor kan styre programmet direkte. |

---

## Kjernefunksjoner i korte trekk

Når du oppretter et prosjekt, kan du velge mellom 41 målspråk, blant annet forenklet og tradisjonell kinesisk. Hvert prosjekt har ett fast målspråk. Du kan opprette flere oversettelser av samme spill fra sikkerhetskopien av originalspillet. Grensesnittspråket kan følge systemet eller velges manuelt. Promptregler lastes ut fra grensesnittspråket og prosjektets mål. Eldre tilpassede maler kan beholdes etter gjennomgang ved første bruk.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Fem kjernefunksjoner i korte trekk" width="100%">
  </picture>
</div>

<br>

### Diagram over forgreninger i handlingen og relasjoner mellom figurer (eksperimentelt)

I tillegg til hovedflyten for oversettelse og eksport følger det med to visualiseringer for store visuelle romaner.

- **Handlingsdiagram**. Spillskriptene analyseres statisk, inkludert menyvalg, hopp, kall og statisk rekonstruksjon av dynamiske hopp. AI oppsummerer hver scene. Scenekortene har miniatyrbilder og farger for oversettelsesstatus (`grønt=ferdig` / `gult=delvis` / `grått=uoversatt`). Du kan hoppe til avslutninger, utvide stier til søketreff automatisk, filtrere på fil og oppdatere trinnvis.
- **Relasjonsdiagram for figurer**. AI leser replikkene og utleder hvilke grupper figurene tilhører og hvordan de henger sammen. Du kan filtrere etter gruppe, slå forbindelser for felles opptredener av og på og legge til, slette eller redigere relasjoner manuelt. Manuelle relasjoner beholdes når AI beregner på nytt. Figurkortene viser portretter fra spillets figurbilder og en liste over relasjoner.
- **Gjengivelse med spillmotoren (eksperimentelt)**. Pillow setter som standard sammen miniatyrbilder og figurbilder. Når funksjonen slås på, kjøres spillkode. Bruk den bare for spill du stoler på. Programmet spiller av og gjengir scener med spillets egen Ren'Py-motor i en sandkasse, med støtte for ekte ATL-animasjoner, flerlags figurbilder med layeredimage og CG-bilder.

> [!WARNING]
> **Om de eksperimentelle funksjonene**. Handlingsdiagrammet bygger på statisk skriptanalyse og AI-sammendrag, og relasjonene utledes av AI fra replikkene. Funksjonene er **ikke fullstendig validert og samsvarer ikke nødvendigvis helt med den faktiske handlingen eller relasjonene i spillet**. De er til orientering og påvirker verken oversettelse eller eksport.
> Gjengivelse med spillmotoren er særlig eksperimentelt. Spill med omfattende tilpasset initialisering kan gi feil eller ufullstendig gjengivelse. Feil meldes tydelig, uten stille tilbakefall. Du kan når som helst slå av funksjonen og gå tilbake til Pillow.

<details>
<summary><b>📋 Utvid hele funksjonslisten (prosjektadministrasjon, finpussing, AI-modeller og oppgavediagnostikk)</b></summary>

<br>

- **Prosjektadministrasjon**
  - Under Prosjekter på startsiden kan du åpne flere prosjekter samtidig og arbeide med hvert prosjekt i en egen fane. Dra en fane ut av vinduet for å se to prosjekter side om side.
  - Prosjekter bruker den globale modellen som standard. Velg en annen konfigurasjon under «Oversettelsesmodus» i prosjektet. Hvis du sletter den, må du velge en ny før du sender flere forespørsler.
  - Dra prosjektfanen til fanelinjen i et annet vindu for å flytte den dit. Et tilleggsvindu lukkes automatisk når du flytter eller lukker den siste fanen. Lokale utkast lagres automatisk. Velg Lagre for å bruke endringene i prosjektet.
  - Lagre endringene og lukk prosjektfanen før du oppdaterer prosjektet, gir det nytt navn eller sletter det.
  - Opprett et prosjekt med ett klikk fra en spillmappe eller zip-fil, pakk ut `.rpa` og dekompiler `.rpyc` automatisk. Bare spill med rpyc-filer uten kildekode trenger `unrpyc`.
  - Oppdager automatisk Ren'Py 8.x og 7.x og matcher den nøyaktige SDK-versjonen. Manglende SDK-er lastes ned automatisk. Hvis nøyaktig versjon mangler, brukes samme hovedversjon, og valget loggføres.
  - Oppdager automatisk om spillet har en oversettelse til målspråket, og spør hvordan den skal håndteres for å unngå dobbeltimport med SDK-malene.
  - Eksporter og importer hele prosjekter. Gjenbruk oversettelser mellom prosjekter med samme målspråk ved å matche originaltekst og sammenligne konflikter én for én.
- **Navneoversettelse og figuranalyse**
  - Henter automatisk ut figurdefinisjoner, inkludert `DynamicCharacter` og plassholdere for navn som spilleren kan endre.
  - Når standardnavnet for et tomt felt gjenkjennes, oversettes bare det. Navn spilleren skriver inn, beholdes uendret.
  - Ett AI-kall oversetter navn og analyserer personlighet, talestil og oversettelsesforslag. Svært lange replikker deles automatisk opp. Batchstørrelsen beregnes dynamisk ut fra modellens kontekstvindu.
- **Oversett og korrekturles grensesnitttekster og dialoger**
  - Søk, statusfilter (alle, uoversatt, oversatt, mislykket), sideinndeling, sortering og filtrering etter figur
  - Rediger i et vindu med flere linjer, forhåndsvis det filtrerte omfanget og erstatt tekst i flere oppføringer. Tøm oversettelser med ett klikk via flervalg eller direkte i raden for å sette dem tilbake til uoversatt.
  - Oversett én oppføring, avmerkede oppføringer, gjeldende side, alle uoversatte oppføringer, gjeldende filter eller valgte figurer. Bekreft omfanget før start, og stopp når som helst.
  - Bytt med ett klikk mellom tre oversettelsesmoduser (grundig med alle funksjoner, lett med termer, navn og forslag, eller ren batchbehandling), med fem separate kontekstvalg.
  - Skriv stilguiden selv eller la AI lage en fra et utvalg replikker. Legg til, slett og rediger oppføringer i ordlisten via grensesnittet, se tekstkilden og filtrer etter registreringsmåte.
  - Når du trekker ut innebygd tekst, kan du spore faste tekster som sendes til visning i brukergrensesnittet, og se dem i sammenheng med resten av kildekoden. Når du bekrefter, legges de til i oversettelsestabellen.
- **Spilleksport**
  - Fyll ut dialoger og grensesnitttekster med ett klikk, skriv en `translate python`-blokk som overstyrer figurnavn, og legg til skrifttyper for oversettelsen, inkludert `font_replacement_map`, samt tilgang til språkvalg.
  - Håndterer automatisk formateringsfeller med `%` i Ren'Py. Ubeskyttede `%` beskyttes, mens `strftime` og `%(name)s` beholdes.
  - Fjerner automatisk `.rpy` fra dekompileringen slik at den ferdige pakken kjører spillets opprinnelige bytekode. For eldre prosjekter uten sikkerhetskopi får du tydelig beskjed om at eksportpakken bruker bytekode som SDK-et har kompilert på nytt.
- **AI-modelloppsett**
  - Støtter OpenAI-kompatible grensesnitt og protokoller som Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go med flere). Bytt mellom oppsett når som helst, med umiddelbar virkning og uten å avbryte pågående oppgaver. Tilkoblingen kan testes.
  - Tre valg for resonnering (følg standard, på og av), kompatible med thinking-parametere i samme format hos blant andre DeepSeek V4, GLM og Doubao. Et tomt temperaturfelt sendes ikke.
  - For OpenCode Go (`opencode.ai`) legges en stabil økthodeverdi `x-opencode-session` automatisk til.
  - Bytt tema på fanelinjen. I Preferanser finner du informasjon om programmet og kan se etter oppdateringer via GitHub Releases manuelt eller automatisk i bakgrunnen ved oppstart.
- **Oppgavesystem og diagnostikk**
  - Åpne oppgavesenteret fra sidepanelet på startsiden. Langvarige bakgrunnsoppgaver lagres og gir sanntidslogger over SSE. I et prosjekt har du et uttrekkbart oppgavepanel, en statuslinje og en indikator for kjørende oppgaver. Etter oppdatering eller omstart kobles programmet til igjen og spiller av fremdriften automatisk.
  - Bakgrunnsoppgaver fortsetter når du går tilbake til startsiden eller lukker en prosjektfane.
  - Loggen under fremdriftslinjen viser tidspunkt for trinn, grupper og resultater. Appen avviser nye oppgaver og vanlige endringer som er i konflikt med en pågående oppgave. Mens modellen oversetter, kan du lagre oversettelser manuelt. Destruktive handlinger som å slette de berørte oversettelsene samlet er blokkert. Prøv igjen når den pågående oppgaven er avsluttet.
  - Du kan planlegge 15 oppgavetyper. Automatisk søk etter innebygd tekst bruker bare lokale regler, uten å kalle opp modellen eller be om bekreftelse. Bare sikkerhetskopien av det opprinnelige spillet som allerede er knyttet til målprosjektet, blir kontrollert.
  - Interaktive oppgaver kan vente på manuell bekreftelse, for eksempel ved oppdagelse av eksisterende oversettelser eller gjennomgang av innebygd tekst. Dialogboksen åpnes automatisk igjen når du åpner nettleseren på nytt.
  - Oversettelse kan stoppes etter gjeldende batch eller avbrytes med en gang. Nye forsøk gjelder bare ufullførte oppføringer innenfor omfanget som kan bekreftes for den opprinnelige oppgaven.
  - Hvis svarstrømmen brytes under satsvis oversettelse av dialog eller tekst i grensesnittet, prøver appen automatisk på nytt. Hver forespørsel får opptil 3 forsøk totalt og kan bli belastet flere ganger. Oppgaven stopper hvis tidsfristen for første svar eller videre utdata utløper.
  - Bruksstatistikken viser utvikling etter modell, tokentype og prosjekt, med tidsbasert prising og ny beregning av tidligere kostnader. Detaljer finnes i forespørselsloggen. Programloggen kan filtreres etter søkeord, nivå og modul og beholdes som standard i 30 dager.
  - **Startside → Innstillinger → Bruksstatistikk → Kvoter og budsjetter · Kun lokal tilgang** Et budsjettvarsel gir bare beskjed. Et strengt budsjett blokkerer forespørsler ved for lav saldo, manglende priser eller ubekreftet kostnadstak.

</details>

---

## Oversett på fem trinn

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Helautomatisk arbeidsflyt for oversettelse på fem trinn" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Se den fullstendige illustrerte [**brukerveiledningen**](guide.md) for omvisning i grensesnittet, finjustering av innstillinger, gjennomgang av innebygd tekst og oppsett av MCP-klienter.

---

## Kom raskt i gang

### 1. Last ned og installer

Last ned installasjonspakken eller den portable utgaven for operativsystemet ditt fra [**Releases-siden**](https://github.com/yschdxm/renpy-translator/releases).

| Plattform | Anbefalt format | Beskrivelse |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Installasjonspakken krever ikke administratorrettigheter og har innebygd dekompileringsmiljø. Den portable utgaven er klar til bruk etter utpakking. |
| **macOS** | `*.dmg` | Klargjort som en `.app`-applikasjon. Arkitekturen fremgår av utgivelsespakken. |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Tilgjengelig for både `x86_64` og `ARM64` |

### 2. Kom i gang på tre trinn

På startsiden kan du administrere prosjekter, konfigurere modeller og se bruksstatistikk og programlogger.

1. **Start programmet**. Det blir værende i systemstatusfeltet. Høyreklikk der for å velge `Åpne grensesnittet` (åpne skrivebordsvinduet), `Åpne i nettleser` (åpne i nettleseren) eller `Avslutt tjenesten` (avslutt tjenesten). Standardadressen til WebUI er `http://localhost:7861`. **Preferanser → LAN-tjeneste** · Av som standard. Koble til via HTTPS etter aktivering.
   Som standard prøver den lokale tjenesten først port 7861 og LAN-tjenesten port 7862. Hvis den foretrukne porten er i bruk eller reservert av systemet, velger tjenesten automatisk en ledig port og viser både den foretrukne og den faktiske adressen. Innstillingene endres ikke. Neste gang tjenesten starter, prøver den den foretrukne porten først.
   Du finner den gjeldende HTTPS-adressen i innstillingene for LAN-tjenesten. MCP bruker porten den lokale tjenesten faktisk lytter på. Hvis adressen endres, kopierer du den nye MCP-adressen med ett klikk fra innstillingene og oppdaterer den i eksterne klienter.
2. **Sett opp AI-modellen**. Legg til en leverandør eller et tilpasset OpenAI-kompatibelt grensesnitt i modelloppsettet, for eksempel DeepSeek, Claude, GPT, OpenRouter eller OpenCode Go. Sjekk kontekstvindu og maksimal utdatalengde. Test tilkoblingen, lagre oppsettet og aktiver det.
3. **Importer spillet og begynn å oversette**. Velg en spillmappe i prosjektadministrasjonen, dra inn et `.zip`-arkiv eller bruk en sikkerhetskopi av originalspillet. Velg målspråk. Riktig Ren'Py SDK lastes ned ved behov når prosjektet opprettes. Du kan også laste det ned manuelt på forhånd i stiinnstillingene.

<details>
<summary><b>📁 Flytting av datamappen og avhengigheter ved dekompilering av spill med bare rpyc-filer</b></summary>

<br>

#### Datamappe
- **Portabel utgave**. Hvis det ikke er angitt en egen sti og mappen kan skrives til, lagres data som standard ved siden av den kjørbare filen. Kontroller faktisk sti, avslutt tjenesten og lagre en full sikkerhetskopi på et annet sted før oppgradering.
- **Installert utgave**. Installasjonsveiviseren for Windows bruker som standard `%LOCALAPPDATA%\renpy-translator`. Stien kan endres både i veiviseren og i programmet under Stiinnstillinger → Datamappe. Før flytting fra programmet må sikkerhetskopien ligge utenfor gammel og ny datamappe og installasjonsmappen. Når installasjonspakken kjøres på nytt, oppdages den eksisterende versjonen automatisk. Du kan velge **oppdatering på stedet med samme sti** med samme datamappe eller ny installasjon. Du kan velge installasjonsspråk. Første gang brukes Windows-visningsspråket som standard, eller engelsk hvis det ikke støttes. Oppdateringer foreslår forrige valg, og avinstallering bruker installasjonsspråket. I Windows beholdes data som standard ved avinstallering. Ved interaktiv avinstallering kan du bekrefte sletting av appdata i den viste mappen, inkludert prosjekter og lokale sikkerhetskopier. Ved stille avinstallering beholdes data alltid.

#### Dekompileringsavhengigheter (bare nødvendig for spill med rpyc-filer uten kildekode)
- Windows-installasjonspakken og den portable ZIP-filen inneholder `unrpyc` og `python-embed`. De brukes bare hvis den tilhørende kildekoden til en `.rpyc`-fil mangler.
- I utviklingsmiljøer eller eldre portable Windows-pakker som mangler komponentene kan du laste ned kildekoden fra [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), pakke den ut og gi mappen navnet `tools/unrpyc/`. Ved fryst kjøremiljø skal også [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) pakkes ut til `tools/python-embed/`. Hvis komponentene ikke er konfigurert, får du konkrete installasjonsanvisninger når du oppretter et prosjekt for et spill med bare rpyc-filer.

</details>

---

## Utvikling og teknisk arkitektur

Les [innføringen for utviklere](../../CONTRIBUTING.md) før du bidrar. Den dekker isolert oppstart, mappeansvar, [frontend og UI](../../contributing/ui.md), [testmatrisen](../../contributing/testing.md) og [commits og utgivelser](../../contributing/delivery.md).

**Teknologistakk**. Backend med `FastAPI + SSE + SQLite (Python 3.12)`, frontend med `Vue 3 + TypeScript + Naive UI + Pinia` og tre grensesnitt med `pywebview + pystray` (systemstatusfelt, skrivebordsvindu og WebUI i nettleseren).

<details>
<summary><b>🛠️ Kjør og test fra kildekoden</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Kjøremoduser**. WebUI bruker som standard `http://localhost:7861`. Adressen kan endres med miljøvariabelen `PORT`. Etter frontendendringer går du til `web/` og kjører `npm run build` på nytt.

```bash
uv run python run.py              # Systemstatusfeltmodus (standard, åpner grensesnittet automatisk og har loggkonsoll under utvikling)
uv run python run.py --mode gui   # Bare skrivebordsvindu (grensesnittet avsluttes når vinduet lukkes, tjenesten fortsetter i bakgrunnen)
uv run python run.py --mode web   # Åpne bare nettleseren
uv run python run.py --mode server # Tjeneste i forgrunnen (til feilsøking)
uv run python run.py --mode stop  # Stopp bakgrunnstjenesten
```

**Kjør tester**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Pakking for flere plattformer og CI-utgivelser</b></summary>

<br>

PyInstaller støtter ikke krysskompilering. GitHub Actions (`.github/workflows/build.yml`) bygger automatisk etter plattformmatrisen når en `v*`-tagg pushes eller arbeidsflyten startes manuelt.

```text
renpy-translator-setup-<ver>-windows.exe          Windows-installasjonspakke (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows-utgave uten installasjon
renpy-translator-<ver>-macos.dmg                  macOS (.app-pakke, arkitektur etter utgivelsespakke)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Generell Linux-utgave uten installasjon (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Generell Linux-utgave uten installasjon (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Portabel Linux-utgave (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Portabel Linux-utgave (ARM64)
```

> Versjonsnummeret hentes automatisk fra taggen, for eksempel `v0.3.0` → `0.3.0`. Manuelt startede testbygg bruker `dev` som plassholder.

**Lokalt bygg (Windows)**

Klargjør `staging/tools/unrpyc` og `staging/tools/python-embed` i et rent byggarbeidsområde. Ikke bygg pakker i en portabel mappe med brukerprosjekter, konfigurasjon eller logger. Bygg installasjonspakken først og legg så analysekomponentene til den portable ZIP-filen. Se [byggarbeidsflyten](../../.github/workflows/build.yml) for alle avhengigheter og fremgangsmåten på de ulike plattformene.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Avhengigheter for skrivebordsvindu i Linux**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` er deklarert for automatisk installasjon i `.deb` og `.rpm`. Hvis skrivebordsavhengighetene mangler, kan du bruke tjenesten i forgrunnen og nettleseren.

</details>

<details>
<summary><b>🏗️ Kjernedesign, prosjekttre og databasetabeller</b></summary>

<br>

#### Kjernedesign
- **Separat frontend og backend** · FastAPI REST + SSE. Hvert vindu viser fremdrift og modellsvar i sanntid via én SSE-tilkobling. Når tilkoblingen gjenopprettes, hentes lagrede hendelser uten å sende forespørsler til modellen på nytt.
- **Vedvarende drift i systemstatusfeltet**. Tjenesten, skrivebordsvinduet og nettleseren er separate prosesser. Bakgrunnsoppgaver fortsetter også når alle grensesnitt er lukket.
- **Varig lagring av oppgaver**. Oppgaver og hendelsesstrømmer lagres i `data/app.db`. Etter oppdatering og ny tilkobling vises historikken automatisk. Oppgaver som er i konflikt, kan ikke kjøre samtidig. Avbruddsstatus er standardisert slik at `cancelled` ikke feilmerkes som `failed`.
- **SQLite-isolasjon**. Hvert prosjekt har sin egen `project.db`. WAL-modus og en gjeninntredbar lås per instans serialiserer samtidige lese- og skriveoperasjoner. Oversettelser lagres enkeltvis.
- **Feildiagnostikk**. Grensesnittet viser feil, programloggen lagrer kontekst der sensitive opplysninger er filtrert bort, og en diagnostikkpakke kan eksporteres ved behov.
- **Bestemmelse av dataroten**. Prioritering for `rt_home`: `RT_HOME` → plattformens stihenvisning → stihenvisningen ved programmet → skrivbar portabel mappe eller plattformens datamappe.

#### Prosjektstruktur

```text
renpy-translator/
├── run.py                     # Felles inngangspunkt (tray/gui/web/server/stop)
├── renpy-translator.spec      # PyInstaller-pakkekonfigurasjon med kommentarer til listen over komponenter som lastes ved behov
├── installer/                 # Inno-skript, RPM-spesifikasjon, skrivebordsfil og ikongenerering
├── .github/workflows/         # CI-bygg på tvers av plattformer med røykprøve for health/deep og avhengigheter som lastes ved behov
├── tests/                     # pytest-tester for eksportreparasjon, nye batchforsøk og forhåndskontroll av migrering
├── server/                    # FastAPI-backend
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Oppgavehistorikk, fremdrift, bekreftelse, avbrudd og gjensidig utelukkelse
│   ├── mcp_service/           # MCP-lag (Streamable HTTP @ /mcp med utvalgte eller alle verktøy)
│   └── api/                   # REST-ruter (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend med Vue 3, Vite, TS og Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Ren kjernelogikk uten avhengighet av grensesnittet
│   ├── db/                    # Prosjektdatabase med repositorier for grunntabeller, innhold, figurer, ordliste, innebygd tekst, oppdateringer og diagrammer
│   ├── database.py            # Fasade for db-pakken (from db import ProjectDatabase)
│   ├── translator.py          # Fasade for AI-oversettelse av batcher, enkeltoppføringer, navn og analyse
│   ├── llm_client.py          # OpenAI-kompatibel klient med nye forsøk og feilklassifisering
│   ├── prompts.py / prompt_data.py   # Promptmaler og statiske referansedata
│   ├── token_budget.py        # Felles beregning av tokenbudsjett for batcher, kontekst og utdatagrense
│   ├── translation_service.py # Orkestrering av oversettelse med batcher, kontekst og databaselagring
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Statisk analyse av handlingsforløpet med forgreninger, scener og rekonstruksjon av dynamiske hopp (eksperimentelt)
│   ├── scene_builder.py / scene_composer.py   # Bygging av handlingsdiagram og sammensetting av sceneminiatyrer med Pillow
│   ├── render_sandbox.py      # Sandkasse for gjengivelse med Ren'Py-motoren (særlig eksperimentelt)
│   ├── ai_screener.py         # AI-gjennomgang av innebygd tekst
│   ├── source_tree.py         # Mellomlager for kildekodetreet for gjenbruk av I/O under forhåndsutvalg og detaljvurdering
│   ├── embedded_strings.py    # Uttrekk og merking av innebygd tekst
│   ├── rt_home.py             # Bestemmelse av dataroten
│   ├── proc_registry.py       # Register over underprosesser som avslutter hele prosesstrær ved lukking og forhindrer foreldreløse prosesser
│   ├── services/              # Tjenestelag for prosjektoppretting, oppdatering, eksport, navn, innebygd tekst, handlings- og relasjonsdiagrammer, med felles orkestrering gjennom game_pipeline
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Brukerdata (sjekkes ikke inn)
```

#### Databasetabeller

| Tabell | Beskrivelse |
| :--- | :--- |
| `project_meta` | Prosjektmetadata som nøkkel-verdi-par |
| `dialogues` | Dialogoversettelser med label-tilknytning |
| `ui_texts` | Oversettelser av grensesnitttekster |
| `characters` | Figuropplysninger med navn, profil og antall replikker. Primærnøkkelen er `id`. |
| `glossary` | Ordliste |
| `embedded_candidates` | Kandidater for innebygd tekst med lagrede AI-avgjørelser |
| `story_nodes` / `story_edges` | Scenenoder og hoppkanter i handlingsdiagrammet (eksperimentelt) |
| `story_scenes` / `story_scene_edges` | Scenekort, miniatyrkandidater og tilhørighet til scener (eksperimentelt) |
| `char_relations` / `char_avatars` | Figurrelasjoner og portretter (eksperimentelt) |
| `data/app.db: jobs / job_events / settings` | Oppgaver, hendelsesstrøm og globale innstillinger |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Planlagte oppgaver, historikk for LLM-kall og daglig bruk |

</details>

---

## Takk, lisens og regelverk

Prosjektet gis ut under **MIT-lisensen** (se [LICENSE](../../LICENSE)). En særlig takk til følgende prosjekter med åpen kildekode.

- **[Ren'Py](https://github.com/renpy/renpy)** ([offisielt nettsted](https://www.renpy.org/)). Verktøyet bruker Ren'Pys SDK til å generere oversettelsesmaler og som kjøremotor for eksporterte spill. Lisensen er hovedsakelig MIT med enkelte LGPL-komponenter. Opphavsretten tilhører Tom Rothamel og bidragsyterne. Verktøyet distribuerer ikke SDK-et og viser til nedlasting fra det offisielle nettstedet.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. Dekompilerer for `.rpyc` (MIT-lisens, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Distribusjonspakkene inneholder hele lisensteksten i `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (PSF-lisens, `tools/python-embed/LICENSE.txt`). Følger bare med Windows-pakkene og brukes av dekompileringens underprosess i det fryste kjøremiljøet.

> [!CAUTION]
> **Kontroller dette før bruk**
> 1. Verktøyet er utelukkende til **læring, forskning og personlig bruk**. Oversett bare spill du har lovlige rettigheter til eller som opphavspersonen uttrykkelig har gitt tillatelse til. Bruk det ikke til distribusjon som krenker rettigheter eller til kommersielle formål.
> 2. Ta helst en sikkerhetskopi av de originale spillfilene før oversettelse eller versjonsoppgradering.
> 3. Ved å bruke verktøyet bekrefter du at du har lest og godtatt hele ansvarsfraskrivelsen nedenfor, og at du selv tar det juridiske ansvaret og ansvaret for bruken.

<details>
<summary><b>📜 Utvid den fullstendige ansvarsfraskrivelsen (9 fullstendige juridiske vilkår)</b></summary>

<br>

#### 1. Verktøyets formål
Verktøyet (Ren'Py-spilloversetteren) er bare til **læring, forskning og personlig bruk**. Verktøyet skal hjelpe brukere med å oversette spill **de har lovlige rettigheter til** eller **de har fått uttrykkelig tillatelse til å oversette fra opphavspersonen**.

#### 2. Brukerens ansvar
Brukere av verktøyet skal følge kravene nedenfor.
- **Følg lokale lover og regler**. Sørg for at bruken er i samsvar med lover og regler i landet og regionen din.
- **Respekter immaterielle rettigheter**. Oversett bare spill du har lovlige rettigheter eller tillatelse til.
- **Innhent gyldig tillatelse**. Før du oversetter et spill, må du sørge for å ha uttrykkelig tillatelse fra opphavspersonen eller rettighetshaveren.
- **Ta ansvar for bruken**. Brukeren har det fulle ansvaret for alle konsekvenser av å bruke verktøyet.

#### 3. Etterlevelse av regelverket
Vær oppmerksom på at lover og regler om disse emnene varierer mellom land og regioner.
- **Opphavsrett**. Retten til å oversette er en del av opphavsretten. Uautorisert oversettelse kan utgjøre et inngrep.
- **Innholdsregler**. Land har forskjellige regler for distribusjon av digitalt innhold.
- **Digital opphavsrett**. Lover som DMCA innfører særlige regler for digitalt innhold.
- **Eksportkontroll**. Noe innhold kan være omfattet av eksportkontrollregler.

**Brukeren er ansvarlig for å kjenne til og følge relevante lover og regler i sin region.**

#### 4. Utviklernes ansvarsfraskrivelse
Utviklerne av verktøyet gir følgende erklæring.
- De **produserer, lagrer eller distribuerer ikke** spillinnhold.
- **De oppfordrer ikke til og støtter ikke noen form for rettighetsinngrep.**
- **De tar ikke juridisk ansvar for brukernes anvendelse av verktøyet.**
- **De tar ikke ansvar for direkte eller indirekte tap som følge av bruken.**
- **De forbeholder seg retten til når som helst å endre, oppdatere eller avvikle verktøyet.**

#### 5. Opphavsrettsmerknad
- Opphavsretten til Ren'Py-motoren tilhører [Tom Rothamel](https://www.renpy.org/)
- Verktøyet er bare et hjelpemiddel for oversettelse og eier ingen opphavsrett til spill.
- Opphavsretten til oversatte spill tilhører den opprinnelige opphavspersonen.
- Brukerne skal respektere opphavspersonens immaterielle rettigheter og arbeid.

#### 6. Forbudte handlinger
Verktøyet må ikke brukes til følgende.
- Oversettelse av opphavsrettslig beskyttede verk uten tillatelse
- Distribusjon av oversettelser uten tillatelse
- Inngrep i andres immaterielle rettigheter
- Spredning av ulovlig innhold
- Enhver annen ulovlig handling

#### 7. Ansvarsfraskrivelse
**Verktøyet leveres som det er, uten uttrykkelige eller underforståtte garantier. Utviklerne er under ingen omstendigheter ansvarlige for følgende.**
- Direkte, indirekte, tilfeldige, særlige eller pønale skader eller følgeskader
- Eventuelle følger av brudd på lokal lovgivning
- Eventuelle krav som følge av opphavsrettsinngrep

#### 8. Bruk innebærer samtykke
Ved å bruke verktøyet bekrefter du følgende.
- Du har lest og forstått alle vilkårene i ansvarsfraskrivelsen og godtar dem.
- Du bekrefter at bruken av verktøyet er tillatt i din region.
- Du forplikter deg til å følge alle gjeldende lover og regler.

#### 9. Lovvalg
Lovgivningen i utviklernes region gjelder for tolkning og håndheving av ansvarsfraskrivelsen. Tvister skal løses i minnelighet gjennom forhandling.

*Til slutt en påminnelse: Vis respekt for spillutviklernes arbeid og støtt offisielle spillutgivelser. Følg lokale lover og regler og respekter immaterielle rettigheter. Verktøyet er bare til læring og forskning. Ikke bruk det kommersielt.*

</details>

---

## 💝 Støtt utviklingen

Verktøyet er gratis og har åpen kildekode. Bruk av tredjepartsmodeller kan koste penger. Hvis det har spart deg mye oversettelsesarbeid, kan du gjerne gi prosjektet en **Star** eller spandere en kaffe på utvikleren på en av måtene nedenfor. All støtte bidrar til nye funksjoner og feilrettinger.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Gi gjerne prosjektet en Star!" width="660">
</a>

<sub>🐳 Støttebildet kommer fra <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>. Dafeiyus README-bannertjeneste øker nivået automatisk etter antall GitHub Stars. Du kan også legge til et banner i ditt eget repositorium.</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Støtt meg på Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Betalingskode for Alipay" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="Betalingskode for WeChat Pay" height="320"> |

</div>
