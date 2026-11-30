import pytest
from django.apps import apps
from django.contrib import admin
from django.contrib.auth.models import Group
from django.test import RequestFactory

from pulse_admin.apps import PulseAdminAppConfig, PulseAdminConfig
from pulse_admin.dashboard import Dashboard, HTMLWidget, Widget, _reverse
from pulse_admin.options import PulseModelAdminMixin
from pulse_admin.sites import PulseAdminSite
from tests.testapp.admin import plain_site
from tests.testapp.models import Tag


def test_app_configs():
    assert isinstance(apps.get_app_config("pulse_admin"), PulseAdminAppConfig)
    assert isinstance(apps.get_app_config("admin"), PulseAdminConfig)
    assert isinstance(
        admin.site._wrapped if hasattr(admin.site, "_wrapped") else admin.site, PulseAdminSite
    )
    assert PulseAdminConfig.default is False


def test_reverse_helper():
    assert _reverse("admin:does-not-exist") is None


@pytest.mark.django_db
def test_dashboard_on_plain_site(superuser):
    request = RequestFactory().get("/plain/")
    request.user = superuser
    dashboard = Dashboard(plain_site, request)
    assert {e.key for e in dashboard.models} == {"testapp.customer", "testapp.tag"}
    assert all(e.insights_url is None for e in dashboard.models)
    assert len(dashboard.get_widgets()) == 7  # no site hook -> defaults
    assert Widget().get_context_data(dashboard) == {}
    assert "pa-card" in HTMLWidget(title="T", content="x").render(dashboard)


@pytest.mark.django_db
def test_mixin_on_model_without_date_field(superuser, data):
    class TagAdmin(PulseModelAdminMixin, admin.ModelAdmin):
        pass

    site = PulseAdminSite(name="tagsite")
    model_admin = TagAdmin(Tag, site)
    request = RequestFactory().get("/")
    request.user = superuser
    cl = model_admin.get_changelist_instance(request)
    tiles = model_admin.get_pulse_kpis(request, cl)
    assert [t["label"] for t in tiles] == ["Total"]


@pytest.mark.django_db
def test_mixin_ignores_non_template_responses(superuser):
    class GroupAdmin(PulseModelAdminMixin, admin.ModelAdmin):
        def get_changelist_instance(self, request):
            from django.contrib.admin.options import IncorrectLookupParameters

            raise IncorrectLookupParameters()

    model_admin = GroupAdmin(Group, PulseAdminSite(name="g"))
    request = RequestFactory().get("/")
    request.user = superuser
    response = model_admin.changelist_view(request)
    assert response.status_code == 302
