"""Dashboard composition: a :class:`Dashboard` per request and pluggable widgets.

Every number on the dashboard is computed from ``ModelAdmin.get_queryset(request)``
so row-level restrictions in your admins also apply to analytics, and models
appear only when the user has view or change permission on them.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from django.conf import settings
from django.template.loader import render_to_string
from django.urls import NoReverseMatch, reverse
from django.utils.html import format_html
from django.utils.text import capfirst, slugify
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from . import analytics, charts, conf, icons

logger = logging.getLogger("pulse_admin")

WIDTHS = {"third": 2, "half": 3, "two-thirds": 4, "full": 6}
RANK_CANDIDATES = 25


@dataclass
class ModelEntry:
    """A registered model the current user may see."""

    model: Any
    admin: Any
    key: str
    name: str
    singular: str
    url: str | None
    add_url: str | None
    insights_url: str | None
    icon: str

    @property
    def date_field(self) -> str | None:
        return getattr(self.admin, "pulse_date_field", None) or analytics.get_date_field(self.model)


class Dashboard:
    """Everything the dashboard needs for one request; caches per-model stats."""

    def __init__(self, site, request, days: int | None = None):
        self.site = site
        self.request = request
        self.days = days or conf.selected_range(request)
        self.period = analytics.get_period(self.days)
        self._stats: dict[str, dict] = {}
        self._totals: dict[str, int] = {}

    # -- models ------------------------------------------------------------

    @cached_property
    def models(self) -> list[ModelEntry]:
        entries = []
        for model, model_admin in self.site._registry.items():
            if not model_admin.has_view_or_change_permission(self.request):
                continue
            opts = model._meta
            info = (self.site.name, opts.app_label, opts.model_name)
            entries.append(
                ModelEntry(
                    model=model,
                    admin=model_admin,
                    key=conf.model_key(model),
                    name=capfirst(opts.verbose_name_plural),
                    singular=capfirst(opts.verbose_name),
                    url=_reverse("%s:%s_%s_changelist" % info),
                    add_url=(
                        _reverse("%s:%s_%s_add" % info)
                        if model_admin.has_add_permission(self.request)
                        else None
                    ),
                    insights_url=_reverse(
                        "%s:pulse_insights" % self.site.name,
                        kwargs={"app_label": opts.app_label, "model_name": opts.model_name},
                    ),
                    icon=icons.name_for_model(opts.app_label, opts.model_name),
                )
            )
        entries.sort(
            key=lambda e: (str(e.model._meta.app_config.verbose_name).lower(), str(e.name))
        )
        return entries

    @cached_property
    def analytic_models(self) -> list[ModelEntry]:
        return [e for e in self.models if not conf.is_excluded(e.model)]

    @cached_property
    def ranked_models(self) -> list[ModelEntry]:
        """The models ranked for automatic KPIs and "Records by model": a proxy
        whose concrete model is listed too holds the same rows, so ranking it
        would show one table twice."""
        listed = {e.model for e in self.analytic_models}
        return [
            e
            for e in self.analytic_models
            if not (e.model._meta.proxy and e.model._meta.concrete_model in listed)
        ]

    def entry(self, key: str) -> ModelEntry | None:
        key = key.lower()
        return next((e for e in self.models if e.key == key), None)

    def queryset(self, entry: ModelEntry):
        return entry.admin.get_queryset(self.request)

    def stats(self, entry: ModelEntry) -> dict:
        if entry.key not in self._stats:
            self._stats[entry.key] = analytics.model_stats(
                entry.model,
                self.period,
                queryset=self.queryset(entry),
                date_field=entry.date_field,
            )
        return self._stats[entry.key]

    def totals(self, entries: list[ModelEntry]) -> list[tuple[ModelEntry, int]]:
        """Row counts per model, computed once per request (and cached across them)."""

        def compute(entry):
            if entry.key not in self._totals:
                queryset = self.queryset(entry)
                key = analytics._query_key("total", queryset)
                self._totals[entry.key] = analytics._cached(key, queryset.count)
            return self._totals[entry.key]

        return [(entry, compute(entry)) for entry in entries]

    @cached_property
    def kpi_models(self) -> list[ModelEntry]:
        limit = conf.get("MAX_KPIS")
        configured = conf.get("KPI_MODELS")
        if configured:
            chosen = [self.entry(key) for key in configured]
            return [e for e in chosen if e is not None][:limit]
        candidates = self.ranked_models[:RANK_CANDIDATES]
        ranked = sorted(
            self.totals(candidates),
            key=lambda pair: (pair[0].date_field is None, -pair[1]),
        )
        return [entry for entry, _total in ranked[:limit]]

    # -- widgets -----------------------------------------------------------

    def get_widgets(self) -> list[Widget]:
        configured = None
        if hasattr(self.site, "get_dashboard_widgets"):
            configured = self.site.get_dashboard_widgets(self.request)
        if configured is None:
            configured = conf.get("DASHBOARD_WIDGETS")
        if configured is None:
            configured = DEFAULT_WIDGETS
        return [build_widget(item) for item in configured]

    def render_widgets(self) -> list[dict]:
        rendered = []
        for widget in self.get_widgets():
            try:
                if not widget.is_visible(self):
                    continue
                html = widget.render(self)
            except Exception:
                if settings.DEBUG:
                    raise
                logger.exception("Pulse Admin widget %r failed to render", widget)
                html = render_to_string(
                    "pulse_admin/widgets/error.html",
                    {"widget": widget},
                    request=self.request,
                )
            rendered.append({"widget": widget, "html": html, "span": widget.span})
        # Stable ids, so each user's layout (kept in the browser) survives
        # reloads: the class name and title, numbered when repeated.
        seen: dict[str, int] = {}
        for item in rendered:
            base = slugify(f"{type(item['widget']).__name__} {item['widget'].title}")
            seen[base] = seen.get(base, 0) + 1
            item["id"] = base if seen[base] == 1 else f"{base}-{seen[base]}"
        return rendered


def _reverse(name: str, **kwargs) -> str | None:
    try:
        return reverse(name, **kwargs)
    except NoReverseMatch:
        return None


def build_widget(item) -> Widget:
    """Turn a setting entry into a widget instance.

    Accepts an instance, a class, a dotted path, or a ``(class_or_path, options)``
    pair where ``options`` are passed to the constructor.
    """
    options = {}
    if isinstance(item, (tuple, list)):
        item, options = item
    item = conf.resolve(item)
    if isinstance(item, Widget):
        return item
    if isinstance(item, type) and issubclass(item, Widget):
        return item(**options)
    raise TypeError(f"Not a Pulse Admin widget: {item!r}")


# ---------------------------------------------------------------------------
# Widgets
# ---------------------------------------------------------------------------


class Widget:
    """Base class for dashboard cards.

    Subclass and override :meth:`get_context_data` (and optionally
    ``template_name``) to build your own. Any class attribute can be overridden
    per instance: ``MyWidget(title="Revenue", width="full")``.
    """

    title: Any = ""
    subtitle: Any = ""
    icon: str = "chart"
    width: str = "half"
    template_name: str = "pulse_admin/widgets/card.html"
    #: Shown only to superusers when True.
    superuser_only: bool = False

    def __init__(self, **options):
        for name, value in options.items():
            if name.startswith("_") or not hasattr(type(self), name):
                raise TypeError(f"{type(self).__name__} got an unexpected option {name!r}")
            setattr(self, name, value)
        if self.width not in WIDTHS:
            raise ValueError(f"width must be one of {', '.join(WIDTHS)}; got {self.width!r}")

    def __repr__(self):
        return f"<{type(self).__name__} {str(self.title)!r}>"

    @property
    def span(self) -> int:
        return WIDTHS[self.width]

    def is_visible(self, dashboard: Dashboard) -> bool:
        return not self.superuser_only or dashboard.request.user.is_superuser

    def get_context_data(self, dashboard: Dashboard) -> dict:
        return {}

    def get_title(self, dashboard: Dashboard):
        return self.title

    def render(self, dashboard: Dashboard) -> str:
        context = {
            "widget": self,
            "title": self.get_title(dashboard),
            "subtitle": self.subtitle,
            "icon": self.icon,
            "dashboard": dashboard,
            "period": dashboard.period,
        }
        context.update(self.get_context_data(dashboard))
        return render_to_string(self.template_name, context, request=dashboard.request)


class KPIWidget(Widget):
    """Stat tiles: total records, new this period, change vs previous period."""

    title = gettext_lazy("Key metrics")
    width = "full"
    template_name = "pulse_admin/widgets/kpis.html"
    #: Optional explicit list of ``"app.model"`` keys; defaults to ``KPI_MODELS``.
    models: Any = None
    #: ``{"app.model": n}`` new records per 30 days; defaults to ``KPI_TARGETS``.
    targets: Any = None

    def get_context_data(self, dashboard):
        entries = dashboard.kpi_models
        if self.models:
            entries = [e for e in (dashboard.entry(k) for k in self.models) if e]
        tiles = []
        for entry in entries:
            stats = dashboard.stats(entry)
            tiles.append(
                {
                    "entry": entry,
                    "stats": stats,
                    "total": charts.compact(stats["total"]),
                    "current": (
                        charts.compact(stats["current"]) if stats["current"] is not None else None
                    ),
                    "delta": charts.delta_badge(stats["delta"]),
                    "sparkline": charts.sparkline(
                        stats["series"],
                        label=_("New %(name)s per %(unit)s")
                        % {"name": entry.name.lower(), "unit": dashboard.period.granularity},
                    ),
                    "icon": icons.svg(entry.icon, size=18),
                    "target": self.get_target(dashboard, entry, stats),
                }
            )
        return {"tiles": tiles}

    def get_target(self, dashboard, entry, stats) -> dict | None:
        """Progress towards the model's target, scaled to the period."""
        targets = self.targets if self.targets is not None else conf.get("KPI_TARGETS")
        try:
            per_month = float((targets or {}).get(entry.key) or 0)
        except (TypeError, ValueError):
            return None
        if per_month <= 0 or stats["current"] is None:
            return None
        goal = max(1, round(per_month * dashboard.period.days / 30))
        percent = round(stats["current"] / goal * 100)
        return {
            "goal": charts.compact(goal),
            "percent": percent,
            "met": percent >= 100,
            "bar": charts.progress_bar(percent),
        }


