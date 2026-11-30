import datetime as dt

import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import User
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from pulse_admin import analytics
from tests.testapp.models import Customer, Event, Order, Tag


def test_granularity():
    assert analytics.granularity_for(7) == analytics.DAY
    assert analytics.granularity_for(31) == analytics.DAY
    assert analytics.granularity_for(90) == analytics.WEEK
    assert analytics.granularity_for(365) == analytics.MONTH


def test_bucket_start_and_next():
    day = dt.date(2026, 12, 17)  # Thursday
    assert analytics.bucket_start(day, analytics.DAY) == day
    assert analytics.bucket_start(day, analytics.WEEK) == dt.date(2026, 12, 14)
    assert analytics.bucket_start(day, analytics.MONTH) == dt.date(2026, 12, 1)
    assert analytics._next_bucket(dt.date(2026, 12, 1), analytics.MONTH) == dt.date(2027, 1, 1)
    assert analytics._next_bucket(dt.date(2026, 3, 1), analytics.MONTH) == dt.date(2026, 4, 1)
    assert analytics._next_bucket(day, analytics.WEEK) == dt.date(2026, 12, 24)


def test_get_period_daily():
    now = timezone.make_aware(dt.datetime(2026, 11, 30, 15, 0))
    period = analytics.get_period(7, now=now)
    assert period.granularity == analytics.DAY
    assert len(period.buckets) == 7
    assert period.buckets[0] == dt.date(2026, 11, 24)
    assert period.buckets[-1] == dt.date(2026, 11, 30)
    assert period.end - period.start == dt.timedelta(days=7)
    assert period.previous_start == period.start - dt.timedelta(days=7)
    assert period.labels[-1] == "Nov 30"


def test_get_period_weekly_and_monthly():
    now = timezone.make_aware(dt.datetime(2026, 11, 30, 15, 0))
    weekly = analytics.get_period(90, now=now)
    assert weekly.granularity == analytics.WEEK
    assert all(b.weekday() == 0 for b in weekly.buckets)
    assert weekly.buckets[-1] <= dt.date(2026, 11, 30)
    monthly = analytics.get_period(365, now=now)
    assert monthly.granularity == analytics.MONTH
    assert monthly.buckets[0] == dt.date(2025, 12, 1)
    assert monthly.buckets[-1] == dt.date(2026, 11, 1)
    assert monthly.labels[0] == "Dec 2025"


def test_get_period_clamps_days_and_defaults_now():
    period = analytics.get_period(0)
    assert period.days == 1 and len(period.buckets) == 1
    assert period.buckets[0] == timezone.localdate()


@override_settings(USE_TZ=False)
def test_get_period_naive():
    period = analytics.get_period(3)
    assert timezone.is_naive(period.start)


def test_get_date_field(settings):
    assert analytics.get_date_field(Customer) == "created_at"  # auto_now_add
    assert analytics.get_date_field(Event) == "timestamp"  # candidate name
    assert analytics.get_date_field(Order) is None  # placed_on is not a candidate
    assert analytics.get_date_field(Tag) is None
    settings.PULSE_ADMIN = {"MODEL_DATE_FIELDS": {"testapp.order": "placed_on"}}
    assert analytics.get_date_field(Order) == "placed_on"


@pytest.mark.django_db
def test_counts_and_series_for_datetime_field(data):
    period = analytics.get_period(30)
    qs = Customer.objects.all()
    # created 0,6,12,18,24 days ago fall inside the last 30 days
    assert analytics.count_between(qs, "created_at", period.start, period.end) == 5
    series = analytics.time_series(qs, "created_at", period)
    assert len(series) == 30 and sum(series) == 5
    assert series[-1] == 1  # created today


@pytest.mark.django_db
def test_counts_and_series_for_date_field(data):
    period = analytics.get_period(7)
    qs = Order.objects.all()
    assert (
        analytics.count_between(qs, "placed_on", period.start, period.end) == 4
    )  # 0,2,4,6 days ago
    series = analytics.time_series(qs, "placed_on", period)
    assert series == [1, 0, 1, 0, 1, 0, 1]


@pytest.mark.django_db
def test_weekly_and_monthly_series(data):
    weekly = analytics.get_period(90)
    assert sum(analytics.time_series(Customer.objects.all(), "created_at", weekly)) == 12
    monthly = analytics.get_period(365)
    assert sum(analytics.time_series(Order.objects.all(), "placed_on", monthly)) == 20


@pytest.mark.django_db
@override_settings(USE_TZ=False)
def test_series_without_timezone(db):
    Event.objects.create(title="x", timestamp=dt.datetime.now())
    period = analytics.get_period(7)
    assert analytics.time_series(Event.objects.all(), "timestamp", period)[-1] == 1
    assert analytics._as_date(dt.datetime(2026, 1, 2, 3, 4)) == dt.date(2026, 1, 2)


