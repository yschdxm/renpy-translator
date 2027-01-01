# Översättningsverktyg för Ren'Py · Användarhandbok

[README](README.md) · [Ladda ned](https://github.com/yschdxm/renpy-translator/releases) · [Kinesisk källa / Språk](../使用说明.md)

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

En ZIP kan innehålla mappar, en inbäddad ZIP med spelet eller en APK med RPA-filer. Du kan också välja separata RPA-filer tillsammans med huvudpaketet. Om flera spel eller plattformar hittas packar du upp den yttre ZIP-filen och väljer en utgåva.

Originalpaket av samma version för målplattformen (valfritt) · ZIP / APK / XAPK / APKS

**Export**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimentell)

Med översättningsverktyget för Ren'Py importerar du en spelkatalog eller en ZIP-fil till ett lokalt projekt, granskar översättningarna och exporterar en kopia av spelet som går att testa.

> Importera bara spel som du litar på och har tillstånd att bearbeta. Förfrågningar till modellen kan innehålla källtext, översättningar och sammanhang och kan medföra kostnader. Provöversätt en liten mängd text först.

**Första gången**　Välj programspråk under ”Preferenser” och testa anslutningen under ”Modellkonfiguration”. Frågetecknet bredvid en sidtitel öppnar motsvarande kapitel. Skärmbilderna visar bara var kontrollerna finns. Knapptexterna i den aktuella versionen av gränssnittet gäller.

Modellkonfiguration → Nytt projekt → Namn och rollfigurer → Gränssnittstexter → Dialoger → Teckensnittsinställningar → Exportera spel

**Andra språk · Languages**

