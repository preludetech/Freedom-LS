"""Tests for the header user menu partial.

Two separate audiences share one menu: anyone who may enter the educator
interface gets the Educator Interface link, while the Admin Panel link stays
tied to is_staff. Rendering through render_to_string(request=...) runs the
real context processors, so these tests also cover the settings wiring.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

import pytest
from allauth.core.context import request_context

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_object_role

EDUCATOR_LINK_TEXT = "Educator Interface"
ADMIN_LINK_TEXT = "Admin Panel"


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


def _render_header(user: AbstractBaseUser | AnonymousUser, next_url: str = "") -> str:
    request = RequestFactory().get("/", {"next": next_url} if next_url else {})
    request.user = user
    with request_context(request):
        return render_to_string("partials/header_bar.html", request=request)


@pytest.mark.django_db
class TestEducatorInterfaceLink:
    """Shown to everyone the educator interface would let in — which is no
    longer the same set as is_staff."""

    def test_shown_to_an_educator_with_a_role_on_an_organisation(
        self, mock_site_context
    ):
        user = UserFactory()
        assign_object_role(user, OrganisationFactory(), "organisation_admin")

        rendered = _render_menu(user)

        assert EDUCATOR_LINK_TEXT in rendered
        assert f'href="{reverse("educator_interface:root")}"' in rendered

    def test_shown_to_an_educator_with_only_a_cohort_grant(self, mock_site_context):
        user = UserFactory()
        assign_object_role(user, CohortFactory(), "cohort_admin")

        assert EDUCATOR_LINK_TEXT in _render_menu(user)

    def test_shown_to_a_superuser(self, mock_site_context):
        OrganisationFactory()
        user = UserFactory(superuser=True)

        assert EDUCATOR_LINK_TEXT in _render_menu(user)

    def test_hidden_from_a_user_with_neither_role_nor_grant(self, mock_site_context):
        OrganisationFactory()
        user = UserFactory()

        assert EDUCATOR_LINK_TEXT not in _render_menu(user)


@pytest.mark.django_db
class TestAdminPanelLink:
    """Still staff-only. Handing /admin/ to an educator who merely holds an
    organisation role would be a privilege escalation."""

    def test_hidden_from_a_non_staff_educator(self, mock_site_context):
        user = UserFactory()
        assign_object_role(user, OrganisationFactory(), "organisation_admin")

        rendered = _render_menu(user)

        assert ADMIN_LINK_TEXT not in rendered
        assert 'href="/admin/"' not in rendered

    def test_shown_to_a_staff_user(self, mock_site_context):
        user = UserFactory(staff=True)

        assert ADMIN_LINK_TEXT in _render_menu(user)


@pytest.mark.django_db
class TestAnonymousHeader:
    """The header renders for logged-out visitors too."""

    def test_offers_the_login_prompt_instead_of_the_user_menu(self, mock_site_context):
        rendered = _render_header(AnonymousUser())

        assert f'href="{reverse("account_login")}"' in rendered
        assert EDUCATOR_LINK_TEXT not in rendered

    def test_login_and_signup_buttons_carry_the_pending_next(self, mock_site_context):
        rendered = _render_header(AnonymousUser(), next_url="/some/path/")

        assert 'href="/accounts/login/?next=%2Fsome%2Fpath%2F"' in rendered
        assert 'href="/accounts/signup/?next=%2Fsome%2Fpath%2F"' in rendered


@pytest.mark.django_db
class TestProfilePicture:
    def test_a_user_with_a_picture_gets_the_image_over_the_initials(
        self, mock_site_context
    ):
        user = UserFactory(
            with_profile_picture=True, first_name="Mary", last_name="Jane"
        )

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

    def test_a_user_without_a_picture_gets_no_image(self, mock_site_context):
        rendered = _render_menu(UserFactory())

        assert "<img" not in rendered
        assert 'src="None"' not in rendered


@pytest.mark.django_db
class TestAccountMenuItem:
    def test_the_item_reads_account_and_links_to_the_account_area(
        self, mock_site_context
    ):
        rendered = _render_menu(UserFactory())

        assert re.search(
            r'href="/accounts/profile/"[^>]*>\s*Account\s*<', rendered, re.DOTALL
        )
        assert "Profile" not in rendered

    def test_the_trigger_is_named_by_hidden_text_not_an_aria_label(
        self, mock_site_context
    ):
        user = UserFactory(first_name="Ada", last_name="Lovelace")

        rendered = _render_menu(user)

        trigger = rendered.split("<button", 1)[1].split(">", 1)[0]
        assert "aria-label" not in trigger
        assert "Open user menu for Ada Lovelace" in rendered


@pytest.mark.django_db
class TestAccountMenuPanel:
    def test_the_menu_panel_is_a_manual_popover(self, mock_site_context):
        rendered = _render_header(UserFactory())

        menu_at = rendered.index('aria-label="User menu"')
        panel_tag = rendered[:menu_at].rsplit("<div", 2)[-2]
        assert 'popover="manual"' in panel_tag
