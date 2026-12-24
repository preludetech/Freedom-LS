"""System checks for the role_based_permissions app."""

from __future__ import annotations

from django.core.checks import registry

from freedom_ls.role_based_permissions.checks import check_role_definitions
from freedom_ls.role_based_permissions.loader import use_role_definitions


def test_no_role_definitions_is_an_error_at_start_up() -> None:
    with use_role_definitions(None):
        messages = check_role_definitions(None)

    assert [message.id for message in messages] == [
        "freedom_ls_role_based_permissions.E001"
    ]
    assert check_role_definitions in registry.registry.get_checks()


def test_registered_role_definitions_pass() -> None:
    assert check_role_definitions(None) == []
