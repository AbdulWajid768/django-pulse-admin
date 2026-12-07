/*
 * Pulse Admin — progressive enhancement. Every page works without this file;
 * it adds the command palette, chart tooltips, sidebar collapsing, a phone
 * drawer, a table density toggle, hover prefetching, related-object dialogs
 * and keyboard shortcuts.
 * No dependencies, no inline handlers.
 */
"use strict";
(function () {
  // Read while the script runs: currentScript is null inside later callbacks.
  const NONCE = (document.currentScript && document.currentScript.nonce) || "";

  // A page shown in Pulse's related-object dialog has no window.opener;
  // Django's lookup links call opener.dismiss…(), so point it at the parent.
  try {
    const frame = window.frameElement;
    if (frame && !window.opener && frame.hasAttribute("data-pulse-modal-frame")) {
      window.opener = window.parent;
    }
  } catch (e) {
    /* cross-origin parent: not ours */
  }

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

  /* ------------------------------------------------------ phone drawer */

  // Below 768px the sidebar toggle opens the sidebar as an overlay drawer.
  // The click is caught before Django's nav_sidebar.js sees it, so the
  // desktop open/closed preference it stores is left alone.
  function initDrawer() {
    const toggle = document.getElementById("toggle-nav-sidebar");
    const sidebar = document.getElementById("nav-sidebar");
    if (!toggle || !sidebar || !window.matchMedia) return;
    const narrow = window.matchMedia("(max-width: 767px)");
    const root = document.documentElement;
    const isOpen = () => root.classList.contains("pa-drawer-open");
    const setOpen = (open) => {
      root.classList.toggle("pa-drawer-open", open);
      toggle.setAttribute("aria-expanded", String(open));
    };
    document.addEventListener(
      "click",
      (event) => {
        if (toggle.contains(event.target)) {
          if (!narrow.matches) return;
          event.stopPropagation();
          event.preventDefault();
          setOpen(!isOpen());
        } else if (isOpen() && !sidebar.contains(event.target)) {
          setOpen(false);
        }
      },
      true
    );
    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !isOpen()) return;
      setOpen(false);
      toggle.focus();
    });
    if (narrow.addEventListener) narrow.addEventListener("change", () => isOpen() && setOpen(false));
  }

  /* ---------------------------------------------------------- prefetch */

  // Speculation Rules prefetch: Chromium fetches an admin page when the
  // pointer rests on its link (or on touch start), so the click is instant.
  // Admin pages are never_cache, which rules out <link rel=prefetch>.
  function initPrefetch() {
    const i18n = document.getElementById("pulse-i18n");
    const root = i18n && i18n.dataset.prefetchRoot;
    const Script = window.HTMLScriptElement;
    if (!root || !Script || !Script.supports || !Script.supports("speculationrules")) return;
    const rules = {
      prefetch: [
        {
          where: {
            and: [
              { href_matches: { pathname: root + "*" } },
              { not: { href_matches: [{ pathname: "*/delete/*" }, { pathname: "*/logout/*" }] } },
              { not: { href_matches: { pathname: "*", search: "*_popup=*" } } },
              {
                not: {
                  selector_matches:
                    ".deletelink, .related-widget-wrapper-link, [target], [download], [data-pulse-no-prefetch], [data-pulse-no-prefetch] a",
                },
              },
            ],
          },
          eagerness: "moderate",
        },
      ],
    };
    const script = document.createElement("script");
    script.type = "speculationrules";
    if (NONCE) script.nonce = NONCE;
    script.textContent = JSON.stringify(rules);
    document.head.appendChild(script);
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
    // The language picker in the user menu switches as soon as it changes.
    document.querySelectorAll("form[data-pulse-language] select").forEach((select) => {
      select.addEventListener("change", () => select.form.submit());
    });
  }

  // ------------------------------------------------------- page jump
  // The paginator's "Page [n] of N" box. Enter goes to that page, keeping
  // the filters, search and ordering; it must not submit the actions form
  // the paginator sits in.
  function initPageJump() {
    document.querySelectorAll("input[data-pulse-page-jump]").forEach((input) => {
      const label = input.closest("label");
      if (label) label.hidden = false;
      input.addEventListener("keydown", (event) => {
        if (event.key !== "Enter") return;
        event.preventDefault();
        const max = parseInt(input.max, 10) || 1;
        const page = Math.min(Math.max(parseInt(input.value, 10) || 1, 1), max);
        input.value = String(page);
        const params = new URLSearchParams(window.location.search);
        params.set("p", String(page));
        window.location.search = params.toString();
      });
    });
  }

  // ------------------------------------------------ picker dismissal
  // Django 6 opens the calendar and clock as modal <dialog>s and only
  // closes them on Escape or Cancel. A click outside one lands on the
  // dialog itself (its backdrop); treat that as Cancel, through Django's
  // own link so its state stays in step. Keyboard "clicks" (detail 0)
  // carry no position, so they are left alone.
  function initPickers() {
    document.addEventListener(
      "click",
      (event) => {
        const box = event.target;
        if (!box.matches || !box.matches("dialog.calendarbox[open], dialog.clockbox[open]")) return;
        if (event.detail === 0) return;
        const rect = box.getBoundingClientRect();
        const inside =
          event.clientX >= rect.left &&
          event.clientX <= rect.right &&
          event.clientY >= rect.top &&
          event.clientY <= rect.bottom;
        if (inside) return;
        const cancel = box.querySelector(".calendar-cancel a");
        if (cancel) cancel.click();
        else box.close();
      },
      true
    );
  }

  // ------------------------------------------------------------ filters
  // A filter with many choices gets a search box that narrows its list.
  // Range filters leave empty ends out of the URL.
  function initFilters() {
    const panel = document.getElementById("changelist-filter");
    if (!panel) return;
    const strings = (document.getElementById("pulse-i18n") || { dataset: {} }).dataset;
    panel.querySelectorAll("details").forEach((details) => {
      const list = details.querySelector("ul");
      const items = list ? list.querySelectorAll("li") : [];
      if (items.length <= 10) return;
      const input = el("input", "pa-filter-search");
      input.type = "search";
      input.placeholder = strings.filterSearch || "Search…";
      input.setAttribute("aria-label", (strings.filterSearch || "Search…") + " " + (details.dataset.filterTitle || ""));
      list.parentNode.insertBefore(input, list);
      input.addEventListener("input", () => {
        const needle = input.value.trim().toLowerCase();
        items.forEach((item, index) => {
          // The first choice is "All": always keep it.
          const hit = index === 0 || item.textContent.toLowerCase().indexOf(needle) !== -1;
          item.hidden = Boolean(needle) && !hit;
        });
      });
    });
    panel.querySelectorAll("form[data-pulse-range]").forEach((form) => {
      form.addEventListener("submit", () => {
        form.querySelectorAll("input:not([type=hidden])").forEach((input) => {
          if (!input.value) input.disabled = true;
        });
      });
    });
  }

  // ---------------------------------------------------------- form tabs
  // Fieldsets with the "tab" class, inlines with classes = ["tab"], or every
  // fieldset and inline when the ModelAdmin sets pulse_tabs = True, become
  // tabs. The tab holding the first error opens first; otherwise the URL
  // hash (#tab-2) or the first tab. Arrow keys, Home and End move between
  // tabs (ARIA tabs pattern). Two or more tabs are needed.
  function initTabs() {
    const form = document.querySelector("#content-main form");
    if (!form) return;
    const all = Boolean(form.querySelector("[data-pulse-tabs-all]"));
    const panels = [];
    form.querySelectorAll("fieldset.module, .inline-group").forEach((node) => {
      if (node.matches("fieldset") && node.closest(".inline-group, .pa-tabpanel")) return;
      if (node.matches("fieldset") && node.parentElement.closest("fieldset")) return;
      const own = node.matches(".inline-group") ? node.querySelector(":scope > fieldset.module, :scope > div > fieldset.module") : node;
      if (all || (own && own.classList.contains("tab"))) panels.push(node);
    });
    if (panels.length < 2) return;
    const strings = (document.getElementById("pulse-i18n") || { dataset: {} }).dataset;
    const list = el("div", "pa-tabs");
    list.setAttribute("role", "tablist");
    const tabs = panels.map((panel, index) => {
      const heading = panel.querySelector(".fieldset-heading, .inline-heading");
      const label = (heading && heading.textContent.trim()) || strings.tabGeneral || "General";
      const tab = el("button", "pa-tab", label);
      tab.type = "button";
      tab.id = "pa-tab-" + (index + 1);
      tab.setAttribute("role", "tab");
      panel.id = panel.id || "pa-tabpanel-" + (index + 1);
      panel.classList.add("pa-tabpanel");
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", tab.id);
      tab.setAttribute("aria-controls", panel.id);
      const errors = panel.querySelectorAll(".errorlist li").length;
      if (errors) {
        const badge = el("span", "pa-tab-errors", String(errors));
        badge.setAttribute("aria-label", (strings.tabErrors || "Errors") + ": " + errors);
        tab.appendChild(badge);
      }
      list.appendChild(tab);
      return tab;
    });
    panels[0].parentNode.insertBefore(list, panels[0]);

    function select(index, focus) {
      tabs.forEach((tab, i) => {
        const on = i === index;
        tab.setAttribute("aria-selected", String(on));
        tab.tabIndex = on ? 0 : -1;
        panels[i].classList.toggle("pa-tab-hidden", !on);
      });
      if (focus) tabs[index].focus();
    }

    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => {
        select(index, false);
        if (window.history && window.history.replaceState) {
          window.history.replaceState(null, "", "#tab-" + (index + 1));
        }
      });
    });
    list.addEventListener("keydown", (event) => {
      const current = tabs.indexOf(document.activeElement);
      if (current === -1) return;
      const moves = { ArrowRight: current + 1, ArrowLeft: current - 1, Home: 0, End: tabs.length - 1 };
      if (!(event.key in moves)) return;
      event.preventDefault();
      const next = (moves[event.key] + tabs.length) % tabs.length;
      tabs[next].click();
      tabs[next].focus();
    });

    const failing = panels.findIndex((panel) => panel.querySelector(".errorlist li"));
    const hashed = /^#tab-(\d+)$/.exec(window.location.hash);
    let start = 0;
    if (failing !== -1) start = failing;
    else if (hashed && +hashed[1] >= 1 && +hashed[1] <= tabs.length) start = +hashed[1] - 1;
    select(start, false);
  }

  // --------------------------------------------- related-object dialogs
  // Django opens "add", "change", "delete" and raw-id lookups in popup
  // windows. It fires a cancellable jQuery event first (django:show-related,
  // django:lookup-related); Pulse cancels it and loads the same URL in a
  // <dialog> iframe named as Django would name the window, so Django's own
  // dismiss…Popup() functions find the field. They call win.close(), which
  // does nothing for a frame, so each is wrapped to close the dialog too.
  // If the frame can't load (X-Frame-Options), Pulse falls back to Django's
  // popup window.
  function initModals() {
    const strings = document.getElementById("pulse-i18n");
    const jq = window.django && window.django.jQuery;
    if (!strings || !("relatedModals" in strings.dataset) || !jq) return;
    if (document.getElementsByName("_popup").length) return; // nested: real windows
    const proto = window.HTMLDialogElement && window.HTMLDialogElement.prototype;
    if (!proto || typeof proto.showModal !== "function") return;
    const open = [];

    function closeFor(win) {
      open.slice().forEach((entry) => {
        if (entry.frame.contentWindow === win) entry.close();
      });
    }

    [
      "dismissAddRelatedObjectPopup",
      "dismissChangeRelatedObjectPopup",
      "dismissDeleteRelatedObjectPopup",
      "dismissRelatedLookupPopup",
    ].forEach((name) => {
      const original = window[name];
      if (typeof original !== "function") return;
      window[name] = function (win) {
        const result = original.apply(this, arguments);
        closeFor(win);
        return result;
      };
    });

    function show(link, href, name, fallback) {
      const dialog = el("dialog", "pa-modal");
      dialog.setAttribute("aria-label", link.title || link.textContent.trim() || name);
      const head = el("div", "pa-modal-head");
      const title = el("span", "pa-modal-title", link.title || "");
      const close = el("button", "pa-icon-button pa-modal-close", "×");
      close.type = "button";
      close.setAttribute("aria-label", strings.dataset.close || "Close");
      head.appendChild(title);
      head.appendChild(close);
      const frame = el("iframe", "pa-modal-frame");
      frame.name = name;
      frame.setAttribute("data-pulse-modal-frame", "");
      frame.title = link.title || name;
      dialog.appendChild(head);
      dialog.appendChild(frame);
      document.body.appendChild(dialog);

      const entry = {
        frame,
        close() {
          const at = open.indexOf(entry);
          if (at !== -1) open.splice(at, 1);
          if (dialog.open) dialog.close();
          dialog.remove();
        },
      };
      open.push(entry);
      close.addEventListener("click", () => entry.close());
      dialog.addEventListener("cancel", () => entry.close());
      dialog.addEventListener("click", (event) => {
        if (event.target === dialog && event.detail !== 0) entry.close();
      });
      frame.addEventListener("load", () => {
        let doc = null;
        try {
          doc = frame.contentDocument;
        } catch (e) {
          doc = null;
        }
        if (!doc || !doc.body) {
          // Blocked by X-Frame-Options or a CSP: use a real window instead.
          entry.close();
          fallback();
          return;
        }
        const heading = doc.querySelector("#content h1, title");
        if (heading && heading.textContent.trim()) {
          title.textContent = heading.textContent.trim().split(" | ")[0];
          dialog.setAttribute("aria-label", title.textContent);
        }
      });
      frame.src = href;
      dialog.showModal();
      return dialog;
    }

    const doc = jq(document);
    doc.on("django:show-related", (event) => {
      const link = event.target;
      if (!link || !link.id || !event.href) return;
      event.preventDefault();
      const name = link.id.replace(/^(change|add|delete)_/, "") + "__1";
      show(link, event.href, name, () => window.showRelatedObjectPopup(link));
    });
    doc.on("django:lookup-related", (event) => {
      const link = event.target;
      if (!link || !link.id || !link.href) return;
      event.preventDefault();
      const url = new URL(link.href, window.location.href);
      url.searchParams.set("_popup", "1");
      const name = link.id.replace(/^lookup_/, "") + "__1";
      show(link, url.toString(), name, () => window.showRelatedObjectLookupPopup(link));
    });
  }

  function init() {
    const palette = initPalette();
    initShortcuts(palette);
    initSidebar();
    initDrawer();
    initPrefetch();
    initCharts();
    initDensity();
    initMenus();
    initPageJump();
    initPickers();
    initModals();
    initTabs();
    initFilters();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
