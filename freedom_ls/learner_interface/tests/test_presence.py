"""The presence rule a placement resolves to and the words that describe it."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from urllib.parse import quote

import pytest

from django.contrib.messages import get_messages
from django.contrib.messages.storage.session import SessionStorage
from django.contrib.sessions.backends.db import SessionStore
from django.db import connection, transaction
from django.http import HttpRequest, HttpResponse
from django.test import RequestFactory
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.base.middleware import PERSISTENT_TAG
from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.enums import Disturbance, FormStrategy
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.learner_interface.presence import (
    PING_WRITE_GAP,
    PresenceRule,
    disturbance_rule_for,
    enforced_presence_rule,
    is_navigation,
    last_interaction_for,
    perform_auto_exit,
    presence_duration_text,
    record_interaction,
    records_learning_time,
    resolve_presence_rule,
)
from freedom_ls.learner_progress.disturbance import DisturbanceRule
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    LastInteractionFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import (
    AutoExit,
    AutoExitTrigger,
    CourseFormAttempt,
    CourseProgress,
    LastInteraction,
)
from freedom_ls.learner_progress.tests.helpers import course_progress_record


def _placement(**topic_fields: object):
    course = CourseFactory()
    placement = course.items.create(child=TopicFactory(**topic_fields), order=0)
    return course, placement


def _part_with_topic(part_fields: dict[str, object], **topic_fields: object):
    """A course holding one part that holds one topic; returns the course, the part and
    the topic's placement."""
    course = CourseFactory()
    part = CoursePartFactory(**part_fields)
    course.items.create(child=part, order=0)
    placement = part.items.create(child=TopicFactory(**topic_fields), order=0)
    return course, part, placement


@pytest.mark.django_db
def test_a_topic_with_its_own_rule_resolves_to_it(mock_site_context) -> None:
    course, placement = _placement(
        presence_timeout_seconds=150,
        presence_warning_seconds=30,
        presence_exit=PresenceExit.LOGOUT,
    )

    assert resolve_presence_rule(course, placement) == PresenceRule(
        timeout_seconds=150, warning_seconds=30, exit=PresenceExit.LOGOUT
    )


@pytest.mark.django_db
def test_the_warning_and_exit_default_when_the_topic_gives_none(
    mock_site_context,
) -> None:
    course, placement = _placement(presence_timeout_seconds=150)

    assert resolve_presence_rule(course, placement) == PresenceRule(
        timeout_seconds=150, warning_seconds=60, exit=PresenceExit.DASHBOARD
    )


@pytest.mark.django_db
@pytest.mark.parametrize("timeout", [None, 0])
def test_a_topic_with_no_timeout_has_no_rule(mock_site_context, timeout) -> None:
    course, placement = _placement(presence_timeout_seconds=timeout)

    assert resolve_presence_rule(course, placement) is None


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("paused", "closed"), [(True, False), (False, True), (True, True)]
)
def test_a_paused_or_closed_page_enforces_no_rule(
    mock_site_context, paused, closed
) -> None:
    course, placement = _placement(presence_timeout_seconds=150)

    assert (
        enforced_presence_rule(course, placement, paused=paused, closed=closed) is None
    )


@pytest.mark.django_db
def test_an_open_page_enforces_its_rule(mock_site_context) -> None:
    course, placement = _placement(presence_timeout_seconds=150)

    rule = enforced_presence_rule(course, placement, paused=False, closed=False)

    assert rule is not None
    assert rule.timeout_seconds == 150


@pytest.mark.django_db
def test_a_part_rule_reaches_a_child_with_none(mock_site_context) -> None:
    course, _, placement = _part_with_topic(
        {
            "presence_timeout_seconds": 300,
            "presence_warning_seconds": 40,
            "presence_exit": PresenceExit.LOGOUT,
        }
    )

    assert resolve_presence_rule(course, placement) == PresenceRule(
        timeout_seconds=300, warning_seconds=40, exit=PresenceExit.LOGOUT
    )


