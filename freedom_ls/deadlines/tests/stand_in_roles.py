"""The `deadlines` permissions of the stand-in roles.

Apps that use this one add these to their own stand-ins.
"""

_VIEWER = frozenset({"freedom_ls_deadlines.view_deadlines"})
_MANAGER = _VIEWER | {"freedom_ls_deadlines.change_deadlines"}

DEADLINE_PERMISSIONS: dict[str, frozenset[str]] = {
    "site_admin": _MANAGER,
    "organisation_admin": _MANAGER,
    "cohort_admin": _MANAGER,
    "cohort_viewer": _VIEWER,
}
