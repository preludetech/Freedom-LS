"""The tab row of a learner's page on a phone and a desktop.

A row with tabs past an edge fades that edge; a row that fits fades nothing.
Only a real browser lays the row out and scrolls it.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site

from freedom_ls.educator_interface.tests.playwright.helpers import (
    assert_tab_row_fades_its_edges,
    interface_url,
)
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.playwright_fixtures import _LOGGED_IN_PASSWORD, sign_in
from freedom_ls.tests.playwright_helpers import QA_VIEWPORTS

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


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
    learner = LearnerFactory(organisation=organisation)
    sign_in(page, live_server, admin)

    page.set_viewport_size(QA_VIEWPORTS[0])
    page.goto(interface_url(live_server, organisation.slug, f"learners/{learner.pk}"))
    assert_tab_row_fades_its_edges(page, ("History",))
