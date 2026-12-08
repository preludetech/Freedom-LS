"""Status badges: an `is_active` flag, a retired row, a learner's status and the
version of a question a sitting answered."""

from __future__ import annotations

from datetime import datetime

from panel_framework.views import StatusBadge

from freedom_ls.form_engine.models import FormQuestion
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_management.queries import LearnerStatus, learner_status

__all__ = [
    "_LEARNER_STATUS_TONES",
    "active_status_badge",
    "inactive_badge",
    "learner_status_badge",
    "question_version_badge",
    "retired_badge",
]


def active_status_badge(is_active: bool) -> StatusBadge:
    """The badge for an `is_active` flag, shown by `<c-panel-status-badge>`."""
    if is_active:
        return StatusBadge("success", "Active")
    return StatusBadge("muted", "Inactive")


def inactive_badge(is_active: bool) -> StatusBadge | None:
    """A page header's badge for an `is_active` flag: Active is the default
    state and shows nothing, so only Inactive is drawn."""
    if is_active:
        return None
    return StatusBadge("muted", "Inactive")


def retired_badge(retired_at: datetime | None) -> StatusBadge | None:
    """The badge for a retired content row. A live row shows nothing."""
    if retired_at is None:
        return None
    return StatusBadge("muted", "Retired")


_LEARNER_STATUS_TONES: dict[LearnerStatus, str] = {
    LearnerStatus.ACTIVE: "success",
    LearnerStatus.PENDING: "info",
    LearnerStatus.INACTIVE: "muted",
}


def learner_status_badge(learner: Learner) -> StatusBadge:
    """The badge for a learner's status: Active, Pending or Inactive."""
    status = learner_status(learner)
    return StatusBadge(_LEARNER_STATUS_TONES[status], status.label)


def question_version_badge(
    question: FormQuestion, latest_number: int | None
) -> StatusBadge:
    """The badge for the version of `question` a sitting answered.
    `latest_number` is the number of the question's newest version, or None
    when it has no version.

    Retired is checked first: a withdrawn question is withdrawn whichever
    version was answered. Every tone is neutral or a warning, because none
    of these states is a fault.
    """
    version = question.pinned_version
    name = "Version not recorded" if version is None else f"Version {version.number}"
    if question.is_retired:
        return StatusBadge("muted", f"{name} · Retired")
    if version is None:
        return StatusBadge("muted", name)
    if latest_number is not None and version.number < latest_number:
        return StatusBadge(
            "warning", f"{name} · Superseded (latest is {latest_number})"
        )
    return StatusBadge("success", f"{name} · Current")
