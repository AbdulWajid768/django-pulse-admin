"""Settings for Pulse Admin.

All options live in a single ``PULSE_ADMIN`` dict in your Django settings. Values
are read on every access so ``override_settings`` works in tests.
"""

from __future__ import annotations

import re
from typing import Any

from django.conf import settings
from django.utils.module_loading import import_string

DEFAULTS: dict[str, Any] = {
    # Branding
    "SITE_TITLE": None,
    "SITE_HEADER": None,
    "INDEX_TITLE": None,
    "BRAND_COLOR": None,
    # Colour preset, one of THEMES. BRAND_COLOR, when set, replaces its accent.
    "THEME": "indigo",
    # None for the Pulse mark, "monogram" for the site's initial, or an image:
    # a static path, a root-relative path or an absolute URL.
    "LOGO": None,
    # Corner rounding, one of RADII, and text size, one of TEXT_SIZES.
    "RADIUS": "default",
    "TEXT_SIZE": "default",
    # An "Appearance" panel in the user menu: each user may pick their own
    # accent colour, corners and text size (kept in their browser), and
    # superusers can copy the result as settings.
    "APPEARANCE_PANEL": True,
    "LOGO_DARK": None,  # optional image for dark mode
    # None for the Pulse mark, False for no favicon, or an image path/URL.
    "FAVICON": None,
    # A label (str), a (label, kind) tuple, or a dotted path / callable taking
    # the request and returning either. kind is one of BADGE_KINDS.
    "ENVIRONMENT": None,
    # Dashboard
    "DASHBOARD_WIDGETS": None,
    "DASHBOARD_RANGES": [7, 30, 90, 365],
    "DEFAULT_RANGE": 30,
    "KPI_MODELS": None,
    "MAX_KPIS": 4,
    # {"app.model": n}: aim for n new records every 30 days. KPI tiles show
    # progress towards it, scaled to the chosen period.
    "KPI_TARGETS": {},
    # Let each user hide and reorder dashboard widgets (kept in the browser).
    "DASHBOARD_CUSTOMIZE": True,
    "RECENT_ACTIONS_LIMIT": 8,
    # Analytics
    "MODEL_DATE_FIELDS": {},
    "DATE_FIELD_CANDIDATES": [
        "created_at",
        "created",
        "date_created",
        "created_on",
        "creation_date",
        "date_joined",
        "joined_at",
        "timestamp",
        "registered_at",
        "signed_up_at",
        "opened_at",
        "placed_at",
        "ordered_at",
        "submitted_at",
        "added_at",
        "pub_date",
        "published_at",
        "action_time",
    ],
    "EXCLUDE_FROM_ANALYTICS": [
        "admin.logentry",
        "contenttypes.contenttype",
        "sessions.session",
        "auth.permission",
    ],
    "BREAKDOWN_LIMIT": 8,
    "MAX_BREAKDOWNS": 6,
    "CACHE_TIMEOUT": 60,
    "CACHE_ALIAS": "default",
    # Navigation
    "MODEL_ICONS": {},
    # {"hide": ["app" or "app.model", ...], "order": [...], "links": [{...}]}
    "SIDEBAR": {},
    # {"app.model": callable(request) or dotted path} -> count badge
    "MODEL_BADGES": {},
    # A language menu in the user menu when LANGUAGES has more than one
    # entry and django.conf.urls.i18n is installed.
    "LANGUAGE_SWITCHER": True,
    "COMMAND_PALETTE": True,
    "SEARCH_RESULTS_PER_MODEL": 5,
    "SEARCH_MIN_LENGTH": 2,
    # Prefetch admin pages on hover (Speculation Rules) for near-instant clicks.
    "PREFETCH": True,
    # Forms: open "add", "change", "delete" and raw-id lookups for related
    # objects in an in-page dialog instead of a popup window.
    "RELATED_MODALS": True,
    # Feedback and keyboard
    # Show Django's success and info messages as toasts; warnings and errors
    # stay in the page.
    "TOAST_MESSAGES": True,
    # Single-key shortcuts (/, ?, n, j, k, x, [, ], g h) and Ctrl/Cmd+S and
    # Ctrl/Cmd+Enter on forms. Each user can also turn single-key shortcuts
    # off from the "?" panel.
    "KEYBOARD_SHORTCUTS": True,
    # Styles for django-import-export, django-simple-history, django-reversion,
    # django-constance, django-modeltranslation and django-celery-beat, loaded
    # only when one of them is installed.
    "INTEGRATION_STYLES": True,
    # Change list
    "SHOW_INSIGHTS": True,
    "CSV_EXPORT_MAX_ROWS": None,
}

