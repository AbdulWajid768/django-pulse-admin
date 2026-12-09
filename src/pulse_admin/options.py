"""ModelAdmin helpers: KPI strip on the change list, rows per page, drag
and drop row ordering and analytics hints."""

from __future__ import annotations

from django.contrib import admin
from django.contrib.admin.options import IncorrectLookupParameters
from django.contrib.admin.views.main import ERROR_FLAG, ORDER_VAR, ChangeList
from django.core.exceptions import FieldDoesNotExist, PermissionDenied, ValidationError
from django.db import transaction
from django.http import (
    HttpResponseBadRequest,
    HttpResponseNotAllowed,
    HttpResponseRedirect,
    JsonResponse,
)
from django.middleware.csrf import get_token
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import translation
from django.utils.text import capfirst
from django.utils.translation import gettext as _

from . import analytics, charts, conf, icons

#: Query parameters the chart page reads itself; the rest are the list's filters.
CHART_PARAMS = ("by", "range")


class PulseChangeList(ChangeList):
    """A ``ChangeList`` that shows as many rows per page as the user chose
    (a cookie set by the paginator's "Rows" menu)."""

    def get_results(self, request):
        per_page = self.model_admin.get_pulse_per_page(request)
        if per_page:
            self.list_per_page = per_page
        super().get_results(request)


_changelists: dict[type, type] = {ChangeList: PulseChangeList}


def pulse_changelist(base: type) -> type:
    """``base`` with Pulse's rows-per-page support mixed in (cached)."""
    if issubclass(base, PulseChangeList):
        return base
    if base not in _changelists:
        _changelists[base] = type(f"Pulse{base.__name__}", (PulseChangeList, base), {})
    return _changelists[base]


