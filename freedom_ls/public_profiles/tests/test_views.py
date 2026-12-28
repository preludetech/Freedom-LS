"""The public page at a learner's own address, and the owner's preview of it."""

from datetime import date
from typing import cast

import pytest
from lxml import html

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import resolve_url
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import SiteSignupPolicyFactory, UserFactory
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.public_profiles.countries import country_name
from freedom_ls.public_profiles.factories import (
    CityFactory,
    ProfileHandleFactory,
    ProfileLinkFactory,
    PublicProfileFactory,
    SitePublicProfileConfigFactory,
    WorkExperienceFactory,
)
from freedom_ls.public_profiles.models import ProfileHandle, PublicProfile
from freedom_ls.public_profiles.tests.helpers import section_url, signed_in_learner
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


def _assert_address_stays_out_of_referrers(response: HttpResponse) -> None:
    assert response["Referrer-Policy"] == "strict-origin"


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
    _assert_address_stays_out_of_referrers(response)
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
    # PostgreSQL refuses a NUL in a text comparison.
    for handle in ["nobody", "a\x00b", held.handle, off.handle, elsewhere.handle]:
        response = client.get(_url(handle))
        _assert_never_cached(response)
        _assert_address_stays_out_of_referrers(response)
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
    assert _by_testid(page, "public-profile-links") is None
    assert _by_testid(page, "public-profile-work-experience") is None
    assert _by_testid(page, "public-profile-place") is None


@pytest.mark.django_db
def test_the_page_lists_only_the_links_that_are_filled_in(mock_site_context, client):
    SitePublicProfileConfigFactory(enabled=True)
    handle = _public_handle(
        github_url="https://github.com/ada", website_url="https://example.com"
    )

    response = client.get(_url(handle.handle))

    links = _by_testid(
        html.fromstring(response.content), "public-profile-links"
    ).findall(".//a")
    assert [link.get("href") for link in links] == [
        "https://github.com/ada",
        "https://example.com",
    ]
    assert {link.get("rel") for link in links} == {"ugc nofollow noopener"}


@pytest.mark.django_db
def test_the_page_lists_the_other_links_after_the_fixed_ones_oldest_first(
    mock_site_context, client
):
    SitePublicProfileConfigFactory(enabled=True)
    handle = _public_handle(website_url="https://example.com")
    ProfileLinkFactory(
        profile=handle.profile, label="Portfolio", url="https://example.com/p"
    )
    ProfileLinkFactory(
        profile=handle.profile, label="Flight videos", url="https://example.com/v"
    )

    response = client.get(_url(handle.handle))

    links = _by_testid(
        html.fromstring(response.content), "public-profile-links"
    ).findall(".//a")
    assert [(link.text_content(), link.get("href")) for link in links] == [
        ("Personal website", "https://example.com"),
        ("Portfolio", "https://example.com/p"),
        ("Flight videos", "https://example.com/v"),
    ]
    assert {link.get("rel") for link in links} == {"ugc nofollow noopener"}


@pytest.mark.django_db
def test_the_page_shows_each_work_experience_entry_in_order(mock_site_context, client):
    SitePublicProfileConfigFactory(enabled=True)
    handle = _public_handle()
    WorkExperienceFactory(
        profile=handle.profile,
        job_title="Farm hand",
        organisation_name="",
        started_on=date(2022, 1, 1),
        ended_on=date(2025, 2, 1),
        description="",
    )
    WorkExperienceFactory(
        profile=handle.profile,
        job_title="Surveyor",
        organisation_name="Karoo Mapping",
        started_on=date(2025, 3, 1),
        ended_on=None,
        description="<b>Plan</b>\nProcess",
    )

    response = client.get(_url(handle.handle))

    section = _by_testid(
        html.fromstring(response.content), "public-profile-work-experience"
    )
    current, ended = section.findall(".//li")
    for text in ("Surveyor", "Karoo Mapping", "Mar 2025 to now", "<b>Plan</b>"):
        assert text in current.text_content()
    assert current.find(".//br") is not None
    for text in ("Farm hand", "Self-employed", "Jan 2022 to Feb 2025"):
        assert text in ended.text_content()


