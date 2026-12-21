from __future__ import annotations

from collections.abc import Collection, Hashable, Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

from django.contrib.sites.models import Site
from django.db.models import Exists, F, OuterRef, Q

from freedom_ls.form_engine.models import FormProgress
from freedom_ls.form_engine.queries import attempt_completes_form
from freedom_ls.learner_management.queries import (
    closed_for_learner_expression,
    learner_for_course,
)
from freedom_ls.learner_progress.models import (
    CourseFormAttempt,
    CourseProgress,
    TopicProgress,
)
from freedom_ls.learner_progress.utils import _registration_kwargs

if TYPE_CHECKING:
    from datetime import datetime

    from freedom_ls.accounts.models import User
    from freedom_ls.content_engine.models import Course
    from freedom_ls.learner_management.models import (
        Cohort,
        CohortCourseRegistration,
        Learner,
        LearnerCourseRegistration,
    )


def earlier_run_expression() -> Q:
    """True on a course progress record that a later run of the same learner and course follows.

    A run is closed either because its own registration was superseded or,
    for a cohort run, because a restart registration closed the cohort
    registration for this learner alone.
    """
    return Q(learner_registration__superseded_at__isnull=False) | Q(
        closed_for_learner_expression(
            OuterRef("learner_id"), OuterRef("cohort_registration_id")
        )
    )


def is_earlier_run(record: CourseProgress) -> bool:
    return CourseProgress._base_manager.filter(
        earlier_run_expression(), pk=record.pk
    ).exists()


class EarlierRunError(Exception):
    """A write reached a run that a restart has closed."""


def require_current_run(record: CourseProgress) -> None:
    if is_earlier_run(record):
        raise EarlierRunError


def update_current_run(record: CourseProgress, **values: object) -> None:
    """Write fields to a run in one statement that matches only a current run.

    Same guarantee as require_current_run followed by a save, without the extra
    query: a run a restart has closed matches nothing, and raises.
    """
    written = (
        CourseProgress._base_manager.filter(pk=record.pk)
        .exclude(earlier_run_expression())
        .update(**values)
    )
    if not written:
        raise EarlierRunError
    for field, value in values.items():
        setattr(record, field, value)


def started_course_exists(learner: OuterRef | UUID, course: OuterRef | UUID) -> Exists:
    """Whether the learner has started the course, from any registration's record.

    Any of three fields counts. Only the course player stamps started_at, so
    progress written by an import or bulk_create shows through the other two.
    Erring towards "started" never loses a learner's place.
    """
    return Exists(
        CourseProgress._base_manager.filter(Q(learner=learner, course=course)).filter(
            Q(started_at__isnull=False)
            | Q(progress_percentage__gt=0)
            | Q(completed_time__isnull=False)
        )
    )


def completed_form_item_ids(attempts: Iterable[CourseFormAttempt]) -> set[UUID]:
    """The placements these attempts leave finished.

    The single definition of which sitting decides a placement: the latest
    completed one, ties broken by start. Takes rows rather than running its own
    query, so a caller that has already fetched a record's attempts applies the
    identical rule to them -- reading the same sitting the stored percentage
    reads is the whole point, and a second ordering written out somewhere else
    is how the course outline and the percentage came to disagree before.

    Keyed on the placement rather than the form: the same form may be placed
    twice in one course and each placement is sat separately, so a form-keyed
    answer would credit both positions for one sitting.

    Attempts still open decide nothing -- beginning a retry cannot un-finish
    what an earlier sitting already finished. Neither do attempts whose
    placement has since been removed: they name no live position in the course.
    """
    ranked: list[tuple[tuple[datetime, datetime], UUID, FormProgress]] = []
    for attempt in attempts:
        collection_item_id = attempt.collection_item_id
        form_progress = attempt.form_progress
        completed_time = form_progress.completed_time
        if collection_item_id is None or completed_time is None:
            continue
        ranked.append(
            (
                (completed_time, form_progress.start_time),
                collection_item_id,
                form_progress,
            )
        )

    deciding: dict[UUID, FormProgress] = {}
    for _order, collection_item_id, form_progress in sorted(
        ranked, key=lambda entry: entry[0]
    ):
        deciding[collection_item_id] = form_progress
    return {
        collection_item_id
        for collection_item_id, form_progress in deciding.items()
        if attempt_completes_form(form_progress)
    }


