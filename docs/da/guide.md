# Ren'Py-oversættelsesværktøj · Brugervejledning

[README](README.md) · [Udgivelser](https://github.com/yschdxm/renpy-translator/releases)

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

En ZIP kan indeholde mapper, en indlejret ZIP med spillet eller en APK med RPA-filer. Du kan også vælge separate RPA-filer sammen med hovedpakken. Hvis der findes flere spil eller platforme, skal du pakke den ydre ZIP ud og vælge én udgave.

Originalpakke med samme version til målplatformen (valgfri) · ZIP / APK / XAPK / APKS

**Eksport**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Eksperimentel)

Importér en spilmappe eller ZIP-fil til et lokalt projekt med Ren'Py-oversættelsesværktøjet, kontrollér oversættelserne, og eksportér en testbar kopi af spillet.

Importér kun spil, du har tillid til, og som du har tilladelse til at behandle. Modellanmodninger kan indeholde kildetekst, oversættelser og kontekst og kan medføre omkostninger. Prøveoversæt først en lille mængde tekst.

**Første brug** Vælg programsprog under «Præferencer», og test forbindelsen under «Modelkonfiguration». «?» ved sidetitlen åbner det tilhørende afsnit. Skærmbillederne viser kun, hvor betjeningen findes. Knapteksterne følger den aktuelle brugerflade.

Modelkonfiguration → Nyt projekt → Navne og karakterer → UI-strenge → Dialog → Skrifttypeindstillinger → Eksportér spil

**Andre sprog · Languages**

