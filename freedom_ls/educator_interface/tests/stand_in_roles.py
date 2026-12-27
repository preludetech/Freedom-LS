"""Stand-in role definitions for tests of this app and of the apps above it."""

from freedom_ls.deadlines.tests.stand_in_roles import DEADLINE_PERMISSIONS
from freedom_ls.learner_management.tests.stand_in_roles import (
    stand_in_role_definitions,
)
from freedom_ls.role_based_permissions.types import RoleDefinitions

_TRIAGE = frozenset({"freedom_ls_content_comments.triage_content_comments"})

EDUCATOR_PERMISSIONS: dict[str, frozenset[str]] = {
    "site_admin": _TRIAGE,
    "content_maintainer": _TRIAGE,
}


def educator_role_definitions() -> RoleDefinitions:
    return stand_in_role_definitions(DEADLINE_PERMISSIONS, EDUCATOR_PERMISSIONS)