def completed_form_item_ids_by_course_progress(
    course_progress_ids: Iterable[UUID] | None = None,
) -> dict[UUID, set[UUID]]:
    """Collection item ids each course progress record counts as having finished.

    The bulk sibling of `completed_form_item_ids`, which owns the rule; this
    only fetches the rows and groups them by record. Pass `course_progress_ids`
    to narrow the scan to the records you care about. Records that have finished
    nothing are absent from the result rather than mapped to an empty set.
    """
    attempts = CourseFormAttempt.objects.filter(
        form_progress__completed_time__isnull=False, collection_item__isnull=False
    ).select_related("form_progress__form")
    if course_progress_ids is not None:
        attempts = attempts.filter(course_progress_id__in=course_progress_ids)

    by_record: dict[UUID, list[CourseFormAttempt]] = {}
    for attempt in attempts:
        by_record.setdefault(attempt.course_progress_id, []).append(attempt)

    completed = {
        course_progress_id: completed_form_item_ids(rows)
        for course_progress_id, rows in by_record.items()
    }
    return {
        course_progress_id: item_ids
        for course_progress_id, item_ids in completed.items()
        if item_ids
    }


def completion_instants(
    course_progress_ids: Iterable[UUID],
) -> dict[tuple[UUID, UUID], datetime]:
    """When each placement was finished, keyed by (course progress id, collection item id).

    A topic is finished at its `complete_time`. A form is finished at the earliest completed
    sitting that `attempt_completes_form` accepts, so a failed sitting leaves it unmet and a
    later pass does not move the instant. Placements not finished are absent."""
    ids = list(course_progress_ids)
    instants: dict[tuple[UUID, UUID], datetime] = {}
    topic_rows = TopicProgress._base_manager.filter(
        course_progress_id__in=ids,
        collection_item__isnull=False,
        complete_time__isnull=False,
    ).values_list("course_progress_id", "collection_item_id", "complete_time")
    for course_progress_id, collection_item_id, complete_time in topic_rows:
        if complete_time is not None:
            instants[(course_progress_id, collection_item_id)] = complete_time

    attempts = CourseFormAttempt._base_manager.filter(
        course_progress_id__in=ids,
        collection_item__isnull=False,
        form_progress__completed_time__isnull=False,
    ).select_related("form_progress__form")
    for attempt in attempts:
        if not attempt_completes_form(attempt.form_progress):
            continue
        completed_time = attempt.form_progress.completed_time
        if completed_time is None or attempt.collection_item_id is None:
            continue
        key = (attempt.course_progress_id, attempt.collection_item_id)
        if key not in instants or completed_time < instants[key]:
            instants[key] = completed_time
    return instants


def completed_collection_item_ids_by_course_progress(
    course_progress_ids: Iterable[UUID],
) -> dict[UUID, set[UUID]]:
    """The placements each record has finished, topics and forms together, in two queries.

    Collection item ids, not topic or form ids: completion is counted by
    position, so a topic placed twice in one course is two placements to finish
    and completing one of them credits one. Records that have finished nothing
    are absent from the result.
    """
    ids = list(course_progress_ids)
    completed: dict[UUID, set[UUID]] = {}
    topic_rows = TopicProgress.objects.filter(
        course_progress_id__in=ids,
        complete_time__isnull=False,
        collection_item__isnull=False,
    ).values_list("course_progress_id", "collection_item_id")
    for course_progress_id, collection_item_id in topic_rows:
        completed.setdefault(course_progress_id, set()).add(collection_item_id)
    for course_progress_id, item_ids in completed_form_item_ids_by_course_progress(
        ids
    ).items():
        completed.setdefault(course_progress_id, set()).update(item_ids)
    return completed


