"""The presence rule: how often a learner must interact with a course page."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from allauth.account.adapter import get_adapter

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import F
from django.db.models.functions import Coalesce
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from freedom_ls.accounts.utils import redirect_to_auth
from freedom_ls.base.middleware import AUTO_EXIT_TAG
from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_base.schema import DEFAULT_PRESENCE_WARNING_SECONDS
from freedom_ls.content_engine.models import CoursePart, Topic
from freedom_ls.content_engine.models.courses import live_collection_items
from freedom_ls.deadlines.queries import latest_pause_start
from freedom_ls.form_engine.enums import Disturbance, DisturbanceKind, FormStrategy
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_progress.attempts import get_open_course_form_attempt
from freedom_ls.learner_progress.disturbance import DisturbanceRule, pause_spared
from freedom_ls.learner_progress.learning_time import (
    LEARNING_TIME_CREDIT_CAP,
    LearningTimeShortfall,
    is_recording_course,
)
from freedom_ls.learner_progress.models import (
    AutoExit,
    AutoExitTrigger,
    CourseFormAttempt,
    CourseProgress,
    LastInteraction,
    TopicProgress,
)

if TYPE_CHECKING:
    from freedom_ls.accounts.models import User
    from freedom_ls.content_engine.models import ContentCollectionItem, Course

# Pings inside this window of the stored time write nothing: a burst of them is
# one interaction. It is also the most the server's stamp can run ahead of the
# learner's own last interaction.
PING_WRITE_GAP = timedelta(seconds=5)

_ENFORCED_ATTRIBUTE = "presence_enforced"

# The columns that hold a rule and its placement, emptied when the clock stops.
CLEARED_SNAPSHOT: dict[str, None] = {
    "course_progress": None,
    "collection_item": None,
    "timeout_seconds": None,
    "warning_seconds": None,
    "exit": None,
}


@dataclass(frozen=True)
class PresenceRule:
    timeout_seconds: int
    warning_seconds: int
    exit: PresenceExit


def _own_rule(holder: Topic | Form | CoursePart) -> PresenceRule | None:
    """The rule the holder's own columns state, with the defaults applied. A timeout
    of None or 0 is no rule."""
    timeout = holder.presence_timeout_seconds
    if not timeout:
        return None
    return PresenceRule(
        timeout_seconds=timeout,
        warning_seconds=holder.presence_warning_seconds
        or DEFAULT_PRESENCE_WARNING_SECONDS,
        exit=PresenceExit(holder.presence_exit or PresenceExit.DASHBOARD),
    )


def resolve_presence_rule(
    course: Course, collection_item: ContentCollectionItem
) -> PresenceRule | None:
    """The rule a placement answers to. A child that states a timeout speaks for
    itself, whole: its warning and exit are not borrowed from its part, and an
    timeout of 0 turns the part's rule off for it. Otherwise the part holding the
    placement supplies its own rule."""
    child = collection_item.child
    if child is None:
        return None
    if child.presence_timeout_seconds is not None:
        return _own_rule(child)
    part = _part_holding(course, collection_item)
    return None if part is None else _own_rule(part)


def disturbance_rule_for(
    course: Course, collection_item: ContentCollectionItem, form: Form
) -> DisturbanceRule | None:
    """What a disturbance does to a sitting at this placement, or None when
    nothing ends it. Reads the configured presence rule, not the enforced one:
    a pause or a closed item does not switch the rule off."""
    if form.strategy != FormStrategy.QUIZ:
        return None
    presence = resolve_presence_rule(course, collection_item)
    if presence is None:
        return None
    if form.disturbance != Disturbance.NONE:
        outcome = Disturbance(form.disturbance)
    elif form.submit_on_exit:
        outcome = Disturbance.AUTO_MARK
    else:
        return None
    return DisturbanceRule(outcome=outcome, timeout_seconds=presence.timeout_seconds)


def _part_holding(
    course: Course, collection_item: ContentCollectionItem
) -> CoursePart | None:
    """The part whose placement list holds this placement.

    Matched by the placement's own collection, not by content: a topic placed in
    two parts has two placements, and each answers to its own part. The course's
    placements are memoized, so a page that already walked them pays nothing.
    """
    if collection_item.collection_type_id != (
        ContentType.objects.get_for_model(CoursePart).pk
    ):
        return None
    for part_placement in live_collection_items(course):
        part = part_placement.child
        if isinstance(part, CoursePart) and part.pk == collection_item.collection_id:
            return part
    return None


def enforced_presence_rule(
    course: Course,
    collection_item: ContentCollectionItem,
    *,
    paused: bool,
    closed: bool,
) -> PresenceRule | None:
    """The rule a page enforces. A paused or closed page asks nothing of the learner."""
    if paused or closed:
        return None
    return resolve_presence_rule(course, collection_item)


def presence_duration_text(seconds: int) -> str:
    """A span of seconds as words: 150 is "2 minutes 30 seconds"."""
    minutes, remainder = divmod(seconds, 60)
    parts = []
    if minutes:
        parts.append(f"{minutes} minute{'' if minutes == 1 else 's'}")
    if remainder or not minutes:
        parts.append(f"{remainder} second{'' if remainder == 1 else 's'}")
    return " ".join(parts)


def last_interaction_for(
    user: User, *, with_placement: bool = False
) -> LastInteraction | None:
    """The learner's one LastInteraction row, or None.

    Read through the base manager: the row is found by its one-to-one user,
    who belongs to one site, and the middleware reads it before a site-filtered
    manager can be relied on.
    """
    queryset = LastInteraction._base_manager.filter(user=user)
    if with_placement:
        queryset = queryset.select_related("course_progress__course", "collection_item")
    return queryset.first()


def is_navigation(request: HttpRequest) -> bool:
    """Whether the learner asked for a page, as opposed to a prefetch, an embed, a
    poll or a partial fetch."""
    if request.headers.get("HX-Boosted") == "true":
        return True
    mode = request.headers.get("Sec-Fetch-Mode")
    if mode is not None:
        return mode == "navigate" and request.headers.get("Sec-Fetch-Dest") in (
            None,
            "document",
        )
    return "HX-Request" not in request.headers


def stamp_course_form_attempt(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
    now: datetime,
    timeout_seconds: int,
) -> None:
    """Record the interaction on the open course form attempt at the placement.

    A filtered update: no auto_now column moves, so the sitting still reads as
    untouched to anything that asks when it was last saved. The base manager,
    as for the LastInteraction write beside it: the filter names one course
    progress record, which already pins the rows to its site."""
    CourseFormAttempt._base_manager.filter(
        course_progress=course_progress,
        collection_item=collection_item,
        form_progress__completed_time__isnull=True,
    ).update(last_interaction_at=now, presence_timeout_seconds=timeout_seconds)


def records_learning_time(
    course: Course,
    collection_item: ContentCollectionItem,
    course_progress: CourseProgress | None,
    *,
    paused: bool,
    closed: bool = False,
) -> bool:
    """Whether stamps on this page credit learning time: a topic placement of a
    recording course, for a learner with a record, neither paused nor closed."""
    return (
        course_progress is not None
        and not paused
        and not closed
        and isinstance(collection_item.child, Topic)
        and is_recording_course(course)
    )


def _creditable_seconds(
    previous: LastInteraction | None,
    now: datetime,
    snapshot: tuple[CourseProgress, ContentCollectionItem, PresenceRule | None] | None,
) -> int:
    """The learning seconds the gap since the previous stamp earns: none unless the
    previous stamp sits on the same placement of the same record as the new one.

    The gap is capped at the page's presence timeout, else at the credit cap.
    Rounded to the nearest second, because rounding down on every five-second
    ping would lose a tenth of the time.
    """
    if previous is None or snapshot is None:
        return 0
    course_progress, collection_item, rule = snapshot
    if (
        previous.course_progress_id != course_progress.pk
        or previous.collection_item_id != collection_item.pk
    ):
        return 0
    cap = (
        timedelta(seconds=rule.timeout_seconds)
        if rule is not None
        else LEARNING_TIME_CREDIT_CAP
    )
    return round(min(now - previous.last_interaction_at, cap).total_seconds())


def record_interaction(
    user: User,
    now: datetime,
    snapshot: tuple[CourseProgress, ContentCollectionItem, PresenceRule | None] | None,
    *,
    skip_within: timedelta | None = None,
    credit: bool = False,
) -> tuple[ContentCollectionItem | None, datetime] | None:
    """Stamp the learner's last interaction and the rule of the page it was on.

    With `credit`, the gap since the previous stamp on the same placement is added
    to that placement's learning time.

    Returns the placement and time the record held before, or None when
    there was no record.
    """
    previous = last_interaction_for(user)
    if (
        skip_within is not None
        and previous is not None
        and now - previous.last_interaction_at < skip_within
    ):
        # A burst of pings is one interaction; the row is fresh enough. The stored
        # stamp stays, so the next write credits the whole gap.
        return previous.collection_item, previous.last_interaction_at
    course_progress, collection_item, rule = snapshot or (None, None, None)
    defaults = {
        "last_interaction_at": now,
        "course_progress": course_progress,
        "collection_item": collection_item,
        "timeout_seconds": rule.timeout_seconds if rule else None,
        "warning_seconds": rule.warning_seconds if rule else None,
        "exit": rule.exit if rule else None,
    }
    seconds = _creditable_seconds(previous, now, snapshot) if credit else 0
    # The base manager, as in last_interaction_for. Only this row is saved, so
    # the progress rows' auto_now and sync-cursor columns stay still.
    if previous is None or seconds == 0:
        LastInteraction._base_manager.update_or_create(user=user, defaults=defaults)
    else:
        with transaction.atomic():
            # Only the write that still sees the previous stamp credits its gap,
            # so two pings that race credit once.
            won = LastInteraction._base_manager.filter(
                pk=previous.pk, last_interaction_at=previous.last_interaction_at
            ).update(**defaults)
            if won:
                # update(), so last_accessed_time, CourseProgress.updated_at and the
                # progress recalculation all stay still.
                TopicProgress.objects.filter(
                    course_progress=course_progress, collection_item=collection_item
                ).update(learning_seconds=Coalesce(F("learning_seconds"), 0) + seconds)
    if snapshot is not None and rule is not None:
        stamp_course_form_attempt(
            course_progress, collection_item, now, rule.timeout_seconds
        )
    return (
        None
        if previous is None
        else (previous.collection_item, previous.last_interaction_at)
    )


def mark_presence_enforced(request: HttpRequest) -> None:
    setattr(request, _ENFORCED_ATTRIBUTE, True)


def presence_enforced(request: HttpRequest) -> bool:
    return bool(getattr(request, _ENFORCED_ATTRIBUTE, False))


def presence_clock_context(
    course: Course,
    index: int,
    rule: PresenceRule | None,
    *,
    form_page: bool,
    recording: bool = False,
    learning_time_shortfall: LearningTimeShortfall | None = None,
) -> dict[str, object]:
    """What the page template needs to render the presence clock.

    `recording` is whether the page credits learning time, which keeps the clock
    pinging on a page with no presence rule. The shortfall is the one the page
    counts down; its cap is the longest gap between interactions that still
    counts as learning.
    """
    cap_seconds = (
        rule.timeout_seconds
        if rule is not None
        else int(LEARNING_TIME_CREDIT_CAP.total_seconds())
    )
    return {
        "presence_rule": rule,
        "presence_recording": recording,
        "learning_time_shortfall": learning_time_shortfall,
        "learning_time_cap_seconds": cap_seconds,
        "presence_ping_url": reverse(
            "learner_interface:record_presence_interaction",
            kwargs={"course_slug": course.slug, "index": index},
        ),
        "presence_form_page": form_page,
        "presence_exit_url": reverse(
            "learner_interface:presence_auto_exit",
            kwargs={"course_slug": course.slug, "index": index},
        ),
    }


def _exit_message(
    course: Course,
    collection_item: ContentCollectionItem,
    timeout_seconds: int,
    exit: str,
    attempt_ended: bool,
) -> str:
    """The callout the exit's landing page shows. The titles are escaped."""
    child = collection_item.child
    title = child.title if child else ""
    duration = presence_duration_text(timeout_seconds)
    ended = (
        format_html(" Your attempt at {} has ended.", title) if attempt_ended else ""
    )
    if exit == PresenceExit.LOGOUT:
        return format_html(
            "You were signed out because there was no activity on {} for {}. "
            "Sign in to carry on.{}",
            title,
            duration,
            ended,
        )
    return format_html(
        "There was no activity on {} for {}, so we brought you back here.{} "
        '<a href="{}">Go back to {}</a>',
        title,
        duration,
        ended,
        reverse("learner_interface:course_home", kwargs={"course_slug": course.slug}),
        course.title,
    )


