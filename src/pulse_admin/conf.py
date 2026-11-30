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
    "LOGO": None,
    # A label (str), a (label, kind) tuple, or a dotted path / callable taking
    # the request and returning either. kind is one of BADGE_KINDS.
    "ENVIRONMENT": None,
    # Dashboard
    "DASHBOARD_WIDGETS": None,
    "DASHBOARD_RANGES": [7, 30, 90, 365],
    "DEFAULT_RANGE": 30,
    "KPI_MODELS": None,
    "MAX_KPIS": 4,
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
    "COMMAND_PALETTE": True,
    "SEARCH_RESULTS_PER_MODEL": 5,
    "SEARCH_MIN_LENGTH": 2,
    # Change list
    "SHOW_INSIGHTS": True,
    "CSV_EXPORT_MAX_ROWS": None,
}

BADGE_KINDS = ("danger", "warning", "success", "info", "neutral")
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
