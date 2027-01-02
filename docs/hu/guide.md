# Ren'Py fordítóeszköz · Felhasználói útmutató

[README](README.md) · [Kiadások](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

**Importálás**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

A ZIP mappákat, a játék ZIP-fájlját vagy APK-t és hozzá tartozó RPA-fájlokat tartalmazhat. A különálló RPA-fájlokat a főcsomaggal együtt is kijelölheti. Több játék vagy platform esetén bontsa ki a külső ZIP-et, és válasszon egy kiadást.

Azonos verziójú eredeti csomag a célplatformhoz (opcionális) · ZIP / APK / XAPK / APKS

**Exportálás**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Kísérleti)

A Ren'Py fordítóeszközzel importáljon egy játékmappát vagy ZIP-fájlt helyi projektbe, ellenőrizze a fordításokat, majd exportálja a játék tesztelhető példányát.

Csak olyan játékot importáljon, amelyben megbízik, és amelynek feldolgozására engedélye van. A modellkérések tartalmazhatják az eredeti szöveget, a fordítást és a kontextust, és költséggel is járhatnak. Először csak kevés szöveggel próbálja ki.

**Első használat**　Válassza ki a szoftver nyelvét a „Preferenciák” lapon, és tesztelje a kapcsolatot a „Modellbeállítások” lapon. Az oldalcím melletti „?” megnyitja a megfelelő fejezetet. A képernyőképek csak a művelet helyét mutatják, a gombok felirata a jelenlegi felület szerint alakul.

Modellbeállítások → Új projekt → Nevek és szereplők → UI-karakterláncok → Párbeszédek → Betűtípus-beállítások → Játék exportálása

**További nyelvek · Languages**

