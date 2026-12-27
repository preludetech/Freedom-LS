from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, TypedDict, cast

from django.db.models import Prefetch, QuerySet
from django.http import Http404
from django.urls import reverse
from django.utils import timezone

from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    Topic,
)
from freedom_ls.content_engine.models.courses import live_collection_items
from freedom_ls.deadlines.consequences import (
    access_end_instant,
    close_instant,
    is_closed,
    shows_overdue,
)
from freedom_ls.deadlines.policy import ResolvedDeadlinePolicy
from freedom_ls.deadlines.resolver import NO_DEADLINE, CourseDeadlines
from freedom_ls.form_engine.models import Form, FormProgress, FormStrategy, is_quiz
from freedom_ls.form_engine.queries import quiz_verdict
from freedom_ls.learner_management.queries import is_registered_for_course_expression
from freedom_ls.learner_progress.attempts import (
    NO_EXTRA_ATTEMPTS,
    AttemptDecision,
    AttemptRefusal,
    decide_attempt,
    load_extra_attempts_for,
)
from freedom_ls.learner_progress.models import (
    CourseFormAttempt,
    CourseProgress,
    TopicProgress,
)
from freedom_ls.learner_progress.queries import (
    completed_collection_item_ids,
    completed_form_item_ids,
    course_progress_by_course_for,
    course_progress_for,
)

if TYPE_CHECKING:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from django.contrib.auth.models import AbstractBaseUser, AnonymousUser

    from freedom_ls.accounts.models import User
    from freedom_ls.course_access.backends import AccessBadge, CourseAccessDecision
    from freedom_ls.organisations.models import Organisation

    type RequestUser = User | AnonymousUser | AbstractBaseUser


class Unresolved:
    """Marker for "the caller has not resolved this", not "there is none".

    Lets an optional course-progress argument tell a caller that already holds
    the record apart from one that has established there is no record at all.
    """


UNRESOLVED = Unresolved()

# Status constants
BLOCKED = "BLOCKED"
READY = "READY"
IN_PROGRESS = "IN_PROGRESS"
COMPLETE = "COMPLETE"
FAILED = "FAILED"
CLOSED = "CLOSED"
PAUSED = "PAUSED"


class OutlineMode(StrEnum):
    """What the outline shows beyond what content access decides.

    FULL follows content access alone. ENDED is a learner whose access ended but who keeps
    the outline: progress is read and only finished rows stay linked. PAUSED is a learner
    whose course is paused: progress is read, every other open row is marked PAUSED, no
    row carries a deadline and no row is linked, since the player shows no content
    until the pause ends."""

    FULL = "full"
    ENDED = "ended"
    PAUSED = "paused"


def _status_in_outline(status: str, outline_mode: OutlineMode) -> str:
    """The row status once the outline mode has withheld what it withholds. A row
    sequential unlock withholds stays BLOCKED in a paused outline."""
    if outline_mode is OutlineMode.ENDED and status != COMPLETE:
        return BLOCKED
    if outline_mode is OutlineMode.PAUSED and status not in (COMPLETE, BLOCKED):
        return PAUSED
    return status


def _row_url(url: str, status: str, outline_mode: OutlineMode) -> str | None:
    """The link a row carries, or None for a row the learner cannot open from here."""
    if outline_mode is OutlineMode.PAUSED or status in (BLOCKED, PAUSED):
        return None
    return url


def derive_part_status(child_statuses: list[str]) -> str:
    """Summarise a course part from the statuses of the children it holds.

    Single source of the status-precedence rule for a part row, shared by the
    table of contents (``create_child_dict_with_flattened_index``) and
    ``get_content_status``. A part says what its own children say: while any
    one of them is open, a part with finished work behind it is under way, so
    a part can never read "not started" over rows that read "completed".

    A re-sit outranks that, because "needs retry" names the thing to do next
    where "in progress" only says work remains.

    A closed child reads as closed only once nothing else in the part can be
    opened: a part with a closed child and an open one is still open.

    "Under way" needs a child that can actually be opened. Once everything
    left is blocked -- an item the access backend withholds, say -- the part is
    blocked too, however much of it is already finished: a part cannot report
    work in flight over rows the learner has no way back into.

    A paused part has nothing open: its unfinished children are paused, so the
    caller links its first complete child.

    Which child the row links to is a separate question the caller answers.
    Every status but COMPLETE, BLOCKED and PAUSED guarantees an open child for it
    to route to, so the two can no longer contradict each other.
    """
    if not child_statuses:
        return BLOCKED
    if all(status == COMPLETE for status in child_statuses):
        return COMPLETE
    if IN_PROGRESS in child_statuses:
        return IN_PROGRESS
    if FAILED in child_statuses:
        return FAILED
    if READY in child_statuses:
        return IN_PROGRESS if COMPLETE in child_statuses else READY
    if PAUSED in child_statuses:
        return PAUSED
    if CLOSED in child_statuses:
        return CLOSED
    return BLOCKED


class CourseListingStatus(StrEnum):
    NOT_REGISTERED = "not_registered"
    REGISTERED = "registered"  # registered, 0%, not complete
    IN_PROGRESS = "in_progress"  # registered, >0%, completed_time is None
    COMPLETE = "complete"  # registered, completed_time is not None
    COMING_SOON = (
        "coming_soon"  # visibility == COMING_SOON; precedes registration status
    )


@dataclass(frozen=True)
class CourseListingEntry:
    course: Course
    status: CourseListingStatus
    progress_percentage: int
    access_badge: AccessBadge | None = None
    # The record the status was read from, handed on so the view that stamps
    # the next-up item does not resolve it again per course. None when the
    # learner holds no registration, and always for an anonymous visitor.
    course_progress: CourseProgress | None = None


def derive_listing_status(
    *,
    is_registered: bool,
    is_coming_soon: bool,
    is_complete: bool,
    progress_percentage: int,
) -> CourseListingStatus:
    """Map a course's registration/progress signals to its listing status.

    Single source of the status-precedence rule shared by the all-courses
    catalogue (``get_course_listing``) and the dashboard cards
    (``views.dashboard``): coming-soon (for the unregistered) precedes
    registration, which precedes completion, which precedes the in-progress /
    registered split. A learner registered for a coming-soon course keeps their
    registration-derived status, mirroring how hidden courses treat registrants.
    """
    if is_coming_soon and not is_registered:
        return CourseListingStatus.COMING_SOON
    if not is_registered:
        return CourseListingStatus.NOT_REGISTERED
    if is_complete:
        return CourseListingStatus.COMPLETE
    if progress_percentage > 0:
        return CourseListingStatus.IN_PROGRESS
    return CourseListingStatus.REGISTERED


def course_button_action(
    status: CourseListingStatus, decision: CourseAccessDecision, *, has_items: bool
) -> str:
    """What a card's button into the course does: "start", "continue", or "" for no
    button. A paused course, ended access, withheld content and a course with no items
    have nothing to open."""
    if (
        not has_items
        or decision.paused_at
        or decision.access_ended_at
        or not decision.can_access_content
    ):
        return ""
    return {
        CourseListingStatus.REGISTERED: "start",
        CourseListingStatus.IN_PROGRESS: "continue",
    }.get(status, "")


def stamp_course_access_badge(course: Course, *, badge: AccessBadge | None) -> None:
    """Stamp the backend-owned access badge onto a course for template rendering.

    Shared by the all_courses catalogue and the dashboard discovery cards so the
    setattr lives in one place; templates read {{ course.access_badge.label }} /
    {{ course.access_badge.variant }} with no conditional branching. The badge
    itself comes from the active backend's get_access_badge — learner_interface
    never mints access-type copy.
    """
    setattr(course, "access_badge", badge)  # noqa: B010


