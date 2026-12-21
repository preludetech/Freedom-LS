"""Tests for the role screen's changes: working them out, listing them and saving them."""

from __future__ import annotations

from typing import cast

import pytest

from django.http import QueryDict

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.educator_interface.role_changes import (
    Changeable,
    HeldRoles,
    OutsideChangeableError,
    ReviewedChanges,
    RoleScreen,
    apply_reviewed_changes,
    held_now,
    planned_changes,
    review_lines,
    reviewed_changes,
    reviewed_changes_from_post,
    role_screen_from_post,
)
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_management.queries import ORGANISATION_ROLES
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.exceptions import (
    RefusalReason,
    RoleChangeRefused,
)
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment

ADMIN = "cohort_admin"
VIEWER = "cohort_viewer"


def _cohort(organisation: Organisation, name: str = "Cohort A") -> Cohort:
    return cast(Cohort, CohortFactory(organisation=organisation, name=name))


def _staff_holding(
    target: Organisation | Cohort, role: str, user: User | None = None
) -> User:
    user = user or cast(User, UserFactory(staff=True))
    assign_role(UserFactory(superuser=True), user, role, target)
    return user


def _everything_changeable(*cohorts: Cohort) -> Changeable:
    return Changeable(frozenset(ORGANISATION_ROLES), frozenset(cohorts))


def _held(user: User) -> set[tuple[str, str]]:
    return {
        (a.role, a.object_id)
        for a in ObjectRoleAssignment.objects.filter(user=user, is_active=True)
    }


def _entries(action: str, after: set[int]) -> list[AuditLogEntry]:
    return list(
        AuditLogEntry.unscoped.filter(action=action)
        .exclude(pk__in=after)
        .order_by("created_at", "pk")
    )


def _audit_pks() -> set[int]:
    return set(AuditLogEntry.unscoped.values_list("pk", flat=True))


def _post(**fields: str | list[str]) -> QueryDict:
    post = QueryDict(mutable=True)
    for name, value in fields.items():
        post.setlist(name, value if isinstance(value, list) else [value])
    return post


@pytest.fixture
def grantor(organisation: Organisation) -> User:
    return _staff_holding(organisation, "organisation_admin")


@pytest.fixture
def cohort(organisation: Organisation) -> Cohort:
    return _cohort(organisation)


@pytest.mark.parametrize(
    ("held", "after", "assigned", "deactivated"),
    [
        (set(), VIEWER, [VIEWER], []),
        (set(), ADMIN, [ADMIN], []),
        ({VIEWER}, ADMIN, [ADMIN], [VIEWER]),
        ({ADMIN}, VIEWER, [VIEWER], [ADMIN]),
        ({VIEWER}, None, [], [VIEWER]),
        ({ADMIN}, None, [], [ADMIN]),
        ({ADMIN, VIEWER}, ADMIN, [], []),
        ({ADMIN, VIEWER}, VIEWER, [], [ADMIN]),
        ({ADMIN, VIEWER}, None, [], [ADMIN, VIEWER]),
    ],
)
@pytest.mark.django_db
def test_a_cohort_row_changes_the_roles_the_changes_table_gives(
    organisation, cohort, held, after, assigned, deactivated
):
    held_roles = HeldRoles(frozenset(), {cohort: frozenset(held)} if held else {})
    screen = RoleScreen(frozenset(), {cohort: after} if after else {})

    changes = reviewed_changes(screen, held_roles, _everything_changeable(cohort))
    assigns, deactivates = planned_changes(changes, held_roles, organisation)

    assert ([role for role, _ in assigns], [role for role, _ in deactivates]) == (
        assigned,
        deactivated,
    )


@pytest.mark.django_db
def test_a_ticked_organisation_role_that_is_not_held_is_added(organisation):
    held = HeldRoles(frozenset(), {})
    screen = RoleScreen(frozenset({"mark_moderator"}), {})

    changes = reviewed_changes(screen, held, _everything_changeable())

    assert dict(changes.organisation_roles) == {"mark_moderator": True}


@pytest.mark.django_db
def test_an_unticked_organisation_role_that_is_held_is_deactivated(organisation):
    held = HeldRoles(frozenset({"mark_moderator"}), {})
    screen = RoleScreen(frozenset(), {})

    changes = reviewed_changes(screen, held, _everything_changeable())

    assert dict(changes.organisation_roles) == {"mark_moderator": False}


@pytest.mark.django_db
def test_an_organisation_role_outside_the_changeable_roles_is_never_changed(
    organisation,
):
    held = HeldRoles(frozenset({"mark_moderator"}), {})
    screen = RoleScreen(frozenset(), {})
    changeable = Changeable(frozenset({"question_bank_viewer"}), frozenset())

    changes = reviewed_changes(screen, held, changeable)

    assert changes.is_empty()


