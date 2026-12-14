"""The player and course detail page for a learner whose course is paused.

While paused the player shows the paused panel in place of every item, with an
unlinked outline, and every other player route goes back to the course's home
URL. Course detail keeps its CTA and shows one plain "Paused until" line."""

from __future__ import annotations

import datetime
import re
from unittest.mock import patch

import pytest
import time_machine

from django.contrib.sites.models import Site
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.actions import resume_course
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
)
from freedom_ls.form_engine.models import FormStrategy
from freedom_ls.learner_interface.tests.helpers import (
    form_attempt,
    set_due_date,
    topic_completion,
)
from freedom_ls.learner_interface.utils import COMPLETE, PAUSED
from freedom_ls.learner_progress.models import TopicProgress
from freedom_ls.learner_progress.tests.helpers import course_progress_record

COMPLETED_AT = datetime.datetime(2026, 3, 1, 10, 0, tzinfo=datetime.UTC)


def _paused_course() -> tuple:
    """A course of a topic then a pass-marked quiz, with no deadline policy."""
    course = CourseFactory()
    course.items.create(child=TopicFactory(), order=0)
    form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=70)
    course.items.create(child=form, order=1)
    return course, form


def _paused_learner(course, **pause_fields) -> tuple:
    user = UserFactory()
    record = course_progress_record(course, user)
    CoursePauseFactory(course_progress=record, **pause_fields)
    client = Client()
    client.force_login(user)
    return user, record, client


def _detail_url(course) -> str:
    return reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )


def _home_url(course: Course) -> str:
    return reverse("learner_interface:course_home", kwargs={"course_slug": course.slug})


def _text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def _urls(course) -> dict[str, str]:
    kwargs = {"course_slug": course.slug}
    return {
        "course_home": reverse("learner_interface:course_home", kwargs=kwargs),
        "view_course_item": reverse(
            "learner_interface:view_course_item", kwargs={**kwargs, "index": 1}
        ),
        "form_item": reverse(
            "learner_interface:view_course_item", kwargs={**kwargs, "index": 2}
        ),
        "form_start": reverse(
            "learner_interface:form_start", kwargs={**kwargs, "index": 2}
        ),
        "form_fill_page": reverse(
            "learner_interface:form_fill_page",
            kwargs={**kwargs, "index": 2, "page_number": 1},
        ),
        "course_finish": reverse("learner_interface:course_finish", kwargs=kwargs),
        "course_form_complete": reverse(
            "learner_interface:course_form_complete", kwargs={**kwargs, "index": 2}
        ),
        "form_submit_and_exit": reverse(
            "learner_interface:form_submit_and_exit", kwargs={**kwargs, "index": 2}
        ),
        "form_save_and_exit": reverse(
            "learner_interface:form_save_and_exit", kwargs={**kwargs, "index": 2}
        ),
    }


def _complete_topic(course, user) -> None:
    topic_completion(
        course, user, course.viewable_items()[0], complete_time=COMPLETED_AT
    )


@pytest.mark.django_db
def test_the_course_home_of_a_paused_learner_opens_the_resume_item(
    mock_site_context: Site,
) -> None:
    course, _form = _paused_course()
    _user, _record, client = _paused_learner(course)

    response = client.get(_urls(course)["course_home"])

    assert response.status_code == 302
    assert response["Location"] == _urls(course)["view_course_item"]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "route", ["form_start", "form_fill_page", "course_finish", "course_form_complete"]
)
def test_a_paused_learner_is_sent_to_the_course_home(
    mock_site_context: Site, route: str
) -> None:
    course, _form = _paused_course()
    _user, _record, client = _paused_learner(course)

    response = client.get(_urls(course)[route])

    assert response.status_code == 302
    assert response["Location"] == _home_url(course)


