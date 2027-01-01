# Ren'Py-oversetter · Bruksanvisning

[README](README.md) · [Nedlastinger](https://github.com/yschdxm/renpy-translator/releases)

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

En ZIP kan inneholde mapper, en annen ZIP med spillet eller en APK med RPA-filer. Du kan også velge separate RPA-filer sammen med hovedpakken. Hvis flere spill eller plattformer oppdages, pakker du ut den ytre ZIP-filen og velger én utgave.

Originalpakke med samme versjon for målplattformen (valgfritt) · ZIP / APK / XAPK / APKS

**Eksport**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Eksperimentell)

Importer spillmappen eller ZIP-filen til et lokalt prosjekt i Ren'Py-oversetteren, kontroller oversettelsene, og eksporter en spillkopi som kan testes.

Importer bare spill du stoler på og har tillatelse til å behandle. Modellforespørsler kan inneholde originaltekst, oversettelser og kontekst og medføre kostnader. Prøv først å oversette litt tekst.

**Første gangs bruk**　Velg programspråk under «Preferanser», og test tilkoblingen under «Modellkonfigurasjon». Klikk «?» ved sidetittelen for å åpne den tilhørende delen. Skjermbildene viser hvor kontrollene finnes. Knappeteksten følger gjeldende grensesnitt.

Modellkonfigurasjon → Nytt prosjekt → Navn og figurer → UI-strenger → Dialog → Skriftkonfigurasjon → Eksporter spill

**Andre språk · Languages**