class PulseModelAdminMixin:
    """Mix into any ``ModelAdmin`` (``UserAdmin`` included) for Pulse features.

    * a KPI strip above the change list (total, filtered, new in period, trend)
    * ``pulse_date_field`` – the field that records creation time, when it can't
      be detected automatically
    * ``pulse_export_fields`` – columns for the CSV export action (defaults to
      ``list_display``)
    * ``pulse_per_page_choices`` – the paginator's "Rows" menu; ``None`` hides it
    * ``pulse_sortable`` – a number field holding each row's position: rows
      can then be dragged into order on the change list
    * ``pulse_chart`` – a "Chart" button that charts the rows matching the
      list's current filters and search (``False`` hides it)
    * ``pulse_chart_fields`` – the fields the chart may group by (defaults to
      choice, boolean and foreign key fields)
    """

    change_list_template = "pulse_admin/change_list.html"
    pulse_date_field: str | None = None
    pulse_export_fields: list[str] | None = None
    pulse_show_kpis: bool = True
    pulse_kpi_days: int = 30
    pulse_per_page_choices: tuple[int, ...] | None = (25, 50, 100, 200)
    pulse_sortable: str | None = None
    pulse_chart: bool = True
    pulse_chart_fields: list[str] | None = None
    pulse_chart_template = "pulse_admin/chart.html"

    def get_urls(self):
        info = self.opts.app_label, self.opts.model_name
        # Before Django's own URLs: their "<path:object_id>/" would match.
        return [
            path(
                "pulse-chart/",
                self.admin_site.admin_view(self.pulse_chart_view),
                name="%s_%s_pulse_chart" % info,
            ),
            path(
                "pulse-reorder/",
                self.admin_site.admin_view(self.pulse_reorder_view),
                name="%s_%s_pulse_reorder" % info,
            ),
            *super().get_urls(),
        ]

    def get_changelist(self, request, **kwargs):
        # Extend whatever ChangeList the admin would use, so a custom one
        # (from the project or another package) keeps working.
        return pulse_changelist(super().get_changelist(request, **kwargs))

    def get_pulse_change_list_base(self) -> str:
        """The template Pulse's change list builds on: the next
        ``change_list_template`` in the class hierarchy (from another admin
        add-on, django-reversion for example), else Django's own."""
        own = PulseModelAdminMixin.change_list_template
        mro = type(self).__mro__
        for klass in mro[mro.index(PulseModelAdminMixin) + 1 :]:
            template = klass.__dict__.get("change_list_template")
            if template and template != own:
                return template
        return "admin/change_list.html"

    def changelist_view(self, request, extra_context=None):
        extra_context = {
            "pulse_change_list_base": self.get_pulse_change_list_base(),
            **(extra_context or {}),
        }
        response = super().changelist_view(request, extra_context)
        context = getattr(response, "context_data", None)
        if context and "cl" in context:
            cl = context["cl"]
            if self.pulse_show_kpis:
                context["pulse_kpis"] = self.get_pulse_kpis(request, cl)
            context["pulse_sortable"] = self.get_pulse_sortable(request, cl)
            context["pulse_chart_url"] = self.get_pulse_chart_url(request, cl)
        return response

    # Chart this -------------------------------------------------------------

    def get_pulse_date_field(self) -> str | None:
        return self.pulse_date_field or analytics.get_date_field(self.model)

    def get_pulse_chart_fields(self, request) -> list:
        """Model fields the chart may group by. Only the model's own fields,
        so a query string can never reach into related models."""
        if self.pulse_chart_fields is None:
            return analytics.admin_breakdown_fields(self, request, limit=100)
        found = []
        for name in self.pulse_chart_fields:
            try:
                found.append(self.opts.get_field(name))
            except FieldDoesNotExist:
                continue
        return [f for f in found if f.concrete and not f.many_to_many]

    def get_pulse_chart_url(self, request, cl) -> str | None:
        if not self.pulse_chart or cl.is_popup:
            return None
        if not (self.get_pulse_date_field() or self.get_pulse_chart_fields(request)):
            return None
        info = self.opts.app_label, self.opts.model_name
        url = reverse("%s:%s_%s_pulse_chart" % (self.admin_site.name, *info))
        query = cl.get_query_string({ORDER_VAR: None})
        return url if query == "?" else url + query

    def pulse_chart_view(self, request):
        """Chart the rows the change list shows for the same query string:
        new rows over time, or a count per value of one field (``?by=``)."""
        if not self.pulse_chart or not self.has_view_or_change_permission(request):
            raise PermissionDenied
        info = self.opts.app_label, self.opts.model_name
        list_url = reverse("%s:%s_%s_changelist" % (self.admin_site.name, *info))
        # The ChangeList would take the chart's own parameters for lookups.
        original = request.GET
        filters = original.copy()
        for name in CHART_PARAMS:
            filters.pop(name, None)
        request.GET = filters
        try:
            cl = self.get_changelist_instance(request)
        except IncorrectLookupParameters:
            return HttpResponseRedirect(f"{list_url}?{ERROR_FLAG}=1")
        finally:
            request.GET = original

        date_field = self.get_pulse_date_field()
        fields = {f.name: f for f in self.get_pulse_chart_fields(request)}
        by = original.get("by", "")
        if by not in fields:
            by = "" if date_field else next(iter(fields), None)
        if by is None:
            raise PermissionDenied  # nothing to chart

        base = filters.urlencode()
        choices = []
        if date_field:
            choices.append({"value": "", "label": _("Over time")})
        for name, model_field in fields.items():
            choices.append({"value": name, "label": capfirst(str(model_field.verbose_name))})
        for choice in choices:
            query = "&".join(
                part for part in (base, f"by={choice['value']}" if choice["value"] else "") if part
            )
            choice["url"] = "?" + query
            choice["active"] = choice["value"] == by

        name = capfirst(self.opts.verbose_name_plural)
        days = conf.selected_range(request)
        breakdown = None
        if by:
            breakdown = analytics.breakdown(
                cl.queryset, fields[by], limit=conf.get("BREAKDOWN_LIMIT") * 2
            )
            chart = charts.bar_list(breakdown["items"])
        else:
            period = analytics.get_period(days)
            values = analytics.time_series(cl.queryset, date_field, period)
            chart = charts.line_chart(
                period.labels,
                [{"name": str(name), "values": values}],
                title=_("New %(name)s") % {"name": self.opts.verbose_name_plural},
                height="lg",
            )
        context = {
            **self.admin_site.each_context(request),
            "title": _("Chart: %(name)s") % {"name": name},
            "subtitle": None,
            "opts": self.opts,
            "cl": cl,
            "chart": chart,
            "by": by,
            "by_label": capfirst(str(fields[by].verbose_name)) if by else "",
            "choices": choices,
            "breakdown": breakdown,
            "date_field": date_field,
            "matching": cl.result_count,
            "total": cl.full_result_count,
            "filtered": base != "",
            "list_url": list_url + (f"?{base}" if base else ""),
            "pulse_ranges": conf.ranges(),
            "pulse_range": days,
            "icon": icons.svg("chart", size=22),
        }
        request.current_app = self.admin_site.name
        return TemplateResponse(request, self.pulse_chart_template, context)

    # Rows per page ----------------------------------------------------------

    @property
    def pulse_per_page_cookie(self) -> str:
        return f"pulse_rows_{self.opts.app_label}_{self.opts.model_name}"

    def get_pulse_per_page_choices(self) -> list[int]:
        """The "Rows" menu: ``pulse_per_page_choices`` plus ``list_per_page``."""
        if not self.pulse_per_page_choices:
            return []
        return sorted(
            {int(n) for n in self.pulse_per_page_choices if int(n) > 0} | {self.list_per_page}
        )

    def get_pulse_per_page(self, request) -> int | None:
        """The user's choice from the cookie, if it is one of the choices."""
        try:
            value = int(request.COOKIES.get(self.pulse_per_page_cookie, ""))
        except ValueError:
            return None
        return value if value in self.get_pulse_per_page_choices() else None

    # Drag and drop ordering -------------------------------------------------

    def get_pulse_sortable(self, request, cl) -> dict | None:
        """What pulse.js needs to let rows be dragged, or ``None`` when they
        can't be: no ``pulse_sortable``, no change permission, a popup, or
        rows not ordered by that field (ascending) first."""
        field = self.pulse_sortable
        if not field or cl.is_popup or not self.has_change_permission(request):
            return None
        if ORDER_VAR in request.GET:
            return None
        ordering = cl.get_ordering(request, cl.root_queryset)
        if not ordering or ordering[0] != field:
            return None
        info = self.opts.app_label, self.opts.model_name
        return {
            "url": reverse("%s:%s_%s_pulse_reorder" % (self.admin_site.name, *info)),
            "ids": [str(obj.pk) for obj in cl.result_list],
            "csrf": get_token(request),
        }

    def pulse_reorder_view(self, request):
        """Save a new order for some rows. POST ``ids`` in their new order;
        the rows swap their existing positions among themselves, so rows on
        other pages keep theirs. Each change is logged."""
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        field = self.pulse_sortable
        if not field or not self.has_change_permission(request):
            raise PermissionDenied
        ids = request.POST.getlist("ids")
        if not ids or len(set(ids)) != len(ids):
            return HttpResponseBadRequest("ids must be distinct and not empty")
        with transaction.atomic():
            try:
                queryset = self.get_queryset(request).filter(pk__in=ids).select_for_update()
                rows = {str(obj.pk): obj for obj in queryset}
            except (ValueError, ValidationError):
                rows = {}
            if len(rows) != len(ids):
                return HttpResponseBadRequest("unknown ids")
            objects = [rows[pk] for pk in ids]
            if not all(self.has_change_permission(request, obj) for obj in objects):
                raise PermissionDenied
            slots = sorted(getattr(obj, field) or 0 for obj in objects)
            if len(set(slots)) != len(slots):  # ties: number them from the lowest
                slots = list(range(slots[0], slots[0] + len(slots)))
            # Logged like a change form save: the field's label, untranslated.
            with translation.override(None):
                label = capfirst(str(self.opts.get_field(field).verbose_name))
            changed = 0
            for obj, slot in zip(objects, slots, strict=True):
                if getattr(obj, field) != slot:
                    setattr(obj, field, slot)
                    obj.save(update_fields=[field])
                    self.log_change(request, obj, [{"changed": {"fields": [label]}}])
                    changed += 1
        return JsonResponse({"changed": changed})

    def get_pulse_kpis(self, request, cl) -> list[dict]:
        """Return the tiles shown above the change list.

        Override to add your own; each tile is a dict with ``label``, ``value``
        and optionally ``hint``, ``delta`` (safe HTML) and ``sparkline``.
        """
        tiles = []
        filtered = cl.result_count != cl.full_result_count
        if cl.show_full_result_count and cl.full_result_count is not None:
            tiles.append({"label": _("Total"), "value": charts.compact(cl.full_result_count)})
        if filtered or not cl.show_full_result_count:
            tiles.append({"label": _("Matching filters"), "value": charts.compact(cl.result_count)})
        date_field = self.pulse_date_field or analytics.get_date_field(self.model)
        if date_field:
            period = analytics.get_period(self.pulse_kpi_days)
            stats = analytics.model_stats(
                self.model, period, queryset=cl.queryset, date_field=date_field
            )
            tiles.append(
                {
                    "label": _("New in last %(days)s days") % {"days": period.days},
                    "value": charts.compact(stats["current"]),
                    "delta": charts.delta_badge(stats["delta"]),
                    "hint": _("vs previous %(days)s days") % {"days": period.days},
                    "sparkline": charts.sparkline(stats["series"], label=_("Trend")),
                }
            )
        return tiles


class PulseModelAdmin(PulseModelAdminMixin, admin.ModelAdmin):
    """``ModelAdmin`` with Pulse Admin features enabled."""
