"""The outbound email admin changelist on a phone.

Unfold renders the changelist as a table inside a horizontally scrolling
wrapper. A long subject or last error must not be clipped by its cell. Whether
a cell clips is a layout fact only a real browser can settle.
"""

from __future__ import annotations

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.mail.factories import OutboundEmailFactory
from freedom_ls.tests.playwright_fixtures import sign_in

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_CLIPPED_CELLS_JS = """
() => Array.from(document.querySelectorAll("#result_list td, #result_list th"))
    .filter((cell) => cell.scrollHeight > cell.clientHeight)
    .map((cell) => cell.textContent.trim())
"""


@pytest.fixture
def admin_user(
    db: None, live_server_site: Site, mock_site_context: Site
) -> AbstractBaseUser:
    """A fresh, email-verified superuser."""
    user: AbstractBaseUser = UserFactory(superuser=True)
    EmailAddress.objects.get_or_create(
        user=user,
        email=user.email,
        defaults={"verified": True, "primary": True},
    )
    return user


def test_changelist_card_cells_grow_to_fit_a_long_last_error(
    live_server: LiveServer, page: Page, admin_user: AbstractBaseUser
) -> None:
    OutboundEmailFactory(
        failed=True,
        subject="A subject long enough to wrap onto a second line on a phone",
        recipients=["a.rather.long.recipient.address@example.test"],
        last_error="smtplib.SMTPServerDisconnected: " + "connection dropped " * 10,
    )
    page.set_viewport_size({"width": 375, "height": 812})
    sign_in(page, live_server, admin_user)

    page.goto(
        f"{live_server.url}{reverse('admin:freedom_ls_mail_outboundemail_changelist')}"
    )

    expect(
        page.get_by_text("smtplib.SMTPServerDisconnected", exact=False)
    ).to_be_visible()
    assert page.evaluate(_CLIPPED_CELLS_JS) == []


@pytest.mark.parametrize("width", [390, 768])
def test_changelist_keeps_a_hyphenated_recipient_address_on_one_line(
    live_server: LiveServer, page: Page, admin_user: AbstractBaseUser, width: int
) -> None:
    """A recipient address used to wrap at its hyphen below lg, leaving "qa-" alone.

    A hyphen is a line-break opportunity, so a narrow Recipients cell split the
    address there. The address stays whole and the table scrolls inside its card.
    """
    OutboundEmailFactory(recipients=["qa-render@example.test"])
    page.set_viewport_size({"width": width, "height": 812})
    sign_in(page, live_server, admin_user)

    page.goto(
        f"{live_server.url}{reverse('admin:freedom_ls_mail_outboundemail_changelist')}"
    )

    cell = page.locator("#result_list .field-recipients_display").first
    expect(cell).to_be_visible()
    # Row height follows the tallest cell, so count the address's own lines.
    line_count = cell.evaluate(
        """(el) => {
            const range = document.createRange();
            range.selectNodeContents(el);
            return new Set(
                Array.from(range.getClientRects()).map((r) => Math.round(r.top))
            ).size;
        }"""
    )
    assert line_count == 1
    assert (
        page.evaluate("document.documentElement.scrollWidth - window.innerWidth") <= 0
    )
