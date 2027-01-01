/* Salomon Owona Shop – Sprachschicht (EN/FR/SW), Mechanik wie /weltlage/.
 * Die Seiten werden deutsch erzeugt (Standard). Diese Schicht löst die
 * Sprache des Besuchers auf (?lang= > localStorage > de), tauscht Gerüst
 * (header/nav/footer aus den <template>-Blöcken des Generators) und alle
 * data-i18n-Texte gegen window.SO_I18N und schreibt die Wahl in URL +
 * localStorage. shop.js nutzt SO_T/SO_URL/SO_LOCALIZE für seine Teile. */
(function () {
  var LANGS = ["de", "en", "fr", "sw"];
  var KEY = "so-shop-lang";

  function resolve() {
    var q = null;
    try {
      q = new URLSearchParams(location.search).get("lang");
    } catch (e) {}
    if (q && LANGS.indexOf(q) >= 0) return q;
    try {
      var s = localStorage.getItem(KEY);
      if (s && LANGS.indexOf(s) >= 0) return s;
    } catch (e) {}
    return "de";
  }

  var lang = resolve();
  window.SO_LANG = lang;
  try {
    localStorage.setItem(KEY, lang);
  } catch (e) {}

  var D = window.SO_I18N || {};
  window.SO_T = function (key) {
    var d = D[lang] || {};
    if (Object.prototype.hasOwnProperty.call(d, key)) return d[key];
    var dd = D.de || {};
    if (Object.prototype.hasOwnProperty.call(dd, key)) return dd[key];
    return key;
  };

  window.SO_URL = function (path) {
    if (lang === "de") return path;
    if (path.indexOf("/shop") !== 0) return path;
    return path + (path.indexOf("?") >= 0 ? "&" : "?") + "lang=" + lang;
  };

  function homePath() {
    return lang === "sw" ? "/" : "/" + lang;
  }

  function setText(el, key, html) {
    var v = window.SO_T(key);
    if (v === key) return; // kein Satz vorhanden: deutschen Stand lassen
    if (v === "") {
      el.hidden = true;
      return;
    }
    el.hidden = false;
    if (html) el.innerHTML = v;
    else el.textContent = v;
  }

  function applyTexts(root) {
    root.querySelectorAll("[data-i18n]").forEach(function (el) {
      setText(el, el.getAttribute("data-i18n"), false);
    });
    root.querySelectorAll("[data-i18n-html]").forEach(function (el) {
      setText(el, el.getAttribute("data-i18n-html"), true);
    });
    root.querySelectorAll("[data-i18n-aria]").forEach(function (el) {
      var v = window.SO_T(el.getAttribute("data-i18n-aria"));
      if (v && v !== el.getAttribute("data-i18n-aria")) el.setAttribute("aria-label", v);
    });
    root.querySelectorAll("[data-i18n-ph]").forEach(function (el) {
      var v = window.SO_T(el.getAttribute("data-i18n-ph"));
      if (v && v !== el.getAttribute("data-i18n-ph")) el.setAttribute("placeholder", v);
    });
    root.querySelectorAll("[data-i18n-alt]").forEach(function (el) {
      var v = window.SO_T(el.getAttribute("data-i18n-alt"));
      if (v && v !== el.getAttribute("data-i18n-alt")) el.setAttribute("alt", v);
    });
  }

  function rewriteLinks(root) {
    if (lang === "de") return;
    root.querySelectorAll('a[href^="/shop"]').forEach(function (a) {
      var href = a.getAttribute("href");
      if (href.indexOf("lang=") < 0) a.setAttribute("href", window.SO_URL(href));
    });
    root.querySelectorAll("[data-i18n-href='home']").forEach(function (a) {
      a.setAttribute("href", homePath());
    });
  }

  window.SO_LOCALIZE = function (root) {
    var r = root || document;
    applyTexts(r);
    rewriteLinks(r);
  };

  function swapChrome() {
    ["header", "nav", "footer"].forEach(function (part) {
      var tpl = document.querySelector(
        'template[data-shell="' + part + '"][data-lang="' + lang + '"]'
      );
      if (!tpl) return;
      var frag = tpl.content;
      var targets = {
        header: "header.site-header, header",
        nav: "#sidebar",
        footer: "footer.site-footer, footer",
      };
      var cur = document.querySelector(targets[part]);
      if (!cur) return;
      // Baustein aus dem Template klonen: header/nav/footer sind die ersten
      // Element-Knoten; nav steckt in <div class="sidebar" id="sidebar">.
      var node = null;
      for (var i = 0; i < frag.children.length; i++) {
        var c = frag.children[i];
        if (part === "header" && c.tagName === "HEADER") node = c;
        if (part === "nav" && c.id === "sidebar") node = c;
        if (part === "footer" && c.tagName === "FOOTER") node = c;
      }
      if (node) cur.replaceWith(document.importNode(node, true));
    });
    // Overlay gehört zum Sidebar-Block der Quelle; falls doppelt, altes entfernen.
    var overlays = document.querySelectorAll("#overlay");
    if (overlays.length > 1) overlays[0].remove();
  }

  function markLangbar() {
    document.querySelectorAll("[data-setlang]").forEach(function (b) {
      var on = b.getAttribute("data-setlang") === lang;
      b.classList.toggle("active", on);
      if (on) b.setAttribute("aria-current", "true");
      else b.removeAttribute("aria-current");
    });
  }

  function setLang(l) {
    if (LANGS.indexOf(l) < 0) return;
    try {
      localStorage.setItem(KEY, l);
    } catch (e) {}
    var url = new URL(location.href);
    if (l === "de") url.searchParams.delete("lang");
    else url.searchParams.set("lang", l);
    location.href = url.toString();
  }
  window.SO_SET_LANG = setLang;

  // Der Shell-Sprachumschalter (radio-persist) würde sonst die Startseite der
  // Zielsprache laden; im Shop wechselt er stattdessen die Shop-Sprache.
  window.switchLanguage = function (l) {
    if (LANGS.indexOf(l) >= 0) setLang(l);
  };

  document.querySelectorAll("[data-setlang]").forEach(function (b) {
    b.addEventListener("click", function () {
      setLang(b.getAttribute("data-setlang"));
    });
  });

  if (lang !== "de") {
    swapChrome();
    document.documentElement.lang = lang;
    var pageMeta = document.querySelector('meta[name="so-page"]');
    var pageId = pageMeta ? pageMeta.getAttribute("content") : "";
    var t = window.SO_T("page.title." + pageId);
    if (t && t !== "page.title." + pageId) document.title = t;
    var desc = window.SO_T("page.desc." + pageId);
    if (desc && desc !== "page.desc." + pageId) {
      var m = document.querySelector('meta[name="description"]');
      if (m) m.setAttribute("content", desc);
      var og = document.querySelector('meta[property="og:title"]');
      if (og) og.setAttribute("content", t);
      var ogd = document.querySelector('meta[property="og:description"]');
      if (ogd) ogd.setAttribute("content", desc);
    }
    var loc = { de: "de_DE", en: "en_GB", fr: "fr_FR", sw: "sw_KE" }[lang];
    var ogl = document.querySelector('meta[property="og:locale"]');
    if (ogl && loc) ogl.setAttribute("content", loc);
  }
  window.SO_LOCALIZE(document);
  markLangbar();
})();
