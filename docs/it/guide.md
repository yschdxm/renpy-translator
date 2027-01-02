# Traduttore per Ren'Py · Guida all’uso

[README](README.md) · [Releases](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

**Importazione**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

Lo ZIP può contenere cartelle, un altro ZIP del gioco o un APK con i suoi file RPA. Puoi anche selezionare i file RPA separati insieme al pacchetto principale. Se vengono rilevati più giochi o piattaforme, estrai lo ZIP esterno e scegli una sola edizione.

Pacchetto originale della stessa versione per la piattaforma di destinazione (facoltativo) · ZIP / APK / XAPK / APKS

**Esportazione**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Sperimentale)

Usa Traduttore per Ren'Py per importare la cartella di un gioco o un archivio ZIP in un progetto locale, revisionare le traduzioni ed esportare una copia del gioco da provare.

Importa solo giochi di cui ti fidi e che sei autorizzato a elaborare. Le richieste al modello possono contenere testo originale, traduzioni e contesto e possono comportare costi. Fai prima una prova con una piccola quantità di testo.

**Primo utilizzo**　Scegli la lingua dell’applicazione in «Preferenze» e verifica la connessione in «Configurazione modello». Il pulsante «?» accanto al titolo di ogni pagina apre il capitolo corrispondente. Le schermate mostrano solo la posizione indicativa dei controlli; per le etichette fai riferimento all’interfaccia corrente.

Configurazione modello → Nuovo progetto → Nomi e personaggi → Stringhe UI → Dialoghi → Configurazione font → Esporta gioco

**Altre lingue · Languages**

