"""A superuser reviewing course progress in the admin, then force deleting a learner.

What the flow checks exists only in a browser: the page's own scripts, layout on a
phone, and computed style.

- Unfold's numeric range filter script reads the range inputs of every slider
  filter. With no course progress rows there are none, so the filter's
  "Not enough data." message must not make that script throw.
- Unfold renders the changelist as a table inside its own horizontally scrolling
  wrapper. A cell value wraps only between words, never mid-word, and a table
  wider than the phone scrolls inside the wrapper rather than widening the page.
  A blanket ``overflow-wrap: anywhere`` on the cells collapses each column to one
  character wide.
- Unfold's stylesheet is prebuilt and ships no ``group-open:rotate-180`` utility,
  so the chevron of an opened row on the force delete page needs its own rule to
  turn.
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
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import no_console_errors

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_PHONE_VIEWPORT = {"width": 375, "height": 812}
_DESKTOP_VIEWPORT = {"width": 1280, "height": 720}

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

_CHEVRON_TRANSFORM_JS = """
(row) => getComputedStyle(row.querySelector("summary svg")).transform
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


def _changelist_url(live_server: LiveServer) -> str:
    path = reverse("admin:freedom_ls_learner_progress_courseprogress_changelist")
    return f"{live_server.url}{path}"


def _check_empty_changelist_runs_no_script_errors(
    page: Page, live_server: LiveServer
) -> None:
    assert not CourseProgress.objects.exists(), "empty changelist: rows already exist"

    with no_console_errors(page):
        page.goto(_changelist_url(live_server))
        expect(
            page.get_by_text("Not enough data."),
            "empty changelist: no 'Not enough data.' message",
        ).to_be_attached()


def _check_phone_changelist_keeps_words_whole(
    page: Page, live_server: LiveServer, learner_user: User
) -> None:
    # With transaction=True the on_commit signal receivers run, so registering
    # the learner creates the CourseProgress row the changelist lists.
    LearnerCourseRegistrationFactory(
        learner=LearnerFactory(user=learner_user),
        course=CourseFactory(title="Functionality and Standardisation Fundamentals"),
    )
    page.set_viewport_size(_PHONE_VIEWPORT)
    page.goto(_changelist_url(live_server))

    expect(
        page.locator("#result_list td").first, "phone changelist: no visible cell"
    ).to_be_visible()
    assert page.evaluate(_BROKEN_WORDS_JS) == [], "phone changelist: mid-word breaks"
    assert page.evaluate(_PAGE_OVERFLOW_JS) <= 0, "phone changelist: page overflows"


def _check_opening_a_force_delete_row_turns_its_chevron(
    page: Page, live_server: LiveServer, target: User
) -> None:
    page.set_viewport_size(_DESKTOP_VIEWPORT)
    page.goto(
        f"{live_server.url}{reverse('admin:freedom_ls_accounts_user_force_delete')}"
        f"?ids={target.pk}"
    )

    row = page.locator("#what-will-be-deleted details").first
    expect(row, "force delete: no row to open").to_be_visible()
    assert row.evaluate(_CHEVRON_TRANSFORM_JS) == "none", (
        "force delete: closed chevron is turned"
    )

    row.locator("summary").click()

    expect(row, "force delete: row did not open").to_have_attribute("open", "")
    assert row.evaluate(_CHEVRON_TRANSFORM_JS) != "none", (
        "force delete: open chevron did not turn"
    )


def test_staff_review_course_progress_and_force_delete_in_the_admin(
    live_server: LiveServer, page: Page, admin_user: User
) -> None:
    """The progress changelist, empty then on a phone, and the force delete page."""
    learner_user: User = UserFactory(email="a.rather.long.learner.address@example.com")
    sign_in(page, live_server, admin_user)

    # First: it needs the changelist with no rows.
    _check_empty_changelist_runs_no_script_errors(page, live_server)
    _check_phone_changelist_keeps_words_whole(page, live_server, learner_user)
    _check_opening_a_force_delete_row_turns_its_chevron(page, live_server, learner_user)