[简体中文](../使用说明.md) · [English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Modelkonfiguration

Startside → Indstillinger → Modelkonfiguration

![Modelkonfiguration](../screenshots/07-settings.png)

Vælg en udbyder eller et brugerdefineret kompatibelt endepunkt, indtast nøgle og model-ID, og kontrollér kontekstvinduet og den maksimale outputlængde. Test forbindelsen, og gem og aktivér konfigurationen.

Klik på «Hent modelliste» for at læse de modeller, den aktuelle konto kan bruge, og føje dem til rullelisten. Handlingen læser kun modelkataloget og sender ikke tekst til oversættelse. Platforme med mange modeller, som SiliconFlow og OpenRouter, kan hentes online og derefter vælges. Vælg «Brugerdefineret OpenAI-kompatibelt endepunkt» for manuelt at angive Base URL og model-ID og bevare kompatibiliteten med særlige gateways.

- **Kontekstvindue** Den samlede kontekstkapacitet, modeltjenesten faktisk tilbyder (1 K = 1.024 tokens, 1 M = 1.048.576 tokens). For lokale modeller angives den faktisk indlæste værdi.
- **Maksimal outputlængde** Det højeste antal outputtokens pr. anmodning, inklusive tænkning som udbyderen medregner i grænsen. Værdien styrer genereringsgrænsen og den dynamiske batchopdeling.
- Tænkning tæller med i den maksimale outputlængde, og alle oversættelses- og gennemgangsfunktioner bruger denne indstilling.

Under avancerede indstillinger kan du justere temperatur og tænketilstand. Eksplicit cachelagring er slået fra som standard og virker kun for visse kombinationer af tjenesteadresse og model. Cacheskrivning eller -lagring kan koste penge.

Kontrollér kapacitet og enhedspriser igen, når du skifter udbyder eller model. Kontekstvinduet for ældre modeller konverteres fra K til tokens. I ældre versioner betød 1000, at outputgrænsen ikke var angivet. Efter opgraderingen står feltet tomt og skal udfyldes efter den faktiske kapacitet. Nye konfigurationer kan udtrykkeligt angive 1000.

Den aktiverede konfiguration gælder for alle projekter. SDK og datamappe beskrives i kapitel 2, MCP-integration i kapitel 16 og forbrugsstatistik i kapitel 19.

## 2. Stiindstillinger

![Stiindstillinger](../screenshots/11-paths.png)

### Ren'Py SDK

Ved oprettelse, opdatering og eksport af projekter finder programmet det SDK, der præcist matcher spilmotorens version, og henter automatisk den manglende version. Hvis den præcise version ikke findes, bruges den nyeste i samme hovedversion, og det vises i opgaveloggen. SDK'et installeres altid under tools/ i datamappen.

### Datamappe

Her gemmes projekter, konfiguration, logfiler, eksportfiler osv. Før flytning skal du vente på, at opgaver er færdige, gemme en komplet kopi og vælge en tom mappe. Lad ikke tjenesten køre under flytningen. Ændring af en ekstern sikkerhedskopiplacering flytter ikke eksisterende sikkerhedskopier.

Før en programopgradering skal du eksportere projektpakker, afslutte baggrundstjenesten og kopiere hele datamappen. Gem også de eksterne spilsikkerhedskopier. Ved tilbagerulning åbnes kopien fra før opgraderingen med det gamle program, og oversættelser fra den nye version bevares separat.

> Behold en komplet sikkerhedskopi uden for både den gamle og den nye mappe, og reserver ekstra plads til hele datasættet. Programmet kopierer og kontrollerer filer først og rydder kun identiske gamle kopier, når skiftet er gennemført. Selve softwareopgraderingen kræver ingen manuel flytning.

## 3. Projektstyring

![Projektstyring](../screenshots/01-projects.png)

Gem ændringer, og luk projektets faner i alle vinduer, før du reparerer eller opdaterer projektet.

På startsiden kan du administrere projekter, konfigurere modeller og se forbrug og programlogfiler. Fra projektbiblioteket på startsiden kan du åbne flere projekter samtidig og arbejde med hvert projekt på sin egen fane.

Træk en projektfane ud af vinduet, eller tryk på `Ctrl+Shift+M` for at se to projekter side om side. Tryk på `Ctrl+Shift+Alt+M` for at flytte den aktive fane tilbage til hovedvinduet. Hvis det nye vindue ikke kan åbnes, forbliver den oprindelige fane åben. Fanen følger musemarkøren, mens du trækker den.

Projekter bruger som standard den globale model. Du kan vælge en anden konfiguration under »Oversættelsestilstand« i projektet. Hvis du sletter den, skal du vælge en ny, før du sender flere anmodninger.

Træk en projektfane til fanelinjen i et andet vindue for at flytte den dertil. Et ekstra vindue lukker automatisk, når du flytter eller lukker dets sidste fane. Lokale kladder gemmes automatisk. Vælg Gem for at anvende ændringerne i projektet. Vælg Kladde · Eksportér i projektbiblioteket for at hente lokale kladder, også dem du beholdt ved sletning. Ved adgang via LAN gemmes kladder kun i den aktuelle browsersession.

Projektpakker gemmer oversættelsesarbejdet, sikkerhedskopier af originalspillet bruges til reparation eller nye projekter, og eksporterede spil bruges til prøvekørsler. De tre kan ikke erstatte hinanden.

### Nyt projekt

![Nyt projekt](../screenshots/08-new-project.png)

Vælg ét af 41 mål, når du opretter et projekt. Standardmålet følger brugerfladesproget og kan også angives under Præferencer. Opret et nyt projekt ud fra originalspillet for at oversætte til et andet sprog.

Vælg originalspillets rodmappe, der indeholder undermappen `game/`, en ZIP-fil eller en sikkerhedskopi af originalspillet. Eksisterende projektpakker kan importeres i projektbiblioteket. Under oprettelsen udpakker programmet `.rpa` efter behov, kalder unrpyc for `.rpyc` uden kildekode og bruger Ren'Py SDK'et til at generere oversættelsesskabeloner og importere dem til SQLite. Windows-udgivelsen indeholder dekompileringskomponenterne.

Hvis der findes en eksisterende oversættelse, mens et projekt oprettes eller opdateres i baggrunden, vises en ny dialogboks til bekræftelse.

Ved oprettelse og opdatering genkender appen almindelige alternative navne for alle 41 målsprog. Både `chinese` og `schinese` betyder forenklet kinesisk. Ved én entydig måloversættelse kan du i »Eksisterende oversættelser fundet« vælge **Importér eksisterende oversættelser**, **Slet oversættelsen, og oversæt igen** eller **Annuller**.

Er der flere oversættelser, kan du se en forhåndsvisning, sætte flueben ved de ønskede og vælge **Importér valgte oversættelser**. Ved regionale varianter eller ukendte koder skal du først bekræfte, at oversættelsen skal bruges til det aktuelle målsprog. Vælg **Spring importen over**, hvis der ikke er et entydigt match. Mangler kommentarer med originalteksten, gendanner appen oversættelser af dialog, der matcher spillets skabeloner.

Sletning kræver, at mappen entydigt tilhører måloversættelsen. Kun denne oversættelse fjernes fra spilkopien, og skabelonerne oprettes igen. Det originale spil, andre sprogversioner og projektets manuelle oversættelser bevares. Der sendes ingen automatiske betalingspligtige forespørgsler.

At rette det registrerede kildesprog ændrer ikke oversættelsesmålsproget. Versionsopdatering, reparation og import af projektpakker beholder projektets oprindelige mål. Import mellem projekter er kun mulig for samme mål. Forenklet og traditionelt kinesisk kan ikke importeres direkte mellem hinanden. Hvis et ældre projekt har et ukendt oversættelseslag, skal du først tage en sikkerhedskopi og derefter kontrollere sproget for eksisterende oversættelser i panelet Projektsprog. Bekræftelsen konverterer ikke eksisterende oversættelser.

### Spilsikkerhedskopier

«Spilsikkerhedskopier» gemmer de oprindelige spilfiler før behandlingen. «Eksportér projektpakke» gemmer oversættelsesprojektet, og sikkerhedskopien af originalspillet følger ikke med i projektpakken.
Oprettelse og opdatering kan slå sikkerhedskopiering til eller fra hver for sig. Sikkerhedskopien er en ukomprimeret ZIP, der fylder cirka det samme som spillet. Overførsel af en ZIP kræver desuden midlertidig plads til udpakning.
Standardplaceringen er `backups/originals` i datamappen, men en ekstern mappe kan bruges. Ændring af placeringen flytter ikke eksisterende eksterne sikkerhedskopier.
Kun én kopi af hvert arkiv bevares. Hvis oprettelse eller opdatering ikke blev fuldført, findes de færdige sikkerhedskopier under «Ikke tilknyttet».

- For ældre projekter kan du klikke på «Tilføj sikkerhedskopi til projekt», vælge projektet og angive originalspillets mappe eller ZIP-fil i samme version.
- «Reparér projekt» vælger først den tilknyttede sikkerhedskopi og kontrollerer dens SHA-256 før brug. Du kan også «Oprette projekt fra sikkerhedskopi». Kontrol og udpakning af sikkerhedskopien viser den behandlede og samlede datamængde.
- Sletning af et projekt bevarer sikkerhedskopien af originalspillet. Som standard bevares de to nyeste historiske versioner, mens ældre markeres som «Historik, der kan ryddes». Kontrollér alle tilknyttede projekter, vælg sikkerhedskopierne, og bekræft sletningen før oprydning. Sletning af en sikkerhedskopi af originalspillet sletter ikke oversættelserne.
- Hvis sikkerhedskopiens kontrol mislykkes, kan du angive originalspillet igen. Hvis kilden indeholder symbolske links eller mappeforbindelser, skal du selv beholde originalen og slå sikkerhedskopiering fra for denne kørsel.

### Projektstyring

Baggrundsopgaver fortsætter, når du går tilbage til startsiden eller lukker en projektfane. Gem ændringerne, og luk projektets fane, før du opdaterer, omdøber eller sletter projektet.

| Knap | Beskrivelse |
|---|---|
| Åbn | Åbner projektet på sin egen fane eller skifter til fanen, hvis den allerede er åben |
| Omdøb | Ret projektnavnet uden at ændre målsproget |
| Opdatér version | Opdatér projektet på stedet, når der udkommer en ny spilversion (se kapitel 12) |
| Reparér projekt | Opdatér et ældre projekt ud fra originalspillet efter en programopgradering, mens eksisterende oversættelsesdata bevares |
| Eksportér | Eksportér en projektpakke til sikkerhedskopi eller flytning; brug «Importér projekt» på en anden computer |
| Slet | Slet projektdata (originalspillet påvirkes ikke) |

## 4. Navne og karakterer

![Navne og karakterer](../screenshots/02-names.png)

Navneoversættelse og karakteranalyse bruger projekttermer fra dialog og UI-strenge. Kun den indbyggede reference for UI-strenge udelades.

Navne og karakteranalyser kan udfyldes gradvist. Oversættelsen kan begynde, før alle karakterer er klar. Det anbefales at fastlægge hovedkarakterernes oversatte navne først for at undgå uoverensstemmelser.

- **Behandl karakterer i batcher** Afkryds karaktererne, klik på «Oversæt valgte (antal)» øverst, og vælg Oversæt og analysér, Oversæt kun navne eller Kun analyse. Afkrydsningsfeltet i overskriften påvirker kun denne side; menuen ved siden af kan «Vælge alle filterresultater». Karakterer uden visningsnavn kan ikke vælges. Valg bevares ved sideskift, mens ændring af søgning eller filtre rydder dem. «Ryd valg» eller Esc gendanner den fulde menu. Batchhandlinger udfylder kun manglende oplysninger; udfyldte oversatte navne, indstillingen «Bevar oprindeligt navn» og eksisterende profiler bevares.

- **Ryd oversættelsen** Rydder de valgte karakterers oversatte navne, også manuelle oversættelser. Indstillingen for at bevare originalsprogets navn, analysen og eksisterende dialogoversættelser ændres ikke.
- **Ryd analysen** Rydder de valgte karakterers analyseprofiler. Oversatte navne og eksisterende dialogoversættelser ændres ikke.

Vælg alle medlemmer af en navnegruppe, før du rydder oversættelsen.

**Mulig note**　Filtrér gemte navne for at finde forklaringer på variabler. Nye markerede navne gemmes ikke, og der prøves ikke igen automatisk.

**Oversættelsestjek**　Under »Navne og karakterer«, »UI-strenge« og »Dialog« kontrolleres kun oversatte poster. »Oversigt« viser, hvor mange poster der kræver handling. Ret og gem oversættelsen, eller ignorer advarsler og oplysninger. Fejl kan ikke ignoreres. Ændringer i originalen eller oversættelsen udløser en ny kontrol. Vælg posterne, og bekræft »Oversæt igen med AI«. Der oprettes kun et udkast. Det kan koste penge. Før eksport udføres et sidste sikkerhedstjek.

### Bevar oprindeligt navn

Bevar de udfyldte oversatte navne. Tilknyttede dialoger og strenge følger kontakten. I ældre projekter kan tilknytningerne bekræftes under «Gennemgang af navnetilknytninger».

Nyoversatte dialoger og UI-strenge tilknyttes navne, der entydigt kan identificeres. Hvis et oversat navn ændres, eller kontakten skiftes, opdateres den tilknyttede tekst. Hvis et navn manuelt ændres til et kælenavn et bestemt sted, kan den lokale skrivemåde bevares. Et allerede eksporteret spil skal eksporteres igen, før ændringen vises.

Oversat navn er identisk med originalnavnet → Konvertér ældre indstillinger for «Bevar oprindeligt navn»

Efter filtrering afkrydses kun de karakterer, der skal konverteres; manuelt indtastede identiske værdier, som skal bevares, udelades. Når du bekræfter, ryddes disse værdier, «Bevar oprindeligt navn» slås til, og eksisterende oversættelser i hele projektet tilknyttes.

### Gennemgang af navnetilknytninger

Som standard frasorterer appen almindelige ord med små bogstaver som `you` og `woman`, før den tjekker for ens navne. For skriftsystemer uden store og små bogstaver bruger den sprogets tiltaleformer og ordgrænser.

Som standard kræver en generisk betegnelse, der kun findes i oversættelsen, ingen gennemgang af linjen. Appen bruger også den efterfølgende tekst til at genkende stedord først i en sætning. Hvis betegnelsen er en figurs navn, kan du markere den som et egennavn.

Nogle beskrivelser, erhverv og mediebetegnelser, der kun findes i oversættelsen, grupperes efter figur. Se eksemplerne, og bekræft automatisk tilstand for at gennemgå hver linje. Filtrér ventende linjer efter figur. En entydig oversættelse kan give et linkforslag ved almindelige ord eller forskelle i artiklens store og små bogstaver. Tjek forslaget før bekræftelse. Kendte navne, der kun findes i oversættelsen, fremhæves med orange til gennemgang.

Når appen leder efter mulige nye navne, frasorterer den almindelige funktionsord, råb skrevet udelukkende med store bogstaver og generelle betegnelser. På tysk og i skriftsystemer uden skelnen mellem store og små bogstaver bruger den ikke store bogstaver som tegn på et navn. Under «Karakterer og tiltaleformer» skelner appen ud fra kildesproget mellem erhvervsbetegnelser og andre tiltaleformer eller generelle betegnelser. Pronominer og gruppebetegnelser tæller ikke som erhvervsbetegnelser.

Fra Projektoversigt kan du gå direkte til poster, der kræver vurdering. Hvis flere karakterer får navn fra samme variabel, kan du under «Karakterer og tiltaleformer» vælge, hvis oversatte navn der skal bruges i brødteksten. Karaktererne forbliver adskilte.

1. Under **Kan tilknyttes direkte** vælges en linje til venstre; til højre sammenlignes kildetekst, aktuel oversættelse og tilknytningens effekt. Når en linje bekræftes, flyttes markøren automatisk til den næste.
2. Under **Kræver vurdering** vises årsag og kontekst. Hvis navnet faktisk henviser til en karakter, klikkes på **Tilknyt manuelt**; vælg karakteren, og indtast navnet præcist som i linjen. Forekomstnummer er kun nødvendigt, når samme udsnit optræder flere gange. Lagring erstatter alle tilknytninger i linjen. Almindelige ord eller kælenavne, som ikke skal tilknyttes, kan markeres med **Ignorér denne linje**.
3. **Foreslået til udelukkelse** samler poster, som AI med høj sikkerhed vurderer som almindelige ord, stedord eller udeladelser. Vælg posterne, og klik på **Ignorér valgte**. **Konflikter** samler mulige fejloversættelser eller ugyldige tilknytninger, som skal kontrolleres før beslutning.
4. **Andre spor** indeholder tekst uden match mod kendte karakterer. Under **Behandlet** kan tilknyttede og ignorerede linjer kontrolleres; Fjern tilknytning, og ignorér gendanner den gemte oversættelse.

Vælg poster på tværs af sider under «Behandlet», og klik på «Fortryd valgte» for at fjerne tilknytninger og gendanne gemte oversættelser uden at ændre karakterlistens oversatte navne.

Filtrer efter **Ignoreret** under **Behandlet**, vælg linjerne, og klik på **Fortryd ignorering**. Hvis den tidligere tilknytning stadig er gyldig, og teksten ikke er ændret, gendannes den. Hvis en ældre version ikke gemte tilknytninger, karakteren er ugyldig, eller teksten er ændret, bevares den aktuelle tekst og navnene sammenholdes igen.

Rækkevalg bevares på tværs af sider. Afkrydsningsfeltet i overskriften påvirker kun denne side. «Vælg alle filterresultater» ved siden af dækker alle sider. Før en AI-gennemgang startes, kontrolleres antallet af poster, håndteringen af eksisterende resultater og tokenbudgettet under avancerede valg. Navnegennemgang kan kun generere forslag eller automatisk anvende kvalificerede resultater. Når en batch fortrydes, bevares senere ændringer.

- Kun forslag
- Balanceret (anbefales) · Resultater med høj sikkerhed anvendes automatisk; resten bevares som forslag eller afventer manuel bekræftelse.
- Automatisk anvendelse · Anvend så meget som muligt automatisk inden for sikkerhedsgrænserne; batcher kan stadig fortrydes.

Hvis en opgave mislykkes eller afbrydes, kontrolleres den oprindelige opgave først i Opgavecenteret. Når den kan prøves igen, behandles kun uafsluttede poster inden for det oprindelige omfang. Hvis omfanget ikke kan bekræftes, skal posterne vælges igen på den oprindelige side. Allerede sendte anmodninger kan stadig faktureres.

## 5. UI-strenge

![UI-strenge](../screenshots/03-strings.png)

Start oversættelse → Oversæt alle uoversatte / Oversæt filtrerede resultater / Oversæt denne side

- Klik på en oversættelse i tabellen for at åbne redigeringsfeltet til flere linjer; kildeteksten vises samtidig. Enter giver linjeskift, og Gem eller Ctrl/⌘+Enter gemmer. Hvis lagring mislykkes, bevares kladden; Annuller forkaster denne redigering.
- **Oversæt eller ryd valgte** Valg i rækkestarten bevares på tværs af sider. Afkrydsningsfeltet i overskriften påvirker kun denne side; «Vælg alle filterresultater» ved siden af omfatter alle sider. Klik på «Oversæt valgte» og bekræft for kun at oversætte uoversatte poster i udvalget; eksisterende oversættelser bevares. Ved ny oversættelse kontrolleres valget først, hvorefter «Ryd valgte oversættelser» klikkes og bekræftes.
- **Find og erstat i oversættelser**: bogstavelig erstatning med skelnen mellem store og små bogstaver på tværs af alle sider i de filtrerede resultater. Forhåndsvis først antallet af match, forekomster og før/efter for de første 30 poster, og bekræft derefter. Kildeteksten ændres ikke. Hvis berørte oversættelser ændres efter forhåndsvisningen, kræves en ny forhåndsvisning. Erstatninger kan ramme variabler/markører i oversættelser, så kontrollér forhåndsvisningen.
- «Oversæt med AI» i hver række oversætter posten igen; «Kontekst» viser dens placering i kildekoden.

### Gennemgang af indlejret tekst

Når du opretter et projekt, viser opgaven status for scanning af indlejret tekst og tilknytning af navne. Begge trin udføres lokalt uden modelkald, før opgaven afsluttes. Når projektets version opdateres, scanner programmet automatisk indlejret tekst i baggrunden med lokale regler uden at kalde en model. Følg status under Projektoversigt, eller åbn **Gennemgang af indlejret tekst** fra siden Strenge. For ældre projekter og projekter med manuelt ændret kildekode kan du klikke på **Scan igen**.

Når du har scannet et ældre projekt igen, kan du gennemgå faste tekster, der sendes til brugerfladen via flere scripts, f.eks. sms-tekster, svarmuligheder og listeoverskrifter. Tjek, at teksten vises på skærmen, før du anvender udtrækket. Disse faste værdier gemmes kun i oversættelsestabellen. Lad mål for hop, ressourcenavne og værdier, som spillets logik bruger, stå uændret. Tekst i billeder scannes ikke.

1. Vælg tekst til venstre; til højre vises automatisk vurderingsgrundlag, kildekodekontekst og anvendelse. Filtrer efter tekst, fil og type.
2. **Foreslået til udtræk** kan føjes til på tværs af sider efter filtrene. **Kræver vurdering** understøtter manuel behandling eller indledende AI-gennemgang efter behov. Tekst, der kun bruges til ressourcer eller logik og vurderes at skulle springes over, samles under **Foreslået til at springe over**. **Risici** kan omfatte både visnings- og logikbrug; kontrollér kildekoden. Efter afkrydsning kan poster springes over eller føjes til afventende på tværs af sider; risikoposter giver en ekstra advarsel.
3. **Føj til afventende ændringer** og **Spring over** gemmes automatisk. Gå til listen **Afventende ændringer** for at kontrollere eller fjerne kandidater. **Anvend udtræk** behandler alle afventende poster uden hensyn til filtre. Når opgaven lykkes, vises de nye poster på siden Strenge.
4. Under **Behandlet** kan du filtrere efter Udtrukket eller Sprunget over, afkrydse poster og klikke på **Fortryd valgte**. Blandede valg og handlinger på tværs af sider understøttes. Fortryd udtræk genopbygger oversættelsestabellen og bevarer eksisterende strenge og oversættelser. Samme tekst kan stadig være aktiv andre steder.

Match i oversættelsestabellen lader scripts være uændrede. Oversættelsesmarkører i kildekoden og dynamiske tekstskabeloner omskrives kun i eksportkopien. AI-gennemgang sender kandidater og relateret kildekode og bekræfter omfanget før brug.

## 6. Dialog

![Dialog](../screenshots/04-dialogue.png)

Vælg under «Start oversættelse» denne side, filtrerede resultater, alle uoversatte poster eller en bestemt karakter. Efter afkrydsning udfylder «Oversæt valgte» kun de valgte uoversatte poster. Klik på en oversættelse for manuel redigering; Ctrl/⌘+Enter gemmer.

Navne og karakteranalyser kan udfyldes gradvist. Oversættelsen kan begynde, før alle karakterer er klar. Fastlæg hovedkarakterernes oversatte navne først for at undgå uoverensstemmelser.

### Oversættelsestilstand

- Dyb · Fuld effekt: karaktertræk + termudtræk + stilguide + kontekst (kvalitet først)
- Letvægt · Ordliste + navneliste + kun oversættelsesforslag
- Kun batch · Behandler kun den aktuelle batch uden at indsætte ekstra referencer.

### Stilguide

Åbn stilguiden under «Mere», og skriv kravene selv eller lad AI generere dem ud fra et udsnit af dialogen. Når stilguiden er gemt, skal kontakten for stilguiden under «Finjustering» være slået til, for at den sendes med anmodninger.

### Finjustering

- **Antal referencelinjer** kan indstilles fra 0 til 200. Ved 0 medtages ingen referencelinjer. Enkeltlinjeoversættelse medtager højst det angivne antal linjer før og efter; batcher medtager kun konteksten før batchens første post. Der bruges færre linjer, hvis pladsen er begrænset.
- **Linjer pr. batch** tilpasses automatisk efter kontekstvindue, outputgrænse og tekstens faktiske længde.

- **Kontekst**: Se linjens scriptetiket og den omgivende dialog for at vurdere tonen.

«Stop efter denne batch» venter på allerede sendte anmodninger og gemmer resultaterne, uden at starte nye batcher eller nye forsøg. «Afbryd nu» afbryder anmodningerne, men udbyderen kan stadig fakturere.

Hvis en opgave mislykkes eller afbrydes, kontrolleres den oprindelige opgave først i Opgavecenteret. Når den kan prøves igen, behandles kun uafsluttede poster inden for det oprindelige omfang. Hvis omfanget ikke kan bekræftes, skal posterne vælges igen på den oprindelige side. Allerede sendte anmodninger kan stadig faktureres.

Hvis svarstrømmen afbrydes under batchoversættelse af dialog eller brugerfladetekst, prøver appen automatisk igen. Der er højst 3 forsøg i alt pr. anmodning, og du kan blive opkrævet betaling flere gange. Opgaven stopper, hvis ventetiden på første svar eller flere data udløber.

## 7. Ordliste

![Ordliste](../screenshots/05-glossary.png)

Når ordlisten er aktiveret, kan relevante termer bruges som reference i senere oversættelser. Ændring af en term omskriver ikke eksisterende oversættelser.

- **Tilføj**　Kildetekst (påkrævet) · Oversættelse · Tekstkilde (Dialog / UI-strenge / Ikke angivet)
- **Tilføjelsesmetode**　AI / Manuel / Importér / Navnegennemgang
- **Søg**: omtrentlig søgning i kildetekst/oversættelse; klik på kolonneoverskrifterne «Kildetekst», «Oversættelse», «Tilføjelsesmetode» eller «Oprettet» for at sortere
- **Klik på en oversættelse for at redigere**: ret en term, AI har oversat forkert, direkte; ændringen gælder straks for senere oversættelser
- **Slet**: kræver bekræftelse

Valg i rækkestarten bevares på tværs af sider. Afkrydsningsfeltet i overskriften påvirker kun denne side; «Vælg alle filterresultater» ved siden af omfatter alle sider.

- **Ryd valgte oversættelser**　Kun de valgte oversættelser ryddes. Originaltekst, tekstkilde og tilføjelsesmetode bevares.
- **Slet valgte poster** Sletter de valgte poster og deres oversættelser permanent. Handlingen kan ikke fortrydes.

## 8. Eksport / import

Værktøjslinjerne på Dialogoversættelse, Strengoversættelse, Navneoversættelse og Ordliste har alle knapperne **Eksportér** og **Importér**. Siderne Dialog, Strenge og Navne har desuden **Importér fra et andet projekt** (se nedenfor).

**Eksportér**: Vælg eksportindhold (alle kombinationer af de fire kategorier; den aktuelle sides kategori er forvalgt), format og kolonner. Filen gemmes i `exports/<projektnavn>/`, og dialogen giver mulighed for at hente den eller åbne dens mappe:

- **Excel (.xlsx)**: Ét regneark pr. kategori med fede overskrifter og første række frosset
- **Word (.docx)**: Én sektion og én tabel pr. kategori
- **Word til oversættelse (.docx)**: Kun kildetekst, én post pr. linje og intet andet; send til oversætteren og importér bagefter (se nedenfor)
- **Tekst (.txt)**: Struktureret klartekst opdelt i sektioner; kan åbnes direkte i Windows Notesblok
- **JSON (.json)**: Strukturerede data til behandling i andre programmer eller til genimport

På siderne Dialog og Strenge kan du også vælge «Kun de aktuelle filterresultater» og eksportere efter de aktuelle filtre, karakteren og søgeordene.

**Importér**: Når en fil er valgt, skrives den direkte tilbage, og antallet pr. kategori vises, også ikke-matchede poster:

- **JSON** (det format, dette værktøj eksporterer): Poster matches efter kildetekst uafhængigt af rækkefølgen. Alle poster med identisk kildetekst opdateres, og termer, der mangler i ordlisten, tilføjes automatisk
- **Word til oversættelse**: Oversætteren erstatter hver kildelinje med sin oversættelse; ved import tilknyttes linjerne til databaseposterne i rækkefølge. **Den indholdstype og det omfang, der vælges ved import, skal svare fuldstændigt til eksporten.** Afvigende linjeantal giver en fejl; linjer identiske med kilden behandles som uoversatte og springes over. ⚠️ Forkert type eller omfang kan flytte oversættelser forkert. Kontrollér før import.

**Importér fra et andet projekt** (siderne Dialog, Strenge og Navne): Spil i samme serie og genindspilninger deler ofte lange tekstafsnit, så oversættelser fra et andet projekt kan genbruges direkte. Forløbet har tre trin: vælg kildeprojekt og indholdstype → forhåndsvis grupperne → bekræft importen:

- **Klar til import**: Poster i det aktuelle projekt, der endnu ikke er oversat; valgt som standard
- **Konflikter**: Forskellige oversættelser sammenlignes post for post (kildetekst / aktuel oversættelse / kildeprojektets oversættelse). Vælg «Brug kildeversion» eller «Bevar nuværende», og brug batchknapperne
- **Mulige match**: Kildeteksten ligner, men afviger betydeligt ud over variabelnavne/markører. Lighedsgraden vises, og **alt skal bekræftes manuelt**; som standard importeres intet
- Poster med identisk oversættelse springes automatisk over. Import sker i to trin: Hvis projektdataene ændres efter forhåndsvisningen, skal der forhåndsvises og bekræftes igen.

## 9. Forgreningsgraf for handlingen

![Forgreningsgraf for handlingen](../screenshots/09-story-graph.png)

> ⚠️ **Eksperimentel funktion, ikke fuldt kontrolleret, nøjagtigheden kan ikke garanteres**: Handlingskortet opbygges ud fra statisk scriptanalyse + AI-resuméer. Dynamiske spring i komplekse spil (hændelsesbeholdere, proceduremæssig navigation osv.) kan kun genskabes statisk, og **resultatet kan afvige fra spillets faktiske handling** (manglende forgreninger, forkerte scener, fejlvurderede slutninger osv.). Siden er kun til reference under oversættelsen og må ikke bruges som dokumentation for handlingen.

Programmet analyserer spilscripts statisk og organiserer handlingen efter scener. Hver scene er et kort med AI-resumétitel, sceneminiature, tilstedeværende karakterer og farvekodning for oversættelsesstatus: grøn = fuldt oversat / gul = delvist / grå = ikke oversat. Linjerne mellem kort viser handlingsspring.

- **Byg forgreningsgraf**: Statisk analyse + AI-resumé pr. scene + miniaturegenerering. Første opbygning varer længere. **Genopbyg** laver en fuld genopbygning med ny AI-analyse; **inkrementel opdatering** tilføjer kun nyt indhold uden at køre AI igen.
- **Udvid trinvis**: Klik på `+` til højre på et kort for at udvide senere forgreninger. **Søg** i titler, resuméer og etiketter og udvid automatisk den korteste vej ved match. Efter valg under **Hop til slutningen** centrerer og udvider grafen stien.
- **Filtrér efter fil** (kun filtrering). Kontakten **Uafklarede spring** styrer, om dynamiske springforbindelser, som den statiske analyse ikke kan fastslå, vises.
- **Skift miniature**: Hver scene har flere kandidatbilleder, som kan vælges manuelt på kortet.

**Enginegengivelse (eksperimentel)**: Kontakten øverst på siden deles med relationsgrafen. En ændring på én side virker begge steder.

> ⚠️ **Enginegengivelse kører spilkode**. Aktivér den kun for betroede spil. Spil med dybt tilpasset initialisering kan fejle eller vise et ufuldstændigt billede. Fejl vises med en **tydelig fejlmeddelelse** uden stille tilbagefald. Når kontakten slås fra, bruges Pillow-sammensætning igen, og de øvrige funktioner påvirkes ikke.

## 10. Relationsgraf for karakterer

![Relationsgraf for karakterer](../screenshots/10-relations.png)

> ⚠️ **Eksperimentel funktion, ikke fuldt kontrolleret, nøjagtigheden kan ikke garanteres**: Relationer udledes af AI ud fra dialogen og **kan afvige fra de faktiske karakterrelationer i spillet** (oversete tilfælde, falske positive, skævheder osv.). De er kun til orientering.

- **Generér relationsgraf med AI**: AI gennemlæser dialogen og udleder relationer mellem karaktererne med farver efter kategoriforklaringen. Filtrering efter **fraktion** og kontakten for **fælles optræden** understøttes.
- **Generér igen med AI** erstatter det tidligere automatiske resultat; **manuelt tilføjede relationer bevares**.
- **Tilføj relation** udfylder manuelt. Klik på et karakterportræt for at åbne karakterkortet med figur, antal linjer og relationsliste. Portrætminiaturen kan skiftes manuelt blandt kandidaterne.
- Kontakten **Enginegengivelse (eksperimentel)** deles med handlingsgrafen. Når den er slået til, gengiver enginesandkassen figurerne. Aktivér den kun for betroede spil; hvis den fejler, kan kontakten slås fra.

## 11. Eksportér spil

Når standardnavnet for et tomt felt genkendes, oversættes kun det. Navne, som spilleren selv skriver, bevares. Oversæt standardnavnet, og eksportér igen. I ældre gemte spil uden oplysninger om valget kan et indtastet navn, der er identisk med standardnavnet, også blive vist oversat.

- **ZIP med original struktur**　Ved vellykket eksport erstattes filen med samme navn.
- **Pakker pr. platform**　Vælg mindst én platform (PC / macOS / Android). Pakker gemmes pr. kørsel og platform.
- **Kontrol før eksport → Eksportoversigt**　Automatisk rettelse kan ændre oversættelser og medføre modelomkostninger.

Ved eksport til Android indgår downloads i den samlede status. Mængden af overførte data vises over statuslinjen. Hvis den samlede størrelse er ukendt, vises kun den målte mængde hentede data uden procenttal. Ved kopiering, pakning og kontrol af APK-ressourcer vises den behandlede datamængde over den samme statuslinje. Ved signering og kontrol af signaturen vises den forløbne tid i sekunder.

Pak hele Android-ZIP-filen ud, og installer APK-filen som beskrevet i README.txt. Vælg mappen eller alle .rtdata-filerne på én gang ved første start. Installationsvejledningen og beskeder om delfiler i appen vises på projektets målsprog. Systemets filvælger bruger enhedens sprog.

![Eksportér spil](../screenshots/06-export.png)

**Løs navnekonflikter** · Afkrydset → Oversæt igen med AI → Bekræft → Gem

Opretter kun et udkast. Det kan koste penge.

Ret ødelagte variabler eller markører post for post; ellers bevarer disse poster originalteksten ved eksport. Hvis en oversættelse er i konflikt med en term eller et karakternavn med samme navn, bruges postens oversættelse.

Oversættelsestjek → Navne / Strenge / Dialog → Revidér oversættelse → Gem

Kilde: `%dHP` · Fejl `HP` · Revidér oversættelse `%d HP`

### Metode til sprogskift

- **Standardmålsprog** Starter spillet på det valgte sprog uden at tilføje en knap.
- **Flydende knap**: Øverst til venstre i hovedmenuen og indstillingsskærmen vises trækbare knapper for originalsprog og målsprog uden at ændre spillets egen brugerflade. Placeringen huskes efter træk.
- **Indlejret knap**: Føjer knappen til spillets egen indstillingsskærm. Valget er ikke tilgængeligt, hvis der ikke findes et sted at indsætte den.
- Hvis spillet allerede har en indbygget sprogskifter, er standardmålsprog og flydende knap ikke tilgængelige. Kontrollér, om den oprindelige menu kan skifte til den nye oversættelse.

Projekter med macOS-kilde kan afkrydse **Medtag macOS-appindpakning** (valgt som standard). Den eksporterede pakke indeholder en `.app`, der kan køres med dobbeltklik efter udpakning. Uden afkrydsning indeholder den som pc-versionen kun spilprojektet.

### Start eksport

1. Udfyld dialog- og strengoversættelser
2. Skriv karakternavne til `translate python`-tilsidesættelsesblokken
3. Tilføj skrifttypetilknytninger til oversættelsen under «Skrifttypeindstillinger»
4. Tilføj en sprogskifteindgang efter den valgte metode

Ved eksport kontrolleres kompileringsfejl. Automatisk reparation kan kalde modellen, omskrive oversættelser eller springe problematisk indlejret tekst over. Hvis den stadig mislykkes, kontrolleres det berørte script ud fra opgaveloggen.

`.rpy`-filer fra dekompilering fjernes automatisk. Eksportpakken kører spillets oprindelige scriptbytekode, og spilmotoren kompilerer oversættelsesfilerne ved første start. Projekter oprettet med ældre versioner mangler denne sikkerhedskopi, så eksporten indeholder bytekode, som SDK'et har rekompileret. Det vises på eksportsiden og i opgaveloggen.

**ZIP med original struktur**　Den færdige ZIP ligger i `exports/<projektnavn>/<projektnavn>-translated.zip`. Pak den ud for at køre spillet; «Åbn eksportmappe» på siden fører direkte dertil.

Kontrollér først eksemplerne for målsproget og advarslerne om manglende glyffer. Forhåndsvisningen dækker kun et udsnit af tegnene. Efter eksport skal du kontrollere linjeskift, højre-til-venstre-layout, bogstavsammenføjning, afskæring i menuer og skift tilbage til originalsproget i spillet.

## 12. Opdatér version / reparér projekt

### Opdatér version

Gem ændringerne, luk projektfanen, og find projektet i projektbiblioteket på startsiden.

Vælg den nye spilversion (mappe eller ZIP). Eksisterende oversættelser, karakternavne, termer og stilguiden bevares. Kildetekst, der svarer til en tidligere post, arver automatisk oversættelsen; kun nye eller ændrede tekster skal oversættes. Der tages automatisk sikkerhedskopi før opdateringen, så den kan rulles tilbage.

Du kan opdatere med en udgave af samme spil til en anden platform. Tjek projektpakken, før du deler den, da den gemmer fjernede kildetekster og oversættelser. Oversættelsen gendannes kun automatisk, hvis originalen vender tilbage til samme scriptenhed og sproglag, og der er præcis ét match.

Projektstyring → Opdateringsrapport

### Opgradering og tilbagerulning

Før en programopgradering eksporteres projektpakker, baggrundstjenesten afsluttes, og hele datamappen kopieres. Gem også eksterne spilsikkerhedskopier. Ved tilbagerulning åbnes kopien fra før opgraderingen med det gamle program, og oversættelser fra den nye version bevares separat.

Installationsprogrammet giver mulighed for at vælge sprog. Første gang følges Windows' visningssprog, og engelsk bruges, hvis det ikke matcher. Opgradering beholder som standard det seneste valg, og afinstallation bruger installationssproget. Windows-afinstallation bevarer som standard dataene. Ved interaktiv afinstallation kan sletning af programdata i den viste mappe bekræftes, herunder projekter og lokale sikkerhedskopier. Stille afinstallation bevarer altid dataene.

**Windows · v0.1.0–v0.5.16** Windows-afinstallationsprogrammet sletter hele installationsmappen. Opbevar data og sikkerhedskopier uden for denne mappe.

Efter opgraderingen kontrolleres først den faktiske datamappe under «Stiindstillinger» og derefter oversættelser, antal karakterer og modelkapacitet. Hvis karakterer mangler, eller oversættelseslags-id'er kun adskiller sig i bogstavstørrelse, bevares både den gamle database og kopien efter opgraderingen, og skrivning i batcher sættes på pause.

Ved første åbning af et ældre projekt kontrolleres målsprog og skrivelag. Bekræftelse af sproget konverterer ikke oversættelser. Forhåndsvis de berørte poster, før du beslutter, om de skal migreres, arkiveres eller gendannes.

### Reparér projekt

Databasestrukturen migrerer automatisk, når projektet åbnes, og originalspillet er ikke nødvendigt. Almindelige programopdateringer kræver ingen projektreparation. Projekter oprettet før v0.5.12 eller uden registreret version bruger muligvis det gamle ressourcelayout; Projektoversigt foreslår en prøvekørsel. Hvis originalspillet ikke findes, kan oversættelsen fortsætte: Eksportér først en projektpakke som sikkerhedskopi, og eksportér derefter spillet til test. Manglende gemte originale bytekoder og ressourcearkivets layout i ældre projekter kan ikke gendannes ud fra oversættelsen. Hvis det eksporterede spil ikke fungerer korrekt, bruges den tilknyttede sikkerhedskopi først eller originalspillet i samme version.

Reparation kan også startes når som helst med «Reparér projekt» på det pågældende projekt under Projektstyring eller direkte fra «Projekthandlinger» i Projektoversigt. Vælg **den oprindelige spilmappe eller ZIP-filen**. Spilversionen kan forblive den samme; brug ikke et spil, der er eksporteret med dette værktøj. Eksisterende oversættelser, navne, termer og stilguiden bevares. Der kræves hverken nyt projekt eller fuld nyoversættelse. Reparation og versionsopdatering bruger samme mekanismer til sikkerhedskopiering, nedarvning og tilbagerulning ved fejl.

## 13. Promptindstillinger

Brugerfladesproget bestemmer, hvilket promptsæt der aktuelt bruges. Arbejdsbordet kan forhåndsvise skabeloner på andre sprog, kopiere dem til kladden, importere og eksportere enkeltskabeloner og vise historik pr. sprog. Kontrollér redigeringssprog og projektomfang, før du gemmer. Reglerne for målsprog deles af alle brugerfladesprog. Skift af sprog oversætter eller sletter ikke eksisterende tilpassede skabeloner.

`[[target_language]]` indsætter projektets målsprog, og `[[target_language_rules]]` indsætter de særlige regler for dette sprog. Under kategorien «Sprogregler» kan du søge, redigere, sammenligne og gendanne regler for et sprog. Skift af offline forhåndsvisningssprog påvirker kun eksemplerne og ændrer ikke projektet.

Første gang en ældre tilpasset skabelon uden målsprogsvariabler bruges, sætter programmet opgaven på pause og viser de manglende elementer. Du kan redigere den, skifte til en kopi af den indbyggede skabelon kun for dette projekt, bekræfte fortsat brug eller annullere. Ved fortsat brug bevares den gamle tekst uændret, og manglende variabler tilføjes ikke automatisk. Efter lagring skal handlingen startes igen. Hvis skabelonens indhold eller kilde ændres, kan ny bekræftelse være nødvendig.

Planlagte opgaver læser reglerne fra det projekt, opgaven tilhører. Ved en ubekræftet skabelon sendes ingen modelanmodning i den kørsel. Kontrollér seneste status i Opgavecenteret, åbn det pågældende projekt, start samme handling manuelt, og kontrollér skabelonen.

- **Opgaveskabeloner** kan redigeres direkte. Skriv først faste instruktioner og outputformatet, og placer referencedata og kildetekst til sidst.
- **Protokolskabeloner** kræver først klik på «Lås avanceret redigering op». Hvis påkrævede variabler eller faste markører mangler, følges vejledningen, og de gendannes før lagring.
- **Skrivebeskyttede regler** omfatter værktøjet til batchindsendelse af oversættelser, værktøjer til grundig gennemgang, beskyttelse af navnemarkører og forbindelsestest. De kan ikke overskrives ved import og påvirkes ikke af gendannelse til standardværdier.

Klik på «Forhåndsvis forespørgsel» for at se beskeder og værktøjer i et syntetisk eksempel. Forhåndsvisningen sker lokalt uden spiltekst og sender ingen anmodninger til modellen. Inputmængde og sammenhængende fælles præfiks estimeres ud fra to eksempler; faktiske cachetræf og omkostninger aflæses i forbrugsstatistikken og udbyderens regning. Opfølgninger udelader mellemliggende modelsvar.

Før lagring kan kladden sammenlignes med den indbyggede, globale eller projektspecifikke tekst. Eksporteret JSON indeholder den aktuelle kladde, så vær opmærksom på eget indhold. Import kontrollerer skabelonens ID og version. Import og gendannelse fra historik erstatter kun redigeringsfeltets indhold; først klik på «Gem» anvender ændringen. For hver skabelon gemmes de seneste 10 brugerdefinerede versioner, der er erstattet eller ryddet, globalt og for det aktuelle projekt. Historikken gemmes lokalt. Hvis et andet vindue har ændret indholdet, eller projektet er skiftet, eksporteres kladden før opdatering.

- **Global (alle projekter)**: Gælder alle projekter
- **Dette projekt**: Gælder kun det aktuelle projekt og har forrang over globale indstillinger; poster uden projekttilsidesættelse bruger stadig de globale indstillinger

### Faste markører

Ændring af protokollen kan påvirke tolkning og cachelagring. Bevar påkrævede variabler og faste markører før lagring.

- `[[x]]` **Direkte indsættelse**: Indsæt værdien af x uændret. Hvis værdien er tom, forbliver feltet tomt, og den omgivende tekst sendes som normalt.
- `[[?x]]` angiver et valgfrit afsnit. Hvis værdien er tom, forsvinder hele afsnittet sammen med én tom linje.
- `#` kommentarlinjer fjernes automatisk før prompten sendes til AI.

Linjeskift bruger almindelige linjeskift i skabelonen; etiketter påvirker ikke layoutet. Klik på en pladsholderknap nedenfor for at indsætte etiketten ved markøren. Hvis en pladsholder slettes, indsættes det tilhørende indhold ikke længere; følg kladdens valideringsmeddelelser.

## 14. Programlog

Startside → Indstillinger → Programlog

Søg i logposter inden for opbevaringsperioden under «Programlog», og filtrer efter niveau og modul. Klik på en hændelse på tidslinjen eller i listen for detaljer. «Følg nyeste logposter» aktiverer automatisk opdatering.

Programloggen gemmes dagligt på denne computer. Som standard bevares den i 30 dage; det ændres under Logindstillinger.

Forkortelse af perioden sletter udløbne programlogfiler og kan ikke fortrydes.

Under «Logindstillinger» vises logmappen, og du kan eksportere en anonymiseret diagnosepakke eller midlertidigt slå detaljeret logning til. Detaljeret logning slås automatisk fra ved genstart af tjenesten. Kontakten påvirker ikke registreringen af modelkald.

Tidslinjerne for både programlog og anmodningslog understøtter zoom med musehjulet, panorering ved træk og rulning med Shift nede. Vælg hændelser med piletasterne, og klik på «Gå til» for at vende tilbage til den valgte post.

## 15. Planlagte opgaver

Lad opgaver køre automatisk på et bestemt tidspunkt. En typisk anvendelse er batchoversættelse, når modeltjenesten har lave priser: Planlæg om aftenen, og se resultatet næste dag. Opret under «Startside → Arbejdsgang → Planlagte opgaver» i sidebjælken. Indstillingerne svarer til direkte kørsel (oversættelsesomfang, navnetilstand, eksportvalg osv.), og du angiver et **målprojekt**. Når tiden kommer, opbygges ressourcer og køres uafhængigt for dette projekt, uanset hvilket projekt brugerfladen viser.

Når du omdøber et projekt, bruger de planlagte opgaver det nye projektnavn og sættes på pause. Du kan aktivere dem igen efter et gennemsyn. Sletter du projektet, bliver planerne ugyldige. Et nyt projekt med samme navn arver dem ikke.

- **Nedtælling**: Indstil en forsinkelse i minutter, timer eller dage; opgaven kører én gang og slås derefter automatisk fra.
- **Bestemt tidspunkt**: Kør én gang på et bestemt tidspunkt, eller vælg **Gentag dagligt**.
- **Tidsrum**: Start automatisk hver dag i vinduet HH:MM–HH:MM (kan strække sig over midnat, f.eks. 23:00–05:00). **Når vinduet slutter, annulleres igangværende opgaver automatisk** (den aktuelle batch afsluttes). Vælg kun én gang eller daglig gentagelse.

- Missede tidspunkter/tidsrum **køres ikke senere** (springes over, hvis computeren er slukket, eller tjenesten ikke kører).
- Følg planlagte opgaver i Opgavecenter fra startsidens sidepanel eller i opgavepanelet, som du åbner fra projektets øverste bjælke. Her kan du følge fremskridt, gennemgå fejl og besvare anmodninger om bekræftelse. Opgaver, der kræver manuel bekræftelse, f.eks. udtræk af indlejret tekst, standser ved «Afventer bekræftelse».
- Du kan planlægge 15 opgavetyper. Automatisk scanning efter indlejret tekst bruger kun lokale regler, kalder ikke modellen og kræver ingen bekræftelse. Kun den sikkerhedskopi af det oprindelige spil, der allerede er knyttet til målprojektet, kontrolleres.
- Understøttede opgavetyper: batchoversættelse af dialog/UI, navneoversættelse og karakteranalyse hver for sig eller sammen, eksport af spil, udtræk af indlejret tekst, genopbygning af kildehenvisninger for UI-strenge, opbygning af handlings- og relationsgrafer, eksport af projektpakker og nye forsøg på mislykkede poster.

Planlagte opgaver læser reglerne fra det projekt, opgaven tilhører. Ved en ubekræftet skabelon sendes ingen modelanmodning i den kørsel. Kontrollér seneste status i Opgavecenteret, åbn det pågældende projekt, start samme handling manuelt, og kontrollér skabelonen.

## 16. MCP-integration

![MCP-integration](../screenshots/12-mcp.png)

Aktivér den under «Indstillinger → MCP-integration» til venstre. Endepunktet har formen:

```
http://127.0.0.1:7861/mcp/
```

Miljøvariablen `PORT` angiver den foretrukne lokale port (som standard 7861). MCP bruger den port, som den lokale tjeneste faktisk lytter på. Hvis adressen ændres, skal du kopiere den nye MCP-URL med ét klik i indstillingerne og opdatere den i dine eksterne klienter.

Til en standard MCP-klient vælges transporten Streamable HTTP, og URL'en sættes til den aktuelle adresse fra indstillingerne. Hvis der er angivet et token, tilføjes anmodningsheaderen `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Værktøjsomfang

Som standard tilbyder «Udvalgt» værktøjer til overordnede arbejdsgange. «Fuld» kan desuden kalde værktøjer, der genereres ud fra API'et.

Genopret forbindelsen i klienten, og opdater værktøjslisten efter skift af omfang.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Arbejdsgang for langvarige opgaver

1. Kald et `start_*`-værktøj → returnerer `{job_id}`
2. Kald `wait_job(job_id)` og vent (som standard højst 60 sekunder; ventningen kan fortsættes)
3. Hvis `waiting_input` returneres (f.eks. bekræftelse af medfølgende oversættelser eller gennemgang af indlejret tekst), opbygges svaret efter `question.type`, og `answer_job` kaldes; fortsæt derefter med `wait_job`
4. `succeeded` → `result` → `path` / `download_url`

### Farlige handlinger og sikkerhed

- Sletning af projekter, overskrivende import osv. kræver udtrykkeligt `confirm=true`; ellers afviser værktøjet handlingen og forklarer konsekvenserne.
- MCP-endepunktet lytter kun på denne computer. Et eventuelt token kontrollerer kun `/mcp` og **blokerer ikke `/api`**. WebUI og andre lokale processer kan stadig få direkte API-adgang med samme tillidsniveau som når MCP er deaktiveret.
- Når et token er angivet, returnerer anmodninger uden korrekt Bearer 401. Anmodninger med browser-Origin afvises altid for at forhindre ondsindede websider i at tilgå den lokale MCP-tjeneste.

## 17. Skrifttyper i programmet

Programmet leveres uden skrifttyper. Tilføj en skrifttype, der understøtter den oversatte tekst, og som må videredistribueres.

- Listen viser alle skrifttyper i programmet med navn, format, størrelse og placering. Systemskrifttyperne forhåndsvises under hver post med eksempeltekst på programmets grænsefladesprog.
- **Tilføj skrifttype**: Vælg `.ttf`-, `.otf`- og `.ttc`-filer på computeren. Flere filer kan vælges samtidig. Skrifttyperne gemmes i mappen `fonts` i datamappen.
- **Slet**: Skrifttyper i datamappen kan slettes. Hvis projekter bruger en skrifttype som erstatning, vises de først, og skrifttypen slettes kun efter bekræftelse. Skrifttyper i programmappen kan ikke slettes.
- Skrifttyper, som browseren ikke kan vise direkte, herunder `.ttc`, forsøges vist som motorbilleder. Alle glyffer vises ikke nødvendigvis. De kan stadig bruges til erstatning ved eksport.

Ved eksport af et spil skal der være mindst én skrifttype i programmet. Hvis der ikke er nogen, afbrydes eksporten med en meddelelse.

## 18. Skrifttypeindstillinger

Projektets skrifttypeindstillinger og eksportforhåndsvisninger med en skrifttypefil viser både målsproget og grænsefladesproget, kun én gang hvis de er ens. Hvis spillets oprindelige sprog er kendt og adskiller sig fra begge sprog, viser projektets skrifttypeindstillinger også en tekstprøve på det sprog. Forhåndsvisningen viser kun et udsnit af tegnene. Kontrollér først eksemplerne og advarslerne om manglende glyffer. Efter eksport skal du kontrollere linjeskift, højre-til-venstre-layout, bogstavsammenføjning, afskæring i menuer og skift tilbage til originalsproget i spillet.

Her bestemmes, hvilken skrifttype hver spilskrifttype erstattes med ved eksport. Konfigurationen gemmes i projektet; ændringer træder først i kraft ved ny eksport.

- **Standardskrifttype til erstatning**: Ved eksport erstattes hver registrerede skrifttype som standard med denne skrifttype.
- **Registrerede skrifttyper**: Skrifttyper kommer fra tre steder: motorens indbyggede skrifttyper, skrifttypefiler i spilmappen og skrifttyper i spilarkiver. Hver række viser den oprindelige skrifttype, valget af erstatning og en forhåndsvisning efter erstatning.
- Hver skrifttype kan indstilles på én af følgende tre måder.
- **Brug standardskrifttypen**: Erstat med den valgte standardskrifttype ovenfor.
- **Erstat ikke**: Behold spillets oprindelige skrifttype. Velegnet, når den oprindelige skrifttype allerede indeholder de nødvendige glyffer.
- **Angiv skrifttype**: Erstat med en anden skrifttype i programmet.
- Hvis et script henviser til et skrifttypenavn med forskellige store og små bogstaver eller med en indledende skråstreg, erstattes det stadig korrekt ved eksport.

Hvis der ikke findes skrifttypefiler til forhåndsvisning, forklarer siden det. Skrifttyper, som browseren ikke kan fortolke direkte, herunder `.ttc`, forsøges vist som motorbilleder uden garanti for alle glyffer. Selve erstatningen påvirkes ikke.

## 19. Forbrugsstatistik

Startside → Indstillinger → Forbrugsstatistik

Automatisk opdatering bevarer side, sortering og rulleposition. Rapporten viser de manglende priser, der kan identificeres, og antallet af berørte forespørgsler pr. pris.

Vælg start- og slutdato, og filtrer efter projekt, udbyder, model, opgave eller status. Se tendenser pr. time, dag, måned eller år. Farvelæg efter model, tokentype eller projekt, og hold markøren over for at se hvert forbrug. Klik på en søjle for at se perioden nærmere.

Tidslinjen i «Anmodningslog» omfatter alle gemte poster, der matcher filtrene. Klik på tidslinjen eller en tabelrække for at kontrollere anmodning, svar, forbrug og varighed i en dialog. «Følg nyeste» aktiverer automatisk opdatering; et manuelt valg sætter følgningen på pause.

Modelkald gemmes lokalt i app.db. De seneste ca. 500 anmodningsdetaljer kan indeholde spiltekst og oversættelser, så del dem med omtanke. Rydning af detaljer sletter anmodninger og svar for alle projekter, men bevarer forbrugsoversigten.

Input opdeles i almindeligt input, cachelæsning og cacheskrivning. Dele, der ikke kan henføres, vises som ukategoriseret input, og ikke-rapporterede målinger vises som ukendte.

Vælg valuta under «Konfigurer priser», og angiv enhedspriser pr. million tokens for almindeligt input, output, cachelæsning og cacheskrivning. Tomt betyder ukendt, og 0 betyder gratis. Forskellige valutaer summeres hver for sig.

Når prissætning efter tidspunkt er slået til, kan du vælge anmodningens lokale tid eller en fast UTC-forskydning. Tidsrum kan strække sig over midnat, omfatter startminuttet, udelader slutminuttet og må ikke overlappe. Uden for tidsrummene bruges standardprisen. Hvis historiske poster mangler tidspræcision til at fastslå den gældende pris, bevares den oprindelige pris.

Som standard prissættes kun anmodninger, der sendes efter lagring. Når «Overskriv historiske omkostninger» afkrydses og bekræftes, genberegnes nøjagtigt prissatte poster for den aktuelle konfiguration, det aktuelle endepunkt og den aktuelle model med de nye priser. Usikre poster bevarer deres oprindelige værdi, og de oprindelige prisposter bevares.

Angiv enhedspriserne igen, når udbyderen eller API-adressen ændres.

**Startside → Indstillinger → Forbrugsstatistik → Kvoter og budgetter · Kun lokal adgang**

- **Fælles grænse for samtidige anmodninger · RPM · TPM** Alle projekter deler grænserne. RPM begrænser anmodninger pr. minut og TPM tokens pr. minut. 0 betyder ubegrænset.
- **Daglig beløbsgrænse** En budgetadvarsel giver kun besked. Et strengt budget blokerer anmodninger ved utilstrækkelig saldo, manglende priser eller ubekræftet prisloft. Indstil dagsgrænsen efter valuta og UTC-forskydning. Et strengt budget reserverer før hvert forsøg, også ved gentagelser, den maksimale pris for fakturerbart input og output. Det blokerer også anmodninger ved ukendt saldo eller en valuta uden dækning.
- **Maksimalt fakturerbart input pr. model (Token)** Angiv den grænse pr. anmodning, du har bekræftet hos udbyderen, inklusive beskeder, værktøjer og cache.
- **Afventer kontrol → Kontrollér pris** Brug udbyderens regning. Angiv ikke 0 ved ukendte omkostninger. Undlad nøgler og beskedindhold. Ved overskridelse skal du kontrollere prisen under »Afregnet«, før du sender flere anmodninger.

> Efter opgradering fra v0.5.16 kan bevarede ældre anmodningsdetaljer ses, men de tilføjes ikke til forbrugsoversigten. Kontrollér historiske omkostninger mod udbyderens regning.

## 20. Præferencer

**Præferencer → LAN-tjeneste** · Slået fra som standard. Opret forbindelse via HTTPS efter aktivering. Aktivér kun på betroede netværk. Brugere, der er logget ind, kan ændre projekter, køre opgaver og bruge konfigurerede betalingsmodeller.

Som standard foretrækker den lokale tjeneste port 7861 og LAN-tjenesten port 7862. Hvis den foretrukne port er i brug eller reserveret af systemet, vælger tjenesten automatisk en ledig port og viser både den foretrukne og den faktiske adresse. Indstillingerne ændres ikke. Næste gang tjenesten starter, prøver den først den foretrukne port igen. Se den aktuelle HTTPS-adresse i indstillingerne for LAN-tjenesten.

Hvis den gamle adresse ikke længere virker, efter at du har skiftet netværk, skal du kontrollere den foreslåede lokale IPv4-adresse for denne computer og klikke på «Anvend indstillinger». Lad adgangskodefeltet stå tomt for at beholde den nuværende adgangskode.

- Tillad LAN-adgang → LAN IPv4 → Port (7862) → Adgangskode (Mindst 12 tegn) → Anvend indstillinger
- `https://192.168.1.10:7862` · Brugernavn `rt` · Kontrollér det selvsignerede certifikats SHA-256-fingeraftryk før login.
- Styres af miljøvariabler · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Mindst 12 tegn)
- **Vælg fil** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Sti → Læs direkte uden upload. Vælg hovedpakken og delene samlet.
  - LAN → HTTPS

