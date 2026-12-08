# Research: modern admin dashboards vs. the Django admin

This document records the research behind Pulse Admin: what modern admin
dashboards show, where the stock Django admin falls short, and how each finding
maps to a feature in this package.

Research date: November 2026. Django versions reviewed: 5.2 LTS, 6.0, 6.1.

---

## 1. What modern admin dashboards show

Recurring patterns across current dashboard design guidance (AdminLTE, Domo,
UXPin, TechTarget, Setproduct, Eleken) and the admin themes people actually use
(Unfold, Jazzmin, Grappelli, django-admin-interface):

| # | Pattern | Why it matters |
|---|---------|----------------|
| D1 | **A short KPI row (3–6 tiles) at the top** | The first thing the eye reaches; more than six becomes an "endless scroll of cards". |
| D2 | **Every KPI carries a delta vs. the previous period** | A bare number has no context; "+12% vs last 30 days" does. |
| D3 | **Trend over time** (line/area chart, sparkline in tiles) | Shows direction, not just state. |
| D4 | **A selectable time range** (7 / 30 / 90 days / 12 months) | One control in one place, applied to every widget. |
| D5 | **Live activity feed next to the aggregates** | Pairs "what is the total" with "what just happened". |
| D6 | **Breakdowns / top-N lists** (by status, category, owner) | Answers "where is it coming from?" without a BI tool. |
| D7 | **Restrained colour**: one accent, status colours reserved for good/bad | Colour that means something; decoration distracts. |
| D8 | **Dark mode designed as its own theme**, not an inverted skin | Separate elevation and chart palettes for dark surfaces. |
| D9 | **Command palette / global search (⌘K)** | Keyboard-first navigation across every entity. |
| D10 | **Accessibility basics**: contrast, keyboard navigation, screen-reader labels, a table view behind charts, responsive layouts | Charts must not be the only way to read a number. |
| D11 | **Start from questions, not widgets** | Widgets should be configurable per project, not hard-coded. |

## 2. Where the stock Django admin falls short

Findings from reading the Django 6.1 admin templates, CSS and `AdminSite`
source, and from the Django forum thread "Admin Modernisation & Redesign" and
ticket #36965 (the admin's look is perceived as outdated compared with
third-party themes).

| # | Gap in the stock admin | Evidence |
|---|------------------------|----------|
| G1 | **The index page is only a list of apps** – no metrics, trends or activity overview. | `AdminSite.index()` renders `app_list` + "Recent actions (My actions)". |
| G2 | **No analytics anywhere** – no counts over time, no breakdowns, no growth figures. | Nothing in `django.contrib.admin` aggregates data. |
| G3 | **No global search** – search exists per change list only. | `search_fields` is scoped to one `ModelAdmin`. |
| G4 | **Dated visual design** – blue/yellow header bar, dense tables, zebra stripes, small buttons. | `base.css` defaults; ticket #36965. |
| G5 | **Sidebar is a flat table** – no icons, no collapsing groups, filter does not hide empty apps. | `nav_sidebar.html`, `nav_sidebar.js`. |
| G6 | **Active filters are easy to miss** – shown only as a highlighted line inside the filter panel. | `change_list.html`, `filter.html`. |
| G7 | **No export** – getting selected rows out needs a third-party package. | No built-in action besides delete. |
| G8 | **Header disappears on scroll and the save bar is at the very end of long forms.** | `#container { height: 100% }` stops sticky positioning; `.submit-row` is static. |
| G9 | **Dashboard content is capped at 600px**. | `.dashboard #content { width: 600px }` in `base.css`. |
| G10 | **No environment indicator** – staging and production admins look identical. | No setting exists. |
| G11 | **No table density control.** | Fixed cell padding. |
| G12 | **Theme toggle exists (since 4.2) but the dark palette is just inverted greys**. | `dark_mode.css`. |

What the stock admin does well and Pulse keeps: permission model, `ModelAdmin`
API, forms, inlines, autocomplete, the theme toggle mechanism, accessibility
work (skip links, ARIA labels, `visually-hidden` text), and no front-end build.

### How existing themes compare

*Written before 0.1.0 and kept as a record; the current, sourced comparison is
in [comparison.md](comparison.md).*

* **Unfold** – Tailwind based, broad feature set (dashboard, command palette),
  very active; requires using its own `ModelAdmin` subclass across the project.
* **Jazzmin** – Bootstrap/AdminLTE skin, easiest to install, configured through
  one dict; little analytics, slower development.
* **django-admin-interface / Grappelli** – theming and branding focused; no
  analytics.

