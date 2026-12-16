"""What the organisation settings panels show for each logo."""

from __future__ import annotations

import lxml.html
import pytest

from django.core.files.base import ContentFile
from django.test import Client

from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _interface_url,
    png_bytes,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import LOGO_FIELD_NAMES, Organisation

NO_LOGO_TEXT = "No logo uploaded"


def _logos_panel(client: Client, organisation: Organisation) -> lxml.html.HtmlElement:
    document = _get_document(
        client, _interface_url(organisation.slug, "organisation-settings")
    )
    (panel,) = document.cssselect("[data-panel=logos]")
    return panel


def _section(panel: lxml.html.HtmlElement, field_name: str) -> lxml.html.HtmlElement:
    (section,) = panel.cssselect(f"[data-logo-field={field_name}]")
    return section


def _buttons(section: lxml.html.HtmlElement) -> list[str]:
    return [
        button.text_content().strip()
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
    tabs = [link.text_content().strip() for link in nav.cssselect("a")]
    assert tabs == ["Profile", "Settings"]
    (current,) = nav.cssselect("a[aria-current=page]")
    assert current.text_content().strip() == "Profile"
    assert document.cssselect("[data-panel=logos]")
    assert document.cssselect("[data-panel=about]")
    assert not document.cssselect("[data-panel=messaging]")


@pytest.mark.django_db
def test_every_empty_logo_says_no_logo_uploaded_and_offers_upload_only(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    panel = _logos_panel(staff_client, organisation)

    for field_name in LOGO_FIELD_NAMES:
        section = _section(panel, field_name)
        assert NO_LOGO_TEXT in section.text_content()
        assert _buttons(section) == ["Upload"]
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
    assert NO_LOGO_TEXT not in filled.text_content()
    assert _buttons(filled) == ["Change", "Remove"]
    (remove,) = [
        b
        for b in filled.cssselect("a[aria-haspopup='dialog']")
        if b.text_content().strip() == "Remove"
    ]
    assert remove.get("aria-label", "").startswith("Remove ")


@pytest.mark.django_db
def test_each_logo_has_a_preview_in_place_and_one_short_line_of_help(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    panel = _logos_panel(staff_client, organisation)

    for field_name in LOGO_FIELD_NAMES:
        section = _section(panel, field_name)
        assert section.cssselect(f"[data-logo-preview={field_name}]")
        assert "PNG" not in section.text_content()
        assert len(section.cssselect("h3 + p")) == 1


@pytest.mark.django_db
def test_each_logo_heading_is_a_small_eyebrow_heading_below_the_panel_title(
    staff_client: Client,
) -> None:
    """The logo field headings used to be bare semibold h3s that rendered larger
    than the panel title. They are eyebrow headings: small, uppercase, muted."""
    organisation = OrganisationFactory()

    panel = _logos_panel(staff_client, organisation)

    for field_name in LOGO_FIELD_NAMES:
        (heading,) = _section(panel, field_name).cssselect("h3")
        classes = set(heading.get("class", "").split())
        assert {"text-sm", "uppercase", "tracking-wide", "text-muted"} <= classes


@pytest.mark.django_db
def test_the_page_heading_is_the_organisation_name_with_a_settings_subtitle(
    staff_client: Client,
) -> None:
    """The heading used to be the organisation's name alone, with nothing under it."""
    organisation = OrganisationFactory()

    document = _get_document(
        staff_client, _interface_url(organisation.slug, "organisation-settings")
    )

    (title,) = document.cssselect("#instance-title")
    assert title.text_content().strip() == organisation.name
    subtitles = [
        node.text_content().strip()
        for node in document.cssselect("p.text-muted")
        if node.text_content().strip() == "Organisation settings"
    ]
    assert len(subtitles) == 1