[English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Configurazione modello

Home → Impostazioni → Configurazione modello

![Configurazione modello](../screenshots/07-settings.png)

Scegli un fornitore o un endpoint personalizzato compatibile, inserisci la chiave API e l’ID del modello, quindi verifica la finestra di contesto e la lunghezza massima dell’output. Testa la connessione, salva e attiva la configurazione.

Fai clic su «Recupera elenco modelli» per leggere online i modelli disponibili per il tuo account e aggiungerli al menu a discesa. Questa operazione consulta solo il catalogo dei modelli e non invia alcun testo da tradurre. Per piattaforme con molti modelli come SiliconFlow o OpenRouter puoi recuperare l’elenco online e scegliere il modello desiderato. Scegliendo «Endpoint personalizzato compatibile con OpenAI» puoi inserire manualmente Base URL e ID del modello per gateway con configurazioni particolari.

- **Finestra di contesto**: la capacità totale offerta dal servizio del modello (`1 K = 1,024 Tokens`, `1 M = 1,048,576 Tokens`); per i modelli locali inserisci il valore effettivamente caricato.
- **Lunghezza massima output**: il numero massimo di token di output per singola richiesta (inclusi eventuali token di ragionamento conteggiati dal fornitore nella quota), usato come limite di generazione e per il dimensionamento dinamico dei lotti.
- I token di ragionamento rientrano nella lunghezza massima dell’output; questa impostazione si applica a tutte le funzioni di traduzione e revisione.

Nelle impostazioni avanzate puoi regolare la temperatura e la modalità di ragionamento. La cache esplicita è disattivata per impostazione predefinita ed è disponibile solo per alcune combinazioni di endpoint e modello. La scrittura o la conservazione nella cache può comportare costi.

Dopo aver cambiato fornitore o modello, ricontrolla capacità e tariffe. Nelle vecchie configurazioni la finestra di contesto salvata in K viene convertita in token. In passato il valore `1000` indicava un limite di output non specificato; dopo l’aggiornamento il campo resta vuoto e va compilato secondo la capacità reale del modello. Nelle nuove configurazioni puoi inserire esplicitamente `1000`.

La configurazione attiva si applica a tutti i progetti. Per SDK e cartella dati vedi il capitolo 2; per l’integrazione MCP vedi il capitolo 16; per le statistiche di utilizzo vedi il capitolo 19.

## 2. Configurazione percorsi

![Configurazione percorsi](../screenshots/11-paths.png)

### Ren'Py SDK

Durante creazione, aggiornamento ed esportazione del progetto, il programma cerca l’SDK che corrisponde esattamente alla versione del motore del gioco e, se manca, lo scarica automaticamente. Se la versione esatta non è disponibile, ripiega sull’ultima versione della stessa serie principale e lo segnala nel log dell’attività. Ogni SDK viene installato nella cartella `tools/` dentro la cartella dati.

### Cartella dati

Qui vengono salvati progetti, impostazioni, log, esportazioni e altri dati (`tools/`, `projects/`, `config/`, `data/`, `fonts/`, `backups/`, `exports/`). Prima di migrare, attendi il termine di tutte le attività, salva una copia di sicurezza completa e scegli una cartella vuota. Non chiudere il servizio durante la migrazione. Cambiare la cartella esterna dei backup del gioco originale non sposta i backup già esistenti.

Prima di aggiornare il software, esporta un pacchetto del progetto, arresta il servizio in background e copia l’intera cartella dati. Conserva a parte anche un backup esterno del gioco originale. Per tornare a una versione precedente, apri con la vecchia versione la copia salvata prima dell’aggiornamento e conserva separatamente le traduzioni realizzate con la versione nuova.

> Prima di migrare, conserva un backup completo fuori sia dalla vecchia sia dalla nuova cartella e lascia spazio libero sufficiente per un’intera copia. Il programma copia e verifica i file prima di passare alla nuova cartella, ed elimina poi solo i file originali identici. Aggiornare il software non richiede di migrare manualmente i dati.

## 3. Gestione progetti

![Gestione progetti](../screenshots/01-projects.png)

Prima di riparare o aggiornare un progetto, salva le modifiche e chiudi le sue schede in tutte le finestre.

Dalla Home puoi gestire i progetti, configurare i modelli e consultare le statistiche di utilizzo e i log dell’applicazione. Dalla libreria progetti nella Home puoi aprire più progetti contemporaneamente e lavorare su ciascuno in una scheda indipendente.

Per affiancare due progetti, trascina una scheda fuori dalla finestra. Se la nuova finestra non si apre, la scheda originale rimane aperta. La scheda segue il puntatore mentre la trascini.

I progetti usano il modello globale per impostazione predefinita. Puoi scegliere un’altra configurazione in «Modalità traduzione» nel progetto. Se la elimini, scegline una nuova prima di inviare altre richieste.

Trascina la scheda del progetto sulla barra delle schede di un’altra finestra per spostarla lì. Una finestra secondaria si chiude automaticamente quando sposti o chiudi l’ultima scheda. Le bozze locali si salvano automaticamente. Seleziona Salva per applicare le modifiche al progetto. Nella libreria dei progetti scegli Bozza · Esporta per recuperare anche le bozze conservate quando hai eliminato un progetto. In LAN le bozze rimangono solo nella sessione corrente del browser.

Il pacchetto del progetto conserva il lavoro di traduzione, il backup del gioco originale serve per riparare il progetto o crearne un altro, e il gioco esportato serve per le prove. I tre elementi non sono intercambiabili.

### Nuovo progetto

![Nuovo progetto](../screenshots/08-new-project.png)

Quando crei un progetto, scegli una delle 41 lingue di destinazione. La lingua predefinita segue quella dell’interfaccia, ma può essere fissata nelle preferenze. Per tradurre lo stesso gioco in un’altra lingua, crea un nuovo progetto dal gioco originale.

Seleziona la cartella radice del gioco originale contenente la sottocartella `game/`, un archivio ZIP oppure un backup del gioco originale. I pacchetti di progetto esistenti si importano dalla libreria dei progetti. Durante la creazione il programma estrae all’occorrenza gli archivi `.rpa`, esegue `unrpyc` sui file `.rpyc` privi di sorgente e usa il Ren'Py SDK per generare i modelli di traduzione e importarli in SQLite. I pacchetti Windows includono già i componenti di decompilazione.

Se durante la creazione o l’aggiornamento di un progetto in background vengono trovate traduzioni esistenti, si apre di nuovo una finestra di conferma.

Quando crei o aggiorni un progetto, l’app riconosce gli alias comuni di tutte le 41 lingue di destinazione. Ad esempio, `chinese` e `schinese` indicano il cinese semplificato. Se «Trovate traduzioni esistenti» mostra una sola traduzione di destinazione ben identificata, scegli **Importa le traduzioni esistenti**, **Elimina la traduzione e ritraduci** o **Annulla**.

Se ce ne sono diverse, controlla l’anteprima, spunta quelle desiderate e fai clic su **Importa le traduzioni selezionate**. Per varianti regionali o identificativi sconosciuti, conferma prima che la traduzione vada usata per la lingua di destinazione attuale. Se non c’è una corrispondenza chiara, scegli **Salta l’importazione**. Se mancano i commenti con il testo originale, l’app recupera le traduzioni dei dialoghi che corrispondono ai modelli del gioco.

Puoi eliminare la traduzione solo se la sua cartella è identificabile con certezza. Viene rimossa solo la traduzione di destinazione dalla copia del gioco e i modelli vengono rigenerati. Il gioco originale, le altre lingue e le traduzioni manuali del progetto restano intatti. Nessuna richiesta a pagamento parte automaticamente.

Correggere la lingua di origine rilevata non cambia la lingua di destinazione. Aggiornamento di versione, riparazione e importazione del pacchetto di progetto mantengono la destinazione originale del progetto. L’importazione tra progetti è consentita solo tra progetti con la stessa lingua di destinazione; cinese semplificato e cinese tradizionale non possono essere importati direttamente l’uno nell’altro. Se un vecchio progetto contiene un livello di traduzione non riconosciuto, esegui prima un backup e poi verifica la lingua delle traduzioni esistenti nel pannello «Lingue del progetto». Confermare la lingua non converte le traduzioni esistenti.

### Backup del gioco

«Backup del gioco» conserva i file originali del gioco prima dell’elaborazione. «Esporta pacchetto progetto» salva il progetto di traduzione e non include il backup del gioco originale.
Puoi attivare o disattivare il backup separatamente per la creazione e l’aggiornamento del progetto. Il backup usa uno ZIP non compresso che occupa circa quanto il gioco originale; caricare uno ZIP richiede inoltre spazio temporaneo per l’estrazione.
La posizione predefinita è `backups/originals` nella cartella dati, ma puoi scegliere una cartella esterna. Cambiare percorso non sposta i backup esterni esistenti.
Archivi identici vengono conservati una sola volta; se una creazione o un aggiornamento viene interrotto, il backup già completato resta disponibile in «Non associati».

- Per i vecchi progetti puoi fare clic su «Aggiungi backup al progetto», selezionare il progetto e fornire la cartella o lo ZIP del gioco originale della stessa versione.
- «Ripara progetto» seleziona automaticamente il backup associato, verificandone l’hash SHA-256 prima dell’uso; puoi anche usare «Crea progetto da backup». Durante la verifica e l’estrazione del backup vengono mostrati i dati elaborati e il totale.
- Eliminare un progetto conserva il backup del gioco originale. Per impostazione predefinita restano le due versioni storiche più recenti; quelle precedenti sono contrassegnate come «Cronologia eliminabile». Prima di eliminarle controlla tutti i progetti associati, seleziona le voci e conferma. Eliminare il backup del gioco originale non elimina le traduzioni.
- Se la verifica del backup non riesce, fornisci di nuovo il gioco originale. Se l’origine contiene collegamenti simbolici o giunzioni di directory, conserva l’originale manualmente e disattiva il backup per quell’operazione.

### Operazioni sui progetti

Le attività in background continuano anche se torni alla Home o chiudi la scheda di un progetto. Prima di aggiornare, rinominare o eliminare un progetto, salva le modifiche e chiudi la relativa scheda.

| Pulsante | Descrizione |
|---|---|
| Apri | Apre il progetto in una scheda dedicata o passa a quella già aperta |
| Rinomina | Modifica il nome del progetto senza cambiare la lingua di destinazione |
| Aggiorna versione | Aggiorna il progetto sul posto quando esce una nuova versione del gioco (vedi capitolo 12) |
| Ripara progetto | Aggiorna un vecchio progetto con il gioco originale dopo un aggiornamento dell’app, conservando le traduzioni |
| Esporta | Esporta il pacchetto del progetto (per backup o migrazione, importabile altrove con «Importa progetto») |
| Elimina | Elimina i dati del progetto (non tocca i file originali del gioco) |

## 4. Nomi e personaggi

![Nomi e personaggi](../screenshots/02-names.png)

La traduzione dei nomi e l’analisi dei personaggi usano i termini del progetto estratti da dialoghi e stringhe UI. Escludono solo il riferimento integrato per le stringhe UI.

Puoi completare nomi e profili gradualmente senza dover finire tutti i personaggi prima di tradurre; conviene comunque definire subito i nomi dei personaggi principali per ridurre le incoerenze.

- **Elaborazione a lotti dei personaggi**: seleziona i personaggi desiderati e fai clic in alto su «Traduci selezionati (N)» per scegliere tra traduzione e analisi, sola traduzione dei nomi o sola analisi. La casella nell’intestazione seleziona solo la pagina corrente; il menu accanto offre «Seleziona tutti i risultati filtrati». I personaggi privi di nome visualizzato non sono selezionabili. Cambiando pagina la selezione resta attiva, mentre cambiando ricerca o filtro viene azzerata. Fai clic su «Deseleziona» o premi `Esc` per tornare al menu completo. Le operazioni in blocco compilano solo i campi mancanti, preservando i nomi già tradotti, l’impostazione «Mantieni nome originale» e i profili esistenti.
- **Cancella traduzioni**: elimina tutti i nomi tradotti dei personaggi selezionati, sia quelli generati dall’IA sia quelli inseriti manualmente. L’impostazione «Mantieni nome originale», i profili di analisi e le traduzioni dei dialoghi esistenti restano invariati.
- **Cancella analisi**: elimina solo i profili di analisi dei personaggi selezionati. I nomi tradotti e le traduzioni dei dialoghi restano invariati.

Seleziona tutti i membri di un gruppo di omonimi prima di cancellare le traduzioni.

**Possibile nota**　Filtra i nomi salvati per controllare le spiegazioni delle variabili. I nuovi nomi segnalati non vengono salvati né ritradotti automaticamente.

**Controllo traduzioni**　In «Nomi e personaggi», «Stringhe UI» e «Dialoghi» vengono controllate solo le voci tradotte. «Panoramica» mostra quante voci richiedono attenzione. Modifica e salva la traduzione oppure ignora gli avvisi e i messaggi informativi. Gli errori non possono essere ignorati. Se cambia l’originale o la traduzione, il controllo si ripete. Seleziona le voci e conferma «Ritraduci con IA». Viene creata solo una bozza e potrebbero esserci costi. Prima dell’esportazione viene ripetuto il controllo di sicurezza.

### Mantieni nome originale

Conserva il nome tradotto già inserito. I dialoghi e le stringhe associati si aggiornano automaticamente al cambio dell’interruttore. Per i vecchi progetti puoi confermare le associazioni in «Revisione associazioni nomi».

I nuovi dialoghi e stringhe UI tradotti associano automaticamente i nomi riconosciuti in modo univoco. Quando modifichi un nome tradotto o cambi l’interruttore, il testo associato si aggiorna di conseguenza. Se sostituisci manualmente un nome con un soprannome in una singola battuta, quella formulazione resta indipendente. I giochi già esportati vanno esportati nuovamente per vedere le modifiche.

Nome tradotto uguale all’originale → Converti vecchia impostazione «Mantieni nome originale»

Dopo il filtro, seleziona solo i personaggi da convertire escludendo eventuali nomi uguali inseriti volutamente a mano. Dopo la conferma, tali valori identici vengono svuotati, l’interruttore «Mantieni nome originale» viene attivato e le associazioni vengono collegate alle traduzioni esistenti dell’intero progetto.

### Revisione associazioni nomi

Per impostazione predefinita, l’app esclude parole comuni in minuscolo come `you` e `woman` prima di cercare personaggi omonimi. Per le scritture senza distinzione tra maiuscole e minuscole, verifica gli appellativi e i confini delle parole nella lingua di origine.

Per impostazione predefinita, una denominazione generica presente solo nella traduzione non richiede la revisione della riga. L’app esamina anche il testo successivo per riconoscere i pronomi a inizio frase. Se la denominazione è il nome di un personaggio, contrassegnala come nome proprio.

Alcune descrizioni, professioni e diciture relative ai media presenti solo nella traduzione vengono raggruppate per personaggio. Controlla gli esempi e conferma la modalità automatica per esaminare ogni riga. Puoi filtrare le righe in sospeso per personaggio. Una traduzione univoca può suggerire un collegamento per nomi comuni o differenze nelle maiuscole dell’articolo. Verifica prima di confermare. I nomi noti trovati solo nella traduzione sono evidenziati in arancione per la verifica.

Nella ricerca di possibili nuovi nomi, l’app esclude le parole grammaticali più comuni, le grida scritte tutte in maiuscolo e le etichette generiche. Per il tedesco e le scritture che non distinguono tra maiuscole e minuscole, non si basa sulle maiuscole per individuare i nomi. In «Personaggi e appellativi» distingue, in base alla lingua di origine, i nomi delle professioni dagli altri appellativi e dalle etichette generiche. I pronomi e i termini che indicano gruppi non sono considerati professioni.

Dalla panoramica puoi accedere direttamente alle voci che richiedono una decisione. Se più personaggi ricavano il nome dalla stessa variabile, in «Personaggi e appellativi» puoi indicare di quale personaggio usare la traduzione nel corpo del testo, mantenendo comunque i personaggi distinti.

1. In **Associabili direttamente** scegli una riga a sinistra e confronta a destra testo originale, traduzione corrente ed effetto dell’associazione. Dopo la conferma si passa automaticamente alla riga successiva.
2. In **Da decidere** controlla motivazione e contesto. Se il nome si riferisce davvero a un personaggio, fai clic su **Associa manualmente**, scegli il personaggio e inserisci la forma esatta che compare nella frase. Indica quale occorrenza solo se lo stesso frammento compare più volte. Il salvataggio sostituisce tutte le associazioni di quella riga. Per parole comuni o soprannomi che non vuoi collegare, fai clic su **Ignora questa riga**.
3. **Ignorabili consigliati** raccoglie le voci che l’IA ha classificato con alta confidenza come parole comuni, pronomi o omissioni; selezionale e fai clic su **Ignora selezionati**. **In conflitto** raccoglie sospetti errori di traduzione o associazioni non valide da verificare prima di decidere.
4. **Altri indizi** elenca testi che non corrispondono a personaggi noti. In **Elaborati** puoi verificare le righe associate o ignorate; rimuovendo e ignorando un’associazione viene ripristinata la traduzione salvata.

In «Elaborati» puoi selezionare righe su più pagine e fare clic su «Annulla selezionati» per rimuovere le associazioni e ripristinare la traduzione salvata senza modificare i nomi nella tabella dei personaggi.

In **Elaborati** filtra per **Ignorati**, seleziona le righe e fai clic su **Annulla ignora**. Se l’associazione originale è ancora valida e il testo non è cambiato, viene ripristinata. Se in una versione precedente l’associazione non era stata salvata, il personaggio non è più valido o il testo è stato modificato, il testo corrente viene conservato e riabbinato.

Le selezioni per riga si mantengono tra le pagine. La casella nell’intestazione seleziona solo questa pagina; «Seleziona tutti i risultati filtrati» accanto copre tutte le pagine. Prima di avviare una revisione con IA controlla il numero di voci inviate, la gestione dei risultati esistenti e il budget di token nelle opzioni avanzate. La revisione dei nomi può generare solo suggerimenti oppure applicare automaticamente i risultati idonei. Annullando un lotto di modifiche, gli interventi effettuati successivamente vengono conservati.

- Solo suggerimenti
- Bilanciata (consigliata): applica automaticamente i risultati ad alta confidenza e lascia il resto come suggerimento o in attesa di conferma manuale.
- Applicazione automatica: applica automaticamente il più possibile entro limiti di sicurezza, mantenendo comunque lotti annullabili.

In caso di errore o interruzione, controlla prima l’attività originale nel Centro attività. Se è disponibile il nuovo tentativo, verranno elaborate solo le voci non completate dell’ambito originale. Se l’ambito non può essere verificato, torna alla pagina originale e seleziona nuovamente le voci. Le richieste già inviate al fornitore possono comunque comportare addebiti.

## 5. Stringhe UI

![Stringhe UI](../screenshots/03-strings.png)

Avvia traduzione → Traduci tutte le non tradotte / Traduci filtrate / Traduci questa pagina

- **Modifica multiriga**: fai clic su una traduzione nella tabella per aprire l’editor multiriga con il testo originale a confronto; `Invio` va a capo, fai clic su Salva o premi `Ctrl/⌘+Invio` per salvare. Se il salvataggio fallisce la bozza viene conservata; Annulla scarta la modifica.
- **Traduzione e svuotamento multiplo**: le selezioni per riga si mantengono tra le pagine. La casella nell’intestazione seleziona solo la pagina corrente, mentre il menu accanto offre «Seleziona tutti i risultati filtrati» su tutte le pagine. Facendo clic su «Traduci selezionati» e confermando, vengono tradotte solo le voci non ancora tradotte della selezione, preservando le traduzioni esistenti. Per ritradurre, verifica prima la selezione, poi fai clic su «Svuota traduzioni selezionate» e conferma.
- **Trova e sostituisci traduzioni**: sostituisce in modo letterale e sensibile alle maiuscole le traduzioni in tutte le pagine del filtro corrente; mostra prima l’anteprima con il numero di voci, le occorrenze e il confronto prima/dopo delle prime 30 voci, poi richiede conferma. Il testo originale non cambia. Se dopo l’anteprima le traduzioni interessate cambiano, occorre rigenerare l’anteprima; la sostituzione può coinvolgere variabili e tag presenti nella traduzione, quindi controlla attentamente l’anteprima.
- In ogni riga «Traduci con IA» ritraduce la singola voce e «Contesto» ne mostra la posizione nel codice sorgente.

### Revisione testi incorporati

Durante la creazione del progetto puoi seguire i progressi della scansione dei testi incorporati e dell’associazione dei nomi. L’attività termina dopo entrambi i passaggi, eseguiti in locale senza chiamare un modello. Dopo l’aggiornamento di versione, il programma esegue automaticamente in background una scansione locale con regole statiche per individuare testi incorporati, senza chiamare alcun modello. Puoi seguire lo stato dalla panoramica oppure aprire **Revisione testi incorporati** dalla pagina delle stringhe. Per i vecchi progetti o dopo modifiche manuali al sorgente, usa **Ripeti scansione**.

Dopo aver ripetuto la scansione di un vecchio progetto, puoi esaminare i testi fissi che arrivano all’interfaccia attraverso più script, come il contenuto degli SMS, le opzioni di risposta e i titoli degli elenchi. Prima di applicare l’estrazione, verifica che il testo venga mostrato a schermo. Questi valori fissi vengono inseriti solo nella tabella di traduzione. Lascia invariati i punti di destinazione dei salti, i nomi delle risorse e i valori usati dalla logica di gioco. La scansione esclude il testo nelle immagini.

1. Seleziona un testo a sinistra per visualizzare a destra motivazione, contesto nel sorgente e modalità di applicazione. Puoi filtrare per testo, file e tipo.
2. Le voci in **Estrazione consigliata** possono essere aggiunte su più pagine secondo il filtro attivo. **Da decidere** consente la gestione manuale o una prima valutazione con IA su richiesta. I testi usati solo per risorse o logica di gioco finiscono in **Salta (consigliato)**. **Con rischi** può combinare usi di visualizzazione e di logica: verifica il codice sorgente. Dopo la selezione puoi saltare o aggiungere in attesa di applicazione su più pagine; l’aggiunta di voci a rischio mostra un ulteriore avviso.
3. **Aggiungi in attesa** e **Salta** salvano automaticamente. Apri **In attesa** per verificare l’elenco o rimuovere candidati. Fai clic su **Applica estrazione** per elaborare tutte le voci in attesa, indipendentemente dal filtro attivo. Al termine le nuove voci compaiono nella pagina delle stringhe.
4. In **Elaborati** puoi filtrare per estratti o saltati, selezionare anche voci miste su più pagine e fare clic su **Annulla selezionati**. Annullare un’estrazione rigenera la tabella di traduzione preservando le stringhe e le traduzioni già esistenti; lo stesso testo in altre posizioni può restare attivo.

La corrispondenza tramite tabella di traduzione lascia invariati gli script originali. I marcatori di traduzione nel sorgente e i modelli di testo dinamico vengono riscritti solo nella copia esportata. La revisione con IA invia i candidati e il codice sorgente pertinente e chiede conferma dell’ambito prima di iniziare.

## 6. Dialoghi

![Dialoghi](../screenshots/04-dialogue.png)

Da «Avvia traduzione» puoi scegliere questa pagina, i risultati filtrati, tutte le voci non tradotte oppure un personaggio specifico. Selezionando più righe e scegliendo «Traduci selezionati» vengono tradotte solo le voci non ancora tradotte della selezione. Fai clic su una traduzione per modificarla a mano e premi `Ctrl/⌘+Invio` per salvare.

Puoi completare nomi e profili gradualmente senza dover finire tutti i personaggi prima di tradurre; conviene comunque definire subito i nomi dei personaggi principali per ridurre le incoerenze.

### Modalità di traduzione

- **Approfondita · Completa**: profilo dei personaggi + estrazione termini + guida di stile + contesto (priorità alla qualità).
- **Leggera**: glossario + elenco nomi + soli consigli di traduzione.
- **Solo a lotti**: elabora solo il lotto corrente senza iniettare riferimenti aggiuntivi.

### Guida di stile

Apri la guida di stile dal menu «Altro» per scriverla a mano o farla generare dall’IA da un campione di dialoghi. Dopo il salvataggio, attiva l’interruttore della guida di stile in «Regolazioni» affinché venga inviata nelle richieste.

### Regolazioni

- **Battute di riferimento**: impostabile da `0` a `200`. Con `0` non viene allegata alcuna battuta di riferimento. La traduzione singola include fino al numero scelto sia prima sia dopo la battuta; la traduzione a lotti include solo le battute che precedono la prima voce del lotto. Se lo spazio disponibile non basta, il numero viene ridotto automaticamente.
- **Righe per lotto**: calcolato automaticamente in base a finestra di contesto, limite di output e lunghezza effettiva del testo.
- **Contesto**: mostra la label dello script e le battute vicine per valutare il tono.

Scegliendo «Ferma al termine del lotto corrente» il programma attende e salva le risposte delle richieste già inviate senza avviare nuovi lotti né nuovi tentativi. «Interrompi subito» chiude immediatamente la richiesta, ma il fornitore può comunque addebitare le chiamate già inviate.

In caso di errore o interruzione, controlla prima l’attività originale nel Centro attività. Se è disponibile il nuovo tentativo, verranno elaborate solo le voci non completate dell’ambito originale. Se l’ambito non può essere verificato, torna alla pagina originale e seleziona nuovamente le voci. Le richieste già inviate al fornitore possono comunque comportare addebiti.

Se il flusso di risposta si interrompe durante la traduzione in blocco di dialoghi o testi dell’interfaccia, l’app riprova automaticamente. Sono previsti fino a 3 tentativi totali per richiesta, con possibili addebiti ripetuti. Se scade il tempo di attesa della prima risposta o dei dati successivi, l’attività si arresta.

## 7. Glossario

![Glossario](../screenshots/05-glossary.png)

Quando il glossario è attivo, i termini pertinenti vengono forniti come riferimento alle traduzioni successive. Modificare un termine non riscrive le traduzioni già esistenti.

- **Aggiungi**　Originale (obbligatorio) · Traduzione · Origine del testo (Dialoghi / Stringhe UI / Non specificato)
- **Inserimento**　AI / Manuale / Importa / Revisione nomi
- **Ricerca**: ricerca approssimativa per originale o traduzione; le intestazioni «Originale», «Traduzione», «Inserimento» e «Data di creazione» sono ordinabili con un clic.
- **Modifica rapida della traduzione**: se l’IA ha tradotto male un termine, fai clic sulla traduzione per correggerla subito; la modifica ha effetto sulle traduzioni successive.
- **Elimina**: richiede una seconda conferma.

Le selezioni per riga si mantengono tra le pagine. La casella nell’intestazione seleziona solo la pagina corrente, mentre il menu accanto offre «Seleziona tutti i risultati filtrati» su tutte le pagine.

- **Svuota traduzioni selezionate**　Cancella solo le traduzioni selezionate mantenendo il testo originale, la provenienza e il metodo di inserimento.
- **Elimina voci selezionate**: elimina definitivamente i voci selezionate e le relative traduzioni; l’operazione è irreversibile.

## 8. Esportazione / Importazione

Le barre degli strumenti di Dialoghi, Stringhe UI, Nomi e personaggi e Glossario offrono i pulsanti **Esporta** e **Importa**; le pagine Dialoghi, Stringhe UI e Nomi offrono inoltre **Importa da altro progetto** (vedi sotto).

**Esporta**: seleziona i contenuti da esportare (le quattro categorie sono combinabili liberamente, con quella della pagina corrente già selezionata), il formato e le colonne. I file vengono salvati in `exports/<nome-progetto>/` e puoi scaricarli o aprire la cartella direttamente dalla finestra di dialogo:

- **Excel (.xlsx)**: un foglio per categoria, intestazione in grassetto e prima riga bloccata.
- **Word (.docx)**: una sezione con tabella per categoria.
- **Word per traduzione (.docx)**: contiene solo il testo originale, una voce per riga, senza altri contenuti; invialo al traduttore e reimportalo una volta tradotto (vedi sotto).
- **Testo (.txt)**: testo semplice diviso per sezioni, apribile direttamente con Blocco note di Windows.
- **JSON (.json)**: dati strutturati per elaborazioni automatiche o reimportazione.

Nelle pagine Dialoghi e Stringhe UI puoi anche selezionare «Solo risultati filtrati correnti» per esportare in base ai filtri, al personaggio o alla ricerca attivi.

**Importa**: scegliendo il file i dati vengono scritti nel database e viene mostrato il conteggio delle voci aggiornate (insieme a quelle non abbinate):

- **JSON** (formato esportato da questo strumento): abbinamento per testo originale, indipendente dall’ordine; aggiorna tutte le voci con lo stesso originale e aggiunge automaticamente eventuali nuovi termini del glossario.
- **Word per traduzione**: il traduttore sostituisce ogni riga originale con la traduzione e reimporta il file; la scrittura avviene **riga per riga per posizione** rispetto alle voci nel database. **All’importazione devi selezionare esattamente lo stesso tipo di contenuto e lo stesso ambito usati in esportazione**: se il numero di righe non coincide l’importazione restituisce errore, e anche a parità di righe un tipo o ambito diverso causa traduzioni disallineate. Le righe rimaste identiche all’originale vengono saltate come non tradotte. ⚠️ Verifica con attenzione tipo e ambito prima di importare.

**Importa da altro progetto** (Dialoghi / Stringhe UI / Nomi): utile per serie o riedizioni con molti testi in comune, così da riutilizzare le traduzioni di un altro progetto nella stessa lingua di destinazione. Procedura in tre passaggi: scegli progetto sorgente e tipi di contenuto → esamina l’anteprima per gruppi → conferma l’importazione:

- **Importabili direttamente**: voci ancora non tradotte nel progetto corrente, selezionate per impostazione predefinita.
- **Conflitti**: traduzioni diverse tra i due progetti; confronta voce per voce (originale / traduzione corrente / traduzione sorgente) e scegli «Usa sorgente» o «Mantieni corrente», con pulsanti rapidi in blocco.
- **Corrispondenze sospette**: originali simili ma con differenze oltre a variabili o tag; mostra la percentuale di somiglianza, **richiede sempre conferma manuale** e non viene importata per impostazione predefinita.
- Le voci con traduzione identica vengono saltate automaticamente. L’importazione avviene in due fasi: se dopo l’anteprima i dati del progetto cambiano, occorre rigenerare l’anteprima prima di confermare.

## 9. Mappa delle diramazioni della trama

![Mappa delle diramazioni della trama](../screenshots/09-story-graph.png)

> ⚠️ **Funzione sperimentale non verificata integralmente — l’accuratezza non è garantita**: la mappa combina analisi statica degli script e riepiloghi generati dall’IA. Nei giochi complessi i salti dinamici (event bag, navigazione procedurale, ecc.) possono essere ricostruiti solo staticamente, quindi **il risultato può differire dalla trama reale del gioco** (rami mancanti, scene abbinate male, finali errati). Usala solo come riferimento durante la traduzione e non come fonte di verità sulla trama.

Analizza staticamente gli script del gioco e organizza la trama per scene: ogni scena è una scheda (titolo riassunto dall’IA, miniatura, personaggi presenti e colore di avanzamento: `verde=completa` / `giallo=parziale` / `grigio=non tradotta`), e i collegamenti rappresentano i salti narrativi.

- **Costruisci mappa trama**: analisi statica + riepilogo IA per scena + composizione delle miniature (la prima volta richiede più tempo). **Ricostruisci** rigenera tutto da capo (rieseguendo l’IA); **Aggiornamento incrementale** aggiunge solo le novità senza rieseguire l’IA.
- **Espansione graduale**: fai clic su `+` a destra della scheda per aprire i rami successivi; **Cerca** per titolo, riepilogo o label espande automaticamente il percorso più breve; il menu **Vai al finale** centra la mappa ed espande il percorso verso il finale scelto.
- **Filtra per file** (solo filtro visivo) e interruttore **Salti irrisolti** per mostrare o nascondere i collegamenti dinamici non determinabili staticamente.
- **Cambia miniatura**: ogni scena dispone di più fotogrammi candidati tra cui scegliere direttamente sulla scheda.

**Rendering tramite motore (sperimentale)**: interruttore in alto nella pagina (condiviso con la Mappa delle relazioni tra personaggi: attivandolo in una pagina si attiva in entrambe).

> ⚠️ **Il rendering tramite motore esegue il codice del gioco**: attivalo solo per giochi di cui ti fidi. Giochi con inizializzazioni molto personalizzate possono fallire o generare immagini incomplete. In caso di errore viene mostrato un **messaggio esplicito** (senza ripiego silenzioso); disattivando l’interruttore si torna alla composizione con Pillow senza influire sulle altre funzioni.

## 10. Mappa delle relazioni tra personaggi

![Mappa delle relazioni tra personaggi](../screenshots/10-relations.png)

> ⚠️ **Funzione sperimentale non verificata integralmente — l’accuratezza non è garantita**: le relazioni sono dedotte dall’IA dai dialoghi e **possono differire dalle relazioni effettive del gioco** (omissioni, errori di interpretazione o schieramento), quindi servono solo come riferimento.

- **Genera mappa relazioni con IA**: l’IA legge i dialoghi e deduce relazioni colorate per categoria; supporta il filtro per **fazione** e l’interruttore dei collegamenti di **comparsa congiunta**.
- **Rigenera con IA** sostituisce i risultati automatici precedenti, ma **conserva le relazioni aggiunte manualmente**.
- **Aggiungi relazione** consente di integrare a mano; facendo clic sull’avatar di un personaggio si apre la relativa scheda (ritratto, conteggio battute, elenco relazioni) dove è possibile cambiare il ritratto scegliendo tra i candidati.
- L’interruttore **Rendering tramite motore (sperimentale)** è condiviso con la mappa della trama: quando è attivo, i ritratti vengono renderizzati nella sandbox del motore. Usalo solo con giochi fidati e disattivalo in caso di errori.

## 11. Esporta gioco

Se viene rilevato il nome predefinito usato quando il campo è vuoto, viene tradotto solo quello. I nomi digitati dal giocatore restano invariati. Traduci il nome predefinito ed esporta di nuovo. Nei vecchi salvataggi senza traccia della scelta, anche un nome digitato identico a quello predefinito può apparire tradotto.

- **ZIP con struttura originale**　Se riesce, sostituisce il file con lo stesso nome.
- **Per piattaforma**　Seleziona almeno una piattaforma (PC / macOS / Android). Ogni lotto conserva i pacchetti per piattaforma.
- **Verifiche prima di esportare → Anteprima esportazione**　La correzione automatica può modificare le traduzioni e comportare costi per il modello.

Durante l’esportazione per Android, i download contribuiscono all’avanzamento complessivo. La quantità di dati trasferiti appare sopra la barra. Se la dimensione totale è ignota, viene mostrata solo la quantità di dati scaricati rilevata, senza percentuale. Durante la copia, la creazione del pacchetto e la verifica delle risorse dell’APK, sopra la stessa barra viene indicata la quantità di dati elaborati. Durante la firma e la sua verifica vengono mostrati i secondi trascorsi.

Estrai tutto lo ZIP Android e installa l’APK seguendo README.txt. Al primo avvio seleziona la cartella o tutti i file .rtdata insieme. La guida all’installazione e i messaggi dell’app per la selezione delle parti usano la lingua di destinazione del progetto. Il selettore di file di sistema usa la lingua del dispositivo.

![Esporta gioco](../screenshots/06-export.png)

**Risolvi conflitti omonimi** · Selezionato → Ritraduci con IA → Conferma → Salva

Viene creata solo una bozza. Potrebbero esserci costi.

Correggi una per una le variabili o i tag danneggiati; in caso contrario quelle voci manterranno il testo originale all’esportazione. Se una traduzione entra in conflitto con una voce omonima del glossario o un nome di personaggio, prevale la traduzione della voce.

Controllo traduzioni → Nomi / Stringhe / Dialoghi → Rivedi traduzione → Salva

Originale: `%dHP` · Errore `HP` · Rivedi traduzione `%d HP`

### Modalità di cambio lingua

- **Lingua di destinazione predefinita**: avvia il gioco fin dalla prima esecuzione nella lingua scelta senza aggiungere pulsanti.
- **Pulsante flottante**: mostra nell’angolo in alto a sinistra del menu principale e delle impostazioni un selettore trascinabile tra lingua originale e lingua tradotta, senza alterare l’interfaccia del gioco; la posizione spostata viene ricordata.
- **Pulsante integrato**: inserisce il pulsante direttamente nella schermata impostazioni del gioco; se non viene trovato alcun punto iniettabile nello script, questa opzione è disabilitata.
- Quando il gioco include già un proprio selettore di lingua, **Lingua di destinazione predefinita** e **Pulsante flottante** sono entrambi disabilitati: verifica dal menu originale del gioco di poter passare alla nuova traduzione.

Per i progetti provenienti da macOS puoi selezionare **Includi pacchetto applicazione macOS** (attivo per impostazione predefinita): lo ZIP esportato si apre come `.app` eseguibile con doppio clic; deselezionandolo si ottiene la stessa struttura di progetto della versione PC.

### Avvia esportazione

1. Inserisce le traduzioni di dialoghi e stringhe UI.
2. Scrive i blocchi `translate python` di sostituzione dei nomi dei personaggi.
3. Applica la mappatura dei font impostata in «Configurazione font».
4. Inserisce il selettore di lingua scelto.

Durante l’esportazione vengono verificati gli errori di compilazione. La correzione automatica può chiamare il modello, riscrivere una traduzione o saltare il testo incorporato problematico. Se l’esportazione continua a fallire, controlla lo script segnalato nel log dell’attività.

I file `.rpy` generati dalla decompilazione vengono rimossi automaticamente, così il pacchetto esportato esegue il bytecode originale del gioco e i file di traduzione vengono compilati dal motore al primo avvio. Nei progetti creati con versioni precedenti privi di quel backup, il pacchetto esportato include il bytecode ricompilato dall’SDK e l’app lo segnala nella pagina di esportazione e nel log dell’attività.

**ZIP con struttura originale**　L’archivio finale si trova in `exports/<nome-progetto>/<nome-progetto>-translated.zip`: estrailo per avviarlo; il pulsante «Apri cartella esportazioni» apre direttamente la cartella.

Controlla prima gli esempi nella lingua di destinazione e gli avvisi sui glifi mancanti. L’anteprima verifica solo un campione di caratteri; dopo l’esportazione controlla nel gioco a capo automatico, impaginazione da destra a sinistra, legature, troncamenti nei menu e ritorno alla lingua originale.

## 12. Aggiornamento versione / Riparazione progetto

### Aggiorna versione

Salva le modifiche e chiudi la scheda del progetto. Torna alla Home e cerca il progetto nella libreria.

Seleziona la nuova versione del gioco (cartella o ZIP). Le traduzioni esistenti, i nomi, il glossario e la guida di stile vengono conservati. I testi già tradotti vengono ereditati automaticamente in base all’originale; restano da tradurre solo le frasi aggiunte o modificate. Prima dell’aggiornamento viene eseguito un backup automatico con possibilità di ripristino.

Puoi aggiornare con una versione dello stesso gioco per un’altra piattaforma. Controlla il pacchetto del progetto prima di condividerlo, perché conserva i testi rimossi e le relative traduzioni. La traduzione viene ripristinata automaticamente solo se il testo originale ricompare nella stessa unità di script e nello stesso livello linguistico con una corrispondenza univoca.

Gestione progetti → Rapporto di aggiornamento

### Aggiornamento e ritorno a una versione precedente

Prima di aggiornare il software, esporta un pacchetto del progetto, arresta il servizio in background e copia l’intera cartella dati. Conserva a parte un backup esterno del gioco originale. Per tornare a una versione precedente, apri con la vecchia versione la copia salvata prima dell’aggiornamento e conserva separatamente le traduzioni prodotte nella nuova versione.

Durante l’installazione puoi scegliere manualmente la lingua: al primo avvio viene proposta la lingua di visualizzazione di Windows (o l’inglese se non disponibile). Gli aggiornamenti mantengono l’ultima scelta e la disinstallazione usa la lingua scelta in fase di installazione. In Windows la disinstallazione conserva i dati per impostazione predefinita; in modalità interattiva puoi confermare l’eliminazione dei dati dell’app nella cartella indicata (inclusi progetti e backup locali), mentre la disinstallazione silenziosa conserva sempre i dati.

**Windows · v0.1.0–v0.5.16**　Il programma di disinstallazione di Windows elimina l’intera cartella di installazione. Conserva dati e backup al di fuori di tale cartella.

Dopo l’aggiornamento, verifica anzitutto la cartella dati effettiva in «Configurazione percorsi», poi controlla traduzioni, numero di personaggi e capacità del modello. Se scompaiono dei personaggi o gli identificatori dei livelli di traduzione differiscono solo per maiuscole/minuscole, conserva sia il database originale sia la copia aggiornata e sospendi qualsiasi scrittura in blocco.

Quando apri per la prima volta un vecchio progetto, verifica prima la lingua di destinazione e il livello di scrittura attivo. Confermare la lingua non converte le traduzioni. Esamina l’anteprima delle voci interessate prima di decidere se migrare, archiviare o ripristinare.

### Ripara progetto

La struttura del database si aggiorna automaticamente all’apertura del progetto senza bisogno del gioco originale; i normali aggiornamenti dell’app non richiedono una riparazione. I progetti creati prima della v0.5.12 o privi di versione registrata possono usare una vecchia disposizione delle risorse e la panoramica suggerisce una prova di esecuzione. Se non trovi il gioco originale puoi continuare a tradurre, esportare prima un pacchetto di backup del progetto e poi provare il gioco esportato. Il bytecode originale e la struttura degli archivi non salvati nei vecchi progetti non possono essere ricostruiti dalle sole traduzioni. Se il gioco esportato presenta anomalie, usa preferibilmente il backup associato oppure recupera il gioco originale della stessa versione per riparare il progetto.

Puoi anche avviare manualmente «Ripara progetto» in qualsiasi momento dalla scheda del progetto in «Gestione progetti» o dalla sezione «Azioni progetto» della panoramica. Seleziona la **cartella o lo ZIP del gioco originale** (anche della stessa versione); non usare un gioco già esportato da questo strumento. Traduzioni, nomi, glossario e guida di stile vengono conservati senza dover creare un nuovo progetto né ritradurre tutto. La riparazione condivide gli stessi meccanismi di backup, ereditarietà e ripristino in caso di errore dell’aggiornamento di versione.

## 13. Impostazioni prompt

La lingua dell’interfaccia determina quale raccolta di prompt viene usata. L’area di lavoro consente di visualizzare in anteprima i modelli di altre lingue, copiarli nella bozza, importare/esportare singoli modelli e consultare la cronologia per lingua. Prima di salvare verifica la lingua modificata e l’ambito del progetto. Le regole della lingua di destinazione sono condivise tra tutte le lingue dell’interfaccia. Cambiare lingua dell’interfaccia non traduce né elimina automaticamente i modelli personalizzati esistenti.

`[[target_language]]` viene sostituito con la lingua di destinazione del progetto e `[[target_language_rules]]` con le regole specifiche di quella lingua. Nella categoria «Regole linguistiche» puoi cercare, modificare, confrontare o ripristinare le regole di una determinata lingua. Cambiare la lingua dell’anteprima offline influisce solo sull’esempio e non modifica il progetto.

Al primo utilizzo di un vecchio modello personalizzato privo delle variabili di destinazione, il programma si mette in pausa elencando gli elementi mancanti: puoi modificarlo, usare una copia del modello integrato solo per questo progetto, confermare di mantenerlo oppure annullare. Se scegli di mantenerlo, il testo originale resta intatto e le variabili mancanti non vengono aggiunte automaticamente. Dopo aver salvato la scelta, avvia nuovamente l’operazione. Se il contenuto o l’origine del modello cambia, può essere richiesta una nuova conferma.

Le attività pianificate leggono le regole dal progetto a cui appartengono. Se trovano un modello non confermato, non inviano alcuna richiesta al modello IA: controlla l’ultimo stato nel Centro attività, apri il progetto interessato e avvia manualmente la stessa operazione per confermare il modello.

- **Modelli operativi**: modificabili direttamente. È consigliabile collocare prima le istruzioni fisse e il formato di output, e alla fine i materiali di riferimento e il testo originale.
- **Modelli di protocollo**: richiedono prima «Sblocca modifica avanzata». Se mancano variabili obbligatorie o marcatori fissi, correggi secondo gli avvisi prima di salvare.
- **Regole di sola lettura**: includono lo strumento di invio della traduzione a lotti, gli strumenti di revisione approfondita, la protezione dei marcatori dei nomi e il test di connessione. Non possono essere sovrascritte tramite importazione né ripristinate ai valori predefiniti.

Fai clic su «Anteprima richiesta» per esaminare messaggi e strumenti su esempi sintetici. L’anteprima viene generata in locale, non usa il testo del gioco e non invia richieste al modello. Volume di input e prefisso comune continuo sono stimati su due campioni; per riscontri effettivi di cache e costi fai riferimento alle statistiche di utilizzo e alle fatture del fornitore. Le richieste di follow-up omettono le risposte intermedie del modello.

Prima di salvare puoi confrontare le differenze rispetto al modello integrato, globale o del progetto. L’esportazione JSON include la bozza corrente: fai attenzione a eventuali contenuti personalizzati. L’importazione verifica ID e versione del modello. Importazione e ripristino dalla cronologia sostituiscono solo il contenuto dell’editor: la modifica diventa effettiva solo facendo clic su «Salva». Per ciascun modello vengono conservate in locale fino alle ultime 10 versioni personalizzate sostituite o rimosse, separatamente per l’ambito globale e per il progetto corrente. Se il modello è stato modificato in un’altra finestra o è cambiato progetto, esporta prima la bozza e poi aggiorna.

- **Globale (tutti i progetti)**: si applica a tutti i progetti.
- **Questo progetto**: si applica solo al progetto corrente e prevale sul globale (le voci non sovrascritte continuano a usare il globale).

### Marcatori fissi

Modificare il protocollo può compromettere il parsing e la cache. Prima di salvare conserva sempre le variabili obbligatorie e i marcatori fissi.

- `[[x]]` **Inserimento diretto**: inserisce il valore di `x` così com’è. Se vuoto resta vuoto e il testo circostante viene inviato normalmente.
- `[[?x]]` indica un paragrafo facoltativo: se il valore è vuoto, scompare l’intero paragrafo insieme a una riga vuota.
- `#` righe di commento: rimosse automaticamente prima dell’invio all’IA.

Gli a capo usano le normali interruzioni di riga del modello; i tag non controllano l’impaginazione. Fai clic sui pulsanti dei segnaposto in basso per inserirli nella posizione del cursore. Eliminare un segnaposto impedisce l’iniezione del relativo contenuto: presta attenzione agli avvisi di convalida della bozza.

## 14. Log dell’applicazione

Home → Impostazioni → Log dell’applicazione

In «Log dell’applicazione» puoi cercare nei log entro il periodo di conservazione e filtrarli per livello e modulo. Fai clic su un evento nella sequenza temporale o nell’elenco per leggerne i dettagli. Attiva «Segui log più recenti» per l’aggiornamento automatico.

I log dell’applicazione vengono salvati giornalmente in locale. Per impostazione predefinita vengono conservati per 30 giorni; il periodo è modificabile in «Impostazioni log».

Ridurre il periodo elimina definitivamente i log scaduti senza possibilità di recupero.

In «Impostazioni log» puoi vedere la cartella dei log, esportare un pacchetto diagnostico con dati sensibili oscurati o attivare temporaneamente i log dettagliati. Al riavvio del servizio i log dettagliati si disattivano automaticamente. Questa opzione non influisce sul registro delle chiamate al modello.

La sequenza temporale sia dei log dell’applicazione sia del log delle richieste supporta zoom con rotellina, trascinamento panoramico e scorrimento tenendo premuto `Shift`. Usa i tasti freccia per selezionare gli eventi e fai clic su «Centra» per tornare all’elemento selezionato.

## 15. Attività pianificate

Permette di eseguire attività automaticamente a un orario stabilito. È ideale per la traduzione a lotti nelle fasce orarie scontate del fornitore: la imposti prima di dormire e controlli i risultati il giorno dopo. Crea un’attività da «Home → Flusso → Attività pianificate» nella barra laterale, configurando gli stessi parametri dell’esecuzione immediata (ambito di traduzione, modalità nomi, opzioni di esportazione, ecc.) e scegliendo il **progetto di destinazione**: all’orario previsto l’attività carica le risorse di quel progetto in modo indipendente, senza dipendere dal progetto aperto nell’interfaccia.

Se rinomini un progetto, le attività pianificate usano il nuovo nome del progetto e vengono sospese. Puoi riattivarle dopo averle controllate. Se elimini il progetto, le pianificazioni perdono validità. Un nuovo progetto con lo stesso nome non le eredita.

- **Conto alla rovescia**: imposta un ritardo in minuti, ore o giorni; dopo l’esecuzione si disattiva automaticamente.
- **Orario preciso**: si avvia una volta all’ora indicata oppure **ogni giorno**.
- **Fascia oraria**: si avvia automaticamente ogni giorno nella finestra `HH:MM–HH:MM` (può attraversare la mezzanotte, ad esempio `23:00–05:00`); **alla fine della fascia le attività in corso vengono annullate automaticamente** (lasciando terminare il lotto corrente). Può essere impostata una sola volta o con ripetizione giornaliera.

- Gli orari o le fasce saltate (PC spento o servizio fermo) **non vengono recuperate**.
- Le attività avviate confluiscono nel Centro attività, dove gestisci avanzamento, errori e conferme; le attività interattive come l’estrazione dei testi incorporati si fermano su «In attesa di conferma».
- Puoi pianificare 15 tipi di attività. La scansione automatica dei testi incorporati usa solo regole locali, senza chiamare il modello né chiedere conferma. La verifica riguarda solo il backup del gioco originale già collegato al progetto di destinazione.
- Tipi di attività supportati: traduzione a lotti di dialoghi/UI, traduzione dei nomi e analisi dei personaggi, separatamente o insieme, esportazione gioco, estrazione testi incorporati, ricostruzione del contesto delle stringhe UI, costruzione mappa trama / mappa relazioni, esportazione pacchetto progetto e nuovo tentativo per voci non completate.

Le attività pianificate leggono le regole dal progetto a cui appartengono. Se trovano un modello di prompt non confermato, non inviano alcuna richiesta al modello IA: controlla l’ultimo stato nel Centro attività, apri il progetto interessato e avvia manualmente la stessa operazione per confermare il modello.

## 16. Integrazione MCP

![Integrazione MCP](../screenshots/12-mcp.png)

Attivala dalla barra laterale in «Impostazioni → Integrazione MCP». L’endpoint ha la forma:

```
http://127.0.0.1:7861/mcp/
```

La variabile d’ambiente `PORT` definisce la porta preferita del servizio locale (predefinita 7861). MCP usa la porta su cui è in ascolto il servizio locale. Se l’indirizzo cambia, copia il nuovo URL di MCP con un clic dalle impostazioni e aggiornalo nei client esterni.

Per client MCP generici scegli il trasporto `Streamable HTTP` e inserisci l’URL effettivo mostrato nelle impostazioni; se hai impostato un token, aggiungi l’intestazione `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Ambito degli strumenti

L’impostazione predefinita «Selezionati» espone strumenti di flusso ad alto livello. «Tutti» consente di chiamare anche gli strumenti generati dai singoli endpoint API.

Dopo aver cambiato ambito, riconnetti il client per aggiornare l’elenco degli strumenti.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Flusso per attività lunghe

1. Chiama uno strumento `start_*` → restituisce `{job_id}`;
2. Chiama `wait_job(job_id)` per attendere (fino a 60 secondi per impostazione predefinita, ripetibile);
3. Se restituisce `waiting_input` (ad esempio conferma di una traduzione già presente o revisione di testi incorporati), costruisci la risposta in base a `question.type` e chiama `answer_job`, poi prosegui con `wait_job`;
4. `succeeded` → `result` → `path` / `download_url`

### Operazioni pericolose e sicurezza

- Eliminazione di progetti, importazioni con sovrascrittura e azioni analoghe richiedono esplicitamente `confirm=true`; in caso contrario lo strumento rifiuta l’operazione e ne spiega le conseguenze.
- L’endpoint MCP è in ascolto solo in locale; il token facoltativo protegge solo `/mcp` e **non intercetta `/api`** (la WebUI e gli altri processi locali continuano ad accedere direttamente all’API con lo stesso livello di fiducia previsto quando MCP è disattivato).
- Quando il token è configurato, le richieste prive di un’intestazione Bearer valida ricevono errore `401`; le richieste provenienti da browser con intestazione `Origin` vengono sempre rifiutate (per impedire a pagine web malevole di accedere all’MCP locale).

## 17. Font dell’applicazione

L’applicazione non include font preinstallati. Aggiungi font che supportino i caratteri della lingua di destinazione e siano legalmente distribuibili.

- L’elenco mostra tutti i font disponibili nell’app: nome, formato, dimensione e posizione. L’anteprima di ogni font di sistema usa testo di esempio nella lingua attuale dell’interfaccia dell’app.
- **Aggiungi font**: seleziona file `.ttf`, `.otf` o `.ttc` dal computer (anche più file alla volta). I font vengono copiati nella cartella `fonts` dentro la cartella dati.
- **Elimina**: puoi eliminare i font presenti nella cartella dati. Se un font è usato come sostituto da qualche progetto, vengono prima elencati i progetti interessati per la conferma. I font nella cartella del programma non possono essere eliminati.
- Per i font che il browser non può mostrare direttamente, inclusi `.ttc`, viene tentata un’anteprima come immagine del motore. Non è garantita la visualizzazione di tutti i glifi. Questi font possono comunque essere usati per la sostituzione durante l’esportazione.

Per esportare il gioco occorre almeno un font nell’applicazione; se non ce ne sono, l’esportazione si interrompe con un avviso.

## 18. Configurazione font

La configurazione dei font del progetto e le anteprime di esportazione con un file di font mostrano insieme la lingua di destinazione e quella dell’interfaccia, una sola volta se coincidono. Se la lingua originale del gioco è nota e diversa da entrambe, le impostazioni dei font del progetto mostrano un esempio anche in quella lingua. L’anteprima mostra solo un campione di caratteri. Controlla prima gli esempi e gli avvisi sui glifi mancanti; dopo l’esportazione controlla nel gioco a capo automatico, impaginazione da destra a sinistra, legature, troncamenti nei menu e ritorno alla lingua originale.

Qui scegli con quale font sostituire ogni font del gioco durante l’esportazione. La configurazione viene salvata nel progetto e diventa effettiva dopo una nuova esportazione.

- **Font sostitutivo predefinito**: all’esportazione tutti i font rilevati vengono sostituiti per impostazione predefinita con questo font.
- **Font rilevati**: provengono da tre fonti: font integrati del motore, file di font nella cartella del gioco e font negli archivi del gioco. Ogni riga mostra l’anteprima del font originale, la scelta di sostituzione e l’anteprima dopo la sostituzione.
- Per ciascun font puoi scegliere una delle tre opzioni seguenti:
- **Segui font predefinito**: sostituisce con il font sostitutivo predefinito scelto sopra.
- **Non sostituire**: mantiene il font originale del gioco, utile quando supporta già tutti i glifi necessari.
- **Font specifico**: sostituisce con un altro font presente nell’applicazione.
- Anche se lo script del gioco richiama il font con maiuscole/minuscole diverse o con una barra iniziale rispetto al nome del file, l’esportazione lo sostituisce correttamente.

Quando manca un file di font per l’anteprima, la pagina lo segnala esplicitamente. Per i font che il browser non può interpretare direttamente, inclusi `.ttc`, viene tentata un’anteprima come immagine del motore, senza garanzia per tutti i glifi. La sostituzione dei font non viene compromessa.

## 19. Statistiche di utilizzo

Home → Impostazioni → Statistiche di utilizzo

L’aggiornamento automatico mantiene pagina, ordinamento e posizione di scorrimento. Il rapporto indica le tariffe mancanti identificabili e il numero di richieste interessate da ciascuna.

Scegli l’intervallo di date e filtra per progetto, fornitore, modello, attività o stato. Visualizza gli andamenti per ora, giorno, mese o anno. Scegli la colorazione per modello, tipo di token o progetto e passa il cursore sulle barre per i dettagli; fai clic su una barra per ingrandire quel periodo.

La sequenza temporale nel «Log richieste» copre tutti i record conservati che corrispondono ai filtri. Fai clic su un punto della sequenza o su una riga della tabella per aprire la finestra con richiesta, risposta, consumo e durata. Attiva «Segui più recenti» per l’aggiornamento automatico; una selezione manuale sospende il tracciamento automatico.

Il registro delle chiamate ai modelli viene salvato nel file locale `app.db`. I dettagli delle circa 500 richieste più recenti possono contenere testo del gioco e traduzioni: fai attenzione prima di condividerli. Svuotare i dettagli elimina richieste e risposte di tutti i progetti ma conserva i totali di utilizzo.

L’input viene suddiviso in input standard, lettura da cache e scrittura in cache. Le quote non attribuibili con certezza compaiono come input non suddiviso, mentre le metriche non segnalate compaiono come sconosciute.

In «Configura prezzi» scegli la valuta e inserisci i prezzi unitari per milione di token per quattro voci: input standard, output, lettura da cache e scrittura in cache. Un campo vuoto indica prezzo sconosciuto; `0` indica che quella specifica voce è gratuita (non l’intero servizio). Valute diverse vengono sommate separatamente.

Attivando la tariffazione per fascia oraria puoi scegliere l’ora locale della richiesta oppure un fuso UTC fisso. Le fasce possono attraversare la mezzanotte, includono il minuto iniziale, escludono il minuto finale e non possono sovrapporsi. Le ore non coperte usano la tariffa predefinita. Se un record storico manca della precisione temporale necessaria a determinare la tariffa applicabile, mantiene il costo originale.

Per impostazione predefinita le tariffe si applicano solo alle richieste inviate dopo il salvataggio. Selezionando «Sovrascrivi costi storici» e confermando, vengono ricalcolati con le nuove tariffe solo i record della configurazione, dell’endpoint e del modello correnti che possono essere tariffati con precisione. I record non determinabili mantengono il valore precedente e i dati di tariffazione originali vengono comunque conservati.

Dopo aver cambiato fornitore o indirizzo API, imposta nuovamente le tariffe.

**Home → Impostazioni → Statistiche di utilizzo → Quote e budget · Solo accesso locale**

- **Limite condiviso di richieste simultanee · RPM · TPM** I limiti sono condivisi da tutti i progetti. RPM limita le richieste al minuto e TPM i token al minuto. 0 disattiva il relativo limite.
- **Limite di spesa giornaliero** L’avviso di budget è solo una notifica. Il budget rigido blocca le richieste se il saldo è insufficiente, mancano le tariffe o il tetto di spesa non è verificato. Imposta il limite giornaliero per valuta e scostamento UTC. Prima di ogni tentativo, anche se ripetuto, il budget rigido riserva il costo massimo di input e output fatturabili. Blocca le richieste anche se la valuta non è coperta o il saldo è ignoto.
- **Input fatturabile massimo per modello (Token)** Inserisci il limite per richiesta verificato con il fornitore, inclusi messaggi, strumenti e cache.
- **In attesa di verifica → Verifica costo** Usa la fattura del fornitore. Non inserire 0 se il costo è ignoto. Ometti chiavi e contenuto dei messaggi. In caso di superamento dell’importo riservato, verifica il costo in «Contabilizzato» prima di inviare altre richieste.

> Dopo l’aggiornamento dalla v0.5.16, i vecchi dettagli delle richieste conservati restano consultabili ma non vengono sommati nei totali di utilizzo. Per verificare gli addebiti storici fai riferimento alle fatture del fornitore.

## 20. Preferenze

**Preferenze → Servizio LAN** · Disattivato per impostazione predefinita. Dopo l’attivazione usa HTTPS. Attiva solo su reti affidabili. Chi accede può modificare progetti, eseguire attività e usare i modelli a pagamento configurati.

Per impostazione predefinita, il servizio locale prova prima la porta 7861 e il servizio LAN la 7862. Se la porta preferita è occupata o riservata dal sistema, il servizio sceglie automaticamente una porta libera e mostra sia l’indirizzo preferito sia quello effettivo. Le impostazioni restano invariate. Al prossimo avvio il servizio riproverà prima la porta preferita. Trovi l’indirizzo HTTPS attuale nelle impostazioni del servizio LAN.

Se dopo aver cambiato rete il vecchio indirizzo non funziona più, verifica l’indirizzo IPv4 locale suggerito per questo computer, poi fai clic su «Applica impostazioni». Se lasci vuoto il campo della password, la password attuale rimane invariata.

- Consenti accesso LAN → LAN IPv4 → Porta (7862) → Password di accesso (Almeno 12 caratteri) → Applica impostazioni
- `https://192.168.1.10:7862` · Utente `rt` · Prima di accedere verifica l’impronta SHA-256 del certificato autofirmato.
- Gestito da variabili di ambiente · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Almeno 12 caratteri)
- **Scegli file** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Percorso → Lettura diretta senza caricamento. Puoi selezionare il pacchetto principale e le sue parti insieme.
  - LAN → HTTPS

