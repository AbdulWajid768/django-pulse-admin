# How Pulse compares with other Django admin themes

As of **8 December 2026**. Every fact about another project comes from its
PyPI metadata and its own README at the version named below. Projects change
quickly, so check the linked source before you rely on a detail, and please
[open an issue](https://github.com/AbdulWajid768/django-pulse-admin/issues) if
something here is wrong or out of date.

The aim is to help you pick, not to declare a winner. Several of these
projects do things Pulse does not.

## At a glance

| | Pulse Admin | Unfold | Jazzmin | django-admin-interface | Grappelli | Baton | SimpleUI |
|---|---|---|---|---|---|---|---|
| **Version checked** | 0.2.0 | [0.112.0](https://pypi.org/project/django-unfold/) | [4.1.1](https://pypi.org/project/django-jazzmin/) | [0.33.1](https://pypi.org/project/django-admin-interface/) | [5.0.1](https://pypi.org/project/django-grappelli/) | [5.15.0](https://pypi.org/project/django-baton/) | [2026.1.13](https://pypi.org/project/django-simpleui/) |
| **Licence** | MIT | MIT | MIT | MIT | BSD | MIT | Apache-2.0 per PyPI metadata (the README badge says MIT) |
| **Django** | 5.2, 6.0, 6.1 | 5.2, 6.0, 6.1 | 5.2, 6.0, 6.1 | 4.2 – 6.1 | 5.2, 6.0, 6.1 | 4.2 – 6.1 | not stated |
| **Python** | 3.10+ | 3.13+ | 3.11+ | 3.11+ | not stated | 3.10+ | not stated |
| **Extra Python dependencies** | none | none (optional extras) | none | django-colorfield | none | requests | none |
| **Front end** | one stylesheet, plain JavaScript | Tailwind CSS, Alpine.js, HTMX, Chart.js | AdminLTE 4, Bootstrap 5 | CSS over Django's admin | its own CSS and jQuery | Bootstrap 5, jQuery, Material Symbols | Vue, Element UI |
| **Paid tier** | no | — | no | no | no | AI features need a subscription key | a separate "Simple Pro" product |

"—" means the project's README does not say.

## Installing

| | What you change |
|---|---|
| **Pulse Admin** | Two entries in `INSTALLED_APPS` (Pulse's app above the admin, and Pulse's admin config in place of `django.contrib.admin`). No migrations, no URL changes, no `ModelAdmin` changes. |
| **Unfold** | `unfold` above the admin, and each `ModelAdmin` inherits `unfold.admin.ModelAdmin` to be styled. |
| **Jazzmin** | `jazzmin` above the admin. Every setting is optional (`JAZZMIN_SETTINGS`, `JAZZMIN_UI_TWEAKS`). |
| **django-admin-interface** | `admin_interface` and `colorfield` above the admin, then `migrate`. Optional themes are loaded as fixtures with `loaddata`. |
| **Grappelli** | `grappelli` above the admin, `path("grappelli/", include("grappelli.urls"))` in `urls.py`, and the `request` context processor. |
| **Baton** | `baton` above the admin and `baton.autodiscover` as the last app, `migrate`, import `admin` from `baton.autodiscover` in `urls.py` and add `path("baton/", include("baton.urls"))`. |
| **SimpleUI** | `simpleui` above the admin. |

Removing Pulse is the reverse of its two lines: it adds no tables, no URLs and
no base classes your code depends on (`PulseModelAdmin` is optional and only
adds features).

## Features

✓ built in · ◐ partly, or needs your code · — not listed in the project's README or docs.

| | Pulse | Unfold | Jazzmin | admin-interface | Grappelli | Baton | SimpleUI |
|---|---|---|---|---|---|---|---|
| Dark mode | ✓ | ✓ | ✓ | — | ✓ follows Django's switch | ✓ | — |
| Dashboard | ✓ analytics from your models, no code | ◐ components you fill with your own data | ◐ app list, with record counts for models you choose | — | ◐ a dashboard you define in code | ◐ tabs with your own templates | — |
| Charts | ✓ dashboard, insights page and a "Chart" button on change lists | ◐ chart components you feed | — | — | — | — | — |
| Command palette / global search | ✓ across every `ModelAdmin`, no code | ✓ | ◐ models you list in settings | — | — | ◐ you write the search endpoint | — |
| Related objects in a modal | ✓ | — | ✓ | ✓ | — | — | — |
| Tabbed forms | ✓ | ✓ | ✓ | ✓ | — | ✓ | — |
| Conditional fields | ✓ | ✓ | — | — | — | — | — |
| Range filters (date, number) | ✓ | ✓ | — | — | — | — | — |
| Sortable change lists and inlines | ✓ | ✓ | — | — | ◐ inlines | ✓ | — |
| Environment badge | ✓ | ✓ | — | ✓ | — | — | — |
| Theme edited in the admin, stored in the database | — | — | — | ✓ | — | — | — |
| Ready-made themes | 4 presets plus any colour | colour settings | 26 (Bootstrap and Bootswatch) | 4 fixtures plus your own | one, light and dark | light and dark | several built in |
| Third-party app styles (import-export, simple-history, …) | ✓ | ✓ | — | — | — | — | — |
| AI writing tools | — | — | — | — | — | ✓ (subscription) | — |

The feature rows come from each project's README and documentation. A "—"
means we did not find the feature listed there, not that it is impossible:
several of these can be added with your own templates or code.

## Where each one fits

- **Pulse Admin**: you want numbers about your data on day one (KPI tiles,
  trends, per-model insights, charts of a filtered change list) without
  touching existing `ModelAdmin`s, adding tables, or shipping a JavaScript
  build or CDN. Choices each user makes (saved views, columns, dashboard
  layout, appearance) stay in their browser, so nothing needs migrating.
- **Unfold**: you are building a large back office and want a component
  library (cards, charts, actions in many places, WYSIWYG, many filter types)
  in Tailwind, and you are happy to change your `ModelAdmin` base classes.
  It needs Python 3.13 or later.
- **Jazzmin**: you want a drop-in restyle with many ready-made Bootswatch
  themes, a live customiser and change-form layouts, on Bootstrap.
- **django-admin-interface**: non-developers should change the logo, title and
  colours from the admin itself, or you still run Django 4.2.
- **Grappelli**: you want a long-established, conservative grid layout with
  related-object lookups and a dashboard defined in Python.
- **Baton**: you want AI help in the admin (translations, summaries,
  corrections, image generation) and accept a subscription for it, or you
  still run Django 4.2.
- **SimpleUI**: your team works mainly in Chinese and likes the Element UI look.

Moving from one of them? See the
[migration guides](https://github.com/AbdulWajid768/django-pulse-admin/blob/main/docs/migrating.md)
for Jazzmin, django-admin-interface and Unfold.

## Sources

- Unfold: <https://pypi.org/project/django-unfold/>, <https://github.com/unfoldadmin/django-unfold>, <https://unfoldadmin.com/docs/configuration/settings/>, <https://unfoldadmin.com/docs/configuration/command/>
- Jazzmin: <https://pypi.org/project/django-jazzmin/>, <https://github.com/farridav/django-jazzmin>, <https://django-jazzmin.readthedocs.io/configuration/>
- django-admin-interface: <https://pypi.org/project/django-admin-interface/>, <https://github.com/fabiocaccamo/django-admin-interface>
- Grappelli: <https://pypi.org/project/django-grappelli/>, <https://django-grappelli.readthedocs.io/en/latest/quickstart.html>, <https://django-grappelli.readthedocs.io/en/latest/customization.html>, <https://django-grappelli.readthedocs.io/en/latest/dashboard_setup.html>
- Baton: <https://pypi.org/project/django-baton/>, <https://github.com/otto-torino/django-baton>
- SimpleUI: <https://pypi.org/project/django-simpleui/>, <https://github.com/newpanjing/simpleui>
