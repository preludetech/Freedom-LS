from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
import time_machine

from django.db.models import OuterRef
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import (
    EarlierRunError,
    LearnerRegistrationProgress,
    completed_collection_item_ids_by_course_progress,
    completion_instants,
    course_progress_by_course_for,
    course_progress_for,
    course_progress_ids_for_users,
    earlier_run_expression,
    earlier_runs_for_learner,
    inactive_registrations_for_learner,
    is_earlier_run,
    registrations_with_progress_for_learner,
    require_current_run,
    started_course_exists,
)
from freedom_ls.learner_progress.tests.helpers import (
    course_progress_record,
    earlier_run_record,
)
from freedom_ls.learner_progress.utils import ensure_course_progress_record

# The bulk resolver must agree with the single-course one, course for course.
#
# ``course_progress_by_course_for`` restates ``learner_for_course``'s resolution
# order in Python so a listing does not pay two queries per course. Restating an
# order is how two read paths drift apart, so the tests below pin the bulk answer
# to the single-course answer rather than to a hand-written expectation.


def _backdate(
    registration: CohortCourseRegistration | LearnerCourseRegistration,
    when: datetime,
) -> None:
    """Set registered_at directly, bypassing auto_now_add's save-time override."""
    type(registration).objects.filter(pk=registration.pk).update(registered_at=when)


@pytest.mark.django_db
class TestAgreesWithCourseProgressFor:
    def test_no_registration_leaves_the_course_out(self, mock_site_context):
        course: Course = CourseFactory()
        user = UserFactory()

        assert course_progress_by_course_for(user, [course]) == {}

    def test_a_registration_with_no_record_leaves_the_course_out(
        self, mock_site_context
    ):
        course: Course = CourseFactory()
        user = UserFactory()
        LearnerCourseRegistrationFactory(
            learner=LearnerFactory(user=user), course=course
        )

        assert course_progress_by_course_for(user, [course]) == {}

    def test_an_individual_registration_yields_its_record(self, mock_site_context):
        course: Course = CourseFactory()
        user = UserFactory()
        learner = LearnerFactory(user=user)
        registration = LearnerCourseRegistrationFactory(learner=learner, course=course)
        record = ensure_course_progress_record(learner, course, registration)

        assert course_progress_by_course_for(user, [course]) == {course.id: record}

    def test_a_mixed_set_of_courses_matches_the_single_course_resolver(
        self, mock_site_context
    ):
        """Four courses, four different shapes, one call: every answer agrees."""
        user = UserFactory()
        learner = LearnerFactory(user=user)
        cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)

        cohort_only: Course = CourseFactory(title="Cohort only", slug="cohort-only")
        individual_only: Course = CourseFactory(
            title="Individual only", slug="individual-only"
        )
        both_grants: Course = CourseFactory(title="Both grants", slug="both-grants")
        unregistered: Course = CourseFactory(title="Unregistered", slug="unregistered")

        ensure_course_progress_record(
            learner,
            cohort_only,
            CohortCourseRegistrationFactory(cohort=cohort, course=cohort_only),
        )
        ensure_course_progress_record(
            learner,
            individual_only,
            LearnerCourseRegistrationFactory(learner=learner, course=individual_only),
        )
        ensure_course_progress_record(
            learner,
            both_grants,
            CohortCourseRegistrationFactory(cohort=cohort, course=both_grants),
        )
        ensure_course_progress_record(
            learner,
            both_grants,
            LearnerCourseRegistrationFactory(learner=learner, course=both_grants),
        )

        courses = [cohort_only, individual_only, both_grants, unregistered]
        bulk = course_progress_by_course_for(user, courses)

        assert bulk == {
            course.id: course_progress_for(user, course)
            for course in courses
            if course_progress_for(user, course) is not None
        }

    def test_an_inactive_cohort_is_skipped_and_the_individual_record_wins(
        self, mock_site_context
    ):
        course: Course = CourseFactory()
        user = UserFactory()
        learner = LearnerFactory(user=user)
        cohort = CohortFactory(organisation=learner.organisation, is_active=False)
        CohortMembershipFactory(learner=learner, cohort=cohort)
        ensure_course_progress_record(
            learner,
            course,
            CohortCourseRegistrationFactory(cohort=cohort, course=course),
        )
        individual_record = ensure_course_progress_record(
            learner,
            course,
            LearnerCourseRegistrationFactory(learner=learner, course=course),
        )

        assert course_progress_by_course_for(user, [course]) == {
            course.id: individual_record
        }

    def test_the_cohort_record_wins_over_the_individual_one(self, mock_site_context):
        course: Course = CourseFactory()
        user = UserFactory()
        learner = LearnerFactory(user=user)
        cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)
        cohort_record = ensure_course_progress_record(
            learner,
            course,
            CohortCourseRegistrationFactory(cohort=cohort, course=course),
        )
        ensure_course_progress_record(
            learner,
            course,
            LearnerCourseRegistrationFactory(learner=learner, course=course),
        )

        assert course_progress_by_course_for(user, [course]) == {
            course.id: cohort_record
        }

    def test_the_newest_cohort_registration_decides(self, mock_site_context):
        course: Course = CourseFactory()
        user = UserFactory()
        learner = LearnerFactory(user=user)
        older_cohort = CohortFactory(organisation=learner.organisation)
        newer_cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=older_cohort)
        CohortMembershipFactory(learner=learner, cohort=newer_cohort)
        older_registration = CohortCourseRegistrationFactory(
            cohort=older_cohort, course=course
        )
        _backdate(older_registration, timezone.now() - timedelta(days=7))
        newer_registration = CohortCourseRegistrationFactory(
            cohort=newer_cohort, course=course
        )
        ensure_course_progress_record(learner, course, older_registration)
        newer_record = ensure_course_progress_record(
            learner, course, newer_registration
        )

        assert course_progress_by_course_for(user, [course]) == {
            course.id: newer_record
        }

    def test_a_lapsed_registration_loses_to_an_active_one_in_another_organisation(
        self, mock_site_context
    ):
        """An active registration wins on recency's own terms, not despite them.

        One person studying through two organisations holds two Learner rows and
        so can hold two individual registrations for one course.
        """
        course: Course = CourseFactory()
        user = UserFactory()
        lapsed_learner = LearnerFactory(user=user)
        current_learner = LearnerFactory(user=user)
        lapsed = LearnerCourseRegistrationFactory(
            learner=lapsed_learner, course=course, is_active=False
        )
        ensure_course_progress_record(lapsed_learner, course, lapsed)
        current = LearnerCourseRegistrationFactory(
            learner=current_learner, course=course, is_active=True
        )
        _backdate(current, timezone.now() - timedelta(days=30))
        current_record = ensure_course_progress_record(current_learner, course, current)

        assert course_progress_by_course_for(user, [course]) == {
            course.id: current_record
        }
        assert course_progress_for(user, course) == current_record

    def test_another_learners_record_is_never_returned(self, mock_site_context):
        course: Course = CourseFactory()
        stranger = UserFactory()
        stranger_learner = LearnerFactory(user=stranger)
        ensure_course_progress_record(
            stranger_learner,
            course,
            LearnerCourseRegistrationFactory(learner=stranger_learner, course=course),
        )

        assert course_progress_by_course_for(UserFactory(), [course]) == {}


