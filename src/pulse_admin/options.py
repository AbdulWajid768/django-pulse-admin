"""ModelAdmin helpers: KPI strip on the change list, rows per page, drag
and drop row ordering and analytics hints."""

from __future__ import annotations

from django.contrib import admin
from django.contrib.admin.views.main import ORDER_VAR, ChangeList
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpResponseBadRequest, HttpResponseNotAllowed, JsonResponse
from django.middleware.csrf import get_token
from django.urls import path, reverse
from django.utils import translation
from django.utils.text import capfirst
from django.utils.translation import gettext as _

from . import analytics, charts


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
    """

    change_list_template = "pulse_admin/change_list.html"
    pulse_date_field: str | None = None
    pulse_export_fields: list[str] | None = None
    pulse_show_kpis: bool = True
    pulse_kpi_days: int = 30
    pulse_per_page_choices: tuple[int, ...] | None = (25, 50, 100, 200)
    pulse_sortable: str | None = None

    def get_urls(self):
        info = self.opts.app_label, self.opts.model_name
        # Before Django's own URLs: their "<path:object_id>/" would match.
        return [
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

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        context = getattr(response, "context_data", None)
        if context and "cl" in context:
            cl = context["cl"]
            if self.pulse_show_kpis:
                context["pulse_kpis"] = self.get_pulse_kpis(request, cl)
            context["pulse_sortable"] = self.get_pulse_sortable(request, cl)
        return response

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
