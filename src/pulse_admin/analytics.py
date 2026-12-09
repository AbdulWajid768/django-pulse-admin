"""Database-agnostic analytics helpers used by the dashboard and insights pages.

Every query aggregates in the database (``COUNT`` grouped by a truncated date),
so cost stays proportional to the number of buckets, not the number of rows.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import logging
from dataclasses import dataclass, field

from django.contrib.admin.utils import flatten_fieldsets
from django.core.cache import caches
from django.core.exceptions import EmptyResultSet
from django.db import models
from django.db.models import Count
from django.db.models.functions import Trunc
from django.utils import timezone
from django.utils.translation import gettext as _

from . import conf

logger = logging.getLogger("pulse_admin")

DAY = "day"
WEEK = "week"
MONTH = "month"


@dataclass(frozen=True)
class Period:
    """A reporting window ``[start, end)`` plus the bucket size used to chart it."""

    days: int
    start: dt.datetime
    end: dt.datetime
    granularity: str
    buckets: tuple[dt.date, ...] = field(default=())

    @property
    def previous_start(self) -> dt.datetime:
        return self.start - (self.end - self.start)

    @property
    def labels(self) -> list[str]:
        return [format_bucket(bucket, self.granularity) for bucket in self.buckets]


def granularity_for(days: int) -> str:
    if days <= 31:
        return DAY
    if days <= 120:
        return WEEK
    return MONTH


def bucket_start(day: dt.date, granularity: str) -> dt.date:
    if granularity == WEEK:
        return day - dt.timedelta(days=day.weekday())
    if granularity == MONTH:
        return day.replace(day=1)
    return day


def _next_bucket(day: dt.date, granularity: str) -> dt.date:
    if granularity == DAY:
        return day + dt.timedelta(days=1)
    if granularity == WEEK:
        return day + dt.timedelta(days=7)
    year, month = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    return dt.date(year, month, 1)


def _local_now() -> dt.datetime:
    now = timezone.now()
    return timezone.localtime(now) if timezone.is_aware(now) else now


def _start_of_day(day: dt.date) -> dt.datetime:
    value = dt.datetime.combine(day, dt.time.min)
    if timezone.is_aware(timezone.now()):
        value = timezone.make_aware(value, timezone.get_current_timezone())
    return value


def get_period(days: int, now: dt.datetime | None = None) -> Period:
    """Return the period covering the last ``days`` days, today included."""
    days = max(1, int(days))
    now = now or _local_now()
    today = now.date()
    first_day = today - dt.timedelta(days=days - 1)
    granularity = granularity_for(days)
    buckets = []
    cursor = bucket_start(first_day, granularity)
    while cursor <= today:
        buckets.append(cursor)
        cursor = _next_bucket(cursor, granularity)
    end = _start_of_day(today + dt.timedelta(days=1))
    return Period(
        days=days,
        start=_start_of_day(first_day),
        end=end,
        granularity=granularity,
        buckets=tuple(buckets),
    )


def format_bucket(day: dt.date, granularity: str) -> str:
    if granularity == MONTH:
        return day.strftime("%b %Y")
    return f"{day.strftime('%b')} {day.day}"


# --------------------------------------------------------------------------
# Field discovery
# --------------------------------------------------------------------------


def _is_date_field(model_field) -> bool:
    return isinstance(model_field, models.DateField) and not model_field.many_to_many


def get_date_field(model) -> str | None:
    """Return the name of the field that records when a row was created.

    Resolution order: ``MODEL_DATE_FIELDS`` setting, ``pulse_date_field`` on the
    model's ``PulseModelAdmin`` (passed through ``override``), an
    ``auto_now_add`` field, then the first name in ``DATE_FIELD_CANDIDATES``.
    """
    configured = conf.get("MODEL_DATE_FIELDS").get(conf.model_key(model))
    if configured:
        return configured
    concrete = [f for f in model._meta.concrete_fields if _is_date_field(f)]
    for model_field in concrete:
        if getattr(model_field, "auto_now_add", False):
            return model_field.name
    by_name = {f.name: f for f in concrete}
    for candidate in conf.get("DATE_FIELD_CANDIDATES"):
        if candidate in by_name:
            return candidate
    return None


def _field(model, name):
    return model._meta.get_field(name)


def _bounds(model, date_field: str, start: dt.datetime, end: dt.datetime):
    """Convert datetime bounds to dates when the field is a plain ``DateField``."""
    model_field = _field(model, date_field)
    if isinstance(model_field, models.DateTimeField):
        return start, end
    return _as_date(start), _as_date(end)


def _as_date(value) -> dt.date:
    if isinstance(value, dt.datetime):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        return value.date()
    return value


# --------------------------------------------------------------------------
# Queries
# --------------------------------------------------------------------------


def count_between(queryset, date_field: str, start, end) -> int:
    low, high = _bounds(queryset.model, date_field, start, end)
    return queryset.filter(**{f"{date_field}__gte": low, f"{date_field}__lt": high}).count()


def time_series(queryset, date_field: str, period: Period) -> list[int]:
    """Counts per bucket of ``period``, zero-filled, aligned with ``period.buckets``."""
    model = queryset.model
    model_field = _field(model, date_field)
    low, high = _bounds(model, date_field, period.start, period.end)
    kwargs = {}
    if isinstance(model_field, models.DateTimeField) and timezone.is_aware(timezone.now()):
        kwargs["tzinfo"] = timezone.get_current_timezone()
    rows = (
        queryset.filter(**{f"{date_field}__gte": low, f"{date_field}__lt": high})
        .annotate(_pulse_bucket=Trunc(date_field, period.granularity, **kwargs))
        .values("_pulse_bucket")
        .annotate(_pulse_count=Count("pk"))
        .order_by()
    )
    totals: dict[dt.date, int] = {}
    for row in rows:
        bucket = row["_pulse_bucket"]
        if bucket is None:  # pragma: no cover - only with NULL dates
            continue
        key = bucket_start(_as_date(bucket), period.granularity)
        totals[key] = totals.get(key, 0) + row["_pulse_count"]
    return [totals.get(bucket, 0) for bucket in period.buckets]


def pct_change(current: int, previous: int) -> float | None:
    """Percentage change from ``previous`` to ``current``; ``None`` if undefined."""
    if previous == 0:
        return None if current == 0 else 100.0
    return round((current - previous) / previous * 100, 1)


def _cache():
    return caches[conf.get("CACHE_ALIAS")]


def _cached(key: str, compute):
    timeout = conf.get("CACHE_TIMEOUT")
    if not timeout:
        return compute()
    cache = _cache()
    value = cache.get(key)
    if value is None:
        value = compute()
        cache.set(key, value, timeout)
    return value


def _query_key(prefix: str, queryset, *parts) -> str:
    try:
        sql = str(queryset.query)
    except EmptyResultSet:  # e.g. get_queryset() returned .none()
        sql = f"{queryset.model._meta.label}:none"
    digest = hashlib.sha256("|".join([sql, *map(str, parts)]).encode("utf-8")).hexdigest()[:24]
    return f"pulse_admin:{prefix}:{digest}"


def model_stats(model, period: Period, queryset=None, date_field: str | None = None):
    """Headline numbers for ``model`` over ``period``.

    Returns a dict with ``total``, ``current``, ``previous``, ``delta`` (percent
    or ``None``), ``series`` (per bucket) and ``date_field``. When the model has no
    usable date field, only ``total`` is meaningful and ``series`` is empty.
    """
    queryset = model._default_manager.all() if queryset is None else queryset
    date_field = date_field or get_date_field(model)

    def compute():
        total = queryset.count()
        if not date_field:
            return {
                "total": total,
                "current": None,
                "previous": None,
                "delta": None,
                "series": [],
                "date_field": None,
            }
        current = count_between(queryset, date_field, period.start, period.end)
        previous = count_between(queryset, date_field, period.previous_start, period.start)
        return {
            "total": total,
            "current": current,
            "previous": previous,
            "delta": pct_change(current, previous),
            "series": time_series(queryset, date_field, period),
            "date_field": date_field,
        }

    key = _query_key("stats", queryset, date_field, period.start, period.days)
    return _cached(key, compute)


# --------------------------------------------------------------------------
# Breakdowns (insights page)
# --------------------------------------------------------------------------


def breakdown_fields(model, limit: int | None = None) -> list:
    """Fields worth breaking a model down by: choices, booleans and foreign keys."""
    limit = conf.get("MAX_BREAKDOWNS") if limit is None else limit
    found = []
    for model_field in model._meta.concrete_fields:
        if model_field.primary_key:
            continue
        if (
            model_field.choices
            or isinstance(model_field, models.BooleanField)
            or (model_field.many_to_one and model_field.related_model is not None)
        ):
            found.append(model_field)
    return found[:limit]


def admin_breakdown_fields(model_admin, request, limit: int | None = None) -> list:
    """``breakdown_fields`` limited to fields the ``ModelAdmin`` shows this
    user (its form, ``list_display`` or ``list_filter``), so the insights page
    and charts never group by a field the admin keeps out of sight."""
    shown = _form_fields(model_admin, request)
    shown.update(name for name in model_admin.get_list_display(request) if isinstance(name, str))
    for item in model_admin.get_list_filter(request):
        if isinstance(item, (list, tuple)):
            item = item[0]
        if isinstance(item, str):
            shown.add(item)
    fields = [f for f in breakdown_fields(model_admin.model, limit=10_000) if f.name in shown]
    limit = conf.get("MAX_BREAKDOWNS") if limit is None else limit
    return fields[:limit]


_unreadable_fieldsets: set[type] = set()


def _form_fields(model_admin, request) -> set[str]:
    """The change form's fields: its fieldsets when it has them, as rendered.

    Asked without an object, as Django does only for the add form. Admins that
    assume one (``obj.owner`` in ``get_fieldsets``) raise; their form then
    adds nothing, so only the list's columns and filters count."""
    try:
        return set(flatten_fieldsets(model_admin.get_fieldsets(request)))
    except Exception:
        if type(model_admin) not in _unreadable_fieldsets:
            _unreadable_fieldsets.add(type(model_admin))
            logger.warning(
                "Pulse Admin could not read %s.get_fieldsets(request) without an "
                "object; insights and charts use only its list_display and list_filter.",
                type(model_admin).__name__,
                exc_info=True,
            )
        return set()


