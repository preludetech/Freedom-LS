"""Clients for viewers who triage content comments, as site roles."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from django.contrib.sites.models import Site
from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.role_based_permissions.utils import assign_site_role


def _site_role_client(logged_in_client: Callable[[User], Client], role: str) -> Client:
    user = UserFactory(staff=True)
    assign_site_role(user, role)
    return logged_in_client(user)


@pytest.fixture
def content_maintainer(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> Client:
    return _site_role_client(logged_in_client, "content_maintainer")


@pytest.fixture
def site_admin_only(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> Client:
    return _site_role_client(logged_in_client, "site_admin")