@pytest.mark.django_db
class TestCourseProgressByCourseForQueryCount:
    """Three queries whatever the course count -- that is the whole point of it.

    A resolver that quietly looped over ``course_progress_for`` would pass every
    agreement test above and still put two queries per course on the dashboard.
    """

    @pytest.mark.parametrize("course_count", [1, 8])
    def test_cost_does_not_grow_with_the_number_of_courses(
        self, mock_site_context, django_assert_max_num_queries, course_count
    ):
        user = UserFactory()
        learner = LearnerFactory(user=user)
        cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)
        courses: list[Course] = []
        for n in range(course_count):
            course: Course = CourseFactory(title=f"Course {n}", slug=f"course-{n}")
            ensure_course_progress_record(
                learner,
                course,
                CohortCourseRegistrationFactory(cohort=cohort, course=course),
            )
            LearnerCourseRegistrationFactory(learner=learner, course=course)
            courses.append(course)

        with django_assert_max_num_queries(3):
            resolved = course_progress_by_course_for(user, courses)

        assert len(resolved) == course_count

    def test_other_cohort_members_records_are_not_fetched(
        self, mock_site_context, django_assert_max_num_queries
    ):
        """A cohort registration grants a record to every member, so filtering
        on the registration alone hydrates the whole cohort and discards all
        but one row -- an O(members) cost on every dashboard render."""
        cohort = CohortFactory()
        course: Course = CourseFactory()
        registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)

        user = UserFactory()
        learner = LearnerFactory(user=user, organisation=cohort.organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)
        own_record = ensure_course_progress_record(learner, course, registration)

        for n in range(5):
            classmate = LearnerFactory(
                user=UserFactory(email=f"classmate-{n}@email.com"),
                organisation=cohort.organisation,
            )
            CohortMembershipFactory(learner=classmate, cohort=cohort)
            ensure_course_progress_record(classmate, course, registration)

        with django_assert_max_num_queries(3) as captured:
            assert course_progress_by_course_for(user, [course]) == {
                course.id: own_record
            }

        # The records read must name the learner, not just the registration.
        records_query = captured.captured_queries[-1]["sql"]
        assert learner.pk.hex in records_query.replace("-", "")


