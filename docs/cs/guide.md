# Překladač pro Ren'Py · Uživatelská příručka

[README](README.md) · [Releases](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

ZIP může obsahovat složky, další ZIP se hrou nebo APK se soubory RPA. Samostatné soubory RPA můžete vybrat spolu s hlavním balíčkem. Pokud se najde více her nebo platforem, rozbalte vnější ZIP a vyberte jednu verzi.

Původní balíček stejné verze pro cílovou platformu (volitelné) · ZIP / APK / XAPK / APKS

**Export**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimentální)

Pomocí překladového nástroje pro Ren'Py importujte složku hry nebo soubor ZIP do místního projektu, zkontrolujte překlady a vyexportujte kopii hry k otestování.

> Importujte pouze hry z důvěryhodných zdrojů, které máte oprávnění zpracovávat. Požadavky na model mohou obsahovat zdrojový text, překlady a kontext a mohou být zpoplatněné. Nejdříve zkuste přeložit krátký úsek textu.

**První použití**　V části „Předvolby“ zvolte jazyk aplikace a v části „Nastavení modelu“ otestujte připojení. Otazník „?“ vedle názvu stránky otevře příslušnou kapitolu. Snímky obrazovky pouze ukazují umístění ovládacích prvků, skutečné popisky tlačítek se řídí aktuálním rozhraním.

Nastavení modelu → Nový projekt → Jména a postavy → Texty rozhraní → Dialogy → Nastavení písem → Exportovat hru

**Další jazyky**

