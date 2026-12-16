"""Seed the admin and learner pages the user-manual render-bug QA pass walks.

Builds, on one site, each record the admin render checks need:

- users: a learner whose first name is the spreadsheet formula ``=SUM(1)``, a
  learner with a known password for the password-change check, and a staff user
  with no permissions and no groups (each password is the email address)
- API keys: one active, one revoked
- CourseProgress rows completed on three different days (today late, today
  before noon, yesterday, three days ago) plus incomplete ones, one of them for a
  learner with a long address
- course pauses: one open, one ended
- OutboundEmail rows: one the admin offers Resend on, one it does not
- messaging config: a site row and a learner row
- an active webhook endpoint pointing at an unroutable URL, for the admin's
  Send test page

Re-runnable: users are reset, the keys and emails it owns are replaced, and the
progress rows are re-stamped relative to today in the site's time zone, so run it
again on the day of testing. The webhook endpoint is reused, never replaced.

``--webhook-only`` seeds the webhook endpoint alone and leaves every other
record, and its pk, as it is.

Usage:
    uv run python manage.py qa_create_admin_render_seed
    uv run python manage.py qa_create_admin_render_seed --site-name DemoDev
    uv run python manage.py qa_create_admin_render_seed --webhook-only
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import cast

import djclick as click

from django.contrib.sites.models import Site
from django.core.mail import EmailMessage
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.api.factories import ApiKeyFactory
from freedom_ls.api.models import ApiKey
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.deadlines.models import CoursePause
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.learner_actions import self_register
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.mail.factories import OutboundEmailFactory
from freedom_ls.mail.models import OutboundEmail
from freedom_ls.mail.serialisation import serialise_message
from freedom_ls.messaging_policy.factories import (
    LearnerMessagingConfigFactory,
    SiteMessagingConfigFactory,
)
from freedom_ls.messaging_policy.models import (
    LearnerMessagingConfig,
    SiteMessagingConfig,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_create_single_org_educator import (
    _ensure_consents,
    _ensure_user,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.site_aware_models.time_zones import site_time_zone
from freedom_ls.webhooks.factories import WebhookEndpointFactory
from freedom_ls.webhooks.models import WebhookEndpoint

FORMULA_EMAIL = "qa_formula_name@email.com"
CREDENTIAL_CHANGE_LEARNER_EMAIL = "qa_pw_learner@email.com"
STAFF_NO_PERMS_EMAIL = "qa_staff_noperms@email.com"
PROGRESS_EMAIL = "qa_progress_learner@email.com"
LONG_EMAIL = (
    "qa_progress_learner_with_a_rather_long_address_for_wrapping_columns@email.com"
)
TOPIC_LEARNER_EMAIL = "qa_render_learner@email.com"

API_KEY_ACTIVE = "QA render active key"  # pragma: allowlist secret
API_KEY_REVOKED = "QA render revoked key"  # pragma: allowlist secret
EMAIL_SUBJECT_PREFIX = "QA render "
RESENDABLE_SUBJECT = "QA render resendable (dead letter)"
NOT_RESENDABLE_SUBJECT = "QA render not resendable (sent)"
WEBHOOK_DESCRIPTION = "QA render send-test endpoint"
WEBHOOK_URL = "https://example.invalid/hook"


@dataclass(frozen=True)
class ProgressSpec:
    email: str
    course_slug: str
    days_ago: int | None
    at: time | None = None
    percentage: int = 0


def _progress_specs() -> list[ProgressSpec]:
    return [
        ProgressSpec(
            PROGRESS_EMAIL,
            "functionality-demo-show-end-with-topic",
            0,
            time(22, 30),
            100,
        ),
        ProgressSpec(PROGRESS_EMAIL, "forklift-safety-basics", 0, time(9, 15), 100),
        ProgressSpec(
            PROGRESS_EMAIL, "functionality-demo-price-fixed", 1, time(14, 0), 100
        ),
        ProgressSpec(
            PROGRESS_EMAIL, "functionality-demo-presence-rule", 3, time(11, 0), 100
        ),
        ProgressSpec(
            PROGRESS_EMAIL, "functionality-demo-shuffled-quiz", None, percentage=50
        ),
        ProgressSpec(LONG_EMAIL, "standard-markdown-demo-finance", None, percentage=40),
        ProgressSpec(
            TOPIC_LEARNER_EMAIL, "functionality-demo-show-end-with-topic", None
        ),
    ]


def _ensure_users(site: Site) -> dict[str, User]:
    users: dict[str, User] = {}
    for email, first, last in (
        (FORMULA_EMAIL, "=SUM(1)", "Formula"),
        (CREDENTIAL_CHANGE_LEARNER_EMAIL, "Pat", "Password"),
        (STAFF_NO_PERMS_EMAIL, "Sam", "Staff"),
        (PROGRESS_EMAIL, "Priya", "Progress"),
        (LONG_EMAIL, "Lorenzo Bartholomew Maximilian", "Longaddress-Worthington"),
        (TOPIC_LEARNER_EMAIL, "Rina", "Render"),
    ):
        user = _ensure_user(site, email, first, last, email)
        _ensure_consents(site, user)
        users[email] = user
    staff = users[STAFF_NO_PERMS_EMAIL]
    staff.is_staff = True
    staff.save(update_fields=["is_staff"])
    staff.groups.clear()
    staff.user_permissions.clear()
    for user in users.values():
        click.echo(
            f"  user {user.email} pk={user.pk} first_name={user.first_name!r} "
            f"staff={user.is_staff} superuser={user.is_superuser} "
            f"perms={user.user_permissions.count()} groups={user.groups.count()} "
            f"password={user.email}"
        )
    return users


def _local(site: Site, day: date, at: time) -> datetime:
    return datetime.combine(day, at, tzinfo=site_time_zone(site))


def _ensure_progress(
    site: Site, organisation: Organisation, users: dict[str, User]
) -> dict[tuple[str, str], CourseProgress]:
    today = timezone.now().astimezone(site_time_zone(site)).date()
    rows: dict[tuple[str, str], CourseProgress] = {}
    for spec in _progress_specs():
        course = Course._base_manager.get(site=site, slug=spec.course_slug)
        user = users[spec.email]
        # self_register refuses a deactivated learner, so a learner a QA run
        # deactivated is made active again before the re-run registers them.
        LearnerFactory(user=user, organisation=organisation, site=organisation.site)
        self_register(user, organisation, course)
        learner = Learner._base_manager.get(user=user, organisation=organisation)
        record = CourseProgress._base_manager.get(learner=learner, course=course)
        completed: datetime | None = None
        if spec.days_ago is not None and spec.at is not None:
            completed = _local(site, today - timedelta(days=spec.days_ago), spec.at)
        started = (completed or timezone.now()) - timedelta(days=1)
        CourseProgress._base_manager.filter(pk=record.pk).update(
            started_at=started,
            last_accessed_time=completed or started,
            completed_time=completed,
            progress_percentage=spec.percentage,
        )
        record.refresh_from_db()
        rows[(spec.email, spec.course_slug)] = record
        click.echo(
            f"  progress {record.pk} {spec.email} / {spec.course_slug}: "
            f"{record.progress_percentage}% completed={record.completed_time}"
        )
    return rows


def _ensure_api_keys(site: Site) -> None:
    previous = ApiKey._base_manager.filter(
        site=site, name__in=[API_KEY_ACTIVE, API_KEY_REVOKED]
    )
    click.echo(f"  replacing earlier keys: {previous.delete()}")
    active = cast(ApiKey, ApiKeyFactory(site=site, name=API_KEY_ACTIVE))
    revoked = cast(ApiKey, ApiKeyFactory(site=site, name=API_KEY_REVOKED))
    revoked.revoke(timezone.now())
    now = timezone.now()
    for key in (active, revoked):
        click.echo(f"  api key {key.pk} {key.name!r} status={key.status(now)}")


def _ensure_pauses(site: Site, rows: dict[tuple[str, str], CourseProgress]) -> None:
    now = timezone.now()
    open_on = rows[(PROGRESS_EMAIL, "functionality-demo-shuffled-quiz")]
    ended_on = rows[(LONG_EMAIL, "standard-markdown-demo-finance")]
    previous = CoursePause._base_manager.filter(course_progress__in=[open_on, ended_on])
    click.echo(f"  replacing earlier pauses: {previous.delete()}")
    open_pause = cast(
        CoursePause,
        CoursePauseFactory(
            site=site,
            course_progress=open_on,
            started_at=now - timedelta(days=2),
            reason="QA render: open pause, learner on leave.",
        ),
    )
    ended_pause = cast(
        CoursePause,
        CoursePauseFactory(
            site=site,
            course_progress=ended_on,
            started_at=now - timedelta(days=10),
            ended_at=now - timedelta(days=3),
            reason="QA render: ended pause.",
            ended_reason="Learner returned.",
        ),
    )
    for pause in (open_pause, ended_pause):
        click.echo(
            f"  pause {pause.pk} open={pause.is_open(now, site_time_zone(site))} {pause}"
        )


def _ensure_outbound_emails() -> None:
    previous = OutboundEmail.objects.filter(subject__startswith=EMAIL_SUBJECT_PREFIX)
    click.echo(f"  replacing earlier emails: {previous.delete()}")
    recipients = ["qa-render@example.test"]
    payload = serialise_message(
        EmailMessage(
            subject=RESENDABLE_SUBJECT,
            body="QA render body.",
            from_email="noreply@example.test",
            to=recipients,
        )
    )
    resendable = cast(
        OutboundEmail,
        OutboundEmailFactory(
            subject=RESENDABLE_SUBJECT,
            recipients=recipients,
            payload=payload,
            dead_letter=True,
        ),
    )
    sent = cast(
        OutboundEmail,
        OutboundEmailFactory(
            subject=NOT_RESENDABLE_SUBJECT, recipients=recipients, sent=True
        ),
    )
    for row in (resendable, sent):
        click.echo(f"  email {row.pk} [{row.status}] {row.subject!r}")


def _ensure_messaging_configs(
    site: Site, organisation: Organisation, user: User
) -> None:
    site_config = SiteMessagingConfig._base_manager.filter(site=site).first()
    if site_config is None:
        site_config = cast(SiteMessagingConfig, SiteMessagingConfigFactory(site=site))
    learner = Learner._base_manager.get(user=user, organisation=organisation)
    learner_config = LearnerMessagingConfig._base_manager.filter(
        learner=learner
    ).first()
    if learner_config is None:
        learner_config = cast(
            LearnerMessagingConfig,
            LearnerMessagingConfigFactory(site=site, learner=learner),
        )
    click.echo(f"  site messaging config {site_config.pk} {site_config}")
    click.echo(f"  learner messaging config {learner_config.pk} {learner_config}")


def _ensure_webhook_endpoint(site: Site) -> None:
    endpoint = WebhookEndpoint._base_manager.filter(
        site=site, description=WEBHOOK_DESCRIPTION
    ).first()
    if endpoint is None:
        endpoint = cast(
            WebhookEndpoint,
            WebhookEndpointFactory(
                site=site, description=WEBHOOK_DESCRIPTION, url=WEBHOOK_URL
            ),
        )
    WebhookEndpoint._base_manager.filter(pk=endpoint.pk).update(
        url=WEBHOOK_URL, is_active=True, disabled_at=None, failure_count=0
    )
    endpoint.refresh_from_db()
    click.echo(
        f"  webhook endpoint {endpoint.pk} {endpoint!r} url={endpoint.url} "
        f"active={endpoint.is_active} events={endpoint.event_types}"
    )
    click.echo(
        f"  send test: /admin/freedom_ls_webhooks/webhookendpoint/{endpoint.pk}/send-test/"
    )


@click.command()
@seed_site_name_option(help="Site to seed.")
@click.option(
    "--webhook-only",
    is_flag=True,
    default=False,
    help="Seed only the webhook endpoint; leave every other record untouched.",
)
def command(site_name: str, webhook_only: bool) -> None:
    site = Site.objects.get(name=site_name)
    _pin_current_site(site)
    organisation = get_default_organisation(site)
    with _site_context(site):
        click.secho("Webhook endpoint", fg="green")
        _ensure_webhook_endpoint(site)
        if webhook_only:
            return
        click.secho("Users", fg="green")
        users = _ensure_users(site)
        click.secho("Course progress", fg="green")
        rows = _ensure_progress(site, organisation, users)
        click.secho("API keys", fg="green")
        _ensure_api_keys(site)
        click.secho("Course pauses", fg="green")
        _ensure_pauses(site, rows)
        click.secho("Outbound emails", fg="green")
        _ensure_outbound_emails()
        click.secho("Messaging configs", fg="green")
        _ensure_messaging_configs(site, organisation, users[LONG_EMAIL])
