"""E2E Playwright flow for a cohort's page and its Settings tab.

The state change and headers are covered by test_actions.py. The flow proves
what only a browser shows:

- on a phone the cohort page fits the screen with controls big enough to
  touch, its tab row fades the edges that have tabs past them, and a tab
  opened by its address is scrolled into view;
- the confirmation dialog opens from the keyboard with Cancel focused, and
  Esc closes it and returns focus to the trigger;
- deactivating then reactivating through the native #app-modal re-renders
  the page in full, header badge and state button included, with no failing
  request along the way;
- a dialog opened at its own address, as in a new tab, answers with the page
  under it and leaves the site header, footer and page usable;
- saving a rename, on a computer and on a phone, updates the heading and tab
  title, leaves no modal open and returns focus to Edit.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, Response, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.learner_management.factories import CohortFactory, LearnerFactory
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

from .helpers import (
    SMALLEST_CONTROL,
    assert_tab_row_fades_its_edges,
    interface_url,
    tab_to,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_PHONE = QA_VIEWPORTS[0]
_DESKTOP = {"width": 1440, "height": 900}


def _assert_cohort_page_fits_a_phone(page: Page) -> None:
    """Leaves the page at desktop width, having checked the tab row there too."""
    expect(page.locator("#instance-title"), "375px: wrong cohort title").to_have_text(
        "Evening group"
    )
    tabs = page.get_by_role("navigation", name="Cohort sections")
    expect(
        tabs.get_by_role("link", name=re.compile("^Learners")),
        "375px: no Learners tab",
    ).to_be_visible()
    expect(
        tabs.get_by_role("link", name="Overview"), "375px: no Overview tab"
    ).to_be_visible()
    assert_no_horizontal_overflow(page)
    assert page.evaluate(SMALLEST_CONTROL) == [], (
        "375px: cohort page has a small control"
    )
    assert_tab_row_fades_its_edges(page, ("Settings", "History"))


def _assert_history_tab_opens_in_view(page: Page, history_url: str) -> None:
    """The strip scrolls sideways on a phone, and the last tabs start off screen."""
    page.set_viewport_size(_PHONE)
    page.goto(history_url)
    active = page.get_by_role("navigation", name="Cohort sections").locator(
        "a[aria-current='page']"
    )
    expect(active, "375px: History is not the current tab").to_have_text("History")
    # Short of 1 only by the sub-pixel rounding of the strip's own edge.
    expect(active, "375px: History tab not in view of the tab strip").to_be_in_viewport(
        ratio=0.99
    )


def _assert_dialog_opens_and_closes_from_the_keyboard(page: Page) -> None:
    modal = page.locator("#app-modal")
    trigger = (
        page.locator("#main-content")
        .get_by_role("link", name="Deactivate", exact=True)
        .first
    )
    tab_to(page, trigger)
    page.keyboard.press("Enter")
    expect(modal).to_be_visible()
    expect(
        modal.get_by_role("button", name="Cancel", exact=True),
        "Cancel not focused when the dialog opened by keyboard",
    ).to_be_focused()
    page.keyboard.press("Escape")
    expect(modal).to_be_hidden()
    expect(trigger, "focus not returned to Deactivate after Esc").to_be_focused()


def _assert_deactivate_then_reactivate_rerenders(page: Page) -> None:
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")
    badge = page.locator("#instance-header").get_by_text("Inactive", exact=True)

    main.get_by_role("link", name="Deactivate", exact=True).first.click()
    modal.get_by_role("button", name="Deactivate", exact=True).click()

    expect(modal).to_be_hidden()
    # The header refreshes on the cohort-changed event and shows the badge.
    expect(badge, "no Inactive badge after deactivating").to_be_visible()
    expect(
        main.get_by_role("link", name="Reactivate", exact=True).first
    ).to_be_visible()

    main.get_by_role("link", name="Reactivate", exact=True).first.click()
    modal.get_by_role("button", name="Reactivate", exact=True).click()

    expect(modal).to_be_hidden()
    expect(badge, "Inactive badge kept after reactivating").to_have_count(0)
    expect(
        main.get_by_role("link", name="Deactivate", exact=True).first
    ).to_be_visible()


def _assert_dialog_at_its_own_address_frees_the_page(page: Page) -> None:
    """The server marks the page inert behind a dialog it renders open."""
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")
    page_url = page.url
    for label, other in (("Deactivate", "Reactivate"), ("Reactivate", "Deactivate")):
        address = main.get_by_role("link", name=label, exact=True).first.evaluate(
            "(link) => link.href"
        )
        page.goto(address)
        expect(modal, f"{label}: dialog not open at its address").to_be_visible()
        modal.get_by_role("button", name=label, exact=True).click()

        expect(modal, f"{label}: dialog still open").to_be_hidden()
        expect(page, f"{label}: not on the page under the dialog").to_have_url(page_url)
        expect(main.get_by_role("link", name=other, exact=True).first).to_be_visible()
        for region in ("header.header", "footer[data-compact]", "#main-content"):
            # An inert element cannot take focus.
            link = page.locator(region).locator("a[href]:visible").first
            link.focus()
            expect(link, f"{label}: {region} still inert").to_be_focused()


def _assert_rename_shows_without_a_reload(page: Page) -> None:
    """From the button beside the name, on a computer and on a phone."""
    modal = page.locator("#app-modal")
    edit = page.get_by_role("link", name="Edit cohort name")
    for viewport, new_name in ((_DESKTOP, "Desk Name"), (_PHONE, "New Name")):
        where = f"{viewport['width']}px"
        page.set_viewport_size(viewport)
        edit.click()
        modal.get_by_label("Name").fill(new_name)
        modal.get_by_role("button", name="Save", exact=True).click()
        expect(modal, f"{where}: dialog open after Save").to_be_hidden()
        expect(
            page.locator("#instance-title"), f"{where}: heading not renamed"
        ).to_have_text(new_name)
        expect(page, f"{where}: page title not renamed").to_have_title(
            re.compile(rf"^{new_name} — ")
        )
        expect(edit, f"{where}: focus not returned to Edit").to_be_focused()
        assert_no_horizontal_overflow(page)


def test_cohort_settings_tab_flow(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    cohort = CohortFactory(organisation=organisation, name="Evening group")
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    assign_object_role(educator_user, cohort, "cohort_admin")
    cohort_url = interface_url(live_server, organisation.slug, f"cohorts/{cohort.pk}")
    failed: list[str] = []

    def record_failure(response: Response) -> None:
        if response.status >= 400:
            failed.append(f"{response.status} {response.url}")

    page.set_viewport_size(_PHONE)
    page.goto(cohort_url)
    _assert_cohort_page_fits_a_phone(page)
    _assert_history_tab_opens_in_view(page, f"{cohort_url}/__tabs/history")

    page.set_viewport_size(_DESKTOP)
    page.get_by_role("navigation", name="Cohort sections").get_by_role(
        "link", name="Settings"
    ).click()
    expect(
        page.locator("#main-content")
        .get_by_role("link", name="Deactivate", exact=True)
        .first
    ).to_be_visible()
    page.on("response", record_failure)

    _assert_dialog_opens_and_closes_from_the_keyboard(page)
    _assert_deactivate_then_reactivate_rerenders(page)
    _assert_dialog_at_its_own_address_frees_the_page(page)
    page.wait_for_load_state("networkidle")
    assert failed == [], "a request failed while deactivating or reactivating"

    _assert_rename_shows_without_a_reload(page)
    page.wait_for_load_state("networkidle")
    assert failed == [], "a request failed during the rename"
