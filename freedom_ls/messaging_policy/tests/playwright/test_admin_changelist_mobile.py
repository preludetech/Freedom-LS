"""The messaging config admin change page on a phone."""

from __future__ import annotations

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.messaging_policy.factories import (
    SiteMessagingConfigFactory,
)
from freedom_ls.tests.playwright_fixtures import sign_in

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_PHONE_VIEWPORT = {"width": 375, "height": 812}


@pytest.fixture
def admin_user(db: None, live_server_site: Site, mock_site_context: Site) -> User:
    """A fresh, email-verified superuser."""
    user: User = UserFactory(superuser=True)
    EmailAddress.objects.get_or_create(
        user=user,
        email=user.email,
        defaults={"verified": True, "primary": True},
    )
    return user


@pytest.fixture
def phone_admin_page(page: Page, live_server: LiveServer, admin_user: User) -> Page:
    """A Playwright Page at a phone viewport, logged in as admin_user."""
    page.set_viewport_size(_PHONE_VIEWPORT)
    sign_in(page, live_server, admin_user)
    return page


def test_offered_roles_options_are_comfortable_tap_targets(
    live_server: LiveServer, phone_admin_page: Page
) -> None:
    """The offered-roles checkboxes were bare native inputs stacked 17px apart."""
    config = SiteMessagingConfigFactory()

    phone_admin_page.goto(
        f"{live_server.url}"
        f"{reverse('admin:freedom_ls_messaging_policy_sitemessagingconfig_change', args=[config.pk])}"
    )

    first = phone_admin_page.get_by_label("Use the settings default")
    second = phone_admin_page.get_by_label("Cohort admin")
    expect(first).to_be_visible()
    first_top = first.evaluate("el => el.getBoundingClientRect().top")
    second_top = second.evaluate("el => el.getBoundingClientRect().top")
    assert second_top - first_top >= 24