[简体中文](../使用说明.md) · [English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Modellkonfigurasjon

Startside → Innstillinger → Modeller

![Modellkonfigurasjon](../screenshots/07-settings.png)

Velg en leverandør eller et tilpasset kompatibelt API, angi API-nøkkel og modell-ID, og kontroller kontekstvindu og maksimal utdatalengde. Test tilkoblingen, lagre konfigurasjonen og aktiver den.

Klikk «Hent modelliste» for å lese tilgjengelige modeller for gjeldende konto på nettet og legge dem til i nedtrekkslisten. Denne handlingen leser bare modellkatalogen og sender ingen tekst som skal oversettes. På plattformer med mange modeller, som SiliconFlow og OpenRouter, kan du hente listen og velge derfra. Med «Tilpasset OpenAI-kompatibelt API» kan du angi Base URL og modell-ID manuelt og beholde kompatibiliteten med spesielle gatewayer.

- **Kontekstvindu** er den samlede kapasiteten modelltjenesten faktisk tilbyr (1 K = 1,024 Tokens og 1 M = 1,048,576 Tokens). For lokale modeller angir du faktisk lastet verdi.
- **Maksimal utdatalengde** er største tillatte antall utdatatoken i én forespørsel, inkludert tanketoken som leverandøren regner med i kvoten. Verdien brukes til genereringsgrensen og dynamisk batchstørrelse.
- Tenkeinnhold teller med i maksimal utdatalengde. Alle oversettelses- og gjennomgangsfunksjoner bruker denne innstillingen.

Under avanserte innstillinger kan du justere temperatur og tenkemodus. Eksplisitt hurtigbufring er slått av som standard og er bare tilgjengelig for enkelte kombinasjoner av tjenesteadresse og modell. Skriving til eller lagring i hurtigbufferen kan koste penger.

Kontroller kapasitet og enhetspriser på nytt når du bytter leverandør eller modell. Kontekstvinduet i eldre modellkonfigurasjoner konverteres fra K til Token. Eldre versjoner brukte 1000 for å angi at utdatagrensen ikke var angitt. Etter oppgradering står feltet tomt, og du må angi den faktiske kapasiteten. I nye konfigurasjoner kan du angi 1000 uttrykkelig.

Den aktive konfigurasjonen gjelder alle prosjekter. Se kapittel 2 for SDK og datakatalog, kapittel 16 for MCP-tilkobling og kapittel 19 for bruksstatistikk.

## 2. Banekonfigurasjon

![Banekonfigurasjon](../screenshots/11-paths.png)

### Ren'Py SDK

Når du oppretter, oppdaterer eller eksporterer et prosjekt, finner programmet en SDK som samsvarer nøyaktig med spillmotorens versjon, og laster den ned hvis den mangler. Hvis den nøyaktige versjonen ikke kan hentes, brukes den nyeste i samme hovedversjon, og oppgaveloggen varsler om dette. SDK-er installeres fast under tools/ i datakatalogen.

### Datakatalog

Her lagres prosjekter, konfigurasjon, logger, eksporter og andre data. Vent til oppgavene er ferdige før du flytter dem, ta en fullstendig kopi og velg en tom katalog. Ikke avslutt tjenesten under migreringen. Nye plasseringer for eksterne sikkerhetskopier av originalspillet flytter ikke de gamle sikkerhetskopiene.

Før du oppgraderer programmet, eksporterer du en prosjektpakke, avslutter bakgrunnstjenesten og kopierer hele datakatalogen. Ta også en separat sikkerhetskopi av spillfilene. Ved tilbakeføring åpner du kopien fra før oppgraderingen med den gamle programversjonen og tar vare på oversettelsene fra den nye versjonen separat.

> Ta en fullstendig sikkerhetskopi utenfor både den gamle og den nye katalogen før migreringen, og sett av ekstra plass til hele datamengden. Programmet kopierer og kontrollerer filene først og fjerner bare identiske gamle kopier etter at byttet er fullført. Selve programoppgraderingen krever ingen manuell migrering.

## 3. Prosjektadministrasjon

![Prosjektadministrasjon](../screenshots/01-projects.png)

Lagre endringene og lukk prosjektets faner i alle vinduer før du reparerer eller oppdaterer prosjektet.

På startsiden kan du administrere prosjekter, konfigurere modeller og se bruksstatistikk og programlogger. Under Prosjekter på startsiden kan du åpne flere prosjekter samtidig og arbeide med hvert prosjekt i en egen fane.

Dra en fane ut av vinduet for å se to prosjekter side om side. Hvis det nye vinduet ikke kan åpnes, forblir den opprinnelige fanen åpen. Fanen følger musepekeren mens du drar den.

Prosjekter bruker den globale modellen som standard. Velg en annen konfigurasjon under «Oversettelsesmodus» i prosjektet. Hvis du sletter den, må du velge en ny før du sender flere forespørsler.

Dra prosjektfanen til fanelinjen i et annet vindu for å flytte den dit. Et tilleggsvindu lukkes automatisk når du flytter eller lukker den siste fanen. Lokale utkast lagres automatisk. Velg Lagre for å bruke endringene i prosjektet. Velg Utkast · Eksporter i prosjektbiblioteket for å hente lokale utkast, også dem du beholdt da du slettet et prosjekt. Via LAN lagres utkast bare i den gjeldende nettleserøkten.

En prosjektpakke lagrer oversettelsesarbeidet, en sikkerhetskopi av originalspillet brukes til reparasjon eller til å opprette et annet prosjekt, og det eksporterte spillet brukes til prøvekjøring. De tre kan ikke erstatte hverandre.

### Nytt prosjekt

![Nytt prosjekt](../screenshots/08-new-project.png)

Velg ett av 41 målspråk når du oppretter et prosjekt. Standard målspråk følger grensesnittspråket, men kan angis under «Preferanser». Opprett et nytt prosjekt fra originalspillet for å lage en oversettelse til et annet språk.

Velg originalspillets rotkatalog med underkatalogen `game/`, en ZIP-fil eller en sikkerhetskopi av originalspillet. Eksisterende prosjektpakker kan importeres i prosjektbiblioteket. Ved behov pakker programmet ut `.rpa`, bruker unrpyc på `.rpyc`-filer uten kildekode og lager deretter oversettelsesmaler med Ren'Py SDK før de importeres til SQLite. Windows-utgivelsen inneholder dekompileringskomponenter.

Hvis en eksisterende oversettelse blir funnet mens et prosjekt opprettes eller oppdateres i bakgrunnen, åpnes en ny bekreftelsesdialog.

Når du oppretter eller oppdaterer et prosjekt, gjenkjenner appen vanlige alternative navn for alle 41 målspråk. Både `chinese` og `schinese` betyr forenklet kinesisk. Hvis «Fant eksisterende oversettelser» viser én entydig måloversettelse, kan du velge **Importer eksisterende oversettelser**, **Slett oversettelsen og oversett på nytt** eller **Avbryt**.

Er det flere oversettelser, kan du se en forhåndsvisning, krysse av for dem du vil ha, og velge **Importer valgte oversettelser**. Ved regionale varianter eller ukjente koder må du bekrefte at oversettelsen skal brukes for gjeldende målspråk. Velg **Hopp over importen** hvis ingen oversettelse samsvarer tydelig. Mangler kommentarer med originalteksten, gjenoppretter appen oversatte replikker som samsvarer med spillmalene.

Du kan bare slette når mappen entydig tilhører måloversettelsen. Bare denne oversettelsen fjernes fra spillkopien, og malene lages på nytt. Originalspillet, andre språkversjoner og manuelle oversettelser i prosjektet bevares. Ingen forespørsler som koster penger, sendes automatisk.

Å rette gjenkjent kildespråk endrer ikke oversettelsesmålet. Versjonsoppdatering, reparasjon og import av prosjektpakker beholder prosjektets opprinnelige mål. Import mellom prosjekter krever samme målspråk, og forenklet og tradisjonell kinesisk kan ikke importeres direkte til hverandre. Hvis et eldre prosjekt har et oversettelseslag som ikke kan gjenkjennes, må du ta en sikkerhetskopi først og deretter kontrollere språket i eksisterende oversettelser i prosjektets språkpanel. Bekreftelse konverterer ikke oversettelsene.

### Spillsikkerhetskopi

«Spillsikkerhetskopi» lagrer de originale spillfilene før behandling. «Eksporter prosjektpakke» lagrer oversettelsesprosjektet, og sikkerhetskopien av originalspillet følger ikke med i prosjektpakken.
Du kan slå sikkerhetskopiering av eller på separat ved opprettelse og oppdatering. Sikkerhetskopien er en ukomprimert ZIP-fil på omtrent samme størrelse som spillet. Opplasting av en ZIP-fil krever også midlertidig plass til utpakking.
Standardplasseringen er `backups/originals` under datakatalogen. Du kan velge en ekstern katalog. Endring av plassering flytter ikke eksisterende eksterne sikkerhetskopier.
Bare én kopi av et identisk arkiv beholdes. Hvis opprettelse eller oppdatering av prosjektet ikke fullføres, finner du ferdige sikkerhetskopier under «Ikke tilknyttet».

- I et eldre prosjekt kan du klikke «Legg til sikkerhetskopi for prosjektet», velge prosjektet og oppgi katalogen eller ZIP-filen for originalspillet i samme versjon.
- «Reparer prosjekt» velger først den tilknyttede sikkerhetskopien og kontrollerer SHA-256 før bruk. Du kan også velge «Opprett prosjekt fra sikkerhetskopi». Ved kontroll og utpakking av sikkerhetskopien vises behandlet og samlet datamengde.
- Sletting av et prosjekt beholder sikkerhetskopien av originalspillet. De to nyeste historiske versjonene beholdes som standard, og eldre versjoner merkes «Kan ryddes bort». Kontroller alle tilknyttede prosjekter, merk dem og bekreft sletting før opprydding. Sletting av sikkerhetskopier av originalspillet sletter ikke oversettelser.
- Hvis kontrollen av sikkerhetskopien mislykkes, kan du oppgi originalspillet på nytt. Hvis kilden inneholder symbolske lenker eller katalogkoblinger, må du ta vare på originalene selv og slå av sikkerhetskopiering denne gangen.

### Prosjektadministrasjon

Bakgrunnsoppgaver fortsetter når du går tilbake til startsiden eller lukker en prosjektfane. Lagre endringene og lukk prosjektfanen før du oppdaterer prosjektet, gir det nytt navn eller sletter det.

| Knapp | Forklaring |
|---|---|
| Åpne | Åpner prosjektet i en egen fane eller bytter til fanen hvis den allerede er åpen |
| Gi nytt navn | Endre prosjektnavnet uten å endre målspråk |
| Oppdater prosjekt | Oppgrader prosjektet på stedet når en ny spillversjon kommer (se kapittel 12) |
| Reparer prosjekt | Oppdater et eldre prosjekt med originalspillet etter en programoppgradering, og behold eksisterende oversettelsesdata |
| Eksporter | Eksporter en prosjektpakke til sikkerhetskopi eller flytting. Bruk «Importer prosjekt» på en annen maskin. |
| Slett | Slett prosjektdata uten å påvirke originalspillet |

## 4. Navn og figurer

![Navn og figurer](../screenshots/02-names.png)

Navneoversettelse og karakteranalyse bruker prosjekttermer fra dialog og UI-strenger. Bare den innebygde referansen for UI-strenger utelates.

Navne- og figuranalyse kan suppleres etter hvert, og du kan oversette før alle figurer er behandlet. Fastsett oversatte navn for hovedfigurene først for å redusere uoverensstemmelser i navn.

- **Behandle figurer samlet**　Merk figurene som skal behandles, klikk «Oversett valgte (antall)» øverst, og velg å oversette og analysere, bare oversette navn eller bare analysere. Avkrysningsboksen i tabellhodet endrer bare denne siden. Nedtrekksmenyen ved siden av tilbyr «Velg alle filterresultater». Figurer uten visningsnavn kan ikke velges. Utvalget beholdes når du blar mellom sider, men endring av søk eller filter tømmer det. Klikk «Opphev valg» eller trykk Esc for å gå tilbake til hele menyen. Batchhandlinger fyller bare ut det som mangler. Utfylte oversatte navn, innstillingen «Behold originalnavn» og eksisterende profiler beholdes.

- **Tøm oversettelser**　Tømmer de oversatte navnene til de valgte figurene, også navn som er angitt manuelt. Bryteren for originalnavn, analysen og eksisterende dialogoversettelser beholdes.
- **Fjern analyse**　Fjerner analyseprofilene til de valgte figurene. Oversatte navn og eksisterende dialogoversettelser beholdes.

Velg alle medlemmene i navnegruppen før du tømmer oversettelser.

**Mulig merknad**　Filtrer lagrede navn for å se etter forklaringer på variabler. Nye merkede navn lagres ikke og oversettes ikke på nytt automatisk.

**Oversettelsessjekk**　Under «Figurer», «UI-strenger» og «Dialog» kontrolleres bare oversatte oppføringer. «Oversikt» viser antall oppføringer som må sjekkes. Rett og lagre oversettelsen, eller ignorer advarsler og infomeldinger. Feil kan ikke ignoreres. Endringer i originalen eller oversettelsen utløser en ny kontroll. Velg oppføringene og bekreft «Oversett på nytt med AI». Det lages bare et utkast. Det kan koste penger. Før eksport kjøres en siste sikkerhetskontroll.

### Behold originalnavn

Utfylte oversatte navn beholdes. Tilknyttede dialoger og strenger følger bryteren. I eldre prosjekter kan du bekrefte tilknytningene under «Gjennomgang av navnetilknytninger».

Nye oversatte dialoger og UI-strenger knyttes til navn som kan gjenkjennes entydig. Når du endrer et oversatt navn eller bryteren, endres den tilknyttede teksten. Hvis du manuelt endrer et navn til et kallenavn ett sted, kan det stedet beholde sin egen skrivemåte. Et spill som allerede er eksportert, må eksporteres på nytt for at endringen skal vises.

Oversatt navn er likt originalnavnet → Konverter gammel innstilling for originalnavn

Filtrer, og merk bare figurene som skal konverteres. Utelat manuelt angitte navn som du vil beholde. Etter bekreftelse tømmes navnene som er like originalnavnet, bryteren for originalnavn slås på, og eksisterende oversettelser i hele prosjektet knyttes til.

### Gjennomgang av navnetilknytninger

Som standard filtrerer appen ut vanlige ord med små bokstaver som `you` og `woman` før den ser etter figurer med samme navn. For skriftsystemer uten store og små bokstaver sjekker den tiltaleformer og ordgrenser i språket.

Som standard trenger du ikke å kontrollere en linje når en generell betegnelse bare finnes i oversettelsen. Appen bruker også teksten som følger, til å gjenkjenne pronomen først i en setning. Hvis betegnelsen er navnet på en figur, kan du merke den som egennavn.

Enkelte beskrivelser, yrker og mediebetegnelser som bare finnes i oversettelsen, grupperes etter figur. Se eksemplene og bekreft automatisk modus for å kontrollere hver linje. Filtrer ventende linjer etter figur. En entydig oversettelse kan gi forslag om kobling ved vanlige ord eller avvik i stor og liten bokstav i artikkelen. Kontroller forslaget før du bekrefter. Kjente navn som bare finnes i oversettelsen, markeres med oransje for gjennomgang.

Når appen leter etter mulige nye navn, filtrerer den bort vanlige funksjonsord, rop skrevet med bare store bokstaver og generelle betegnelser. På tysk og i skriftsystemer uten skille mellom store og små bokstaver bruker den ikke store bokstaver som tegn på et navn. Under «Figurer og tiltaleformer» skiller appen yrkestitler fra andre tiltaleformer og generelle betegnelser ut fra kildespråket. Pronomen og gruppebetegnelser regnes ikke som yrkestitler.

Fra oversikten kan du gå direkte til oppføringer som må vurderes. Hvis flere figurer henter navn fra samme variabel, kan du under «Figurer og tiltaleformer» velge hvis oversatte navn som skal brukes i teksten. Figurene beholdes som egne oppføringer.

1. Under **Klar til tilknytning** velger du en setning til venstre og sammenligner originaltekst, gjeldende oversettelse og tilknytningens virkning til høyre. Etter bekreftelse går du automatisk videre til neste oppføring.
2. Under **Krever vurdering** ser du årsaken og konteksten. Hvis navnet viser til en figur, klikker du **Knytt til manuelt**, velger figuren og skriver inn navnet slik det står i setningen. Du må bare velge forekomst når samme tekstutdrag forekommer flere ganger. Lagring erstatter alle tilknytninger i setningen. For vanlige ord eller kallenavn du ikke vil knytte til, kan du klikke **Ignorer denne setningen**.
3. **Ignoreringsforslag** samler oppføringer som AI med høy sikkerhet har vurdert som vanlige ord, pronomen eller utelatelser. Merk oppføringene og klikk **Ignorer valgte**. **Fant konflikter** samler mulige feiloversettelser og ugyldige tilknytninger som må kontrolleres før du bestemmer deg.
4. **Andre spor** omfatter tekst som ikke samsvarer med en kjent figur. Under **Behandlet** kan du kontrollere tilknyttede og ignorerte setninger. «Opphev tilknytning og ignorer» gjenoppretter den lagrede oversettelsen.

Under «Behandlet» kan du merke oppføringer på tvers av sider og klikke «Angre valgte» for å oppheve tilknytninger og gjenopprette lagrede oversettelser. Oversatte navn i figurtabellen endres ikke.

Under **Behandlet** filtrerer du på **Ignorert**, velger setningen og klikker **Angre ignorering**. Hvis den opprinnelige tilknytningen fortsatt er gyldig og teksten er uendret, gjenopprettes tilknytningen. Hvis en eldre versjon ikke lagret tilknytningen, figuren er ugyldig eller teksten er endret, beholdes gjeldende tekst og matches på nytt.

Avmerking ved linjens begynnelse beholdes på tvers av sider. Avkrysningsboksen i tabellhodet endrer bare denne siden, mens «Velg alle filterresultater» ved siden av dekker alle sider. Før du starter AI-gjennomgang, kontrollerer du antallet som sendes, hvordan eksisterende resultater skal behandles, og tokenbudsjettet under avanserte alternativer. Navnegjennomgang kan lage bare forslag eller automatisk bruke resultater som oppfyller vilkårene. Når du angrer en batch, beholdes senere endringer.

- Bare generer forslag
- Balansert (anbefalt) · Resultater med høy sikkerhet brukes automatisk. Andre beholdes som forslag eller venter på manuell bekreftelse.
- Automatisk bruk · Endringer brukes automatisk så langt sikkerhetsreglene tillater, og hver batch kan fortsatt angres.

Etter en feil eller et avbrudd kontrollerer du først den opprinnelige oppgaven i oppgavesenteret. Ved nye forsøk behandles bare ufullførte oppføringer i det opprinnelige omfanget. Hvis omfanget ikke kan bekreftes, går du tilbake til den opprinnelige siden og velger på nytt. Allerede sendte forespørsler kan fortsatt medføre kostnader.

## 5. UI-strenger

![UI-strenger](../screenshots/03-strings.png)

Start oversettelse → Oversett alle uoversatte / Oversett gjeldende filterresultater / Oversett siden

- I tabellen kan du **klikke en oversettelse for å åpne flerlinjeredigering** og samtidig se originalteksten. Enter gir ny linje. Klikk «Lagre» eller trykk Ctrl/⌘+Enter. Utkastet beholdes hvis lagringen mislykkes, og «Avbryt» forkaster endringene.
- **Oversett eller tøm valgte oppføringer**　Avmerking ved linjens begynnelse beholdes på tvers av sider. Avkrysningsboksen i tabellhodet endrer bare denne siden, og «Velg alle filterresultater» ved siden av dekker alle sider. Klikk «Oversett valgte» og bekreft. Bare uoversatte oppføringer i utvalget oversettes, og eksisterende oversettelser beholdes. Kontroller utvalget hvis du vil oversette på nytt, og klikk «Tøm valgte oversettelser» og bekreft.
- **Finn og erstatt oversettelser**: erstatter oversettelser i hele det filtrerte omfanget på alle sider, med eksakt tekstsamsvar og forskjell på store og små bokstaver. Forhåndsvis antall treff, antall forekomster og før-og-etter-sammenligning for de første 30 oppføringene før du bekrefter. Originalteksten endres ikke. Hvis relevante oversettelser endres etter forhåndsvisningen, må du forhåndsvise på nytt. Erstatningen matcher variabler og merker i oversettelsene, så kontroller forhåndsvisningen.
- På hver linje velger du «AI-oversettelse» for å oversette oppføringen på nytt, eller «Kontekst» for å se hvor den står i kildekoden.

### Gjennomgang av innebygd tekst

Når du oppretter et prosjekt, viser oppgaven fremdriften for skanning av innebygd tekst og kobling av navn. Begge trinnene fullføres lokalt uten modellkall før oppgaven avsluttes. Etter en versjonsoppdatering skanner programmet innebygd tekst automatisk i bakgrunnen med lokale regler og uten modellkall. Se fremdriften i oversikten, eller åpne **Gjennomgang av innebygd tekst** fra strengsiden. I eldre prosjekter og prosjekter der kildekoden er endret manuelt, kan du klikke **Skann på nytt**.

Når du har skannet et eldre prosjekt på nytt, kan du gå gjennom faste tekster som sendes til brukergrensesnittet via flere skript, for eksempel innholdet i SMS-er, svaralternativer og listeoverskrifter. Sjekk at teksten vises på skjermen før du bruker uttrekket. Disse faste verdiene lagres bare i oversettelsestabellen. La hoppmål, ressursnavn og verdier som brukes i spillogikken, stå uendret. Tekst i bilder skannes ikke.

1. Velg tekst til venstre. Til høyre vises vurderingsgrunnlag, kildekodekontekst og bruksmåte automatisk. Du kan filtrere på tekst, fil og type.
2. **Foreslått for uttrekk** lar deg legge til filterresultater på tvers av sider. **Krever vurdering** støtter manuell behandling eller første AI-vurdering ved behov. Tekst som bare brukes til ressurser eller logikk og er vurdert til å hoppes over, havner under **Foreslått å hoppe over**. **Fant risiko** kan inneholde tekst som brukes både til visning og logikk, så kontroller kildekoden. Merk oppføringer for å hoppe over dem eller legge dem til i ventende endringer på tvers av sider. Risikable oppføringer gir en ekstra advarsel.
3. **Legg til i ventende endringer** og **Hopp over** lagres automatisk. Åpne listen under **Ventende endringer** for å kontrollere eller fjerne kandidater. **Hent ut valgte** behandler alle ventende oppføringer uavhengig av filter. Når oppgaven er fullført, vises nye oppføringer på strengsiden.
4. Under **Behandlet** kan du filtrere på **Hentet ut** eller **Hoppet over**, merke oppføringer og klikke **Angre valgte**. Blandede valg og handlinger på tvers av sider støttes. Angring av uttrekk bygger opp oversettelsestabellen på nytt og beholder eksisterende strenger og oversettelser. Samme tekst kan fortsatt brukes andre steder.

Treff i oversettelsestabellen lar originalskriptet være uendret. Oversettelsesmerker i kildekoden og dynamiske tekstmaler skrives bare om i eksportkopien. AI-gjennomgang sender kandidater og relevant kildekode, og omfanget bekreftes før bruk.

## 6. Dialog

![Dialog](../screenshots/04-dialogue.png)

Velg denne siden, filterresultater, alle uoversatte oppføringer eller bestemte figurer under «Start oversettelse». Merk oppføringer og bruk «Oversett valgte» for bare å oversette de uoversatte i utvalget. Klikk en oversettelse for å redigere manuelt, og lagre med Ctrl/⌘+Enter.

Navne- og figuranalyse kan suppleres etter hvert, og du kan oversette før alle figurer er behandlet. Fastsett oversatte navn for hovedfigurene først for å redusere uoverensstemmelser i navn.

### Oversettelsesmodus

- Dyp · alle effekter: figurtrekk + terminologiuttrekk + stilguide + kontekst (kvalitet først).
- Lett · ordliste + navnetabell + bare oversettelsesforslag.
- Bare batch · behandler bare gjeldende batch uten ekstra referansemateriale.

### Stilguide

Åpne stilguiden under «Mer», skriv inn krav manuelt eller la AI generere dem fra et utvalg dialoglinjer. Etter lagring må du slå på stilguiden under «Finjuster» for å sende den med forespørslene.

### Finjuster

- **Antall referanselinjer** kan settes til 0–200. Med 0 tas ingen referansedialog med. Enkeltlinjeoversettelse tar opptil det angitte antallet linjer før og etter, mens batchoversettelse bare tar kontekst før første oppføring i batchen. Antallet reduseres når det er lite plass.
- **Setninger per batch** justeres automatisk etter kontekstvindu, utdatagrense og faktisk tekstlengde.

- **Kontekst**: se skriptetiketten og teksten før og etter setningen for å vurdere tonen.

«Stopp etter denne batchen» venter på at sendte forespørsler returnerer og lagres, uten å starte nye batcher eller nye forsøk. «Avbryt nå» bryter forespørselen, og leverandøren kan fortsatt belaste den.

Etter en feil eller et avbrudd kontrollerer du først den opprinnelige oppgaven i oppgavesenteret. Ved nye forsøk behandles bare ufullførte oppføringer i det opprinnelige omfanget. Hvis omfanget ikke kan bekreftes, går du tilbake til den opprinnelige siden og velger på nytt. Allerede sendte forespørsler kan fortsatt medføre kostnader.

Hvis svarstrømmen brytes under satsvis oversettelse av dialog eller tekst i grensesnittet, prøver appen automatisk på nytt. Hver forespørsel får opptil 3 forsøk totalt og kan bli belastet flere ganger. Oppgaven stopper hvis tidsfristen for første svar eller videre utdata utløper.

## 7. Ordliste

![Ordliste](../screenshots/05-glossary.png)

Når ordlisten er slått på, kan relevante termer brukes som referanse i senere oversettelser. Endring av termer skriver ikke om eksisterende oversettelser.

- **Legg til**　Originaltekst (påkrevd) · Oversettelse · Tekstkilde (Dialog / UI-strenger / Ikke angitt)
- **Registreringsmåte**　AI / Manuell / Importer / Navnegjennomgang
- **Søk**: søk med omtrentlig samsvar i originaltekst eller oversettelse. Kolonneoverskriftene «Originaltekst», «Oversettelse», «Registreringsmåte» og «Opprettet» kan klikkes for å sortere.
- **Rediger oversettelsen ved å klikke**: rett termer som AI har oversatt unøyaktig. Endringene gjelder umiddelbart i senere oversettelser.
- **Slett**: krever en ny bekreftelse.

Avmerking ved linjens begynnelse beholdes på tvers av sider. Avkrysningsboksen i tabellhodet endrer bare denne siden, og «Velg alle filterresultater» ved siden av dekker alle sider.

- **Tøm valgte oversettelser**　Bare de valgte oversettelsene tømmes. Originalteksten, tekstkilden og registreringsmåten beholdes.
- **Slett valgte oppføringer**　Sletter de valgte oppføringene og oversettelsene deres permanent. Handlingen kan ikke angres.

## 8. Eksport og import

Verktøylinjene på sidene for dialogoversettelse, strengoversettelse, navneoversettelse og ordliste har **Eksporter** og **Importer**. Dialog-, streng- og navnesidene har i tillegg **Importer fra et annet prosjekt**, forklart nedenfor.

**Eksporter**: merk innholdet som skal eksporteres (de fire typene kan kombineres fritt, og typen på gjeldende side er forhåndsmerket), og velg format og kolonner. Filene lagres i `exports/<prosjektnavn>/`. I dialogen kan du laste ned filene eller åpne katalogen direkte:

- **Excel (.xlsx)**: ett regneark per type, med fete kolonneoverskrifter og frosset første rad.
- **Word (.docx)**: en egen del og tabell for hver type.
- **Oversatt Word (.docx)**: inneholder bare originalteksten, én oppføring per linje, og ingenting annet. Send filen til en oversetter, og importer den oversatte filen tilbake som forklart nedenfor.
- **Tekst (.txt)**: vanlig tekst med inndeling, som kan åpnes direkte i Notisblokk i Windows.
- **JSON (.json)**: strukturerte data som kan behandles av programmer eller importeres tilbake.

På dialog- og strengsidene kan du velge «Bare gjeldende filterresultater» for å eksportere etter gjeldende filter, figur og søkeord.

**Importer**: velg en fil, så skrives oversettelsene tilbake og antallet for hver type vises, inkludert oppføringer uten treff:

- **JSON** (formatet som eksporteres fra dette verktøyet): matcher originalteksten uavhengig av rekkefølge. Alle oppføringer med samme originaltekst får oversettelsen tilbake, og termer som mangler i ordlisten, legges til automatisk.
- **Oversatt Word**: oversetteren erstatter hver originaltekstlinje med en oversettelse og importerer filen tilbake. Linjene kobles til databaseoppføringene i samme rekkefølge. **Innholdstypen og omfanget som velges ved import, må være nøyaktig de samme som ved eksport.** Ulikt antall linjer gir en feil. Linjer som er like originalteksten, regnes som uoversatt og hoppes over. ⚠️ Feil type eller omfang kan koble oversettelser til feil oppføringer. Kontroller før import.

**Importer fra et annet prosjekt** (dialog-, streng- og navnesider): spill i samme serie og nyutgaver har ofte store mengder gjentatt tekst. Gjenbruk ferdige oversettelser fra andre prosjekter. Tre trinn: velg kildeprosjekt og innholdstype → forhåndsvis gruppene → bekreft import.

- **Klar til import**: uoversatte oppføringer i gjeldende prosjekt er forhåndsmerket.
- **Konflikt**: oversettelsene er forskjellige. Sammenlign originaltekst, gjeldende oversettelse og kildeprosjektets oversettelse én oppføring om gangen, og velg «Bruk kildeprosjektet» eller «Behold gjeldende». Batchknapper er tilgjengelige.
- **Mulige treff**: originaltekst som ligner, men har tydelige forskjeller utover variabelnavn eller merker. Likhetsgraden vises, **alle må bekreftes manuelt**, og de importeres ikke som standard.
- Oppføringer med identiske oversettelser hoppes over automatisk. Importen skjer i to trinn. Hvis prosjektdata endres etter forhåndsvisningen, må du forhåndsvise på nytt før du bekrefter.

## 9. Historiegren-diagram

![Historiegren-diagram](../screenshots/09-story-graph.png)

> ⚠️ **Eksperimentell funksjon som ikke er fullt utprøvd. Nøyaktighet kan ikke garanteres.** Historiediagrammet lages ved statisk skriptanalyse og AI-sammendrag. Dynamiske hopp i komplekse spill, som hendelsesstyring og programmert navigasjon, kan bare gjenopprettes med statiske metoder. **Resultatene kan avvike fra spillets faktiske historie**, med manglende grener, feilscener eller feiltolket avslutning. Bruk siden bare som referanse under oversettelse, ikke som faktagrunnlag for historien.

Spillskriptene analyseres statisk og historien organiseres i et diagram etter scener. Hver scene vises som et kort med AI-generert tittel og sammendrag, miniatyrbilde, figurer og oversettelsesstatus i farger: grønn = alt oversatt / gul = delvis oversatt / grå = uoversatt. Linjer mellom kortene viser hopp i historien.

- **Bygg historiediagram**: statisk analyse, AI-sammendrag per scene og sammensatte miniatyrbilder. Første bygging kan ta tid. **Bygg opp på nytt** er en fullstendig gjenoppbygging med ny AI-analyse, mens **Inkrementell oppdatering** bare legger til nytt innhold uten å kjøre AI på nytt.
- **Fold ut ett nivå om gangen**: klikk `+` til høyre på kortet for å vise senere grener. **Søk** etter tittel, sammendrag eller etikett, så foldes korteste vei til treffet ut automatisk. Velg i **Hopp til avslutningen**, så sentreres diagrammet og veien foldes ut.
- **Filtrer etter fil** filtrerer bare visningen. Bryteren **Uavklarte hopp** styrer om dynamiske hopp som statisk analyse ikke kan avgjøre, skal vises.
- **Bytt miniatyrbilde**: hver scene har flere bildeforslag som kan velges manuelt på kortet.

**Motorgjengivelse (eksperimentell)**: bryteren øverst på siden deles med siden for figurrelasjonskart. Endringer gjelder begge sider.

> ⚠️ **Motorgjengivelse kjører spillkode.** Slå den bare på for spill du stoler på. Spill med svært tilpasset initialisering kan feile i gjengivelsen eller vise ufullstendige bilder. Feil vises **tydelig**, uten stille tilbakefall. Slår du av bryteren, brukes Pillow-sammensetning igjen, og andre funksjoner påvirkes ikke.

## 10. Figurrelasjonskart

![Figurrelasjonskart](../screenshots/10-relations.png)

> ⚠️ **Eksperimentell funksjon som ikke er fullt utprøvd. Nøyaktighet kan ikke garanteres.** AI utleder relasjoner fra dialogen, og **resultatene kan avvike fra spillets faktiske figurrelasjoner**, med manglende vurderinger, feilvurderinger eller skjevheter. Bruk resultatene bare som veiledning.

- **Generer relasjonskart med AI**: AI leser dialogen og utleder relasjoner mellom figurer, som fargelegges etter kategorien i tegnforklaringen. Du kan filtrere etter **tilhørighet** og slå av eller på linjer for **opptreden sammen**.
- **Generer på nytt med AI** erstatter forrige automatiske resultat. **Relasjoner som er lagt til manuelt, beholdes.**
- **Legg til relasjon** oppretter en relasjon manuelt. Klikk en figurs portrett for å åpne figurkortet med portrettbilde, antall dialoglinjer og relasjonsliste. Portrettbildet kan byttes manuelt med et av forslagene.
- Bryteren **Motorgjengivelse (eksperimentell)** deles med historiesiden. Når den er på, gjengis portrettbildene i motorens sandkasse. Bruk bare for spill du stoler på, og slå bryteren av ved feil.

## 11. Eksporter spill

Når standardnavnet for et tomt felt gjenkjennes, oversettes bare det. Navn spilleren skriver inn, beholdes uendret. Oversett standardnavnet og eksporter på nytt. I eldre lagringer uten registrert valg kan også et innskrevet navn som er identisk med standardnavnet, vises oversatt.

- **ZIP med originalstruktur**　Ved vellykket eksport erstattes filen med samme navn.
- **Pakker per plattform**　Velg minst én plattform (PC / macOS / Android). Pakkene lagres per kjøring og plattform.
- **Kontroll før eksport → Eksportoversikt**　Automatisk retting kan endre oversettelser og medføre modellkostnader.

Ved eksport til Android inngår nedlastinger i den samlede fremdriften. Mengden overførte data vises over fremdriftslinjen. Hvis totalstørrelsen er ukjent, vises bare den målte mengden nedlastede data uten prosenttall. Ved kopiering, pakking og kontroll av APK-ressurser vises mengden behandlede data over den samme linjen. Ved signering og kontroll av signaturen vises tiden som har gått, i sekunder.

Pakk ut hele ZIP-filen for Android og installer APK-filen som beskrevet i README.txt. Ved første oppstart velger du mappen eller alle .rtdata-filene samtidig. Installasjonsveiledningen og meldingene om valg av deler i appen vises på prosjektets målspråk. Systemets filvelger bruker enhetens språk.

![Eksporter spill](../screenshots/06-export.png)

**Løs navnekonflikter** · Merket av → Oversett på nytt med AI → Bekreft → Lagre

Lager bare et utkast. Det kan koste penger.

Rett skadde variabler eller merker i hver berørte oppføring. Ellers beholder oppføringene originalteksten ved eksport. Hvis en oversettelse er i konflikt med en term eller et personnavn med samme navn, brukes oppføringens egen oversettelse.

Oversettelsessjekk → Navn / Strenger / Dialog → Revider oversettelse → Lagre

Originaltekst: `%dHP` · Feil `HP` · Revider oversettelse `%d HP`

### Metode for språkbytte

- **Standard målspråk** lar spillet starte første gang med det valgte språket uten å legge til en knapp.
- **Språkknapp**: viser flyttbare knapper for originalspråk og målspråk øverst til venstre i hovedmenyen og på innstillingsskjermen, uten å endre spillets eget grensesnitt. Plasseringen huskes.
- **Innebygd knapp**: legger til knappen i spillets egen innstillingsskjerm. Alternativet kan ikke velges hvis det ikke finnes et egnet sted for knappen.
- Hvis spillet har sin egen språkbryter, kan verken standard målspråk eller språkknappen velges. Kontroller at originalmenyen kan bytte til den nye oversettelsen.

For prosjekter som stammer fra macOS, kan du velge **Ta med macOS-programskallet** (forhåndsmerket). Etter utpakking inneholder eksportpakken en `.app` som kan dobbeltklikkes for å kjøre. Uten avmerking inneholder pakken bare spillprosjektet, som PC-versjonen.

### Start eksport

1. Fyll inn oversettelser for dialog og strenger.
2. Skriv figurnavn i `translate python`-overstyringsblokken.
3. Legg til skriftkartlegging for oversettelsen under «Skriftkonfigurasjon».
4. Legg til språkbytte etter den valgte metoden.

Programmet kontrollerer kompileringsfeil ved eksport. Automatisk reparasjon kan kalle modellen, skrive om oversettelser eller hoppe over problematisk innebygd tekst. Hvis eksporten fortsatt mislykkes, kontrollerer du det aktuelle skriptet ved hjelp av oppgaveloggen.

Dekompilerte `.rpy`-filer fjernes automatisk. Eksportpakken bruker spillets opprinnelige skriptbytekode, og spillmotoren kompilerer oversettelsesfilene ved første oppstart. Prosjekter fra eldre programversjoner mangler denne sikkerhetskopien, og eksportpakken inneholder da bytekode som SDK-en har kompilert på nytt. Du får beskjed på eksportsiden og i oppgaveloggen.

**ZIP med originalstruktur**　Den ferdige ZIP-filen ligger i `exports/<prosjektnavn>/<prosjektnavn>-translated.zip`. Pakk den ut for å kjøre spillet. «Åpne eksportkatalog» på siden tar deg direkte dit.

Se eksemplene for målspråket og varslene om manglende tegn først. Forhåndsvisningen kontrollerer bare noen tegn. Etter eksport må du også kontrollere linjebryting, høyre-til-venstre-oppsett, bokstavsammenføyning, avkuttede menyer og bytte tilbake til originalen i spillet.

## 12. Oppdater versjon / reparer prosjekt

### Oppdater prosjekt

Lagre endringene, lukk prosjektfanen og finn prosjektet under Prosjekter på startsiden.

Velg den nye spillversjonen (katalog eller ZIP). Eksisterende oversettelser, navn, termer og stilguide beholdes. Allerede oversatt tekst arves automatisk etter originalteksten, og bare ny eller endret tekst må oversettes. Prosjektet sikkerhetskopieres automatisk før oppdateringen, slik at du kan rulle tilbake.

Du kan oppdatere med en utgave av samme spill for en annen plattform. Sjekk prosjektpakken før du deler den, siden den lagrer fjernede kildetekster og oversettelser. Oversettelsen gjenopprettes automatisk bare hvis originalen kommer tilbake i samme skriptenhet og språklag og det finnes ett entydig treff.

Prosjektadministrasjon → Oppdateringsrapport

### Oppgradering og tilbakeføring

Før du oppgraderer programmet, eksporterer du en prosjektpakke, avslutter bakgrunnstjenesten og kopierer hele datakatalogen. Ta også en separat sikkerhetskopi av spillfilene. Ved tilbakeføring åpner du kopien fra før oppgraderingen med den gamle programversjonen og tar vare på oversettelsene fra den nye versjonen separat.

Du kan velge språk manuelt under installasjon. Første installasjon følger Windows-visningsspråket som standard og bruker engelsk hvis språket ikke støttes. Oppgraderinger beholder forrige valg som standard, og avinstallasjon bruker installasjonsspråket. Windows-avinstallering beholder data som standard. Ved interaktiv avinstallering kan du bekrefte sletting av programdata i den viste katalogen, inkludert prosjekter og lokale sikkerhetskopier. Stille avinstallering beholder alltid data.

**Windows · v0.1.0–v0.5.16**　Avinstallasjonsprogrammet for Windows sletter hele installasjonskatalogen. Lagre data og sikkerhetskopier utenfor denne katalogen.

Kontroller den faktiske datakatalogen under «Banekonfigurasjon» etter oppgradering, og kontroller deretter oversettelser, antall figurer og modellkapasitet. Hvis figurer forsvinner eller oversettelseslag bare skiller seg i store og små bokstaver, må du beholde originaldatabasen og en kopi etter oppgraderingen og stanse batchskriving midlertidig.

Kontroller målspråk og skrivelag første gang du åpner et eldre prosjekt. Bekreftelse av språk konverterer ikke oversettelsene. Forhåndsvis berørte oppføringer før du velger migrering, arkivering eller gjenoppretting.

### Reparer prosjekt

Databasestrukturen migreres automatisk når du åpner prosjektet, uten originalspillet. Vanlige programoppgraderinger krever ikke reparasjon. Prosjekter som ble opprettet før v0.5.12 eller uten registrert versjon, kan bruke en eldre ressursstruktur. Oversikten foreslår da en prøvekjøring. Hvis du ikke finner originalspillet, kan du fortsette å oversette, eksportere en prosjektpakke som sikkerhetskopi og deretter eksportere spillet for testing. Original bytekode og ressursstruktur som ikke ble lagret i et eldre prosjekt, kan ikke gjenopprettes fra oversettelsene. Hvis det eksporterte spillet ikke fungerer som det skal, må du først bruke den tilknyttede sikkerhetskopien eller finne originalspillet i samme versjon og reparere.

Du kan også når som helst klikke «Reparer prosjekt» for et prosjekt på prosjektsiden, eller velge «Reparer prosjekt» direkte under «Prosjekthandlinger» i oversikten. Velg **originalspillets katalog eller ZIP-fil**. Spillversjonen kan være den samme. Ikke bruk spill som er eksportert med dette verktøyet. Eksisterende oversettelser, navn, termer og stilguide beholdes. Du trenger verken opprette et nytt prosjekt eller oversette alt på nytt. Reparasjon og versjonsoppdatering bruker samme mekanismer for sikkerhetskopiering, arv og tilbakerulling ved feil.

## 13. Promptinnstillinger

Grensesnittspråket bestemmer hvilket promptsett som brukes. I arbeidsområdet kan du forhåndsvise maler på andre språk, kopiere dem til et utkast, importere og eksportere enkeltmaler og vise historikk per språk. Kontroller redigeringsspråk og prosjektomfang før du lagrer. Reglene for målspråk deles av alle grensesnittspråk. Språkbytte oversetter eller sletter ikke egendefinerte maler automatisk.

`[[target_language]]` settes inn med prosjektets målspråk, og `[[target_language_rules]]` settes inn med de egne reglene for det språket. Under kategorien «Språkregler» kan du søke, redigere, sammenligne eller gjenopprette reglene for et bestemt språk. Bytte av forhåndsvisningsspråk påvirker bare eksemplene og endrer ikke prosjektet.

Første gang en eldre egendefinert mal uten målvariabel brukes, pauser programmet og viser hva som mangler. Du kan redigere malen, velge en kopi av den innebygde malen bare for dette prosjektet, bekrefte videre bruk eller avbryte. Ved videre bruk beholdes den gamle teksten uendret, og manglende variabler settes ikke inn automatisk. Lagre valget og start handlingen på nytt. Endres malteksten eller kilden, kan du måtte bekrefte på nytt.

Planlagte oppgaver leser reglene fra prosjektet de tilhører. Hvis en mal ikke er bekreftet, sendes ingen modellforespørsel denne gangen. Se forrige status i oppgavesenteret, åpne prosjektet og start samme handling manuelt for å kontrollere malen.

- **Oppgavemaler** kan redigeres direkte. Begynn med faste instruksjoner og utdataformat, og legg referansemateriale og originaltekst til slutt.
- **Protokollmaler** krever at du først klikker «Lås opp avansert redigering». Hvis påkrevde variabler eller faste merker mangler, må du rette dem etter meldingene før du lagrer.
- **Skrivebeskyttede regler** omfatter innsendingsverktøyet for batchoversettelse, verktøy for grundig gjennomgang, beskyttelse av navnemerker og tilkoblingstest. Importerte maler kan ikke overskrive dem, og gjenoppretting av standardverdier endrer dem ikke.

Klikk «Forhåndsvis forespørsel» for å se meldinger og verktøy for syntetiske eksempler. Forhåndsvisningen skjer lokalt uten spilltekst og uten å sende forespørsler til modellen. Inndata og sammenhengende felles prefiks estimeres fra to eksempler. Se bruksstatistikk og leverandørens faktura for faktiske hurtigbuffertreff og kostnader. Oppfølgingsforespørsler utelater mellomliggende modellsvar.

Før lagring kan du sammenligne forskjeller mot innebygd, global eller prosjektets tekst. Eksportert JSON inneholder gjeldende utkast, så vær oppmerksom på egendefinert innhold. Importen kontrollerer mal-ID og versjon. Import og gjenoppretting fra historikk erstatter bare innholdet i redigeringsfeltet. Endringene gjelder først når du klikker «Lagre». For hver mal beholdes de 10 nyeste egendefinerte versjonene som ble erstattet eller tømt, separat for global overstyring og gjeldende prosjekt. Historikken lagres lokalt. Hvis et annet vindu har endret malen, eller prosjektet er byttet, må du eksportere utkastet før du oppdaterer.

- **Globalt (alle prosjekter)**: gjelder alle prosjekter.
- **Dette prosjektet**: gjelder bare gjeldende prosjekt og går foran globale innstillinger. Oppføringer som ikke overstyres, følger fortsatt de globale innstillingene.

### Faste merker

Endring av protokollen kan påvirke tolkning og hurtigbufring. Behold påkrevde variabler og faste merker før du lagrer.

- `[[x]]` **bare innsetting**: setter inn verdien av x uendret. Er verdien tom, settes en tom streng inn, og teksten rundt sendes som vanlig.
- `[[?x]]` angir et valgfritt avsnitt. Når verdien er tom, forsvinner hele avsnittet sammen med et tomt linjeskift.
- `#` kommentarlinje: fjernes automatisk før prompten sendes til AI.

Bruk vanlige linjeskift i malen. Merker påvirker ikke oppsettet. Klikk en plassholderknapp nedenfor for å sette merket inn ved markøren. Hvis du sletter en plassholder, settes det tilhørende innholdet ikke lenger inn. Følg kontrollmeldingene for utkastet.

## 14. Programlogger

Startside → Innstillinger → Programlogger

Under «Programlogger» kan du søke i logger innenfor oppbevaringsperioden og filtrere på nivå og modul. Klikk en hendelse i tidslinjen eller listen for å se detaljer. Slå på «Følg nyeste logger» for automatisk oppdatering.

Programlogger lagres per dag på denne maskinen. De beholdes i 30 dager som standard, og dette kan justeres under «Logginnstillinger».

Hvis du forkorter perioden, slettes utløpte programlogger permanent. Dette kan ikke angres.

Under «Logginnstillinger» kan du vise loggkatalogen, eksportere en diagnosepakke der sensitive opplysninger er fjernet, eller slå på detaljert logging midlertidig. Detaljert logging slås av automatisk når tjenesten starter på nytt. Denne bryteren påvirker ikke modellkallsoppføringene.

Tidslinjene for programlogger og forespørselslogger støtter zoom med rullehjul, panorering ved draing og rulling mens du holder Shift nede. Velg hendelser med piltastene, og klikk «Finn» for å gå til den valgte hendelsen.

## 15. Planlagte oppgaver

La oppgaver kjøre automatisk til et bestemt tidspunkt. Du kan for eksempel kjøre batchoversettelse når modelltjenesten har lav pris: sett opp før du legger deg, og se resultatet neste dag. Opprett en oppgave under «Startside → Arbeidsflyt → Planlagte oppgaver» i sidefeltet. Parameterne kan være de samme som ved direkte kjøring, inkludert oversettelsesomfang, navnehåndtering og eksportvalg. Angi også **målprosjektet**. Til fastsatt tid bygges ressurser for prosjektet og oppgaven kjøres uavhengig av hvilket prosjekt som er åpent i grensesnittet.

Når du endrer navn på et prosjekt, tar de planlagte oppgavene i bruk det nye prosjektnavnet og settes på pause. Du kan aktivere dem igjen etter at du har kontrollert dem. Sletter du prosjektet, blir tidsplanene ugyldige. Et nytt prosjekt med samme navn arver dem ikke.

- **Nedtelling**: angi forsinkelse i minutter, timer eller dager. Oppgaven kjøres én gang og deaktiveres deretter automatisk.
- **Bestemt tidspunkt**: utløses én gang til angitt tid, eller kan settes til **daglig gjentakelse**.
- **Tidsrom**: starter automatisk hver dag i tidsvinduet HH:MM–HH:MM, som kan krysse midnatt, for eksempel 23:00–05:00. **Når tidsvinduet slutter, avbrytes pågående oppgaver automatisk** etter at gjeldende batch er fullført. Velg én gang eller daglig gjentakelse.

- Passerte tidspunkter og tidsvinduer **tas ikke igjen**. De hoppes over hvis maskinen er slått av eller tjenesten ikke kjører.
- Utløste oppgaver vises i oppgavesenteret, der du følger fremdrift og behandler feil og bekreftelser. Oppgaver som krever manuell bekreftelse, for eksempel uttrekk av innebygd tekst, blir stående på «Venter på bekreftelse» i oppgavesenteret.
- Du kan planlegge 15 oppgavetyper. Automatisk søk etter innebygd tekst bruker bare lokale regler, uten å kalle opp modellen eller be om bekreftelse. Bare sikkerhetskopien av det opprinnelige spillet som allerede er knyttet til målprosjektet, blir kontrollert.
- Støttede oppgavetyper er batchoversettelse av dialog og UI, navneoversettelse og karakteranalyse hver for seg eller sammen, eksport av spill, uttrekk av innebygd tekst, gjenoppbygging av kilder til grensesnitttekst, bygging av historie- og relasjonsdiagrammer, eksport av prosjektpakker og nye forsøk på mislykkede oppføringer.

Planlagte oppgaver leser reglene fra prosjektet de tilhører. Hvis en mal ikke er bekreftet, sendes ingen modellforespørsel denne gangen. Se forrige status i oppgavesenteret, åpne prosjektet og start samme handling manuelt for å kontrollere malen.

## 16. MCP-tilkobling

![MCP-tilkobling](../screenshots/12-mcp.png)

Slå på funksjonen under «Innstillinger → MCP-tilkobling» i sidefeltet. Endepunktet har for eksempel dette formatet:

```
http://127.0.0.1:7861/mcp/
```

Miljøvariabelen `PORT` angir den foretrukne lokale porten (standard 7861). MCP bruker porten den lokale tjenesten faktisk lytter på. Hvis adressen endres, kopierer du den nye MCP-adressen med ett klikk fra innstillingene og oppdaterer den i eksterne klienter.

For en vanlig MCP-klient velger du Streamable HTTP som transport og angir den gjeldende adressen fra innstillingene som URL. Hvis et token er angitt, legger du til forespørselshodet `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Verktøyomfang

«Utvalgte» gir overordnede arbeidsflytverktøy som standard. «Fullt» lar deg også kalle verktøy som genereres fra API-et.

Koble klienten til på nytt og oppdater verktøylisten etter at du har byttet omfang.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Arbeidsflyt for langvarige oppgaver

1. Kall verktøyet `start_*`, som returnerer `{job_id}`.
2. Kall `wait_job(job_id)` for å vente. Standard er maksimalt 60 sekunder, og du kan vente videre.
3. Hvis resultatet er `waiting_input`, for eksempel bekreftelse av en eksisterende oversettelse eller gjennomgang av innebygd tekst, bygger du svaret etter `question.type`, kaller `answer_job` og fortsetter med `wait_job`.
4. `succeeded` → `result` → `path` / `download_url`

### Farlige handlinger og sikkerhet

- Sletting av prosjekter, overskrivende import og lignende krever uttrykkelig `confirm=true`. Ellers avviser verktøyet forespørselen og forklarer konsekvensen.
- MCP-endepunktet lytter bare på denne maskinen. Et valgfritt token kontrollerer bare `/mcp` og **beskytter ikke `/api`**. Webgrensesnittet og andre lokale prosesser kan fortsatt bruke API-et direkte, med samme tillitsnivå som når MCP er slått av.
- Når et token er angitt, får forespørsler uten riktig Bearer-token 401. Forespørsler med en Origin-header fra nettleseren avvises alltid, for å hindre ondsinnede nettsider i å få tilgang til lokal MCP.

## 17. Skrifter i programmet

Programmet har ingen innebygde skrifter. Legg til skrifter som støtter tegnene i oversettelsen og kan distribueres.

- Listen viser alle skriftene i programmet med navn, format, størrelse og plassering. Forhåndsvisningen av hver systemskrift bruker eksempeltekst på programmets gjeldende grensesnittspråk.
- **Legg til skrift**: velg `.ttf`-, `.otf`- eller `.ttc`-filer på datamaskinen. Du kan velge flere samtidig. Skriftene lagres i mappen `fonts` i datakatalogen.
- **Slett**: skrifter i datakatalogen kan slettes. Hvis de brukes som erstatningsskrift i prosjekter, vises prosjektene først og sletting krever bekreftelse. Skrifter i programkatalogen kan ikke slettes.
- Skrifter som nettleseren ikke kan vise direkte, inkludert `.ttc`, forsøkes vist som motorbilder. Det er ikke garantert at alle tegnformer vises. De kan fortsatt brukes som erstatning ved eksport.

Programmet må ha minst én skrift for å eksportere et spill. Hvis ingen finnes, avbrytes eksporten og du får beskjed.

## 18. Skriftkonfigurasjon

Prosjektets skriftkonfigurasjon og eksportforhåndsvisninger med en skriftfil viser både målspråket og grensesnittspråket, én gang hvis de er like. Hvis spillets originalspråk er kjent og skiller seg fra begge språkene, viser skriftinnstillingene for prosjektet også en tekstprøve på originalspråket. Forhåndsvisningen viser bare noen tegn. Se eksemplene og varslene om manglende tegn først. Etter eksport må du også kontrollere linjebryting, høyre-til-venstre-oppsett, bokstavsammenføyning, avkuttede menyer og bytte tilbake til originalen i spillet.

Her velger du hva hver spillskrift skal erstattes med ved eksport. Konfigurasjonen lagres i prosjektet, og endringene gjelder først etter ny eksport.

- **Standard erstatningsskrift**: erstatter hver oppdaget skrift ved eksport som standard.
- **Oppdagede skrifter** kommer fra tre steder: motorens innebygde skrifter, skriftfiler i spillkatalogen og skrifter i spillpakken. Hver rad viser originalskriftens forhåndsvisning, valg av erstatning og forhåndsvisning etter erstatning.
- Velg én av følgende metoder for hver skrift.
- **Bruk standardskriften**: erstattes med standardskriften som er valgt ovenfor.
- **Behold originalen**: beholder spillets originalskrift, egnet når den allerede inneholder de nødvendige tegnene.
- **Angi skrift**: erstattes med en annen skrift i programmet.
- Skriftreferanser i spillskript kan avvike fra filnavnene, for eksempel i bruk av store og små bokstaver eller med en innledende skråstrek. Erstatningen fungerer likevel riktig ved eksport.

Hvis ingen skriftfiler kan forhåndsvises, forklarer siden dette direkte. Skrifter som nettleseren ikke kan tolke direkte, inkludert `.ttc`, forsøkes vist som motorbilder uten garanti for alle tegnformer. Skriften kan fortsatt brukes til erstatning.

## 19. Bruksstatistikk

Startside → Innstillinger → Bruksstatistikk

Automatisk oppdatering beholder side, sortering og rulleposisjon. Rapporten viser hvilke priser som kan fastslås å mangle, og antall berørte forespørsler for hver.

Velg start- og sluttdato, og filtrer etter prosjekt, leverandør, modell, oppgave eller status. Vis trender per time, dag, måned eller år. Fargelegg etter modell, token-type eller prosjekt, hold pekeren over en verdi for å se forbruk, og klikk en søyle for å se perioden i detalj.

Tidslinjen i «Forespørselslogg» omfatter alle lagrede oppføringer som oppfyller filteret. Klikk tidslinjen eller en tabellrad for å se forespørsel, svar, forbruk og varighet i en dialog. Slå på «Følg nyeste» for automatisk oppdatering. Manuelt valg pauser følgingen.

Modellkall lagres i app.db på denne maskinen. De omtrent 500 nyeste forespørselsdetaljene kan inneholde spilltekst og oversettelser, så del dem med varsomhet. Tømming av detaljer sletter forespørsler og svar for alle prosjekter, men forbrukssammendraget beholdes.

Inndata deles i vanlig inndata, lesing fra hurtigbufferen og skriving til hurtigbufferen. Deler som ikke kan klassifiseres, vises som uspesifisert inndata, og målinger som ikke er rapportert, vises som ukjent.

Velg valuta under «Konfigurer priser», og angi pris per million Token for vanlig inndata, utdata, lesing fra hurtigbufferen og skriving til hurtigbufferen. La stå tomt for ukjent pris, eller angi null for gratis bruk. Ulike valutaer summeres hver for seg.

Når tidsbasert prising er slått på, kan du velge lokal tid for forespørselen eller en fast UTC-forskyvning. Perioder kan krysse midnatt, inkluderer startminuttet og ekskluderer sluttminuttet, og kan ikke overlappe. Perioder uten egne priser bruker standardpris. Hvis historiske oppføringer mangler tilstrekkelig tidspresisjon til å avgjøre riktig pris, beholdes den opprinnelige kostnaden.

Som standard prises bare forespørsler som sendes etter lagring. Når du merker «Overskriv historiske kostnader» og bekrefter, beregnes oppføringer som kan prises nøyaktig under gjeldende konfigurasjon, endepunkt og modell, på nytt etter de nye prisene. Oppføringer som ikke kan fastslås, beholder originalverdiene, og de opprinnelige prisoppføringene beholdes også.

Angi enhetspriser på nytt etter bytte av leverandør eller API-adresse.

**Startside → Innstillinger → Bruksstatistikk → Kvoter og budsjetter · Kun lokal tilgang**

- **Felles grense for samtidige forespørsler · RPM · TPM** Alle prosjekter deler grensene. RPM begrenser forespørsler per minutt og TPM tokener per minutt. 0 betyr ubegrenset.
- **Daglig kostnadsgrense** Et budsjettvarsel gir bare beskjed. Et strengt budsjett blokkerer forespørsler ved for lav saldo, manglende priser eller ubekreftet kostnadstak. Angi dagsgrensen etter valuta og UTC-forskyvning. Et strengt budsjett reserverer maksimal kostnad for fakturerbare inn- og utdata før hvert forsøk, også ved nye forsøk. Det blokkerer også forespørsler ved ukjent saldo eller udekket valuta.
- **Maksimal fakturerbar inndata per modell (Token)** Oppgi grensen per forespørsel som er bekreftet av leverandøren, inkludert meldinger, verktøy og hurtigbuffer.
- **Må kontrolleres → Bekreft kostnad** Bruk leverandørens faktura. Ikke oppgi 0 for ukjente kostnader. Utelat nøkler og meldingsinnhold. Hvis reservasjonen overskrides, bekreft kostnaden under «Avregnet» før du sender flere forespørsler.

> Etter oppgradering fra v0.5.16 kan du fortsatt se lagrede eldre forespørselsdetaljer, men de tas ikke med i forbrukssammendraget. Kontroller tidligere kostnader mot leverandørens faktura.

## 20. Preferanser

**Preferanser → LAN-tjeneste** · Av som standard. Koble til via HTTPS etter aktivering. Aktiver bare på klarerte nettverk. Innloggede brukere kan redigere prosjekter, kjøre oppgaver og bruke konfigurerte betalingsmodeller.

Som standard prøver den lokale tjenesten først port 7861 og LAN-tjenesten port 7862. Hvis den foretrukne porten er i bruk eller reservert av systemet, velger tjenesten automatisk en ledig port og viser både den foretrukne og den faktiske adressen. Innstillingene endres ikke. Neste gang tjenesten starter, prøver den den foretrukne porten først. Du finner den gjeldende HTTPS-adressen i innstillingene for LAN-tjenesten.

Hvis den gamle adressen ikke lenger fungerer etter at du har byttet nettverk, kontrollerer du den foreslåtte lokale IPv4-adressen til denne maskinen og klikker på «Bruk innstillinger». Hvis du lar passordfeltet stå tomt, beholdes det gjeldende passordet.

- Tillat LAN-tilgang → LAN IPv4 → Port (7862) → Passord (Minst 12 tegn) → Bruk innstillinger
- `https://192.168.1.10:7862` · Brukernavn `rt` · Kontroller SHA-256-fingeravtrykket til det selvsignerte sertifikatet før innlogging.
- Styres av miljøvariabler · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Minst 12 tegn)
- **Velg fil** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Bane → Les direkte uten opplasting. Velg hovedpakken og delene samlet.
  - LAN → HTTPS

