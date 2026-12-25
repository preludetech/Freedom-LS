from __future__ import annotations

import re

import pytest

from django.contrib.sites.models import Site
from django.utils import timezone

from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import ContentCollectionItem, Course, Topic
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import RunStartReason
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.tests.helpers import (
    cohort_record,
    cohort_registration,
    make_move_world,
)
from freedom_ls.learner_progress.utils import (
    OTHER_COURSE_REGISTRATION_MESSAGE,
    calculate_course_progress_percentage,
    completable_items,
    ensure_course_progress_record,
    ensure_course_progress_records_for_cohort_registration,
    move_progress_preview,
    plan_progress_carry,
)
from freedom_ls.site_aware_models.models import _thread_locals
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.retire import retire

# Tests for ensure_course_progress_record and the cohort fan-out.
#
# Mirrors the shape of the ensure_learner tests: the idempotent get-or-create half and
# the site provenance it must not get from the ambient request.


@pytest.mark.django_db
class TestEnsureCourseProgressRecord:
    def test_calling_twice_creates_one_record(self, mock_site_context):
        course = CourseFactory()
        learner = LearnerFactory()
        registration = LearnerCourseRegistrationFactory(learner=learner, course=course)

        ensure_course_progress_record(learner, course, registration)
        ensure_course_progress_record(learner, course, registration)

        assert (
            CourseProgress.objects.filter(
                learner=learner, learner_registration=registration
            ).count()
            == 1
        )

    def test_calling_twice_returns_the_same_row(self, mock_site_context):
        course = CourseFactory()
        learner = LearnerFactory()
        registration = LearnerCourseRegistrationFactory(learner=learner, course=course)

        first = ensure_course_progress_record(learner, course, registration)
        second = ensure_course_progress_record(learner, course, registration)

        assert first.pk == second.pk

    def test_an_existing_record_is_returned_untouched(self, mock_site_context):
        """No timestamp reset and no grant re-pointing -- the idempotency rule
        is "leave it alone", so get_or_create and not update_or_create."""
        course = CourseFactory()
        learner = LearnerFactory()
        registration = LearnerCourseRegistrationFactory(learner=learner, course=course)
        existing = ensure_course_progress_record(learner, course, registration)
        existing.progress_percentage = 42
        existing.save(update_fields=["progress_percentage"])

        returned = ensure_course_progress_record(learner, course, registration)

        assert returned.pk == existing.pk
        assert returned.progress_percentage == 42

    def test_a_second_registration_mints_a_second_record(self, mock_site_context):
        """Idempotent on the registration, not on (learner, course): a
        learner already holding a cohort-granted record who is then
        registered individually gets a second record, because a second grant
        is a second enrolment."""
        course = CourseFactory()
        learner = LearnerFactory()
        cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)
        cohort_registration = CohortCourseRegistrationFactory(
            cohort=cohort, course=course
        )
        individual_registration = LearnerCourseRegistrationFactory(
            learner=learner, course=course
        )

        ensure_course_progress_record(learner, course, cohort_registration)
        ensure_course_progress_record(learner, course, individual_registration)

        assert CourseProgress.objects.filter(learner=learner).count() == 2

    def test_raises_when_the_registration_is_for_a_different_course(
        self, mock_site_context
    ):
        course = CourseFactory()
        other_course = CourseFactory()
        learner = LearnerFactory()
        registration = LearnerCourseRegistrationFactory(
            learner=learner, course=other_course
        )

        with pytest.raises(
            ValueError, match=re.escape(OTHER_COURSE_REGISTRATION_MESSAGE)
        ):
            ensure_course_progress_record(learner, course, registration)

        assert not CourseProgress.objects.filter(learner=learner).exists()

    def test_site_comes_from_learner_site_with_no_ambient_request(
        self, mock_site_context
    ):
        """A management command, a bulk import or a signal fired under a
        foreign ambient site has no request to read the site from."""
        course = CourseFactory()
        learner = LearnerFactory()
        registration = LearnerCourseRegistrationFactory(learner=learner, course=course)

        del _thread_locals.request
        record = ensure_course_progress_record(learner, course, registration)

        assert record.site_id == learner.site_id

    def test_site_comes_from_learner_site_under_a_foreign_ambient_site(
        self, mock_site_context
    ):
        """The learner is not always in the site the current request is for.
        Using the site-aware manager for the lookup half of get_or_create
        would AND the ambient site onto the query, miss the row created
        below, and attempt a second INSERT -- raising IntegrityError on
        one_course_progress_per_learner_registration."""
        learner = LearnerFactory(organisation__site=SiteFactory())
        course = CourseFactory()
        registration = LearnerCourseRegistrationFactory(learner=learner, course=course)

        first = ensure_course_progress_record(learner, course, registration)
        second = ensure_course_progress_record(learner, course, registration)

        assert first.pk == second.pk
        assert first.site_id == learner.site_id
        assert first.site_id != mock_site_context.id
        assert (
            CourseProgress._base_manager.filter(
                learner=learner, learner_registration=registration
            ).count()
            == 1
        )


