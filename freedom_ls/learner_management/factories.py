"""Factories for learner_management models."""

from typing import cast

import factory

from django.db import models as django_models
from django.db.models.signals import pre_delete

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
    StaffMember,
)
from freedom_ls.learner_management.signals import delete_cohort_role_rows
from freedom_ls.learner_management.utils import ensure_learner
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.site_aware_models.factories import SiteAwareFactory


class LearnerFactory(SiteAwareFactory):
    """Factory for creating Learner instances.

    Delegates to ensure_learner so that repeated calls with the same
    user/organisation return the existing row rather than violating
    unique_learner_per_organisation. The factory sets ``is_active`` to the
    requested value either way, because ensure_learner never changes an
    existing row's state.
    """

    class Meta:
        model = Learner

    user = factory.SubFactory(UserFactory)
    organisation = factory.SubFactory(OrganisationFactory)
    is_active = True

    @classmethod
    def _create(
        cls,
        model_class: type[django_models.Model],
        *args: object,
        **kwargs: object,
    ) -> django_models.Model:
        learner = ensure_learner(
            cast(User, kwargs["user"]), cast(Organisation, kwargs["organisation"])
        )
        is_active = bool(kwargs.get("is_active", True))
        if learner.is_active != is_active:
            learner.is_active = is_active
            learner.save(update_fields=["is_active"])
        return learner


class StaffMemberFactory(SiteAwareFactory):
    """Factory for creating StaffMember instances."""

    class Meta:
        model = StaffMember

    user = factory.SubFactory(UserFactory)
    organisation = factory.SubFactory(OrganisationFactory)
    is_active = True


class CohortFactory(SiteAwareFactory):
    """Factory for creating Cohort instances."""

    class Meta:
        model = Cohort

    organisation = factory.SubFactory(OrganisationFactory)
    name = factory.Sequence(lambda n: f"Cohort {n}")


class CohortMembershipFactory(SiteAwareFactory):
    """Factory for creating CohortMembership instances.

    The learner defaults into the cohort's own organisation. Left to build its
    own, it would land in a third organisation and silently persist a row that
    CohortMembership.clean() rejects -- factories never call full_clean. Pass
    an explicit ``learner`` to build a cross-organisation row deliberately.
    """

    class Meta:
        model = CohortMembership

    learner = factory.SubFactory(
        LearnerFactory, organisation=factory.SelfAttribute("..cohort.organisation")
    )
    cohort = factory.SubFactory(CohortFactory)


class LearnerCourseRegistrationFactory(SiteAwareFactory):
    """Factory for creating LearnerCourseRegistration instances."""

    class Meta:
        model = LearnerCourseRegistration

    learner = factory.SubFactory(LearnerFactory)
    course = factory.SubFactory(CourseFactory)
    is_active = True


class CohortCourseRegistrationFactory(SiteAwareFactory):
    """Factory for creating CohortCourseRegistration instances."""

    class Meta:
        model = CohortCourseRegistration

    cohort = factory.SubFactory(CohortFactory)
    course = factory.SubFactory(CourseFactory)
    is_active = True


def delete_cohort_leaving_role_rows(cohort: Cohort) -> None:
    """Delete `cohort` without the receiver that cleans up its role rows, to
    build the orphaned assignments an older database can still hold."""
    pre_delete.disconnect(delete_cohort_role_rows, sender=Cohort)
    try:
        cohort.delete()
    finally:
        pre_delete.connect(delete_cohort_role_rows, sender=Cohort)
