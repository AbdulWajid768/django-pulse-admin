"""The sidebar: which apps and models it lists, in what order, extra links
and count badges. Configured with ``PULSE_ADMIN["SIDEBAR"]`` and
``PULSE_ADMIN["MODEL_BADGES"]``, or a ``pulse_badge(request)`` method on a
``ModelAdmin`` (``PulseAdminSite`` only); no subclassing needed."""

from __future__ import annotations

import logging
from typing import Any

from django.conf import settings
from django.contrib.admin.exceptions import NotRegistered
from django.urls import NoReverseMatch, reverse
from django.utils.text import slugify
from django.utils.translation import gettext as _

from . import analytics, conf

logger = logging.getLogger("pulse_admin")


def _keys(app: dict, model: dict | None = None) -> set[str]:
    label = app["app_label"].lower()
    if model is None:
        return {label}
    return {f"{label}.{str(model['object_name']).lower()}"}


def _position(order: list[str], key: str, fallback: int) -> tuple[int, int]:
    """Listed keys first, in the listed order; the rest keep their place."""
    return (order.index(key), 0) if key in order else (len(order), fallback)


def apps(available_apps, request=None, site=None) -> list[dict]:
    """``available_apps`` with SIDEBAR "hide" and "order" applied and a
    ``pulse_badge`` on each model that has one. Returns copies."""
    options = conf.get("SIDEBAR") or {}
    hidden = {str(item).lower() for item in options.get("hide", [])}
    order = [str(item).lower() for item in options.get("order", [])]
    result = []
    for app_index, app in enumerate(available_apps or []):
        if _keys(app) & hidden:
            continue
        models = []
        for model_index, model in enumerate(app.get("models", [])):
            key = next(iter(_keys(app, model)))
            if key in hidden:
                continue
            models.append(
                (
                    _position(order, key, model_index),
                    {**model, "pulse_badge": badge(model, request, site)},
                )
            )
        if not models:
            continue
        models.sort(key=lambda pair: pair[0])
        result.append(
            (
                _position(order, app["app_label"].lower(), app_index),
                {**app, "models": [m for _, m in models]},
            )
        )
    result.sort(key=lambda pair: pair[0])
    return [app for _, app in result]


def badge(model: dict, request, site) -> dict | None:
    """A model's count badge: ``{"value": ..., "kind": ...}`` or ``None``.

    Sources, first match wins: ``MODEL_BADGES["app.model"]`` (a callable or
    dotted path taking the request), then ``pulse_badge(request)`` on the
    model's ``ModelAdmin``. Either may return a number, a string, a
    ``(value, kind)`` pair or ``None``/0 for no badge.
    """
    model_class = model.get("model")
    if model_class is None or request is None:
        return None
    key = conf.model_key(model_class)
    source = conf.resolve((conf.get("MODEL_BADGES") or {}).get(key))
    if source is None and site is not None:
        try:
            source = getattr(site.get_model_admin(model_class), "pulse_badge", None)
        except NotRegistered:
            source = None
    if not callable(source):
        return None
    user = getattr(request, "user", None)
    cache_key = f"pulse:badge:{key}:{getattr(user, 'pk', None)}"
    try:
        # Cached per user for CACHE_TIMEOUT: badges show on every page.
        value = analytics._cached(cache_key, lambda: source(request))
    except Exception:
        if settings.DEBUG:
            raise
        logger.exception("Pulse Admin badge for %s failed", key)
        return None
    kind = "neutral"
    if isinstance(value, (tuple, list)):
        value, kind = value
        kind = kind if kind in conf.BADGE_KINDS else "neutral"
    if value in (None, "", 0):
        return None
    if isinstance(value, int) and value > 999:
        value = "999+"
    return {"value": value, "kind": kind}


def _url(target: str) -> str | None:
    if "/" in target or ":" not in target:
        return target
    try:
        return reverse(target)
    except NoReverseMatch:
        return None


def links(request) -> list[dict]:
    """SIDEBAR "links" grouped into sections, keeping only those the user
    may see. Each link is a dict: ``title``, ``url`` (a URL or URL name),
    optional ``icon``, ``group`` (section title, default "Links"),
    ``permission`` (a permission name, or a list: all are needed) and
    ``new_tab``."""
    options = conf.get("SIDEBAR") or {}
    user = getattr(request, "user", None)
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in options.get("links", []):
        needed = item.get("permission") or []
        if isinstance(needed, str):
            needed = [needed]
        if needed and not (user and user.has_perms(needed)):
            continue
        url = _url(str(item.get("url", "")))
        if not url:
            continue
        groups.setdefault(str(item.get("group") or _("Links")), []).append(
            {
                "title": item.get("title", url),
                "url": url,
                "icon": item.get("icon") or ("external" if "://" in url else "link"),
                "new_tab": bool(item.get("new_tab")),
            }
        )
    return [
        {"name": name, "slug": "links-" + (slugify(name) or "links"), "links": entries}
        for name, entries in groups.items()
    ]