@pytest.mark.django_db
class TestEnsureCourseProgressRecordsForCohortRegistration:
    def test_covers_exactly_the_active_members(self, mock_site_context):
        course = CourseFactory()
        active_learner = LearnerFactory()
        organisation = active_learner.organisation
        cohort = CohortFactory(organisation=organisation)
        removed_learner = LearnerFactory(organisation=organisation, is_active=False)
        CohortMembershipFactory(learner=active_learner, cohort=cohort)
        CohortMembershipFactory(learner=removed_learner, cohort=cohort)
        registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)

        ensure_course_progress_records_for_cohort_registration(registration)

        records = CourseProgress.objects.filter(cohort_registration=registration)
        assert set(records.values_list("learner_id", flat=True)) == {active_learner.id}

    def test_site_comes_from_each_members_learner_site_under_a_foreign_ambient_site(
        self, mock_site_context
    ):
        """The bulk_create bypasses save(), so it has no _set_site_from_request
        to fall back on either -- every record it mints must carry its own
        member's site, not whatever site the request happens to be for."""
        course = CourseFactory()
        learner = LearnerFactory(organisation__site=SiteFactory())
        cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)
        registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)

        ensure_course_progress_records_for_cohort_registration(registration)

        record = CourseProgress._base_manager.get(
            learner=learner, cohort_registration=registration
        )
        assert record.site_id == learner.site_id
        assert record.site_id != mock_site_context.id

    def test_a_member_added_later_gets_a_record_when_re_run(self, mock_site_context):
        course = CourseFactory()
        first_learner = LearnerFactory()
        organisation = first_learner.organisation
        cohort = CohortFactory(organisation=organisation)
        CohortMembershipFactory(learner=first_learner, cohort=cohort)
        registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
        ensure_course_progress_records_for_cohort_registration(registration)

        second_learner = LearnerFactory(organisation=organisation)
        CohortMembershipFactory(learner=second_learner, cohort=cohort)
        ensure_course_progress_records_for_cohort_registration(registration)

        records = CourseProgress.objects.filter(cohort_registration=registration)
        assert set(records.values_list("learner_id", flat=True)) == {
            first_learner.id,
            second_learner.id,
        }

    def test_firing_twice_creates_one_record_per_member_and_raises_nothing(
        self, mock_site_context
    ):
        course = CourseFactory()
        learner = LearnerFactory()
        cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)
        registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
        ensure_course_progress_records_for_cohort_registration(registration)

        ensure_course_progress_records_for_cohort_registration(registration)

        assert (
            CourseProgress.objects.filter(cohort_registration=registration).count() == 1
        )

    def test_a_member_who_already_holds_the_record_is_skipped(self, mock_site_context):
        course = CourseFactory()
        learner = LearnerFactory()
        cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)
        registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
        existing = CourseProgressFactory(
            learner=learner,
            course=course,
            learner_registration=None,
            cohort_registration=registration,
        )

        ensure_course_progress_records_for_cohort_registration(registration)

        records = CourseProgress.objects.filter(cohort_registration=registration)
        assert list(records.values_list("id", flat=True)) == [existing.id]


