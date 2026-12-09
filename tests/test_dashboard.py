import logging

import pytest
from django.contrib import admin
from django.test import RequestFactory, override_settings
from django.utils.safestring import mark_safe

from pulse_admin import dashboard as dash
from pulse_admin.dashboard import (
    ChartWidget,
    Dashboard,
    HTMLWidget,
    KPIWidget,
    MetricWidget,
    TrendWidget,
    Widget,
    build_widget,
)


def make_dashboard(user, path="/admin/", **params):
    request = RequestFactory().get(path, params)
    request.user = user
    return Dashboard(admin.site, request)


class BoomWidget(Widget):
    title = "Boom"

    def get_context_data(self, dashboard):
        raise RuntimeError("boom")


@pytest.mark.django_db
def test_models_respect_permissions(superuser, staff):
    keys = {e.key for e in make_dashboard(superuser).models}
    assert {"testapp.customer", "testapp.order", "auth.user", "auth.group"} <= keys
    staff_entries = make_dashboard(staff).models
    assert [e.key for e in staff_entries] == ["testapp.customer"]
    entry = staff_entries[0]
    assert entry.add_url is None and entry.url.endswith("/testapp/customer/")
    assert entry.insights_url.endswith("/pulse-admin/insights/testapp/customer/")


@pytest.mark.django_db
def test_entry_lookup_and_date_field(superuser):
    d = make_dashboard(superuser)
    assert d.entry("TestApp.Order").date_field == "placed_on"  # from PulseModelAdmin
    assert d.entry("testapp.tag").date_field is None
    assert d.entry("missing.model") is None
    assert d.days == 30


@pytest.mark.django_db
def test_range_param(superuser):
    assert make_dashboard(superuser, range="7").period.days == 7


@pytest.mark.django_db
def test_kpi_models_auto_ranks_dated_models_first(superuser, data):
    keys = [e.key for e in make_dashboard(superuser).kpi_models]
    assert len(keys) == 4
    assert keys[0] == "testapp.order"  # most rows among dated models
    assert "testapp.tag" not in keys[:3]


@pytest.mark.django_db
@override_settings(
    PULSE_ADMIN={"KPI_MODELS": ["testapp.tag", "nope.nope", "testapp.customer"], "MAX_KPIS": 4}
)
def test_kpi_models_configured(superuser, data):
    assert [e.key for e in make_dashboard(superuser).kpi_models] == [
        "testapp.tag",
        "testapp.customer",
    ]


@pytest.mark.django_db
def test_stats_are_memoised_per_dashboard(superuser, data):
    d = make_dashboard(superuser)
    entry = d.entry("testapp.customer")
    assert d.stats(entry) is d.stats(entry)


@pytest.mark.django_db
def test_row_level_restrictions_apply_to_analytics(staff, data):
    from django.contrib.auth.models import Permission

    staff.user_permissions.add(Permission.objects.get(codename="view_event"))
    staff = type(staff).objects.get(pk=staff.pk)  # reset permission cache
    d = make_dashboard(staff)
    assert d.stats(d.entry("testapp.event"))["total"] == 0  # EventAdmin filters by owner


@pytest.mark.django_db
def test_default_widgets_render(superuser, data):
    rendered = make_dashboard(superuser).render_widgets()
    names = [type(r["widget"]).__name__ for r in rendered]
    assert names == [
        "KPIWidget",
        "TrendWidget",
        "ActivityWidget",
        "RecentActionsWidget",
        "ModelSizesWidget",
        "TeamWidget",
        "AppsWidget",
    ]
    html = "".join(r["html"] for r in rendered)
    assert "pa-kpi" in html and "pa-chart-line" in html and "pa-feed" in html
    assert rendered[0]["span"] == 6


@pytest.mark.django_db
def test_superuser_only_widget_hidden_for_staff(staff, data):
    names = [type(r["widget"]).__name__ for r in make_dashboard(staff).render_widgets()]
    assert "TeamWidget" not in names


@pytest.mark.django_db
def test_failing_widget_renders_error_card(superuser, caplog):
    with override_settings(PULSE_ADMIN={"DASHBOARD_WIDGETS": [BoomWidget]}):
        with caplog.at_level(logging.ERROR, logger="pulse_admin"):
            rendered = make_dashboard(superuser).render_widgets()
    assert "could not be loaded" in rendered[0]["html"]
    assert "failed to render" in caplog.text


@pytest.mark.django_db
@override_settings(DEBUG=True, PULSE_ADMIN={"DASHBOARD_WIDGETS": [BoomWidget]})
def test_failing_widget_raises_in_debug(superuser):
    with pytest.raises(RuntimeError):
        make_dashboard(superuser).render_widgets()


@pytest.mark.django_db
def test_widgets_from_settings_paths_and_options(superuser, data):
    config = [
        "pulse_admin.dashboard.KPIWidget",
        ("pulse_admin.dashboard.TrendWidget", {"title": "Signups", "models": ["testapp.customer"]}),
        KPIWidget(models=["testapp.customer"]),
    ]
    with override_settings(PULSE_ADMIN={"DASHBOARD_WIDGETS": config}):
        rendered = make_dashboard(superuser).render_widgets()
    assert len(rendered) == 3
    assert "Signups" in rendered[1]["html"]
    assert rendered[2]["html"].count('class="pa-kpi"') == 1


@pytest.mark.django_db
def test_site_hook_overrides_settings(superuser, monkeypatch):
    monkeypatch.setattr(
        admin.site,
        "get_dashboard_widgets",
        lambda request: [HTMLWidget(content="hi")],
        raising=False,
    )
    rendered = make_dashboard(superuser).render_widgets()
    assert len(rendered) == 1 and "hi" in rendered[0]["html"]


