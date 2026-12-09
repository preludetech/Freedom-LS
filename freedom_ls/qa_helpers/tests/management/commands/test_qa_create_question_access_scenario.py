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
from freedom_ls.learner_management.models import StaffMember
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands import (
    qa_create_question_access_scenario as scenario,
)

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
