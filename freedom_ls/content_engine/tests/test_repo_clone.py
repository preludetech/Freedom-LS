from pathlib import Path

import pytest
from dulwich.repo import Repo

from freedom_ls.content_engine.models import ContentRepo
from freedom_ls.content_engine.repo_clone import SecretToken, clone_branch


@pytest.mark.django_db
def test_clone_branch_gives_the_files_and_commit_of_the_branch(
    local_content_repo: tuple[ContentRepo, Path], tmp_path: Path
) -> None:
    # Arrange
    content_repo, source_dir = local_content_repo
    with Repo(str(source_dir)) as source:
        expected_commit = source.head().decode("ascii")
    # Act
    clone = clone_branch(
        content_repo.clone_url, content_repo.default_branch, None, tmp_path / "clone"
    )
    # Assert
    assert clone.commit == expected_commit
    assert (clone.path / "topic.md").read_text() == (
        source_dir / "topic.md"
    ).read_text()


def test_secret_token_hides_its_value_in_repr_and_str() -> None:
    # Arrange
    token = SecretToken("s3cret-value")
    # Act / Assert
    assert "s3cret-value" not in repr(token)
    assert "s3cret-value" not in str(token)
    assert token.reveal() == "s3cret-value"
