// Unit tests for pulse.js using Node's built-in test runner and jsdom.
// Run with:  cd tests/js && npm install && npm test
"use strict";

const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { JSDOM, VirtualConsole } = require("jsdom");

const SCRIPT = fs.readFileSync(
  path.join(__dirname, "../../src/pulse_admin/static/pulse_admin/js/pulse.js"),
  "utf8"
);

const PALETTE = `
  <button data-pulse-palette-open><kbd data-pulse-mod>Ctrl K</kbd></button>
  <script type="application/json" id="pulse-palette-data">[
    {"title": "Orders", "subtitle": "Shop", "url": "/admin/shop/order/", "icon": "cart", "kind": "model"},
    {"title": "Add orders", "subtitle": "Shop", "url": "/admin/shop/order/add/", "icon": "plus", "kind": "action"},
    {"title": "Customers", "subtitle": "Shop", "url": "/admin/shop/customer/", "icon": "users", "kind": "model"},
    {"title": "Groups", "subtitle": "Authentication", "url": "/admin/auth/group/", "icon": "shield", "kind": "model"}
  ]</script>
  <dialog id="pulse-palette" data-search-url="/admin/pulse-admin/search/" data-min-length="2">
    <input id="pulse-palette-input">
    <ul id="pulse-palette-results"></ul>
    <p id="pulse-palette-i18n" data-empty="No matches" data-navigate="Go to" data-see-all="See all results"></p>
  </dialog>`;

const SIDEBAR = `
  <nav id="nav-sidebar">
    <input id="nav-filter">
    <div class="module" data-pulse-app="auth"><table><caption><button data-pulse-app-toggle aria-expanded="true"></button></caption>
      <tbody><tr><th scope="row"><a href="/g/">Groups</a></th></tr></tbody></table></div>
    <div class="module current-app" data-pulse-app="shop"><table><caption><button data-pulse-app-toggle aria-expanded="true"></button></caption>
      <tbody><tr><th scope="row"><a href="/o/">Orders</a></th></tr></tbody></table></div>
  </nav>`;

const CHART = `
  <figure class="pa-chart" data-pulse-chart='{"labels":["Mon","Tue","Wed","Thu"],"series":[{"name":"Orders","slot":1,"values":[1,2,3,4]},{"name":"Refunds","slot":2,"values":[0,1,0,1234]}]}'>
    <div class="pa-chart-plot"><div class="pa-crosshair" hidden></div><div class="pa-tooltip" hidden></div></div>
  </figure>
  <figure class="pa-chart" data-pulse-chart='not json'><div class="pa-chart-plot"></div></figure>
  <figure class="pa-chart" data-pulse-chart='{"labels":[],"series":[]}'><div class="pa-chart-plot"></div></figure>`;

const CHANGELIST = `
  <div id="toolbar"><form><div><input id="searchbar"></div></form></div>
  <div id="changelist"><div class="results"><table></table></div></div>
  <span id="pulse-i18n" data-density-compact="Compact" data-density-comfortable="Comfortable"></span>`;

const MENU = `<details class="pa-user-menu" open><summary>me</summary><div class="pa-menu"><a href="#">x</a></div></details><p id="outside">outside</p>`;