[English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Modellkonfiguration

Startsida → Inställningar → Modellkonfiguration

![Modellkonfiguration](../screenshots/07-settings.png)

Välj leverantör eller en egen kompatibel slutpunkt, fyll i nyckel och modell-ID och kontrollera kontextfönstret och den maximala utdatalängden. Testa anslutningen, spara konfigurationen och aktivera den.

Klicka på ”Hämta modellista” för att läsa in de modeller som är tillgängliga för det aktuella kontot och lägga till dem i listrutan. Åtgärden läser bara modellkatalogen och skickar inget innehåll som ska översättas. För plattformar med många modeller, till exempel SiliconFlow och OpenRouter, kan du hämta listan online och välja modell. Väljer du ”Eget OpenAI-kompatibelt gränssnitt” kan du fylla i Base URL och modell-ID manuellt och behålla kompatibiliteten för särskilda gatewayer.

- **Kontextfönster** Den totala fönsterkapacitet som modelltjänsten faktiskt erbjuder (1 K = 1 024 Tokens, 1 M = 1 048 576 Tokens). För lokala modeller anger du den kontextlängd som faktiskt laddats.
- **Maximal utdatalängd** Maximalt antal utdata-Token per förfrågan (inklusive den tankeförbrukning som leverantören räknar mot kvoten). Värdet styr genereringens övre gräns och den dynamiska batchstorleken.
- Tankeinnehåll räknas mot den maximala utdatalängden, och inställningen gäller alla översättnings- och granskningsfunktioner.

I de avancerade inställningarna kan du ändra temperatur och tänkeläge. Explicit cachelagring är avstängd som standard och fungerar bara för vissa kombinationer av tjänsteadress och modell. Skrivning till eller lagring i cachen kan kosta pengar.

Kontrollera kapacitet och enhetspris igen när du byter leverantör eller modell. För äldre modeller omvandlas kontextfönstret från K till Token. I äldre versioner betydde 1000 att ingen övre gräns för utdata var angiven, och efter uppgraderingen lämnas fältet tomt och måste fyllas i utifrån den faktiska kapaciteten. I en ny konfiguration kan du uttryckligen ange 1000.

Den aktiva konfigurationen gäller alla projekt. SDK och datamapp beskrivs i kapitel 2, MCP-anslutning i kapitel 16 och användningsstatistik i kapitel 19.

## 2. Sökvägsinställningar

![Sökvägsinställningar](../screenshots/11-paths.png)

### Ren'Py SDK

När ett projekt skapas, uppdateras eller exporteras matchas SDK exakt mot spelets motorversion, och en exakt version som saknas laddas ned automatiskt. Om den exakta versionen inte går att få används den senaste versionen inom samma huvudversion, och det noteras i uppgiftsloggen. SDK installeras alltid under `tools/` i datamappen.

### Datamapp

Här sparas projekt, inställningar, loggar, exportfiler med mera. Vänta tills alla uppgifter är klara innan du migrerar, spara en fullständig kopia på annan plats och välj en tom katalog. Stäng inte tjänsten under migreringen. Att byta plats för externa säkerhetskopior av originalspelet flyttar inte de gamla säkerhetskopiorna.

Exportera ett projektpaket, stäng av bakgrundstjänsten och kopiera hela datamappen innan du uppgraderar programmet. Spara externa säkerhetskopior av spelet separat. Vid återgång öppnar du kopian från före uppgraderingen i det gamla programmet och behåller översättningarna från den nya versionen vid sidan av.

> Spara en fullständig säkerhetskopia utanför både den gamla och den nya katalogen innan du migrerar, och lämna extra utrymme för hela datamängden. Programmet kopierar och kontrollerar filerna först och rensar först därefter bort identiska gamla kopior. Att uppgradera programmet kräver ingen manuell migrering.

## 3. Projekthantering

![Projekthantering](../screenshots/01-projects.png)

Spara ändringarna och stäng projektets flikar i alla fönster innan du reparerar eller uppdaterar projektet.

På startsidan kan du hantera projekt, konfigurera modeller och se användningsstatistik och programloggar. I projektbiblioteket på startsidan kan du öppna flera projekt samtidigt och arbeta med varje projekt på en egen flik.

Tryck på `Ctrl+Shift+M` för att öppna den aktiva fliken i ett eget fönster eller på `Ctrl+Shift+Alt+M` för att flytta tillbaka den till huvudfönstret. Om det nya fönstret inte kan öppnas förblir den ursprungliga fliken öppen. Fliken följer muspekaren när du drar den.

Projekt använder den globala modellen som standard. Du kan välja en annan konfiguration under ”Översättningsläge” i projektet. Om du tar bort den måste du välja en ny innan du skickar fler förfrågningar.

Dra projektfliken till flikraden i ett annat fönster för att flytta den dit. Ett extra fönster stängs automatiskt när du flyttar eller stänger den sista fliken. Dra ut en flik för att öppna ett nytt fönster. Lokala utkast sparas automatiskt. Välj Spara för att tillämpa ändringarna i projektet. Välj Utkast · Exportera i projektbiblioteket för att hämta lokala utkast, även dem du behöll när du tog bort ett projekt. Via LAN finns utkasten bara i den aktuella webbläsarsessionen.

Projektpaketet sparar översättningsarbetet, säkerhetskopian av originalspelet används för reparation eller för att skapa ett nytt projekt, och det exporterade spelet används för provkörning. De tre kan inte ersätta varandra.

### Nytt projekt

![Nytt projekt](../screenshots/08-new-project.png)

När du skapar ett projekt väljer du ett av 41 mål. Standardmålet följer gränssnittsspråket, men du kan ange ett annat i preferenserna. Vill du översätta till ett annat språk skapar du ett nytt projekt från originalspelet.

Välj originalspelets rotkatalog (som innehåller underkatalogen `game/`), en ZIP-fil eller en säkerhetskopia av originalspelet. Befintliga projektpaket kan importeras i projektbiblioteket. Vid skapandet packar programmet upp `.rpa` vid behov, anropar unrpyc för `.rpyc` som saknar källkod och skapar sedan översättningsmallar med Ren'Py SDK och importerar dem till SQLite. Windows-utgåvan innehåller dekompileringskomponenterna.

Om en befintlig översättning hittas när ett projekt skapas eller uppdateras i bakgrunden visas en ny bekräftelseruta.

När du skapar eller uppdaterar ett projekt känner appen igen vanliga alternativa namn för alla 41 målspråk. Både `chinese` och `schinese` betyder förenklad kinesiska. Om ”Befintliga översättningar hittades” visar en enda tydligt identifierad målöversättning kan du välja **Importera befintliga översättningar**, **Ta bort översättningen och översätt på nytt** eller **Avbryt**.

Finns det flera översättningar kan du förhandsgranska dem, kryssa för dem du vill ha och välja **Importera valda översättningar**. För regionala varianter eller okända koder måste du bekräfta att översättningen ska användas för det aktuella målspråket. Välj **Hoppa över importen** om det inte finns någon tydlig träff. Saknas kommentarer med originaltexten återställer appen översatta repliker som matchar spelmallarna.

Du kan bara ta bort målöversättningen om det är tydligt vilken mapp som tillhör den. Bara den översättningen tas bort ur spelkopian och mallarna skapas på nytt. Originalspelet, övriga språkversioner och manuella översättningar i projektet bevaras. Inga avgiftsbelagda förfrågningar skickas automatiskt.

Att rätta det igenkända källspråket ändrar inte översättningsmålet. Versionsuppdateringar, reparationer och importerade projektpaket behåller projektets ursprungliga mål. Import mellan projekt fungerar bara mellan projekt med samma mål, och förenklad och traditionell kinesiska kan inte importeras direkt till varandra. Om ett äldre projekt har ett översättningslager som inte känns igen, säkerhetskopiera först och kontrollera sedan språket i de befintliga översättningarna i panelen för projektspråk. En bekräftelse konverterar inte befintliga översättningar.

### Säkerhetskopior av spel

”Säkerhetskopior av spel” sparar de ursprungliga spelfilerna före bearbetning. ”Exportera projektpaket” sparar översättningsprojektet, och säkerhetskopian av originalspelet följer inte med i projektpaketet.
Säkerhetskopiering kan slås på och av separat för nyskapande och uppdatering. Säkerhetskopian är en okomprimerad ZIP som tar ungefär lika mycket plats som spelet, och uppladdning av en ZIP kräver dessutom tillfälligt utrymme för uppackning.
Standardplatsen är `backups/originals` i datamappen, men du kan välja en extern katalog. Att byta plats flyttar inte befintliga externa säkerhetskopior.
Varje unikt arkiv sparas bara en gång. Om ett projekt inte har skapats eller uppdaterats klart hittar du de färdiga säkerhetskopiorna under ”Inte kopplade”.

- För äldre projekt klickar du på ”Lägg till säkerhetskopia för projektet”, väljer projektet och anger originalspelets katalog eller ZIP för samma version.
- ”Reparera projekt” väljer i första hand den kopplade säkerhetskopian och kontrollerar dess SHA-256 innan den används. Du kan också välja ”Skapa projekt från säkerhetskopia”. Vid kontroll och uppackning av säkerhetskopian visas bearbetad och total datamängd.
- När ett projekt tas bort behålls säkerhetskopian av originalspelet. Som standard behålls de två senaste historiska versionerna, och äldre versioner märks som ”Säkerhetskopior som kan rensas”. Kontrollera alla kopplade projekt innan du städar, markera säkerhetskopior och bekräfta borttagningen. Att ta bort en säkerhetskopian av originalspelet tar inte bort översättningarna.
- Om kontrollen av säkerhetskopian misslyckas kan du ange originalspelet igen. Om källan innehåller symboliska länkar eller katalogkopplingar, behåll din egen kopia och stäng av säkerhetskopieringen för den här körningen.

### Projekthantering

Bakgrundsuppgifter fortsätter även om du går tillbaka till startsidan eller stänger en projektflik. Spara ändringarna och stäng projektets flik innan du uppdaterar, byter namn på eller tar bort projektet.

| Knapp | Beskrivning |
|---|---|
| Öppna | Öppnar projektet på en egen flik eller växlar till fliken om den redan är öppen |
| Byt namn | Ändra projektnamnet, ändrar inte målspråket |
| Uppdatera version | Uppgradera projektet på plats när en ny version av spelet kommit (se kapitel 12) |
| Reparera projekt | Uppdatera ett äldre projekt från originalspelet efter en programuppgradering och behåll befintlig översättningsdata |
| Exportera | Exportera projektpaket (för säkerhetskopiering eller migrering, använd ”Importera projekt” på en annan dator) |
| Ta bort | Ta bort projektdata (påverkar inte originalspelet) |

## 4. Namn och rollfigurer

![Namn och rollfigurer](../screenshots/02-names.png)

Namnöversättning och karaktärsanalys använder projekttermer från dialog och UI-strängar. Endast den inbyggda referensen för UI-strängar utelämnas.

Namn- och karaktärsanalys kan fyllas på stegvis, och du behöver inte göra klart alla innan du översätter. Sätt översatta namn för huvudkaraktärerna först för att minska inkonsekventa namn.

- **Bearbeta karaktärer i batchar**　Markera de karaktärer som ska bearbetas, klicka på ”Översätt markerade (antal)” högst upp och välj översätt och analysera, endast översätta namn eller endast analysera. Kryssrutan i tabellhuvudet växlar bara den här sidan, och i menyn bredvid kan du välja ”Markera alla filtrerade resultat”. Karaktärer utan visningsnamn kan inte markeras. Markeringar behålls mellan sidor, men rensas om du ändrar sökningen eller filtren. Klicka på ”Avmarkera” eller tryck på Esc för att återgå till den fullständiga menyn. Batchåtgärder fyller bara i det som saknas, så befintliga översatta namn, inställningen ”Behåll originalnamn” och befintliga profiler behålls.

- **Rensa översättning**　Rensar de översatta namnen för valda karaktärer, inklusive manuellt angivna namn. Strömbrytaren ”Behåll originalnamn”, analysen och befintliga dialogöversättningar ändras inte.
- **Rensa analys**　Rensar analysprofilerna för valda karaktärer. Översatta namn och befintliga dialogöversättningar ändras inte.

Markera alla medlemmar i en grupp med samma namn innan du rensar översättningen.

**Möjlig kommentar**　Filtrera sparade namn för att granska förklaringar av variabler. Nya markerade namn sparas inte och översätts inte automatiskt på nytt.

**Översättningskontroll**　Under ”Namn och karaktärer”, ”UI-strängar” och ”Dialog” kontrolleras bara översatta poster. ”Översikt” visar hur många poster som behöver ses över. Rätta och spara översättningen eller ignorera varningar och informationsmeddelanden. Fel kan inte ignoreras. Om originalet eller översättningen ändras görs kontrollen om. Välj poster och bekräfta ”Översätt om med AI”. Då skapas bara ett utkast. Kostnader kan tillkomma. Före export görs en sista säkerhetskontroll.

### Behåll originalnamn

Befintliga översatta namn behålls. Kopplade dialoger och strängar följer strömbrytaren. I äldre projekt bekräftar du kopplingarna i ”Granskning av namnkopplingar”.

Nyöversatta dialoger och UI-strängar kopplas till namn som programmet kan identifiera entydigt. När du ändrar ett översatt namn eller slår om strömbrytaren uppdateras den kopplade texten. Om du manuellt ändrar ett namn till ett smeknamn på ett ställe kan den skrivningen behållas där. Ett spel som redan exporterats måste exporteras igen för att ändringen ska synas.

Översatt namn är lika med originalnamnet → Konvertera äldre inställningar för ”Behåll originalnamn”

Markera efter filtreringen bara de karaktärer som ska konverteras och undanta manuellt angivna värden som ska behållas. När du bekräftar rensas dessa värden, strömbrytaren ”Behåll originalnamn” slås på och befintliga översättningar i hela projektet kopplas.

### Granskning av namnkopplingar

Som standard filtrerar appen bort vanliga ord med små bokstäver som `you` och `woman` innan den letar efter figurer med samma namn. För skriftsystem utan stora och små bokstäver kontrollerar den tilltalsformer och ordgränser i språket.

Som standard kräver en allmän beteckning som bara finns i översättningen ingen granskning av raden. Appen använder även den efterföljande texten för att känna igen pronomen i början av en mening. Om beteckningen är en karaktärs namn markerar du den som egennamn.

Vissa beskrivningar, yrken och mediebeteckningar som bara finns i översättningen grupperas efter karaktär. Läs exemplen och bekräfta automatiskt läge för att granska enskilda rader. Filtrera väntande rader efter karaktär. En entydig översättning kan ge ett länkningsförslag för vanliga ord eller skillnader i artikelns versaler och gemener. Kontrollera innan du bekräftar. Kända namn som bara förekommer i översättningen markeras med orange för granskning.

När appen letar efter möjliga nya namn filtrerar den bort vanliga funktionsord, utrop skrivna med enbart versaler och allmänna beteckningar. På tyska och i skriftsystem utan skillnad mellan stora och små bokstäver använder den inte versaler som ledtråd för att hitta namn. Under ”Karaktärer och tilltal” skiljer appen utifrån källspråket yrkestitlar från andra tilltalsformer och allmänna beteckningar. Pronomen och gruppbeteckningar räknas inte som yrkestitlar.

Från översikten kan du gå direkt till poster som behöver bedömas. Om flera karaktärer hämtar namn från samma variabel kan du under ”Karaktärer och tilltal” ange vems översatta namn som ska användas i texten, medan karaktärerna förblir separata.

1. I **Kan kopplas direkt** väljer du en mening till vänster, och till höger jämför du källtext, aktuell översättning och kopplingens effekt. När du har bekräftat en mening flyttas du till nästa.
2. I **Behöver bedömas** ser du orsak och sammanhang. Om namnet verkligen syftar på en karaktär klickar du på **Koppla manuellt**, väljer karaktär och skriver in namnet precis som det förekommer i meningen. Du behöver bara välja vilken förekomst det gäller om samma fragment förekommer flera gånger. När du sparar ersätts alla kopplingar i den här meningen. För vanliga ord eller smeknamn som du inte vill koppla kan du klicka på **Ignorera den här meningen**.
3. **Föreslås ignoreras** samlar poster som AI med hög tilltro har bedömt som vanliga ord, pronomen eller utelämningar. Markera dem och klicka på **Ignorera markerade**. **Konflikter finns** samlar misstänkta felöversättningar och ogiltiga kopplingar, och dem måste du granska innan du bestämmer dig.
4. **Andra ledtrådar** innehåller text som inte matchar någon känd karaktär. Under **Bearbetade** kan du kontrollera kopplade och ignorerade meningar, och ”Koppla loss och ignorera” återställer den sparade översättningen.

Under ”Bearbetade” kan du markera poster över flera sidor och klicka på ”Ångra markerade”. Då kopplas de loss och den sparade översättningen återställs, utan att namnen i karaktärstabellen ändras.

Under **Bearbetade** filtrerar du på **Ignorerade**, markerar meningar och klickar på **Ångra ignorering**. Om den ursprungliga kopplingen fortfarande gäller och texten är oförändrad återställs den. Om en äldre version inte sparade kopplingarna, om karaktären inte längre gäller eller om texten har ändrats behålls den aktuella texten och namnen matchas om.

Markeringar på rader behålls mellan sidor. Kryssrutan i tabellhuvudet växlar bara den här sidan, och ”Markera alla filtrerade resultat” bredvid den täcker alla sidor. Kontrollera antalet som skickas, hur befintliga resultat ska hanteras och Token-budgeten under avancerade alternativ innan du startar en AI-granskning. Namngranskningen kan skapa bara förslag eller tillämpa resultat som uppfyller villkoren automatiskt. När du ångrar en batch behålls ändringar som gjorts efter den.

- Endast förslag
- Balanserad (rekommenderas) · Resultat med hög tilltro tillämpas automatiskt, övriga blir kvar som förslag eller väntar på manuell bekräftelse.
- Tillämpa automatiskt · Tillämpar automatiskt så mycket som möjligt inom säkerhetsgränserna, och varje batch kan fortfarande ångras.

Efter ett fel eller ett avbrott kontrollerar du först den ursprungliga uppgiften i uppgiftscentret. Om den går att köra igen bearbetas bara poster som inte slutförts inom det ursprungliga omfånget. Om omfånget inte kan bekräftas går du tillbaka till sidan och väljer på nytt. Förfrågningar som redan har skickats kan fortfarande debiteras.

## 5. Gränssnittstexter

![Gränssnittstexter](../screenshots/03-strings.png)

Starta översättning → Översätt alla oöversatta / Översätt aktuellt filter / Översätt den här sidan

- I tabellen kan du **klicka på en översättning för att öppna flerradredigeraren**, där du samtidigt ser källtexten. Enter ger ny rad, och du sparar genom att klicka på Spara eller trycka på Ctrl/⌘+Enter. Om sparandet misslyckas behålls utkastet, och Avbryt förkastar ändringarna.
- **Översätt och rensa markerade**　Markeringar i radens början behålls mellan sidor. Kryssrutan i tabellhuvudet växlar bara den här sidan, och ”Markera alla filtrerade resultat” bredvid den täcker alla sidor. Klicka på ”Översätt markerade” och bekräfta för att bara översätta de oöversatta posterna i ditt val, medan befintliga översättningar behålls. Om du vill översätta om, kontrollera först ditt val och klicka sedan på ”Rensa markerade översättningar” och bekräfta.
- **Sök och ersätt översättningar**: Ersätter ordagranna, skiftlägeskänsliga träffar i översättningarna på alla sidor i det aktuella filtreringsresultatet. Förhandsgranska först antalet matchande poster, antalet förekomster och jämförelse före och efter för de 30 första posterna, och bekräfta sedan. Källtexten ändras inte. Om berörda översättningar ändras efter förhandsgranskningen måste du förhandsgranska igen. Ersättningar kan matcha variabler och märken i översättningarna, så kontrollera förhandsgranskningen noga.
- ”Översätt med AI” på en rad översätter om just den posten, och ”Sammanhang” visar var den finns i källkoden.

### Granskning av inbäddad text

När du skapar ett projekt visar uppgiften förloppet för skanning av inbäddad text och koppling av namn. Båda stegen slutförs lokalt utan modellanrop innan uppgiften avslutas. När du uppdaterar projektet till en ny version skannar programmet inbäddad text i bakgrunden med lokala regler, utan att anropa någon modell. Se förloppet på översikten eller öppna **Granskning av inbäddad text** från sidan med gränssnittstexter. För äldre projekt och projekt där källkoden har ändrats manuellt kan du klicka på **Skanna om**.

När du har skannat om ett äldre projekt kan du granska fasta texter som når gränssnittet via flera skript, till exempel innehållet i sms, svarsalternativ och listrubriker. Kontrollera att texten visas på skärmen innan du tillämpar extraheringen. Dessa fasta värden sparas bara i översättningstabellen. Låt hoppmål, resursnamn och värden som används i spellogiken vara oförändrade. Text i bilder ingår inte i skanningen.

1. Välj en text till vänster, så visas beslutsunderlag, källkodssammanhang och hur det tillämpas till höger. Du kan filtrera på text, fil och typ.
2. **Föreslås för extraktion** kan läggas till över flera sidor utifrån filtreringsresultatet. **Behöver bedömas** stöder manuell hantering eller att AI gör en första granskning vid behov. Text som bara används för resurser eller spellogik och är markerad för att hoppas över hamnar under **Föreslås hoppas över**. Under **Risker finns** kan texten användas både för visning och i spellogik, så kontrollera källkoden. Du kan markera poster över flera sidor och hoppa över dem eller lägga dem i väntelistan, och när du lägger till riskposter visas en extra varning.
3. **Lägg till bland väntande** och **Hoppa över** sparas automatiskt. Under **Väntar på tillämpning** kontrollerar du listan eller tar bort kandidater. Klicka på **Tillämpa extraktion** för att bearbeta alla väntande poster oavsett filter. Nya poster dyker upp på sidan Strängar när uppgiften är klar.
4. Under **Bearbetade** kan du filtrera på Extraherad eller Överhoppad, markera poster och klicka på **Ångra markerade**, med stöd för blandade val och åtgärder över flera sidor. När du ångrar extraktion byggs översättningstabellen om och befintliga strängar och översättningar behålls. Samma text på andra ställen kan fortfarande gälla.

Matchning mot översättningstabellen lämnar skripten orörda. Översättningsmärken i källkoden och dynamiska textmallar skrivs bara om i exportkopian. AI-granskning skickar kandidater och relaterad källkod efter att du har bekräftat omfånget.

## 6. Dialoger

![Dialoger](../screenshots/04-dialogue.png)

Under ”Starta översättning” väljer du den här sidan, filtreringsresultatet, alla oöversatta poster eller en angiven karaktär. Efter markering fyller ”Översätt markerade” bara på oöversatta poster i ditt val. Klicka på en översättning för att redigera den manuellt och spara med Ctrl/⌘+Enter.

Namn- och karaktärsanalys kan fyllas på stegvis, och du behöver inte göra klart alla innan du översätter. Sätt översatta namn för huvudkaraktärerna först för att minska inkonsekventa namn.

### Översättningsläge

- Djup · Full effekt: karaktärsdrag + termextraktion + stilguide + sammanhang (kvalitet först)
- Lätt · Ordlista + namntabell + endast översättningsförslag
- Endast batch · Bearbetar endast den aktuella batchen utan att lägga till extra referensmaterial.

### Stilguide

Öppna stilguiden under ”Mer”, skriv kraven själv eller låt AI skapa dem utifrån ett urval repliker. När du har sparat den måste du slå på strömbrytaren för stilguide under ”Finjustering” för att den ska skickas med förfrågningarna.

### Finjustering

- **Antal referensrepliker** kan ställas in från 0 till 200. Vid 0 bifogas inga referensrepliker. Enskild översättning tar högst det angivna antalet rader före och efter, och batchar tar bara med texten före den första posten. Färre rader används om utrymmet är begränsat.
- **Rader per batch** anpassas automatiskt efter kontextfönster, utdatagräns och textens faktiska längd.

- **Sammanhang**: se skriptetiketten och omgivande text för meningen, så att du lättare kan bedöma tonen

Väljer du ”Stoppa efter aktuell omgång” väntar programmet på att skickade förfrågningar ska komma tillbaka och sparar resultaten, utan att starta nya batchar eller försök. ”Avbryt omedelbart” kopplar från förfrågningarna, och leverantören kan fortfarande debitera dem.

Efter ett fel eller ett avbrott kontrollerar du först den ursprungliga uppgiften i uppgiftscentret. Om den går att köra igen bearbetas bara poster som inte slutförts inom det ursprungliga omfånget. Om omfånget inte kan bekräftas går du tillbaka till sidan och väljer på nytt. Förfrågningar som redan har skickats kan fortfarande debiteras.

Om svarsströmmen bryts vid satsvis översättning av dialog eller gränssnittstext försöker appen automatiskt igen. Varje begäran får högst 3 försök totalt och kan debiteras flera gånger. Uppgiften stoppas om tidsgränsen för det första svaret eller fortsatt utmatning överskrids.

## 7. Ordlista

![Ordlista](../screenshots/05-glossary.png)

När ordlistan är aktiverad kan berörda termer användas som referens i kommande översättningar. Att ändra en term skriver inte om befintliga översättningar.

- **Lägg till**　Källtext (obligatorisk) · Översättning · Textkälla (Dialog / UI-strängar / Inte angiven)
- **Inmatningssätt**　AI / Manuell / Importera / Namngranskning
- **Sök**: sök ungefärligt efter källtext eller översättning. Kolumnrubrikerna ”Källtext”, ”Översättning”, ”Inmatningssätt” och ”Skapad” är klickbara för sortering
- **Klicka på en översättning för att redigera den**: hittar du en term som AI har översatt fel, klickar du på den och rättar direkt, och ändringen gäller alla efterföljande översättningar
- **Ta bort**: kräver bekräftelse

Markeringar i radens början behålls mellan sidor. Kryssrutan i tabellhuvudet växlar bara den här sidan, och ”Markera alla filtrerade resultat” bredvid den täcker alla sidor.

- **Rensa markerade översättningar**　Endast valda översättningar rensas. Originaltext, textkälla och inmatningssätt behålls.
- **Ta bort markerade poster**　Tar bort valda poster och deras översättningar permanent. Åtgärden kan inte ångras.

## 8. Exportera och importera översättningar

Verktygsfälten på sidorna Dialogöversättning, Strängöversättning, Namnöversättning och Ordlista har knapparna **Exportera** och **Importera**. Sidorna för dialoger, strängar och namn har dessutom **Importera från ett annat projekt** (se nedan).

**Exportera**: markera vad som ska exporteras (valfri kombination av de fyra kategorierna, med sidans kategori förvald), format och vilka kolumner som ska ingå. Filen sparas i `exports/<projektnamn>/`, och i dialogrutan kan du ladda ned filen eller öppna mappen där den ligger:

- **Excel (.xlsx)**: ett kalkylblad per kategori, med feta rubriker och fryst första rad
- **Word (.docx)**: ett avsnitt och en tabell per kategori
- **Översätt ett Word-dokument (.docx)**: endast källtext, en post per rad och inget annat. Skicka filen till en översättare och importera den översatta filen (se Import nedan)
- **Text (.txt)**: ren text indelad i avsnitt, kan öppnas direkt i Anteckningar i Windows
- **JSON (.json)**: strukturerade data som kan bearbetas av andra program eller importeras tillbaka

På sidorna för dialoger och strängar kan du dessutom välja ”Endast aktuellt filtreringsresultat” för att exportera utifrån aktuella filter, karaktär och sökord.

**Importera**: välj en fil för att skriva tillbaka översättningarna direkt och se antal per kategori, inklusive poster som inte matchade:

- **JSON** (formatet som det här verktyget exporterar): poster matchas mot källtexten oavsett ordning. Alla poster med samma källtext skrivs tillbaka, och termer som saknas i ordlistan läggs till automatiskt
- **Word-dokument för översättning**: översättaren ersätter varje källrad med sin översättning, och vid import matchas raderna mot posterna i databasen i ordning. **Innehållstypen och omfånget måste vara exakt desamma vid import som vid export**. Om antalet rader inte stämmer rapporteras ett fel. Rader som är identiska med källtexten räknas som oöversatta och hoppas över. ⚠️ Fel typ eller omfattning gör att översättningarna hamnar fel, så kontrollera innan du importerar.

**Importera från ett annat projekt** (sidorna för dialoger, strängar och namn): spel i samma serie och nyutgåvor har ofta långa stycken med samma text, och då kan du återanvända översättningar från ett annat projekt. Tre steg: välj källprojekt och innehållstyp → förhandsgranska grupperna → bekräfta importen:

- **Kan importeras direkt**: poster som ännu inte är översatta i det aktuella projektet, markerade som standard
- **Konflikt**: översättningarna skiljer sig åt. Jämför varje post (källtext / aktuell översättning / källprojektets översättning) och välj ”Använd källversionen” eller ”Behåll nuvarande”. Det finns batchknappar
- **Misstänkt matchning**: källtexten liknar men har större ändringar än bara variabelnamn eller märken. En likhetsgrad visas, och posterna **måste bekräftas manuellt** och importeras inte som standard
- Poster med identisk översättning hoppas över automatiskt. Importen görs i två steg: om projektets data har ändrats efter förhandsgranskningen måste du förhandsgranska igen innan du bekräftar

## 9. Diagram över berättelsens förgreningar

![Diagram över berättelsens förgreningar](../screenshots/09-story-graph.png)

> ⚠️ **En experimentell funktion som inte är fullt verifierad och där riktigheten inte kan garanteras**: berättelsegrafen bygger på statisk skriptanalys och AI-skapade sammanfattningar. I komplexa spel kan dynamiska hopp (händelsepooler, procedurnavigering med mera) bara återskapas med statiska metoder, och **resultatet kan skilja sig från spelets faktiska handling** (missade grenar, felmatchade scener, felidentifierade slut med mera). Sidan är bara till för vägledning under översättningen och ska inte användas som faktagrund för berättelsen.

Programmet analyserar spelskripten statiskt och ordnar berättelsen i en graf per scen: varje scen är ett kort (AI-sammanfattad titel, scenens miniatyrbild, medverkande karaktärer och färgkodad översättningsstatus: grönt = helt översatt / gult = delvis / grått = oöversatt), och linjerna mellan korten är hopp i berättelsen.

- **Bygg berättelsegraf**: statisk analys, AI-sammanfattning per scen och miniatyrbilder. Första byggandet kan ta tid. **Bygg om** är en fullständig ombyggnad (AI analyserar allt på nytt), och **Inkrementell uppdatering** lägger bara till nytt innehåll utan att köra AI igen.
- **Fäll ut stegvis**: klicka på `+` till höger på ett kort för att fälla ut efterföljande grenar. **Sök** bland titlar, sammanfattningar eller etiketter, och vid träff fälls den kortaste vägen ut automatiskt. Väljer du något i listrutan **Hoppa till slutet** centreras noden i grafen och sökvägen fälls ut.
- **Filtrera efter fil** (endast filtrering). Strömbrytaren **Ouppklarade hopp** styr om linjer för dynamiska hopp som den statiska analysen inte kan avgöra ska visas.
- **Byt miniatyrbild**: varje scen har flera kandidatrutor, och du kan välja en manuellt på kortet.

**Motorrendering (experimentell)**: strömbrytaren högst upp på sidan delas med sidan för karaktärsrelationsgrafen, så en ändring på en sida gäller båda.

> ⚠️ **Motorrendering kör spelets kod**, så aktivera det bara för spel du litar på. I spel med djupt anpassad initiering kan renderingen misslyckas eller ge ofullständig bild. Fel **rapporteras tydligt** (ingen tyst återgång). Stäng av strömbrytaren för att gå tillbaka till Pillow-komponering. Övriga funktioner påverkas inte.

## 10. Relationsdiagram för rollfigurer

![Relationsdiagram för rollfigurer](../screenshots/10-relations.png)

> ⚠️ **En experimentell funktion som inte är fullt verifierad och där riktigheten inte kan garanteras**: relationerna dras av AI utifrån replikerna och **kan skilja sig från spelets faktiska personrelationer** (missade fall, felaktiga träffar, partiskhet med mera). Använd dem endast som vägledning.

- **Skapa relationsgraf med AI**: AI läser replikerna och drar slutsatser om relationer mellan karaktärer, som färgsätts enligt kategorierna i teckenförklaringen. Du kan filtrera på etiketten **Faktion** och slå på eller av linjerna för **Uppträder tillsammans**.
- **Skapa om med AI** ersätter föregående automatiska resultat, och **manuellt tillagda relationer behålls**.
- **Lägg till relation** kompletterar manuellt. Klicka på en karaktärs porträtt för att öppna karaktärskortet (karaktärsbild, antal repliker och relationslista). Porträttminiatyren kan bytas manuellt bland kandidaterna.
- Strömbrytaren **Motorrendering (experimentell)** delas med sidan för berättelsegrafen: när den är på renderas karaktärsbilderna i motorns sandlåda. Aktivera den bara för spel du litar på, och stäng av den om renderingen misslyckas.

## 11. Exportera spel

När standardnamnet för ett tomt fält identifieras översätts bara det. Namn som spelaren skriver in bevaras. Översätt standardnamnet och exportera igen. I äldre sparfiler där valet inte registrerats kan ett inskrivet namn som är identiskt med standardnamnet också visas översatt.

- **ZIP med originalstruktur**　Vid lyckad export ersätts filen med samma namn.
- **Paket per plattform**　Välj minst en plattform (PC / macOS / Android). Paketen sparas per omgång och plattform.
- **Kontroll före export → Exportöversikt**　Automatisk reparation kan ändra översättningar och medföra modellkostnader.

Vid export till Android ingår hämtningar i det totala förloppet. Mängden överförda data visas ovanför förloppsindikatorn. Om totalstorleken är okänd visas bara den uppmätta mängden hämtade data utan procenttal. Vid kopiering, paketering och kontroll av APK-resurser visas mängden bearbetade data ovanför samma förloppsindikator. Vid signering och kontroll av signaturen visas tiden som gått i sekunder.

Packa upp hela ZIP-filen för Android och installera APK-filen enligt README.txt. Välj mappen eller alla .rtdata-filer på en gång vid första starten. Installationsguiden och anvisningarna för att välja delar i appen visas på projektets målspråk. Systemets filväljare använder enhetens språk.

![Exportera spel](../screenshots/06-export.png)

**Lös namnkonflikter** · Markerad → Översätt om med AI → Bekräfta → Spara

Skapar bara ett utkast. Kostnader kan tillkomma.

Rätta skadade variabler eller märken post för post, annars behåller de posterna källtexten vid export. Om en postöversättning strider mot en term eller ett personnamn har postens egen översättning företräde.

Översättningskontroll → Namn / Strängar / Dialog → Bearbeta översättning → Spara

Källtext: `%dHP` · Fel `HP` · Bearbeta översättning `%d HP`

### Metod för språkväxling

- **Standardmålspråk** låter spelet starta med det valda språket första gången, utan att lägga till någon knapp.
- **Svävande knapp**: visar en flyttbar knapp för original- och målspråk uppe till vänster på huvudmenyn och inställningsskärmen, utan att ändra spelets eget gränssnitt. Knappens plats sparas efter att du har dragit den.
- **Inbäddad knapp**: lägger till knappen i spelets egen inställningsskärm. Alternativet är inte valbart om programmet inte hittar någon lämplig plats att lägga in den på.
- Om spelet har en egen språkväxlare är standardmålspråket och den svävande knappen inte valbara. Kontrollera att den ursprungliga menyn kan växla till den nya översättningen.

För projekt från macOS kan du markera **Ta med macOS-appskalet** (markerat som standard): det exporterade paketet är då en `.app` som går att dubbelklicka på efter uppackning. Om du inte markerar det ingår bara spelprojektet, precis som i PC-versionen.

### Starta export

1. Fyll i dialog- och strängöversättningar
2. Skriv ett `translate python`-block som åsidosätter karaktärsnamnen
3. Lägg till teckensnittsmappningar för översättningen enligt ”Teckensnittsinställningar”
4. Lägg till en växlingsingång enligt vald metod för språkväxling

Vid export kontrolleras kompileringsfel. Den automatiska reparationen kan anropa modellen, skriva om översättningar eller hoppa över problematisk inbäddad text. Om exporten fortfarande misslyckas använder du uppgiftsloggen för att kontrollera det berörda skriptet.

`.rpy`-filer som skapats vid dekompilering tas bort automatiskt, och det exporterade spelet kör sin egen skriptbytekod. Översättningsfilerna kompilerar motorn själv vid första start. Projekt som skapats med äldre versioner av programmet saknar den här säkerhetskopian, så exportpaketet innehåller bytekod som har kompilerats om av SDK. En notis visas på exportsidan och i uppgiftsloggen.

**ZIP med originalstruktur**　Den färdiga zip-filen ligger i `exports/<projektnamn>/<projektnamn>-translated.zip` och kan köras efter uppackning. Klicka på ”Öppna exportmappen” på sidan för att komma dit direkt.

Titta först på exemplen för målspråket och varningarna om saknade tecken. Förhandsgranskningen täcker bara en del av tecknen. Efter exporten behöver du dessutom kontrollera radbrytning, höger-till-vänster-layout, sammanskrivna bokstäver, avhuggna menyer och växling tillbaka till originalspråket i spelet.

## 12. Uppdatera version och reparera projekt

### Uppdatera version

Spara ändringarna, stäng projektfliken och leta upp projektet i projektbiblioteket på startsidan.

Välj den nya spelversionen (katalog eller zip). Befintliga översättningar, namn, termer och stilguide behålls. Översatt text ärvs automatiskt utifrån källtexten, och bara ny eller ändrad text behöver översättas. En automatisk säkerhetskopia görs före uppdateringen, så att du kan återställa.

Du kan uppdatera med en version av samma spel för en annan plattform. Kontrollera projektpaketet innan du delar det, eftersom borttagna källtexter och översättningar sparas där. Översättningen återställs automatiskt bara om originalet återkommer i samma skriptenhet och språklager och det finns exakt en träff.

Projekthantering → Uppdateringsrapport

### Uppgradering och återgång

Exportera ett projektpaket, stäng av bakgrundstjänsten och kopiera hela datamappen innan du uppgraderar programmet. Spara externa säkerhetskopior av spelet separat. Vid återgång öppnar du kopian från före uppgraderingen i det gamla programmet och behåller översättningarna från den nya versionen vid sidan av.

Du kan välja installationsspråk. Första gången följer det visningsspråket i Windows, och engelska används om språket inte matchas. Vid uppgradering används det senaste valet som standard, och vid avinstallation används installationsspråket. I Windows sparas data som standard vid avinstallation. Vid interaktiv avinstallation kan du bekräfta att appdata i den angivna mappen ska tas bort, inklusive projekt och lokala säkerhetskopior. Vid tyst avinstallation sparas data alltid.

**Windows · v0.1.0–v0.5.16**　Avinstallationsprogrammet i Windows tar bort hela installationskatalogen. Spara data och säkerhetskopior utanför den katalogen.

Efter en uppgradering kontrollerar du först den faktiska datamappen under ”Sökvägsinställningar” och därefter översättningar, antal karaktärer och modellkapacitet. Om karaktärer har försvunnit eller om översättningslagrets identitet bara skiljer sig i versaler och gemener, behåll både det gamla biblioteket och kopian efter uppgraderingen och pausa alla batchskrivningar.

När du öppnar ett äldre projekt för första gången kontrollerar du målspråk och skrivlager. En bekräftelse av språket konverterar inga översättningar. Förhandsgranska de berörda posterna innan du väljer om de ska migreras, arkiveras eller återställas.

### Reparera projekt

Databasstrukturen migreras automatiskt när ett projekt öppnas, utan att originalspelet behövs. Vanliga programuppgraderingar kräver ingen reparation. Projekt som skapades före v0.5.12 eller saknar registrerad version kan använda en äldre resurslayout, och översikten föreslår då en provkörning. Om du inte hittar originalspelet kan du fortsätta översätta. Exportera ett projektpaket som säkerhetskopia innan du exporterar spelet för test. Översättningar kan inte återskapa den ursprungliga bytekoden eller resursarkivets layout om ett äldre projekt inte har sparat dem. Om det exporterade spelet inte fungerar som väntat använder du i första hand den kopplade säkerhetskopian, eller hittar originalspelet i samma version innan du reparerar.

Du kan också när som helst klicka på ”Reparera projekt” för projektet på sidan Projekthantering, eller gå till ”Projektåtgärder” på översikten och klicka på ”Reparera projekt”. Välj **originalspelets katalog eller zip**, och spelets version kan vara densamma. Använd inte ett spel som har exporterats med det här verktyget. Befintliga översättningar, namn, termer och stilguide behålls, så du behöver inte skapa ett nytt projekt eller översätta allt igen. Reparationer och versionsuppdateringar använder samma mekanismer för säkerhetskopiering, ärvande och återställning vid fel.

## 13. Promptinställningar

Gränssnittsspråket avgör vilken uppsättning prompter som används. I arbetsytan kan du förhandsgranska mallar på andra språk, kopiera dem till utkast, importera och exportera enskilda mallar samt visa historik per språk. Kontrollera redigeringsspråk och projektomfång innan du sparar. Målspråksreglerna är gemensamma för alla gränssnittsspråk. Att byta språk översätter eller tar aldrig bort dina egna mallar.

`[[target_language]]` fylls i med projektets målspråk och `[[target_language_rules]]` med de språkspecifika reglerna. Under kategorin ”Språkregler” kan du söka, redigera, jämföra eller återställa regler för ett språk. Att byta förhandsgranskningsspråk offline påverkar bara exemplet och ändrar inte projektet.

Första gången du använder en äldre egen mall som saknar variabler för målspråk pausar programmet och listar vad som saknas. Du kan redigera mallen, bara för det här projektet använda en kopia av den inbyggda mallen, bekräfta att du vill fortsätta som den är, eller avbryta. Om du fortsätter behålls den gamla texten oförändrad och de saknade variablerna läggs inte till automatiskt. Spara ditt val och starta sedan åtgärden igen. Om mallen eller dess källa ändras kan du behöva bekräfta igen.

Schemalagda uppgifter läser reglerna från det projekt uppgiften tillhör. Om en mall behöver bekräftas skickas ingen modellförfrågan den gången. Se föregående status i uppgiftscentret, öppna projektet och starta samma åtgärd manuellt för att kontrollera mallen.

- **Uppgiftsmallar** kan redigeras direkt. Börja med fasta instruktioner och utdataformat, och lägg referensmaterial och källtext sist.
- **Protokollmallar** kräver att du först klickar på ”Lås upp avancerad redigering”. Om obligatoriska variabler eller fasta märken saknas, åtgärda dem enligt anvisningarna innan du sparar.
- **Skrivskyddade regler** omfattar verktyget för batchöversättning, verktygen för noggrann granskning, skyddet för namnmärkning och anslutningstestet. De kan inte skrivas över vid import och påverkas inte av återställning till standard.

Klicka på ”Förhandsgranska förfrågan” för att se meddelanden och verktyg från syntetiska exempel. Förhandsgranskningen görs lokalt utan speltext och utan att skicka förfrågningar till modellen. Indatamängd och det sammanhängande gemensamma prefixet uppskattas utifrån två exempel. Faktiska cacheträffar och kostnader ser du i användningsstatistiken och i leverantörens faktura. Mellanliggande modellsvar utelämnas i följdfrågor.

Innan du sparar kan du jämföra utkastet med den inbyggda, globala eller projektspecifika texten. Exporterad JSON innehåller det aktuella utkastet, så var uppmärksam på eget innehåll. Import kontrollerar mallens ID och version. Import och återställning från historik ändrar bara innehållet i redigeringsfältet, och det träder i kraft när du klickar på ”Spara”. För varje mall sparas de 10 senaste ersatta eller rensade egna versionerna, separat för globalt och för det aktuella projektet, och historiken lagras på den här datorn. Om ett annat fönster har ändrat mallen eller projektet har bytts, exportera utkastet innan du uppdaterar.

- **Globalt (alla projekt)**: gäller alla projekt
- **Det här projektet**: gäller bara det aktuella projektet och går före det globala (poster utan projektåsidosättning använder fortfarande det globala)

### Fasta märken

Ändringar i protokollet kan påverka tolkning och cachelagring. Behåll obligatoriska variabler och fasta märken när du sparar.

- `[[x]]` **direkt injicering**: värdet på x sätts in oförändrat. Om det är tomt lämnas det tomt och omgivande text skickas som vanligt.
- `[[?x]]` markerar ett valfritt stycke. Om värdet är tomt försvinner hela stycket tillsammans med en tom rad.
- `#` kommentarsrad: tas bort automatiskt innan innehållet skickas till AI

Använd vanliga radbrytningar i mallen, märken påverkar inte layouten. Klicka på en platshållarknapp nedan för att infoga märket vid markören. Om du tar bort en platshållare slutar motsvarande innehåll att injiceras, så var uppmärksam på utkastets kontrollmeddelanden.

## 14. Programlogg

Startsida → Inställningar → Programlogg

Under ”Programlogg” söker du bland loggar inom bevarandeperioden och filtrerar efter nivå och modul. Klicka på en händelse i tidslinjen eller listan för att visa detaljer. Aktivera ”Följ senaste loggarna” för automatisk uppdatering.

Programloggar sparas dagligen på den här datorn. Som standard behålls de i 30 dagar, och det kan du ändra i logginställningarna.

Att förkorta perioden raderar utgångna programloggar permanent och kan inte ångras.

I ”Logginställningar” kan du visa loggkatalogen, exportera ett avidentifierat diagnostikpaket eller tillfälligt aktivera detaljerad loggning. Detaljerad loggning stängs av automatiskt när tjänsten startas om. Växeln påverkar inte loggar för modellanrop.

Både programloggens och förfrågningsloggens tidslinje stöder zoomning med mushjulet, panorering genom att dra och rullning med Shift nedtryckt. Använd piltangenterna för att välja händelser och klicka på ”Leta upp” för att återgå till vald post.

## 15. Schemalagda uppgifter

Låt uppgifter köras automatiskt vid en bestämd tidpunkt. Ett typiskt användningsfall är batchöversättning under modelltjänstens billigare timmar: ställ in det innan du lägger dig och se resultatet nästa dag. Skapa uppgiften under ”Startsida → Arbetsflöde → Schemalagda uppgifter” i sidopanelen. Inställningarna är desamma som när du kör direkt (översättningsomfång, namnhantering, exportalternativ med mera), och du anger ett **målprojekt**: vid den bestämda tidpunkten byggs resurser för det projektet och uppgiften körs oberoende av vilket projekt som är öppet i gränssnittet.

När du byter namn på ett projekt uppdateras projektnamnet i schemana och de pausas. Du kan aktivera dem igen efter att ha granskat dem. Om du tar bort projektet blir schemana ogiltiga. Ett nytt projekt med samma namn ärver dem inte.

- **Nedräkning**: ange en fördröjning i minuter, timmar eller dagar. Uppgiften körs en gång och stängs sedan av automatiskt.
- **Tidpunkt**: körs en gång vid en bestämd tidpunkt, eller ställs in på **upprepning dagligen**.
- **Tidsfönster**: startar automatiskt varje dag inom fönstret HH:MM–HH:MM (kan korsa midnatt, till exempel 23:00–05:00). **När fönstret stängs avbryts pågående uppgifter automatiskt** (den aktuella batchen avslutas), och du kan välja endast en gång eller upprepning dagligen.

- Missade tidpunkter och fönster **körs inte ikapp** (de hoppas över om datorn är avstängd eller tjänsten inte körs).
- Utlösta uppgifter dyker upp i uppgiftscentret, där förlopp, fel och bekräftelser hanteras. Uppgifter som kräver manuell bekräftelse, till exempel extraktion av inbäddad text, stannar på ”Väntar på bekräftelse” i uppgiftscentret.
- Du kan schemalägga 15 typer av uppgifter. Automatisk sökning efter inbäddad text använder bara lokala regler, utan att anropa modellen eller begära bekräftelse. Kontrollen gäller bara den säkerhetskopia av originalspelet som redan är kopplad till målprojektet.
- Uppgiftstyper som stöds: batchöversättning av dialog/UI, namnöversättning och karaktärsanalys var för sig eller tillsammans, export av spel, extraktion av inbäddad text, återskapande av källhänvisningar för gränssnittstexter, byggande av berättelse- eller relationsgrafer, export av projektpaket och nya försök med misslyckade poster.

Schemalagda uppgifter läser reglerna från det projekt uppgiften tillhör. Om en mall behöver bekräftas skickas ingen modellförfrågan den gången. Se föregående status i uppgiftscentret, öppna projektet och starta samma åtgärd manuellt för att kontrollera mallen.

## 16. MCP-anslutning

![MCP-anslutning](../screenshots/12-mcp.png)

Slås på under ”Inställningar → MCP-anslutning” till vänster. Slutpunkten ser ut så här:

```
http://127.0.0.1:7861/mcp/
```

Miljövariabeln `PORT` anger vilken port den lokala tjänsten ska prova först (standardvärde 7861). MCP använder den port som den lokala tjänsten faktiskt lyssnar på. Om adressen ändras kopierar du den nya MCP-adressen med ett klick i inställningarna och uppdaterar den i dina externa klienter.

För en vanlig MCP-klient väljer du Streamable HTTP som transport och fyller i den aktuella adressen från inställningarna som URL. Om en token är angiven lägger du till förfrågningshuvudet `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Verktygsomfång

Som standard ger ”Utvalda” övergripande verktyg för arbetsflöden. ”Full” ger dessutom verktyg som genereras utifrån API:et.

Anslut klienten på nytt efter att du har bytt omfång, så uppdateras verktygslistan.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Arbetsflöde för långa uppgifter

1. Anropa ett `start_*`-verktyg → får `{job_id}` tillbaka.
2. Anropa `wait_job(job_id)` och vänta (högst 60 sekunder som standard, kan förlängas).
3. Om svaret är `waiting_input` (till exempel bekräftelse av medföljande översättning eller granskning av inbäddad text) bygger du ett svar utifrån `question.type`, anropar `answer_job` och fortsätter sedan med `wait_job`.
4. `succeeded` → `result` → `path` / `download_url`

### Farliga åtgärder och säkerhet

- Åtgärder som att ta bort ett projekt eller importera med överskrivning kräver uttryckligen `confirm=true`. Annars avvisar verktyget åtgärden och förklarar konsekvenserna.
- MCP-slutpunkten lyssnar bara på den här datorn. Den valfria token kontrolleras bara för `/mcp` och **stoppar inte `/api`** (webbgränssnittet och andra lokala processer kan fortfarande nå API:et direkt, med samma förtroendenivå som när MCP är avstängt).
- När en token är angiven returnerar förfrågningar utan rätt Bearer-token 401. Förfrågningar med ett Origin-huvud från en webbläsare avvisas alltid, för att hindra skadliga webbsidor från att nå den lokala MCP-tjänsten.

## 17. Teckensnitt i programmet

Programmet innehåller inga teckensnitt. Lägg till ett teckensnitt som täcker den översatta texten och som får spridas.

- Listan visar alla teckensnitt i programmet med namn, format, storlek och lagringsplats. Förhandsgranskningen av varje systemteckensnitt använder exempeltext på programmets aktuella gränssnittsspråk.
- **Lägg till teckensnitt**: välj `.ttf`-, `.otf`- och `.ttc`-filer på datorn. Du kan välja flera på en gång. Teckensnitten sparas i mappen `fonts` i datamappen.
- **Ta bort**: teckensnitt i datamappen kan tas bort. Om ett projekt använder ett teckensnitt som ersättning visas de projekten först, och borttagningen sker efter bekräftelse. Teckensnitt i programkatalogen kan inte tas bort.
- För teckensnitt som webbläsaren inte kan visa direkt, inklusive `.ttc`, försöker programmet visa en motorbild. Alla glyfer visas inte nödvändigtvis. De kan fortfarande användas som ersättning vid export.

För att exportera ett spel måste minst ett teckensnitt finnas i programmet. Om det saknas avbryts exporten med ett meddelande.

## 18. Teckensnittsinställningar

Projektets teckensnittsinställningar och exportförhandsvisningar med en teckensnittsfil visar både målspråket och gränssnittsspråket, bara en gång om de är samma. Om spelets originalspråk är känt och skiljer sig från båda språken visas även ett textprov på originalspråket i projektets teckensnittsinställningar. Förhandsgranskningen visar bara en del av tecknen. Titta först på exemplen och varningarna om saknade tecken. Efter exporten behöver du dessutom kontrollera radbrytning, höger-till-vänster-layout, sammanskrivna bokstäver, avhuggna menyer och växling tillbaka till originalspråket i spelet.

Här bestämmer du vad varje teckensnitt i spelet ska bytas ut mot vid export. Inställningarna sparas i projektet och börjar gälla först när du exporterar igen.

- **Standardteckensnitt för ersättning**: vid export byts varje upptäckt teckensnitt som standard ut mot det här teckensnittet.
- **Upptäckta teckensnitt**: kommer från tre ställen, nämligen motorns inbyggda teckensnitt, teckensnittsfiler i spelkatalogen och teckensnitt i spelpaket. Varje rad visar originalteckensnittet, val av ersättning och en förhandsgranskning av ersättningen.
- Du kan välja något av följande tre sätt för varje teckensnitt.
- **Följ standardteckensnittet**: byt till standardteckensnittet för ersättning som valts ovan.
- **Ersätt inte**: behåll spelets ursprungliga teckensnitt, vilket passar spel vars teckensnitt redan innehåller alla tecken som behövs.
- **Ange teckensnitt**: byt till ett annat teckensnitt i programmet.
- Teckensnitt byts fortfarande ut korrekt vid export om ett skript hänvisar till ett teckensnitt med en annan stavning än filnamnet, till exempel med annan versal- eller gemenformning eller ett inledande snedstreck.

Om det inte finns några teckensnittsfiler att förhandsgranska, förklarar sidan varför. För teckensnitt som webbläsaren inte kan tolka direkt, inklusive `.ttc`, försöker programmet visa en motorbild utan garanti för alla glyfer. Själva ersättningen påverkas inte.

## 19. Användningsstatistik

Startsida → Inställningar → Användningsstatistik

Automatisk uppdatering behåller sida, sortering och rullningsläge. Rapporten visar identifierade priser som saknas och antalet berörda anrop per pris.

Välj start- och slutdatum och filtrera efter projekt, leverantör, modell, uppgift eller status. Visa trender per timme, dag, månad eller år. Välj färgkodning efter modell, Token-typ eller projekt och hovra för att se förbrukning. Klicka på en stapel för att granska perioden.

Tidslinjen i ”Förfrågningslogg” omfattar alla sparade poster som matchar filtren. Klicka på tidslinjen eller en tabellrad för att granska förfrågan, svaret, förbrukningen och tidsåtgången i en dialogruta. Aktivera ”Följ senaste” för automatisk uppdatering; manuellt val pausar följningen.

Loggar över modellanrop sparas lokalt i app.db. De senaste cirka 500 förfrågningsdetaljerna kan innehålla speltext och översättningar, så dela dem försiktigt. Om du rensar detaljerna tas förfrågningar och svar för alla projekt bort, men användningssammanställningen behålls.

Indata delas upp i vanlig indata, cacheläsning och cacheskrivning. Delar som inte kan hänföras visas som inte kategoriserad indata, och mått som inte rapporterats visas som okända.

Välj valuta i ”Konfigurera priser” och ange enhetspris per miljon Token för vanlig indata, utdata, cacheläsning och cacheskrivning. Lämna tomt för okänt och ange 0 för gratis. Olika valutor summeras separat.

När tidsdifferentierad prissättning är påslagen kan du välja förfrågans lokala tid eller en fast UTC-förskjutning. Tidsperioder kan korsa midnatt, inkluderar startminuten men inte slutminuten och får inte överlappa. Perioder som inte täcks använder standardpriset. Om en historisk post saknar tidsprecision så att rätt pris inte kan fastställas behålls den ursprungliga kostnaden.

Som standard prissätts endast förfrågningar som skickas efter att du har sparat. När du markerar ”Skriv över historiska kostnader” och bekräftar räknas poster som kan prissättas korrekt under aktuell konfiguration, slutpunkt och modell om med de nya priserna. Poster som inte kan fastställas behåller sina ursprungsvärden, och de ursprungliga prisposterna bevaras.

Ange priserna på nytt om du byter leverantör eller API-adress.

**Startsida → Inställningar → Användningsstatistik → Kvoter och budgetar · Endast lokal åtkomst**

- **Gemensam gräns för samtidiga anrop · RPM · TPM** Gränserna delas av alla projekt. RPM begränsar anrop per minut och TPM token per minut. 0 betyder obegränsat.
- **Daglig kostnadsgräns** En budgetvarning ger bara en avisering. En strikt budget blockerar anrop om saldot är för lågt, priser saknas eller kostnadstaket inte har verifierats. Ange dagsgränsen per valuta och UTC-förskjutning. En strikt budget reserverar maximal kostnad för debiterbara in- och utdata före varje försök, även vid omförsök. Den blockerar även anrop om valutan inte täcks eller saldot är okänt.
- **Högsta debiterbara indata per modell (Token)** Ange gränsen per anrop som leverantören bekräftat, inklusive meddelanden, verktyg och cache.
- **Behöver kontrolleras → Verifiera kostnad** Använd leverantörens faktura. Ange inte 0 för okända kostnader. Utelämna nycklar och meddelandeinnehåll. Om reservationen överskrids ska du verifiera kostnaden under ”Avräknad” innan du skickar fler anrop.

> Efter uppgradering från v0.5.16 går det att visa de gamla förfrågningsdetaljer som har behållits, men de räknas inte in i användningssammanställningen. Kontrollera historiska kostnader mot leverantörens faktura.

## 20. Preferenser

Under Preferenser hittar du Om och Sök efter uppdateringar.

**Preferenser → LAN-tjänst** · Avstängd som standard. Anslut via HTTPS efter aktivering. Aktivera endast i betrodda nätverk. Inloggade kan redigera projekt, starta uppgifter och använda konfigurerade betalmodeller.

Som standard försöker den lokala tjänsten först använda port 7861 och LAN-tjänsten port 7862. Om den föredragna porten används eller är reserverad av systemet väljer tjänsten automatiskt en ledig port och visar både den föredragna och den faktiska adressen. Inställningarna ändras inte. Nästa gång tjänsten startar provar den den föredragna porten först. Du hittar den aktuella HTTPS-adressen i inställningarna för LAN-tjänsten.

Om den tidigare adressen slutar fungera efter ett nätverksbyte bekräftar du den föreslagna lokala IPv4-adressen och klickar sedan på ”Tillämpa”. Lämna lösenordsfältet tomt för att behålla det nuvarande lösenordet.

- Tillåt LAN-åtkomst → LAN IPv4 → Port (7862) → Lösenord (Minst 12 tecken) → Tillämpa
- `https://192.168.1.10:7862` · Användarnamn `rt` · Kontrollera det självsignerade certifikatets SHA-256-fingeravtryck före inloggning.
- Styrs av miljövariabler · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Minst 12 tecken)
- **Välj fil** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Sökväg → Direktläsning utan uppladdning. Välj huvudpaketet och delarna tillsammans.
  - LAN → HTTPS

