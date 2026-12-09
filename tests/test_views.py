import csv
import io

import pytest
from django.contrib import admin
from django.contrib.auth.models import Permission
from django.core.exceptions import FieldError
from django.test import override_settings
from django.urls import reverse

from tests.testapp.admin import CustomerAdmin, EventAdmin, OrderAdmin
from tests.testapp.models import Customer, Order


def html(response):
    assert response.status_code == 200, response.status_code
    return response.content.decode()


# -- dashboard ---------------------------------------------------------------


@pytest.mark.django_db
def test_dashboard_requires_login(client):
    response = client.get("/admin/")
    assert response.status_code == 302 and "/admin/login/" in response["Location"]


@pytest.mark.django_db
def test_dashboard(admin_client, data):
    page = html(admin_client.get("/admin/", {"range": "7"}))
    assert "Welcome back, Ada" in page
    assert 'aria-current="true" class="is-active"' in page
    assert "pa-dashboard" in page and "pulse.min.css?v=" in page and "pulse.js?v=" in page
    assert "pa-theme-indigo" in page
    assert 'id="pulse-palette-data"' in page and "pa-i-users" in page


@pytest.mark.django_db
def test_default_logo_is_the_pulse_mark_with_a_favicon(admin_client):
    page = html(admin_client.get("/admin/"))
    assert "pa-logo-pulse" in page and '<svg viewBox="0 0 32 32"' in page
    assert '<link rel="icon" href="/static/pulse_admin/img/pulse-mark.svg">' in page


@pytest.mark.django_db
@override_settings(PULSE_ADMIN={"LOGO": "monogram", "LOGO_DARK": "img/dark.svg", "FAVICON": False})
def test_monogram_logo_without_favicon(admin_client):
    page = html(admin_client.get("/admin/"))
    assert "pa-logo-mark" in page and "pa-logo-pulse" not in page
    assert "img/dark.svg" not in page and 'rel="icon"' not in page


@pytest.mark.django_db
@override_settings(
    PULSE_ADMIN={
        "LOGO": "img/wordmark.svg",
        "LOGO_DARK": "https://cdn.example.com/wordmark-dark.svg",
        "FAVICON": "img/favicon.png",
    }
)
def test_logo_with_dark_variant_and_custom_favicon(admin_client):
    page = html(admin_client.get("/admin/"))
    assert (
        'src="/static/img/wordmark.svg" alt="" class="pa-logo pa-logo-image pa-logo-light"' in page
    )
    assert (
        'src="https://cdn.example.com/wordmark-dark.svg" alt="" class="pa-logo pa-logo-image pa-logo-dark"'
        in page
    )
    assert '<link rel="icon" href="/static/img/favicon.png">' in page


@pytest.mark.django_db
@override_settings(PULSE_ADMIN={"THEME": "graphite"})
def test_theme_preset_class(admin_client):
    assert "pulse pa-theme-graphite" in html(admin_client.get("/admin/"))


@pytest.mark.django_db
def test_hover_prefetch_is_on_by_default_and_off_in_popups(admin_client):
    assert 'data-prefetch-root="/admin/"' in html(admin_client.get("/admin/"))
    popup = html(admin_client.get("/admin/testapp/customer/", {"_popup": "1"}))
    assert "data-prefetch-root" not in popup
    with override_settings(PULSE_ADMIN={"PREFETCH": False}):
        assert "data-prefetch-root" not in html(admin_client.get("/admin/"))


@pytest.mark.django_db
def test_dashboard_for_limited_staff(staff_client, data):
    page = html(staff_client.get("/admin/"))
    assert "Customers" in page and "Orders" not in page
    assert "Most active staff" not in page


@pytest.mark.django_db
@override_settings(PULSE_ADMIN={"DASHBOARD_WIDGETS": []})
def test_dashboard_without_widgets(admin_client):
    assert "No widgets are configured" in html(admin_client.get("/admin/"))


@pytest.mark.django_db
@override_settings(
    PULSE_ADMIN={
        "SITE_HEADER": "Acme",
        "SITE_TITLE": "Acme admin",
        "INDEX_TITLE": "Overview",
        "BRAND_COLOR": "#ff0066",
        "ENVIRONMENT": ("Production", "danger"),
        "LOGO": "img/logo.svg",
        "COMMAND_PALETTE": False,
    }
)
def test_branding_settings(admin_client):
    page = html(admin_client.get("/admin/"))
    assert "<title>Overview | Acme admin</title>" in page
    assert "--pa-brand-user:#ff0066;--pa-on-brand-user:#111113" in page
    assert "pa-env-danger" in page and "Production" in page
    assert 'src="/static/img/logo.svg"' in page
    assert "pulse-palette" not in page and "data-pulse-palette-open" not in page