class TrendWidget(Widget):
    """Line chart of new records per day/week/month for the KPI models."""

    title = gettext_lazy("New records")
    icon = "chart"
    width = "two-thirds"
    template_name = "pulse_admin/widgets/chart.html"
    models: Any = None

    def get_context_data(self, dashboard):
        entries = dashboard.kpi_models
        if self.models:
            entries = [e for e in (dashboard.entry(k) for k in self.models) if e]
        series = []
        for slot, entry in enumerate(e for e in entries if e.date_field):
            series.append(
                {"name": entry.name, "values": dashboard.stats(entry)["series"], "slot": slot + 1}
            )
        if not series:
            chart = charts.empty_state(
                _("Add a creation date field to a model to see its trend here.")
            )
        else:
            chart = charts.line_chart(
                dashboard.period.labels, series[:4], title=str(self.title), area=True
            )
        return {"chart": chart, "subtitle": self.subtitle or _per(dashboard)}


class ActivityWidget(Widget):
    """Admin actions over time, stacked by additions, changes and deletions.

    Superusers see the whole team's activity; everyone else sees their own.
    """

    title = gettext_lazy("Admin activity")
    icon = "activity"
    width = "third"
    template_name = "pulse_admin/widgets/activity.html"

    def get_context_data(self, dashboard):
        user = None if dashboard.request.user.is_superuser else dashboard.request.user
        data = analytics.admin_activity(dashboard.period, user=user)
        series = [
            {"name": _("Added"), "values": data["additions"], "slot": 3},
            {"name": _("Changed"), "values": data["changes"], "slot": 1},
            {"name": _("Deleted"), "values": data["deletions"], "slot": 8},
        ]
        totals = data["totals"]
        mix = charts.segmented_bar(
            [
                {"label": _("Added"), "value": totals["additions"], "slot": 3},
                {"label": _("Changed"), "value": totals["changes"], "slot": 1},
                {"label": _("Deleted"), "value": totals["deletions"], "slot": 8},
            ]
        )
        total = sum(totals.values())
        return {
            "chart": charts.column_chart(
                dashboard.period.labels, series, title=str(self.title), height="sm"
            ),
            "mix": mix,
            "total": charts.compact(total),
            "has_data": bool(total),
            "scope": _("All staff") if user is None else _("Your actions"),
        }


