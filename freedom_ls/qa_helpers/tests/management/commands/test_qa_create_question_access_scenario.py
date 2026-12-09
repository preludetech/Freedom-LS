"""The question access seed puts its personas in the site's default organisation."""

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    StaffMember,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands import (
    qa_create_question_access_scenario as scenario,
)
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def seeded_site(monkeypatch: pytest.MonkeyPatch) -> Site:
    """A site whose default organisation is not demodev, with the seed's prerequisites.

    The course outline, report cohorts and survey file builders are stubbed: they
    do not depend on which organisation the personas land in.
    """
    site = Site.objects.create(name="Brand Site", domain="brand.example.com")
    CourseFactory(slug=scenario.PREVIEW_SLUG, site=site)
    FormFactory(slug=f"{scenario.PREVIEW_SLUG}-module-quiz", site=site)
    UserFactory(
        email=scenario.SUPERUSER_EMAIL,
        is_superuser=True,
        is_staff=True,
        site=site,
    )
    monkeypatch.setattr(scenario, "_ensure_multi_page_quiz", lambda site, course: None)
    monkeypatch.setattr(scenario, "_ensure_reference_quiz", lambda site, course: None)
    monkeypatch.setattr(scenario, "build_report_cohort", lambda **kwargs: None)
    monkeypatch.setattr(scenario, "_ensure_survey_file", lambda site, cohort: None)
    monkeypatch.setattr(scenario, "_report", lambda *args: None)
    return site


def test_personas_join_the_sites_default_organisation(seeded_site: Site) -> None:
    default_org = get_default_organisation(seeded_site)
    assert default_org.slug != "demodev"

    call_command("qa_create_question_access_scenario", site_name="Brand Site")

    staff_orgs = set(
        StaffMember._base_manager.filter(
            user__email__in=[p.email for p in scenario.PERSONAS]
        ).values_list("organisation", flat=True)
    )
    assert staff_orgs == {default_org.pk}


def test_an_explicit_slug_names_the_organisation(seeded_site: Site) -> None:
    other = Organisation._base_manager.create(
        site=seeded_site, name="Other", slug="other"
    )

    call_command(
        "qa_create_question_access_scenario",
        site_name="Brand Site",
        organisation_slug="other",
    )

    staff_orgs = set(
        StaffMember._base_manager.filter(
            user__email__in=[p.email for p in scenario.PERSONAS]
        ).values_list("organisation", flat=True)
    )
    assert staff_orgs == {other.pk}


@pytest.fixture
def your_brand_site(seeded_site: Site, monkeypatch: pytest.MonkeyPatch) -> Site:
    """A site with the seed's prerequisites and the real report cohort builder."""
    monkeypatch.undo()
    return seeded_site


def _seed_your_brand() -> None:
    call_command(
        "qa_create_question_access_scenario",
        site_name="Brand Site",
        organisation_slug="your-brand",
    )


def test_your_brand_slug_creates_the_organisation_and_seeds_it(
    your_brand_site: Site,
) -> None:
    assert not Organisation._base_manager.filter(slug="your-brand").exists()

    _seed_your_brand()

    brand = Organisation._base_manager.get(site=your_brand_site, slug="your-brand")
    assert brand.name == "Your Brand"
    persona_emails = [p.email for p in scenario.PERSONAS]
    staff_orgs = set(
        StaffMember._base_manager.filter(user__email__in=persona_emails).values_list(
            "organisation", flat=True
        )
    )
    assert staff_orgs == {brand.pk}
    org_role_holders = set(
        ObjectRoleAssignment._base_manager.filter(
            user__email__in=persona_emails, is_active=True
        ).values_list("user__email", flat=True)
    )
    assert org_role_holders == set(persona_emails)
    cohort_names = set(
        Cohort._base_manager.filter(organisation=brand).values_list("name", flat=True)
    )
    assert {
        scenario.REPORT_COHORT,
        scenario.CLEAN_COHORT,
        scenario.DEMODEV_COHORT,
    } <= cohort_names
    assert CohortCourseRegistration._base_manager.filter(
        cohort__organisation=brand,
        cohort__name=scenario.DEMODEV_COHORT,
        course__slug=scenario.PREVIEW_SLUG,
    ).exists()


def test_seeding_your_brand_twice_keeps_one_organisation_and_registration(
    your_brand_site: Site,
) -> None:
    _seed_your_brand()
    _seed_your_brand()

    assert (
        Organisation._base_manager.filter(
            site=your_brand_site, slug="your-brand"
        ).count()
        == 1
    )
    assert (
        CohortCourseRegistration._base_manager.filter(
            cohort__name=scenario.DEMODEV_COHORT,
            course__slug=scenario.PREVIEW_SLUG,
        ).count()
        == 1
    )


def test_reseeding_in_another_organisation_leaves_personas_staff_there_only(
    seeded_site: Site,
) -> None:
    default_org = get_default_organisation(seeded_site)
    other = Organisation._base_manager.create(
        site=seeded_site, name="Other", slug="other"
    )
    call_command("qa_create_question_access_scenario", site_name="Brand Site")

    call_command(
        "qa_create_question_access_scenario",
        site_name="Brand Site",
        organisation_slug="other",
    )

    persona_emails = [p.email for p in scenario.PERSONAS]
    active_orgs = set(
        StaffMember._base_manager.filter(
            user__email__in=persona_emails, is_active=True
        ).values_list("organisation", flat=True)
    )
    assert active_orgs == {other.pk}
    assert StaffMember._base_manager.filter(
        user__email__in=persona_emails, organisation=default_org, is_active=False
    ).count() == len(scenario.PERSONAS)


def test_reseeding_reactivates_a_deactivated_cohort_registration(
    your_brand_site: Site,
) -> None:
    _seed_your_brand()
    CohortCourseRegistration._base_manager.filter(
        cohort__name=scenario.DEMODEV_COHORT,
        course__slug=scenario.PREVIEW_SLUG,
    ).update(is_active=False)

    _seed_your_brand()

    registrations = CohortCourseRegistration._base_manager.filter(
        cohort__name=scenario.DEMODEV_COHORT,
        course__slug=scenario.PREVIEW_SLUG,
    )
    assert [r.is_active for r in registrations] == [True]