@pytest.mark.django_db
@override_settings(
    PULSE_ADMIN={"LOGO": "https://cdn.example.com/logo.png", "BRAND_COLOR": "javascript:alert(1)"}
)
def test_absolute_logo_and_unsafe_colour(admin_client):
    page = html(admin_client.get("/admin/"))
    assert 'src="https://cdn.example.com/logo.png"' in page
    assert "--pa-brand-user" not in page


def test_site_branding_attributes_and_setters():
    site = type(admin.site._wrapped if hasattr(admin.site, "_wrapped") else admin.site)(name="x")
    assert str(site.index_title) == "Dashboard"
    assert str(site.site_header) == "Django administration"
    site.site_title = "T"
    site.site_header = "H"
    site.index_title = "I"
    assert (site.site_title, site.site_header, site.index_title) == ("T", "H", "I")
    with override_settings(PULSE_ADMIN={"SITE_TITLE": "S"}):
        assert site.site_title == "S"


def test_site_without_csv_export():
    from pulse_admin.sites import PulseAdminSite

    class NoExport(PulseAdminSite):
        enable_csv_export = False

    assert "export_as_csv" not in dict(NoExport(name="no").actions)
    assert "export_as_csv" in dict(PulseAdminSite(name="yes").actions)


# -- login / standard pages --------------------------------------------------


@pytest.mark.django_db
def test_login_page_is_skinned(client):
    page = html(client.get("/admin/login/"))
    assert "pa-logo-mark" in page and "pulse.min.css" in page and "theme-toggle" in page


@pytest.mark.django_db
def test_change_form_and_app_index(admin_client, data):
    customer = data["customers"][0]
    page = html(admin_client.get(f"/admin/testapp/customer/{customer.pk}/change/"))
    assert "pa-user-menu" in page and "submit-row" in page
    page = html(admin_client.get("/admin/testapp/"))
    assert "pa-side-app" in page and "current-app" in page


@pytest.mark.django_db
def test_password_change_and_history(admin_client, data):
    html(admin_client.get("/admin/password_change/"))
    html(admin_client.get(f"/admin/testapp/customer/{data['customers'][0].pk}/history/"))


# -- change list -------------------------------------------------------------


@pytest.mark.django_db
def test_changelist_kpis_chips_and_tools(admin_client, data):
    page = html(
        admin_client.get("/admin/testapp/customer/", {"tier__exact": "pro", "q": "Customer"})
    )
    assert "pa-kpis-compact" in page
    assert "Matching filters" in page and "New in last 30 days" in page
    assert "pa-chip" in page and "Tier:" in page and "Pro" in page and "Search:" in page
    assert "Clear all" in page
    assert reverse("admin:pulse_insights", args=["testapp", "customer"]) in page
    assert "Export selected to CSV" in page


@pytest.mark.django_db
def test_changelist_chip_remove_links(admin_client, data):
    response = admin_client.get(
        "/admin/testapp/order/",
        {"status__exact": "paid", "customer__id__exact": data["customers"][0].pk},
    )
    chips = response.context["cl"]
    from pulse_admin.templatetags.pulse_admin import pulse_filter_chips

    found = pulse_filter_chips(chips)
    assert [c["title"] for c in found] == ["Status", "Customer"]
    assert "status__exact" not in found[0]["remove_url"]
    assert "customer__id__exact" in found[0]["remove_url"]
    assert found[1]["value"] == "Customer 0"


@pytest.mark.django_db
def test_changelist_without_full_count(admin_client, data, monkeypatch):
    monkeypatch.setattr(CustomerAdmin, "show_full_result_count", False)
    page = html(admin_client.get("/admin/testapp/customer/"))
    assert "Matching filters" in page and ">Total<" not in page


@pytest.mark.django_db
def test_changelist_kpis_disabled(admin_client, data, monkeypatch):
    monkeypatch.setattr(CustomerAdmin, "pulse_show_kpis", False)
    assert "pa-kpis-compact" not in html(admin_client.get("/admin/testapp/customer/"))


