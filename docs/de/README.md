<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logo des Ren'Py-Spielübersetzers">

# Ren'Py-Spielübersetzer

**Eine zentrale KI-Übersetzungsumgebung für die Lokalisierung von Visual Novels**
<br>
<sub>Vom Import mit automatischem Entpacken über kontextgestützte Übersetzung anhand von Figurenprofilen und die nahtlose Übernahme in neue Versionen bis zum Export per Klick mit automatischer Reparatur von Kompilierungsfehlern</sub>

<br>

[![Neueste Version](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Neueste%20Version)](https://github.com/yschdxm/renpy-translator/releases)
[![Downloads insgesamt](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Downloads%20insgesamt)](https://github.com/yschdxm/renpy-translator/releases)
[![Unterstützte Plattformen](https://img.shields.io/badge/Unterst%C3%BCtzte%20Plattformen-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py-Engine](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Entwicklung%20unterst%C3%BCtzen-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Typische Probleme](#warum-dieses-tool) · [Kernfunktionen](#kernfunktionen-im-überblick) · [Übersetzungsablauf](#in-fünf-schritten-zur-übersetzung) · [Schnelldownload](#schnellstart) · [Vollständige Anleitung](guide.md) · [Entwicklung und Architektur](#entwicklung-und-technische-architektur) · [Entwicklung unterstützen](#-entwicklung-unterstützen)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animierte Hauptdemo des Ren'Py-Spielübersetzers" width="100%">
</picture>

</div>

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Export**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimentell)

Entpacke die Android-ZIP-Datei vollständig und installiere die APK gemäß README.txt. Wähle beim ersten Start den Ordner oder alle .rtdata-Dateien auf einmal aus. Die Installationsanleitung und die Hinweise zu den Teildateien in der App erscheinen in der Zielsprache des Projekts. Die Dateiauswahl des Systems verwendet die Gerätesprache.

- **ZIP mit Originalstruktur**　Bei Erfolg wird die gleichnamige Datei ersetzt.
- **Pakete je Plattform**　Pakete bleiben je Durchlauf und Plattform erhalten.

<br>

## Warum dieses Tool?

Bei der herkömmlichen Lokalisierung einer Ren'Py-Visual-Novel gehen oft 80 % des Aufwands für **Fehler beim Entpacken, unpassende maschinelle Übersetzungen, Nacharbeit bei Versionsupdates und Abstürze beim Export** drauf. Das Tool setzt bei diesen konkreten Problemen entlang des gesamten Übersetzungsablaufs an.

| Die Tücken der herkömmlichen Ren'Py-Lokalisierung | So löst der Ren'Py-Spielübersetzer diese Probleme |
| :--- | :--- |
| **Probleme mit Archiven und Laufzeitumgebungen**<br>Archive im Format `.rpa`, fehlender Quellcode bei `.rpyc` und inkompatible SDK-Versionen für Ren'Py 7.x und 8.x | **Projekt per Klick aus einem Ordner oder einer hineingezogenen ZIP-Datei erstellen**. Das Tool erkennt die Engine-Version, lädt bevorzugt das passende SDK herunter, entpackt und dekompiliert automatisch. Danach können Sie direkt loslegen. |
| **Maschinelle Übersetzung stört das Spielerlebnis**<br>Willkürlich übersetzte Namen, uneinheitliche Fachbegriffe und Figuren, die alle gleich klingen | **Kontextgestützte KI-Übersetzung**. Ein Aufruf übersetzt die Namen und erstellt Profile zu Persönlichkeit und Sprechgewohnheiten. Das Glossar füllt sich automatisch, und passende Einträge werden gezielt pro Stapel hinzugefügt, um Tokens zu sparen. |
| **Fehlende Übersetzungen und Abstürze beim Export**<br>Schaltflächen ohne `_()` im Quellcode werden übersehen, ungeschützte `%` verursachen Fehler und fest vorgegebene englische Schriftarten zeigen Kästchen an. | **Eingebettete Texte scannen und beim Export Kompilierungsfehler automatisch beheben**. Das Tool durchsucht den Quellcode lokal nach eingebetteten Texten, bietet eine optionale KI-Prüfung, maskiert ungeschützte `%` und ersetzt Schriftarten für die Übersetzung. Beim Export prüft es das Ergebnis mit dem SDK und versucht, Kompilierungsfehler automatisch zu beheben. |
| **Ein Spielupdate macht die Übersetzungsarbeit zunichte**<br>Nach der Veröffentlichung einer neuen Version lassen sich Zehntausende vorhandene Übersetzungen nur schwer zuordnen und übernehmen. | **Das Projekt mit „Version aktualisieren“ per Klick auf den neuen Stand bringen**. Vorhandene Übersetzungen werden bei exakt übereinstimmendem Originaltext übernommen. Bei leicht geänderten Sätzen werden mögliche Treffer vorbelegt und zur Prüfung aufgelistet. Bei Fehlern oder Abbruch wird automatisch die alte Version wiederhergestellt. |
| **Zehntausende Sätze zu übersetzen kostet Zeit, und das Schließen des Fensters unterbricht die Arbeit**<br>Aufgaben brechen beim Schließen der Oberfläche ab, nächtliche API-Tarife zum halben Preis erfordern Aufsicht, und die Steuerung durch einen KI-Assistenten ist umständlich. | **Hintergrundbetrieb für drei Oberflächen, geplante Aufgaben und direkte MCP-Anbindung**. Der Hintergrunddienst arbeitet weiter, wenn Sie das Desktopfenster oder die WebUI schließen. Stapelläufe lassen sich über Mitternacht hinweg planen, und Claude Code oder Cursor können die Bedienung direkt übernehmen. |

---

## Kernfunktionen im Überblick

Für neue Projekte stehen 41 Zielsprachen zur Auswahl, darunter vereinfachtes und traditionelles Chinesisch. Jedes Projekt hat eine feste Zielsprache. Aus der Sicherung des Originalspiels lassen sich für dasselbe Spiel mehrere Übersetzungsprojekte erstellen. Die Oberflächensprache kann der Systemsprache folgen oder manuell gewählt werden. Prompts laden die zur Oberflächensprache und zum Projektziel passenden Regeln. Ältere benutzerdefinierte Vorlagen können nach Prüfung bei der ersten Verwendung beibehalten werden.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Fünf Kernfunktionen im Überblick" width="100%">
  </picture>
</div>

<br>

### Verzweigungsdiagramm und Beziehungsdiagramm der Figuren (experimentell)

Zusätzlich zum Übersetzen und Exportieren stehen für umfangreiche Visual Novels zwei ergänzende Visualisierungen zur Verfügung.

- **Verzweigungsdiagramm**. Die Spielskripte werden statisch analysiert, einschließlich Menüoptionen, Sprüngen, Aufrufen und der statischen Rekonstruktion dynamischer Sprünge. KI fasst jede Szene zusammen. Szenenkarten zeigen Vorschaubilder und farblich markierten Übersetzungsfortschritt (`Grün=vollständig` / `Gelb=teilweise` / `Grau=unübersetzt`). Sie können zu Enden springen, bei einer Suche die Pfade zu Treffern automatisch aufklappen, nach Datei filtern und das Diagramm inkrementell aktualisieren.
- **Beziehungsdiagramm der Figuren**. Die KI liest die Dialoge und leitet daraus Gruppenzugehörigkeiten und Beziehungen ab. Sie können nach Gruppe filtern, Verbindungen für gemeinsame Auftritte ein- und ausblenden und Beziehungen manuell hinzufügen, löschen oder bearbeiten. Manuelle Beziehungen bleiben bei einer KI-Neuberechnung erhalten. Die Figurenkarten zeigen Porträts aus den Spielfigurenbildern sowie eine Beziehungsliste.
- **Darstellung mit der Engine (experimentell)**. Standardmäßig setzt Pillow Vorschaubilder und Figurenbilder zusammen. Das Aktivieren der Engine-Darstellung führt Spielcode aus. Verwenden Sie sie nur bei vertrauenswürdigen Spielen. Das Programm spielt Szenen dann mit der spieleigenen Ren'Py-Engine in einer Sandbox ab und rendert echte ATL-Animationen, mehrschichtige Figurenbilder mit layeredimage und CG-Bilder.

> [!WARNING]
> **Hinweise zu den experimentellen Funktionen**. Das Verzweigungsdiagramm kombiniert statische Skriptanalyse und KI-Zusammenfassungen. Das Beziehungsdiagramm beruht auf KI-Schlüssen aus dem Dialog. Beide sind **noch nicht vollständig validiert und stimmen möglicherweise nicht vollständig mit der tatsächlichen Handlung oder den Beziehungen im Spiel überein**. Sie dienen der Orientierung und beeinflussen weder die Übersetzung noch den Export.
> Die Engine-Darstellung ist besonders experimentell. Bei Spielen mit stark angepasster Initialisierung kann sie fehlschlagen oder unvollständig sein. Fehler werden ausdrücklich gemeldet, ohne stillen Rückfall. Sie können die Option jederzeit ausschalten und wieder Pillow verwenden.

<details>
<summary><b>📋 Vollständige Funktionsliste aufklappen (Projektverwaltung, Überarbeitung, KI-Modelle und Aufgabendiagnose)</b></summary>

<br>

- **Projektverwaltung**
  - Unter „Projekte“ auf der Startseite können Sie mehrere Projekte gleichzeitig öffnen und in voneinander unabhängigen Tabs bearbeiten. Um zwei Projekte nebeneinander zu sehen, ziehen Sie einen Projekt-Tab aus dem Fenster oder drücken Sie `Ctrl+Shift+M`. Mit `Ctrl+Shift+Alt+M` holen Sie den aktiven Tab ins Hauptfenster zurück.
  - Projekte verwenden standardmäßig das globale Modell. Unter „Übersetzungsmodus“ im Projekt können Sie eine andere Konfiguration wählen. Wenn Sie diese löschen, wählen Sie vor weiteren Anfragen eine neue aus.
  - Ziehen Sie einen Projekt-Tab auf die Tableiste eines anderen Fensters, um ihn dorthin zu verschieben. Ein Zusatzfenster schließt sich automatisch, wenn Sie den letzten Tab verschieben oder schließen. Lokale Entwürfe werden automatisch gesichert. Erst mit „Speichern“ übernehmen Sie Änderungen ins Projekt.
  - Bevor Sie ein Projekt aktualisieren, umbenennen oder löschen, speichern Sie Ihre Änderungen und schließen Sie den zugehörigen Tab.
  - Projekt per Klick aus einem Spielordner oder ZIP-Archiv erstellen, `.rpa` automatisch entpacken und `.rpyc` dekompilieren. Nur Spiele, die ausschließlich rpyc-Dateien enthalten, benötigen `unrpyc`.
  - Automatische Erkennung von Ren'Py 8.x und 7.x mit genau passendem SDK. Fehlende SDKs werden automatisch heruntergeladen. Ist die genaue Version nicht verfügbar, wird eine Version aus derselben Hauptreihe verwendet und im Protokoll vermerkt.
  - Eine bereits im Spiel vorhandene Übersetzung in der Zielsprache wird automatisch erkannt. Ein Dialog fragt nach dem weiteren Vorgehen, um doppelte Importe mit SDK-Vorlagen zu vermeiden.
  - Ganze Projekte lassen sich exportieren und importieren. Zwischen Projekten mit gleicher Zielsprache lassen sich Übersetzungen anhand des Originaltexts wiederverwenden und Konflikte einzeln vergleichen.
- **Namensübersetzung und Figurenanalyse**
  - Automatisches Extrahieren von Figurendefinitionen, einschließlich `DynamicCharacter` und Platzhaltern für vom Spieler änderbare Namen
  - Erkennt das Programm den Standardnamen für eine leere Eingabe, zeigt es nur diesen Namen übersetzt an. Eigene Eingaben bleiben erhalten.
  - Ein einzelner KI-Aufruf übersetzt die Namen und analysiert Persönlichkeit, Sprechstil und Übersetzungsempfehlungen. Sehr lange Dialoge werden automatisch aufgeteilt. Die Stapelgröße richtet sich dynamisch nach dem Kontextfenster des Modells.
- **UI-Texte und Dialoge übersetzen und prüfen**
  - Suche, Statusfilter (alle, unübersetzt, übersetzt, fehlgeschlagen), Seitennavigation, Sortierung und Filter nach Figur
  - Überarbeitung im mehrzeiligen Editor, Vorschau des gefilterten Bereichs und stapelweises Ersetzen. Übersetzungen lassen sich nach Bestätigung für die Auswahl oder für eine einzelne Zeile löschen. Die Einträge erhalten wieder den Status „Nicht übersetzt“.
  - Übersetzung für einen Eintrag, markierte Einträge, die aktuelle Seite, alle unübersetzten Einträge, den aktuellen Filter oder bestimmte Figuren. Der Umfang wird vor dem Start bestätigt, und der Vorgang kann jederzeit gestoppt werden.
  - Drei mit einem Klick wechselbare Übersetzungsmodi (ausführlich mit allen Funktionen, leicht mit Begriffen, Namen und Vorschlägen, sowie reine Stapelverarbeitung) und fünf separate Kontextschalter
  - Stilleitfaden manuell schreiben oder von der KI aus Dialogstichproben erstellen lassen. Glossareinträge über die Oberfläche hinzufügen, löschen, bearbeiten, die Textquelle ansehen und nach Erfassungsart filtern.
  - Beim Extrahieren eingebetteter Texte können Sie nachverfolgen, welche festen Texte zur Anzeige an die Benutzeroberfläche übergeben werden, und sie im Quellcodekontext prüfen. Nach Ihrer Bestätigung werden sie in die Übersetzungstabelle übernommen.
- **Spiel exportieren**
  - Mit einem Klick Dialog- und UI-Übersetzungen einsetzen, einen Override-Block `translate python` für Figurennamen schreiben und Schriftarten für die Übersetzung einschließlich `font_replacement_map` sowie einen Zugang zur Sprachwahl einfügen
  - Automatischer Umgang mit Stolperfallen der Ren'Py-Formatierung mit `%`. Ungeschützte `%` werden maskiert, `strftime` und `%(name)s` bleiben erhalten.
  - Beim Dekompilieren erzeugte `.rpy` werden automatisch entfernt, damit das fertige Paket den nativen Bytecode des Spiels verwendet. Fehlt bei älteren Projekten die Sicherung des Originalbytecodes, enthält das Exportpaket den vom SDK neu kompilierten Bytecode. Die Exportseite und das Aufgabenprotokoll weisen darauf hin.
- **KI-Modellkonfiguration**
  - Unterstützung für OpenAI-kompatible Schnittstellen und das Anthropic-Messages-Protokoll (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go und weitere). Der Wechsel zwischen Konfigurationen wird sofort wirksam und unterbricht laufende Aufgaben nicht. Ein Verbindungstest steht zur Verfügung.
  - Dreistufiger Schalter für den Denkmodus (Standard übernehmen, ein oder aus), kompatibel mit gleich aufgebauten thinking-Parametern etwa von DeepSeek V4, GLM und Doubao. Bei leerem Temperaturfeld wird der Parameter nicht gesendet.
  - Für OpenCode Go (`opencode.ai`) wird automatisch ein stabiler Sitzungsheader `x-opencode-session` hinzugefügt.
  - In den Einstellungen finden Sie „Über“ und können auf GitHub Releases nach Updates suchen. Die Anwendung kann auch beim Start automatisch im Hintergrund nach Updates suchen.
- **Aufgabensystem und Diagnose**
  - Länger laufende Hintergrundaufgaben werden dauerhaft gespeichert und liefern Echtzeitprotokolle per SSE. Öffnen Sie die Aufgabenzentrale über die Seitenleiste der Startseite. Das Design wechseln Sie in der Tableiste. Im Projekt stehen ein ausklappbarer Aufgabenbereich, eine Statusleiste und eine Anzeige laufender Aufgaben zur Verfügung. Nach dem Neuladen oder einem Neustart wird die Verbindung automatisch wiederhergestellt und der gespeicherte Verlauf angezeigt. Aufgaben, die durch einen Dienstneustart unterbrochen wurden, erscheinen als unterbrochen.
  - Wenn Sie zur Startseite zurückkehren oder einen Projekt-Tab schließen, laufen die Hintergrundaufgaben weiter.
  - Das Protokoll unter dem Fortschrittsbalken zeigt Phasen, Stapel und Ergebnisse mit Zeitstempel. Neue Aufgaben und gewöhnliche Änderungen werden abgelehnt, wenn sie mit einer laufenden Aufgabe in Konflikt stehen. Während das Modell übersetzt, können Sie Übersetzungen von Hand speichern. Destruktive Aktionen wie das gesammelte Löschen der betroffenen Übersetzungen sind dann gesperrt. Versuchen Sie es erneut, sobald die laufende Aufgabe beendet ist.
  - Sie können 15 Aufgabentypen planen. Die automatische Suche nach eingebetteten Texten nutzt nur lokale Regeln und erfordert weder einen Modellaufruf noch eine Bestätigung. Geprüft wird nur die Sicherung des Originalspiels, die bereits mit dem Zielprojekt verknüpft ist.
  - Interaktive Aufgaben können auf eine manuelle Bestätigung warten, etwa bei erkannten vorhandenen Übersetzungen oder der Prüfung eingebetteter Texte. Nach dem Aktualisieren der Seite öffnet sich der Dialog erneut.
  - Übersetzungen können nach dem aktuellen Stapel gestoppt oder sofort abgebrochen werden. Ein neuer Versuch ergänzt nur unerledigte Einträge im eindeutig bestimmbaren Umfang der ursprünglichen Aufgabe.
  - Bricht bei der Stapelübersetzung von Dialogen oder UI-Texten der Antwortstream ab, wird die Anfrage automatisch wiederholt. Insgesamt sind bis zu 3 Versuche pro Anfrage möglich, die mehrfach Kosten verursachen können. Eine Zeitüberschreitung vor der ersten Antwort oder zwischen Ausgaben stoppt die Aufgabe weiterhin.
  - Die Nutzungsstatistik zeigt Trends nach Modell, Tokentyp und Projekt. Sie unterstützt zeitabhängige Preise und die Neuberechnung früherer Kosten. Details stehen im Anfrageprotokoll. Das Anwendungsprotokoll lässt sich nach Suchbegriff, Stufe und Modul filtern und wird standardmäßig 30 Tage aufbewahrt.
  - **Startseite → Einstellungen → Nutzungsstatistik → Kontingente und Budgets · Nur lokal** Eine Budgetwarnung ist nur ein Hinweis. Ein striktes Budget blockiert Anfragen bei zu wenig Guthaben, fehlenden Preisen oder ungeprüfter Kostenobergrenze.

</details>

---

## In fünf Schritten zur Übersetzung

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Vollautomatischer Übersetzungsablauf in fünf Schritten" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Eine ausführliche Tour durch die Oberfläche, Einzelheiten zur Feinabstimmung, den Prüfablauf für eingebettete Texte und die MCP-Client-Konfiguration finden Sie in der bebilderten [**Bedienungsanleitung**](guide.md).

---

## Schnellstart

### 1. Herunterladen und installieren

Laden Sie auf der [**Releases-Seite**](https://github.com/yschdxm/renpy-translator/releases) das Installationspaket oder die portable Version für Ihr Betriebssystem herunter.

| Plattform | Empfohlenes Format | Beschreibung |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Das Installationspaket benötigt keine Administratorrechte und enthält die Dekompilierumgebung. Die portable Version ist nach dem Entpacken sofort einsatzbereit. |
| **macOS** | `*.dmg` | Natives `.app`-Paket. Die Architektur ergibt sich aus dem jeweiligen Release-Paket. |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Für `x86_64` und `ARM64` verfügbar |

### 2. In drei Schritten loslegen

Auf der Startseite verwalten Sie Projekte, richten Modelle ein und sehen die Nutzung und die Anwendungsprotokolle ein.

1. **Anwendung starten**. Sie bleibt im Infobereich aktiv. Über das Kontextmenü können Sie jederzeit „Oberfläche öffnen“, „Im Browser öffnen“ oder „Dienst beenden“ wählen. Die Standardadresse der WebUI ist `http://localhost:7861`. **Einstellungen → LAN-Dienst** · Standardmäßig aus. Nach Aktivierung erfolgt der Zugriff über HTTPS.
   Der lokale Dienst bevorzugt standardmäßig Port 7861, der LAN-Dienst Port 7862. Ist der bevorzugte Port belegt oder vom System reserviert, wählt der Dienst automatisch einen freien Port und zeigt die bevorzugte und die tatsächlich verwendete Adresse an. Die Einstellungen bleiben unverändert. Beim nächsten Start versucht der Dienst zuerst wieder den bevorzugten Port.
   Die aktuelle HTTPS-Adresse finden Sie in den Einstellungen des LAN-Dienstes. MCP verwendet den Port, auf dem der lokale Dienst tatsächlich lauscht. Wenn sich die Adresse ändert, kopieren Sie die neue MCP-URL mit einem Klick aus den Einstellungen und aktualisieren Sie sie in Ihren externen Clients.
2. **KI-Modell einrichten**. Fügen Sie in der Modellkonfiguration einen Anbieter oder eine benutzerdefinierte OpenAI-kompatible Schnittstelle hinzu, etwa DeepSeek, Claude, GPT, OpenRouter oder OpenCode Go. Prüfen Sie Kontextfenster und maximale Ausgabelänge, testen Sie die Verbindung und speichern und aktivieren Sie die Konfiguration.
3. **Spiel importieren und mit der Übersetzung beginnen**. Wählen Sie in der Projektverwaltung einen Spielordner, ziehen Sie ein `.zip`-Archiv hinein oder verwenden Sie eine Sicherung des Originalspiels. Wählen Sie anschließend die Zielsprache. Das passende Ren'Py-SDK wird beim Erstellen des Projekts bei Bedarf heruntergeladen. Unter „Pfade“ können Sie es vorab auch manuell herunterladen.

<details>
<summary><b>📁 Datenordner verschieben und Voraussetzungen für das Dekompilieren reiner rpyc-Spiele</b></summary>

<br>

#### Datenordner
- **Portable Version**. Ist kein benutzerdefinierter Pfad gesetzt und das Verzeichnis beschreibbar, werden die Daten standardmäßig neben der ausführbaren Datei gespeichert. Prüfen Sie vor einem Upgrade den tatsächlichen Pfad, beenden Sie den Dienst und legen Sie eine vollständige Sicherung an einem separaten Ort ab.
- **Installierte Version**. Der Windows-Assistent verwendet standardmäßig `%LOCALAPPDATA%\renpy-translator`. Der Pfad ist im Assistenten und in der Anwendung unter „Pfade → Datenordner“ anpassbar. Legen Sie vor einer Migration in der Anwendung die Sicherung außerhalb des alten und neuen Datenordners und des Installationsverzeichnisses ab. Bei erneutem Start des Installationspakets wird die vorhandene Version automatisch erkannt. Möglich sind ein **Update am bisherigen Installationsort** mit Beibehaltung des Datenordners und eine Neuinstallation. Die Installationssprache ist wählbar. Beim ersten Mal ist die Windows-Anzeigesprache voreingestellt, ersatzweise Englisch. Updates schlagen die letzte Auswahl vor. Die Deinstallation verwendet die Installationssprache. Unter Windows bleiben die Daten bei der Deinstallation standardmäßig erhalten. Im interaktiven Modus können Sie das Löschen der Anwendungsdaten im angezeigten Ordner einschließlich der Projekte und lokalen Sicherungen bestätigen. Bei der unbeaufsichtigten Deinstallation bleiben die Daten immer erhalten.

#### Dekompilierabhängigkeiten (nur für Spiele ohne Quellcode, die ausschließlich rpyc-Dateien enthalten)
- Das Windows-Installationspaket und das portable ZIP enthalten `unrpyc` und `python-embed`. Sie werden nur aufgerufen, wenn zu einer `.rpyc`-Datei der passende Quellcode fehlt.
- In Entwicklungsumgebungen und älteren portablen Windows-Versionen mit fehlenden Komponenten laden Sie den Quellcode von [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4) herunter, entpacken ihn und benennen den Ordner in `tools/unrpyc/` um. Für eingefrorene Laufzeitumgebungen entpacken Sie zusätzlich [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) nach `tools/python-embed/`. Fehlt die Konfiguration bei reinen rpyc-Spielen, zeigt die Projekterstellung konkrete Installationshinweise.

</details>

---

## Entwicklung und technische Architektur

Lesen Sie vor dem ersten Beitrag den [Entwicklungseinstieg](../../CONTRIBUTING.md). Er behandelt den isolierten Start, die Aufgaben der Verzeichnisse, [Frontend und UI](../../contributing/ui.md), die [Testmatrix](../../contributing/testing.md) sowie [Commits und Releases](../../contributing/delivery.md).

**Technik**. Backend mit `FastAPI + SSE + SQLite (Python 3.12)`, Frontend mit `Vue 3 + TypeScript + Naive UI + Pinia` und drei Oberflächen mit `pywebview + pystray` (Infobereich, Desktopfenster und Browser-WebUI).

<details>
<summary><b>🛠️ Aus dem Quellcode starten und testen</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Betriebsmodi**. Die WebUI verwendet standardmäßig `http://localhost:7861`. Der Port ist über die Umgebungsvariable `PORT` änderbar. Führen Sie nach Frontend-Änderungen in `web/` erneut `npm run build` aus.

```bash
uv run python run.py              # Infobereichsmodus (Standard, öffnet die Oberfläche automatisch, bei der Entwicklung mit Protokollkonsole)
uv run python run.py --mode gui   # Nur Desktopfenster (beim Schließen endet die Oberfläche, der Dienst läuft im Hintergrund weiter)
uv run python run.py --mode web   # Nur Browser öffnen
uv run python run.py --mode server # Dienst im Vordergrund (zur Fehlersuche)
uv run python run.py --mode stop  # Hintergrunddienst beenden
```

**Tests ausführen**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Plattformübergreifende Pakete und CI-Releases</b></summary>

<br>

PyInstaller unterstützt keine Cross-Kompilierung. GitHub Actions (`.github/workflows/build.yml`) baut beim Push eines Tags `v*` oder bei manueller Auslösung automatisch nach Plattformmatrix.

```text
renpy-translator-setup-<ver>-windows.exe          Windows-Installationspaket (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows-Version ohne Installation
renpy-translator-<ver>-macos.dmg                  macOS (.app-Paket, Architektur je nach Release-Paket)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Allgemeines Linux-Paket ohne Installation (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Allgemeines Linux-Paket ohne Installation (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Portables Linux-Paket (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Portables Linux-Paket (ARM64)
```

> Die Versionsnummer wird automatisch aus dem Tag abgeleitet, etwa `v0.3.0` → `0.3.0`. Manuell ausgelöste Testbuilds verwenden `dev` als Platzhalter.

**Lokaler Build (Windows)**

Bereiten Sie `staging/tools/unrpyc` und `staging/tools/python-embed` in einem sauberen Build-Arbeitsverzeichnis vor. Erstellen Sie keine Pakete in einem portablen Verzeichnis, das bereits Benutzerprojekte, Konfiguration oder Protokolle enthält. Erstellen Sie zuerst das Installationspaket und fügen Sie danach dem portablen ZIP die Analysekomponenten hinzu. Alle Abhängigkeiten und plattformübergreifenden Schritte finden Sie im [Build-Workflow](../../.github/workflows/build.yml).

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Abhängigkeiten für das Linux-Desktopfenster**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` sind in `.deb` und `.rpm` für die automatische Installation deklariert. Fehlen die Desktop-Abhängigkeiten, stehen der Vordergrunddienst und der Browser zur Verfügung.

</details>

<details>
<summary><b>🏗️ Architektur, Projektverzeichnisbaum und Datenbanktabellen</b></summary>

<br>

#### Kernarchitektur
- **Getrenntes Frontend und Backend** · FastAPI REST + SSE. Jedes Fenster zeigt Fortschritt und Modellausgabe über eine SSE-Verbindung in Echtzeit an. Nach einem Verbindungsabbruch werden gespeicherte Ereignisse nachgeladen, ohne Modellanfragen erneut zu senden.
- **Dauerbetrieb im Infobereich**. Dienst, Desktopfenster und Browser laufen als getrennte Prozesse. Hintergrundaufgaben laufen auch dann weiter, wenn alle Oberflächen geschlossen sind.
- **Persistente Aufgaben**. Aufgaben und Ereignisstrom werden in `data/app.db` gespeichert. Nach Aktualisierung und Wiederverbindung wird der Verlauf automatisch abgespielt. Aufgaben, die miteinander in Konflikt stehen, können nicht gleichzeitig laufen. Abbruchzustände sind vereinheitlicht, sodass `cancelled` nicht fälschlich als `failed` erscheint.
- **SQLite-Isolation**. Jedes Projekt hat eine eigene `project.db`. WAL-Modus und eine reentrante Sperre pro Instanz serialisieren gleichzeitige Zugriffe. Übersetzungen werden einzeln gespeichert.
- **Fehlerdiagnose**. Die Oberfläche zeigt Fehler an, das Anwendungsprotokoll erfasst bereinigten Kontext, und bei Bedarf kann ein Diagnosepaket exportiert werden.
- **Ermittlung des Datenstammverzeichnisses**. Reihenfolge für `rt_home`: `RT_HOME` → plattformspezifischer Pfadverweis → Pfadverweis neben dem Programm → beschreibbares portables Verzeichnis oder Plattform-Datenverzeichnis.

#### Projektstruktur

```text
renpy-translator/
├── run.py                     # Einheitlicher Einstiegspunkt (tray/gui/web/server/stop)
├── renpy-translator.spec      # PyInstaller-Paketkonfiguration mit Kommentaren zur Liste verzögert geladener Komponenten
├── installer/                 # Inno-Skript, RPM-Spec, Desktop-Datei und Symbolerstellung
├── .github/workflows/         # Plattformübergreifender CI-Build mit Smoke-Tests für health/deep und verzögert geladene Abhängigkeiten
├── tests/                     # pytest-Tests für automatische Exportreparatur, Stapelwiederholung und Migrationsvorprüfung
├── server/                    # FastAPI-Backend
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Aufgabenverlauf, Fortschritt, Rückfragen, Abbruch und gegenseitiger Ausschluss
│   ├── mcp_service/           # MCP-Anbindung (Streamable HTTP @ /mcp mit ausgewählten oder allen Werkzeugen)
│   └── api/                   # REST-Routen (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend mit Vue 3, Vite, TS und Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Reiner Logikkern ohne UI-Abhängigkeit
│   ├── db/                    # Projektdatenbank mit Repositorys für Basistabellen, Inhalte, Figuren, Glossar, eingebettete Texte, Updates und Diagramme
│   ├── database.py            # Fassade des db-Pakets (from db import ProjectDatabase)
│   ├── translator.py          # Fassade für KI-Übersetzungen (Stapel, Einzeleintrag, Namen und Analyse)
│   ├── llm_client.py          # OpenAI-kompatibler Client mit Wiederholungsversuchen und Fehlerklassifizierung
│   ├── prompts.py / prompt_data.py   # Prompt-Vorlagen und statische Referenzdaten
│   ├── token_budget.py        # Einheitliche Berechnung des Tokenbudgets für Stapel, Kontext und Ausgabegrenze
│   ├── translation_service.py # Übersetzungssteuerung für Stapelbildung, Kontext und Speicherung
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Statische Analyse des Handlungsverlaufs mit Verzweigungen, Szenen und Rekonstruktion dynamischer Sprünge (experimentell)
│   ├── scene_builder.py / scene_composer.py   # Aufbau des Handlungsdiagramms und Zusammensetzen der Szenenvorschaubilder mit Pillow
│   ├── render_sandbox.py      # Sandbox für die Darstellung mit Ren'Py (besonders experimentell)
│   ├── ai_screener.py         # KI-Prüfung eingebetteter Texte
│   ├── source_tree.py         # Cache des Quellcodebaums zur Wiederverwendung von E/A zwischen Vorauswahl und Detailprüfung
│   ├── embedded_strings.py    # Extrahieren und Markieren eingebetteter Texte
│   ├── rt_home.py             # Ermittlung des Datenstammverzeichnisses
│   ├── proc_registry.py       # Registry für Unterprozesse, die beim Beenden ganze Prozessbäume beendet, um verwaiste Prozesse zu verhindern
│   ├── services/              # Fachdienste für Projekterstellung, Updates, Export, Namen, eingebettete Texte, Handlungs- und Beziehungsdiagramme sowie gemeinsame Ablaufsteuerung durch game_pipeline
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Benutzerdaten (werden nicht eingecheckt)
```

#### Datenbanktabellen

| Tabelle | Beschreibung |
| :--- | :--- |
| `project_meta` | Projektmetadaten als Schlüssel-Wert-Paare |
| `dialogues` | Dialogübersetzungen mit Zuordnung zum label |
| `ui_texts` | Übersetzungen von UI-Texten |
| `characters` | Figureninformationen mit Namen, Profilen und Anzahl der Dialogzeilen. Primärschlüssel ist `id`. |
| `glossary` | Glossar |
| `embedded_candidates` | Kandidaten für eingebettete Texte mit dauerhaft gespeicherten KI-Entscheidungen |
| `story_nodes` / `story_edges` | Szenenknoten und Sprungkanten des Handlungsdiagramms (experimentell) |
| `story_scenes` / `story_scene_edges` | Szenenkarten, mögliche Vorschaubilder und Zuordnungen (experimentell) |
| `char_relations` / `char_avatars` | Figurenbeziehungen und Figurenporträts (experimentell) |
| `data/app.db: jobs / job_events / settings` | Aufgaben, Ereignisstrom und globale Einstellungen |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Geplante Aufgaben, Verlauf der LLM-Aufrufe und tägliche Nutzung |

</details>

---

## Danksagung, Lizenz und Hinweise zur Einhaltung rechtlicher Vorgaben

Dieses Projekt steht unter der **MIT-Lizenz** (siehe [LICENSE](../../LICENSE)). Besonderer Dank gilt den folgenden Open-Source-Projekten.

- **[Ren'Py](https://github.com/renpy/renpy)** ([offizielle Website](https://www.renpy.org/)). Das Tool verwendet dessen SDK, um Übersetzungsvorlagen zu erzeugen und exportierte Spiele auszuführen. Die Lizenz ist vorwiegend MIT, einige Komponenten stehen unter LGPL. Das Urheberrecht liegt bei Tom Rothamel und den Mitwirkenden. Das Tool verteilt das SDK nicht und leitet zum Download von der offiziellen Website an.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. Decompiler für `.rpyc` (MIT-Lizenz, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Der vollständige Lizenztext liegt in den Distributionspaketen unter `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (PSF-Lizenz, `tools/python-embed/LICENSE.txt`). Wird nur mit Windows-Paketen geliefert und dient dem Dekompilier-Unterprozess in eingefrorenen Laufzeitumgebungen.

> [!CAUTION]
> **Vor der Nutzung unbedingt prüfen**
> 1. Dieses Tool dient ausschließlich **Lernen, Forschung und privater Nutzung**. Übersetzen Sie nur Spiele, an denen Sie die rechtmäßigen Rechte besitzen oder für die Ihnen der ursprüngliche Urheber ausdrücklich die Erlaubnis erteilt hat. Verwenden Sie es nicht zur rechtsverletzenden Verbreitung oder für kommerzielle Zwecke.
> 2. Sichern Sie die Originaldateien des Spiels am besten vor der Übersetzung oder Versionsaktualisierung.
> 3. Mit der Nutzung bestätigen Sie, dass Sie den vollständigen Haftungsausschluss unten gelesen und akzeptiert haben und die rechtliche Verantwortung sowie die Verantwortung für Ihre Nutzung selbst tragen.

<details>
<summary><b>📜 Vollständigen Haftungsausschluss aufklappen (9 vollständige Rechtsklauseln)</b></summary>

<br>

#### 1. Zweck des Tools
Dieses Tool (Ren'Py-Spielübersetzer) dient ausschließlich **Lernen, Forschung und privater Nutzung**. Es soll Benutzern helfen, Spiele zu übersetzen, **an denen sie rechtmäßige Rechte besitzen** oder **für die der ursprüngliche Urheber ausdrücklich seine Erlaubnis erteilt hat**.

#### 2. Verantwortung der Benutzer
Benutzer dieses Tools müssen die folgenden Vorgaben beachten.
- **Örtliche Gesetze und Vorschriften einhalten**. Stellen Sie sicher, dass Ihre Nutzung den Gesetzen und Vorschriften Ihres Landes und Ihrer Region entspricht.
- **Geistiges Eigentum achten**. Übersetzen Sie nur Spiele, an denen Sie rechtmäßige Rechte besitzen oder für die Sie eine Genehmigung erhalten haben.
- **Eine rechtsgültige Erlaubnis einholen**. Stellen Sie vor der Übersetzung eines Spiels sicher, dass Sie die ausdrückliche Erlaubnis des ursprünglichen Urhebers oder Rechteinhabers haben.
- **Verantwortung für die Nutzung übernehmen**. Benutzer tragen die volle Verantwortung für sämtliche Folgen der Nutzung dieses Tools.

#### 3. Einhaltung gesetzlicher Vorgaben
Die gesetzlichen Bestimmungen hierzu unterscheiden sich je nach Land und Region.
- **Urheberrecht**. Das Übersetzungsrecht ist Teil des Urheberrechts. Übersetzen ohne Genehmigung kann eine Urheberrechtsverletzung darstellen.
- **Inhaltsvorschriften**. Je nach Land gelten unterschiedliche Regeln für die Verbreitung digitaler Inhalte.
- **Digitales Urheberrecht**. Gesetze wie der DMCA enthalten besondere Vorschriften für digitale Inhalte.
- **Exportkontrollen**. Bestimmte Inhalte können Exportkontrollvorschriften unterliegen.

**Benutzer müssen sich über einschlägige regionale Gesetze und Vorschriften informieren und sie einhalten.**

#### 4. Haftungsausschluss für die Entwickler
Die Entwickler dieses Tools erklären Folgendes.
- Sie **erstellen, speichern und verbreiten keine** Spielinhalte.
- **Sie fördern und unterstützen keine Form der Rechtsverletzung.**
- **Sie übernehmen keine rechtliche Verantwortung für die Nutzung durch Benutzer.**
- **Sie haften nicht für unmittelbare oder mittelbare Verluste durch die Nutzung dieses Tools.**
- **Sie behalten sich vor, das Tool jederzeit zu ändern, zu aktualisieren oder einzustellen.**

#### 5. Urheberrechtshinweis
- Das Urheberrecht an der Ren'Py-Engine liegt bei [Tom Rothamel](https://www.renpy.org/)
- Dieses Tool unterstützt lediglich bei der Übersetzung und besitzt keine Urheberrechte an Spielen.
- Das Urheberrecht an übersetzten Spielen verbleibt beim ursprünglichen Urheber.
- Benutzer sollten das geistige Eigentum und die Arbeit der ursprünglichen Urheber respektieren.

#### 6. Verbotene Handlungen
Die Nutzung dieses Tools für folgende Zwecke ist untersagt.
- Urheberrechtlich geschützte Werke ohne Genehmigung übersetzen
- Nicht genehmigte Übersetzungen verbreiten
- Das geistige Eigentum anderer verletzen
- Rechtswidrige Inhalte verbreiten
- Sonstige rechtswidrige Handlungen

#### 7. Haftungsausschluss
**Dieses Tool wird im vorliegenden Zustand und ohne ausdrückliche oder stillschweigende Gewährleistung bereitgestellt. Die Entwickler haften unter keinen Umständen für die folgenden Fälle.**
- Direkte, indirekte, beiläufige, besondere, strafbezogene oder Folgeschäden
- Sämtliche Folgen eines Verstoßes gegen örtliches Recht
- Sämtliche Ansprüche aufgrund von Urheberrechtsverletzungen

#### 8. Zustimmung durch Nutzung
Mit der Nutzung dieses Tools bestätigen Sie Folgendes.
- Sie haben alle Bedingungen dieses Haftungsausschlusses gelesen und verstanden und stimmen ihnen zu.
- Sie bestätigen, dass die Nutzung dieses Tools in Ihrer Region zulässig ist.
- Sie verpflichten sich, alle geltenden Gesetze und Vorschriften einzuhalten.

#### 9. Anwendbares Recht
Für die Auslegung und Durchsetzung dieses Haftungsausschlusses gilt das Recht am Sitz der Entwickler. Streitigkeiten sind durch gütliche Einigung beizulegen.

*Zum Schluss noch eine Bitte: Respektieren Sie die Arbeit der Spieleentwickler und unterstützen Sie Originalspiele. Halten Sie sich an örtliche Gesetze und Vorschriften und achten Sie geistiges Eigentum. Dieses Tool dient ausschließlich dem Lernen und der Forschung. Verwenden Sie es nicht für kommerzielle Zwecke.*

</details>

---

## 💝 Entwicklung unterstützen

Das Tool ist kostenlos und quelloffen. Die Nutzung von Modellen Dritter kann Kosten verursachen. Wenn es Ihnen viel Übersetzungsarbeit erspart, freuen wir uns über einen **Star** oder einen Kaffee über eine der folgenden Möglichkeiten. Jede Unterstützung trägt zu künftigen Funktionsupdates und Fehlerbehebungen bei.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Geben Sie dem Projekt einen Star!" width="660">
</a>

<sub>🐳 Das Unterstützungsbanner stammt von <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>. Der README-Bannerdienst von Dafeiyu passt die Stufe automatisch an die Anzahl der GitHub-Stars an. Sie können auch Ihrem eigenen Repository ein Banner hinzufügen.</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Auf Afdian unterstützen"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Alipay-Zahlungscode" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="WeChat-Pay-Zahlungscode" height="320"> |

</div>
