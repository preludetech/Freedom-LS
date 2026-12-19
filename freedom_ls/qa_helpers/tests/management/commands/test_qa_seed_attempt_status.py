"""The seeder rebuilds its own courses, cohort, learners and sittings on every
run, and its sittings are counted by the attempt rule."""

from __future__ import annotations

import click
import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.utils import timezone

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.models import Form, FormProgress
from freedom_ls.learner_progress.attempts import AttemptRefusal, attempt_decision
from freedom_ls.learner_progress.queries import course_progress_for
from freedom_ls.tests.factories import SiteFactory

pytestmark = pytest.mark.dev_tooling

ASHA_EMAIL = "qa_attempt_asha@email.com"


@pytest.fixture
def qa_site(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    UserFactory(email="demodev@email.com", superuser=True)
    return site


def _asha_refusals() -> dict[str, tuple[int, AttemptRefusal | None]]:
    course = Course.objects.get(slug="attempt-status-qa")
    record = course_progress_for(User.objects.get(email=ASHA_EMAIL), course)
    assert record is not None
    now = timezone.now()
    decisions = {}
    for item in course.viewable_collection_items():
        form = item.child
        assert isinstance(form, Form)
        decision = attempt_decision(record, item, form, now)
        decisions[form.title] = (decision.used, decision.refusal)
    return decisions


@pytest.mark.django_db
def test_a_rerun_replaces_every_record_the_previous_run_made(qa_site: Site) -> None:
    call_command("qa_seed_attempt_status")
    first_run = set(FormProgress.objects.values_list("pk", flat=True))

    call_command("qa_seed_attempt_status")

    sittings = FormProgress.objects.all()
    assert sittings.count() == 12
    assert first_run.isdisjoint(sittings.values_list("pk", flat=True))
    assert User.objects.filter(email__startswith="qa_attempt_").count() == 3
    assert (
        Course.objects.filter(slug__in=("attempt-status-qa", "plain-qa-course")).count()
        == 2
    )
    assert _asha_refusals() == {
        "Spent quiz": (3, AttemptRefusal.NO_ATTEMPTS_LEFT),
        "Waiting quiz": (1, AttemptRefusal.WAITING),
        "Open quiz": (2, None),
        "Passed on last quiz": (1, AttemptRefusal.PASSED),
        "Recertification quiz": (1, AttemptRefusal.WAITING),
        "Unlimited quiz": (2, None),
    }


@pytest.mark.django_db
def test_a_learner_email_taken_on_another_site_stops_the_run_and_keeps_that_user(
    qa_site: Site,
) -> None:
    outsider = UserFactory(email=ASHA_EMAIL, site=SiteFactory())

    with pytest.raises(click.ClickException, match=ASHA_EMAIL):
        call_command("qa_seed_attempt_status")

    assert User._base_manager.filter(pk=outsider.pk).exists()


@pytest.mark.django_db
def test_the_retry_window_quiz_title_reads_as_a_real_one(qa_site: Site) -> None:
    call_command("qa_seed_attempt_status")

    course = Course.objects.get(slug="attempt-status-qa")
    titles = [item.child.title for item in course.viewable_collection_items()]
    assert "Recertification quiz" in titles
    assert "Wait-only quiz" not in titles