@pytest.mark.django_db
def test_changelist_model_without_date_field(admin_client, data):
    page = html(admin_client.get("/admin/auth/group/"))
    assert "pa-kpis-compact" not in page  # GroupAdmin is a plain ModelAdmin
    page = html(admin_client.get("/admin/auth/user/"))
    assert "New in last 30 days" in page  # date_joined is detected


@pytest.mark.django_db
def test_changelist_popup_has_no_insights(admin_client, data):
    page = html(admin_client.get("/admin/testapp/customer/", {"_popup": "1"}))
    assert "pa-tool-insights" not in page


@pytest.mark.django_db
def test_pagination_controls(admin_client, data, monkeypatch):
    monkeypatch.setattr(OrderAdmin, "list_per_page", 5)
    page = html(admin_client.get("/admin/testapp/order/", {"p": 2, "o": "1"}))
    assert "<strong>6–10</strong> of <strong>20</strong> orders" in page
    assert 'aria-label="First page"' in page and 'rel="prev"' in page and 'rel="next"' in page
    assert 'href="?o=1&amp;p=4"' in page  # the last page keeps the ordering
    assert 'max="4" value="2" data-pulse-page-jump' in page
    assert 'class="showall"' in page

    first = html(admin_client.get("/admin/testapp/order/"))
    assert '<span class="pa-page-step" aria-disabled="true" aria-label="Previous page">' in first
    last = html(admin_client.get("/admin/testapp/order/", {"p": 4}))
    assert (
        '<span class="pa-page-step pa-page-last" aria-disabled="true" aria-label="Last page">'
        in last
    )

    everything = html(admin_client.get("/admin/testapp/order/", {"all": ""}))
    assert "<strong>20</strong> orders" in everything and "pa-page-controls" not in everything


@pytest.mark.django_db
def test_pagination_counts_on_a_single_page(admin_client, data):
    one = html(admin_client.get("/admin/testapp/order/", {"q": "ORD-1007"}))
    assert "<strong>1</strong> order<" in one and "pa-page-controls" not in one
    none = html(admin_client.get("/admin/testapp/order/", {"q": "nothing-matches"}))
    assert "<strong>0</strong> orders" in none


@pytest.mark.django_db
def test_changelist_invalid_filter_redirects(admin_client, data):
    response = admin_client.get("/admin/testapp/customer/", {"bogus": "1"})
    assert response.status_code == 302  # Django's ?e=1 redirect, KPIs skipped


@pytest.mark.django_db
def test_plain_site_gets_skin_only(admin_client, data):
    page = html(admin_client.get("/plain/"))
    assert "pulse.min.css" in page and "pa-kpi" not in page
    assert 'data-search-url=""' in page
    page = html(admin_client.get("/plain/testapp/customer/"))
    assert "pa-tool-insights" not in page and "pa-kpis-compact" in page
    assert "Export selected to CSV" not in page


# -- search ------------------------------------------------------------------


@pytest.mark.django_db
def test_search_requires_staff(client, data):
    assert client.get("/admin/pulse-admin/search/", {"q": "cust"}).status_code == 302


@pytest.mark.django_db
def test_search(admin_client, data):
    data_ = admin_client.get("/admin/pulse-admin/search/", {"q": "customer 1"}).json()
    titles = {g["title"] for g in data_["groups"]}
    assert "Customers" in titles and "Orders" in titles  # orders via customer__name
    customers = next(g for g in data_["groups"] if g["title"] == "Customers")
    assert customers["url"].endswith("?q=customer+1")
    assert len(customers["items"]) <= 5
    assert customers["items"][0]["url"].startswith("/admin/testapp/customer/")
    models = admin_client.get("/admin/pulse-admin/search/", {"q": "orde"}).json()["models"]
    assert [m["title"] for m in models] == ["Orders"]


@pytest.mark.django_db
def test_search_quotes_primary_keys_in_change_links(admin_client, monkeypatch):
    """A string primary key with "/" or "_" must be quote()d as the admin does,
    or the link opens the wrong object or a 404."""
    from tests.testapp.admin import TagAdmin
    from tests.testapp.models import Tag

    class Found(list):
        ordered = True

    monkeypatch.setattr(
        TagAdmin,
        "get_search_results",
        lambda self, request, queryset, term: (Found([Tag(pk="a/b_c", name="tagged")]), False),
    )
    groups = admin_client.get("/admin/pulse-admin/search/", {"q": "tagged"}).json()["groups"]
    tags = next(g for g in groups if g["title"] == "Tags")
    assert tags["items"] == [{"title": "tagged", "url": "/admin/testapp/tag/a_2Fb_5Fc/change/"}]


