"""The example project's read-only demo guard (example/demo/readonly.py)."""

import importlib.util
from pathlib import Path

import pytest
from django.test import RequestFactory

PATH = Path(__file__).resolve().parent.parent / "example" / "demo" / "readonly.py"
spec = importlib.util.spec_from_file_location("demo_readonly", PATH)
readonly = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readonly)

LIST = "/admin/testapp/customer/"


def allowed(data, path=LIST):
    request = RequestFactory().post(path, data)
    return readonly.ReadOnlyDemoMiddleware(lambda request: None).allowed(request)


@pytest.mark.parametrize(
    "data, expected",
    [
        ({"action": "export_as_csv", "index": "0"}, True),
        ({"action": ["export_as_csv", "export_as_csv"], "index": "1"}, True),
        # The admin runs the action at "index": every one must be read-only.
        ({"action": ["delete_selected", "export_as_csv"], "index": "0"}, False),
        ({"action": "delete_selected", "index": "0", "post": "yes"}, False),
        # "_save" saves list_editable rows.
        ({"action": "export_as_csv", "_save": "Save"}, False),
        ({}, False),
    ],
)
def test_change_list_posts(data, expected):
    assert allowed(data) is expected


def test_other_views():
    assert allowed({}, "/admin/logout/") is True
    assert allowed({}, "/admin/password_change/") is False
    assert allowed({}, "/nowhere/") is False
