"""What a flag resolves to below an organisation's own setting."""

from __future__ import annotations

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.contrib.sites.models import Site

from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.messaging_policy.factories import (
    OrganisationMessagingConfigFactory,
    SiteMessagingConfigFactory,
)
from freedom_ls.messaging_policy.inherited import InheritedValue, inherited_values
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
        InheritedValue("open", "site", "", "")
    ]


@pytest.mark.django_db
def test_without_a_site_override_the_settings_default_is_reported(
    mock_site_context: Site, settings: SettingsWrapper
) -> None:
    organisation = OrganisationFactory()

    assert inherited_values(organisation, "learner_to_cohort_peer") == [
        InheritedValue("closed", "settings", "", "")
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
def test_an_organisation_override_is_reported_as_the_organisation_by_name(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory(name="Acme")
    OrganisationMessagingConfigFactory(
        organisation=organisation, learner_to_cohort_peer="open"
    )
    cohort = CohortFactory(organisation=organisation)

    assert inherited_values(cohort, "learner_to_cohort_peer") == [
        InheritedValue("open", "organisation", "Acme", "")
    ]


@pytest.mark.django_db
def test_a_cohort_whose_organisation_inherits_reports_the_site_row(
    mock_site_context: Site,
) -> None:
    cohort = CohortFactory()
    SiteMessagingConfigFactory(learner_to_cohort_peer="open")

    assert inherited_values(cohort, "learner_to_cohort_peer") == [
        InheritedValue("open", "site", "", "")
    ]