Programspråket følger systemet som standard. Under «Preferanser» kan du velge språk for grensesnittet, promptene og nye analysebeskrivelser. Standard målspråk for nye prosjekter følger programspråket, men kan endres under «Preferanser» eller når du oppretter et prosjekt. Eksisterende prosjekter beholder sitt faste målspråk. Bytte av grensesnittspråk endrer ikke spilloversettelser, tidligere analyser eller pågående oppgaver. Neste gang en planlagt oppgave utløses, brukes gjeldende programspråk.

Preferanser lagres automatisk. Hvis lagringen mislykkes, kan du klikke «Prøv å lagre på nytt». Flytting av datakatalogen krever fortsatt egen bekreftelse. I Preferanser finner du informasjon om programmet og kan se etter oppdateringer.

Hvis du oppgraderer en eldre installasjon på et ikke-kinesisk system, kontrollerer du programspråket først. Eldre egendefinerte maler på forenklet kinesisk beholdes under forenklet kinesisk. For å fortsette å bruke dem bytter du tilbake til forenklet kinesisk, eller kopierer dem til et utkast på gjeldende språk i promptinnstillingene, kontrollerer dem og lagrer.

Etter oppgradering kan du velge «Behold opprinnelige innstillinger» eller «Åpne oppsettsveiviseren». Å beholde de opprinnelige innstillingene slår ikke på automatisk sikkerhetskopiering av originalspillet.

