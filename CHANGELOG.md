# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] – 2026-12-09

First release on PyPI (0.1.0 was never published there).

### Security
- Pages under a strict Content-Security-Policy without a nonce (for example
  `default-src 'self'`) no longer log violations on every load: Pulse reads
  the enforced and report-only policies and leaves out the inline speculation
  rules, applies `BRAND_COLOR` from `appearance.js` instead of an inline
  `<style>`, and loads its widget icons from SVG files instead of `data:` URIs
  (select chevrons, date and time shortcuts and selector icons used to be
  blocked). Pulse scripts, including the related-object dialog's response
  page, also take django-csp's `request.csp_nonce`, but only when the page
  already generated it or django-csp's settings say where it goes: reading it
  under django-csp 3's defaults would add it to `default-src` and switch off
  the project's `'unsafe-inline'` there. Django's own nonce is now used even
  when nothing else on the page read it first: on Django 6.0 a nonce-based
  `SECURE_CSP` blocked Pulse's scripts.
- The history page showed users who are not superusers every entry on the
  models they may view, including the names and change messages of rows that
  `ModelAdmin.get_queryset()` hides from them. They now see their own entries
  and others' entries on rows they can still see; others' deletions are left
  out.
- The insights page and the "Chart" button grouped rows by any choice, boolean
  or foreign key field, even one the `ModelAdmin` leaves out of its form, list
  and filters. Without `pulse_chart_fields` they now offer only fields the
  admin shows.
- The example project's read-only demo could be bypassed: a change list POST
  that named "Export selected to CSV" in one action field ran the action in
  another (for example "Delete selected"), and `_save` saved editable rows.
- Both GitHub workflows run with a read-only token by default.

### Added
- macOS-style glass theme: translucent header and save bar, sidebar in the
  macOS source-list style, aligned label/field forms, readable change lists
  (zebra rows, sentence-case headers, one-line object links) and a consistent
  4px spacing scale.
- `THEME` setting with four presets (`indigo`, `ocean`, `emerald`,
  `graphite`); the palette is derived from a few `--pa-*` variables so a custom
  theme is a handful of lines.
- `pulse_admin/base_site.html`, so projects that override
  `admin/base_site.html` can extend it and keep the theme.
- System checks W003 (an `admin/base_site.html` hides Pulse) and W004 (unknown
  `THEME`).
- The sidebar opens as a drawer on phones.
- `PREFETCH` setting: admin links are prefetched on hover with the Speculation
  Rules API.
- `LOGO_DARK` and `FAVICON` settings, a Pulse mark as the default logo and
  favicon, `LOGO = "monogram"`, and a `pulse_logo` block to replace the logo.
- Pagination shows the range ("21–40 of 1,600 orders") and has first,
  previous, next and last buttons and a page box.
- On a tall desktop window (at least 860px) the change list fits the window:
  the search bar, actions and pagination stay in place, the table scrolls
  under a sticky header row and the filter panel scrolls on its own.
- Button classes `pa-button-secondary`, `pa-button-ghost`, `pa-button-danger`
  and `pa-button-sm`.
- Related objects open in an in-page dialog instead of a popup window
  (`RELATED_MODALS`).
- Fieldsets with the `"tab"` class and inlines with `classes = ["tab"]` show
  as tabs; `pulse_tabs = True` tabs a whole form.
- `pulse_conditional_fields` shows a field only while other fields hold given
  values.
- `DateRangeFilter` and `NumericRangeFilter` for `list_filter`, and a search
  box on filters with more than ten choices.
- `SIDEBAR` setting to hide, reorder and add links to the sidebar;
  `MODEL_BADGES` and `pulse_badge(request)` for count badges; a language menu
  in the user menu (`LANGUAGE_SWITCHER`).
- A "Columns" menu on every change list, a "Rows" menu
  (`pulse_per_page_choices`) and drag-and-drop ordering (`pulse_sortable`),
  also for inlines.
- Toasts for success and info messages (`TOAST_MESSAGES`), keyboard shortcuts
  with a help panel (`KEYBOARD_SHORTCUTS`), and an Appearance panel where each
  user picks an accent colour, corners and text size (`APPEARANCE_PANEL`,
  `RADIUS`, `TEXT_SIZE`).
- A "Chart" button on change lists that charts the rows matching the current
  filters and search (`pulse_chart`, `pulse_chart_fields`).
- Saved views: a "Views" menu that stores filters, search and ordering by name.
- A history page of every admin change, filterable by model, action and user.
- Dashboard: each user can hide and reorder widgets (`DASHBOARD_CUSTOMIZE`),
  KPI tiles show progress towards `KPI_TARGETS`, and a new `HealthWidget`
  checks databases, cache, migrations, `DEBUG` and optionally Celery.
- `manage.py pulse_digest` emails a summary of recent activity.
- Styles for django-import-export, django-simple-history, django-reversion,
  django-constance, django-modeltranslation and django-celery-beat
  (`INTEGRATION_STYLES`), and Pulse's change list template builds on the next
  admin's `change_list_template`, so add-on buttons stay.
- A read-only demo mode for the example project, with a Dockerfile and a
  Render blueprint.
- A release workflow that builds, checks and publishes to PyPI with trusted
  publishing when a `v*` tag is pushed.
- Docs: a sourced comparison with Unfold, Jazzmin, django-admin-interface,
  Grappelli, Baton and SimpleUI (`docs/comparison.md`), migration guides from Jazzmin,
  django-admin-interface and Unfold (`docs/migrating.md`), an accessibility
  statement (`docs/accessibility.md`) and a compatibility policy.

