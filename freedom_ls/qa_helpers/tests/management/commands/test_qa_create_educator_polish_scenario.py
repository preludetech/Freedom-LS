"""The educator polish seed builds its cohorts with distinct, real-looking learners."""

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.models import Cohort, CohortMembership
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.qa_helpers.management.commands import (
    qa_create_educator_polish_scenario as scenario,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def polish_site(mock_site_context: Site) -> Site:
    """The mock site with the prerequisites the seed tops up."""
    site = mock_site_context
    UserFactory(email=scenario.SUPERUSER_EMAIL, is_superuser=True, is_staff=True)
    UserFactory(email=scenario.COHORT_VIEWER_EMAIL)
    north = OrganisationFactory(site=site, slug=scenario.MAIN_ORG_SLUG)
    OrganisationFactory(site=site, slug=scenario.SECOND_ORG_SLUG)
    CohortFactory(site=site, organisation=north, name="Cohort Old")
    CourseFactory(site=site, slug="course-pub")
    return site


def _seed_learners() -> list[User]:
    cohorts = Cohort._base_manager.filter(
        name__in=[scenario.CHECKPOINT_COHORT, scenario.OVER_LIMIT_COHORT]
    )
    return list(
        User.objects.filter(learner__cohortmembership__cohort__in=cohorts).distinct()
    )


def test_both_cohorts_are_built_with_no_person_in_twice(polish_site: Site) -> None:
    call_command("qa_create_educator_polish_scenario", site_name=polish_site.name)

    over = Cohort._base_manager.get(name=scenario.OVER_LIMIT_COHORT)
    assert (
        CohortMembership._base_manager.filter(cohort=over).count()
        == scenario.OVER_LIMIT_LEARNERS
    )
    named = [
        (user.first_name, user.last_name)
        for user in _seed_learners()
        if user.first_name
    ]
    assert len(named) == len(set(named))


def test_a_second_run_adds_no_learners(polish_site: Site) -> None:
    call_command("qa_create_educator_polish_scenario", site_name=polish_site.name)
    users = User.objects.count()

    call_command("qa_create_educator_polish_scenario", site_name=polish_site.name)

    assert User.objects.count() == users


def test_the_named_learners_read_as_real_people(polish_site: Site) -> None:
    call_command("qa_create_educator_polish_scenario", site_name=polish_site.name)

    named = [user for user in _seed_learners() if user.first_name]
    assert identities_that_read_as_test_data(named) == []