[English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Modellbeállítások

Kezdőlap → Beállítások → Modellbeállítások

![Modellbeállítások](../screenshots/07-settings.png)

Válasszon szolgáltatót vagy egyéni kompatibilis végpontot, adja meg a kulcsot és a modell azonosítóját, majd ellenőrizze a kontextusablakot és a maximális kimeneti hosszt. Tesztelje a kapcsolatot, mentse el, majd aktiválja a konfigurációt.

A „Modelllista lekérése” gombbal online beolvashatja a fiókhoz elérhető modelleket, és egyesítheti őket a legördülő listával. A művelet csak a modellkatalógust olvassa, a fordítandó tartalmat nem küldi el. A sok modellt kínáló platformok (SiliconFlow, OpenRouter stb.) listája online kérhető le, majd kiválasztható. Az „Egyéni OpenAI-kompatibilis végpont” választásakor kézzel is megadhatja a Base URL-t és a modell azonosítóját, így megmarad a különleges átjárókkal való kompatibilitás.

- **Kontextusablak** A modellszolgáltatás által ténylegesen nyújtott teljes ablakkapacitás (1 K = 1024 token, 1 M = 1 048 576 token). Helyi modelleknél a ténylegesen betöltött értéket adja meg.
- **Maximális kimeneti hossz** Az egy kérésben megengedett legnagyobb kimeneti tokenszám (beleértve a szolgáltató által a keretbe számított gondolkodási felhasználást), amely a generálási korlátot és a dinamikus kötegelési megkötéseket adja.
- A gondolkodási tartalom beleszámít a maximális kimeneti hosszba, és minden fordítási és ellenőrzési funkció ezt a beállítást használja.

A speciális beállításokban módosítható a hőmérséklet és a gondolkodási mód. A kifejezett gyorsítótárazás alapértelmezés szerint ki van kapcsolva, és csak egyes szolgáltatáscím és modell kombinációknál érhető el. A gyorsítótárba írás vagy tárolás díjköteles lehet.

Szolgáltató vagy modell váltása után ellenőrizze újra a kapacitást és az egységárat. A régi modellek kontextusablaka K helyett tokenben jelenik meg. A régebbi verziók a 1000 értéket használták a nem megadott kimeneti korlát jelzésére, frissítés után ez a mező üres lesz, és a tényleges kapacitás szerint kell kitölteni. Az új konfigurációban a 1000 kifejezetten megadható.

Az aktivált konfiguráció minden projektre érvényes. Az SDK-ról és az adatmappáról a 2. fejezet, az MCP-integrációról a 16. fejezet, a használati statisztikáról a 19. fejezet szól.

## 2. Útvonalak

![Útvonalak](../screenshots/11-paths.png)

### Ren'Py SDK

Projekt létrehozásakor, frissítésekor és exportálásakor a rendszer a játékmotor verziójához pontosan illő SDK-t használja, a hiányzó pontos verziót automatikusan letölti. Ha a pontos verzió nem szerezhető be, a legfrissebb azonos főverzióra vált vissza, és ezt a feladatnaplóban jelzi. Az SDK mindig az adatmappa `tools/` mappájába kerül.

### Adatmappa

Itt tárolódnak a projektek, a konfigurációk, a naplók és az exportfájlok. Migráció előtt várja meg a feladatok befejezését, készítsen teljes másolatot, és válasszon üres könyvtárat. A migráció alatt ne lépjen ki a szolgáltatásból. A külső eredeti játékmentés helyének módosítása nem költözteti át a régi mentéseket.

A szoftver frissítése előtt exportáljon projektcsomagot, lépjen ki a háttérszolgáltatásból, majd másolja át a teljes adatmappát. Készítsen külső játékmentést is. Visszaálláskor a frissítés előtti másolatot nyissa meg a régi programmal, az új verzióval készült fordításokat pedig tartsa meg külön.

> Migráció előtt a régi és az új könyvtáron kívül is tartson meg egy teljes mentést, és a teljes adatnak hagyjon további helyet. A program először átmásolja és ellenőrzi a fájlokat, és csak a sikeres váltás után törli az egyező régi példányt. A szoftver frissítése önmagában nem igényel kézi migrációt.

## 3. Projektkezelés

![Projektkezelés](../screenshots/01-projects.png)

A projekt javítása vagy frissítése előtt mentse a módosításokat, és minden ablakban zárja be a projekt lapjait.

A kezdőlapon kezelheti a projekteket, beállíthatja a modelleket, valamint megtekintheti a használati statisztikákat és az alkalmazásnaplókat. A kezdőlap projektkönyvtárából egyszerre több projektet is megnyithat, és mindegyiken külön lapon dolgozhat.

Ha két projektet egymás mellett szeretne látni, húzza ki az egyik lapot az ablakból. Ha az új ablak nem nyílik meg, az eredeti lap nyitva marad. Húzás közben a lap követi az egérmutatót.

A projektek alapértelmezés szerint a globális modellt használják. A projekt „Fordítási mód” részében másik konfigurációt is választhat. Ha törli, újabb kérések küldése előtt válasszon másikat.

Húzza a projekt lapját egy másik ablak lapsávjára az áthelyezéshez. A másodlagos ablak automatikusan bezárul, ha az utolsó lapját áthelyezi vagy bezárja. A helyi piszkozatok automatikusan mentődnek. A módosításokat a Mentés gombbal írhatja a projektbe. A projektkönyvtárban a Piszkozat · Exportálás lehetőséggel a projekt törlésekor megtartott piszkozatokat is elérheti. Helyi hálózaton a piszkozatok csak az aktuális böngészőmunkamenetben maradnak meg.

A projektcsomag a fordítási munkát menti, az eredeti játék mentése a javításhoz vagy új projekt létrehozásához kell, az exportált játék pedig a próbafuttatáshoz való. A három nem helyettesítheti egymást.

### Új projekt

![Új projekt](../screenshots/08-new-project.png)

Új projekt létrehozásakor a 41 célnyelv közül választhat egyet. Az alapértelmezett célnyelv követi a felület nyelvét, de a preferenciákban is megadható. Másik nyelvre fordításhoz hozzon létre új projektet az eredeti játékból.

Válassza a `game/` almappát tartalmazó eredeti játék gyökérkönyvtárát, a ZIP-fájlt vagy az eredeti játék mentését. A meglévő projektcsomagokat a projektkönyvtárban importálhatja. Létrehozáskor a program szükség szerint kicsomagolja a `.rpa` fájlokat, a forráskód nélküli `.rpyc` fájloknál meghívja az unrpyc eszközt, majd a Ren'Py SDK-val fordítási sablonokat generál, és importálja azokat az SQLite adatbázisba. A Windows kiadás tartalmazza a visszafejtő összetevőket.

Ha a projekt háttérben zajló létrehozása vagy frissítése során a program meglévő fordítást talál, ismét megjelenik egy megerősítő ablak.

A projekt létrehozásakor és frissítésekor az alkalmazás mind a 41 célnyelv gyakori névváltozatait felismeri. Például mindkét jelölés, a `chinese` és az `schinese` is egyszerűsített kínait jelöl. Ha a „Meglévő fordítások találhatók” ablak egyetlen egyértelmű célnyelvi fordítást mutat, válasszon a **Meglévő fordítások importálása**, a **Fordítás törlése és újrafordítás** és a **Mégse** közül.

Több fordítás esetén nézze meg az előnézetet, jelölje be a kívánt fordításokat, majd kattintson a „Kijelölt fordítások importálása” gombra. Területi változat vagy ismeretlen azonosító esetén erősítse meg, hogy a fordítást az aktuális célnyelvhez kívánja használni. Ha nincs egyértelmű egyezés, válassza az „Importálás kihagyása” lehetőséget. Ha hiányoznak az eredeti szöveget tartalmazó megjegyzések, az alkalmazás a játék sablonjai alapján helyreállítja a párosítható párbeszédek fordítását.

Törölni csak egyértelműen azonosított célmappa esetén lehet. Csak a célnyelvi fordítás törlődik a játék másolatából, majd a sablonok újra létrejönnek. Az eredeti játék, a többi nyelv és a projekt kézi fordításai megmaradnak. Fizetős kérés nem indul automatikusan.

Az eredeti nyelv felismerésének javítása nem változtatja meg a fordítási célt. A verziófrissítés, a javítás és a projektcsomag importálása a projekt eredeti célnyelvét használja. A projektek közötti importálás csak azonos célnyelvű projektekre érvényes, az egyszerűsített és a hagyományos kínai nem importálható egymásba közvetlenül. Ha egy régi projektnél nem felismerhető a fordítási réteg, előbb készítsen mentést, majd a projekt nyelvi paneljén ellenőrizze a meglévő fordítások nyelvét. A megerősítés nem alakítja át a meglévő fordításokat.

### Játékmentések

A „Játékmentések” a feldolgozás előtti eredeti játékfájlokat őrzi. A „Projektcsomag exportálása” a fordítási projektet menti, az eredeti játék mentése nem kerül bele a projektcsomagba.
A létrehozásnál és a frissítésnél külön kapcsolható a mentés. A mentés tömörítetlen ZIP, körülbelül egy játéknyi helyet foglal, a ZIP feltöltéséhez ezenkívül ideiglenes kicsomagolási hely is kell.
Az alapértelmezett hely az adatmappán belüli `backups/originals`, de választható külső könyvtár is. A hely módosítása nem költözteti át a meglévő külső mentéseket.
Minden azonos archívumból csak egy példány marad meg. Ha a projekt létrehozása vagy a frissítés nem fejeződött be, a kész mentések a „Nincs összekapcsolva” részen találhatók.

- Régebbi projekteknél kattintson a „Projektmentés pótlása” gombra, válassza ki a projektet, és adja meg az azonos verziójú eredeti játék könyvtárát vagy ZIP-fájlját.
- A „Projekt javítása” először a kapcsolódó mentést választja, használat előtt ellenőrzi az SHA-256 lenyomatot, és lehetőség van a „Projekt létrehozása mentésből” műveletre is. A biztonsági mentés ellenőrzése és kibontása közben látható a feldolgozott és a teljes adatmennyiség.
- A projekt törlése megtartja az eredeti játék mentését. Alapértelmezés szerint a két legfrissebb korábbi verzió marad meg, a régebbiek „Tisztításra jogosult előzmény” jelölést kapnak. Tisztítás előtt ellenőrizze az összes kapcsolódó projektet, jelölje be a törölni kívánt elemeket, és erősítse meg a törlést. Az eredeti játék mentésének törlése a fordításokat nem törli.
- Ha a mentés ellenőrzése nem sikerül, adja meg újra az eredeti játékot. Ha a mentés forrása szimbolikus hivatkozást vagy könyvtár-összekapcsolást tartalmaz, őrizze meg az eredeti fájlokat, és kapcsolja ki ezt a mentést.

### Projektkezelés

A háttérfeladatok akkor is folytatódnak, ha visszatér a kezdőlapra vagy bezárja a projekt lapját. A projekt frissítése, átnevezése vagy törlése előtt mentse a módosításokat, és zárja be a projekt lapját.

| Gomb | Leírás |
|---|---|
| Megnyitás | Külön lapon nyitja meg a projektet, vagy átvált a már megnyitott lapjára |
| Átnevezés | A projektnév módosítása, a célnyelv nem változik |
| Verzió frissítése | Ha új játékverzió jelenik meg, a projekt helyben frissül (lásd a 12. fejezetet) |
| Projekt javítása | A szoftver frissítése után az eredeti játékból frissíti a régi projektet, a meglévő fordítási adatok megőrzésével |
| Exportálás | Projektcsomag exportálása (mentéshez és migrációhoz, másik gépen a „Projekt importálása” művelettel használható) |
| Törlés | Projektadatok törlése (az eredeti játékot nem érinti) |

## 4. Nevek és szereplők

![Nevek és szereplők](../screenshots/02-names.png)

A névfordítás és a karakterelemzés a párbeszédekből és a felület szövegeiből kinyert projektkifejezéseket is használja. Csak a beépített UI-szövegminták maradnak ki.

A nevek és a szereplőelemzés fokozatosan is kiegészíthető, nem kell mindenkivel végezni a fordítás megkezdéséhez. Érdemes először a főszereplők fordított nevét beállítani, hogy kevesebb legyen a néveltérés.

- **Szereplők feldolgozása kötegekben**　Jelölje be a feldolgozandó szereplőket, kattintson a felső „Kiválasztottak fordítása (fő)” gombra, majd válasszon a fordítás és elemzés, a csak névfordítás vagy a csak elemzés közül. A fejléc jelölőnégyzete csak ezt az oldalt váltja, a mellette lévő legördülő menüben választható a „Szűrt eredmények kijelölése”. A megjelenített név nélküli szereplők nem jelölhetők be. Lapozáskor a kijelölés megmarad, a keresés vagy a szűrés módosítása törli a kijelölést. A „Kijelölés megszüntetése” gombbal vagy az Esc billentyűvel visszaállítható a teljes menü. A kötegelt műveletek csak a hiányzó adatokat pótolják, a kitöltött fordított nevek, az eredeti név megtartása beállítások és a meglévő profilok megmaradnak.

- **Fordítás törlése**　Törli a kiválasztott szereplők fordított neveit, a kézzel megadott neveket is beleértve. Az eredeti név megtartása kapcsoló, az elemzés és a meglévő párbeszédfordítások változatlanok maradnak.
- **Elemzés törlése**　Törli a kiválasztott szereplők elemzési profilját. A fordított nevek és a meglévő párbeszédfordítások változatlanok maradnak.

A fordítás törlése előtt válassza ki az azonos nevű csoport összes tagját.

**Lehetséges megjegyzés**　Szűrje a mentett neveket a változók magyarázatainak ellenőrzéséhez. A megjelölt új neveket a program nem menti és nem fordítja újra automatikusan.

**Fordítás ellenőrzése**　A „Nevek és szereplők”, „UI-karakterláncok” és „Párbeszédek” oldalon csak a lefordított bejegyzéseket ellenőrzi a program. Az ellenőrzésre váró bejegyzések száma az „Áttekintés” oldalon látható. Javítsa és mentse a fordítást. A figyelmeztetéseket és tippeket figyelmen kívül hagyhatja, a hibákat nem. Az eredeti szöveg vagy a fordítás módosítása új ellenőrzést indít. Jelölje ki a bejegyzéseket, majd erősítse meg az „Újrafordítás AI-val” műveletet. Csak vázlat készül. A szolgáltatás díjköteles lehet. Exportálás előtt a program ismét ellenőrzi a biztonságot.

### Eredeti név megtartása

A kitöltött fordított nevek megmaradnak. A már összekapcsolt párbeszédek és karakterláncok a kapcsolóval együtt változnak. Régebbi projekteknél a „Névkapcsolatok ellenőrzése” lapon erősítheti meg a kapcsolatokat.

Az újonnan fordított párbeszédek és UI-karakterláncok összekapcsolódnak az egyértelműen felismerhető nevekkel. A fordított név módosítása vagy a kapcsoló átváltása után a már összekapcsolt szövegek is változnak. Ha egy helyen becenévre cseréli a nevet, ott megtarthatja a külön írásváltozatot. A már exportált játékot újra kell exportálni a változás megtekintéséhez.

A fordított név megegyezik az eredetivel → A régi „Eredeti név megtartása” beállítások átalakítása

Szűrés után csak az átalakítani kívánt szereplőket jelölje be, és zárja ki a megtartandó kézi egyező értékeket. Megerősítés után a rendszer törli ezeket az egyező értékeket, bekapcsolja az eredeti név megtartását, és összekapcsolja a projektben már meglévő fordításokat.

### Névkapcsolatok ellenőrzése

Az alkalmazás alapértelmezés szerint az azonos nevű szereplők keresése előtt kiszűri a kisbetűs közszavakat, például a `you` és a `woman` szót. A kis- és nagybetűket nem megkülönböztető írásrendszereknél az adott nyelv megszólításait és szóhatárait vizsgálja.

Alapértelmezés szerint a csak a fordításban szereplő általános megnevezés miatt nem kell ellenőrizni a sort. Az alkalmazás a mondat eleji névmásokat az utánuk következő szöveg alapján ismeri fel. Ha a megnevezés egy szereplő neve, jelölje tulajdonnévként.

A csak a fordításban szereplő egyes leírásokat, foglalkozásokat és médiacímkéket a program szereplőnként csoportosítja. Nézze meg a példákat, és erősítse meg az automatikus módot a soronkénti ellenőrzéshez. A függő sorok szereplő szerint szűrhetők. Egyértelmű fordítás esetén közszónál vagy a névelő kezdőbetűjének eltérésekor is kaphat összekapcsolási javaslatot. Megerősítés előtt ellenőrizze. A csak a fordításban szereplő ismert neveket a program narancssárgával emeli ki ellenőrzésre.

Az új névjelöltek keresésekor az alkalmazás kiszűri a gyakori viszonyszókat, a csupa nagybetűvel írt kiáltásokat és az általános címkéket. Német szövegben és a kis- és nagybetűket nem megkülönböztető írásrendszerekben nem a nagybetűkből következtet a nevekre. A „Szereplők és megszólítások” lapon a forrásnyelv alapján különíti el a foglalkozásneveket az egyéb megszólításoktól és az általános címkéktől. A névmásokat és a csoportokat jelölő szavakat nem sorolja a foglalkozásnevek közé.

Az áttekintőből közvetlenül eljuthat az elbírálást igénylő bejegyzésekhez. Ha több szereplő ugyanabból a változóból kapja a nevét, a „Szereplők és megszólítások” lapon adhatja meg, hogy a szövegben kinek a fordított nevét használja a rendszer, a szereplők továbbra is külön maradnak.

1. A **Közvetlenül összekapcsolható** részen válasszon ki egy mondatot a bal oldalon, a jobb oldalon vetheti össze az eredeti szöveget, a jelenlegi fordítást és a kapcsolat előnézetét. Egy mondat megerősítése után automatikusan a következőre ugrik.
2. Az **Elbírálást igényel** részen látható az ok és a környező szöveg. Ha a név valóban egy szereplőre utal, kattintson a **Kézi összekapcsolás** gombra, válasszon szereplőt, és írja be a mondatban ténylegesen szereplő nevet. Csak akkor kell kiválasztani, hogy hányadik előfordulásról van szó, ha ugyanaz a részlet többször szerepel. A mentés a mondat összes kapcsolatát lecseréli. A közönséges szavaknál vagy a nem összekapcsolni kívánt beceneveknél kattintson az **Ennek a sornak a mellőzése** gombra.
3. A **Mellőzés javasolt** részen azok a bejegyzések láthatók, amelyeket az AI nagy megbízhatósággal közönséges szónak, névmásnak vagy kihagyásnak ítélt. Bejelölés után kattinthat a **Kiválasztottak mellőzése** gombra. Az **Ütközések vannak** részen a feltételezett félrefordítások és az érvénytelen kapcsolatok láthatók, ezeket ellenőrizni kell a döntés előtt.
4. Az **Egyéb nyomok** az ismert szereplőre nem illő szövegeket tartalmazza. A **Feldolgozva** részen ellenőrizheti az összekapcsolt és a mellőzött mondatokat, a feloldás és mellőzés visszaállítja a mentett fordítást.

A „Feldolgozva” részen több oldalon át bejelölve kattintson a „Kiválasztottak visszavonása” gombra, ez feloldja a kapcsolatot és visszaállítja a mentett fordítást, a szereplőlista fordított neveit nem módosítja.

A **Feldolgozva** részen szűrjön a **Mellőzve** értékre, jelöljön ki mondatokat, majd kattintson a **Mellőzés visszavonása** gombra. Ha az eredeti kapcsolat még érvényes és a szöveg nem változott, az eredeti kapcsolat helyreáll. Ha egy régebbi verzió nem mentette a kapcsolatokat, a szereplő érvénytelen lett, vagy a szöveg módosult, a rendszer megtartja a jelenlegi szöveget, és újraegyezteti a neveket.

A sor eleji jelölés több oldalon át megmarad. A fejléc jelölőnégyzete csak ezt az oldalt váltja, a mellette lévő „Szűrt eredmények kijelölése” az összes oldalra kiterjed. Az AI-ellenőrzés indítása előtt ellenőrizze a beküldendő mennyiséget, a meglévő eredmények kezelési módját és a speciális beállításokban megadott tokenkeretet. A névellenőrzés csak javaslatokat is készíthet, de automatikusan is alkalmazhatja a feltételeknek megfelelő eredményeket. A köteg visszavonása megtartja a későbbi módosításokat.

- Csak javaslatok készítése
- Kiegyensúlyozott (ajánlott) · A magas megbízhatóságú eredmények automatikusan alkalmazásra kerülnek, a többi javaslat marad, vagy kézi megerősítésre vár.
- Automatikus alkalmazás · A biztonsági megkötéseken belül a rendszer lehetőség szerint mindent automatikusan alkalmaz, a kötegek továbbra is visszavonhatók.

Hiba vagy megszakítás után először a Feladatközpontban ellenőrizze az eredeti feladatot. Újrapróbáláskor csak az eredeti hatókör befejezetlen bejegyzései pótlódnak. Ha a hatókör nem erősíthető meg, térjen vissza az eredeti oldalra, és válasszon újra. A már elküldött kérések továbbra is számlázva lehetnek.

## 5. UI-karakterláncok

![UI-karakterláncok](../screenshots/03-strings.png)

Fordítás indítása → Összes lefordítatlan fordítása / A szűrt eredmények fordítása / Ennek az oldalnak a fordítása

- A táblázatban **kattintson a fordításra a többsoros szerkesztő megnyitásához**, az eredeti szöveg is látható. Az Enter új sort szúr be, a Mentés gomb vagy a Ctrl/⌘+Enter ment. Mentési hiba esetén a piszkozat megmarad, a Mégse elveti ezt a szerkesztést.
- **Kiválasztott bejegyzések fordítása és törlése**　A sor eleji jelölés több oldalon át megmarad. A fejléc jelölőnégyzete csak ezt az oldalt váltja, a mellette lévő „Szűrt eredmények kijelölése” az összes oldalra kiterjed. Kattintson a „Kiválasztottak fordítása” gombra, és erősítse meg, hogy csak a kiválasztott bejegyzések lefordítatlan tételei kerüljenek lefordításra, a meglévő fordítások megmaradnak. Az újrafordításhoz előbb ellenőrizze a kijelölést, majd kattintson a „Kiválasztott fordítások törlése” gombra, és erősítse meg.
- **Fordítások keresése és cseréje**: a jelenlegi szűrési tartomány összes oldalán szó szerint, a kis- és nagybetűket megkülönböztetve cseréli a fordításokat. Először tekintse meg a találatok számát, az előfordulások számát és az első 30 bejegyzés előtte-utána összevetését, majd erősítse meg az alkalmazást. Az eredeti szöveg nem változik. Ha az előnézet után bármelyik érintett fordítás megváltozik, új előnézet szükséges. A cserék a fordításban lévő változókra és címkékre is illeszkedhetnek, ezért figyelmesen ellenőrizze az előnézetet.
- A sor „AI-fordítás” gombjával az adott bejegyzés újrafordítható, a „Kontextus” gombbal megnézhető, hol szerepel a forráskódban.

### Beágyazott szövegek ellenőrzése

A projekt létrehozásakor a feladat jelzi a beágyazott szövegek keresésének és a nevek párosításának előrehaladását. A feladat csak a két helyi, modellhívás nélküli lépés után fejeződik be. A verzió frissítése után a háttér automatikusan, helyi szabályokkal átvizsgálja a beágyazott szövegeket, modell hívása nélkül. A folyamatot az áttekintő oldalon követheti, vagy a karakterláncok oldalon nyithatja meg a **Beágyazott szövegek ellenőrzése** lapot. Régebbi projekteknél és kézzel módosított forráskód esetén kattintson az **Újravizsgálat** gombra.

1. Válasszon szöveget a bal oldalon, és a jobb oldalon automatikusan megjelenik a döntés indoklása, a forráskód környezete és az alkalmazás módja. Szűrhet szöveg, fájl és típus szerint.
2. A **Kinyerésre javasolt** elemek a szűrt eredményekből több oldalon át is hozzáadhatók. Az **Elbírálást igényel** részen kézzel is feldolgozhatja a bejegyzéseket, vagy igény szerint AI-előzetes ellenőrzést kérhet. A csak erőforrás- vagy logikai célra használt és kihagyásra ítélt szöveg a **Kihagyásra javasolt** részbe kerül. A **Kockázatok vannak** részen megjelenítési és logikai célok is előfordulhatnak, ezért ellenőrizze a forráskódot. Bejelölés után több oldalon át is kihagyhatók vagy felvehetők az alkalmazandók közé, a kockázatos elemek felvételekor külön figyelmeztetés jelenik meg.
3. A **Hozzáadás az alkalmazandókhoz** és a **Kihagyás** automatikusan mentődik. Az **Alkalmazásra várók** részen ellenőrizze a listát, vagy vegye ki a jelölteket. A **Kinyerés alkalmazása** gomb az összes alkalmazásra váró elemet feldolgozza, a szűrés nem korlátozza. Sikeres feladat után új bejegyzések jelennek meg a karakterláncok oldalon.
4. A **Feldolgozva** részen szűrhet a kinyert és a kihagyott elemekre, bejelölés után kattintson a **Kiválasztottak visszavonása** gombra, a vegyes kijelölés és a több oldalon át végzett műveletek is támogatottak. A kinyerés visszavonása újraépíti a fordítási táblázatot, a meglévő karakterláncok és fordítások megmaradnak. Ugyanaz a szöveg más helyeken továbbra is érvényesülhet.

A fordítási táblázat egyezése a szkriptet változatlanul hagyja. A forráskód fordítási jelölései és a dinamikus szövegsablonok csak az exportált másolatban íródnak át. Az AI-ellenőrzés elküldheti a jelölteket és a kapcsolódó forráskódot, a hatókört használat előtt megerősíti.

## 6. Párbeszédek

![Párbeszédek](../screenshots/04-dialogue.png)

A „Fordítás indítása” menüben válasszon az aktuális oldal, a szűrt eredmények, az összes lefordítatlan bejegyzés vagy egy megadott szereplő közül. Bejelölés után a „Kiválasztottak fordítása” gomb csak a kiválasztott lefordítatlan bejegyzéseket pótolja. A fordításra kattintva kézzel szerkeszthet, a Ctrl/⌘+Enter ment.

A nevek és a szereplőelemzés fokozatosan is kiegészíthető, nem kell mindenkivel végezni a fordítás megkezdéséhez. Érdemes először a főszereplők fordított nevét beállítani, hogy kevesebb legyen a néveltérés.

### Fordítási mód

- Mély · teljes hatás: szereplőjellemzők + kifejezések kinyerése + stílusútmutató + kontextus (a minőség az első)
- Könnyű · szójegyzék + névjegyzék + csak fordítási javaslatok
- Csak kötegelt · csak a jelenlegi köteget dolgozza fel, további hivatkozások beszúrása nélkül.

### Stílusútmutató

A „Több” menüben nyissa meg a stílusútmutatót, írja le kézzel a követelményeket, vagy hagyja, hogy az AI a párbeszédek mintájából generálja. Mentés után a „Finomhangolás” részen kapcsolja be a stílusútmutatót, hogy a kérésekkel együtt elküldésre kerüljön.

### Finomhangolás

- **Hivatkozási sorok száma** 0 és 200 között állítható. A 0 értéknél nem küld hivatkozási sorokat. Az egyedi sor fordítása előtte és utána legfeljebb a megadott számú sort vesz figyelembe, a köteg csak a köteg eleje előtti szöveget használja. Ha nincs elég hely, kevesebb sor kerül be.
- **Sorok száma kötegenként** a kontextusablak, a kimeneti korlát és a tényleges szöveghossz szerint automatikusan módosul.
- **Kontextus**: megtekintheti a sorhoz tartozó szkriptcímkét és a környező szöveget, ami segít a hangnem megítélésében.

A „Leállítás az aktuális köteg után” lehetőség megvárja a már elküldött kérések visszatérését és mentését, új köteget és újrapróbálást nem indít. Az azonnali megszakítás bontja a kérést, a szolgáltató így is számlázhat.

Hiba vagy megszakítás után először a Feladatközpontban ellenőrizze az eredeti feladatot. Újrapróbáláskor csak az eredeti hatókör befejezetlen bejegyzései pótlódnak. Ha a hatókör nem erősíthető meg, térjen vissza az eredeti oldalra, és válasszon újra. A már elküldött kérések továbbra is számlázva lehetnek.

Párbeszédek vagy felületszövegek kötegelt fordításakor a válaszfolyam megszakadása után az alkalmazás automatikusan újrapróbálkozik. Kérésenként összesen legfeljebb 3 próbálkozás lehetséges, amelyekért többször is felszámíthatnak díjat. Ha a válasz elejére vagy folytatására várva lejár az időkorlát, a feladat leáll.

## 7. Szójegyzék

![Szójegyzék](../screenshots/05-glossary.png)

A szójegyzék bekapcsolása után az érintett kifejezések hivatkozásként szolgálnak a későbbi fordításokhoz. A kifejezések módosítása nem írja át a meglévő fordításokat.

- **Hozzáadás**　Eredeti szöveg (kötelező) · Fordítás · Szövegforrás (Párbeszédek / UI-karakterláncok / Nincs megadva)
- **Bevitel módja**　AI / Kézi / Importálás / Névellenőrzés
- **Keresés**: közelítő keresés az eredeti szövegben vagy a fordításban; az „Eredeti szöveg”, „Fordítás”, „Bevitel módja” és „Létrehozva” oszlopfejlécre kattintva rendezhet
- **Kattintson a fordításra a szerkesztéshez**: ha az AI pontatlanul fordított egy kifejezést, kattintson rá, és javítsa ki, a módosítás a későbbi fordításokban azonnal érvényesül
- **Törlés**: második megerősítés szükséges

A sor eleji jelölés több oldalon át megmarad. A fejléc jelölőnégyzete csak ezt az oldalt váltja, a mellette lévő „Szűrt eredmények kijelölése” az összes oldalra kiterjed.

- **Kiválasztott fordítások törlése**　Csak a kijelölt fordítások törlődnek. Az eredeti szöveg, a szövegforrás és a bevitel módja megmarad.
- **Kiválasztott bejegyzések törlése**　Véglegesen törli a kiválasztott bejegyzéseket és a fordításukat, ez a művelet nem vonható vissza.

## 8. Exportálás / importálás

A Párbeszédfordítás, a Karakterlánc-fordítás, a Névfordítás és a Szójegyzék oldal eszközsorában egyaránt megtalálható az **Exportálás** és az **Importálás** gomb; a párbeszéd, a karakterlánc és a név oldalon ezenkívül elérhető az **Importálás másik projektből** művelet is (lásd alább).

**Exportálás**: jelölje be az exportálandó tartalmat (a négy kategória tetszőlegesen kombinálható, az aktuális oldal típusa előre be van jelölve), a formátumot és az exportoszlopokat. A fájlok az `exports/<projektnév>/` mappába kerülnek, a párbeszédablakban közvetlenül letölthetők, vagy megnyitható a mappájuk:

- **Excel (.xlsx)**: kategóriánként egy munkalap, vastag fejléc és rögzített első sor
- **Word (.docx)**: kategóriánként egy szakasz és egy táblázat
- **Fordítási Word (.docx)**: csak az eredeti szöveget tartalmazza, soronként egy bejegyzést, semmi mást. Küldje el a fordítónak, majd importálja vissza a lefordított fájlt (lásd alább az importálást)
- **Szöveg (.txt)**: szakaszokra osztott egyszerű szöveg, a Windows Jegyzettömbben közvetlenül megnyitható
- **JSON (.json)**: strukturált adat, amely más programokkal feldolgozható vagy visszaimportálható

A párbeszéd és a karakterlánc oldalon választhatja a „Csak a jelenlegi szűrés eredménye” lehetőséget, és a jelenlegi szűrésnek, szereplőnek és keresési feltételnek megfelelő bejegyzéseket exportálhatja.

**Importálás**: a fájl kiválasztása után a rendszer közvetlenül visszaírja a fordításokat, és jelzi a visszaírt bejegyzések számát kategóriánként (a nem egyező bejegyzések számát is):

- **JSON** (az eszköz által exportált formátum): a bejegyzések az eredeti szöveg alapján párosulnak, a sorrend nem számít. Az azonos eredeti szövegű bejegyzések mindegyike frissül, az adatbázisban nem szereplő kifejezések automatikusan felvételre kerülnek
- **Fordítási Word**: a fordító az eredeti sorokat lecseréli a fordításra, majd visszaimportálja, a sorok sorrendben párosulnak az adatbázis bejegyzéseihez. **Az importálandó tartalom típusának és hatókörének pontosan meg kell egyeznie az exportáláskorival**, a sorszámok eltérése hibát okoz. Az eredetivel azonos sorokat a rendszer lefordítatlanként kihagyja. ⚠️ A rossz típus vagy hatókör a fordítások elcsúszását okozhatja, importálás előtt erősítse meg.

**Importálás másik projektből** (párbeszéd, karakterlánc és név oldal): az azonos sorozatba tartozó és az újrakiadott játékokban gyakran hosszú, ismétlődő szövegrészek vannak, így közvetlenül újrafelhasználhatja egy másik projekt lefordított szövegeit. A folyamat három lépésből áll: forrásprojekt és tartalomtípus kiválasztása → csoportok előnézete → importálás megerősítése:

- **Közvetlenül importálható**: a jelenlegi projekt még le nem fordított bejegyzései, alapértelmezés szerint bejelölve
- **Ütközés**: a két fordítás eltér, hasonlítsa össze bejegyzésenként (eredeti szöveg / jelenlegi fordítás / forrásprojekt fordítása), és válassza a „Forrás használata” vagy a „Jelenlegi megtartása” lehetőséget, kötegelt gombok is vannak
- **Feltételezett egyezés**: az eredeti szöveg hasonló, de jelentősen eltér (a változóneveken és jelöléseken túl), a rendszer megjeleníti a hasonlóságot, **minden esetben kézi megerősítés szükséges**, alapértelmezés szerint nem importálja
- Az azonos fordítású bejegyzések automatikusan kimaradnak. Az importálás két lépésből áll: az előnézet után, ha a projekt adatai megváltoztak, új előnézet szükséges a megerősítéshez

## 9. Történetelágazások térképe

![Történetelágazások térképe](../screenshots/09-story-graph.png)

> ⚠️ **A kísérleti funkció nincs teljes körűen ellenőrizve, a pontosság nem garantálható**: a történettérkép statikus szkriptelemzésből és AI-összefoglalókból készül, az összetett játékok dinamikus ugrásait (eseményzacskók, procedurális navigáció stb.) csak statikus elemzéssel lehet helyreállítani, **az eredmények eltérhetnek a játék tényleges történetétől** (kimaradt ágak, rosszul párosított jelenetek, félreismert befejezések stb.). Ez az oldal csak hivatkozásként szolgál a fordításhoz, ne tekintse a történet tényszerű forrásának.

Az alkalmazás a játékszkripteket futtatás nélkül elemzi, és a történetet jelenetenként rendezi térképbe: minden jelenet egy kártya (AI által készített összefoglaló cím, jelenet-bélyegkép, a jelenlévő szereplők, a fordítási folyamat színjelzése: zöld = kész / sárga = részleges / szürke = lefordítatlan), a kártyák közötti vonalak a történetbeli ugrások.

- **Történettérkép készítése**: statikus elemzés, jelenetenkénti AI-összefoglaló és bélyegkép-összeállítás, az első felépítés hosszabb ideig tart. Az **Újraépítés** teljes újraépítés (az AI mindent újraelemez), a **Növekményes frissítés** csak az új tartalmat pótolja, az AI-t nem futtatja újra
- **Szintenkénti kinyitás**: kattintson a kártya jobb oldalán lévő `+` jelre a következő ágak kinyitásához. **Keresés** a címek, összefoglalók vagy címkék között, találat esetén a rendszer automatikusan kinyitja a legrövidebb útvonalat. Az **Ugrás a befejezésre** legördülő listából választva a grafikon automatikusan ráközelít, és kinyitja az útvonalat
- **Szűrés fájl szerint** (csak szűrés). A **Feloldatlan ugrások** kapcsoló szabályozza, hogy megjelenjenek-e a statikus elemzéssel nem eldönthető dinamikus ugrások
- **Bélyegkép cseréje**: minden jelenethez több jelölt képkocka tartozik, a kártyán kézzel választható

**Motoros renderelés (kísérleti)**: az oldal tetején lévő kapcsoló (a szereplőkapcsolat-térkép oldallal közös, az egyik helyen módosítva mindkettőre érvényes).

> ⚠️ **A motoros renderelés futtatja a játék kódját**, csak megbízható játéknál kapcsolja be. Az erősen testreszabott indítású játékoknál a renderelés meghiúsulhat, vagy a kép hiányos lehet. Hiba esetén a rendszer **egyértelmű hibát jelez** (nincs csendes visszaesés). A kapcsoló kikapcsolásával visszatér a Pillow-összeállításhoz, a többi funkció nem változik.

## 10. Szereplőkapcsolat-térkép

![Szereplőkapcsolat-térkép](../screenshots/10-relations.png)

> ⚠️ **A kísérleti funkció nincs teljes körűen ellenőrizve, a pontosság nem garantálható**: a kapcsolatokat az AI a párbeszédekből következteti ki, **eltérhetnek a játék tényleges szereplőkapcsolataitól** (kimaradt esetek, téves találatok, elfogultság stb.), csak tájékoztató jellegűek.

- **Kapcsolattérkép generálása AI-val**: az AI átolvassa a párbeszédeket, és kikövetkezteti a szereplők közötti kapcsolatokat, a színek a jelmagyarázat kategóriáinak felelnek meg. Támogatja a **frakció** szerinti szűrést és a **közös megjelenések** kapcsolóját
- Az **AI újragenerálása** lecseréli a legutóbbi automatikus eredményt, **a kézzel hozzáadott kapcsolatok megmaradnak**
- A **Kapcsolat hozzáadása** kézi kiegészítés. A szereplő portréjára kattintva megnyílik a szereplőkártya (karakterkép, sorok száma, kapcsolatok listája), a portré bélyegképe kézzel cserélhető a jelöltek közül
- A **Motoros renderelés (kísérleti)** kapcsoló a történettérkép oldallal közös: bekapcsolás után a karakterképeket a motor homokozója rendereli. Csak megbízható játéknál kapcsolja be, hiba esetén kapcsolja ki.

## 11. Játék exportálása

Ha felismerhető az üres mezőhöz tartozó alapértelmezett név, csak ez jelenik meg lefordítva. A játékos által beírt nevek változatlanok maradnak. Fordítsa le az alapértelmezett nevet, majd exportálja újra a játékot. A választást nem rögzítő régi mentésekben az alapértelmezettel azonos beírt név is lefordítva jelenhet meg.

- **Eredeti szerkezetű ZIP**　Sikeres exportáláskor felülírja az azonos nevű fájlt.
- **Csomagok platformonként**　Válasszon legalább egy platformot (PC / macOS / Android). A csomagok kötegenként és platformonként megmaradnak.
- **Exportálás előtti ellenőrzés → Exportálási előnézet**　Az automatikus javítás módosíthatja a fordításokat, és modellhasználati díjjal járhat.

Android-exportáláskor a letöltés beleszámít a teljes folyamatba. Az átvitt adatmennyiség a folyamatjelző felett látható. Ha a teljes méret ismeretlen, csak a mért letöltött adatmennyiség látható, százalék nélkül. Másoláskor, csomagoláskor és az APK erőforrásainak ellenőrzésekor ugyanazon sáv felett látható a feldolgozott adatmennyiség. Aláíráskor és az aláírás ellenőrzésekor az eltelt idő jelenik meg másodpercben.

Csomagold ki a teljes Android ZIP-et, majd telepítsd az APK-t a README.txt alapján. Első indításkor válaszd ki a mappát vagy egyszerre az összes .rtdata fájlt. A telepítési útmutató és az alkalmazásban a részek kiválasztására vonatkozó üzenetek a projekt célnyelvén jelennek meg. A rendszer fájlválasztója az eszköz nyelvét használja.

![Játék exportálása](../screenshots/06-export.png)

**Névkonfliktusok feloldása** · Bejelölve → Újrafordítás AI-val → Megerősítés → Mentés

Csak vázlat készül. Díjat számíthatnak fel.

Javítsa ki egyenként a megrongálódott változókat vagy címkéket, különben ezek a bejegyzések exportáláskor az eredeti szöveget tartják meg. Ha a fordítás ütközik az azonos nevű kifejezéssel vagy szereplővel, a bejegyzés fordítása az irányadó.

Fordítás ellenőrzése → Nevek / Karakterláncok / Párbeszédek → Fordítás felülvizsgálata → Mentés

Eredeti: `%dHP` · Hiba `HP` · Fordítás felülvizsgálata `%d HP`

### Nyelvváltás módja

- **Alapértelmezett célnyelv** esetén a játék az első indításkor a kiválasztott nyelven indul, gomb hozzáadása nélkül.
- **Lebegő gomb**: a főmenü és a beállítási képernyő bal felső sarkában megjelenik egy húzható gomb az eredeti és a célnyelvhez, a játék saját felületét nem módosítja, a húzás utáni helyzet megmarad
- **Beágyazott gomb**: a gomb beszúrása a játék saját beállítási képernyőjébe. Ha a játékban nem található beszúrásra alkalmas hely, ez a beállítás nem választható
- Ha a játéknak beépített nyelvváltó gombja van, az alapértelmezett célnyelv és a lebegő gomb nem választható. Ellenőrizze, hogy az eredeti menüben a játékos kiválaszthatja-e az új fordítást.

macOS-alapú játékokból létrehozott projekteknél bejelölhető a **macOS alkalmazáshéj mellékelése** (alapértelmezés szerint bejelölve): az exportált csomag kicsomagolása után duplán kattintva futtatható `.app`. Ha nincs bejelölve, a csomag csak a játékprojektet tartalmazza, ahogy a PC-verziónál.

### Exportálás indítása

1. A párbeszéd- és karakterlánc-fordítások kitöltése
2. A szereplőnevek beírása a `translate python` felülírási blokkba
3. A „Betűtípus-beállítások” szerint betűtípus-leképezések hozzáadása a fordításhoz
4. A kiválasztott nyelvváltási mód szerinti váltási pont hozzáadása

Exportáláskor a rendszer ellenőrzi a fordítási hibákat. Az automatikus javítás meghívhatja a modellt, átírhatja a fordítást, vagy kihagyhatja a problémás beágyazott szöveget. Ha továbbra is hiba marad, a feladatnapló alapján ellenőrizze a megfelelő szkriptet.

A visszafejtés során keletkezett `.rpy` fájlok automatikusan eltávolításra kerülnek, az exportált csomag a játék saját szkriptbájtkódjával fut. A fordítási fájlokat a játékmotor az első indításkor fordítja le. A régebbi alkalmazásverzióval létrehozott projektekben nincs ilyen mentés, az exportált csomag az SDK-val újrafordított bájtkódot tartalmazza, amire az exportoldal és a feladatnapló figyelmeztet.

**Eredeti szerkezetű ZIP**　A kész zip az `exports/<projektnév>/<projektnév>-translated.zip` helyen található, kicsomagolás után közvetlenül futtatható. Az oldalon az „Exportmappa megnyitása” gombbal közvetlenül odajuthat.

Először tekintse meg a célnyelv mintáit és a hiányzó karakterekre vonatkozó figyelmeztetést. Az előnézet csak részleges karakterellenőrzésre alkalmas, exportálás után a játékban is ellenőrizze a sortöréseket, a jobbról balra írást, az összekapcsolt írást, a menük levágását és a visszaváltást az eredeti verzióra.

## 12. Verzió frissítése / Projekt javítása

### Verzió frissítése

Mentse a módosításokat, zárja be a projekt lapját, majd keresse meg a projektet a kezdőlap projektkönyvtárában.

Válassza az új játékverziót (könyvtárat vagy zipet). A meglévő fordítások, nevek, kifejezések és a stílusútmutató megmaradnak. A lefordított szövegek az eredeti alapján automatikusan öröklődnek, csak az új vagy módosult szövegeket kell lefordítani. Frissítés előtt automatikus mentés készül, amely visszaállítható.

A frissítéshez ugyanannak a játéknak más platformra készült változata is használható. Megosztás előtt ellenőrizze a projektcsomagot, mert megőrzi az eltávolított szövegeket és fordításaikat. A fordítás csak akkor áll vissza automatikusan, ha az eredeti szöveg ugyanabba a szkriptegységbe és nyelvi rétegbe tér vissza, és pontosan egy egyezés van.

Projektkezelés → Frissítési jelentés

### Frissítés és visszaállás korábbi verzióra

A szoftver frissítése előtt exportáljon projektcsomagot, lépjen ki a háttérszolgáltatásból, majd másolja át a teljes adatmappát. Készítsen külső játékmentést is. Visszaálláskor a frissítés előtti másolatot nyissa meg a régi programmal, az új verzióval készült fordításokat pedig tartsa meg külön.

Telepítéskor kézzel választható a nyelv, az első alkalommal alapértelmezés szerint a Windows megjelenítési nyelvét követi, egyezés hiányában az angol nyelvet használja. A frissítés alapértelmezés szerint megtartja a legutóbbi választást, az eltávolítás a telepítéskori nyelvet használja. A Windows eltávolítás alapértelmezés szerint megtartja az adatokat. Interaktív eltávolításkor megerősíthető a megjelenített könyvtárban lévő alkalmazásadatok (a projekteket és a helyi mentéseket is beleértve) törlése. A csendes eltávolítás mindig megtartja az adatokat.

**Windows · v0.1.0–v0.5.16**　A Windows eltávolítóprogram törli a teljes telepítési könyvtárat. Az adatokat és a mentéseket ezen a könyvtáron kívül tárolja.

Frissítés után először az „Útvonalak” lapon ellenőrizze a tényleges adatmappát, majd a fordításokat, a szereplők számát és a modell kapacitását. Ha a szereplők eltűntek, vagy a fordítási réteg azonosítója csak kis- és nagybetűben tér el, előbb tartsa meg a régi adatbázist és a frissítés utáni másolatot, és szüneteltesse a kötegelt írást.

Régi projekt első megnyitásakor először ellenőrizze a célnyelvet és az írási réteget. A nyelv megerősítése nem alakítja át a fordításokat. Először tekintse meg az érintett bejegyzéseket, majd döntse el, hogy migrál, archivál vagy visszaállít.

### Projekt javítása

Az adatbázis szerkezete a projekt megnyitásakor automatikusan migrálódik, nincs szükség az eredeti játékra. A szokásos alkalmazásfrissítések nem igényelnek projektjavítást. A v0.5.12 előtt létrehozott vagy verzió nélküli projektek a régi erőforrás-elrendezést használhatják, az áttekintő oldal próbafuttatást javasol. Ha nem találja az eredeti játékot, folytathatja a fordítást: először exportáljon projektcsomagot mentésként, majd exportálja a játékot teszthez. A fordításból nem állítható helyre a régi projektekben nem mentett eredeti bájtkód és erőforráscsomag-elrendezés. Ha az exportált játék rendellenesen működik, lehetőség szerint használja a kapcsolódó mentést, vagy keresse elő az azonos verziójú eredeti játékot, és csak utána javítson.

Bármikor rákattinthat a projektkezelő oldalon az adott projekt „Projekt javítása” gombjára, vagy az áttekintő „Projektműveletek” részén közvetlenül a „Projekt javítása” gombra. Válassza az **eredeti játék könyvtárát vagy zipjét**, a játék verziója változatlan maradhat. Ne használja az ezzel az eszközzel exportált játékot. A meglévő fordítások, nevek, kifejezések és a stílusútmutató megmaradnak, nem kell új projektet létrehozni vagy mindent újrafordítani. A javítás és a verziófrissítés közös mentési, öröklési és hibavisszaállítási mechanizmust használ.

## 13. Promptbeállítások

A felület nyelve dönti el, melyik promptkészletet használja a rendszer. A munkafelületen előnézheti más nyelvek sablonjait, piszkozatba másolhatja, importálhat és exportálhat egyedi sablonokat, valamint nyelvenként megnézheti az előzményeket. Mentés előtt ellenőrizze a szerkesztési nyelvet és a projekt hatókörét. A célnyelvi szabályokat az egyes felületi nyelvek közösen használják. A nyelvváltás nem fordítja le és nem törli automatikusan a meglévő egyéni sablonokat.

A `[[target_language]]` helyére a projekt célnyelve kerül, a `[[target_language_rules]]` helyére az adott nyelv saját szabályai. A „Nyelvi szabályok” kategóriában kereshet, szerkeszthet, összehasonlíthat vagy visszaállíthat egy nyelvi szabályt. Az offline előnézeti nyelv váltása csak a mintákat érinti, a projektet nem módosítja.

Ha először használ olyan régi egyéni sablont, amelyből hiányoznak a célváltozók, a program előbb szünetel, és kilistázza a hiányzó elemeket. Szerkesztheti, csak erre a projektre válthat beépített sablonmásolatra, megerősítheti a további használatot, vagy elvetheti. További használat esetén a régi szöveg változatlan marad, a hiányzó változók nem kerülnek be automatikusan. A választás mentése után indítsa újra a műveletet. A sablon tartalmának vagy forrásának változása után ismételt megerősítésre lehet szükség.

Az ütemezett feladat a feladathoz tartozó projektből olvassa a szabályokat. Meg nem erősített sablon esetén ezúttal nem küld modellkérést. Nézze meg a Feladatközpont legutóbbi állapotát, nyissa meg az adott projektet, indítsa el kézzel ugyanazt a műveletet, és ellenőrizze a sablont.

- A **feladatsablonok** közvetlenül szerkeszthetők. Először a rögzített utasításokat és a kimeneti formátumot írja meg, a hivatkozási anyagokat és az eredeti szöveget hagyja a végére.
- A **protokollsablonok** szerkesztéséhez előbb kattintson a „Speciális szerkesztés feloldása” gombra. Hiányzó kötelező változó vagy rögzített jelölés esetén kövesse az útmutatást, javítsa ki, majd mentsen.
- A **csak olvasható szabályok** tartalmazzák a kötegelt fordítási eszközöket, a precíz ellenőrzési eszközöket, a névjelölés-védelmet és a kapcsolatvizsgálatot. Ezek nem importálhatók felülírással, és az alapértelmezett visszaállítása sem érinti őket.

Kattintson a „Kérés előnézete” gombra a szintetikus minta üzeneteinek és eszközeinek megtekintéséhez. Az előnézet helyben készül, játékszöveg és modellkérés nélkül. A bemeneti méret és a közös előtag két mintából becsült, a valós gyorsítótár-találatokat és díjakat a használati statisztika és a szolgáltató számlája alapján ellenőrizze. A folytató kérdéseknél a közbenső modellválaszok kimaradnak.

Mentés előtt összehasonlíthatja a beépített, a globális vagy a projekt szövegével. Az exportált JSON a jelenlegi piszkozatot tartalmazza, ügyeljen az egyéni tartalmakra. Az importálás ellenőrzi a sablon azonosítóját és verzióját. Az importálás és az előzmények visszaállítása csak a szerkesztőmező tartalmát cseréli, a „Mentés” gombbal lép életbe. Minden sablonból a globális és a jelenlegi projekt szinten is megőrződik a legutóbbi 10 felülírt vagy törölt egyéni verzió, az előzmények a helyi gépen tárolódnak. Ha egy másik ablak módosított, vagy projektet váltott, előbb exportálja a piszkozatot, majd frissítsen.

- **Globális (minden projekt)**: minden projektre érvényes
- **Ez a projekt**: csak a jelenlegi projektre érvényes, és elsőbbséget élvez a globálissal szemben (a felülírás nélküli bejegyzések továbbra is a globális beállítást használják)

### Rögzített jelölések

A protokoll módosítása befolyásolhatja az elemzést és a gyorsítótárat. Mentés előtt tartsa meg a kötelező változókat és a rögzített jelöléseket.

- `[[x]]` **közvetlen beszúrás**: az x értékét változatlanul szúrja be. Ha üres, hagyja üresen, a körülötte lévő szöveget küldje a szokásos módon.
- `[[?x]]` választható bekezdést jelent. Ha az érték üres, az egész bekezdés egy üres sorral együtt eltűnik.
- `#` megjegyzéssor: az AI-nak küldés előtt automatikusan kivevődik

Sortöréshez használja a sablon szokásos sortörését, a címkék nem befolyásolják a tördelést. A lenti helyőrzőgombokkal a kurzorpozícióba szúrhatja a címkét. A helyőrző törlésével a hozzá tartozó tartalom nem kerül beszúrásra, figyeljen a piszkozat ellenőrzési üzeneteire.

## 14. Alkalmazásnaplók

Kezdőlap → Beállítások → Alkalmazásnaplók

Az „Alkalmazásnaplók” lapon kereshet a megőrzési időszakon belüli naplók között, és szűrhet szint és modul szerint. Kattintson egy eseményre az idővonalon vagy a listában a részletek megtekintéséhez. Az automatikus frissítéshez kapcsolja be a „Legújabb naplók követése” lehetőséget.

Az alkalmazásnaplók naponta mentődnek ezen a gépen. Alapértelmezés szerint 30 napig maradnak meg, ez a naplóbeállításokban módosítható.

Az időszak lerövidítése véglegesen törli a lejárt alkalmazásnaplókat, és nem vonható vissza.

A „Naplóbeállítások” lapon megtekintheti a naplómappát, exportálhatja a szórt diagnosztikai csomagot, vagy ideiglenesen bekapcsolhatja a részletes naplózást. A szolgáltatás újraindításakor a részletes naplózás automatikusan kikapcsol. Ez a kapcsoló nem érinti a modellhívási rekordokat.

Az alkalmazásnapló és a kérésnapló idővonala is támogatja a görgetéssel nagyítást, a húzással mozgatást és a Shift nyomva tartásával görgetést. A nyílbillentyűkkel válasszon eseményt, a „Megkeresés” gombbal térjen vissza a kiválasztott elemhez.
## 15. Ütemezett feladatok

Lehetővé teszi a feladatok automatikus futtatását a megadott időpontban. Tipikus felhasználás a kötegelt fordítás a modellszolgáltatás olcsóbb időszakában: állítsa be lefekvés előtt, és másnap nézze meg az eredményt. Hozza létre az oldalsáv „Kezdőlap → Folyamat → Ütemezett feladatok” menüjében, a beállítható paraméterek megegyeznek a közvetlen végrehajtáséval (fordítási hatókör, névkezelés, exportálási beállítások stb.), és adja meg a **célprojektet**: a megadott időpontban a rendszer a projekt számára önállóan épít erőforrásokat, nem függ attól, melyik projekt van megnyitva a felületen.

A projekt átnevezésekor az ütemezett feladatok átveszik az új projektnevet, és szünetelnek. Ellenőrzés után újra engedélyezheti őket. A projekt törlésekor az ütemezések érvényüket vesztik. Az azonos néven létrehozott új projekt nem örökli őket.

- **Visszaszámlálás**: késleltetés beállítása perc, óra vagy nap szerint, egyszeri futás után automatikusan kikapcsol.
- **Időpont**: a megadott időpontban egyszer lefut, vagy beállítható **naponkénti ismétlésre**;
- **Időablak**: minden nap a HH:MM–HH:MM időablakban automatikusan elindul (átnyúlhat éjfélen, például 23:00–05:00), **az időablak lejártakor a futó feladatok automatikusan megszakadnak** (a jelenlegi köteg lezárása), választható egyszeri vagy naponkénti ismétlés.

- A kimaradt időpontokat vagy időablakokat a rendszer **nem pótolja** (ha a számítógép ki van kapcsolva, vagy a szolgáltatás nem fut, egyszerűen kihagyja);
- Az elindított feladatok a Feladatközpontba kerülnek, ahol a folyamat, a hibák és a megerősítések is kezelhetők. A jóváhagyást igénylő feladatok, például a beágyazott szöveg kinyerése, a Feladatközpontban „Megerősítésre vár” állapotban állnak meg;
- 15 feladattípust ütemezhet. A beágyazott szöveg automatikus keresése csak helyi szabályokat használ, nem hívja meg a modellt, és nem kér megerősítést. Az ellenőrzés csak az eredeti játék célprojekthez már hozzárendelt biztonsági másolatára terjed ki.
- Támogatott feladattípusok: párbeszéd/UI kötegelt fordítása, nevek fordítása és szereplők elemzése külön vagy együtt, játék exportálása, beágyazott szöveg kinyerése, a felületi szövegek forráshivatkozásainak újraépítése, történet- és kapcsolattérkép készítése, projektcsomag exportálása, sikertelen bejegyzések újrapróbálása.

Az ütemezett feladat a feladathoz tartozó projektből olvassa a szabályokat. Meg nem erősített sablon esetén ezúttal nem küld modellkérést. Nézze meg a Feladatközpont legutóbbi állapotát, nyissa meg az adott projektet, indítsa el kézzel ugyanazt a műveletet, és ellenőrizze a sablont.

## 16. MCP-integráció

![MCP-integráció](../screenshots/12-mcp.png)

Kapcsolja be a bal oldali „Beállítások → MCP-hozzáférés” lapon. A végpont alakja:

```
http://127.0.0.1:7861/mcp/
```

A `PORT` környezeti változó határozza meg a helyi szolgáltatás előnyben részesített portját (alapértelmezés szerint 7861). Az MCP a helyi szolgáltatás által ténylegesen használt porton érhető el. Ha a cím megváltozik, másolja ki egy kattintással az új MCP-címet a beállításokból, és frissítse a külső kliensekben.

Általános MCP-kliens: a transport legyen Streamable HTTP, az URL pedig a beállításokban látható aktuális cím. Ha van beállítva token, adja hozzá a `Authorization: Bearer <token>` kérésfejlécet.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Eszközhatókör

Alapértelmezés szerint a „Válogatott” magas szintű munkafolyamat-eszközöket kínál. A „Teljes” ezenkívül az interfész alapján generált eszközöket is elérhetővé teszi.

A hatókör módosítása után csatlakoztassa újra a klienst, és frissítse az eszközlistát.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Hosszú feladatok folyamata

1. Hívja meg a `start_*` eszközt → a visszatérési érték `{job_id}`;
2. Hívja meg a `wait_job(job_id)` eszközt a várakozáshoz (alapértelmezés szerint legfeljebb 60 másodperc, a várakozás meghosszabbítható);
3. Ha `waiting_input` érkezik vissza (például a beépített fordítás megerősítése vagy a beágyazott szövegek ellenőrzése), a `question.type` alapján állítsa össze a választ, hívja meg az `answer_job` eszközt, majd folytassa a `wait_job` hívással;
4. `succeeded` → `result` → `path` / `download_url`

### Veszélyes műveletek és biztonság

- A projekt törlése, a felülíró importálás és hasonló műveletek kifejezett `confirm=true` értéket igényelnek, különben az eszköz elutasítja a műveletet, és elmagyarázza a következményeket;
- Az MCP-végpont csak a helyi gépen figyel. A választható token csak a `/mcp` útvonalat ellenőrzi, **a `/api` útvonalat nem korlátozza** (a WebUI és a gép más folyamatai továbbra is közvetlenül elérhetik az API-t, ugyanazzal a bizalmi szinttel, mint amikor az MCP nincs engedélyezve);
- A token beállítása után a helyes Bearer nélküli kérések 401-et kapnak. A böngészői Originnel érkező kéréseket a rendszer mindig elutasítja, hogy rosszindulatú weboldalak ne érhessék el a helyi MCP-szolgáltatást.

## 17. Alkalmazás-betűtípus

Az alkalmazás nem tartalmaz betűtípusokat. Adjon hozzá olyan betűtípust, amely lefedi a lefordított szöveg karaktereit, és terjeszthető.

- A lista az alkalmazás összes betűtípusát mutatja: név, formátum, méret és tárolási hely. Az egyes rendszerbetűtípusok előnézete az alkalmazás felületének jelenlegi nyelvén mutat mintaszöveget.
- **Betűtípus hozzáadása**: válasszon `.ttf`, `.otf` vagy `.ttc` fájlt a számítógépen, egyszerre többet is kiválaszthat. A betűtípusok az adatmappa `fonts` mappájában tárolódnak
- **Törlés**: az adatmappában lévő betűtípusok törölhetők. Ha egy projekt cserebetűtípusként használja, a rendszer előbb kilistázza ezeket a projekteket, és csak megerősítés után töröl. Az alkalmazásmappában lévő betűtípusok nem törölhetők
- A böngésző által közvetlenül nem megjeleníthető betűtípusoknál, beleértve a `.ttc` formátumot, a program motorja által készített képes előnézetet próbál megjeleníteni. Nem garantált minden karakterforma megjelenése. Exportáláskor továbbra is használhatók cserére.

A játék exportálásához legalább egy betűtípusnak lennie kell az alkalmazásban, különben az exportálás megszakad, és üzenet jelenik meg.

## 18. Betűtípus-beállítások

A projekt betűtípus-beállításai és a betűtípusfájllal rendelkező export előnézetei együtt mutatják a célnyelvet és a felület nyelvét, ha a két nyelv azonos, csak egyszer. Ha a játék eredeti nyelve ismert és mindkét nyelvtől eltér, a projekt betűtípus-beállításaiban ezen a nyelven is megjelenik egy szövegminta. Az előnézet csak néhány karaktert mutat. Először tekintse meg a mintákat és a hiányzó karakterekre vonatkozó figyelmeztetést. Exportálás után a játékban is ellenőrizze a sortöréseket, a jobbról balra írást, az összekapcsolt írást, a menük levágását és a visszaváltást az eredeti verzióra.

Itt döntheti el, hogy exportáláskor az egyes játékbetűtípusok helyett mi kerüljön. A beállítások a projektben tárolódnak, a módosítások csak az újbóli exportáláskor lépnek életbe.

- **Alapértelmezett cserebetűtípus**: exportáláskor a rendszer minden felismert betűtípust alapértelmezés szerint erre cserél
- **Felismert betűtípusok**: három helyről származnak: a motor beépített betűtípusai, a játékkönyvtárban lévő betűtípusfájlok és a játékcsomagban lévő betűtípusok. Minden sor megjeleníti az eredeti betűtípus előnézetét, a csere kiválasztását és a csere utáni előnézetet
- Betűtípusonként külön választható a következő három mód.
- **Alapértelmezett betűtípus követése**: cserélje a fent kiválasztott alapértelmezett cserebetűtípusra
- **Ne cserélje le**: a játék eredeti betűtípusának megtartása, akkor hasznos, ha az eredeti betűtípus már tartalmazza a szükséges karaktereket
- **Betűtípus megadása**: cserélje az alkalmazás egy másik betűtípusára
- Ha a játékszkript betűtípus-hivatkozásának írásmódja eltér a fájlnévtől, például a kis- és nagybetűk különböznek, vagy kezdő perjelet tartalmaz, az exportálás akkor is helyesen cserél

Ha nincs előnézhető betűtípusfájl, az oldal ezt közvetlenül jelzi. A böngésző által közvetlenül nem értelmezhető betűtípusoknál, beleértve a `.ttc` formátumot, a program motorja által készített képes előnézetet próbál megjeleníteni, de nem garantál minden karakterformát. Maga a csere nem sérül.

## 19. Használati statisztika

Kezdőlap → Beállítások → Használati statisztika

Az automatikus frissítés megtartja az oldalt, a rendezést és a görgetési pozíciót. A jelentés felsorolja az azonosított hiányzó egységárakat és az egyes árak által érintett kérések számát.

Válasszon kezdő és záró dátumot, és szűrjön projekt, szolgáltató, modell, feladat vagy állapot szerint. A trendet megtekintheti óránként, naponta, havonta vagy évente. Színezze a megjelenítést modell, tokentípus vagy projekt szerint, és rámutatva nézze meg az egyes tételek felhasználását. Egy oszlopra kattintva megtekintheti az adott időszakot.

A „Kérésnaplók” idővonala az összes, a szűrési feltételeknek megfelelő megőrzött rekordot lefedi. Kattintson az idővonalra vagy egy táblázatsorra, és az előugró ablakban ellenőrizze a kérést, a választ, a használatot és az időtartamot. Kapcsolja be a „Legújabb követése” opciót az automatikus frissítéshez, a kézi kijelölés szünetelteti a követést.

A modellhívási rekordok a helyi app.db fájlban tárolódnak. A legutóbbi körülbelül 500 kérés részletei játékszöveget és fordítást tartalmazhatnak, ezért körültekintően ossza meg őket. A részletek törlése minden projekt kéréseit és válaszait eltávolítja, a használati összesítés megmarad.

A bemenet normál bemenetre, gyorsítótár-olvasásra és gyorsítótár-írásra oszlik. A be nem sorolható rész kategorizálatlan bemenetként, a nem jelentett mutatók pedig ismeretlenként jelennek meg.

Az „Árak beállítása” alatt válasszon pénznemet, és adja meg millió tokenenként a normál bemenet, a kimenet, a gyorsítótár-olvasás és a gyorsítótár-írás egységárát. Az üresen hagyott mező ismeretlent jelent, a 0 ingyeneset. A különböző pénznemek külön összesítődnek.

Az idősávos árazás bekapcsolása után kiválaszthatja a kérés helyi idejét vagy egy rögzített UTC-eltolást. Az idősávok átnyúlhatnak éjfélen, tartalmazzák a kezdő percet, nem tartalmazzák a záró percet, és nem fedhetik át egymást. A le nem fedett idősávokra az alapértelmezett egységár vonatkozik. Ha a korábbi rekordokból hiányzik az időpontosság, és az alkalmazandó ár nem állapítható meg, az eredeti költség megmarad.

Alapértelmezés szerint csak a mentés után küldött kérések árazódnak. A „Korábbi költségek felülírása” bejelölése és megerősítése után a rendszer az aktuális konfiguráció, végpont és modell pontosan árazható rekordjait újraszámítja. A bizonytalan rekordok megtartják az eredeti értéket, az eredeti árazási rekordok megmaradnak.

A szolgáltató vagy az API-cím módosítása után állítsa be újra az egységárakat.

**Kezdőlap → Beállítások → Használati statisztika → Kvóták és költségkeretek · Csak helyben**

- **Egyidejű kérések közös korlátja · RPM · TPM** A korlátok minden projektre együtt érvényesek. Az RPM a percenkénti kéréseket, a TPM a percenkénti tokeneket korlátozza. 0 esetén nincs korlát.
- **Napi költségkeret** A figyelmeztetés csak értesít. A szigorú költségkeret blokkolja a kéréseket, ha kevés a fedezet, hiányzik az egységár vagy nincs igazolt díjplafon. Állítsa be a napi korlátot pénznem és UTC-eltolás szerint. A szigorú költségkeret minden próbálkozás előtt, ismétléskor is lefoglalja a számlázható be- és kimenet maximális díját. Ismeretlen egyenleg vagy nem fedezett pénznem esetén is blokkolja a kérést.
- **A modell számlázható bemenetének felső határa (Token)** Adja meg a szolgáltatóval egyeztetett kérésenkénti korlátot, beleértve az üzeneteket, eszközöket és gyorsítótárat.
- **Ellenőrzendő → Költség ellenőrzése** A szolgáltató számlája alapján töltse ki. Ismeretlen költségnél ne adjon meg 0-t. Ne írjon be kulcsot vagy üzenettartalmat. Túllépéskor az „Elszámolva” részben ellenőrizze a költséget újabb kérések küldése előtt.

> A v0.5.16 verzióról frissítve a megőrzött régi kérésrészletek megtekinthetők, de nem kerülnek be a használati összesítésbe. A korábbi költségek ellenőrzéséhez a szolgáltató számláját vegye alapul.

## 20. Preferenciák

**Preferenciák → LAN-szolgáltatás** · Alapból kikapcsolva. Bekapcsolás után HTTPS-en érhető el. Csak megbízható hálózaton engedélyezze. A bejelentkezett felhasználók projekteket módosíthatnak, feladatokat indíthatnak és fizetős modelleket használhatnak.

Alapértelmezés szerint a helyi szolgáltatás először a 7861-es, a LAN-szolgáltatás pedig a 7862-es porttal próbálkozik. Ha az előnyben részesített port foglalt vagy a rendszer számára van fenntartva, a szolgáltatás automatikusan szabad portot választ, és megjeleníti az előnyben részesített és a tényleges címet is. A beállítások nem változnak. A következő indításkor a szolgáltatás ismét az eredeti porttal próbálkozik először. Az aktuális HTTPS-címet a LAN-szolgáltatás beállításaiban találja.

Ha hálózatváltás után a régi cím már nem működik, ellenőrizze a számítógéphez javasolt helyi IPv4-címet, majd kattintson az „Alkalmazás” gombra. Ha üresen hagyja a jelszómezőt, a jelenlegi jelszó marad érvényben.

- LAN-hozzáférés engedélyezése → LAN IPv4 → Port (7862) → Jelszó (Legalább 12 karakter) → Alkalmazás
- `https://192.168.1.10:7862` · Felhasználónév `rt` · Belépés előtt ellenőrizze az önaláírt tanúsítvány SHA-256 ujjlenyomatát.
- Környezeti változók vezérlik · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Legalább 12 karakter)
- **Fájl kiválasztása** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Útvonal → Közvetlen olvasás feltöltés nélkül. A főcsomag és részei együtt kiválaszthatók.
  - LAN → HTTPS

