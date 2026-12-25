"""The names a site goes by, which nobody else may take in an address."""

from django.utils.text import slugify


def own_names(site_name: str) -> frozenset[str]:
    """The site's name as it would be written in an address, with and without
    hyphens. Empty when the name gives nothing."""
    name = slugify(site_name)
    return frozenset({name, name.replace("-", "")}) if name else frozenset()