# Tests for course_progress_for, the single read path from a User to their
# live CourseProgress record for a course.


def _backdate_cohort_registration(
    registration: CohortCourseRegistration, when: datetime
) -> CohortCourseRegistration:
    """Set registered_at directly, bypassing auto_now_add's save-time override."""
    CohortCourseRegistration.objects.filter(pk=registration.pk).update(
        registered_at=when
    )
    registration.refresh_from_db()
    return registration


@pytest.mark.django_db
class TestCourseProgressFor:
    def test_no_registration_returns_none(self, mock_site_context):
        course = CourseFactory()
        user = UserFactory()

        assert course_progress_for(user, course) is None

    def test_registration_with_no_record_yet_returns_none(self, mock_site_context):
        course = CourseFactory()
        user = UserFactory()
        LearnerCourseRegistrationFactory(
            learner=LearnerFactory(user=user), course=course
        )

        assert course_progress_for(user, course) is None

    def test_resolves_to_the_cohort_record_when_a_learner_holds_both_grants(
        self, mock_site_context
    ):
        course = CourseFactory()
        user = UserFactory()
        learner = LearnerFactory(user=user)
        cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)
        cohort_registration = CohortCourseRegistrationFactory(
            cohort=cohort, course=course
        )
        individual_registration = LearnerCourseRegistrationFactory(
            learner=learner, course=course
        )
        cohort_record = CourseProgressFactory(
            learner=learner,
            course=course,
            learner_registration=None,
            cohort_registration=cohort_registration,
        )
        CourseProgressFactory(
            learner=learner,
            course=course,
            learner_registration=individual_registration,
        )

        assert course_progress_for(user, course) == cohort_record

    def test_the_newest_cohort_registration_decides_for_a_learner_in_two_cohorts(
        self, mock_site_context
    ):
        """Two cohorts both granting the course is a tie the ordering has to
        break the same way every call, or the learner's figures flip about."""
        course = CourseFactory()
        user = UserFactory()
        learner = LearnerFactory(user=user)
        older_cohort = CohortFactory(organisation=learner.organisation)
        newer_cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=older_cohort)
        CohortMembershipFactory(learner=learner, cohort=newer_cohort)
        older_registration = CohortCourseRegistrationFactory(
            cohort=older_cohort, course=course
        )
        _backdate_cohort_registration(
            older_registration, timezone.now() - timedelta(days=7)
        )
        newer_registration = CohortCourseRegistrationFactory(
            cohort=newer_cohort, course=course
        )
        CourseProgressFactory(
            learner=learner,
            course=course,
            learner_registration=None,
            cohort_registration=older_registration,
        )
        newer_record = CourseProgressFactory(
            learner=learner,
            course=course,
            learner_registration=None,
            cohort_registration=newer_registration,
        )

        assert course_progress_for(user, course) == newer_record


# ``registrations_with_progress_for_learner``: the learner quick view's feed.
#
# Covers both grant shapes (individual and through a cohort), a registration
# with no ``CourseProgress`` record yet, and that the helper stays cheap
# however many registrations there are.


@pytest.mark.django_db
def test_an_individual_registration_reports_its_course_and_no_cohort(
    mock_site_context,
):
    learner = LearnerFactory()
    course: Course = CourseFactory()
    registration = LearnerCourseRegistrationFactory(
        learner=learner, course=course, is_active=True
    )
    record = ensure_course_progress_record(learner, course, registration)
    record.progress_percentage = 40
    record.save(update_fields=["progress_percentage"])

    result = registrations_with_progress_for_learner(learner)

    assert result == [
        LearnerRegistrationProgress(
            course=course,
            cohort=None,
            registration=registration,
            progress_percentage=40,
            last_accessed_time=record.last_accessed_time,
        )
    ]