@pytest.mark.django_db
def test_a_part_rule_reaches_a_form(mock_site_context) -> None:
    course = CourseFactory()
    part = CoursePartFactory(presence_timeout_seconds=300)
    course.items.create(child=part, order=0)
    placement = part.items.create(child=FormFactory(), order=0)

    rule = resolve_presence_rule(course, placement)

    assert rule is not None
    assert rule.timeout_seconds == 300


@pytest.mark.django_db
def test_a_child_with_zero_turns_off_an_enforced_part(mock_site_context) -> None:
    course, _, placement = _part_with_topic(
        {"presence_timeout_seconds": 300}, presence_timeout_seconds=0
    )

    assert resolve_presence_rule(course, placement) is None


@pytest.mark.django_db
def test_a_child_rule_replaces_the_part_rule_whole(mock_site_context) -> None:
    course, _, placement = _part_with_topic(
        {
            "presence_timeout_seconds": 300,
            "presence_warning_seconds": 40,
            "presence_exit": PresenceExit.LOGOUT,
        },
        presence_timeout_seconds=120,
    )

    assert resolve_presence_rule(course, placement) == PresenceRule(
        timeout_seconds=120, warning_seconds=60, exit=PresenceExit.DASHBOARD
    )


@pytest.mark.django_db
def test_a_topic_placed_in_two_parts_resolves_per_placement(mock_site_context) -> None:
    course = CourseFactory()
    topic = TopicFactory()
    enforced_part = CoursePartFactory(presence_timeout_seconds=300)
    plain_part = CoursePartFactory()
    course.items.create(child=enforced_part, order=0)
    course.items.create(child=plain_part, order=1)
    enforced_placement = enforced_part.items.create(child=topic, order=0)
    plain_placement = plain_part.items.create(child=topic, order=0)

    assert resolve_presence_rule(course, enforced_placement) is not None
    assert resolve_presence_rule(course, plain_placement) is None


@pytest.mark.django_db
def test_a_top_level_child_has_no_part_to_inherit_from(mock_site_context) -> None:
    course, placement = _placement()
    course.items.create(child=CoursePartFactory(presence_timeout_seconds=300), order=1)

    assert resolve_presence_rule(course, placement) is None


@pytest.mark.django_db
def test_a_second_resolution_reads_the_memoized_collection_walk(
    mock_site_context, django_assert_max_num_queries
) -> None:
    course, _, placement = _part_with_topic({"presence_timeout_seconds": 300})
    course = Course.objects.get(pk=course.pk)
    resolve_presence_rule(course, placement)

    with django_assert_max_num_queries(0):
        resolve_presence_rule(course, placement)


@pytest.mark.django_db
def test_resolving_a_part_rule_costs_the_same_however_many_parts_the_course_has(
    mock_site_context, django_assert_max_num_queries
) -> None:
    course, _, placement = _part_with_topic({"presence_timeout_seconds": 300})
    for order in range(1, 6):
        other = CoursePartFactory()
        course.items.create(child=other, order=order)
        other.items.create(child=TopicFactory(), order=0)
    course = Course.objects.get(pk=course.pk)

    # The course's placements and their parts; nothing per part.
    with django_assert_max_num_queries(2):
        rule = resolve_presence_rule(course, placement)

    assert rule is not None


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (1, "1 second"),
        (45, "45 seconds"),
        (60, "1 minute"),
        (120, "2 minutes"),
        (61, "1 minute 1 second"),
        (150, "2 minutes 30 seconds"),
    ],
)
def test_presence_duration_text(seconds: int, text: str) -> None:
    assert presence_duration_text(seconds) == text


NOW = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)


def _snapshot(**topic_fields: object):
    course, placement = _placement(**topic_fields)
    user = UserFactory()
    record = course_progress_record(course, user)
    rule = PresenceRule(300, 60, PresenceExit.DASHBOARD)
    return user, placement, (record, placement, rule)