def breakdown(queryset, model_field, limit: int | None = None) -> dict:
    """Group ``queryset`` by ``model_field`` and return the top ``limit`` values.

    Remaining values are folded into a single "Other" row so the bars always sum
    to the total.
    """
    limit = conf.get("BREAKDOWN_LIMIT") if limit is None else limit
    name = model_field.attname
    rows = list(
        queryset.values(name).annotate(_pulse_count=Count("pk")).order_by("-_pulse_count", name)
    )
    total = sum(row["_pulse_count"] for row in rows)
    head, tail = rows[:limit], rows[limit:]

    labels: dict = {}
    if model_field.choices:
        labels = {str(key): str(value) for key, value in model_field.flatchoices}
    elif model_field.many_to_one:
        related = model_field.related_model._default_manager.in_bulk(
            [row[name] for row in head if row[name] is not None]
        )
        labels = {str(pk): str(obj) for pk, obj in related.items()}

    items = []
    for row in head:
        value = row[name]
        if value is None:
            label = "—"
        elif isinstance(model_field, models.BooleanField) and not model_field.choices:
            label = _("Yes") if value else _("No")
        else:
            label = labels.get(str(value), str(value))
        items.append({"label": label, "value": row["_pulse_count"]})
    if tail:
        items.append(
            {
                "label": _("Other"),
                "value": sum(row["_pulse_count"] for row in tail),
                "other": True,
            }
        )
    for item in items:
        item["share"] = round(item["value"] / total * 100, 1) if total else 0
    return {
        "field": model_field.name,
        "title": str(model_field.verbose_name).capitalize(),
        "items": items,
        "total": total,
    }


