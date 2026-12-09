"""Reports: "Chart this" on change lists and the site-wide history."""

import datetime as dt

import pytest
from django.contrib.admin import BooleanFieldListFilter, SimpleListFilter
from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.auth.models import Permission, User
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from tests.testapp.admin import CustomerAdmin, EventAdmin, OrderAdmin
from tests.testapp.models import Customer, Event, Order, Tag, Voucher

CHART = "/admin/testapp/order/pulse-chart/"


# Chart this -----------------------------------------------------------------


def test_change_list_links_to_its_chart(admin_client, data):
    page = admin_client.get("/admin/testapp/order/?status__exact=paid&o=2&p=1").content.decode()
    assert f'href="{CHART}?status__exact=paid"' in page
    assert f'href="{CHART}"' in admin_client.get("/admin/testapp/order/").content.decode()
    # Popups get no chart; nor do models with nothing to chart.
    popup = admin_client.get("/admin/testapp/order/?_popup=1").content.decode()
    assert "pa-tool-chart" not in popup


def test_chart_over_time_uses_the_list_filters(admin_client, data):
    response = admin_client.get(CHART + "?status__exact=paid&range=7")
    assert response.status_code == 200
    context = response.context
    assert context["by"] == ""
    assert context["date_field"] == "placed_on"
    assert context["matching"] == 5
    assert context["total"] == 20
    assert context["filtered"] is True
    assert context["pulse_range"] == 7
    assert context["list_url"] == "/admin/testapp/order/?status__exact=paid"
    choices = {c["value"]: c for c in context["choices"]}
    assert list(choices) == ["", "customer", "status"]
    assert choices[""]["active"]
    assert choices["status"]["url"] == "?status__exact=paid&by=status"
    page = response.content.decode()
    assert "5 records match the list’s filters and search (of 20)." in page
    assert "pa-chart" in page


def test_chart_by_a_field(admin_client, data):
    response = admin_client.get(CHART + "?q=ORD-100&by=status")
    context = response.context
    assert context["by"] == "status"
    assert context["by_label"] == "Status"
    assert context["breakdown"]["total"] == 10  # ORD-1000 … ORD-1009
    assert {i["label"] for i in context["breakdown"]["items"]} == {
        "New",
        "Paid",
        "Shipped",
        "Refunded",
    }
    assert "By Status" in response.content.decode()
    # The range picker is only for charts over time.
    assert 'aria-label="Reporting period"' not in response.content.decode()


def test_chart_ignores_fields_it_may_not_group_by(admin_client, data):
    # A lookup into a related model, or any field not offered, is ignored.
    for by in ("customer__email", "reference", "note"):
        assert admin_client.get(CHART + f"?by={by}").context["by"] == ""


def test_chart_fields_can_be_chosen(admin_client, data, monkeypatch):
    monkeypatch.setattr(OrderAdmin, "pulse_chart_fields", ["status", "missing", "customer"])
    choices = admin_client.get(CHART).context["choices"]
    assert [c["value"] for c in choices] == ["", "status", "customer"]


def test_chart_without_a_date_field(admin_client, data, monkeypatch):
    response = admin_client.get("/admin/testapp/customer/pulse-chart/")
    # Customers have created_at; drop it to chart by field only.
    assert response.context["by"] == ""
    monkeypatch.setattr(CustomerAdmin, "get_pulse_date_field", lambda self: None)
    response = admin_client.get("/admin/testapp/customer/pulse-chart/")
    assert response.context["by"] == "tier"
    assert [c["value"] for c in response.context["choices"]] == ["tier", "is_active"]
    assert "All 12 records." in response.content.decode()


def test_nothing_to_chart(admin_client, data, monkeypatch):
    monkeypatch.setattr(CustomerAdmin, "get_pulse_date_field", lambda self: None)
    monkeypatch.setattr(CustomerAdmin, "pulse_chart_fields", [])
    assert "pa-tool-chart" not in admin_client.get("/admin/testapp/customer/").content.decode()
    assert admin_client.get("/admin/testapp/customer/pulse-chart/").status_code == 403


def test_chart_can_be_turned_off(admin_client, data, monkeypatch):
    monkeypatch.setattr(OrderAdmin, "pulse_chart", False)
    assert "pa-tool-chart" not in admin_client.get("/admin/testapp/order/").content.decode()
    assert admin_client.get(CHART).status_code == 403


def test_chart_with_bad_filters_goes_back_to_the_list(admin_client, data):
    response = admin_client.get(CHART + "?nonsense__lookup=1")
    assert response.status_code == 302
    assert response.url == "/admin/testapp/order/?e=1"


def test_chart_needs_view_permission(client, staff, data):
    client.force_login(staff)
    assert client.get(CHART).status_code == 403
    assert client.get("/admin/testapp/customer/pulse-chart/").status_code == 200


# History --------------------------------------------------------------------

HISTORY = "/admin/pulse-admin/history/"


