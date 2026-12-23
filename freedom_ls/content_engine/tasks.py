"""Background task that clones a content repo's branch and saves it as that repo.

The task queue only serialises primitive arguments, so the task takes ids and
delegates to a plain function. A worker has no request, so every query here
filters on `site_id` and reads through `_base_manager`.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import yaml

from django.core.exceptions import ValidationError
from django.core.management.base import CommandError
from django.db import transaction
from django.tasks import task
from django.utils import timezone

from freedom_ls.content_engine.management.commands.content_save import (
    SaveCounts,
    SaveRefusal,
    relativize_paths,
    save_committed_content,
)
from freedom_ls.content_engine.models import ContentRepoSave
from freedom_ls.content_engine.repo_clone import (
    CloneError,
    SecretToken,
    clone_branch,
)
from freedom_ls.content_engine.validate import without_terminal_decoration

Status = ContentRepoSave.Status

EXPECTED_FAILURES = (
    CloneError,
    CommandError,
    ValueError,
    ValidationError,
    yaml.YAMLError,
)
UNEXPECTED_MESSAGE = (
    "The save stopped because of an unexpected error, so nothing was saved. "
    "Save again, and tell your developer if it happens again."
)


@task()
def _save_content_repo_task(save_id: str, site_id: int) -> None:
    save_content_repo(save_id, site_id)


def save_content_repo(save_id: str, site_id: int) -> None:
    """Clone the save's branch and save it as the save's content repo."""
    # Claiming by status means a save closed as stalled, or claimed by another
    # worker, never runs.
    claimed = ContentRepoSave._base_manager.filter(
        pk=save_id, site_id=site_id, status=Status.PENDING
    ).update(status=Status.RUNNING, started_at=timezone.now())
    if not claimed:
        return
    save = ContentRepoSave._base_manager.select_related(
        "content_repo", "content_repo__site"
    ).get(pk=save_id, site_id=site_id)
    repo = save.content_repo
    committed = False
    counts: SaveCounts | None = None
    failure_message = UNEXPECTED_MESSAGE
    root: Path | None = None

    def _mark_committed() -> None:
        nonlocal committed
        committed = True

    try:
        with tempfile.TemporaryDirectory(prefix="fls-content-repo-save-") as tmp:
            token = SecretToken(repo.token) if repo.token else None
            root = Path(tmp) / "repo"
            clone = clone_branch(
                repo.clone_url, save.branch, token, root, repo.content_path
            )
            _update_running(save_id, site_id, commit=clone.commit)
            with transaction.atomic():
                # Registered first, so it runs before any callback the save
                # registers can raise.
                transaction.on_commit(_mark_committed)
                counts = save_committed_content(
                    [str(clone.path / repo.content_path)],
                    repo.site,
                    generate_uuids=False,
                    allow_course_retire=save.allow_course_retire,
                    content_repo=repo,
                    display_root=clone.path,
                )
    except EXPECTED_FAILURES as error:
        if committed:
            raise  # the content is saved; the finally block records the success
        failure_message = _admin_message(error, root)
    finally:
        # The except above is deliberately narrow: anything else reaches here with
        # the generic message and propagates to the worker's error reporting
        # after this write.
        if committed and counts is not None:
            written = _record_succeeded(save_id, site_id, counts)
        else:
            written = _update_running(
                save_id,
                site_id,
                status=Status.FAILED,
                error_message=failure_message,
                finished_at=timezone.now(),
            )
        # Nothing was written when the save was closed as stalled meanwhile, and
        # that close already audited and notified.
        if written:
            _announce_finished(save_id, site_id)


def _admin_message(error: Exception, root: Path | None) -> str:
    """The text staff read for an expected failure, with no temporary path in it."""
    if isinstance(error, SaveRefusal):
        return without_terminal_decoration(error.admin_message)
    if isinstance(error, CloneError) or root is None:
        return str(error)
    return without_terminal_decoration(relativize_paths(str(error), root))


def _announce_finished(save_id: str, site_id: int) -> None:
    # Imported here because content_repo_saves imports this module for the task.
    from freedom_ls.content_engine.content_repo_saves import on_save_finished

    on_save_finished(
        ContentRepoSave._base_manager.select_related(
            "content_repo", "requested_by"
        ).get(pk=save_id, site_id=site_id)
    )


def _record_succeeded(save_id: str, site_id: int, counts: SaveCounts) -> int:
    return _update_running(
        save_id,
        site_id,
        status=Status.SUCCEEDED,
        finished_at=timezone.now(),
        created_count=counts.created,
        updated_count=counts.updated,
        retired_count=counts.retired,
        unretired_count=counts.unretired,
    )


def _update_running(save_id: str, site_id: int, **fields: object) -> int:
    """Write to the save only while it is still running, so a save already closed as
    stalled is not reopened."""
    return ContentRepoSave._base_manager.filter(
        pk=save_id, site_id=site_id, status=Status.RUNNING
    ).update(**fields)