The gap Pulse targets: **analytics-first** (KPIs, trends, insights, activity)
with a **drop-in** install that works with existing `ModelAdmin`s, no Tailwind or
Bootstrap, no CDN and no JavaScript build.

## 3. Findings → features

| Finding | Pulse Admin feature |
|---------|---------------------|
| D1, D2, D3, G1 | **KPI tiles** on the dashboard: total, new this period, delta vs previous period with arrow + sign (never colour alone), sparkline. Auto-picks the busiest dated models or `KPI_MODELS`. |
| D3, G2 | **Trend chart** of new records per day/week/month for the KPI models. |
| D4 | **Range picker** (7/30/90 days/12 months, configurable) applied to every widget; bucket size adapts (day → week → month). |
| D5 | **Recent actions feed** with action type, model, author and relative time; **admin activity chart** stacked by add/change/delete with a share bar. |
| D6, G2 | **Insights page per model**: totals, period comparison, average per bucket, trend, and automatic breakdowns by choice fields, booleans and foreign keys (top N + "Other"). Linked from every change list. |
| D6 | **Records by model** and **Most active staff** ranked bars. |
| D7 | One brand accent (`BRAND_COLOR`), reserved status colours, categorical chart palette validated for colour-vision deficiency, text never in series colours. |
| D8, G12 | Separate light and dark token sets; charts re-stepped for the dark surface; follows Django's own theme toggle. |
| D9, G3 | **Command palette** (⌘K / Ctrl K, `/`): jump to any model or "Add …" action, plus live record search across every `ModelAdmin` with `search_fields`, permission-aware and respecting `get_queryset()`. |
| D10 | Every chart has a "View as table", keyboard-navigable crosshair, ARIA labels, reduced-motion and forced-colours support, responsive grid down to phone width. |
| D11 | **Pluggable widgets**: `MetricWidget`, `ChartWidget`, `HTMLWidget` or a `Widget` subclass; configured by setting or per request via `get_dashboard_widgets()`. |
| G4 | Complete visual refresh built on Django's CSS variables: cards, rounded inputs with focus rings, pill buttons, quiet tables, consistent spacing. |
| G5 | Sidebar with icons, collapsible app groups (remembered), a filter that hides empty apps, dashboard link, sticky positioning. |
| G6 | **Filter chips** above the results with one-click removal and "Clear all". |
| G7 | **Export selected to CSV** site-wide action: uses `list_display` (or `pulse_export_fields`), choice labels, Excel-friendly BOM, formula-injection protection, optional row cap. |
| G8 | Sticky blurred header; sticky save bar on change forms. |
| G9 | Full-width dashboard grid. |
| G10 | **Environment badge** (`ENVIRONMENT` setting or callable). |
| G11 | **Density toggle** on change lists (remembered per browser). |

### Engineering principles that came out of the research

* **Security first**: analytics, search and insights only touch models the user
  can view and always go through `ModelAdmin.get_queryset(request)`, so
  row-level restrictions apply to numbers too. Superusers see team activity;
  staff see only their own.
* **Fast by construction**: every series is one `GROUP BY` on a truncated date
  in the database; results are cached (`CACHE_TIMEOUT`); KPI ranking is capped.
* **Works under a strict Content-Security-Policy**: no inline scripts, no inline
  style attributes in charts, optional nonce for the brand colour.
* **No new runtime dependencies**: Django only. No CDN, no Node build.

## Sources

* [Admin Dashboard Design: Principles, Layouts & Examples (2026) – AdminLTE](https://adminlte.io/blog/admin-dashboard-design/)
* [Dashboard Design Best Practices – Domo](https://www.domo.com/learn/article/dashboard-design-examples-best-practices)
* [Dashboard Design Principles (2026) – UXPin](https://www.uxpin.com/studio/blog/dashboard-design-principles/)
* [10 dashboard design principles – TechTarget](https://www.techtarget.com/data-technologies/tip/10-dashboard-design-principles-and-best-practices)
* [Dashboard UI design: from KPIs to layouts – Setproduct](https://setproduct.com/blog/dashboard-ui-design)
* [Django admin themes comparison – Unfold](https://unfoldadmin.com/django-admin-themes-comparison)
* [Django Admin Theme Roundup 2025 – Django blog](https://www.djangoproject.com/weblog/2025/apr/18/admin-theme-roundup/)
* [Admin Modernisation & Redesign – Django Forum](https://forum.djangoproject.com/t/admin-modernisation-redesign/40535)
* [Ticket #36965 – Django](https://code.djangoproject.com/ticket/36965)
* [Django 6.1 release notes](https://docs.djangoproject.com/en/6.1/releases/6.1/)