[English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Nastavení modelu

Domů → Nastavení → Nastavení modelu

![Nastavení modelu](../screenshots/07-settings.png)

Vyberte poskytovatele nebo vlastní kompatibilní koncový bod. Zadejte klíč a ID modelu, zkontrolujte kontextové okno a maximální délku výstupu. Otestujte připojení, uložte konfiguraci a aktivujte ji.

Kliknutím na „Načíst seznam modelů“ můžete online načíst modely dostupné pro aktuální účet a sloučit je do rozevíracího seznamu. Tato operace pouze čte katalog modelů a neodesílá žádný text k překladu. U platforem s velkým počtem modelů, jako jsou SiliconFlow nebo OpenRouter, můžete modely načíst online a poté vybrat. Při volbě „Vlastní rozhraní kompatibilní s OpenAI“ můžete ručně vyplnit adresu Base URL a ID modelu, což zachová kompatibilitu se speciálními branami.

- **Kontextové okno** Celková kapacita okna skutečně poskytovaná službou modelu (1 K = 1,024 tokenů, 1 M = 1,048,576 tokenů); u místního modelu zadejte hodnotu, s níž byl skutečně načten.
- **Maximální délka výstupu** Nejvyšší počet výstupních tokenů povolený pro jeden požadavek (včetně spotřeby uvažování, kterou poskytovatel započítává do limitu). Určuje limit generování i dynamické omezování velikosti dávek.
- Obsah uvažování se započítává do maximální délky výstupu. Toto nastavení se použije pro všechny funkce překladu a kontroly.

V pokročilých nastaveních lze upravit teplotu a režim uvažování. Explicitní ukládání do mezipaměti je ve výchozím nastavení vypnuté a funguje jen u některých kombinací koncového bodu a modelu. Zápis do mezipaměti nebo její uchovávání mohou být zpoplatněné.

Po změně poskytovatele nebo modelu znovu ověřte kapacitu a jednotkové ceny. Kontextové okno starších modelů se převede z K na tokeny. Starší verze používala hodnotu 1000 ve významu „nezadaný limit výstupu“; po aktualizaci bude toto pole prázdné a hodnotu je nutné doplnit podle skutečné kapacity. V nové konfiguraci lze hodnotu 1000 zadat výslovně.

Aktivní konfigurace platí pro všechny projekty. Ren'Py SDK a datová složka jsou popsány v kapitole 2, připojení MCP v kapitole 16 a statistiky využití v kapitole 19.

## 2. Nastavení cest

![Nastavení cest](../screenshots/11-paths.png)

### Ren'Py SDK

Při vytvoření, aktualizaci a exportu projektu se SDK přiřadí přesně podle verze herního enginu. Chybějící přesná verze se stáhne automaticky. Pokud přesnou verzi nelze získat, použije se nejnovější verze ze stejné hlavní řady a v protokolu úlohy se zobrazí upozornění. SDK se instaluje do podsložky `tools/` v datové složce.

### Datová složka

Sem se ukládají projekty, konfigurace, protokoly, exportované soubory a další data. Před přesunem počkejte na dokončení úloh, uložte samostatnou úplnou kopii a vyberte prázdnou složku. Během přesunu službu neukončujte. Změna externího umístění záloh původní hry stávající zálohy nepřesune.

Před aktualizací programu nejprve vyexportujte balíček projektu, ukončete službu na pozadí a zkopírujte celou datovou složku. Zálohy původní hry uložte samostatně. Při návratu otevřete kopii z doby před aktualizací starým programem a překlady vytvořené novou verzí uchovejte zvlášť.

> Před přesunem uložte úplnou zálohu mimo starou i novou složku a pro celou kopii dat vyhraďte další místo. Program nejprve soubory zkopíruje a ověří a teprve po úspěšném přepnutí vyčistí shodné staré kopie. Aktualizace programu samotná ruční přesun nevyžaduje.

## 3. Správa projektů

![Správa projektů](../screenshots/01-projects.png)

Před opravou nebo aktualizací projektu uložte změny a zavřete jeho karty ve všech oknech.

Na domovské stránce můžete spravovat projekty, nastavovat modely a prohlížet statistiky využití i protokol aplikace. Z knihovny projektů na domovské stránce můžete otevřít několik projektů současně a na každém pracovat na samostatné kartě.

Chcete-li zobrazit dva projekty vedle sebe, přetáhněte kartu projektu mimo okno nebo stiskněte `Ctrl+Shift+M`. Zkratkou `Ctrl+Shift+Alt+M` vrátíte aktivní kartu do hlavního okna. Pokud se nové okno neotevře, původní karta zůstane otevřená. Při přetahování se karta pohybuje s ukazatelem myši.

Projekty ve výchozím nastavení používají globální model. Jinou konfiguraci vyberte v projektu v části „Režim překladu“. Pokud ji odstraníte, před odesláním dalších požadavků vyberte novou.

Přetažením karty projektu na lištu karet jiného okna ji tam přesunete. Vedlejší okno se po přesunutí nebo zavření poslední karty automaticky zavře. Místní koncepty se ukládají automaticky. Změny do projektu zapíšete tlačítkem Uložit. V knihovně projektů zvolte Koncept · Exportovat. Získáte i koncepty ponechané při smazání projektu. Při přístupu přes LAN zůstávají koncepty jen v aktuální relaci prohlížeče.

Balíček projektu uchovává práci na překladu, záloha původní hry slouží k opravě nebo založení dalšího projektu a exportovaná hra ke zkušebnímu spuštění. Tyto tři položky se navzájem nenahrazují.

### Nový projekt

![Nový projekt](../screenshots/08-new-project.png)

Při vytváření projektu vyberte jeden ze 41 cílů. Výchozí cíl sleduje jazyk rozhraní, lze jej však určit také v předvolbách. Chcete-li překládat do jiného jazyka, založte z původní hry nový projekt.

Vyberte kořenovou složku původní hry obsahující podsložku `game/`, soubor ZIP nebo zálohu původní hry. Existující balíček projektu lze importovat v knihovně projektů. Při vytváření program podle potřeby rozbalí archivy `.rpa`, u souborů `.rpyc` bez zdrojového kódu spustí `unrpyc` a pomocí Ren'Py SDK vygeneruje překladové šablony a importuje je do SQLite. Balíčky pro Windows obsahují součásti pro dekompilaci.

Pokud se při vytváření nebo aktualizaci projektu na pozadí najde existující překlad, znovu se zobrazí potvrzovací okno.

Při vytváření a aktualizaci projektu aplikace rozpozná běžné alternativní názvy všech 41 cílových jazyků. Například `chinese` i `schinese` označují zjednodušenou čínštinu. Pokud okno „Nalezeny existující překlady“ uvádí jediný jednoznačně rozpoznaný cílový překlad, zvolte **Importovat existující překlady**, **Smazat překlad a přeložit znovu** nebo **Zrušit**.

U více překladů si prohlédněte náhled, zaškrtněte požadované překlady a zvolte **Importovat vybrané překlady**. U regionální varianty nebo neznámého kódu nejprve potvrďte, že chcete překlad použít pro aktuální cílový jazyk. Pokud není shoda jednoznačná, zvolte **Přeskočit import**. Chybí-li komentáře s originálem, aplikace obnoví překlady replik, které lze přiřadit podle šablon hry.

Mazání je dostupné jen tehdy, pokud složka jednoznačně patří cílovému překladu. Z kopie hry se odstraní pouze tento překlad a šablony se vygenerují znovu. Původní hra, ostatní jazykové verze i ruční překlady v projektu zůstanou zachovány. Placené požadavky se automaticky neodesílají.

Oprava rozpoznaného zdrojového jazyka nezmění cílový jazyk překladu. Aktualizace verze, oprava i import balíčku projektu zachovají původní cíl projektu. Import mezi projekty je možný jen u projektů se shodným cílem, zjednodušenou a tradiční čínštinu nelze přímo přenášet mezi sebou. Pokud starší projekt obsahuje nerozpoznanou překladovou vrstvu, nejprve pořiďte zálohu a poté v panelu jazyka projektu ověřte jazyk existujících překladů. Potvrzení jazyk existujících překladů nepřevede.

### Zálohy hry

„Zálohy hry“ ukládají původní soubory hry před zpracováním. „Exportovat balíček projektu“ ukládá překladový projekt; záloha původní hry se do balíčku projektu nezahrnuje.

Při vytvoření i aktualizaci projektu lze zálohování samostatně zapnout nebo vypnout. Záloha je nekomprimovaný ZIP a zabírá přibližně tolik místa jako hra. Nahrání ZIP navíc vyžaduje dočasné místo na rozbalení.
Výchozí umístění je `backups/originals` v datové složce, lze však zvolit externí složku. Změna umístění stávající externí zálohy nepřesune.
Shodný archiv se uloží jen jednou. Pokud vytvoření nebo aktualizace projektu neskončí, hotovou zálohu najdete v části „Nepřipojeno“.

- Starší projekt můžete doplnit pomocí „Doplnit zálohu pro projekt“. Vyberte projekt a zadejte složku nebo ZIP původní hry stejné verze.
- „Opravit projekt“ přednostně vybere přidruženou zálohu a před použitím ověří SHA-256. Zálohu lze také použít pomocí „Vytvořit projekt ze zálohy“. Při ověřování a rozbalování zálohy se zobrazuje zpracovaný a celkový objem dat.
- Smazání projektu zálohu původní hry zachová. Ve výchozím nastavení se uchovávají dvě nejnovější historické verze, starší se označí jako „historii lze uklidit“. Před uklizením zkontrolujte všechny přidružené projekty, označte položky a potvrďte smazání. Smazání zálohy původní hry překlady nesmaže.
- Pokud ověření zálohy selže, můžete původní hru poskytnout znovu. Obsahuje-li zdroj zálohy symbolické odkazy nebo spojení adresářů, ponechte si původní soubory a zálohování pro tuto operaci vypněte.

### Správa projektu

Při návratu na domovskou stránku nebo zavření karty projektu úlohy na pozadí běží dál. Před aktualizací, přejmenováním nebo odstraněním projektu uložte změny a zavřete jeho kartu.

| Tlačítko | Popis |
|---|---|
| Otevřít | Otevře projekt na samostatné kartě nebo přepne na již otevřenou kartu projektu |
| Přejmenovat | Změní název projektu, cílový jazyk zůstane zachován |
| Aktualizovat verzi | Po vydání nové verze hry aktualizuje projekt na místě (viz kapitola 12) |
| Opravit projekt | Po aktualizaci programu obnoví starší projekt z původní hry a zachová stávající překladová data |
| Exportovat | Vyexportuje balíček projektu pro zálohu nebo přesun; na jiném počítači jej lze „Importovat projekt“ |
| Smazat | Smaže data projektu (původní hru neovlivní) |

## 4. Jména a postavy

![Jména a postavy](../screenshots/02-names.png)

Překlad jmen a analýza postav využívají projektové termíny z dialogů i textů rozhraní. Vynechávají se pouze vestavěné vzory textů rozhraní.

Překlady jmen a analýzy postav lze doplňovat postupně, před překladem není nutné mít hotové všechny postavy. Doporučujeme nejprve nastavit překlady jmen hlavních postav, aby se snížila nejednotnost jmen.

- **Dávkové zpracování postav**　Zaškrtněte postavy, které chcete zpracovat, a nahoře klikněte na „Přeložit vybrané (počet)“. Vyberte překlad s analýzou, pouze překlad jmen nebo pouze analýzu. Zaškrtávací políčko v záhlaví přepne jen aktuální stránku, nabídka vedle něj nabízí „Vybrat všechny výsledky filtru“. Postavy bez zobrazovaného jména nelze zaškrtnout. Výběr zůstane při listování zachován, změna hledání nebo filtru jej zruší. Kliknutím na „Zrušit výběr“ nebo stiskem Esc obnovíte úplnou nabídku. Dávková operace doplní jen chybějící údaje; vyplněné překlady jmen, nastavení zachování původního jména i stávající profily zůstanou zachovány.

- **Vymazat překlady**　Vymaže u vybraných postav překlady jmen včetně ručně zadaných překladů. Přepínač zachování původního jména, analýza a stávající překlady dialogů zůstanou beze změny.
- **Vymazat analýzu**　Vymaže u vybraných postav analytické profily. Překlady jmen a stávající překlady dialogů zůstanou beze změny.

Před vymazáním překladů vyberte všechny členy skupiny se stejným jménem.

**Možná poznámka**　Filtrem vyhledejte uložená jména s vysvětlivkami k proměnným. Označená nová jména se neuloží a překlad se automaticky neopakuje.

**Kontrola překladu**　Na stránkách Jména a postavy, Texty rozhraní a Dialogy se kontrolují jen přeložené položky. Počet položek vyžadujících pozornost najdete na stránce „Přehled“. Překlad upravte a uložte. Varování a informace můžete ignorovat, chyby nikoli. Při změně originálu nebo překladu se kontrola opakuje. Vyberte položky a potvrďte „Přeložit znovu pomocí AI“. Vytvoří se pouze návrh. Tato akce může být zpoplatněna. Před exportem proběhne závěrečná kontrola bezpečnosti.

### Zachování původních jmen

Zachová vyplněné překlady jmen. Přepnutím se přizpůsobí propojené dialogy a texty rozhraní. Ve starších projektech můžete propojení potvrdit v části „Kontrola propojení jmen“.

Nově přeložené dialogy a texty rozhraní se propojí se jmény, která lze jednoznačně rozpoznat. Po změně překladu jména nebo přepnutí přepínače se propojené texty změní spolu s ním. Pokud ručně změníte jméno na přezdívku, může si dané místo ponechat samostatnou podobu. Už exportovanou hru je nutné znovu vyexportovat, aby se změny projevily.

Přeložené jméno se shoduje s původním → převést starší nastavení zachování původního jména

Po filtrování zaškrtněte jen postavy, které chcete převést, a vyřaďte ručně zadané shodné hodnoty, které mají zůstat. Po potvrzení se tyto shodné hodnoty vymažou, zapne se přepínač zachování původního jména a propojí se všechny stávající překlady v projektu.

### Kontrola propojení jmen

Ve výchozím nastavení aplikace před kontrolou shodných jmen vyřadí běžná slova psaná malými písmeny, například `you` a `woman`. U písem bez rozlišení velikosti písmen zohlední oslovení a hranice slov v daném jazyce.

Obecné označení nalezené pouze v překladu ve výchozím nastavení nevyžaduje kontrolu řádku. Zájmena na začátku věty aplikace rozpoznává i podle následujícího textu. Pokud je označení jménem postavy, označte je jako vlastní jméno.

Některé popisy, profese a označení médií pouze v překladu se seskupují podle postavy. Projděte příklady a potvrďte automatický režim pro kontrolu jednotlivých řádků. Čekající řádky lze filtrovat podle postavy. Jednoznačný překlad může vést k návrhu propojení u běžných slov nebo rozdílů ve velikosti písmen členu. Před potvrzením návrh zkontrolujte. Známá jména nalezená pouze v překladu se zvýrazní oranžově ke kontrole.

Při hledání možných nových jmen aplikace vynechává běžná pomocná slova, výkřiky psané samými velkými písmeny a obecná označení. V němčině ani v písmech bez rozlišení velkých a malých písmen neodhaduje jména podle velkých písmen. V části „Postavy a oslovení“ podle zdrojového jazyka rozlišuje názvy povolání od ostatních oslovení a obecných označení. Zájmena ani označení skupin mezi názvy povolání neřadí.

Z přehledu můžete přímo přejít k položkám, které vyžadují rozhodnutí. Pokud několik postav přebírá jméno ze stejné proměnné, můžete v části „Postavy a oslovení“ určit, čí překlad jména se použije v textu. Postavy zůstanou samostatné.

1. V části **Lze přímo propojit** vyberte vlevo větu a vpravo porovnejte původní text, aktuální překlad a výsledek propojení. Po potvrzení položky se automaticky zobrazí další.
2. V části **Vyžaduje posouzení** zkontrolujte důvod a kontext. Pokud jméno skutečně označuje určitou postavu, klikněte na **Propojit ručně**, vyberte postavu a zadejte podobu jména, která se ve větě skutečně vyskytuje. Pořadí výskytu je nutné vybrat jen tehdy, když se stejný úsek objevuje vícekrát. Uložením se nahradí všechna propojení v této větě. U běžného slova nebo přezdívky, kterou nechcete propojovat, můžete kliknout na **Ignorovat tuto větu**.
3. **Doporučeno ignorovat** soustřeďuje položky, které AI s vysokou jistotou označila za běžná slova, zájmena nebo vynechání. Po zaškrtnutí můžete kliknout na **Ignorovat vybrané**. **Obsahuje konflikty** soustřeďuje podezřelé překlady nebo neplatná propojení, která je nutné ověřit před rozhodnutím.
4. **Další vodítka** obsahují texty bez shody se známou postavou. V části **Zpracováno** můžete zkontrolovat propojené a ignorované věty; volba zrušit propojení a ignorovat obnoví uložený překlad.

V části „Zpracováno“ můžete vybrat položky napříč stránkami a kliknout na „Vrátit u vybraných“. Tím zrušíte propojení a obnovíte uložený překlad, aniž byste změnili překlady jmen v tabulce postav.

V části **Zpracováno** vyfiltrujte **Ignorováno**, vyberte věty a klikněte na **Zrušit ignorování**. Pokud je původní propojení stále platné a text se nezměnil, obnoví se. Pokud starší verze propojení neuložila, postava už neplatí nebo byl text upraven, aktuální text zůstane a znovu se vyhledá shoda.

Výběr řádků zůstává při přechodu mezi stránkami zachován. Zaškrtávací políčko v záhlaví mění výběr pouze na aktuální stránce. „Vybrat všechny výsledky filtru“ zahrnuje všechny stránky. Před spuštěním kontroly AI zkontrolujte počet odesílaných položek, způsob zpracování stávajících výsledků a rozpočet tokenů v pokročilých volbách. Kontrolu jmen lze spustit jen pro vytvoření návrhů, nebo automaticky použít výsledky splňující podmínky. Vrácení dávky zachová pozdější úpravy.

- Vytvořit pouze návrhy
- Vyvážený režim (doporučeno) · Výsledky s vysokou jistotou se použijí automaticky, ostatní zůstanou jako návrhy nebo k ručnímu potvrzení.
- Automatické použití · V rámci bezpečnostních omezení se automaticky použije co nejvíce výsledků; dávku lze stále vrátit.

Po selhání nebo přerušení nejprve zkontrolujte původní úlohu v Centru úloh. Pokud ji lze opakovat, doplní se jen nedokončené položky z původního rozsahu. Pokud rozsah nelze ověřit, vraťte se na původní stránku a vyberte položky znovu. Již odeslané požadavky mohou být stále účtovány.

## 5. Texty rozhraní

![Texty rozhraní](../screenshots/03-strings.png)

Spustit překlad → Přeložit vše nepřeložené / Přeložit aktuální výsledky filtru / Přeložit tuto stránku

- **Kliknutím na překlad v tabulce otevřete víceřádkové okno úprav**, kde lze současně zobrazit původní text. Enter přidá nový řádek, kliknutím na Uložit nebo zkratkou Ctrl/⌘+Enter uložíte. Při neúspěšném uložení koncept zůstane, volba Zrušit zahodí aktuální úpravu.
- **Výběr a vymazání překladů**　Zaškrtnutí na začátku řádku se zachová napříč stránkami. Zaškrtávací políčko v záhlaví přepne jen aktuální stránku, nabídka „Vybrat všechny výsledky filtru“ zahrne všechny stránky. Kliknutím na „Přeložit vybrané“ a potvrzením přeložíte jen nepřeložené položky z výběru a stávající překlady zůstanou zachovány. Pokud je chcete přeložit znovu, nejprve ověřte rozsah výběru, klikněte na „Vymazat vybrané překlady“ a potvrďte.
- **Najít a nahradit v překladech**　Všechny stránky aktuálního filtru se prohledají doslovně a s rozlišením velkých a malých písmen. Nejprve zobrazte náhled s počtem shod, počtem výskytů a porovnáním prvních 30 položek, poté potvrďte použití. Původní text se nemění. Pokud se po náhledu příslušné překlady změní, bude nutné vytvořit nový náhled. Nahrazení může zasáhnout proměnné nebo značky v překladu, proto náhled zkontrolujte.
- Tlačítko „AI překlad“ v řádku znovu přeloží jedinou položku, tlačítko „Kontext“ zobrazí umístění této položky ve zdrojovém kódu.

### Kontrola vloženého textu

Při vytváření projektu vidíte průběh kontroly vloženého textu i přiřazování jmen. Úloha počká na oba místní kroky bez volání modelu. Po aktualizaci verze program automaticky na pozadí skenuje vložený text místními pravidly bez volání modelu. Průběh zobrazíte v přehledu nebo otevřete **Kontrolu vloženého textu** ze stránky textů rozhraní. U starších projektů a projektů s ručně upraveným zdrojovým kódem můžete kliknout na **Prohledat znovu**.

Po opětovném prohledání staršího projektu můžete zkontrolovat pevně zadané texty předávané přes více skriptů do rozhraní, například obsah SMS, možnosti odpovědi a nadpisy seznamů. Extrakci použijte až po ověření, že se text skutečně zobrazuje. Tyto pevné hodnoty se zapisují pouze do překladové tabulky. Cíle skoků, názvy prostředků a hodnoty používané v logice hry ponechte beze změny. Text v obrázcích se nevyhledává.

1. Vyberte text vlevo. Vpravo se automaticky zobrazí podklad rozhodnutí, kontext zdrojového kódu a způsob použití. Filtrovat lze podle textu, souboru a typu.
2. **Doporučeno extrahovat** lze přidávat napříč stránkami podle aktuálního filtru. **Vyžaduje posouzení** lze zpracovat ručně nebo podle potřeby spustit předběžnou kontrolu AI. Texty používané pouze jako prostředky nebo v logice a označené k přeskočení patří do **Doporučeno přeskočit**. Položky v části **Obsahuje rizika** mohou sloužit jak k zobrazení, tak v logice; zkontrolujte zdrojový kód. Po zaškrtnutí je lze napříč stránkami přeskočit nebo přidat mezi čekající položky; při přidání rizikové položky se zobrazí další upozornění.
3. **Přidat mezi čekající** a **Přeskočit** se ukládají automaticky. Přejděte do **Čekající** a zkontrolujte seznam nebo odeberte položky z kandidátů. Kliknutím na **Použít extrakci** se zpracují všechny čekající položky bez ohledu na filtr. Po úspěšné úloze se na stránce textů rozhraní objeví nové položky.
4. V části **Zpracováno** lze filtrovat podle extrahované a přeskočené, zaškrtnout položky a kliknout na **Vrátit u vybraných**; podporuje smíšený výběr i operace napříč stránkami. Vrácení extrakce znovu vytvoří překladovou tabulku a zachová stávající řetězce a překlady. Stejný text může být stále použit na jiném místě.

Porovnávání v překladové tabulce ponechá skript beze změny. Značky překladu ve zdrojovém kódu a šablony dynamického textu se přepíšou jen v exportované kopii. Kontrola AI odešle kandidáty a související zdrojový kód, před použitím se potvrdí rozsah.

## 6. Dialogy

![Dialogy](../screenshots/04-dialogue.png)

V části „Spustit překlad“ vyberte aktuální stránku, výsledky filtru, vše nepřeložené nebo určenou postavu. Po zaškrtnutí přeloží „Přeložit vybrané“ jen vybrané nepřeložené položky. Kliknutím na překlad jej upravíte ručně, uložíte zkratkou Ctrl/⌘+Enter.

Překlady jmen a analýzy postav lze doplňovat postupně, před překladem není nutné mít hotové všechny postavy. Doporučujeme nejprve nastavit překlady jmen hlavních postav, aby se snížila nejednotnost jmen.

### Režim překladu

- Podrobný · plný efekt: profil postavy + extrakce termínů + stylistická příručka + kontext (priorita kvality)
- Odlehčený · glosář + seznam jmen + pouze návrhy překladu
- Čistě dávkový · zpracuje jen aktuální dávku bez dalších referenčních podkladů.

### Stylistická příručka

Otevřete stylistickou příručku v nabídce „Další“ a požadavky napište ručně nebo je nechte pomocí AI vygenerovat ze vzorku dialogů. Po uložení musíte v části „Doladění“ zapnout přepínač stylistické příručky, aby se odesílala s požadavky.

### Doladění

- **Počet referenčních replik**　Lze nastavit od 0 do 200. Hodnota 0 nepřipojí žádné referenční repliky. Při překladu jedné položky se použije nejvýše zadaný počet replik před ní i po ní, u dávky pouze kontext před jejím prvním řádkem. Při nedostatku místa se počet sníží.
- **Počet vět na dávku**　Automaticky se upravuje podle kontextového okna, maximální délky výstupu a skutečné délky textu.

- **Kontext**: zobrazí štítek skriptu, do kterého věta patří, a okolní text, aby bylo snazší posoudit tón.

Volba „Zastavit po dokončení této dávky“ počká na návrat odeslaných požadavků a jejich uložení; nové dávky ani opakování se už nespustí. Okamžité přerušení odpojí požadavky, poskytovatel je však může stále účtovat.

Po selhání nebo přerušení nejprve zkontrolujte původní úlohu v Centru úloh. Pokud ji lze opakovat, doplní se jen nedokončené položky z původního rozsahu. Pokud rozsah nelze ověřit, vraťte se na původní stránku a vyberte položky znovu. Již odeslané požadavky mohou být stále účtovány.

Při přerušení proudu odpovědi během dávkového překladu dialogů nebo textů rozhraní aplikace automaticky zopakuje požadavek. Na každý požadavek jsou celkem až 3 pokusy a poplatek se může účtovat opakovaně. Při vypršení časového limitu čekání na začátek nebo pokračování odpovědi se úloha zastaví.

## 7. Glosář

![Glosář](../screenshots/05-glossary.png)

Po zapnutí glosáře mohou příslušné termíny sloužit jako vodítko při dalších překladech. Úprava termínu nepřepíše stávající překlady.

- **Přidat**　Původní text (povinné) · Překlad · Zdroj textu (Dialogy / Texty rozhraní / Neurčeno)
- **Způsob přidání**　AI / Ručně / Importovat / Kontrola jmen
- **Hledání**: přibližné hledání podle původního textu nebo překladu; kliknutím na záhlaví sloupců „Originál“, „Překlad“, „Způsob přidání“ a „Datum vytvoření“ změníte řazení
- **Kliknutím upravíte překlad**: pokud AI přeložila termín nepřesně, klikněte a opravte jej přímo; změna se okamžitě projeví při dalších překladech
- **Smazat**: vyžaduje druhé potvrzení

Zaškrtnutí na začátku řádku se zachová napříč stránkami. Zaškrtávací políčko v záhlaví přepne pouze aktuální stránku, sousední „Vybrat všechny výsledky filtru“ zahrne všechny stránky.

- **Vymazat vybrané překlady**　Vymažou se jen vybrané překlady. Původní text, zdroj textu a způsob přidání se zachovají.
- **Smazat vybrané položky**　Trvale smaže vybrané položky i jejich překlady. Operaci nelze vrátit.

## 8. Export a import překladů

Panely nástrojů stránek překladů dialogů, překladů textů rozhraní, překladů jmen a glosáře obsahují tlačítka **Exportovat** a **Importovat**. Stránky dialogů, textů rozhraní a jmen mají navíc **Importovat z jiného projektu** (viz níže).

**Export**: zaškrtněte exportovaný obsah (libovolnou kombinaci čtyř kategorií; výchozí je kategorie aktuální stránky), formát a sloupce. Soubor se uloží do `exports/<název projektu>/` a v dialogu jej můžete přímo stáhnout nebo otevřít jeho složku:

- **Excel (.xlsx)**: jedna záložka pro každou kategorii, tučné záhlaví a pevná první řádek
- **Word (.docx)**: pro každou kategorii jedna část s jednou tabulkou
- **Překlad ve Wordu (.docx)**: obsahuje jen původní texty, každou položku na jednom řádku, nic dalšího; lze jej předat překladateli a po přeložení importovat zpět (viz import níže)
- **Text (.txt)**: prostý text rozdělený do částí, který lze otevřít přímo v Poznámkovém bloku Windows
- **JSON (.json)**: strukturovaná data pro zpracování programem nebo opětovný import

Na stránce dialogů a textů rozhraní lze zvolit také „Jen aktuální výsledky filtru“ a exportovat podle aktuálního filtru, postavy nebo hledání.

**Import**: po výběru souboru se data přímo zapíšou a zobrazí se počty zapsaných položek pro jednotlivé kategorie (včetně počtu nespárovaných):

- **JSON** (formát exportovaný tímto nástrojem): páruje se podle původního textu, pořadí nerozhoduje; zapíší se všechny položky se shodným originálem, neznámé termíny se automaticky přidají do glosáře
- **Překlad ve Wordu**: překladatel nahradí každý řádek originálu překladem a soubor importuje zpět; řádky se párují jedna ku jedné s položkami v databázi podle pořadí. **Při importu musí být typ obsahu a rozsah zcela shodné jako při exportu**; při rozdílném počtu řádků se zobrazí chyba a řádky shodné s originálem se považují za nepřeložené a přeskočí se. ⚠️ Nesprávný typ nebo rozsah může přiřadit překlady k chybným položkám; před importem je ověřte.

**Importovat z jiného projektu** (stránky dialogů, textů rozhraní a jmen): hry ze stejné série nebo remaky často obsahují velké množství stejných textů, a tak lze překlady z jiného projektu přímo znovu použít. Postup má tři kroky: výběr zdrojového projektu a typu obsahu → náhled seskupení → potvrzení importu:

- **Lze přímo importovat**: položky, které aktuální projekt ještě nemá přeložené; ve výchozím nastavení jsou zaškrtnuté
- **Konflikt**: překlady obou stran se liší. Porovnejte je položku po položce (originál / aktuální překlad / překlad zdrojového projektu) a zvolte „Použít ze zdroje“ nebo „Ponechat aktuální“; k dispozici jsou i dávková tlačítka
- **Pravděpodobná shoda**: originály jsou podobné, ale liší se více než názvy proměnných nebo značky. Zobrazí se míra podobnosti, položky **vždy vyžadují ruční potvrzení** a ve výchozím nastavení se neimportují
- Položky se shodným překladem se automaticky přeskočí. Import probíhá ve dvou krocích: po dokončení náhledu je nutné při změně dat projektu vytvořit nový náhled a potvrdit jej znovu

## 9. Mapa větvení příběhu

![Mapa větvení příběhu](../screenshots/09-story-graph.png)

> ⚠️ **Experimentální funkce nebyla plně ověřena a nelze zaručit její přesnost**: mapa příběhu vzniká statickou analýzou skriptů a shrnutími AI. Dynamické přechody složitých her (zásobníky událostí, procedurální navigace apod.) lze obnovit jen staticky a **výsledek se může lišit od skutečného příběhu hry** (chybějící větve, chybně přiřazené scény, nesprávně určené konce a podobně). Tato stránka slouží jen jako pomůcka při překladu a není podkladem pro faktický obsah příběhu.

Staticky analyzuje skripty hry a organizuje příběh do mapy scén: každá scéna je karta (název ze shrnutí AI, miniatura scény, vystupující postavy, barevné označení postupu překladu – zelená = hotovo / žlutá = částečně / šedá = nepřeloženo), spojnice mezi kartami představují přechody příběhu.

- **Sestavit mapu příběhu**: statická analýza + shrnutí každé scény pomocí AI + skládání miniatur; první sestavení trvá déle. **Sestavit znovu** provede úplné sestavení (AI znovu analyzuje), **Aktualizovat jen změny** doplní jen nový obsah bez opětovného volání AI
- **Postupné rozbalování**: kliknutím na `+` na pravé straně karty rozbalíte navazující větve; **hledání** podle názvu, shrnutí nebo štítku při nalezení automaticky rozbalí nejkratší cestu; po výběru v nabídce **Přejít na konec příběhu** se mapa automaticky přesune a rozbalí cestu
- **Filtrovat podle souboru** (pouze filtr); přepínač **Neurčené skoky** určuje, zda se zobrazí spojnice dynamických skoků, které statická analýza nedokáže určit
- **Změnit miniaturu**: každá scéna má několik kandidátních snímků, které lze na kartě ručně vybrat

**Vykreslování v enginu (experimentální)**: přepínač v horní části stránky (sdílený se stránkou mapy vztahů mezi postavami, zapnutí na jednom místě se projeví na obou).

> ⚠️ **Vykreslování v enginu spouští kód hry**, zapínejte je proto jen u důvěryhodných her. Hry s výrazně upravenou inicializací se mohou vykreslit chybně nebo neúplně. Při selhání se **zobrazí výslovná chyba** (program se potichu nepřepne); po vypnutí přepínače se vrátíte ke skládání pomocí Pillow a ostatní funkce zůstanou dostupné.

## 10. Mapa vztahů mezi postavami

![Mapa vztahů mezi postavami](../screenshots/10-relations.png)

> ⚠️ **Experimentální funkce nebyla plně ověřena a nelze zaručit její přesnost**: vztahy AI odvozuje z replik a **mohou se lišit od skutečných vztahů mezi postavami ve hře** (opomenutí, chybné určení, zkreslení postoje apod.). Slouží pouze jako orientační pomůcka.

- **Vygenerovat mapu vztahů pomocí AI**: AI projde repliky a odvodí vztahy mezi postavami, které se podle kategorie obarví podle legendy; podporuje filtrování podle štítků **frakce** a přepínač spojnic **společný výskyt**
- **Vygenerovat znovu pomocí AI** nahradí předchozí automatické výsledky, **ručně přidané vztahy zůstanou zachovány**
- **Přidat vztah** ručně doplní vztah; kliknutím na portrét postavy otevřete kartu postavy (ilustrace, počet replik, seznam vztahů), portrét lze ručně změnit z nabídky kandidátů
- Přepínač **Vykreslování v enginu (experimentální)** je sdílený se stránkou mapy příběhu: po zapnutí se ilustrace vykreslují v izolovaném prostředí enginu. Zapínejte jej jen u důvěryhodných her, při selhání jej můžete vypnout.

## 11. Export hry

Pokud se podaří rozpoznat výchozí jméno pro prázdné pole, přeloží se jen ono. Jména zadaná hráčem zůstanou beze změny. Přeložte výchozí jméno a zopakujte export. Ve starších uložených hrách bez záznamu o volbě se může přeložit i ručně zadané jméno shodné s výchozím.

- **ZIP s původní strukturou**　Po úspěšném exportu se přepíše stejnojmenný soubor.
- **Balíčky podle platformy**　Vyberte alespoň jednu platformu (PC / macOS / Android). Balíčky se uchovávají podle dávky a platformy.
- **Kontrola před exportem → Náhled exportu**　Automatická oprava může změnit překlady a vyvolat poplatky za model.

Při exportu pro Android se stahování započítává do celkového průběhu. Objem přenesených dat se zobrazuje nad ukazatelem. Pokud není známa celková velikost, zobrazí se pouze zjištěný objem stažených dat bez procent. Při kopírování, balení a ověřování prostředků APK se nad stejným ukazatelem zobrazuje objem zpracovaných dat. Při podepisování a ověřování podpisu se zobrazuje uplynulý čas v sekundách.

Rozbalte celý ZIP pro Android a nainstalujte APK podle README.txt. Při prvním spuštění vyberte složku nebo všechny soubory .rtdata najednou. Pokyny k instalaci a výzvy k výběru částí v aplikaci jsou v cílovém jazyce projektu. Systémový výběr souborů používá jazyk zařízení.

![Export hry](../screenshots/06-export.png)

**Opravit konflikty shodných názvů** · Zaškrtnuto → Přeložit znovu pomocí AI → Potvrdit → Uložit

Vytvoří se jen návrh. Mohou být účtovány poplatky.

Poškozené proměnné nebo značky opravte jednu po druhé, jinak se tyto položky při exportu ponechají v původním znění. Pokud je překlad položky v rozporu se stejnojmenným termínem nebo jménem osoby, rozhoduje překlad položky.

Kontrola překladu → Osobní jméno / Texty rozhraní / Dialogy → Opravit překlad → Uložit

Původní text: `%dHP` · Chyba `HP` · Opravit překlad `%d HP`

### Způsob přepínání jazyka

- **Výchozí cílový jazyk**　Hra se poprvé spustí ve zvoleném jazyce bez přidání tlačítka.
- **Plovoucí tlačítko**: v levém horním rohu hlavní nabídky a obrazovky nastavení se zobrazí přetahovatelné tlačítko pro přepnutí mezi původním a cílovým jazykem. Vlastní rozhraní hry se nemění; poloha po přetažení se zapamatuje.
- **Vložené tlačítko**: tlačítko se přidá do vlastního nastavení hry; pokud ve hře nelze najít vhodné místo pro vložení, tuto volbu nelze vybrat.
- Pokud hra už obsahuje vlastní přepínač jazyka, nelze zvolit výchozí cílový jazyk ani plovoucí tlačítko. Ověřte, zda původní nabídka dokáže přepnout na nový překlad.

U projektu pocházejícího z macOS můžete zaškrtnout **Přibalit aplikaci pro macOS** (ve výchozím nastavení zaškrtnuto): po rozbalení exportovaného balíčku lze dvojklikem spustit aplikaci `.app`. Bez zaškrtnutí balíček stejně jako verze pro PC obsahuje jen herní projekt.

### Spuštění exportu

1. Vyplnit překlady dialogů a textů rozhraní
2. Zapsat překryvné bloky `translate python` pro jména postav
3. Podle „Nastavení písem“ přidat mapování písem pro překlad
4. Podle zvoleného způsobu přepínání jazyka přidat vstupní prvek přepínače

Při exportu se kontrolují chyby kompilace. Automatická oprava může volat model, přepsat překlad nebo přeskočit problémový vložený text. Pokud kompilace stále selhává, zkontrolujte podle protokolu úlohy příslušný skript.

Soubory `.rpy` vytvořené dekompilací se automaticky odstraní, aby exportovaný balíček spouštěl původní bajtkód skriptů hry. Překladové soubory herní engine sám zkompiluje při prvním spuštění. Projekty vytvořené staršími verzemi aplikace tuto zálohu nemají; exportovaný balíček ponese bajtkód znovu zkompilovaný pomocí SDK a stránka exportu i protokol úlohy na to upozorní.

**ZIP s původní strukturou**　Výsledný soubor ZIP je v `exports/<název projektu>/<název projektu>-translated.zip` a po rozbalení jej lze spustit; tlačítko „Otevřít složku exportu“ na stránce vede přímo tam.

Nejprve zkontrolujte ukázku cílového jazyka a upozornění na chybějící znaky. Náhled prověřuje jen část znaků; po exportu je nutné ve hře ověřit zalamování řádků, sazbu zprava doleva, spojování písmen, oříznutí nabídek a návrat k původní verzi.

## 12. Aktualizace verze / Oprava projektu

### Aktualizace verze

Uložte změny, zavřete kartu projektu a vyhledejte projekt v knihovně na domovské stránce.

Vyberte novou verzi hry (složku nebo ZIP). Stávající překlady, jména, termíny a stylistická příručka zůstanou zachovány. Přeložené texty se automaticky převezmou podle shody původního textu; překládat je nutné jen nové nebo změněné texty. Před aktualizací se automaticky vytvoří záloha pro případ návratu.

K aktualizaci můžete použít verzi téže hry pro jinou platformu. Před sdílením zkontrolujte balíček projektu, který uchovává i odstraněné texty a jejich překlady. Překlad se automaticky obnoví pouze při jediné shodě, když se původní text vrátí do stejné jednotky skriptu ve stejné jazykové vrstvě.

Správa projektů → Zpráva o aktualizaci

### Aktualizace a návrat ke starší verzi

Před aktualizací programu nejprve vyexportujte balíček projektu, ukončete službu na pozadí a zkopírujte celou datovou složku. Zálohy původní hry uložte samostatně. Při návratu otevřete kopii z doby před aktualizací starým programem a překlady vytvořené novou verzí uchovejte zvlášť.

Jazyk instalace lze zvolit ručně. Poprvé se předvolí jazyk zobrazení Windows, případně angličtina. Aktualizace ve výchozím nastavení převezme poslední volbu a odinstalace použije jazyk instalace. Ve Windows se při odinstalaci data ve výchozím nastavení zachovají. V interaktivním režimu můžete potvrdit smazání dat aplikace v uvedené složce včetně projektů a místních záloh. Tichá odinstalace data vždy zachová.

**Windows · v0.1.0–v0.5.16**　Odinstalátor Windows odstraní celou instalační složku. Data a zálohy ukládejte mimo tuto složku.

Po aktualizaci nejprve ověřte skutečnou datovou složku v části „Nastavení cest“ a poté zkontrolujte překlady, počet postav a kapacitu modelu. Pokud postavy zmizely nebo se identifikátory překladových vrstev liší jen velikostí písmen, uchovejte původní databázi i kopii po aktualizaci a pozastavte dávkové zápisy.

Při prvním otevření staršího projektu nejprve zkontrolujte cílový jazyk a vrstvu, do které se zapisuje. Potvrzení jazyka překlady nepřevede. Nejprve zobrazte náhled dotčených položek a poté se rozhodněte, zda je migrovat, archivovat nebo obnovit.

### Oprava projektu

Struktura databáze se při otevření projektu migruje automaticky a původní hru nevyžaduje. Běžná aktualizace programu opravu nevyžaduje. Projekty vytvořené před v0.5.12 nebo bez zaznamenané verze mohou používat starší rozmístění prostředků a přehled vás vyzve ke zkušebnímu spuštění. Pokud původní hru nemůžete najít, můžete pokračovat v překladu, nejprve vyexportovat záložní balíček projektu a poté otestovat export hry. Chybějící původní bajtkód a rozmístění zdrojových balíčků nelze z překladů obnovit. Pokud exportovaná hra nefunguje správně, použijte přednostně přidruženou zálohu, nebo vyhledejte původní hru stejné verze a proveďte opravu.

Opravu můžete kdykoli spustit aktivně tlačítkem „Opravit projekt“ u příslušného projektu na stránce správy projektů nebo přímo volbou „Opravit projekt“ v části „Operace projektu“ v přehledu. Vyberte **původní složku hry nebo zip**; verze hry se nemusí měnit. Nepoužívejte hru exportovanou tímto nástrojem. Stávající překlady, jména, termíny a stylistická příručka zůstanou zachovány, není nutné zakládat nový projekt ani znovu překládat všechno. Oprava sdílí mechanismus zálohování, přenosu dat a návratu po selhání s aktualizací verze hry.

## 13. Nastavení promptů

Jazyk rozhraní určuje, která sada promptů se právě používá. Pracovní stůl umožňuje zobrazit náhled šablon jiných jazyků, zkopírovat je do konceptu, importovat a exportovat jednotlivé šablony a procházet historii podle jazyka. Před uložením ověřte jazyk úprav a rozsah projektu. Pravidla cílového jazyka jsou sdílená všemi jazyky rozhraní. Přepnutí jazyka automaticky nepřeloží ani nesmaže stávající vlastní šablony.

`[[target_language]]` vyplní cílový jazyk projektu a `[[target_language_rules]]` pravidla nezávislá na jazyce rozhraní pro tento jazyk. V kategorii „Jazyková pravidla“ můžete pravidla určitého jazyka vyhledat, upravit, porovnat nebo obnovit. Přepnutí jazyka offline náhledu změní jen ukázku, projekt neovlivní.

Při prvním použití starší vlastní šablony, které chybí cílové proměnné, program úlohu nejprve pozastaví a vypíše chybějící položky. Můžete přejít k úpravě, pro tento projekt převzít kopii vestavěné šablony, potvrdit další použití nebo operaci zrušit. Při potvrzení dalšího použití zůstane starý text beze změny a chybějící proměnné se automaticky nedoplní. Po uložení volby operaci znovu spusťte. Po změně obsahu šablony nebo jejího zdroje může být nutné znovu potvrdit.

Naplánovaná úloha čte pravidla z projektu, ke kterému patří. Pokud narazí na nepotvrzenou šablonu, tentokrát neodešle požadavek na model. Zkontrolujte poslední stav v Centru úloh, otevřete příslušný projekt, ručně spusťte stejnou operaci a šablonu ověřte.

- **Běžné šablony** lze upravovat přímo. Doporučujeme nejprve uvést pevné pokyny a výstupní formát a na konec umístit referenční podklady a původní text.
- **Protokolové šablony** nejprve vyžadují kliknutí na „Odemknout pokročilé úpravy“. Pokud chybí povinné proměnné nebo pevné značky, opravte je podle upozornění a uložte.
- **Pravidla pouze pro čtení** zahrnují nástroj pro odesílání dávkových překladů, nástroj podrobné kontroly, ochranu značek jmen a test připojení. Nelze je přepsat importem a obnovení výchozího stavu je neovlivní.

Kliknutím na „Náhled požadavku“ zobrazíte zprávy a nástroje syntetické ukázky. Náhled probíhá místně, nepoužívá text hry a neodesílá požadavek modelu. Objem vstupu a délka společné počáteční části se odhadují ze dvou ukázek; skutečné využití mezipaměti a náklady ověřte podle statistik využití a vyúčtování poskytovatele. Následný dotaz vynechá mezilehlou odpověď modelu.

Před uložením můžete porovnat text s vestavěnou, globální nebo projektovou verzí. Export JSON obsahuje aktuální koncept, dávejte pozor na vlastní obsah. Import ověří ID a verzi šablony. Import a obnovení z historie nahradí jen obsah editačního pole, projeví se až po kliknutí na „Uložit“. Každá šablona uchovává místně posledních 10 nahrazených nebo vymazaných vlastních verzí globálně a 10 v aktuálním projektu; historie je uložena na tomto počítači. Pokud šablonu změnilo jiné okno nebo se přepnul projekt, nejprve exportujte koncept a poté obnovte.

- **Globální (všechny projekty)**: platí pro všechny projekty
- **Tento projekt**: platí jen pro aktuální projekt a má přednost před globálním nastavením (nepřepsané položky stále používají globální)

### Pevné značky

Úprava protokolu může ovlivnit analýzu a mezipaměť. Před uložením ponechte povinné proměnné a pevné značky.

- `[[x]]` **přímé vložení**: hodnota x se vloží beze změny. Je-li prázdná, místo zůstane prázdné a okolní text se odešle běžně.
- `[[?x]]` označuje volitelný odstavec. Je-li hodnota prázdná, zmizí celý odstavec i s jedním prázdným řádkem.
- Řádky komentářů začínající znakem `#` se před odesláním AI automaticky odstraní.

Zalomení řádků se řídí běžnými zalomeními v šabloně, značky se na rozvržení nepodílejí. Kliknutím na tlačítko zástupné proměnné níže vložíte značku na pozici kurzoru. Smazáním zástupné proměnné přestane program vkládat odpovídající obsah, sledujte upozornění při ověřování konceptu.

## 14. Protokol aplikace

Domů → Nastavení → Protokol aplikace

V části „Protokol aplikace“ hledejte v záznamech uchovávaných po dobu retence a filtrujte podle úrovně a modulu. Kliknutím na událost na časové ose nebo v seznamu zobrazíte podrobnosti. Zapnutím „Sledovat nejnovější záznamy“ zapnete automatické obnovování.

Protokol aplikace se ukládá na tomto počítači po dnech. Ve výchozím nastavení se uchovává 30 dní; dobu lze změnit v části „Nastavení protokolu“.

Zkrácení doby uchovávání odstraní starší protokoly aplikace a nelze je vrátit.

V části „Nastavení protokolu“ zobrazíte složku protokolů, vyexportujete diagnostický balíček zbavený citlivých údajů nebo dočasně zapnete podrobný protokol. Po restartu služby se podrobný protokol automaticky vypne. Tento přepínač neovlivňuje záznamy volání modelů.

Časovou osu protokolu aplikace i protokolu požadavků lze přibližovat kolečkem myši, posouvat tažením a posouvat kolečkem se stisknutou klávesou Shift. Šipkami vyberete událost, kliknutím na „Přejít na výběr“ se k ní přesunete.

## 15. Naplánované úlohy

Nechte úlohy spouštět automaticky v určený čas. Typickým použitím je dávkový překlad v době, kdy je služba modelu levnější: nastavíte jej před spaním a druhý den zkontrolujete výsledky. Novou úlohu vytvoříte v části „Domů → Pracovní postup → Naplánované úlohy“ na bočním panelu. Lze nastavit stejné parametry jako při přímém spuštění (rozsah překladu / režim jmen / možnosti exportu apod.) a určit **cílový projekt**: v určenou dobu se pro něj nezávisle sestaví prostředky a úloha se spustí bez ohledu na to, který projekt je právě otevřený v rozhraní.

Po přejmenování projektu se naplánované úlohy přepnou na nový název projektu a pozastaví se. Po kontrole je můžete znovu povolit. Smazáním projektu přestanou jeho plány platit. Nový projekt se stejným názvem je nepřevezme.

- **Odpočet**: zpoždění v minutách, hodinách nebo dnech; po jednom spuštění se úloha automaticky vypne.
- **Konkrétní čas**: spuštění v určeném okamžiku jednou nebo nastavení **opakování každý den**.
- **Časové okno**: každý den se automaticky spustí v okně HH:MM–HH:MM (podporuje i přechod přes půlnoc, například 23:00–05:00). **Po skončení okna se běžící úloha automaticky zruší** (dokončí aktuální dávku); lze zvolit jednorázové nebo denní opakování.

- Zmeškaný časový bod nebo okno se **nedoplňuje** (pokud počítač není zapnutý nebo služba neběží, úloha se přeskočí).
- Naplánované úlohy sledujte v Centru úloh na postranním panelu domovské stránky nebo na panelu úloh, který otevřete z horní lišty projektu. Zde můžete kontrolovat průběh, řešit chyby a potvrzovat požadavky. Úlohy vyžadující ruční potvrzení, například extrakce vloženého textu, se zastaví ve stavu „Čeká na potvrzení“.
- Naplánovat lze 15 typů úloh. Automatické vyhledávání vloženého textu používá pouze místní pravidla, nevolá model a nevyžaduje potvrzení. Ověření se týká jen zálohy původní hry, která je už propojená s cílovým projektem.
- Podporované typy úloh: dávkový překlad dialogů a textů rozhraní, překlad jmen a analýza postav samostatně nebo společně, export hry, extrakce vloženého textu, obnovení původu textů rozhraní, sestavení mapy příběhu a vztahů, export balíčku projektu a opakování neúspěšných položek.

Naplánovaná úloha čte pravidla z projektu, ke kterému patří. Pokud narazí na nepotvrzenou šablonu, tentokrát neodešle požadavek na model. Zkontrolujte poslední stav v Centru úloh, otevřete příslušný projekt, ručně spusťte stejnou operaci a šablonu ověřte.

## 16. Připojení přes MCP

![Připojení přes MCP](../screenshots/12-mcp.png)

Zapněte jej na levé straně v části „Nastavení → Připojení přes MCP“. Koncový bod má tvar:

```
http://127.0.0.1:7861/mcp/
```

Proměnná prostředí `PORT` určuje upřednostňovaný port místní služby (výchozí je 7861). MCP používá stejný port jako běžící místní služba. Pokud se adresa změní, zkopírujte novou adresu URL pro MCP jedním kliknutím z nastavení a aktualizujte ji v externích klientech.

Obecný klient MCP: v poli transport zvolte Streamable HTTP a do adresy URL zadejte aktuální adresu z nastavení. Pokud je nastaven token, přidejte hlavičku požadavku `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Rozsah nástrojů

Výchozí volba „Výběr“ nabízí nástroje pro práci na vyšší úrovni. Volba „Úplná sada“ umožňuje navíc volat nástroje vygenerované z rozhraní API.

Po přepnutí rozsahu znovu připojte klienta a obnovte seznam nástrojů.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Pracovní postup dlouhých úloh

1. Zavolejte nástroj `start_*` → vrátí `{job_id}`;
2. zavolejte `wait_job(job_id)` a čekejte (ve výchozím nastavení nejvýše 60 sekund, čekání lze obnovit);
3. pokud vrátí `waiting_input` (například potvrzení přibaleného překladu nebo kontrola vloženého textu), sestavte odpověď podle `question.type`, zavolejte `answer_job` a pokračujte voláním `wait_job`;
4. `succeeded` → `result` → `path` / `download_url`

### Nebezpečné operace a zabezpečení

- Smazání projektu, import s přepsáním apod. vyžadují výslovné `confirm=true`, jinak nástroj požadavek odmítne a vysvětlí důsledky;
- koncový bod MCP naslouchá jen na tomto počítači. Volitelný token ověřuje jen `/mcp` a **neblokuje `/api`** (WebUI i ostatní místní procesy mohou dál přímo volat API se stejnou úrovní důvěry jako bez zapnutého MCP);
- po nastavení tokenu vrátí požadavek bez správného Bearer tokenu chybu 401 a požadavek s hlavičkou Origin prohlížeče se vždy odmítne (ochrana místního MCP před škodlivými webovými stránkami).

## 17. Písma v aplikaci

Aplikace nemá přibalená žádná písma. Přidejte písma, která podporují znaky překladu a jejichž licence umožňuje šíření.

- Seznam zobrazuje všechna písma v aplikaci: název, formát, velikost a umístění. Náhled systémového písma pod každou položkou používá ukázkový text v jazyce rozhraní aplikace.
- **Přidat písmo**: vyberte soubory `.ttf`, `.otf` nebo `.ttc` z počítače, lze vybrat více najednou. Písma se ukládají do složky `fonts` v datové složce
- **Smazat**: písma v datové složce lze smazat. Pokud se písmo používá jako náhrada v některých projektech, nejprve se zobrazí seznam těchto projektů a smaže se až po potvrzení. Písma ve složce programu smazat nelze
- Písma, která prohlížeč neumí přímo zobrazit, včetně `.ttc`, se zkusí zobrazit jako obrázek z enginu. Zobrazení všech znaků není zaručeno. Při exportu lze tato písma stále použít k náhradě.

Při exportu hry musí být v aplikaci alespoň jedno písmo; pokud chybí, export se přeruší a zobrazí upozornění.

## 18. Nastavení písem

Nastavení písem projektu a náhled exportu se souborem písma zobrazují cílový jazyk i jazyk rozhraní, při shodě jen jednou. Pokud je původní jazyk hry známý a liší se od obou jazyků, v nastavení písem projektu se zobrazí ukázka i v něm. Náhled ukazuje jen část znaků; nejprve zkontrolujte ukázky a upozornění na chybějící znaky. Po exportu je nutné ve hře ověřit zalamování řádků, sazbu zprava doleva, spojování písmen, oříznutí nabídek a návrat k původní verzi.

Zde určíte, čím se při exportu nahradí každé písmo hry. Nastavení se ukládá do projektu a po změně se projeví až po novém exportu.

- **Výchozí náhradní písmo**: při exportu se každé rozpoznané písmo ve výchozím nastavení nahradí tímto písmem
- **Rozpoznaná písma**: pocházejí ze tří míst – vestavěná písma enginu, soubory písem ve složce hry a písma v balíčcích hry. Každý řádek zobrazuje náhled původního písma, volbu náhrady a náhled po nahrazení
- U každého písma lze zvolit jeden z těchto tří způsobů.
- **Podle výchozího písma**: nahradí se výše zvoleným výchozím náhradním písmem
- **Nenahrazovat**: ponechá původní písmo hry, vhodné pro hry, jejichž původní písmo už obsahuje potřebné znaky
- **Určené písmo**: nahradí se jiným písmem z aplikace
- Pokud se zápis odkazu na písmo ve skriptu hry liší od názvu souboru, například velikostí písmen nebo počátečním lomítkem, export jej přesto správně nahradí

Chybí-li soubor písma k náhledu, stránka to výslovně uvede. Písma, která prohlížeč neumí přímo načíst, včetně `.ttc`, se zkusí zobrazit jako obrázek z enginu bez záruky všech znaků. Samotná náhrada tím není ovlivněna.

## 19. Statistiky využití

Domů → Nastavení → Statistiky využití

Automatická aktualizace zachová stránku, řazení a polohu posunu. Přehled uvádí zjištěné chybějící sazby a počet požadavků, kterých se každá týká.

Zvolte počáteční a koncové datum a filtrujte podle projektu, poskytovatele, modelu, úlohy nebo stavu. Trendy lze zobrazit po hodinách, dnech, měsících nebo letech. Barvy grafu lze vybrat podle modelu, typu tokenů nebo projektu; najetím myší zobrazíte jednotlivé hodnoty. Kliknutím na sloupec zobrazíte podrobnosti daného období.

Časová osa v „Protokolu požadavků“ pokrývá všechny uchovávané záznamy splňující filtr. Kliknutím na časovou osu nebo řádek tabulky otevřete v dialogu požadavek, odpověď, spotřebu a trvání. Zapnutím „Sledovat nejnovější“ zapnete automatické obnovování, ruční výběr sledování pozastaví.

Záznamy volání modelů se ukládají na tomto počítači do `app.db`. Podrobnosti přibližně 500 posledních požadavků mohou obsahovat text příběhu a překlady, sdílejte je proto opatrně. Vymazání podrobností odstraní požadavky a odpovědi všech projektů, souhrn využití však zůstane zachován.

Vstup se dělí na běžný vstup, čtení z mezipaměti a zápis do mezipaměti. Části vstupu, jejichž zařazení nelze určit, se zobrazí jako nerozlišený vstup; nevykázané ukazatele se zobrazí jako neznámé.

V části „Nastavit ceny“ vyberte měnu a zadejte jednotkové ceny za milion tokenů pro běžný vstup, výstup, čtení z mezipaměti a zápis do ní. Prázdné pole znamená neznámou cenu, nula znamená bezplatnou položku. Různé měny se sčítají samostatně.

Po zapnutí volebního prvku „Ceny podle denní doby“ můžete zvolit místní čas požadavku nebo pevný posun od UTC. Interval může přecházet přes půlnoc, zahrnuje počáteční minutu a nezahrnuje koncovou minutu a intervaly se nesmějí překrývat. Pro období mimo zadané intervaly platí výchozí jednotkové ceny. Pokud historický záznam nemá dostatečně přesný čas a nelze určit platnou cenu, původní náklad zůstane zachován.

Nové ceny se ve výchozím nastavení použijí jen na požadavky odeslané po uložení. Po zaškrtnutí „Přepsat historické náklady“ a potvrzení se podle nových cen přepočítají záznamy aktuální konfigurace, koncového bodu a modelu, které lze přesně ocenit. Neurčitelné záznamy si ponechají původní hodnotu a původní záznam ocenění zůstane zachován.

Po změně poskytovatele nebo adresy API nastavte jednotkové ceny znovu.

**Domů → Nastavení → Statistiky využití → Kvóty a rozpočty · Pouze místně**

- **Sdílený limit souběžných požadavků · RPM · TPM** Limity sdílejí všechny projekty. RPM omezuje počet požadavků a TPM počet tokenů za minutu. 0 znamená bez omezení.
- **Denní limit výdajů** Upozornění na rozpočet pouze informuje. Přísný rozpočet blokuje požadavky při nedostatku prostředků, chybějících cenách či neověřeném stropu účtování. Nastavte denní limit podle měny a posunu UTC. Před každým pokusem včetně opakování přísný rozpočet rezervuje maximální náklady na účtovaný vstup a výstup. Požadavky blokuje i při nepokryté měně či neznámém zůstatku.
- **Maximální účtovaný vstup modelu (Token)** Zadejte limit na požadavek ověřený u poskytovatele včetně zpráv, nástrojů a mezipaměti.
- **K ověření → Ověřit náklady** Použijte fakturu poskytovatele. Neznámé náklady neuvádějte jako 0. Nezadávejte klíče ani obsah zpráv. Při překročení rezervace ověřte náklady v části „Vyúčtováno“ před odesláním dalších požadavků.

> Po aktualizaci z v0.5.16 jsou uchované podrobnosti starších požadavků stále dostupné k nahlédnutí, do souhrnu využití se však nedoplní. Historické náklady ověřujte podle vyúčtování poskytovatele.

## 20. Předvolby

**Předvolby → Služba LAN** · Ve výchozím stavu vypnuto. Po zapnutí se připojte přes HTTPS. Zapněte jen v důvěryhodné síti. Přihlášení uživatelé mohou měnit projekty, spouštět úlohy a používat nastavené placené modely.

Výchozí upřednostňovaný port je 7861 pro místní službu a 7862 pro službu v síti LAN. Pokud je port obsazený nebo ho systém rezervoval, služba automaticky zvolí volný port a zobrazí upřednostňovanou i skutečnou adresu. Nastavení se nezmění. Při příštím spuštění služba nejprve znovu vyzkouší původní port. Aktuální adresu HTTPS najdete v nastavení služby v síti LAN.

Pokud po změně sítě původní adresa přestane fungovat, ověřte navrženou místní IPv4 adresu tohoto počítače a klikněte na „Použít nastavení“. Chcete-li zachovat současné heslo, nechte pole pro heslo prázdné.

- Povolit přístup z LAN → LAN IPv4 → Port (7862) → Heslo (Nejméně 12 znaků) → Použít nastavení
- `https://192.168.1.10:7862` · Uživatel `rt` · Před přihlášením ověřte otisk SHA-256 certifikátu podepsaného vlastním klíčem.
- Řízeno proměnnými prostředí · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Nejméně 12 znaků)
- **Vybrat soubor** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Cesta → Přímé čtení bez nahrávání. Vyberte hlavní balíček i jeho části společně.
  - LAN → HTTPS

