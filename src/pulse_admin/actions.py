"""Admin actions shipped with Pulse Admin."""

from __future__ import annotations

import csv
import datetime as dt

from django.contrib import admin
from django.contrib.admin.utils import label_for_field, lookup_field
from django.core.exceptions import ObjectDoesNotExist
from django.db import models
from django.http import StreamingHttpResponse
from django.utils.encoding import force_str
from django.utils.text import capfirst, slugify
from django.utils.translation import gettext_lazy as _

from . import conf

# Characters that make spreadsheet apps evaluate a cell as a formula.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


class _Echo:
    def write(self, value):
        return value


def safe_cell(value) -> str:
    """Render ``value`` for CSV and neutralise spreadsheet formula injection."""
    if value is None:
        return ""
    if isinstance(value, models.Model):
        value = str(value)
    elif isinstance(value, bool):
        value = "true" if value else "false"
    elif isinstance(value, (dt.datetime, dt.date, dt.time)):
        value = value.isoformat()
    text = force_str(value)
    if text.startswith(FORMULA_PREFIXES) and not _is_number(text):
        text = "'" + text
    return text


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def export_fields(modeladmin, request) -> list[str]:
    fields = getattr(modeladmin, "pulse_export_fields", None)
    if fields:
        return list(fields)
    names = [name for name in modeladmin.get_list_display(request) if name != "action_checkbox"]
    return names or ["__str__"]


@admin.action(description=_("Export selected to CSV"), permissions=["view"])
def export_as_csv(modeladmin, request, queryset):
    """Stream the selected rows as CSV using the change list's columns.

    Columns come from ``pulse_export_fields`` on the ModelAdmin when set,
    otherwise from ``list_display``. Values that a spreadsheet would treat as
    formulas are prefixed with a quote.
    """
    opts = modeladmin.model._meta
    fields = export_fields(modeladmin, request)
    limit = conf.get("CSV_EXPORT_MAX_ROWS")
    if limit:
        queryset = queryset[:limit]

    headers = [
        capfirst(force_str(label_for_field(name, modeladmin.model, modeladmin))) for name in fields
    ]

    def rows():
        writer = csv.writer(_Echo())
        yield "﻿" + writer.writerow(headers)
        for obj in queryset.iterator(chunk_size=2000):
            row = []
            for name in fields:
                try:
                    model_field, _attr, value = lookup_field(name, obj, modeladmin)
                except (AttributeError, ObjectDoesNotExist):
                    value = None
                else:
                    if model_field is not None and getattr(model_field, "flatchoices", None):
                        value = dict(model_field.flatchoices).get(value, value)
                row.append(safe_cell(value))
            yield writer.writerow(row)

    filename = "%s-%s.csv" % (
        slugify(str(opts.verbose_name_plural)) or opts.model_name,
        dt.date.today().isoformat(),
    )
    response = StreamingHttpResponse(rows(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