@pytest.mark.django_db
def test_record_interaction_creates_a_row_on_the_context_site(
    mock_site_context,
) -> None:
    user, placement, snapshot = _snapshot()

    previous = record_interaction(user, NOW, snapshot)

    row = LastInteraction._base_manager.get(user=user)
    assert previous is None
    assert row.site_id == mock_site_context.pk
    assert (row.last_interaction_at, row.collection_item, row.timeout_seconds) == (
        NOW,
        placement,
        300,
    )
    assert (row.warning_seconds, row.exit) == (60, PresenceExit.DASHBOARD)


@pytest.mark.django_db
def test_record_interaction_updates_in_place_and_returns_the_previous_stamp(
    mock_site_context,
) -> None:
    user, _, snapshot = _snapshot()
    earlier = NOW - timedelta(minutes=2)
    before = LastInteractionFactory(user=user, last_interaction_at=earlier)

    previous = record_interaction(user, NOW, snapshot)

    assert previous == (None, earlier)
    assert LastInteraction._base_manager.filter(user=user).count() == 1
    before.refresh_from_db()
    assert before.last_interaction_at == NOW


@pytest.mark.django_db
def test_record_interaction_without_a_snapshot_clears_the_rule(
    mock_site_context,
) -> None:
    user, _, snapshot = _snapshot()
    record_interaction(user, NOW, snapshot)

    record_interaction(user, NOW + timedelta(minutes=1), None)

    row = LastInteraction._base_manager.get(user=user)
    assert (row.timeout_seconds, row.collection_item, row.exit) == (None, None, None)


@pytest.mark.django_db
def test_record_interaction_inside_the_skip_window_writes_nothing(
    mock_site_context,
) -> None:
    user, _, snapshot = _snapshot()
    record_interaction(user, NOW, snapshot)

    record_interaction(
        user, NOW + timedelta(seconds=4), snapshot, skip_within=timedelta(seconds=5)
    )

    assert LastInteraction._base_manager.get(user=user).last_interaction_at == NOW


@pytest.mark.django_db
def test_record_interaction_stamps_the_open_course_form_attempt_at_the_placement(
    mock_site_context,
) -> None:
    user, placement, snapshot = _snapshot()
    attempt = CourseFormAttemptFactory(
        course_progress=snapshot[0],
        collection_item=placement,
        form=FormFactory(strategy=FormStrategy.QUIZ),
    )
    updated_at = attempt.updated_at

    record_interaction(user, NOW, snapshot)

    attempt.refresh_from_db()
    assert (attempt.last_interaction_at, attempt.presence_timeout_seconds) == (
        NOW,
        300,
    )
    assert attempt.updated_at == updated_at


@pytest.mark.django_db
def test_record_interaction_leaves_a_completed_course_form_attempt_unstamped(
    mock_site_context,
) -> None:
    user, placement, snapshot = _snapshot()
    CourseFormAttemptFactory(
        course_progress=snapshot[0],
        collection_item=placement,
        form=FormFactory(strategy=FormStrategy.QUIZ),
        form_progress__completed_time=NOW,
    )

    record_interaction(user, NOW, snapshot)

    assert CourseFormAttempt.objects.get().last_interaction_at is None


@pytest.mark.django_db
def test_record_interaction_inside_the_skip_window_leaves_the_course_form_attempt_alone(
    mock_site_context,
) -> None:
    user, placement, snapshot = _snapshot()
    attempt = CourseFormAttemptFactory(
        course_progress=snapshot[0],
        collection_item=placement,
        form=FormFactory(strategy=FormStrategy.QUIZ),
    )
    record_interaction(user, NOW, snapshot)

    record_interaction(
        user, NOW + timedelta(seconds=4), snapshot, skip_within=timedelta(seconds=5)
    )

    attempt.refresh_from_db()
    assert attempt.last_interaction_at == NOW