#: Apps whose admin pages pulse-integrations.css styles.
INTEGRATION_APPS = (
    "import_export",
    "simple_history",
    "reversion",
    "constance",
    "modeltranslation",
    "django_celery_beat",
)
BADGE_KINDS = ("danger", "warning", "success", "info", "neutral")
THEMES = ("indigo", "ocean", "emerald", "graphite")
RADII = ("sharp", "default", "round")
TEXT_SIZES = ("default", "large")
_HEX_COLOR = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def get(name: str) -> Any:
    """Return the configured value for ``name`` or its default."""
    if name not in DEFAULTS:
        raise KeyError(f"Unknown Pulse Admin setting: {name}")
    user = getattr(settings, "PULSE_ADMIN", None) or {}
    return user.get(name, DEFAULTS[name])


def is_hex_color(value: Any) -> bool:
    return isinstance(value, str) and bool(_HEX_COLOR.match(value))


def brand_color() -> str | None:
    """Return BRAND_COLOR if it is a safe hex colour, else ``None``."""
    value = get("BRAND_COLOR")
    return value if is_hex_color(value) else None


def on_color(hex_color: str) -> str:
    """Return black or white, whichever reads better on ``hex_color`` (WCAG)."""
    digits = hex_color.lstrip("#")
    if len(digits) == 3:
        digits = "".join(c * 2 for c in digits)
    channels = [int(digits[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    luminance = 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    # Contrast with white is 1.05 / (L + 0.05); with black, (L + 0.05) / 0.05.
    return "#fff" if 1.05 / (luminance + 0.05) >= (luminance + 0.05) / 0.05 else "#111113"


def theme() -> str:
    """Return the THEME setting if it names a preset, else the default."""
    value = get("THEME")
    return value if value in THEMES else DEFAULTS["THEME"]


def radius() -> str:
    value = get("RADIUS")
    return value if value in RADII else "default"


def text_size() -> str:
    value = get("TEXT_SIZE")
    return value if value in TEXT_SIZES else "default"


def resolve(value: Any) -> Any:
    """Import ``value`` if it is a dotted path string, else return it unchanged."""
    if isinstance(value, str) and "." in value and not value.startswith("."):
        return import_string(value)
    return value


def environment(request) -> tuple[str, str] | None:
    """Resolve the ENVIRONMENT setting into a ``(label, kind)`` pair."""
    value = get("ENVIRONMENT")
    if not value:
        return None
    if isinstance(value, str) and ("." in value and " " not in value):
        try:
            value = import_string(value)
        except ImportError:
            pass  # a plain label that happens to contain a dot, e.g. "v2.1"
    if callable(value):
        value = value(request)
        if not value:
            return None
    if isinstance(value, str):
        return value, "warning"
    label, kind = value
    if kind not in BADGE_KINDS:
        kind = "neutral"
    return str(label), kind


def ranges() -> list[int]:
    values = []
    for item in get("DASHBOARD_RANGES"):
        try:
            number = int(item)
        except (TypeError, ValueError):
            continue
        if number > 0 and number not in values:
            values.append(number)
    return values or [30]


def default_range() -> int:
    options = ranges()
    value = get("DEFAULT_RANGE")
    return value if value in options else options[min(1, len(options) - 1)]


def selected_range(request) -> int:
    """Read ``?range=`` from the request, falling back to the default."""
    try:
        value = int(request.GET.get("range", ""))
    except (TypeError, ValueError):
        return default_range()
    return value if value in ranges() else default_range()


def model_key(model) -> str:
    return f"{model._meta.app_label}.{model._meta.model_name}"


def is_excluded(model) -> bool:
    excluded = {item.lower() for item in get("EXCLUDE_FROM_ANALYTICS")}
    return model_key(model) in excluded or model._meta.app_label in excluded


def integration_styles() -> bool:
    """Whether to load pulse-integrations.css."""
    from django.apps import apps

    if not get("INTEGRATION_STYLES"):
        return False
    return any(apps.is_installed(name) for name in INTEGRATION_APPS)
