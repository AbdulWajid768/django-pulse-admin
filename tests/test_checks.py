from types import SimpleNamespace

import pytest

from pulse_admin import checks


def ids(messages):
    return [m.id for m in messages]


@pytest.fixture
def app_names(monkeypatch):
    def set_names(*names):
        monkeypatch.setattr(
            checks.apps, "get_app_configs", lambda: [SimpleNamespace(name=n) for n in names]
        )

    return set_names


def test_valid_installation_has_no_messages():
    assert checks.check_installation() == []


def test_wrong_order(app_names):
    app_names("django.contrib.admin", "pulse_admin")
    assert ids(checks.check_installation()) == ["pulse_admin.E001"]


def test_admin_config_without_pulse_app(app_names, monkeypatch):
    app_names("django.contrib.admin")
    fake = SimpleNamespace(INSTALLED_APPS=["pulse_admin.apps.PulseAdminConfig"], PULSE_ADMIN={})
    monkeypatch.setattr(checks, "settings", fake)
    assert ids(checks.check_installation()) == ["pulse_admin.E002"]


def test_settings_problems(settings):
    settings.PULSE_ADMIN = ["nope"]
    assert ids(checks.check_installation()) == ["pulse_admin.E003"]
    settings.PULSE_ADMIN = {"BRAND_COLOUR": "#fff", "BRAND_COLOR": "blue"}
    messages = checks.check_installation()
    assert ids(messages) == ["pulse_admin.W001", "pulse_admin.W002"]
    assert "BRAND_COLOUR" in messages[0].msg
    settings.PULSE_ADMIN = {"BRAND_COLOR": "#123456"}
    assert checks.check_installation() == []
