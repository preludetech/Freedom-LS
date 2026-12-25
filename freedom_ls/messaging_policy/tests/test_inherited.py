"""What a flag resolves to below an organisation's own setting."""

from __future__ import annotations

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.contrib.sites.models import Site

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.messaging_policy.factories import (
    CohortMessagingConfigFactory,
    LearnerCourseRegistrationMessagingConfigFactory,
    OrganisationMessagingConfigFactory,
    SiteMessagingConfigFactory,
)
from freedom_ls.messaging_policy.inherited import (
    ORGANISATION_AND_SITE_EDUCATORS,
    InheritedValue,
    inherited_values,
)
from freedom_ls.messaging_policy.policy import LayeredMessagingPolicy
from freedom_ls.organisations.factories import OrganisationFactory


@pytest.mark.django_db
@pytest.mark.parametrize("site_value", ["inherit", "open", "closed", None])
def test_the_organisations_inherited_cohort_peer_value_is_the_policys_decision(
    mock_site_context: Site, site_value: str | None
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    first = LearnerFactory(organisation=organisation)
    second = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=first)
    CohortMembershipFactory(cohort=cohort, learner=second)
    if site_value is not None:
        SiteMessagingConfigFactory(learner_to_cohort_peer=site_value)

    (inherited,) = inherited_values(organisation, "learner_to_cohort_peer")
    decision = LayeredMessagingPolicy().can_start(
        sender=first.user, recipient=second.user, site=mock_site_context
    )

    assert (inherited.value == "open") == decision.allowed


@pytest.mark.django_db
def test_a_site_row_override_is_reported_as_the_site(mock_site_context: Site) -> None:
    organisation = OrganisationFactory()
    SiteMessagingConfigFactory(learner_to_cohort_peer="open")

    assert inherited_values(organisation, "learner_to_cohort_peer") == [
        InheritedValue("open", "site", "")
    ]


@pytest.mark.django_db
def test_without_a_site_override_the_settings_default_is_reported(
    mock_site_context: Site, settings: SettingsWrapper
) -> None:
    organisation = OrganisationFactory()

    assert inherited_values(organisation, "learner_to_cohort_peer") == [
        InheritedValue("closed", "settings", "")
    ]


@pytest.mark.django_db
@pytest.mark.parametrize("organisation_value", ["inherit", "open", "closed"])
def test_a_cohorts_inherited_cohort_peer_value_is_the_policys_decision(
    mock_site_context: Site, organisation_value: str
) -> None:
    organisation = OrganisationFactory()
    OrganisationMessagingConfigFactory(
        organisation=organisation, learner_to_cohort_peer=organisation_value
    )
    cohort = CohortFactory(organisation=organisation)
    first = LearnerFactory(organisation=organisation)
    second = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=first)
    CohortMembershipFactory(cohort=cohort, learner=second)

    (inherited,) = inherited_values(cohort, "learner_to_cohort_peer")
    decision = LayeredMessagingPolicy().can_start(
        sender=first.user, recipient=second.user, site=mock_site_context
    )

    assert (inherited.value == "open") == decision.allowed


