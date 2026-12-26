"""A visitor's own records never hold the address of a profile they opened."""

import pytest

from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.public_profiles") or app_not_installed(
    "freedom_ls.referral_tracking"
):
    pytest.skip(
        "public_profiles or referral_tracking is not installed",
        allow_module_level=True,
    )

from freedom_ls.public_profiles.factories import (
    ProfileHandleFactory,
    SitePublicProfileConfigFactory,
)
from freedom_ls.referral_tracking.models import AttributionTouch


@pytest.mark.django_db
def test_a_tracked_visit_to_a_public_profile_records_no_landing_path(
    mock_site_context, client
):
    SitePublicProfileConfigFactory(enabled=True)
    handle = ProfileHandleFactory(profile__is_on=True, is_current=True)
    visitor = UserFactory()
    client.force_login(visitor)

    response = client.get(
        reverse("public_profiles:profile", kwargs={"handle": handle.handle}),
        {"utm_source": "newsletter"},
    )

    assert response.status_code == 200
    assert AttributionTouch.objects.get(user=visitor).landing_path == ""
