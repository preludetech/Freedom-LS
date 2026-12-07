"""A mark moderator awards a mark from a question's quick view on the attempt
review, the review then shows the moderated result at every viewport, and the
learner's results page and previous-attempts list show the same result."""

from __future__ import annotations

from typing import cast

import pytest
from allauth.account.models import EmailAddress
from playwright.sync_api import Locator, Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser
from django.urls import reverse
from django.utils import timezone

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import FormProgress, FormQuestion, FormStrategy
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.learner_progress.factories import CourseFormAttemptFactory
from freedom_ls.learner_progress.models import CourseFormAttempt, CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
    assert_no_horizontal_overflow,
)

from .helpers import interface_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

PHONE_WIDTH = 375


def _sitting_marked_wrong(organisation: Organisation) -> CourseFormAttempt:
    """A completed one-question quiz the learner answered wrongly: 0 of 1,
    failed against a 100% pass mark."""
    form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=100)
    page = FormPageFactory(form=form, order=1)
    question = cast(
        FormQuestion,
        FormQuestionFactory(
            form_page=page, question="Which is right?", order=1, type="multiple_choice"
        ),
    )
    QuestionOptionFactory(question=question, text="Right", correct=True, order=0)
    wrong = QuestionOptionFactory(
        question=question, text="Wrong", correct=False, order=1
    )
    learner = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Lovelace"
    )
    course = CourseFactory()
    LearnerCourseRegistrationFactory(learner=learner, course=course)
    attempt = CourseFormAttemptFactory(
        form=form,
        # The registration's own receiver mints the progress record on commit.
        course_progress=CourseProgress.objects.get(learner=learner, course=course),
        form_progress__completed_time=timezone.now(),
        form_progress__scores={"score": 0, "max_score": 1},
        collection_item__order=0,
    )
    answer = QuestionAnswerFactory(
        form_progress=attempt.form_progress, question=question
    )
    answer.selected_options.add(wrong)
    EmailAddress.objects.create(
        user=learner.user, email=learner.user.email, verified=True, primary=True
    )
    return cast(CourseFormAttempt, attempt)


def _centre_y(locator: Locator) -> float:
    box = locator.bounding_box()
    assert box is not None
    return box["y"] + box["height"] / 2


def _assert_one_line(value: Locator) -> None:
    """`value` is one text line tall (a text-sm line is about 20px)."""
    box = value.bounding_box()
    assert box is not None
    assert box["height"] <= 30


def test_a_mark_moderator_awards_a_mark_from_the_question_quick_view(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    attempt = _sitting_marked_wrong(organisation)
    sitting = cast(FormProgress, attempt.form_progress)
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    assign_role(grantor, educator_user, "mark_moderator", organisation)
    page.goto(
        interface_url(live_server, organisation.slug, f"quiz-attempts/{sitting.pk}")
    )
    modal = page.locator("#app-modal")
    quick_view = page.locator("#quick-view")
    main = page.get_by_role("main")

    page.get_by_label("Quick view: Mark details for question 1").click()
    expect(quick_view.get_by_text("Marked incorrect")).to_be_visible()
    quick_view.get_by_role("button", name="Award the mark for question 1").click()

    expect(
        modal.get_by_role("heading", name="Award the mark for question 1?")
    ).to_be_visible()
    for label, value in (
        ("Current quiz score", "0/1"),
        ("Next quiz score", "1/1"),
        ("Current quiz status", "Failed"),
        ("Next quiz status", "Passed"),
    ):
        expect(
            modal.locator("dt", has_text=label).locator("xpath=following-sibling::dd")
        ).to_have_text(value)
    expect(modal.get_by_text("Ada Lovelace will be notified.")).to_be_visible()

    too_long = "x" * 501
    # The field's maxlength would cut the text; the server's own limit is
    # what this step exercises.
    modal.get_by_label("Reason").evaluate("el => el.removeAttribute('maxlength')")
    modal.get_by_label("Reason").fill(too_long)
    modal.get_by_role("button", name="Award mark", exact=True).click()
    expect(modal.get_by_text("at most 500 characters")).to_be_visible()
    expect(modal.get_by_label("Reason")).to_have_value(too_long)

    modal.get_by_label("Reason").fill("The marker overlooked it.")
    modal.get_by_role("button", name="Award mark", exact=True).click()
    expect(modal).to_be_hidden()

    expect(main.get_by_text("System score")).to_be_visible()
    expect(main.get_by_text("Moderated", exact=True).first).to_be_visible()
    verdict = main.locator("[data-testid='question-verdict']")
    expect(verdict.get_by_text("Moderated", exact=True)).to_be_visible()

    verdict.get_by_label("Quick view: Mark details for question 1").click()
    expect(quick_view.locator("dt", has_text="System mark")).to_be_visible()
    expect(quick_view.locator("dt", has_text="Moderated mark")).to_be_visible()
    history = quick_view.get_by_test_id("mark-history-row")
    expect(history).to_have_count(1)
    expect(history.first).to_contain_text("The marker overlooked it.")

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)
        assert_canvas_holds_only_boxes(page)
        if viewport["width"] == PHONE_WIDTH:
            for label in ("System mark", "Moderated mark"):
                value = quick_view.locator("dt", has_text=label).locator(
                    "xpath=following-sibling::dd"
                )
                _assert_one_line(value)
            tops = [
                _centre_y(verdict.get_by_text("Marked correct")),
                _centre_y(verdict.get_by_text("Moderated", exact=True)),
                _centre_y(
                    verdict.get_by_label("Quick view: Mark details for question 1")
                ),
            ]
            assert max(tops) - min(tops) < 12

    browser = page.context.browser
    assert browser is not None
    learner_page = browser.new_context().new_page()
    sign_in(learner_page, live_server, attempt.course_progress.learner.user)
    course_slug = attempt.course_progress.course.slug
    results = learner_page.goto(
        live_server.url
        + reverse(
            "learner_interface:course_form_complete",
            kwargs={"course_slug": course_slug, "index": 1},
        )
    )
    assert results is not None
    assert results.ok
    expect(learner_page.get_by_test_id("quiz-score")).to_have_text("1 / 1")
    expect(learner_page.get_by_text("Quiz passed!")).to_be_visible()
    expect(learner_page.get_by_test_id("moderated-badge")).to_have_text("Moderated")
    expect(learner_page.get_by_text("The marker overlooked it.")).to_have_count(0)
    expect(learner_page.get_by_text("System")).to_have_count(0)

    learner_page.goto(
        live_server.url
        + reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course_slug, "index": 1},
        )
    )
    attempts = learner_page.get_by_test_id("previous-submission-score")
    expect(attempts).to_contain_text("100%")
    expect(attempts).to_contain_text("1 / 1")
    expect(attempts.get_by_test_id("moderated-badge")).to_have_text("Moderated")
    learner_page.context.close()
