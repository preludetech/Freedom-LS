"""Starting and listing saves of a content repo's branch."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from django.contrib.sites.models import Site
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.tasks import default_task_backend
from django.utils import timezone

from freedom_ls.audit_log.types import JSONValue
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.comms.notify import raise_notification
from freedom_ls.content_engine.config import config
from freedom_ls.content_engine.models import ContentRepo, ContentRepoSave
from freedom_ls.content_engine.tasks import _save_content_repo_task

if TYPE_CHECKING:
    from freedom_ls.accounts.models import User

IN_FLIGHT_STATUSES = (ContentRepoSave.Status.PENDING, ContentRepoSave.Status.RUNNING)

STALLED_MESSAGE = (
    "This save did not finish. Its content may or may not have been saved. Save again."
)


def _stall_cutoff(now: datetime) -> datetime:
    return now - timedelta(
        seconds=config.HOUSEKEEPING_ORPHANED_CONTENT_REPO_SAVE_MAX_AGE_SECONDS
    )


def _stalled_filter(now: datetime) -> Q:
    cutoff = _stall_cutoff(now)
    return Q(status=ContentRepoSave.Status.RUNNING, started_at__lt=cutoff) | Q(
        status=ContentRepoSave.Status.PENDING, requested_at__lt=cutoff
    )


def is_stalled(save: ContentRepoSave, now: datetime) -> bool:
    """Whether the save has been in flight longer than the stall limit."""
    cutoff = _stall_cutoff(now)
    if save.status == ContentRepoSave.Status.RUNNING:
        return save.started_at is not None and save.started_at < cutoff
    if save.status == ContentRepoSave.Status.PENDING:
        return save.requested_at < cutoff
    return False


def close_stalled_saves(
    now: datetime, site: Site | None = None
) -> list[ContentRepoSave]:
    """Close stalled saves as failed, on one site or every site.

    The task's own finally cannot run when the worker is killed, and a pending
    row whose task was lost is never claimed; either would block every save on
    the site through the in-flight constraint.
    """
    candidates = ContentRepoSave._base_manager.filter(_stalled_filter(now))
    if site is not None:
        candidates = candidates.filter(site=site)
    closed: list[ContentRepoSave] = []
    for save in candidates.select_related("content_repo", "requested_by"):
        # Re-checked in the update, so a save that finished meanwhile is left alone.
        updated = ContentRepoSave._base_manager.filter(
            _stalled_filter(now), pk=save.pk
        ).update(
            status=ContentRepoSave.Status.FAILED,
            error_message=STALLED_MESSAGE,
            finished_at=now,
        )
        if updated:
            closed.append(save)
            on_save_finished(
                ContentRepoSave._base_manager.select_related(
                    "content_repo", "requested_by"
                ).get(pk=save.pk)
            )
    return closed


def _save_details(save: ContentRepoSave) -> dict[str, JSONValue]:
    """What the audit entry keeps. The error text is left out: it can quote the
    clone source."""
    return {
        "save_id": str(save.pk),
        "outcome": save.status,
        "branch": save.branch,
        "commit": save.commit,
        "allow_course_retire": save.allow_course_retire,
        "created_count": save.created_count,
        "updated_count": save.updated_count,
        "retired_count": save.retired_count,
        "unretired_count": save.unretired_count,
    }


def _notification_summary(save: ContentRepoSave) -> str:
    """Reads on its own for someone who was not on the page when the save ended."""
    name = save.content_repo.name
    if save.status == ContentRepoSave.Status.SUCCEEDED:
        return (
            f"{name}: {save.branch} was saved. {save.created_count} created, "
            f"{save.updated_count} updated, {save.retired_count} retired, "
            f"{save.unretired_count} un-retired."
        )
    return (
        f"{name}: the save of {save.branch} failed. "
        "The repo's page in the admin shows why."
    )


def on_save_finished(save: ContentRepoSave) -> None:
    """Audit and notify once per finished save.

    The person who started it is notified even though they are the actor: a
    save can outlast their visit to the page.
    """
    record_entry(
        action="content_repo_save.completed",
        actor=save.requested_by,
        target=save.content_repo,
        target_label=save.content_repo.name,
        organisation=None,
        details=_save_details(save),
    )
    if save.requested_by is not None:
        raise_notification(
            user=save.requested_by,
            category="content_repo_save.finished",
            target=save,
            site_id=save.site_id,
            data={"summary": _notification_summary(save)},
        )


def start_content_repo_save(
    content_repo: ContentRepo,
    branch: str,
    *,
    allow_course_retire: bool,
    requested_by: User | None,
) -> ContentRepoSave | None:
    """Start a save of the branch in the background.

    Returns None, creating nothing, while another save is in flight on the site.
    """
    close_stalled_saves(timezone.now(), site=content_repo.site)
    try:
        with transaction.atomic():
            return _create_and_enqueue(
                content_repo,
                branch,
                allow_course_retire=allow_course_retire,
                requested_by=requested_by,
            )
    except IntegrityError:
        return None


def in_flight_save(site: Site) -> ContentRepoSave | None:
    """The pending or running save on the site, if any.

    Read through the base manager because the API calls this with no request.
    """
    return (
        ContentRepoSave._base_manager.filter(site=site, status__in=IN_FLIGHT_STATUSES)
        .select_related("content_repo")
        .first()
    )


def _create_and_enqueue(
    content_repo: ContentRepo,
    branch: str,
    *,
    allow_course_retire: bool,
    requested_by: User | None,
) -> ContentRepoSave:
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
