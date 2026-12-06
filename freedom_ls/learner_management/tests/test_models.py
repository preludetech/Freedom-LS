from __future__ import annotations

import pytest

from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.db.models.signals import post_save
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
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
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
    RunStartReason,
)
from freedom_ls.learner_management.queries import COURSE_NOT_OPEN_MESSAGE
from freedom_ls.learner_management.utils import is_registered_for_course
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.utils import get_default_organisation


# Self-registration through initiate_course_access (the chokepoint for
# self-service course access) keys on Learner: the Learner it creates, its
# idempotence, and reactivation of a deactivated learner. The backend-branching
# coverage (gated vs free, GET vs POST) is in learner_interface views.
def _initiate_course_access_url(course_slug: str) -> str:
    return reverse(
        "learner_interface:initiate_course_access", kwargs={"course_slug": course_slug}
    )


@pytest.mark.django_db
def test_self_registering_creates_a_learner_on_the_default_organisation(
    mock_site_context, site, logged_in_client, course_with_topic
):
    course = course_with_topic(access_type="free")
    user = UserFactory()
    client = logged_in_client(user)

    client.post(_initiate_course_access_url(course.slug))

    default_organisation = get_default_organisation(site)
    learner = Learner.objects.get(user=user, organisation=default_organisation)
    assert learner.is_active is True
    assert LearnerCourseRegistration.objects.filter(
        learner=learner, course=course, is_active=True
    ).exists()


@pytest.mark.django_db
def test_self_registering_twice_creates_one_learner_and_one_registration(
    mock_site_context, site, logged_in_client, course_with_topic
):
    course = course_with_topic(access_type="free")
    user = UserFactory()
    client = logged_in_client(user)
    url = _initiate_course_access_url(course.slug)

    client.post(url)
    client.post(url)

    default_organisation = get_default_organisation(site)
    assert (
        Learner.objects.filter(user=user, organisation=default_organisation).count()
        == 1
    )
    assert (
        LearnerCourseRegistration.objects.filter(
            learner__user=user, course=course
        ).count()
        == 1
    )


@pytest.mark.django_db
def test_self_registering_reactivates_a_removed_learner(
    mock_site_context, site, logged_in_client, course_with_topic
):
    course = course_with_topic(access_type="free")
    user = UserFactory()
    default_organisation = get_default_organisation(site)
    LearnerFactory(user=user, organisation=default_organisation, is_active=False)
    client = logged_in_client(user)
    assert is_registered_for_course(user, course) is False

    client.post(_initiate_course_access_url(course.slug))

    learner = Learner.objects.get(user=user, organisation=default_organisation)
    assert learner.is_active is True
    assert is_registered_for_course(user, course) is True


@pytest.mark.django_db
def test_self_registering_reactivates_a_deactivated_registration(
    mock_site_context, site, logged_in_client, course_with_topic
):
    """An admin may deactivate the registration rather than the Learner.
    Re-registering has to restore access: finding the row and leaving it
    inactive dead-ends the learner, since course_home then bounces them
    straight back to the course detail page."""
    course = course_with_topic(access_type="free")
    user = UserFactory()
    learner = LearnerFactory(user=user, organisation=get_default_organisation(site))
    LearnerCourseRegistrationFactory(learner=learner, course=course, is_active=False)
    client = logged_in_client(user)
    assert is_registered_for_course(user, course) is False

    client.post(_initiate_course_access_url(course.slug))

    assert is_registered_for_course(user, course) is True


@pytest.mark.django_db
def test_self_registering_marks_a_new_registration_as_self_registered(
    mock_site_context, logged_in_client, course_with_topic
) -> None:
    course = course_with_topic(access_type="free")
    user = UserFactory()
    client = logged_in_client(user)

    client.post(_initiate_course_access_url(course.slug))

    assert LearnerCourseRegistration.objects.get(
        learner__user=user, course=course
    ).self_registered


