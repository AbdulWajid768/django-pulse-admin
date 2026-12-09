"""Global search behind the command palette.

Searches every registered model the user can view, using each ModelAdmin's own
``search_fields`` and ``get_search_results`` so results match what the change
list would show, including any row-level restrictions in ``get_queryset``.
"""

from __future__ import annotations

import logging

from django.contrib.admin.utils import quote
from django.core.exceptions import FieldError, ValidationError
from django.urls import NoReverseMatch, reverse
from django.utils.http import urlencode
from django.utils.text import capfirst

from . import conf, icons

logger = logging.getLogger("pulse_admin")

MAX_TOTAL_RESULTS = 50


def _url(site, opts, view, *args):
    try:
        return reverse(f"{site.name}:{opts.app_label}_{opts.model_name}_{view}", args=args)
    except NoReverseMatch:
        return None


def global_search(site, request, query: str) -> dict:
    query = (query or "").strip()
    result = {"query": query, "models": [], "groups": []}
    if len(query) < conf.get("SEARCH_MIN_LENGTH"):
        return result

    needle = query.lower()
    per_model = conf.get("SEARCH_RESULTS_PER_MODEL")
    remaining = MAX_TOTAL_RESULTS
    registry = sorted(
        site._registry.items(),
        key=lambda pair: (pair[0]._meta.app_label, pair[0]._meta.model_name),
    )
    for model, model_admin in registry:
        if not model_admin.has_view_or_change_permission(request):
            continue
        opts = model._meta
        name = str(capfirst(opts.verbose_name_plural))
        changelist = _url(site, opts, "changelist")
        icon = icons.name_for_model(opts.app_label, opts.model_name)
        haystack = " ".join(
            [name, str(opts.verbose_name), opts.app_label, str(opts.app_config.verbose_name)]
        ).lower()
        if needle in haystack:
            result["models"].append(
                {
                    "title": name,
                    "subtitle": str(opts.app_config.verbose_name),
                    "url": changelist,
                    "icon": icon,
                }
            )

        if remaining <= 0 or not model_admin.get_search_fields(request):
            continue
        try:
            queryset = model_admin.get_queryset(request)
            queryset, may_have_duplicates = model_admin.get_search_results(request, queryset, query)
            if may_have_duplicates:
                queryset = queryset.distinct()
            if not queryset.ordered:
                queryset = queryset.order_by("-pk")
            objects = list(queryset[: min(per_model, remaining)])
        except (FieldError, ValidationError, ValueError, TypeError):
            logger.warning("Pulse Admin search skipped %s", conf.model_key(model), exc_info=True)
            continue
        if not objects:
            continue
        remaining -= len(objects)
        items = []
        for obj in objects:
            items.append({"title": str(obj), "url": _url(site, opts, "change", quote(obj.pk))})
        result["groups"].append(
            {
                "title": name,
                "icon": icon,
                "url": f"{changelist}?{urlencode({'q': query})}" if changelist else None,
                "items": items,
            }
        )
    return result
