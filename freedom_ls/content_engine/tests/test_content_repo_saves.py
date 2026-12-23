from collections.abc import Callable
from contextlib import AbstractContextManager
from unittest.mock import patch

import pytest

from freedom_ls.content_engine.content_repo_saves import (
    in_flight_save,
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
