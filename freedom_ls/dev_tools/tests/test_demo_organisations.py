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


def test_calling_twice_leaves_two_demo_organisations(mock_site_context):
    site = mock_site_context
    ensure_demo_organisations(site)

    ensure_demo_organisations(site)

    assert (
        Organisation.objects.filter(
            site=site, slug__in=["harbour-college", "northwind-logistics"]
        ).count()
        == 2
    )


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


def test_demo_organisations_carry_their_bios_after_two_runs(mock_site_context):
    site = mock_site_context
    ensure_demo_organisations(site)

    ensure_demo_organisations(site)

    bios = dict(
        Organisation.objects.filter(
            site=site, slug__in=[slug for _, slug, _ in DEMO_ORGANISATIONS]
        ).values_list("slug", "bio")
    )
    assert bios == {slug: bio for _, slug, bio in DEMO_ORGANISATIONS}


def test_a_changed_demo_bio_is_refreshed(mock_site_context):
    site = mock_site_context
    harbour = ensure_demo_organisations(site)[0]
    harbour.bio = "Stale text."
    harbour.save(update_fields=["bio"])

    ensure_demo_organisations(site)

    harbour.refresh_from_db()
    assert harbour.bio == DEMO_ORGANISATIONS[0][2]


@pytest.mark.parametrize("field_name", ["logo", "logo_on_dark", "profile_logo"])
@pytest.mark.parametrize("index", [0, 1])
def test_demo_organisations_have_every_logo(mock_site_context, index, field_name):
    organisation = ensure_demo_organisations(mock_site_context)[index]

    assert getattr(organisation, field_name)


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
