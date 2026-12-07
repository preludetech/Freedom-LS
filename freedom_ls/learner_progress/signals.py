"""Signal receivers for the learner_progress app.

Connected by `LearnerProgressConfig.ready()`. A receiver in a module nothing imports
is never connected, and fails silently rather than loudly.

`TopicProgress` completion is recalculated off `post_save`, naming its sender
explicitly — a new concrete `CourseItemProgress` subclass does not inherit the
behaviour the way it would from a `save()` override, it needs its own `@receiver`
line here. Form completions arrive instead on `form_attempt_completed`, which
`form_engine` sends for every attempt, course-bound or not. Deleting a completed
`TopicProgress` or a `CourseFormAttempt` recalculates off `post_delete`, after the
deleting transaction commits.
"""

from __future__ import annotations

from typing import cast
from uuid import UUID

from django.contrib.sites.models import Site
from django.db import transaction
from django.db.models import Case, Value, When
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem, Course, CoursePart
from freedom_ls.content_engine.signals import (
    course_retirement_changed,
    part_placement_removed,
)
from freedom_ls.form_engine.enums import CompletionReason
from freedom_ls.form_engine.models import FormProgress
from freedom_ls.form_engine.signals import (
    form_attempt_completed,
    form_attempt_moderated,
)
from freedom_ls.learner_management.learner_actions import restart_payload
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
    RunStartReason,
)
from freedom_ls.learner_management.signals import (
    cohort_membership_moved,
    registration_restarted,
)
from freedom_ls.learner_management.utils import (
    fire_webhook_event_on_commit,
    learner_webhook_payload,
)
from freedom_ls.learner_progress.models import (
    CourseFormAttempt,
    CourseItemProgress,
    CourseProgress,
    TopicProgress,
)
from freedom_ls.learner_progress.queries import (
    completed_collection_item_ids,
    earlier_run_expression,
    is_earlier_run,
)
from freedom_ls.learner_progress.utils import (
    calculate_course_progress_percentage,
    completable_items,
    ensure_course_progress_record,
    ensure_course_progress_records_for_cohort_registration,
    plan_progress_carry,
)


def recalculate_progress_percentage(
    record: CourseProgress, *, include_earlier_run: bool = False
) -> None:
    """Rewrite one record's stored percentage from its own completion rows.

    The escape hatch for code that writes completions without a transition to
    fire — see `recalculate_course_progress_on_save`.

    One conditional update, not a save: `last_accessed_time` is written by the
    player, so a background recalculation must not look like a visit, and no
    receiver listens on CourseProgress saves.

    `include_earlier_run` recalculates a run a restart has closed too, for a
    change to what the learner achieved in that run.
    """
    # A run a restart has closed keeps the percentage it ended on: it records
    # what the learner achieved, and a content change must not move it.
    if not include_earlier_run and is_earlier_run(record):
        return
    new_percentage = calculate_course_progress_percentage(
        record.course, completed_collection_item_ids(record)
    )
    # Compared in the database, not against the instance: a caller holding a
    # stale instance must still write, and a recalculation that changes nothing
    # must not move updated_at and re-emit the row to changed-since readers.
    # update() skips auto_now, so the stamp is explicit.
    CourseProgress._base_manager.filter(pk=record.pk).exclude(
        progress_percentage=new_percentage
    ).update(progress_percentage=new_percentage, updated_at=timezone.now())
    record.progress_percentage = new_percentage


def update_course_progress_on_completion(item_progress: CourseItemProgress) -> None:
    """Recalculate the record's percentage after one of its items completes."""
    recalculate_progress_percentage(
        cast("CourseProgress", item_progress.course_progress)
    )


@receiver(post_save, sender=TopicProgress)
def recalculate_course_progress_on_save(
    sender: type[CourseItemProgress],
    instance: CourseItemProgress,
    raw: bool = False,
    **kwargs: object,
) -> None:
    """Recalculate the record's percentage when a save completes a topic or form.

    Only a save fires this — `queryset.update()`, `bulk_create()` and
    `bulk_update()` write rows without it, and neither does a row created with
    its completion time already set. Code that completes items in bulk has to
    call `recalculate_progress_percentage()` for the affected records itself.

    `raw` saves come from `loaddata`, which writes exactly the rows in the fixture:
    recomputing a percentage from a fixture load would overwrite the one the
    fixture author asked for.
    """
    if raw:
        return

    content_item = instance.newly_completed_item()
    if content_item is None:
        return

    update_course_progress_on_completion(instance)
    instance.mark_completion_recorded()


