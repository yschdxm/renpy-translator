# Traduttore per Ren'Py · Guida all’uso

[README](README.md) · [Scarica](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Usa lo strumento di traduzione per Ren'Py per importare la cartella di un gioco o un file ZIP in un progetto locale, rivedere le traduzioni ed esportare una copia del gioco da provare.

> Importa solo giochi di cui ti fidi e che hai il permesso di elaborare. Le richieste al modello possono contenere testo originale, traduzioni e contesto e possono comportare costi. Fai prima una prova con una piccola quantità di testo.

Configurazione del modello → Gestione dei progetti → Nomi e personaggi → Stringhe dell’interfaccia → Dialoghi → Configurazione dei font → Esportazione del gioco

## 1. Configurazione del modello

![Configurazione del modello](../screenshots/07-settings.png)

Scegli un fornitore o specifica un endpoint compatibile personalizzato. Inserisci la chiave e l’ID del modello e controlla la finestra di contesto e la lunghezza massima dell’output. Prova la connessione, salva la configurazione e attivala.

La configurazione attiva si applica a tutti i progetti. Il recupero dell’elenco dei modelli consulta solo il catalogo. Inserisci i limiti effettivi del servizio. Il ragionamento può consumare parte della quota di output. Se dopo un aggiornamento la lunghezza massima dell’output è vuota, inseriscila di nuovo.

Nelle impostazioni avanzate puoi regolare la temperatura e la modalità di ragionamento. La cache esplicita è disattivata per impostazione predefinita ed è disponibile solo per alcune combinazioni di endpoint e modello. La scrittura nella cache o la conservazione dei dati possono comportare costi.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Configurazione dei percorsi

![Configurazione dei percorsi](../screenshots/11-paths.png)

Il programma cerca l’SDK in base alla versione del motore e prova a scaricarlo se manca. Se viene usata una versione alternativa, consulta il registro dell’attività. Prima della migrazione, attendi la fine delle attività e seleziona una cartella vuota. Lascia aperto il programma durante la migrazione.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Prima di aggiornare il software, esporta un pacchetto del progetto, arresta il servizio in background e copia l’intera cartella dei dati. Conserva una copia di sicurezza separata dei file del gioco. Per tornare indietro, apri con la vecchia versione la copia precedente all’aggiornamento e conserva a parte le traduzioni prodotte con la versione nuova.

> Salva un backup completo fuori da entrambe le cartelle e riserva spazio per una copia integrale. L’app copia e verifica i file prima del cambio e poi elimina solo gli originali identici. Per aggiornare l’app non occorre spostare i dati.

## 3. Gestione dei progetti

![Gestione dei progetti](../screenshots/01-projects.png)

Quando crei un progetto, scegli una delle 41 lingue di destinazione. Per impostazione predefinita, la lingua di destinazione segue quella dell’interfaccia. Puoi anche specificarla nelle preferenze. Per tradurre in un’altra lingua, crea un nuovo progetto a partire dal gioco originale.

Seleziona la cartella del gioco originale che contiene la sottocartella game. Puoi anche caricare un file ZIP o creare un progetto da un backup. Se manca il codice sorgente, potrebbe servire unrpyc. Se viene rilevata una traduzione nella lingua di destinazione, puoi conservarla, rimuoverla solo dalla copia di lavoro oppure annullare.

![Gestione dei progetti](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Il pacchetto del progetto conserva il lavoro di traduzione. La copia di sicurezza del gioco originale serve per le riparazioni o per creare un altro progetto. Il gioco esportato serve per le prove. I tre elementi non sono intercambiabili.

### Backup del gioco

L’eliminazione del progetto conserva il backup del gioco originale. Per un vecchio progetto puoi aggiungere un backup della stessa versione. Se cambi la cartella esterna dei backup, quelli precedenti rimangono dove sono. Prima di fare pulizia, controlla i progetti associati.

`backups/originals/` · SHA-256

## 4. Nomi e personaggi

![Nomi e personaggi](../screenshots/02-names.png)

Definisci prima i nomi tradotti dei personaggi principali. Le operazioni in blocco compilano solo i campi vuoti. L’opzione per conservare il nome originale influisce sui testi già associati. Cancellando i nomi tradotti si rimuovono quelli inseriti manualmente per i personaggi selezionati. Cancellando l’analisi si rimuovono solo i profili.

### Revisione delle associazioni dei nomi

Confronta originale e traduzione, quindi conferma, associa manualmente o ignora la voce. Puoi annullare le azioni sulle voci già elaborate. La casella nell’intestazione della lista seleziona i risultati filtrati di tutte le pagine. Controlla il totale prima di inviare.

Verifica prima quali voci saranno sottoposte a revisione e come verranno gestiti i risultati esistenti. Per la revisione dei nomi dei personaggi puoi generare solo suggerimenti oppure applicare automaticamente i risultati che soddisfano i criteri. Se annulli un gruppo di modifiche, le modifiche successive vengono mantenute.

> Importa solo giochi di cui ti fidi e che hai il permesso di elaborare. Le richieste al modello possono contenere testo originale, traduzioni e contesto e possono comportare costi. Fai prima una prova con una piccola quantità di testo.

## 5. Stringhe dell’interfaccia

![Stringhe dell’interfaccia](../screenshots/03-strings.png)

Cerca nel testo originale o tradotto. La casella nell’intestazione seleziona la pagina corrente e il menu consente di selezionare tutti i risultati filtrati. La traduzione degli elementi selezionati compila solo i campi vuoti. Fai clic su una traduzione per modificarla e premi Ctrl/⌘+Enter per salvarla. Prima di sostituire in blocco, controlla variabili e tag nell’anteprima.

### Testi incorporati

La scansione locale non chiama il modello. Controlla il codice sorgente per evitare di scambiare le chiavi della logica interna per testo da visualizzare. La revisione con l’IA invia il codice pertinente. Applicando l’estrazione vengono elaborate tutte le voci in attesa, a prescindere dal filtro corrente.

In caso di errore o interruzione, controlla prima l’attività originale nel centro attività. Se puoi riprovare, verranno elaborate soltanto le voci incompiute della selezione originale. Se non riesci a verificare la selezione, torna alla pagina originale e seleziona di nuovo le voci. Le richieste già inviate possono comunque essere addebitate.

## 6. Dialoghi

![Dialoghi](../screenshots/04-dialogue.png)

Filtra per personaggio e usa il menu Altro per scrivere o generare una guida di stile. La modalità approfondita usa tutti i riferimenti. Quella leggera mantiene termini, nomi e suggerimenti di traduzione. La modalità esclusivamente a lotti omette il materiale di riferimento.

### Regolazione e arresto

Puoi impostare il numero di voci di riferimento nell’intervallo 0–200. Ogni lotto usa solo il contesto che precede la sua prima voce e la sua dimensione si regola automaticamente. Se scegli di fermarti dopo il lotto corrente, il programma attende le risposte alle richieste già inviate e salva le traduzioni valide.

In caso di errore o interruzione, controlla prima l’attività originale nel centro attività. Se puoi riprovare, verranno elaborate soltanto le voci incompiute della selezione originale. Se non riesci a verificare la selezione, torna alla pagina originale e seleziona di nuovo le voci. Le richieste già inviate possono comunque essere addebitate.

## 7. Glossario

![Glossario](../screenshots/05-glossary.png)

Aggiungi il testo originale, la traduzione e il tipo. Filtra per provenienza e fai clic sulla traduzione per rivederla. Quando selezioni termini su più pagine, lo svuotamento rimuove solo le traduzioni e l’eliminazione cancella definitivamente i termini selezionati.

Quando il glossario è attivo, i termini pertinenti possono servire da riferimento per le traduzioni successive. La modifica dei termini non riscrive le traduzioni esistenti.

## 8. Esportazione e importazione delle traduzioni

Puoi esportare in Excel, Word, TXT o JSON. Quando reimporti un JSON, le voci vengono abbinate in base al testo originale. Inserisci le traduzioni riga per riga nel documento Word predisposto per la traduzione, mantenendo tipo, ambito, numero di righe e ordine. L’importazione tra progetti richiede la stessa lingua di destinazione. Controlla prima l’anteprima dei conflitti.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Il pacchetto del progetto conserva il lavoro di traduzione. La copia di sicurezza del gioco originale serve per le riparazioni o per creare un altro progetto. Il gioco esportato serve per le prove. I tre elementi non sono intercambiabili.

## 9. Mappa delle diramazioni della trama

![Mappa delle diramazioni della trama](../screenshots/09-story-graph.png)

Dopo aver generato la mappa, puoi espandere i rami, cercare scene o andare direttamente ai finali. Una nuova generazione può chiamare di nuovo il modello. Alcuni salti dinamici potrebbero mancare. I riepiloghi dell’IA sono indicativi. Il rendering sperimentale tramite il motore esegue il codice del gioco. Attivalo solo per i giochi di cui ti fidi.

## 10. Mappa delle relazioni tra personaggi

![Mappa delle relazioni tra personaggi](../screenshots/10-relations.png)

Filtra per fazione o controlla quali personaggi compaiono insieme. L’IA può dedurre relazioni errate e puoi aggiungerne a mano. Le relazioni aggiunte manualmente vengono mantenute quando rigeneri la mappa. L’interruttore del rendering tramite il motore è condiviso con la mappa della trama.

## 11. Esportazione del gioco

![Esportazione del gioco](../screenshots/06-export.png)

Aggiungi prima i font e controlla le voci non tradotte e gli avvisi di esportazione. In base alle funzionalità supportate dal gioco, scegli la lingua predefinita, un controllo flottante o un pulsante integrato. Se è già presente un menu delle lingue, usalo per verificare il risultato dopo l’esportazione.

Correggi le variabili o i tag danneggiati in ogni voce interessata. Altrimenti, le voci manterranno il testo originale all’esportazione. In caso di conflitto con una voce omonima del glossario o con un nome di personaggio corrispondente, prevale la traduzione della voce.

Durante l’esportazione vengono verificati gli errori di compilazione. La correzione automatica può chiamare il modello, riscrivere traduzioni o saltare il testo incorporato che crea problemi. Se l’esportazione continua a non riuscire, individua lo script interessato nel registro dell’attività e controllalo.

`exports/<project>/<project>-translated.zip`

Controlla prima i nomi dei personaggi, la terminologia e lo stile, poi traduci l’interfaccia e i dialoghi in gruppi. Prima dell’esportazione, verifica caratteri, variabili e tag. Estrai il gioco esportato e prova menu, salvataggi e diramazioni direttamente nel gioco.

## 12. Aggiornamento della versione e riparazione del progetto

Quando esce una nuova versione del gioco, seleziona Aggiorna versione, fornisci la nuova versione del gioco originale e consulta il resoconto. I normali aggiornamenti dell’applicazione migrano automaticamente il database del progetto. Se un vecchio progetto dà problemi durante l’esportazione, riparalo con il gioco originale della stessa versione o con il backup associato. Evita di usare un pacchetto esportato già tradotto.

### Aggiornamento e ritorno a una versione precedente

Prima di aggiornare il software, esporta un pacchetto del progetto, arresta il servizio in background e copia l’intera cartella dei dati. Conserva una copia di sicurezza separata dei file del gioco. Per tornare indietro, apri con la vecchia versione la copia precedente all’aggiornamento e conserva a parte le traduzioni prodotte con la versione nuova.

> Puoi scegliere la lingua di installazione. La prima volta viene proposta la lingua di visualizzazione di Windows o, se non disponibile, l’inglese. Gli aggiornamenti propongono l’ultima scelta e la disinstallazione usa la lingua di installazione. In Windows la disinstallazione conserva i dati per impostazione predefinita. In modalità interattiva puoi confermare l’eliminazione dei dati dell’app nella cartella indicata, inclusi i progetti e i backup locali. La disinstallazione silenziosa conserva sempre i dati.

**Windows · v0.1.0–v0.5.16**　In Windows la disinstallazione elimina l’intera cartella di installazione. Salva i dati e i backup al di fuori di questa cartella.

Quando apri per la prima volta un vecchio progetto, verifica la lingua di destinazione e il livello in cui vengono scritte le modifiche. Confermare la lingua non converte le traduzioni. Visualizza in anteprima le voci interessate prima di decidere se migrarle, archiviarle o ripristinarle.

## 13. Impostazioni dei prompt

I modelli di prompt del progetto hanno priorità su quelli globali. La lingua dell’interfaccia determina quale serie di modelli viene usata. Le precedenti personalizzazioni in cinese semplificato restano disponibili in quella lingua. Se manca la variabile di destinazione, controlla il modello prima di confermare che vuoi mantenerlo o passare a quello integrato. L’anteprima offline usa esempi sintetici.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Registro dell’applicazione

Filtra per parola chiave, livello o modulo. Nelle impostazioni del registro puoi esportare un pacchetto diagnostico con i dati sensibili oscurati o attivare temporaneamente la registrazione dettagliata. I log vengono conservati per 30 giorni per impostazione predefinita. Ridurre il periodo elimina definitivamente i log scaduti. Le richieste al modello vengono registrate a parte.

`logs/` · `app.log`

### Registro delle richieste

I dettagli delle circa 500 richieste più recenti possono includere il testo originale e le traduzioni. Cancellare i dettagli elimina richieste e risposte di tutti i progetti e conserva i totali di utilizzo.

## 15. Attività pianificate

Seleziona il progetto e l’ambito, quindi imposta un conto alla rovescia, un orario o un intervallo. L’intervallo può oltrepassare la mezzanotte. Alla sua scadenza le attività in corso vengono annullate. Le esecuzioni saltate mentre il servizio è fermo non vengono recuperate. Se un modello di prompt è in attesa di conferma, controllalo manualmente prima di avviare l’attività.

`23:00–05:00`

Quando chiudi il browser, le attività proseguono finché il servizio in background rimane attivo. Riapri l’interfaccia per controllare l’avanzamento. L’arresto del servizio interrompe le attività.

In caso di errore o interruzione, controlla prima l’attività originale nel centro attività. Se puoi riprovare, verranno elaborate soltanto le voci incompiute della selezione originale. Se non riesci a verificare la selezione, torna alla pagina originale e seleziona di nuovo le voci. Le richieste già inviate possono comunque essere addebitate.

## 16. Integrazione MCP

![Integrazione MCP](../screenshots/12-mcp.png)

Dopo l’attivazione, copia l’endpoint effettivo e seleziona Streamable HTTP nel client. Riconnettiti quando passi dalla selezione di strumenti all’insieme completo o viceversa. Il token protegge solo l’endpoint MCP. L’API web locale è esclusa da questa protezione. Consenti operazioni solo ai client fidati.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Font nell’applicazione

Aggiungi font che includano i caratteri della lingua di destinazione e siano distribuibili. Puoi selezionare più file insieme. Se non ci sono font disponibili, l’esportazione si interrompe. Prima di eliminare un font, controlla quali progetti lo usano.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Configurazione dei font

Imposta il font di sostituzione predefinito per il progetto corrente. Puoi anche mantenere i singoli font originali o sostituirli con altri. Dopo una modifica, esporta di nuovo e controlla nel gioco i caratteri mancanti, le legature, le interruzioni di riga e l’impaginazione da destra a sinistra.

Controlla prima i nomi dei personaggi, la terminologia e lo stile, poi traduci l’interfaccia e i dialoghi in gruppi. Prima dell’esportazione, verifica caratteri, variabili e tag. Estrai il gioco esportato e prova menu, salvataggi e diramazioni direttamente nel gioco.

## 19. Statistiche di utilizzo

Filtra per periodo, progetto, fornitore e modello. Fai clic su una richiesta per vederne i dettagli. Imposta i prezzi per milione di token. Un campo vuoto indica un prezzo sconosciuto e zero indica che il servizio è gratuito. Puoi definire i prezzi per fascia oraria. Il ricalcolo dei costi storici richiede una conferma separata.

### Registro delle richieste

I dettagli delle circa 500 richieste più recenti possono includere il testo originale e le traduzioni. Cancellare i dettagli elimina richieste e risposte di tutti i progetti e conserva i totali di utilizzo.

`data/app.db`

> Dopo l’aggiornamento dalla v0.5.16, i dettagli conservati delle vecchie richieste restano visibili ma non rientrano nei totali. Verifica gli addebiti sulle fatture del fornitore.

## 20. Preferenze

Per impostazione predefinita l’applicazione segue la lingua di sistema, che influisce anche sui prompt e sulle nuove analisi. Cambiare la lingua dell’interfaccia lascia intatte le traduzioni esistenti. Le preferenze vengono salvate automaticamente. Se il salvataggio fallisce, puoi riprovare. La migrazione della cartella dei dati richiede una conferma separata.

Quando crei un progetto, scegli una delle 41 lingue di destinazione. Per impostazione predefinita, la lingua di destinazione segue quella dell’interfaccia. Puoi anche specificarla nelle preferenze. Per tradurre in un’altra lingua, crea un nuovo progetto a partire dal gioco originale.

## 21. Lingue del progetto

La lingua di origine può essere rilevata automaticamente o impostata a mano. Le correzioni di una singola riga hanno priorità sulle impostazioni del file e della scena. Il livello di traduzione di destinazione distingue tra maiuscole e minuscole. La migrazione riempie solo i campi vuoti e mantiene le associazioni manuali. Dopo aver archiviato i livelli inattivi, puoi visualizzare un’anteprima del ripristino per lotto.

Quando apri per la prima volta un vecchio progetto, verifica la lingua di destinazione e il livello in cui vengono scritte le modifiche. Confermare la lingua non converte le traduzioni. Visualizza in anteprima le voci interessate prima di decidere se migrarle, archiviarle o ripristinarle.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Panoramica del progetto

Controlla l’avanzamento della traduzione e i passaggi successivi suggeriti. Dai controlli preliminari puoi aprire l’associazione dei nomi o la revisione dei testi incorporati. Puoi riaprire la guida introduttiva in qualsiasi momento dal menu Aiuto.

Controlla prima i nomi dei personaggi, la terminologia e lo stile, poi traduci l’interfaccia e i dialoghi in gruppi. Prima dell’esportazione, verifica caratteri, variabili e tag. Estrai il gioco esportato e prova menu, salvataggi e diramazioni direttamente nel gioco.

### Centro attività

Aggiorna la pagina per consultare nuovamente le attività. Se è richiesta una conferma, apri l’attività corrispondente e verifica il problema prima di proseguire.

Quando chiudi il browser, le attività proseguono finché il servizio in background rimane attivo. Riapri l’interfaccia per controllare l’avanzamento. L’arresto del servizio interrompe le attività.

In caso di errore o interruzione, controlla prima l’attività originale nel centro attività. Se puoi riprovare, verranno elaborate soltanto le voci incompiute della selezione originale. Se non riesci a verificare la selezione, torna alla pagina originale e seleziona di nuovo le voci. Le richieste già inviate possono comunque essere addebitate.
