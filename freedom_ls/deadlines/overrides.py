"""The services that set and clear deadline overrides. They run with no request (seed
commands and tests call them too), so they read through `_base_manager` and set `site` by
hand, and every lookup is scoped by the locked record or registration, which is already
resolved to one site."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import partial

from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError
from django.db import transaction

from freedom_ls.accounts.models import User
from freedom_ls.base.json_types import JSONValue
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.deadlines.actions import (
    DeadlineActionCode,
    DeadlineActionError,
    _check_current_run,
    _check_reason,
    _item_title,
    locked_record,
)
from freedom_ls.deadlines.models import (
    CohortDeadlineOverride,
    DeadlineKind,
    LearnerDeadlineOverride,
)
from freedom_ls.deadlines.queries import canonical_beneath
from freedom_ls.deadlines.resolver import DeadlineValue
from freedom_ls.learner_management.learner_actions import record_learner_entry
from freedom_ls.learner_management.models import CohortCourseRegistration
from freedom_ls.learner_management.utils import record_cohort_entry
from freedom_ls.learner_progress.models import CourseProgress

type OverrideModel = type[CohortDeadlineOverride] | type[LearnerDeadlineOverride]
type OverrideEntryWriter = Callable[[str, dict[str, JSONValue]], None]


def _apply_value(
    row: CohortDeadlineOverride | LearnerDeadlineOverride, value: DeadlineValue
) -> None:
    """Write `value` into the row's four columns."""
    row.kind = value.kind
    row.due_date = value.due_date if value.kind == DeadlineKind.FIXED else None
    row.due_time = value.due_time
    row.due_days_after_registration = value.due_days_after_registration


def _set_override(
    model: OverrideModel,
    lookup: Mapping[str, object],
    value: DeadlineValue,
    *,
    site: Site,
    actor: User,
    reason: str,
    write_entry: OverrideEntryWriter,
) -> bool:
    """Store `value` in the row `lookup` names, creating it when there is none. False,
    writing nothing, when the row already holds that value."""
    row = model._base_manager.filter(**lookup).first()
    before = row.value().canonical() if row else None
    row = row or model(site=site, **lookup)
    _apply_value(row, value)
    try:
        row.clean()
    except ValidationError as error:
        raise DeadlineActionError(
            " ".join(error.messages), code=DeadlineActionCode.INVALID_OVERRIDE
        ) from error
    after = value.canonical()
    if before == after:
        return False
    row.set_by = actor
    row.reason = reason
    row.replaced_value = canonical_beneath(row)
    row.save()
    write_entry(
        "deadline_override.changed" if before else "deadline_override.created",
        {"value_before": before, "value_after": after},
    )
    return True


def _clear_override(
    model: OverrideModel,
    lookup: Mapping[str, object],
    *,
    write_entry: OverrideEntryWriter,
) -> bool:
    """Delete the row so the value beneath applies. False when there is none."""
    row = model._base_manager.filter(**lookup).first()
    if row is None:
        return False
    before = row.value().canonical()
    row.delete()
    write_entry(
        "deadline_override.deleted", {"value_before": before, "value_after": None}
    )
    return True


def _learner_entry(
    record: CourseProgress,
    collection_item: ContentCollectionItem | None,
    actor: User,
    reason: str,
    code: str,
    values: dict[str, JSONValue],
) -> None:
    record_learner_entry(
        record.learner,
        code,
        actor,
        reason=reason,
        subjects=[record.course],
        details={
            "course": record.course.title,
            "collection_item": _item_title(collection_item),
            **values,
        },
    )


def set_learner_deadline_override(
    record: CourseProgress,
    collection_item: ContentCollectionItem | None,
    value: DeadlineValue,
    *,
    actor: User,
    reason: str = "",
) -> bool:
    """Make `value` the record's deadline for the item, or for the time limit when
    `collection_item` is None. False when the record already holds it."""
    with transaction.atomic():
        locked = locked_record(record)
        _check_current_run(locked)
        reason = _check_reason(reason)
        return _set_override(
            LearnerDeadlineOverride,
            {"course_progress": locked, "collection_item": collection_item},
            value,
            site=locked.site,
            actor=actor,
            reason=reason,
            write_entry=partial(_learner_entry, locked, collection_item, actor, reason),
        )


def clear_learner_deadline_override(
    record: CourseProgress,
    collection_item: ContentCollectionItem | None,
    *,
    actor: User,
    reason: str = "",
) -> bool:
    """Delete the record's override for the item, or the time limit, so the value beneath
    applies. False when there is none."""
    with transaction.atomic():
        locked = locked_record(record)
        _check_current_run(locked)
        reason = _check_reason(reason)
        return _clear_override(
            LearnerDeadlineOverride,
            {"course_progress": locked, "collection_item": collection_item},
            write_entry=partial(_learner_entry, locked, collection_item, actor, reason),
        )


def _cohort_entry(
    registration: CohortCourseRegistration,
    collection_item: ContentCollectionItem | None,
    actor: User,
    reason: str,
    code: str,
    values: dict[str, JSONValue],
) -> None:
    record_cohort_entry(
        registration.cohort,
        code,
        actor,
        reason=reason,
        details={
            "course": registration.course.title,
            "collection_item": _item_title(collection_item),
            **values,
        },
    )


def _locked_registration(
    registration: CohortCourseRegistration,
) -> CohortCourseRegistration:
    # Lock the registration alone, as `locked_record` does for a record.
    return (
        CohortCourseRegistration._base_manager.select_for_update(of=("self",))
        .select_related("cohort__organisation", "course", "site")
        .get(pk=registration.pk)
    )


def set_cohort_deadline_override(
    cohort_registration: CohortCourseRegistration,
    collection_item: ContentCollectionItem | None,
    value: DeadlineValue,
    *,
    actor: User,
    reason: str = "",
) -> bool:
    """Make `value` the cohort's deadline for the item, or for the time limit when
    `collection_item` is None. False when the cohort already holds it."""
    with transaction.atomic():
        locked = _locked_registration(cohort_registration)
        reason = _check_reason(reason)
        return _set_override(
            CohortDeadlineOverride,
            {"cohort_registration": locked, "collection_item": collection_item},
            value,
            site=locked.site,
            actor=actor,
            reason=reason,
            write_entry=partial(_cohort_entry, locked, collection_item, actor, reason),
        )


def clear_cohort_deadline_override(
    cohort_registration: CohortCourseRegistration,
    collection_item: ContentCollectionItem | None,
    *,
    actor: User,
    reason: str = "",
) -> bool:
    """Delete the cohort's override for the item, or the time limit, so the content
    default applies. False when there is none."""
    with transaction.atomic():
        locked = _locked_registration(cohort_registration)
        reason = _check_reason(reason)
        return _clear_override(
            CohortDeadlineOverride,
            {"cohort_registration": locked, "collection_item": collection_item},
            write_entry=partial(_cohort_entry, locked, collection_item, actor, reason),
        )
