"""What the section's panels show."""

from typing import cast

import lxml.html
import pytest

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.models import User
from freedom_ls.public_profiles.factories import (
    ProfileHandleFactory,
    PublicProfileFactory,
    SitePublicProfileConfigFactory,
)
from freedom_ls.public_profiles.models import PublicProfile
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
    return cast(list[str], panel.xpath(".//input[@readonly]/@value"))


def test_a_page_that_is_off_offers_switching_on_and_shows_no_link(signed_in, client):
    _profile(signed_in, is_on=False)

    panel = _panel(client)

    assert _state(panel) == "muted"
    assert _link_values(panel) == []
    assert _triggers(panel, "switch_on")
    assert not _triggers(panel, "switch_off")
    assert not _triggers(panel, "change_link")


def test_a_page_that_is_on_shows_its_full_link(signed_in, client):
    _profile(signed_in, is_on=True)

    panel = _panel(client)

    path = reverse("public_profiles:profile", kwargs={"handle": "ada"})
    assert _state(panel) == "success"
    assert _link_values(panel) == [f"http://testserver{path}"]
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
