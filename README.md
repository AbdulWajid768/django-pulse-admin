# Django Pulse Admin

**A modern, analytics-first skin and dashboard for the Django admin.**

Pulse Admin wraps the stock Django admin. Your `ModelAdmin`s, permissions, forms
and inlines keep working, and you get:

- **A real dashboard**: KPI tiles with period-over-period change and sparklines,
  a trend chart of new records, admin activity, a recent-actions feed, records by
  model and most active staff, all switchable between 7 days, 30 days, 90 days
  and 12 months.
- **Insights for every model**: trend, period comparison, average per
  day/week/month, and automatic breakdowns by choice fields, booleans and foreign
  keys. Linked from every change list.
- **A command palette** (⌘K / Ctrl K): jump to any model or "Add" page, and
  search records across every admin. It respects permissions and `get_queryset()`.
- **A macOS-style glass theme for every admin page**: light and dark modes
  (using Django's own toggle), colour presets, translucent header and save bar,
  a sidebar with icons and collapsible groups that becomes a drawer on phones,
  aligned label/field forms, filter chips, a table density toggle, an
  environment badge, and your brand colour and logo.
- **Fast**: one minified stylesheet (~12 KB gzipped) and one small script, both
  cache-busted by content hash; admin links are prefetched on hover.
- **Export selected to CSV** on every change list, protected against
  spreadsheet formula injection.
- **Your own widgets** in a few lines: metrics, charts or any HTML.

Everything is server-rendered. There is **no JavaScript build, no CDN and no
dependency besides Django**. Charts are plain SVG with a "View as table"
fallback, and the pages work under a strict Content-Security-Policy.

| Dashboard (dark) | Dashboard (light) |
|---|---|
| ![Dashboard in dark mode](https://raw.githubusercontent.com/AbdulWajid768/django-pulse-admin/main/docs/screenshots/dashboard-dark.jpg) | ![Dashboard in light mode](https://raw.githubusercontent.com/AbdulWajid768/django-pulse-admin/main/docs/screenshots/dashboard-light.jpg) |
| **Change list with KPIs and filter chips** | **Model insights** |
| ![Change list](https://raw.githubusercontent.com/AbdulWajid768/django-pulse-admin/main/docs/screenshots/changelist.jpg) | ![Insights](https://raw.githubusercontent.com/AbdulWajid768/django-pulse-admin/main/docs/screenshots/insights.jpg) |

Requirements: Python 3.10+, Django 5.2, 6.0 or 6.1.

---

## Installation

```bash
pip install django-pulse-admin
```

In `settings.py`, add `pulse_admin` **above** the admin and swap
`django.contrib.admin` for Pulse's admin config:

```python
INSTALLED_APPS = [
    "pulse_admin",                        # templates and static files (must come first)
    "pulse_admin.apps.PulseAdminConfig",  # replaces "django.contrib.admin"
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # your apps…
]
```

That's it. `admin.site` is now a `PulseAdminSite`, so `@admin.register(...)` and
`path("admin/", admin.site.urls)` keep working unchanged. Run
`python manage.py check`: Pulse ships system checks that catch a wrong app order
or a typo in its settings.

> **Only want the theme?** Keep `"django.contrib.admin"` and add `"pulse_admin"`
> above it. Every admin page gets the new look, the command palette (navigation
> only), filter chips and density toggle. The dashboard, insights, record search
> and CSV export come from `PulseAdminSite`.

### Using your own AdminSite

```python
from pulse_admin.sites import PulseAdminSite

class MyAdminSite(PulseAdminSite):
    site_header = "Acme"

site = MyAdminSite(name="myadmin")
```

## Change list features with `PulseModelAdmin`

```python
from django.contrib import admin
from pulse_admin.options import PulseModelAdmin

@admin.register(Order)
class OrderAdmin(PulseModelAdmin):
    list_display = ["reference", "customer", "total", "status", "placed_on"]
    list_filter = ["status"]
    search_fields = ["reference", "customer__name"]   # also powers the command palette

    pulse_date_field = "placed_on"     # when the creation date can't be auto-detected
    pulse_export_fields = ["reference", "customer", "total", "status"]  # CSV columns
```

This adds a KPI strip above the list: total, matching filters, new in the last
30 days with change, and a sparkline. Already subclass another admin, like
`UserAdmin`? Use the mixin:

```python
from django.contrib.auth.admin import UserAdmin
from pulse_admin.options import PulseModelAdminMixin

class MyUserAdmin(PulseModelAdminMixin, UserAdmin):
    pass
```

Override `get_pulse_kpis(request, cl)` to add your own tiles.

Every change list, with or without `PulseModelAdmin`, also gets:

- **A fixed layout on desktop** (at least 1024px wide and 600px tall): the
  header, search bar, KPIs, actions bar and pagination stay put, only the
  table rows scroll (under a sticky header row), and the filter panel scrolls
  on its own. Smaller screens scroll the page as usual.
- **Richer pagination**: "21–40 of 1,600 orders", first, previous, next and
  last buttons, page numbers, and a page box (type a number, press Enter). It
  is Django's `admin/pagination.html`, so a project override of that template
  still wins.

### How the creation date is found

Analytics need to know when a row was created. For each model, Pulse uses the
first of these that applies:

1. `PULSE_ADMIN["MODEL_DATE_FIELDS"]["app.model"]`
2. `pulse_date_field` on the `ModelAdmin`
3. a `DateField` or `DateTimeField` with `auto_now_add=True`
4. the first field whose name is in `DATE_FIELD_CANDIDATES` (`created_at`,
   `created`, `date_joined`, `timestamp`, `pub_date`, …)

A model without a creation date still shows totals and breakdowns.

## Dashboard widgets

The default dashboard is:

| Widget | What it shows |
|---|---|
| `KPIWidget` | Up to `MAX_KPIS` tiles: total, new in period, change, sparkline |
| `TrendWidget` | New records per day, week or month for the KPI models |
| `ActivityWidget` | Admin additions, changes and deletions over time (team-wide for superusers, otherwise your own) |
| `RecentActionsWidget` | Latest admin log entries |
| `ModelSizesWidget` | Largest tables |
| `TeamWidget` | Most active staff (superusers only) |
| `AppsWidget` | Every app and model with add and insights shortcuts |

Pick and order them with a setting:

```python
PULSE_ADMIN = {
    "DASHBOARD_WIDGETS": [
        "pulse_admin.dashboard.KPIWidget",
        ("pulse_admin.dashboard.TrendWidget", {"title": "Sign-ups", "models": ["accounts.user"]}),
        "myproject.dashboard.RevenueWidget",
        "pulse_admin.dashboard.RecentActionsWidget",
    ],
}
```

Or decide per request on your site:

```python
class MyAdminSite(PulseAdminSite):
    def get_dashboard_widgets(self, request):
        widgets = [KPIWidget, TrendWidget]
        if request.user.is_superuser:
            widgets.append(TeamWidget)
        return widgets
```

### Your own widgets

```python
from django.db.models import Sum
from pulse_admin.dashboard import ChartWidget, MetricWidget, Widget

def revenue(dashboard):
    period = dashboard.period          # .start, .end, .previous_start, .buckets, .labels
    current = Order.objects.filter(placed_at__gte=period.start, placed_at__lt=period.end)
    previous = Order.objects.filter(placed_at__gte=period.previous_start, placed_at__lt=period.start)
    return {
        "value": current.aggregate(v=Sum("total"))["v"] or 0,
        "previous": previous.aggregate(v=Sum("total"))["v"] or 0,   # optional: shows the change
        "series": [...],                                            # optional: sparkline
    }

RevenueWidget = (MetricWidget, {"title": "Revenue", "value": revenue, "prefix": "$", "icon": "card"})

TopCountries = (ChartWidget, {
    "title": "Customers by country",
    "kind": "bars",                     # "line", "column" or "bars"
    "data": lambda d: [{"label": "Germany", "value": 120}, {"label": "Japan", "value": 80}],
})

class ServerHealth(Widget):
    title = "Server health"
    width = "third"                     # "third", "half", "two-thirds" or "full"
    template_name = "myproject/widgets/health.html"   # can extend pulse_admin/widgets/card.html

    def get_context_data(self, dashboard):
        return {"uptime": "99.98%"}
```

A widget that raises an exception is logged and shown as an error card. With
`DEBUG = True` the exception is raised so you see the traceback.

## Settings

All settings live in one optional dict:

```python
PULSE_ADMIN = {
    # Branding
    "SITE_HEADER": "Acme Commerce",
    "SITE_TITLE": "Acme admin",
    "INDEX_TITLE": "Dashboard",
    "THEME": "indigo",                      # indigo, ocean, emerald or graphite
    "BRAND_COLOR": "#4f46e5",               # optional; replaces the theme's accent colour
    "LOGO": "img/logo.svg",                 # None = Pulse mark, "monogram", or an image
    "LOGO_DARK": "img/logo-dark.svg",       # optional, shown in dark mode
    "FAVICON": "img/favicon.svg",           # None = Pulse mark, False = none
    "ENVIRONMENT": ("Staging", "warning"),  # or a label, or a callable(request) -> (label, kind)

    # Dashboard
    "DASHBOARD_RANGES": [7, 30, 90, 365],
    "DEFAULT_RANGE": 30,
    "KPI_MODELS": ["shop.order", "shop.customer"],  # default: busiest models with a date field
    "MAX_KPIS": 4,
    "DASHBOARD_WIDGETS": None,              # None = default widgets

    # Analytics
    "MODEL_DATE_FIELDS": {"shop.order": "placed_on"},
    "EXCLUDE_FROM_ANALYTICS": ["sessions.session", "admin.logentry"],
    "CACHE_TIMEOUT": 60,                    # seconds; 0 disables caching
    "CACHE_ALIAS": "default",

    # Navigation
    "MODEL_ICONS": {"shop.order": "cart", "blog": "file"},
    "COMMAND_PALETTE": True,
    "SEARCH_RESULTS_PER_MODEL": 5,
    "PREFETCH": True,                       # prefetch admin pages on hover

    # Change lists
    "SHOW_INSIGHTS": True,
    "CSV_EXPORT_MAX_ROWS": None,
}
```

| Setting | Default | Notes |
|---|---|---|
| `SITE_TITLE`, `SITE_HEADER`, `INDEX_TITLE` | Django's | Override the site's attributes without subclassing. |
| `THEME` | `"indigo"` | Colour preset: `indigo`, `ocean`, `emerald` or `graphite` (monochrome). See [Theming](#theming). An unknown name is reported by `check` (W004). |
| `BRAND_COLOR` | theme accent | Must be a hex colour. Anything else is ignored and reported by `check`. Text on it is black or white, whichever has more contrast. |
| `LOGO` | Pulse mark | `None` for the Pulse mark, `"monogram"` for the site header's first letter on the accent colour, or an image: a static path, a root-relative path or an absolute URL. Shown 28px high. |
| `LOGO_DARK` | `None` | An image used in dark mode instead of `LOGO`. |
| `FAVICON` | Pulse mark | `None` for the Pulse mark, `False` to add no icon (keep your own), or an image path or URL. |
| `ENVIRONMENT` | `None` | Kind is one of `danger`, `warning`, `success`, `info` or `neutral`. A dotted path to a callable is accepted. |
| `DASHBOARD_RANGES` / `DEFAULT_RANGE` | `[7, 30, 90, 365]` / `30` | Up to 31 days is charted per day, up to 120 per week, beyond that per month. |
| `KPI_MODELS` / `MAX_KPIS` | auto / `4` | Research suggests 3–6 tiles. |
| `DATE_FIELD_CANDIDATES` | common names | Field names tried when no `auto_now_add` field exists. |
| `BREAKDOWN_LIMIT` / `MAX_BREAKDOWNS` | `8` / `6` | Top-N rows per breakdown (the rest are grouped as "Other") and breakdowns per insights page. |
| `RECENT_ACTIONS_LIMIT` | `8` | |
| `SEARCH_MIN_LENGTH` | `2` | |
| `PREFETCH` | `True` | Prefetches admin links on hover with the Speculation Rules API (Chromium; a no-op elsewhere). Delete links, popups and links marked `data-pulse-no-prefetch` are skipped. Set to `False` if a third-party admin view changes data on GET. |

Icons available for `MODEL_ICONS`: `grid table users user shield key lock box cart
card truck tag file book folder image calendar clock mail message bell star heart
globe link database layers building settings chart bars activity`. Unmapped
models are matched by name, so `Order` gets `cart` and `Invoice` gets `card`.

## Theming

The palette is built from a handful of CSS variables; every other colour
(hover states, links, focus rings, glass surfaces, background glows) is derived
from them. Light and dark values are written together with `light-dark()`.

**Pick a preset** with `PULSE_ADMIN["THEME"]`: `indigo` (default), `ocean`,
`emerald` or `graphite`. Each preset's button text meets WCAG AA contrast in
both modes.

**Make your own theme** in a stylesheet loaded after Pulse's: put it in the
`pulse_extrastyle` block of your `admin/base_site.html` (see below). Django's
`extrastyle` block loads before Pulse, so variables set there are overridden.

```css
body.pulse {
  --pa-accent: light-dark(#c2410c, #fb923c);    /* buttons, links, focus */
  --pa-on-accent: light-dark(#fff, #1c0a02);    /* text on the accent */
  --pa-accent-2: light-dark(#db2777, #f472b6);  /* second background glow */

  /* optional: the neutrals */
  --pa-canvas: light-dark(#f0f1f5, #0e0e11);    /* page background */
  --pa-surface: light-dark(#fff, #1c1c21);      /* cards */
  --pa-surface-2: light-dark(#f7f7fa, #24242a);
  --pa-text: light-dark(#18181b, #f4f4f5);
  --pa-text-2: light-dark(#3f3f46, #d4d4d8);
  --pa-muted: light-dark(#6b6b76, #9d9da8);

  /* optional: the typeface (defaults to the system UI font) */
  --pa-font: "Inter", system-ui, sans-serif;
}
```

**Replace the logo** with the `LOGO` setting (and `LOGO_DARK` for dark mode),
or override the `pulse_logo` block for any markup:

```django
{% block pulse_logo %}<img src="{% static 'img/logo.svg' %}" alt="" class="pa-logo pa-logo-image" height="28">{% endblock %}
```

**Buttons.** Submit buttons and `.button` links use the accent colour. Add
`pa-button-secondary`, `pa-button-ghost`, `pa-button-danger` or `pa-button-sm`
to your own buttons (in custom templates or `format_html`) for the other
styles.

### Keeping your own `admin/base_site.html`

Pulse's header, sidebar, stylesheet and script live in
`pulse_admin/base_site.html`. If your project overrides `admin/base_site.html`,
extend Pulse's template and override only the blocks you need:

```django
{% extends "pulse_admin/base_site.html" %}
{% load static %}

{% block pulse_extrastyle %}
  <link rel="stylesheet" href="{% static 'css/admin-theme.css' %}">
{% endblock %}
```

`manage.py check` warns (W003) when an `admin/base_site.html` hides Pulse.

## Security and performance

- **Permissions**: the dashboard, insights, search and export only use models
  the user may view, and always query through `ModelAdmin.get_queryset(request)`.
  Row-level restrictions in your admins apply to the numbers too. Team activity
  is shown only to superusers.
- **Database cost**: each series is a single `GROUP BY` on a truncated date, so
  cost grows with the number of buckets, not rows. Results are cached for
  `CACHE_TIMEOUT` seconds per query. Automatic KPI selection counts at most 25
  models; set `KPI_MODELS` on very large databases.
- **CSV export** streams rows, prefixes cells that start with `= + - @` (unless
  they are numbers) to defuse formula injection, and requires view permission.
- **Content-Security-Policy**: no inline event handlers or style attributes.
  The optional brand-colour `<style>` tag, `pulse.js` and the speculation-rules
  script it adds carry Django 6's `csp_nonce` when the CSP context processor is
  enabled.
- **Page weight**: `pulse.min.css` is about 68 KB (12 KB gzipped) and
  `pulse.js` about 18 KB, loaded with `defer`; no fonts or images are
  downloaded. Both URLs carry a hash of their contents, so browsers cache them
  until they change. Only the header, menus and save bar use `backdrop-filter`;
  cards are tinted, so scrolling stays smooth on long change lists.
- **Prefetch**: with `PREFETCH` on, Chromium browsers fetch an admin page when
  the pointer rests on its link, so most clicks feel instant. Delete and logout
  URLs and popups are never prefetched.

## Accessibility

Every chart has a "View as table" disclosure, an `aria-label`, and keyboard
support: focus the chart and use ←/→ to move the crosshair. Changes are shown by
arrow and sign, not colour alone. The chart palette was checked for colour-vision
deficiency in both themes, and the theme honours `prefers-reduced-motion` and
forced-colours mode. Keyboard shortcuts: **⌘K / Ctrl K** opens the palette,
**/** focuses the change-list search (or opens the palette), and **Esc** closes
menus.

## Try the demo

```bash
git clone https://github.com/AbdulWajid768/django-pulse-admin
cd django-pulse-admin
python -m venv .venv && . .venv/bin/activate
pip install -e .
python example/manage.py migrate
python example/manage.py seed_demo      # a year of fake shop data + user admin/admin
python example/manage.py runserver
```

Open <http://127.0.0.1:8000/admin/> and log in with `admin` / `admin`.

## Development

```bash
pip install -e ".[test]" ruff
pytest --cov                     # Python suite, 100% line and branch coverage
tox                              # Python 3.10–3.14 × Django 5.2 / 6.0 / 6.1
cd tests/js && npm install && npm test   # JavaScript suite (jsdom)
ruff check src tests example scripts
python scripts/minify_css.py     # after editing pulse.css: rebuilds pulse.min.css
```

Browsers load `pulse.min.css`; a test fails if it is older than `pulse.css`.

`docs/research.md` records the dashboard and Django-admin research behind
each feature.

## License

MIT
