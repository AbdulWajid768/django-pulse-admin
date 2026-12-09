"""``PulseAdminSite``: a drop-in ``AdminSite`` with a dashboard, global search,
per-model insights and CSV export."""

from __future__ import annotations

import functools

from django.contrib import admin
from django.contrib.admin.options import IS_POPUP_VAR
from django.contrib.admin.utils import quote
from django.core.paginator import Paginator
from django.db import connections
from django.db.models import CharField, F, Q, TextField, UUIDField, Value
from django.db.models.functions import Cast, Replace
from django.db.models.lookups import In
from django.http import Http404, JsonResponse
from django.template.response import TemplateResponse
from django.urls import NoReverseMatch, path, reverse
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
    history_template = "pulse_admin/history.html"
    #: Entries per page on the site-wide history.
    history_per_page = 50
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
            path(
                "pulse-admin/history/",
                self.admin_view(self.history_view),
                name="pulse_history",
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
        for model_field in analytics.admin_breakdown_fields(model_admin, request):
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

    def _visible_history(self, request, types, using) -> Q:
        """Entries a user who is not a superuser may read: their own, and
        others' on objects that ``get_queryset()`` still shows them, as on
        Django's per-object history. Others' deletions are left out, since
        the object can no longer be checked."""
        visible = Q(user=request.user)
        for model, content_type in types.items():
            rows = self._registry[model].get_queryset(request)
            if rows.db != using:
                continue  # another database: a subquery can't reach it
            # Compare as text: LogEntry.object_id holds str(pk). A UUID kept
            # as 32 hex digits (no native type) is compared without dashes.
            # The subquery doesn't refer to the log row, so the database runs
            # it once rather than once per entry.
            object_id = F("object_id")
            pk = model._meta.pk
            if isinstance(pk, UUIDField) and not connections[using].features.has_native_uuid_field:
                object_id = Replace(object_id, Value("-"), Value(""), output_field=TextField())
            pks = rows.annotate(_pulse_pk=Cast("pk", CharField())).values("_pulse_pk")
            visible |= Q(content_type_id=content_type.pk) & Q(In(object_id, pks))
        return visible

    def history_view(self, request):
        """Every admin change, newest first, on the models the user may view.
        Filter with ``?model=app.model``, ``?user=<pk>`` and
        ``?action=added|changed|deleted``."""
        from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
        from django.contrib.auth import get_user_model
        from django.contrib.contenttypes.models import ContentType

        visible = [
            model
            for model, model_admin in self._registry.items()
            if model_admin.has_view_or_change_permission(request)
        ]
        types = ContentType.objects.get_for_models(*visible, for_concrete_models=False)
        by_type = {ct.pk: model for model, ct in types.items()}
        models = sorted(
            (
                {
                    "value": conf.model_key(model),
                    "label": capfirst(str(model._meta.verbose_name_plural)),
                    "type": ct.pk,
                }
                for model, ct in types.items()
            ),
            key=lambda item: item["label"],
        )
        queryset = LogEntry.objects.filter(content_type_id__in=list(by_type)).select_related(
            "user", "content_type"
        )
        if not request.user.is_superuser:
            queryset = queryset.filter(self._visible_history(request, types, queryset.db))
        actions = {"added": ADDITION, "changed": CHANGE, "deleted": DELETION}
        chosen = {
            "model": request.GET.get("model", ""),
            "user": request.GET.get("user", ""),
            "action": request.GET.get("action", ""),
        }
        model_type = next((m["type"] for m in models if m["value"] == chosen["model"]), None)
        if model_type is not None:
            queryset = queryset.filter(content_type_id=model_type)
        else:
            chosen["model"] = ""
        if chosen["action"] in actions:
            queryset = queryset.filter(action_flag=actions[chosen["action"]])
        else:
            chosen["action"] = ""
        users = get_user_model()._default_manager.filter(
            pk__in=queryset.values("user_id").distinct()
        )
        user_options = {
            str(user.pk): user for user in users.order_by(get_user_model().USERNAME_FIELD)
        }
        # Match the raw value against the listed keys, not .isdigit(): user
        # models with UUID or string primary keys are filtered just the same.
        if chosen["user"] in user_options:
            queryset = queryset.filter(user_id=user_options[chosen["user"]].pk)
        else:
            chosen["user"] = ""

        page = Paginator(queryset.order_by("-action_time", "-pk"), self.history_per_page).get_page(
            request.GET.get("p")
        )
        entries = []
        for entry in page.object_list:
            url = None
            model = by_type[entry.content_type_id]
            if not entry.is_deletion():
                try:
                    url = reverse(
                        f"{self.name}:{model._meta.app_label}_{model._meta.model_name}_change",
                        args=[quote(entry.object_id)],
                    )
                except NoReverseMatch:
                    url = None
            entries.append({"entry": entry, "url": url, "model": model._meta.verbose_name})

        def page_url(number):
            params = request.GET.copy()
            params["p"] = number
            return "?" + params.urlencode()

        context = {
            **self.each_context(request),
            "title": _("History"),
            "subtitle": None,
            "entries": entries,
            "page": page,
            "prev_url": page_url(page.previous_page_number()) if page.has_previous() else None,
            "next_url": page_url(page.next_page_number()) if page.has_next() else None,
            "models": models,
            "users": [
                {"value": value, "label": user.get_full_name() or user.get_username()}
                for value, user in user_options.items()
            ],
            "chosen": chosen,
            "filtered": any(chosen.values()),
            "icon": icons.svg("clock", size=22),
        }
        request.current_app = self.name
        return TemplateResponse(request, self.history_template, context)