@pytest.mark.django_db
def test_record_interaction_moves_no_progress_timestamp(mock_site_context) -> None:
    user, placement, (record, _, rule) = _snapshot()
    topic_progress = TopicProgressFactory(
        course_progress=record, collection_item=placement, topic=placement.child
    )
    record.refresh_from_db()
    updated_at, accessed = record.updated_at, topic_progress.last_accessed_time

    record_interaction(user, NOW, (record, placement, rule))

    record.refresh_from_db()
    topic_progress.refresh_from_db()
    assert record.updated_at == updated_at
    assert topic_progress.last_accessed_time == accessed


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"HTTP_HX_BOOSTED": "true", "HTTP_HX_REQUEST": "true"}, True),
        ({"HTTP_SEC_FETCH_MODE": "navigate", "HTTP_SEC_FETCH_DEST": "document"}, True),
        ({"HTTP_SEC_FETCH_MODE": "navigate"}, True),
        ({}, True),
        ({"HTTP_SEC_FETCH_MODE": "navigate", "HTTP_SEC_FETCH_DEST": "iframe"}, False),
        ({"HTTP_SEC_FETCH_MODE": "cors"}, False),
        ({"HTTP_HX_REQUEST": "true"}, False),
    ],
)
def test_is_navigation(headers: dict[str, str], expected: bool) -> None:
    request = RequestFactory().get("/", **headers)

    assert is_navigation(request) is expected


LAPSED_AT = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)


def _lapsed_record(**topic_fields: object) -> tuple[LastInteraction, object]:
    """A record on a 150 second topic whose last interaction was at LAPSED_AT."""
    course, placement = _placement(presence_timeout_seconds=150, **topic_fields)
    user = UserFactory()
    record = LastInteractionFactory(
        user=user,
        last_interaction_at=LAPSED_AT,
        course_progress=course_progress_record(course, user),
        collection_item=placement,
        timeout_seconds=150,
        warning_seconds=60,
        exit=PresenceExit.DASHBOARD,
    )
    loaded = last_interaction_for(user, with_placement=True)
    assert loaded is not None
    return loaded, record


def _exit_request(*, htmx: bool = False) -> HttpRequest:
    headers = {"HTTP_HX_REQUEST": "true"} if htmx else {}
    request = RequestFactory().post("/", **headers)
    request.session = {}
    request._messages = SessionStorage(request)
    return request


@pytest.mark.django_db
def test_an_auto_exit_is_written_from_the_records_snapshot(mock_site_context) -> None:
    record, _ = _lapsed_record()

    perform_auto_exit(_exit_request(), record, AutoExitTrigger.CLIENT_COUNTDOWN)

    auto_exit = AutoExit.objects.get()
    assert (
        auto_exit.course_progress_id,
        auto_exit.collection_item_id,
        auto_exit.last_interaction_at,
        auto_exit.exited_at,
        auto_exit.timeout_seconds,
        auto_exit.warning_seconds,
        auto_exit.exit,
        auto_exit.trigger,
    ) == (
        record.course_progress_id,
        record.collection_item_id,
        LAPSED_AT,
        LAPSED_AT + timedelta(seconds=150),
        150,
        60,
        PresenceExit.DASHBOARD,
        AutoExitTrigger.CLIENT_COUNTDOWN,
    )
    assert auto_exit.observed_at > auto_exit.exited_at


@pytest.mark.django_db
def test_an_auto_exit_clears_the_record(mock_site_context) -> None:
    record, _ = _lapsed_record()

    perform_auto_exit(_exit_request(), record, AutoExitTrigger.SERVER_CHECK)

    cleared = last_interaction_for(record.user)
    assert cleared is not None
    assert (
        cleared.course_progress_id,
        cleared.collection_item_id,
        cleared.timeout_seconds,
        cleared.warning_seconds,
        cleared.exit,
    ) == (None, None, None, None, None)


