"""Batched, site-explicit loading of everything the cohort report reads from the ORM.

This is the only module in the report pipeline that queries. Each loader below
issues its queries once and returns one frozen bundle; `freedom_ls.reports.gather`
assembles those bundles into the report tree without touching the database again.

Runs from a background task, which has no HTTP request, so
`SiteAwareManager.get_queryset()` cannot filter by site on its own — every query
here filters explicitly on `site_id=site_id`.

`frozen=True` on the bundles freezes the binding, not the maps inside them.
Nothing downstream of a loader may mutate what it returns: the course sections
and the learner details are built from the same bundles, so a mutation in one
would be visible to the other.
"""

from __future__ import annotations

import base64
import dataclasses
from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime
from typing import Literal, NamedTuple, TypedDict, cast
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db.models import Count, F, OuterRef, Q, QuerySet, Window
from django.db.models.functions import RowNumber

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course, CoursePart, Topic
from freedom_ls.content_engine.models.courses import prefetch_collection_items
from freedom_ls.form_engine.enums import CompletionReason
from freedom_ls.form_engine.models import (
    FREE_TEXT_QUESTION_TYPES,
    Form,
    FormProgress,
    FormQuestion,
    FormStrategy,
    MarkModeration,
    QuestionAnswer,
    QuestionOption,
)
from freedom_ls.form_engine.queries import attempt_completes_form
from freedom_ls.form_engine.scoring import evaluate_quiz_answers
from freedom_ls.form_engine.served_paper import served_child_ids
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import (
    NOT_SUPERSEDED,
    closed_for_learner_expression,
    replaced_cohort_registration_pairs,
)
from freedom_ls.learner_progress.attempts import (
    ExtraAttempts,
    load_extra_attempts_for,
)
from freedom_ls.learner_progress.models import TopicProgress
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.validators import MAX_BYTES, check_logo_safety
from freedom_ls.reports.config import config
from freedom_ls.reports.report_data import (
    CorrectOption,
    Distractor,
    ReportTooLargeError,
)
from freedom_ls.site_aware_models.models import site_display_name


@dataclasses.dataclass(frozen=True)
class CohortRoster:
    """The cohort's members, in the one order the whole report uses."""

    # Keyed on Learner id throughout; the values stay User rows because the
    # report displays a person's name, not their membership of an organisation.
    learners_by_id: dict[UUID, User]
    sort_key_by_id: dict[UUID, tuple[str, str]]
    learner_ids: list[UUID]


@dataclasses.dataclass(frozen=True)
class CourseCatalogue:
    """Every viewable item in the cohort's courses, retired ones included, indexed for lookup."""

    course_items: dict[UUID, list[Topic | Form]]
    # Every course's items concatenated, in registration order. An item shared
    # by two courses appears twice, and so counts twice in a learner's overall
    # denominator -- the per-course figures are the ones that never double up.
    all_items: list[Topic | Form]
    forms_by_id: dict[UUID, Form]
    topic_ids: set[UUID]
    form_ids: set[UUID]
    quiz_form_ids: set[UUID]
    # The order quizzes appear in their courses, which is the order the summary
    # table columns and a learner's wrong-answer blocks both follow.
    # Deduplicated across courses, unlike all_items.
    ordered_quiz_form_ids: list[UUID]
    # Per course, the topics and forms a learner can no longer reach there: those
    # a content save retired, and those under a retired CoursePart (which are not
    # stamped themselves). That is every item `viewable_items(include_retired=True)`
    # lists that `viewable_items()` leaves out. They stay in the catalogue so
    # their recorded progress still shows, but they are out of that course's
    # completion figures: a learner is never marked down for content nobody can
    # reach. Kept per course because one item can be unreachable in one course
    # and live in another.
    retired_item_ids_by_course: dict[UUID, frozenset[UUID]]
    # Per course, the items left out of that course's completion figures. For a
    # live course these are its retired items. A retired course is counted as it
    # stood when it was retired: an item stays out only if it, or the CoursePart
    # it sits under, was retired before the course was. A content save stamps a
    # course and the children it retires with one time, and a retired course is
    # closed to learners, so nothing is recorded after that moment.
    uncounted_item_ids_by_course: dict[UUID, frozenset[UUID]]
    # The items retired in every course of the catalogue that holds them: the
    # set for figures taken over `all_items`, which spans courses.
    retired_item_ids: frozenset[UUID]


@dataclasses.dataclass(frozen=True)
class TopicProgressIndex:
    # The `*_by_learner` maps are keyed by course progress record when the
    # loader was asked to key that way.
    learner_ids_seen: set[UUID]
    # Every topic with a progress row, complete or not.
    opened_topic_ids_by_learner: dict[UUID, set[UUID]]
    completed_topic_ids_by_learner: dict[UUID, set[UUID]]
    complete_time: dict[tuple[UUID, UUID], datetime]