Az alkalmazás nyelve alapértelmezés szerint követi a rendszert. A preferenciákban módosítható a felület, a teljes promptok és az újonnan generált elemzési leírások nyelve. Az új projektek alapértelmezett célnyelve követi az alkalmazást, de a preferenciákban vagy a projekt létrehozásakor módosítható. A meglévő projektek megtartják rögzített célnyelvüket. A felület nyelvének váltása nem írja át a játékfordításokat, a korábbi elemzéseket és a futó feladatokat. A következő ütemezett feladat indításakor az aktuális alkalmazásnyelv érvényesül.

A preferenciák mentése automatikus. Ha a mentés nem sikerül, kattintson a „Mentés újrapróbálása” gombra. Az adatmappa migrálása továbbra is külön megerősítést igényel. A Névjegy és a frissítések keresése a Preferenciákban érhető el.

Ha régebbi verzióról frissít nem kínai rendszeren, először ellenőrizze az alkalmazás nyelvét. A régi egyszerűsített kínai egyéni sablonok továbbra is az egyszerűsített kínai alatt maradnak. Ha továbbra is használni szeretné őket, váltson vissza egyszerűsített kínaira, vagy a promptbeállításokban másolja át őket az aktuális nyelv piszkozatába, ellenőrizze, majd mentse.

