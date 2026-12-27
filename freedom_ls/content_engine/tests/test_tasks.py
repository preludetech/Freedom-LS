import re
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from unittest import mock

import pytest
import sentry_sdk
from dulwich.client import HTTPUnauthorized

from django.contrib.sites.models import Site
from django.db import transaction

from freedom_ls.content_base.schema import BaseBaseContentModel
from freedom_ls.content_engine.factories import (
    ContentOwnershipFactory,
    ContentRepoFactory,
    ContentRepoSaveFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.management.commands.content_save import (
    SaveCounts,
    save_committed_content,
    save_topic,
)
from freedom_ls.content_engine.models import (
    ContentOwnership,
    ContentRepo,
    ContentRepoSave,
    Topic,
)
from freedom_ls.content_engine.repo_clone import (
    ACCESS_REFUSED,
    NO_SUCH_CONTENT_PATH,
    UnexpectedCloneError,
)
from freedom_ls.content_engine.tasks import UNEXPECTED_MESSAGE, save_content_repo
from freedom_ls.site_aware_models.tests.site_context import drop_ambient_request
from freedom_ls.tests.git_repos import TOPIC_UUID, commit_all
from freedom_ls.tests.sentry_events import sentry_events

pytestmark = pytest.mark.django_db


@pytest.fixture
def clone_directories(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Each temporary directory made while the test runs, in order."""
    made: list[Path] = []
    real_directory = tempfile.TemporaryDirectory

    def recording_directory(*, prefix: str) -> tempfile.TemporaryDirectory[str]:
        directory = real_directory(prefix=prefix)
        made.append(Path(directory.name))
        return directory

    monkeypatch.setattr(
        "freedom_ls.content_engine.tasks.tempfile.TemporaryDirectory",
        recording_directory,
    )
    return made


def _start(content_repo: ContentRepo, **fields: object) -> ContentRepoSave:
    save: ContentRepoSave = ContentRepoSaveFactory(
        content_repo=content_repo,
        branch=content_repo.default_branch,
        **fields,
    )
    return save


def _owned_topics(content_repo: ContentRepo) -> list[str]:
    return [str(topic.pk) for topic in content_repo.live_rows(Topic)]


# transaction=True: the task reads the flag its on_commit callback sets.
@pytest.mark.django_db(transaction=True)
def test_save_content_repo_saves_the_content_and_records_and_announces_the_outcome(
    local_content_repo: tuple[ContentRepo, Path],
    finished_saves: list[ContentRepoSave],
    clone_directories: list[Path],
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
    assert (
        save.created_count,
        save.updated_count,
        save.retired_count,
        save.unretired_count,
    ) == (1, 0, 0, 0)
    assert _owned_topics(content_repo) == [TOPIC_UUID]
    assert ContentOwnership.objects.filter(content_repo=content_repo).count() == 1
    [finished] = finished_saves
    assert finished.pk == save.pk
    assert finished.status == ContentRepoSave.Status.SUCCEEDED
    assert finished.commit == save.commit
    assert finished.created_count == 1
    [directory] = clone_directories
    assert not directory.exists()


# transaction=True: the task reads the flag its on_commit callback sets.
@pytest.mark.django_db(transaction=True)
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


TOKEN = "ghp_secret-token-value"  # noqa: S105
OTHER_UUID = "10000000-0000-0000-0000-000000000002"


def _with_token(content_repo: ContentRepo) -> None:
    content_repo.token = TOKEN
    content_repo.save()


def _refuse_access(*args: object, **kwargs: object) -> None:
    password = kwargs.get("password")
    raise HTTPUnauthorized("Basic", f"https://x-access-token:{password}@host/repo.git")


def _commit_file(source: Path, name: str, text: str) -> None:
    (source / name).write_text(text)
    commit_all(source, f"add {name}")


def _failed_save(content_repo: ContentRepo) -> ContentRepoSave:
    save = _start(content_repo)
    save_content_repo(str(save.pk), content_repo.site_id)
    save.refresh_from_db()
    assert save.status == ContentRepoSave.Status.FAILED
    return save


def _assert_clean_message(message: str) -> None:
    assert tempfile.gettempdir() not in message
    assert "fls-content-repo-save-" not in message
    assert re.search(r"(^|\s)--[a-z]", message) is None
    assert TOKEN not in message


def _break_content_path(content_repo: ContentRepo, source: Path) -> str:
    content_repo.content_path = "missing"
    content_repo.save()
    return NO_SUCH_CONTENT_PATH.format(
        branch=content_repo.default_branch, content_path="missing"
    )


def _break_missing_uuid(content_repo: ContentRepo, source: Path) -> str:
    _commit_file(
        source, "loose.md", "---\ncontent_type: TOPIC\ntitle: Loose\n---\n\nB\n"
    )
    return "loose.md"


def _break_course_retire(content_repo: ContentRepo, source: Path) -> str:
    course = CourseFactory(title="Old course")
    ContentOwnershipFactory(content_object=course, content_repo=content_repo)
    return "Old course"


def _break_foreign_row(content_repo: ContentRepo, source: Path) -> str:
    topic = TopicFactory(id=TOPIC_UUID)
    ContentOwnershipFactory(
        content_object=topic, content_repo=ContentRepoFactory(name="Other repo")
    )
    return "Other repo"


def _break_invalid_content(content_repo: ContentRepo, source: Path) -> str:
    _commit_file(
        source,
        "bad.md",
        f"---\ncontent_type: TOPIC\nuuid: {OTHER_UUID}\n---\n\nNo title\n",
    )
    return "bad.md"


def _break_malformed_yaml(content_repo: ContentRepo, source: Path) -> str:
    _commit_file(source, "broken.md", "---\ntitle: [unclosed\n---\n\nB\n")
    return "broken.md"


FAILURES: dict[str, Callable[[ContentRepo, Path], str]] = {
    "missing content path": _break_content_path,
    "missing uuid": _break_missing_uuid,
    "course retire": _break_course_retire,
    "foreign row": _break_foreign_row,
    "invalid content": _break_invalid_content,
    "malformed yaml": _break_malformed_yaml,
}


@pytest.mark.parametrize("break_save", FAILURES.values(), ids=FAILURES.keys())
def test_an_expected_failure_closes_the_save_with_a_clean_message_and_saves_nothing(
    local_content_repo: tuple[ContentRepo, Path],
    clone_directories: list[Path],
    break_save: Callable[[ContentRepo, Path], str],
) -> None:
    # Arrange
    content_repo, source = local_content_repo
    expected = break_save(content_repo, source)
    before = _owned_topics(content_repo)
    # Act
    save = _failed_save(content_repo)
    # Assert
    assert expected in save.error_message
    _assert_clean_message(save.error_message)
    assert _owned_topics(content_repo) == before
    [directory] = clone_directories
    assert not directory.exists()


def test_refused_access_closes_the_save_without_leaking_the_token(
    local_content_repo: tuple[ContentRepo, Path], caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    _with_token(content_repo)
    before = _owned_topics(content_repo)
    # Act
    with (
        sentry_events() as events,
        mock.patch(
            "freedom_ls.content_engine.repo_clone.get_transport_and_path",
            side_effect=_refuse_access,
        ),
    ):
        save = _failed_save(content_repo)
    # Assert
    assert ACCESS_REFUSED in save.error_message
    _assert_clean_message(save.error_message)
    assert _owned_topics(content_repo) == before
    assert TOKEN not in caplog.text
    assert TOKEN not in repr(events)


def test_a_validation_failure_lists_every_problem_without_the_terminal_decoration(
    local_content_repo: tuple[ContentRepo, Path],
) -> None:
    # Arrange
    content_repo, source = local_content_repo
    _break_invalid_content(content_repo, source)
    _break_malformed_yaml(content_repo, source)
    # Act
    message = _failed_save(content_repo).error_message
    # Assert
    assert re.search(r"\b2\b", message)
    assert "bad.md" in message
    assert "broken.md" in message
    assert "❌" not in message
    assert re.search(r"^[=-]{3,}$", message, re.MULTILINE) is None


def _raise_keyerror(*args: object, **kwargs: object) -> None:
    password = kwargs.get("password")
    raise KeyError(password)


def test_an_unexpected_clone_error_closes_the_save_generically_without_the_token(
    local_content_repo: tuple[ContentRepo, Path], caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    _with_token(content_repo)
    save = _start(content_repo)
    # Act
    with (
        sentry_events() as events,
        mock.patch(
            "freedom_ls.content_engine.repo_clone.get_transport_and_path",
            side_effect=_raise_keyerror,
        ),
    ):
        with pytest.raises(UnexpectedCloneError) as raised:
            save_content_repo(str(save.pk), content_repo.site_id)
        sentry_sdk.capture_exception(raised.value)
    # Assert
    save.refresh_from_db()
    assert save.status == ContentRepoSave.Status.FAILED
    assert save.error_message == UNEXPECTED_MESSAGE
    assert TOKEN not in caplog.text
    assert events
    assert TOKEN not in repr(events)


def test_an_unexpected_error_after_rows_are_written_rolls_everything_back(
    local_content_repo: tuple[ContentRepo, Path],
    clone_directories: list[Path],
) -> None:
    # Arrange
    content_repo, source = local_content_repo
    _commit_file(
        source,
        "second.md",
        f"---\ncontent_type: TOPIC\ntitle: Second\nuuid: {OTHER_UUID}\n---\n\nB\n",
    )
    save = _start(content_repo)
    real = save_topic
    calls = {"count": 0}

    def explode_on_a_later_call(
        item: BaseBaseContentModel, site: Site, base_path: Path
    ) -> Topic:
        calls["count"] += 1
        if calls["count"] > 1:
            raise RuntimeError("boom")
        topic: Topic = real(item, site, base_path)
        return topic

    # Act
    with (
        mock.patch(
            "freedom_ls.content_engine.management.commands.content_save.save_topic",
            side_effect=explode_on_a_later_call,
        ),
        pytest.raises(RuntimeError),
    ):
        save_content_repo(str(save.pk), content_repo.site_id)
    # Assert
    save.refresh_from_db()
    assert save.status == ContentRepoSave.Status.FAILED
    assert save.error_message == UNEXPECTED_MESSAGE
    assert _owned_topics(content_repo) == []
    assert Topic.objects.count() == 0
    [directory] = clone_directories
    assert not directory.exists()


# transaction=True: the failing callback has to run at a real commit, inside the task.
@pytest.mark.django_db(transaction=True)
def test_an_error_after_the_content_committed_leaves_the_save_succeeded(
    local_content_repo: tuple[ContentRepo, Path],
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    save = _start(content_repo)

    def failing_callback() -> None:
        raise RuntimeError("callback failed")

    def save_then_register_a_failing_callback(
        paths: Sequence[str],
        site: Site,
        *,
        generate_uuids: bool,
        allow_course_retire: bool,
        content_repo: ContentRepo | None,
        display_root: Path | None,
    ) -> SaveCounts:
        counts = save_committed_content(
            paths,
            site,
            generate_uuids=generate_uuids,
            allow_course_retire=allow_course_retire,
            content_repo=content_repo,
            display_root=display_root,
        )
        transaction.on_commit(failing_callback)
        return counts

    # Act
    with (
        mock.patch(
            "freedom_ls.content_engine.tasks.save_committed_content",
            save_then_register_a_failing_callback,
        ),
        pytest.raises(RuntimeError, match="callback failed"),
    ):
        save_content_repo(str(save.pk), content_repo.site_id)
    # Assert
    save.refresh_from_db()
    assert save.status == ContentRepoSave.Status.SUCCEEDED
    assert save.created_count == 1
    assert _owned_topics(content_repo) == [TOPIC_UUID]


def test_a_failed_save_is_announced_once_with_its_outcome(
    local_content_repo: tuple[ContentRepo, Path], finished_saves: list[ContentRepoSave]
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    content_repo.default_branch = "no-such-branch"
    content_repo.save()
    save = _start(content_repo)
    # Act
    save_content_repo(str(save.pk), content_repo.site_id)
    # Assert
    [finished] = finished_saves
    assert finished.pk == save.pk
    assert finished.status == ContentRepoSave.Status.FAILED
    assert finished.error_message
    assert finished.error_message != UNEXPECTED_MESSAGE
