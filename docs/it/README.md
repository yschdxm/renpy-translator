<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logo dello strumento di traduzione per giochi Ren'Py">

# Strumento di traduzione per giochi Ren'Py

**Ambiente di lavoro completo con IA per localizzare le visual novel in cinese**
<br>
<sub>Dall’importazione con estrazione automatica alla traduzione di precisione con i profili dei personaggi e al riuso tra versioni, fino alla correzione automatica in compilazione e alla creazione del pacchetto con un clic</sub>

<br>

[![Ultima versione](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Ultima%20versione)](https://github.com/yschdxm/renpy-translator/releases)
[![Download totali](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Download%20totali)](https://github.com/yschdxm/renpy-translator/releases)
[![Piattaforme supportate](https://img.shields.io/badge/Piattaforme%20supportate-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Motore Ren'Py](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Sostieni%20lo%20sviluppo-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Problemi affrontati](#perché-serve) · [Funzionalità principali](#panoramica-delle-funzionalità-principali) · [Flusso di localizzazione in cinese](#localizza-in-cinese-in-cinque-passaggi) · [Download rapido](#guida-rapida) · [Guida all’uso completa](guide.md) · [Sviluppo e architettura](#sviluppo-e-architettura-tecnica) · [Sostieni lo sviluppo](#-sostieni-lo-sviluppo)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animazione di presentazione dello strumento di traduzione per giochi Ren'Py" width="100%">
</picture>

</div>

**Importazione**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Esportazione**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Sperimentale)

Estrai tutto lo ZIP Android e installa l’APK seguendo README.txt. Al primo avvio seleziona la cartella o tutti i file .rtdata insieme. La guida all’installazione e i messaggi dell’app per la selezione delle parti usano la lingua di destinazione del progetto. Il selettore di file di sistema usa la lingua del dispositivo.

- **ZIP con struttura originale**　Se riesce, sostituisce il file con lo stesso nome.
- **Per piattaforma**　Ogni lotto conserva i pacchetti per piattaforma.

<br>

## Perché serve

Localizzare in cinese una visual novel Ren'Py con metodi tradizionali significa spesso dedicare l’80% del lavoro a **errori di estrazione, traduzioni automatiche che spezzano l’immersione, lavoro da rifare dopo gli aggiornamenti e arresti anomali in esportazione**. Lo strumento riprogetta l’intero flusso di localizzazione attorno a questi problemi concreti.

| Gli incubi della localizzazione tradizionale di Ren'Py in cinese | Come li risolve lo strumento di traduzione per giochi Ren'Py |
| :--- | :--- |
| **L’inferno dell’estrazione e della configurazione dell’ambiente**<br>Pacchetti `.rpa`, file `.rpyc` senza sorgenti e versioni dell’SDK incompatibili tra Ren'Py 7.x e 8.x | **Crea un progetto con un clic scegliendo una cartella o trascinando uno zip**. Rileva la versione del motore, dà priorità al download dell’SDK corrispondente ed estrae e decompila automaticamente i file. È subito pronto all’uso. |
| **Una traduzione automatica incoerente che spezza l’immersione**<br>Nomi resi a caso, termini propri tradotti in modi diversi e personaggi che parlano tutti allo stesso modo | **Traduzione di precisione con IA e contesto**. Una sola chiamata traduce i nomi e crea profili della personalità e delle espressioni ricorrenti dei personaggi. Il glossario si arricchisce automaticamente ed è inserito con precisione in ciascun lotto per risparmiare token. |
| **Testi non tradotti e arresti del motore in esportazione**<br>I pulsanti senza `_()` nel sorgente restano non tradotti, i caratteri `%` senza escape provocano errori e i font inglesi fissati nel codice mostrano quadratini. | **Scansione dei testi incorporati e creazione del pacchetto con correzione automatica in compilazione**. Esegue una scansione locale del sorgente, offre una revisione facoltativa con IA, applica automaticamente l’escape ai `%` isolati e sostituisce i font per i testi tradotti. Durante l’esportazione usa l’SDK per convalidare e provare a correggere gli errori di compilazione. |
| **Un aggiornamento del gioco vanifica tutta la localizzazione**<br>Quando l’autore pubblica una nuova versione, trasferire e riallineare decine di migliaia di traduzioni precedenti è difficile. | **Aggiorna la versione sul posto con un clic**. Riutilizza le traduzioni quando l’originale corrisponde esattamente, precompila le frasi con modifiche minori in base a corrispondenze approssimative e genera una tabella di revisione. In caso di errore o annullamento ripristina automaticamente la versione precedente. |
| **Tradurre migliaia di righe in lotti è faticoso e chiudere la finestra interrompe il lavoro**<br>Chiudendo l’interfaccia si interrompe l’attività, nessuno presidia l’API a metà prezzo di notte ed è difficile delegare il lavoro a un assistente IA. | **Tre interfacce con servizio persistente, attività pianificate e connessione diretta MCP**. Area di notifica, finestra desktop e WebUI usano un servizio indipendente in background. Puoi pianificare lotti che proseguono oltre la mezzanotte e collegare Claude Code o Cursor per operare direttamente. |

---

## Panoramica delle funzionalità principali

Quando crei un progetto puoi scegliere tra 41 destinazioni di traduzione, tra cui cinese semplificato e tradizionale. Ogni progetto ha una destinazione fissa. Dal backup del gioco originale puoi creare più traduzioni dello stesso gioco. La lingua dell’interfaccia può seguire il sistema o essere impostata a mano. I prompt caricano le regole adatte alla lingua dell’interfaccia e alla destinazione del progetto. Al primo utilizzo puoi controllare e conservare i precedenti modelli personalizzati.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Le cinque funzionalità principali" width="100%">
  </picture>
</div>

<br>

### Mappa delle diramazioni della trama e mappa delle relazioni tra personaggi (sperimentali)

Oltre al flusso principale di traduzione ed esportazione, sono incluse due viste ausiliarie per visual novel di grandi dimensioni.

- **Mappa delle diramazioni della trama**. Analizza staticamente gli script del gioco (opzioni dei menu, salti, chiamate e ricostruzione statica dei salti dinamici) e l’IA produce un riepilogo per ogni scena. Le schede mostrano miniature e colori di avanzamento (`verde=completa` / `giallo=parziale` / `grigio=non tradotta`). Puoi saltare a un finale, espandere automaticamente i percorsi che corrispondono alla ricerca, filtrare per file e aggiornare in modo incrementale.
- **Mappa delle relazioni tra personaggi**. L’IA legge i dialoghi per dedurre fazioni e relazioni. Puoi filtrare per fazione, mostrare o nascondere i collegamenti tra personaggi che compaiono insieme e aggiungere, rimuovere o modificare le relazioni a mano. Il ricalcolo con l’IA conserva le relazioni manuali. Le schede mostrano ritratti ricavati dalle illustrazioni dei personaggi e l’elenco delle relazioni.
- **Rendering tramite il motore (sperimentale)**. Per impostazione predefinita, Pillow compone miniature e illustrazioni dei personaggi. Attivando l’opzione viene eseguito il codice del gioco, quindi usala solo con giochi di cui ti fidi. Il programma usa il motore Ren'Py del gioco per riprodurre e renderizzare in un ambiente isolato. Supporta animazioni ATL reali, illustrazioni dei personaggi a livelli con layeredimage e CG.

> [!WARNING]
> **Informazioni sulle funzioni sperimentali**. La mappa della trama combina l’analisi statica degli script con riepiloghi dell’IA, mentre la mappa delle relazioni è dedotta dall’IA a partire dai dialoghi. **Queste funzioni non sono state verificate completamente e non è garantita la piena corrispondenza con la trama e le relazioni effettive del gioco**. Servono per consultazione e non incidono sul flusso di traduzione ed esportazione.
> Il rendering tramite il motore è particolarmente sperimentale. Nei giochi con un’inizializzazione molto personalizzata, può fallire o risultare incompleto. In caso di errore compare un messaggio esplicito e non viene attivato un ripiego silenzioso. Puoi disattivare l’opzione in qualsiasi momento per tornare alla composizione con Pillow.

<details>
<summary><b>📋 Espandi l’elenco completo delle funzionalità (gestione dei progetti, revisione delle traduzioni, modelli di IA e diagnostica delle attività)</b></summary>

<br>

- **Gestione dei progetti**
  - Dalla libreria progetti nella Home puoi aprire più progetti contemporaneamente e lavorare su ciascuno in una scheda indipendente. Per affiancare due progetti, trascina una scheda fuori dalla finestra.
  - I progetti usano il modello globale per impostazione predefinita. Puoi scegliere un’altra configurazione in «Modalità traduzione» nel progetto. Se la elimini, scegline una nuova prima di inviare altre richieste.
  - Trascina la scheda del progetto sulla barra delle schede di un’altra finestra per spostarla lì. Una finestra secondaria si chiude automaticamente quando sposti o chiudi l’ultima scheda. Le bozze locali si salvano automaticamente. Seleziona Salva per applicare le modifiche al progetto.
  - Prima di aggiornare, rinominare o eliminare un progetto, salva le modifiche e chiudi la relativa scheda.
  - Crea un progetto con un clic a partire dalla cartella del gioco o da uno zip, estrae automaticamente i file `.rpa` e decompila i `.rpyc`. Solo i giochi che contengono esclusivamente rpyc richiedono `unrpyc`.
  - Rileva automaticamente Ren'Py 8.x o 7.x e seleziona l’SDK esatto. Se manca, lo scarica. Quando la versione esatta non è disponibile, ne usa una della stessa versione principale e lo segnala nel registro.
  - Rileva automaticamente le traduzioni nella lingua di destinazione già incluse nel gioco e mostra le opzioni per evitare di importarle due volte insieme ai modelli dell’SDK.
  - Esporta e importa progetti completi e riutilizza traduzioni tra progetti nella stessa lingua di destinazione mediante corrispondenza del testo originale. Confronta i conflitti voce per voce.
- **Traduzione dei nomi e analisi dei personaggi**
  - Estrae automaticamente le definizioni dei personaggi, inclusi `DynamicCharacter` e i segnaposto per i nomi modificabili dal giocatore.
  - Se viene rilevato il nome predefinito usato quando il campo è vuoto, viene tradotto solo quello. I nomi digitati dal giocatore restano invariati.
  - Una sola chiamata all’IA traduce i nomi e analizza personalità, stile di parlato e suggerimenti di traduzione. I dialoghi troppo lunghi vengono suddivisi automaticamente e le dimensioni dei lotti si calcolano in base alla finestra di contesto del modello.
- **Traduzione e revisione di stringhe e dialoghi**
  - Ricerca, filtri per stato (tutti, non tradotti, tradotti o con errore), paginazione, ordinamento e filtro per personaggio.
  - Rifinisci le traduzioni nell’editor multiriga, controlla l’anteprima dell’ambito filtrato e sostituisci in blocco. Svuota voci selezionate o una singola riga con un clic per riportarle allo stato non tradotto.
  - Puoi tradurre una voce, quelle selezionate, la pagina corrente, tutto il non tradotto, il filtro attivo o personaggi specifici, tra gli altri ambiti. Conferma prima di iniziare e interrompi quando vuoi.
  - Passa con un clic tra tre modalità di traduzione (approfondita con tutte le funzioni, leggera con termini, nomi e suggerimenti, solo a lotti) e regola cinque opzioni di contesto.
  - Scrivi una guida di stile a mano o falla generare all’IA da un campione di dialoghi. Nell’interfaccia puoi aggiungere, rimuovere e modificare i termini del glossario, visualizzare l’origine del testo e filtrarli per metodo di inserimento.
  - Durante l’estrazione dei testi incorporati puoi tracciare il percorso dei testi fissi passati all’interfaccia per la visualizzazione e verificarli nel contesto del codice sorgente. Dopo la conferma, i testi vengono aggiunti alla tabella di traduzione.
- **Esportazione del gioco**
  - Compila con un clic le traduzioni di dialoghi e stringhe, scrive blocchi di override dei nomi `translate python` e inserisce font per il testo tradotto, compresa `font_replacement_map`, e un comando per scegliere la lingua.
  - Gestisce automaticamente le insidie della formattazione `%` in Ren'Py. Applica l’escape ai `%` isolati e conserva `strftime` e `%(name)s`.
  - Rimuove automaticamente i file `.rpy` prodotti dalla decompilazione, così il pacchetto esportato esegue il bytecode originale del gioco. Nei vecchi progetti privi di backup, il pacchetto esportato include il bytecode ricompilato dall’SDK e viene mostrato un avviso esplicito.
- **Configurazione dei modelli di IA**
  - Supporta interfacce compatibili con OpenAI e il protocollo Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go e altri). Puoi passare tra più configurazioni in qualsiasi momento con effetto immediato, senza interrompere l’attività in corso. Include Verifica connessione.
  - Controllo del ragionamento a tre stati (valore predefinito, attivo o disattivo), compatibile con i parametri thinking dello stesso formato in DeepSeek V4, GLM e Doubao, tra gli altri. Se la temperatura è vuota, il parametro non viene inviato.
  - Per OpenCode Go (`opencode.ai`) inserisce automaticamente l’intestazione di sessione stabile `x-opencode-session`.
  - Cambia tema nella barra delle schede. Nelle Preferenze trovi le informazioni sull’app e il controllo degli aggiornamenti tramite GitHub Release, manuale o automatico e silenzioso all’avvio.
- **Sistema di attività e diagnostica**
  - Apri il Centro attività dalla barra laterale della Home. Attività lunghe persistenti in background e log SSE in tempo reale. Nel progetto trovi un pannello attività a scomparsa, barra di stato e indicatore di esecuzione. Al ricaricamento o al riavvio si riconnette e riproduce gli eventi automaticamente.
  - Le attività in background continuano anche se torni alla Home o chiudi la scheda di un progetto.
  - Il registro sotto la barra di avanzamento mostra fasi, lotti e risultati con l’orario. L’app rifiuta le nuove attività e le normali modifiche in conflitto con un’attività in corso. Mentre il modello traduce puoi salvare le traduzioni manualmente. Le operazioni distruttive come la cancellazione in blocco delle traduzioni interessate sono bloccate. Riprova al termine dell’attività in corso.
  - Puoi pianificare 15 tipi di attività. La scansione automatica dei testi incorporati usa solo regole locali, senza chiamare il modello né chiedere conferma. La verifica riguarda solo il backup del gioco originale già collegato al progetto di destinazione.
  - Le attività interattive possono essere sospese in attesa di conferma umana, ad esempio quando viene rilevata una traduzione esistente o si rivede testo incorporato. Ricaricando la pagina, la finestra di dialogo si riapre automaticamente.
  - La traduzione può fermarsi dopo il lotto corrente o essere interrotta subito. I tentativi successivi completano solo le voci rimaste nell’ambito verificabile dell’attività originale.
  - Se il flusso di risposta si interrompe durante la traduzione in blocco di dialoghi o testi dell’interfaccia, l’app riprova automaticamente. Sono previsti fino a 3 tentativi totali per richiesta, con possibili addebiti ripetuti. Se scade il tempo di attesa della prima risposta o dei dati successivi, l’attività si arresta.
  - Le statistiche mostrano l’andamento per modello, tipo di token e progetto. Supportano tariffe per fascia oraria e ricalcolo dei costi storici. I dettagli sono consultabili nel registro delle richieste. Il registro dell’applicazione è filtrabile per parola chiave, livello e modulo e viene conservato per 30 giorni per impostazione predefinita.
  - **Home → Impostazioni → Statistiche di utilizzo → Quote e budget · Solo accesso locale** L’avviso di budget è solo una notifica. Il budget rigido blocca le richieste se il saldo è insufficiente, mancano le tariffe o il tetto di spesa non è verificato.

</details>

---

## Localizza in cinese in cinque passaggi

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Flusso di localizzazione in cinese completamente automatizzato in cinque passaggi" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Per una panoramica dettagliata dell’interfaccia, la regolazione dei parametri, la revisione dei testi incorporati e la configurazione del client MCP, consulta la [**Guida all’uso**](guide.md) completa e illustrata.

---

## Guida rapida

### 1. Scarica e installa

Vai alla [**pagina Releases**](https://github.com/yschdxm/renpy-translator/releases) per scaricare il programma di installazione o la versione portatile adatta al tuo sistema.

| Piattaforma | Formato consigliato | Descrizione |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Il programma di installazione non richiede privilegi di amministratore e include l’ambiente di decompilazione. La versione portatile è pronta all’uso dopo l’estrazione. |
| **macOS** | `*.dmg` | Pacchetto nativo `.app` (l’architettura è indicata nel pacchetto pubblicato) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Disponibile per `x86_64` e `ARM64` |

### 2. Inizia in tre passaggi

Dalla Home puoi gestire i progetti, configurare i modelli e consultare le statistiche di utilizzo e i log dell’applicazione.

1. **Avvia l’applicazione**. Rimane attiva nell’area di notifica. Fai clic destro sull’icona per scegliere `Apri interfaccia`, `Apri nel browser` o `Arresta servizio`. Per impostazione predefinita la WebUI è disponibile a `http://localhost:7861`. **Preferenze → Servizio LAN** · Disattivato per impostazione predefinita. Dopo l’attivazione usa HTTPS.
   Per impostazione predefinita, il servizio locale prova prima la porta 7861 e il servizio LAN la 7862. Se la porta preferita è occupata o riservata dal sistema, il servizio sceglie automaticamente una porta libera e mostra sia l’indirizzo preferito sia quello effettivo. Le impostazioni restano invariate. Al prossimo avvio il servizio riproverà prima la porta preferita.
   Trovi l’indirizzo HTTPS attuale nelle impostazioni del servizio LAN. MCP usa la porta su cui è in ascolto il servizio locale. Se l’indirizzo cambia, copia il nuovo URL di MCP con un clic dalle impostazioni e aggiornalo nei client esterni.
2. **Configura il modello di IA**. In Configurazione modello aggiungi un fornitore o un’interfaccia personalizzata compatibile con OpenAI (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go e altri), controlla la finestra di contesto e la lunghezza massima dell’output, fai clic su Verifica connessione, poi salva e attiva.
3. **Importa il gioco e inizia a tradurre**. In Gestione progetti seleziona la cartella di gioco, trascina un archivio `.zip` o usa un backup dell’originale e seleziona la lingua di destinazione. Alla creazione del progetto, l’SDK Ren'Py corrispondente viene scaricato se necessario. Puoi anche scaricarlo prima da Configurazione percorsi.

<details>
<summary><b>📁 Migrazione della cartella dati e dipendenze per decompilare i giochi con soli rpyc</b></summary>

<br>

#### Cartella dei dati
- **Versione portatile**. Se non c’è un percorso personalizzato e la cartella è scrivibile, i dati vengono conservati per impostazione predefinita accanto all’eseguibile. Prima di aggiornare, controlla il percorso effettivo, termina il servizio e salva un backup completo in un’altra posizione.
- **Versione installata**. L’installazione guidata di Windows usa per impostazione predefinita `%LOCALAPPDATA%\renpy-translator`. Puoi cambiare la cartella nell’installazione guidata o in Configurazione percorsi → Cartella dati nell’applicazione. Prima della migrazione dall’applicazione, archivia il backup fuori dalle cartelle dati vecchia e nuova e dalla cartella di installazione. Avviando di nuovo il programma di installazione, questo rileva la versione presente e consente un **aggiornamento nello stesso percorso**, mantenendo la cartella dati, oppure una nuova installazione. Puoi scegliere la lingua di installazione. La prima volta viene proposta la lingua di visualizzazione di Windows o, se non disponibile, l’inglese. Gli aggiornamenti propongono l’ultima scelta e la disinstallazione usa la lingua di installazione. In Windows la disinstallazione conserva i dati per impostazione predefinita. In modalità interattiva puoi confermare l’eliminazione dei dati dell’app nella cartella indicata, inclusi i progetti e i backup locali. La disinstallazione silenziosa conserva sempre i dati.

#### Dipendenze di decompilazione (solo per giochi con rpyc e senza sorgenti)
- Il programma di installazione di Windows e lo ZIP portatile includono `unrpyc` e `python-embed`. Vengono usati soltanto se sono presenti file `.rpyc` privi dei sorgenti corrispondenti.
- In sviluppo o con vecchi pacchetti portatili Windows privi dei componenti, scarica il codice sorgente di [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), estrailo e rinomina la cartella in `tools/unrpyc/`. Nell’ambiente pacchettizzato estrai anche [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) in `tools/python-embed/`. Se mancano i componenti e il gioco contiene solo rpyc, la creazione del progetto mostra le indicazioni per installarli.

</details>

---

## Sviluppo e architettura tecnica

Prima di contribuire leggi la [guida allo sviluppo](../../CONTRIBUTING.md). Contiene istruzioni per l’avvio isolato, le responsabilità delle cartelle, il [frontend e l’interfaccia](../../contributing/ui.md), la [matrice dei test](../../contributing/testing.md) e le [procedure di commit e rilascio](../../contributing/delivery.md).

**Tecnologie**. Backend con `FastAPI + SSE + SQLite (Python 3.12)`, frontend con `Vue 3 + TypeScript + Naive UI + Pinia` e tre interfacce (area di notifica, finestra desktop e WebUI nel browser) con `pywebview + pystray`.

<details>
<summary><b>🛠️ Esecuzione dal sorgente e test</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Modalità di esecuzione** (la WebUI usa `http://localhost:7861` per impostazione predefinita, modificabile con la variabile d’ambiente `PORT`. Dopo aver modificato il frontend, torna in `web/` ed esegui `npm run build`).

```bash
uv run python run.py              # Modalità area di notifica (predefinita, apre automaticamente l’interfaccia e include la console dei log in sviluppo)
uv run python run.py --mode gui   # Solo finestra desktop (chiudendola si esce dall’interfaccia, con servizio in background)
uv run python run.py --mode web   # Apri solo il browser
uv run python run.py --mode server # Servizio in primo piano (per il debug)
uv run python run.py --mode stop  # Arresta il servizio in background
```

**Esegui i test**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Pacchetti multipiattaforma e rilasci tramite CI</b></summary>

<br>

PyInstaller non supporta la compilazione incrociata. GitHub Actions (`.github/workflows/build.yml`) compila automaticamente per la matrice di piattaforme quando si invia un tag `v*` o si avvia il flusso manualmente.

```text
renpy-translator-setup-<ver>-windows.exe          Programma di installazione Windows (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows senza installazione
renpy-translator-<ver>-macos.dmg                  macOS (pacchetto .app con architettura indicata nel rilascio)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu (x86_64)
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu (ARM64)
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE (x86_64)
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE (ARM64)
renpy-translator-<ver>-linux-x86_64.AppImage      Linux universale senza installazione (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Linux universale senza installazione (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Linux portatile (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Linux portatile (ARM64)
```

> Il numero di versione proviene automaticamente dal tag (ad esempio, inviando `v0.3.0` si ottiene `0.3.0`). Le build di prova avviate manualmente usano `dev` come segnaposto.

**Build locale (Windows)**

Prepara `staging/tools/unrpyc` e `staging/tools/python-embed` in un’area di compilazione pulita. Evita di creare pacchetti da cartelle portatili che contengono progetti, configurazioni o registri utente. Crea prima il programma di installazione, poi aggiungi allo ZIP portatile i componenti di analisi. Per tutte le dipendenze e le istruzioni multipiattaforma, consulta il [flusso di compilazione](../../.github/workflows/build.yml).

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Dipendenze della finestra desktop in Linux**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (i pacchetti `.deb` e `.rpm` le dichiarano per l’installazione automatica. Se mancano, puoi usare il servizio in primo piano e il browser).

</details>

<details>
<summary><b>🏗️ Progettazione di base, albero delle cartelle e schema delle tabelle</b></summary>

<br>

#### Progettazione di base
- **Frontend e backend separati** · FastAPI REST + SSE. Ogni finestra usa una connessione SSE per mostrare in tempo reale i progressi e le risposte del modello. Al ripristino della connessione vengono recuperati gli eventi salvati senza ripetere le richieste al modello.
- **Servizio persistente nell’area di notifica**. Servizio, finestra desktop e browser sono processi indipendenti. Le attività continuano in background anche quando tutte le interfacce sono chiuse.
- **Persistenza delle attività**. Attività e flussi di eventi vengono salvati in `data/app.db` e riprodotti automaticamente dopo aver ricaricato e ristabilito la connessione. Le attività in conflitto non possono essere eseguite contemporaneamente. Gli stati di annullamento sono normalizzati per evitare di marcare per errore `cancelled` come `failed`.
- **Isolamento SQLite**. Ogni progetto ha un `project.db` indipendente. La modalità WAL e un lock rientrante per istanza serializzano letture e scritture concorrenti. Le traduzioni vengono salvate una alla volta.
- **Diagnostica degli errori**. L’interfaccia segnala gli errori, il registro dell’applicazione conserva il contesto con i dati sensibili oscurati e puoi esportare un pacchetto diagnostico al bisogno.
- **Risoluzione della cartella radice dei dati**. Priorità di `rt_home`: `RT_HOME` → puntatore della piattaforma → puntatore accanto al programma → cartella portatile scrivibile o cartella dati della piattaforma.

#### Struttura del progetto

```text
renpy-translator/
├── run.py                     # Punto di ingresso unificato (tray/gui/web/server/stop)
├── renpy-translator.spec      # Configurazione dei pacchetti PyInstaller (include commenti sull’elenco di caricamento differito)
├── installer/                 # Script Inno, spec RPM, desktop e generazione delle icone
├── .github/workflows/         # Build CI multipiattaforma (gli smoke test includono il controllo health/deep delle dipendenze a caricamento differito)
├── tests/                     # Test pytest (correzione in esportazione, nuovi tentativi per lotto e controlli preliminari alla migrazione)
├── server/                    # Backend FastAPI
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Cronologia, avanzamento, conferme, annullamento ed esclusione reciproca
│   ├── mcp_service/           # Livello di integrazione MCP (Streamable HTTP @ /mcp con selezione di strumenti o insieme completo)
│   └── api/                   # Route REST (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend Vue 3 + Vite + TS + Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Nucleo di sola logica, indipendente dall’interfaccia
│   ├── db/                    # Database dei progetti (tabelle di base e repository per contenuti, personaggi, termini, testi incorporati, aggiornamenti, mappe e altro)
│   ├── database.py            # Facciata del pacchetto db (from db import ProjectDatabase)
│   ├── translator.py          # Facciata della traduzione con IA (lotti, voci singole, nomi e analisi)
│   ├── llm_client.py          # Client compatibile con OpenAI (nuovi tentativi e classificazione degli errori)
│   ├── prompts.py / prompt_data.py   # Modelli di prompt e dati di riferimento statici
│   ├── token_budget.py        # Calcolo unificato del budget di token (lotti, contesto e limite di output)
│   ├── translation_service.py # Orchestrazione della traduzione (suddivisione in lotti, contesto e salvataggio nel database)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Analisi statica del flusso narrativo (diramazioni, scene e recupero dei salti dinamici, sperimentale)
│   ├── scene_builder.py / scene_composer.py   # Generazione della mappa della trama e composizione delle miniature delle scene con Pillow
│   ├── render_sandbox.py      # Ambiente isolato di rendering con il motore Ren'Py (particolarmente sperimentale)
│   ├── ai_screener.py         # Revisione con IA dei testi incorporati
│   ├── source_tree.py         # Cache dell’albero dei sorgenti (riutilizzo dell’I/O tra preselezione e valutazione dettagliata)
│   ├── embedded_strings.py    # Estrazione e marcatura dei testi incorporati
│   ├── rt_home.py             # Risoluzione della cartella radice dei dati
│   ├── proc_registry.py       # Registro dei sottoprocessi (termina tutto l’albero dei processi all’uscita per evitare processi orfani)
│   ├── services/              # Livello dei servizi (creazione progetti, aggiornamento, esportazione, nomi, testi incorporati, mappa della trama e delle relazioni, con orchestrazione comune in game_pipeline)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Dati utente (fuori dal controllo versione)
```

#### Schema delle tabelle del database

| Tabella | Descrizione |
| :--- | :--- |
| `project_meta` | Metadati del progetto (coppie chiave-valore) |
| `dialogues` | Traduzioni dei dialoghi (inclusa l’appartenenza a una label) |
| `ui_texts` | Traduzioni delle stringhe dell’interfaccia |
| `characters` | Informazioni sui personaggi (nomi, profili e numero di battute, con `id` come chiave primaria) |
| `glossary` | Glossario |
| `embedded_candidates` | Candidati a testo incorporato (valutazioni dell’IA persistenti) |
| `story_nodes` / `story_edges` | Nodi scena e collegamenti di salto della mappa della trama (sperimentali) |
| `story_scenes` / `story_scene_edges` | Schede scena, miniature candidate e relative associazioni (sperimentali) |
| `char_relations` / `char_avatars` | Relazioni e ritratti dei personaggi (sperimentali) |
| `data/app.db: jobs / job_events / settings` | Attività, flussi di eventi e impostazioni globali |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Attività pianificate, tracce delle chiamate a LLM e utilizzo giornaliero |

</details>

---

## Ringraziamenti, licenze e dichiarazione di conformità

Il progetto è pubblicato con **licenza MIT** (vedi [LICENSE](../../LICENSE)). Un ringraziamento speciale va ai seguenti progetti open source.

- **[Ren'Py](https://github.com/renpy/renpy)** ([sito ufficiale](https://www.renpy.org/)). Lo strumento usa il suo SDK per generare i modelli di traduzione e il motore per eseguire i giochi esportati. È principalmente sotto licenza MIT e comprende componenti LGPL. Il copyright appartiene a Tom Rothamel e ai collaboratori. Lo strumento non distribuisce l’SDK e guida l’utente a scaricarlo dal sito ufficiale.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. Decompilatore di `.rpyc` (licenza MIT, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Il pacchetto contiene il testo integrale della sua licenza in `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (licenza PSF, `tools/python-embed/LICENSE.txt`). Incluso solo nei pacchetti Windows per i sottoprocessi di decompilazione in ambiente pacchettizzato.

> [!CAUTION]
> **Prima dell’uso, verifica quanto segue**
> 1. Lo strumento è destinato esclusivamente a **studio, ricerca e uso personale**. Traduci solo giochi su cui vanti diritti legittimi o che l’autore originale ti ha espressamente autorizzato a tradurre. Evita la distribuzione in violazione dei diritti e qualsiasi uso commerciale.
> 2. Prima di tradurre o aggiornare la versione, è consigliabile fare un backup dei file originali del gioco.
> 3. L’uso dello strumento comporta la lettura e l’accettazione integrale della dichiarazione di esonero di responsabilità qui sotto e l’assunzione delle relative responsabilità legali e d’uso.

<details>
<summary><b>📜 Espandi la dichiarazione completa di esonero di responsabilità (9 clausole legali integrali)</b></summary>

<br>

#### 1. Finalità dello strumento
Questo strumento (Strumento di traduzione per giochi Ren'Py) è destinato esclusivamente a **studio, ricerca e uso personale**. È progettato per aiutare gli utenti a tradurre giochi **su cui vantano diritti legittimi** o **per i quali hanno ricevuto l’autorizzazione espressa dell’autore originale**.

#### 2. Responsabilità dell’utente
Chi usa lo strumento deve rispettare i seguenti obblighi.
- **Rispettare le leggi e i regolamenti locali**. Assicurati che l’uso sia conforme alle leggi e ai regolamenti del tuo Paese o della tua regione.
- **Rispettare la proprietà intellettuale**. Traduci solo giochi su cui vanti diritti legittimi o per i quali hai ricevuto l’autorizzazione.
- **Ottenere un’autorizzazione valida**. Prima di tradurre qualsiasi gioco, assicurati di avere l’autorizzazione espressa dell’autore originale o del titolare dei diritti.
- **Assumersi la responsabilità dell’uso**. L’utente si assume la piena responsabilità di tutte le conseguenze derivanti dall’uso dello strumento.

#### 3. Conformità alle leggi
Paesi e regioni diversi adottano disposizioni diverse nelle materie seguenti.
- **Diritto d’autore**. Il diritto di traduzione fa parte del diritto d’autore. Tradurre senza autorizzazione può costituire una violazione.
- **Norme sui contenuti**. Ogni Paese ha regole diverse sulla diffusione dei contenuti digitali.
- **Diritto d’autore digitale**. Leggi come il DMCA prevedono disposizioni particolari per i contenuti digitali.
- **Controlli sulle esportazioni**. Alcuni contenuti possono essere soggetti a limitazioni previste dalle norme sulle esportazioni.

**L’utente ha il dovere di conoscere e rispettare le leggi e i regolamenti applicabili nella propria regione.**

#### 4. Esonero di responsabilità dello sviluppatore
Lo sviluppatore di questo strumento
- **Non produce, conserva né diffonde** alcun contenuto di giochi.
- **Non incoraggia né sostiene alcuna forma di violazione.**
- **Non si assume responsabilità legali per il modo in cui gli utenti utilizzano lo strumento.**
- **Non risponde di perdite dirette o indirette derivanti dall’uso dello strumento.**
- **Si riserva il diritto di modificare, aggiornare o interrompere la disponibilità dello strumento in ogni momento.**

#### 5. Avviso sul copyright
- Il copyright del motore Ren'Py appartiene a [Tom Rothamel](https://www.renpy.org/).
- Lo strumento è solo un ausilio alla traduzione e non detiene il copyright su alcun gioco.
- Il copyright dei giochi tradotti rimane dei rispettivi autori originali.
- Gli utenti devono rispettare la proprietà intellettuale e il lavoro degli autori originali.

#### 6. Usi vietati
È severamente vietato usare lo strumento per le seguenti attività.
- Tradurre senza autorizzazione opere protette dal diritto d’autore
- Distribuire traduzioni non autorizzate
- Violare i diritti di proprietà intellettuale altrui
- Diffondere contenuti illegali
- Svolgere qualsiasi attività illegale

#### 7. Esclusione di responsabilità
**Lo strumento è fornito «così com’è», senza garanzie esplicite o implicite. In nessuna circostanza lo sviluppatore è responsabile per quanto segue.**
- Danni diretti, indiretti, incidentali, speciali, punitivi o consequenziali
- Conseguenze della violazione delle leggi locali
- Reclami derivanti dalla violazione del diritto d’autore

#### 8. Accettazione mediante l’uso
Usando lo strumento dichiari quanto segue.
- Hai letto, compreso e accettato tutte le clausole di questa dichiarazione.
- Confermi che nella tua regione è consentito usare lo strumento.
- Ti impegni a rispettare tutte le leggi e i regolamenti applicabili.

#### 9. Legge applicabile
L’interpretazione e l’applicazione di questa dichiarazione sono disciplinate dalle leggi della giurisdizione dello sviluppatore. Ogni controversia deve essere risolta in via amichevole.

*Ultimo promemoria. Rispetta il lavoro di chi sviluppa i giochi e sostieni le copie legittime. Rispetta le leggi locali e la proprietà intellettuale. Lo strumento è destinato allo studio e alla ricerca. Non usarlo per scopi commerciali.*

</details>

---

## 💝 Sostieni lo sviluppo

Lo strumento è gratuito e open source. L’uso di modelli di terze parti può comportare costi. Se ti ha fatto risparmiare molto tempo nella localizzazione di giochi in cinese, lascia una **Star** o offri un caffè all’autore usando una delle opzioni qui sotto. Ogni contributo aiuta a realizzare nuove funzionalità e correzioni.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Lascia una Star!" width="660">
</a>

<sub>🐳 L’immagine di sostegno viene da <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>, il servizio di Whale Star per immagini README che salgono automaticamente di livello in base al numero di stelle su GitHub. Aggiungine una anche al tuo repository!</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Sostienimi su Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Codice di pagamento Alipay" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="Codice di pagamento WeChat Pay" height="320"> |

</div>
