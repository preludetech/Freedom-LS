"""The retire walkthrough seed builds three courses of its own in Your Brand, registers
named people on them, writes their work and retires part of the content with one stamp."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import cast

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
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.qa_helpers.management.commands.qa_create_retire_walkthrough_scenario import (
    COHORT_LEARNERS,
    COHORT_NAME,
    FRESH_LEARNERS,
)
from freedom_ls.qa_helpers.retirement import course_rows
from freedom_ls.qa_helpers.retirement_content import (
    COURSE_ONE_ID,
    COURSE_THREE_ID,
    COURSE_TWO_ID,
    DAMAGED_GOODS_QUESTION_ID,
    OPTION_TO_RETIRE_ID,
    QUESTION_TO_RETIRE_ID,
    TOPIC_TO_RETIRE_ID,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import (
    YOUR_BRAND_SLUG,
    ensure_your_brand_organisation,
)

pytestmark = pytest.mark.dev_tooling

SEED_EMAILS = [
    *(email for email, _first, _last in FRESH_LEARNERS),
    *(spec.email for spec in COHORT_LEARNERS),
]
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


@pytest.fixture
def seeded(unrelated_course: Course) -> Course:
    call_command("qa_create_retire_walkthrough_scenario", "--site-name", "DemoDev")
    return unrelated_course


def _progress(email: str, course_id: object) -> CourseProgress:
    return CourseProgress._base_manager.get(
        learner__user__email=email, course_id=course_id
    )


def _retired_ats(rows: list[Model]) -> set[object]:
    return {type(row)._base_manager.get(pk=row.pk).retired_at for row in rows}


def _rows_under(course_id: object) -> list[Model]:
    course = Course._base_manager.get(pk=course_id)
    return [row for queryset in course_rows(course).rows for row in queryset]


def _all_retired_rows() -> list[Model]:
    return [
        row
        for course_id in (COURSE_ONE_ID, COURSE_TWO_ID, COURSE_THREE_ID)
        for row in _rows_under(course_id)
        if type(row)._base_manager.get(pk=row.pk).retired_at is not None
    ]


# transaction=True so commit hooks run inside the command, as they do on a real database.
@pytest.mark.django_db(transaction=True)
def test_course_three_and_everything_under_it_share_one_stamp(seeded: Course) -> None:
    stamps = _retired_ats(_rows_under(COURSE_THREE_ID))

    assert len(stamps) == 1
    assert None not in stamps


@pytest.mark.django_db(transaction=True)
def test_the_topic_the_question_and_the_option_share_the_courses_stamp(
    seeded: Course,
) -> None:
    course_stamp = Course._base_manager.get(pk=COURSE_THREE_ID).retired_at
    rows: list[Model] = [
        Topic._base_manager.get(pk=TOPIC_TO_RETIRE_ID),
        FormQuestion._base_manager.get(pk=QUESTION_TO_RETIRE_ID),
        *QuestionOption._base_manager.filter(question_id=QUESTION_TO_RETIRE_ID),
        QuestionOption._base_manager.get(pk=OPTION_TO_RETIRE_ID),
    ]

    assert _retired_ats(rows) == {course_stamp}


@pytest.mark.django_db(transaction=True)
def test_only_the_planned_rows_of_courses_one_and_two_are_retired(
    seeded: Course,
) -> None:
    retired = [
        row
        for course_id in (COURSE_ONE_ID, COURSE_TWO_ID)
        for row in _rows_under(course_id)
        if type(row)._base_manager.get(pk=row.pk).retired_at is not None
    ]

    assert sorted(type(row).__name__ for row in retired) == [
        "FormQuestion",
        "QuestionOption",
        "QuestionOption",
        "QuestionOption",
        "QuestionOption",
        "Topic",
    ]
    assert TOPIC_TO_RETIRE_ID in {row.pk for row in retired}


@pytest.mark.django_db(transaction=True)
def test_the_unrelated_course_and_what_is_under_it_stay_live(seeded: Course) -> None:
    course_ids = {COURSE_ONE_ID, COURSE_TWO_ID, COURSE_THREE_ID}
    owned = {
        (type(row), row.pk)
        for course_id in course_ids
        for row in _rows_under(course_id)
    }
    retired = {(type(row), row.pk) for row in _all_retired_rows()}

    assert retired <= owned
    assert Course._base_manager.get(pk=seeded.pk).retired_at is None
    assert _retired_ats(_rows_under(seeded.pk)) == {None}


@pytest.mark.django_db(transaction=True)
def test_a_retired_course_keeps_the_percentage_its_learner_reached(
    seeded: Course,
) -> None:
    record = _progress("yusuf.karim@yourbrand.test", COURSE_THREE_ID)

    assert record.progress_percentage == 29


@pytest.mark.django_db(transaction=True)
def test_the_retired_topic_leaves_the_course_one_percentage_at_half(
    seeded: Course,
) -> None:
    record = _progress("ingrid.olsen@yourbrand.test", COURSE_ONE_ID)

    assert record.progress_percentage == 50


@pytest.mark.django_db(transaction=True)
def test_two_completed_sittings_chose_the_wrong_answer_on_the_retired_question(
    seeded: Course,
) -> None:
    answers = QuestionAnswer.objects.filter(
        question_id=DAMAGED_GOODS_QUESTION_ID,
        form_progress__completed_time__isnull=False,
        selected_options__text="Back on the shelf",
    )

    assert answers.count() == 2


@pytest.mark.django_db(transaction=True)
def test_each_cohort_member_has_three_registrations_through_the_cohort(
    seeded: Course,
) -> None:
    cohort = Cohort.objects.get(name=COHORT_NAME)

    assert CohortCourseRegistration.objects.filter(cohort=cohort).count() == 3
    assert CohortMembership.objects.filter(cohort=cohort).count() == 3
    assert (
        CourseProgress._base_manager.filter(
            learner__user__email__in=[spec.email for spec in COHORT_LEARNERS]
        ).count()
        == 9
    )


@pytest.mark.django_db(transaction=True)
def test_the_cohort_stays_active_only_on_the_seeds_courses_after_an_earlier_version(
    qa_site: Site, unrelated_course: Course
) -> None:
    organisation = ensure_your_brand_organisation(qa_site)
    cohort = CohortFactory(name=COHORT_NAME, organisation=organisation)
    CohortCourseRegistrationFactory(cohort=cohort, course=unrelated_course)
    CohortMembershipFactory(
        learner__user=UserFactory(email=COHORT_LEARNERS[0].email),
        learner__organisation=organisation,
        cohort=cohort,
    )
    assert CourseProgress._base_manager.filter(course=unrelated_course).exists()

    call_command("qa_create_retire_walkthrough_scenario", "--site-name", "DemoDev")

    assert set(
        CohortCourseRegistration.objects.filter(
            cohort=cohort, is_active=True
        ).values_list("course_id", flat=True)
    ) == {COURSE_ONE_ID, COURSE_TWO_ID, COURSE_THREE_ID}


@pytest.mark.django_db(transaction=True)
def test_the_data_is_in_your_brand(seeded: Course) -> None:
    cohort = Cohort.objects.get(name=COHORT_NAME)
    learners = Learner.objects.filter(user__email__in=SEED_EMAILS)

    assert cohort.organisation.slug == YOUR_BRAND_SLUG
    assert {learner.organisation.slug for learner in learners} == {YOUR_BRAND_SLUG}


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
def test_the_fresh_learners_have_no_sitting(seeded: Course) -> None:
    emails = [email for email, _first, _last in FRESH_LEARNERS]

    assert FormProgress.objects.filter(user__email__in=emails).count() == 0


@dataclass(frozen=True)
class Snapshot:
    """Everything a second run must leave as the first run left it."""

    stamps: dict[tuple[str, object], object]
    row_counts: dict[str, int]
    work: dict[str, tuple[int, int, list[tuple[object, int, object]]]]


def _snapshot() -> Snapshot:
    owned = [
        row
        for course_id in (COURSE_ONE_ID, COURSE_TWO_ID, COURSE_THREE_ID)
        for row in _rows_under(course_id)
    ]
    work = {}
    for email in SEED_EMAILS:
        records = CourseProgress._base_manager.filter(learner__user__email=email)
        work[email] = (
            TopicProgress._base_manager.filter(
                course_progress__learner__user__email=email
            ).count(),
            FormProgress._base_manager.filter(user__email=email).count(),
            sorted(
                (
                    record.course_id,
                    record.progress_percentage,
                    record.completed_time,
                )
                for record in records
            ),
        )
    return Snapshot(
        stamps={
            (type(row).__name__, row.pk): type(row)
            ._base_manager.get(pk=row.pk)
            .retired_at
            for row in owned
        },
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
        work=work,
    )


@pytest.fixture
def seeded_twice(unrelated_course: Course) -> tuple[Snapshot, Snapshot]:
    call_command("qa_create_retire_walkthrough_scenario", "--site-name", "DemoDev")
    first = _snapshot()
    call_command("qa_create_retire_walkthrough_scenario", "--site-name", "DemoDev")
    return first, _snapshot()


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
