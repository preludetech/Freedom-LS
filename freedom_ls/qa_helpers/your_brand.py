"""The "Your Brand" partner organisation that flows seed their personas into."""

from __future__ import annotations

from pathlib import Path

from django.contrib.sites.models import Site

from freedom_ls.dev_tools.demo_organisations import ensure_demo_organisations
from freedom_ls.dev_tools.organisation_logos import fill_empty_logos, logo_fixtures
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import ensure_organisation

YOUR_BRAND_NAME = "Your Brand"
YOUR_BRAND_SLUG = "your-brand"
YOUR_BRAND_BIO = (
    "Your Brand is a partner organisation that runs its own courses on this site."
)
_FIXTURES = Path(__file__).resolve().parent / "fixtures"
YOUR_BRAND_LOGOS = logo_fixtures(_FIXTURES, "your-brand")


def ensure_your_brand_organisation(site: Site) -> Organisation:
    """The "Your Brand" partner organisation, with its logos and bio.

    Each of Your Brand's fields is set only when empty, so a logo someone replaced by hand
    survives a re-run. Also runs ``ensure_demo_organisations``, which creates any missing
    demo organisation, sets its bio again and fills its empty logos: ``content_save`` can
    create Northwind Logistics without logos, and a flow that seeds into Your Brand still
    shows its logo.
    The slug is pinned to ``your-brand`` so a flow can always find it by slug.
    """
    organisation, _ = ensure_organisation(
        site, YOUR_BRAND_NAME, slug_base=YOUR_BRAND_SLUG
    )
    fill_empty_logos(organisation, YOUR_BRAND_LOGOS)
    ensure_demo_organisations(site)
    if not organisation.bio:
        organisation.bio = YOUR_BRAND_BIO
        organisation.save(update_fields=["bio"])
    return organisation
