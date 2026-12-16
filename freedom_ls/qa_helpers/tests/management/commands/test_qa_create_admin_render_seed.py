"""The admin render seed deletes data: only the keys, emails and pauses it owns.

qa_helpers is otherwise untested developer tooling. This seed is the exception
because each re-run replaces its own API keys, OutboundEmail rows and course
pauses; a wrong lookup would delete someone else's.
"""

from __future__ import annotations

from typing import cast

import pytest

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers") or app_not_installed("freedom_ls.api"):
    pytest.skip("qa_helpers or api not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.api.factories import ApiKeyFactory
from freedom_ls.api.models import ApiKey
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.deadlines.models import CoursePause
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.models import Learner, LearnerCourseRegistration
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.mail.factories import OutboundEmailFactory
from freedom_ls.mail.models import OutboundEmail
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands.qa_create_admin_render_seed import (
    API_KEY_ACTIVE,
    API_KEY_REVOKED,
    LONG_EMAIL,
    PROGRESS_EMAIL,
    RESENDABLE_SUBJECT,
    _ensure_api_keys,
    _ensure_outbound_emails,
    _ensure_pauses,
    _ensure_progress,
    _progress_specs,
)
from freedom_ls.tests.factories import SiteFactory

pytestmark = [pytest.mark.fls_internal, pytest.mark.dev_tooling]


@pytest.mark.django_db
def test_api_keys_replace_only_the_seeds_own_keys_on_its_site(
    mock_site_context,
) -> None:
    other_site = SiteFactory()
    bystander = ApiKeyFactory(site=mock_site_context, name="Partner key")
    other_site_key = ApiKeyFactory(site=other_site, name=API_KEY_ACTIVE)
    stale = ApiKeyFactory(site=mock_site_context, name=API_KEY_ACTIVE)

    _ensure_api_keys(mock_site_context)

    assert not ApiKey._base_manager.filter(pk=stale.pk).exists()
    assert (
        ApiKey._base_manager.filter(pk__in=[bystander.pk, other_site_key.pk]).count()
        == 2
    )
    seeded = ApiKey._base_manager.filter(
        site=mock_site_context, name__in=[API_KEY_ACTIVE, API_KEY_REVOKED]
    )
    assert sorted(key.revoked_at is not None for key in seeded) == [False, True]


@pytest.mark.django_db
def test_outbound_emails_replace_only_the_seeds_own_rows() -> None:
    bystander = OutboundEmailFactory(subject="Reset your password")
    stale = OutboundEmailFactory(subject=RESENDABLE_SUBJECT)

    _ensure_outbound_emails()

    assert not OutboundEmail.objects.filter(pk=stale.pk).exists()
    assert OutboundEmail.objects.filter(pk=bystander.pk).exists()
    assert OutboundEmail.objects.filter(subject__startswith="QA render ").count() == 2


@pytest.mark.django_db
def test_pauses_replace_only_those_on_the_seeds_records(mock_site_context) -> None:
    open_on = cast(CourseProgress, CourseProgressFactory(site=mock_site_context))
    ended_on = cast(CourseProgress, CourseProgressFactory(site=mock_site_context))
    rows = {
        (PROGRESS_EMAIL, "functionality-demo-shuffled-quiz"): open_on,
        (LONG_EMAIL, "standard-markdown-demo-finance"): ended_on,
    }
    stale = CoursePauseFactory(site=mock_site_context, course_progress=open_on)
    bystander = CoursePauseFactory(site=mock_site_context)

    _ensure_pauses(mock_site_context, rows)

    assert not CoursePause._base_manager.filter(pk=stale.pk).exists()
    assert CoursePause._base_manager.filter(pk=bystander.pk).exists()
    assert (
        CoursePause._base_manager.filter(
            course_progress=open_on, ended_at__isnull=True
        ).count()
        == 1
    )
    assert (
        CoursePause._base_manager.filter(
            course_progress=ended_on, ended_at__isnull=False
        ).count()
        == 1
    )


@pytest.mark.django_db(transaction=True)
def test_progress_makes_a_deactivated_learner_active_and_registers_them(
    mock_site_context,
) -> None:
    organisation = get_default_organisation(mock_site_context)
    specs = _progress_specs()
    users = {email: UserFactory(email=email) for email in {s.email for s in specs}}
    for slug in {s.course_slug for s in specs}:
        CourseFactory(site=mock_site_context, slug=slug)
    _ensure_progress(mock_site_context, organisation, users)
    seeded = specs[0]
    learner = Learner._base_manager.get(
        user=users[seeded.email], organisation=organisation
    )
    LearnerFactory(
        user=learner.user,
        organisation=organisation,
        site=mock_site_context,
        is_active=False,
    )

    _ensure_progress(mock_site_context, organisation, users)

    learner.refresh_from_db()
    assert learner.is_active
    assert LearnerCourseRegistration._base_manager.filter(
        learner=learner, course__slug=seeded.course_slug, is_active=True
    ).exists()