def stamp_card_organisation(course: Course, organisation: Organisation | None) -> None:
    """Stamp the organisation a dashboard card names onto a course.

    ``None`` stamps nothing to show; the card renders no byline for it.
    """
    setattr(course, "card_organisation", organisation)  # noqa: B010


@dataclass(frozen=True)
class FormPlacementProgress:
    """What the outline needs to know about one form placement in one record.

    ``is_complete`` is the shared rule -- the same sitting the stored percentage
    and the finish page count -- rather than a reading of whichever attempt was
    started last. The two flags beside it describe the sittings themselves, so
    the outline can still tell a re-sit in flight from one sat and failed.
    ``out_of_attempts`` marks a quiz sat, failed and capped, that no sitting can
    start at again.
    """

    is_complete: bool
    has_open_attempt: bool
    has_completed_attempt: bool
    out_of_attempts: bool = False


@dataclass(frozen=True)
class OutstandingItem:
    """A placement the learner still has to finish, and where it sits in the course."""

    index: int  # 1-based position in viewable_items(), which is what the player takes
    content: Topic | Form
    url: str
    is_retry: bool  # a quiz sat and failed, as against one not finished at all
    out_of_attempts: bool = False  # failed and capped: there is no retry to offer

    @property
    def is_form(self) -> bool:
        return isinstance(self.content, Form)

    @property
    def is_quiz(self) -> bool:
        return (
            isinstance(self.content, Form)
            and self.content.strategy == FormStrategy.QUIZ
        )


def outstanding_items(
    course_progress: CourseProgress, course: Course
) -> list[OutstandingItem]:
    """The placements in `course` this record has still to finish.

    A course is complete when every item in it is, so this lists the topics not
    yet completed alongside the quizzes not yet passed -- one never sat counts
    as much as one sat and failed. Used to withhold a course completion and to
    name what is left on the finish page.

    Scoped to one record and to this course's own placements, so a quiz failed
    in another course -- or under another registration -- cannot withhold this
    completion. Keyed on the placement, so passing one of two placements of the
    same quiz leaves the other listed.

    Counts the same placements the stored percentage counts and reads the same
    completion rows, so the finish page and the percentage beside it can never
    disagree about what is done.
    """
    completable = [
        (index, item)
        for index, item in enumerate(course.viewable_collection_items(), start=1)
        if item.child is not None and item.child.content_type in ("TOPIC", "FORM")
    ]
    if not completable:
        return []

    completed_item_ids = completed_collection_item_ids(course_progress)
    outstanding = [
        (index, item)
        for index, item in completable
        if item.id not in completed_item_ids
    ]
    if not outstanding:
        return []

    # A sitting that finished but did not pass is the one case the page can offer
    # as a retry; everything else is still to be started.
    attempts = list(
        CourseFormAttempt.objects.filter(
            course_progress=course_progress,
            collection_item_id__in=[item.id for _index, item in outstanding],
        ).select_related("form_progress__form")
    )
    sat_item_ids = {
        attempt.collection_item_id
        for attempt in attempts
        if attempt.form_progress.completed_time is not None
    }
    # A sitting still open can be carried on with, whatever the limit says.
    open_item_ids = {
        attempt.collection_item_id
        for attempt in attempts
        if attempt.form_progress.completed_time is None
    }
    spent_item_ids = _out_of_attempts_item_ids(
        course_progress,
        [
            attempt
            for attempt in attempts
            if attempt.collection_item_id in sat_item_ids - open_item_ids
        ],
        timezone.now(),
    )

    return [
        OutstandingItem(
            index=index,
            content=cast("Topic | Form", item.child),
            # form_start only for a re-sit, where the learner has already
            # committed to sitting the quiz once. It is a writing view -- it
            # mints an attempt on GET -- so offering it for a form never
            # started would let merely following the link and backing out
            # leave an empty attempt behind, which a submit-on-exit form later
            # finalises into a sitting the learner never took. Everything else
            # goes to the read-only start screen.
            url=reverse(
                "learner_interface:form_start"
                if item.id in sat_item_ids
                else "learner_interface:view_course_item",
                kwargs={"course_slug": course.slug, "index": index},
            ),
            is_retry=item.id in sat_item_ids,
            out_of_attempts=item.id in spent_item_ids,
        )
        for index, item in outstanding
    ]


def get_content_status(
    collection_item: ContentCollectionItem,
    next_status: str,
    topic_progress_map: dict[uuid.UUID, TopicProgress],
    form_placement_map: dict[uuid.UUID, FormPlacementProgress],
) -> tuple[str, str]:
    """
    Get the status for one placement based on the learner's progress.

    Progress is read from ``topic_progress_map`` / ``form_placement_map`` (keyed
    by collection item id), which the caller bulk-fetches once via
    ``_fetch_player_progress_maps`` so this runs without per-item queries.

    Returns tuple of (status, updated_next_status)
    """
    content_item = collection_item.child
    if isinstance(content_item, Topic):
        topic_progress = topic_progress_map.get(collection_item.id)

        if topic_progress and topic_progress.complete_time:
            return COMPLETE, READY
        elif topic_progress:
            return IN_PROGRESS, BLOCKED
        elif next_status == READY:
            return READY, BLOCKED
        else:
            return BLOCKED, BLOCKED

    elif isinstance(content_item, Form):
        placement = form_placement_map.get(collection_item.id)

        if placement and placement.is_complete:
            # Finished wins over a re-sit in flight: beginning another attempt at
            # a quiz already passed must not un-complete the placement, and must
            # not relock what the pass unlocked.
            return COMPLETE, READY
        elif placement and placement.has_open_attempt:
            return IN_PROGRESS, BLOCKED
        elif placement and placement.has_completed_attempt:
            # Sat, finished, and not complete: the deciding sitting failed.
            return FAILED, BLOCKED
        elif next_status == READY:
            return READY, BLOCKED
        else:
            return BLOCKED, BLOCKED

    elif isinstance(content_item, CoursePart):
        # For course parts, recursively check children's completion status.
        # Collection items, not children(): the recursion reads the same
        # placement-keyed maps, so discarding the rows one level down would
        # silently read every nested item as "not started". Retired children
        # are left out so they never hold a part short of complete.
        part_items = live_collection_items(content_item)
        if not part_items:
            # Empty course part - treat as complete
            return COMPLETE, READY

        # Check the status of all children
        child_statuses = []
        temp_next_status = next_status

        for part_item in part_items:
            child_status, temp_next_status = get_content_status(
                part_item, temp_next_status, topic_progress_map, form_placement_map
            )
            child_statuses.append(child_status)

        part_status = derive_part_status(child_statuses)
        return part_status, READY if part_status == COMPLETE else BLOCKED

    else:
        # For courses, check if all direct children are complete
        # TODO: implement proper recursive course completion checking
        if next_status == READY:
            return READY, BLOCKED
        else:
            return BLOCKED, BLOCKED


def get_is_registered(user: RequestUser, course: Course) -> bool:
    """Check if user is registered for the course (directly or via cohort).

    Delegates to learner_management.utils.is_registered_for_course, which is the
    shared implementation also used by course_access.backends. Kept here as a thin
    wrapper so existing callers in learner_interface don't need to change.
    """
    from freedom_ls.learner_management.utils import is_registered_for_course

    return is_registered_for_course(user, course)


