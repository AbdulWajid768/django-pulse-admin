/*
 * Pulse Admin — progressive enhancement. Every page works without this file;
 * it adds the command palette, chart tooltips, sidebar collapsing, a table
 * density toggle and keyboard shortcuts. No dependencies, no inline handlers.
 */
"use strict";
(function () {
  const store = {
    get(key) {
      try {
        return window.localStorage.getItem("pulse." + key);
      } catch (e) {
        return null;
      }
    },
    set(key, value) {
      try {
        window.localStorage.setItem("pulse." + key, value);
      } catch (e) {
        /* storage unavailable (private mode, blocked): ignore */
      }
    },
  };

  const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);

  function isTyping(target) {
    if (!target) return false;
    const tag = target.tagName;
    return (
      target.isContentEditable ||
      tag === "INPUT" ||
      tag === "TEXTAREA" ||
      tag === "SELECT"
    );
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function iconNode(name) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    const use = document.createElementNS(ns, "use");
    use.setAttribute("href", "#pa-i-" + (name || "table"));
    svg.appendChild(use);
    return svg;
  }

  /* ------------------------------------------------------ command palette */

  function initPalette() {
    const dialog = document.getElementById("pulse-palette");
    const dataNode = document.getElementById("pulse-palette-data");
    if (!dialog || !dataNode || typeof dialog.showModal !== "function") {
      document.querySelectorAll("[data-pulse-palette-open]").forEach((b) => {
        b.hidden = true;
      });
      return null;
    }
    const input = document.getElementById("pulse-palette-input");
    const list = document.getElementById("pulse-palette-results");
    const i18n = document.getElementById("pulse-palette-i18n").dataset;
    const searchUrl = dialog.dataset.searchUrl;
    const minLength = parseInt(dialog.dataset.minLength || "2", 10);
    let staticItems = [];
    try {
      staticItems = JSON.parse(dataNode.textContent) || [];
    } catch (e) {
      staticItems = [];
    }

    let items = [];
    let active = 0;
    let controller = null;
    let timer = null;

    document.querySelectorAll("[data-pulse-mod]").forEach((kbd) => {
      kbd.textContent = isMac ? "⌘K" : "Ctrl K";
    });

    function score(item, needle) {
      const title = item.title.toLowerCase();
      const sub = (item.subtitle || "").toLowerCase();
      if (title.startsWith(needle)) return 3;
      if (title.indexOf(needle) !== -1) return 2;
      if (sub.indexOf(needle) !== -1) return 1;
      return 0;
    }

    function staticMatches(query) {
      const needle = query.trim().toLowerCase();
      if (!needle) {
        return staticItems.filter((i) => i.kind === "model").slice(0, 8);
      }
      return staticItems
        .map((item) => ({ item, s: score(item, needle) }))
        .filter((x) => x.s > 0)
        .sort((a, b) => b.s - a.s)
        .slice(0, 8)
        .map((x) => x.item);
    }

    function render(groups) {
      list.textContent = "";
      items = [];
      groups.forEach((group) => {
        if (!group.items.length) return;
        list.appendChild(el("li", "pa-palette-group", group.title));
        group.items.forEach((item) => {
          const li = el("li", "pa-palette-item");
          li.setAttribute("role", "option");
          li.id = "pa-opt-" + items.length;
          const link = el("a");
          link.href = item.url || "#";
          link.tabIndex = -1;
          const icon = el("span", "pa-palette-icon");
          icon.appendChild(iconNode(item.icon));
          link.appendChild(icon);
          link.appendChild(el("span", "pa-palette-title", item.title));
          if (item.subtitle) {
            link.appendChild(el("span", "pa-palette-sub", item.subtitle));
          }
          li.appendChild(link);
          li.addEventListener("mousemove", () => select(items.indexOf(li)));
          list.appendChild(li);
          items.push(li);
        });
      });
      if (!items.length) {
        list.appendChild(el("li", "pa-palette-empty", i18n.empty));
      }
      select(0);
    }

    function select(index) {
      if (!items.length) {
        input.removeAttribute("aria-activedescendant");
        return;
      }
      active = (index + items.length) % items.length;
      items.forEach((li, i) => li.setAttribute("aria-selected", String(i === active)));
      input.setAttribute("aria-activedescendant", items[active].id);
      items[active].scrollIntoView({ block: "nearest" });
    }

    function update() {
      const query = input.value;
      const local = staticMatches(query);
      const groups = [{ title: i18n.navigate, items: local }];
      render(groups);
      if (controller) controller.abort();
      clearTimeout(timer);
      if (!searchUrl || query.trim().length < minLength) return;
      timer = setTimeout(() => {
        controller = new AbortController();
        const url = searchUrl + "?q=" + encodeURIComponent(query.trim());
        fetch(url, {
          headers: { Accept: "application/json" },
          credentials: "same-origin",
          signal: controller.signal,
        })
          .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
          .then((data) => {
            if (input.value !== query) return;
            const remote = (data.groups || []).map((g) => ({
              title: g.title,
              items: g.items.map((i) => ({
                title: i.title,
                subtitle: g.title,
                url: i.url,
                icon: g.icon,
              })),
            }));
            remote.forEach((g, index) => {
              const source = data.groups[index];
              if (source.url) {
                g.items.push({
                  title: i18n.seeAll + " (" + g.title + ")",
                  url: source.url,
                  icon: "arrow-right",
                });
              }
            });
            render(groups.concat(remote));
          })
          .catch(() => {});
      }, 160);
    }

    function open() {
      if (dialog.open) return;
      dialog.showModal();
      input.value = "";
      update();
      input.focus();
    }

    function go(newTab) {
      if (!items.length) return;
      const link = items[active].querySelector("a");
      if (!link || link.getAttribute("href") === "#") return;
      if (newTab) {
        window.open(link.href, "_blank", "noopener");
      } else {
        window.location.assign(link.href);
      }
    }

    input.addEventListener("input", update);
    input.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown") {
        event.preventDefault();
        select(active + 1);
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        select(active - 1);
      } else if (event.key === "Enter") {
        event.preventDefault();
        go(event.metaKey || event.ctrlKey);
      }
    });
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });
    document.querySelectorAll("[data-pulse-palette-open]").forEach((button) => {
      button.addEventListener("click", open);
    });
    return { open };
  }

  /* ---------------------------------------------------------- shortcuts */

  function initShortcuts(palette) {
    document.addEventListener("keydown", (event) => {
      const key = event.key.toLowerCase();
      if ((event.metaKey || event.ctrlKey) && key === "k") {
        if (palette) {
          event.preventDefault();
          palette.open();
        }
        return;
      }
      if (event.key === "/" && !isTyping(event.target) && !event.metaKey && !event.ctrlKey) {
        const searchbar = document.getElementById("searchbar");
        if (searchbar) {
          event.preventDefault();
          searchbar.focus();
          searchbar.select();
        } else if (palette) {
          event.preventDefault();
          palette.open();
        }
      }
    });
  }

  /* ------------------------------------------------------------ sidebar */

  function initSidebar() {
    const sidebar = document.getElementById("nav-sidebar");
    if (!sidebar) return;
    let collapsed = [];
    try {
      collapsed = JSON.parse(store.get("collapsedApps") || "[]");
    } catch (e) {
      collapsed = [];
    }
    sidebar.querySelectorAll("[data-pulse-app]").forEach((module) => {
      const label = module.dataset.pulseApp;
      const toggle = module.querySelector("[data-pulse-app-toggle]");
      const isCurrent = module.classList.contains("current-app");
      if (collapsed.indexOf(label) !== -1 && !isCurrent) {
        module.classList.add("is-collapsed");
        toggle.setAttribute("aria-expanded", "false");
      }
      toggle.addEventListener("click", () => {
        const now = module.classList.toggle("is-collapsed");
        toggle.setAttribute("aria-expanded", String(!now));
        collapsed = collapsed.filter((l) => l !== label);
        if (now) collapsed.push(label);
        store.set("collapsedApps", JSON.stringify(collapsed));
      });
    });

    const filter = document.getElementById("nav-filter");
    if (!filter) return;
    const apply = () => {
      const value = filter.value.trim();
      sidebar.querySelectorAll("[data-pulse-app]").forEach((module) => {
        const rows = module.querySelectorAll("tbody tr");
        const visible = Array.prototype.some.call(rows, (row) => row.style.display !== "none");
        module.classList.toggle("is-filtered-out", Boolean(value) && !visible);
        if (value) module.classList.remove("is-collapsed");
      });
    };
    // Django's nav_sidebar.js filters rows; we run after it to hide empty apps.
    ["input", "keyup", "change"].forEach((name) =>
      filter.addEventListener(name, () => window.setTimeout(apply, 0))
    );
    window.setTimeout(apply, 0);
  }

  /* ------------------------------------------------------------- charts */

  function initCharts() {
    document.querySelectorAll("[data-pulse-chart]").forEach((figure) => {
      let data;
      try {
        data = JSON.parse(figure.dataset.pulseChart);
      } catch (e) {
        return;
      }
      const plot = figure.querySelector(".pa-chart-plot");
      const crosshair = figure.querySelector(".pa-crosshair");
      const tooltip = figure.querySelector(".pa-tooltip");
      const count = data.labels.length;
      if (!plot || !count) return;

      function show(clientX) {
        const rect = plot.getBoundingClientRect();
        const x = Math.min(Math.max(clientX - rect.left, 0), rect.width - 1);
        const index = Math.min(count - 1, Math.floor((x / rect.width) * count));
        const centre = ((index + 0.5) / count) * rect.width;
        crosshair.hidden = false;
        crosshair.style.left = centre + "px";
        tooltip.textContent = "";
        tooltip.appendChild(el("div", "pa-tooltip-title", data.labels[index]));
        data.series.forEach((s) => {
          const row = el("div", "pa-tooltip-row");
          const key = el("span", "pa-key pa-key-box pa-series-" + s.slot);
          row.appendChild(key);
          row.appendChild(el("span", "", s.name));
          row.appendChild(el("strong", "", Number(s.values[index]).toLocaleString()));
          tooltip.appendChild(row);
        });
        tooltip.hidden = false;
        const width = tooltip.offsetWidth;
        const left = centre + 12 + width > rect.width ? centre - 12 - width : centre + 12;
        tooltip.style.left = Math.max(0, left) + "px";
      }

      function hide() {
        crosshair.hidden = true;
        tooltip.hidden = true;
      }

      plot.addEventListener("pointermove", (event) => show(event.clientX));
      plot.addEventListener("pointerleave", hide);
      plot.tabIndex = 0;
      let keyIndex = count - 1;
      plot.addEventListener("keydown", (event) => {
        if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
        event.preventDefault();
        keyIndex = Math.min(count - 1, Math.max(0, keyIndex + (event.key === "ArrowRight" ? 1 : -1)));
        const rect = plot.getBoundingClientRect();
        show(rect.left + ((keyIndex + 0.5) / count) * rect.width);
      });
      plot.addEventListener("blur", hide);
    });
  }

  /* ---------------------------------------------------- table density */

  function initDensity() {
    const results = document.querySelector("#changelist .results");
    if (!results) return;
    const body = document.body;
    const strings = (document.getElementById("pulse-i18n") || { dataset: {} }).dataset;
    const labelCompact = strings.densityCompact || "Compact rows";
    const labelComfortable = strings.densityComfortable || "Comfortable rows";
    const button = el("button", "pa-density-toggle");
    button.type = "button";
    const apply = (mode) => {
      const compact = mode === "compact";
      body.classList.toggle("pa-density-compact", compact);
      button.textContent = compact ? labelComfortable : labelCompact;
      button.setAttribute("aria-pressed", String(compact));
    };
    apply(store.get("density"));
    button.addEventListener("click", () => {
      const next = body.classList.contains("pa-density-compact") ? "comfortable" : "compact";
      store.set("density", next);
      apply(next);
    });
    const host = document.querySelector("#toolbar form > div") || document.querySelector("#changelist .actions");
    if (host) host.appendChild(button);
  }

  /* --------------------------------------------------------- user menu */

  function initMenus() {
    document.addEventListener("click", (event) => {
      document.querySelectorAll("details.pa-user-menu[open]").forEach((menu) => {
        if (!menu.contains(event.target)) menu.removeAttribute("open");
      });
    });
    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      document.querySelectorAll("details.pa-user-menu[open]").forEach((menu) => {
        menu.removeAttribute("open");
        const summary = menu.querySelector("summary");
        if (summary) summary.focus();
      });
    });
  }

  function init() {
    const palette = initPalette();
    initShortcuts(palette);
    initSidebar();
    initCharts();
    initDensity();
    initMenus();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
