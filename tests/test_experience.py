"""Appearance, keyboard shortcuts, toasts and conditional fields."""

import json

import pytest
from django.test import override_settings

from pulse_admin.templatetags.pulse_admin import pulse_conditions
from tests.testapp.admin import CustomerAdmin


def page(client, url="/admin/"):
    response = client.get(url)
    assert response.status_code == 200
    return response.content.decode()


def test_defaults(admin_client, db):
    html = page(admin_client)
    assert "pulse_admin/js/appearance.js" in html
    assert 'id="pulse-appearance"' in html
    assert "data-pulse-appearance-open" in html
    assert 'id="pulse-shortcuts"' in html
    assert "data-toasts" in html and "data-shortcuts" in html
    assert "pa-radius-" not in html and "pa-text-large" not in html
    # Superusers get the settings to copy; the swatches carry each preset.
    assert "data-pulse-appearance-settings" in html
    assert 'data-color="#0066d6"' in html


def test_staff_cannot_copy_settings(staff_client):
    html = page(staff_client, "/admin/testapp/customer/")
    assert 'id="pulse-appearance"' in html
    assert "data-pulse-appearance-settings" not in html


def test_everything_can_be_turned_off(admin_client, db, settings):
    settings.PULSE_ADMIN = {
        "CACHE_TIMEOUT": 0,
        "APPEARANCE_PANEL": False,
        "KEYBOARD_SHORTCUTS": False,
        "TOAST_MESSAGES": False,
        "COMMAND_PALETTE": False,
    }
    html = page(admin_client)
    for marker in (
        "appearance.js",
        "pulse-appearance",
        "pulse-shortcuts",
        "data-toasts",
        "data-shortcuts",
    ):
        assert marker not in html
    # Icons are still there for drag handles and toasts.
    assert 'class="pa-sprite"' in html


@pytest.mark.parametrize(
    ("radius", "text", "classes"),
    [
        ("sharp", "large", " pa-radius-sharp pa-text-large"),
        ("round", "default", " pa-radius-round"),
        ("huge", "tiny", ""),
    ],
)
def test_radius_and_text_size(admin_client, db, settings, radius, text, classes):
    settings.PULSE_ADMIN = {"CACHE_TIMEOUT": 0, "RADIUS": radius, "TEXT_SIZE": text}
    html = page(admin_client)
    assert f"pa-theme-indigo{classes}" in html
    assert f'data-site-radius="{radius if classes else "default"}"' in html


def test_conditions_tag():
    class Admin:
        pulse_conditional_fields = {
            "discount": {"plan": ["pro", "team"]},
            "reason": {"is_active": False, "note": None},
            "extra": {"count": 3, "flag": True},
        }

    assert pulse_conditions(Admin) == {
        "discount": {"plan": ["pro", "team"]},
        "reason": {"is_active": ["false"], "note": [""]},
        "extra": {"count": ["3"], "flag": ["true"]},
    }
    assert pulse_conditions(object()) is None


def test_change_form_carries_conditions(admin_client, db, monkeypatch):
    html = page(admin_client, "/admin/testapp/customer/add/")
    assert "pulse-conditions" not in html
    monkeypatch.setattr(
        CustomerAdmin, "pulse_conditional_fields", {"email": {"tier": ["pro"]}}, raising=False
    )
    html = page(admin_client, "/admin/testapp/customer/add/")
    data = html.split('id="pulse-conditions" type="application/json">')[1].split("</script>")[0]
    assert json.loads(data) == {"email": {"tier": ["pro"]}}


def test_integration_styles_load_only_with_an_add_on(admin_client, monkeypatch):
    from django.apps import apps

    from pulse_admin import conf

    href = "pulse_admin/css/pulse-integrations.min.css"
    assert href not in admin_client.get("/admin/").content.decode()
    monkeypatch.setattr(apps, "is_installed", lambda name: name == "reversion")
    assert conf.integration_styles() is True
    assert href in admin_client.get("/admin/").content.decode()
    with override_settings(PULSE_ADMIN={"INTEGRATION_STYLES": False, "CACHE_TIMEOUT": 0}):
        assert conf.integration_styles() is False
