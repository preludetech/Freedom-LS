"""The user change page's password row below the lg breakpoint.

Unfold renders the password hash summary and the Reset password button in one
flex row. Without a rule letting the summary shrink, the row is wider than the
column and the card's overflow clipping hides the button.
"""

from __future__ import annotations

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.tests.playwright_fixtures import sign_in

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_BUTTON_FITS_CARD_JS = """
() => {
    const button = Array.from(document.querySelectorAll("a"))
        .find((a) => a.textContent.trim() === "Reset password");
    const rect = button.getBoundingClientRect();
    let card = button.parentElement;
    while (card && getComputedStyle(card).overflowX === "visible") {
        card = card.parentElement;
    }
    const bounds = card.getBoundingClientRect();
    return {
        left: rect.left, right: rect.right,
        cardLeft: bounds.left, cardRight: bounds.right,
        viewport: window.innerWidth,
    };
}
"""


@pytest.fixture
def admin_user(db: None, live_server_site: Site, mock_site_context: Site) -> User:
    """A fresh, email-verified superuser."""
    user: User = UserFactory(superuser=True)
    EmailAddress.objects.get_or_create(
        user=user,
        email=user.email,
        defaults={"verified": True, "primary": True},
    )
    return user


@pytest.mark.parametrize("width", [390, 768])
def test_reset_password_button_stays_inside_card_below_lg(
    live_server: LiveServer, page: Page, admin_user: User, width: int
) -> None:
    """The Reset password button was pushed off the card by the hash summary.

    The summary and the button share a non-shrinking flex row, so on a phone or
    tablet the row outgrew its column and the card clipped the button.
    """
    page.set_viewport_size({"width": width, "height": 900})
    sign_in(page, live_server, admin_user)

    page.goto(
        f"{live_server.url}"
        f"{reverse('admin:freedom_ls_accounts_user_change', args=[admin_user.pk])}"
    )

    expect(page.get_by_role("link", name="Reset password")).to_be_visible()
    box = page.evaluate(_BUTTON_FITS_CARD_JS)
    assert box["left"] >= box["cardLeft"]
    assert box["right"] <= box["cardRight"] + 1
    assert box["right"] <= box["viewport"]
