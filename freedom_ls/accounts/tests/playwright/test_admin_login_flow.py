"""Browser test for the Django admin login page's password toggle."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site

from freedom_ls.conftest import reverse_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def test_unfold_toggle_reveals_the_typed_admin_password(
    page: Page, live_server: LiveServer, live_server_site: Site
) -> None:
    page.goto(reverse_url(live_server, "admin:login"))
    password = page.locator("input[name='password']")
    password.fill("typed-secret")  # pragma: allowlist secret

    page.get_by_title("Toggle password visibility").click()

    expect(password).to_have_attribute("type", "text")
    expect(password).to_have_value("typed-secret")  # pragma: allowlist secret