# --------------------------------------------------------------------------
# Admin activity (LogEntry)
# --------------------------------------------------------------------------


def admin_activity(period: Period, user=None) -> dict:
    """Admin actions per bucket, split into additions, changes and deletions."""
    from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry

    queryset = LogEntry.objects.all()
    if user is not None:
        queryset = queryset.filter(user=user)

    def compute():
        series = {}
        for flag in (ADDITION, CHANGE, DELETION):
            series[flag] = time_series(queryset.filter(action_flag=flag), "action_time", period)
        return {
            "additions": series[ADDITION],
            "changes": series[CHANGE],
            "deletions": series[DELETION],
            "totals": {
                "additions": sum(series[ADDITION]),
                "changes": sum(series[CHANGE]),
                "deletions": sum(series[DELETION]),
            },
        }

    key = _query_key("activity", queryset, period.start, period.days)
    return _cached(key, compute)


def top_editors(period: Period, limit: int = 5) -> list[dict]:
    """The staff users with the most admin actions in ``period``."""
    from django.contrib.admin.models import LogEntry

    queryset = LogEntry.objects.filter(action_time__gte=period.start, action_time__lt=period.end)

    def compute():
        rows = (
            queryset.values("user")
            .annotate(_pulse_count=Count("pk"))
            .order_by("-_pulse_count", "user")[:limit]
        )
        rows = list(rows)
        from django.contrib.auth import get_user_model

        users = get_user_model()._default_manager.in_bulk([row["user"] for row in rows])
        result = []
        for row in rows:
            user = users.get(row["user"])
            if user is None:  # pragma: no cover - user deleted mid-request
                continue
            name = (
                user.get_full_name() if hasattr(user, "get_full_name") else ""
            ) or user.get_username()
            result.append({"label": name, "value": row["_pulse_count"]})
        return result

    key = _query_key("editors", queryset, limit)
    return _cached(key, compute)