def get_course_registrations(user: RequestUser) -> list[Course]:
    """Get all courses a user is registered for (directly or via cohort)."""
    return list(
        Course.objects.not_retired()
        .annotate(_is_registered=is_registered_for_course_expression(user))
        .filter(_is_registered=True)
    )


def get_resume_index(user: RequestUser, course: Course) -> int:
    """Return the 1-based index in ``course.viewable_items()`` to resume at.

    Reads the resume pointer off the record the learner's resolved registration
    names, so someone holding two records for one course comes back to where
    they left off under the registration they are studying through.

    Falls back to the first item when there is no record, nothing recorded, or
    the recorded placement is no longer viewable (deleted, unpublished, or
    removed from the course). Comparing placement ids means no FK resolve.
    """
    if not user.is_authenticated:
        return 1
    progress = course_progress_for(cast("User", user), course)
    if progress is None or progress.last_accessed_item_id is None:
        return 1
    index_by_collection_item_id = {
        item.id: n for n, item in enumerate(course.viewable_collection_items(), start=1)
    }
    return index_by_collection_item_id.get(progress.last_accessed_item_id, 1)


def get_item_part(course: Course, current_item: Topic | Form) -> CoursePart | None:
    """Return the ``CoursePart`` that directly contains ``current_item``, or None.

    Walks the course's live collection items (the same traversal the index build
    uses) and checks each live ``CoursePart``'s direct live children in memory —
    no extra queries per item. Top-level items (not inside any part) return None.
    """
    for course_item in live_collection_items(course):
        child = course_item.child
        if isinstance(child, CoursePart):
            for part_item in live_collection_items(child):
                part_child = part_item.child
                if (
                    type(part_child) is type(current_item)
                    and part_child.pk == current_item.pk
                ):
                    return child
    return None


def _fetch_player_progress_maps(
    course_progress: CourseProgress | None,
    viewable_collection_items: list[ContentCollectionItem],
    now: datetime,
) -> tuple[dict[uuid.UUID, TopicProgress], dict[uuid.UUID, FormPlacementProgress]]:
    """Bulk-fetch one record's progress for all viewable placements, in two queries.

    Returns (topic_progress_by_collection_item_id,
    form_placement_progress_by_collection_item_id). Both key on the **collection
    item**, not on the topic or form: one topic can be placed twice in a course
    and each placement is answered separately, so a content-keyed map would
    show both positions the same status.

    Which sitting decides a form placement is not settled here. The attempts are
    fetched once and handed to ``completed_form_item_ids``, the same rule the
    stored percentage and the finish page read, so the outline cannot come to a
    different view of what the learner has finished. What is settled here is only
    what that rule does not describe: whether there is a sitting in flight, and
    whether there has ever been a finished one.

    ``select_related("form_progress__form")`` so ``FormProgress.passed()`` reads
    ``form.quiz_pass_percentage`` / ``form.strategy`` without a per-quiz query.
    """
    topic_map: dict[uuid.UUID, TopicProgress] = {}
    form_map: dict[uuid.UUID, FormPlacementProgress] = {}
    if course_progress is None or not viewable_collection_items:
        return topic_map, form_map

    collection_item_ids = [item.id for item in viewable_collection_items]

    for tp in TopicProgress.objects.filter(
        course_progress=course_progress, collection_item_id__in=collection_item_ids
    ):
        topic_map[tp.collection_item_id] = tp

    attempts = list(
        CourseFormAttempt.objects.filter(
            course_progress=course_progress,
            collection_item_id__in=collection_item_ids,
        ).select_related("form_progress__form")
    )
    complete_item_ids = completed_form_item_ids(attempts)
    open_item_ids: set[uuid.UUID] = set()
    sat_item_ids: set[uuid.UUID] = set()
    for attempt in attempts:
        if attempt.form_progress.completed_time is None:
            open_item_ids.add(attempt.collection_item_id)
        else:
            sat_item_ids.add(attempt.collection_item_id)

    failed_item_ids = sat_item_ids - open_item_ids - complete_item_ids
    spent_item_ids = _out_of_attempts_item_ids(
        course_progress,
        [
            attempt
            for attempt in attempts
            if attempt.collection_item_id in failed_item_ids
        ],
        now,
    )
    for collection_item_id in open_item_ids | sat_item_ids:
        form_map[collection_item_id] = FormPlacementProgress(
            is_complete=collection_item_id in complete_item_ids,
            has_open_attempt=collection_item_id in open_item_ids,
            has_completed_attempt=collection_item_id in sat_item_ids,
            out_of_attempts=collection_item_id in spent_item_ids,
        )

    return topic_map, form_map


def _out_of_attempts_item_ids(
    course_progress: CourseProgress,
    failed_attempts: list[CourseFormAttempt],
    now: datetime,
) -> set[uuid.UUID]:
    """The failed placements whose attempt limit refuses another sitting.

    ``failed_attempts`` are the completed sittings at placements sat and failed with
    no sitting open. Extra attempts are read only when one of them caps sittings, so
    a course with no such quiz pays no query."""
    sittings: dict[uuid.UUID, list[FormProgress]] = {}
    for attempt in failed_attempts:
        if attempt.form_progress.form.max_attempts > 0:
            sittings.setdefault(
                cast("uuid.UUID", attempt.collection_item_id), []
            ).append(attempt.form_progress)
    if not sittings:
        return set()
    extras = load_extra_attempts_for([course_progress.pk]).get(course_progress.pk, {})
    spent: set[uuid.UUID] = set()
    for collection_item_id, placed in sittings.items():
        placed.sort(
            key=lambda sitting: cast("datetime", sitting.completed_time), reverse=True
        )
        decision = decide_attempt(
            placed[0].form,
            placed,
            now,
            extras.get(collection_item_id, NO_EXTRA_ATTEMPTS),
        )
        if decision.refusal == AttemptRefusal.NO_ATTEMPTS_LEFT:
            spent.add(collection_item_id)
    return spent


def get_course_index(
    user: RequestUser,
    course: Course,
    current_index: int | None = None,
    *,
    can_access_content: bool,
    course_progress: CourseProgress | None | Unresolved = UNRESOLVED,
    course_deadlines: CourseDeadlines | None = None,
    deadline_policy: ResolvedDeadlinePolicy | None = None,
    now: datetime | None = None,
    outline_mode: OutlineMode = OutlineMode.FULL,
) -> list[dict]:
    """
    Generate an index of course children with their status and metadata.

    ``can_access_content`` must be supplied by the caller from
    ``get_course_access_backend().get_access(...).can_access_content`` — the
    backend is never called here so that it runs once per request in the view
    layer. When False, all items are rendered as BLOCKED (no progress fetched).

    ``course_progress`` is the record the statuses are read from. A caller that
    has already resolved one passes it so the request does not resolve it
    twice; passing ``None`` means "there is no record", which is not the same
    as leaving it out.

    ``course_deadlines`` is the learner's resolved deadlines for the course; each
    item row carries its ``due_at`` and ``is_overdue`` against ``now`` (defaulting
    to the current time). Without it no row carries a date. ``deadline_policy`` is
    the policy resolved for the same record, and decides whether ``is_overdue``
    shows; a caller passes both or neither.

    ``outline_mode`` reads progress without content access for an ended or paused
    learner; see ``OutlineMode`` for what each mode withholds.

    Returns a list of dictionaries with title, status, url, type, and optionally children.
    """
    # Bulk-fetch per-item progress once (two queries) instead of one per item.
    # Only needed when the learner can access content: users without access get
    # forced-BLOCKED rows and get_content_status is never called.
    # can_access_content already implies an authenticated, registered user for
    # the default backend.
    topic_progress_map: dict[uuid.UUID, TopicProgress] = {}
    form_placement_map: dict[uuid.UUID, FormPlacementProgress] = {}
    reads_progress = can_access_content or outline_mode is not OutlineMode.FULL
    now = now or timezone.now()
    if reads_progress and user.is_authenticated:
        if isinstance(course_progress, Unresolved):
            # can_access_content implies an authenticated, registered user (it
            # comes from the backend decision), so the cast to User is safe here.
            course_progress = course_progress_for(cast("User", user), course)
        topic_progress_map, form_placement_map = _fetch_player_progress_maps(
            course_progress, course.viewable_collection_items(), now
        )

    children: list[dict] = []
    next_status = READY  # First item starts as READY
    global_index = (
        0  # Running count of viewable items consumed (CourseParts are skipped)
    )

    for collection_item in live_collection_items(course):
        child_dict, next_status, items_added = create_child_dict_with_flattened_index(
            collection_item,
            course,
            global_index,
            next_status,
            can_access_content,
            topic_progress_map,
            form_placement_map,
            current_index=current_index,
            course_deadlines=course_deadlines,
            deadline_policy=deadline_policy,
            now=now,
            outline_mode=outline_mode,
        )
        position = len(children) + 1
        child_dict["position"] = position
        for part_child_dict in child_dict.get("children", []):
            part_child_dict["position"] = position
        children.append(child_dict)
        global_index += items_added

    return children


