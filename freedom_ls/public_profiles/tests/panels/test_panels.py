"""What the section's panels show."""

from datetime import date
from typing import cast

import lxml.html
import pytest

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.models import User
from freedom_ls.public_profiles.factories import (
    CityFactory,
    ProfileHandleFactory,
    ProfileLinkFactory,
    PublicProfileFactory,
    SitePublicProfileConfigFactory,
    WorkExperienceFactory,
)
from freedom_ls.public_profiles.models import (
    ProfileLink,
    PublicProfile,
    WorkExperience,
)
from freedom_ls.public_profiles.tests.helpers import section_url, signed_in_learner

pytestmark = pytest.mark.django_db


@pytest.fixture
def signed_in(mock_site_context, client: Client) -> User:
    SitePublicProfileConfigFactory(enabled=True)
    return signed_in_learner(client)


def _panel(client: Client) -> lxml.html.HtmlElement:
    page = lxml.html.fromstring(client.get(section_url()).content)
    (panel,) = page.xpath("//section[@data-panel='link_and_visibility']")
    return panel


def _profile(user: User, *, is_on: bool) -> PublicProfile:
    profile = cast(PublicProfile, PublicProfileFactory(user=user, is_on=is_on))
    ProfileHandleFactory(profile=profile, handle="ada")
    return profile


def _state(panel: lxml.html.HtmlElement) -> str:
    return str(
        panel.xpath("string(.//*[@data-testid='publication-state']//@data-tone)")
    )


def _triggers(panel: lxml.html.HtmlElement, action: str) -> list[lxml.html.HtmlElement]:
    found = panel.xpath(
        ".//*[contains(@hx-get, $action) or contains(@hx-post, $action)]",
        action=f"__actions/{action}",
    )
    return cast(list[lxml.html.HtmlElement], found)


def _link_values(panel: lxml.html.HtmlElement) -> list[str]:
    found = panel.xpath(".//*[@data-testid='public-link']")
    return [
        node.text_content().strip() for node in cast(list[lxml.html.HtmlElement], found)
    ]


def test_a_page_that_is_off_offers_switching_on_and_shows_no_link(signed_in, client):
    _profile(signed_in, is_on=False)

    panel = _panel(client)

    assert _state(panel) == "muted"
    assert _link_values(panel) == []
    assert _triggers(panel, "switch_on")
    assert not _triggers(panel, "switch_off")
    assert not _triggers(panel, "change_link")


def test_a_page_that_is_on_shows_its_full_link_as_text_not_in_a_box(signed_in, client):
    _profile(signed_in, is_on=True)

    panel = _panel(client)

    path = reverse("public_profiles:profile", kwargs={"handle": "ada"})
    assert _state(panel) == "success"
    assert _link_values(panel) == [f"http://testserver{path}"]
    # A box holding the address looks as if the whole of it can be typed over.
    assert not panel.xpath(".//input[not(@type='hidden')] | .//textarea")
    assert _triggers(panel, "switch_off")
    assert _triggers(panel, "change_link")
    assert not _triggers(panel, "switch_on")


def test_a_page_whose_owner_cleared_their_name_is_hidden(signed_in, client):
    _profile(signed_in, is_on=True)
    User.objects.filter(pk=signed_in.pk).update(first_name="", last_name=" ")

    panel = _panel(client)

    assert _state(panel) == "warning"
    assert _link_values(panel) == []
    assert panel.xpath(".//*[@data-testid='page-hidden']//a/@href") == [_details_url()]
    assert _triggers(panel, "switch_off")


def test_switching_on_is_disabled_for_an_owner_with_no_name(signed_in, client):
    _profile(signed_in, is_on=False)
    User.objects.filter(pk=signed_in.pk).update(first_name="", last_name="")

    panel = _panel(client)

    assert not _triggers(panel, "switch_on")
    (button,) = panel.xpath(".//button[@disabled]")
    (reason,) = panel.xpath(".//*[@id=$id]", id=button.get("aria-describedby"))
    assert reason.xpath(".//a/@href") == [_details_url()]


def _preview_comes_before_switching_on(panel: lxml.html.HtmlElement) -> bool:
    controls = cast(list[lxml.html.HtmlElement], panel.xpath(".//a[@href] | .//button"))
    (preview,) = panel.xpath(
        ".//a[@href=$href]", href=reverse("public_profiles:preview")
    )
    (switch_on,) = [
        control
        for control in controls
        if control.get("disabled") is not None
        or "__actions/switch_on" in "".join(control.values())
    ]
    return controls.index(preview) < controls.index(switch_on)