@dataclasses.dataclass(frozen=True)
class FormProgressIndex:
    """Every form sitting the cohort has, keyed for the per-learner lookups.

    Built from one queryset ordered completed-time-descending, nulls last. That
    ordering is load-bearing twice: it decides which row is `latest_by_learner_form`
    for a pair, and it is the order `completed_attempts_by_learner_form` is reversed
    out of. Neither can be re-derived from this bundle, so both are settled at
    construction and nothing here may be re-sorted afterwards.

    The `*_by_learner*` maps are keyed by course progress record when the
    loader was asked to key that way.
    """

    learner_ids_seen: set[UUID]
    # First row seen per pair, which the ordering above makes the latest
    # completed sitting where one exists and the latest started sitting
    # otherwise. `_completed_items` relies on this to know completed_time is set.
    latest_by_learner_form: dict[tuple[UUID, UUID], FormProgress]
    # Every completed sitting, not merely how many there were: the per-learner
    # attempts table reads from this, and a count would only have to be
    # reconciled against it later. Chronological, oldest first.
    completed_attempts_by_learner_form: dict[tuple[UUID, UUID], list[FormProgress]]
    completed_form_ids_by_learner: dict[UUID, set[UUID]]
    # Newest-completed first, NOT the chronological order of the lists above.
    # It is the outer loop of the sat pairs, so it sets the order the pairs are
    # walked in.
    completed_attempt_ids: list[UUID]
    # Every form progress row, quiz or not: a completed survey sitting is in
    # completed_attempt_ids and must resolve here without a KeyError.
    learner_form_by_attempt_id: dict[UUID, tuple[UUID, UUID]]
    # The children each completed sitting was served, for sittings that recorded a
    # served paper. A completed sitting absent from this map is paired with every
    # question of its form.
    served_child_ids_by_attempt_id: dict[UUID, frozenset[UUID]]
    # The options each served question was offered, for the same sittings. A
    # question the paper has no entry for was served with no options.
    served_option_ids_by_attempt_id: dict[UUID, dict[UUID, frozenset[UUID]]] = (
        dataclasses.field(default_factory=dict)
    )
    # The extra attempts each loaded sitting's course progress record holds, per
    # placement. A record with none has no entry.
    extra_attempts_by_course_progress: dict[UUID, dict[UUID, ExtraAttempts]] = (
        dataclasses.field(default_factory=dict)
    )


@dataclasses.dataclass(frozen=True)
class ProgressIndex:
    topics: TopicProgressIndex
    forms: FormProgressIndex
    # Union of the two sources: a learner counts as started the moment either a
    # TopicProgress or a FormProgress row exists for them, complete or not.
    # A field rather than a property, so the per-learner membership test stays
    # O(1) instead of rebuilding the union once per learner.
    learner_ids_with_any_progress: set[UUID]


@dataclasses.dataclass(frozen=True)
class QuestionIndex:
    """Every quiz question in the cohort's courses, numbered and with its options."""

    question_ids: list[UUID]
    by_id: dict[UUID, FormQuestion]
    by_form: dict[UUID, list[FormQuestion]]
    options_by_question: dict[UUID, list[QuestionOption]]
    correct_options: dict[UUID, list[CorrectOption]]
    number_by_id: dict[UUID, int]


@dataclasses.dataclass(frozen=True)
class SatQuestions:
    """Every (completed sitting, scorable question) pair, and how it was answered."""

    pairs: list[tuple[UUID, FormQuestion]]
    selected_options_by_pair: dict[tuple[UUID, UUID], list[QuestionOption]]
    correctness: dict[tuple[UUID, UUID], bool]


def learner_sort_key(user: User) -> tuple[str, str]:
    """Surname-first ordering, falling back to the email when no surname is set."""
    first_name = (user.first_name or "").strip()
    last_name = (user.last_name or "").strip()
    return (last_name or user.email, first_name)


def load_active_memberships(cohort: Cohort, site_id: int) -> QuerySet[CohortMembership]:
    """Memberships whose learner is still active in the organisation, with the user loaded.

    Deactivated learners keep their membership rows, so every reader that counts
    or lists a cohort's people filters them out here, not by hand.
    """
    return CohortMembership.objects.filter(
        cohort=cohort, site_id=site_id, learner__is_active=True
    ).select_related("learner__user")


def load_cohort(cohort_id: str, site_id: int) -> Cohort:
    # Bound to a typed local first: the site-aware manager is untyped, so its
    # .get() is Any, and returning that directly trips warn_return_any.
    cohort: Cohort = Cohort.objects.select_related("organisation").get(
        pk=cohort_id, site_id=site_id
    )
    return cohort


def load_registrations(cohort: Cohort, site_id: int) -> list[CohortCourseRegistration]:
    # select_related("course") feeds the course title and id on every
    # section; without it each registration would re-query for its course.
    return list(
        CohortCourseRegistration.objects.filter(cohort=cohort, site_id=site_id)
        .select_related("course")
        .order_by("-is_active", "course__title")
    )


