import json
import re
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import timedelta

import pytest

from django.contrib.contenttypes.models import ContentType
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.content_repo_saves import close_stalled_saves
from freedom_ls.content_engine.factories import (
    ContentRepoFactory,
    ContentRepoSaveFactory,
)
from freedom_ls.content_engine.models import ContentRepo, ContentRepoSave
from freedom_ls.content_engine.signals import content_repo_save_finished

pytestmark = pytest.mark.django_db

type CaptureOnCommit = Callable[..., AbstractContextManager[list[Callable[[], None]]]]

ERROR = "The branch no-such-branch was not found."


def _finish(save: ContentRepoSave, capture_on_commit: CaptureOnCommit) -> None:
    # A notification is created when the transaction commits.
    with capture_on_commit(execute=True):
        content_repo_save_finished.send(sender=ContentRepoSave, save=save)


def _entries() -> list[AuditLogEntry]:
    return list(AuditLogEntry.unscoped.filter(action="content_repo_save.completed"))


def _repo_page_url(repo: ContentRepo) -> str:
    return reverse("admin:freedom_ls_content_engine_contentrepo_change", args=[repo.pk])


def test_a_succeeded_save_is_audited_and_notifies_the_person_who_started_it(
    mock_site_context, django_capture_on_commit_callbacks: CaptureOnCommit
) -> None:
    # Arrange
    user = UserFactory()
    save = ContentRepoSaveFactory(
        status=ContentRepoSave.Status.SUCCEEDED,
        requested_by=user,
        commit="4f2a9c1" + "0" * 33,
        created_count=2,
        updated_count=37,
        retired_count=1,
        unretired_count=0,
    )
    # Act
    _finish(save, django_capture_on_commit_callbacks)
    # Assert
    [entry] = _entries()
    assert entry.actor == user
    assert entry.target_object_id == str(save.content_repo_id)
    assert entry.details == {
        "save_id": str(save.pk),
        "outcome": "succeeded",
        "branch": save.branch,
        "commit": save.commit,
        "allow_course_retire": save.allow_course_retire,
        "created_count": 2,
        "updated_count": 37,
        "retired_count": 1,
        "unretired_count": 0,
    }
    assert save.branch in entry.description
    assert "4f2a9c1" in entry.description
    assert save.commit not in entry.description
    assert re.findall(r"\b\d+\b", entry.description) == ["2", "37", "1", "0"]
    notification = Notification._base_manager.get(user=user)
    assert notification.category == "content_repo_save.finished"
    assert notification.url == _repo_page_url(save.content_repo)
    summary = notification.data["summary"]
    assert save.content_repo.name in summary
    assert save.branch in summary
    counts = summary.replace(save.content_repo.name, "")
    assert re.findall(r"\b\d+\b", counts) == ["2", "37", "1", "0"]


def test_a_failed_save_is_audited_and_notifies_without_the_error_text(
    mock_site_context, django_capture_on_commit_callbacks: CaptureOnCommit
) -> None:
    # Arrange
    user = UserFactory()
    save = ContentRepoSaveFactory(
        status=ContentRepoSave.Status.FAILED, requested_by=user, error_message=ERROR
    )
    # Act
    _finish(save, django_capture_on_commit_callbacks)
    # Assert
    [entry] = _entries()
    assert entry.details["outcome"] == "failed"
    assert "Failed" in entry.description
    assert save.branch in entry.description
    assert ERROR not in json.dumps(entry.details)
    notification = Notification._base_manager.get(user=user)
    assert "failed" in notification.data["summary"]
    assert ERROR not in notification.data["summary"]


def test_a_save_with_no_requester_is_audited_and_raises_no_notification(
    mock_site_context, django_capture_on_commit_callbacks: CaptureOnCommit
) -> None:
    # Arrange
    save = ContentRepoSaveFactory(
        status=ContentRepoSave.Status.SUCCEEDED, requested_by=None
    )
    # Act
    _finish(save, django_capture_on_commit_callbacks)
    # Assert
    assert len(_entries()) == 1
    assert Notification._base_manager.count() == 0


def test_a_save_closed_as_stalled_is_audited_and_notifies_its_requester(
    mock_site_context, django_capture_on_commit_callbacks: CaptureOnCommit
) -> None:
    # Arrange
    user = UserFactory()
    ContentRepoSaveFactory(
        status=ContentRepoSave.Status.RUNNING,
        started_at=timezone.now() - timedelta(hours=2),
        requested_by=user,
    )
    # Act
    with django_capture_on_commit_callbacks(execute=True):
        close_stalled_saves(timezone.now())
    # Assert
    [entry] = _entries()
    assert entry.actor == user
    assert entry.details["outcome"] == "failed"
    assert Notification._base_manager.filter(user=user).count() == 1


def _unread_notification(save: ContentRepoSave, user: User) -> Notification:
    notification: Notification = Notification._base_manager.create(
        user=user,
        site_id=save.site_id,
        category="content_repo_save.finished",
        content_type=ContentType.objects.get_for_model(save),
        object_id=str(save.pk),
        data={"summary": "Done."},
    )
    return notification


def _open_saves_list(client: Client, repo: ContentRepo) -> None:
    client.get(
        reverse("admin:freedom_ls_content_engine_contentrepo_saves", args=[repo.pk])
    )


def test_the_requester_seeing_the_outcome_marks_their_notification_read(
    mock_site_context, logged_in_client: Callable[..., Client]
) -> None:
    # Arrange
    user = UserFactory(superuser=True)
    repo = ContentRepoFactory()
    save = ContentRepoSaveFactory(
        content_repo=repo, status=ContentRepoSave.Status.SUCCEEDED, requested_by=user
    )
    notification = _unread_notification(save, user)
    # Act
    _open_saves_list(logged_in_client(user), repo)
    # Assert
    notification.refresh_from_db()
    assert notification.read_at is not None


def test_another_staff_member_seeing_the_outcome_leaves_the_notification_unread(
    mock_site_context, logged_in_client: Callable[..., Client]
) -> None:
    # Arrange
    starter = UserFactory(superuser=True)
    viewer = UserFactory(superuser=True)
    repo = ContentRepoFactory()
    save = ContentRepoSaveFactory(
        content_repo=repo, status=ContentRepoSave.Status.FAILED, requested_by=starter
    )
    notification = _unread_notification(save, starter)
    # Act
    _open_saves_list(logged_in_client(viewer), repo)
    # Assert
    notification.refresh_from_db()
    assert notification.read_at is None