Programsproget følger som standard systemet. Under Præferencer kan du skifte sproget for brugerfladen, hele promptsættet og nyligt genererede analysenoter. Nye projekter bruger som standard programsproget som oversættelsesmål; det kan ændres under Præferencer eller ved projektoprettelse. Eksisterende projekter beholder deres faste mål. Skift af brugerfladesprog omskriver ikke spiloversættelser, tidligere analyser eller igangværende opgaver. Den næste planlagte opgave bruger det programsprog, der er aktivt ved dens udløsning.

Præferencer gemmes automatisk. Hvis lagring mislykkes, kan «Prøv at gemme igen» bruges. Flytning af datamappen kræver stadig separat bekræftelse.

Hvis en ældre bruger opgraderer på et ikke-kinesisk system, kontrolleres programsproget først. Ældre tilpassede skabeloner på forenklet kinesisk ligger stadig under forenklet kinesisk. Hvis de skal fortsætte med at blive brugt, skiftes tilbage til forenklet kinesisk, eller de kopieres til den aktuelle sprogkladde under promptindstillinger, kontrolleres og gemmes.

Efter opgraderingen kan du vælge «Bevar den oprindelige konfiguration» eller «Åbn opsætningsguiden». Bevarer du den oprindelige konfiguration, slås automatisk sikkerhedskopiering af originalspillet ikke til.