Jazyk aplikace ve výchozím nastavení sleduje systém. V předvolbách lze přepnout jazyk rozhraní, úplných promptů a nově vytvářených analytických popisů. Výchozí cílový jazyk překladu nového projektu sleduje jazyk aplikace, lze jej změnit v předvolbách nebo při vytváření projektu. Stávající projekty si pevně daný cíl ponechají. Přepnutí rozhraní nepřepíše herní překlady, historické analýzy ani běžící úlohy. Při příštím spuštění naplánované úlohy se použije aktuální jazyk aplikace.

Předvolby se ukládají automaticky. Pokud uložení selže, můžete kliknout na „Zkusit znovu uložit“. Přesun datové složky stále vyžaduje samostatné potvrzení.

Pokud uživatelé starší verze aktualizují v systému, jehož jazyk není čínština, nejprve zkontrolujte jazyk aplikace. Starší vlastní šablony ve zjednodušené čínštině zůstanou dostupné ve zjednodušené čínštině. Chcete-li je dál používat, přepněte se zpět na zjednodušenou čínštinu, nebo je v nastavení promptů zkopírujte do konceptu aktuálního jazyka, zkontrolujte a uložte.

Po aktualizaci lze zvolit „Ponechat stávající nastavení“ nebo „Otevřít průvodce nastavením“. Ponechání stávajícího nastavení nezapne automatické zálohování původní hry.

