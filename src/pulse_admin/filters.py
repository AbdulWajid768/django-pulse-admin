"""Range filters for ``list_filter``.

Use them with any ``ModelAdmin``::

    from pulse_admin.filters import DateRangeFilter, NumericRangeFilter

    class OrderAdmin(admin.ModelAdmin):
        list_filter = [("created_at", DateRangeFilter), ("total", NumericRangeFilter)]

The URL parameters are ordinary lookups (``created_at__date__gte``,
``total__lte``), so links, bookmarks and the "clear all filters" link work as
for Django's own filters, and a bad value shows Django's usual error.
"""

from __future__ import annotations

from django.contrib import admin
from django.db import models
from django.http import QueryDict
from django.utils.translation import gettext_lazy as _


class RangeFilter(admin.FieldListFilter):
    """A "from" and "to" input pair. Either end may be left empty."""

    template = "pulse_admin/filters/range.html"
    input_type = "text"
    lookup = ""  # inserted between the field path and gte/lte, e.g. "date__"

    def __init__(self, field, request, params, model, model_admin, field_path):
        self.lookup_gte = f"{field_path}__{self.lookup}gte"
        self.lookup_lte = f"{field_path}__{self.lookup}lte"
        super().__init__(field, request, params, model, model_admin, field_path)
        # An empty input still arrives as "name=": ignore it.
        self.used_parameters = {
            name: [value for value in values if value]
            for name, values in self.used_parameters.items()
            if any(values)
        }

    def expected_parameters(self):
        return [self.lookup_gte, self.lookup_lte]

    def value(self, name):
        values = self.used_parameters.get(name)
        return values[-1] if values else ""

    def choices(self, changelist):
        low, high = self.value(self.lookup_gte), self.value(self.lookup_lte)
        query = changelist.get_query_string(remove=self.expected_parameters())
        if low and high:
            display = f"{low} – {high}"
        elif low:
            display = _("from %(value)s") % {"value": low}
        else:
            display = _("to %(value)s") % {"value": high}
        yield {
            "selected": bool(low or high),
            "display": display,
            "query_string": query,
            "keep": [
                (name, value)
                for name, values in QueryDict(query.lstrip("?")).lists()
                for value in values
            ],
            "input_type": self.input_type,
            "gte_name": self.lookup_gte,
            "lte_name": self.lookup_lte,
            "gte": low,
            "lte": high,
        }


class DateRangeFilter(RangeFilter):
    """Filter a ``DateField`` or ``DateTimeField`` between two dates. Both
    ends are included; for a ``DateTimeField`` whole days are compared in the
    current time zone."""

    input_type = "date"

    def __init__(self, field, request, params, model, model_admin, field_path):
        if isinstance(field, models.DateTimeField):
            self.lookup = "date__"
        super().__init__(field, request, params, model, model_admin, field_path)


class NumericRangeFilter(RangeFilter):
    """Filter a number field between a minimum and a maximum, both included."""

    input_type = "number"
