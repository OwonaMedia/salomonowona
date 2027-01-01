#!/usr/bin/env python3
"""Generate static SEO shop pages for salomonowona.com from shop/products.json.

Kopfzeile, Sidebar und Fußzeile kommen aus shell/ (header/nav/footer.de.html) —
derselben einen Quelle wie die Hauptseiten (siehe tools/build_shell.py). Der
Shop leitet seine Fassung mechanisch daraus ab (Anker auf /de#…, Logo auf
/de#home, eigener Warenkorb-Eintrag, AGB/Widerruf in der Fußzeile). Nach jeder
Änderung an shell/ diesen Generator neu laufen lassen, damit der Shop die
aktuelle Navigation erhält — keine Nav-Kopie mehr hier im Code pflegen.

Mehrsprachigkeit (EN/FR/SW, Mechanik wie die Globus-Seite /weltlage/): Die
Seiten werden weiterhin einsprachig deutsch erzeugt (Standard, SEO, ohne JS
lauffähig). Jedes übersetzbare Fragment trägt einen data-i18n-Schlüssel; der
Generator schreibt die Text-Sätze aller Sprachen nach shop/i18n.js
(window.SO_I18N) und bettet die Shell-Bausteine der übrigen Sprachen als
<template> ein. shop/lang.js löst die Sprache des Besuchers auf
(?lang= > localStorage > de), tauscht Gerüst und Texte, schreibt die Wahl in
URL + localStorage und lokalisiert auch die von shop.js gerenderten Teile.
Übersetzungs-Quellen: tools/shop_i18n.json (Oberfläche + Rechtstexte) und die
*_en/_fr/_sw-Felder in shop/products.json (Kategorien, Produkttexte, Kapitel).
Buch-Titel bleiben im Original (wie auf den Covern); am Produkt steht in jeder
Oberflächen-Sprache ein ehrlicher Hinweis, in welcher Sprache das E-Book
selbst ist. In den Rechtstexten steht je Sprache, dass die deutsche Fassung
maßgeblich ist.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHOP = ROOT / "shop"
CAT = json.loads((SHOP / "products.json").read_text(encoding="utf-8"))
PRODUCTS = CAT["products"]
CATEGORIES = CAT["categories"]
BASE = "https://salomonowona.com"
AUTHOR = "Salomon Owona"

# --- Mehrsprachigkeit: Quellen und Fragment-Register -----------------------
I18N_SRC = json.loads((ROOT / "tools" / "shop_i18n.json").read_text(encoding="utf-8"))
UI = I18N_SRC["ui"]        # key -> {de, en, fr, sw}
LEGAL = I18N_SRC["legal"]  # "agb"/"widerruf" -> {en, fr, sw} (HTML)
LANGS = ["en", "fr", "sw"]  # zusätzlich zum deutschen Standard im HTML
ALL_LANGS = ["de", "en", "fr", "sw"]

FRAG = {lang: {} for lang in LANGS}
for _which in ("agb", "widerruf"):
    for _lang in LANGS:
        FRAG[_lang][f"legal.{_which}"] = LEGAL[_which][_lang]


def reg(key, en, fr, sw):
    """Berechnetes Fragment für alle drei Zielsprachen registrieren."""
    FRAG["en"][key] = en
    FRAG["fr"][key] = fr
    FRAG["sw"][key] = sw


def use(key):
    """UI-Key aus shop_i18n.json registrieren; deutschen Text zurückgeben."""
    for lang in LANGS:
        FRAG[lang][key] = UI[key][lang]
    return UI[key]["de"]


def A(key):
    """data-i18n-Attribut für ein Element mit UI-Text."""
    use(key)
    return f' data-i18n="{key}"'


def AH(key):
    """data-i18n-html-Attribut für ein Element mit UI-HTML."""
    use(key)
    return f' data-i18n-html="{key}"'


def FA(key, de, en, fr, sw):
    """data-i18n-Attribut für ein Element mit berechnetem Text."""
    reg(key, en, fr, sw)
    return f' data-i18n="{key}"'


def FAH(key, de, en, fr, sw):
    """data-i18n-html-Attribut für ein Element mit berechnetem HTML."""
    reg(key, en, fr, sw)
    return f' data-i18n-html="{key}"'


def tmap(de, en, fr, sw):
    return {"de": de, "en": en, "fr": fr, "sw": sw}


def tm(key, de=None):
    """Sprach-Map zu einem UI-Key; de darf ein abweichender Originaltext sein."""
    return {
        "de": UI[key]["de"] if de is None else de,
        "en": UI[key]["en"],
        "fr": UI[key]["fr"],
        "sw": UI[key]["sw"],
    }


def fmt_int(n, lang) -> str:
    if lang == "de":
        return f"{n:,}".replace(",", ".")
    if lang == "fr":
        return f"{n:,}".replace(",", " ")
    return f"{n:,}"


def euro_l(cents, lang) -> str:
    if lang in ("de", "fr"):
        return euro(cents)
    return "€" + f"{cents/100:.2f}"


def cat_field(c, field, lang):
    if lang == "de":
        return c[field]
    return c.get(f"{field}_{lang}") or c[field]


def _p_field(p, field, lang):
    """Produktfeld in einer Sprache: Original, wenn das Buch selbst so spricht."""
    if lang == "de" or book_lang(p) == lang:
        return p.get(field)
    val = p.get(f"{field}_{lang}")
    if val is None:
        raise RuntimeError(f"products.json: {p['id']} fehlt {field}_{lang}")
    return val


def blurb_for(p, lang):
    return _p_field(p, "blurb", lang)


def note_for(p, lang):
    return _p_field(p, "note", lang)


def badge_for(p, lang):
    return _p_field(p, "badge", lang)


def chapters_for(p, lang):
    chs = p.get("chapters") or []
    if lang == "de" or book_lang(p) == lang:
        return [ch["title"] for ch in chs]
    titles = p.get(f"chapters_{lang}")
    if titles is None or len(titles) != len(chs):
        raise RuntimeError(f"products.json: {p['id']} fehlt chapters_{lang}")
    return titles


def langname(code, lang):
    """Name einer Buchsprache in der Oberflächen-Sprache (z. B. en in fr = anglais)."""
    return UI[f"ui.langname.{code}"][lang]


def price_frag(p):
    """Preis-Fragment eines Produkts registrieren und den Schlüssel liefern."""
    key = f"price.{p['id']}"
    reg(key, euro_l(p["priceCents"], "en"), euro_l(p["priceCents"], "fr"), euro_l(p["priceCents"], "sw"))
    return key


def blurb_paras_html(p, lang):
    text = blurb_for(p, lang) or ""
    return "".join(
        f'<p class="bio-text">{esc(para)}</p>\n' for para in text.split("\n\n") if para.strip()
    )


def esc(s) -> str:
    return (
        str(s or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )

def euro(cents) -> str:
    if cents is None:
        return ""
    return f"{cents/100:.2f}".replace(".", ",") + " €"

LANG_LABELS = {"de": "Deutsch", "en": "Englisch", "fr": "Französisch", "es": "Spanisch", "pt": "Portugiesisch", "sw": "Swahili"}


def book_lang(p) -> str:
    return str(p.get("language") or "de").lower()[:2]


def lang_label(p) -> str:
    code = book_lang(p)
    return LANG_LABELS.get(code, code)


def cat_by_id(cid):
    return next(c for c in CATEGORIES if c["id"] == cid)

def products_in(cid):
    return [p for p in PRODUCTS if p.get("category") == cid and p.get("type") != "collection"]

def product(slug):
    return next(p for p in PRODUCTS if p["slug"] == slug)

GOAT = (
    '<script>window.goatcounter={path:function(){return "/"+location.hostname.replace("www.","")+location.pathname}}</script>'
    '<script data-goatcounter="https://stats.owona.de/count" async src="https://stats.owona.de/count.js"></script>'
)

SHOP_JSON = json.dumps(
    {
        "shopId": CAT["shopId"],
        "shopLive": CAT["shopLive"],
        "apiBase": CAT["apiBase"],
        "xafRate": CAT["xafRate"],
        "products": [
            {
                "id": p["id"],
                "slug": p["slug"],
                "title": p["title"],
                "priceCents": p.get("priceCents"),
                "fulfillment": p["fulfillment"],
                "sellable": p.get("sellable"),
                "language": p.get("language") or "de",
            }
            for p in PRODUCTS
        ],
    },
    ensure_ascii=False,
    separators=(",", ":"),
)


def site_chrome_assets():
    """Reuse the exact Tailwind include and #page-style from de.html."""
    de = (ROOT / "de.html").read_text(encoding="utf-8")
    tw = re.search(
        r'<script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4\.3\.3"[^>]*></script>',
        de,
    )
    style = re.search(r'<style id="page-style">[\s\S]*?</style>', de)
    if not tw or not style:
        raise RuntimeError("de.html is missing Tailwind or #page-style — shop must reuse them")
    return tw.group(0) + "\n    " + style.group(0)


def head(title, desc, canonical, *, page, og_type="website", image=None, schema=None, extra=""):
    """title/desc sind Sprach-Maps (tmap/tm); registriert page.title.<page>/page.desc.<page>."""
    reg(f"page.title.{page}", title["en"], title["fr"], title["sw"])
    reg(f"page.desc.{page}", desc["en"], desc["fr"], desc["sw"])
    title = title["de"]
    desc = desc["de"]
    img = image or f"{BASE}/Salomon.webp"
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(title)}</title>
    <meta name="description" content="{esc(desc)}">
    <meta name="so-page" content="{esc(page)}">
    <link rel="canonical" href="{esc(canonical)}">
    <meta name="robots" content="index,follow">
    <meta property="og:type" content="{esc(og_type)}">
    <meta property="og:site_name" content="Salomon Owona">
    <meta property="og:title" content="{esc(title)}">
    <meta property="og:description" content="{esc(desc)}">
    <meta property="og:url" content="{esc(canonical)}">
    <meta property="og:image" content="{esc(img)}">
    <meta property="og:locale" content="de_DE">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="{esc(title)}">
    <meta name="twitter:description" content="{esc(desc)}">
    <meta name="author" content="{AUTHOR}">
    <link rel="describedby" href="{BASE}/llms.txt">
    {site_chrome_assets()}
    <link rel="stylesheet" href="/shop/shop.css">
    <script>window.SO_SHOP={SHOP_JSON};</script>
    {schema or ""}
    {extra}
