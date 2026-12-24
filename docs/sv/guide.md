# Översättningsverktyg för Ren'Py · Användarhandbok

[README](README.md) · [Ladda ned](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Använd översättningsverktyget för Ren'Py för att importera en spelmapp eller ZIP-fil till ett lokalt projekt, granska översättningarna och exportera en kopia av spelet för testning.

> Importera bara spel som du litar på och har tillstånd att bearbeta. Anrop till modellen kan innehålla källtext, översättningar och kontext och kan medföra kostnader. Börja med att provöversätta en liten mängd text.

Modellinställningar → Projekthantering → Namn och rollfigurer → Gränssnittstexter → Dialoger → Teckensnittsinställningar → Exportera spel

## 1. Modellinställningar

![Modellinställningar](../screenshots/07-settings.png)

Välj en leverantör eller ange en egen kompatibel slutpunkt. Fyll i nyckeln och modellens ID och kontrollera kontextfönstret och den maximala utdatalängden. Testa anslutningen, spara konfigurationen och aktivera den.

Den aktiva konfigurationen gäller alla projekt. När modellistan hämtas görs bara en förfrågan till katalogen. Ange tjänstens faktiska gränser. Token för resonemang kan räknas in i gränsen för utdata. Fyll i maximal utdatalängd igen om fältet är tomt efter en uppgradering.

I de avancerade inställningarna kan du ändra temperaturen och resonemangsläget. Explicit cachning är avstängd som standard och fungerar bara med vissa kombinationer av slutpunkt och modell. Skrivning till eller lagring i cachen kan kosta pengar.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Sökvägsinställningar

![Sökvägsinställningar](../screenshots/11-paths.png)

Programmet söker efter rätt SDK för motorversionen och försöker ladda ned det om det saknas. Kontrollera uppgiftsloggen om en ersättningsversion används. Vänta tills uppgifterna är klara och välj en tom mapp innan du flyttar data. Stäng inte programmet under flytten.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Exportera ett projektpaket, stäng av bakgrundstjänsten och kopiera sedan hela datamappen innan du uppgraderar programmet. Spara en separat säkerhetskopia av spelfilerna. Vid återgång öppnar du kopian från före uppgraderingen i den gamla versionen och sparar översättningarna från den nya versionen separat.

> Spara en fullständig säkerhetskopia utanför båda mapparna och lämna plats för en komplett kopia. Appen kopierar och kontrollerar filerna före bytet och tar sedan bara bort identiska original. En uppdatering kräver ingen flytt.

## 3. Projekthantering

![Projekthantering](../screenshots/01-projects.png)

Välj ett av de 41 målspråken när du skapar ett projekt. Målspråket följer normalt gränssnittets språk. Du kan även ange det i inställningarna. Skapa ett nytt projekt från originalspelet om du vill översätta till ett annat språk.

Välj originalspelets mapp med undermappen game. Du kan också ladda upp en ZIP-fil eller skapa ett projekt från en säkerhetskopia. Om källkoden saknas kan unrpyc behövas. Om en översättning till målspråket hittas kan du behålla den, ta bort den enbart från arbetskopian eller avbryta.

![Projekthantering](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Projektpaketet sparar översättningsarbetet. Säkerhetskopian av originalspelet används för reparationer eller för att skapa ett nytt projekt. Det exporterade spelet används för testning. De tre kan inte ersätta varandra.

### Säkerhetskopior av spel

När du tar bort ett projekt behålls säkerhetskopian av originalspelet. För äldre projekt kan du lägga till en säkerhetskopia av samma version. Om du byter den externa säkerhetskopieringsmappen ligger befintliga säkerhetskopior kvar där de sparades. Kontrollera kopplade projekt innan du rensar.

`backups/originals/` · SHA-256

## 4. Namn och rollfigurer

![Namn och rollfigurer](../screenshots/02-names.png)

Bestäm först hur huvudpersonernas namn ska översättas. Massåtgärder fyller bara i uppgifter som saknas. Alternativet att behålla originalnamnet påverkar redan kopplade texter. När du rensar översatta namn tas de manuellt angivna namnen bort för de valda rollfigurerna. När du rensar analysen tas bara profilerna bort.

### Granska namnkopplingar

Jämför originaltexten med översättningen och bekräfta kopplingen, koppla manuellt eller ignorera posten. Redan behandlade poster kan återställas. Markering via tabellhuvudet omfattar alla sidor med filtrerade resultat. Kontrollera antalet innan du skickar in ändringarna.

Kontrollera först vad som ska granskas och hur befintliga resultat ska hanteras. Vid granskning av personnamn kan du välja att bara ta fram förslag eller att automatiskt tillämpa resultat som uppfyller villkoren. När du ångrar en omgång bevaras senare ändringar.

> Importera bara spel som du litar på och har tillstånd att bearbeta. Anrop till modellen kan innehålla källtext, översättningar och kontext och kan medföra kostnader. Börja med att provöversätta en liten mängd text.

## 5. Gränssnittstexter

![Gränssnittstexter](../screenshots/03-strings.png)

Sök i originaltexten eller översättningen. Markera den aktuella sidan via tabellhuvudet eller alla filtrerade resultat via menyn. När du översätter markerade poster fylls bara tomma fält i. Klicka på översättningen för att redigera den och spara med Ctrl/⌘+Enter. Kontrollera variabler och taggar i förhandsvisningen innan du ersätter text i flera poster.

### Inbäddad text

Den lokala genomsökningen anropar ingen modell. Kontrollera källkoden så att nycklar i spellogiken inte behandlas som text som visas i spelet. Vid AI-granskning skickas den berörda koden. När extraheringen tillämpas behandlas alla väntande poster oavsett aktuellt filter.

Efter ett fel eller avbrott kontrollerar du först den ursprungliga uppgiften i uppgiftscentret. Vid ett nytt försök bearbetas bara oavslutade poster i det ursprungliga urvalet. Om urvalet inte går att bekräfta går du tillbaka till den ursprungliga sidan och väljer på nytt. Redan skickade anrop kan fortfarande debiteras.

## 6. Dialoger

![Dialoger](../screenshots/04-dialogue.png)

Filtrera efter rollfigur. I menyn med fler alternativ kan du skriva eller generera en stilguide. Det fördjupade läget använder allt referensmaterial. Det enklare läget behåller termer, namn och översättningsförslag. Det rena batchläget bifogar inget referensmaterial.

### Finjustera och stoppa

Antalet referensposter kan ställas in på 0–200. Batchbearbetning använder bara sammanhanget före första posten i varje batch. Batchstorleken anpassas automatiskt. Om du väljer att stoppa efter den aktuella batchen väntar programmet på svar på redan skickade förfrågningar och sparar giltiga översättningar.

Efter ett fel eller avbrott kontrollerar du först den ursprungliga uppgiften i uppgiftscentret. Vid ett nytt försök bearbetas bara oavslutade poster i det ursprungliga urvalet. Om urvalet inte går att bekräfta går du tillbaka till den ursprungliga sidan och väljer på nytt. Redan skickade anrop kan fortfarande debiteras.

## 7. Ordlista

![Ordlista](../screenshots/05-glossary.png)

Lägg till originaltext, översättning och typ. Filtrera efter källa och klicka på översättningen för att redigera den. Om du har markerat poster på flera sidor rensar funktionen Rensa bara översättningarna. Med Ta bort raderas de markerade termerna permanent.

När ordlistan är aktiverad kan relevanta termer användas som stöd vid kommande översättningar. Ändringar i ordlistan skriver inte om befintliga översättningar.

## 8. Exportera och importera översättningar

Du kan exportera till Excel, Word, TXT eller JSON. Vid återimport från JSON matchas posterna efter originaltexten. Ett Word-dokument för översättning läses tillbaka rad för rad. Behåll typ, omfattning, radantal och ordning. Vid import mellan projekt måste målspråket vara detsamma. Förhandsgranska konflikterna först.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Projektpaketet sparar översättningsarbetet. Säkerhetskopian av originalspelet används för reparationer eller för att skapa ett nytt projekt. Det exporterade spelet används för testning. De tre kan inte ersätta varandra.

## 9. Diagram över berättelsens förgreningar

![Diagram över berättelsens förgreningar](../screenshots/09-story-graph.png)

När diagrammet har skapats kan du fälla ut grenar, söka efter scener eller hoppa till ett slut. Om du bygger om diagrammet kan modellen anropas igen. Dynamiska hopp kan saknas. AI-sammanfattningarna är avsedda som stöd. Experimentell återgivning via spelmotorn kör spelkod. Aktivera den bara för spel du litar på.

## 10. Relationsdiagram för rollfigurer

![Relationsdiagram för rollfigurer](../screenshots/10-relations.png)

Filtrera efter grupptillhörighet eller se vilka rollfigurer som förekommer tillsammans. AI kan dra felaktiga slutsatser om relationer. Du kan lägga till relationer manuellt, och de finns kvar när diagrammet genereras på nytt. Inställningen för återgivning via spelmotorn delas med berättelsediagrammet.

## 11. Exportera spel

![Exportera spel](../screenshots/06-export.png)

Lägg först till teckensnitt och gå igenom oöversatta poster och exportvarningar. Beroende på vad spelet stöder kan du välja standardspråk, en flytande ikon eller en inbyggd knapp. Om spelet redan har en språkmeny, testa exporten med den menyn.

Rätta skadade variabler eller taggar i varje berörd post. Annars behåller de posterna källtexten vid export. Om en översättning strider mot en term eller ett personnamn med samma namn har postens översättning företräde.

Vid export kontrolleras om det finns kompileringsfel. Automatisk korrigering kan anropa modellen, skriva om översättningar eller hoppa över problematisk inbäddad text. Om exporten fortfarande misslyckas, använd uppgiftsloggen för att hitta och kontrollera det berörda skriptet.

`exports/<project>/<project>-translated.zip`

Kontrollera först personnamn, termer och stil. Översätt sedan gränssnittet och dialogerna i omgångar. Kontrollera typsnitt, variabler och taggar före export. Packa upp det exporterade spelet och testa menyer, sparfiler och förgreningar i själva spelet.

## 12. Uppdatera spelversionen och reparera projektet

När en ny spelversion finns väljer du versionsuppdatering, anger den nya versionen av originalspelet och går igenom uppdateringsrapporten. Vanliga programuppgraderingar migrerar projektdatabasen automatiskt. Om ett äldre projekt får exportproblem reparerar du det med originalspelet i samma version eller en kopplad säkerhetskopia. Undvik redan översatta exportpaket.

### Uppgradering och återgång till tidigare version

Exportera ett projektpaket, stäng av bakgrundstjänsten och kopiera sedan hela datamappen innan du uppgraderar programmet. Spara en separat säkerhetskopia av spelfilerna. Vid återgång öppnar du kopian från före uppgraderingen i den gamla versionen och sparar översättningarna från den nya versionen separat.

> Du kan välja installationsspråk. Första gången förväljs visningsspråket i Windows eller engelska om språket saknas. Vid uppdatering förväljs det senaste valet och vid avinstallation används installationsspråket. I Windows sparas data som standard vid avinstallation. Vid interaktiv avinstallation kan du bekräfta att appdata i den angivna mappen ska tas bort, inklusive projekt och lokala säkerhetskopior. Vid tyst avinstallation sparas data alltid.

**Windows · v0.1.0–v0.5.16**　Vid avinstallation i Windows tas hela installationsmappen bort. Spara data och säkerhetskopior utanför mappen.

Kontrollera målspråket och vilket lager som används för skrivning när du öppnar ett äldre projekt för första gången. Bekräftelse av språket konverterar inga översättningar. Förhandsgranska de berörda posterna innan du väljer om de ska migreras, arkiveras eller återställas.

## 13. Promptinställningar

Projektmallar har företräde framför globala mallar. Gränssnittsspråket avgör vilken uppsättning mallar som används. Äldre anpassningar för förenklad kinesiska finns kvar under det språket. Om målvariabler saknas, kontrollera mallen innan du bekräftar fortsatt användning eller byter till den inbyggda mallen. Förhandsvisningen offline använder syntetiska exempel.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Programlogg

Filtrera efter sökord, loggnivå och modul. I logginställningarna kan du exportera ett diagnostikpaket där känsliga uppgifter har maskerats eller tillfälligt aktivera detaljerad loggning. Loggar sparas som standard i 30 dagar. Om du förkortar perioden raderas utgångna loggar permanent. Loggar över modellförfrågningar hanteras separat.

`logs/` · `app.log`

### Förfrågningslogg

Detaljerna för de cirka 500 senaste förfrågningarna kan innehålla originaltext och översättning. Om du rensar detaljerna tas förfrågningar och svar bort för alla projekt. Användningssammanställningen finns kvar.

## 15. Schemalagda uppgifter

Välj projekt och omfattning och ställ in en nedräkning, en tidpunkt eller ett tidsfönster. Tidsfönstret kan sträcka sig över midnatt. Pågående uppgifter avbryts när tidsfönstret löper ut. Körningar som missas när tjänsten är avstängd tas inte igen. Kontrollera mallar som kräver bekräftelse manuellt innan du startar.

`23:00–05:00`

När du stänger webbläsaren fortsätter uppgifterna så länge bakgrundstjänsten körs. Öppna gränssnittet igen för att se förloppet. Om du stänger av tjänsten avbryts uppgifterna.

Efter ett fel eller avbrott kontrollerar du först den ursprungliga uppgiften i uppgiftscentret. Vid ett nytt försök bearbetas bara oavslutade poster i det ursprungliga urvalet. Om urvalet inte går att bekräfta går du tillbaka till den ursprungliga sidan och väljer på nytt. Redan skickade anrop kan fortfarande debiteras.

## 16. MCP-anslutning

![MCP-anslutning](../screenshots/12-mcp.png)

Kopiera den faktiska slutpunkten när funktionen har aktiverats och välj Streamable HTTP i klienten. Anslut på nytt när du växlar mellan ett urval av verktyg och alla verktyg. Token skyddar enbart MCP-slutpunkten. Det lokala Web API omfattas inte av skyddet. Ge bara betrodda klienter tillgång.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Teckensnitt i programmet

Lägg till teckensnitt som innehåller de tecken du behöver och får distribueras. Du kan markera flera filer samtidigt. Exporten stoppas om det inte finns något användbart teckensnitt. Kontrollera vilka projekt som använder teckensnittet innan du tar bort det.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Teckensnittsinställningar

Ange ett standardteckensnitt som ersättning för det aktuella projektet. För varje teckensnitt kan du också behålla originalet eller välja en annan ersättning. Exportera på nytt efter ändringar och kontrollera om tecken saknas samt hur sammanbindningar, radbrytningar och höger-till-vänster-layout återges i spelet.

Kontrollera först personnamn, termer och stil. Översätt sedan gränssnittet och dialogerna i omgångar. Kontrollera typsnitt, variabler och taggar före export. Packa upp det exporterade spelet och testa menyer, sparfiler och förgreningar i själva spelet.

## 19. Användningsstatistik

Filtrera efter tidsperiod, projekt, leverantör och modell. Klicka på en förfrågan för att se detaljerna. Ange pris per miljon token. Ett tomt prisfält betyder att priset är okänt, och noll betyder att användningen är gratis. Priser kan anges per tidsperiod. Omräkning av tidigare kostnader kräver separat bekräftelse.

### Förfrågningslogg

Detaljerna för de cirka 500 senaste förfrågningarna kan innehålla originaltext och översättning. Om du rensar detaljerna tas förfrågningar och svar bort för alla projekt. Användningssammanställningen finns kvar.

`data/app.db`

> Efter uppgradering från v0.5.16 kan du se sparade uppgifter om tidigare anrop, men de ingår inte i den totala användningen. Kontrollera tidigare kostnader på leverantörens fakturor.

## 20. Inställningar

Programmet följer som standard systemspråket. Språkvalet påverkar också prompter och nya analyser. Ett byte av gränssnittsspråk ändrar inga befintliga översättningar. Inställningarna sparas automatiskt. Om det misslyckas kan du försöka igen. En flytt av datamappen kräver separat bekräftelse.

Välj ett av de 41 målspråken när du skapar ett projekt. Målspråket följer normalt gränssnittets språk. Du kan även ange det i inställningarna. Skapa ett nytt projekt från originalspelet om du vill översätta till ett annat språk.

## 21. Projektspråk

Källspråket kan identifieras automatiskt eller anges manuellt. Korrigeringar på enskilda rader har företräde framför fil- och sceninställningar. För översättningslagret som ändringarna skrivs till har stora och små bokstäver betydelse. Migrering fyller bara i tomma fält och bevarar manuella kopplingar. När inaktiva översättningslager har arkiverats kan du förhandsgranska återställningen per batch.

Kontrollera målspråket och vilket lager som används för skrivning när du öppnar ett äldre projekt för första gången. Bekräftelse av språket konverterar inga översättningar. Förhandsgranska de berörda posterna innan du väljer om de ska migreras, arkiveras eller återställas.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Projektöversikt

Se hur översättningen fortskrider och vilka nästa steg som föreslås. Via kontrollen före översättning går du vidare till namnkopplingar eller granskning av inbäddad text. Du kan öppna introduktionsguiden igen när som helst via hjälpmenyn.

Kontrollera först personnamn, termer och stil. Översätt sedan gränssnittet och dialogerna i omgångar. Kontrollera typsnitt, variabler och taggar före export. Packa upp det exporterade spelet och testa menyer, sparfiler och förgreningar i själva spelet.

### Uppgiftscenter

Uppdatera sidan för att visa uppgifterna på nytt. Om en bekräftelse krävs, öppna den berörda uppgiften och kontrollera vad som behöver åtgärdas innan du fortsätter.

När du stänger webbläsaren fortsätter uppgifterna så länge bakgrundstjänsten körs. Öppna gränssnittet igen för att se förloppet. Om du stänger av tjänsten avbryts uppgifterna.

Efter ett fel eller avbrott kontrollerar du först den ursprungliga uppgiften i uppgiftscentret. Vid ett nytt försök bearbetas bara oavslutade poster i det ursprungliga urvalet. Om urvalet inte går att bekräfta går du tillbaka till den ursprungliga sidan och väljer på nytt. Redan skickade anrop kan fortfarande debiteras.
