<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="A Ren'Py-játékfordító eszköz logója">

# Ren'Py-játékfordító eszköz

**Teljes körű AI-fordítói munkafelület vizuális regények lokalizálásához**
<br>
<sub>A játék importálásától és automatikus kibontásától a szereplőprofilokra támaszkodó, igényes fordításon és az egyszerű verzióváltáson át a fordítási hibák automatikus javításáig és az egykattintásos csomagolásig</sub>

<br>

[![Legújabb verzió](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Leg%C3%BAjabb%20verzi%C3%B3)](https://github.com/yschdxm/renpy-translator/releases)
[![Letöltések száma](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Let%C3%B6lt%C3%A9sek%20sz%C3%A1ma)](https://github.com/yschdxm/renpy-translator/releases)
[![Támogatott platformok](https://img.shields.io/badge/T%C3%A1mogatott%20platformok-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py motor](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-A%20fejleszt%C3%A9s%20t%C3%A1mogat%C3%A1sa-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Megoldandó problémák](#miért-van-rá-szükség) · [Fő funkciók](#a-fő-funkciók-áttekintése) · [Lokalizálási folyamat](#lokalizálás-öt-lépésben) · [Gyors letöltés](#gyors-kezdés) · [Teljes használati útmutató](guide.md) · [Fejlesztés és architektúra](#fejlesztés-és-műszaki-architektúra) · [A fejlesztés támogatása](#-a-fejlesztés-támogatása)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="A Ren'Py-játékfordító eszköz nyitó bemutatóanimációja" width="100%">
</picture>

</div>

**Importálás**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Exportálás**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Kísérleti)

Csomagold ki a teljes Android ZIP-et, majd telepítsd az APK-t a README.txt alapján. Első indításkor válaszd ki a mappát vagy egyszerre az összes .rtdata fájlt. A telepítési útmutató és az alkalmazásban a részek kiválasztására vonatkozó üzenetek a projekt célnyelvén jelennek meg. A rendszer fájlválasztója az eszköz nyelvét használja.

- **Eredeti szerkezetű ZIP**　Sikeres exportáláskor felülírja az azonos nevű fájlt.
- **Csomagok platformonként**　A csomagok kötegenként és platformonként megmaradnak.

<br>

## Miért van rá szükség?

Egy Ren'Py vizuális regény hagyományos lokalizálásakor a munka 80%-át gyakran **a kibontási hibák, az élményt megtörő gépi fordítás, a verziófrissítés miatti újramunka és az exportáláskori összeomlás** emészti fel. Az eszközt a teljes lokalizálási folyamat valós problémáihoz igazítva terveztük újra.

| A hagyományos Ren'Py-lokalizálás buktatói | A Ren'Py-játékfordító eszköz megoldása |
| :--- | :--- |
| **Kibontási és környezeti problémák**<br>`.rpa` csomagok, forráskód nélküli `.rpyc` fájlok, eltérő Ren'Py 7.x / 8.x SDK-verziók | **Projekt létrehozása egy kattintással, mappa kiválasztásával vagy zip behúzásával**. Az eszköz automatikusan felismeri a motor verzióját, elsőként a hozzá illő SDK-t próbálja letölteni, majd automatikusan kibontja és visszafejti a fájlokat, így a projekt azonnal használható. |
| **A következetlen gépi fordítás megtöri az élményt**<br>Ötletszerű névfordítások, következetlenül használt tulajdonnevek és szakkifejezések, egyformán beszélő szereplők | **Igényes, kontextusérzékeny AI-fordítás**. Egyetlen hívás egyszerre ad névfordításokat és készít profilt a szereplők személyiségéről, jellegzetes fordulatairól. A kifejezések automatikusan bekerülnek a szójegyzékbe, és kötegenként a megfelelő helyre kerülnek, így kevesebb Token fogy. |
| **Kimaradt fordítások és exportáláskor összeomló motor**<br>A forrásban `_()` hívásba nem ágyazott gombok kimaradnak, az escape nélküli `%` hibát okoz, a kódba égetett angol betűtípus pedig négyzeteket jelenít meg. | **Beágyazott szövegek keresése, a fordítási hibák önjavítása és csomagolás**. Helyben megkeresi a forrásba ágyazott szöveget, igény szerint AI-val ellenőrzi, automatikusan escape-eli az önálló `%` jelet és lecseréli a fordítás betűtípusát. Exportáláskor az SDK-val ellenőrzi a csomagot, és megkísérli automatikusan kijavítani a fordítási hibákat. |
| **Egy játékfrissítés, és kárba vész a lokalizálás**<br>Az új játékverzió megjelenése után több tízezer régi fordítást nehéz átvinni és helyesen párosítani. | **Helyben frissítés egy kattintással a „Verzió frissítése” funkcióval**. A meglévő fordítás pontos forrásszöveg-egyezés alapján öröklődik. A kissé módosult mondatok fordítása közelítő egyezés alapján előre kitöltődik, és ellenőrzőlistára kerül. A frissítés hibája vagy megszakítása esetén automatikusan visszaáll a korábbi verzió. |
| **Több tízezer mondat kötegelt fordítása fárasztó, az ablak bezárása pedig megszakítja**<br>A kezelőfelület bezárásakor leáll a feladat, éjfélkor nincs, aki kihasználja a féláras API-t, és nehéz egy AI-asszisztensre bízni a műveleteket. | **Három folyamatosan elérhető felület, ütemezett feladatok és közvetlen MCP-kapcsolat**. A rendszertálca, az asztali ablak és a WebUI a háttérszolgáltatástól függetlenül működik. Éjfélen átnyúló kötegelt futások is ütemezhetők, a Claude Code / Cursor pedig közvetlenül csatlakoztatható a műveletek végrehajtásához. |

---

## A fő funkciók áttekintése

Új projekt létrehozásakor 41 célnyelv közül választhat, beleértve az egyszerűsített és a hagyományos kínai változatot is. A célnyelv projektenként rögzített. Ugyanahhoz a játékhoz külön fordítások készíthetők az eredeti játék biztonsági mentéséből. A felület nyelve követheti a rendszerét, vagy kézzel választható. A promptok a felület nyelvének és a projekt célnyelvének megfelelő szabályokat töltik be. A korábbi egyéni sablon az első használat előtt ellenőrizhető és megtartható.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Az öt fő funkció áttekintése" width="100%">
  </picture>
</div>

<br>

### A történet elágazási térképe és a szereplők kapcsolati térképe (kísérleti funkciók)

A fő fordítási és exportálási folyamat mellett két kiegészítő vizualizáció segít a nagy vizuális regények áttekintésében.

- **A történet elágazási térképe**. Statikusan elemzi a játék szkriptjeit, így a menülehetőségeket, ugrásokat és hívásokat, valamint statikusan helyreállítja a dinamikus ugrásokat. Az AI minden jelenethez összefoglalót készít. A jelenetkártyák bélyegképet és előrehaladási színt kapnak (`zöld=teljes` / `sárga=részleges` / `szürke=nincs lefordítva`). A térkép támogatja a befejezéshez ugrást, a keresési találatok útvonalának automatikus kibontását, a fájl szerinti szűrést és a növekményes frissítést.
- **A szereplők kapcsolati térképe**. Az AI végigolvassa a párbeszédeket, és következtet a szereplők frakcióira és kapcsolati hálójára. Frakció szerint szűrhet, megjelenítheti vagy elrejtheti az együttes megjelenést jelző éleket, valamint kézzel adhat hozzá, törölhet és szerkeszthet kapcsolatokat. Újraszámoláskor az AI megőrzi a kézi kapcsolatokat. A szereplőkártyán a sprite-ból készült portré és a kapcsolatok listája látható.
- **Megjelenítés a játékmotorral (kísérleti)**. Alapértelmezésben a Pillow állítja össze a bélyegképeket és a sprite-okat. A funkció bekapcsolásakor fut a játék kódja, ezért csak megbízható játékokhoz használja. A program a játék saját Ren'Py motorjával, elkülönített környezetben játssza vissza és rendereli a képeket, támogatva a valódi ATL-animációkat, a réteges layeredimage sprite-okat és a CG-képeket.

> [!WARNING]
> **Tudnivalók a kísérleti funkciókról**. Az elágazási térkép statikus szkriptelemzésből és AI-összefoglalókból készül. A kapcsolati térképet az AI a párbeszédekből következteti ki. **A térképeket még nem ellenőriztük teljeskörűen, így nem garantált, hogy pontosan egyeznek a játék tényleges cselekményével és kapcsolataival**. Tájékozódásra szolgálnak, és nem befolyásolják a fő fordítási és exportálási folyamatot.
> A motorral végzett megjelenítés különösen kísérleti funkció. Erősen testreszabott inicializálású játékoknál a renderelés hibás vagy hiányos lehet. Hiba esetén egyértelmű jelzés jelenik meg, automatikus, néma visszaváltás nélkül. A kapcsoló bármikor kikapcsolható, így vissza lehet térni a Pillow képgenerálásához.

<details>
<summary><b>📋 A funkciók teljes listájának megnyitása (projektkezelés / fordítás finomítása / AI-modellek / feladatdiagnosztika)</b></summary>

<br>

- **Projektkezelés**
  - A kezdőlap projektkönyvtárából egyszerre több projektet is megnyithat, és mindegyiken külön lapon dolgozhat. Ha két projektet egymás mellett szeretne látni, húzza ki az egyik lapot az ablakból.
  - A projektek alapértelmezés szerint a globális modellt használják. A projekt „Fordítási mód” részében másik konfigurációt is választhat. Ha törli, újabb kérések küldése előtt válasszon másikat.
  - Húzza a projekt lapját egy másik ablak lapsávjára az áthelyezéshez. A másodlagos ablak automatikusan bezárul, ha az utolsó lapját áthelyezi vagy bezárja. A helyi piszkozatok automatikusan mentődnek. A módosításokat a Mentés gombbal írhatja a projektbe.
  - A projekt frissítése, átnevezése vagy törlése előtt mentse a módosításokat, és zárja be a projekt lapját.
  - Projekt létrehozása egy kattintással a játék mappájából vagy zip csomagból, a `.rpa` automatikus kibontásával és a `.rpyc` visszafejtésével (`unrpyc` csak a kizárólag rpyc-t tartalmazó játékokhoz kell).
  - A Ren'Py 8.x / 7.x motor automatikus felismerése és pontos SDK-párosítás. A hiányzó SDK-t automatikusan letölti. Pontos egyezés híján azonos főverzióra vált, és ezt naplózza.
  - A játékba épített célnyelvi fordítás automatikus felismerésekor a kezeléséhez párbeszédablak jelenik meg, hogy az SDK-sablonokkal együtt ne kerüljön be kétszer.
  - Teljes projektcsomagok exportálása és importálása, valamint azonos célnyelvű projektek közötti fordítás-újrahasznosítás az eredeti szöveg párosításával és az ütközések tételes összehasonlításával.
- **Névfordítás és szereplőelemzés**
  - Szereplődefiníciók automatikus kinyerése, beleértve a `DynamicCharacter` definíciókat és a játékos által átnevezhető szereplők helyőrzőit.
  - Ha felismerhető az üres mezőhöz tartozó alapértelmezett név, csak ez jelenik meg lefordítva. A játékos által beírt nevek változatlanok maradnak.
  - Egyetlen AI-hívás egyszerre fordítja le a neveket, elemzi a személyiséget és beszédstílust, valamint fordítási javaslatokat ad. A túl hosszú párbeszédet automatikusan szakaszokra bontja, a köteg méretét a modell kontextusablakához igazítja.
- **A felületi szövegek és párbeszédek igényes fordítása és javítása**
  - Keresés, állapotszűrés (összes / fordítatlan / lefordított / sikertelen), lapozás, rendezés és szűrés szereplő szerint
  - Finomítás többsoros szerkesztőben, a szűrt tartomány előnézete és tömeges csere, valamint a kijelölt vagy az adott sorban lévő fordítás egykattintásos ürítése a fordítatlan állapot visszaállításához.
  - Fordítási hatókör: egy tétel, bejelölt tételek, aktuális oldal, minden fordítatlan tétel, aktuális szűrés vagy megadott szereplő. Indítás előtt megerősíthető, közben bármikor leállítható.
  - Egy kattintással válthat a három mód (részletes, teljes kontextus / könnyített, kifejezésekkel, nevekkel és javaslatokkal / tisztán kötegelt) között, és 5 külön kontextuskapcsolót állíthat be.
  - A stílusútmutatót kézzel írhatja vagy az AI generálhatja párbeszédmintákból. A szójegyzékben vizuálisan adhat hozzá, törölhet és szerkeszthet bejegyzéseket, megtekintheti a szövegforrást és a bevitel módja szerint szűrhet.
  - A beágyazott szöveg kinyerésekor megtekinthető a forráskód környezete, részletesen megítélhető egy mondat, és újraértékelhető az összes jelölt. A helyben megjelölt szövegből az SDK új sablont generál és az adatbázisba importálja.
- **Játék exportálása**
  - A párbeszédek és felületi szövegek fordításának egykattintásos kitöltése, a neveket felülíró `translate python` blokk kiírása, fordítási betűtípusok beillesztése (a `font_replacement_map` beállítással együtt) és hozzáférés biztosítása a nyelvválasztóhoz.
  - A Ren'Py `%` formázási buktatóinak automatikus kezelése (az önálló `%` escape-elése, a `strftime`/`%(name)s` megtartása).
  - A visszafejtéssel létrejött `.rpy` fájlok automatikus eltávolítása, hogy a kész csomag a játék eredeti bájtkódját futtassa. Régi, mentés nélküli projektnél az eszköz egyértelműen jelzi, hogy az SDK-val újra kell fordítani a bájtkódot.
- **AI-modell konfigurálása**
  - OpenAI-kompatibilis interfészek, valamint többek között az Anthropic Messages protokolljainak támogatása (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go stb.). Bármikor válthat konfigurációt, amely a futó feladat megszakítása nélkül azonnal érvénybe lép. A kapcsolat külön tesztelhető.
  - Háromállású gondolkodási mód (alapérték követése / be / ki, kompatibilis többek között a DeepSeek V4, GLM és Doubao hasonló szerkezetű thinking paramétereivel). Ha a hőmérséklet mező üres, az alkalmazás nem küldi el.
  - Az OpenCode Go (`opencode.ai`) automatikusan stabil `x-opencode-session` munkamenet-fejlécet illeszt be.
  - A lapsávon témát válthat. A Preferenciákban megtekintheti a Névjegyet, és kézzel vagy indításkor automatikusan, a háttérben kereshet frissítéseket a GitHub Releases oldalon.
- **Feladatrendszer és diagnosztika**
  - Nyissa meg a Feladatközpontot a kezdőlap oldalsávjáról. A hosszú feladatok a háttérben futnak és tartósan tárolódnak, valós idejű SSE-naplóval. A projektekben kihúzható feladatpanel, állapotsor és futásjelző is elérhető. Frissítés vagy újraindítás után automatikusan újracsatlakozik és visszajátssza az eseményeket.
  - A háttérfeladatok akkor is folytatódnak, ha visszatér a kezdőlapra vagy bezárja a projekt lapját.
  - A folyamatjelző alatti napló időbélyeggel mutatja a szakaszokat, a kötegeket és az eredményeket. Az alkalmazás elutasítja a futó feladattal ütköző új feladatokat és szokásos módosításokat. Amíg a modell fordít, kézzel mentheti a fordításokat. Az adatvesztéssel járó műveleteket, például az érintett fordítások tömeges törlését ilyenkor letiltja a rendszer. Próbálja újra, ha a futó feladat véget ért.
  - 15 feladattípust ütemezhet. A beágyazott szöveg automatikus keresése csak helyi szabályokat használ, nem hívja meg a modellt, és nem kér megerősítést. Az ellenőrzés csak az eredeti játék célprojekthez már hozzárendelt biztonsági másolatára terjed ki.
  - Az interaktív feladatok szünetelhetnek kézi jóváhagyásig, például meglévő fordítás észlelése vagy beágyazott szöveg felülvizsgálata esetén. Az oldal frissítése után a párbeszédablak automatikusan újra megnyílik.
  - A fordítás az aktuális köteg végén leállítható vagy azonnal megszakítható. Újrapróbáláskor csak az eredeti feladat igazolható hatókörébe tartozó, befejezetlen tételek futnak.
  - Párbeszédek vagy felületszövegek kötegelt fordításakor a válaszfolyam megszakadása után az alkalmazás automatikusan újrapróbálkozik. Kérésenként összesen legfeljebb 3 próbálkozás lehetséges, amelyekért többször is felszámíthatnak díjat. Ha a válasz elejére vagy folytatására várva lejár az időkorlát, a feladat leáll.
  - A használati statisztikák oldala modell, Token-típus és projekt szerint mutat trendeket. Idősávos árazást és a korábbi költségek újraszámítását is támogatja. A részletek a kérésnaplóban tekinthetők meg. Az alkalmazásnapló kulcsszó, szint és modul szerint szűrhető. Alapértelmezett megőrzési ideje 30 nap.
  - **Kezdőlap → Beállítások → Használati statisztika → Kvóták és költségkeretek · Csak helyben** A figyelmeztetés csak értesít. A szigorú költségkeret blokkolja a kéréseket, ha kevés a fedezet, hiányzik az egységár vagy nincs igazolt díjplafon.

</details>

---

## Lokalizálás öt lépésben

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Teljesen automatizált, ötlépéses lokalizálási folyamat" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> A felület részletes bemutatásához, a paraméterek finomhangolásához, a beágyazott szöveg ellenőrzéséhez és az MCP-kliens beállításához lásd a teljes, illusztrált [**Használati útmutatót**](guide.md).

---

## Gyors kezdés

### 1. Letöltés és telepítés

A rendszerének megfelelő telepítőt vagy hordozható változatot a [**Releases oldalról**](https://github.com/yschdxm/renpy-translator/releases) töltheti le.

| Platform | Ajánlott formátum | Leírás |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | A telepítőhöz nem kell rendszergazdai jogosultság, és már tartalmazza a visszafejtő környezetet. A hordozható verzió kibontás után azonnal használható. |
| **macOS** | `*.dmg` | Natív `.app` csomag (az architektúra a kiadott csomagtól függ) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Két architektúra áll rendelkezésre, `x86_64` és `ARM64` |

### 2. Kezdés három lépésben

A kezdőlapon kezelheti a projekteket, beállíthatja a modelleket, valamint megtekintheti a használati statisztikákat és az alkalmazásnaplókat.

1. **Indítsa el az alkalmazást**. Futás közben a rendszertálcán marad. A tálca jobb gombos menüjével bármikor választhat a `Felület megnyitása`, `Megnyitás böngészőben` és `Szolgáltatás leállítása` lehetőség közül. A WebUI alapértelmezett címe `http://localhost:7861`. **Preferenciák → LAN-szolgáltatás** · Alapból kikapcsolva. Bekapcsolás után HTTPS-en érhető el.
   Alapértelmezés szerint a helyi szolgáltatás először a 7861-es, a LAN-szolgáltatás pedig a 7862-es porttal próbálkozik. Ha az előnyben részesített port foglalt vagy a rendszer számára van fenntartva, a szolgáltatás automatikusan szabad portot választ, és megjeleníti az előnyben részesített és a tényleges címet is. A beállítások nem változnak. A következő indításkor a szolgáltatás ismét az eredeti porttal próbálkozik először.
   Az aktuális HTTPS-címet a LAN-szolgáltatás beállításaiban találja. Az MCP a helyi szolgáltatás által ténylegesen használt porton érhető el. Ha a cím megváltozik, másolja ki egy kattintással az új MCP-címet a beállításokból, és frissítse a külső kliensekben.
2. **Állítsa be az AI-modellt**. A „Modellbeállítások” alatt adjon hozzá szolgáltatót vagy egyéni, OpenAI-kompatibilis interfészt (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go stb.). Ellenőrizze a kontextusablakot és a maximális kimeneti hosszt, kattintson a „Kapcsolat tesztelése” lehetőségre, majd mentse és aktiválja.
3. **Importálja a játékot, és kezdje el a fordítást**. A „Projektkezelés” alatt válassza ki a játék mappáját, húzzon be egy `.zip` csomagot, vagy használja az eredeti játék biztonsági mentését, majd válassza ki a célnyelvet. Projektlétrehozáskor a megfelelő Ren'Py SDK szükség esetén letöltődik. Előre, kézzel is letöltheti az „Elérési utak beállítása” alatt.

<details>
<summary><b>📁 Az adatmappa költöztetése és a csak rpyc-t tartalmazó játékok visszafejtésének függőségei</b></summary>

<br>

#### Adatmappa
- **Hordozható verzió**. Ha nincs egyéni elérési út és a mappa írható, az adatok alapértelmezésben a futtatható fájl mappájában vannak. Frissítés előtt ellenőrizze a tényleges elérési utat, lépjen ki a szolgáltatásból, és mentse el külön a teljes biztonsági másolatot.
- **Telepített verzió**. A Windows telepítő alapértelmezésben a `%LOCALAPPDATA%\renpy-translator` mappát használja. Az elérési út a telepítőben és az alkalmazás „Elérési utak beállítása → Adatmappa” menüpontjában is módosítható. Alkalmazáson belüli költöztetés előtt a mentést a régi és új adatmappán, valamint a telepítési mappán kívül tárolja. A telepítő ismételt futtatása automatikusan felismeri a meglévő verziót, és lehetővé teszi a **helyben frissítést az eredeti útvonalon** (az adatmappa megtartásával) vagy a tiszta telepítést. A telepítés nyelve kiválasztható. Első alkalommal a Windows megjelenítési nyelve az alapértelmezett, ennek hiányában az angol. Frissítéskor az előző választás az alapértelmezett, eltávolításkor a telepítés nyelve érvényes. Windows rendszeren az eltávolítás alapértelmezés szerint megőrzi az adatokat. Interaktív eltávolításkor jóváhagyhatja az alkalmazás adatainak törlését a megjelenített mappából, beleértve a projekteket és a helyi biztonsági másolatokat is. Csendes eltávolításkor az adatok mindig megmaradnak.

#### Visszafejtési függőségek (csak forráskód nélküli, kizárólag rpyc-t tartalmazó játékokhoz)
- A Windows telepítő és a hordozható ZIP egyaránt tartalmazza az `unrpyc` és a `python-embed` összetevőt. Csak akkor futtatja őket a program, ha olyan `.rpyc` fájlt talál, amelyhez hiányzik a megfelelő forrás.
- Fejlesztői környezetben vagy hiányos régi Windows hordozható csomagnál töltse le a(z) [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4) forrását, bontsa ki és nevezze át `tools/unrpyc/` névre. A csomagolt futtatási környezethez a(z) [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) csomagot is bontsa ki a `tools/python-embed/` mappába. Ha a komponensek nincsenek beállítva, és a játék csak rpyc-fájlokat tartalmaz, a projekt létrehozásakor egyértelmű telepítési útmutatást kap.

</details>

---

## Fejlesztés és műszaki architektúra

Közreműködés előtt olvassa el a [Fejlesztői útmutatót](../../CONTRIBUTING.md). Ez kitér az elkülönített indításra, a mappák szerepére, a [frontendre és a felületre](../../contributing/ui.md), a [tesztmátrixra](../../contributing/testing.md) és a [commitolásra és kiadásra](../../contributing/delivery.md).

**Technológiai környezet**. Backend: `FastAPI + SSE + SQLite (Python 3.12)`. Frontend: `Vue 3 + TypeScript + Naive UI + Pinia`. A `pywebview + pystray` adja a háromféle felületet (rendszertálca / asztali ablak / böngészős WebUI).

<details>
<summary><b>🛠️ Futtatás forrásból és tesztelés</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Futtatási módok** (a WebUI alapértelmezett címe `http://localhost:7861`, amely a `PORT` környezeti változóval módosítható. Frontendmódosítás után lépjen a `web/` könyvtárba, és futtassa újra az `npm run build` parancsot).

```bash
uv run python run.py              # Tálcamód (alapértelmezett, automatikusan megnyitja a felületet, fejlesztésnél naplókonzollal)
uv run python run.py --mode gui   # Csak asztali ablak (az ablak bezárásakor a felület kilép, a szolgáltatás a háttérben marad)
uv run python run.py --mode web   # Csak böngésző megnyitása
uv run python run.py --mode server # Előtérben futó szolgáltatás (hibakereséshez)
uv run python run.py --mode stop  # Háttérszolgáltatás leállítása
```

**Tesztek futtatása**:

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Platformközi csomagolás és kiadás CI-vel</b></summary>

<br>

A PyInstaller nem támogatja a keresztfordítást. A GitHub Actions (`.github/workflows/build.yml`) a `v*` címke feltöltésekor vagy kézi indításkor a platformmátrix szerint automatikusan elkészíti a csomagokat:

```text
renpy-translator-setup-<ver>-windows.exe          Windows-telepítő (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows-verzió telepítés nélkül
renpy-translator-<ver>-macos.dmg                  macOS (.app csomag, az architektúra a kiadott csomagtól függ)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Általános Linux-verzió telepítés nélkül (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Általános Linux-verzió telepítés nélkül (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Hordozható Linux-verzió (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Hordozható Linux-verzió (ARM64)
```

> A verziószám automatikusan a címkéből származik (például `v0.3.0` feltöltése → `0.3.0`). A kézzel indított tesztbuild helyőrzője a `dev`.

**Helyi build (Windows)**

Tiszta buildmunkaterületen készítse elő a `staging/tools/unrpyc` és a `staging/tools/python-embed` mappát. Ne csomagoljon olyan hordozható mappában, amely már tartalmaz felhasználói projekteket, beállításokat vagy naplókat. Először a telepítőt állítsa elő, majd tegye az elemző összetevőket a hordozható ZIP-be. A függőségek teljes előkészítését és a platformközi lépéseket lásd a [buildfolyamatban](../../.github/workflows/build.yml).

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Linuxos asztali ablak függőségei**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (a `.deb` / `.rpm` automatikus telepítésre deklarálja. Az asztali függőségek hiányában használható az előtérben futó szolgáltatás és a böngésző).

</details>

<details>
<summary><b>🏗️ Alapvető tervezés, projektkönyvtárfa és adatbázistáblák</b></summary>

<br>

#### Alapvető tervezés
- **Külön frontend és backend** · FastAPI REST + SSE. Minden ablak egy SSE-kapcsolaton jeleníti meg élőben a feladatok állapotát és a modell válaszát. Újracsatlakozáskor a mentett események a modellkérések újbóli elküldése nélkül állnak helyre.
- **Folyamatos működés a rendszertálcán**. A szolgáltatás, az asztali ablak és a böngésző külön folyamatot használ. A háttérfeladatok minden felület bezárása után is futnak.
- **Feladatok tartós tárolása**. A feladatok és eseményfolyamok a `data/app.db` fájlba kerülnek. Frissítés és újracsatlakozás után az események automatikusan visszajátszódnak. Az ütköző feladatok nem futhatnak egyszerre. A megszakítás állapota egységes (a `cancelled` nem kap tévesen `failed` jelölést).
- **SQLite-elkülönítés**. Projektenként külön `project.db` áll rendelkezésre. A WAL mód és a példányszintű újrabelépő zár sorba rendezi a párhuzamos írásokat és olvasásokat. A fordítások tételenként kerülnek az adatbázisba.
- **Hibadiagnosztika**. A felület kijelzi a hibát, az alkalmazásnapló érzékeny adatoktól megtisztított környezetet rögzít, és igény szerint diagnosztikai csomag exportálható.
- **Adatgyökér feloldása**. Az `rt_home` prioritási sorrendje: `RT_HOME` → platformmutató → a program melletti mutató → írható hordozható mappa vagy platformadatmappa.

#### Projektstruktúra

```text
renpy-translator/
├── run.py                     # Egységes belépési pont (tray/gui/web/server/stop)
├── renpy-translator.spec      # PyInstaller-csomagolási konfiguráció (megjegyzésekkel a késleltetett betöltési listához)
├── installer/                 # Inno-szkript / RPM spec / desktop / ikongenerálás
├── .github/workflows/         # Platformközi CI-build (a füstteszt a késleltetett függőségek health/deep ellenőrzését is tartalmazza)
├── tests/                     # pytest-tesztek (automatikus exportjavítás / köteg újrapróbálása / költöztetés előellenőrzése)
├── server/                    # FastAPI-backend
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Feladatelőzmények, állapotjelzés, megerősítés, megszakítás és kölcsönös kizárás
│   ├── mcp_service/           # MCP-integrációs réteg (Streamable HTTP @ /mcp + válogatott vagy teljes eszközkészlet)
│   └── api/                   # REST-útvonalak (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Vue 3 + Vite + TS + Naive UI frontend
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Tiszta logikai mag (a felülettől független)
│   ├── db/                    # Projektadatbázis (alaptáblák, tartalom, szereplők, kifejezések, beágyazott szöveg, frissítések, térképek és más adatok tárolói)
│   ├── database.py            # A db csomag homlokzata (from db import ProjectDatabase)
│   ├── translator.py          # AI-fordítási homlokzat (köteg / egyedi tétel / név / elemzés)
│   ├── llm_client.py          # OpenAI-kompatibilis kliens (újrapróbálás / hibaosztályozás)
│   ├── prompts.py / prompt_data.py   # Prompt-sablonok és statikus referenciaadatok
│   ├── token_budget.py        # Egységes tokenkeret-számítás (köteg / kontextus / kimeneti korlát)
│   ├── translation_service.py # Fordításvezérlés (kötegelés / kontextus / adatbázisba írás)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # A történetfolyam statikus elemzése (ágak / jelenetek / dinamikus ugrások helyreállítása, kísérleti)
│   ├── scene_builder.py / scene_composer.py   # Történettérkép építése / jelenetbélyegképek összeállítása Pillow-val
│   ├── render_sandbox.py      # A Ren'Py motor renderelési sandboxa (különösen kísérleti)
│   ├── ai_screener.py         # Beágyazott szöveg AI-ellenőrzése
│   ├── source_tree.py         # A forrásfa gyorsítótára (I/O újrafelhasználása az előszűréshez és a részletes értékeléshez)
│   ├── embedded_strings.py    # Beágyazott szöveg kinyerése és jelölése
│   ├── rt_home.py             # Adatgyökér feloldása
│   ├── proc_registry.py       # Alfolyamat-nyilvántartás (kilépéskor a folyamatfák központi leállítása az árván maradó folyamatok elkerülésére)
│   ├── services/              # Üzleti szolgáltatási réteg (projektlétrehozás / frissítés / export / nevek / beágyazott szöveg / történettérkép / kapcsolati térkép + a game_pipeline közös vezérlése)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Felhasználói adatok (nem kerülnek commitba)
```

#### Az adatbázistáblák szerkezete

| Tábla | Leírás |
| :--- | :--- |
| `project_meta` | Projektmetaadatok (kulcs–érték párok) |
| `dialogues` | Párbeszédfordítások (a hozzájuk tartozó label megjelölésével) |
| `ui_texts` | Felületi szövegek fordításai |
| `characters` | Szereplőinformációk (név + profil + párbeszédsorok száma, az `id` az elsődleges kulcs) |
| `glossary` | Szójegyzék |
| `embedded_candidates` | Beágyazott szövegjelöltek (az AI döntésének tartós tárolásával) |
| `story_nodes` / `story_edges` | A történettérkép jelenetcsomópontjai és ugrásélei (kísérleti) |
| `story_scenes` / `story_scene_edges` | Jelenetkártyák, bélyegképjelöltek és hozzárendelésük (kísérleti) |
| `char_relations` / `char_avatars` | Szereplőkapcsolatok és sprite-portrék (kísérleti) |
| `data/app.db: jobs / job_events / settings` | Feladatok / eseményfolyam / globális beállítások |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Ütemezett feladatok / LLM-hívási nyomvonalak / napi használat |

</details>

---

## Köszönetnyilvánítás, licenc és megfelelőségi nyilatkozat

A projekt **MIT-licenc** alatt jelenik meg (lásd [LICENSE](../../LICENSE)). Külön köszönet a következő nyílt forráskódú projekteknek:

- **[Ren'Py](https://github.com/renpy/renpy)** ([hivatalos webhely](https://www.renpy.org/)). Az eszköz ennek az SDK-jával generálja a fordítási sablonokat, és ezt használja az exportált játék futtatómotorjaként. A licenc főként MIT, egyes összetevők LGPL alatt állnak. A szerzői jog Tom Rothamelt és a közreműködőket illeti. Az eszköz nem terjeszti az SDK-t, az alkalmazás a hivatalos letöltéshez irányítja a felhasználókat.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)** a `.rpyc` visszafejtője (MIT-licenc, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). A terjesztési csomag a teljes licencszöveget a `tools/unrpyc/LICENSE` fájlban tartalmazza.
- **Python Embeddable Package** (PSF-licenc, `tools/python-embed/LICENSE.txt`). Csak a Windows terjesztési csomag tartalmazza, a csomagolt környezetben futó visszafejtő alfolyamathoz.

> [!CAUTION]
> **Használat előtt feltétlenül ellenőrizze a következőket**:
> 1. Az eszköz kizárólag **tanulásra, kutatásra és személyes használatra** szolgál. Csak olyan játékot fordítson, amelyhez jogszerű jogosultsága vagy az eredeti szerző kifejezett engedélye van. Ne használja jogsértő terjesztésre vagy üzleti célokra.
> 2. Fordítás és verziófrissítés előtt ajánlott biztonsági mentést készíteni az eredeti játékfájlokról.
> 3. Az eszköz használatával kijelenti, hogy elolvasta és elfogadta az alábbi teljes felelősségkizárási nyilatkozatot, és vállalja a kapcsolódó jogi és használati felelősséget.

<details>
<summary><b>📜 A teljes felelősségkizárási nyilatkozat megnyitása (9 teljes jogi rendelkezés)</b></summary>

<br>

#### 1. Az eszköz célja
Ez az eszköz (Ren'Py-játékfordító eszköz) kizárólag **tanulásra, kutatásra és személyes használatra** szolgál. Az eszköz célja, hogy segítsen olyan játékok fordításában, amelyekhez a felhasználók **jogszerű jogosultsággal rendelkeznek**, vagy amelyekre **megkapták az eredeti szerző kifejezett engedélyét**.

#### 2. A felhasználó felelőssége
Az eszköz felhasználói kötelesek:
- **Betartani a helyi jogszabályokat és előírásokat**. Gondoskodjon arról, hogy az eszköz használata megfeleljen az országában vagy régiójában hatályos jogszabályoknak és előírásoknak.
- **Tiszteletben tartani a szellemi tulajdont**. Csak olyan játékokat fordítson, amelyekhez jogszerű jogosultsága vagy engedélye van.
- **Megszerezni a jogszerű engedélyt**. Bármely játék fordítása előtt szerezze be az eredeti szerző vagy a szerzői jog jogosultjának kifejezett engedélyét.
- **Felelősséget vállalni a használatért**. A felhasználó teljes felelősséget visel az eszköz használatának minden következményéért.

#### 3. Jogi megfelelés
A különböző országokban és régiókban eltérő jogszabályok vonatkoznak a következőkre:
- **Szerzői jog**. A fordítás joga a szerzői jog része. Az engedély nélküli fordítás jogsértés lehet.
- **Tartalomszabályozás**. Az országok eltérően szabályozzák a digitális tartalom terjesztését.
- **Digitális szerzői jog**. A DMCA és más hasonló törvények sajátos rendelkezéseket tartalmaznak a digitális tartalomra.
- **Exportellenőrzés**. Bizonyos tartalmakra exportellenőrzési korlátozások vonatkozhatnak.

**A felhasználó felelőssége, hogy megismerje és betartsa a régiójában alkalmazandó jogszabályokat és előírásokat.**

#### 4. A fejlesztők felelősségének kizárása
Az eszköz fejlesztői:
- **Nem készítenek, tárolnak vagy terjesztenek** játéktartalmat
- **Nem ösztönzik és nem támogatják a jogsértések semmilyen formáját**
- **Nem vállalnak jogi felelősséget a felhasználók magatartásáért**
- **Nem felelnek az eszköz használatából eredő közvetlen vagy közvetett veszteségekért**
- **Fenntartják a jogot az eszköz bármikori módosítására, frissítésére vagy megszüntetésére**

#### 5. Szerzői jogi nyilatkozat
- A Ren'Py motor szerzői joga a következő jogosultat illeti: [Tom Rothamel](https://www.renpy.org/)
- Az eszköz kizárólag fordítási segédeszköz, és egyetlen játékra sem rendelkezik szerzői joggal
- A lefordított játék szerzői joga az eredeti szerzőnél marad
- A felhasználóknak tiszteletben kell tartaniuk az eredeti szerző szellemi tulajdonát és munkájának eredményét

#### 6. Tiltott tevékenységek
Az eszköz használata szigorúan tilos az alábbiakra:
- Szerzői jog által védett művek engedély nélküli fordítása
- Engedély nélküli fordítások terjesztése
- Mások szellemitulajdon-jogainak megsértése
- Jogellenes tartalom terjesztése
- Bármilyen jogellenes tevékenység

#### 7. Felelősségkizárás
**Az eszköz „jelenlegi állapotában” érhető el, kifejezett vagy hallgatólagos garancia nélkül. A fejlesztők semmilyen körülmények között nem felelnek a következőkért:**
- Bármilyen közvetlen, közvetett, járulékos, különleges, büntető jellegű vagy következményi kár
- A helyi jog megsértéséből eredő bármely következmény
- Szerzői jogi jogsértésből eredő bármely követelés

#### 8. A használat elfogadást jelent
Az eszköz használatával kijelenti, hogy:
- Elolvasta, megértette és elfogadta a felelősségkizárási nyilatkozat minden feltételét
- Megerősíti, hogy az eszköz használata az Ön régiójában megengedett
- Vállalja, hogy betart minden alkalmazandó jogszabályt és előírást

#### 9. Alkalmazandó jog
E nyilatkozat értelmezésére és végrehajtására a fejlesztő régiójának joga irányadó. A vitákat békés egyeztetéssel kell rendezni.

*Végső emlékeztető: Tartsa tiszteletben a játékfejlesztők munkáját, és támogassa a hivatalos játékkiadásokat. Tartsa be a helyi jogszabályokat és előírásokat, és tisztelje a szellemi tulajdont. Az eszköz kizárólag tanulásra és kutatásra szolgál. Ne használja üzleti célokra.*

</details>

---

## 💝 A fejlesztés támogatása

Az eszköz ingyenes és nyílt forráskódú. Külső modellek használata költséggel járhat. Ha sok időt takarított meg vele a lokalizálás során, adhat egy **Star** jelölést, vagy az alábbi módokon meghívhatja a szerzőt egy kávéra. Minden támogatás hozzájárul a későbbi fejlesztésekhez és hibajavításokhoz.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Adjon egy Star jelölést!" width="660">
</a>

<sub>🐳 A támogatói kép forrása a(z) <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>. Ez Whale Star README-támogatói képszolgáltatása, amely a GitHub Star jelölések száma szerint automatikusan szintet vált. Saját kódtárában is elhelyezhet egy képet.</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Támogasson az Afdianon"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Alipay fizetésfogadási QR-kód" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="WeChat Pay fizetésfogadási QR-kód" height="320"> |

</div>