def completed_collection_item_ids(record: CourseProgress) -> set[UUID]:
    """The placements one record has finished, topics and forms together.

    The single definition of "done" for a placement. The stored percentage and
    the finish page's outstanding list both read it, so neither can come to a
    different view of what the learner has left.
    """
    return completed_collection_item_ids_by_course_progress([record.pk]).get(
        record.pk, set()
    )


def course_progress_for(user: User, course: Course) -> CourseProgress | None:
    """This learner's live record for this course, or None.

    Resolves the registration first and reads the record from it: a learner
    holding both a cohort and an individual registration for one course has
    two records, and the registration order is what says which one the
    learner interface writes to. Every read path starting from a User goes
    through here; filtering CourseProgress by hand is a defect.

    The educator matrix (starts from a Learner and a CohortCourseRegistration
    already), reports (starts from a cohort roster),
    recalculate_progress_percentages (iterates records directly) and the
    course progress API endpoint (lists every record of the key's site) are
    the four read paths that legitimately do not go through this.
    """
    resolved = learner_for_course(user, course)
    if resolved is None:
        return None
    return (
        CourseProgress.objects.filter(
            learner=resolved.learner, **_registration_kwargs(resolved.registration)
        )
        # Every caller reaches for .learner or .course -- course_finish's
        # webhook payload reads learner.organisation_id, and the player chrome
        # reads learner.organisation -- so the joins belong here rather than
        # being improvised per call site.
        .select_related("learner__organisation", "course", "site")
        .first()
    )


#: Which grant column each kind of winning registration is stored in, so the
#: bulk resolver's cohort-beats-individual precedence and the column it later
#: reads are declared in one place.
_COHORT_GRANT = "cohort_registration_id"
_INDIVIDUAL_GRANT = "learner_registration_id"


def _winning_grants(
    individual_rows: Iterable[tuple[Hashable, UUID, UUID, str]],
    cohort_rows: Iterable[tuple[Hashable, UUID, UUID]],
) -> dict[Hashable, tuple[str, UUID, UUID]]:
    """The registration that decides each key's live record, as (grant column,
    registration id, learner id).

    learner_for_course's order, restated in bulk: a restart registration beats
    everything, a cohort registration beats an individual one, and within each
    kind the first row seen per key wins. Callers pass rows ordered by
    (-is_active, -registered_at) within each key; ordering by key first only
    groups the rows and does not change which comes first per key.

    individual_rows are (key, registration id, learner id, start reason);
    cohort_rows are (key, registration id, member learner id). The individual
    rows are walked twice: restart registrations seed the winners before the
    cohort rows, the rest follow them.
    """
    from freedom_ls.learner_management.models import RunStartReason

    individual_rows = list(individual_rows)
    winning_grant: dict[Hashable, tuple[str, UUID, UUID]] = {}
    for key, registration_id, learner_id, start_reason in individual_rows:
        if start_reason == RunStartReason.RESTARTED:
            winning_grant.setdefault(
                key, (_INDIVIDUAL_GRANT, registration_id, learner_id)
            )
    for key, registration_id, learner_id in cohort_rows:
        winning_grant.setdefault(key, (_COHORT_GRANT, registration_id, learner_id))
    for key, registration_id, learner_id, _ in individual_rows:
        winning_grant.setdefault(key, (_INDIVIDUAL_GRANT, registration_id, learner_id))
    return winning_grant


