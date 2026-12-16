"""Tests for learner_management.utils.is_registered_for_course and its
queryset-level mirror, learner_management.queries.is_registered_for_course_expression.

Both functions answer the same question -- direct registration or cohort
registration, gated on an active Learner. One gates the player, the other
gates catalogue listings, and a learner must never see a course in one and be
refused by the other, so every scenario they share is asserted through both
at once via ``_assert_both_agree``. Only the cases one function has and the
other does not get their own test."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import cast

import pytest
import time_machine

from django.contrib.auth.models import AnonymousUser
from django.contrib.sites.models import Site
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course, CourseAudience
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    StaffMember,
)
from freedom_ls.learner_management.queries import (
    CourseNotOpenError,
    CourseRetiredError,
    is_registered_for_course_expression,
)
from freedom_ls.learner_management.utils import (
    deactivate_cohort_registration,
    ensure_learner,
    ensure_staff_member,
    get_or_create_staff_member,
    is_registered_for_course,
    register_cohort_for_course,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.audit_assertions import assert_entry
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.retire import retire
from freedom_ls.webhooks.models import WebhookEvent


def _register_via_cohort(learner: Learner, course: Course) -> Cohort:
    """Put ``learner`` in a new cohort and register that cohort for ``course``.
    Returns the cohort so a caller can add a second member to it."""
    cohort = cast(
        Cohort,
        CohortFactory(organisation=learner.organisation, name=f"Cohort {uuid.uuid4()}"),
    )
    CohortMembershipFactory(learner=learner, cohort=cohort)
    CohortCourseRegistrationFactory(cohort=cohort, course=course, is_active=True)
    return cohort


def _expression_result(user: User, course: Course) -> bool:
    """Evaluate is_registered_for_course_expression for one course."""
    return bool(
        Course.objects.filter(pk=course.pk)
        .annotate(_registered=is_registered_for_course_expression(user))
        .get()
        ._registered
    )


def _assert_both_agree(user: User, course: Course, *, expected: bool) -> None:
    assert is_registered_for_course(user, course) is expected
    assert _expression_result(user, course) is expected


@pytest.mark.django_db
class TestDirectRegistration:
    def test_active_registration_held_by_an_active_learner_grants_access(
        self, mock_site_context
    ):
        course = CourseFactory()
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(learner=learner, course=course, is_active=True)

        _assert_both_agree(learner.user, course, expected=True)

    def test_inactive_registration_grants_nothing(self, mock_site_context):
        course = CourseFactory()
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(
            learner=learner, course=course, is_active=False
        )

        _assert_both_agree(learner.user, course, expected=False)

    def test_removed_learner_grants_nothing_though_registration_is_active(
        self, mock_site_context
    ):
        """An active registration held by a deactivated Learner grants nothing:
        records are preserved, but access is switched off."""
        course = CourseFactory()
        learner = LearnerFactory(is_active=False)
        LearnerCourseRegistrationFactory(learner=learner, course=course, is_active=True)

        _assert_both_agree(learner.user, course, expected=False)

    def test_reactivating_a_removed_learner_restores_access(self, mock_site_context):
        course = CourseFactory()
        learner = LearnerFactory(is_active=False)
        LearnerCourseRegistrationFactory(learner=learner, course=course, is_active=True)

        learner.is_active = True
        learner.save()

        _assert_both_agree(learner.user, course, expected=True)


@pytest.mark.django_db
class TestCohortRegistration:
    def test_active_cohort_registration_grants_access(self, mock_site_context):
        course = CourseFactory()
        learner = LearnerFactory()
        _register_via_cohort(learner, course)

        _assert_both_agree(learner.user, course, expected=True)

    def test_removed_learner_grants_nothing_through_a_cohort(self, mock_site_context):
        course = CourseFactory()
        learner = LearnerFactory(is_active=False)
        _register_via_cohort(learner, course)

        _assert_both_agree(learner.user, course, expected=False)

    def test_a_second_active_member_grants_nothing_to_the_removed_one(
        self, mock_site_context
    ):
        """Pins the split-filter hazard: both cohort conditions -- membership
        by this user and that membership's Learner being active -- must be
        evaluated against the *same* joined membership row. A cohort holding
        the deactivated learner's membership alongside a second, unrelated,
        active learner's membership must not grant access to the deactivated one.
        """
        course = CourseFactory()
        removed_learner = LearnerFactory(is_active=False)
        cohort = _register_via_cohort(removed_learner, course)
        CohortMembershipFactory(
            learner=LearnerFactory(organisation=removed_learner.organisation),
            cohort=cohort,
        )

        _assert_both_agree(removed_learner.user, course, expected=False)


@pytest.mark.django_db
class TestInactiveCohort:
    def test_a_member_of_an_inactive_cohort_has_no_access_through_it(
        self, mock_site_context
    ):
        course = CourseFactory()
        learner = LearnerFactory()
        cohort = _register_via_cohort(learner, course)
        cohort.is_active = False
        cohort.save()

        _assert_both_agree(learner.user, course, expected=False)

    def test_an_individual_registration_still_grants_access(self, mock_site_context):
        course = CourseFactory()
        learner = LearnerFactory()
        cohort = _register_via_cohort(learner, course)
        cohort.is_active = False
        cohort.save()
        LearnerCourseRegistrationFactory(learner=learner, course=course, is_active=True)

        _assert_both_agree(learner.user, course, expected=True)

    def test_an_active_registration_in_a_second_cohort_still_grants_access(
        self, mock_site_context
    ):
        course = CourseFactory()
        learner = LearnerFactory()
        inactive_cohort = _register_via_cohort(learner, course)
        inactive_cohort.is_active = False
        inactive_cohort.save()
        _register_via_cohort(learner, course)

        _assert_both_agree(learner.user, course, expected=True)

    def test_reactivating_the_cohort_restores_access(self, mock_site_context):
        course = CourseFactory()
        learner = LearnerFactory()
        cohort = _register_via_cohort(learner, course)
        cohort.is_active = False
        cohort.save()

        cohort.is_active = True
        cohort.save()

        _assert_both_agree(learner.user, course, expected=True)


@pytest.mark.django_db
class TestNoRegistration:
    def test_a_user_with_no_registration_at_all_has_no_access(self, mock_site_context):
        course = CourseFactory()
        user = UserFactory()

        _assert_both_agree(user, course, expected=False)

    def test_a_registration_for_another_course_grants_nothing_for_this_one(
        self, mock_site_context
    ):
        course = CourseFactory()
        other_course = CourseFactory()
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(
            learner=learner, course=other_course, is_active=True
        )

        _assert_both_agree(learner.user, course, expected=False)

    def test_anonymous_user_is_not_registered(self, mock_site_context):
        """Only is_registered_for_course takes a request user directly; the
        expression is always built for an authenticated learner's queryset."""
        course = CourseFactory()

        assert is_registered_for_course(AnonymousUser(), course) is False


