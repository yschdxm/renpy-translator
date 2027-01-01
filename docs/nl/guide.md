# Vertaalhulpmiddel voor Ren'Py · Gebruikershandleiding

[README](README.md) · [Downloaden](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

**Importeren**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

Een ZIP kan mappen, een ingesloten ZIP met het spel of een APK met RPA-bestanden bevatten. Je kunt ook losse RPA-bestanden samen met het hoofdpakket selecteren. Pak bij meerdere spellen of platforms de buitenste ZIP uit en kies één editie.

Origineel pakket van dezelfde versie voor het doelplatform (optioneel) · ZIP / APK / XAPK / APKS

**Exporteren**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimenteel)

Importeer een gamemap of ZIP-bestand in een lokaal project met de Ren'Py-vertaaltool, controleer de vertalingen en exporteer een speelbare kopie om te testen.

> Importeer alleen games die je vertrouwt en mag verwerken. Verzoeken aan het model kunnen brontekst, vertalingen en context bevatten. Er kunnen kosten aan verbonden zijn. Begin met een kleine proefvertaling.

Modelinstellingen → Nieuw project → Namen en personages → UI-strings → Dialoog → Lettertype-instellingen → Spel exporteren

## 1. Modelinstellingen

Startpagina → Instellingen → Modelinstellingen

![Modelinstellingen](../screenshots/07-settings.png)

Kies een aanbieder of vul een aangepaste compatibele interface in, voer de sleutel en de model-ID in en controleer het contextvenster en de maximale uitvoerlengte. Test de verbinding, sla de configuratie op en activeer haar.

Klik op ‘Modellenlijst ophalen’ om online de modellen te lezen die het huidige account kan gebruiken en ze toe te voegen aan de keuzelijst. Deze actie leest alleen de modelcatalogus en verstuurt geen te vertalen inhoud. Bij platforms met veel modellen, zoals SiliconFlow en OpenRouter, kun je de lijst online ophalen en daarna een model kiezen. Kies je ‘Aangepaste OpenAI-compatibele interface’, dan kun je de Base URL en de model-ID handmatig invullen, zodat bijzondere gateways blijven werken.

- **Contextvenster** De totale venstercapaciteit die de modeldienst werkelijk biedt (1 K = 1.024 tokens, 1 M = 1.048.576 tokens); vul bij een lokaal model de werkelijk geladen waarde in.
- **Maximale uitvoerlengte** Het maximale aantal uitvoertokens per verzoek (inclusief het denkverbruik dat de provider meetelt voor het quotum). Dit bepaalt de bovengrens en de dynamische batchgrootte.
- De denkinhoud telt mee in de maximale uitvoerlengte; alle vertaal- en controlefuncties gebruiken deze instelling.

In de geavanceerde instellingen kun je de temperatuur en de denkmodus aanpassen. Expliciete cache staat standaard uit en is alleen bij een deel van de combinaties van serviceadres en model beschikbaar. Cache-schrijfacties of opslag kunnen kosten met zich meebrengen.

Controleer na een wissel van aanbieder of model de capaciteit en de tarieven opnieuw. Bij modellen uit oudere versies wordt het contextvenster van K omgezet naar tokens. In oudere versies stond 1000 voor ‘geen uitvoerlimiet opgegeven’; na de upgrade blijft dat veld leeg en moet je de werkelijke capaciteit invullen. In de nieuwe configuratie kun je 1000 gewoon opgeven.

De geactiveerde configuratie geldt voor alle projecten. Zie hoofdstuk 2 voor de SDK en de gegevensmap, hoofdstuk 16 voor MCP-integratie en hoofdstuk 19 voor de gebruiksstatistieken.

## 2. Padinstellingen

![Padinstellingen](../screenshots/11-paths.png)

### Ren'Py-SDK

Bij het maken, bijwerken en exporteren van projecten wordt de SDK exact afgestemd op de versie van de game-engine; ontbreekt die exacte versie, dan wordt hij automatisch gedownload. Is de exacte versie niet te krijgen, dan valt de app terug op de nieuwste versie uit dezelfde hoofdversie en vermeldt dat in het taaklogboek. De SDK staat vast in de map tools/ van de gegevensmap.

### Gegevensmap

Hier staan projecten, configuratie, logboeken, exportbestanden enzovoort. Wacht met migreren tot de taken klaar zijn, bewaar een volledige kopie en kies een lege map. Sluit de service niet af tijdens de migratie. Een verhuizing van de externe back-uplocatie van het originele spel verplaatst de oude back-ups niet.

Exporteer vóór een upgrade van de app eerst een projectpakket, sluit de achtergronddienst af en kopieer daarna de volledige gegevensmap. Bewaar ook de externe spelback-up apart. Wil je terugvallen op de oude versie, open dan met het oude programma de kopie van vóór de upgrade en bewaar de vertalingen die de nieuwe versie heeft gemaakt apart.

> Bewaar vóór de migratie een volledige back-up buiten de oude en de nieuwe map en reserveer extra ruimte voor de hele dataset. Het programma kopieert en controleert eerst de bestanden en ruimt de consistente oude kopie pas op nadat de wissel is geslaagd. Voor het upgraden van de app zelf hoef je niets handmatig te migreren.

## 3. Projectbeheer

![Projectbeheer](../screenshots/01-projects.png)

Sla wijzigingen op en sluit de projecttabbladen in alle vensters voordat je het project herstelt of bijwerkt.

Op de startpagina beheer je projecten, stel je modellen in en bekijk je het gebruik en de app-logboeken. Vanuit de projectbibliotheek op de startpagina kun je meerdere projecten tegelijk openen. Je werkt aan elk project op een eigen tabblad.

Wil je twee projecten naast elkaar zien, sleep dan een tabblad uit het venster. Als het nieuwe venster niet opengaat, blijft het oorspronkelijke tabblad open. Tijdens het slepen volgt het tabblad de muisaanwijzer.

Projecten gebruiken standaard het algemene model. Kies eventueel een andere configuratie onder ‘Vertaalmodus’ in het project. Als u deze verwijdert, kiest u een nieuwe voordat u weer aanvragen verzendt.

Sleep het projecttabblad naar de tabbladbalk van een ander venster om het daarheen te verplaatsen. Een extra venster sluit automatisch zodra je het laatste tabblad verplaatst of sluit. Lokale concepten worden automatisch bewaard. Kies Opslaan om de wijzigingen in het project toe te passen. Kies Concept · Exporteren in de projectbibliotheek om ook concepten op te halen die u bij het verwijderen van een project hebt bewaard. Via LAN blijven concepten alleen in de huidige browsersessie staan.

Het projectpakket bewaart het vertaalwerk, de back-up van het originele spel dient om te herstellen of een nieuw project te maken, en het geëxporteerde spel is om te testen. De drie kunnen elkaar niet vervangen.

### Nieuw project

![Nieuw project](../screenshots/08-new-project.png)

Bij een nieuw project kies je één van de 41 doeltalen. De standaard doeltaal volgt de interfacetaal; je kunt die ook in de voorkeuren instellen. Wil je naar een andere taal vertalen, maak dan een nieuw project met het originele spel.

Kies de hoofdmap van het originele spel met een submap `game/`, een ZIP of de back-up van het originele spel. Een bestaand projectpakket kun je in de projectbibliotheek importeren. Bij het aanmaken pakt het programma zo nodig `.rpa` uit, roept het unrpyc aan voor `.rpyc`-bestanden zonder broncode, genereert het met de Ren'Py-SDK de vertaaltemplates en importeert het die in SQLite. Het Windows-pakket bevat de decompilatiecomponenten.

Als er tijdens het aanmaken of bijwerken van een project op de achtergrond bestaande vertalingen worden gevonden, verschijnt opnieuw een bevestigingsvenster.

Bij het maken of bijwerken van een project herkent de app gangbare alternatieve namen voor alle 41 doeltalen. Zo staan `chinese` en `schinese` voor vereenvoudigd Chinees. Bij één duidelijk herkende doelvertaling biedt ‘Bestaande vertalingen gevonden’ de opties **Bestaande vertalingen importeren**, **Vertaling verwijderen en opnieuw vertalen** en **Annuleren**.

Zijn er meerdere vertalingen, bekijk dan het voorbeeld, vink de gewenste vertalingen aan en klik op **Geselecteerde vertalingen importeren**. Bevestig bij een regionale variant of onbekende taalcode eerst dat de vertaling voor de huidige doeltaal mag worden gebruikt. Is er geen duidelijke overeenkomst, kies dan **Import overslaan**. Ontbreekt de brontekst in de opmerkingen, dan herstelt de app de vertalingen van dialogen die overeenkomen met de spelsjablonen.

Verwijderen kan alleen als de map duidelijk bij de doelvertaling hoort. Alleen die vertaling verdwijnt uit de spelkopie en de sjablonen worden opnieuw aangemaakt. Het originele spel, andere taalversies en handmatige vertalingen in het project blijven intact. Er worden geen betaalde verzoeken automatisch verzonden.

De herkende brontaal corrigeren verandert de doeltaal niet. Versie-updates, herstel en het importeren van een projectpakket houden de oorspronkelijke doeltaal van het project aan. Importeren uit een ander project kan alleen bij projecten met dezelfde doeltaal; vereenvoudigd en traditioneel Chinees kunnen niet rechtstreeks in elkaar worden geïmporteerd. Kom je bij een oud project een vertaallaag tegen die niet herkend kan worden, maak dan eerst een back-up en controleer in het projecttaalpaneel de taal van de bestaande vertalingen. Bevestigen zet bestaande vertalingen niet om.