@pytest.mark.django_db
def test_reactivating_an_admin_registration_leaves_it_marked_as_not_self_registered(
    mock_site_context, site, logged_in_client, course_with_topic
) -> None:
    course = course_with_topic(access_type="free")
    user = UserFactory()
    learner = LearnerFactory(user=user, organisation=get_default_organisation(site))
    LearnerCourseRegistrationFactory(learner=learner, course=course, is_active=False)
    client = logged_in_client(user)

    client.post(_initiate_course_access_url(course.slug))

    assert not LearnerCourseRegistration.objects.get(
        learner=learner, course=course
    ).self_registered


# Tests for the enrolment models and their Learner relations.


@pytest.mark.django_db
class TestCohortMembershipClean:
    def test_rejects_a_learner_and_cohort_in_different_organisations(
        self, mock_site_context
    ):
        learner = LearnerFactory(organisation=OrganisationFactory())
        cohort = CohortFactory(
            organisation=OrganisationFactory(), name="Year 10 Science"
        )

        membership = CohortMembership(learner=learner, cohort=cohort)

        with pytest.raises(ValidationError):
            membership.clean()

    def test_permits_a_learner_and_cohort_in_the_same_organisation(
        self, mock_site_context
    ):
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation)
        cohort = CohortFactory(organisation=organisation, name="Year 10 Maths")

        membership = CohortMembership(learner=learner, cohort=cohort)

        membership.clean()

    def test_does_not_raise_when_learner_is_unset(self, mock_site_context):
        cohort = CohortFactory(organisation=OrganisationFactory())

        membership = CohortMembership(cohort=cohort)

        membership.clean()

    def test_does_not_raise_when_cohort_is_unset(self, mock_site_context):
        learner = LearnerFactory(organisation=OrganisationFactory())

        membership = CohortMembership(learner=learner)

        membership.clean()


@pytest.mark.django_db
class TestCohortNameUniqueness:
    """Cohort names are unique per organisation, not per site: the same name may
    be used once in each organisation."""

    def test_two_cohorts_with_one_name_in_one_organisation_are_rejected(
        self, mock_site_context
    ):
        organisation = OrganisationFactory()
        CohortFactory(organisation=organisation, name="Year 10 Science")

        with pytest.raises(IntegrityError):
            CohortFactory(organisation=organisation, name="Year 10 Science")

    def test_the_same_cohort_name_in_two_organisations_is_permitted(
        self, mock_site_context
    ):
        CohortFactory(organisation=OrganisationFactory(), name="Year 10 Science")
        CohortFactory(organisation=OrganisationFactory(), name="Year 10 Science")

        assert Cohort.objects.filter(name="Year 10 Science").count() == 2


def _restart_registration(
    previous: LearnerCourseRegistration, **fields: object
) -> LearnerCourseRegistration:
    registration: LearnerCourseRegistration = LearnerCourseRegistrationFactory(
        **{
            "learner": previous.learner,
            "course": previous.course,
            "start_reason": RunStartReason.RESTARTED,
            "restart_reason": "Fresh start",
            "previous_learner_registration": previous,
            **fields,
        }
    )
    return registration