@pytest.mark.django_db
class TestPlanProgressCarry:
    def test_names_each_shared_course_with_the_further_percentage(
        self, mock_site_context
    ):
        world = make_move_world()
        course = CourseFactory()
        _, record = cohort_record(world, world.source, course, 80)
        destination_registration, existing = cohort_record(
            world, world.destination, course, 20
        )

        [carry] = plan_progress_carry(world.learner, world.source, world.destination)

        assert (
            carry.record,
            carry.destination_registration,
            carry.existing,
            carry.continues_at,
        ) == (record, destination_registration, existing, 80)

    def test_has_no_existing_record_when_the_destination_holds_none(
        self, mock_site_context
    ):
        world = make_move_world()
        course = CourseFactory()
        cohort_record(world, world.source, course, 30)
        cohort_registration(world.destination, course)

        [carry] = plan_progress_carry(world.learner, world.source, world.destination)

        assert (carry.existing, carry.continues_at) == (None, 30)

    def test_yields_nothing_for_courses_only_one_side_grants(self, mock_site_context):
        world = make_move_world()
        cohort_record(world, world.source, CourseFactory(), 30)
        cohort_registration(world.destination, CourseFactory())

        assert plan_progress_carry(world.learner, world.source, world.destination) == []

    def test_skips_a_record_whose_cohort_registration_a_restart_closed(
        self, mock_site_context: Site
    ) -> None:
        world = make_move_world()
        course = CourseFactory()
        source_registration, _ = cohort_record(world, world.source, course, 80)
        cohort_registration(world.destination, course)
        LearnerCourseRegistrationFactory(
            learner=world.learner,
            course=course,
            start_reason=RunStartReason.RESTARTED,
            restart_reason="Fresh start",
            previous_cohort_registration=source_registration,
        )

        assert plan_progress_carry(world.learner, world.source, world.destination) == []


@pytest.mark.django_db
class TestMoveProgressPreview:
    def test_names_each_shared_course_with_the_continuing_percentage(
        self, mock_site_context
    ):
        world = make_move_world()
        course = CourseFactory()
        cohort_record(world, world.source, course, 20)
        cohort_record(world, world.destination, course, 80)

        [outcome] = move_progress_preview(
            world.learner, world.source, world.destination
        )

        assert (outcome.course, outcome.progress_percentage) == (course, 80)

    def test_names_nothing_for_a_course_only_one_side_grants(self, mock_site_context):
        world = make_move_world()
        cohort_record(world, world.source, CourseFactory(), 30)

        assert (
            move_progress_preview(world.learner, world.source, world.destination) == []
        )

    def test_a_record_minted_concurrently_does_not_stop_the_fan_out(
        self, mock_site_context, monkeypatch
    ):
        """A member's own catch-up can mint their record between the exclude
        and the insert; every other member still gets theirs."""
        course = CourseFactory()
        racing_learner = LearnerFactory()
        other_learner = LearnerFactory(organisation=racing_learner.organisation)
        cohort = CohortFactory(organisation=racing_learner.organisation)
        CohortMembershipFactory(learner=racing_learner, cohort=cohort)
        CohortMembershipFactory(learner=other_learner, cohort=cohort)
        registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
        manager = CourseProgress._base_manager
        original_bulk_create = manager.bulk_create

        def bulk_create_after_a_concurrent_mint(objs, *args, **kwargs):
            ensure_course_progress_record(racing_learner, course, registration)
            return original_bulk_create(objs, *args, **kwargs)

        monkeypatch.setattr(manager, "bulk_create", bulk_create_after_a_concurrent_mint)

        ensure_course_progress_records_for_cohort_registration(registration)

        records = CourseProgress.objects.filter(cohort_registration=registration)
        assert sorted(records.values_list("learner_id", flat=True)) == sorted(
            [racing_learner.id, other_learner.id]
        )


@pytest.fixture
def two_topic_course(mock_site_context: object) -> tuple[Course, Topic, Topic]:
    course: Course = CourseFactory()
    first: Topic = TopicFactory()
    second: Topic = TopicFactory()
    course.items.create(child=first, order=0)
    course.items.create(child=second, order=1)
    return course, first, second


@pytest.mark.django_db
def test_calculate_course_progress_percentage_leaves_a_retired_child_out_of_the_denominator(
    two_topic_course: tuple[Course, Topic, Topic],
) -> None:
    course, first, second = two_topic_course
    done = {ContentCollectionItem.objects.get(child_id=first.pk).pk}
    retire(second)

    percentage = calculate_course_progress_percentage(
        Course.objects.get(pk=course.pk), done
    )

    assert percentage == 100


@pytest.mark.django_db
def test_completable_items_omits_a_retired_child(
    two_topic_course: tuple[Course, Topic, Topic],
) -> None:
    course, first, second = two_topic_course
    retire(first)

    items = completable_items(Course.objects.get(pk=course.pk))

    assert [item.child for item in items] == [second]


@pytest.mark.django_db
def test_retiring_a_child_leaves_a_completed_course_progress_completed(
    two_topic_course: tuple[Course, Topic, Topic],
) -> None:
    course, first, _ = two_topic_course
    completed_at = timezone.now()
    record = CourseProgressFactory(course=course, completed_time=completed_at)
    retire(first)

    record.refresh_from_db()

    assert record.completed_time == completed_at
