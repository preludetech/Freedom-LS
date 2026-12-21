from __future__ import annotations

import html
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, cast
from uuid import UUID

import lxml.html
import pytest
import time_machine
from pytest_django.fixtures import DjangoAssertNumQueries

from django.db.models import F
from django.http import HttpResponse
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.content_engine.tests.helpers import collection_item_for
from freedom_ls.deadlines.factories import (
    CourseDeadlineConfigFactory,
    CoursePauseFactory,
)
from freedom_ls.form_engine.conditions import ServedPaper, current_path
from freedom_ls.form_engine.factories import (
    FormContentFactory,
    FormFactory,
    FormPageFactory,
    FormProgressFactory,
    FormQuestionFactory,
    MarkModerationFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
    seed_serving,
    served_paper_of,
)
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormProgress,
    FormQuestion,
    FormStrategy,
    MarkModeration,
    QuestionAnswer,
    QuestionOption,
    save_question_version,
)
from freedom_ls.form_engine.queries import count_form_questions
from freedom_ls.form_engine.served_paper import build_served_paper
from freedom_ls.form_engine.tests.helpers import (
    revise_question,
    revise_to_version_two,
    versioned_quiz,
)
from freedom_ls.learner_interface.tests.helpers import (
    course_with_form,
    form_attempt,
    set_due_date,
)
from freedom_ls.learner_interface.utils import form_start_page_buttons, get_course_index
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.learner_management.tests.helpers import register_user_for_course
from freedom_ls.learner_progress.attempts import (
    START_REUSE_WINDOW,
    AttemptDecision,
    AttemptRefusal,
    get_latest_incomplete,
    get_or_create_incomplete,
)
from freedom_ls.learner_progress.mark_moderation import moderate_mark
from freedom_ls.learner_progress.models import CourseFormAttempt
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.tests.retire import retire

if TYPE_CHECKING:
    # Stub-only: the test client's response carries `context`, which a plain
    # HttpResponse does not.
    from django.test.client import _MonkeyPatchedWSGIResponse

# Form-runner view tests: stale-attempt safety net, runner context, form_submit_and_exit.


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_quiz_form(*, submit_on_exit=False):
    """Create a minimal quiz form with one page and two questions."""
    form = FormFactory(
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=70,
        submit_on_exit=submit_on_exit,
    )
    page = FormPageFactory(form=form, order=0)
    q1 = FormQuestionFactory(form_page=page, type="multiple_choice", order=0)
    QuestionOptionFactory(question=q1, correct=True)
    QuestionOptionFactory(question=q1, correct=False)
    q2 = FormQuestionFactory(form_page=page, type="multiple_choice", order=1)
    QuestionOptionFactory(question=q2, correct=True)
    QuestionOptionFactory(question=q2, correct=False)
    return form


def _make_two_page_form(*, submit_on_exit=False):
    """Create a form with two pages, one question each."""
    form = FormFactory(
        strategy=FormStrategy.CATEGORY_VALUE_SUM, submit_on_exit=submit_on_exit
    )
    page1 = FormPageFactory(form=form, order=0)
    q1 = FormQuestionFactory(form_page=page1, type="multiple_choice", order=0)
    QuestionOptionFactory(question=q1, correct=True)

    page2 = FormPageFactory(form=form, order=1)
    q2 = FormQuestionFactory(form_page=page2, type="multiple_choice", order=0)
    QuestionOptionFactory(question=q2, correct=True)
    return form, [page1, page2], [q1, q2]


def _exit_url(course: Course) -> str:
    return reverse(
        "learner_interface:form_submit_and_exit",
        kwargs={"course_slug": course.slug, "index": 1},
    )


# ---------------------------------------------------------------------------
# form_submit_and_exit
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_form_submit_and_exit_post_completes_attempt_and_redirects(
    mock_site_context, client
):
    """POST to form_submit_and_exit completes an incomplete attempt and redirects to results."""
    user = UserFactory()
    form = FormFactory(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    incomplete = form_attempt(course, user, form)
    assert incomplete.completed_time is None

    client.force_login(user)
    url = reverse(
        "learner_interface:form_submit_and_exit",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.post(url)

    incomplete.refresh_from_db()
    assert incomplete.completed_time is not None

    assert response.status_code == 302
    expected_redirect = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    assert response["Location"] == expected_redirect


@pytest.mark.django_db
def test_form_submit_and_exit_get_returns_405(mock_site_context, client):
    """GET to form_submit_and_exit is rejected with 405."""
    user = UserFactory()
    form = FormFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    url = reverse(
        "learner_interface:form_submit_and_exit",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)
    assert response.status_code == 405


@pytest.mark.django_db
def test_form_submit_and_exit_with_no_incomplete_attempt_still_redirects(
    mock_site_context, client
):
    """POST to form_submit_and_exit when there is no incomplete attempt still redirects to results."""
    user = UserFactory()
    form = FormFactory(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    # No incomplete attempt

    client.force_login(user)
    url = reverse(
        "learner_interface:form_submit_and_exit",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.post(url)

    assert response.status_code == 302
    expected_redirect = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    assert response["Location"] == expected_redirect


@pytest.mark.django_db
def test_form_submit_and_exit_does_not_finalise_save_on_exit_form(
    mock_site_context, client
):
    """A direct POST must not force-complete a save-on-exit form's attempt.

    The exit dialog only renders this POST for submit-on-exit forms, but the
    endpoint is reachable directly. Save-on-exit forms promise the attempt is
    saved (resumable), not scored, so the attempt stays incomplete and the
    learner is sent back to the form start screen.
    """
    user = UserFactory()
    form = FormFactory(submit_on_exit=False)
    course = course_with_form(form)
    register_user_for_course(course, user)
    incomplete = form_attempt(course, user, form)
    assert incomplete.completed_time is None

    client.force_login(user)
    url = reverse(
        "learner_interface:form_submit_and_exit",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.post(url)

    incomplete.refresh_from_db()
    assert incomplete.completed_time is None

    assert response.status_code == 302
    expected_redirect = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    assert response["Location"] == expected_redirect


@pytest.mark.django_db
def test_form_submit_and_exit_requires_login(mock_site_context, client):
    """Unauthenticated POST to form_submit_and_exit redirects to login."""
    form = FormFactory()
    course = course_with_form(form)

    url = reverse(
        "learner_interface:form_submit_and_exit",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.post(url)
    assert response.status_code == 302
    assert "/login" in response["Location"] or "/accounts" in response["Location"]


# ---------------------------------------------------------------------------
# answered_count reflects only persisted answers
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_answered_count_reflects_only_persisted_answers_after_page_advance(
    mock_site_context, client
):
    """
    After answering page 1 and advancing (saving), answered_count on page 2 reflects
    those persisted answers from page 1. Answers typed on page 2 (not yet saved) are
    not counted.
    """
    user = UserFactory()
    form, _pages, questions = _make_two_page_form()
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)

    # Start the form — creates a FormProgress
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    # Get the form_progress that was created
    form_progress = get_latest_incomplete(
        course_progress_record(course, user), collection_item_for(course, form)
    )
    assert form_progress is not None

    # POST page 1 to save the answer (this persists q1's answer)
    correct_option = questions[0].options.filter(correct=True).first()
    page1_url = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
    )
    client.post(page1_url, {f"question_{questions[0].id}": str(correct_option.id)})

    # Now on page 2, GET the runner page
    page2_url = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 2},
    )
    response = client.get(page2_url)

    assert response.status_code == 200
    # answered_count should be 1 (only persisted from page 1)
    assert response.context["answered_count"] == 1


@pytest.mark.django_db
def test_saving_the_first_page_of_a_two_page_form_leaves_the_attempt_in_progress(
    mock_site_context, client
):
    user = UserFactory()
    form, _pages, questions = _make_two_page_form()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    option = questions[0].options.filter(correct=True).first()

    client.post(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
        ),
        {f"question_{questions[0].id}": str(option.id)},
    )

    (attempt,) = CourseFormAttempt.objects.filter(
        course_progress=course_progress_record(course, user)
    )
    (row,) = get_course_index(user, course, can_access_content=True)
    assert attempt.form_progress.completed_time is None
    assert row["status"] == "IN_PROGRESS"


@pytest.mark.django_db
def test_runner_page_title_names_the_form_and_course(mock_site_context, client):
    """The runner page's <title> used to render empty; it now names the form and course."""
    user = UserFactory()
    form = _make_quiz_form()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    response = client.get(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
        )
    )

    match = re.search(r"<title>(.*?)</title>", response.content.decode(), re.S)
    assert match is not None
    title = " ".join(html.unescape(match.group(1)).split())
    assert title.startswith(f"{form.title} — {course.title}")


@pytest.mark.django_db
def test_answered_count_does_not_include_unsaved_page_edits(mock_site_context, client):
    """
    answered_count reflects only persisted answers. A fresh GET to page 2
    with no answers submitted yet shows answered_count == 0.
    """
    user = UserFactory()
    form, _pages, _questions = _make_two_page_form()
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)

    # Start form
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    # GET page 1 without submitting any answers
    page1_url = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
    )
    response = client.get(page1_url)

    assert response.status_code == 200
    # No answers persisted yet
    assert response.context["answered_count"] == 0


@pytest.mark.django_db
def test_answered_other_pages_excludes_current_page_questions(
    mock_site_context, client
):
    """
    answered_other_pages is the base for the live client-side count: it counts
    persisted answers for questions NOT on the current page, so the current
    page's own answers are not double-counted by the live in-browser tally.

    After saving page 1, the final page (page 2) sees that one persisted answer
    as a base of 1; revisiting page 1 sees a base of 0 (its own answer is on the
    current page).
    """
    user = UserFactory()
    form, _pages, questions = _make_two_page_form()
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    # Persist page 1's answer.
    correct_option = questions[0].options.filter(correct=True).first()
    page1_url = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
    )
    client.post(page1_url, {f"question_{questions[0].id}": str(correct_option.id)})

    # On the final page, page 1's persisted answer is "another page" → base 1.
    page2_url = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 2},
    )
    assert client.get(page2_url).context["answered_other_pages"] == 1

    # Back on page 1, its own persisted answer is on the current page → base 0.
    assert client.get(page1_url).context["answered_other_pages"] == 0


# ---------------------------------------------------------------------------
# stale-attempt safety net: returning to submit-on-exit form finalises stale attempt
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_view_form_finalises_stale_incomplete_for_submit_on_exit(
    mock_site_context, client
):
    """
    Visiting the start screen (view_form) for a submit-on-exit form when an
    incomplete attempt exists finalises it: the start screen no longer offers 'Continue'.
    """
    user = UserFactory()
    form = FormFactory(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)

    # Create a stale incomplete attempt
    incomplete = form_attempt(course, user, form)
    assert incomplete.completed_time is None

    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200

    # The stale attempt must be finalised
    incomplete.refresh_from_db()
    assert incomplete.completed_time is not None

    # The buttons must not offer "Continue" (no incomplete attempt remains)
    buttons = response.context["buttons"]
    button_actions = [b["action"] for b in buttons]
    assert "continue" not in button_actions


@pytest.mark.django_db
def test_form_start_finalises_stale_incomplete_for_submit_on_exit(
    mock_site_context, client
):
    """
    form_start for a submit-on-exit form when an incomplete attempt exists
    finalises the stale attempt and creates a fresh one.
    """
    user = UserFactory()
    form = FormFactory(submit_on_exit=True, strategy=FormStrategy.CATEGORY_VALUE_SUM)
    page = FormPageFactory(form=form, order=0)
    FormQuestionFactory(form_page=page, type="multiple_choice", order=0)
    course = course_with_form(form)
    register_user_for_course(course, user)

    # Create a stale incomplete attempt
    stale = form_attempt(course, user, form)
    assert stale.completed_time is None
    FormProgress.objects.filter(pk=stale.pk).update(
        start_time=timezone.now() - START_REUSE_WINDOW - timedelta(seconds=1)
    )

    client.force_login(user)
    url = reverse(
        "learner_interface:form_start",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    client.get(url)

    # Stale attempt is finalised
    stale.refresh_from_db()
    assert stale.completed_time is not None

    # A fresh attempt was created
    all_incomplete = CourseFormAttempt.objects.filter(
        course_progress=course_progress_record(course, user),
        collection_item=collection_item_for(course, form),
        form_progress__completed_time__isnull=True,
    )
    assert all_incomplete.count() == 1
    assert all_incomplete.first().pk != stale.pk


def _quiz_start_screen_after_leaving(
    client: Client, *, presence_timeout_seconds: int | None
) -> FormProgress:
    """Open the start screen of a submit-on-exit quiz the learner left open, and
    return that sitting."""
    user = UserFactory()
    form = FormFactory(
        strategy=FormStrategy.QUIZ,
        submit_on_exit=True,
        presence_timeout_seconds=presence_timeout_seconds,
    )
    course = course_with_form(form)
    register_user_for_course(course, user)
    sitting: FormProgress = form_attempt(course, user, form)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    sitting.refresh_from_db()
    return sitting


@pytest.mark.django_db
def test_a_submit_on_exit_quiz_with_no_presence_timeout_keeps_the_lazy_finalise(
    mock_site_context, client
):
    sitting = _quiz_start_screen_after_leaving(client, presence_timeout_seconds=None)

    assert sitting.completed_time is not None


@pytest.mark.django_db
def test_a_submit_on_exit_quiz_under_a_timeout_is_resumed_inside_the_timeout(
    mock_site_context, client
):
    sitting = _quiz_start_screen_after_leaving(client, presence_timeout_seconds=150)

    assert sitting.completed_time is None


@pytest.mark.django_db
def test_view_form_save_on_exit_does_not_finalise_incomplete(mock_site_context, client):
    """
    For a save-on-exit form (default), visiting the start screen leaves
    the incomplete attempt intact and still offers 'Continue'.
    """
    user = UserFactory()
    form = FormFactory(submit_on_exit=False)
    course = course_with_form(form)
    register_user_for_course(course, user)

    incomplete = form_attempt(course, user, form)

    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200

    incomplete.refresh_from_db()
    assert incomplete.completed_time is None

    buttons = response.context["buttons"]
    button_actions = [b["action"] for b in buttons]
    assert "continue" in button_actions


# ---------------------------------------------------------------------------
# view_form context (start screen)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_view_form_context_includes_question_count_and_page_count(
    mock_site_context, client
):
    """view_form provides question_count and page_count in context."""
    user = UserFactory()
    form = FormFactory()
    page1 = FormPageFactory(form=form, order=0)
    FormQuestionFactory(form_page=page1, order=0)
    FormQuestionFactory(form_page=page1, order=1)
    page2 = FormPageFactory(form=form, order=1)
    FormQuestionFactory(form_page=page2, order=0)
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.context["question_count"] == 3
    assert response.context["page_count"] == 2


def _setting_value(content: str, name: str) -> str:
    """The text of a start-page settings row's value."""
    [row] = lxml.html.fromstring(content).xpath(
        f"//*[@data-testid='quiz-setting-{name}']"
    )
    return " ".join(row.xpath("./dd")[0].text_content().split())


@pytest.mark.django_db
def test_form_start_page_shows_question_and_page_counts(mock_site_context, client):
    """The rendered start screen names the question and page counts."""
    user = UserFactory()
    form = FormFactory()
    page1 = FormPageFactory(form=form, order=0)
    FormQuestionFactory(form_page=page1, order=0)
    FormQuestionFactory(form_page=page1, order=1)
    page2 = FormPageFactory(form=form, order=1)
    FormQuestionFactory(form_page=page2, order=0)
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)
    content = response.content.decode()

    assert (_setting_value(content, "questions"), _setting_value(content, "pages")) == (
        "3",
        "2",
    )


@pytest.mark.django_db
def test_form_start_page_counts_one_question_and_one_page_for_a_minimal_form(
    mock_site_context, client
):
    """A one-question, one-page form lists one question and one page."""
    user = UserFactory()
    form = FormFactory()
    page = FormPageFactory(form=form, order=0)
    FormQuestionFactory(form_page=page, order=0)
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)
    content = response.content.decode()

    assert (_setting_value(content, "questions"), _setting_value(content, "pages")) == (
        "1",
        "1",
    )


@pytest.mark.django_db
def test_form_subtitle_renders_as_eyebrow(mock_site_context, client):
    """A form with a subtitle renders that text inside a <p> above its title."""
    user = UserFactory()
    form = FormFactory(subtitle="Section One")
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)
    content = response.content.decode()

    pattern = (
        rf"<p[^>]*>\s*{re.escape(form.subtitle)}\s*</p>\s*"
        rf"<h1[^>]*>\s*{re.escape(str(form.title))}"
    )
    assert re.search(pattern, content, re.DOTALL)


@pytest.mark.django_db
def test_form_without_subtitle_renders_no_eyebrow(mock_site_context, client):
    """A form with a blank subtitle renders no empty eyebrow element."""
    user = UserFactory()
    form = FormFactory(subtitle="")
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)
    content = response.content.decode()

    h1_match = re.search(rf"<h1[^>]*>\s*{re.escape(str(form.title))}", content)
    assert h1_match is not None
    preceding = content[: h1_match.start()].rstrip()
    assert not preceding.endswith("</p>")


@pytest.mark.django_db
def test_view_form_start_screen_title_in_tab_but_not_duplicated(
    mock_site_context, client
):
    """The form start screen names the form in the browser <title> only once.

    The start screen renders its own in-content title (eyebrow + <h1>), so the
    shared header `page_title` block is intentionally omitted to avoid a
    duplicate visible heading. The `item_head_title` block must remain, however,
    so the browser tab still names the form rather than starting with " — ".
    """
    user = UserFactory()
    form = FormFactory(title="Distinctive Form Title")
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    content = response.content.decode()

    # Browser tab title names the form (item_head_title block).
    head_title = content.split("<title>")[1].split("</title>")[0]
    assert "Distinctive Form Title" in head_title
    assert not head_title.lstrip().startswith("—")

    # The shared header title wrapper is present but does not duplicate the
    # in-content heading.
    page_title_wrapper = content.split('id="page-title"')[1].split("</hgroup>")[0]
    assert "Distinctive Form Title" not in page_title_wrapper


# ---------------------------------------------------------------------------
# runner context: no-store header, total_question_count, submit_and_exit_url
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_form_fill_page_sets_cache_control_no_store(mock_site_context, client):
    """GET to form_fill_page includes Cache-Control: no-store header."""
    user = UserFactory()
    form, _pages, _questions = _make_two_page_form()
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    # Start the form first so a FormProgress exists
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    url = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.get("Cache-Control") == "no-store"


@pytest.mark.django_db
def test_form_fill_page_context_includes_total_question_count(
    mock_site_context, client
):
    """form_fill_page context includes total_question_count."""
    user = UserFactory()
    form, _pages, _questions = _make_two_page_form()
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    url = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.context["total_question_count"] == 2  # 1 question per page, 2 pages


@pytest.mark.django_db
def test_form_fill_page_context_includes_submit_and_exit_url(mock_site_context, client):
    """form_fill_page context includes submit_and_exit_url."""
    user = UserFactory()
    form, _pages, _questions = _make_two_page_form()
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    url = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    expected_exit_url = reverse(
        "learner_interface:form_submit_and_exit",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    assert response.context["submit_and_exit_url"] == expected_exit_url


def _save_exit_url(course: Course) -> str:
    return reverse(
        "learner_interface:form_save_and_exit",
        kwargs={"course_slug": course.slug, "index": 1},
    )


def _start_save_on_exit_form(client: Client, user: User, form: Form) -> Course:
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    return course


@pytest.mark.django_db
def test_save_on_exit_dialog_posts_the_page_form_to_save_and_exit(
    mock_site_context, client
):
    """ "Leave and save" submits the runner page form to the save-and-exit URL.

    The button's formaction comes from a context variable: a `{% url %}` tag on
    a cotton tag's continuation line would be passed through literally.
    """
    user = UserFactory()
    form, _pages, _questions = _make_two_page_form(submit_on_exit=False)
    course = _start_save_on_exit_form(client, user, form)

    response = client.get(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
        )
    )

    assert response.status_code == 200
    content = response.content.decode()
    document = lxml.html.fromstring(content)
    buttons = document.cssselect('[data-testid="leave-and-save-button"]')
    assert len(buttons) == 1
    assert buttons[0].get("formaction") == _save_exit_url(course)
    assert buttons[0].get("form") == "runner-page-form"
    assert buttons[0].get("type") == "submit"
    assert buttons[0].get("formnovalidate") is not None
    assert "{% url" not in content


def _runner_page_document(
    client: Client, *, submit_on_exit: bool, page_number: int
) -> lxml.html.HtmlElement:
    """The rendered runner page of a started two-page form."""
    user = UserFactory()
    form, _pages, _questions = _make_two_page_form(submit_on_exit=submit_on_exit)
    course = _start_save_on_exit_form(client, user, form)
    if page_number == 2:
        # Page 2 opens once page 1 is saved.
        client.post(
            reverse(
                "learner_interface:form_fill_page",
                kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
            ),
            {},
        )
    response = client.get(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={
                "course_slug": course.slug,
                "index": 1,
                "page_number": page_number,
            },
        )
    )
    assert response.status_code == 200
    return lxml.html.fromstring(response.content.decode())