@pytest.mark.django_db
class TestRegistrationRunConstraints:
    def test_a_superseded_and_a_current_registration_may_share_a_learner_and_course(
        self, mock_site_context: Site
    ) -> None:
        previous = LearnerCourseRegistrationFactory(superseded_at=timezone.now())

        current = _restart_registration(previous)

        assert current.superseded_at is None

    def test_two_current_registrations_for_one_learner_and_course_are_rejected(
        self, mock_site_context: Site
    ) -> None:
        previous = LearnerCourseRegistrationFactory(superseded_at=timezone.now())
        _restart_registration(previous)

        with pytest.raises(IntegrityError):
            LearnerCourseRegistrationFactory(
                learner=previous.learner, course=previous.course
            )

    def test_a_new_registration_defaults_to_registered_with_no_links(
        self, mock_site_context: Site
    ) -> None:
        registration = LearnerCourseRegistrationFactory()
        registration.refresh_from_db()

        assert registration.start_reason == RunStartReason.REGISTERED
        assert registration.restart_reason == ""
        assert registration.started_by is None
        assert registration.superseded_at is None
        assert registration.previous_learner_registration is None
        assert registration.previous_cohort_registration is None

    def test_a_restart_without_a_link_is_rejected(
        self, mock_site_context: Site
    ) -> None:
        with pytest.raises(IntegrityError):
            LearnerCourseRegistrationFactory(
                start_reason=RunStartReason.RESTARTED, restart_reason="Why"
            )

    def test_a_restart_with_a_blank_reason_is_rejected(
        self, mock_site_context: Site
    ) -> None:
        previous = LearnerCourseRegistrationFactory(superseded_at=timezone.now())

        with pytest.raises(IntegrityError):
            _restart_registration(previous, restart_reason="")

    def test_a_registered_run_with_a_link_is_rejected(
        self, mock_site_context: Site
    ) -> None:
        previous = LearnerCourseRegistrationFactory(superseded_at=timezone.now())

        with pytest.raises(IntegrityError):
            LearnerCourseRegistrationFactory(
                learner=previous.learner,
                course=previous.course,
                previous_learner_registration=previous,
            )

    def test_a_restart_with_both_links_is_rejected(
        self, mock_site_context: Site
    ) -> None:
        previous = LearnerCourseRegistrationFactory(superseded_at=timezone.now())
        cohort_registration = CohortCourseRegistrationFactory(course=previous.course)

        with pytest.raises(IntegrityError):
            _restart_registration(
                previous, previous_cohort_registration=cohort_registration
            )

    def test_a_restart_following_a_cohort_registration_is_accepted(
        self, mock_site_context: Site
    ) -> None:
        cohort_registration = CohortCourseRegistrationFactory()
        learner = LearnerFactory(organisation=cohort_registration.cohort.organisation)

        restart = LearnerCourseRegistrationFactory(
            learner=learner,
            course=cohort_registration.course,
            start_reason=RunStartReason.RESTARTED,
            restart_reason="Fresh start",
            previous_cohort_registration=cohort_registration,
        )

        assert restart.previous_cohort_registration == cohort_registration

    def test_two_restarts_of_one_cohort_registration_for_one_learner_are_rejected(
        self, mock_site_context: Site
    ) -> None:
        cohort_registration = CohortCourseRegistrationFactory()
        learner = LearnerFactory(organisation=cohort_registration.cohort.organisation)
        first = LearnerCourseRegistrationFactory(
            learner=learner,
            course=cohort_registration.course,
            start_reason=RunStartReason.RESTARTED,
            restart_reason="Fresh start",
            previous_cohort_registration=cohort_registration,
            superseded_at=timezone.now(),
        )

        with pytest.raises(IntegrityError):
            LearnerCourseRegistrationFactory(
                learner=learner,
                course=first.course,
                start_reason=RunStartReason.RESTARTED,
                restart_reason="Again",
                previous_cohort_registration=cohort_registration,
            )


@pytest.mark.django_db
class TestLearnerCourseRegistrationUniqueness:
    """One learner per organisation, one registration each -- the same user
    can hold a registration in two organisations because each organisation
    gives them a distinct Learner row."""

    def test_two_registrations_for_one_learner_and_course_are_rejected(
        self, mock_site_context
    ):
        course = CourseFactory()
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(learner=learner, course=course)

        with pytest.raises(IntegrityError):
            LearnerCourseRegistrationFactory(learner=learner, course=course)

    def test_one_user_may_register_for_one_course_through_two_organisations(
        self, mock_site_context
    ):
        user = UserFactory()
        course = CourseFactory()
        learner_a = LearnerFactory(user=user, organisation=OrganisationFactory())
        learner_b = LearnerFactory(user=user, organisation=OrganisationFactory())
        LearnerCourseRegistrationFactory(learner=learner_a, course=course)
        LearnerCourseRegistrationFactory(learner=learner_b, course=course)

        assert (
            LearnerCourseRegistration.objects.filter(
                learner__user=user, course=course
            ).count()
            == 2
        )


