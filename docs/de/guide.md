# Übersetzungswerkzeug für Ren'Py · Benutzerhandbuch

[README](README.md) · [Releases](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

Eine ZIP-Datei kann Ordner, eine weitere Spiel-ZIP oder eine APK mit RPA-Dateien enthalten. Separate RPA-Dateien können Sie zusammen mit dem Hauptpaket auswählen. Werden mehrere Spiele oder Plattformen erkannt, entpacken Sie die äußere ZIP und wählen Sie eine Ausgabe aus.

Originalpaket derselben Version für die Zielplattform (optional) · ZIP / APK / XAPK / APKS

**Export**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimentell)

Importieren Sie mit dem Übersetzungswerkzeug für Ren'Py einen Spielordner oder eine ZIP-Datei in ein lokales Projekt, prüfen Sie die Übersetzungen und exportieren Sie eine Kopie des Spiels zum Testen.

> Importieren Sie nur Spiele, denen Sie vertrauen und die Sie verarbeiten dürfen. Modellanfragen können Quelltext, Übersetzungen und Kontext enthalten und Kosten verursachen. Übersetzen Sie zunächst eine kleine Textmenge zur Probe.

**Erste Schritte**　Wählen Sie unter „Einstellungen“ die Oberflächensprache und testen Sie unter „Modellkonfiguration“ die Verbindung. Das Fragezeichen neben einem Seitentitel öffnet das zugehörige Kapitel. Die Abbildungen zeigen die Position der Bedienelemente. Die Beschriftungen in Ihrer Version können abweichen.

Modellkonfiguration → Neue Projekte → Namen und Figuren → Oberflächentexte → Dialoge → Schriftartkonfiguration → Spiel exportieren

**Weitere Sprachen**