Dobu uchovávání protokolů změňte v části „Protokol aplikace → Nastavení protokolu“.

## 21. Jazyk projektu

Při prvním otevření staršího projektu nejprve zkontrolujte cílový jazyk a vrstvu zápisu. Potvrzení jazyka překlady nepřevede. Nejprve zobrazte náhled dotčených položek a poté se rozhodněte, zda je migrovat, archivovat nebo obnovit.

Oprava rozpoznaného zdrojového jazyka nezmění cílový jazyk překladu. Aktualizace verze, oprava i import balíčku projektu zachovají původní cíl projektu. Import mezi projekty je možný jen u projektů se shodným cílem, zjednodušenou a tradiční čínštinu nelze přímo přenášet mezi sebou. Pokud starší projekt obsahuje nerozpoznanou překladovou vrstvu, nejprve pořiďte zálohu a poté v panelu jazyka projektu ověřte jazyk existujících překladů. Potvrzení jazyk existujících překladů nepřevede.

### Režim původního jazyka

Automatická detekce → Ruční určení / Neznámý (konzervativní)

Opětovná detekce aktualizuje jen výsledky a podklady místní detekce; ručně uzamčené jazyky a ruční výjimky zůstanou zachovány. Před změnou režimu nebo jazyka nejprve zobrazte dopady.

