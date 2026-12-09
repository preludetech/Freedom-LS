"""The default site for a seed follows the project's pinned dev site."""

import pytest

from django.contrib.sites.models import Site
from django.test import override_settings

from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.seed_defaults import (
    FALLBACK_SEED_SITE_NAME,
    default_seed_site,
    default_seed_site_name,
    seed_organisation,
)

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


def test_default_is_the_forced_site_name_when_set() -> None:
    with override_settings(FORCE_SITE_NAME="Pinned"):
        assert default_seed_site_name() == "Pinned"


def test_default_is_demodev_when_no_site_is_forced() -> None:
    with override_settings(FORCE_SITE_NAME=None):
        assert default_seed_site_name() == "DemoDev"
        assert FALLBACK_SEED_SITE_NAME == "DemoDev"


def test_seed_organisation_without_a_slug_is_the_sites_default() -> None:
    site = Site.objects.create(name="Seeded", domain="seeded.example.com")
    OrganisationFactory(site=site, slug="not-the-default")

    assert seed_organisation(site, None) == get_default_organisation(site)


def test_seed_organisation_with_a_slug_is_that_organisation() -> None:
    site = Site.objects.create(name="Seeded", domain="seeded.example.com")
    named = OrganisationFactory(site=site, slug="named")

    assert seed_organisation(site, "named") == named


def test_default_seed_site_is_the_site_the_setting_names() -> None:
    site = Site.objects.create(name="Pinned", domain="pinned.example.com")

    with override_settings(FORCE_SITE_NAME="Pinned"):
        assert default_seed_site() == site