async function setup(
  body,
  { storage = {}, fetchImpl, brokenStorage = false, platform = "Linux x86_64", before } = {}
) {
  const virtualConsole = new VirtualConsole(); // swallow jsdom "not implemented" noise
  const navigations = []; // jsdom can't navigate; it reports each attempt instead
  virtualConsole.on("jsdomError", (error) => {
    if (/navigation/.test(error.message)) navigations.push(error);
  });
  const dom = new JSDOM(`<!DOCTYPE html><html><body>${body}</body></html>`, {
    url: "http://localhost/admin/",
    runScripts: "outside-only",
    pretendToBeVisual: true,
    virtualConsole,
  });
  const { window } = dom;
  await new Promise((resolve) => setTimeout(resolve, 0)); // let jsdom finish parsing
  Object.defineProperty(window.navigator, "platform", { value: platform, configurable: true });
  if (brokenStorage) {
    Object.defineProperty(window, "localStorage", {
      get() {
        throw new Error("SecurityError");
      },
    });
  } else {
    for (const [key, value] of Object.entries(storage)) window.localStorage.setItem(key, value);
  }
  const proto = window.HTMLDialogElement.prototype;
  proto.showModal = function () {
    this.setAttribute("open", "");
  };
  proto.close = function () {
    this.removeAttribute("open");
  };
  window.HTMLElement.prototype.scrollIntoView = function () {};
  window.opened = [];
  window.open = (url, target) => window.opened.push([url, target]);
  window.fetch = fetchImpl || (() => new Promise(() => {}));
  window.AbortController = class {
    constructor() {
      this.signal = { aborted: false };
    }
    abort() {
      this.signal.aborted = true;
    }
  };
  window.navigations = navigations;
  if (before) before(window);
  window.eval(SCRIPT);
  return window;
}

// A controllable matchMedia: `media.matches` flips, `media.fire()` notifies.
function fakeMedia(matches) {
  const listeners = [];
  return {
    matches,
    addEventListener: (_name, fn) => listeners.push(fn),
    fire() {
      listeners.forEach((fn) => fn());
    },
  };
}

function key(window, target, keyName, extra = {}) {
  const event = new window.KeyboardEvent("keydown", { key: keyName, bubbles: true, cancelable: true, ...extra });
  target.dispatchEvent(event);
  return event;
}

const tick = (ms = 0) => new Promise((resolve) => setTimeout(resolve, ms));

function titles(window) {
  return [...window.document.querySelectorAll(".pa-palette-item .pa-palette-title")].map((n) => n.textContent);
}

// --------------------------------------------------------------- palette

test("Ctrl+K opens the palette with model shortcuts", async () => {
  const window = await setup(PALETTE);
  const dialog = window.document.getElementById("pulse-palette");
  assert.equal(dialog.open, false);
  const event = key(window, window.document.body, "k", { ctrlKey: true });
  assert.equal(event.defaultPrevented, true);
  assert.equal(dialog.open, true);
  assert.deepEqual(titles(window), ["Orders", "Customers", "Groups"]);
  assert.equal(window.document.querySelector(".pa-palette-group").textContent, "Go to");
  assert.equal(window.document.querySelector("[data-pulse-mod]").textContent, "Ctrl K");
  // opening again while open is a no-op
  key(window, window.document.body, "k", { metaKey: true });
  assert.equal(dialog.open, true);
});

test("shows the Mac shortcut label on Apple platforms", async () => {
  const window = await setup(PALETTE, { platform: "MacIntel" });
  assert.equal(window.document.querySelector("[data-pulse-mod]").textContent, "⌘K");
});

test("typing filters and ranks static items; arrows move the selection", async () => {
  const window = await setup(PALETTE);
  window.document.querySelector("[data-pulse-palette-open]").click();
  const input = window.document.getElementById("pulse-palette-input");
  input.value = "or";
  input.dispatchEvent(new window.Event("input"));
  // "Orders" starts with "or" (rank 3); "Add orders" contains it (rank 2)
  assert.deepEqual(titles(window), ["Orders", "Add orders"]);
  const items = window.document.querySelectorAll(".pa-palette-item");
  assert.equal(items[0].getAttribute("aria-selected"), "true");
  assert.equal(input.getAttribute("aria-activedescendant"), items[0].id);
  key(window, input, "ArrowDown");
  assert.equal(items[1].getAttribute("aria-selected"), "true");
  key(window, input, "ArrowDown"); // wraps around
  assert.equal(items[0].getAttribute("aria-selected"), "true");
  key(window, input, "ArrowUp");
  assert.equal(items[1].getAttribute("aria-selected"), "true");
  items[0].dispatchEvent(new window.MouseEvent("mousemove", { bubbles: true }));
  assert.equal(items[0].getAttribute("aria-selected"), "true");
  key(window, input, "Enter", { metaKey: true });
  assert.deepEqual(window.opened, [["http://localhost/admin/shop/order/", "_blank"]]);
  key(window, input, "Tab"); // other keys are ignored
});