Antallet af logdage ændres under «Programlog → Logindstillinger».

## 21. Projektsprog

Ved første åbning af et ældre projekt kontrolleres først målsprog og skrivelag. Bekræftelse af sproget konverterer ikke oversættelser. Forhåndsvis de berørte poster, før du beslutter migrering, arkivering eller gendannelse.

At rette det registrerede kildesprog ændrer ikke oversættelsesmålsproget. Versionsopdatering, reparation og import af projektpakker beholder projektets oprindelige mål. Import mellem projekter er kun mulig for ens mål; forenklet og traditionelt kinesisk kan ikke importeres direkte mellem hinanden. Hvis et ældre projekt har et ukendt oversættelseslag, skal du først tage en sikkerhedskopi og derefter kontrollere sproget for eksisterende oversættelser i panelet Projektsprog. Bekræftelsen konverterer ikke eksisterende oversættelser.

### Kildesprogstilstand

Automatisk identifikation → Angiv manuelt / Ukendt (konservativ)

Ny identifikation opdaterer kun offline-resultater og grundlag. Manuelt låste sprog og manuelle tilsidesættelser bevares. Forhåndsvis konsekvenserne, før tilstand eller sprog ændres.

Indstillingsrækkefølgen er enkelte linjer, derefter manuelle fil- eller scenetilsidesættelser, derefter projektindstillinger eller lokal automatisk identifikation.

