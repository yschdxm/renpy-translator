# Překladač pro Ren'Py · Uživatelská příručka

[README](README.md) · [Stáhnout](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Pomocí překladového nástroje pro Ren'Py importujte složku hry nebo soubor ZIP do místního projektu, zkontrolujte překlady a vyexportujte kopii hry k otestování.

> Importujte pouze hry z důvěryhodných zdrojů, které máte oprávnění zpracovávat. Požadavky na model mohou obsahovat zdrojový text, překlady a kontext a mohou být zpoplatněné. Nejdříve zkuste přeložit krátký úsek textu.

Nastavení modelu → Správa projektů → Jména a postavy → Texty rozhraní → Dialogy → Nastavení písem → Export hry

## 1. Nastavení modelu

![Nastavení modelu](../screenshots/07-settings.png)

Vyberte poskytovatele nebo nastavte vlastní kompatibilní koncový bod. Zadejte klíč a ID modelu a zkontrolujte velikost kontextového okna a maximální délku výstupu. Otestujte připojení, uložte konfiguraci a aktivujte ji.

Aktivní konfigurace platí pro všechny projekty. Načtení seznamu modelů pouze vyhledá údaje v katalogu. Limity nastavte podle skutečných omezení služby. Tokeny spotřebované při uvažování se mohou započítávat do limitu výstupu. Pokud je po aktualizaci pole maximální délky výstupu prázdné, vyplňte ho znovu.

V pokročilých nastaveních lze upravit teplotu a režim uvažování. Explicitní ukládání do mezipaměti je ve výchozím nastavení vypnuté a funguje jen u některých kombinací koncového bodu a modelu. Zápis do mezipaměti i uchovávání dat v ní mohou být zpoplatněné.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Nastavení cest

![Nastavení cest](../screenshots/11-paths.png)

Program hledá SDK podle verze herního enginu a pokusí se ho stáhnout, pokud chybí. Při použití náhradní verze zkontrolujte protokol úlohy. Před přesunem počkejte na dokončení úloh a vyberte prázdnou složku. Během přesunu program nezavírejte.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Před aktualizací programu vyexportujte balíček projektu, ukončete službu na pozadí a zkopírujte celou datovou složku. Soubory hry zazálohujte samostatně. Při návratu použijte starou verzi programu k otevření kopie z doby před aktualizací a překlady vytvořené v nové verzi si uložte zvlášť.

> Uložte úplnou zálohu mimo obě složky a vyhraďte místo pro celou kopii. Aplikace soubory před přepnutím zkopíruje a ověří, poté odstraní jen shodné originály. Samotná aktualizace přesun nevyžaduje.

## 3. Správa projektů

![Správa projektů](../screenshots/01-projects.png)

Při vytváření projektu vyberte jeden ze 41 cílových jazyků. Ve výchozím nastavení se cílový jazyk řídí jazykem rozhraní. Nastavit ho můžete i v předvolbách. Pro překlad do jiného jazyka založte nový projekt z původní hry.

Vyberte složku původní hry s podsložkou game, nahrajte ZIP nebo vytvořte projekt ze zálohy. Pokud chybí zdrojové soubory, může být potřeba unrpyc. Pokud se najde překlad do cílového jazyka, můžete ho ponechat, odstranit jej pouze z pracovní kopie nebo operaci zrušit.

![Správa projektů](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Balíček projektu uchovává práci na překladu. Záloha původní hry slouží k opravám nebo k vytvoření nového projektu. Vyexportovaná hra slouží ke zkušebnímu spuštění. Tyto tři položky se navzájem nenahrazují.

### Zálohy hry

Při odstranění projektu zůstane záloha původní hry zachována. Ke starému projektu můžete doplnit zálohu stejné verze. Změna externí složky pro zálohy nepřesune staré zálohy. Před čištěním zkontrolujte přidružené projekty.

`backups/originals/` · SHA-256

## 4. Jména a postavy

![Jména a postavy](../screenshots/02-names.png)

Nejprve stanovte překlady jmen hlavních postav. Hromadné operace doplňují pouze chybějící údaje. Volba zachování původních jmen ovlivňuje již propojené texty. Vymazání překladů jmen odstraní ručně zadané překlady u vybraných postav, zatímco vymazání analýzy odstraní pouze profily.

### Kontrola přiřazení jmen

Porovnejte originál s překladem a přiřazení potvrďte, nastavte ručně nebo položku přeskočte. Akce u již zpracovaných položek lze vrátit. Výběr v záhlaví seznamu zahrnuje všechny stránky s filtrovanými výsledky. Před odesláním zkontrolujte počet vybraných položek.

Nejprve ověřte rozsah kontroly a způsob zpracování stávajících výsledků. Při kontrole osobních jmen lze pouze vytvářet návrhy nebo automaticky použít výsledky splňující podmínky. Při vrácení dávky zůstanou pozdější úpravy zachovány.

> Importujte pouze hry z důvěryhodných zdrojů, které máte oprávnění zpracovávat. Požadavky na model mohou obsahovat zdrojový text, překlady a kontext a mohou být zpoplatněné. Nejdříve zkuste přeložit krátký úsek textu.

## 5. Texty rozhraní

![Texty rozhraní](../screenshots/03-strings.png)

Vyhledávejte v originálu nebo překladu. Pole v záhlaví tabulky vybere aktuální stránku, v nabídce můžete vybrat všechny filtrované výsledky. Překlad vybraných položek doplní pouze chybějící překlady. Kliknutím na překlad ho upravíte a zkratkou Ctrl/⌘+Enter uložíte. Před hromadným nahrazením zkontrolujte v náhledu proměnné a značky.

### Vložený text

Místní skenování nevolá model. Zkontrolujte zdrojový kód, abyste nezaměnili klíče herní logiky za zobrazovaný text. Kontrola pomocí AI odešle příslušné části kódu. Použití výsledků extrakce zpracuje všechny čekající položky bez ohledu na aktuální filtr.

Po selhání nebo přerušení nejdříve zkontrolujte původní úlohu v centru úloh. Pokud lze úlohu opakovat, zpracují se jen nedokončené položky z původního rozsahu. Pokud rozsah nelze ověřit, vraťte se na původní stránku a vyberte položky znovu. Již odeslané požadavky mohou být účtovány.

## 6. Dialogy

![Dialogy](../screenshots/04-dialogue.png)

Filtrujte podle postavy. V nabídce dalších akcí můžete napsat nebo vygenerovat stylistickou příručku. Podrobný režim využívá všechny referenční podklady, odlehčený ponechává termíny, jména a návrhy překladů a čistě dávkový režim nepřikládá žádné referenční podklady.

### Doladění a zastavení

Počet referenčních položek lze nastavit v rozsahu 0–200. U každé dávky se bere pouze kontext před její první položkou. Velikost dávky se přizpůsobuje automaticky. Volba zastavení po dokončení aktuální dávky umožní počkat na odpovědi na odeslané požadavky a uložit platné překlady.

Po selhání nebo přerušení nejdříve zkontrolujte původní úlohu v centru úloh. Pokud lze úlohu opakovat, zpracují se jen nedokončené položky z původního rozsahu. Pokud rozsah nelze ověřit, vraťte se na původní stránku a vyberte položky znovu. Již odeslané požadavky mohou být účtovány.

## 7. Glosář

![Glosář](../screenshots/05-glossary.png)

Přidejte originál, překlad a typ. Filtrujte podle zdroje a kliknutím na překlad ho upravte. U položek vybraných na více stránkách vymazání odebere pouze překlady, zatímco odstranění trvale odstraní vybrané termíny.

Po zapnutí glosáře mohou příslušné termíny sloužit jako vodítko při dalších překladech. Úpravy termínů nepřepisují existující překlady.

## 8. Export a import překladů

Překlady lze exportovat do formátů Excel, Word, TXT nebo JSON. Při zpětném importu JSON se položky párují podle původního textu. Překlady z připraveného souboru Word se zapisují po řádcích. Zachovejte typ, rozsah, počet řádků i jejich pořadí. Při importu mezi projekty se cílové jazyky musí shodovat. Nejprve si prohlédněte konflikty v náhledu.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Balíček projektu uchovává práci na překladu. Záloha původní hry slouží k opravám nebo k vytvoření nového projektu. Vyexportovaná hra slouží ke zkušebnímu spuštění. Tyto tři položky se navzájem nenahrazují.

## 9. Mapa větvení příběhu

![Mapa větvení příběhu](../screenshots/09-story-graph.png)

Po sestavení mapy můžete rozbalovat větve, hledat scény nebo přecházet na konce příběhu. Při opětovném sestavení se může znovu zavolat model. Dynamické přechody mohou chybět a souhrny AI jsou pouze orientační. Experimentální vykreslování v enginu spouští kód hry. Zapínejte je pouze u her, kterým důvěřujete.

## 10. Mapa vztahů mezi postavami

![Mapa vztahů mezi postavami](../screenshots/10-relations.png)

Filtrujte podle frakcí nebo se podívejte, které postavy vystupují společně. Závěry AI mohou být chybné. Vztahy můžete přidat ručně a při opětovném generování zůstanou zachovány. Nastavení vykreslování v enginu je společné s mapou příběhu.

## 11. Export hry

![Export hry](../screenshots/06-export.png)

Nejprve přidejte písma a zkontrolujte nepřeložené položky a upozornění k exportu. Podle možností hry vyberte výchozí jazyk, plovoucí nebo vložené tlačítko. Pokud hra už má nabídku jazyků, po exportu překlad vyzkoušejte přes tuto nabídku.

Poškozené proměnné nebo značky opravte v každé dotčené položce. Jinak se v těchto položkách při exportu ponechá zdrojový text. Pokud je překlad v rozporu se stejně pojmenovaným termínem nebo osobním jménem, má přednost překlad konkrétní položky.

Při exportu se kontrolují chyby kompilace. Automatická oprava může zavolat model, přepsat překlady nebo přeskočit problematický vložený text. Pokud export přesto selže, podle protokolu úlohy vyhledejte a zkontrolujte příslušný skript.

`exports/<project>/<project>-translated.zip`

Nejdříve zkontrolujte jména postav, terminologii a styl. Poté překládejte rozhraní a dialogy po dávkách. Před exportem zkontrolujte písma, proměnné a značky. Vyexportovanou hru rozbalte a přímo v ní vyzkoušejte nabídky, uložené pozice a větve příběhu.

## 12. Aktualizace verze hry a oprava projektu

Když vyjde nová verze hry, vyberte aktualizaci verze, zadejte novou verzi původní hry a prohlédněte si zprávu o aktualizaci. Běžná aktualizace programu automaticky provede migraci databáze projektů. Pokud se starý projekt neexportuje správně, opravte ho pomocí původní hry stejné verze nebo přidružené zálohy. Vyhněte se použití již přeloženého exportovaného balíčku.

### Aktualizace a návrat ke starší verzi

Před aktualizací programu vyexportujte balíček projektu, ukončete službu na pozadí a zkopírujte celou datovou složku. Soubory hry zazálohujte samostatně. Při návratu použijte starou verzi programu k otevření kopie z doby před aktualizací a překlady vytvořené v nové verzi si uložte zvlášť.

> Jazyk instalace lze zvolit ručně. Poprvé se předvolí jazyk zobrazení Windows, případně angličtina. Aktualizace nabídne poslední volbu a odinstalace použije jazyk instalace. Ve Windows se při odinstalaci data ve výchozím nastavení zachovají. V interaktivním režimu můžete potvrdit smazání dat aplikace ze zobrazené složky včetně projektů a místních záloh. Při tiché odinstalaci se data zachovají vždy.

**Windows · v0.1.0–v0.5.16**　Ve Windows se při odinstalaci odstraní celá instalační složka. Data a zálohy ukládejte mimo ni.

Při prvním otevření staršího projektu zkontrolujte cílový jazyk a vrstvu, do které se zapisuje. Potvrzení jazyka překlady nepřevede. Nejprve si prohlédněte dotčené položky a pak rozhodněte, zda je migrovat, archivovat nebo obnovit.

## 13. Nastavení promptů

Šablony projektu mají přednost před globálními. Jazyk rozhraní určuje, která sada šablon se použije. Starší vlastní obsah ve zjednodušené čínštině zůstává dostupný pod tímto jazykem. Pokud chybí potřebná proměnná, šablonu zkontrolujte a potvrďte její další používání, nebo zvolte vestavěnou šablonu. Náhled offline používá syntetické příklady.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Protokol aplikace

Filtrujte podle klíčového slova, úrovně a modulu. V nastavení protokolu můžete exportovat diagnostický balíček zbavený citlivých údajů nebo dočasně zapnout podrobné protokolování. Ve výchozím nastavení se záznamy uchovávají 30 dní. Zkrácením lhůty se starší záznamy trvale smažou. Záznamy požadavků na modely se spravují samostatně.

`logs/` · `app.log`

### Protokol požadavků

Podrobnosti přibližně 500 posledních požadavků mohou obsahovat originály a překlady. Vymazání podrobností odstraní požadavky a odpovědi všech projektů a zachová souhrn využití.

## 15. Naplánované úlohy

Vyberte projekt a rozsah, poté nastavte odpočet, konkrétní čas nebo časové okno. Okno může zasahovat přes půlnoc. Na jeho konci se běžící úlohy zruší. Úlohy zmeškané během odstávky služby se dodatečně nespouštějí. Pokud šablona vyžaduje potvrzení, zkontrolujte ji ručně před spuštěním.

`23:00–05:00`

Po zavření prohlížeče úlohy pokračují, dokud běží služba na pozadí. Průběh zobrazíte opětovným otevřením rozhraní. Ukončením služby se úlohy přeruší.

Po selhání nebo přerušení nejdříve zkontrolujte původní úlohu v centru úloh. Pokud lze úlohu opakovat, zpracují se jen nedokončené položky z původního rozsahu. Pokud rozsah nelze ověřit, vraťte se na původní stránku a vyberte položky znovu. Již odeslané požadavky mohou být účtovány.

## 16. Připojení přes MCP

![Připojení přes MCP](../screenshots/12-mcp.png)

Po zapnutí zkopírujte skutečnou adresu koncového bodu a v klientovi zvolte Streamable HTTP. Po přepnutí mezi výběrem nástrojů a úplnou sadou se znovu připojte. Token chrání pouze koncový bod MCP a nechrání místní Web API. Provádění operací povolte pouze důvěryhodným klientům.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Písma v aplikaci

Přidejte písma se znaky cílového jazyka, jejichž licence povoluje šíření. Můžete vybrat více souborů najednou. Pokud není k dispozici použitelné písmo, export se zastaví. Před odebráním písma zkontrolujte, které projekty ho používají.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Nastavení písem

Zvolte výchozí náhradní písmo pro aktuální projekt. U jednotlivých písem můžete také ponechat originál nebo zvolit jiné písmo. Po změnách hru znovu vyexportujte a zkontrolujte v ní chybějící znaky, spojování písmen, zalamování řádků a sazbu zprava doleva.

Nejdříve zkontrolujte jména postav, terminologii a styl. Poté překládejte rozhraní a dialogy po dávkách. Před exportem zkontrolujte písma, proměnné a značky. Vyexportovanou hru rozbalte a přímo v ní vyzkoušejte nabídky, uložené pozice a větve příběhu.

## 19. Statistiky využití

Filtrujte podle času, projektu, poskytovatele a modelu. Kliknutím na požadavek otevřete podrobnosti. Cena se zadává za milion tokenů (Token). Prázdné pole znamená neznámou cenu, nula znamená bezplatnou službu. Ceny lze nastavit podle období. Přepočet dřívějších nákladů vyžaduje samostatné potvrzení.

### Protokol požadavků

Podrobnosti přibližně 500 posledních požadavků mohou obsahovat originály a překlady. Vymazání podrobností odstraní požadavky a odpovědi všech projektů a zachová souhrn využití.

`data/app.db`

> Po aktualizaci z v0.5.16 zůstávají uložené podrobnosti starších požadavků dostupné, ale do souhrnu využití se nezapočítají. Starší poplatky ověřte na fakturách poskytovatele.

## 20. Předvolby

Aplikace ve výchozím nastavení přebírá jazyk systému. Jazyk ovlivňuje také prompty a nově vytvořené analýzy. Změna jazyka rozhraní nepřepisuje stávající překlady. Předvolby se ukládají automaticky. Pokud uložení selže, můžete ho zopakovat. Přesun složky s daty vyžaduje samostatné potvrzení.

Při vytváření projektu vyberte jeden ze 41 cílových jazyků. Ve výchozím nastavení se cílový jazyk řídí jazykem rozhraní. Nastavit ho můžete i v předvolbách. Pro překlad do jiného jazyka založte nový projekt z původní hry.

## 21. Jazyk projektu

Zdrojový jazyk lze rozpoznat automaticky nebo zadat ručně. Oprava na úrovni řádku má přednost před nastavením souboru a scény. V názvu překladové vrstvy, do které se zapisuje, se rozlišují velká a malá písmena. Migrace doplňuje pouze chybějící položky a zachovává ruční vazby. Po archivaci neaktivní vrstvy si můžete po dávkách prohlédnout, co se obnoví.

Při prvním otevření staršího projektu zkontrolujte cílový jazyk a vrstvu, do které se zapisuje. Potvrzení jazyka překlady nepřevede. Nejprve si prohlédněte dotčené položky a pak rozhodněte, zda je migrovat, archivovat nebo obnovit.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Přehled projektu

Podívejte se na průběh překladu a doporučené další kroky. Z kontroly před překladem můžete přejít k přiřazení jmen nebo ke kontrole vloženého textu. Úvodního průvodce můžete kdykoli znovu otevřít v nabídce nápovědy.

Nejdříve zkontrolujte jména postav, terminologii a styl. Poté překládejte rozhraní a dialogy po dávkách. Před exportem zkontrolujte písma, proměnné a značky. Vyexportovanou hru rozbalte a přímo v ní vyzkoušejte nabídky, uložené pozice a větve příběhu.

### Centrum úloh

Obnovením stránky znovu zobrazíte úlohy. Pokud je potřeba potvrzení, otevřete příslušnou úlohu a před pokračováním zkontrolujte uvedený problém.

Po zavření prohlížeče úlohy pokračují, dokud běží služba na pozadí. Průběh zobrazíte opětovným otevřením rozhraní. Ukončením služby se úlohy přeruší.

Po selhání nebo přerušení nejdříve zkontrolujte původní úlohu v centru úloh. Pokud lze úlohu opakovat, zpracují se jen nedokončené položky z původního rozsahu. Pokud rozsah nelze ověřit, vraťte se na původní stránku a vyberte položky znovu. Již odeslané požadavky mohou být účtovány.