def _exit_target(course: Course, exit: str) -> str:
    """Where the learner lands: the dashboard, or the login page that returns them
    to the course."""
    if exit == PresenceExit.LOGOUT:
        next_url = reverse(
            "learner_interface:course_home", kwargs={"course_slug": course.slug}
        )
        return redirect_to_login(next_url, reverse("account_login")).url
    return reverse("learner_interface:dashboard")


def _exit_response(request: HttpRequest, target: str, *, as_json: bool) -> HttpResponse:
    # The page's own clock calls are answered in JSON: its script does the
    # navigation. Everything else gets the redirect shape the request can follow.
    if as_json:
        return JsonResponse({"redirect": target})
    # HX-Redirect rather than HX-Location: the exit must be a full page load, so
    # the page's clock is torn down.
    return redirect_to_auth(request, auth_url=target)


def _end_ruled_sitting(
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
    exited_at: datetime,
) -> bool:
    """Complete the open quiz sitting at the placement when a disturbance rule
    covers it and no pause interrupted it. True when the sitting is now
    completed by the exit."""
    attempt = get_open_course_form_attempt(course_progress, collection_item)
    if attempt is None or pause_spared(attempt, latest_pause_start(course_progress)):
        return False
    sitting = attempt.form_progress
    rule = disturbance_rule_for(course_progress.course, collection_item, sitting.form)
    if rule is None:
        return False
    return sitting.complete_disturbed(
        DisturbanceKind.AUTO_EXIT, exited_at, rule.outcome
    )