### Aktivt skrivelag

Det aktive lag skelner mellem store og små bogstaver. Skrivebeskyttede ældre lag kan gennemgås og migreres fra, og inaktive lag kan forhåndsvises til arkivering og gendannelse.

- Kun uoversatte poster i det aktive lag udfyldes. Eksisterende oversættelser og manuelle tilknytninger overskrives ikke. Poster, der kun findes i kildelaget, og filer i oprindelige lag uden for målet bevares skrivebeskyttet.
- Arkivering flytter kun bekræftede ældre rækker fra inaktive lag ud af hovedtabellen og gemmer et komplet gendannelsesøjebliksbillede. Det aktive lag ændres ikke, og almindelig scanning arkiverer aldrig.
- Gendannelse genskaber de oprindelige id'er, skabeloner, oversættelser, manuelle bekræftelser og tilknytningsreferencer nøjagtigt som i batchens øjebliksbillede. Senere tilføjede data overskrives ikke.

## 22. Projektoversigt

Åbn Opgavecenter fra startsidens sidepanel. I et projekt åbner du Opgavecenter fra den øverste bjælke. Projektets sidepanel har ingen genvej til det. Skift tema på fanelinjen. I Præferencer kan du se versionsnummeret og søge efter opdateringer.

Kontrol før oversættelse → Gennemgang af navnetilknytninger / Gennemgang af indlejret tekst

