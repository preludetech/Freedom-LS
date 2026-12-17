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
from freedom_ls.accounts.models import User
from freedom_ls.comms.models import Message
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.messaging import other_educator_conversations
from freedom_ls.learner_management.factories import (
    CohortFactory,
    StaffMemberFactory,
)
from freedom_ls.learner_management.models import (
    Learner,
    LearnerCourseRegistration,
    StaffMember,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_dialogs_without_js_scenario import (
    ADMIN_EMAIL,
    CANDIDATES,
    COHORT_STAFF,
    MESSAGED_LEARNER,
    _email,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _site_context,
)
from freedom_ls.qa_helpers.seed_defaults import default_seed_site_name
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment
from freedom_ls.role_based_permissions.utils import assign_object_role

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


@pytest.mark.django_db(transaction=True)
def test_a_rerun_returns_a_candidate_made_staff_to_a_non_staff_learner() -> None:
    site = Site.objects.create(name=default_seed_site_name(), domain="testserver")
    UserFactory(email=ADMIN_EMAIL, site=site, superuser=True)
    organisation, _ = _seed_inputs(site)
    call_command("qa_create_dialogs_without_js_scenario", *SEED_ARGS)
    first, last = CANDIDATES[0]
    candidate = User._base_manager.get(email=_email(first, last))
    with _site_context(site):
        StaffMemberFactory(site=site, user=candidate, organisation=organisation)
        assign_object_role(candidate, organisation, "organisation_staff_viewer")

    call_command("qa_create_dialogs_without_js_scenario", *SEED_ARGS)

    assert not StaffMember._base_manager.filter(user=candidate).exists()
    assert not ObjectRoleAssignment._base_manager.filter(
        user=candidate, is_active=True
    ).exists()


@pytest.mark.django_db(transaction=True)
def test_the_admin_oversees_one_conversation_with_the_messaged_learner() -> None:
    site = Site.objects.create(name=default_seed_site_name(), domain="testserver")
    admin = UserFactory(email=ADMIN_EMAIL, site=site, superuser=True)
    _seed_inputs(site)

    call_command("qa_create_dialogs_without_js_scenario", *SEED_ARGS)
    call_command("qa_create_dialogs_without_js_scenario", *SEED_ARGS)

    learner = Learner._base_manager.get(user__email=_email(*MESSAGED_LEARNER))
    conversations = list(other_educator_conversations(admin, learner))
    assert len(conversations) == 1
    first, last, _ = COHORT_STAFF[0]
    messages = Message._base_manager.filter(conversation=conversations[0])
    assert list(messages.values_list("sender__email", flat=True)) == [
        _email(first, last)
    ]
