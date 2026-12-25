"""Tests for freedom_ls.reports.services: starting, finding and serving cohort reports."""

from __future__ import annotations

import urllib.parse
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import UTC, datetime
from unittest.mock import patch

import pytest
import time_machine

from django.core.files.base import ContentFile
from django.db import IntegrityError
from django.http import Http404

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.writer import subject_key
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.reports.factories import GeneratedReportFactory
from freedom_ls.reports.models import GeneratedReport
from freedom_ls.reports.services import (
    STALLED_MESSAGE,
    has_inflight_report,
    latest_cohort_reports,
    recent_cohort_reports,
    report_file_response,
    request_cohort_report,
)

pytestmark = pytest.mark.django_db

type CaptureOnCommit = Callable[..., AbstractContextManager[list[Callable[[], None]]]]


@pytest.fixture(autouse=True)
def _site_context(mock_site_context):
    """Every test here builds site-aware objects."""


class TestRequestCohortReport:
    def test_creates_a_pending_row_for_the_cohort_and_requester(self) -> None:
        cohort = CohortFactory()
        user = UserFactory()

        report = request_cohort_report(cohort, user)

        assert report is not None
        assert report.status == GeneratedReport.STATUS_PENDING
        assert (report.cohort, report.requested_by) == (cohort, user)
        assert report.site_id == cohort.site_id

    def test_enqueues_the_task_once_the_transaction_commits(
        self, django_capture_on_commit_callbacks: CaptureOnCommit
    ) -> None:
        cohort = CohortFactory()

        with (
            patch("freedom_ls.reports.services.default_task_backend") as backend,
            django_capture_on_commit_callbacks(execute=True),
        ):
            report = request_cohort_report(cohort, UserFactory())

        assert report is not None
        backend.enqueue.assert_called_once()
        assert backend.enqueue.call_args.kwargs["args"] == [
            str(report.pk),
            cohort.site_id,
        ]

    def test_returns_none_while_a_report_is_in_flight(self) -> None:
        cohort = CohortFactory()
        GeneratedReportFactory(cohort=cohort, status=GeneratedReport.STATUS_RUNNING)

        assert request_cohort_report(cohort, UserFactory()) is None
        assert GeneratedReport.objects.filter(cohort=cohort).count() == 1

    def test_fails_a_stalled_report_and_starts_a_fresh_one(self) -> None:
        cohort = CohortFactory()
        with time_machine.travel("2026-01-01 10:00", tick=False):
            stalled = GeneratedReportFactory(
                cohort=cohort, status=GeneratedReport.STATUS_RUNNING
            )

        with time_machine.travel("2026-01-01 10:11", tick=False):
            fresh = request_cohort_report(cohort, UserFactory())

        stalled.refresh_from_db()
        assert fresh is not None
        assert fresh.status == GeneratedReport.STATUS_PENDING
        assert (stalled.status, stalled.error_message) == (
            GeneratedReport.STATUS_FAILED,
            STALLED_MESSAGE,
        )
        assert stalled.finished_at is not None

    def test_a_report_inside_the_stall_window_still_blocks_a_new_one(self) -> None:
        cohort = CohortFactory()
        with time_machine.travel("2026-01-01 10:00", tick=False):
            GeneratedReportFactory(cohort=cohort, status=GeneratedReport.STATUS_PENDING)

        with time_machine.travel("2026-01-01 10:09", tick=False):
            result = request_cohort_report(cohort, UserFactory())

        assert result is None
        assert GeneratedReport.objects.filter(cohort=cohort).count() == 1

    def test_returns_none_when_the_insert_loses_the_race(self) -> None:
        cohort = CohortFactory()

        with patch.object(
            GeneratedReport.objects, "create", side_effect=IntegrityError
        ):
            result = request_cohort_report(cohort, UserFactory())

        assert result is None


class TestRequestCohortReportAuditEntry:
    def test_one_created_entry_names_the_cohort_the_requester_and_the_report(
        self,
    ) -> None:
        cohort = CohortFactory()
        user = UserFactory()

        report = request_cohort_report(cohort, user)

        assert report is not None
        entry = AuditLogEntry.objects.get(action="report.created")
        assert entry.actor == user
        assert entry.organisation == cohort.organisation
        assert entry.target_label == cohort.name
        assert entry.subjects[0] == subject_key(cohort)
        assert entry.details == {"report_id": str(report.pk)}

    def test_no_entry_while_a_report_is_in_flight(self) -> None:
        cohort = CohortFactory()
        GeneratedReportFactory(cohort=cohort, status=GeneratedReport.STATUS_RUNNING)

        request_cohort_report(cohort, UserFactory())

        assert not AuditLogEntry.objects.filter(action="report.created").exists()

    def test_no_entry_when_the_insert_loses_the_race(self) -> None:
        cohort = CohortFactory()

        with patch.object(
            GeneratedReport.objects, "create", side_effect=IntegrityError
        ):
            request_cohort_report(cohort, UserFactory())

        assert not AuditLogEntry.objects.filter(action="report.created").exists()

    def test_the_entry_rolls_back_with_the_row_when_the_transaction_fails(
        self,
    ) -> None:
        cohort = CohortFactory()

        with (
            patch(
                "freedom_ls.reports.services.record_entry", side_effect=IntegrityError
            ),
        ):
            result = request_cohort_report(cohort, UserFactory())

        assert result is None
        assert not GeneratedReport.objects.filter(cohort=cohort).exists()


