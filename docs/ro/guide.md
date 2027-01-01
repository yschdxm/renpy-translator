# Instrument de traducere Ren'Py · Ghid de utilizare

[README](README.md) · [简体中文](../使用说明.md) · [Versiuni publicate](https://github.com/yschdxm/renpy-translator/releases)

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

Un ZIP poate conține foldere, un alt ZIP cu jocul sau un APK cu fișierele RPA. Poți selecta și fișiere RPA separate împreună cu pachetul principal. Dacă sunt detectate mai multe jocuri sau platforme, extrage arhiva exterioară și alege o singură ediție.

Pachet original pentru platforma țintă, aceeași versiune (opțional) · ZIP / APK / XAPK / APKS

**Export**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimental)

Folosește instrumentul de traducere Ren'Py pentru a importa directorul sau arhiva ZIP a unui joc într-un proiect local, a verifica traducerile și a exporta o copie a jocului pe care o poți testa.

Importă numai jocuri din surse de încredere, pentru care ai permisiunea de prelucrare. Cererile către model pot conține textul original, traduceri și context și pot genera costuri. Încearcă mai întâi traducerea unui eșantion mic de text.

**Prima utilizare**　Alege limba aplicației din „Preferințe” și testează conexiunea în „Configurarea modelului”. Butonul „?” de lângă titlul paginii deschide capitolul corespunzător. Capturile de ecran indică locul comenzilor. Denumirile butoanelor sunt cele din interfața curentă.

Configurarea modelului → Proiect nou → Nume și personaje → Șiruri de interfață → Dialoguri → Configurarea fonturilor → Exportarea jocului

**Alte limbi · Languages**

