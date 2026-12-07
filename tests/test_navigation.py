"""The sidebar: SIDEBAR hide/order/links, count badges and the language menu."""

import logging

import pytest
from django.contrib.auth.models import Permission

from pulse_admin import navigation
from pulse_admin.templatetags.pulse_admin import pulse_languages
from tests.testapp.admin import CustomerAdmin, OrderAdmin
from tests.testapp.models import Customer, Order


def unresolved(request):
    return Order.objects.count()


def configure(settings, **options):
    settings.PULSE_ADMIN = {"CACHE_TIMEOUT": 0, **options}


def sidebar(client, url="/admin/"):
    response = client.get(url)
    assert response.status_code == 200
    nav = response.content.decode().split('id="nav-sidebar"')[1].split("</nav>")[0]
    return nav


def apps(sidebar_html):
    return [chunk.split('"')[0] for chunk in sidebar_html.split('data-pulse-app="')[1:]]


def test_hide_and_order(admin_client, db, settings):
    assert apps(sidebar(admin_client)) == ["auth", "testapp"]
    configure(
        settings,
        SIDEBAR={"hide": ["testapp.tag", "Auth"], "order": ["testapp", "testapp.order"]},
    )
    nav = sidebar(admin_client)
    assert apps(nav) == ["testapp"]
    assert "model-tag" not in nav
    # Listed models first, the rest keep their place.
    assert nav.index("model-order") < nav.index("model-customer") < nav.index("model-event")


def test_an_app_with_every_model_hidden_is_dropped(admin_client, db, settings):
    configure(settings, SIDEBAR={"hide": ["auth.user", "auth.group"]})
    assert apps(sidebar(admin_client)) == ["testapp"]


def test_badges_from_settings_and_model_admin(admin_client, data, settings, monkeypatch):
    configure(settings, MODEL_BADGES={"testapp.order": "tests.test_navigation.unresolved"})
    monkeypatch.setattr(
        CustomerAdmin, "pulse_badge", lambda self, request: (3, "danger"), raising=False
    )
    nav = sidebar(admin_client)
    assert '<span class="pa-badge pa-badge-neutral">20</span>' in nav
    assert '<span class="pa-badge pa-badge-danger">3</span>' in nav


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0, None),
        (None, None),
        ("", None),
        (5, {"value": 5, "kind": "neutral"}),
        ("new", {"value": "new", "kind": "neutral"}),
        (1000, {"value": "999+", "kind": "neutral"}),
        ((7, "warning"), {"value": 7, "kind": "warning"}),
        ((7, "purple"), {"value": 7, "kind": "neutral"}),
        ([0, "danger"], None),
    ],
)
def test_badge_values(rf, settings, value, expected):
    configure(settings, MODEL_BADGES={"testapp.order": lambda request: value})
    assert navigation.badge({"model": Order}, rf.get("/"), None) == expected


def test_badge_needs_a_model_and_a_request(rf, settings):
    configure(settings, MODEL_BADGES={"testapp.order": lambda request: 1})
    assert navigation.badge({}, rf.get("/"), None) is None
    assert navigation.badge({"model": Order}, None, None) is None
    # Not configured, no site, or a model the site doesn't register.
    assert navigation.badge({"model": Customer}, rf.get("/"), None) is None
    from django.contrib import admin

    assert navigation.badge({"model": Permission}, rf.get("/"), admin.site) is None


def test_a_failing_badge_is_logged_unless_debug(rf, settings, caplog):
    def broken(request):
        raise RuntimeError("boom")

    configure(settings, MODEL_BADGES={"testapp.order": broken})
    with caplog.at_level(logging.ERROR, logger="pulse_admin"):
        assert navigation.badge({"model": Order}, rf.get("/"), None) is None
    assert "Pulse Admin badge for testapp.order failed" in caplog.text
    settings.DEBUG = True
    with pytest.raises(RuntimeError):
        navigation.badge({"model": Order}, rf.get("/"), None)


def test_badges_work_on_a_plain_admin_site(admin_client, data, settings, monkeypatch):
    configure(settings, MODEL_BADGES={"testapp.customer": lambda request: 2})
    monkeypatch.setattr(OrderAdmin, "pulse_badge", lambda self, r: 9, raising=False)
    nav = sidebar(admin_client, "/plain/testapp/tag/")
    assert '<span class="pa-badge pa-badge-neutral">2</span>' in nav


def test_links(admin_client, staff, settings):
    configure(
        settings,
        SIDEBAR={
            "links": [
                {"title": "Docs", "url": "https://example.com/docs", "new_tab": True},
                {"title": "Orders", "url": "admin:testapp_order_changelist", "icon": "cart"},
                {"title": "Missing", "url": "admin:nope"},
                {
                    "title": "Reports",
                    "url": "/reports/",
                    "group": "Tools",
                    "permission": "testapp.view_order",
                },
                {
                    "title": "Both",
                    "url": "/both/",
                    "group": "Tools",
                    "permission": ["testapp.view_order", "testapp.view_customer"],
                },
            ]
        },
    )
    nav = sidebar(admin_client)
    assert apps(nav)[-2:] == ["links-links", "links-tools"]
    assert '<a href="https://example.com/docs" target="_blank" rel="noopener">Docs</a>' in nav
    assert '<a href="/admin/testapp/order/">Orders</a>' in nav
    assert "Missing" not in nav
    assert '<span class="section">Tools</span>' in nav
    assert "Reports" in nav and "Both" in nav
    # The staff user may only view customers.
    admin_client.force_login(staff)
    staff_nav = sidebar(admin_client, "/admin/testapp/customer/")
    assert "links-tools" not in staff_nav
    assert "Docs" in staff_nav


def test_link_defaults(rf, settings):
    configure(
        settings, SIDEBAR={"links": [{"url": "/here/", "group": "!!!"}, {"url": "https://x.test/"}]}
    )
    request = rf.get("/")
    request.user = None
    groups = navigation.links(request)
    assert groups[0] == {
        "name": "!!!",
        "slug": "links-links",
        "links": [{"title": "/here/", "url": "/here/", "icon": "link", "new_tab": False}],
    }
    assert groups[1]["links"][0]["icon"] == "external"


def test_current_link_is_marked(admin_client, db, settings):
    configure(settings, SIDEBAR={"links": [{"title": "Home", "url": "/admin/"}]})
    assert '<a href="/admin/" aria-current="page">Home</a>' in sidebar(admin_client)


def test_language_menu(admin_client, db, settings):
    settings.LANGUAGES = [("en", "English"), ("fr", "French")]
    page = admin_client.get("/admin/").content.decode()
    assert 'action="/i18n/setlang/" method="post" data-pulse-language' in page
    assert '<option value="fr">Français</option>' in page
    assert '<input name="next" type="hidden" value="/admin/">' in page


def test_language_menu_hides(settings):
    settings.LANGUAGES = [("en", "English"), ("fr", "French")]
    assert pulse_languages() == "/i18n/setlang/"
    configure(settings, LANGUAGE_SWITCHER=False)
    assert pulse_languages() is None
    configure(settings)
    settings.USE_I18N = False
    assert pulse_languages() is None
    settings.USE_I18N = True
    settings.LANGUAGES = [("en", "English")]
    assert pulse_languages() is None
    settings.LANGUAGES = [("en", "English"), ("fr", "French")]
    settings.ROOT_URLCONF = "tests.urls_no_i18n"
    assert pulse_languages() is None