@pytest.mark.django_db
def test_an_auto_exit_queues_one_tagged_message_that_escapes_the_title(
    mock_site_context,
) -> None:
    record, _ = _lapsed_record(title="<b>Unit</b>")
    request = _exit_request()

    perform_auto_exit(request, record, AutoExitTrigger.SERVER_CHECK)

    queued = list(get_messages(request))
    assert len(queued) == 1
    assert PERSISTENT_TAG in queued[0].extra_tags
    assert "&lt;b&gt;Unit&lt;/b&gt;" in queued[0].message
    assert "<b>Unit</b>" not in queued[0].message


@pytest.mark.django_db
def test_an_auto_exit_another_request_already_recorded_writes_nothing(
    mock_site_context,
) -> None:
    record, _ = _lapsed_record()
    LastInteraction._base_manager.filter(pk=record.pk).update(
        last_interaction_at=LAPSED_AT + timedelta(minutes=10),
        course_progress=None,
        collection_item=None,
        timeout_seconds=None,
    )
    request = _exit_request()

    response = perform_auto_exit(request, record, AutoExitTrigger.SERVER_CHECK)

    assert not AutoExit.objects.exists()
    assert list(get_messages(request)) == []
    assert response["Location"] == reverse("learner_interface:dashboard")


@pytest.mark.django_db
def test_an_auto_exit_asked_for_json_answers_with_the_redirect_as_json(
    mock_site_context,
) -> None:
    record, _ = _lapsed_record()

    response = perform_auto_exit(
        _exit_request(), record, AutoExitTrigger.CLIENT_COUNTDOWN, as_json=True
    )

    assert response.status_code == 200
    assert json.loads(response.content) == {
        "redirect": reverse("learner_interface:dashboard")
    }


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("htmx", "status", "header"),
    [(False, 302, "Location"), (True, 204, "HX-Redirect")],
    ids=["plain", "htmx"],
)
def test_a_server_auto_exit_redirects_the_way_the_request_can_follow(
    mock_site_context, htmx: bool, status: int, header: str
) -> None:
    record, _ = _lapsed_record()

    response: HttpResponse = perform_auto_exit(
        _exit_request(htmx=htmx), record, AutoExitTrigger.SERVER_CHECK
    )

    assert response.status_code == status
    assert response[header] == reverse("learner_interface:dashboard")


def _logout_record() -> tuple[LastInteraction, HttpRequest]:
    record, _ = _lapsed_record()
    LastInteraction._base_manager.filter(pk=record.pk).update(exit=PresenceExit.LOGOUT)
    loaded = last_interaction_for(record.user, with_placement=True)
    assert loaded is not None
    request = RequestFactory().post("/")
    request.session = SessionStore()
    request.session.create()
    request.user = loaded.user
    request._messages = SessionStorage(request)
    return loaded, request


@pytest.mark.django_db
def test_a_logout_auto_exit_signs_the_user_out_and_targets_the_login_page(
    mock_site_context,
) -> None:
    record, request = _logout_record()
    assert record.course_progress is not None
    course_home = reverse(
        "learner_interface:course_home",
        kwargs={"course_slug": record.course_progress.course.slug},
    )

    response = perform_auto_exit(request, record, AutoExitTrigger.SERVER_CHECK)

    assert not request.user.is_authenticated
    assert response["Location"] == (
        f"{reverse('account_login')}?next={quote(course_home, safe='/')}"
    )
    queued = list(get_messages(request))
    assert [PERSISTENT_TAG in message.extra_tags for message in queued] == [True]


@pytest.mark.django_db
def test_the_loser_of_a_logout_auto_exit_race_stays_signed_in(
    mock_site_context,
) -> None:
    record, request = _logout_record()
    LastInteraction._base_manager.filter(pk=record.pk).update(
        last_interaction_at=LAPSED_AT + timedelta(minutes=10),
        course_progress=None,
        collection_item=None,
        timeout_seconds=None,
    )

    perform_auto_exit(request, record, AutoExitTrigger.SERVER_CHECK)

    assert request.user.is_authenticated
    assert not AutoExit.objects.exists()