[English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Configurarea modelului

Acasă → Setări → Configurarea modelului

![Configurarea modelului](../screenshots/07-settings.png)

Alege un furnizor sau o interfață personalizată compatibilă, completează cheia și ID-ul modelului și verifică fereastra de context și lungimea maximă de ieșire. Testează conexiunea, salvează și activează configurația.

Apasă „Obține lista de modele” pentru a citi online modelele disponibile în contul curent și a le adăuga în lista derulantă. Această operație citește numai catalogul de modele și nu trimite text de tradus. Platformele cu multe modele, precum SiliconFlow și OpenRouter, oferă o listă online din care poți alege. Dacă alegi „Interfață personalizată compatibilă cu OpenAI”, poți completa manual URL-ul de bază și ID-ul modelului, păstrând compatibilitatea cu gateway-uri speciale.

- **Fereastră de context** Capacitatea totală oferită efectiv de serviciul modelului (1 K = 1,024 Tokens, 1 M = 1,048,576 Tokens). Pentru modelele locale, completează valoarea încărcată efectiv.
- **Lungime maximă de ieșire** Numărul maxim de tokenuri de ieșire permis pentru o cerere, inclusiv consumul de gândire pe care furnizorul îl include în cotă. Este folosit pentru limita de generare și pentru împărțirea dinamică pe loturi.
- Conținutul gândirii intră în lungimea maximă de ieșire. Toate funcțiile de traducere și verificare folosesc această setare.

Setările avansate permit ajustarea temperaturii și a modului de gândire. Memoria cache explicită este oprită implicit și este disponibilă numai pentru anumite combinații de adrese de serviciu și modele. Scrierea sau stocarea în cache poate genera costuri.

După schimbarea furnizorului sau a modelului, verifică din nou capacitatea și prețurile unitare. Pentru configurațiile modelelor vechi, fereastra de context este convertită din K în tokenuri. În versiunile vechi, valoarea 1000 însemna că limita de ieșire nu era specificată. După actualizare, câmpul rămâne gol și trebuie completat conform capacității reale. Configurațiile noi permit introducerea explicită a valorii 1000.

Configurația activă se aplică tuturor proiectelor. Pentru SDK și directorul de date, consultă capitolul 2. Pentru integrarea MCP, consultă capitolul 16. Pentru statisticile de utilizare, consultă capitolul 19.

## 2. Configurarea căilor

![Configurarea căilor](../screenshots/11-paths.png)

### Ren'Py SDK

La crearea, actualizarea și exportul proiectelor, aplicația caută SDK-ul care corespunde exact versiunii motorului jocului și descarcă automat versiunea exactă lipsă. Dacă aceasta nu poate fi obținută, se folosește cea mai nouă versiune din aceeași versiune majoră, iar jurnalul sarcinii afișează un mesaj. SDK-ul este instalat în `tools/` din directorul de date.

### Directorul de date

Aici sunt păstrate proiectele, configurațiile, jurnalele, exporturile și alte date. Înainte de migrare, așteaptă încheierea sarcinilor, păstrează o copie completă separată și alege un director gol. Nu opri serviciul în timpul migrării. Schimbarea locației externe pentru copiile de rezervă ale jocurilor originale nu mută copiile existente.

Înainte de actualizarea aplicației, exportă pachetul proiectului, oprește serviciul din fundal și copiază întregul director de date. Păstrează separat copiile de rezervă externe ale jocurilor. Pentru revenirea la versiunea anterioară, deschide cu aplicația veche copia făcută înainte de actualizare și păstrează separat traducerile produse cu versiunea nouă.

> Înainte de migrare, păstrează o copie completă în afara ambelor directoare și rezervă spațiu pentru întreaga cantitate de date. Aplicația copiază și verifică mai întâi fișierele. Vechile copii identice sunt eliminate numai după reușita schimbării locației. Actualizarea aplicației nu necesită migrarea manuală a datelor.

## 3. Gestionarea proiectelor

![Gestionarea proiectelor](../screenshots/01-projects.png)

Înainte de a repara sau actualiza un proiect, salvează modificările și închide filele proiectului în toate ferestrele.

În pagina Acasă poți gestiona proiectele, configura modelele și consulta statisticile de utilizare și jurnalul aplicației. Din biblioteca de proiecte de pe pagina Acasă poți deschide mai multe proiecte simultan și lucra la fiecare într-o filă separată.

Apasă `Ctrl+Shift+M` pentru a deschide fila activă într-o fereastră separată sau `Ctrl+Shift+Alt+M` pentru a o readuce în fereastra principală. Dacă noua fereastră nu se deschide, fila inițială rămâne deschisă. Fila urmărește indicatorul mouse-ului când o tragi.

Proiectele folosesc implicit modelul global. Puteți alege altă configurație în secțiunea „Mod de traducere” a proiectului. Dacă o ștergeți, selectați alta înainte de a trimite cereri noi.

Trageți fila proiectului pe bara de file a altei ferestre pentru a o muta acolo. Fereastra secundară se închide automat când mutați sau închideți ultima filă. Trageți o filă în afara ferestrei pentru a deschide alta. Ciornele locale se salvează automat. Alegeți Salvare pentru a aplica modificările în proiect. În biblioteca de proiecte, alegeți Ciornă · Export pentru a recupera inclusiv ciornele păstrate la ștergerea unui proiect. Prin LAN, ciornele rămân doar în sesiunea curentă a browserului.

Pachetul proiectului păstrează activitatea de traducere. Copia de rezervă a jocului original este folosită pentru reparare sau pentru crearea altui proiect. Jocul exportat este destinat unei rulări de probă. Aceste trei componente nu se pot înlocui una pe alta.

### Proiect nou

![Proiect nou](../screenshots/08-new-project.png)

La crearea unui proiect, alege una dintre cele 41 de limbi țintă. Limba țintă implicită urmează limba interfeței și poate fi stabilită din preferințe. Pentru a traduce în altă limbă, creează un proiect separat din jocul original.

Alege directorul rădăcină al jocului original, care conține subdirectorul `game/`, o arhivă ZIP a jocului sau o copie de rezervă a jocului original. Pachetele de proiect existente pot fi importate în biblioteca de proiecte. La creare, aplicația extrage după necesar arhivele `.rpa`, folosește unrpyc pentru fișierele `.rpyc` al căror cod sursă lipsește, apoi generează șabloane de traducere cu Ren'Py SDK și le importă în SQLite. Pachetul de instalare pentru Windows include componentele de decompilare.

Dacă se găsește o traducere existentă în timpul creării sau actualizării unui proiect în fundal, fereastra de confirmare se deschide din nou.

La crearea sau actualizarea unui proiect, aplicația recunoaște denumirile alternative uzuale pentru toate cele 41 de limbi țintă. De exemplu, `chinese` și `schinese` indică chineza simplificată. Dacă „S-au găsit traduceri existente” afișează o singură traducere țintă identificată clar, alege **Importă traducerile existente**, **Șterge traducerea și tradu din nou** sau **Anulează**.

Dacă sunt mai multe, previzualizează-le, bifează traducerile dorite și apasă **Importă traducerile selectate**. Pentru variante regionale sau coduri necunoscute, confirmă că traducerea poate fi folosită pentru limba țintă curentă. Dacă nu există o potrivire clară, alege **Omite importul**. Dacă lipsesc comentariile cu textul original, aplicația recuperează traducerile replicilor care corespund șabloanelor jocului.

Ștergerea este disponibilă numai când dosarul aparține în mod clar traducerii țintă. Se elimină doar această traducere din copia jocului și se regenerează șabloanele. Jocul original, celelalte versiuni lingvistice și traducerile manuale din proiect rămân intacte. Nu se trimit automat cereri contra cost.

Corectarea limbii identificate pentru textul original nu schimbă limba țintă a traducerii. Actualizarea versiunii, repararea și importul pachetului proiectului păstrează ținta inițială a proiectului. Importul între proiecte funcționează numai pentru aceeași limbă țintă. Proiectele în chineza simplificată și cele în chineza tradițională nu pot importa direct unele din altele. Dacă un proiect vechi conține un nivel de traducere nerecunoscut, creează mai întâi o copie de rezervă, apoi verifică în panoul de limbă al proiectului limba traducerilor existente. Confirmarea nu convertește traducerile existente.

### Copii de rezervă ale jocului

„Backupul jocului” păstrează fișierele originale ale jocului dinaintea prelucrării. „Exportă pachetul proiectului” salvează proiectul de traducere. Copia de rezervă a jocului original nu este inclusă în pachetul exportat.

La crearea și actualizarea proiectului, poți activa sau dezactiva separat crearea copiei de rezervă. Copia folosește un ZIP necomprimat, de aproximativ dimensiunea jocului original. Încărcarea unei arhive ZIP necesită în plus spațiu temporar pentru extragere.

Locația implicită este `backups/originals` din directorul de date. Poți alege un director extern. Schimbarea locației nu mută copiile externe existente.

Aceeași arhivă este păstrată o singură dată. Dacă crearea sau actualizarea proiectului nu s-a încheiat, copiile de rezervă finalizate pot fi găsite în „Neasociate”.

- Pentru proiectele vechi, apasă „Creează o copie de rezervă pentru proiect”, selectează proiectul și furnizează directorul sau arhiva ZIP a jocului original de aceeași versiune.
- „Repară proiectul” selectează mai întâi copia de rezervă asociată și verifică suma SHA-256 înainte de utilizare. Poți alege și „Creează proiect din backup”. La verificarea și extragerea copiei de rezervă se afișează volumul procesat și cel total.
- Ștergerea unui proiect păstrează copia de rezervă a jocului original. Implicit se păstrează ultimele două versiuni istorice, iar cele mai vechi sunt marcate ca „Istoric ce poate fi eliminat”. Înainte de curățare, verifică toate proiectele asociate, bifează copiile și confirmă ștergerea. Eliminarea unei copii de rezervă a jocului original nu șterge traducerile.
- Dacă verificarea copiei de rezervă eșuează, poți furniza din nou jocul original. Dacă sursa copiei conține legături simbolice sau joncțiuni de directoare, păstrează singur fișierele originale și dezactivează crearea copiei pentru această operație.

### Gestionarea proiectelor

Activitățile din fundal continuă când revii la pagina Acasă sau închizi fila unui proiect. Înainte de a actualiza, redenumi sau șterge un proiect, salvează modificările și închide fila proiectului.

| Buton | Descriere |
|---|---|
| Deschide | Deschide proiectul într-o filă separată sau trece la fila lui dacă este deja deschisă |
| Redenumește | Schimbă numele proiectului, păstrând limba țintă. |
| Actualizează versiunea | Actualizează proiectul pe loc când apare o versiune nouă a jocului, conform capitolului 12. |
| Repară proiectul | Reîmprospătează proiectele vechi cu jocul original după actualizarea aplicației, păstrând datele de traducere existente. |
| Exportă | Exportă pachetul proiectului pentru copiere de rezervă sau migrare. Pe alt computer, folosește „Importă proiectul”. |
| Elimină | Șterge datele proiectului, fără a afecta jocul original. |

## 4. Nume și personaje

![Nume și personaje](../screenshots/02-names.png)

Traducerea numelor și analiza personajelor folosesc termenii proiectului extrași din dialoguri și din interfață. Se exclude doar referința integrată pentru șirurile de interfață.

Poți completa treptat numele și analizele personajelor. Nu este necesar să finalizezi analiza tuturor personajelor înainte de traducere. Se recomandă să stabilești mai întâi numele traduse ale personajelor principale, pentru a reduce neconcordanțele.

- **Procesează personajele pe loturi**　Bifează personajele de procesat, apasă „Tradu selecția (număr de persoane)” în partea de sus și alege traducere și analiză, numai traducerea numelor sau numai analiză. Caseta din antet schimbă numai selecția paginii curente, iar meniul alăturat permite „Selectează toate rezultatele filtrului”. Personajele fără nume afișat nu pot fi bifate. Schimbarea paginii păstrează selecția, iar modificarea căutării sau a filtrului o șterge. Apasă „Anulează selecția” sau Esc pentru a reveni la toate opțiunile meniului. Operațiile în lot completează numai informațiile lipsă. Numele traduse completate, setările de păstrare a numelui original și profilurile existente se păstrează.

- **Golește numele traduse**　Golește numele traduse ale personajelor selectate, inclusiv cele introduse manual. Setarea pentru păstrarea numelui original, analizele și traducerile existente ale dialogurilor rămân neschimbate.
- **Golește analiza**　Golește profilurile de analiză ale personajelor selectate. Numele traduse și traducerile existente ale dialogurilor rămân neschimbate.

Selectează toți membrii grupului de personaje cu același nume înainte de a goli numele traduse.

**Posibilă notă**　Filtrează numele salvate pentru a verifica explicațiile variabilelor. Numele noi marcate nu se salvează și traducerea nu se repetă automat.

**Verificarea traducerii**　În „Nume și personaje”, „Șiruri de interfață” și „Dialoguri” se verifică doar intrările traduse. „Prezentare” arată câte intrări necesită atenție. Corectează și salvează traducerea. Poți ignora avertismentele și mesajele informative, dar nu și erorile. Verificarea se repetă când se schimbă originalul sau traducerea. Selectează intrările și confirmă „Retraducere cu AI”. Se generează doar o schiță. Se pot aplica taxe. Înainte de export se repetă verificarea de siguranță.

### Păstrarea numelui original

Păstrează numele traduse deja completate. Dialogurile și șirurile asociate se schimbă odată cu această opțiune. În proiectele vechi, asocierile pot fi confirmate în „Verificarea asocierilor de nume”.

Dialogurile și șirurile de interfață nou traduse sunt asociate automat cu numele persoanelor identificabile fără ambiguitate. Modificarea numelui tradus sau a comutatorului actualizează și textele asociate. Dacă schimbi manual numele dintr-o poziție într-o poreclă, acea poziție poate păstra o scriere distinctă. Pentru a vedea modificările într-un joc deja exportat, exportă-l din nou.

Numele tradus este identic cu cel original → Convertește vechea setare de păstrare a numelui original

După filtrare, bifează numai personajele pe care vrei să le convertești și exclude valorile identice setate manual pe care vrei să le păstrezi. După confirmare, valorile identice sunt golite, păstrarea numelui original este activată și traducerile existente din întregul proiect sunt asociate.

### Verificarea asocierilor de nume

În mod implicit, aplicația exclude cuvintele comune scrise cu litere mici, precum `you` și `woman`, înainte de a căuta personaje cu același nume. Pentru scrierile fără majuscule și minuscule, verifică formele de adresare și limitele cuvintelor din limba respectivă.

În mod implicit, o denumire generică prezentă doar în traducere nu declanșează verificarea rândului. Aplicația folosește și textul următor pentru a identifica pronumele de la începutul propoziției. Dacă denumirea este numele unui personaj, marcheaz-o ca nume propriu.

Unele descrieri, ocupații și etichete media prezente doar în traducere sunt grupate după personaj. Verifică exemplele și confirmă modul automat pentru a examina fiecare rând. Poți filtra rândurile în așteptare după personaj. O traducere unică poate sugera o asociere pentru cuvinte comune sau diferențe de majuscule în articol. Verifică înainte de confirmare. Numele cunoscute găsite doar în traducere sunt evidențiate cu portocaliu pentru verificare.

Când caută posibile nume noi, aplicația exclude cuvintele gramaticale uzuale, strigătele scrise doar cu majuscule și etichetele generice. În germană și în sistemele de scriere fără distincție între majuscule și minuscule, nu se bazează pe majuscule pentru a identifica nume. În „Personaje și adresări”, aplicația deosebește denumirile de profesii de alte forme de adresare și de etichetele generice în funcție de limba sursă. Pronumele și denumirile de grupuri nu sunt considerate profesii.

Din pagina de prezentare poți deschide direct intrările care necesită decizie. Dacă mai multe personaje își iau numele din aceeași variabilă, poți stabili în „Personaje și adresări” al cui nume tradus este folosit în text. Înregistrările personajelor rămân independente.

1. În **Se poate asocia direct**, alege o propoziție în stânga. În dreapta sunt comparate textul original, traducerea curentă și efectul asocierii. După confirmarea unei intrări, poziția trece automat la următoarea.
2. În **Necesită decizie**, consultă motivul și contextul. Dacă numele indică într-adevăr un personaj, apasă **Asociază manual**, alege personajul și completează numele care apare efectiv în propoziție. Trebuie să alegi apariția numai când același fragment apare de mai multe ori. Salvarea înlocuiește toate asocierile din această propoziție. Pentru un cuvânt obișnuit sau o poreclă pe care nu vrei să o asociezi, apasă **Ignoră această propoziție**.
3. **Se recomandă ignorarea** reunește intrările pe care AI le-a evaluat cu certitudine ridicată drept cuvinte obișnuite, pronume sau elipse. După bifare, poți apăsa **Ignoră selecția**. **Există conflicte** reunește traducerile suspecte sau asocierile invalide, care necesită verificare înainte de decizie.
4. **Alte indicii** include texte care nu corespund niciunui personaj cunoscut. În **Procesate** poți verifica propozițiile asociate și ignorate. Desfacerea asocierii și ignorarea restabilesc traducerea salvată.

În „Procesate”, bifează intrări în toate paginile și apasă „Revocă intrările selectate” pentru a desface asocierile și a restabili traducerile salvate. Numele traduse din tabelul personajelor nu se modifică.

În **Procesate**, filtrează după **Ignorate**, selectează propozițiile și apasă **Revocă ignorarea**. Dacă asocierea inițială este încă validă și textul nu s-a schimbat, ea este restabilită. Dacă versiunea veche nu a salvat asocierea, personajul nu mai este valid sau textul a fost modificat, se păstrează textul curent și potrivirea se face din nou.

Selecțiile din rânduri se păstrează la schimbarea paginii. Caseta din antet schimbă numai selecția paginii curente. Opțiunea „Selectează toate rezultatele filtrului” include toate paginile. Înainte de verificarea AI, verifică numărul de intrări trimise, modul de tratare a rezultatelor existente și bugetul de tokenuri din opțiunile avansate. Revizuirea numelor poate genera numai sugestii sau poate aplica automat rezultatele eligibile. Revocarea unui lot păstrează modificările făcute ulterior.

- Numai sugestii
- Echilibrat (recomandat) · Rezultatele cu certitudine ridicată sunt aplicate automat. Celelalte rămân sugestii sau așteaptă confirmarea manuală.
- Aplicare automată · Aplicarea respectă limitele de siguranță, iar loturile pot fi în continuare revocate.

După o eroare sau întrerupere, verifică mai întâi sarcina inițială în Centrul de sarcini. Dacă poate fi reîncercată, sunt completate numai intrările neterminate din domeniul inițial. Dacă domeniul nu poate fi confirmat, revino la pagina de origine și selectează din nou. Cererile deja trimise pot fi facturate în continuare.

## 5. Șiruri de interfață

![Șiruri de interfață](../screenshots/03-strings.png)

Începe traducerea → Tradu tot ce este netradus / Tradu rezultatele filtrului curent / Tradu această pagină

- **În tabel, apasă traducerea pentru a deschide editorul pe mai multe rânduri**, unde poți vedea simultan textul original. Enter adaugă un rând nou, iar butonul de salvare sau Ctrl/⌘+Enter salvează. Dacă salvarea eșuează, ciorna este păstrată. Anularea abandonează editarea curentă.
- **Traducere și golire pentru selecții multiple**　Selecțiile din rânduri se păstrează la schimbarea paginii. Caseta din antet schimbă numai pagina curentă, iar „Selectează toate rezultatele filtrului” include toate paginile. Apasă „Tradu selecția” și confirmă pentru a traduce numai intrările netraduse dintre cele selectate, păstrând traducerile existente. Pentru o nouă traducere, verifică mai întâi selecția, apoi apasă „Golește traducerile selectate” și confirmă.
- **Caută și înlocuiește traducerile** Înlocuiește traducerile în toate paginile din domeniul filtrului curent, prin potrivire literală și cu distincție între litere mari și mici. Previzualizează mai întâi numărul potrivirilor, numărul aparițiilor și primele 30 de intrări în context, apoi confirmă aplicarea. Textul original nu se modifică. Dacă traducerile relevante se schimbă după previzualizare, este necesară o nouă previzualizare. Înlocuirea potrivește variabilele și etichetele din traducere, așa că verifică previzualizarea.
- „Traducere AI” din fiecare rând retraduce o singură intrare. „Context” arată poziția acesteia în codul sursă.

### Verificarea textelor încorporate

La crearea proiectului, sarcina arată progresul scanării textului încorporat și al asocierii numelor. Sarcina se încheie după finalizarea ambelor etape pe dispozitiv, fără apeluri la model. După actualizarea versiunii, aplicația scanează automat în fundal textul încorporat cu reguli locale, fără a apela modelul. Vezi progresul în pagina de prezentare sau deschide **Verificarea textului încorporat** din pagina de șiruri. Pentru proiectele vechi sau cele cu codul sursă modificat manual, poți apăsa **Scanează din nou**.

După ce scanezi din nou un proiect vechi, poți verifica textele fixe care ajung în interfață prin mai multe scripturi, de exemplu conținutul mesajelor SMS, opțiunile de răspuns și titlurile listelor. Înainte de a aplica extragerea, asigură-te că textul apare pe ecran. Aceste valori fixe se adaugă doar în tabelul de traducere. Lasă neschimbate destinațiile salturilor, numele resurselor și valorile folosite în logica jocului. Scanarea nu include textul din imagini.

1. Selectează un text în stânga. În dreapta apar automat dovezile pentru decizie, contextul din codul sursă și modul de aplicare. Poți filtra după text, fișier și tip.
2. În **Se recomandă extragerea**, poți adăuga rezultatele filtrului în toate paginile. **Necesită decizie** permite procesarea manuală sau verificarea inițială cu AI, după nevoie. Textele folosite numai pentru resurse sau logică și marcate ca omise sunt incluse în **Se recomandă omiterea**. În **Există riscuri**, același text poate avea atât utilizări de afișare, cât și utilizări logice. Verifică codul sursă. După bifare, poți omite intrări în toate paginile sau le poți adăuga în lista de aplicat. La adăugarea intrărilor cu risc apare o avertizare suplimentară.
3. **Adaugă în lista de aplicat** și **Omite** se salvează automat. Deschide lista din **În așteptare** pentru a verifica sau elimina candidații. **Aplică extragerea** procesează toate intrările în așteptare, indiferent de filtru. După finalizarea sarcinii, în pagina de șiruri apar intrări noi.
4. În **Procesate**, filtrează după **Extragere efectuată** sau **Omise**, bifează intrările și apasă **Revocă intrările selectate**. Sunt acceptate selecții mixte și operații în toate paginile. Revocarea extragerii reconstruiește tabelul de traducere, păstrând șirurile și traducerile existente. Același text poate rămâne activ în alte poziții.

Potrivirea în tabelul de traducere păstrează scripturile neschimbate. Marcajele de traducere din codul sursă și șabloanele de text dinamic sunt rescrise numai în copia exportată. Verificarea AI trimite candidații și codul sursă relevant, iar domeniul este confirmat înainte de utilizare.

## 6. Dialoguri

![Dialoguri](../screenshots/04-dialogue.png)

În „Începe traducerea”, alege pagina curentă, rezultatele filtrului, toate intrările netraduse sau anumite personaje. După bifare, „Tradu selecția” completează numai intrările netraduse din selecție. Apasă traducerea pentru a o edita manual. Ctrl/⌘+Enter salvează.

Poți completa treptat numele și analizele personajelor. Nu este necesar să finalizezi analiza tuturor personajelor înainte de traducere. Se recomandă să stabilești mai întâi numele traduse ale personajelor principale, pentru a reduce neconcordanțele.

### Moduri de traducere

- Aprofundat · Toate efectele: trăsături de caracter + extragerea termenilor + ghid de stil + context, cu prioritate pentru calitate
- Ușor · Glosar + tabel de nume + numai sugestii de traducere
- Numai lotul · Procesează numai lotul curent, fără referințe suplimentare.

### Ghidul de stil

Deschide ghidul de stil din „Mai multe”. Poți scrie cerințele manual sau poți cere AI să genereze ghidul pe baza unui eșantion de replici. După salvare, activează comutatorul ghidului de stil din „Ajustare fină” pentru a-l include în cereri.

### Ajustare fină

- **Număr de replici de referință** Poate fi stabilit între 0 și 200. Valoarea 0 înseamnă că nu sunt atașate replici de referință. La traducerea unei propoziții se iau cel mult numărul stabilit de replici înainte și după. În loturi se folosește numai contextul anterior primei intrări. Dacă spațiul disponibil este insuficient, numărul se reduce.
- **Propoziții pe lot** Numărul se ajustează automat în funcție de fereastra de context, limita de ieșire și lungimea efectivă a textului.

- **Context**: vezi eticheta de script a propoziției și textul dinainte și de după, pentru a evalua tonul

Alegerea „Oprește după lotul curent” așteaptă revenirea cererilor deja trimise și salvarea rezultatelor, fără a mai porni loturi noi sau reîncercări. Întreruperea imediată deconectează cererea. Furnizorul poate factura în continuare cererile deja trimise.

După o eroare sau întrerupere, verifică mai întâi sarcina inițială în Centrul de sarcini. Dacă poate fi reîncercată, sunt completate numai intrările neterminate din domeniul inițial. Dacă domeniul nu poate fi confirmat, revino la pagina de origine și selectează din nou. Cererile deja trimise pot fi facturate în continuare.

Dacă fluxul de răspuns se întrerupe la traducerea în lot a dialogurilor sau a interfeței, aplicația reîncearcă automat. Fiecare cerere are cel mult 3 încercări în total și poate fi taxată de mai multe ori. Sarcina se oprește dacă expiră timpul de așteptare pentru începutul sau continuarea răspunsului.

## 7. Glosar

![Glosar](../screenshots/05-glossary.png)

După activarea glosarului, termenii relevanți pot fi folosiți ca referință în traducerile ulterioare. Modificarea termenilor nu rescrie traducerile existente.

- **Adaugă**　Text sursă (obligatoriu) · Traducere · Sursa textului (Dialoguri / Șiruri de interfață / Nespecificat)
- **Mod de adăugare**　AI / Manual / Importă / Verificarea numelor
- **Căutare**: caută aproximativ în textul original și în traducere. Antetele coloanelor „Original”, „Traducere”, „Mod de adăugare” și „Data creării” pot fi apăsate pentru sortare.
- **Apasă traducerea pentru a edita**: dacă AI a tradus inexact un termen, apasă pe el și modifică-l direct. Traducerile ulterioare folosesc imediat noua variantă.
- **Elimină**: necesită o a doua confirmare.

Selecțiile din rânduri se păstrează la schimbarea paginii. Caseta din antet schimbă numai pagina curentă, iar „Selectează toate rezultatele filtrului” include toate paginile.

- **Golește traducerile selectate**　Se șterg doar traducerile selectate. Textul original, sursa textului și modul de adăugare se păstrează.
- **Elimină elementele selectate**　Șterge definitiv elementele selectate și traducerile lor. Acțiunea nu poate fi revocată.

## 8. Export / import

Barele de instrumente din cele patru pagini, traducerea dialogurilor, traducerea șirurilor, traducerea numelor și glosarul, includ butoanele **Exportă** și **Importă**. Paginile de dialoguri, șiruri și nume au în plus **Importă din alt proiect**, descris mai jos.

**Exportă**: bifează conținutul de exportat, în orice combinație a celor patru categorii, cu tipul paginii curente prebifat, apoi alege formatul și coloanele. Fișierele se salvează în `exports/<nume-proiect>/`. În fereastra de export le poți descărca direct sau poți deschide directorul care le conține:

- **Excel (.xlsx)**: câte o foaie de lucru pentru fiecare categorie, cu antetul îngroșat și primul rând fixat.
- **Word (.docx)**: câte o secțiune și un tabel pentru fiecare categorie.
- **Word tradus (.docx)**: conține numai textul original, câte o intrare pe rând, fără alte informații. Trimite-l traducătorului pentru traducere, apoi importă-l conform instrucțiunilor de mai jos.
- **Text (.txt)**: text simplu împărțit pe secțiuni, care poate fi deschis direct în Notepad pe Windows.
- **JSON (.json)**: date structurate, care pot fi prelucrate de un program sau importate din nou.

Paginile de dialoguri și șiruri permit și opțiunea „Doar rezultatele filtrului curent”, pentru export conform filtrului, personajului și căutării active.

**Importă**: după alegerea fișierului, traducerile sunt scrise direct în proiect și este afișat numărul de intrări din fiecare categorie. Este afișat și numărul celor care nu s-au potrivit:

- **JSON**, în formatul exportat de acest instrument: potrivirea se face după textul original, independent de ordine. Toate intrările cu același text original primesc traducerea. Termenii care nu există în baza de date sunt adăugați automat.
- **Word tradus**: traducătorul înlocuiește fiecare rând de text original cu traducerea, apoi importă documentul. Rândurile corespund intrărilor din baza de date în aceeași ordine. **Tipul de conținut și domeniul alese la import trebuie să fie identice cu cele folosite la export**. Un număr diferit de rânduri produce o eroare. Rândurile identice cu textul original sunt tratate ca netraduse și omise. ⚠️ Alegerea greșită a tipului sau domeniului poate asocia traducerile intrărilor greșite. Verifică-le înainte de import.

**Importă din alt proiect**, disponibil în paginile de dialoguri, șiruri și nume: jocurile din aceeași serie sau versiunile refăcute au adesea porțiuni mari de text repetat. Poți reutiliza direct traducerile făcute în alt proiect. Procesul are trei pași: alegi proiectul sursă și tipul de conținut → previzualizezi grupurile → confirmi importul.

- **Se poate importa direct**: intrările încă netraduse din proiectul curent sunt bifate implicit.
- **Conflicte**: traducerile diferă între cele două proiecte. Compară fiecare intrare, text original / traducere curentă / traducerea proiectului sursă, și alege „Folosește sursa” sau „Păstrează curent”. Sunt disponibile butoane pentru operații în lot.
- **Potriviri suspecte**: texte originale similare, dar cu diferențe mari în afara diferențelor de nume de variabile și marcaje. Se afișează gradul de similitudine, **fiecare intrare necesită confirmare manuală**, iar importul implicit este dezactivat.
- Intrările cu aceeași traducere sunt omise automat. Importul are două etape. Dacă datele proiectului se schimbă după previzualizare, este necesară o nouă previzualizare înainte de confirmare.

## 9. Graficul ramificațiilor poveștii

![Graficul ramificațiilor poveștii](../screenshots/09-story-graph.png)

> ⚠️ **Funcția experimentală nu a fost verificată complet, iar acuratețea nu este garantată**. Graficul poveștii este generat prin analiza statică a scriptului și rezumate AI. Salturile dinamice din jocurile complexe, precum sacii de evenimente și navigarea procedurală, pot fi recuperate numai prin metode statice. **Rezultatul poate fi diferit de povestea reală a jocului**, de exemplu prin ramuri omise, scene asociate greșit sau finaluri interpretate incorect. Pagina este destinată consultării în timpul traducerii. Nu folosi graficul ca dovadă a desfășurării poveștii.

Analiza statică a scriptului jocului organizează povestea pe scene într-un grafic. Fiecare scenă este un card cu titlul rezumat de AI, miniatura scenei, personajele prezente și culoarea progresului de traducere. Verde înseamnă tradus complet, galben înseamnă tradus parțial, iar gri înseamnă netradus. Liniile dintre carduri indică salturile în poveste.

- **Construiește graficul poveștii**: analiza statică, rezumatele AI pentru fiecare scenă și compunerea miniaturilor fac ca prima construire să dureze mai mult. **Reconstruiește** reface totul, cu o nouă analiză AI. **Actualizare incrementală** adaugă numai conținutul nou și nu rulează din nou AI.
- **Extindere treptată**: apasă `+` în dreapta cardului pentru a extinde ramurile următoare. **Căutare** în titluri, rezumate sau etichete extinde automat cea mai scurtă cale până la rezultat. **Sari la final** permite alegerea unui final din listă, apoi graficul se poziționează automat și extinde calea până la el.
- **Filtrare după fișier**, care schimbă numai elementele afișate. Comutatorul **Salturi nerezolvate** controlează afișarea liniilor pentru salturi dinamice pe care analiza statică nu le poate stabili.
- **Schimbă miniatura**: fiecare scenă are mai multe cadre candidate, dintre care poți alege manual pe card.

**Randare cu motorul, experimentală**: comutatorul din partea de sus a paginii este comun cu pagina graficului relațiilor dintre personaje. Activarea lui într-una dintre pagini are efect în ambele.

> ⚠️ **Randarea cu motorul execută codul jocului**. Activează-o numai pentru jocuri de încredere. Jocurile cu inițializare puternic personalizată pot eșua la randare sau pot afișa imagini incomplete. Eșecurile sunt **raportate explicit, fără revenire silențioasă**. Dezactivarea comutatorului revine la compunerea imaginilor cu Pillow, fără a afecta celelalte funcții.

## 10. Graficul relațiilor dintre personaje

![Graficul relațiilor dintre personaje](../screenshots/10-relations.png)

> ⚠️ **Funcția experimentală nu a fost verificată complet, iar acuratețea nu este garantată**. Relațiile sunt deduse de AI din replici și **pot fi diferite de relațiile reale din joc**, de exemplu prin omisiuni, interpretări greșite sau părtinire. Folosește-le numai ca referință.

- **Generează graficul relațiilor cu AI**: AI citește replicile și deduce relațiile dintre personaje, colorate conform legendei de categorii. Poți filtra după eticheta **Grup** și poți activa sau dezactiva liniile pentru **Apariții comune**.
- **Regenerează cu AI** înlocuiește ultimul rezultat automat. **Relațiile adăugate manual se păstrează**.
- **Adaugă o relație** pentru a completa manual graficul. Apasă imaginea unui personaj pentru a-i deschide fișa, cu portretul, numărul de replici și lista relațiilor. Portretul poate fi schimbat manual dintre candidați.
- Comutatorul **Randare cu motorul, experimentală** este comun cu pagina graficului poveștii. După activare, portretele personajelor sunt randate în mediul izolat al motorului. Activează-l numai pentru jocuri de încredere. Dacă randarea eșuează, poți dezactiva acest comutator.

## 11. Exportarea jocului

Dacă este identificat numele implicit folosit pentru câmpul gol, se traduce doar acesta. Numele introduse de jucător rămân neschimbate. Traduceți numele implicit și exportați din nou. În salvările vechi fără informații despre alegere, un nume introdus identic cu cel implicit poate apărea și el tradus.

- **ZIP cu structura originală**　La succes se înlocuiește fișierul cu același nume.
- **Pachete pe platforme**　Alege cel puțin o platformă (PC / macOS / Android). Pachetele se păstrează pe loturi și platforme.
- **Verificări înainte de export → Previzualizare export**　Repararea automată poate modifica traducerile și genera costuri de utilizare a modelului.

La exportul pentru Android, descărcările sunt incluse în progresul general. Volumul transferat apare deasupra barei. Dacă dimensiunea totală nu este cunoscută, se afișează doar volumul măsurat al datelor descărcate, fără procentaj. La copiere, împachetare și verificarea resurselor APK, deasupra aceleiași bare apare volumul datelor procesate. La semnare și la verificarea semnăturii apare timpul scurs în secunde.

Dezarhivați întregul ZIP pentru Android și instalați APK-ul conform README.txt. La prima pornire, selectați folderul sau toate fișierele .rtdata simultan. Ghidul de instalare și mesajele din aplicație pentru selectarea părților folosesc limba țintă a proiectului. Selectorul de fișiere al sistemului folosește limba dispozitivului.

![Exportarea jocului](../screenshots/06-export.png)

**Revizuiește conflictele de nume** · Bifat → Retraducere cu AI → Confirmă → Salvează

Se generează doar o schiță. Se pot aplica taxe.

Corectează fiecare variabilă sau etichetă deteriorată. Altfel, la export aceste intrări păstrează textul original. Dacă o traducere intră în conflict cu un termen sau nume de personaj, traducerea intrării are prioritate.

Verificarea traducerii → Nume / Șiruri / Dialoguri → Revizuiește traducerea → Salvează

Original: `%dHP` · Eroare `HP` · Revizuiește traducerea `%d HP`

### Modul de schimbare a limbii

- **Limba țintă implicită**: face jocul să pornească pentru prima dată în limba aleasă, fără a adăuga un buton.
- **Buton plutitor**: în colțul din stânga sus al meniului principal și al ecranului de setări apar butoane pentru limba originală și limba țintă, care pot fi mutate prin tragere. Interfața proprie a jocului nu este modificată, iar pozițiile butoanelor sunt reținute.
- **Buton încorporat**: adaugă butonul în ecranul de setări al jocului. Opțiunea nu poate fi selectată dacă în joc nu este găsit un loc în care butonul poate fi adăugat.
- Dacă jocul are deja propriul buton de schimbare a limbii, nici limba țintă implicită, nici butonul plutitor nu pot fi selectate. Verifică dacă meniul original poate comuta la noua traducere.

Pentru proiectele provenite din jocuri pentru macOS poți bifa **Include aplicația pentru macOS**, opțiune bifată implicit. Pachetul exportat conține o aplicație `.app` care poate fi pornită cu dublu click după dezarhivare. Dacă nu o bifezi, pachetul conține numai proiectul jocului, la fel ca versiunea pentru PC.

### Începe exportul

1. Completează traducerile dialogurilor și șirurilor
2. Scrie numele personajelor într-un bloc de suprascriere `translate python`
3. Adaugă mapări de fonturi pentru traducere conform „Configurarea fonturilor”
4. Adaugă opțiunea de schimbare a limbii conform metodei selectate

La export se verifică erorile de compilare. Repararea automată poate apela modelul, poate rescrie traducerea sau poate omite un text încorporat problematic. Dacă exportul tot eșuează, verifică scriptul indicat în jurnalul sarcinii.

Fișierele `.rpy` produse prin decompilare sunt eliminate automat. Pachetul exportat rulează codul de octeți al scripturilor din joc, iar fișierele de traducere sunt compilate chiar de motor la prima pornire. Proiectele create cu versiuni vechi ale aplicației nu au această copie de rezervă. Pachetele lor exportate conțin cod de octeți recompilat cu SDK-ul, iar pagina de export și jurnalul sarcinii afișează un mesaj.

**ZIP cu structura originală**　Arhiva ZIP finală este `exports/<nume-proiect>/<nume-proiect>-translated.zip`. Dezarhivează-o pentru a rula jocul. Butonul „Deschide directorul de export” din pagină deschide direct acest director.

Consultă mai întâi exemplul în limba țintă și avertismentele privind caracterele lipsă. Previzualizarea verifică numai un eșantion de caractere. După export, verifică în joc despărțirea rândurilor, scrierea de la dreapta la stânga, ligaturile, trunchierea meniului și revenirea la limba originală.

## 12. Actualizarea versiunii / repararea proiectului

### Actualizarea versiunii

Salvează modificările, închide fila proiectului și caută proiectul în biblioteca de pe pagina Acasă.

Alege noua versiune a jocului, ca director sau ZIP. Traducerile, numele, termenii și ghidul de stil existente se păstrează. Textele deja traduse sunt moștenite automat după textul original. Numai textele noi sau modificate necesită traducere. Înainte de actualizare se creează automat o copie de rezervă, astfel încât actualizarea poate fi anulată și proiectul readus la starea anterioară.

Puteți folosi o versiune a aceluiași joc pentru altă platformă. Verificați pachetul proiectului înainte de a-l distribui, deoarece păstrează textele eliminate și traducerile lor. Traducerea se restabilește automat numai dacă originalul revine în aceeași unitate de script și în același strat lingvistic și există o singură potrivire.

Gestionarea proiectelor → Raport de actualizare

### Actualizarea aplicației și revenirea la versiunea anterioară

Înainte de actualizarea aplicației, exportă pachetul proiectului, oprește serviciul din fundal și copiază întregul director de date. Păstrează separat copiile de rezervă externe ale jocurilor. Pentru revenirea la versiunea anterioară, deschide cu aplicația veche copia făcută înainte de actualizare și păstrează separat traducerile produse cu versiunea nouă.

La instalare poți alege manual limba. La prima instalare, limba implicită urmează limba de afișare a Windows. Dacă nu există o limbă corespunzătoare, se folosește engleza. La actualizare se păstrează alegerea anterioară. Dezinstalarea folosește limba aleasă la instalare. Dezinstalarea Windows păstrează implicit datele. În modul interactiv poți confirma ștergerea datelor aplicației din directorul indicat, inclusiv proiectele și copiile de rezervă locale. Dezinstalarea silențioasă păstrează întotdeauna datele.

**Windows · v0.1.0–v0.5.16**　Programul de dezinstalare Windows șterge întregul director de instalare. Păstrează datele și copiile de rezervă în afara acestui director.

După actualizare, verifică mai întâi directorul de date efectiv indicat în „Configurarea căilor”, apoi verifică traducerile, numărul personajelor și capacitatea modelului. Dacă un personaj dispare sau identificatorul unui nivel de traducere diferă numai prin litere mari sau mici, păstrează baza de date originală și copia de după actualizare și oprește temporar operațiile în lot.

La prima deschidere a unui proiect vechi, verifică mai întâi limba țintă și nivelul de scriere. Confirmarea limbii nu convertește traducerile. Previzualizează intrările afectate, apoi decide dacă le migrezi, arhivezi sau restaurezi.

### Repararea proiectului

Structura bazei de date se migrează automat la deschiderea proiectului, fără jocul original. O actualizare obișnuită a aplicației nu necesită reparare. Proiectele create înainte de v0.5.12 sau fără versiune înregistrată pot folosi o veche dispunere a resurselor, iar pagina de prezentare va recomanda o rulare de probă. Dacă nu găsești jocul original, poți continua traducerea. Exportă mai întâi pachetul proiectului pentru o copie de rezervă, apoi exportă jocul pentru testare. Codul de octeți original și dispunerea pachetelor de resurse care nu au fost salvate în proiectele vechi nu pot fi reconstituite din traduceri. Dacă jocul exportat funcționează necorespunzător, folosește mai întâi copia de rezervă asociată sau găsește jocul original de aceeași versiune și repară proiectul.

Poți porni oricând „Repară proiectul” din pagina de gestionare a proiectelor, pentru proiectul dorit, sau poți apăsa direct „Repară proiectul” în „Operații proiect” din pagina de prezentare. Alege **directorul sau arhiva ZIP a jocului original**. Versiunea jocului poate rămâne neschimbată. Nu folosi un joc exportat cu acest instrument. Traducerile, numele, termenii și ghidul de stil existente se păstrează. Nu este necesar să creezi un proiect nou sau să retraduci totul. Repararea și actualizarea versiunii folosesc aceleași mecanisme de copiere de rezervă, moștenire și revenire în caz de eșec.

## 13. Setări pentru prompturi

Limba interfeței determină setul de instrucțiuni folosit în prezent. Spațiul de lucru permite previzualizarea șabloanelor din alte limbi, copierea în ciornă, importul și exportul unui șablon individual și consultarea istoricului pe limbă. Înainte de salvare, verifică limba de editare și domeniul proiectului. Regulile limbii țintă sunt comune tuturor limbilor de interfață. Schimbarea limbii nu traduce automat și nu șterge șabloanele personalizate existente.

`[[target_language]]` este înlocuit cu limba țintă a proiectului, iar `[[target_language_rules]]` cu regulile separate ale acelei limbi. În categoria „Reguli lingvistice” poți căuta, edita, compara sau restaura regulile unei limbi. Schimbarea limbii de previzualizare offline afectează numai exemplele și nu modifică proiectul.

La prima utilizare a unui șablon personalizat vechi căruia îi lipsesc variabilele de limbă țintă, aplicația se oprește temporar și enumeră variabilele lipsă. Poți edita șablonul, folosi o copie a celui integrat numai pentru acest proiect, confirma păstrarea sa sau anula. Dacă păstrezi șablonul, textul vechi rămâne neschimbat, iar variabilele lipsă nu sunt adăugate automat. După salvarea alegerii, reia operația. Dacă se schimbă șablonul sau sursa lui, poate fi necesară o nouă confirmare.

Sarcinile programate citesc regulile din proiectul căruia îi aparțin. Dacă întâlnesc un șablon neconfirmat, de data aceasta nu se trimite nicio cerere către model. Verifică ultima stare din Centrul de sarcini, deschide proiectul respectiv, pornește manual aceeași operație și verifică șablonul.

- **Șabloanele pentru activitatea de traducere** pot fi editate direct. Se recomandă să scrii mai întâi instrucțiunile fixe și formatul de ieșire, iar la sfârșit materialele de referință și textul original.
- **Șabloanele de protocol** necesită mai întâi apăsarea butonului „Deblochează editarea avansată”. Dacă lipsesc variabile obligatorii sau marcaje fixe, corectează-le conform indicațiilor înainte de salvare.
- **Regulile doar pentru citire** includ instrumentul de trimitere a traducerii în lot, instrumentele de verificare detaliată, protecția marcajelor de nume și testul de conexiune. Ele nu pot fi suprascrise prin import și nu sunt afectate de restaurarea valorilor implicite.

Apasă „Previzualizează cererea” pentru a vedea mesajele și instrumentele unui exemplu sintetizat. Previzualizarea se face pe computerul local, fără textul jocului și fără a trimite cereri către model. Volumul de intrare și prefixul comun continuu sunt estimate pe baza a două exemple. Pentru utilizarea reală a cache-ului și costuri, consultă statisticile de utilizare și factura furnizorului. Întrebările ulterioare omit răspunsurile intermediare ale modelului.

Înainte de salvare, poți compara șablonul cu textul integrat, global sau al proiectului. Exportul JSON include ciorna curentă, așa că verifică eventualele personalizări. Importul verifică ID-ul și versiunea șablonului. Importul și restaurarea din istoric înlocuiesc numai conținutul editorului. Modificarea intră în vigoare abia după apăsarea butonului „Salvează”. Pentru fiecare șablon sunt păstrate, separat la nivel global și în proiectul curent, ultimele 10 versiuni personalizate înlocuite sau șterse. Istoricul se păstrează pe acest computer. Dacă o altă fereastră a modificat șablonul sau proiectul a fost schimbat, exportă mai întâi ciorna, apoi reîmprospătează.

- **Global, pentru toate proiectele**: se aplică tuturor proiectelor.
- **Acest proiect**: se aplică numai proiectului curent și are prioritate față de setarea globală. Intrările care nu au fost suprascrise folosesc în continuare setarea globală.

### Marcaje fixe

Modificarea protocolului poate afecta interpretarea rezultatelor și memoria cache. Înainte de salvare, păstrează variabilele obligatorii și marcajele fixe.

- `[[x]]` **Introducere simplă**: valoarea lui x este introdusă neschimbată. Dacă valoarea este goală, locul rămâne gol, iar textul din jur este trimis fără modificări.
- `[[?x]]` marchează un paragraf opțional. Dacă valoarea este goală, întregul paragraf dispare împreună cu un rând gol.
- `#` marchează un rând de comentariu, care este eliminat automat înainte de trimiterea către AI.

Rândurile noi folosesc caracterul obișnuit de linie nouă din șablon. Etichetele nu determină formatarea. Apasă un substituent de mai jos pentru a insera eticheta la poziția cursorului. Ștergerea unui substituent face ca informația corespunzătoare să nu mai fie inclusă. Urmărește indicațiile de validare a ciornei.

## 14. Jurnalul aplicației

Acasă → Setări → Jurnalul aplicației

În „Jurnalul aplicației”, caută înregistrările păstrate și filtrează după nivel și modul. Apasă un eveniment din cronologie sau din listă pentru a-i vedea detaliile. Activează „Urmărește cele mai noi jurnale” pentru reîmprospătare automată.

Jurnalele aplicației sunt păstrate zilnic pe acest computer. Perioada implicită este de 30 de zile și poate fi modificată în setările jurnalului.

Scurtarea perioadei șterge jurnalele aplicației expirate, iar acțiunea nu poate fi revocată.

În „Setări jurnal” poți vedea directorul jurnalelor, exporta pachetul de diagnosticare anonimizat sau activa temporar jurnalul detaliat. Jurnalul detaliat se oprește automat după repornirea serviciului. Acest comutator nu afectează înregistrările apelurilor către model.

Cronologiile jurnalului aplicației și jurnalului de cereri permit mărirea cu rotița mouse-ului, deplasarea prin tragere și derularea cu Shift apăsat. Selectează un eveniment cu tastele săgeată și apasă „Localizează” pentru a reveni la el.

## 15. Sarcini programate

Programează executarea automată la momentul dorit. Un exemplu obișnuit este traducerea în lot în intervalele cu preț redus ale serviciului de model. Poți configura o sarcină seara și verifica rezultatele a doua zi. Creeaz-o în bara laterală, la „Acasă → Flux → Sarcini programate”. Parametrii pot fi stabiliți la fel ca pentru executarea directă, inclusiv domeniul traducerii, modul numelor și opțiunile de export. Alege și **proiectul țintă**. La momentul stabilit, sarcina construiește resursele necesare pentru acel proiect și se execută independent de proiectul deschis în interfață.

Când redenumiți un proiect, sarcinile programate folosesc noul nume al proiectului și sunt suspendate. Le puteți reactiva după verificare. Ștergerea proiectului invalidează programările. Un proiect nou cu același nume nu le moștenește.

- **Numărătoare inversă**: stabilești întârzierea în minute, ore sau zile. După executare o dată, sarcina se dezactivează automat.
- **Moment fix**: declanșează sarcina o dată la momentul stabilit sau setează **repetare zilnică**.
- **Interval orar**: pornește automat în fiecare zi în intervalul HH:MM–HH:MM, care poate trece de miezul nopții, de exemplu 23:00–05:00. **La sfârșitul intervalului, sarcinile în curs sunt anulate automat**, iar lotul curent se încheie. Poți alege o singură executare sau repetarea zilnică.

- Un moment sau interval ratat **nu este executat ulterior**. Dacă computerul este oprit sau serviciul nu rulează, executarea este omisă.
- Sarcina declanșată apare în Centrul de sarcini. Progresul, eșecurile și confirmările se gestionează acolo. Sarcinile care necesită confirmare manuală, precum extragerea textului încorporat, rămân în Centrul de sarcini în starea „În așteptarea confirmării”.
- Puteți programa 15 tipuri de sarcini. Scanarea automată a textului încorporat folosește doar reguli locale, fără a apela modelul sau a cere confirmare. Se verifică doar copia de rezervă a jocului original deja asociată proiectului țintă.
- Tipurile acceptate sunt traducerea în lot a dialogurilor și șirurilor de interfață, traducerea numelor și analiza personajelor, separat sau împreună, exportul jocului, extragerea textului încorporat, reconstruirea provenienței textelor de interfață, construirea graficului poveștii și al relațiilor, exportul pachetului proiectului și reîncercarea intrărilor eșuate.

Sarcinile programate citesc regulile din proiectul căruia îi aparțin. Dacă întâlnesc un șablon neconfirmat, de data aceasta nu se trimite nicio cerere către model. Verifică ultima stare din Centrul de sarcini, deschide proiectul respectiv, pornește manual aceeași operație și verifică șablonul.

## 16. Integrare MCP

![Integrare MCP](../screenshots/12-mcp.png)

Activează funcția în pagina „Setări → Integrare MCP” din stânga. Endpointul are următorul format:

```
http://127.0.0.1:7861/mcp/
```

Variabila de mediu `PORT` stabilește portul preferat al serviciului local (implicit 7861). MCP folosește portul pe care ascultă efectiv serviciul local. Dacă adresa se schimbă, copiază cu un clic noul URL MCP din setări și actualizează-l în clienții externi.

Pentru un client MCP general, alege transportul Streamable HTTP și completează URL-ul cu adresa actuală afișată în setări. Dacă ai configurat un token, adaugă antetul `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Domeniul instrumentelor

Modul implicit „Selecție” oferă instrumente pentru fluxuri de lucru. Modul „Complet” permite în plus apelarea instrumentelor generate pe baza interfeței.

După schimbarea domeniului, reconectează clientul pentru a reîmprospăta lista de instrumente.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Fluxul pentru sarcini lungi

1. Apelează un instrument `start_*` → primești `{job_id}`.
2. Apelează `wait_job(job_id)` pentru a aștepta. Perioada implicită este de cel mult 60 de secunde, iar așteptarea poate fi prelungită.
3. Dacă răspunsul este `waiting_input`, de exemplu pentru confirmarea unei traduceri existente sau verificarea textului încorporat, construiește răspunsul conform `question.type`, apelează `answer_job`, apoi continuă cu `wait_job`.
4. `succeeded` → `result` → `path` / `download_url`

### Operații periculoase și siguranță

- Ștergerea proiectelor, importul cu suprascriere și alte operații similare necesită `confirm=true` explicit. Altfel, instrumentul refuză operația și explică consecințele.
- Endpointul MCP ascultă numai pe computerul local. Tokenul opțional verifică numai `/mcp` și **nu blochează `/api`**. Interfața web și celelalte procese de pe acest computer se pot conecta direct la API, la același nivel de încredere ca atunci când MCP nu este activat.
- După configurarea unui token, cererile care nu transmit Bearer-ul corect primesc 401. Cererile cu antetul Origin al unui browser sunt respinse întotdeauna, pentru a împiedica paginile web rău intenționate să acceseze MCP-ul local.

## 17. Fonturi în aplicație

Aplicația nu include fonturi. Adaugă fonturi care acceptă caracterele traducerii și care pot fi distribuite.

- Lista afișează toate fonturile din aplicație, cu numele, formatul, dimensiunea și locația. Previzualizarea fiecărui font de sistem folosește text de exemplu în limba actuală a interfeței aplicației.
- **Adaugă un font**: alege unul sau mai multe fișiere `.ttf`, `.otf` sau `.ttc` de pe computer. Fonturile sunt păstrate în directorul `fonts` din directorul de date.
- **Elimină**: fonturile din directorul de date pot fi șterse. Dacă un font este folosit pentru înlocuire în proiecte, acestea sunt enumerate mai întâi și fontul este șters numai după confirmare. Fonturile din directorul aplicației nu pot fi șterse.
- Pentru fonturile pe care browserul nu le poate afișa direct, inclusiv `.ttc`, se încearcă o previzualizare sub formă de imagine din motor. Afișarea tuturor glifelor nu este garantată. Aceste fonturi pot fi folosite în continuare pentru înlocuire la export.

La exportul jocului trebuie să existe cel puțin un font în aplicație. Dacă nu există, exportul se oprește și afișează un mesaj.

## 18. Configurarea fonturilor

Configurarea fonturilor proiectului și previzualizările de export cu un fișier de font afișează împreună limba țintă și limba interfeței, o singură dată dacă sunt identice. Dacă limba originală a jocului este cunoscută și diferă de ambele limbi, setările de fonturi ale proiectului afișează un exemplu și în această limbă. Previzualizarea afișează doar un eșantion de caractere. Consultă mai întâi exemplele și avertismentele privind caracterele lipsă. După export, verifică în joc despărțirea rândurilor, scrierea de la dreapta la stânga, ligaturile, trunchierea meniului și revenirea la limba originală.

Aici alegi cu ce font este înlocuit fiecare font al jocului la export. Configurația se păstrează în proiect și intră în vigoare după un nou export.

- **Font de înlocuire implicit**: la export, fiecare font detectat este înlocuit implicit cu acesta.
- **Fonturi detectate**: provin din trei surse, fonturile integrate în motor, fișierele de font din directorul jocului și fonturile din pachetul jocului. Fiecare rând afișează previzualizarea fontului original, alegerea înlocuirii și previzualizarea după înlocuire.
- Pentru fiecare font poți alege una dintre următoarele trei opțiuni.
- **Urmează fontul implicit**: folosește fontul de înlocuire implicit ales mai sus.
- **Nu înlocui**: păstrează fontul original al jocului, potrivit atunci când acesta conține deja glifele necesare.
- **Specifică fontul**: folosește alt font din aplicație.
- Dacă un script al jocului indică un font altfel decât numele fișierului, de exemplu cu litere mari sau mici diferite ori cu bară oblică la început, exportul îl înlocuiește corect.

Dacă nu există fișiere de font pentru previzualizare, pagina precizează acest lucru. Pentru fonturile pe care browserul nu le poate interpreta direct, inclusiv `.ttc`, se încearcă o imagine din motor, fără garanția tuturor glifelor. Înlocuirea fontului nu este afectată.

## 19. Statistici de utilizare

Acasă → Setări → Statistici de utilizare

Actualizarea automată păstrează pagina, ordinea și poziția de derulare. Raportul indică tarifele lipsă identificate și numărul de cereri afectate de fiecare.

Alege datele de început și de sfârșit și filtrează după proiect, furnizor, model, sarcină sau stare. Poți vedea tendințele pe ore, zile, luni sau ani. Alege modelul, tipul de token sau proiectul pentru colorarea graficului și treci cursorul peste elemente pentru a vedea consumul fiecăruia. Apasă o bară pentru detaliile intervalului respectiv.

Cronologia din „Jurnal cereri” include toate înregistrările păstrate care respectă filtrul. Apasă cronologia sau un rând din tabel pentru a verifica în fereastra modală cererea, răspunsul, consumul și durata. Activează „Urmărește cele mai recente” pentru reîmprospătare automată. O selecție manuală oprește urmărirea.

Înregistrările apelurilor către model se păstrează în fișierul local `app.db`. Detaliile ultimelor aproximativ 500 de cereri pot conține textul jocului și traduceri, așa că distribuie-le cu grijă. Golirea detaliilor șterge cererile și răspunsurile din toate proiectele, păstrând rezumatele de utilizare.

Intrarea se împarte în intrare obișnuită, citire din cache și scriere în cache. Părțile care nu pot fi atribuite apar ca intrări neclasificate, iar indicatorii neraportați apar ca necunoscuți.

În „Configurare prețuri”, alege moneda și completează prețurile pe milion de tokenuri pentru intrare obișnuită, ieșire, citire din cache și scriere în cache. O valoare goală înseamnă necunoscută, iar zero înseamnă gratuită. Monedele diferite se însumează separat.

După activarea tarifării pe intervale orare, poți alege ora locală a cererii sau un decalaj UTC fix. Intervalele pot trece de miezul nopții, includ minutul de început și exclud minutul de sfârșit, fără a se suprapune. Pentru intervalele neacoperite se folosește prețul implicit. Dacă înregistrările istorice nu au precizia de timp necesară pentru a stabili prețul aplicabil, costul inițial se păstrează.

Implicit sunt tarifate numai cererile trimise după salvare. După ce bifezi „Suprascrie costurile istorice” și confirmi, înregistrările care pot fi calculate exact pentru configurația, endpointul și modelul curente sunt recalculate la noile prețuri. Înregistrările care nu pot fi determinate își păstrează valoarea, iar înregistrările inițiale de tarifare se păstrează de asemenea.

După schimbarea furnizorului sau a adresei API, configurează din nou prețurile unitare.

**Acasă → Setări → Statistici de utilizare → Cote și bugete · Doar acces local**

- **Limită comună de solicitări simultane · RPM · TPM** Limitele sunt comune tuturor proiectelor. RPM limitează solicitările pe minut, iar TPM numărul de tokeni pe minut. 0 înseamnă fără limită.
- **Limită zilnică de cheltuieli** Alerta de buget doar te anunță. Bugetul strict blochează solicitările dacă soldul este insuficient, lipsesc tarifele sau plafonul de facturare nu este verificat. Setează limita zilnică după monedă și decalajul UTC. Înainte de fiecare încercare, inclusiv la reluare, bugetul strict rezervă costul maxim al intrării și ieșirii facturabile. Blochează solicitările și dacă moneda nu este acoperită sau soldul este necunoscut.
- **Limita intrării facturabile pe model (Token)** Introdu limita pe solicitare verificată la furnizor, inclusiv mesajele, instrumentele și memoria cache.
- **De verificat → Verifică costul** Folosește factura furnizorului. Nu introduce 0 dacă nu cunoști costul. Omite cheile și conținutul mesajelor. La depășirea rezervării, verifică suma în „Decontat” înainte de a trimite alte solicitări.

> După actualizarea la v0.5.16, detaliile cererilor vechi care au fost păstrate pot fi consultate, dar nu sunt adăugate ulterior în rezumatele de utilizare. Pentru verificarea costurilor istorice, folosește factura furnizorului.

## 20. Preferințe

În Preferințe găsești opțiunile „Despre” și „Verifică actualizările”.

**Preferințe → Serviciu LAN** · Dezactivat implicit. După activare, conectează-te prin HTTPS. Activează numai în rețele de încredere. Utilizatorii conectați pot modifica proiecte, rula sarcini și folosi modelele cu plată configurate.

În mod implicit, serviciul local încearcă mai întâi portul 7861, iar serviciul LAN, portul 7862. Dacă portul preferat este ocupat sau rezervat de sistem, serviciul alege automat un port liber și afișează atât adresa preferată, cât și adresa folosită efectiv. Setările rămân neschimbate. La următoarea pornire, serviciul va încerca din nou mai întâi portul preferat. Verifică adresa HTTPS actuală în setările serviciului LAN.

Dacă adresa veche nu mai funcționează după schimbarea rețelei, confirmă adresa IPv4 locală sugerată, apoi apasă pe „Aplică setările”. Lasă câmpul parolei necompletat pentru a păstra parola actuală.

- Permite accesul prin LAN → LAN IPv4 → Port (7862) → Parolă (Cel puțin 12 caractere) → Aplică setările
- `https://192.168.1.10:7862` · Utilizator `rt` · Verifică amprenta SHA-256 a certificatului autosemnat înainte de autentificare.
- Controlat prin variabile de mediu · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Cel puțin 12 caractere)
- **Alege fișierul** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Cale → Citire directă fără încărcare. Selectează împreună pachetul principal și părțile sale.
  - LAN → HTTPS

