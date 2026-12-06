"""The housekeeping sweep that ends quiz sittings nobody came back to."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
import time_machine

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.form_engine.enums import (
    CompletionReason,
    Disturbance,
    DisturbanceKind,
    FormStrategy,
)
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import Form, FormProgress
from freedom_ls.learner_interface.disturbance import (
    DisturbedSittingSweep,
    _possibly_away,
    complete_disturbed_sittings,
)
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
)
from freedom_ls.learner_progress.models import AutoExit, CourseFormAttempt
from freedom_ls.tests.factories import SiteFactory

NOW = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)
TIMEOUT = 150
LAPSED = NOW - timedelta(seconds=TIMEOUT + 60)


def _away_sitting(
    *,
    site=None,
    ruled: bool = True,
    presence_timeout_seconds: int | None = TIMEOUT,
    last_interaction_at: datetime = LAPSED,
) -> CourseFormAttempt:
    """An open quiz sitting whose learner last interacted at `last_interaction_at`.
    A ruled quiz fails the sitting on a disturbance; the others have no presence
    timeout."""
    extra = {"site": site} if site is not None else {}
    form = FormFactory(
        strategy=FormStrategy.QUIZ,
        presence_timeout_seconds=TIMEOUT if ruled else None,
        disturbance=Disturbance.AUTO_FAIL,
        **extra,
    )
    course = CourseFactory(**extra)
    attempt: CourseFormAttempt = CourseFormAttemptFactory(
        form=form,
        course_progress=CourseProgressFactory(course=course, **extra),
        last_interaction_at=last_interaction_at,
        presence_timeout_seconds=presence_timeout_seconds,
        **extra,
    )
    return attempt


@pytest.mark.django_db
@time_machine.travel(NOW, tick=False)
def test_the_sweep_completes_away_sittings_on_every_site(mock_site_context) -> None:
    here = _away_sitting()
    elsewhere = _away_sitting(site=SiteFactory())

    result = complete_disturbed_sittings()

    sittings = FormProgress._base_manager.filter(
        pk__in=[here.form_progress_id, elsewhere.form_progress_id]
    )
    assert result == DisturbedSittingSweep(completed=2, failed=0)
    assert [
        (s.completion_reason, s.disturbance_kind, s.disturbed_at) for s in sittings
    ] == [
        (
            CompletionReason.DISTURBED_FAIL,
            DisturbanceKind.AWAY,
            LAPSED + timedelta(seconds=TIMEOUT),
        )
    ] * 2


@pytest.mark.django_db
@time_machine.travel(NOW, tick=False)
def test_the_sweep_writes_no_auto_exit(mock_site_context) -> None:
    _away_sitting()

    complete_disturbed_sittings()

    assert not AutoExit.objects.exists()


@pytest.mark.django_db
@time_machine.travel(NOW, tick=False)
@pytest.mark.parametrize(
    "kwargs",
    [
        pytest.param(
            {"last_interaction_at": NOW - timedelta(seconds=TIMEOUT + 5)},
            id="inside-the-tolerance",
        ),
        pytest.param({"ruled": False}, id="unruled"),
        pytest.param({"presence_timeout_seconds": None}, id="no-presence-timeout"),
    ],
)
def test_the_sweep_leaves_a_sitting_that_is_not_away(mock_site_context, kwargs) -> None:
    attempt = _away_sitting(**kwargs)

    result = complete_disturbed_sittings()

    attempt.form_progress.refresh_from_db()
    assert (result.completed, attempt.form_progress.completed_time) == (0, None)


@pytest.mark.django_db
@time_machine.travel(NOW, tick=False)
def test_the_sweep_leaves_a_sitting_a_pause_interrupted(mock_site_context) -> None:
    attempt = _away_sitting()
    CoursePauseFactory(
        course_progress=attempt.course_progress,
        started_at=LAPSED + timedelta(seconds=30),
    )

    result = complete_disturbed_sittings()

    attempt.form_progress.refresh_from_db()
    assert (result.completed, attempt.form_progress.completed_time) == (0, None)


@pytest.mark.django_db
@time_machine.travel(NOW, tick=False)
def test_a_failing_sitting_is_reported_counted_and_does_not_stop_the_next(
    mock_site_context,
) -> None:
    failing, healthy = _away_sitting(), _away_sitting()
    real = FormProgress.complete_disturbed

    def fail_for_one(self, *args, **kwargs):
        if self.pk == failing.form_progress_id:
            raise ValueError("malformed quiz")
        return real(self, *args, **kwargs)

    with (
        patch.object(FormProgress, "complete_disturbed", fail_for_one),
        patch("freedom_ls.learner_interface.disturbance.sentry_sdk") as sentry,
    ):
        result = complete_disturbed_sittings()

    healthy.form_progress.refresh_from_db()
    assert (
        result,
        healthy.form_progress.completion_reason,
        sentry.capture_exception.call_count,
    ) == (
        DisturbedSittingSweep(completed=1, failed=1),
        CompletionReason.DISTURBED_FAIL,
        1,
    )


@pytest.mark.django_db
@time_machine.travel(NOW, tick=False)
@pytest.mark.parametrize(
    ("form_fields", "read"),
    [
        pytest.param({"disturbance": Disturbance.AUTO_FAIL}, True, id="ruled"),
        pytest.param(
            {"disturbance": Disturbance.NONE, "submit_on_exit": True},
            True,
            id="alias",
        ),
        pytest.param(
            {"disturbance": Disturbance.NONE, "submit_on_exit": False},
            False,
            id="save-on-exit",
        ),
    ],
)
def test_the_sweep_reads_only_quizzes_a_disturbance_can_end(
    mock_site_context, form_fields: dict[str, object], read: bool
) -> None:
    attempt = _away_sitting()
    Form._base_manager.filter(pk=attempt.form_progress.form_id).update(**form_fields)

    assert _possibly_away(NOW).filter(pk=attempt.pk).exists() is read