def course_progress_by_course_for(
    user: User, courses: Iterable[Course]
) -> dict[UUID, CourseProgress]:
    """This learner's live record for each of `courses`, keyed by course id.

    The bulk sibling of `course_progress_for`, for the listings that would
    otherwise resolve one course at a time and pay two queries for each. Costs
    three queries whatever the course count: the two registration reads, then
    the records themselves.

    Courses with no registration, or with a registration that has not minted a
    record, are simply absent from the result.
    """
    from freedom_ls.learner_management.models import LearnerCourseRegistration
    from freedom_ls.learner_management.queries import (
        NOT_SUPERSEDED,
        access_granting_cohort_registrations,
        closed_for_learner_expression,
    )

    course_ids = {course.pk for course in courses}
    if not course_ids:
        return {}

    individual_rows = list(
        LearnerCourseRegistration.objects.filter(
            NOT_SUPERSEDED, learner__user=user, course_id__in=course_ids
        )
        .order_by("course_id", "-is_active", "-registered_at")
        .values_list("course_id", "id", "learner_id", "start_reason")
    )

    cohort_rows = list(
        access_granting_cohort_registrations()
        .filter(
            # A cohort registration a restart closed for this member grants
            # them no run.
            ~closed_for_learner_expression(
                OuterRef("cohort__cohortmembership__learner"), OuterRef("pk")
            ),
            course_id__in=course_ids,
            cohort__cohortmembership__learner__user=user,
            cohort__cohortmembership__learner__is_active=True,
        )
        # Annotating after the filter reuses the filter's join, so the learner
        # this membership names comes back on the same row rather than costing
        # a lookup per cohort.
        #
        # Unlike learner_for_course, this does not re-read the Learner through
        # the site-aware manager. That re-read exists there only to fall
        # through when a CohortMembership links a Learner in a different
        # organisation than its cohort -- a state CohortMembership.clean()
        # forbids, and organisations are single-site, so a row built through
        # any path that calls full_clean() can't produce it. Assuming clean
        # data here matches every other bulk resolver in this module.
        .annotate(member_learner_id=F("cohort__cohortmembership__learner_id"))
        .order_by("course_id", "-is_active", "-registered_at")
        .values_list("course_id", "id", "member_learner_id")
    )
    winning_grant = _winning_grants(individual_rows, cohort_rows)

    if not winning_grant:
        return {}

    grant_ids: dict[str, list[UUID]] = {_COHORT_GRANT: [], _INDIVIDUAL_GRANT: []}
    winning_learner_ids: set[UUID] = set()
    for grant_field, registration_id, learner_id in winning_grant.values():
        grant_ids[grant_field].append(registration_id)
        winning_learner_ids.add(learner_id)

    # learner_id__in, not just the registration ids: a cohort registration
    # grants a record to every member of the cohort, so without it this
    # hydrates one row per member per course and discards all but one below.
    records = CourseProgress.objects.filter(
        Q(cohort_registration_id__in=grant_ids[_COHORT_GRANT])
        | Q(learner_registration_id__in=grant_ids[_INDIVIDUAL_GRANT]),
        learner_id__in=winning_learner_ids,
    ).select_related("learner__organisation", "course")

    by_course: dict[UUID, CourseProgress] = {}
    for record in records:
        grant = winning_grant.get(record.course_id)
        if grant is None:
            continue
        grant_field, registration_id, learner_id = grant
        # A learner holding two grants for one course has two records, and
        # both are in the queryset above; only the winner's may be returned.
        if (
            getattr(record, grant_field) == registration_id
            and record.learner_id == learner_id
        ):
            by_course[record.course_id] = record
    return by_course


