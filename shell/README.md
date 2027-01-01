# shell/ — das gemeinsame Seiten-Gerüst

Eine Quelle statt ~35 Kopien: Kopfzeile, Sidebar-Navigation und Fußzeile der
Hauptseiten stehen hier je Sprache genau **einmal**. Die Design-Tokens stehen
in `tokens.css`. Ein Generator setzt die Bausteine in die Seiten ein.

| Datei | Inhalt |
|---|---|
| `header.<lang>.html` | Kopfzeile (Logo, Radio-Steuerung, Menü-Knopf) |
| `nav.<lang>.html` | Sidebar (Anker-Navigation, Bereiche, Sprachumschalter) |
| `footer.<lang>.html` | Fußzeile (Social-Links, Rechts-Links, Copyright) |
| `tokens.css` | Design-Tokens (`:root`): Farben, Schriften, Flächen; dazu die Regel für den Schließen-Knopf der Sidebar (`.sidebar-close`) |

Sprachen: `sw` (Startseite `/`), `de`, `en`, `fr`.

## Änderung am Gerüst (z. B. neuer Navigations-Eintrag)

1. Die passende `shell/`-Datei bearbeiten — der Eintrag wird **einmal**
   eingetragen (je Sprache in ihrer `nav.<lang>.html`).
2. `python3 tools/build_shell.py build` ausführen — die Bereiche werden in
   allen Hauptseiten neu eingesetzt (Marker `<!-- shell:… -->` in den Seiten).
3. `python3 tools/build_shell.py check` muss ohne Abweichung durchlaufen.
4. Seiten und `shell/` zusammen committen und deployen.

Die Seiten bleiben vollständige HTML-Dateien; der Generator ist nur das
Werkzeug, das die markierten Bereiche aus dieser Quelle speist. Wer eine
Seite von Hand im markierten Bereich ändert, wird beim nächsten
`build`/`check` darauf hingewiesen (die Quelle gewinnt).