Per impostazione predefinita la lingua del software segue quella di sistema. Nelle preferenze puoi cambiare la lingua di interfaccia, set completo di prompt e nuove analisi generate. La lingua di destinazione predefinita dei nuovi progetti segue quella del software, ma può essere cambiata nelle preferenze o alla creazione del progetto. I progetti esistenti mantengono la propria destinazione fissa. Cambiare lingua dell’interfaccia non riscrive le traduzioni dei giochi, le analisi già generate né le attività in corso. La prossima esecuzione di un’attività pianificata adotterà la lingua attuale del software.

Le preferenze vengono salvate automaticamente. Se il salvataggio fallisce, fai clic su «Riprova salvataggio». La migrazione della cartella dati richiede comunque una conferma separata. Nelle Preferenze trovi le informazioni sull’app e il controllo degli aggiornamenti.

Se aggiorni da una versione precedente su un sistema non in cinese, controlla prima la lingua del software. I vecchi modelli personalizzati in cinese semplificato restano salvati sotto cinese semplificato: per continuare a usarli torna al cinese semplificato oppure copiali nella bozza della lingua corrente in «Impostazioni prompt», verificali e salvali.

Dopo l’aggiornamento puoi scegliere «Mantieni configurazione attuale» oppure «Avvia procedura guidata». Mantenere la configurazione attuale non attiva il backup automatico del gioco originale.

