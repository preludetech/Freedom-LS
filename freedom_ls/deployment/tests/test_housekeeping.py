"""Tests for the housekeeping sweeps and the fls_run_housekeeping command.

Every test in this file overrides HOUSEKEEPING_HEARTBEAT_PATH to a path under
tmp_path. The setting's real default is the literal /tmp/housekeeping-heartbeat,
so a test that left it alone would write a file on the developer's machine that
nothing cleans up.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path
from typing import cast

import pytest
import pytest_django.fixtures
import time_machine
from django_tasks import TaskResultStatus
from django_tasks_db.models import DBTaskResult, get_date_max
from panel_framework.housekeeping import (
    ORPHANED_MESSAGE,
    UNPICKED_MESSAGE,
    delete_finished_records,
    mark_orphaned_runs_failed,
    mark_unpicked_runs_failed,
)
from panel_framework.models import BulkActionRun, RunStatus
from pytest_mock import MockerFixture

from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError
from django.db.models import Model
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import ContentRepoSaveFactory
from freedom_ls.content_engine.models import ContentRepoSave
from freedom_ls.deadlines.sweeps import DeadlineReminderSweep
from freedom_ls.deployment.housekeeping import (
    ORPHANED_OPERATOR_MESSAGE,
    UNPICKED_OPERATOR_MESSAGE,
    HousekeepingOutcome,
    OrphanReapResult,
    SweepMessage,
    delete_stale_previews,
    find_late_unpicked_tasks,
    find_orphaned_running_reports,
    find_orphaned_running_tasks,
    mark_orphaned_running_reports_failed,
    mark_orphaned_running_tasks_failed,
    run_housekeeping_sweeps,
)
from freedom_ls.deployment.management.commands import fls_run_housekeeping
from freedom_ls.form_engine.sweeps import ExpiredSittingSweep
from freedom_ls.learner_interface.disturbance import DisturbedSittingSweep
from freedom_ls.learner_management.models import (
    ImportStatus,
    LearnerImport,
    LearnerImportRow,
)
from freedom_ls.mail.factories import OutboundEmailFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.reports.factories import GeneratedReportFactory
from freedom_ls.reports.models import GeneratedReport
from freedom_ls.tests.factories import SiteFactory


@pytest.fixture(autouse=True)
def _heartbeat_path_under_tmp(
    settings: pytest_django.fixtures.SettingsWrapper, tmp_path: Path
) -> None:
    settings.HOUSEKEEPING_HEARTBEAT_PATH = str(tmp_path / "heartbeat")


def _create_task_result(
    *,
    status: str = TaskResultStatus.READY,
    run_after: object,
    started_at: datetime | None = None,
    worker_ids: list[str] | None = None,
    task_path: str = "freedom_ls.deployment.tests.test_housekeeping.dummy_task",
) -> DBTaskResult:
    # started_at is a plain nullable column, unlike auto_now_add enqueued_at, so a
    # claimed row can be aged by passing a past value rather than travelling in time.
    return DBTaskResult.objects.create(
        status=status,
        args_kwargs={"args": [], "kwargs": {}},
        task_path=task_path,
        backend_name="default",
        run_after=run_after,
        started_at=started_at,
        worker_ids=worker_ids or [],
    )


def _create_orphan(
    *,
    claimed_hours_ago: float = 2,
    worker_ids: list[str] | None = None,
    task_path: str = "freedom_ls.deployment.tests.test_housekeeping.dummy_task",
) -> DBTaskResult:
    return _create_task_result(
        status=TaskResultStatus.RUNNING,
        run_after=get_date_max(),
        started_at=timezone.now() - timedelta(hours=claimed_hours_ago),
        worker_ids=worker_ids,
        task_path=task_path,
    )


def _create_orphaned_report(
    *,
    started_hours_ago: float = 2,
    **kwargs: object,
) -> GeneratedReport:
    """A cohort report left in RUNNING, as a killed worker would leave it."""
    # cast because factory_boy's generated __call__ is untyped, so mypy reads the
    # call as instantiating the factory class rather than the model.
    return cast(
        GeneratedReport,
        GeneratedReportFactory(
            status=GeneratedReport.STATUS_RUNNING,
            started_at=timezone.now() - timedelta(hours=started_hours_ago),
            **kwargs,
        ),
    )


def _texts(messages: list[SweepMessage], sweep: str) -> list[str]:
    return [message.text for message in messages if message.sweep == sweep]


@pytest.mark.django_db
class TestFindLateUnpickedTasks:
    def test_ready_task_with_no_schedule_enqueued_long_ago_is_late(self) -> None:
        with time_machine.travel(timezone.now() - timedelta(hours=2), tick=False):
            task = _create_task_result(run_after=get_date_max())

        assert task in find_late_unpicked_tasks(max_age_seconds=3600)

    def test_ready_task_scheduled_in_the_future_is_not_late(self) -> None:
        task = _create_task_result(run_after=timezone.now() + timedelta(hours=1))

        assert task not in find_late_unpicked_tasks(max_age_seconds=3600)

    def test_ready_task_scheduled_long_ago_is_late(self) -> None:
        task = _create_task_result(run_after=timezone.now() - timedelta(hours=2))

        assert task in find_late_unpicked_tasks(max_age_seconds=3600)

    def test_successful_task_of_any_age_is_not_late(self) -> None:
        with time_machine.travel(timezone.now() - timedelta(hours=2), tick=False):
            task = _create_task_result(
                status=TaskResultStatus.SUCCESSFUL, run_after=get_date_max()
            )

        assert task not in find_late_unpicked_tasks(max_age_seconds=3600)


@pytest.mark.django_db
class TestFindOrphanedRunningTasks:
    def test_running_task_claimed_long_ago_is_orphaned(self) -> None:
        task = _create_orphan(claimed_hours_ago=2)

        assert task in find_orphaned_running_tasks(max_age_seconds=3600)

    def test_running_task_claimed_recently_is_not_orphaned(self) -> None:
        task = _create_orphan(claimed_hours_ago=0.1)

        assert task not in find_orphaned_running_tasks(max_age_seconds=3600)

    def test_ready_task_of_any_age_is_not_orphaned(self) -> None:
        """The late check owns READY; this one owns RUNNING. They must not overlap."""
        with time_machine.travel(timezone.now() - timedelta(hours=2), tick=False):
            task = _create_task_result(run_after=get_date_max())

        assert task not in find_orphaned_running_tasks(max_age_seconds=3600)

    def test_failed_task_claimed_long_ago_is_not_orphaned(self) -> None:
        """Nothing re-reaps a row an earlier run already closed."""
        task = _create_task_result(
            status=TaskResultStatus.FAILED,
            run_after=get_date_max(),
            started_at=timezone.now() - timedelta(hours=5),
        )

        assert task not in find_orphaned_running_tasks(max_age_seconds=3600)

    def test_running_task_never_claimed_is_not_orphaned(self) -> None:
        """A NULL started_at never satisfies the comparison, which is correct."""
        task = _create_task_result(
            status=TaskResultStatus.RUNNING, run_after=get_date_max()
        )

        assert task not in find_orphaned_running_tasks(max_age_seconds=3600)


@pytest.mark.django_db
class TestMarkOrphanedRunningTasksFailed:
    def test_orphaned_task_is_marked_failed_and_not_requeued(
        self, mocker: MockerFixture
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        task = _create_orphan()

        mark_orphaned_running_tasks_failed(max_age_seconds=3600)

        task.refresh_from_db()
        assert task.status == TaskResultStatus.FAILED
        assert task.status != TaskResultStatus.READY
        assert task.finished_at is not None

    def test_orphaned_task_records_the_housekeeping_exception_path(
        self, mocker: MockerFixture
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        task = _create_orphan()

        mark_orphaned_running_tasks_failed(max_age_seconds=3600)

        task.refresh_from_db()
        assert (
            task.exception_class_path
            == "freedom_ls.deployment.housekeeping.OrphanedTaskError"
        )

    def test_orphaned_task_traceback_names_the_worker_that_held_it(
        self, mocker: MockerFixture
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        task = _create_orphan(worker_ids=["worker-abc"])

        mark_orphaned_running_tasks_failed(max_age_seconds=3600)

        task.refresh_from_db()
        assert "worker-abc" in task.traceback

    def test_recently_claimed_task_is_left_running(self, mocker: MockerFixture) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        task = _create_orphan(claimed_hours_ago=0.1)

        mark_orphaned_running_tasks_failed(max_age_seconds=3600)

        task.refresh_from_db()
        assert task.status == TaskResultStatus.RUNNING
        assert task.finished_at is None

    def test_every_row_marked_is_counted(self, mocker: MockerFixture) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        _create_orphan()
        _create_orphan()

        result = mark_orphaned_running_tasks_failed(max_age_seconds=3600)

        assert result == OrphanReapResult(marked_failed=2, left_running=0)

    def test_a_row_the_database_refuses_does_not_stop_the_rest(
        self, mocker: MockerFixture
    ) -> None:
        # Patched rather than provoked: a real DatabaseError poisons the test's
        # wrapping transaction and every later query raises.
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        set_failed = mocker.patch.object(
            DBTaskResult, "set_failed", side_effect=[DatabaseError("nope"), None]
        )
        _create_orphan()
        _create_orphan()

        result = mark_orphaned_running_tasks_failed(max_age_seconds=3600)

        assert result == OrphanReapResult(marked_failed=1, left_running=1)
        assert set_failed.call_count == 2

    def test_each_orphaned_task_is_reported_to_sentry_separately(
        self, mocker: MockerFixture
    ) -> None:
        mock_sentry = mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        _create_orphan(task_path="freedom_ls.tests.first_task")
        _create_orphan(task_path="freedom_ls.tests.second_task")

        mark_orphaned_running_tasks_failed(max_age_seconds=3600)

        reported = [call.args[0] for call in mock_sentry.capture_message.call_args_list]
        assert len(reported) == 2
        assert any("freedom_ls.tests.first_task" in message for message in reported)
        assert any("freedom_ls.tests.second_task" in message for message in reported)


@pytest.mark.django_db
class TestTaskResultPrune:
    def test_prune_is_skipped_without_a_database_task_backend(
        self, mocker: MockerFixture
    ) -> None:
        mock_call_command = mocker.patch(
            "freedom_ls.deployment.housekeeping.call_command"
        )

        outcome = run_housekeeping_sweeps()

        ran_commands = [call.args[0] for call in mock_call_command.call_args_list]
        assert "prune_db_task_results" not in ran_commands
        assert outcome.sweep_failures == []
        assert _texts(outcome.notes, "prune_db_task_results")

    def test_prune_runs_with_a_database_task_backend(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mock_call_command = mocker.patch(
            "freedom_ls.deployment.housekeeping.call_command"
        )

        outcome = run_housekeeping_sweeps()

        ran_commands = [call.args[0] for call in mock_call_command.call_args_list]
        assert "prune_db_task_results" in ran_commands
        assert not _texts(outcome.notes, "prune_db_task_results")


@pytest.mark.django_db
@pytest.mark.usefixtures("database_task_backend")
class TestRunHousekeepingSweepsIndependence:
    def test_prune_failure_still_runs_session_sweep(self, mocker) -> None:
        def fake_call_command(command_name: str, **kwargs: object) -> None:
            if command_name == "prune_db_task_results":
                raise CommandError("prune is broken")

        mock_call_command = mocker.patch(
            "freedom_ls.deployment.housekeeping.call_command",
            side_effect=fake_call_command,
        )
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")

        run_housekeeping_sweeps()

        ran_commands = [call.args[0] for call in mock_call_command.call_args_list]
        assert "clearsessions" in ran_commands

    def test_clearsessions_failure_still_runs_prune(self, mocker) -> None:
        def fake_call_command(command_name: str, **kwargs: object) -> None:
            if command_name == "clearsessions":
                raise CommandError("clearsessions is broken")

        mock_call_command = mocker.patch(
            "freedom_ls.deployment.housekeeping.call_command",
            side_effect=fake_call_command,
        )
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")

        run_housekeeping_sweeps()

        ran_commands = [call.args[0] for call in mock_call_command.call_args_list]
        assert "prune_db_task_results" in ran_commands

    def test_unanticipated_exception_from_a_sweep_propagates(self, mocker) -> None:
        def fake_call_command(command_name: str, **kwargs: object) -> None:
            if command_name == "prune_db_task_results":
                raise ValueError("not a sweep failure")

        mocker.patch(
            "freedom_ls.deployment.housekeeping.call_command",
            side_effect=fake_call_command,
        )

        with pytest.raises(ValueError, match="not a sweep failure"):
            run_housekeeping_sweeps()

    def test_both_sweep_failures_each_reach_sentry(self, mocker) -> None:
        mocker.patch(
            "freedom_ls.deployment.housekeeping.call_command",
            side_effect=CommandError("boom"),
        )
        mock_sentry = mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")

        run_housekeeping_sweeps()

        assert mock_sentry.capture_exception.call_count == 2


@pytest.mark.django_db
class TestLateTaskReporting:
    def test_late_unpicked_task_reported_to_sentry_and_returned_as_a_finding(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        with time_machine.travel(timezone.now() - timedelta(hours=2), tick=False):
            _create_task_result(run_after=get_date_max())
        mock_sentry = mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")

        outcome = run_housekeeping_sweeps()

        mock_sentry.capture_message.assert_called_once()
        assert [f.sweep for f in outcome.findings] == ["late_unpicked_task_check"]
        assert "1" in outcome.findings[0].text.split()
        # A stopped worker is not a fault in housekeeping, so it withholds nothing.
        assert outcome.sweep_failures == []


@pytest.mark.django_db
class TestOrphanedTaskReporting:
    def test_orphaned_task_is_reported_but_fails_nothing(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mock_sentry = mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        _create_orphan()

        outcome = run_housekeeping_sweeps()

        mock_sentry.capture_message.assert_called_once()
        assert outcome.sweep_failures == []
        assert outcome.findings == []
        assert [n.sweep for n in outcome.notes] == ["orphaned_task_sweep"]
        assert "1" in outcome.notes[0].text.split()

    def test_reap_failure_is_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mock_sentry = mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.mark_orphaned_running_tasks_failed",
            side_effect=DatabaseError("db is gone"),
        )

        outcome = run_housekeeping_sweeps()

        assert [f.sweep for f in outcome.sweep_failures] == ["orphaned_task_sweep"]
        assert "db is gone" in outcome.sweep_failures[0].text
        mock_sentry.capture_exception.assert_called_once()

    def test_rows_left_running_are_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mock_sentry = mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.mark_orphaned_running_tasks_failed",
            return_value=OrphanReapResult(marked_failed=0, left_running=2),
        )

        outcome = run_housekeeping_sweeps()

        assert [f.sweep for f in outcome.sweep_failures] == ["orphaned_task_sweep"]
        assert "2" in outcome.sweep_failures[0].text.split()
        # The reap already captured per row; nothing captures it a second time here.
        mock_sentry.capture_exception.assert_not_called()

    def test_prune_failure_still_reaps_orphaned_tasks(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.call_command",
            side_effect=CommandError("prune is broken"),
        )
        task = _create_orphan()

        run_housekeeping_sweeps()

        task.refresh_from_db()
        assert task.status == TaskResultStatus.FAILED


@pytest.mark.django_db
class TestSessionSweep:
    def test_expired_sessions_deleted_and_live_sessions_kept(
        self, database_task_backend: None
    ) -> None:
        Session.objects.create(
            session_key="expired-session",
            session_data="",
            expire_date=timezone.now() - timedelta(days=1),
        )
        Session.objects.create(
            session_key="live-session",
            session_data="",
            expire_date=timezone.now() + timedelta(days=1),
        )

        run_housekeeping_sweeps()

        remaining = set(Session.objects.values_list("session_key", flat=True))
        assert remaining == {"live-session"}


class TestHousekeepingOutcomeFailureMessage:
    def test_failure_message_names_a_sweep_failure_apart_from_a_finding(self) -> None:
        outcome = HousekeepingOutcome(
            sweep_failures=[SweepMessage("a", "alpha"), SweepMessage("b", "beta")],
            findings=[SweepMessage("c", "gamma")],
            notes=[SweepMessage("d", "delta")],
        )

        assert outcome.failure_message() == (
            "Sweep failures: alpha; beta Findings: gamma"
        )


@pytest.mark.django_db
class TestFlsRunHousekeepingCommand:
    def test_prune_failure_raises_and_leaves_heartbeat_untouched(
        self, mocker: MockerFixture, database_task_backend: None, tmp_path: Path
    ) -> None:
        heartbeat = tmp_path / "heartbeat"

        def fake_call_command(command_name: str, **kwargs: object) -> None:
            if command_name == "prune_db_task_results":
                raise CommandError("prune is broken")

        mocker.patch(
            "freedom_ls.deployment.housekeeping.call_command",
            side_effect=fake_call_command,
        )

        with pytest.raises(CommandError):
            call_command("fls_run_housekeeping", stdout=StringIO())

        assert not heartbeat.exists()

    def test_clearsessions_failure_raises_and_leaves_heartbeat_untouched(
        self, mocker, tmp_path: Path
    ) -> None:
        heartbeat = tmp_path / "heartbeat"

        def fake_call_command(command_name: str, **kwargs: object) -> None:
            if command_name == "clearsessions":
                raise CommandError("clearsessions is broken")

        mocker.patch(
            "freedom_ls.deployment.housekeeping.call_command",
            side_effect=fake_call_command,
        )

        with pytest.raises(CommandError) as excinfo:
            call_command("fls_run_housekeeping", stdout=StringIO())

        assert "clearsessions is broken" in str(excinfo.value)
        assert not heartbeat.exists()

    def test_clean_run_touches_heartbeat(
        self, database_task_backend: None, tmp_path: Path
    ) -> None:
        heartbeat = tmp_path / "heartbeat"

        call_command("fls_run_housekeeping", stdout=StringIO())

        assert heartbeat.exists()

    def test_late_task_finding_raises_but_still_touches_heartbeat(
        self, mocker: MockerFixture, database_task_backend: None, tmp_path: Path
    ) -> None:
        """A stopped worker fails the run without calling housekeeping itself dead."""
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        heartbeat = tmp_path / "heartbeat"
        with time_machine.travel(timezone.now() - timedelta(hours=2), tick=False):
            _create_task_result(run_after=get_date_max())

        with pytest.raises(CommandError):
            call_command("fls_run_housekeeping", stdout=StringIO())

        assert heartbeat.exists()

    def test_orphaned_task_alone_neither_raises_nor_withholds_the_heartbeat(
        self, mocker: MockerFixture, database_task_backend: None, tmp_path: Path
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        heartbeat = tmp_path / "heartbeat"
        task = _create_orphan()
        sweeps = mocker.spy(fls_run_housekeeping, "run_housekeeping_sweeps")

        stdout = StringIO()
        call_command("fls_run_housekeeping", stdout=stdout)

        task.refresh_from_db()
        assert task.status == TaskResultStatus.FAILED
        assert heartbeat.exists()
        [note] = _texts(sweeps.spy_return.notes, "orphaned_task_sweep")
        assert note in stdout.getvalue()

    def test_a_sweep_failure_alongside_a_finding_still_withholds_the_heartbeat(
        self, mocker: MockerFixture, database_task_backend: None, tmp_path: Path
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        heartbeat = tmp_path / "heartbeat"

        def fake_call_command(command_name: str, **kwargs: object) -> None:
            if command_name == "prune_db_task_results":
                raise CommandError("prune is broken")

        mocker.patch(
            "freedom_ls.deployment.housekeeping.call_command",
            side_effect=fake_call_command,
        )
        with time_machine.travel(timezone.now() - timedelta(hours=2), tick=False):
            _create_task_result(run_after=get_date_max())

        with pytest.raises(CommandError):
            call_command("fls_run_housekeeping", stdout=StringIO())

        assert not heartbeat.exists()


@pytest.mark.django_db
class TestFindOrphanedRunningReports:
    def test_report_running_since_long_ago_is_orphaned(
        self, mock_site_context: None
    ) -> None:
        # Arrange
        report = _create_orphaned_report(started_hours_ago=2)

        # Act
        orphans = find_orphaned_running_reports(3600)

        # Assert
        assert list(orphans) == [report]

    def test_report_running_recently_is_not_orphaned(
        self, mock_site_context: None
    ) -> None:
        # Arrange
        _create_orphaned_report(started_hours_ago=0.1)

        # Act
        orphans = find_orphaned_running_reports(3600)

        # Assert
        assert list(orphans) == []

    def test_pending_report_is_not_orphaned(self, mock_site_context: None) -> None:
        # A PENDING row has no started_at, so nothing has claimed it yet.
        # Arrange
        GeneratedReportFactory(status=GeneratedReport.STATUS_PENDING)

        # Act
        orphans = find_orphaned_running_reports(3600)

        # Assert
        assert list(orphans) == []

    def test_failed_report_is_not_orphaned(self, mock_site_context: None) -> None:
        # Arrange
        GeneratedReportFactory(
            status=GeneratedReport.STATUS_FAILED,
            started_at=timezone.now() - timedelta(hours=2),
        )

        # Act
        orphans = find_orphaned_running_reports(3600)

        # Assert
        assert list(orphans) == []


@pytest.mark.django_db
class TestMarkOrphanedRunningReportsFailed:
    def test_orphaned_report_is_marked_failed(
        self, mocker: MockerFixture, mock_site_context: None
    ) -> None:
        # Arrange
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        report = _create_orphaned_report()

        # Act
        mark_orphaned_running_reports_failed(3600)

        # Assert
        report.refresh_from_db()
        assert report.status == GeneratedReport.STATUS_FAILED

    def test_orphaned_report_stamps_finished_at(
        self, mocker: MockerFixture, mock_site_context: None
    ) -> None:
        # Arrange
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        report = _create_orphaned_report()

        # Act
        mark_orphaned_running_reports_failed(3600)

        # Assert
        report.refresh_from_db()
        assert report.finished_at is not None

    def test_orphaned_report_error_message_says_when_it_started_and_the_window(
        self, mocker: MockerFixture, mock_site_context: None
    ) -> None:
        # Arrange
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        report = _create_orphaned_report()

        # Act
        mark_orphaned_running_reports_failed(3600)

        # Assert
        report.refresh_from_db()
        assert str(report.started_at) in report.error_message
        assert "3600s" in report.error_message

    def test_orphaned_report_frees_the_cohort_for_a_new_report(
        self, mocker: MockerFixture, mock_site_context: None
    ) -> None:
        # The point of the sweep: the partial unique index allows one pending or
        # running report per cohort, so a stranded row blocks the cohort forever.
        # Arrange
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        report = _create_orphaned_report()

        # Act
        mark_orphaned_running_reports_failed(3600)

        # Assert
        replacement = GeneratedReportFactory(
            cohort=report.cohort, status=GeneratedReport.STATUS_PENDING
        )
        assert replacement.pk is not None

    def test_recently_started_report_is_left_running(
        self, mocker: MockerFixture, mock_site_context: None
    ) -> None:
        # Arrange
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        report = _create_orphaned_report(started_hours_ago=0.1)

        # Act
        mark_orphaned_running_reports_failed(3600)

        # Assert
        report.refresh_from_db()
        assert report.status == GeneratedReport.STATUS_RUNNING

    def test_every_report_marked_is_counted(
        self, mocker: MockerFixture, mock_site_context: None
    ) -> None:
        # Arrange
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        _create_orphaned_report()
        _create_orphaned_report()

        # Act
        result = mark_orphaned_running_reports_failed(3600)

        # Assert
        assert result == OrphanReapResult(marked_failed=2, left_running=0)

    def test_a_report_the_database_refuses_does_not_stop_the_rest(
        self, mocker: MockerFixture, mock_site_context: None
    ) -> None:
        # Patched rather than provoked: a real DatabaseError poisons the test
        # transaction and every later query in it.
        # Arrange
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        _create_orphaned_report()
        _create_orphaned_report()
        mocker.patch.object(
            GeneratedReport, "save", side_effect=[DatabaseError("nope"), None]
        )

        # Act
        result = mark_orphaned_running_reports_failed(3600)

        # Assert
        assert result == OrphanReapResult(marked_failed=1, left_running=1)

    def test_each_orphaned_report_is_reported_to_sentry_separately(
        self, mocker: MockerFixture, mock_site_context: None
    ) -> None:
        # Arrange
        sentry = mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        _create_orphaned_report()
        _create_orphaned_report()

        # Act
        mark_orphaned_running_reports_failed(3600)

        # Assert
        assert sentry.capture_message.call_count == 2


@pytest.mark.django_db
class TestOrphanedReportReporting:
    def test_orphaned_report_is_closed_and_reported_but_fails_nothing(
        self,
        mocker: MockerFixture,
        database_task_backend: None,
        mock_site_context: None,
    ) -> None:
        # The sweep worked, so it fails nothing. What it found reaches an operator
        # through Sentry, not by turning the housekeeping cron red every night.
        # Arrange
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        _create_orphaned_report()

        # Act
        outcome = run_housekeeping_sweeps()

        # Assert
        assert outcome.sweep_failures == []
        assert outcome.findings == []
        [note] = _texts(outcome.notes, "orphaned_report_sweep")
        assert "1" in note.split()

    def test_report_reap_failure_is_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        # Arrange
        sentry = mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.mark_orphaned_running_reports_failed",
            side_effect=DatabaseError("the reports table is gone"),
        )

        # Act
        outcome = run_housekeeping_sweeps()

        # Assert
        [failure] = _texts(outcome.sweep_failures, "orphaned_report_sweep")
        assert "the reports table is gone" in failure
        sentry.capture_exception.assert_called_once()

    def test_reports_left_running_are_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        # Arrange
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.mark_orphaned_running_reports_failed",
            return_value=OrphanReapResult(marked_failed=0, left_running=2),
        )

        # Act
        outcome = run_housekeeping_sweeps()

        # Assert
        [failure] = _texts(outcome.sweep_failures, "orphaned_report_sweep")
        assert "2" in failure.split()

    def test_task_reap_failure_still_reaps_orphaned_reports(
        self,
        mocker: MockerFixture,
        database_task_backend: None,
        mock_site_context: None,
    ) -> None:
        # Sweep independence: one failing step must not skip the ones after it.
        # Arrange
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.mark_orphaned_running_tasks_failed",
            side_effect=DatabaseError("the task table is gone"),
        )
        report = _create_orphaned_report()

        # Act
        run_housekeeping_sweeps()

        # Assert
        report.refresh_from_db()
        assert report.status == GeneratedReport.STATUS_FAILED


def _create_content_repo_save(
    *,
    status: ContentRepoSave.Status,
    hours_ago: float,
    **kwargs: object,
) -> ContentRepoSave:
    """An in-flight save that was requested, and if running claimed, hours ago."""
    # cast because factory_boy's generated __call__ is untyped.
    save = cast(ContentRepoSave, ContentRepoSaveFactory(status=status, **kwargs))
    since = timezone.now() - timedelta(hours=hours_ago)
    # requested_at is auto_now_add, so only an update can age it.
    ContentRepoSave._base_manager.filter(pk=save.pk).update(
        requested_at=since,
        started_at=since if status == ContentRepoSave.Status.RUNNING else None,
    )
    return save


@pytest.mark.django_db
@pytest.mark.usefixtures("database_task_backend")
class TestStalledContentRepoSaveSweep:
    def test_stalled_saves_on_every_site_are_closed_and_fresh_ones_left(
        self, mocker: MockerFixture, mock_site_context: None
    ) -> None:
        # Arrange
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        finished = mocker.patch(
            "freedom_ls.content_engine.content_repo_saves.content_repo_save_finished"
        )
        Status = ContentRepoSave.Status
        running = _create_content_repo_save(status=Status.RUNNING, hours_ago=2)
        pending = _create_content_repo_save(
            status=Status.PENDING, hours_ago=2, site=SiteFactory()
        )
        fresh_running = _create_content_repo_save(
            status=Status.RUNNING, hours_ago=0.1, site=SiteFactory()
        )
        fresh_pending = _create_content_repo_save(
            status=Status.PENDING, hours_ago=0.1, site=SiteFactory()
        )

        # Act
        outcome = run_housekeeping_sweeps()

        # Assert
        statuses = dict(ContentRepoSave._base_manager.values_list("pk", "status"))
        assert statuses == {
            running.pk: Status.FAILED,
            pending.pk: Status.FAILED,
            fresh_running.pk: Status.RUNNING,
            fresh_pending.pk: Status.PENDING,
        }
        announced = [call.kwargs["save"].pk for call in finished.send.call_args_list]
        assert sorted(announced) == sorted([running.pk, pending.pk])
        assert outcome.sweep_failures == []
        assert outcome.findings == []
        [note] = _texts(outcome.notes, "stalled_content_repo_save_sweep")
        assert "2" in note.split()

    def test_each_closed_save_is_reported_to_sentry_with_one_constant_message(
        self, mocker: MockerFixture, mock_site_context: None
    ) -> None:
        # Arrange
        sentry = mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        saves = [
            _create_content_repo_save(
                status=ContentRepoSave.Status.RUNNING, hours_ago=2
            ),
            _create_content_repo_save(
                status=ContentRepoSave.Status.RUNNING, hours_ago=2, site=SiteFactory()
            ),
        ]

        # Act
        run_housekeeping_sweeps()

        # Assert
        messages = [c.args[0] for c in sentry.capture_message.call_args_list]
        assert (len(messages), len(set(messages))) == (2, 1)
        scope = sentry.new_scope.return_value.__enter__.return_value
        assert {c.args for c in scope.set_extra.call_args_list} == {
            extra
            for save in saves
            for extra in (
                ("save_id", str(save.pk)),
                ("content_repo_id", str(save.content_repo_id)),
                ("site_id", str(save.site_id)),
                ("closed_from_status", ContentRepoSave.Status.RUNNING),
            )
        }

    def test_save_sweep_database_error_is_a_sweep_failure(
        self, mocker: MockerFixture
    ) -> None:
        # Arrange
        sentry = mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.close_stalled_saves",
            side_effect=DatabaseError("the saves table is gone"),
        )

        # Act
        outcome = run_housekeeping_sweeps()

        # Assert
        [failure] = _texts(outcome.sweep_failures, "stalled_content_repo_save_sweep")
        assert "the saves table is gone" in failure
        sentry.capture_exception.assert_called_once()


BULK_MODELS = [BulkActionRun, LearnerImport]
FIXED_NOW = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)


def _make_bulk_record(
    model: type[Model],
    *,
    status: str,
    created_ago: timedelta = timedelta(0),
    started_ago: timedelta | None = None,
    finished_ago: timedelta | None = None,
) -> BulkActionRun | LearnerImport:
    """A record in `status`, with its timestamps set relative to FIXED_NOW.

    created_at is auto_now_add, so it is set by creating the row while the clock
    is `created_ago` in the past.
    """
    fields: dict[str, object] = {
        "requested_by": UserFactory(),
        "status": status,
        "started_at": None if started_ago is None else FIXED_NOW - started_ago,
        "finished_at": None if finished_ago is None else FIXED_NOW - finished_ago,
    }
    if model is LearnerImport:
        fields.update(organisation=OrganisationFactory(), file_name="learners.csv")
    else:
        organisation = OrganisationFactory()
        fields.update(
            site=organisation.site,
            scope=organisation,
            action_path="nowhere.Deactivate",
            table_key="learners",
            action_name="deactivate",
        )
    with time_machine.travel(FIXED_NOW - created_ago, tick=False):
        return cast(BulkActionRun | LearnerImport, model._base_manager.create(**fields))


@pytest.mark.django_db
class TestDeleteStalePreviews:
    def test_preview_older_than_a_day_is_deleted(self, mock_site_context) -> None:
        _make_bulk_record(
            LearnerImport,
            status=ImportStatus.PREVIEWED,
            created_ago=timedelta(hours=24, seconds=1),
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            deleted = delete_stale_previews()

        assert (deleted, LearnerImport._base_manager.count()) == (1, 0)

    def test_preview_younger_than_a_day_is_kept(self, mock_site_context) -> None:
        _make_bulk_record(
            LearnerImport,
            status=ImportStatus.PREVIEWED,
            created_ago=timedelta(hours=23, minutes=59),
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            delete_stale_previews()

        assert LearnerImport._base_manager.count() == 1

    def test_old_import_that_was_confirmed_is_kept(self, mock_site_context) -> None:
        _make_bulk_record(
            LearnerImport, status=ImportStatus.QUEUED, created_ago=timedelta(days=3)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            delete_stale_previews()

        assert LearnerImport._base_manager.count() == 1

    def test_deleting_a_preview_deletes_its_rows(self, mock_site_context) -> None:
        learner_import = cast(
            LearnerImport,
            _make_bulk_record(
                LearnerImport,
                status=ImportStatus.PREVIEWED,
                created_ago=timedelta(days=2),
            ),
        )
        LearnerImportRow._base_manager.create(
            site=learner_import.site,
            learner_import=learner_import,
            line_number=2,
            email="a@example.com",
            preview_label="new_account",
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            delete_stale_previews()

        assert not LearnerImportRow._base_manager.exists()

    def test_previews_of_every_site_are_deleted(self, mock_site_context) -> None:
        record = _make_bulk_record(
            LearnerImport,
            status=ImportStatus.PREVIEWED,
            created_ago=timedelta(days=2),
        )
        LearnerImport._base_manager.filter(pk=record.pk).update(site=SiteFactory())

        with time_machine.travel(FIXED_NOW, tick=False):
            delete_stale_previews()

        assert LearnerImport._base_manager.count() == 0


@pytest.mark.django_db
@pytest.mark.parametrize("model", [LearnerImport])
class TestMarkUnpickedRunsFailed:
    def test_queued_record_older_than_the_window_is_failed(
        self, model: type[Model], mock_site_context
    ) -> None:
        record = _make_bulk_record(
            model, status=RunStatus.QUEUED, created_ago=timedelta(seconds=3601)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            closed = mark_unpicked_runs_failed(model, 3600)

        record.refresh_from_db()
        assert (closed, record.status, record.finished_at) == (
            1,
            RunStatus.FAILED,
            FIXED_NOW,
        )

    def test_error_message_tells_the_reader_it_did_not_start(
        self, model: type[Model], mock_site_context
    ) -> None:
        record = _make_bulk_record(
            model, status=RunStatus.QUEUED, created_ago=timedelta(hours=2)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            mark_unpicked_runs_failed(model, 3600)

        record.refresh_from_db()
        assert record.error_message == UNPICKED_MESSAGE

    def test_queued_record_inside_the_window_is_left_queued(
        self, model: type[Model], mock_site_context
    ) -> None:
        record = _make_bulk_record(
            model, status=RunStatus.QUEUED, created_ago=timedelta(seconds=3599)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            mark_unpicked_runs_failed(model, 3600)

        record.refresh_from_db()
        assert record.status == RunStatus.QUEUED

    def test_running_record_is_not_touched(
        self, model: type[Model], mock_site_context
    ) -> None:
        record = _make_bulk_record(
            model,
            status=RunStatus.RUNNING,
            created_ago=timedelta(hours=5),
            started_ago=timedelta(minutes=1),
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            mark_unpicked_runs_failed(model, 3600)

        record.refresh_from_db()
        assert record.status == RunStatus.RUNNING


@pytest.mark.django_db
@pytest.mark.parametrize("model", [LearnerImport])
class TestMarkOrphanedRunsFailed:
    def test_running_record_started_before_the_window_is_failed(
        self, model: type[Model], mock_site_context
    ) -> None:
        record = _make_bulk_record(
            model, status=RunStatus.RUNNING, started_ago=timedelta(seconds=3601)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            closed = mark_orphaned_runs_failed(model, 3600)

        record.refresh_from_db()
        assert (closed, record.status, record.finished_at) == (
            1,
            RunStatus.FAILED,
            FIXED_NOW,
        )

    def test_error_message_tells_the_reader_it_stopped(
        self, model: type[Model], mock_site_context
    ) -> None:
        record = _make_bulk_record(
            model, status=RunStatus.RUNNING, started_ago=timedelta(hours=2)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            mark_orphaned_runs_failed(model, 3600)

        record.refresh_from_db()
        assert record.error_message == ORPHANED_MESSAGE

    def test_running_record_started_inside_the_window_is_left_running(
        self, model: type[Model], mock_site_context
    ) -> None:
        record = _make_bulk_record(
            model, status=RunStatus.RUNNING, started_ago=timedelta(seconds=3599)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            mark_orphaned_runs_failed(model, 3600)

        record.refresh_from_db()
        assert record.status == RunStatus.RUNNING

    def test_queued_record_is_not_touched(
        self, model: type[Model], mock_site_context
    ) -> None:
        record = _make_bulk_record(
            model, status=RunStatus.QUEUED, created_ago=timedelta(hours=5)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            mark_orphaned_runs_failed(model, 3600)

        record.refresh_from_db()
        assert record.status == RunStatus.QUEUED


@pytest.mark.django_db
@pytest.mark.parametrize("model", [LearnerImport])
class TestDeleteFinishedRecords:
    def test_record_finished_before_the_retention_window_is_deleted(
        self, model: type[Model], mock_site_context
    ) -> None:
        _make_bulk_record(
            model,
            status=RunStatus.DONE,
            finished_ago=timedelta(days=30, seconds=1),
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            deleted = delete_finished_records(model, 30)

        assert (deleted, model._base_manager.count()) == (1, 0)

    def test_record_finished_inside_the_retention_window_is_kept(
        self, model: type[Model], mock_site_context
    ) -> None:
        _make_bulk_record(
            model,
            status=RunStatus.DONE,
            finished_ago=timedelta(days=29, hours=23),
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            delete_finished_records(model, 30)

        assert model._base_manager.count() == 1

    def test_unfinished_record_is_kept_however_old(
        self, model: type[Model], mock_site_context
    ) -> None:
        _make_bulk_record(
            model, status=RunStatus.QUEUED, created_ago=timedelta(days=90)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            delete_finished_records(model, 30)

        assert model._base_manager.count() == 1

    def test_record_failed_by_a_sweep_is_deleted_once_retention_passes(
        self, model: type[Model], mock_site_context
    ) -> None:
        _make_bulk_record(
            model, status=RunStatus.QUEUED, created_ago=timedelta(hours=2)
        )
        with time_machine.travel(FIXED_NOW, tick=False):
            mark_unpicked_runs_failed(model, 3600)
        within = FIXED_NOW + timedelta(days=29)
        past = FIXED_NOW + timedelta(days=31)

        with time_machine.travel(within, tick=False):
            delete_finished_records(model, 30)
        kept = model._base_manager.count()
        with time_machine.travel(past, tick=False):
            delete_finished_records(model, 30)

        assert (kept, model._base_manager.count()) == (1, 0)


@pytest.mark.django_db
class TestRunHousekeepingSweepsBulkRecords:
    @pytest.fixture(autouse=True)
    def _no_delegated_commands(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        # These tests are about the bulk record sweeps, so the delegated commands
        # are stubbed, and the database backend keeps the prune-skipped note out
        # of the notes they count.
        mocker.patch("freedom_ls.deployment.housekeeping.call_command")

    def test_sweeps_close_and_delete_records_of_both_models(
        self, mock_site_context
    ) -> None:
        stuck = [
            _make_bulk_record(
                model, status=RunStatus.QUEUED, created_ago=timedelta(hours=2)
            )
            for model in BULK_MODELS
        ]
        old = [
            _make_bulk_record(
                model, status=RunStatus.DONE, finished_ago=timedelta(days=40)
            )
            for model in BULK_MODELS
        ]

        with time_machine.travel(FIXED_NOW, tick=False):
            outcome = run_housekeeping_sweeps()

        statuses = [
            record.__class__._base_manager.get(pk=record.pk).status for record in stuck
        ]
        assert (outcome.sweep_failures, statuses) == ([], [RunStatus.FAILED] * 2)
        assert not any(
            record.__class__._base_manager.filter(pk=record.pk).exists()
            for record in old
        )

    def test_each_changed_sweep_adds_a_note(self, mock_site_context) -> None:
        _make_bulk_record(
            LearnerImport,
            status=ImportStatus.PREVIEWED,
            created_ago=timedelta(days=2),
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            outcome = run_housekeeping_sweeps()

        assert [n.sweep for n in outcome.notes] == ["stale_import_preview_sweep"]

    def test_database_error_in_one_sweep_leaves_the_others_running(
        self, mock_site_context, mocker: MockerFixture
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.mark_unpicked_runs_failed",
            side_effect=DatabaseError("unpicked sweep is broken"),
        )
        orphan = _make_bulk_record(
            BulkActionRun, status=RunStatus.RUNNING, started_ago=timedelta(hours=2)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            outcome = run_housekeeping_sweeps()

        orphan.refresh_from_db()
        assert [f.sweep for f in outcome.sweep_failures] == [
            "unpicked_bulk_record_sweep"
        ] * 2
        first_failure, second_failure = outcome.sweep_failures
        assert BULK_MODELS[0]._meta.label in first_failure.text
        assert BULK_MODELS[1]._meta.label in second_failure.text
        assert orphan.status == RunStatus.FAILED

    def test_database_error_in_the_preview_sweep_leaves_the_others_running(
        self, mock_site_context, mocker: MockerFixture
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.delete_stale_previews",
            side_effect=DatabaseError("preview sweep is broken"),
        )
        old = _make_bulk_record(
            BulkActionRun, status=RunStatus.DONE, finished_ago=timedelta(days=40)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            outcome = run_housekeeping_sweeps()

        assert [f.sweep for f in outcome.sweep_failures] == [
            "stale_import_preview_sweep"
        ]
        assert not BulkActionRun._base_manager.filter(pk=old.pk).exists()


@pytest.mark.django_db
class TestDueOutboundEmailSweep:
    def test_overdue_email_is_requeued_and_noted(
        self, database_task_backend: None
    ) -> None:
        OutboundEmailFactory(next_attempt_at=timezone.now() - timedelta(hours=1))

        outcome = run_housekeeping_sweeps()

        assert [n.sweep for n in outcome.notes] == ["due_outbound_email_sweep"]
        assert "1" in outcome.notes[0].text.split()

    def test_database_error_from_the_sweep_is_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.requeue_due_outbound_email",
            side_effect=DatabaseError("down"),
        )

        outcome = run_housekeeping_sweeps()

        assert [f.sweep for f in outcome.sweep_failures] == ["due_outbound_email_sweep"]
        assert "down" in outcome.sweep_failures[0].text


@pytest.mark.django_db
class TestStuckOutboundEmailSweep:
    @pytest.fixture(autouse=True)
    def _pinned_settings(
        self, settings: pytest_django.fixtures.SettingsWrapper
    ) -> None:
        settings.HOUSEKEEPING_STUCK_EMAIL_MAX_AGE_SECONDS = 3600
        settings.EMAIL_MAX_ATTEMPTS = 6

    def test_dead_lettered_stuck_email_is_a_finding(
        self, database_task_backend: None
    ) -> None:
        OutboundEmailFactory(
            sending=True,
            attempt_count=6,
            last_attempt_at=timezone.now() - timedelta(hours=2),
        )

        outcome = run_housekeeping_sweeps()

        assert [f.sweep for f in outcome.findings] == ["stuck_outbound_email_sweep"]
        assert "1" in outcome.findings[0].text.split()

    def test_recovered_stuck_email_is_not_a_finding(
        self, database_task_backend: None
    ) -> None:
        OutboundEmailFactory(
            sending=True,
            attempt_count=1,
            last_attempt_at=timezone.now() - timedelta(hours=2),
        )

        outcome = run_housekeeping_sweeps()

        assert outcome.findings == []

    def test_database_error_from_the_sweep_is_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.recover_stuck_outbound_email",
            side_effect=DatabaseError("down"),
        )

        outcome = run_housekeeping_sweeps()

        assert [f.sweep for f in outcome.sweep_failures] == [
            "stuck_outbound_email_sweep"
        ]
        assert "down" in outcome.sweep_failures[0].text


@pytest.mark.django_db
class TestOutboundEmailPruneSweep:
    def test_database_error_from_the_sweep_is_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.prune_outbound_email",
            side_effect=DatabaseError("down"),
        )

        outcome = run_housekeeping_sweeps()

        assert [f.sweep for f in outcome.sweep_failures] == ["outbound_email_prune"]
        assert "down" in outcome.sweep_failures[0].text


@pytest.mark.django_db
class TestAttributionTouchPruneSweep:
    def test_deleted_touches_are_a_note(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch(
            "freedom_ls.deployment.housekeeping.prune_attribution_touches",
            return_value=2,
        )

        outcome = run_housekeeping_sweeps()

        [message] = _texts(outcome.notes, "attribution_touch_prune")
        assert "2" in message.split()

    def test_database_error_from_the_sweep_is_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.prune_attribution_touches",
            side_effect=DatabaseError("down"),
        )

        outcome = run_housekeeping_sweeps()

        assert [f.sweep for f in outcome.sweep_failures] == ["attribution_touch_prune"]
        assert "down" in outcome.sweep_failures[0].text


@pytest.mark.django_db
class TestReferralCodeHitPruneSweep:
    def test_deleted_hits_are_a_note(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch(
            "freedom_ls.deployment.housekeeping.prune_referral_code_hits",
            return_value=4,
        )

        outcome = run_housekeeping_sweeps()

        [message] = _texts(outcome.notes, "referral_code_hit_prune")
        assert "4" in message.split()

    def test_database_error_from_the_sweep_is_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.prune_referral_code_hits",
            side_effect=DatabaseError("down"),
        )

        outcome = run_housekeeping_sweeps()

        assert [f.sweep for f in outcome.sweep_failures] == ["referral_code_hit_prune"]
        assert "down" in outcome.sweep_failures[0].text


@pytest.mark.django_db
class TestExpiredSittingSweep:
    def test_completed_sittings_are_a_note(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch(
            "freedom_ls.deployment.housekeeping.complete_expired_sittings",
            return_value=ExpiredSittingSweep(completed=3, failed=0),
        )

        outcome = run_housekeeping_sweeps()

        [message] = _texts(outcome.notes, "expired_sitting_sweep")
        assert "3" in message.split()

    def test_failed_sittings_are_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch(
            "freedom_ls.deployment.housekeeping.complete_expired_sittings",
            return_value=ExpiredSittingSweep(completed=0, failed=2),
        )

        outcome = run_housekeeping_sweeps()

        [message] = _texts(outcome.sweep_failures, "expired_sitting_sweep")
        assert "2" in message.split()

    def test_database_error_from_the_sweep_is_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.complete_expired_sittings",
            side_effect=DatabaseError("down"),
        )

        outcome = run_housekeeping_sweeps()

        assert [f.sweep for f in outcome.sweep_failures] == ["expired_sitting_sweep"]
        assert "down" in outcome.sweep_failures[0].text


@pytest.mark.django_db
class TestDisturbedSittingSweep:
    def test_completed_sittings_are_a_note(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch(
            "freedom_ls.deployment.housekeeping.complete_disturbed_sittings",
            return_value=DisturbedSittingSweep(completed=3, failed=0),
        )

        outcome = run_housekeeping_sweeps()

        [message] = _texts(outcome.notes, "disturbed_sitting_sweep")
        assert "3" in message.split()

    def test_failed_sittings_are_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch(
            "freedom_ls.deployment.housekeeping.complete_disturbed_sittings",
            return_value=DisturbedSittingSweep(completed=0, failed=2),
        )

        outcome = run_housekeeping_sweeps()

        [message] = _texts(outcome.sweep_failures, "disturbed_sitting_sweep")
        assert "2" in message.split()

    def test_database_error_from_the_sweep_is_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.complete_disturbed_sittings",
            side_effect=DatabaseError("down"),
        )

        outcome = run_housekeeping_sweeps()

        assert [f.sweep for f in outcome.sweep_failures] == ["disturbed_sitting_sweep"]
        assert "down" in outcome.sweep_failures[0].text


@pytest.mark.django_db
class TestDeadlineReminderSweep:
    def test_enqueued_batches_are_a_note(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch(
            "freedom_ls.deployment.housekeeping.send_deadline_reminders",
            return_value=DeadlineReminderSweep(announced=0, enqueued=2, failed=0),
        )

        outcome = run_housekeeping_sweeps()

        [message] = _texts(outcome.notes, "deadline_reminder_sweep")
        assert "2" in message.split()

    def test_announced_resumes_are_a_note(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch(
            "freedom_ls.deployment.housekeeping.send_deadline_reminders",
            return_value=DeadlineReminderSweep(announced=3, enqueued=0, failed=0),
        )

        outcome = run_housekeeping_sweeps()

        [message] = _texts(outcome.notes, "deadline_reminder_sweep")
        assert "3" in message.split()

    def test_a_sweep_that_did_nothing_adds_no_note(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch(
            "freedom_ls.deployment.housekeeping.send_deadline_reminders",
            return_value=DeadlineReminderSweep(announced=0, enqueued=0, failed=0),
        )

        outcome = run_housekeeping_sweeps()

        assert not _texts(outcome.notes, "deadline_reminder_sweep")

    def test_failed_sites_are_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch(
            "freedom_ls.deployment.housekeeping.send_deadline_reminders",
            return_value=DeadlineReminderSweep(announced=0, enqueued=0, failed=2),
        )

        outcome = run_housekeeping_sweeps()

        [message] = _texts(outcome.sweep_failures, "deadline_reminder_sweep")
        assert "2" in message.split()

    def test_database_error_from_the_sweep_is_a_sweep_failure(
        self, mocker: MockerFixture, database_task_backend: None
    ) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        mocker.patch(
            "freedom_ls.deployment.housekeeping.send_deadline_reminders",
            side_effect=DatabaseError("down"),
        )

        outcome = run_housekeeping_sweeps()

        assert [f.sweep for f in outcome.sweep_failures] == ["deadline_reminder_sweep"]
        assert "down" in outcome.sweep_failures[0].text


@pytest.mark.django_db
class TestBulkRecordSweepsReportToSentry:
    @pytest.fixture(autouse=True)
    def _no_delegated_commands(self, mocker: MockerFixture) -> None:
        mocker.patch("freedom_ls.deployment.housekeeping.call_command")

    def test_each_unpicked_record_is_reported_with_its_scope_extras(
        self, mock_site_context, mocker: MockerFixture
    ) -> None:
        sentry = mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        record = _make_bulk_record(
            LearnerImport, status=RunStatus.QUEUED, created_ago=timedelta(hours=2)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            run_housekeeping_sweeps()

        scope = sentry.new_scope.return_value.__enter__.return_value
        assert [c.args for c in sentry.capture_message.call_args_list] == [
            (UNPICKED_OPERATOR_MESSAGE,)
        ]
        assert {c.args[0]: c.args[1] for c in scope.set_extra.call_args_list} == {
            "model": LearnerImport._meta.label,
            "record_id": str(record.pk),
            "site_id": str(record.site_id),
            "max_age_seconds": "3600",
        }

    def test_each_orphaned_record_is_reported_with_its_scope_extras(
        self, mock_site_context, mocker: MockerFixture
    ) -> None:
        sentry = mocker.patch("freedom_ls.deployment.housekeeping.sentry_sdk")
        record = _make_bulk_record(
            LearnerImport, status=RunStatus.RUNNING, started_ago=timedelta(hours=2)
        )

        with time_machine.travel(FIXED_NOW, tick=False):
            run_housekeeping_sweeps()

        scope = sentry.new_scope.return_value.__enter__.return_value
        assert [c.args for c in sentry.capture_message.call_args_list] == [
            (ORPHANED_OPERATOR_MESSAGE,)
        ]
        extras = {c.args[0]: c.args[1] for c in scope.set_extra.call_args_list}
        assert extras["record_id"] == str(record.pk)
        assert extras["model"] == LearnerImport._meta.label
