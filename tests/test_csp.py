"""Pulse under a Content-Security-Policy: inline extras only where allowed."""

from types import SimpleNamespace

import django
import pytest
from django.template import Context
from django.test import RequestFactory, override_settings

from pulse_admin import csp
from pulse_admin.templatetags import pulse_admin as tags

CSP_MIDDLEWARE = [*csp.MIDDLEWARE.split(), "django.middleware.common.CommonMiddleware"]
SELF = "'self'"
NONCE = csp.NONCE_SENTINEL


def test_nonce_sources():
    assert csp.nonce(Context({})) == ""
    assert csp.nonce(Context({"csp_nonce": "abc"})) == "abc"
    assert csp.nonce(Context({"request": SimpleNamespace()})) == ""


def test_django_lazy_nonce_is_read_even_before_anything_used_it():
    """Django's LazyNonce is falsy until generated: testing it would always
    leave Pulse's scripts without the nonce on a fresh page."""

    class UnreadNonce:
        def __bool__(self):
            return False

        def __str__(self):
            return "fresh"

    assert csp.nonce(Context({"csp_nonce": UnreadNonce()})) == "fresh"
    # The context processor gives None when the middleware is not installed.
    assert csp.nonce(Context({"csp_nonce": None})) == ""


class LazyNonce:
    """Stands in for django-csp's lazy ``request.csp_nonce``: reading it is
    what puts the nonce in the response header."""

    def __init__(self, request):
        self.request = request

    def __str__(self):
        self.request._csp_nonce = "xyz"
        return "xyz"


def _csp_request(**attrs):
    request = SimpleNamespace(**attrs)
    request.csp_nonce = LazyNonce(request)
    return request


def test_django_csp_nonce_already_generated_is_reused():
    request = _csp_request(_csp_nonce="made")
    assert csp.nonce(Context({"request": request})) == "made"


def test_django_csp_nonce_is_not_forced_into_a_default_policy(settings):
    """django-csp 3 adds a read nonce to default-src by default, which would
    switch off the project's 'unsafe-inline' there: Pulse does not read it."""
    for name in csp._DJANGO_CSP_NONCE_SETTINGS:
        if hasattr(settings, name):
            delattr(settings, name)
    request = _csp_request()
    assert csp.nonce(Context({"request": request})) == ""
    assert not hasattr(request, "_csp_nonce")


@pytest.mark.parametrize("name", ["CONTENT_SECURITY_POLICY", "CSP_INCLUDE_NONCE_IN"])
def test_django_csp_nonce_is_read_where_settings_place_it(settings, name):
    setattr(settings, name, {})
    request = _csp_request()
    assert csp.nonce(Context({"request": request})) == "xyz"
    assert request._csp_nonce == "xyz"


@pytest.mark.parametrize(
    ("policy", "kind", "nonce", "allowed"),
    [
        ({}, "script", "", True),
        ({"default-src": [SELF]}, "script", "", False),
        ({"default-src": [SELF]}, "style", "n", False),
        ({"default-src": [SELF], "script-src": [SELF, "'unsafe-inline'"]}, "script", "", True),
        # script-src-elem wins over script-src for <script> elements.
        ({"script-src": ["'unsafe-inline'"], "script-src-elem": [SELF]}, "script", "", False),
        ({"script-src": [SELF, NONCE]}, "script", "n", True),
        ({"script-src": [SELF, NONCE]}, "script", "", False),
        # A nonce or hash makes browsers ignore 'unsafe-inline'.
        ({"script-src": [NONCE, "'unsafe-inline'"]}, "script", "", False),
        ({"style-src": ["'sha256-abc='", "'unsafe-inline'"]}, "style", "", False),
        ({"style-src": "'self' 'unsafe-inline'"}, "style", "", True),
        ({"style-src": None}, "style", "", False),
        ({"img-src": [SELF]}, "style", "", True),
    ],
)
def test_allows_inline(policy, kind, nonce, allowed):
    with override_settings(MIDDLEWARE=CSP_MIDDLEWARE, SECURE_CSP=policy):
        assert csp.allows_inline(kind, nonce) is allowed


