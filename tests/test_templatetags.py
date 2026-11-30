import json
from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.template import Context, Template
from django.test import RequestFactory, override_settings

from pulse_admin.templatetags import pulse_admin as tags


def render(source, **context):
    return Template("{% load pulse_admin %}" + source).render(Context(context))


def test_pulse_config_without_request_and_caching():
    config = tags.pulse_config(Context({}))
    assert config["search_url"] == "/admin/pulse-admin/search/"  # default namespace
    assert config["environment"] is None
    request = RequestFactory().get("/")
    request.current_app = "admin"
    first = tags.pulse_config(Context({"request": request}))
    assert first["search_url"] == "/admin/pulse-admin/search/"
    assert tags.pulse_config(Context({"request": request})) is first


@override_settings(PULSE_ADMIN={"LOGO": "/media/logo.png"})
def test_pulse_config_root_relative_logo():
    assert tags.pulse_config(Context({}))["logo"] == "/media/logo.png"


def test_pulse_config_unknown_namespace():
    request = RequestFactory().get("/")
    request.current_app = "plain"
    assert tags.pulse_config(Context({"request": request}))["search_url"] is None


def test_icon_tags():
    out = render('{% pulse_icon "users" 20 label="People" css_class="x" %}')
    assert 'width="20"' in out and 'aria-label="People"' in out and 'class="pa-icon x"' in out
    assert "aria-hidden" in render('{% pulse_model_icon "shop" "Order" %}')
    sprite = render("{% pulse_icon_sprite %}")
    assert sprite.count("<symbol") == len(tags.icons.ICONS) and "pa-i-users" in sprite


def test_palette_items():
    apps = [
        {
            "name": "Shop",
            "app_label": "shop",
            "models": [
                {
                    "name": "Orders",
                    "object_name": "Order",
                    "admin_url": "/o/",
                    "add_url": "/o/add/",
                },
                {"name": "Logs", "object_name": "Log", "admin_url": None, "add_url": None},
            ],
        }
    ]
    items = tags.pulse_palette_items(apps)
    assert items == [
        {"title": "Orders", "subtitle": "Shop", "url": "/o/", "icon": "cart", "kind": "model"},
        {
            "title": "Add orders",
            "subtitle": "Shop",
            "url": "/o/add/",
            "icon": "plus",
            "kind": "action",
        },
    ]
    assert tags.pulse_palette_items(None) == []
    json.dumps(items)


def test_filter_chips_edge_cases():
    assert tags.pulse_filter_chips(None) == []

    class Spec:
        title = "flag"

        def expected_parameters(self):
            return ["flag", None]

        def choices(self, cl):
            return [{"display": "All", "selected": False}]

    cl = SimpleNamespace(
        get_filters_params=lambda: {"flag": ["a", "b"]},
        filter_specs=[Spec()],
        query="",
        get_query_string=lambda remove=None: "?",
    )
    chips = tags.pulse_filter_chips(cl)
    assert chips == [{"title": "Flag", "value": "a, b", "remove_url": "?"}]
    cl.get_filters_params = lambda: {"flag": "x"}
    assert tags.pulse_filter_chips(cl)[0]["value"] == "x"


def test_range_url_preserves_params():
    request = RequestFactory().get("/admin/", {"range": "7", "x": "1"})
    out = tags.pulse_range_url({"request": request}, 90)
    assert out in ("?range=90&x=1", "?x=1&range=90")


def test_compact_filter():
    assert render("{{ v|pulse_compact }}", v=12900) == "12.9K"


@pytest.mark.django_db
def test_initials():
    assert tags.pulse_initials(User(username="x", first_name="Ada", last_name="Lovelace")) == "AL"
    assert tags.pulse_initials(User(username="jane.doe")) == "JD"
    assert tags.pulse_initials(User(username="root")) == "RO"
    assert tags.pulse_initials(User(username="   ")) == "?"
    assert tags.pulse_initials("plain_name") == "PN"
    assert tags.pulse_initials(AnonymousUser()) == "?"
