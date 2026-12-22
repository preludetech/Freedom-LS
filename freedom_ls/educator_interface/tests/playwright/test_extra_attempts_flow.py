"""Staff give a learner an extra attempt from the attempt review page and from
the learner course page, and the page then reads the raised allowance at every
viewport. They revoke the extra attempts a learner has not used from the Extra
attempts panel."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import cast
from zoneinfo import ZoneInfo

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Page, expect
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
    ExtraAttemptEntryFactory,
)
from freedom_ls.learner_progress.models import CourseProgress, ExtraAttemptEntry
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
    assert_no_horizontal_overflow,
)

from .helpers import interface_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

MAX_ATTEMPTS = 2


def _last_sitting_at_the_cap(
    organisation: Organisation, retry_wait_minutes: list[int] | None = None
) -> FormProgress:
    """A learner who failed a two-attempt quiz twice."""
    form: Form = FormFactory(
        title="Safety quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=100,
        max_attempts=MAX_ATTEMPTS,
        retry_wait_minutes=retry_wait_minutes or [],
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


def test_staff_give_an_extra_attempt_and_the_summary_reads_the_raised_allowance(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    sitting = _last_sitting_at_the_cap(organisation)
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(live_server, organisation.slug, f"quiz-attempts/{sitting.pk}")
    )
    modal = page.locator("#app-modal")
    summary = page.locator("section[data-panel='summary']")
    standing = summary.locator("dt", has_text="Attempts (current standing)")
    expect(standing.locator("xpath=following-sibling::dd")).to_have_text(
        "2 of 2 used, no attempts left"
    )

    summary.get_by_role("link", name="Give extra attempts").click()
    expect(
        modal.get_by_role(
            "heading", name="Give Ada Lovelace extra attempts at Safety quiz?"
        )
    ).to_be_visible()
    modal.get_by_role("button", name="Give extra attempts").click()
    expect(modal.get_by_label("Reason")).to_have_attribute("aria-invalid", "true")

    modal.get_by_label("Extra attempts").fill("1")
    modal.get_by_label("Reason").fill("Power cut during the second attempt.")
    modal.get_by_role("button", name="Give extra attempts").click()
    expect(modal).to_be_hidden()

    expect(standing.locator("xpath=following-sibling::dd")).to_have_text(
        "2 of 3 used, 1 left"
    )
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)


def test_staff_end_a_running_retry_wait_while_giving_an_extra_attempt(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    sitting = _last_sitting_at_the_cap(organisation, retry_wait_minutes=[60])
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(live_server, organisation.slug, f"quiz-attempts/{sitting.pk}")
    )
    modal = page.locator("#app-modal")
    summary = page.locator("section[data-panel='summary']")

    summary.get_by_role("link", name="Give extra attempts").click()
    start_now = modal.get_by_label("Let them start now")
    expect(start_now).to_be_visible()
    start_now.check()
    modal.get_by_label("Reason").fill("Power cut during the second attempt.")
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)
    modal.get_by_role("button", name="Give extra attempts").click()
    expect(modal).to_be_hidden()

    standing = summary.locator("dt", has_text="Attempts (current standing)")
    expect(standing.locator("xpath=following-sibling::dd")).to_have_text(
        "2 of 3 used, 1 left"
    )
    assert ExtraAttemptEntry.objects.get().waives_wait_after == MAX_ATTEMPTS


def test_staff_give_an_extra_attempt_from_the_learner_course_page_at_every_viewport(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    sitting = _last_sitting_at_the_cap(organisation)
    record = sitting.course_attempt.course_progress
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(live_server, organisation.slug, f"learner-courses/{record.pk}")
    )
    modal = page.locator("#app-modal")

    for given, viewport in enumerate(QA_VIEWPORTS, start=1):
        page.set_viewport_size(viewport)
        # A table shows the row's button and cards show the card's; the
        # hidden layout's button is not in the accessibility tree.
        trigger = page.get_by_role("link", name="Give extra attempts at Safety quiz")
        expect(trigger).to_have_count(1)
        trigger.click()
        modal.get_by_label("Extra attempts").fill("1")
        modal.get_by_label("Reason").fill("Power cut during the second attempt.")
        modal.get_by_role("button", name="Give extra attempts").click()
        expect(modal).to_be_hidden()

        expect(
            page.get_by_text(f"2 of {MAX_ATTEMPTS + given} used").locator(
                "visible=true"
            )
        ).to_have_count(1)
        assert_no_horizontal_overflow(page)
    assert ExtraAttemptEntry.objects.count() == len(QA_VIEWPORTS)


def test_the_extra_attempts_panel_shows_after_a_give_at_every_viewport(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    sitting = _last_sitting_at_the_cap(organisation)
    record = sitting.course_attempt.course_progress
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(live_server, organisation.slug, f"learner-courses/{record.pk}")
    )
    modal = page.locator("#app-modal")
    panel = page.locator("section[data-panel='extra_attempts']")
    expect(panel).to_have_count(0)

    page.get_by_role("link", name="Give extra attempts at Safety quiz").locator(
        "visible=true"
    ).click()
    modal.get_by_label("Extra attempts").fill("1")
    modal.get_by_label("Reason").fill("Power cut during the second attempt.")
    modal.get_by_role("button", name="Give extra attempts").click()
    expect(modal).to_be_hidden()

    expect(panel).to_have_count(1)
    expect(panel).to_contain_text("Power cut during the second attempt.")
    # The refresh that adds the panel leaves Quiz results collapsed, as a
    # fresh load does: it used to show the attempt rows under a closed chevron.
    quiz_results = page.locator("section[data-panel='quizzes']")
    toggle = quiz_results.get_by_role("button", name="Safety quiz", exact=True).locator(
        "visible=true"
    )
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(quiz_results.get_by_text("Attempt 1").locator("visible=true")).to_have_count(
        0
    )
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        expect(panel).to_be_visible()
        assert_no_horizontal_overflow(page)
        assert_canvas_holds_only_boxes(page)


def test_staff_revoke_unused_extra_attempts_from_the_panel_at_every_viewport(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    sitting = _last_sitting_at_the_cap(organisation)
    record = sitting.course_attempt.course_progress
    ExtraAttemptEntryFactory(
        course_progress=record,
        collection_item=sitting.course_attempt.collection_item,
        count=len(QA_VIEWPORTS),
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(
        interface_url(live_server, organisation.slug, f"learner-courses/{record.pk}")
    )
    modal = page.locator("#app-modal")
    panel = page.locator("section[data-panel='extra_attempts']")

    for revoked, viewport in enumerate(QA_VIEWPORTS, start=1):
        page.set_viewport_size(viewport)
        panel.get_by_role("link", name="Revoke extra attempts at Safety quiz").locator(
            "visible=true"
        ).click()
        expect(
            modal.get_by_role(
                "heading", name="Revoke extra attempts for Ada Lovelace at Safety quiz?"
            )
        ).to_be_visible()
        modal.get_by_label("Extra attempts").fill("1")
        modal.get_by_label("Reason").fill("Given by mistake.")
        modal.get_by_role("button", name="Revoke extra attempts").click()
        expect(modal).to_be_hidden()

        expect(panel).to_contain_text("Given by mistake.")
        assert_no_horizontal_overflow(page)
        assert (
            ExtraAttemptEntry.objects.filter(
                kind=ExtraAttemptEntry.Kind.REVOKED
            ).count()
            == revoked
        )


@pytest.mark.browser_context_args(timezone_id="Pacific/Auckland", locale="en-NZ")
def test_the_dialog_and_the_quiz_table_give_one_clock_time_for_the_next_attempt(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """The table used the viewer's zone and the dialog the server's, so one moment
    read as two times."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    sitting = _last_sitting_at_the_cap(organisation, retry_wait_minutes=[60])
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
    in_table = (
        page.get_by_text("Next attempt opens").locator("visible=true").locator("time")
    )
    expect(in_table).to_have_text(display_datetime(opens.replace(tzinfo=None)))
    page.get_by_role("link", name="Give extra attempts at Safety quiz").locator(
        "visible=true"
    ).click()

    in_dialog = page.locator("#app-modal").get_by_text("Their next attempt opens")
    expect(in_dialog.locator("time")).to_have_text(in_table.inner_text())