@pytest.mark.django_db
def test_a_registration_through_a_cohort_reports_the_cohort(mock_site_context):
    learner = LearnerFactory()
    cohort = CohortFactory(organisation=learner.organisation)
    CohortMembershipFactory(learner=learner, cohort=cohort)
    course: Course = CourseFactory()
    registration = CohortCourseRegistrationFactory(
        cohort=cohort, course=course, is_active=True
    )
    record = ensure_course_progress_record(learner, course, registration)

    result = registrations_with_progress_for_learner(learner)

    assert result == [
        LearnerRegistrationProgress(
            course=course,
            cohort=cohort,
            registration=registration,
            progress_percentage=record.progress_percentage,
            last_accessed_time=record.last_accessed_time,
        )
    ]


@pytest.mark.django_db
def test_an_inactive_cohorts_registration_is_skipped_and_the_individual_one_reported(
    mock_site_context,
):
    learner = LearnerFactory()
    cohort = CohortFactory(organisation=learner.organisation, is_active=False)
    CohortMembershipFactory(learner=learner, cohort=cohort)
    course: Course = CourseFactory()
    CohortCourseRegistrationFactory(cohort=cohort, course=course, is_active=True)
    registration = LearnerCourseRegistrationFactory(
        learner=learner, course=course, is_active=True
    )

    result = registrations_with_progress_for_learner(learner)

    assert result == [
        LearnerRegistrationProgress(
            course=course,
            cohort=None,
            registration=registration,
            progress_percentage=None,
            last_accessed_time=None,
        )
    ]


@pytest.mark.django_db
def test_a_registration_with_no_progress_record_reports_none_fields(
    mock_site_context,
):
    learner = LearnerFactory()
    course: Course = CourseFactory()
    registration = LearnerCourseRegistrationFactory(
        learner=learner, course=course, is_active=True
    )

    result = registrations_with_progress_for_learner(learner)

    assert result == [
        LearnerRegistrationProgress(
            course=course,
            cohort=None,
            registration=registration,
            progress_percentage=None,
            last_accessed_time=None,
        )
    ]


@pytest.mark.django_db
def test_an_inactive_registration_is_excluded(mock_site_context):
    learner = LearnerFactory()
    course: Course = CourseFactory()
    LearnerCourseRegistrationFactory(learner=learner, course=course, is_active=False)

    assert registrations_with_progress_for_learner(learner) == []


@pytest.mark.django_db
def test_a_second_organisations_learner_for_the_same_user_is_ignored(
    mock_site_context,
):
    user = UserFactory()
    learner = LearnerFactory(user=user)
    other_learner = LearnerFactory(user=user)
    course: Course = CourseFactory()
    LearnerCourseRegistrationFactory(
        learner=other_learner, course=course, is_active=True
    )

    assert registrations_with_progress_for_learner(learner) == []


@pytest.mark.django_db
class TestQueryCost:
    """Five queries whatever the number of registrations -- the loop below
    must never issue one more per row."""

    @pytest.mark.parametrize("registration_count", [1, 5])
    def test_query_count_stays_at_five(
        self, mock_site_context, django_assert_max_num_queries, registration_count
    ):
        learner = LearnerFactory()
        cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)
        for n in range(registration_count):
            individual_course: Course = CourseFactory(
                title=f"Individual {n}", slug=f"individual-{n}"
            )
            individual_registration = LearnerCourseRegistrationFactory(
                learner=learner, course=individual_course, is_active=True
            )
            ensure_course_progress_record(
                learner, individual_course, individual_registration
            )
            cohort_course: Course = CourseFactory(
                title=f"Cohort {n}", slug=f"cohort-{n}"
            )
            cohort_registration = CohortCourseRegistrationFactory(
                cohort=cohort, course=cohort_course, is_active=True
            )
            ensure_course_progress_record(learner, cohort_course, cohort_registration)

        with django_assert_max_num_queries(5):
            result = registrations_with_progress_for_learner(learner)

        assert len(result) == registration_count * 2


