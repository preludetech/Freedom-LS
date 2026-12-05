import pytest

from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.content_engine.tests.helpers import collection_item_for
from freedom_ls.learner_progress.factories import (
    CourseProgressFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.learning_time import (
    LearningTimeScope,
    completion_seconds_left,
    completion_shortfall,
    is_recording_course,
    learning_duration_text,
    part_learning_seconds,
    part_minimum_seconds,
    topic_learning_seconds,
    topic_minimum_seconds,
)
from freedom_ls.tests.retire import retired

pytestmark = pytest.mark.django_db


def test_explicit_minutes_become_the_topic_minimum_in_seconds(mock_site_context):
    topic = TopicFactory(minimum_learning_minutes=3)

    assert topic_minimum_seconds(topic) == 180


def test_estimated_topic_minimum_is_the_stored_estimate(mock_site_context):
    topic = TopicFactory(minimum_learning_estimated=True, estimated_learning_seconds=95)

    assert topic_minimum_seconds(topic) == 95


def test_topic_without_a_minimum_has_none(mock_site_context):
    topic = TopicFactory(estimated_learning_seconds=95)

    assert topic_minimum_seconds(topic) is None


@pytest.fixture
def placed_topic(mock_site_context):
    """A course holding one topic with a one-minute minimum, and a record for it."""
    course = CourseFactory()
    topic = TopicFactory(minimum_learning_minutes=1)
    course.items.create(child=topic, order=0)
    record = CourseProgressFactory(course=course)
    return course, record, collection_item_for(course, topic), topic


def test_topic_learning_seconds_reads_the_counter(placed_topic):
    _course, record, item, topic = placed_topic
    TopicProgressFactory(
        course_progress=record, collection_item=item, topic=topic, learning_seconds=42
    )

    assert topic_learning_seconds(record, item) == 42


def test_topic_learning_seconds_with_a_null_counter_is_zero(placed_topic):
    _course, record, item, topic = placed_topic
    TopicProgressFactory(
        course_progress=record, collection_item=item, topic=topic, learning_seconds=None
    )

    assert topic_learning_seconds(record, item) == 0


def test_topic_learning_seconds_with_no_row_is_zero(placed_topic):
    _course, record, item, _topic = placed_topic

    assert topic_learning_seconds(record, item) == 0


def test_completion_shortfall_unmet_reports_what_is_left(placed_topic):
    course, record, item, topic = placed_topic
    TopicProgressFactory(
        course_progress=record, collection_item=item, topic=topic, learning_seconds=20
    )

    shortfall = completion_shortfall(course, record, item)

    assert shortfall is not None
    assert (
        shortfall.scope,
        shortfall.required_seconds,
        shortfall.spent_seconds,
        shortfall.seconds_left,
    ) == (LearningTimeScope.TOPIC, 60, 20, 40)


def test_completion_shortfall_met_exactly_is_none(placed_topic):
    course, record, item, topic = placed_topic
    TopicProgressFactory(
        course_progress=record, collection_item=item, topic=topic, learning_seconds=60
    )

    assert completion_shortfall(course, record, item) is None


def test_completion_shortfall_with_no_minimum_is_none(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    record = CourseProgressFactory(course=course)

    assert (
        completion_shortfall(course, record, collection_item_for(course, topic)) is None
    )


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (0, "0 seconds"),
        (45, "45 seconds"),
        (60, "1 minute"),
        (119, "1 minute"),
        (125, "2 minutes"),
        (3600, "1 hour"),
        (3725, "1 hour 2 minutes"),
    ],
)
def test_learning_duration_text_ranges(seconds: int, expected: str) -> None:
    assert learning_duration_text(seconds) == expected


def test_is_recording_course_true_when_a_topic_sets_a_minimum(placed_topic):
    course, *_ = placed_topic

    assert is_recording_course(course) is True


def test_is_recording_course_false_when_no_topic_sets_a_minimum(mock_site_context):
    course = CourseFactory()
    course.items.create(child=TopicFactory(), order=0)

    assert is_recording_course(course) is False


def test_a_retired_topics_minimum_does_not_make_the_course_recording(
    mock_site_context,
):
    course = CourseFactory()
    course.items.create(
        child=retired(TopicFactory(minimum_learning_minutes=1)), order=0
    )

    assert is_recording_course(course) is False


def test_completion_seconds_left_reports_the_shortfall(placed_topic):
    course, record, item, topic = placed_topic
    TopicProgressFactory(
        course_progress=record, collection_item=item, topic=topic, learning_seconds=20
    )

    assert completion_seconds_left(course, record, item) == 40


def test_completion_seconds_left_is_zero_when_the_minimum_is_met(placed_topic):
    course, record, item, topic = placed_topic
    TopicProgressFactory(
        course_progress=record, collection_item=item, topic=topic, learning_seconds=500
    )

    assert completion_seconds_left(course, record, item) == 0


