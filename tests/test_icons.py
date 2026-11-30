from django.test import override_settings

from pulse_admin import icons


def test_svg():
    out = icons.svg("cart", size=12)
    assert 'width="12"' in out and 'aria-hidden="true"' in out and "<path" in out
    assert icons.svg("does-not-exist") == icons.svg("table")
    labelled = icons.svg("cart", label='Cart "x"')
    assert 'role="img"' in labelled and "&quot;x&quot;" in labelled


def test_name_for_model_heuristics():
    assert icons.name_for_model("auth", "user") == "users"
    assert icons.name_for_model("auth", "group") == "shield"
    assert icons.name_for_model("shop", "OrderItem") == "cart"
    assert icons.name_for_model("blog", "post") == "file"
    assert icons.name_for_model("catalog", "widget") == "table"
    assert icons.name_for_model("catalog") == "box"
    assert icons.name_for_model("misc") == "folder"
    assert icons.name_for_model("misc", "thing") == "table"
    assert icons.name_for_model(None) == "folder"


@override_settings(PULSE_ADMIN={"MODEL_ICONS": {"Shop.Order": "truck", "billing": "card"}})
def test_name_for_model_configured():
    assert icons.name_for_model("shop", "order") == "truck"
    assert icons.name_for_model("billing", "anything") == "card"
    assert icons.name_for_model("billing") == "card"


def test_all_icons_are_well_formed():
    for name, body in icons.ICONS.items():
        assert body.count("<") == body.count("/>"), name
