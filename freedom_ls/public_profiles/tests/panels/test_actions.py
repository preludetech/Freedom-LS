"""Saving the public profile section's panels, through the test client."""

import lxml.html
import pytest
from panel_framework.actions import REFRESH_SUBMIT_NAME

from django.contrib import messages
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.models import User
from freedom_ls.public_profiles.factories import (
    CityFactory,
    ProfileHandleFactory,
    SitePublicProfileConfigFactory,
)
from freedom_ls.public_profiles.models import (
    PublicProfile,
    PublicProfileConsent,
    SitePublicProfileConfig,
)
from freedom_ls.public_profiles.panels.actions import (
    ABOUT_CHANGED,
    LINKS_CHANGED,
    PLACE_CHANGED,
    PUBLICATION_CHANGED,
)
from freedom_ls.public_profiles.tests.helpers import section_url, signed_in_learner

pytestmark = pytest.mark.django_db


@pytest.fixture
def signed_in(mock_site_context, client: Client) -> tuple[Client, User]:
    SitePublicProfileConfigFactory(enabled=True)
    user = signed_in_learner(client)
    client.get(section_url())
    return client, user


def _edit_about_url() -> str:
    return f"{section_url()}/__panels/about/__actions/edit_about"


def test_saving_about_stores_the_values_and_queues_a_message(signed_in):
    client, user = signed_in
    blurb = "x" * 1000

    response = client.post(
        _edit_about_url(),
        {"blurb": blurb, "open_to_work": "on"},
        headers={"HX-Request": "true"},
    )

    profile = PublicProfile.objects.get(user=user)
    assert response.status_code == 200
    assert (profile.blurb, profile.open_to_work) == (blurb, True)
    assert ABOUT_CHANGED in response["HX-Trigger"]
    queued = messages.get_messages(response.wsgi_request)
    assert [message.level for message in queued] == [messages.SUCCESS]


def test_a_blurb_over_the_limit_answers_422_and_stores_nothing(signed_in):
    client, user = signed_in

    response = client.post(
        _edit_about_url(), {"blurb": "x" * 1001}, headers={"HX-Request": "true"}
    )

    assert response.status_code == 422
    assert PublicProfile.objects.get(user=user).blurb == ""


HTMX = {"HX-Request": "true"}


def _edit_links_url() -> str:
    return f"{section_url()}/__panels/links/__actions/edit_links"


def test_saving_links_stores_full_addresses_and_queues_a_message(signed_in):
    client, user = signed_in

    response = client.post(
        _edit_links_url(), {"github_url": "github.com/ada"}, headers=HTMX
    )

    assert response.status_code == 200
    assert PublicProfile.objects.get(user=user).github_url == "https://github.com/ada"
    assert LINKS_CHANGED in response["HX-Trigger"]
    queued = messages.get_messages(response.wsgi_request)
    assert [message.level for message in queued] == [messages.SUCCESS]


def test_one_refused_link_answers_422_and_stores_none(signed_in):
    client, user = signed_in

    response = client.post(
        _edit_links_url(),
        {
            "github_url": "github.com/ada",
            "linkedin_url": "linkedin.com.evil.example/in/ada",
        },
        headers=HTMX,
    )

    profile = PublicProfile.objects.get(user=user)
    assert response.status_code == 422
    assert (profile.github_url, profile.linkedin_url) == ("", "")


def _action_url(name: str) -> str:
    return f"{section_url()}/__panels/link_and_visibility/__actions/{name}"


def _dialog(content: bytes) -> lxml.html.HtmlElement:
    return lxml.html.fromstring(content)


def _value(dialog: lxml.html.HtmlElement, name: str) -> str:
    (field,) = dialog.xpath(".//input[@name=$name]", name=name)
    return str(field.get("value", ""))


def _open_switch_on(client: Client) -> lxml.html.HtmlElement:
    return _dialog(client.get(_action_url("switch_on"), headers=HTMX).content)


def _switch_on(client: Client, handle: str, digest: str | None = None):
    if digest is None:
        digest = _value(_open_switch_on(client), "consent_digest")
    return client.post(
        _action_url("switch_on"),
        {"handle": handle, "consent_digest": digest},
        headers=HTMX,
    )


def _assert_nothing_published(user: User) -> None:
    assert not PublicProfile.objects.get(user=user).is_on
    assert not PublicProfileConsent.objects.exists()


def _consent_paragraphs(dialog: lxml.html.HtmlElement) -> list[str]:
    return [
        paragraph.text_content().strip()
        for paragraph in dialog.xpath(".//*[@data-testid='consent-text']/p")
    ]


