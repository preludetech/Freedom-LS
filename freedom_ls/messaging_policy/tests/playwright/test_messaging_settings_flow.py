"""The organisation settings page's Messaging settings panel, in one flow.

Proves: an organisation admin overrides a flag with the Override button, saves
and finds it overridden after a reload, then returns it to the default with the
Use default button, saves and finds the inherited value, with no horizontal
overflow and nothing on the canvas outside a card, at each viewport."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect
from pytest_django.fixtures import SettingsWrapper
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.educator_interface.tests.playwright.helpers import interface_url
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.messaging_policy.models import FLAG_LABELS, OrganisationMessagingConfig
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
    assert_no_horizontal_overflow,
)

pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

LABEL = FLAG_LABELS["learner_to_cohort_peer"]


def test_an_admin_overrides_a_flag_then_returns_it_to_the_default(
    educator_logged_in_page: Page,
    live_server: LiveServer,
    educator_user: AbstractBaseUser,
    settings: SettingsWrapper,
) -> None:
    settings.MESSAGING_ENABLED = True
    organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True, user__email="demodev@email.com").user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page = educator_logged_in_page
    save = page.locator("button[form=organisation-messaging-form]")
    row = page.locator("fieldset[data-messaging-flag=learner_to_cohort_peer]")

    for viewport in QA_VIEWPORTS:
        OrganisationMessagingConfig.objects.all().delete()
        page.set_viewport_size(viewport)
        url = interface_url(live_server, organisation.slug, "organisation-settings")
        page.goto(url)
        expect(row.locator("[data-inherited-summary]")).to_be_visible()
        expect(row.get_by_role("radio")).to_have_count(0)

        row.get_by_role("button", name=f"Override {LABEL}").click()
        row.get_by_label("Closed", exact=True).check()
        save.click()
        expect(page.get_by_text("Messaging settings saved")).to_be_visible()

        page.goto(url)
        expect(row.get_by_label("Closed", exact=True)).to_be_checked()
        expect(row.locator("[data-inherited-summary]")).to_be_hidden()

        row.get_by_role("button", name=f"Use default for {LABEL}").click()
        save.click()
        expect(page.get_by_text("Messaging settings saved").last).to_be_visible()

        page.goto(url)
        expect(row.locator("[data-inherited-summary]")).to_be_visible()
        assert_no_horizontal_overflow(page)
        assert_canvas_holds_only_boxes(page)
