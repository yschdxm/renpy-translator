# Ren'Py-fordítóeszköz · Felhasználói útmutató

[README](README.md) · [Letöltés](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

A Ren'Py fordítóeszközével importáljon egy játékmappát vagy ZIP-fájlt egy helyi projektbe, ellenőrizze a fordításokat, majd exportálja a játék egy tesztelhető példányát.

> Csak olyan játékot importáljon, amelyben megbízik, és amelynek a feldolgozására engedélye van. A modellnek küldött kérések tartalmazhatják az eredeti szöveget, a fordítást és a kontextust, és költséggel is járhatnak. Először csak egy rövid szövegrészen próbálja ki a fordítást.

Modellbeállítások → Projektkezelés → Nevek és szereplők → A kezelőfelület szövegei → Párbeszédek → Betűtípus-beállítások → Játék exportálása

## 1. Modellbeállítások

![Modellbeállítások](../screenshots/07-settings.png)

Válasszon szolgáltatót, vagy adjon meg egy saját, kompatibilis végpontot. Adja meg a kulcsot és a modell ID értékét, majd ellenőrizze a kontextusablakot és a kimenet maximális hosszát. Tesztelje a kapcsolatot, mentse el és aktiválja a beállítást.

Az aktív konfiguráció minden projektre érvényes. A modelllista lekérése csak a katalógust kérdezi le. A szolgáltatás tényleges korlátait adja meg. A következtetéshez használt tokenek beleszámíthatnak a kimeneti keretbe. Ha frissítés után üres a maximális kimeneti hossz mezője, töltse ki újra.

A speciális beállításokban módosíthatja a hőmérsékletet és a következtetési módot. Az explicit gyorsítótárazás alapértelmezés szerint ki van kapcsolva, és csak bizonyos végpontok és modellek együttese támogatja. A gyorsítótárba írás és az ottani tárolás díjköteles lehet.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Elérési utak beállítása

![Elérési utak beállítása](../screenshots/11-paths.png)

A program a motor verziója alapján keresi az SDK csomagot. Ha hiányzik, megpróbálja letölteni. Ha a program másik verziót használ, nézze meg a feladatnaplót. Adatköltöztetés előtt várja meg a feladatok befejezését, majd válasszon üres mappát. Költöztetés közben ne zárja be a programot.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Frissítés előtt exportáljon egy projektcsomagot, állítsa le a háttérszolgáltatást, majd másolja le a teljes adatmappát. A játékfájlokról készítsen külön biztonsági másolatot. Visszaálláskor a frissítés előtti másolatot a régi programverzióval nyissa meg, és külön őrizze meg az új verzióban készült fordításokat.

> Készítsen teljes biztonsági mentést mindkét mappán kívül, és hagyjon helyet egy teljes másolatnak. Az alkalmazás váltás előtt másolja és ellenőrzi a fájlokat, majd csak az azonos eredetiket törli. A frissítéshez önmagában nem kell áthelyezni az adatokat.

## 3. Projektkezelés

![Projektkezelés](../screenshots/01-projects.png)

Új projekt létrehozásakor válasszon a 41 célnyelv közül. Az alapértelmezett célnyelv a felület nyelvét követi, de a beállításokban külön is megadhatja. Másik célnyelvhez hozzon létre új projektet az eredeti játékból.

Válassza ki az eredeti játék game almappát tartalmazó mappáját, töltsön fel egy ZIP-fájlt, vagy hozzon létre projektet biztonsági mentésből. Hiányzó forráskód esetén szükség lehet az unrpyc eszközre. Ha van már cél nyelvű fordítás, megtarthatja, törölheti a régi fordítást kizárólag a munkapéldányból, vagy megszakíthatja a műveletet.

![Projektkezelés](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

A projektcsomag a fordítási munkát őrzi meg. Az eredeti játék biztonsági másolata javításra vagy új projekt létrehozására szolgál. Az exportált játékot tesztelésre használhatja. A három nem helyettesíti egymást.

### Játékmentések

A projekt törlésekor az eredeti játék biztonsági mentése megmarad. Régi projekthez utólag is hozzáadhat azonos verziójú mentést. A külső mentési mappa módosításakor a korábbi mentések a helyükön maradnak. Takarítás előtt ellenőrizze a társított projekteket.

`backups/originals/` · SHA-256

## 4. Nevek és szereplők

![Nevek és szereplők](../screenshots/02-names.png)

Először a főszereplők nevének fordítását határozza meg. A tömeges műveletek csak a hiányzó mezőket töltik ki. Az eredeti nevek megtartása a már társított szövegekre is hat. A névfordítások törlése eltávolítja a kiválasztott szereplők kézzel megadott névfordításait. Az elemzés törlésével csak a szereplőprofilok tűnnek el.

### Névtársítások ellenőrzése

Hasonlítsa össze az eredeti szöveget a fordítással, majd erősítse meg, társítsa kézzel vagy hagyja figyelmen kívül a tételt. A már feldolgozott tételeken végzett művelet visszavonható. Az ellenőrzőlista fejlécében lévő jelölőnégyzet a szűrt találatok összes oldalára érvényes. Beküldés előtt ellenőrizze a kijelölt tételek számát.

Először ellenőrizze, mi kerül ellenőrzésre, és hogyan kezeli a program a meglévő eredményeket. Személynevek ellenőrzésekor kérhet csak javaslatokat, vagy automatikusan alkalmazhatja a feltételeknek megfelelő eredményeket. Ha visszavon egy köteget, a későbbi módosítások megmaradnak.

> Csak olyan játékot importáljon, amelyben megbízik, és amelynek a feldolgozására engedélye van. A modellnek küldött kérések tartalmazhatják az eredeti szöveget, a fordítást és a kontextust, és költséggel is járhatnak. Először csak egy rövid szövegrészen próbálja ki a fordítást.

## 5. A kezelőfelület szövegei

![A kezelőfelület szövegei](../screenshots/03-strings.png)

Keressen az eredeti szövegben vagy a fordításban. A táblázat fejlécében lévő jelölőnégyzet az aktuális oldalt jelöli ki. A menüből az összes szűrt találat kijelölhető. A kijelölt elemek fordítása csak a hiányokat tölti ki. Szerkesztéshez kattintson a fordításra, mentéshez nyomja meg a Ctrl/⌘+Enter billentyűkombinációt. Tömeges csere előtt ellenőrizze az előnézetben a változókat és a címkéket.

### Beágyazott szöveg

A helyi keresés nem hívja meg a modellt. Ellenőrizze a forráskódot, nehogy a programlogika kulcsait megjelenítendő szövegként kezelje. Az AI-alapú ellenőrzés elküldi az érintett kódot. A kinyerés eredményének alkalmazása minden alkalmazásra váró tételt feldolgoz, az aktuális szűrőtől függetlenül.

Hiba vagy megszakítás után először keresse meg az eredeti feladatot a feladatközpontban. Újrapróbálkozáskor csak az eredetileg kijelölt, még befejezetlen tételek kerülnek feldolgozásra. Ha a kijelölés nem állapítható meg, térjen vissza az eredeti oldalra, és válassza ki újra a tételeket. A már elküldött kérésekért továbbra is felszámíthatnak díjat.

## 6. Párbeszédek

![Párbeszédek](../screenshots/04-dialogue.png)

Szűrjön szereplő szerint. A további műveletek menüjében írhat vagy generálhat stílusútmutatót. A részletes mód a teljes referenciaanyagot használja. A könnyített mód megtartja a kifejezéseket, neveket és fordítási javaslatokat. A tisztán kötegelt mód nem mellékel referenciaanyagot.

### Finomhangolás és leállítás

A referenciatételek száma 0–200 közé állítható. A köteg csak az első tétel előtti szövegkörnyezetet használja, a kötegenkénti tételszám pedig automatikusan igazodik. Válassza a leállítást az aktuális köteg befejezése után, hogy a már elküldött kérések válaszai beérkezhessenek, és az érvényes fordításokat a program elmentse.

Hiba vagy megszakítás után először keresse meg az eredeti feladatot a feladatközpontban. Újrapróbálkozáskor csak az eredetileg kijelölt, még befejezetlen tételek kerülnek feldolgozásra. Ha a kijelölés nem állapítható meg, térjen vissza az eredeti oldalra, és válassza ki újra a tételeket. A már elküldött kérésekért továbbra is felszámíthatnak díjat.

## 7. Szójegyzék

![Szójegyzék](../screenshots/05-glossary.png)

Adja meg az eredeti szöveget, a fordítást és a típust. A bejegyzéseket forrás szerint szűrheti, a fordításra kattintva pedig szerkesztheti őket. Több oldalon átívelő kijelölés esetén a kiürítés csak a fordításokat távolítja el. A törlés végleg eltávolítja a kijelölt kifejezéseket.

A szójegyzék bekapcsolása után a kapcsolódó kifejezéseket felhasználhatja a későbbi fordításokhoz. A kifejezések módosítása nem írja át a meglévő fordításokat.

## 8. Fordítások exportálása és importálása

Az export formátuma Excel, Word, TXT vagy JSON lehet. A JSON visszaimportálásakor az egyeztetés az eredeti szöveg alapján történik. A fordításra szánt Word-fájlba soronként írja vissza a fordítást, megőrizve a típust, a hatókört, a sorok számát és sorrendjét. Projektek közötti importáláshoz azonos célnyelv szükséges. Először nézze át az ütközéseket az előnézetben.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

A projektcsomag a fordítási munkát őrzi meg. Az eredeti játék biztonsági másolata javításra vagy új projekt létrehozására szolgál. Az exportált játékot tesztelésre használhatja. A három nem helyettesíti egymást.

## 9. A történet elágazási térképe

![A történet elágazási térképe](../screenshots/09-story-graph.png)

A térkép elkészülte után kibonthatja az ágakat, kereshet a jelenetek között, vagy egy befejezéshez ugorhat. Az újraépítés ismét meghívhatja a modellt. A dinamikus ugrások kimaradhatnak. Az AI által készített összefoglalók tájékoztató jellegűek. A motorral végzett kísérleti megjelenítés futtatja a játék kódját, ezért csak megbízható játékokhoz kapcsolja be.

## 10. Szereplők kapcsolati térképe

![Szereplők kapcsolati térképe](../screenshots/10-relations.png)

Szűrhet frakció szerint, vagy megnézheti, kik jelennek meg együtt. Az AI tévedhet a kapcsolatok megállapításakor. Kapcsolatokat kézzel is hozzáadhat. A kézzel megadott kapcsolatok újragenerálás után is megmaradnak. A motorral végzett megjelenítés beállítása közös a történettérképével.

## 11. Játék exportálása

![Játék exportálása](../screenshots/06-export.png)

Először adja hozzá a betűtípusokat, majd ellenőrizze a lefordítatlan elemeket és az exportálási figyelmeztetéseket. A játék lehetőségeitől függően válasszon alapértelmezett nyelvet, lebegő gombot vagy beépített gombot. Ha már van nyelvi menü, exportálás után az eredeti menüvel tesztelje a játékot.

Javítsa ki tételenként a sérült változókat vagy címkéket. Ellenkező esetben az érintett tételek az eredeti szöveggel kerülnek az exportba. Ha ütközés van egy azonos nevű kifejezéssel vagy személynévvel, a tétel fordítása élvez elsőbbséget.

Exportáláskor a program ellenőrzi, hogy vannak-e fordítási hibák a kódban. Az automatikus javítás meghívhatja a modellt, átírhatja a fordításokat vagy kihagyhatja a problémás beágyazott szöveget. Ha az export továbbra sem sikerül, a feladatnapló alapján keresse meg és ellenőrizze az érintett szkriptet.

`exports/<project>/<project>-translated.zip`

Először ellenőrizze a személyneveket, a szakkifejezéseket és a stílust, majd adagokban fordítsa le a felületet és a párbeszédeket. Exportálás előtt ellenőrizze a betűtípusokat, a változókat és a címkéket. Csomagolja ki az exportált játékot, és a játékban próbálja ki a menüket, a mentéseket és a történet elágazásait.

## 12. Verziófrissítés és projektjavítás

Ha megjelent a játék új verziója, válassza a verziófrissítést, adja meg az eredeti játék új verzióját, majd nézze át a frissítési jelentést. A program szokásos frissítésekor a projektadatbázis automatikusan átáll az új formátumra. Ha egy régi projekt exportálása hibás, használja javításhoz az azonos verziójú eredeti játékot vagy a hozzá társított mentést. Kerülje a már lefordított exportcsomag használatát.

### Frissítés és visszaállás korábbi verzióra

Frissítés előtt exportáljon egy projektcsomagot, állítsa le a háttérszolgáltatást, majd másolja le a teljes adatmappát. A játékfájlokról készítsen külön biztonsági másolatot. Visszaálláskor a frissítés előtti másolatot a régi programverzióval nyissa meg, és külön őrizze meg az új verzióban készült fordításokat.

> A telepítés nyelve kiválasztható. Első alkalommal a Windows megjelenítési nyelve az alapértelmezett, ennek hiányában az angol. Frissítéskor az előző választás az alapértelmezett, eltávolításkor a telepítés nyelve érvényes. Windows rendszeren az eltávolítás alapértelmezés szerint megőrzi az adatokat. Interaktív eltávolításkor jóváhagyhatja az alkalmazás adatainak törlését a megjelenített mappából, beleértve a projekteket és a helyi biztonsági másolatokat is. Csendes eltávolításkor az adatok mindig megmaradnak.

**Windows · v0.1.0–v0.5.16**　A Windows eltávolítóprogramja törli a teljes telepítési mappát. Az adatokat és a biztonsági mentéseket ezen kívül tárolja.

Régi projekt első megnyitásakor ellenőrizze a célnyelvet és azt a réteget, ahová a program ír. A nyelv megerősítése nem alakítja át a fordításokat. Előbb nézze meg az érintett tételek előnézetét, majd döntsön az áthelyezésükről, archiválásukról vagy visszaállításukról.

## 13. Promptbeállítások

A projektsablon elsőbbséget élvez a globális sablonnal szemben. A felület nyelve határozza meg a használt sablonkészletet. A korábbi egyszerűsített kínai egyéni tartalom továbbra is az egyszerűsített kínai nyelvnél érhető el. Ha hiányzik egy célváltozó, ellenőrizze a sablont, majd erősítse meg a további használatát, vagy váltson a beépített sablonra. Az offline előnézet mesterséges mintaadatokat használ.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Alkalmazásnapló

Szűrhet kulcsszó, naplózási szint és modul alapján. A naplóbeállításokban érzékeny adatoktól megtisztított diagnosztikai csomagot exportálhat, vagy ideiglenesen bekapcsolhatja a részletes naplózást. Az alapértelmezett megőrzési idő 30 nap. Az időszak lerövidítése végleg törli a lejárt naplókat. A modellkérések naplója külön kezelhető.

`logs/` · `app.log`

### Kérésnapló

A legutóbbi mintegy 500 kérés részletei eredeti szöveget és fordítást is tartalmazhatnak. A részletek törlése minden projekt kérését és válaszát eltávolítja, a használati összesítést pedig megőrzi.

## 15. Ütemezett feladatok

Válasszon projektet és hatókört, majd állítson be visszaszámlálást, időpontot vagy időablakot. Az időablak átnyúlhat éjfélen. Az időablak végén a futó feladatok megszakadnak. A szolgáltatás leállása alatt elmulasztott futások később nem pótlódnak. A jóváhagyásra váró sablonokat indítás előtt kézzel ellenőrizze.

`23:00–05:00`

A böngésző bezárása után a feladatok addig folytatódnak, amíg fut a háttérszolgáltatás. A folyamat állapotát a felület újbóli megnyitásával nézheti meg. A szolgáltatás leállítása megszakítja a feladatokat.

Hiba vagy megszakítás után először keresse meg az eredeti feladatot a feladatközpontban. Újrapróbálkozáskor csak az eredetileg kijelölt, még befejezetlen tételek kerülnek feldolgozásra. Ha a kijelölés nem állapítható meg, térjen vissza az eredeti oldalra, és válassza ki újra a tételeket. A már elküldött kérésekért továbbra is felszámíthatnak díjat.

## 16. MCP-kapcsolat

![MCP-kapcsolat](../screenshots/12-mcp.png)

Bekapcsolás után másolja ki a tényleges végpontot, és válassza a kliensben a Streamable HTTP lehetőséget. A válogatott és a teljes eszközkészlet közötti váltás után csatlakozzon újra. A hozzáférési token csak az MCP-végpontot védi. A helyi Web API védelmére nem szolgál. Csak megbízható klienseknek adjon hozzáférést.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Az alkalmazás betűtípusai

Olyan betűtípusokat adjon hozzá, amelyek támogatják a célnyelv írásjegyeit, és terjeszthetők. Egyszerre több fájlt is kiválaszthat. Használható betűtípus hiányában az exportálás leáll. Törlés előtt ellenőrizze, mely projektek használják az adott betűtípust.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Betűtípus-beállítások

Adja meg az aktuális projekt alapértelmezett helyettesítő betűtípusát. Betűtípusonként is megtarthatja az eredetit, vagy kiválaszthat másik helyettesítőt. Módosítás után exportáljon újra, majd ellenőrizze a játékban a hiányzó írásjegyeket, a betűk kapcsolódását, a sortöréseket és a jobbról balra haladó tördelést.

Először ellenőrizze a személyneveket, a szakkifejezéseket és a stílust, majd adagokban fordítsa le a felületet és a párbeszédeket. Exportálás előtt ellenőrizze a betűtípusokat, a változókat és a címkéket. Csomagolja ki az exportált játékot, és a játékban próbálja ki a menüket, a mentéseket és a történet elágazásait.

## 19. Használati statisztikák

Szűrhet időpont, projekt, szolgáltató és modell szerint. A részletekhez kattintson a kérésre. Az árat egymillió Token egységre adja meg. Az üres mező ismeretlen árat, a nulla ingyenességet jelent. Idősávonként is megadhat árat. A korábbi költségek újraszámításához külön megerősítés szükséges.

### Kérésnapló

A legutóbbi mintegy 500 kérés részletei eredeti szöveget és fordítást is tartalmazhatnak. A részletek törlése minden projekt kérését és válaszát eltávolítja, a használati összesítést pedig megőrzi.

`data/app.db`

> A v0.5.16-os verzióról frissítve a régi kérések mentett részletei megtekinthetők, de nem számítanak bele az összesített használatba. A korábbi díjakat a szolgáltató számláin ellenőrizze.

## 20. Beállítások

Az alkalmazás nyelve alapértelmezés szerint a rendszer nyelvét követi. A nyelv a promptokra és az újonnan létrehozott elemzésekre is hatással van. A felület nyelvének megváltoztatása nem írja át a meglévő fordításokat. A beállítások mentése automatikus. Sikertelen mentés esetén próbálkozzon újra. Az adatmappa áthelyezéséhez külön megerősítés szükséges.

Új projekt létrehozásakor válasszon a 41 célnyelv közül. Az alapértelmezett célnyelv a felület nyelvét követi, de a beállításokban külön is megadhatja. Másik célnyelvhez hozzon létre új projektet az eredeti játékból.

## 21. Projekt nyelve

A forrásnyelvet a program felismerheti automatikusan, vagy megadhatja kézzel. A soronkénti helyesbítés elsőbbséget élvez a fájl- és jelenetszintű beállításokkal szemben. A célként megadott fordítási réteg nevében számít a kis- és nagybetűk közötti különbség. Az átvitel csak a hiányokat tölti ki, és megtartja a kézi társításokat. Az inaktív rétegek archiválása után kötegenként előnézetben ellenőrizheti a visszaállítást.

Régi projekt első megnyitásakor ellenőrizze a célnyelvet és azt a réteget, ahová a program ír. A nyelv megerősítése nem alakítja át a fordításokat. Előbb nézze meg az érintett tételek előnézetét, majd döntsön az áthelyezésükről, archiválásukról vagy visszaállításukról.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Projektáttekintés

Kövesse a fordítás előrehaladását, és nézze meg a javasolt következő lépéseket. A fordítás előtti ellenőrzésből megnyithatja a nevek társítását vagy a beágyazott szöveg ellenőrzését. A kezdő útmutató bármikor újranyitható a súgómenüből.

Először ellenőrizze a személyneveket, a szakkifejezéseket és a stílust, majd adagokban fordítsa le a felületet és a párbeszédeket. Exportálás előtt ellenőrizze a betűtípusokat, a változókat és a címkéket. Csomagolja ki az exportált játékot, és a játékban próbálja ki a menüket, a mentéseket és a történet elágazásait.

### Feladatközpont

Az oldal frissítésével ismét megtekintheti a feladatokat. Ha megerősítés szükséges, nyissa meg a megfelelő feladatot, és ellenőrizze a problémát, mielőtt folytatná.

A böngésző bezárása után a feladatok addig folytatódnak, amíg fut a háttérszolgáltatás. A folyamat állapotát a felület újbóli megnyitásával nézheti meg. A szolgáltatás leállítása megszakítja a feladatokat.

Hiba vagy megszakítás után először keresse meg az eredeti feladatot a feladatközpontban. Újrapróbálkozáskor csak az eredetileg kijelölt, még befejezetlen tételek kerülnek feldolgozásra. Ha a kijelölés nem állapítható meg, térjen vissza az eredeti oldalra, és válassza ki újra a tételeket. A már elküldött kérésekért továbbra is felszámíthatnak díjat.
