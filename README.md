# Django Pulse Admin

**A modern, analytics-first skin and dashboard for the Django admin.**

Pulse Admin wraps the stock Django admin. Your `ModelAdmin`s, permissions, forms
and inlines keep working, and you get:

- **A real dashboard**: KPI tiles with period-over-period change, sparklines and
  optional targets, a trend chart of new records, admin activity, a
  recent-actions feed, records by model, most active staff and a system health
  check, all switchable between 7 days, 30 days, 90 days and 12 months. Each
  user can hide and reorder widgets.
- **Insights for every model**: trend, period comparison, average per
  day/week/month, and automatic breakdowns by choice fields, booleans and foreign
  keys. Linked from every change list.
- **"Chart" on every change list**: chart exactly the rows your filters and
  search select, over time or by status, category or owner.
- **Better change lists**: saved views, a column chooser, rows per page,
  drag-and-drop ordering, date and number range filters, searchable filter
  lists and filter chips.
- **Better forms**: related objects open in an in-page dialog instead of a
  popup window, fieldsets and inlines as tabs, fields that show only when
  another field has a given value, and Ctrl/⌘ S to save.
- **A command palette** (⌘K / Ctrl K): jump to any model or "Add" page, and
  search records across every admin. It respects permissions and `get_queryset()`.