def _has_busy_label(control: lxml.html.HtmlElement) -> bool:
    return len(control.cssselect("[data-loading-label]")) == 1


@pytest.mark.django_db
def test_runner_controls_on_an_intermediate_page_render_the_busy_label(
    mock_site_context, client
):
    document = _runner_page_document(client, submit_on_exit=False, page_number=1)

    next_button = document.cssselect('button[x-ref="nextButton"]')
    leave = document.cssselect('[data-testid="leave-and-save-button"]')
    assert len(next_button) == 1
    assert _has_busy_label(next_button[0])
    assert next_button[0].get("form") == "runner-page-form"
    assert next_button[0].get("type") == "submit"
    assert len(leave) == 1
    assert _has_busy_label(leave[0])


@pytest.mark.django_db
def test_runner_controls_on_the_final_page_render_the_busy_label(
    mock_site_context, client
):
    document = _runner_page_document(client, submit_on_exit=True, page_number=2)

    previous = document.cssselect("a[data-testid='runner-previous-button']")
    next_button = document.cssselect('button[x-ref="nextButton"]')
    submit = document.cssselect("button[x-ref='submitButton']")
    leave = document.cssselect('[data-testid="leave-and-submit-button"]')
    assert len(previous) == 1
    assert _has_busy_label(previous[0])
    assert previous[0].get("href")
    assert len(next_button) == 1
    assert _has_busy_label(next_button[0])
    assert len(submit) == 1
    assert _has_busy_label(submit[0])
    assert len(leave) == 1
    assert _has_busy_label(leave[0])


@pytest.mark.django_db
def test_runner_page_dots_dim_while_busy_and_stay_links(mock_site_context, client):
    document = _runner_page_document(client, submit_on_exit=False, page_number=2)

    dots = document.cssselect('[aria-label="Form pages"] a')
    assert dots
    for dot in dots:
        assert "[&[data-busy]]:opacity-" in dot.get("class")
        assert dot.get("href")
        assert dot.get("x-on:click") == "markBusy"


@pytest.mark.django_db
def test_save_and_exit_stores_the_posted_page_and_keeps_the_sitting_open(
    mock_site_context, client
):
    user = UserFactory()
    form, _pages, questions = _make_two_page_form(submit_on_exit=False)
    course = _start_save_on_exit_form(client, user, form)
    client.post(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
        ),
        {f"question_{questions[0].id}": str(questions[0].options.first().id)},
    )

    response = client.post(
        _save_exit_url(course),
        {
            "page_number": "2",
            f"question_{questions[1].id}": str(questions[1].options.first().id),
        },
    )

    assert response.status_code == 302
    assert response.url == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.completed_time is None
    assert set(attempt.answers.values_list("question_id", flat=True)) == {
        questions[0].id,
        questions[1].id,
    }


@pytest.mark.django_db
def test_save_and_exit_does_not_enforce_required_answers(mock_site_context, client):
    user = UserFactory()
    form = _make_quiz_form(submit_on_exit=False)
    page = form.pages.first()
    page.questions.update(required=True)
    course = _start_save_on_exit_form(client, user, form)
    q1, _q2 = list(page.questions.all())

    response = client.post(
        _save_exit_url(course),
        {"page_number": "1", f"question_{q1.id}": str(q1.options.get(correct=True).id)},
    )

    assert response.status_code == 302
    assert response.url == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.completed_time is None
    assert set(attempt.answers.values_list("question_id", flat=True)) == {q1.id}


@pytest.mark.django_db
def test_save_and_exit_without_a_page_number_saves_nothing_and_redirects(
    mock_site_context, client
):
    user = UserFactory()
    form, _pages, _questions = _make_two_page_form(submit_on_exit=False)
    course = _start_save_on_exit_form(client, user, form)

    response = client.post(_save_exit_url(course), {"page_number": "not a page"})

    assert response.status_code == 302
    assert response.url == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.completed_time is None
    assert not attempt.answers.exists()


def _number_and_choice_form() -> tuple[Form, FormQuestion, FormQuestion]:
    form = cast(
        Form,
        FormFactory(strategy=FormStrategy.QUIZ, submit_on_exit=False),
    )
    page = FormPageFactory(form=form, order=0)
    choice = cast(
        FormQuestion,
        FormQuestionFactory(
            form_page=page, type="multiple_choice", order=0, required=False
        ),
    )
    QuestionOptionFactory(question=choice, correct=True)
    number = cast(
        FormQuestion,
        FormQuestionFactory(form_page=page, type="number", order=1, required=False),
    )
    return form, choice, number


@pytest.mark.django_db
def test_save_and_exit_reports_a_rejected_answer_on_the_start_page(
    mock_site_context, client
):
    user = UserFactory()
    form, choice, number = _number_and_choice_form()
    course = _start_save_on_exit_form(client, user, form)

    response = client.post(
        _save_exit_url(course),
        {
            "page_number": "1",
            f"question_{choice.id}": str(choice.options.get().id),
            f"question_{number.id}": "not a number",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    attempt = FormProgress.objects.get(user=user, form=form)
    assert set(attempt.answers.values_list("question_id", flat=True)) == {choice.id}
    start_page = client.get(response.url)
    assert (
        "Some answers on the page you left weren&#x27;t saved. "
        "Enter them again when you continue."
    ) in start_page.content.decode()


@pytest.mark.django_db
def test_save_and_exit_with_no_rejected_answer_shows_no_message(
    mock_site_context, client
):
    user = UserFactory()
    form, choice, number = _number_and_choice_form()
    FormQuestion.objects.filter(id=number.id).update(required=True)
    course = _start_save_on_exit_form(client, user, form)

    response = client.post(
        _save_exit_url(course),
        {"page_number": "1", f"question_{choice.id}": str(choice.options.get().id)},
    )

    assert response.status_code == 302
    start_page = client.get(response.url)
    assert "weren&#x27;t saved" not in start_page.content.decode()
    assert "weren't saved" not in start_page.content.decode()


@pytest.mark.django_db
def test_save_and_exit_on_a_submit_on_exit_form_stores_nothing(
    mock_site_context, client
):
    user = UserFactory()
    form, _pages, questions = _make_two_page_form(submit_on_exit=True)
    course = _start_save_on_exit_form(client, user, form)

    response = client.post(
        _save_exit_url(course),
        {
            "page_number": "1",
            f"question_{questions[0].id}": str(questions[0].options.first().id),
        },
    )

    assert response.status_code == 302
    assert response.url == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.completed_time is None
    assert not attempt.answers.exists()


def _start_page_url(course: Course) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )


@pytest.mark.django_db
def test_save_and_exit_get_redirects_to_the_start_page_and_saves_nothing(
    mock_site_context, client
):
    user = UserFactory()
    form, _pages, _questions = _make_two_page_form(submit_on_exit=False)
    course = _start_save_on_exit_form(client, user, form)

    response = client.get(_save_exit_url(course))

    assert response.status_code == 302
    assert response.url == _start_page_url(course)
    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.completed_time is None
    assert not attempt.answers.exists()


@pytest.mark.django_db
def test_save_and_exit_after_login_lands_on_the_start_page(mock_site_context, client):
    """A Leave and save from an expired session goes through login, and the
    browser's GET of the login's next URL ends on the form's start page."""
    user = UserFactory()
    form, _pages, _questions = _make_two_page_form(submit_on_exit=False)
    course = _start_save_on_exit_form(client, user, form)
    client.logout()

    to_login = client.post(_save_exit_url(course), {"page_number": "1"})
    next_url = to_login.url.split("next=", 1)[1]
    client.force_login(user)
    response = client.get(next_url)

    assert next_url == _save_exit_url(course)
    assert response.status_code == 302
    assert response.url == _start_page_url(course)


@pytest.mark.django_db
def test_save_and_exit_requires_login(mock_site_context, client):
    form, _pages, _questions = _make_two_page_form(submit_on_exit=False)
    course = course_with_form(form)

    response = client.post(_save_exit_url(course), {"page_number": "1"})

    assert response.status_code == 302
    assert "login" in response.url


@pytest.mark.django_db
def test_form_fill_page_context_includes_submit_on_exit(mock_site_context, client):
    """form_fill_page context includes form.submit_on_exit."""
    user = UserFactory()
    form, _pages, _questions = _make_two_page_form(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    url = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.context["form"].submit_on_exit is True


# ---------------------------------------------------------------------------
# course_form_complete context: percentage for QUIZ
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_course_form_complete_includes_percentage_for_quiz(mock_site_context, client):
    """course_form_complete context includes percentage for QUIZ forms."""
    user = UserFactory()
    form = _make_quiz_form()
    course = course_with_form(form)
    register_user_for_course(course, user)

    # Create a completed form progress with a known score
    form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        scores={"score": 2, "max_score": 2},
    )

    client.force_login(user)
    url = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.context["percentage"] == 100


@pytest.mark.django_db
def test_course_form_complete_percentage_reflects_partial_score(
    mock_site_context, client
):
    """course_form_complete percentage is proportional to the score."""
    user = UserFactory()
    form = _make_quiz_form()
    course = course_with_form(form)
    register_user_for_course(course, user)

    form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 2},
    )

    client.force_login(user)
    url = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.context["percentage"] == 50


@pytest.mark.django_db
def test_course_form_complete_no_percentage_for_non_quiz(mock_site_context, client):
    """course_form_complete does not include percentage for non-QUIZ forms."""
    user = UserFactory()
    form = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    course = course_with_form(form)
    register_user_for_course(course, user)

    form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        scores={"Uncategorized": {"score": 1, "max_score": 1, "sub_categories": {}}},
    )

    client.force_login(user)
    url = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    # The quiz score ring (which surfaces a percentage) is only rendered for
    # QUIZ forms. The surrounding course chrome exposes its own course-progress
    # `percentage`, so assert on the rendered quiz element rather than the
    # aggregated template context.
    assert b'data-testid="quiz-percentage"' not in response.content


@pytest.mark.django_db
def test_course_form_complete_renders_incorrect_checkbox_answer_with_every_selection(
    mock_site_context, client
):
    """Regression test for the exact-match scoring fix: a learner who ticks every option on
    a checkbox question is now correctly marked wrong, and the incorrect-answers block
    renders every option the learner selected, not just the one that used to short-circuit
    the old any-correct-option rule."""
    user = UserFactory()
    form = FormFactory(
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=70,
        quiz_show_incorrect=True,
    )
    course = course_with_form(form)
    register_user_for_course(course, user)

    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(
        form_page=page, type="checkboxes", order=0, question="Pick the primes"
    )
    correct_1 = QuestionOptionFactory(
        question=question, text="2", correct=True, order=0
    )
    correct_2 = QuestionOptionFactory(
        question=question, text="3", correct=True, order=1
    )
    wrong_1 = QuestionOptionFactory(question=question, text="4", correct=False, order=2)

    form_progress: FormProgress = form_attempt(course, user, form)
    answer = QuestionAnswerFactory(form_progress=form_progress, question=question)
    answer.selected_options.add(correct_1, correct_2, wrong_1)
    form_progress.complete()

    client.force_login(user)
    url = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.context["quiz_verdict"] == "failed"
    incorrect_answers = response.context["incorrect_answers"]
    assert [item["question"] for item in incorrect_answers] == [question]
    assert set(incorrect_answers[0]["learner_selected"]) == {
        correct_1,
        correct_2,
        wrong_1,
    }
    assert b'data-testid="incorrect-answers-section"' in response.content


def _completed_quiz_results_page(client, *, score, max_score, moderated_scores=None):
    """Complete a quiz that HAS a pass mark of 70% and return the results page."""
    user = UserFactory()
    form = _make_quiz_form()
    course = course_with_form(form)
    register_user_for_course(course, user)
    form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        scores={"score": score, "max_score": max_score},
        moderated_scores=moderated_scores,
    )
    client.force_login(user)
    return client.get(
        reverse(
            "learner_interface:course_form_complete",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )


@pytest.mark.django_db
def test_results_page_with_pass_mark_shows_passed_header(mock_site_context, client):
    response = _completed_quiz_results_page(client, score=2, max_score=2)

    tree = lxml.html.fromstring(response.content)
    assert response.context["quiz_verdict"] == "passed"
    (heading,) = tree.xpath("//h1[normalize-space()='Quiz passed']")
    assert heading.getparent().xpath(".//*[@data-icon='success']")
    assert not heading.getparent().xpath(".//p")


@pytest.mark.django_db
def test_results_page_with_pass_mark_shows_failed_header(mock_site_context, client):
    response = _completed_quiz_results_page(client, score=1, max_score=2)

    tree = lxml.html.fromstring(response.content)
    assert response.context["quiz_verdict"] == "failed"
    (heading,) = tree.xpath("//h1[normalize-space()='Quiz failed']")
    assert heading.getparent().xpath(".//*[@data-icon='error']")


@pytest.mark.django_db
def test_results_page_has_no_bordered_banner_or_accent_strip(mock_site_context, client):
    response = _completed_quiz_results_page(client, score=1, max_score=2)

    content = response.content.decode()
    assert "border-error/30" not in content
    assert "h-1.5 bg-error" not in content


@pytest.mark.django_db
def test_results_page_with_failed_verdict_offers_a_retry(mock_site_context, client):
    response = _completed_quiz_results_page(client, score=1, max_score=2)

    assert "Retry quiz" in response.content.decode()


@pytest.mark.django_db
def test_results_page_with_failed_verdict_names_the_pass_mark_only(
    mock_site_context, client
):
    response = _completed_quiz_results_page(client, score=1, max_score=2)

    tree = lxml.html.fromstring(response.content)
    (heading,) = tree.xpath("//h1[normalize-space()='Quiz failed']")
    (line,) = heading.getparent().xpath("./p")
    assert " ".join(line.text_content().split()) == "You needed 70% to pass."


# ---------------------------------------------------------------------------
# count_form_questions helper
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_count_form_questions_returns_total_across_all_pages(mock_site_context):
    """count_form_questions returns the total question count across all pages."""
    form = FormFactory()
    page1 = FormPageFactory(form=form, order=0)
    FormQuestionFactory(form_page=page1, order=0)
    FormQuestionFactory(form_page=page1, order=1)
    page2 = FormPageFactory(form=form, order=1)
    FormQuestionFactory(form_page=page2, order=0)

    assert count_form_questions(form) == 3


@pytest.mark.django_db
def test_count_form_questions_returns_zero_for_form_with_no_questions(
    mock_site_context,
):
    """count_form_questions returns 0 for a form with no questions."""
    form = FormFactory()
    assert count_form_questions(form) == 0


def _form_start_url(course: Course) -> str:
    return reverse(
        "learner_interface:form_start",
        kwargs={"course_slug": course.slug, "index": 1},
    )


@pytest.fixture
def started_quiz(
    mock_site_context: object, client: Client
) -> tuple[Course, Form, User]:
    """A registered, logged-in learner's quiz course with its form_start not yet visited."""
    user: User = UserFactory()
    form = _make_quiz_form()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    return course, form, user


def _served_paper_of_sitting(form: Form, user: User) -> ServedPaper | None:
    return cast(
        "ServedPaper | None",
        FormProgress.objects.get(form=form, user=user).served_paper,
    )


@pytest.mark.django_db
def test_form_start_on_a_quiz_writes_the_served_paper(started_quiz, client):
    course, form, user = started_quiz

    client.get(_form_start_url(course))

    served = _served_paper_of_sitting(form, user)
    assert served is not None
    assert [page["id"] for page in served["pages"]] == [
        str(page.id) for page in form.pages.all()
    ]


@pytest.mark.django_db
def test_a_second_form_start_leaves_the_served_paper_equal(started_quiz, client):
    course, form, user = started_quiz
    client.get(_form_start_url(course))
    first = _served_paper_of_sitting(form, user)

    client.get(_form_start_url(course))

    assert _served_paper_of_sitting(form, user) == first


@pytest.mark.django_db
def test_reordering_pages_after_form_start_leaves_the_served_paper_equal(
    started_quiz, client
):
    course, form, user = started_quiz
    FormPageFactory(form=form, order=1)
    client.get(_form_start_url(course))
    first = _served_paper_of_sitting(form, user)
    FormPage.objects.filter(form=form, order=0).update(order=5)

    client.get(_form_start_url(course))

    assert _served_paper_of_sitting(form, user) == first


@pytest.mark.django_db
def test_form_start_on_a_non_quiz_form_leaves_the_served_paper_null(
    mock_site_context, client
):
    user = UserFactory()
    form, _, _ = _make_two_page_form()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    client.get(_form_start_url(course))

    assert _served_paper_of_sitting(form, user) is None


def _paperless_quiz_sitting(client: Client) -> tuple[Course, Form, FormProgress]:
    """A logged-in learner's open quiz sitting that has no served paper yet."""
    user = UserFactory()
    form = _make_quiz_form()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    sitting = form_attempt(course, user, form)
    return course, form, sitting


@pytest.mark.django_db
def test_form_fill_page_get_writes_the_served_paper_of_an_open_quiz_sitting(
    mock_site_context, client
):
    course, _form, sitting = _paperless_quiz_sitting(client)

    client.get(_fill_page_url(course, 1))

    sitting.refresh_from_db()
    assert sitting.served_paper is not None


@pytest.mark.django_db
def test_form_fill_page_post_writes_the_served_paper_of_an_open_quiz_sitting(
    mock_site_context, client
):
    course, _form, sitting = _paperless_quiz_sitting(client)

    client.post(_fill_page_url(course, 1), {})

    sitting.refresh_from_db()
    assert sitting.served_paper is not None


@pytest.mark.django_db
def test_form_submit_and_exit_writes_the_served_paper_of_an_open_quiz_sitting(
    mock_site_context, client
):
    course, _form, sitting = _paperless_quiz_sitting(client)
    Form.objects.filter(pk=sitting.form_id).update(submit_on_exit=True)

    client.post(_exit_url(course))

    sitting.refresh_from_db()
    assert sitting.served_paper is not None


@pytest.mark.django_db
def test_view_form_leaves_the_served_paper_null_and_shows_the_resume_page(
    mock_site_context, client
):
    course, _form, sitting = _paperless_quiz_sitting(client)

    response = client.get(_item_url(course))

    sitting.refresh_from_db()
    assert sitting.served_paper is None
    assert response.status_code == 200


@pytest.mark.django_db
def test_a_form_fill_page_request_refused_by_a_paused_course_writes_no_served_paper(
    mock_site_context, client
):
    course, _form, sitting = _paperless_quiz_sitting(client)
    CoursePauseFactory(course_progress=sitting.course_attempt.course_progress)

    client.get(_fill_page_url(course, 1))

    sitting.refresh_from_db()
    assert sitting.served_paper is None


@dataclass
class ServedRunner:
    """A quiz sitting whose pages are served 3, 1, 2 and page one's questions swapped."""

    course: Course
    form: Form
    sitting: FormProgress
    pages: list[FormPage]
    questions: dict[str, FormQuestion]


@pytest.fixture
def served_runner(mock_site_context: object, client: Client) -> ServedRunner:
    form = FormFactory(strategy=FormStrategy.QUIZ)
    pages: list[FormPage] = [
        FormPageFactory(form=form, order=order) for order in range(3)
    ]
    one_a: FormQuestion = FormQuestionFactory(
        form_page=pages[0], type="short_text", order=0, required=False
    )
    one_b: FormQuestion = FormQuestionFactory(
        form_page=pages[0], type="short_text", order=1, required=False
    )
    two: FormQuestion = FormQuestionFactory(
        form_page=pages[1], type="short_text", order=0, required=False
    )
    three: FormQuestion = FormQuestionFactory(
        form_page=pages[2], type="short_text", order=0, required=False
    )
    questions = {"one_a": one_a, "one_b": one_b, "two": two, "three": three}
    user = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    sitting = form_attempt(course, user, form)
    sitting.served_paper = served_paper_of(
        [
            (pages[2], [questions["three"]]),
            (pages[0], [questions["one_b"], questions["one_a"]]),
            (pages[1], [questions["two"]]),
        ]
    )
    sitting.save()
    return ServedRunner(course, form, sitting, pages, questions)


@pytest.mark.django_db
def test_form_start_redirects_to_the_first_served_pages_authored_number(
    served_runner, client
):
    response = client.get(_form_start_url(served_runner.course))

    assert response["Location"] == _fill_page_url(served_runner.course, 3)


@pytest.mark.django_db
def test_posting_a_page_redirects_to_the_next_served_page(served_runner, client):
    response = client.post(_fill_page_url(served_runner.course, 3), {})

    assert response["Location"] == _fill_page_url(served_runner.course, 1)


@pytest.mark.django_db
def test_the_runner_shows_served_page_and_question_numbers(served_runner, client):
    response = client.get(_fill_page_url(served_runner.course, 1))

    questions = served_runner.questions
    assert response.context["page_position"] == 2
    assert response.context["total_pages"] == 3
    assert response.context["question_positions"] == {
        questions["three"].id: 1,
        questions["one_b"].id: 2,
        questions["one_a"].id: 3,
        questions["two"].id: 4,
    }
    assert [child.id for child in response.context["page_children"]] == [
        questions["one_b"].id,
        questions["one_a"].id,
    ]


@pytest.mark.django_db
def test_previous_and_page_jump_urls_carry_authored_page_numbers(served_runner, client):
    course = served_runner.course

    response = client.get(_fill_page_url(course, 1))

    assert response.context["previous_page_url"] == _fill_page_url(course, 3)
    assert [
        (link["number"], link["url"]) for link in response.context["page_links"]
    ] == [
        (1, _fill_page_url(course, 3)),
        (2, _fill_page_url(course, 1)),
        (3, _fill_page_url(course, 2)),
    ]


@pytest.mark.django_db
def test_requesting_an_unserved_page_redirects_to_its_landing_page(
    served_runner, client
):
    pages, questions = served_runner.pages, served_runner.questions
    served_runner.sitting.served_paper = served_paper_of(
        [
            (pages[2], [questions["three"]]),
            (pages[0], [questions["one_b"], questions["one_a"]]),
        ]
    )
    served_runner.sitting.save()

    response = client.get(_fill_page_url(served_runner.course, 2))

    assert response.status_code == 302
    assert response["Location"] == _fill_page_url(served_runner.course, 3)


@pytest.mark.django_db
def test_a_second_get_of_a_page_shows_the_same_paper(served_runner, client):
    client.get(_fill_page_url(served_runner.course, 1))
    paper = _served_paper_of_sitting(served_runner.form, served_runner.sitting.user)

    client.get(_fill_page_url(served_runner.course, 1))

    assert (
        _served_paper_of_sitting(served_runner.form, served_runner.sitting.user)
        == paper
    )


@dataclass
class ServedOptions:
    """A one-page quiz sitting whose three option questions are served options reversed."""

    course: Course
    sitting: FormProgress
    questions: dict[str, FormQuestion]
    options: dict[str, list[QuestionOption]]


@pytest.fixture
def served_options_runner(mock_site_context: object, client: Client) -> ServedOptions:
    form = FormFactory(strategy=FormStrategy.QUIZ)
    page: FormPage = FormPageFactory(form=form, order=0)
    questions: dict[str, FormQuestion] = {}
    options: dict[str, list[QuestionOption]] = {}
    for order, question_type in enumerate(
        ["multiple_choice", "checkboxes", "dropdown"]
    ):
        question: FormQuestion = FormQuestionFactory(
            form_page=page, type=question_type, order=order, required=False
        )
        questions[question_type] = question
        options[question_type] = [
            QuestionOptionFactory(
                question=question, text=f"{question_type} {n}", order=n
            )
            for n in range(3)
        ]
    user = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    sitting = form_attempt(course, user, form)
    sitting.served_paper = served_paper_of(
        [(page, list(questions.values()))],
        {
            questions[kind]: [options[kind][2], options[kind][0], options[kind][1]]
            for kind in questions
        },
    )
    sitting.save()
    return ServedOptions(course, sitting, questions, options)


def _rendered_option_values(
    response: HttpResponse, question: FormQuestion
) -> list[str]:
    """The option ids a question's inputs carry, top to bottom."""
    document = lxml.html.fromstring(response.content)
    return [
        element.get("value")
        for element in document.cssselect(
            f"input[name='question_{question.id}'], "
            f"select[name='question_{question.id}'] option"
        )
        if element.get("value")
    ]


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["multiple_choice", "checkboxes", "dropdown"])
def test_each_option_question_renders_its_options_in_served_order(
    served_options_runner, client, kind
):
    options = served_options_runner.options[kind]

    response = client.get(_fill_page_url(served_options_runner.course, 1))

    assert _rendered_option_values(response, served_options_runner.questions[kind]) == [
        str(options[2].id),
        str(options[0].id),
        str(options[1].id),
    ]


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["multiple_choice", "checkboxes", "dropdown"])
def test_a_served_option_deleted_mid_sitting_is_not_rendered(
    served_options_runner, client, kind
):
    options = served_options_runner.options[kind]
    options[0].delete()

    response = client.get(_fill_page_url(served_options_runner.course, 1))

    assert _rendered_option_values(response, served_options_runner.questions[kind]) == [
        str(options[2].id),
        str(options[1].id),
    ]