Per modificare i giorni di conservazione dei log vai in «Log dell’applicazione → Impostazioni log».

## 21. Lingue del progetto

Quando apri per la prima volta un vecchio progetto, verifica prima la lingua di destinazione e il livello di scrittura attivo. Confermare la lingua non converte le traduzioni. Esamina l’anteprima delle voci interessate prima di decidere se migrare, archiviare o ripristinare.

Correggere la lingua di origine rilevata non cambia la lingua di destinazione. Aggiornamento di versione, riparazione e importazione del pacchetto di progetto mantengono la destinazione originale del progetto. L’importazione tra progetti è consentita solo tra progetti con la stessa lingua di destinazione; cinese semplificato e cinese tradizionale non possono essere importati direttamente l’uno nell’altro. Se un vecchio progetto contiene un livello di traduzione non riconosciuto, esegui prima un backup e poi verifica la lingua delle traduzioni esistenti nel pannello «Lingue del progetto». Confermare la lingua non converte le traduzioni esistenti.

### Modalità lingua di origine

Rilevamento automatico → Specifica manualmente / Sconosciuta (conservativa)

Ripetere il rilevamento aggiorna solo i risultati e le prove del rilevamento offline, conservando le lingue bloccate manualmente e le sostituzioni manuali; prima di cambiare modalità o lingua viene sempre mostrata l’anteprima dell’impatto.

