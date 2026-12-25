"""What the organisation settings panels show for each logo."""

from __future__ import annotations

import lxml.html
import pytest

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


@pytest.mark.django_db
def test_the_page_opens_on_the_profile_tab_with_a_settings_tab_beside_it(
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
    assert document.cssselect("[data-panel=logos]")
    assert document.cssselect("[data-panel=about]")
    assert not document.cssselect("[data-panel=messaging]")


@pytest.mark.django_db
def test_every_empty_logo_has_an_empty_note_and_offers_upload_only(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    panel = _logos_panel(staff_client, organisation)

    for field_name in LOGO_FIELD_NAMES:
        section = _section(panel, field_name)
        assert section.cssselect(NO_LOGO_NOTE)
        assert _actions(section) == [f"change_{field_name}"]
        assert section.cssselect("input") == []


@pytest.mark.django_db
@pytest.mark.parametrize("field_name", LOGO_FIELD_NAMES)
def test_a_filled_logo_shows_its_image_and_offers_change_and_remove(
    staff_client: Client, field_name: str
) -> None:
    organisation = OrganisationFactory()
    getattr(organisation, field_name).save("mark.png", ContentFile(png_bytes()))
    stored_url = getattr(Organisation.objects.get(pk=organisation.pk), field_name).url

    panel = _logos_panel(staff_client, organisation)

    filled = _section(panel, field_name)
    assert stored_url in [img.get("src") for img in filled.cssselect("img")]
    assert filled.cssselect(NO_LOGO_NOTE) == []
    assert _actions(filled) == [f"change_{field_name}", f"remove_{field_name}"]
    remove = filled.cssselect("a[aria-haspopup='dialog']")[1]
    assert LOGO_LABELS[field_name] in remove.get("aria-label", "")


@pytest.mark.django_db
def test_each_logo_has_a_preview_in_place_and_one_short_line_of_help(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    panel = _logos_panel(staff_client, organisation)

    for field_name in LOGO_FIELD_NAMES:
        section = _section(panel, field_name)
        assert section.cssselect(f"[data-logo-preview={field_name}]")
        assert section.cssselect("[data-logo-requirements]") == []
        assert len(section.cssselect("h3 + p")) == 1
