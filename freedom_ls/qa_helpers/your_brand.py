"""The "Your Brand" partner organisation that flows seed their personas into."""

from __future__ import annotations

from pathlib import Path

from django.contrib.sites.models import Site
from django.core.files import File

from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import ensure_organisation

YOUR_BRAND_NAME = "Your Brand"
YOUR_BRAND_SLUG = "your-brand"
YOUR_BRAND_BIO = (
    "Your Brand is a partner organisation that runs its own courses on this site."
)
_FIXTURES = Path(__file__).resolve().parent / "fixtures"
# Organisation logo field, then the fixture that fills it.
YOUR_BRAND_LOGOS: tuple[tuple[str, Path], ...] = (
    ("logo", _FIXTURES / "your-brand-logo.png"),
    ("logo_on_dark", _FIXTURES / "your-brand-logo-on-dark.png"),
    ("profile_logo", _FIXTURES / "your-brand-profile-logo.png"),
)


def ensure_your_brand_organisation(site: Site) -> Organisation:
    """The "Your Brand" partner organisation, with its logos and bio.

    Each field is set only when empty, so a logo someone replaced by hand survives a re-run.
    The slug is pinned to ``your-brand`` so a flow can always find it by slug.
    """
    organisation, _ = ensure_organisation(
        site, YOUR_BRAND_NAME, slug_base=YOUR_BRAND_SLUG
    )
    for field_name, path in YOUR_BRAND_LOGOS:
        field = getattr(organisation, field_name)
        if not field:
            with path.open("rb") as handle:
                field.save(path.name, File(handle), save=True)
    if not organisation.bio:
        organisation.bio = YOUR_BRAND_BIO
        organisation.save(update_fields=["bio"])
    return organisation
