"""The organisations the shipped demo courses belong to."""

from __future__ import annotations

from pathlib import Path

from django.contrib.sites.models import Site

from freedom_ls.dev_tools.organisation_logos import fill_empty_logos, logo_fixtures
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import ensure_organisation

_FIXTURES = Path(__file__).resolve().parent / "fixtures"
NORTHWIND_LOGISTICS_SLUG = "northwind-logistics"

# (name, slug, bio). The demo course files reference the slug, so the slug is
# passed as the slug base: it stays put if the name is later edited, and a
# re-run finds the renamed row by it rather than creating a second one.
DEMO_ORGANISATIONS: list[tuple[str, str, str]] = [
    (
        "Harbour College",
        "harbour-college",
        "Harbour College is a vocational college on the waterfront. It teaches "
        "workplace safety and port operations to people starting out in the trades.",
    ),
    (
        "Northwind Logistics",
        NORTHWIND_LOGISTICS_SLUG,
        "Northwind Logistics moves freight across three countries. Its courses "
        "cover warehouse safety, driver compliance and supply-chain basics.",
    ),
]


def ensure_demo_organisations(site: Site) -> list[Organisation]:
    """Create the demo organisations on ``site`` if missing, set their bios and any
    empty logos, and return them."""
    organisations = []
    for name, slug, bio in DEMO_ORGANISATIONS:
        organisation, _ = ensure_organisation(site, name, slug_base=slug)
        if organisation.bio != bio:
            organisation.bio = bio
            organisation.save(update_fields=["bio"])
        fill_empty_logos(organisation, logo_fixtures(_FIXTURES, slug))
        organisations.append(organisation)
    return organisations


def ensure_northwind_logistics(site: Site) -> Organisation:
    """Northwind Logistics, the demo organisation a seed uses when its scenario needs a
    second organisation, with its bio and logos."""
    return next(
        organisation
        for organisation in ensure_demo_organisations(site)
        if organisation.slug == NORTHWIND_LOGISTICS_SLUG
    )
