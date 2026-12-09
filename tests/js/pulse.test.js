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
const VIEWS = fs.readFileSync(
  path.join(__dirname, "../../src/pulse_admin/static/pulse_admin/js/views.js"),
  "utf8"
);
const DASHBOARD = fs.readFileSync(
  path.join(__dirname, "../../src/pulse_admin/static/pulse_admin/js/dashboard.js"),
  "utf8"
);
const APPEARANCE = fs.readFileSync(
  path.join(__dirname, "../../src/pulse_admin/static/pulse_admin/js/appearance.js"),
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
  <span id="pulse-i18n" data-density-compact="Compact" data-density-comfortable="Comfortable" data-shortcuts></span>`;

const MENU = `<details class="pa-user-menu" open><summary>me</summary><div class="pa-menu"><a href="#">x</a></div></details><p id="outside">outside</p>`;

async function setup(
  body,
  { storage = {}, fetchImpl, brokenStorage = false, platform = "Linux x86_64", before, url = "http://localhost/admin/", script = SCRIPT } = {}
) {
  const virtualConsole = new VirtualConsole(); // swallow jsdom "not implemented" noise
  const navigations = []; // jsdom can't navigate; it reports each attempt instead
  virtualConsole.on("jsdomError", (error) => {
    if (/navigation/.test(error.message)) navigations.push(error);
  });
  const dom = new JSDOM(`<!DOCTYPE html><html><body>${body}</body></html>`, {
    url,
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
  window.eval(script);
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

  const other = await setup(PALETTE + `<span id="pulse-i18n" data-shortcuts></span>`);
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

// ------------------------------------------------- related-object dialogs

const RELATED = `
  <select id="id_customer"></select>
  <a id="add_id_customer" class="related-widget-wrapper-link" title="Add another customer" href="/admin/shop/customer/add/?_popup=1">+</a>
  <input id="id_owner"><a id="lookup_id_owner" class="related-lookup" href="/admin/auth/user/?_to_field=id"></a>
  <span id="pulse-i18n" data-related-modals data-close="Close"></span>`;

// Records the handlers pulse.js binds through django.jQuery(document).on().
function fakeDjango(window) {
  const handlers = {};
  window.django = { jQuery: () => ({ on: (name, fn) => (handlers[name] = fn) }) };
  window.calls = [];
  for (const name of ["dismissAddRelatedObjectPopup", "dismissRelatedLookupPopup", "showRelatedObjectPopup", "showRelatedObjectLookupPopup"]) {
    window[name] = (...args) => window.calls.push([name, ...args]);
  }
  window.handlers = handlers;
}

function fire(window, name, target, href) {
  const event = { target, href, prevented: false, preventDefault() { this.prevented = true; } };
  window.handlers[name](event);
  return event;
}

function loadFrame(window, frame, doc) {
  Object.defineProperty(frame, "contentDocument", { value: doc, configurable: true });
  frame.dispatchEvent(new window.Event("load"));
}

test("related add opens in a dialog named like Django's popup window", async () => {
  const window = await setup(RELATED, { before: fakeDjango });
  const link = window.document.getElementById("add_id_customer");
  const event = fire(window, "django:show-related", link, link.href);
  assert.equal(event.prevented, true);
  const dialog = window.document.querySelector("dialog.pa-modal");
  assert.equal(dialog.open, true);
  const frame = dialog.querySelector("iframe");
  assert.equal(frame.name, "id_customer__1");
  assert.equal(frame.getAttribute("src"), "http://localhost/admin/shop/customer/add/?_popup=1");
  assert.equal(dialog.querySelector(".pa-modal-title").textContent, "Add another customer");
  assert.equal(dialog.querySelector(".pa-modal-close").getAttribute("aria-label"), "Close");

  const inner = new window.DOMParser().parseFromString(
    "<title>Add customer | Acme</title><div id='content'><h1>Add customer</h1></div>", "text/html");
  loadFrame(window, frame, inner);
  assert.equal(dialog.querySelector(".pa-modal-title").textContent, "Add customer");
  assert.equal(dialog.getAttribute("aria-label"), "Add customer");

  // Django's dismiss function runs, then the dialog goes away.
  window.dismissAddRelatedObjectPopup(frame.contentWindow, "7", "New");
  assert.deepEqual(window.calls[0].slice(2), ["7", "New"]);
  assert.equal(window.document.querySelector("dialog.pa-modal"), null);
});

test("raw-id lookups open in a dialog with _popup", async () => {
  const window = await setup(RELATED, { before: fakeDjango });
  const link = window.document.getElementById("lookup_id_owner");
  assert.equal(fire(window, "django:lookup-related", link).prevented, true);
  const frame = window.document.querySelector("dialog.pa-modal iframe");
  assert.equal(frame.name, "id_owner__1");
  assert.equal(frame.getAttribute("src"), "http://localhost/admin/auth/user/?_to_field=id&_popup=1");
  // A title-less page keeps the link's label.
  loadFrame(window, frame, new window.DOMParser().parseFromString("<p>x</p>", "text/html"));
  window.dismissRelatedLookupPopup({}, "3"); // another window: dialog stays
  assert.ok(window.document.querySelector("dialog.pa-modal"));
  window.document.querySelector(".pa-modal-close").click();
  assert.equal(window.document.querySelector("dialog.pa-modal"), null);
});

test("a frame that can't load falls back to Django's popup window", async () => {
  const window = await setup(RELATED, { before: fakeDjango });
  const add = window.document.getElementById("add_id_customer");
  fire(window, "django:show-related", add, add.href);
  loadFrame(window, window.document.querySelector(".pa-modal iframe"), null);
  assert.equal(window.document.querySelector("dialog.pa-modal"), null);
  assert.deepEqual(window.calls, [["showRelatedObjectPopup", add]]);

  const lookup = window.document.getElementById("lookup_id_owner");
  fire(window, "django:lookup-related", lookup);
  const frame = window.document.querySelector(".pa-modal iframe");
  Object.defineProperty(frame, "contentDocument", { get() { throw new Error("blocked"); } });
  frame.dispatchEvent(new window.Event("load"));
  assert.deepEqual(window.calls[1], ["showRelatedObjectLookupPopup", lookup]);
});

test("dialogs close on Escape and on a backdrop click", async () => {
  const window = await setup(RELATED, { before: fakeDjango });
  const link = window.document.getElementById("add_id_customer");
  fire(window, "django:show-related", link, link.href);
  let dialog = window.document.querySelector("dialog.pa-modal");
  dialog.dispatchEvent(new window.Event("cancel"));
  assert.equal(window.document.querySelector("dialog.pa-modal"), null);

  fire(window, "django:show-related", link, link.href);
  dialog = window.document.querySelector("dialog.pa-modal");
  dialog.querySelector(".pa-modal-head").dispatchEvent(new window.MouseEvent("click", { bubbles: true, detail: 1 }));
  dialog.dispatchEvent(new window.MouseEvent("click", { bubbles: true, detail: 0 })); // keyboard
  assert.ok(window.document.querySelector("dialog.pa-modal"));
  dialog.dispatchEvent(new window.MouseEvent("click", { bubbles: true, detail: 1 }));
  assert.equal(window.document.querySelector("dialog.pa-modal"), null);
});

test("events without a link or URL are left to Django", async () => {
  const window = await setup(RELATED, { before: fakeDjango });
  assert.equal(fire(window, "django:show-related", window.document.body, "/x/").prevented, false);
  assert.equal(fire(window, "django:show-related", window.document.getElementById("add_id_customer")).prevented, false);
  assert.equal(fire(window, "django:lookup-related", null).prevented, false);
  const bare = window.document.createElement("a");
  bare.id = "lookup_id_x";
  assert.equal(fire(window, "django:lookup-related", bare).prevented, false);
});

test("dialogs stay off without the flag, jQuery or dialog support, and in popups", async () => {
  const off = await setup(RELATED.replace("data-related-modals", ""), { before: fakeDjango });
  assert.deepEqual(off.handlers, {});
  const noJq = await setup(RELATED);
  assert.equal(noJq.document.querySelector("dialog.pa-modal"), null);
  const popup = await setup(RELATED + `<input name="_popup" value="1">`, { before: fakeDjango });
  assert.deepEqual(popup.handlers, {});
  const old = await setup(RELATED, {
    before(window) {
      fakeDjango(window);
      delete window.HTMLDialogElement.prototype.showModal;
    },
  });
  assert.deepEqual(old.handlers, {});
  const noStrings = await setup(`<a id="add_id_x"></a>`, { before: fakeDjango });
  assert.deepEqual(noStrings.handlers, {});
  const partial = await setup(RELATED, {
    before(window) {
      fakeDjango(window);
      delete window.dismissRelatedLookupPopup;
    },
  });
  assert.equal(partial.dismissRelatedLookupPopup, undefined);
});

function framedSetup(attribute, script = SCRIPT) {
  const dom = new JSDOM(`<!DOCTYPE html><html><body></body></html>`, { runScripts: "outside-only" });
  const frame = dom.window.document.createElement("iframe");
  if (attribute) frame.setAttribute("data-pulse-modal-frame", "");
  Object.defineProperty(dom.window, "frameElement", { value: frame, configurable: true });
  Object.defineProperty(dom.window, "opener", { value: null, writable: true, configurable: true });
  dom.window.eval(script);
  return dom.window;
}

test("a page inside a Pulse dialog uses its parent as opener", () => {
  const FRAME = fs.readFileSync(
    path.join(__dirname, "../../src/pulse_admin/static/pulse_admin/js/frame.js"), "utf8");
  for (const script of [SCRIPT, FRAME]) {
    const window = framedSetup(true, script);
    assert.equal(window.opener, window.parent);
    assert.equal(framedSetup(false, script).opener, null);
  }
  // A cross-origin parent throws on frameElement: nothing happens.
  for (const script of [SCRIPT, FRAME]) {
    const dom = new JSDOM(`<!DOCTYPE html><html><body></body></html>`, { runScripts: "outside-only" });
    Object.defineProperty(dom.window, "frameElement", { get() { throw new Error("cross-origin"); } });
    dom.window.eval(script);
  }
});

// -------------------------------------------------------------- form tabs

const fieldset = (name, cls = "tab", extra = "") =>
  `<fieldset class="module aligned ${cls}">${name ? `<h2 class="fieldset-heading">${name}</h2>` : ""}${extra}<div class="form-row"><fieldset><legend>radio</legend></fieldset></div></fieldset>`;
const stacked = (name, cls = "tab") =>
  `<div class="inline-group" id="items-group"><fieldset class="module ${cls}"><h2 class="inline-heading">${name}</h2><div class="inline-related">${fieldset("Item", "")}</div></fieldset></div>`;
const tabular = (name, cls = "tab") =>
  `<div class="inline-group" id="notes-group"><div class="tabular"><fieldset class="module ${cls}"><h2 class="inline-heading">${name}</h2></fieldset></div></div>`;
const form = (inner) => `<div id="content-main"><form>${inner}</form></div><span id="pulse-i18n" data-tab-general="Main" data-tab-errors="Errors"></span>`;
const tabState = (window) =>
  [...window.document.querySelectorAll(".pa-tab")].map((t) => `${t.textContent}:${t.getAttribute("aria-selected")}`);

test("fieldsets and inlines with the tab class become tabs", async () => {
  const window = await setup(form(fieldset(null) + fieldset("Plan") + fieldset("Other", "") + stacked("Items") + tabular("Notes")));
  assert.deepEqual(tabState(window), ["Main:true", "Plan:false", "Items:false", "Notes:false"]);
  const panels = [...window.document.querySelectorAll(".pa-tabpanel")];
  assert.equal(panels.length, 4);
  assert.equal(panels[0].getAttribute("aria-labelledby"), "pa-tab-1");
  assert.equal(panels[2].id, "items-group");
  assert.equal(window.document.querySelector(".pa-tab").getAttribute("aria-controls"), panels[0].id);
  assert.deepEqual(panels.map((p) => p.classList.contains("pa-tab-hidden")), [false, true, true, true]);
  // The untabbed fieldset stays visible and outside the tabs.
  const other = [...window.document.querySelectorAll("form > fieldset")].find((f) => f.textContent.startsWith("Other"));
  assert.equal(other.classList.contains("pa-tabpanel"), false);

  const tabs = [...window.document.querySelectorAll(".pa-tab")];
  tabs[1].click();
  assert.deepEqual(tabState(window).map((s) => s.endsWith("true")), [false, true, false, false]);
  assert.equal(window.location.hash, "#tab-2");
  tabs[1].focus();
  key(window, tabs[1], "ArrowRight");
  assert.equal(window.document.activeElement, tabs[2]);
  key(window, tabs[2], "End");
  assert.equal(window.document.activeElement, tabs[3]);
  key(window, tabs[3], "ArrowRight");
  assert.equal(window.document.activeElement, tabs[0]);
  key(window, tabs[0], "ArrowLeft");
  assert.equal(window.document.activeElement, tabs[3]);
  key(window, tabs[3], "Home");
  assert.equal(window.document.activeElement, tabs[0]);
  assert.equal(key(window, tabs[0], "a").defaultPrevented, false);
  window.document.activeElement.blur();
  assert.equal(key(window, window.document.querySelector(".pa-tabs"), "ArrowRight").defaultPrevented, false);
  assert.equal(tabs[0].tabIndex, 0);
  assert.equal(tabs[1].tabIndex, -1);
});

test("the tab with the first error opens, with an error count", async () => {
  const errors = `<ul class="errorlist"><li>Required</li><li>Too long</li></ul>`;
  const window = await setup(form(fieldset("A") + fieldset("B", "tab", errors)));
  assert.deepEqual(tabState(window), ["A:false", "B2:true"]);
  assert.equal(window.document.querySelector(".pa-tab-errors").getAttribute("aria-label"), "Errors: 2");
});

test("the URL hash picks the starting tab", async () => {
  const before = (window) => window.history.replaceState(null, "", "#tab-2");
  const window = await setup(form(fieldset("A") + fieldset("B")), { before });
  assert.deepEqual(tabState(window), ["A:false", "B:true"]);
  const out = await setup(form(fieldset("A") + fieldset("B")), { before: (w) => w.history.replaceState(null, "", "#tab-9") });
  assert.deepEqual(tabState(out), ["A:true", "B:false"]);
});

test("pulse_tabs turns every fieldset and inline into a tab", async () => {
  const window = await setup(
    form(`<span hidden data-pulse-tabs-all></span>` + fieldset("A", "") + fieldset(null, "") + tabular("Notes", ""))
      .replace(`<span id="pulse-i18n" data-tab-general="Main" data-tab-errors="Errors"></span>`, "")
  );
  assert.deepEqual(tabState(window), ["A:true", "General:false", "Notes:false"]);
  assert.equal(window.document.querySelector(".pa-tab-errors"), null);
});

test("one tab or no form leaves the page alone", async () => {
  const one = await setup(form(fieldset("A") + fieldset("B", "")));
  assert.equal(one.document.querySelector(".pa-tabs"), null);
  const none = await setup(`<p>no form</p>`);
  assert.equal(none.document.querySelector(".pa-tabs"), null);
});

// ---------------------------------------------------------------- filters

test("long filters get a search box; short ones don't", async () => {
  const items = (n) => ["All", ...Array.from({ length: n }, (_, i) => `Item ${i + 1}`)].map((t) => `<li><a href="#">${t}</a></li>`).join("");
  const window = await setup(`<div id="changelist-filter">
    <details data-filter-title="product"><summary>By product</summary><ul>${items(11)}</ul></details>
    <details data-filter-title="status"><summary>By status</summary><ul>${items(3)}</ul></details>
    <details><summary>Range</summary></details></div>
    <span id="pulse-i18n" data-filter-search="Find…"></span>`);
  const boxes = window.document.querySelectorAll(".pa-filter-search");
  assert.equal(boxes.length, 1);
  const box = boxes[0];
  assert.equal(box.getAttribute("aria-label"), "Find… product");
  box.value = "item 1";
  box.dispatchEvent(new window.Event("input"));
  const shown = [...window.document.querySelectorAll("details[data-filter-title=product] li")].filter((li) => !li.hidden).map((li) => li.textContent);
  assert.deepEqual(shown, ["All", "Item 1", "Item 10", "Item 11"]);
  box.value = "";
  box.dispatchEvent(new window.Event("input"));
  assert.equal(window.document.querySelectorAll("li[hidden]").length, 0);
  const plain = await setup(`<div id="changelist-filter"><details><summary>x</summary><ul>${items(12)}</ul></details></div>`);
  assert.equal(plain.document.querySelector(".pa-filter-search").getAttribute("aria-label"), "Search… ");
});

test("on a phone the filter panel folds to its heading unless a filter is on", async () => {
  const panel = (chosen) => `<nav id="changelist-filter"><h2>Filter</h2>
    <details data-filter-title="status"><summary>By status</summary><ul>
      <li${chosen === 0 ? ' class="selected"' : ""}><a href="?">All</a></li>
      <li${chosen === 1 ? ' class="selected"' : ""}><a href="?s=paid">Paid</a></li></ul></details></nav>`;
  const phone = (w) => (w.matchMedia = () => fakeMedia(true));
  const window = await setup(panel(0), { before: phone });
  const doc = window.document;
  const nav = doc.getElementById("changelist-filter");
  const button = doc.querySelector("h2 > .pa-filter-toggle");
  assert.equal(button.textContent, "Filter");
  assert.equal(button.type, "button");
  assert.ok(nav.classList.contains("pa-filter-collapsed"));
  assert.equal(button.getAttribute("aria-expanded"), "false");
  button.click();
  assert.equal(nav.classList.contains("pa-filter-collapsed"), false);
  assert.equal(button.getAttribute("aria-expanded"), "true");
  // A filter in use: open from the start.
  const active = await setup(panel(1), { before: phone });
  assert.equal(active.document.getElementById("changelist-filter").classList.contains("pa-filter-collapsed"), false);
  // Wider windows, or no matchMedia: the heading stays as it is.
  for (const before of [(w) => (w.matchMedia = () => fakeMedia(false)), (w) => (w.matchMedia = undefined)]) {
    const wide = await setup(panel(0), { before });
    assert.equal(wide.document.querySelector(".pa-filter-toggle"), null);
  }
});

test("range filters leave empty ends out of the URL", async () => {
  const window = await setup(`<div id="changelist-filter"><form data-pulse-range>
    <input type="hidden" name="status" value=""><input name="total__gte" value="5"><input name="total__lte" value=""></form></div>`);
  const form = window.document.querySelector("form");
  form.dispatchEvent(new window.Event("submit"));
  assert.deepEqual([...form.querySelectorAll("input")].map((i) => i.disabled), [false, false, true]);
});

test("the language picker submits when it changes", async () => {
  const window = await setup(`<form data-pulse-language action="/i18n/setlang/" method="post">
    <select name="language"><option value="en">English</option><option value="fr">Français</option></select></form>`);
  const form = window.document.querySelector("form");
  let submitted = 0;
  form.submit = () => (submitted += 1);
  const select = form.querySelector("select");
  select.value = "fr";
  select.dispatchEvent(new window.Event("change"));
  assert.equal(submitted, 1);
});

test("menus wait for Apply or Enter when chosen from the keyboard", async () => {
  const window = await setup(`<span id="pulse-i18n" data-apply="Appliquer"></span><form data-pulse-language action="/i18n/setlang/" method="post">
    <select name="language"><option value="en">English</option><option value="fr">Français</option></select></form>`);
  const form = window.document.querySelector("form");
  let submitted = 0;
  form.submit = () => (submitted += 1);
  const select = form.querySelector("select");
  const key = (k) => {
    const event = new window.KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true });
    select.dispatchEvent(event);
    return event;
  };
  // Enter before any change does nothing.
  assert.equal(key("Enter").defaultPrevented, true);
  key("ArrowDown");
  select.value = "fr";
  select.dispatchEvent(new window.Event("change"));
  assert.equal(submitted, 0);
  const button = form.querySelector("button.pa-apply");
  assert.equal(button.textContent, "Appliquer");
  assert.equal(button.hidden, false);
  key("Enter");
  assert.equal(submitted, 1);
  button.click();
  assert.equal(submitted, 2);
  // Another keyboard change reuses the button; a click on the menu acts at once.
  select.dispatchEvent(new window.Event("change"));
  assert.equal(form.querySelectorAll("button.pa-apply").length, 1);
  select.dispatchEvent(new window.MouseEvent("pointerdown"));
  select.dispatchEvent(new window.Event("change"));
  assert.equal(submitted, 3);
});

// ------------------------------------------------- change list extras

const RESULTS = `
  <div id="toolbar"><form><div><input id="searchbar"></div></form></div>
  <table id="result_list"><thead><tr>
    <th class="action-checkbox-column"><input type="checkbox"></th>
    <th class="sortable column-title">Title</th><th class="column-position">Position</th><th class="column-note">Note</th>
  </tr></thead><tbody>
    <tr><td class="action-checkbox"><input class="action-select" value="1"></td><th class="field-title">A</th><td>10</td><td>x</td></tr>
    <tr><td class="action-checkbox"><input class="action-select" value="2"></td><th class="field-title">B</th><td>20</td><td>y</td></tr>
    <tr><td class="action-checkbox"><input class="action-select" value="3"></td><th class="field-title">C</th><td>30</td><td>z</td></tr>
  </tbody></table>
  <span id="pulse-i18n" data-user="7"></span>`;

const onModel = (window) => (window.document.body.className = "app-shop model-step change-list");

test("columns can be hidden and are remembered per user and model", async () => {
  const window = await setup(RESULTS, { before: onModel });
  const doc = window.document;
  const button = doc.querySelector(".pa-columns-toggle");
  const menu = doc.querySelector(".pa-columns-menu");
  assert.equal(menu.hidden, true);
  button.click();
  assert.equal(menu.hidden, false);
  assert.equal(button.getAttribute("aria-expanded"), "true");
  const boxes = [...menu.querySelectorAll("input")];
  assert.deepEqual(boxes.map((b) => b.value), ["title", "position", "note"]);
  boxes[2].checked = false;
  boxes[2].dispatchEvent(new window.Event("change"));
  const hiddenCells = [...doc.querySelectorAll(".pa-col-hidden")].map((c) => c.textContent);
  assert.deepEqual(hiddenCells, ["Note", "x", "y", "z"]);
  assert.equal(window.localStorage.getItem("pulse.columns.7.shop.step"), '["note"]');
  assert.ok(button.classList.contains("pa-active"));
  // The last visible column can't be unticked.
  boxes[1].checked = false;
  boxes[1].dispatchEvent(new window.Event("change"));
  assert.equal(boxes[0].disabled, true);
  // A click outside closes the menu; Escape does too.
  doc.body.click();
  assert.equal(menu.hidden, true);
  button.click();
  key(window, boxes[0], "Escape");
  assert.equal(menu.hidden, true);
  // Show all brings every column back.
  menu.querySelector(".pa-columns-reset").click();
  assert.equal(doc.querySelectorAll(".pa-col-hidden").length, 0);

  const again = await setup(RESULTS, { before: onModel, storage: { "pulse.columns.7.shop.step": '["position"]' } });
  assert.deepEqual([...again.document.querySelectorAll(".pa-col-hidden")].map((c) => c.textContent), ["Position", "10", "20", "30"]);
  // Saved state that hides everything, or isn't a list, is ignored.
  for (const saved of ['["title","position","note"]', "{}", "nope"]) {
    const w = await setup(RESULTS, { before: onModel, storage: { "pulse.columns.7.shop.step": saved } });
    assert.equal(w.document.querySelectorAll(".pa-col-hidden").length, 0, saved);
  }
});

test("the list's own buttons share one group in the search bar", async () => {
  const window = await setup(RESULTS + '<div id="changelist"><div class="results"></div></div>', { before: onModel });
  const group = window.document.querySelector("#toolbar form > div > .pa-list-tools");
  assert.ok(group);
  assert.ok(group.querySelector(".pa-density-toggle"));
  assert.ok(group.querySelector(".pa-columns"));
  assert.equal(window.document.querySelectorAll(".pa-list-tools").length, 1);
});

test("no column menu for one column or no table", async () => {
  const one = await setup(`<div id="toolbar"><form><div></div></form></div><table id="result_list"><thead><tr><th class="column-a">A</th><th>x</th></tr></thead></table>`);
  assert.equal(one.document.querySelector(".pa-columns"), null);
  const none = await setup(`<div id="toolbar"><form><div></div></form></div>`);
  assert.equal(none.document.querySelector(".pa-columns"), null);
});

test("the rows menu stores a cookie and reloads from page one", async () => {
  const window = await setup(`<label class="pa-rows" hidden><select data-pulse-rows="pulse_rows_shop_order"><option>25</option><option>50</option></select></label>`, {
    url: "http://localhost/admin/shop/order/?p=3&q=tea",
  });
  const select = window.document.querySelector("select");
  assert.equal(select.closest("label").hidden, false);
  select.value = "50";
  select.dispatchEvent(new window.Event("change"));
  assert.match(window.document.cookie, /pulse_rows_shop_order=50/);
  assert.equal(window.navigations.length, 1);
});

function rect(row, top) {
  row.getBoundingClientRect = () => ({ top, bottom: top + 20, height: 20 });
}

function drag(window, handle, y) {
  handle.dispatchEvent(new window.MouseEvent("pointerdown", { bubbles: true, button: 0 }));
  window.document.dispatchEvent(new window.MouseEvent("pointermove", { bubbles: true, clientY: y }));
  window.document.dispatchEvent(new window.MouseEvent("pointerup", { bubbles: true }));
}

const SORTABLE = RESULTS + `<script type="application/json" id="pulse-sortable">{"url": "/admin/shop/step/pulse-reorder/", "ids": ["1", "2", "3"], "csrf": "tok"}</script>`;

test("change list rows can be dragged and the order is saved", async () => {
  const posts = [];
  const window = await setup(SORTABLE, {
    fetchImpl: (url, options) => {
      posts.push([url, options.headers["X-CSRFToken"], options.body.getAll("ids")]);
      return Promise.resolve({ ok: true });
    },
  });
  const doc = window.document;
  const order = () => [...doc.querySelectorAll("#result_list tbody th")].map((th) => th.textContent.trim());
  const rows = [...doc.querySelectorAll("#result_list tbody tr")];
  rows.forEach((row, i) => rect(row, i * 20));
  const handles = doc.querySelectorAll(".pa-drag");
  assert.equal(handles.length, 3);
  assert.equal(handles[0].parentNode.className, "field-title"); // after the checkbox cell
  // Drag A onto the lower half of C.
  drag(window, handles[0], 55);
  assert.deepEqual(order(), ["B", "C", "A"]);
  await tick();
  assert.deepEqual(posts, [["/admin/shop/step/pulse-reorder/", "tok", ["2", "3", "1"]]]);
  assert.equal(doc.querySelector(".pa-toast-success").textContent, "Order saved");
  // Keyboard: A up one.
  key(window, handles[0], "ArrowUp");
  assert.deepEqual(order(), ["B", "A", "C"]);
  key(window, doc.querySelectorAll(".pa-drag")[0], "ArrowUp"); // B is first: nothing happens
  key(window, handles[0], "Enter");
  assert.equal(posts.length, 2);
  // A drop that ends where it began, or a right click, saves nothing.
  drag(window, handles[0], 500);
  handles[0].dispatchEvent(new window.MouseEvent("pointerdown", { bubbles: true, button: 2 }));
  await tick();
  assert.equal(posts.length, 2);
});

test("a failed save puts the rows back", async () => {
  const window = await setup(SORTABLE, { fetchImpl: () => Promise.resolve({ ok: false, status: 403 }) });
  const doc = window.document;
  key(window, doc.querySelectorAll(".pa-drag")[2], "ArrowUp");
  await tick();
  assert.deepEqual([...doc.querySelectorAll("#result_list tbody th")].map((th) => th.textContent.trim()), ["A", "B", "C"]);
  assert.equal(doc.querySelector(".pa-toast-error").textContent, "The new order could not be saved");
});

test("sorting needs matching rows and valid data", async () => {
  const bad = await setup(RESULTS + `<script type="application/json" id="pulse-sortable">nope</script>`);
  assert.equal(bad.document.querySelector(".pa-drag"), null);
  const mismatch = await setup(RESULTS + `<script type="application/json" id="pulse-sortable">{"url": "/", "ids": ["1"], "csrf": ""}</script>`);
  assert.equal(mismatch.document.querySelector(".pa-drag"), null);
});

const INLINE = `<form id="f"><span hidden data-pulse-sortable-inline="step_set" data-field="position"></span>
  <div id="step_set-group"><table><thead><tr><th class="column-title">Title</th><th class="column-position">Position</th></tr></thead><tbody>
    <tr class="form-row has_original" id="step_set-0"><td class="original"></td><td class="field-title"><input name="step_set-0-title" value="One"></td><td class="field-position"><input name="step_set-0-position" value="5"></td></tr>
    <tr class="form-row has_original" id="step_set-1"><td class="original"></td><td class="field-title"><input name="step_set-1-title" value="Two"></td><td class="field-position"><input name="step_set-1-position" value="9"></td></tr>
    <tr class="form-row" id="step_set-2"><td class="original"></td><td class="field-title"><input name="step_set-2-title" value=""></td><td class="field-position"><input name="step_set-2-position" value="0"><input type="checkbox" name="step_set-2-DELETE"></td></tr>
    <tr class="form-row empty-form" id="step_set-empty"><td class="original"></td><td class="field-title"><input name="step_set-__prefix__-title"></td><td class="field-position"><input name="step_set-__prefix__-position" value="0"></td></tr>
  </tbody></table></div></form>`;

test("tabular inline rows renumber their order field", async () => {
  const window = await setup(INLINE);
  const doc = window.document;
  const value = (i) => doc.querySelector(`[name="step_set-${i}-position"]`).value;
  assert.equal(doc.querySelectorAll(".pa-drag").length, 3);
  assert.ok(doc.querySelector(".column-position").classList.contains("pa-col-hidden"));
  key(window, doc.querySelectorAll(".pa-drag")[1], "ArrowUp"); // Two before One
  assert.deepEqual([value(1), value(0), value(2)], ["1", "2", "0"]); // the blank row is left alone
  // A filled-in new row is numbered on submit.
  doc.querySelector('[name="step_set-2-title"]').value = "Three";
  doc.getElementById("f").dispatchEvent(new window.Event("submit"));
  assert.equal(value(2), "3");
  // "Add another" rows get a handle too.
  const added = doc.getElementById("step_set-empty").cloneNode(true);
  added.className = "form-row dynamic-step_set";
  added.id = "step_set-3";
  doc.querySelector("#step_set-group tbody").appendChild(added);
  added.dispatchEvent(new window.Event("formset:added", { bubbles: true }));
  assert.ok(added.querySelector(".pa-drag"));
  assert.ok(added.querySelector(".field-position").classList.contains("pa-col-hidden"));
  // Events from elsewhere are ignored.
  doc.body.dispatchEvent(new window.Event("formset:added", { bubbles: true }));
});

test("stacked inline rows get a handle in their heading", async () => {
  const window = await setup(`<span hidden data-pulse-sortable-inline="s" data-field="pos"></span>
    <div id="s-group"><fieldset class="module">
      <div class="inline-related has_original"><h3>One</h3><div class="form-row field-pos"><select name="s-0-pos"><option value="1" selected>1</option><option value="2">2</option></select></div></div>
      <div class="inline-related"><h3>New</h3><div class="form-row field-pos"><input name="s-1-pos" value=""></div><input type="checkbox" name="s-1-flag"><select name="s-1-kind"><option value="a" selected>a</option><option value="b">b</option></select></div>
    </fieldset></div>`);
  const doc = window.document;
  assert.equal(doc.querySelectorAll("h3 .pa-drag").length, 2);
  const kind = doc.querySelector('[name="s-1-kind"]');
  kind.value = "b";
  key(window, doc.querySelectorAll(".pa-drag")[1], "ArrowUp");
  assert.equal(doc.querySelector('[name="s-1-pos"]').value, "1");
  // Without inputs for the field (read-only inline), nothing happens.
  const readonly = await setup(`<span hidden data-pulse-sortable-inline="s" data-field="pos"></span><div id="s-group"><table><tbody><tr class="form-row"><td class="original"></td></tr></tbody></table></div>`);
  assert.equal(readonly.document.querySelector(".pa-drag"), null);
});

// ------------------------------------------------------- shortcuts, toasts

const SHORTCUTS = `
  <details class="pa-user-menu" open><summary>me</summary><div class="pa-menu"><button data-pulse-shortcuts-open>Keys</button></div></details>
  <dialog id="pulse-shortcuts"><form method="dialog"><kbd data-pulse-modkey>Ctrl</kbd>
    <dl data-pulse-single-keys-list></dl><input type="checkbox" data-pulse-single-keys checked></form></dialog>
  <div class="object-tools"><a class="addlink" href="/admin/shop/order/add/">Add</a></div>
  <form id="changelist-form"><table id="result_list"><tbody>
    <tr><td><input type="checkbox" class="action-select"></td><th><a href="/o/1/">1</a></th></tr>
    <tr><td><input type="checkbox" class="action-select"></td><th><a href="/o/2/">2</a></th></tr>
  </tbody></table></form>
  <nav class="paginator"><a rel="prev" href="?p=1">‹</a><a rel="next" href="?p=3">›</a></nav>
  <nav id="nav-sidebar"><a class="pa-side-home" href="/admin/">Home</a></nav>
  <span id="pulse-i18n" data-shortcuts></span>`;

function clicks(window, selector) {
  const seen = [];
  window.document.querySelectorAll(selector).forEach((node) =>
    node.addEventListener("click", (event) => {
      event.preventDefault();
      seen.push(node.getAttribute("href") || node.name || node.className);
    })
  );
  return seen;
}

test("single-key shortcuts move around the change list", async () => {
  const window = await setup(SHORTCUTS, { platform: "MacIntel", url: "http://localhost/admin/shop/order/" });
  const doc = window.document;
  const body = doc.body;
  const seen = clicks(window, "a.addlink, a[rel]");
  assert.equal(doc.querySelector("[data-pulse-modkey]").textContent, "⌘");
  key(window, body, "n");
  key(window, body, "]");
  key(window, body, "[");
  assert.deepEqual(seen, ["/admin/shop/order/add/", "?p=3", "?p=1"]);
  key(window, body, "j");
  assert.equal(doc.activeElement.getAttribute("href"), "/o/1/");
  key(window, body, "j");
  key(window, body, "j"); // stays on the last row
  assert.equal(doc.activeElement.getAttribute("href"), "/o/2/");
  assert.ok(doc.querySelectorAll("tr")[1].classList.contains("pa-row-focus"));
  key(window, body, "x");
  assert.equal(doc.querySelectorAll(".action-select")[1].checked, true);
  key(window, body, "k");
  assert.equal(doc.activeElement.getAttribute("href"), "/o/1/");
  // g then h goes home; g then something else does nothing.
  key(window, body, "g");
  key(window, body, "q");
  assert.equal(window.navigations.length, 0);
  key(window, body, "g");
  key(window, body, "g");
  key(window, body, "h");
  assert.equal(window.navigations.length, 1);
  // Unknown keys, modified keys and keys in inputs are left alone.
  assert.equal(key(window, body, "z").defaultPrevented, false);
  assert.equal(key(window, body, "n", { altKey: true }).defaultPrevented, false);
  assert.equal(key(window, doc.querySelector(".action-select"), "n").defaultPrevented, false);
});

test("'?' opens the shortcuts panel, where single keys can be turned off", async () => {
  const window = await setup(SHORTCUTS);
  const doc = window.document;
  const dialog = doc.getElementById("pulse-shortcuts");
  assert.equal(doc.querySelector("[data-pulse-modkey]").textContent, "Ctrl");
  key(window, doc.body, "?");
  assert.equal(dialog.open, true);
  // While a dialog is open, other single keys do nothing.
  const seen = clicks(window, "a.addlink");
  key(window, doc.body, "n");
  assert.deepEqual(seen, []);
  const box = doc.querySelector("[data-pulse-single-keys]");
  box.checked = false;
  box.dispatchEvent(new window.Event("change"));
  assert.equal(window.localStorage.getItem("pulse.shortcuts"), "off");
  assert.ok(doc.querySelector("[data-pulse-single-keys-list]").classList.contains("pa-off"));
  dialog.dispatchEvent(new window.MouseEvent("click", { detail: 1 })); // backdrop
  assert.equal(dialog.open, false);
  assert.equal(key(window, doc.body, "n").defaultPrevented, false);
  assert.deepEqual(seen, []);
  // The user menu button still opens the panel, and closes the menu.
  doc.querySelector("[data-pulse-shortcuts-open]").click();
  assert.equal(dialog.open, true);
  assert.equal(doc.querySelector("details").open, false);
  box.checked = true;
  box.dispatchEvent(new window.Event("change"));
  assert.equal(window.localStorage.getItem("pulse.shortcuts"), "on");
});

test("shortcuts stay off when the site turns them off", async () => {
  const window = await setup(SHORTCUTS.replace(" data-shortcuts", ""));
  const seen = clicks(window, "a.addlink");
  key(window, window.document.body, "n");
  key(window, window.document.body, "?");
  assert.deepEqual(seen, []);
  assert.equal(window.document.getElementById("pulse-shortcuts").open, false);
});

test("Ctrl+S saves and continues, Ctrl+Enter saves, even while typing", async () => {
  const window = await setup(`<div id="content-main"><form><input id="name">
    <input type="submit" name="_save"><input type="submit" name="_continue"></form></div>
    <span id="pulse-i18n" data-shortcuts></span>`);
  const seen = clicks(window, "input[type=submit]");
  const input = window.document.getElementById("name");
  assert.equal(key(window, input, "s", { ctrlKey: true }).defaultPrevented, true);
  assert.equal(key(window, input, "Enter", { metaKey: true }).defaultPrevented, true);
  assert.deepEqual(seen, ["_continue", "_save"]);
  // No form: the browser keeps Ctrl+S.
  const plain = await setup(`<span id="pulse-i18n" data-shortcuts></span>`);
  assert.equal(key(plain, plain.document.body, "s", { ctrlKey: true }).defaultPrevented, false);
  assert.equal(key(plain, plain.document.body, "?").defaultPrevented, false);
  assert.equal(key(plain, plain.document.body, "j").defaultPrevented, false);
  assert.equal(key(plain, plain.document.body, "x").defaultPrevented, false);
});

test("success and info messages become toasts; errors stay", async () => {
  const window = await setup(`<ul class="messagelist">
      <li class="success">Saved <a href="/o/1/">order</a>.</li><li class="info">FYI</li><li class="error">Broken</li></ul>
    <span id="pulse-i18n" data-toasts data-dismiss="Close it"></span>`);
  const doc = window.document;
  assert.equal(doc.querySelectorAll(".messagelist li").length, 1);
  assert.ok(doc.getElementById("pa-toasts")); // the live region comes first
  await tick(150);
  const toasts = doc.querySelectorAll(".pa-toast");
  assert.equal(toasts.length, 2);
  assert.ok(toasts[0].classList.contains("pa-toast-success"));
  assert.equal(toasts[0].querySelector("a").getAttribute("href"), "/o/1/");
  assert.ok(toasts[1].classList.contains("pa-toast-info"));
  assert.equal(toasts[0].querySelector(".pa-toast-close").getAttribute("aria-label"), "Close it");
  toasts[0].querySelector(".pa-toast-close").click();
  assert.equal(doc.querySelectorAll(".pa-toast").length, 1);

  const all = await setup(`<ul class="messagelist"><li class="success">Done</li></ul><span id="pulse-i18n" data-toasts></span>`);
  assert.equal(all.document.querySelector(".messagelist"), null);
  const off = await setup(`<ul class="messagelist"><li class="success">Done</li></ul><span id="pulse-i18n"></span>`);
  assert.equal(off.document.querySelectorAll(".messagelist li").length, 1);
  const none = await setup(`<ul class="messagelist"><li class="error">x</li></ul><span id="pulse-i18n" data-toasts></span>`);
  assert.equal(none.document.getElementById("pa-toasts"), null);
});

test("toasts wait while hovered or focused", async () => {
  const timers = [];
  const window = await setup(`<span id="pulse-i18n" data-toasts></span><ul class="messagelist"><li class="success">Done</li></ul>`, {
    before: (w) => {
      const realSet = w.setTimeout.bind(w);
      w.setTimeout = (fn, ms) => {
        if (ms >= 1000) {
          timers.push(fn);
          return timers.length;
        }
        return realSet(fn, ms);
      };
      w.clearTimeout = (id) => (timers[id - 1] = null);
    },
  });
  await tick(150);
  const doc = window.document;
  const toast = doc.querySelector(".pa-toast");
  toast.dispatchEvent(new window.Event("mouseenter"));
  assert.equal(timers[0], null); // cleared
  // Focus inside: leaving with the mouse doesn't restart the clock.
  toast.querySelector(".pa-toast-close").focus();
  toast.dispatchEvent(new window.Event("mouseleave"));
  assert.equal(timers.length, 1);
  doc.activeElement.blur(); // focusout restarts it
  assert.equal(timers.length, 2);
  timers[1]();
  assert.equal(doc.querySelector(".pa-toast"), null);
});

// ---------------------------------------------------- conditional fields

const CONDITIONS = `<form id="f">
  <script type="application/json" id="pulse-conditions">{"discount": {"plan": ["pro", "team"]}, "reason": {"active": ["false"]},
    "notes": {"tags": ["a"]}, "extra": {"missing": ["x"]}, "kind_detail": {"kind": ["b"], "plan": ["team"]}, "boxed": {"plan": ["free"]},
    "err": {"plan": ["nope"]}}</script>
  <select name="plan"><option value="free" selected>Free</option><option value="pro">Pro</option><option value="team">Team</option></select>
  <input type="checkbox" name="active" checked>
  <select name="tags" multiple><option value="a">a</option><option value="b">b</option></select>
  <input type="radio" name="kind" value="a" checked><input type="radio" name="kind" value="b">
  <div class="form-row field-discount"><input name="discount"></div>
  <div class="form-row field-reason"><input name="reason"></div>
  <div class="form-row field-notes"><input name="notes"></div>
  <div class="form-row field-extra"><input name="extra"></div>
  <div class="form-row field-kind_detail"><input name="kind_detail"></div>
  <div class="form-row field-boxed field-other"><div class="fieldBox field-boxed"><input name="boxed"></div><div class="fieldBox field-other"></div></div>
  <div class="form-row errors field-err"><input name="err"></div>
</form>`;

test("conditional fields follow the fields they depend on", async () => {
  const window = await setup(CONDITIONS);
  const doc = window.document;
  const hidden = () => [...doc.querySelectorAll(".pa-col-hidden")].map((n) => n.className.match(/field-(\w+)/)[1]);
  assert.deepEqual(hidden(), ["discount", "reason", "notes", "kind_detail"]);
  const plan = doc.querySelector("[name=plan]");
  plan.value = "team";
  plan.dispatchEvent(new window.Event("change", { bubbles: true }));
  doc.querySelector("[name=active]").checked = false;
  doc.querySelector("[name=tags] option").selected = true;
  doc.querySelector("[name=kind][value=b]").checked = true;
  doc.querySelector("[name=kind]").dispatchEvent(new window.Event("input", { bubbles: true }));
  // Only the "boxed" field's own box hides, not its whole line.
  assert.deepEqual(hidden(), ["boxed"]);
  assert.ok(!doc.querySelector(".form-row.field-boxed").classList.contains("pa-col-hidden"));
});

test("conditional fields need valid data", async () => {
  const window = await setup(`<form><script type="application/json" id="pulse-conditions">oops</script><div class="form-row field-a"></div></form>`);
  assert.equal(window.document.querySelector(".pa-col-hidden"), null);
  const multi = await setup(`<form><script type="application/json" id="pulse-conditions">{"a": {"many": ["2"]}, "b": {"radio": [""]}}</script>
    <input type="checkbox" name="many" value="1" checked><input type="checkbox" name="many" value="2">
    <input type="radio" name="radio" value="x">
    <div class="form-row field-a"></div><div class="form-row field-b"></div></form>`);
  // "many" holds ["1"]; "radio" has nothing chosen, which counts as "".
  assert.deepEqual([...multi.document.querySelectorAll(".pa-col-hidden")].map((n) => n.className), ["form-row field-a pa-col-hidden"]);
});

// -------------------------------------------------------- appearance panel

const APPEARANCE_PANEL = `
  <details class="pa-user-menu" open><summary>me</summary><button data-pulse-appearance-open>Appearance</button></details>
  <dialog id="pulse-appearance" data-site-accent="#123456" data-site-radius="round" data-site-text="default"><form method="dialog">
    <input type="radio" name="accent" value=""><span class="pa-swatch-dot"></span>
    <input type="radio" name="accent" value="#0066d6"><span class="pa-swatch-dot" data-color="#0066d6"></span>
    <input type="radio" name="accent" value="custom"><input type="color" name="custom" value="#7c3aed">
    <input type="radio" name="radius" value="sharp"><input type="radio" name="radius" value="default"><input type="radio" name="radius" value="round">
    <input type="radio" name="text" value="default"><input type="radio" name="text" value="large">
    <textarea data-pulse-appearance-settings></textarea><button type="button" data-pulse-appearance-copy data-copied="Copied">Copy</button>
    <button type="button" data-pulse-appearance-reset>Reset</button>
  </form></dialog>`;

function choose(window, input) {
  input.checked = true;
  input.dispatchEvent(new window.Event("change", { bubbles: true }));
}

test("the appearance panel applies and saves each choice", async () => {
  const copied = [];
  const window = await setup(APPEARANCE_PANEL, {
    script: APPEARANCE,
    before: (w) =>
      Object.defineProperty(w.navigator, "clipboard", {
        value: { writeText: (text) => (copied.push(text), Promise.resolve()) },
      }),
  });
  const doc = window.document;
  const root = doc.documentElement;
  const dialog = doc.getElementById("pulse-appearance");
  assert.equal(doc.querySelector("[data-color]").style.background, "rgb(0, 102, 214)");
  doc.querySelector("[data-pulse-appearance-open]").click();
  assert.equal(dialog.open, true);
  assert.equal(doc.querySelector("details").open, false);
  // Nothing saved yet: the site's settings are shown.
  assert.equal(doc.querySelector('[name=accent][value=""]').checked, true);
  assert.equal(doc.querySelector("[name=radius][value=round]").checked, true);
  const settings = doc.querySelector("[data-pulse-appearance-settings]");
  assert.equal(settings.value, '"BRAND_COLOR": "#123456",\n"RADIUS": "round",\n"TEXT_SIZE": "default",');

  choose(window, doc.querySelector('[name=accent][value="#0066d6"]'));
  assert.equal(root.style.getPropertyValue("--pa-brand-user"), "#0066d6");
  assert.equal(root.style.getPropertyValue("--pa-on-brand-user"), "#fff");
  choose(window, doc.querySelector("[name=radius][value=sharp]"));
  choose(window, doc.querySelector("[name=text][value=large]"));
  assert.equal(root.getAttribute("data-pa-radius"), "sharp");
  assert.equal(root.getAttribute("data-pa-text"), "large");
  assert.deepEqual(JSON.parse(window.localStorage.getItem("pulse.appearance")), { accent: "#0066d6", radius: "sharp", text: "large" });
  // A custom colour: picking it selects "custom"; a light colour gets dark text.
  const custom = doc.querySelector("[name=custom]");
  custom.value = "#f5f5a0";
  custom.dispatchEvent(new window.Event("input", { bubbles: true }));
  assert.equal(doc.querySelector("[name=accent][value=custom]").checked, true);
  assert.equal(root.style.getPropertyValue("--pa-on-brand-user"), "#111113");
  doc.querySelector("[data-pulse-appearance-copy]").click();
  await tick();
  assert.equal(copied[0], '"BRAND_COLOR": "#f5f5a0",\n"RADIUS": "sharp",\n"TEXT_SIZE": "large",');
  assert.equal(doc.querySelector("[data-pulse-appearance-copy]").textContent, "Copied");
  // Backdrop click closes; keyboard "clicks" don't.
  dialog.dispatchEvent(new window.MouseEvent("click", { detail: 0 }));
  assert.equal(dialog.open, true);
  dialog.dispatchEvent(new window.MouseEvent("click", { detail: 1 }));
  assert.equal(dialog.open, false);
  // Reset forgets everything.
  doc.querySelector("[data-pulse-appearance-reset]").click();
  assert.equal(window.localStorage.getItem("pulse.appearance"), null);
  assert.equal(root.style.getPropertyValue("--pa-brand-user"), "");
  assert.equal(root.hasAttribute("data-pa-radius"), false);
});

test("an accent too dark for dark mode gets a lighter shade there", async () => {
  const saved = { "pulse.appearance": '{"accent": "#1d1d1f"}' };
  const window = await setup(APPEARANCE_PANEL, { script: APPEARANCE, storage: saved });
  const root = window.document.documentElement;
  assert.equal(root.style.getPropertyValue("--pa-brand-user"), "light-dark(#1d1d1f, #777779)");
  assert.equal(root.style.getPropertyValue("--pa-on-brand-user"), "#fff");
});

test("a saved appearance applies before the page is built", async () => {
  const saved = { "pulse.appearance": '{"accent": "#abcdef", "radius": "round", "text": "large"}' };
  const window = await setup(APPEARANCE_PANEL, { script: APPEARANCE, storage: saved });
  const root = window.document.documentElement;
  // Too pale for a white page: a darker shade there, the colour itself in dark mode.
  assert.equal(root.style.getPropertyValue("--pa-brand-user"), "light-dark(#7890a7, #abcdef)");
  assert.equal(root.getAttribute("data-pa-text"), "large");
  window.document.querySelector("[data-pulse-appearance-open]").click();
  // Not one of the swatches: shown as the custom colour.
  assert.equal(window.document.querySelector("[name=accent][value=custom]").checked, true);
  assert.equal(window.document.querySelector("[name=custom]").value, "#abcdef");
  // Bad or missing values are ignored.
  for (const value of ['{"accent": "red", "radius": "huge"}', "null", "[}"]) {
    const w = await setup(APPEARANCE_PANEL, { script: APPEARANCE, storage: { "pulse.appearance": value } });
    assert.equal(w.document.documentElement.getAttribute("style"), null, value);
    assert.equal(w.document.documentElement.hasAttribute("data-pa-radius"), false);
  }
  // Broken storage: choices still apply to this page.
  const broken = await setup(APPEARANCE_PANEL, { script: APPEARANCE, brokenStorage: true });
  broken.document.querySelector("[data-pulse-appearance-open]").click();
  choose(broken, broken.document.querySelector("[name=radius][value=sharp]"));
  assert.equal(broken.document.documentElement.getAttribute("data-pa-radius"), "sharp");
  broken.document.querySelector("[data-pulse-appearance-reset]").click();
  // No panel on the page (login): only the saved choice is applied.
  const login = await setup("<p>login</p>", { script: APPEARANCE, storage: saved });
  assert.equal(login.document.documentElement.getAttribute("data-pa-radius"), "round");
});

// ------------------------------------------------------ saved views

const VIEWS_PAGE = `<div id="toolbar"><form><div><input id="searchbar"></div></form></div>
  <table id="result_list"></table><span id="pulse-i18n" data-user="7" data-views="Vues"></span>`;
const VIEWS_KEY = "pulse.views.7.shop.order";
const asListPage = (window) => (window.document.body.className = "app-shop model-order change-list");

test("saved views keep the list's query per user and model", async () => {
  const window = await setup(VIEWS_PAGE, {
    script: VIEWS,
    before: asListPage,
    url: "http://localhost/admin/shop/order/?status__exact=paid&p=3&e=1",
  });
  const doc = window.document;
  const button = doc.querySelector(".pa-views > button");
  assert.equal(button.textContent, "Vues");
  const menu = doc.getElementById("pa-views-menu");
  assert.equal(menu.hidden, true);
  button.click();
  assert.equal(menu.hidden, false);
  assert.equal(doc.querySelector(".pa-views-empty").textContent, "No saved views yet.");

  const name = doc.querySelector(".pa-views-save input");
  const save = doc.querySelector(".pa-views-save button");
  save.click(); // no name: nothing saved
  assert.equal(window.localStorage.getItem(VIEWS_KEY), null);
  name.value = "  Paid  ";
  const enter = new window.KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true });
  name.dispatchEvent(enter);
  assert.equal(enter.defaultPrevented, true); // the search form is not submitted
  assert.deepEqual(JSON.parse(window.localStorage.getItem(VIEWS_KEY)), [{ name: "Paid", query: "status__exact=paid" }]);
  const link = doc.querySelector(".pa-views-item a");
  assert.equal(link.getAttribute("href"), "/admin/shop/order/?status__exact=paid");
  assert.equal(link.getAttribute("aria-current"), "page");
  assert.ok(button.classList.contains("pa-active"));
  name.dispatchEvent(new window.KeyboardEvent("keydown", { key: "a", bubbles: true }));

  // The same name replaces; a new one goes first.
  name.value = "Paid";
  save.click();
  name.value = "Other";
  save.click();
  assert.deepEqual(
    JSON.parse(window.localStorage.getItem(VIEWS_KEY)).map((v) => v.name),
    ["Other", "Paid"]
  );
  doc.querySelector(".pa-views-delete").click();
  assert.deepEqual(JSON.parse(window.localStorage.getItem(VIEWS_KEY)).map((v) => v.name), ["Paid"]);
  assert.match(doc.querySelector(".pa-views-delete").getAttribute("aria-label"), /Paid$/);

  // Escape and outside clicks close the menu.
  name.dispatchEvent(new window.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  assert.equal(menu.hidden, true);
  name.dispatchEvent(new window.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  button.click();
  doc.body.click();
  assert.equal(menu.hidden, true);
});

test("saved views tolerate bad data and broken storage", async () => {
  const bad = await setup(VIEWS_PAGE, {
    script: VIEWS,
    before: asListPage,
    storage: { [VIEWS_KEY]: '[{"name": 1}, null, {"name": "All", "query": ""}]' },
  });
  const links = bad.document.querySelectorAll(".pa-views-item a");
  assert.equal(links.length, 1);
  assert.equal(links[0].getAttribute("href"), "/admin/");
  const junk = await setup(VIEWS_PAGE, { script: VIEWS, before: asListPage, storage: { [VIEWS_KEY]: "{oops" } });
  assert.ok(junk.document.querySelector(".pa-views-empty"));
  const object = await setup(VIEWS_PAGE, { script: VIEWS, before: asListPage, storage: { [VIEWS_KEY]: "{}" } });
  assert.ok(object.document.querySelector(".pa-views-empty"));
  const broken = await setup(VIEWS_PAGE, { script: VIEWS, before: asListPage, brokenStorage: true });
  broken.document.querySelector(".pa-views-save input").value = "X";
  broken.document.querySelector(".pa-views-save button").click(); // does not throw
  assert.ok(broken.document.querySelector(".pa-views-empty"));
});

test("saved views stay out of popups and pages without a list", async () => {
  const popup = await setup(VIEWS_PAGE, { script: VIEWS, before: (w) => (w.document.body.className = "app-shop model-order popup") });
  assert.equal(popup.document.querySelector(".pa-views"), null);
  const unnamed = await setup(VIEWS_PAGE, { script: VIEWS });
  assert.equal(unnamed.document.querySelector(".pa-views"), null);
  const nohost = await setup("<p></p>", { script: VIEWS, before: asListPage });
  assert.equal(nohost.document.querySelector(".pa-views"), null);
  // No results table (an empty list): views open, but there is nothing to save.
  const empty = await setup(`<div id="changelist"><div class="actions"></div></div>`, { script: VIEWS, before: asListPage });
  assert.equal(empty.document.querySelector(".pa-views-save").hidden, true);
  assert.equal(empty.document.querySelector(".pa-views > button").textContent, "Views");
});

test("saved views wait for the page to load", async () => {
  const window = await setup(VIEWS_PAGE, {
    script: VIEWS,
    before: (w) => {
      asListPage(w);
      Object.defineProperty(w.document, "readyState", { value: "loading", configurable: true });
    },
  });
  assert.equal(window.document.querySelector(".pa-views"), null);
  window.document.dispatchEvent(new window.Event("DOMContentLoaded"));
  assert.ok(window.document.querySelector(".pa-views"));
});

// ------------------------------------------------- dashboard layout

const BOARD = `<button data-pulse-customize hidden aria-pressed="false"><span>Customize</span></button>
  <div id="content-main">
    <section data-pulse-widget="a" aria-label="A">A</section>
    <section data-pulse-widget="b" aria-label="B">B</section>
    <section data-pulse-widget="c" aria-label="C">C</section>
  </div>
  <div id="pulse-dashboard-i18n" hidden data-user="3" data-done="Fini" data-hide="Masquer" data-show="Afficher"></div>`;
const BOARD_KEY = "pulse.dashboard.3";
const order = (window) => [...window.document.querySelectorAll("[data-pulse-widget]")].map((s) => s.dataset.pulseWidget + (s.hidden ? "-" : ""));

test("the saved dashboard layout is applied at once", async () => {
  const window = await setup(BOARD, {
    script: DASHBOARD,
    storage: { [BOARD_KEY]: JSON.stringify({ order: ["c", "gone", "a"], hidden: ["a"] }) },
  });
  // Saved ones first, new widgets (b) after; hidden stays out of view.
  assert.deepEqual(order(window), ["c", "a-", "b"]);
  assert.equal(window.document.querySelector("[data-pulse-customize]").hidden, false);
});

test("customizing moves, hides and resets widgets", async () => {
  const window = await setup(BOARD, { script: DASHBOARD });
  const doc = window.document;
  const toggle = doc.querySelector("[data-pulse-customize]");
  toggle.click();
  assert.equal(toggle.getAttribute("aria-pressed"), "true");
  assert.equal(toggle.textContent, "Fini");
  assert.ok(doc.getElementById("content-main").classList.contains("pa-customizing"));
  const reset = doc.querySelector(".pa-dashboard-reset");
  assert.equal(reset.hidden, false);
  const tools = (id) => doc.querySelector(`[data-pulse-widget="${id}"] .pa-widget-tools`).querySelectorAll("button");
  assert.equal(tools("b")[0].getAttribute("aria-label"), "Move earlier: B");

  tools("b")[0].click(); // b before a
  assert.deepEqual(order(window), ["b", "a", "c"]);
  tools("b")[0].click(); // already first: stays
  tools("c")[1].click(); // already last: stays
  tools("a")[1].click(); // a after c
  assert.deepEqual(order(window), ["b", "c", "a"]);
  const hide = tools("c")[2];
  hide.click();
  assert.equal(hide.textContent, "Afficher");
  assert.equal(hide.getAttribute("aria-pressed"), "true");
  // Still shown, dimmed, while customizing.
  assert.deepEqual(order(window), ["b", "c", "a"]);
  assert.ok(doc.querySelector('[data-pulse-widget="c"]').classList.contains("pa-widget-off"));
  assert.deepEqual(JSON.parse(window.localStorage.getItem(BOARD_KEY)), { order: ["b", "c", "a"], hidden: ["c"] });

  toggle.click(); // done
  assert.deepEqual(order(window), ["b", "c-", "a"]);
  assert.equal(toggle.textContent, "Customize");
  assert.equal(reset.hidden, true);
  toggle.click(); // tools are made once
  assert.equal(doc.querySelectorAll(".pa-widget-tools").length, 3);
  tools("c")[2].click(); // show again
  assert.deepEqual(JSON.parse(window.localStorage.getItem(BOARD_KEY)).hidden, []);
  reset.click();
  assert.equal(window.localStorage.getItem(BOARD_KEY), null);
  assert.deepEqual(order(window), ["a", "b", "c"]);
});

test("the dashboard layout copes without storage, data or a button", async () => {
  const broken = await setup(BOARD, { script: DASHBOARD, brokenStorage: true });
  const toggle = broken.document.querySelector("[data-pulse-customize]");
  toggle.click();
  broken.document.querySelector(".pa-widget-hide").click(); // does not throw
  broken.document.querySelector(".pa-dashboard-reset").click();
  assert.deepEqual(order(broken), ["a", "b", "c"]);
  const junk = await setup(BOARD, { script: DASHBOARD, storage: { [BOARD_KEY]: '{"order": 1, "hidden": "x"}' } });
  assert.deepEqual(order(junk), ["a", "b", "c"]);
  const noButton = await setup(`<div id="content-main"><section data-pulse-widget="a">A</section></div>`, {
    script: DASHBOARD,
    storage: { "pulse.dashboard.0": '{"hidden": ["a"]}' },
  });
  assert.deepEqual(order(noButton), ["a-"]);
  const nothing = await setup("<p></p>", { script: DASHBOARD });
  assert.equal(nothing.document.querySelector(".pa-dashboard-reset"), null);
  // No <span> inside the button: its own text changes.
  const plain = await setup(BOARD.replace("<span>Customize</span>", "Customize"), { script: DASHBOARD });
  plain.document.querySelector("[data-pulse-customize]").click();
  assert.equal(plain.document.querySelector("[data-pulse-customize]").textContent, "Fini");
});

test("appearance.js applies BRAND_COLOR from the meta tag a strict CSP leaves", async () => {
  const META = `<meta name="pulse-brand-color" content="#0a7" data-on="#111113">`;
  // The panel is on: the site's colour until the user picks one, and again after.
  const window = await setup(META + APPEARANCE_PANEL, { script: APPEARANCE });
  const root = window.document.documentElement;
  assert.equal(root.style.getPropertyValue("--pa-brand-user"), "#0a7");
  assert.equal(root.style.getPropertyValue("--pa-on-brand-user"), "#111113");
  choose(window, window.document.querySelector('[name=accent][value="#0066d6"]'));
  assert.equal(root.style.getPropertyValue("--pa-brand-user"), "#0066d6");
  choose(window, window.document.querySelector('[name=accent][value=""]'));
  assert.equal(root.style.getPropertyValue("--pa-brand-user"), "#0a7");

  // The panel is off: a choice saved earlier no longer applies.
  const siteOnly = await setup(META.replace(' data-on="#111113"', ""), {
    script: APPEARANCE,
    storage: { "pulse.appearance": JSON.stringify({ accent: "#0066d6", radius: "sharp" }) },
    before: (w) => {
      const tag = w.document.createElement("script");
      tag.setAttribute("data-pulse-site-only", "");
      Object.defineProperty(w.document, "currentScript", { value: tag, configurable: true });
    },
  });
  const siteRoot = siteOnly.document.documentElement;
  assert.equal(siteRoot.style.getPropertyValue("--pa-brand-user"), "#0a7");
  assert.equal(siteRoot.style.getPropertyValue("--pa-on-brand-user"), "#fff");
  assert.equal(siteRoot.getAttribute("data-pa-radius"), null);

  // A malformed value is ignored.
  const bad = await setup(`<meta name="pulse-brand-color" content="red">`, { script: APPEARANCE });
  assert.equal(bad.document.documentElement.style.getPropertyValue("--pa-brand-user"), "");
});