Programspråket följer som standard systemet. I preferenserna kan du byta språk för gränssnittet, hela uppsättningen prompter och nyskapade analysbeskrivningar. Nya projekt får programspråket som standardmålspråk, och du kan välja ett annat i preferenserna eller när du skapar projektet. Befintliga projekt behåller sitt fasta mål. Att byta språk skriver inte om spelöversättningar, tidigare analyser eller pågående uppgifter. Nästa schemalagda uppgift använder det programspråk som gäller när den startar.

Preferenser sparas automatiskt. Om sparandet misslyckas kan du klicka på ”Försök spara igen”. Migrering av datamappen kräver fortfarande separat bekräftelse.

Om du uppgraderar från en äldre version på ett system som inte är på kinesiska bör du först kontrollera programspråket. Äldre egna mallar för förenklad kinesiska ligger kvar under förenklad kinesiska. Vill du fortsätta använda dem byter du tillbaka till förenklad kinesiska, eller kopierar dem till ett utkast för det aktuella språket under Promptinställningar, kontrollerar dem och sparar.

Efter en uppgradering kan du välja ”Håll den ursprungliga konfigurationen” eller ”Öppna inställningsguiden”. Om du håller den ursprungliga konfigurationen slås inte automatisk säkerhetskopiering av originalspelet på.

