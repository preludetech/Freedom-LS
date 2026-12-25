"""A site's public profile settings."""

from django.contrib.sites.models import Site

from freedom_ls.public_profiles.models import SitePublicProfileConfig


def _config(site: Site) -> SitePublicProfileConfig:
    # The site passed in need not be the request's, so the automatic site filter
    # would be wrong here.
    row = SitePublicProfileConfig._base_manager.filter(site=site).first()
    return row or SitePublicProfileConfig()


def is_enabled(site: Site) -> bool:
    return _config(site).enabled


def display_name(site: Site) -> str:
    return _config(site).display_name
