/*
 * Pulse Admin — each user's dashboard layout. "Customize" lets them move
 * widgets earlier or later and hide them; the layout is kept in this
 * browser (localStorage). Runs right after the widgets, before the first
 * paint, so a hidden widget never flashes.
 */
"use strict";
(function () {
  const grid = document.getElementById("content-main");
  const strings = (document.getElementById("pulse-dashboard-i18n") || { dataset: {} }).dataset;
  if (!grid) return;
  const key = "pulse.dashboard." + (strings.user || "0");
  const sections = () => Array.from(grid.querySelectorAll(":scope > [data-pulse-widget]"));
  const original = sections();
  let editing = false;

  function read() {
    try {
      const value = JSON.parse(window.localStorage.getItem(key) || "{}");
      return {
        order: Array.isArray(value.order) ? value.order : [],
        hidden: Array.isArray(value.hidden) ? value.hidden : [],
      };
    } catch (e) {
      return { order: [], hidden: [] };
    }
  }

  function write(layout) {
    try {
      window.localStorage.setItem(key, JSON.stringify(layout));
    } catch (e) {
      /* storage unavailable: the layout lasts for this page only */
    }
  }

  let layout = read();

  // Saved order first; widgets added since keep their place at the end.
  function apply() {
    const byId = new Map(original.map((section) => [section.dataset.pulseWidget, section]));
    const placed = layout.order.filter((id) => byId.has(id)).map((id) => byId.get(id));
    const rest = original.filter((section) => placed.indexOf(section) === -1);
    placed.concat(rest).forEach((section) => grid.appendChild(section));
    original.forEach((section) => {
      const off = layout.hidden.indexOf(section.dataset.pulseWidget) !== -1;
      section.hidden = off && !editing;
      section.classList.toggle("pa-widget-off", off);
      const toggle = section.querySelector(".pa-widget-hide");
      if (toggle) {
        toggle.textContent = off ? strings.show || "Show" : strings.hide || "Hide";
        toggle.setAttribute("aria-pressed", String(off));
      }
    });
    fill();
  }

  function save() {
    layout.order = sections().map((section) => section.dataset.pulseWidget);
    write(layout);
    fill();
  }

  // The last widget on a row widens to the row's end, so a lone half-width
  // widget (after hiding, moving or a narrower window) never leaves a hole.
  // Widths are set through the CSSOM, which a strict CSP allows.
  function fill() {
    const shown = sections().filter((section) => !section.hidden);
    shown.forEach((section) => (section.style.gridColumn = ""));
    const style = window.getComputedStyle(grid);
    const columns = (style.gridTemplateColumns || "").split(" ").filter(Boolean).length;
    if (columns < 2 || !shown.length) return;
    const gap = parseFloat(style.columnGap) || 0;
    const box = grid.getBoundingClientRect();
    const step = (box.width - gap * (columns - 1)) / columns + gap;
    if (!(step > 0)) return;
    const rtl = style.direction === "rtl";
    shown.forEach((section, index) => {
      const rect = section.getBoundingClientRect();
      const next = shown[index + 1];
      if (next && next.getBoundingClientRect().top < rect.bottom) return; // not last on its row
      const spare = Math.round((rtl ? rect.left - box.left : box.right - rect.right) / step);
      if (spare > 0) section.style.gridColumn = "span " + (Math.round((rect.width + gap) / step) + spare);
    });
  }

  function button(className, text, label) {
    const node = document.createElement("button");
    node.type = "button";
    node.className = className;
    node.textContent = text;
    if (label) {
      node.setAttribute("aria-label", label);
      node.title = label;
    }
    return node;
  }

  function addTools(section) {
    const name = section.getAttribute("aria-label") || "";
    const tools = document.createElement("div");
    tools.className = "pa-widget-tools";
    const earlier = button("pa-widget-move", "←", (strings.earlier || "Move earlier") + ": " + name);
    const later = button("pa-widget-move", "→", (strings.later || "Move later") + ": " + name);
    const hide = button("pa-widget-hide", strings.hide || "Hide");
    hide.setAttribute("aria-label", (strings.hide || "Hide") + ": " + name);
    earlier.addEventListener("click", () => {
      const before = section.previousElementSibling;
      if (before && before.dataset.pulseWidget) grid.insertBefore(section, before);
      save();
      earlier.focus();
    });
    later.addEventListener("click", () => {
      const after = section.nextElementSibling;
      if (after && after.dataset.pulseWidget) grid.insertBefore(after, section);
      save();
      later.focus();
    });
    hide.addEventListener("click", () => {
      const id = section.dataset.pulseWidget;
      const at = layout.hidden.indexOf(id);
      if (at === -1) layout.hidden.push(id);
      else layout.hidden.splice(at, 1);
      write(layout);
      apply();
    });
    tools.append(earlier, later, hide);
    section.prepend(tools);
  }

  apply();
  if (window.ResizeObserver) {
    let width = 0;
    new window.ResizeObserver((entries) => {
      const now = Math.round(entries[0].contentRect.width);
      if (now !== width) {
        width = now;
        fill();
      }
    }).observe(grid);
  }

  const toggle = document.querySelector("[data-pulse-customize]");
  if (!toggle) return;
  toggle.hidden = false;
  const label = toggle.querySelector("span") || toggle;
  const reset = button("button pa-button-secondary pa-dashboard-reset", strings.reset || "Reset layout");
  reset.hidden = true;
  toggle.after(reset);
  reset.addEventListener("click", () => {
    layout = { order: [], hidden: [] };
    try {
      window.localStorage.removeItem(key);
    } catch (e) {
      /* ignore */
    }
    apply();
  });
  toggle.addEventListener("click", () => {
    editing = !editing;
    if (editing && !grid.querySelector(".pa-widget-tools")) original.forEach(addTools);
    grid.classList.toggle("pa-customizing", editing);
    toggle.setAttribute("aria-pressed", String(editing));
    label.textContent = editing ? strings.done || "Done" : strings.customize || "Customize";
    reset.hidden = !editing;
    apply();
  });
})();