def _recalculate_after_commit(course_progress_id: UUID) -> None:
    """Recalculate one record once the deleting transaction commits.

    Deferred so a record deleted with its own rows is skipped: by commit time
    it is gone, and the lookup finds nothing to fix.
    """

    def recalculate() -> None:
        record = (
            CourseProgress._base_manager.filter(pk=course_progress_id)
            .select_related("course")
            .first()
        )
        if record is not None:
            recalculate_progress_percentage(record)

    transaction.on_commit(recalculate)


@receiver(post_delete, sender=TopicProgress)
def recalculate_course_progress_on_topic_delete(
    sender: type[TopicProgress],
    instance: TopicProgress,
    **kwargs: object,
) -> None:
    """Take a deleted completion out of the record's stored percentage.

    A row that never completed was never counted, so deleting it changes nothing.
    """
    if instance.complete_time is None:
        return
    _recalculate_after_commit(instance.course_progress_id)


@receiver(post_delete, sender=CourseFormAttempt)
def recalculate_course_progress_on_form_attempt_delete(
    sender: type[CourseFormAttempt],
    instance: CourseFormAttempt,
    **kwargs: object,
) -> None:
    """Take a deleted sitting out of the record's stored percentage.

    Deleting the `FormProgress` cascades here too. The attempt's completion is
    not checked: its `FormProgress` may already be gone, and a recalculation
    that changes nothing writes nothing.
    """
    _recalculate_after_commit(instance.course_progress_id)


@receiver(
    form_attempt_completed, dispatch_uid="learner_progress.form_attempt_completed"
)
def recalculate_course_progress_on_form_attempt(
    sender: type[FormProgress],
    attempt: FormProgress,
    **kwargs: object,
) -> None:
    """Recalculate the record's percentage when an attempt inside it completes.

    An attempt sat outside a course -- a standalone survey, an application form
    -- has no `CourseFormAttempt`, and there is no percentage anywhere for it to
    move. That is the whole reason the attempt layer lives in `form_engine`:
    completing one costs a single indexed lookup here and touches nothing else.
    """
    course_attempt = _course_attempt_of(attempt)
    if course_attempt is None:
        return

    recalculate_progress_percentage(course_attempt.course_progress)


@receiver(
    form_attempt_moderated, dispatch_uid="learner_progress.form_attempt_moderated"
)
def recalculate_course_progress_on_form_attempt_moderated(
    sender: type[FormProgress],
    attempt: FormProgress,
    **kwargs: object,
) -> None:
    """Recalculate the percentage of the run a moderated sitting belongs to.

    The sitting's own `CourseFormAttempt` names its record, so a sitting from a
    run a restart has closed recalculates that run and never the current one.
    A mark moderation changes what the learner achieved in that run, so the
    closed run is recalculated too.
    """
    course_attempt = _course_attempt_of(attempt)
    if course_attempt is None:
        return

    recalculate_progress_percentage(
        course_attempt.course_progress, include_earlier_run=True
    )


def _course_attempt_of(attempt: FormProgress) -> CourseFormAttempt | None:
    """The `CourseFormAttempt` placing a sitting in a course, with its record loaded."""
    # _base_manager: housekeeping completes sittings, and `on_commit` receivers
    # run with no request, so there is no site for the site-aware manager to
    # filter by. Filtering on the sitting already pins the site.
    return (
        CourseFormAttempt._base_manager.filter(form_progress=attempt)
        .select_related("course_progress__course")
        .first()
    )


def _recalculate_course_records(site: Site, course: Course) -> None:
    """Rewrite the stored percentage of every record of a course whose path changed.

    A course left with nothing to complete keeps its records as they are: the
    percentage of an empty path is 0, which would undo a finished learner's 100.
    """
    # A fresh instance, shared by every record: Course memoizes its tree, and the
    # caller's may predate the change.
    fresh_course = Course._base_manager.get(pk=course.pk)
    if not completable_items(fresh_course):
        return
    for record in CourseProgress._base_manager.filter(
        site=site, course=course
    ).iterator():
        record.course = fresh_course
        recalculate_progress_percentage(record)


@receiver(
    part_placement_removed, dispatch_uid="learner_progress.part_placement_removed"
)
def recalculate_course_progress_on_placement_removal(
    sender: type[ContentCollectionItem],
    site: Site,
    course: Course,
    part: CoursePart,
    **kwargs: object,
) -> None:
    """Recalculate every record of a course whose learning path a content load shortened.

    No completion fires for this: the learner did nothing, the course lost a part. A
    record left alone would keep the percentage it had against the longer path.
    """
    _recalculate_course_records(site, course)


