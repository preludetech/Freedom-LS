"""Tests for the header user menu partial.

Rendering through render_to_string(request=...) runs the real context
processors, so these tests also cover the settings wiring.
"""

from __future__ import annotations

from html.parser import HTMLParser

import pytest
from allauth.core.context import request_context

from django.contrib.auth.models import AbstractBaseUser
from django.core.files.base import ContentFile
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.urls import reverse

from freedom_ls.tests.users import create_user_on


class _ImageCollector(HTMLParser):
    """Collects the attributes of every `<img data-profile-picture>` it sees."""

    def __init__(self) -> None:
        super().__init__()
        self.images: list[dict[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "img" and any(name == "data-profile-picture" for name, _ in attrs):
            self.images.append(dict(attrs))


def _render_menu(user: AbstractBaseUser) -> str:
    request = RequestFactory().get("/")
    request.user = user
    return render_to_string("partials/header_bar_user_menu.html", request=request)


def _render_header(user: AbstractBaseUser) -> str:
    request = RequestFactory().get("/")
    request.user = user
    with request_context(request):
        return render_to_string("partials/header_bar.html", request=request)


def _link_to(url_name: str) -> str:
    return f'href="{reverse(url_name)}"'


@pytest.mark.django_db
class TestAdminPanelLink:
    """Still staff-only. Handing /admin/ to an educator who merely holds an
    organisation role would be a privilege escalation."""

    def test_shown_to_a_staff_user(self, current_site):
        user = create_user_on(current_site, is_staff=True)

        assert _link_to("admin:index") in _render_menu(user)


@pytest.mark.django_db
class TestProfilePicture:
    def test_a_user_with_a_picture_gets_the_image_over_the_initials(self, current_site):
        user = create_user_on(current_site)
        user.first_name, user.last_name = "Mary", "Jane"
        user.profile_picture.save("mary.webp", ContentFile(b"picture"))

        rendered = _render_menu(user)
        parser = _ImageCollector()
        parser.feed(rendered)

        assert len(parser.images) == 1
        image = parser.images[0]
        assert image["src"] == user.profile_picture_url
        assert image["alt"] == ""
        assert image["width"] == "40"
        assert image["height"] == "40"
        assert "MJ" in rendered


@pytest.mark.django_db
class TestPlainUserMenu:
    def test_the_menu_is_named_by_hidden_text(self, current_site):
        user = create_user_on(current_site)
        user.first_name, user.last_name = "Ada", "Lovelace"

        rendered = _render_menu(user)

        trigger = rendered.split("<button", 1)[1].split(">", 1)[0]
        assert "aria-label" not in trigger
        assert "Open user menu for Ada Lovelace" in rendered
        assert "<img" not in rendered
        assert 'src="None"' not in rendered


@pytest.mark.django_db
class TestAccountMenuPanel:
    def test_the_menu_panel_is_a_manual_popover(self, current_site):
        rendered = _render_header(create_user_on(current_site))

        menu_at = rendered.index('aria-label="User menu"')
        panel_tag = rendered[:menu_at].rsplit("<div", 2)[-2]
        assert 'popover="manual"' in panel_tag
