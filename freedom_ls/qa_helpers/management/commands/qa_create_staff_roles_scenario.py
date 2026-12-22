"""Seed the browser-QA scenario for editing staff roles cohort by cohort.

Builds, idempotently, in Your Brand (slug ``your-brand``) on one site (default:
FORCE_SITE_NAME, else DemoDev):

Cohorts (the frontend QA plan's letters in brackets; names sort in letter order):

- "Agri Logistics Cohort" (A), "Bonded Warehouse Cohort" (B),
  "Cold Chain Handling Cohort" (spare, nobody holds a role),
  "Dispatch Planning Cohort" (D), "Equipment Maintenance Cohort" (E, nobody
  holds a role), "Fleet Compliance Cohort" (F) and
  "Zambezi Depot Onboarding Cohort" (Pat's fifth, sorts last): active.
- "Harbour Intake 2024 Cohort": inactive.

Staff, each with an active StaffMember row in Your Brand:

- ``demodev@email.com`` (the site superuser): Organisation admin, and the
  only active Organisation admin; anyone else's active grant is deactivated.
- ``samira.okafor@yourbrand.test`` (Sam): Question bank viewer and Mark
  moderator; Cohort viewer on A; Cohort admin and Cohort viewer on B; Cohort
  viewer on D.
- ``christo.marais@yourbrand.test`` (Chris): Organisation staff and roles
  viewer; Cohort admin on A, B and F.
- ``patience.moyo@yourbrand.test`` (Pat): Cohort viewer on A, B, D, F and
  Zambezi Depot Onboarding Cohort.
- ``joanna.kriel@yourbrand.test`` (Jo): no roles.
- ``olivia.bennett@yourbrand.test`` (Olive): Organisation staff viewer only.
- ``caroline.venter@yourbrand.test`` (Cara): Cohort admin on B and
  Organisation staff viewer.
- ``sinazo.mbeki@yourbrand.test`` (second admin): Organisation admin,
  deactivated, ready to be reactivated.

Passwords equal the email address, with a verified primary EmailAddress.
Grants come from the raw role utilities, granted by the superuser. A re-run
restores the grid: it deactivates any staff role these people hold in Your
Brand beyond the grid, reactivates their StaffMember rows and makes no new rows
when nothing changed.

Usage:
    uv run python manage.py qa_create_staff_roles_scenario
    uv run python manage.py qa_create_staff_roles_scenario --site-name DemoDev
"""

from __future__ import annotations

from dataclasses import dataclass

import djclick as click

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.db.models import Q

