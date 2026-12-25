"""The force-delete QA seed writes to the default seed site."""

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command
from django.test import override_settings

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.course_applications.models import AnonymousApplicant
from freedom_ls.learner_management.models import (
    Cohort,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands import qa_create_force_delete_users
from freedom_ls.qa_helpers.management.commands.qa_create_force_delete_users import (
    APPLICANT_EMAIL,
    NEVER_EMAIL,
    PEOPLE_NAMES,
    STALE_EMAIL,
    SUPER_EMAIL,
    TWO_ORG_EMAILS,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


class _SiteRequestedError(Exception):
    def __init__(self, name: str) -> None:
        self.name = name


def test_seeds_the_forced_site_when_one_is_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def stop_at_site_lookup(name: str) -> None:
        raise _SiteRequestedError(name)

    monkeypatch.setattr(qa_create_force_delete_users, "_get_site", stop_at_site_lookup)

    with (
        override_settings(FORCE_SITE_NAME="Pinned"),
        pytest.raises(_SiteRequestedError) as raised,
    ):
        call_command("qa_create_force_delete_users")

    assert raised.value.name == "Pinned"


def _landing_site() -> tuple[Site, Organisation]:
    site = Site.objects.create(name="Landing", domain="landing.example.com")
    return site, get_default_organisation(site)


def test_landing_report_says_educator_opens_on_home_when_it_sorts_first() -> None:
    site, home = _landing_site()
    OrganisationFactory(site=site, name="Zzz Last", slug="zzz-last")

    lines = qa_create_force_delete_users._landing_lines(site, home)

    text = "\n".join(line for line, _ in lines)
    landing_line = lines[0][0]
    assert home.name in landing_line
    assert home.slug in landing_line
    assert f"/educator/organisations/{home.slug}/" in text
    assert all(colour != "yellow" for _, colour in lines)


def test_landing_report_warns_when_another_organisation_sorts_first() -> None:
    site, home = _landing_site()
    OrganisationFactory(site=site, name="Aaa First", slug="aaa-first")

    lines = qa_create_force_delete_users._landing_lines(site, home)

    text = "\n".join(line for line, _ in lines)
    landing_line = lines[0][0]
    assert "Aaa First" in landing_line
    assert "aaa-first" in landing_line
    assert f"/educator/organisations/{home.slug}/" in text
    warnings = [line for line, colour in lines if colour == "yellow"]
    assert len(warnings) == 1
    assert home.name in warnings[0]


NORTHWIND_SLUG = "northwind-logistics"


@pytest.fixture
def qa_site(mock_site_context: object) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


@pytest.fixture
def seeded_site(qa_site: Site) -> Site:
    call_command("qa_create_force_delete_users")
    call_command("qa_create_force_delete_users")
    return qa_site


@pytest.mark.django_db(transaction=True)
def test_a_second_run_makes_one_row_per_person_cohort_and_learner(
    seeded_site: Site,
) -> None:
    emails = [*TWO_ORG_EMAILS, APPLICANT_EMAIL, SUPER_EMAIL, STALE_EMAIL, NEVER_EMAIL]

    assert User.objects.filter(email__in=emails).count() == len(emails)
    assert (
        Cohort.objects.filter(name=qa_create_force_delete_users.COHORT_NAME).count()
        == 2
    )
    assert Learner.objects.filter(user__email__in=emails).count() == 6
    assert AnonymousApplicant.objects.filter(email=APPLICANT_EMAIL).count() == 1
    assert CohortMembership.objects.count() == 4
    assert LearnerCourseRegistration.objects.count() == 5


@pytest.mark.django_db(transaction=True)
def test_a_second_run_adds_no_courses(qa_site: Site) -> None:
    call_command("qa_create_force_delete_users")
    count = Course.objects.count()

    call_command("qa_create_force_delete_users")

    assert count == 4
    assert Course.objects.count() == count


@pytest.mark.django_db(transaction=True)
def test_rebuilding_the_seeded_courses_first_leaves_the_scenario_intact(
    qa_site: Site,
) -> None:
    call_command("qa_create_seeded_courses")
    call_command("qa_create_force_delete_users")
    call_command("qa_create_seeded_courses")
    call_command("qa_create_force_delete_users")

    course = Course.objects.get(slug=qa_create_force_delete_users.TWO_ORG_COURSE_SLUG)
    assert {o.slug for o in course.organisations.all()} == {
        YOUR_BRAND_SLUG,
        NORTHWIND_SLUG,
    }
    assert LearnerCourseRegistration.objects.count() == 5
    assert AnonymousApplicant.objects.filter(email=APPLICANT_EMAIL).count() == 1


@pytest.mark.django_db(transaction=True)
def test_the_learners_are_in_your_brand_and_northwind_logistics(
    seeded_site: Site,
) -> None:
    slugs = set(
        Learner.objects.filter(user__email=TWO_ORG_EMAILS[0]).values_list(
            "organisation__slug", flat=True
        )
    )
    stale_slugs = set(
        Learner.objects.filter(user__email=STALE_EMAIL).values_list(
            "organisation__slug", flat=True
        )
    )

    assert slugs == {YOUR_BRAND_SLUG, NORTHWIND_SLUG}
    assert stale_slugs == {YOUR_BRAND_SLUG}


@pytest.mark.django_db(transaction=True)
def test_the_superuser_is_samuel_adeyemi(seeded_site: Site) -> None:
    superuser = User.objects.get(email="samuel.adeyemi@yourbrand.test")

    assert (superuser.first_name, superuser.last_name) == ("Samuel", "Adeyemi")
    assert superuser.is_superuser


@pytest.mark.django_db(transaction=True)
def test_no_person_cohort_or_organisation_reads_as_test_data(
    seeded_site: Site,
) -> None:
    users = User.objects.filter(email__in=PEOPLE_NAMES)
    cohorts = Cohort.objects.filter(name=qa_create_force_delete_users.COHORT_NAME)
    organisations = Organisation.objects.filter(
        slug__in=[YOUR_BRAND_SLUG, NORTHWIND_SLUG]
    )

    assert identities_that_read_as_test_data(users, cohorts, organisations) == []