Antalet dagar som loggar sparas ändrar du under ”Programlogg → Logginställningar”.

## 21. Projektspråk

När du öppnar ett äldre projekt för första gången kontrollerar du målspråk och skrivlager. En bekräftelse av språket konverterar inga översättningar. Förhandsgranska de berörda posterna innan du väljer om de ska migreras, arkiveras eller återställas.

Att rätta det igenkända källspråket ändrar inte översättningsmålet. Versionsuppdateringar, reparationer och importerade projektpaket behåller projektets ursprungliga mål. Import mellan projekt fungerar bara mellan projekt med samma mål, och förenklad och traditionell kinesiska kan inte importeras direkt till varandra. Om ett äldre projekt har ett översättningslager som inte känns igen, säkerhetskopiera först och kontrollera sedan språket i de befintliga översättningarna i panelen för projektspråk. En bekräftelse konverterar inte befintliga översättningar.

### Läge för källspråk

Automatisk igenkänning → Ange manuellt / Okänd (försiktig)

Ny igenkänning uppdaterar bara offline-resultaten och underlaget. Manuellt låsta språk och åsidosättningar behålls, och påverkan förhandsgranskas innan du ändrar läge eller språk.

Manuella åsidosättningar för enskilda rader går före dem för filer och scener. Därefter används projektinställningarna eller den lokala automatiska igenkänningen.