class RecentActionsWidget(Widget):
    """The latest admin log entries with links back to the objects."""

    title = gettext_lazy("Recent actions")
    icon = "clock"
    width = "third"
    template_name = "pulse_admin/widgets/recent_actions.html"
    limit: int = 0

    def get_context_data(self, dashboard):
        from django.contrib.admin.models import LogEntry

        limit = self.limit or conf.get("RECENT_ACTIONS_LIMIT")
        everyone = dashboard.request.user.is_superuser
        queryset = LogEntry.objects.select_related("content_type", "user")
        if not everyone:
            queryset = queryset.filter(user=dashboard.request.user)
        entries = list(queryset.order_by("-action_time")[:limit])
        return {"entries": entries, "show_user": everyone}


class ModelSizesWidget(Widget):
    """Which tables hold the most records."""

    title = gettext_lazy("Records by model")
    icon = "bars"
    width = "third"
    template_name = "pulse_admin/widgets/bars.html"
    limit: int = 8

    def get_context_data(self, dashboard):
        pairs = dashboard.totals(dashboard.ranked_models[:RANK_CANDIDATES])
        pairs = sorted(pairs, key=lambda p: -p[1])[: self.limit]
        total = sum(count for _e, count in pairs)
        items = [
            {
                "label": entry.name,
                "value": count,
                "share": round(count / total * 100, 1) if total else 0,
            }
            for entry, count in pairs
        ]
        return {"bars": charts.bar_list(items)}


