"""The demo organisations are created idempotently, with stable slugs."""

from __future__ import annotations

import pytest

from django.core.files.base import ContentFile

from freedom_ls.dev_tools.demo_organisations import (
    DEMO_ORGANISATIONS,
    ensure_demo_organisations,
    ensure_northwind_logistics,
)
from freedom_ls.organisations.models import Organisation

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


def test_a_second_run_leaves_one_row_per_demo_organisation_with_its_bio(
    mock_site_context,
):
    site = mock_site_context
    ensure_demo_organisations(site)

    ensure_demo_organisations(site)

    rows = Organisation.objects.filter(
        site=site, slug__in=["harbour-college", "northwind-logistics"]
    ).values_list("slug", "bio")
    assert sorted(rows) == sorted((slug, bio) for _, slug, bio in DEMO_ORGANISATIONS)


def test_a_renamed_demo_organisation_is_reused_not_duplicated(mock_site_context):
    site = mock_site_context
    harbour = ensure_demo_organisations(site)[0]
    harbour.name = "Harbour Polytechnic"
    harbour.save(update_fields=["name"])

    ensure_demo_organisations(site)

    assert list(
        Organisation.objects.filter(site=site, slug="harbour-college").values_list(
            "name", flat=True
        )
    ) == ["Harbour Polytechnic"]
    assert not Organisation.objects.filter(site=site, name="Harbour College").exists()


def test_a_changed_demo_bio_is_refreshed(mock_site_context):
    site = mock_site_context
    harbour = ensure_demo_organisations(site)[0]
    harbour.bio = "Stale text."
    harbour.save(update_fields=["bio"])

    ensure_demo_organisations(site)

    harbour.refresh_from_db()
    assert harbour.bio == DEMO_ORGANISATIONS[0][2]


def test_demo_organisations_have_every_logo(mock_site_context):
    organisations = ensure_demo_organisations(mock_site_context)

    assert [organisation.slug for organisation in organisations] == [
        "harbour-college",
        "northwind-logistics",
    ]
    missing = [
        f"{organisation.slug}.{field_name}"
        for organisation in organisations
        for field_name in ("logo", "logo_on_dark", "profile_logo")
        if not getattr(organisation, field_name)
    ]
    assert missing == []


def test_a_replaced_demo_logo_survives_a_second_run(mock_site_context):
    site = mock_site_context
    harbour = ensure_demo_organisations(site)[0]
    harbour.logo.save("replacement.png", ContentFile(b"replacement"), save=True)
    replaced_name = harbour.logo.name

    ensure_demo_organisations(site)

    harbour.refresh_from_db()
    assert harbour.logo.name == replaced_name


def test_ensure_northwind_logistics_returns_that_organisation(mock_site_context):
    organisation = ensure_northwind_logistics(mock_site_context)

    assert organisation.slug == "northwind-logistics"


def test_ensure_northwind_logistics_twice_leaves_one_row(mock_site_context):
    site = mock_site_context
    ensure_northwind_logistics(site)

    ensure_northwind_logistics(site)

    assert (
        Organisation.objects.filter(site=site, slug="northwind-logistics").count() == 1
    )
