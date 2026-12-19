"""Helpers for building the emails of seeded people."""

from __future__ import annotations

import re
import unicodedata

from django.utils.text import slugify

from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG

YOUR_BRAND_EMAIL_DOMAIN = "yourbrand.test"
# A DNS label is at most 63 characters; the id suffix goes in the room left over.
_DOMAIN_LABEL_MAX_CHARS = 40


def _ascii_part(part: str) -> str:
    stripped = (
        unicodedata.normalize("NFKD", part).encode("ascii", "ignore").decode().lower()
    )
    return re.sub(r"[^a-z0-9-]", "", stripped)


def email_local_part(first: str, last: str) -> str:
    """first.last in lower case, with accents and spaces removed."""
    return f"{_ascii_part(first)}.{_ascii_part(last)}"


def organisation_email_domain(organisation: Organisation) -> str:
    """The domain seeded people at this organisation use in their email.

    ASCII, because a domain is: a non-Latin slug transliterates to nothing, so
    that organisation is keyed by its id. A slug cut to fit the label carries
    the id too, since cutting can make two distinct slugs equal.
    """
    if organisation.slug == YOUR_BRAND_SLUG:
        return YOUR_BRAND_EMAIL_DOMAIN
    base = slugify(organisation.slug or organisation.name)
    label = base[:_DOMAIN_LABEL_MAX_CHARS].strip("-")
    if label != base or not label:
        suffix = organisation.id.hex[:6]
        label = f"{label}-{suffix}" if label else suffix
    return f"{label}.test"
