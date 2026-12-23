"""Tests for base role configuration."""

import pytest

from freedom_ls.role_based_permissions.registry import PERMISSIONS
from freedom_ls.role_based_permissions.roles import BASE_ROLES
from freedom_ls.role_based_permissions.types import SCOPE_OBJECT, SCOPE_SITE


class TestBaseRoles:
    """Tests for the BASE_ROLES configuration."""

    def test_all_role_permissions_exist_in_registry(self) -> None:
        """Every permission used in any role exists in the PERMISSIONS registry."""
        all_perms = BASE_ROLES.all_permission_strings()
        missing = all_perms - set(PERMISSIONS.keys())
        assert missing == set(), f"Permissions not in registry: {missing}"

    def test_all_expected_roles_exist(self) -> None:
        """The expected role set is defined."""
        expected = {
            "site_admin",
            "cohort_admin",
            "cohort_viewer",
            "organisation_admin",
            "organisation_staff_viewer",
            "organisation_staff_roles_viewer",
            "question_bank_viewer",
            "mark_moderator",
            "content_maintainer",
            "system_admin",
            "learner",
            "observer",
        }
        assert set(BASE_ROLES.keys()) == expected

    def test_site_admin_display_name(self) -> None:
        """site_admin has correct display_name."""
        assert BASE_ROLES["site_admin"].display_name == "Site admin"

    def test_site_admin_can_change_users(self) -> None:
        assert "freedom_ls_accounts.change_user" in BASE_ROLES["site_admin"].permissions

    def test_cohort_admin_display_name(self) -> None:
        """cohort_admin has correct display_name."""
        assert BASE_ROLES["cohort_admin"].display_name == "Cohort admin"

    def test_cohort_viewer_display_name(self) -> None:
        """cohort_viewer has correct display_name."""
        assert BASE_ROLES["cohort_viewer"].display_name == "Cohort viewer"

    def test_cohort_viewer_permissions_are_subset_of_cohort_admin_permissions(
        self,
    ) -> None:
        """cohort_viewer inherits from cohort_admin — permissions must be a subset."""
        assert BASE_ROLES["cohort_viewer"].permissions.issubset(
            BASE_ROLES["cohort_admin"].permissions
        )

    def test_system_admin_display_name(self) -> None:
        """system_admin has correct display_name."""
        assert BASE_ROLES["system_admin"].display_name == "System Administrator"

    def test_system_admin_has_no_permissions_yet(self) -> None:
        """system_admin has no permissions (placeholder)."""
        assert len(BASE_ROLES["system_admin"].permissions) == 0

    def test_learner_display_name(self) -> None:
        """learner has correct display_name."""
        assert BASE_ROLES["learner"].display_name == "Learner"

    def test_learner_has_no_permissions_yet(self) -> None:
        """learner has no permissions (placeholder)."""
        assert len(BASE_ROLES["learner"].permissions) == 0

    def test_observer_display_name(self) -> None:
        """observer has correct display_name."""
        assert BASE_ROLES["observer"].display_name == "Observer"

    def test_observer_has_no_permissions_yet(self) -> None:
        """observer has no permissions (placeholder)."""
        assert len(BASE_ROLES["observer"].permissions) == 0

    def test_all_lti_roles_are_none(self) -> None:
        """All roles have lti_role=None (placeholder for future LTI implementation)."""
        for name, role in BASE_ROLES.items():
            assert role.lti_role is None, f"Role '{name}' has unexpected lti_role"

    def test_cohort_admin_has_view_cohort(self) -> None:
        """cohort_admin includes view_cohort permission."""
        assert (
            "freedom_ls_learner_management.view_cohort"
            in BASE_ROLES["cohort_admin"].permissions
        )

    @pytest.mark.parametrize("role", ["site_admin", "organisation_admin"])
    def test_admin_roles_have_change_organisation_settings(self, role: str) -> None:
        """The site and organisation admin roles may change the organisation's settings."""
        assert (
            "freedom_ls_organisations.change_organisation_settings"
            in BASE_ROLES[role].permissions
        )

    def test_cohort_admin_lacks_change_organisation_settings(self) -> None:
        """A cohort admin may not change the organisation's settings."""
        assert (
            "freedom_ls_organisations.change_organisation_settings"
            not in BASE_ROLES["cohort_admin"].permissions
        )

    def test_cohort_viewer_has_view_cohort(self) -> None:
        """cohort_viewer includes view_cohort."""
        cohort_viewer_perms = BASE_ROLES["cohort_viewer"].permissions
        assert "freedom_ls_learner_management.view_cohort" in cohort_viewer_perms

    def test_site_admin_is_superset_of_cohort_admin(self) -> None:
        """site_admin permissions are a superset of cohort_admin permissions."""
        assert BASE_ROLES["cohort_admin"].permissions.issubset(
            BASE_ROLES["site_admin"].permissions
        )


def test_the_staff_viewer_roles_exist_with_their_display_names() -> None:
    assert BASE_ROLES["organisation_staff_viewer"].display_name == (
        "Organisation staff viewer"
    )
    assert BASE_ROLES["organisation_staff_roles_viewer"].display_name == (
        "Organisation staff and roles viewer"
    )


def test_the_roles_viewer_holds_everything_the_staff_viewer_holds() -> None:
    staff_viewer = BASE_ROLES["organisation_staff_viewer"].permissions
    roles_viewer = BASE_ROLES["organisation_staff_roles_viewer"].permissions

    assert staff_viewer < roles_viewer


@pytest.mark.parametrize(
    "role", ["organisation_staff_viewer", "organisation_staff_roles_viewer"]
)
def test_a_staff_viewer_role_holds_no_assign_permission(role: str) -> None:
    held = BASE_ROLES[role].permissions

    assert not [permission for permission in held if ".assign_" in permission]


