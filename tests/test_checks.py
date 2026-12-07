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
    settings.PULSE_ADMIN = {"BRAND_COLOR": "#123456", "THEME": "emerald"}
    assert checks.check_installation() == []
    settings.PULSE_ADMIN = {"THEME": "pink"}
    messages = checks.check_installation()
    assert ids(messages) == ["pulse_admin.W004"]
    assert "graphite" in messages[0].hint


def project_templates(settings, tmp_path, source):
    (tmp_path / "admin").mkdir()
    (tmp_path / "admin" / "base_site.html").write_text(source)
    settings.TEMPLATES = [{**settings.TEMPLATES[0], "DIRS": [str(tmp_path)]}]


def test_pulse_base_template_passes():
    assert checks.check_base_template() == []


def test_project_base_template_that_drops_pulse(settings, tmp_path):
    project_templates(settings, tmp_path, '{% extends "admin/base.html" %}')
    messages = checks.check_base_template()
    assert ids(messages) == ["pulse_admin.W003"]
    assert "pulse_admin/base_site.html" in messages[0].hint


@pytest.mark.parametrize(
    "source",
    [
        '{% extends "pulse_admin/base_site.html" %}{% block branding %}x{% endblock %}',
        "{% extends 'admin/base_site.html' %}{% load i18n %}",
    ],
)
def test_project_base_template_that_keeps_pulse(settings, tmp_path, source):
    project_templates(settings, tmp_path, source)
    assert checks.check_base_template() == []


def test_broken_project_base_template_is_left_to_rendering(settings, tmp_path):
    project_templates(settings, tmp_path, "{% load i18n %}{% extends 'admin/base.html' %}")
    assert checks.check_base_template() == []


def test_base_template_missing_or_from_another_engine(monkeypatch):
    def missing(name):
        raise checks.TemplateDoesNotExist(name)

    monkeypatch.setattr(checks, "get_template", missing)
    assert checks.check_base_template() == []
    monkeypatch.setattr(checks, "get_template", lambda name: SimpleNamespace(template=None))
    assert checks.check_base_template() == []