La sostituzione su singola riga prevale su quella per file/scena, che a sua volta prevale sull’impostazione del progetto o sul rilevamento automatico locale.

### Livello di scrittura attivo

Il livello attivo distingue tra maiuscole e minuscole (ad esempio `game/tl/chinese/` e `game/tl/tchinese/`). I vecchi livelli di sola lettura possono essere consultati e migrati; i livelli inattivi possono essere archiviati o ripristinati con anteprima.

- La migrazione compila solo le voci non tradotte del livello attivo senza sovrascrivere traduzioni esistenti o associazioni manuali; le voci esclusive del livello di origine e i file originali dei livelli non di destinazione restano intatti in sola lettura.
- L’archiviazione sposta fuori dalla tabella principale solo le vecchie righe confermate di livelli inattivi e salva uno snapshot completo per il ripristino; il livello attivo non viene modificato e una normale nuova scansione non esegue archiviazioni.
- Il ripristino ricostruisce fedelmente dallo snapshot del lotto gli ID originali, i modelli, le traduzioni, le conferme manuali e i riferimenti associati, senza sovrascrivere i dati aggiunti successivamente.

## 22. Panoramica progetto

Apri il Centro attività dalla barra laterale della Home. In un progetto, apri il Centro attività dalla barra superiore. Questa voce non compare nella barra laterale del progetto. Cambia tema nella barra delle schede e vai in Preferenze per vedere la versione e cercare aggiornamenti.

