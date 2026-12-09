/*
 * Pulse Admin — the Appearance panel. Each user may choose an accent colour,
 * corner rounding and text size; the choice lives in this browser
 * (localStorage) and is applied to <html> before the page is painted, which
 * is why this small file loads without "defer".
 */
"use strict";
(function () {
  const KEY = "pulse.appearance";
  const HEX = /^#[0-9a-f]{6}$/i;
  const RADII = ["sharp", "default", "round"];
  const SIZES = ["default", "large"];
  const root = document.documentElement;
  // Read while the script runs: currentScript is null inside later callbacks.
  const script = document.currentScript;
  // Set when the Appearance panel is off: apply only the site's own colour.
  const siteOnly = Boolean(script && script.hasAttribute("data-pulse-site-only"));
  // BRAND_COLOR, when a Content-Security-Policy would refuse the inline <style>.
  const brand = document.querySelector('meta[name="pulse-brand-color"]');

  function read() {
    try {
      const value = JSON.parse(window.localStorage.getItem(KEY) || "{}");
      return value && typeof value === "object" ? value : {};
    } catch (e) {
      return {};
    }
  }

  function write(prefs) {
    try {
      window.localStorage.setItem(KEY, JSON.stringify(prefs));
    } catch (e) {
      /* storage unavailable: the choice lasts for this page only */
    }
  }

  // Relative luminance and contrast ratio (WCAG).
  function luminance(hex) {
    const channel = (i) => {
      const c = parseInt(hex.slice(i, i + 2), 16) / 255;
      return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5);
  }

  function contrast(a, b) {
    const x = luminance(a) + 0.05;
    const y = luminance(b) + 0.05;
    return Math.max(x, y) / Math.min(x, y);
  }

  // Black or white text on the colour, whichever contrasts more.
  function onColor(hex) {
    return contrast(hex, "#ffffff") >= contrast(hex, "#111113") ? "#fff" : "#111113";
  }

  // The colour, moved toward black or white just far enough to stand out
  // (3:1, as WCAG asks of controls) on the page: a near-black accent would
  // vanish in dark mode, a pale one in light mode.
  function readable(hex, page, toward) {
    const mix = (t) =>
      "#" +
      [1, 3, 5]
        .map((i) => {
          const from = parseInt(hex.slice(i, i + 2), 16);
          const to = parseInt(toward.slice(i, i + 2), 16);
          return Math.round(from + (to - from) * t)
            .toString(16)
            .padStart(2, "0");
        })
        .join("");
    for (let step = 0; step <= 10; step += 1) {
      const color = mix(step / 10);
      if (contrast(color, page) >= 3) return color;
    }
    return toward;
  }

  // One value, or light-dark() when the two modes need different shades.
  function pair(light, dark) {
    return light === dark ? light : "light-dark(" + light + ", " + dark + ")";
  }

  function apply(prefs) {
    if (HEX.test(prefs.accent || "")) {
      const accent = prefs.accent.toLowerCase();
      const light = readable(accent, "#ffffff", "#000000");
      const dark = readable(accent, "#1c1c21", "#ffffff");
      root.style.setProperty("--pa-brand-user", pair(light, dark));
      root.style.setProperty("--pa-on-brand-user", pair(onColor(light), onColor(dark)));
    } else if (brand && /^#(?:[0-9a-f]{3}){1,2}$/i.test(brand.content)) {
      root.style.setProperty("--pa-brand-user", brand.content);
      root.style.setProperty("--pa-on-brand-user", brand.dataset.on || "#fff");
    } else {
      root.style.removeProperty("--pa-brand-user");
      root.style.removeProperty("--pa-on-brand-user");
    }
    if (RADII.indexOf(prefs.radius) !== -1) root.setAttribute("data-pa-radius", prefs.radius);
    else root.removeAttribute("data-pa-radius");
    if (SIZES.indexOf(prefs.text) !== -1) root.setAttribute("data-pa-text", prefs.text);
    else root.removeAttribute("data-pa-text");
  }

  apply(siteOnly ? {} : read());

  function init() {
    const dialog = document.getElementById("pulse-appearance");
    if (!dialog) return;
    const form = dialog.querySelector("form");
    const site = dialog.dataset;
    const custom = form.elements.custom;
    const settings = dialog.querySelector("[data-pulse-appearance-settings]");
    const copy = dialog.querySelector("[data-pulse-appearance-copy]");
    dialog.querySelectorAll(".pa-swatch-dot[data-color]").forEach((dot) => {
      dot.style.background = dot.dataset.color; // CSSOM, allowed under a strict CSP
    });

    const radio = (name, value) =>
      Array.from(form.querySelectorAll('input[type=radio][name="' + name + '"]')).find((input) => input.value === value);

    // Show the saved choice, or the site's own settings.
    function sync() {
      const prefs = read();
      const accent = HEX.test(prefs.accent || "") ? prefs.accent.toLowerCase() : "";
      let choice = accent ? radio("accent", accent) : radio("accent", "");
      if (!choice) {
        choice = radio("accent", "custom");
        custom.value = accent;
      }
      choice.checked = true;
      (radio("radius", prefs.radius) || radio("radius", site.siteRadius) || radio("radius", "default")).checked = true;
      (radio("text", prefs.text) || radio("text", site.siteText) || radio("text", "default")).checked = true;
      snippet();
    }

    function current() {
      let accent = form.querySelector("input[name=accent]:checked").value;
      if (accent === "custom") accent = custom.value;
      return {
        accent,
        radius: form.querySelector("input[name=radius]:checked").value,
        text: form.querySelector("input[name=text]:checked").value,
      };
    }

    function snippet() {
      if (!settings) return;
      const prefs = current();
      const lines = [];
      const accent = prefs.accent || site.siteAccent;
      if (accent) lines.push('"BRAND_COLOR": "' + accent + '",');
      lines.push('"RADIUS": "' + prefs.radius + '",');
      lines.push('"TEXT_SIZE": "' + prefs.text + '",');
      settings.value = lines.join("\n");
    }

    function changed(event) {
      if (event.target === custom) radio("accent", "custom").checked = true;
      const prefs = current();
      write(prefs);
      apply(prefs);
      snippet();
    }

    sync(); // every group has a choice, however the panel gets opened
    form.addEventListener("change", changed);
    custom.addEventListener("input", changed);
    dialog.querySelector("[data-pulse-appearance-reset]").addEventListener("click", () => {
      try {
        window.localStorage.removeItem(KEY);
      } catch (e) {
        /* ignore */
      }
      apply({});
      sync();
    });
    if (copy) {
      copy.addEventListener("click", () => {
        settings.select();
        const done = () => (copy.textContent = copy.dataset.copied);
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(settings.value).then(done, () => {});
        }
      });
    }
    document.querySelectorAll("[data-pulse-appearance-open]").forEach((button) => {
      button.addEventListener("click", () => {
        const menu = button.closest("details");
        if (menu) menu.removeAttribute("open");
        sync();
        dialog.showModal();
      });
    });
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog && event.detail !== 0) dialog.close(); // backdrop
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