def _form_placement(**form_fields: object):
    course = CourseFactory()
    form = FormFactory(strategy=FormStrategy.QUIZ, **form_fields)
    placement = course.items.create(child=form, order=0)
    return course, placement, form


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("disturbance", "outcome"),
    [
        (Disturbance.AUTO_FAIL, Disturbance.AUTO_FAIL),
        (Disturbance.AUTO_MARK, Disturbance.AUTO_MARK),
    ],
)
def test_disturbance_rule_for_gives_the_forms_outcome_and_the_presence_timeout(
    mock_site_context, disturbance, outcome
):
    course, placement, form = _form_placement(
        presence_timeout_seconds=150, disturbance=disturbance
    )

    rule = disturbance_rule_for(course, placement, form)

    assert rule == DisturbanceRule(outcome=outcome, timeout_seconds=150)


@pytest.mark.django_db
def test_disturbance_rule_for_reads_submit_on_exit_as_auto_mark_when_timed(
    mock_site_context,
):
    course, placement, form = _form_placement(
        presence_timeout_seconds=150, submit_on_exit=True
    )

    rule = disturbance_rule_for(course, placement, form)

    assert rule == DisturbanceRule(outcome=Disturbance.AUTO_MARK, timeout_seconds=150)


@pytest.mark.django_db
def test_disturbance_rule_for_is_none_for_submit_on_exit_without_a_timeout(
    mock_site_context,
):
    course, placement, form = _form_placement(submit_on_exit=True)

    assert disturbance_rule_for(course, placement, form) is None


@pytest.mark.django_db
def test_an_explicit_disturbance_beats_submit_on_exit(mock_site_context):
    course, placement, form = _form_placement(
        presence_timeout_seconds=150,
        submit_on_exit=True,
        disturbance=Disturbance.AUTO_FAIL,
    )

    rule = disturbance_rule_for(course, placement, form)

    assert rule == DisturbanceRule(outcome=Disturbance.AUTO_FAIL, timeout_seconds=150)


@pytest.mark.django_db
def test_disturbance_rule_for_is_none_for_a_survey_with_submit_on_exit(
    mock_site_context,
):
    course = CourseFactory()
    form = FormFactory(
        strategy=FormStrategy.UNSCORED,
        presence_timeout_seconds=150,
        submit_on_exit=True,
    )
    placement = course.items.create(child=form, order=0)

    assert disturbance_rule_for(course, placement, form) is None


def _hold_while_exiting(
    hold: Callable[[], None], record: LastInteraction
) -> tuple[list[str], HttpResponse]:
    """Run `hold` on its own connection inside a transaction, and run an auto exit
    from `record` on this one once `hold` has taken its lock. Returns the order
    in which the holder committed and the exit finished, and the exit's response."""
    order: list[str] = []
    locked = threading.Event()

    def _holder() -> None:
        try:
            with transaction.atomic():
                hold()
                locked.set()
                # Long enough for the exit to reach the held row and block.
                threading.Event().wait(0.5)
                order.append("holder committed")
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(_holder)
        assert locked.wait(timeout=10)
        response = perform_auto_exit(
            _exit_request(), record, AutoExitTrigger.SERVER_CHECK
        )
        order.append("exit finished")
        future.result()
    return order, response


@pytest.mark.django_db(transaction=True)
def test_an_auto_exit_waits_for_a_connection_holding_the_course_progress_row(
    mock_site_context,
) -> None:
    record, _ = _lapsed_record()
    assert record.course_progress is not None
    progress_pk = record.course_progress.pk

    def hold() -> None:
        CourseProgress._base_manager.select_for_update().get(pk=progress_pk)

    order, _response = _hold_while_exiting(hold, record)

    assert (order, AutoExit.objects.count()) == (
        ["holder committed", "exit finished"],
        1,
    )


