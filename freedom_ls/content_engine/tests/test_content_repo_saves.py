import json
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest

from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.content_repo_saves import (
    STALLED_MESSAGE,
    close_stalled_saves,
    in_flight_save,
    is_stalled,
    on_save_finished,
    start_content_repo_save,
)
from freedom_ls.content_engine.factories import (
    ContentRepoFactory,
    ContentRepoSaveFactory,
)
from freedom_ls.content_engine.models import ContentRepoSave
from freedom_ls.tests.factories import SiteFactory

pytestmark = pytest.mark.django_db

type CaptureOnCommit = Callable[..., AbstractContextManager[list[Callable[[], None]]]]


def test_start_creates_a_pending_save_with_the_repos_site(mock_site_context) -> None:
    # Arrange
    content_repo = ContentRepoFactory()
    # Act
    save = start_content_repo_save(
        content_repo, "main", allow_course_retire=True, requested_by=None
    )
    # Assert
    assert save is not None
    assert save.status == ContentRepoSave.Status.PENDING
    assert save.site_id == content_repo.site_id
    assert (save.branch, save.allow_course_retire) == ("main", True)


def test_start_enqueues_the_task_once_the_transaction_commits(
    mock_site_context, django_capture_on_commit_callbacks: CaptureOnCommit
) -> None:
    # Arrange
    content_repo = ContentRepoFactory()
    # Act
    with (
        patch(
            "freedom_ls.content_engine.content_repo_saves.default_task_backend"
        ) as backend,
        django_capture_on_commit_callbacks(execute=True),
    ):
        save = start_content_repo_save(
            content_repo, "main", allow_course_retire=False, requested_by=None
        )
    # Assert
    assert save is not None
    backend.enqueue.assert_called_once()
    assert backend.enqueue.call_args.kwargs["args"] == [
        str(save.pk),
        content_repo.site_id,
    ]


def test_a_second_start_on_the_site_returns_none_for_the_same_repo(
    mock_site_context,
) -> None:
    # Arrange
    content_repo = ContentRepoFactory()
    with patch("freedom_ls.content_engine.content_repo_saves.default_task_backend"):
        first = start_content_repo_save(
            content_repo, "main", allow_course_retire=False, requested_by=None
        )
        # Act
        second = start_content_repo_save(
            content_repo, "main", allow_course_retire=False, requested_by=None
        )
    # Assert
    assert first is not None
    assert second is None
    assert ContentRepoSave.objects.count() == 1


def test_a_second_start_on_the_site_returns_none_for_another_repo(
    mock_site_context,
) -> None:
    # Arrange
    with patch("freedom_ls.content_engine.content_repo_saves.default_task_backend"):
        start_content_repo_save(
            ContentRepoFactory(), "main", allow_course_retire=False, requested_by=None
        )
        # Act
        second = start_content_repo_save(
            ContentRepoFactory(), "main", allow_course_retire=False, requested_by=None
        )
    # Assert
    assert second is None
    assert ContentRepoSave.objects.count() == 1


def test_a_start_on_another_site_is_allowed(mock_site_context) -> None:
    # Arrange
    other_repo = ContentRepoFactory(site=SiteFactory())
    with patch("freedom_ls.content_engine.content_repo_saves.default_task_backend"):
        start_content_repo_save(
            ContentRepoFactory(), "main", allow_course_retire=False, requested_by=None
        )
        # Act
        second = start_content_repo_save(
            other_repo, "main", allow_course_retire=False, requested_by=None
        )
    # Assert
    assert second is not None


def test_in_flight_save_names_the_running_save_and_ignores_finished_ones(
    mock_site_context,
) -> None:
    # Arrange
    finished = ContentRepoSaveFactory(status=ContentRepoSave.Status.SUCCEEDED)
    running = ContentRepoSaveFactory(status=ContentRepoSave.Status.RUNNING)
    # Act / Assert
    assert in_flight_save(running.site) == running
    running.status = ContentRepoSave.Status.FAILED
    running.save()
    assert in_flight_save(finished.site) is None


def _age(save: ContentRepoSave, **fields: datetime) -> None:
    ContentRepoSave._base_manager.filter(pk=save.pk).update(**fields)


