"""The report fixture matrix must be buildable in more than one organisation.

qa_helpers is otherwise untested developer tooling. These fixtures are the
exception because they are destructive: --reset deletes rows, and getting its
scope wrong silently empties a QA dataset somebody is midway through using.
"""

from __future__ import annotations

import pytest

from freedom_ls.accounts.models import User
from freedom_ls.learner_management.models import CohortMembership
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.qa_helpers.management.commands.qa_create_report_cohort import (
    build_report_cohort,
)
from freedom_ls.qa_helpers.management.commands.qa_create_report_fixtures import (
    COHORT_FIXTURES,
    _reset_fixtures,
)
from freedom_ls.qa_helpers.seed_names import organisation_email_domain

pytestmark = [pytest.mark.fls_internal, pytest.mark.dev_tooling]


def _fixture():
    """One cohort fixture spec, whichever the matrix happens to list first."""
    return COHORT_FIXTURES[0]


def _seed_cohort(site, organisation, fixture, num_learners: int = 2):
    """A fixture cohort in ``organisation``, built by the seed itself."""
    return build_report_cohort(
        site=site,
        cohort_name=fixture.cohort_name,
        num_learners=num_learners,
        course_slugs=(),
        inactive_course_slugs=(),
        num_flagged=0,
        no_progress=True,
        educator_email=None,
        organisation=organisation,
    )


def _learner_emails(organisation) -> set[str]:
    return set(
        User.objects.filter(learner__organisation=organisation).values_list(
            "email", flat=True
        )
    )


@pytest.mark.django_db
def test_a_reset_in_one_organisation_leaves_another_organisations_learners(
    mock_site_context,
):
    """--reset must not reach across organisations.

    Scoped by site alone, a reset in the organisation QA is currently working
    in would delete the learners backing the identically-named fixture cohort
    in every other organisation, cascading their memberships and progress and
    leaving those cohorts standing but empty.
    """
    site = mock_site_context
    fixture = _fixture()
    keep = OrganisationFactory(name="Kept Organisation", slug="kept")
    reset = OrganisationFactory(name="Reset Organisation", slug="reset")
    _seed_cohort(site, keep, fixture)
    _seed_cohort(site, reset, fixture)

    _reset_fixtures(site, reset, [fixture])

    assert len(_learner_emails(keep)) == 2
    assert CohortMembership.objects.filter(learner__organisation=keep).count() == 2


@pytest.mark.django_db
def test_a_reset_deletes_its_own_organisations_learners(mock_site_context):
    """The other half of the scoping claim: the target really is cleared.

    Without this, scoping the delete to nothing at all would pass the test
    above for the wrong reason.
    """
    site = mock_site_context
    fixture = _fixture()
    organisation = OrganisationFactory(name="Reset Organisation", slug="reset")
    _seed_cohort(site, organisation, fixture)

    _reset_fixtures(site, organisation, [fixture])

    assert not _learner_emails(organisation)


@pytest.mark.django_db
def test_two_organisations_get_different_email_domains(mock_site_context):
    first = OrganisationFactory(name="First", slug="first")
    second = OrganisationFactory(name="Second", slug="second")

    assert organisation_email_domain(first) != organisation_email_domain(second)


@pytest.mark.django_db
def test_a_long_organisation_slug_gives_a_valid_distinct_domain(mock_site_context):
    shared = "national-federation-of-technical-institutes"
    first = OrganisationFactory(name="First", slug=f"{shared}-north")
    second = OrganisationFactory(name="Second", slug=f"{shared}-south")

    first_domain = organisation_email_domain(first)
    second_domain = organisation_email_domain(second)

    assert first_domain != second_domain
    assert len(first_domain.split(".")[0]) <= 63


@pytest.mark.django_db
def test_a_non_ascii_organisation_slug_yields_an_ascii_domain(mock_site_context):
    organisation = OrganisationFactory(
        name="Восточно-Европейская Академия", slug="восточно-европейская-академия"
    )

    domain = organisation_email_domain(organisation)

    assert domain.isascii()
    assert domain.endswith(".test")
