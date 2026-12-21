"""The role screen's state, the changes it asks for and the save that applies them.

The role screen posts what the viewer left ticked and chosen. Review changes
works the difference out once, over only the roles the viewer may change, and
the save applies that reviewed difference on top of whatever is held when it
runs, never a difference worked out again from the screen.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

from django.db import transaction
from django.http import QueryDict

from freedom_ls.educator_interface.staff import _cohort_label
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_management.queries import (
    COHORT_ROLES,
    ORGANISATION_ROLES,
    shown_cohort_role,
    staff_assignments,
)
from freedom_ls.learner_management.role_assignment import assign_role, deactivate_role
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.loader import get_role_config

if TYPE_CHECKING:
    from freedom_ls.accounts.models import User

__all__ = [
    "REMOVED",
    "Changeable",
    "HeldRoles",
    "OutsideChangeableError",
    "Planned",
    "ReviewedChanges",
    "RoleScreen",
    "apply_reviewed_changes",
    "held_now",
    "planned_changes",
    "review_lines",
    "reviewed_changes",
    "reviewed_changes_from_post",
    "role_screen_from_post",
]

#: The posted end state of a cohort row the viewer set to no role.
REMOVED = "removed"
_REVIEWED_ORGANISATION = "reviewed_org_"
_REVIEWED_COHORT = "reviewed_cohort_"

type Planned = list[tuple[str, Organisation | Cohort]]


@dataclass(frozen=True)
class RoleScreen:
    """What the role screen holds: the organisation roles ticked and one role
    choice per cohort row, read only over the roles the viewer may change. A
    row set to "No role" holds None."""

    organisation_roles: frozenset[str]
    cohort_rows: Mapping[Cohort, str | None]

    def as_inputs(self) -> list[tuple[str, str]]:
        """The screen as the hidden inputs Back posts to rebuild it."""
        inputs = [("org_role", role) for role in sorted(self.organisation_roles)]
        for cohort, role in self.cohort_rows.items():
            inputs.append(("cohort", str(cohort.pk)))
            inputs.append((f"cohort_role_{cohort.pk}", role or ""))
        return inputs


@dataclass(frozen=True)
class ReviewedChanges:
    """Each changed organisation role's new state and each changed cohort row's
    end state. A cohort row's end state is a role, or None for no role."""

    organisation_roles: Mapping[str, bool]
    cohort_rows: Mapping[Cohort, str | None]

    def is_empty(self) -> bool:
        return not self.organisation_roles and not self.cohort_rows

    def as_inputs(self) -> list[tuple[str, str]]:
        """The changes as the hidden inputs the save reads back."""
        inputs = [
            (f"{_REVIEWED_ORGANISATION}{role}", "1" if after else "0")
            for role, after in self.organisation_roles.items()
        ]
        inputs += [
            (f"{_REVIEWED_COHORT}{cohort.pk}", REMOVED if after is None else after)
            for cohort, after in self.cohort_rows.items()
        ]
        return inputs


@dataclass(frozen=True)
class Changeable:
    """The roles the viewer may change on this person: organisation roles they
    may give and see, and the cohorts where they may give every cohort role."""

    organisation_roles: frozenset[str]
    cohorts: frozenset[Cohort]


@dataclass(frozen=True)
class HeldRoles:
    """The staff roles a person holds in an organisation right now."""

    organisation: frozenset[str]
    cohorts: Mapping[Cohort, frozenset[str]]


class OutsideChangeableError(Exception):
    """A posted change names a role or cohort the viewer may not change."""


def held_now(user: User, organisation: Organisation) -> HeldRoles:
    """The organisation roles and the cohort roles per cohort `user` holds,
    read fresh from the database. An account not created yet holds nothing."""
    if user._state.adding:
        return HeldRoles(organisation=frozenset(), cohorts={})
    organisation_roles: set[str] = set()
    cohort_roles: dict[Cohort, set[str]] = {}
    for assignment in (
        staff_assignments(organisation).filter(user=user).prefetch_related("target")
    ):
        if assignment.role in ORGANISATION_ROLES:
            organisation_roles.add(assignment.role)
        elif isinstance(assignment.target, Cohort):
            cohort_roles.setdefault(assignment.target, set()).add(assignment.role)
    return HeldRoles(
        organisation=frozenset(organisation_roles),
        cohorts={cohort: frozenset(roles) for cohort, roles in cohort_roles.items()},
    )


def _changeable_cohorts(pks: list[str], changeable: Changeable) -> dict[str, Cohort]:
    """The changeable cohorts the posted primary keys name. A key that is not
    a changeable cohort of this organisation, malformed or not, is outside."""
    by_pk = {str(cohort.pk): cohort for cohort in changeable.cohorts}
    named: dict[str, Cohort] = {}
    for pk in pks:
        try:
            key = str(UUID(pk))
        except ValueError:
            raise OutsideChangeableError from None
        if key not in by_pk:
            raise OutsideChangeableError
        named[key] = by_pk[key]
    return named


def _checked_cohort_role(role: str | None) -> str:
    if role is None or role not in COHORT_ROLES:
        raise OutsideChangeableError
    return role


def role_screen_from_post(post: QueryDict, changeable: Changeable) -> RoleScreen:
    """Reads the role screen's fields: `org_role` (a repeated checkbox value),
    `cohort` (a repeated cohort key) and `cohort_role_<key>` (that row's role,
    empty for no role).
    Anything outside `changeable` raises OutsideChangeableError, so a forged field
    can never reach a role the viewer may not change. A cohort of another
    organisation is outside too, because `changeable` holds only this
    organisation's cohorts."""
    ticked = frozenset(post.getlist("org_role"))
    if not ticked <= changeable.organisation_roles:
        raise OutsideChangeableError
    cohorts = _changeable_cohorts(post.getlist("cohort"), changeable)
    return RoleScreen(
        organisation_roles=ticked,
        cohort_rows={
            cohort: None if role == "" else _checked_cohort_role(role)
            for key, cohort in cohorts.items()
            for role in [post.get(f"cohort_role_{key}")]
        },
    )