### Changed
- Pages load `pulse.min.css`; static URLs are cache-busted by a hash of the
  files instead of the package version, so an upgrade never serves stale CSS.
- Text on a custom `BRAND_COLOR` is black or white, whichever has more contrast.
- The login page is a centred card on any screen size, with a clearer error
  message.
- Buttons, selects, autocomplete fields, the date and time pickers and the
  `filter_horizontal` selector are restyled to match the theme.
- Sidebar badges are cached per user for `CACHE_TIMEOUT`.
- The cache-busting hash covers every Pulse stylesheet and script.
- The fixed change list layout needs a window at least 860px tall (was 600px);
  shorter windows scroll the page, so the table is never squeezed to a few
  rows.
- On a phone the filter panel folds to its "Filter" heading, opened by a tap,
  so the rows come first; it starts open when a filter is in use.
- The last dashboard widget on a row widens to the row's end instead of
  leaving a gap.
- The rows, Columns and Views buttons wrap onto a new line together.
- The filter panel is narrower on laptop-width windows, leaving the table room
  for more columns.
- An Appearance accent that would be hard to see (graphite in dark mode, a
  pale custom colour in light mode) gets a shade with at least 3:1 contrast
  against the page in that mode.

### Fixed
- Insights, the "Chart" view and every `PulseModelAdmin` change list crashed
  with a 500 when a `ModelAdmin.get_fieldsets()` needs an object (for example
  one that reads `obj.user`). Pulse now falls back to `list_display` and
  `list_filter` and logs one warning per admin class.
- Command palette results linked to the wrong object, or a 404, for primary
  keys containing characters the admin escapes in URLs (`/`, `_`, …): they are
  now quoted like the admin's own links.
- The history page's user filter did nothing for user models with UUID or
  string primary keys.
- A proxy model registered next to its concrete model was counted twice by
  the automatic KPIs and "Records by model".
- A project's own `{% block branding %}` (a plain `#site-name`, often an `h1`
  with a logo or a `<small>` version) now matches the Pulse header and login
  card instead of Django's large, light heading.
- Breadcrumbs and content were misaligned with the sidebar on Django 6.
- Invisible text on secondary link buttons ("Reset password", "No, take me
  back") and on the theme toggle icon.
- Fields wider than the screen and a save bar covering half the page on phones.
- Date/time and multi-select fields ignored the form's label column.
- The calendar and clock popups did not close on a click outside them, and
  covered the button that opened them.
- "Today" and "Now" were underlined and wrapped onto a second line.
- The user menu was right-aligned with an uppercase "Log out" in a separate
  box, and buttons on the page showed through it.
- Choosing from the rows or language menu with the keyboard reloaded the page
  on the first arrow key; it now waits for Apply or Enter.
- `PulseModelAdmin` replaced a custom `ChangeList`; it now extends it.
- Customizing the dashboard made every widget spill about 34px into the row
  below it.
- The Appearance panel's corner and text-size controls shared a class with
  the Admin activity bar, which put a grey box behind the bar's legend and
  extra space above the controls.
- The graphite swatch was invisible in dark mode.
- Sort arrows in a sorted column header stacked under the label.
- Django's `calc(100% - 270px)` cap on the rows left an empty strip next to the
  filter panel.
- Content scrolling under the header showed through it too clearly.
- Opening the Appearance panel by script before choosing anything raised an
  error.
- On Django 5.2 the change list, title and forms used Django 6 layout rules
  that did not match: the Add/Chart buttons sat below the title, the filter
  panel dropped under the rows, the action bar ran 25px past the table, an
  empty date bar showed, help text and password fields left the field column,
  and the subtitle was not muted.
- On Django 5.2 and 6.0 the action dropdown lost its chevron and padding,
  and on phones its Go / Run button dropped to a line of its own.
- "Today" and "Now" sat 2px below their date and time fields.
- On Django 5.2 the theme toggle icon was cropped to half a shape.
- A wide table could push the filter panel past the edge of the page.
- A short change list on a tall window had an empty box under its rows.
- On the login page a long site name ran past the card, phones hid the
  environment badge, and the Log in button (like every input button) showed
  no keyboard focus ring.

## [0.1.0] – 2026-11-30

First release.

### Added
- `PulseAdminSite` with an analytics dashboard as the admin index.
- Dashboard widgets: KPI tiles, new-records trend, admin activity, recent
  actions feed, records by model, most active staff, applications grid.
- Custom widgets: `MetricWidget`, `ChartWidget`, `HTMLWidget` and a `Widget`
  base class; configure with `DASHBOARD_WIDGETS` or `get_dashboard_widgets()`.
- Per-model insights page with trend, period comparison and automatic
  breakdowns by choice, boolean and foreign-key fields.
- Command palette (⌘K / Ctrl K) with model navigation and permission-aware
  record search across all `ModelAdmin`s.
- `PulseModelAdmin` / `PulseModelAdminMixin`: KPI strip on change lists,
  `pulse_date_field`, `pulse_export_fields`.
- Site-wide "Export selected to CSV" action with formula-injection protection.
- Modern light and dark theme for every admin page, environment badge, brand
  colour and logo settings, filter chips, density toggle, collapsible sidebar.
- Dependency-free, CSP-friendly SVG charts with table views and keyboard support.
- System checks for installation order and settings typos.
- Support for Django 5.2, 6.0 and 6.1 on Python 3.10+.

[Unreleased]: https://github.com/AbdulWajid768/django-pulse-admin/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/AbdulWajid768/django-pulse-admin/releases/tag/v0.2.0
