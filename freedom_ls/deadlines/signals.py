"""Signal receivers for the deadlines app.

Connected by `DeadlinesConfig.ready()`. A receiver in a module nothing imports
is never connected, and fails silently rather than loudly.
"""

from __future__ import annotations

from collections import Counter

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.db.models import Exists, OuterRef
from django.dispatch import receiver

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem, Course, CoursePart
from freedom_ls.content_engine.moved_children import MovedChild
from freedom_ls.content_engine.signals import (
    collection_items_synced,
    part_placement_removed,
)
from freedom_ls.deadlines.models import (
    CohortCourseRegistrationDeadlineConfig,
    CohortDeadlineConfig,
    CohortDeadlineOverride,
    DeadlineConfigFields,
    DeadlineExtension,
    DeadlineReminder,
    LearnerCourseRegistrationDeadlineConfig,
    LearnerDeadlineOverride,
)
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.signals import registration_restarted
from freedom_ls.learner_progress.utils import ensure_course_progress_record


@receiver(collection_items_synced)
def carry_over_deadline_overrides(
    sender: type[ContentCollectionItem],
    site: Site,
    moved: list[MovedChild],
    **kwargs: object,
) -> None:
    """Move deadline override, extension and reminder rows from a moved child's stale
    collection item to the one the load wrote.

    A sync never removes the row a moved child left behind, so the overrides pointing at it
    would otherwise stop applying, and a reminder row left there would let the moved
    placement remind again for a deadline the learner was already told about. A registration
    or record that already has an override on the new row keeps it, and a reminder the new
    row already holds for the same due instant stays too; their rows on the stale item stay
    where they are rather than clash.
    """
    for move in moved:
        for model, clash_fields in _CARRIED_PARENTS:
            stale_rows = model._base_manager.filter(
                site=site, collection_item=move.stale
            )
            if clash_fields:
                stale_rows = stale_rows.exclude(
                    Exists(
                        model._base_manager.filter(
                            collection_item=move.new_row,
                            **{field: OuterRef(field) for field in clash_fields},
                        )
                    )
                )
            stale_rows.update(collection_item=move.new_row)


# Each model whose rows follow a moved child, with the fields that, together with the
# collection item, make one of its rows unique. A stale row stays behind only when a row
# with the same values in those fields is already on the new row, so the move cannot clash.
# An empty tuple means the model never clashes (stacked extensions), so every stale row
# moves.
_CARRIED_PARENTS: tuple[
    tuple[
        type[CohortDeadlineOverride]
        | type[LearnerDeadlineOverride]
        | type[DeadlineExtension]
        | type[DeadlineReminder],
        tuple[str, ...],
    ],
    ...,
] = (
    (CohortDeadlineOverride, ("cohort_registration",)),
    (LearnerDeadlineOverride, ("course_progress",)),
    (DeadlineExtension, ()),
    (DeadlineReminder, ("course_progress", "kind", "days_before", "due_at")),
)


@receiver(part_placement_removed, dispatch_uid="deadlines.part_placement_removed")
def delete_deadlines_on_removed_part_topics(
    sender: type[ContentCollectionItem],
    site: Site,
    course: Course,
    part: CoursePart,
    **kwargs: object,
) -> Counter[str]:
    """Delete the course's overrides and extensions on the topics of a part it no longer
    places. Returns the rows deleted per model label, for content_save's report.

    The placement's own rows went with it in the cascade, but the part's topic rows
    belong to the part and stay, so this course's deadlines on them would otherwise
    linger on reference material, which has no deadline. A topic row the course still
    reaches some other way keeps its deadlines, retired or not.
    """
    part_items = ContentCollectionItem._base_manager.filter(
        site=site,
        collection_type=ContentType.objects.get_for_model(CoursePart),
        collection_id=part.id,
    ).exclude(
        # A fresh instance: Course memoizes its tree, and the caller's may predate the
        # removal.
        id__in=[
            item.id
            for item in Course._base_manager.get(
                pk=course.pk
            ).viewable_collection_items(include_retired=True)
        ]
    )
    deleted: Counter[str] = Counter()
    for rows in (
        CohortDeadlineOverride._base_manager.filter(
            site=site, cohort_registration__course=course
        ),
        LearnerDeadlineOverride._base_manager.filter(
            site=site, course_progress__course=course
        ),
        DeadlineExtension._base_manager.filter(
            site=site, course_progress__course=course
        ),
    ):
        _, per_model = rows.filter(collection_item__in=part_items).delete()
        deleted.update(per_model)
    return deleted


def _config_values(row: DeadlineConfigFields | None) -> dict[str, object]:
    if row is None:
        return {}
    return {
        field.name: getattr(row, field.name)
        for field in DeadlineConfigFields._meta.concrete_fields
    }


def _effective_cohort_config(
    cohort_registration: CohortCourseRegistration,
) -> dict[str, object]:
    """The cohort's config values with the registration's layered over them, field by
    field. A field the registration leaves at its default (inherit or empty) takes the
    cohort's value, as the resolver reads it."""
    cohort_row = CohortDeadlineConfig._base_manager.filter(
        cohort_id=cohort_registration.cohort_id
    ).first()
    registration_row = CohortCourseRegistrationDeadlineConfig._base_manager.filter(
        cohort_registration=cohort_registration
    ).first()
    values = _config_values(cohort_row)
    for field in DeadlineConfigFields._meta.concrete_fields:
        value = getattr(registration_row, field.name, field.get_default())
        if value != field.get_default():
            values[field.name] = value
    return values


@receiver(registration_restarted, dispatch_uid="deadlines.registration_restarted")
def carry_deadline_config_on_restart(
    sender: type[Learner],
    learner: Learner,
    previous_registration: LearnerCourseRegistration | CohortCourseRegistration,
    registration: LearnerCourseRegistration,
    actor: User,
    **kwargs: object,
) -> None:
    """Give the restart registration the deadline config the earlier run resolved to, and
    turn a cohort's deadline overrides into the learner's own.

    The new run's relative deadlines count from its own start, so the same number of
    days gives the learner a fresh clock; an absolute date stays as it was. Copying the
    values means a later edit to the cohort's config does not reach a learner who has
    restarted. Pauses, extensions and the earlier learner overrides stay on the earlier
    run.
    """
    record = ensure_course_progress_record(learner, registration.course, registration)
    if isinstance(previous_registration, LearnerCourseRegistration):
        source = LearnerCourseRegistrationDeadlineConfig._base_manager.filter(
            learner_registration=previous_registration
        ).first()
        values = _config_values(source)
    else:
        values = _effective_cohort_config(previous_registration)
        for override in CohortDeadlineOverride._base_manager.filter(
            cohort_registration=previous_registration
        ):
            LearnerDeadlineOverride._base_manager.update_or_create(
                course_progress=record,
                collection_item=override.collection_item,
                defaults={
                    "site": record.site,
                    "kind": override.kind,
                    "due_date": override.due_date,
                    "due_time": override.due_time,
                    "due_days_after_registration": override.due_days_after_registration,
                    "replaced_value": override.replaced_value,
                    "set_by": actor,
                    "reason": override.reason,
                },
            )
    if values:
        LearnerCourseRegistrationDeadlineConfig._base_manager.update_or_create(
            learner_registration=registration,
            defaults={"site": registration.site, **values},
        )