def reviewed_changes_from_post(
    post: QueryDict, changeable: Changeable
) -> ReviewedChanges:
    """Reads back the hidden inputs `ReviewedChanges.as_inputs` wrote, through
    the same check as the role screen's own fields."""
    organisation_roles: dict[str, bool] = {}
    cohort_rows: dict[Cohort, str | None] = {}
    cohorts = _changeable_cohorts(
        [
            name.removeprefix(_REVIEWED_COHORT)
            for name in post
            if name.startswith(_REVIEWED_COHORT)
        ],
        changeable,
    )
    for name in post:
        value = post.get(name, "")
        if name.startswith(_REVIEWED_ORGANISATION):
            role = name.removeprefix(_REVIEWED_ORGANISATION)
            if role not in changeable.organisation_roles or value not in {"0", "1"}:
                raise OutsideChangeableError
            organisation_roles[role] = value == "1"
        elif name.startswith(_REVIEWED_COHORT):
            cohort = cohorts[str(UUID(name.removeprefix(_REVIEWED_COHORT)))]
            cohort_rows[cohort] = (
                None if value == REMOVED else _checked_cohort_role(value)
            )
    return ReviewedChanges(organisation_roles, cohort_rows)


def reviewed_changes(
    screen: RoleScreen, held: HeldRoles, changeable: Changeable
) -> ReviewedChanges:
    """The changes the screen asks for, over `changeable` only. A cohort row
    counts as changed when its role differs from the one shown for what is held
    now. A changeable cohort missing from the screen counts as no role."""
    changed = changeable.organisation_roles & (
        screen.organisation_roles ^ held.organisation
    )
    organisation_roles = {role: role in screen.organisation_roles for role in changed}
    cohort_rows: dict[Cohort, str | None] = {}
    for cohort in changeable.cohorts:
        chosen = screen.cohort_rows.get(cohort)
        if chosen != shown_cohort_role(held.cohorts.get(cohort, frozenset())):
            cohort_rows[cohort] = chosen
    return ReviewedChanges(organisation_roles, cohort_rows)


def planned_changes(
    changes: ReviewedChanges, held: HeldRoles, organisation: Organisation
) -> tuple[Planned, Planned]:
    """The assignments and deactivations that bring the person from `held` to
    the reviewed end state. An assignment already in place is left out,
    because assign_object_role writes role.assigned again when the grantor
    differs from the earlier one."""
    assigns: Planned = []
    deactivates: Planned = []
    for role, after in changes.organisation_roles.items():
        if after and role not in held.organisation:
            assigns.append((role, organisation))
        elif not after and role in held.organisation:
            deactivates.append((role, organisation))
    for cohort, after_role in changes.cohort_rows.items():
        held_here = held.cohorts.get(cohort, frozenset())
        if after_role is not None and after_role not in held_here:
            assigns.append((after_role, cohort))
        deactivates += [
            (role, cohort)
            for role in COHORT_ROLES
            if role in held_here and role != after_role
        ]
    return assigns, deactivates


def _line_order(item: tuple[str, Organisation | Cohort]) -> tuple[int, str, int]:
    """Organisation roles first in their own order, then cohort roles by
    cohort name."""
    role, target = item
    if isinstance(target, Cohort):
        return (1, target.name, COHORT_ROLES.index(role))
    return (0, "", ORGANISATION_ROLES.index(role))


def review_lines(
    changes: ReviewedChanges, held: HeldRoles, organisation: Organisation
) -> tuple[list[str], list[str]]:
    """The "Will be added" and "Will be deactivated" lines: the planned changes
    against the roles held now, an organisation role by its name and a cohort
    role as "<cohort name>, <role name>"."""
    config = get_role_config(organisation.site.name)

    def line(item: tuple[str, Organisation | Cohort]) -> str:
        role, target = item
        if isinstance(target, Cohort):
            return f"{_cohort_label(target)}, {config[role].display_name}"
        return config[role].display_name

    assigns, deactivates = planned_changes(changes, held, organisation)
    return (
        [line(item) for item in sorted(assigns, key=_line_order)],
        [line(item) for item in sorted(deactivates, key=_line_order)],
    )


def _own_grant_last(
    grantor: User, user: User
) -> Callable[[tuple[str, Organisation | Cohort]], int]:
    """Sort key that puts the grantor's own granting roles last when they change
    their own roles: their cohort_admin, then their organisation_admin.
    sorted() is stable, so every other deactivation keeps its order."""
    if grantor != user:
        return lambda item: 0
    order = {"cohort_admin": 1, "organisation_admin": 2}
    return lambda item: order.get(item[0], 0)


def apply_reviewed_changes(
    grantor: User,
    user: User,
    organisation: Organisation,
    changes: ReviewedChanges,
    reason: str,
) -> None:
    """Applies the reviewed changes on top of the roles held now, in one atomic
    block. Assignments run before deactivations, and the grantor's own granting
    roles go last, because can() reloads grants on every call and each earlier
    change is checked against them. Each call checks the change, writes its own
    audit entry and applies the last-organisation-admin lock; a refusal from
    any of them rolls everything back."""
    with transaction.atomic():
        assigns, deactivates = planned_changes(
            changes, held_now(user, organisation), organisation
        )
        for role, target in assigns:
            assign_role(grantor, user, role, target)
        for role, target in sorted(deactivates, key=_own_grant_last(grantor, user)):
            deactivate_role(grantor, user, role, target, reason=reason)
