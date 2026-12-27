"""The staff users of the educator interface's browser tests, and pages logged in as them.

Import them in a conftest, together with `mock_site_context`.
"""

from __future__ import annotations

import pytest
import pytest_django.live_server_helper
from allauth.account.models import EmailAddress
from playwright.sync_api import Page

from django.contrib.sites.models import Site

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.accounts.tests.playwright_fixtures import LOGGED_IN_PASSWORD
from freedom_ls.tests.playwright_fixtures import sign_in


@pytest.fixture
def educator_user(db: None, live_server_site: Site, mock_site_context: Site) -> User:
    """A fresh, email-verified staff user.

    A staff variant of freedom_ls.accounts.tests.playwright_fixtures.logged_in_user —
    that fixture is hard-coded to a plain learner.
    """
    user: User = UserFactory(staff=True, password=LOGGED_IN_PASSWORD)
    EmailAddress.objects.get_or_create(
        user=user,
        email=user.email,
        defaults={"verified": True, "primary": True},
    )
    return user


@pytest.fixture
def educator_logged_in_page(
    page: Page,
    live_server: pytest_django.live_server_helper.LiveServer,
    educator_user: User,
) -> Page:
    """A Playwright Page logged in as educator_user."""
    sign_in(page, live_server, educator_user)
    return page


@pytest.fixture
def cohort_admin_user(
    db: None, live_server_site: Site, mock_site_context: Site
) -> User:
    """A fresh, email-verified staff user who holds no role until a test
    grants one."""
    user: User = UserFactory(staff=True, password=LOGGED_IN_PASSWORD)
    EmailAddress.objects.get_or_create(
        user=user,
        email=user.email,
        defaults={"verified": True, "primary": True},
    )
    return user


@pytest.fixture
def cohort_admin_logged_in_page(
    page: Page,
    live_server: pytest_django.live_server_helper.LiveServer,
    cohort_admin_user: User,
) -> Page:
    """A Playwright Page logged in as cohort_admin_user."""
    sign_in(page, live_server, cohort_admin_user)
    return page


@pytest.fixture
def superuser_user(db: None, live_server_site: Site, mock_site_context: Site) -> User:
    """A fresh, email-verified superuser."""
    user: User = UserFactory(superuser=True, password=LOGGED_IN_PASSWORD)
    EmailAddress.objects.get_or_create(
        user=user,
        email=user.email,
        defaults={"verified": True, "primary": True},
    )
    return user


@pytest.fixture
def superuser_logged_in_page(
    page: Page,
    live_server: pytest_django.live_server_helper.LiveServer,
    superuser_user: User,
) -> Page:
    """A Playwright Page logged in as superuser_user."""
    sign_in(page, live_server, superuser_user)
    return page
