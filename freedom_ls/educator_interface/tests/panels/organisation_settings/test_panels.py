"""What the organisation settings panels show for each logo."""

from __future__ import annotations

import lxml.html
import pytest

from django.contrib.sites.models import Site
from django.core.files.base import ContentFile
from django.test import Client

from freedom_ls.educator_interface.forms import LOGO_LABELS
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _interface_url,
    png_bytes,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import LOGO_FIELD_NAMES, Organisation
from freedom_ls.tests.panel_triggers import trigger_url

NO_LOGO_NOTE = "[data-no-logo]"


def _logos_panel(client: Client, organisation: Organisation) -> lxml.html.HtmlElement:
    document = _get_document(
        client, _interface_url(organisation.slug, "organisation-settings")
    )
    (panel,) = document.cssselect("[data-panel=logos]")
    return panel


def _section(panel: lxml.html.HtmlElement, field_name: str) -> lxml.html.HtmlElement:
    (section,) = panel.cssselect(f"[data-logo-field={field_name}]")
    return section


def _actions(section: lxml.html.HtmlElement) -> list[str]:
    return [
        trigger_url(button).split("__actions/")[1].split("?")[0]
        for button in section.cssselect("a[aria-haspopup='dialog']")
    ]


def _empty_logo_shows(
    panel: lxml.html.HtmlElement, field_name: str
) -> dict[str, object]:
    section = _section(panel, field_name)
    return {
        "empty note": bool(section.cssselect(NO_LOGO_NOTE)),
        "actions": _actions(section),
        "inputs": len(section.cssselect("input")),
        "preview": bool(section.cssselect(f"[data-logo-preview={field_name}]")),
        "requirements": len(section.cssselect("[data-logo-requirements]")),
        "help lines": len(section.cssselect("h3 + p")),
    }


@pytest.mark.django_db
def test_the_page_opens_on_the_profile_tab_with_each_empty_logo_offering_upload(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    document = _get_document(
        staff_client, _interface_url(organisation.slug, "organisation-settings")
    )

    (nav,) = document.cssselect("nav[aria-label='Organisation settings sections']")
    tabs = [link.get("href").rstrip("/").split("/")[-1] for link in nav.cssselect("a")]
    assert tabs == ["profile", "settings"]
    (current,) = nav.cssselect("a[aria-current=page]")
    assert current.get("href").rstrip("/").endswith("/profile")
    assert document.cssselect("[data-panel=about]")
    assert not document.cssselect("[data-panel=messaging]")
    (panel,) = document.cssselect("[data-panel=logos]")
    assert {
        field_name: _empty_logo_shows(panel, field_name)
        for field_name in LOGO_FIELD_NAMES
    } == {
        field_name: {
            "empty note": True,
            "actions": [f"change_{field_name}"],
            "inputs": 0,
            "preview": True,
            "requirements": 0,
            "help lines": 1,
        }
        for field_name in LOGO_FIELD_NAMES
    }


def _filled_logo_shows(
    panel: lxml.html.HtmlElement, field_name: str, stored_url: str
) -> dict[str, object]:
    section = _section(panel, field_name)
    triggers = section.cssselect("a[aria-haspopup='dialog']")
    return {
        "image": stored_url in [img.get("src") for img in section.cssselect("img")],
        "empty note": bool(section.cssselect(NO_LOGO_NOTE)),
        "actions": _actions(section),
        "remove names it": LOGO_LABELS[field_name]
        in triggers[-1].get("aria-label", ""),
    }


@pytest.mark.django_db
def test_each_filled_logo_shows_its_image_and_offers_change_and_remove(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    for field_name in LOGO_FIELD_NAMES:
        getattr(organisation, field_name).save("mark.png", ContentFile(png_bytes()))
    stored = Organisation.objects.get(pk=organisation.pk)

    panel = _logos_panel(staff_client, organisation)

    assert {
        field_name: _filled_logo_shows(
            panel, field_name, getattr(stored, field_name).url
        )
        for field_name in LOGO_FIELD_NAMES
    } == {
        field_name: {
            "image": True,
            "empty note": False,
            "actions": [f"change_{field_name}", f"remove_{field_name}"],
            "remove names it": True,
        }
        for field_name in LOGO_FIELD_NAMES
    }