class TestHasInflightReport:
    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (GeneratedReport.STATUS_PENDING, True),
            (GeneratedReport.STATUS_RUNNING, True),
            (GeneratedReport.STATUS_READY, False),
            (GeneratedReport.STATUS_FAILED, False),
        ],
    )
    def test_only_pending_and_running_count(self, status: str, expected: bool) -> None:
        cohort = CohortFactory()
        GeneratedReportFactory(cohort=cohort, status=status)

        assert has_inflight_report(cohort) is expected


class TestLatestCohortReports:
    def test_returns_the_in_flight_the_newest_ready_and_nothing_else(self) -> None:
        cohort = CohortFactory()
        with time_machine.travel("2026-01-01 10:00", tick=False):
            GeneratedReportFactory(cohort=cohort, status=GeneratedReport.STATUS_READY)
        with time_machine.travel("2026-01-02 10:00", tick=False):
            newest_ready = GeneratedReportFactory(
                cohort=cohort, status=GeneratedReport.STATUS_READY
            )
        with time_machine.travel("2026-01-03 10:00", tick=False):
            running = GeneratedReportFactory(
                cohort=cohort, status=GeneratedReport.STATUS_RUNNING
            )

        state = latest_cohort_reports(cohort)

        assert state.in_flight == running
        assert state.ready == newest_ready
        assert state.failed is None

    def test_a_failure_newer_than_the_ready_report_is_returned(self) -> None:
        cohort = CohortFactory()
        with time_machine.travel("2026-01-01 10:00", tick=False):
            GeneratedReportFactory(cohort=cohort, status=GeneratedReport.STATUS_READY)
        with time_machine.travel("2026-01-02 10:00", tick=False):
            failed = GeneratedReportFactory(
                cohort=cohort, status=GeneratedReport.STATUS_FAILED
            )

        assert latest_cohort_reports(cohort).failed == failed

    def test_a_failure_older_than_the_ready_report_is_dropped(self) -> None:
        cohort = CohortFactory()
        with time_machine.travel("2026-01-01 10:00", tick=False):
            GeneratedReportFactory(cohort=cohort, status=GeneratedReport.STATUS_FAILED)
        with time_machine.travel("2026-01-02 10:00", tick=False):
            GeneratedReportFactory(cohort=cohort, status=GeneratedReport.STATUS_READY)

        assert latest_cohort_reports(cohort).failed is None

    def test_a_failure_with_no_ready_report_is_returned(self) -> None:
        cohort = CohortFactory()
        failed = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_FAILED
        )

        assert latest_cohort_reports(cohort).failed == failed

    def test_another_cohorts_reports_are_ignored(self) -> None:
        GeneratedReportFactory(status=GeneratedReport.STATUS_READY)

        state = latest_cohort_reports(CohortFactory())

        assert (state.in_flight, state.ready, state.failed) == (None, None, None)

    def test_one_query_covers_all_three_and_the_requester_is_already_loaded(
        self, django_assert_max_num_queries
    ) -> None:
        cohort = CohortFactory()
        requester = UserFactory(first_name="Reta", last_name="Quester")
        GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY, requested_by=requester
        )

        with django_assert_max_num_queries(1):
            state = latest_cohort_reports(cohort)
            ready = state.ready

        assert ready is not None
        assert ready.requested_by is not None
        with django_assert_max_num_queries(0):
            assert ready.requested_by.display_name == "Reta Quester"