[English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Modellkonfiguration

Startseite → Einstellungen → Modelle

![Modellkonfiguration](../screenshots/07-settings.png)

Wählen Sie einen Anbieter oder geben Sie einen eigenen kompatiblen Endpunkt an. Geben Sie den Schlüssel und die Modell-ID ein und prüfen Sie das Kontextfenster und die maximale Ausgabelänge. Testen Sie die Verbindung, speichern Sie die Konfiguration und aktivieren Sie sie.

Klicken Sie auf „Modellliste abrufen“, um die für das aktuelle Konto verfügbaren Modelle online zu lesen und der Auswahlliste hinzuzufügen. Dieser Vorgang liest nur den Modellkatalog und sendet keine zu übersetzenden Inhalte. Auf Plattformen mit vielen Modellen, etwa SiliconFlow oder OpenRouter, können Sie die Liste online abrufen und auswählen. Wählen Sie „Benutzerdefinierte OpenAI-kompatible Schnittstelle“, um Basis-URL und Modell-ID für besondere Gateways manuell einzutragen.

- **Kontextfenster** Die gesamte vom Modell-Dienst bereitgestellte Kontextkapazität (`1 K = 1,024 Tokens`, `1 M = 1,048,576 Tokens`). Bei lokalen Modellen tragen Sie die tatsächlich geladene Länge ein.
- **Maximale Ausgabelänge** Die höchste Anzahl an Ausgabe-Tokens pro Anfrage, einschließlich aller vom Anbieter als Ausgabe gezählten Schlussfolgerungs-Tokens. Der Wert begrenzt die Generierung und steuert die dynamische Stapelgröße.
- Schlussfolgerungs-Tokens zählen zur maximalen Ausgabelänge. Diese Einstellung gilt für alle Übersetzungs- und Prüffunktionen.

In den erweiterten Einstellungen können Sie Temperatur und Schlussfolgerungsmodus anpassen. Explizites Caching ist standardmäßig deaktiviert und nur für bestimmte Kombinationen aus Endpunkt und Modell verfügbar. Schreibvorgänge oder Speicherungen im Cache können Kosten verursachen.


Die aktive Konfiguration gilt für alle Projekte. SDK und Datenordner finden Sie unter „Pfade“ (Kapitel 2), die Anbindung von KI-Programmierassistenten unter „MCP-Anbindung“ (Kapitel 16) und die Nutzungsstatistik unter „Nutzungsstatistik“ (Kapitel 19).

> Prüfen Sie nach einem Anbieter- oder Modellwechsel die Modellgrenzen und Einheitspreise. Die Anwendung wandelt ältere im K gespeicherte Kontextfensterwerte in Tokens um. Ältere Versionen verwendeten `1000` für ein nicht angegebenes Ausgabelimit; nach dem Upgrade bleibt dieses Feld leer, damit Sie die tatsächliche Grenze Ihres Modells eintragen können. In der neuen Version können Sie `1000` ausdrücklich eingeben.

## 2. Pfade

![Pfade](../screenshots/11-paths.png)

### Ren'Py SDK

Beim Erstellen, Aktualisieren und Exportieren sucht die Anwendung ein SDK mit exakt passender Engine-Version und lädt es bei Bedarf herunter. Ist diese Version nicht verfügbar, verwendet sie die neueste Veröffentlichung derselben Hauptversion und vermerkt dies im Aufgabenprotokoll. Jedes SDK wird unter `tools/` im Datenordner installiert.

### Datenordner

Hier werden alle Projekte, Einstellungen, Protokolle, Exporte und anderen Daten gespeichert. Warten Sie vor einer Migration, bis laufende Aufgaben abgeschlossen sind, sichern Sie eine separate vollständige Kopie und wählen Sie ein leeres Verzeichnis. Beenden Sie während der Migration nicht den Dienst. Wenn Sie den externen Speicherort der Sicherung des Originalspiels ändern, werden vorhandene Sicherungen nicht verschoben.

Exportieren Sie vor dem Upgrade ein Projektpaket, beenden Sie den Hintergrunddienst und kopieren Sie den gesamten Datenordner. Bewahren Sie eine separate Sicherung der Spieldateien außerhalb des Datenordners auf. Für einen Rückweg öffnen Sie die Kopie von vor dem Upgrade mit der älteren Version und halten Übersetzungen aus der neueren Version getrennt auf.

> Sichern Sie alle Daten außerhalb beider Ordner und planen Sie Platz für eine vollständige Kopie ein. Die Anwendung kopiert und prüft die Dateien vor dem Wechsel und entfernt anschließend nur identische Originale. Ein reines Programmupdate erfordert keine Migration.

## 3. Projektverwaltung

![Projektverwaltung](../screenshots/01-projects.png)

Speichern Sie vor einer Reparatur oder Aktualisierung Ihre Änderungen und schließen Sie die Tabs des Projekts in allen Fenstern.

Auf der Startseite verwalten Sie Projekte, richten Modelle ein und sehen die Nutzung und die Anwendungsprotokolle ein. Unter „Projekte“ auf der Startseite können Sie mehrere Projekte gleichzeitig öffnen und in voneinander unabhängigen Tabs bearbeiten.

Um zwei Projekte nebeneinander zu sehen, ziehen Sie einen Projekt-Tab aus dem Fenster oder drücken Sie `Ctrl+Shift+M`. Mit `Ctrl+Shift+Alt+M` holen Sie den aktiven Tab ins Hauptfenster zurück. Falls sich das neue Fenster nicht öffnen lässt, bleibt der ursprüngliche Tab geöffnet. Beim Ziehen folgt der Tab dem Mauszeiger.

Projekte verwenden standardmäßig das globale Modell. Unter „Übersetzungsmodus“ im Projekt können Sie eine andere Konfiguration wählen. Wenn Sie diese löschen, wählen Sie vor weiteren Anfragen eine neue aus.

Ziehen Sie einen Projekt-Tab auf die Tableiste eines anderen Fensters, um ihn dorthin zu verschieben. Ein Zusatzfenster schließt sich automatisch, wenn Sie den letzten Tab verschieben oder schließen. Lokale Entwürfe werden automatisch gesichert. Erst mit „Speichern“ übernehmen Sie Änderungen ins Projekt. Über „Entwurf · Exportieren“ in der Projektbibliothek erhalten Sie auch Entwürfe, die Sie beim Löschen eines Projekts behalten haben. Bei LAN-Zugriff bleiben Entwürfe nur in der aktuellen Browsersitzung.

Das Projektpaket sichert die Übersetzungsarbeit. Die Sicherung des Originalspiels dient der Reparatur oder als Grundlage für ein neues Projekt. Das exportierte Spiel dient zum Testen. Diese drei dienen unterschiedlichen Zwecken und können einander nicht ersetzen.

### Neue Projekte

![Neue Projekte](../screenshots/08-new-project.png)

Wählen Sie beim Anlegen eines Projekts eine von 41 Zielsprachen. Standardmäßig folgt die Zielsprache der Oberflächensprache. Sie können einen anderen Standard in den Einstellungen festlegen. Um in eine andere Sprache zu übersetzen, erstellen Sie ein neues Projekt aus dem Originalspiel.

Wählen Sie das Originalspielverzeichnis mit dem Unterordner `game/`, eine ZIP-Datei oder eine Sicherung des Originalspiels. Bestehende Projektpakete können Sie aus der Projektverwaltung importieren. Beim Erstellen entpackt die Anwendung `.rpa`-Archive nach Bedarf, führt unrpyc für `.rpyc`-Dateien ohne Quellcode aus und erzeugt mit dem Ren'Py-SDK Übersetzungsvorlagen, die nach SQLite importiert werden. Die Windows-Veröffentlichung enthält die Dekompilierkomponenten.

Wird beim Erstellen oder Aktualisieren eines Projekts im Hintergrund eine vorhandene Übersetzung erkannt, erscheint erneut ein Bestätigungsdialog.

Beim Erstellen und Aktualisieren erkennt die App gängige Sprachkürzel und alternative Namen für alle 41 Zielsprachen. So stehen `chinese` und `schinese` für vereinfachtes Chinesisch. Bei einer eindeutig zugeordneten Zielübersetzung bietet „Vorhandene Übersetzungen gefunden“ die Optionen **Vorhandene Übersetzungen importieren**, **Übersetzung löschen und neu übersetzen** und **Abbrechen**.

Bei mehreren Übersetzungen prüfen Sie die Vorschau, markieren die gewünschten Einträge und klicken auf **Ausgewählte Übersetzungen importieren**. Bei regionalen Varianten oder unbekannten Kennungen müssen Sie die Zuordnung zur aktuellen Zielsprache bestätigen. Gibt es keine eindeutige Übereinstimmung, wählen Sie **Import überspringen**. Fehlen Kommentare mit dem Originaltext, stellt die App passende Dialogübersetzungen anhand der Spielvorlagen wieder her.

Löschen ist nur bei eindeutiger Ordnerzuordnung möglich. Nur die Zielübersetzung in der Spielkopie wird entfernt, die Vorlagen werden neu erstellt. Originalspiel, andere Sprachfassungen und manuelle Übersetzungen im Projekt bleiben erhalten. Es werden keine kostenpflichtigen Anfragen automatisch gesendet.

Die Korrektur der erkannten Ausgangssprache ändert das Übersetzungsziel nicht. Versionsaktualisierung, Reparatur und importierte Projektpakete behalten das ursprüngliche Ziel. Importe zwischen Projekten setzen exakt dieselbe Zielsprache voraus; vereinfachtes und traditionelles Chinesisch können nicht direkt ineinander importiert werden. Wenn ein älteres Projekt eine nicht erkannte Übersetzungsebene enthält, erstellen Sie zuerst eine Sicherung und prüfen Sie dann die Sprache bestehender Übersetzungen im Panel „Projektsprachen“. Eine Bestätigung wandelt keine Übersetzungen um.

### Spielsicherungen

Die „Spielsicherung“ speichert die Originalspieldateien vor der Verarbeitung. „Projektpaket exportieren“ speichert das Übersetzungsprojekt; eine Spielsicherung wird nicht mit dem Projektpaket exportiert.

Beim Erstellen und Aktualisieren können Sie Sicherungen einzeln aktivieren oder deaktivieren. Sicherungen sind unkomprimierte ZIP-Dateien und benötigen etwa so viel Platz wie das Spiel; für den Upload einer ZIP-Datei zusätzlich temporären Entpackplatz.

Der Standardort ist `backups/originals` im Datenordner und kann auf ein externes Verzeichnis geändert werden. Beim Ändern des Speicherorts werden vorhandene externe Sicherungen nicht verschoben.

Identische Archive werden nur einmal gespeichert. Wenn Erstellung oder Aktualisierung nicht abgeschlossen wurden, finden Sie fertige Sicherungen unter „Nicht verknüpft“.

- Für ältere Projekte können Sie über „Sicherung für Projekt ergänzen“ eine Sicherung derselben Version bereitstellen.
- „Projekt reparieren“ wählt bevorzugt die verknüpfte Sicherung und prüft vor der Verwendung SHA-256. Bei einem Prüfungsfehler können Sie das Originalspiel erneut bereitstellen. Beim Prüfen und Entpacken der Sicherung sehen Sie die verarbeitete und die gesamte Datenmenge.
- Enthält die Quelle symbolische Links oder Verzeichnisverbindungen, sichern Sie das Original selbst und deaktivieren Sie die Sicherung für diesen Vorgang.
- Standardmäßig bleiben zwei frühere Versionen erhalten; ältere Sicherungen werden als löschbar markiert. Das Löschen einer Spielsicherung entfernt keine Übersetzungen.

### Projektverwaltung

Wenn Sie zur Startseite zurückkehren oder einen Projekt-Tab schließen, laufen die Hintergrundaufgaben weiter. Bevor Sie ein Projekt aktualisieren, umbenennen oder löschen, speichern Sie Ihre Änderungen und schließen Sie den zugehörigen Tab.

| Aktion | Wirkung |
| --- | --- |
| Öffnen | Öffnet das Projekt in einem eigenen Tab oder wechselt zum bereits geöffneten Tab |
| Umbenennen | Ändert den Projektnamen; die Zielsprache bleibt erhalten. |
| Version aktualisieren | Aktualisiert das Projekt auf eine neue Spielversion (Kapitel 12). |
| Projekt reparieren | Aktualisiert ein älteres Projekt anhand des Originalspiels und behält die Übersetzungsdaten. |
| Exportieren | Erstellt ein Projektpaket für Sicherung oder Import auf einem anderen Rechner. |
| Löschen | Löscht die Projektdaten; das Originalspiel bleibt erhalten. |

## 4. Namen und Figuren

![Namen und Figuren](../screenshots/02-names.png)

Die Namensübersetzung und die Figurenanalyse berücksichtigen Projektbegriffe aus Dialogen und UI-Texten. Nur die integrierte Referenz für UI-Texte bleibt außen vor.

Legen Sie zuerst die übersetzten Namen der Hauptfiguren fest. Stapelaktionen füllen nur fehlende Einträge; bereits ausgefüllte Übersetzungen, die Einstellung „Originalnamen beibehalten“ und bestehende Profile bleiben erhalten.

- **Figuren stapelweise verarbeiten** Wählen Sie die zu verarbeitenden Figuren und klicken Sie oben auf „Ausgewählte übersetzen (Anzahl)“. Wählen Sie Übersetzung und Analyse, nur Namensübersetzung oder nur Analyse. Das Kontrollkästchen in der Tabellenkopfzeile betrifft nur diese Seite; das Menü daneben kann „Alle Filterergebnisse“ auswählen. Figuren ohne Anzeigename nehmen nicht an der Auswahl teil. Die Auswahl bleibt beim Blättern erhalten, beim Ändern von Suche oder Filter wird sie zurückgesetzt. „Auswahl aufheben“ oder Esc stellt das vollständige Menü wieder her. Stapelvorgänge ergänzen nur fehlende Einträge.
- **Übersetzungen löschen** Löscht die übersetzten Namen der ausgewählten Figuren, auch manuell eingetragene Namen. Originalname-Einstellung, Analyse und bestehende Dialogübersetzungen bleiben erhalten.
- **Analyse löschen** Löscht nur die Analyseprofile der ausgewählten Figuren; Übersetzungen und Dialoge bleiben erhalten.

Wählen Sie vor dem Löschen alle Mitglieder jeder Gruppe gleichnamiger Figuren aus.

**Mögliche Anmerkung**　Filtern Sie gespeicherte Namen nach Erklärungen zu Variablen. Markierte neue Namen werden weder gespeichert noch automatisch erneut übersetzt.

**Übersetzungsprüfung**　Unter „Namen und Figuren“, „UI-Texte“ und „Dialoge“ werden nur übersetzte Einträge geprüft. Die „Übersicht“ zeigt die Anzahl der zu prüfenden Einträge. Bearbeiten und speichern Sie die Übersetzung oder ignorieren Sie Warnungen und Hinweise. Fehler lassen sich nicht ignorieren. Bei Änderungen am Original oder an der Übersetzung wird erneut geprüft. Wählen Sie die Einträge aus und bestätigen Sie „Erneut mit KI übersetzen“. Dabei entsteht nur ein Entwurf. Dafür können Kosten anfallen. Vor dem Export erfolgt eine abschließende Sicherheitsprüfung.

### Originalnamen beibehalten

Behalten Sie bereits ausgefüllte Übersetzungen. Bereits verknüpfte Dialoge und UI-Texte folgen dem Schalter. In älteren Projekten können Sie die Verknüpfungen in der „Namenszuordnungen prüfen“ bestätigen.

Neu übersetzte Dialoge und UI-Texte werden mit eindeutig erkannten Figurennamen verknüpft. Wenn Sie eine Übersetzung ändern oder den Schalter umschalten, ändern sich auch bereits verknüpfte Texte. Ein manuell eingetragener Spitzname kann für eine bestimmte Fundstelle separat erhalten bleiben. Exportieren Sie das Spiel erneut, damit die Änderungen dort sichtbar werden.

Übersetzung gleich Originalname → Umstellung auf „Originalnamen beihalten“ in der Altversion

Filtern Sie und wählen Sie nur die Figuren aus, die umgestellt werden sollen, und nehmen Sie manuell eingetragene gleiche Werte, die bleiben sollen, aus der Auswahl. Nach der Bestätigung werden diese gleichen Werte gelöscht, der Originalname-Schalter aktiviert und bestehende Übersetzungen im gesamten Projekt gemäß Vorschau verknüpft.

### Namenszuordnungen prüfen

Die App filtert standardmäßig kleingeschriebene Wörter wie `you` und `woman` heraus, bevor sie nach gleichnamigen Figuren sucht. Bei Schriften ohne Groß- und Kleinschreibung berücksichtigt sie Anredeformen und Wortgrenzen der jeweiligen Sprache.

Eine allgemeine Bezeichnung, die nur in der Übersetzung vorkommt, löst standardmäßig keine Zeilenprüfung aus. Pronomen am Satzanfang erkennt die App auch am nachfolgenden Text. Ist die Bezeichnung der Name einer Figur, markieren Sie sie als Eigennamen.

Einige Beschreibungen, Berufe und Medienbezeichnungen, die nur in der Übersetzung vorkommen, werden nach Figur gruppiert. Prüfen Sie die Beispiele und bestätigen Sie den Automatikmodus für die Einzelprüfung. Offene Zeilen lassen sich nach Figur filtern. Bei einem eindeutigen Übersetzungsmuster kann die App auch für gewöhnliche Wörter oder abweichende Großschreibung des Artikels eine Zuordnung vorschlagen. Prüfen Sie diese vor der Bestätigung. Bekannte Namen, die nur in der Übersetzung vorkommen, sind zur Prüfung orange markiert.

Bei der Suche nach möglichen neuen Namen filtert die App häufige Funktionswörter, Rufe in Großbuchstaben und allgemeine Bezeichnungen heraus. Im Deutschen und bei Schriften ohne Groß- und Kleinschreibung zieht sie die Großschreibung nicht als Hinweis auf Namen heran. Unter „Figuren und Anreden“ unterscheidet sie je nach Ausgangssprache Berufsbezeichnungen von anderen Anreden und allgemeinen Bezeichnungen. Pronomen und Gruppenbezeichnungen zählen nicht als Berufe.

Vergleichen Sie Original und Übersetzung und bestätigen, verknüpfen oder ignorieren Sie die Zuordnung. Bei einer manuellen Verknüpfung wählen Sie die Figur und den tatsächlich vorkommenden Namen. Bei mehrfach vorkommenden Fragmenten geben Sie die genaue Stelle an. Beim Speichern werden alle Zuordnungen der Zeile ersetzt. Gewöhnliche Wörter oder unveränderte Spitznamen können Sie über „Diese Zeile ignorieren“ ausnehmen. Wenn mehrere Figuren dieselbe Namensvariable verwenden, legen Sie unter „Figuren und Anreden“ fest, wessen übersetzter Name im Text verwendet wird.

1. Wählen Sie in **Direkt verknüpfbar** links einen Satz und vergleichen Sie rechts Original, aktuelle Übersetzung und Wirkung der Verknüpfung. Nach dem Bestätigen wird automatisch zum nächsten Eintrag gesprungen.
2. Prüfen Sie in **Entscheidung erforderlich** Grund und Kontext. Wenn der Name tatsächlich zu einer Figur gehört, klicken Sie auf **Manuell verknüpfen**, wählen Sie die Figur und tragen Sie den im Satz tatsächlich vorkommenden Namen ein. Nur wenn derselbe Fragment mehrfach vorkommt, wählen Sie die Fundstelle. Das Speichern ersetzt alle Verknüpfungen dieses Satzes. Gewöhnliche Wörter oder nicht verknüpfte Spitznamen können Sie über **Diese Zeile ignorieren** ausnehmen.
3. **Vorschlag ignorieren** sammelt Einträge, die die KI mit hoher Sicherheit als gewöhnliche Wörter, Pronomen oder Auslassungen einstuft. Nach dem Auswählen klicken Sie auf **Auswahl ignorieren**. **Konflikt** sammelt möglicherweise falsch übersetzte oder ungültige Verknüpfungen; prüfen Sie sie vor einer Entscheidung.
4. **Weitere Hinweise** enthält Texte ohne Treffer für bekannte Figuren. **Bearbeitet** zeigt verknüpfte und ignorierte Sätze. Eine Aufhebung stellt die gespeicherte Übersetzung wieder her.

Wählen Sie in **Bearbeitet** seitenübergreifend aus und klicken Sie auf **Auswahl rückgängig machen**. Dadurch werden Verknüpfungen aufgehoben und gespeicherte Übersetzungen wiederhergestellt; der Name in der Figurenliste bleibt unverändert.

Filtern Sie in **Bearbeitet** nach **Ignoriert**, wählen Sie Sätze und klicken Sie auf **Ignorierung rückgängig machen**. Wenn die ursprüngliche Zuordnung weiterhin gültig und der Text unverändert ist, wird sie wiederhergestellt. Fehlt eine Zuordnung, ist sie veraltet oder wurde der Text geändert, bleibt der aktuelle Text erhalten und wird neu abgeglichen.

Die Auswahl über die Kontrollkästchen am Zeilenanfang bleibt beim Seitenwechsel erhalten. Das Kontrollkästchen im Tabellenkopf gilt nur für die aktuelle Seite. „Alle Filterergebnisse auswählen“ erfasst alle Seiten. Prüfen Sie vor dem Start die Anzahl der Einträge, den Umgang mit bereits vorhandenen Ergebnissen und die Optionen. Namensprüfungen können nur Vorschläge erzeugen oder passende Ergebnisse automatisch übernehmen. Beim Rückgängigmachen eines Stapels bleiben spätere Änderungen erhalten.

- Nur Vorschläge erzeugen
- Ausgewogen (empfohlen) · Hochsichere Ergebnisse werden automatisch übernommen; die übrigen bleiben Vorschläge oder warten auf eine manuelle Entscheidung.
- Automatisch übernehmen · Innerhalb sicherer Grenzen werden Ergebnisse möglichst automatisch übernommen; ein rückgängig zu machender Stapel bleibt erhalten.

Nach einem Fehler oder Abbruch prüfen Sie zuerst die ursprüngliche Aufgabe in der Aufgabenzentrale. Bei einem erneuten Versuch werden nur offene Einträge aus dem ursprünglichen Umfang bearbeitet. Wenn Sie den Umfang nicht bestätigen können, wählen Sie auf der ursprünglichen Seite die noch benötigten Einträge erneut aus. Bereits gesendete Anfragen können weiterhin Kosten verursachen.

## 5. Oberflächentexte

![Oberflächentexte](../screenshots/03-strings.png)

Übersetzung starten → Alle unübersetzten Einträge / Aktuelle Filterergebnisse / Aktuelle Seite übersetzen

- **Mehrzeiliges Bearbeiten** Klicken Sie in der Tabelle auf eine Übersetzung, um das Bearbeitungsfenster mit dem Originaltext zu öffnen. Enter fügt einen Zeilenumbruch ein; speichern Sie über die Schaltfläche oder mit Strg/⌘+Enter. Bei einem Speicherfehler bleibt der Entwurf erhalten; beim Abbrechen wird er verworfen.
- **Mehrfachauswahl übersetzen und löschen** Die Auswahl am Zeilenanfang bleibt seitenübergreifend erhalten. Das Kontrollkästchen in der Tabellenkopfzeile betrifft nur diese Seite; „Alle Filterergebnisse“ daneben deckt alle Seiten ab. Mit „Ausgewählte übersetzen“ und Bestätigung werden nur unübersetzte Einträge der Auswahl ergänzt; bestehende Übersetzungen bleiben erhalten. Für eine erneute Übersetzung prüfen Sie zuerst den Umfang und löschen Sie anschließend die ausgewählten Übersetzungen.
- **Übersetzungen suchen und ersetzen** Ersetzt Übersetzungen in allen Seiten des aktuellen Filters wörtlich und unter Beachtung der Groß- und Kleinschreibung. Prüfen Sie Trefferzahl, Anzahl der Vorkommen und die Vorschau der ersten 30 Einträge mit Kontext, bevor Sie anwenden. Der Originaltext bleibt unverändert. Wenn sich nach der Vorschau betroffene Übersetzungen geändert haben, erstellen Sie die Vorschau neu. Die Suche berücksichtigt Variablen und Tags; prüfen Sie die Vorschau.
- In jeder Zeile können Sie mit **KI übersetzen** den Eintrag neu übersetzen; mit **Kontext** sehen Sie die Position im Quellcode.

### Eingebettete Texte

Beim Erstellen eines Projekts zeigt die Aufgabe den Fortschritt der Suche nach eingebetteten Texten und der Namenszuordnung an. Beide Schritte laufen lokal ohne Modellaufruf und sind vor Abschluss der Aufgabe fertig. Nach einem Versionsupdate durchsucht die Anwendung im Hintergrund eingebettete Texte mit lokalen Regeln, ohne ein Modell aufzurufen. Prüfen Sie den Fortschritt auf der Übersicht oder öffnen Sie **Eingebettete Texte** über die UI-Texte. Bei älteren Projekten und nach manuellen Änderungen am Quellcode können Sie erneut scannen.

Nach einem erneuten Scan eines älteren Projekts können Sie feste Texte prüfen, die über mehrere Skripte an die Benutzeroberfläche gelangen, etwa SMS-Texte, Antwortoptionen und Listenüberschriften. Übernehmen Sie nur Texte, die tatsächlich angezeigt werden. Diese festen Argumente werden ausschließlich in die Übersetzungstabelle eingetragen. Lassen Sie Sprungziele, Ressourcennamen und Werte für die Spiellogik unverändert. Text in Bildern wird nicht erfasst.

1. Wählen Sie links einen Text aus. Rechts erscheinen Begründung, Quellcodekontext und Übernahmemethode. Filtern Sie nach Text, Datei und Typ.
2. Unter **Für Extraktion vorgeschlagen** können Sie gefilterte Einträge seitenübergreifend hinzufügen. Bei **Entscheidung erforderlich** entscheiden Sie manuell oder fordern Sie nach Bedarf eine KI-Erstprüfung an. Nur für Ressourcen oder Spiellogik vorgesehene und als zu überspringen markierte Texte erscheinen unter **Überspringen vorgeschlagen**. Unter **Risiko festgestellt** kann derselbe Text sowohl auf dem Bildschirm als auch in der Spiellogik verwendet werden; prüfen Sie den Quellcode. Markierte Einträge können seitenübergreifend übersprungen oder zu den ausstehenden Änderungen hinzugefügt werden; beim Hinzufügen riskanter Einträge erscheint eine zusätzliche Warnung.
3. **Zu ausstehenden Änderungen hinzufügen** und **Überspringen** werden automatisch gespeichert. Öffnen Sie **Ausstehende Änderungen**, um die Liste zu prüfen oder Kandidaten zu entfernen. **Extraktion anwenden** verarbeitet alle ausstehenden Einträge unabhängig vom aktuellen Filter. Nach erfolgreichem Abschluss erscheinen neue Einträge auf der Seite UI-Texte.
4. Unter **Verarbeitet** filtern Sie nach extrahiertem oder übersprungenem Stand, wählen Sie Einträge aus und klicken Sie auf **Auswahl rückgängig machen**. Mischungen von Kategorien und Seiten sind möglich. Eine aufgehobene Extraktion erzeugt die Übersetzungstabelle neu; vorhandene UI-Texte und Übersetzungen bleiben erhalten. Dieselben Texte an anderer Stelle können weiterhin wirksam sein.

Der Tabellenabgleich lässt die Skripte unverändert. Übersetzungsmarkierungen und Vorlagen für dynamische Texte werden nur in der Exportkopie in den Quellcode geschrieben. Eine KI-Prüfung sendet Kandidaten und zugehörigen Quellcode erst nach Ihrer Bestätigung des Umfangs.

## 6. Dialoge

![Dialoge](../screenshots/04-dialogue.png)

Wählen Sie unter „Übersetzung starten“ die aktuelle Seite, die Filterergebnisse, alle unübersetzten Einträge oder die Dialoge einer bestimmten Figur. Mit der Auswahl und „Ausgewählte übersetzen“ werden nur unübersetzte Einträge der Auswahl ergänzt. Klicken Sie auf eine Übersetzung, um sie manuell zu bearbeiten, und speichern Sie mit Strg/⌘+Enter.

Namen und Figurenanalysen können schrittweise ergänzt werden; die Übersetzung muss nicht auf alle Figuren warten. Legen Sie zuerst die übersetzten Namen der Hauptfiguren fest, damit sie einheitlich bleiben.

### Übersetzungsmodus

- **Tief · vollständig** Figurenprofile + Begriffsextraktion + Stilleitfaden + Kontext (Qualität zuerst)
- **Leicht** Glossar + Namensliste + nur Übersetzungsvorschläge
- **Nur Stapel** Verarbeitet nur den aktuellen Stapel, ohne zusätzliche Referenzen.

### Stilleitfaden

Öffnen Sie im Menü „Mehr“ den Stilleitfaden, schreiben Sie die Anforderungen selbst oder lassen Sie sie die KI aus einer Stichprobe von Dialogen erzeugen. Nach dem Speichern aktivieren Sie den Stilleitfaden unter „Feineinstellungen“, damit er mit Anfragen gesendet wird.

### Feineinstellungen

- **Referenzzeilen** können von 0 bis 200 eingestellt werden. Bei 0 werden keine Referenzzeilen angehängt. Für eine Einzelzeile werden bis zu der gewählten Anzahl Zeilen davor und danach verwendet; für einen Stapel nur die Zeilen vor dem ersten Eintrag. Bei zu wenig Platz wird die Anzahl reduziert. Diese Zeilen dienen nur als Referenz.
- **Sätze pro Stapel** werden automatisch nach Kontextfenster, maximaler Ausgabelänge und tatsächlicher Textlänge angepasst.

- **Kontext** Zeigt das Skript-Label und die Umgebung der Zeile, um den Ton besser einschätzen zu können.

Wählen Sie „Nach diesem Stapel stoppen“, um auf bereits gesendete Anfragen zu warten, ihre Ergebnisse zu speichern und keine neuen Stapel oder Wiederholungen zu starten. „Jetzt abbrechen“ trennt laufende Anfragen, auch während auf das Ende des Stapels gewartet wird. Gespeicherte Ergebnisse bleiben erhalten; der Anbieter kann bereits gesendete Anfragen dennoch abrechnen.

Nach einem Fehler oder Abbruch prüfen Sie zuerst die ursprüngliche Aufgabe in der Aufgabenzentrale. Bei einem erneuten Versuch werden nur offene Einträge aus dem ursprünglichen Umfang bearbeitet. Wenn Sie den Umfang nicht bestätigen können, wählen Sie auf der ursprünglichen Seite die noch benötigten Einträge erneut aus. Bereits gesendete Anfragen können weiterhin Kosten verursachen.

Bricht bei der Stapelübersetzung von Dialogen oder UI-Texten der Antwortstream ab, wird die Anfrage automatisch wiederholt. Insgesamt sind bis zu 3 Versuche pro Anfrage möglich, die mehrfach Kosten verursachen können. Eine Zeitüberschreitung vor der ersten Antwort oder zwischen Ausgaben stoppt die Aufgabe weiterhin.

## 7. Glossar

![Glossar](../screenshots/05-glossary.png)

Wenn das Glossar aktiviert ist, können passende Begriffe bei späteren Übersetzungen als Referenz dienen. Das Ändern eines Begriffs überschreibt keine vorhandenen Übersetzungen.

- **Hinzufügen**　Originaltext (Pflichtfeld) · Übersetzung · Textquelle (Dialoge / UI-Texte / Nicht angegeben)
- **Erfassungsart**　AI / Manuell / Importieren / Namensprüfung
- **Suchen** Suchen Sie ungefähre Treffer im Originaltext oder in der Übersetzung. Klicken Sie auf die Spaltenüberschrift „Originaltext“, „Übersetzung“, „Erfassungsart“ oder „Erstellt“, um zu sortieren.
- **Übersetzung anklicken und bearbeiten** Klicken Sie auf einen von der KI falsch übersetzten Begriff und korrigieren Sie ihn direkt. Die Änderung gilt für alle späteren Übersetzungen.
- **Löschen** Fordert vor dem Entfernen des Begriffs eine Bestätigung an.

Die Auswahl am Zeilenanfang bleibt seitenübergreifend erhalten. Das Kontrollkästchen in der Tabellenkopfzeile betrifft nur diese Seite; „Alle Filterergebnisse“ daneben deckt alle Seiten ab.

- **Ausgewählte Übersetzungen löschen**　Nur die ausgewählten Übersetzungen werden gelöscht. Originaltext, Textquelle und Erfassungsart bleiben erhalten.
- **Ausgewählte Einträge löschen** Löscht die ausgewählten Einträge und ihre Übersetzungen dauerhaft. Dieser Vorgang kann nicht rückgängig gemacht werden.

## 8. Übersetzungen exportieren und importieren

Die Werkzeugleisten der Seiten Dialogübersetzung, UI-Übersetzung, Namensübersetzung und Glossar enthalten die Schaltflächen **Exportieren** und **Importieren**. Die Seiten Dialoge, UI-Texte und Namen haben zusätzlich **Aus anderem Projekt importieren** (siehe unten).

**Exportieren**: Wählen Sie die zu exportierenden Inhalte (beliebige Kombination der vier Kategorien; die Kategorie der aktuellen Seite ist vorausgewählt), das Format und die Spalten. Die Datei wird unter `exports/<Projektname>/` gespeichert. Im Dialog können Sie die Datei herunterladen oder den Zielordner öffnen:

- **Excel (.xlsx)** Ein Tabellenblatt pro Kategorie, fetter Kopfzeile und fixierter erster Zeile
- **Word (.docx)** Ein Abschnitt und eine Tabelle pro Kategorie
- **Übersetzungs-Word (.docx)** Nur Originaltext, ein Eintrag pro Zeile und nichts weiter; geben Sie das Dokument zum Übersetzen weiter und importieren Sie es anschließend
- **Text (.txt)** Klartext in Abschnitten, den Sie direkt in Windows-Notepad öffnen können
- **JSON (.json)** Strukturierte Daten zur Weiterverarbeitung oder zum erneuten Import

Auf den Seiten Dialoge und UI-Texte können Sie „Nur aktuelle Filterergebnisse“ wählen und Einträge entsprechend Filter, Figur und Suchbegriffen exportieren.

**Importieren**: Wählen Sie eine Datei, um Übersetzungen direkt zurückzuschreiben; die Anzahl je Kategorie und nicht zugeordnete Einträge werden angezeigt:

- **JSON** (das von dieser Anwendung exportierte Format) Einträge werden unabhängig von der Reihenfolge anhand des Originaltexts zugeordnet. Alle Einträge mit demselben Originaltext werden aktualisiert; fehlende Glossarbegriffe werden angelegt.
- **Übersetzungs-Word** Der Übersetzende ersetzt jede Originalzeile durch ihre Übersetzung. Beim Import werden die Zeilen in der Reihenfolge den Datenbankeinträgen zugeordnet. **Inhaltstyp und Umfang des Imports müssen exakt den Werten beim Export entspreichen**. Eine abweichende Zeilenzahl führt zu einem Fehler. Zeilen, die dem Originaltext gleichen, gelten als unübersetzt und werden übersprungen. ⚠️ Ein falscher Typ oder Umfang kann Übersetzungen den falschen Einträgen zuordnen. Prüfen Sie beides vor dem Import.

**Aus anderem Projekt importieren** (Seiten Dialoge, UI-Texte und Namen): Spiele derselben Reihe und Neuveröffentlichungen enthalten häufig lange gleiche Textpassagen. Verwenden Sie Übersetzungen aus einem anderen Projekt in drei Schritten: Quellprojekt und Inhaltstyp wählen → Gruppen in der Vorschau prüfen → Import bestätigen:

- **Direkt importierbar** Einträge, die im aktuellen Projekt noch nicht übersetzt sind; standardmäßig ausgewählt
- **Konflikt** Wenn sich die Übersetzungen unterscheiden, vergleichen Sie jeden Eintrag (Originaltext / aktuelle Übersetzung / Übersetzung des Quellprojekts) und wählen Sie „Quellversion verwenden“ oder „Aktuelle behalten“. Eine Auswahl kann auch gesamt angewendet werden.
- **Möglicher Übereinstimmung** Ähnliche Originalzeilen mit wesentlichen Änderungen über Variablen- oder Markierungsunterschiede hinaus werden mit einer Ähnlichkeit angezeigt und sind standardmäßig ausgeschlossen; sie **erfordern immer eine manuelle Bestätigung**.
- Einträge mit identischen Übersetzungen werden automatisch übersprungen. Der Import erfolgt in zwei Schritten. Ändern sich die Projektdaten nach der Vorschau, erstellen Sie die Vorschau vor der Bestätigung neu.

## 9. Verzweigungsdiagramm der Handlung

![Verzweigungsdiagramm der Handlung](../screenshots/09-story-graph.png)

> ⚠️ **Dieses experimentelle Feature wurde nicht vollständig getestet; die Ergebnisse können ungenau sein.** Das Handlungsdiagramm kombiniert statische Skriptanalyse mit KI-Zusammenfassungen. Bei komplexen Spielen kann die Anwendung dynamische Sprünge wie Ereignisbeutel oder prozedurale Navigation nur statisch rekonstruieren. **Das Diagramm kann Zweige auslassen, Szenen falsch zuordnen oder Enden falsch erkennen.** Verwenden Sie es als Übersetzungshilfe und prüfen Sie Handlungsdetails im Spiel.

Die Anwendung analysiert die Spielskripte ohne sie auszuführen und ordnet die Handlung nach Szenen. Jede Szene erscheint als Karte (von der KI erzeugter Titel, Szenenvorschaubild, vorhandene Figuren und farblich markierter Übersetzungsfortschritt: grün=vollständig / gelb=teilweise / grau=unübersetzt). Linien zwischen den Karten zeigen Sprünge in der Handlung.

- **Handlungsdiagramm erstellen** Die Anwendung analysiert Skripte, erzeugt KI-Zusammenfassungen für jede Szene und erstellt Vorschaubilder. Der erste Vorgang kann längere Zeit dauern. **Neu erstellen** führt die vollständige Analyse erneut aus. **Inkrementelle Aktualisierung** ergänzt nur neue Inhalte, ohne die KI erneut aufzurufen.
- **Stufenweise aufklappen** Klicken Sie rechts an einer Karte auf `+`, um die nächsten Zweige zu öffnen. **Suchen** sucht Titel, Zusammenfassungen oder Labels und klappt automatisch den kürzesten Pfad zum Treffer auf. Wählen Sie ein Ende unter **Zum Ende springen**, um es zu zentrieren und den Pfad zu öffnen.
- **Nach Datei filtern** grenzt die Ansicht ein. Mit **Unaufgelöste Sprünge** blenden Sie dynamische Verbindungen ein oder aus, die die statische Analyse nicht auflösen konnte.
- **Vorschaubild ändern** Jede Szene hat mehrere Frame-Kandidaten; Sie können auf der Karte manuell auswählen.

**Engine-Darstellung (experimentell)** Der Schalter oben auf der Seite gilt für das Handlungs- und das Beziehungsdiagramm; er wird an beiden Stellen wirksam.

> ⚠️ **Die Engine-Darstellung führt Spielcode aus.** Aktivieren Sie sie nur bei vertrauenswürdigen Spielen. Bei stark angepasster Initialisierung kann das Rendern fehlschlagen oder unvollständig sein. Fehler werden **ausdrücklich gemeldet** und nicht stillschweigend auf Pillow zurückgefallen. Wenn Sie den Schalter ausschalten, kehren die übrigen Funktionen zur Pillow-Zusammensetzung zurück.

## 10. Beziehungsdiagramm der Figuren

![Beziehungsdiagramm der Figuren](../screenshots/10-relations.png)

> ⚠️ **Dieses experimentelle Feature wurde nicht vollständig getestet; die Ergebnisse können ungenau sein.** Beziehungen werden von der KI aus Dialogen abgeleitet und **weichen möglicherweise von den tatsächlichen Beziehungen im Spiel ab** (ausgelassene, falsche oder einseitige Schlüsse). Die Darstellung dient nur als Referenz.

- **Beziehungsdiagramm von der KI erzeugen** Die KI liest die Dialoge, leitet Beziehungen ab und färbt sie nach der Legende. Filtern Sie nach **Fraktion** und blenden Sie Verbindungen für **gemeinsame Auftritte** ein oder aus.
- **Neu von der KI erzeugen** Ersetzt das vorherige automatische Ergebnis; **manuell hinzugefügte Beziehungen bleiben erhalten**.
- **Beziehung hinzufügen** Ergänzen Sie Beziehungen manuell. Ein Klick auf den Figurenporträt öffnet die Figurenkarte (Porträt, Anzahl der Dialogzeilen, Beziehungsliste); Porträts können manuell aus den Kandidaten ausgewählt werden.
- **Engine-Darstellung (experimentell)** Der Schalter gilt auch für das Handlungsdiagramm. Nach dem Aktivieren werden Porträts in der Engine-Sandbox gerendert. Verwenden Sie die Funktion nur bei vertrauenswürdigen Spielen und schalten Sie sie bei Fehlern ab.

## 11. Spiel exportieren

Erkennt das Programm den Standardnamen für eine leere Eingabe, zeigt es nur diesen Namen übersetzt an. Eigene Eingaben bleiben erhalten. Übersetze den Standardnamen und exportiere erneut. Bei alten Spielständen ohne Eingabevermerk kann ein identischer selbst eingegebener Name ebenfalls übersetzt erscheinen.

- **ZIP mit Originalstruktur**　Bei Erfolg wird die gleichnamige Datei ersetzt.
- **Pakete je Plattform**　Mindestens eine Plattform auswählen (PC / macOS / Android). Pakete bleiben je Durchlauf und Plattform erhalten.
- **Exportprüfung → Exportvorschau**　Automatische Korrekturen können Übersetzungen ändern und Modellkosten verursachen.

Beim Android-Export zählen Downloads zum Gesamtfortschritt. Über dem Balken steht die übertragene Datenmenge. Ist die Gesamtgröße unbekannt, wird nur die erfasste Datenmenge ohne Prozentangabe angezeigt. Beim Kopieren, Packen und Prüfen der APK-Ressourcen steht die bereits verarbeitete Datenmenge über demselben Balken. Beim Signieren und Prüfen der Signatur wird die verstrichene Zeit in Sekunden angezeigt.

Entpacke die Android-ZIP-Datei vollständig und installiere die APK gemäß README.txt. Wähle beim ersten Start den Ordner oder alle .rtdata-Dateien auf einmal aus. Die Installationsanleitung und die Hinweise zu den Teildateien in der App erscheinen in der Zielsprache des Projekts. Die Dateiauswahl des Systems verwendet die Gerätesprache.

![Spiel exportieren](../screenshots/06-export.png)

**Namenskonflikte korrigieren** · Ausgewählt → Erneut mit KI übersetzen → Bestätigen → Speichern

Erstellt nur einen Entwurf. Es können Kosten anfallen.

Korrigieren Sie jede fehlerhafte Variable oder jeden fehlerhaften Tag einzeln; andernfalls behält der Export für diese Einträge den Originaltext. Wenn eine Übersetzung mit einem gleichnamigen Glossarbegriff oder Personennamen kollidiert, hat die Übersetzung des Eintrags Vorrang.

Übersetzungsprüfung → Figurenname / UI-Texte / Dialoge → Übersetzung überarbeiten → Speichern

Original: `%dHP` · Fehler `HP` · Übersetzung überarbeiten `%d HP`

### Sprachumschaltung

- **Standard-Zielsprache** Startet das Spiel beim ersten Mal in der gewählten Sprache, ohne Schaltfläche hinzuzufügen.
- **Schwebendes Bedienelement** Zeigt oben links im Hauptmenü und in den Einstellungen verschiebbare Schaltflächen für Original- und Zielsprache, ohne die Spieloberfläche zu verändern; die gezogene Position wird gespeichert.
- **Eingebettete Schaltfläche** Fügt die Schaltfläche in die Spieleinstellungen ein. Wenn die Anwendung im Spiel keine passende Stelle findet, ist diese Option nicht verfügbar.
- Wenn das Spiel bereits eigene Schaltflächen für die Sprachumschaltung hat, sind Standard-Zielsprache und schwebendes Bedienelement nicht wählbar. Prüfen Sie, ob das alte Menü auf die neue Übersetzung umgeschaltet werden kann.

Bei Projekten aus einem macOS-Spiel können Sie **macOS-Anwendungshülle** aktivieren (standardmäßig aktiviert). Nach dem Entpacken ist das Ergebnis eine per Doppelklick startbare `.app`; ohne Hülle enthält das Paket wie die PC-Version nur das Spielprojekt.

### Export starten

1. Dialog- und UI-Übersetzungen einfügen
2. Figurennamen im `translate python`-Überschreibungsblock schreiben
3. Schriftzuordnungen gemäß „Schriftartkonfiguration“ für die Übersetzung hinzufügen
4. Eingang für die gewählte Sprachumschaltung hinzufügen

Beim Export werden Kompilierungsfehler geprüft. Die automatische Reparatur kann das Modell aufrufen, Übersetzungen umschreiben oder problematischen eingebetteten Text überspringen. Schlägt der Export weiterhin fehl, prüfen Sie das betroffene Skript anhand des Aufgabenprotokolls.

Beim Dekompilieren erzeugte `.rpy`-Dateien werden automatisch entfernt; das Exportpaket verwendet den ursprünglichen Skriptbytecode des Spiels. Die Engine kompiliert Übersetzungsdateien beim ersten Start selbst. Wenn ältere Projekte keine Sicherung des Originalbytecodes enthalten, verwendet das Paket den vom SDK neu kompilierten Bytecode; Exportseite und Aufgabenprotokoll weisen darauf hin.

**ZIP mit Originalstruktur**　Die fertige ZIP-Datei liegt unter `exports/<Projektname>/<Projektname>-translated.zip` und kann direkt entpackt und ausgeführt werden. „Exportordner öffnen“ führt Sie zum Speicherort.

Prüfen Sie zuerst die Beispieltexte und Warnungen über fehlende Zeichen der Zielsprache. Die Vorschau prüft nur einen Teil der Zeichen. Prüfen Sie nach dem Export im Spiel Zeilenumbrüche, Schrift von rechts nach links, Buchstabenverbindungen, abgeschnittene Menütexte und den Wechsel zur Originalsprache.

## 12. Spielversion aktualisieren und Projekt reparieren

### Spielversion aktualisieren

Speichern Sie Ihre Änderungen und schließen Sie den Tab des Projekts. Rufen Sie dann auf der Startseite „Projekte“ auf.

Wählen Sie in der Projektverwaltung „Version aktualisieren“ und geben Sie das Verzeichnis oder die ZIP-Datei des neuen Spiels an. Bestehende Übersetzungen, Figurennamen, Glossarbegriffe und der Stilleitfaden bleiben erhalten. Übersetzte Texte werden bei gleichem Originaltext automatisch übernommen; nur neue oder geänderte Texte müssen übersetzt werden. Vor dem Update wird automatisch eine Projektsicherung erstellt, damit Sie zurückkehren können. Prüfen Sie danach den „Aktualisierungsbericht“ in der Projektverwaltung.

Sie können eine Version desselben Spiels für eine andere Plattform verwenden. Prüfen Sie das Projektpaket vor der Weitergabe, da es entfernte Originaltexte und Übersetzungen enthält. Eine Übersetzung wird nur automatisch wiederhergestellt, wenn der Originaltext in derselben Skripteinheit und Sprachschicht wieder eindeutig zugeordnet werden kann.

Projektverwaltung → Aktualisierungsbericht

### Upgrade und Rückweg

Exportieren Sie vor dem Softwareupgrade ein Projektpaket, beenden Sie den Hintergrunddienst und kopieren Sie den gesamten Datenordner. Sichern Sie die Spieldateien separat. Für einen Rückweg öffnen Sie die Kopie von vor dem Upgrade mit der älteren Version und bewahren Sie Übersetzungen aus der neueren Version getrennt auf.

Die Installationssprache ist wählbar. Beim ersten Mal wird die Anzeigesprache von Windows verwendet; ohne passende Sprache erscheint Englisch. Updates übernehmen die letzte Auswahl, die Deinstallation verwendet die Installationssprache. Unter Windows bleiben Daten bei der Deinstallation standardmäßig erhalten. Im interaktiven Modus können Sie das Löschen der Anwendungsdaten im angezeigten Ordner einschließlich Projekten und lokalen Sicherungen bestätigen. Bei der unbeaufsichtigten Deinstallation bleiben Daten immer erhalten.

**Windows · v0.1.0–v0.5.16** Das Windows-Deinstallationsprogramm löscht den gesamten Installationsordner. Bewahren Sie Daten und Sicherungen außerhalb dieses Ordners auf.

Prüfen Sie nach dem Upgrade zuerst den tatsächlichen Pfad unter „Pfade → Datenordner“. Kontrollieren Sie anschließend die Übersetzungen, die Anzahl der Figuren und die Modellgrenzen. Wenn Figuren fehlen oder sich die Kennungen der Übersetzungsebenen nur durch Groß- und Kleinschreibung unterscheiden, sichern Sie den Stand vor und nach dem Upgrade und setzen Sie Stapeländerungen aus.

Beim ersten Öffnen eines älteren Projekts prüfen Sie die Zielsprache und die Ebene, in die geschrieben wird. Eine Bestätigung der Sprache wandelt keine Übersetzungen um. Sehen Sie sich die betroffenen Einträge in der Vorschau an, bevor Sie entscheiden, ob Sie sie migrieren, archivieren oder wiederherstellen möchten.

### Projekt reparieren

Die Datenbank wird beim Öffnen automatisch migriert; ein normales Softwareupdate erfordert keine Reparatur und das Originalspiel ist nicht erforderlich. Projekte aus Versionen vor v0.5.12 oder ohne Versionsvermerk können eine ältere Ressourcenstruktur verwenden; die Übersicht empfiehlt dafür einen Testexport. Wenn das Originalspiel fehlt, können Sie weiter übersetzen. Sichern Sie vor dem Testexport das Projekt als Paket. Ursprünglicher Bytecode und Archivstruktur, die nicht im alten Projekt gesichert wurden, lassen sich aus Übersetzungen nicht wiederherstellen. Wenn das exportierte Spiel nicht normal läuft, verwenden Sie bevorzugt die verknüpfte Sicherung oder finden Sie das Originalspiel derselben Version wieder.

„Projekt reparieren“ ist in der Projektverwaltung und unter den Projektaktionen in der Übersicht verfügbar. Wählen Sie das Originalspielverzeichnis oder die ZIP-Datei; die Spielversion muss nicht geändert werden. Verwenden Sie nicht ein mit diesem Tool exportiertes Spiel. Bestehende Übersetzungen, Figurennamen, Glossarbegriffe und der Stilleitfaden bleiben erhalten; Sie müssen weder ein neues Projekt anlegen noch alles neu übersetzen. Reparatur und Versionsupdate verwenden dieselben Sicherungs-, Übernahme- und Rücksetzmechanismen.

## 13. Prompt-Einstellungen

Die Oberflächensprache bestimmt, welcher Satz von Prompt-Vorlagen verwendet wird. Im Arbeitsbereich können Sie Vorlagen anderer Sprachen in der Vorschau anzeigen, in einen Entwurf kopieren, einzelne Vorlagen als JSON importieren oder exportieren und gespeicherte Fassungen pro Sprache vergleichen. Prüfen Sie vor dem Speichern die Sprache und den Geltungsbereich. Zielsprachregeln werden von allen Oberflächensprachen verwendet. Ein Sprachwechsel übersetzt oder löscht keine vorhandenen benutzerdefinierten Vorlagen automatisch.

`[[target_language]]` trägt die Zielsprache des Projekts ein; `[[target_language_rules]]` trägt die Regeln für die Zielsprache ein. Sprachregeln können Sie unter der Kategorie „Sprachregeln“ suchen, bearbeiten oder wiederherstellen. Das Wechseln der Sprache der Offline-Vorschau ändert nur die Beispieldaten und nicht das Projekt.

Wenn eine alte benutzerdefinierte Vorlage beim ersten Einsatz Zielvariablen fehlen lässt, stoppt das Programm und listet die fehlenden Stellen. Sie können die Vorlage bearbeiten, für das aktuelle Projekt eine Kopie der eingebauten Vorlage verwenden, die alte Vorlage bestätigen oder abbrechen. Bei einer Bestätigung bleibt der alte Text unverändert; fehlende Variablen werden nicht automatisch ergänzt. Starten Sie den Vorgang nach dem Speichern erneut. Änderungen an Inhalt oder Herkunft können eine neue Bestätigung erfordern.

Geplante Aufgaben senden bei unbestätigten Vorlagen keine Modellanfrage.

- **Fachvorlagen** können direkt bearbeiten werden. Stellen Sie feste Anweisungen und das Ausgabeformat vor Referenzen und Originaltext.
- **Protokollvorlagen** erfordern das Entsperren der erweiterten Bearbeitung. Behalten Sie Pflichtvariablen und feste Markierungen bei.
- **Schreibgeschützte Regeln** umfassen die Werkzeugdefinitionen für Stapelübersetzung und Detailprüfung, den Namensmarkierungsschutz und den Verbindungstest. Sie werden weder durch Import noch durch Wiederherstellen der Standardvorlage überschrieben.

Die Anfragevorschau zeigt Nachrichten und Werkzeuge anhand synthetischer Beispieldaten auf dem eigenen Rechner. Sie verwendet keine Spieltexte und sendet keine Modellanfragen. Eingabeumfang und gemeinsames Präfix werden anhand zweier Beispiele geschätzt. Tatsächliche Cache-Treffer und Kosten finden Sie in der Nutzungsstatistik und der Anbieterabrechnung.

Ein JSON-Export enthält den aktuellen Entwurf; beim Import werden Vorlagen-ID und Version geprüft. Import und Wiederherstellung aus dem Verlauf ersetzen zunächst nur den Entwurf; erst „Speichern“ übernimmt ihn. Für jede Vorlage werden lokal bis zu zehn frühere benutzerdefinierte Fassungen für die globale Ebene und das aktuelle Projekt aufbewahrt. Wenn ein anderes Fenster die Vorlage geändert hat oder Sie das Projekt wechseln, exportieren Sie den Entwurf vor dem Neuladen.

- **Global (alle Projekte)** Gilt für alle Projekte
- **Dieses Projekt** Gilt nur für das aktuelle Projekt und hat Vorrang vor globalen Einstellungen; Einträge ohne Projektüberschreibung verwenden weiterhin die globalen Werte

### Feste Markierungen

Änderungen am Protokoll können Parsing und Caching beeinflussen. Behalten Sie beim Speichern alle Pflichtvariablen und festen Markierungen bei.

- `[[x]]` **Direkt einfügen** Fügt den Wert von x unverändert ein. Ist er leer, bleibt die Stelle leer und der umgebende Text wird normal gesendet.
- `[[?x]]` Bezeichnet einen optionalen Absatz. Bei leerem Wert entfällt der gesamte Absatz einschließlich einer Leerzeile.
- `#` Kommentarzeilen werden vor dem Senden an die KI automatisch entfernt

Verwenden Sie im Template normale Zeilenumbrüche; Tags haben keine Auswirkung auf das Layout. Über eine Platzhalterschaltfläche unten können Sie das Tag an der Cursorposition einfügen. Das Entfernen eines Platzhalters lässt den zugehörigen Inhalt künftig weg; achten Sie auf die Validierungsmeldungen des Entwurfs.

## 14. Anwendungsprotokoll

Startseite → Einstellungen → Anwendungsprotokoll

Suchen Sie in „Anwendungsprotokoll“ innerhalb der Aufbewahrungsfrist und filtern Sie nach Stufe und Modul. Klicken Sie auf ein Ereignis in der Zeitleiste oder Liste, um Details anzuzeigen. Mit „Neueste Protokolle folgen“ werden sie automatisch aktualisiert.

Die Anwendung speichert Protokolle lokal nach Tagen und bewahrt sie standardmäßig 30 Tage auf. Die Frist können Sie in den Protolleinstellungen ändern.

Eine Verkürzung der Frist löscht abgelaufene Anwendungsprotokolle dauerhaft und kann nicht rückgängig gemacht werden.

In den „Protolleinstellungen“ sehen Sie das Protokollverzeichnis, exportieren Sie ein bereinigtes Diagnosepaket oder aktivieren Sie vorübergehend ausführliche Protokolle. Nach einem Dienstneustart werden ausführliche Protokolle automatisch deaktiviert. Der Schalter beeinflusst die Modellanfragen nicht.

Beide Zeitleisten unterstützen Zoomen mit dem Mausrad, Verschieben durch Ziehen und Scrollen mit gehaltener Umschalttaste. Wählen Sie mit den Pfeiltasten ein Ereignis und klicken Sie auf „Zur Auswahl springen“, um es wieder anzuzeigen.

## 15. Geplante Aufgaben

Lassen Sie Aufgaben zu einer festen Zeit automatisch ausführen. Typisch ist eine Stapelübersetzung während günstiger Modellzeiten: Abends einrichten, am nächsten Tag das Ergebnis prüfen. Erstellen Sie sie unter „Startseite → Ablauf → Geplante Aufgaben“ in der Seitenleiste. Die Parameter entsprechen einem direkten Start, etwa Übersetzungsumfang, Namensbehandlung und Exportoptionen. Wählen Sie ein **Zielprojekt**; zum geplanten Zeitpunkt werden die Ressourcen dieses Projekts unabhängig davon verwendet, welches Projekt gerade geöffnet ist.

Wenn Sie ein Projekt umbenennen, übernehmen die geplanten Aufgaben den neuen Projektnamen und werden angehalten. Nach der Prüfung können Sie sie wieder aktivieren. Beim Löschen des Projekts werden die Zeitpläne ungültig. Ein neues Projekt mit demselben Namen übernimmt sie nicht.

- **Countdown** Verzögerung in Minuten, Stunden oder Tagen; einmal ausgeführt, deaktiviert sich die Aufgabe automatisch.
- **Fester Zeitpunkt** Einmal zu einer angegebenen Uhrzeit oder als **tägliche Wiederholung**.
- **Zeitfenster** Startet einmal oder täglich im Fenster `HH:MM–HH:MM`, etwa `23:00–05:00`; Fenster können über Mitternacht reichen. **Wenn das Fenster endet, läuft die Aufgabe den aktuellen Stapel zu Ende und stoppt dann.**

- Verpasste Zeitpunkte oder Fenster werden **nicht nachgeholt**, wenn der Rechner ausgeschaltet oder der Dienst zum geplanten Zeitpunkt nicht aktiv war.
- Öffnen Sie für geplante Aufgaben die Aufgabenzentrale über die Seitenleiste der Startseite oder den Aufgabenbereich über die obere Leiste im Projekt. Prüfen Sie dort den Fortschritt und mögliche Fehler und bestätigen Sie angeforderte Aktionen. Aufgaben, die eine Bestätigung benötigen, etwa das Extrahieren eingebetteter Texte, bleiben bei „Wartet auf Bestätigung“ stehen.
- Sie können 15 Aufgabentypen planen. Die automatische Suche nach eingebetteten Texten nutzt nur lokale Regeln und erfordert weder einen Modellaufruf noch eine Bestätigung. Geprüft wird nur die Sicherung des Originalspiels, die bereits mit dem Zielprojekt verknüpft ist.
- Unterstützte Aufgaben: Stapelübersetzung für Dialoge und UI-Texte, Namensübersetzung und Figurenanalyse einzeln oder zusammen, Spielexport, Extraktion eingebetteter Texte, Neuberechnung der Fundstellen für UI-Texte, Erstellung von Handlungs- und Beziehungsdiagrammen, Export von Projektpaketen und Wiederholung fehlgeschlagener Einträge.

Geplante Aufgaben verwenden die Regeln des zugehörigen Projekts. Wenn eine Vorlage eine Bestätigung benötigt, wird für diesen Lauf keine Modellanfrage gesendet. Prüfen Sie den Status des letzten Laufs in der Aufgabenzentrale, öffnen Sie das Projekt und starten Sie den gleichen Vorgang manuell, um die Vorlage zu prüfen.

## 16. MCP-Anbindung

![MCP-Anbindung](../screenshots/12-mcp.png)

Aktivieren Sie MCP unter „Einstellungen → MCP-Anbindung“ in der Seitenleiste. Der Endpunkt hat diese Form:

```
http://127.0.0.1:7861/mcp/
```

Die Umgebungsvariable `PORT` legt den bevorzugten lokalen Port fest (Standardwert 7861). MCP verwendet den Port, auf dem der lokale Dienst tatsächlich lauscht. Wenn sich die Adresse ändert, kopieren Sie die neue MCP-URL mit einem Klick aus den Einstellungen und aktualisieren Sie sie in Ihren externen Clients.

Bei einem standardmäßigen MCP-Client wählen Sie Streamable HTTP als Transport und tragen die aktuelle Adresse aus den Einstellungen als URL ein. Ist ein Token gesetzt, fügen Sie den Anfrageheader `Authorization: Bearer <token>` hinzu.


```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Werkzeugumfang

Der ausgewählte Modus ist Standard und bietet Werkzeuge für oberflächliche Abläufe. Der vollständige Modus enthält zusätzlich die aus den API-Endpunkten erzeugten Werkzeuge.

Verbinden Sie den Client nach einem Moduswechsel neu, damit seine Werkzeugliste aktualisiert wird.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Workflow für lange Aufgaben

1. Rufen Sie ein `start_*`-Werkzeug auf; es liefert `{job_id}`.
2. Rufen Sie `wait_job(job_id)` auf und warten Sie standardmäßig bis zu 60 Sekunden. Für eine längere Wartezeit rufen Sie den Befehl erneut auf.
3. Wenn die Aufgabe `waiting_input` zurückgibt, etwa zur Bestätigung einer vorhandenen Spielübersetzung oder zur Prüfung eingebetteter Texte, erstellen Sie die Antwort anhand von `question.type`, senden Sie sie mit `answer_job` und setzen Sie die Wartezeit mit `wait_job` fort; dafür kann `wait_job(job_id)` erneut aufgerufen werden.
4. `succeeded` → `result` → `path` / `download_url`

### Gefährliche Aktionen und Sicherheit

- Das Löschen eines Projekts oder überschreibende Importe erfordern ausdrücklich `confirm=true`. Andernfalls weigert sich das Werkzeug und erklärt die Folgen.
- Der MCP-Endpunkt lauscht nur auf diesem Rechner. Das optionale Token schützt nur `/mcp`; **`/api` bleibt direkt erreichbar** für die Web-Oberfläche und andere lokale Prozesse, mit demselben Vertrauensgrad wie ohne MCP.
- Nach dem Setzen eines Tokens liefern Anfragen ohne das korrekte Bearer-Token HTTP `401`. MCP-Anfragen mit Browser-`Origin`-Header werden immer abgewiesen, damit schädliche Websites den lokalen MCP-Dienst nicht erreichen können.

## 17. Schriftarten in der Anwendung

Die Anwendung bringt keine Schriftarten mit. Fügen Sie eine Schriftart hinzu, die die übersetzten Zeichen abdeckt und für die Weitergabe freigegeben ist.

- Die Liste zeigt Name, Format, Größe und Speicherort jeder Schriftart. Die Vorschau der Systemschriftart unter jedem Eintrag verwendet Beispieltext in der aktuellen Sprache der Anwendungsoberfläche.
- **Schriftart hinzufügen** Wählen Sie eine oder mehrere lokale `.ttf`-, `.otf`- oder `.ttc`-Dateien. Die Anwendung speichert sie im Ordner `fonts` im Datenordner.
- **Löschen** Sie können Schriftarten aus dem Datenordner löschen. Wenn Projekte eine Schriftart als Ersatz verwenden, listet die Anwendung diese Projekte zuerst auf und fragt nach einer Bestätigung. Schriftarten im Anwendungsordner können nicht gelöscht werden.
- Bei Schriftarten, die der Browser nicht direkt anzeigen kann, einschließlich `.ttc`, wird eine Bildvorschau der Engine versucht. Dabei werden nicht unbedingt alle Glyphen angezeigt. Beim Export können Sie diese Schriftarten weiterhin als Ersatz verwenden.

Für den Spielexport muss in der Anwendung mindestens eine Schriftart verfügbar sein. Andernfalls bricht der Export ab und zeigt eine Meldung an.

## 18. Schriftartkonfiguration

Die Schriftartkonfiguration des Projekts und Exportvorschauen mit Schriftartdatei zeigen die Zielsprache und die Oberflächensprache, bei Übereinstimmung nur einmal. Ist die Originalsprache des Spiels bekannt und unterscheidet sie sich von beiden Sprachen, zeigen die Schriftarteinstellungen des Projekts auch eine Textprobe in dieser Sprache. Die Vorschau zeigt nur einen Teil der Zeichen. Prüfen Sie zuerst die Beispiele und Warnungen über fehlende Zeichen. Prüfen Sie nach dem Export im Spiel Zeilenumbrüche, Schrift von rechts nach links, Buchstabenverbindungen, abgeschnittene Menütexte und den Wechsel zur Originalsprache.

Hier legen Sie fest, womit jede Spielschriftart beim Export ersetzt wird. Die Einstellungen werden im Projekt gespeichert und erst nach einem erneuten Export wirksam.

- **Standard-Ersatzschriftart** Jede beim Export erkannte Schriftart wird standardmäßig durch diese Schriftart ersetzt.
- **Erkannte Schriftarten** Die Anwendung erkennt Schriftarten aus der Engine, Dateien im Spielverzeichnis und Spielarchiven. Jede Zeile zeigt die Originalschriftart, die Auswahl des Ersatzes und eine Vorschau des Ersatzes.
- Für jede Schriftart können Sie die folgenden drei Optionen getrennt festlegen:
- **Standard-Schriftart verwenden** Die oben gewählte Standard-Ersatzschriftart verwenden
- **Original beibehalten** Die Originalschriftart des Spiels beibehalten, wenn sie bereits alle benötigten Zeichen enthält
- **Schriftart festlegen** Eine andere Schriftart der Anwendung verwenden
- Wenn ein Skriptreferenz einen Dateinamen anders schreibt als die Datei, etwa mit anderer Großschreibung oder führendem Schrägstrich, wird die Schriftart beim Export trotzdem korrekt ersetzt.

Wenn keine Schriftartdateien für die Vorschau vorhanden sind, erklärt die Seite das. Bei Schriftarten, die der Browser nicht direkt lesen kann, einschließlich `.ttc`, wird eine Bildvorschau der Engine versucht. Dabei werden nicht unbedingt alle Glyphen angezeigt. Die Ersetzung selbst funktioniert weiterhin.

## 19. Nutzungsstatistik

Startseite → Einstellungen → Nutzungsstatistik

Automatische Aktualisierungen behalten Seite, Sortierung und Scrollposition bei. Der Bericht zeigt erkennbare fehlende Preise und die jeweils betroffene Anzahl an Anfragen.

Wählen Sie Start- und Enddatum und filtern Sie nach Projekt, Anbieter, Modell, Aufgabe oder Status. Trends lassen sich stündlich, täglich, monatlich oder jährlich anzeigen. Wählen Sie Farben nach Modell, Token-Typ oder Projekt und fahren Sie für Details über die Darstellung. Ein Klick auf einen Balken öffnet den betreffenden Zeitraum.

Die Zeitleiste im Anfrageprotokoll umfasst alle passenden aufbewahrten Einträge. Klicken Sie auf die Zeitleiste oder eine Tabellenzeile, um Anfrage, Antwort, Nutzung und Dauer im Dialog zu prüfen. „Neueste folgen“ aktualisiert automatisch; eine manuelle Auswahl pausiert die Aktualisierung.

Modellanfragen werden lokal in `data/app.db` gespeichert. Details der letzten etwa 500 Anfragen können Spieltexte und Übersetzungen enthalten; seien Sie beim Teilen vorsichtig. Das Löschen der Details entfernt Anfragen und Antworten aller Projekte, die zusammengefasste Nutzungsstatistik bleibt erhalten.

Eingabe wird in reguläre Eingabe, Cache-Lesezugriffe und Cache-Schreibzugriffe aufgeteilt. Nicht zuordenbare Anteile erscheinen als nicht kategorisierte Eingabe, nicht gemeldete Kennzahlen als unbekannt.

Wählen Sie in „Preise konfigurieren“ eine Währung und geben Sie die Preise pro Million Tokens für reguläre Eingabe, Ausgabe, Cache-Lesezugriffe und Cache-Schreibzugriffe ein. Ein leeres Feld bedeutet unbekannt, `0` kostenlos. Verschiedene Währungen werden getrennt zusammengefasst.

Bei zeitabhängigen Preisen verwenden Sie die Ortszeit der Anfrage oder einen festen UTC-Offset. Zeitfenster dürfen über Mitternacht reichen, dürfen sich nicht überschneiden, enthalten ihre Startminute und nicht ihre Endminute. Außerhalb der Fenster gilt der Standardpreis. Wenn historischen Einträgen die Zeitgenauigkeit fehlt und kein Preis bestimmt werden kann, bleiben die bisherigen Kosten erhalten.

Preise gelten standardmäßig für Anfragen, die nach dem Speichern gesendet werden. Wenn Sie „Historische Kosten überschreiben“ aktivieren und bestätigen, werden nur eindeutig berechenbare Einträge der aktuellen Konfiguration, des aktuellen Endpunkts und Modells neu berechnet. Unklare Beträge und die ursprünglichen Abrechnungsdaten bleiben erhalten.

Wechseln Sie den Anbieter oder die API-Adresse, prüfen Sie die Einheitspreise erneut.

Nach einem Upgrade von `v0.5.16` bleiben gespeicherte Details früherer Anfragen sichtbar, fließen aber nicht in die Nutzungsstatistik ein. Prüfen Sie ältere Kosten anhand der Rechnungen des Anbieters.

**Startseite → Einstellungen → Nutzungsstatistik → Kontingente und Budgets · Nur lokal**

- **Gemeinsames Limit für parallele Anfragen · RPM · TPM** Die Limits gelten für alle Projekte gemeinsam. RPM begrenzt Anfragen, TPM Tokens pro Minute. 0 hebt das jeweilige Limit auf.
- **Tägliches Kostenlimit** Eine Budgetwarnung ist nur ein Hinweis. Ein striktes Budget blockiert Anfragen bei zu wenig Guthaben, fehlenden Preisen oder ungeprüfter Kostenobergrenze. Legen Sie das Tageslimit nach Währung und UTC-Versatz fest. Ein striktes Budget reserviert vor jedem Versuch, auch bei Wiederholungen, die Kosten der maximal abrechenbaren Ein- und Ausgabe. Bei nicht abgedeckter Währung oder unbekanntem Restbudget blockiert es die Anfrage ebenfalls.
- **Maximale abrechenbare Eingabe pro Modell (Token)** Geben Sie das vom Anbieter bestätigte Limit pro Anfrage einschließlich Nachrichten, Werkzeugen und Cache ein.
- **Zu prüfen → Kosten prüfen** Übernehmen Sie die Kosten aus der Anbieterrechnung. Bei unbekannten Kosten keine 0 eingeben. Keine Schlüssel oder Textinhalte eintragen. Prüfen Sie Überschreitungen unter „Abgerechnet“, bevor Sie weitere Anfragen senden.

## 20. Einstellungen

**Einstellungen → LAN-Dienst** · Standardmäßig aus. Nach Aktivierung erfolgt der Zugriff über HTTPS. Nur in vertrauenswürdigen Netzwerken aktivieren. Angemeldete Personen können Projekte bearbeiten, Aufgaben starten und konfigurierte kostenpflichtige Modelle nutzen.

Der lokale Dienst bevorzugt standardmäßig Port 7861, der LAN-Dienst Port 7862. Ist der bevorzugte Port belegt oder vom System reserviert, wählt der Dienst automatisch einen freien Port und zeigt die bevorzugte und die tatsächlich verwendete Adresse an. Die Einstellungen bleiben unverändert. Beim nächsten Start versucht der Dienst zuerst wieder den bevorzugten Port. Die aktuelle HTTPS-Adresse finden Sie in den Einstellungen des LAN-Dienstes.

Falls die bisherige Adresse nach einem Netzwerkwechsel nicht mehr funktioniert, prüfen Sie die vorgeschlagene lokale IPv4-Adresse dieses Computers und klicken Sie auf „Einstellungen übernehmen“. Lassen Sie das Passwortfeld leer, um das bisherige Passwort beizubehalten.

- LAN-Zugriff erlauben → LAN IPv4 → Port (7862) → Zugriffspasswort (Mindestens 12 Zeichen) → Einstellungen übernehmen
- `https://192.168.1.10:7862` · Benutzername `rt` · Vor der Anmeldung den SHA-256-Fingerabdruck des selbstsignierten Zertifikats prüfen.
- Über Umgebungsvariablen verwaltet · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Mindestens 12 Zeichen)
- **Datei auswählen** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Pfad → Dateien direkt ohne Upload lesen. Hauptpaket und Teile lassen sich gemeinsam auswählen.
  - LAN → HTTPS