@pytest.mark.django_db(transaction=True)
def test_an_auto_exit_beside_a_connection_stamping_the_last_interaction_does_not_deadlock(
    mock_site_context,
) -> None:
    record, _ = _lapsed_record()

    def hold() -> None:
        LastInteraction._base_manager.filter(pk=record.pk).update(
            last_interaction_at=LAPSED_AT + timedelta(minutes=10)
        )

    order, _response = _hold_while_exiting(hold, record)

    assert (order, AutoExit.objects.count()) == (
        ["holder committed", "exit finished"],
        0,
    )


T0 = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)


def _recording_snapshot(rule: PresenceRule | None = None):
    """A learner on a topic placement of a course whose topic sets a minimum."""
    course = CourseFactory()
    placement = course.items.create(
        child=TopicFactory(minimum_learning_minutes=10), order=0
    )
    user = UserFactory()
    record = course_progress_record(course, user)
    row = TopicProgressFactory(
        course_progress=record,
        collection_item=placement,
        topic=placement.child,
        learning_seconds=None,
    )
    return user, record, placement, row, (record, placement, rule)


def _two_stamps(snapshot, user, gap: timedelta, **second_kwargs) -> None:
    record_interaction(user, T0, snapshot, credit=True)
    record_interaction(user, T0 + gap, snapshot, **second_kwargs)


@pytest.mark.django_db
def test_two_stamps_on_one_placement_credit_the_gap(mock_site_context) -> None:
    user, _, _, row, snapshot = _recording_snapshot()

    _two_stamps(snapshot, user, timedelta(seconds=40), credit=True)

    row.refresh_from_db()
    assert row.learning_seconds == 40


@pytest.mark.django_db
def test_a_gap_beyond_the_cap_credits_the_cap_when_no_rule_applies(
    mock_site_context,
) -> None:
    user, _, _, row, snapshot = _recording_snapshot()

    _two_stamps(snapshot, user, timedelta(seconds=400), credit=True)

    row.refresh_from_db()
    assert row.learning_seconds == 150


@pytest.mark.django_db
def test_a_gap_beyond_the_rules_timeout_credits_the_timeout(mock_site_context) -> None:
    rule = PresenceRule(60, 30, PresenceExit.DASHBOARD)
    user, _, _, row, snapshot = _recording_snapshot(rule)

    _two_stamps(snapshot, user, timedelta(seconds=400), credit=True)

    row.refresh_from_db()
    assert row.learning_seconds == 60


@pytest.mark.django_db
def test_a_credit_is_rounded_to_the_nearest_second(mock_site_context) -> None:
    user, _, _, row, snapshot = _recording_snapshot()

    _two_stamps(snapshot, user, timedelta(seconds=5, milliseconds=600), credit=True)

    row.refresh_from_db()
    assert row.learning_seconds == 6


@pytest.mark.django_db
def test_a_null_counter_becomes_the_credit(mock_site_context) -> None:
    user, _, _, row, snapshot = _recording_snapshot()
    assert row.learning_seconds is None

    _two_stamps(snapshot, user, timedelta(seconds=12), credit=True)

    row.refresh_from_db()
    assert row.learning_seconds == 12


@pytest.mark.django_db
def test_a_stamp_on_a_different_placement_credits_nothing(mock_site_context) -> None:
    user, record, _, row, snapshot = _recording_snapshot()
    other = record.course.items.create(child=TopicFactory(), order=1)
    record_interaction(user, T0, (record, other, None), credit=True)

    record_interaction(user, T0 + timedelta(seconds=30), snapshot, credit=True)

    row.refresh_from_db()
    assert row.learning_seconds is None


@pytest.mark.django_db
def test_a_stamp_for_a_different_course_progress_credits_nothing(
    mock_site_context,
) -> None:
    user, record, placement, row, snapshot = _recording_snapshot()
    elsewhere = course_progress_record(record.course, UserFactory())
    record_interaction(user, T0, (elsewhere, placement, None), credit=True)

    record_interaction(user, T0 + timedelta(seconds=30), snapshot, credit=True)

    row.refresh_from_db()
    assert row.learning_seconds is None