def current_entry(course_index: list[dict]) -> dict | None:
    """The row ``get_course_index`` marked ``is_current``, or None.

    Searches the top level and one level into a CoursePart's children, the only two
    places is_current is ever set.
    """
    for entry in course_index:
        if entry.get("is_current"):
            return entry
        for child in entry.get("children", []):
            if child.get("is_current"):
                return cast("dict", child)
    return None


def mark_current_started(course_index: list[dict]) -> list[dict]:
    """``course_index`` as a rebuild reads it once the current topic has a progress row.

    A READY current row becomes IN_PROGRESS, and the part holding it is re-derived: its
    status, and the child its row links to, which is the first one under way. A row in any
    other status already has its row, so nothing changes. The rows after the current one
    were BLOCKED behind it already, so they stay as they are. Only for a full outline
    (``OutlineMode.FULL``), the only mode a learner reaches a topic's first visit in.
    Edits the rows in place and returns them.
    """
    for entry in course_index:
        children = entry.get("children")
        if children is None:
            continue
        if entry.get("contains_current"):
            current = next(child for child in children if child["is_current"])
            if current["status"] == READY:
                current["status"] = IN_PROGRESS
                entry["status"] = derive_part_status(
                    [child["status"] for child in children]
                )
                entry["url"] = next(
                    child["url"] for child in children if child["status"] == IN_PROGRESS
                )
            return course_index
    current = current_entry(course_index)
    if current is not None and current["status"] == READY:
        current["status"] = IN_PROGRESS
    return course_index


def outline_step_rows(
    course_index: list[dict], indices: tuple[int, ...]
) -> list[tuple[dict, dict | None]]:
    """The rows a step between items changes, each with the part row it sits in.

    One pair per index, in the order given. A part row is listed once, with the first
    row that sits in it, so a step inside one part sends its header once. An index that
    is not an item row of this index returns an empty list, so a caller never renders
    a step from a row it cannot name.
    """
    located: dict[int, tuple[dict, dict | None]] = {}
    for entry in course_index:
        if entry.get("type") == "COURSE_PART":
            for child in entry.get("children", []):
                located[child["index"]] = (child, entry)
        elif "index" in entry:
            located[entry["index"]] = (entry, None)
    if any(index not in located for index in indices):
        return []
    steps: list[tuple[dict, dict | None]] = []
    listed_parts: list[dict] = []
    for index in indices:
        row, part = located[index]
        if part is not None:
            if any(part is listed for listed in listed_parts):
                part = None
            else:
                listed_parts.append(part)
        steps.append((row, part))
    return steps


def item_rows(course_index: list[dict]) -> list[dict]:
    """The item rows in the order the learner reads the outline.

    Walks the top level and one level into a CoursePart's children, the only two places
    an item row lives. A part's own row is passed over: its children carry the items.
    """
    rows: list[dict] = []
    for entry in course_index:
        children = entry.get("children")
        rows.extend(children if children is not None else [entry])
    return rows


def reached_entry(course_index: list[dict]) -> dict | None:
    """The row of the collection item the learner should be working on, or None.

    An item under way comes first, then the first one ready to open, then a quiz
    waiting for a re-sit. A failed quiz with no attempts left is passed over: the
    learner cannot start it. This is not the resume target: get_resume_index gives
    the item the learner last opened, which may sit behind or ahead of this one.
    A row without a url cannot be opened, so it never qualifies. Reads only the
    rows it is given.
    """
    rows = [row for row in item_rows(course_index) if row.get("url")]
    for status in (IN_PROGRESS, READY, FAILED):
        row = next(
            (
                row
                for row in rows
                if row["status"] == status and not row.get("out_of_attempts")
            ),
            None,
        )
        if row is not None:
            return row
    return None


def _neighbour_entry(course_index: list[dict], step: int) -> dict | None:
    rows = item_rows(course_index)
    for position, row in enumerate(rows):
        if row.get("is_current"):
            neighbour = position + step
            return rows[neighbour] if 0 <= neighbour < len(rows) else None
    return None


def next_entry(course_index: list[dict]) -> dict | None:
    """The item row after the one marked ``is_current``, or None when no row is current
    or the current one is last."""
    return _neighbour_entry(course_index, 1)


def previous_entry(course_index: list[dict]) -> dict | None:
    """The item row before the one marked ``is_current``, or None when no row is current
    or the current one is first."""
    return _neighbour_entry(course_index, -1)


def current_entry_status(course_index: list[dict]) -> str | None:
    """Status of the row ``get_course_index`` marked ``is_current``, or None.

    Reading the status straight off the index the learner is shown is what stops
    the player's idea of "allowed" and the table of contents' idea of "Locked"
    from drifting apart again. Searches the top level and one level into a
    CoursePart's children, the only two places is_current is ever set.

    None means the index carried no current row, which callers must read as *not*
    blocked. Sequential unlock is a pedagogical gate, not a confidentiality one --
    the access backend owns that -- so an unexpected index shape must never strand
    a learner outside their own course.
    """
    entry = current_entry(course_index)
    return cast("str", entry["status"]) if entry is not None else None


# The statuses of a row the learner can still work on, so the only ones that can close.
_UNFINISHED_STATUSES = (READY, IN_PROGRESS, FAILED)


def shows_close_date(entry: dict | None, now: datetime) -> bool:
    """Whether the item page names the entry's close date: its deadline has passed
    and it can still be worked on. Read off the date, not the tier, because a past
    deadline that is not marked overdue has the tier of a coming one."""
    return (
        entry is not None
        and entry["status"] in _UNFINISHED_STATUSES
        and entry["due_at"] is not None
        and entry["due_at"] <= now
        and entry["closes_at"] is not None
        and not entry["is_closed"]
    )


class DeadlineTier(StrEnum):
    UPCOMING = "UPCOMING"
    TODAY = "TODAY"
    MISSED = "MISSED"
    CLOSED = "CLOSED"


