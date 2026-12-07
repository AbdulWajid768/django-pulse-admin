"""Related objects open in an in-page dialog: popups may be framed by the
admin, and the page tells pulse.js when that is possible."""

import pytest
from django.template import Context
from django.test import override_settings

from pulse_admin.templatetags.pulse_admin import _frames_allowed

CLICKJACKING = "django.middleware.clickjacking.XFrameOptionsMiddleware"


@pytest.fixture
def framed_settings(settings):
    settings.MIDDLEWARE = [*settings.MIDDLEWARE, CLICKJACKING]
    return settings


def test_popups_can_be_framed_by_the_admin(admin_client, data, framed_settings):
    popup = admin_client.get("/admin/testapp/customer/add/?_to_field=id&_popup=1")
    assert popup.status_code == 200
    assert popup["X-Frame-Options"] == "SAMEORIGIN"
    page = admin_client.get("/admin/testapp/customer/add/")
    assert page["X-Frame-Options"] == "DENY"


def test_popup_post_response_can_be_framed(admin_client, db, framed_settings):
    response = admin_client.post(
        "/admin/testapp/customer/add/",
        {"name": "Framed", "email": "f@example.com", "tier": "free", "_popup": "1"},
    )
    assert response.status_code == 200
    assert response["X-Frame-Options"] == "SAMEORIGIN"
    page = response.content.decode()
    assert "pulse_admin/js/frame.js" in page
    assert page.index("frame.js") < page.index("popup_response.js")


def test_modals_can_be_turned_off(admin_client, data, framed_settings):
    framed_settings.PULSE_ADMIN = {"CACHE_TIMEOUT": 0, "RELATED_MODALS": False}
    popup = admin_client.get("/admin/testapp/customer/add/?_popup=1")
    assert popup["X-Frame-Options"] == "DENY"
    page = admin_client.get("/admin/testapp/order/add/").content.decode()
    assert "data-related-modals" not in page


def test_page_announces_modals_except_in_popups(admin_client, data):
    page = admin_client.get("/admin/testapp/order/add/").content.decode()
    assert 'data-related-modals data-close="Close"' in page
    popup = admin_client.get("/admin/testapp/order/add/?_popup=1").content.decode()
    assert "data-related-modals" not in popup


def test_frames_allowed_outside_a_pulse_site(settings):
    assert _frames_allowed(Context({"pulse_admin_site": object()})) is True
    plain = Context({})
    assert _frames_allowed(plain) is True  # no clickjacking middleware
    settings.MIDDLEWARE = [*settings.MIDDLEWARE, CLICKJACKING]
    assert _frames_allowed(plain) is False  # DENY by default
    with override_settings(X_FRAME_OPTIONS="sameorigin"):
        assert _frames_allowed(plain) is True


def test_pulse_tabs_marks_the_form(admin_client, db, monkeypatch):
    from tests.testapp.admin import CustomerAdmin

    page = admin_client.get("/admin/testapp/customer/add/").content.decode()
    assert "data-pulse-tabs-all" not in page
    assert 'data-tab-general="General"' in page
    monkeypatch.setattr(CustomerAdmin, "pulse_tabs", True, raising=False)
    page = admin_client.get("/admin/testapp/customer/add/").content.decode()
    assert "<span hidden data-pulse-tabs-all></span>" in page