@pytest.mark.django_db
@pytest.mark.parametrize("route", ["view_course_item", "form_item"])
def test_every_item_of_a_paused_learner_shows_the_paused_panel(
    mock_site_context: Site, route: str
) -> None:
    course, form = _paused_course()
    user, record, client = _paused_learner(course)
    _complete_topic(course, user)
    form_attempt(course, user, form, completed_time=COMPLETED_AT)

    response = client.get(_urls(course)[route])

    html = response.content.decode()
    record.refresh_from_db()
    assert response.status_code == 200
    assert "learner_interface/course_paused.html" in [
        t.name for t in response.templates
    ]
    assert 'data-testid="course-paused-panel"' in html
    assert 'name="mark_complete"' not in html
    assert record.last_accessed_item is None
    assert record.started_at is None


@pytest.mark.django_db
@pytest.mark.parametrize(
    "route", ["form_submit_and_exit", "form_save_and_exit", "course_finish"]
)
def test_a_paused_learner_posting_to_a_write_route_changes_nothing(
    mock_site_context, route
):
    course, form = _paused_course()
    user, record, client = _paused_learner(course)
    attempt = form_attempt(course, user, form)

    response = client.post(_urls(course)[route])

    attempt.refresh_from_db()
    record.refresh_from_db()
    assert response["Location"] == _home_url(course)
    assert attempt.completed_time is None
    assert record.completed_time is None


@pytest.mark.django_db
def test_mark_complete_posted_to_an_unfinished_topic_writes_nothing_while_paused(
    mock_site_context,
):
    course, _form = _paused_course()
    _user, record, client = _paused_learner(course)

    response = client.post(_urls(course)["view_course_item"], {"mark_complete": ""})

    assert response["Location"] == _home_url(course)
    assert not record.topic_progress.exists()


@pytest.mark.django_db
def test_mark_complete_posted_to_a_completed_topic_redirects_and_keeps_its_time(
    mock_site_context,
):
    course, _form = _paused_course()
    user, _record, client = _paused_learner(course)
    completion = topic_completion(
        course, user, course.viewable_items()[0], complete_time=COMPLETED_AT
    )

    response = client.post(_urls(course)["view_course_item"], {"mark_complete": ""})

    completion.refresh_from_db()
    assert response["Location"] == _home_url(course)
    assert completion.complete_time == COMPLETED_AT


@pytest.mark.django_db
def test_an_open_attempt_keeps_its_answers_and_continues_after_resume(
    mock_site_context,
):
    course, form = _paused_course()
    page = FormPageFactory(form=form, order=0)
    FormQuestionFactory(form_page=page, type="short_text", order=0)
    user, record, client = _paused_learner(course)
    attempt = form_attempt(course, user, form)
    urls = _urls(course)

    client.post(urls["form_submit_and_exit"], {"page_number": "1"})
    client.get(urls["form_fill_page"])
    attempt.refresh_from_db()
    assert attempt.completed_time is None

    resume_course(record, actor=None, reason="Back")
    response = client.get(urls["form_fill_page"])

    assert response.status_code == 200


@pytest.mark.django_db
def test_a_completed_form_start_page_does_not_finalise_a_retake_in_progress_while_paused(
    mock_site_context,
):
    course, form = _paused_course()
    form.submit_on_exit = True
    form.save()
    user, _record, client = _paused_learner(course)
    _complete_topic(course, user)
    form_attempt(course, user, form, completed_time=COMPLETED_AT)
    retake = form_attempt(course, user, form)

    client.get(_urls(course)["form_item"])

    retake.refresh_from_db()
    assert retake.completed_time is None


@pytest.mark.django_db
@pytest.mark.parametrize("route", ["form_fill_page", "form_save_and_exit"])
def test_a_retake_of_a_completed_form_saves_no_answer_while_paused(
    mock_site_context, route
):
    course, form = _paused_course()
    form.submit_on_exit = False
    form.save()
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(form_page=page, type="short_text", order=0)
    user, _record, client = _paused_learner(course)
    _complete_topic(course, user)
    form_attempt(course, user, form, completed_time=COMPLETED_AT)
    retake = form_attempt(course, user, form)

    response = client.post(
        _urls(course)[route],
        {"page_number": "1", f"question_{question.id}": "An answer"},
    )

    assert response["Location"] == _home_url(course)
    assert not retake.answers.exists()