def deadline_tier(
    due_at: datetime,
    *,
    is_overdue: bool,
    is_closed: bool,
    now: datetime,
    zone: ZoneInfo,
) -> DeadlineTier:
    """How urgent an unfinished deadline looks.

    Closed outranks missed, and missed outranks today. "Today" is judged in the site
    zone, the zone an undated deadline's end of day is fixed in, so a learner elsewhere
    can read "Today" on a date their browser calls tomorrow. A past deadline whose
    policy does not mark it overdue is upcoming: that switch suppresses every late mark."""
    if is_closed:
        return DeadlineTier.CLOSED
    if is_overdue:
        return DeadlineTier.MISSED
    if now < due_at and due_at.astimezone(zone).date() == now.astimezone(zone).date():
        return DeadlineTier.TODAY
    return DeadlineTier.UPCOMING


class DeadlineKeys(TypedDict):
    collection_item_id: uuid.UUID
    due_at: datetime | None
    is_overdue: bool
    closes_at: datetime | None
    is_closed: bool
    deadline_tier: DeadlineTier | None


def _deadline_keys(
    collection_item: ContentCollectionItem,
    status: str,
    course_deadlines: CourseDeadlines | None,
    deadline_policy: ResolvedDeadlinePolicy | None,
    now: datetime,
) -> DeadlineKeys:
    """The due instant, close instant and their flags for one row. A completed row is never
    overdue or closed, a withheld row is never closed, and a caller that resolved no
    deadlines gets None and False."""
    keys = DeadlineKeys(
        collection_item_id=collection_item.pk,
        due_at=None,
        is_overdue=False,
        closes_at=None,
        is_closed=False,
        deadline_tier=None,
    )
    if course_deadlines is None:
        return keys
    resolved = course_deadlines.items.get(collection_item.pk)
    if resolved is None:
        return keys
    if deadline_policy is None:
        raise ValueError(
            "Deadlines are resolved from a record, so its policy comes too."
        )
    keys["due_at"] = resolved.due_at
    keys["is_overdue"] = shows_overdue(
        resolved, deadline_policy, status == COMPLETE, now
    )
    closes_at = close_instant(resolved, deadline_policy)
    # Only a row sequential unlock offers can close; a withheld row stays locked
    # past its close instant and carries no closed mark anywhere it is drawn.
    keys["is_closed"] = status in _UNFINISHED_STATUSES and is_closed(
        resolved, deadline_policy, status == COMPLETE, now
    )
    # A close instant already behind us is only worth naming on a closed row, so a
    # withheld row past it is not told it "Closes" in the past.
    if keys["is_closed"] or (closes_at is not None and closes_at > now):
        keys["closes_at"] = closes_at
    keys["deadline_tier"] = (
        deadline_tier(
            resolved.due_at,
            is_overdue=keys["is_overdue"],
            is_closed=keys["is_closed"],
            now=now,
            zone=course_deadlines.zone,
        )
        if resolved.due_at is not None and status != COMPLETE
        else None
    )
    return keys


def _closed_if_past_close(status: str, keys: DeadlineKeys) -> str:
    """CLOSED for an open row past its close instant, otherwise the status unchanged.

    A BLOCKED row is never marked closed, so sequential unlock still decides what is
    withheld. A closed row keeps its url: the player renders the closed notice there.
    ``next_status`` is untouched by this, so a closed item unlocks nothing after it."""
    return CLOSED if keys["is_closed"] else status


_URL_INDEX_PLACEHOLDER = 987654321


def _item_url_for(course: Course) -> Callable[[int], str]:
    """A function giving the player URL of this course's item at a 1-based index.

    Reverses the URL once and formats the index into it, so an outline of hundreds of rows
    does not pay for a ``reverse()`` each."""
    prefix, suffix = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": _URL_INDEX_PLACEHOLDER},
    ).rsplit(str(_URL_INDEX_PLACEHOLDER), 1)
    return lambda index: f"{prefix}{index}{suffix}"


def create_child_dict_with_flattened_index(
    collection_item: ContentCollectionItem,
    course: Course,
    start_index: int,
    next_status: str,
    can_access_content: bool,
    topic_progress_map: dict[uuid.UUID, TopicProgress],
    form_placement_map: dict[uuid.UUID, FormPlacementProgress],
    current_index: int | None = None,
    course_deadlines: CourseDeadlines | None = None,
    deadline_policy: ResolvedDeadlinePolicy | None = None,
    now: datetime | None = None,
    outline_mode: OutlineMode = OutlineMode.FULL,
) -> tuple[dict, str, int]:
    """
    Create a child dict with proper flattened indices for nested items.

    ``can_access_content`` drives item status: False → all items BLOCKED (no URLs);
    True → progress-aware status. The caller supplies this from the backend decision.

    When ``current_index`` (a 1-based viewable index) is supplied, the matching
    item dict is marked ``is_current=True`` and the containing CoursePart dict is
    marked ``contains_current=True`` so the TOC can highlight the current item
    and auto-expand its part.

    ``outline_mode`` reads progress without content access for an ended or paused
    learner and withholds rows as ``OutlineMode`` describes.

    Returns tuple of (child_dict, updated_next_status, number_of_items_added)
    """
    now = now or timezone.now()
    item_url = _item_url_for(course)
    content_item = cast("Topic | Form | CoursePart", collection_item.child)
    reads_progress = can_access_content or outline_mode is not OutlineMode.FULL
    row_deadlines = None if outline_mode is OutlineMode.PAUSED else course_deadlines

    # Handle CoursePart specially - don't calculate its status yet, process children first
    if isinstance(content_item, CoursePart):
        # CourseParts do not consume a URL slot in the viewable-only index space.
        items_added = 0
        part_items = live_collection_items(content_item)
        part_children_dicts: list[dict] = []
        part_next_status = next_status  # Use the incoming next_status for children

        # Calculate status and URL for each child of the CoursePart
        for part_item in part_items:
            part_child = cast("Topic | Form | CoursePart", part_item.child)
            if isinstance(part_child, CoursePart):
                # Defensive: today's data model does not nest parts; skip URL allocation
                # for any unexpected nested CoursePart and let status logic ignore it.
                continue
            if reads_progress:
                child_status, part_next_status = get_content_status(
                    part_item,
                    part_next_status,
                    topic_progress_map,
                    form_placement_map,
                )
                child_url = item_url(start_index + items_added + 1)
            else:
                child_status = BLOCKED
                child_url = ""
            child_status = _status_in_outline(child_status, outline_mode)

            keys = _deadline_keys(
                part_item, child_status, row_deadlines, deadline_policy, now
            )
            child_status = _closed_if_past_close(child_status, keys)
            part_child_index = start_index + items_added + 1
            part_child_dict = {
                "title": part_child.title,
                "type": part_child.content_type,
                "url": _row_url(child_url, child_status, outline_mode),
                "status": child_status,
                "index": part_child_index,
                "child_position": len(part_children_dicts) + 1,
                "is_current": current_index == part_child_index,
                **keys,
            }
            part_children_dicts.append(part_child_dict)
            items_added += 1

        # Summarise the CoursePart, then pick where its row links to. These are
        # separate questions -- a part is labelled by everything its children
        # say, but routed to the one child the learner should open next -- so
        # taking the label off the routing branch would let a part row
        # contradict the rows beneath it. They stay in step all the same:
        # derive_part_status only reads "open" while some child is, which is
        # exactly when the chain below finds a url.
        status = derive_part_status([c["status"] for c in part_children_dicts])
        url = ""

        if part_children_dicts:
            # Resume-aware routing: the first IN_PROGRESS child (so a returning
            # learner lands where they left off), then the first READY child, then
            # the first child still needing a re-sit, then the first child once
            # everything is complete. BLOCKED children are never routed to, since
            # they carry no url of their own -- which is what a part whose first
            # child is withheld would otherwise link to.
            in_progress_child = next(
                (c for c in part_children_dicts if c["status"] == IN_PROGRESS), None
            )
            ready_child = next(
                (c for c in part_children_dicts if c["status"] == READY), None
            )
            failed_child = next(
                (c for c in part_children_dicts if c["status"] == FAILED), None
            )
            if outline_mode is not OutlineMode.FULL:
                # Only COMPLETE children can carry a url here, so the part opens the
                # first finished one and nothing when none is, or when the outline is
                # paused and no child is linked.
                complete_child = next(
                    (c for c in part_children_dicts if c["status"] == COMPLETE), None
                )
                url = complete_child["url"] if complete_child else ""
            elif in_progress_child:
                url = in_progress_child["url"]
            elif ready_child:
                url = ready_child["url"]
            elif failed_child:
                # The quiz itself stays reachable so it can be retried, and a part
                # row with no url would deny what its own child allows.
                url = failed_child["url"]
            elif status == COMPLETE:
                url = part_children_dicts[0]["url"]
            # A CLOSED part keeps no url: its closed children are reached from
            # their own rows.

        child_dict = {
            "title": content_item.title,
            "status": status,
            "url": url or None,
            "type": content_item.content_type,
            "children": part_children_dicts,
            "contains_current": any(c.get("is_current") for c in part_children_dicts),
            "collection_item_id": collection_item.pk,
        }

        # Update next_status based on the last child's processing
        next_status = part_next_status

    else:
        # Regular content item (Topic, Form, etc.)
        items_added = 1
        if reads_progress:
            status, next_status = get_content_status(
                collection_item, next_status, topic_progress_map, form_placement_map
            )
            url = item_url(start_index + 1)
        else:
            status = BLOCKED
            url = ""
        status = _status_in_outline(status, outline_mode)

        keys = _deadline_keys(
            collection_item, status, row_deadlines, deadline_policy, now
        )
        status = _closed_if_past_close(status, keys)
        placement = form_placement_map.get(collection_item.pk)
        child_dict = {
            "title": content_item.title,
            "status": status,
            "url": _row_url(url, status, outline_mode),
            "type": content_item.content_type,
            "index": start_index + 1,
            "is_current": current_index == start_index + 1,
            "out_of_attempts": status == FAILED
            and placement is not None
            and placement.out_of_attempts,
            **keys,
        }

    return child_dict, next_status, items_added


