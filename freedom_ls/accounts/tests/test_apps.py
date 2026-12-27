"""The parts `accounts` contributes to the page shell, as `_base.html` renders them."""

from __future__ import annotations

import re

import pytest
from allauth.core.context import request_context

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory


def _render(
    template_name: str,
    user: AbstractBaseUser | AnonymousUser,
    next_url: str = "",
) -> str:
    request = RequestFactory().get("/", {"next": next_url} if next_url else {})
    request.user = user
    with request_context(request):
        return render_to_string(template_name, request=request)


@pytest.mark.django_db
def test_body_names_the_token_url(mock_site_context) -> None:
    body = _render("_base.html", UserFactory())

    assert f'data-csrf-token-url="{reverse("accounts:csrf_token")}"' in body


@pytest.mark.django_db
def test_footer_holds_the_legal_links(mock_site_context) -> None:
    body = _render("_base.html", AnonymousUser())

    footer = re.search(r"<footer.*?</footer>", body, re.DOTALL)
    assert footer is not None
    terms_url = reverse("accounts:legal_doc", kwargs={"doc_type": "terms"})
    privacy_url = reverse("accounts:legal_doc", kwargs={"doc_type": "privacy"})
    assert f'href="{terms_url}"' in footer.group(0)
    assert f'href="{privacy_url}"' in footer.group(0)
    assert footer.group(0).index(terms_url) < footer.group(0).index(privacy_url)


@pytest.mark.django_db
def test_user_menu_links_the_account_area(mock_site_context) -> None:
    menu = _render("partials/header_bar_user_menu.html", UserFactory())

    assert f'href="{reverse("accounts:account_profile")}"' in menu


@pytest.mark.django_db
class TestAnonymousHeader:
    """The header renders for logged-out visitors too."""

    def test_offers_the_login_prompt_instead_of_the_user_menu(self, mock_site_context):
        rendered = _render("partials/header_bar.html", AnonymousUser())

        assert f'href="{reverse("account_login")}"' in rendered

    def test_login_and_signup_buttons_carry_the_pending_next(
        self, mock_site_context, settings
    ):
        settings.ALLOW_SIGN_UPS = True

        rendered = _render(
            "partials/header_bar.html", AnonymousUser(), next_url="/some/path/"
        )

        assert f'href="{reverse("account_login")}?next=%2Fsome%2Fpath%2F"' in rendered
        assert f'href="{reverse("account_signup")}?next=%2Fsome%2Fpath%2F"' in rendered
