"""Django's own answer to "which site is this", as a context manager."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from unittest import mock

from django.contrib.sites import models as sites_models
from django.contrib.sites.models import Site


@contextmanager
def django_current_site(site: Site) -> Iterator[Site]:
    """Make `site` the answer to Django's own site lookups.

    Templates and allauth call get_current_site, and code that names no request
    calls Site.objects.get_current; both have to give the same site.
    """
    sites_models.SITE_CACHE.clear()
    # RequestFactory requests resolve their site by the "testserver" host.
    sites_models.SITE_CACHE["testserver"] = site
    try:
        with (
            mock.patch(
                "django.contrib.sites.shortcuts.get_current_site", return_value=site
            ),
            mock.patch(
                "django.contrib.sites.models.SiteManager.get_current",
                return_value=site,
            ),
        ):
            yield site
    finally:
        sites_models.SITE_CACHE.clear()
