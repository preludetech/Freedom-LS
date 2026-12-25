from __future__ import annotations

from datetime import UTC, datetime
from typing import cast
from uuid import uuid4

import pytest
import time_machine
from allauth.account.models import EmailAddress
from pytest_django import DjangoCaptureOnCommitCallbacks
from pytest_mock import MockerFixture

from django.contrib.sites.models import Site
from django.core import mail
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext

from freedom_ls.accounts.account_setup import (
    AccountAlreadySetUp,
    match_or_create_user,
    resend_account_setup_email,
)
from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course, CourseAudience
from freedom_ls.learner_management import learner_actions
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import (
    AccountChangeNotPermitted,
    AddLearnerResult,
    AddOutcome,
    CohortMoveError,
    CohortOutcome,
    CohortRefusalCode,
    CohortUnavailableError,
    ImportLookup,
    LearnerEntry,
    add_learner,
    add_learners,
    add_to_cohort,
    change_learner_email,
    check_cohort_for,
    classify_learner_entry,
    deactivate_cohort,
    deactivate_learner,
    deactivate_registration,
    decide_add,
    move_between_cohorts,
    reactivate_cohort,
    reactivate_learner,
    record_learner_entry,
    register_for_course,
    remove_from_cohort,
    self_register,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import (
    CourseNotOpenError,
    CourseRetiredError,
    LearnerDeactivatedError,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.audit_assertions import assert_entry
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.retire import retire
from freedom_ls.webhooks.models import WebhookEvent


@pytest.mark.django_db
def test_a_learner_entry_carries_the_run_id_it_is_given(mock_site_context):
    learner = LearnerFactory()
    run_id = uuid4()

    record_learner_entry(learner, "registration.added", None, run_id=run_id)

    assert AuditLogEntry.unscoped.get().run_id == run_id


@pytest.mark.django_db
def test_a_learner_entry_has_no_run_id_by_default(mock_site_context):
    learner = LearnerFactory()

    record_learner_entry(learner, "registration.added", None)

    assert AuditLogEntry.unscoped.get().run_id is None


@pytest.mark.django_db
class TestLearnerStateAudit:
    def test_deactivating_writes_one_entry_with_actor_organisation_and_label(
        self, mock_site_context
    ):
        learner = LearnerFactory(is_active=True)
        actor = UserFactory()

        deactivate_learner(learner, actor=actor)

        assert_entry(
            action="learner.deactivated",
            actor=actor,
            target=learner,
            target_label=learner.user.display_name,
            organisation=learner.organisation,
        )

    def test_deactivating_an_inactive_learner_writes_nothing(self, mock_site_context):
        learner = LearnerFactory(is_active=False)

        deactivate_learner(learner, actor=UserFactory())

        assert AuditLogEntry.unscoped.count() == 0

    def test_reactivating_writes_a_learner_reactivated_entry(self, mock_site_context):
        learner = LearnerFactory(is_active=False)
        actor = UserFactory()

        reactivate_learner(learner, actor=actor)

        assert_entry(
            action="learner.reactivated",
            actor=actor,
            target=learner,
            target_label=learner.user.display_name,
            organisation=learner.organisation,
        )

    def test_the_reason_is_stored_on_the_entry(self, mock_site_context):
        learner = LearnerFactory(is_active=True)

        deactivate_learner(learner, actor=UserFactory(), reason=" Left ")

        assert AuditLogEntry.unscoped.get().reason == "Left"

    def test_a_rollback_after_the_call_leaves_no_entry(self, mock_site_context):
        learner = LearnerFactory(is_active=True)

        def deactivate_then_fail() -> None:
            with transaction.atomic():
                deactivate_learner(learner, actor=UserFactory())
                raise RuntimeError("rolled back")

        with pytest.raises(RuntimeError, match="rolled back"):
            deactivate_then_fail()

        assert AuditLogEntry.unscoped.count() == 0

    def test_no_actor_writes_a_system_entry(self, mock_site_context):
        learner = LearnerFactory(is_active=True)

        deactivate_learner(learner)

        entry = AuditLogEntry.unscoped.get()
        assert (entry.actor, entry.actor_label) == (None, "")


def _added_learner(results: list[AddLearnerResult]) -> Learner:
    learner = results[0].learner
    assert learner is not None
    return learner


def _cohort(organisation: Organisation) -> Cohort:
    return cast(Cohort, CohortFactory(organisation=organisation))


@pytest.mark.django_db
class TestMembershipAudit:
    def test_adding_to_a_cohort_writes_an_entry_naming_the_cohort(
        self, mock_site_context
    ):
        learner = LearnerFactory()
        cohort = _cohort(learner.organisation)
        actor = UserFactory()

        add_to_cohort(learner, cohort, actor=actor, reason="Term start")

        assert_entry(
            action="cohort_membership.added",
            actor=actor,
            target=learner,
            target_label=learner.user.display_name,
            organisation=learner.organisation,
            subjects=[cohort],
            details={"cohort": cohort.name},
            reason="Term start",
        )

    def test_adding_to_a_cohort_the_learner_is_in_writes_nothing(
        self, mock_site_context
    ):
        learner = LearnerFactory()
        cohort = _cohort(learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)

        add_to_cohort(learner, cohort, actor=UserFactory())

        assert AuditLogEntry.unscoped.count() == 0

    def test_removing_from_a_cohort_writes_an_entry_naming_the_cohort(
        self, mock_site_context
    ):
        learner = LearnerFactory()
        cohort = _cohort(learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)
        actor = UserFactory()

        remove_from_cohort(learner, cohort, actor=actor)

        assert_entry(
            action="cohort_membership.removed",
            actor=actor,
            target=learner,
            target_label=learner.user.display_name,
            organisation=learner.organisation,
            subjects=[cohort],
            details={"cohort": cohort.name},
        )

    def test_removing_from_a_cohort_the_learner_is_not_in_writes_nothing(
        self, mock_site_context
    ):
        learner = LearnerFactory()
        cohort = _cohort(learner.organisation)

        remove_from_cohort(learner, cohort, actor=UserFactory())

        assert AuditLogEntry.unscoped.count() == 0

    def test_a_move_writes_one_entry_naming_both_cohorts(self, mock_site_context):
        learner = LearnerFactory()
        source = _cohort(learner.organisation)
        destination = _cohort(learner.organisation)
        CohortMembershipFactory(learner=learner, cohort=source)
        actor = UserFactory()

        move_id = move_between_cohorts(learner, source, destination, actor=actor)

        assert_entry(
            action="cohort_membership.moved",
            actor=actor,
            target=learner,
            target_label=learner.user.display_name,
            organisation=learner.organisation,
            subjects=[source, destination],
            details={
                "source": source.name,
                "destination": destination.name,
                "move_id": move_id,
            },
        )

    def test_a_refused_move_writes_nothing(self, mock_site_context):
        learner = LearnerFactory()
        source = _cohort(learner.organisation)
        destination = _cohort(learner.organisation)

        with pytest.raises(CohortMoveError) as refused:
            move_between_cohorts(learner, source, destination, actor=UserFactory())

        assert refused.value.code == CohortRefusalCode.NOT_IN_SOURCE
        assert AuditLogEntry.unscoped.count() == 0

    def test_adding_a_new_address_writes_learner_added_with_the_outcome(
        self, mock_site_context
    ):
        organisation = OrganisationFactory()
        actor = UserFactory()

        learner = _added_learner(
            add_learners(organisation, [LearnerEntry("new@example.com")], actor=actor)
        )

        assert_entry(
            action="learner.added",
            actor=actor,
            target=learner,
            target_label=learner.user.display_name,
            organisation=organisation,
            details={"outcome": "created"},
        )

    def test_adding_to_a_cohort_names_it_on_the_learner_added_entry(
        self, mock_site_context
    ):
        organisation = OrganisationFactory()
        cohort = _cohort(organisation)

        learner = _added_learner(
            add_learners(
                organisation,
                [LearnerEntry("new@example.com")],
                cohort,
                actor=UserFactory(),
            )
        )

        assert_entry(
            action="learner.added",
            actor=AuditLogEntry.unscoped.get().actor,
            target=learner,
            target_label=learner.user.display_name,
            organisation=organisation,
            subjects=[cohort],
            details={"outcome": "created", "cohort": cohort.name},
        )

    def test_reactivating_a_learner_into_a_cohort_writes_exactly_one_entry(
        self, mock_site_context
    ):
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation, is_active=False)
        cohort = _cohort(organisation)

        add_learners(
            organisation,
            [LearnerEntry(learner.user.email)],
            cohort,
            actor=UserFactory(),
        )

        entry = AuditLogEntry.unscoped.get()
        assert (entry.action, entry.details) == (
            "learner.reactivated",
            {"cohort": cohort.name},
        )

    def test_an_already_active_learner_newly_in_the_cohort_writes_a_membership_entry(
        self, mock_site_context
    ):
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation)
        cohort = _cohort(organisation)

        add_learners(
            organisation,
            [LearnerEntry(learner.user.email)],
            cohort,
            actor=UserFactory(),
        )

        entry = AuditLogEntry.unscoped.get()
        assert (entry.action, entry.details) == (
            "cohort_membership.added",
            {"cohort": cohort.name},
        )

    def test_an_already_active_learner_already_in_the_cohort_writes_nothing(
        self, mock_site_context
    ):
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation)
        cohort = _cohort(organisation)
        CohortMembershipFactory(learner=learner, cohort=cohort)

        add_learners(organisation, [LearnerEntry(learner.user.email)], cohort)

        assert AuditLogEntry.unscoped.count() == 0

    def test_a_rollback_after_each_function_leaves_no_entry(self, mock_site_context):
        organisation = OrganisationFactory()
        member = LearnerFactory(organisation=organisation)
        outsider = LearnerFactory(organisation=organisation)
        source = _cohort(organisation)
        destination = _cohort(organisation)
        CohortMembershipFactory(learner=member, cohort=source)

        def run_then_fail() -> None:
            with transaction.atomic():
                add_to_cohort(outsider, source, actor=UserFactory())
                remove_from_cohort(member, source, actor=UserFactory())
                move_between_cohorts(outsider, source, destination, actor=UserFactory())
                add_learners(organisation, [LearnerEntry("new@example.com")])
                raise RuntimeError("rolled back")

        with pytest.raises(RuntimeError, match="rolled back"):
            run_then_fail()

        assert AuditLogEntry.unscoped.count() == 0


