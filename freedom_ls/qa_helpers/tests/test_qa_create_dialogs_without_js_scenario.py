"""The dialogs-without-JavaScript seed writes into the organisation it is given."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.models import LearnerCourseRegistration
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.qa_helpers.management.commands.qa_create_dialogs_without_js_scenario import (
    ADMIN_EMAIL,
)
from freedom_ls.qa_helpers.seed_defaults import default_seed_site_name

pytestmark = pytest.mark.dev_tooling


@pytest.mark.django_db(transaction=True)
def test_the_seed_registers_its_learners_in_the_named_organisation() -> None:
    site = Site.objects.create(name=default_seed_site_name(), domain="testserver")
    UserFactory(email=ADMIN_EMAIL, site=site, superuser=True)
    organisation = OrganisationFactory(site=site, slug="acme")
    course = CourseFactory(site=site, slug="paging-course")
    for name in ("Staffed", "Second"):
        CohortFactory(site=site, organisation=organisation, name=name)

    call_command(
        "qa_create_dialogs_without_js_scenario",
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

    registrations = LearnerCourseRegistration._base_manager.filter(course=course)
    assert registrations.count() == 3
    assert {r.learner.organisation_id for r in registrations} == {organisation.pk}