@pytest.mark.django_db
def test_a_second_get_renders_the_same_option_order(served_options_runner, client):
    question = served_options_runner.questions["multiple_choice"]
    url = _fill_page_url(served_options_runner.course, 1)
    first = _rendered_option_values(client.get(url), question)

    second = client.get(url)

    assert _rendered_option_values(second, question) == first


@pytest.mark.django_db
def test_next_skips_a_served_page_deleted_mid_sitting(served_runner, client):
    served_runner.pages[0].delete()

    response = client.post(_fill_page_url(served_runner.course, 2), {})

    assert response["Location"] == _fill_page_url(served_runner.course, 1)


@pytest.mark.django_db
def test_resume_skips_a_served_page_deleted_mid_sitting(served_runner, client):
    served_runner.pages[2].delete()

    response = client.get(_form_start_url(served_runner.course))

    assert response["Location"] == _fill_page_url(served_runner.course, 1)


@pytest.mark.django_db
def test_resume_stays_on_the_furthest_page_shown_when_an_author_adds_a_page(
    served_runner, client
):
    """Served 3, 1, 2 and shown pages 3 and 1. A new first page renumbers
    page 1 to 2; the sitting still resumes on it."""
    client.get(_fill_page_url(served_runner.course, 3))
    client.get(_fill_page_url(served_runner.course, 1))
    served_runner.pages[0].form.pages.update(order=F("order") + 1)
    FormPageFactory(form=served_runner.pages[0].form, order=0)

    response = client.get(_form_start_url(served_runner.course))

    assert response["Location"] == _fill_page_url(served_runner.course, 2)


# ---------------------------------------------------------------------------
# A real shuffled paper, followed by every way the runner is requested
# ---------------------------------------------------------------------------

REQUEST_KINDS = ["first_get", "reload", "back_navigation", "htmx_post", "resume"]
OPTION_KINDS = ["multiple_choice", "checkboxes", "dropdown"]
STEM_TEXT = "Shared stem for the grouped questions"


@dataclass
class ShuffledQuiz:
    """A QUIZ with every shuffle knob on.

    The authored pages are, in order: a lone question, the page under test
    (a content block grouped with a multiple-choice question, then a
    checkboxes and a dropdown question) and another lone question.
    """

    course: Course
    form: Form
    user: User
    pages: list[FormPage]
    stem: FormContent
    questions: dict[str, FormQuestion]
    options: dict[str, list[QuestionOption]]
    # The seed the fixture's sitting was served from, found by searching.
    first_seed: int = 0

    @property
    def paper(self) -> ServedPaper:
        paper = _served_paper_of_sitting(self.form, self.user)
        assert paper is not None
        return paper

    def authored_number(self, page_id: str) -> int:
        return [str(page.id) for page in self.pages].index(page_id) + 1

    def served_page_numbers(self, paper: ServedPaper | None = None) -> list[int]:
        """The authored page numbers, in the order the paper serves the pages."""
        paper = self.paper if paper is None else paper
        return [self.authored_number(page["id"]) for page in paper["pages"]]

    def served_question_ids(self) -> list[str]:
        """Every question id the paper serves, in served order across all pages."""
        question_ids = {str(question.id) for question in self.questions.values()}
        return [
            child_id
            for page in self.paper["pages"]
            for child_id in page["children"]
            if child_id in question_ids
        ]

    def served_children_of_page_under_test(
        self, paper: ServedPaper | None = None
    ) -> list[str]:
        paper = self.paper if paper is None else paper
        (page,) = [
            page for page in paper["pages"] if page["id"] == str(self.pages[1].id)
        ]
        return page["children"]

    def shuffles_everywhere_it_shows(self, paper: ServedPaper) -> bool:
        """Whether the paper serves the page under test first, authored page one
        last, and the page under test's children out of authored order.

        The tests only prove something when the paper differs from the authored
        order everywhere a shuffle could show.
        """
        served_pages = self.served_page_numbers(paper)
        return (
            served_pages[0] == 2
            and served_pages[-1] == 1
            and self.served_children_of_page_under_test(paper)
            != [
                str(self.stem.id),
                str(self.questions["multiple_choice"].id),
                str(self.questions["checkboxes"].id),
                str(self.questions["dropdown"].id),
            ]
        )


def _set_new_seed(monkeypatch: pytest.MonkeyPatch, seed: int) -> None:
    # The seed is read where the paper is written, so patching this one name
    # reaches the live request that writes it.
    monkeypatch.setattr("freedom_ls.form_engine.served_paper.new_seed", lambda: seed)


def _build_shuffled_quiz() -> ShuffledQuiz:
    # Fixed ids: the shuffle is scoped by page and question id, so a seed
    # gives the same paper on every run only when the ids are the same too.
    form = FormFactory(
        strategy=FormStrategy.QUIZ,
        shuffle_pages=True,
        shuffle_questions=True,
        shuffle_options=True,
    )
    pages: list[FormPage] = [
        FormPageFactory(form=form, order=order, id=UUID(int=order + 1))
        for order in range(3)
    ]
    stem: FormContent = FormContentFactory(
        form_page=pages[1], content=STEM_TEXT, order=0, group="stem", id=UUID(int=10)
    )
    specs: list[tuple[str, FormPage, str, int, str]] = [
        ("lone_first", pages[0], "multiple_choice", 0, ""),
        ("multiple_choice", pages[1], "multiple_choice", 1, "stem"),
        ("checkboxes", pages[1], "checkboxes", 2, ""),
        ("dropdown", pages[1], "dropdown", 3, ""),
        ("lone_last", pages[2], "multiple_choice", 0, ""),
    ]
    questions: dict[str, FormQuestion] = {}
    options: dict[str, list[QuestionOption]] = {}
    for number, (name, page, question_type, order, group) in enumerate(specs, 20):
        question: FormQuestion = FormQuestionFactory(
            id=UUID(int=number),
            form_page=page,
            type=question_type,
            order=order,
            group=group,
            required=True,
        )
        questions[name] = question
        correct_count = 2 if question_type == "checkboxes" else 1
        options[name] = [
            QuestionOptionFactory(
                question=question,
                text=f"{name} option {n}",
                order=n,
                correct=n < correct_count,
            )
            for n in range(4)
        ]
    user: User = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    return ShuffledQuiz(course, form, user, pages, stem, questions, options)


@pytest.fixture
def shuffled_quiz(
    mock_site_context: object, client: Client, monkeypatch: pytest.MonkeyPatch
) -> ShuffledQuiz:
    """The quiz with a sitting started on a seed whose paper serves the page
    under test first and authored page one last."""
    quiz = _build_shuffled_quiz()
    quiz.first_seed = seed_serving(quiz.form, quiz.shuffles_everywhere_it_shows)
    client.force_login(quiz.user)
    _set_new_seed(monkeypatch, quiz.first_seed)
    client.get(_form_start_url(quiz.course))
    assert quiz.shuffles_everywhere_it_shows(quiz.paper)
    return quiz


def _quiz_page_url(quiz: ShuffledQuiz, page_number: int) -> str:
    return _fill_page_url(quiz.course, page_number)


def _request_page_under_test(
    client: Client, quiz: ShuffledQuiz, request_kind: str
) -> HttpResponse:
    """Request the page under test the way `request_kind` reaches it.

    It is the first page the paper serves and the furthest the learner has
    reached, so resuming through `form_start` lands on it.
    """
    url = _quiz_page_url(quiz, 2)
    last_served_url = _quiz_page_url(quiz, quiz.served_page_numbers()[-1])
    if request_kind == "reload":
        client.get(url)
    elif request_kind == "back_navigation":
        client.get(last_served_url)
    elif request_kind == "resume":
        client.get(url)
        return cast(
            "HttpResponse", client.get(_form_start_url(quiz.course), follow=True)
        )
    if request_kind == "htmx_post":
        # Nothing answered, so the required questions refuse the page and it
        # is drawn again, over the same paper.
        response = client.post(url, {}, HTTP_HX_REQUEST="true")
        assert response.status_code == 422
        return cast("HttpResponse", response)
    response = client.get(url)
    assert response.status_code == 200
    return cast("HttpResponse", response)


def _rendered_child_ids(response: HttpResponse, quiz: ShuffledQuiz) -> list[str]:
    """The ids of the content block and questions drawn, top to bottom."""
    document = lxml.html.fromstring(response.content)
    nodes = document.xpath(
        "//fieldset//*[starts-with(@name, 'question_') and "
        "(self::select or self::input[@type='radio' or @type='checkbox'])]"
        f" | //p[contains(., '{STEM_TEXT}')]"
    )
    ids = [
        str(quiz.stem.id)
        if node.tag == "p"
        else node.get("name").removeprefix("question_")
        for node in nodes
    ]
    return list(dict.fromkeys(ids))


def _rendered_question_numbers(response: HttpResponse) -> list[tuple[str, str]]:
    """Each question's id and the number printed beside it, top to bottom."""
    document = lxml.html.fromstring(response.content)
    return [
        (
            fieldset.xpath(".//*[starts-with(@name, 'question_')]")[0]
            .get("name")
            .removeprefix("question_"),
            fieldset.xpath(".//legend/span")[0].text_content().strip(),
        )
        for fieldset in document.xpath(
            "//fieldset[.//*[starts-with(@name, 'question_')]]"
        )
    ]


@pytest.mark.django_db
@pytest.mark.parametrize("request_kind", REQUEST_KINDS)
def test_a_shuffled_pages_children_are_drawn_in_the_papers_order(
    shuffled_quiz: ShuffledQuiz,
    client: Client,
    request_kind: str,
) -> None:
    response = _request_page_under_test(client, shuffled_quiz, request_kind)

    assert (
        _rendered_child_ids(response, shuffled_quiz)
        == shuffled_quiz.served_children_of_page_under_test()
    )


@pytest.mark.django_db
@pytest.mark.parametrize("request_kind", REQUEST_KINDS)
def test_a_shuffled_pages_question_numbers_are_the_papers_positions(
    shuffled_quiz: ShuffledQuiz,
    client: Client,
    request_kind: str,
) -> None:
    served = shuffled_quiz.served_question_ids()
    on_page = [
        child_id
        for child_id in shuffled_quiz.served_children_of_page_under_test()
        if child_id in served
    ]

    response = _request_page_under_test(client, shuffled_quiz, request_kind)

    assert _rendered_question_numbers(response) == [
        (child_id, f"{served.index(child_id) + 1}.") for child_id in on_page
    ]


@pytest.mark.django_db
@pytest.mark.parametrize("option_kind", OPTION_KINDS)
@pytest.mark.parametrize("request_kind", REQUEST_KINDS)
def test_a_shuffled_questions_options_are_drawn_in_the_papers_order(
    shuffled_quiz: ShuffledQuiz,
    client: Client,
    request_kind: str,
    option_kind: str,
) -> None:
    question = shuffled_quiz.questions[option_kind]

    response = _request_page_under_test(client, shuffled_quiz, request_kind)

    assert (
        _rendered_option_values(response, question)
        == shuffled_quiz.paper["options"][str(question.id)]
    )


@pytest.mark.django_db
@pytest.mark.parametrize("option_kind", OPTION_KINDS)
def test_the_papers_option_order_differs_from_the_authored_order(
    shuffled_quiz: ShuffledQuiz,
    option_kind: str,
) -> None:
    question = shuffled_quiz.questions[option_kind]
    authored = [str(option.id) for option in shuffled_quiz.options[option_kind]]

    assert shuffled_quiz.paper["options"][str(question.id)] != authored


@pytest.mark.django_db
def test_no_element_reorders_the_shuffled_page_with_css(
    shuffled_quiz: ShuffledQuiz,
    client: Client,
) -> None:
    """A CSS `order` is the realistic way a page could show the shuffled order while the
    DOM keeps the authored one, so no element may carry one: the order the paper
    holds has to be the order of the markup."""
    response = _request_page_under_test(client, shuffled_quiz, "first_get")

    document = lxml.html.fromstring(response.content)
    inline_orders = [
        element.get("style")
        for element in document.xpath("//*[@style]")
        if re.search(r"(?<![\w-])order\s*:", element.get("style"))
    ]
    order_classes = [
        token
        for element in document.xpath("//*[@class]")
        for token in element.get("class").split()
        if token.rsplit(":", 1)[-1].lstrip("-").startswith("order-")
    ]
    assert inline_orders == []
    assert order_classes == []


@pytest.mark.django_db
def test_page_jump_links_carry_authored_numbers_in_the_papers_page_order(
    shuffled_quiz: ShuffledQuiz,
    client: Client,
) -> None:
    response = _request_page_under_test(client, shuffled_quiz, "first_get")

    assert [
        (link["number"], link["url"]) for link in response.context["page_links"]
    ] == [
        (position, _quiz_page_url(shuffled_quiz, authored))
        for position, authored in enumerate(shuffled_quiz.served_page_numbers(), 1)
    ]


@pytest.mark.django_db
def test_furthest_page_reached_follows_served_position_not_authored_number(
    shuffled_quiz: ShuffledQuiz,
    client: Client,
) -> None:
    last_served = shuffled_quiz.served_page_numbers()[-1]
    client.get(_quiz_page_url(shuffled_quiz, last_served))

    client.get(_quiz_page_url(shuffled_quiz, 2))

    sitting = FormProgress.objects.get(form=shuffled_quiz.form, user=shuffled_quiz.user)
    assert sitting.furthest_page_number(current_path(sitting)) == last_served


def _sit_to_the_end(
    client: Client, quiz: ShuffledQuiz, *, wrong: tuple[str, ...] = ()
) -> FormProgress:
    """Post every page in served order, so the last post completes the sitting.

    Each question gets its correct options, except the named ones, which get
    the last (wrong) option instead.
    """
    names = {str(question.id): name for name, question in quiz.questions.items()}
    client.get(_form_start_url(quiz.course))
    for page_number in quiz.served_page_numbers():
        data: dict[str, list[str]] = {}
        for question in quiz.pages[page_number - 1].questions.all():
            options = quiz.options[names[str(question.id)]]
            chosen = (
                [options[-1]]
                if names[str(question.id)] in wrong
                else [option for option in options if option.correct]
            )
            data[f"question_{question.id}"] = [str(option.id) for option in chosen]
        client.post(_quiz_page_url(quiz, page_number), data)
    sitting: FormProgress = FormProgress.objects.filter(
        form=quiz.form, user=quiz.user
    ).latest("start_time")
    return sitting


