"""Seed the staff-table render QA data set (user-manual render bugs).

Builds organisation "QA Staff Org" on the target site, with the site's
superuser (demodev@email.com on DemoDev) as its organisation_admin, and five
staff personas whose rows stress the staff table's layout:

- Multi Cohort (multi@qa.test): cohort_admin on three "RPL Intake" cohorts
  plus organisation_staff_viewer.
- Four Cohorts (four@qa.test): cohort_admin on four long-named cohorts.
- Whole Org (whole@qa.test): organisation_staff_viewer.
- Bartholomew Montgomery-Featherstonehaugh: organisation_staff_roles_viewer.
- Inactive Member (inactive@qa.test): organisation_staff_viewer, with an
  inactive StaffMember row.

Every persona's password is its own email address, with a verified primary
EmailAddress. Grants use the raw role utilities, granted by the superuser.
Idempotent: re-running reuses existing rows and restores names, grants and
StaffMember active flags.

qa_create_staff_administration_scenario removes every organisation role the
superuser holds, QA Staff Org's included, so run this command again after
that one. The two data sets cannot both be current.

Usage:
    uv run python manage.py qa_create_staff_table_render_scenario
    uv run python manage.py qa_create_staff_table_render_scenario --site-name DemoDev
"""

from __future__ import annotations

import djclick as click

from django.contrib.sites.models import Site

from freedom_ls.accounts.models import User
from freedom_ls.learner_management.models import Cohort, StaffMember
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_cohort_administration_scenario import (
    _ensure_cohort,
    _ensure_organisation,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_create_staff_administration_scenario import (
    SUPERUSER_EMAIL,
    _ensure_user,
    _set_staff_member_state,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.role_based_permissions.utils import assign_object_role

ORG_NAME = "QA Staff Org"
ORG_SLUG = "qa-staff-org"
MULTI_COHORTS = (
    "RPL Intake February 2027",
    "RPL Intake June 2026",
    "RPL Intake September 2027",
)
FOUR_COHORTS = tuple(
    f"Long Named Evening Cohort {word} 2027"
    for word in ("Alpha", "Bravo", "Charlie", "Delta")
)


def _seed(site: Site) -> None:
    superuser: User | None = User._base_manager.filter(
        site=site, email=SUPERUSER_EMAIL, is_superuser=True
    ).first()
    if superuser is None:
        raise click.ClickException(
            f"Superuser {SUPERUSER_EMAIL} not found on {site.name}; "
            "run create_demo_data first."
        )

    org = _ensure_organisation(site, ORG_NAME, ORG_SLUG)

    def grant(user: User, target: Organisation | Cohort, role: str) -> None:
        assign_object_role(user, target, role, assigned_by=superuser)

    grant(superuser, org, "organisation_admin")
    _set_staff_member_state(superuser, org, is_active=True)

    multi = _ensure_user(site, "multi@qa.test", "Multi", "Cohort")
    for name in MULTI_COHORTS:
        grant(multi, _ensure_cohort(site, org, name), "cohort_admin")
    grant(multi, org, "organisation_staff_viewer")
    _set_staff_member_state(multi, org, is_active=True)

    four = _ensure_user(site, "four@qa.test", "Four", "Cohorts")
    for name in FOUR_COHORTS:
        grant(four, _ensure_cohort(site, org, name), "cohort_admin")
    _set_staff_member_state(four, org, is_active=True)

    whole = _ensure_user(site, "whole@qa.test", "Whole", "Org")
    grant(whole, org, "organisation_staff_viewer")
    _set_staff_member_state(whole, org, is_active=True)

    long_name = _ensure_user(
        site,
        "bartholomew.featherstonehaugh@qa.test",
        "Bartholomew",
        "Montgomery-Featherstonehaugh",
    )
    grant(long_name, org, "organisation_staff_roles_viewer")
    _set_staff_member_state(long_name, org, is_active=True)

    inactive = _ensure_user(site, "inactive@qa.test", "Inactive", "Member")
    grant(inactive, org, "organisation_staff_viewer")
    _set_staff_member_state(inactive, org, is_active=False)

    click.secho("--- Staff table render QA data ---", fg="cyan", bold=True)
    click.echo(f"SITE {site.name} pk={site.pk} domain={site.domain}")
    click.echo(f"ORG {org.name!r} slug={org.slug} pk={org.pk}")
    for cohort in Cohort._base_manager.filter(organisation=org).order_by("name"):
        click.echo(f"COHORT {cohort.name!r} pk={cohort.pk} active={cohort.is_active}")
    for member in (
        StaffMember._base_manager.filter(organisation=org)
        .select_related("user")
        .order_by("user__email")
    ):
        click.echo(
            f"STAFF {member.user.email} user_pk={member.user.pk} "
            f"active={member.is_active}"
        )


@click.command()
@seed_site_name_option()
def command(site_name: str) -> None:
    """Seed QA Staff Org and its staff personas for staff-table render QA."""
    try:
        site = Site.objects.get(name=site_name)
    except Site.DoesNotExist as e:
        raise click.ClickException(str(e)) from e
    _pin_current_site(site)
    with _site_context(site):
        _seed(site)