Limba aplicației urmează implicit limba sistemului. În preferințe poți schimba limba folosită pentru interfață, pentru prompturile complete și pentru explicațiile de analiză generate noi. Limba țintă implicită pentru proiectele noi urmează aplicația și poate fi schimbată în preferințe sau la crearea proiectului. Proiectele existente își păstrează limba țintă fixă. Schimbarea limbii interfeței nu rescrie traducerile jocului, analizele existente sau sarcinile în curs. La următoarea executare a unei sarcini programate se folosește limba curentă a aplicației.

Preferințele se salvează automat. Dacă salvarea eșuează, apasă „Reîncearcă salvarea”. Migrarea directorului de date necesită în continuare o confirmare separată.

Dacă folosești o versiune veche și actualizezi pe un sistem cu altă limbă decât chineza, verifică mai întâi limba aplicației. Șabloanele personalizate vechi în chineza simplificată rămân păstrate în această limbă. Pentru a le folosi în continuare, revino la chineza simplificată sau copiază-le în ciorna limbii curente din setările pentru prompturi, verifică-le și salvează-le.

După actualizare poți alege „Păstrează configurația originală” sau „Intră în expertul de configurare”. Păstrarea configurației originale nu activează crearea automată a copiilor de rezervă ale jocului original.

Perioada de păstrare a jurnalelor poate fi modificată în „Jurnalul aplicației → Setări jurnal”.