def load_roster(cohort: Cohort, site_id: int) -> CohortRoster:
    """The cohort's active members in report order, refusing a cohort too large to render.

    Deactivated learners are gone before the size check, so they do not count toward
    REPORTS_MAX_LEARNERS.
    """
    memberships = list(load_active_memberships(cohort, site_id))
    learners_by_id: dict[UUID, User] = {
        m.learner_id: m.learner.user for m in memberships
    }
    # One ordering, computed once, used for the summary tables and the
    # per-learner sections alike -- cohort membership query order would put the
    # summary table out of step with the Contents page and the learner
    # sections, which are both alphabetical by surname.
    sort_key_by_id: dict[UUID, tuple[str, str]] = {
        learner_id: learner_sort_key(user)
        for learner_id, user in learners_by_id.items()
    }
    learner_ids = sorted(
        learners_by_id, key=lambda learner_id: sort_key_by_id[learner_id]
    )

    if len(learner_ids) > config.REPORTS_MAX_LEARNERS:
        raise ReportTooLargeError(
            cohort.name, len(learner_ids), config.REPORTS_MAX_LEARNERS
        )

    return CohortRoster(
        learners_by_id=learners_by_id,
        sort_key_by_id=sort_key_by_id,
        learner_ids=learner_ids,
    )


def _retired_before(course: Course, cutoff: datetime) -> frozenset[UUID]:
    """The course's items that were already out of it when it was retired at `cutoff`.

    A placement is out if its item, or the CoursePart it sits under, was retired
    before `cutoff`. Items under a retired part carry no stamp of their own, so
    the walk keeps track of the part each one sits under. An item placed more
    than once is out only when every placement is, as a live course counts it.
    """

    def earlier(row: CoursePart | Topic | Form) -> bool:
        return row.retired_at is not None and row.retired_at < cutoff

    out: set[UUID] = set()
    kept: set[UUID] = set()

    def place(item: Topic | Form, placement_out: bool) -> None:
        (out if placement_out else kept).add(item.id)

    for placement in course.collection_items():
        child = placement.child
        if isinstance(child, CoursePart):
            part_out = earlier(child)
            for nested in child.collection_items():
                if isinstance(nested.child, Topic | Form):
                    place(nested.child, part_out or earlier(nested.child))
        elif isinstance(child, Topic | Form):
            place(child, earlier(child))
    return frozenset(out - kept)


def build_course_catalogue(
    registrations: Sequence[CohortCourseRegistration | LearnerCourseRegistration],
) -> CourseCatalogue:
    """Every viewable item in the cohort's courses, indexed for the loaders below.

    Course items are gathered per course (one children() traversal each,
    memoized on the instance) — bounded by course/CoursePart structure, not
    by learner or question counts. viewable_items() only excludes CoursePart
    sentinels, so Activities are filtered out here, taking them out of the
    completion denominator too (no ActivityProgress model exists).

    Each registration's ``course`` is rebound to one shared instance per
    course, so the caller's registrations come back holding the prefetched
    instances.
    """
    course_items: dict[UUID, list[Topic | Form]] = {}
    forms_by_id: dict[UUID, Form] = {}
    topic_ids: set[UUID] = set()
    form_ids: set[UUID] = set()
    quiz_form_ids: set[UUID] = set()
    ordered_quiz_form_ids: list[UUID] = []
    retired_item_ids_by_course: dict[UUID, frozenset[UUID]] = {}
    uncounted_item_ids_by_course: dict[UUID, frozenset[UUID]] = {}
    live_anywhere: set[UUID] = set()
    # One Course instance per course, so a course registered several times
    # is prefetched once and every registration reads the same memo.
    courses_by_id = {reg.course_id: reg.course for reg in registrations}
    prefetch_collection_items(courses_by_id.values())
    for reg in registrations:
        reg.course = courses_by_id[reg.course_id]
        items = [
            item
            for item in reg.course.viewable_items(include_retired=True)
            if isinstance(item, Topic | Form)
        ]
        # A placement whose content row is gone resolves to None, so it is skipped
        # here as it is above.
        live_ids = {
            item.id
            for item in reg.course.viewable_items()
            if isinstance(item, Topic | Form)
        }
        course_items[reg.course_id] = items
        retired_item_ids_by_course[reg.course_id] = frozenset(
            item.id for item in items if item.id not in live_ids
        )
        if reg.course_id not in uncounted_item_ids_by_course:
            retired_at = reg.course.retired_at
            uncounted_item_ids_by_course[reg.course_id] = (
                _retired_before(reg.course, retired_at)
                if retired_at is not None
                else retired_item_ids_by_course[reg.course_id]
            )
        live_anywhere.update(item.id for item in items if item.id in live_ids)
        for item in items:
            if isinstance(item, Topic):
                topic_ids.add(item.id)
            else:
                form_ids.add(item.id)
                forms_by_id[item.id] = item
                if item.strategy == FormStrategy.QUIZ and item.id not in quiz_form_ids:
                    quiz_form_ids.add(item.id)
                    ordered_quiz_form_ids.append(item.id)

    return CourseCatalogue(
        course_items=course_items,
        all_items=[item for items in course_items.values() for item in items],
        forms_by_id=forms_by_id,
        topic_ids=topic_ids,
        form_ids=form_ids,
        quiz_form_ids=quiz_form_ids,
        ordered_quiz_form_ids=ordered_quiz_form_ids,
        retired_item_ids_by_course=retired_item_ids_by_course,
        uncounted_item_ids_by_course=uncounted_item_ids_by_course,
        retired_item_ids=frozenset(
            item_id
            for retired_ids in retired_item_ids_by_course.values()
            for item_id in retired_ids
            if item_id not in live_anywhere
        ),
    )