Frissítés után választhatja az „Eredeti konfiguráció megtartása” vagy a „Beállítási varázsló megnyitása” lehetőséget. Az eredeti konfiguráció megtartása nem kapcsolja be az eredeti játék automatikus mentését.

A naplómegőrzési napok számát az „Alkalmazásnaplók → Naplóbeállítások” részen módosíthatja.

## 21. Projekt nyelve

Régi projekt első megnyitásakor először ellenőrizze a célnyelvet és az írási réteget. A nyelv megerősítése nem alakítja át a fordításokat. Először tekintse meg az érintett bejegyzéseket, majd döntse el, hogy migrál, archivál vagy visszaállít.

Az eredeti nyelv felismerésének javítása nem változtatja meg a fordítási célt. A verziófrissítés, a javítás és a projektcsomag importálása a projekt eredeti célnyelvét használja. A projektek közötti importálás csak azonos célnyelvű projektekre érvényes, az egyszerűsített és a hagyományos kínai nem importálható egymásba közvetlenül. Ha egy régi projektnél nem felismerhető a fordítási réteg, előbb készítsen mentést, majd a projekt nyelvi paneljén ellenőrizze a meglévő fordítások nyelvét. A megerősítés nem alakítja át a meglévő fordításokat.

### Az eredeti nyelv módja

