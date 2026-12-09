"""The course progress admin changelist on a phone.

Unfold renders the changelist as a table inside its own horizontally scrolling
wrapper. A cell value wraps only between words, never mid-word, and a table
wider than the phone scrolls inside that wrapper rather than widening the page.
Computed style and layout are only available in a real browser.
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
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.tests.playwright_fixtures import sign_in

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_PHONE_VIEWPORT = {"width": 375, "height": 812}

_VALUE_OVERFLOW_WRAP_JS = """
() => Array.from(document.querySelectorAll("#result_list td, #result_list th"))
    .map((cell) => getComputedStyle(cell).overflowWrap)
"""

_PAGE_OVERFLOW_JS = """
() => document.documentElement.scrollWidth - window.innerWidth
"""

# A cell is mid-word broken when its width is below the width of its longest
# unbroken word, measured by laying that word out in a nowrap span.
_BROKEN_WORDS_JS = """
() => Array.from(document.querySelectorAll("#result_list td, #result_list th"))
    .filter((cell) => {
        const longest = cell.innerText.split(/\\s+/)
            .reduce((a, b) => (b.length > a.length ? b : a), "");
        if (!longest) return false;
        const probe = document.createElement("span");
        probe.style.cssText = "white-space: nowrap; position: absolute;";
        probe.textContent = longest;
        cell.appendChild(probe);
        const wordWidth = probe.getBoundingClientRect().width;
        cell.removeChild(probe);
        const style = getComputedStyle(cell);
        const inner = cell.clientWidth
            - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
        return inner + 1 < wordWidth;
    })
    .map((cell) => cell.innerText)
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


def test_changelist_values_do_not_break_mid_word_below_lg(
    live_server: LiveServer, page: Page, admin_user: User
) -> None:
    """Cell values used to split mid-word on a phone. They wrap between words only.

    A blanket ``overflow-wrap: anywhere`` on the cells collapsed each column to
    one character wide in the table layout, so the page fitted the screen by
    breaking every word. The table must instead scroll inside its wrapper.
    """
    page.set_viewport_size(_PHONE_VIEWPORT)
    sign_in(page, live_server, admin_user)
    # With transaction=True the on_commit signal receivers run, so registering
    # the learner creates the CourseProgress row the changelist lists.
    LearnerCourseRegistrationFactory(
        learner=LearnerFactory(
            user=UserFactory(email="a.rather.long.learner.address@example.com")
        ),
        course=CourseFactory(title="Functionality and Standardisation Fundamentals"),
    )

    page.goto(
        f"{live_server.url}"
        f"{reverse('admin:freedom_ls_learner_progress_courseprogress_changelist')}"
    )

    expect(page.locator("#result_list td").first).to_be_visible()
    assert "anywhere" not in page.evaluate(_VALUE_OVERFLOW_WRAP_JS)
    assert page.evaluate(_BROKEN_WORDS_JS) == []
    assert page.evaluate(_PAGE_OVERFLOW_JS) <= 0
