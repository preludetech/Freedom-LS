"""The organisation settings page's Logos panel, in one flow.

Proves: an organisation admin opens the light-background logo's Upload dialog,
drops a PNG onto its drop zone, saves, sees the logo on the panel, then removes
it through the confirm, with no horizontal overflow and nothing on the canvas
outside a card, at each viewport."""

from __future__ import annotations

import base64

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.educator_interface.tests.helpers import png_bytes
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
    assert_no_horizontal_overflow,
)

from .helpers import interface_url

pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

# Builds a File from base64 PNG bytes and fires a drop of it on the zone, the
# way a browser does when a file is dragged in from the desktop.
DROP_FILE_JS = """([selector, base64, name]) => {
    const bytes = Uint8Array.from(atob(base64), c => c.charCodeAt(0));
    const transfer = new DataTransfer();
    transfer.items.add(new File([bytes], name, {type: "image/png"}));
    const zone = document.querySelector(selector);
    zone.dispatchEvent(new DragEvent("drop", {
        dataTransfer: transfer, bubbles: true, cancelable: true,
    }));
}"""


def _png_base64() -> str:
    return base64.b64encode(png_bytes()).decode()


def _seed(educator_user: AbstractBaseUser) -> Organisation:
    organisation: Organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True, user__email="demodev@email.com").user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    return organisation


def test_an_admin_uploads_a_logo_in_its_dialog_then_removes_it(
    educator_logged_in_page: Page,
    live_server: LiveServer,
    educator_user: AbstractBaseUser,
) -> None:
    organisation = _seed(educator_user)
    page = educator_logged_in_page
    section = page.locator("[data-logo-field=logo]")
    dialog = page.locator("#app-modal")

    for viewport in QA_VIEWPORTS:
        Organisation.objects.filter(pk=organisation.pk).update(logo="")
        page.set_viewport_size(viewport)
        page.goto(
            interface_url(live_server, organisation.slug, "organisation-settings")
        )
        expect(page.get_by_role("link", name="Profile", exact=True)).to_be_visible()
        expect(page.get_by_role("link", name="Settings", exact=True)).to_be_visible()
        expect(section.get_by_text("No logo uploaded")).to_be_visible()
        expect(page.locator(".panel-canvas [data-drop-zone]")).to_have_count(0)

        section.get_by_role("button", name="Upload Logo for light backgrounds").click()
        expect(dialog.locator("[data-logo-requirements]")).to_be_visible()
        expect(dialog.locator("[data-logo-example] img").first).to_be_visible()
        assert_no_horizontal_overflow(page)
        page.evaluate(
            DROP_FILE_JS,
            ["#app-modal [data-drop-zone]", _png_base64(), "mark.png"],
        )
        expect(dialog.get_by_text("mark.png")).to_be_visible()
        dialog.get_by_role("button", name="Save").click()

        expect(dialog).to_be_hidden()
        expect(section.get_by_text("No logo uploaded")).to_have_count(0)
        expect(
            section.get_by_role("img", name="Current logo for light backgrounds")
        ).to_be_visible()
        assert_no_horizontal_overflow(page)
        assert_canvas_holds_only_boxes(page)

        section.get_by_role("button", name="Remove Logo for light backgrounds").click()
        expect(
            dialog.get_by_text("Remove the logo for light backgrounds?")
        ).to_be_visible()
        dialog.get_by_role("button", name="Remove").click()
        expect(dialog).to_be_hidden()
        expect(section.get_by_text("No logo uploaded")).to_be_visible()
    assert not Organisation.objects.get(pk=organisation.pk).logo