from freedom_ls.accounts.models import User
from freedom_ls.learner_management.models import Cohort, StaffMember
from freedom_ls.learner_management.queries import STAFF_ROLES
from freedom_ls.learner_management.utils import ensure_staff_member
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_cohort_administration_scenario import (
    _ensure_cohort,
)
from freedom_ls.qa_helpers.management.commands.qa_create_learner_administration_scenario import (
    _ensure_user,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment
from freedom_ls.role_based_permissions.utils import (
    assign_object_role,
    deactivate_object_role,
)

SUPERUSER_EMAIL = "demodev@email.com"

COHORT_A = "Agri Logistics Cohort"
COHORT_B = "Bonded Warehouse Cohort"
COHORT_SPARE = "Cold Chain Handling Cohort"
COHORT_D = "Dispatch Planning Cohort"
COHORT_E = "Equipment Maintenance Cohort"
COHORT_F = "Fleet Compliance Cohort"
COHORT_LAST = "Zambezi Depot Onboarding Cohort"
COHORT_INACTIVE = "Harbour Intake 2024 Cohort"
ACTIVE_COHORTS = (
    COHORT_A,
    COHORT_B,
    COHORT_SPARE,
    COHORT_D,
    COHORT_E,
    COHORT_F,
    COHORT_LAST,
)


@dataclass(frozen=True)
class StaffSpec:
    """One person and the active staff roles they hold in Your Brand."""

    label: str
    email: str
    first_name: str
    last_name: str
    organisation_roles: tuple[str, ...] = ()
    cohort_roles: tuple[tuple[str, str], ...] = ()


SAM = StaffSpec(
    "Sam",
    "samira.okafor@yourbrand.test",
    "Samira",
    "Okafor",
    ("question_bank_viewer", "mark_moderator"),
    (
        (COHORT_A, "cohort_viewer"),
        (COHORT_B, "cohort_admin"),
        (COHORT_B, "cohort_viewer"),
        (COHORT_D, "cohort_viewer"),
    ),
)
CHRIS = StaffSpec(
    "Chris",
    "christo.marais@yourbrand.test",
    "Christo",
    "Marais",
    ("organisation_staff_roles_viewer",),
    tuple((name, "cohort_admin") for name in (COHORT_A, COHORT_B, COHORT_F)),
)
PAT = StaffSpec(
    "Pat",
    "patience.moyo@yourbrand.test",
    "Patience",
    "Moyo",
    (),
    tuple(
        (name, "cohort_viewer")
        for name in (COHORT_A, COHORT_B, COHORT_D, COHORT_F, COHORT_LAST)
    ),
)
JO = StaffSpec("Jo", "joanna.kriel@yourbrand.test", "Joanna", "Kriel")
OLIVE = StaffSpec(
    "Olive",
    "olivia.bennett@yourbrand.test",
    "Olivia",
    "Bennett",
    ("organisation_staff_viewer",),
)
CARA = StaffSpec(
    "Cara",
    "caroline.venter@yourbrand.test",
    "Caroline",
    "Venter",
    ("organisation_staff_viewer",),
    ((COHORT_B, "cohort_admin"),),
)
SECOND_ADMIN = StaffSpec(
    "Second admin (Organisation admin deactivated)",
    "sinazo.mbeki@yourbrand.test",
    "Sinazo",
    "Mbeki",
)
STAFF: tuple[StaffSpec, ...] = (SAM, CHRIS, PAT, JO, OLIVE, CARA, SECOND_ADMIN)


def _require_superuser(site: Site) -> User:
    """The site's superuser, who grants every role the seed gives."""
    superuser: User | None = User._base_manager.filter(
        site=site, email=SUPERUSER_EMAIL, is_superuser=True
    ).first()
    if superuser is None:
        raise click.ClickException(
            f"Superuser {SUPERUSER_EMAIL} not found on {site.name}; "
            "run create_demo_data first."
        )
    return superuser


def _staff_grants(organisation: Organisation) -> Q:
    """Active staff-role assignments on the organisation or any of its cohorts."""
    org_ct = ContentType.objects.get_for_model(Organisation)
    cohort_ct = ContentType.objects.get_for_model(Cohort)
    cohort_ids = [
        str(pk)
        for pk in Cohort._base_manager.filter(organisation=organisation).values_list(
            "pk", flat=True
        )
    ]
    return Q(is_active=True, role__in=STAFF_ROLES) & (
        Q(content_type=org_ct, object_id=str(organisation.pk))
        | Q(content_type=cohort_ct, object_id__in=cohort_ids)
    )


def _target_of(
    grant: ObjectRoleAssignment, organisation: Organisation
) -> Organisation | Cohort:
    if grant.object_id == str(organisation.pk):
        return organisation
    return Cohort._base_manager.get(pk=grant.object_id)


def _remove_extra_grants(
    user: User,
    wanted: set[tuple[str, str]],
    organisation: Organisation,
    superuser: User,
) -> None:
    """Deactivate the user's staff roles here that the grid does not give them.

    ``wanted`` holds (object_id, role) pairs.
    """
    grants = ObjectRoleAssignment._base_manager.filter(
        _staff_grants(organisation), user=user
    )
    for grant in grants:
        if (grant.object_id, grant.role) in wanted:
            continue
        target = _target_of(grant, organisation)
        click.secho(
            f"Deactivating {grant.role} on {target} (pk={grant.pk}) for {user.email}",
            fg="yellow",
        )
        deactivate_object_role(user, target, grant.role, deactivated_by=superuser)


def _ensure_roles(
    user: User,
    spec: StaffSpec,
    organisation: Organisation,
    cohorts: dict[str, Cohort],
    superuser: User,
) -> None:
    """Give ``user`` an active StaffMember row and exactly the spec's staff roles."""
    ensure_staff_member(user, organisation)
    StaffMember._base_manager.filter(
        user=user, organisation=organisation, is_active=False
    ).update(is_active=True)
    wanted: set[tuple[str, str]] = set()
    for role in spec.organisation_roles:
        assign_object_role(user, organisation, role, assigned_by=superuser)
        wanted.add((str(organisation.pk), role))
    for cohort_name, role in spec.cohort_roles:
        cohort = cohorts[cohort_name]
        assign_object_role(user, cohort, role, assigned_by=superuser)
        wanted.add((str(cohort.pk), role))
    _remove_extra_grants(user, wanted, organisation, superuser)


def _ensure_deactivated_admin(
    user: User, organisation: Organisation, superuser: User
) -> None:
    """An Organisation admin assignment that exists but is inactive."""
    org_ct = ContentType.objects.get_for_model(Organisation)
    exists = ObjectRoleAssignment._base_manager.filter(
        user=user,
        content_type=org_ct,
        object_id=str(organisation.pk),
        role="organisation_admin",
    ).exists()
    if not exists:
        assign_object_role(
            user, organisation, "organisation_admin", assigned_by=superuser
        )
    deactivate_object_role(
        user, organisation, "organisation_admin", deactivated_by=superuser
    )


def _remove_other_organisation_admins(
    organisation: Organisation, keep: User, superuser: User
) -> None:
    """Leave ``keep`` as the organisation's only active Organisation admin."""
    org_ct = ContentType.objects.get_for_model(Organisation)
    others = (
        ObjectRoleAssignment._base_manager.filter(
            content_type=org_ct,
            object_id=str(organisation.pk),
            role="organisation_admin",
            is_active=True,
        )
        .exclude(user=keep)
        .select_related("user")
    )
    for grant in others:
        click.secho(
            f"Deactivating organisation_admin (pk={grant.pk}) for "
            f"{grant.user.email} so {keep.email} is the only one",
            fg="yellow",
        )
        deactivate_object_role(
            grant.user, organisation, "organisation_admin", deactivated_by=superuser
        )


def _seed(site: Site) -> None:
    superuser = _require_superuser(site)
    organisation = ensure_your_brand_organisation(site)
    cohorts = {
        name: _ensure_cohort(site, organisation, name) for name in ACTIVE_COHORTS
    }
    cohorts[COHORT_INACTIVE] = _ensure_cohort(
        site, organisation, COHORT_INACTIVE, is_active=False
    )

    admin_spec = StaffSpec("QA admin", superuser.email, "", "", ("organisation_admin",))
    _ensure_roles(superuser, admin_spec, organisation, cohorts, superuser)

    users: dict[str, User] = {}
    for spec in STAFF:
        user = _ensure_user(site, spec.email, spec.first_name, spec.last_name)
        _ensure_roles(user, spec, organisation, cohorts, superuser)
        users[spec.email] = user
    _ensure_deactivated_admin(users[SECOND_ADMIN.email], organisation, superuser)
    _remove_other_organisation_admins(organisation, superuser, superuser)

    _report(site, organisation, cohorts, users)


def _report(
    site: Site,
    organisation: Organisation,
    cohorts: dict[str, Cohort],
    users: dict[str, User],
) -> None:
    click.secho("--- Staff roles QA data ---", fg="cyan", bold=True)
    click.echo(
        f"SITE {site.name} pk={site.pk}; ORG {organisation.name!r} "
        f"slug={organisation.slug} pk={organisation.pk}"
    )
    for name, cohort in sorted(cohorts.items()):
        click.echo(f"COHORT {name!r} pk={cohort.pk} active={cohort.is_active}")
    grants = ObjectRoleAssignment._base_manager.filter(
        _staff_grants(organisation)
    ).select_related("user")
    by_user: dict[str, list[str]] = {}
    for grant in grants:
        target = _target_of(grant, organisation)
        where = "organisation" if isinstance(target, Organisation) else target.name
        by_user.setdefault(grant.user.email, []).append(f"{grant.role}@{where}")
    for spec in STAFF:
        click.echo(
            f"USER {spec.label}: {spec.first_name} {spec.last_name} <{spec.email}> "
            f"password=<email> roles={sorted(by_user.get(spec.email, []))}"
        )
    for email, roles in sorted(by_user.items()):
        if email not in users:
            click.echo(f"OTHER {email} roles={sorted(roles)}")


@click.command()
@seed_site_name_option()
def command(site_name: str) -> None:
    """Seed Your Brand staff and cohorts for the staff roles QA."""
    try:
        site = Site.objects.get(name=site_name)
    except Site.DoesNotExist as e:
        raise click.ClickException(str(e)) from e
    _pin_current_site(site)
    with _site_context(site):
        _seed(site)
