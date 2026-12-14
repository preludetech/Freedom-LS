"""The tab row of a learner's page and a cohort's page on a phone and a desktop.

A row with tabs past an edge fades that edge; a row that fits fades nothing.
Only a real browser lays the row out and scrolls it.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Locator, Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site

from freedom_ls.educator_interface.tests.playwright.helpers import interface_url
from freedom_ls.learner_management.factories import CohortFactory, LearnerFactory
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.playwright_fixtures import _LOGGED_IN_PASSWORD, sign_in
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_PHONE, _, _DESKTOP = QA_VIEWPORTS


def _scroll_to_end(strip: Locator) -> None:
    strip.evaluate("el => { el.scrollLeft = el.scrollWidth; }")


def test_tab_rows_fade_the_edges_that_have_tabs_past_them(
    page: Page,
    live_server: LiveServer,
    live_server_site: Site,
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    admin = LearnerFactory(user__password=_LOGGED_IN_PASSWORD).user
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, admin, "organisation_admin", organisation)
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    learner = LearnerFactory(organisation=organisation)
    sign_in(page, live_server, admin)

    pages = {
        "learner": (f"learners/{learner.pk}", "History"),
        "cohort": (f"cohorts/{cohort.pk}", "Settings"),
    }
    for name, (path, last_tab) in pages.items():
        url = interface_url(live_server, organisation.slug, path)
        strip = page.locator("ul.panel-tab-strip")

        page.set_viewport_size(_PHONE)
        page.goto(url)
        expect(strip, f"{name} row has no tabs past its end").to_have_attribute(
            "data-overflow-end", ""
        )
        expect(strip).not_to_have_attribute("data-overflow-start", "")

        _scroll_to_end(strip)
        expect(strip).to_have_attribute("data-overflow-start", "")
        expect(strip.get_by_role("link", name=last_tab)).to_be_in_viewport()
        if name == "cohort":
            expect(strip.get_by_role("link", name="History")).to_be_in_viewport()
        assert_no_horizontal_overflow(page)

        page.set_viewport_size(_DESKTOP)
        page.goto(url)
        expect(strip).to_be_visible()
        expect(strip).not_to_have_attribute("data-overflow-start", "")
        expect(strip).not_to_have_attribute("data-overflow-end", "")
