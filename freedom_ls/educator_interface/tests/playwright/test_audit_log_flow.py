"""The audit log page, in one flow.

Proves: at 1280px the When cell keeps date and time on one line, the Who
cell stays at least 160px wide beside a long What cell and the table fits its
card; at 375px the Filter
sheet lists the actions under collapsed groups and filters to the ticked
action; on desktop the toolbar "What" checklist narrows the log and sets the
``audit_log-what`` URL parameter; a site-level admin sees a site-level entry
marked "Site-wide" under a note, with no horizontal overflow at each QA
viewport; the log ends with "History starts on" the oldest entry's date."""

from __future__ import annotations

import re
from typing import cast

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.audit_log.factories import AuditLogEntryFactory
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

from .helpers import interface_url

pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


LONG_TARGET_LABEL = "Quiz with a very long title about extra attempts, extra attempts"
# No space to wrap at, so it sets the Target column's minimum width.
UNBROKEN_TARGET_LABEL = "learnfirstclasstraining.example.com"
LONG_LEARNER_NAME = "Bartholomew Montgomery-Featherstonehaugh"
TWO_PERSON_LABEL = "Two-person entry"
SHORT_LEARNER_NAME = "Ada Lovelace"

# True when the chip's name is cut off with an ellipsis.
NAME_TRUNCATED_JS = """el => {
    const name = el.querySelector('.truncate');
    return name.scrollWidth > name.clientWidth;
}"""


def _seed(educator_user: AbstractBaseUser) -> Organisation:
    organisation: Organisation = OrganisationFactory(name="Org A")
    grantor = LearnerFactory(user__superuser=True, user__email="demodev@email.com").user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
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
    return organisation


def test_audit_log_flow(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """Covers the 1280px When and Who cell layout, the 375px Filter sheet and
    the desktop "What" checklist."""
    page = educator_logged_in_page
    organisation = _seed(educator_user)
    audit_log_url = interface_url(live_server, organisation.slug, "audit-log")
    main = page.locator("#main-content")

    # Below about 1250px the table's container is narrower than the cards
    # breakpoint, so the log shows as cards; 1280px is the narrowest width
    # that still shows the table. At 1280px the When cell wrapped the time under the date, making every
    # audit log row two lines tall.
    page.set_viewport_size({"width": 1280, "height": 1024})
    page.goto(audit_log_url)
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

    # The Target cell names the learner after the label.
    named_row = main.locator("table tbody tr").filter(has_text=LONG_TARGET_LABEL)
    target_text = named_row.locator("td").nth(4).inner_text()
    assert " for " in f" {target_text.replace(chr(10), ' ')} ", (
        "Target cell does not read 'for' at 1280px"
    )
    assert LONG_LEARNER_NAME in target_text, "Target cell lacks the learner's name"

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

    # The phone sheet lists the actions under collapsed groups. Filtering
    # navigates, so this runs before the desktop checklist reloads the page.
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(audit_log_url)
    card = main.get_by_role("listitem").filter(has_text=LONG_TARGET_LABEL)
    card_target = card.get_by_text("Target", exact=True).locator("xpath=..")
    expect(card_target, "card keeps one Target row").to_have_count(1)
    expect(card_target, "card Target row names the learner").to_contain_text(
        LONG_LEARNER_NAME
    )
    expect(card_target, "card Target row reads 'for'").to_contain_text("for")
    two_card = main.get_by_role("listitem").filter(has_text=TWO_PERSON_LABEL)
    two_card_chip = two_card.locator("a").filter(has_text=SHORT_LEARNER_NAME)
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

    # Desktop toolbar checklist, from an unfiltered page.
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(audit_log_url)
    # Header row, the five seeded entries and the role assignment that gave
    # the educator access.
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

    # The log fits on one page, so its last page ends with the oldest entry's date.
    page.goto(audit_log_url)
    expect(
        main.get_by_test_id("table-end-note"), "end note missing after the last row"
    ).to_have_text(re.compile(r"^History starts on \d{1,2} \w{3} \d{4}\.$"))


def test_a_site_level_admin_sees_a_site_wide_entry_under_a_note(
    live_server: LiveServer,
    superuser_logged_in_page: Page,
) -> None:
    """A site-level entry shows in an organisation's log with the "Site-wide"
    label and the note above the table, at phone, tablet and desktop widths."""
    page = superuser_logged_in_page
    organisation: Organisation = OrganisationFactory(name="Org A")
    AuditLogEntryFactory(
        target=organisation,
        organisation=None,
        action="cohort.created",
        target_label="Site thing",
    )
    audit_log_url = interface_url(live_server, organisation.slug, "audit-log")
    main = page.locator("#main-content")

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        page.goto(audit_log_url)
        where = f"at {viewport['width']}px"
        expect(
            main.get_by_test_id("audit-site-wide-note"), f"note missing {where}"
        ).to_have_text("Site-wide entries show in every organisation's log.")
        expect(
            main.get_by_test_id("audit-site-wide").locator("visible=true"),
            f"Site-wide label missing {where}",
        ).to_have_text("Site-wide")
        assert_no_horizontal_overflow(page)
