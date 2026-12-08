"""Dashboard extras: per-user layout hooks, KPI targets, the health widget
and the ``pulse_digest`` command."""

import logging
from io import StringIO

import pytest
from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from pulse_admin import dashboard as dash
from pulse_admin.dashboard import HealthWidget, HTMLWidget, KPIWidget

from .test_dashboard import make_dashboard

# Layout ---------------------------------------------------------------------


@pytest.mark.django_db
def test_widgets_get_stable_ids(superuser):
    widgets = [HTMLWidget(title="Notes", content="a"), HTMLWidget(title="Notes", content="b")]
    with override_settings(PULSE_ADMIN={"DASHBOARD_WIDGETS": [*widgets, KPIWidget]}):
        rendered = make_dashboard(superuser).render_widgets()
    assert [r["id"] for r in rendered] == [
        "htmlwidget-notes",
        "htmlwidget-notes-2",
        "kpiwidget-key-metrics",
    ]


def test_dashboard_page_can_be_customized(admin_client, data):
    page = admin_client.get("/admin/").content.decode()
    assert 'data-pulse-widget="kpiwidget-key-metrics"' in page
    assert "data-pulse-customize" in page
    assert "pulse_admin/js/dashboard.js" in page
    with override_settings(PULSE_ADMIN={"DASHBOARD_CUSTOMIZE": False, "CACHE_TIMEOUT": 0}):
        page = admin_client.get("/admin/").content.decode()
    assert "data-pulse-customize" not in page
    assert "dashboard.js" not in page


# KPI targets ----------------------------------------------------------------


@pytest.mark.django_db
def test_kpi_targets_scale_to_the_period(superuser, data):
    widget = KPIWidget(models=["testapp.order", "testapp.tag"])
    with override_settings(PULSE_ADMIN={"KPI_TARGETS": {"testapp.order": 30, "testapp.tag": 5}}):
        tiles = widget.get_context_data(make_dashboard(superuser, range="7"))["tiles"]
    order, tag = tiles
    # 30 per 30 days -> 7 over 7 days; orders every 2 days -> 4 in the last 7.
    assert order["target"]["goal"] == "7"
    assert order["target"]["percent"] == round(order["stats"]["current"] / 7 * 100)
    assert order["target"]["met"] is False
    assert 'class="pa-bar pa-progress"' in order["target"]["bar"]
    assert tag["target"] is None  # no date field: nothing to aim at


@pytest.mark.django_db
def test_kpi_target_met_and_bad_values(superuser, data):
    d = make_dashboard(superuser)
    met = KPIWidget(models=["testapp.order"], targets={"testapp.order": 1})
    target = met.get_context_data(d)["tiles"][0]["target"]
    assert target["met"] and "pa-progress-met" in target["bar"]
    assert 'width="100.0"' in target["bar"]
    for bad in ("lots", 0, -5, None):
        widget = KPIWidget(models=["testapp.order"], targets={"testapp.order": bad})
        assert widget.get_context_data(d)["tiles"][0]["target"] is None


def test_kpi_target_renders(admin_client, data):
    with override_settings(PULSE_ADMIN={"KPI_TARGETS": {"testapp.order": 3}, "CACHE_TIMEOUT": 0}):
        page = admin_client.get("/admin/").content.decode()
    assert "of 3 target" in page


# Health ---------------------------------------------------------------------


@pytest.mark.django_db
def test_health_checks(superuser):
    context = HealthWidget().get_context_data(make_dashboard(superuser))
    labels = [c["label"] for c in context["checks"]]
    assert labels == ["Database “default”", "Cache", "Migrations", "DEBUG"]
    statuses = {c["label"]: c["status"] for c in context["checks"]}
    assert statuses["Database “default”"] == "ok"
    assert statuses["Migrations"] == "ok"
    assert statuses["DEBUG"] == "ok"
    assert context["worst"] == "ok"


@pytest.mark.django_db
def test_health_widget_is_for_superusers(superuser, staff):
    widget = HealthWidget()
    assert widget.is_visible(make_dashboard(superuser))
    assert not widget.is_visible(make_dashboard(staff))


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_health_warnings_and_errors(superuser, monkeypatch, caplog):
    monkeypatch.setattr(dash, "check_migrations", lambda: [_bad("Migrations")])

    class DummyCache:
        def set(self, *args):
            pass

        def get(self, key):
            return None

    monkeypatch.setattr(dash.analytics, "_cache", lambda: DummyCache())
    with caplog.at_level(logging.WARNING, logger="pulse_admin"):
        context = HealthWidget().get_context_data(make_dashboard(superuser))
    statuses = {c["label"]: c["status"] for c in context["checks"]}
    assert statuses == {
        "Database “default”": "ok",
        "Cache": "warning",
        "Migrations": "error",
        "DEBUG": "warning",
    }
    assert context["worst"] == "error"


def _bad(label):
    return {"label": label, "status": "error", "detail": "x"}