## 21. Limba proiectului

La prima deschidere a unui proiect vechi, verifică mai întâi limba țintă și nivelul de scriere. Confirmarea limbii nu convertește traducerile. Previzualizează intrările afectate, apoi decide dacă le migrezi, arhivezi sau restaurezi.

Corectarea limbii identificate pentru textul original nu schimbă limba țintă a traducerii. Actualizarea versiunii, repararea și importul pachetului proiectului păstrează ținta inițială a proiectului. Importul între proiecte funcționează numai pentru aceeași limbă țintă. Proiectele în chineza simplificată și cele în chineza tradițională nu pot importa direct unele din altele. Dacă un proiect vechi conține un nivel de traducere nerecunoscut, creează mai întâi o copie de rezervă, apoi verifică în panoul de limbă al proiectului limba traducerilor existente. Confirmarea nu convertește traducerile existente.

### Modul limbii originale

Identificare automată → Specificare manuală / Necunoscut, cu tratare prudentă

Reidentificarea actualizează numai rezultatele și dovezile detectării offline. Limbile fixate manual și suprascrierile manuale se păstrează. Înainte de orice schimbare de mod sau de limbă, previzualizează impactul.

Un rând individual are prioritate față de suprascrierea manuală pentru un fișier sau o scenă. Ulterior se moștenesc setările proiectului sau rezultatul identificării automate locale.