# Tests for ensure_learner, the idempotent get-or-create helper.


@pytest.mark.django_db
class TestEnsureLearner:
    """Arranged with Learner.objects.create, not LearnerFactory: the factory
    delegates to ensure_learner, so building the starting state with it would
    test the function against itself."""

    def test_calling_twice_creates_one_row(self, mock_site_context):
        user = UserFactory()
        organisation = OrganisationFactory()

        ensure_learner(user, organisation)
        ensure_learner(user, organisation)

        assert Learner.objects.filter(user=user, organisation=organisation).count() == 1

    def test_calling_twice_returns_the_same_row(self, mock_site_context):
        user = UserFactory()
        organisation = OrganisationFactory()

        first = ensure_learner(user, organisation)
        second = ensure_learner(user, organisation)

        assert first.pk == second.pk

    def test_leaves_a_deactivated_learner_deactivated(self, mock_site_context):
        user = UserFactory()
        organisation = OrganisationFactory()
        learner = Learner.objects.create(
            user=user, organisation=organisation, is_active=False
        )

        returned = ensure_learner(user, organisation)

        learner.refresh_from_db()
        assert returned.pk == learner.pk
        assert learner.is_active is False

    def test_finds_the_existing_row_when_a_different_site_is_ambient(
        self, mock_site_context
    ):
        """The organisation being handled is not always the site the current
        request is for. Using the site-aware manager for the lookup half of
        get_or_create would AND the ambient site onto the query, miss the
        row created below, and attempt a second INSERT — raising
        IntegrityError on unique_learner_per_organisation. A test that only
        calls ensure_learner once passes against that broken version too."""
        user = UserFactory()
        organisation = OrganisationFactory(site=SiteFactory())

        ensure_learner(user, organisation)
        ensure_learner(user, organisation)

        assert (
            Learner._base_manager.filter(user=user, organisation=organisation).count()
            == 1
        )


