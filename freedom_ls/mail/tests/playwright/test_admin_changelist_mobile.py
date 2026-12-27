"""The outbound email admin changelist on a phone.

Unfold renders the changelist as a table inside a horizontally scrolling
wrapper. A long subject or last error must not be clipped by its cell, and a
recipient address must stay on one line. Both are layout facts only a real
browser can settle.
"""

from __future__ import annotations

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.urls import reverse

from freedom_ls.mail.factories import OutboundEmailFactory
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.users import create_user_on

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_CLIPPED_CELLS_JS = """
() => Array.from(document.querySelectorAll("#result_list td, #result_list th"))
    .filter((cell) => cell.scrollHeight > cell.clientHeight)
    .map((cell) => cell.textContent.trim())
"""

_LINE_COUNT_JS = """(el) => {
    const range = document.createRange();
    range.selectNodeContents(el);
    return new Set(
        Array.from(range.getClientRects()).map((r) => Math.round(r.top))
    ).size;
}"""


@pytest.fixture
def admin_user(
    db: None, live_server_site: Site, current_site: Site
) -> AbstractBaseUser:
    """A fresh, email-verified superuser."""
    user = create_user_on(current_site, is_staff=True, is_superuser=True)
    EmailAddress.objects.get_or_create(
        user=user,
        email=user.email,
        defaults={"verified": True, "primary": True},
    )
    return user


def _assert_no_cell_clips_a_long_value(page: Page) -> None:
    """On a phone each card grows to fit a long subject, recipient or last error."""
    page.set_viewport_size({"width": 375, "height": 812})
    expect(
        page.get_by_text("smtplib.SMTPServerDisconnected", exact=False),
        "phone cards at 375: the last error is shown",
    ).to_be_visible()
    assert page.evaluate(_CLIPPED_CELLS_JS) == [], "phone cards at 375: clipped cells"


def _assert_hyphenated_address_stays_on_one_line(page: Page) -> None:
    """A recipient address used to wrap at its hyphen below lg, leaving "qa-" alone.

    A hyphen is a line-break opportunity, so a narrow Recipients cell split the
    address there. The address stays whole and the table scrolls inside its card.
    """
    cell = page.locator("#result_list .field-recipients_display").filter(
        has_text="qa-render@example.test"
    )
    for width in (390, 768):
        where = f"hyphenated address at {width}"
        page.set_viewport_size({"width": width, "height": 812})
        expect(cell, f"{where}: the cell is shown").to_be_visible()
        # Row height follows the tallest cell, so count the address's own lines.
        line_count = cell.evaluate(_LINE_COUNT_JS)
        assert line_count == 1, f"{where}: the address wraps"
        overflow = page.evaluate(
            "document.documentElement.scrollWidth - window.innerWidth"
        )
        assert overflow <= 0, f"{where}: the page scrolls sideways by {overflow}px"


def test_staff_read_the_outbound_email_list_on_small_screens(
    live_server: LiveServer, page: Page, admin_user: AbstractBaseUser
) -> None:
    OutboundEmailFactory(
        failed=True,
        subject="A subject long enough to wrap onto a second line on a phone",
        recipients=["a.rather.long.recipient.address@example.test"],
        last_error="smtplib.SMTPServerDisconnected: " + "connection dropped " * 10,
    )
    OutboundEmailFactory(recipients=["qa-render@example.test"])
    page.set_viewport_size({"width": 375, "height": 812})
    sign_in(page, live_server, admin_user)
    page.goto(
        f"{live_server.url}{reverse('admin:freedom_ls_mail_outboundemail_changelist')}"
    )

    _assert_no_cell_clips_a_long_value(page)
    _assert_hyphenated_address_stays_on_one_line(page)