@pytest.mark.django_db
def test_an_organisation_override_is_reported_as_the_organisation(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    OrganisationMessagingConfigFactory(
        organisation=organisation, learner_to_cohort_peer="open"
    )
    cohort = CohortFactory(organisation=organisation)

    assert inherited_values(cohort, "learner_to_cohort_peer") == [
        InheritedValue("open", "organisation", "")
    ]


@pytest.mark.django_db
def test_a_cohort_whose_organisation_inherits_reports_the_site_row(
    mock_site_context: Site,
) -> None:
    cohort = CohortFactory()
    SiteMessagingConfigFactory(learner_to_cohort_peer="open")

    assert inherited_values(cohort, "learner_to_cohort_peer") == [
        InheritedValue("open", "site", "")
    ]


def _allowed(first: Learner, second: Learner, site: Site) -> bool:
    return (
        LayeredMessagingPolicy()
        .can_start(sender=first.user, recipient=second.user, site=site)
        .allowed
    )


@pytest.mark.django_db
def test_a_learner_in_two_disagreeing_cohorts_gets_a_context_per_cohort(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    open_cohort = CohortFactory(organisation=organisation, name="Open cohort")
    closed_cohort = CohortFactory(organisation=organisation, name="Closed cohort")
    CohortMessagingConfigFactory(cohort=open_cohort, learner_to_cohort_peer="open")
    CohortMessagingConfigFactory(cohort=closed_cohort, learner_to_cohort_peer="closed")
    open_peer = LearnerFactory(organisation=organisation)
    closed_peer = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=open_cohort, learner=learner)
    CohortMembershipFactory(cohort=open_cohort, learner=open_peer)
    CohortMembershipFactory(cohort=closed_cohort, learner=learner)
    CohortMembershipFactory(cohort=closed_cohort, learner=closed_peer)

    values = inherited_values(learner, "learner_to_cohort_peer")

    assert sorted(values) == [
        InheritedValue("closed", "cohort", "Closed cohort"),
        InheritedValue("open", "cohort", "Open cohort"),
    ]
    by_context = {value.context: value.value == "open" for value in values}
    assert by_context["Open cohort"] == _allowed(learner, open_peer, mock_site_context)
    assert by_context["Closed cohort"] == _allowed(
        learner, closed_peer, mock_site_context
    )


@pytest.mark.django_db
def test_a_learners_cohorts_are_listed_by_name(mock_site_context: Site) -> None:
    learner = LearnerFactory()
    for name in ("Cohort C", "Cohort A", "Cohort B"):
        CohortMembershipFactory(
            cohort=CohortFactory(organisation=learner.organisation, name=name),
            learner=learner,
        )

    values = inherited_values(learner, "learner_to_cohort_peer")

    assert [value.context for value in values] == ["Cohort A", "Cohort B", "Cohort C"]


@pytest.mark.django_db
def test_a_learners_courses_are_listed_by_title_with_their_own_first(
    mock_site_context: Site,
) -> None:
    learner = LearnerFactory()
    cohort = CohortFactory(organisation=learner.organisation, name="Cohort A")
    CohortMembershipFactory(cohort=cohort, learner=learner)
    for title in ("Course D", "Course C"):
        LearnerCourseRegistrationFactory(learner=learner, course__title=title)
    for title in ("Course B", "Course A"):
        CohortCourseRegistrationFactory(cohort=cohort, course__title=title)

    values = inherited_values(learner, "learner_to_course_peer")

    assert [value.context for value in values] == [
        "Course C",
        "Course D",
        "Course A via Cohort A",
        "Course B via Cohort A",
    ]


@pytest.mark.django_db
def test_a_cohort_that_inherits_reports_the_organisation_layer(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    OrganisationMessagingConfigFactory(
        organisation=organisation, learner_to_educator="open"
    )
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(
        cohort=CohortFactory(organisation=organisation, name="Cohort A"),
        learner=learner,
    )

    assert inherited_values(learner, "learner_to_educator") == [
        InheritedValue("open", "organisation", "Cohort A"),
        InheritedValue("open", "organisation", ORGANISATION_AND_SITE_EDUCATORS),
    ]


@pytest.mark.django_db
def test_organisation_scoped_educators_resolve_without_the_cohort_layer(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    OrganisationMessagingConfigFactory(
        organisation=organisation, learner_to_educator="closed"
    )
    SiteMessagingConfigFactory(
        site=mock_site_context,
        offered_educator_roles=["cohort_admin", "organisation_admin"],
    )
    cohort = CohortFactory(organisation=organisation, name="Cohort A")
    CohortMessagingConfigFactory(cohort=cohort, learner_to_educator="open")
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    organisation_admin = UserFactory()
    assign_role(
        UserFactory(superuser=True),
        organisation_admin,
        "organisation_admin",
        organisation,
    )

    values = inherited_values(learner, "learner_to_educator")

    assert values == [
        InheritedValue("open", "cohort", "Cohort A"),
        InheritedValue("closed", "organisation", ORGANISATION_AND_SITE_EDUCATORS),
    ]
    assert not (
        LayeredMessagingPolicy()
        .can_start(
            sender=learner.user, recipient=organisation_admin, site=mock_site_context
        )
        .allowed
    )


@pytest.mark.django_db
def test_a_learner_with_no_cohort_or_registration_gets_one_organisation_chain_value(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    OrganisationMessagingConfigFactory(
        organisation=organisation, learner_to_course_peer="open"
    )
    learner = LearnerFactory(organisation=organisation)

    assert inherited_values(learner, "learner_to_course_peer") == [
        InheritedValue("open", "organisation", "")
    ]
    (educator,) = inherited_values(learner, "learner_to_educator")
    assert (educator.source, educator.context) == ("settings", "")


@pytest.mark.django_db
def test_course_peer_contexts_cover_own_and_cohort_registrations(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    cohort = CohortFactory(organisation=organisation, name="Cohort A")
    CohortMembershipFactory(cohort=cohort, learner=learner)
    own = LearnerCourseRegistrationFactory(learner=learner, course__title="Own course")
    LearnerCourseRegistrationMessagingConfigFactory(
        registration=own, learner_to_course_peer="open"
    )
    CohortCourseRegistrationFactory(cohort=cohort, course__title="Cohort course")
    peer = LearnerFactory(organisation=organisation)
    LearnerCourseRegistrationFactory(learner=peer, course=own.course)

    values = inherited_values(learner, "learner_to_course_peer")

    assert sorted(values) == [
        InheritedValue("closed", "settings", "Cohort course via Cohort A"),
        InheritedValue("open", "registration", "Own course"),
    ]
    own_value = next(v for v in values if v.context == "Own course")
    assert (own_value.value == "open") == _allowed(learner, peer, mock_site_context)


@pytest.mark.django_db
def test_a_cohort_registration_under_a_cohort_override_reports_the_cohort(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation, name="Cohort A")
    CohortMessagingConfigFactory(cohort=cohort, learner_to_course_peer="open")
    registration = CohortCourseRegistrationFactory(cohort=cohort)
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    peer = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=peer)

    (inherited,) = inherited_values(registration, "learner_to_course_peer")

    assert inherited == InheritedValue("open", "cohort", "")
    assert (inherited.value == "open") == _allowed(learner, peer, mock_site_context)


@pytest.mark.django_db
def test_a_cohort_registration_without_a_cohort_override_falls_to_the_organisation(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    OrganisationMessagingConfigFactory(
        organisation=organisation, learner_to_course_peer="open"
    )
    registration = CohortCourseRegistrationFactory(
        cohort=CohortFactory(organisation=organisation)
    )

    assert inherited_values(registration, "learner_to_course_peer") == [
        InheritedValue("open", "organisation", "")
    ]


@pytest.mark.django_db
def test_an_individual_registration_resolves_through_organisation_site_and_settings(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    registration = LearnerCourseRegistrationFactory(learner=learner)
    peer = LearnerFactory(organisation=organisation)
    LearnerCourseRegistrationFactory(learner=peer, course=registration.course)
    SiteMessagingConfigFactory(learner_to_course_peer="open")

    (inherited,) = inherited_values(registration, "learner_to_course_peer")

    assert inherited == InheritedValue("open", "site", "")
    assert (inherited.value == "open") == _allowed(learner, peer, mock_site_context)


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["cohort", "learner"])
def test_a_registration_carries_only_the_course_peer_flag(
    mock_site_context: Site, kind: str
) -> None:
    registration = (
        CohortCourseRegistrationFactory()
        if kind == "cohort"
        else LearnerCourseRegistrationFactory()
    )

    with pytest.raises(ValueError, match=r"has no .* setting"):
        inherited_values(registration, "learner_to_educator")