Die Anwendung verwendet standardmäßig die Systemsprache. Die gewählte Sprache bestimmt die Oberfläche, die vollständigen Prompt-Vorlagen und die Sprache neu erzeugter Analysen. Neue Projekte übernehmen standardmäßig das Übersetzungsziel der Anwendung; Sie können es in den Einstellungen oder beim Anlegen ändern. Bestehende Projekte behalten ihre feste Zielsprache. Ein Sprachwechsel übersetzt keine Spielübersetzungen, historischen Analysen oder laufenden Aufgaben. Geplante Aufgaben verwenden beim nächsten Auslösen die aktuell eingestellte Sprache.

Einstellungen werden automatisch gespeichert. Bei einem Fehler können Sie auf „Speichern erneut versuchen“ klicken. Das Verschieben des Datenordners erfordert eine separate Bestätigung.

Wenn Sie auf einem nicht chinesischsprachigen System ein altes Projekt aktualisieren, prüfen Sie zuerst die Sprache der Anwendung. Alte benutzerdefinierte Vorlagen für Vereinfachtes Chinesisch bleiben unter dieser Sprache erhalten; wechseln Sie zurück oder kopieren Sie sie in einen Entwurf für die aktuelle Sprache, prüfen Sie ihn und speichern Sie ihn.

