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
- **A modern theme for every admin page**: light and dark modes (using Django's
  own toggle), a sticky header and save bar, a sidebar with icons and collapsible
  groups, filter chips, a table density toggle, an environment badge, and your
  brand colour and logo.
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
    "BRAND_COLOR": "#4f46e5",               # any hex colour; drives buttons, links and focus rings
    "LOGO": "img/logo.svg",                 # static path or absolute URL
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

    # Change lists
    "SHOW_INSIGHTS": True,
    "CSV_EXPORT_MAX_ROWS": None,
}
```

| Setting | Default | Notes |
|---|---|---|
| `SITE_TITLE`, `SITE_HEADER`, `INDEX_TITLE` | Django's | Override the site's attributes without subclassing. |
| `BRAND_COLOR` | indigo | Must be a hex colour. Anything else is ignored and reported by `check`. |
| `LOGO` | monogram | A static path, a root-relative path or an absolute URL. |
| `ENVIRONMENT` | `None` | Kind is one of `danger`, `warning`, `success`, `info` or `neutral`. A dotted path to a callable is accepted. |
| `DASHBOARD_RANGES` / `DEFAULT_RANGE` | `[7, 30, 90, 365]` / `30` | Up to 31 days is charted per day, up to 120 per week, beyond that per month. |
| `KPI_MODELS` / `MAX_KPIS` | auto / `4` | Research suggests 3–6 tiles. |
| `DATE_FIELD_CANDIDATES` | common names | Field names tried when no `auto_now_add` field exists. |
| `BREAKDOWN_LIMIT` / `MAX_BREAKDOWNS` | `8` / `6` | Top-N rows per breakdown (the rest are grouped as "Other") and breakdowns per insights page. |
| `RECENT_ACTIONS_LIMIT` | `8` | |
| `SEARCH_MIN_LENGTH` | `2` | |

Icons available for `MODEL_ICONS`: `grid table users user shield key lock box cart
card truck tag file book folder image calendar clock mail message bell star heart
globe link database layers building settings chart bars activity`. Unmapped
models are matched by name, so `Order` gets `cart` and `Invoice` gets `card`.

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
- **Content-Security-Policy**: no inline scripts or inline style attributes. The
  optional brand-colour `<style>` tag carries Django 6's `csp_nonce` when the
  CSP context processor is enabled.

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
ruff check src tests example
```

`docs/research.md` records the dashboard and Django-admin research behind
each feature.

## License

MIT