@receiver(
    course_retirement_changed, dispatch_uid="learner_progress.course_retirement_changed"
)
def recalculate_course_progress_on_retirement_change(
    sender: type[Course],
    site: Site,
    course: Course,
    **kwargs: object,
) -> None:
    """Recalculate every record of a course whose content a load retired or un-retired.

    Retired children drop out of the learning path, and a returning one rejoins it, so
    each record's stored percentage is measured against a different path than before.
    """
    _recalculate_course_records(site, course)


def _ensure_and_announce(
    registration: LearnerCourseRegistration,
    *,
    announce: bool,
    created: bool,
    notify: bool = True,
) -> None:
    """Mint this registration's record, then announce it.

    `announce`, `created` and `notify` are decided when the signal is received,
    not here: by the time the transaction commits, `created` is long gone.

    Integrators hear about every registration, as `registration.added` for a
    new one and `registration.reactivated` for one switched back on. The
    learner is only notified when someone else registered them: a learner who
    registered themselves is already in the course, and whoever reactivates a
    registration is looking at the result.

    _base_manager on the Learner lookup, because this runs from anywhere a
    registration is written -- a management command with no ambient request,
    or a request whose ambient site is not the learner's own. The webhook's site
    comes from the registration for the same reason.
    """
    from freedom_ls.comms.notify import raise_notification
    from freedom_ls.webhooks.events import fire_webhook_event_for_site

    learner = Learner._base_manager.select_related("user").get(
        pk=registration.learner_id
    )
    record = ensure_course_progress_record(learner, registration.course, registration)
    if not announce:
        return

    if notify and not registration.self_registered:
        raise_notification(
            user=learner.user,
            category="course.registered",
            target=registration.course,
            site_id=registration.site_id,
            data={"course_title": registration.course.title},
        )

    fire_webhook_event_for_site(
        "registration.added" if created else "registration.reactivated",
        {
            "user_id": learner.user_id,
            "user_email": learner.user.email,
            "course_id": str(registration.course_id),
            "course_title": registration.course.title,
            "registered_at": registration.registered_at.isoformat(),
            "organisation_id": str(learner.organisation_id),
            "course_progress_id": str(record.id),
        },
        registration.site_id,
    )


def _announce_deactivated(registration: LearnerCourseRegistration) -> None:
    """Tell integrators a registration was deactivated, whichever path did it."""
    learner = Learner._base_manager.select_related("user").get(
        pk=registration.learner_id
    )
    course = registration.course
    fire_webhook_event_on_commit(
        "registration.deactivated",
        {
            **learner_webhook_payload(learner),
            "course_id": str(course.pk),
            "course_title": course.title,
        },
        learner.site,
    )


def _ensure_for_membership(membership: CohortMembership) -> None:
    """One record per course the new member's cohort is currently registered for."""
    learner = membership.learner
    if not learner.is_active:
        return
    registrations = CohortCourseRegistration._base_manager.filter(
        cohort_id=membership.cohort_id, is_active=True
    ).select_related("course")
    for registration in registrations:
        ensure_course_progress_record(learner, registration.course, registration)


# Registration is what grants a record, so these three receivers are the only
# place records are minted. There is deliberately no post_delete counterpart:
# removing a membership, deactivating a registration and deactivating a learner
# are access decisions, and none of them retires work already recorded.
#
# on_commit throughout, for two reasons. A cohort fan-out half-visible to a
# concurrent reader before the registration itself commits would be worse than
# no fan-out at all; and deferring is what lets registration.added be announced
# only once the record it names exists.


@receiver(post_save, sender=LearnerCourseRegistration)
def ensure_course_progress_on_learner_registration(
    sender: type[LearnerCourseRegistration],
    instance: LearnerCourseRegistration,
    created: bool,
    raw: bool = False,
    **kwargs: object,
) -> None:
    """Mint the record an individual registration grants, and announce it."""
    if raw:
        # loaddata: deriving records from a fixture would invent data the
        # fixture author did not ask for.
        return
    reactivated = not created and instance.loaded_is_active is False
    deactivated = (
        not created and instance.loaded_is_active is True and not instance.is_active
    )
    if deactivated:
        _announce_deactivated(instance)
    if not instance.is_active:
        # An inactive registration grants nothing: not on a deactivating save,
        # and not on a creation either -- an import of a past enrolment would
        # otherwise announce one that was never active.
        return
    # A restart is announced by its own signal, so the registration it creates
    # is not announced as a new one. A later reactivation of it is announced.
    announce = reactivated or (
        created and instance.start_reason != RunStartReason.RESTARTED
    )
    transaction.on_commit(
        lambda: _ensure_and_announce(
            instance, announce=announce, created=created, notify=created
        )
    )