Endre antall dager logger beholdes under «Programlogger → Logginnstillinger».

## 21. Prosjektspråk

Kontroller målspråk og skrivelag første gang du åpner et eldre prosjekt. Bekreftelse av språk konverterer ikke oversettelsene. Forhåndsvis berørte oppføringer før du velger migrering, arkivering eller gjenoppretting.

Å rette gjenkjent kildespråk endrer ikke oversettelsesmålet. Versjonsoppdatering, reparasjon og import av prosjektpakker beholder prosjektets opprinnelige mål. Import mellom prosjekter krever samme målspråk, og forenklet og tradisjonell kinesisk kan ikke importeres direkte til hverandre. Hvis et eldre prosjekt har et oversettelseslag som ikke kan gjenkjennes, må du ta en sikkerhetskopi først og deretter kontrollere språket i eksisterende oversettelser i prosjektets språkpanel. Bekreftelse konverterer ikke oversettelsene.

### Modus for kildespråk

Automatisk gjenkjenning → Angi manuelt / Ukjent (forsiktig)

Ny gjenkjenning oppdaterer bare offline-resultatet og grunnlaget. Manuelt låste språk og manuelle overstyringer beholdes. Forhåndsvis konsekvensene før du endrer modus eller språk.

Innstillinger for enkeltlinjer går foran manuell overstyring per fil eller scene, som igjen går foran prosjektinnstillinger eller lokal automatisk gjenkjenning.