@pytest.mark.django_db
def test_search_short_query(admin_client):
    assert admin_client.get("/admin/pulse-admin/search/", {"q": "a"}).json() == {
        "query": "a",
        "models": [],
        "groups": [],
    }
    assert admin_client.get("/admin/pulse-admin/search/").json()["query"] == ""


@pytest.mark.django_db
def test_search_respects_permissions_and_querysets(staff_client, staff, data):
    staff.user_permissions.add(Permission.objects.get(codename="view_event"))
    result = staff_client.get("/admin/pulse-admin/search/", {"q": "Launch"}).json()
    assert result["groups"] == []  # event exists but belongs to another owner
    result = staff_client.get("/admin/pulse-admin/search/", {"q": "Order"}).json()
    assert result["models"] == [] and result["groups"] == []


@pytest.mark.django_db
def test_search_handles_duplicates_errors_and_limits(admin_client, data, monkeypatch, settings):
    def dupes(self, request, queryset, term):
        return queryset.filter(name__icontains=term), True

    monkeypatch.setattr(CustomerAdmin, "get_search_results", dupes)
    result = admin_client.get("/admin/pulse-admin/search/", {"q": "Customer"}).json()
    assert len(next(g for g in result["groups"] if g["title"] == "Customers")["items"]) == 5

    def broken(self, request, queryset, term):
        raise FieldError("bad lookup")

    monkeypatch.setattr(CustomerAdmin, "get_search_results", broken)
    result = admin_client.get("/admin/pulse-admin/search/", {"q": "Customer"}).json()
    assert "Customers" not in {g["title"] for g in result["groups"]}

    monkeypatch.undo()
    import pulse_admin.search as search

    monkeypatch.setattr(search, "MAX_TOTAL_RESULTS", 3)
    result = admin_client.get("/admin/pulse-admin/search/", {"q": "Customer"}).json()
    assert sum(len(g["items"]) for g in result["groups"]) == 3


@pytest.mark.django_db
def test_search_url_helper_handles_missing_routes():
    from pulse_admin.search import _url

    assert _url(admin.site, Customer._meta, "nonexistent") is None


@pytest.mark.django_db
def test_search_group_without_changelist_url(admin_client, data, monkeypatch):
    import pulse_admin.search as search

    real = search._url
    monkeypatch.setattr(
        search,
        "_url",
        lambda site, opts, view, *a: None if view == "changelist" else real(site, opts, view, *a),
    )
    result = admin_client.get("/admin/pulse-admin/search/", {"q": "Customer"}).json()
    assert all(g["url"] is None for g in result["groups"])


# -- insights ----------------------------------------------------------------


@pytest.mark.django_db
def test_insights(admin_client, data):
    page = html(admin_client.get("/admin/pulse-admin/insights/testapp/customer/", {"range": "90"}))
    assert "Customers insights" in page
    assert "By Tier" in page and "By Is active" in page
    assert "Average per week" in page and "pa-chart-line" in page


@pytest.mark.django_db
def test_insights_model_without_date(admin_client, data):
    page = html(admin_client.get("/admin/pulse-admin/insights/testapp/tag/"))
    assert "no creation date field" in page and "pa-chart-line" not in page


@pytest.mark.django_db
def test_insights_single_breakdown(admin_client, data):
    page = html(admin_client.get("/admin/pulse-admin/insights/testapp/event/"))
    assert "pa-span-6" in page and "By Owner" in page


@pytest.mark.django_db
def test_insights_404s(admin_client, staff_client, data):
    assert admin_client.get("/admin/pulse-admin/insights/testapp/nope/").status_code == 404
    assert staff_client.get("/admin/pulse-admin/insights/testapp/order/").status_code == 404
    assert staff_client.get("/admin/pulse-admin/insights/testapp/customer/").status_code == 200


# -- CSV export --------------------------------------------------------------


def export(client, url, pks):
    response = client.post(
        url, {"action": "export_as_csv", "_selected_action": [str(pk) for pk in pks]}
    )
    assert response.status_code == 200, response.content[:500]
    body = b"".join(response.streaming_content).decode("utf-8")
    return response, list(csv.reader(io.StringIO(body.lstrip("﻿")))), body