- **A site-wide history page** and a **weekly email digest** of what changed.
- **A macOS-style glass theme for every admin page**: light and dark modes
  (using Django's own toggle), colour presets, translucent header and save bar,
  a sidebar with icons, count badges, custom links and collapsible groups that
  becomes a drawer on phones, toasts, keyboard shortcuts, an environment badge,
  your brand colour and logo, and an Appearance panel where each user picks
  their own accent colour, corners and text size.
- **Looks right with the add-ons you already use**: django-import-export,
  django-simple-history, django-reversion, django-constance,
  django-modeltranslation and django-celery-beat.
- **Export selected to CSV** on every change list, protected against
  spreadsheet formula injection.
- **Your own widgets** in a few lines: metrics, charts or any HTML.

Everything is server-rendered. There is **no JavaScript build, no CDN, no
database tables and no dependency besides Django**. Charts are plain SVG with a
"View as table" fallback, and the pages work under a strict
Content-Security-Policy.

| Dashboard (dark) | Dashboard (light) |
|---|---|
| ![Dashboard in dark mode](https://raw.githubusercontent.com/AbdulWajid768/django-pulse-admin/main/docs/screenshots/dashboard-dark.jpg) | ![Dashboard in light mode](https://raw.githubusercontent.com/AbdulWajid768/django-pulse-admin/main/docs/screenshots/dashboard-light.jpg) |
| **Change list with KPIs and filter chips** | **Model insights** |
| ![Change list](https://raw.githubusercontent.com/AbdulWajid768/django-pulse-admin/main/docs/screenshots/changelist.jpg) | ![Insights](https://raw.githubusercontent.com/AbdulWajid768/django-pulse-admin/main/docs/screenshots/insights.jpg) |

Requirements: Python 3.10+, Django 5.2, 6.0 or 6.1.

---

## Why Pulse

There are good admin themes already. Pulse is built around three choices:

1. **Numbers first.** Most themes change how the admin looks; Pulse also tells
   you what is happening in your data. The dashboard, insights and "Chart"
   button work from your models with no code, and always through your
   `ModelAdmin.get_queryset()`, so row-level permissions apply to the numbers.
2. **Keep your admin code.** Two lines in `INSTALLED_APPS`. Existing
   `ModelAdmin`s, `UserAdmin`, inlines and third-party admins keep working;
   `PulseModelAdmin` is optional and adds features rather than being required
   for styling. Removing Pulse is the same two lines.
3. **Nothing to run or migrate.** No models, no migrations, no JavaScript
   build, no CDN, no extra Python dependency. Per-user choices (saved views,
   columns, dashboard layout, appearance) are kept in the user's browser.

How the popular options are set up (from each project's own docs and code,
December 2026; corrections welcome):

| | Pulse Admin | Jazzmin | django-admin-interface | Unfold |
|---|---|---|---|---|
| **Installed by** | two entries in `INSTALLED_APPS` | an app above the admin (every setting optional) | two apps and `migrate` | an app above the admin, and each `ModelAdmin` inherits `unfold.admin.ModelAdmin` |
| **Theme configured in** | `PULSE_ADMIN` setting | settings and a live customiser | the admin itself (stored in the database) | `UNFOLD` setting |
| **Database tables** | none | none | yes (themes) | none |
| **Front end** | one stylesheet and plain JavaScript | AdminLTE 4, Bootstrap 5 | CSS on top of Django's admin | Tailwind, Alpine.js, HTMX, Chart.js |
| **Dashboard** | analytics from your models, no code | record counts for chosen models | Django's index | components you fill with your own data |

When something else fits better: choose **Unfold** for its component library
and Tailwind styling if you are happy to change your `ModelAdmin` base classes;
**django-admin-interface** if non-developers should edit the theme in the admin;
**Jazzmin** for Bootswatch themes. The [full comparison](https://github.com/AbdulWajid768/django-pulse-admin/blob/main/docs/comparison.md)
also covers Grappelli, Baton and SimpleUI, with versions, licences and
features. Moving from one of them? See the
[migration guides](https://github.com/AbdulWajid768/django-pulse-admin/blob/main/docs/migrating.md).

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
> only), filter chips, the column chooser, tabs, related-object dialogs and
> keyboard shortcuts. The dashboard, insights, record search, history page and
> CSV export come from `PulseAdminSite`.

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
from pulse_admin.filters import DateRangeFilter, NumericRangeFilter
from pulse_admin.options import PulseModelAdmin

@admin.register(Order)
class OrderAdmin(PulseModelAdmin):
    list_display = ["reference", "customer", "total", "status", "placed_on"]
    list_filter = ["status", ("placed_on", DateRangeFilter), ("total", NumericRangeFilter)]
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

| Attribute | Default | What it does |
|---|---|---|
| `pulse_date_field` | auto | The field that records when a row was created ([how it is found](#how-the-creation-date-is-found)). |
| `pulse_export_fields` | `list_display` | Columns of the CSV export. |
| `pulse_show_kpis` / `pulse_kpi_days` | `True` / `30` | The KPI strip and its period. |
| `pulse_per_page_choices` | `(25, 50, 100, 200)` | A "Rows" menu in the paginator (plus `list_per_page`); the choice is kept in a cookie per model. `None` hides it. |
| `pulse_sortable` | `None` | A number field holding each row's position. Rows can then be dragged (or moved with the arrow keys) into order while the list is sorted by that field. Saving checks change permission on every row and logs each change. On an inline, the field is renumbered in page order on submit. |
| `pulse_chart` | `True` | The "Chart" button. |
| `pulse_chart_fields` | choice, boolean and foreign key fields the admin shows | Fields the chart may group by. Only the model's own fields are accepted. By default only fields in the admin's form, `list_display` or `list_filter` are offered, here and on the insights page. |

**Chart.** The "Chart" button opens a chart of the rows the list currently
shows, with the same filters and search: new rows over time (with the
dashboard's period picker), or a count per value of one field. It needs view
permission and goes through `get_queryset()`.

Every change list, with or without `PulseModelAdmin`, also gets:

- **Views**: save the current filters, search and ordering under a name and
  come back to them from the "Views" menu. Up to 20 per model.
- **Columns**: hide and show `list_display` columns from the "Columns" menu.
- **Range filters**: `DateRangeFilter` (whole days, in the current time zone,
  on a `DateTimeField`) and `NumericRangeFilter` work in any `list_filter`.
  Their URL parameters are ordinary `__gte`/`__lte` lookups, so links and
  bookmarks keep working.
- **Filter search**: a filter with more than ten choices gets a box that
  narrows the list.
- **A fixed layout on desktop** (at least 1024px wide and 860px tall): the
  header, search bar, KPIs, actions bar and pagination stay put, only the
  table rows scroll (under a sticky header row), and the filter panel scrolls
  on its own. Smaller or shorter windows scroll the page as usual, and on a
  phone the filter panel folds to its heading.
- **Richer pagination**: "21–40 of 1,600 orders", first, previous, next and
  last buttons, page numbers, and a page box (type a number, press Enter). It
  is Django's `admin/pagination.html`, so a project override of that template
  still wins.

Saved views, hidden columns, the dashboard layout and appearance choices are
kept in the browser's local storage, per user. They do not follow a user to
another browser, and Pulse adds no tables to your database.

### How the creation date is found

Analytics need to know when a row was created. For each model, Pulse uses the
first of these that applies:

1. `PULSE_ADMIN["MODEL_DATE_FIELDS"]["app.model"]`
2. `pulse_date_field` on the `ModelAdmin`
3. a `DateField` or `DateTimeField` with `auto_now_add=True`
4. the first field whose name is in `DATE_FIELD_CANDIDATES` (`created_at`,
   `created`, `date_joined`, `timestamp`, `pub_date`, …)

A model without a creation date still shows totals and breakdowns.

## Forms

These work on any `ModelAdmin`; nothing to subclass.

**Related objects in a dialog.** The add, change, delete and lookup buttons next
to a foreign key open in an in-page dialog instead of a popup window, and the
field updates when you save, as before. `PulseAdminSite` allows its popup pages
in a same-origin frame; on other sites the dialog is used only when the
clickjacking settings allow it, and the popup window is the fallback. Turn it
off with `RELATED_MODALS = False`.

**Tabs.** Give fieldsets the `"tab"` class, or inlines `classes = ["tab"]`, to
show them as tabs; `pulse_tabs = True` on the `ModelAdmin` tabs all of them.
The tab with the first error opens first and shows an error count.

```python
class CustomerAdmin(admin.ModelAdmin):
    fieldsets = [
        ("Profile", {"fields": ["name", "email"], "classes": ["tab"]}),
        ("Plan", {"fields": ["plan", "is_active"], "classes": ["tab"]}),
    ]
```

**Conditional fields.** Show a field only while other fields hold given
values (a value or a list of values; `True`/`False` for checkboxes):

```python
class TicketAdmin(admin.ModelAdmin):
    pulse_conditional_fields = {
        "resolution": {"resolved": True},
        "refund_amount": {"status": ["refunded", "partially_refunded"]},
    }
```

Hiding is a convenience, not validation: check the values in the form's
`clean()` as usual.

## Navigation

```python
PULSE_ADMIN = {
    "SIDEBAR": {
        "hide": ["auth.group", "sites"],             # apps or models
        "order": ["shop", "shop.order", "shop.ticket"],
        "links": [
            {"title": "Docs", "url": "https://example.com/docs", "new_tab": True},
            {"title": "Pending orders", "url": "/admin/shop/order/?status__exact=pending",
             "icon": "cart", "group": "Shortcuts", "permission": "shop.view_order"},
        ],
    },
    "MODEL_BADGES": {"shop.order": "shop.admin.pending_orders"},  # callable(request)
}
```

A link's `url` may be a URL or a URL name; `permission` may be one permission
or a list (all are needed). A badge can also come from a `pulse_badge(self,
request)` method on the `ModelAdmin`; either returns a number, a string, a
`(value, kind)` pair (`kind` as for `ENVIRONMENT`) or `None`. Badges are
cached per user for `CACHE_TIMEOUT` seconds.

When `LANGUAGES` has more than one entry and `django.conf.urls.i18n` is in your
URLs, the user menu gets a language menu (`LANGUAGE_SWITCHER = False` hides it).

## Dashboard widgets

The default dashboard is:

| Widget | What it shows |
|---|---|
| `KPIWidget` | Up to `MAX_KPIS` tiles: total, new in period, change, sparkline, and progress towards `KPI_TARGETS` |
| `TrendWidget` | New records per day, week or month for the KPI models |
| `ActivityWidget` | Admin additions, changes and deletions over time (team-wide for superusers, otherwise your own) |
| `RecentActionsWidget` | Latest admin log entries, with a link to the full history |
| `ModelSizesWidget` | Largest tables |
| `TeamWidget` | Most active staff (superusers only) |
| `AppsWidget` | Every app and model with add and insights shortcuts |

Also available:

| Widget | What it shows |
|---|---|
| `HealthWidget` | Superusers only: databases, cache, unapplied migrations and `DEBUG`, plus Celery workers and your own checks when asked. Results are cached for `CACHE_TIMEOUT`; a failing check shows red instead of breaking the page. |

```python
from pulse_admin.dashboard import HealthWidget

def search_index():
    return "ok", "12,034 documents"      # "ok", "warning" or "error", and a detail

PULSE_ADMIN = {
    "DASHBOARD_WIDGETS": [
        "pulse_admin.dashboard.KPIWidget",
        (HealthWidget, {"celery_app": "myproject.celery.app", "checks": [search_index]}),
    ],
    "KPI_TARGETS": {"shop.order": 300},  # 300 new orders every 30 days, scaled to the period
}
```

**Customize.** Each user can hide and reorder widgets with the "Customize"
button; the layout is kept in their browser. `DASHBOARD_CUSTOMIZE = False`
turns it off.

Pick and order the widgets with a setting:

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

class ServerStatus(Widget):
    title = "Server status"
    width = "third"                     # "third", "half", "two-thirds" or "full"
    template_name = "myproject/widgets/status.html"   # can extend pulse_admin/widgets/card.html

    def get_context_data(self, dashboard):
        return {"uptime": "99.98%"}
```

A widget that raises an exception is logged and shown as an error card. With
`DEBUG = True` the exception is raised so you see the traceback.

## History

`/admin/pulse-admin/history/` lists every admin addition, change and deletion,
newest first and grouped by day, filterable by model, action and user. Each user
sees only the models they may view. Users who are not superusers see their own
entries, plus others' entries on rows that `ModelAdmin.get_queryset()` shows
them, as on Django's per-object history; others' deletions are left out. The
Recent actions widget links to it.

## Email digest

```bash
python manage.py pulse_digest --base-url https://admin.example.com
```

Emails each active superuser a summary of the last 7 days: new records per
model (only the models that user may view) and, for superusers, admin activity,
with links back to the admin. Run it from cron or your task scheduler.

| Option | |
|---|---|
| `--days N` | Period to cover (default 7). |
| `--user USERNAME` | Send to this active staff user instead of every superuser; repeat for more. |
| `--site dotted.path` | The `AdminSite` (default `django.contrib.admin.site`). |
| `--base-url URL` | Origin for links; without it the email has none. |
| `--from EMAIL` | Sender (default `DEFAULT_FROM_EMAIL`). |
| `--dry-run` | Print the emails instead of sending them. |

## Third-party admin apps

Pulse styles the admin pages of django-import-export, django-simple-history,
django-reversion, django-constance, django-modeltranslation and
django-celery-beat. The extra stylesheet (about 1 KB gzipped) loads only when
one of them is installed; `INTEGRATION_STYLES = False` turns it off.

Put `PulseModelAdmin` (or the mixin) **first** when combining admins:

```python
class BookAdmin(PulseModelAdmin, ImportExportModelAdmin, SimpleHistoryAdmin):
    ...
```

Pulse's change list template extends the `change_list_template` of the next
admin class in the MRO, so the add-on's buttons (Import, Export, Recover
deleted…) stay.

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
    "RADIUS": "default",                    # sharp, default or round
    "TEXT_SIZE": "default",                 # default or large
    "APPEARANCE_PANEL": True,               # per-user accent, corners and text size
    "LOGO": "img/logo.svg",                 # None = Pulse mark, "monogram", or an image
    "LOGO_DARK": "img/logo-dark.svg",       # optional, shown in dark mode
    "FAVICON": "img/favicon.svg",           # None = Pulse mark, False = none
    "ENVIRONMENT": ("Staging", "warning"),  # or a label, or a callable(request) -> (label, kind)

    # Dashboard
    "DASHBOARD_RANGES": [7, 30, 90, 365],
    "DEFAULT_RANGE": 30,
    "KPI_MODELS": ["shop.order", "shop.customer"],  # default: busiest models with a date field
    "MAX_KPIS": 4,
    "KPI_TARGETS": {"shop.order": 300},     # new records to aim for every 30 days
    "DASHBOARD_WIDGETS": None,              # None = default widgets
    "DASHBOARD_CUSTOMIZE": True,            # users may hide and reorder widgets

    # Analytics
    "MODEL_DATE_FIELDS": {"shop.order": "placed_on"},
    "EXCLUDE_FROM_ANALYTICS": ["sessions.session", "admin.logentry"],
    "CACHE_TIMEOUT": 60,                    # seconds; 0 disables caching
    "CACHE_ALIAS": "default",

    # Navigation
    "MODEL_ICONS": {"shop.order": "cart", "blog": "file"},
    "SIDEBAR": {},                          # hide, order and links; see Navigation
    "MODEL_BADGES": {},                     # {"app.model": callable(request)}
    "LANGUAGE_SWITCHER": True,
    "COMMAND_PALETTE": True,
    "SEARCH_RESULTS_PER_MODEL": 5,
    "PREFETCH": True,                       # prefetch admin pages on hover

    # Forms, feedback and keyboard
    "RELATED_MODALS": True,                 # related objects in a dialog, not a popup
    "TOAST_MESSAGES": True,
    "KEYBOARD_SHORTCUTS": True,
    "INTEGRATION_STYLES": True,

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
| `RADIUS` / `TEXT_SIZE` | `"default"` | Corner rounding (`sharp`, `default`, `round`) and text size (`default`, `large`) for everyone. |
| `APPEARANCE_PANEL` | `True` | An "Appearance" item in the user menu: each user picks an accent colour, corners and text size, kept in their browser. Superusers can copy the result as settings. |
| `LOGO` | Pulse mark | `None` for the Pulse mark, `"monogram"` for the site header's first letter on the accent colour, or an image: a static path, a root-relative path or an absolute URL. Shown 28px high. |
| `LOGO_DARK` | `None` | An image used in dark mode instead of `LOGO`. |
| `FAVICON` | Pulse mark | `None` for the Pulse mark, `False` to add no icon (keep your own), or an image path or URL. |
| `ENVIRONMENT` | `None` | Kind is one of `danger`, `warning`, `success`, `info` or `neutral`. A dotted path to a callable is accepted. |
| `DASHBOARD_RANGES` / `DEFAULT_RANGE` | `[7, 30, 90, 365]` / `30` | Up to 31 days is charted per day, up to 120 per week, beyond that per month. |
| `KPI_MODELS` / `MAX_KPIS` | auto / `4` | Research suggests 3–6 tiles. |
| `KPI_TARGETS` | `{}` | `{"app.model": n}`: n new records every 30 days. Tiles show progress, scaled to the chosen period. Models without a creation date are skipped. |
| `DASHBOARD_CUSTOMIZE` | `True` | The dashboard's "Customize" button. |
| `DATE_FIELD_CANDIDATES` | common names | Field names tried when no `auto_now_add` field exists. |
| `BREAKDOWN_LIMIT` / `MAX_BREAKDOWNS` | `8` / `6` | Top-N rows per breakdown (the rest are grouped as "Other") and breakdowns per insights page. |
| `RECENT_ACTIONS_LIMIT` | `8` | |
| `SIDEBAR` | `{}` | `hide`, `order` and `links`; see [Navigation](#navigation). |
| `MODEL_BADGES` | `{}` | Count badges in the sidebar; see [Navigation](#navigation). |
| `LANGUAGE_SWITCHER` | `True` | Needs more than one entry in `LANGUAGES` and `django.conf.urls.i18n` in your URLs. |
| `SEARCH_MIN_LENGTH` | `2` | |
| `PREFETCH` | `True` | Prefetches admin links on hover with the Speculation Rules API (Chromium; a no-op elsewhere). Delete links, popups and links marked `data-pulse-no-prefetch` are skipped. Set to `False` if a third-party admin view changes data on GET. |
| `RELATED_MODALS` | `True` | See [Forms](#forms). |
| `TOAST_MESSAGES` | `True` | Success and info messages show as toasts that pause on hover and focus; warnings and errors stay in the page. |
| `KEYBOARD_SHORTCUTS` | `True` | See [Accessibility](#accessibility). Each user can turn single-key shortcuts off. |
| `INTEGRATION_STYLES` | `True` | See [Third-party admin apps](#third-party-admin-apps). |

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

**Let users choose.** The Appearance panel in the user menu lets each user
pick an accent colour, corners and text size for themselves. Superusers can
copy their choice as `PULSE_ADMIN` settings for everyone.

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

- **Permissions**: the dashboard, insights, charts, search, history, digest and
  export only use models the user may view, and always query through
  `ModelAdmin.get_queryset(request)`. Row-level restrictions in your admins
  apply to the numbers too. Team activity and system health are shown only to
  superusers. Drag-and-drop ordering checks change permission on every row.
- **Database cost**: each series is a single `GROUP BY` on a truncated date, so
  cost grows with the number of buckets, not rows. Results, sidebar badges and
  health checks are cached for `CACHE_TIMEOUT` seconds. The dashboard counts
  every row in up to 25 models (skipping proxies of models that are listed
  too): to pick the KPI tiles, and for the "Records by model" widget. It does
  this even for admins with `show_full_result_count = False`. On tables large
  enough for `COUNT(*)` to be slow, name the KPI models and leave that widget
  out:

  ```python
  PULSE_ADMIN = {
      "KPI_MODELS": ["shop.order", "shop.customer"],
      "DASHBOARD_WIDGETS": [  # the defaults, without ModelSizesWidget
          "pulse_admin.dashboard.KPIWidget",
          "pulse_admin.dashboard.TrendWidget",
          "pulse_admin.dashboard.ActivityWidget",
          "pulse_admin.dashboard.RecentActionsWidget",
          "pulse_admin.dashboard.TeamWidget",
          "pulse_admin.dashboard.AppsWidget",
      ],
  }
  ```

  The KPI tiles still count the models they show.
- **CSV export** streams rows, prefixes cells that start with `= + - @` (unless
  they are numbers) to defuse formula injection, and requires view permission.
  It is a site-wide action, so it also appears on admins with no other
  actions. Turn it off everywhere with `enable_csv_export = False` on your
  `PulseAdminSite` subclass, or for one admin with `actions = None` (or
  `site.disable_action("export_as_csv")` and re-adding it where you want it).
- **Content-Security-Policy**: no inline event handlers, style attributes or
  `data:` URIs. Every Pulse script and the optional brand-colour `<style>` tag
  carry the page's nonce (Django 6's `csp_nonce`, or django-csp's
  `request.csp_nonce` when its settings place the nonce). Under a policy without a nonce or `'unsafe-inline'`
  (enforced or report-only), Pulse leaves out the inline speculation rules and
  applies `BRAND_COLOR` from `appearance.js` instead of a `<style>` tag, so the
  browser logs no violations. Widget icons (select chevrons, date and time
  shortcuts) are CSS masks of small SVG files under `static/pulse_admin/img/`;
  if `STATIC_URL` is on another origin, serve them with an
  `Access-Control-Allow-Origin` header, as browsers fetch mask images with CORS.
- **Page weight** (gzipped): every page loads `pulse.min.css` (about 18 KB),
  `pulse.js` (about 14 KB, deferred) and `appearance.js` (about 2 KB, not
  deferred, so a user's saved appearance applies before the first paint).
  Change lists add `views.js` (2 KB) and the dashboard `dashboard.js` (2 KB);
  the add-on stylesheet (1 KB) loads only when an add-on is installed. No fonts
  are downloaded; the only images are a few tiny SVG widget icons. Every URL carries a hash of the files' contents, so
  browsers cache them until they change. Only the header, menus and save bar
  use `backdrop-filter`; cards are tinted, so scrolling stays smooth on long
  change lists.
- **Prefetch**: with `PREFETCH` on, Chromium browsers fetch an admin page when
  the pointer rests on its link, so most clicks feel instant. Delete and logout
  URLs and popups are never prefetched.

## Accessibility

Every chart has a "View as table" disclosure, an `aria-label`, and keyboard
support: focus the chart and use ←/→ to move the crosshair. Changes are shown by
arrow and sign, not colour alone. Tabs follow the ARIA tabs pattern, toasts are
announced through a live region, sortable rows move with the arrow keys, and
the rows and language menus wait for an Apply button when used from the
keyboard. The theme honours `prefers-reduced-motion` and forced-colours mode.

Keyboard shortcuts (press **?** for the list):

| Keys | |
|---|---|
| ⌘K / Ctrl K | Open the command palette |
| ⌘S / Ctrl S | Save and continue editing |
| ⌘↵ / Ctrl ↵ | Save |
| Esc | Close a dialog or menu |
| / | Search this list |
| n | Add a new item |
| j / k | Next or previous row |
| x | Select the row |
| [ / ] | Previous or next page |
| g h | Go to the dashboard |

Single-key shortcuts can be turned off by each user in the **?** panel (for
screen reader and speech input users) or for everyone with
`KEYBOARD_SHORTCUTS = False`. See [docs/accessibility.md](https://github.com/AbdulWajid768/django-pulse-admin/blob/main/docs/accessibility.md)
for what has been checked and the known gaps.

## Compatibility

Pulse supports the Django versions that Django itself supports from 5.2 on, and
is tested against each of them (5.2, 6.0 and 6.1) on every change. It builds on
documented admin APIs where they exist, and on a few internals where they
don't:

- `AdminSite._registry`, to list registered models;
- the change list's `ChangeList` class (extended, not replaced), its
  `get_ordering()`, `root_queryset` and `get_query_string()`, and the
  `ORDER_VAR` and `ERROR_FLAG` constants;
- the admin templates it overrides (`base_site.html`, `change_list.html`,
  `change_form.html`, `nav_sidebar.html`, `pagination.html`,
  `search_form.html` and a few smaller ones), always extending Django's own
  and overriding blocks;
- the admin's related-object JavaScript: the `django:show-related` and
  `django:lookup-related` events and the `dismiss…Popup` functions.

If a new Django release changes one of these, Pulse gets a patch release.
Pulse follows [Semantic Versioning](https://semver.org/): settings and
`PulseModelAdmin` attributes are not removed or renamed in a minor release,
and changes are listed in the [changelog](https://github.com/AbdulWajid768/django-pulse-admin/blob/main/CHANGELOG.md).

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

**Hosting a public demo.** `PULSE_DEMO_READ_ONLY=1` turns the example into a
read-only demo: settings come from the environment (`DJANGO_SECRET_KEY`,
`DJANGO_ALLOWED_HOSTS`, `DJANGO_DEBUG`), the login page shows the demo login,
and visitors can look around and export CSV but every other change is turned
away. `example/Dockerfile` builds it (from the repository root) and
`render.yaml` describes it for Render; the database is reseeded on every start.

```bash
docker build -f example/Dockerfile -t pulse-admin-demo .
docker run -p 8000:8000 -e DJANGO_SECRET_KEY=change-me pulse-admin-demo
```

## Development

```bash
pip install -e ".[test]" ruff
pytest --cov                     # Python suite, 100% line and branch coverage
tox                              # Django 5.2 on Python 3.10–3.13, Django 6.0 and 6.1 on 3.12–3.14
cd tests/js && npm install && npm test   # JavaScript suite (jsdom)
ruff check src tests example scripts
python scripts/minify_css.py     # after editing a stylesheet: rebuilds the .min.css files
```

Browsers load the minified stylesheets; a test fails if one is older than its
source.

`docs/research.md` records the dashboard and Django-admin research behind
each feature.

## License

MIT
