"""Stand-in role definitions for tests of this app and of the apps above it.

Runtime code names these roles, so the names are the ones a project registers.
Each role holds only permissions of apps this one may use. An app that may use
more adds its own through `stand_in_role_definitions`.
"""

from collections.abc import Iterable, Mapping

from freedom_ls.role_based_permissions.types import (
    SCOPE_OBJECT,
    SCOPE_SITE,
    SCOPE_SYSTEM,
    AssignmentScope,
    Role,
    RoleDefinitions,
    SiteRolesConfig,
)

_STAFF_VIEWER = frozenset({"freedom_ls_learner_management.view_organisation_staff"})
_STAFF_ROLES_VIEWER = _STAFF_VIEWER | {
    "freedom_ls_learner_management.view_organisation_staff_roles"
}
_QUESTION_BANK_VIEWER = frozenset({"freedom_ls_content_engine.view_course_questions"})
_LEARNER_VIEWER = frozenset(
    {
        "freedom_ls_learner_management.view_cohort",
        "freedom_ls_learner_management.view_learner",
    }
)
_MARK_MODERATOR = (
    _LEARNER_VIEWER
    | _QUESTION_BANK_VIEWER
    | {"freedom_ls_form_engine.moderate_quiz_marks"}
)
_COHORT_VIEWER = _LEARNER_VIEWER | {
    "freedom_ls_learner_management.download_cohort_report"
}
_COHORT_ADMIN = _COHORT_VIEWER | {
    "freedom_ls_audit_log.view_auditlogentry",
    "freedom_ls_learner_management.add_cohortmembership",
    "freedom_ls_learner_management.delete_cohortmembership",
    "freedom_ls_learner_management.add_cohortcourseregistration",
    "freedom_ls_learner_management.change_cohortcourseregistration",
    "freedom_ls_learner_management.add_learnercourseregistration",
    "freedom_ls_learner_management.change_learnercourseregistration",
    "freedom_ls_role_based_permissions.assign_cohort_admin",
    "freedom_ls_role_based_permissions.assign_cohort_viewer",
}
_ORGANISATION_ADMIN = (
    _COHORT_ADMIN
    | _STAFF_ROLES_VIEWER
    | {
        "freedom_ls_organisations.view_organisation",
        "freedom_ls_organisations.change_organisation_settings",
        "freedom_ls_comms.view_conversation",
        "freedom_ls_learner_management.add_cohort",
        "freedom_ls_learner_management.change_cohort",
        "freedom_ls_learner_management.delete_cohort",
        "freedom_ls_learner_management.add_learner",
        "freedom_ls_learner_management.change_learner",
        "freedom_ls_learner_management.view_staffmember",
        "freedom_ls_learner_management.add_staffmember",
        "freedom_ls_learner_management.change_staffmember",
        "freedom_ls_learner_management.bulk_manage_learners",
        "freedom_ls_role_based_permissions.assign_organisation_admin",
        "freedom_ls_role_based_permissions.assign_organisation_staff_viewer",
        "freedom_ls_role_based_permissions.assign_organisation_staff_roles_viewer",
        "freedom_ls_role_based_permissions.assign_question_bank_viewer",
        "freedom_ls_role_based_permissions.assign_mark_moderator",
    }
)
_SITE_ADMIN = _ORGANISATION_ADMIN | {
    "freedom_ls_accounts.change_user",
    "freedom_ls_role_based_permissions.assign_site_admin",
    "freedom_ls_role_based_permissions.assign_content_maintainer",
}
_CONTENT_MAINTAINER = _QUESTION_BANK_VIEWER | {
    "freedom_ls_organisations.view_organisation"
}

# Role name: display name, assignment scope, permissions.
_ROLES: dict[str, tuple[str, AssignmentScope, frozenset[str]]] = {
    "site_admin": ("Site admin", SCOPE_SITE, _SITE_ADMIN),
    "cohort_admin": ("Cohort admin", SCOPE_OBJECT, _COHORT_ADMIN),
    "cohort_viewer": ("Cohort viewer", SCOPE_OBJECT, _COHORT_VIEWER),
    "organisation_admin": ("Organisation admin", SCOPE_OBJECT, _ORGANISATION_ADMIN),
    "organisation_staff_viewer": (
        "Organisation staff viewer",
        SCOPE_OBJECT,
        _STAFF_VIEWER,
    ),
    "organisation_staff_roles_viewer": (
        "Organisation staff and roles viewer",
        SCOPE_OBJECT,
        _STAFF_ROLES_VIEWER,
    ),
    "question_bank_viewer": (
        "Question bank viewer",
        SCOPE_OBJECT,
        _QUESTION_BANK_VIEWER,
    ),
    "content_maintainer": ("Content maintainer", SCOPE_SITE, _CONTENT_MAINTAINER),
    "mark_moderator": ("Mark moderator", SCOPE_OBJECT, _MARK_MODERATOR),
    "system_admin": ("System Administrator", SCOPE_SYSTEM, frozenset()),
    "learner": ("Learner", SCOPE_OBJECT, frozenset()),
    "observer": ("Observer", SCOPE_OBJECT, frozenset()),
}


def stand_in_role_definitions(
    *extra: Mapping[str, Iterable[str]],
) -> RoleDefinitions:
    """The stand-in roles, with each mapping's permissions added to the roles it names."""
    permissions_by_role = {name: held for name, (_, _, held) in _ROLES.items()}
    for mapping in extra:
        for name, added in mapping.items():
            permissions_by_role[name] = permissions_by_role[name].union(added)
    roles = SiteRolesConfig(
        {
            name: Role(
                display_name=display_name,
                assignment_scope=scope,
                permissions=permissions_by_role[name],
            )
            for name, (display_name, scope, _) in _ROLES.items()
        }
    )
    return RoleDefinitions(
        roles=roles,
        permissions={
            permission: permission for permission in roles.all_permission_strings()
        },
    )
