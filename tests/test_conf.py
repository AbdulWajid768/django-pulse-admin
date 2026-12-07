import pytest
from django.test import RequestFactory, override_settings

from pulse_admin import conf
from tests.testapp.models import Customer


def env_callable(request):
    return ("Prod", "danger")


def env_none(request):
    return None


def test_get_default_and_unknown():
    assert conf.get("MAX_KPIS") == 4
    with pytest.raises(KeyError):
        conf.get("NOPE")


@override_settings(PULSE_ADMIN={"MAX_KPIS": 2})
def test_get_user_value():
    assert conf.get("MAX_KPIS") == 2


@override_settings(PULSE_ADMIN=None)
def test_get_with_none_settings():
    assert conf.get("MAX_KPIS") == 4


@pytest.mark.parametrize(
    "value,expected",
    [("#4f46e5", "#4f46e5"), ("#abc", "#abc"), ("red", None), ("#12345g", None), (None, None)],
)
def test_brand_color(value, expected):
    with override_settings(PULSE_ADMIN={"BRAND_COLOR": value}):
        assert conf.brand_color() == expected


@pytest.mark.parametrize(
    "color,expected",
    [("#5b57e6", "#fff"), ("#000", "#fff"), ("#ffd60a", "#111113"), ("#34d399", "#111113")],
)
def test_on_color_picks_the_more_readable_text(color, expected):
    assert conf.on_color(color) == expected


@pytest.mark.parametrize(
    "value,expected",
    [(None, "indigo"), ("ocean", "ocean"), ("graphite", "graphite"), ("pink", "indigo")],
)
def test_theme(value, expected):
    with override_settings(PULSE_ADMIN={} if value is None else {"THEME": value}):
        assert conf.theme() == expected


def test_resolve():
    assert conf.resolve("tests.test_conf.env_callable") is env_callable
    assert conf.resolve(env_callable) is env_callable
    assert conf.resolve("plain") == "plain"


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, None),
        ("Staging", ("Staging", "warning")),
        ("v2.1", ("v2.1", "warning")),
        (("QA", "info"), ("QA", "info")),
        (("QA", "weird"), ("QA", "neutral")),
        ("tests.test_conf.env_callable", ("Prod", "danger")),
        ("tests.test_conf.env_none", None),
        (env_callable, ("Prod", "danger")),
    ],
)
def test_environment(value, expected):
    request = RequestFactory().get("/")
    with override_settings(PULSE_ADMIN={"ENVIRONMENT": value}):
        assert conf.environment(request) == expected


def test_ranges_and_defaults():
    assert conf.ranges() == [7, 30, 90, 365]
    assert conf.default_range() == 30
    with override_settings(PULSE_ADMIN={"DASHBOARD_RANGES": ["x", None, 0, 14, 14, "60"]}):
        assert conf.ranges() == [14, 60]
        assert conf.default_range() == 60  # 30 is not offered -> second option
    with override_settings(PULSE_ADMIN={"DASHBOARD_RANGES": []}):
        assert conf.ranges() == [30]
        assert conf.default_range() == 30
    with override_settings(PULSE_ADMIN={"DASHBOARD_RANGES": [5]}):
        assert conf.default_range() == 5


def test_selected_range():
    rf = RequestFactory()
    assert conf.selected_range(rf.get("/", {"range": "90"})) == 90
    assert conf.selected_range(rf.get("/", {"range": "13"})) == 30
    assert conf.selected_range(rf.get("/", {"range": "abc"})) == 30
    assert conf.selected_range(rf.get("/")) == 30


def test_model_key_and_exclusion():
    assert conf.model_key(Customer) == "testapp.customer"
    assert not conf.is_excluded(Customer)
    with override_settings(PULSE_ADMIN={"EXCLUDE_FROM_ANALYTICS": ["TestApp"]}):
        assert conf.is_excluded(Customer)
    with override_settings(PULSE_ADMIN={"EXCLUDE_FROM_ANALYTICS": ["testapp.customer"]}):
        assert conf.is_excluded(Customer)