@pytest.mark.django_db
def test_a_resit_after_a_completed_sitting_gets_a_new_paper(
    shuffled_quiz: ShuffledQuiz,
    client: Client,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = _sit_to_the_end(client, shuffled_quiz)
    assert first.completed_time is not None
    first_paper = first.served_paper
    assert first_paper is not None
    second_seed = seed_serving(
        shuffled_quiz.form, lambda paper: paper["pages"] != first_paper["pages"]
    )
    _set_new_seed(monkeypatch, second_seed)

    client.get(_form_start_url(shuffled_quiz.course))

    sittings = FormProgress.objects.filter(
        form=shuffled_quiz.form, user=shuffled_quiz.user
    ).order_by("start_time")
    papers = [sitting.served_paper for sitting in sittings]
    assert [paper["seed"] for paper in papers] == [
        shuffled_quiz.first_seed,
        second_seed,
    ]
    assert papers[0]["pages"] != papers[1]["pages"]


@pytest.mark.django_db
def test_a_shuffled_sitting_scores_as_the_same_answers_on_an_unshuffled_sitting(
    shuffled_quiz: ShuffledQuiz,
    client: Client,
) -> None:
    wrong = ("dropdown", "lone_last")
    shuffled = _sit_to_the_end(client, shuffled_quiz, wrong=wrong)
    Form.objects.filter(pk=shuffled_quiz.form.pk).update(
        shuffle_pages=False, shuffle_questions=False, shuffle_options=False
    )
    second_user: User = UserFactory()
    register_user_for_course(shuffled_quiz.course, second_user)
    client.force_login(second_user)
    unshuffled_quiz = ShuffledQuiz(
        shuffled_quiz.course,
        shuffled_quiz.form,
        second_user,
        shuffled_quiz.pages,
        shuffled_quiz.stem,
        shuffled_quiz.questions,
        shuffled_quiz.options,
    )

    unshuffled = _sit_to_the_end(client, unshuffled_quiz, wrong=wrong)

    assert unshuffled_quiz.served_page_numbers() == [1, 2, 3]
    assert shuffled.scores is not None
    assert shuffled.scores == unshuffled.scores
    assert shuffled.scores["max_score"] == 5
    assert shuffled.scores["score"] == 3


# ---------------------------------------------------------------------------
# Runner page rendering (QA report bug fixes)
# ---------------------------------------------------------------------------


def _start_runner(client, user, form):
    """Register the user, force-login, and GET the runner fill page (following
    the form_start redirect). Returns the rendered fill-page response."""
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    start_url = reverse(
        "learner_interface:form_start",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    return client.get(start_url, follow=True)


@pytest.mark.django_db
def test_runner_page_loads_content_engine_alpine_components(mock_site_context, client):
    """The runner must load content_engine's Alpine components.

    Regression (QA report bug 1): the runner base only loaded
    learner_interface's Alpine components, so contentLightbox/onEscape were
    undefined — a markdown image in a question logged console errors and its
    lightbox covered the runner, blocking submission. The runner must include
    content_engine/js/alpine-components.js (like the normal course pages do).
    """
    user = UserFactory()
    form = _make_quiz_form()

    response = _start_runner(client, user, form)

    assert response.status_code == 200
    content = response.content.decode()
    assert "content_engine/js/alpine-components.js" in content


@pytest.mark.django_db
def test_runner_sr_only_heading_labels_pages_not_questions(mock_site_context, client):
    """The sr-only runner heading announces the page, not "Question".

    Regression (QA report bug 3): the heading rendered "<title> — Question
    {page} of {total}", mislabelling pages as questions. The numbers are page
    numbers, so the literal word must be "Page".
    """
    user = UserFactory()
    form = _make_quiz_form()

    response = _start_runner(client, user, form)

    assert response.status_code == 200
    content = response.content.decode()
    assert "— Page 1 of" in content
    assert "— Question 1 of" not in content


@pytest.mark.django_db
def test_final_page_submit_button_is_a_real_form_submit(mock_site_context, client):
    """No-JS fallback: the final-page primary button must be a real submit
    targeting the page form, so the attempt can be submitted (and server-side
    completed/scored) without JavaScript. With JS, x-on:click.prevent opens the
    review dialog instead, but the markup must degrade gracefully.
    """
    user = UserFactory()
    form = _make_quiz_form()  # single page → the runner GET lands on the final page

    response = _start_runner(client, user, form)

    assert response.status_code == 200
    content = response.content.decode()
    assert re.search(r'type="submit"\s+form="runner-page-form"', content)


@pytest.mark.django_db
def test_the_submit_dialog_is_drawn_only_on_the_final_page(mock_site_context, client):
    """The review dialog belongs to the end of the form. A page with more to
    come offers Next instead, and must not carry a second dialog that the exit
    focus trap could reach."""
    user = UserFactory()
    form, _pages, _questions = _make_two_page_form()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    first = client.get(_fill_page_url(course, 1)).content.decode()
    last = client.get(_fill_page_url(course, 2)).content.decode()

    assert 'aria-labelledby="submit-dialog-title"' not in first
    assert 'aria-labelledby="submit-dialog-title"' in last


# ---------------------------------------------------------------------------
# form_fill_page POST with no incomplete attempt
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_form_fill_page_post_with_no_incomplete_attempt_redirects(
    mock_site_context, client
):
    """POST to form_fill_page with no incomplete attempt redirects, not 500.

    get_latest_incomplete() returns None when there is no incomplete attempt
    (e.g. a submit-on-exit attempt was finalised by the stale-attempt safety
    net, or the page was reached without starting). The POST branch must not
    dereference None — it sends the learner back to the form start screen.
    """
    user = UserFactory()
    form = _make_quiz_form()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    # No FormProgress created — POST straight to the fill page.
    page_url = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
    )
    response = client.post(page_url)

    assert response.status_code == 302
    expected_redirect = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    assert response["Location"] == expected_redirect


@pytest.mark.django_db
def test_form_fill_page_get_with_no_incomplete_attempt_redirects(
    mock_site_context, client
):
    """GET to form_fill_page with no incomplete attempt redirects, not 500.

    get_latest_incomplete() returns None when there is no incomplete attempt
    (e.g. the form is already completed). The GET branch must guard this case
    exactly as the POST branch does, rather than dereferencing None and raising
    AttributeError ('NoneType' object has no attribute 'existing_answers_dict').
    """
    user = UserFactory()
    form = _make_quiz_form()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    # A completed attempt exists, so there is no incomplete attempt to resume.
    form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        scores={"score": 2, "max_score": 2},
    )

    page_url = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
    )
    response = client.get(page_url)

    assert response.status_code == 302
    expected_redirect = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    assert response["Location"] == expected_redirect


# ---------------------------------------------------------------------------
# previous-attempts summary shows up to the 5 latest attempts, newest first
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_view_form_previous_attempts_shows_multiple_newest_first(
    mock_site_context, client
):
    """The start-screen previous-attempts summary shows every completed attempt
    (more than one), ordered newest-first, when there are 5 or fewer."""
    user = UserFactory()
    form = _make_quiz_form()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    now = timezone.now()
    older = form_attempt(
        course,
        user,
        form,
        completed_time=now - timezone.timedelta(hours=2),
        scores={"score": 0, "max_score": 2},
    )
    middle = form_attempt(
        course,
        user,
        form,
        completed_time=now - timezone.timedelta(hours=1),
        scores={"score": 1, "max_score": 2},
    )
    most_recent = form_attempt(
        course,
        user,
        form,
        completed_time=now,
        scores={"score": 2, "max_score": 2},
    )

    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    completed = list(response.context["completed_form_progress"])
    assert completed == [most_recent, middle, older]


@pytest.mark.django_db
def test_view_form_previous_attempts_capped_at_five(mock_site_context, client):
    """When more than 5 attempts exist, only the 5 latest are shown."""
    user = UserFactory()
    form = _make_quiz_form()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    now = timezone.now()
    attempts = [
        form_attempt(
            course,
            user,
            form,
            completed_time=now - timezone.timedelta(hours=offset),
            scores={"score": 1, "max_score": 2},
        )
        for offset in range(7)
    ]
    # attempts[0] is newest (offset 0); attempts[6] is oldest.

    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    completed = list(response.context["completed_form_progress"])
    assert completed == attempts[:5]
    assert attempts[5] not in completed
    assert attempts[6] not in completed


# ---------------------------------------------------------------------------
# "Leave and submit" carries the current page's answers (QA report bug 2)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_submit_and_exit_scores_the_answers_posted_with_it(mock_site_context, client):
    """Leaving a submit-on-exit form scores the answers on the page being left.

    Regression (QA report bug 2): the exit dialog posted its own empty form, so
    the current page's answers were never persisted and the attempt — which a
    submit-on-exit form will not let the learner re-sit — locked in 0%.
    """
    user = UserFactory()
    form = _make_quiz_form(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    page = form.pages.first()
    q1, q2 = list(page.questions.all())
    client.post(
        _exit_url(course),
        {
            "page_number": "1",
            f"question_{q1.id}": str(q1.options.get(correct=True).id),
            f"question_{q2.id}": str(q2.options.get(correct=False).id),
        },
    )

    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.completed_time is not None
    assert attempt.scores == {"score": 1, "max_score": 2}


@pytest.mark.django_db
def test_submit_and_exit_does_not_enforce_required_answers(mock_site_context, client):
    """Leaving scores the attempt as it stands — a blank required question is
    not a gate on the way out, unlike the Next/Submit path."""
    user = UserFactory()
    form = _make_quiz_form(submit_on_exit=True)
    page = form.pages.first()
    page.questions.update(required=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    q1, _q2 = list(page.questions.all())
    response = client.post(
        _exit_url(course),
        {"page_number": "1", f"question_{q1.id}": str(q1.options.get(correct=True).id)},
    )

    assert response.status_code == 302
    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.scores == {"score": 1, "max_score": 2}


@pytest.mark.django_db
def test_submit_and_exit_leaves_other_pages_answers_alone(mock_site_context, client):
    """save_answers clears any question it is handed no answer for, so the exit
    endpoint must scope itself to the page that was actually posted."""
    user = UserFactory()
    form, _pages, questions = _make_two_page_form(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    # Persist page 1's answer the normal way, then leave from page 2.
    client.post(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
        ),
        {f"question_{questions[0].id}": str(questions[0].options.first().id)},
    )
    client.post(
        _exit_url(course),
        {
            "page_number": "2",
            f"question_{questions[1].id}": str(questions[1].options.first().id),
        },
    )

    attempt = FormProgress.objects.get(user=user, form=form)
    answered_question_ids = set(attempt.answers.values_list("question_id", flat=True))
    assert answered_question_ids == {questions[0].id, questions[1].id}


@pytest.mark.django_db
def test_submit_and_exit_without_a_page_number_still_completes(
    mock_site_context, client
):
    """A direct POST carrying no page context finalises what was already saved,
    exactly as it did before the exit dialog started posting answers."""
    user = UserFactory()
    form = _make_quiz_form(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    incomplete = get_or_create_incomplete(
        course_progress_record(course, user), collection_item_for(course, form)
    )

    client.force_login(user)
    response = client.post(_exit_url(course), {"page_number": "not a page"})

    incomplete.refresh_from_db()
    assert incomplete.completed_time is not None
    assert response.status_code == 302


@pytest.mark.django_db
def test_runner_page_form_carries_its_page_number(mock_site_context, client):
    """The runner page form names its page, so the exit endpoint — whose URL has
    no page in it — knows which questions the POST belongs to."""
    user = UserFactory()
    form = _make_quiz_form(submit_on_exit=True)

    response = _start_runner(client, user, form)

    assert response.status_code == 200
    assert re.search(
        r'<input[^>]*name="page_number"[^>]*value="1"', response.content.decode()
    )


@pytest.mark.django_db
def test_exit_dialog_leave_and_submit_targets_the_runner_page_form(
    mock_site_context, client
):
    """ "Leave and submit" must submit the runner page form, retargeted at the
    exit endpoint, rather than a second form that carries no answers."""
    user = UserFactory()
    form = _make_quiz_form(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    response = client.get(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
        )
    )

    assert response.status_code == 200
    content = response.content.decode()
    exit_url = _exit_url(course)

    # No second <form> posting to the exit endpoint with no fields in it.
    assert not re.search(rf'<form[^>]*\saction="{re.escape(exit_url)}"', content)

    button_match = re.search(
        r'<[^>]*data-testid="leave-and-submit-button"[^>]*>', content
    )
    assert button_match is not None
    button = button_match.group(0)
    assert 'form="runner-page-form"' in button
    assert f'formaction="{exit_url}"' in button
    # Leaving must not be blocked by the browser's required-field validation.
    assert "formnovalidate" in button


# ---------------------------------------------------------------------------
# Decorative badge icon must be hidden from assistive technology
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_form_start_badge_wrapper_is_hidden_from_assistive_technology(
    mock_site_context, client
):
    """The decorative badge icon next to the form title carries no
    information the title doesn't already convey, so its wrapper must be
    marked aria-hidden to keep it out of the accessibility tree."""
    user = UserFactory()
    form = FormFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)

    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)
    content = response.content.decode()

    badge_match = re.search(r"<div[^>]*\bbg-secondary\b[^>]*>", content)
    assert badge_match is not None
    assert 'aria-hidden="true"' in badge_match.group(0)


@pytest.mark.django_db
def test_form_start_resumes_past_a_skipped_optional_question(mock_site_context, client):
    """A skipped optional question leaves no answer row, so the first-outstanding
    page sits behind where the learner actually reached. Resuming there would
    drop them in front of pages they have already worked through.
    """
    form = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    pages = [FormPageFactory(form=form, order=order) for order in range(4)]
    questions = [
        FormQuestionFactory(
            form_page=page, type="short_text", order=0, required=index != 1
        )
        for index, page in enumerate(pages)
    ]
    course = course_with_form(form)
    user = UserFactory()
    register_user_for_course(course, user)
    attempt = form_attempt(course, user, form)
    for index in (0, 2, 3):
        QuestionAnswerFactory(
            form_progress=attempt, question=questions[index], text_answer="done"
        )

    client.force_login(user)
    response = client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert response["Location"] == reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 4},
    )


@pytest.mark.django_db
def test_a_page_retired_mid_sitting_leaves_the_answers_on_later_pages(
    mock_site_context, client
):
    """Page numbers are authored positions, so retiring an earlier page must not
    send the learner's next submit to a different page."""
    form = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    pages = [FormPageFactory(form=form, order=order) for order in range(4)]
    questions = [
        FormQuestionFactory(form_page=page, type="short_text", order=0, required=False)
        for page in pages
    ]
    course = course_with_form(form)
    user = UserFactory()
    register_user_for_course(course, user)
    attempt = form_attempt(course, user, form)
    QuestionAnswerFactory(
        form_progress=attempt, question=questions[3], text_answer="page four"
    )
    retire(cast("FormPage", pages[0]))
    client.force_login(user)

    client.post(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={"course_slug": course.slug, "index": 1, "page_number": 3},
        ),
        {f"question_{questions[2].id}": "page three"},
    )

    assert set(attempt.answers.values_list("question_id", "text_answer")) == {
        (questions[2].id, "page three"),
        (questions[3].id, "page four"),
    }


@pytest.mark.django_db
def test_view_form_page_count_leaves_out_a_retired_page(mock_site_context, client):
    user = UserFactory()
    form = FormFactory()
    FormQuestionFactory(form_page=FormPageFactory(form=form, order=0), order=0)
    retire(cast("FormPage", FormPageFactory(form=form, order=1)))
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert response.context["page_count"] == 1


# ---------------------------------------------------------------------------
# Rejected (invalid) typed answers
# ---------------------------------------------------------------------------


def _make_single_question_form(question_type: str, *, required: bool = False):
    """A one-page, one-question form, isolated from the multi-question forms
    above so a rejected answer's effect on paging and completion is
    unambiguous."""
    form = FormFactory(strategy=FormStrategy.UNSCORED)
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(
        form_page=page, type=question_type, order=0, required=required
    )
    return form, question


def _fill_page_url(course: Course, page_number: int = 1) -> str:
    return reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": page_number},
    )


@pytest.mark.django_db
def test_an_invalid_date_answer_returns_422_and_stores_nothing(
    mock_site_context, client
):
    user = UserFactory()
    form, question = _make_single_question_form("date")
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    response = client.post(
        _fill_page_url(course), {f"question_{question.id}": "banana"}
    )

    assert response.status_code == 422
    assert (
        response.context["rejected_answers_error"] == "Question 1 needs a valid answer."
    )
    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.answers.filter(question=question).count() == 0


@pytest.mark.django_db
def test_a_rejected_email_comes_back_in_the_input_value(mock_site_context, client):
    user = UserFactory()
    form, question = _make_single_question_form("email")
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    body = client.post(
        _fill_page_url(course), {f"question_{question.id}": "not-an-email"}
    ).content.decode()

    assert 'value="not-an-email"' in body


@pytest.mark.django_db
def test_a_corrected_resubmission_advances_and_stores(mock_site_context, client):
    user = UserFactory()
    form, question = _make_single_question_form("email")
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    client.post(_fill_page_url(course), {f"question_{question.id}": "not-an-email"})

    response = client.post(
        _fill_page_url(course), {f"question_{question.id}": "ada@example.com"}
    )

    assert response.status_code == 302
    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.answers.get(question=question).text_answer == "ada@example.com"


@pytest.mark.django_db
def test_a_rejected_required_answer_does_not_complete_the_attempt(
    mock_site_context, client
):
    """The rejected date stores no row, so the single-page final submission
    does not satisfy the required check and does not complete the attempt."""
    user = UserFactory()
    form, question = _make_single_question_form("date", required=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    response = client.post(
        _fill_page_url(course), {f"question_{question.id}": "banana"}
    )

    assert response.status_code == 422
    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.completed_time is None


# ---------------------------------------------------------------------------
# "Leave and submit" meets a rejected answer
# ---------------------------------------------------------------------------


def _start_submit_on_exit_attempt(client, question_type: str, *, required=False):
    """A started attempt on a one-question submit-on-exit form."""
    user = UserFactory()
    form, question = _make_single_question_form(question_type, required=required)
    form.submit_on_exit = True
    form.save()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    return user, form, question, course


@pytest.mark.django_db
def test_leave_and_submit_with_an_invalid_answer_does_not_complete_the_attempt(
    mock_site_context, client
):
    """The exit button is `formnovalidate`, so an invalid value reaches the
    server unchecked. Finalising on it would freeze the attempt without the
    answer and leave no chance to fix it."""
    user, form, question, course = _start_submit_on_exit_attempt(client, "date")

    response = client.post(
        _exit_url(course),
        {"page_number": "1", f"question_{question.id}": "banana"},
    )

    assert response.status_code == 422
    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.completed_time is None
    assert attempt.answers.filter(question=question).count() == 0


@pytest.mark.django_db
def test_leave_and_submit_with_an_invalid_answer_still_records_the_page_reached(
    mock_site_context, client
):
    """Being sent back to the page is still having been shown it. The resume
    point is recorded where the page is rendered, so both ways of arriving --
    paging into it, and being returned to it by a refused exit -- move it."""
    user, form, question, course = _start_submit_on_exit_attempt(client, "date")

    client.post(
        _exit_url(course),
        {"page_number": "1", f"question_{question.id}": "banana"},
    )

    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.furthest_page == form.pages.first()


@pytest.mark.django_db
def test_leave_and_submit_with_an_invalid_answer_names_the_question(
    mock_site_context, client
):
    _user, _form, question, course = _start_submit_on_exit_attempt(client, "date")

    response = client.post(
        _exit_url(course),
        {"page_number": "1", f"question_{question.id}": "banana"},
    )

    assert (
        response.context["rejected_answers_error"] == "Question 1 needs a valid answer."
    )


@pytest.mark.django_db
def test_leave_and_submit_still_completes_when_a_required_answer_is_blank(
    mock_site_context, client
):
    """Leaving scores the attempt as it stands. A blank required question must
    not trap the learner in the exit dialog -- only an invalid one does."""
    user, form, _question, course = _start_submit_on_exit_attempt(
        client, "date", required=True
    )

    response = client.post(_exit_url(course), {"page_number": "1"})

    assert response.status_code == 302
    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.completed_time is not None


@pytest.mark.django_db
def test_leave_and_submit_completes_once_the_answer_is_corrected(
    mock_site_context, client
):
    user, form, question, course = _start_submit_on_exit_attempt(client, "date")
    client.post(
        _exit_url(course), {"page_number": "1", f"question_{question.id}": "banana"}
    )

    response = client.post(
        _exit_url(course),
        {"page_number": "1", f"question_{question.id}": "2025-06-15"},
    )

    assert response.status_code == 302
    attempt = FormProgress.objects.get(user=user, form=form)
    assert attempt.completed_time is not None
    assert attempt.answers.get(question=question).text_answer == "2025-06-15"


@pytest.mark.django_db
def test_a_rejected_number_is_recited_in_its_error_message(mock_site_context, client):
    """The page sends the value back, but a browser blanks whatever it cannot
    parse out of a `number` input — the same value-sanitisation rule `date` and
    `time` inputs follow, so the field renders empty whatever we put in it.
    Reciting the value in the error message is what keeps the person's own
    words on the page for those three types."""
    user = UserFactory()
    form, question = _make_single_question_form("number")
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    body = client.post(
        _fill_page_url(course), {f"question_{question.id}": "banana"}
    ).content.decode()

    assert 'You entered "banana". Enter a whole number.' in html.unescape(body)


# Page-jump navigation on the form runner: which page dots a learner can click.


def _survey_with_an_optional_first_question(*, page_count: int) -> Form:
    """A multi-page survey whose first page holds a question a learner may skip."""
    form: Form = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    optional_page = FormPageFactory(form=form, order=0, title="Page 1")
    optional_question = FormQuestionFactory(
        form_page=optional_page,
        type="multiple_choice",
        question="How are you finding this so far?",
        required=False,
        order=0,
    )
    QuestionOptionFactory(question=optional_question, text="Fine", order=0)

    for order in range(1, page_count):
        page = FormPageFactory(form=form, order=order, title=f"Page {order + 1}")
        question = FormQuestionFactory(
            form_page=page, type="multiple_choice", question="Pick one", order=0
        )
        QuestionOptionFactory(question=question, text="Alpha", order=0)
    return form


def _accessibility_of_each_page(client, course, page_number: int) -> list[bool]:
    url = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": page_number},
    )
    response = client.get(url)
    return [link["is_accessible"] for link in response.context["page_links"]]


@pytest.mark.django_db
def test_skipping_an_optional_question_keeps_the_reached_pages_clickable(
    mock_site_context, client
):
    """A skipped question stores no answer row, which must not lock the learner out."""
    form = _survey_with_an_optional_first_question(page_count=3)
    course = course_with_form(form)
    user = register_user_for_course(course)
    form_attempt(course, user, form)
    client.force_login(user)

    accessibility = _accessibility_of_each_page(client, course, page_number=3)

    assert accessibility == [True, True, True]


@pytest.mark.django_db
def test_pages_beyond_the_one_being_viewed_stay_locked(mock_site_context, client):
    form = _survey_with_an_optional_first_question(page_count=4)
    course = course_with_form(form)
    user = register_user_for_course(course)
    form_attempt(course, user, form)
    client.force_login(user)

    accessibility = _accessibility_of_each_page(client, course, page_number=2)

    assert accessibility == [True, True, False, False]


@pytest.mark.django_db
def test_an_answered_later_page_stays_clickable_from_the_first_page(
    mock_site_context, client
):
    """Progress already recorded still opens up the pages it reached."""
    form = _survey_with_an_optional_first_question(page_count=3)
    course = course_with_form(form)
    user = register_user_for_course(course)
    progress = form_attempt(course, user, form)
    third_page_question = form.pages.get(order=2).questions.get(order=0)
    QuestionAnswerFactory(
        form_progress=progress, question=third_page_question
    ).selected_options.add(third_page_question.options.get(order=0))
    client.force_login(user)

    accessibility = _accessibility_of_each_page(client, course, page_number=1)

    assert accessibility == [True, True, True]