class TeamWidget(Widget):
    """The most active staff members this period (superusers only)."""

    title = gettext_lazy("Most active staff")
    icon = "users"
    width = "third"
    superuser_only = True
    template_name = "pulse_admin/widgets/bars.html"
    limit: int = 5

    def get_context_data(self, dashboard):
        items = analytics.top_editors(dashboard.period, limit=self.limit)
        return {"bars": charts.bar_list(items, slot=7), "subtitle": _per_period(dashboard)}


class AppsWidget(Widget):
    """Every app and model the user can access, with add and insights shortcuts."""

    title = gettext_lazy("Applications")
    icon = "grid"
    width = "full"
    template_name = "pulse_admin/widgets/apps.html"

    def get_context_data(self, dashboard):
        apps: dict[str, dict] = {}
        for entry in dashboard.models:
            config = entry.model._meta.app_config
            app = apps.setdefault(
                config.label,
                {
                    "label": config.label,
                    "name": config.verbose_name,
                    "url": _reverse(
                        "%s:app_list" % dashboard.site.name,
                        kwargs={"app_label": config.label},
                    ),
                    "icon": icons.svg(icons.name_for_model(config.label), size=16),
                    "models": [],
                },
            )
            app["models"].append({"entry": entry, "icon": icons.svg(entry.icon, size=16)})
        return {"apps": list(apps.values()), "show_insights": conf.get("SHOW_INSIGHTS")}


