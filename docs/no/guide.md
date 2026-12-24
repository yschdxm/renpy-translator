# Oversettelsesverktøy for Ren'Py · Brukerveiledning

[README](README.md) · [Last ned](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Bruk oversettelsesverktøyet for Ren'Py til å importere en spillmappe eller ZIP-fil til et lokalt prosjekt, gå gjennom oversettelsene og eksportere en kopi av spillet som kan testes.

> Importer bare spill du stoler på og har tillatelse til å behandle. Modellforespørsler kan inneholde kildetekst, oversettelser og kontekst og kan medføre kostnader. Prøv først å oversette litt tekst.

Modelloppsett → Prosjektadministrasjon → Navn og figurer → Grensesnitttekster → Dialoger → Skriftoppsett → Eksportere spillet

## 1. Modelloppsett

![Modelloppsett](../screenshots/07-settings.png)

Velg en leverandør eller angi et eget kompatibelt endepunkt. Oppgi nøkkelen og modellens ID, og kontroller kontekstvinduet og maksimal utdatalengde. Test tilkoblingen, lagre konfigurasjonen og aktiver den.

Det aktive oppsettet gjelder alle prosjekter. Når modellisten hentes, gjøres det bare et oppslag i katalogen. Oppgi de faktiske grensene for tjenesten. Tokener brukt til resonnering kan telle med i grensen for utdata. Fyll inn maksimal utdatalengde på nytt hvis feltet er tomt etter en oppgradering.

I avanserte innstillinger kan du justere temperatur og resonneringsmodus. Eksplisitt hurtigbufring er slått av som standard og fungerer bare med enkelte kombinasjoner av endepunkt og modell. Skriving til eller lagring i hurtigbufferen kan koste penger.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Stiinnstillinger

![Stiinnstillinger](../screenshots/11-paths.png)

Programmet leter etter et SDK som passer til motorversjonen, og prøver å laste det ned hvis det mangler. Sjekk oppgaveloggen hvis en alternativ versjon brukes. Vent til oppgavene er ferdige før du flytter data, og velg en tom mappe. Ikke lukk programmet under flyttingen.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Før du oppgraderer programmet, eksporterer du en prosjektpakke, avslutter bakgrunnstjenesten og kopierer hele datamappen. Ta en separat sikkerhetskopi av spillfilene. Ved tilbakeføring åpner du kopien fra før oppgraderingen med den gamle versjonen og tar vare på oversettelsene fra den nye versjonen separat.

> Lagre en full sikkerhetskopi utenfor begge mappene og sett av plass til en komplett kopi. Appen kopierer og kontrollerer filene før byttet og fjerner deretter bare identiske originaler. En oppdatering krever ingen flytting.

## 3. Prosjektadministrasjon

![Prosjektadministrasjon](../screenshots/01-projects.png)

Velg ett av de 41 målspråkene når du oppretter et prosjekt. Målspråket følger grensesnittspråket som standard. Du kan også angi målspråket i innstillingene. Opprett et nytt prosjekt fra originalspillet hvis du vil oversette til et annet språk.

Velg mappen til originalspillet som inneholder undermappen game. Du kan også laste opp en ZIP-fil eller opprette et prosjekt fra en sikkerhetskopi. Hvis kildekoden mangler, kan unrpyc være nødvendig. Hvis det finnes en oversettelse til målspråket, kan du beholde den, fjerne den bare fra arbeidskopien eller avbryte.

![Prosjektadministrasjon](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Prosjektpakken tar vare på oversettelsesarbeidet. Sikkerhetskopien av originalspillet brukes til reparasjon eller til å opprette et nytt prosjekt. Det eksporterte spillet brukes til testing. De tre kan ikke erstatte hverandre.

### Sikkerhetskopier av spill

Når et prosjekt slettes, beholdes sikkerhetskopien av originalspillet. Du kan legge til en sikkerhetskopi av samme versjon for et eldre prosjekt. Når du endrer den eksterne mappen for sikkerhetskopier, blir de gamle kopiene liggende. Sjekk tilknyttede prosjekter før du rydder opp.

`backups/originals/` · SHA-256

## 4. Navn og figurer

![Navn og figurer](../screenshots/02-names.png)

Fastsett først de oversatte navnene på hovedfigurene. Massehandlinger fyller bare ut det som mangler. Valget om å beholde originalnavnet påvirker tekster som allerede er knyttet til figuren. Når du tømmer navneoversettelsene, fjernes de manuelt angitte navnene for de valgte figurene. Når du tømmer analysen, fjernes bare profilene.

### Kontrollere navnekoblinger

Sammenlign originaltekst og oversettelse, og bekreft koblingen, koble manuelt eller ignorer oppføringen. Du kan angre handlinger på oppføringer som er behandlet. Valg via tabelloverskriften omfatter alle sider med filtrerte treff. Sjekk antallet før du sender inn endringene.

Kontroller først hva som sendes til gjennomgang, og hvordan eksisterende resultater skal håndteres. Ved gjennomgang av personnavn kan du velge å bare generere forslag eller automatisk bruke resultater som oppfyller vilkårene. Når du angrer en bolk, beholdes senere endringer.

> Importer bare spill du stoler på og har tillatelse til å behandle. Modellforespørsler kan inneholde kildetekst, oversettelser og kontekst og kan medføre kostnader. Prøv først å oversette litt tekst.

## 5. Grensesnitttekster

![Grensesnitttekster](../screenshots/03-strings.png)

Søk i originalteksten eller oversettelsen. Bruk tabelloverskriften for å velge gjeldende side, eller menyen for å velge alle filtrerte treff. Når du oversetter de valgte oppføringene, fylles bare tomme felt ut. Klikk på oversettelsen for å redigere den, og lagre med Ctrl/⌘+Enter. Sjekk variabler og tagger i forhåndsvisningen før du erstatter tekst i flere oppføringer.

### Innebygd tekst

Det lokale søket kaller ikke opp noen modell. Sjekk kildekoden slik at nøkler i spillogikken ikke behandles som synlig tekst. Ved KI-gjennomgang sendes den relevante koden. Når du tar i bruk uttrekket, behandles alle ventende oppføringer uavhengig av gjeldende filter.

Etter en feil eller et avbrudd sjekker du først den opprinnelige oppgaven i oppgavesenteret. Ved et nytt forsøk behandles bare uferdige oppføringer fra det opprinnelige utvalget. Hvis utvalget ikke kan bekreftes, går du tilbake til den opprinnelige siden og velger på nytt. Forespørsler som allerede er sendt, kan fortsatt bli fakturert.

## 6. Dialoger

![Dialoger](../screenshots/04-dialogue.png)

Filtrer etter figur. I menyen for flere valg kan du skrive eller generere en stilguide. Den grundige modusen bruker alt referansematerialet. Den enklere modusen beholder termer, navn og oversettelsesforslag. Ren batchmodus legger ikke ved referansemateriale.

### Finjustering og stopp

Antallet referanseoppføringer kan settes til 0–200. Batchbehandling bruker bare konteksten før den første oppføringen i hver batch. Antallet oppføringer per batch justeres automatisk. Hvis du velger å stoppe etter gjeldende batch, venter programmet på svar på forespørsler som allerede er sendt, og lagrer gyldige oversettelser.

Etter en feil eller et avbrudd sjekker du først den opprinnelige oppgaven i oppgavesenteret. Ved et nytt forsøk behandles bare uferdige oppføringer fra det opprinnelige utvalget. Hvis utvalget ikke kan bekreftes, går du tilbake til den opprinnelige siden og velger på nytt. Forespørsler som allerede er sendt, kan fortsatt bli fakturert.

## 7. Ordliste

![Ordliste](../screenshots/05-glossary.png)

Legg til originaltekst, oversettelse og type. Filtrer etter kilde, og klikk på oversettelsen for å rette den. Når du har valgt oppføringer på flere sider, fjerner Tøm bare oversettelsene. Slett fjerner de valgte termene permanent.

Når ordlisten er aktivert, kan relevante termer brukes som referanse i senere oversettelser. Endringer i termer skriver ikke om eksisterende oversettelser.

## 8. Eksportere og importere oversettelser

Du kan eksportere til Excel, Word, TXT eller JSON. Ved tilbakeimport fra JSON kobles oppføringene sammen ut fra originalteksten. Et Word-dokument for oversettelse leses tilbake linje for linje. Behold type, omfang, antall linjer og rekkefølge. Ved import mellom prosjekter må målspråket være det samme. Se gjennom konfliktene i forhåndsvisningen først.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Prosjektpakken tar vare på oversettelsesarbeidet. Sikkerhetskopien av originalspillet brukes til reparasjon eller til å opprette et nytt prosjekt. Det eksporterte spillet brukes til testing. De tre kan ikke erstatte hverandre.

## 9. Diagram over forgreninger i handlingen

![Diagram over forgreninger i handlingen](../screenshots/09-story-graph.png)

Når diagrammet er bygget, kan du åpne grener, søke etter scener eller hoppe til en avslutning. Hvis du bygger diagrammet på nytt, kan modellen bli kalt opp igjen. Dynamiske hopp kan mangle. KI-sammendragene er veiledende. Eksperimentell visning med spillmotoren kjører spillkode. Slå den bare på for spill du stoler på.

## 10. Relasjonsdiagram for figurer

![Relasjonsdiagram for figurer](../screenshots/10-relations.png)

Filtrer etter hvilken gruppe figurene tilhører, eller se hvilke figurer som opptrer sammen. KI kan trekke feil slutninger om relasjoner. Du kan legge til relasjoner manuelt, og disse beholdes når diagrammet genereres på nytt. Innstillingen for visning med spillmotoren deles med handlingsdiagrammet.

## 11. Eksportere spillet

![Eksportere spillet](../screenshots/06-export.png)

Legg først til skrifttyper og sjekk uoversatte oppføringer og eksportadvarsler. Avhengig av hva spillet støtter, kan du velge standardspråk, et flytende ikon eller en innebygd knapp. Hvis spillet allerede har en språkmeny, tester du eksporten med den menyen.

Rett opp skadde variabler eller tagger i hver berørte oppføring. Ellers beholder disse oppføringene kildeteksten ved eksport. Hvis oversettelsen er i konflikt med en term eller et personnavn med samme navn, har oppføringens oversettelse forrang.

Ved eksport kontrolleres det om det finnes kompileringsfeil. Automatisk retting kan bruke modellen, skrive om oversettelser eller hoppe over innebygd tekst som skaper problemer. Hvis eksporten fortsatt mislykkes, bruker du oppgaveloggen til å finne og sjekke det aktuelle skriptet.

`exports/<project>/<project>-translated.zip`

Kontroller først personnavn, termer og stil. Oversett deretter grensesnitt og dialog i bolker. Kontroller skrifttyper, variabler og tagger før eksport. Pakk ut det eksporterte spillet og test menyer, lagrede spill og forgreninger i selve spillet.

## 12. Oppdatere spillversjonen og reparere prosjektet

Når en ny spillversjon er tilgjengelig, velger du versjonsoppdatering, angir den nye versjonen av originalspillet og leser oppdateringsrapporten. Vanlige programoppgraderinger migrerer prosjektdatabasen automatisk. Ved eksportproblemer i eldre prosjekter bruker du originalspillet i samme versjon eller en tilknyttet sikkerhetskopi til å reparere prosjektet. Unngå å bruke en ferdig oversatt eksportpakke.

### Oppgradering og tilbakeføring

Før du oppgraderer programmet, eksporterer du en prosjektpakke, avslutter bakgrunnstjenesten og kopierer hele datamappen. Ta en separat sikkerhetskopi av spillfilene. Ved tilbakeføring åpner du kopien fra før oppgraderingen med den gamle versjonen og tar vare på oversettelsene fra den nye versjonen separat.

> Du kan velge installasjonsspråk. Første gang er visningsspråket i Windows forhåndsvalgt, ellers engelsk. Oppdateringer foreslår forrige valg, og avinstallering bruker installasjonsspråket. I Windows beholdes data som standard ved avinstallering. Ved interaktiv avinstallering kan du bekrefte sletting av appdata i den viste mappen, inkludert prosjekter og lokale sikkerhetskopier. Ved stille avinstallering beholdes data alltid.

**Windows · v0.1.0–v0.5.16**　I Windows slettes hele installasjonsmappen ved avinstallering. Lagre data og sikkerhetskopier utenfor mappen.

Kontroller målspråket og hvilket lag det skrives til første gang du åpner et eldre prosjekt. Å bekrefte språket konverterer ikke oversettelsene. Forhåndsvis de berørte oppføringene før du bestemmer om de skal migreres, arkiveres eller gjenopprettes.

## 13. Promptinnstillinger

Prosjektmaler har forrang foran globale maler. Språket i grensesnittet avgjør hvilket sett med maler som brukes. Eldre tilpasninger for forenklet kinesisk ligger fortsatt under dette språket. Hvis målvariabler mangler, må du sjekke malen før du bekrefter videre bruk eller går over til den innebygde malen. Frakoblet forhåndsvisning bruker syntetiske eksempler.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Programlogg

Filtrer etter søkeord, loggnivå og modul. I logginnstillingene kan du eksportere en diagnostikkpakke der sensitive opplysninger er skjult, eller slå på detaljert logging midlertidig. Loggene beholdes som standard i 30 dager. Hvis du forkorter perioden, slettes utløpte logger permanent. Logger for modellforespørsler administreres separat.

`logs/` · `app.log`

### Forespørselslogg

Detaljene for de rundt 500 nyeste forespørslene kan inneholde originaltekst og oversettelser. Når du tømmer detaljene, slettes forespørsler og svar for alle prosjekter. Brukssammendraget beholdes.

## 15. Planlagte oppgaver

Velg prosjekt og omfang, og angi en nedtelling, et tidspunkt eller et tidsrom. Et tidsrom kan gå over midnatt. Oppgaver som pågår når tidsrommet utløper, avbrytes. Kjøringer som ble hoppet over mens tjenesten var stoppet, tas ikke igjen. Gå gjennom maler som venter på bekreftelse, manuelt før du starter.

`23:00–05:00`

Når du lukker nettleseren, fortsetter oppgavene så lenge bakgrunnstjenesten kjører. Åpne grensesnittet på nytt for å se fremdriften. Hvis du avslutter tjenesten, avbrytes oppgavene.

Etter en feil eller et avbrudd sjekker du først den opprinnelige oppgaven i oppgavesenteret. Ved et nytt forsøk behandles bare uferdige oppføringer fra det opprinnelige utvalget. Hvis utvalget ikke kan bekreftes, går du tilbake til den opprinnelige siden og velger på nytt. Forespørsler som allerede er sendt, kan fortsatt bli fakturert.

## 16. MCP-tilkobling

![MCP-tilkobling](../screenshots/12-mcp.png)

Når funksjonen er aktivert, kopierer du det faktiske endepunktet og velger Streamable HTTP i klienten. Koble til på nytt når du bytter mellom et utvalg av verktøy og alle verktøyene. Tokenet beskytter bare MCP-endepunktet. Det lokale Web API-et omfattes ikke av beskyttelsen. Gi bare klienter du stoler på, tilgang.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Skrifttyper i programmet

Legg til skrifttyper som inneholder tegnene du trenger, og som du har lov til å distribuere. Du kan velge flere filer samtidig. Eksporten stopper hvis det ikke finnes noen brukbar skrifttype. Sjekk hvilke prosjekter som bruker skrifttypen før du sletter den.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Skriftoppsett

Velg en standard erstatningsskrift for det gjeldende prosjektet. For hver enkelt skrifttype kan du også beholde originalen eller velge en annen erstatning. Eksporter på nytt etter endringer og se etter manglende tegn i spillet. Sjekk også sammenbinding av tegn, linjeskift og oppsett fra høyre mot venstre.

Kontroller først personnavn, termer og stil. Oversett deretter grensesnitt og dialog i bolker. Kontroller skrifttyper, variabler og tagger før eksport. Pakk ut det eksporterte spillet og test menyer, lagrede spill og forgreninger i selve spillet.

## 19. Bruksstatistikk

Filtrer etter tidsrom, prosjekt, leverandør og modell. Klikk på en forespørsel for å se detaljene. Angi pris per million tokener. Tomt felt betyr ukjent pris, og null betyr gratis. Du kan angi priser for ulike tidsrom. Ny beregning av tidligere kostnader krever egen bekreftelse.

### Forespørselslogg

Detaljene for de rundt 500 nyeste forespørslene kan inneholde originaltekst og oversettelser. Når du tømmer detaljene, slettes forespørsler og svar for alle prosjekter. Brukssammendraget beholdes.

`data/app.db`

> Etter oppgradering fra v0.5.16 kan du se lagrede opplysninger om tidligere forespørsler, men de inngår ikke i samlet forbruk. Sjekk tidligere kostnader mot leverandørens fakturaer.

## 20. Innstillinger

Programmet følger systemspråket som standard. Språkvalget påvirker også prompter og nye analyser. Når du bytter språk i grensesnittet, beholdes eksisterende oversettelser. Innstillingene lagres automatisk. Du kan prøve igjen hvis lagringen mislykkes. Flytting av datamappen må bekreftes separat.

Velg ett av de 41 målspråkene når du oppretter et prosjekt. Målspråket følger grensesnittspråket som standard. Du kan også angi målspråket i innstillingene. Opprett et nytt prosjekt fra originalspillet hvis du vil oversette til et annet språk.

## 21. Prosjektspråk

Kildespråket kan gjenkjennes automatisk eller angis manuelt. Rettelser på enkeltlinjer har forrang foran fil- og sceneinnstillinger. Navnet på oversettelseslaget det skrives til, skiller mellom store og små bokstaver. Migrering fyller bare ut tomme felt og beholder manuelle koblinger. Når inaktive oversettelseslag er arkivert, kan du forhåndsvise gjenopprettingen for hver batch.

Kontroller målspråket og hvilket lag det skrives til første gang du åpner et eldre prosjekt. Å bekrefte språket konverterer ikke oversettelsene. Forhåndsvis de berørte oppføringene før du bestemmer om de skal migreres, arkiveres eller gjenopprettes.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Prosjektoversikt

Se hvor langt oversettelsen har kommet, og få forslag til neste steg. Fra kontrollen før oversettelse kan du gå til navnekoblinger eller gjennomgang av innebygd tekst. Du kan når som helst åpne veiviseren for nye brukere på nytt fra Hjelp-menyen.

Kontroller først personnavn, termer og stil. Oversett deretter grensesnitt og dialog i bolker. Kontroller skrifttyper, variabler og tagger før eksport. Pakk ut det eksporterte spillet og test menyer, lagrede spill og forgreninger i selve spillet.

### Oppgavesenter

Oppdater siden for å se oppgavene på nytt. Hvis det kreves bekreftelse, åpner du den aktuelle oppgaven og sjekker hva som må avklares før du fortsetter.

Når du lukker nettleseren, fortsetter oppgavene så lenge bakgrunnstjenesten kjører. Åpne grensesnittet på nytt for å se fremdriften. Hvis du avslutter tjenesten, avbrytes oppgavene.

Etter en feil eller et avbrudd sjekker du først den opprinnelige oppgaven i oppgavesenteret. Ved et nytt forsøk behandles bare uferdige oppføringer fra det opprinnelige utvalget. Hvis utvalget ikke kan bekreftes, går du tilbake til den opprinnelige siden og velger på nytt. Forespørsler som allerede er sendt, kan fortsatt bli fakturert.
