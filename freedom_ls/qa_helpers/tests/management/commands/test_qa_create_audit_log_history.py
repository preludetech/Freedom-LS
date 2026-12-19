"""The audit log history seed builds in Your Brand, runs twice without writing again,
and looks up a named organisation slug on the default seed site only."""

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.test import override_settings

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.qa_helpers.management.commands import qa_create_audit_log_history
from freedom_ls.qa_helpers.management.commands.qa_apply_persona_map import (
    parse_persona_map,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]

COHORT_NAMES = [
    qa_create_audit_log_history.COHORT_NAME,
    qa_create_audit_log_history.OTHER_COHORT_NAME,
]
# Marcus Ellis is deleted by the seed, so he is never found again.
PEOPLE = [("Priya", "Naidoo"), ("Zinhle", "Dlamini"), ("Tomas", "Berg")]


@pytest.fixture
def seed_site(mock_site_context: object) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    UserFactory(email="demodev@email.com")
    return site


def _emails() -> list[str]:
    return [qa_create_audit_log_history._email_for(*name) for name in PEOPLE]


def test_a_second_run_writes_no_second_copy_of_anything(seed_site: Site) -> None:
    call_command("qa_create_audit_log_history")
    entries = AuditLogEntry.objects.count()
    users = User.objects.count()

    call_command("qa_create_audit_log_history")

    assert (
        AuditLogEntry.objects.count(),
        User.objects.count(),
        Cohort.objects.filter(name__in=COHORT_NAMES).count(),
        User.objects.filter(email__in=_emails()).count(),
    ) == (entries, users, 2, len(PEOPLE))


def test_the_data_is_in_your_brand(seed_site: Site) -> None:
    call_command("qa_create_audit_log_history")

    cohorts = Cohort.objects.filter(name__in=COHORT_NAMES)
    learners = Learner.objects.filter(user__email__in=_emails())
    assert {c.organisation.slug for c in cohorts} == {YOUR_BRAND_SLUG}
    assert {learner.organisation.slug for learner in learners} == {YOUR_BRAND_SLUG}


def test_no_name_or_email_reads_as_test_data(seed_site: Site) -> None:
    call_command("qa_create_audit_log_history")

    users = User.objects.exclude(email="demodev@email.com")
    cohorts = Cohort.objects.filter(name__in=COHORT_NAMES)
    assert identities_that_read_as_test_data(users, cohorts) == []


def test_slug_shared_with_another_site_names_the_seed_sites_organisation() -> None:
    pinned = Site.objects.create(name="Pinned", domain="pinned.example.com")
    elsewhere = Site.objects.create(name="Elsewhere", domain="elsewhere.example.com")
    OrganisationFactory(site=elsewhere, slug="shared")
    seeded = OrganisationFactory(site=pinned, slug="shared")
    # An existing cohort makes the command return right after picking the organisation.
    CohortFactory(
        site=pinned, organisation=seeded, name=qa_create_audit_log_history.COHORT_NAME
    )

    with override_settings(FORCE_SITE_NAME="Pinned"):
        call_command("qa_create_audit_log_history", organisation_slug="shared")

    assert not AuditLogEntry.objects.exists()


def test_no_bulk_learner_takes_an_address_the_persona_map_gives_another_flow(
    seed_site: Site,
) -> None:
    persona_map = settings.BASE_DIR / ".claude/user-docs/personas.md"
    persona_emails = {
        persona.new_email for persona in parse_persona_map(persona_map.read_text())
    }

    call_command("qa_create_audit_log_history")

    members = User.objects.filter(
        learner__cohortmembership__cohort__name=qa_create_audit_log_history.COHORT_NAME
    ).values_list("email", flat=True)
    assert set(members) & persona_emails == set()
    assert len(set(members)) == qa_create_audit_log_history.BULK_COUNT + 2


def test_bulk_names_leave_out_names_already_taken() -> None:
    taken = {("Theo", "Delacroix")}

    names = qa_create_audit_log_history._bulk_names(taken)

    assert len(names) == len(set(names)) == qa_create_audit_log_history.BULK_COUNT
    assert ("Theo", "Delacroix") not in names