Ruční úprava na úrovni řádku má přednost před ruční úpravou souboru nebo scény, jinak se přebírá nastavení projektu nebo místní automatická detekce.

### Aktivní vrstva pro zápis

Aktivní vrstva rozlišuje velikost písmen. Starší vrstvy jen pro čtení lze prohlížet a migrovat; u neaktivních vrstev lze vyzkoušet archivaci a obnovu.

- Doplní se jen nepřeložené položky aktivní vrstvy; stávající překlady a ruční propojení se nepřepíšou. Položky existující pouze ve zdrojové vrstvě a původní soubory necílových vrstev zůstanou zachovány jen pro čtení.
- Archivace pouze odebere potvrzené staré řádky neaktivní vrstvy z hlavní tabulky a uloží úplnou zálohu pro obnovu; aktivní vrstva se nezmění a běžné opětovné prohledání archivaci nespustí.
- Obnova podle dávkové zálohy vrátí původní ID, šablony, překlady, ruční potvrzení a propojené odkazy beze změny; později přidaná data nepřepíše.

## 22. Přehled projektu

Centrum úloh otevřete z postranního panelu domovské stránky. V projektu otevřete Centrum úloh z horní lišty. Na postranním panelu projektu tato volba není. Na liště karet můžete přepnout motiv. V Předvolbách najdete číslo verze a můžete zkontrolovat aktualizace.

