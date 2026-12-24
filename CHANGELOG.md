# Changelog

Alle nennenswerten Änderungen werden in dieser Datei festgehalten.
Das Format orientiert sich an [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), die Versionierung folgt [Semantic Versioning](https://semver.org/lang/de/).

## [0.6.0] - 2026-12-24

### Geändert

- Neues dunkles Farbschema „Kommandozentrale“: ruhige, leicht bläuliche Flächen mit einem hellblauen Akzent, flache Buttons und Eingabefelder ohne Rahmen, höhere Zeilen, gedämpfte Tabellenköpfe; das helle Schema bekommt dieselbe flache Optik
- Quellcode in das Paket `ytpick/` aufgeteilt (Konstanten, Übersetzungen, Hilfsfunktionen, yt-dlp-Teil und die Fenster-Teile als eigene Module); Start über `ytpick_gui.py`, `python -m ytpick` oder den Befehl `ytpick`, Verhalten unverändert
- Der Installer stellt beim Update auch alte, an die Taskleiste geheftete Verknüpfungen auf die neue Version um
- README: ausführlicherer Hinweis zur Nutzung (privater Gebrauch, Verantwortung, Nutzungsbedingungen, Cookies)

## [0.5.0] - 2026-10-08

### Hinzugefügt

- Update-Prüfung: Beim Start (höchstens einmal am Tag) fragt ytpick GitHub nach dem neuesten Release und zeigt bei einer neueren Version eine Hinweisleiste mit Link zur Download-Seite, „Später“ und „Diese Version überspringen“; manuell unter „Werkzeuge → Nach Updates suchen“, abschaltbar in den Einstellungen
- Videos in der Warteschlange sind in der Trefferliste markiert (⏳ wartet, ⬇ lädt), damit man sie nicht erneut anklickt
- Tastatur: Strg+A markiert alle, Pfeiltasten und Umschalt+Pfeiltasten wählen aus, auch Pos1, Ende und Bild auf/ab; Pfeil nach unten im Suchfeld springt in die Liste, Strg+F aktiviert das Suchfeld
- Ein paar kleine Überraschungen für bestimmte Suchbegriffe

### Geändert

- README mit Kurzbeschreibung und neuem Screenshot; Beispiele im Hilfetext ohne Bezug auf einen bestimmten Kanal
- Neues, schlichteres Programmsymbol (Pfeil nach unten auf blauem Grund), für kleine Größen einzeln gezeichnet und deshalb in der Taskleiste scharf; Windows ordnet das Fenster jetzt dem eigenen Symbol zu

## [0.4.0] - 2026-10-08

### Hinzugefügt

- `ytpick-cli` als installierbarer Befehl (pipx) mit Kanälen, Playlists, MP3, Clip-Download, Cover/Metadaten, Cookies, Tempolimit sowie `--pick`, `--all` und `--list` für Skripte; deutsch und englisch
- Linux-Programmdateien (`ytpick` und `ytpick-cli` als `.tar.gz`) im Release; der Linux-Build läuft zusätzlich in der CI
- Knopf „Mehr anzeigen (+50)“ blendet weitere Treffer ein und lädt bei leerem Pool automatisch 300 weitere Videos nach
- Bei „0 sichtbar“ nennt die Statuszeile den Grund (ausgeblendet/geblockt, bereits geladen, Filter)

### Geändert

- Hilfetext: Hinweise zu Filtern und Cookies passen zum neuen Layout

## [0.3.0] - 2026-10-08

### Geändert

- Aufgeräumtes Hauptfenster: seltene Funktionen im Menü „Werkzeuge“, Filter einklappbar (Markierung bei aktivem Filter)
- Cookies, Upload-Datum und Dark Mode wandern in die Einstellungen
- „Alle sichtbaren laden“ steht neben dem Download-Knopf
- Das Warteschlangen-Fenster öffnet sich nicht mehr automatisch (in den Einstellungen wieder einschaltbar)
- Weniger Standardspalten (Merken, Titel, Kanal, Upload, Dauer); gespeicherte Auswahl bleibt erhalten

## [0.2.0] - 2026-10-08

### Hinzugefügt

- Programmsymbol für Fenster, Windows-Verknüpfung und README
- Einstellungsdialog zum Ein- und Ausblenden sowie Umsortieren der Spalten
- Spalte „Status“ mit Hinweis auf verifizierte Kanäle, sofern YouTube die Angabe liefert
- Merken von Videos: gemerkte Videos stehen oben und bleiben bei neuen Suchen erhalten
- Prüfung nach dem Download, dass die fertige Datei zur gewählten Video-ID passt
- Download-Warteschlange mit Fortschritt, Pause und Abbrechen
- Download-Optionen pro Video: maximale Auflösung, Untertitel, Kapitel, Ordner pro Kanal
- Beobachtete Kanäle mit Anzeige neuer Videos seit der letzten Prüfung
- Optionale Vorschaubilder in der Trefferliste (Pillow)
- Englische Oberfläche, Spracheinstellung in den Einstellungen
- Englisches README mit Screenshot, deutsche Fassung in `README.de.md`
- Automatische Tests und Testlauf im CI
- Schaltfläche „yt-dlp aktualisieren“ in der Kurzanleitung
- Download als MP3
- Playlists laden und komplett in die Warteschlange legen („Alle sichtbaren laden“)
- Ausschnitt-Download (Start und Ende) und Einbetten von Cover und Metadaten in den Download-Optionen
- Filter nach Dauer, Zeitraum und verifizierten Kanälen
- Warnung vor erneutem Download bereits geladener Videos
- Verlauf der geladenen Dateien mit Datei öffnen und Ordner zeigen
- Statistik-Fenster mit Anzahl von Videos und Musik, Zeiträumen, Top-Kanälen, Monaten, Größe und Laufzeit
- Windows-Programm als einzelne .exe im Release (PyInstaller), Build-Prüfung im CI
- Dateinamen-Muster in den Einstellungen
- Ton nach Ende der Warteschlange, optional mit Herunterfahren des PCs nach 60 Sekunden Bedenkzeit
- Erkennung von YouTube-Links in der Zwischenablage, abschaltbar in den Einstellungen
- Benannte Merklisten
- Suchverlauf im Suchfeld
- Einzelne Video-Links (`youtu.be`, `watch?v=`, Shorts) werden als Video geöffnet
- Geschwindigkeitslimit und Zeitfenster für die Warteschlange in den Einstellungen
- Vorschlag der Cookies eines installierten Browsers, wenn YouTube einen Bot-Check verlangt

### Geändert

- Die Download-Historie erkennt Dateien auch in Kanal-Unterordnern

## [0.1.0] - 2026-10-08

### Hinzugefügt

- Videosuche mit bis zu 50 sichtbaren Treffern aus einem Pool von 150, sortierbar nach jeder Spalte
- Kanalsuche per `@handle` oder Kanal-URL, optional mit Titelfilter
- Ausblenden von Videos und Blockieren von Kanälen mit Blockliste, Zeitstempeln und Protokoll
- Markierung bereits geladener Videos
- Cache für Suchergebnisse und Upload-Daten
- Download als MKV (beste Qualität), MP4 oder nur Audio
- Anmeldung über Browser-Cookies
- Dark Mode, Kurzanleitung und Systemcheck beim Start
- Windows-Installer (`setup.bat`) und Kommandozeilenversion (`ytpick_cli.py`)
- Installation über pipx