@pytest.mark.django_db
@pytest.mark.parametrize(
    "progress_fields",
    [
        {"started_at": timezone.now()},
        {"progress_percentage": 10},
        {"completed_time": timezone.now()},
    ],
)
def test_started_course_exists_is_true_for_each_sign_of_progress(
    mock_site_context, progress_fields
):
    # Arrange
    progress = CourseProgressFactory(**progress_fields)
    learners = Learner.objects.filter(pk=progress.learner_id)

    # Act
    started = learners.filter(
        started_course_exists(OuterRef("pk"), progress.course_id)
    ).exists()

    # Assert
    assert started is True


@pytest.mark.django_db
def test_started_course_exists_is_false_for_a_fresh_record(mock_site_context):
    # Arrange
    progress = CourseProgressFactory()
    learners = Learner.objects.filter(pk=progress.learner_id)

    # Act
    started = learners.filter(
        started_course_exists(OuterRef("pk"), progress.course_id)
    ).exists()

    # Assert
    assert started is False


@pytest.mark.django_db
def test_started_course_exists_reads_a_record_minted_by_a_cohort_registration(
    mock_site_context,
):
    # Arrange
    cohort_registration = CohortCourseRegistrationFactory()
    learner = LearnerFactory()
    progress = CourseProgressFactory(
        learner=learner,
        course=cohort_registration.course,
        learner_registration=None,
        cohort_registration=cohort_registration,
        progress_percentage=10,
    )

    # Act
    started = (
        Learner.objects.filter(pk=learner.pk)
        .filter(started_course_exists(OuterRef("pk"), progress.course_id))
        .exists()
    )

    # Assert
    assert started is True


@pytest.mark.django_db
def test_completion_instants_reads_a_topics_complete_time(mock_site_context):
    done = datetime(2026, 3, 5, 9, 0, tzinfo=UTC)
    progress = TopicProgressFactory(complete_time=done)
    TopicProgressFactory(course_progress=progress.course_progress, complete_time=None)

    result = completion_instants([progress.course_progress_id])

    assert result == {(progress.course_progress_id, progress.collection_item_id): done}


@pytest.mark.django_db
def test_completion_instants_reads_a_surveys_first_completed_attempt(mock_site_context):
    first = datetime(2026, 3, 5, 9, 0, tzinfo=UTC)
    attempt = CourseFormAttemptFactory(form_progress__completed_time=first)
    CourseFormAttemptFactory(
        course_progress=attempt.course_progress,
        collection_item=attempt.collection_item,
        form_progress__form=attempt.form_progress.form,
        form_progress__completed_time=first + timedelta(days=2),
    )

    result = completion_instants([attempt.course_progress_id])

    assert result == {(attempt.course_progress_id, attempt.collection_item_id): first}


@pytest.mark.django_db
def test_completion_instants_skips_an_attempt_still_open(mock_site_context):
    attempt = CourseFormAttemptFactory()

    assert completion_instants([attempt.course_progress_id]) == {}


@pytest.mark.django_db
def test_completion_instants_uses_the_earliest_passing_attempt_of_a_quiz(
    mock_site_context, course_with_scored_quiz, sit_quiz
):
    course, form, question, right, wrong = course_with_scored_quiz()
    record = course_progress_record(course, UserFactory())
    with time_machine.travel(datetime(2026, 3, 1, tzinfo=UTC), tick=False):
        sit_quiz(record, form, question, wrong)
    with time_machine.travel(datetime(2026, 3, 2, tzinfo=UTC), tick=False):
        sit_quiz(record, form, question, right)
    with time_machine.travel(datetime(2026, 3, 3, tzinfo=UTC), tick=False):
        sit_quiz(record, form, question, right)
    item = ContentCollectionItem.objects.get(collection_id=course.pk, child_id=form.pk)

    result = completion_instants([record.pk])

    assert result == {(record.pk, item.pk): datetime(2026, 3, 2, tzinfo=UTC)}


@pytest.mark.django_db
def test_completion_instants_leaves_out_a_quiz_that_was_only_failed(
    mock_site_context, course_with_scored_quiz, sit_quiz
):
    course, form, question, _, wrong = course_with_scored_quiz()
    record = course_progress_record(course, UserFactory())
    sit_quiz(record, form, question, wrong)

    assert completion_instants([record.pk]) == {}