@pytest.mark.parametrize("codename", ["assign_cohort_admin", "assign_cohort_viewer"])
def test_a_cohort_admin_may_grant_both_cohort_roles(codename: str) -> None:
    held = BASE_ROLES["cohort_admin"].permissions

    assert f"freedom_ls_role_based_permissions.{codename}" in held


@pytest.mark.parametrize(
    ("role", "description"),
    [
        (
            "organisation_staff_viewer",
            "Sees who is on the organisation's staff, and changes nothing.",
        ),
        (
            "organisation_staff_roles_viewer",
            "Sees who is on the organisation's staff and the roles they hold, and changes nothing.",
        ),
        ("site_admin", "Full access to every organisation on this site."),
        (
            "organisation_admin",
            "Manages learners, cohorts and members in this organisation.",
        ),
        (
            "cohort_admin",
            "Manages the learners and course registrations in their cohorts.",
        ),
        (
            "cohort_viewer",
            "Sees the learners and progress in their cohorts, and changes nothing.",
        ),
    ],
)
def test_a_role_description_reads_as_the_product_states_it(
    role: str, description: str
) -> None:
    assert BASE_ROLES[role].description == description


def test_the_question_bank_viewer_role_has_its_display_name_and_description() -> None:
    role = BASE_ROLES["question_bank_viewer"]

    assert (role.display_name, role.description) == (
        "Question bank viewer",
        "May view a course's quiz questions, options and correct answers, in course previews, cohort reports and attempt reviews. Each view is logged.",
    )


def test_only_the_question_bank_viewer_mark_moderator_and_content_maintainer_hold_the_view_course_questions_permission() -> (
    None
):
    holders = {
        key
        for key, role in BASE_ROLES.items()
        if "freedom_ls_content_engine.view_course_questions" in role.permissions
    }

    assert holders == {"question_bank_viewer", "mark_moderator", "content_maintainer"}


def test_the_mark_moderator_role_has_its_display_name_and_description() -> None:
    role = BASE_ROLES["mark_moderator"]

    assert (role.display_name, role.description) == (
        "Mark moderator",
        "May adjust the marks of quiz attempts, giving a reason that is kept in the audit log. Sees every learner and cohort in the organisation, and each question's correct answer.",
    )


def test_the_mark_moderator_role_is_held_on_an_object_and_has_four_permissions() -> (
    None
):
    role = BASE_ROLES["mark_moderator"]

    assert (role.assignment_scope, role.permissions) == (
        SCOPE_OBJECT,
        frozenset(
            {
                "freedom_ls_form_engine.moderate_quiz_marks",
                "freedom_ls_content_engine.view_course_questions",
                "freedom_ls_learner_management.view_cohort",
                "freedom_ls_learner_management.view_learner",
            }
        ),
    )


def test_only_the_mark_moderator_holds_the_moderate_quiz_marks_permission() -> None:
    holders = {
        key
        for key, role in BASE_ROLES.items()
        if "freedom_ls_form_engine.moderate_quiz_marks" in role.permissions
    }

    assert holders == {"mark_moderator"}


@pytest.mark.parametrize("role", ["site_admin", "organisation_admin"])
def test_admins_may_assign_the_mark_moderator_role(role: str) -> None:
    held = BASE_ROLES[role].permissions

    assert "freedom_ls_role_based_permissions.assign_mark_moderator" in held


@pytest.mark.parametrize("role", ["site_admin", "organisation_admin"])
def test_admins_may_grant_the_question_bank_viewer_role(role: str) -> None:
    held = BASE_ROLES[role].permissions

    assert "freedom_ls_role_based_permissions.assign_question_bank_viewer" in held


def test_the_deadline_permissions_are_in_the_registry() -> None:
    assert {
        "freedom_ls_deadlines.view_deadlines",
        "freedom_ls_deadlines.change_deadlines",
    } <= set(PERMISSIONS)


@pytest.mark.parametrize(
    ("permission", "holders"),
    [
        (
            "freedom_ls_deadlines.view_deadlines",
            {"site_admin", "organisation_admin", "cohort_admin", "cohort_viewer"},
        ),
        (
            "freedom_ls_deadlines.change_deadlines",
            {"site_admin", "organisation_admin", "cohort_admin"},
        ),
    ],
)
def test_the_deadline_permissions_are_held_by_the_expected_roles(
    permission: str, holders: set[str]
) -> None:
    assert {
        key for key, role in BASE_ROLES.items() if permission in role.permissions
    } == holders


def test_the_content_maintainer_role_is_held_on_a_site_with_three_permissions() -> None:
    role = BASE_ROLES["content_maintainer"]

    assert (role.display_name, role.assignment_scope, role.permissions) == (
        "Content maintainer",
        SCOPE_SITE,
        frozenset(
            {
                "freedom_ls_content_comments.triage_content_comments",
                "freedom_ls_content_engine.view_course_questions",
                "freedom_ls_organisations.view_organisation",
            }
        ),
    )


def test_the_site_admin_role_holds_the_triage_content_comments_permission() -> None:
    assert (
        "freedom_ls_content_comments.triage_content_comments"
        in BASE_ROLES["site_admin"].permissions
    )


def test_only_the_site_admin_holds_the_permission_to_assign_content_maintainers() -> (
    None
):
    permission = "freedom_ls_role_based_permissions.assign_content_maintainer"

    assert permission in PERMISSIONS
    assert {
        key for key, role in BASE_ROLES.items() if permission in role.permissions
    } == {"site_admin"}
