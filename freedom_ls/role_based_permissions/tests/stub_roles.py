"""A small set of role definitions, standing in for a project's own."""

from collections.abc import Iterable

from freedom_ls.role_based_permissions.types import (
    SCOPE_OBJECT,
    SCOPE_SITE,
    SCOPE_SYSTEM,
    Role,
    RoleDefinitions,
    SiteRolesConfig,
)

VIEW_ORGANISATION = "freedom_ls_organisations.view_organisation"
CHANGE_USER = "freedom_ls_accounts.change_user"


def stub_definitions(
    cohort_admin: Iterable[str] = (),
    cohort_viewer: Iterable[str] = (),
) -> RoleDefinitions:
    """The stub roles, with the permissions given for the two cohort roles."""
    admin_permissions = frozenset(cohort_admin)
    viewer_permissions = frozenset(cohort_viewer)
    roles = SiteRolesConfig(
        {
            "site_admin": Role(
                display_name="Site admin",
                assignment_scope=SCOPE_SITE,
                permissions=frozenset({VIEW_ORGANISATION, CHANGE_USER}),
            ),
            "cohort_admin": Role(
                display_name="Cohort admin",
                assignment_scope=SCOPE_OBJECT,
                permissions=admin_permissions,
            ),
            "cohort_viewer": Role(
                display_name="Cohort viewer",
                assignment_scope=SCOPE_OBJECT,
                permissions=viewer_permissions,
            ),
            "organisation_admin": Role(
                display_name="Organisation admin",
                assignment_scope=SCOPE_OBJECT,
                permissions=frozenset({VIEW_ORGANISATION}),
            ),
            "content_maintainer": Role(
                display_name="Content maintainer",
                assignment_scope=SCOPE_SITE,
                permissions=frozenset({VIEW_ORGANISATION}),
            ),
            "learner": Role(
                display_name="Learner",
                assignment_scope=SCOPE_OBJECT,
                permissions=frozenset(),
            ),
            "system_admin": Role(
                display_name="System Administrator",
                assignment_scope=SCOPE_SYSTEM,
                permissions=frozenset(),
            ),
        }
    )
    permissions = {
        permission: permission for permission in roles.all_permission_strings()
    }
    return RoleDefinitions(roles=roles, permissions=permissions)
