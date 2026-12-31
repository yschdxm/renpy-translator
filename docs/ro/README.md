<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Sigla instrumentului de traducere pentru jocuri Ren'Py">

# Instrument de traducere pentru jocuri Ren'Py

**Spațiu de lucru complet cu AI pentru localizarea în chineză a romanelor vizuale**
<br>
<sub>De la importul cu extragere automată, traducerea atentă în context, cu profiluri de personaje, și preluarea fără dificultăți între versiuni până la corectarea automată a erorilor de compilare și crearea pachetului cu un clic</sub>

<br>

[![Ultima versiune](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Ultima%20versiune)](https://github.com/yschdxm/renpy-translator/releases)
[![Total descărcări](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Total%20desc%C4%83rc%C4%83ri)](https://github.com/yschdxm/renpy-translator/releases)
[![Platforme acceptate](https://img.shields.io/badge/Platforme%20acceptate-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Motorul Ren'Py](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Sus%C8%9Bine%C8%9Bi%20dezvoltarea-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Probleme rezolvate](#de-ce-este-necesar) · [Funcții principale](#prezentarea-funcțiilor-principale) · [Fluxul de localizare în chineză](#localizare-în-chineză-în-cinci-pași) · [Descărcare rapidă](#pornire-rapidă) · [Ghid complet de utilizare](guide.md) · [Dezvoltare și arhitectură](#dezvoltare-și-arhitectură-tehnică) · [Susțineți dezvoltarea](#-susțineți-dezvoltarea)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animație de prezentare a instrumentului de traducere pentru jocuri Ren'Py" width="100%">
</picture>

</div>

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Export**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimental)

Dezarhivați întregul ZIP pentru Android și instalați APK-ul conform README.txt. La prima pornire, selectați folderul sau toate fișierele .rtdata simultan. Ghidul de instalare și mesajele din aplicație pentru selectarea părților folosesc limba țintă a proiectului. Selectorul de fișiere al sistemului folosește limba dispozitivului.

- **ZIP cu structura originală**　La succes se înlocuiește fișierul cu același nume.
- **Pachete pe platforme**　Pachetele se păstrează pe loturi și platforme.

<br>

## De ce este necesar

La localizarea tradițională în chineză a unui roman vizual Ren'Py, adesea 80% din efort se pierde cu **erori de extragere, traduceri automate care rup imersiunea, refacerea lucrului după actualizări și blocări la export**. Instrumentul regândește întregul proces de localizare pornind de la aceste probleme concrete.

| Coșmarurile localizării tradiționale a jocurilor Ren'Py în chineză | Cum le rezolvă instrumentul de traducere pentru jocuri Ren'Py |
| :--- | :--- |
| **Coșmarul extragerii și al configurării mediului**<br>Arhive `.rpa`, fișiere `.rpyc` fără cod sursă și versiuni incompatibile ale SDK-ului Ren'Py 7.x și 8.x | **Creați un proiect cu un clic alegând un dosar sau trăgând o arhivă zip**. Instrumentul detectează versiunea motorului, descarcă mai întâi SDK-ul corespunzător și extrage și decompilează automat fișierele. Este gata de utilizare. |
| **Traducere automată incoerentă, care rupe imersiunea**<br>Nume traduse la întâmplare, termeni proprii traduși diferit și personaje care vorbesc toate la fel | **Traducere atentă cu AI și context**. Un singur apel traduce numele și creează profiluri pentru personalitatea și ticurile verbale ale personajelor. Glosarul se completează automat și este inclus cu precizie pe loturi, cu un consum mai mic de tokenuri. |
| **Texte rămase netraduse și blocări ale motorului la export**<br>Butoanele care nu sunt încadrate în `_()` în codul sursă rămân netraduse, semnele `%` fără escape provoacă erori, iar fonturile englezești fixate în cod afișează pătrățele. | **Scanare a textelor încorporate și împachetare cu remediere automată la compilare**. Scanează local codul sursă, oferă revizuire opțională cu AI, aplică automat escape semnelor `%` izolate și înlocuiește fonturile utilizate pentru traduceri. La export, validează prin SDK și încearcă să corecteze erorile de compilare. |
| **O actualizare a jocului zădărnicește întreaga localizare**<br>Când autorul publică o versiune nouă, este greu să transferați și să realiniați zeci de mii de traduceri vechi. | **Actualizați versiunea în același loc cu un clic**. Preia traducerile când originalul coincide exact, precompletează propozițiile puțin modificate prin potrivire aproximativă și creează un tabel pentru revizuire. Dacă actualizarea eșuează sau este anulată, revine automat la versiunea anterioară. |
| **Traducerea a mii de replici în loturi consumă timp, iar închiderea ferestrei întrerupe sarcina**<br>Închiderea interfeței oprește sarcina, nu e nimeni să urmărească API-ul la jumătate de preț noaptea și e greu să delegați operațiile unui asistent AI. | **Trei interfețe cu serviciu persistent, sarcini programate și conectare directă prin MCP**. Zona de notificare, fereastra desktop și WebUI folosesc un serviciu independent în fundal. Puteți programa loturi care trec de miezul nopții și conecta Claude Code sau Cursor pentru operare directă. |

---

## Prezentarea funcțiilor principale

La crearea unui proiect puteți alege una dintre 41 de limbi țintă, inclusiv chineza simplificată și tradițională. Fiecare proiect are o singură țintă fixă. Din copia de rezervă a jocului original puteți crea separat mai multe traduceri ale aceluiași joc. Interfața poate prelua limba sistemului sau poate fi schimbată manual. Prompturile încarcă regulile potrivite limbii interfeței și țintei proiectului. Șabloanele personalizate mai vechi pot fi verificate și păstrate la prima utilizare.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Cele cinci funcții principale" width="100%">
  </picture>
</div>

<br>

### Harta ramificațiilor narative și harta relațiilor dintre personaje (experimentale)

Pe lângă procesul principal de traducere și export, sunt disponibile două vizualizări auxiliare pentru romane vizuale ample.

- **Harta ramificațiilor narative**. Analizează static scripturile jocului (opțiuni de meniu, salturi, apeluri și reconstruirea statică a salturilor dinamice), iar AI rezumă fiecare scenă. Fișele scenelor includ miniaturi și culori pentru progres (`verde=completă` / `galben=parțială` / `gri=netradusă`). Puteți sări la finaluri, extinde automat traseele găsite la căutare, filtra după fișier și actualiza incremental.
- **Harta relațiilor dintre personaje**. AI citește toate replicile pentru a deduce facțiunile și relațiile. Puteți filtra după facțiune, afișa sau ascunde legăturile dintre personaje care apar împreună și adăuga, șterge ori modifica relații manual. Recalcularea cu AI păstrează relațiile manuale. Fișele afișează portrete extrase din ilustrațiile personajelor și lista de relații.
- **Randare cu motorul (experimentală)**. În mod implicit, miniaturile și ilustrațiile personajelor sunt compuse cu Pillow. Activarea opțiunii execută codul jocului. Folosiți-o doar cu jocuri de încredere. Programul folosește apoi motorul Ren'Py al jocului pentru a reda și randa într-un mediu izolat. Acceptă animații ATL reale, ilustrații ale personajelor pe straturi cu layeredimage și imagini CG.

> [!WARNING]
> **Despre funcțiile experimentale**. Harta narativă combină analiza statică a scripturilor cu rezumate realizate de AI, iar harta relațiilor este dedusă de AI din replici. **Funcțiile nu au fost validate complet și nu este garantat că reproduc întocmai intriga sau relațiile reale din joc**. Sunt oferite orientativ și nu afectează procesul principal de traducere și export.
> Randarea cu motorul este o funcție deosebit de experimentală. În jocurile cu inițializare foarte personalizată, randarea poate eșua sau rămâne incompletă. Eșecurile sunt semnalate explicit, fără revenire silențioasă la altă metodă. Puteți dezactiva opțiunea oricând pentru a reveni la compunerea cu Pillow.

<details>
<summary><b>📋 Extindeți lista completă a funcțiilor (gestionarea proiectelor, revizuirea traducerilor, modele AI și diagnosticarea sarcinilor)</b></summary>

<br>

- **Gestionarea proiectelor**
  - Din biblioteca de proiecte de pe pagina Acasă poți deschide mai multe proiecte simultan și lucra la fiecare într-o filă separată.
  - Proiectele folosesc implicit modelul global. Puteți alege altă configurație în secțiunea „Mod de traducere” a proiectului. Dacă o ștergeți, selectați alta înainte de a trimite cereri noi.
  - Trageți fila proiectului pe bara de file a altei ferestre pentru a o muta acolo. Fereastra secundară se închide automat când mutați sau închideți ultima filă. Trageți o filă în afara ferestrei pentru a deschide alta. Ciornele locale se salvează automat. Alegeți Salvare pentru a aplica modificările în proiect.
  - Înainte de a actualiza, redenumi sau șterge un proiect, salvează modificările și închide fila proiectului.
  - Creați un proiect cu un clic din dosarul jocului sau dintr-o arhivă zip, cu extragerea automată a fișierelor `.rpa` și decompilarea fișierelor `.rpyc`. Doar jocurile care conțin exclusiv rpyc necesită `unrpyc`.
  - Detectează automat motoarele Ren'Py 8.x și 7.x și alege versiunea exactă a SDK-ului. Dacă lipsește, o descarcă. Dacă versiunea exactă nu este disponibilă, revine la una din aceeași versiune majoră și consemnează acest lucru în jurnal.
  - Detectează automat traducerile în limba țintă incluse în joc și afișează opțiuni pentru a evita reimportarea lor împreună cu șabloanele SDK-ului.
  - Exportă și importă proiecte întregi și reutilizează traduceri între proiecte cu aceeași limbă țintă, potrivind textul original. Conflictele se compară intrare cu intrare.
- **Traducerea numelor și analiza personajelor**
  - Extrage automat definițiile personajelor, inclusiv `DynamicCharacter` și substituenții pentru numele pe care jucătorul le poate schimba.
  - Dacă este identificat numele implicit folosit pentru câmpul gol, se traduce doar acesta. Numele introduse de jucător rămân neschimbate.
  - Un singur apel la AI traduce numele și analizează personalitatea, stilul de vorbire și sugestiile de traducere. Replicile prea lungi sunt împărțite automat, iar dimensiunea loturilor se calculează dinamic după fereastra de context a modelului.
- **Traducerea atentă și revizuirea șirurilor și dialogurilor**
  - Căutare, filtre de stare (toate, netraduse, traduse sau eșuate), paginare, sortare și filtrare după personaj.
  - Rafinați traducerile într-un editor multirând, verificați în previzualizare domeniul filtrat și înlocuiți texte în lot. Goliți cu un clic mai multe intrări selectate sau o singură intrare din rând pentru a le readuce la starea netradus.
  - Traduceți o intrare, elementele bifate, pagina curentă, toate intrările netraduse, filtrul curent sau personaje alese, printre alte opțiuni. Confirmați înainte de pornire și opriți oricând.
  - Treceți cu un clic între trei moduri de traducere (detaliat, cu toate funcțiile, simplificat, cu termeni, nume și sugestii, și exclusiv pe loturi) și reglați cinci opțiuni de context.
  - Scrieți un ghid de stil sau generați-l cu AI pe baza unui eșantion de replici. Adăugați, ștergeți și modificați termenii din glosar în interfață, verificați sursa textului și filtrați-i după modul de adăugare.
  - La extragerea textelor încorporate, puteți urmări cum ajung textele fixe în interfață pentru afișare și le puteți verifica în contextul codului sursă. După confirmare, acestea sunt adăugate în tabelul de traducere.
- **Exportul jocului**
  - Completează cu un clic traducerile dialogurilor și șirurilor, scrie blocurile `translate python` pentru suprascrierea numelor și adaugă fonturi pentru textele traduse, inclusiv `font_replacement_map`, și o opțiune de alegere a limbii.
  - Tratează automat capcanele formatării cu `%` în Ren'Py. Aplică escape semnelor `%` izolate și păstrează `strftime` și `%(name)s`.
  - Elimină automat fișierele `.rpy` rezultate din decompilare, astfel încât pachetul exportat să ruleze codul de octeți original al jocului. Pentru proiectele vechi fără copie de rezervă, indică explicit recompilarea codului de octeți cu SDK-ul.
- **Configurarea modelelor AI**
  - Acceptă interfețe compatibile cu OpenAI și protocoale precum Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go și altele). Puteți schimba configurația oricând, cu efect imediat și fără întreruperea sarcinii curente. Include butonul „Testează conexiunea”.
  - Control al raționamentului cu trei stări (valoare implicită, activat sau dezactivat), compatibil cu parametri thinking de același format din DeepSeek V4, GLM, Doubao și altele. Dacă temperatura rămâne necompletată, parametrul nu este trimis.
  - Pentru OpenCode Go (`opencode.ai`), inserează automat antetul stabil de sesiune `x-opencode-session`.
  - Poți schimba tema din bara de file. În Preferințe găsești opțiunile „Despre” și „Verifică actualizările”. Aplicația caută actualizări pe GitHub Releases la cerere sau automat, în fundal, la pornire.
- **Sistemul de sarcini și diagnosticare**
  - Aplicația salvează starea sarcinilor lungi din fundal, afișează jurnale SSE în timp real și marchează sarcinile în curs cu o insignă. La reîncărcare sau repornire, reconectarea și reluarea evenimentelor sunt automate.
  - Deschide Centrul de sarcini din bara laterală a paginii Acasă. În proiect, deschide Centrul de sarcini din bara de sus. Bara laterală a proiectului nu are această opțiune. Activitățile din fundal continuă când revii la pagina Acasă sau închizi fila unui proiect.
  - Jurnalul de sub bara de progres afișează etapele, loturile și rezultatele cu marcaje de timp. Aplicația respinge sarcinile noi și modificările obișnuite care intră în conflict cu o sarcină în curs. În timp ce modelul traduce, puteți salva manual traducerile. Operațiile distructive, cum ar fi ștergerea în bloc a traducerilor vizate, sunt blocate. Încercați din nou după încheierea sarcinii curente.
  - Puteți programa 15 tipuri de sarcini. Scanarea automată a textului încorporat folosește doar reguli locale, fără a apela modelul sau a cere confirmare. Se verifică doar copia de rezervă a jocului original deja asociată proiectului țintă.
  - Sarcinile interactive pot fi suspendate în așteptarea confirmării, de exemplu la detectarea unei traduceri existente sau la revizuirea textelor încorporate. Dialogul se redeschide automat după reîncărcarea paginii.
  - Traducerea poate fi oprită după lotul curent sau întreruptă imediat. Reîncercarea completează numai intrările rămase în domeniul care poate fi confirmat pentru sarcina inițială.
  - Dacă fluxul de răspuns se întrerupe la traducerea în lot a dialogurilor sau a interfeței, aplicația reîncearcă automat. Fiecare cerere are cel mult 3 încercări în total și poate fi taxată de mai multe ori. Sarcina se oprește dacă expiră timpul de așteptare pentru începutul sau continuarea răspunsului.
  - Statisticile de utilizare arată tendințe după model, tip de token și proiect, acceptă tarife pe intervale orare și permit recalcularea costurilor istorice. Detaliile pot fi consultate în jurnalul cererilor. Jurnalul aplicației poate fi filtrat după cuvânt-cheie, nivel și modul și este păstrat implicit timp de 30 de zile.
  - **Acasă → Setări → Statistici de utilizare → Cote și bugete · Doar acces local** Alerta de buget doar te anunță. Bugetul strict blochează solicitările dacă soldul este insuficient, lipsesc tarifele sau plafonul de facturare nu este verificat.

</details>

---

## Localizare în chineză în cinci pași

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Flux de localizare în chineză complet automatizat în cinci pași" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Pentru prezentarea detaliată a interfeței, reglarea parametrilor, revizuirea textelor încorporate și configurarea clientului MCP, consultați [**Ghidul de utilizare**](guide.md) complet și ilustrat.

---

## Pornire rapidă

### 1. Descărcare și instalare

Accesați [**pagina Releases**](https://github.com/yschdxm/renpy-translator/releases) pentru a descărca programul de instalare sau versiunea portabilă pentru sistemul dumneavoastră.

| Platformă | Format recomandat | Descriere |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Programul de instalare nu cere privilegii de administrator și include mediul de decompilare. Versiunea portabilă se poate folosi imediat după extragere. |
| **macOS** | `*.dmg` | Pachet nativ `.app` (arhitectura este indicată în pachetul publicat) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Disponibil pentru `x86_64` și `ARM64` |

### 2. Primii pași în trei etape

În pagina Acasă poți gestiona proiectele, configura modelele și consulta statisticile de utilizare și jurnalul aplicației.

1. **Porniți aplicația**. După pornire rămâne în zona de notificare. Faceți clic dreapta pe pictogramă și alegeți `Deschide interfața` / `Deschide în browser` / `Oprește serviciul`. Adresa implicită a WebUI este `http://localhost:7861`. **Preferințe → Serviciu LAN** · Dezactivat implicit. După activare, conectează-te prin HTTPS.
   În mod implicit, serviciul local încearcă mai întâi portul 7861, iar serviciul LAN, portul 7862. Dacă portul preferat este ocupat sau rezervat de sistem, serviciul alege automat un port liber și afișează atât adresa preferată, cât și adresa folosită efectiv. Setările rămân neschimbate. La următoarea pornire, serviciul va încerca din nou mai întâi portul preferat.
   Verifică adresa HTTPS actuală în setările serviciului LAN. MCP folosește portul pe care ascultă efectiv serviciul local. Dacă adresa se schimbă, copiază cu un clic noul URL MCP din setări și actualizează-l în clienții externi.
2. **Configurați modelul AI**. În Configurarea modelului, adăugați un furnizor sau o interfață personalizată compatibilă cu OpenAI (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go și altele), verificați fereastra de context și lungimea maximă a ieșirii, apăsați Testare conexiune, apoi salvați și activați.
3. **Importați jocul și începeți traducerea**. În Gestionarea proiectelor, selectați dosarul jocului, trageți o arhivă `.zip` sau folosiți o copie de rezervă a jocului original și alegeți limba țintă. La crearea proiectului, SDK-ul Ren'Py corespunzător se descarcă dacă este necesar. Îl puteți descărca și în prealabil din Configurarea căilor.

<details>
<summary><b>📁 Migrarea dosarului de date și dependențele pentru decompilarea jocurilor cu rpyc și fără surse</b></summary>

<br>

#### Directorul de date
- **Versiunea portabilă**. Dacă nu există o cale personalizată și directorul permite scrierea, datele sunt stocate implicit lângă executabil. Înainte de actualizare, verificați calea efectivă, opriți serviciul și salvați separat o copie de rezervă completă.
- **Versiunea instalată**. Expertul Windows folosește implicit `%LOCALAPPDATA%\renpy-translator`. Puteți alege altă cale în expert sau în Configurarea căilor → Directorul de date în aplicație. Înaintea migrării din aplicație, plasați copia de rezervă în afara directoarelor de date vechi și noi și a directorului de instalare. La rularea repetată a programului de instalare este detectată versiunea existentă și permite **actualizarea pe loc, în aceeași cale**, cu păstrarea directorului de date, sau o instalare nouă. Poți alege limba de instalare. Prima dată se propune limba de afișare din Windows sau engleza dacă aceasta nu este disponibilă. Actualizările propun ultima alegere, iar dezinstalarea folosește limba de instalare. În Windows, dezinstalarea păstrează datele în mod implicit. În modul interactiv, poți confirma ștergerea datelor aplicației din folderul afișat, inclusiv a proiectelor și a copiilor de rezervă locale. Dezinstalarea silențioasă păstrează întotdeauna datele.

#### Dependențe pentru decompilare (doar pentru jocurile care au rpyc și nu au cod sursă)
- Programul de instalare Windows și ZIP-ul portabil includ `unrpyc` și `python-embed`. Componentele sunt folosite numai când se detectează fișiere `.rpyc` fără codul sursă corespunzător.
- În mediul de dezvoltare sau în versiuni portabile Windows mai vechi fără componente, descărcați codul sursă [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), extrageți-l și redenumiți dosarul în `tools/unrpyc/`. În mediul împachetat extrageți suplimentar [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) în `tools/python-embed/`. Dacă nu sunt configurate și jocul conține doar rpyc, aplicația arată la crearea proiectului cum se instalează componentele.

</details>

---

## Dezvoltare și arhitectură tehnică

Înainte de a contribui, citiți [ghidul de dezvoltare](../../CONTRIBUTING.md). Cuprinde pornirea izolată, rolul dosarelor, [frontendul și interfața](../../contributing/ui.md), [matricea de testare](../../contributing/testing.md) și [commituri și lansări](../../contributing/delivery.md).

**Tehnologii**. Backend cu `FastAPI + SSE + SQLite (Python 3.12)`, frontend cu `Vue 3 + TypeScript + Naive UI + Pinia` și trei interfețe (zona de notificare, fereastra desktop și WebUI în browser) cu `pywebview + pystray`.

<details>
<summary><b>🛠️ Rularea din surse și testarea</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Moduri de rulare** (WebUI folosește implicit `http://localhost:7861`, modificabil prin variabila de mediu `PORT`. După modificarea frontendului, reveniți în `web/` și rulați din nou `npm run build`).

```bash
uv run python run.py              # Modul zonă de notificare (implicit, deschide automat interfața și include consola de jurnale în dezvoltare)
uv run python run.py --mode gui   # Doar fereastra desktop (închiderea ferestrei oprește interfața, iar serviciul rămâne în fundal)
uv run python run.py --mode web   # Deschide doar browserul
uv run python run.py --mode server # Serviciu în prim-plan (pentru depanare)
uv run python run.py --mode stop  # Oprește serviciul din fundal
```

**Rularea testelor**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Împachetare multiplatformă și lansare prin CI</b></summary>

<br>

PyInstaller nu acceptă compilare încrucișată. GitHub Actions (`.github/workflows/build.yml`) construiește automat pachetele din matricea de platforme la trimiterea unei etichete `v*` sau la declanșarea manuală.

```text
renpy-translator-setup-<ver>-windows.exe          Program de instalare Windows (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows fără instalare
renpy-translator-<ver>-macos.dmg                  macOS (pachet .app, cu arhitectura indicată în pachetul publicat)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu (x86_64)
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu (ARM64)
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE (x86_64)
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE (ARM64)
renpy-translator-<ver>-linux-x86_64.AppImage      Linux universal fără instalare (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Linux universal fără instalare (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Linux portabil (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Linux portabil (ARM64)
```

> Numărul versiunii este preluat automat din etichetă (de exemplu, trimiterea etichetei `v0.3.0` produce `0.3.0`). Buildurile de test declanșate manual folosesc `dev` ca substituent.

**Build local (Windows)**

Pregătiți `staging/tools/unrpyc` și `staging/tools/python-embed` într-un spațiu de build curat. Nu împachetați dintr-un dosar portabil cu proiecte, configurații sau jurnale ale utilizatorilor. Creați întâi programul de instalare, apoi includeți componentele de analiză în ZIP-ul portabil. Pentru toate dependențele și pașii multiplatformă, consultați [fluxul de build](../../.github/workflows/build.yml).

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Dependențele ferestrei desktop pe Linux**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (pachetele `.deb` și `.rpm` le declară pentru instalare automată. Dacă lipsesc, puteți folosi serviciul în prim-plan și browserul).

</details>

<details>
<summary><b>🏗️ Proiectarea de bază, arborele de dosare și schema tabelelor</b></summary>

<br>

#### Proiectarea de bază
- **Separarea frontendului de backend** · FastAPI REST + SSE. Fiecare fereastră folosește o conexiune SSE pentru a afișa în timp real progresul și răspunsurile modelului. La reconectare se recuperează evenimentele salvate fără a retrimite cererile către model.
- **Serviciu persistent în zona de notificare**. Serviciul, fereastra desktop și browserul rulează în procese independente. Sarcinile continuă în fundal chiar dacă se închid toate interfețele.
- **Persistența sarcinilor**. Sarcinile și fluxurile de evenimente se salvează în `data/app.db` și se redau automat la reconectare după reîncărcare. Sarcinile incompatibile nu pot rula simultan. Stările de anulare sunt normalizate pentru ca `cancelled` să nu fie marcat greșit drept `failed`.
- **Izolare SQLite**. Fiecare proiect are propriul `project.db`. Modul WAL și o blocare reentrantă per instanță serializează citirile și scrierile concurente. Traducerile se salvează una câte una.
- **Diagnosticarea erorilor**. Interfața semnalează erorile, jurnalul aplicației înregistrează contextul cu date sensibile mascate și se poate exporta un pachet de diagnostic la cerere.
- **Determinarea directorului rădăcină pentru date**. Prioritatea `rt_home`: `RT_HOME` → indicatorul platformei → indicatorul de lângă program → dosarul portabil cu drept de scriere sau dosarul de date al platformei.

#### Structura proiectului

```text
renpy-translator/
├── run.py                     # Punct unic de intrare (tray/gui/web/server/stop)
├── renpy-translator.spec      # Configurație de împachetare PyInstaller (cu comentarii despre lista de încărcare la cerere)
├── installer/                 # Script Inno, spec RPM, desktop și generarea pictogramelor
├── .github/workflows/         # Build CI multiplatformă (testele de bază includ verificarea health/deep a dependențelor încărcate la cerere)
├── tests/                     # Teste pytest (remediere la export, reîncercarea loturilor și verificări înainte de migrare)
├── server/                    # Backend FastAPI
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Istoric, progres, confirmare, anulare și excludere reciprocă
│   ├── mcp_service/           # Strat de integrare MCP (Streamable HTTP @ /mcp cu setul selectat sau complet de instrumente)
│   └── api/                   # Rute REST (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend Vue 3 + Vite + TS + Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Nucleu de logică pură, independent de interfață
│   ├── db/                    # Baza de date a proiectelor (tabele de bază și depozite de conținut, personaje, termeni, texte încorporate, actualizări, hărți și altele)
│   ├── database.py            # Fațada pachetului db (from db import ProjectDatabase)
│   ├── translator.py          # Fațada de traducere cu AI (loturi, intrări individuale, nume și analize)
│   ├── llm_client.py          # Client compatibil cu OpenAI (reîncercări și clasificarea erorilor)
│   ├── prompts.py / prompt_data.py   # Șabloane de prompt și date statice de referință
│   ├── token_budget.py        # Calcul unificat al bugetului de tokenuri (loturi, context și limită de ieșire)
│   ├── translation_service.py # Orchestrarea traducerii (împărțire pe loturi, context și salvare în baza de date)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Analiza statică a fluxului narativ (ramificații, scene și reconstruirea salturilor dinamice, experimentală)
│   ├── scene_builder.py / scene_composer.py   # Construirea hărții narative și compunerea miniaturilor de scene cu Pillow
│   ├── render_sandbox.py      # Mediu izolat pentru randarea cu motorul Ren'Py (deosebit de experimental)
│   ├── ai_screener.py         # Verificarea cu AI a textelor încorporate
│   ├── source_tree.py         # Cache al arborelui de surse (reutilizare I/O între preselecție și evaluarea detaliată)
│   ├── embedded_strings.py    # Extragerea și marcarea textelor încorporate
│   ├── rt_home.py             # Determinarea directorului rădăcină pentru date
│   ├── proc_registry.py       # Registrul subproceselor (închide întregul arbore de procese la ieșire pentru a evita procesele orfane)
│   ├── services/              # Stratul de servicii (crearea proiectelor, actualizare, export, nume, texte încorporate, hartă narativă și relații, cu orchestrare comună în game_pipeline)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Datele utilizatorului (în afara controlului versiunilor)
```

#### Schema tabelelor bazei de date

| Tabel | Descriere |
| :--- | :--- |
| `project_meta` | Metadatele proiectului (perechi cheie-valoare) |
| `dialogues` | Traduceri de dialog (inclusiv apartenența la label) |
| `ui_texts` | Traduceri ale șirurilor interfeței |
| `characters` | Informații despre personaje (nume, profiluri și număr de replici, cu `id` drept cheie primară) |
| `glossary` | Glosar |
| `embedded_candidates` | Candidați la texte încorporate (evaluările AI sunt salvate) |
| `story_nodes` / `story_edges` | Noduri de scenă și legături de salt din harta narativă (experimental) |
| `story_scenes` / `story_scene_edges` | Fișe de scenă, miniaturi candidate și asocierile acestora (experimental) |
| `char_relations` / `char_avatars` | Relații și portrete ale personajelor (experimental) |
| `data/app.db: jobs / job_events / settings` | Sarcini, fluxuri de evenimente și setări globale |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Sarcini programate, urme ale apelurilor LLM și utilizare zilnică |

</details>

---

## Mulțumiri, licențe și declarație de conformitate

Proiectul este lansat sub **licența MIT** (vedeți [LICENSE](../../LICENSE)). Mulțumiri în special următoarelor proiecte cu sursă deschisă.

- **[Ren'Py](https://github.com/renpy/renpy)** ([site oficial](https://www.renpy.org/)). Instrumentul folosește SDK-ul acestuia pentru a genera șabloane de traducere și motorul său pentru a rula jocurile exportate. Licența predominantă este MIT, iar unele componente sunt sub LGPL. Drepturile de autor aparțin lui Tom Rothamel și contributorilor. Instrumentul nu distribuie SDK-ul și îndrumă utilizatorii să îl descarce de pe site-ul oficial.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. Decompilator pentru `.rpyc` (licența MIT, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Pachetul de distribuție cuprinde textul integral al licenței în `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (licența PSF, `tools/python-embed/LICENSE.txt`). Este inclus doar în pachetele Windows pentru subprocesele de decompilare în mediul împachetat.

> [!CAUTION]
> **Înainte de utilizare, verificați următoarele condiții**
> 1. Instrumentul este destinat exclusiv **învățării, cercetării și uzului personal**. Traduceți numai jocuri asupra cărora dețineți drepturi legale sau pentru care aveți autorizarea expresă a autorului original. Nu îl folosiți pentru distribuire cu încălcarea drepturilor sau în scopuri comerciale.
> 2. Se recomandă să faceți o copie de rezervă a fișierelor originale ale jocului înainte de traducere sau de actualizarea versiunii.
> 3. Prin utilizarea instrumentului declarați că ați citit și acceptat integral declarația de declinare a răspunderii de mai jos și vă asumați răspunderea juridică și pentru utilizare.

<details>
<summary><b>📜 Extindeți declarația completă de declinare a răspunderii (9 clauze juridice integrale)</b></summary>

<br>

#### 1. Scopul instrumentului
Acest instrument (Instrument de traducere pentru jocuri Ren'Py) este destinat exclusiv **învățării, cercetării și uzului personal**. Este conceput să ajute la traducerea jocurilor **asupra cărora utilizatorii dețin drepturi legale** sau **pentru care au primit autorizare expresă de la autorul original**.

#### 2. Răspunderea utilizatorului
Utilizatorii instrumentului au următoarele obligații.
- **Respectați legile și reglementările locale**. Asigurați-vă că utilizarea este conformă cu legile și reglementările din țara sau regiunea dumneavoastră.
- **Respectați proprietatea intelectuală**. Traduceți numai jocuri asupra cărora dețineți drepturi legale sau pentru care aveți autorizare.
- **Obțineți autorizare legală**. Înainte de a traduce un joc, asigurați-vă că ați primit autorizarea expresă a autorului original sau a titularului drepturilor.
- **Asumați-vă răspunderea pentru utilizare**. Utilizatorul răspunde integral pentru toate consecințele utilizării instrumentului.

#### 3. Conformitatea juridică
Țările și regiunile pot avea dispoziții diferite în următoarele domenii.
- **Drepturi de autor**. Dreptul de traducere face parte din dreptul de autor, iar traducerea fără autorizare poate constitui o încălcare.
- **Reglementarea conținutului**. Fiecare țară are reguli diferite privind difuzarea conținutului digital.
- **Drepturi de autor în mediul digital**. Legi precum DMCA au prevederi speciale pentru conținutul digital.
- **Controlul exporturilor**. Anumite tipuri de conținut pot face obiectul unor restricții de export.

**Utilizatorul are obligația de a cunoaște și respecta legile și reglementările din regiunea sa.**

#### 4. Exonerarea dezvoltatorului
Dezvoltatorul acestui instrument
- **Nu produce, nu stochează și nu difuzează** conținut al niciunui joc.
- **Nu încurajează și nu susține nicio formă de încălcare a drepturilor.**
- **Nu își asumă nicio răspundere juridică pentru modul în care utilizatorii folosesc instrumentul.**
- **Nu răspunde de nicio pierdere directă sau indirectă cauzată de utilizarea instrumentului.**
- **Își rezervă dreptul de a modifica, actualiza sau retrage instrumentul în orice moment.**

#### 5. Mențiune privind drepturile de autor
- Drepturile de autor asupra motorului Ren'Py aparțin [Tom Rothamel](https://www.renpy.org/).
- Instrumentul servește numai ca ajutor la traducere și nu deține drepturi de autor asupra niciunui joc.
- Drepturile de autor asupra jocurilor traduse aparțin autorilor originali.
- Utilizatorii trebuie să respecte proprietatea intelectuală și munca autorilor originali.

#### 6. Utilizări interzise
Este strict interzisă folosirea instrumentului pentru următoarele activități.
- Traducerea fără autorizare a operelor protejate prin drepturi de autor
- Distribuirea traducerilor neautorizate
- Încălcarea drepturilor de proprietate intelectuală ale altor persoane
- Difuzarea conținutului ilegal
- Săvârșirea oricărei fapte ilegale

#### 7. Declinarea răspunderii
**Instrumentul este furnizat „ca atare”, fără garanții exprese sau implicite. Dezvoltatorul nu răspunde în nicio împrejurare pentru următoarele.**
- Daune directe, indirecte, incidentale, speciale, punitive sau consecutive
- Consecințele încălcării legilor locale
- Pretențiile rezultate din încălcarea drepturilor de autor

#### 8. Acceptarea prin utilizare
Prin utilizarea instrumentului declarați următoarele.
- Ați citit, înțeles și acceptat toate clauzele acestei declarații.
- Confirmați că utilizarea instrumentului este permisă în regiunea dumneavoastră.
- Vă angajați să respectați toate legile și reglementările aplicabile.

#### 9. Legea aplicabilă
Interpretarea și aplicarea acestei declarații sunt supuse legii din jurisdicția dezvoltatorului. Orice litigiu trebuie soluționat prin tratative amiabile.

*Ultima reamintire. Respectați munca dezvoltatorilor și susțineți jocurile legitime. Respectați legislația locală și proprietatea intelectuală. Instrumentul este destinat exclusiv învățării și cercetării. Nu îl folosiți în scopuri comerciale.*

</details>

---

## 💝 Susțineți dezvoltarea

Instrumentul este gratuit și cu sursă deschisă. Utilizarea modelelor terțe poate genera costuri. Dacă v-a economisit mult timp la localizarea jocurilor în chineză, lăsați o **Star** sau oferiți-i autorului o cafea prin una dintre opțiunile de mai jos. Fiecare contribuție se va regăsi în funcții noi și remedieri.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Lăsați o Star!" width="660">
</a>

<sub>🐳 Imaginea de susținere provine de la <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>, serviciul de imagini README al lui Whale Star care avansează automat în funcție de numărul de stele de pe GitHub. Adăugați una și în propriul depozit!</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Susțineți-mă pe Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Cod de încasare Alipay" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="Cod de încasare WeChat Pay" height="320"> |

</div>
