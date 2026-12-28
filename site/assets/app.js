/* OverEtheria — port status. No frameworks, no external requests. */
(function () {
  "use strict";

  const COLOR = { working: "#2f9e5b", partial: "#d9a521", pending: "#30363d" };
  const i18n = window.OEi18n;

  // Status labels and locale formatting follow the active language.
  const label = (status) => (i18n ? i18n.label(status) : status);
  const t = (key, vars) => (i18n ? i18n.t(key, vars) : key);
  const locale = () => (i18n && i18n.language() === "es" ? "es-ES" : "en-US");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ------------------------------------------------------------ datos */

  // On Pages the workflow copies docs/status/*.json to site/status/ and serves site/ as
  // the root, so ./status/<file> resolves. Locally (python -m http.server over the repo
  // root) the page lives in /site/ and the data in /docs/status/. The path picks which.
  const BASE = /\/site\/[^/]*$/.test(location.pathname) ? "../docs/status/" : "./status/";
  const loadJson = (file) => fetch(BASE + file, { cache: "no-store" }).then((res) => {
    if (!res.ok) throw new Error(`${BASE}${file}: HTTP ${res.status}`);
    return res.json();
  });

  // Footer links to the raw JSON resolve the same way in both layouts (repo root or Pages).
  document.querySelectorAll("a[data-asset]").forEach((a) => {
    a.href = BASE + a.dataset.asset;
  });

  function fmtInt(n) {
    return new Intl.NumberFormat(locale()).format(Math.round(n));
  }
  function fmtBytes(n) {
    if (n >= 1_000_000) return `${(n / 1_000_000).toLocaleString(locale(), { maximumFractionDigits: 2 })} MB`;
    if (n >= 1000) return `${(n / 1000).toLocaleString(locale(), { maximumFractionDigits: 1 })} KB`;
    return `${n} B`;
  }
  function fmtPct(n) {
    return `${Number(n).toLocaleString(locale(), { maximumFractionDigits: 2 })} %`;
  }

  function announce(message) {
    const live = document.getElementById("live-region");
    if (live) live.textContent = message;
  }

  /* ------------------------------------------------------------ contadores */

  function animateCounters() {
    document.querySelectorAll("[data-counter]").forEach((el) => {
      const target = Number(el.dataset.counter);
      const format = el.dataset.format;
      const render = (value) => {
        if (format === "bytes") return fmtBytes(value);
        if (format === "pct") return fmtPct(value);
        return fmtInt(value);
      };
      if (reducedMotion) {
        el.textContent = render(target);
        return;
      }
      const duration = 900;
      const start = performance.now();
      const step = (now) => {
        const t = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - t, 3);
        el.textContent = render(target * eased);
        if (t < 1) requestAnimationFrame(step);
        else el.textContent = render(target);
      };
      requestAnimationFrame(step);
    });
  }

  /* ------------------------------------------------------------ tooltip */

  const tooltip = document.getElementById("tooltip");
  function showTooltip(html, x, y) {
    tooltip.innerHTML = html;
    tooltip.hidden = false;
    const pad = 14;
    const rect = tooltip.getBoundingClientRect();
    let left = x + pad;
    let top = y + pad;
    if (left + rect.width > window.innerWidth - 8) left = window.innerWidth - rect.width - 8;
    if (top + rect.height > window.innerHeight - 8) top = y - rect.height - pad;
    tooltip.style.left = `${Math.max(8, left)}px`;
    tooltip.style.top = `${Math.max(8, top)}px`;
  }
  function hideTooltip() {
    tooltip.hidden = true;
  }
  function escapeHtml(text) {
    return String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  /* ------------------------------------------------------------ treemap */

  /**
   * Dibuja un treemap squarified. `items` = [{ key, label, status, size, tooltip }].
   * onZoom(item) se llama al hacer click.
   */
  function drawTreemap(container, items, onZoom) {
    container.innerHTML = "";
    if (!items.length) return;
    const width = Math.max(320, container.clientWidth);
    const height = Math.max(240, container.clientHeight || 420);
    const root = d3.hierarchy({ children: items }).sum((d) => (d.children ? 0 : d.size || 1));
    d3.treemap().size([width, height]).paddingInner(1).paddingOuter(1).round(true)(root);

    const svg = d3
      .select(container)
      .append("svg")
      .attr("width", width)
      .attr("height", height)
      .attr("viewBox", `0 0 ${width} ${height}`);

    const nodes = root.leaves();
    const groups = svg
      .selectAll("g")
      .data(nodes)
      .join("g")
      .attr("transform", (d) => `translate(${d.x0},${d.y0})`);

    groups
      .append("rect")
      .attr("width", (d) => Math.max(0, d.x1 - d.x0))
      .attr("height", (d) => Math.max(0, d.y1 - d.y0))
      .attr("rx", 2)
      .attr("fill", (d) => COLOR[d.data.status] || COLOR.pending)
      .attr("tabindex", 0)
      .attr("role", "button")
      .attr("aria-label", (d) => `${d.data.label} — ${label(d.data.status)}`)
      .on("click", (event, d) => onZoom && onZoom(d.data))
      .on("keydown", (event, d) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onZoom && onZoom(d.data);
        }
      })
      .on("mousemove", (event, d) => showTooltip(d.data.tooltip, event.clientX, event.clientY))
      .on("mouseleave", hideTooltip);

    const wrap = (text, dx) => {
      const max = Math.floor((dx - 10) / 6.6);
      if (max < 3) return "";
      return text.length > max ? `${text.slice(0, max - 1)}…` : text;
    };

    groups
      .filter((d) => d.x1 - d.x0 >= 58 && d.y1 - d.y0 >= 20)
      .append("text")
      .attr("class", "l1")
      .attr("x", 5)
      .attr("y", 14)
      .text((d) => wrap(d.data.label, d.x1 - d.x0));

    groups
      .filter((d) => d.x1 - d.x0 >= 58 && d.y1 - d.y0 >= 36)
      .append("text")
      .attr("class", "l2")
      .attr("x", 5)
      .attr("y", 28)
      .text((d) => {
        const sub = d.data.sub || label(d.data.status);
        return wrap(sub, d.x1 - d.x0);
      });
  }

  function renderBreadcrumb(container, trail, onSelect) {
    container.innerHTML = "";
    trail.forEach((step, index) => {
      const li = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = step.label;
      const current = index === trail.length - 1;
      button.setAttribute("aria-current", current ? "true" : "false");
      button.addEventListener("click", () => onSelect(index));
      li.appendChild(button);
      container.appendChild(li);
    });
  }

  /* ------------------------------------------------------------ runtime */

  function setupRuntime(port) {
    const areas = [];
    for (const areaName of ["runtime", "game"]) {
      for (const area of port.maps[areaName].areas) {
        const counts = { working: 0, partial: 0, pending: 0 };
        area.items.forEach((item) => counts[item.status] += 1);
        const status =
          counts.pending > 0 ? "pending" : counts.partial > 0 ? "partial" : "working";
        const detail = area.items
          .map((i) => `${i.name}: ${i.status} (${i.evidence})`)
          .join("\n");
        areas.push({
          key: area.name,
          label: area.name,
          status,
          size: Math.max(1, area.items.length),
          sub: `${counts.working} ✓`,
          tooltip: `<b>${escapeHtml(area.name)}</b><br>${escapeHtml(detail).replace(/\n/g, "<br>")}`,
          items: area.items,
        });
      }
    }

    const total = areas.length;
    const segs = document.querySelectorAll(".splitbar .seg");
    const share = { working: 0, partial: 0, pending: 0 };
    areas.forEach((a) => share[a.status] += 1);
    segs.forEach((seg) => {
      if (seg.classList.contains("working")) seg.style.flex = `${share.working} 1 0`;
      if (seg.classList.contains("partial")) seg.style.flex = `${share.partial} 1 0`;
      if (seg.classList.contains("pending")) seg.style.flex = `${share.pending} 1 0`;
    });

    const treemap = document.getElementById("tm-runtime");
    const breadcrumb = document.getElementById("bc-runtime");
    const detail = document.getElementById("detail-runtime");

    const showDetail = (area) => {
      const counts = { working: 0, partial: 0, pending: 0 };
      area.items.forEach((item) => counts[item.status] += 1);
      const rows = area.items
        .map(
          (i) =>
            `<li><strong style="color:${COLOR[i.status]}">${i.status}</strong> · ${escapeHtml(i.name)}` +
            `${i.measured ? ` — ${escapeHtml(i.measured)}` : ""}` +
            `${i.note ? ` <em>(${escapeHtml(i.note)})</em>` : ""}</li>`
        )
        .join("");
      detail.innerHTML =
        `<h3>${escapeHtml(area.label)}</h3>` +
        `<dl><dt>${t("detail.state")}</dt><dd style="color:${COLOR[area.status]}">${label(area.status)}</dd>` +
        `<dt>${t("detail.items")}</dt><dd>${area.items.length} (${counts.working} ✓ · ${counts.partial} ▲ · ${counts.pending} ○)</dd></dl>` +
        `<ul>${rows}</ul>`;
      detail.hidden = false;
    };

    const overview = () => {
      drawTreemap(treemap, areas, (item) => {
        showDetail(item);
        announce(t("announce.detail", { name: item.label }));
      });
      renderBreadcrumb(breadcrumb, [{ label: t("label.runtime.root"), level: "root" }], () => {});
    };
    overview();
  }

  /* ------------------------------------------------------------ overlays */

  function setupOverlays(tree) {
    const treemap = document.getElementById("tm-overlays");
    const breadcrumb = document.getElementById("bc-overlays");
    const detail = document.getElementById("detail-overlays");
    const totalEl = document.getElementById("module-total");

    const modules = tree.modules.slice();
    const runtimeByModule = window.__portRuntime || {};
    const shrink = (list) => list.slice(0, 200);

    totalEl.textContent = t("overlays.total", {
      modules: tree.totals.modules,
      withCode: tree.totals.modulesWithCode,
      functions: fmtInt(tree.totals.functions),
      bytes: fmtBytes(tree.totals.text),
    });

    const top = modules
      .map((m) => ({
        key: m.name,
        label: m.name,
        status: m.status,
        size: Math.max(1, m.text),
        sub: m.functions ? `${fmtPct(m.coverage)}` : "stub",
        tooltip:
          `<b>${escapeHtml(m.name)}</b> · ${t("detail.base")} ${escapeHtml(m.base)}<br>` +
          `${fmtInt(m.functions)} · ${fmtBytes(m.bytes)} / ${fmtBytes(m.code)} · ${fmtPct(m.coverage)}<br>` +
          `${t("detail.state")}: ${label(m.status)}`,
        module: m,
      }))
      .sort((a, b) => b.size - a.size);

    const drawModuleFunctions = (module) => {
      const fns = shrink(module.topFunctions || []);
      if (!fns.length) {
        drawTreemap(treemap, [], () => {});
        detail.innerHTML = `<h3>${escapeHtml(module.name)}</h3><p>${t("detail.stub")}</p>`;
        detail.hidden = false;
        return;
      }
      const items = fns.map((fn) => ({
        key: `${module.name}:${fn.address}`,
        label: fn.name,
        status: fn.size > 0 ? "working" : "pending",
        size: Math.max(1, fn.size),
        sub: fn.address,
        tooltip: `<b>${escapeHtml(fn.name)}</b><br>${escapeHtml(fn.address)} · ${fmtBytes(fn.size)}`,
      }));
      drawTreemap(treemap, items, null);
      renderBreadcrumb(
        breadcrumb,
        [{ label: t("label.modules.root"), level: "root" }, { label: module.name, level: "module" }],
        (index) => (index === 0 ? overview() : null)
      );
      const truncated = module.truncated
        ? ` — ${fmtInt(module.functions)} ${t("detail.truncated", { n: items.length })}`
        : "";
      detail.innerHTML =
        `<h3>${escapeHtml(module.name)}</h3>` +
        `<dl><dt>${t("detail.base")}</dt><dd><code>${escapeHtml(module.base)}</code></dd>` +
        `<dt>${t("detail.functions")}</dt><dd>${fmtInt(module.functions)}${truncated}</dd>` +
        `<dt>${t("detail.coverage")}</dt><dd>${fmtPct(module.coverage)}</dd>` +
        `<dt>${t("detail.bytes")}</dt><dd>${fmtBytes(module.bytes)} / ${fmtBytes(module.code)}</dd>` +
        `<dt>${t("detail.runtime")}</dt><dd>${label(runtimeByModule[module.name] || "pending")}</dd></dl>`;
      detail.hidden = false;
    };

    function overview() {
      drawTreemap(treemap, top, (item) => {
        if (item.module) drawModuleFunctions(item.module);
      });
      renderBreadcrumb(breadcrumb, [{ label: t("label.modules.root"), level: "root" }], () => {});
      detail.hidden = true;
    }
    overview();
  }

  /* ------------------------------------------------------------ misiones */

  function setupMissions(port) {
    const grid = document.getElementById("mission-grid");
    grid.innerHTML = "";
    port.missions
      .slice()
      .sort((a, b) => a.name.localeCompare(b.name, "es", { numeric: true }))
      .forEach((mission) => {
        const cell = document.createElement("div");
        cell.className = `mission ${mission.status}`;
        cell.setAttribute("title", `${mission.name}: ${mission.status} — ${mission.evidence}`);
        cell.innerHTML =
          `<span class="tag">${label(mission.status)}</span>` +
          `<strong>${escapeHtml(mission.name)}</strong>` +
          `<span class="evid">${escapeHtml(mission.evidence)}</span>`;
        grid.appendChild(cell);
      });
  }

  /* ------------------------------------------------------------ hitos */

  function setupTimeline(milestones) {
    const timeline = document.getElementById("timeline");
    timeline.innerHTML = "";
    milestones.forEach((milestone) => {
      const card = document.createElement("article");
      card.className = "milestone";
      const commit = escapeHtml(milestone.commit);
      const short = milestone.commit.slice(0, 7);
      card.innerHTML =
        `<span class="when">${escapeHtml(milestone.date)} · <a href="https://github.com/AncletoCEO/OverEtheria/commit/${commit}" rel="noopener">${short}</a></span>` +
        `<h3>${escapeHtml(milestone.title)}</h3>` +
        `<p class="metric">${escapeHtml(milestone.metric)}</p>` +
        `<code>${escapeHtml(milestone.repro)}</code>`;
      timeline.appendChild(card);
    });
  }

  /* ------------------------------------------------------------ tabla */

  function setupTable(tree) {
    const runtimeHint = window.__portRuntime || {};
    const tbody = document.getElementById("module-rows");
    tbody.innerHTML = "";
    tree.modules
      .slice()
      .sort((a, b) => (a.kind === b.kind ? b.text - a.text : a.kind === "program" ? -1 : 1))
      .forEach((module) => {
        const row = document.createElement("tr");
        const runtime = runtimeHint[module.name] || "pending";
        row.innerHTML =
          `<td><code>${escapeHtml(module.name)}</code></td>` +
          `<td><code>${escapeHtml(module.base)}</code></td>` +
          `<td class="num">${module.functions ? fmtInt(module.functions) : "—"}</td>` +
          `<td class="num">${module.empty ? "—" : `<meter min="0" max="100" low="60" high="99" optimum="100" value="${module.coverage}"></meter> ${fmtPct(module.coverage)}`}</td>` +
          `<td>${label(runtime)}</td>`;
        tbody.appendChild(row);
      });
  }

  /* ------------------------------------------------------------ start-up */

  async function boot() {
    if (i18n) i18n.init();

    try {
      const [port, milestones, tree] = await Promise.all([
        loadJson("port_status.json"),
        loadJson("milestones.json"),
        loadJson("modules_tree.json"),
      ]);

      // Runtime status per module: registered overlays per port_status.json are menu and
      // prg_player_0 (JP, with main); mission rows come from port.missions (partial/pending).
      const runtimeByModule = { main: "working", menu: "working", prg_player_0: "working" };
      port.missions.forEach((m) => (runtimeByModule[m.name] = m.status));
      window.__portRuntime = runtimeByModule;

      const render = () => {
        setupRuntime(port);
        setupOverlays(tree);
        setupMissions(port);
        setupTimeline(milestones.milestones);
        setupTable(tree);
      };

      animateCounters();
      render();

      // Switching language re-renders from the in-memory data: no reload, no refetch.
      // (i18n.js has already applied the fixed labels; here only the generated ones redraw.)
      if (i18n) {
        window.addEventListener("oe:language", () => render());
      }

      window.addEventListener("resize", () => {
        // Redraw the treemaps for the new width.
        setupRuntime(port);
        setupOverlays(tree);
      });
    } catch (error) {
      const main = document.querySelector("main.wrap");
      const box = document.createElement("p");
      box.className = "hint";
      box.textContent = t("error.load");
      main.prepend(box);
      console.error(error);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