@pytest.mark.django_db
def test_csv_export(admin_client, data):
    orders = list(Order.objects.order_by("pk")[:2])
    response, rows, body = export(admin_client, "/admin/testapp/order/", [o.pk for o in orders])
    assert response["Content-Type"].startswith("text/csv")
    assert 'filename="orders-' in response["Content-Disposition"]
    assert body.startswith("﻿")
    assert rows[0] == ["Reference", "Customer", "Status", "Total", "Placed on", "Shouty"]
    # rows follow the change list ordering (newest first)
    assert [r[0] for r in rows[1:]] == ["ORD-1001", "ORD-1000"]
    first = rows[2]
    assert first[1] == "Customer 0" and first[2] == "New" and first[5] == "ORD-1000"
    assert len(rows) == 3


@pytest.mark.django_db
def test_csv_export_custom_fields_and_missing_values(admin_client, data):
    from tests.testapp.models import Event

    pks = list(Event.objects.values_list("pk", flat=True))
    _, rows, _ = export(admin_client, "/admin/testapp/event/", pks)
    assert rows[0] == ["Title", "Timestamp", "Owner", "Missing"]
    assert {r[2] for r in rows[1:]} == {"root", ""}
    assert all(r[3] == "" for r in rows[1:])


@pytest.mark.django_db
@override_settings(PULSE_ADMIN={"CSV_EXPORT_MAX_ROWS": 1})
def test_csv_export_row_limit(admin_client, data):
    pks = list(Customer.objects.values_list("pk", flat=True))
    _, rows, _ = export(admin_client, "/admin/testapp/customer/", pks)
    assert len(rows) == 2


@pytest.mark.django_db
def test_csv_export_requires_view_permission(client, data):
    from django.contrib.auth.models import User

    user = User.objects.create_user("nope", password="pw", is_staff=True)
    client.force_login(user)
    response = client.post(
        "/admin/testapp/customer/", {"action": "export_as_csv", "_selected_action": ["1"]}
    )
    assert response.status_code == 403


def test_safe_cell():
    import datetime as dt

    from pulse_admin.actions import safe_cell

    assert safe_cell(None) == ""
    assert safe_cell(True) == "true" and safe_cell(False) == "false"
    assert safe_cell(dt.date(2026, 1, 2)) == "2026-01-02"
    assert safe_cell("=1+1") == "'=1+1"
    assert safe_cell("@cmd") == "'@cmd"
    assert safe_cell("-12.5") == "-12.5"
    assert safe_cell("-abc") == "'-abc"
    assert safe_cell(42) == "42"


@pytest.mark.django_db
def test_safe_cell_model_instance(data):
    from pulse_admin.actions import safe_cell

    assert safe_cell(data["customers"][0]) == "Customer 0"


def test_export_fields_fallback():
    from pulse_admin.actions import export_fields

    class Dummy:
        def get_list_display(self, request):
            return ["action_checkbox"]

    assert export_fields(Dummy(), None) == ["__str__"]
    assert export_fields(EventAdmin(Customer, admin.site), None)[0] == "title"


@pytest.mark.django_db
@override_settings(PULSE_ADMIN={"CACHE_TIMEOUT": 60})
def test_pages_work_when_get_queryset_is_empty(admin_client, data, monkeypatch):
    monkeypatch.setattr(
        CustomerAdmin, "get_queryset", lambda self, request: Customer.objects.none()
    )
    assert "pa-kpi" in html(admin_client.get("/admin/"))
    assert "Customers insights" in html(
        admin_client.get("/admin/pulse-admin/insights/testapp/customer/")
    )
    assert "pa-kpis-compact" in html(admin_client.get("/admin/testapp/customer/"))


@pytest.mark.django_db
def test_project_base_site_can_extend_pulse_and_theme_it(admin_client, settings, tmp_path):
    (tmp_path / "admin").mkdir()
    (tmp_path / "admin" / "base_site.html").write_text(
        '{% extends "pulse_admin/base_site.html" %}'
        '{% block pulse_extrastyle %}<link rel="stylesheet" href="/my-theme.css">{% endblock %}'
    )
    settings.TEMPLATES = [{**settings.TEMPLATES[0], "DIRS": [str(tmp_path)]}]
    page = html(admin_client.get("/admin/"))
    assert "pa-dashboard" in page and "pa-logo-mark" in page
    assert page.index("pulse.min.css") < page.index("/my-theme.css")