@pytest.mark.parametrize("first_name", ["Ada", ""])
def test_a_page_that_is_off_offers_a_preview_before_switching_on(
    signed_in, client, first_name
):
    _profile(signed_in, is_on=False)
    User.objects.filter(pk=signed_in.pk).update(first_name=first_name, last_name="")

    panel = _panel(client)

    assert _preview_comes_before_switching_on(panel)


def test_a_page_that_is_on_offers_no_preview(signed_in, client):
    _profile(signed_in, is_on=True)

    panel = _panel(client)

    assert not panel.xpath(".//a[@href=$href]", href=reverse("public_profiles:preview"))


def _details_url() -> str:
    return reverse(
        "accounts:account_profile", kwargs={"path_string": "personal-details"}
    )


def _experience_url(action: str) -> str:
    return f"{section_url()}/__panels/work_experience/__actions/{action}"


def _experience_panel(client: Client) -> lxml.html.HtmlElement:
    page = lxml.html.fromstring(client.get(section_url()).content)
    (panel,) = page.xpath("//section[@data-panel='work_experience']")
    return panel


def _listed(panel: lxml.html.HtmlElement) -> list[str]:
    return cast(list[str], panel.xpath(".//li[@data-entry-pk]/@data-entry-title"))


def _posted(**overrides: str) -> dict[str, str]:
    return {
        "job_title": "Farm hand",
        "organisation_name": "Mokoena Family Farm",
        "started_on_0": "1",
        "started_on_1": "2022",
        "ended_on_0": "2",
        "ended_on_1": "2025",
        "description": "Fed the goats.",
        **overrides,
    }


HTMX = {"HX-Request": "true"}


def test_an_added_work_experience_entry_is_stored_and_listed(signed_in, client):
    assert _listed(_experience_panel(client)) == []

    response = client.post(_experience_url("add_entry"), _posted(), headers=HTMX)

    assert response.status_code == 204
    entry = WorkExperience.objects.get(profile__user=signed_in)
    assert (entry.started_on, entry.ended_on) == (date(2022, 1, 1), date(2025, 2, 1))
    panel = _experience_panel(client)
    assert _listed(panel) == ["Farm hand"]
    for text in ("Mokoena Family Farm, Jan 2022 to Feb 2025", "Fed the goats."):
        assert text in panel.text_content()


def test_an_add_cannot_name_the_profile_it_goes_to(signed_in, client):
    _experience_panel(client)
    other = PublicProfileFactory()

    client.post(
        _experience_url("add_entry"), _posted(profile=str(other.pk)), headers=HTMX
    )

    assert WorkExperience.objects.get().profile.user == signed_in


def test_an_edit_replaces_the_stored_work_experience_entry(signed_in, client):
    entry = WorkExperienceFactory(profile=_profile(signed_in, is_on=False))

    response = client.post(
        f"{_experience_url('edit_entry')}?entry={entry.pk}",
        _posted(job_title="Surveyor", works_here_now="on"),
        headers=HTMX,
    )

    entry.refresh_from_db()
    assert response.status_code == 204
    assert (entry.job_title, entry.ended_on) == ("Surveyor", None)


def test_the_edit_dialog_of_a_current_job_has_the_box_ticked(signed_in, client):
    entry = WorkExperienceFactory(
        profile=_profile(signed_in, is_on=False), ended_on=None
    )

    response = client.get(f"{_experience_url('edit_entry')}?entry={entry.pk}")

    dialog = lxml.html.fromstring(response.content)
    assert dialog.xpath(".//input[@name='works_here_now']/@checked")


def test_a_self_employed_entry_is_listed_and_edited_as_self_employed(signed_in, client):
    entry = WorkExperienceFactory(
        profile=_profile(signed_in, is_on=False), organisation_name=""
    )

    panel = _experience_panel(client)
    response = client.get(f"{_experience_url('edit_entry')}?entry={entry.pk}")

    assert "Self-employed, Jan 2022 to Jun 2024" in panel.text_content()
    dialog = lxml.html.fromstring(response.content)
    assert dialog.xpath(".//input[@name='self_employed']/@checked")
    assert not dialog.xpath(".//input[@name='organisation_name']/@required")


def test_the_add_dialog_names_each_date_select(signed_in, client):
    response = client.get(_experience_url("add_entry"))

    dialog = lxml.html.fromstring(response.content)
    names = dialog.xpath(".//select/@aria-label")
    assert len(names) == len(set(names)) == 4
    assert not dialog.xpath(".//input[@name='works_here_now']/@checked")
    assert not dialog.xpath(".//input[@name='self_employed']/@checked")