@pytest.mark.django_db
def test_stepping_back_keeps_the_reached_page_clickable(mock_site_context, client):
    """Going back to page 1 after reaching page 2 must not re-lock page 2."""
    form = _survey_with_an_optional_first_question(page_count=3)
    course = course_with_form(form)
    user = register_user_for_course(course)
    form_attempt(course, user, form)
    client.force_login(user)
    _accessibility_of_each_page(client, course, page_number=2)

    accessibility = _accessibility_of_each_page(client, course, page_number=1)

    assert accessibility == [True, True, False]


# What the results page tells a learner about the answers it marked wrong.


def _checkbox_quiz(**form_kwargs):
    """A one-question checkbox quiz with two correct options and one incorrect."""
    form = FormFactory(
        title="Multi-Select Quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=80,
        quiz_show_incorrect=True,
        **form_kwargs,
    )
    page = FormPageFactory(form=form, title="Page 1", order=0)
    question = FormQuestionFactory(
        form_page=page,
        question="Which of these are mammals?",
        type="checkboxes",
        order=0,
    )
    dolphin = QuestionOptionFactory(
        question=question, text="Dolphin", value="dolphin", order=0, correct=True
    )
    bat = QuestionOptionFactory(
        question=question, text="Bat", value="bat", order=1, correct=True
    )
    crocodile = QuestionOptionFactory(
        question=question, text="Crocodile", value="crocodile", order=2, correct=False
    )
    return form, question, dolphin, bat, crocodile


def _registered_learner(course):
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    return user


def _results(client_factory, user, course):
    client = client_factory(user)
    return client.get(
        reverse(
            "learner_interface:course_form_complete",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )


@pytest.mark.django_db
def test_a_question_left_blank_is_named_in_the_review_section(
    mock_site_context, logged_in_client
):
    """Failing a learner over a blank question and then not naming it tells them nothing."""
    form, _question, _dolphin, _bat, _crocodile = _checkbox_quiz()
    course = course_with_form(form, title="Blank Course", slug="blank-course")
    user = _registered_learner(course)
    form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        scores={"score": 0, "max_score": 1},
    )

    content = _results(logged_in_client, user, course).content.decode()

    assert 'data-testid="incorrect-answers-section"' in content
    assert "Which of these are mammals?" in content
    assert "did not answer" in content


@pytest.mark.django_db
def test_a_correctly_ticked_option_is_not_marked_as_an_error(
    mock_site_context, logged_in_client
):
    """The answer as a whole is wrong, but the ticks that were right must not read as wrong."""
    form, question, dolphin, bat, crocodile = _checkbox_quiz()
    course = course_with_form(form, title="Glyph Course", slug="glyph-course")
    user = _registered_learner(course)
    attempt = form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        scores={"score": 0, "max_score": 1},
    )
    answer = QuestionAnswerFactory(form_progress=attempt, question=question)
    answer.selected_options.add(dolphin, bat, crocodile)

    response = _results(logged_in_client, user, course)

    content = response.content.decode()
    your_answer = content.split('data-testid="learner-answer-')[1].split(
        'data-testid="correct-answer-'
    )[0]
    assert your_answer.count("Marked correct") == 2
    assert your_answer.count("Marked incorrect") == 1
    # The answer as a whole is still wrong; the verdict moves to the question.
    assert "Marked wrong" in content


@pytest.mark.django_db
def test_a_stale_stored_score_is_explained(mock_site_context, logged_in_client):
    """A score frozen under the old marking contradicts the review list below it."""
    form, question, dolphin, bat, crocodile = _checkbox_quiz()
    course = course_with_form(form, title="Legacy Course", slug="legacy-course")
    user = _registered_learner(course)
    attempt = form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        # What ticking every option scored before checkbox marking became exact.
        scores={"score": 1, "max_score": 1},
    )
    answer = QuestionAnswerFactory(form_progress=attempt, question=question)
    answer.selected_options.add(dolphin, bat, crocodile)

    response = _results(logged_in_client, user, course)

    assert response.context["stored_score_outdated"] is True
    assert "not been re-marked" in response.content.decode()


@pytest.mark.django_db
def test_a_current_score_carries_no_stale_score_note(
    mock_site_context, logged_in_client
):
    """An attempt scored under the current rules has nothing to explain away."""
    form, question, dolphin, bat, _crocodile = _checkbox_quiz()
    course = course_with_form(form, title="Current Course", slug="current-course")
    user = _registered_learner(course)
    attempt = form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 1},
    )
    answer = QuestionAnswerFactory(form_progress=attempt, question=question)
    answer.selected_options.add(dolphin, bat)

    response = _results(logged_in_client, user, course)

    assert response.context["stored_score_outdated"] is False
    assert "not been re-marked" not in response.content.decode()


@pytest.mark.django_db
def test_a_changed_question_count_is_explained(mock_site_context, logged_in_client):
    """A quiz that lost a question shows a stale percentage the score alone cannot catch."""
    form, question, dolphin, bat, _crocodile = _checkbox_quiz()
    course = course_with_form(form, title="Shrunk Course", slug="shrunk-course")
    user = _registered_learner(course)
    attempt = form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        # 1 of 2 when it was sat; the second question has since been removed, so
        # the same answers score 1 of 1 today — right score, wrong total.
        scores={"score": 1, "max_score": 2},
    )
    answer = QuestionAnswerFactory(form_progress=attempt, question=question)
    answer.selected_options.add(dolphin, bat)

    response = _results(logged_in_client, user, course)

    assert response.context["stored_score_outdated"] is True
    assert "not been re-marked" in response.content.decode()


@dataclass
class PaperedResults:
    """A learner's completed two-page quiz sitting with the paper it was served."""

    course: Course
    user: object
    sitting: FormProgress
    pages: list[FormPage]
    questions: list[FormQuestion]
    right_options: list[QuestionOption]
    wrong_options: list[QuestionOption]


@pytest.fixture
def papered_results(mock_site_context: object) -> PaperedResults:
    """Two single-question pages, both answered rightly, scored 2 of 2 on a paper serving both."""
    form = FormFactory(
        title="Papered Quiz", strategy=FormStrategy.QUIZ, quiz_pass_percentage=50
    )
    pages: list[FormPage] = [FormPageFactory(form=form, order=o) for o in range(2)]
    questions: list[FormQuestion] = [
        FormQuestionFactory(form_page=page, type="multiple_choice", order=0)
        for page in pages
    ]
    right_options: list[QuestionOption] = [
        QuestionOptionFactory(question=question, correct=True, order=0)
        for question in questions
    ]
    wrong_options: list[QuestionOption] = [
        QuestionOptionFactory(question=question, correct=False, order=1)
        for question in questions
    ]
    course = course_with_form(form, slug="papered-course")
    user = _registered_learner(course)
    sitting = form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        scores={"score": 2, "max_score": 2},
        served_paper=served_paper_of(
            [
                (page, [question])
                for page, question in zip(pages, questions, strict=True)
            ],
            {
                question: [right, wrong]
                for question, right, wrong in zip(
                    questions, right_options, wrong_options, strict=True
                )
            },
        ),
    )
    for question, right in zip(questions, right_options, strict=True):
        QuestionAnswerFactory(
            form_progress=sitting, question=question
        ).selected_options.add(right)
    return PaperedResults(
        course, user, sitting, pages, questions, right_options, wrong_options
    )


def _serve_only_the_first_question(results: PaperedResults) -> None:
    results.sitting.served_paper = served_paper_of(
        [(results.pages[0], [results.questions[0]])],
        {results.questions[0]: [results.right_options[0], results.wrong_options[0]]},
    )
    results.sitting.scores = {"score": 1, "max_score": 1}
    results.sitting.save()


def _stored_state(sitting: FormProgress) -> tuple[object, object]:
    stored = FormProgress.objects.get(pk=sitting.pk)
    return stored.scores, stored.served_paper


@pytest.mark.django_db
def test_a_subset_paper_shows_no_outdated_notice(papered_results, logged_in_client):
    _serve_only_the_first_question(papered_results)

    response = _results(logged_in_client, papered_results.user, papered_results.course)

    assert response.context["stored_score_outdated"] is False


@pytest.mark.django_db
def test_a_served_unanswered_question_deleted_after_completion_shows_no_notice(
    papered_results, logged_in_client
):
    QuestionAnswer.objects.filter(question=papered_results.questions[1]).delete()
    stored = _stored_state(papered_results.sitting)
    papered_results.questions[1].delete()

    response = _results(logged_in_client, papered_results.user, papered_results.course)

    assert response.context["stored_score_outdated"] is False
    assert _stored_state(papered_results.sitting) == stored


@pytest.mark.django_db
def test_a_served_page_deleted_after_completion_shows_no_notice(
    papered_results, logged_in_client
):
    QuestionAnswer.objects.filter(question=papered_results.questions[1]).delete()
    stored = _stored_state(papered_results.sitting)
    papered_results.pages[1].delete()

    response = _results(logged_in_client, papered_results.user, papered_results.course)

    assert response.context["stored_score_outdated"] is False
    assert _stored_state(papered_results.sitting) == stored


@pytest.mark.django_db
def test_a_served_option_deleted_after_completion_shows_no_notice(
    papered_results, logged_in_client
):
    stored = _stored_state(papered_results.sitting)
    papered_results.wrong_options[1].delete()

    response = _results(logged_in_client, papered_results.user, papered_results.course)

    assert response.context["stored_score_outdated"] is False
    assert _stored_state(papered_results.sitting) == stored


@pytest.mark.django_db
def test_a_question_added_after_completion_shows_no_notice_for_a_sitting_with_a_paper(
    papered_results, logged_in_client
):
    added = FormQuestionFactory(
        form_page=papered_results.pages[0], type="multiple_choice", order=1
    )
    QuestionOptionFactory(question=added, correct=True)

    response = _results(logged_in_client, papered_results.user, papered_results.course)

    assert response.context["stored_score_outdated"] is False


@pytest.mark.django_db
def test_a_changed_correct_answer_with_nothing_missing_shows_the_notice(
    papered_results, logged_in_client
):
    QuestionOption.objects.filter(pk=papered_results.right_options[0].pk).update(
        correct=False
    )
    QuestionOption.objects.filter(pk=papered_results.wrong_options[0].pk).update(
        correct=True
    )

    response = _results(logged_in_client, papered_results.user, papered_results.course)

    assert response.context["stored_score_outdated"] is True


@pytest.mark.django_db
def test_a_completed_survey_does_not_promise_marking(
    mock_site_context, logged_in_client
):
    """Nothing marks a CATEGORY_VALUE_SUM form, so the page must not say marking is coming."""
    form = FormFactory(
        title="Confidence Survey", strategy=FormStrategy.CATEGORY_VALUE_SUM
    )
    course = course_with_form(form, title="Survey Course", slug="survey-course")
    user = _registered_learner(course)
    form_attempt(course, user, form, completed_time=timezone.now(), scores={})

    content = _results(logged_in_client, user, course).content.decode()

    assert "marking is in progress" not in content
    assert "being reviewed" not in content
    assert "Confidence Survey" in content


# Tests for form_start_page_buttons function.


@pytest.mark.django_db
def test_not_started_form_shows_start_button(mock_site_context):
    """When user hasn't started the form, show Start button."""
    UserFactory()
    form = FormFactory()
    buttons = form_start_page_buttons(
        form=form,
        incomplete_form_progress=None,
        completed_form_progress=FormProgress.objects.none(),
        is_last_item=False,
        decision=None,
    )

    assert len(buttons) == 1
    assert buttons[0]["text"] == "Start Form"
    assert buttons[0]["action"] == "start"


@pytest.mark.django_db
def test_started_form_shows_continue_button(mock_site_context):
    """When user has started but not completed the form, show Continue button."""
    form = FormFactory()
    incomplete_progress: FormProgress = FormProgressFactory(form=form)

    buttons = form_start_page_buttons(
        form=form,
        incomplete_form_progress=incomplete_progress,
        completed_form_progress=FormProgress.objects.none(),
        is_last_item=False,
        decision=None,
    )

    assert len(buttons) == 1
    assert buttons[0]["text"] == "Continue Form"
    assert buttons[0]["action"] == "continue"


@pytest.mark.django_db
def test_completed_non_quiz_not_last_shows_next_button(mock_site_context):
    """When user completed a non-quiz form (not last item), show Next button."""
    form = FormFactory()
    completed_progress: FormProgress = FormProgressFactory(
        form=form, completed_time=timezone.now()
    )

    buttons = form_start_page_buttons(
        form=form,
        incomplete_form_progress=None,
        completed_form_progress=FormProgress.objects.filter(id=completed_progress.id),
        is_last_item=False,
        decision=None,
    )

    assert len(buttons) == 1
    assert buttons[0]["text"] == "Next"
    assert buttons[0]["action"] == "next"


@pytest.mark.django_db
def test_completed_non_quiz_last_shows_finish_course_button(
    mock_site_context,
):
    """When user completed a non-quiz form (last item), show Finish Course button."""
    form = FormFactory()
    completed_progress: FormProgress = FormProgressFactory(
        form=form, completed_time=timezone.now()
    )

    buttons = form_start_page_buttons(
        form=form,
        incomplete_form_progress=None,
        completed_form_progress=FormProgress.objects.filter(id=completed_progress.id),
        is_last_item=True,
        decision=None,
    )

    assert len(buttons) == 1
    assert buttons[0]["text"] == "Finish Course"
    assert buttons[0]["action"] == "finish_course"


@pytest.mark.django_db
def test_passed_quiz_not_last_shows_next_button(mock_site_context):
    """When user passed a quiz (not last item), show Next button."""
    # Create a quiz form
    quiz = FormFactory(
        title="Test Quiz", strategy=FormStrategy.QUIZ, quiz_pass_percentage=80
    )
    page = FormPageFactory(form=quiz, title="Page 1", order=0)
    question = FormQuestionFactory(
        form_page=page, question="What is 2+2?", type="multiple_choice", order=0
    )
    QuestionOptionFactory(question=question, text="4", correct=True, order=0)

    # Create completed progress with passing score
    completed_progress: FormProgress = FormProgressFactory(
        form=quiz,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 1},  # 100% pass
    )

    buttons = form_start_page_buttons(
        form=quiz,
        incomplete_form_progress=None,
        completed_form_progress=FormProgress.objects.filter(id=completed_progress.id),
        is_last_item=False,
        decision=None,
    )

    assert len(buttons) == 1
    assert buttons[0]["text"] == "Next"
    assert buttons[0]["action"] == "next"


@pytest.mark.django_db
def test_passed_quiz_last_shows_finish_course_button(mock_site_context):
    """When user passed a quiz (last item), show Finish Course button."""
    # Create a quiz form
    quiz = FormFactory(
        title="Test Quiz", strategy=FormStrategy.QUIZ, quiz_pass_percentage=80
    )
    page = FormPageFactory(form=quiz, title="Page 1", order=0)
    FormQuestionFactory(
        form_page=page, question="What is 2+2?", type="multiple_choice", order=0
    )

    # Create completed progress with passing score
    completed_progress: FormProgress = FormProgressFactory(
        form=quiz,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 1},  # 100% pass
    )

    buttons = form_start_page_buttons(
        form=quiz,
        incomplete_form_progress=None,
        completed_form_progress=FormProgress.objects.filter(id=completed_progress.id),
        is_last_item=True,
        decision=None,
    )

    assert len(buttons) == 1
    assert buttons[0]["text"] == "Finish Course"
    assert buttons[0]["action"] == "finish_course"


@pytest.mark.django_db
def test_failed_quiz_shows_try_again_button(mock_site_context):
    """When user failed a quiz, show Try Again button (no Next button)."""
    # Create a quiz form
    quiz = FormFactory(
        title="Test Quiz", strategy=FormStrategy.QUIZ, quiz_pass_percentage=80
    )
    page = FormPageFactory(form=quiz, title="Page 1", order=0)
    FormQuestionFactory(
        form_page=page, question="What is 2+2?", type="multiple_choice", order=0
    )

    # Create completed progress with failing score
    completed_progress: FormProgress = FormProgressFactory(
        form=quiz,
        completed_time=timezone.now(),
        scores={"score": 0, "max_score": 1},  # 0% fail
    )

    buttons = form_start_page_buttons(
        form=quiz,
        incomplete_form_progress=None,
        completed_form_progress=FormProgress.objects.filter(id=completed_progress.id),
        is_last_item=False,
        decision=None,
    )

    assert len(buttons) == 1
    assert buttons[0]["text"] == "Try Again"
    assert buttons[0]["action"] == "try_again"


@pytest.mark.django_db
def test_failed_quiz_last_item_shows_only_try_again(mock_site_context):
    """When user failed a quiz (even if last item), show only Try Again button."""
    # Create a quiz form
    quiz = FormFactory(
        title="Test Quiz", strategy=FormStrategy.QUIZ, quiz_pass_percentage=80
    )
    page = FormPageFactory(form=quiz, title="Page 1", order=0)
    FormQuestionFactory(
        form_page=page, question="What is 2+2?", type="multiple_choice", order=0
    )

    # Create completed progress with failing score
    completed_progress: FormProgress = FormProgressFactory(
        form=quiz,
        completed_time=timezone.now(),
        scores={"score": 0, "max_score": 1},  # 0% fail
    )

    buttons = form_start_page_buttons(
        form=quiz,
        incomplete_form_progress=None,
        completed_form_progress=FormProgress.objects.filter(id=completed_progress.id),
        is_last_item=True,
        decision=None,
    )

    assert len(buttons) == 1
    assert buttons[0]["text"] == "Try Again"
    assert buttons[0]["action"] == "try_again"


@pytest.mark.django_db
def test_quiz_passed_against_its_own_pass_mark_shows_next(mock_site_context):
    """A quiz is judged against its own pass mark, not a fixed threshold."""
    quiz = FormFactory(
        title="Test Quiz", strategy=FormStrategy.QUIZ, quiz_pass_percentage=50
    )
    page = FormPageFactory(form=quiz, title="Page 1", order=0)
    FormQuestionFactory(
        form_page=page, question="What is 2+2?", type="multiple_choice", order=0
    )

    completed_progress: FormProgress = FormProgressFactory(
        form=quiz,
        completed_time=timezone.now(),
        scores={"score": 3, "max_score": 5},  # 60%, over the 50% pass mark
    )

    buttons = form_start_page_buttons(
        form=quiz,
        incomplete_form_progress=None,
        completed_form_progress=FormProgress.objects.filter(id=completed_progress.id),
        is_last_item=False,
        decision=None,
    )

    assert len(buttons) == 1
    assert buttons[0]["text"] == "Next"
    assert buttons[0]["action"] == "next"


@pytest.mark.django_db
def test_quiz_failed_against_a_high_pass_mark_shows_try_again(mock_site_context):
    """A score under a strict pass mark offers a retry, not a way forward.

    The start page and ``get_content_status`` have to agree: an item the course
    index locks must not be reachable from a button on the page before it.
    """
    quiz = FormFactory(
        title="Test Quiz", strategy=FormStrategy.QUIZ, quiz_pass_percentage=90
    )
    page = FormPageFactory(form=quiz, title="Page 1", order=0)
    FormQuestionFactory(
        form_page=page, question="What is 2+2?", type="multiple_choice", order=0
    )

    completed_progress: FormProgress = FormProgressFactory(
        form=quiz,
        completed_time=timezone.now(),
        scores={"score": 17, "max_score": 20},  # 85%, under the 90% pass mark
    )

    buttons = form_start_page_buttons(
        form=quiz,
        incomplete_form_progress=None,
        completed_form_progress=FormProgress.objects.filter(id=completed_progress.id),
        is_last_item=False,
        decision=None,
    )

    assert len(buttons) == 1
    assert buttons[0]["text"] == "Try Again"
    assert buttons[0]["action"] == "try_again"


@pytest.mark.django_db
def test_quiz_with_no_pass_mark_shows_next(mock_site_context):
    """A quiz with no pass mark has nothing to fail, so the learner moves on."""
    quiz = FormFactory(
        title="Test Quiz", strategy=FormStrategy.QUIZ, quiz_pass_percentage=None
    )
    page = FormPageFactory(form=quiz, title="Page 1", order=0)
    FormQuestionFactory(
        form_page=page, question="What is 2+2?", type="multiple_choice", order=0
    )

    completed_progress: FormProgress = FormProgressFactory(
        form=quiz,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 2},
    )

    buttons = form_start_page_buttons(
        form=quiz,
        incomplete_form_progress=None,
        completed_form_progress=FormProgress.objects.filter(id=completed_progress.id),
        is_last_item=False,
        decision=None,
    )

    assert len(buttons) == 1
    assert buttons[0]["text"] == "Next"
    assert buttons[0]["action"] == "next"


@pytest.mark.django_db
def test_failed_latest_sitting_with_no_attempts_left_shows_no_buttons(
    mock_site_context,
):
    """A refused retry leaves nothing to press on a failed quiz."""
    quiz = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=80)
    completed_progress: FormProgress = FormProgressFactory(
        form=quiz,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 2},
    )

    buttons = form_start_page_buttons(
        form=quiz,
        incomplete_form_progress=None,
        completed_form_progress=FormProgress.objects.filter(id=completed_progress.id),
        is_last_item=False,
        decision=AttemptDecision(
            used=2,
            max_attempts=2,
            left=0,
            refusal=AttemptRefusal.NO_ATTEMPTS_LEFT,
        ),
    )

    assert buttons == []


