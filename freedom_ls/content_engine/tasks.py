"""Background task that clones a content repo's branch and saves it as that repo.

The task queue only serialises primitive arguments, so the task takes ids and
delegates to a plain function. A worker has no request, so every query here
filters on `site_id` and reads through `_base_manager`.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from django.tasks import task
from django.utils import timezone

from freedom_ls.content_engine.management.commands.content_save import (
    save_committed_content,
)
from freedom_ls.content_engine.models import ContentRepoSave
from freedom_ls.content_engine.repo_clone import SecretToken, clone_branch

Status = ContentRepoSave.Status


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
    with tempfile.TemporaryDirectory(prefix="fls-content-repo-save-") as tmp:
        token = SecretToken(repo.token) if repo.token else None
        clone = clone_branch(repo.clone_url, save.branch, token, Path(tmp) / "repo")
        _update_running(save_id, site_id, commit=clone.commit)
        counts = save_committed_content(
            [str(clone.path / repo.content_path)],
            repo.site,
            generate_uuids=False,
            allow_course_retire=save.allow_course_retire,
            content_repo=repo,
        )
    _update_running(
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
