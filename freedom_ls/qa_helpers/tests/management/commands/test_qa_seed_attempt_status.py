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
from freedom_ls.content_engine.models import ContentCollectionItem, Course, Topic
from freedom_ls.form_engine.models import Form, FormProgress, FormQuestion
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_progress.attempts import AttemptRefusal, attempt_decision
from freedom_ls.learner_progress.queries import course_progress_for
from freedom_ls.qa_helpers.tests.seed_identity import identities_that_read_as_test_data
from freedom_ls.tests.factories import SiteFactory

pytestmark = pytest.mark.dev_tooling

LEARNER_EMAILS = (
    "zinhle.mabuza@yourbrand.test",
    "marcus.whitfield@yourbrand.test",
    "priya.venkat@yourbrand.test",
)
ASHA_EMAIL = LEARNER_EMAILS[0]
ATTEMPT_COURSE_SLUG = "flight-deck-procedures"
PLAIN_COURSE_SLUG = "aviation-safety-basics"
COHORT_NAME = "Flight deck procedures intake"


@pytest.fixture
def qa_site(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    UserFactory(email="demodev@email.com", superuser=True)
    return site


def _asha_refusals() -> dict[str, tuple[int, AttemptRefusal | None]]:
    course = Course.objects.get(slug=ATTEMPT_COURSE_SLUG)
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
    assert User.objects.filter(email__in=LEARNER_EMAILS).count() == 3
    assert (
        Course.objects.filter(slug__in=(ATTEMPT_COURSE_SLUG, PLAIN_COURSE_SLUG)).count()
        == 2
    )
    assert _asha_refusals() == {
        "Instrument interpretation": (3, AttemptRefusal.NO_ATTEMPTS_LEFT),
        "Radio procedures": (1, AttemptRefusal.WAITING),
        "Pre-flight checks": (2, None),
        "Emergency procedures": (1, AttemptRefusal.PASSED),
        "Annual recertification": (1, AttemptRefusal.WAITING),
        "Aviation safety awareness": (2, None),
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
def test_the_seed_builds_a_flight_deck_course_for_a_cohort(qa_site: Site) -> None:
    call_command("qa_seed_attempt_status")

    course = Course.objects.get(slug=ATTEMPT_COURSE_SLUG)
    titles = [item.child.title for item in course.viewable_collection_items()]
    assert course.title == "Flight deck procedures"
    assert titles == [
        "Instrument interpretation",
        "Radio procedures",
        "Pre-flight checks",
        "Emergency procedures",
        "Annual recertification",
        "Aviation safety awareness",
    ]
    assert Course.objects.get(slug=PLAIN_COURSE_SLUG).title == "Aviation safety basics"
    assert Cohort.objects.filter(name=COHORT_NAME).count() == 1


@pytest.mark.django_db
def test_a_second_run_leaves_the_same_row_counts(qa_site: Site) -> None:
    call_command("qa_seed_attempt_status")
    counts = (
        Course.objects.count(),
        ContentCollectionItem.objects.count(),
        Form.objects.count(),
        Topic.objects.count(),
        User.objects.count(),
        Cohort.objects.count(),
    )

    call_command("qa_seed_attempt_status")

    assert (
        Course.objects.count(),
        ContentCollectionItem.objects.count(),
        Form.objects.count(),
        Topic.objects.count(),
        User.objects.count(),
        Cohort.objects.count(),
    ) == counts


@pytest.mark.django_db
def test_nothing_the_seed_built_reads_as_test_data(qa_site: Site) -> None:
    call_command("qa_seed_attempt_status")

    courses = Course.objects.filter(slug__in=(ATTEMPT_COURSE_SLUG, PLAIN_COURSE_SLUG))
    forms = Form.objects.filter(slug__startswith=ATTEMPT_COURSE_SLUG)
    assert forms.count() == 6
    assert (
        identities_that_read_as_test_data(
            User.objects.filter(email__in=LEARNER_EMAILS),
            Cohort.objects.filter(name=COHORT_NAME),
            courses=courses,
            topics=Topic.objects.all(),
            forms=forms,
            form_questions=FormQuestion.objects.filter(form_page__form__in=forms),
        )
        == []
    )