Kontrola před překladem → Kontrola propojení jmen / Kontrola vloženého textu

Nejprve zkontrolujte jména, termíny a styl, poté překládejte rozhraní a dialogy po dávkách. Před exportem zkontrolujte písma, proměnné a značky. Po rozbalení výsledku prakticky otestujte nabídky, uložené pozice a větve.

### Centrum úloh

Při návratu na domovskou stránku nebo zavření karty projektu úlohy na pozadí běží dál.

Pokud lze určit, ke kterému projektu starší úloha patří, zobrazí se v něm pouze pro čtení. Záznamy, u nichž nelze projekt určit, najdete v Centru úloh na domovské stránce.

U měřitelných kroků se nad celkovým ukazatelem průběhu zobrazuje zpracované a celkové množství, například `12/30` nebo `80/200 MiB`.

Protokol pod ukazatelem průběhu uvádí čas jednotlivých fází, dávek a výsledků. Aplikace odmítne nové úlohy i běžné úpravy, které kolidují s probíhající úlohou. Zatímco model překládá, můžete překlady ručně ukládat. Destruktivní akce, jako je hromadné vymazání dotčených překladů, jsou zablokované. Zkuste to znovu po dokončení aktuální úlohy.

Po zavření prohlížeče úlohy pokračují, dokud běží služba na pozadí. Průběh zobrazíte po opětovném otevření rozhraní. Ukončení služby úlohy přeruší.

