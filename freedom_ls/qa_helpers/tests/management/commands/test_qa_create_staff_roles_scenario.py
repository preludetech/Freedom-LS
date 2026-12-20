"""The staff roles seed builds its role grid in Your Brand, once."""

from __future__ import annotations

import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.learner_management.models import Cohort, StaffMember
from freedom_ls.learner_management.queries import active_organisation_admins
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment
from freedom_ls.role_based_permissions.utils import assign_object_role

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]

SAM = "samira.okafor@yourbrand.test"
SECOND_ADMIN = "sinazo.mbeki@yourbrand.test"
COHORT_E = "Equipment Maintenance Cohort"


@pytest.fixture
def seeded(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    UserFactory(site=site, email="demodev@email.com", is_superuser=True)
    call_command("qa_create_staff_roles_scenario")
    return site


def _your_brand(site: Site) -> Organisation:
    return Organisation._base_manager.get(site=site, slug="your-brand")


def _active_roles(email: str) -> set[tuple[str, str]]:
    """(target name, role) for each active grant; the organisation reads as "org"."""
    roles: set[tuple[str, str]] = set()
    for grant in ObjectRoleAssignment._base_manager.filter(
        user__email=email, is_active=True
    ):
        cohort = Cohort._base_manager.filter(pk=grant.object_id).first()
        roles.add((cohort.name if cohort else "org", grant.role))
    return roles


def _row_counts() -> tuple[int, ...]:
    return (
        User._base_manager.count(),
        Cohort._base_manager.count(),
        StaffMember._base_manager.count(),
        ObjectRoleAssignment._base_manager.count(),
        AuditLogEntry.unscoped.count(),
    )


def test_a_rerun_adds_no_rows(seeded: Site) -> None:
    before = _row_counts()

    call_command("qa_create_staff_roles_scenario")

    assert _row_counts() == before


def test_sam_holds_both_cohort_roles_on_the_second_cohort(seeded: Site) -> None:
    assert _active_roles(SAM) == {
        ("org", "question_bank_viewer"),
        ("org", "mark_moderator"),
        ("Agri Logistics Cohort", "cohort_viewer"),
        ("Bonded Warehouse Cohort", "cohort_admin"),
        ("Bonded Warehouse Cohort", "cohort_viewer"),
        ("Dispatch Planning Cohort", "cohort_viewer"),
    }


def test_the_admin_is_the_only_active_organisation_admin(seeded: Site) -> None:
    admins = active_organisation_admins(_your_brand(seeded))

    assert [admin.email for admin in admins] == ["demodev@email.com"]


def test_a_rerun_deactivates_the_second_admin_and_a_role_added_by_hand(
    seeded: Site,
) -> None:
    organisation = _your_brand(seeded)
    assign_object_role(
        User._base_manager.get(email=SECOND_ADMIN), organisation, "organisation_admin"
    )
    assign_object_role(
        User._base_manager.get(email=SAM),
        Cohort._base_manager.get(name=COHORT_E),
        "cohort_viewer",
    )

    call_command("qa_create_staff_roles_scenario")

    assert _active_roles(SECOND_ADMIN) == set()
    assert (COHORT_E, "cohort_viewer") not in _active_roles(SAM)


def test_nobody_holds_a_role_on_cohort_e(seeded: Site) -> None:
    cohort = Cohort._base_manager.get(name=COHORT_E)

    assert not ObjectRoleAssignment._base_manager.filter(
        object_id=str(cohort.pk), is_active=True
    ).exists()


def test_every_staff_person_has_an_active_staff_member_row(seeded: Site) -> None:
    rows = StaffMember._base_manager.filter(organisation=_your_brand(seeded))

    assert rows.count() == 8
    assert all(row.is_active for row in rows)


def test_names_read_as_real_ones(seeded: Site) -> None:
    users = User._base_manager.filter(email__endswith="@yourbrand.test")
    cohorts = Cohort._base_manager.filter(organisation=_your_brand(seeded))

    assert identities_that_read_as_test_data(users, cohorts) == []
