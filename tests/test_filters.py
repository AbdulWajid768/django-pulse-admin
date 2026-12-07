import datetime as dt

import pytest
from django.utils import timezone

from pulse_admin.filters import DateRangeFilter, NumericRangeFilter
from tests.testapp.admin import CustomerAdmin, OrderAdmin


@pytest.fixture
def ranged(monkeypatch):
    monkeypatch.setattr(
        OrderAdmin,
        "list_filter",
        ["status", ("placed_on", DateRangeFilter), ("total", NumericRangeFilter)],
    )
    monkeypatch.setattr(CustomerAdmin, "list_filter", [("created_at", DateRangeFilter)])


def count(response):
    assert response.status_code == 200, response.status_code
    return response.context["cl"].result_count


def test_numeric_range(admin_client, data, ranged):
    # Totals are 10.50, 21.00, ... 210.00.
    assert count(admin_client.get("/admin/testapp/order/?total__gte=100")) == 11
    assert count(admin_client.get("/admin/testapp/order/?total__gte=100&total__lte=105")) == 1
    page = admin_client.get("/admin/testapp/order/?total__lte=21&status=paid").content.decode()
    assert '<input type="number" name="total__lte" value="21" step="any">' in page
    assert '<input type="number" name="total__gte" value="" step="any">' in page
    # The form keeps the other filters, and Clear removes only this one.
    assert '<input type="hidden" name="status" value="paid">' in page
    assert '<a href="?status=paid">Clear</a>' in page
    assert "to 21" in page  # filter chip


def test_date_range_on_date_and_datetime_fields(admin_client, data, ranged):
    today = timezone.localdate()
    week_ago = (today - dt.timedelta(days=6)).isoformat()
    # Orders are placed every second day: today, -2, -4, -6.
    url = f"/admin/testapp/order/?placed_on__gte={week_ago}&placed_on__lte={today}"
    response = admin_client.get(url)
    assert count(response) == 4
    assert f"{week_ago} – {today}" in response.content.decode()
    # A DateTimeField compares whole days in the current time zone.
    response = admin_client.get(f"/admin/testapp/customer/?created_at__date__gte={week_ago}")
    assert count(response) == 2  # created 0 and 6 days ago
    assert 'type="date" name="created_at__date__lte"' in response.content.decode()


def test_empty_ends_are_ignored(admin_client, data, ranged):
    response = admin_client.get("/admin/testapp/order/?total__gte=&total__lte=")
    assert count(response) == 20
    assert '<span class="pa-chip-title">Total:</span>' not in response.content.decode()


def test_bad_values_show_djangos_error(admin_client, data, ranged):
    response = admin_client.get("/admin/testapp/order/?placed_on__gte=soon")
    assert response.status_code == 302
    assert response["Location"].endswith("?e=1")
