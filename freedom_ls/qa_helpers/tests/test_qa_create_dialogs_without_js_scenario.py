"""The dialogs-without-JavaScript seed writes into the site and organisation
it is given."""

from __future__ import annotations

from typing import cast

import djclick as click
import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.models import LearnerCourseRegistration
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_dialogs_without_js_scenario import (
    ADMIN_EMAIL,
)
from freedom_ls.qa_helpers.seed_defaults import default_seed_site_name

pytestmark = pytest.mark.dev_tooling

SEED_ARGS = (
    "--organisation-slug",
    "acme",
    "--course-slug",
    "paging-course",
    "--num-learners",
    "3",
    "--staffed-cohort",
    "Staffed",
    "--second-cohort",
    "Second",
)


def _seed_inputs(site: Site) -> tuple[Organisation, Course]:
    """The organisation, course and cohorts SEED_ARGS name."""
    organisation = cast(Organisation, OrganisationFactory(site=site, slug="acme"))
    course = cast(Course, CourseFactory(site=site, slug="paging-course"))
    for name in ("Staffed", "Second"):
        CohortFactory(site=site, organisation=organisation, name=name)
    return organisation, course


@pytest.mark.django_db(transaction=True)
def test_the_seed_registers_its_learners_in_the_named_organisation_and_site() -> None:
    site = Site.objects.create(name=default_seed_site_name(), domain="testserver")
    UserFactory(email=ADMIN_EMAIL, site=site, superuser=True)
    organisation, course = _seed_inputs(site)

    call_command("qa_create_dialogs_without_js_scenario", *SEED_ARGS)

    registrations = LearnerCourseRegistration._base_manager.filter(course=course)
    assert registrations.count() == 3
    assert {r.learner.organisation_id for r in registrations} == {organisation.pk}


@pytest.mark.django_db(transaction=True)
def test_the_seed_stops_when_the_admin_belongs_to_another_site() -> None:
    site = Site.objects.create(name=default_seed_site_name(), domain="testserver")
    _seed_inputs(site)
    elsewhere = Site.objects.create(name="Elsewhere", domain="elsewhere")
    admin = UserFactory(email=ADMIN_EMAIL, site=elsewhere)

    with pytest.raises(click.ClickException, match=ADMIN_EMAIL):
        call_command("qa_create_dialogs_without_js_scenario", *SEED_ARGS)

    admin.refresh_from_db()
    assert not admin.profile_picture