def form_onward_button(
    form: Form,
    completed_attempt: FormProgress,
    is_last_item: bool,
    *,
    retry_ruled_out: bool = False,
) -> dict[str, str | bool] | None:
    """
    The button that takes a learner on from a form they completed.

    The form's start page and its results page both read it. None for a failed
    quiz: the item after it is BLOCKED, so a Next button would bounce the learner
    to the course detail page. The exception is a failed last quiz whose caller
    says `retry_ruled_out`: nothing after it is locked, so the course can finish.
    """
    failed = quiz_verdict(form, completed_attempt) is False
    if failed and not (is_last_item and retry_ruled_out):
        return None
    if is_last_item:
        return {"text": "Finish Course", "action": "finish_course"}
    return {"text": "Next", "action": "next"}


def form_start_page_buttons(
    form: Form,
    incomplete_form_progress: FormProgress | None,
    completed_form_progress: QuerySet[FormProgress],
    is_last_item: bool,
    *,
    decision: AttemptDecision | None,
) -> list[dict[str, str | bool]]:
    """
    Determine which buttons to show on the form start page.

    Returns a list of button dicts with 'text' and 'action' keys. `decision` is
    the attempt limit's verdict for an attempt-limited quiz, None for any other form.
    """
    buttons: list[dict[str, str | bool]] = []
    quiz = is_quiz(form)

    # If user has incomplete progress, show Continue button
    if incomplete_form_progress:
        text = "Continue quiz" if quiz else "Continue"
        buttons.append({"text": text, "action": "continue"})
        return buttons

    # Check if there's any completed progress
    latest_completed = completed_form_progress.first()

    if latest_completed:
        onward = form_onward_button(form, latest_completed, is_last_item)
        if onward is not None:
            buttons.append(onward)
        else:
            # A failed quiz offers only a retry.
            refusal = decision.refusal if decision is not None else None
            if refusal == AttemptRefusal.WAITING:
                buttons.append(
                    {"text": "Retry quiz", "action": "try_again", "wait": True}
                )
            elif refusal != AttemptRefusal.NO_ATTEMPTS_LEFT:
                buttons.append({"text": "Retry quiz", "action": "try_again"})
    else:
        # No progress at all - show Start button
        text = "Start quiz" if quiz else "Start"
        buttons.append({"text": text, "action": "start"})

    return buttons


def get_all_courses() -> QuerySet[Course]:
    """Get all live courses, with their organisations prefetched.

    Every listing names a course's organisation, so the prefetch lives on the
    shared base.
    """
    return Course.objects.not_retired().prefetch_related("organisations")


def get_completed_courses(user: RequestUser) -> list[Course]:
    """Get completed courses for a user. Returns empty list for anonymous users.

    Completion is read from the record the learner's resolved registration
    names. A learner holding two records for one course has finished it only if
    the one they are studying through says so, and the course is listed once
    either way. Sorted most recently completed first, for the learning
    history section.
    """
    if not user.is_authenticated:
        return []
    all_registered = get_course_registrations(user)
    if not all_registered:
        return []
    records = course_progress_by_course_for(cast("User", user), all_registered)
    completed = []
    for course in all_registered:
        course_progress = records.get(course.id)
        if course_progress is None or course_progress.completed_time is None:
            continue
        setattr(course, "completed_time", course_progress.completed_time)  # noqa: B010
        completed.append(course)
    completed.sort(key=_completed_sort_key)
    return completed


def _completed_sort_key(course: Course) -> float:
    """Order completed courses most recently completed first."""
    completed_time: datetime | None = getattr(course, "completed_time", None)
    return -completed_time.timestamp() if completed_time is not None else 0.0


def _in_progress_sort_key(course: Course) -> tuple[int, float, str]:
    """Order in-progress courses: started before unstarted, each bucket newest first.

    Started courses (bucket 0) rank by their most recent activity, so a
    course the learner is mid-way through never gets buried by one they have
    only just registered for. Unstarted courses (bucket 1) rank by
    registration date, newest first. Neither ever mixes with a course that
    has no registration record at all (bucket 2). ``slug`` breaks ties so the
    order is total and stable across renders.
    """
    started_at: datetime | None = getattr(course, "started_at", None)
    last_accessed_time: datetime | None = getattr(course, "last_accessed_time", None)
    registered_at: datetime | None = getattr(course, "registered_at", None)
    if started_at is not None:
        reference_time = last_accessed_time or started_at
        return (0, -reference_time.timestamp(), course.slug)
    if registered_at is not None:
        return (1, -registered_at.timestamp(), course.slug)
    return (2, 0.0, course.slug)


