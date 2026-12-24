"""Audits content repo saves and notifies the people who started them.

The content engine sends signals and knows neither the audit log nor the
notifications. Connected by `ContentEngineIntegrationConfig.ready()`. A receiver
in a module nothing imports is never connected, and fails silently rather than
loudly.
"""

from __future__ import annotations

from django.dispatch import receiver

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.writer import record_entry
from freedom_ls.base.json_types import JSONValue
from freedom_ls.comms.notify import mark_notifications_read, raise_notification
from freedom_ls.content_engine.models import ContentRepoSave
from freedom_ls.content_engine.signals import (
    content_repo_save_finished,
    content_repo_save_outcome_seen,
)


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


@receiver(
    content_repo_save_finished,
    dispatch_uid="content_engine_integration.content_repo_save_finished",
)
def audit_and_notify_finished_save(
    sender: object, save: ContentRepoSave, **kwargs: object
) -> None:
    """Audit the save and notify the person who started it.

    They are notified even though they are the actor: a save can outlast their
    visit to the page.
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


@receiver(
    content_repo_save_outcome_seen,
    dispatch_uid="content_engine_integration.content_repo_save_outcome_seen",
)
def mark_requesters_notification_read(
    sender: object, save: ContentRepoSave, user: User, **kwargs: object
) -> None:
    """Seeing a save's outcome is what the notification about it was for."""
    if save.requested_by_id == user.pk:
        mark_notifications_read(user=user, target=save, site_id=save.site_id)