Nach dem Upgrade können Sie „Aktuelle Konfiguration beibehalten“ oder „Einrichtungsassistent öffnen“ wählen. Wenn Sie die alte Konfiguration beibehalten, werden automatische Sicherungen des Originalspiels nicht aktiviert.

Ändern Sie die Aufbewahrungsfrist für Protokolle unter „Anwendungsprotokoll → Protolleinstellungen“.

## 21. Projektsprachen

Prüfen Sie beim ersten Öffnen eines älteren Projekts die Zielsprache und die Ebene, in die geschrieben wird. Eine Bestätigung der Sprache wandelt keine Übersetzungen um. Sehen Sie sich die betroffenen Einträge in der Vorschau an, bevor Sie entscheiden, ob Sie sie migrieren, archivieren oder wiederherstellen möchten.

Die Korrektur der erkannten Ausgangssprache ändert das Übersetzungsziel nicht. Versionsaktualisierung, Reparatur und importierte Projektpakete behalten das ursprüngliche Ziel. Importe zwischen Projekten setzen exakt dieselbe Zielsprache voraus; Vereinfachtes und Traditionelles Chinesisch können nicht direkt ineinander importiert werden. Wenn ein älteres Projekt eine nicht erkannte Übersetzungsebene enthält, erstellen Sie zuerst eine Sicherung und prüfen Sie dann die Sprache bestehender Übersetzungen im Panel „Projektsprachen“. Eine Bestätigung wandelt keine Übersetzungen um.


