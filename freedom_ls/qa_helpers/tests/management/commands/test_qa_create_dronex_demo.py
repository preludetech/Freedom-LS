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

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def demo_site(mock_site_context: Site) -> Site:
    mock_site_context.name = "DemoDev"
    mock_site_context.save()
    return mock_site_context


def _learners() -> list[User]:
    return list(User.objects.filter(learner__cohortmembership__isnull=False))


def test_each_cohort_gets_its_distinct_learners_and_a_rerun_adds_none(
    demo_site: Site,
) -> None:
    call_command("qa_create_dronex_demo", "--site-name", "DemoDev", "--no-render")

    cohort_sizes = {
        cohort.name: CohortMembership.objects.filter(
            cohort=Cohort.objects.get(name=cohort.name)
        ).count()
        for cohort in demo.DEMO_COHORTS
    }
    assert cohort_sizes == {
        cohort.name: cohort.num_learners for cohort in demo.DEMO_COHORTS
    }
    names = [(user.first_name, user.last_name) for user in _learners()]
    assert len(names) == len(set(names))
    learners = User.objects.count()

    call_command("qa_create_dronex_demo", "--site-name", "DemoDev", "--no-render")

    assert User.objects.count() == learners