@pytest.mark.django_db
def test_a_country_shows_alone_when_the_owner_is_not_willing_to_move(
    mock_site_context, client
):
    SitePublicProfileConfigFactory(enabled=True)
    handle = _public_handle(country="ZA")

    page = html.fromstring(client.get(_url(handle.handle)).content)

    place = _by_testid(page, "public-profile-place")
    assert place.text_content().strip() == country_name("ZA")
    assert _by_testid(page, "public-profile-willing-to-move") is None


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("region", "expected"),
    [("Eastern Cape", "Graaff-Reinet, Eastern Cape"), ("", "Graaff-Reinet")],
)
def test_the_place_line_names_the_city_its_region_and_the_country(
    mock_site_context, client, region, expected
):
    SitePublicProfileConfigFactory(enabled=True)
    # The line reads the profile's province, never the city's.
    city = CityFactory(name="Graaff-Reinet", region="Eastern Cape", country_code="ZA")
    handle = _public_handle(country="ZA", region=region, city=city)

    page = html.fromstring(client.get(_url(handle.handle)).content)

    line = _by_testid(page, "public-profile-place-line")
    assert line.text_content().strip() == f"{expected}, {country_name('ZA')}"


@pytest.mark.django_db
def test_willing_to_move_shows_without_a_country(mock_site_context, client):
    SitePublicProfileConfigFactory(enabled=True)
    handle = _public_handle(willing_to_move=True)

    page = html.fromstring(client.get(_url(handle.handle)).content)

    assert _by_testid(page, "public-profile-willing-to-move") is not None
    assert _by_testid(page, "public-profile-place-line") is None


@pytest.mark.django_db
def test_the_blurb_and_the_place_stay_out_of_the_link_preview_tags(
    mock_site_context, client
):
    SitePublicProfileConfigFactory(enabled=True)
    handle = _public_handle(
        blurb="private-blurb-words", country="ZA", willing_to_move=True
    )

    page = html.fromstring(client.get(_url(handle.handle)).content)

    previewed = " ".join(
        str(meta.get("content"))
        for meta in page.xpath(
            ".//meta[@name='description' or starts-with(@property, 'og:')]"
        )
    )
    assert _by_testid(page, "public-profile-place-line") is not None
    assert "private-blurb-words" not in previewed
    assert country_name("ZA") not in previewed


def _preview(client: Client) -> html.HtmlElement:
    response = client.get(reverse("public_profiles:preview"))
    assert response.status_code == 200
    _assert_never_cached(response)
    return html.fromstring(response.content)


def _own_content(page: html.HtmlElement) -> str:
    """The markup of the page itself, without the site's header and footer."""
    return str(html.tostring(page.find(".//main"), encoding="unicode"))


def _back_links(page: html.HtmlElement) -> list[html.HtmlElement]:
    return cast(
        list[html.HtmlElement],
        page.xpath(".//main//a[@href=$href]", href=section_url()),
    )


@pytest.mark.django_db
def test_the_owner_previews_their_own_page_while_it_is_off(mock_site_context, client):
    SitePublicProfileConfigFactory(enabled=True)
    user = signed_in_learner(client)
    PublicProfileFactory(user=user, is_on=False, blurb="Mine")

    page = _preview(client)

    name = _by_testid(page, "public-profile-name").text_content().strip()
    assert name == "Ada Lovelace"
    assert _by_testid(page, "public-profile-blurb").text_content().strip() == "Mine"
    assert len(_back_links(page)) == 1
    assert _meta(page, "name", "robots") == "noindex"
    note = _by_testid(page, "preview-note")
    assert note.get("data-tone") == "info"
    assert note.xpath(".//*[@data-tone]")
    assert note.findall(".//a") == []
    # The note is read before the profile it describes.
    assert [
        element.get("data-testid")
        for element in page.xpath(
            ".//*[@data-testid='preview-note' or @data-testid='public-profile-name']"
        )
    ] == ["preview-note", "public-profile-name"]
    assert _by_testid(page, "public-profile-picture") is not None


