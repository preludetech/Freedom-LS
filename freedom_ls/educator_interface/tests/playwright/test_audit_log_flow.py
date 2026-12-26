"""The audit log page, in one flow.

Proves: at 1280px the When cell keeps date and time on one line, the Who
cell stays at least 160px wide beside a long What cell and the table fits its
card; at 375px the Filter
sheet lists the actions under collapsed groups and filters to the ticked
action; on desktop the toolbar "What" checklist narrows the log and sets the
``audit_log-what`` URL parameter; a site-level entry shows the "Site-wide"
label under a note, with no horizontal overflow at each QA viewport."""

from __future__ import annotations

import re
from typing import cast

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.audit_log.factories import AuditLogEntryFactory
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.educator_interface.panels.audit_log.config import SITE_WIDE_ENTRIES_NOTE
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.models import Learner
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

from .helpers import interface_url, named_failures

pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


LONG_TARGET_LABEL = "Quiz with a very long title about extra attempts, extra attempts"
# No space to wrap at, so it sets the Target column's minimum width.
UNBROKEN_TARGET_LABEL = "learnfirstclasstraining.example.com"
TWO_PERSON_LABEL = "Two-person entry"
SHORT_LEARNER_NAME = "Ada Lovelace"

# True when the chip's name is cut off with an ellipsis.
NAME_TRUNCATED_JS = """el => {
    const name = el.querySelector('.truncate');
    return name.scrollWidth > name.clientWidth;
}"""


def _seed() -> Organisation:
    organisation: Organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True, user__email="demodev@email.com").user
    AuditLogEntryFactory(
        target=organisation,
        actor=grantor,
        action="cohort.created",
        target_label=UNBROKEN_TARGET_LABEL,
    )
    AuditLogEntryFactory(
        target=organisation,
        actor=grantor,
        action="cohort.renamed",
        details={"old": "Spring intake 2026 morning group " * 3, "new": "Spring"},
    )
    AuditLogEntryFactory(
        target=organisation,
        actor=grantor,
        action="cohort.created",
        target_label="Learner registered for course Warehouse Induction Programme " * 3,
    )
    # A non-person target whose label and learner name are both long.
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Bartholomew",
        user__last_name="Montgomery-Featherstonehaugh",
    )
    record_entry(
        action="cohort.renamed",
        actor=grantor,
        target=organisation,
        target_label=LONG_TARGET_LABEL,
        organisation=organisation,
        subjects=[cast(Learner, learner)],
    )
    # A non-person target naming two learners, the first with a short name.
    ada = LearnerFactory(
        organisation=organisation,
        user__first_name="Ada",
        user__last_name="Lovelace",
    )
    grace = LearnerFactory(
        organisation=organisation,
        user__first_name="Grace",
        user__last_name="Hopper",
    )
    record_entry(
        action="cohort.renamed",
        actor=grantor,
        target=organisation,
        target_label=TWO_PERSON_LABEL,
        organisation=organisation,
        subjects=[cast(Learner, ada), cast(Learner, grace)],
    )
    # A site-level entry, under an action the "Cohort created" filter leaves out.
    AuditLogEntryFactory(
        target=organisation,
        organisation=None,
        actor=grantor,
        action="cohort.renamed",
        target_label="Site thing",
    )
    return organisation


def _table_cells_keep_their_layout(page: Page) -> None:
    """Below about 1250px the table's container is narrower than the cards
    breakpoint, so the log shows as cards; 1280px is the narrowest width that
    still shows the table."""
    main = page.locator("#main-content")
    # The When cell wrapped the time under the date, making every audit log row
    # two lines tall.
    spans = main.locator("table tbody tr time").first.locator("span")
    date_box = spans.nth(0).bounding_box()
    time_box = spans.nth(1).bounding_box()
    assert date_box is not None, "When cell date span has no box at 1280px"
    assert time_box is not None, "When cell time span has no box at 1280px"
    assert time_box["y"] == date_box["y"], (
        "When cell wraps the time under the date at 1280px"
    )

    # A long What cell squeezed the Who column to a single character.
    long_label_row = main.locator("table tbody tr").filter(
        has_text="Learner registered for course"
    )
    who_width = (
        long_label_row.locator("td")
        .nth(2)
        .evaluate("el => el.getBoundingClientRect().width")
    )
    assert who_width >= 160, "Who cell narrower than 160px at 1280px"

    # The Target column ran past the card's edge, cut off at 1280px.
    overflow = main.locator("table").evaluate(
        "el => el.scrollWidth - el.parentElement.clientWidth"
    )
    assert overflow <= 0, f"Audit log table is {overflow}px wider than its card"

    # "+1 more" used to share a no-wrap group with the chip, so a short name
    # was ellipsized to make room for it. It now wraps to its own line.
    two_row = main.locator("table tbody tr").filter(has_text=TWO_PERSON_LABEL)
    two_chip = two_row.locator("td").nth(4).locator("a")
    expect(two_chip, "short name shown in full at 1280px").to_contain_text(
        SHORT_LEARNER_NAME
    )
    assert not two_chip.evaluate(NAME_TRUNCATED_JS), (
        "short learner name truncated beside '+1 more' at 1280px"
    )
    expect(
        two_row.locator("td").nth(4), "'+1 more' still shown at 1280px"
    ).to_contain_text("+1 more")


