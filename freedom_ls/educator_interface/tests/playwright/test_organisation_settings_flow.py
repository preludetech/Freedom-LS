"""The organisation settings page's Logos panel, in one flow.

Proves: an organisation admin drops a PNG onto the light-background logo's drop
zone, saves, and sees the saved preview, with no horizontal overflow and
nothing on the canvas outside a card, at each viewport."""

from __future__ import annotations

import base64
import io
from typing import cast

import pytest
from PIL import Image
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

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
    buffer = io.BytesIO()
    Image.new("RGB", (64, 32), "red").save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode()


def _seed(educator_user: AbstractBaseUser) -> Organisation:
    organisation: Organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True, user__email="demodev@email.com").user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    return organisation


def test_an_admin_drops_a_logo_saves_and_sees_its_preview(
    educator_logged_in_page: Page,
    live_server: LiveServer,
    educator_user: AbstractBaseUser,
) -> None:
    organisation = _seed(educator_user)
    page = educator_logged_in_page
    section = page.locator("[data-logo-field=logo]")

    for viewport in QA_VIEWPORTS:
        Organisation.objects.filter(pk=organisation.pk).update(logo="")
        page.set_viewport_size(viewport)
        page.goto(
            interface_url(live_server, organisation.slug, "organisation-settings")
        )
        expect(section.get_by_text("No logo uploaded")).to_be_visible()

        page.evaluate(
            DROP_FILE_JS,
            ["[data-logo-field=logo] [data-drop-zone]", _png_base64(), "mark.png"],
        )
        expect(section.get_by_text("mark.png")).to_be_visible()
        page.get_by_role("button", name="Save").first.click()

        expect(section.locator("img")).to_be_visible()
        expect(section.get_by_text("No logo uploaded")).to_have_count(0)
        assert_no_horizontal_overflow(page)
        assert_canvas_holds_only_boxes(page)
    assert cast(bool, Organisation.objects.get(pk=organisation.pk).logo)
