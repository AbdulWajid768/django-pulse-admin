"""``PulseAdminSite``: a drop-in ``AdminSite`` with a dashboard, global search,
per-model insights and CSV export."""

from __future__ import annotations

import functools

from django.contrib import admin
from django.contrib.admin.options import IS_POPUP_VAR
from django.http import Http404, JsonResponse
from django.template.response import TemplateResponse
from django.urls import path
from django.utils.text import capfirst
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from . import analytics, charts, conf, icons
from .actions import export_as_csv
from .dashboard import Dashboard
from .search import global_search


class PulseAdminSite(admin.AdminSite):
    """An ``AdminSite`` whose index is an analytics dashboard.

    Subclass it and override :meth:`get_dashboard_widgets` to choose widgets per
    request, or configure them with the ``DASHBOARD_WIDGETS`` setting.
    """

    index_template = "pulse_admin/dashboard.html"
    insights_template = "pulse_admin/insights.html"
    #: Register the site-wide "Export selected to CSV" action.
    enable_csv_export = True

    def __init__(self, name="admin"):
        super().__init__(name)
        if self.enable_csv_export:
            self.add_action(export_as_csv)

    # Branding -----------------------------------------------------------
    # Settings win over class attributes so a project can rebrand without
    # subclassing; subclasses that set the attributes directly still work.

    @property
    def site_title(self):
        return conf.get("SITE_TITLE") or self.__dict__.get("site_title", admin.AdminSite.site_title)

    @site_title.setter
    def site_title(self, value):
        self.__dict__["site_title"] = value

    @property
    def site_header(self):
        return conf.get("SITE_HEADER") or self.__dict__.get(
            "site_header", admin.AdminSite.site_header
        )

    @site_header.setter
    def site_header(self, value):
        self.__dict__["site_header"] = value

    @property
    def index_title(self):
        return conf.get("INDEX_TITLE") or self.__dict__.get(
            "index_title", gettext_lazy("Dashboard")
        )

    @index_title.setter
    def index_title(self, value):
        self.__dict__["index_title"] = value

    # Views shared by every page -----------------------------------------

    def admin_view(self, view, cacheable=False):
        """Let popups (``?_popup=1``) be framed by the admin's own pages, so
        related objects open in an in-page dialog. Responses that already
        set ``X-Frame-Options`` keep theirs."""

        @functools.wraps(view)
        def framed(request, *args, **kwargs):
            response = view(request, *args, **kwargs)
            if (IS_POPUP_VAR in request.GET or IS_POPUP_VAR in request.POST) and conf.get(
                "RELATED_MODALS"
            ):
                response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
            return response

        return super().admin_view(framed, cacheable)

    def each_context(self, request):
        return {**super().each_context(request), "pulse_admin_site": self}

    # URLs -----------------------------------------------------------------

    def get_urls(self):
        urls = [
            path(
                "pulse-admin/search/",
                self.admin_view(self.search_view),
                name="pulse_search",
            ),
            path(
                "pulse-admin/insights/<str:app_label>/<str:model_name>/",
                self.admin_view(self.insights_view),
                name="pulse_insights",
            ),
        ]
        # Prepend so these win over the optional final catch-all view.
        return urls + super().get_urls()

    # Hooks ----------------------------------------------------------------

    def get_dashboard_widgets(self, request):
        """Return widget specs for ``request``, or ``None`` to use settings."""
        return None

    def get_dashboard(self, request) -> Dashboard:
        return Dashboard(self, request)

    # Views ----------------------------------------------------------------

    def index(self, request, extra_context=None):
        dashboard = self.get_dashboard(request)
        context = {
            "pulse_dashboard": dashboard,
            "pulse_widgets": dashboard.render_widgets(),
            "pulse_ranges": conf.ranges(),
            "pulse_range": dashboard.days,
            **(extra_context or {}),
        }
        return super().index(request, extra_context=context)

    def search_view(self, request):
        data = global_search(self, request, request.GET.get("q", ""))
        return JsonResponse(data)

    def insights_view(self, request, app_label, model_name):
        model = next(
            (
                m
                for m in self._registry
                if m._meta.app_label == app_label and m._meta.model_name == model_name
            ),
            None,
        )
        if model is None:
            raise Http404(_("This model is not registered in the admin."))
        model_admin = self._registry[model]
        if not model_admin.has_view_or_change_permission(request):
            raise Http404(_("This model is not registered in the admin."))

        dashboard = Dashboard(self, request)
        entry = dashboard.entry(conf.model_key(model))
        queryset = model_admin.get_queryset(request)
        stats = dashboard.stats(entry)
        period = dashboard.period
        opts = model._meta

        if stats["date_field"]:
            trend = charts.line_chart(
                period.labels,
                [{"name": entry.name, "values": stats["series"]}],
                title=_("New %(name)s") % {"name": opts.verbose_name_plural},
                height="lg",
            )
            per_bucket = round(sum(stats["series"]) / max(1, len(stats["series"])), 1)
        else:
            trend = None
            per_bucket = None

        breakdowns = []
        for model_field in analytics.breakdown_fields(model):
            data = analytics.breakdown(queryset, model_field)
            data["bars"] = charts.bar_list(data["items"], slot=len(breakdowns) % 3 + 1)
            breakdowns.append(data)

        context = {
            **self.each_context(request),
            "title": _("%(name)s insights") % {"name": capfirst(opts.verbose_name_plural)},
            "subtitle": None,
            "opts": opts,
            "app_label": app_label,
            "entry": entry,
            "stats": stats,
            "total": charts.compact(stats["total"]),
            "current": charts.compact(stats["current"]),
            "previous": charts.compact(stats["previous"]),
            "per_bucket": charts.compact(per_bucket),
            "delta": charts.delta_badge(stats["delta"]),
            "trend": trend,
            "breakdowns": breakdowns,
            "period": period,
            "pulse_ranges": conf.ranges(),
            "pulse_range": dashboard.days,
            "icon": icons.svg(entry.icon, size=22),
        }
        request.current_app = self.name
        return TemplateResponse(request, self.insights_template, context)
