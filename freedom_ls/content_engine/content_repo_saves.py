"""Starting and listing saves of a content repo's branch."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db import transaction
from django.tasks import default_task_backend

from freedom_ls.content_engine.models import ContentRepo, ContentRepoSave
from freedom_ls.content_engine.tasks import _save_content_repo_task

if TYPE_CHECKING:
    from freedom_ls.accounts.models import User

IN_FLIGHT_STATUSES = (ContentRepoSave.Status.PENDING, ContentRepoSave.Status.RUNNING)


def start_content_repo_save(
    content_repo: ContentRepo,
    branch: str,
    *,
    allow_course_retire: bool,
    requested_by: User | None,
) -> ContentRepoSave:
    """Start a save of the branch in the background."""
    with transaction.atomic():
        save: ContentRepoSave = ContentRepoSave.objects.create(
            content_repo=content_repo,
            # Explicit, not thread-local-derived: this must equal the value the
            # enqueued task filters every one of its queries on, and the API calls
            # this with no request. A deliberate exception to "site_id is never set
            # by hand".
            site_id=content_repo.site_id,
            branch=branch,
            allow_course_retire=allow_course_retire,
            requested_by=requested_by,
        )
        transaction.on_commit(
            lambda: default_task_backend.enqueue(
                _save_content_repo_task,
                args=[str(save.pk), content_repo.site_id],
                kwargs={},
            )
        )
    return save
