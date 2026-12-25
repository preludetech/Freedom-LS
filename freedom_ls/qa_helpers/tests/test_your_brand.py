"""The "Your Brand" partner organisation seed is complete and safe to re-run."""

from __future__ import annotations

from pathlib import Path

import pytest

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile

from freedom_ls.dev_tools.demo_organisations import NORTHWIND_LOGISTICS_SLUG
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import ensure_organisation
from freedom_ls.organisations.validators import validate_organisation_logo
from freedom_ls.qa_helpers.your_brand import (
    YOUR_BRAND_LOGOS,
    YOUR_BRAND_NAME,
    YOUR_BRAND_SLUG,
    ensure_your_brand_organisation,
)

pytestmark = [pytest.mark.fls_internal, pytest.mark.dev_tooling]


@pytest.mark.django_db
def test_creates_organisation_with_logos_and_bio(mock_site_context, site):
    organisation = ensure_your_brand_organisation(site)

    assert organisation.name == YOUR_BRAND_NAME
    assert organisation.slug == YOUR_BRAND_SLUG
    assert organisation.logo
    assert organisation.logo_on_dark
    assert organisation.profile_logo
    assert organisation.bio


@pytest.mark.django_db
def test_second_call_keeps_one_organisation_and_a_replaced_logo(
    mock_site_context, site
):
    organisation = ensure_your_brand_organisation(site)
    organisation.logo.save("replacement.png", ContentFile(b"replacement"), save=True)
    replaced_name = organisation.logo.name

    again = ensure_your_brand_organisation(site)

    assert again.pk == organisation.pk
    assert Organisation.objects.filter(site=site, slug=YOUR_BRAND_SLUG).count() == 1
    assert again.logo.name == replaced_name


def _logo_is_refused(path: Path) -> bool:
    upload = SimpleUploadedFile(path.name, path.read_bytes(), content_type="image/png")
    try:
        validate_organisation_logo(upload)
    except ValidationError:
        return True
    return False


def test_every_logo_fixture_passes_logo_validation() -> None:
    refused = [path.name for _, path in YOUR_BRAND_LOGOS if _logo_is_refused(path)]

    assert refused == []


@pytest.mark.django_db
def test_fills_logos_of_a_logo_less_northwind_logistics(mock_site_context, site):
    northwind, _ = ensure_organisation(
        site, "Northwind Logistics", slug_base=NORTHWIND_LOGISTICS_SLUG
    )
    other, _ = ensure_organisation(site, "Some Other Organisation")
    assert not northwind.logo

    ensure_your_brand_organisation(site)

    northwind.refresh_from_db()
    other.refresh_from_db()
    assert northwind.logo
    assert northwind.logo_on_dark
    assert northwind.profile_logo
    assert not other.logo