@pytest.mark.django_db
@pytest.mark.parametrize("cohort", [False, True])
def test_a_restart_makes_the_run_it_replaced_an_earlier_run(
    mock_site_context: object, cohort: bool
) -> None:
    earlier = earlier_run_record(cohort=cohort)
    current = course_progress_for(earlier.learner.user, earlier.course)
    assert current is not None

    assert is_earlier_run(earlier) is True
    assert is_earlier_run(current) is False
    assert list(
        CourseProgress.objects.filter(earlier_run_expression(), learner=earlier.learner)
    ) == [earlier]


@pytest.mark.django_db
def test_a_record_nobody_restarted_is_not_an_earlier_run(
    mock_site_context: object,
) -> None:
    record = CourseProgressFactory()

    require_current_run(record)

    assert is_earlier_run(record) is False


@pytest.mark.django_db
@pytest.mark.parametrize("cohort", [False, True])
def test_require_current_run_refuses_an_earlier_run(
    mock_site_context: object, cohort: bool
) -> None:
    earlier = earlier_run_record(cohort=cohort)

    with pytest.raises(EarlierRunError):
        require_current_run(earlier)


@pytest.mark.django_db
@pytest.mark.parametrize("cohort", [False, True])
def test_earlier_runs_pair_the_closed_run_with_its_own_record(
    mock_site_context: object, cohort: bool
) -> None:
    earlier = earlier_run_record(cohort=cohort)

    (run,) = earlier_runs_for_learner(earlier.learner)

    assert run.registration.course_id == earlier.course_id
    assert run.progress_percentage == earlier.progress_percentage
    assert (run.cohort is not None) is cohort


@pytest.mark.django_db
@pytest.mark.parametrize("cohort", [False, True])
def test_earlier_runs_leave_out_the_current_run(
    mock_site_context: object, cohort: bool
) -> None:
    earlier = earlier_run_record(cohort=cohort)

    current = registrations_with_progress_for_learner(earlier.learner)
    runs = earlier_runs_for_learner(earlier.learner)

    assert {entry.registration.pk for entry in current}.isdisjoint(
        {entry.registration.pk for entry in runs}
    )


@pytest.mark.django_db
def test_a_learner_nobody_restarted_has_no_earlier_runs(
    mock_site_context: object,
) -> None:
    registration = LearnerCourseRegistrationFactory()

    assert earlier_runs_for_learner(registration.learner) == []


@pytest.mark.django_db
def test_a_cohort_joined_after_a_restart_adds_no_second_current_run(
    mock_site_context: object,
) -> None:
    """A learner restarted on a course who then joins a second cohort holding it
    has one current run, the restart registration. The later cohort's
    registration used to appear as a second current run."""
    course = CourseFactory()
    earlier = earlier_run_record(cohort=True, course=course)
    learner = earlier.learner
    later_cohort = CohortFactory(organisation=learner.organisation)
    later_registration = CohortCourseRegistrationFactory(
        cohort=later_cohort, course=course
    )
    CohortMembershipFactory(cohort=later_cohort, learner=learner)

    current = registrations_with_progress_for_learner(learner)
    earlier_runs = earlier_runs_for_learner(learner)

    assert [type(entry.registration) for entry in current] == [
        LearnerCourseRegistration
    ]
    assert later_registration.pk not in {e.registration.pk for e in earlier_runs}
    assert is_earlier_run(earlier) is True
    assert (
        CourseProgress.objects.filter(
            earlier_run_expression(), cohort_registration=later_registration
        ).count()
        == 0
    )


@pytest.mark.django_db
def test_bulk_completion_reads_topic_and_form_placements_per_record(mock_site_context):
    topic_done = TopicProgressFactory(complete_time=datetime(2026, 3, 5, tzinfo=UTC))
    TopicProgressFactory(course_progress=topic_done.course_progress, complete_time=None)
    form_done = CourseFormAttemptFactory(
        form_progress__completed_time=datetime(2026, 3, 6, tzinfo=UTC)
    )

    result = completed_collection_item_ids_by_course_progress(
        [topic_done.course_progress_id, form_done.course_progress_id]
    )

    assert result == {
        topic_done.course_progress_id: {topic_done.collection_item_id},
        form_done.course_progress_id: {form_done.collection_item_id},
    }