def get_current_courses(user: RequestUser) -> list[Course]:
    """Get current (in-progress) courses for a user. Returns empty list for anonymous users.

    The percentage stamped on each course comes from the resolved record, so a
    learner holding two records for one course sees the one they are studying
    through -- and sees the course once, not once per record. Sorted with
    ``_in_progress_sort_key``, so a bulk cohort registration cannot bury the
    course the learner is actually reading.
    """
    if not user.is_authenticated:
        return []
    all_registered = get_course_registrations(user)
    if not all_registered:
        return []

    records = course_progress_by_course_for(cast("User", user), all_registered)

    current = []
    for course in all_registered:
        course_progress = records.get(course.id)

        # Only include non-completed courses
        if course_progress and course_progress.completed_time:
            continue

        percentage = course_progress.progress_percentage if course_progress else 0
        setattr(course, "progress_percentage", percentage)  # noqa: B010
        setattr(  # noqa: B010
            course,
            "started_at",
            course_progress.started_at if course_progress else None,
        )
        setattr(  # noqa: B010
            course,
            "last_accessed_time",
            course_progress.last_accessed_time if course_progress else None,
        )
        setattr(  # noqa: B010
            course,
            "registered_at",
            course_progress.created_at if course_progress else None,
        )
        stamp_card_organisation(
            course, course_progress.learner.organisation if course_progress else None
        )
        current.append(course)

    current.sort(key=_in_progress_sort_key)
    return current


def get_form_for_index(
    course: Course, index: int, viewable_items: list | None = None
) -> Form:
    """Return the Form at the given 1-based index in a course's viewable items.

    Raises Http404 if the index is out of range or the item at that index is not a Form.
    Centralises the repeated index-validation guard from the form views.

    Pass ``viewable_items`` to reuse an already-fetched list (``viewable_items()``
    is not cached) — callers that also need the list themselves avoid a second query.
    """
    if viewable_items is None:
        viewable_items = course.viewable_items()
    if index < 1 or index > len(viewable_items):
        raise Http404("No course item at this index.")
    item = viewable_items[index - 1]
    if not isinstance(item, Form):
        raise Http404("Course item at this index is not a form.")
    return item


def get_collection_item_for_index(
    course: Course,
    index: int,
    viewable_collection_items: list[ContentCollectionItem] | None = None,
) -> ContentCollectionItem:
    """Return the collection item at the given 1-based index, or raise Http404."""
    if viewable_collection_items is None:
        viewable_collection_items = course.viewable_collection_items()
    if index < 1 or index > len(viewable_collection_items):
        raise Http404("No course item at this index.")
    return viewable_collection_items[index - 1]


def index_for_collection_item(
    course: Course,
    collection_item: ContentCollectionItem,
    viewable_collection_items: list[ContentCollectionItem] | None = None,
) -> int | None:
    """The 1-based index of `collection_item` in the course, or None when it is
    not among the course's viewable items.

    The reverse of `get_collection_item_for_index`, numbering placements the way
    the learner views do.
    """
    if viewable_collection_items is None:
        viewable_collection_items = course.viewable_collection_items()
    for index, item in enumerate(viewable_collection_items, start=1):
        if item.pk == collection_item.pk:
            return index
    return None


def get_form_collection_item_for_index(
    course: Course,
    index: int,
    viewable_collection_items: list[ContentCollectionItem] | None = None,
) -> ContentCollectionItem:
    """Return the collection item placing a Form at the given 1-based index.

    The form is ``.child``. Attempts key on the placement rather than on the
    form, because one form can be placed twice in a course and each placement
    is answered separately -- so the views that read or write attempts need
    the row, not just the form.

    Positionally identical to ``get_form_for_index``: both index into the same
    ordered sequence, and both raise the same Http404s.
    """
    collection_item = get_collection_item_for_index(
        course, index, viewable_collection_items
    )
    if not isinstance(collection_item.child, Form):
        raise Http404("Course item at this index is not a form.")
    return collection_item


def get_course_listing(
    user: RequestUser,
    visible_courses: QuerySet[Course] | None = None,
) -> list[CourseListingEntry]:
    """Build the all-courses listing for the learner interface.

    ``visible_courses`` may be passed by the caller (already filtered through
    ``backend.filter_visible``) to avoid a second queryset. When omitted, falls
    back to ``get_all_courses()`` — callers that don't need backend filtering
    (e.g. anonymous users) are unaffected.

    Returns one :class:`CourseListingEntry` per available course, pairing each
    course with the user's status and progress so the courses page can render
    every course in a single list regardless of registration state.

    The status of each entry is one of:

    - ``NOT_REGISTERED`` — the user is not registered for the course (always
      the case for anonymous users, who see every course at 0%).
    - ``REGISTERED`` — registered but no progress recorded yet (0%).
    - ``IN_PROGRESS`` — registered with some progress and not yet complete.
    - ``COMPLETE`` — registered and the course has a ``completed_time``.
    - ``COMING_SOON`` — the course is coming-soon and the learner is not registered
      for it (shows the express-interest affordance). Registered learners keep their
      registration-derived status, since coming-soon exempts already-registered users.

    ``access_badge`` on each entry comes from the access backend's config-only
    ``get_access_badge`` signal (one call per course, no per-user registration
    queries) — so the catalogue does not scale registration lookups with course
    count. The backend owns the badge copy; templates never call the backend.

    Used by the all-courses view (see ``views.py``) to populate the listing.
    """
    from freedom_ls.course_access.loader import get_course_access_backend
    from freedom_ls.course_access.overrides import is_coming_soon_for_display

    backend = get_course_access_backend()
    courses = visible_courses if visible_courses is not None else get_all_courses()

    if not user.is_authenticated:
        # The public catalogue passes a pre-filtered ``visible_courses`` queryset;
        # honour it verbatim. When a caller omits it, apply filter_visible to the
        # all-courses fallback so an anonymous listing never leaks hidden courses.
        anon_courses = (
            courses
            if visible_courses is not None
            else backend.filter_visible(user=user, courses=courses)
        )
        # Anonymous users are never registered, so coming-soon courses always show
        # the express-interest affordance (never an enrol link).
        return [
            CourseListingEntry(
                course,
                derive_listing_status(
                    is_registered=False,
                    is_coming_soon=is_coming_soon_for_display(course),
                    is_complete=False,
                    progress_percentage=0,
                ),
                0,
                access_badge=backend.get_access_badge(course=course),
            )
            for course in anon_courses
        ]
    registered_courses = get_course_registrations(user)
    registered_ids = {c.id for c in registered_courses}
    # Resolved per course, not merged across every record the account holds: a
    # learner studying one course through two organisations must see the
    # percentage of the registration they are actually studying through.
    records = course_progress_by_course_for(cast("User", user), registered_courses)

    entries: list[CourseListingEntry] = []
    for course in courses:
        access_badge = backend.get_access_badge(course=course)
        # records only holds registered courses, so unregistered / coming-soon
        # courses have no record and fall through to 0%. derive_listing_status owns
        # the precedence: coming-soon (for the unregistered) exempts already-registered
        # learners, mirroring hidden. (Hidden courses never reach here — filter_visible
        # drops them.)
        record = records.get(course.id)  # may be missing -> treat as 0%
        pct = record.progress_percentage if record else 0
        status = derive_listing_status(
            is_registered=course.id in registered_ids,
            is_coming_soon=is_coming_soon_for_display(course),
            is_complete=bool(record and record.completed_time is not None),
            progress_percentage=pct,
        )
        entries.append(
            CourseListingEntry(
                course, status, pct, access_badge, course_progress=record
            )
        )
    return entries


COURSE_DEADLINE_TITLE = "Course"


@dataclass(frozen=True)
class CardDeadline:
    """One deadline a card names: the item's title, when it is due and how urgent it looks."""

    title: str
    due_at: datetime
    deadline_tier: DeadlineTier
    closes_at: datetime | None = None
    is_closed: bool = False