def perform_auto_exit(
    request: HttpRequest,
    record: LastInteraction,
    trigger: AutoExitTrigger,
    *,
    as_json: bool = False,
) -> HttpResponse:
    """Record one auto exit from the record's snapshot and send the learner to its exit.

    The rule and placement come from the record, never from the page that
    noticed: the page the learner last used owns the clock. Callers load the
    record with `last_interaction_for(user, with_placement=True)`.
    """
    now = timezone.now()
    lapse = record.lapses_at()
    if (
        lapse is None
        or record.course_progress is None
        or record.collection_item is None
        or record.timeout_seconds is None
        or record.warning_seconds is None
        or record.exit is None
    ):
        return _exit_response(
            request, reverse("learner_interface:dashboard"), as_json=as_json
        )
    target = _exit_target(record.course_progress.course, record.exit)
    course_progress = record.course_progress
    collection_item = record.collection_item
    attempt_ended = False
    with transaction.atomic():
        # The record's course progress row first: every path that completes a
        # sitting locks it before the sitting, so the exit cannot deadlock
        # with one. Site-filtered: this always runs inside a request.
        CourseProgress.objects.select_for_update().get(pk=course_progress.pk)
        # Only the request that still sees the lapsed stamp records the exit;
        # a second tab or a late retry matches nothing and writes nothing.
        # The base manager, as in last_interaction_for.
        won = LastInteraction._base_manager.filter(
            pk=record.pk, last_interaction_at=record.last_interaction_at
        ).update(last_interaction_at=now, **CLEARED_SNAPSHOT)
        if won:
            AutoExit.objects.create(
                course_progress=record.course_progress,
                collection_item=record.collection_item,
                last_interaction_at=record.last_interaction_at,
                exited_at=lapse,
                observed_at=now,
                timeout_seconds=record.timeout_seconds,
                warning_seconds=record.warning_seconds,
                exit=record.exit,
                trigger=trigger,
            )
            attempt_ended = _end_ruled_sitting(course_progress, collection_item, lapse)
    if won:
        if record.exit == PresenceExit.LOGOUT:
            # After the commit: the logout receiver completes the learner's other
            # sittings, each locking its sitting before its course progress row,
            # which must not happen while this block holds a course progress lock.
            # Signed out before the message: it is stored after the session is
            # flushed, so the login page still has it.
            get_adapter(request).logout(request)
        messages.warning(
            request,
            _exit_message(
                course_progress.course,
                collection_item,
                record.timeout_seconds,
                record.exit,
                attempt_ended,
            ),
            extra_tags=AUTO_EXIT_TAG,
        )
    return _exit_response(request, target, as_json=as_json)
