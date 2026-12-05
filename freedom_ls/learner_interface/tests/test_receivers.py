"""Signing out stops the presence clock and ends the quiz sittings a rule covers."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
import time_machine

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.form_engine.enums import (
    CompletionReason,
    Disturbance,
    DisturbanceKind,
    FormStrategy,
)
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import FormProgress
from freedom_ls.learner_interface.presence import last_interaction_for
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    LastInteractionFactory,
)
from freedom_ls.learner_progress.models import AutoExit, CourseFormAttempt
from freedom_ls.learner_progress.tests.helpers import course_progress_record

NOW = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)


@pytest.mark.django_db
def test_signing_back_in_after_signing_out_on_an_enforced_page_is_no_exit(
    mock_site_context,
) -> None:
    course = CourseFactory()
    placement = course.items.create(
        child=TopicFactory(presence_timeout_seconds=150), order=0
    )
    user = UserFactory()
    LastInteractionFactory(
        user=user,
        last_interaction_at=NOW,
        course_progress=course_progress_record(course, user),
        collection_item=placement,
        timeout_seconds=150,
        warning_seconds=60,
        exit=PresenceExit.LOGOUT,
    )
    client = Client()
    client.force_login(user)
    with time_machine.travel(NOW + timedelta(seconds=10), tick=False):
        client.post(reverse("account_logout"))

    with time_machine.travel(NOW + timedelta(days=1), tick=False):
        client.force_login(user)
        response = client.get(reverse("learner_interface:dashboard"))

    record = last_interaction_for(user)
    assert response.status_code == 200
    assert not AutoExit.objects.exists()
    assert record is not None
    assert record.timeout_seconds is None


def _open_sitting(user, *, ruled: bool = True) -> FormProgress:
    """An open quiz sitting of `user` in a new course; ruled sittings fail on a
    disturbance, the others have no presence timeout."""
    course = CourseFactory()
    form = FormFactory(
        strategy=FormStrategy.QUIZ,
        presence_timeout_seconds=150 if ruled else None,
        disturbance=Disturbance.AUTO_FAIL,
    )
    attempt = CourseFormAttemptFactory(
        form=form, course_progress=course_progress_record(course, user)
    )
    sitting: FormProgress = attempt.form_progress
    return sitting


def _sign_out(user) -> None:
    client = Client()
    client.force_login(user)
    with time_machine.travel(NOW, tick=False):
        client.post(reverse("account_logout"))


@pytest.mark.django_db
def test_signing_out_completes_every_open_ruled_sitting_and_leaves_an_unruled_one(
    mock_site_context,
) -> None:
    user = UserFactory()
    first, second = _open_sitting(user), _open_sitting(user)
    unruled = _open_sitting(user, ruled=False)

    _sign_out(user)

    for sitting in (first, second, unruled):
        sitting.refresh_from_db()
    assert [
        (s.completion_reason, s.disturbance_kind, s.disturbed_at, s.completed_time)
        for s in (first, second)
    ] == [(CompletionReason.DISTURBED_FAIL, DisturbanceKind.LOGOUT, NOW, NOW)] * 2
    assert unruled.completed_time is None


@pytest.mark.django_db
def test_a_failing_sitting_is_reported_and_does_not_stop_the_others_or_the_logout(
    mock_site_context,
) -> None:
    user = UserFactory()
    failing, healthy = _open_sitting(user), _open_sitting(user)
    real = FormProgress.complete_disturbed

    def fail_for_one(self, *args, **kwargs):
        if self.pk == failing.pk:
            raise ValueError("malformed quiz")
        return real(self, *args, **kwargs)

    client = Client()
    client.force_login(user)
    with (
        patch.object(FormProgress, "complete_disturbed", fail_for_one),
        patch("freedom_ls.learner_interface.disturbance.sentry_sdk") as sentry,
        time_machine.travel(NOW, tick=False),
    ):
        response = client.post(reverse("account_logout"))

    healthy.refresh_from_db()
    assert (
        response.status_code,
        healthy.completion_reason,
        sentry.capture_exception.call_count,
    ) == (302, CompletionReason.DISTURBED_FAIL, 1)


@pytest.mark.django_db
def test_signing_out_leaves_a_sitting_open_that_a_pause_interrupted(
    mock_site_context,
) -> None:
    user = UserFactory()
    sitting = _open_sitting(user)
    record = sitting.course_attempt.course_progress
    FormProgress.objects.filter(pk=sitting.pk).update(
        start_time=NOW - timedelta(hours=2)
    )
    CoursePauseFactory(course_progress=record, started_at=NOW - timedelta(hours=1))

    _sign_out(user)

    sitting.refresh_from_db()
    assert sitting.completed_time is None


@pytest.mark.django_db
def test_signing_out_ends_a_sitting_touched_after_a_pause_began(
    mock_site_context,
) -> None:
    user = UserFactory()
    sitting = _open_sitting(user)
    record = sitting.course_attempt.course_progress
    CoursePauseFactory(course_progress=record, started_at=NOW - timedelta(hours=2))
    CourseFormAttempt.objects.filter(form_progress=sitting).update(
        last_interaction_at=NOW - timedelta(hours=1)
    )

    _sign_out(user)

    sitting.refresh_from_db()
    assert sitting.completion_reason == CompletionReason.DISTURBED_FAIL


@pytest.mark.django_db
def test_signing_out_records_a_sitting_already_left_as_away_when_it_was_left(
    mock_site_context,
) -> None:
    """The sweep had not yet caught the learner leaving: the sitting ended when
    they left, not when they later signed out."""
    user = UserFactory()
    sitting = _open_sitting(user)
    left_at = NOW - timedelta(minutes=10)
    CourseFormAttempt._base_manager.filter(form_progress=sitting).update(
        last_interaction_at=left_at, presence_timeout_seconds=150
    )

    _sign_out(user)

    sitting.refresh_from_db()
    assert (sitting.disturbance_kind, sitting.disturbed_at) == (
        DisturbanceKind.AWAY,
        left_at + timedelta(seconds=150),
    )


@pytest.mark.django_db
def test_signing_out_clears_a_record_that_holds_a_placement_and_no_timeout(
    mock_site_context,
) -> None:
    course = CourseFactory()
    placement = course.items.create(
        child=TopicFactory(minimum_learning_minutes=10), order=0
    )
    user = UserFactory()
    LastInteractionFactory(
        user=user,
        last_interaction_at=NOW,
        course_progress=course_progress_record(course, user),
        collection_item=placement,
        timeout_seconds=None,
        warning_seconds=None,
        exit=None,
    )
    client = Client()
    client.force_login(user)

    with time_machine.travel(NOW + timedelta(seconds=10), tick=False):
        client.post(reverse("account_logout"))

    record = last_interaction_for(user)
    assert record is not None
    assert record.collection_item_id is None