### Spelback-ups

‘Spelback-ups’ bewaart de oorspronkelijke spelbestanden van vóór de bewerking. ‘Projectpakket exporteren’ bewaart het vertaalproject; de back-up van het originele spel wordt niet met het projectpakket geëxporteerd.
Bij het aanmaken en bijwerken kun je de back-up afzonderlijk in- of uitschakelen. De back-up is een ongecomprimeerde ZIP van ongeveer de grootte van het spel; voor een geüploade ZIP is bovendien tijdelijke ruimte nodig om uit te pakken.
De standaardlocatie is `backups/originals` in de gegevensmap; je kunt ook een externe map kiezen. Een verhuizing verplaatst bestaande externe back-ups niet.
Van hetzelfde archief wordt maar één kopie bewaard. Is het aanmaken of bijwerken niet afgerond, dan vind je de voltooide back-ups bij ‘Niet gekoppeld’.

- Bij een oud project kun je op ‘Back-up maken voor het project’ klikken, het project selecteren en de map of ZIP van het originele spel met dezelfde versie aanleveren.
- ‘Project herstellen’ selecteert bij voorkeur de gekoppelde back-up en controleert de SHA-256-checksum vóór gebruik. Je kunt ook ‘Project maken van back-up’ kiezen. Bij het controleren en uitpakken van de back-up ziet u de verwerkte en totale hoeveelheid gegevens.
- Bij het verwijderen van een project blijft de back-up van het originele spel behouden. Standaard worden de twee meest recente versies bewaard; oudere versies worden gemarkeerd als ‘Op te ruimen geschiedenis’. Controleer vóór het opruimen alle gekoppelde items, vink ze aan en bevestig het verwijderen. Het verwijderen van de back-up van het originele spel verwijdert geen vertalingen.
- Mislukt de controle van de back-up, dan kun je het originele spel opnieuw aanleveren. Bevat de back-upbron symlinks of mapkoppelingen, bewaar dan zelf het origineel en sla deze back-up over.

### Projectbeheer

Achtergrondtaken gaan door als je teruggaat naar de startpagina of een projecttabblad sluit. Sla je wijzigingen op en sluit het tabblad van het project voordat je het project bijwerkt, hernoemt of verwijdert.

| Knop | Toelichting |
|---|---|
| Openen | Opent het project op een eigen tabblad of gaat naar het bestaande tabblad |
| Hernoemen | Projectnaam wijzigen; de doeltaal verandert niet |
| Versie bijwerken | Werk het project ter plekke bij zodra er een nieuwe versie van het spel is (zie hoofdstuk 12) |
| Project herstellen | Werk oude projecten na een upgrade van de app bij met het originele spel; de bestaande vertaalgegevens blijven behouden |
| Exporteren | Projectpakket exporteren (voor back-up of migratie; gebruik op een andere machine ‘Project importeren’) |
| Verwijderen | Projectgegevens verwijderen (het originele spel blijft ongewijzigd) |

## 4. Namen en personages

![Namen en personages](../screenshots/02-names.png)

Naamvertaling en personageanalyse gebruiken projecttermen uit dialogen en UI-strings. Alleen de ingebouwde referentie voor UI-strings wordt overgeslagen.

Naam- en personageanalyse kun je stapsgewijs aanvullen; je hoeft niet alles af te ronden om te vertalen. Stel bij voorkeur eerst de vertaalnamen van de hoofdpersonages vast, dat beperkt inconsistentie in namen.

- **Personages in batches verwerken**  Vink de personages aan die je wilt verwerken, klik bovenaan op ‘Selectie vertalen (aantal)’ en kies voor vertalen en analyseren, alleen namen vertalen of alleen analyseren. Het selectievakje in de kop wisselt alleen deze pagina; met het keuzemenu ernaast kun je ‘Alle filterresultaten selecteren’. Personages zonder weergavenaam doen niet mee met aanvinken. Bij het wisselen van pagina blijft de selectie behouden; pas je de zoekopdracht of het filter aan, dan wordt de selectie gewist. Klik op ‘Selectie opheffen’ of druk op Esc om het volledige menu terug te krijgen. Batchacties vullen alleen ontbrekende items aan; ingevulde vertaalnamen, de instelling om oorspronkelijke namen te behouden en bestaande profielen blijven behouden.

- **Vertaling wissen**  Wist de vertaalnamen van de geselecteerde personages, inclusief handmatige vertalingen. De schakelaar voor oorspronkelijke namen, de analyse en bestaande dialoogvertalingen blijven ongewijzigd.
- **Analyse wissen**  Wist de analyseprofielen van de geselecteerde personages. Vertaalnamen en bestaande dialoogvertalingen blijven ongewijzigd.

Selecteer alle leden van een groep met gelijke namen voordat je de vertaling wist.

**Mogelijke notitie**　Filter opgeslagen namen om uitleg over variabelen te controleren. Nieuwe gemarkeerde namen worden niet opgeslagen of automatisch opnieuw vertaald.

**Vertaalcontrole**　Onder ‘Namen en personages’, ‘UI-strings’ en ‘Dialoog’ worden alleen vertaalde items gecontroleerd. ‘Overzicht’ toont hoeveel items aandacht vragen. Pas de vertaling aan en sla deze op. Waarschuwingen en informatieve meldingen kun je negeren, fouten niet. Na een wijziging in de bron of vertaling volgt een nieuwe controle. Selecteer de items en bevestig ‘Opnieuw vertalen met AI’. Hiermee maak je alleen een concept. Dit kan geld kosten. Vóór de export volgt een laatste veiligheidscontrole.

### Oorspronkelijke naam behouden

Ingevulde vertaalnamen blijven behouden. Gekoppelde dialogen en strings volgen de schakelaar. Bij oude projecten kun je de koppelingen bevestigen in ‘Controle van naamkoppelingen’.

Nieuw vertaalde dialogen en UI-strings worden gekoppeld aan namen die eenduidig te herkennen zijn. Wijzig je een vertaalnaam of zet je de schakelaar om, dan verandert de gekoppelde tekst mee. Maak je op een bepaalde plek handmatig van een naam een bijnaam, dan kan die plek een eigen schrijfwijze behouden. Een al geëxporteerd spel moet je opnieuw exporteren om de wijziging te zien.

Vertaalnaam is gelijk aan de oorspronkelijke naam → Oude versie omzetten met behoud van de oorspronkelijke naam

Vink na het filteren alleen de personages aan die je wilt omzetten en laat handmatige gelijke waarden die je wilt behouden buiten de selectie. Na bevestiging worden deze gelijke waarden gewist, wordt de schakelaar voor oorspronkelijke namen ingeschakeld en worden de bestaande vertalingen in het hele project gekoppeld.

### Controle van naamkoppelingen

Standaard filtert de app gewone woorden in kleine letters zoals `you` en `woman` weg voordat hij controleert op dubbele namen. Bij schriften zonder hoofdletters en kleine letters kijkt de app naar aanspreekvormen en woordgrenzen in de taal.

Een algemene aanduiding die alleen in de vertaling voorkomt, leidt standaard niet tot een regelcontrole. De app bekijkt ook de tekst erna om voornaamwoorden aan het begin van een zin te herkennen. Is de aanduiding de naam van een personage, markeer deze dan als eigennaam.

Sommige omschrijvingen, beroepen en medialabels die alleen in de vertaling voorkomen, worden per personage gegroepeerd. Bekijk de voorbeelden en bevestig de automatische modus om elke regel te controleren. Filter openstaande regels op personage. Bij een eenduidige vertaling kan de app een koppeling voorstellen voor gewone woorden of een verschil in hoofdletters in het lidwoord. Controleer het voorstel voor bevestiging. Bekende namen die alleen in de vertaling voorkomen, worden ter controle oranje gemarkeerd.

Bij het zoeken naar mogelijke nieuwe namen filtert de app veelgebruikte functiewoorden, uitroepen in hoofdletters en algemene labels weg. Bij Duits en bij schriften zonder onderscheid tussen hoofdletters en kleine letters gaat de app niet af op hoofdletters om namen te herkennen. Onder ‘Personages en aanspreekvormen’ onderscheidt de app op basis van de brontaal beroepsnamen van andere aanspreekvormen en algemene labels. Voornaamwoorden en groepsaanduidingen tellen niet als beroepen.

Vanuit het overzicht ga je rechtstreeks naar de items die beoordeeld moeten worden. Halen meerdere personages hun naam uit dezelfde variabele, dan kun je bij ‘Personages en aanspreekvormen’ aangeven wiens vertaalnaam in de tekst wordt gebruikt; de personages blijven afzonderlijk.

1. Kies bij **Direct koppelbaar** links een zin; rechts zie je de brontekst, de huidige vertaling en het effect van de koppeling. Na bevestiging ga je automatisch naar de volgende.
2. Bekijk bij **Te beoordelen** de reden en de context. Verwijst de naam echt naar een personage, klik dan op **Handmatig koppelen**, kies het personage en vul de naam in die daadwerkelijk in de zin voorkomt. Alleen als hetzelfde fragment meerdere keren voorkomt, hoef je te kiezen welke plek het is. Opslaan vervangt alle koppelingen van deze regel. Bij gewone woorden of bijnamen die je niet wilt koppelen, klik je op **Deze regel negeren**.
3. **Negeren aanbevolen** toont alle items die de AI met hoge zekerheid als gewoon woord, voornaamwoord of weglating heeft beoordeeld. Vink je ze aan, dan kun je op **Selectie negeren** klikken. **Er is een conflict** toont de vermoedelijke verkeerde vertalingen of ongeldige koppelingen; die moet je controleren voordat je beslist.
4. **Andere aanwijzingen** bevat tekst die niet aan een bekend personage is gekoppeld. Bij **Verwerkt** kun je gekoppelde en genegeerde zinnen controleren; ontkoppelen en negeren herstelt de opgeslagen vertaling.

