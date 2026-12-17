"""Slug helpers shared by site-aware content models."""

from __future__ import annotations

import contextlib
import uuid
from collections.abc import Collection

from django.contrib.sites.models import Site
from django.db.models import Field, Model
from django.utils.text import slugify

# What a name is called when nothing in it can be slugified. A name of nothing
# but punctuation reduces to the empty string in every script, and an empty
# slug is not merely ugly: no URL pattern matches it, so the object becomes
# unreachable and any page that reverses a link to it raises NoReverseMatch.
UNSLUGGABLE_NAME_PREFIX = "organisation"


def slug_base_for(name: str) -> str:
    """A non-empty slug base for ``name``, in ``name``'s own script.

    Unicode-preserving, because the ASCII form drops a wholly Cyrillic, Greek
    or CJK name to nothing -- losing the name from the URL for exactly the
    tenants whose name is least guessable from anything else.
    """
    base = slugify(name, allow_unicode=True)
    if base:
        return base
    return f"{UNSLUGGABLE_NAME_PREFIX}-{uuid.uuid4().hex[:8]}"


def get_unique_slug(
    model_class: type[Model],
    site: Site,
    base_slug: str,
    existing_uuid: str | None = None,
    reserved: Collection[str] = (),
) -> str:
    """Generate a unique slug for ``model_class`` on ``site``, appending -2, -3, etc. if needed.

    The slug is cut to fit the model's ``slug`` field, suffix included, because
    a name of any length, or one that slugifies longer than itself, would
    otherwise fail on save.

    Args:
        model_class: The model class (must have ``site`` and ``slug`` fields).
        site: The site to scope the uniqueness check to.
        base_slug: The base slug to make unique.
        existing_uuid: Optional UUID of an existing object (excluded from the check).
        reserved: Slugs to step around although no row holds them yet.

    Returns:
        A unique slug for the given site and model.
    """
    slug_field = model_class._meta.get_field("slug")
    max_length = slug_field.max_length if isinstance(slug_field, Field) else None
    slug = _fit(base_slug, max_length)
    counter = 2

    while True:
        # _base_manager, not the site-aware `objects`: the latter also ANDs in
        # whatever site is ambient on the thread-local request, so a caller
        # passing a `site` other than the ambient one would have every
        # candidate slug reported as free.
        queryset = model_class._base_manager.filter(site=site, slug=slug)

        if existing_uuid:
            with contextlib.suppress(ValueError, AttributeError):
                queryset = queryset.exclude(id=uuid.UUID(existing_uuid))

        if slug not in reserved and not queryset.exists():
            return slug

        suffix = f"-{counter}"
        slug = f"{_fit(base_slug, _shorter(max_length, len(suffix)))}{suffix}"
        counter += 1


def _shorter(max_length: int | None, by: int) -> int | None:
    return None if max_length is None else max_length - by


def _fit(slug: str, max_length: int | None) -> str:
    """``slug`` cut to ``max_length``, without a hyphen left at the end."""
    if max_length is None or len(slug) <= max_length:
        return slug
    return slug[:max_length].rstrip("-")