@pytest.mark.django_db
class TestRegistrationAudit:
    def test_registering_writes_registration_added_naming_the_course(
        self, mock_site_context
    ):
        learner = LearnerFactory()
        course = CourseFactory(title="Algebra")
        actor = UserFactory()

        register_for_course(learner, course, actor=actor)

        assert_entry(
            action="registration.added",
            actor=actor,
            target=learner,
            target_label=learner.user.display_name,
            organisation=learner.organisation,
            details={"course": "Algebra"},
        )

    def test_reactivating_a_registration_writes_registration_reregistered(
        self, mock_site_context
    ):
        registration = LearnerCourseRegistrationFactory(is_active=False)
        actor = UserFactory()

        register_for_course(registration.learner, registration.course, actor=actor)

        assert_entry(
            action="registration.reactivated",
            actor=actor,
            target=registration.learner,
            target_label=registration.learner.user.display_name,
            organisation=registration.learner.organisation,
            details={"course": registration.course.title},
        )

    def test_registering_when_already_registered_writes_nothing(
        self, mock_site_context
    ):
        registration = LearnerCourseRegistrationFactory(is_active=True)

        register_for_course(
            registration.learner, registration.course, actor=UserFactory()
        )

        assert AuditLogEntry.unscoped.count() == 0

    def test_unregistering_writes_registration_unregistered(self, mock_site_context):
        registration = LearnerCourseRegistrationFactory(is_active=True)
        actor = UserFactory()

        deactivate_registration(registration.learner, registration.course, actor=actor)

        assert_entry(
            action="registration.deactivated",
            actor=actor,
            target=registration.learner,
            target_label=registration.learner.user.display_name,
            organisation=registration.learner.organisation,
            details={"course": registration.course.title},
        )

    def test_unregistering_without_an_active_registration_writes_nothing(
        self, mock_site_context
    ):
        registration = LearnerCourseRegistrationFactory(is_active=False)

        deactivate_registration(
            registration.learner, registration.course, actor=UserFactory()
        )

        assert AuditLogEntry.unscoped.count() == 0

    def test_a_rollback_after_each_function_leaves_no_entry(self, mock_site_context):
        learner = LearnerFactory()
        registered = LearnerCourseRegistrationFactory(learner=learner, is_active=True)

        def run_then_fail() -> None:
            with transaction.atomic():
                register_for_course(learner, CourseFactory(), actor=UserFactory())
                deactivate_registration(learner, registered.course, actor=UserFactory())
                raise RuntimeError("rolled back")

        with pytest.raises(RuntimeError, match="rolled back"):
            run_then_fail()

        assert AuditLogEntry.unscoped.count() == 0