Kontrollér først navne, termer og stil, og oversæt derefter brugerflade og dialog i batcher. Kontrollér skrifttyper, variabler og markører før eksport. Efter udpakning af det færdige produkt testes menuer, gemte spil og forgreninger.

### Opgavecenter

Baggrundsopgaver fortsætter, når du går tilbage til startsiden eller lukker en projektfane.

Hvis det kan fastslås, hvilket projekt en ældre opgave tilhører, vises den som skrivebeskyttet i det pågældende projekt. Du kan se poster, der ikke kan knyttes til et projekt, i Opgavecenter på startsiden.

Ved målbare trin vises den behandlede og den samlede mængde over den fælles statuslinje, f.eks. `12/30` eller `80/200 MiB`.

Loggen under statuslinjen viser tidspunkter for trin, partier og resultater. Appen afviser nye opgaver og almindelige ændringer, der er i konflikt med en igangværende opgave. Mens modellen oversætter, kan du gemme oversættelser manuelt. Destruktive handlinger som at slette de berørte oversættelser på én gang er blokeret. Prøv igen, når den aktuelle opgave er afsluttet.

Når browseren lukkes, fortsætter opgaverne, så længe baggrundstjenesten kører. Åbn brugerfladen igen for at se status. Afslutning af tjenesten afbryder opgaverne.

