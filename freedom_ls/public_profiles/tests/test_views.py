"""The public page at a learner's own address."""

from typing import cast

import pytest
from lxml import html

from django.http import HttpResponse
from django.urls import reverse

from freedom_ls.accounts.factories import SiteSignupPolicyFactory, UserFactory
from freedom_ls.public_profiles.factories import (
    ProfileHandleFactory,
    PublicProfileFactory,
    SitePublicProfileConfigFactory,
)
from freedom_ls.public_profiles.models import ProfileHandle
from freedom_ls.tests.factories import SiteFactory


def _url(handle: str) -> str:
    return reverse("public_profiles:profile", kwargs={"handle": handle})


def _public_handle(**profile_fields: object) -> ProfileHandle:
    profile = PublicProfileFactory(is_on=True, **profile_fields)
    return cast(ProfileHandle, ProfileHandleFactory(profile=profile))


def _meta(page: html.HtmlElement, attribute: str, name: str) -> str:
    return str(page.find(f".//meta[@{attribute}='{name}']").get("content")).strip()


def _by_testid(page: html.HtmlElement, testid: str) -> html.HtmlElement:
    return page.find(f".//*[@data-testid='{testid}']")


def _assert_never_cached(response: HttpResponse) -> None:
    assert "no-store" in response["Cache-Control"]
    assert "no-cache" in response["Cache-Control"]


@pytest.mark.django_db
def test_an_anonymous_visitor_sees_the_name_and_no_trace_of_the_email(
    mock_site_context, client
):
    config = SitePublicProfileConfigFactory(enabled=True, display_name="Talent")
    handle = _public_handle(
        user__email="quill.secret@example.com",
        user__first_name="Zed",
        user__last_name="",
        user__with_profile_picture=True,
    )

    response = client.get(_url(handle.handle))

    assert response.status_code == 200
    _assert_never_cached(response)
    content = response.content.decode()
    assert "quill" not in content
    page = html.fromstring(content)
    assert _by_testid(page, "public-profile-name").text_content().strip() == "Zed"
    picture = _by_testid(page, "public-profile-picture")
    # The initials under the picture, leaving out the component's style rules.
    assert picture.xpath("normalize-space(.//span)") == "Z"
    assert picture.find(".//img").get("src") == handle.profile.user.profile_picture_url
    assert _meta(page, "name", "robots") == "noindex"
    assert _meta(page, "name", "description") == config.display_name
    assert _meta(page, "property", "og:title") == "Zed"
    assert _meta(page, "property", "og:description") == config.display_name
    assert page.find(".//meta[@property='og:image']") is None


@pytest.mark.django_db
def test_a_capitalised_address_resolves(mock_site_context, client):
    SitePublicProfileConfigFactory(enabled=True)
    handle = _public_handle()

    response = client.get(_url(handle.handle.upper()))

    assert response.status_code == 200


@pytest.mark.django_db
def test_every_address_that_is_not_public_answers_with_the_same_404(
    mock_site_context, client
):
    SitePublicProfileConfigFactory(enabled=True)
    held = ProfileHandleFactory(
        profile=PublicProfileFactory(is_on=True), is_current=False
    )
    off = ProfileHandleFactory(profile=PublicProfileFactory(is_on=False))
    other_site = SiteFactory()
    SitePublicProfileConfigFactory(site=other_site, enabled=True)
    elsewhere = ProfileHandleFactory(
        site=other_site, profile__is_on=True, handle="elsewhere"
    )

    answers = set()
    for handle in ["nobody", held.handle, off.handle, elsewhere.handle]:
        response = client.get(_url(handle))
        _assert_never_cached(response)
        content = response.content.decode()
        # Masked afresh on every response, so no two bodies hold the same one.
        token = str(response.context["csrf_token"])
        answers.add(
            (
                response.status_code,
                content.replace(token, "token").replace(handle, "handle"),
            )
        )

    assert len(answers) == 1
    assert answers.pop()[0] == 404


@pytest.mark.django_db
def test_a_signed_in_visitor_who_has_not_completed_signup_gets_the_page(
    mock_site_context, client
):
    SitePublicProfileConfigFactory(enabled=True)
    SiteSignupPolicyFactory(
        additional_registration_forms=[
            "freedom_ls.public_profiles.tests.helpers.AlwaysIncompleteForm"
        ],
    )
    handle = _public_handle()
    client.force_login(UserFactory())

    response = client.get(_url(handle.handle))

    assert response.status_code == 200


@pytest.mark.django_db
def test_the_page_shows_open_to_work_and_the_blurb_with_its_markup_escaped(
    mock_site_context, client
):
    SitePublicProfileConfigFactory(enabled=True)
    handle = _public_handle(open_to_work=True, blurb="<script>x()</script>\nSecond")

    response = client.get(_url(handle.handle))

    page = html.fromstring(response.content)
    blurb = _by_testid(page, "public-profile-blurb")
    assert not blurb.findall(".//script")
    assert "<script>x()</script>" in blurb.text_content()
    assert blurb.findall(".//br")
    assert _by_testid(page, "public-profile-open-to-work") is not None


@pytest.mark.django_db
def test_an_empty_field_leaves_no_element_behind(mock_site_context, client):
    SitePublicProfileConfigFactory(enabled=True)
    handle = _public_handle()

    response = client.get(_url(handle.handle))

    page = html.fromstring(response.content)
    assert _by_testid(page, "public-profile-blurb") is None
    assert _by_testid(page, "public-profile-open-to-work") is None