</head>
"""


SHELL = ROOT / "shell"


def _shell_block(name):
    """Einen Gerüst-Baustein aus shell/ lesen (die eine Quelle für alle Seiten)."""
    return (SHELL / name).read_text(encoding="utf-8").rstrip("\n")


def _shop_nav(current):
    """Sidebar aus shell/nav.de.html ableiten — keine eigene Kopie.

    Ableitungen für den Shop als Unterseite: Die Startseiten-Anker zeigen auf
    /de#… statt #…, der Shop-Link trägt bei current="shop" aria-current, und
    der Shop ergänzt seinen Warenkorb-Eintrag (mit Zähler für shop.js) als
    letzten Bereichs-Eintrag vor dem Sprachumschalter. Alles andere — Einträge,
    Reihenfolge, Schließen-Knopf, Sprachumschalter — kommt unverändert aus
    der Quelle, inklusive des „Je tiefer du gräbst …"-Eintrags (/weltlage/).
    """
    nav = _shell_block("nav.de.html")
    nav = nav.replace('href="#', 'href="/de#')
    if current == "shop":
        nav = nav.replace(
            '<a href="/shop/">Shop</a>',
            '<a href="/shop/" aria-current="page">Shop</a>',
            1,
        )
    cur = ' aria-current="page"' if current == "cart" else ""
    cart = (
        f'            <a href="/shop/warenkorb"{cur}>'
        'Warenkorb (<span data-cart-count>0</span>)</a>\n'
    )
    marker = '            <div class="lang-switcher">'
    if marker not in nav:
        raise RuntimeError("shell/nav.de.html: lang-switcher nicht gefunden")
    nav = nav.replace(marker, cart + marker, 1)
    return nav


def _derive_header(lang):
    """Kopfzeile einer Sprache für die <template>-Varianten des Shops."""
    h = _shell_block(f"header.{lang}.html")
    home = "/#home" if lang == "sw" else f"/{lang}#home"
    return h.replace('href="#home"', f'href="{home}"', 1)


def _derive_nav(lang, current):
    """Sidebar einer Sprache ableiten (wie _shop_nav, nur je Sprache)."""
    nav = _shell_block(f"nav.{lang}.html")
    prefix = "/#" if lang == "sw" else f"/{lang}#"
    nav = nav.replace('href="#', f'href="{prefix}')
    # Shop-Eintrag auf die Sprachfassung des Shops zeigen lassen.
    nav = re.sub(
        r'<a href="/shop/(?:\?lang=[a-z]{2})?">',
        f'<a href="/shop/?lang={lang}">',
        nav,
        count=1,
    )
    if current == "shop":
        nav = nav.replace(
            f'<a href="/shop/?lang={lang}">',
            f'<a href="/shop/?lang={lang}" aria-current="page">',
            1,
        )
    cur = ' aria-current="page"' if current == "cart" else ""
    cart = (
        f'            <a href="/shop/warenkorb"{cur}>'
        f'{esc(UI["ui.nav_cart"][lang])} (<span data-cart-count>0</span>)</a>\n'
    )
    marker = '            <div class="lang-switcher">'
    if marker not in nav:
        raise RuntimeError(f"shell/nav.{lang}.html: lang-switcher nicht gefunden")
    nav = nav.replace(marker, cart + marker, 1)
    return nav


def _derive_footer(lang):
    """Fußzeile einer Sprache ableiten (Shop-Rechts-Links anhängen)."""
    foot = _shell_block(f"footer.{lang}.html")
    foot = foot.replace('<a href="/shop/"', f'<a href="/shop/?lang={lang}"', 1)
    add = (
        f'\n                    <a href="/shop/agb" style="color:var(--accent);">{esc(UI["ui.legal_agb"][lang])}</a>'
        f'\n                    <a href="/shop/widerruf" style="color:var(--accent);">{esc(UI["ui.legal_widerruf"][lang])}</a>'
    )
    idx = foot.rfind("</nav>")
    if idx < 0:
        raise RuntimeError(f"shell/footer.{lang}.html: legal-links </nav> nicht gefunden")
    return foot[:idx] + add + "\n                " + foot[idx:]


def shell_templates(current):
    """Shell-Bausteine für EN/FR/SW als inerter <template>-Satz (wie /weltlage/)."""
    out = []
    for lang in LANGS:
        out.append(f'<template data-shell="header" data-lang="{lang}">\n{_derive_header(lang)}\n</template>')
        out.append(f'<template data-shell="nav" data-lang="{lang}">\n{_derive_nav(lang, current)}\n</template>')
        out.append(f'<template data-shell="footer" data-lang="{lang}">\n{_derive_footer(lang)}\n</template>')
    return "\n".join(out) + "\n"


def langbar():
    """Eigener Sprachumschalter des Shops (oberhalb des Inhalts jeder Shop-Seite)."""
    label = use("ui.lang_label")
    btns = "".join(
        f'\n            <button type="button" class="lang-btn" data-setlang="{l}">{l.upper()}</button>'
        for l in ("sw", "de", "en", "fr")
    )
    return (
        '        <div class="shop-langbar" role="group" aria-label="Sprache">\n'
        f'            <span data-i18n="ui.lang_label">{esc(label)}</span>{btns}\n'
        "        </div>\n"
    )


def header(current="shop"):
    # Kopfzeile + Sidebar aus shell/ (gleiche Quelle wie die Hauptseiten);
    # nur das Logo zeigt von Unterseiten aus auf /de#home statt #home.
    head = _shell_block("header.de.html").replace('href="#home"', 'href="/de#home"', 1)
    return (
        "<body>\n"
        '<div id="site-root">\n'
        + head
        + "\n"
        + _shop_nav(current)
        + "\n"
        + "    <main>\n"
        + langbar()
    )


def footer(current="shop"):
    # Fußzeile aus shell/footer.de.html (gleiche Quelle wie die Hauptseiten);
    # der Shop ergänzt nur seine Rechts-Links (AGB/Widerruf) in der Legal-Nav.
    # Danach: Shell-Templates der übrigen Sprachen, Radio-Player,
    # radio-persist.js, i18n-Daten, Sprachschicht, shop.js, GoatCounter.
    foot = _shell_block("footer.de.html")
    ds = '<a href="/datenschutz" style="color:var(--accent);">Datenschutz</a>'
    if ds not in foot:
        raise RuntimeError("shell/footer.de.html: Datenschutz-Link nicht gefunden")
    foot = foot.replace(
        ds,
        ds
        + '\n                    <a href="/shop/agb" style="color:var(--accent);">AGB</a>'
        + '\n                    <a href="/shop/widerruf" style="color:var(--accent);">Widerruf</a>',
        1,
    )
    return (
        "    </main>\n"
        + foot
        + "\n</div>\n"
        + shell_templates(current)
        + '    <audio id="liveRadioPlayer" preload="none" playsinline style="display: none;"></audio>\n'
        + '    <script src="/radio-persist.js" defer></script>\n'
        + '    <script src="/shop/i18n.js" defer></script>\n'
        + '    <script src="/shop/lang.js" defer></script>\n'
        + '    <script src="/shop/shop.js" defer></script>\n'
        + GOAT
        + "\n</body>\n</html>\n"
    )

def test_banner():
    if is_live():
        return ""
    lead = use("ui.test_banner_lead")
    text = use("ui.test_banner_text")
    return f"""<div class="values-box shop-draft" role="status">
                    <p class="values-lead" data-i18n="ui.test_banner_lead">{esc(lead)}</p>
                    <p data-i18n="ui.test_banner_text">{esc(text)}</p>
                </div>"""


def trust_strip():
    """Vertrauens-Leiste: Annahme-Marken aller Zahlungsarten, die dieser Shop
    wirklich akzeptiert (Stripe-Karten/Wallets + MTN/Orange Money via NotchPay,
    serverseitig aktiv: MOMO_ENABLED=1, SO_SHOP_ENABLED=1, Live-Katalog
    checkoutEnabled). Logo-Dateien unverändert aus offiziellen Quellen,
    Herkunft: docs/payment-logos.md. Apple Pay + Link als Text-Chip, weil die
    offiziellen Marken-Dateien nur in zugangsbeschränkten Paketen liegen.
    Das Label trägt den i18n-Schlüssel des Sprach-Systems
    (tools/shop_i18n.json: ui.secure_payment_with)."""
    logos = [
        ("visa.png", "Visa"),
        ("mastercard.svg", "Mastercard"),
        ("amex.svg", "American Express"),
        ("discover.svg", "Discover"),
        ("google-pay.png", "Google Pay"),
        ("mtn-momo.svg", "MTN Mobile Money"),
        ("orange.svg", "Orange Money"),
    ]
    chips = "".join(
        f'\n                        <span class="pl-chip"><img src="/shop/pay-logos/{f}" alt="{a}" loading="lazy"></span>'
        for f, a in logos
    )
    return (
        '\n                <div class="pay-trust">'
        '\n                    <span class="pay-trust-label" data-i18n="ui.secure_payment_with">Sichere Zahlung mit</span>'
        '\n                    <div class="pay-logos">'
        + chips
        + '\n                        <span class="pl-chip pl-text">Apple&nbsp;Pay</span>'
        + '\n                        <span class="pl-chip pl-text">Link</span>'
        + "\n                    </div>"
        + "\n                </div>"
    )


def chips(active=None):
    bits = []
    ac = ' aria-current="page"' if not active else ""
    bits.append('<a href="/shop/"' + ac + A("ui.all") + ">" + esc(UI["ui.all"]["de"]) + "</a>")
    for c in CATEGORIES:
        is_a = active == c["id"]
        ac = ' aria-current="page"' if is_a else ""
        key = f"cat.{c['id']}.short"
        reg(key, cat_field(c, "short", "en"), cat_field(c, "short", "fr"), cat_field(c, "short", "sw"))
        bits.append(
            '<a href="/shop/kategorie/' + c["id"] + '"' + ac + f' data-i18n="{key}">' + esc(c["short"]) + "</a>"
        )
    use("ui.categories_label")
    return '<nav class="shop-cats" aria-label="Kategorien" data-i18n-aria="ui.categories_label">' + "".join(bits) + "</nav>"


def cover_html(p, lg=False, cls="shop-cover"):
    title = esc(p["title"])
    img_cls = "shop-cover-lg" if lg else "shop-cover"
    if p.get("cover"):
        src = p["coverLg"] if lg and p.get("coverLg") else p["cover"]
        jpg = p.get("coverLgJpg") if lg and p.get("coverLgJpg") else p.get("coverJpg")
        style = (
            "width:220px;max-width:100%;height:auto;display:block;margin-bottom:1.5rem;"
            "border-radius:4px;border:1px solid var(--border);"
            if lg else
            "width:120px;height:auto;display:block;margin-bottom:1.25rem;"
            "border-radius:4px;border:1px solid var(--border);"
        )
        alt_key = f"alt.{p['id']}"
        reg(
            alt_key,
            f"{UI['ui.cover_alt']['en']}{p['title']}",
            f"{UI['ui.cover_alt']['fr']}{p['title']}",
            f"{UI['ui.cover_alt']['sw']}{p['title']}",
        )
        return (
            f'<picture>\n'
            f'                        <source type="image/webp" srcset="{esc(src)}">\n'
            f'                        <img class="{img_cls}" src="{esc(jpg or src)}" alt="Cover: {title}" width="400" height="640" style="{style}" data-i18n-alt="{alt_key}">\n'
            f'                    </picture>'
        )
    return '<span class="project-icon" aria-hidden="true">📖</span>'


def is_live():
    return bool(CAT.get("shopLive"))


def badge(p):
    if p.get("badge"):
        key = f"prod.{p['id']}.badge"
        reg(key, badge_for(p, "en"), badge_for(p, "fr"), badge_for(p, "sw"))
        return f'<span class="shop-muted" data-i18n="{key}">{esc(p["badge"])}</span>'
    return ""


def card(p):
    if p.get("priceCents"):
        pk = price_frag(p)
        price = f'<span class="shop-price" style="color:var(--accent);font-weight:600" data-i18n="{pk}">{euro(p["priceCents"])}</span>'
    else:
        price = (
            '<span class="shop-muted" style="color:var(--text-muted)"'
            + A("ui.at_amazon")
            + ">"
            + esc(UI["ui.at_amazon"]["de"])
            + "</span>"
        )
    words = ""
    if p.get("wordCount"):
        n = p["wordCount"]
        wk = f"card.words.{p['id']}"
        reg(wk, f" · approx. {fmt_int(n, 'en')} words", f" · env. {fmt_int(n, 'fr')} mots", f" · takriban maneno {fmt_int(n, 'sw')}")
        words = f'<span data-i18n="{wk}"> · ca. {fmt_int(n, "de")} Wörter</span>'
    cat = cat_by_id(p["category"])
    shorts = {}
    for lang in ALL_LANGS:
        b = blurb_for(p, lang) or ""
        s = b[:160]
        if len(b) > 160:
            s = s.rsplit(" ", 1)[0] + "…"
        shorts[lang] = s
    if shorts["de"]:
        bk = f"prod.{p['id']}.blurb_short"
        reg(bk, shorts["en"], shorts["fr"], shorts["sw"])
        desc = f'<span data-i18n="{bk}">{esc(shorts["de"])}</span>'
    else:
        sk = f"cat.{cat['id']}.short"
        reg(sk, cat_field(cat, "short", "en"), cat_field(cat, "short", "fr"), cat_field(cat, "short", "sw"))
        desc = f'<span data-i18n="{sk}">{esc(cat["short"])}</span>'
    return (
        f'<div class="project-card">\n'
        f'                        {cover_html(p)}\n'
        f'                        <div class="project-title">{esc(p["title"])}</div>\n'
        f'                        <div class="project-desc">{desc}<br>{price}{words}<br>\n'
        f'                        <a href="/shop/{esc(p["slug"])}" style="color: var(--accent);"' + A("ui.to_book") + ">" + esc(UI["ui.to_book"]["de"]) + "</a></div>\n"
        f'                    </div>'
    )


def section(inner, sid=""):
    id_attr = f' id="{sid}"' if sid else ""
    return (
        f'        <section{id_attr}>\n'
        f'            <div class="container-shifted">\n'
        f'                {inner}\n'
        f'            </div>\n'
        f'        </section>\n'
    )


def schema_product(p):
    if p.get("type") == "collection":
        return ""
    url = f"{BASE}/shop/{p['slug']}"
    img = f"{BASE}{p['coverLg']}" if p.get("coverLg") else f"{BASE}/Salomon.webp"
    if is_live() and p.get("sellable"):
        avail = "https://schema.org/InStock"
    else:
        avail = "https://schema.org/PreOrder"
    offer = None
    if p.get("fulfillment") == "amazon" and p.get("amazonUrl"):
        offer = {
            "@type": "Offer",
            "url": p["amazonUrl"],
            "availability": "https://schema.org/InStock",
            "seller": {"@type": "Organization", "name": "Amazon"},
        }
    elif p.get("priceCents") is not None:
        offer = {
            "@type": "Offer",
            "url": url,
            "priceCurrency": "EUR",
            "price": f"{p['priceCents']/100:.2f}",
            "availability": avail,
            "seller": {"@type": "Person", "name": AUTHOR, "@id": f"{BASE}/#person"},
        }
    book = {
        "@type": "Book",
        "@id": url + "#book",
        "name": p["title"],
        "author": {"@type": "Person", "name": AUTHOR, "@id": f"{BASE}/#person"},
        "inLanguage": book_lang(p),
        "bookFormat": "https://schema.org/EBook",
        "image": img,
        "description": p.get("blurb") or "",
        "url": url,
        "creativeWorkStatus": "Published" if p.get("lektorat") or p.get("fulfillment") == "amazon" else "Draft",
        "additionalProperty": {"@type": "PropertyValue", "name": "KI-Hinweis", "value": "Mit Hilfe von KI erstellt"},
    }
    if p.get("wordCount"):
        book["wordCount"] = p["wordCount"]
    if p.get("amazonAsin"):
        book["isbn"] = p["amazonAsin"]
        book["sameAs"] = p["amazonUrl"]
    product = {
        "@type": "Product",
        "@id": url + "#product",
        "name": p["title"],
        "image": img,
        "description": p.get("blurb") or "",
        "brand": {"@type": "Brand", "name": AUTHOR},
        "author": {"@type": "Person", "name": AUTHOR, "@id": f"{BASE}/#person"},
        "category": cat_by_id(p["category"])["name"],
        "url": url,
    }
    if offer:
        product["offers"] = offer
    data = {"@context": "https://schema.org", "@graph": [book, product]}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>"



# ---------- pages ----------

def page_index():
    tiles = []
    for c in CATEGORIES:
        n = len(products_in(c["id"]))
        label_key = f"tile.label.{c['id']}"
        if n:
            reg(label_key, f"{n} titles", f"{n} titres", f"Vitabu {n}")
            label = f"{n} Titel"
        else:
            use("ui.more_in_prep")
            label_key = "ui.more_in_prep"
            label = UI["ui.more_in_prep"]["de"]
        name_key = f"cat.{c['id']}.name"
        reg(name_key, cat_field(c, "name", "en"), cat_field(c, "name", "fr"), cat_field(c, "name", "sw"))
        desc_key = f"cat.{c['id']}.desc"
        reg(desc_key, cat_field(c, "desc", "en"), cat_field(c, "desc", "fr"), cat_field(c, "desc", "sw"))
        tiles.append(
            '<div class="project-card">\n'
            '                        <div class="project-title"><span data-i18n="' + name_key + '">' + esc(c["name"]) + '</span></div>\n'
            '                        <div class="project-desc"><span data-i18n="' + desc_key + '">' + esc(c["desc"]) + '</span><br>\n'
            '                        <span class="shop-muted" data-i18n="' + label_key + '">' + esc(label) + '</span><br>\n'
            '                        <a href="/shop/kategorie/' + c["id"] + '" style="color: var(--accent);"' + A("ui.to_category") + ">" + esc(UI["ui.to_category"]["de"]) + "</a></div>\n"
            '                    </div>'
        )
    own = [p for p in PRODUCTS if p["fulfillment"] == "own"]
    cards = "\n                    ".join(card(p) for p in own)
    amazon = [p for p in PRODUCTS if p["fulfillment"] == "amazon" and p.get("type") != "collection"]
    acards = "\n                    ".join(card(p) for p in amazon)
    desc = "E-Books von Salomon Owona: Herkunft, Musik, Liebe, E-Commerce, Krypto, Vibe Coding, Geschichte und Afro-Mythologie. Zahlung per Karte (EUR) oder Mobile Money (XAF) – Verkauf startet nach Freigabe."
    schema = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Shop | Salomon Owona",
        "url": f"{BASE}/shop/",
        "isPartOf": {"@type": "WebSite", "name": "Salomon Owona", "url": BASE + "/"},
        "about": {"@type": "Person", "@id": f"{BASE}/#person", "name": AUTHOR},
        "description": desc,
        "inLanguage": "de",
    }
    html = (
        head(
            tmap("Shop | Salomon Owona", "Shop | Salomon Owona", "Boutique | Salomon Owona", "Duka | Salomon Owona"),
            tm("ui.index_desc", de=desc),
            f"{BASE}/shop/",
            page="index",
            schema='<script type="application/ld+json">'
            + json.dumps(schema, ensure_ascii=False)
            + "</script>",
        )
        + header("shop")
        + section(
            test_banner()
            + f'\n                <p class="shop-crumbs"><a href="/de" data-i18n-href="home"{A("ui.home_crumb")}>Start</a> · <span{A("ui.shop")}>Shop</span></p>\n'
            + '                <h1' + A("ui.shop") + ">Shop</h1>\n"
            + '                <p class="bio-text"' + AH("ui.index_intro") + ">" + UI["ui.index_intro"]["de"] + "</p>\n"
            + '                <p class="shop-ai"' + A("ui.ai_own") + ">Alle eigenen Titel: Mit Hilfe von KI erstellt.</p>\n"
            + "                "
            + chips()
        )
        + section(
            '                <h2' + A("ui.categories_h2") + ">Kategorien</h2>\n"
            '                <div class="project-grid">\n                    '
            + "\n                    ".join(tiles)
            + "\n                </div>"
        )
        + section(
            '                <h2' + A("ui.own_titles") + ">Eigene Titel</h2>\n"
            '                <div class="project-grid">\n                    '
            + cards
            + "\n                </div>"
        )
        + section(
            '                <h2' + A("ui.amazon_h2") + ">Afro-Mythologie bei Amazon</h2>\n"
            '                <p class="shop-muted"' + A("ui.amazon_note") + ">Diese Titel haben keine eigene Shop-Datei; der Kauf erfolgt über Amazon.</p>\n"
            '                <div class="project-grid">\n                    '
            + acards
            + "\n                </div>"
        )
        + footer()
    )
    (SHOP / "index.html").write_text(html, encoding="utf-8")


def page_category(c):
    items = products_in(c["id"])
    name_key = f"cat.{c['id']}.name"
    reg(name_key, cat_field(c, "name", "en"), cat_field(c, "name", "fr"), cat_field(c, "name", "sw"))
    desc_key = f"cat.{c['id']}.desc"
    reg(desc_key, cat_field(c, "desc", "en"), cat_field(c, "desc", "fr"), cat_field(c, "desc", "sw"))
    if items:
        body = (
            '<div class="project-grid">\n                    '
            + "\n                    ".join(card(p) for p in items)
            + "\n                </div>"
        )
    else:
        empty_de = (
            "In <strong>" + esc(c["name"]) + "</strong> sind noch keine eigenen Titel im Katalog. "
            "Weitere Bücher sind in Vorbereitung und erscheinen hier, sobald eine lektorierte deutsche Fassung vorliegt."
        )
        empty_key = f"catempty.{c['id']}"
        reg(
            empty_key,
            UI["ui.cat_empty"]["en"].replace("{name}", esc(cat_field(c, "name", "en"))),
            UI["ui.cat_empty"]["fr"].replace("{name}", esc(cat_field(c, "name", "fr"))),
            UI["ui.cat_empty"]["sw"].replace("{name}", esc(cat_field(c, "name", "sw"))),
        )
        body = (
            '<div class="values-box">\n'
            '                    <p data-i18n-html="' + empty_key + '">' + empty_de + "</p>\n"
            "                </div>"
        )
    extra = ""
    if c["id"] == "afro-mythologie":
        extra_de = (
            'Vier Mythologie-Titel sind über Amazon erhältlich: '
            "Horus, Ra, Eshus Algorithmus und Ala. Weitere Bücher auf der "
            '<a href="https://www.amazon.de/s?i=stripbooks&amp;rh=p_27%3ASalomon%2BOwona" rel="noopener noreferrer" target="_blank" style="color: var(--accent);">Autorenseite bei Amazon</a>.'
        )
        reg(
            "ui.afro_extra",
            UI["ui.afro_extra"]["en"],
            UI["ui.afro_extra"]["fr"],
            UI["ui.afro_extra"]["sw"],
        )
        extra = (
            '<p class="shop-muted" style="margin-top:1.5rem" data-i18n-html="ui.afro_extra">'
            + extra_de
            + "</p>"
        )
    desc = c["desc"]
    url = f"{BASE}/shop/kategorie/{c['id']}"
    name_map = {lang: cat_field(c, "name", lang) for lang in ALL_LANGS}
    desc_map = {lang: cat_field(c, "desc", lang) for lang in ALL_LANGS}
    html = (
        head(
            tmap(
                f"{name_map['de']} | Shop | Salomon Owona",
                f"{name_map['en']} | Shop | Salomon Owona",
                f"{name_map['fr']} | Boutique | Salomon Owona",
                f"{name_map['sw']} | Duka | Salomon Owona",
            ),
            desc_map,
            url,
            page=f"kategorie-{c['id']}",
        )
        + header("shop")
        + section(
            test_banner()
            + f'\n                <p class="shop-crumbs"><a href="/de" data-i18n-href="home"{A("ui.home_crumb")}>Start</a> · <a href="/shop/"{A("ui.shop")}>Shop</a> · <span data-i18n="{name_key}">' + esc(c["name"]) + "</span></p>\n"
            + '                <h1 data-i18n="' + name_key + '">'
            + esc(c["name"])
            + "</h1>\n"
            + '                <p class="bio-text" data-i18n="' + desc_key + '">'
            + esc(c["desc"])
            + "</p>\n"
            + "                "
            + chips(c["id"])
            + "\n                "
            + body
            + "\n                "
            + extra
        )
        + footer()
    )
    dest = SHOP / "kategorie" / f"{c['id']}.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html, encoding="utf-8")


def page_product(p):
    if p.get("type") == "collection":
        return
    url = f"{BASE}/shop/{p['slug']}"
    img = f"{BASE}{p['coverLg']}" if p.get("coverLg") else f"{BASE}/Salomon.webp"
    desc_map = {lang: (blurb_for(p, lang) or p["title"])[:300] for lang in ALL_LANGS}
    bl = book_lang(p)
    cat = cat_by_id(p["category"])
    name_key = f"cat.{cat['id']}.name"
    reg(name_key, cat_field(cat, "name", "en"), cat_field(cat, "name", "fr"), cat_field(cat, "name", "sw"))
    toc = ""
    if p.get("chapters"):
        chs = {lang: chapters_for(p, lang) for lang in ALL_LANGS}
        lis = []
        for i, ch in enumerate(p["chapters"]):
            tk = f"prod.{p['id']}.ch.{i}"
            reg(tk, chs["en"][i], chs["fr"][i], chs["sw"][i])
            w = ""
            if ch.get("words"):
                wk = f"chw.{p['id']}.{i}"
                reg(wk, f'{fmt_int(ch["words"], "en")} words', f'{fmt_int(ch["words"], "fr")} mots', f'maneno {fmt_int(ch["words"], "sw")}')
                w = f'<span class="w" data-i18n="{wk}">{fmt_int(ch["words"], "de")} Wörter</span>'
            lis.append(f'<li><span data-i18n="{tk}">{esc(chs["de"][i])}</span>{w}</li>')
        toc = (
            '<h2' + A("ui.contents") + ">Inhalt</h2>\n                <ol class=\"shop-toc\">"
            + "".join(lis)
            + "</ol>"
        )
    notes = []
    if p.get("note"):
        nk = f"prod.{p['id']}.note"
        reg(nk, note_for(p, "en"), note_for(p, "fr"), note_for(p, "sw"))
        notes.append(
            '<div class="values-box shop-draft"><p data-i18n="' + nk + '">' + esc(p["note"]) + "</p></div>"
        )
    if p.get("fulfillment") == "amazon":
        action = (
            f'<a class="contact-btn" href="{esc(p["amazonUrl"])}" rel="noopener noreferrer" target="_blank"'
            + A("ui.view_on_amazon") + ">" + esc(UI["ui.view_on_amazon"]["de"]) + "</a>"
        )
        price = '<p class="shop-muted"' + A("ui.amazon_price_note") + ">Preis und Lieferung bei Amazon.</p>"
    elif p.get("priceCents"):
        wc = ""
        wc_lang = {}
        if p.get("wordCount"):
            n = p["wordCount"]
            wc = f' ca. {fmt_int(n, "de")} Wörter.'
            wc_lang = {
                "en": f' approx. {fmt_int(n, "en")} words.',
                "fr": f' env. {fmt_int(n, "fr")} mots.',
                "sw": f' takriban maneno {fmt_int(n, "sw")}.',
            }
        pl_key = f"prod.{p['id']}.priceline"
        reg(
            pl_key,
            f'E-book (EPUB), {langname(bl, "en")}. Delivery by e-mail after payment.{wc_lang.get("en", "")}',
            f'E-book (EPUB), {langname(bl, "fr")}. Livraison par e-mail après paiement.{wc_lang.get("fr", "")}',
            f'Kitabu cha kielektroniki (EPUB), {langname(bl, "sw")}. Uwasilishaji kwa barua pepe baada ya malipo.{wc_lang.get("sw", "")}',
        )
        pk = price_frag(p)
        price = (
            f'<p class="shop-price" style="font-size:1.3rem;margin:1rem 0 0.4rem" data-i18n="{pk}">{euro(p["priceCents"])}</p>'
            f'<p class="shop-muted" data-i18n="{pl_key}">E-Book (EPUB), {lang_label(p)}. Lieferung per E-Mail nach Zahlung.{wc}</p>'
        )
        if p.get("sellable"):
            note = (
                ""
                if is_live()
                else '<p class="shop-muted"' + A("ui.testmode_note") + ">Im Testmodus wird nichts berechnet.</p>"
            )
            action = (
                f'<button type="button" class="contact-btn" data-add="{esc(p["id"])}"' + A("ui.add_to_cart") + ">" + esc(UI["ui.add_to_cart"]["de"]) + "</button>"
                '<a class="contact-btn" id="after-add" hidden href="/shop/warenkorb"' + A("ui.go_to_cart") + ">" + esc(UI["ui.go_to_cart"]["de"]) + "</a>"
                + note
            )
        else:
            if p.get("badge"):
                bk2 = f"prod.{p['id']}.badge"
                reg(bk2, badge_for(p, "en"), badge_for(p, "fr"), badge_for(p, "sw"))
                coming = f'<p class="shop-muted" data-i18n="{bk2}">{esc(p["badge"])}</p>'
            else:
                coming = '<p class="shop-muted"' + A("ui.coming_soon") + ">Coming soon</p>"
            action = (
                '<button type="button" class="contact-btn" disabled' + A("ui.not_buyable") + ">" + esc(UI["ui.not_buyable"]["de"]) + "</button>"
                + coming
            )
    else:
        action = ""
        price = ""
    words_meta = ""
    words_meta_lang = {}
    if p.get("wordCount"):
        n = p["wordCount"]
        nch = len(p.get("chapters") or [])
        # Wort-für-Wort wie bisher: das replace(",") des Originals macht aus
        # dem Komma nach "Wörter" einen Punkt — DE-Parität geht vor.
        words_meta = f'{n:,} Wörter, {nch} Kapitel'.replace(",", ".")
        words_meta_lang = {
            "en": f'{fmt_int(n, "en")} words, {nch} chapters',
            "fr": f'{fmt_int(n, "fr")} mots, {nch} chapitres',
            "sw": f'Maneno {fmt_int(n, "sw")}, sura {nch}',
        }
    byline_key = f"prod.{p['id']}.byline"
    reg(
        byline_key,
        f"By {AUTHOR}. {words_meta_lang.get('en', '')}",
        f"Par {AUTHOR}. {words_meta_lang.get('fr', '')}",
        f"Na {AUTHOR}. {words_meta_lang.get('sw', '')}",
    )
    blurb_key = f"prod.{p['id']}.blurb"
    reg(blurb_key, blurb_paras_html(p, "en"), blurb_paras_html(p, "fr"), blurb_paras_html(p, "sw"))
    langline_key = f"prod.{p['id']}.langline"
    reg(
        langline_key,
        f'Language: {langname(bl, "en")}. Other languages will only appear once an edited file is available.',
        f"Langue : {langname(bl, 'fr')}. D'autres langues ne paraîtront que lorsqu'un fichier relu sera disponible.",
        f'Lugha: {langname(bl, "sw")}. Lugha nyingine zitaonekana tu mara faili iliyohaririwa itakapopatikana.',
    )
    note_key = f"prod.{p['id']}.langnote"
    reg(
        note_key,
        "" if bl == "en" else f'Please note: this e-book itself is in {langname(bl, "en")}.',
        "" if bl == "fr" else f'Remarque : cet e-book est en {langname(bl, "fr")}.',
        "" if bl == "sw" else f'Tafadhali kumbuka: kitabu hiki kiko kwa {langname(bl, "sw")}.',
    )
    html = (
        head(
            tmap(
                f'{p["title"]} | Shop | Salomon Owona',
                f'{p["title"]} | Shop | Salomon Owona',
                f'{p["title"]} | Boutique | Salomon Owona',
                f'{p["title"]} | Duka | Salomon Owona',
            ),
            desc_map,
            url,
            page=f"produkt-{p['slug']}",
            og_type="book",
            image=img,
            schema=schema_product(p),
        )
        + header("shop")
        + section(
            test_banner()
            + f'\n                <p class="shop-crumbs"><a href="/de" data-i18n-href="home"{A("ui.home_crumb")}>Start</a> · <a href="/shop/"{A("ui.shop")}>Shop</a> · '
            + f'<a href="/shop/kategorie/{p["category"]}" data-i18n="{name_key}">{esc(cat["name"])}</a> · '
            + esc(p["title"])
            + "</p>\n"
            + '                <article>\n'
            + '                    <div class="shop-pdp">\n'
            + f'                        {cover_html(p, lg=True)}\n'
            + "                        <div>\n"
            + f'                            <p class="shop-muted" data-i18n="{name_key}">{esc(cat["name"])}</p>\n'
            + f"                            <h1>{esc(p['title'])}</h1>\n"
            + (
                f'                            <p class="shop-muted" style="font-size:1.05rem;margin-top:-0.3rem">{esc(p["subtitle"])}</p>\n'
                if p.get("subtitle")
                else ""
            )
            + f'                            <p data-i18n="{byline_key}">Von {AUTHOR}. {esc(words_meta)}</p>\n'
            + '                            <span class="shop-ai"' + A("ui.ai_badge") + ">Mit Hilfe von KI erstellt</span>\n"
            + f"                            {price}\n"
            + f"                            {''.join(notes)}\n"
            + f'                            <div class="shop-actions">{action}</div>\n'
            + "                        </div>\n"
            + "                    </div>\n"
            + '                    <h2' + A("ui.about_book") + ">Über dieses Buch</h2>\n"
            + '                    <div data-i18n-html="' + blurb_key + '">' + blurb_paras_html(p, "de") + "</div>\n"
            + f"                    {toc}\n"
            + f'                    <p class="shop-langnote" data-i18n="{note_key}" hidden></p>\n'
            + f'                    <p class="shop-muted" data-i18n="{langline_key}">Sprache: {lang_label(p)}. Weitere Sprachen erscheinen erst, wenn eine lektorierte Datei vorliegt.</p>\n'
            + "                </article>"
        )
        + footer()
    )
    (SHOP / f"{p['slug']}.html").write_text(html, encoding="utf-8")


def page_cart():
    html = (
        head(
            tmap("Warenkorb | Shop | Salomon Owona", "Cart | Shop | Salomon Owona", "Panier | Boutique | Salomon Owona", "Kikapu | Duka | Salomon Owona"),
            tm("ui.cart_desc"),
            f"{BASE}/shop/warenkorb",
            page="warenkorb",
        )
        + header("cart")
        + section(
            test_banner()
            + f'\n                <p class="shop-crumbs"><a href="/shop/"{A("ui.shop")}>Shop</a> · <span{A("ui.cart")}>Warenkorb</span></p>\n'
            + '                <h1' + A("ui.cart") + ">Warenkorb</h1>\n"
            + '                <div id="cart-root"></div>'
            + trust_strip()
        )
        + footer("cart")
    )
    (SHOP / "warenkorb.html").write_text(html, encoding="utf-8")


def page_checkout():
    live = is_live()
    if live:
        agb_de = UI["ui.chk_agb_html"]["de"]
        reg("chk.agb", UI["ui.chk_agb_html"]["en"], UI["ui.chk_agb_html"]["fr"], UI["ui.chk_agb_html"]["sw"])
    else:
        suf = UI["ui.chk_agb_draft_suffix"]
        agb_de = UI["ui.chk_agb_html"]["de"] + suf["de"]
        reg(
            "chk.agb",
            UI["ui.chk_agb_html"]["en"] + suf["en"],
            UI["ui.chk_agb_html"]["fr"] + suf["fr"],
            UI["ui.chk_agb_html"]["sw"] + suf["sw"],
        )
    html = (
        head(
            tmap("Kasse | Shop | Salomon Owona", "Checkout | Shop | Salomon Owona", "Caisse | Boutique | Salomon Owona", "Malipo | Duka | Salomon Owona"),
            tm("ui.checkout_desc_live") if live else tm("ui.checkout_desc_test"),
            f"{BASE}/shop/kasse",
            page="kasse",
        )
        + header("cart")
        + section(
            test_banner()
            + f'\n                <p class="shop-crumbs"><a href="/shop/"{A("ui.shop")}>Shop</a> · <a href="/shop/warenkorb"{A("ui.cart")}>Warenkorb</a> · <span{A("ui.checkout")}>Kasse</span></p>\n'
            + '                <h1' + A("ui.checkout") + ">Kasse</h1>\n"
            + (
                '                <p class="bio-text"' + A("ui.pay_intro_live") + ">Zahlung: Karte über Stripe in Euro oder MTN Mobile Money / Orange Money über NotchPay in CFA-Franc (XAF).</p>\n"
                if live
                else '                <p class="bio-text"' + A("ui.pay_intro_test") + ">Zahlung wie im Shop von Owona Media: Karte über Stripe in Euro oder MTN Mobile Money / Orange Money über NotchPay in CFA-Franc (XAF). Im Testmodus wird der Ablauf nur simuliert.</p>\n"
            )
            + '                <div id="checkout-summary"></div>\n'
            + '                <form id="checkout-form" class="shop-form" novalidate>\n'
            + '                    <div class="shop-form-row">\n'
            + '                        <div><label for="firstName"' + A("ui.first_name") + '>Vorname</label><input id="firstName" name="firstName" type="text" autocomplete="given-name" required></div>\n'
            + '                        <div><label for="lastName"' + A("ui.last_name") + '>Nachname</label><input id="lastName" name="lastName" type="text" autocomplete="family-name" required></div>\n'
            + "                    </div>\n"
            + '                    <div><label for="email"' + A("ui.email_label") + '>E-Mail (für den Download-Link)</label><input id="email" name="email" type="email" autocomplete="email" required></div>\n'
            + '                    <div><label for="phone"' + A("ui.phone_label") + '>Telefon (nötig für Mobile Money)</label><input id="phone" name="phone" type="tel" autocomplete="tel"></div>\n'
            + '                    <fieldset class="shop-pay">\n'
            + '                        <legend' + A("ui.pay_legend") + ">Zahlungsart</legend>\n"
            + '                        <label class="shop-pay-opt"><input type="radio" name="pay" value="stripe" checked> <span' + A("ui.pay_card") + ">Karte über Stripe (Euro)</span></label>\n"
            + '                        <label class="shop-pay-opt"><input type="radio" name="pay" value="momo" id="pay-momo"> <span' + A("ui.pay_momo") + ">MTN / Orange Money über NotchPay (XAF)</span></label>\n"
            + '                        <div id="momo-extra" hidden>\n'
            + '                            <label for="channel"' + A("ui.channel_label") + '>Netzwerk</label>\n'
            + '                            <select id="channel" name="channel">\n'
            + '                                <option value="cm.mobile"' + A("ui.channel_any") + ">MTN oder Orange</option>\n"
            + '                                <option value="cm.mtn">MTN Mobile Money</option>\n'
            + '                                <option value="cm.orange">Orange Money</option>\n'
            + "                            </select>\n"
            + "                        </div>\n"
            + "                    </fieldset>\n"
            + '                    <div class="shop-checks">\n'
            + '                        <label><input type="checkbox" name="agb" required> <span data-i18n-html="chk.agb">' + agb_de + "</span></label>\n"
            + '                        <label><input type="checkbox" name="privacy" required> <span' + AH("ui.chk_privacy_html") + ">" + UI["ui.chk_privacy_html"]["de"] + "</span></label>\n"
            + '                        <label><input type="checkbox" name="widerruf" required> <span' + AH("ui.chk_widerruf_html") + ">" + UI["ui.chk_widerruf_html"]["de"] + "</span></label>\n"
            + "                    </div>\n"
            + '                    <p class="shop-err" data-error></p>\n'
            + (
                '                    <button class="contact-btn" type="submit"' + A("ui.submit_live") + ">Zahlungspflichtig bestellen</button>\n"
                if live
                else '                    <button class="contact-btn" type="submit"' + A("ui.submit_test") + ">Testkauf simulieren</button>\n"
                  + '                    <p class="shop-muted"' + A("ui.submit_test_note") + ">Es wird keine Zahlung ausgeführt. Der echte Verkauf bleibt ausgeschaltet, bis der Shop freigegeben ist und die Zahlungswege auf dem Server für diese Marke eingerichtet sind.</p>\n"
            )
            + "                </form>"
            + trust_strip()
        )
        + footer("cart")
    )
    (SHOP / "kasse.html").write_text(html, encoding="utf-8")


def page_thanks():
    live = is_live()
    html = (
        head(
            tmap("Danke | Shop | Salomon Owona", "Thank you | Shop | Salomon Owona", "Merci | Boutique | Salomon Owona", "Asante | Duka | Salomon Owona"),
            tm("ui.thanks_desc_live") if live else tm("ui.thanks_desc_test"),
            f"{BASE}/shop/danke",
            page="danke",
        )
        + header("shop")
        + section(
            test_banner()
            + (
                '\n                <h1' + A("ui.thanks_h1_live") + ">Danke für deine Bestellung</h1>\n"
                + '                <p' + AH("ui.thanks_text_live") + ">" + UI["ui.thanks_text_live"]["de"] + "</p>\n"
                if live
                else "\n                <h1" + A("ui.thanks_h1_test") + ">Testkauf abgeschlossen</h1>\n"
                + '                <p' + AH("ui.thanks_text_test") + ">" + UI["ui.thanks_text_test"]["de"] + "</p>\n"
                + '                <p' + A("ui.thanks_text_test2") + ">" + UI["ui.thanks_text_test2"]["de"] + "</p>\n"
            )
            + '                <div class="shop-actions"><a class="contact-btn" href="/shop/"' + A("ui.back_to_shop") + ">Zurück zum Shop</a></div>"
        )
        + footer()
    )
    (SHOP / "danke.html").write_text(html, encoding="utf-8")


AGB = r'''<h1>Allgemeine Geschäftsbedingungen</h1>
<div class="draft-banner">Stand: 12. November 2026. Text nach dem Vorbild der Texte auf owona.de, vom Anbieter zur Verwendung im Shop freigegeben. Kein Rechtsrat.</div>
<p>Stand: 12. November 2026. Anbieter im rechtlichen Sinn (nur in diesem Rechtstext): Salomon Firmin Owona, Ahornstrasse 52, 68542 Heddesheim, Deutschland, E-Mail: salomon@owona.de (öffentlich: Salomon Owona). Der Shop auf salomonowona.com verkauft digitale E-Books.</p>
<h2>1. Geltungsbereich</h2>
<p>Diese AGB gelten für den Erwerb digitaler Inhalte (E-Books im Format EPUB) über den Shop unter salomonowona.com. Abweichende Bedingungen des Kunden gelten nicht.</p>
<h2>2. Vertragsschluss</h2>
<p>Die Darstellung der Titel ist unverbindlich. Mit dem Absenden der Bestellung gibt der Kunde ein Angebot ab. Der Vertrag kommt zustande, wenn die Zahlung erfolgreich bestätigt ist und der Kunde eine Bestätigung per E-Mail erhält.</p>
<h2>3. Preise und Zahlung</h2>
<p>Preise verstehen sich in Euro inklusive der gesetzlichen Umsatzsteuer, soweit diese anfällt, und werden an der Kasse ausgewiesen. Zusätzlich kann per NotchPay mit MTN Mobile Money oder Orange Money in CFA-Franc (XAF) gezahlt werden; der Umrechnungskurs entspricht dem im Shop von Owona Media verwendeten Kurs und wird an der Kasse als Schätzung angezeigt. Karten- und ähnliche Zahlungen laufen über Stripe. Es gelten die Bedingungen der jeweiligen Zahlungsanbieter.</p>
<h2>4. Lieferung digitaler Inhalte</h2>
<p>Nach Zahlungseingang erhält der Kunde einen zeitlich begrenzten Download-Link per E-Mail an die angegebene Adresse. Es erfolgt keine Lieferung auf einem körperlichen Datenträger.</p>
<h2>5. Nutzungsrecht</h2>
<p>Der Kunde erhält ein einfaches, nicht übertragbares Recht, das E-Book für den eigenen persönlichen Gebrauch zu nutzen. Weitergabe, öffentliche Zugänglichmachung oder Bearbeitung sind nicht gestattet, soweit nicht gesetzlich erlaubt (z. B. nach UrhG).</p>
<h2>6. Widerrufsrecht</h2>
<p>Für digitale Inhalte gelten die gesetzlichen Widerrufsregeln sowie die in der Widerrufsbelehrung beschriebene Ausnahme, wenn der Kunde ausdrücklich zustimmt, dass mit der Erfüllung vor Fristablauf begonnen wird, und bestätigt, dass er sein Widerrufsrecht mit Beginn der Erfüllung verliert. Siehe <a href="/shop/widerruf">Widerrufsbelehrung</a>.</p>
<h2>7. KI-Hinweis</h2>
<p>Die angebotenen eigenen Titel sind mit Hilfe von KI erstellt. Der Hinweis steht auf den Produktseiten.</p>
<h2>8. Haftung</h2>
<p>Für Vorsatz und grobe Fahrlässigkeit sowie bei Verletzung von Leben, Körper und Gesundheit gilt die gesetzliche Haftung. Bei leichter Fahrlässigkeit wird nur für die Verletzung wesentlicher Vertragspflichten gehaftet, begrenzt auf den vorhersehbaren, vertragstypischen Schaden. Die Haftung nach dem Produkthaftungsgesetz bleibt unberührt.</p>
<h2>9. Schlussbestimmungen</h2>
<p>Es gilt das Recht der Bundesrepublik Deutschland unter Ausschluss des UN-Kaufrechts. Ist der Kunde Verbraucher, bleiben zwingende Schutzvorschriften des Staates seines gewöhnlichen Aufenthalts unberührt. Sollten einzelne Klauseln unwirksam sein, bleibt der übrige Vertrag wirksam.</p>
'''

WIDERRUF = r'''<h1>Widerrufsbelehrung</h1>
<div class="draft-banner">Stand: 12. November 2026. Text nach dem Vorbild der Texte auf owona.de, vom Anbieter zur Verwendung im Shop freigegeben. Kein Rechtsrat.</div>
<p>Stand: 12. November 2026. Unternehmer: Salomon Firmin Owona, Ahornstrasse 52, 68542 Heddesheim, Deutschland, salomon@owona.de.</p>
<h2>Widerrufsrecht</h2>
<p>Sie haben das Recht, binnen vierzehn Tagen ohne Angabe von Gründen diesen Vertrag zu widerrufen. Die Widerrufsfrist beträgt vierzehn Tage ab dem Tag des Vertragsschlusses.</p>
<p>Um Ihr Widerrufsrecht auszuüben, müssen Sie uns (Salomon Firmin Owona, Ahornstrasse 52, 68542 Heddesheim, salomon@owona.de) mittels einer eindeutigen Erklärung (z. B. ein Brief oder eine E-Mail) über Ihren Entschluss informieren, diesen Vertrag zu widerrufen. Zur Wahrung der Frist reicht die rechtzeitige Absendung.</p>
<h2>Folgen des Widerrufs</h2>
<p>Wenn Sie diesen Vertrag widerrufen, haben wir Ihnen alle Zahlungen, die wir von Ihnen erhalten haben, unverzüglich und spätestens binnen vierzehn Tagen ab dem Tag zurückzuzahlen, an dem die Mitteilung über Ihren Widerruf bei uns eingegangen ist. Für die Rückzahlung verwenden wir dasselbe Zahlungsmittel, das Sie bei der ursprünglichen Transaktion eingesetzt haben, es sei denn, mit Ihnen wurde ausdrücklich etwas anderes vereinbart; es entstehen Ihnen wegen dieser Rückzahlung keine Entgelte.</p>
<h2>Besondere Hinweise für digitale Inhalte</h2>
<p>Das Widerrufsrecht erlischt bei einem Vertrag über die Lieferung von digitalen Inhalten, die nicht auf einem körperlichen Datenträger geliefert werden, wenn der Unternehmer mit der Erfüllung des Vertrags begonnen hat, nachdem der Verbraucher</p>
<ol>
  <li>ausdrücklich zugestimmt hat, dass der Unternehmer mit der Erfüllung des Vertrags vor Ablauf der Widerrufsfrist beginnt, und</li>
  <li>seine Kenntnis davon bestätigt hat, dass er durch seine Zustimmung mit Beginn der Erfüllung des Vertrags sein Widerrufsrecht verliert.</li>
</ol>
<p>An der Kasse wird diese Zustimmung und Bestätigung eingeholt, bevor ein E-Book bereitgestellt wird. Ohne sie wird – nach Freigabe des Shops – nicht vor Ablauf der Frist geliefert.</p>
<p>Muster-Widerrufsformular: An Salomon Firmin Owona, Ahornstrasse 52, 68542 Heddesheim, salomon@owona.de. Hiermit widerrufe(n) ich/wir den von mir/uns abgeschlossenen Vertrag über den Kauf der folgenden digitalen Inhalte: … Bestellt am … / Name / Anschrift / Datum / Unterschrift (nur bei Mitteilung auf Papier).</p>
'''


def legal_page(slug, which, title, body, desc):
    body = body.replace('class="draft-banner"', 'class="values-box shop-draft"')
    tkey = f"ui.{which}_title"
    html = (
        head(
            tmap(
                f"{title} | Shop | Salomon Owona",
                f"{UI[tkey]['en']} | Shop | Salomon Owona",
                f"{UI[tkey]['fr']} | Boutique | Salomon Owona",
                f"{UI[tkey]['sw']} | Duka | Salomon Owona",
            ),
            tm(f"ui.{which}_desc", de=desc),
            f"{BASE}/shop/{slug}",
            page=which,
        )
        + header("shop")
        + section(
            '<p class="shop-crumbs"><a href="/shop/"' + A("ui.shop") + ">Shop</a> · "
            + "<span" + A(tkey) + ">" + esc(title) + "</span>"
            + '</p>\n                <div data-i18n-html="legal.' + which + '">'
            + body
            + "</div>"
        )
        + footer()
    )
    (SHOP / f"{slug}.html").write_text(html, encoding="utf-8")


def write_i18n_js():
    """shop/i18n.js schreiben und jeden benutzten Schlüssel gegenprüfen."""
    data = {}
    for lang in ALL_LANGS:
        d = {k: v[lang] for k, v in UI.items()}
        if lang != "de":
            d.update(FRAG[lang])
        data[lang] = d
    used = set()
    for f in SHOP.rglob("*.html"):
        t = f.read_text(encoding="utf-8")
        used |= set(re.findall(r'data-i18n(?:-html|-aria|-ph|-alt)?="([^"]+)"', t))
    missing = []
    for key in sorted(used):
        for lang in LANGS:
            if key not in data[lang]:
                missing.append(f"{key} [{lang}]")
    if missing:
        raise RuntimeError("i18n-Schlüssel ohne Übersetzung: " + ", ".join(missing))
    js = "window.SO_I18N=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (SHOP / "i18n.js").write_text(js, encoding="utf-8")
    print(f"i18n.js: {len(used)} Schlüssel in den Seiten, alle in en/fr/sw vorhanden")


FEATURED_SLUGS = [
    "vibe-coding-saas",
    "psychologie-e-commerce",
    "erziehung-im-wandel",
    "amazon-horus",
]


def featured_book_cards():
    cards = []
    for slug in FEATURED_SLUGS:
        try:
            p = product(slug)
        except StopIteration:
            continue
        cards.append(card(p))
    return "\n                    ".join(cards)


BUECHER = {
    "de.html": {
        "nav_after": '<a href="#projects">Projekte</a>',
        "nav_insert": '<a href="#projects">Projekte</a>\n            <a href="#buecher">Bücher</a>',
        "comment": "        <!-- 5b. Bücher -->",
        "h2": "Bücher",
        "lead": "E-Books von Salomon Owona – auf Deutsch, im gleichen Haus wie diese Seite. Der Shop ist angelegt, verkauft aber noch nicht.",
        "cta": "Zum Shop",
        "cta_href": "/shop/",
        "contact_comment": "        <!-- 6. Kontakt -->",
    },
    "en.html": {
        "nav_after": '<a href="#projects">Projects</a>',
        "nav_insert": '<a href="#projects">Projects</a>\n                    <a href="#buecher">Books</a>',
        "comment": "        <!-- 5b. Books -->",
        "h2": "Books",
        "lead": "E-books by Salomon Owona. The books are in German; the shop itself also speaks English, French and Swahili.",
        "cta": "To the shop",
        "cta_href": "/shop/?lang=en",
        "contact_comment": "        <!-- 6. Contact -->",
    },
    "fr.html": {
        "nav_after": '<a href="#projects">Projets</a>',
        "nav_insert": '<a href="#projects">Projets</a>\n                    <a href="#buecher">Livres</a>',
        "comment": "        <!-- 5b. Livres -->",
        "h2": "Livres",
        "lead": "Livres numériques de Salomon Owona. Les livres sont en allemand ; la boutique parle aussi français, anglais et swahili.",
        "cta": "Vers la boutique",
        "cta_href": "/shop/?lang=fr",
        "contact_comment": "        <!-- 6. Contact -->",
    },
    "index.html": {
        "nav_after": '<a href="#projects">Miradi</a>',
        "nav_insert": '<a href="#projects">Miradi</a>\n            <a href="#buecher">Vitabu</a>',
        "comment": "        <!-- 5b. Vitabu -->",
        "h2": "Vitabu",
        "lead": "Vitabu vya kielektroniki vya Salomon Owona. Vitabu ni kwa Kijerumani; duka linazungumza pia Kiswahili, Kiingereza na Kifaransa.",
        "cta": "Nenda dukani",
        "cta_href": "/shop/?lang=sw",
        "contact_comment": "        <!-- 6. Kontakt -->",
    },
    "sw.html": {
        "nav_after": '<a href="#projects">Miradi</a>',
        "nav_insert": '<a href="#projects">Miradi</a>\n            <a href="#buecher">Vitabu</a>',
        "comment": "        <!-- 5b. Vitabu -->",
        "h2": "Vitabu",
        "lead": "Vitabu vya kielektroniki vya Salomon Owona. Vitabu ni kwa Kijerumani; duka linazungumza pia Kiswahili, Kiingereza na Kifaransa.",
        "cta": "Nenda dukani",
        "cta_href": "/shop/?lang=sw",
        "contact_comment": "        <!-- 6. Kontakt -->",
    },
}


def patch_buecher_section():
    """Add a Bücher/Books section on every language home page, matching #projects."""
    cards = featured_book_cards()
    page_lang = {"de.html": "de", "en.html": "en", "fr.html": "fr", "index.html": "sw", "sw.html": "sw"}
    for name, cfg in BUECHER.items():
        lang = page_lang.get(name, "de")
        if lang != "de":
            # Karten-Links in die Sprachfassung des Shops zeigen lassen.
            cards = re.sub(
                r'href="/shop/([a-z0-9-]+)"',
                lambda m: f'href="/shop/{m.group(1)}?lang={lang}"',
                featured_book_cards(),
            )
        else:
            cards = featured_book_cards()
        path = ROOT / name
        if not path.exists():
            continue
        t = path.read_text(encoding="utf-8")
        # sidebar link (idempotent — inspect the HTML nav, not the CSS class)
        if 'href="#buecher"' not in _sidebar_html(t):
            if cfg["nav_after"] in _sidebar_html(t):
                # replace only inside the nav
                nav = _sidebar_html(t)
                t = t.replace(nav, nav.replace(cfg["nav_after"], cfg["nav_insert"], 1), 1)
        block = (
                cfg["comment"] + "\n"
                '        <section id="buecher">\n'
                '            <div class="container-shifted">\n'
                f'                <h2>{cfg["h2"]}</h2>\n'
                f'                <p class="bio-text">{cfg["lead"]}</p>\n'
                '                <div class="project-grid">\n'
                f"                    {cards}\n"
                "                </div>\n"
                f'                <a href="{cfg.get("cta_href", "/shop/")}" class="contact-btn">{cfg["cta"]}</a>\n'
                "            </div>\n"
                "        </section>\n\n"
            )
        if 'id="buecher"' in t:
            t = re.sub(
                r'(?:        <!-- 5b\.[^>]*-->\n)?        <section id="buecher">[\s\S]*?</section>\n\n',
                block,
                t,
                count=1,
            )
        else:
            marker = cfg["contact_comment"] + "\n        <section id=\"contact\">"
            alt = "        <section id=\"contact\">"
            if marker in t:
                t = t.replace(marker, block + marker, 1)
            elif alt in t:
                t = t.replace(alt, block + alt, 1)
            else:
                raise RuntimeError(f"cannot insert Bücher section into {name}")
        path.write_text(t, encoding="utf-8")