Hvis en opgave mislykkes eller afbrydes, kontrolleres den oprindelige opgave først i Opgavecenteret. Når den kan prøves igen, behandles kun uafsluttede poster inden for det oprindelige omfang. Hvis omfanget ikke kan bekræftes, skal posterne vælges igen på den oprindelige side. Allerede sendte anmodninger kan stadig faktureres.

### Forbrugsstatistik

Modelkald gemmes lokalt i app.db. De seneste ca. 500 anmodningsdetaljer kan indeholde spiltekst og oversættelser, så del dem med omtanke. Rydning af detaljer sletter anmodninger og svar for alle projekter, men bevarer forbrugsoversigten.

### Ofte stillede spørgsmål

- **Projektlisten er tom efter opgradering.** Kontrollér datamappen og det eksterne drev under «Stiindstillinger». Bevar den gamle og nye mappe, og flyt først efter at den gamle projektplacering er bekræftet. Overskriv aldrig eksisterende data med en tom mappe.
- **Der findes oversættelser, men eksporten viser originalteksten.** Sammenlign det aktive lag med scriptsprogets identifikator under «Projektsprog», og vær opmærksom på bogstavstørrelse. Kontrollér derefter poster uden placering samt advarsler om variabler og markører. Tag sikkerhedskopi og forhåndsvis de berørte poster for at undgå at betale for oversættelsen igen.
- **En ældre opgave har ingen knap til nyt forsøg.** Hvis det oprindelige opgaveomfang mangler, projektets indhold er ændret, eller der ikke længere findes poster at udfylde, kontrolleres de gemte resultater først. Gå derefter tilbage til den oprindelige side og vælg de poster, der stadig skal oversættes.
