"""Tests for the functions that change an application's state."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

import pytest
import time_machine

from django.contrib.sites.models import Site
from django.utils import timezone

from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.writer import subject_key
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.course_applications"):
    pytest.skip("course_applications not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.course_applications.exceptions import (
    ApplicationStateError,
    RejectionMessageError,
    UnclaimedApplicationError,
)
from freedom_ls.course_applications.factories import CourseApplicationFactory
from freedom_ls.course_applications.models import (
    REJECTION_MESSAGE_MAX_LENGTH,
    CourseApplication,
)
from freedom_ls.course_applications.transitions import (
    approve_application,
    reject_application,
    withdraw_application,
)

from .helpers import (
    APPLICATION_IN_STATE,
    TRANSITION_CALLS,
    TRANSITION_RESULTS,
    run_in_parallel_threads,
)

State = CourseApplication.State

_ALLOWED_PAIRS = [
    ("submit_application", "draft"),
    ("withdraw_application", "draft"),
    ("withdraw_application", "submitted"),
    ("approve_application", "submitted"),
    ("reject_application", "submitted"),
]
# Approving and rejecting are the decisions the audit log records.
_AUDIT_ENTRIES_WRITTEN = {
    "submit_application": 0,
    "withdraw_application": 0,
    "approve_application": 1,
    "reject_application": 1,
}
_REFUSED_PAIRS = [
    (function, state)
    for function in TRANSITION_CALLS
    for state in APPLICATION_IN_STATE
    if (function, state) not in _ALLOWED_PAIRS
]


def _pair_id(pair: tuple[str, str]) -> str:
    return f"{pair[0].removesuffix('_application')}-from-{pair[1]}"


@pytest.mark.django_db(transaction=True)
def test_withdraw_racing_withdraws_succeed_exactly_once(
    mock_site_context: Site,
) -> None:
    """transaction=True so each thread's own connection sees the other's commit."""
    application = CourseApplicationFactory()

    outcomes = run_in_parallel_threads(
        mock_site_context,
        lambda: withdraw_application(CourseApplication.objects.get(pk=application.pk)),
        count=2,
    )

    failures = [o for o in outcomes if o is not None]
    assert len(failures) == 1
    assert isinstance(failures[0], ApplicationStateError)


@pytest.mark.django_db
class TestEveryTransition:
    @pytest.mark.parametrize(("function", "state"), _ALLOWED_PAIRS, ids=_pair_id)
    def test_an_allowed_move_writes_state_and_timestamps(
        self, mock_site_context: Site, function: str, state: str
    ) -> None:
        application = CourseApplicationFactory(**APPLICATION_IN_STATE[state])
        new_state, stamp_field = TRANSITION_RESULTS[function]

        with time_machine.travel("2026-03-01 10:00:00+00:00", tick=False):
            returned = TRANSITION_CALLS[function](application)
            moved_at = timezone.now()

        stored = CourseApplication.objects.get(pk=application.pk)
        assert returned is application
        assert (application.state, stored.state) == (new_state, new_state)
        assert getattr(application, stamp_field) == moved_at
        assert getattr(stored, stamp_field) == moved_at
        assert stored.updated_at == moved_at
        assert AuditLogEntry.objects.count() == _AUDIT_ENTRIES_WRITTEN[function]

    @pytest.mark.parametrize(("function", "state"), _REFUSED_PAIRS, ids=_pair_id)
    def test_a_refused_move_raises_and_leaves_row_and_audit_log_untouched(
        self, mock_site_context: Site, function: str, state: str
    ) -> None:
        application = CourseApplicationFactory(
            course=CourseFactory(), **APPLICATION_IN_STATE[state]
        )
        before = CourseApplication.objects.get(pk=application.pk)
        _, stamp_field = TRANSITION_RESULTS[function]

        with pytest.raises(ApplicationStateError) as raised:
            TRANSITION_CALLS[function](application)

        after = CourseApplication.objects.get(pk=application.pk)
        assert raised.value.current_state == state
        assert after.state == before.state
        assert getattr(after, stamp_field) == getattr(before, stamp_field)
        assert after.updated_at == before.updated_at
        assert not AuditLogEntry.objects.exists()


@pytest.mark.django_db
class TestApproveApplication:
    def test_approve_of_an_unclaimed_application_raises_and_writes_nothing(
        self, mock_site_context: Site
    ) -> None:
        application = CourseApplicationFactory(anonymous=True)
        before = CourseApplication.objects.get(pk=application.pk)

        with pytest.raises(UnclaimedApplicationError):
            approve_application(application, actor=UserFactory())

        after = CourseApplication.objects.get(pk=application.pk)
        assert after.state == State.SUBMITTED
        assert after.updated_at == before.updated_at
        assert not AuditLogEntry.objects.exists()


@pytest.mark.django_db
class TestRejectApplication:
    def test_reject_of_an_unclaimed_application_succeeds_and_keeps_it_unclaimed(
        self, mock_site_context: Site
    ) -> None:
        application = CourseApplicationFactory(anonymous=True)

        reject_application(application, actor=UserFactory(), message="Not this time.")

        application.refresh_from_db()
        assert application.state == State.REJECTED
        assert application.user_id is None
        assert AuditLogEntry.objects.get().subjects == [
            subject_key(application),
            subject_key(application.course),
        ]

    @pytest.mark.parametrize(
        "message",
        ["   ", "x" * (REJECTION_MESSAGE_MAX_LENGTH + 1)],
        ids=["blank", "too-long"],
    )
    def test_reject_with_an_unusable_message_raises_and_writes_nothing(
        self, mock_site_context: Site, message: str
    ) -> None:
        application = CourseApplicationFactory()
        before = CourseApplication.objects.get(pk=application.pk)

        with pytest.raises(RejectionMessageError):
            reject_application(application, actor=UserFactory(), message=message)

        after = CourseApplication.objects.get(pk=application.pk)
        assert after.state == State.SUBMITTED
        assert after.updated_at == before.updated_at
        assert not AuditLogEntry.objects.exists()

    def test_reject_accepts_a_message_of_exactly_the_cap_once_stripped(
        self, mock_site_context: Site
    ) -> None:
        application = CourseApplicationFactory()
        message = "x" * REJECTION_MESSAGE_MAX_LENGTH

        reject_application(application, actor=UserFactory(), message=f"  {message}  ")

        application.refresh_from_db()
        assert application.state == State.REJECTED
        assert application.rejection_message == message


@pytest.mark.django_db
class TestDecisionAudit:
    @pytest.mark.parametrize(
        ("decide", "action", "to", "to_label"),
        [
            (approve_application, "application.approved", "approved", "Approved"),
            (
                partial(reject_application, message="Secret reviewer wording"),
                "application.rejected",
                "rejected",
                "Declined",
            ),
        ],
        ids=["approve", "reject"],
    )
    def test_a_decision_writes_one_entry_naming_the_move_and_the_reviewer(
        self,
        mock_site_context: Site,
        decide: Callable[..., CourseApplication],
        action: str,
        to: str,
        to_label: str,
    ) -> None:
        reviewer = UserFactory()
        applicant = UserFactory(first_name="Zelda", last_name="Zebra")
        application = CourseApplicationFactory(user=applicant)

        decide(application, actor=reviewer)

        entry = AuditLogEntry.objects.get()
        assert entry.action == action
        assert entry.actor == reviewer
        assert entry.details == {
            "from": "submitted",
            "to": to,
            "from_label": "Waiting for review",
            "to_label": to_label,
        }
        assert entry.organisation == application.organisation
        assert entry.subjects == [
            subject_key(application),
            subject_key(application.course),
            subject_key(applicant),
        ]
        text = f"{entry.target_label} {entry.details} {entry.reason}".lower()
        assert applicant.email.lower() not in text
        assert "zelda" not in text
        assert "secret reviewer wording" not in text