### Aktivt skrivlager

Det aktiva lagret är skiftlägeskänsligt. Skrivskyddade äldre lager kan granskas och migreras, och inaktiva lager kan förhandsgranskas för arkivering och återställning.

- Fyller endast på oöversatta poster i det aktiva lagret och skriver inte över befintliga översättningar eller manuella kopplingar. Poster som bara finns i källagret och ursprungliga filer i lager som inte är mål förblir skrivskyddade.
- Arkivering flyttar bara bekräftade äldre rader från inaktiva lager ut ur huvudtabellen och sparar en fullständig återställningsögonblicksbild. Det aktiva lagret skrivs inte om, och en vanlig omskanning arkiverar aldrig.
- Återställning återför ursprungliga ID, mallar, översättningar, manuella bekräftelser och kopplingsreferenser exakt som de såg ut i batchens ögonblicksbild. Data som lagts till senare skrivs inte över.

## 22. Projektöversikt

Öppna Uppgiftscenter från sidofältet på startsidan. Byt tema på flikraden och gå till Preferenser för att se versionsnumret och söka efter uppdateringar.

Kontroller före översättning → Granskning av namnkopplingar / Granskning av inbäddad text

Kontrollera först namn, termer och stil, och översätt sedan gränssnitt och dialoger i omgångar. Kontrollera teckensnitt, variabler och märken före export. Packa upp det exporterade spelet och testa menyer, sparfiler och förgreningar i själva spelet.