@pytest.mark.django_db
def test_health_check_failures_never_break_the_widget(superuser, monkeypatch, caplog):
    class BrokenCache:
        def set(self, *args):
            raise ConnectionError("cache down")

    monkeypatch.setattr(dash.analytics, "_cache", lambda: BrokenCache())

    def broken_contract():
        raise ValueError("not a list")

    monkeypatch.setattr(dash, "check_debug", broken_contract)
    with caplog.at_level(logging.WARNING, logger="pulse_admin"):
        checks = HealthWidget().get_context_data(make_dashboard(superuser))["checks"]
    cache = next(c for c in checks if c["label"] == "Cache")
    assert cache["status"] == "error"
    assert cache["detail"] == "ConnectionError: cache down"
    assert checks[-1] == {"label": "?", "status": "error", "detail": "ValueError"}
    assert "cache down" in caplog.text


@pytest.mark.django_db
def test_slow_database_and_pending_migrations(superuser, monkeypatch):
    times = iter([0.0, 1.0])
    monkeypatch.setattr("time.perf_counter", lambda: next(times))
    database = dash.check_databases()[0]
    assert database["status"] == "warning" and database["detail"] == "1000 ms"

    class Executor:
        def __init__(self, connection):
            self.loader = type("L", (), {"graph": type("G", (), {"leaf_nodes": lambda s: []})()})()

        def migration_plan(self, targets):
            return [1, 2]

    monkeypatch.setattr("django.db.migrations.executor.MigrationExecutor", Executor)
    assert dash.check_migrations()[0]["detail"] == "2 not applied"


class FakeCelery:
    def __init__(self, replies):
        self.replies = replies
        self.control = self

    def ping(self, timeout):
        self.timeout = timeout
        return self.replies


def extra_check():
    return "warning", "custom"


@pytest.mark.django_db
def test_celery_and_custom_checks(superuser):
    up = FakeCelery([{"w1": "pong"}, {"w2": "pong"}])
    widget = HealthWidget(celery_app=up, celery_timeout=0.5, checks=[extra_check])
    checks = widget.run_checks()
    celery = next(c for c in checks if c["label"] == "Celery workers")
    assert celery["status"] == "ok" and celery["detail"] == "2 workers"
    assert up.timeout == 0.5
    assert checks[-1] == {"label": "extra_check", "status": "warning", "detail": "custom"}
    down = HealthWidget(celery_app=FakeCelery(None)).run_checks()
    assert next(c for c in down if c["label"] == "Celery workers")["status"] == "error"


def test_health_widget_renders(admin_client, db):
    with override_settings(PULSE_ADMIN={"DASHBOARD_WIDGETS": [HealthWidget], "CACHE_TIMEOUT": 0}):
        page = admin_client.get("/admin/").content.decode()
    assert "System health" in page and "All good" in page
    with override_settings(
        DEBUG=True, PULSE_ADMIN={"DASHBOARD_WIDGETS": [HealthWidget], "CACHE_TIMEOUT": 0}
    ):
        assert "Needs a look" in admin_client.get("/admin/").content.decode()
    with override_settings(
        PULSE_ADMIN={
            "DASHBOARD_WIDGETS": [HealthWidget(celery_app=FakeCelery([]))],
            "CACHE_TIMEOUT": 0,
        }
    ):
        assert "Problem" in admin_client.get("/admin/").content.decode()


# Digest ---------------------------------------------------------------------


def digest(*args):
    out, err = StringIO(), StringIO()
    call_command("pulse_digest", *args, stdout=out, stderr=err)
    return out.getvalue(), err.getvalue()


def test_digest_emails_superusers(data, superuser):
    User.objects.create_superuser("noemail", "", "pw")
    out, err = digest("--base-url", "https://admin.example.com/")
    assert "Sent 1 digest(s)." in out
    assert "Skipped noemail: no email address." in err
    message = mail.outbox[0]
    assert message.to == ["root@example.com"]
    assert message.subject == "Django administration: the last 7 days"
    assert "Hello Ada," in message.body
    assert "https://admin.example.com/admin/testapp/order/" in message.body
    assert "Admin activity:" in message.body
    assert "Open the dashboard: https://admin.example.com/admin/" in message.body
    html = message.alternatives[0][0]
    assert 'href="https://admin.example.com/admin/"' in html


def test_digest_for_chosen_staff_only_shows_their_models(data, staff):
    out, _ = digest("--user", "staff", "--dry-run", "--days", "30")
    assert "To: staff@example.com" in out
    assert "the last 30 days" in out
    assert "Customers: 12" in out
    assert "Orders" not in out
    assert "Admin activity" not in out  # superusers only
    assert "https://" not in out
    assert not mail.outbox


def test_digest_errors(db, staff):
    with pytest.raises(CommandError, match="at least 1"):
        digest("--days", "0")
    with pytest.raises(CommandError, match="ghost"):
        digest("--user", "staff", "--user", "ghost")


def test_digest_with_a_site_without_an_index_url(data, superuser):
    from tests.testapp.admin import plain_site

    out, _ = digest(
        "--site", "tests.testapp.admin.plain_site", "--dry-run", "--base-url", "https://x"
    )
    assert "Open the dashboard: https://x/plain/" in out
    plain_site.name = "nowhere"
    try:
        out, _ = digest(
            "--site", "tests.testapp.admin.plain_site", "--dry-run", "--base-url", "https://x"
        )
    finally:
        plain_site.name = "plain"
    assert "Open the dashboard" not in out
    assert "Tags: 2" in out  # a model without a date field: totals only