Controlli pre-traduzione → Revisione associazioni nomi / Revisione testi incorporati

Verifica prima nomi dei personaggi, glossario e guida di stile, poi traduci a lotti stringhe UI e dialoghi. Prima di esportare controlla font, variabili e tag. Estrai il pacchetto finale e verifica nel gioco menu, salvataggi e diramazioni.

### Centro attività

Nel progetto sono disponibili una barra di stato e un pannello attività a scomparsa. Le attività in background continuano anche se torni alla Home o chiudi la scheda di un progetto.

Le attività precedenti di cui si può confermare il progetto di origine sono visibili in sola lettura in quel progetto. Se non è possibile confermare il progetto di origine, puoi consultare i relativi record nel Centro attività della Home.

Per i passaggi misurabili, sopra la barra di avanzamento complessiva vengono indicati la quantità elaborata e il totale, ad esempio `12/30` o `80/200 MiB`.

Il registro sotto la barra di avanzamento mostra fasi, lotti e risultati con l’orario. L’app rifiuta le nuove attività e le normali modifiche in conflitto con un’attività in corso. Mentre il modello traduce puoi salvare le traduzioni manualmente. Le operazioni distruttive come la cancellazione in blocco delle traduzioni interessate sono bloccate. Riprova al termine dell’attività in corso.

