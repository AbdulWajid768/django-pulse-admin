from django.apps import AppConfig

# Imported as a module (not the class) so Django's AppConfig auto-discovery only
# sees the classes defined here.
from django.contrib.admin import apps as admin_apps


class PulseAdminAppConfig(AppConfig):
    """Templates, static files and checks. List ``"pulse_admin"`` before
    ``"django.contrib.admin"`` in ``INSTALLED_APPS``."""

    name = "pulse_admin"
    label = "pulse_admin"
    verbose_name = "Pulse Admin"
    default = True

    def ready(self):
        from . import checks  # noqa: F401  (registers system checks)


class PulseAdminConfig(admin_apps.AdminConfig):
    """Use in place of ``"django.contrib.admin"`` to make ``admin.site`` a
    :class:`~pulse_admin.sites.PulseAdminSite`."""

    default = False
    default_site = "pulse_admin.sites.PulseAdminSite"
