"""The course progress changelist with no course progress rows.

Unfold's numeric range filter script runs over every
``.admin-numeric-filter-wrapper`` and reads the slider's range inputs. With no
rows the slider filter renders "Not enough data." and no range inputs, so the
script threw an uncaught TypeError and stopped the rest of the page's scripts.
"""

from __future__ import annotations

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import no_console_errors

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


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


def test_empty_changelist_runs_no_script_errors(
    live_server: LiveServer, page: Page, admin_user: User
) -> None:
    """The slider filter's "Not enough data." message does not make the page script throw."""
    sign_in(page, live_server, admin_user)
    assert not CourseProgress.objects.exists()

    with no_console_errors(page):
        page.goto(
            f"{live_server.url}"
            f"{reverse('admin:freedom_ls_learner_progress_courseprogress_changelist')}"
        )
        page.wait_for_load_state("networkidle")

    expect(page.get_by_text("Not enough data.")).to_be_attached()