test("subtitle matches and the empty state", async () => {
  const window = await setup(PALETTE);
  window.document.querySelector("[data-pulse-palette-open]").click();
  const input = window.document.getElementById("pulse-palette-input");
  input.value = "authent";
  input.dispatchEvent(new window.Event("input"));
  assert.deepEqual(titles(window), ["Groups"]);
  input.value = "zzzz";
  input.dispatchEvent(new window.Event("input"));
  assert.equal(window.document.querySelector(".pa-palette-empty").textContent, "No matches");
  assert.equal(input.hasAttribute("aria-activedescendant"), false);
  key(window, input, "Enter"); // nothing to open
  assert.deepEqual(window.opened, []);
});

test("remote results are merged with a 'see all' link per model", async () => {
  const calls = [];
  const fetchImpl = (url) => {
    calls.push(url);
    return Promise.resolve({
      ok: true,
      json: () =>
        Promise.resolve({
          groups: [
            { title: "Customers", icon: "users", url: "/admin/shop/customer/?q=ava", items: [{ title: "Ava Khan", url: "/c/1/" }] },
            { title: "Notes", icon: "file", url: null, items: [{ title: "ava note", url: "/n/1/" }] },
          ],
        }),
    });
  };
  const window = await setup(PALETTE, { fetchImpl });
  window.document.querySelector("[data-pulse-palette-open]").click();
  const input = window.document.getElementById("pulse-palette-input");
  input.value = "a"; // below min length: no request
  input.dispatchEvent(new window.Event("input"));
  input.value = "ava";
  input.dispatchEvent(new window.Event("input"));
  await tick(200);
  assert.deepEqual(calls, ["/admin/pulse-admin/search/?q=ava"]);
  assert.deepEqual(titles(window), ["Ava Khan", "See all results (Customers)", "ava note"]);
  const groups = [...window.document.querySelectorAll(".pa-palette-group")].map((n) => n.textContent);
  assert.deepEqual(groups, ["Customers", "Notes"]);
  assert.ok(window.document.querySelector('use[href="#pa-i-users"]'));
});

test("stale or failed remote responses are ignored", async () => {
  let resolveFirst;
  const responses = [
    new Promise((resolve) => (resolveFirst = resolve)),
    Promise.resolve({ ok: false, status: 500 }),
  ];
  const window = await setup(PALETTE, { fetchImpl: () => responses.shift() });
  window.document.querySelector("[data-pulse-palette-open]").click();
  const input = window.document.getElementById("pulse-palette-input");
  input.value = "cust";
  input.dispatchEvent(new window.Event("input"));
  await tick(200);
  input.value = "custo";
  input.dispatchEvent(new window.Event("input"));
  await tick(200);
  resolveFirst({ ok: true, json: () => Promise.resolve({ groups: [{ title: "X", items: [{ title: "stale" }] }] }) });
  await tick(10);
  assert.deepEqual(titles(window), ["Customers"]);
});

test("clicking the backdrop closes the palette", async () => {
  const window = await setup(PALETTE);
  const dialog = window.document.getElementById("pulse-palette");
  window.document.querySelector("[data-pulse-palette-open]").click();
  dialog.querySelector("input").click();
  assert.equal(dialog.open, true);
  dialog.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  assert.equal(dialog.open, false);
});

test("without palette markup the trigger is hidden and shortcuts are inert", async () => {
  const window = await setup(`<button data-pulse-palette-open>search</button>`);
  assert.equal(window.document.querySelector("[data-pulse-palette-open]").hidden, true);
  const event = key(window, window.document.body, "k", { ctrlKey: true });
  assert.equal(event.defaultPrevented, false);
  assert.equal(key(window, window.document.body, "/").defaultPrevented, false);
});