@pytest.mark.django_db
def test_bulk_completion_leaves_out_records_not_asked_for(mock_site_context):
    asked = TopicProgressFactory(complete_time=datetime(2026, 3, 5, tzinfo=UTC))
    TopicProgressFactory(complete_time=datetime(2026, 3, 5, tzinfo=UTC))

    result = completed_collection_item_ids_by_course_progress(
        [asked.course_progress_id]
    )

    assert list(result) == [asked.course_progress_id]


def _learner_with_cohort_and_individual_record(
    course: Course,
) -> tuple[Learner, CourseProgress, CourseProgress]:
    learner: Learner = LearnerFactory()
    cohort = CohortFactory(organisation=learner.organisation)
    CohortMembershipFactory(learner=learner, cohort=cohort)
    cohort_record = ensure_course_progress_record(
        learner,
        course,
        CohortCourseRegistrationFactory(cohort=cohort, course=course),
    )
    individual_record = ensure_course_progress_record(
        learner,
        course,
        LearnerCourseRegistrationFactory(learner=learner, course=course),
    )
    return learner, cohort_record, individual_record


@pytest.mark.django_db
def test_record_ids_for_a_learner_with_cohort_and_individual_resolve_to_the_cohort_record(
    mock_site_context,
):
    course: Course = CourseFactory()
    learner, cohort_record, _ = _learner_with_cohort_and_individual_record(course)

    result = course_progress_ids_for_users(
        mock_site_context, {(learner.user_id, course.pk)}
    )

    assert result == {(learner.user_id, course.pk): cohort_record.pk}


@pytest.mark.django_db
def test_record_ids_for_a_restarted_learner_resolve_to_the_restart_record(
    mock_site_context,
):
    course: Course = CourseFactory()
    learner, _, _ = _learner_with_cohort_and_individual_record(course)
    restart_course(learner, course, actor=UserFactory(), reason="Fresh start")
    expected = course_progress_for(learner.user, course)

    result = course_progress_ids_for_users(
        mock_site_context, {(learner.user_id, course.pk)}
    )

    assert expected is not None
    assert result == {(learner.user_id, course.pk): expected.pk}


@pytest.mark.django_db
def test_record_ids_for_two_learners_resolve_in_a_fixed_number_of_queries(
    mock_site_context, django_assert_max_num_queries
):
    course: Course = CourseFactory()
    first, first_cohort_record, _ = _learner_with_cohort_and_individual_record(course)
    second, second_cohort_record, _ = _learner_with_cohort_and_individual_record(course)

    with django_assert_max_num_queries(4):
        result = course_progress_ids_for_users(
            mock_site_context, {(first.user_id, course.pk), (second.user_id, course.pk)}
        )

    assert result == {
        (first.user_id, course.pk): first_cohort_record.pk,
        (second.user_id, course.pk): second_cohort_record.pk,
    }


@pytest.mark.django_db
def test_an_inactive_individual_registration_is_paired_with_its_record(
    mock_site_context: object,
) -> None:
    record = CourseProgressFactory(progress_percentage=40)
    record.learner_registration.is_active = False
    record.learner_registration.save(update_fields=["is_active"])

    (entry,) = inactive_registrations_for_learner(record.learner)

    assert entry.registration.pk == record.learner_registration_id
    assert entry.cohort is None
    assert entry.progress_percentage == 40


@pytest.mark.django_db
def test_an_inactive_registration_without_a_record_has_no_progress(
    mock_site_context: object,
) -> None:
    registration = LearnerCourseRegistrationFactory(is_active=False)

    (entry,) = inactive_registrations_for_learner(registration.learner)

    assert entry.registration.pk == registration.pk
    assert entry.progress_percentage is None


@pytest.mark.django_db
def test_active_and_superseded_registrations_are_not_inactive_registrations(
    mock_site_context: object,
) -> None:
    earlier = earlier_run_record(cohort=False)
    LearnerCourseRegistration.objects.filter(pk=earlier.learner_registration_id).update(
        is_active=False
    )
    LearnerCourseRegistrationFactory(learner=earlier.learner, is_active=True)

    assert inactive_registrations_for_learner(earlier.learner) == []


@pytest.mark.django_db
def test_inactive_registrations_cost_a_fixed_number_of_queries(
    mock_site_context: object, django_assert_max_num_queries
) -> None:
    learner = LearnerFactory()
    for _ in range(4):
        LearnerCourseRegistrationFactory(learner=learner, is_active=False)

    with django_assert_max_num_queries(4):
        entries = inactive_registrations_for_learner(learner)

    assert len(entries) == 4