def course_progress_ids_for_users(
    site: Site, user_course_pairs: Collection[tuple[int, UUID]]
) -> dict[tuple[int, UUID], UUID]:
    """The live record id for each (user id, course id), resolved as
    course_progress_for resolves it, for many users at once. A fixed number of
    queries.

    Keyed on the user, as course_progress_for is: a user holding a Learner in
    two organisations has one live record per course, whichever Learner it
    sits under.

    Reads through the base manager with an explicit site, because callers such
    as the reminder sweep run with no request. Pairs with no registration, or
    with one that has not minted a record, are absent from the result.
    """
    from freedom_ls.learner_management.models import (
        CohortCourseRegistration,
        LearnerCourseRegistration,
    )
    from freedom_ls.learner_management.queries import (
        COHORT_REGISTRATION_GRANTS_ACCESS,
        NOT_SUPERSEDED,
        closed_for_learner_expression,
    )

    if not user_course_pairs:
        return {}
    user_ids = {user_id for user_id, _ in user_course_pairs}
    course_ids = {course_id for _, course_id in user_course_pairs}

    # user_id__in x course_id__in selects a cross product; the pair check in
    # Python trims it back to the pairs asked for. The individual order is
    # latest_registration's.
    individual_rows = [
        ((user_id, course_id), registration_id, learner_id, start_reason)
        for course_id, user_id, learner_id, registration_id, start_reason in (
            LearnerCourseRegistration._base_manager.filter(
                NOT_SUPERSEDED,
                site=site,
                learner__user_id__in=user_ids,
                course_id__in=course_ids,
            )
            .order_by(
                "learner__user_id",
                "course_id",
                "-is_active",
                "-learner__is_active",
                "-registered_at",
            )
            .values_list(
                "course_id", "learner__user_id", "learner_id", "id", "start_reason"
            )
        )
        if (user_id, course_id) in user_course_pairs
    ]
    cohort_rows = [
        ((member_user_id, course_id), registration_id, member_learner_id)
        for course_id, registration_id, member_learner_id, member_user_id in (
            CohortCourseRegistration._base_manager.filter(
                COHORT_REGISTRATION_GRANTS_ACCESS,
                ~closed_for_learner_expression(
                    OuterRef("cohort__cohortmembership__learner"), OuterRef("pk")
                ),
                site=site,
                course_id__in=course_ids,
                cohort__cohortmembership__learner__user_id__in=user_ids,
                cohort__cohortmembership__learner__is_active=True,
            )
            .annotate(
                member_learner_id=F("cohort__cohortmembership__learner_id"),
                member_user_id=F("cohort__cohortmembership__learner__user_id"),
            )
            .order_by("-is_active", "-registered_at")
            .values_list("course_id", "id", "member_learner_id", "member_user_id")
        )
        if (member_user_id, course_id) in user_course_pairs
    ]
    winning_grant = _winning_grants(individual_rows, cohort_rows)
    if not winning_grant:
        return {}

    grant_ids: dict[str, list[UUID]] = {_COHORT_GRANT: [], _INDIVIDUAL_GRANT: []}
    winning_learner_ids: set[UUID] = set()
    for grant_field, registration_id, learner_id in winning_grant.values():
        grant_ids[grant_field].append(registration_id)
        winning_learner_ids.add(learner_id)

    records = CourseProgress._base_manager.filter(
        Q(cohort_registration_id__in=grant_ids[_COHORT_GRANT])
        | Q(learner_registration_id__in=grant_ids[_INDIVIDUAL_GRANT]),
        site=site,
        learner_id__in=winning_learner_ids,
    ).values_list("pk", "learner_id", "learner__user_id", "course_id", *grant_ids)
    live: dict[tuple[int, UUID], UUID] = {}
    for pk, learner_id, user_id, course_id, *grant_values in records:
        grant = winning_grant.get((user_id, course_id))
        if grant is None:
            continue
        grant_field, registration_id, winning_learner_id = grant
        if (
            grant_values[list(grant_ids).index(grant_field)] == registration_id
            and learner_id == winning_learner_id
        ):
            live[(user_id, course_id)] = pk
    return live


@dataclass(frozen=True)
class LearnerRegistrationProgress:
    """One of this learner's active course registrations, with whatever
    progress it has made so far.

    ``cohort`` is None for an individual registration. The progress fields
    are None when the registration has not yet minted a `CourseProgress`
    record -- the learner quick view reads that as "No progress yet".
    """

    course: Course
    cohort: Cohort | None
    registration: LearnerCourseRegistration | CohortCourseRegistration
    progress_percentage: int | None
    last_accessed_time: datetime | None


def registrations_with_progress_for_learner(
    learner: Learner,
) -> list[LearnerRegistrationProgress]:
    """This learner's active course registrations, individual and through a
    cohort, each paired with its `CourseProgress` record if one exists.

    Keyed on the Learner throughout, so a person holding a second Learner row
    in another organisation never has that row's registrations mixed in.
    Costs five queries whatever the registration count: the two active
    registration reads and the owning organisations of their courses, then
    the progress records themselves, matched up in Python rather than with a
    query per registration.
    """
    from freedom_ls.learner_management.models import LearnerCourseRegistration
    from freedom_ls.learner_management.queries import (
        NOT_SUPERSEDED,
        access_granting_cohort_registrations,
        closed_for_learner_expression,
    )

    individual_registrations = list(
        LearnerCourseRegistration.objects.filter(
            NOT_SUPERSEDED, learner=learner, is_active=True
        )
        .select_related("course")
        .prefetch_related("course__organisations")
    )
    cohort_registrations = list(
        access_granting_cohort_registrations()
        .filter(cohort__cohortmembership__learner=learner)
        .filter(~closed_for_learner_expression(learner, OuterRef("pk")))
        .select_related("cohort", "course")
        .prefetch_related("course__organisations")
    )
    return _paired_with_records(learner, individual_registrations, cohort_registrations)


