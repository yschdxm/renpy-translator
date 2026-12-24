# Vertaalhulpmiddel voor Ren'Py · Gebruikershandleiding

[README](README.md) · [Downloaden](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Importeer een gamemap of ZIP-bestand in een lokaal project met de Ren'Py-vertaaltool, controleer de vertalingen en exporteer een speelbare kopie om te testen.

> Importeer alleen games die je vertrouwt en mag verwerken. Verzoeken aan het model kunnen brontekst, vertalingen en context bevatten. Er kunnen kosten aan verbonden zijn. Begin met een kleine proefvertaling.

Modelconfiguratie → Projectbeheer → Namen en personages → Interfaceteksten → Dialogen → Lettertypeconfiguratie → Spel exporteren

## 1. Modelconfiguratie

![Modelconfiguratie](../screenshots/07-settings.png)

Kies een aanbieder of stel een eigen compatibel eindpunt in. Vul de sleutel en het model-ID in en controleer het contextvenster en de maximale uitvoerlengte. Test de verbinding, sla de configuratie op en activeer die.

De actieve configuratie geldt voor alle projecten. Bij het ophalen van de modellenlijst wordt alleen de catalogus geraadpleegd. Vul de werkelijke limieten van de dienst in. Redeneertokens kunnen meetellen voor de uitvoerlimiet. Vul de maximale uitvoerlengte opnieuw in als het veld na een upgrade leeg is.

In de geavanceerde instellingen kun je de temperatuur en de redeneermodus aanpassen. Expliciete caching staat standaard uit en werkt alleen bij bepaalde combinaties van service-eindpunt en model. Schrijven naar de cache of opslag daarin kan geld kosten.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Padinstellingen

![Padinstellingen](../screenshots/11-paths.png)

De app zoekt het SDK op basis van de engineversie en probeert het zo nodig te downloaden. Controleer het taaklogboek als er een vervangende versie wordt gebruikt. Wacht vóór de migratie tot de taken klaar zijn en kies een lege map. Sluit de app tijdens de migratie niet af.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Exporteer vóór de upgrade eerst een projectpakket, sluit de achtergrondservice af en kopieer vervolgens de volledige gegevensmap. Bewaar daarnaast een aparte back-up van de gamebestanden. Open bij het teruggaan de kopie van vóór de upgrade met de oude versie en bewaar de vertalingen uit de nieuwe versie apart.

> Maak een volledige back-up buiten beide mappen en houd ruimte vrij voor een volledige kopie. De app kopieert en controleert de bestanden vóór de overstap en verwijdert daarna alleen identieke originelen. Voor een update hoef je de gegevens niet te verplaatsen.

## 3. Projectbeheer

![Projectbeheer](../screenshots/01-projects.png)

Kies bij het maken van een project een van de 41 doeltalen. Standaard volgt de doeltaal de interfacetaal. Je kunt de standaardtaal ook instellen in de voorkeuren. Maak voor een andere doeltaal een nieuw project vanuit de oorspronkelijke game.

Selecteer de map van het originele spel met de submap game. Je kunt ook een ZIP-bestand uploaden of een project vanuit een back-up maken. Als de broncode ontbreekt, kan unrpyc nodig zijn. Als er een vertaling in de doeltaal wordt gevonden, kun je de bestaande vertaling behouden, alleen uit de werkkopie verwijderen of de bewerking annuleren.

![Projectbeheer](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Het projectpakket bewaart het vertaalwerk. Met de back-up van de oorspronkelijke game kun je bestanden herstellen of een nieuw project maken. De geëxporteerde game dient om te testen. Elk van de drie heeft een eigen functie.

### Back-ups van spellen

Als je een project verwijdert, blijft de back-up van het originele spel behouden. Voor oudere projecten kun je een back-up van dezelfde versie toevoegen. Als je de externe back-upmap wijzigt, blijven bestaande back-ups op hun oorspronkelijke locatie. Controleer gekoppelde projecten voordat je opruimt.

`backups/originals/` · SHA-256

## 4. Namen en personages

![Namen en personages](../screenshots/02-names.png)

Leg eerst de vertaalde namen van de hoofdpersonages vast. Batchbewerkingen vullen alleen ontbrekende waarden aan. De optie om de oorspronkelijke naam te behouden heeft ook invloed op gekoppelde teksten. Als je vertaalde namen wist, worden de handmatig ingestelde namen van de geselecteerde personages verwijderd. Als je de analyse wist, worden alleen de profielen verwijderd.

### Naamkoppelingen controleren

Vergelijk de bron en de vertaling. Bevestig de koppeling, koppel handmatig of negeer het item. Je kunt afgehandelde items ongedaan maken. Selecteren via de tabelkop omvat alle pagina’s met gefilterde resultaten. Controleer het aantal voordat je de wijzigingen indient.

Controleer eerst welke items je ter beoordeling indient en hoe bestaande resultaten worden behandeld. Bij de controle van persoonsnamen kun je alleen suggesties laten maken of geschikte resultaten automatisch laten toepassen. Als je een batch ongedaan maakt, blijven latere wijzigingen behouden.

> Importeer alleen games die je vertrouwt en mag verwerken. Verzoeken aan het model kunnen brontekst, vertalingen en context bevatten. Er kunnen kosten aan verbonden zijn. Begin met een kleine proefvertaling.

## 5. Interfaceteksten

![Interfaceteksten](../screenshots/03-strings.png)

Zoek in de brontekst of de vertaling. Via de tabelkop selecteer je de huidige pagina, via het menu alle gefilterde resultaten. Vertalen van de selectie vult alleen lege velden in. Klik op een vertaling om die te bewerken en druk op Ctrl/⌘+Enter om op te slaan. Controleer vóór vervanging in bulk de variabelen en tags in het voorbeeld.

### Ingesloten tekst

De lokale scan roept geen model aan. Controleer de broncode om te voorkomen dat sleutels van de spelcode als zichtbare tekst worden behandeld. Voor AI-controle wordt de relevante code verzonden. Bij het toepassen van de extractie worden alle nog toe te passen items verwerkt, ongeacht het huidige filter.

Controleer na een fout of onderbreking eerst de oorspronkelijke taak in het takencentrum. Bij een nieuwe poging worden alleen onafgeronde items uit de oorspronkelijke selectie verwerkt. Als je de selectie niet kunt vaststellen, ga je terug naar de oorspronkelijke pagina en selecteer je de items opnieuw. Reeds verstuurde verzoeken kunnen nog kosten opleveren.

## 6. Dialogen

![Dialogen](../screenshots/04-dialogue.png)

Filter op personage. In het menu met meer opties kun je een stijlgids schrijven of laten genereren. De uitgebreide modus gebruikt alle referentiegegevens. De lichte modus behoudt termen, namen en vertaalsuggesties. De eenvoudige batchmodus voegt geen referentiegegevens toe.

### Fijnafstelling en stoppen

Je kunt het aantal referentie-items instellen op 0–200. Bij batchverwerking wordt alleen de context vóór het eerste item van de batch gebruikt. De batchgrootte wordt automatisch aangepast. Kies stoppen na de huidige batch om verzonden verzoeken te laten terugkomen en geldige vertalingen op te slaan.

Controleer na een fout of onderbreking eerst de oorspronkelijke taak in het takencentrum. Bij een nieuwe poging worden alleen onafgeronde items uit de oorspronkelijke selectie verwerkt. Als je de selectie niet kunt vaststellen, ga je terug naar de oorspronkelijke pagina en selecteer je de items opnieuw. Reeds verstuurde verzoeken kunnen nog kosten opleveren.

## 7. Woordenlijst

![Woordenlijst](../screenshots/05-glossary.png)

Voeg de brontekst, de vertaling en het type toe. Filter op bron en klik op een vertaling om die aan te passen. Als je op meerdere pagina’s hebt geselecteerd, wist de actie Wissen alleen de vertalingen. Met Verwijderen verwijder je de geselecteerde termen definitief.

Na het inschakelen van de woordenlijst kunnen relevante termen als naslag dienen bij volgende vertalingen. Termwijzigingen laten bestaande vertalingen ongemoeid.

## 8. Vertalingen exporteren en importeren

Je kunt exporteren naar Excel, Word, TXT of JSON. Bij het terug importeren van JSON worden items gekoppeld op basis van de brontekst. Een Word-bestand voor vertaling wordt regel voor regel ingelezen. Behoud het type, de reikwijdte, het aantal regels en de volgorde. Bij import tussen projecten moet de doeltaal gelijk zijn. Bekijk eerst de conflicten in het voorbeeld.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Het projectpakket bewaart het vertaalwerk. Met de back-up van de oorspronkelijke game kun je bestanden herstellen of een nieuw project maken. De geëxporteerde game dient om te testen. Elk van de drie heeft een eigen functie.

## 9. Vertakkingen in het verhaal

![Vertakkingen in het verhaal](../screenshots/09-story-graph.png)

Na het maken van het diagram kun je takken uitklappen, scènes zoeken of naar een einde springen. Het opnieuw opbouwen kan het model opnieuw aanroepen. Dynamische sprongen kunnen ontbreken. AI-samenvattingen zijn bedoeld als hulpmiddel. De experimentele engineweergave voert spelcode uit. Schakel ze alleen in voor vertrouwde spellen.

## 10. Relaties tussen personages

![Relaties tussen personages](../screenshots/10-relations.png)

Filter op factie of bekijk welke personages samen voorkomen. Door AI afgeleide relaties kunnen onjuist zijn. Je kunt zelf relaties toevoegen. Die blijven behouden als je het diagram opnieuw genereert. De schakelaar voor engineweergave geldt ook voor het verhaaldiagram.

## 11. Spel exporteren

![Spel exporteren](../screenshots/06-export.png)

Voeg eerst lettertypen toe en controleer onvertaalde items en exportwaarschuwingen. Afhankelijk van wat het spel ondersteunt, kun je een standaardtaal, een zwevend pictogram of een ingebouwde knop kiezen. Als het spel al een taalmenu heeft, test de export dan met dat menu.

Herstel beschadigde variabelen of tags per item. Anders houden die items bij het exporteren de brontekst. Bij een conflict met een gelijknamige term of persoonsnaam heeft de vertaling van het item voorrang.

Tijdens het exporteren wordt gecontroleerd op compilatiefouten. Automatisch herstel kan het model aanroepen, vertalingen herschrijven of problematische ingesloten tekst overslaan. Mislukt het exporteren nog steeds, zoek dan in het taaklogboek op welk script je moet controleren.

`exports/<project>/<project>-translated.zip`

Controleer eerst de namen, termen en stijl en vertaal daarna de interface en dialogen in batches. Controleer vóór het exporteren de lettertypen, variabelen en tags. Pak de geëxporteerde game uit en test de menu's, opgeslagen spellen en verhaalvertakkingen in de game zelf.

## 12. Spelversie bijwerken en project herstellen

Kies de versie-update zodra er een nieuwe spelversie beschikbaar is, geef de nieuwe versie van het originele spel op en bekijk daarna het updaterapport. Reguliere app-upgrades migreren de projectdatabase automatisch. Gebruik bij exportproblemen met een oud project het originele spel van dezelfde versie of een gekoppelde back-up om het project te herstellen. Vermijd een al vertaald exportpakket.

### Upgraden en teruggaan naar een vorige versie

Exporteer vóór de upgrade eerst een projectpakket, sluit de achtergrondservice af en kopieer vervolgens de volledige gegevensmap. Bewaar daarnaast een aparte back-up van de gamebestanden. Open bij het teruggaan de kopie van vóór de upgrade met de oude versie en bewaar de vertalingen uit de nieuwe versie apart.

> U kunt de installatietaal kiezen. De eerste keer is de weergavetaal van Windows voorgeselecteerd of anders Engels. Updates stellen de laatste keuze voor en bij het verwijderen wordt de installatietaal gebruikt. In Windows blijven de gegevens bij het verwijderen standaard behouden. In de interactieve modus kunt u bevestigen dat de appgegevens in de getoonde map mogen worden verwijderd, inclusief projecten en lokale back-ups. Bij stille verwijdering blijven de gegevens altijd behouden.

**Windows · v0.1.0–v0.5.16**　Bij het verwijderen van het programma in Windows wordt de hele installatiemap gewist. Bewaar gegevens en back-ups buiten deze map.

Controleer bij het voor het eerst openen van een oud project de doeltaal en de laag waarin wijzigingen worden opgeslagen. Het bevestigen van de taal zet vertalingen niet om. Bekijk eerst de betrokken items en beslis dan of je ze wilt migreren, archiveren of herstellen.

## 13. Promptinstellingen

Projectsjablonen hebben voorrang op algemene sjablonen. De interfacetaal bepaalt welke sjablonen worden gebruikt. Oudere aanpassingen voor vereenvoudigd Chinees blijven onder die taal beschikbaar. Controleer het sjabloon als er doelvariabelen ontbreken. Bevestig daarna dat je het wilt blijven gebruiken of kies het ingebouwde sjabloon. Het offline voorbeeld gebruikt synthetische gegevens.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Applicatielogboek

Filter op trefwoord, logniveau en module. In de logboekinstellingen kun je een diagnostisch pakket zonder gevoelige gegevens exporteren of tijdelijk gedetailleerde logging inschakelen. De standaardbewaartermijn is 30 dagen. Als je de termijn verkort, worden verlopen logbestanden definitief verwijderd. Logs van modelverzoeken worden apart beheerd.

`logs/` · `app.log`

### Verzoeklogboek

De details van de ongeveer 500 recentste verzoeken kunnen brontekst en vertalingen bevatten. Als je de details wist, worden verzoeken en antwoorden van alle projecten verwijderd. De gebruikstotalen blijven behouden.

## 15. Geplande taken

Kies het project en de reikwijdte en stel een afteltimer, tijdstip of tijdvenster in. Een tijdvenster kan doorlopen na middernacht. Aan het einde worden lopende taken afgebroken. Gemiste uitvoeringen worden niet ingehaald als de dienst uit stond. Controleer sjablonen die bevestiging vereisen handmatig voordat je de taak start.

`23:00–05:00`

Als je de browser sluit, lopen taken door zolang de achtergrondservice actief blijft. Open de interface opnieuw om de voortgang te bekijken. Als je de service afsluit, worden de taken onderbroken.

Controleer na een fout of onderbreking eerst de oorspronkelijke taak in het takencentrum. Bij een nieuwe poging worden alleen onafgeronde items uit de oorspronkelijke selectie verwerkt. Als je de selectie niet kunt vaststellen, ga je terug naar de oorspronkelijke pagina en selecteer je de items opnieuw. Reeds verstuurde verzoeken kunnen nog kosten opleveren.

## 16. MCP-koppeling

![MCP-koppeling](../screenshots/12-mcp.png)

Kopieer na inschakeling het daadwerkelijke eindpunt en kies Streamable HTTP in de client. Maak opnieuw verbinding als je wisselt tussen de geselecteerde en alle tools. Het token beschermt uitsluitend het MCP-eindpunt. De lokale Web API valt buiten die bescherming. Geef alleen vertrouwde clients toegang.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Lettertypen in de app

Voeg lettertypen toe die de benodigde tekens bevatten en verspreid mogen worden. Je kunt meerdere bestanden tegelijk selecteren. Zonder bruikbaar lettertype stopt de export. Controleer vóór het verwijderen welke projecten het lettertype gebruiken.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Lettertypeconfiguratie

Stel een standaardvervangend lettertype in voor het huidige project. Per lettertype kun je ook het origineel behouden of een ander kiezen. Exporteer opnieuw na wijzigingen en controleer in het spel op ontbrekende tekens, tekenverbindingen, regeleinden en opmaak van rechts naar links.

Controleer eerst de namen, termen en stijl en vertaal daarna de interface en dialogen in batches. Controleer vóór het exporteren de lettertypen, variabelen en tags. Pak de geëxporteerde game uit en test de menu's, opgeslagen spellen en verhaalvertakkingen in de game zelf.

## 19. Gebruiksstatistieken

Filter op periode, project, aanbieder en model. Klik op een verzoek voor details. Stel de prijs in per miljoen tokens. Een leeg veld betekent dat de prijs onbekend is. Nul betekent gratis. Je kunt prijzen per periode instellen. Voor het herberekenen van eerdere kosten is aparte bevestiging nodig.

### Verzoeklogboek

De details van de ongeveer 500 recentste verzoeken kunnen brontekst en vertalingen bevatten. Als je de details wist, worden verzoeken en antwoorden van alle projecten verwijderd. De gebruikstotalen blijven behouden.

`data/app.db`

> Na een upgrade vanaf v0.5.16 blijven bewaarde gegevens van oude aanvragen zichtbaar, maar ze tellen niet mee in het totale verbruik. Controleer eerdere kosten op de facturen van de aanbieder.

## 20. Voorkeuren

De app volgt standaard de systeemtaal. De gekozen taal beïnvloedt ook prompts en nieuw gegenereerde analyses. Als je de interfacetaal wijzigt, blijven bestaande vertalingen behouden. Voorkeuren worden automatisch opgeslagen. Als dat mislukt, kun je het opnieuw proberen. Voor het verplaatsen van de gegevensmap is aparte bevestiging nodig.

Kies bij het maken van een project een van de 41 doeltalen. Standaard volgt de doeltaal de interfacetaal. Je kunt de standaardtaal ook instellen in de voorkeuren. Maak voor een andere doeltaal een nieuw project vanuit de oorspronkelijke game.

## 21. Projecttaal

De brontaal kan automatisch worden herkend of handmatig worden ingesteld. Correcties per regel hebben voorrang op bestands- en scène-instellingen. Bij de naam van de vertaallaag waarin wordt geschreven, wordt onderscheid gemaakt tussen hoofdletters en kleine letters. Migratie vult alleen lege velden aan en behoudt handmatige koppelingen. Na archivering van inactieve vertaallagen kun je het herstel per batch vooraf bekijken.

Controleer bij het voor het eerst openen van een oud project de doeltaal en de laag waarin wijzigingen worden opgeslagen. Het bevestigen van de taal zet vertalingen niet om. Bekijk eerst de betrokken items en beslis dan of je ze wilt migreren, archiveren of herstellen.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Projectoverzicht

Bekijk de vertaalvoortgang en suggesties voor de volgende stap. Vanuit de controle voorafgaand aan de vertaling ga je naar de naamkoppelingen of de controle van ingesloten tekst. Je kunt de rondleiding altijd opnieuw openen via het menu Help.

Controleer eerst de namen, termen en stijl en vertaal daarna de interface en dialogen in batches. Controleer vóór het exporteren de lettertypen, variabelen en tags. Pak de geëxporteerde game uit en test de menu's, opgeslagen spellen en verhaalvertakkingen in de game zelf.

### Takencentrum

Vernieuw de pagina om de taken opnieuw te bekijken. Is er bevestiging nodig, open dan de betreffende taak en controleer wat er aan de hand is voordat je doorgaat.

Als je de browser sluit, lopen taken door zolang de achtergrondservice actief blijft. Open de interface opnieuw om de voortgang te bekijken. Als je de service afsluit, worden de taken onderbroken.

Controleer na een fout of onderbreking eerst de oorspronkelijke taak in het takencentrum. Bij een nieuwe poging worden alleen onafgeronde items uit de oorspronkelijke selectie verwerkt. Als je de selectie niet kunt vaststellen, ga je terug naar de oorspronkelijke pagina en selecteer je de items opnieuw. Reeds verstuurde verzoeken kunnen nog kosten opleveren.