@pytest.mark.django_db
class TestSelfRegisterAudit:
    """A learner's own registration is not a staff action, so only the
    registration reactivations it does, which undo one, reach the log."""

    def test_a_new_registration_is_self_registered_and_writes_nothing(
        self, mock_site_context
    ):
        learner = LearnerFactory()
        course = CourseFactory()

        returned = self_register(learner.user, learner.organisation, course)

        registration = LearnerCourseRegistration.objects.get(
            learner=learner, course=course
        )
        assert returned == registration
        assert registration.is_active
        assert registration.self_registered
        assert AuditLogEntry.unscoped.count() == 0

    def test_an_active_registration_is_left_alone_and_writes_nothing(
        self, mock_site_context
    ):
        registration = LearnerCourseRegistrationFactory(is_active=True)

        returned = self_register(
            registration.learner.user,
            registration.learner.organisation,
            registration.course,
        )

        assert returned is None
        assert AuditLogEntry.unscoped.count() == 0

    def test_reactivating_a_registration_writes_a_system_entry_naming_the_course(
        self, mock_site_context
    ):
        registration = LearnerCourseRegistrationFactory(
            is_active=False, self_registered=False
        )
        learner = registration.learner

        returned = self_register(
            learner.user, learner.organisation, registration.course
        )

        registration.refresh_from_db()
        assert returned is None
        assert registration.is_active
        assert not registration.self_registered
        assert_entry(
            action="registration.reactivated",
            actor=None,
            target=learner,
            target_label=learner.user.display_name,
            organisation=learner.organisation,
            details={"course": registration.course.title, "self_service": True},
        )

    def test_a_deactivated_learner_is_refused_and_nothing_is_written(
        self, mock_site_context
    ):
        learner = LearnerFactory(is_active=False)
        course = CourseFactory(title="Algebra")

        with pytest.raises(LearnerDeactivatedError) as refused:
            self_register(learner.user, learner.organisation, course)

        learner.refresh_from_db()
        assert refused.value.organisation == learner.organisation
        assert not learner.is_active
        assert not LearnerCourseRegistration.objects.filter(course=course).exists()
        assert AuditLogEntry.unscoped.count() == 0

    def test_a_deactivated_learner_with_a_deactivated_registration_is_refused(
        self, mock_site_context
    ):
        learner = LearnerFactory(is_active=False)
        registration = LearnerCourseRegistrationFactory(
            learner=learner, is_active=False
        )

        with pytest.raises(LearnerDeactivatedError):
            self_register(learner.user, learner.organisation, registration.course)

        registration.refresh_from_db()
        assert not registration.is_active
        assert AuditLogEntry.unscoped.count() == 0

    def test_a_new_learner_writes_nothing(self, mock_site_context):
        user = UserFactory()
        organisation = OrganisationFactory()

        self_register(user, organisation, CourseFactory())

        assert Learner.objects.get(user=user, organisation=organisation).is_active
        assert AuditLogEntry.unscoped.count() == 0

    def test_a_closed_course_is_refused_and_changes_nothing(self, mock_site_context):
        organisation = OrganisationFactory()
        course = CourseFactory(audience=CourseAudience.ORGANISATION_LEARNERS)
        course.organisations.add(OrganisationFactory())
        user = UserFactory()

        with pytest.raises(CourseNotOpenError):
            self_register(user, organisation, course)

        assert not Learner.objects.filter(user=user).exists()
        assert AuditLogEntry.unscoped.count() == 0

    def test_a_retired_course_is_refused_and_changes_nothing(
        self, mock_site_context: object
    ) -> None:
        organisation = OrganisationFactory()
        course = retire(cast(Course, CourseFactory()))
        user = UserFactory()

        with pytest.raises(CourseRetiredError):
            self_register(user, organisation, course)

        assert not Learner.objects.filter(user=user).exists()
        assert AuditLogEntry.unscoped.count() == 0


@pytest.mark.django_db
class TestCohortState:
    def test_deactivating_an_active_cohort_reports_a_change(self, mock_site_context):
        cohort = CohortFactory(is_active=True)

        changed = deactivate_cohort(cohort)

        assert (changed, Cohort.objects.get(pk=cohort.pk).is_active) == (True, False)

    def test_deactivating_updates_the_passed_cohort(self, mock_site_context):
        cohort = CohortFactory(is_active=True)

        deactivate_cohort(cohort)

        assert cohort.is_active is False

    def test_deactivating_an_inactive_cohort_reports_no_change(self, mock_site_context):
        cohort = CohortFactory(is_active=False)

        assert deactivate_cohort(cohort) is False

    def test_reactivating_an_inactive_cohort_reports_a_change(self, mock_site_context):
        cohort = CohortFactory(is_active=False)

        changed = reactivate_cohort(cohort)

        assert (changed, Cohort.objects.get(pk=cohort.pk).is_active) == (True, True)

    def test_reactivating_an_active_cohort_reports_no_change(self, mock_site_context):
        cohort = CohortFactory(is_active=True)

        assert reactivate_cohort(cohort) is False

    def test_a_stale_copy_does_not_overwrite_a_concurrent_change(
        self, mock_site_context
    ):
        cohort = CohortFactory(is_active=True)
        stale = Cohort.objects.get(pk=cohort.pk)
        deactivate_cohort(cohort)

        assert deactivate_cohort(stale) is False