Se chiudi il browser, le attività continuano finché il servizio in background resta in esecuzione. Riapri l’interfaccia per seguirne l’avanzamento. Arrestare il servizio interrompe le attività.

In caso di errore o interruzione, controlla prima l’attività originale nel Centro attività. Se è disponibile il nuovo tentativo, verranno elaborate solo le voci non completate dell’ambito originale. Se l’ambito non può essere verificato, torna alla pagina originale e seleziona nuovamente le voci. Le richieste già inviate al fornitore possono comunque comportare addebiti.

### Statistiche di utilizzo

Il registro delle chiamate ai modelli viene salvato nel file locale `app.db`. I dettagli delle circa 500 richieste più recenti possono contenere testo del gioco e traduzioni: fai attenzione prima di condividerli. Svuotare i dettagli elimina richieste e risposte di tutti i progetti ma conserva i totali di utilizzo.

### Domande frequenti

- **Dopo l’aggiornamento l’elenco dei progetti è vuoto.** Vai in «Configurazione percorsi» e verifica la cartella dati e l’eventuale unità esterna. Conserva sia la vecchia sia la nuova cartella e migra solo dopo aver individuato la posizione dei vecchi progetti. Non sovrascrivere i dati originali con una cartella vuota.
- **Le traduzioni esistono, ma dopo l’esportazione compare il testo originale.** In «Lingue del progetto» confronta il livello attivo con l’identificatore di lingua negli script prestando attenzione a maiuscole e minuscole, poi controlla le voci non localizzate e gli avvisi su variabili e tag. Fai prima un backup e guarda l’anteprima delle voci interessate per evitare di ritradurre a pagamento.
- **Una vecchia attività non mostra il pulsante Riprova.** Quando manca l’ambito dell’attività originale, il contenuto del progetto è cambiato o non restano voci da completare, controlla prima i risultati già salvati e poi torna alla pagina originale per selezionare le voci ancora da tradurre.
