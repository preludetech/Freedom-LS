from collections.abc import Iterator
from pathlib import Path
from unittest import mock

import pytest
from dulwich.repo import Repo

from freedom_ls.base.tests.page_link_fixtures import stand_in_pages
from freedom_ls.content_engine.factories import ContentRepoFactory
from freedom_ls.content_engine.models import ContentRepo, ContentRepoSave
from freedom_ls.content_engine.signals import content_repo_save_finished
from freedom_ls.content_engine.tests.fixtures import article_with_image
from freedom_ls.site_aware_models.tests.site_context import (
    mock_site_context,
    site_aware_request,
)
from freedom_ls.tests.git_repos import committed_content_repo

__all__ = ["committed_content_repo", "local_content_repo", "stand_in_pages"]


@pytest.fixture
def local_content_repo(
    mock_site_context,  # noqa: F811
    committed_content_repo: Path,
) -> Iterator[tuple[ContentRepo, Path]]:
    """A `ContentRepo` whose clone URL is a local repo, and that repo's directory.

    The clone module refuses anything but a public https host, so its source
    check is a no-op here. The directory lets a test commit more files and add branches.
    """
    with Repo(str(committed_content_repo)) as source:
        branch = source.refs.follow(b"HEAD")[0][-1].removeprefix(b"refs/heads/")
    content_repo = ContentRepoFactory(
        clone_url=str(committed_content_repo), default_branch=branch.decode()
    )
    with mock.patch(
        "freedom_ls.content_engine.repo_clone.refuse_unsafe_source",
        return_value=None,
    ):
        yield content_repo, committed_content_repo


@pytest.fixture
def finished_saves() -> Iterator[list[ContentRepoSave]]:
    """The save each `content_repo_save_finished` signal carried, in order."""
    saves: list[ContentRepoSave] = []

    def record(sender: object, save: ContentRepoSave, **kwargs: object) -> None:
        saves.append(save)

    content_repo_save_finished.connect(record)
    yield saves
    content_repo_save_finished.disconnect(record)
