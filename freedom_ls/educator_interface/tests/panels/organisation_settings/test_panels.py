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


def _logos_form(client: Client, organisation: Organisation) -> lxml.html.HtmlElement:
    document = _get_document(
        client, _interface_url(organisation.slug, "organisation-settings")
    )
    (form,) = document.cssselect("form#organisation-logos-form")
    return form


def _section(form: lxml.html.HtmlElement, field_name: str) -> lxml.html.HtmlElement:
    (section,) = form.cssselect(f"[data-logo-field={field_name}]")
    return section


@pytest.mark.django_db
def test_every_empty_logo_says_no_logo_uploaded_and_offers_no_remove_checkbox(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    form = _logos_form(staff_client, organisation)

    for field_name in LOGO_FIELD_NAMES:
        section = _section(form, field_name)
        assert NO_LOGO_TEXT in section.text_content()
        assert section.cssselect("img") == []
        assert section.cssselect(f"input[type=checkbox][name={field_name}-clear]") == []
        assert section.cssselect(f"input[type=file][name={field_name}]")


@pytest.mark.django_db
@pytest.mark.parametrize("field_name", LOGO_FIELD_NAMES)
def test_a_filled_logo_shows_its_preview_and_its_remove_checkbox_only(
    staff_client: Client, field_name: str
) -> None:
    organisation = OrganisationFactory()
    getattr(organisation, field_name).save("mark.png", ContentFile(png_bytes()))
    stored_url = getattr(Organisation.objects.get(pk=organisation.pk), field_name).url

    form = _logos_form(staff_client, organisation)

    filled = _section(form, field_name)
    assert [img.get("src") for img in filled.cssselect("img")] == [stored_url]
    assert NO_LOGO_TEXT not in filled.text_content()
    assert filled.cssselect(f"input[type=checkbox][name={field_name}-clear]")
    for other in set(LOGO_FIELD_NAMES) - {field_name}:
        section = _section(form, other)
        assert NO_LOGO_TEXT in section.text_content()
        assert section.cssselect("input[type=checkbox]") == []


@pytest.mark.django_db
def test_each_logo_heading_is_a_small_eyebrow_heading_below_the_panel_title(
    staff_client: Client,
) -> None:
    """The logo field headings used to be bare semibold h3s that rendered larger
    than the panel title. They are eyebrow headings: small, uppercase, muted."""
    organisation = OrganisationFactory()

    form = _logos_form(staff_client, organisation)

    for field_name in LOGO_FIELD_NAMES:
        (heading,) = _section(form, field_name).cssselect("h3")
        classes = set(heading.get("class", "").split())
        assert {"text-sm", "uppercase", "tracking-wide", "text-muted"} <= classes


@pytest.mark.django_db
def test_each_logo_names_its_file_rules_in_its_help_text(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    form = _logos_form(staff_client, organisation)

    for field_name in LOGO_FIELD_NAMES:
        assert (
            "PNG, JPEG or WebP, up to 2 MiB"
            in _section(form, field_name).text_content()
        )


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