def test_completion_seconds_left_is_none_without_a_minimum(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    record = CourseProgressFactory(course=course)

    assert (
        completion_seconds_left(course, record, collection_item_for(course, topic))
        is None
    )


@pytest.fixture
def timed_part(mock_site_context):
    """A course holding a part with a ten-minute minimum and two topics, and a record.

    Returns the course, record, part and the two placements in order."""
    course = CourseFactory()
    part = CoursePartFactory(minimum_learning_minutes=10)
    course.items.create(child=part, order=0)
    first = part.items.create(child=TopicFactory(), order=0)
    last = part.items.create(child=TopicFactory(), order=1)
    record = CourseProgressFactory(course=course)
    return Course.objects.get(pk=course.pk), record, part, first, last


def _spend(record, placement, seconds):
    return TopicProgressFactory(
        course_progress=record,
        collection_item=placement,
        topic=placement.child,
        learning_seconds=seconds,
    )


def test_explicit_minutes_become_the_part_minimum_in_seconds(timed_part):
    course, _record, part, *_ = timed_part

    assert part_minimum_seconds(course, part) == 600


def test_estimated_part_minimum_sums_the_live_topics_estimates(mock_site_context):
    course = CourseFactory()
    part = CoursePartFactory(minimum_learning_estimated=True)
    course.items.create(child=part, order=0)
    part.items.create(child=TopicFactory(estimated_learning_seconds=100), order=0)
    part.items.create(child=TopicFactory(estimated_learning_seconds=50), order=1)
    part.items.create(
        child=retired(TopicFactory(estimated_learning_seconds=900)), order=2
    )

    assert part_minimum_seconds(Course.objects.get(pk=course.pk), part) == 150


def test_part_without_a_minimum_has_none(mock_site_context):
    course = CourseFactory()
    part = CoursePartFactory()
    course.items.create(child=part, order=0)

    assert part_minimum_seconds(course, part) is None


def test_part_learning_seconds_sums_the_parts_rows_and_counts_null_as_zero(
    timed_part,
):
    _course, record, part, first, last = timed_part
    _spend(record, first, 40)
    _spend(record, last, None)

    assert part_learning_seconds(record, part) == 40


def test_part_learning_seconds_leaves_out_a_row_with_no_placement(timed_part):
    _course, record, part, first, _last = timed_part
    _spend(record, first, 40)
    TopicProgressFactory(
        course_progress=record,
        collection_item=None,
        topic=TopicFactory(),
        learning_seconds=500,
    )

    assert part_learning_seconds(record, part) == 40


def test_a_topic_placed_in_two_parts_has_a_total_for_each(mock_site_context):
    course = CourseFactory()
    topic = TopicFactory()
    first_part = CoursePartFactory(minimum_learning_minutes=1)
    second_part = CoursePartFactory(minimum_learning_minutes=1)
    course.items.create(child=first_part, order=0)
    course.items.create(child=second_part, order=1)
    in_first = first_part.items.create(child=topic, order=0)
    in_second = second_part.items.create(child=topic, order=0)
    record = CourseProgressFactory(course=course)
    _spend(record, in_first, 30)
    _spend(record, in_second, 45)

    assert (
        part_learning_seconds(record, first_part),
        part_learning_seconds(record, second_part),
    ) == (30, 45)


def test_is_recording_course_true_when_a_part_sets_a_minimum(timed_part):
    course, *_ = timed_part

    assert is_recording_course(course) is True


def test_the_part_check_applies_on_the_parts_last_live_placement(timed_part):
    course, record, _part, _first, last = timed_part
    _spend(record, last, 100)

    shortfall = completion_shortfall(course, record, last)

    assert shortfall is not None
    assert (
        shortfall.scope,
        shortfall.part_title,
        shortfall.required_seconds,
        shortfall.spent_seconds,
    ) == (LearningTimeScope.PART, _part.title, 600, 100)


def test_a_part_minimum_does_not_gate_an_earlier_topic_of_the_part(timed_part):
    course, record, _part, first, _last = timed_part

    assert completion_shortfall(course, record, first) is None


def test_the_last_live_placement_skips_a_retired_trailing_topic(mock_site_context):
    course = CourseFactory()
    part = CoursePartFactory(minimum_learning_minutes=10)
    course.items.create(child=part, order=0)
    live = part.items.create(child=TopicFactory(), order=0)
    part.items.create(child=retired(TopicFactory()), order=1)
    record = CourseProgressFactory(course=course)

    shortfall = completion_shortfall(Course.objects.get(pk=course.pk), record, live)

    assert shortfall is not None
    assert shortfall.scope == LearningTimeScope.PART


def test_with_topic_and_part_minimums_unmet_the_larger_shortfall_is_returned(
    mock_site_context,
):
    course = CourseFactory()
    part = CoursePartFactory(minimum_learning_minutes=10)
    course.items.create(child=part, order=0)
    last = part.items.create(child=TopicFactory(minimum_learning_minutes=1), order=0)
    record = CourseProgressFactory(course=course)
    _spend(record, last, 30)

    shortfall = completion_shortfall(Course.objects.get(pk=course.pk), record, last)

    assert shortfall is not None
    assert (shortfall.scope, shortfall.seconds_left) == (LearningTimeScope.PART, 570)
