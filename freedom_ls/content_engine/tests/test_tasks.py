import json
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
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.comms.models import Notification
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
from freedom_ls.content_engine.repo_clone import UnexpectedCloneError
from freedom_ls.content_engine.tasks import UNEXPECTED_MESSAGE, save_content_repo
from freedom_ls.tests.git_repos import TOPIC_UUID, commit_all
from freedom_ls.tests.sentry_events import sentry_events
from freedom_ls.tests.site_context import drop_ambient_request

pytestmark = pytest.mark.django_db(transaction=True)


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


def _break_access(content_repo: ContentRepo, source: Path) -> str:
    _with_token(content_repo)
    patcher = mock.patch(
        "freedom_ls.content_engine.repo_clone.get_transport_and_path",
        side_effect=_refuse_access,
    )
    patcher.start()
    return "The git host refused access or has no such repo."


def _break_content_path(content_repo: ContentRepo, source: Path) -> str:
    content_repo.content_path = "missing"
    content_repo.save()
    return "has no folder “missing”."


def _break_missing_uuid(content_repo: ContentRepo, source: Path) -> str:
    _commit_file(
        source, "loose.md", "---\ncontent_type: TOPIC\ntitle: Loose\n---\n\nB\n"
    )
    return "1 file has no uuid:"


def _break_course_retire(content_repo: ContentRepo, source: Path) -> str:
    course = CourseFactory(title="Old course")
    ContentOwnershipFactory(content_object=course, content_repo=content_repo)
    return "would retire 1 course that is not on it:"


def _break_foreign_row(content_repo: ContentRepo, source: Path) -> str:
    topic = TopicFactory(id=TOPIC_UUID)
    ContentOwnershipFactory(content_object=topic, content_repo=ContentRepoFactory())
    return "owned by"


def _break_invalid_content(content_repo: ContentRepo, source: Path) -> str:
    _commit_file(
        source,
        "bad.md",
        f"---\ncontent_type: TOPIC\nuuid: {OTHER_UUID}\n---\n\nNo title\n",
    )
    return "bad.md"


def _break_malformed_yaml(content_repo: ContentRepo, source: Path) -> str:
    _commit_file(source, "broken.md", "---\ntitle: [unclosed\n---\n\nB\n")
    return ""


FAILURES: dict[str, Callable[[ContentRepo, Path], str]] = {
    "refused access": _break_access,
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
    break_save: Callable[[ContentRepo, Path], str],
) -> None:
    # Arrange
    content_repo, source = local_content_repo
    expected = break_save(content_repo, source)
    before = _owned_topics(content_repo)
    # Act
    try:
        save = _failed_save(content_repo)
    finally:
        mock.patch.stopall()
    # Assert
    assert expected in save.error_message
    assert save.error_message != ""
    _assert_clean_message(save.error_message)
    assert _owned_topics(content_repo) == before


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
    assert "Validation failed: 2 problems:\n\nValidation failed in" in message
    assert "bad.md" in message
    assert "broken.md" in message
    assert "❌" not in message
    assert re.search(r"^[=-]{3,}$", message, re.MULTILINE) is None


def _raise_keyerror(*args: object, **kwargs: object) -> None:
    password = kwargs.get("password")
    raise KeyError(password)


@pytest.mark.parametrize(
    "side_effect", [_refuse_access, _raise_keyerror], ids=["expected", "unexpected"]
)
def test_the_token_never_reaches_the_message_the_log_or_error_reporting(
    local_content_repo: tuple[ContentRepo, Path],
    caplog: pytest.LogCaptureFixture,
    side_effect: Callable[..., None],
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
            side_effect=side_effect,
        ),
    ):
        try:
            save_content_repo(str(save.pk), content_repo.site_id)
        except Exception as error:
            sentry_sdk.capture_exception(error)
    # Assert
    save.refresh_from_db()
    assert save.status == ContentRepoSave.Status.FAILED
    assert TOKEN not in save.error_message
    assert TOKEN not in caplog.text
    assert TOKEN not in repr(events)