def _sidebar_html(t):
    m = re.search(r'<nav class="sidebar-nav">[\s\S]*?</nav>', t)
    return m.group(0) if m else ""


def _dedupe_sidebar_shop(t):
    def repl(m):
        block = m.group(0)
        prev = None
        while prev != block:
            prev = block
            block = re.sub(
                r'(<a href="[^"]+"[^>]*>[^<]*</a>)\s*\n\s*\1',
                r'\1',
                block,
            )
        return block
    return re.sub(r'<nav class="sidebar-nav">[\s\S]*?</nav>', repl, t, count=1)


def patch_site():
    """Add Shop links to existing language pages and footers; update sitemap, robots, llms, vercel, datenschutz."""
    # language sidebars
    replacements = [
        (ROOT / "de.html", '<a href="#contact">Kontakt</a>',
         '<a href="#contact">Kontakt</a>\n            <a href="/shop/">Shop</a>'),
        (ROOT / "en.html", '<a href="#contact">Contact</a>',
         '<a href="#contact">Contact</a>\n            <a href="/shop/">Shop (German)</a>'),
        (ROOT / "fr.html", '<a href="#contact">Contact</a>',
         '<a href="#contact">Contact</a>\n            <a href="/shop/">Boutique (en allemand)</a>'),
        (ROOT / "index.html", None, None),  # sw - detect
        (ROOT / "sw.html", None, None),
    ]
    for path, old, new in replacements:
        if not path.exists():
            continue
        t = path.read_text(encoding="utf-8")
        if old and old in t and 'href="/shop/' not in _sidebar_html(t):
            t = t.replace(old, new, 1)
        # sw homepage
        if path.name in ("index.html", "sw.html"):
            t2 = t
            # typical sw contact link
            for cand in ('<a href="#contact">Mawasiliano</a>', '<a href="#contact">Kontakt</a>', '<a href="#contact">Contact</a>'):
                if cand in t2 and 'href="/shop/' not in _sidebar_html(t2):
                    t2 = t2.replace(cand, cand + '\n            <a href="/shop/">Duka (Kidachi)</a>', 1)
                    break
            t = t2
        # footer legal-links
        if 'href="/shop/' not in t[t.find("legal-links"):t.find("legal-links")+400] if "legal-links" in t else True:
            t = t.replace(
                '<a href="/impressum" style="color:var(--accent);">Impressum</a>',
                '<a href="/shop/" style="color:var(--accent);">Shop</a>\n                    <a href="/impressum" style="color:var(--accent);">Impressum</a>',
                1,
            )
            # EN/FR variants of footer
            t = t.replace(
                '<a href="/impressum"',
                '<a href="/shop/" style="color:var(--accent);">Shop</a>\n                    <a href="/impressum"',
                1,
            ) if 'href="/shop/' not in t and '<a href="/impressum"' in t else t
        path.write_text(t, encoding="utf-8")

    # Avoid double shop links from the two replace attempts - clean later if needed

    # datenschutz: insert section before "Ihre Rechte" or "Aktualität"
    ds = ROOT / "datenschutz.html"
    t = ds.read_text(encoding="utf-8")
    if "Stripe" not in t:
        section = """
        <div class="draft-banner" style="border:1px dashed #e07a5f;background:rgba(224,122,95,0.08);color:#f0c8bc;padding:0.85rem 1rem;border-radius:8px;margin:1rem 0;">
            Abschnitt zum Shop auf salomonowona.com, Stand 12. November 2026.
        </div>
        <h2>7a. Shop, Stripe und NotchPay</h2>
        <p>Wenn Sie im Shop ein E-Book bestellen, verarbeiten wir die von Ihnen angegebenen Daten (Name, E-Mail, gegebenenfalls Telefonnummer und Anschrift) zur Vertragserfüllung (Art. 6 Abs. 1 lit. b DSGVO), zur Lieferung des Download-Links und zur gesetzlichen Aufbewahrung von Rechnungen (Art. 6 Abs. 1 lit. c DSGVO).</p>
        <ul>
            <li><strong style="color:var(--text-main)">Stripe</strong> – Zahlungen mit Karte in Euro. Stripe ist ein Zahlungsdienstleister (Stripe Payments Europe, soweit anwendbar, mit möglichen Übermittlungen in die USA auf Grundlage geeigneter Garantien, etwa Standardvertragsklauseln bzw. EU-US Data Privacy Framework). Es gelten die Hinweise von <a href="https://stripe.com/privacy" target="_blank" rel="noopener noreferrer">Stripe</a>.</li>
            <li><strong style="color:var(--text-main)">NotchPay</strong> – Zahlungen mit MTN Mobile Money und Orange Money in CFA-Franc (XAF). Dabei werden Zahlungs- und Kontaktdaten an NotchPay übermittelt. Es gelten die Hinweise des Anbieters.</li>
        </ul>
"""
        t = t.replace("<h2>7. Ihre Rechte</h2>", section + "\n        <h2>7. Ihre Rechte</h2>", 1)
        t = t.replace("Stand dieser Hinweise: 20. Oktober 2026.", "Stand dieser Hinweise: 12. November 2026.", 1)
        ds.write_text(t, encoding="utf-8")

    # sitemap
    sm = ROOT / "sitemap.xml"
    xml = sm.read_text(encoding="utf-8")
    urls = [
        f"{BASE}/shop/",
        f"{BASE}/shop/warenkorb",
        f"{BASE}/shop/kasse",
        f"{BASE}/shop/agb",
        f"{BASE}/shop/widerruf",
    ]
    for c in CATEGORIES:
        urls.append(f"{BASE}/shop/kategorie/{c['id']}")
    for p in PRODUCTS:
        if p.get("type") != "collection":
            urls.append(f"{BASE}/shop/{p['slug']}")
    # rebuild keep existing, append shop if missing
    for u in urls:
        if f"<loc>{u}</loc>" not in xml:
            xml = xml.replace("</urlset>", f"  <url><loc>{u}</loc></url>\n</urlset>")
    sm.write_text(xml, encoding="utf-8")

    # llms.txt
    ll = ROOT / "llms.txt"
    t = ll.read_text(encoding="utf-8")
    if "/shop/" not in t:
        t += """
## Shop

E-Book-Shop von Salomon Owona. Zahlung wie im Shop von Owona Media: Stripe (Euro) und NotchPay / MTN / Orange Money (XAF). Kaufbar sind derzeit die lektorierten Titel 197–204. 205, 235 und 236 sind sichtbar, aber noch nicht kaufbar. Die fünf Titel des Owona-Media-Shops (230–234) und CSEB-Titel sind hier nicht enthalten.

- [Shop](https://salomonowona.com/shop/)
- [AGB](https://salomonowona.com/shop/agb)
- [Widerruf](https://salomonowona.com/shop/widerruf)
"""
        for c in CATEGORIES:
            t += f"- [{c['name']}](https://salomonowona.com/shop/kategorie/{c['id']})\n"
        for p in PRODUCTS:
            if p.get("type") != "collection":
                t += f"- [{p['title']}](https://salomonowona.com/shop/{p['slug']})\n"
        ll.write_text(t, encoding="utf-8")

    # vercel.json: rewrites + CSP connect-src
    import json as _json
    vpath = ROOT / "vercel.json"
    v = _json.loads(vpath.read_text(encoding="utf-8"))
    new_rewrites = [
        {"source": "/shop", "destination": "/shop/index.html"},
        {"source": "/shop/", "destination": "/shop/index.html"},
        {"source": "/shop/warenkorb", "destination": "/shop/warenkorb.html"},
        {"source": "/shop/warenkorb/", "destination": "/shop/warenkorb.html"},
        {"source": "/shop/kasse", "destination": "/shop/kasse.html"},
        {"source": "/shop/kasse/", "destination": "/shop/kasse.html"},
        {"source": "/shop/danke", "destination": "/shop/danke.html"},
        {"source": "/shop/danke/", "destination": "/shop/danke.html"},
        {"source": "/shop/agb", "destination": "/shop/agb.html"},
        {"source": "/shop/agb/", "destination": "/shop/agb.html"},
        {"source": "/shop/widerruf", "destination": "/shop/widerruf.html"},
        {"source": "/shop/widerruf/", "destination": "/shop/widerruf.html"},
    ]
    for c in CATEGORIES:
        new_rewrites.append({"source": f"/shop/kategorie/{c['id']}", "destination": f"/shop/kategorie/{c['id']}.html"})
        new_rewrites.append({"source": f"/shop/kategorie/{c['id']}/", "destination": f"/shop/kategorie/{c['id']}.html"})
    for p in PRODUCTS:
        if p.get("type") == "collection":
            continue
        new_rewrites.append({"source": f"/shop/{p['slug']}", "destination": f"/shop/{p['slug']}.html"})
        new_rewrites.append({"source": f"/shop/{p['slug']}/", "destination": f"/shop/{p['slug']}.html"})
    existing_src = {r["source"] for r in v.get("rewrites", [])}
    for r in new_rewrites:
        if r["source"] not in existing_src:
            v.setdefault("rewrites", []).append(r)
            existing_src.add(r["source"])
    # CSP
    for block in v.get("headers", []):
        for h in block.get("headers", []):
            if h.get("key") == "Content-Security-Policy":
                val = h["value"]
                for src in ("https://owona.de", "https://api.owonamedia.de"):
                    if src not in val:
                        val = val.replace(
                            "connect-src 'self' https://radio.owonamedia.de https://stats.owona.de",
                            "connect-src 'self' https://radio.owonamedia.de https://stats.owona.de " + src,
                        )
                h["value"] = val
    vpath.write_text(_json.dumps(v, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    patch_buecher_section()


def main():
    page_index()
    for c in CATEGORIES:
        page_category(c)
    for p in PRODUCTS:
        page_product(p)
    page_cart()
    page_checkout()
    page_thanks()
    legal_page("agb", "agb", "AGB", AGB, "Allgemeine Geschäftsbedingungen des Shops von Salomon Owona.")
    legal_page("widerruf", "widerruf", "Widerrufsbelehrung", WIDERRUF, "Widerrufsbelehrung für digitale Inhalte im Shop von Salomon Owona.")
    write_i18n_js()
    patch_site()
    print("generated shop pages ok")


if __name__ == "__main__":
    main()