@pytest.mark.django_db
def test_failed_latest_sitting_during_a_wait_shows_a_waiting_try_again(
    mock_site_context,
):
    quiz = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=80)
    completed_progress: FormProgress = FormProgressFactory(
        form=quiz,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 2},
    )

    buttons = form_start_page_buttons(
        form=quiz,
        incomplete_form_progress=None,
        completed_form_progress=FormProgress.objects.filter(id=completed_progress.id),
        is_last_item=False,
        decision=AttemptDecision(
            used=1,
            max_attempts=0,
            left=None,
            opens_at=timezone.now(),
            remaining_seconds=60,
            refusal=AttemptRefusal.WAITING,
        ),
    )

    assert buttons == [{"text": "Try Again", "action": "try_again", "wait": True}]


# The quiz runner must let a learner tell a single-select question from a
# multi-select one before they answer it. Under exact-set scoring a misread
# multi-select scores zero, so the distinction is not decorative.


def _runner_page(client, question_type):
    """Render page 1 of a one-question quiz of the given question type."""
    user = UserFactory()
    form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=70)
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(form_page=page, type=question_type, order=0)
    QuestionOptionFactory(question=question, text="Alpha", correct=True, order=0)
    QuestionOptionFactory(question=question, text="Beta", correct=False, order=1)

    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    return client.get(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
        )
    )


@pytest.mark.django_db
def test_multiple_choice_options_render_a_radio_indicator(mock_site_context, client):
    response = _runner_page(client, "multiple_choice")

    assert b'data-testid="radio-indicator"' in response.content
    assert b'data-testid="checkbox-indicator"' not in response.content


@pytest.mark.django_db
def test_checkbox_options_render_a_checkbox_indicator(mock_site_context, client):
    response = _runner_page(client, "checkboxes")

    assert b'data-testid="checkbox-indicator"' in response.content
    assert b'data-testid="radio-indicator"' not in response.content


@pytest.mark.django_db
def test_checkbox_question_carries_a_select_all_that_apply_hint(
    mock_site_context, client
):
    response = _runner_page(client, "checkboxes")

    assert "Select all that apply." in response.content.decode()


@pytest.mark.django_db
def test_multiple_choice_question_carries_no_select_all_hint(mock_site_context, client):
    response = _runner_page(client, "multiple_choice")

    assert "Select all that apply." not in response.content.decode()


# A completed QUIZ form with no ``quiz_pass_percentage`` set is a supported
# authoring configuration (a survey / self-assessment with a score but no
# verdict) and must never raise. Covers the status calculation in
# ``get_content_status`` plus the three views that build the outline through it:
# the course player, the results page, and the dashboard.


@pytest.fixture
def completed_quiz_no_pass_mark(mock_site_context):
    """A registered learner who has completed a QUIZ form with no pass mark set."""
    form = FormFactory(
        title="Ungraded Quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=None,
    )
    course = course_with_form(
        form, title="No Pass Mark Course", slug="no-pass-mark-course"
    )
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        scores={"score": 3, "max_score": 5},
    )
    return {"course": course, "form": form, "user": user}


@pytest.mark.django_db
def test_get_course_index_quiz_without_pass_mark_reads_complete_ready(
    completed_quiz_no_pass_mark,
):
    """No pass mark to fail against: a completed attempt reads COMPLETE, not FAILED."""
    children = get_course_index(
        user=completed_quiz_no_pass_mark["user"],
        course=completed_quiz_no_pass_mark["course"],
        can_access_content=True,
    )
    statuses = [c["status"] for c in children]
    assert statuses == ["COMPLETE"]


def _results_page(fixture, logged_in_client):
    client = logged_in_client(fixture["user"])
    return client.get(
        reverse(
            "learner_interface:course_form_complete",
            kwargs={"course_slug": fixture["course"].slug, "index": 1},
        )
    )


@pytest.mark.django_db
def test_results_page_without_pass_mark_announces_no_verdict(
    completed_quiz_no_pass_mark, logged_in_client
):
    """No pass mark means no bar to clear, so the page claims neither outcome."""
    response = _results_page(completed_quiz_no_pass_mark, logged_in_client)

    content = response.content.decode()
    tree = lxml.html.fromstring(response.content)
    assert "Quiz passed" not in content
    assert "Quiz failed" not in content
    (heading,) = tree.xpath("//h1[normalize-space()='Quiz complete']")
    (icon,) = heading.getparent().xpath(".//*[@data-icon='complete']")
    assert "text-success" in icon.get("class").split()
    assert not heading.getparent().xpath(".//p")
    (percentage,) = tree.xpath("//*[@data-testid='quiz-percentage']")
    assert "text-success" in percentage.get("class").split()


@pytest.mark.django_db
def test_results_page_without_pass_mark_still_shows_the_score(
    completed_quiz_no_pass_mark, logged_in_client
):
    """Dropping the verdict must not drop the score: 3 of 5 is still reported."""
    response = _results_page(completed_quiz_no_pass_mark, logged_in_client)

    content = response.content.decode()
    assert response.context["percentage"] == 60
    assert 'data-testid="quiz-score"' in content


@pytest.mark.django_db
def test_results_page_without_pass_mark_offers_continue_not_retry(
    completed_quiz_no_pass_mark, logged_in_client
):
    """A quiz nobody can fail cannot be "retried" — the only action is to move on."""
    response = _results_page(completed_quiz_no_pass_mark, logged_in_client)

    content = response.content.decode()
    assert "Retry quiz" not in content
    assert "Continue" in content


# A question legend has to hold the number, the question and the required
# asterisk on the right lines: the number beside the question's first line, the
# asterisk glued to its last word, and a two-paragraph question rendered as two
# paragraphs rather than run together into one.


def _legend_html(client, question_text: str, *, required: bool = True) -> str:
    """Render a one-question runner page and return just its <legend> markup."""
    form = FormFactory(title="Legend form")
    page = FormPageFactory(form=form, title="Page 1", order=0)
    FormQuestionFactory(
        form_page=page,
        question=question_text,
        type="long_text",
        required=required,
        order=0,
    )

    user = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    response = client.get(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
        )
    )
    assert response.status_code == 200

    legend = re.search(r"<legend\b.*?</legend>", response.content.decode(), re.DOTALL)
    assert legend is not None, "the runner page rendered no legend"
    return legend.group(0)


@pytest.mark.django_db
def test_a_two_paragraph_question_keeps_its_paragraphs_apart(mock_site_context, client):
    """Inlining every paragraph ran them together with no separator between them."""
    legend = _legend_html(client, "First paragraph.\n\nSecond paragraph.")

    assert legend.count("<p>") == 2
    # Only the last paragraph is inlined, so the first keeps its own line.
    assert "[&>p:last-of-type]:inline" in legend
    assert "[&>p]:inline" not in legend


@pytest.mark.django_db
def test_the_required_asterisk_is_the_last_thing_in_the_legend(
    mock_site_context, client
):
    """The asterisk trails the question's final paragraph, so it cannot wrap alone."""
    legend = _legend_html(client, "First paragraph.\n\nSecond paragraph.")

    tail = legend[legend.rindex("</p>") :]
    assert "&nbsp;" in tail
    assert 'data-testid="required-indicator-1"' in tail
    assert "(required)" in tail


@pytest.mark.django_db
def test_a_question_that_is_not_required_carries_no_asterisk(mock_site_context, client):
    legend = _legend_html(client, "Just the one paragraph.", required=False)

    assert "required-indicator" not in legend
    assert "(required)" not in legend


# Required questions must actually be required. Submitting a runner page with a
# required question left blank re-renders the page with an error instead of
# advancing to the next page or completing (and scoring) the attempt.


def _question_with_options(page, *, question_type, order, required=True):
    question = FormQuestionFactory(
        form_page=page, type=question_type, order=order, required=required
    )
    QuestionOptionFactory(question=question, text="Alpha", correct=True, order=0)
    QuestionOptionFactory(question=question, text="Beta", correct=False, order=1)
    return question


def _start_form(client, form):
    """Register a learner for a course holding `form` and start an attempt."""
    user = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    return user, course


def _page_url(course, page_number):
    return reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": page_number},
    )


def _single_page_quiz():
    form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=70)
    page = FormPageFactory(form=form, order=0)
    answered = _question_with_options(page, question_type="multiple_choice", order=0)
    blank = _question_with_options(page, question_type="checkboxes", order=1)
    return form, answered, blank


@pytest.mark.django_db
def test_final_page_with_blank_required_question_returns_422(mock_site_context, client):
    form, answered, _blank = _single_page_quiz()
    _user, course = _start_form(client, form)

    response = client.post(
        _page_url(course, 1),
        {f"question_{answered.id}": str(answered.options.first().id)},
    )

    assert response.status_code == 422


@pytest.mark.django_db
def test_final_page_with_blank_required_question_does_not_complete_the_attempt(
    mock_site_context, client
):
    form, answered, _blank = _single_page_quiz()
    user, course = _start_form(client, form)

    client.post(
        _page_url(course, 1),
        {f"question_{answered.id}": str(answered.options.first().id)},
    )

    assert (
        CourseFormAttempt.objects.filter(
            course_progress=course_progress_record(course, user),
            collection_item=collection_item_for(course, form),
            form_progress__completed_time__isnull=False,
        ).count()
        == 0
    )


@pytest.mark.django_db
def test_blank_required_question_is_reported_to_the_learner(mock_site_context, client):
    form, answered, _blank = _single_page_quiz()
    _user, course = _start_form(client, form)

    response = client.post(
        _page_url(course, 1),
        {f"question_{answered.id}": str(answered.options.first().id)},
    )

    assert b'data-testid="required-answers-error"' in response.content


@pytest.mark.django_db
def test_blank_required_question_leaves_no_answer_row_behind(mock_site_context, client):
    form, answered, _blank = _single_page_quiz()
    user, course = _start_form(client, form)

    client.post(
        _page_url(course, 1),
        {f"question_{answered.id}": str(answered.options.first().id)},
    )

    form_progress = get_latest_incomplete(
        course_progress_record(course, user), collection_item_for(course, form)
    )
    assert form_progress is not None
    assert list(form_progress.answers.values_list("question_id", flat=True)) == [
        answered.id
    ]


@pytest.mark.django_db
def test_answering_every_required_question_completes_the_attempt(
    mock_site_context, client
):
    form, answered, blank = _single_page_quiz()
    user, course = _start_form(client, form)

    response = client.post(
        _page_url(course, 1),
        {
            f"question_{answered.id}": str(answered.options.first().id),
            f"question_{blank.id}": str(blank.options.first().id),
        },
    )

    assert response.status_code == 302
    assert CourseFormAttempt.objects.filter(
        course_progress=course_progress_record(course, user),
        collection_item=collection_item_for(course, form),
        form_progress__completed_time__isnull=False,
    ).exists()


@pytest.mark.django_db
def test_blank_required_question_does_not_advance_to_the_next_page(
    mock_site_context, client
):
    form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=70)
    page_1 = FormPageFactory(form=form, order=0)
    _question_with_options(page_1, question_type="multiple_choice", order=0)
    page_2 = FormPageFactory(form=form, order=1)
    _question_with_options(page_2, question_type="multiple_choice", order=0)
    _user, course = _start_form(client, form)

    response = client.post(_page_url(course, 1), {})

    assert response.status_code == 422


@pytest.mark.django_db
def test_optional_question_left_blank_still_advances(mock_site_context, client):
    form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=70)
    page = FormPageFactory(form=form, order=0)
    _question_with_options(page, question_type="checkboxes", order=0, required=False)
    _user, course = _start_form(client, form)

    response = client.post(_page_url(course, 1), {})

    assert response.status_code == 302


# ---------------------------------------------------------------------------
# Server-rendered form landing and results pages
# ---------------------------------------------------------------------------


def _math_quiz(*, quiz_show_incorrect: bool = True):
    """A two-page quiz: two questions on page one, one on page two, each with a wrong option."""
    form = FormFactory(
        title="Math Quiz",
        subtitle="Test your math skills",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=70,
        quiz_show_incorrect=quiz_show_incorrect,
    )
    page_one = FormPageFactory(form=form, title="Page 1", order=0)
    page_two = FormPageFactory(form=form, title="Page 2", order=1)
    questions: list[FormQuestion] = []
    for order, (form_page, text, options, correct) in enumerate(
        [
            (page_one, "What is 5+3?", ["7", "8", "9"], "8"),
            (page_one, "What is 10-4?", ["5", "6", "7"], "6"),
            (page_two, "What is 3*4?", ["11", "12", "13"], "12"),
        ]
    ):
        question = FormQuestionFactory(
            form_page=form_page,
            question=text,
            type="multiple_choice",
            order=order,
            required=True,
        )
        for order, option_text in enumerate(options):
            QuestionOptionFactory(
                question=question,
                text=option_text,
                correct=option_text == correct,
                order=order,
            )
        questions.append(question)
    return form, questions


def _sit_math_quiz(course, user, form, questions, chosen_texts):
    """Complete an attempt at `form`, ticking the option whose text is in `chosen_texts`."""
    attempt = form_attempt(course, user, form)
    for question, chosen in zip(questions, chosen_texts, strict=True):
        answer = QuestionAnswerFactory(form_progress=attempt, question=question)
        answer.selected_options.add(question.options.get(text=chosen))
    attempt.complete()
    return attempt


def _landing_url(course):
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )


def _complete_url(course):
    return reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )


def _testid_text(content: str, testid: str) -> str:
    """The whitespace-collapsed text of the element carrying `data-testid=testid`."""
    match = re.search(
        rf'data-testid="{re.escape(testid)}"[^>]*>(.*?)</(?:div|span|p)>',
        content,
        re.DOTALL,
    )
    assert match is not None, f"no element with data-testid={testid!r}"
    return " ".join(html.unescape(match.group(1)).split())


@pytest.mark.django_db
def test_form_landing_page_before_starting(mock_site_context, client):
    """A fresh form shows its title, subtitle and a Start button, and no earlier attempts."""
    user = UserFactory()
    form, _questions = _math_quiz()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)

    content = client.get(_landing_url(course)).content.decode()

    assert re.search(r"<h1[^>]*>\s*Math Quiz\s*</h1>", content)
    assert "Test your math skills" in content
    assert 'data-testid="start-form-button"' in content
    assert 'data-testid="continue-form-button"' not in content
    assert "Previous attempts" not in content


@pytest.mark.django_db
def test_form_landing_page_lists_the_score_of_a_completed_attempt(
    mock_site_context, client
):
    """A finished quiz attempt appears under "Previous attempts" with its percentage and fraction."""
    user = UserFactory()
    form, questions = _math_quiz()
    course = course_with_form(form)
    register_user_for_course(course, user)
    _sit_math_quiz(course, user, form, questions, ["8", "6", "12"])
    client.force_login(user)

    content = client.get(_landing_url(course)).content.decode()

    assert "Previous attempts" in content
    attempts_section = content.split('data-testid="previous-submission-score"')[
        1
    ].split("</section>")[0]
    attempts_text = " ".join(html.unescape(attempts_section).split())
    assert "100%" in attempts_text
    assert "(3 / 3)" in attempts_text


@pytest.mark.django_db
def test_form_landing_page_offers_to_continue_from_the_saved_page(
    mock_site_context, client
):
    """With page one answered, Continue links to page two and Start is not offered."""
    user = UserFactory()
    form, questions = _math_quiz()
    course = course_with_form(form)
    register_user_for_course(course, user)
    attempt = form_attempt(course, user, form)
    for question in questions[:2]:
        answer = QuestionAnswerFactory(form_progress=attempt, question=question)
        answer.selected_options.add(question.options.get(correct=True))
    client.force_login(user)

    content = client.get(_landing_url(course)).content.decode()

    assert 'data-testid="start-form-button"' not in content
    assert 'data-testid="continue-form-button"' in content
    assert f'href="{_page_url(course, 2)}"' in content


@pytest.mark.django_db
def test_quiz_results_page_shows_the_score_and_percentage(mock_site_context, client):
    """A perfect attempt reads 3 of 3 and 100% on the results page."""
    user = UserFactory()
    form, questions = _math_quiz()
    course = course_with_form(form)
    register_user_for_course(course, user)
    _sit_math_quiz(course, user, form, questions, ["8", "6", "12"])
    client.force_login(user)

    content = client.get(_complete_url(course)).content.decode()

    assert _testid_text(content, "quiz-score") == "3 / 3"
    assert _testid_text(content, "quiz-percentage") == "100%"


@pytest.mark.django_db
def test_quiz_results_page_reviews_only_the_incorrect_answers_when_enabled(
    mock_site_context, client
):
    """Wrong answers are listed with the learner's choice and the right one; right answers are not."""
    user = UserFactory()
    form, (q1, q2, q3) = _math_quiz(quiz_show_incorrect=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    _sit_math_quiz(course, user, form, [q1, q2, q3], ["7", "6", "11"])
    client.force_login(user)

    content = client.get(_complete_url(course)).content.decode()

    assert _testid_text(content, "quiz-score") == "1 / 3"
    assert 'data-testid="incorrect-answers-section"' in content
    assert f'data-testid="incorrect-question-{q1.id}"' in content
    assert f'data-testid="incorrect-question-{q3.id}"' in content
    assert f'data-testid="incorrect-question-{q2.id}"' not in content
    assert "What is 5+3?" in content
    assert "What is 3*4?" in content
    assert _testid_text(content, f"learner-answer-{q1.id}").endswith("7")
    assert _testid_text(content, f"correct-answer-{q1.id}").endswith("8")


@pytest.mark.django_db
def test_quiz_results_page_hides_incorrect_answers_when_disabled(
    mock_site_context, client
):
    """With quiz_show_incorrect off the score still shows but no answer review is rendered."""
    user = UserFactory()
    form, questions = _math_quiz(quiz_show_incorrect=False)
    course = course_with_form(form)
    register_user_for_course(course, user)
    _sit_math_quiz(course, user, form, questions, ["7", "6", "11"])
    client.force_login(user)

    content = client.get(_complete_url(course)).content.decode()

    assert 'data-testid="quiz-score"' in content
    assert 'data-testid="incorrect-answers-section"' not in content


# ---------------------------------------------------------------------------
# Closed form with an open attempt
# ---------------------------------------------------------------------------

AFTER_CLOSE = datetime(2020, 1, 10, 12, 0, tzinfo=UTC)
SUBMIT_YOUR_ANSWERS = "Submit your answers"


def _closed_form_with_open_attempt(client, *, submit_on_exit):
    """A form that closed on 1 Jan 2020, with a learner mid-attempt on it."""
    user = UserFactory()
    form = FormFactory(submit_on_exit=submit_on_exit)
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(form_page=page, type="short_text", order=0)
    course = course_with_form(form)
    register_user_for_course(course, user)
    set_due_date(course, form, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, close_items="on")
    attempt = form_attempt(course, user, form)
    client.force_login(user)
    return course, question, attempt


def _item_url(course):
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_save_and_exit_on_a_closed_form_stores_nothing(mock_site_context, client):
    course, question, attempt = _closed_form_with_open_attempt(
        client, submit_on_exit=False
    )

    response = client.post(
        _save_exit_url(course),
        {"page_number": "1", f"question_{question.id}": "late answer"},
    )

    attempt.refresh_from_db()
    assert response["Location"] == _item_url(course)
    assert attempt.completed_time is None
    assert not attempt.answers.exists()


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_closed_form_notice_offers_to_submit_an_open_attempt(mock_site_context, client):
    course, _question, _attempt = _closed_form_with_open_attempt(
        client, submit_on_exit=False
    )

    response = client.get(_item_url(course))

    assert SUBMIT_YOUR_ANSWERS in response.content.decode()
    assert response.context["submit_and_exit_url"] == _exit_url(course)


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_closed_form_notice_without_an_open_attempt_offers_no_submit(
    mock_site_context, client
):
    course, _question, _attempt = _closed_form_with_open_attempt(
        client, submit_on_exit=False
    )
    CourseFormAttempt.objects.all().delete()

    response = client.get(_item_url(course))

    assert SUBMIT_YOUR_ANSWERS not in response.content.decode()


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_closed_form_page_post_is_refused_and_saves_no_answers(
    mock_site_context, client
):
    course, question, attempt = _closed_form_with_open_attempt(
        client, submit_on_exit=False
    )

    response = client.post(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
        ),
        {f"question_{question.id}": "late answer"},
    )

    attempt.refresh_from_db()
    assert response.status_code == 302
    assert response["Location"] == _item_url(course)
    assert attempt.completed_time is None
    assert not attempt.answers.exists()


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_opening_a_closed_submit_on_exit_form_leaves_its_open_sitting_open(
    mock_site_context: object, client: Client
) -> None:
    course, _question, attempt = _closed_form_with_open_attempt(
        client, submit_on_exit=True
    )

    response = client.get(_item_url(course))

    assert response.status_code == 200
    attempt.refresh_from_db()
    assert attempt.completed_time is None


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_closed_form_start_is_sent_to_the_closed_notice(mock_site_context, client):
    course, _question, _attempt = _closed_form_with_open_attempt(
        client, submit_on_exit=False
    )

    response = client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert response.status_code == 302
    assert response["Location"] == _item_url(course)


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_a_closed_form_fill_page_request_writes_no_served_paper(
    mock_site_context, client
):
    course, _question, sitting = _closed_form_with_open_attempt(
        client, submit_on_exit=False
    )
    Form.objects.filter(pk=sitting.form_id).update(strategy=FormStrategy.QUIZ)

    client.get(_fill_page_url(course, 1))

    sitting.refresh_from_db()
    assert sitting.served_paper is None


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
@pytest.mark.parametrize("submit_on_exit", [True, False])
def test_closed_form_submit_and_exit_finalises_without_saving_posted_answers(
    mock_site_context, client, submit_on_exit
):
    course, question, attempt = _closed_form_with_open_attempt(
        client, submit_on_exit=submit_on_exit
    )

    response = client.post(
        _exit_url(course),
        {"page_number": "1", f"question_{question.id}": "late answer"},
    )

    attempt.refresh_from_db()
    assert attempt.completed_time is not None
    assert not attempt.answers.exists()
    assert response["Location"] == reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_closed_form_submit_and_exit_get_is_405_and_finalises_nothing(
    mock_site_context, client
):
    course, _question, attempt = _closed_form_with_open_attempt(
        client, submit_on_exit=True
    )

    response = client.get(_exit_url(course))

    attempt.refresh_from_db()
    assert response.status_code == 405
    assert attempt.completed_time is None