type ProgressKey = Literal["learner", "course_progress"]


class RegistrationIds(NamedTuple):
    cohort: list[UUID]
    individual: list[UUID]


def _registration_ids(
    registrations: Sequence[CohortCourseRegistration | LearnerCourseRegistration],
) -> RegistrationIds:
    """The grants the loaders answer for, split by the column each kind is stored in.

    `__in` rather than a single registration: a cohort can be registered for
    more than one course, and a learner holding a second record for the same
    course under their own registration is doing that course separately.
    """
    return RegistrationIds(
        cohort=[
            registration.pk
            for registration in registrations
            if isinstance(registration, CohortCourseRegistration)
        ],
        individual=[
            registration.pk
            for registration in registrations
            if isinstance(registration, LearnerCourseRegistration)
        ],
    )


def _registration_filter(
    record_path: str, ids: RegistrationIds, keep_closed: bool = False
) -> Q:
    """Rows whose course progress record was minted by one of the registrations.

    A cohort registration's record does not count for a learner whose run a
    restart closed: their current run is the restart registration's record,
    which the caller passes among the individual registrations. Dropping the
    closed record here, before any fold, is the only place the choice can be
    made without mixing runs, since the folds key on the learner.

    `keep_closed` keeps the closed record. It is for loads keyed on the record
    itself, where a closed run cannot mix with the current one.

    record_path is the lookup path to the record, e.g. "course_progress"; empty
    when the queryset is CourseProgress itself.
    """
    path = f"{record_path}__" if record_path else ""
    cohort_records = Q(**{f"{path}cohort_registration__in": ids.cohort})
    if not keep_closed:
        cohort_records = cohort_records & Q(
            ~closed_for_learner_expression(
                OuterRef(f"{path}learner"), OuterRef(f"{path}cohort_registration")
            )
        )
    return cohort_records | Q(**{f"{path}learner_registration__in": ids.individual})


@dataclasses.dataclass(frozen=True)
class RestartedRuns:
    """The cohort members whose run of a cohort course a restart replaced."""

    # Each such member's non-superseded individual registration for the course:
    # their current run, active or not.
    registrations: list[LearnerCourseRegistration]
    course_ids_by_learner: dict[UUID, frozenset[UUID]]


def load_restarted_runs(
    site_id: int,
    registrations: Sequence[CohortCourseRegistration],
    roster: CohortRoster,
) -> RestartedRuns:
    """The roster's restart registrations for the cohort's courses, in two queries.

    Found by learner and course rather than by walking links, so a member
    restarted more than once is still found: the conditional unique constraint
    leaves at most one non-superseded registration per learner and course.
    """
    course_id_by_registration = {
        registration.pk: registration.course_id for registration in registrations
    }
    restarted_pairs = {
        (learner_id, course_id_by_registration[registration_id])
        for learner_id, registration_id in replaced_cohort_registration_pairs(
            roster.learner_ids, registrations
        )
    }
    # _base_manager: the loaders are keyed on site_id explicitly because a
    # background task has no request to scope the site-aware manager.
    current = [
        registration
        for registration in LearnerCourseRegistration._base_manager.filter(
            NOT_SUPERSEDED,
            site_id=site_id,
            learner_id__in={learner_id for learner_id, _ in restarted_pairs},
            course_id__in=set(course_id_by_registration.values()),
        )
        if (registration.learner_id, registration.course_id) in restarted_pairs
    ]
    course_ids: dict[UUID, set[UUID]] = defaultdict(set)
    for registration in current:
        course_ids[registration.learner_id].add(registration.course_id)
    return RestartedRuns(
        registrations=current,
        course_ids_by_learner={
            learner_id: frozenset(ids) for learner_id, ids in course_ids.items()
        },
    )


def load_topic_progress_rows(
    site_id: int,
    registrations: Sequence[CohortCourseRegistration | LearnerCourseRegistration],
    learner_ids: list[UUID],
    topic_ids: set[UUID],
    keyed_by: ProgressKey = "learner",
) -> list[tuple[UUID, UUID, datetime | None]]:
    """(key, topic_id, complete_time) for the registrations' topics, in one query.

    The key is the learner id, or the course progress record id when asked.
    """
    key_column = (
        "course_progress__learner_id" if keyed_by == "learner" else "course_progress_id"
    )
    return list(
        TopicProgress.objects.filter(
            _registration_filter(
                "course_progress",
                _registration_ids(registrations),
                keep_closed=keyed_by == "course_progress",
            ),
            site_id=site_id,
            course_progress__learner_id__in=learner_ids,
            topic_id__in=topic_ids,
        ).values_list(key_column, "topic_id", "complete_time")
    )


