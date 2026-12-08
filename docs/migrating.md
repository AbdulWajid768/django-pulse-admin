# Moving to Pulse Admin

Pulse needs no changes to your `ModelAdmin`s, so moving to it is mostly
deleting the old theme's settings and copying a few values across. These guides
map each project's options to Pulse's. They were written against Jazzmin 4.1,
django-admin-interface 0.33 and Unfold 0.112; names may differ in other
versions.

Whatever you are moving from:

1. Install Pulse and put it in `INSTALLED_APPS` as the
   [README](../README.md#installation) shows, in place of the old theme's app.
2. Run `python manage.py check`. Pulse's checks catch a wrong app order and
   unknown setting values.
3. Search your templates for the old theme's name: a template that extends one
   of its templates must extend Django's (`admin/...`) or Pulse's
   (`pulse_admin/base_site.html`) instead.

Each guide ends with what Pulse does not do, so you know before you start.

---

## From Jazzmin

**Install.** Remove `"jazzmin"` from `INSTALLED_APPS`, add Pulse, then delete
`JAZZMIN_SETTINGS` and `JAZZMIN_UI_TWEAKS`. Jazzmin has no database tables.

| `JAZZMIN_SETTINGS` | Pulse |
|---|---|
| `site_title`, `site_header` | `SITE_TITLE`, `SITE_HEADER` |
| `site_brand` | `SITE_HEADER` (shown next to the logo) |
| `site_logo`, `login_logo` | `LOGO` (one logo for the header and login page) |
| `login_logo_dark` | `LOGO_DARK` |
| `site_icon` | `FAVICON` |
| `search_model` | Nothing to set: the command palette (⌘K / Ctrl K) searches every admin with `search_fields`. |
| `topmenu_links`, `usermenu_links`, `custom_links` | `SIDEBAR["links"]`. `name` becomes `title`, `new_window` becomes `new_tab`, `permissions` becomes `permission`; `url` may still be a URL name. Use `group` for a section title. |
| `hide_apps`, `hide_models` | `SIDEBAR["hide"]`, one list of app labels and `app.model` names |
| `order_with_respect_to` | `SIDEBAR["order"]` |
| `icons` | `MODEL_ICONS`, with Pulse's icon names (`"auth.user": "user"`), not Font Awesome classes. Models you leave out get an icon matched to their name. |
| `default_icon_parents`, `default_icon_children` | Not needed (see above). |
| `dashboard_counts` | `KPI_MODELS`: the KPI tiles show totals plus the change over the period. |
| `related_modal_active` | `RELATED_MODALS` (on by default) |
| `custom_css` | A stylesheet in the `pulse_extrastyle` block ([Theming](../README.md#keeping-your-own-adminbase_sitehtml)) |
| `custom_js` | A `<script>` in the `extrahead` block of your `admin/base_site.html` extending `pulse_admin/base_site.html` |
| `show_ui_builder`, `JAZZMIN_UI_TWEAKS` | `THEME`, `BRAND_COLOR`, `RADIUS` and `TEXT_SIZE` for everyone; the Appearance panel (`APPEARANCE_PANEL`) lets each user choose. Dark mode follows Django's own toggle. |
| `changeform_format: "horizontal_tabs"` (Jazzmin's default) | `pulse_tabs = True` on each `ModelAdmin` that should use tabs, or the `"tab"` class on chosen fieldsets and `classes = ["tab"]` on inlines |
| `changeform_format: "collapsible"` | Django's own `"collapse"` fieldset class |
| `changeform_format_overrides` | `pulse_tabs` per `ModelAdmin` |
| `language_chooser` | `LANGUAGE_SWITCHER` (on when `LANGUAGES` has more than one entry and `django.conf.urls.i18n` is in your URLs) |

**Not in Pulse:** Bootswatch themes, vertical tabs, a user avatar, a copyright
line and the login welcome text.

---

## From django-admin-interface

django-admin-interface keeps its theme in the database, so copy the values
before removing it.

1. Open the active theme in the admin and note the values you want to keep.
2. Copy the uploaded logo and favicon into your static files.
3. Drop its tables, then remove the apps:

   ```bash
   python manage.py migrate admin_interface zero
   ```

   Then remove `"admin_interface"` and `"colorfield"` from `INSTALLED_APPS`
   (keep `colorfield` if your own models use it).
4. `X_FRAME_OPTIONS = "SAMEORIGIN"` and the silenced `security.W019` check were
   needed for its modals. `PulseAdminSite` allows its own popup pages in a
   same-origin frame, so you can go back to Django's default (`DENY`) unless
   something else needs them.

| Theme field | Pulse |
|---|---|
| `title` | `SITE_HEADER` and `SITE_TITLE` |
| `logo` | `LOGO`, as a static path or URL |
| `favicon` | `FAVICON` |
| `env_name`, `env_color` | `ENVIRONMENT = ("Staging", "warning")`; the colour is one of `danger`, `warning`, `success`, `info` or `neutral` |
| `language_chooser_active` | `LANGUAGE_SWITCHER` |
| The colour fields | `THEME` and `BRAND_COLOR`, or the CSS variables in [Theming](../README.md#theming) |
| `css_module_rounded_corners` | `RADIUS` |
| `related_modal_active` | `RELATED_MODALS` (on by default) |
| `list_filter_dropdown` | Not needed: filters with more than ten choices get a search box. |
| `list_filter_highlight`, `list_filter_removal_links` | Filter chips above the list, each with a remove button |
| `list_filter_sticky`, `form_pagination_sticky` | Built in: on desktop the filter panel and paginator stay in place. |
| `form_submit_sticky`, `form_actions_sticky` | Built in: the save bar is always sticky. |
| `foldable_apps` | Built in: sidebar groups fold. |
| `show_fieldsets_as_tabs`, `show_inlines_as_tabs` | `pulse_tabs = True` on a `ModelAdmin`, or the `"tab"` class on chosen fieldsets and inlines |
| `collapsible_stacked_inlines`, `collapsible_tabular_inlines` | Django's own `classes = ["collapse"]` on the inline |
| `recent_actions_visible` | `RecentActionsWidget` in `DASHBOARD_WIDGETS` (in the defaults) |

**Not in Pulse:** editing the theme in the admin, several stored themes, and
the favicon environment marker.

---

## From Unfold

Unfold asks every `ModelAdmin` to inherit its class; Pulse doesn't, so most of
the work is going back to Django's classes.

**Install.** Remove `"unfold"` and every `"unfold.contrib.…"` app from
`INSTALLED_APPS`, add Pulse, and delete the `UNFOLD` setting.

**Admin classes.**

| Unfold | Pulse |
|---|---|
| `unfold.admin.ModelAdmin` | `django.contrib.admin.ModelAdmin`, or `PulseModelAdmin` for KPIs, Chart, CSV export columns and rows per page |
| `unfold.admin.TabularInline`, `StackedInline` | Django's `admin.TabularInline`, `admin.StackedInline` |
| Inline `tab = True` | `classes = ["tab"]` on the inline |
| Fieldset `"classes": ["tab"]` | The same: Pulse reads the same class. |
| `ordering_field = "position"` | `pulse_sortable = "position"`; rows drag while the list is ordered by that field (set `ordering = ["position"]`). |
| `conditional_fields` (Alpine.js expressions) | `pulse_conditional_fields = {"field": {"other": value_or_list}}`: equality only |
| `unfold.contrib.filters` `RangeDateFilter`, `RangeDateTimeFilter` | `pulse_admin.filters.DateRangeFilter` (handles both) |
| `RangeNumericFilter` | `pulse_admin.filters.NumericRangeFilter` |
| Unfold's dropdown, text and autocomplete filters | Django's filters; long choice lists get a search box. |
| `@unfold.decorators.display` | `@admin.display` (drop `label=` and `header=`) |
| `@unfold.decorators.action` with `actions_list`, `actions_row`, `actions_detail` | Django admin actions, or links in `change_list_object_tools.html` / `change_form_object_tools.html` |
| `compressed_fields`, `warn_unsaved_form`, `list_fullwidth`, `list_filter_submit`, `list_filter_sheet` | Remove. |
| Unfold widgets in `formfield_overrides` | Remove; Pulse styles Django's widgets. |
| `unfold.forms` user forms on your `UserAdmin` | Django's `UserAdmin` (add `PulseModelAdminMixin` first if you want Pulse's list features) |
| `unfold.contrib.import_export`, `simple_history`, `reversion`, `constance`, … | Remove: Pulse styles these add-ons when they are installed. Put `PulseModelAdmin` first in the class list. |

**Settings.**

| `UNFOLD` | Pulse |
|---|---|
| `SITE_TITLE`, `SITE_HEADER` | `SITE_TITLE`, `SITE_HEADER` |
| `SITE_LOGO`, `SITE_ICON` (light/dark) | `LOGO` and `LOGO_DARK` |
| `SITE_FAVICONS` | `FAVICON` |
| `ENVIRONMENT` (a callback returning a label and colour) | `ENVIRONMENT`, also a dotted path to a callable taking the request, returning `(label, kind)` |
| `COLORS` | `THEME`, `BRAND_COLOR`, or the CSS variables in [Theming](../README.md#theming) |
| `SIDEBAR["navigation"]` | `SIDEBAR["order"]` and `SIDEBAR["links"]`; icons through `MODEL_ICONS` with Pulse's icon names, not Material Symbols |
| `SIDEBAR["show_search"]` | Built in: the sidebar has a filter box. |
| `COMMAND["search_models"]` | Built in: the command palette searches records of every admin with `search_fields`. |
| `DASHBOARD_CALLBACK` and an `admin/index.html` template | `DASHBOARD_WIDGETS` or `get_dashboard_widgets()` ([Dashboard widgets](../README.md#dashboard-widgets)); `MetricWidget` and `ChartWidget` take a function of the period. |
| `SHOW_LANGUAGES` | `LANGUAGE_SWITCHER` |
| `STYLES`, `SCRIPTS` | The `pulse_extrastyle` and `extrahead` blocks of your `admin/base_site.html` |

**Not in Pulse:** Unfold's component library and Tailwind classes for custom
pages, change list tabs (`TABS`), row and detail actions, a custom login image,
and conditional fields with arbitrary expressions.
