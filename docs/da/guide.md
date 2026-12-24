# Oversættelsesværktøj til Ren'Py · Brugervejledning

[README](README.md) · [Hent](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Brug Ren'Py-oversættelsesværktøjet til at importere en spilmappe eller ZIP-fil i et lokalt projekt, gennemgå oversættelserne og eksportere en kopi af spillet til afprøvning.

> Importér kun spil, du har tillid til og tilladelse til at behandle. Forespørgsler til modellen kan indeholde kildetekst, oversættelser og kontekst og kan medføre omkostninger. Prøv først at oversætte en lille mængde tekst.

Modelkonfiguration → Projektstyring → Navne og figurer → Brugerfladetekster → Dialoger → Skrifttypekonfiguration → Eksportér spil

## 1. Modelkonfiguration

![Modelkonfiguration](../screenshots/07-settings.png)

Vælg en udbyder, eller angiv dit eget kompatible slutpunkt. Indtast nøglen og modellens ID, og kontrollér kontekstvinduet og den maksimale outputlængde. Test forbindelsen, gem konfigurationen, og aktivér den.

Den aktive konfiguration gælder for alle projekter. Når modellisten hentes, slås der kun op i kataloget. Angiv tjenestens faktiske grænser. Tokens brugt til ræsonnering kan tælle med i grænsen for output. Udfyld feltet for maksimal outputlængde igen, hvis det er tomt efter en opgradering.

Under avancerede indstillinger kan du justere temperatur og ræsonneringstilstand. Eksplicit caching er som standard slået fra og virker kun med visse kombinationer af slutpunkt og model. Skrivning til og lagring i cachen kan koste penge.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Stiindstillinger

![Stiindstillinger](../screenshots/11-paths.png)

Programmet leder efter det SDK, der passer til spilmotorens version, og forsøger at hente det, hvis det mangler. Se opgaveloggen, hvis der bruges en alternativ version. Vent med at flytte data, til opgaverne er færdige, og vælg en tom mappe. Luk ikke programmet under flytningen.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Eksportér en projektpakke, luk baggrundstjenesten, og kopiér hele datamappen, før du opgraderer programmet. Gem en separat sikkerhedskopi af spilfilerne. Ved tilbagerulning skal du åbne kopien fra før opgraderingen med den gamle version og gemme oversættelser fra den nye version separat.

> Gem en fuld sikkerhedskopi uden for begge mapper, og sørg for plads til en komplet kopi. Appen kopierer og kontrollerer filerne før skiftet og fjerner derefter kun identiske originaler. En opdatering kræver ikke en flytning.

## 3. Projektstyring

![Projektstyring](../screenshots/01-projects.png)

Vælg ét af de 41 målsprog, når du opretter et projekt. Som standard følger målsproget brugerfladens sprog. Du kan også vælge det i indstillingerne. Opret et nyt projekt ud fra det oprindelige spil for at oversætte til et andet sprog.

Vælg det oprindelige spils mappe med undermappen game. Du kan også uploade en ZIP-fil eller oprette et projekt fra en sikkerhedskopi. Hvis kildekoden mangler, kan unrpyc være nødvendig. Finder programmet en oversættelse til målsproget, kan du beholde den, fjerne den alene fra arbejdskopien eller annullere.

![Projektstyring](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Projektpakken gemmer oversættelsesarbejdet. Sikkerhedskopien af det oprindelige spil bruges til reparation eller til at oprette et nyt projekt. Det eksporterede spil er til afprøvning. De tre kan ikke erstatte hinanden.

### Sikkerhedskopier af spil

Når du sletter et projekt, bevares sikkerhedskopien af originalspillet. Du kan tilføje en sikkerhedskopi af samme version til et ældre projekt. Når du ændrer den eksterne mappe til sikkerhedskopier, bliver eksisterende kopier liggende. Kontrollér tilknyttede projekter før oprydning.

`backups/originals/` · SHA-256

## 4. Navne og figurer

![Navne og figurer](../screenshots/02-names.png)

Fastlæg først de oversatte navne på hovedpersonerne. Handlinger på flere poster udfylder kun manglende værdier. Indstillingen til at bevare det oprindelige navn påvirker allerede tilknyttede tekster. Når du rydder oversatte navne, fjernes de manuelt angivne navne for de valgte figurer. Når du rydder analysen, fjernes kun profilerne.

### Gennemgå navnetilknytninger

Sammenlign originalteksten og oversættelsen, og bekræft tilknytningen, tilknyt manuelt eller ignorér posten. Handlinger på behandlede poster kan fortrydes. Valg via tabeloverskriften omfatter alle sider med filtrerede resultater. Kontrollér antallet, før du indsender ændringerne.

Kontrollér først, hvad der sendes til gennemgang, og hvordan eksisterende resultater håndteres. Gennemgang af personnavne kan nøjes med at foreslå ændringer eller automatisk anvende resultater, der opfylder kriterierne. Hvis du fortryder en portion, bevares senere ændringer.

> Importér kun spil, du har tillid til og tilladelse til at behandle. Forespørgsler til modellen kan indeholde kildetekst, oversættelser og kontekst og kan medføre omkostninger. Prøv først at oversætte en lille mængde tekst.

## 5. Brugerfladetekster

![Brugerfladetekster](../screenshots/03-strings.png)

Søg i originalteksten eller oversættelsen. Vælg den aktuelle side via tabeloverskriften eller alle filtrerede resultater via menuen. Oversættelse af de valgte poster udfylder kun tomme felter. Klik på oversættelsen for at redigere den, og gem med Ctrl/⌘+Enter. Kontrollér variabler og tags i forhåndsvisningen, før du erstatter tekst i flere poster.

### Indlejret tekst

Den lokale scanning kalder ingen model. Kontrollér kildekoden, så nøgler i spillogikken ikke behandles som synlig tekst. Ved AI-gennemgang sendes den relevante kode. Når udtrækket anvendes, behandles alle afventende poster uanset det aktuelle filter.

Efter en fejl eller afbrydelse skal du først finde den oprindelige opgave i opgavecenteret. Hvis den kan køres igen, behandles kun uafsluttede elementer fra den oprindelige afgrænsning. Kan den ikke bekræftes, skal du gå tilbage til den oprindelige side og vælge igen. Allerede afsendte forespørgsler kan stadig koste penge.

## 6. Dialoger

![Dialoger](../screenshots/04-dialogue.png)

Filtrér efter figur. I menuen med flere muligheder kan du skrive eller generere en stilguide. Den grundige tilstand bruger alt referencemateriale. Den lette tilstand beholder termer, navne og oversættelsesforslag. Ren batchtilstand tilføjer intet referencemateriale.

### Finjustering og stop

Antallet af referenceposter kan sættes til 0–200. Batchbehandling bruger kun konteksten før den første post i hver batch. Antallet af poster pr. batch tilpasses automatisk. Hvis du vælger at stoppe efter den aktuelle batch, venter programmet på svar på allerede afsendte forespørgsler og gemmer gyldige oversættelser.

Efter en fejl eller afbrydelse skal du først finde den oprindelige opgave i opgavecenteret. Hvis den kan køres igen, behandles kun uafsluttede elementer fra den oprindelige afgrænsning. Kan den ikke bekræftes, skal du gå tilbage til den oprindelige side og vælge igen. Allerede afsendte forespørgsler kan stadig koste penge.

## 7. Ordliste

![Ordliste](../screenshots/05-glossary.png)

Tilføj originaltekst, oversættelse og type. Filtrér efter kilde, og klik på en oversættelse for at rette den. Hvis du har valgt poster på flere sider, fjerner Ryd kun oversættelserne. Slet fjerner de valgte termer permanent.

Når ordlisten er aktiveret, kan relevante termer bruges som reference ved senere oversættelse. Ændringer af termer omskriver ikke eksisterende oversættelser.

## 8. Eksport og import af oversættelser

Du kan eksportere til Excel, Word, TXT eller JSON. Ved genimport af JSON matches posterne ud fra originalteksten. Et Word-dokument til oversættelse læses tilbage linje for linje. Bevar type, omfang, antal linjer og rækkefølge. Ved import mellem projekter skal målsproget være det samme. Se først eventuelle konflikter i forhåndsvisningen.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Projektpakken gemmer oversættelsesarbejdet. Sikkerhedskopien af det oprindelige spil bruges til reparation eller til at oprette et nyt projekt. Det eksporterede spil er til afprøvning. De tre kan ikke erstatte hinanden.

## 9. Diagram over historiens forgreninger

![Diagram over historiens forgreninger](../screenshots/09-story-graph.png)

Når diagrammet er bygget, kan du folde grene ud, søge efter scener eller springe til en slutning. Ved genopbygning kan modellen blive kaldt igen. Dynamiske spring kan mangle. AI-resuméer er vejledende. Eksperimentel gengivelse med spilmotoren kører spilkode. Slå kun funktionen til for spil, du har tillid til.

## 10. Relationsdiagram for figurer

![Relationsdiagram for figurer](../screenshots/10-relations.png)

Filtrér efter gruppetilhørsforhold, eller se, hvilke figurer der optræder sammen. Relationer udledt af AI kan være forkerte. Du kan tilføje relationer manuelt, og de bevares, når diagrammet genereres igen. Indstillingen for gengivelse med spilmotoren deles med historiediagrammet.

## 11. Eksportér spil

![Eksportér spil](../screenshots/06-export.png)

Tilføj først skrifttyper, og gennemgå uoversatte poster og eksportadvarsler. Afhængigt af spillets understøttelse kan du vælge standardsprog, et flydende ikon eller en indbygget knap. Hvis spillet allerede har en sprogmenu, skal du teste eksporten via den menu.

Ret beskadigede variabler eller tags i hvert enkelt element. Ellers eksporteres de pågældende elementer med kildeteksten. Hvis oversættelsen er i konflikt med en term eller et personnavn med samme navn, har elementets oversættelse forrang.

Ved eksport kontrolleres der for kompileringsfejl. Automatisk rettelse kan bruge modellen, omskrive oversættelser eller springe problematisk indlejret tekst over. Hvis eksporten stadig fejler, kan du finde det relevante script i opgaveloggen og kontrollere det.

`exports/<project>/<project>-translated.zip`

Kontrollér først personnavne, termer og stil, og oversæt derefter brugerfladen og dialogen i portioner. Kontrollér skrifttyper, variabler og tags før eksport. Pak det eksporterede spil ud, og afprøv menuer, gemte spil og forgreninger i selve spillet.

## 12. Opdatér spilversionen og reparér projektet

Når der er en ny spilversion, skal du vælge versionsopdatering, angive den nye version af originalspillet og gennemgå opdateringsrapporten. Almindelige programopgraderinger migrerer automatisk projektdatabasen. Ved eksportproblemer med et ældre projekt kan du reparere det med originalspillet i samme version eller en tilknyttet sikkerhedskopi. Undgå at bruge en allerede oversat eksportpakke.

### Opgradering og tilbagerulning

Eksportér en projektpakke, luk baggrundstjenesten, og kopiér hele datamappen, før du opgraderer programmet. Gem en separat sikkerhedskopi af spilfilerne. Ved tilbagerulning skal du åbne kopien fra før opgraderingen med den gamle version og gemme oversættelser fra den nye version separat.

> Du kan vælge installationssprog. Første gang er visningssproget i Windows valgt som standard, ellers engelsk. Ved opdatering foreslås det seneste valg, og ved afinstallation bruges installationssproget. I Windows bevares data som standard ved afinstallation. Ved interaktiv afinstallation kan du bekræfte sletning af appdata i den viste mappe, herunder projekter og lokale sikkerhedskopier. Ved lydløs afinstallation bevares data altid.

**Windows · v0.1.0–v0.5.16**　I Windows slettes hele installationsmappen ved afinstallation. Gem data og sikkerhedskopier uden for mappen.

Kontrollér målsproget og det lag, der skrives til, første gang du åbner et ældre projekt. Bekræftelse af sproget konverterer ikke oversættelserne. Se først de berørte elementer, og vælg derefter, om de skal migreres, arkiveres eller gendannes.

## 13. Promptindstillinger

Projektskabeloner har forrang for globale skabeloner. Brugerfladens sprog afgør, hvilket sæt skabeloner der bruges. Ældre tilpasninger til forenklet kinesisk findes stadig under det sprog. Mangler der målvariabler, skal du kontrollere skabelonen, før du bekræfter fortsat brug eller skifter til den indbyggede skabelon. Offlineforhåndsvisningen bruger syntetiske eksempler.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Programlog

Filtrér efter søgeord, logniveau og modul. I logindstillingerne kan du eksportere en diagnosticeringspakke med følsomme oplysninger sløret eller midlertidigt slå detaljeret logning til. Logfiler opbevares som standard i 30 dage. En kortere periode sletter udløbne logfiler permanent. Loggen over modelforespørgsler administreres separat.

`logs/` · `app.log`

### Forespørgselslog

Detaljerne for de seneste cirka 500 forespørgsler kan indeholde originaltekst og oversættelser. Hvis du rydder detaljerne, slettes forespørgsler og svar fra alle projekter. Forbrugsoversigten bevares.

## 15. Planlagte opgaver

Vælg projekt og omfang, og indstil en nedtælling, et tidspunkt eller et tidsrum. Et tidsrum kan strække sig over midnat. Igangværende opgaver annulleres ved tidsrummets udløb. Kørsler, der blev sprunget over, mens tjenesten var stoppet, køres ikke efterfølgende. Kontrollér manuelt skabeloner, der afventer bekræftelse, før du starter.

`23:00–05:00`

Når browseren lukkes, fortsætter opgaverne, så længe baggrundstjenesten kører. Åbn brugerfladen igen for at se status. Opgaverne afbrydes, hvis du lukker tjenesten.

Efter en fejl eller afbrydelse skal du først finde den oprindelige opgave i opgavecenteret. Hvis den kan køres igen, behandles kun uafsluttede elementer fra den oprindelige afgrænsning. Kan den ikke bekræftes, skal du gå tilbage til den oprindelige side og vælge igen. Allerede afsendte forespørgsler kan stadig koste penge.

## 16. MCP-forbindelse

![MCP-forbindelse](../screenshots/12-mcp.png)

Når funktionen er slået til, skal du kopiere det faktiske slutpunkt og vælge Streamable HTTP i klienten. Opret forbindelsen igen, når du skifter mellem udvalgte værktøjer og alle værktøjer. Tokenet beskytter kun MCP-slutpunktet. Den lokale Web API er ikke omfattet af beskyttelsen. Giv kun klienter, du har tillid til, adgang.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Skrifttyper i programmet

Tilføj skrifttyper, der indeholder de nødvendige tegn og må distribueres. Du kan vælge flere filer på én gang. Eksporten stopper, hvis der ikke er en brugbar skrifttype. Kontrollér, hvilke projekter der bruger skrifttypen, før du sletter den.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Skrifttypekonfiguration

Angiv en standardskrifttype til erstatning for det aktuelle projekt. For hver skrifttype kan du også bevare originalen eller vælge en anden erstatning. Eksportér igen efter ændringer, og kontrollér i spillet, om der mangler tegn, og om tegnforbindelser, linjeskift og tekst fra højre mod venstre vises korrekt.

Kontrollér først personnavne, termer og stil, og oversæt derefter brugerfladen og dialogen i portioner. Kontrollér skrifttyper, variabler og tags før eksport. Pak det eksporterede spil ud, og afprøv menuer, gemte spil og forgreninger i selve spillet.

## 19. Forbrugsstatistik

Filtrér efter tidsrum, projekt, udbyder og model. Klik på en forespørgsel for at se detaljerne. Angiv priser pr. million tokens. Et tomt felt betyder ukendt pris, og nul betyder gratis. Priser kan fastsættes pr. tidsrum. Genberegning af tidligere omkostninger skal bekræftes særskilt.

### Forespørgselslog

Detaljerne for de seneste cirka 500 forespørgsler kan indeholde originaltekst og oversættelser. Hvis du rydder detaljerne, slettes forespørgsler og svar fra alle projekter. Forbrugsoversigten bevares.

`data/app.db`

> Efter opgradering fra v0.5.16 kan du se gemte oplysninger om tidligere forespørgsler, men de tæller ikke med i det samlede forbrug. Tjek tidligere udgifter på udbyderens fakturaer.

## 20. Præferencer

Programmet følger som standard systemsproget. Sprogvalget påvirker også prompts og nye analyser. Et skift af brugerfladens sprog ændrer ikke eksisterende oversættelser. Præferencer gemmes automatisk. Hvis det mislykkes, kan du prøve igen. Flytning af datamappen kræver særskilt bekræftelse.

Vælg ét af de 41 målsprog, når du opretter et projekt. Som standard følger målsproget brugerfladens sprog. Du kan også vælge det i indstillingerne. Opret et nyt projekt ud fra det oprindelige spil for at oversætte til et andet sprog.

## 21. Projektsprog

Kildesproget kan genkendes automatisk eller angives manuelt. Rettelser på enkelte linjer har forrang for fil- og sceneindstillinger. Navnet på det oversættelseslag, der skrives til, skelner mellem store og små bogstaver. Migrering udfylder kun tomme felter og bevarer manuelle tilknytninger. Efter arkivering af inaktive oversættelseslag kan du se en forhåndsvisning af gendannelsen for hver batch.

Kontrollér målsproget og det lag, der skrives til, første gang du åbner et ældre projekt. Bekræftelse af sproget konverterer ikke oversættelserne. Se først de berørte elementer, og vælg derefter, om de skal migreres, arkiveres eller gendannes.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Projektoversigt

Se, hvor langt oversættelsen er nået, og få forslag til næste trin. Fra kontrollen før oversættelse kan du gå videre til navnetilknytninger eller gennemgang af indlejret tekst. Du kan altid åbne introduktionsguiden igen fra menuen Hjælp.

Kontrollér først personnavne, termer og stil, og oversæt derefter brugerfladen og dialogen i portioner. Kontrollér skrifttyper, variabler og tags før eksport. Pak det eksporterede spil ud, og afprøv menuer, gemte spil og forgreninger i selve spillet.

### Opgavecenter

Opdatér siden for at se opgaverne igen. Hvis en opgave kræver bekræftelse, skal du åbne den og kontrollere, hvad der skal afklares, før du fortsætter.

Når browseren lukkes, fortsætter opgaverne, så længe baggrundstjenesten kører. Åbn brugerfladen igen for at se status. Opgaverne afbrydes, hvis du lukker tjenesten.

Efter en fejl eller afbrydelse skal du først finde den oprindelige opgave i opgavecenteret. Hvis den kan køres igen, behandles kun uafsluttede elementer fra den oprindelige afgrænsning. Kan den ikke bekræftes, skal du gå tilbage til den oprindelige side og vælge igen. Allerede afsendte forespørgsler kan stadig koste penge.
