"""Browser flow for the public profile section: a learner adds a job they still
hold."""

from __future__ import annotations

import re
from typing import cast

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.conftest import reverse_url
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.public_profiles.factories import SitePublicProfileConfigFactory
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import no_console_errors

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


@pytest.fixture
def learner(live_server_site: Site, mock_site_context: Site) -> User:
    SitePublicProfileConfigFactory(enabled=True)
    user = cast(User, UserFactory(first_name="Ada", last_name="Lovelace"))
    LearnerFactory(user=user)
    return user


def test_a_learner_adds_a_job_they_still_hold(
    page: Page, live_server: LiveServer, learner: User
) -> None:
    sign_in(page, live_server, learner)
    with no_console_errors(page):
        page.goto(
            reverse_url(
                live_server,
                "accounts:account_profile",
                kwargs={"path_string": "public-profile"},
            )
        )
        page.get_by_role("link", name="Add work experience").click()
        dialog = page.locator("#app-modal")
        dialog.get_by_label("Job title").fill("Survey assistant")
        dialog.get_by_label("Organisation name").fill("Karoo Mapping")
        dialog.get_by_label("Start date month").select_option(label="March")
        dialog.get_by_label("Start date year").select_option("2024")
        end_month = dialog.get_by_label("End date month")
        end_year = dialog.get_by_label("End date year")
        end_month.select_option(label="February")
        end_year.select_option("2025")

        dialog.get_by_label("I work here now").check()

        for select in (end_month, end_year):
            expect(select, "ticked box left the end date usable").to_be_disabled()
            expect(select, "ticked box left the end date filled").to_have_value("")
        dialog.get_by_role("button", name="Add", exact=True).click()

        expect(dialog, "the dialog stayed open after the save").to_be_hidden()
        expect(page.get_by_text(re.compile("Mar 2024 to now"))).to_be_visible()