Automatikus felismerés → Kézi megadás / Ismeretlen (konzervatív)

Az újbóli felismerés csak az offline felismerés eredményét és a bizonyítékokat frissíti, a kézzel zárolt nyelvet és a kézi felülírásokat megtartja. A mód vagy a nyelv módosítása előtt a rendszer mindig előnézi a hatást.

A soronkénti beállítások elsőbbséget élveznek a fájl- vagy jelenetszintű kézi felülírással szemben, ezt követik a projektbeállítások vagy a helyi automatikus felismerés.

### Aktív írási réteg

Az aktív réteg megkülönbözteti a kis- és nagybetűket. A csak olvasható régi rétegek áttekinthetők és migrálhatók, a nem aktív rétegeknél előnézhető az archiválás és a visszaállítás.

- Csak az aktív réteg lefordítatlan bejegyzéseit pótolja, a meglévő fordításokat és a kézi kapcsolatokat nem írja felül. A forrásréteg egyedi bejegyzései és az eredeti, nem célréteghez tartozó fájlok csak olvashatóként maradnak meg.
- Az archiválás csak a megerősített, nem aktív rétegbeli régi sorokat helyezi át a fő táblából, és teljes visszaállítási pillanatképet ment. Az aktív réteget nem írja át, a szokásos újraellenőrzés nem archivál.
- A visszaállítás a köteg pillanatképe szerint változatlanul helyreállítja az eredeti azonosítókat, sablonokat, fordításokat, kézi megerősítéseket és kapcsolati hivatkozásokat. A később hozzáadott adatokat nem írja felül.

