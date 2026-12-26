"""The public profile section of the account area."""

import lxml.html
import pytest

from django.http import Http404
from django.urls import reverse

from freedom_ls.public_profiles.factories import (
    PublicProfileFactory,
    SitePublicProfileConfigFactory,
)
from freedom_ls.public_profiles.models import PublicProfile, SitePublicProfileConfig
from freedom_ls.public_profiles.panels.actions import CHANGE_OWN_PUBLIC_PROFILE
from freedom_ls.public_profiles.panels.config import PublicProfileConfig
from freedom_ls.public_profiles.tests.helpers import section_url, signed_in_learner

pytestmark = pytest.mark.django_db


def test_the_first_visit_makes_one_profile_switched_off(mock_site_context, client):
    SitePublicProfileConfigFactory(enabled=True)
    user = signed_in_learner(client)

    first = client.get(section_url())
    second = client.get(section_url())

    assert (first.status_code, second.status_code) == (200, 200)
    (profile,) = PublicProfile.objects.filter(user=user)
    assert not profile.is_on


def test_the_section_is_on_the_signed_in_users_row_alone(mock_site_context, client, rf):
    SitePublicProfileConfigFactory(enabled=True)
    other = PublicProfileFactory(blurb="someone-elses-blurb")
    user = signed_in_learner(client)
    request = rf.get(section_url())
    request.user = user

    response = client.get(section_url())
    own = PublicProfileConfig.get_object(request)

    assert "someone-elses-blurb" not in response.content.decode()
    assert own == PublicProfile.objects.get(user=user)
    PublicProfileConfig.authorise_instance(request, own)
    assert PublicProfileConfig.has_capability(request, CHANGE_OWN_PUBLIC_PROFILE, own)
    assert not PublicProfileConfig.has_capability(
        request, CHANGE_OWN_PUBLIC_PROFILE, other
    )
    with pytest.raises(Http404):
        PublicProfileConfig.authorise_instance(request, other)


def test_a_renamed_feature_names_the_sidebar_entry_and_the_heading(
    mock_site_context, client
):
    SitePublicProfileConfigFactory(enabled=True, display_name="Talent Database")
    signed_in_learner(client)

    response = client.get(section_url())

    content = response.content.decode()
    page = lxml.html.fromstring(content)
    (entry,) = page.xpath("//nav[@id='sidebar-nav']//a[@href=$url]", url=section_url())
    assert entry.text_content().strip() == "Talent Database"
    assert entry.get("aria-current") == "page"
    assert (
        page.xpath("normalize-space(//h1[@id='instance-title'])") == "Talent Database"
    )
    assert page.xpath("normalize-space(//title)").startswith("Talent Database")
    default = SitePublicProfileConfig._meta.get_field("display_name").default
    assert default not in content


def test_the_section_is_absent_for_someone_who_may_not_use_it(
    mock_site_context, client
):
    signed_in_learner(client)
    personal_details = reverse(
        "accounts:account_profile", kwargs={"path_string": "personal-details"}
    )

    response = client.get(section_url())
    elsewhere = client.get(personal_details)

    assert response.status_code == 404
    page = lxml.html.fromstring(elsewhere.content)
    assert not page.xpath("//nav[@id='sidebar-nav']//a[@href=$url]", url=section_url())
    assert not PublicProfile.objects.exists()