### Ausgangssprachenmodus

Automatisch erkennen → Manuell festlegen / Unbekannt (konservativ)

Eine erneute Erkennung aktualisiert nur die offline ermittelten Ergebnisse und Belege. Manuell gesperrte Sprachen und manuelle Überschreibungen bleiben erhalten. Prüfen Sie vor einer Änderung von Modus oder Sprache die Vorschau.

Einzelne Zeilen haben Vorrang vor manuellen Datei- oder Szenenangaben; diese wiederum haben Vorrang vor Projekteinstellungen oder lokaler automatischer Erkennung.

### Aktive Schreibebene

Die aktive Ebene unterscheidet zwischen Groß- und Kleinschreibung. Nur lesbare Alt-Ebenen können Sie prüfen und migrieren; für inaktive Ebenen können Sie Archivieren und Wiederherstellen in der Vorschau testen.

- Es werden nur unübersetzte Einträge der aktiven Ebene ergänzt. Bestehende Übersetzungen und manuelle Verknüpfungen bleiben erhalten. Einträge, die nur in der Quelle vorkommen, und Originaldateien nicht zielsprachiger Ebenen bleiben schreibgeschützt erhalten.
- Archivieren entfernt nur bestätigte alte Zeilen inaktiver Ebenen aus der Haupttabelle und speichert eine vollständige Wiederherstellungs-Sicherung. Die aktive Ebene bleibt unverändert; ein normaler Neuscan archiviert keine Zeilen.
- Wiederherstellen stellt die ursprünglichen IDs, Vorlagen, Übersetzungen, manuellen Bestätigungen und verknüpften Verweise genau aus der Stapel-Sicherung wieder her. Später hinzugefügte Daten werden nicht überschrieben.