def test_pct_change():
    assert analytics.pct_change(0, 0) is None
    assert analytics.pct_change(5, 0) == 100.0
    assert analytics.pct_change(15, 10) == 50.0
    assert analytics.pct_change(5, 10) == -50.0


@pytest.mark.django_db
def test_model_stats(data):
    period = analytics.get_period(30)
    stats = analytics.model_stats(Customer, period)
    assert stats["total"] == 12
    assert stats["current"] == 5
    assert stats["previous"] == 5  # 30, 36, 42, 48, 54 days ago
    assert stats["delta"] == 0.0
    assert stats["date_field"] == "created_at"
    no_date = analytics.model_stats(Tag, period)
    assert no_date == {
        "total": 2,
        "current": None,
        "previous": None,
        "delta": None,
        "series": [],
        "date_field": None,
    }


@pytest.mark.django_db
def test_model_stats_is_cached(settings, data):
    settings.PULSE_ADMIN = {"CACHE_TIMEOUT": 60}
    period = analytics.get_period(30)
    first = analytics.model_stats(Customer, period)
    with CaptureQueriesContext(connection) as ctx:
        second = analytics.model_stats(Customer, period)
    assert first == second
    assert len(ctx.captured_queries) == 0
    # a different queryset is a different cache entry
    filtered = analytics.model_stats(Customer, period, queryset=Customer.objects.filter(tier="pro"))
    assert filtered["total"] == 4


def test_breakdown_fields():
    names = [f.name for f in analytics.breakdown_fields(Customer)]
    assert names == ["tier", "is_active"]
    assert [f.name for f in analytics.breakdown_fields(Order)] == ["customer", "status"]
    assert analytics.breakdown_fields(Order, limit=1)[0].name == "customer"


@pytest.mark.django_db
def test_breakdown_choices_boolean_and_fk(data):
    qs = Customer.objects.all()
    tier = analytics.breakdown(qs, Customer._meta.get_field("tier"))
    assert {i["label"] for i in tier["items"]} == {"Free", "Pro", "Team"}
    assert tier["total"] == 12 and tier["title"] == "Tier"
    active = analytics.breakdown(qs, Customer._meta.get_field("is_active"))
    assert active["items"][0] == {"label": "Yes", "value": 9, "share": 75.0}
    assert active["items"][1]["label"] == "No"
    customer = analytics.breakdown(Order.objects.all(), Order._meta.get_field("customer"), limit=2)
    assert customer["items"][0]["label"].startswith("Customer ")
    assert customer["items"][-1]["label"] == "Other" and customer["items"][-1]["other"]
    assert sum(i["value"] for i in customer["items"]) == 20


@pytest.mark.django_db
def test_breakdown_null_and_empty(data, superuser):
    owner = analytics.breakdown(Event.objects.all(), Event._meta.get_field("owner"))
    labels = {i["label"] for i in owner["items"]}
    assert "—" in labels and "root" in labels
    empty = analytics.breakdown(Event.objects.none(), Event._meta.get_field("owner"))
    assert empty == {"field": "owner", "title": "Owner", "items": [], "total": 0}


@pytest.mark.django_db
def test_breakdown_unknown_choice_value(data):
    Customer.objects.filter(pk=data["customers"][0].pk).update(tier="legacy")
    tier = analytics.breakdown(Customer.objects.all(), Customer._meta.get_field("tier"))
    assert "legacy" in {i["label"] for i in tier["items"]}


@pytest.mark.django_db
def test_admin_activity(data, superuser):
    period = analytics.get_period(7)
    everyone = analytics.admin_activity(period)
    assert everyone["totals"] == {"additions": 1, "changes": 2, "deletions": 1}
    assert len(everyone["additions"]) == 7
    other = User.objects.create_user("other", is_staff=True)
    mine = analytics.admin_activity(period, user=other)
    assert mine["totals"] == {"additions": 0, "changes": 0, "deletions": 0}


@pytest.mark.django_db
def test_top_editors(data, superuser):
    period = analytics.get_period(30)
    editors = analytics.top_editors(period)
    assert editors == [{"label": "Ada Lovelace", "value": 4}]
    nameless = User.objects.create_user("nameless", is_staff=True)
    LogEntry.objects.create(user=nameless, action_flag=1, object_repr="x", change_message="")
    labels = [e["label"] for e in analytics.top_editors(period)]
    assert "nameless" in labels


@pytest.mark.django_db
def test_empty_querysets_are_supported(settings, data):
    settings.PULSE_ADMIN = {"CACHE_TIMEOUT": 60}
    period = analytics.get_period(7)
    stats = analytics.model_stats(Customer, period, queryset=Customer.objects.none())
    assert stats["total"] == 0 and stats["current"] == 0 and stats["delta"] is None
    assert stats["series"] == [0] * 7
    assert analytics._query_key("x", Customer.objects.none()) != analytics._query_key(
        "x", Customer.objects.all()
    )