### Aktivt skrivelag

Det aktive laget skiller mellom store og små bokstaver. Eldre skrivebeskyttede lag kan gjennomgås og brukes til migrering. Du kan forhåndsvise arkivering av og gjenoppretting fra ikke-aktive lag.

- Bare uoversatte oppføringer legges til i det aktive laget. Eksisterende oversettelser og manuelle tilknytninger overskrives ikke. Oppføringer som bare finnes i kildelaget, og originalfiler i lag som ikke er mållag, beholdes skrivebeskyttet.
- Arkivering flytter bare bekreftede gamle rader i ikke-aktive lag ut av hovedtabellen og lagrer et fullstendig gjenopprettingsøyeblikksbilde. Det aktive laget skrives ikke om, og vanlig ny skanning utfører ikke arkivering.
- Gjenoppretting tilbakefører original ID, mal, oversettelse, manuell bekreftelse og tilknytningsreferanser nøyaktig slik de var i batchens øyeblikksbilde. Data som er lagt til senere, overskrives ikke.

## 22. Prosjektoversikt

Åpne oppgavesenteret fra sidepanelet på startsiden. I et prosjekt åpner du oppgavesenteret fra den øverste linjen. Sidepanelet i prosjektet har ingen slik knapp. Bytt tema på fanelinjen, og gå til Preferanser for å se versjonen og se etter oppdateringer.

