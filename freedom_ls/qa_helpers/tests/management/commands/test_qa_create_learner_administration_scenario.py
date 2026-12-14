"""The learner administration seed builds believable people, courses and cohorts, a re-run adds no copy, and a re-run makes its active learners active again."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.core.management import call_command
from django.test import override_settings

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem, Course, Topic
from freedom_ls.learner_management.learner_actions import deactivate_learner
from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_learner_administration_scenario import (
    COHORT_A,
    COHORT_B,
    COHORT_C,
    COHORT_OLD,
    COHORT_S,
    EMAIL_DOMAIN,
    ORG_ADMIN_EMAIL,
    PUB_COURSE,
    _seed,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.tests.factories import SiteFactory

pytestmark = [pytest.mark.fls_internal, pytest.mark.dev_tooling]

COHORT_NAMES = [COHORT_A, COHORT_B, COHORT_C, COHORT_OLD, COHORT_S]


@pytest.fixture
def seeded_site(mock_site_context):
    site = SiteFactory(name="DemoDev")
    SiteFactory(name="Elsewhere")
    with override_settings(FORCE_SITE_NAME=None):
        call_command("qa_create_learner_administration_scenario")
        call_command("qa_create_learner_administration_scenario")
    return site


def _seed_users() -> list[User]:
    return list(User._base_manager.filter(email__endswith=EMAIL_DOMAIN))


@pytest.mark.django_db
def test_a_double_run_makes_one_row_per_person_cohort_and_course(seeded_site) -> None:
    emails = [user.email for user in _seed_users()]
    assert len(emails) == len(set(emails)) == 15
    assert Cohort._base_manager.filter(name__in=COHORT_NAMES).count() == 5
    assert Course._base_manager.filter(site=seeded_site).count() == 4
    assert Topic._base_manager.filter(site=seeded_site).count() == 6
    assert ContentCollectionItem._base_manager.filter(site=seeded_site).count() == 6


@pytest.mark.django_db
def test_a_course_is_found_by_slug_when_its_title_changed(seeded_site) -> None:
    Course._base_manager.filter(slug=PUB_COURSE[1]).update(title="Renamed")
    with override_settings(FORCE_SITE_NAME=None):
        call_command("qa_create_learner_administration_scenario")
    assert Course._base_manager.filter(slug=PUB_COURSE[1]).count() == 1
    assert Topic._base_manager.filter(site=seeded_site).count() == 6


@pytest.mark.django_db
def test_the_data_is_in_your_brand_and_northwind_logistics(seeded_site) -> None:
    organisations = {
        cohort.name: cohort.organisation.name
        for cohort in Cohort._base_manager.select_related("organisation").all()
    }
    assert organisations == {
        COHORT_A: "Your Brand",
        COHORT_B: "Your Brand",
        COHORT_C: "Your Brand",
        COHORT_OLD: "Your Brand",
        COHORT_S: "Northwind Logistics",
    }


@pytest.mark.django_db
def test_the_default_organisation_learner_is_the_only_one_outside_both(
    seeded_site,
) -> None:
    outside = Learner._base_manager.exclude(
        organisation__slug__in=["your-brand", "northwind-logistics"]
    ).select_related("user", "organisation")
    assert [learner.user.email for learner in outside] == [
        "deirdre.walsh@yourbrand.test"
    ]
    assert outside[0].organisation.is_default


@pytest.mark.django_db
def test_the_org_admin_is_oliver_grant(seeded_site) -> None:
    oliver = User._base_manager.get(email=ORG_ADMIN_EMAIL)
    assert (oliver.first_name, oliver.last_name) == ("Oliver", "Grant")


@pytest.mark.django_db
def test_the_learner_on_another_site_stays_on_it(seeded_site) -> None:
    avery = User._base_manager.get(email="avery.collins@yourbrand.test")
    assert avery.site.name == "Elsewhere"


@pytest.mark.django_db
def test_nothing_the_seed_created_reads_as_test_data(seeded_site) -> None:
    cohorts = Cohort._base_manager.filter(name__in=COHORT_NAMES)
    organisations = Organisation._base_manager.filter(
        slug__in=["your-brand", "northwind-logistics"]
    )
    assert (
        identities_that_read_as_test_data(_seed_users(), cohorts, organisations) == []
    )


def _learner(email: str) -> Learner:
    return Learner._base_manager.get(user__email=email)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "email", ["solomon.khumalo@yourbrand.test", "deirdre.walsh@yourbrand.test"]
)
def test_a_rerun_reactivates_a_learner_a_qa_run_deactivated(
    mock_site_context, email: str
) -> None:
    SiteFactory(name="Away")
    _seed(mock_site_context)
    deactivate_learner(_learner(email))

    _seed(mock_site_context)

    assert _learner(email).is_active is True