Vink bij ‘Verwerkt’ items over pagina's heen aan en klik op ‘Selectie ongedaan maken’ om de koppelingen op te heffen en de opgeslagen vertalingen te herstellen; de vertaalnamen in de personagetabel veranderen niet.

Filter bij **Verwerkt** op **Genegeerd**, selecteer zinnen en klik op **Negeren ongedaan maken**. Als de oorspronkelijke koppeling nog geldig is en de tekst niet is veranderd, wordt die koppeling hersteld. Heeft de oude versie geen koppelingen bewaard, is het personage ongeldig of is de tekst gewijzigd, dan blijft de huidige tekst behouden en wordt er opnieuw gekoppeld.

Vinkjes aan het begin van een regel blijven over pagina's heen behouden. Het selectievakje in de kop wisselt alleen deze pagina; met ‘Alle filterresultaten selecteren’ ernaast dek je alle pagina's af. Controleer vóór het starten van een AI-controle het aantal aangeboden items, de verwerking van bestaande resultaten en het tokenbudget in de geavanceerde opties. De naamcontrole kan alleen suggesties maken of resultaten die aan de voorwaarden voldoen automatisch toepassen. Maak je een batch ongedaan, dan blijven wijzigingen van daarna behouden.

- Alleen suggesties genereren
- Gebalanceerd (aanbevolen) · Resultaten met hoge zekerheid worden automatisch toegepast; de rest blijft een suggestie of wacht op handmatige bevestiging.
- Automatisch toepassen · Past binnen de veiligheidsgrenzen zo veel mogelijk automatisch toe; de batches blijven ongedaan te maken.

Controleer na een fout of onderbreking eerst de oorspronkelijke taak in het takencentrum. Kan de taak opnieuw worden geprobeerd, dan worden alleen de onvoltooide items binnen het oorspronkelijke bereik aangevuld. Kan het bereik niet worden vastgesteld, ga dan terug naar de oorspronkelijke pagina en kies opnieuw. Verzonden verzoeken kunnen nog steeds in rekening worden gebracht.

## 5. UI-strings

![UI-strings](../screenshots/03-strings.png)

Vertaling starten → Alle onvertaalde tekst vertalen / Huidig filter vertalen / Deze pagina vertalen

- **Klik in de tabel op de vertaling om een bewerkingsvenster met meerdere regels te openen**; je kunt tegelijk de brontekst bekijken. Enter voegt een regel toe, klik op Opslaan of druk op Ctrl/⌘+Enter om op te slaan. Als opslaan mislukt, blijft je concept behouden; met Annuleren verwerp je deze bewerking.
- **Meerdere selecteren, vertalen en wissen**  Vinkjes aan het begin van een regel blijven over pagina's heen behouden. Het selectievakje in de kop wisselt alleen deze pagina; met ‘Alle filterresultaten selecteren’ ernaast dek je alle pagina's af. Klik op ‘Selectie vertalen’ en bevestig; dan worden alleen de onvertaalde items uit de selectie vertaald en blijven bestaande vertalingen behouden. Wil je opnieuw vertalen, controleer dan eerst het selectiebereik en klik daarna op ‘Geselecteerde vertalingen wissen’ en bevestig.
- **Vertalingen zoeken en vervangen**: in alle pagina's van het huidige filter wordt de vertaling letterlijk en met onderscheid tussen hoofdletters vervangen. Bekijk eerst een voorbeeld met het aantal overeenkomsten, het aantal voorkomens en de eerste 30 items met de tekst ervoor en erna, en bevestig daarna de toepassing. De brontekst verandert niet. Verandert de vertaling na het voorbeeld, dan moet je het voorbeeld opnieuw bekijken. Bij het vervangen wordt gezocht op variabelen en labels in de vertaling; controleer dus het voorbeeld.
- Per regel kun je met ‘AI-vertaling’ één item opnieuw vertalen en met ‘Context’ de plek van dat item in de broncode bekijken.

### Controle van ingesloten tekst

Bij het aanmaken van een project toont de taak de voortgang van het scannen van ingesloten tekst en het koppelen van namen. De taak eindigt zodra beide stappen lokaal zijn uitgevoerd zonder een model aan te roepen. Na een versie-update scant de app op de achtergrond met lokale regels de ingesloten tekst, zonder het model aan te roepen. Bekijk de voortgang in het overzicht of open **Controle van ingesloten tekst** vanaf de pagina Strings. Bij oude projecten en projecten waarvan je de broncode handmatig hebt aangepast, kun je op **Opnieuw scannen** klikken.

Als je een ouder project opnieuw hebt gescand, kun je vaste teksten controleren die via meerdere scripts aan de interface worden doorgegeven, zoals de inhoud van sms’jes, antwoordopties en titels van lijsten. Controleer of de tekst op het scherm verschijnt voordat je de extractie toepast. Deze vaste waarden worden alleen aan de vertaaltabel toegevoegd. Laat de doelen van sprongopdrachten, de namen van bronnen en de waarden die de spellogica gebruikt ongewijzigd. Tekst in afbeeldingen wordt niet gescand.

1. Selecteer links tekst; rechts verschijnen automatisch de redenen voor de beoordeling, de context van de broncode en de manier van toepassen. Je kunt filteren op tekst, bestand en type.
2. **Extractie aanbevolen** kun je op basis van de filterresultaten over pagina's heen toevoegen. **Te beoordelen** ondersteunt handmatige verwerking of een AI-voorbeoordeling naar wens. Tekst die alleen voor bronnen of logica dient en als over te slaan is beoordeeld, komt bij **Overslaan aanbevolen**. Bij **Er is een risico** kan tekst zowel voor weergave als voor logica worden gebruikt; controleer de broncode. Na selectie kun je items over pagina's heen overslaan of aan ‘Toe te passen’ toevoegen; bij risico-items krijg je een extra waarschuwing.
3. **Toevoegen aan ‘Toe te passen’** en **Overslaan** worden automatisch opgeslagen. Ga naar **Toe te passen** om de lijst te controleren of items uit de kandidaten te halen. Klik op **Extractie toepassen** om alle items te verwerken die nog toegepast moeten worden, ongeacht het filter. Als de taak slaagt, verschijnen de nieuwe items op de pagina Strings.
4. Bij **Verwerkt** kun je filteren op geëxtraheerd en overgeslagen, en items ook over pagina's heen aanvinken en samen ongedaan maken met **Selectie ongedaan maken**. Extractie ongedaan maken bouwt de vertaaltabel opnieuw op, waarbij bestaande strings en vertalingen behouden blijven. Op andere plekken kan dezelfde tekst nog voorkomen.

Bij een overeenkomst met de vertaaltabel blijft het script ongewijzigd. Vertaalmarkeringen in de broncode en dynamische teksttemplates worden alleen in de exportkopie herschreven. De AI-controle stuurt kandidaten en de bijbehorende broncode mee; het bereik wordt bevestigd voordat ze worden gebruikt.

## 6. Dialoog

![Dialoog](../screenshots/04-dialogue.png)

Kies bij ‘Vertaling starten’ voor deze pagina, de filterresultaten, alle onvertaalde items of opgegeven personages. Vink je items aan, dan vult ‘Selectie vertalen’ alleen de onvertaalde items in de selectie aan. Klik op een vertaling om die handmatig te bewerken en druk op Ctrl/⌘+Enter om op te slaan.

Naam- en personageanalyse kun je stapsgewijs aanvullen; je hoeft niet alles af te ronden om te vertalen. Stel bij voorkeur eerst de vertaalnamen van de hoofdpersonages vast, dat beperkt inconsistentie in namen.

### Vertaalmodus

- Diep · volledig effect: personagekenmerken + termextractie + stijlgids + context (kwaliteit voorop)
- Licht · woordenlijst + namenlijst + alleen vertaaladvies
- Alleen batch · verwerkt alleen de huidige batch en voegt geen extra referenties toe.

### Stijlgids

Open de stijlgids onder ‘Meer’, schrijf de eisen zelf of laat de AI ze maken op basis van een steekproef uit de dialoogregels. Na het opslaan moet je de schakelaar voor de stijlgids onder ‘Fijnafstellen’ aanzetten, anders wordt hij niet met het verzoek meegestuurd.

### Fijnafstellen

- **Aantal referentieregels** Kun je instellen van 0 tot 200. Bij 0 worden geen referentieregels meegestuurd. Bij één regel vertalen worden ervoor en erna maximaal het opgegeven aantal regels meegenomen; bij batch alleen de voorgaande tekst aan het begin van de batch. Bij onvoldoende ruimte wordt het aantal verlaagd.
- **Zinnen per batch** Wordt automatisch aangepast aan het contextvenster, de uitvoerlimiet en de werkelijke tekstlengte.

- **Context**: bekijk het scriptlabel en de context rond die regel om de toon te beoordelen

Kies je ‘Stoppen na de huidige batch’, dan wacht de app tot de verzonden verzoeken terug zijn en slaat de resultaten op, zonder nieuwe batches of nieuwe pogingen te starten. Met ‘Nu afbreken’ worden lopende verzoeken verbroken, maar de provider kan ze nog steeds in rekening brengen.