Kontroll før oversettelse → Gjennomgang av navnetilknytninger / Gjennomgang av innebygd tekst

Kontroller navn, termer og stil først, og oversett deretter grensesnitt og dialog i batcher. Kontroller skrifter, variabler og merker før eksport. Pakk ut det ferdige spillet, og test menyer, lagrede spill og grener i praksis.

### Oppgavesenter

I et prosjekt har du en statuslinje og et uttrekkbart oppgavepanel. Bakgrunnsoppgaver fortsetter når du går tilbake til startsiden eller lukker en prosjektfane.

Hvis det kan bekreftes hvilket prosjekt en eldre oppgave tilhører, vises oppgaven i det prosjektet i skrivebeskyttet modus. Hvis det ikke kan bekreftes, kan du se oppføringen i oppgavesenteret på startsiden.

For målbare trinn vises behandlet og samlet mengde over den felles fremdriftslinjen, for eksempel `12/30` eller `80/200 MiB`.

Loggen under fremdriftslinjen viser tidspunkt for trinn, grupper og resultater. Appen avviser nye oppgaver og vanlige endringer som er i konflikt med en pågående oppgave. Mens modellen oversetter, kan du lagre oversettelser manuelt. Destruktive handlinger som å slette de berørte oversettelsene samlet er blokkert. Prøv igjen når den pågående oppgaven er avsluttet.

