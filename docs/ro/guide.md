# Instrument de traducere pentru Ren'Py · Ghid de utilizare

[README](README.md) · [Descarcă](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Cu instrumentul de traducere pentru Ren'Py, importați folderul jocului sau o arhivă ZIP într-un proiect local, verificați traducerile și exportați o copie a jocului pentru testare.

> Importați numai jocuri din surse de încredere, pe care aveți permisiunea să le prelucrați. Solicitările către model pot include textul original, traduceri și context și pot genera costuri. Începeți cu traducerea de probă a unui fragment scurt.

Configurarea modelului → Gestionarea proiectelor → Nume și personaje → Textele interfeței → Dialoguri → Configurarea fonturilor → Exportul jocului

## 1. Configurarea modelului

![Configurarea modelului](../screenshots/07-settings.png)

Alegeți un furnizor sau configurați un API compatibil, introduceți cheia și ID-ul modelului și verificați dimensiunea ferestrei de context și lungimea maximă a răspunsului. Testați conexiunea, salvați și activați configurația.

Configurația activă se aplică tuturor proiectelor. Obținerea listei de modele consultă doar catalogul. Introduceți limitele reale ale serviciului. Raționamentul poate consuma din cota de ieșire. Dacă lungimea maximă a ieșirii rămâne necompletată după actualizare, introduceți-o din nou.

În setările avansate puteți modifica temperatura și modul de raționament. Memorarea explicită în cache este dezactivată implicit și este disponibilă doar pentru anumite combinații de adresă a serviciului și model. Scrierea sau stocarea în cache poate fi taxată.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Configurarea căilor

![Configurarea căilor](../screenshots/11-paths.png)

Aplicația caută SDK-ul corespunzător versiunii motorului și încearcă să îl descarce dacă lipsește. Dacă se folosește o versiune alternativă, consultați jurnalul sarcinii. Înainte de migrare, așteptați încheierea sarcinilor și selectați un dosar gol. Lăsați aplicația deschisă pe durata migrării.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Înainte de a actualiza aplicația, exportați pachetul proiectului, opriți serviciul din fundal și copiați întregul director de date. Păstrați separat o copie de siguranță a jocului original. Pentru a reveni la versiunea anterioară, deschideți cu aplicația veche copia făcută înainte de actualizare și păstrați separat traducerile realizate cu versiunea nouă.

> Salvează o copie de siguranță completă în afara ambelor dosare și rezervă spațiu pentru o copie integrală. Aplicația copiază și verifică fișierele înainte de schimbare, apoi șterge doar originalele identice. Actualizarea aplicației nu necesită mutarea datelor.

## 3. Gestionarea proiectelor

![Gestionarea proiectelor](../screenshots/01-projects.png)

Când creați un proiect, alegeți una dintre cele 41 de limbi țintă. Limba țintă implicită urmează limba interfeței și poate fi schimbată din preferințe. Pentru a traduce în altă limbă, creați un proiect separat din jocul original.

Selectați dosarul jocului original care conține subdosarul game. De asemenea, puteți încărca o arhivă ZIP sau crea un proiect dintr-o copie de rezervă. Dacă lipsește codul sursă, poate fi necesar unrpyc. Dacă este detectată o traducere în limba țintă, o puteți păstra, o puteți elimina doar din copia de lucru sau puteți anula operația.

![Gestionarea proiectelor](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Pachetul proiectului păstrează munca de traducere, copia de siguranță a jocului original servește la reparare sau la crearea altui proiect, iar jocul exportat este destinat testării. Cele trei nu se pot înlocui între ele.

### Copii de rezervă ale jocului

Ștergerea proiectului păstrează copia de rezervă a jocului original. Puteți adăuga unui proiect vechi o copie de rezervă din aceeași versiune. Schimbarea dosarului extern de backup lasă copiile vechi în locul lor. Verificați proiectele asociate înainte de curățare.

`backups/originals/` · SHA-256

## 4. Nume și personaje

![Nume și personaje](../screenshots/02-names.png)

Stabiliți mai întâi variantele traduse ale numelor personajelor principale. Operațiile în masă completează doar câmpurile goale. Opțiunea de păstrare a numelui original afectează și textele deja asociate. Ștergerea numelor traduse elimină numele introduse manual pentru personajele selectate. Ștergerea analizei elimină doar profilurile.

### Revizuirea asocierilor de nume

Comparați textul original cu traducerea, apoi confirmați, asociați manual sau ignorați intrarea. Puteți anula acțiunile pentru intrările deja procesate. Caseta din antetul listei selectează rezultatele filtrate de pe toate paginile. Verificați numărul de intrări înainte de trimitere.

Confirmați mai întâi ce elemente trimiteți la verificare și cum vor fi tratate rezultatele existente. La verificarea numelor puteți genera doar sugestii sau aplica automat rezultatele care îndeplinesc condițiile. Anularea unei operațiuni pe lot păstrează modificările ulterioare.

> Importați numai jocuri din surse de încredere, pe care aveți permisiunea să le prelucrați. Solicitările către model pot include textul original, traduceri și context și pot genera costuri. Începeți cu traducerea de probă a unui fragment scurt.

## 5. Textele interfeței

![Textele interfeței](../screenshots/03-strings.png)

Căutați în textul original sau tradus. Caseta din antet selectează pagina curentă, iar meniul permite selectarea tuturor rezultatelor filtrate. Traducerea selecției completează doar câmpurile goale. Faceți clic pe o traducere pentru a o edita și apăsați Ctrl/⌘+Enter pentru a o salva. Înaintea unei înlocuiri în masă, verificați variabilele și etichetele din previzualizare.

### Texte încorporate

Scanarea locală nu apelează modelul. Verificați codul sursă ca să evitați confundarea cheilor de logică internă cu textele afișate. Revizuirea cu IA trimite codul relevant. Aplicarea extragerii procesează toate intrările în așteptare, indiferent de filtrul curent.

După o eroare sau o întrerupere, verificați mai întâi sarcina inițială în centrul de sarcini. Dacă o puteți relua, prelucrați doar elementele nefinalizate din selecția inițială. Dacă nu puteți confirma selecția, reveniți la pagina de unde ați pornit sarcina și selectați din nou. Solicitările deja trimise pot fi în continuare taxate.

## 6. Dialoguri

![Dialoguri](../screenshots/04-dialogue.png)

Filtrați după personaj și folosiți meniul Mai multe pentru a redacta sau genera un ghid de stil. Modul detaliat folosește toate referințele. Modul simplificat păstrează termenii, numele și sugestiile de traducere. Modul exclusiv pe loturi omite materialele de referință.

### Reglaje și oprire

Numărul intrărilor de referință poate fi setat în intervalul 0–200. Pentru fiecare lot se folosește doar contextul de dinaintea primei intrări, iar dimensiunea lotului se ajustează automat. Dacă alegeți să opriți după lotul curent, aplicația așteaptă răspunsurile la cererile deja trimise și salvează traducerile valide.

După o eroare sau o întrerupere, verificați mai întâi sarcina inițială în centrul de sarcini. Dacă o puteți relua, prelucrați doar elementele nefinalizate din selecția inițială. Dacă nu puteți confirma selecția, reveniți la pagina de unde ați pornit sarcina și selectați din nou. Solicitările deja trimise pot fi în continuare taxate.

## 7. Glosar

![Glosar](../screenshots/05-glossary.png)

Adăugați textul original, traducerea și tipul. Filtrați după proveniență și faceți clic pe traducere pentru a o revizui. Dacă selectați termeni de pe mai multe pagini, golirea elimină doar traducerile, iar ștergerea elimină definitiv termenii selectați.

După activarea glosarului, termenii relevanți pot servi drept referință pentru traducerile ulterioare. Modificarea termenilor nu rescrie traducerile existente.

## 8. Exportul și importul traducerilor

Puteți exporta în format Excel, Word, TXT sau JSON. La reimportarea unui fișier JSON, intrările sunt potrivite după textul original. Introduceți traducerile rând cu rând în documentul Word pregătit pentru traducere și păstrați tipul, domeniul, numărul de rânduri și ordinea. Importul între proiecte cere aceeași limbă țintă. Verificați mai întâi previzualizarea conflictelor.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Pachetul proiectului păstrează munca de traducere, copia de siguranță a jocului original servește la reparare sau la crearea altui proiect, iar jocul exportat este destinat testării. Cele trei nu se pot înlocui între ele.

## 9. Harta ramificațiilor narative

![Harta ramificațiilor narative](../screenshots/09-story-graph.png)

După generare, puteți extinde ramurile, căuta scene sau sări direct la finaluri. Regenerarea poate apela din nou modelul. Unele salturi dinamice pot lipsi. Rezumatele generate de IA sunt orientative. Randarea experimentală cu motorul execută codul jocului. Activați-o doar pentru jocurile de încredere.

## 10. Harta relațiilor dintre personaje

![Harta relațiilor dintre personaje](../screenshots/10-relations.png)

Filtrați după facțiune sau vedeți ce personaje apar împreună. IA poate deduce relații greșite, iar dumneavoastră puteți adăuga relații manual. Regenerarea păstrează relațiile adăugate manual. Comutatorul pentru randarea cu motorul este comun cu harta narativă.

## 11. Exportul jocului

![Exportul jocului](../screenshots/06-export.png)

Adăugați mai întâi fonturile, apoi verificați intrările netraduse și avertismentele de export. În funcție de ce acceptă jocul, alegeți limba implicită, un control flotant sau un buton integrat. Dacă jocul are deja un meniu de limbi, testați-l după export folosind meniul original.

Corectați variabilele sau etichetele deteriorate din fiecare element. Altfel, la export se va păstra textul original pentru acele elemente. În caz de conflict cu un termen sau un nume identic, traducerea elementului are prioritate.

La export se verifică erorile de compilare. Remedierea automată poate apela modelul, rescrie traduceri sau omite textul încorporat care cauzează probleme. Dacă eroarea persistă, consultați jurnalul sarcinii pentru a identifica și verifica scriptul corespunzător.

`exports/<project>/<project>-translated.zip`

Verificați mai întâi numele personajelor, termenii și stilul, apoi traduceți interfața și dialogurile pe loturi. Înainte de export, verificați fonturile, variabilele și etichetele. Dezarhivați jocul exportat și testați în joc meniurile, salvările și ramificațiile poveștii.

## 12. Actualizarea versiunii și repararea proiectului

Când apare o versiune nouă a jocului, selectați Actualizare versiune, furnizați jocul original în versiunea nouă și consultați raportul. Actualizările obișnuite ale aplicației migrează automat baza de date a proiectului. Dacă un proiect vechi are probleme la export, reparați-l folosind jocul original din aceeași versiune sau copia de rezervă asociată. Evitați pachetele exportate deja traduse.

### Actualizarea și revenirea la o versiune anterioară

Înainte de a actualiza aplicația, exportați pachetul proiectului, opriți serviciul din fundal și copiați întregul director de date. Păstrați separat o copie de siguranță a jocului original. Pentru a reveni la versiunea anterioară, deschideți cu aplicația veche copia făcută înainte de actualizare și păstrați separat traducerile realizate cu versiunea nouă.

> Poți alege limba de instalare. Prima dată se propune limba de afișare din Windows sau engleza dacă aceasta nu este disponibilă. Actualizările propun ultima alegere, iar dezinstalarea folosește limba de instalare. În Windows, dezinstalarea păstrează datele în mod implicit. În modul interactiv, poți confirma ștergerea datelor aplicației din folderul afișat, inclusiv a proiectelor și a copiilor de rezervă locale. Dezinstalarea silențioasă păstrează întotdeauna datele.

**Windows · v0.1.0–v0.5.16**　În Windows, dezinstalarea șterge întregul folder de instalare. Păstrați datele și copiile de rezervă în afara lui.

Când deschideți un proiect vechi pentru prima dată, verificați limba țintă și stratul în care se scriu modificările. Confirmarea limbii nu convertește traducerile. Examinați în previzualizare elementele afectate înainte de a decide dacă le migrați, le arhivați sau le restaurați.

## 13. Setările prompturilor

Șabloanele de prompt ale proiectului au prioritate față de cele globale. Limba interfeței stabilește setul de șabloane folosit. Personalizările vechi în chineza simplificată rămân disponibile în această limbă. Dacă lipsește variabila țintă, verificați șablonul înainte de a confirma păstrarea lui sau trecerea la cel integrat. Previzualizarea offline folosește exemple sintetice.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Jurnalul aplicației

Filtrați după cuvânt-cheie, nivel sau modul. Din setările de jurnalizare puteți exporta un pachet de diagnostic cu datele sensibile mascate sau activa temporar jurnalizarea detaliată. Jurnalele sunt păstrate implicit timp de 30 de zile. Reducerea perioadei șterge definitiv jurnalele expirate. Jurnalele cererilor către model se gestionează separat.

`logs/` · `app.log`

### Jurnalul cererilor

Detaliile pentru aproximativ ultimele 500 de cereri pot include textele originale și traducerile. Golirea detaliilor șterge cererile și răspunsurile tuturor proiectelor și păstrează totalurile de utilizare.

## 15. Sarcini programate

Selectați proiectul și domeniul de lucru, apoi stabiliți o numărătoare inversă, o oră sau un interval. Intervalul poate trece de miezul nopții, iar la final sarcinile în curs sunt anulate. Execuțiile ratate în timp ce serviciul este oprit nu se recuperează. Dacă un șablon de prompt necesită confirmare, verificați-l manual înainte de pornire.

`23:00–05:00`

După închiderea browserului, sarcinile continuă cât timp serviciul din fundal rulează. Redeschideți interfața pentru a vedea progresul. Oprirea serviciului întrerupe sarcinile.

După o eroare sau o întrerupere, verificați mai întâi sarcina inițială în centrul de sarcini. Dacă o puteți relua, prelucrați doar elementele nefinalizate din selecția inițială. Dacă nu puteți confirma selecția, reveniți la pagina de unde ați pornit sarcina și selectați din nou. Solicitările deja trimise pot fi în continuare taxate.

## 16. Integrarea MCP

![Integrarea MCP](../screenshots/12-mcp.png)

După activare, copiați adresa efectivă a punctului de acces și selectați Streamable HTTP în client. Reconectați-vă după ce comutați între setul selectat de instrumente și setul complet. Tokenul protejează doar punctul de acces MCP. API-ul web local rămâne în afara acestei protecții. Permiteți operații doar clienților de încredere.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Fonturi în aplicație

Adăugați fonturi care conțin caracterele limbii țintă și a căror distribuire este permisă. Puteți selecta mai multe fișiere simultan. Dacă nu există fonturi disponibile, exportul se oprește. Înainte de a șterge un font, verificați ce proiecte îl folosesc.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Configurarea fonturilor

Stabiliți fontul implicit de înlocuire pentru proiectul curent. De asemenea, puteți păstra individual fonturile originale sau le puteți înlocui cu altele. După modificare, exportați din nou și verificați în joc caracterele lipsă, legăturile dintre litere, despărțirea pe rânduri și dispunerea de la dreapta la stânga.

Verificați mai întâi numele personajelor, termenii și stilul, apoi traduceți interfața și dialogurile pe loturi. Înainte de export, verificați fonturile, variabilele și etichetele. Dezarhivați jocul exportat și testați în joc meniurile, salvările și ramificațiile poveștii.

## 19. Statistici de utilizare

Filtrați după perioadă, proiect, furnizor și model. Faceți clic pe o cerere pentru detalii. Stabiliți prețurile per milion de tokenuri. Un câmp gol indică un preț necunoscut, iar zero indică utilizarea gratuită. Puteți stabili tarife pe intervale orare. Recalcularea costurilor istorice cere o confirmare separată.

### Jurnalul cererilor

Detaliile pentru aproximativ ultimele 500 de cereri pot include textele originale și traducerile. Golirea detaliilor șterge cererile și răspunsurile tuturor proiectelor și păstrează totalurile de utilizare.

`data/app.db`

> După actualizarea de la v0.5.16, detaliile păstrate ale cererilor vechi rămân vizibile, dar nu sunt incluse în consumul total. Verificați costurile anterioare pe facturile furnizorului.

## 20. Preferințe

Aplicația folosește implicit limba sistemului, care influențează și prompturile, și analizele noi. Schimbarea limbii interfeței păstrează traducerile existente. Preferințele se salvează automat. În caz de eșec, puteți reîncerca. Migrarea dosarului de date cere o confirmare separată.

Când creați un proiect, alegeți una dintre cele 41 de limbi țintă. Limba țintă implicită urmează limba interfeței și poate fi schimbată din preferințe. Pentru a traduce în altă limbă, creați un proiect separat din jocul original.

## 21. Limbile proiectului

Limba sursă poate fi detectată automat sau stabilită manual. O corecție la nivel de rând are prioritate față de setările fișierului și ale scenei. Pentru stratul de traducere în care se scrie, majusculele și minusculele sunt distincte. Migrarea completează doar câmpurile goale și păstrează asocierile manuale. După arhivarea straturilor inactive, puteți previzualiza restaurarea pe loturi.

Când deschideți un proiect vechi pentru prima dată, verificați limba țintă și stratul în care se scriu modificările. Confirmarea limbii nu convertește traducerile. Examinați în previzualizare elementele afectate înainte de a decide dacă le migrați, le arhivați sau le restaurați.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Prezentarea proiectului

Consultați progresul traducerii și pașii următori sugerați. Din verificările dinaintea traducerii puteți accesa asocierea numelor sau revizuirea textelor încorporate. Puteți redeschide oricând ghidul introductiv din meniul Ajutor.

Verificați mai întâi numele personajelor, termenii și stilul, apoi traduceți interfața și dialogurile pe loturi. Înainte de export, verificați fonturile, variabilele și etichetele. Dezarhivați jocul exportat și testați în joc meniurile, salvările și ramificațiile poveștii.

### Centrul de sarcini

Reîncărcați pagina pentru a consulta din nou sarcinile. Dacă este necesară o confirmare, deschideți sarcina respectivă și verificați problema înainte de a continua.

După închiderea browserului, sarcinile continuă cât timp serviciul din fundal rulează. Redeschideți interfața pentru a vedea progresul. Oprirea serviciului întrerupe sarcinile.

După o eroare sau o întrerupere, verificați mai întâi sarcina inițială în centrul de sarcini. Dacă o puteți relua, prelucrați doar elementele nefinalizate din selecția inițială. Dacă nu puteți confirma selecția, reveniți la pagina de unde ați pornit sarcina și selectați din nou. Solicitările deja trimise pot fi în continuare taxate.
