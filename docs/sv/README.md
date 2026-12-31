<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logotyp för Ren'Py-spelöversättaren">

# Ren'Py-spelöversättaren

**En komplett AI-arbetsmiljö för översättning av visuella romaner**
<br>
<sub>Från spelimport med automatisk uppackning och kontextbaserad översättning med rollfigursprofiler till smidig överföring vid versionsuppdateringar och paketering med ett klick och automatisk kompilationsreparation</sub>

<br>

[![Senaste version](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Senaste%20version)](https://github.com/yschdxm/renpy-translator/releases)
[![Totalt antal nedladdningar](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Totalt%20antal%20nedladdningar)](https://github.com/yschdxm/renpy-translator/releases)
[![Plattformar som stöds](https://img.shields.io/badge/Plattformar%20som%20st%C3%B6ds-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py-motorn](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-St%C3%B6d%20utvecklingen-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Vanliga problem](#varför-behövs-verktyget) · [Kärnfunktioner](#kärnfunktioner-i-korthet) · [Översättningsflöde](#översätt-i-fem-steg) · [Snabb nedladdning](#kom-igång) · [Fullständig användarhandbok](guide.md) · [Utveckling och arkitektur](#utveckling-och-teknisk-arkitektur) · [Stöd utvecklingen](#-stöd-utvecklingen)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animerad huvuddemo för Ren'Py-spelöversättaren" width="100%">
</picture>

</div>

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Export**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimentell)

Packa upp hela ZIP-filen för Android och installera APK-filen enligt README.txt. Välj mappen eller alla .rtdata-filer på en gång vid första starten. Installationsguiden och anvisningarna för att välja delar i appen visas på projektets målspråk. Systemets filväljare använder enhetens språk.

- **ZIP med originalstruktur**　Vid lyckad export ersätts filen med samma namn.
- **Paket per plattform**　Paketen sparas per omgång och plattform.

<br>

## Varför behövs verktyget?

När en visuell Ren'Py-roman lokaliseras på traditionellt vis går ofta 80 procent av arbetet åt till **uppackningsfel, maskinöversättningar som bryter inlevelsen, dubbelarbete vid versionsuppdateringar och krascher vid export**. Verktyget utgår från konkreta problem i hela översättningsflödet.

| Mardrömmen med traditionell Ren'Py-lokalisering | Så löser Ren'Py-spelöversättaren problemen |
| :--- | :--- |
| **Strul med uppackning och miljö**<br>`.rpa`-arkiv, `.rpyc`-filer utan källkod och SDK-versioner som inte matchar Ren'Py 7.x eller 8.x | **Skapa ett projekt med ett klick genom att välja en mapp eller dra in en zip-fil**. Verktyget identifierar motorversionen, hämtar i första hand rätt SDK och packar upp och dekompilerar automatiskt så att du kan börja direkt. |
| **Maskinöversättningen bryter inlevelsen**<br>Namn översätts godtyckligt, facktermer är inkonsekventa och alla rollfigurer låter likadant. | **Kontextmedveten AI-översättning**. Ett anrop översätter namn och tar fram profiler för rollfigurernas personlighet och språkliga vanor. Ordlistan byggs upp automatiskt och relevanta termer läggs till i varje batch för att spara token. |
| **Missade texter och motorkrascher vid export**<br>Knappar utan `_()` i källkoden förbises, oskyddade `%` orsakar fel och hårdkodade engelska teckensnitt visar fyrkanter. | **Sök efter inbäddad text och reparera kompileringsfel automatiskt vid export**. Verktyget söker lokalt i källkoden, erbjuder valfri AI-granskning, skyddar oskyddade `%` och byter teckensnitt för översättningarna. Vid export kontrolleras resultatet med SDK:t och kompileringsfel försöker verktyget åtgärda automatiskt. |
| **En speluppdatering gör översättningsarbetet ogjort**<br>När skaparen släpper en ny version är det svårt att föra över och matcha tiotusentals tidigare översättningar. | **Uppgradera projektet på plats med ett klick på Uppdatera version**. Befintliga översättningar förs över vid exakt matchning av originaltext. Små ändringar ger preliminära träffar och en granskningslista. Vid fel eller avbrott återställs den tidigare versionen automatiskt. |
| **Tiotusentals rader i batchar kräver tillsyn och uppgiften bryts när fönstret stängs**<br>Uppgifter avbryts när gränssnittet stängs, ingen övervakar API-anrop när nattpriset är halverat och det är svårt att överlåta arbetet till en AI-assistent. | **Tre gränssnitt med bakgrundsdrift, schemalagda uppgifter och direkt MCP-anslutning**. Bakgrundstjänsten körs vidare även när gränssnittet i meddelandefältet, skrivbordsfönstret och WebUI stängs. Du kan schemalägga batchkörningar över midnatt och låta Claude Code eller Cursor styra verktyget direkt. |

---

## Kärnfunktioner i korthet

När du skapar ett projekt kan du välja mellan 41 målspråk, inklusive förenklad och traditionell kinesiska. Varje projekt har ett fast målspråk. Du kan skapa flera översättningar av samma spel från säkerhetskopian av originalspelet. Gränssnittsspråket kan följa systemet eller väljas manuellt. Promptreglerna väljs efter gränssnittsspråket och projektets målspråk. Äldre anpassade mallar kan behållas efter kontroll vid första användningen.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Fem kärnfunktioner i korthet" width="100%">
  </picture>
</div>

<br>

### Diagram över berättelsens förgreningar och rollfigurernas relationer (experimentellt)

Utöver huvudflödet för översättning och export finns två kompletterande visualiseringar för omfattande visuella romaner.

- **Förgreningsdiagram**. Spelskript analyseras statiskt, inklusive menyval, hopp, anrop och statisk rekonstruktion av dynamiska hopp. AI sammanfattar varje scen. Scenkorten har miniatyrbilder och färgmarkeringar för översättningsstatus (`grönt=klart` / `gult=delvis` / `grått=oöversatt`). Du kan hoppa till slut, automatiskt fälla ut sökvägar till träffar, filtrera efter fil och uppdatera stegvis.
- **Relationsdiagram för rollfigurer**. AI går igenom dialogen för att härleda grupper och relationer. Du kan filtrera på grupp, visa eller dölja länkar för gemensamma framträdanden och lägga till, ta bort eller ändra relationer manuellt. Manuella relationer behålls när AI räknar om. Rollfigurskorten visar porträtt hämtade från spelets figurbilder och en relationslista.
- **Återgivning med spelmotorn (experimentellt)**. Pillow sätter som standard samman miniatyrer och rollfigursbilder. Om funktionen aktiveras körs spelkod, så använd den bara för spel du litar på. Programmet spelar upp och återger scener med spelets egen Ren'Py-motor i en sandlåda, med äkta ATL-animationer, skiktade figurbilder med layeredimage och CG-bilder.

> [!WARNING]
> **Om de experimentella funktionerna**. Förgreningsdiagrammet bygger på statisk skriptanalys och AI-sammanfattningar. Rollfigurernas relationer härleds av AI från dialogen. Funktionerna är **inte fullständigt validerade och kan avvika från spelets faktiska handling eller relationer**. De är avsedda för orientering och påverkar inte översättning eller export.
> Återgivning med spelmotorn är särskilt experimentell. I spel med starkt anpassad initiering kan den misslyckas eller bli ofullständig. Fel visas uttryckligen, utan tyst återgång. Du kan när som helst stänga av funktionen och återgå till Pillow.

<details>
<summary><b>📋 Fäll ut hela funktionslistan (projekthantering, översättningsarbete, AI-modeller och uppgiftsdiagnostik)</b></summary>

<br>

- **Projekthantering**
  - I projektbiblioteket på startsidan kan du öppna flera projekt samtidigt och arbeta med varje projekt på en egen flik.
  - Projekt använder den globala modellen som standard. Du kan välja en annan konfiguration under ”Översättningsläge” i projektet. Om du tar bort den måste du välja en ny innan du skickar fler förfrågningar.
  - Dra projektfliken till flikraden i ett annat fönster för att flytta den dit. Ett extra fönster stängs automatiskt när du flyttar eller stänger den sista fliken. Dra ut en flik för att öppna ett nytt fönster. Lokala utkast sparas automatiskt. Välj Spara för att tillämpa ändringarna i projektet.
  - Spara ändringarna och stäng projektets flik innan du uppdaterar, byter namn på eller tar bort projektet.
  - Skapa projekt med ett klick från en spelmapp eller zip-fil, packa upp `.rpa` och dekompilera `.rpyc` automatiskt. Bara spel med enbart rpyc-filer behöver `unrpyc`.
  - Identifierar automatiskt Ren'Py 8.x och 7.x och matchar exakt SDK-version. Saknade SDK:er laddas ned automatiskt. Om exakt version saknas används samma huvudversion och valet loggas.
  - Upptäcker automatiskt om spelet redan innehåller en översättning till målspråket och frågar hur den ska hanteras för att undvika dubbla importer med SDK-mallarna.
  - Exportera och importera hela projekt. Återanvänd översättningar mellan projekt med samma målspråk genom att matcha originaltext och jämföra konflikter post för post.
- **Namnöversättning och rollfigursanalys**
  - Extraherar automatiskt rollfigursdefinitioner, inklusive `DynamicCharacter` och platshållare för namn som spelaren får ändra.
  - När standardnamnet för ett tomt fält identifieras översätts bara det. Namn som spelaren skriver in bevaras.
  - Ett AI-anrop översätter namn och analyserar personlighet, talstil och översättningsråd. Mycket långa repliker delas automatiskt upp. Batchstorlek beräknas dynamiskt efter modellens kontextfönster.
- **Översätt och korrekturläs gränssnittstexter och dialog**
  - Sökning, statusfilter (alla, oöversatta, översatta och misslyckade), sidindelning, sortering och filtrering efter rollfigur
  - Finjustera i en flerradsredigerare, förhandsgranska det filtrerade urvalet och ersätt text i flera poster. Rensa markerade översättningar eller en enskild rad direkt med ett klick för att återställa statusen till oöversatt.
  - Översätt en post, markerade poster, aktuell sida, alla oöversatta poster, aktuellt filter eller valda rollfigurer. Bekräfta omfattningen före start och stoppa när som helst.
  - Växla med ett klick mellan tre lägen (fördjupat med alla funktioner, lätt med termer, namn och förslag, eller ren batchbearbetning) och använd fem separata kontextreglage.
  - Skriv en stilguide själv eller låt AI ta fram en stilguide utifrån ett urval av repliker. Lägg till, ta bort eller redigera termer i ordlistan via gränssnittet, se textkällan och filtrera efter inmatningssätt.
  - När du extraherar inbäddad text kan du spåra fasta texter som skickas till gränssnittet för visning och granska dem i sitt sammanhang i källkoden. När du bekräftar läggs de till i översättningstabellen.
- **Export av spel**
  - Fyll i dialog- och gränssnittsöversättningar med ett klick, skriv ett `translate python`-block som åsidosätter rollfigurernas namn och lägg till teckensnitt för översättningen, inklusive `font_replacement_map`, och ett sätt att välja språk.
  - Hanterar automatiskt formateringsproblem med Ren'Py och `%`. Oskyddade `%` skyddas, medan `strftime` och `%(name)s` bevaras.
  - Tar automatiskt bort `.rpy` som skapats vid dekompilering så att det färdiga paketet kör spelets ursprungliga bytekod. För äldre projekt utan säkerhetskopia visas en uttrycklig uppmaning att kompilera om bytekoden med SDK:t.
- **AI-modellkonfiguration**
  - Stöder OpenAI-kompatibla gränssnitt och protokoll som Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go med flera). Växling mellan konfigurationer träder i kraft direkt och stör inte pågående uppgifter. Anslutningen kan testas.
  - Tre lägen för resonemang (följ standard, på eller av), kompatibla med thinking-parametrar med samma struktur i bland annat DeepSeek V4, GLM och Doubao. Ett tomt temperaturfält skickas inte.
  - För OpenCode Go (`opencode.ai`) läggs ett stabilt sessionshuvud `x-opencode-session` automatiskt till.
  - Du kan byta tema på flikraden. Under Preferenser hittar du Om och Sök efter uppdateringar. Programmet söker efter uppdateringar på GitHub Releases på begäran eller automatiskt i bakgrunden vid start.
- **Uppgiftssystem och diagnostik**
  - Långvariga bakgrundsuppgifter sparas och ger realtidsloggar via SSE. En indikator visar pågående arbete. Efter omladdning eller omstart återansluts du automatiskt och förloppet visas igen.
  - Öppna Uppgiftscenter från sidofältet på startsidan. I ett projekt öppnar du Uppgiftscenter från det övre fältet. Alternativet finns inte i projektets sidofält. Bakgrundsuppgifter fortsätter även om du går tillbaka till startsidan eller stänger en projektflik.
  - Loggen under förloppsindikatorn visar steg, batcher och resultat med tidsstämplar. Appen avvisar nya uppgifter och vanliga ändringar som krockar med en pågående uppgift. Medan modellen översätter kan du spara översättningar manuellt. Destruktiva åtgärder som att rensa alla berörda översättningar på en gång är blockerade. Försök igen när den pågående uppgiften är avslutad.
  - Du kan schemalägga 15 typer av uppgifter. Automatisk sökning efter inbäddad text använder bara lokala regler, utan att anropa modellen eller begära bekräftelse. Kontrollen gäller bara den säkerhetskopia av originalspelet som redan är kopplad till målprojektet.
  - Interaktiva uppgifter kan vänta på att du bekräftar, exempelvis när en befintlig översättning upptäcks eller inbäddad text granskas. Dialogrutan öppnas igen när sidan laddas om.
  - Översättningar kan stoppas efter den aktuella batchen eller avbrytas direkt. Nya försök omfattar endast oavslutade poster inom det fastställbara omfånget för den ursprungliga uppgiften.
  - Om svarsströmmen bryts vid satsvis översättning av dialog eller gränssnittstext försöker appen automatiskt igen. Varje begäran får högst 3 försök totalt och kan debiteras flera gånger. Uppgiften stoppas om tidsgränsen för det första svaret eller fortsatt utmatning överskrids.
  - Användningsstatistiken visar trender per modell, tokentyp och projekt, med tidsstyrd prissättning och omräkning av tidigare kostnader. Detaljer finns i förfrågningsloggen. Programloggen kan filtreras efter sökord, nivå och modul och sparas som standard i 30 dagar.
  - **Startsida → Inställningar → Användningsstatistik → Kvoter och budgetar · Endast lokal åtkomst** En budgetvarning ger bara en avisering. En strikt budget blockerar anrop om saldot är för lågt, priser saknas eller kostnadstaket inte har verifierats.

</details>

---

## Översätt i fem steg

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Helautomatiskt arbetsflöde i fem steg" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Se den fullständiga illustrerade [**användarhandboken**](guide.md) för en genomgång av gränssnittet, finjustering av inställningar, granskning av inbäddad text och konfiguration av MCP-klienter.

---

## Kom igång

### 1. Ladda ned och installera

På [**Releases-sidan**](https://github.com/yschdxm/renpy-translator/releases) kan du hämta installationspaketet eller den portabla versionen för ditt system.

| Plattform | Rekommenderat format | Beskrivning |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Installationspaketet kräver inga administratörsrättigheter och har inbyggd dekompileringsmiljö. Den portabla versionen är redo att användas efter uppackning. |
| **macOS** | `*.dmg` | Inbyggt `.app`-paket. Arkitekturen framgår av versionspaketet. |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Finns för både `x86_64` och `ARM64` |

### 2. Kom igång i tre steg

På startsidan kan du hantera projekt, konfigurera modeller och se användningsstatistik och programloggar.

1. **Starta programmet**. Det körs kvar i meddelandefältet. Högerklicka på ikonen där för att välja `Öppna gränssnittet`, `Öppna i webbläsaren` eller `Avsluta tjänsten`. WebUI har standardadressen `http://localhost:7861`. **Preferenser → LAN-tjänst** · Avstängd som standard. Anslut via HTTPS efter aktivering.
   Som standard försöker den lokala tjänsten först använda port 7861 och LAN-tjänsten port 7862. Om den föredragna porten används eller är reserverad av systemet väljer tjänsten automatiskt en ledig port och visar både den föredragna och den faktiska adressen. Inställningarna ändras inte. Nästa gång tjänsten startar provar den den föredragna porten först.
   Du hittar den aktuella HTTPS-adressen i inställningarna för LAN-tjänsten. MCP använder den port som den lokala tjänsten faktiskt lyssnar på. Om adressen ändras kopierar du den nya MCP-adressen med ett klick i inställningarna och uppdaterar den i dina externa klienter.
2. **Konfigurera AI-modellen**. Lägg till en leverantör eller ett eget OpenAI-kompatibelt gränssnitt i modellinställningarna, till exempel DeepSeek, Claude, GPT, OpenRouter eller OpenCode Go. Kontrollera kontextfönstret och maximal utdatalängd, testa anslutningen, spara och aktivera.
3. **Importera spelet och börja översätta**. Välj en spelmapp i projekthanteringen, dra in ett `.zip`-arkiv eller använd en säkerhetskopia av originalspelet. Välj målspråk. Rätt Ren'Py SDK laddas ned vid behov när projektet skapas. Du kan också hämta det manuellt i förväg under Sökvägsinställningar.

<details>
<summary><b>📁 Flytt av datamappen och beroenden vid dekompilering av spel med enbart rpyc-filer</b></summary>

<br>

#### Datamapp
- **Portabel version**. Om ingen anpassad sökväg har angetts och mappen är skrivbar lagras data som standard bredvid den körbara filen. Kontrollera den faktiska sökvägen, avsluta tjänsten och spara en fullständig säkerhetskopia på en separat plats före uppgradering.
- **Installerad version**. Installationsguiden i Windows använder som standard `%LOCALAPPDATA%\renpy-translator`. Sökvägen kan anpassas i guiden och under Sökvägsinställningar → Datamapp i programmet. Före flytt via programmet ska säkerhetskopian ligga utanför gamla och nya datamappen samt installationsmappen. Om installationspaketet körs igen upptäcks den befintliga versionen automatiskt. Du kan välja **uppdatering på befintlig plats** med bibehållen datamapp eller nyinstallation. Du kan välja installationsspråk. Första gången förväljs visningsspråket i Windows eller engelska om språket saknas. Vid uppdatering förväljs det senaste valet och vid avinstallation används installationsspråket. I Windows sparas data som standard vid avinstallation. Vid interaktiv avinstallation kan du bekräfta att appdata i den angivna mappen ska tas bort, inklusive projekt och lokala säkerhetskopior. Vid tyst avinstallation sparas data alltid.

#### Dekompileringsberoenden (krävs bara för spel som enbart har rpyc-filer och saknar källkod)
- Windows installationspaket och portabla ZIP innehåller `unrpyc` och `python-embed`. De anropas bara när motsvarande källkod till en `.rpyc`-fil saknas.
- I utvecklingsmiljön eller äldre portabla Windows-paket som saknar komponenter kan du hämta källkoden från [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), packa upp den och döpa om mappen till `tools/unrpyc/`. I en fryst körmiljö packar du också upp [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) till `tools/python-embed/`. För spel med enbart rpyc-filer får du en uttrycklig installationsanvisning när du skapar projektet om komponenterna saknas.

</details>

---

## Utveckling och teknisk arkitektur

Läs [utvecklarguiden](../../CONTRIBUTING.md) innan du bidrar. Där beskrivs isolerad start, mapparnas roller, [frontend och UI](../../contributing/ui.md), [testmatrisen](../../contributing/testing.md) och [incheckning och publicering](../../contributing/delivery.md).

**Teknikstack**. Backend med `FastAPI + SSE + SQLite (Python 3.12)`, frontend med `Vue 3 + TypeScript + Naive UI + Pinia` och tre gränssnitt med `pywebview + pystray` (meddelandefält, skrivbordsfönster och WebUI i webbläsaren).

<details>
<summary><b>🛠️ Kör och testa från källkod</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Körlägen**. Standardadressen för WebUI är `http://localhost:7861` och kan ändras med miljövariabeln `PORT`. Efter ändringar i frontend går du till `web/` och kör `npm run build` igen.

```bash
uv run python run.py              # Läge i meddelandefältet (standard, öppnar gränssnittet automatiskt och har loggkonsol vid utveckling)
uv run python run.py --mode gui   # Bara skrivbordsfönster (programmet avslutas när fönstret stängs, tjänsten körs vidare i bakgrunden)
uv run python run.py --mode web   # Öppna bara webbläsaren
uv run python run.py --mode server # Tjänst i förgrunden (för felsökning)
uv run python run.py --mode stop  # Stoppa bakgrundstjänsten
```

**Kör tester**:

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Plattformsöverskridande paketering och CI-publicering</b></summary>

<br>

PyInstaller saknar stöd för korskompilering. GitHub Actions (`.github/workflows/build.yml`) bygger automatiskt enligt plattformsmatrisen när en `v*`-tagg pushas eller bygget startas manuellt.

```text
renpy-translator-setup-<ver>-windows.exe          Windows-installationspaket (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows-version utan installation
renpy-translator-<ver>-macos.dmg                  macOS (.app-paket, arkitektur enligt publicerat paket)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Allmänt Linux-paket utan installation (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Allmänt Linux-paket utan installation (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Portabel Linux-version (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Portabel Linux-version (ARM64)
```

> Versionsnumret hämtas automatiskt från taggen, till exempel `v0.3.0` → `0.3.0`. Manuellt startade testbyggen använder `dev` som platshållare.

**Lokalt bygge (Windows)**

Förbered `staging/tools/unrpyc` och `staging/tools/python-embed` i en ren byggarbetsyta. Paketera aldrig i en portabel mapp där det redan finns användarprojekt, inställningar eller loggar. Skapa först installationspaketet och lägg sedan till dekompileringskomponenterna i den portabla ZIP-filen. Se [byggarbetsflödet](../../.github/workflows/build.yml) för samtliga beroenden och steg för de olika plattformarna.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Beroenden för skrivbordsfönstret på Linux**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` är deklarerade för automatisk installation i `.deb` och `.rpm`. Om skrivbordsberoenden saknas kan du använda tjänsten i förgrunden och webbläsaren.

</details>

<details>
<summary><b>🏗️ Kärndesign, projektträd och databastabeller</b></summary>

<br>

#### Kärndesign
- **Separat frontend och backend** · FastAPI REST + SSE. Varje fönster visar förlopp och modellsvar i realtid via en SSE-anslutning. När anslutningen återställs hämtas sparade händelser utan att förfrågningar skickas till modellen igen.
- **Kontinuerlig körning i meddelandefältet**. Tjänst, skrivbordsfönster och webbläsare är separata processer. Bakgrundsuppgifter fortsätter när alla gränssnitt är stängda.
- **Beständiga uppgifter**. Uppgifter och händelseströmmar sparas i `data/app.db`. Historiken återges efter omladdning och återanslutning. Uppgifter som krockar kan inte köras samtidigt. Avbrottsstatus är standardiserad så att `cancelled` inte felmärks som `failed`.
- **SQLite-isolering**. Varje projekt har en egen `project.db`. WAL-läge och ett återinträdande lås per instans serialiserar samtidiga läsningar och skrivningar. Översättningar sparas post för post.
- **Feldiagnostik**. Gränssnittet visar fel, programloggen sparar sammanhang med känsliga uppgifter maskerade och ett diagnostikpaket kan exporteras vid behov.
- **Hitta dataroten**. Prioritet för `rt_home`: `RT_HOME` → plattformens platspekare → platspekaren bredvid programmet → skrivbar portabel mapp eller plattformens datamapp.

#### Projektstruktur

```text
renpy-translator/
├── run.py                     # Gemensam startpunkt (tray/gui/web/server/stop)
├── renpy-translator.spec      # Paketeringskonfiguration för PyInstaller med kommentarer till listan över fördröjt laddade komponenter
├── installer/                 # Inno-skript, RPM-specifikation, skrivbordsfil och ikongenerering
├── .github/workflows/         # Plattformsöverskridande CI-bygge med röktest för health/deep och fördröjt laddade beroenden
├── tests/                     # pytest-tester för exportreparation, nya batchförsök och förkontroll av migrering
├── server/                    # FastAPI-backend
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Uppgiftshistorik, förlopp, bekräftelser, avbrott och ömsesidig uteslutning
│   ├── mcp_service/           # MCP-lager (Streamable HTTP @ /mcp med utvalda eller alla verktyg)
│   └── api/                   # REST-rutter (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend med Vue 3, Vite, TS och Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Ren kärnlogik utan beroende av gränssnittet
│   ├── db/                    # Projektdatabas med lager för grundtabeller, innehåll, rollfigurer, ordlista, inbäddad text, uppdateringar och diagram
│   ├── database.py            # Fasad för db-paketet (from db import ProjectDatabase)
│   ├── translator.py          # Fasad för AI-översättning av batchar, enskilda poster, namn och analys
│   ├── llm_client.py          # OpenAI-kompatibel klient med nya försök och felklassificering
│   ├── prompts.py / prompt_data.py   # Promptmallar och statiska referensdata
│   ├── token_budget.py        # Gemensam beräkning av tokenbudget för batchar, kontext och utdatagräns
│   ├── translation_service.py # Översättningsorkestrering för batchar, kontext och lagring
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Statisk analys av berättelseflödet med grenar, scener och rekonstruktion av dynamiska hopp (experimentellt)
│   ├── scene_builder.py / scene_composer.py   # Bygg berättelsediagram och sätt samman scenminiatyrer med Pillow
│   ├── render_sandbox.py      # Sandlåda för återgivning med Ren'Py-motorn (särskilt experimentellt)
│   ├── ai_screener.py         # AI-granskning av inbäddad text
│   ├── source_tree.py         # Cache för källkodsträdet för återanvändning av I/O vid förhandsurval och detaljgranskning
│   ├── embedded_strings.py    # Extrahering och markering av inbäddad text
│   ├── rt_home.py             # Hantering av datarotens sökväg
│   ├── proc_registry.py       # Register över underprocesser som avslutar hela processträd vid stängning för att undvika föräldralösa processer
│   ├── services/              # Tjänstelager för projektskapande, uppdateringar, export, namn, inbäddad text, berättelsediagram och relationsdiagram samt gemensam orkestrering i game_pipeline
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Användardata (checkas inte in)
```

#### Databastabeller

| Tabell | Beskrivning |
| :--- | :--- |
| `project_meta` | Projektmetadata som nyckel-värdepar |
| `dialogues` | Dialogöversättningar med tillhörande scenetikett (`label`) |
| `ui_texts` | Översättningar av gränssnittstexter |
| `characters` | Rollfigursinformation med namn, profil och antal repliker. Primärnyckeln är `id`. |
| `glossary` | Ordlista |
| `embedded_candidates` | Kandidater för inbäddad text med sparade AI-bedömningar |
| `story_nodes` / `story_edges` | Scennoder och hoppkanter i berättelsediagrammet (experimentellt) |
| `story_scenes` / `story_scene_edges` | Scenkort, miniatyrkandidater och tillhörighet (experimentellt) |
| `char_relations` / `char_avatars` | Rollfigursrelationer och porträtt (experimentellt) |
| `data/app.db: jobs / job_events / settings` | Uppgifter, händelseströmmar och globala inställningar |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Schemalagda uppgifter, historik för LLM-anrop och daglig användning |

</details>

---

## Tack, licens och efterlevnad

Projektet ges ut under **MIT-licensen** (se [LICENSE](../../LICENSE)). Ett särskilt tack till följande projekt med öppen källkod.

- **[Ren'Py](https://github.com/renpy/renpy)** ([officiell webbplats](https://www.renpy.org/)). Verktyget använder dess SDK för att skapa översättningsmallar och som körmotor för exporterade spel. Licensen är huvudsakligen MIT, med vissa LGPL-komponenter. Upphovsrätten tillhör Tom Rothamel och bidragsgivarna. Verktyget distribuerar inte SDK:t utan hänvisar i programmet till nedladdning från den officiella webbplatsen.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. Dekompilerare för `.rpyc` (MIT-licens, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Paketen innehåller hela licenstexten i `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (PSF-licens, `tools/python-embed/LICENSE.txt`). Ingår endast i Windows-paketen och används av dekompileringens underprocess i den frysta körmiljön.

> [!CAUTION]
> **Kontrollera detta före användning**
> 1. Verktyget är endast avsett för **studier, forskning och privat bruk**. Översätt bara spel som du har lagliga rättigheter till eller som den ursprungliga upphovspersonen uttryckligen har gett tillstånd till. Använd det inte för intrångsgörande distribution eller kommersiella ändamål.
> 2. Säkerhetskopiera helst spelets originalfiler före översättning eller versionsuppdatering.
> 3. Genom att använda verktyget bekräftar du att du läst och godkänt den fullständiga ansvarsfriskrivningen nedan och att du själv tar det juridiska ansvaret och ansvaret för användningen.

<details>
<summary><b>📜 Fäll ut hela ansvarsfriskrivningen (9 fullständiga juridiska villkor)</b></summary>

<br>

#### 1. Verktygets syfte
Verktyget (Ren'Py-spelöversättaren) är enbart avsett för **studier, forskning och privat bruk**. Det ska hjälpa användare att översätta spel **som de har lagliga rättigheter till** eller **som den ursprungliga upphovspersonen uttryckligen har gett tillstånd att översätta**.

#### 2. Användarens ansvar
Användare av verktyget ska följa nedanstående krav.
- **Följ lokala lagar och föreskrifter**. Se till att användningen följer gällande lagar och regler i ditt land och din region.
- **Respektera immateriella rättigheter**. Översätt bara spel som du har lagliga rättigheter eller tillstånd till.
- **Skaffa giltigt tillstånd**. Innan du översätter ett spel ska du se till att du har uttryckligt tillstånd från den ursprungliga upphovspersonen eller rättighetsinnehavaren.
- **Ta ansvar för användningen**. Användaren tar fullt ansvar för alla konsekvenser som uppstår genom användning av verktyget.

#### 3. Rättslig efterlevnad
Observera att lagstiftningen om följande frågor skiljer sig mellan länder och regioner.
- **Upphovsrätt**. Rätten att översätta ingår i upphovsrätten. Översättning utan tillstånd kan innebära intrång.
- **Innehållsregler**. Länder reglerar spridning av digitalt innehåll på olika sätt.
- **Digital upphovsrätt**. Lagar som DMCA innehåller särskilda regler för digitalt innehåll.
- **Exportkontroll**. Visst innehåll kan omfattas av exportkontrollregler.

**Användaren ansvarar för att känna till och följa relevanta lagar och föreskrifter i sin region.**

#### 4. Utvecklarnas ansvarsfriskrivning
Utvecklarna av verktyget anger följande.
- De **producerar, lagrar eller sprider inte** något spelinnehåll.
- **De uppmuntrar eller stöder inte intrång i någon form.**
- **De tar inget juridiskt ansvar för hur användarna använder verktyget.**
- **De ansvarar inte för direkta eller indirekta förluster till följd av användningen.**
- **De förbehåller sig rätten att när som helst ändra, uppdatera eller lägga ned verktyget.**

#### 5. Upphovsrätt
- Upphovsrätten till Ren'Py-motorn tillhör [Tom Rothamel](https://www.renpy.org/)
- Verktyget hjälper till med översättning och har ingen upphovsrätt till något spel.
- Upphovsrätten till översatta spel tillhör den ursprungliga upphovspersonen.
- Användaren ska respektera upphovspersonens immateriella rättigheter och arbete.

#### 6. Förbjuden användning
Verktyget får inte användas för följande.
- Översätta upphovsrättsskyddade verk utan tillstånd
- Distribuera obehöriga översättningar
- Göra intrång i andras immateriella rättigheter
- Sprida olagligt innehåll
- Andra olagliga handlingar

#### 7. Ansvarsfriskrivning
**Verktyget tillhandahålls i befintligt skick utan uttryckliga eller underförstådda garantier. Utvecklarna ansvarar under inga omständigheter för följande.**
- Direkta, indirekta, tillfälliga, särskilda, exemplariska eller följdrelaterade skador
- Konsekvenser av överträdelser av lokal lagstiftning
- Krav som grundar sig på upphovsrättsintrång

#### 8. Användning innebär godkännande
Genom att använda verktyget bekräftar du följande.
- Du har läst och förstått alla villkor i ansvarsfriskrivningen och godkänner dem.
- Du bekräftar att verktyget får användas i din region.
- Du åtar dig att följa alla tillämpliga lagar och föreskrifter.

#### 9. Tillämplig lag
Lagen på den plats där utvecklarna finns gäller för tolkning och tillämpning av ansvarsfriskrivningen. Tvister ska lösas genom förhandling i godo.

*Till sist: respektera spelutvecklarnas arbete och stöd officiella spelutgåvor. Följ lokala lagar och föreskrifter och respektera immateriella rättigheter. Verktyget är endast till för studier och forskning. Använd det inte kommersiellt.*

</details>

---

## 💝 Stöd utvecklingen

Verktyget är kostnadsfritt och har öppen källkod. Tredjepartsmodeller kan medföra kostnader. Om det har sparat mycket översättningsarbete får du gärna ge projektet en **Star** eller bjuda upphovspersonen på en kaffe på något av sätten nedan. Allt stöd bidrar till kommande funktioner och felrättningar.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Ge gärna projektet en Star!" width="660">
</a>

<sub>🐳 Stödbilden kommer från <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>. Tjänsten skapar README-stöd åt den stora feta fisken och höjer nivån automatiskt efter antalet GitHub-stjärnor. Lägg gärna till stödbilden i ditt eget arkiv också.</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Stöd mig på Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Betalningskod för Alipay" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="Betalningskod för WeChat Pay" height="320"> |

</div>
