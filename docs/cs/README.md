<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logo nástroje pro překlad her Ren'Py">

# Nástroj pro překlad her Ren'Py

**Kompletní pracovní prostředí pro lokalizaci vizuálních románů s pomocí AI**
<br>
<sub>Od automatického rozbalení při importu, pečlivého překladu s využitím profilů postav a snadného převodu překladů mezi verzemi až po automatickou opravu chyb kompilace a vytvoření balíčku jediným kliknutím</sub>

<br>

[![Nejnovější verze](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Nejnov%C4%9Bj%C5%A1%C3%AD%20verze)](https://github.com/yschdxm/renpy-translator/releases)
[![Celkový počet stažení](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Celkov%C3%BD%20po%C4%8Det%20sta%C5%BEen%C3%AD)](https://github.com/yschdxm/renpy-translator/releases)
[![Podporované platformy](https://img.shields.io/badge/Podporovan%C3%A9%20platformy-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Herní engine Ren'Py](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![Licence MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Podpo%C5%99te%20v%C3%BDvoj-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Typické problémy](#proč-tento-nástroj-potřebujete) · [Hlavní funkce](#přehled-hlavních-funkcí) · [Postup lokalizace](#lokalizace-v-pěti-krocích) · [Rychlé stažení](#rychlý-start) · [Úplný návod](guide.md) · [Vývoj a architektura](#vývoj-a-technická-architektura) · [Podpořte vývoj](#-podpořte-vývoj)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Úvodní demonstrační animace nástroje pro překlad her Ren'Py" width="100%">
</picture>

</div>

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Export**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimentální)

Rozbalte celý ZIP pro Android a nainstalujte APK podle README.txt. Při prvním spuštění vyberte složku nebo všechny soubory .rtdata najednou. Pokyny k instalaci a výzvy k výběru částí v aplikaci jsou v cílovém jazyce projektu. Systémový výběr souborů používá jazyk zařízení.

- **ZIP s původní strukturou**　Po úspěšném exportu se přepíše stejnojmenný soubor.
- **Balíčky podle platformy**　Balíčky se uchovávají podle dávky a platformy.

<br>

## Proč tento nástroj potřebujete

Při tradiční lokalizaci vizuálního románu v Ren'Py často 80 % úsilí pohltí **chyby při rozbalování, strojový překlad kazící zážitek, přepracování po aktualizacích a pády exportované hry**. Nástroj byl od základu navržen podle skutečných problémů v celém procesu lokalizace:

| Úskalí tradiční lokalizace her Ren'Py | Jak je řeší nástroj pro překlad her Ren'Py |
| :--- | :--- |
| **Potíže s rozbalováním a prostředím**<br>Archivy `.rpa`, soubory `.rpyc` bez zdrojového kódu a potíže s výběrem verze Ren'Py SDK 7.x / 8.x | **Vytvoření projektu jedním kliknutím z vybrané složky nebo přetaženého ZIP**. Program rozpozná verzi enginu, přednostně stáhne odpovídající SDK a automaticky rozbalí a dekompiluje soubory. Můžete se hned pustit do práce. |
| **Strojový překlad narušuje prožitek z příběhu**<br>Jména jsou přeložena nahodile, vlastní názvy se mění a všechny postavy mluví stejně | **Pečlivý překlad pomocí AI se znalostí kontextu**. Jediné volání přeloží jména a vytvoří profily povahy a řečových návyků postav. Glosář se automaticky doplňuje a do každé dávky se vkládají jen odpovídající položky, což šetří tokeny. |
| **Chybějící překlady a pády enginu po exportu**<br>Tlačítka bez `_()` ve zdrojovém kódu zůstávají nepřeložená, neescapované `%` způsobuje chyby a napevno nastavená latinková písma zobrazují čtverečky | **Vyhledávání vloženého textu a export s automatickou opravou kompilace**. Program lokálně projde kód, volitelně ověří nálezy pomocí AI, automaticky escapuje neescapované `%` a nahradí písma pro překlad. Při exportu ověří kompilaci pomocí SDK a pokusí se opravit chyby. |
| **Aktualizace hry znehodnotí dosavadní práci na lokalizaci**<br>Po vydání nové verze je obtížné přiřadit desetitisíce starších překladů | **Aktualizace verze na místě jedním kliknutím**. Hotové překlady se přenesou při přesné shodě originálu. Mírně změněné věty se předvyplní podle podobnosti a zařadí do tabulky ke kontrole. Při selhání nebo zrušení se automaticky obnoví stará verze. |
| **Dávkový překlad tisíců vět vyžaduje dohled a zavření okna přeruší práci**<br>Zavření rozhraní přeruší úlohy, není kdo by hlídal noční běh API za poloviční cenu a ovládání se těžko předává asistentovi AI | **Tři rozhraní, plánované úlohy a přímé připojení MCP**. Služba běží na pozadí nezávisle na oznamovací oblasti, desktopovém okně a WebUI. Dávkové úlohy lze plánovat i přes půlnoc. Nástroj může přímo ovládat Claude Code nebo Cursor. |

---

## Přehled hlavních funkcí

Při vytváření projektu lze vybrat jeden ze 41 cílových jazyků včetně zjednodušené a tradiční čínštiny. Každý projekt má jeden pevně daný cíl. Ze zálohy původní hry můžete založit samostatné projekty pro více překladů téže hry. Jazyk rozhraní může sledovat systém nebo se dá nastavit ručně. Pravidla pro prompty se vybírají podle jazyka rozhraní a cíle projektu. Starší vlastní šablony můžete po kontrole při prvním použití ponechat.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Pět hlavních funkcí" width="100%">
  </picture>
</div>

<br>

### Mapa větvení příběhu a mapa vztahů mezi postavami (experimentální funkce)

Kromě hlavního procesu překladu a exportu jsou pro rozsáhlé vizuální romány k dispozici dva pomocné vizuální přehledy:

- **Mapa větvení příběhu**. Statická analýza rozebírá skripty hry (volby v nabídkách, skoky, volání a statická rekonstrukce dynamických přechodů) a AI vytváří shrnutí každé scény. Karty scén obsahují miniatury a barevné označení stavu překladu (`zelená=hotovo` / `žlutá=částečně` / `šedá=nepřeloženo`). Lze přecházet na konce příběhu, automaticky rozbalovat cesty k výsledkům hledání, filtrovat podle souboru a provádět přírůstkové aktualizace.
- **Mapa vztahů mezi postavami**. AI projde dialogy a odvodí frakce a síť vztahů. Lze filtrovat podle frakcí, zobrazovat nebo skrývat vazby společného výskytu a ručně přidávat, mazat a měnit vztahy. Nový výpočet AI ruční vztahy zachová. Karty postav ukazují portréty a seznam vztahů.
- **Vykreslování v enginu (experimentální)**. Ve výchozím nastavení skládá miniatury a portréty Pillow. Zapnutím funkce spustíte herní kód, používejte ji proto pouze u důvěryhodných her. Program přehrává scény v izolovaném prostředí vlastním enginem Ren'Py dané hry. Podporuje skutečné animace ATL, vrstvené portréty layeredimage a ilustrace CG.

> [!WARNING]
> **Informace k experimentálním funkcím**. Mapa příběhu vzniká statickou analýzou skriptů a shrnutími AI, mapa vztahů vychází ze závěrů AI z dialogů. **Funkce nejsou plně ověřené a nemusejí odpovídat skutečnému příběhu nebo vztahům mezi postavami**. Slouží k orientaci a neovlivňují hlavní překlad ani export.
> Vykreslování v enginu je zvlášť experimentální. U her s výrazně upravenou inicializací může selhat nebo být neúplné. Program při selhání zobrazí chybu a nepřepne režim automaticky. Přepínač můžete kdykoli vypnout a vrátit se k Pillow.

<details>
<summary><b>📋 Rozbalte úplný seznam funkcí (správa projektů / úpravy překladů / modely AI / diagnostika úloh)</b></summary>

<br>

- **Správa projektů**
  - Z knihovny projektů na domovské stránce můžete otevřít několik projektů současně a na každém pracovat na samostatné kartě. Chcete-li zobrazit dva projekty vedle sebe, přetáhněte kartu projektu mimo okno nebo stiskněte `Ctrl+Shift+M`. Zkratkou `Ctrl+Shift+Alt+M` vrátíte aktivní kartu do hlavního okna.
  - Projekty ve výchozím nastavení používají globální model. Jinou konfiguraci vyberte v projektu v části „Režim překladu“. Pokud ji odstraníte, před odesláním dalších požadavků vyberte novou.
  - Přetažením karty projektu na lištu karet jiného okna ji tam přesunete. Vedlejší okno se po přesunutí nebo zavření poslední karty automaticky zavře. Místní koncepty se ukládají automaticky. Změny do projektu zapíšete tlačítkem Uložit.
  - Před aktualizací, přejmenováním nebo odstraněním projektu uložte změny a zavřete jeho kartu.
  - Vytvoření projektu jedním kliknutím ze složky hry nebo ZIP, automatické rozbalení `.rpa` a dekompilace `.rpyc` (`unrpyc` potřebují pouze hry obsahující jen rpyc)
  - Automatické rozpoznání Ren'Py 8.x / 7.x a přesné přiřazení SDK. Chybějící SDK se stáhne automaticky. Pokud přesná verze není k dispozici, použije se jiná ze stejné hlavní řady a do protokolu se zapíše upozornění
  - Automatické rozpoznání přibaleného překladu do cílového jazyka a dialog pro výběr dalšího postupu, aby se zabránilo duplicitnímu importu se šablonami SDK
  - Export a import celých projektů a opětovné použití překladů mezi projekty se stejným cílovým jazykem podle originálu, s porovnáním jednotlivých konfliktů
- **Překlad jmen a analýza postav**
  - Automatická extrakce definic postav včetně `DynamicCharacter` a zástupných značek jmen, která může měnit hráč
  - Pokud se podaří rozpoznat výchozí jméno pro prázdné pole, přeloží se jen ono. Jména zadaná hráčem zůstanou beze změny.
  - Jediné volání AI překládá jména a analyzuje povahu, styl řeči a doporučení k překladu. Příliš dlouhé repliky se rozdělí automaticky a velikost dávky se vypočítá podle kontextového okna modelu
- **Pečlivý překlad a korektury textů a dialogů**
  - Vyhledávání, filtrování podle stavu (vše / nepřeložené / přeložené / neúspěšné), stránkování, řazení a filtrování podle postav
  - Víceřádkový editor, náhled filtrovaného rozsahu před hromadným nahrazením a vymazání překladů vybraných položek nebo jedné položky přímo v řádku. Položky se vrátí do stavu „Nepřeloženo“
  - Překlad jedné položky, zaškrtnutých položek, aktuální stránky, všech nepřeložených, aktuálního filtru nebo vybrané postavy. Rozsah se před spuštěním potvrzuje a úlohu lze kdykoli zastavit
  - Přepínání jedním kliknutím mezi třemi režimy (plný podrobný / odlehčený s termíny, jmény a doporučeními / čistě dávkový) a pět samostatných nastavení kontextu
  - Stylistickou příručku lze napsat ručně nebo ji vygenerovat pomocí AI ze vzorku dialogů. Glosář nabízí vizuální přidávání, mazání a úpravy položek i zobrazení zdroje textu a filtrování podle způsobu přidání
  - Při extrakci vloženého textu můžete sledovat, jak se pevně zadané texty předávají k zobrazení v rozhraní, a zkontrolovat je v kontextu zdrojového kódu. Po potvrzení se přidají do překladové tabulky.
- **Export hry**
  - Vyplnění překladů dialogů a textů jedním kliknutím, zápis bloků `translate python` pro přepsání jmen postav, přidání překladových písem včetně `font_replacement_map` a ovládání pro výběr jazyka
  - Automatické ošetření potíží s formátováním `%` v Ren'Py (escapování neescapovaných `%` a zachování `strftime` a `%(name)s`)
  - Automatické odstranění dekompilací vytvořených souborů `.rpy`, aby balíček spouštěl původní bajtkód hry. Pokud starý projekt nemá zálohu původního bajtkódu, exportovaný balíček obsahuje bajtkód znovu zkompilovaný pomocí SDK. Aplikace na to při exportu upozorní
- **Nastavení modelů AI**
  - Podpora rozhraní kompatibilních s OpenAI a protokolů jako Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go a další). Přepnutí konfigurace se projeví okamžitě bez přerušení běžící úlohy. Připojení lze otestovat
  - Tři stavy režimu uvažování (výchozí / zapnuto / vypnuto) s podporou stejně strukturovaného parametru thinking v DeepSeek V4, GLM, Doubao a dalších. Prázdná hodnota teploty se neposílá
  - OpenCode Go (`opencode.ai`) automaticky dostává stabilní hlavičku relace `x-opencode-session`
  - V Předvolbách najdete položku „O aplikaci“ a můžete ručně zkontrolovat aktualizace na GitHub Releases. Při spuštění může aplikace aktualizace kontrolovat automaticky na pozadí.
- **Systém úloh a diagnostika**
  - Dlouhé úlohy na pozadí průběžně ukládají stav a poskytují živý protokol SSE. Centrum úloh otevřete z postranního panelu domovské stránky a motiv přepnete na liště karet. V projektu máte k dispozici vysouvací panel úloh, stavový řádek a indikátor běžících úloh. Po obnovení stránky se sledování automaticky znovu připojí a uložené události se přehrají. Po restartu služby se nedokončené úlohy označí jako přerušené.
  - Při návratu na domovskou stránku nebo zavření karty projektu úlohy na pozadí běží dál.
  - Protokol pod ukazatelem průběhu uvádí čas jednotlivých fází, dávek a výsledků. Aplikace odmítne nové úlohy i běžné úpravy, které kolidují s probíhající úlohou. Zatímco model překládá, můžete překlady ručně ukládat. Destruktivní akce, jako je hromadné vymazání dotčených překladů, jsou zablokované. Zkuste to znovu po dokončení aktuální úlohy.
  - Naplánovat lze 15 typů úloh. Automatické vyhledávání vloženého textu používá pouze místní pravidla, nevolá model a nevyžaduje potvrzení. Ověření se týká jen zálohy původní hry, která je už propojená s cílovým projektem.
  - Interaktivní úlohy mohou čekat na potvrzení při zjištění existujícího překladu nebo při kontrole vloženého textu. Po obnovení stránky se dialog automaticky znovu otevře
  - Překlad lze zastavit po dokončení aktuální dávky nebo okamžitě přerušit. Již odeslané požadavky mohou být nadále účtovány. Opakování se týká jen nedokončených položek v ověřeném rozsahu původní úlohy
  - Při přerušení proudu odpovědi během dávkového překladu dialogů nebo textů rozhraní aplikace automaticky zopakuje požadavek. Na každý požadavek jsou celkem až 3 pokusy a poplatek se může účtovat opakovaně. Při vypršení časového limitu čekání na začátek nebo pokračování odpovědi se úloha zastaví.
  - Statistiky využití ukazují trendy podle modelu, typu tokenů a projektu. Podporují ceny podle denní doby a přepočet dřívějších nákladů. Podrobnosti jsou v protokolu požadavků. Protokol aplikace lze filtrovat podle klíčového slova, úrovně a modulu a ve výchozím nastavení se uchovává 30 dní
  - **Domů → Nastavení → Statistiky využití → Kvóty a rozpočty · Pouze místně** Upozornění na rozpočet pouze informuje. Přísný rozpočet blokuje požadavky při nedostatku prostředků, chybějících cenách či neověřeném stropu účtování.

</details>

---

## Lokalizace v pěti krocích

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Plně automatizovaný postup lokalizace v pěti krocích" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Podrobnou prohlídku rozhraní, doladění parametrů, postup kontroly vloženého textu a nastavení klienta MCP najdete v úplném ilustrovaném [**návodu k použití**](guide.md).

---

## Rychlý start

### 1. Stažení a instalace

Na [**stránce Releases**](https://github.com/yschdxm/renpy-translator/releases) si stáhněte instalační balíček nebo přenosnou verzi pro svůj systém:

| Platforma | Doporučený formát | Popis |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Instalátor nevyžaduje oprávnění správce a obsahuje dekompilační prostředí. Přenosná verze funguje po rozbalení |
| **macOS** | `*.dmg` | Nativní balíček `.app` (architektura závisí na vydání) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | K dispozici jsou architektury `x86_64` a `ARM64` |

### 2. Začínáme ve třech krocích

Na domovské stránce můžete spravovat projekty, nastavovat modely a prohlížet statistiky využití i protokol aplikace.

1. **Spusťte aplikaci**. Zůstává v oznamovací oblasti. Kliknutím pravým tlačítkem otevřete nabídku `Otevřít rozhraní`, `Otevřít v prohlížeči` nebo `Ukončit službu`. Výchozí adresa WebUI je `http://localhost:7861`. **Předvolby → Služba LAN** · Ve výchozím stavu vypnuto. Po zapnutí se připojte přes HTTPS.
   Výchozí upřednostňovaný port je 7861 pro místní službu a 7862 pro službu v síti LAN. Pokud je port obsazený nebo ho systém rezervoval, služba automaticky zvolí volný port a zobrazí upřednostňovanou i skutečnou adresu. Nastavení se nezmění. Při příštím spuštění služba nejprve znovu vyzkouší původní port.
   Aktuální adresu HTTPS najdete v nastavení služby v síti LAN. MCP používá stejný port jako běžící místní služba. Pokud se adresa změní, zkopírujte novou adresu URL pro MCP jedním kliknutím z nastavení a aktualizujte ji v externích klientech.
2. **Nastavte model AI**. V nastavení modelu přidejte poskytovatele nebo vlastní rozhraní kompatibilní s OpenAI (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go a další). Zkontrolujte kontextové okno a maximální délku výstupu, otestujte připojení a konfiguraci uložte a aktivujte.
3. **Importujte hru a začněte překládat**. Ve správě projektů vyberte složku hry, přetáhněte archiv `.zip` nebo použijte zálohu původní hry a vyberte cílový jazyk. Při vytváření projektu se podle potřeby stáhne příslušný Ren'Py SDK. Můžete ho stáhnout také předem v části „Nastavení cest“.

<details>
<summary><b>📁 Přesun složky s daty a závislosti pro dekompilaci her obsahujících pouze rpyc</b></summary>

<br>

#### Datová složka
- **Přenosná verze**. Pokud není nastavena vlastní cesta a do složky lze zapisovat, data se standardně ukládají vedle spustitelného souboru. Před aktualizací ověřte skutečnou cestu, ukončete službu a uložte samostatnou úplnou zálohu.
- **Instalovaná verze**. Průvodce instalací ve Windows standardně používá `%LOCALAPPDATA%\renpy-translator`. Cestu lze upravit v průvodci nebo v části „Nastavení cest → Datová složka“ v aplikaci. Před přesunem z aplikace uložte zálohu mimo starou, novou i instalační složku. Při opětovném spuštění instalátor rozpozná stávající verzi a nabídne **aktualizaci na původním místě** se zachováním složky s daty nebo čistou instalaci. Jazyk instalace lze zvolit ručně. Poprvé se předvolí jazyk zobrazení Windows, případně angličtina. Aktualizace nabídne poslední volbu a odinstalace použije jazyk instalace. Ve Windows se při odinstalaci data ve výchozím nastavení zachovají. V interaktivním režimu můžete potvrdit smazání dat aplikace ze zobrazené složky včetně projektů a místních záloh. Při tiché odinstalaci se data zachovají vždy.

#### Závislosti pro dekompilaci (jen pro hry s rpyc bez zdrojů)
- Instalátor pro Windows i přenosný ZIP obsahují `unrpyc` a `python-embed`. Spouštějí se, pouze pokud program zjistí `.rpyc` bez odpovídajících zdrojů.
- Ve vývojovém prostředí nebo starém přenosném balíčku Windows, který součásti neobsahuje, stáhněte zdrojový kód [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), rozbalte ho a přejmenujte složku na `tools/unrpyc/`. Pro zmrazené běhové prostředí navíc rozbalte [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) do `tools/python-embed/`. Pokud součásti chybějí, program při vytváření projektu pro hru obsahující jen rpyc zobrazí pokyny k instalaci.

</details>

---

## Vývoj a technická architektura

Než začnete přispívat, přečtěte si [úvod pro vývojáře](../../CONTRIBUTING.md). Popisuje izolované spuštění, účel složek, [frontend a rozhraní](../../contributing/ui.md), [matici testů](../../contributing/testing.md) a [pravidla commitů a vydávání](../../contributing/delivery.md).

**Použité technologie**. Backend `FastAPI + SSE + SQLite (Python 3.12)`, frontend `Vue 3 + TypeScript + Naive UI + Pinia` a `pywebview + pystray` pro tři režimy (oznamovací oblast / desktopové okno / WebUI v prohlížeči).

<details>
<summary><b>🛠️ Spuštění ze zdrojů a testování</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Režimy spuštění** (výchozí adresa WebUI je `http://localhost:7861` a lze ji změnit proměnnou prostředí `PORT`. Po úpravách frontendu ve složce `web/` znovu spusťte `npm run build`):

```bash
uv run python run.py              # Režim oznamovací oblasti (výchozí, automaticky otevírá rozhraní, při vývoji s konzolí protokolu)
uv run python run.py --mode gui   # Pouze desktopové okno (zavřením se okno ukončí, služba pokračuje na pozadí)
uv run python run.py --mode web   # Pouze otevření prohlížeče
uv run python run.py --mode server # Služba v popředí (k ladění)
uv run python run.py --mode stop  # Zastavení služby na pozadí
```

**Spuštění testů**:

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Balíčky pro více platforem a vydávání přes CI</b></summary>

<br>

PyInstaller nepodporuje kompilaci pro jinou platformu. GitHub Actions (`.github/workflows/build.yml`) automaticky sestavuje podle matice platforem při odeslání značky `v*` nebo ručním spuštění:

```text
renpy-translator-setup-<ver>-windows.exe          Instalátor pro Windows (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows bez instalace
renpy-translator-<ver>-macos.dmg                  macOS (balíček .app, architektura závisí na vydání)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu (x86_64)
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu (ARM64)
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE (x86_64)
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE (ARM64)
renpy-translator-<ver>-linux-x86_64.AppImage      Univerzální Linux bez instalace (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Univerzální Linux bez instalace (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Přenosný Linux (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Přenosný Linux (ARM64)
```

> Číslo verze se automaticky přebírá ze značky (například odesláním `v0.3.0` → `0.3.0`). Ručně spuštěné testovací sestavení používá označení `dev`.

**Místní sestavení (Windows)**

V čistém pracovním prostoru připravte `staging/tools/unrpyc` a `staging/tools/python-embed`. Balíček nevytvářejte v přenosné složce s uživatelskými projekty, konfigurací nebo protokoly. Nejprve vytvořte instalátor a pak do přenosného ZIP přidejte součásti pro dekompilaci. Úplnou přípravu závislostí a kroky pro všechny platformy popisuje [postup sestavení](../../.github/workflows/build.yml).

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Závislosti desktopového okna v Linuxu**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (balíčky `.deb` / `.rpm` je deklarují k automatické instalaci. Bez nich lze použít službu v popředí a prohlížeč).

</details>

<details>
<summary><b>🏗️ Hlavní principy, strom projektu a schéma databázových tabulek</b></summary>

<br>

#### Hlavní principy
- **Oddělený frontend a backend** · FastAPI REST + SSE. Každé okno používá jedno připojení SSE pro živý průběh úloh a výstup modelu. Po obnovení připojení se načtou uložené události bez opakování požadavků na model.
- **Trvalý běh v oznamovací oblasti**. Služba, desktopové okno a prohlížeč jsou nezávislé procesy. Úlohy běží na pozadí i po zavření všech rozhraní.
- **Trvalé ukládání úloh**. Úlohy a proud událostí se ukládají do `data/app.db`. Po opětovném připojení se události automaticky přehrají. Kolidující úlohy nemohou běžet současně. Stav zrušení se sjednocuje (`cancelled` se chybně neoznačí jako `failed`).
- **Izolace SQLite**. Každý projekt má vlastní `project.db`. Režim WAL a reentrantní zámek na úrovni instance řadí souběžná čtení a zápisy. Překlady se ukládají po jednotlivých položkách.
- **Diagnostika chyb**. Rozhraní zobrazuje chyby, protokol aplikace ukládá kontext zbavený citlivých údajů a podle potřeby lze exportovat diagnostický balíček.
- **Určení kořenové složky s daty**. Pořadí pro `rt_home`: `RT_HOME` → ukazatel platformy → ukazatel vedle programu → zapisovatelná přenosná složka nebo datová složka platformy.

#### Struktura projektu

```text
renpy-translator/
├── run.py                     # Společný vstupní bod (tray/gui/web/server/stop)
├── renpy-translator.spec      # Konfigurace balení PyInstaller s komentáři k seznamu odloženého načítání
├── installer/                 # Skript Inno / specifikace RPM / desktop / generování ikon
├── .github/workflows/         # Sestavení pro více platforem v CI (základní zkouška zahrnuje kontrolu odložených závislostí přes health/deep)
├── tests/                     # Testy pytest (automatická oprava exportu / opakování dávek / kontrola před migrací)
├── server/                    # Backend FastAPI
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Historie úloh, průběh, potvrzení, zrušení a vzájemné vyloučení
│   ├── mcp_service/           # Vrstva připojení MCP (Streamable HTTP @ /mcp + vybrané nebo všechny nástroje)
│   └── api/                   # Trasy REST (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend Vue 3 + Vite + TS + Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Jádro logiky nezávislé na rozhraní
│   ├── db/                    # Projektová databáze (základní tabulky a repozitáře obsahu, postav, termínů, vloženého textu, aktualizací, map a dalších dat)
│   ├── database.py            # Fasáda balíčku db (from db import ProjectDatabase)
│   ├── translator.py          # Fasáda překladu AI (dávka / jednotlivá položka / jména / analýza)
│   ├── llm_client.py          # Klient kompatibilní s OpenAI (opakované pokusy / třídění chyb)
│   ├── prompts.py / prompt_data.py   # Šablony promptů a statické referenční podklady
│   ├── token_budget.py        # Jednotný výpočet rozpočtu tokenů (dávka / kontext / limit výstupu)
│   ├── translation_service.py # Orchestrace překladu (dávky / kontext / zápis do databáze)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Statická analýza průběhu příběhu (větve / scény / rekonstrukce dynamických přechodů, experimentální)
│   ├── scene_builder.py / scene_composer.py   # Sestavování mapy příběhu a skládání miniatur scén pomocí Pillow
│   ├── render_sandbox.py      # Izolované vykreslování v enginu Ren'Py (zvlášť experimentální)
│   ├── ai_screener.py         # Kontrola vloženého textu pomocí AI
│   ├── source_tree.py         # Mezipaměť stromu zdrojového kódu (opětovné využití vstupně-výstupních operací při předvýběru a podrobné kontrole)
│   ├── embedded_strings.py    # Extrakce a označování vloženého textu
│   ├── rt_home.py             # Určení kořenové složky s daty
│   ├── proc_registry.py       # Registr podřízených procesů (ukončování celých stromů procesů při odchodu, aby nevznikaly osiřelé procesy)
│   ├── services/              # Vrstva doménových služeb (založení a aktualizace projektu / export / jména / vložený text / mapy příběhu a vztahů + sdílená orchestrace game_pipeline)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Uživatelská data (neukládají se do commitů)
```

#### Schéma databázových tabulek

| Tabulka | Popis |
| :--- | :--- |
| `project_meta` | Metadata projektu (dvojice klíč–hodnota) |
| `dialogues` | Překlady dialogů (s přiřazením k label) |
| `ui_texts` | Překlady textů rozhraní |
| `characters` | Údaje o postavách (jména, profily a počty replik, primární klíč `id`) |
| `glossary` | Glosář |
| `embedded_candidates` | Kandidáti na vložený text (trvalé ukládání rozhodnutí AI) |
| `story_nodes` / `story_edges` | Uzly scén a hrany přechodů na mapě příběhu (experimentální) |
| `story_scenes` / `story_scene_edges` | Karty scén, kandidáti na miniatury a jejich přiřazení (experimentální) |
| `char_relations` / `char_avatars` | Vztahy a portréty postav (experimentální) |
| `data/app.db: jobs / job_events / settings` | Úlohy / proud událostí / globální nastavení |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Naplánované úlohy / záznam volání LLM / denní využití |

</details>

---

## Poděkování, licence a právní prohlášení

Projekt vychází pod **licencí MIT** (viz [LICENSE](../../LICENSE)). Zvláštní poděkování patří následujícím open-source projektům:

- **[Ren'Py](https://github.com/renpy/renpy)** ([oficiální web](https://www.renpy.org/)) — jeho SDK generuje překladové šablony a jeho engine spouští exportované hry. Hlavní licence je MIT, některé součásti jsou pod LGPL. Autorská práva patří Tomu Rothamelovi a přispěvatelům. Nástroj SDK nedistribuuje, aplikace uživatele navede ke stažení z oficiálního webu.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)** — dekompilátor `.rpyc` (licence MIT, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Distribuční balíčky obsahují úplné znění licence `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (licence PSF, `tools/python-embed/LICENSE.txt`) — je součástí pouze balíčků Windows pro podřízený dekompilační proces ve zmrazeném prostředí.

> [!CAUTION]
> **Před použitím si ověřte splnění podmínek**:
> 1. Nástroj je určen pouze ke **studiu, výzkumu a osobnímu použití**. Překládejte pouze hry, k nimž máte zákonná práva nebo výslovné oprávnění původního autora. Nástroj nepoužívejte k distribuci porušující práva ani ke komerčním účelům.
> 2. Před překladem nebo aktualizací verze doporučujeme vytvořit zálohu původních souborů hry.
> 3. Použitím nástroje potvrzujete, že jste si přečetli celé níže uvedené prohlášení o odpovědnosti a že s ním souhlasíte. Nesete právní odpovědnost i odpovědnost za používání nástroje.

<details>
<summary><b>📜 Rozbalte celé prohlášení o odpovědnosti (9 úplných právních ustanovení)</b></summary>

<br>

#### 1. Účel nástroje
Tento nástroj pro překlad her Ren'Py je určen výhradně ke **studiu, výzkumu a osobnímu použití**. Pomáhá uživatelům překládat hry, **k nimž mají zákonná práva** nebo **k jejichž překladu získali výslovný souhlas původního autora**.

#### 2. Odpovědnost uživatele
Uživatelé nástroje by měli:
- **Dodržovat místní zákony a předpisy**. Ověřte, že váš způsob použití odpovídá právním předpisům vaší země a regionu
- **Respektovat duševní vlastnictví**. Překládejte pouze hry, k nimž máte zákonná práva nebo oprávnění
- **Získat zákonné oprávnění**. Před překladem jakékoli hry si ověřte, že původní autor nebo držitel autorských práv udělil výslovný souhlas
- **Převzít odpovědnost za použití**. Uživatel nese plnou odpovědnost za všechny následky používání nástroje

#### 3. Dodržování právních předpisů
Různé země a regiony mají různé předpisy v následujících oblastech:
- **Autorské právo**. Právo na překlad je součástí autorského práva a překlad bez oprávnění může toto právo porušit
- **Předpisy o obsahu**. Jednotlivé země upravují šíření digitálního obsahu různě
- **Autorská práva k digitálnímu obsahu**. DMCA a podobné zákony stanovují pro digitální obsah zvláštní pravidla
- **Kontrola vývozu**. Některý obsah může podléhat předpisům o vývozních omezeních

**Uživatelé odpovídají za to, že se seznámí s příslušnými místními předpisy a dodržují je.**

#### 4. Vyloučení odpovědnosti vývojářů
Vývojáři tohoto nástroje:
- **Nevytvářejí, neukládají ani nešíří** žádný herní obsah
- **Nepodporují ani neschvalují žádnou formu porušování práv**
- **Nenesou právní odpovědnost za jednání uživatelů**
- **Neodpovídají za žádnou přímou ani nepřímou újmu způsobenou používáním nástroje**
- **Vyhrazují si právo nástroj kdykoli změnit, aktualizovat nebo ukončit jeho poskytování**

#### 5. Autorská práva
- Autorská práva k enginu Ren'Py náleží [Tom Rothamel](https://www.renpy.org/)
- Nástroj pouze napomáhá překladu a nevlastní autorská práva k žádné hře
- Autorská práva k přeloženým hrám náleží jejich původním autorům
- Uživatelé by měli respektovat duševní vlastnictví a výsledky práce původních autorů

#### 6. Zakázané jednání
Je přísně zakázáno používat nástroj k:
- Překladu děl chráněných autorským právem bez oprávnění
- Šíření neoprávněných překladů
- Porušování práv duševního vlastnictví jiných osob
- Šíření nezákonného obsahu
- Jakémukoli protiprávnímu jednání

#### 7. Vyloučení záruk a odpovědnosti
**Nástroj je poskytován „tak, jak je“, bez výslovných či předpokládaných záruk. Vývojáři za žádných okolností neodpovídají za:**
- Jakoukoli přímou, nepřímou, nahodilou, zvláštní, sankční nebo následnou újmu
- Jakékoli následky porušení místních právních předpisů
- Jakékoli nároky vzniklé porušením autorských práv

#### 8. Použitím vyjadřujete souhlas
Použitím nástroje:
- Potvrzujete, že jste si všechna ustanovení tohoto prohlášení přečetli, rozumíte jim a souhlasíte s nimi
- Potvrzujete, že ve vašem regionu je používání nástroje povoleno
- Zavazujete se dodržovat veškeré platné právní předpisy

#### 9. Rozhodné právo
Výklad a uplatnění tohoto prohlášení se řídí právem regionu vývojářů. Veškeré spory by měly být vyřešeny smírným jednáním.

*Na závěr respektujte práci vývojářů her a podporujte legální vydání. Dodržujte místní zákony a respektujte duševní vlastnictví. Nástroj slouží pouze ke studiu a výzkumu. Nepoužívejte ho ke komerčním účelům.*

</details>

---

## 💝 Podpořte vývoj

Nástroj je bezplatný a má otevřený zdrojový kód. Používání modelů třetích stran může být zpoplatněno. Pokud vám ušetřil hodně času při lokalizaci, přidejte **Star** nebo pozvěte autora na kávu některým z níže uvedených způsobů. Každá podpora pomáhá přidávat funkce a opravovat chyby:

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Přidejte hvězdičku!" width="660">
</a>

<sub>🐳 Obrázek podpory pochází z <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a> — jde o službu s „velkou rybou“ do README, jejíž úroveň automaticky stoupá s počtem hvězdiček na GitHubu. Přidejte rybu i do svého repozitáře</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Podpořte mě na Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Platební kód Alipay" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="Platební kód WeChat Pay" height="320"> |

</div>
