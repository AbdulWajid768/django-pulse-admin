# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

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