## 22. Projektübersicht

Öffnen Sie die Aufgabenzentrale über die Seitenleiste der Startseite. Im Projekt öffnen Sie die Aufgabenzentrale über die obere Leiste. Die Projektseitenleiste enthält keinen Eintrag dafür. Das Design wechseln Sie in der Tableiste. In den Einstellungen können Sie die Version einsehen und nach Updates suchen.

Prüfung vor der Übersetzung → Namenszuordnungen prüfen / Eingebettete Texte prüfen

Prüfen Sie zuerst Figurennamen, Begriffe und Stil. Übersetzen Sie dann Oberfläche und Dialoge in mehreren Durchgängen. Prüfen Sie vor dem Export Schriftarten, Variablen und Tags. Entpacken Sie das fertige Spiel und testen Sie Menüs, Spielstände und Verzweigungen im Spiel selbst.

### Aufgabenzentrale

Wenn Sie zur Startseite zurückkehren oder einen Projekt-Tab schließen, laufen die Hintergrundaufgaben weiter.

Ältere Aufgaben, die sich eindeutig einem Projekt zuordnen lassen, werden dort schreibgeschützt angezeigt. Einträge ohne eindeutige Zuordnung finden Sie in der Aufgabenzentrale auf der Startseite.

Bei messbaren Schritten stehen die verarbeitete Menge und die Gesamtmenge über dem Fortschrittsbalken, etwa `12/30` oder `80/200 MiB`.