@pytest.mark.django_db
class TestDeactivatingALearnerPreservesRecords:
    """Removal is soft and never cascades: every enrolment and progress row a
    deactivated learner held stays exactly as it was. Only access is switched off."""

    def test_the_course_registration_stays_active(self, mock_site_context):
        learner = LearnerFactory()
        registration = LearnerCourseRegistrationFactory(learner=learner)

        learner.is_active = False
        learner.save()

        registration.refresh_from_db()
        assert registration.is_active is True

    def test_the_cohort_membership_survives(self, mock_site_context):
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation)
        membership = CohortMembershipFactory(
            learner=learner, cohort=CohortFactory(organisation=organisation)
        )

        learner.is_active = False
        learner.save()

        assert CohortMembership.objects.filter(pk=membership.pk).exists()

    def test_access_to_the_registered_course_is_suspended(self, mock_site_context):
        course = CourseFactory()
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(learner=learner, course=course)

        learner.is_active = False
        learner.save()

        assert is_registered_for_course(learner.user, course) is False


# Tests for the Learner model.


@pytest.mark.django_db
class TestLearnerUniqueness:
    """Learner.objects.create, not LearnerFactory: the factory delegates to
    ensure_learner, which is idempotent by design and so can never produce the
    duplicate row these tests need."""

    def test_duplicate_user_and_organisation_is_rejected(self, mock_site_context):
        user = UserFactory()
        organisation = OrganisationFactory()
        Learner.objects.create(user=user, organisation=organisation)

        with pytest.raises(IntegrityError):
            Learner.objects.create(user=user, organisation=organisation)

    def test_same_user_may_hold_rows_in_two_organisations(self, mock_site_context):
        user = UserFactory()
        Learner.objects.create(user=user, organisation=OrganisationFactory())
        Learner.objects.create(user=user, organisation=OrganisationFactory())

        assert Learner.objects.filter(user=user).count() == 2


@pytest.mark.django_db
class TestLearnerSite:
    def test_learner_takes_its_site_from_its_organisation(self, mock_site_context):
        organisation = OrganisationFactory()

        learner = Learner.objects.create(user=UserFactory(), organisation=organisation)

        assert learner.site_id == organisation.site_id


# Deletion semantics for the registration models: registrations PROTECT their course.


@pytest.mark.django_db
class TestRegistrationCourseProtect:
    def test_deleting_a_course_with_a_learner_registration_is_blocked(
        self, mock_site_context
    ):
        registration = LearnerCourseRegistrationFactory()

        with pytest.raises(ProtectedError), transaction.atomic():
            registration.course.delete()

    def test_deleting_a_course_with_a_cohort_registration_is_blocked(
        self, mock_site_context
    ):
        registration = CohortCourseRegistrationFactory()

        with pytest.raises(ProtectedError), transaction.atomic():
            registration.course.delete()


@pytest.mark.django_db
def test_loaded_is_active_is_the_value_the_row_was_loaded_with(mock_site_context):
    registration = LearnerCourseRegistrationFactory(is_active=False)

    loaded = LearnerCourseRegistration.objects.get(pk=registration.pk)
    loaded.is_active = True

    assert loaded.loaded_is_active is False


@pytest.mark.django_db
def test_loaded_is_active_is_none_when_is_active_is_deferred(mock_site_context):
    registration = LearnerCourseRegistrationFactory()

    loaded = LearnerCourseRegistration.objects.defer("is_active").get(
        pk=registration.pk
    )

    assert loaded.loaded_is_active is None


@pytest.mark.django_db
def test_loaded_is_active_is_none_on_an_unsaved_instance(mock_site_context):
    registration = LearnerCourseRegistrationFactory.build()

    assert registration.loaded_is_active is None


def _close_course_to_other_organisations(course: Course) -> None:
    """Make the course an organisation course of a fresh organisation, so it is
    no longer open to whichever organisation already registered for it."""
    course.audience = CourseAudience.ORGANISATION_LEARNERS
    course.save(update_fields=["audience"])
    course.organisations.add(OrganisationFactory())


@pytest.mark.django_db
def test_learner_loaded_from_the_database_carries_loaded_is_active(mock_site_context):
    learner = LearnerFactory(is_active=False)

    loaded = Learner.objects.get(pk=learner.pk)

    assert loaded.loaded_is_active is False


