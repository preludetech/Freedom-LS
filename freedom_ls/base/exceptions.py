"""Exceptions shared across FLS apps."""

from collections.abc import Sequence

from django.core.exceptions import PermissionDenied


class ClientIPUnavailable(PermissionDenied):
    """The configured client IP header is missing or is not one valid address.

    A PermissionDenied, so code that catches that keeps working, and a
    subclass, so the 403 handler can explain the cause.
    """


class RoleWithoutStaffMember(PermissionDenied):
    """The user holds a role in an organisation that would open its educator pages,
    but is not an active staff member there, so the role does nothing.

    The role may be held on the organisation or only on a cohort inside it. A
    subclass, so the 403 handler can explain the cause by naming the role and
    the organisation. It names only an organisation the user already holds a role
    in, so it reveals nothing they could not already see.
    """

    def __init__(self, organisation_name: str, role_names: Sequence[str]) -> None:
        super().__init__()
        self.organisation_name = organisation_name
        self.role_names = tuple(role_names)
