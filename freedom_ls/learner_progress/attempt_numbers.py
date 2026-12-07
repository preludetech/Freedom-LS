"""Attempt numbering: a completed sitting's place among its form's sittings."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from freedom_ls.form_engine.models import FormProgress
from freedom_ls.learner_progress.models import CourseFormAttempt


def attempt_numbers(chronological_ids: Sequence[UUID]) -> dict[UUID, int]:
    """Each sitting's attempt number: its 1-based place among the completed
    sittings of one form under one course progress record, given oldest
    first."""
    return {pk: number for number, pk in enumerate(chronological_ids, start=1)}


def attempt_number_of(
    sitting: FormProgress, course_progress_id: UUID | None = None
) -> int | None:
    """The number the Courses tab shows for this sitting, or None when it
    has no course form attempt or is not completed.

    A caller that already holds the sitting's course progress id passes it, so
    the course form attempt is not looked up again.
    """
    if course_progress_id is None:
        course_progress_id = course_progress_id_of(sitting)
    if course_progress_id is None:
        return None
    return attempt_numbers(completed_sitting_ids(sitting, course_progress_id)).get(
        sitting.pk
    )


def course_progress_id_of(sitting: FormProgress) -> UUID | None:
    """The course progress record `sitting` is a form attempt under, if any."""
    return (
        CourseFormAttempt.objects.filter(form_progress=sitting)
        .values_list("course_progress_id", flat=True)
        .first()
    )


def completed_sitting_ids(
    sitting: FormProgress, course_progress_id: UUID
) -> list[UUID]:
    """The pks of the completed sittings of `sitting`'s form under
    `course_progress_id`, oldest first.

    The order is the one `fold_form_progress_rows` leaves each learner's
    completed attempts in, so every caller numbers sittings alike.
    """
    return list(
        FormProgress.objects.filter(
            course_attempt__course_progress_id=course_progress_id,
            form_id=sitting.form_id,
            completed_time__isnull=False,
        )
        .order_by("completed_time", "start_time", "pk")
        .values_list("pk", flat=True)
    )


def completed_sitting_ids_of(sitting: FormProgress) -> list[UUID]:
    """The pks of the completed sittings of `sitting`'s form under its course
    progress record, oldest first, or [] when it has no course form attempt."""
    course_progress_id = course_progress_id_of(sitting)
    if course_progress_id is None:
        return []
    return completed_sitting_ids(sitting, course_progress_id)
