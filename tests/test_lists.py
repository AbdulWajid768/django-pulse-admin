"""Change list extras: rows per page, drag and drop ordering (change list
and inlines)."""

import json

import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType

from tests.testapp.admin import CustomerAdmin, OrderAdmin, StepAdmin, StepInline
from tests.testapp.models import Customer, Step

ROWS = "pulse_rows_testapp_order"
REORDER = "/admin/testapp/step/pulse-reorder/"


def test_rows_per_page_from_cookie(admin_client, data):
    response = admin_client.get("/admin/testapp/order/")
    assert response.context["cl"].list_per_page == 100
    page = response.content.decode()
    assert f'<select data-pulse-rows="{ROWS}"' not in page  # 20 orders: nothing to choose

    OrderAdmin.list_per_page = 10
    try:
        page = admin_client.get("/admin/testapp/order/").content.decode()
        assert f'data-pulse-rows="{ROWS}"' in page
        assert '<option value="10" selected>10</option><option value="25">25</option>' in page
        admin_client.cookies[ROWS] = "25"
        response = admin_client.get("/admin/testapp/order/")
        cl = response.context["cl"]
        assert cl.list_per_page == 25
        assert len(cl.result_list) == 20
        assert '<option value="25" selected>' in response.content.decode()
        # Not one of the choices, or not a number: the default.
        for bad in ("7", "lots"):
            admin_client.cookies[ROWS] = bad
            assert admin_client.get("/admin/testapp/order/").context["cl"].list_per_page == 10
    finally:
        OrderAdmin.list_per_page = 100


def test_rows_menu_can_be_turned_off(admin_client, data, monkeypatch):
    monkeypatch.setattr(OrderAdmin, "list_per_page", 10)
    monkeypatch.setattr(OrderAdmin, "pulse_per_page_choices", None)
    admin_client.cookies[ROWS] = "25"
    response = admin_client.get("/admin/testapp/order/")
    assert response.context["cl"].list_per_page == 10
    assert "data-pulse-rows" not in response.content.decode()


def test_plain_model_admin_has_no_rows_menu(admin_client, db):
    from tests.testapp.models import Tag

    Tag.objects.bulk_create(Tag(name=f"t{i}") for i in range(120))
    page = admin_client.get("/admin/testapp/tag/").content.decode()
    assert "data-pulse-rows" not in page


@pytest.fixture
def steps(db):
    return [Step.objects.create(title=f"Step {i}", position=(i + 1) * 10) for i in range(4)]


def sortable(response):
    page = response.content.decode()
    if 'id="pulse-sortable"' not in page:
        return None
    return json.loads(
        page.split('id="pulse-sortable" type="application/json">')[1].split("</script>")[0]
    )


def test_change_list_is_sortable(admin_client, steps):
    data = sortable(admin_client.get("/admin/testapp/step/"))
    assert data["url"] == REORDER
    assert data["ids"] == [str(s.pk) for s in steps]
    assert data["csrf"]
    # Sorted by another column, or in a popup: no dragging.
    assert sortable(admin_client.get("/admin/testapp/step/?o=1")) is None
    assert sortable(admin_client.get("/admin/testapp/step/?_popup=1")) is None
    assert sortable(admin_client.get("/admin/testapp/customer/")) is None


def test_not_sortable_when_ordered_otherwise(admin_client, steps, monkeypatch):
    monkeypatch.setattr(StepAdmin, "ordering", ["-position"])
    assert sortable(admin_client.get("/admin/testapp/step/")) is None


def test_not_sortable_without_change_permission(client, staff, steps):
    ct = ContentType.objects.get_for_model(Step)
    staff.user_permissions.add(Permission.objects.get(content_type=ct, codename="view_step"))
    client.force_login(staff)
    assert sortable(client.get("/admin/testapp/step/")) is None
    response = client.post(REORDER, {"ids": [steps[1].pk, steps[0].pk]})
    assert response.status_code == 403


def test_reorder_swaps_positions(admin_client, steps):
    a, b, c, d = steps
    response = admin_client.post(REORDER, {"ids": [c.pk, a.pk, b.pk]})
    assert response.status_code == 200
    assert response.json() == {"changed": 3}
    positions = dict(Step.objects.values_list("title", "position"))
    # The three rows share their old positions; the fourth keeps its own.
    assert positions == {"Step 2": 10, "Step 0": 20, "Step 1": 30, "Step 3": 40}
    assert (
        LogEntry.objects.filter(object_id=str(c.pk)).get().get_change_message()
        == "Changed Position."
    )
    # The same order again changes nothing.
    assert admin_client.post(REORDER, {"ids": [c.pk, a.pk, b.pk]}).json() == {"changed": 0}