@pytest.mark.django_db
def test_results_of_a_completed_attempt_open_read_only_while_paused(
    mock_site_context: Site,
) -> None:
    course, form = _paused_course()
    user, _record, client = _paused_learner(course)
    form_attempt(
        course,
        user,
        form,
        completed_time=COMPLETED_AT,
        scores={"score": 1, "max_score": 2},
    )

    response = client.get(_urls(course)["course_form_complete"])

    html = response.content.decode()
    assert response.status_code == 200
    assert response.context["paused"] is True
    assert response.context["next_url"] is None
    assert response.context["previous_url"] is None
    assert f'href="{response.context["retry_url"]}"' not in html
    assert f'href="{_home_url(course)}"' in html
    assert "Back to your paused course" in html
    assert all(row["url"] is None for row in response.context["course_index"])


@pytest.mark.django_db
def test_the_paused_panel_lists_completed_results_with_their_scores(
    mock_site_context: Site,
) -> None:
    course, form = _paused_course()
    user, _record, client = _paused_learner(course)
    form_attempt(
        course,
        user,
        form,
        completed_time=COMPLETED_AT,
        scores={"score": 1, "max_score": 2},
    )

    response = client.get(_urls(course)["view_course_item"])

    html = response.content.decode()
    text = _text(html)
    assert 'data-testid="paused-results"' in html
    assert "Your results" in text
    assert f'href="{_urls(course)["course_form_complete"]}"' in html
    assert form.title in text
    assert "50% · Not passed" in text


@pytest.mark.django_db
def test_the_paused_panel_lists_no_results_when_nothing_is_complete(
    mock_site_context: Site,
) -> None:
    course, form = _paused_course()
    user, _record, client = _paused_learner(course)
    form_attempt(course, user, form)

    response = client.get(_urls(course)["view_course_item"])

    assert b'data-testid="paused-results"' not in response.content


@pytest.mark.django_db
def test_the_outline_of_a_paused_learner_links_no_row_and_shows_no_deadline(
    mock_site_context: Site,
) -> None:
    course, _form = _paused_course()
    user, _record, client = _paused_learner(course)
    _complete_topic(course, user)
    set_due_date(course, course.viewable_items()[1], due_date=datetime.date(2026, 5, 1))

    response = client.get(_urls(course)["view_course_item"])

    done, todo = response.context["course_index"]
    assert (done["status"], todo["status"]) == (COMPLETE, PAUSED)
    assert done["url"] is None
    assert todo["url"] is None
    assert todo["due_at"] is None
    assert todo["deadline_tier"] is None
    assert b'data-testid="outline-row-paused"' in response.content


@pytest.mark.django_db
@pytest.mark.parametrize("planned", [True, False])
def test_the_paused_panel_of_a_staff_pause_names_the_educator_and_offers_no_resume(
    mock_site_context: Site, planned: bool
) -> None:
    course, _form = _paused_course()
    fields = {"planned_resume_on": datetime.date(2099, 1, 5)} if planned else {}
    _user, _record, client = _paused_learner(
        course, reason="private staff reason", **fields
    )

    response = client.get(_urls(course)["view_course_item"])

    html = response.content.decode()
    text = _text(html)
    assert ("Paused until 5 Jan 2099" in text) is planned
    assert "Paused by your educator." in text
    assert ("You can continue when they resume it." in text) is not planned
    assert "Your progress is saved. Your deadlines move by the time paused." in text
    assert "Resume course" not in html
    assert "private staff reason" not in html


