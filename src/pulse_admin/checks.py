"""System checks that catch the common installation mistakes."""

from django.apps import apps
from django.conf import settings
from django.core.checks import Error, Tags, Warning, register

from . import conf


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
    return messages