Når du lukker nettleseren, fortsetter oppgavene så lenge bakgrunnstjenesten kjører. Åpne grensesnittet igjen for å se fremdrift. Avslutning av tjenesten avbryter oppgavene.

Etter en feil eller et avbrudd kontrollerer du først den opprinnelige oppgaven i oppgavesenteret. Ved nye forsøk behandles bare ufullførte oppføringer i det opprinnelige omfanget. Hvis omfanget ikke kan bekreftes, går du tilbake til den opprinnelige siden og velger på nytt. Allerede sendte forespørsler kan fortsatt medføre kostnader.

### Bruksstatistikk

Modellkall lagres i app.db på denne maskinen. De omtrent 500 nyeste forespørselsdetaljene kan inneholde spilltekst og oversettelser, så del dem med varsomhet. Tømming av detaljer sletter forespørsler og svar for alle prosjekter, men forbrukssammendraget beholdes.

### Ofte stilte spørsmål

- **Prosjektlisten er tom etter oppgradering.** Kontroller datakatalogen og eksterne disker under «Banekonfigurasjon». Behold både gamle og nye kataloger, og kontroller hvor de gamle prosjektene ligger før du migrerer. Ikke overskriv originaldata med en tom katalog.
- **Oversettelser finnes, men det eksporterte spillet viser originalteksten.** Sammenlign det aktive laget med språkidentifikatoren i skriptet under «Prosjektspråk», og vær oppmerksom på store og små bokstaver. Kontroller deretter oppføringer uten plassering og advarsler om variabler og merker. Ta en sikkerhetskopi og forhåndsvis berørte oppføringer først for å unngå ny betaling for oversettelse.
- **En gammel oppgave har ingen knapp for nytt forsøk.** Hvis det opprinnelige omfanget mangler, prosjektinnholdet er endret eller ingenting gjenstår, kontrollerer du lagrede resultater først og går deretter tilbake til den opprinnelige siden for å velge oppføringer som fortsatt trenger oversettelse.
