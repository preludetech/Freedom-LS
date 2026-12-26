"""The settings of a named site, whichever site the request is on."""

import pytest

from freedom_ls.public_profiles import site_config
from freedom_ls.public_profiles.factories import SitePublicProfileConfigFactory
from freedom_ls.public_profiles.models import SitePublicProfileConfig
from freedom_ls.tests.factories import SiteFactory


@pytest.mark.django_db
def test_a_site_with_no_row_gets_the_model_defaults(mock_site_context):
    default_name = SitePublicProfileConfig._meta.get_field("display_name").get_default()

    assert site_config.is_enabled(mock_site_context) is False
    assert site_config.display_name(mock_site_context) == default_name


@pytest.mark.django_db
def test_the_answers_come_from_the_site_passed_in(mock_site_context):
    other = SiteFactory()
    SitePublicProfileConfigFactory(site=other, enabled=True, display_name="Talent")

    assert site_config.is_enabled(other) is True
    assert site_config.display_name(other) == "Talent"
    assert site_config.is_enabled(mock_site_context) is False