### Uppgiftscenter

I ett projekt öppnar du Uppgiftscenter från det övre fältet. Alternativet finns inte i projektets sidofält. Bakgrundsuppgifter fortsätter även om du går tillbaka till startsidan eller stänger en projektflik.

Äldre uppgifter som säkert kan kopplas till ett projekt visas i skrivskyddat läge i det projektet. Poster som inte säkert kan kopplas till ett projekt hittar du i Uppgiftscenter på startsidan.

För mätbara steg visas den bearbetade mängden och totalen ovanför den gemensamma förloppsindikatorn, till exempel `12/30` eller `80/200 MiB`.

Loggen under förloppsindikatorn visar steg, batcher och resultat med tidsstämplar. Appen avvisar nya uppgifter och vanliga ändringar som krockar med en pågående uppgift. Medan modellen översätter kan du spara översättningar manuellt. Destruktiva åtgärder som att rensa alla berörda översättningar på en gång är blockerade. Försök igen när den pågående uppgiften är avslutad.

När du stänger webbläsaren fortsätter uppgifterna så länge bakgrundstjänsten körs. Öppna gränssnittet igen för att se förloppet. Om du avslutar tjänsten avbryts uppgifterna.

Efter ett fel eller ett avbrott kontrollerar du först den ursprungliga uppgiften i uppgiftscentret. Om den går att köra igen bearbetas bara poster som inte slutförts inom det ursprungliga omfånget. Om omfånget inte kan bekräftas går du tillbaka till sidan och väljer på nytt. Förfrågningar som redan har skickats kan fortfarande debiteras.