### Nivelul de scriere activ

Numele nivelului activ face distincție între litere mari și mici. Nivelurile vechi, doar pentru citire, pot fi consultate și migrate. Pentru nivelurile inactive poți previzualiza arhivarea și restaurarea.

- Completează în nivelul activ numai intrările netraduse, fără a suprascrie traducerile existente sau asocierile manuale. Intrările existente numai în nivelul sursă și fișierele din afara nivelului țintă rămân păstrate doar pentru citire.
- Arhivarea mută din tabelul principal numai rândurile vechi confirmate din nivelurile inactive și păstrează un instantaneu complet pentru restaurare. Nivelul activ nu este rescris, iar o scanare obișnuită nu execută arhivarea.
- Restaurarea readuce, fără modificări, ID-urile inițiale, șabloanele, traducerile, confirmările manuale și referințele de asociere din instantaneul lotului. Datele adăugate ulterior nu sunt suprascrise.

## 22. Prezentarea proiectului

Deschide Centrul de sarcini din bara laterală a paginii Acasă. Schimbă tema din bara de file, iar în Preferințe vezi versiunea aplicației și verifică dacă există actualizări.

Verificare înainte de traducere → Verificarea asocierilor de nume / Verificarea textului încorporat

Verifică mai întâi numele, termenii și stilul, apoi traduce în loturi interfața și dialogurile. Înainte de export, verifică fonturile, variabilele și etichetele. După dezarhivarea produsului final, testează efectiv meniurile, salvările jocului și ramurile.