@pytest.mark.django_db
def test_a_cohort_outside_the_changeable_cohorts_is_never_changed(organisation, cohort):
    held = HeldRoles(frozenset(), {cohort: frozenset({VIEWER})})
    screen = RoleScreen(frozenset(), {})

    changes = reviewed_changes(screen, held, _everything_changeable())

    assert changes.is_empty()


@pytest.mark.django_db
def test_a_posted_organisation_role_outside_the_changeable_roles_is_refused(
    organisation,
):
    changeable = Changeable(frozenset({"question_bank_viewer"}), frozenset())

    with pytest.raises(OutsideChangeableError):
        role_screen_from_post(_post(org_role="organisation_admin"), changeable)


@pytest.mark.django_db
def test_a_posted_cohort_of_another_organisation_is_refused(organisation, cohort):
    elsewhere = _cohort(cast(Organisation, OrganisationFactory()), "Cohort Z")

    with pytest.raises(OutsideChangeableError):
        role_screen_from_post(
            _post(cohort=str(elsewhere.pk)), _everything_changeable(cohort)
        )


@pytest.mark.django_db
def test_a_posted_cohort_key_that_is_not_a_key_is_refused(organisation, cohort):
    with pytest.raises(OutsideChangeableError):
        role_screen_from_post(_post(cohort="nonsense"), _everything_changeable(cohort))


@pytest.mark.django_db
def test_a_posted_cohort_role_that_is_not_a_cohort_role_is_refused(
    organisation, cohort
):
    post = _post(
        cohort=str(cohort.pk), **{f"cohort_role_{cohort.pk}": "organisation_admin"}
    )

    with pytest.raises(OutsideChangeableError):
        role_screen_from_post(post, _everything_changeable(cohort))


@pytest.mark.django_db
def test_a_posted_cohort_without_its_role_field_is_refused(organisation, cohort):
    with pytest.raises(OutsideChangeableError):
        role_screen_from_post(
            _post(cohort=str(cohort.pk)), _everything_changeable(cohort)
        )


@pytest.mark.parametrize(
    ("held", "after"),
    [
        (set(), {}),
        ({VIEWER}, {"changed": None}),
        ({ADMIN, VIEWER}, {"changed": None}),
    ],
)
@pytest.mark.django_db
def test_a_cohort_row_set_to_no_role_takes_away_what_is_held_there(
    organisation, cohort, held, after
):
    changeable = _everything_changeable(cohort)
    post = _post(cohort=str(cohort.pk), **{f"cohort_role_{cohort.pk}": ""})

    changes = reviewed_changes(
        role_screen_from_post(post, changeable),
        HeldRoles(frozenset(), {cohort: frozenset(held)} if held else {}),
        changeable,
    )

    assert list(changes.cohort_rows.values()) == list(after.values())


@pytest.mark.django_db
def test_a_cohort_row_set_to_no_role_survives_the_hidden_inputs(organisation, cohort):
    screen = RoleScreen(frozenset(), {cohort: None})

    read_back = role_screen_from_post(
        _post(**dict(screen.as_inputs())), _everything_changeable(cohort)
    )

    assert read_back == screen


@pytest.mark.django_db
def test_the_reviewed_changes_survive_the_hidden_inputs(organisation, cohort):
    other = _cohort(organisation, "Cohort B")
    changes = ReviewedChanges(
        {"mark_moderator": True, "question_bank_viewer": False},
        {cohort: ADMIN, other: None},
    )
    post = _post(**dict(changes.as_inputs()))

    read_back = reviewed_changes_from_post(post, _everything_changeable(cohort, other))

    assert read_back == changes


@pytest.mark.django_db
def test_a_reviewed_organisation_role_outside_the_changeable_roles_is_refused(
    organisation,
):
    post = _post(reviewed_org_organisation_admin="1")

    with pytest.raises(OutsideChangeableError):
        reviewed_changes_from_post(
            post, Changeable(frozenset({"mark_moderator"}), frozenset())
        )


@pytest.mark.django_db
def test_the_review_lists_added_and_deactivated_roles_by_name(organisation, cohort):
    other = _cohort(organisation, "Cohort B")
    held = HeldRoles(frozenset({"question_bank_viewer"}), {other: frozenset({VIEWER})})
    changes = ReviewedChanges(
        {"mark_moderator": True, "question_bank_viewer": False},
        {cohort: ADMIN, other: None},
    )

    added, deactivated = review_lines(changes, held, organisation)

    assert (added, deactivated) == (
        ["Mark moderator", "Cohort A, Cohort admin"],
        ["Question bank viewer", "Cohort B, Cohort viewer"],
    )


@pytest.mark.django_db
def test_held_now_reads_organisation_and_cohort_roles(organisation, cohort):
    person = _staff_holding(organisation, "mark_moderator")
    _staff_holding(cohort, ADMIN, person)
    _staff_holding(cohort, VIEWER, person)

    held = held_now(person, organisation)

    assert (held.organisation, held.cohorts) == (
        frozenset({"mark_moderator"}),
        {cohort: frozenset({ADMIN, VIEWER})},
    )