class MetricWidget(Widget):
    """A single headline number from your own code.

    ``value`` is a callable receiving the :class:`Dashboard` and returning a
    number, a ``(value, previous_value)`` tuple to show a delta, or a dict with
    ``value`` and optional ``previous`` and ``series`` (for a sparkline)::

        MetricWidget(title="Revenue (30d)", value=lambda d: Order.objects.revenue(d.period))
    """

    title = gettext_lazy("Metric")
    icon = "star"
    width = "third"
    template_name = "pulse_admin/widgets/metric.html"
    value: Any = None
    prefix: str = ""
    suffix: str = ""
    up_is_good: bool = True

    def get_context_data(self, dashboard):
        if not callable(self.value):
            raise TypeError("MetricWidget needs a callable 'value'.")
        result = self.value(dashboard)
        previous = series = None
        if isinstance(result, dict):
            previous, series = result.get("previous"), result.get("series")
            result = result.get("value")
        elif isinstance(result, (tuple, list)):
            result, previous = result
        delta = None
        if previous is not None:
            delta = charts.delta_badge(
                analytics.pct_change(result, previous), up_is_good=self.up_is_good
            )
        return {
            "value": charts.compact(result),
            "delta": delta,
            "prefix": self.prefix,
            "suffix": self.suffix,
            "sparkline": charts.sparkline(series or [], label=str(self.title)),
            "period_label": _("vs previous %(days)s days") % {"days": dashboard.days},
        }


class ChartWidget(Widget):
    """A chart fed by your own code.

    ``data`` is a callable receiving the :class:`Dashboard`. For ``kind="line"``
    or ``"column"`` return ``{"labels": [...], "series": [{"name", "values"}]}``;
    for ``kind="bars"`` return ``[{"label", "value"}]``.
    """

    title = gettext_lazy("Chart")
    width = "half"
    template_name = "pulse_admin/widgets/chart.html"
    kind: str = "line"
    data: Any = None

    def get_context_data(self, dashboard):
        if not callable(self.data):
            raise TypeError("ChartWidget needs a callable 'data'.")
        payload = self.data(dashboard)
        if self.kind == "bars":
            chart = charts.bar_list(payload)
        elif self.kind == "column":
            chart = charts.column_chart(payload["labels"], payload["series"], title=str(self.title))
        elif self.kind == "line":
            chart = charts.line_chart(payload["labels"], payload["series"], title=str(self.title))
        else:
            raise ValueError(f"Unknown chart kind {self.kind!r}")
        return {"chart": chart}


class HTMLWidget(Widget):
    """Free-form content: a callable returning safe HTML, or a template."""

    title = ""
    width = "half"
    template_name = "pulse_admin/widgets/html.html"
    content: Any = None

    def get_context_data(self, dashboard):
        content = self.content(dashboard) if callable(self.content) else self.content
        return {"content": content or ""}


def _per(dashboard) -> str:
    unit = {
        analytics.DAY: _("per day"),
        analytics.WEEK: _("per week"),
        analytics.MONTH: _("per month"),
    }[dashboard.period.granularity]
    return format_html("{} · {}", _per_period(dashboard), unit)


def _per_period(dashboard) -> str:
    return _("Last %(days)s days") % {"days": dashboard.days}


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


def _check(label, run) -> dict:
    """Run one health check; any error becomes a failed check, never a crash."""
    try:
        status, detail = run()
    except Exception as exc:
        logger.warning("Pulse Admin health check %r failed: %s", str(label), exc)
        status, detail = "error", f"{type(exc).__name__}: {exc}"[:160]
    return {"label": label, "status": status, "detail": detail}


def check_databases():
    from time import perf_counter

    from django.db import connections

    results = []
    for alias in connections:

        def run(alias=alias):
            started = perf_counter()
            with connections[alias].cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            elapsed = (perf_counter() - started) * 1000
            return ("ok" if elapsed < 250 else "warning"), _("%(ms)d ms") % {"ms": elapsed}

        results.append(_check(_("Database “%(alias)s”") % {"alias": alias}, run))
    return results


