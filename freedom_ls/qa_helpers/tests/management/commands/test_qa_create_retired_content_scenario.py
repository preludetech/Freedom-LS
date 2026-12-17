"""The retired-content seed builds its own content in Your Brand, has a learner choose
the option it then retires, and runs alone, twice, or alongside the retire walkthrough."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import cast
from uuid import UUID

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.db.models import Model

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormProgress,
    FormQuestion,
    FormStrategy,
    QuestionAnswer,
    QuestionOption,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.qa_helpers.management.commands import (
    qa_create_retire_walkthrough_scenario as walkthrough,
)
from freedom_ls.qa_helpers.management.commands.qa_create_retired_content_scenario import (
    COHORT_NAME,
    LEARNERS,
)
from freedom_ls.qa_helpers.retirement import course_rows
from freedom_ls.qa_helpers.retirement_content import (
    COURSE_ONE_ID,
    COURSE_THREE_ID,
    COURSE_TWO_ID,
    OPTION_TO_RETIRE_ID,
    STACK_HEIGHT_QUESTION_ID,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

pytestmark = pytest.mark.dev_tooling

COMMAND = "qa_create_retired_content_scenario"
WALKTHROUGH_COMMAND = "qa_create_retire_walkthrough_scenario"
SEED_EMAILS = [spec.email for spec in LEARNERS]
WALKTHROUGH_EMAILS = [
    *(email for email, _first, _last in walkthrough.FRESH_LEARNERS),
    *(spec.email for spec in walkthrough.COHORT_LEARNERS),
]
COURSE_IDS = (COURSE_ONE_ID, COURSE_TWO_ID, COURSE_THREE_ID)
TEST_LOOKING = re.compile(r"Retire [AB]|Cohort [12]|qa\.|qa-|@example\.com")


@pytest.fixture
def qa_site(mock_site_context: object) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


@pytest.fixture
def unrelated_course(qa_site: Site) -> Course:
    """A course and quiz standing in for demo content the seed must leave alone."""
    UserFactory(email="demodev@email.com", superuser=True)
    course = cast(Course, CourseFactory(title="Unrelated course"))
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=0
    )
    quiz = cast(Form, FormFactory(strategy=FormStrategy.QUIZ))
    question = FormQuestionFactory(form_page=FormPageFactory(form=quiz))
    QuestionOptionFactory(question=question, correct=True)
    ContentCollectionItemFactory(collection_object=course, child_object=quiz, order=1)
    return course


def _run(command: str) -> None:
    call_command(command, "--site-name", "DemoDev")


def _rows_under(course_id: object) -> list[Model]:
    course = Course._base_manager.get(pk=course_id)
    return [row for queryset in course_rows(course).rows for row in queryset]


def _stamps() -> dict[tuple[str, object], object]:
    return {
        (type(row).__name__, row.pk): type(row)._base_manager.get(pk=row.pk).retired_at
        for course_id in COURSE_IDS
        for row in _rows_under(course_id)
    }


@dataclass(frozen=True)
class Snapshot:
    """Everything a second run must leave as the first run left it."""

    stamps: dict[tuple[str, object], object]
    row_counts: dict[str, int]
    work: dict[str, tuple[int, int, list[tuple[UUID, int, datetime | None]]]]


def _work(
    emails: list[str],
) -> dict[str, tuple[int, int, list[tuple[UUID, int, datetime | None]]]]:
    work = {}
    for email in emails:
        records = CourseProgress._base_manager.filter(learner__user__email=email)
        work[email] = (
            TopicProgress._base_manager.filter(
                course_progress__learner__user__email=email
            ).count(),
            FormProgress._base_manager.filter(user__email=email).count(),
            sorted(
                (record.course_id, record.progress_percentage, record.completed_time)
                for record in records
            ),
        )
    return work


def _snapshot() -> Snapshot:
    return Snapshot(
        stamps=_stamps(),
        row_counts={
            model.__name__: model._base_manager.count()
            for model in (
                Course,
                Topic,
                Form,
                FormQuestion,
                QuestionOption,
                TopicProgress,
                FormProgress,
                CourseProgress,
                CohortCourseRegistration,
                CohortMembership,
                Learner,
                User,
            )
        },
        work=_work(SEED_EMAILS),
    )


@pytest.fixture
def seeded(unrelated_course: Course) -> Course:
    _run(COMMAND)
    return unrelated_course


@pytest.fixture
def seeded_twice(unrelated_course: Course) -> tuple[Snapshot, Snapshot]:
    _run(COMMAND)
    first = _snapshot()
    _run(COMMAND)
    return first, _snapshot()


# transaction=True so commit hooks run inside the command, as they do on a real database.
@pytest.mark.django_db(transaction=True)
def test_a_second_run_moves_no_stamp_and_creates_no_row(
    seeded_twice: tuple[Snapshot, Snapshot],
) -> None:
    first, second = seeded_twice

    assert second.stamps == first.stamps
    assert second.row_counts == first.row_counts


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("email", SEED_EMAILS)
def test_a_second_run_leaves_each_learners_work_as_it_was(
    seeded_twice: tuple[Snapshot, Snapshot], email: str
) -> None:
    first, second = seeded_twice

    assert second.work[email] == first.work[email]


@pytest.mark.django_db(transaction=True)
def test_the_data_is_in_your_brand(seeded: Course) -> None:
    cohort = Cohort.objects.get(name=COHORT_NAME)
    learners = Learner.objects.filter(user__email__in=SEED_EMAILS)

    assert cohort.organisation.slug == YOUR_BRAND_SLUG
    assert learners.count() == 2
    assert {learner.organisation.slug for learner in learners} == {YOUR_BRAND_SLUG}


@pytest.mark.django_db(transaction=True)
def test_the_cohort_is_registered_on_all_three_courses_and_has_both_learners(
    seeded: Course,
) -> None:
    cohort = Cohort.objects.get(name=COHORT_NAME)

    assert {
        registration.course_id
        for registration in CohortCourseRegistration.objects.filter(cohort=cohort)
    } == set(COURSE_IDS)
    assert CohortMembership.objects.filter(cohort=cohort).count() == 2


@pytest.mark.django_db(transaction=True)
def test_no_name_or_email_reads_as_test_data(seeded: Course) -> None:
    users = User.objects.filter(email__in=SEED_EMAILS)
    cohorts = Cohort.objects.filter(name=COHORT_NAME)

    assert identities_that_read_as_test_data(users, cohorts) == []


@pytest.mark.django_db(transaction=True)
def test_no_created_identity_matches_the_test_looking_pattern(seeded: Course) -> None:
    users = User.objects.filter(email__in=SEED_EMAILS)
    texts = [
        *(user.email for user in users),
        *(f"{user.first_name} {user.last_name}" for user in users),
        COHORT_NAME,
    ]

    assert [text for text in texts if TEST_LOOKING.search(text)] == []


@pytest.mark.django_db(transaction=True)
def test_the_unrelated_course_stays_live(seeded: Course) -> None:
    owned = {
        (type(row), row.pk)
        for course_id in COURSE_IDS
        for row in _rows_under(course_id)
    }
    retired = {
        (type(row), row.pk)
        for course_id in COURSE_IDS
        for row in _rows_under(course_id)
        if type(row)._base_manager.get(pk=row.pk).retired_at is not None
    }

    assert retired <= owned
    assert Course._base_manager.get(pk=seeded.pk).retired_at is None
    assert {
        type(row)._base_manager.get(pk=row.pk).retired_at
        for row in _rows_under(seeded.pk)
    } == {None}


@pytest.mark.django_db(transaction=True)
def test_the_sitting_that_chose_the_retired_option_belongs_to_pieter_van_wyk(
    seeded: Course,
) -> None:
    answers = QuestionAnswer.objects.filter(
        selected_options__pk=OPTION_TO_RETIRE_ID,
        form_progress__completed_time__isnull=False,
    )

    assert [answer.form_progress.user.email for answer in answers] == [
        "pieter.vanwyk@yourbrand.test"
    ]


@pytest.mark.django_db(transaction=True)
def test_the_option_is_retired_and_its_question_is_live(seeded: Course) -> None:
    option = QuestionOption._base_manager.get(pk=OPTION_TO_RETIRE_ID)
    question = FormQuestion._base_manager.get(pk=STACK_HEIGHT_QUESTION_ID)

    assert option.retired_at is not None
    assert question.retired_at is None


@pytest.mark.django_db(transaction=True)
def test_amara_osei_answered_every_question_correctly(seeded: Course) -> None:
    sitting = FormProgress.objects.get(
        user__email="amara.osei@yourbrand.test", completed_time__isnull=False
    )

    assert OPTION_TO_RETIRE_ID not in {
        option.pk
        for answer in sitting.answers.all()
        for option in answer.selected_options.all()
    }


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    ("first_command", "second_command", "first_emails", "second_emails"),
    [
        (COMMAND, WALKTHROUGH_COMMAND, SEED_EMAILS, WALKTHROUGH_EMAILS),
        (WALKTHROUGH_COMMAND, COMMAND, WALKTHROUGH_EMAILS, SEED_EMAILS),
    ],
    ids=["retired-content-first", "walkthrough-first"],
)
def test_the_two_seeds_run_in_either_order_without_touching_each_others_rows(
    unrelated_course: Course,
    first_command: str,
    second_command: str,
    first_emails: list[str],
    second_emails: list[str],
) -> None:
    _run(first_command)
    first_stamps = _stamps()
    first_work = _work(first_emails)
    first_cohorts = set(
        CohortMembership.objects.filter(
            learner__user__email__in=first_emails
        ).values_list("cohort_id", flat=True)
    )

    _run(second_command)
    second_cohorts = set(
        CohortMembership.objects.filter(
            learner__user__email__in=second_emails
        ).values_list("cohort_id", flat=True)
    )

    assert first_cohorts
    assert second_cohorts
    assert first_cohorts.isdisjoint(second_cohorts)
    assert _stamps() == first_stamps
    assert _work(first_emails) == first_work
