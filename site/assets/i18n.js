/* OverEtheria dashboard i18n. No frameworks, no external requests.
 *
 * STRINGS holds every fixed label; applyLanguage() walks the DOM once per switch.
 * Language resolution: localStorage > navigator.language (es* => es) > en.
 * Switching never reloads the page nor refetches the JSON: the data renderers call
 * t() at draw time and are re-run by the caller.
 */
(function (global) {
  "use strict";

  const STORAGE_KEY = "oe.lang";

  const STRINGS = {
    en: {
      "html.lang": "en",
      "doc.title": "OverEtheria — Port status",
      "doc.description":
        "Measured status of the native Sword of Etheria port: runtime, MWo overlays, missions and milestones.",
      "skip": "Skip to content",
      "eyebrow": "Sword of Etheria · PS2 PAL",
      "lede":
        "Native PC recompilation on top of <code>ps2-native-recomp</code>. This site is generated from the repository's declarative status: every number has its evidence.",
      "counters.aria": "Measured totals",
      "counter.functions": "catalogued functions",
      "counter.overlays": "MWo overlays",
      "counter.text": "bytes of .text",
      "counter.coverage": "decomp coverage",
      "memmap.caption": "EE memory map (measured in <code>docs/analysis/02-ejecutable-y-overlays.md</code>)",
      "memmap.aria":
        "Memory map: overlay window at 0x00100000, main at 0x004C0000 and heap at 0x00A93700",
      "memmap.overlays": "MWo overlays",
      "memmap.heap": "heap",
      "nav.aria": "Sections",
      "nav.runtime": "Runtime",
      "nav.overlays": "Overlays",
      "nav.missions": "Missions",
      "nav.milestones": "Milestones",
      "runtime.title": "Runtime and subsystems",
      "runtime.hint": "Click a block to see its items. The full detail is in the tooltip.",
      "runtime.splitbar.aria": "Distribution of subsystem statuses",
      "legend.working": "working",
      "legend.partial": "partial",
      "legend.pending": "pending",
      "runtime.treemap.aria": "Treemap of runtime subsystems",
      "runtime.bc.aria": "Treemap path",
      "overlays.title": "Overlays and coverage",
      "overlays.hint":
        "Treemap of <code>main</code> and the 25 <code>MWo</code> overlays; the size is the declared <code>.text</code>. Click a module to see its largest functions.",
      "overlays.treemap.aria": "Treemap of modules and coverage",
      "overlays.bc.aria": "Treemap path",
      "missions.title": "Missions",
      "missions.hint": "The 25 missions in <code>OL.BIN</code> (13, 14 and 23 do not exist on the disc).",
      "milestones.title": "Measured milestones",
      "modules.title": "Module table",
      "modules.caption": "Functions, bytes and coverage per module (<code>modules_tree.json</code>)",
      "th.module": "Module",
      "th.base": "Base",
      "th.functions": "Functions",
      "th.coverage": "Coverage",
      "th.runtime": "In runtime",
      "footer.data": "Data:",
      "footer.regen": "Regeneration:",
      "footer.legal": "No game images. MIT-licensed content.",
      "status.working": "working",
      "status.partial": "partial",
      "status.pending": "pending",
      "label.runtime.root": "Runtime",
      "label.modules.root": "Modules",
      "detail.state": "Status",
      "detail.items": "Items",
      "detail.base": "Base",
      "detail.functions": "Functions",
      "detail.coverage": "Coverage",
      "detail.bytes": "Bytes",
      "detail.runtime": "In runtime",
      "detail.stub": "Stub module: no functions.",
      "detail.truncated": "functions, showing the {n} largest",
      "announce.detail": "Detail of {name}",
      "announce.language": "Language changed to English",
      "error.load":
        "Could not load the status data. Serve the site with `python -m http.server` from the repo root or publish it with GitHub Pages.",
      "overlays.total": "{modules} overlays · {withCode} with code · {functions} functions · {bytes} of .text",
    },
    es: {
      "html.lang": "es",
      "doc.title": "OverEtheria — Estado del port",
      "doc.description":
        "Estado medido del port nativo de Sword of Etheria: runtime, overlays MWo, misiones e hitos.",
      "skip": "Saltar al contenido",
      "eyebrow": "Sword of Etheria · PS2 PAL",
      "lede":
        "Recompilación nativa para PC sobre <code>ps2-native-recomp</code>. Este sitio se genera a partir del estado declarativo del repositorio: cada número tiene su evidencia.",
      "counters.aria": "Totales medidos",
      "counter.functions": "funciones catalogadas",
      "counter.overlays": "overlays MWo",
      "counter.text": "bytes de .text",
      "counter.coverage": "cobertura de decomp",
      "memmap.caption": "Mapa de memoria EE (medido en <code>docs/analysis/02-ejecutable-y-overlays.md</code>)",
      "memmap.aria":
        "Mapa de memoria: ventana de overlays en 0x00100000, main en 0x004C0000 y heap en 0x00A93700",
      "memmap.overlays": "overlays MWo",
      "memmap.heap": "heap",
      "nav.aria": "Secciones",
      "nav.runtime": "Runtime",
      "nav.overlays": "Overlays",
      "nav.missions": "Misiones",
      "nav.milestones": "Hitos",
      "runtime.title": "Runtime y subsistemas",
      "runtime.hint": "Clic en un bloque para ver sus ítems. El detalle completo está en el tooltip.",
      "runtime.splitbar.aria": "Distribución de estados de los subsistemas",
      "legend.working": "funciona",
      "legend.partial": "parcial",
      "legend.pending": "pendiente",
      "runtime.treemap.aria": "Treemap de subsistemas del runtime",
      "runtime.bc.aria": "Ruta del treemap",
      "overlays.title": "Overlays y cobertura",
      "overlays.hint":
        "Treemap de <code>main</code> y los 25 overlays <code>MWo</code>; el tamaño es el <code>.text</code> declarado. Clic en un módulo para ver sus funciones más grandes.",
      "overlays.treemap.aria": "Treemap de módulos y cobertura",
      "overlays.bc.aria": "Ruta del treemap",
      "missions.title": "Misiones",
      "missions.hint": "Las 25 misiones de <code>OL.BIN</code> (13, 14 y 23 no existen en el disco).",
      "milestones.title": "Hitos medidos",
      "modules.title": "Tabla de módulos",
      "modules.caption": "Funciones, bytes y cobertura por módulo (<code>modules_tree.json</code>)",
      "th.module": "Módulo",
      "th.base": "Base",
      "th.functions": "Funciones",
      "th.coverage": "Cobertura",
      "th.runtime": "En runtime",
      "footer.data": "Datos:",
      "footer.regen": "Regeneración:",
      "footer.legal": "Sin imágenes del juego. Contenido con licencia MIT.",
      "status.working": "funciona",
      "status.partial": "parcial",
      "status.pending": "pendiente",
      "label.runtime.root": "Runtime",
      "label.modules.root": "Módulos",
      "detail.state": "Estado",
      "detail.items": "Ítems",
      "detail.base": "Base",
      "detail.functions": "Funciones",
      "detail.coverage": "Cobertura",
      "detail.bytes": "Bytes",
      "detail.runtime": "En runtime",
      "detail.stub": "Módulo stub: sin funciones.",
      "detail.truncated": "funciones, mostrando las {n} más grandes",
      "announce.detail": "Detalle de {name}",
      "announce.language": "Idioma cambiado a español",
      "error.load":
        "No se pudieron cargar los datos del estado. Serví el sitio con `python -m http.server` desde la raíz del repo o publicá con GitHub Pages.",
      "overlays.total":
        "{modules} overlays · {withCode} con código · {functions} funciones · {bytes} de .text",
    },
  };

  let current = "en";

  function normalize(tag) {
    const lower = String(tag || "").toLowerCase();
    return lower.split(/[-_]/)[0] === "es" ? "es" : "en";
  }

  function detect() {
    try {
      const stored = global.localStorage.getItem(STORAGE_KEY);
      if (stored) return normalize(stored);
    } catch (error) {
      /* private mode or blocked storage: fall through to the browser language */
    }
    return normalize(global.navigator.language);
  }

  function language() {
    return current;
  }

  function label(status) {
    const key = `status.${status}`;
    return STRINGS[current][key] || STRINGS.en[key] || status;
  }

  /** Translate a key, with optional {placeholder} interpolation. */
  function t(key, vars) {
    let text = STRINGS[current][key];
    if (text === undefined) text = STRINGS.en[key];
    if (text === undefined) return key;
    if (!vars) return text;
    return text.replace(/\{(\w+)\}/g, (match, name) =>
      Object.prototype.hasOwnProperty.call(vars, name) ? String(vars[name]) : match
    );
  }

  function translateNode(node) {
    const key = node.dataset.i18n;
    if (key) node.innerHTML = t(key);
    if (node.dataset.i18nAria) node.setAttribute("aria-label", t(node.dataset.i18nAria));
    if (node.dataset.i18nTitle) node.setAttribute("title", t(node.dataset.i18nTitle));
    if (node.dataset.i18nAlt) node.setAttribute("alt", t(node.dataset.i18nAlt));
    if (node.dataset.i18nCaption) node.querySelector("figcaption").innerHTML = t(node.dataset.i18nCaption);
  }

  /** Apply the active language to the whole document. No reload, no refetch. */
  function applyLanguage() {
    const dict = STRINGS[current];
    document.documentElement.lang = dict["html.lang"];
    document.title = dict["doc.title"];
    const description = document.querySelector('meta[name="description"]');
    if (description) description.setAttribute("content", dict["doc.description"]);

    document.querySelectorAll("[data-i18n], [data-i18n-aria], [data-i18n-title], [data-i18n-alt], [data-i18n-caption]").forEach(translateNode);

    document.querySelectorAll("[data-lang]").forEach((button) => {
      const active = button.dataset.lang === current;
      button.setAttribute("aria-pressed", active ? "true" : "false");
      button.classList.toggle("active", active);
    });
  }

  /** Switch language, persist it and notify with a live-region message. */
  function setLanguage(lang) {
    const next = normalize(lang);
    if (next === current) {
      applyLanguage();
      return current;
    }
    current = next;
    try {
      global.localStorage.setItem(STORAGE_KEY, current);
    } catch (error) {
      /* storage blocked: the choice lasts for this page only */
    }
    applyLanguage();
    const live = document.getElementById("live-region");
    if (live) live.textContent = t("announce.language");
    // Let the data renderers redraw their generated labels from memory (no refetch).
    global.dispatchEvent(new CustomEvent("oe:language", { detail: { language: current } }));
    return current;
  }

  function init() {
    current = detect();
    applyLanguage();
    document.querySelectorAll("[data-lang]").forEach((button) => {
      button.addEventListener("click", () => setLanguage(button.dataset.lang));
    });
  }

  global.OEi18n = { t, label, language, setLanguage, applyLanguage, init, normalize };
})(window);