## 22. Projekt áttekintése

Nyissa meg a Feladatközpontot a kezdőlap oldalsávjáról. A projekten belül a felső sávból nyissa meg a Feladatközpontot. A projekt oldalsávján nincs ilyen menüpont. A lapsávon témát válthat, a Preferenciákban pedig megtekintheti a verziószámot és frissítéseket kereshet.

Fordítás előtti ellenőrzések → Névkapcsolatok ellenőrzése / Beágyazott szövegek ellenőrzése

Először ellenőrizze a neveket, a kifejezéseket és a stílust, majd fordítsa kötegekben a felületet és a párbeszédeket. Exportálás előtt ellenőrizze a betűtípusokat, a változókat és a címkéket. A kész csomag kicsomagolása után ténylegesen tesztelje a menüket, a mentéseket és az elágazásokat.

### Feladatközpont

A projektekben állapotsor és kihúzható feladatpanel is elérhető. A háttérfeladatok akkor is folytatódnak, ha visszatér a kezdőlapra vagy bezárja a projekt lapját.

Ha egy régi feladatról egyértelműen megállapítható, hogy melyik projekthez tartozik, abban a projektben csak olvasható módban jelenik meg. Ha a projekt nem azonosítható egyértelműen, a bejegyzést a kezdőlap Feladatközpontjában tekintheti meg.

