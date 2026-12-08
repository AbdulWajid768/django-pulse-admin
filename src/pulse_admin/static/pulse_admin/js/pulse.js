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

  // The change list's own buttons (rows, columns, views) go in one group at
  // the end of the search bar, so they wrap onto a new line together rather
  // than leaving one behind. Without a search bar they join the actions bar.
  function addListTool(node) {
    const search = document.querySelector("#toolbar form > div");
    if (!search) {
      const actions = document.querySelector("#changelist .actions");
      if (actions) actions.appendChild(node);
      return;
    }
    let group = search.querySelector(":scope > .pa-list-tools");
    if (!group) {
      group = el("span", "pa-list-tools");
      search.appendChild(group);
    }
    group.appendChild(node);
  }

  // A short message in the corner, read out by screen readers. content is
  // text or nodes; kind is "success", "error", "warning" or "info". It goes
  // after a few seconds, but not while hovered or focused.
  function toastRegion() {
    let region = document.getElementById("pa-toasts");
    if (!region) {
      region = el("div", "pa-toasts");
      region.id = "pa-toasts";
      region.setAttribute("role", "status");
      region.setAttribute("aria-live", "polite");
      document.body.appendChild(region);
    }
    return region;
  }

  function notify(content, kind) {
    const strings = (document.getElementById("pulse-i18n") || { dataset: {} }).dataset;
    const toast = el("div", "pa-toast pa-toast-" + (kind || "info"));
    const text = el("div", "pa-toast-text");
    if (typeof content === "string") text.textContent = content;
    else text.append(...content);
    const close = el("button", "pa-toast-close");
    close.type = "button";
    close.setAttribute("aria-label", strings.dismiss || "Dismiss");
    close.appendChild(iconNode("x"));
    toast.append(text, close);
    toastRegion().appendChild(toast);
    const life = kind === "error" ? 10000 : 6000;
    let timer = window.setTimeout(() => toast.remove(), life);
    const hold = () => window.clearTimeout(timer);
    const resume = () => {
      if (toast.matches(":hover") || toast.contains(document.activeElement)) return;
      timer = window.setTimeout(() => toast.remove(), life / 2);
    };
    toast.addEventListener("mouseenter", hold);
    toast.addEventListener("focusin", hold);
    toast.addEventListener("mouseleave", resume);
    toast.addEventListener("focusout", resume);
    close.addEventListener("click", () => toast.remove());
    return toast;
  }

  // Django's success and info messages become toasts; warnings and errors
  // stay in the page, where they can't be missed.
  function initToasts() {
    const strings = (document.getElementById("pulse-i18n") || { dataset: {} }).dataset;
    const list = document.querySelector("ul.messagelist");
    if (!list || !("toasts" in strings)) return;
    const items = Array.from(list.querySelectorAll("li.success, li.info"));
    if (!items.length) return;
    toastRegion(); // the live region exists before anything is put in it
    items.forEach((item) => item.remove());
    if (!list.querySelector("li")) list.remove();
    window.setTimeout(() => {
      items.forEach((item) => notify(Array.from(item.childNodes), item.classList.contains("success") ? "success" : "info"));
    }, 120);
  }

  function iconNode(name) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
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

  // Ctrl/Cmd+K, plus (when KEYBOARD_SHORTCUTS is on) Ctrl/Cmd+S and
  // Ctrl/Cmd+Enter on forms and single keys: / ? n j k x [ ] and "g h".
  // Single keys can be turned off per browser in the "?" panel (WCAG 2.1.4).
  function initShortcuts(palette) {
    const strings = (document.getElementById("pulse-i18n") || { dataset: {} }).dataset;
    const enabled = "shortcuts" in strings;
    const singleKeys = () => enabled && store.get("shortcuts") !== "off";
    const dialog = document.getElementById("pulse-shortcuts");
    if (dialog) {
      const box = dialog.querySelector("[data-pulse-single-keys]");
      const list = dialog.querySelector("[data-pulse-single-keys-list]");
      const sync = () => {
        box.checked = singleKeys();
        list.classList.toggle("pa-off", !box.checked);
      };
      box.addEventListener("change", () => {
        store.set("shortcuts", box.checked ? "on" : "off");
        sync();
      });
      dialog.querySelectorAll("[data-pulse-modkey]").forEach((kbd) => (kbd.textContent = isMac ? "⌘" : "Ctrl"));
      dialog.addEventListener("click", (event) => {
        if (event.target === dialog && event.detail !== 0) dialog.close();
      });
      dialog.pulseOpen = () => {
        sync();
        if (!dialog.open) dialog.showModal();
      };
      document.querySelectorAll("[data-pulse-shortcuts-open]").forEach((button) =>
        button.addEventListener("click", () => {
          const menu = button.closest("details");
          if (menu) menu.removeAttribute("open");
          dialog.pulseOpen();
        })
      );
    }

    const click = (selector) => {
      const target = document.querySelector(selector);
      if (target) target.click();
      return Boolean(target);
    };
    let row = -1;
    let pendingG = 0;
    const rows = () => Array.from(document.querySelectorAll("#result_list tbody tr"));
    const focusRow = (step) => {
      const list = rows();
      if (!list.length) return false;
      row = Math.min(Math.max(row + step, 0), list.length - 1);
      list.forEach((tr, i) => tr.classList.toggle("pa-row-focus", i === row));
      const link = list[row].querySelector("th a, td a") || list[row].querySelector("input, a");
      if (link) link.focus();
      list[row].scrollIntoView({ block: "nearest" });
      return true;
    };

    document.addEventListener("keydown", (event) => {
      const key = event.key.toLowerCase();
      const mod = event.metaKey || event.ctrlKey;
      if (mod && key === "k") {
        if (palette) {
          event.preventDefault();
          palette.open();
        }
        return;
      }
      if (!enabled || event.altKey) return;
      if (mod && (key === "s" || key === "enter")) {
        const name = key === "s" ? "_continue" : "_save";
        const button = document.querySelector('#content-main form input[type=submit][name="' + name + '"]');
        if (button) {
          event.preventDefault();
          button.click();
        }
        return;
      }
      if (mod || !singleKeys() || isTyping(event.target) || event.defaultPrevented) return;
      if (document.querySelector("dialog[open]") && event.key !== "?") return;
      let handled = true;
      if (pendingG && key === "h") {
        const home = document.querySelector("#nav-sidebar .pa-side-home, #site-name a");
        if (home) window.location.href = home.href;
      } else if (event.key === "/") {
        const searchbar = document.getElementById("searchbar");
        if (searchbar) {
          searchbar.focus();
          searchbar.select();
        } else if (palette) palette.open();
        else handled = false;
      } else if (event.key === "?") {
        if (dialog) dialog.pulseOpen();
        else handled = false;
      } else if (key === "g") {
        window.clearTimeout(pendingG);
        pendingG = window.setTimeout(() => (pendingG = 0), 1200);
        return;
      } else if (key === "n") handled = click(".object-tools a.addlink");
      else if (key === "j") handled = focusRow(1);
      else if (key === "k") handled = focusRow(-1);
      else if (key === "x") {
        const tr = rows()[row];
        const box = tr && tr.querySelector("input.action-select");
        if (box) box.click();
        handled = Boolean(box);
      } else if (event.key === "[") handled = click(".paginator a[rel=prev]");
      else if (event.key === "]") handled = click(".paginator a[rel=next]");
      else handled = false;
      if (pendingG) {
        window.clearTimeout(pendingG);
        pendingG = 0;
      }
      if (handled) event.preventDefault();
    });
  }

  // ---------------------------------------------------- conditional fields
  // pulse_conditional_fields on the ModelAdmin: {"field": {"other": [values]}}
  // shows "field" only while every "other" field holds one of its values.
  // Hiding is cosmetic: validate on the server too. A field with an error
  // stays visible.
  function initConditions() {
    const data = document.getElementById("pulse-conditions");
    if (!data) return;
    let rules;
    try {
      rules = JSON.parse(data.textContent);
    } catch (e) {
      return;
    }
    const form = data.closest("form") || document;
    const valuesOf = (name) => {
      const inputs = Array.from(form.querySelectorAll('[name="' + name + '"]'));
      if (!inputs.length) return null; // read-only or not in the form
      const values = [];
      inputs.forEach((input) => {
        if (input.type === "checkbox") {
          if (inputs.length === 1) values.push(input.checked ? "true" : "false");
          else if (input.checked) values.push(input.value);
        } else if (input.type === "radio") {
          if (input.checked) values.push(input.value);
        } else if (input.tagName === "SELECT" && input.multiple) {
          Array.from(input.selectedOptions).forEach((option) => values.push(option.value));
        } else values.push(input.value);
      });
      return values.length ? values : [""];
    };
    const update = () => {
      Object.keys(rules).forEach((target) => {
        const show = Object.keys(rules[target]).every((source) => {
          const values = valuesOf(source);
          return values === null || values.some((value) => rules[target][source].indexOf(value) !== -1);
        });
        const boxes = form.querySelectorAll(".fieldBox.field-" + target);
        const rows = boxes.length ? boxes : form.querySelectorAll(".form-row.field-" + target);
        rows.forEach((row) => row.classList.toggle("pa-col-hidden", !show && !row.classList.contains("errors")));
      });
    };
    form.addEventListener("change", update);
    form.addEventListener("input", update);
    update();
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
    addListTool(button);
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
    // The language picker in the user menu.
    document.querySelectorAll("form[data-pulse-language] select").forEach((select) => {
      onChoose(select, () => select.form.submit());
    });
  }

  // A menu that acts as soon as it is picked with the mouse. From the
  // keyboard, arrowing through a closed <select> fires "change" on every
  // key in some browsers, so there it only shows an "Apply" button (or
  // Enter applies): nothing happens while the user is still choosing
  // (WCAG 3.2.2).
  function onChoose(select, apply) {
    let keyed = false;
    let button = null;
    select.addEventListener("pointerdown", () => (keyed = false));
    select.addEventListener("keydown", (event) => {
      if (event.key !== "Enter") {
        keyed = true;
        return;
      }
      event.preventDefault(); // never submits the form around it
      if (button && !button.hidden) apply();
    });
    select.addEventListener("change", () => {
      if (!keyed) {
        apply();
        return;
      }
      if (!button) {
        const strings = (document.getElementById("pulse-i18n") || { dataset: {} }).dataset;
        button = document.createElement("button");
        button.type = "button";
        button.className = "pa-apply";
        button.textContent = strings.apply || "Apply";
        button.addEventListener("click", apply);
        select.after(button);
      }
      button.hidden = false;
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

  // ------------------------------------------------------ rows per page
  // The paginator's "Rows" menu (PulseModelAdminMixin). The choice is kept
  // in a cookie the server reads, then the list reloads from page one.
  function initRows() {
    document.querySelectorAll("select[data-pulse-rows]").forEach((select) => {
      const label = select.closest("label");
      if (label) label.hidden = false;
      onChoose(select, () => {
        const name = select.dataset.pulseRows;
        document.cookie = name + "=" + encodeURIComponent(select.value) + "; path=/; max-age=31536000; SameSite=Lax";
        const params = new URLSearchParams(window.location.search);
        params.delete("p");
        window.location.search = params.toString();
      });
    });
  }

  // ---------------------------------------------------- column chooser
  // Hide change list columns. Saved in this browser per user and model;
  // any ModelAdmin. The first visible column can't be hidden last.
  function initColumns() {
    const table = document.getElementById("result_list");
    const host = document.querySelector("#toolbar form > div") || document.querySelector("#changelist .actions");
    if (!table || !table.tHead || !host) return;
    const strings = (document.getElementById("pulse-i18n") || { dataset: {} }).dataset;
    const heads = Array.from(table.tHead.rows[0].cells);
    const columns = heads
      .map((th, index) => {
        const match = /(?:^|\s)column-(\S+)/.exec(th.className);
        return match && match[1] !== "action-checkbox" ? { index, name: match[1], label: th.textContent.trim() || match[1] } : null;
      })
      .filter(Boolean);
    if (columns.length < 2) return;
    const app = /(?:^|\s)app-(\S+)/.exec(document.body.className);
    const model = /(?:^|\s)model-(\S+)/.exec(document.body.className);
    const key = "columns." + (strings.user || "0") + "." + (app ? app[1] : "") + "." + (model ? model[1] : "");
    let hidden = [];
    try {
      hidden = JSON.parse(store.get(key) || "[]");
    } catch (e) {
      hidden = [];
    }
    if (!Array.isArray(hidden)) hidden = [];

    const wrap = el("span", "pa-columns");
    const button = el("button", "pa-density-toggle pa-columns-toggle", strings.columns || "Columns");
    button.type = "button";
    button.setAttribute("aria-expanded", "false");
    const menu = el("div", "pa-columns-menu");
    menu.hidden = true;
    menu.id = "pa-columns-menu";
    button.setAttribute("aria-controls", menu.id);
    const boxes = columns.map((column) => {
      const label = el("label");
      const box = el("input");
      box.type = "checkbox";
      box.value = column.name;
      label.append(box, document.createTextNode(" " + column.label));
      menu.appendChild(label);
      return box;
    });
    const reset = el("button", "pa-columns-reset", strings.columnsReset || "Show all");
    reset.type = "button";
    menu.appendChild(reset);
    wrap.append(button, menu);
    addListTool(wrap);

    const apply = () => {
      // Never hide them all.
      if (columns.every((c) => hidden.indexOf(c.name) !== -1)) hidden = [];
      columns.forEach((column, i) => {
        const off = hidden.indexOf(column.name) !== -1;
        boxes[i].checked = !off;
        Array.from(table.rows).forEach((row) => {
          const cell = row.cells[column.index];
          if (cell) cell.classList.toggle("pa-col-hidden", off);
        });
      });
      const shown = boxes.filter((b) => b.checked);
      boxes.forEach((b) => (b.disabled = shown.length === 1 && b.checked));
      button.classList.toggle("pa-active", hidden.length > 0);
    };
    const save = () => store.set(key, JSON.stringify(hidden));
    boxes.forEach((box) =>
      box.addEventListener("change", () => {
        hidden = boxes.filter((b) => !b.checked).map((b) => b.value);
        save();
        apply();
      })
    );
    reset.addEventListener("click", () => {
      hidden = [];
      save();
      apply();
    });
    const toggle = (open) => {
      menu.hidden = !open;
      button.setAttribute("aria-expanded", String(open));
    };
    button.addEventListener("click", () => toggle(menu.hidden));
    document.addEventListener("click", (event) => {
      if (!menu.hidden && !wrap.contains(event.target)) toggle(false);
    });
    wrap.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !menu.hidden) {
        event.stopPropagation();
        toggle(false);
        button.focus();
      }
    });
    apply();
  }

  // ------------------------------------------------- drag and drop rows
  // A handle on each row: drag it, or focus it and press the up and down
  // arrows. moved() runs after each change of order.
  function makeSortable(rows, place, moved, label) {
    const handleFor = (row) => {
      if (row.querySelector(".pa-drag")) return;
      const handle = el("button", "pa-drag");
      handle.type = "button";
      handle.setAttribute("aria-label", label);
      handle.title = label;
      handle.appendChild(iconNode("grip"));
      place(row).prepend(handle);
      handle.addEventListener("keydown", (event) => {
        if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
        event.preventDefault();
        const list = rows();
        const at = list.indexOf(row);
        const other = list[at + (event.key === "ArrowUp" ? -1 : 1)];
        if (!other) return;
        if (event.key === "ArrowUp") other.before(row);
        else other.after(row);
        handle.focus();
        moved();
      });
      handle.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        event.preventDefault();
        const before = rows().slice();
        row.classList.add("pa-dragging");
        const move = (e) => {
          for (const other of rows()) {
            if (other === row) continue;
            const box = other.getBoundingClientRect();
            if (e.clientY < box.top || e.clientY > box.bottom) continue;
            if (e.clientY < box.top + box.height / 2) other.before(row);
            else other.after(row);
            break;
          }
        };
        const up = () => {
          document.removeEventListener("pointermove", move);
          document.removeEventListener("pointerup", up);
          document.removeEventListener("pointercancel", up);
          row.classList.remove("pa-dragging");
          const after = rows();
          if (after.some((r, i) => r !== before[i])) moved();
        };
        document.addEventListener("pointermove", move);
        document.addEventListener("pointerup", up);
        document.addEventListener("pointercancel", up);
      });
    };
    rows().forEach(handleFor);
    return handleFor;
  }

  // Change list rows (pulse_sortable on the ModelAdmin): the new order is
  // saved at once; on failure the rows go back where they were.
  function initSortableList() {
    const data = document.getElementById("pulse-sortable");
    const table = document.getElementById("result_list");
    if (!data || !table || !table.tBodies[0]) return;
    let config;
    try {
      config = JSON.parse(data.textContent);
    } catch (e) {
      return;
    }
    const strings = (document.getElementById("pulse-i18n") || { dataset: {} }).dataset;
    const body = table.tBodies[0];
    const all = Array.from(body.rows);
    if (all.length !== config.ids.length || all.length < 2) return;
    all.forEach((row, i) => (row.dataset.pulsePk = config.ids[i]));
    const rows = () => Array.from(body.rows);
    let saved = rows();
    table.classList.add("pa-sortable");
    makeSortable(
      rows,
      (row) => row.cells[row.querySelector(".action-checkbox") ? 1 : 0] || row.cells[0],
      () => {
        const form = new FormData();
        rows().forEach((row) => form.append("ids", row.dataset.pulsePk));
        const restore = () => saved.forEach((row) => body.appendChild(row));
        fetch(config.url, {
          method: "POST",
          body: form,
          headers: { "X-CSRFToken": config.csrf },
          credentials: "same-origin",
        })
          .then((response) => {
            if (!response.ok) throw new Error(String(response.status));
            saved = rows();
            notify(strings.orderSaved || "Order saved", "success");
          })
          .catch(() => {
            restore();
            notify(strings.orderFailed || "The new order could not be saved", "error");
          });
      },
      strings.move || "Move"
    );
  }

  // Inlines (pulse_sortable on the InlineModelAdmin): the order field is
  // renumbered 1, 2, 3… in page order, counting only rows that are saved
  // or filled in, and its column is hidden.
  function initSortableInlines() {
    document.querySelectorAll("[data-pulse-sortable-inline]").forEach((marker) => {
      const prefix = marker.dataset.pulseSortableInline;
      const field = marker.dataset.field;
      const group = document.getElementById(prefix + "-group");
      if (!group || !group.querySelector('[name^="' + prefix + '-"][name$="-' + field + '"]')) return;
      const strings = (document.getElementById("pulse-i18n") || { dataset: {} }).dataset;
      const tabular = Boolean(group.querySelector("table"));
      const container = tabular ? group.querySelector("tbody") : group.querySelector("fieldset.module") || group;
      const selector = tabular ? "tr.form-row:not(.empty-form)" : ".inline-related:not(.empty-form)";
      const rows = () => Array.from(container.children).filter((row) => row.matches(selector));
      const orderInput = (row) => row.querySelector('[name$="-' + field + '"]');
      const filledIn = (row) =>
        row.classList.contains("has_original") ||
        Array.from(row.querySelectorAll("input, select, textarea")).some((input) => {
          if (input === orderInput(row) || input.type === "hidden" || /-DELETE$/.test(input.name)) return false;
          if (input.type === "checkbox" || input.type === "radio") return input.checked !== input.defaultChecked;
          if (input.tagName === "SELECT") return Array.from(input.options).some((o) => o.selected !== o.defaultSelected);
          return input.value !== input.defaultValue;
        });
      const renumber = () => {
        let n = 0;
        rows().forEach((row) => {
          const input = orderInput(row);
          if (input && filledIn(row)) input.value = String(++n);
        });
      };
      group.classList.add("pa-sortable");
      group.querySelectorAll(".column-" + field + ", .field-" + field).forEach((cell) => cell.classList.add("pa-col-hidden"));
      const place = (row) => (tabular ? row.querySelector("td.original") || row.cells[0] : row.querySelector("h3") || row);
      const add = makeSortable(rows, place, renumber, strings.move || "Move");
      // Rows added with "Add another".
      document.addEventListener("formset:added", (event) => {
        const row = event.target;
        if (row && row.matches && row.matches(selector) && group.contains(row)) {
          row.querySelectorAll(".field-" + field).forEach((cell) => cell.classList.add("pa-col-hidden"));
          add(row);
        }
      });
      const form = group.closest("form");
      if (form) form.addEventListener("submit", renumber);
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
    collapseFiltersOnPhone(panel);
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

  // On a phone the filter panel sits above the rows. It starts folded to its
  // "Filter" heading (open when a filter is in use), so the rows come first.
  function collapseFiltersOnPhone(panel) {
    const title = panel.querySelector(":scope > h2");
    if (!title || !window.matchMedia || !window.matchMedia("(max-width: 767px)").matches) return;
    const active =
      Boolean(document.querySelector("#changelist .pa-chips")) ||
      Array.from(panel.querySelectorAll("details ul")).some((list) => {
        const chosen = list.querySelector("li.selected");
        return Boolean(chosen) && chosen !== list.querySelector("li");
      });
    const button = el("button", "pa-filter-toggle", title.textContent.trim());
    button.type = "button";
    title.textContent = "";
    title.appendChild(button);
    const show = (open) => {
      panel.classList.toggle("pa-filter-collapsed", !open);
      button.setAttribute("aria-expanded", String(open));
    };
    show(active);
    button.addEventListener("click", () => show(panel.classList.contains("pa-filter-collapsed")));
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
    initRows();
    initColumns();
    initSortableList();
    initSortableInlines();
    initConditions();
    initToasts();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
