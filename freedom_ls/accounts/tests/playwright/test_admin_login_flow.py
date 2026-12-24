"""Browser flow for the Django admin: the login page's password toggle, then the
user change page's password row below the lg breakpoint.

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
from freedom_ls.conftest import reverse_url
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


def _check_the_login_toggle_reveals_the_password(
    page: Page, live_server: LiveServer
) -> None:
    page.goto(reverse_url(live_server, "admin:login"))
    password = page.locator("input[name='password']")
    password.fill("typed-secret")  # pragma: allowlist secret

    page.get_by_title("Toggle password visibility").click()

    expect(password, "login: password not shown").to_have_attribute("type", "text")
    expect(password, "login: value lost").to_have_value(
        "typed-secret"  # pragma: allowlist secret
    )


def _check_the_reset_button_stays_inside_its_card(page: Page, width: int) -> None:
    """The summary and the button share a non-shrinking flex row, so on a phone or
    tablet the row once outgrew its column and the card clipped the button."""
    page.set_viewport_size({"width": width, "height": 900})
    expect(
        page.get_by_role("link", name="Reset password"),
        f"{width} wide: no Reset password button",
    ).to_be_visible()
    box = page.evaluate(_BUTTON_FITS_CARD_JS)
    assert box["left"] >= box["cardLeft"], f"{width} wide: cut off on the left: {box}"
    assert box["right"] <= box["cardRight"] + 1, (
        f"{width} wide: cut off on the right: {box}"
    )
    assert box["right"] <= box["viewport"], f"{width} wide: off screen: {box}"


def test_an_admin_checks_their_password_and_reaches_the_reset_button_on_small_screens(
    page: Page, live_server: LiveServer, admin_user: User
) -> None:
    _check_the_login_toggle_reveals_the_password(page, live_server)

    sign_in(page, live_server, admin_user)
    change_url = reverse("admin:freedom_ls_accounts_user_change", args=[admin_user.pk])
    page.goto(f"{live_server.url}{change_url}")
    for width in (390, 768):
        _check_the_reset_button_stays_inside_its_card(page, width)