def test_switching_on_lowers_capitals_and_stores_the_text_the_dialog_showed(
    signed_in,
):
    client, user = signed_in
    shown = _consent_paragraphs(_open_switch_on(client))

    response = _switch_on(client, "Ada-Lovelace")

    profile = PublicProfile.objects.get(user=user)
    assert response.status_code == 204
    assert PUBLICATION_CHANGED in response["HX-Trigger"]
    assert profile.is_on
    assert profile.handles.get().handle == "ada-lovelace"
    assert profile.consents.get().text == "\n\n".join(shown)


@pytest.mark.parametrize("handle", ["jane-smith", "admin"])
def test_a_handle_that_is_taken_or_reserved_is_refused(signed_in, handle):
    client, user = signed_in
    ProfileHandleFactory(handle="jane-smith")

    response = _switch_on(client, handle)

    assert response.status_code == 422
    assert response.context["form"].has_error("handle", "handle_unavailable")
    assert not PublicProfile.objects.get(user=user).handles.exists()
    _assert_nothing_published(user)


def test_a_badly_formed_handle_is_refused_and_keeps_what_was_typed(signed_in):
    client, user = signed_in

    response = _switch_on(client, "-thandi--m")

    assert response.status_code == 422
    assert response.context["form"].has_error("handle", "handle_format")
    assert _value(_dialog(response.content), "handle") == "-thandi--m"
    _assert_nothing_published(user)


def test_a_handle_taken_between_the_check_and_the_save_is_a_field_error(
    signed_in, monkeypatch
):
    client, user = signed_in
    other = ProfileHandleFactory()
    monkeypatch.setattr(
        "freedom_ls.public_profiles.forms.is_available", lambda profile, handle: True
    )

    response = _switch_on(client, other.handle)

    assert response.status_code == 422
    assert response.context["form"].has_error("handle", "handle_unavailable")
    _assert_nothing_published(user)


def test_the_dialog_opens_with_a_suggested_handle_when_there_is_none(signed_in):
    client, _ = signed_in

    assert _value(_open_switch_on(client), "handle") == "ada-lovelace"


def test_the_dialog_opens_with_the_current_handle(signed_in):
    client, user = signed_in
    ProfileHandleFactory(
        profile=PublicProfile.objects.get(user=user), handle="countess"
    )

    assert _value(_open_switch_on(client), "handle") == "countess"


def test_an_owner_with_no_name_is_refused_on_opening_and_on_posting(signed_in):
    client, user = signed_in
    User.objects.filter(pk=user.pk).update(first_name="", last_name="")

    opened = client.get(_action_url("switch_on"), headers=HTMX)
    posted = _switch_on(client, "ada", digest="anything")

    assert (opened.status_code, posted.status_code) == (422, 422)
    assert PUBLICATION_CHANGED in opened.headers.get("HX-Trigger", "")
    assert PUBLICATION_CHANGED in posted.headers.get("HX-Trigger", "")
    assert not _dialog(posted.content).xpath(".//input[@name='handle']")
    _assert_nothing_published(user)


def test_a_stale_submit_on_a_page_that_is_on_is_refused(signed_in):
    client, user = signed_in
    _switch_on(client, "ada")

    response = _switch_on(client, "other")

    assert response.status_code == 422
    assert PUBLICATION_CHANGED in response.headers.get("HX-Trigger", "")
    assert not _dialog(response.content).xpath(".//input[@name='handle']")
    assert PublicProfile.objects.get(user=user).handles.get().handle == "ada"
    assert PublicProfileConsent.objects.count() == 1


def test_an_outdated_consent_text_is_refused_until_the_new_one_is_accepted(
    signed_in,
):
    client, user = signed_in
    old_digest = _value(_open_switch_on(client), "consent_digest")
    SitePublicProfileConfig.objects.update(display_name="Talent Database")

    refused = _switch_on(client, "ada", digest=old_digest)

    assert refused.status_code == 422
    assert refused.context["form"].has_error("__all__", "consent_text_changed")
    _assert_nothing_published(user)

    new_digest = _value(_dialog(refused.content), "consent_digest")
    accepted = _switch_on(client, "ada", digest=new_digest)

    assert new_digest != old_digest
    assert accepted.status_code == 204
    assert "Talent Database" in PublicProfileConsent.objects.get().text


def test_the_dialog_uses_the_sites_name_for_the_feature(signed_in):
    client, _ = signed_in
    SitePublicProfileConfig.objects.update(display_name="Talent Database")

    content = client.get(_action_url("switch_on"), headers=HTMX).content.decode()

    default = SitePublicProfileConfig._meta.get_field("display_name").default
    assert "Talent Database" in content
    assert default not in content