# Tests for ensure_staff_member, the get-or-create gate helper.
#
# Like ensure_learner, this never reactivates an existing row: a deactivated
# member must stay deactivated until someone explicitly reactivates them.


@pytest.mark.django_db
class TestEnsureStaffMember:
    """Arranged with StaffMember.objects.create, not
    StaffMemberFactory: the factory is a thin wrapper over the model,
    but building starting state through the function under test would still
    test it against itself, so a raw create keeps the arrangement independent."""

    def test_creates_a_row(self, mock_site_context):
        user = UserFactory()
        organisation = OrganisationFactory()

        member = ensure_staff_member(user, organisation)

        assert member.pk is not None
        assert member.user == user
        assert member.organisation == organisation
        assert member.is_active is True

    def test_returns_an_existing_active_row_unchanged(self, mock_site_context):
        user = UserFactory()
        organisation = OrganisationFactory()
        existing = StaffMember.objects.create(
            user=user, organisation=organisation, is_active=True
        )

        returned = ensure_staff_member(user, organisation)

        assert returned.pk == existing.pk
        assert (
            StaffMember.objects.filter(user=user, organisation=organisation).count()
            == 1
        )

    def test_returns_an_inactive_row_still_inactive(self, mock_site_context):
        user = UserFactory()
        organisation = OrganisationFactory()
        existing = StaffMember.objects.create(
            user=user, organisation=organisation, is_active=False
        )

        returned = ensure_staff_member(user, organisation)

        assert returned.pk == existing.pk
        assert returned.is_active is False

    def test_finds_the_existing_row_when_a_different_site_is_ambient(
        self, mock_site_context
    ):
        """Mirrors ensure_learner's own version of this test: the lookup must
        use _base_manager, or an ambient site foreign to the organisation
        being handled makes get_or_create miss the row below and attempt a
        second INSERT, raising IntegrityError on
        unique_member_per_organisation."""
        user = UserFactory()
        organisation = OrganisationFactory(site=SiteFactory())

        ensure_staff_member(user, organisation)
        ensure_staff_member(user, organisation)

        assert (
            StaffMember._base_manager.filter(
                user=user, organisation=organisation
            ).count()
            == 1
        )


@pytest.mark.django_db
class TestGetOrCreateStaffMember:
    def test_reports_creation_once_and_never_reactivates(self, mock_site_context):
        user = UserFactory()
        organisation = OrganisationFactory()

        first, created_first = get_or_create_staff_member(user, organisation)
        first.is_active = False
        first.save()
        second, created_second = get_or_create_staff_member(user, organisation)

        assert (created_first, created_second) == (True, False)
        assert second.pk == first.pk
        assert second.is_active is False