def test_a_refused_date_marks_its_selects_and_stores_nothing(signed_in, client):
    response = client.post(
        _experience_url("add_entry"), _posted(ended_on_1="2019"), headers=HTMX
    )

    dialog = lxml.html.fromstring(response.content)
    assert response.status_code == 422
    assert dialog.xpath(".//select[@aria-invalid='true']/@name") == [
        "ended_on_0",
        "ended_on_1",
    ]
    assert not WorkExperience.objects.exists()


def test_a_removed_work_experience_entry_is_gone(signed_in, client):
    entry = WorkExperienceFactory(profile=_profile(signed_in, is_on=False))

    response = client.post(
        f"{_experience_url('remove_entry')}?entry={entry.pk}", headers=HTMX
    )

    # The answer carries a toast, and swaps nothing into the open dialog.
    assert response.status_code == 200
    assert response["HX-Reswap"] == "none"
    assert response.content.count(b"data-severity") == 1
    assert not WorkExperience.objects.exists()


@pytest.mark.parametrize("method", ["get", "post"])
@pytest.mark.parametrize("action", ["edit_entry", "remove_entry"])
@pytest.mark.parametrize(
    ("panel", "factory", "name_field"),
    [
        ("work_experience", WorkExperienceFactory, "job_title"),
        ("other_links", ProfileLinkFactory, "label"),
    ],
)
def test_another_learners_list_entry_is_not_found(
    signed_in, client, panel, factory, name_field, action, method
):
    theirs = factory(**{name_field: "Theirs"})
    posted = {**_posted(), "label": "Mine", "url": "example.com"}

    response = getattr(client, method)(
        f"{section_url()}/__panels/{panel}/__actions/{action}?entry={theirs.pk}",
        posted if method == "post" else None,
        headers=HTMX,
    )

    assert response.status_code == 404
    theirs.refresh_from_db()
    assert getattr(theirs, name_field) == "Theirs"
    page = lxml.html.fromstring(client.get(section_url()).content)
    (own_panel,) = page.xpath("//section[@data-panel=$panel]", panel=panel)
    assert _listed(own_panel) == []


def test_the_place_panel_shows_the_province_and_the_city_apart(signed_in, client):
    city = CityFactory(name="Graaff-Reinet", region="Eastern Cape")
    profile = _profile(signed_in, is_on=False)
    PublicProfile.objects.filter(pk=profile.pk).update(
        country="ZA", region="Eastern Cape", city=city
    )

    page = lxml.html.fromstring(client.get(section_url()).content)

    (panel,) = page.xpath("//section[@data-panel='place']")
    values = [value.text_content().strip() for value in panel.xpath(".//dd")]
    assert values[1:3] == ["Eastern Cape", "Graaff-Reinet"]


def _other_links_url(action: str) -> str:
    return f"{section_url()}/__panels/other_links/__actions/{action}"


def _other_links_panel(client: Client) -> lxml.html.HtmlElement:
    page = lxml.html.fromstring(client.get(section_url()).content)
    (panel,) = page.xpath("//section[@data-panel='other_links']")
    return panel


def test_an_added_other_link_is_listed_with_its_address(signed_in, client):
    response = client.post(
        _other_links_url("add_entry"),
        {"label": "Portfolio", "url": "example.com/portfolio"},
        headers=HTMX,
    )

    assert response.status_code == 204
    panel = _other_links_panel(client)
    assert _listed(panel) == ["Portfolio"]
    assert "https://example.com/portfolio" in panel.text_content()


def test_an_edit_replaces_the_stored_other_link(signed_in, client):
    link = ProfileLinkFactory(profile=_profile(signed_in, is_on=False))

    response = client.post(
        f"{_other_links_url('edit_entry')}?entry={link.pk}",
        {"label": "Videos", "url": "https://example.com/videos"},
        headers=HTMX,
    )

    link.refresh_from_db()
    assert response.status_code == 204
    assert (link.label, link.url) == ("Videos", "https://example.com/videos")


def test_a_removed_other_link_is_gone(signed_in, client):
    link = ProfileLinkFactory(profile=_profile(signed_in, is_on=False))

    response = client.post(
        f"{_other_links_url('remove_entry')}?entry={link.pk}", headers=HTMX
    )

    # The answer carries a toast, and swaps nothing into the open dialog.
    assert response.status_code == 200
    assert response["HX-Reswap"] == "none"
    assert response.content.count(b"data-severity") == 1
    assert not ProfileLink.objects.exists()


def test_a_script_address_is_refused_and_stores_nothing(signed_in, client):
    response = client.post(
        _other_links_url("add_entry"),
        {"label": "Portfolio", "url": "javascript:alert(1)"},
        headers=HTMX,
    )

    dialog = lxml.html.fromstring(response.content)
    assert response.status_code == 422
    assert dialog.xpath(".//input[@aria-invalid='true']/@name") == ["url"]
    assert not ProfileLink.objects.exists()
