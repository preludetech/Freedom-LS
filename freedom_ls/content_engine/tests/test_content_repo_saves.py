from collections.abc import Callable
from contextlib import AbstractContextManager
from unittest.mock import patch

import pytest

from freedom_ls.content_engine.content_repo_saves import start_content_repo_save
from freedom_ls.content_engine.factories import ContentRepoFactory
from freedom_ls.content_engine.models import ContentRepoSave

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
    backend.enqueue.assert_called_once()
    assert backend.enqueue.call_args.kwargs["args"] == [
        str(save.pk),
        content_repo.site_id,
    ]