SEE_YOUR_RESULTS = "See your results"


def _closed_quiz_with_failed_sitting(client: Client) -> Course:
    """A quiz that closed on 1 Jan 2020, which the learner sat and failed."""
    user = UserFactory()
    form, questions = _math_quiz()
    course = course_with_form(form)
    register_user_for_course(course, user)
    set_due_date(course, form, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, close_items="on")
    _sit_math_quiz(course, user, form, questions, ["7", "5", "11"])
    client.force_login(user)
    return course


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_closed_form_notice_links_to_the_results_of_a_completed_attempt(
    mock_site_context, client
):
    course = _closed_quiz_with_failed_sitting(client)

    response = client.get(_item_url(course))

    assert response.context["results_url"] == _complete_url(course)
    assert SEE_YOUR_RESULTS in response.content.decode()


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_closed_form_notice_without_a_completed_attempt_links_no_results(
    mock_site_context, client
):
    course, _question, _attempt = _closed_form_with_open_attempt(
        client, submit_on_exit=False
    )

    response = client.get(_item_url(course))

    assert response.context["results_url"] is None
    assert SEE_YOUR_RESULTS not in response.content.decode()


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_results_url_without_a_completed_attempt_redirects_to_the_item(
    mock_site_context, client
):
    """The results URL used to render "no pass mark" for a learner who never finished a sitting."""
    course, _question, _attempt = _closed_form_with_open_attempt(
        client, submit_on_exit=False
    )

    response = client.get(_complete_url(course))

    assert response.status_code == 302
    assert response.url == _item_url(course)


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_results_page_of_a_closed_failed_quiz_offers_no_retry(
    mock_site_context, client
):
    course = _closed_quiz_with_failed_sitting(client)

    response = client.get(_complete_url(course))

    content = response.content.decode()
    assert response.context["quiz_verdict"] == "failed"
    assert "Retry quiz" not in content
    assert response.context["item_closed"] is True


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_results_page_of_a_closed_failed_quiz_says_it_cannot_be_retaken(
    mock_site_context, client
):
    course = _closed_quiz_with_failed_sitting(client)

    content = client.get(_complete_url(course)).content.decode()

    assert "This quiz has closed." in content
    assert "try again" not in content


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_results_page_of_a_closed_failed_quiz_shows_no_attempt_count_or_wait(
    mock_site_context, client
):
    course = _closed_quiz_with_failed_sitting(client)
    form = course.items.get().child
    form.max_attempts = 2
    form.retry_wait_minutes = [525600]
    form.save()

    content = client.get(_complete_url(course)).content.decode()

    assert "This quiz has closed." in content
    for testid in ("attempt-count", "attempt-no-attempts-left", "attempt-wait-reason"):
        assert f'data-testid="{testid}"' not in content
    assert "You can try again" not in content


def _closed_quiz_with_failed_sitting_then_a_topic(client: Client) -> Course:
    """The closed, failed quiz with a topic after it that the failure keeps locked."""
    course = _closed_quiz_with_failed_sitting(client)
    course.items.create(child=TopicFactory(), order=1)
    return course


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_results_page_of_a_closed_failed_quiz_offers_no_continue_to_a_locked_item(
    mock_site_context, client
):
    """Continue would land on the locked topic and bounce to the course detail page."""
    course = _closed_quiz_with_failed_sitting_then_a_topic(client)

    response = client.get(_complete_url(course))

    content = response.content.decode()
    assert response.context["next_url"] is None
    assert "Continue" not in content
    assert "Return to course" in content


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_closed_form_notice_offers_no_next_to_a_locked_item(mock_site_context, client):
    course = _closed_quiz_with_failed_sitting_then_a_topic(client)

    response = client.get(_item_url(course))

    assert response.context["next_url"] is None
    assert re.search(r">\s*Next\s*<", response.content.decode()) is None


def _closed_failed_quiz_after_a_locked_topic(client: Client) -> Course:
    """Two unread topics, then a closed quiz that was sat: the second topic is locked."""
    user = UserFactory()
    form, questions = _math_quiz()
    course = course_with_form(form)
    form_item = course.items.get()
    form_item.order = 2
    form_item.save()
    course.items.create(child=TopicFactory(), order=0)
    course.items.create(child=TopicFactory(), order=1)
    register_user_for_course(course, user)
    set_due_date(course, form, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, close_items="on")
    _sit_math_quiz(course, user, form, questions, ["7", "5", "11"])
    client.force_login(user)
    return course


def _quiz_url(name: str, course: Course) -> str:
    return reverse(
        f"learner_interface:{name}", kwargs={"course_slug": course.slug, "index": 3}
    )


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_closed_form_notice_offers_no_previous_to_a_locked_item(
    mock_site_context, client
):
    """Previous would land on the locked topic and bounce to the course detail page."""
    course = _closed_failed_quiz_after_a_locked_topic(client)

    response = client.get(_quiz_url("view_course_item", course))

    assert response.context["previous_url"] is None
    assert re.search(r">\s*Previous\s*<", response.content.decode()) is None


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_results_page_of_a_closed_quiz_offers_no_previous_to_a_locked_item(
    mock_site_context, client
):
    course = _closed_failed_quiz_after_a_locked_topic(client)

    response = client.get(_quiz_url("course_form_complete", course))

    assert response.context["previous_url"] is None
    assert re.search(r">\s*Previous\s*<", response.content.decode()) is None


@pytest.mark.django_db
@time_machine.travel(datetime(2019, 12, 1, 12, 0, tzinfo=UTC), tick=False)
def test_open_save_on_exit_form_is_not_finalised_by_submit_and_exit(
    mock_site_context, client
):
    course, _question, attempt = _closed_form_with_open_attempt(
        client, submit_on_exit=False
    )

    client.post(_exit_url(course))

    attempt.refresh_from_db()
    assert attempt.completed_time is None


# ---------------------------------------------------------------------------
# runner paging along the path
# ---------------------------------------------------------------------------

FILL_PAGE_QUERY_BUDGET = 64


def _skippable_page_form():
    """Page 2 opens on `yes` to page 1's question; page 3 holds two questions."""
    form = FormFactory(strategy=FormStrategy.UNSCORED)
    page_one = FormPageFactory(form=form, order=0)
    choice = FormQuestionFactory(
        form_page=page_one, type="multiple_choice", order=0, required=False
    )
    yes = QuestionOptionFactory(question=choice, value="yes", order=0)
    no = QuestionOptionFactory(question=choice, value="no", order=1)
    page_two = FormPageFactory(form=form, order=1, condition_option=yes)
    hidden = FormQuestionFactory(
        form_page=page_two, type="short_text", order=0, required=False
    )
    page_three = FormPageFactory(form=form, order=2)
    for order in range(2):
        FormQuestionFactory(
            form_page=page_three, type="short_text", order=order, required=False
        )
    return form, choice, yes, no, hidden


def _fill_url(course: Course, page_number: int) -> str:
    return reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": page_number},
    )


def _started_skippable_form(client):
    user = UserFactory()
    form, choice, yes, no, hidden = _skippable_page_form()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    return course, choice, yes, no, hidden


@pytest.mark.django_db
def test_an_off_path_page_redirects_to_the_next_page_asked_on_get(
    mock_site_context, client
):
    course, *_ = _started_skippable_form(client)

    response = client.get(_fill_url(course, 2))

    assert response["Location"] == _fill_url(course, 3)


@pytest.mark.django_db
def test_a_post_to_an_off_path_page_redirects_and_stores_nothing(
    mock_site_context, client
):
    course, _choice, _yes, _no, hidden = _started_skippable_form(client)

    response = client.post(_fill_url(course, 2), {f"question_{hidden.id}": "sneaky"})

    assert response["Location"] == _fill_url(course, 3)
    assert not QuestionAnswer.objects.filter(question=hidden).exists()


@pytest.mark.django_db
def test_next_from_page_one_lands_on_page_three_when_page_two_is_off_path(
    mock_site_context, client
):
    course, choice, _yes, no, _hidden = _started_skippable_form(client)

    response = client.post(_fill_url(course, 1), {f"question_{choice.id}": str(no.id)})

    assert response["Location"] == _fill_url(course, 3)


@pytest.mark.django_db
def test_the_page_indicator_reads_the_position_on_the_path(mock_site_context, client):
    course, *_ = _started_skippable_form(client)

    response = client.get(_fill_url(course, 3))

    assert "Page 2 of 2" in response.content.decode()


@pytest.mark.django_db
def test_visible_question_numbers_run_consecutively_over_the_path(
    mock_site_context, client
):
    course, *_ = _started_skippable_form(client)

    body = client.get(_fill_url(course, 3)).content.decode()

    visible = re.findall(r'data-testid="question-number-\d+">(\d+)\.', body)
    assert visible == ["2", "3"]


@pytest.mark.django_db
def test_question_test_ids_keep_the_authored_question_number(mock_site_context, client):
    course, *_ = _started_skippable_form(client)

    body = client.get(_fill_url(course, 3)).content.decode()

    assert re.findall(r'data-testid="question-number-(\d+)"', body) == ["3", "4"]


@pytest.mark.django_db
def test_the_fill_page_runs_within_a_query_budget(
    mock_site_context, client, django_assert_max_num_queries
):
    course, *_ = _started_skippable_form(client)

    with django_assert_max_num_queries(FILL_PAGE_QUERY_BUDGET):
        client.get(_fill_url(course, 1))


def _gated_tail_form():
    """Page 1 asks yes/no, page 2 asks a question, and pages 3 and 4 open on `yes`."""
    form = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    page_one = FormPageFactory(form=form, order=0)
    choice = FormQuestionFactory(form_page=page_one, type="multiple_choice", order=0)
    yes = QuestionOptionFactory(question=choice, value="yes", order=0)
    no = QuestionOptionFactory(question=choice, value="no", order=1)
    page_two = FormPageFactory(form=form, order=1)
    middle = FormQuestionFactory(form_page=page_two, type="short_text", order=0)
    for order in (2, 3):
        page = FormPageFactory(form=form, order=order, condition_option=yes)
        FormQuestionFactory(form_page=page, type="short_text", order=0)
    return form, choice, no, middle


@pytest.mark.django_db
def test_start_screen_and_form_start_never_name_an_off_path_page(
    mock_site_context, client
):
    form, choice, no, middle = _gated_tail_form()
    course = course_with_form(form)
    user = UserFactory()
    register_user_for_course(course, user)
    attempt = form_attempt(course, user, form)
    answer = QuestionAnswerFactory(
        form_progress=attempt, question=choice, text_answer=""
    )
    answer.selected_options.set([no])
    QuestionAnswerFactory(form_progress=attempt, question=middle, text_answer="done")
    attempt.record_page_reached(4, current_path(attempt))
    client.force_login(user)
    expected = reverse(
        "learner_interface:form_fill_page",
        kwargs={"course_slug": course.slug, "index": 1, "page_number": 2},
    )

    start = client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    screen = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert start["Location"] == expected
    assert screen.context["page_number"] == 2


@pytest.mark.django_db
def test_start_screen_keeps_whole_form_counts_when_pages_are_off_path(
    mock_site_context, client
):
    form, choice, no, _middle = _gated_tail_form()
    course = course_with_form(form)
    user = UserFactory()
    register_user_for_course(course, user)
    attempt = form_attempt(course, user, form)
    answer = QuestionAnswerFactory(
        form_progress=attempt, question=choice, text_answer=""
    )
    answer.selected_options.set([no])
    client.force_login(user)

    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert response.context["question_count"] == 4
    assert response.context["page_count"] == 4


# ---------------------------------------------------------------------------
# Completion on a form with conditions
# ---------------------------------------------------------------------------


def _make_form_whose_second_page_opens_on_yes():
    """Page 1 asks yes/no; page 2 (required question) opens on "yes"; page 3
    holds one more question."""
    form = FormFactory(strategy=FormStrategy.UNSCORED)
    page_one = FormPageFactory(form=form, order=0)
    gate = FormQuestionFactory(form_page=page_one, type="multiple_choice", order=0)
    yes = QuestionOptionFactory(question=gate, value="yes", order=0)
    no = QuestionOptionFactory(question=gate, value="no", order=1)
    page_two = FormPageFactory(form=form, order=1, condition_option=yes)
    gated = FormQuestionFactory(
        form_page=page_two, type="short_text", order=0, required=True
    )
    page_three = FormPageFactory(form=form, order=2)
    last = FormQuestionFactory(form_page=page_three, type="short_text", order=0)
    return form, gate, yes, no, gated, last


@pytest.mark.django_db
def test_the_last_page_sends_the_learner_back_to_an_unanswered_required_page(
    mock_site_context, client
):
    """Answering "yes" on page 1 after skipping ahead reopens page 2 behind the
    learner; submitting page 3 must not complete the sitting."""
    form, gate, yes, no, _gated, last = _make_form_whose_second_page_opens_on_yes()
    user = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    client.post(_fill_page_url(course, 1), {f"question_{gate.id}": str(no.id)})
    client.post(_fill_page_url(course, 1), {f"question_{gate.id}": str(yes.id)})

    response = client.post(_fill_page_url(course, 3), {f"question_{last.id}": "x"})

    assert response["Location"] == _fill_page_url(course, 2)


@pytest.mark.django_db
def test_the_page_a_learner_is_sent_back_to_says_which_question_needs_an_answer(
    mock_site_context, client
):
    form, gate, yes, _no, _gated, last = _make_form_whose_second_page_opens_on_yes()
    user = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    client.post(_fill_page_url(course, 1), {f"question_{gate.id}": str(yes.id)})

    response = client.post(
        _fill_page_url(course, 3), {f"question_{last.id}": "x"}, follow=True
    )

    assert "Question 2 needs an answer before you can continue." in (
        response.content.decode()
    )


@pytest.mark.django_db
def test_the_last_page_leaves_the_sitting_incomplete_while_a_required_page_is_unanswered(
    mock_site_context, client
):
    form, gate, yes, _no, _gated, last = _make_form_whose_second_page_opens_on_yes()
    user = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    client.post(_fill_page_url(course, 1), {f"question_{gate.id}": str(yes.id)})

    client.post(_fill_page_url(course, 3), {f"question_{last.id}": "x"})

    assert FormProgress.objects.get(user=user, form=form).completed_time is None


@pytest.mark.django_db
def test_submit_and_exit_on_a_partial_sitting_records_the_unreached_on_path_page(
    mock_site_context, client
):
    form, gate, yes, _no, gated, _last = _make_form_whose_second_page_opens_on_yes()
    form.submit_on_exit = True
    form.save()
    user = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    client.post(
        _exit_url(course),
        {"page_number": "1", f"question_{gate.id}": str(yes.id)},
    )

    asked = FormProgress.objects.get(user=user, form=form).asked
    assert str(gated.form_page_id) in asked["pages"]


def _started_form_whose_second_page_opens_on_yes(client, *, submit_on_exit=False):
    """The yes/no form above, with a date question beside the gate, started by
    a logged-in learner who has answered "yes"; page 2 is open."""
    form, gate, yes, no, _gated, _last = _make_form_whose_second_page_opens_on_yes()
    form.submit_on_exit = submit_on_exit
    form.save()
    date = FormQuestionFactory(
        form_page=gate.form_page, type="date", order=1, required=False
    )
    user = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    client.post(_fill_page_url(course, 1), {f"question_{gate.id}": str(yes.id)})
    return course, gate, no, date


@pytest.mark.django_db
def test_a_rejected_page_is_re_rendered_along_the_path_its_saved_answers_give(
    mock_site_context, client
):
    """Switching the gate to "no" is saved even though the date beside it is
    rejected, so the 422 page must already count page 2 as closed."""
    course, gate, no, date = _started_form_whose_second_page_opens_on_yes(client)

    response = client.post(
        _fill_page_url(course, 1),
        {f"question_{gate.id}": str(no.id), f"question_{date.id}": "banana"},
    )

    assert response.status_code == 422
    assert "Page 1 of 2" in response.content.decode()
    assert [link["url"] for link in response.context["page_links"]] == [
        _fill_page_url(course, 1),
        _fill_page_url(course, 3),
    ]


@pytest.mark.django_db
def test_submit_and_exit_re_renders_a_rejected_page_along_the_path_its_saved_answers_give(
    mock_site_context, client
):
    course, gate, no, date = _started_form_whose_second_page_opens_on_yes(
        client, submit_on_exit=True
    )

    response = client.post(
        _exit_url(course),
        {
            "page_number": "1",
            f"question_{gate.id}": str(no.id),
            f"question_{date.id}": "banana",
        },
    )

    assert response.status_code == 422
    assert "Page 1 of 2" in response.content.decode()


@pytest.mark.django_db
def test_outline_on_finalising_response_shows_the_finalised_state(
    mock_site_context, client
):
    """The start screen that finalises an abandoned submit-on-exit attempt draws the
    outline from after the finalise. It used to show the item as in progress."""
    user = UserFactory()
    form = _make_quiz_form(submit_on_exit=True)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert response.context["current_entry"]["status"] == "FAILED"


def _question_label(content: str, question: FormQuestion) -> str:
    """The "Question N" label on a question's incorrect-answer card."""
    card = content.split(f'data-testid="incorrect-question-{question.id}"', 1)[1]
    match = re.search(r"Question \d+", card)
    assert match is not None
    return match.group(0)


@pytest.mark.django_db
def test_quiz_results_page_labels_a_wrong_answer_with_the_served_number(
    mock_site_context: object,
    client: Client,
) -> None:
    user = UserFactory()
    form, (q1, q2, q3) = _math_quiz()
    course = course_with_form(form)
    register_user_for_course(course, user)
    attempt = form_attempt(course, user, form)
    attempt.served_paper = served_paper_of(
        [
            (q3.form_page, [q3]),
            (q1.form_page, [q1, q2]),
        ],
        {q: list(q.options.all()) for q in (q1, q2, q3)},
    )
    attempt.save()
    attempt.complete()
    client.force_login(user)

    content = client.get(_complete_url(course)).content.decode()

    assert _question_label(content, q3) == "Question 1"


@pytest.mark.django_db
def test_quiz_results_page_without_a_served_paper_labels_with_the_authored_number(
    mock_site_context, client
):
    user = UserFactory()
    form, (q1, q2, q3) = _math_quiz()
    course = course_with_form(form)
    register_user_for_course(course, user)
    _sit_math_quiz(course, user, form, [q1, q2, q3], ["7", "6", "11"])
    client.force_login(user)

    content = client.get(_complete_url(course)).content.decode()

    assert _question_label(content, q3) == "Question 3"


# ---------------------------------------------------------------------------
# A drawing page serves only the questions the sitting drew
# ---------------------------------------------------------------------------

POOL_SIZE = 5
POOL_DRAW = 2


@dataclass
class PoolQuiz:
    """A quiz whose first page draws POOL_DRAW of POOL_SIZE questions, then a fixed page."""

    course: Course
    form: Form
    user: User
    pool_page: FormPage
    pool: list[FormQuestion]
    closing: FormQuestion

    @property
    def sitting_question_count(self) -> int:
        return POOL_DRAW + 1

    def paper_of(self, sitting: FormProgress) -> ServedPaper:
        assert sitting.served_paper is not None
        return cast("ServedPaper", sitting.served_paper)

    def drawn_pool_questions(self, sitting: FormProgress) -> list[FormQuestion]:
        drawn = set(self.paper_of(sitting)["pages"][0]["children"])
        return [question for question in self.pool if str(question.id) in drawn]