def test_an_unexpected_clone_error_closes_the_save_generically_and_propagates(
    local_content_repo: tuple[ContentRepo, Path],
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    save = _start(content_repo)
    # Act
    with (
        mock.patch(
            "freedom_ls.content_engine.repo_clone.get_transport_and_path",
            side_effect=_raise_keyerror,
        ),
        pytest.raises(UnexpectedCloneError),
    ):
        save_content_repo(str(save.pk), content_repo.site_id)
    # Assert
    save.refresh_from_db()
    assert save.status == ContentRepoSave.Status.FAILED
    assert save.error_message == UNEXPECTED_MESSAGE


def test_an_unexpected_error_after_rows_are_written_rolls_everything_back(
    local_content_repo: tuple[ContentRepo, Path],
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


@pytest.mark.parametrize("outcome", ["success", "expected", "unexpected"])
def test_the_clone_directory_is_gone_however_the_save_ends(
    local_content_repo: tuple[ContentRepo, Path], tmp_path: Path, outcome: str
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    if outcome == "expected":
        content_repo.content_path = "missing"
        content_repo.save()
    seen: list[Path] = []
    real_directory = tempfile.TemporaryDirectory

    def recording_directory(*, prefix: str) -> tempfile.TemporaryDirectory[str]:
        directory = real_directory(prefix=prefix)
        seen.append(Path(directory.name))
        return directory

    save = _start(content_repo)
    patches = [
        mock.patch(
            "freedom_ls.content_engine.tasks.tempfile.TemporaryDirectory",
            recording_directory,
        )
    ]
    if outcome == "unexpected":
        patches.append(
            mock.patch(
                "freedom_ls.content_engine.tasks.save_committed_content",
                side_effect=RuntimeError("boom"),
            )
        )
    # Act
    with patches[0]:
        if outcome == "unexpected":
            with patches[1], pytest.raises(RuntimeError):
                save_content_repo(str(save.pk), content_repo.site_id)
        else:
            save_content_repo(str(save.pk), content_repo.site_id)
    # Assert
    assert len(seen) == 1
    assert not seen[0].exists()


def _entries_and_notifications(
    save: ContentRepoSave,
) -> tuple[list[AuditLogEntry], list[Notification]]:
    entries = list(AuditLogEntry.unscoped.filter(action="content_repo_save.completed"))
    notifications = list(Notification._base_manager.filter(user=save.requested_by))
    return entries, notifications


def test_a_succeeded_save_is_audited_and_notifies_the_person_who_started_it(
    local_content_repo: tuple[ContentRepo, Path],
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    user = UserFactory()
    save = _start(content_repo, requested_by=user)
    # Act
    save_content_repo(str(save.pk), content_repo.site_id)
    # Assert
    save.refresh_from_db()
    entries, notifications = _entries_and_notifications(save)
    assert len(entries) == 1
    entry = entries[0]
    assert entry.actor == user
    assert entry.target_object_id == str(content_repo.pk)
    assert entry.details["outcome"] == "succeeded"
    assert entry.details["branch"] == save.branch
    assert entry.details["commit"] == save.commit
    assert entry.details["created_count"] == save.created_count
    assert len(notifications) == 1
    assert notifications[0].category == "content_repo_save.finished"
    assert notifications[0].url == reverse(
        "admin:freedom_ls_content_engine_contentrepo_change", args=[content_repo.pk]
    )
    assert "was saved" in notifications[0].data["summary"]


def test_a_failed_save_is_audited_and_notifies_without_the_error_text(
    local_content_repo: tuple[ContentRepo, Path],
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    user = UserFactory()
    content_repo.default_branch = "no-such-branch"
    content_repo.save()
    save = _start(content_repo, requested_by=user)
    # Act
    save_content_repo(str(save.pk), content_repo.site_id)
    # Assert
    save.refresh_from_db()
    assert save.status == ContentRepoSave.Status.FAILED
    assert save.error_message
    entries, notifications = _entries_and_notifications(save)
    assert len(entries) == 1
    assert entries[0].details["outcome"] == "failed"
    assert save.error_message not in json.dumps(entries[0].details)
    assert len(notifications) == 1
    assert "failed" in notifications[0].data["summary"]
    assert save.error_message not in notifications[0].data["summary"]


def test_a_save_with_no_requester_is_audited_and_raises_no_notification(
    local_content_repo: tuple[ContentRepo, Path],
) -> None:
    # Arrange
    content_repo, _ = local_content_repo
    save = _start(content_repo, requested_by=None)
    # Act
    save_content_repo(str(save.pk), content_repo.site_id)
    # Assert
    assert (
        AuditLogEntry.unscoped.filter(action="content_repo_save.completed").count() == 1
    )
    assert Notification._base_manager.count() == 0