def fold_topic_progress_rows(
    rows: list[tuple[UUID, UUID, datetime | None]],
) -> TopicProgressIndex:
    """Index the loaded topic rows. A row with no complete_time still counts as activity."""
    learner_ids_seen: set[UUID] = set()
    opened_topic_ids_by_learner: dict[UUID, set[UUID]] = defaultdict(set)
    completed_topic_ids_by_learner: dict[UUID, set[UUID]] = defaultdict(set)
    complete_time: dict[tuple[UUID, UUID], datetime] = {}
    for learner_id, topic_id, topic_complete_time in rows:
        learner_ids_seen.add(learner_id)
        opened_topic_ids_by_learner[learner_id].add(topic_id)
        if topic_complete_time is not None:
            completed_topic_ids_by_learner[learner_id].add(topic_id)
            complete_time[(learner_id, topic_id)] = topic_complete_time

    return TopicProgressIndex(
        learner_ids_seen=learner_ids_seen,
        opened_topic_ids_by_learner=opened_topic_ids_by_learner,
        completed_topic_ids_by_learner=completed_topic_ids_by_learner,
        complete_time=complete_time,
    )


def load_form_progress_rows(
    site_id: int,
    registrations: Sequence[CohortCourseRegistration | LearnerCourseRegistration],
    learner_ids: list[UUID],
    form_ids: set[UUID],
    keyed_by: ProgressKey = "learner",
) -> list[FormProgress]:
    """Every sitting of the cohort's forms, newest-completed first, in one query.

    The ordering is the contract `fold_form_progress_rows` is written against.
    Reached through `course_attempt`, the row binding a sitting to the record it
    counts toward: the attempt itself is course-blind. select_related("form")
    feeds attempt_completes_form(), which reads attempt.form; the course_attempt
    chain feeds the fold, which keys every row on its record's learner. Without
    either, that is one extra query per row.
    """
    return list(
        FormProgress.objects.filter(
            _registration_filter(
                "course_attempt__course_progress",
                _registration_ids(registrations),
                keep_closed=keyed_by == "course_progress",
            ),
            site_id=site_id,
            course_attempt__course_progress__learner_id__in=learner_ids,
            form_id__in=form_ids,
        )
        .select_related("form", "course_attempt__course_progress")
        .order_by(F("completed_time").desc(nulls_last=True), "-start_time", "-pk")
    )


def fold_form_progress_rows(
    form_progress_rows: list[FormProgress],
    keyed_by: ProgressKey = "learner",
    extra_attempts_by_course_progress: dict[UUID, dict[UUID, ExtraAttempts]]
    | None = None,
) -> FormProgressIndex:
    """Index the loaded sittings, which must arrive newest-completed first.

    Runs no query: the extra attempts are loaded by the caller and passed in."""
    learner_ids_seen: set[UUID] = set()
    latest_by_learner_form: dict[tuple[UUID, UUID], FormProgress] = {}
    completed_attempts_by_learner_form: dict[tuple[UUID, UUID], list[FormProgress]] = (
        defaultdict(list)
    )
    completed_form_ids_by_learner: dict[UUID, set[UUID]] = defaultdict(set)
    completed_attempt_ids: list[UUID] = []
    learner_form_by_attempt_id: dict[UUID, tuple[UUID, UUID]] = {}
    served_child_ids_by_attempt_id: dict[UUID, frozenset[UUID]] = {}
    served_option_ids_by_attempt_id: dict[UUID, dict[UUID, frozenset[UUID]]] = {}
    for fp in form_progress_rows:
        learner_id = (
            fp.course_attempt.course_progress.learner_id
            if keyed_by == "learner"
            else fp.course_attempt.course_progress_id
        )
        learner_ids_seen.add(learner_id)
        key = (learner_id, fp.form_id)
        learner_form_by_attempt_id[fp.id] = key
        if key not in latest_by_learner_form:
            latest_by_learner_form[key] = fp
        if fp.completed_time is not None:
            # Rows arrive newest-completed first, so the first completed sitting
            # seen for a key is the learner's latest — the one whose verdict
            # decides whether they are done with the form. Read before the
            # append: the list is a defaultdict, so appending first would make
            # every sitting look like the latest.
            is_latest_completed = key not in completed_attempts_by_learner_form
            completed_attempts_by_learner_form[key].append(fp)
            if is_latest_completed and attempt_completes_form(fp):
                completed_form_ids_by_learner[learner_id].add(fp.form_id)
            completed_attempt_ids.append(fp.id)
            if fp.served_paper is not None:
                served_child_ids_by_attempt_id[fp.id] = served_child_ids(
                    fp.served_paper
                )
                served_option_ids_by_attempt_id[fp.id] = {
                    UUID(question_id): frozenset(UUID(i) for i in option_ids)
                    for question_id, option_ids in fp.served_paper["options"].items()
                }

    # The rows arrive newest-completed first; a reader of a learner's section
    # wants their sittings in the order they sat them. completed_attempt_ids is
    # deliberately left newest-first -- see its field comment.
    for attempt_rows in completed_attempts_by_learner_form.values():
        attempt_rows.reverse()

    return FormProgressIndex(
        learner_ids_seen=learner_ids_seen,
        latest_by_learner_form=latest_by_learner_form,
        completed_attempts_by_learner_form=completed_attempts_by_learner_form,
        completed_form_ids_by_learner=completed_form_ids_by_learner,
        completed_attempt_ids=completed_attempt_ids,
        learner_form_by_attempt_id=learner_form_by_attempt_id,
        served_child_ids_by_attempt_id=served_child_ids_by_attempt_id,
        served_option_ids_by_attempt_id=served_option_ids_by_attempt_id,
        extra_attempts_by_course_progress=extra_attempts_by_course_progress or {},
    )


