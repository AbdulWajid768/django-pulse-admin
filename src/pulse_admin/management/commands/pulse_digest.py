"""Email each admin a short summary of the last few days.

Run it from cron or a scheduler, for example every Monday morning::

    python manage.py pulse_digest --days 7 --base-url https://admin.example.com

Each recipient sees only the models their admin permissions let them view,
counted with ``ModelAdmin.get_queryset()``, as on the dashboard.
"""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.urls import NoReverseMatch, reverse

from pulse_admin import analytics, charts, conf
from pulse_admin.dashboard import Dashboard


class Command(BaseCommand):
    help = "Email admins a summary of new records and admin activity."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=7, help="Period to cover (default 7).")
        parser.add_argument(
            "--user",
            action="append",
            dest="users",
            metavar="USERNAME",
            help="Send to this staff user (repeatable). Default: every active superuser.",
        )
        parser.add_argument(
            "--site",
            default="django.contrib.admin.site",
            help="Dotted path to the AdminSite (default: django.contrib.admin.site).",
        )
        parser.add_argument(
            "--base-url", default="", help="Admin origin for links, e.g. https://example.com."
        )
        parser.add_argument(
            "--from", dest="from_email", default=None, help="Sender (default DEFAULT_FROM_EMAIL)."
        )
        parser.add_argument(
            "--dry-run", action="store_true", help="Print the emails instead of sending them."
        )

    def handle(self, *args, days, users, site, base_url, from_email, dry_run, **options):
        if days < 1:
            raise CommandError("--days must be at least 1.")
        admin_site = conf.resolve(site)
        User = get_user_model()
        if users:
            recipients = list(
                User._default_manager.filter(
                    **{f"{User.USERNAME_FIELD}__in": users}, is_active=True, is_staff=True
                )
            )
            missing = set(users) - {u.get_username() for u in recipients}
            if missing:
                raise CommandError(f"No active staff user named: {', '.join(sorted(missing))}")
        else:
            recipients = list(User._default_manager.filter(is_active=True, is_superuser=True))

        sent = 0
        for user in recipients:
            email = getattr(user, User.get_email_field_name(), "")
            if not email:
                self.stderr.write(f"Skipped {user.get_username()}: no email address.")
                continue
            subject, text, html = self.build(admin_site, user, days, base_url.rstrip("/"))
            if dry_run:
                self.stdout.write(f"To: {email}\nSubject: {subject}\n\n{text}\n")
                continue
            send_mail(
                subject,
                text,
                from_email or settings.DEFAULT_FROM_EMAIL,
                [email],
                html_message=html,
            )
            sent += 1
        if not dry_run:
            self.stdout.write(self.style.SUCCESS(f"Sent {sent} digest(s)."))

    def build(self, site, user, days, base_url):
        request = RequestFactory().get("/")
        request.user = user
        dashboard = Dashboard(site, request, days=days)
        rows = []
        for entry in dashboard.kpi_models:
            stats = dashboard.stats(entry)
            rows.append(
                {
                    "name": entry.name,
                    "total": charts.compact(stats["total"]),
                    "new": None if stats["current"] is None else charts.compact(stats["current"]),
                    "delta": stats["delta"],
                    "url": f"{base_url}{entry.url}" if base_url and entry.url else "",
                }
            )
        activity = (
            analytics.admin_activity(dashboard.period)["totals"] if user.is_superuser else None
        )
        context = {
            "user": user,
            "site_header": site.site_header,
            "days": days,
            "rows": rows,
            "activity": activity,
            "dashboard_url": "",
        }
        if base_url:
            try:
                context["dashboard_url"] = base_url + reverse(f"{site.name}:index")
            except NoReverseMatch:
                pass
        subject = render_to_string("pulse_admin/email/digest_subject.txt", context).strip()
        text = render_to_string("pulse_admin/email/digest.txt", context)
        html = render_to_string("pulse_admin/email/digest.html", context)
        return subject, text, html