Controleer na een fout of onderbreking eerst de oorspronkelijke taak in het takencentrum. Kan de taak opnieuw worden geprobeerd, dan worden alleen de onvoltooide items binnen het oorspronkelijke bereik aangevuld. Kan het bereik niet worden vastgesteld, ga dan terug naar de oorspronkelijke pagina en kies opnieuw. Verzonden verzoeken kunnen nog steeds in rekening worden gebracht.

Als de antwoordstream tijdens het in batches vertalen van dialogen of interfacetekst wegvalt, probeert de app het automatisch opnieuw. Per verzoek zijn er in totaal maximaal 3 pogingen, die elk kosten kunnen opleveren. Bij een time-out voor het eerste antwoord of de verdere uitvoer stopt de taak.

## 7. Woordenlijst

![Woordenlijst](../screenshots/05-glossary.png)

Schakel je de woordenlijst in, dan kunnen de bijbehorende termen als referentie dienen bij latere vertalingen. Een term wijzigen herschrijft bestaande vertalingen niet.

- **Toevoegen**　Brontekst (verplicht) · Vertaling · Tekstbron (Dialoog / UI-strings / Niet opgegeven)
- **Invoermethode**　AI / Handmatig / Importeren / Naamcontrole
- **Zoeken**: zoek vaag in brontekst en vertaling; klik op de kolomkoppen ‘Brontekst’, ‘Vertaling’, ‘Invoermethode’ en ‘Aangemaakt op’ om te sorteren
- **Klik op de vertaling om te bewerken**: vind je een term die de AI niet goed vertaalt, klik er dan op en pas hem aan; volgende vertalingen gebruiken hem meteen
- **Verwijderen**: met een tweede bevestiging

Vinkjes aan het begin van een regel blijven over pagina's heen behouden. Het selectievakje in de kop wisselt alleen deze pagina; met ‘Alle filterresultaten selecteren’ ernaast dek je alle pagina's af.

- **Geselecteerde vertalingen wissen**　Alleen de geselecteerde vertalingen worden gewist. De brontekst, tekstbron en invoermethode blijven behouden.
- **Geselecteerde items verwijderen**  Verwijdert de geselecteerde items en hun vertalingen definitief. Deze actie kan niet ongedaan worden gemaakt.

## 8. Export / import

De werkbalken van de vier pagina's Dialoogvertaling, Stringvertaling, Namen vertalen en Woordenlijst hebben allemaal de knoppen **Exporteren** en **Importeren**; de pagina's Dialoog, Strings en Namen hebben daarnaast **Uit een ander project importeren** (zie hieronder).

**Exporteren**: vink de exportinhoud aan (de vier categorieën zijn vrij te combineren; de categorie van de huidige pagina is al aangevinkt), de indeling en de exportkolommen. Het bestand komt in `exports/<projectnaam>/`; in het venster kun je het rechtstreeks downloaden of de map openen:

- **Excel (.xlsx)**: één werkblad per categorie, met vette koppen en een bevroren eerste rij
- **Word (.docx)**: per categorie één sectie met één tabel
- **Vertaald Word-bestand (.docx)**: alleen de brontekst, één regel per item en verder niets; stuur het naar de vertaler en importeer het na vertaling terug (zie Importeren hieronder)
- **Tekst (.txt)**: tekst zonder opmaak per sectie, die je in Kladblok op Windows rechtstreeks kunt openen
- **JSON (.json)**: gestructureerde gegevens die een programma kan verwerken of terug importeren

Op de pagina's Dialoog en Strings kun je ook ‘Alleen huidige filterresultaten’ kiezen; dan wordt geëxporteerd op basis van het huidige filter, personage en zoekopdracht.

**Importeren**: na het kiezen van een bestand wordt het rechtstreeks teruggeschreven en toont de app per categorie hoeveel regels zijn teruggeschreven (ook het aantal niet-overeenkomende regels):

- **JSON** (het formaat dat deze tool exporteert): er wordt op de brontekst gematcht, de volgorde maakt niet uit; alle items met dezelfde brontekst worden teruggeschreven en termen die nog niet in de lijst staan, worden automatisch toegevoegd
- **Vertaald Word-bestand**: de vertaler vervangt elke regel met de brontekst door de vertaling en importeert het bestand terug; de regels komen in volgorde één op één overeen met de items in de database. **Het inhoudstype en het bereik die je bij het importeren kiest, moeten exact gelijk zijn aan die bij het exporteren**; een afwijkend aantal regels geeft een foutmelding. Regels die gelijk zijn aan de brontekst worden als onvertaald beschouwd en overgeslagen. ⚠️ Kies je een verkeerd type of bereik, dan worden vertalingen verkeerd gekoppeld; controleer beide voordat je importeert.