### Centrul de sarcini

În proiect, deschide Centrul de sarcini din bara de sus. Bara laterală a proiectului nu are această opțiune. Activitățile din fundal continuă când revii la pagina Acasă sau închizi fila unui proiect.

Sarcinile vechi pentru care se poate confirma proiectul de origine sunt afișate în acel proiect doar pentru citire. Dacă proiectul de origine nu poate fi identificat, poți consulta înregistrările în Centrul de sarcini de pe pagina Acasă.

La pașii măsurabili, deasupra barei de progres general apar cantitatea procesată și totalul, de exemplu `12/30` sau `80/200 MiB`.

Jurnalul de sub bara de progres afișează etapele, loturile și rezultatele cu marcaje de timp. Aplicația respinge sarcinile noi și modificările obișnuite care intră în conflict cu o sarcină în curs. În timp ce modelul traduce, puteți salva manual traducerile. Operațiile distructive, cum ar fi ștergerea în bloc a traducerilor vizate, sunt blocate. Încercați din nou după încheierea sarcinii curente.

După închiderea browserului, sarcinile continuă cât timp serviciul din fundal rulează. Redeschiderea interfeței permite consultarea progresului. Oprirea serviciului întrerupe sarcinile.

După o eroare sau întrerupere, verifică mai întâi sarcina inițială în Centrul de sarcini. Dacă poate fi reîncercată, sunt completate numai intrările neterminate din domeniul inițial. Dacă domeniul nu poate fi confirmat, revino la pagina de origine și selectează din nou. Cererile deja trimise pot fi facturate în continuare.