def test_switching_off_takes_the_page_down_at_once_and_queues_a_message(signed_in):
    client, user = signed_in
    _switch_on(client, "ada")
    page = reverse("public_profiles:profile", kwargs={"handle": "ada"})
    assert client.get(page).status_code == 200

    response = client.post(_action_url("switch_off"), headers=HTMX)

    assert response.status_code == 200
    assert response["HX-Reswap"] == "none"
    assert PUBLICATION_CHANGED in response["HX-Trigger"]
    queued = messages.get_messages(response.wsgi_request)
    assert [message.level for message in queued] == [messages.SUCCESS]
    assert not PublicProfile.objects.get(user=user).is_on
    assert client.get(page).status_code == 404


def _change_link(client: Client, handle: str):
    return client.post(_action_url("change_link"), {"handle": handle}, headers=HTMX)


def _page(handle: str) -> str:
    return reverse("public_profiles:profile", kwargs={"handle": handle})


def _current_handle(user: User) -> str:
    return PublicProfile.objects.get(user=user).handles.get(is_current=True).handle


def test_the_change_link_dialog_opens_with_the_current_handle(signed_in):
    client, _ = signed_in
    _switch_on(client, "ada")

    dialog = _dialog(client.get(_action_url("change_link"), headers=HTMX).content)

    assert _value(dialog, "handle") == "ada"
    assert dialog.xpath(".//input[@name='handle'][@autofocus]")


def test_changing_the_link_moves_the_page_to_the_new_address(signed_in):
    client, _ = signed_in
    _switch_on(client, "ada")

    response = _change_link(client, "Countess")

    assert response.status_code == 204
    assert PUBLICATION_CHANGED in response["HX-Trigger"]
    assert client.get(_page("ada")).status_code == 404
    assert client.get(_page("countess")).status_code == 200


def test_a_replaced_handle_stays_refused_to_another_learner(signed_in):
    client, _ = signed_in
    _switch_on(client, "ada")
    _change_link(client, "countess")
    other = signed_in_learner(client)
    client.get(section_url())

    response = _switch_on(client, "ada")

    assert response.status_code == 422
    assert response.context["form"].has_error("handle", "handle_unavailable")
    assert not PublicProfile.objects.get(user=other).is_on


def test_a_badly_formed_new_handle_is_refused_and_keeps_what_was_typed(signed_in):
    client, user = signed_in
    _switch_on(client, "ada")

    response = _change_link(client, "tm")

    assert response.status_code == 422
    assert response.context["form"].has_error("handle", "handle_format")
    assert _value(_dialog(response.content), "handle") == "tm"
    assert _current_handle(user) == "ada"


def test_a_new_handle_taken_between_the_check_and_the_save_is_a_field_error(
    signed_in, monkeypatch
):
    client, user = signed_in
    _switch_on(client, "ada")
    other = ProfileHandleFactory()
    monkeypatch.setattr(
        "freedom_ls.public_profiles.forms.is_available", lambda profile, handle: True
    )

    response = _change_link(client, other.handle)

    assert response.status_code == 422
    assert response.context["form"].has_error("handle", "handle_unavailable")
    assert _current_handle(user) == "ada"


def test_a_link_change_on_a_page_that_is_off_is_refused(signed_in):
    client, user = signed_in
    _switch_on(client, "ada")
    client.post(_action_url("switch_off"), headers=HTMX)

    response = _change_link(client, "countess")

    assert response.status_code == 422
    assert PUBLICATION_CHANGED in response.headers.get("HX-Trigger", "")
    assert not _dialog(response.content).xpath(".//input[@name='handle']")
    assert _current_handle(user) == "ada"


def _edit_place_url() -> str:
    return f"{section_url()}/__panels/place/__actions/edit_place"


def _chosen_country(client: Client, **headers: str) -> str:
    response = client.get(_edit_place_url(), headers={**HTMX, **headers})
    page = lxml.html.fromstring(response.content)
    (select,) = page.xpath(".//select[@name='country']")
    selected = select.xpath(".//option[@selected]/@value")
    return str(selected[0]) if selected else ""


@pytest.mark.parametrize(
    ("proxy_country", "accept_language", "expected"),
    [
        ("NA", "en-ZA", "NA"),
        ("", "en-ZA", "ZA"),
        # A proxy code that is not on offer gives way to the browser's.
        ("QQ", "en-ZA", "ZA"),
        ("", "en", ""),
    ],
)
def test_the_place_dialog_guesses_a_country_and_stores_nothing(
    signed_in, settings, proxy_country, accept_language, expected
):
    client, user = signed_in
    settings.VISITOR_COUNTRY_HEADER = "X-Test-Country"

    chosen = _chosen_country(
        client,
        **{"X-Test-Country": proxy_country, "Accept-Language": accept_language},
    )

    assert chosen == expected
    assert PublicProfile.objects.get(user=user).country == ""


