# Übersetzungswerkzeug für Ren'Py · Benutzerhandbuch

[README](README.md) · [Herunterladen](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Importieren Sie mit dem Übersetzungswerkzeug für Ren'Py einen Spielordner oder eine ZIP-Datei in ein lokales Projekt, prüfen Sie die Übersetzungen und exportieren Sie eine Kopie des Spiels zum Testen.

> Importieren Sie nur Spiele, denen Sie vertrauen und die Sie verarbeiten dürfen. Modellanfragen können Quelltext, Übersetzungen und Kontext enthalten und Kosten verursachen. Übersetzen Sie zunächst eine kleine Textmenge zur Probe.

Modellkonfiguration → Projektverwaltung → Namen und Figuren → Oberflächentexte → Dialoge → Schriftartkonfiguration → Spiel exportieren

## 1. Modellkonfiguration

![Modellkonfiguration](../screenshots/07-settings.png)

Wählen Sie einen Anbieter oder geben Sie einen eigenen kompatiblen Endpunkt an. Geben Sie den Schlüssel und die Modell-ID ein und prüfen Sie das Kontextfenster und die maximale Ausgabelänge. Testen Sie die Verbindung, speichern Sie die Konfiguration und aktivieren Sie sie.

Die aktive Konfiguration gilt für alle Projekte. Beim Abrufen der Modellliste wird nur der Katalog abgefragt. Tragen Sie die tatsächlichen Limits des Dienstes ein. Tokens für Schlussfolgerungen können auf das Ausgabelimit angerechnet werden. Wenn die maximale Ausgabelänge nach einem Upgrade leer ist, tragen Sie den Wert erneut ein.

In den erweiterten Einstellungen können Sie die Temperatur und den Schlussfolgerungsmodus anpassen. Explizites Caching ist standardmäßig deaktiviert und steht nur bei bestimmten Kombinationen aus Endpunkt und Modell zur Verfügung. Das Schreiben in den Cache oder die Speicherung darin kann kostenpflichtig sein.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Pfadeinstellungen

![Pfadeinstellungen](../screenshots/11-paths.png)

Das Programm sucht anhand der Engine-Version nach dem passenden SDK und versucht, es bei Bedarf herunterzuladen. Wenn eine Ersatzversion verwendet wird, prüfen Sie das Aufgabenprotokoll. Warten Sie vor dem Verschieben der Daten, bis alle Aufgaben abgeschlossen sind, und wählen Sie einen leeren Ordner. Schließen Sie das Programm während des Verschiebens nicht.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Exportieren Sie vor dem Update ein Projektpaket, beenden Sie den Hintergrunddienst und kopieren Sie das gesamte Datenverzeichnis. Sichern Sie die Spieldateien separat. Öffnen Sie bei der Rückkehr zur alten Version die Kopie von vor dem Update mit der alten Programmversion und bewahren Sie Übersetzungen aus der neuen Version getrennt auf.

> Sichern Sie alle Daten außerhalb beider Ordner und planen Sie Platz für eine vollständige Kopie ein. Die Anwendung kopiert und prüft die Dateien vor dem Wechsel und entfernt anschließend nur identische Originale. Für ein Programmupdate ist kein Umzug nötig.

## 3. Projektverwaltung

![Projektverwaltung](../screenshots/01-projects.png)

Wählen Sie beim Anlegen eines Projekts eine von 41 Zielsprachen. Standardmäßig entspricht die Zielsprache der Sprache der Oberfläche. Sie können sie auch in den Einstellungen festlegen. Legen Sie für eine andere Zielsprache ein neues Projekt aus dem Originalspiel an.

Wählen Sie den Ordner des Originalspiels mit dem Unterordner game. Sie können auch eine ZIP-Datei hochladen oder ein Projekt aus einer Sicherung erstellen. Fehlt der Quellcode, kann unrpyc erforderlich sein. Wird eine Übersetzung in der Zielsprache erkannt, können Sie sie behalten, nur aus der Arbeitskopie entfernen oder den Vorgang abbrechen.

![Projektverwaltung](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Das Projektpaket sichert die Übersetzungsarbeit. Die Sicherung des Originalspiels dient der Reparatur oder als Grundlage für ein neues Projekt. Das exportierte Spiel dient zum Testen. Die drei können einander nicht ersetzen.

### Spielsicherungen

Beim Löschen eines Projekts bleibt die Sicherung des Originalspiels erhalten. Für ältere Projekte können Sie eine Sicherung derselben Version ergänzen. Beim Wechsel des externen Sicherungsordners werden vorhandene Sicherungen nicht verschoben. Prüfen Sie vor dem Aufräumen die zugehörigen Projekte.

`backups/originals/` · SHA-256

## 4. Namen und Figuren

![Namen und Figuren](../screenshots/02-names.png)

Legen Sie zuerst die übersetzten Namen der Hauptfiguren fest. Stapelaktionen füllen nur fehlende Einträge. Die Option zum Beibehalten des Originalnamens wirkt sich auf bereits zugeordnete Texte aus. Beim Löschen übersetzter Namen werden die manuell vergebenen Namen der ausgewählten Figuren entfernt. Beim Löschen der Analyse werden nur die Figurenprofile entfernt.

### Namenszuordnungen prüfen

Vergleichen Sie Original und Übersetzung und bestätigen, verknüpfen oder ignorieren Sie die Zuordnung. Bereits bearbeitete Einträge können rückgängig gemacht werden. Die Auswahl im Tabellenkopf erfasst alle Seiten der gefilterten Ergebnisliste. Prüfen Sie vor dem Absenden die Anzahl.

Prüfen Sie zuerst, welche Einträge zur Prüfung eingereicht werden und wie vorhandene Ergebnisse behandelt werden. Bei der Prüfung von Personennamen können Sie nur Vorschläge erzeugen lassen oder passende Ergebnisse automatisch übernehmen. Wenn Sie einen Stapel rückgängig machen, bleiben spätere Änderungen erhalten.

> Importieren Sie nur Spiele, denen Sie vertrauen und die Sie verarbeiten dürfen. Modellanfragen können Quelltext, Übersetzungen und Kontext enthalten und Kosten verursachen. Übersetzen Sie zunächst eine kleine Textmenge zur Probe.

## 5. Oberflächentexte

![Oberflächentexte](../screenshots/03-strings.png)

Suchen Sie im Original oder in der Übersetzung. Über den Tabellenkopf wählen Sie die aktuelle Seite aus, über das Menü alle gefilterten Ergebnisse. Beim Übersetzen der Auswahl werden nur leere Einträge ergänzt. Klicken Sie zum Bearbeiten auf die Übersetzung und speichern Sie mit Ctrl/⌘+Enter. Prüfen Sie vor dem stapelweisen Ersetzen die Variablen und Tags in der Vorschau.

### Eingebettete Texte

Die lokale Suche ruft kein Modell auf. Prüfen Sie den Quellcode, damit Schlüssel der Programmlogik nicht als Anzeigetexte erfasst werden. Bei der KI-Prüfung wird der zugehörige Code gesendet. Beim Übernehmen der Extraktion werden alle ausstehenden Einträge verarbeitet, unabhängig vom aktuellen Filter.

Prüfen Sie nach einem Fehler oder Abbruch zuerst die ursprüngliche Aufgabe in der Aufgabenzentrale. Bei einem erneuten Versuch werden nur offene Einträge aus der ursprünglichen Auswahl bearbeitet. Lässt sich die Auswahl nicht bestätigen, kehren Sie zur ursprünglichen Seite zurück und wählen Sie die Einträge erneut aus. Bereits gesendete Anfragen können weiterhin Kosten verursachen.

## 6. Dialoge

![Dialoge](../screenshots/04-dialogue.png)

Filtern Sie nach Figuren. Im Menü für weitere Aktionen können Sie einen Stilleitfaden schreiben oder generieren lassen. Der ausführliche Modus verwendet alle Referenzinformationen. Der reduzierte Modus behält Begriffe, Namen und Übersetzungsvorschläge bei. Der reine Stapelmodus fügt keine Referenzinformationen hinzu.

### Feineinstellungen und Anhalten

Die Anzahl der Referenzeinträge kann auf 0–200 eingestellt werden. Bei der Stapelverarbeitung wird nur der Kontext vor dem ersten Eintrag des jeweiligen Stapels übernommen. Die Stapelgröße wird automatisch angepasst. Wenn Sie nach dem aktuellen Stapel anhalten, wartet das Programm auf bereits gesendete Anfragen und speichert gültige Übersetzungen.

Prüfen Sie nach einem Fehler oder Abbruch zuerst die ursprüngliche Aufgabe in der Aufgabenzentrale. Bei einem erneuten Versuch werden nur offene Einträge aus der ursprünglichen Auswahl bearbeitet. Lässt sich die Auswahl nicht bestätigen, kehren Sie zur ursprünglichen Seite zurück und wählen Sie die Einträge erneut aus. Bereits gesendete Anfragen können weiterhin Kosten verursachen.

## 7. Glossar

![Glossar](../screenshots/05-glossary.png)

Fügen Sie Originaltext, Übersetzung und Typ hinzu. Filtern Sie nach Quelle und klicken Sie zum Überarbeiten auf die Übersetzung. Bei einer seitenübergreifenden Auswahl entfernt das Leeren nur die Übersetzungen. Das Löschen entfernt die ausgewählten Begriffe dauerhaft.

Bei aktiviertem Glossar können passende Begriffe bei späteren Übersetzungen als Referenz dienen. Änderungen an Begriffen überschreiben keine vorhandenen Übersetzungen.

## 8. Übersetzungen exportieren und importieren

Sie können nach Excel, Word, TXT oder JSON exportieren. Beim Rückimport von JSON werden die Einträge anhand des Originaltexts zugeordnet. Aus einem Word-Dokument für die Übersetzung werden die Zeilen einzeln übernommen. Typ, Umfang, Zeilenzahl und Reihenfolge müssen erhalten bleiben. Beim Import zwischen Projekten muss die Zielsprache übereinstimmen. Prüfen Sie vorab die Konfliktvorschau.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Das Projektpaket sichert die Übersetzungsarbeit. Die Sicherung des Originalspiels dient der Reparatur oder als Grundlage für ein neues Projekt. Das exportierte Spiel dient zum Testen. Die drei können einander nicht ersetzen.

## 9. Verzweigungsdiagramm der Handlung

![Verzweigungsdiagramm der Handlung](../screenshots/09-story-graph.png)

Nach dem Erstellen können Sie Zweige aufklappen, nach Szenen suchen oder zu einem Ende springen. Beim erneuten Erstellen kann das Modell erneut aufgerufen werden. Dynamische Sprünge können fehlen, und KI-Zusammenfassungen dienen nur zur Orientierung. Die experimentelle Darstellung mit der Engine führt Spielcode aus. Aktivieren Sie sie nur für vertrauenswürdige Spiele.

## 10. Beziehungsdiagramm der Figuren

![Beziehungsdiagramm der Figuren](../screenshots/10-relations.png)

Filtern Sie nach Gruppenzugehörigkeit oder sehen Sie sich gemeinsame Auftritte an. Von der KI abgeleitete Beziehungen können fehlerhaft sein. Sie können Beziehungen manuell hinzufügen. Diese bleiben beim erneuten Generieren erhalten. Die Option zur Darstellung mit der Engine gilt auch für das Handlungsdiagramm.

## 11. Spiel exportieren

![Spiel exportieren](../screenshots/06-export.png)

Fügen Sie zuerst Schriftarten hinzu und prüfen Sie unübersetzte Einträge sowie Exportwarnungen. Je nach Unterstützung durch das Spiel können Sie eine Standardsprache, ein schwebendes Symbol oder eine eingebettete Schaltfläche wählen. Hat das Spiel bereits ein Sprachmenü, testen Sie nach dem Export mit diesem Menü.

Korrigieren Sie fehlerhafte Variablen oder Tags in jedem betroffenen Eintrag. Andernfalls wird für diese Einträge beim Export der Originaltext beibehalten. Bei einem Konflikt mit einem gleichlautenden Glossarbegriff oder Personennamen hat die Übersetzung des Eintrags Vorrang.

Beim Export wird auf Kompilierungsfehler geprüft. Die automatische Reparatur kann das Modell aufrufen, Übersetzungen umschreiben oder problematischen eingebetteten Text überspringen. Schlägt der Export weiterhin fehl, suchen Sie das betroffene Skript im Aufgabenprotokoll und prüfen Sie es.

`exports/<project>/<project>-translated.zip`

Prüfen Sie zuerst Personennamen, Begriffe und Stil. Übersetzen Sie dann Oberfläche und Dialoge in mehreren Durchgängen. Prüfen Sie Schriftarten, Variablen und Tags vor dem Export. Entpacken Sie das exportierte Spiel und testen Sie Menüs, Spielstände und Verzweigungen direkt im Spiel.

## 12. Spielversion aktualisieren und Projekt reparieren

Ist eine neue Spielversion verfügbar, wählen Sie die Versionsaktualisierung, geben Sie das Originalspiel in der neuen Version an und prüfen Sie anschließend den Aktualisierungsbericht. Reguläre Programmupdates migrieren die Projektdatenbank automatisch. Bei Exportproblemen mit älteren Projekten verwenden Sie zur Reparatur das Originalspiel derselben Version oder eine zugehörige Sicherung. Verwenden Sie dafür kein bereits übersetztes Exportpaket.

### Aktualisieren und zur vorherigen Version zurückkehren

Exportieren Sie vor dem Update ein Projektpaket, beenden Sie den Hintergrunddienst und kopieren Sie das gesamte Datenverzeichnis. Sichern Sie die Spieldateien separat. Öffnen Sie bei der Rückkehr zur alten Version die Kopie von vor dem Update mit der alten Programmversion und bewahren Sie Übersetzungen aus der neuen Version getrennt auf.

> Die Installationssprache ist wählbar. Beim ersten Mal ist die Windows-Anzeigesprache voreingestellt, ersatzweise Englisch. Updates schlagen die letzte Auswahl vor. Die Deinstallation verwendet die Installationssprache. Unter Windows bleiben die Daten bei der Deinstallation standardmäßig erhalten. Im interaktiven Modus können Sie das Löschen der Anwendungsdaten im angezeigten Ordner einschließlich der Projekte und lokalen Sicherungen bestätigen. Bei der unbeaufsichtigten Deinstallation bleiben die Daten immer erhalten.

**Windows · v0.1.0–v0.5.16**　Unter Windows wird bei der Deinstallation der gesamte Installationsordner gelöscht. Speichern Sie Daten und Sicherungen außerhalb dieses Ordners.

Prüfen Sie beim ersten Öffnen eines älteren Projekts die Zielsprache und die Ebene, in die geschrieben wird. Die Bestätigung der Sprache wandelt keine Übersetzungen um. Sehen Sie sich die betroffenen Einträge in der Vorschau an, bevor Sie entscheiden, ob Sie sie migrieren, archivieren oder wiederherstellen möchten.

## 13. Prompt-Einstellungen

Projektvorlagen haben Vorrang vor globalen Vorlagen. Die Oberflächensprache bestimmt, welcher Vorlagensatz verwendet wird. Ältere Anpassungen für vereinfachtes Chinesisch bleiben unter dieser Sprache erhalten. Fehlen Zielvariablen, prüfen Sie die Vorlage, bevor Sie ihre weitere Verwendung bestätigen oder zur integrierten Vorlage wechseln. Die Offline-Vorschau verwendet synthetische Beispieldaten.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Anwendungsprotokoll

Filtern Sie nach Suchbegriff, Protokollstufe und Modul. In den Protokolleinstellungen können Sie ein bereinigtes Diagnosepaket exportieren oder vorübergehend ausführliche Protokolle aktivieren. Die Aufbewahrungsfrist beträgt standardmäßig 30 Tage. Eine kürzere Frist löscht abgelaufene Protokolle dauerhaft. Modellanfragen werden separat protokolliert.

`logs/` · `app.log`

### Anfrageprotokoll

Die Details der rund 500 jüngsten Anfragen können Originaltexte und Übersetzungen enthalten. Beim Leeren der Details werden Anfragen und Antworten aller Projekte gelöscht. Die zusammengefassten Nutzungsdaten bleiben erhalten.

## 15. Geplante Aufgaben

Wählen Sie Projekt und Umfang und legen Sie einen Countdown, einen Zeitpunkt oder ein Zeitfenster fest. Zeitfenster können über Mitternacht hinausreichen. An ihrem Ende werden laufende Aufgaben abgebrochen. Während eines Dienstausfalls verpasste Ausführungen werden nicht nachgeholt. Prüfen Sie Vorlagen, die eine Bestätigung erfordern, manuell vor dem Start.

`23:00–05:00`

Wenn Sie den Browser schließen, laufen Aufgaben weiter, solange der Hintergrunddienst aktiv ist. Öffnen Sie die Oberfläche erneut, um den Fortschritt zu sehen. Wenn Sie den Dienst beenden, werden die Aufgaben unterbrochen.

Prüfen Sie nach einem Fehler oder Abbruch zuerst die ursprüngliche Aufgabe in der Aufgabenzentrale. Bei einem erneuten Versuch werden nur offene Einträge aus der ursprünglichen Auswahl bearbeitet. Lässt sich die Auswahl nicht bestätigen, kehren Sie zur ursprünglichen Seite zurück und wählen Sie die Einträge erneut aus. Bereits gesendete Anfragen können weiterhin Kosten verursachen.

## 16. MCP-Anbindung

![MCP-Anbindung](../screenshots/12-mcp.png)

Kopieren Sie nach dem Aktivieren den tatsächlich verwendeten Endpunkt und wählen Sie im Client Streamable HTTP. Stellen Sie die Verbindung nach dem Wechsel zwischen ausgewählten und allen Werkzeugen erneut her. Das Token schützt nur den MCP-Endpunkt. Die lokale Web API ist dadurch nicht geschützt. Erlauben Sie den Zugriff nur vertrauenswürdigen Clients.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Schriftarten in der Anwendung

Fügen Sie Schriftarten hinzu, die die benötigten Zeichen enthalten und weitergegeben werden dürfen. Sie können mehrere Dateien gleichzeitig auswählen. Ohne nutzbare Schriftart wird der Export angehalten. Prüfen Sie vor dem Löschen, welche Projekte die Schriftart verwenden.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Schriftartkonfiguration

Legen Sie für das aktuelle Projekt eine Standard-Ersatzschriftart fest. Für jede Schriftart können Sie auch das Original beibehalten oder einen anderen Ersatz angeben. Exportieren Sie nach Änderungen erneut und prüfen Sie im Spiel fehlende Zeichen, Buchstabenverbindungen, Zeilenumbrüche und das Layout von rechts nach links.

Prüfen Sie zuerst Personennamen, Begriffe und Stil. Übersetzen Sie dann Oberfläche und Dialoge in mehreren Durchgängen. Prüfen Sie Schriftarten, Variablen und Tags vor dem Export. Entpacken Sie das exportierte Spiel und testen Sie Menüs, Spielstände und Verzweigungen direkt im Spiel.

## 19. Nutzungsstatistik

Filtern Sie nach Zeitraum, Projekt, Anbieter und Modell. Klicken Sie auf eine Anfrage, um Details anzuzeigen. Preise werden pro Million Tokens angegeben. Ein leeres Feld steht für einen unbekannten Preis, null für kostenlose Nutzung. Preise können nach Zeitraum festgelegt werden. Die Neuberechnung früherer Kosten erfordert eine gesonderte Bestätigung.

### Anfrageprotokoll

Die Details der rund 500 jüngsten Anfragen können Originaltexte und Übersetzungen enthalten. Beim Leeren der Details werden Anfragen und Antworten aller Projekte gelöscht. Die zusammengefassten Nutzungsdaten bleiben erhalten.

`data/app.db`

> Nach einem Upgrade von v0.5.16 bleiben gespeicherte Details früherer Anfragen sichtbar. Sie fließen nicht in die Nutzungsstatistik ein. Prüfen Sie ältere Kosten anhand der Rechnungen des Anbieters.

## 20. Einstellungen

Die Anwendung übernimmt standardmäßig die Systemsprache. Die gewählte Sprache beeinflusst auch Prompts und neu generierte Analysen. Beim Wechsel der Oberflächensprache bleiben vorhandene Übersetzungen erhalten. Einstellungen werden automatisch gespeichert. Bei einem Fehler können Sie es erneut versuchen. Das Verschieben des Datenordners muss gesondert bestätigt werden.

Wählen Sie beim Anlegen eines Projekts eine von 41 Zielsprachen. Standardmäßig entspricht die Zielsprache der Sprache der Oberfläche. Sie können sie auch in den Einstellungen festlegen. Legen Sie für eine andere Zielsprache ein neues Projekt aus dem Originalspiel an.

## 21. Projektsprachen

Die Ausgangssprache kann automatisch erkannt oder manuell festgelegt werden. Korrekturen für einzelne Zeilen haben Vorrang vor Datei- und Szeneneinstellungen. Bei der Übersetzungsebene, in die geschrieben wird, wird zwischen Groß- und Kleinschreibung unterschieden. Die Migration füllt nur Lücken und erhält manuelle Zuordnungen. Nach dem Archivieren inaktiver Übersetzungsebenen können Sie die Wiederherstellung stapelweise in der Vorschau prüfen.

Prüfen Sie beim ersten Öffnen eines älteren Projekts die Zielsprache und die Ebene, in die geschrieben wird. Die Bestätigung der Sprache wandelt keine Übersetzungen um. Sehen Sie sich die betroffenen Einträge in der Vorschau an, bevor Sie entscheiden, ob Sie sie migrieren, archivieren oder wiederherstellen möchten.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Projektübersicht

Sehen Sie sich den Übersetzungsfortschritt und Vorschläge für die nächsten Schritte an. Über die Prüfung vor der Übersetzung gelangen Sie zur Prüfung der Namenszuordnungen oder der eingebetteten Texte. Den Einstiegsleitfaden können Sie jederzeit über das Hilfemenü erneut öffnen.

Prüfen Sie zuerst Personennamen, Begriffe und Stil. Übersetzen Sie dann Oberfläche und Dialoge in mehreren Durchgängen. Prüfen Sie Schriftarten, Variablen und Tags vor dem Export. Entpacken Sie das exportierte Spiel und testen Sie Menüs, Spielstände und Verzweigungen direkt im Spiel.

### Aufgabenzentrale

Aktualisieren Sie die Seite, um die Aufgaben erneut anzuzeigen. Ist eine Bestätigung erforderlich, öffnen Sie die betreffende Aufgabe und prüfen Sie den Sachverhalt, bevor Sie fortfahren.

Wenn Sie den Browser schließen, laufen Aufgaben weiter, solange der Hintergrunddienst aktiv ist. Öffnen Sie die Oberfläche erneut, um den Fortschritt zu sehen. Wenn Sie den Dienst beenden, werden die Aufgaben unterbrochen.

Prüfen Sie nach einem Fehler oder Abbruch zuerst die ursprüngliche Aufgabe in der Aufgabenzentrale. Bei einem erneuten Versuch werden nur offene Einträge aus der ursprünglichen Auswahl bearbeitet. Lässt sich die Auswahl nicht bestätigen, kehren Sie zur ursprünglichen Seite zurück und wählen Sie die Einträge erneut aus. Bereits gesendete Anfragen können weiterhin Kosten verursachen.