A mérhető lépéseknél a teljes folyamatjelző felett látható a feldolgozott és a teljes mennyiség, például `12/30` vagy `80/200 MiB`.

A folyamatjelző alatti napló időbélyeggel mutatja a szakaszokat, a kötegeket és az eredményeket. Az alkalmazás elutasítja a futó feladattal ütköző új feladatokat és szokásos módosításokat. Amíg a modell fordít, kézzel mentheti a fordításokat. Az adatvesztéssel járó műveleteket, például az érintett fordítások tömeges törlését ilyenkor letiltja a rendszer. Próbálja újra, ha a futó feladat véget ért.

A böngésző bezárása után a feladatok tovább futnak, amíg a háttérszolgáltatás működik. Az interfész újranyitásakor megtekintheti a folyamatot. A szolgáltatásból kilépve a feladatok megszakadnak.

Hiba vagy megszakítás után először a Feladatközpontban ellenőrizze az eredeti feladatot. Újrapróbáláskor csak az eredeti hatókör befejezetlen bejegyzései pótlódnak. Ha a hatókör nem erősíthető meg, térjen vissza az eredeti oldalra, és válasszon újra. A már elküldött kérések továbbra is számlázva lehetnek.

### Használati statisztika

A modellhívási rekordok a helyi app.db fájlban tárolódnak. A legutóbbi körülbelül 500 kérés részletei játékszöveget és fordítást tartalmazhatnak, ezért körültekintően ossza meg őket. A részletek törlése minden projekt kéréseit és válaszait eltávolítja, a használati összesítés megmarad.

### Gyakori kérdések

- **Frissítés után üres a projektlista.** Először az „Útvonalak” lapon ellenőrizze az adatmappát és a külső meghajtót. Tartsa meg a régi és az új könyvtárat, és a migráció előtt erősítse meg a régi projektek helyét. Ne írja felül az eredeti adatokat üres könyvtárral.
- **Van fordítás, exportálás után mégis az eredeti szöveg jelenik meg.** A „Projekt nyelve” lapon vesse össze az aktív réteget és a szkriptben lévő nyelvi azonosítót, figyeljen a kis- és nagybetűkre, majd ellenőrizze a nem lokalizált bejegyzéseket és a változó- és címkefigyelmeztetéseket. Előbb készítsen mentést, és tekintse meg az érintett bejegyzéseket, hogy elkerülje a fizetős újrafordítást.
- **A régi feladatnál nincs újrapróbálás gomb.** Ha az eredeti feladat hatóköre hiányzik, a projekt tartalma megváltozott, vagy nincs már pótlandó elem, először ellenőrizze a mentett eredményeket, majd térjen vissza az eredeti oldalra, és válassza ki a még fordítandó bejegyzéseket.