def test_the_place_dialog_keeps_a_saved_country_over_any_guess(signed_in):
    client, user = signed_in
    PublicProfile.objects.filter(user=user).update(country="KE")

    assert _chosen_country(client, **{"Accept-Language": "en-ZA"}) == "KE"


def test_saving_a_place_stores_it(signed_in):
    client, user = signed_in

    response = client.post(
        _edit_place_url(),
        {"country": "ZA", "willing_to_move": "on"},
        headers=HTMX,
    )

    profile = PublicProfile.objects.get(user=user)
    assert response.status_code == 204
    assert (profile.country, profile.willing_to_move) == ("ZA", True)
    assert PLACE_CHANGED in response["HX-Trigger"]


def test_a_country_that_is_not_on_offer_is_refused(signed_in):
    client, user = signed_in

    response = client.post(_edit_place_url(), {"country": "QQ"}, headers=HTMX)

    assert response.status_code == 422
    assert PublicProfile.objects.get(user=user).country == ""


def _search_cities(client: Client, **query: str) -> lxml.html.HtmlElement:
    response = client.get(_edit_place_url(), {"city__search": "Spring", **query})
    assert response.status_code == 200
    return lxml.html.fromstring(response.content)


def _option_values(options: lxml.html.HtmlElement) -> list[str]:
    return [str(value) for value in options.xpath(".//*[@role='option']/@data-value")]


def test_a_city_search_finds_only_cities_of_the_chosen_country(signed_in):
    client, _ = signed_in
    here = CityFactory(name="Springs", country_code="ZA")
    CityFactory(name="Springfield", country_code="US")

    found = _option_values(_search_cities(client, country="ZA"))

    assert found == [str(here.pk)]


def test_a_city_search_with_no_country_chosen_finds_nothing(signed_in):
    client, _ = signed_in
    CityFactory(name="Springs", country_code="ZA")

    options = _search_cities(client, country="")

    assert _option_values(options) == []
    assert "Choose a country first." in options.text_content()


def test_changing_the_country_clears_the_province_and_city_and_keeps_the_rest(
    signed_in,
):
    client, user = signed_in
    city = CityFactory(region="Western Cape", country_code="ZA")
    PublicProfile.objects.filter(user=user).update(
        country="ZA", region="Western Cape", city=city
    )

    response = client.get(
        _edit_place_url(),
        {
            "country": "NA",
            "region": "Western Cape",
            "city": str(city.pk),
            "willing_to_move": "on",
        },
        headers={**HTMX, "HX-Trigger-Name": "country"},
    )

    dialog = _dialog(response.content)
    assert dialog.xpath(".//select[@name='country']/option[@selected]/@value") == ["NA"]
    assert dialog.xpath(".//select[@name='region']/option[@selected]/@value") == [""]
    assert _value(dialog, "city") == ""
    assert dialog.xpath(".//input[@name='willing_to_move']/@checked")


def test_changing_the_province_clears_a_city_outside_it(signed_in):
    client, _ = signed_in
    CityFactory(region="Free State")
    city = CityFactory(region="Western Cape")

    response = client.get(
        _edit_place_url(),
        {"country": "ZA", "region": "Free State", "city": str(city.pk)},
        headers={**HTMX, "HX-Trigger-Name": "region"},
    )

    dialog = _dialog(response.content)
    assert dialog.xpath(".//select[@name='region']/option[@selected]/@value") == [
        "Free State"
    ]
    assert _value(dialog, "city") == ""


def test_the_refresh_button_clears_a_city_of_another_country(signed_in):
    client, _ = signed_in
    city = CityFactory(country_code="ZA")

    response = client.post(
        _edit_place_url(),
        {"country": "NA", "city": str(city.pk), REFRESH_SUBMIT_NAME: ""},
        headers=HTMX,
    )

    dialog = _dialog(response.content)
    assert _value(dialog, "city") == ""


def test_saving_a_city_of_another_country_is_refused(signed_in):
    client, user = signed_in
    city = CityFactory(country_code="ZA")

    response = client.post(
        _edit_place_url(), {"country": "NA", "city": str(city.pk)}, headers=HTMX
    )

    assert response.status_code == 422
    assert PublicProfile.objects.get(user=user).city is None


def test_saving_a_city_stores_it(signed_in):
    client, user = signed_in
    city = CityFactory(country_code="ZA")

    response = client.post(
        _edit_place_url(), {"country": "ZA", "city": str(city.pk)}, headers=HTMX
    )

    assert response.status_code == 204
    assert PublicProfile.objects.get(user=user).city == city