### Användningsstatistik

Loggar över modellanrop sparas lokalt i app.db. De senaste cirka 500 förfrågningsdetaljerna kan innehålla speltext och översättningar, så dela dem försiktigt. Om du rensar detaljerna tas förfrågningar och svar för alla projekt bort, men användningssammanställningen behålls.

### Vanliga frågor

- **Projektlistan är tom efter en uppgradering.** Kontrollera först datamappen och externa diskar under ”Sökvägsinställningar”. Behåll både den gamla och den nya katalogen, bekräfta var de gamla projekten ligger och migrera sedan. Skriv inte över den ursprungliga datan med en tom katalog.
- **Det finns översättningar, men exporten visar källtexten.** Jämför det aktiva lagret med språkidentifikatorn i skripten under ”Projektspråk”, var uppmärksam på versaler och gemener, och kontrollera sedan poster som inte har lokaliserats samt varningar om variabler och märken. Säkerhetskopiera och förhandsgranska de berörda posterna först, så att du slipper betala för samma översättning igen.
- **Den gamla uppgiften har ingen knapp för nytt försök.** När den ursprungliga uppgiftens omfång saknas, när projektets innehåll har ändrats eller när det inte finns något kvar att komplettera, kontrollerar du först de sparade resultaten och går sedan tillbaka till sidan och väljer de poster som fortfarande behöver översättas.