def test_reorder_numbers_ties(admin_client, db):
    rows = [Step.objects.create(title=f"S{i}") for i in range(3)]
    admin_client.post(REORDER, {"ids": [r.pk for r in reversed(rows)]})
    assert list(Step.objects.values_list("title", "position")) == [("S2", 0), ("S1", 1), ("S0", 2)]


def test_reorder_rejects_bad_requests(admin_client, steps, monkeypatch):
    assert admin_client.get(REORDER).status_code == 405
    assert admin_client.post(REORDER, {}).status_code == 400
    assert admin_client.post(REORDER, {"ids": [steps[0].pk, steps[0].pk]}).status_code == 400
    assert admin_client.post(REORDER, {"ids": [steps[0].pk, 999]}).status_code == 400
    assert admin_client.post(REORDER, {"ids": ["x", "y"]}).status_code == 400
    assert (
        admin_client.post("/admin/testapp/customer/pulse-reorder/", {"ids": [1]}).status_code == 403
    )


def test_reorder_checks_each_row(admin_client, steps, monkeypatch):
    # An object-level permission check that refuses one row refuses them all.
    original = StepAdmin.has_change_permission

    def has_change_permission(self, request, obj=None):
        if obj is not None and obj.pk == steps[0].pk:
            return False
        return original(self, request, obj)

    monkeypatch.setattr(StepAdmin, "has_change_permission", has_change_permission)
    response = admin_client.post(REORDER, {"ids": [steps[1].pk, steps[0].pk]})
    assert response.status_code == 403
    assert Step.objects.get(pk=steps[0].pk).position == 10


def test_custom_changelist_is_kept(admin_client, data, monkeypatch):
    from django.contrib.admin.views.main import ChangeList

    from pulse_admin.options import PulseChangeList, pulse_changelist

    class TreeChangeList(ChangeList):
        tree = True

    monkeypatch.setattr(
        "django.contrib.admin.ModelAdmin.get_changelist", lambda self, request, **kw: TreeChangeList
    )
    admin_client.cookies[ROWS] = "25"
    cl = admin_client.get("/admin/testapp/order/").context["cl"]
    assert isinstance(cl, TreeChangeList) and isinstance(cl, PulseChangeList)
    assert pulse_changelist(TreeChangeList) is type(cl)  # built once
    assert pulse_changelist(type(cl)) is type(cl)


def test_reorder_needs_csrf(steps, superuser):
    from django.test import Client

    client = Client(enforce_csrf_checks=True)
    client.force_login(superuser)
    assert client.post(REORDER, {"ids": [steps[1].pk, steps[0].pk]}).status_code == 403


def test_sortable_inline_is_marked(admin_client, db, monkeypatch):
    monkeypatch.setattr(CustomerAdmin, "inlines", [StepInline])
    customer = Customer.objects.create(name="Ada")
    page = admin_client.get(f"/admin/testapp/customer/{customer.pk}/change/").content.decode()
    assert (
        '<span hidden data-pulse-sortable-inline="step_set" data-field="position"></span>' in page
    )


def test_change_list_builds_on_the_next_template(admin_client, data, monkeypatch):
    from django.contrib import admin as django_admin

    from pulse_admin.options import PulseModelAdmin

    class AddOnAdmin(django_admin.ModelAdmin):  # like django-reversion's VersionAdmin
        change_list_template = "admin/addon_change_list.html"

    class Both(PulseModelAdmin, AddOnAdmin):
        pass

    class Plain(PulseModelAdmin):
        pass

    site = django_admin.AdminSite()
    assert Both(Customer, site).get_pulse_change_list_base() == "admin/addon_change_list.html"
    assert Plain(Customer, site).get_pulse_change_list_base() == "admin/change_list.html"
    # Rendered: Pulse's template extends the base it is given.
    monkeypatch.setattr(
        OrderAdmin, "get_pulse_change_list_base", lambda self: "testapp/base_list.html"
    )
    page = admin_client.get("/admin/testapp/order/").content.decode()
    assert "<!-- add-on list -->" in page
    assert "pa-kpis" in page