@pytest.mark.django_db
def test_the_paused_panel_names_no_educator_when_the_pause_ends_as_it_renders(
    mock_site_context: Site,
) -> None:
    course, _form = _paused_course()
    _user, _record, client = _paused_learner(course)

    # The access backend saw the pause; the panel's own read finds it ended.
    with patch("freedom_ls.learner_interface.views.open_pause", return_value=None):
        response = client.get(_urls(course)["view_course_item"])

    assert "Paused by your educator." not in _text(response.content.decode())


@pytest.mark.django_db
@pytest.mark.parametrize("planned", [True, False])
def test_the_detail_page_of_a_paused_learner_keeps_the_cta_and_shows_one_line(
    mock_site_context: Site, planned: bool
) -> None:
    course, _form = _paused_course()
    fields = {"planned_resume_on": datetime.date(2099, 1, 5)} if planned else {}
    _user, _record, client = _paused_learner(
        course, reason="private staff reason", **fields
    )

    response = client.get(_detail_url(course))

    html = response.content.decode()
    text = _text(html)
    assert response.context["start_url"] is not None
    assert response.context["cta_label"] is not None
    assert 'data-testid="course-paused-note"' in html
    assert ("Paused until 5 Jan 2099" in text) is planned
    assert 'data-testid="course-paused-callout"' not in html
    assert 'data-testid="outline-row-paused"' not in html
    assert "Resume course" not in html
    assert "Pause course" not in html
    assert "private staff reason" not in html


@pytest.mark.django_db
def test_once_the_planned_resume_passes_the_player_opens_again_and_writes_nothing(
    mock_site_context,
):
    course, _form = _paused_course()
    _user, record, client = _paused_learner(
        course, planned_resume_on=timezone.now().date() + datetime.timedelta(days=1)
    )

    with time_machine.travel(timezone.now() + datetime.timedelta(days=3), tick=False):
        response = client.get(_urls(course)["view_course_item"])

    assert response.status_code == 200
    assert response.context["paused"] is False
    assert record.pauses.get().ended_at is None


def _submit_on_exit_sitting_paused_then_resumed() -> tuple:
    """A learner's open submit-on-exit sitting, then a pause, then a resume."""
    course, form = _paused_course()
    form.submit_on_exit = True
    form.save()
    page = FormPageFactory(form=form, order=0)
    FormQuestionFactory(form_page=page, type="short_text", order=0)
    user = UserFactory()
    record = course_progress_record(course, user)
    _complete_topic(course, user)
    sitting = form_attempt(course, user, form)
    CoursePauseFactory(course_progress=record, started_at=timezone.now())
    resume_course(record, actor=None, reason="Back")
    client = Client()
    client.force_login(user)
    return course, form, user, sitting, client


@pytest.mark.django_db
@pytest.mark.parametrize("route", ["form_item", "form_start"])
def test_a_submit_on_exit_sitting_a_pause_interrupted_stays_open_after_resume(
    mock_site_context, route
):
    course, _form, _user, sitting, client = (
        _submit_on_exit_sitting_paused_then_resumed()
    )

    client.get(_urls(course)[route])

    sitting.refresh_from_db()
    assert sitting.completed_time is None


@pytest.mark.django_db
def test_a_submit_on_exit_sitting_left_after_resume_is_finalised(mock_site_context):
    course, _form, _user, sitting, client = (
        _submit_on_exit_sitting_paused_then_resumed()
    )
    urls = _urls(course)
    client.post(urls["form_fill_page"], {})

    client.get(urls["form_item"])

    sitting.refresh_from_db()
    assert sitting.completed_time is not None


@pytest.mark.django_db
def test_view_course_item_paused_learner_writes_no_topic_progress(mock_site_context):
    course, _form = _paused_course()
    _user, record, client = _paused_learner(course)

    client.get(_urls(course)["view_course_item"])

    assert not TopicProgress.objects.filter(course_progress=record).exists()