def test_build_widget_errors():
    with pytest.raises(TypeError):
        build_widget(object)
    with pytest.raises(TypeError):
        build_widget("pulse_admin.conf.get")
    with pytest.raises(TypeError):
        Widget(nonsense=1)
    with pytest.raises(TypeError):
        Widget(_private=1)
    with pytest.raises(ValueError):
        Widget(width="huge")
    assert repr(Widget(title="X")) == "<Widget 'X'>"
    assert Widget(width="third").span == 2


@pytest.mark.django_db
def test_trend_widget_without_dated_models(superuser):
    d = make_dashboard(superuser)
    html = TrendWidget(models=["testapp.tag"]).render(d)
    assert "creation date field" in html


@pytest.mark.django_db
def test_trend_subtitle_per_granularity(superuser):
    for days, unit in [(7, "per day"), (90, "per week"), (365, "per month")]:
        html = TrendWidget(models=["testapp.customer"]).render(
            make_dashboard(superuser, range=str(days))
        )
        assert unit in html


@pytest.mark.django_db
def test_metric_widget_variants(superuser):
    d = make_dashboard(superuser)
    plain = MetricWidget(title="Revenue", value=lambda d: 12345, prefix="$").render(d)
    assert "$12.3K" in plain and "pa-delta" not in plain
    pair = MetricWidget(value=lambda d: (15, 10)).render(d)
    assert "+50%" in pair
    inverse = MetricWidget(value=lambda d: (15, 10), up_is_good=False).render(d)
    assert "pa-delta-bad" in inverse
    rich = MetricWidget(
        value=lambda d: {"value": 3, "previous": 6, "series": [1, 2, 3]}, suffix=" ms"
    ).render(d)
    assert "3 ms" in rich and "-50%" in rich and "pa-sparkline" in rich
    with pytest.raises(TypeError):
        MetricWidget().render(d)


@pytest.mark.django_db
def test_chart_widget_kinds(superuser):
    d = make_dashboard(superuser)
    series = {"labels": ["a", "b"], "series": [{"name": "x", "values": [1, 2]}]}
    assert "pa-chart-line" in ChartWidget(data=lambda d: series).render(d)
    assert "pa-chart-column" in ChartWidget(kind="column", data=lambda d: series).render(d)
    assert "pa-bars" in ChartWidget(
        kind="bars", data=lambda d: [{"label": "a", "value": 1}]
    ).render(d)
    with pytest.raises(ValueError):
        ChartWidget(kind="pie", data=lambda d: series).render(d)
    with pytest.raises(TypeError):
        ChartWidget().render(d)


@pytest.mark.django_db
def test_html_widget(superuser):
    d = make_dashboard(superuser)
    assert "<b>x</b>" in HTMLWidget(content=lambda d: mark_safe("<b>x</b>")).render(d)
    assert "&lt;b&gt;" in HTMLWidget(content="<b>").render(d)
    assert "pa-card-body" in HTMLWidget().render(d)


@pytest.mark.django_db
def test_activity_widget_scope(staff, superuser, data):
    assert "Your actions" in dash.ActivityWidget().render(make_dashboard(staff))
    html = dash.ActivityWidget().render(make_dashboard(superuser))
    assert "All staff" in html and "pa-segmented" in html


@pytest.mark.django_db
def test_recent_actions_scope(staff, superuser, data):
    assert "None available" in dash.RecentActionsWidget().render(make_dashboard(staff))
    html = dash.RecentActionsWidget(limit=2).render(make_dashboard(superuser))
    assert html.count("pa-feed-item") == 2


@pytest.mark.django_db
def test_model_sizes_empty_db(superuser):
    html = dash.ModelSizesWidget().render(make_dashboard(superuser))
    assert "pa-bars" in html


@pytest.mark.django_db
def test_totals_are_counted_once_per_request(superuser, data):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    d = make_dashboard(superuser)
    entries = d.analytic_models
    d.totals(entries)
    with CaptureQueriesContext(connection) as ctx:
        again = d.totals(entries)
    assert len(ctx.captured_queries) == 0
    assert dict((e.key, n) for e, n in again)["testapp.customer"] == 12


@pytest.mark.django_db
def test_proxies_of_listed_models_are_not_ranked_twice(superuser, data):
    """A proxy holds its concrete model's rows: auto KPIs and "Records by model"
    skip it while the concrete model is listed, so one table is not shown twice."""
    from django.test.utils import isolate_apps

    from tests.testapp.models import Customer

    with isolate_apps("tests.testapp"):

        class VipCustomer(Customer):
            class Meta:
                proxy = True
                app_label = "testapp"

    admin.site.register(VipCustomer)
    try:
        d = make_dashboard(superuser)
        assert "testapp.vipcustomer" in [e.key for e in d.analytic_models]
        assert "testapp.vipcustomer" not in [e.key for e in d.ranked_models]
        assert "testapp.vipcustomer" not in [e.key for e in d.kpi_models]
        html = dash.ModelSizesWidget().render(d)
        assert html.count("Customers") == 1 and "Vip customers" not in html

        # With the concrete model gone, the proxy is the only view of those rows.
        admin.site.unregister(Customer)
        try:
            alone = make_dashboard(superuser)
            assert "testapp.vipcustomer" in [e.key for e in alone.ranked_models]
        finally:
            admin.site._registry[Customer] = d.entry("testapp.customer").admin
    finally:
        admin.site.unregister(VipCustomer)
