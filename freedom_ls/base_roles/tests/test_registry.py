"""Tests for the permission registry."""

import re

from freedom_ls.base_roles.registry import PERMISSIONS

PERMISSION_FORMAT = re.compile(r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")


def test_every_permission_has_an_app_label_codename_key_and_a_description() -> None:
    malformed = [key for key in PERMISSIONS if not PERMISSION_FORMAT.match(key)]
    undescribed = [
        key
        for key, description in PERMISSIONS.items()
        if not (isinstance(description, str) and description)
    ]

    assert (malformed, undescribed) == ([], [])