@pytest.mark.django_db
def test_cohort_loaded_from_the_database_carries_loaded_is_active(mock_site_context):
    cohort = CohortFactory()

    loaded = Cohort.objects.get(pk=cohort.pk)

    assert loaded.loaded_is_active is True


@pytest.mark.django_db
def test_learner_and_cohort_built_in_memory_have_no_loaded_is_active(
    mock_site_context,
):
    assert LearnerFactory.build().loaded_is_active is None
    assert CohortFactory.build().loaded_is_active is None


@pytest.mark.django_db
def test_loaded_is_active_is_what_the_first_save_wrote(mock_site_context):
    learner = LearnerFactory(is_active=False)

    assert learner.loaded_is_active is False


@pytest.mark.django_db
def test_loaded_is_active_follows_a_save_that_wrote_is_active(mock_site_context):
    learner = Learner.objects.get(pk=LearnerFactory(is_active=False).pk)

    learner.is_active = True
    learner.save()

    assert learner.loaded_is_active is True


@pytest.mark.django_db
def test_loaded_is_active_stays_when_a_save_leaves_is_active_out(mock_site_context):
    learner = Learner.objects.get(pk=LearnerFactory(is_active=False).pk)

    learner.is_active = True
    learner.save(update_fields=["organisation"])

    assert learner.loaded_is_active is False


@pytest.mark.django_db
def test_cohort_registration_loaded_from_the_database_carries_loaded_is_active(
    mock_site_context,
):
    registration = CohortCourseRegistrationFactory(is_active=False)

    loaded = CohortCourseRegistration.objects.get(pk=registration.pk)

    assert loaded.loaded_is_active is False


@pytest.mark.django_db
class TestRegistrationOrganisationCheck:
    def test_an_individual_registration_in_a_closed_organisation_is_refused(
        self, mock_site_context
    ):
        course = CourseFactory(audience=CourseAudience.ORGANISATION_LEARNERS)
        course.organisations.add(OrganisationFactory())
        registration = LearnerCourseRegistration(
            learner=LearnerFactory(), course=course
        )

        with pytest.raises(ValidationError) as error:
            registration.full_clean(exclude=["site"])

        assert COURSE_NOT_OPEN_MESSAGE in error.value.message_dict["course"]

    def test_a_cohort_registration_in_a_closed_organisation_is_refused(
        self, mock_site_context
    ):
        course = CourseFactory(audience=CourseAudience.ORGANISATION_LEARNERS)
        course.organisations.add(OrganisationFactory())
        registration = CohortCourseRegistration(cohort=CohortFactory(), course=course)

        with pytest.raises(ValidationError) as error:
            registration.full_clean(exclude=["site"])

        assert COURSE_NOT_OPEN_MESSAGE in error.value.message_dict["course"]

    def test_a_registration_in_an_open_organisation_is_accepted(
        self, mock_site_context
    ):
        learner = LearnerFactory()
        course = CourseFactory(audience=CourseAudience.ORGANISATION_LEARNERS)
        course.organisations.add(learner.organisation)
        registration = LearnerCourseRegistration(learner=learner, course=course)

        registration.full_clean(exclude=["site"])

    def test_an_individual_registration_on_a_shared_course_is_accepted(
        self, mock_site_context
    ):
        learner = LearnerFactory()
        course = CourseFactory(audience=CourseAudience.ORGANISATION_LEARNERS)
        course.organisations.add(OrganisationFactory())
        course.shared_with.add(learner.organisation)
        registration = LearnerCourseRegistration(learner=learner, course=course)

        registration.full_clean(exclude=["site"])

    def test_a_cohort_registration_on_a_shared_course_is_accepted(
        self, mock_site_context
    ):
        cohort = CohortFactory()
        course = CourseFactory(audience=CourseAudience.ORGANISATION_LEARNERS)
        course.organisations.add(OrganisationFactory())
        course.shared_with.add(cohort.organisation)
        registration = CohortCourseRegistration(cohort=cohort, course=course)

        registration.full_clean(exclude=["site"])

    # A course can gain organisations after a registration was made. The rows
    # made before that stay editable; only switching an inactive one back on
    # is a new grant of access and is refused.

    def test_an_existing_registration_is_still_saved_after_its_course_closes(
        self, mock_site_context
    ):
        registration = LearnerCourseRegistrationFactory()
        _close_course_to_other_organisations(registration.course)

        registration.full_clean(exclude=["site"])

    def test_an_existing_registration_can_be_deactivated_after_its_course_closes(
        self, mock_site_context
    ):
        registration = LearnerCourseRegistrationFactory()
        _close_course_to_other_organisations(registration.course)
        registration.is_active = False

        registration.full_clean(exclude=["site"])

    def test_reactivating_a_registration_whose_course_closed_is_refused(
        self, mock_site_context
    ):
        registration = LearnerCourseRegistrationFactory(is_active=False)
        _close_course_to_other_organisations(registration.course)
        registration.is_active = True

        with pytest.raises(ValidationError) as error:
            registration.full_clean(exclude=["site"])

        assert COURSE_NOT_OPEN_MESSAGE in error.value.message_dict["course"]

    def test_an_existing_cohort_registration_can_be_deactivated_after_its_course_closes(
        self, mock_site_context
    ):
        registration = CohortCourseRegistrationFactory()
        _close_course_to_other_organisations(registration.course)
        registration.is_active = False

        registration.full_clean(exclude=["site"])

    def test_reactivating_a_cohort_registration_whose_course_closed_is_refused(
        self, mock_site_context
    ):
        registration = CohortCourseRegistrationFactory(is_active=False)
        _close_course_to_other_organisations(registration.course)
        registration.is_active = True

        with pytest.raises(ValidationError) as error:
            registration.full_clean(exclude=["site"])

        assert COURSE_NOT_OPEN_MESSAGE in error.value.message_dict["course"]

    def test_clean_does_not_raise_when_the_learner_is_unset(self, mock_site_context):
        registration = LearnerCourseRegistration(course=CourseFactory())

        registration.clean()