Das Protokoll unter dem Fortschrittsbalken zeigt Phasen, Stapel und Ergebnisse mit Zeitstempel. Neue Aufgaben und gewöhnliche Änderungen werden abgelehnt, wenn sie mit einer laufenden Aufgabe in Konflikt stehen. Während das Modell übersetzt, können Sie Übersetzungen von Hand speichern. Destruktive Aktionen wie das gesammelte Löschen der betroffenen Übersetzungen sind dann gesperrt. Versuchen Sie es erneut, sobald die laufende Aufgabe beendet ist.

Auch wenn Sie den Browser schließen, laufen Aufgaben weiter, solange der Hintergrunddienst aktiv ist. Öffnen Sie die Oberfläche erneut, um den Fortschritt zu sehen. Wenn Sie den Dienst beenden, werden Aufgaben unterbrochen.

Nach einem Fehler oder Abbruch prüfen Sie zuerst die ursprüngliche Aufgabe in der Aufgabenzentrale. Bei einem erneuten Versuch werden nur offene Einträge aus dem ursprünglichen Umfang bearbeitet. Wenn Sie den Umfang nicht bestätigen können, wählen Sie auf der ursprünglichen Seite die noch benötigten Einträge erneut aus. Bereits gesendete Anfragen können weiterhin Kosten verursachen.

