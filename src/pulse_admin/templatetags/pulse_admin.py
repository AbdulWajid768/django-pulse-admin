from __future__ import annotations

import functools
import hashlib
from pathlib import Path

from django import template
from django.conf import settings
from django.contrib.admin.views.main import PAGE_VAR
from django.templatetags.static import static
from django.urls import NoReverseMatch, reverse
from django.utils.formats import number_format
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from django.utils.text import capfirst
from django.utils.translation import gettext as _

from .. import __version__, charts, conf, csp, icons, navigation

register = template.Library()

# The light-mode accent of each THEME preset, for the Appearance panel.
THEME_SWATCHES = {
    "indigo": "#5b57e6",
    "ocean": "#0066d6",
    "emerald": "#047857",
    "graphite": "#1d1d1f",
}


STATIC_DIR = Path(__file__).resolve().parent.parent / "static" / "pulse_admin"


@functools.cache
def asset_version() -> str:
    """A short hash of Pulse's CSS and JS, so browsers fetch them again after
    every change instead of serving a stale cached copy."""
    digest = hashlib.sha256()
    for name in (
        "css/pulse.min.css",
        "css/pulse-integrations.min.css",
        "js/pulse.js",
        "js/appearance.js",
        "js/frame.js",
        "js/views.js",
        "js/dashboard.js",
    ):
        digest.update((STATIC_DIR / name).read_bytes())
    return digest.hexdigest()[:10]


def _asset_url(value):
    """A static path becomes its static URL; URLs and root-relative paths pass
    through; empty values (None, False, "") become None."""
    if not value:
        return None
    if value.startswith(("http://", "https://", "/", "data:")):
        return value
    return static(value)


def _frames_allowed(context) -> bool:
    """Whether admin popups may load in an iframe on this page: always on a
    PulseAdminSite (it sends SAMEORIGIN), otherwise only when the project's
    clickjacking settings allow same-origin frames."""
    if context.get("pulse_admin_site"):
        return True
    if str(getattr(settings, "X_FRAME_OPTIONS", "DENY")).upper() == "SAMEORIGIN":
        return True
    return "django.middleware.clickjacking.XFrameOptionsMiddleware" not in settings.MIDDLEWARE


def _current_app(context) -> str:
    request = context.get("request")
    return getattr(request, "current_app", None) or "admin"


@register.simple_tag(takes_context=True)
def pulse_config(context) -> dict:
    """Everything the base template needs, resolved once per page."""
    request = context.get("request")
    cached = getattr(request, "_pulse_config", None)
    if cached is not None:
        return cached
    namespace = _current_app(context)
    try:
        search_url = reverse(f"{namespace}:pulse_search")
    except NoReverseMatch:
        search_url = None
    brand = conf.brand_color()
    logo = conf.get("LOGO")
    favicon = conf.get("FAVICON")
    nonce = csp.nonce(context)
    # Under a policy that would block an inline <style>, appearance.js
    # applies the brand colour instead (through the CSSOM, which CSP allows).
    brand_style = bool(brand) and csp.allows_inline("style", nonce)
    config = {
        "version": __version__,
        "asset_version": asset_version(),
        "nonce": nonce,
        "theme": conf.theme(),
        "brand_color": brand,
        "brand_on": conf.on_color(brand) if brand else None,
        "brand_style": brand_style,
        "brand_script": bool(brand) and not brand_style,
        "logo": None if logo in (None, "monogram") else _asset_url(logo),
        "logo_dark": _asset_url(conf.get("LOGO_DARK")) if logo != "monogram" else None,
        "logo_monogram": logo == "monogram",
        "favicon": (
            static("pulse_admin/img/pulse-mark.svg") if favicon is None else _asset_url(favicon)
        ),
        "environment": conf.environment(request) if request is not None else None,
        "palette": bool(conf.get("COMMAND_PALETTE")),
        "search_url": search_url,
        "search_min_length": conf.get("SEARCH_MIN_LENGTH"),
        "modals": bool(conf.get("RELATED_MODALS")) and _frames_allowed(context),
        # The prefetch rules are an inline script: left out where it'd be refused.
        "prefetch_root": (
            reverse(f"{namespace}:index")
            if conf.get("PREFETCH") and csp.allows_inline("script", nonce)
            else None
        ),
        "radius": conf.radius(),
        "text_size": conf.text_size(),
        "appearance": bool(conf.get("APPEARANCE_PANEL")),
        "toasts": bool(conf.get("TOAST_MESSAGES")),
        "customize": bool(conf.get("DASHBOARD_CUSTOMIZE")),
        "integrations": conf.integration_styles(),
        "shortcuts": bool(conf.get("KEYBOARD_SHORTCUTS")),
        "themes": [(name, THEME_SWATCHES[name]) for name in conf.THEMES],
    }
    if request is not None:
        request._pulse_config = config
    return config


@register.simple_tag(takes_context=True)
def pulse_nonce(context) -> str:
    """The page's CSP nonce, for pages that don't load ``pulse_config``."""
    return csp.nonce(context)


@register.simple_tag(takes_context=True)
def pulse_sidebar(context, available_apps):
    """The sidebar's apps (SIDEBAR "hide"/"order" applied, with badges) and
    extra link sections."""
    request = context.get("request")
    return {
        "apps": navigation.apps(available_apps, request, context.get("pulse_admin_site")),
        "links": navigation.links(request),
    }


@register.simple_tag
def pulse_languages():
    """The language menu's URL, or None when it should not show."""
    if not (conf.get("LANGUAGE_SWITCHER") and settings.USE_I18N and len(settings.LANGUAGES) > 1):
        return None
    try:
        return reverse("set_language")
    except NoReverseMatch:
        return None


