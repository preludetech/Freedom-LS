"""Minimum learning time: what a topic asks for and how much of it a learner has spent."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum

from django.contrib.contenttypes.models import ContentType
from django.db.models import Sum

from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    Topic,
)
from freedom_ls.content_engine.models.courses import (
    live_collection_items,
    part_holding,
)
from freedom_ls.content_engine.templatetags.content_tags import spoken_duration
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_progress.attempts import get_latest_incomplete
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress

# The regulation's interaction interval: the longest gap between two stamps that
# still counts as learning when the page carries no presence rule of its own.
LEARNING_TIME_CREDIT_CAP = timedelta(seconds=150)


class LearningTimeScope(StrEnum):
    TOPIC = "topic"
    PART = "part"
    COURSE = "course"


@dataclass(frozen=True)
class LearningTimeShortfall:
    scope: LearningTimeScope
    required_seconds: int
    spent_seconds: int
    part_title: str | None = None

    @property
    def seconds_left(self) -> int:
        return self.required_seconds - self.spent_seconds


def topic_minimum_seconds(topic: Topic) -> int | None:
    if topic.minimum_learning_minutes is not None:
        return topic.minimum_learning_minutes * 60
    if topic.minimum_learning_estimated:
        return topic.estimated_learning_seconds
    return None


def topic_learning_seconds(
    course_progress: CourseProgress, collection_item: ContentCollectionItem
) -> int:
    """The placement's recorded learning time. A null counter and a missing row both
    read as no time spent."""
    recorded = (
        TopicProgress.objects.filter(
            course_progress=course_progress, collection_item=collection_item
        )
        .values_list("learning_seconds", flat=True)
        .first()
    )
    return recorded or 0


def part_minimum_seconds(course: Course, part: CoursePart) -> int | None:
    """The part's minimum in seconds. The estimate is summed over the part's live
    topics at read time: a part's placements are written after the part is saved,
    so no stored total could be current."""
    if part.minimum_learning_minutes is not None:
        return part.minimum_learning_minutes * 60
    if part.minimum_learning_estimated:
        return sum(
            item.child.estimated_learning_seconds
            for item in live_collection_items(part)
            if isinstance(item.child, Topic)
        )
    return None


def part_learning_seconds(course_progress: CourseProgress, part: CoursePart) -> int:
    """The learning time recorded across the part's topic placements. A null counter
    reads as 0, and a row that lost its placement belongs to no part."""
    total = TopicProgress.objects.filter(
        course_progress=course_progress,
        collection_item__collection_type=ContentType.objects.get_for_model(CoursePart),
        collection_item__collection_id=part.pk,
    ).aggregate(total=Sum("learning_seconds"))["total"]
    return total or 0


def quiz_minimum_seconds(form: Form) -> int | None:
    if form.minimum_course_learning_minutes is not None:
        return form.minimum_course_learning_minutes * 60
    return None


def course_learning_seconds(course_progress: CourseProgress) -> int:
    """The learning time recorded across every topic row of the record. Rows that
    lost their placement are included, because that time was spent. A null counter
    reads as 0."""
    total = TopicProgress.objects.filter(course_progress=course_progress).aggregate(
        total=Sum("learning_seconds")
    )["total"]
    return total or 0


def learning_duration_text(seconds: int) -> str:
    """A span in words: seconds below a minute, minutes and seconds from a minute
    up to an hour, hours and minutes (no seconds) from an hour up."""
    return spoken_duration(seconds if seconds < 3600 else seconds - seconds % 60)


def learning_time_left_text(seconds: int) -> str:
    """The time left as a short status: minutes rounded up, or "Under a minute"."""
    if seconds < 60:
        return "Under a minute of learning time left"
    return f"{-(-seconds // 60)} min of learning time left"


def _completion_checks(
    course: Course,
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> list[LearningTimeShortfall]:
    # One entry per minimum that applies to completing this placement, met or not:
    # the topic's own minimum, when the child is a Topic that sets one, and the part
    # minimum, when this placement is the last live placement of a part that sets one.
    topic = collection_item.child
    if not isinstance(topic, Topic):
        return []
    checks = []
    topic_required = topic_minimum_seconds(topic)
    if topic_required is not None:
        checks.append(
            LearningTimeShortfall(
                scope=LearningTimeScope.TOPIC,
                required_seconds=topic_required,
                spent_seconds=topic_learning_seconds(course_progress, collection_item),
            )
        )
    checks.extend(_part_check(course, course_progress, collection_item))
    return checks


def _part_check(
    course: Course,
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> list[LearningTimeShortfall]:
    """The part minimum, as a one-entry list, when this placement is the last live
    placement of a part that sets one; otherwise empty."""
    part = part_holding(course, collection_item)
    if part is None:
        return []
    required = part_minimum_seconds(course, part)
    if required is None or live_collection_items(part)[-1].pk != collection_item.pk:
        return []
    return [
        LearningTimeShortfall(
            scope=LearningTimeScope.PART,
            required_seconds=required,
            spent_seconds=part_learning_seconds(course_progress, part),
            part_title=part.title,
        )
    ]


def completion_shortfall(
    course: Course,
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> LearningTimeShortfall | None:
    """The unmet minimum with the most seconds left, or None when every one is met."""
    return _unmet_with_most_left(
        _completion_checks(course, course_progress, collection_item)
    )


def _unmet_with_most_left(
    checks: list[LearningTimeShortfall],
) -> LearningTimeShortfall | None:
    unmet = [check for check in checks if check.seconds_left > 0]
    return max(unmet, key=lambda check: check.seconds_left, default=None)


def start_shortfall(
    course: Course,
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> LearningTimeShortfall | None:
    """The unmet minimum with the most seconds left that stops a new sitting at this
    form placement, or None.

    A learner holding an open sitting has already started, so only a new sitting
    waits. The checks are the quiz's course minimum and, when the form is the last
    live placement of a part that sets one, the part minimum.
    """
    form = collection_item.child
    if not isinstance(form, Form):
        return None
    if get_latest_incomplete(course_progress, collection_item) is not None:
        return None
    checks = _part_check(course, course_progress, collection_item)
    quiz_required = quiz_minimum_seconds(form)
    if quiz_required is not None:
        checks.append(
            LearningTimeShortfall(
                scope=LearningTimeScope.COURSE,
                required_seconds=quiz_required,
                spent_seconds=course_learning_seconds(course_progress),
            )
        )
    return _unmet_with_most_left(checks)


def is_recording_course(course: Course) -> bool:
    """Whether any live placement in the course holds a topic, part or quiz that
    sets a minimum.

    Reads the course's memoized placements, so it costs no query once the page has
    walked them.
    """
    return any(
        _sets_minimum(course, item.child) for item in course.collection_items_flat()
    )


def _sets_minimum(course: Course, child: object) -> bool:
    if isinstance(child, Topic):
        return topic_minimum_seconds(child) is not None
    if isinstance(child, CoursePart):
        return part_minimum_seconds(course, child) is not None
    if isinstance(child, Form):
        return quiz_minimum_seconds(child) is not None
    return False


def completion_seconds_left(
    course: Course,
    course_progress: CourseProgress,
    collection_item: ContentCollectionItem,
) -> int | None:
    """The most learning seconds still owed before the placement can be completed,
    floored at 0, or None when no minimum applies to it."""
    checks = _completion_checks(course, course_progress, collection_item)
    if not checks:
        return None
    return max(0, max(check.seconds_left for check in checks))