@pytest.mark.django_db
class TestCohortRegistrationWebhooks:
    def test_registering_records_a_cohort_registration_added_event(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        cohort = CohortFactory()
        course = CourseFactory()

        with django_capture_on_commit_callbacks(execute=True):
            register_cohort_for_course(cohort, course)

        event = WebhookEvent._base_manager.get()
        assert event.event_type == "cohort_registration.added"
        assert event.site_id == cohort.site_id
        assert event.payload == {
            "organisation_id": str(cohort.organisation_id),
            "cohort_id": str(cohort.pk),
            "course_id": str(course.pk),
            "course_title": course.title,
        }

    def test_registering_again_records_nothing_more(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = CohortCourseRegistrationFactory()

        with django_capture_on_commit_callbacks(execute=True):
            register_cohort_for_course(registration.cohort, registration.course)

        assert WebhookEvent._base_manager.count() == 0

    def test_unregistering_records_a_course_unregistered_event(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = CohortCourseRegistrationFactory()

        with django_capture_on_commit_callbacks(execute=True):
            deactivate_cohort_registration(registration)

        event = WebhookEvent._base_manager.get()
        assert event.event_type == "cohort_registration.deactivated"

    def test_unregistering_an_inactive_registration_records_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = CohortCourseRegistrationFactory(is_active=False)

        with django_capture_on_commit_callbacks(execute=True):
            deactivate_cohort_registration(registration)

        assert WebhookEvent._base_manager.count() == 0

    def test_reactivating_records_one_cohort_registration_reactivated_event(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = CohortCourseRegistrationFactory(is_active=False)

        with django_capture_on_commit_callbacks(execute=True):
            register_cohort_for_course(registration.cohort, registration.course)

        event = WebhookEvent._base_manager.get()
        assert event.event_type == "cohort_registration.reactivated"


@pytest.mark.django_db
class TestRegisterCohortForCourse:
    def test_a_fresh_pair_gets_an_active_registration(self, mock_site_context):
        cohort = CohortFactory()
        course = CourseFactory()

        changed = register_cohort_for_course(cohort, course)

        registration = CohortCourseRegistration.objects.get(
            cohort=cohort, course=course
        )
        assert (changed, registration.is_active) == (True, True)

    def test_registering_again_after_unregistering_reuses_the_row(
        self, mock_site_context
    ):
        registration = CohortCourseRegistrationFactory()
        deactivate_cohort_registration(registration)

        changed = register_cohort_for_course(registration.cohort, registration.course)

        registration.refresh_from_db()
        assert (changed, registration.is_active) == (True, True)
        assert CohortCourseRegistration.objects.count() == 1

    def test_registering_an_already_registered_pair_reports_no_change(
        self, mock_site_context
    ):
        registration = CohortCourseRegistrationFactory()

        changed = register_cohort_for_course(registration.cohort, registration.course)

        assert changed is False

    def test_unregistering_an_active_registration_reports_a_change(
        self, mock_site_context
    ):
        registration = CohortCourseRegistrationFactory()

        assert deactivate_cohort_registration(registration) is True

    def test_unregistering_an_inactive_registration_reports_no_change(
        self, mock_site_context
    ):
        registration = CohortCourseRegistrationFactory(is_active=False)

        assert deactivate_cohort_registration(registration) is False

    def test_unregistering_advances_updated_at(self, mock_site_context):
        with time_machine.travel(datetime(2020, 1, 1, tzinfo=UTC)):
            registration = CohortCourseRegistrationFactory()
        before = registration.updated_at

        deactivate_cohort_registration(registration)

        registration.refresh_from_db()
        assert registration.updated_at > before

    def test_reactivating_advances_updated_at(self, mock_site_context):
        with time_machine.travel(datetime(2020, 1, 1, tzinfo=UTC)):
            registration = CohortCourseRegistrationFactory(is_active=False)
        before = registration.updated_at

        register_cohort_for_course(registration.cohort, registration.course)

        registration.refresh_from_db()
        assert registration.updated_at > before

    def test_unregistering_deactivates_the_registration(self, mock_site_context):
        registration = CohortCourseRegistrationFactory()

        deactivate_cohort_registration(registration)

        registration.refresh_from_db()
        assert registration.is_active is False

    def test_registering_locks_the_cohort_row_before_reading_the_registration(
        self, mock_site_context
    ):
        cohort = CohortFactory()

        with CaptureQueriesContext(connection) as captured:
            register_cohort_for_course(cohort, CourseFactory())

        assert _locks_row("freedom_ls_learner_management_cohort", captured)

    def test_unregistering_locks_the_registration_row_before_reading_its_state(
        self, mock_site_context
    ):
        registration = CohortCourseRegistrationFactory()

        with CaptureQueriesContext(connection) as captured:
            deactivate_cohort_registration(registration)

        assert _locks_row(
            "freedom_ls_learner_management_cohortcourseregistration", captured
        )

    def test_unregistering_from_a_stale_active_instance_writes_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        """The caller's instance says active while another request has already
        deactivated the row: the stored state decides, so no second entry
        and no second webhook."""
        registration = CohortCourseRegistrationFactory()
        CohortCourseRegistration.objects.filter(pk=registration.pk).update(
            is_active=False
        )

        with django_capture_on_commit_callbacks(execute=True):
            deactivate_cohort_registration(registration)

        assert not AuditLogEntry.unscoped.filter(
            action="cohort_registration.deactivated"
        ).exists()
        assert WebhookEvent._base_manager.count() == 0


def _locks_row(table: str, captured: CaptureQueriesContext) -> bool:
    return any(
        f'{table}"' in query["sql"] and "FOR UPDATE" in query["sql"]
        for query in captured.captured_queries
    )


@pytest.mark.django_db
class TestRegisterCohortForCourseOrganisationCheck:
    def test_a_course_closed_to_the_cohorts_organisation_is_refused(
        self, mock_site_context
    ):
        cohort = CohortFactory()
        course = CourseFactory(audience=CourseAudience.ORGANISATION_LEARNERS)
        course.organisations.add(OrganisationFactory())

        with pytest.raises(CourseNotOpenError):
            register_cohort_for_course(cohort, course)

        assert not cohort.course_registrations.exists()

    def test_a_retired_course_is_refused(self, mock_site_context: object) -> None:
        cohort = CohortFactory()
        course = retire(cast(Course, CourseFactory()))

        with pytest.raises(CourseRetiredError):
            register_cohort_for_course(cohort, course)

        assert not cohort.course_registrations.exists()

    def test_a_retired_course_is_refused_before_a_registration_is_reactivated(
        self, mock_site_context: object
    ) -> None:
        registration = CohortCourseRegistrationFactory(is_active=False)
        retire(cast(Course, registration.course))

        with pytest.raises(CourseRetiredError):
            register_cohort_for_course(registration.cohort, registration.course)

        registration.refresh_from_db()
        assert registration.is_active is False

    def test_retiring_a_course_leaves_every_registration_active(
        self, mock_site_context: object
    ) -> None:
        cohort_registration = CohortCourseRegistrationFactory(is_active=True)
        learner_registration = LearnerCourseRegistrationFactory(
            course=cohort_registration.course, is_active=True
        )

        retire(cast(Course, cohort_registration.course))

        cohort_registration.refresh_from_db()
        learner_registration.refresh_from_db()
        assert (cohort_registration.is_active, learner_registration.is_active) == (
            True,
            True,
        )

    def test_a_course_shared_with_the_cohorts_organisation_is_registered(
        self, mock_site_context
    ):
        cohort = CohortFactory()
        course = CourseFactory(audience=CourseAudience.ORGANISATION_LEARNERS)
        course.organisations.add(OrganisationFactory())
        course.shared_with.add(cohort.organisation)

        register_cohort_for_course(cohort, course)

        assert cohort.course_registrations.filter(course=course).exists()


@pytest.mark.django_db
class TestCohortRegistrationAudit:
    def test_registering_writes_cohort_registration_added_naming_the_course(
        self, mock_site_context
    ):
        cohort = CohortFactory()
        course = CourseFactory(title="Algebra")
        actor = UserFactory()

        register_cohort_for_course(cohort, course, actor=actor)

        assert_entry(
            action="cohort_registration.added",
            actor=actor,
            target=cohort,
            target_label=cohort.name,
            organisation=cohort.organisation,
            details={"course": "Algebra"},
        )

    def test_registering_again_after_unregistering_writes_reregistered(
        self, mock_site_context
    ):
        registration = CohortCourseRegistrationFactory(is_active=False)
        actor = UserFactory()

        register_cohort_for_course(
            registration.cohort, registration.course, actor=actor
        )

        assert_entry(
            action="cohort_registration.reactivated",
            actor=actor,
            target=registration.cohort,
            target_label=registration.cohort.name,
            organisation=registration.cohort.organisation,
            details={"course": registration.course.title},
        )

    def test_registering_an_active_registration_writes_nothing(self, mock_site_context):
        registration = CohortCourseRegistrationFactory(is_active=True)

        register_cohort_for_course(
            registration.cohort, registration.course, actor=UserFactory()
        )

        assert AuditLogEntry.unscoped.count() == 0

    def test_unregistering_writes_cohort_registration_unregistered(
        self, mock_site_context
    ):
        registration = CohortCourseRegistrationFactory(is_active=True)
        actor = UserFactory()

        deactivate_cohort_registration(registration, actor=actor)

        assert_entry(
            action="cohort_registration.deactivated",
            actor=actor,
            target=registration.cohort,
            target_label=registration.cohort.name,
            organisation=registration.cohort.organisation,
            details={"course": registration.course.title},
        )

    def test_unregistering_an_inactive_registration_writes_nothing(
        self, mock_site_context
    ):
        registration = CohortCourseRegistrationFactory(is_active=False)

        deactivate_cohort_registration(registration, actor=UserFactory())

        assert AuditLogEntry.unscoped.count() == 0

    def test_a_rollback_after_each_function_leaves_no_entry(self, mock_site_context):
        registered = CohortCourseRegistrationFactory(is_active=True)
        cohort = registered.cohort

        def run_then_fail() -> None:
            with transaction.atomic():
                register_cohort_for_course(cohort, CourseFactory(), actor=UserFactory())
                deactivate_cohort_registration(registered, actor=UserFactory())
                raise RuntimeError("rolled back")

        with pytest.raises(RuntimeError, match="rolled back"):
            run_then_fail()

        assert AuditLogEntry.unscoped.count() == 0


@pytest.mark.django_db
def test_a_superseded_registration_alone_grants_no_access(
    mock_site_context: Site,
) -> None:
    registration = LearnerCourseRegistrationFactory(superseded_at=timezone.now())

    assert not is_registered_for_course(registration.learner.user, registration.course)


@pytest.mark.django_db
def test_a_restart_registration_grants_access_after_its_predecessor_is_superseded(
    mock_site_context: Site,
) -> None:
    previous = LearnerCourseRegistrationFactory(superseded_at=timezone.now())
    LearnerCourseRegistrationFactory(
        learner=previous.learner,
        course=previous.course,
        start_reason="restarted",
        restart_reason="Fresh start",
        previous_learner_registration=previous,
    )

    assert is_registered_for_course(previous.learner.user, previous.course)


@pytest.mark.django_db
def test_a_cohort_run_a_restart_closed_grants_no_access_to_that_learner(
    mock_site_context: Site,
) -> None:
    cohort_registration = CohortCourseRegistrationFactory()
    learner = LearnerFactory(organisation=cohort_registration.cohort.organisation)
    other = LearnerFactory(organisation=cohort_registration.cohort.organisation)
    CohortMembershipFactory(cohort=cohort_registration.cohort, learner=learner)
    CohortMembershipFactory(cohort=cohort_registration.cohort, learner=other)
    LearnerCourseRegistrationFactory(
        learner=learner,
        course=cohort_registration.course,
        start_reason="restarted",
        restart_reason="Fresh start",
        previous_cohort_registration=cohort_registration,
        is_active=False,
    )

    assert not is_registered_for_course(learner.user, cohort_registration.course)
    assert is_registered_for_course(other.user, cohort_registration.course)