### Nutzungsstatistik

Modellanfragen werden lokal in `data/app.db` gespeichert. Details der letzten etwa 500 Anfragen können Spieltexte und Übersetzungen enthalten; seien Sie beim Teilen vorsichtig. Das Löschen der Details entfernt Anfragen und Antworten aller Projekte, die zusammengefasste Nutzungsstatistik bleibt erhalten.

### Häufige Fragen

- **Nach dem Upgrade fehlen Projekte.** Prüfen Sie zuerst unter „Pfade → Datenordner“ den Speicherort und eventuelle externe Laufwerke. Bewahren Sie alte und neue Ordner auf und bestätigen Sie den Speicherort des alten Bestands vor einer Migration. Überschreiben Sie vorhandene Daten nicht mit einem leeren Ordner.
- **Übersetzungen sind vorhanden, im Export erscheint aber der Originaltext.** Vergleichen Sie in „Projektsprachen“ die aktive Ebene mit der Sprachkennung in den Skripten (Groß-/Kleinschreibung beachten) und prüfen Sie nicht zugeordnete Einträge sowie Warnungen zu Variablen und Tags. Erstellen Sie zuerst eine Sicherung und sehen Sie sich die betroffenen Einträge in der Vorschau an, um keine zweite kostenpflichtige Übersetzung zu veranlassen.
- **Bei einer älteren Aufgabe fehlt die Schaltfläche „Wiederholen“.** Wenn der ursprüngliche Umfang fehlt, sich die Projektdaten geändert haben oder keine offenen Einträge mehr vorhanden sind, prüfen Sie zuerst die gespeicherten Ergebnisse und wählen Sie dann auf der ursprünglichen Seite die noch zu übersetzenden Einträge aus.