REGISTRATION_FACTORIES = [
    LearnerCourseRegistrationFactory,
    CohortCourseRegistrationFactory,
]


@pytest.mark.django_db
@pytest.mark.parametrize("factory", REGISTRATION_FACTORIES)
def test_partial_save_of_is_active_moves_updated_at(mock_site_context, factory):
    registration = factory()
    before = registration.updated_at
    registration.is_active = False

    registration.save(update_fields=["is_active"])

    registration.refresh_from_db()
    assert registration.updated_at > before


@pytest.mark.django_db
@pytest.mark.parametrize("factory", REGISTRATION_FACTORIES)
def test_save_with_empty_update_fields_leaves_updated_at_unchanged(
    mock_site_context, factory
):
    registration = factory()
    before = registration.updated_at
    registration.is_active = False

    registration.save(update_fields=[])

    registration.refresh_from_db()
    assert registration.updated_at == before


@pytest.fixture
def captured_update_fields(factory):
    model = factory._meta.model
    seen: list[frozenset[str] | None] = []

    def receiver(sender, update_fields, **kwargs):
        seen.append(update_fields)

    post_save.connect(receiver, sender=model, weak=False)
    yield seen
    post_save.disconnect(receiver, sender=model)


@pytest.mark.django_db
@pytest.mark.parametrize("factory", REGISTRATION_FACTORIES)
def test_receivers_see_updated_at_alongside_is_active_in_update_fields(
    mock_site_context, factory, captured_update_fields
):
    registration = factory()

    registration.save(update_fields=["is_active"])

    assert captured_update_fields == [None, frozenset({"is_active", "updated_at"})]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "factory", [LearnerCourseRegistrationFactory, CohortCourseRegistrationFactory]
)
def test_new_registration_updated_at_is_not_before_registered_at(
    mock_site_context, factory
):
    """A new registration's updated_at used to be stamped microseconds before registered_at."""
    registration = factory()

    assert registration.updated_at >= registration.registered_at
