"""The question access seed builds in Your Brand and is safe to run twice."""

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    StaffMember,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands import (
    qa_create_question_access_scenario as scenario,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import (
    YOUR_BRAND_SLUG,
    ensure_your_brand_organisation,
)
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def seeded_site(mock_site_context: Site, monkeypatch: pytest.MonkeyPatch) -> Site:
    """The mock site with the seed's prerequisites.

    The course outline, report cohorts and survey file builders are stubbed: they
    do not depend on which organisation the personas land in.
    """
    site = mock_site_context
    CourseFactory(slug=scenario.PREVIEW_SLUG)
    FormFactory(slug=f"{scenario.PREVIEW_SLUG}-module-quiz")
    UserFactory(email=scenario.SUPERUSER_EMAIL, is_superuser=True, is_staff=True)
    monkeypatch.setattr(scenario, "_ensure_multi_page_quiz", lambda site, course: None)
    monkeypatch.setattr(scenario, "_ensure_reference_quiz", lambda site, course: None)
    monkeypatch.setattr(scenario, "build_report_cohort", lambda **kwargs: None)
    monkeypatch.setattr(scenario, "_ensure_survey_file", lambda site, cohort: None)
    monkeypatch.setattr(scenario, "_report", lambda *args: None)
    return site


def test_personas_join_your_brand_by_default(seeded_site: Site) -> None:
    call_command("qa_create_question_access_scenario", site_name=seeded_site.name)

    brand = Organisation._base_manager.get(site=seeded_site, slug=YOUR_BRAND_SLUG)
    staff_orgs = set(
        StaffMember._base_manager.filter(
            user__email__in=[p.email for p in scenario.PERSONAS]
        ).values_list("organisation", flat=True)
    )
    assert staff_orgs == {brand.pk}


def test_an_explicit_slug_names_the_organisation(seeded_site: Site) -> None:
    other = Organisation._base_manager.create(
        site=seeded_site, name="Other", slug="other"
    )

    call_command(
        "qa_create_question_access_scenario",
        site_name=seeded_site.name,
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


def _seed_your_brand(site: Site) -> None:
    call_command(
        "qa_create_question_access_scenario",
        site_name=site.name,
        organisation_slug="your-brand",
    )


def test_your_brand_slug_creates_the_organisation_and_seeds_it(
    your_brand_site: Site,
) -> None:
    assert not Organisation._base_manager.filter(slug="your-brand").exists()

    _seed_your_brand(your_brand_site)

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
    _seed_your_brand(your_brand_site)
    _seed_your_brand(your_brand_site)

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
    default_org = ensure_your_brand_organisation(seeded_site)
    other = Organisation._base_manager.create(
        site=seeded_site, name="Other", slug="other"
    )
    call_command("qa_create_question_access_scenario", site_name=seeded_site.name)

    call_command(
        "qa_create_question_access_scenario",
        site_name=seeded_site.name,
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
    _seed_your_brand(your_brand_site)
    CohortCourseRegistration._base_manager.filter(
        cohort__name=scenario.DEMODEV_COHORT,
        course__slug=scenario.PREVIEW_SLUG,
    ).update(is_active=False)

    _seed_your_brand(your_brand_site)

    registrations = CohortCourseRegistration._base_manager.filter(
        cohort__name=scenario.DEMODEV_COHORT,
        course__slug=scenario.PREVIEW_SLUG,
    )
    assert [r.is_active for r in registrations] == [True]


def test_a_second_run_makes_one_row_per_person_and_cohort(
    your_brand_site: Site,
) -> None:
    _seed_your_brand(your_brand_site)
    _seed_your_brand(your_brand_site)

    persona_emails = [p.email for p in scenario.PERSONAS]
    assert User.objects.filter(email__in=persona_emails).count() == len(persona_emails)
    assert StaffMember._base_manager.filter(
        user__email__in=persona_emails
    ).count() == len(persona_emails)
    for name in (
        scenario.REPORT_COHORT,
        scenario.CLEAN_COHORT,
        scenario.DEMODEV_COHORT,
    ):
        assert Cohort._base_manager.filter(name=name).count() == 1


def test_the_report_cohorts_are_in_your_brand(your_brand_site: Site) -> None:
    _seed_your_brand(your_brand_site)

    organisations = set(
        Cohort._base_manager.filter(
            name__in=[scenario.REPORT_COHORT, scenario.CLEAN_COHORT]
        ).values_list("organisation__slug", flat=True)
    )
    assert organisations == {YOUR_BRAND_SLUG}


def test_nothing_the_seed_created_reads_as_test_data(your_brand_site: Site) -> None:
    _seed_your_brand(your_brand_site)

    cohorts = Cohort._base_manager.filter(
        name__in=[
            scenario.REPORT_COHORT,
            scenario.CLEAN_COHORT,
            scenario.DEMODEV_COHORT,
        ]
    )
    users = User.objects.filter(
        email__in=[p.email for p in scenario.PERSONAS]
    ) | User.objects.filter(learner__cohortmembership__cohort__in=cohorts)
    forms = Form._base_manager.filter(slug__startswith=scenario.PREVIEW_SLUG)

    assert identities_that_read_as_test_data(users.distinct(), cohorts) == []
    assert [form.title for form in forms if "QA" in form.title] == []


def test_the_report_cohorts_have_realistic_names(your_brand_site: Site) -> None:
    for name in (scenario.REPORT_COHORT, scenario.CLEAN_COHORT):
        assert "Report" not in name
        assert "Clean" not in name


def test_the_preview_course_lookup_follows_the_preview_seed_slug() -> None:
    from freedom_ls.qa_helpers.management.commands import (
        qa_create_course_content_preview as preview,
    )

    assert scenario.PREVIEW_SLUG == preview.PREVIEW_SLUG
