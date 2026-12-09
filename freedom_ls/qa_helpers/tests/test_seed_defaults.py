"""The default site for a seed follows the project's pinned dev site."""

import pytest

from django.test import override_settings

from freedom_ls.qa_helpers.seed_defaults import (
    FALLBACK_SEED_SITE_NAME,
    default_seed_site_name,
)

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


def test_default_is_the_forced_site_name_when_set() -> None:
    with override_settings(FORCE_SITE_NAME="Pinned"):
        assert default_seed_site_name() == "Pinned"


def test_default_is_demodev_when_no_site_is_forced() -> None:
    with override_settings(FORCE_SITE_NAME=None):
        assert default_seed_site_name() == "DemoDev"
        assert FALLBACK_SEED_SITE_NAME == "DemoDev"
