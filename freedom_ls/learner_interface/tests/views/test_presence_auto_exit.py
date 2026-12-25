"""The call a page makes when its presence clock reaches zero."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import lxml.html
import pytest
import time_machine

from django.db import connection
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.content_engine.models.courses import CourseVisibility
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.form_engine.enums import (
    CompletionReason,
    Disturbance,
    DisturbanceKind,
    FormStrategy,
)
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import FormProgress
from freedom_ls.learner_progress.factories import (
    AutoExitFactory,
    CourseFormAttemptFactory,
    LastInteractionFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import (
    AutoExit,
    CourseFormAttempt,
    LastInteraction,
)
from freedom_ls.learner_progress.tests.helpers import course_progress_record

NOW = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)


def _setup(**topic_fields: object):
    course = CourseFactory()
    placement = course.items.create(
        child=TopicFactory(presence_timeout_seconds=150, **topic_fields), order=0
    )
    user = UserFactory()
    record = course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    return course, placement, user, record, client


def _url(course: Course, index: int = 1) -> str:
    return reverse(
        "learner_interface:presence_auto_exit",
        kwargs={"course_slug": course.slug, "index": index},
    )


def _stamp(user, record, placement, *, at: datetime) -> LastInteraction:
    stamp: LastInteraction = LastInteractionFactory(
        user=user,
        last_interaction_at=at,
        course_progress=record,
        collection_item=placement,
        timeout_seconds=150,
        warning_seconds=60,
        exit=PresenceExit.DASHBOARD,
    )
    return stamp


@pytest.mark.django_db
def test_an_exit_on_time_writes_one_row_and_answers_the_redirect(
    mock_site_context,
) -> None:
    course, placement, user, record, client = _setup()
    _stamp(user, record, placement, at=NOW)

    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        response = client.post(_url(course))

    auto_exit = AutoExit.objects.get()
    assert response.json() == {"redirect": reverse("learner_interface:dashboard")}
    assert (auto_exit.trigger, auto_exit.collection_item_id) == (
        "client_countdown",
        placement.pk,
    )


@pytest.mark.django_db
def test_a_page_clock_a_little_ahead_of_the_server_still_exits(
    mock_site_context,
) -> None:
    course, placement, user, record, client = _setup()
    _stamp(user, record, placement, at=NOW)

    with time_machine.travel(NOW + timedelta(seconds=146), tick=False):
        response = client.post(_url(course))

    assert "redirect" in response.json()


@pytest.mark.django_db
def test_a_record_another_tab_moved_answers_the_seconds_left(mock_site_context) -> None:
    course, placement, user, record, client = _setup()
    _stamp(user, record, placement, at=NOW + timedelta(seconds=100))

    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        response = client.post(_url(course))

    assert response.json() == {"seconds_left": 100}
    assert not AutoExit.objects.exists()


@pytest.mark.django_db
def test_no_record_answers_this_placements_timeout_and_claims_the_clock(
    mock_site_context,
) -> None:
    course, placement, user, _, client = _setup()

    with time_machine.travel(NOW, tick=False):
        response = client.post(_url(course))

    stamp = LastInteraction._base_manager.get(user=user)
    assert response.json() == {"seconds_left": 150}
    assert (stamp.collection_item_id, stamp.last_interaction_at) == (placement.pk, NOW)
    assert not AutoExit.objects.exists()


@pytest.mark.django_db
def test_a_page_left_idle_after_another_tab_stopped_the_clock_exits_at_its_next_zero(
    mock_site_context,
) -> None:
    course, placement, user, _, client = _setup()
    LastInteractionFactory(user=user, last_interaction_at=NOW)
    with time_machine.travel(NOW, tick=False):
        client.post(_url(course))

    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        response = client.post(_url(course))

    assert "redirect" in response.json()
    assert AutoExit.objects.get().collection_item_id == placement.pk


@pytest.mark.django_db
def test_a_record_for_another_placement_answers_this_placements_timeout(
    mock_site_context,
) -> None:
    course, _, user, record, client = _setup()
    other = course.items.create(
        child=TopicFactory(presence_timeout_seconds=90), order=1
    )
    _stamp(user, record, other, at=NOW - timedelta(minutes=10))

    response = client.post(_url(course))

    assert response.json() == {"seconds_left": 150}
    assert not AutoExit.objects.exists()


@pytest.mark.django_db
def test_a_call_after_the_exit_was_recorded_writes_no_second_row(
    mock_site_context,
) -> None:
    course, placement, user, record, client = _setup()
    LastInteractionFactory(user=user, last_interaction_at=NOW)
    AutoExitFactory(course_progress=record, collection_item=placement)

    response = client.post(_url(course))

    assert response.json() == {"seconds_left": 150}
    assert AutoExit.objects.count() == 1


@pytest.mark.django_db
def test_a_get_exit_call_is_not_allowed(mock_site_context) -> None:
    course, *_, client = _setup()

    assert client.get(_url(course)).status_code == 405


@pytest.mark.django_db
def test_an_exit_call_for_a_course_hidden_from_the_learner_is_not_found(
    mock_site_context,
) -> None:
    course = CourseFactory(visibility=CourseVisibility.HIDDEN)
    course.items.create(child=TopicFactory(presence_timeout_seconds=150), order=0)
    client = Client()
    client.force_login(UserFactory())

    assert client.post(_url(course)).status_code == 404


@pytest.mark.django_db
def test_the_dashboard_after_an_exit_shows_a_callout_linking_back_not_a_toast(
    mock_site_context,
) -> None:
    course, placement, user, record, client = _setup()
    _stamp(user, record, placement, at=NOW)
    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        client.post(_url(course))

    page = lxml.html.fromstring(
        client.get(reverse("learner_interface:dashboard")).content
    )

    toast = _toasts(page)
    assert len(toast) == 1
    assert toast[0].get("data-persistent") is not None
    assert toast[0].cssselect("a")[0].get("href") == reverse(
        "learner_interface:course_home", kwargs={"course_slug": course.slug}
    )
    assert page.cssselect('[data-testid="auto-exit-callout"]') == []


def _toasts(page: lxml.html.HtmlElement) -> list[lxml.html.HtmlElement]:
    """The rendered toasts, not the empty cards page JS clones."""
    return list(page.cssselect("#toast-region-polite [data-severity]"))


def _login_target(course: Course) -> str:
    next_url = reverse(
        "learner_interface:course_home", kwargs={"course_slug": course.slug}
    )
    return f"{reverse('account_login')}?next={next_url}"


def _logout_stamp(user, record, placement) -> None:
    LastInteractionFactory(
        user=user,
        last_interaction_at=NOW,
        course_progress=record,
        collection_item=placement,
        timeout_seconds=150,
        warning_seconds=60,
        exit=PresenceExit.LOGOUT,
    )


@pytest.mark.django_db
def test_a_logout_exit_answers_the_login_target_and_signs_the_learner_out(
    mock_site_context,
) -> None:
    course, placement, user, record, client = _setup()
    _logout_stamp(user, record, placement)

    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        response = client.post(_url(course))

    assert response.json() == {"redirect": _login_target(course)}
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
def test_the_login_page_after_a_logout_exit_shows_a_persistent_toast(
    mock_site_context,
) -> None:
    course, placement, user, record, client = _setup(title="Safety rules")
    _logout_stamp(user, record, placement)
    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        client.post(_url(course))

    page = lxml.html.fromstring(client.get(_login_target(course)).content)

    toast = _toasts(page)
    assert len(toast) == 1
    assert "Safety rules" in toast[0].text_content()
    assert toast[0].get("data-persistent") is not None
    assert page.cssselect('[data-testid="auto-exit-callout"]') == []


def _quiz_setup(
    *,
    exit: str = PresenceExit.DASHBOARD,
    ruled: bool = True,
    title: str = "Safety quiz",
):
    """A learner mid-sitting at a quiz placement whose presence stamp lapsed at
    NOW + 150 seconds."""
    course = CourseFactory()
    form = FormFactory(
        title=title,
        strategy=FormStrategy.QUIZ,
        presence_timeout_seconds=150,
        disturbance=Disturbance.AUTO_FAIL if ruled else Disturbance.NONE,
    )
    placement = course.items.create(child=form, order=0)
    user = UserFactory()
    record = course_progress_record(course, user)
    attempt = CourseFormAttemptFactory(
        form=form, course_progress=record, collection_item=placement
    )
    LastInteractionFactory(
        user=user,
        last_interaction_at=NOW,
        course_progress=record,
        collection_item=placement,
        timeout_seconds=150,
        warning_seconds=60,
        exit=exit,
    )
    client = Client()
    client.force_login(user)
    sitting: FormProgress = attempt.form_progress
    return course, client, sitting


@pytest.mark.django_db
@pytest.mark.parametrize("via_server_check", [False, True], ids=["client", "server"])
def test_an_exit_from_a_ruled_quiz_completes_the_sitting_at_the_lapse(
    mock_site_context, via_server_check: bool
) -> None:
    course, client, sitting = _quiz_setup()
    lapse = NOW + timedelta(seconds=150)

    with time_machine.travel(lapse + timedelta(seconds=30), tick=False):
        if via_server_check:
            client.get(reverse("learner_interface:dashboard"))
        else:
            client.post(_url(course))

    sitting.refresh_from_db()
    assert (
        sitting.completion_reason,
        sitting.disturbance_kind,
        sitting.disturbed_at,
    ) == (CompletionReason.DISTURBED_FAIL, DisturbanceKind.AUTO_EXIT, lapse)


@pytest.mark.django_db
def test_a_logout_exit_from_a_ruled_quiz_records_auto_exit_not_logout(
    mock_site_context,
) -> None:
    course, client, sitting = _quiz_setup(exit=PresenceExit.LOGOUT)

    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        client.post(_url(course))

    sitting.refresh_from_db()
    assert sitting.disturbance_kind == DisturbanceKind.AUTO_EXIT


@pytest.mark.django_db
def test_the_toast_after_an_exit_from_a_ruled_quiz_says_the_attempt_ended(
    mock_site_context,
) -> None:
    course, client, _ = _quiz_setup(title="Safety quiz")
    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        client.post(_url(course))

    page = lxml.html.fromstring(
        client.get(reverse("learner_interface:dashboard")).content
    )

    callout = _toasts(page)[0]
    [ended] = callout.cssselect('[data-testid="exit-ended-attempt"]')
    assert "Safety quiz" in ended.text_content()


@pytest.mark.django_db
def test_the_toast_puts_the_ended_sentence_before_the_go_back_link(
    mock_site_context,
) -> None:
    """The ended sentence used to run on after the link with no full stop; the link
    now comes last as the call to action."""
    course, client, _ = _quiz_setup(title="Safety quiz")
    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        client.post(_url(course))

    page = lxml.html.fromstring(
        client.get(reverse("learner_interface:dashboard")).content
    )

    callout = _toasts(page)[0]
    markup = lxml.html.tostring(callout, encoding="unicode")
    home = reverse("learner_interface:course_home", kwargs={"course_slug": course.slug})
    assert markup.index("exit-ended-attempt") < markup.index(f'href="{home}"')


@pytest.mark.django_db
def test_the_toast_after_an_exit_from_an_unruled_quiz_does_not_say_it_ended(
    mock_site_context,
) -> None:
    course, client, sitting = _quiz_setup(ruled=False)
    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        client.post(_url(course))

    page = lxml.html.fromstring(
        client.get(reverse("learner_interface:dashboard")).content
    )

    callout = _toasts(page)[0]
    sitting.refresh_from_db()
    assert (
        callout.cssselect('[data-testid="exit-ended-attempt"]'),
        sitting.completed_time,
    ) == ([], None)


@pytest.mark.django_db
def test_an_exit_from_a_topic_leaves_the_toast_as_it_was(mock_site_context) -> None:
    course, placement, user, record, client = _setup()
    _stamp(user, record, placement, at=NOW)
    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        client.post(_url(course))

    page = lxml.html.fromstring(
        client.get(reverse("learner_interface:dashboard")).content
    )

    callout = _toasts(page)[0]
    assert not callout.cssselect('[data-testid="exit-ended-attempt"]')


@pytest.mark.django_db
def test_an_exit_from_a_ruled_quiz_with_no_open_sitting_still_records_the_exit(
    mock_site_context,
) -> None:
    course, client, sitting = _quiz_setup()
    FormProgress._base_manager.filter(pk=sitting.pk).update(completed_time=NOW)

    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        client.post(_url(course))

    page = lxml.html.fromstring(
        client.get(reverse("learner_interface:dashboard")).content
    )
    callout = _toasts(page)[0]
    assert (
        AutoExit.objects.count(),
        callout.cssselect('[data-testid="exit-ended-attempt"]'),
    ) == (1, [])


@pytest.mark.django_db
def test_an_exit_from_a_ruled_quiz_a_pause_interrupted_leaves_the_sitting_open(
    mock_site_context,
) -> None:
    course, client, sitting = _quiz_setup()
    attempt = CourseFormAttempt._base_manager.get(form_progress=sitting)
    CourseFormAttempt._base_manager.filter(pk=attempt.pk).update(
        last_interaction_at=NOW
    )
    CoursePauseFactory(
        course_progress=attempt.course_progress, started_at=NOW + timedelta(seconds=60)
    )

    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        client.post(_url(course))

    sitting.refresh_from_db()
    assert sitting.completed_time is None


@pytest.mark.django_db
def test_a_logout_exit_signs_out_after_its_transaction_has_committed(
    mock_site_context,
) -> None:
    """The logout receiver completes the learner's other sittings, each taking its
    own locks; inside the exit's transaction it would hold them in the reverse
    order of a request that starts a quiz."""
    course, client, _ = _quiz_setup(exit=PresenceExit.LOGOUT)
    outer_depth = len(connection.atomic_blocks)
    depths: list[int] = []

    with (
        patch(
            "freedom_ls.learner_interface.receivers.disturb_open_sittings_on_logout",
            side_effect=lambda *args: depths.append(len(connection.atomic_blocks)),
        ),
        time_machine.travel(NOW + timedelta(seconds=150), tick=False),
    ):
        client.post(_url(course))

    assert depths == [outer_depth]


@pytest.mark.django_db
def test_the_gap_that_caused_the_exit_is_not_credited(mock_site_context) -> None:
    course, placement, user, record, client = _setup(minimum_learning_minutes=10)
    row = TopicProgressFactory(
        course_progress=record,
        collection_item=placement,
        topic=placement.child,
        learning_seconds=None,
    )
    _stamp(user, record, placement, at=NOW)

    with time_machine.travel(NOW + timedelta(seconds=150), tick=False):
        client.post(_url(course))

    row.refresh_from_db()
    assert row.learning_seconds is None
