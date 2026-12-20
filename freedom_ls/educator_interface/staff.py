"""What the Staff section shows about the roles a staff member holds."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, cast

from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_management.queries import (
    COHORT_ROLES,
    STAFF_ROLES,
    RoleTarget,
    role_target,
    shown_cohort_role,
    staff_assignments,
)
from freedom_ls.role_based_permissions.loader import get_role_config
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment

if TYPE_CHECKING:
    from django.contrib.sites.models import Site

    from freedom_ls.accounts.models import User
    from freedom_ls.organisations.models import Organisation

ORGANISATION_SCOPE = "Whole organisation"
_NAMED_COHORTS = 2


def _cohort_label(cohort: Cohort) -> str:
    return cohort.name if cohort.is_active else f"{cohort.name} (inactive)"


@dataclass(frozen=True)
class RoleEntry:
    """One role a staff member holds in the organisation: its scope, and the
    newest grant that set who added it."""

    role: str
    display_name: str
    cohorts: tuple[Cohort, ...]  # empty for a role on the organisation
    assigned_by: User | None
    assigned_at: datetime

    @property
    def target(self) -> RoleTarget:
        return role_target(self.role)

    @property
    def scope(self) -> str:
        if self.target == "organisation":
            return ORGANISATION_SCOPE
        if not self.more_cohorts:
            return self.named_cohorts
        return f"{self.named_cohorts} {self.more_cohorts}"

    @property
    def named_cohorts(self) -> str:
        """The first cohorts by name; `more_cohorts` counts the rest."""
        return ", ".join(_cohort_label(c) for c in self.cohorts[:_NAMED_COHORTS])

    @property
    def more_cohorts(self) -> str:
        """The count of cohorts `named_cohorts` leaves out, as "+N more";
        empty when it names them all."""
        extra = len(self.cohorts) - _NAMED_COHORTS
        return f"+{extra} more" if extra > 0 else ""

    @property
    def full_scope(self) -> str:
        """Every cohort name, for a tooltip beside the shortened scope."""
        if self.target == "organisation":
            return ORGANISATION_SCOPE
        return ", ".join(_cohort_label(c) for c in self.cohorts)


def staff_role_entries(user: User, site: Site) -> list[RoleEntry]:
    """Reads only the held_assignments prefetch and each assignment's
    prefetched target, so a page costs the same as one row. Entries follow
    STAFF_ROLES order; cohorts sort by name; the display names come from
    the site's role config."""
    # Set by the table's Prefetch(to_attr=...), so it is not a declared attribute.
    held = cast("list[ObjectRoleAssignment]", user.__dict__["held_assignments"])
    config = get_role_config(site.name)
    entries: list[RoleEntry] = []
    for role in STAFF_ROLES:
        assignments = [a for a in held if a.role == role]
        if not assignments:
            continue
        newest = max(assignments, key=lambda a: a.assigned_at)
        cohorts: tuple[Cohort, ...] = ()
        if role_target(role) == "cohort":
            targets = [a.target for a in assignments if isinstance(a.target, Cohort)]
            if len(targets) != len(assignments):
                raise ValueError(
                    f"{role} is held on a cohort that no longer exists "
                    f"(user {user.pk})."
                )
            cohorts = tuple(sorted(targets, key=lambda c: c.name))
        entries.append(
            RoleEntry(
                role=role,
                display_name=config[role].display_name,
                cohorts=cohorts,
                assigned_by=newest.assigned_by,
                assigned_at=newest.assigned_at,
            )
        )
    return entries


def _load_held_assignments(user: User, organisation: Organisation) -> None:
    """Sets the held_assignments prefetch that staff_role_entries and
    shown_cohort_roles read, loaded for just this user."""
    user.__dict__["held_assignments"] = list(
        staff_assignments(organisation)
        .filter(user=user)
        .select_related("assigned_by")
        .prefetch_related("target")
    )


def current_role_entries(user: User, organisation: Organisation) -> list[RoleEntry]:
    """The roles `user` holds in `organisation`, loaded for just this user."""
    _load_held_assignments(user, organisation)
    return staff_role_entries(user, organisation.site)


@dataclass(frozen=True)
class ShownCohortRole:
    """The one cohort role a staff member is shown as holding on one cohort."""

    cohort: Cohort
    role: str
    display_name: str
    assigned_by: User | None
    assigned_at: datetime

    @property
    def label(self) -> str:
        return f"{_cohort_label(self.cohort)}, {self.display_name}"


def shown_cohort_roles(user: User, site: Site) -> list[ShownCohortRole]:
    """Reads the held_assignments prefetch, like staff_role_entries. One entry
    per cohort, with the role shown_cohort_role picks and the who and when of
    that role's newest grant. Cohort admin entries come first, then Cohort
    viewer, each by cohort name."""
    held = cast("list[ObjectRoleAssignment]", user.__dict__["held_assignments"])
    config = get_role_config(site.name)
    by_cohort: dict[Cohort, list[ObjectRoleAssignment]] = {}
    for assignment in held:
        if assignment.role not in COHORT_ROLES:
            continue
        if not isinstance(assignment.target, Cohort):
            raise ValueError(
                f"{assignment.role} is held on a cohort that no longer exists "
                f"(user {user.pk})."
            )
        by_cohort.setdefault(assignment.target, []).append(assignment)
    shown: list[ShownCohortRole] = []
    for cohort, assignments in by_cohort.items():
        role = shown_cohort_role({a.role for a in assignments})
        if role is None:
            continue
        newest = max(
            (a for a in assignments if a.role == role), key=lambda a: a.assigned_at
        )
        shown.append(
            ShownCohortRole(
                cohort=cohort,
                role=role,
                display_name=config[role].display_name,
                assigned_by=newest.assigned_by,
                assigned_at=newest.assigned_at,
            )
        )
    return sorted(shown, key=lambda s: (COHORT_ROLES.index(s.role), s.cohort.name))


def current_shown_cohort_roles(
    user: User, organisation: Organisation
) -> list[ShownCohortRole]:
    """The cohort roles `user` is shown as holding in `organisation`, loaded for
    just this user."""
    _load_held_assignments(user, organisation)
    return shown_cohort_roles(user, organisation.site)