@dataclass(frozen=True)
class CardDeadlineLine:
    """The card's one deadline line: the earliest past deadline wins over the next one.

    ``missed`` is the earliest past, unfinished deadline; its ``deadline_tier`` says whether
    it reads "Missed deadline", which ``mark_overdue`` off withholds.
    """

    missed: CardDeadline | None
    next: CardDeadline | None
    access_ends_at: datetime | None = None


def _row_deadline(row: dict, *, is_past: bool) -> CardDeadline:
    """A card deadline read off one item row. A past row keeps its closed state; a coming
    one is never closed."""
    return CardDeadline(
        title=row["title"],
        due_at=row["due_at"],
        deadline_tier=row["deadline_tier"],
        closes_at=row["closes_at"],
        is_closed=row["is_closed"] if is_past else False,
    )


def _missed_and_next(
    course_index: list[dict],
    course_deadlines: CourseDeadlines | None,
    deadline_policy: ResolvedDeadlinePolicy | None,
    now: datetime,
) -> tuple[CardDeadline | None, CardDeadline | None]:
    """The earliest past, unfinished deadline and the earliest coming one, either None."""
    # Only item rows carry due_at; a completed one is neither missed nor next. A past
    # row counts as missed whether or not it carries the overdue mark or has closed. An
    # in-progress course is never complete, so the time limit's overdue check takes
    # completed=False.
    open_rows = [
        row
        for row in item_rows(course_index)
        if row.get("due_at") is not None and row["status"] != COMPLETE
    ]
    missed = [
        _row_deadline(row, is_past=True) for row in open_rows if row["due_at"] <= now
    ]
    upcoming = [
        _row_deadline(row, is_past=False) for row in open_rows if row["due_at"] > now
    ]
    time_limit = course_deadlines.time_limit if course_deadlines else NO_DEADLINE
    if course_deadlines is not None and time_limit.due_at is not None:
        overdue = deadline_policy is not None and shows_overdue(
            time_limit, deadline_policy, False, now
        )
        is_past = time_limit.due_at <= now
        # A time limit never closes an item, so its tier is never CLOSED.
        tier = deadline_tier(
            time_limit.due_at,
            is_overdue=overdue,
            is_closed=False,
            now=now,
            zone=course_deadlines.zone,
        )
        (missed if is_past else upcoming).append(
            CardDeadline(COURSE_DEADLINE_TITLE, time_limit.due_at, tier)
        )

    def earliest(deadlines: list[CardDeadline]) -> CardDeadline | None:
        return min(deadlines, key=lambda deadline: deadline.due_at, default=None)

    return earliest(missed), earliest(upcoming)


def next_deadline_card(
    course_index: list[dict],
    course_deadlines: CourseDeadlines | None,
    deadline_policy: ResolvedDeadlinePolicy | None,
    now: datetime,
) -> CardDeadline | None:
    """The deadline the player's next-deadline card names: the earliest missed one, else the
    next one, else None. The same pick as the dashboard band, without its access end."""
    missed, upcoming = _missed_and_next(
        course_index, course_deadlines, deadline_policy, now
    )
    return missed or upcoming


def is_next_deadline(card: CardDeadline, now: datetime) -> bool:
    """Whether the card's deadline is still to come on a later day."""
    return card.deadline_tier == DeadlineTier.UPCOMING and card.due_at > now


def card_deadline_line(
    course_index: list[dict],
    course_deadlines: CourseDeadlines | None,
    deadline_policy: ResolvedDeadlinePolicy | None,
    now: datetime,
) -> CardDeadlineLine:
    missed, upcoming = _missed_and_next(
        course_index, course_deadlines, deadline_policy, now
    )
    time_limit = course_deadlines.time_limit if course_deadlines else NO_DEADLINE
    # Only an end still ahead is announced; one already past has ended the access, and the
    # card then reads "Access ended" instead of carrying a deadline line.
    access_ends_at = (
        access_end_instant(time_limit, deadline_policy)
        if deadline_policy is not None
        else None
    )
    if access_ends_at is not None and access_ends_at <= now:
        access_ends_at = None
    return CardDeadlineLine(missed=missed, next=upcoming, access_ends_at=access_ends_at)


@dataclass(frozen=True)
class ReferencePartTopics:
    """A course's reference part with the topics a learner can read in it."""

    course_part: CoursePart
    topics: list[Topic]


def course_reference_topics(
    course: Course, *, part_slug: str | None = None
) -> list[ReferencePartTopics]:
    """The course's reference parts in order, each with its topics in order.

    Reference parts hold topics only, but anything else placed in one is dropped
    rather than served, as is a retired part or topic, and a part left with no topics is dropped with it.
    Children are prefetched per content type, so the query count does not grow
    with the number of parts or topics.
    """
    rows = course.reference_parts.select_related("course_part").prefetch_related(
        Prefetch(
            "course_part__items",
            queryset=ContentCollectionItem.objects.prefetch_related("child"),
        )
    )
    if part_slug is not None:
        rows = rows.filter(course_part__slug=part_slug)
    parts = []
    for row in rows:
        if row.course_part.is_retired:
            continue
        topics = [
            item.child
            for item in row.course_part.items.all()
            if isinstance(item.child, Topic) and not item.child.is_retired
        ]
        if topics:
            parts.append(
                ReferencePartTopics(course_part=row.course_part, topics=topics)
            )
    return parts


def reference_topic_url(course: Course, course_part: CoursePart, topic: Topic) -> str:
    """The reference topic page for one topic of one of the course's reference parts."""
    return reverse(
        "learner_interface:course_reference_topic",
        kwargs={
            "course_slug": course.slug,
            "part_slug": course_part.slug,
            "topic_slug": topic.slug,
        },
    )


class ReferenceOutlineTopic(TypedDict):
    """A reference topic shaped as a course outline topic row."""

    type: str
    title: str
    url: str | None
    is_current: bool


class ReferenceOutlinePart(TypedDict):
    """A reference part shaped as a course outline part row."""

    type: str
    title: str
    slug: str
    contains_current: bool
    children: list[ReferenceOutlineTopic]


def reference_outline(
    course: Course,
    *,
    linked: bool,
    current_part: CoursePart | None = None,
    current_topic: Topic | None = None,
    parts: list[ReferencePartTopics] | None = None,
) -> list[ReferenceOutlinePart]:
    """The course's reference parts as entries the course outline rows can draw.

    Parts and topics come from course_reference_topics, so the query count stays
    fixed; a caller that has already read them passes them as parts. Topic rows link to their reference topic pages only when linked is
    set; a visitor who cannot read the material sees the titles alone. The
    current topic is the one current_topic names inside current_part.
    """
    outline: list[ReferenceOutlinePart] = []
    if parts is None:
        parts = course_reference_topics(course)
    for part in parts:
        in_current_part = (
            current_part is not None and part.course_part.pk == current_part.pk
        )
        children: list[ReferenceOutlineTopic] = [
            {
                "type": "TOPIC",
                "title": topic.title,
                "url": (
                    reference_topic_url(course, part.course_part, topic)
                    if linked
                    else None
                ),
                "is_current": in_current_part
                and current_topic is not None
                and topic.pk == current_topic.pk,
            }
            for topic in part.topics
        ]
        outline.append(
            {
                "type": "COURSE_PART",
                "title": part.course_part.title,
                "slug": part.course_part.slug,
                "contains_current": any(child["is_current"] for child in children),
                "children": children,
            }
        )
    return outline