@pytest.fixture
def pool_quiz(
    mock_site_context: object, client: Client, monkeypatch: pytest.MonkeyPatch
) -> PoolQuiz:
    form = FormFactory(
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        quiz_show_incorrect=True,
    )
    pool_page: FormPage = FormPageFactory(form=form, order=0, draw=POOL_DRAW)
    closing_page: FormPage = FormPageFactory(form=form, order=1)
    pool: list[FormQuestion] = [
        FormQuestionFactory(
            form_page=pool_page,
            question=f"Pool question number {number}",
            type="multiple_choice",
            order=number,
            required=True,
        )
        for number in range(POOL_SIZE)
    ]
    closing: FormQuestion = FormQuestionFactory(
        form_page=closing_page,
        question="Closing question",
        type="multiple_choice",
        order=0,
        required=True,
    )
    for question in [*pool, closing]:
        QuestionOptionFactory(question=question, text="Right", correct=True, order=0)
        QuestionOptionFactory(question=question, text="Wrong", correct=False, order=1)
    user: User = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    _set_new_seed(monkeypatch, seed_serving(form, lambda paper: True))
    return PoolQuiz(course, form, user, pool_page, pool, closing)


def _latest_sitting(quiz: PoolQuiz) -> FormProgress:
    sitting: FormProgress = FormProgress.objects.filter(
        form=quiz.form, user=quiz.user
    ).latest("start_time")
    return sitting


def _sit_pool_quiz(
    client: Client, quiz: PoolQuiz, *, option_text: str = "Right"
) -> FormProgress:
    """Start a sitting and post each served page, choosing `option_text` everywhere."""
    client.get(_form_start_url(quiz.course))
    sitting = _latest_sitting(quiz)
    for page_number, served_page in enumerate(quiz.paper_of(sitting)["pages"], 1):
        data = {
            f"question_{child_id}": str(
                QuestionOption.objects.get(question_id=child_id, text=option_text).id
            )
            for child_id in served_page["children"]
        }
        client.post(_fill_page_url(quiz.course, page_number), data)
    completed = _latest_sitting(quiz)
    assert completed.completed_time is not None
    return completed


def _resit_on_another_draw(
    client: Client, quiz: PoolQuiz, monkeypatch: pytest.MonkeyPatch, first: FormProgress
) -> int:
    """Switch the next sitting to a seed that draws a different set; return the seed."""
    first_drawn = quiz.paper_of(first)["pages"][0]["children"]
    seed = seed_serving(
        quiz.form, lambda paper: set(paper["pages"][0]["children"]) != set(first_drawn)
    )
    _set_new_seed(monkeypatch, seed)
    return seed


@pytest.mark.django_db
def test_the_start_screen_counts_the_drawn_questions_not_the_pool(
    pool_quiz: PoolQuiz, client: Client
) -> None:
    response = client.get(_landing_url(pool_quiz.course))
    content = response.content.decode()

    assert response.context["question_count"] == pool_quiz.sitting_question_count
    assert _setting_value(content, "questions") == str(pool_quiz.sitting_question_count)


@pytest.mark.django_db
def test_the_runner_counts_and_numbers_cover_only_the_drawn_questions(
    pool_quiz: PoolQuiz, client: Client
) -> None:
    client.get(_form_start_url(pool_quiz.course))
    sitting = _latest_sitting(pool_quiz)
    drawn = pool_quiz.drawn_pool_questions(sitting)

    response = client.get(_fill_page_url(pool_quiz.course, 1))

    assert response.context["total_question_count"] == pool_quiz.sitting_question_count
    assert response.context["answered_count"] == 0
    assert response.context["question_positions"] == {
        question.id: position
        for position, question in enumerate([*drawn, pool_quiz.closing], 1)
    }
    assert [child.id for child in response.context["page_children"]] == [
        question.id for question in drawn
    ]


@pytest.mark.django_db
def test_reloading_and_resuming_a_drawn_sitting_show_the_same_children(
    pool_quiz: PoolQuiz, client: Client
) -> None:
    client.get(_form_start_url(pool_quiz.course))
    url = _fill_page_url(pool_quiz.course, 1)
    first = [child.id for child in client.get(url).context["page_children"]]

    reloaded = [child.id for child in client.get(url).context["page_children"]]
    resumed = client.get(_form_start_url(pool_quiz.course), follow=True)

    assert reloaded == first
    assert [child.id for child in resumed.context["page_children"]] == first


@pytest.mark.django_db
def test_a_retake_on_another_seed_draws_a_different_set(
    pool_quiz: PoolQuiz, client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = _sit_pool_quiz(client, pool_quiz)
    _resit_on_another_draw(client, pool_quiz, monkeypatch, first)

    client.get(_form_start_url(pool_quiz.course))
    second = _latest_sitting(pool_quiz)

    assert second.pk != first.pk
    assert {question.id for question in pool_quiz.drawn_pool_questions(second)} != {
        question.id for question in pool_quiz.drawn_pool_questions(first)
    }


@pytest.mark.django_db
def test_two_completed_draws_have_equal_max_scores_and_no_outdated_notice(
    pool_quiz: PoolQuiz, client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = _sit_pool_quiz(client, pool_quiz)
    _resit_on_another_draw(client, pool_quiz, monkeypatch, first)
    second = _sit_pool_quiz(client, pool_quiz)

    response = client.get(_complete_url(pool_quiz.course))

    assert first.scores is not None
    assert second.scores is not None
    assert first.scores["max_score"] == second.scores["max_score"]
    assert second.scores["max_score"] == pool_quiz.sitting_question_count
    assert response.context["stored_score_outdated"] is False
    assert "not been re-marked" not in response.content.decode()


@pytest.mark.django_db
def test_the_results_review_names_no_undrawn_question(
    pool_quiz: PoolQuiz, client: Client
) -> None:
    sitting = _sit_pool_quiz(client, pool_quiz, option_text="Wrong")
    drawn = pool_quiz.drawn_pool_questions(sitting)
    undrawn = [question for question in pool_quiz.pool if question not in drawn]

    response = client.get(_complete_url(pool_quiz.course))
    content = response.content.decode()

    reviewed = [row["question"] for row in sitting.get_incorrect_quiz_answers()]
    assert set(reviewed) == {*drawn, pool_quiz.closing}
    assert all(question.question in content for question in drawn)
    assert not any(question.question in content for question in undrawn)


@pytest.mark.django_db
def test_posting_an_answer_for_an_undrawn_question_stores_nothing_for_it(
    pool_quiz: PoolQuiz, client: Client
) -> None:
    client.get(_form_start_url(pool_quiz.course))
    sitting = _latest_sitting(pool_quiz)
    drawn = pool_quiz.drawn_pool_questions(sitting)
    undrawn = [question for question in pool_quiz.pool if question not in drawn]
    data = {
        f"question_{question.id}": str(question.options.get(text="Right").id)
        for question in pool_quiz.pool
    }

    client.post(_fill_page_url(pool_quiz.course, 1), data)

    assert set(sitting.answers.values_list("question_id", flat=True)) == {
        question.id for question in drawn
    }
    assert not QuestionAnswer.objects.filter(question__in=undrawn).exists()


def _start_page_content(client: Client, *, time_limit_minutes: int | None) -> str:
    user = UserFactory()
    form = FormFactory(time_limit_minutes=time_limit_minutes)
    FormQuestionFactory(form_page=FormPageFactory(form=form, order=0), order=0)
    course = course_with_form(form)
    register_user_for_course(course, user)
    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response: HttpResponse = client.get(url)
    return response.content.decode()


@pytest.mark.django_db
def test_form_start_page_shows_the_time_limit_and_notice_for_a_timed_quiz(
    mock_site_context, client
):
    content = _start_page_content(client, time_limit_minutes=90)

    assert 'data-testid="quiz-setting-time-limit"' in content
    assert "1 hour 30 minutes" in content
    assert "The clock keeps running if you leave." in content


@pytest.mark.django_db
def test_form_start_page_shows_no_time_limit_for_an_untimed_quiz(
    mock_site_context, client
):
    content = _start_page_content(client, time_limit_minutes=None)

    assert "time limit" not in content


# ---------------------------------------------------------------------------
# A sitting runs on the question versions it was served
# ---------------------------------------------------------------------------


@dataclass
class RevisedQuiz:
    course: Course
    question: FormQuestion
    learner: User
    client: Client


@pytest.fixture
def revisable_quiz(mock_site_context: object, client: Client) -> RevisedQuiz:
    """A one-question quiz whose number question allows up to 10, with version 1 saved
    and a learner logged in who has not yet started."""
    form = FormFactory(strategy=FormStrategy.QUIZ)
    page = FormPageFactory(form=form, order=0)
    question: FormQuestion = FormQuestionFactory(
        form_page=page,
        type="number",
        order=0,
        required=True,
        question="Original wording",
        max="10",
    )
    save_question_version(question, [], "c1")
    learner: User = UserFactory()
    course = course_with_form(form)
    register_user_for_course(course, learner)
    client.force_login(learner)
    return RevisedQuiz(course, question, learner, client)


def _start_sitting(quiz: RevisedQuiz) -> None:
    quiz.client.get(_form_start_url(quiz.course))


@pytest.mark.django_db
def test_a_sitting_started_before_a_revision_shows_version_one_wording(
    revisable_quiz: RevisedQuiz,
) -> None:
    _start_sitting(revisable_quiz)
    revise_question(revisable_quiz.question, question="Revised wording", max="5")

    body = revisable_quiz.client.get(_fill_page_url(revisable_quiz.course, 1)).content

    assert b"Original wording" in body
    assert b"Revised wording" not in body


@pytest.mark.django_db
def test_a_sitting_started_before_a_revision_accepts_an_answer_valid_under_version_one(
    revisable_quiz: RevisedQuiz,
) -> None:
    _start_sitting(revisable_quiz)
    revise_question(revisable_quiz.question, max="5")

    response = revisable_quiz.client.post(
        _fill_page_url(revisable_quiz.course, 1),
        {f"question_{revisable_quiz.question.id}": "8"},
    )

    assert response.status_code != 422
    assert QuestionAnswer.objects.get().text_answer == "8"


@pytest.mark.django_db
def test_a_sitting_started_after_a_revision_shows_version_two_wording(
    revisable_quiz: RevisedQuiz,
) -> None:
    revise_question(revisable_quiz.question, question="Revised wording")
    _start_sitting(revisable_quiz)

    body = revisable_quiz.client.get(_fill_page_url(revisable_quiz.course, 1)).content

    assert b"Revised wording" in body
    assert b"Original wording" not in body


def _results_url(course: Course) -> str:
    return reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )


def _revised_after_a_wrong_answer(client: Client) -> _MonkeyPatchedWSGIResponse:
    """The results page of a completed sitting that chose the wrong option on version 1
    of its question, after the question was revised to version 2."""
    quiz = versioned_quiz()
    user = UserFactory()
    course = course_with_form(quiz.form)
    register_user_for_course(course, user)
    progress = form_attempt(
        course,
        user,
        quiz.form,
        completed_time=timezone.now(),
        served_paper=quiz.paper,
        scores={"score": 0, "max_score": 1},
    )
    QuestionAnswerFactory(
        form_progress=progress, question=quiz.question
    ).selected_options.add(quiz.wrong)
    revise_to_version_two(quiz)
    client.force_login(user)
    return client.get(_results_url(course))


@pytest.mark.django_db
def test_results_page_shows_the_wording_of_the_version_the_sitting_was_served(
    mock_site_context: object, client: Client
) -> None:
    response = _revised_after_a_wrong_answer(client)

    assert b"Original wording" in response.content
    assert b"Revised wording" not in response.content


@pytest.mark.django_db
def test_results_page_lists_the_correct_answers_of_the_version_the_sitting_was_served(
    mock_site_context: object, client: Client
) -> None:
    response = _revised_after_a_wrong_answer(client)

    (item,) = response.context["incorrect_answers"]
    assert [o.text for o in item["correct_options"]] == ["Original right"]


@pytest.mark.django_db
def test_results_page_of_a_revised_question_does_not_flag_the_score_as_outdated(
    mock_site_context: object, client: Client
) -> None:
    response = _revised_after_a_wrong_answer(client)

    assert response.context["stored_score_outdated"] is False


@pytest.mark.django_db
def test_results_page_query_count_has_the_same_bound_for_two_and_six_questions(
    mock_site_context: object,
    client: Client,
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    def results_page_with(question_count: int) -> tuple[Course, User]:
        form: Form = FormFactory(strategy=FormStrategy.QUIZ, quiz_show_incorrect=True)
        page = FormPageFactory(form=form, order=0)
        questions = [
            FormQuestionFactory(form_page=page, type="multiple_choice", order=i)
            for i in range(question_count)
        ]
        chosen = []
        for question in questions:
            QuestionOptionFactory(question=question, correct=True, order=0)
            chosen.append(QuestionOptionFactory(question=question, order=1))
            save_question_version(question, list(question.options.all()), "c1")
        user = cast(User, UserFactory())
        course = course_with_form(form, slug=f"results-{question_count}")
        register_user_for_course(course, user)
        progress = form_attempt(
            course,
            user,
            form,
            completed_time=timezone.now(),
            served_paper=build_served_paper(Form.objects.get(pk=form.pk)),
            scores={"score": 0, "max_score": question_count},
        )
        for question, option in zip(questions, chosen, strict=True):
            QuestionAnswerFactory(
                form_progress=progress, question=question
            ).selected_options.add(option)
        for question in questions:
            revise_question(question, question="Revised")
        return course, user

    two, two_user = results_page_with(2)
    six, six_user = results_page_with(6)

    client.force_login(two_user)
    with django_assert_max_num_queries(75):
        two_response = client.get(_results_url(two))
    client.force_login(six_user)
    with django_assert_max_num_queries(75):
        six_response = client.get(_results_url(six))

    assert (two_response.status_code, six_response.status_code) == (200, 200)


@pytest.mark.django_db
def test_results_page_shows_the_moderated_score_and_its_verdict(
    mock_site_context, client
):
    response = _completed_quiz_results_page(
        client,
        score=1,
        max_score=2,
        moderated_scores={"score": 2, "max_score": 2},
    )

    assert response.context["scores"] == {"score": 2, "max_score": 2}
    assert response.context["percentage"] == 100
    assert response.context["quiz_verdict"] == "passed"


MODERATION_REASON = "The marker overlooked a correct answer."
MARK_MODERATOR_NAME = "Quentin Moderator"


@dataclass
class ModeratedMathQuiz:
    """A math quiz sat with one wrong answer that a mark moderation then awarded."""

    course: Course
    user: User
    sitting: FormProgress


@pytest.fixture
def moderated_math_quiz(mock_site_context: object) -> ModeratedMathQuiz:
    """System mark 2/3 (not passed); effective mark 3/3 (passed)."""
    user = UserFactory()
    form, questions = _math_quiz()
    course = course_with_form(form)
    register_user_for_course(course, user)
    sitting = _sit_math_quiz(course, user, form, questions, ["7", "6", "12"])
    MarkModerationFactory(
        form_progress=sitting,
        question=questions[0],
        awarded=True,
        system_mark=False,
        reason=MODERATION_REASON,
        moderator=UserFactory(first_name="Quentin", last_name="Moderator"),
        moderator_label=MARK_MODERATOR_NAME,
    )
    sitting.moderated_scores = {"score": 3, "max_score": 3}
    sitting.save()
    return ModeratedMathQuiz(course, user, sitting)


@pytest.mark.django_db
def test_results_page_of_a_moderated_sitting_carries_the_moderated_flag(
    moderated_math_quiz: ModeratedMathQuiz, client: Client
) -> None:
    client.force_login(moderated_math_quiz.user)

    response = client.get(_complete_url(moderated_math_quiz.course))

    assert response.context["is_moderated"] is True


@pytest.mark.django_db
def test_results_page_of_a_moderated_sitting_shows_the_moderated_badge_once_beside_the_score(
    moderated_math_quiz: ModeratedMathQuiz, client: Client
) -> None:
    client.force_login(moderated_math_quiz.user)

    content = client.get(_complete_url(moderated_math_quiz.course)).content.decode()

    assert content.count('data-testid="moderated-badge"') == 1


@pytest.mark.django_db
def test_results_page_of_a_moderated_sitting_shows_the_effective_result(
    moderated_math_quiz: ModeratedMathQuiz, client: Client
) -> None:
    client.force_login(moderated_math_quiz.user)

    content = client.get(_complete_url(moderated_math_quiz.course)).content.decode()

    assert "Quiz passed" in content
    assert _testid_text(content, "quiz-score") == "3 / 3"


@pytest.mark.django_db
def test_results_page_of_a_moderated_sitting_hides_the_system_mark_reason_and_moderator(
    moderated_math_quiz: ModeratedMathQuiz, client: Client
) -> None:
    client.force_login(moderated_math_quiz.user)

    content = client.get(_complete_url(moderated_math_quiz.course)).content.decode()

    assert "2 / 3" not in html.unescape(content).replace("\u2009", " ")
    assert MODERATION_REASON not in content
    assert MARK_MODERATOR_NAME not in content


@pytest.mark.django_db
def test_results_page_of_a_moderated_sitting_drops_the_awarded_question_from_the_review(
    moderated_math_quiz: ModeratedMathQuiz, client: Client
) -> None:
    client.force_login(moderated_math_quiz.user)

    response = client.get(_complete_url(moderated_math_quiz.course))

    assert response.context["incorrect_answers"] == []


@pytest.mark.django_db
def test_opening_the_results_page_marks_the_verdict_flip_notification_read(
    moderated_math_quiz: ModeratedMathQuiz,
    client: Client,
    django_capture_on_commit_callbacks: Callable,
) -> None:
    sitting = moderated_math_quiz.sitting
    current = MarkModeration.objects.get(form_progress=sitting)
    with django_capture_on_commit_callbacks(execute=True):
        moderate_mark(
            sitting=sitting,
            question=current.question,
            awarded=False,
            moderator=UserFactory(),
            reason=MODERATION_REASON,
            expected_current_id=current.pk,
        )
    notification = moderated_math_quiz.user.notifications.get(category="mark.moderated")
    assert notification.read_at is None
    client.force_login(moderated_math_quiz.user)

    client.get(_complete_url(moderated_math_quiz.course))

    notification.refresh_from_db()
    assert notification.read_at is not None


@pytest.mark.django_db
def test_results_page_of_an_unmoderated_sitting_shows_no_moderated_badge(
    mock_site_context: object, client: Client
) -> None:
    response = _completed_quiz_results_page(client, score=1, max_score=2)

    assert b'data-testid="moderated-badge"' not in response.content


@pytest.mark.django_db
def test_results_page_of_a_moderation_that_removed_a_pass_offers_a_retry(
    mock_site_context: object, client: Client
) -> None:
    response = _completed_quiz_results_page(
        client, score=2, max_score=2, moderated_scores={"score": 1, "max_score": 2}
    )

    assert response.context["quiz_verdict"] == "failed"
    assert "Retry quiz" in response.content.decode()


@pytest.mark.django_db
def test_previous_attempts_list_shows_the_effective_score_with_the_moderated_badge(
    moderated_math_quiz: ModeratedMathQuiz, client: Client
) -> None:
    client.force_login(moderated_math_quiz.user)

    content = client.get(_landing_url(moderated_math_quiz.course)).content.decode()

    attempts = content.split('data-testid="previous-submission-score"')[1].split(
        "</section>"
    )[0]
    attempts_text = " ".join(html.unescape(attempts).split())
    assert "100%" in attempts_text
    assert "(3 / 3)" in attempts_text
    assert 'data-testid="moderated-badge"' in attempts
    assert MODERATION_REASON not in content
    assert MARK_MODERATOR_NAME not in content


@pytest.mark.django_db
def test_previous_attempts_list_of_an_unmoderated_sitting_has_no_moderated_badge(
    mock_site_context: object, client: Client
) -> None:
    user = UserFactory()
    form, questions = _math_quiz()
    course = course_with_form(form)
    register_user_for_course(course, user)
    _sit_math_quiz(course, user, form, questions, ["8", "6", "12"])
    client.force_login(user)

    content = client.get(_landing_url(course)).content.decode()

    assert 'data-testid="moderated-badge"' not in content


CHANGED_MARK_NOTE = "Your mark for this question was changed on review."


@pytest.mark.django_db
def test_results_page_notes_a_removed_mark_question_only_without_reason_or_moderator(
    mock_site_context: object, client: Client
) -> None:
    """A question whose mark was removed used to show "Marked wrong" with no explanation."""
    user = UserFactory()
    form, questions = _math_quiz()
    course = course_with_form(form)
    register_user_for_course(course, user)
    sitting = _sit_math_quiz(course, user, form, questions, ["8", "7", "12"])
    MarkModerationFactory(
        form_progress=sitting,
        question=questions[0],
        awarded=False,
        system_mark=True,
        reason=MODERATION_REASON,
        moderator=UserFactory(first_name="Quentin", last_name="Moderator"),
        moderator_label=MARK_MODERATOR_NAME,
    )
    client.force_login(user)

    content = client.get(_complete_url(course)).content.decode()

    removed = content.split(f'data-testid="incorrect-question-{questions[0].id}"')[
        1
    ].split('data-testid="incorrect-question-')[0]
    unmoderated = content.split(f'data-testid="incorrect-question-{questions[1].id}"')[
        1
    ]
    assert CHANGED_MARK_NOTE in removed
    assert CHANGED_MARK_NOTE not in unmoderated
    assert content.count(CHANGED_MARK_NOTE) == 1
    assert MODERATION_REASON not in content
    assert MARK_MODERATOR_NAME not in content
