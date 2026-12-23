from pathlib import Path

import pytest

from freedom_ls.content_engine.factories import ContentRepoSaveFactory
from freedom_ls.content_engine.models import (
    ContentOwnership,
    ContentRepo,
    ContentRepoSave,
    Topic,
)
from freedom_ls.content_engine.tasks import save_content_repo
from freedom_ls.tests.git_repos import TOPIC_UUID
from freedom_ls.tests.site_context import drop_ambient_request

pytestmark = pytest.mark.django_db


def _start(content_repo: ContentRepo, **fields: object) -> ContentRepoSave:
    save: ContentRepoSave = ContentRepoSaveFactory(
        content_repo=content_repo,
        branch=content_repo.default_branch,
        **fields,
    )
    return save


def _owned_topics(content_repo: ContentRepo) -> list[str]:
    return [str(topic.pk) for topic in content_repo.live_rows(Topic)]


def test_save_content_repo_saves_the_content_and_records_the_outcome(
    local_content_repo: tuple[ContentRepo, Path],
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    save = _start(content_repo)
    # Act
    save_content_repo(str(save.pk), content_repo.site_id)
    # Assert
    save.refresh_from_db()
    assert save.status == ContentRepoSave.Status.SUCCEEDED
    assert len(save.commit) == 40
    assert save.started_at is not None
    assert save.finished_at is not None
    assert _owned_topics(content_repo) == [TOPIC_UUID]
    assert ContentOwnership.objects.filter(content_repo=content_repo).count() == 1


def test_save_content_repo_runs_without_a_request(
    local_content_repo: tuple[ContentRepo, Path],
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    save = _start(content_repo)
    drop_ambient_request()
    # Act
    save_content_repo(str(save.pk), content_repo.site_id)
    # Assert
    save.refresh_from_db()
    assert save.status == ContentRepoSave.Status.SUCCEEDED
    assert _owned_topics(content_repo) == [TOPIC_UUID]


@pytest.mark.parametrize(
    "status", [ContentRepoSave.Status.RUNNING, ContentRepoSave.Status.FAILED]
)
def test_save_content_repo_ignores_a_save_that_is_not_pending(
    local_content_repo: tuple[ContentRepo, Path], status: ContentRepoSave.Status
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    save = _start(content_repo, status=status)
    # Act
    save_content_repo(str(save.pk), content_repo.site_id)
    # Assert
    save.refresh_from_db()
    assert save.status == status
    assert _owned_topics(content_repo) == []


def test_save_content_repo_records_what_the_save_changed(
    local_content_repo: tuple[ContentRepo, Path],
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    save = _start(content_repo)
    # Act
    save_content_repo(str(save.pk), content_repo.site_id)
    # Assert
    save.refresh_from_db()
    assert (
        save.created_count,
        save.updated_count,
        save.retired_count,
        save.unretired_count,
    ) == (1, 0, 0, 0)
