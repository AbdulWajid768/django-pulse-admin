# Listings and announcements (draft, not published)

Drafts for telling people about Pulse Admin. **Nothing here has been posted or
submitted.** Replace `<demo URL>` once the read-only demo is deployed (see
"Hosting a public demo" in the README), check every claim against the release
you announce, and post from your own accounts.

Each place has its own rules on self-promotion; read them before posting.

---

## Django Packages

Grid: **Admin Interface** (and **Admin Styling** if it exists).

- **Name:** django-pulse-admin
- **Repository:** https://github.com/AbdulWajid768/django-pulse-admin
- **PyPI:** django-pulse-admin
- **Description:** An analytics-first theme and dashboard for the Django admin.
  KPI tiles, trend charts, per-model insights and a "Chart" button on every
  change list, plus a command palette, saved views, related-object dialogs and
  form tabs. No models, migrations, JavaScript build or CDN; existing
  ModelAdmins keep working.

Grid features to fill in: dark mode yes; dashboard yes; charts yes;
requires ModelAdmin changes no; database tables no; JavaScript build no;
Django 5.2, 6.0, 6.1.

## awesome-django (pull request)

Section: **Admin → Admin Themes** (or the closest admin section).

```markdown
- [django-pulse-admin](https://github.com/AbdulWajid768/django-pulse-admin) - Analytics-first admin theme with a KPI dashboard, per-model insights and a command palette; no build step or migrations.
```

PR title: `Add django-pulse-admin`

PR body:

> Adds django-pulse-admin, an MIT-licensed theme and dashboard for the Django
> admin. It works with existing ModelAdmins, needs no migrations or JavaScript
> build, and supports Django 5.2–6.1. Tested on every supported Django version
> with 100% Python test coverage.

## Django Forum (Show & Tell)

**Title:** Pulse Admin: an analytics-first theme and dashboard for the Django admin

> Hi all. I've been building Pulse Admin, a theme for the Django admin that
> also shows what is happening in your data.
>
> **What it adds**
>
> - A dashboard of KPI tiles, trends, admin activity and system health that
>   works from your models with no code, with targets and a per-user layout
> - Insights for every model, and a "Chart" button that charts exactly the
>   rows your filters and search select
> - A command palette (⌘K) that searches records across every admin
> - Saved views, a column chooser, range filters, drag-and-drop ordering
> - Related objects in an in-page dialog instead of a popup window, form tabs
>   and conditional fields
> - A site-wide history page and a weekly email digest
> - Styling for import-export, simple-history, reversion, constance,
>   modeltranslation and celery-beat
>
> **How it fits in**
>
> Two lines in `INSTALLED_APPS`. Your ModelAdmins, `UserAdmin` and third-party
> admins keep working; all numbers go through `get_queryset()`, so row-level
> permissions apply. There are no models, no migrations, no JavaScript build
> and no CDN, and it works under a strict CSP.
>
> Demo (read-only, log in as admin/admin): `<demo URL>`
> Code: https://github.com/AbdulWajid768/django-pulse-admin
>
> If you're moving from Jazzmin, django-admin-interface or Unfold, there's a
> migration guide in `docs/migrating.md`. I'd love feedback, especially on
> what stops you from switching admin themes.

## Reddit r/django

**Title:** I built an admin theme that puts your data first: dashboard, per-model insights and "Chart this filtered list", no migrations or build step

> Pulse Admin is an MIT-licensed theme for the Django admin. Besides a new
> look (light/dark, glass, phone-friendly), it adds a dashboard computed from
> your models, a Chart button on every change list, a ⌘K palette that searches
> records, saved views, related-object dialogs and form tabs.
>
> It's two lines in INSTALLED_APPS and your existing ModelAdmins keep working.
> No models, migrations, JS build or CDN.
>
> Read-only demo (admin/admin): `<demo URL>`
> GitHub: https://github.com/AbdulWajid768/django-pulse-admin
>
> Feedback welcome, including what's missing compared with the theme you use
> now.

## Short post (Mastodon, Bluesky, LinkedIn)

> Pulse Admin: an analytics-first theme for the #Django admin. KPI dashboard,
> per-model insights, "Chart" on every filtered list, ⌘K record search, saved
> views. Two lines in INSTALLED_APPS, no migrations, no JS build.
> Demo: `<demo URL>` · https://github.com/AbdulWajid768/django-pulse-admin

## Release notes (GitHub release / PyPI)

Use the CHANGELOG's entries for the version, headed with one line on what the
release is for, and link the demo and `docs/migrating.md`.

## Before announcing

- [ ] The demo is deployed, reseeds on start, and rejects changes.
- [ ] Screenshots in the README show the current release.
- [ ] The version is on PyPI and the CHANGELOG has a dated entry.
- [ ] Every feature named above is in the released version.