def earlier_runs_for_learner(learner: Learner) -> list[LearnerRegistrationProgress]:
    """This learner's earlier runs: their superseded individual registrations
    and the cohort registrations a restart closed for them, each paired with
    its `CourseProgress` record if one exists.

    A run stays listed whether or not its registration is still active, and
    a cohort run whether or not the learner is still in the cohort, since
    both are history. Costs the same fixed number of queries as
    `registrations_with_progress_for_learner`.
    """
    from freedom_ls.learner_management.models import (
        CohortCourseRegistration,
        LearnerCourseRegistration,
    )
    from freedom_ls.learner_management.queries import (
        closed_cohort_registration_pairs,
    )

    individual_registrations = list(
        LearnerCourseRegistration.objects.filter(
            learner=learner, superseded_at__isnull=False
        )
        .select_related("course")
        .prefetch_related("course__organisations")
    )
    closed_cohort_ids = [
        cohort_registration_id
        for _, cohort_registration_id in closed_cohort_registration_pairs([learner.pk])
    ]
    cohort_registrations = list(
        CohortCourseRegistration.objects.filter(pk__in=closed_cohort_ids)
        .select_related("cohort", "course")
        .prefetch_related("course__organisations")
    )
    return _paired_with_records(learner, individual_registrations, cohort_registrations)


def inactive_registrations_for_learner(
    learner: Learner,
) -> list[LearnerRegistrationProgress]:
    """This learner's inactive individual registrations that a restart has not
    superseded, each paired with its `CourseProgress` record if one exists.

    An individual registration carries no cohort, so no cohort visibility
    filter applies. Costs the same fixed number of queries as
    `registrations_with_progress_for_learner`.
    """
    from freedom_ls.learner_management.models import LearnerCourseRegistration
    from freedom_ls.learner_management.queries import NOT_SUPERSEDED

    individual_registrations = list(
        LearnerCourseRegistration.objects.filter(
            NOT_SUPERSEDED, learner=learner, is_active=False
        )
        .select_related("course")
        .prefetch_related("course__organisations")
    )
    return _paired_with_records(learner, individual_registrations, [])


def _paired_with_records(
    learner: Learner,
    individual_registrations: list[LearnerCourseRegistration],
    cohort_registrations: list[CohortCourseRegistration],
) -> list[LearnerRegistrationProgress]:
    records = CourseProgress.objects.filter(learner=learner)
    record_by_individual_registration = {
        record.learner_registration_id: record
        for record in records
        if record.learner_registration_id is not None
    }
    record_by_cohort_registration = {
        record.cohort_registration_id: record
        for record in records
        if record.cohort_registration_id is not None
    }

    results: list[LearnerRegistrationProgress] = []
    for individual in individual_registrations:
        record = record_by_individual_registration.get(individual.pk)
        results.append(
            LearnerRegistrationProgress(
                course=individual.course,
                cohort=None,
                registration=individual,
                progress_percentage=(
                    record.progress_percentage if record is not None else None
                ),
                last_accessed_time=(
                    record.last_accessed_time if record is not None else None
                ),
            )
        )
    for cohort_registration in cohort_registrations:
        record = record_by_cohort_registration.get(cohort_registration.pk)
        results.append(
            LearnerRegistrationProgress(
                course=cohort_registration.course,
                cohort=cohort_registration.cohort,
                registration=cohort_registration,
                progress_percentage=(
                    record.progress_percentage if record is not None else None
                ),
                last_accessed_time=(
                    record.last_accessed_time if record is not None else None
                ),
            )
        )
    return results
