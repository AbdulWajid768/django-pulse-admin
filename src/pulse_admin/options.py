"""ModelAdmin helpers: KPI strip on the change list and analytics hints."""

from __future__ import annotations

from django.contrib import admin
from django.utils.translation import gettext as _

from . import analytics, charts


class PulseModelAdminMixin:
    """Mix into any ``ModelAdmin`` (``UserAdmin`` included) for Pulse features.

    * a KPI strip above the change list (total, filtered, new in period, trend)
    * ``pulse_date_field`` – the field that records creation time, when it can't
      be detected automatically
    * ``pulse_export_fields`` – columns for the CSV export action (defaults to
      ``list_display``)
    """

    change_list_template = "pulse_admin/change_list.html"
    pulse_date_field: str | None = None
    pulse_export_fields: list[str] | None = None
    pulse_show_kpis: bool = True
    pulse_kpi_days: int = 30

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        context = getattr(response, "context_data", None)
        if self.pulse_show_kpis and context and "cl" in context:
            context["pulse_kpis"] = self.get_pulse_kpis(request, context["cl"])
        return response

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