def close_open_sittings_of_earlier_runs(learner: Learner, course: Course) -> None:
    """Complete every sitting still open in a closed run of this learner's course.

    A sitting left open there could never be finished by the learner, and the
    housekeeping sweep would score it later against a run nobody is on. It ends
    as the learner's own submission would: answers kept, scored, timed now.
    """
    earlier_records = CourseProgress._base_manager.select_for_update(
        of=("self",)
    ).filter(earlier_run_expression(), learner=learner, course=course)
    for record in earlier_records:
        # The record is locked first and the sitting second, the order a
        # learner's request takes them in.
        open_sittings = FormProgress._base_manager.filter(
            course_attempt__course_progress=record, completed_time__isnull=True
        )
        for sitting in open_sittings:
            sitting.complete(CompletionReason.COURSE_RESTARTED)


@receiver(
    registration_restarted, dispatch_uid="learner_progress.registration_restarted"
)
def handle_registration_restarted(
    sender: type[Learner],
    learner: Learner,
    course: Course,
    previous_registration: LearnerCourseRegistration | CohortCourseRegistration,
    registration: LearnerCourseRegistration,
    actor: object,
    reason: str,
    **kwargs: object,
) -> None:
    """Give the new run its record inside the restart's transaction, then
    announce the restart: the post_save receiver mints the record only on
    commit, and the webhook names it.

    Integrators always hear about a restart. The learner is notified unless
    they restarted the course themselves, because that person is looking at
    the result.
    """
    from freedom_ls.comms.notify import raise_notification

    record = ensure_course_progress_record(learner, course, registration)
    close_open_sittings_of_earlier_runs(learner, course)
    # is_current_run is computed on read, so the earlier run's row would not
    # otherwise come back to an integrator polling with updated_since.
    CourseProgress._base_manager.filter(
        earlier_run_expression(), learner=learner, course=course
    ).update(updated_at=timezone.now())
    fire_webhook_event_on_commit(
        "registration.restarted",
        {
            **learner_webhook_payload(learner),
            **restart_payload(course, previous_registration, registration, learner),
            "course_progress_id": str(record.pk),
            "registered_at": registration.registered_at.isoformat(),
            "reason": reason,
            "actor_id": str(cast("User", actor).pk),
        },
        learner.site,
    )
    if cast("User", actor).pk != learner.user_id:
        raise_notification(
            user=learner.user,
            category="course.restarted",
            target=course,
            site_id=registration.site_id,
            data={"course_title": course.title},
        )


@receiver(post_save, sender=CohortCourseRegistration)
def ensure_course_progress_on_cohort_registration(
    sender: type[CohortCourseRegistration],
    instance: CohortCourseRegistration,
    raw: bool = False,
    **kwargs: object,
) -> None:
    """Fan a cohort registration out to a record per active member."""
    if raw or not instance.is_active:
        return
    transaction.on_commit(
        lambda: ensure_course_progress_records_for_cohort_registration(instance)
    )


@receiver(post_save, sender=CohortMembership)
def ensure_course_progress_on_cohort_membership(
    sender: type[CohortMembership],
    instance: CohortMembership,
    raw: bool = False,
    **kwargs: object,
) -> None:
    """Catch a learner up on whatever their new cohort is already registered for."""
    if raw:
        return
    transaction.on_commit(lambda: _ensure_for_membership(instance))


@receiver(
    cohort_membership_moved, dispatch_uid="learner_progress.cohort_membership_moved"
)
def carry_course_progress_on_move(
    sender: type[Learner],
    learner: Learner,
    source: Cohort,
    destination: Cohort,
    **kwargs: object,
) -> None:
    """Carry the learner's work across a move. With no record under the
    destination registration the source record moves there; where both
    exist, the further one ends up under the destination and the other
    under the source, unused; a tie leaves both. Runs inside the move's
    transaction so the membership's own on-commit mint finds the moved
    record."""
    for carry in plan_progress_carry(learner, source, destination):
        record, target, existing = (
            carry.record,
            carry.destination_registration,
            carry.existing,
        )
        if existing is None:
            record.cohort_registration = target
            record.save(update_fields=["cohort_registration"])
        elif record.progress_percentage > existing.progress_percentage:
            # One UPDATE: the deferrable constraint is checked at the end of
            # the statement, after both rows have swapped.
            CourseProgress._base_manager.filter(pk__in=[record.pk, existing.pk]).update(
                cohort_registration=Case(
                    When(pk=record.pk, then=Value(target.pk)),
                    When(pk=existing.pk, then=Value(record.cohort_registration_id)),
                ),
                # update() skips auto_now and the save() override alike.
                updated_at=timezone.now(),
            )
