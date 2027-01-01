#!/usr/bin/env python3
"""Generator für das gemeinsame Seiten-Gerüst (shell/) von salomonowona.com.

Eine Quelle statt Kopien: Kopfzeile, Sidebar-Navigation und Fußzeile stehen
je Sprache genau einmal in shell/ (header.<lang>.html, nav.<lang>.html,
footer.<lang>.html), die Design-Tokens genau einmal in shell/tokens.css.
Dieses Skript setzt die Bausteine in die Hauptseiten ein. In den Seiten
markieren Kommentarzeilen die ersetzten Bereiche, z. B.:

    <!-- shell:nav -->
    ... eingefügter Inhalt ...
    <!-- /shell:nav -->

Verwendung:
    python3 tools/build_shell.py init   # Marker einmalig in die Seiten legen
    python3 tools/build_shell.py build  # Bereiche aus shell/ neu einsetzen
    python3 tools/build_shell.py check  # nur prüfen (Exit 1 bei Abweichung)

Ablauf für eine Änderung am Gerüst (z. B. neuer Navigations-Eintrag):
    1. shell/nav.<lang>.html bearbeiten (alle Sprachen, die es betrifft)
    2. python3 tools/build_shell.py build
    3. Seiten + shell/ zusammen committen und deployen

Nur Python-Standardbibliothek, kein Build-System. Die Seiten bleiben
vollständige, direkt auslieferbare HTML-Dateien.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHELL = ROOT / "shell"

# Seite -> Sprache (die Wurzel / ist die Suaheli-Version, sw.html ihre Datei)
PAGES = {
    "index.html": "sw",
    "sw.html": "sw",
    "de.html": "de",
    "en.html": "en",
    "fr.html": "fr",
}

# Bereich -> (Start-Marker, End-Marker, Quelle, Einrückung)
# Die Tokens stehen in tokens.css ohne Einrückung und werden im <style>-
# Block der Seiten um 8 Zeichen eingerückt (dortige Basis-Einrückung).
REGIONS = {
    "tokens": (
        "        /* shell:tokens */",
        "        /* /shell:tokens */",
        "tokens.css",
        8,
    ),
    "header": (
        "    <!-- shell:header -->",
        "    <!-- /shell:header -->",
        "header.{lang}.html",
        0,
    ),
    "nav": (
        "    <!-- shell:nav -->",
        "    <!-- /shell:nav -->",
        "nav.{lang}.html",
        0,
    ),
    "footer": (
        "    <!-- shell:footer -->",
        "    <!-- /shell:footer -->",
        "footer.{lang}.html",
        0,
    ),
}


def source_lines(region, lang):
    _, _, pattern, indent = REGIONS[region]
    path = SHELL / pattern.format(lang=lang)
    lines = path.read_text(encoding="utf-8").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if indent:
        lines = [(" " * indent + line) if line else line for line in lines]
    return lines


def find_region(lines, region):
    start_marker, end_marker, _, _ = REGIONS[region]
    start = end = None
    for i, line in enumerate(lines):
        if line == start_marker and start is None:
            start = i
        elif line == end_marker and start is not None:
            end = i
            break
    if start is None or end is None:
        return None
    return start, end


def sync_page(lines, lang):
    """Alle markierten Bereiche aus den shell/-Quellen neu einsetzen."""
    changed = False
    for region in REGIONS:
        found = find_region(lines, region)
        if found is None:
            raise SystemExit(f"Marker für Bereich '{region}' fehlen (erst 'init' laufen lassen)")
        start, end = found
        new = source_lines(region, lang)
        if lines[start + 1 : end] != new:
            lines[start + 1 : end] = new
            changed = True
    return changed


# --- init: Marker um die heutigen Blöcke legen (einmalige Umstellung) ---

def _block(lines, start_pred, end_pred, name):
    start = None
    for i, line in enumerate(lines):
        if start is None and start_pred(line):
            start = i
        elif start is not None and end_pred(line):
            return start, i
    raise SystemExit(f"Block {name} nicht gefunden")


def _nav_span(lines):
    start = None
    seen_nav_close = False
    for i, line in enumerate(lines):
        if start is None and line == '    <div class="overlay" id="overlay"></div>':
            start = i
            continue
        if start is not None:
            if "</nav>" in line:
                seen_nav_close = True
                continue
            if seen_nav_close and line.strip() == "</div>":
                return start, i
    raise SystemExit("Block nav nicht gefunden")


def init_page(lines):
    spans = {
        "tokens": _block(lines, lambda l: l == "        :root {", lambda l: l == "        }", "tokens"),
        "header": _block(lines, lambda l: l == "    <header>", lambda l: l == "    </header>", "header"),
        "nav": _nav_span(lines),
        "footer": _block(lines, lambda l: l == "    <footer>", lambda l: l == "    </footer>", "footer"),
    }
    # von unten nach oben einfügen, damit die Zeilennummern gültig bleiben
    for region in sorted(spans, key=lambda r: spans[r][0], reverse=True):
        start, end = spans[region]
        start_marker, end_marker, _, _ = REGIONS[region]
        lines.insert(end + 1, end_marker)
        lines.insert(start, start_marker)
    return lines


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "build"
    if cmd not in ("init", "build", "check"):
        raise SystemExit(__doc__)
    drift = []
    for fname, lang in PAGES.items():
        path = ROOT / fname
        lines = path.read_text(encoding="utf-8").split("\n")
        if cmd == "init":
            if find_region(lines, "nav") is not None:
                print(f"{fname}: Marker schon vorhanden, übersprungen")
                continue
            lines = init_page(lines)
            sync_page(lines, lang)  # Inhalt kommt ab sofort aus shell/
            path.write_text("\n".join(lines), encoding="utf-8")
            print(f"{fname}: Marker gelegt + aus shell/ befüllt")
        else:
            before = list(lines)
            changed = sync_page(lines, lang)
            if cmd == "build":
                if changed:
                    path.write_text("\n".join(lines), encoding="utf-8")
                    print(f"{fname}: aktualisiert")
                else:
                    print(f"{fname}: unverändert")
            else:  # check
                if lines != before:
                    drift.append(fname)
                    print(f"{fname}: ABWEICHUNG zur shell/-Quelle")
                else:
                    print(f"{fname}: ok")
    if cmd == "check" and drift:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