@pytest.mark.django_db
class TestDeactivateLearner:
    def test_sets_the_learner_inactive_and_returns_true(self, mock_site_context):
        learner = LearnerFactory(is_active=True)

        changed = deactivate_learner(learner)

        learner.refresh_from_db()
        assert (changed, learner.is_active) == (True, False)

    def test_records_one_learner_deactivated_event_with_the_payload(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        learner = LearnerFactory(is_active=True)

        with django_capture_on_commit_callbacks(execute=True):
            deactivate_learner(learner)

        event = WebhookEvent._base_manager.get()
        assert event.event_type == "learner.deactivated"
        assert event.site_id == learner.site_id
        assert event.payload == {
            "user_id": learner.user.pk,
            "user_email": learner.user.email,
            "organisation_id": str(learner.organisation_id),
            "learner_id": str(learner.pk),
        }

    def test_a_second_call_returns_false(self, mock_site_context):
        learner = LearnerFactory(is_active=False)

        assert deactivate_learner(learner) is False

    def test_a_second_call_records_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        learner = LearnerFactory(is_active=False)

        with django_capture_on_commit_callbacks(execute=True):
            deactivate_learner(learner)

        assert WebhookEvent._base_manager.count() == 0

    def test_leaves_registrations_and_memberships_in_place(self, mock_site_context):
        learner = LearnerFactory(is_active=True)
        CohortMembershipFactory(learner=learner)
        LearnerCourseRegistrationFactory(learner=learner)

        deactivate_learner(learner)

        assert (
            CohortMembership.objects.filter(learner=learner).count(),
            LearnerCourseRegistration.objects.filter(
                learner=learner, is_active=True
            ).count(),
        ) == (1, 1)

    def test_leaves_cohort_registrations_active(self, mock_site_context):
        learner = LearnerFactory(is_active=True)
        membership = CohortMembershipFactory(learner=learner)
        registration = CohortCourseRegistrationFactory(cohort=membership.cohort)

        deactivate_learner(learner)

        registration.refresh_from_db()
        assert registration.is_active is True


@pytest.mark.django_db
class TestReactivateLearner:
    def test_sets_the_learner_active_and_returns_true(self, mock_site_context):
        learner = LearnerFactory(is_active=False)

        changed = reactivate_learner(learner)

        assert (changed, Learner.objects.get(pk=learner.pk).is_active) == (True, True)

    def test_records_one_learner_reactivated_event(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        learner = LearnerFactory(is_active=False)

        with django_capture_on_commit_callbacks(execute=True):
            reactivate_learner(learner)

        event = WebhookEvent._base_manager.get()
        assert (event.event_type, event.payload["learner_id"]) == (
            "learner.reactivated",
            str(learner.pk),
        )

    def test_a_second_call_returns_false_and_records_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        learner = LearnerFactory(is_active=True)

        with django_capture_on_commit_callbacks(execute=True):
            changed = reactivate_learner(learner)

        assert (changed, WebhookEvent._base_manager.count()) == (False, 0)


def _member(is_active_cohort: bool = True):
    cohort = CohortFactory(is_active=is_active_cohort)
    learner = LearnerFactory(organisation=cohort.organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    return learner, cohort


@pytest.mark.django_db
class TestRemoveFromCohort:
    def test_deletes_the_membership(self, mock_site_context):
        learner, cohort = _member()

        removed = remove_from_cohort(learner, cohort)

        assert (
            removed,
            CohortMembership.objects.filter(learner=learner, cohort=cohort).exists(),
        ) == (True, False)

    def test_records_one_member_removed_event_without_a_move_id(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        learner, cohort = _member()

        with django_capture_on_commit_callbacks(execute=True):
            remove_from_cohort(learner, cohort)

        event = WebhookEvent._base_manager.get()
        assert event.event_type == "cohort_membership.removed"
        assert event.payload == {
            "user_id": learner.user.pk,
            "user_email": learner.user.email,
            "organisation_id": str(learner.organisation_id),
            "learner_id": str(learner.pk),
            "cohort_id": str(cohort.pk),
            "cohort_name": cohort.name,
            "move_id": None,
        }

    def test_a_repeat_returns_false(self, mock_site_context):
        learner, cohort = _member()
        remove_from_cohort(learner, cohort)

        assert remove_from_cohort(learner, cohort) is False

    def test_a_repeat_records_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        learner, cohort = _member()
        remove_from_cohort(learner, cohort)

        with django_capture_on_commit_callbacks(execute=True):
            remove_from_cohort(learner, cohort)

        assert WebhookEvent._base_manager.count() == 0

    def test_refuses_another_organisations_cohort_and_changes_nothing(
        self, mock_site_context
    ):
        learner, _ = _member()
        elsewhere = CohortFactory(organisation=OrganisationFactory())

        with pytest.raises(CohortUnavailableError) as refused:
            remove_from_cohort(learner, elsewhere)

        assert refused.value.code == CohortRefusalCode.OTHER_ORGANISATION
        assert CohortMembership.objects.filter(learner=learner).count() == 1

    def test_refuses_an_inactive_cohort_and_changes_nothing(self, mock_site_context):
        learner, cohort = _member(is_active_cohort=False)

        with pytest.raises(CohortUnavailableError) as refused:
            remove_from_cohort(learner, cohort)

        assert refused.value.code == CohortRefusalCode.INACTIVE
        assert CohortMembership.objects.filter(learner=learner).count() == 1


@pytest.mark.django_db
class TestAddToCohort:
    def test_creates_the_membership_once(self, mock_site_context):
        cohort = CohortFactory()
        learner = LearnerFactory(organisation=cohort.organisation)

        added = add_to_cohort(learner, cohort)

        assert (
            added,
            CohortMembership.objects.filter(learner=learner, cohort=cohort).count(),
        ) == (True, 1)

    def test_records_one_member_added_event_without_a_move_id(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        cohort = CohortFactory()
        learner = LearnerFactory(organisation=cohort.organisation)

        with django_capture_on_commit_callbacks(execute=True):
            add_to_cohort(learner, cohort)

        event = WebhookEvent._base_manager.get()
        assert event.event_type == "cohort_membership.added"
        assert event.payload == {
            "user_id": learner.user.pk,
            "user_email": learner.user.email,
            "organisation_id": str(learner.organisation_id),
            "learner_id": str(learner.pk),
            "cohort_id": str(cohort.pk),
            "cohort_name": cohort.name,
            "move_id": None,
        }

    def test_a_repeat_returns_false(self, mock_site_context):
        learner, cohort = _member()

        assert add_to_cohort(learner, cohort) is False

    def test_a_repeat_records_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        learner, cohort = _member()

        with django_capture_on_commit_callbacks(execute=True):
            add_to_cohort(learner, cohort)

        assert WebhookEvent._base_manager.count() == 0

    def test_refuses_another_organisations_cohort_and_changes_nothing(
        self, mock_site_context
    ):
        learner = LearnerFactory()
        elsewhere = CohortFactory(organisation=OrganisationFactory())

        with pytest.raises(CohortUnavailableError) as refused:
            add_to_cohort(learner, elsewhere)

        assert refused.value.code == CohortRefusalCode.OTHER_ORGANISATION
        assert CohortMembership.objects.filter(learner=learner).count() == 0

    def test_refuses_an_inactive_cohort_and_changes_nothing(self, mock_site_context):
        cohort = CohortFactory(is_active=False)
        learner = LearnerFactory(organisation=cohort.organisation)

        with pytest.raises(CohortUnavailableError) as refused:
            add_to_cohort(learner, cohort)

        assert refused.value.code == CohortRefusalCode.INACTIVE
        assert CohortMembership.objects.filter(learner=learner).count() == 0


def _outcome(organisation, email, cohort=None):
    return add_learners(organisation, [LearnerEntry(email)], cohort)[0]


@pytest.mark.django_db
class TestAddLearners:
    def test_a_new_address_is_created_and_sent_the_setup_email(
        self, mock_site_context, django_capture_on_commit_callbacks, mailoutbox
    ):
        organisation = OrganisationFactory()

        with django_capture_on_commit_callbacks(execute=True):
            result = _outcome(organisation, "new@example.com")

        assert result.outcome == AddOutcome.CREATED
        assert [m.to for m in mailoutbox] == [["new@example.com"]]

    def test_an_existing_user_joins_the_organisation(self, mock_site_context):
        organisation = OrganisationFactory()
        user = UserFactory(email="known@example.com")

        result = _outcome(organisation, "known@example.com")

        assert result.outcome == AddOutcome.JOINED
        assert result.learner.user == user

    def test_a_removed_learner_is_reactivated(self, mock_site_context):
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation, is_active=False)

        result = _outcome(organisation, learner.user.email)

        learner.refresh_from_db()
        assert (result.outcome, learner.is_active) == (AddOutcome.REACTIVATED, True)

    def test_an_active_learner_is_reported_as_already_a_learner(
        self, mock_site_context
    ):
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation)

        result = _outcome(organisation, learner.user.email)

        assert result.outcome == AddOutcome.ALREADY_LEARNER

    def test_an_invalid_address_is_reported_and_creates_no_user(
        self, mock_site_context
    ):
        organisation = OrganisationFactory()
        before = User._base_manager.count()

        result = _outcome(organisation, "not-an-email")

        assert (result.outcome, User._base_manager.count()) == (
            AddOutcome.INVALID_EMAIL,
            before,
        )

    def test_an_address_on_another_site_is_refused(self, mock_site_context):
        organisation = OrganisationFactory()
        User._base_manager.create(site=SiteFactory(), email="away@example.com")

        result = _outcome(organisation, "away@example.com")

        assert result.outcome == AddOutcome.EMAIL_IN_USE_ELSEWHERE

    def test_a_repeated_address_collapses_to_one_result(self, mock_site_context):
        organisation = OrganisationFactory()

        results = add_learners(
            organisation,
            [LearnerEntry("dup@example.com"), LearnerEntry(" DUP@example.com ")],
        )

        assert len(results) == 1

    def test_the_second_run_reports_already_learner_and_already_member(
        self, mock_site_context
    ):
        cohort = CohortFactory()
        entries = [LearnerEntry("again@example.com")]
        add_learners(cohort.organisation, entries, cohort)

        result = add_learners(cohort.organisation, entries, cohort)[0]

        assert (result.outcome, result.cohort_outcome) == (
            AddOutcome.ALREADY_LEARNER,
            CohortOutcome.ALREADY_MEMBER,
        )

    def test_a_cohort_adds_the_new_learner_to_it(self, mock_site_context):
        cohort = CohortFactory()

        result = _outcome(cohort.organisation, "member@example.com", cohort)

        assert result.cohort_outcome == CohortOutcome.ADDED
        assert CohortMembership.objects.filter(
            learner=result.learner, cohort=cohort
        ).exists()

    def test_a_removed_learner_records_a_reactivated_event(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation, is_active=False)

        with django_capture_on_commit_callbacks(execute=True):
            _outcome(organisation, learner.user.email)

        event = WebhookEvent._base_manager.get()
        assert event.event_type == "learner.reactivated"

    def test_a_new_learner_records_an_added_event_with_account_created(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        organisation = OrganisationFactory()

        with django_capture_on_commit_callbacks(execute=True):
            result = _outcome(organisation, "fresh@example.com")

        event = WebhookEvent._base_manager.get()
        assert event.event_type == "learner.added"
        assert event.payload == {
            "user_id": result.learner.user.pk,
            "user_email": "fresh@example.com",
            "organisation_id": str(organisation.pk),
            "learner_id": str(result.learner.pk),
            "account_created": True,
        }

    def test_an_existing_user_joining_records_account_created_false(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        organisation = OrganisationFactory()
        UserFactory(email="known@example.com")

        with django_capture_on_commit_callbacks(execute=True):
            _outcome(organisation, "known@example.com")

        event = WebhookEvent._base_manager.get(event_type="learner.added")
        assert event.payload["account_created"] is False

    def test_a_cohort_records_one_member_added_event_without_a_move_id(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        cohort = CohortFactory()

        with django_capture_on_commit_callbacks(execute=True):
            _outcome(cohort.organisation, "member@example.com", cohort)

        event = WebhookEvent._base_manager.get(event_type="cohort_membership.added")
        assert event.payload["move_id"] is None

    def test_a_second_run_records_no_member_added_event(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        cohort = CohortFactory()
        _outcome(cohort.organisation, "member@example.com", cohort)
        WebhookEvent._base_manager.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            _outcome(cohort.organisation, "member@example.com", cohort)

        assert WebhookEvent._base_manager.count() == 0

    def test_an_inactive_cohort_raises_before_any_entry_is_touched(
        self, mock_site_context
    ):
        cohort = CohortFactory(is_active=False)

        with pytest.raises(CohortUnavailableError) as refused:
            _outcome(cohort.organisation, "late@example.com", cohort)

        assert refused.value.code == CohortRefusalCode.INACTIVE
        assert not User._base_manager.filter(email="late@example.com").exists()

    def test_another_organisations_cohort_raises_before_any_entry_is_touched(
        self, mock_site_context
    ):
        cohort = CohortFactory(organisation=OrganisationFactory())

        with pytest.raises(CohortUnavailableError) as refused:
            _outcome(OrganisationFactory(), "late@example.com", cohort)

        assert refused.value.code == CohortRefusalCode.OTHER_ORGANISATION
        assert not User._base_manager.filter(email="late@example.com").exists()


@pytest.mark.django_db
class TestMoveBetweenCohorts:
    def _setup(self):
        source = CohortFactory()
        destination = CohortFactory(organisation=source.organisation)
        learner = LearnerFactory(organisation=source.organisation)
        CohortMembershipFactory(cohort=source, learner=learner)
        return learner, source, destination

    def test_deletes_the_source_membership(self, mock_site_context):
        learner, source, destination = self._setup()

        move_between_cohorts(learner, source, destination)

        assert not CohortMembership.objects.filter(
            learner=learner, cohort=source
        ).exists()

    def test_creates_the_destination_membership(self, mock_site_context):
        learner, source, destination = self._setup()

        move_between_cohorts(learner, source, destination)

        assert CohortMembership.objects.filter(
            learner=learner, cohort=destination
        ).exists()

    def test_records_removed_then_added_with_the_returned_move_id(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        learner, source, destination = self._setup()

        with django_capture_on_commit_callbacks(execute=True):
            move_id = move_between_cohorts(learner, source, destination)

        events = list(WebhookEvent._base_manager.order_by("created_at"))
        assert [
            (e.event_type, e.payload["cohort_id"], e.payload["move_id"]) for e in events
        ] == [
            ("cohort_membership.removed", str(source.pk), move_id),
            ("cohort_membership.added", str(destination.pk), move_id),
        ]

    def test_refuses_the_same_cohort(self, mock_site_context):
        learner, source, _ = self._setup()

        with pytest.raises(CohortMoveError) as refused:
            move_between_cohorts(learner, source, source)

        assert refused.value.code == CohortRefusalCode.SAME_COHORT
        assert isinstance(refused.value, ValueError)

    def test_refuses_another_organisations_destination_and_changes_nothing(
        self, mock_site_context
    ):
        learner, source, _ = self._setup()
        elsewhere = CohortFactory(organisation=OrganisationFactory())

        with pytest.raises(CohortUnavailableError) as refused:
            move_between_cohorts(learner, source, elsewhere)

        assert refused.value.code == CohortRefusalCode.OTHER_ORGANISATION
        assert CohortMembership.objects.get(learner=learner).cohort_id == source.pk

    def test_refuses_an_inactive_source_and_changes_nothing(self, mock_site_context):
        learner, source, destination = self._setup()
        source.is_active = False
        source.save()

        with pytest.raises(CohortUnavailableError) as refused:
            move_between_cohorts(learner, source, destination)

        assert refused.value.code == CohortRefusalCode.INACTIVE
        assert CohortMembership.objects.get(learner=learner).cohort_id == source.pk

    def test_refuses_an_inactive_destination_and_changes_nothing(
        self, mock_site_context
    ):
        learner, source, destination = self._setup()
        destination.is_active = False
        destination.save()

        with pytest.raises(CohortUnavailableError) as refused:
            move_between_cohorts(learner, source, destination)

        assert refused.value.code == CohortRefusalCode.INACTIVE
        assert CohortMembership.objects.get(learner=learner).cohort_id == source.pk

    def test_refuses_a_missing_source_membership_and_changes_nothing(
        self, mock_site_context
    ):
        learner, source, destination = self._setup()
        other = CohortFactory(organisation=source.organisation)

        with pytest.raises(CohortMoveError) as refused:
            move_between_cohorts(learner, other, destination)

        assert refused.value.code == CohortRefusalCode.NOT_IN_SOURCE
        assert CohortMembership.objects.get(learner=learner).cohort_id == source.pk

    def test_refuses_an_existing_destination_membership_and_changes_nothing(
        self, mock_site_context
    ):
        learner, source, destination = self._setup()
        CohortMembershipFactory(cohort=destination, learner=learner)

        with pytest.raises(CohortMoveError) as refused:
            move_between_cohorts(learner, source, destination)

        assert refused.value.code == CohortRefusalCode.ALREADY_IN_DESTINATION
        assert CohortMembership.objects.filter(learner=learner).count() == 2

    def test_a_repeated_move_raises(self, mock_site_context):
        learner, source, destination = self._setup()
        move_between_cohorts(learner, source, destination)

        with pytest.raises(CohortMoveError) as refused:
            move_between_cohorts(learner, source, destination)

        assert refused.value.code == CohortRefusalCode.NOT_IN_SOURCE


@pytest.mark.django_db
class TestRegisterForCourse:
    def test_creates_the_registration_and_returns_true(self, mock_site_context):
        learner = LearnerFactory()
        course = CourseFactory()

        created = register_for_course(learner, course)

        assert created is True
        assert LearnerCourseRegistration.objects.filter(
            learner=learner, course=course, is_active=True
        ).exists()

    def test_a_repeat_returns_false(self, mock_site_context):
        learner = LearnerFactory()
        course = CourseFactory()
        register_for_course(learner, course)

        assert register_for_course(learner, course) is False

    def test_reactivates_an_inactive_registration(self, mock_site_context):
        registration = LearnerCourseRegistrationFactory(is_active=False)

        changed = register_for_course(registration.learner, registration.course)

        registration.refresh_from_db()
        assert (changed, registration.is_active) == (True, True)

    def test_locks_the_learner_row_before_deciding_whether_anything_changed(
        self, mock_site_context
    ):
        learner = LearnerFactory()

        with CaptureQueriesContext(connection) as captured:
            register_for_course(learner, CourseFactory())

        assert _locks_the_learner_row(captured)


def _locks_the_learner_row(captured: CaptureQueriesContext) -> bool:
    return any(
        'freedom_ls_learner_management_learner"' in query["sql"]
        and "FOR UPDATE" in query["sql"]
        for query in captured.captured_queries
    )


@pytest.mark.django_db
class TestUnregisterFromCourse:
    def test_deactivates_the_registration_and_returns_true(self, mock_site_context):
        registration = LearnerCourseRegistrationFactory(is_active=True)

        changed = deactivate_registration(registration.learner, registration.course)

        registration.refresh_from_db()
        assert (changed, registration.is_active) == (True, False)

    def test_locks_the_learner_row_before_deciding_whether_anything_changed(
        self, mock_site_context
    ):
        registration = LearnerCourseRegistrationFactory(is_active=True)

        with CaptureQueriesContext(connection) as captured:
            deactivate_registration(registration.learner, registration.course)

        assert _locks_the_learner_row(captured)

    def test_records_a_course_unregistered_event_with_the_payload(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = LearnerCourseRegistrationFactory(is_active=True)
        learner, course = registration.learner, registration.course
        WebhookEvent._base_manager.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            deactivate_registration(learner, course)

        event = WebhookEvent._base_manager.get(event_type="registration.deactivated")
        assert event.payload == {
            "user_id": learner.user.pk,
            "user_email": learner.user.email,
            "organisation_id": str(learner.organisation_id),
            "learner_id": str(learner.pk),
            "course_id": str(course.pk),
            "course_title": course.title,
        }

    def test_a_repeat_returns_false_and_records_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        registration = LearnerCourseRegistrationFactory(is_active=False)
        WebhookEvent._base_manager.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            changed = deactivate_registration(registration.learner, registration.course)

        assert (changed, WebhookEvent._base_manager.count()) == (False, 0)


@pytest.mark.django_db
class TestRegisterForCourseOrganisationCheck:
    def test_a_course_closed_to_the_learners_organisation_is_refused(
        self, mock_site_context
    ):
        learner = LearnerFactory()
        course = CourseFactory(audience=CourseAudience.ORGANISATION_LEARNERS)
        course.organisations.add(OrganisationFactory())

        with pytest.raises(CourseNotOpenError):
            register_for_course(learner, course)

        assert not LearnerCourseRegistration.objects.filter(learner=learner).exists()

    def test_a_retired_course_is_refused(self, mock_site_context: object) -> None:
        learner = LearnerFactory()
        course = retire(cast(Course, CourseFactory()))

        with pytest.raises(CourseRetiredError):
            register_for_course(learner, course)

        assert not LearnerCourseRegistration.objects.filter(learner=learner).exists()

    def test_a_retired_course_is_refused_before_a_registration_is_reactivated(
        self, mock_site_context: object
    ) -> None:
        registration = LearnerCourseRegistrationFactory(is_active=False)
        retire(cast(Course, registration.course))

        with pytest.raises(CourseRetiredError):
            register_for_course(registration.learner, registration.course)

        registration.refresh_from_db()
        assert registration.is_active is False

    def test_a_course_shared_with_the_learners_organisation_is_registered(
        self, mock_site_context
    ):
        learner = LearnerFactory()
        course = CourseFactory(audience=CourseAudience.ORGANISATION_LEARNERS)
        course.organisations.add(OrganisationFactory())
        course.shared_with.add(learner.organisation)

        register_for_course(learner, course)

        assert LearnerCourseRegistration.objects.filter(
            learner=learner, course=course
        ).exists()


@pytest.mark.django_db
class TestDecideAdd:
    @pytest.mark.parametrize(
        ("kwargs", "expected"),
        [
            (
                {"user": None, "learner": None, "learner_is_active": False},
                (AddOutcome.CREATED, None),
            ),
            (
                {"user": "u", "learner": None, "learner_is_active": False},
                (AddOutcome.JOINED, None),
            ),
            (
                {"user": "u", "learner": "l", "learner_is_active": False},
                (AddOutcome.REACTIVATED, None),
            ),
            (
                {"user": "u", "learner": "l", "learner_is_active": True},
                (AddOutcome.ALREADY_LEARNER, None),
            ),
        ],
    )
    def test_outcome_follows_what_already_exists(self, kwargs, expected):
        assert decide_add(is_member=False, cohort_given=False, **kwargs) == expected

    def test_a_new_account_with_a_cohort_is_added_to_it(self):
        result = decide_add(
            user=None,
            learner=None,
            learner_is_active=False,
            is_member=False,
            cohort_given=True,
        )

        assert result == (AddOutcome.CREATED, CohortOutcome.ADDED)

    def test_an_existing_member_is_reported_as_already_a_member(self):
        result = decide_add(
            user="u",
            learner="l",
            learner_is_active=True,
            is_member=True,
            cohort_given=True,
        )

        assert result == (AddOutcome.ALREADY_LEARNER, CohortOutcome.ALREADY_MEMBER)


@pytest.mark.django_db
class TestCheckCohortFor:
    def test_an_active_cohort_of_the_organisation_passes(self, mock_site_context):
        cohort = CohortFactory()

        check_cohort_for(cohort.organisation_id, cohort)

    def test_an_inactive_cohort_is_refused(self, mock_site_context):
        cohort = CohortFactory(is_active=False)

        with pytest.raises(CohortUnavailableError) as refused:
            check_cohort_for(cohort.organisation_id, cohort)

        assert refused.value.code == CohortRefusalCode.INACTIVE

    def test_a_cohort_of_another_organisation_is_refused(self, mock_site_context):
        cohort = CohortFactory()

        with pytest.raises(CohortUnavailableError) as refused:
            check_cohort_for(OrganisationFactory().pk, cohort)

        assert refused.value.code == CohortRefusalCode.OTHER_ORGANISATION

    def test_the_refusal_is_a_cohort_unavailable_error(self, mock_site_context):
        cohort = CohortFactory(is_active=False)

        with pytest.raises(CohortUnavailableError):
            check_cohort_for(cohort.organisation_id, cohort)

    def test_a_cohort_deactivated_since_it_was_loaded_is_refused(
        self, mock_site_context
    ):
        """A long run resolves its cohort once; the check reads the row."""
        cohort = CohortFactory()
        Cohort.objects.filter(pk=cohort.pk).update(is_active=False)

        with pytest.raises(CohortUnavailableError) as refused:
            check_cohort_for(cohort.organisation_id, cohort)

        assert refused.value.code == CohortRefusalCode.INACTIVE


@pytest.mark.django_db
class TestAddLearnerUnderARace:
    """`add_learner` predicts its outcome from unlocked reads; the locked
    writes decide what is recorded, so two overlapping adds of one address
    record one change between them."""

    def test_a_learner_reactivated_meanwhile_is_already_a_learner(
        self, mock_site_context, monkeypatch
    ):
        learner = LearnerFactory(is_active=False)

        def _already_active(target: Learner, is_active: bool, event_type: str) -> bool:
            return False

        monkeypatch.setattr(learner_actions, "_set_learner_active", _already_active)

        result = add_learner(
            learner.organisation, LearnerEntry(learner.user.email), None
        )

        assert result.outcome == AddOutcome.ALREADY_LEARNER
        assert AuditLogEntry.unscoped.count() == 0

    def test_a_member_added_meanwhile_is_already_a_member(
        self, mock_site_context, monkeypatch
    ):
        cohort = CohortFactory()
        learner = LearnerFactory(organisation=cohort.organisation)

        def _already_a_member(target: Learner, target_cohort: Cohort) -> bool:
            return False

        monkeypatch.setattr(learner_actions, "_add_membership", _already_a_member)

        result = add_learner(
            cohort.organisation, LearnerEntry(learner.user.email), cohort
        )

        assert result.cohort_outcome == CohortOutcome.ALREADY_MEMBER
        assert AuditLogEntry.unscoped.count() == 0


def _scenarios(cohort):
    """One address per branch of `decide_add`, for the cohort's organisation."""
    organisation = cohort.organisation
    UserFactory(email="known@example.com")
    LearnerFactory(
        organisation=organisation,
        user=UserFactory(email="inactive@example.com"),
        is_active=False,
    )
    LearnerFactory(
        organisation=organisation, user=UserFactory(email="active@example.com")
    )
    member = LearnerFactory(
        organisation=organisation, user=UserFactory(email="member@example.com")
    )
    CohortMembershipFactory(learner=member, cohort=cohort)
    User._base_manager.create(site=SiteFactory(), email="away@example.com")
    return [
        "brand-new@example.com",
        "known@example.com",
        "inactive@example.com",
        "active@example.com",
        "member@example.com",
        "away@example.com",
        "not-an-email",
    ]


@pytest.mark.django_db
class TestClassifyLearnerEntry:
    @pytest.mark.parametrize("with_lookup", [False, True])
    @pytest.mark.parametrize("with_cohort", [False, True])
    def test_prediction_matches_what_add_learner_does(
        self, mock_site_context, with_lookup, with_cohort
    ):
        cohort = CohortFactory()
        emails = _scenarios(cohort)
        target = cohort if with_cohort else None
        lookup = (
            ImportLookup.build(cohort.organisation, emails, target)
            if with_lookup
            else None
        )

        predicted = [
            classify_learner_entry(
                cohort.organisation, LearnerEntry(email), target, lookup
            )
            for email in emails
        ]
        actual = [
            add_learner(cohort.organisation, LearnerEntry(email), target)
            for email in emails
        ]

        assert [(r.outcome, r.cohort_outcome) for r in predicted] == [
            (r.outcome, r.cohort_outcome) for r in actual
        ]

    @pytest.mark.parametrize("with_lookup", [False, True])
    def test_classifying_writes_nothing(self, mock_site_context, with_lookup):
        cohort = CohortFactory()
        emails = _scenarios(cohort)
        lookup = (
            ImportLookup.build(cohort.organisation, emails, cohort)
            if with_lookup
            else None
        )
        counts_before = (
            User._base_manager.count(),
            Learner._base_manager.count(),
            CohortMembership._base_manager.count(),
        )

        with CaptureQueriesContext(connection) as queries:
            for email in emails:
                classify_learner_entry(
                    cohort.organisation, LearnerEntry(email), cohort, lookup
                )

        writes = [
            q["sql"]
            for q in queries.captured_queries
            if q["sql"].lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
        ]
        assert writes == []
        assert counts_before == (
            User._base_manager.count(),
            Learner._base_manager.count(),
            CohortMembership._base_manager.count(),
        )

    def test_the_lookup_is_matched_without_regard_to_case(self, mock_site_context):
        cohort = CohortFactory()
        LearnerFactory(
            organisation=cohort.organisation,
            user=UserFactory(email="mixed@example.com"),
        )
        lookup = ImportLookup.build(cohort.organisation, ["MIXED@example.com"], cohort)

        result = classify_learner_entry(
            cohort.organisation, LearnerEntry("MIXED@example.com"), cohort, lookup
        )

        assert result.outcome == AddOutcome.ALREADY_LEARNER


@pytest.mark.django_db
class TestRegistrationUpdatedAt:
    def test_deactivating_advances_updated_at(self, mock_site_context):
        with time_machine.travel(datetime(2020, 1, 1, tzinfo=UTC)):
            registration = LearnerCourseRegistrationFactory()
        before = registration.updated_at

        deactivate_registration(registration.learner, registration.course)

        registration.refresh_from_db()
        assert registration.updated_at > before

    def test_self_registering_onto_a_deactivated_registration_advances_updated_at(
        self, mock_site_context
    ):
        with time_machine.travel(datetime(2020, 1, 1, tzinfo=UTC)):
            registration = LearnerCourseRegistrationFactory(is_active=False)
        before = registration.updated_at
        learner = registration.learner

        self_register(learner.user, learner.organisation, registration.course)

        registration.refresh_from_db()
        assert registration.updated_at > before


def _pending_email_learner(site: Site) -> Learner:
    user, _ = match_or_create_user(site, "typo@example.com", "Ada", "Lovelace")
    return cast(Learner, LearnerFactory(user=user))


@pytest.mark.django_db
@pytest.mark.usefixtures("_clear_resend_guard")
def test_changing_a_learner_email_records_both_addresses(
    mock_site_context: Site,
) -> None:
    learner = _pending_email_learner(mock_site_context)
    actor = cast(User, UserFactory(superuser=True))

    change_learner_email(learner, "right@example.com", actor=actor)

    assert learner.user.email == "right@example.com"
    assert_entry(
        action="learner.email_changed",
        actor=actor,
        target=learner,
        target_label="Ada Lovelace",
        organisation=learner.organisation,
        details={"old": "typo@example.com", "new": "right@example.com"},
    )


@pytest.mark.django_db
@pytest.mark.usefixtures("_clear_resend_guard")
def test_changing_a_learner_email_sends_the_setup_email_to_the_new_address_only(
    mock_site_context: Site,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    learner = _pending_email_learner(mock_site_context)
    with django_capture_on_commit_callbacks(execute=True):
        resend_account_setup_email(learner.user, learner.organisation.name)
    mail.outbox.clear()

    with django_capture_on_commit_callbacks(execute=True):
        change_learner_email(
            learner, "right@example.com", actor=UserFactory(superuser=True)
        )

    assert [message.to for message in mail.outbox] == [["right@example.com"]]
    assert learner.organisation.name in mail.outbox[0].body


@pytest.mark.django_db
def test_changing_a_learner_email_is_refused_to_an_actor_who_may_not(
    mock_site_context: Site,
) -> None:
    learner = _pending_email_learner(mock_site_context)

    with pytest.raises(AccountChangeNotPermitted):
        change_learner_email(learner, "right@example.com", actor=UserFactory())

    assert User.objects.get(pk=learner.user_id).email == "typo@example.com"
    assert not AuditLogEntry.unscoped.exists()


@pytest.mark.django_db
def test_changing_a_learner_email_is_refused_once_the_account_is_set_up(
    mock_site_context: Site,
) -> None:
    learner = cast(Learner, LearnerFactory(user__email="done@example.com"))

    with pytest.raises(AccountAlreadySetUp):
        change_learner_email(
            learner, "right@example.com", actor=UserFactory(superuser=True)
        )

    assert User.objects.get(pk=learner.user_id).email == "done@example.com"
    assert not AuditLogEntry.unscoped.exists()


class _StepFailedError(Exception):
    pass


@pytest.mark.django_db
@pytest.mark.parametrize(
    "failing_step",
    [
        "freedom_ls.accounts.account_setup.EmailAddress.objects.create",
        "freedom_ls.learner_management.learner_actions.record_learner_entry",
        "freedom_ls.learner_management.learner_actions.send_account_setup_email",
    ],
)
def test_a_failed_email_change_leaves_nothing_behind(
    mock_site_context: Site,
    mocker: MockerFixture,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    failing_step: str,
) -> None:
    learner = _pending_email_learner(mock_site_context)
    actor = UserFactory(superuser=True)
    mocker.patch(failing_step, side_effect=_StepFailedError)

    with (
        pytest.raises(_StepFailedError),
        django_capture_on_commit_callbacks(execute=True),
    ):
        change_learner_email(learner, "right@example.com", actor=actor)

    addresses = list(
        EmailAddress.objects.filter(user=learner.user).values_list("email", flat=True)
    )
    assert (learner.user.email, User.objects.get(pk=learner.user_id).email) == (
        "typo@example.com",
        "typo@example.com",
    )
    assert addresses == ["typo@example.com"]
    assert not AuditLogEntry.unscoped.exists()
    assert mail.outbox == []