@pytest.mark.django_db
def test_a_save_gives_two_organisation_roles_and_three_cohort_roles_five_entries(
    organisation, grantor
):
    person = _staff_holding(organisation, "question_bank_viewer")
    cohorts = [_cohort(organisation, f"Cohort {n}") for n in "ABC"]
    before = _audit_pks()
    changes = ReviewedChanges(
        {"mark_moderator": True, "organisation_staff_viewer": True},
        {cohorts[0]: VIEWER, cohorts[1]: ADMIN, cohorts[2]: VIEWER},
    )

    apply_reviewed_changes(grantor, person, organisation, changes, "")

    assert len(_entries("role.assigned", before)) == 5


@pytest.mark.django_db
def test_a_save_unticks_an_organisation_role_and_removes_a_cohort_role(
    organisation, grantor, cohort
):
    person = _staff_holding(organisation, "mark_moderator")
    _staff_holding(cohort, VIEWER, person)
    changes = ReviewedChanges({"mark_moderator": False}, {cohort: None})

    apply_reviewed_changes(grantor, person, organisation, changes, "")

    assert _held(person) == set()


@pytest.mark.django_db
def test_every_deactivation_carries_the_reason(organisation, grantor, cohort):
    person = _staff_holding(organisation, "mark_moderator")
    _staff_holding(cohort, VIEWER, person)
    before = _audit_pks()
    changes = ReviewedChanges({"mark_moderator": False}, {cohort: None})

    apply_reviewed_changes(grantor, person, organisation, changes, "left the team")

    assert [e.reason for e in _entries("role.deactivated", before)] == [
        "left the team",
        "left the team",
    ]


@pytest.mark.django_db
def test_a_save_refused_part_way_leaves_every_role_as_it_was(organisation, cohort):
    sole_admin = _staff_holding(organisation, "organisation_admin")
    changes = ReviewedChanges({"organisation_admin": False}, {cohort: VIEWER})

    with pytest.raises(RoleChangeRefused) as refused:
        apply_reviewed_changes(sole_admin, sole_admin, organisation, changes, "")

    assert (refused.value.reason, _held(sole_admin)) == (
        RefusalReason.LAST_ORGANISATION_ADMIN,
        {("organisation_admin", str(organisation.pk))},
    )


@pytest.mark.django_db
def test_a_change_another_admin_already_made_writes_no_audit_entry(
    organisation, grantor, cohort
):
    person = _staff_holding(cohort, VIEWER)
    before = _audit_pks()
    changes = ReviewedChanges({}, {cohort: VIEWER})

    apply_reviewed_changes(grantor, person, organisation, changes, "")

    assert _entries("role.assigned", before) == []


@pytest.mark.django_db
def test_a_role_the_review_did_not_list_stays_as_another_admin_left_it(
    organisation, grantor, cohort
):
    untouched = _cohort(organisation, "Cohort B")
    person = _staff_holding(untouched, ADMIN)
    changes = ReviewedChanges({}, {cohort: VIEWER})

    apply_reviewed_changes(grantor, person, organisation, changes, "")

    assert _held(person) == {
        (ADMIN, str(untouched.pk)),
        (VIEWER, str(cohort.pk)),
    }


@pytest.mark.django_db
def test_a_changed_cohort_row_ends_with_only_its_reviewed_role(
    organisation, grantor, cohort
):
    person = _staff_holding(cohort, ADMIN)
    changes = ReviewedChanges({}, {cohort: VIEWER})

    apply_reviewed_changes(grantor, person, organisation, changes, "")

    assert _held(person) == {(VIEWER, str(cohort.pk))}


@pytest.mark.django_db
def test_an_organisation_admin_unticks_their_own_role_and_removes_a_cohort_row(
    organisation, cohort
):
    admin = _staff_holding(organisation, "organisation_admin")
    _staff_holding(organisation, "organisation_admin")
    _staff_holding(cohort, VIEWER, admin)
    changes = ReviewedChanges({"organisation_admin": False}, {cohort: None})

    apply_reviewed_changes(admin, admin, organisation, changes, "")

    assert _held(admin) == set()


@pytest.mark.django_db
def test_a_cohort_admin_who_changes_their_own_role_keeps_the_rights_to_do_it(
    organisation, cohort
):
    cohort_admin = _staff_holding(cohort, ADMIN)
    changes = ReviewedChanges({}, {cohort: VIEWER})

    apply_reviewed_changes(cohort_admin, cohort_admin, organisation, changes, "")

    assert _held(cohort_admin) == {(VIEWER, str(cohort.pk))}


@pytest.mark.django_db
def test_a_cohort_admin_changes_another_persons_role_on_their_cohort(
    organisation, cohort
):
    cohort_admin = _staff_holding(cohort, ADMIN)
    person = _staff_holding(cohort, VIEWER)
    changes = ReviewedChanges({}, {cohort: ADMIN})

    apply_reviewed_changes(cohort_admin, person, organisation, changes, "")

    assert _held(person) == {(ADMIN, str(cohort.pk))}