def _cards_and_filter_sheet_work_on_a_phone(page: Page) -> None:
    """The phone sheet lists the actions under collapsed groups."""
    main = page.locator("#main-content")
    page.set_viewport_size({"width": 375, "height": 812})
    two_card = main.get_by_role("listitem").filter(has_text=TWO_PERSON_LABEL)
    two_card_chip = two_card.locator("a").filter(has_text=SHORT_LEARNER_NAME)
    expect(two_card_chip, "no chip on the two-person card at 375px").to_be_visible()
    assert not two_card_chip.evaluate(NAME_TRUNCATED_JS), (
        "short learner name truncated beside '+1 more' at 375px"
    )
    expect(two_card, "'+1 more' still shown at 375px").to_contain_text("+1 more")
    page.get_by_role("button", name="Filter", exact=True).click()
    sheet = page.get_by_role("dialog", name="Filter")
    expect(sheet, "Filter sheet not visible at 375px").to_be_visible()
    sheet.get_by_text("Cohorts", exact=True).click()
    sheet.get_by_label("Cohort created", exact=True).check()
    sheet.get_by_role("button", name="Show results", exact=True).click()
    expect(page, "phone sheet did not set the what filter in the URL").to_have_url(
        re.compile(r"audit_log-what=cohort\.created")
    )
    expect(
        main.get_by_role("listitem"), "phone sheet filter should leave two entries"
    ).to_have_count(2)


def _toolbar_checklist_narrows_the_log(page: Page, audit_log_url: str) -> None:
    main = page.locator("#main-content")
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(audit_log_url)
    # Header row, the five entries about the organisation and the site-level one.
    expect(main.get_by_role("row"), "unfiltered log row count").to_have_count(7)
    main.get_by_text("Add filter", exact=True).click()
    main.locator("summary", has_text="What").click()
    checklist = main.locator("form").filter(
        has=page.get_by_role("button", name="Apply", exact=True)
    )
    checklist.get_by_label("Cohort created", exact=True).check()
    checklist.get_by_role("button", name="Apply", exact=True).click()
    expect(
        page, "toolbar checklist did not set the what filter in the URL"
    ).to_have_url(re.compile(r"audit_log-what=cohort\.created"))
    expect(main.get_by_role("row"), "filtered log row count").to_have_count(3)


def _site_wide_entry_is_labelled_at_every_viewport(
    page: Page, audit_log_url: str
) -> None:
    main = page.locator("#main-content")
    page.goto(audit_log_url)
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        where = f"at {viewport['width']}px"
        expect(
            main.get_by_text(SITE_WIDE_ENTRIES_NOTE), f"note missing {where}"
        ).to_be_visible()
        expect(
            main.get_by_test_id("audit-site-wide").locator("visible=true"),
            f"Site-wide label missing {where}",
        ).to_be_visible()
        with named_failures(where):
            assert_no_horizontal_overflow(page)


def test_an_admin_reads_and_filters_the_audit_log(
    live_server: LiveServer,
    superuser_logged_in_page: Page,
) -> None:
    page = superuser_logged_in_page
    organisation = _seed()
    audit_log_url = interface_url(live_server, organisation.slug, "audit-log")
    page.set_viewport_size({"width": 1280, "height": 1024})
    page.goto(audit_log_url)

    _table_cells_keep_their_layout(page)
    # Filtering navigates, so the phone runs before the desktop checklist, which
    # loads the unfiltered page again.
    _cards_and_filter_sheet_work_on_a_phone(page)
    _toolbar_checklist_narrows_the_log(page, audit_log_url)
    _site_wide_entry_is_labelled_at_every_viewport(page, audit_log_url)
