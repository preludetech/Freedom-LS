"""Staff give a learner extra attempts at a quiz.

From the attempt review page the dialog requires a reason and can end a running
retry wait, and the summary then reads the raised allowance.

From the learner course page the quiz table and the dialog give one clock time
for the next attempt, each give raises the allowance, the Extra attempts panel
appears and its unused attempts can be revoked at every viewport, and on a phone
no header control is under 44px to the touch."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import cast
from zoneinfo import ZoneInfo

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Page, ViewportSize, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser
from django.utils import timezone

from freedom_ls.base.date_display import display_datetime
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
)
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import Form, FormProgress, FormStrategy
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
)
from freedom_ls.learner_progress.models import CourseProgress, ExtraAttemptEntry
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
    assert_no_horizontal_overflow,
)

from .helpers import (
    SMALLEST_CONTROL,
    assert_no_overflow_at_every_viewport,
    interface_url,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

MAX_ATTEMPTS = 2
_DESKTOP: ViewportSize = {"width": 1440, "height": 900}
_POWER_CUT = "Power cut during the second attempt."


def _last_sitting_at_the_cap(organisation: Organisation) -> FormProgress:
    """A learner who failed a two-attempt quiz twice and has an hour's retry
    wait running."""
    form: Form = FormFactory(
        title="Safety quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=100,
        max_attempts=MAX_ATTEMPTS,
        retry_wait_minutes=[60],
    )
    learner = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Lovelace"
    )
    course = CourseFactory()
    LearnerCourseRegistrationFactory(learner=learner, course=course)
    EmailAddress.objects.create(
        user=learner.user, email=learner.user.email, verified=True, primary=True
    )
    record = CourseProgress.objects.get(learner=learner, course=course)
    placement = ContentCollectionItemFactory(
        collection_object=course, child_object=form, order=0
    )
    sittings = [
        CourseFormAttemptFactory(
            form=form,
            course_progress=record,
            form_progress__completed_time=timezone.now() - timedelta(minutes=5 - n),
            form_progress__scores={"score": 0, "max_score": 1},
            collection_item=placement,
        ).form_progress
        for n in range(MAX_ATTEMPTS)
    ]
    return cast(FormProgress, sittings[-1])


def _assert_give_from_the_review_raises_the_allowance(page: Page) -> None:
    modal = page.locator("#app-modal")
    summary = page.locator("section[data-panel='summary']")
    standing = summary.locator("dt", has_text="Attempts (current standing)").locator(
        "xpath=following-sibling::dd"
    )
    expect(standing, "review: the learner does not start at the cap").to_have_text(
        "2 of 2 used, no attempts left"
    )

    summary.get_by_role("link", name="Give extra attempts").click()
    expect(
        modal.get_by_role(
            "heading", name="Give Ada Lovelace extra attempts at Safety quiz?"
        ),
        "review: dialog did not open",
    ).to_be_visible()
    modal.get_by_role("button", name="Give extra attempts").click()
    expect(
        modal.get_by_label("Reason"), "review: an empty reason was not refused"
    ).to_have_attribute("aria-invalid", "true")

    start_now = modal.get_by_label("Let them start now")
    expect(start_now, "review: no way to end the retry wait").to_be_visible()
    start_now.check()
    modal.get_by_label("Extra attempts").fill("1")
    modal.get_by_label("Reason").fill(_POWER_CUT)
    assert_no_overflow_at_every_viewport(page, "give dialog on the review")
    page.set_viewport_size(_DESKTOP)
    modal.get_by_role("button", name="Give extra attempts").click()
    expect(modal, "review: dialog still open").to_be_hidden()

    expect(standing, "review: the allowance did not rise").to_have_text("2 of 3 used")
    assert ExtraAttemptEntry.objects.get().waives_wait_after == MAX_ATTEMPTS, (
        "review: the retry wait was not ended"
    )
    assert_no_overflow_at_every_viewport(page, "review after the give")


def test_staff_give_extra_attempts_from_the_attempt_review(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    page.set_viewport_size(_DESKTOP)
    organisation = OrganisationFactory(name="Org A")
    sitting = _last_sitting_at_the_cap(organisation)
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(live_server, organisation.slug, f"quiz-attempts/{sitting.pk}")
    )

    _assert_give_from_the_review_raises_the_allowance(page)


def _assert_table_and_dialog_give_one_clock_time(page: Page, opens: datetime) -> None:
    """``opens`` is when the next attempt opens, in the viewer's zone. Leaves
    the dialog closed."""
    in_table = (
        page.get_by_text("Next attempt opens").locator("visible=true").locator("time")
    )
    expect(in_table, "quiz table: wrong time for the next attempt").to_have_text(
        display_datetime(opens.replace(tzinfo=None))
    )
    page.get_by_role("link", name="Give extra attempts at Safety quiz").locator(
        "visible=true"
    ).click()
    modal = page.locator("#app-modal")
    in_dialog = modal.get_by_text("Their next attempt opens")
    expect(
        in_dialog.locator("time"), "dialog: a different time from the quiz table"
    ).to_have_text(in_table.inner_text())
    page.keyboard.press("Escape")
    expect(modal, "dialog still open after Esc").to_be_hidden()


def _give_one_attempt_from_the_quiz_results(page: Page, where: str) -> None:
    modal = page.locator("#app-modal")
    # A table shows the row's button and cards show the card's; the
    # hidden layout's button is not in the accessibility tree.
    trigger = page.get_by_role("link", name="Give extra attempts at Safety quiz")
    expect(trigger, f"{where}: not exactly one give button").to_have_count(1)
    trigger.click()
    modal.get_by_label("Extra attempts").fill("1")
    modal.get_by_label("Reason").fill(_POWER_CUT)
    modal.get_by_role("button", name="Give extra attempts").click()
    expect(modal, f"{where}: give dialog still open").to_be_hidden()


def _assert_new_panel_leaves_quiz_results_collapsed(page: Page) -> None:
    """The refresh that adds the panel leaves Quiz results collapsed, as a fresh
    load does: it used to show the attempt rows under a closed chevron."""
    panel = page.locator("section[data-panel='extra_attempts']")
    expect(panel, "first give: no Extra attempts panel").to_have_count(1)
    expect(panel, "first give: the panel lacks the reason").to_contain_text(_POWER_CUT)
    quiz_results = page.locator("section[data-panel='quizzes']")
    toggle = quiz_results.get_by_role("button", name="Safety quiz", exact=True).locator(
        "visible=true"
    )
    expect(toggle, "first give: Quiz results opened").to_have_attribute(
        "aria-expanded", "false"
    )
    expect(
        quiz_results.get_by_text("Attempt 1").locator("visible=true"),
        "first give: attempt rows show under a collapsed quiz",
    ).to_have_count(0)


def _assert_gives_raise_the_allowance_at_every_viewport(page: Page) -> None:
    panel = page.locator("section[data-panel='extra_attempts']")
    for given, viewport in enumerate(QA_VIEWPORTS, start=1):
        page.set_viewport_size(viewport)
        where = f"give at {viewport['width']}px"
        _give_one_attempt_from_the_quiz_results(page, where)

        # The quiz allows one attempt more than the learner has used, so the
        # total starts at MAX_ATTEMPTS + 1.
        expect(
            page.get_by_text(f"2 of {MAX_ATTEMPTS + 1 + given} used").locator(
                "visible=true"
            ),
            f"{where}: the allowance did not rise",
        ).to_have_count(1)
        if given == 1:
            _assert_new_panel_leaves_quiz_results_collapsed(page)
        expect(panel, f"{where}: no Extra attempts panel").to_be_visible()
        assert_no_horizontal_overflow(page)
        assert_canvas_holds_only_boxes(page)
    assert ExtraAttemptEntry.objects.count() == len(QA_VIEWPORTS), (
        "give: not one entry for each give"
    )


def _assert_unused_attempts_are_revoked_at_every_viewport(page: Page) -> None:
    modal = page.locator("#app-modal")
    panel = page.locator("section[data-panel='extra_attempts']")
    for revoked, viewport in enumerate(QA_VIEWPORTS, start=1):
        page.set_viewport_size(viewport)
        where = f"revoke at {viewport['width']}px"
        panel.get_by_role("link", name="Revoke extra attempts at Safety quiz").locator(
            "visible=true"
        ).click()
        expect(
            modal.get_by_role(
                "heading", name="Revoke extra attempts for Ada Lovelace at Safety quiz?"
            ),
            f"{where}: dialog did not open",
        ).to_be_visible()
        modal.get_by_label("Extra attempts").fill("1")
        modal.get_by_label("Reason").fill("Given by mistake.")
        modal.get_by_role("button", name="Revoke extra attempts").click()
        expect(modal, f"{where}: dialog still open").to_be_hidden()

        expect(panel, f"{where}: the panel lacks the reason").to_contain_text(
            "Given by mistake."
        )
        assert_no_horizontal_overflow(page)
        assert (
            ExtraAttemptEntry.objects.filter(
                kind=ExtraAttemptEntry.Kind.REVOKED
            ).count()
            == revoked
        ), f"{where}: the revocation was not saved"


def _assert_header_controls_are_big_enough_to_touch(page: Page) -> None:
    """The quiz card's Give extra attempts button and every header control
    beside it, on a phone."""
    page.set_viewport_size(QA_VIEWPORTS[0])
    # The navigation is docked open on a desktop, and a script closes it once the
    # page narrows. Until then its links would be measured with the header's.
    expect(
        page.get_by_role("dialog", name="Navigation"),
        "375px: the navigation is still open",
    ).to_be_hidden()
    expect(
        page.get_by_role("link", name="Give extra attempts at Safety quiz"),
        "375px: no give button on the quiz card",
    ).to_be_visible()
    assert page.evaluate(SMALLEST_CONTROL) == [], (
        "375px: learner course page has a small control"
    )


@pytest.mark.browser_context_args(timezone_id="Pacific/Auckland", locale="en-NZ")
def test_staff_give_and_revoke_extra_attempts_from_the_learner_course_page(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    page.set_viewport_size(_DESKTOP)
    organisation = OrganisationFactory(name="Org A")
    sitting = _last_sitting_at_the_cap(organisation)
    # The next attempt's time shows only while the learner has one to spare.
    Form.objects.filter(pk=sitting.form_id).update(max_attempts=MAX_ATTEMPTS + 1)
    record = sitting.course_attempt.course_progress
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    opens = (cast(datetime, sitting.completed_time) + timedelta(minutes=60)).astimezone(
        ZoneInfo("Pacific/Auckland")
    )
    page.goto(
        interface_url(live_server, organisation.slug, f"learner-courses/{record.pk}")
    )
    expect(
        page.locator("section[data-panel='extra_attempts']"),
        "an Extra attempts panel before any were given",
    ).to_have_count(0)

    _assert_table_and_dialog_give_one_clock_time(page, opens)
    # The gives supply the unused attempts the revokes take back.
    _assert_gives_raise_the_allowance_at_every_viewport(page)
    _assert_unused_attempts_are_revoked_at_every_viewport(page)
    _assert_header_controls_are_big_enough_to_touch(page)