class TestRecentCohortReports:
    def test_returns_at_most_five_ready_reports_newest_first(self) -> None:
        cohort = CohortFactory()
        reports = [
            GeneratedReportFactory(
                cohort=cohort,
                status=GeneratedReport.STATUS_READY,
                finished_at=datetime(2026, 3, day, 9, 0, tzinfo=UTC),
            )
            for day in range(1, 8)
        ]
        GeneratedReportFactory(cohort=cohort, status=GeneratedReport.STATUS_FAILED)
        GeneratedReportFactory(cohort=cohort, status=GeneratedReport.STATUS_RUNNING)
        GeneratedReportFactory(status=GeneratedReport.STATUS_READY)

        recent = recent_cohort_reports(cohort)

        assert recent == list(reversed(reports))[:5]

    def test_the_limit_is_a_parameter(self) -> None:
        cohort = CohortFactory()
        for day in range(1, 4):
            GeneratedReportFactory(
                cohort=cohort,
                status=GeneratedReport.STATUS_READY,
                finished_at=datetime(2026, 3, day, 9, 0, tzinfo=UTC),
            )

        assert len(recent_cohort_reports(cohort, limit=2)) == 2

    def test_one_query_and_the_requester_is_already_loaded(
        self, django_assert_max_num_queries
    ) -> None:
        cohort = CohortFactory()
        requester = UserFactory(first_name="Reta", last_name="Quester")
        GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY, requested_by=requester
        )

        with django_assert_max_num_queries(1):
            (report,) = recent_cohort_reports(cohort)
        with django_assert_max_num_queries(0):
            assert report.requested_by is not None
            assert report.requested_by.display_name == "Reta Quester"


class TestReportFileResponse:
    def test_a_ready_report_streams_as_a_private_attachment(self) -> None:
        report = GeneratedReportFactory(
            cohort=CohortFactory(name="Alpha Group"),
            status=GeneratedReport.STATUS_READY,
        )
        report.file.save("r.pdf", ContentFile(b"%PDF-1.4 x"), save=True)

        response = report_file_response(report, UserFactory(), "educator_interface")

        assert response["Cache-Control"] == "private, no-store, must-revalidate"
        assert response["Content-Disposition"].endswith(
            '-alpha-group-progress-report.pdf"'
        )

    def test_a_non_latin_organisation_name_survives_in_the_filename(self) -> None:
        report = GeneratedReportFactory(
            cohort=CohortFactory(organisation=OrganisationFactory(name="Опора")),
            status=GeneratedReport.STATUS_READY,
        )
        report.file.save("r.pdf", ContentFile(b"%PDF-1.4 x"), save=True)

        response = report_file_response(report, UserFactory(), "educator_interface")

        content_disposition = response["Content-Disposition"]
        encoded_filename = content_disposition.split("filename*=utf-8''", 1)[1]
        assert "опора" in urllib.parse.unquote(encoded_filename)

    def test_a_slash_in_the_organisation_name_never_reaches_the_header(self) -> None:
        report = GeneratedReportFactory(
            cohort=CohortFactory(
                organisation=OrganisationFactory(name="Path/Slash Org")
            ),
            status=GeneratedReport.STATUS_READY,
        )
        report.file.save("r.pdf", ContentFile(b"%PDF-1.4 x"), save=True)

        response = report_file_response(report, UserFactory(), "educator_interface")

        assert "/" not in response["Content-Disposition"]

    def test_a_pending_report_is_a_404(self) -> None:
        report = GeneratedReportFactory(status=GeneratedReport.STATUS_PENDING)

        with pytest.raises(Http404):
            report_file_response(report, UserFactory(), "educator_interface")

    def test_a_ready_report_with_no_file_is_a_404(self) -> None:
        report = GeneratedReportFactory(status=GeneratedReport.STATUS_READY)

        with pytest.raises(Http404):
            report_file_response(report, UserFactory(), "educator_interface")


class TestReportFileResponseAuditEntry:
    def test_a_download_writes_one_exported_entry(self) -> None:
        cohort = CohortFactory()
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_READY
        )
        report.file.save("r.pdf", ContentFile(b"%PDF-1.4 x"), save=True)
        user = UserFactory()

        report_file_response(report, user, "educator_interface")

        entry = AuditLogEntry.objects.get(action="report.exported")
        assert entry.actor == user
        assert entry.organisation == cohort.organisation
        assert entry.target_label == cohort.name
        assert entry.subjects[0] == subject_key(cohort)
        assert entry.details == {
            "report_id": str(report.pk),
            "surface": "educator_interface",
        }

    def test_a_report_that_is_not_ready_writes_nothing(self) -> None:
        report = GeneratedReportFactory(status=GeneratedReport.STATUS_PENDING)

        with pytest.raises(Http404):
            report_file_response(report, UserFactory(), "educator_interface")

        assert not AuditLogEntry.objects.filter(action="report.exported").exists()

    def test_a_ready_report_whose_file_is_missing_writes_nothing(self) -> None:
        report = GeneratedReportFactory(status=GeneratedReport.STATUS_READY)
        report.file.name = "reports/gone.pdf"
        report.save()

        with pytest.raises(Http404):
            report_file_response(report, UserFactory(), "educator_interface")

        assert not AuditLogEntry.objects.filter(action="report.exported").exists()