@register.simple_tag
def pulse_icon(name, size=18, label="", css_class=""):
    return icons.svg(name, size=size, label=label, css_class=css_class)


@register.simple_tag
def pulse_model_icon(app_label, model_name, size=16):
    return icons.svg(icons.name_for_model(app_label, str(model_name)), size=size)


@register.simple_tag
def pulse_icon_sprite():
    """All icons as ``<symbol>`` elements so JavaScript can reference them."""
    symbols = format_html_join(
        "",
        '<symbol id="pa-i-{}" viewBox="0 0 24 24">{}</symbol>',
        ((name, mark_safe(body)) for name, body in icons.ICONS.items()),
    )
    return format_html(
        '<svg xmlns="http://www.w3.org/2000/svg" class="pa-sprite" aria-hidden="true">{}</svg>',
        symbols,
    )


@register.simple_tag
def pulse_palette_items(available_apps):
    """Navigation entries for the command palette (rendered with json_script)."""
    items = []
    for app in available_apps or []:
        for model in app.get("models", []):
            icon = icons.name_for_model(app["app_label"], model["object_name"])
            if model.get("admin_url"):
                items.append(
                    {
                        "title": str(model["name"]),
                        "subtitle": str(app["name"]),
                        "url": model["admin_url"],
                        "icon": icon,
                        "kind": "model",
                    }
                )
            if model.get("add_url"):
                items.append(
                    {
                        "title": _("Add %(name)s") % {"name": str(model["name"]).lower()},
                        "subtitle": str(app["name"]),
                        "url": model["add_url"],
                        "icon": "plus",
                        "kind": "action",
                    }
                )
    return items


@register.simple_tag
def pulse_filter_chips(cl):
    """Active change-list filters as removable chips."""
    chips = []
    if cl is None:
        return chips
    active = cl.get_filters_params()
    for spec in getattr(cl, "filter_specs", []):
        params = [p for p in spec.expected_parameters() if p and p in active]
        if not params:
            continue
        selected = [str(c["display"]) for c in spec.choices(cl) if c.get("selected")]
        if not selected:
            selected = [", ".join(map(str, _as_list(active[p]))) for p in params]
        if not "".join(selected):
            continue  # only empty values, e.g. a blank range filter end
        chips.append(
            {
                "title": capfirst(str(spec.title)),
                "value": ", ".join(selected),
                "remove_url": cl.get_query_string(remove=params),
            }
        )
    if getattr(cl, "query", ""):
        chips.append(
            {
                "title": _("Search"),
                "value": cl.query,
                "remove_url": cl.get_query_string(remove=["q"]),
            }
        )
    return chips


@register.simple_tag
def pulse_page_info(cl):
    """Where the change list's current page sits: its row range and the
    first / previous / next / last page links (None at either end)."""
    paged = cl.multi_page and not (cl.show_all and cl.can_show_all)
    count = cl.result_count
    page, pages = (cl.page_num, cl.paginator.num_pages) if paged else (1, 1)
    start = (page - 1) * cl.list_per_page + 1 if count else 0
    end = min(page * cl.list_per_page, count) if paged else count

    def url(number, available):
        return cl.get_query_string({PAGE_VAR: number}) if available else None

    return {
        "start": number_format(start, force_grouping=True),
        "end": number_format(end, force_grouping=True),
        "total": number_format(count, force_grouping=True),
        "name": cl.opts.verbose_name if count == 1 else cl.opts.verbose_name_plural,
        "page": page,
        "pages": pages,
        "first_url": url(1, page > 1),
        "prev_url": url(page - 1, page > 1),
        "next_url": url(page + 1, page < pages),
        "last_url": url(pages, page < pages),
    }


@register.simple_tag
def pulse_conditions(model_admin):
    """``pulse_conditional_fields`` with every value as a list of strings,
    the way pulse.js reads a form: ``{"field": {"other": ["a", "b"]}}``.
    True and False become "true" and "false" (a checkbox), None "" (empty)."""
    rules = getattr(model_admin, "pulse_conditional_fields", None) or {}

    def text(value):
        if isinstance(value, bool):
            return "true" if value else "false"
        return "" if value is None else str(value)

    return {
        str(target): {
            str(source): [text(v) for v in _as_list(wanted)]
            for source, wanted in conditions.items()
        }
        for target, conditions in rules.items()
    } or None


@register.simple_tag
def pulse_rows(cl):
    """The paginator's "Rows" menu: ``{"choices", "current", "cookie"}``, or
    None for a ModelAdmin without PulseModelAdminMixin, without choices, or
    a list too short to need it."""
    choices = getattr(cl.model_admin, "get_pulse_per_page_choices", lambda: [])()
    if not choices or cl.result_count <= choices[0]:
        return None
    return {
        "choices": choices,
        "current": cl.list_per_page,
        "cookie": cl.model_admin.pulse_per_page_cookie,
    }


def _as_list(value):
    return value if isinstance(value, (list, tuple)) else [value]


@register.simple_tag(takes_context=True)
def pulse_range_url(context, days):
    """The current URL with ``range`` set to ``days``, other params preserved."""
    request = context["request"]
    params = request.GET.copy()
    params["range"] = days
    return "?" + params.urlencode()


@register.filter
def pulse_compact(value):
    return charts.compact(value)


@register.filter
def pulse_initials(user):
    name = ""
    if hasattr(user, "get_full_name"):
        name = user.get_full_name() or ""
    if not name.strip():
        name = user.get_username() if hasattr(user, "get_username") else str(user)
    parts = [p for p in name.replace(".", " ").replace("_", " ").split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()