@pytest.mark.django_db
def test_a_write_without_credit_credits_nothing(mock_site_context) -> None:
    user, _, _, row, snapshot = _recording_snapshot()

    _two_stamps(snapshot, user, timedelta(seconds=30), credit=False)

    row.refresh_from_db()
    assert row.learning_seconds is None


@pytest.mark.django_db
def test_a_skipped_write_credits_nothing(mock_site_context) -> None:
    user, _, _, row, snapshot = _recording_snapshot()

    _two_stamps(
        snapshot,
        user,
        timedelta(seconds=4),
        skip_within=PING_WRITE_GAP,
        credit=True,
    )

    row.refresh_from_db()
    assert row.learning_seconds is None


@pytest.mark.django_db
def test_the_write_after_a_skipped_one_credits_the_whole_gap(
    mock_site_context,
) -> None:
    user, _, _, row, snapshot = _recording_snapshot()
    record_interaction(user, T0, snapshot, credit=True)
    record_interaction(
        user,
        T0 + timedelta(seconds=4),
        snapshot,
        skip_within=PING_WRITE_GAP,
        credit=True,
    )

    record_interaction(user, T0 + timedelta(seconds=9), snapshot, credit=True)

    row.refresh_from_db()
    assert row.learning_seconds == 9


@pytest.mark.django_db
def test_a_write_whose_previous_stamp_has_already_moved_credits_nothing(
    mock_site_context,
) -> None:
    user, _, _, row, snapshot = _recording_snapshot()
    record_interaction(user, T0, snapshot, credit=True)
    stale = last_interaction_for(user)
    # A racing ping lands first and credits its gap.
    record_interaction(user, T0 + timedelta(seconds=30), snapshot, credit=True)

    with patch(
        "freedom_ls.learner_interface.presence.last_interaction_for",
        return_value=stale,
    ):
        record_interaction(user, T0 + timedelta(seconds=40), snapshot, credit=True)

    row.refresh_from_db()
    assert row.learning_seconds == 30


@pytest.mark.django_db
def test_crediting_leaves_the_progress_timestamps_still(mock_site_context) -> None:
    user, record, _, row, snapshot = _recording_snapshot()
    before = (row.last_accessed_time, record.updated_at)

    _two_stamps(snapshot, user, timedelta(seconds=30), credit=True)

    row.refresh_from_db()
    record.refresh_from_db()
    assert (row.last_accessed_time, record.updated_at) == before


@pytest.mark.django_db
def test_records_learning_time_true_for_a_topic_of_a_recording_course(
    mock_site_context,
) -> None:
    _, record, placement, _, _ = _recording_snapshot()

    assert records_learning_time(record.course, placement, record, paused=False)


@pytest.mark.django_db
def test_records_learning_time_false_for_a_form_placement(mock_site_context) -> None:
    _, record, _, _, _ = _recording_snapshot()
    form_placement = record.course.items.create(child=FormFactory(), order=1)

    assert not records_learning_time(
        record.course, form_placement, record, paused=False
    )


@pytest.mark.django_db
@pytest.mark.parametrize("state", [{"paused": True}, {"paused": False, "closed": True}])
def test_records_learning_time_false_when_paused_or_closed(
    mock_site_context, state
) -> None:
    _, record, placement, _, _ = _recording_snapshot()

    assert not records_learning_time(record.course, placement, record, **state)


@pytest.mark.django_db
def test_records_learning_time_false_without_a_record(mock_site_context) -> None:
    _, record, placement, _, _ = _recording_snapshot()

    assert not records_learning_time(record.course, placement, None, paused=False)


@pytest.mark.django_db
def test_records_learning_time_false_in_a_non_recording_course(
    mock_site_context,
) -> None:
    course, placement = _placement()
    record = course_progress_record(course, UserFactory())

    assert not records_learning_time(course, placement, record, paused=False)