def merge_progress_indexes(
    topics: TopicProgressIndex, forms: FormProgressIndex
) -> ProgressIndex:
    return ProgressIndex(
        topics=topics,
        forms=forms,
        learner_ids_with_any_progress=topics.learner_ids_seen | forms.learner_ids_seen,
    )


def load_progress_index(
    site_id: int,
    registrations: Sequence[CohortCourseRegistration | LearnerCourseRegistration],
    learner_ids: list[UUID],
    catalogue: CourseCatalogue,
    keyed_by: ProgressKey = "learner",
) -> ProgressIndex:
    """Both progress sources, loaded and merged.

    The two are merged rather than sharing one accumulator so neither builder
    depends on the other having run first.
    """
    form_progress_rows = load_form_progress_rows(
        site_id, registrations, learner_ids, catalogue.form_ids, keyed_by
    )
    course_progress_ids = {
        fp.course_attempt.course_progress_id for fp in form_progress_rows
    }
    return merge_progress_indexes(
        fold_topic_progress_rows(
            load_topic_progress_rows(
                site_id, registrations, learner_ids, catalogue.topic_ids, keyed_by
            )
        ),
        fold_form_progress_rows(
            form_progress_rows,
            keyed_by,
            load_extra_attempts_for(course_progress_ids),
        ),
    )


def load_first_attempt_ids(
    site_id: int,
    registrations: Sequence[CohortCourseRegistration | LearnerCourseRegistration],
    learner_ids: list[UUID],
    quiz_form_ids: set[UUID],
) -> set[UUID]:
    """The id of each learner's earliest completed sitting of each quiz in the report.

    A sitting ended as disturbed_fail is left out before ranking: its marks are
    not counted, so the learner's earliest other completed sitting is their
    first attempt, and a learner with only disturbed_fail sittings has none.

    Partitioned by the person, matching tally_quiz_answers, which keys its
    cohort-wide respondent and wrong counts on (learner, form). A cohort's
    registrations span several courses, so a quiz placed in two of them would
    otherwise contribute two first attempts for one learner and count them
    twice in the confusion percentages.
    """
    # Filtering directly on a window annotation works from Django 4.2 onward.
    return set(
        FormProgress.objects.filter(
            _registration_filter(
                "course_attempt__course_progress", _registration_ids(registrations)
            ),
            site_id=site_id,
            course_attempt__course_progress__learner_id__in=learner_ids,
            form_id__in=quiz_form_ids,
            completed_time__isnull=False,
        )
        .exclude(completion_reason=CompletionReason.DISTURBED_FAIL)
        .annotate(
            rank=Window(
                RowNumber(),
                partition_by=[
                    F("course_attempt__course_progress__learner_id"),
                    F("form_id"),
                ],
                order_by=F("start_time").asc(),
            )
        )
        .filter(rank=1)
        .values_list("id", flat=True)
    )


def load_quiz_questions(
    site_id: int, quiz_form_ids: set[UUID]
) -> tuple[list[FormQuestion], dict[UUID, list[QuestionOption]]]:
    """Every quiz question in page-then-position order, with its options.

    DO NOT call FormQuestion.question_number() (re-queries per call) or
    FormPage.children() (not prefetch-friendly) -- question numbering is
    computed from this one ordered, prefetched queryset instead.

    The options are drained into a plain dict here rather than left as related
    managers, so `build_question_index` below can stay query-free.
    """
    questions = list(
        FormQuestion.objects.filter(
            site_id=site_id, form_page__form_id__in=quiz_form_ids
        )
        .select_related("form_page")
        .prefetch_related("options")
        .order_by("form_page__order", "order")
    )
    return questions, {
        question.id: list(question.options.all()) for question in questions
    }


def build_question_index(
    questions: list[FormQuestion],
    options_by_question: dict[UUID, list[QuestionOption]],
) -> QuestionIndex:
    """Number the loaded questions per form and index them for lookup.

    A live question is numbered among the live ones and a retired one, or one
    on a retired page, among every question of its form, as
    `FormQuestion.question_number` does.
    """
    correct_options: dict[UUID, list[CorrectOption]] = {
        question.id: [
            CorrectOption(option.text, retired=option.is_retired)
            for option in options_by_question[question.id]
            if option.correct is True
        ]
        for question in questions
    }
    number_by_id: dict[UUID, int] = {}
    live_counter: dict[UUID, int] = defaultdict(int)
    whole_tree_counter: dict[UUID, int] = defaultdict(int)
    by_form: dict[UUID, list[FormQuestion]] = defaultdict(list)
    for question in questions:
        form_id = question.form_page.form_id
        whole_tree_counter[form_id] += 1
        if question.is_retired or question.form_page.is_retired:
            number_by_id[question.id] = whole_tree_counter[form_id]
        else:
            live_counter[form_id] += 1
            number_by_id[question.id] = live_counter[form_id]
        by_form[form_id].append(question)

    return QuestionIndex(
        question_ids=[question.id for question in questions],
        by_id={question.id: question for question in questions},
        by_form=by_form,
        options_by_question=options_by_question,
        correct_options=correct_options,
        number_by_id=number_by_id,
    )