def log(user, obj, flag, message="", when=None):
    entry = LogEntry.objects.create(
        user=user,
        content_type=ContentType.objects.get_for_model(obj),
        object_id=str(obj.pk),
        object_repr=str(obj),
        action_flag=flag,
        change_message=message,
    )
    if when:
        LogEntry.objects.filter(pk=entry.pk).update(action_time=when)
    return entry


@pytest.fixture
def history(data, superuser, staff):
    LogEntry.objects.all().delete()  # start from an empty log
    customer = Customer.objects.first()
    order = Order.objects.first()
    log(superuser, customer, ADDITION, when=timezone.now() - dt.timedelta(days=2))
    log(staff, customer, CHANGE, '[{"changed": {"fields": ["Name"]}}]')
    log(superuser, order, CHANGE, '[{"changed": {"fields": ["Status"]}}]')
    log(superuser, order, DELETION)
    return customer, order


def test_history_lists_every_change(admin_client, history):
    customer, order = history
    response = admin_client.get(HISTORY)
    assert response.status_code == 200
    entries = response.context["entries"]
    assert len(entries) == 4
    # Newest first; deletions have no link.
    assert entries[0]["entry"].is_deletion() and entries[0]["url"] is None
    assert entries[1]["url"] == f"/admin/testapp/order/{order.pk}/change/"
    page = response.content.decode()
    assert "Changed Status." in page
    assert page.count('class="pa-history-day"') == 2
    assert {u["label"] for u in response.context["users"]} == {"Ada Lovelace", "staff"}


def test_history_filters(admin_client, history, staff):
    get = lambda query: admin_client.get(HISTORY + query).context  # noqa: E731
    assert len(get("?model=testapp.customer")["entries"]) == 2
    assert len(get("?action=changed")["entries"]) == 2
    assert len(get(f"?user={staff.pk}")["entries"]) == 1
    context = get("?model=nope.nope&action=exploded&user=abc")
    assert context["chosen"] == {"model": "", "user": "", "action": ""}
    assert context["filtered"] is False
    assert len(context["entries"]) == 4
    empty = admin_client.get(HISTORY + "?model=testapp.tag").content.decode()
    assert "Nothing matches these filters." in empty


def test_history_user_filter_matches_listed_keys_exactly(admin_client, history, staff):
    """The filter accepts exactly the values it lists (str(pk)), so it works for
    UUID and string user keys too, and the chosen option stays selected."""
    context = admin_client.get(HISTORY + f"?user={staff.pk}").context
    assert context["chosen"]["user"] == str(staff.pk)
    page = admin_client.get(HISTORY + f"?user={staff.pk}").content.decode()
    assert f'<option value="{staff.pk}" selected>' in page
    near_miss = admin_client.get(HISTORY + f"?user=0{staff.pk}").context
    assert near_miss["chosen"]["user"] == "" and len(near_miss["entries"]) == 4


def test_history_shows_only_models_the_user_may_view(client, staff, history):
    client.force_login(staff)
    context = client.get(HISTORY).context
    # Customers only: the order entries are left out.
    assert len(context["entries"]) == 2
    assert [m["value"] for m in context["models"]] == ["testapp.customer"]


@pytest.fixture
def owned(db, superuser):
    """A staff user who may view events and vouchers, but only their own
    rows (EventAdmin and VoucherAdmin filter get_queryset by owner)."""
    clerk = User.objects.create_user("clerk", "clerk@example.com", "pw", is_staff=True)
    for codename in ("view_event", "view_voucher"):
        clerk.user_permissions.add(Permission.objects.get(codename=codename))
    now = timezone.now()
    theirs = Event.objects.create(title="Clerk's event", timestamp=now, owner=clerk)
    hidden = Event.objects.create(title="Board meeting", timestamp=now, owner=superuser)
    gone = Event.objects.create(title="Gone event", timestamp=now, owner=clerk)
    handed_over = Event.objects.create(title="Handed over", timestamp=now, owner=superuser)
    voucher = Voucher.objects.create(code="CLERK10", owner=clerk)
    secret = Voucher.objects.create(code="VIP-ONLY", owner=superuser)
    LogEntry.objects.all().delete()
    log(superuser, theirs, CHANGE)  # someone else, on a row the clerk sees
    log(clerk, theirs, CHANGE)
    log(superuser, hidden, CHANGE, '[{"changed": {"fields": ["Salary"]}}]')
    log(superuser, gone, DELETION)
    gone.delete()
    log(clerk, handed_over, ADDITION)  # their own entry, on a row now hidden
    log(superuser, voucher, CHANGE)
    log(superuser, secret, CHANGE)
    return clerk


def test_history_hides_rows_get_queryset_hides(client, owned):
    client.force_login(owned)
    response = client.get(HISTORY)
    reprs = {item["entry"].object_repr for item in response.context["entries"]}
    assert reprs == {"Clerk's event", "Handed over", "CLERK10"}
    assert len(response.context["entries"]) == 4
    page = response.content.decode()
    assert "Board meeting" not in page and "VIP-ONLY" not in page and "Salary" not in page
    # Others' deletions are left out: the object can't be checked any more.
    assert "Gone event" not in page
    assert {u["label"] for u in response.context["users"]} == {"Ada Lovelace", "clerk"}