test("invalid palette JSON falls back to an empty list", async () => {
  const window = await setup(PALETTE.replace(/\[\s*\{"title": "Orders"[\s\S]*?\]<\/script>/, "{oops</script>"));
  window.document.querySelector("[data-pulse-palette-open]").click();
  assert.equal(window.document.querySelector(".pa-palette-empty").textContent, "No matches");
});

// ------------------------------------------------------------- shortcuts

test("'/' focuses the change list search, else opens the palette", async () => {
  const window = await setup(PALETTE + CHANGELIST);
  const searchbar = window.document.getElementById("searchbar");
  assert.equal(key(window, window.document.body, "/").defaultPrevented, true);
  assert.equal(window.document.activeElement, searchbar);
  // typing "/" inside an input is left alone
  assert.equal(key(window, searchbar, "/").defaultPrevented, false);
  assert.equal(key(window, window.document.body, "/", { ctrlKey: true }).defaultPrevented, false);

  const other = await setup(PALETTE);
  key(other, other.document.body, "/");
  assert.equal(other.document.getElementById("pulse-palette").open, true);
});

// --------------------------------------------------------------- sidebar

test("app groups collapse, persist, and the current app stays open", async () => {
  const window = await setup(SIDEBAR, { storage: { "pulse.collapsedApps": '["shop"]' } });
  const [auth, shop] = window.document.querySelectorAll("[data-pulse-app]");
  assert.equal(shop.classList.contains("is-collapsed"), false); // current app wins
  auth.querySelector("[data-pulse-app-toggle]").click();
  assert.equal(auth.classList.contains("is-collapsed"), true);
  assert.equal(auth.querySelector("button").getAttribute("aria-expanded"), "false");
  assert.deepEqual(JSON.parse(window.localStorage.getItem("pulse.collapsedApps")), ["shop", "auth"]);
  auth.querySelector("[data-pulse-app-toggle]").click();
  assert.deepEqual(JSON.parse(window.localStorage.getItem("pulse.collapsedApps")), ["shop"]);

  const restored = await setup(SIDEBAR, { storage: { "pulse.collapsedApps": '["auth"]' } });
  assert.equal(restored.document.querySelector('[data-pulse-app="auth"]').classList.contains("is-collapsed"), true);
});

test("filtering hides apps whose rows Django's filter hid", async () => {
  const window = await setup(SIDEBAR, { storage: { "pulse.collapsedApps": "not json" } });
  const filter = window.document.getElementById("nav-filter");
  const auth = window.document.querySelector('[data-pulse-app="auth"]');
  auth.querySelector("tr").style.display = "none"; // what Django's nav_sidebar.js does
  filter.value = "ord";
  filter.dispatchEvent(new window.Event("input"));
  await tick();
  assert.equal(auth.classList.contains("is-filtered-out"), true);
  filter.value = "";
  filter.dispatchEvent(new window.Event("input"));
  await tick();
  assert.equal(auth.classList.contains("is-filtered-out"), false);
});

test("a sidebar without a filter box still collapses", async () => {
  const window = await setup(SIDEBAR.replace('<input id="nav-filter">', ""));
  window.document.querySelector("[data-pulse-app-toggle]").click();
  assert.equal(window.document.querySelector("[data-pulse-app]").classList.contains("is-collapsed"), true);
});

// ---------------------------------------------------------- phone drawer

const DRAWER = `<button id="toggle-nav-sidebar">≡</button>${SIDEBAR}<p id="outside">page</p>`;

test("on phones the sidebar toggle opens a drawer without Django's handler", async () => {
  const media = fakeMedia(true);
  let djangoClicks = 0;
  const window = await setup(DRAWER, {
    before(w) {
      w.matchMedia = () => media;
      w.document.getElementById("toggle-nav-sidebar").addEventListener("click", () => djangoClicks++);
    },
  });
  const root = window.document.documentElement;
  const toggle = window.document.getElementById("toggle-nav-sidebar");
  toggle.click();
  assert.equal(root.classList.contains("pa-drawer-open"), true);
  assert.equal(toggle.getAttribute("aria-expanded"), "true");
  assert.equal(djangoClicks, 0);
  window.document.querySelector("#nav-sidebar a").click(); // inside: stays open
  assert.equal(root.classList.contains("pa-drawer-open"), true);
  window.document.getElementById("outside").click();
  assert.equal(root.classList.contains("pa-drawer-open"), false);
  window.document.getElementById("outside").click(); // closed: nothing to do
  toggle.click();
  key(window, window.document.body, "a"); // other keys are ignored
  assert.equal(root.classList.contains("pa-drawer-open"), true);
  key(window, window.document.body, "Escape");
  assert.equal(root.classList.contains("pa-drawer-open"), false);
  assert.equal(window.document.activeElement, toggle);
  key(window, window.document.body, "Escape"); // already closed
  toggle.click();
  media.fire(); // rotating to a wide screen closes the drawer
  assert.equal(root.classList.contains("pa-drawer-open"), false);
  media.fire();
});

test("on wide screens the toggle is left to Django", async () => {
  let djangoClicks = 0;
  const window = await setup(DRAWER, {
    before(w) {
      w.matchMedia = () => ({ matches: false });
      w.document.getElementById("toggle-nav-sidebar").addEventListener("click", () => djangoClicks++);
    },
  });
  window.document.getElementById("toggle-nav-sidebar").click();
  assert.equal(djangoClicks, 1);
  assert.equal(window.document.documentElement.classList.contains("pa-drawer-open"), false);
});

test("the drawer needs a toggle, a sidebar and matchMedia", async () => {
  const noMedia = await setup(DRAWER, {
    before(w) {
      w.matchMedia = undefined;
    },
  });
  noMedia.document.getElementById("toggle-nav-sidebar").click();
  assert.equal(noMedia.document.documentElement.classList.contains("pa-drawer-open"), false);
  await setup(SIDEBAR, { before: (w) => (w.matchMedia = () => fakeMedia(true)) });
});

// -------------------------------------------------------------- prefetch

const PAGE_JUMP = `<form id="actions" method="post"><nav class="paginator">
  <label class="pa-page-jump" hidden>Page <input type="number" min="1" max="16" value="3" data-pulse-page-jump> of 16</label>
</nav></form>`;

test("the page box appears with JS and Enter goes to the page, clamped", async () => {
  const window = await setup(PAGE_JUMP);
  const doc = window.document;
  const input = doc.querySelector("[data-pulse-page-jump]");
  assert.equal(doc.querySelector(".pa-page-jump").hidden, false);
  let submitted = false;
  doc.getElementById("actions").addEventListener("submit", () => (submitted = true));

  input.value = "7";
  assert.equal(key(window, input, "a").defaultPrevented, false); // other keys type as usual
  assert.equal(window.navigations.length, 0);

  input.value = "99";
  assert.equal(key(window, input, "Enter").defaultPrevented, true); // never submits the actions form
  assert.equal(input.value, "16");
  assert.equal(window.navigations.length, 1);
  assert.equal(submitted, false);

  input.value = "";
  key(window, input, "Enter");
  assert.equal(input.value, "1");
});

test("a page box outside a label still works", async () => {
  const window = await setup('<input type="number" data-pulse-page-jump value="0">');
  const input = window.document.querySelector("input");
  key(window, input, "Enter");
  assert.equal(input.value, "1"); // no max: one page
});

const PICKER = `<dialog class="calendarbox module" open><table><tr><td><a href="#" id="day">1</a></td></tr></table>
  <p class="calendar-cancel"><a href="#" id="cancel">Cancel</a></p></dialog>`;

function clickAt(window, target, x, y, detail = 1) {
  const event = new window.MouseEvent("click", { bubbles: true, cancelable: true, clientX: x, clientY: y, detail });
  target.dispatchEvent(event);
}

function pickerSetup(body = PICKER) {
  return setup(body, {
    before(w) {
      w.HTMLDialogElement.prototype.getBoundingClientRect = () => ({ left: 100, right: 300, top: 100, bottom: 300 });
    },
  });
}

test("a click outside an open calendar or clock closes it through Cancel", async () => {
  const window = await pickerSetup();
  const doc = window.document;
  const box = doc.querySelector("dialog");
  let cancelled = 0;
  doc.getElementById("cancel").addEventListener("click", () => {
    cancelled += 1;
    box.removeAttribute("open");
  });

  clickAt(window, doc.getElementById("day"), 150, 150); // a day: not the backdrop
  clickAt(window, box, 150, 150); // the box's own padding
  clickAt(window, box, 10, 10, 0); // keyboard activation has no position
  assert.equal(cancelled, 0);

  clickAt(window, box, 10, 10); // the backdrop
  assert.equal(cancelled, 1);
  clickAt(window, box, 10, 10); // closed now: ignored
  assert.equal(cancelled, 1);
});

test("a picker without a Cancel link is closed directly", async () => {
  const window = await pickerSetup('<dialog class="clockbox" open></dialog>');
  const box = window.document.querySelector("dialog");
  let closed = false;
  box.close = () => (closed = true);
  clickAt(window, box, 500, 500);
  assert.equal(closed, true);
  clickAt(window, window.document, 500, 500); // the document itself has no matches()
});

const PREFETCH = `<span id="pulse-i18n" data-prefetch-root="/admin/"></span>`;

function speculation(supported) {
  return (w) => {
    w.HTMLScriptElement.supports = (type) => supported && type === "speculationrules";
  };
}

test("speculation rules prefetch admin links, skipping risky ones", async () => {
  const window = await setup(PREFETCH, { before: speculation(true) });
  const script = window.document.querySelector('script[type="speculationrules"]');
  const rules = JSON.parse(script.textContent);
  const rule = rules.prefetch[0];
  assert.equal(rule.eagerness, "moderate");
  assert.deepEqual(rule.where.and[0], { href_matches: { pathname: "/admin/*" } });
  const text = script.textContent;
  for (const needle of ["*/delete/*", "*/logout/*", "_popup", ".deletelink", "[data-pulse-no-prefetch]"]) {
    assert.ok(text.includes(needle), needle);
  }
  assert.equal(script.nonce, "");
});

test("the speculation rules script carries the page's CSP nonce", async () => {
  const window = await setup(PREFETCH, {
    before(w) {
      speculation(true)(w);
      const loader = w.document.createElement("script");
      loader.nonce = "abc123";
      Object.defineProperty(w.document, "currentScript", { value: loader, configurable: true });
    },
  });
  assert.equal(window.document.querySelector('script[type="speculationrules"]').nonce, "abc123");
});

test("no prefetch when disabled or unsupported", async () => {
  const unsupported = await setup(PREFETCH, { before: speculation(false) });
  assert.equal(unsupported.document.querySelector('script[type="speculationrules"]'), null);
  const noApi = await setup(PREFETCH, {
    before(w) {
      w.HTMLScriptElement.supports = undefined;
    },
  });
  assert.equal(noApi.document.querySelector('script[type="speculationrules"]'), null);
  const off = await setup(`<span id="pulse-i18n"></span>`, { before: speculation(true) });
  assert.equal(off.document.querySelector('script[type="speculationrules"]'), null);
  const bare = await setup("", { before: speculation(true) });
  assert.equal(bare.document.querySelector('script[type="speculationrules"]'), null);
});

// ---------------------------------------------------------------- charts

test("chart hover shows a crosshair and a tooltip for the bucket", async () => {
  const window = await setup(CHART);
  const plot = window.document.querySelector(".pa-chart-plot");
  plot.getBoundingClientRect = () => ({ left: 0, top: 0, width: 400, height: 200 });
  const tooltip = plot.querySelector(".pa-tooltip");
  const crosshair = plot.querySelector(".pa-crosshair");
  plot.dispatchEvent(new window.MouseEvent("pointermove", { clientX: 390 }));
  assert.equal(crosshair.hidden, false);
  assert.equal(crosshair.style.left, "350px");
  assert.equal(tooltip.querySelector(".pa-tooltip-title").textContent, "Thu");
  const values = [...tooltip.querySelectorAll("strong")].map((n) => n.textContent);
  assert.deepEqual(values, ["4", (1234).toLocaleString()]);
  plot.dispatchEvent(new window.MouseEvent("pointermove", { clientX: -50 }));
  assert.equal(tooltip.querySelector(".pa-tooltip-title").textContent, "Mon");
  plot.dispatchEvent(new window.MouseEvent("pointerleave"));
  assert.equal(tooltip.hidden, true);
  assert.equal(crosshair.hidden, true);
});

test("charts are keyboard accessible", async () => {
  const window = await setup(CHART);
  const plot = window.document.querySelector(".pa-chart-plot");
  plot.getBoundingClientRect = () => ({ left: 0, top: 0, width: 400, height: 200 });
  assert.equal(plot.tabIndex, 0);
  key(window, plot, "ArrowLeft");
  assert.equal(plot.querySelector(".pa-tooltip-title").textContent, "Wed");
  key(window, plot, "ArrowRight");
  key(window, plot, "ArrowRight");
  assert.equal(plot.querySelector(".pa-tooltip-title").textContent, "Thu");
  assert.equal(key(window, plot, "Enter").defaultPrevented, false);
  plot.dispatchEvent(new window.FocusEvent("blur"));
  assert.equal(plot.querySelector(".pa-tooltip").hidden, true);
});

// --------------------------------------------------------------- density

test("density toggle switches row height and remembers it", async () => {
  const window = await setup(CHANGELIST);
  const button = window.document.querySelector(".pa-density-toggle");
  assert.ok(button, "button injected into the toolbar");
  assert.equal(button.textContent, "Compact");
  button.click();
  assert.equal(window.document.body.classList.contains("pa-density-compact"), true);
  assert.equal(button.getAttribute("aria-pressed"), "true");
  assert.equal(window.localStorage.getItem("pulse.density"), "compact");
  button.click();
  assert.equal(window.localStorage.getItem("pulse.density"), "comfortable");

  const restored = await setup(CHANGELIST, { storage: { "pulse.density": "compact" } });
  assert.equal(restored.document.body.classList.contains("pa-density-compact"), true);
});

test("density toggle falls back to the actions bar and default labels", async () => {
  const window = await setup(`<div id="changelist"><div class="actions"></div><div class="results"></div></div>`);
  const button = window.document.querySelector("#changelist .actions .pa-density-toggle");
  assert.equal(button.textContent, "Compact rows");
  const none = await setup(`<div id="changelist"><div class="results"></div></div>`);
  assert.equal(none.document.querySelector(".pa-density-toggle"), null);
});

test("blocked storage never breaks the page", async () => {
  const window = await setup(SIDEBAR + CHANGELIST, { brokenStorage: true });
  const button = window.document.querySelector(".pa-density-toggle");
  button.click();
  assert.equal(window.document.body.classList.contains("pa-density-compact"), true);
  window.document.querySelector("[data-pulse-app-toggle]").click();
});

// ------------------------------------------------------------- user menu

test("user menu closes on outside click and Escape", async () => {
  const window = await setup(MENU);
  const menu = window.document.querySelector(".pa-user-menu");
  menu.querySelector("a").click();
  assert.equal(menu.open, true);
  window.document.getElementById("outside").click();
  assert.equal(menu.open, false);
  menu.open = true;
  key(window, window.document.body, "Escape");
  assert.equal(menu.open, false);
  assert.equal(window.document.activeElement, menu.querySelector("summary"));
  key(window, window.document.body, "a");
});

test("initialises after DOMContentLoaded when loaded early", async () => {
  const dom = new JSDOM(`<!DOCTYPE html><html><body>${CHANGELIST}</body></html>`, { runScripts: "outside-only" });
  Object.defineProperty(dom.window.document, "readyState", { value: "loading", configurable: true });
  dom.window.eval(SCRIPT);
  assert.equal(dom.window.document.querySelector(".pa-density-toggle"), null);
  dom.window.document.dispatchEvent(new dom.window.Event("DOMContentLoaded"));
  assert.ok(dom.window.document.querySelector(".pa-density-toggle"));
});
