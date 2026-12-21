"""The notice a page shows when a presence rule applies to it."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
import time_machine

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.deadlines.factories import (
    CourseDeadlineConfigFactory,
    CoursePauseFactory,
)
from freedom_ls.form_engine.declarations import declaration_text_hash
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import Form, FormStrategy
from freedom_ls.learner_interface.presence import presence_enforced
from freedom_ls.learner_interface.tests.helpers import (
    form_attempt,
    set_due_date,
    topic_completion,
)
from freedom_ls.learner_management.tests.helpers import register_user_for_course
from freedom_ls.learner_progress.factories import (
    LastInteractionFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import (
    AutoExit,
    CourseFormAttempt,
    LastInteraction,
)
from freedom_ls.learner_progress.tests.helpers import course_progress_record


def _learner_on_topic(**topic_fields: object):
    course = CourseFactory()
    course.items.create(child=TopicFactory(**topic_fields), order=0)
    user = UserFactory()
    record = course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    return course, user, record, client, url


@pytest.mark.django_db
def test_a_topic_with_a_rule_shows_the_dialog_and_no_notice(mock_site_context) -> None:
    *_, client, url = _learner_on_topic(presence_timeout_seconds=150)

    response = client.get(url)

    assert response.status_code == 200
    assert b'data-testid="presence-notice"' not in response.content
    assert b"This page needs some activity" not in response.content
    assert b'data-testid="presence-dialog"' in response.content


@pytest.mark.django_db
def test_a_topic_without_a_rule_shows_no_notice(mock_site_context) -> None:
    *_, client, url = _learner_on_topic()

    response = client.get(url)

    assert response.status_code == 200
    assert b'data-testid="presence-notice"' not in response.content


@pytest.mark.django_db
def test_a_paused_learner_reading_a_finished_topic_sees_no_notice(
    mock_site_context,
) -> None:
    course, user, record, client, url = _learner_on_topic(presence_timeout_seconds=150)
    topic_completion(
        course, user, course.viewable_items()[0], complete_time=record.created_at
    )
    CoursePauseFactory(course_progress=record)

    response = client.get(url)

    assert response.status_code == 200
    assert b'data-testid="presence-notice"' not in response.content


def _learner_on_form_in_part(**part_fields: object):
    course = CourseFactory()
    part = CoursePartFactory(**part_fields)
    course.items.create(child=part, order=0)
    part.items.create(child=FormFactory(), order=0)
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    return client, url


@pytest.mark.django_db
def test_a_form_start_page_under_an_enforced_part_shows_the_stay_active_row(
    mock_site_context,
) -> None:
    client, url = _learner_on_form_in_part(presence_timeout_seconds=150)

    response = client.get(url)

    assert response.status_code == 200
    assert b'data-testid="presence-notice"' not in response.content
    assert b"This page needs some activity" not in response.content
    assert b'data-testid="presence-dialog"' in response.content
    assert b'data-testid="quiz-setting-stay-active"' in response.content
    assert b"Every 2 minutes 30 seconds" in response.content


@pytest.mark.django_db
def test_a_form_start_page_under_a_plain_part_shows_no_notice(
    mock_site_context,
) -> None:
    client, url = _learner_on_form_in_part()

    response = client.get(url)

    assert response.status_code == 200
    assert b'data-testid="presence-notice"' not in response.content


def _stamp(user: object) -> LastInteraction | None:
    return LastInteraction._base_manager.filter(user=user).first()


@pytest.mark.django_db
def test_an_enforced_topic_visit_stamps_the_rule_snapshot(mock_site_context) -> None:
    course, user, record, client, url = _learner_on_topic(
        presence_timeout_seconds=150, presence_warning_seconds=20
    )

    client.get(url)

    stamp = _stamp(user)
    assert stamp is not None
    assert (stamp.timeout_seconds, stamp.warning_seconds, stamp.exit) == (
        150,
        20,
        "dashboard",
    )
    assert stamp.course_progress_id == record.pk
    assert stamp.collection_item_id == course.viewable_collection_items()[0].pk


@pytest.mark.django_db
def test_an_enforced_form_start_page_stamps_the_snapshot(mock_site_context) -> None:
    course = CourseFactory()
    part = CoursePartFactory(presence_timeout_seconds=150)
    course.items.create(child=part, order=0)
    part.items.create(child=FormFactory(), order=0)
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)

    client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    stamp = _stamp(user)
    assert stamp is not None
    assert stamp.timeout_seconds == 150


@pytest.mark.django_db
def test_a_topic_without_a_rule_stamps_nothing(mock_site_context) -> None:
    _, user, _, client, url = _learner_on_topic()

    client.get(url)

    assert _stamp(user) is None


@pytest.mark.django_db
def test_a_paused_course_stamps_nothing(mock_site_context) -> None:
    _, user, record, client, url = _learner_on_topic(presence_timeout_seconds=150)
    CoursePauseFactory(course_progress=record)

    client.get(url)

    assert _stamp(user) is None


@pytest.mark.django_db
def test_a_refused_request_stamps_nothing(mock_site_context) -> None:
    course = CourseFactory()
    course.items.create(child=TopicFactory(presence_timeout_seconds=150), order=0)
    user = UserFactory()
    client = Client()
    client.force_login(user)

    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert response.status_code == 302
    assert _stamp(user) is None


@pytest.mark.django_db
def test_an_iframe_get_is_enforced_but_moves_no_stamp(mock_site_context) -> None:
    _, user, _, client, url = _learner_on_topic(presence_timeout_seconds=150)

    response = client.get(
        url, HTTP_SEC_FETCH_MODE="navigate", HTTP_SEC_FETCH_DEST="iframe"
    )

    assert response.status_code == 200
    assert b'data-testid="presence-clock"' in response.content
    assert _stamp(user) is None


@pytest.mark.django_db
def test_the_clock_element_carries_its_configuration(mock_site_context) -> None:
    *_, client, url = _learner_on_topic(
        presence_timeout_seconds=150, presence_warning_seconds=20
    )

    content = client.get(url).content

    assert b'data-timeout-seconds="150"' in content
    assert b'data-warning-seconds="20"' in content
    assert b'data-exit="dashboard"' in content
    assert b'data-ping-url="' in content


@pytest.mark.django_db
def test_a_topic_without_a_rule_renders_no_clock(mock_site_context) -> None:
    *_, client, url = _learner_on_topic()

    assert b'data-testid="presence-clock"' not in client.get(url).content


@pytest.mark.django_db
def test_marking_complete_on_an_enforced_topic_stamps(mock_site_context) -> None:
    _, user, _, client, url = _learner_on_topic(presence_timeout_seconds=150)

    client.post(url, {"mark_complete": ""})

    assert _stamp(user) is not None


def _enforced_quiz(**fields: object) -> Form:
    """A two-page quiz under a presence rule."""
    form: Form = FormFactory(
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        presence_timeout_seconds=150,
        **fields,
    )
    for order in range(2):
        page = FormPageFactory(form=form, order=order)
        question = FormQuestionFactory(form_page=page, type="multiple_choice", order=0)
        QuestionOptionFactory(question=question, correct=True, order=0)
        QuestionOptionFactory(question=question, correct=False, order=1)
    return form


def _learner_on_quiz(*, with_sitting: bool = True, **fields: object):
    form = _enforced_quiz(**fields)
    course = CourseFactory()
    course.items.create(child=form, order=0)
    user = UserFactory()
    register_user_for_course(course, user)
    if with_sitting:
        form_attempt(course, user, form)
    client = Client()
    client.force_login(user)
    return course, form, user, client


def _form_url(route: str, course: object, **extra: int) -> str:
    return reverse(
        f"learner_interface:{route}",
        kwargs={"course_slug": course.slug, "index": 1, **extra},
    )


@pytest.mark.django_db
def test_form_start_stamps_the_snapshot_and_marks_the_request_enforced(
    mock_site_context,
) -> None:
    course, _, user, client = _learner_on_quiz(with_sitting=False)

    response = client.get(_form_url("form_start", course))

    assert response.status_code == 302
    assert response.wsgi_request is not None
    assert presence_enforced(response.wsgi_request)
    stamp = _stamp(user)
    assert stamp is not None
    assert stamp.timeout_seconds == 150


@pytest.mark.django_db
def test_a_form_fill_page_get_stamps_and_carries_the_clock_for_a_form_page(
    mock_site_context,
) -> None:
    course, _, user, client = _learner_on_quiz()

    response = client.get(_form_url("form_fill_page", course, page_number=1))

    assert response.status_code == 200
    assert presence_enforced(response.wsgi_request)
    assert b'data-testid="presence-clock"' in response.content
    assert b"data-form-page" in response.content
    stamp = _stamp(user)
    assert stamp is not None
    assert stamp.timeout_seconds == 150


@pytest.mark.django_db
def test_a_next_post_that_redirects_is_marked_enforced_and_stamps(
    mock_site_context,
) -> None:
    course, form, user, client = _learner_on_quiz()
    question = form.pages.first().questions.first()

    response = client.post(
        _form_url("form_fill_page", course, page_number=1),
        {f"question_{question.pk}": str(question.options.first().pk)},
    )

    assert response.status_code == 302
    assert presence_enforced(response.wsgi_request)
    assert _stamp(user) is not None


@pytest.mark.django_db
def test_an_enforced_quiz_page_stamps_the_open_course_form_attempt(
    mock_site_context,
) -> None:
    course, _, _, client = _learner_on_quiz()
    attempt = CourseFormAttempt.objects.get()
    updated_at = attempt.updated_at

    client.get(_form_url("view_course_item", course))

    attempt.refresh_from_db()
    assert attempt.last_interaction_at is not None
    assert attempt.presence_timeout_seconds == 150
    assert attempt.updated_at == updated_at


@pytest.mark.django_db
def test_a_form_start_page_clock_is_not_a_form_page_clock(mock_site_context) -> None:
    course, _, _, client = _learner_on_quiz()

    content = client.get(_form_url("view_course_item", course)).content

    assert b'data-testid="presence-clock"' in content
    assert b"data-form-page" not in content


@pytest.mark.django_db
def test_the_declaration_page_stamps_and_its_clock_is_not_a_form_page_clock(
    mock_site_context,
) -> None:
    course, _, user, client = _learner_on_quiz(
        with_sitting=False, requires_declaration=True
    )

    response = client.get(_form_url("form_declaration", course))

    assert response.status_code == 200
    assert b'data-testid="presence-clock"' in response.content
    assert b"data-form-page" not in response.content
    assert _stamp(user) is not None


@pytest.mark.django_db
def test_a_signing_post_stamps_and_is_marked_enforced(mock_site_context) -> None:
    course, form, user, client = _learner_on_quiz(
        with_sitting=False, requires_declaration=True
    )

    response = client.post(
        _form_url("form_declaration", course),
        {
            "agreed": "on",
            "typed_name": "Thandi Nkosi",
            "text_hash": declaration_text_hash(form.effective_declaration_text()),
        },
    )

    assert response.status_code == 302
    assert presence_enforced(response.wsgi_request)
    assert _stamp(user) is not None


@pytest.mark.django_db
@pytest.mark.parametrize("route", ["form_start", "form_declaration", "form_fill_page"])
def test_a_form_route_the_learner_has_no_access_to_stamps_nothing(
    mock_site_context, route: str
) -> None:
    form = _enforced_quiz(requires_declaration=True)
    course = CourseFactory()
    course.items.create(child=form, order=0)
    user = UserFactory()
    client = Client()
    client.force_login(user)
    extra = {"page_number": 1} if route == "form_fill_page" else {}

    response = client.get(_form_url(route, course, **extra))

    assert response.status_code == 302
    assert _stamp(user) is None


@pytest.mark.django_db
def test_a_closed_form_stamps_nothing(mock_site_context) -> None:
    course, form, user, client = _learner_on_quiz()
    set_due_date(course, form, due_date=date(2020, 1, 10))
    CourseDeadlineConfigFactory(course=course, close_items="on")

    response = client.get(_form_url("form_fill_page", course, page_number=1))

    assert response.status_code == 302
    assert _stamp(user) is None


@pytest.mark.django_db
def test_a_rejected_leave_and_submit_re_renders_the_page_with_its_clock(
    mock_site_context,
) -> None:
    form: Form = FormFactory(
        strategy=FormStrategy.QUIZ,
        submit_on_exit=True,
        presence_timeout_seconds=150,
    )
    page = FormPageFactory(form=form, order=0)
    question = FormQuestionFactory(form_page=page, type="date", order=0)
    course = CourseFactory()
    course.items.create(child=form, order=0)
    user = UserFactory()
    register_user_for_course(course, user)
    form_attempt(course, user, form)
    client = Client()
    client.force_login(user)

    response = client.post(
        _form_url("form_submit_and_exit", course),
        {"page_number": "1", f"question_{question.pk}": "banana"},
    )

    assert response.status_code == 422
    assert b'data-testid="presence-clock"' in response.content
    assert b"data-form-page" in response.content


def _recording_learner():
    """A learner on the first of a recording topic (no presence rule), a form and a
    topic of a course that records learning time."""
    course = CourseFactory()
    topic = TopicFactory(minimum_learning_minutes=10)
    first = course.items.create(child=topic, order=0)
    course.items.create(child=FormFactory(strategy=FormStrategy.QUIZ), order=1)
    user = UserFactory()
    record = course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    return course, first, user, record, client


def _item_url(course, index: int) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": index},
    )


@pytest.mark.django_db
def test_a_recording_topic_with_no_rule_stamps_the_placement_without_a_rule(
    mock_site_context,
) -> None:
    course, first, user, record, client = _recording_learner()

    client.get(_item_url(course, 1))

    stamp = _stamp(user)
    assert stamp is not None
    assert (stamp.collection_item_id, stamp.course_progress_id) == (first.pk, record.pk)
    assert (stamp.timeout_seconds, stamp.warning_seconds, stamp.exit) == (
        None,
        None,
        None,
    )


@pytest.mark.django_db
def test_a_late_request_finds_no_stale_record_after_a_recording_stamp(
    mock_site_context,
) -> None:
    course, _, _, _, client = _recording_learner()
    with time_machine.travel(datetime(2026, 5, 4, 10, 0, tzinfo=UTC), tick=False):
        client.get(_item_url(course, 1))

    with time_machine.travel(datetime(2026, 5, 4, 18, 0, tzinfo=UTC), tick=False):
        response = client.get(_item_url(course, 1))

    assert response.status_code == 200
    assert not AutoExit.objects.exists()


@pytest.mark.django_db
def test_a_form_page_in_a_recording_course_stamps_nothing_without_a_rule(
    mock_site_context,
) -> None:
    course, _, user, _, client = _recording_learner()

    client.get(_item_url(course, 2))

    assert _stamp(user) is None


@pytest.mark.django_db
def test_a_topic_in_a_non_recording_course_stamps_nothing(mock_site_context) -> None:
    *_, user, _, client, url = _learner_on_topic()

    client.get(url)

    assert _stamp(user) is None


@pytest.mark.django_db
def test_a_next_post_credits_the_gap(mock_site_context) -> None:
    course, first, user, record, client = _recording_learner()
    row = TopicProgressFactory(
        course_progress=record,
        collection_item=first,
        topic=first.child,
        learning_seconds=None,
    )
    with time_machine.travel(datetime(2026, 5, 4, 10, 0, tzinfo=UTC), tick=False):
        client.get(_item_url(course, 1))

    with time_machine.travel(datetime(2026, 5, 4, 10, 1, tzinfo=UTC), tick=False):
        client.post(_item_url(course, 1), {"mark_complete": ""})

    row.refresh_from_db()
    stamp = _stamp(user)
    assert stamp is not None
    assert (row.learning_seconds, stamp.last_interaction_at) == (
        60,
        datetime(2026, 5, 4, 10, 1, tzinfo=UTC),
    )


@pytest.mark.django_db
def test_a_navigation_after_a_stamp_credits_the_gap(mock_site_context) -> None:
    course, first, _, record, client = _recording_learner()
    row = TopicProgressFactory(
        course_progress=record,
        collection_item=first,
        topic=first.child,
        learning_seconds=None,
    )
    with time_machine.travel(datetime(2026, 5, 4, 10, 0, tzinfo=UTC), tick=False):
        client.get(_item_url(course, 1))

    with time_machine.travel(datetime(2026, 5, 4, 10, 0, 40, tzinfo=UTC), tick=False):
        client.get(_item_url(course, 1))

    row.refresh_from_db()
    assert row.learning_seconds == 40


@pytest.mark.django_db
def test_a_paused_course_stamps_and_credits_nothing(mock_site_context) -> None:
    course, _, user, record, client = _recording_learner()
    CoursePauseFactory(course_progress=record)

    client.get(_item_url(course, 1))

    assert _stamp(user) is None


@pytest.mark.django_db
def test_a_prefetch_get_does_not_stamp_a_recording_topic(mock_site_context) -> None:
    course, _, user, _, client = _recording_learner()

    client.get(_item_url(course, 1), HTTP_HX_REQUEST="true")

    assert _stamp(user) is None


@pytest.mark.django_db
def test_a_superseded_record_is_never_credited(mock_site_context) -> None:
    course, first, user, record, _ = _recording_learner()
    other = course_progress_record(course, UserFactory())
    row = TopicProgressFactory(
        course_progress=record,
        collection_item=first,
        topic=first.child,
        learning_seconds=None,
    )
    # The stamp holds another learner's record on this placement.
    LastInteractionFactory(
        user=user,
        last_interaction_at=datetime(2026, 5, 4, 10, 0, tzinfo=UTC),
        course_progress=other,
        collection_item=first,
        timeout_seconds=None,
        warning_seconds=None,
        exit=None,
    )
    client = Client()
    client.force_login(user)

    with time_machine.travel(datetime(2026, 5, 4, 10, 0, 40, tzinfo=UTC), tick=False):
        client.get(_item_url(course, 1))

    row.refresh_from_db()
    assert row.learning_seconds is None


@pytest.mark.django_db
def test_a_re_view_after_a_ping_keeps_the_pings_credit(mock_site_context) -> None:
    course, first, _, record, client = _recording_learner()
    row = TopicProgressFactory(
        course_progress=record,
        collection_item=first,
        topic=first.child,
        learning_seconds=None,
        complete_time=None,
    )
    ping = reverse(
        "learner_interface:record_presence_interaction",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    with time_machine.travel(datetime(2026, 5, 4, 10, 0, tzinfo=UTC), tick=False):
        client.get(_item_url(course, 1))
    with time_machine.travel(datetime(2026, 5, 4, 10, 0, 30, tzinfo=UTC), tick=False):
        client.post(ping)

    with time_machine.travel(datetime(2026, 5, 4, 10, 0, 31, tzinfo=UTC), tick=False):
        client.get(_item_url(course, 1))

    row.refresh_from_db()
    # The ping's 30 seconds, then the re-view's own second since that ping.
    assert row.learning_seconds == 31
