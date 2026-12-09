"""Content-Security-Policy awareness.

Pulse's pages load only external scripts and stylesheets, which a policy
allows with ``'self'``. Two optional extras are inline: the Speculation Rules
that prefetch admin pages, and the ``<style>`` that applies ``BRAND_COLOR``.
They carry the page's nonce when there is one; when Django's own policy
(``SECURE_CSP``, Django 6.0+) would block them anyway, Pulse leaves the
prefetch out and applies the colour from ``appearance.js`` instead, so the
browser has nothing to refuse.
"""

from __future__ import annotations

from django.conf import settings

#: The value of ``django.utils.csp.CSP.NONCE``, spelled out so this module
#: imports on Django versions without ``django.utils.csp``.
NONCE_SENTINEL = "<CSP_NONCE_SENTINEL>"
MIDDLEWARE = "django.middleware.csp.ContentSecurityPolicyMiddleware"
_NONCE_OR_HASH = ("'nonce-", "'sha256-", "'sha384-", "'sha512-")


#: Settings that show a project chose how django-csp places its nonce: the
#: django-csp 4 policies (only directives listing ``csp.constants.NONCE`` get
#: it) and an explicit django-csp 3 ``CSP_INCLUDE_NONCE_IN``.
_DJANGO_CSP_NONCE_SETTINGS = (
    "CONTENT_SECURITY_POLICY",
    "CONTENT_SECURITY_POLICY_REPORT_ONLY",
    "CSP_INCLUDE_NONCE_IN",
)


def nonce(context) -> str:
    """The page's CSP nonce: ``csp_nonce`` from Django's ``csp`` context
    processor, else django-csp's ``request.csp_nonce``; ``""`` if neither.

    Django's ``LazyNonce`` is falsy until something reads it, so it is read
    here rather than tested: Django puts it only in directives that list
    ``CSP.NONCE``, so reading it never changes a policy that has no use for it.
    """
    value = context.get("csp_nonce")
    if value is not None and str(value):
        return str(value)
    return _django_csp_nonce(context.get("request"))


def _django_csp_nonce(request) -> str:
    """django-csp's nonce, read only where reading it cannot change the policy.

    Reading ``request.csp_nonce`` makes django-csp add ``'nonce-…'`` to the
    header. Under django-csp 3's default (``CSP_INCLUDE_NONCE_IN`` of
    ``default-src``), that would switch off a project's ``'unsafe-inline'``
    there and block its own inline scripts. So Pulse reuses a nonce the page
    already generated, and generates one only when the settings say where it
    goes.
    """
    if request is None or not hasattr(request, "csp_nonce"):
        return ""
    made = getattr(request, "_csp_nonce", None)
    if isinstance(made, str) and made:
        return made
    if any(hasattr(settings, name) for name in _DJANGO_CSP_NONCE_SETTINGS):
        return str(request.csp_nonce)
    return ""


def allows_inline(kind: str, page_nonce: str = "") -> bool:
    """Whether Django's policy lets an inline element of ``kind``
    (``"script"`` or ``"style"``) apply on a page with ``page_nonce``.

    Both ``SECURE_CSP`` and ``SECURE_CSP_REPORT_ONLY`` count: a report-only
    policy would not block, but would send a violation report on every page.
    A policy sent by something else (a proxy, another package) cannot be
    seen here, so it is assumed to allow the element with its nonce.
    """
    if MIDDLEWARE not in settings.MIDDLEWARE:
        return True
    for name in ("SECURE_CSP", "SECURE_CSP_REPORT_ONLY"):
        policy = getattr(settings, name, None) or {}
        for directive in (f"{kind}-src-elem", f"{kind}-src", "default-src"):
            if directive in policy:
                if not _sources_allow_inline(policy[directive], page_nonce):
                    return False
                break
    return True


def _sources_allow_inline(sources, page_nonce: str) -> bool:
    if isinstance(sources, str):
        sources = sources.split()
    sources = [str(source) for source in sources or ()]
    if NONCE_SENTINEL in sources and page_nonce:
        return True
    # Browsers ignore 'unsafe-inline' once a nonce or hash is listed.
    if any(source == NONCE_SENTINEL or source.startswith(_NONCE_OR_HASH) for source in sources):
        return False
    return "'unsafe-inline'" in sources
