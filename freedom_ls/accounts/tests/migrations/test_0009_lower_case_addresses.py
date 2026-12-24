"""Test for the migration that puts account addresses in lower case."""

from __future__ import annotations

import importlib
from typing import cast

import pytest
from allauth.account.models import EmailAddress

from django.apps import apps
from django.contrib.sites.models import Site

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User

migration = importlib.import_module(
    "freedom_ls.accounts.migrations.0009_lower_case_addresses"
)


def _account(email: str) -> User:
    user = cast(User, UserFactory(email=email))
    EmailAddress.objects.create(user=user, email=email, verified=True, primary=True)
    return user


def _addresses(user: User) -> tuple[str, list[tuple[str, bool, bool]]]:
    rows = EmailAddress.objects.filter(user=user).order_by("email")
    return (
        User._base_manager.get(pk=user.pk).email,
        list(rows.values_list("email", "verified", "primary")),
    )


@pytest.mark.django_db
def test_addresses_are_lower_cased_unless_another_account_holds_them(
    mock_site_context: Site,
) -> None:
    capitals = _account("Ada@Example.com")
    two_rows = _account("Grace@example.com")
    EmailAddress.objects.create(user=two_rows, email="grace@example.com")
    clashing = _account("Mary@example.com")
    holder = _account("mary@example.com")
    unchanged = _account("plain@example.com")
    unchanged.refresh_from_db()
    capitals.refresh_from_db()

    migration.lower_case_addresses(apps, None)

    assert _addresses(capitals) == (
        "ada@example.com",
        [("ada@example.com", True, True)],
    )
    assert _addresses(two_rows) == (
        "grace@example.com",
        [("grace@example.com", True, True)],
    )
    assert _addresses(clashing) == (
        "Mary@example.com",
        [("Mary@example.com", True, True)],
    )
    assert _addresses(holder) == (
        "mary@example.com",
        [("mary@example.com", True, True)],
    )
    # API clients sync on updated_at, so only a changed account moves.
    assert User._base_manager.get(pk=capitals.pk).updated_at > capitals.updated_at
    assert User._base_manager.get(pk=unchanged.pk).updated_at == unchanged.updated_at
