"""The Drone-X demo builds its cohorts with distinct, real-looking learners."""

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.models import User
from freedom_ls.learner_management.models import Cohort, CohortMembership
from freedom_ls.qa_helpers.management.commands import qa_create_dronex_demo as demo
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def demo_site(mock_site_context: Site) -> Site:
    mock_site_context.name = "DemoDev"
    mock_site_context.save()
    return mock_site_context


def _learners() -> list[User]:
    return list(User.objects.filter(learner__cohortmembership__isnull=False))


def test_each_cohort_gets_its_learners_and_no_person_twice(demo_site: Site) -> None:
    call_command("qa_create_dronex_demo", "--site-name", "DemoDev", "--no-render")

    for demo_cohort in demo.DEMO_COHORTS:
        cohort = Cohort.objects.get(name=demo_cohort.name)
        assert (
            CohortMembership.objects.filter(cohort=cohort).count()
            == demo_cohort.num_learners
        )
    names = [(user.first_name, user.last_name) for user in _learners()]
    assert len(names) == len(set(names))


def test_a_second_run_adds_no_learners(demo_site: Site) -> None:
    call_command("qa_create_dronex_demo", "--site-name", "DemoDev", "--no-render")
    learners = User.objects.count()

    call_command("qa_create_dronex_demo", "--site-name", "DemoDev", "--no-render")

    assert User.objects.count() == learners


def test_the_learners_read_as_real_people(demo_site: Site) -> None:
    call_command("qa_create_dronex_demo", "--site-name", "DemoDev", "--no-render")

    assert identities_that_read_as_test_data(_learners()) == []