def check_cache():
    def run():
        cache = analytics._cache()
        cache.set("pulse:health:ping", "pong", 10)
        if cache.get("pulse:health:ping") != "pong":
            return "warning", _("Values are not kept (a dummy cache?)")
        return "ok", conf.get("CACHE_ALIAS")

    return [_check(_("Cache"), run)]


def check_migrations():
    from django.db import DEFAULT_DB_ALIAS, connections
    from django.db.migrations.executor import MigrationExecutor

    def run():
        executor = MigrationExecutor(connections[DEFAULT_DB_ALIAS])
        plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
        if plan:
            return "warning", _("%(count)d not applied") % {"count": len(plan)}
        return "ok", _("Up to date")

    return [_check(_("Migrations"), run)]


def check_debug():
    if settings.DEBUG:
        return [
            {"label": "DEBUG", "status": "warning", "detail": _("On: turn it off in production")}
        ]
    return [{"label": "DEBUG", "status": "ok", "detail": _("Off")}]


def check_celery(app, timeout: float = 1.0):
    def run():
        replies = conf.resolve(app).control.ping(timeout=timeout) or []
        if not replies:
            return "error", _("No workers answered")
        return "ok", _("%(count)d workers") % {"count": len(replies)}

    return [_check(_("Celery workers"), run)]


class HealthWidget(Widget):
    """Superusers only: is the database answering, does the cache keep
    values, are migrations applied, is DEBUG off, and (opt-in) are Celery
    workers up. Results are cached for ``CACHE_TIMEOUT``; a failing check
    shows as red instead of breaking the dashboard.

    Options: ``celery_app`` (a Celery app or its dotted path) adds a worker
    ping, ``celery_timeout`` (seconds) bounds it, and ``checks`` adds your own
    callables returning ``[{"label", "status": "ok"|"warning"|"error", "detail"}]``.
    """

    title = gettext_lazy("System health")
    icon = "shield"
    width = "third"
    template_name = "pulse_admin/widgets/health.html"
    superuser_only = True
    celery_app: Any = None
    celery_timeout: float = 1.0
    checks: Any = ()

    def get_checks(self) -> list:
        found = [check_databases, check_cache, check_migrations, check_debug]
        if self.celery_app:
            found.append(lambda: check_celery(self.celery_app, self.celery_timeout))
        for extra in self.checks:
            func = conf.resolve(extra)
            found.append(lambda func=func: [_check(getattr(func, "__name__", "check"), func)])
        return found

    def run_checks(self) -> list[dict]:
        results = []
        for check in self.get_checks():
            try:
                results.extend(check())
            except Exception as exc:  # a check that breaks its own contract
                logger.warning("Pulse Admin health check failed: %s", exc)
                results.append({"label": "?", "status": "error", "detail": type(exc).__name__})
        return results

    def get_context_data(self, dashboard):
        results = analytics._cached(f"pulse:health:{id(type(self))}", self.run_checks)
        worst = "ok"
        for item in results:
            if item["status"] == "error" or (item["status"] == "warning" and worst == "ok"):
                worst = item["status"]
        return {"checks": results, "worst": worst}


DEFAULT_WIDGETS = [
    KPIWidget,
    TrendWidget,
    ActivityWidget,
    RecentActionsWidget,
    ModelSizesWidget,
    TeamWidget,
    AppsWidget,
]

__all__ = [
    "Dashboard",
    "Widget",
    "KPIWidget",
    "TrendWidget",
    "ActivityWidget",
    "RecentActionsWidget",
    "ModelSizesWidget",
    "TeamWidget",
    "AppsWidget",
    "MetricWidget",
    "ChartWidget",
    "HTMLWidget",
    "HealthWidget",
    "DEFAULT_WIDGETS",
    "build_widget",
]