### Statistici de utilizare

Înregistrările apelurilor către model se păstrează în fișierul local `app.db`. Detaliile ultimelor aproximativ 500 de cereri pot conține textul jocului și traduceri, așa că distribuie-le cu grijă. Golirea detaliilor șterge cererile și răspunsurile din toate proiectele, păstrând rezumatele de utilizare.

### Întrebări frecvente

- **Lista de proiecte este goală după actualizare.** Verifică mai întâi directorul de date și unitatea externă în „Configurarea căilor”. Păstrează atât noul director, cât și pe cel vechi și confirmă unde se aflau proiectele vechi înainte de migrare. Nu suprascrie datele originale cu un director gol.
- **Există traduceri, dar după export apare textul original.** Compară în „Limba proiectului” identificatorul nivelului activ cu identificatorul limbii din script. Verifică diferențele între litere mari și mici, apoi verifică intrările fără nivel identificat și avertismentele privind variabilele și etichetele. Fă mai întâi o copie de rezervă și previzualizează intrările afectate, pentru a evita o nouă traducere plătită.
- **O sarcină veche nu are buton de reîncercare.** Dacă domeniul inițial al sarcinii lipsește, conținutul proiectului s-a modificat sau nu mai există intrări de completat, verifică mai întâi rezultatele salvate, apoi revino la pagina inițială și alege intrările care mai necesită traducere.