@pytest.mark.django_db
def test_another_learner_previews_their_own_page_and_never_the_first_ones(
    mock_site_context, client
):
    SitePublicProfileConfigFactory(enabled=True)
    PublicProfileFactory(user__first_name="Grace", blurb="Hers")
    signed_in_learner(client)

    page = _preview(client)

    assert "Grace" not in _own_content(page)
    assert "Hers" not in _own_content(page)
    name = _by_testid(page, "public-profile-name").text_content().strip()
    assert name == "Ada Lovelace"


@pytest.mark.django_db
def test_an_anonymous_visitor_is_sent_from_the_preview_to_log_in(
    mock_site_context, client
):
    SitePublicProfileConfigFactory(enabled=True)

    response = client.get(reverse("public_profiles:preview"))

    assert response.status_code == 302
    assert response["Location"].startswith(resolve_url(settings.LOGIN_URL))


@pytest.mark.django_db
def test_a_user_who_may_not_use_the_section_has_no_preview(mock_site_context, client):
    SitePublicProfileConfigFactory(enabled=True)
    client.force_login(UserFactory())

    response = client.get(reverse("public_profiles:preview"))

    assert response.status_code == 404
    assert not PublicProfile.objects.exists()


@pytest.mark.django_db
def test_the_public_page_has_no_back_link_or_preview_note(mock_site_context, client):
    SitePublicProfileConfigFactory(enabled=True)
    handle = _public_handle()
    client.force_login(handle.profile.user)

    response = client.get(_url(handle.handle))

    page = html.fromstring(response.content)
    assert _back_links(page) == []
    assert _by_testid(page, "preview-note") is None


@pytest.mark.django_db
def test_an_empty_preview_says_what_it_is_and_draws_no_avatar(
    mock_site_context, client
):
    SitePublicProfileConfigFactory(enabled=True)
    user = UserFactory(email="quill.secret@example.com", first_name="", last_name="")
    LearnerFactory(user=user)
    client.force_login(user)

    page = _preview(client)

    assert "quill" not in _own_content(page)
    assert "quill" not in page.findtext(".//title")
    assert page.find(".//main//h1") is None
    assert _by_testid(page, "public-profile-picture") is None
    note = _by_testid(page, "preview-note")
    assert note.get("data-tone") == "info"
    (link,) = note.findall(".//a")
    assert link.get("href") == reverse(
        "accounts:account_profile", kwargs={"path_string": "personal-details"}
    )


@pytest.mark.django_db
def test_a_preview_without_a_name_still_shows_the_picture(mock_site_context, client):
    SitePublicProfileConfigFactory(enabled=True)
    user = UserFactory(first_name="", last_name="", with_profile_picture=True)
    LearnerFactory(user=user)
    client.force_login(user)

    page = _preview(client)

    picture = _by_testid(page, "public-profile-picture")
    assert picture.find(".//img").get("src") == user.profile_picture_url
    assert len(_by_testid(page, "preview-note").findall(".//a")) == 1


@pytest.mark.django_db
def test_a_renamed_feature_names_the_back_link_and_the_public_page(
    mock_site_context, client
):
    SitePublicProfileConfigFactory(enabled=True, display_name="Talent")
    user = signed_in_learner(client)
    handle = ProfileHandleFactory(profile__user=user, profile__is_on=True)

    preview = _preview(client)
    public = html.fromstring(client.get(_url(handle.handle)).content)

    (back_link,) = _back_links(preview)
    assert "Talent" in back_link.text_content()
    assert "Public profile" not in back_link.text_content()
    assert _meta(public, "name", "description") == "Talent"
