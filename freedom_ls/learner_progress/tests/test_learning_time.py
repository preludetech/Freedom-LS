import pytest

from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.content_engine.tests.helpers import collection_item_for
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import FormStrategy
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.learning_time import (
    LearningTimeScope,
    completion_seconds_left,
    completion_shortfall,
    course_learning_seconds,
    is_recording_course,
    learning_duration_text,
    learning_time_left_text,
    part_learning_seconds,
    part_minimum_seconds,
    quiz_minimum_seconds,
    start_shortfall,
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
        (88, "1 minute 28 seconds"),
        (119, "1 minute 59 seconds"),
        (120, "2 minutes"),
        (125, "2 minutes 5 seconds"),
        (3599, "59 minutes 59 seconds"),
        (3600, "1 hour"),
        (3725, "1 hour 2 minutes"),
    ],
)
def test_learning_duration_text_keeps_the_seconds_below_an_hour(
    seconds: int, expected: str
) -> None:
    assert learning_duration_text(seconds) == expected


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (1, "Under a minute of learning time left"),
        (59, "Under a minute of learning time left"),
        (60, "1 min of learning time left"),
        (61, "2 min of learning time left"),
        (540, "9 min of learning time left"),
        (3600, "60 min of learning time left"),
    ],
)
def test_learning_time_left_text_rounds_minutes_up(seconds: int, expected: str) -> None:
    assert learning_time_left_text(seconds) == expected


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


@pytest.fixture
def gated_quiz(mock_site_context):
    """A course holding a quiz with a ten-minute course minimum, and a record.

    Returns the course, record, form and the quiz's placement."""
    course = CourseFactory()
    form = FormFactory(
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=70,
        minimum_course_learning_minutes=10,
    )
    placement = course.items.create(child=form, order=0)
    record = CourseProgressFactory(course=course)
    return Course.objects.get(pk=course.pk), record, form, placement


def test_quiz_minimum_seconds_converts_minutes(gated_quiz):
    _course, _record, form, _placement = gated_quiz

    assert quiz_minimum_seconds(form) == 600


def test_quiz_minimum_seconds_without_a_minimum_is_none(mock_site_context):
    assert quiz_minimum_seconds(FormFactory()) is None


def test_course_learning_seconds_counts_null_as_zero_and_includes_a_lost_placement(
    mock_site_context,
):
    course = CourseFactory()
    kept = course.items.create(child=TopicFactory(), order=0)
    record = CourseProgressFactory(course=course)
    _spend(record, kept, 40)
    _spend(record, course.items.create(child=TopicFactory(), order=1), None)
    TopicProgressFactory(
        course_progress=record,
        collection_item=None,
        topic=TopicFactory(),
        learning_seconds=25,
    )

    assert course_learning_seconds(record) == 65


def test_is_recording_course_true_when_a_quiz_sets_a_minimum(gated_quiz):
    course, *_ = gated_quiz

    assert is_recording_course(course) is True


def test_start_shortfall_for_the_course_scope_reports_the_total(gated_quiz):
    course, record, _form, placement = gated_quiz
    _spend(record, course.items.create(child=TopicFactory(), order=1), 100)

    shortfall = start_shortfall(course, record, placement)

    assert shortfall is not None
    assert (shortfall.scope, shortfall.required_seconds, shortfall.spent_seconds) == (
        LearningTimeScope.COURSE,
        600,
        100,
    )


def test_start_shortfall_is_none_when_the_course_total_has_reached_the_minimum(
    gated_quiz,
):
    course, record, _form, placement = gated_quiz
    _spend(record, course.items.create(child=TopicFactory(), order=1), 600)

    assert start_shortfall(course, record, placement) is None


def _quiz_last_in_timed_part():
    course = CourseFactory()
    part = CoursePartFactory(minimum_learning_minutes=10)
    course.items.create(child=part, order=0)
    first = part.items.create(child=TopicFactory(), order=0)
    quiz = part.items.create(
        child=FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=70),
        order=1,
    )
    record = CourseProgressFactory(course=course)
    return Course.objects.get(pk=course.pk), record, part, first, quiz


def test_start_shortfall_applies_the_part_minimum_on_the_parts_last_placement(
    mock_site_context,
):
    course, record, part, first, quiz = _quiz_last_in_timed_part()
    _spend(record, first, 100)

    shortfall = start_shortfall(course, record, quiz)

    assert shortfall is not None
    assert (shortfall.scope, shortfall.part_title, shortfall.spent_seconds) == (
        LearningTimeScope.PART,
        part.title,
        100,
    )


def test_start_shortfall_leaves_the_part_minimum_off_a_form_that_is_not_last(
    mock_site_context,
):
    course = CourseFactory()
    part = CoursePartFactory(minimum_learning_minutes=10)
    course.items.create(child=part, order=0)
    early = part.items.create(
        child=FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=70),
        order=0,
    )
    part.items.create(child=TopicFactory(), order=1)
    record = CourseProgressFactory(course=course)

    assert start_shortfall(Course.objects.get(pk=course.pk), record, early) is None


def test_start_shortfall_returns_the_larger_of_the_quiz_and_part_shortfalls(
    mock_site_context,
):
    course = CourseFactory()
    part = CoursePartFactory(minimum_learning_minutes=10)
    course.items.create(child=part, order=0)
    quiz = part.items.create(
        child=FormFactory(
            strategy=FormStrategy.QUIZ,
            quiz_pass_percentage=70,
            minimum_course_learning_minutes=60,
        ),
        order=0,
    )
    record = CourseProgressFactory(course=course)

    shortfall = start_shortfall(Course.objects.get(pk=course.pk), record, quiz)

    assert shortfall is not None
    assert (shortfall.scope, shortfall.seconds_left) == (
        LearningTimeScope.COURSE,
        3600,
    )


def test_start_shortfall_is_none_for_a_learner_holding_an_open_sitting(gated_quiz):
    course, record, form, placement = gated_quiz
    CourseFormAttemptFactory(
        course_progress=record, collection_item=placement, form=form
    )

    assert start_shortfall(course, record, placement) is None