def test_report_only_policies_count():
    with override_settings(
        MIDDLEWARE=CSP_MIDDLEWARE, SECURE_CSP={}, SECURE_CSP_REPORT_ONLY={"default-src": [SELF]}
    ):
        assert csp.allows_inline("script") is False


def test_policy_without_the_middleware_is_not_sent():
    with override_settings(SECURE_CSP={"default-src": [SELF]}):
        assert csp.allows_inline("script") is True


def _config(**context):
    request = RequestFactory().get("/admin/")
    return tags.pulse_config(Context({"request": request, **context}))


def test_strict_policy_drops_inline_extras(settings):
    settings.MIDDLEWARE = CSP_MIDDLEWARE
    settings.SECURE_CSP = {"default-src": [SELF]}
    settings.PULSE_ADMIN = {"BRAND_COLOR": "#0a7"}
    config = _config()
    assert config["prefetch_root"] is None
    assert config["brand_style"] is False and config["brand_script"] is True


def test_nonce_policy_keeps_the_prefetch(settings):
    settings.MIDDLEWARE = CSP_MIDDLEWARE
    settings.SECURE_CSP = {"default-src": [SELF], "script-src": [SELF, NONCE]}
    settings.PULSE_ADMIN = {"BRAND_COLOR": "#0a7"}
    config = _config(csp_nonce="n0nce")
    assert config["nonce"] == "n0nce"
    assert config["prefetch_root"] == "/admin/"
    # style-src falls back to default-src, which has no nonce.
    assert config["brand_style"] is False and config["brand_script"] is True


def test_no_policy_keeps_inline_extras(settings):
    settings.PULSE_ADMIN = {"BRAND_COLOR": "#0a7"}
    config = _config()
    assert config["prefetch_root"] == "/admin/"
    assert config["brand_style"] is True and config["brand_script"] is False


def test_pages_render_the_brand_for_the_policy(admin_client, settings, monkeypatch):
    settings.PULSE_ADMIN = {"BRAND_COLOR": "#0a7", "APPEARANCE_PANEL": False}
    page = admin_client.get("/admin/").content.decode()  # no policy
    assert "html:root{--pa-brand-user:#0a7" in page and "pulse-brand-color" not in page
    assert 'data-prefetch-root="/admin/"' in page and "appearance.js" not in page

    # Stand in for Django 6's middleware with one every version has.
    monkeypatch.setattr(csp, "MIDDLEWARE", "django.middleware.common.CommonMiddleware")
    settings.SECURE_CSP = {"default-src": [SELF]}
    page = admin_client.get("/admin/").content.decode()
    assert '<meta name="pulse-brand-color" content="#0a7" data-on="#111113">' in page
    assert "<style" not in page and "data-prefetch-root" not in page
    # appearance.js applies the colour; the panel is off, so only the colour.
    assert "appearance.js" in page and "data-pulse-site-only" in page


@pytest.mark.skipif(django.VERSION < (6, 0), reason="Django's CSP middleware is new in 6.0")
def test_nonce_from_djangos_context_processor(admin_client, settings):
    settings.MIDDLEWARE = [*settings.MIDDLEWARE, csp.MIDDLEWARE]
    settings.TEMPLATES = [
        {
            **settings.TEMPLATES[0],
            "OPTIONS": {
                "context_processors": [
                    *settings.TEMPLATES[0]["OPTIONS"]["context_processors"],
                    "django.template.context_processors.csp",
                ]
            },
        }
    ]
    settings.SECURE_CSP = {"default-src": [SELF], "script-src": [SELF, NONCE]}
    response = admin_client.get("/admin/")
    nonce = response.headers["Content-Security-Policy"].split("'nonce-")[1].split("'")[0]
    page = response.content.decode()
    assert f'pulse.js?v={tags.asset_version()}" defer nonce="{nonce}"' in page
    assert 'data-prefetch-root="/admin/"' in page