def load_selected_options_by_pair(
    site_id: int, completed_attempt_ids: list[UUID], question_ids: list[UUID]
) -> dict[tuple[UUID, UUID], list[QuestionOption]]:
    """What each (sitting, question) pair actually had selected.

    The options are drained into a plain dict here rather than left as related
    managers, so `build_sat_questions` below can stay query-free.
    """
    answers = list(
        QuestionAnswer.objects.filter(
            site_id=site_id,
            form_progress_id__in=completed_attempt_ids,
            # The attempt ids cover every form in the cohort's courses, quiz or
            # not. Without this, a survey answer would reach the question lookup
            # in build_sat_questions, which only knows about quiz questions.
            question_id__in=question_ids,
        ).prefetch_related("selected_options")
    )
    return {
        (answer.form_progress_id, answer.question_id): list(
            answer.selected_options.all()
        )
        for answer in answers
    }


def load_current_mark_moderations(
    site_id: int, completed_attempt_ids: list[UUID]
) -> list[MarkModeration]:
    """The current mark moderation of each (sitting, question) pair one touched,
    in one query. A pair with no row keeps its system mark."""
    return list(
        MarkModeration.objects.filter(
            site_id=site_id, form_progress_id__in=completed_attempt_ids
        )
        .order_by("form_progress_id", "question_id", "-created_at")
        .distinct("form_progress_id", "question_id")
    )


def awarded_by_pair(
    moderations: list[MarkModeration],
) -> dict[tuple[UUID, UUID], bool]:
    """The current `awarded` of each (sitting, question) pair in `moderations`."""
    return {
        (moderation.form_progress_id, moderation.question_id): moderation.awarded
        for moderation in moderations
    }


def load_mark_moderations_by_pair(
    site_id: int, completed_attempt_ids: list[UUID]
) -> dict[tuple[UUID, UUID], bool]:
    """The current `awarded` of each (sitting, question) pair a mark moderation
    touched, in one query. A pair absent from the result keeps its system mark."""
    return awarded_by_pair(
        load_current_mark_moderations(site_id, completed_attempt_ids)
    )


def _offered_options_by_pair(
    pairs: list[tuple[UUID, FormQuestion]],
    questions: QuestionIndex,
    forms: FormProgressIndex,
) -> dict[tuple[UUID, UUID], list[QuestionOption]]:
    """The options each (sitting, question) pair is marked against: those it was
    offered, plus any live option added since, as `marking_options` gives the
    stored score.

    A sitting with a served paper was offered the options the paper names that
    the question still has. One without, a quiz sitting completed before served
    papers existed, was offered every option, retired ones included. Reads the
    options already loaded for the question index, so it issues no queries.
    """
    offered: dict[tuple[UUID, UUID], list[QuestionOption]] = {}
    for attempt_id, question in pairs:
        loaded = questions.options_by_question[question.id]
        served = forms.served_option_ids_by_attempt_id.get(attempt_id)
        if served is None:
            offered[(attempt_id, question.id)] = loaded
        else:
            served_ids = served.get(question.id, frozenset())
            # With none of its served options left the question shows every option
            # it has, retired ones included, exactly as the sitting's own path does.
            if not any(option.id in served_ids for option in loaded):
                offered[(attempt_id, question.id)] = loaded
                continue
            offered[(attempt_id, question.id)] = [
                option
                for option in loaded
                if option.id in served_ids or not option.is_retired
            ]
    return offered


def build_sat_questions(
    questions: QuestionIndex,
    forms: FormProgressIndex,
    selected_options_by_pair: dict[tuple[UUID, UUID], list[QuestionOption]],
    awarded_by_pair: dict[tuple[UUID, UUID], bool] | None = None,
) -> SatQuestions:
    """Every scorable question each completed sitting covered, and its verdict."""
    # A question left blank stores no answer row, so walking the rows alone would
    # drop it — while it still counts against the learner's score. Pair every
    # completed sitting with every question it covered instead, so a blank one is
    # judged as an empty selection rather than passed over.
    #
    # A sitting is paired with the questions it was served, and with every
    # question of its form when it recorded no paper.
    #
    # A completed survey sitting is in completed_attempt_ids too; by_form yields
    # nothing for its form, so it contributes no pairs.
    pairs: list[tuple[UUID, FormQuestion]] = [
        (attempt_id, question)
        for attempt_id in forms.completed_attempt_ids
        for served in [forms.served_child_ids_by_attempt_id.get(attempt_id)]
        for question in questions.by_form.get(
            forms.learner_form_by_attempt_id[attempt_id][1], []
        )
        if question.type not in FREE_TEXT_QUESTION_TYPES
        if served is None or question.id in served
    ]
    answer_rows = [
        (
            attempt_id,
            question.id,
            {
                option.id
                for option in selected_options_by_pair.get(
                    (attempt_id, question.id), []
                )
            },
        )
        for attempt_id, question in pairs
    ]
    system_correctness = evaluate_quiz_answers(
        answer_rows, _offered_options_by_pair(pairs, questions, forms)
    )
    moderated = awarded_by_pair or {}
    # A moderated pair carries its moderated mark, the rule a sitting's own
    # score follows; the selected options (and so distractor counts) stay as
    # the learner answered.
    return SatQuestions(
        pairs=pairs,
        selected_options_by_pair=selected_options_by_pair,
        correctness={
            pair: moderated.get(pair, system_correct)
            for pair, system_correct in system_correctness.items()
        },
    )


