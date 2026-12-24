"""Staff manage one learner's deadlines from the learner course page.

The flow proves:

- the Extend deadline dialog shows the input for the chosen target and way to
  extend, and its preview follows;
- an extension moves the time limit;
- extending from the deadlines panel's header leaves focus on the header button
  once the panel has refreshed;
- a revoked extension stays listed, marked revoked, with nothing left to revoke;
- a pause with a resume date reads "Paused since" until staff resume the course;
- what is left in an input that Extend deadline or Set deadline has hidden does
  not stop its save.

The extend, revoke, pause and resume dialogs cause no sideways scroll at any
viewport.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Page, ViewportSize, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser
from django.utils import timezone
from django.utils.formats import date_format

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.deadlines.models import DeadlineKind, LearnerDeadlineOverride
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory

from .helpers import assert_no_overflow_at_every_viewport, interface_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_DESKTOP: ViewportSize = {"width": 1440, "height": 900}


def _assert_extend_dialog_follows_the_target_and_way(page: Page) -> None:
    """Leaves the dialog on the time limit and a number of days, with a half-typed
    date in the hidden input."""
    modal = page.locator("#app-modal")
    target = modal.locator("select[name=target]")
    days_to_add = modal.get_by_label("Days to add")
    new_date = modal.get_by_label("Extend to this date")
    by_days = modal.get_by_role("radio", name="Number of days")
    by_date = modal.get_by_role("radio", name="New date")
    preview = modal.get_by_test_id("extend-preview")
    later = timezone.localdate() + timedelta(days=200)

    expect(by_days, "extend: does not start on days").to_be_checked()
    expect(new_date, "extend: date shown for days").to_be_hidden()
    by_date.check()
    expect(days_to_add, "extend: days shown for a date").to_be_hidden()
    new_date.fill(later.isoformat())
    expect(
        preview.locator("dd").nth(1), "extend: preview does not follow the date"
    ).to_contain_text(date_format(later, "j M Y"))

    target.select_option("course")
    expect(by_date, "extend: date offered for the course").to_be_hidden()
    expect(new_date, "extend: date shown for the course").to_be_hidden()
    # Typing before the preview has been replaced would be lost with the old element.
    expect(
        preview.locator("dd"), "extend: preview does not follow the target"
    ).to_have_count(0)
    days_to_add.fill("3")
    expect(
        preview.get_by_test_id("extend-preview-course"),
        "extend: no preview for the course",
    ).to_contain_text("3 days")

    target.select_option("time_limit")
    expect(
        preview.locator("dd"), "extend: no preview back on the time limit"
    ).to_have_count(2)
    new_date.fill("")
    new_date.press("1")
    assert new_date.evaluate("(input) => input.validity.badInput"), (
        "extend: the half-typed date is valid"
    )
    by_days.check()
    expect(new_date, "extend: date shown back on days").to_be_hidden()


def _assert_extension_from_the_row_moves_the_time_limit(page: Page) -> None:
    modal = page.locator("#app-modal")
    deadlines = page.locator("#learner_course_deadlines-table")
    due = deadlines.locator("tbody tr").first.locator("td").nth(1)
    due_before = due.inner_text()

    deadlines.get_by_role("link", name="Extend deadline for Time limit").click()
    expect(
        modal.get_by_role("heading", name="Extend deadline"),
        "extend: dialog did not open",
    ).to_be_visible()
    _assert_extend_dialog_follows_the_target_and_way(page)
    modal.get_by_label("Days to add").fill("5")
    expect(
        modal.get_by_test_id("extend-preview").locator("dd"),
        "extend: no preview of the new date",
    ).to_have_count(2)
    assert_no_overflow_at_every_viewport(page, "extend dialog")
    page.set_viewport_size(_DESKTOP)
    modal.get_by_role("button", name="Extend deadline").click()
    expect(modal, "extend: dialog still open").to_be_hidden()

    expect(due, "extend: the time limit did not move").not_to_have_text(due_before)
    expect(
        page.locator("#learner_course_extensions-table").get_by_role(
            "cell", name="5 days", exact=True
        ),
        "extend: the extension is not listed",
    ).to_be_visible()


def _assert_extending_from_the_header_returns_focus(page: Page) -> None:
    modal = page.locator("#app-modal")
    header_trigger = page.locator(
        "#learner_course_deadlines-table-actions"
    ).get_by_role("link", name="Extend deadline")
    header_trigger.evaluate("(link) => link.setAttribute('data-before-refresh', '')")
    header_trigger.click()
    modal.locator("select[name=target]").select_option("time_limit")
    days_to_add = modal.get_by_label("Days to add")
    days_to_add.fill("-5")
    modal.get_by_role("radio", name="New date").check()
    expect(days_to_add, "extend from the header: days shown").to_be_hidden()
    later = timezone.localdate() + timedelta(days=200)
    modal.get_by_label("Extend to this date").fill(later.isoformat())
    modal.get_by_role("button", name="Extend deadline").click()
    expect(modal, "extend from the header: dialog still open").to_be_hidden()
    expect(
        page.locator("[data-before-refresh]"), "the refresh replaces the header button"
    ).to_have_count(0)
    expect(header_trigger, "focus returns to the new header button").to_be_focused()


def _assert_revoked_extension_stays_marked(page: Page) -> None:
    modal = page.locator("#app-modal")
    extensions = page.locator("#learner_course_extensions-table")

    extensions.get_by_role(
        "link", name="Revoke 5 days extension on Time limit"
    ).first.click()
    expect(
        modal.get_by_test_id("revoke-preview").locator("dd"),
        "revoke: no preview of the new date",
    ).to_have_count(2)
    assert_no_overflow_at_every_viewport(page, "revoke dialog")
    page.set_viewport_size(_DESKTOP)
    modal.get_by_role("button", name="Revoke", exact=True).click()
    expect(modal, "revoke: dialog still open").to_be_hidden()

    expect(
        extensions.get_by_text("Revoked", exact=True).first,
        "revoke: the row is not marked revoked",
    ).to_be_visible()
    expect(
        extensions.get_by_role("link", name="Revoke 5 days"),
        "revoke: a revoked extension can be revoked again",
    ).to_have_count(0)


def _assert_pause_with_a_resume_date_then_resume(page: Page) -> None:
    modal = page.locator("#app-modal")
    panel = page.locator("section[data-panel='pause']")
    not_paused = panel.get_by_text("This course is not paused.")
    expect(not_paused, "pause: the course starts out paused").to_be_visible()

    panel.get_by_role("link", name="Pause course").click()
    expect(
        modal.get_by_role("heading", name="Pause course"),
        "pause: dialog did not open",
    ).to_be_visible()
    assert_no_overflow_at_every_viewport(page, "pause dialog")
    page.set_viewport_size(_DESKTOP)
    resume_on = timezone.now().date() + timedelta(days=7)
    modal.get_by_label("Resume on", exact=False).fill(resume_on.isoformat())
    modal.get_by_label("Reason").fill("Away on leave.")
    modal.get_by_role("button", name="Pause course").click()
    expect(modal, "pause: dialog still open").to_be_hidden()

    expect(panel.get_by_text("Paused since"), "pause: not shown").to_be_visible()
    expect(panel.get_by_text("Resumes"), "pause: no resume date").to_be_visible()
    expect(
        panel.get_by_role("link", name="Pause course"),
        "pause: a paused course can be paused again",
    ).to_have_count(0)

    panel.get_by_role("link", name="Resume course").click()
    expect(
        modal.get_by_role("heading", name="Resume course"),
        "resume: dialog did not open",
    ).to_be_visible()
    assert_no_overflow_at_every_viewport(page, "resume dialog")
    page.set_viewport_size(_DESKTOP)
    modal.get_by_role("button", name="Resume course").click()
    expect(modal, "resume: dialog still open").to_be_hidden()

    expect(not_paused, "resume: the course is still paused").to_be_visible()


def _assert_hidden_inputs_do_not_stop_setting_no_deadline(page: Page) -> None:
    modal = page.locator("#app-modal")
    deadlines = page.locator("#learner_course_deadlines-table")

    deadlines.get_by_role("link", name="Set deadline for Time limit").click()
    days = modal.get_by_role("spinbutton")
    fixed_date = modal.locator("input[type=date]")
    modal.get_by_role("radio", name="Days after registration").check()
    days.fill("-5")
    modal.get_by_role("radio", name="Fixed date").check()
    expect(days, "set deadline: days shown for a fixed date").to_be_hidden()
    fixed_date.focus()
    fixed_date.press("1")
    assert fixed_date.evaluate("(input) => input.validity.badInput"), (
        "set deadline: the half-typed date is valid"
    )
    modal.get_by_role("radio", name="No deadline").check()
    expect(fixed_date, "set deadline: date shown for no deadline").to_be_hidden()
    modal.get_by_role("button", name="Set deadline").click()

    expect(modal, "set deadline: dialog still open").to_be_hidden()
    assert LearnerDeadlineOverride.objects.get().kind == DeadlineKind.NONE, (
        "set deadline: no deadline was not saved"
    )


def test_staff_extend_revoke_pause_and_resume_on_the_learner_course_page(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    page.set_viewport_size(_DESKTOP)
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Ada",
        user__last_name="Lovelace",
    )
    course = CourseFactory(time_limit_days=30)
    LearnerCourseRegistrationFactory(learner=learner, course=course)
    EmailAddress.objects.create(
        user=learner.user, email=learner.user.email, verified=True, primary=True
    )
    record = CourseProgress.objects.get(learner=learner, course=course)
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(live_server, organisation.slug, f"learner-courses/{record.pk}")
    )

    _assert_extension_from_the_row_moves_the_time_limit(page)
    _assert_extending_from_the_header_returns_focus(page)
    _assert_revoked_extension_stays_marked(page)
    # Pausing moves deadlines, so it follows the steps that read them.
    _assert_pause_with_a_resume_date_then_resume(page)
    _assert_hidden_inputs_do_not_stop_setting_no_deadline(page)
