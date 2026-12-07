"""System checks that catch the common installation mistakes."""

import re
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.checks import Error, Tags, Warning, register
from django.template import TemplateDoesNotExist, TemplateSyntaxError
from django.template.loader import get_template

from . import conf

PULSE_TEMPLATES = str(Path(__file__).resolve().parent / "templates")
# A project's admin/base_site.html keeps the theme if it extends Pulse's
# template, or extends admin/base_site.html (Django then skips to Pulse's).
_KEEPS_PULSE = re.compile(r"""\{%\s*extends\s+["'](?:pulse_)?admin/base_site\.html["']""")


@register(Tags.admin)
def check_installation(app_configs=None, **kwargs):
    messages = []
    installed = list(settings.INSTALLED_APPS)
    names = [config.name for config in apps.get_app_configs()]

    pulse = names.index("pulse_admin") if "pulse_admin" in names else None
    admin_index = names.index("django.contrib.admin") if "django.contrib.admin" in names else None
    if pulse is not None and admin_index is not None and pulse > admin_index:
        messages.append(
            Error(
                "'pulse_admin' must be listed before 'django.contrib.admin' "
                "(or 'pulse_admin.apps.PulseAdminConfig') in INSTALLED_APPS.",
                hint="Move 'pulse_admin' above the admin entry so its templates take precedence.",
                id="pulse_admin.E001",
            )
        )
    if "pulse_admin.apps.PulseAdminConfig" in installed and "pulse_admin" not in names:
        messages.append(
            Error(
                "'pulse_admin.apps.PulseAdminConfig' replaces the admin app but "
                "'pulse_admin' itself is missing from INSTALLED_APPS.",
                hint="Add 'pulse_admin' above it.",
                id="pulse_admin.E002",
            )
        )

    user_settings = getattr(settings, "PULSE_ADMIN", None) or {}
    if not isinstance(user_settings, dict):
        messages.append(Error("PULSE_ADMIN must be a dict.", id="pulse_admin.E003"))
        return messages
    unknown = sorted(set(user_settings) - set(conf.DEFAULTS))
    if unknown:
        messages.append(
            Warning(
                "Unknown PULSE_ADMIN setting(s): %s." % ", ".join(unknown),
                hint="Check for typos; valid keys are listed in the README.",
                id="pulse_admin.W001",
            )
        )
    color = user_settings.get("BRAND_COLOR")
    if color is not None and not conf.is_hex_color(color):
        messages.append(
            Warning(
                "PULSE_ADMIN['BRAND_COLOR'] must be a hex colour like '#4f46e5'; it is ignored.",
                id="pulse_admin.W002",
            )
        )
    theme = user_settings.get("THEME")
    if theme is not None and theme not in conf.THEMES:
        messages.append(
            Warning(
                "PULSE_ADMIN['THEME'] is %r; using %r." % (theme, conf.DEFAULTS["THEME"]),
                hint="Choose one of: %s." % ", ".join(conf.THEMES),
                id="pulse_admin.W004",
            )
        )
    return messages


@register(Tags.admin, Tags.templates)
def check_base_template(app_configs=None, **kwargs):
    """Warn when a project's admin/base_site.html hides Pulse's chrome."""
    try:
        template = get_template("admin/base_site.html")
    except (TemplateDoesNotExist, TemplateSyntaxError):
        return []  # rendering reports these better than a check can
    inner = getattr(template, "template", None)
    origin = getattr(inner, "origin", None)
    source = getattr(inner, "source", None)
    if origin is None or source is None:  # not the Django template engine
        return []
    if str(origin.name).startswith(PULSE_TEMPLATES) or _KEEPS_PULSE.search(source):
        return []
    return [
        Warning(
            "%s overrides admin/base_site.html without Pulse Admin's header, "
            "sidebar, stylesheet and script." % origin.name,
            hint='Start that template with {% extends "pulse_admin/base_site.html" %} '
            "and override only the blocks you need.",
            id="pulse_admin.W003",
        )
    ]
