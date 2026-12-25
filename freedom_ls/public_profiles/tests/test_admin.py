"""The admin page for a site's public profile settings."""

import pytest

from django.urls import reverse

from freedom_ls.public_profiles.factories import SitePublicProfileConfigFactory
from freedom_ls.public_profiles.models import SitePublicProfileConfig


@pytest.mark.django_db
def test_a_second_row_for_the_site_is_a_form_error(staff_client, mock_site_context):
    SitePublicProfileConfigFactory()

    response = staff_client.post(
        reverse("admin:freedom_ls_public_profiles_sitepublicprofileconfig_add"),
        {"display_name": "Talent"},
    )

    assert response.status_code == 200
    assert response.context["adminform"].form.non_field_errors()
    assert SitePublicProfileConfig._base_manager.count() == 1
