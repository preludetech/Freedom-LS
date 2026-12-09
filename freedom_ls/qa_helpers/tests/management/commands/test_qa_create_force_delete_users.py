"""The force-delete QA seed writes to the default seed site."""

import pytest

from django.core.management import call_command
from django.test import override_settings

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.qa_helpers.management.commands import qa_create_force_delete_users

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


class _SiteRequestedError(Exception):
    def __init__(self, name: str) -> None:
        self.name = name


def test_seeds_the_forced_site_when_one_is_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def stop_at_site_lookup(name: str) -> None:
        raise _SiteRequestedError(name)

    monkeypatch.setattr(qa_create_force_delete_users, "_get_site", stop_at_site_lookup)

    with (
        override_settings(FORCE_SITE_NAME="Pinned"),
        pytest.raises(_SiteRequestedError) as raised,
    ):
        call_command("qa_create_force_delete_users")

    assert raised.value.name == "Pinned"