Po selhání nebo přerušení nejprve zkontrolujte původní úlohu v Centru úloh. Pokud ji lze opakovat, doplní se jen nedokončené položky z původního rozsahu. Pokud rozsah nelze ověřit, vraťte se na původní stránku a vyberte položky znovu. Již odeslané požadavky mohou být stále účtovány.

### Statistiky využití

Záznamy volání modelů se ukládají na tomto počítači do `app.db`. Podrobnosti přibližně 500 posledních požadavků mohou obsahovat text příběhu a překlady, sdílejte je proto opatrně. Vymazání podrobností odstraní požadavky a odpovědi všech projektů, souhrn využití však zůstane zachován.

### Nejčastější potíže

- **Po aktualizaci je seznam projektů prázdný.** Nejprve v části „Nastavení cest“ zkontrolujte datovou složku a připojení externího disku. Ponechte starou i novou složku a nejprve ověřte umístění starých projektů, poté je migrujte. Nepřepisujte původní data prázdnou složkou.
- **Překlad existuje, ale po exportu se zobrazuje původní text.** V části „Jazyk projektu“ porovnejte aktivní vrstvu s identifikátorem jazyka ve skriptu a zkontrolujte velikost písmen, poté zkontrolujte nepřiřazené položky a upozornění k proměnným a značkám. Nejprve pořiďte zálohu a zobrazte náhled dotčených položek, abyste předešli opakovanému placení za překlad.
- **Starší úloha nemá tlačítko pro opakování.** Pokud rozsah původní úlohy chybí, obsah projektu se změnil nebo už nejsou žádné položky k doplnění, nejprve zkontrolujte uložené výsledky a poté se na původní stránce vraťte k výběru položek, které stále potřebují překlad.