class DistractorRow(TypedDict):
    """One wrong option's selection tally, as the aggregate query returns it.

    `id` is unused downstream but is what makes the aggregate group per option
    rather than per question, so it stays in the `.values()` list.
    """

    question_id: UUID
    id: UUID
    text: str
    retired_at: datetime | None
    times_selected: int


def load_distractor_rows(
    site_id: int, question_ids: list[UUID], first_attempt_ids: set[UUID]
) -> list[DistractorRow]:
    """Wrong-option selection counts, tallied in the database, worst first per question."""
    # `.exclude(correct=True)`, never `.filter(correct=False)`: correct is
    # nullable, and a correct=None option must still count as a distractor.
    rows = (
        QuestionOption.objects.exclude(correct=True)
        .filter(
            site_id=site_id,
            question_id__in=question_ids,
            questionanswer__form_progress_id__in=first_attempt_ids,
        )
        .values("question_id", "id", "text", "retired_at")
        .annotate(times_selected=Count("questionanswer"))
        .order_by("question_id", "-times_selected")
    )
    # `.values()` is typed as plain dicts; the field list above is what fixes
    # the keys, so the shape is named here rather than left loose.
    return cast("list[DistractorRow]", list(rows))


def index_distractors(
    distractor_rows: list[DistractorRow], questions: QuestionIndex
) -> dict[UUID, list[Distractor]]:
    """Group the loaded distractor rows by question, dropping the ones with no verdict."""
    distractors_by_question: dict[UUID, list[Distractor]] = defaultdict(list)
    for row in distractor_rows:
        question = questions.by_id.get(row["question_id"])
        if question is None or question.type in FREE_TEXT_QUESTION_TYPES:
            continue
        distractors_by_question[row["question_id"]].append(
            (row["text"], row["times_selected"], row["retired_at"] is not None)
        )
    return distractors_by_question


def load_organisation_logo_data_uri(organisation: Organisation) -> str | None:
    """The organisation's logo as a base64 `data:` URI, or None to fall back to the wordmark.

    Read through the storage API rather than `FieldFile.path`: `Storage.path()`
    raises `NotImplementedError` by default and `S3Storage` does not override
    it, so a path-based read works on local disk and breaks in production.
    Reading the bytes here also means the render layer's URL fetcher never has
    to reach a network to embed the logo.

    Every failure lands on None rather than raising. An uploaded media object
    can drift at runtime independently of any deploy -- unlike a deploy-time
    misconfiguration, which should be loud, a vanished, corrupt, oversized or
    bomb-shaped logo degrades to the wordmark and the report still generates.
    Field validators only run under `full_clean()`, so an unvalidated file can
    reach storage regardless of what the upload form would have rejected;
    `check_logo_safety` is the upload path's own safety checks, re-run here on
    the stored bytes. Its minimum-dimension rule is deliberately not part of
    that shared set -- an undersized logo renders, so refusing one on read
    would swap a working image for the wordmark over a quality rule.
    """
    logo_name = organisation.logo.name
    if not logo_name:
        return None

    storage = organisation.logo.storage
    try:
        # Sized before opening rather than measured after reading: S3Storage
        # downloads the whole object the moment the handle is touched, so a
        # byte count taken afterwards has already paid for the transfer the
        # cap exists to avoid. size() is one HEAD, and a missing object raises
        # FileNotFoundError here exactly as open() would.
        if storage.size(logo_name) > MAX_BYTES:
            return None
        # storage.open(), not organisation.logo.open(): FieldFile.open() caches
        # the handle on the live model instance, and this pipeline holds a
        # shared cohort.organisation that nothing else should observe mutating
        # mid-render.
        with storage.open(logo_name, "rb") as handle:
            # Bounded like the upload validator, so a backend whose size()
            # disagrees with the object -- or one replaced between the two
            # calls -- still cannot be read unboundedly.
            raw = handle.read(MAX_BYTES + 1)
    except OSError:
        # Covers both backends: S3Storage normalises a missing object to a
        # plain FileNotFoundError and re-raises any other ClientError
        # unchanged, so an outage or a credentials failure still propagates
        # instead of being mistaken for "no logo".
        return None

    try:
        logo = check_logo_safety(raw)
    except ValidationError:
        return None

    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:{logo.mime_type};base64,{encoded}"


def resolve_site_name(site_id: int) -> str:
    """The tenant's own display name -- who the report is from.

    The same resolution the site header and outbound email use, so a project
    that renamed itself in one place is not still called something else on its
    reports.
    """
    return site_display_name(site_id)