**Uit een ander project importeren** (pagina's Dialoog, Strings en Namen): games uit dezelfde serie of heruitgaven bevatten vaak grote stukken herhaalde tekst, dus je kunt vertalingen die in een ander project al gemaakt zijn rechtstreeks hergebruiken. De werkwijze heeft drie stappen: kies het bronproject en het inhoudstype → bekijk de groepering → bevestig het importeren:

- **Direct importeerbaar**: de items van het huidige project die nog niet vertaald zijn, standaard aangevinkt
- **Conflict**: beide partijen hebben een andere vertaling. Vergelijk ze per item (brontekst / huidige vertaling / vertaling van het bronproject) en kies ‘Uit bron gebruiken’ of ‘Huidige behouden’; er zijn ook batchknoppen
- **Vermoedelijke overeenkomst**: items waarvan de brontekst lijkt maar te veel afwijkt (los van verschillen in variabelenamen en markeringen); de gelijkenis wordt getoond, je moet ze **altijd handmatig bevestigen** en ze worden standaard niet geïmporteerd
- Items met dezelfde vertaling worden automatisch overgeslagen. Importeren gaat in twee stappen: na het voorbeeld geldt dat, als de projectgegevens inmiddels zijn gewijzigd, je het voorbeeld opnieuw moet bekijken en daarna pas bevestigen

## 9. Verhaaltakkenkaart

![Verhaaltakkenkaart](../screenshots/09-story-graph.png)

> ⚠️ **Experimentele functies zijn niet volledig gevalideerd; de juistheid kan niet worden gegarandeerd**: de verhaalgrafiek komt uit de statische analyse van het script plus een AI-samenvatting. Bij complexe games kunnen dynamische sprongen (eventpools, procedurele navigatie enzovoort) alleen met statische middelen worden hersteld, dus **het resultaat kan afwijken van het werkelijke verhaal in het spel** (ontbrekende takken, verkeerd gekoppelde scènes, verkeerd beoordeelde ontknopingen enzovoort). Deze pagina is alleen bedoeld als referentie bij het vertalen; gebruik hem niet als feitelijke bron voor het verhaal.

Het spelscript wordt statisch geanalyseerd en het verhaal wordt als grafiek van scènes neergezet: elke scène is een kaart (AI-samenvatting als titel, scèneminiatuur, personages in beeld en een kleur voor de vertaalvoortgang: groen = volledig vertaald, geel = gedeeltelijk, grijs = onvertaald). De lijnen tussen de kaarten zijn de sprongen in het verhaal.

- **Verhaalgrafiek opbouwen**: statische analyse plus een AI-samenvatting per scène plus het samenstellen van miniaturen; de eerste opbouw duurt langer. **Opnieuw opbouwen** is een volledige herbouw (de AI analyseert opnieuw); **Incrementele update** vult alleen nieuwe inhoud aan, zonder de AI opnieuw te laten lopen
- **Niveau voor niveau uitklappen**: klik op `+` rechts op een kaart om de volgende takken uit te klappen. **Zoek** op titel, samenvatting of label; bij een treffer klapt de grafiek automatisch het kortste pad uit. Kies in de keuzelijst **Ga naar de ontknoping** een ontknoping, dan zoomt de grafiek erheen en klapt het pad uit
- **Filteren op bestand** (alleen filteren). De schakelaar **Onbesliste sprong** bepaalt of de verbindingslijnen van dynamische sprongen worden getoond die de statische analyse niet kan vaststellen
- **Miniatuur wijzigen**: elke scène heeft meerdere kandidaatframes; op de kaart kun je er handmatig een kiezen

**Engine-rendering (experimenteel)**: een schakelaar bovenaan de pagina (gedeeld met de pagina Relatiegrafiek van personages; zet je hem op de ene plek aan, dan geldt hij op beide).

> ⚠️ **Bij engine-rendering wordt de gamecode uitgevoerd**; schakel dit alleen in bij games die je vertrouwt. Bij games met een sterk aangepaste initialisatie kan het renderen mislukken of een onvolledig beeld geven. Een fout wordt **duidelijk gemeld** (geen stille terugval); zet je de schakelaar uit, dan wordt weer Pillow-compositie gebruikt en blijven de overige functies ongewijzigd.

## 10. Relatiegrafiek van personages

![Relatiegrafiek van personages](../screenshots/10-relations.png)

> ⚠️ **Experimentele functies zijn niet volledig gevalideerd; de juistheid kan niet worden gegarandeerd**: de relaties worden door de AI uit de dialoogregels afgeleid en **kunnen afwijken van de werkelijke relaties tussen personages in het spel** (gemiste of verkeerde beoordelingen, scheve standpunten enzovoort); alleen ter referentie.

- **Relatiegrafiek met AI genereren**: de AI leest alle dialoogregels om relaties tussen personages af te leiden en kleurt die volgens de categorielegenda. Je kunt filteren op het label **Factie** en de verbindingslijnen **Samen in beeld** in- of uitschakelen
- **Opnieuw genereren met AI** vervangt het vorige automatische resultaat; **handmatig toegevoegde relaties blijven behouden**
- **Relatie toevoegen** vult handmatig aan. Klik op de avatar van een personage om de personagekaart te openen (illustratie, aantal dialoogregels, relatielijst); de avatar bij de illustratie kun je handmatig uit de kandidaten kiezen
- De schakelaar **Engine-rendering (experimenteel)** wordt gedeeld met de pagina Verhaalgrafiek: staat hij aan, dan worden de illustraties door de engine-sandbox gerenderd. Schakel dit alleen in bij games die je vertrouwt; mislukt het, dan kun je de schakelaar uitzetten.

## 11. Spel exporteren

Als de standaardnaam voor een leeg veld wordt herkend, wordt alleen die naam vertaald. Zelf ingevoerde namen blijven ongewijzigd. Vertaal de standaardnaam en exporteer opnieuw. Bij oudere opgeslagen spellen zonder vastgelegde keuze kan een zelf ingevoerde naam die identiek is aan de standaardnaam ook vertaald worden weergegeven.

- **ZIP met originele structuur**　Bij succes wordt het gelijknamige bestand vervangen.
- **Per platform**　Kies minstens één platform (PC / macOS / Android). Elke batch bewaart de pakketten per platform.
- **Exportcontrole → Exportvoorbeeld**　Automatisch herstel kan vertalingen wijzigen en modelkosten veroorzaken.

Bij het exporteren voor Android tellen downloads mee voor de totale voortgang. Boven de balk staat de hoeveelheid overgedragen gegevens. Als de totale grootte onbekend is, verschijnt alleen de gemeten hoeveelheid gedownloade gegevens zonder percentage. Tijdens het kopiëren, inpakken en controleren van APK-bronnen staat boven dezelfde balk hoeveel gegevens zijn verwerkt. Bij het ondertekenen en controleren van de handtekening wordt de verstreken tijd in seconden weergegeven.

Pak het Android-zipbestand volledig uit en installeer de APK volgens README.txt. Selecteer bij de eerste start de map of alle .rtdata-bestanden tegelijk. De installatiehandleiding en de meldingen in de app over het kiezen van delen gebruiken de doeltaal van het project. Het systeemvenster voor bestandsselectie gebruikt de taal van het apparaat.

![Spel exporteren](../screenshots/06-export.png)

**Conflicten met gelijke namen herzien** · Aangevinkt → Opnieuw vertalen met AI → Bevestigen → Opslaan

Maakt alleen een concept. Er kunnen kosten aan verbonden zijn.

Herzie beschadigde variabelen of labels per item; anders blijft voor die items bij het exporteren de brontekst staan. Botst een vertaling met een gelijknamige term of naam, dan geldt de vertaling van het item.

Vertaalcontrole → Namen / Strings / Dialoog → Vertaling herzien → Opslaan

Brontekst: `%dHP` · Fout `HP` · Vertaling herzien `%d HP`

### Methode voor taalwisseling

- **Standaard doeltaal** Laat het spel de eerste keer in de gekozen taal starten, zonder knop toe te voegen.
- **Zwevende knop**: linksboven in het hoofdmenu en het instellingenscherm verschijnt een versleepbare knop met de oorspronkelijke en de doeltaal, zonder de interface van het spel zelf te wijzigen; de versleepte positie wordt onthouden
- **Ingesloten knop**: voegt de knop toe aan het instellingenscherm van het spel zelf; vindt de app geen plek om de knop in te voegen, dan is deze optie niet beschikbaar
- Heeft het spel een eigen taalknop, dan zijn de standaard doeltaal en de zwevende knop niet beschikbaar. Controleer of je in het oorspronkelijke menu naar de nieuwe vertaling kunt wisselen.

Bij projecten die van een macOS-game afkomstig zijn, kun je **Met macOS-appschil** aanvinken (standaard aangevinkt): na het uitpakken van het exportpakket kun je de `.app` met een dubbelklik starten; vink je dit niet aan, dan bevat het pakket net als de pc-versie alleen het spelproject.

### Export starten

1. Dialoog- en stringvertalingen invullen
2. De `translate python`-overschrijvingsblokken met personagenamen schrijven
3. Via ‘Lettertype-instellingen’ lettertypetoewijzingen toevoegen aan de vertaling
4. Volgens de gekozen methode voor taalwisseling een wisselingang toevoegen

Bij het exporteren wordt op compilatiefouten gecontroleerd. Automatisch herstel kan het model aanroepen, vertalingen herschrijven of problematische ingesloten tekst overslaan. Mislukt het daarna nog, controleer dan de bijbehorende scripts aan de hand van het taaklogboek.

`.rpy`-bestanden die door decompilatie zijn ontstaan, worden automatisch verwijderd; het exportpakket gebruikt de script-bytecode van het spel zelf en de vertaalbestanden worden bij de eerste start door de game-engine gecompileerd. Projecten die met een oudere versie van de app zijn gemaakt, hebben die back-up niet; het exportpakket bevat dan bytecode die de SDK opnieuw heeft gecompileerd. De exportpagina en het taaklogboek vermelden dat.

**ZIP met originele structuur**　De kant-en-klare zip staat in `exports/<projectnaam>/<projectnaam>-translated.zip`; uitpakken en het spel starten. Op de pagina brengt ‘Exportmap openen’ je er rechtstreeks heen.

Bekijk eerst de voorbeelden voor de doeltaal en de meldingen over ontbrekende tekens. Het voorbeeld toont maar een deel van de tekens; controleer na het exporteren in het spel ook de regeleinden, de rechts-naar-links-opmaak, ligaturen, afgeknipte menu's en het terugschakelen naar de oorspronkelijke versie.

## 12. Versie bijwerken / project herstellen

### Versie bijwerken

Sla je wijzigingen op, sluit het projecttabblad en zoek het project in de projectbibliotheek op de startpagina.

Kies de nieuwe versie van het spel (map of zip). Bestaande vertalingen, namen, termen en de stijlgids blijven behouden. Vertaalde tekst wordt automatisch op basis van de brontekst overgenomen, zodat alleen nieuwe of gewijzigde tekst vertaald hoeft te worden. Vóór de update wordt automatisch een back-up gemaakt, die je kunt terugzetten.

Je kunt bijwerken met een versie van hetzelfde spel voor een ander platform. Controleer het projectpakket voordat je het deelt, want het bewaart verwijderde bronteksten en vertalingen. Een vertaling wordt alleen automatisch hersteld als de brontekst terugkeert in dezelfde scripteenheid en taallaag en er precies één overeenkomst is.

Projectbeheer → Updaterapport

### Upgraden en terugvallen

Exporteer vóór een upgrade van de app eerst een projectpakket, sluit de achtergronddienst af en kopieer daarna de volledige gegevensmap. Bewaar ook de externe spelback-up apart. Wil je terugvallen op de oude versie, open dan met het oude programma de kopie van vóór de upgrade en bewaar de vertalingen die de nieuwe versie heeft gemaakt apart.

Bij de installatie kun je de taal handmatig kiezen; de eerste keer volgt die standaard de weergavetaal van Windows en bij geen overeenkomst wordt Engels gebruikt. Bij een upgrade blijft de vorige keuze standaard behouden; bij het verwijderen wordt de taal van de installatie gebruikt. Bij het verwijderen op Windows blijven de gegevens standaard behouden. Bij interactief verwijderen kun je bevestigen dat de appgegevens in de getoonde mappen (inclusief projecten en lokale back-ups) worden verwijderd. Bij stil verwijderen blijven de gegevens altijd behouden.

**Windows · v0.1.0–v0.5.16**  Het verwijderprogramma van Windows verwijdert de hele installatiemap. Bewaar je gegevens en back-ups buiten die map.

Controleer na een upgrade eerst de werkelijke gegevensmap bij ‘Padinstellingen’ en bekijk daarna de vertalingen, het aantal personages en de modelcapaciteit. Zijn personages verdwenen of verschillen de labels van vertaallagen alleen in hoofdletters, bewaar dan zowel de oorspronkelijke database als de kopie van na de upgrade en pauzeer batchschrijfacties.

Controleer bij het eerste openen van een oud project eerst de doeltaal en de schrijflaag. Bevestigen van de taal zet vertalingen niet om. Bekijk eerst een voorbeeld van de betrokken items en beslis daarna of je migreert, archiveert of herstelt.

### Project herstellen

De databasestructuur wordt bij het openen van een project automatisch gemigreerd; het originele spel is daarvoor niet nodig. Een gewone upgrade van de software vraagt geen herstel. Projecten die vóór v0.5.12 zijn aangemaakt of waarvan geen versie is vastgelegd, kunnen de oude bronindeling gebruiken; de overzichtspagina stelt dan een proefrun voor. Kun je het originele spel niet vinden, dan kun je doorgaan met vertalen: exporteer eerst een projectpakket als back-up en exporteer daarna het spel om te testen. De oorspronkelijke bytecode en de indeling van de bronpakketten die in oude projecten niet zijn bewaard, kunnen niet uit de vertaling worden hersteld. Werkt het geëxporteerde spel niet goed, gebruik dan bij voorkeur de gekoppelde back-up, of zoek het originele spel van dezelfde versie terug en herstel daarmee.

Je kunt ook altijd op de projectbeheerpagina bij het betreffende project op ‘Project herstellen’ klikken, of in het overzicht bij ‘Projectacties’ direct op ‘Project herstellen’. Kies de **map of zip van het originele spel**; de versie van het spel mag hetzelfde blijven. Gebruik geen spel dat met deze tool is geëxporteerd. Bestaande vertalingen, namen, termen en de stijlgids blijven behouden; je hoeft geen nieuw project te maken en niet alles opnieuw te vertalen. Herstel deelt de back-up-, overname- en terugvalmechanismen met versie-updates.

## 13. Promptinstellingen

De interfacetaal bepaalt welke set prompts wordt gebruikt. In de werkruimte kun je templates van andere talen bekijken, naar een concept kopiëren, losse templates importeren en exporteren en de geschiedenis per taal bekijken. Controleer vóór het opslaan de bewerkingstaal en het projectbereik. De regels voor de doeltaal worden door alle interfacetalen gedeeld. Van taal wisselen vertaalt of verwijdert bestaande eigen templates niet automatisch.

`[[target_language]]` wordt ingevuld met de doeltaal van het project en `[[target_language_rules]]` met de aparte regels voor die taal. In de categorie ‘Taalregels’ kun je de regels van een taal zoeken, bewerken, vergelijken of herstellen. Het wisselen van de offline voorbeeldtaal geldt alleen voor het voorbeeld en verandert het project niet.

Gebruik je voor het eerst een oude, aangepaste template zonder doelvariabele, dan pauzeert de app en toont ze wat ontbreekt. Je kunt gaan bewerken, alleen voor dit project overschakelen op een kopie van de ingebouwde template, bevestigen dat je de oude wilt blijven gebruiken of annuleren. Blijf je de oude gebruiken, dan blijft de tekst ongewijzigd en worden de ontbrekende variabelen niet automatisch aangevuld. Sla je keuze op en start de actie daarna opnieuw. Na een wijziging van de template of de bron moet je mogelijk opnieuw bevestigen.

Een geplande taak leest de regels uit het project waartoe de taak hoort. Komt de taak een niet-bevestigde template tegen, dan wordt er deze keer geen modelverzoek verstuurd. Bekijk de laatste status in het takencentrum, open het betreffende project en start dezelfde actie handmatig om de template te controleren.

- **Bedrijfstemplates** kun je rechtstreeks bewerken. Zet bij voorkeur eerst de vaste instructies en het uitvoerformaat neer en plaats de referenties en de brontekst achteraan.
- **Protocoltemplates** vragen eerst om een klik op ‘Geavanceerd bewerken ontgrendelen’. Ontbreken er verplichte variabelen of vaste markeringen, herstel die dan volgens de melding en sla daarna op.
- **Alleen-lezen regels** bevatten de tools voor het indienen van batchvertalingen, de tool voor nauwkeurige controle, de bescherming van naammarkeringen en de verbindingstest. Deze kunnen niet door importeren worden overschreven en blijven ongewijzigd bij ‘Standaardwaarden herstellen’.

Klik op ‘Verzoek bekijken’ om de berichten en tools van een samengesteld voorbeeld te zien. Het voorbeeld wordt op deze computer gemaakt, zonder speltekst en zonder verzoek naar het model. De invoerhoeveelheid en de doorlopende gemeenschappelijke prefix worden geschat op basis van twee voorbeelden; kijk voor de werkelijke cachehits en kosten in de gebruiksstatistieken en op de factuur van de aanbieder. Bij vervolgvragen worden tussentijdse modelantwoorden weggelaten.

Vóór het opslaan kun je de verschillen bekijken met de ingebouwde tekst, de globale versie of de projectversie. De geëxporteerde JSON bevat je huidige concept, dus let op eigen inhoud. Bij importeren worden de template-ID en de versie gecontroleerd. Importeren en herstel uit de geschiedenis vervangen alleen de inhoud van het bewerkingsvak; pas na een klik op ‘Opslaan’ wordt het actief. Voor elke template bewaart de app zowel globaal als voor het huidige project de laatste 10 vervangen of gewiste eigen versies; de geschiedenis staat op deze computer. Heeft een ander venster de template gewijzigd of is het project gewisseld, exporteer dan eerst je concept en vernieuw daarna.

- **Globaal (alle projecten)**: geldt voor alle projecten
- **Dit project**: geldt alleen voor het huidige project en gaat voor de globale instellingen (items zonder projectoverschrijving volgen nog steeds de globale instellingen)

### Vaste markeringen

Het wijzigen van het protocol kan de verwerking en de cache beïnvloeden. Bewaar de verplichte variabelen en vaste markeringen voordat je opslaat.

- `[[x]]` **Alleen injectie**: de waarde van x wordt ongewijzigd ingevuld. Is de waarde leeg, dan blijft de plek leeg en wordt de omringende tekst gewoon verstuurd.
- `[[?x]]` markeert een optionele alinea. Is de waarde leeg, dan verdwijnt de hele alinea samen met één lege regel.
- `#` commentaarregel: wordt automatisch verwijderd voordat de prompt naar de AI gaat

Een regeleinde gebruikt het gewone regeleinde uit de template; het label doet niet mee in de opmaak. Klik hieronder op een plaatshouderknop om het label bij de cursor in te voegen. Als je een plaatshouder verwijdert, wordt de bijbehorende inhoud niet meer ingevoegd; let op de meldingen van de conceptcontrole.

## 14. App-logboeken

Startpagina → Instellingen → App-logboeken

Zoek in ‘App-logboeken’ naar logboeken binnen de bewaartermijn en filter op niveau en module. Klik op een gebeurtenis op de tijdlijn of in de lijst voor details. Schakel ‘Nieuwste logboeken volgen’ in om automatisch te vernieuwen.

App-logboeken worden per dag op deze computer bewaard. Standaard 30 dagen; je kunt dat aanpassen in de logboekinstellingen.

Een kortere bewaartermijn verwijdert de verlopen app-logboeken; dit kan niet ongedaan worden gemaakt.

Bekijk in ‘Logboekinstellingen’ de logmap, exporteer een geanonimiseerd diagnostiekpakket of schakel tijdelijk uitgebreide logboeken in. Na een herstart van de service wordt het uitgebreide logboek automatisch uitgeschakeld. Deze schakelaar heeft geen invloed op de registratie van modelaanroepen.

De tijdlijnen van de app- en verzoeklogboeken ondersteunen zoomen met het scrollwiel, slepen om te verschuiven en scrollen met ingedrukte Shift. Gebruik de pijltoetsen om een gebeurtenis te selecteren en klik op ‘Loceren’ om terug te keren naar het geselecteerde item.

## 15. Geplande taken

Laat een taak op een bepaald tijdstip automatisch uitvoeren. Een typisch gebruik is batchvertaling in de goedkope uren van de modeldienst: stel het ’s avonds in en bekijk de volgende dag het resultaat. Maak het aan via ‘Startpagina → Werkstroom → Geplande taken’ in de zijbalk; de parameters zijn hetzelfde als bij een rechtstreekse uitvoering (vertaalbereik, naammodus, exportopties enzovoort) en je geeft een **doelproject** op: op het tijdstip wordt voor dat project zelfstandig een set bronnen opgebouwd, onafhankelijk van het project dat nu in de interface open is.

Als je een project hernoemt, gebruiken de geplande taken de nieuwe projectnaam en worden ze gepauzeerd. Na controle kun je ze weer inschakelen. Als je het project verwijdert, vervallen de planningen. Een nieuw project met dezelfde naam neemt ze niet over.

- **Aftellen**: stel een vertraging in minuten, uren of dagen in; na één uitvoering wordt de taak automatisch uitgeschakeld.
- **Tijdstip**: wordt één keer op het opgegeven tijdstip uitgevoerd, of je stelt **Dagelijks herhalen** in;
- **Tijdsbereik**: wordt elke dag automatisch uitgevoerd binnen het venster HH:MM–HH:MM (mag middernacht overschrijden, bijvoorbeeld 23:00–05:00). **Aan het einde van het venster wordt een lopende taak automatisch geannuleerd** (de huidige batch wordt afgerond); je kunt kiezen voor eenmalig of dagelijks herhalen.

- Een gemist tijdstip of venster wordt **niet ingehaald** (wordt overgeslagen als de computer uit staat of de service niet draait);
- De gestarte taak komt in het takencentrum; voortgang, fouten en bevestigingen worden daar afgehandeld. Taken die handmatige bevestiging vragen, zoals het extraheren van ingesloten tekst, blijven in het takencentrum staan op ‘Wacht op bevestiging’;
- Je kunt 15 soorten taken plannen. Automatisch zoeken naar ingesloten tekst gebruikt alleen lokale regels, zonder het model aan te roepen of om bevestiging te vragen. Alleen de back-up van het oorspronkelijke spel die al aan het doelproject is gekoppeld, wordt gecontroleerd.
- Ondersteunde taaktypen: batchvertaling van dialoog/UI, namen vertalen en personages analyseren (afzonderlijk of samen), spel exporteren, ingesloten tekst extraheren, de herkomst van interfacetekst herbouwen, de verhaal- en relatiegrafiek opbouwen, projectpakketten exporteren, mislukte items opnieuw proberen.

Een geplande taak leest de regels uit het project waartoe de taak hoort. Komt de taak een niet-bevestigde template tegen, dan wordt er deze keer geen modelverzoek verstuurd. Bekijk de laatste status in het takencentrum, open het betreffende project en start dezelfde actie handmatig om de template te controleren.

## 16. MCP-integratie

![MCP-integratie](../screenshots/12-mcp.png)

Schakel dit in op de pagina ‘Instellingen → MCP-integratie’ links. Het eindpunt ziet er zo uit:

```
http://127.0.0.1:7861/mcp/
```

De omgevingsvariabele `PORT` bepaalt de voorkeurspoort van de lokale dienst (standaard 7861). MCP gebruikt de poort waarop de lokale dienst daadwerkelijk luistert. Als het adres verandert, kopieer je de nieuwe MCP-URL met één klik uit de instellingen en werk je de URL bij in je externe clients.

Algemene MCP-client: kies bij transport Streamable HTTP en vul bij URL het huidige adres uit de instellingen in; heb je een token ingesteld, dan wordt de aanvraagheader `Authorization: Bearer <token>` toegevoegd.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Toolbereik

Standaard biedt ‘Selectie’ hoogwaardige tools voor de werkstroom. Met ‘Volledig’ kun je daarnaast de tools aanroepen die per interface worden gegenereerd.

Verbind de client opnieuw nadat je het bereik hebt gewisseld en vernieuw de toollijst.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Werkstroom voor lange taken

1. Roep een `start_*`-tool aan → je krijgt `{job_id}` terug;
2. Roep `wait_job(job_id)` aan om te wachten (standaard maximaal 60 seconden, je kunt langer wachten);
3. Krijg je `waiting_input` terug (bijvoorbeeld bij het bevestigen van een meegeleverde vertaling of de controle van ingesloten tekst), stel dan op basis van `question.type` een antwoord samen, roep `answer_job` aan en ga daarna verder met `wait_job`;
4. `succeeded` → `result` → `path` / `download_url`

### Gevaarlijke acties en veiligheid

- Voor het verwijderen van projecten, overschrijvend importeren enzovoort is een expliciete `confirm=true` nodig, anders weigert de tool en legt ze de gevolgen uit;
- Het MCP-eindpunt luistert alleen op deze computer; het optionele token wordt alleen gebruikt voor `/mcp` en **houdt `/api` niet tegen** (de web-UI en andere processen op deze computer kunnen de API nog steeds rechtstreeks bereiken, met hetzelfde vertrouwensniveau als zonder MCP);
- Na het instellen van een token krijgen verzoeken zonder de juiste Bearer een 401; verzoeken met een Origin-header van de browser worden altijd geweigerd (om te voorkomen dat kwaadaardige webpagina's toegang krijgen tot de MCP-service op deze computer).

## 17. Lettertypen in de app

De app bevat zelf geen lettertypen. Voeg een lettertype toe dat de tekens van de vertaling ondersteunt en dat je mag verspreiden.

- De lijst toont alle lettertypen in de app: naam, soort, grootte en opslaglocatie. Het voorbeeld van elk systeemlettertype gebruikt voorbeeldtekst in de huidige interfacetaal van de app.
- **Lettertype toevoegen**: kies `.ttf`-, `.otf`- of `.ttc`-bestanden op je computer; je kunt er meerdere tegelijk kiezen. Lettertypen worden bewaard in de map `fonts` van de gegevensmap
- **Verwijderen**: lettertypen in de gegevensmap kun je verwijderen. Gebruikt een project ze als vervangend lettertype, dan toont de app eerst die projecten en verwijdert pas na bevestiging. Lettertypen in de programmamap kunnen niet worden verwijderd
- Voor lettertypen die de browser niet direct kan tonen, waaronder `.ttc`, wordt een afbeelding uit de engine geprobeerd. De weergave van alle tekenvormen is niet gegarandeerd. Ze kunnen bij het exporteren nog steeds voor vervanging worden gebruikt.

Om een spel te exporteren moet er minstens één lettertype in de app aanwezig zijn; ontbreekt dat, dan stopt de export met een melding.

## 18. Lettertype-instellingen

De lettertype-instellingen van het project en exportvoorbeelden met een lettertypebestand tonen samen de doeltaal en de interfacetaal, één keer als ze gelijk zijn. Als de oorspronkelijke taal van het spel bekend is en van beide talen verschilt, tonen de lettertype-instellingen van het project ook een tekstvoorbeeld in die taal. Het voorbeeld toont maar een deel van de tekens. Bekijk eerst de voorbeelden en de meldingen over ontbrekende tekens; controleer na het exporteren in het spel ook de regeleinden, de rechts-naar-links-opmaak, ligaturen, afgeknipte menu's en het terugschakelen naar de oorspronkelijke versie.

Hier bepaal je waarmee elk lettertype van het spel bij het exporteren wordt vervangen. De configuratie wordt in het project bewaard en wordt pas actief als je opnieuw exporteert.

- **Standaard vervangend lettertype**: bij het exporteren wordt elk gevonden lettertype standaard vervangen door dit lettertype
- **Gevonden lettertypen**: komt uit drie bronnen: lettertypen die in de engine zijn ingebouwd, lettertypebestanden in de spelmap en lettertypen in het spelpakket. Elke regel toont een voorbeeld van het oorspronkelijke lettertype, de keuze voor vervanging en een voorbeeld na vervanging
- Per lettertype kun je een van de volgende drie manieren kiezen.
- **Standaardlettertype volgen**: vervangen door het hierboven gekozen standaard vervangende lettertype
- **Niet vervangen**: behoudt de oorspronkelijke lettertypen van het spel, geschikt voor games waarvan de lettertypen de benodigde tekenvormen al bevatten
- **Opgegeven lettertype**: vervangen door een ander lettertype uit de app
- Verwijst het spelscript naar een lettertype met een andere schrijfwijze dan de bestandsnaam, bijvoorbeeld met een ander hoofdlettergebruik of met een schuine streep ervoor, dan wordt het bij het exporteren toch correct vervangen

Is er geen lettertypebestand om te bekijken, dan zegt de pagina dat meteen. Voor lettertypen die de browser niet direct kan verwerken, waaronder `.ttc`, wordt een afbeelding uit de engine geprobeerd zonder garantie voor alle tekenvormen. De vervanging zelf blijft ongewijzigd.

## 19. Gebruiksstatistieken

Startpagina → Instellingen → Gebruiksstatistieken

Automatisch vernieuwen behoudt de pagina, sortering en scrollpositie. Het rapport toont herkenbare ontbrekende tarieven en het aantal betrokken verzoeken per tarief.

Kies een begin- en einddatum en filter op project, aanbieder, model, taak of status. Bekijk de trend per uur, dag, maand of jaar. Kleur op model, tokentype of project, wijs aan voor het verbruik per onderdeel en klik op een staaf om die periode nader te bekijken.

De tijdlijn in ‘Verzoeklogboeken’ toont alle bewaarde records die aan de filters voldoen. Klik op de tijdlijn of een tabelrij om verzoek, antwoord, verbruik en duur in een venster te bekijken. Schakel ‘Nieuwste volgen’ in voor automatisch vernieuwen; handmatig selecteren pauzeert dit.

Registraties van modelaanroepen staan in app.db op deze computer. De details van de ongeveer 500 meest recente verzoeken kunnen speltekst en vertalingen bevatten; deel ze met zorg. Details wissen verwijdert de verzoeken en antwoorden van alle projecten; het verbruiksoverzicht blijft bestaan.

De invoer wordt gesplitst in gewone invoer, cache-lezingen en cache-schrijfacties. Delen die niet toegewezen kunnen worden, verschijnen als niet-uitgesplitste invoer; niet-gerapporteerde statistieken als onbekend.

Kies in ‘Prijzen instellen’ de valuta en vul per miljoen tokens de tarieven in voor gewone invoer, uitvoer, cache-lezen en cache-schrijven. Leeg laten betekent onbekend, nul betekent gratis. Verschillende valuta worden apart opgeteld.

Schakel je de tijdafhankelijke prijsstelling in, dan kun je kiezen voor de lokale tijd van het verzoek of een vaste UTC-offset. Tijdvakken mogen middernacht overschrijden, bevatten de startminuut, sluiten de eindminuut uit en mogen niet overlappen. Niet-gedekte tijden gebruiken het standaardtarief. Als historische records onvoldoende tijdsprecisie hebben om het tarief te bepalen, blijven de oorspronkelijke kosten behouden.

Standaard worden alleen verzoeken berekend die na het opslaan zijn verstuurd. Vink je ‘Historische kosten overschrijven’ aan en bevestig je dat, dan worden de records die onder de huidige configuratie, het eindpunt en het model nauwkeurig te berekenen zijn, met de nieuwe prijzen herberekend. Records die niet vastgesteld kunnen worden, houden hun oude waarde; de oorspronkelijke tariefregistratie blijft bestaan.

Stel de tarieven opnieuw in nadat je van aanbieder of API-adres wisselt.

**Startpagina → Instellingen → Gebruiksstatistieken → Quota en budgetten · Alleen lokaal**

- **Gedeelde limiet voor gelijktijdige aanvragen · RPM · TPM** Alle projecten delen deze limieten. RPM beperkt het aantal aanvragen per minuut en TPM het aantal tokens per minuut. 0 betekent onbeperkt.
- **Dagelijkse uitgavenlimiet** Een budgetwaarschuwing geeft alleen een melding. Een strikt budget blokkeert aanvragen bij onvoldoende saldo, ontbrekende tarieven of een onbevestigde kostengrens. Stel de daglimiet in per valuta en UTC-afwijking. Een strikt budget reserveert vóór elke poging, ook bij herhaling, de maximale kosten voor factureerbare in- en uitvoer. Het blokkeert ook aanvragen bij een onbekend saldo of een niet-gedekte valuta.
- **Maximale factureerbare invoer per model (Token)** Vul de bij de aanbieder geverifieerde limiet per aanvraag in, inclusief berichten, tools en cache.
- **Te controleren → Kosten controleren** Gebruik de factuur van de aanbieder. Vul bij onbekende kosten geen 0 in. Laat sleutels en berichtinhoud weg. Controleer bij overschrijding de kosten onder ‘Afgerekend’ voordat je meer aanvragen verstuurt.

> Na een upgrade vanaf v0.5.16 kun je de bewaarde details van oude verzoeken nog bekijken, maar ze worden niet meer aan het verbruiksoverzicht toegevoegd. Controleer historische kosten aan de hand van de factuur van de aanbieder.

## 20. Voorkeuren

**Voorkeuren → LAN-service** · Standaard uit. Na inschakelen is de dienst bereikbaar via HTTPS. Schakel dit alleen in op een vertrouwd netwerk. Aangemelde gebruikers kunnen projecten wijzigen, taken starten en betaalde modellen gebruiken.

Standaard heeft de lokale dienst een voorkeur voor poort 7861 en de LAN-dienst voor poort 7862. Als de voorkeurspoort in gebruik is of door het systeem is gereserveerd, kiest de dienst automatisch een vrije poort en toont hij zowel het voorkeursadres als het werkelijke adres. De instellingen blijven ongewijzigd. Bij de volgende start probeert de dienst eerst weer de voorkeurspoort. Bekijk het huidige HTTPS-adres in de instellingen van de LAN-dienst.

Werkt het oude adres niet meer nadat je van netwerk bent gewisseld? Controleer dan het voorgestelde lokale IPv4-adres van deze computer en klik op ‘Instellingen toepassen’. Laat het wachtwoordveld leeg om het huidige wachtwoord te behouden.

- LAN-toegang toestaan → LAN IPv4 → Poort (7862) → Wachtwoord (Minstens 12 tekens) → Instellingen toepassen
- `https://192.168.1.10:7862` · Gebruikersnaam `rt` · Controleer voor aanmelding de SHA-256-vingerafdruk van het zelfondertekende certificaat.
- Beheerd via omgevingsvariabelen · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Minstens 12 tekens)
- **Kies een bestand** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Pad → Direct lezen zonder upload. Kies het hoofdpakket en de delen samen.
  - LAN → HTTPS

De softwaretaal volgt standaard het systeem. In de voorkeuren kun je de taal kiezen voor de interface, de volledige prompts en nieuw gegenereerde analyses. De standaard doeltaal voor nieuwe projecten volgt de softwaretaal; je kunt die ook in de voorkeuren of bij het aanmaken van een project aanpassen. Bestaande projecten behouden hun vaste doeltaal. Van interfacetaal wisselen herschrijft geen spelvertalingen, historische analyses of lopende taken. Bij de volgende geplande taak wordt de dan geldende softwaretaal gebruikt.

Voorkeuren worden automatisch opgeslagen. Als opslaan mislukt, klik je op ‘Opslaan opnieuw proberen’. Het verplaatsen van de gegevensmap vereist nog steeds een aparte bevestiging. In Voorkeuren vind je informatie over de app en kun je op updates controleren.

Gebruikers van een oudere versie die op een niet-Chinees systeem upgraden, moeten eerst de softwaretaal controleren. Oude aangepaste templates in het vereenvoudigd Chinees blijven onder vereenvoudigd Chinees staan; wil je ze blijven gebruiken, schakel dan terug naar vereenvoudigd Chinees of kopieer ze in de promptinstellingen naar het concept van de huidige taal, controleer ze en sla ze op.

Na de upgrade kun je kiezen voor ‘Oorspronkelijke configuratie behouden’ of ‘Instellingenwizard openen’. Met ‘Oorspronkelijke configuratie behouden’ wordt de automatische back-up van het originele spel niet ingeschakeld.

De bewaartermijn van logboeken pas je aan bij ‘App-logboeken → Logboekinstellingen’.

## 21. Projecttaal

Controleer bij het eerste openen van een oud project eerst de doeltaal en de schrijflaag. Bevestigen van de taal zet vertalingen niet om. Bekijk eerst een voorbeeld van de betrokken items en beslis daarna of je migreert, archiveert of herstelt.

De herkende brontaal corrigeren verandert de doeltaal niet. Versie-updates, herstel en het importeren van een projectpakket houden de oorspronkelijke doeltaal van het project aan. Importeren uit een ander project kan alleen bij projecten met dezelfde doeltaal; vereenvoudigd en traditioneel Chinees kunnen niet rechtstreeks in elkaar worden geïmporteerd. Kom je bij een oud project een vertaallaag tegen die niet herkend kan worden, maak dan eerst een back-up en controleer in het projecttaalpaneel de taal van de bestaande vertalingen. Bevestigen zet bestaande vertalingen niet om.

### Modus voor de brontaal

Automatische herkenning → Handmatig ingesteld / Onbekend (behoudend)

Opnieuw herkennen werkt alleen de offline detectieresultaten en het bewijs bij; handmatig vergrendelde talen en handmatige overschrijvingen blijven behouden. Vóór een wijziging van modus of taal wordt eerst een voorbeeld van de gevolgen getoond.

Een handmatige correctie per regel gaat voor de handmatige overschrijving per bestand of scène; daarna gelden de projectinstellingen of de lokale automatische herkenning.

### Actieve schrijflaag

De actieve laag maakt onderscheid tussen hoofdletters en kleine letters. Oude alleen-lezen lagen kun je bekijken en migreren; van niet-actieve lagen kun je archivering en herstel vooraf uitproberen.

- Vult alleen onvertaalde items in de actieve laag aan en overschrijft geen bestaande vertalingen of handmatige koppelingen; items die alleen in de bronlaag staan en bestanden van een niet-doellaag blijven alleen-lezen bewaard.
- Archiveren haalt alleen bevestigde oude rijen uit niet-actieve lagen uit de hoofdtabel en bewaart een volledige herstelsnapshot; de actieve laag wordt niet herschreven en een gewone herscan archiveert niet.
- Herstel zet de oorspronkelijke ID, template, vertaling, handmatige bevestiging en koppelingsverwijzingen per batchsnapshot ongewijzigd terug; later toegevoegde gegevens worden niet overschreven.

## 22. Projectoverzicht

Open het takencentrum via de zijbalk op de startpagina. In een project open je het takencentrum via de bovenste balk. De zijbalk van het project heeft hiervoor geen knop. Wissel van thema op de tabbladbalk en ga naar Voorkeuren om de versie te bekijken en op updates te controleren.

Controle vóór het vertalen → Controle van naamkoppelingen / Controle van ingesloten tekst

Controleer eerst namen, termen en stijl en vertaal daarna de interface en de dialoog in batches. Controleer vóór het exporteren lettertypen, variabelen en labels. Pak het resultaat uit en test menu's, opslagbestanden en takken echt.

### Takencentrum

In een project heb je een statusbalk en een uitschuifbaar takenpaneel. Achtergrondtaken gaan door als je teruggaat naar de startpagina of een projecttabblad sluit.

Als vaststaat bij welk project een oude taak hoort, verschijnt de taak in dat project in de alleen-lezenmodus. Als dat niet vaststaat, kun je de gegevens bekijken in het takencentrum op de startpagina.

Bij meetbare stappen staan de verwerkte hoeveelheid en het totaal boven de algemene voortgangsbalk, bijvoorbeeld `12/30` of `80/200 MiB`.

Het logboek onder de voortgangsbalk toont fasen, batches en resultaten met tijdstempels. De app weigert nieuwe taken en gewone wijzigingen die botsen met een lopende taak. Terwijl het model vertaalt, kun je vertalingen handmatig opslaan. Destructieve acties zoals het in één keer wissen van de betrokken vertalingen zijn dan geblokkeerd. Probeer het opnieuw zodra de huidige taak is beëindigd.

Zolang de achtergronddienst draait, loopt een taak door nadat je de browser sluit. Open je de interface opnieuw, dan zie je de voortgang. Sluit je de service af, dan wordt de taak onderbroken.

Controleer na een fout of onderbreking eerst de oorspronkelijke taak in het takencentrum. Kan de taak opnieuw worden geprobeerd, dan worden alleen de onvoltooide items binnen het oorspronkelijke bereik aangevuld. Kan het bereik niet worden vastgesteld, ga dan terug naar de oorspronkelijke pagina en kies opnieuw. Verzonden verzoeken kunnen nog steeds in rekening worden gebracht.

### Gebruiksstatistieken

Registraties van modelaanroepen staan in app.db op deze computer. De details van de ongeveer 500 meest recente verzoeken kunnen speltekst en vertalingen bevatten; deel ze met zorg. Details wissen verwijdert de verzoeken en antwoorden van alle projecten; het verbruiksoverzicht blijft bestaan.

### Veelgestelde vragen

- **De projectlijst is leeg na een upgrade.** Controleer eerst bij ‘Padinstellingen’ de gegevensmap en de externe schijf. Bewaar de oude en de nieuwe map, stel vast waar de oude projecten staan en migreer daarna pas. Overschrijf de oorspronkelijke gegevens niet met een lege map.
- **Er is een vertaling, maar na het exporteren staat de brontekst er.** Vergelijk bij ‘Projecttaal’ de actieve laag met de taal-ID in het script, let op hoofdletters en controleer daarna de niet-gelokaliseerde items en de waarschuwingen over variabelen en labels. Maak eerst een back-up en bekijk het voorbeeld van de betrokken items, zo voorkom je dat je opnieuw betaalt voor vertalingen.
- **Een oude taak heeft geen knop om opnieuw te proberen.** Ontbreekt het bereik van de oorspronkelijke taak, is de projectinhoud gewijzigd of is er niets meer aan te vullen, controleer dan eerst de opgeslagen resultaten en ga daarna terug naar de oorspronkelijke pagina om de items te kiezen die nog vertaald moeten worden.