def test_history_shows_superusers_everything(admin_client, owned):
    assert len(admin_client.get(HISTORY).context["entries"]) == 7


def test_history_on_another_database_keeps_own_entries(client, owned, monkeypatch):
    original = EventAdmin.get_queryset
    monkeypatch.setattr(
        EventAdmin, "get_queryset", lambda self, request: original(self, request).using("other")
    )
    client.force_login(owned)
    reprs = [item["entry"].object_repr for item in client.get(HISTORY).context["entries"]]
    assert sorted(reprs) == ["CLERK10", "Clerk's event", "Handed over"]


def test_history_pages(admin_client, superuser, db, monkeypatch):
    from pulse_admin.sites import PulseAdminSite

    tag = Tag.objects.create(name="x")
    for _ in range(5):
        log(superuser, tag, CHANGE)
    monkeypatch.setattr(PulseAdminSite, "history_per_page", 2)
    first = admin_client.get(HISTORY + "?action=changed")
    assert first.context["prev_url"] is None
    assert first.context["next_url"] == "?action=changed&p=2"
    middle = admin_client.get(HISTORY + "?action=changed&p=2").context
    assert middle["prev_url"] == "?action=changed&p=1"
    assert "Page 2 of 3" in admin_client.get(HISTORY + "?p=2").content.decode()
    assert admin_client.get(HISTORY + "?p=99").context["next_url"] is None


def test_history_without_a_change_view(admin_client, superuser, db, monkeypatch):
    tag = Tag.objects.create(name="x")
    log(superuser, tag, CHANGE)
    monkeypatch.setattr("pulse_admin.sites.reverse", _no_reverse)
    entries = admin_client.get(HISTORY).context["entries"]
    assert entries[0]["url"] is None


def _no_reverse(*args, **kwargs):
    from django.urls import NoReverseMatch

    raise NoReverseMatch


def test_dashboard_links_to_history(admin_client, data):
    assert f'href="{HISTORY}"' in admin_client.get("/admin/").content.decode()


# Fields the admin hides ------------------------------------------------------


class _Anything(SimpleListFilter):
    title = parameter_name = "anything"

    def lookups(self, request, model_admin):
        return []

    def queryset(self, request, queryset):
        return queryset


def test_breakdowns_skip_fields_the_admin_hides(admin_client, data, monkeypatch):
    monkeypatch.setattr(CustomerAdmin, "exclude", ["tier", "is_active"])
    monkeypatch.setattr(CustomerAdmin, "list_display", ["name"])
    monkeypatch.setattr(
        CustomerAdmin, "list_filter", [("is_active", BooleanFieldListFilter), _Anything]
    )
    insights = admin_client.get("/admin/pulse-admin/insights/testapp/customer/").context
    # is_active is still a list filter, so it may be charted; tier is hidden.
    assert [b["field"] for b in insights["breakdowns"]] == ["is_active"]
    chart = admin_client.get("/admin/testapp/customer/pulse-chart/?by=tier").context
    assert chart["by"] == "" and [c["value"] for c in chart["choices"]] == ["", "is_active"]


def test_breakdowns_follow_the_fieldsets(admin_client, data, monkeypatch):
    monkeypatch.setattr(CustomerAdmin, "fieldsets", [(None, {"fields": ["name", "is_active"]})])
    monkeypatch.setattr(CustomerAdmin, "list_display", ["name"])
    monkeypatch.setattr(CustomerAdmin, "list_filter", [])
    insights = admin_client.get("/admin/pulse-admin/insights/testapp/customer/").context
    assert [b["field"] for b in insights["breakdowns"]] == ["is_active"]


def test_breakdowns_survive_fieldsets_that_need_an_object(admin_client, data, monkeypatch, caplog):
    """Some admins read obj in get_fieldsets(); Pulse asks without one."""
    from pulse_admin import analytics

    monkeypatch.setattr(analytics, "_unreadable_fieldsets", set())

    def get_fieldsets(self, request, obj=None):
        return [(None, {"fields": ["name", obj.tier]})]  # AttributeError when obj is None

    monkeypatch.setattr(CustomerAdmin, "get_fieldsets", get_fieldsets)
    monkeypatch.setattr(CustomerAdmin, "list_display", ["name"])
    monkeypatch.setattr(CustomerAdmin, "list_filter", ["is_active"])
    with caplog.at_level("WARNING", logger="pulse_admin"):
        insights = admin_client.get("/admin/pulse-admin/insights/testapp/customer/")
        assert insights.status_code == 200
        assert [b["field"] for b in insights.context["breakdowns"]] == ["is_active"]
        assert admin_client.get("/admin/testapp/customer/").status_code == 200
        chart = admin_client.get("/admin/testapp/customer/pulse-chart/?by=is_active")
        assert chart.status_code == 200 and chart.context["by"] == "is_active"
    # Logged once per admin, not on every page.
    warnings = [r for r in caplog.records if "get_fieldsets" in r.getMessage()]
    assert len(warnings) == 1 and "CustomerAdmin" in warnings[0].getMessage()