@pytest.mark.parametrize(
    ("status", "field"),
    [
        (ContentRepoSave.Status.RUNNING, "started_at"),
        (ContentRepoSave.Status.PENDING, "requested_at"),
    ],
)
def test_a_stalled_save_does_not_block_a_new_one_and_is_closed(
    mock_site_context, status: ContentRepoSave.Status, field: str
) -> None:
    # Arrange
    content_repo = ContentRepoFactory()
    stalled = ContentRepoSaveFactory(content_repo=content_repo, status=status)
    _age(stalled, **{field: timezone.now() - timedelta(hours=2)})
    # Act
    save = start_content_repo_save(
        content_repo, "main", allow_course_retire=False, requested_by=None
    )
    # Assert
    assert save is not None
    stalled.refresh_from_db()
    assert stalled.status == ContentRepoSave.Status.FAILED
    assert stalled.error_message == STALLED_MESSAGE
    assert stalled.finished_at is not None


def test_a_fresh_in_flight_save_still_blocks_a_new_one(mock_site_context) -> None:
    # Arrange
    content_repo = ContentRepoFactory()
    fresh = ContentRepoSaveFactory(
        content_repo=content_repo,
        status=ContentRepoSave.Status.RUNNING,
        started_at=timezone.now(),
    )
    # Act
    save = start_content_repo_save(
        content_repo, "main", allow_course_retire=False, requested_by=None
    )
    # Assert
    assert save is None
    fresh.refresh_from_db()
    assert fresh.status == ContentRepoSave.Status.RUNNING


def test_is_stalled_follows_the_age_of_the_in_flight_save() -> None:
    # Arrange
    now = timezone.now()
    old = now - timedelta(hours=2)
    Status = ContentRepoSave.Status
    running_old = ContentRepoSave(status=Status.RUNNING, started_at=old)
    running_new = ContentRepoSave(status=Status.RUNNING, started_at=now)
    pending_old = ContentRepoSave(status=Status.PENDING, requested_at=old)
    failed_old = ContentRepoSave(status=Status.FAILED, requested_at=old)
    # Act / Assert
    assert is_stalled(running_old, now)
    assert not is_stalled(running_new, now)
    assert is_stalled(pending_old, now)
    assert not is_stalled(failed_old, now)


def test_close_stalled_saves_can_cover_every_site(mock_site_context) -> None:
    # Arrange
    other_site = SiteFactory()
    stalled = ContentRepoSaveFactory(
        status=ContentRepoSave.Status.RUNNING,
        started_at=timezone.now() - timedelta(hours=2),
    )
    # Act
    closed_here = close_stalled_saves(timezone.now(), site=other_site)
    closed_all = close_stalled_saves(timezone.now())
    # Assert
    assert closed_here == []
    assert [save.pk for save in closed_all] == [stalled.pk]


def test_a_stalled_save_closed_by_a_new_start_is_audited_and_notifies_its_requester(
    mock_site_context, django_capture_on_commit_callbacks
) -> None:
    # Arrange
    user = UserFactory()
    content_repo = ContentRepoFactory()
    stalled = ContentRepoSaveFactory(
        content_repo=content_repo,
        status=ContentRepoSave.Status.RUNNING,
        requested_by=user,
    )
    _age(stalled, started_at=timezone.now() - timedelta(hours=2))
    # Act
    with django_capture_on_commit_callbacks(execute=True):
        close_stalled_saves(timezone.now())
    # Assert
    entry = AuditLogEntry.unscoped.get(action="content_repo_save.completed")
    assert entry.actor == user
    assert entry.details["outcome"] == "failed"
    assert STALLED_MESSAGE not in json.dumps(entry.details)
    notification = Notification._base_manager.get(user=user)
    assert notification.category == "content_repo_save.finished"
    assert notification.url == reverse(
        "admin:freedom_ls_content_engine_contentrepo_change", args=[content_repo.pk]
    )
    assert STALLED_MESSAGE not in notification.data["summary"]


def test_describing_a_completed_save_reads_the_outcome(mock_site_context) -> None:
    # Arrange
    save = ContentRepoSaveFactory(
        status=ContentRepoSave.Status.SUCCEEDED,
        commit="4f2a9c1" + "0" * 33,
        created_count=2,
        updated_count=37,
        retired_count=1,
        unretired_count=0,
    )
    failed = ContentRepoSaveFactory(status=ContentRepoSave.Status.FAILED)
    # Act
    on_save_finished(save)
    on_save_finished(failed)
    # Assert
    entries = {
        e.details["save_id"]: e.description
        for e in AuditLogEntry.unscoped.filter(action="content_repo_save.completed")
    }
    assert entries[str(save.pk)] == (
        "Succeeded: main at 4f2a9c1. 2 created, 37 updated, 1 retired, 0 un-retired."
    )
    assert entries[str(failed.pk)] == "Failed: main."
