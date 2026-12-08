/*
 * Pulse Admin — saved views on change lists. A "Views" menu keeps named
 * filter, search and ordering combinations for each model, per user, in
 * this browser (localStorage). Loaded on change list pages only.
 */
"use strict";
(function () {
  // Never saved: the page, popup state and the error flag.
  const SKIP = ["p", "_popup", "_to_field", "e"];
  const LIMIT = 20;

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function clean(search) {
    const params = new URLSearchParams(search);
    SKIP.forEach((name) => params.delete(name));
    return params.toString();
  }

  function init() {
    const table = document.getElementById("result_list");
    const search = document.querySelector("#toolbar form > div");
    // pulse.js (loaded first) groups the list's buttons; join that group.
    const host =
      (search && search.querySelector(":scope > .pa-list-tools")) || search || document.querySelector("#changelist .actions");
    if (!host || document.body.classList.contains("popup")) return;
    const strings = (document.getElementById("pulse-i18n") || { dataset: {} }).dataset;
    const app = /(?:^|\s)app-(\S+)/.exec(document.body.className);
    const model = /(?:^|\s)model-(\S+)/.exec(document.body.className);
    if (!app || !model) return;
    const key = "pulse.views." + (strings.user || "0") + "." + app[1] + "." + model[1];
    const path = window.location.pathname;
    const here = clean(window.location.search);

    const load = () => {
      try {
        const value = JSON.parse(window.localStorage.getItem(key) || "[]");
        return Array.isArray(value) ? value.filter((v) => v && typeof v.name === "string" && typeof v.query === "string") : [];
      } catch (e) {
        return [];
      }
    };
    const save = (views) => {
      try {
        window.localStorage.setItem(key, JSON.stringify(views));
        return true;
      } catch (e) {
        return false;
      }
    };

    const wrap = el("span", "pa-columns pa-views");
    const button = el("button", "pa-density-toggle pa-columns-toggle", strings.views || "Views");
    button.type = "button";
    button.setAttribute("aria-expanded", "false");
    const menu = el("div", "pa-columns-menu pa-views-menu");
    menu.id = "pa-views-menu";
    menu.hidden = true;
    button.setAttribute("aria-controls", menu.id);
    const list = el("ul", "pa-views-list");
    // Not a <form>: the menu sits inside the search form.
    const adder = el("div", "pa-views-save");
    const name = el("input");
    name.type = "text";
    name.maxLength = 60;
    name.placeholder = strings.viewName || "Name this view";
    name.setAttribute("aria-label", name.placeholder);
    const add = el("button", "", strings.viewSave || "Save view");
    add.type = "button";
    adder.append(name, add);
    menu.append(list, adder);
    wrap.append(button, menu);
    host.appendChild(wrap);
    if (!table) adder.hidden = true; // nothing listed: nothing to save

    function render() {
      const views = load();
      list.textContent = "";
      if (!views.length) list.appendChild(el("li", "pa-views-empty", strings.viewsEmpty || "No saved views yet."));
      let active = false;
      views.forEach((view, index) => {
        const item = el("li", "pa-views-item");
        const link = el("a", "", view.name);
        link.href = path + (view.query ? "?" + view.query : "");
        if (view.query === here) {
          link.setAttribute("aria-current", "page");
          active = true;
        }
        const remove = el("button", "pa-views-delete", "×");
        remove.type = "button";
        remove.setAttribute("aria-label", (strings.viewDelete || "Delete view") + ": " + view.name);
        remove.addEventListener("click", () => {
          const next = load();
          next.splice(index, 1);
          save(next);
          render();
          name.focus();
        });
        item.append(link, remove);
        list.appendChild(item);
      });
      button.classList.toggle("pa-active", active);
    }

    function store() {
      const label = name.value.trim();
      if (!label) {
        name.focus();
        return;
      }
      // The same name replaces the old view; the newest come first.
      const views = load().filter((view) => view.name !== label);
      views.unshift({ name: label, query: here });
      save(views.slice(0, LIMIT));
      name.value = "";
      render();
    }

    add.addEventListener("click", store);
    name.addEventListener("keydown", (event) => {
      if (event.key !== "Enter") return;
      event.preventDefault(); // not the search form
      store();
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
    render();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
