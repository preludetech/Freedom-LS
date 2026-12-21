"""Tests for course helper functions in learner_interface.utils."""

from datetime import UTC, date, datetime, timedelta
from typing import cast
from zoneinfo import ZoneInfo

import pytest
from pytest_django import DjangoAssertNumQueries

from django.contrib.auth.models import AnonymousUser
from django.contrib.sites.models import Site
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    CourseReferencePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    Topic,
)
from freedom_ls.content_engine.tests.helpers import collection_item_for
from freedom_ls.deadlines.models import AfterAccessEnded, DeadlineKind
from freedom_ls.deadlines.policy import ResolvedDeadlinePolicy
from freedom_ls.deadlines.resolver import (
    NO_DEADLINE,
    CourseDeadlines,
    DeadlineSource,
    ResolvedDeadline,
    course_deadlines,
)
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_interface.tests.helpers import (
    learner_override,
    set_due_date,
    topic_completion,
)
from freedom_ls.learner_interface.utils import (
    BLOCKED,
    CLOSED,
    COMPLETE,
    COURSE_DEADLINE_TITLE,
    FAILED,
    IN_PROGRESS,
    PAUSED,
    READY,
    DeadlineTier,
    OutlineMode,
    card_deadline_line,
    course_reference_topics,
    current_entry,
    deadline_tier,
    derive_part_status,
    get_all_courses,
    get_collection_item_for_index,
    get_completed_courses,
    get_content_status,
    get_course_index,
    get_course_registrations,
    get_current_courses,
    get_item_part,
    get_resume_index,
    index_for_collection_item,
    mark_current_started,
    next_deadline_card,
    next_entry,
    outline_step_rows,
    outstanding_items,
    previous_entry,
    reached_entry,
)
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.learner_management.tests.helpers import register_user_for_course
from freedom_ls.learner_progress.models import TopicProgress
from freedom_ls.learner_progress.queries import course_progress_for
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.site_aware_models.factories import SiteTimeZoneConfigFactory
from freedom_ls.tests.retire import retire

GET_CURRENT_COURSES_MAX_QUERIES = 5
UTC_ZONE = ZoneInfo("UTC")

# --- get_all_courses ---


@pytest.mark.django_db
def test_get_all_courses_returns_all(mock_site_context):
    """get_all_courses returns all courses regardless of user."""
    courses = CourseFactory.create_batch(3)
    result = get_all_courses()
    # get_all_courses carries no ordering contract, so compare membership
    # rather than row order.
    assert set(result) == set(courses)


@pytest.mark.django_db
def test_get_all_courses_returns_empty_when_none_exist(mock_site_context):
    """get_all_courses returns empty queryset when no courses exist."""
    result = get_all_courses()
    assert list(result) == []


@pytest.mark.django_db
def test_get_all_courses_omits_a_retired_course(mock_site_context: Site) -> None:
    live = CourseFactory()
    retire(cast("Course", CourseFactory()))

    assert list(get_all_courses()) == [live]


@pytest.mark.django_db
def test_get_course_registrations_omits_a_retired_course(
    mock_site_context: Site,
) -> None:
    user = UserFactory()
    live = CourseFactory()
    retired = retire(cast("Course", CourseFactory()))
    for course in (live, retired):
        LearnerCourseRegistrationFactory(learner__user=user, course=course)

    assert get_course_registrations(user) == [live]


# --- get_completed_courses ---


@pytest.mark.django_db
def test_get_completed_courses_anonymous_user(mock_site_context):
    """get_completed_courses returns empty list for anonymous user."""
    CourseFactory.create_batch(2)
    result = get_completed_courses(AnonymousUser())
    assert result == []


@pytest.mark.django_db
def test_get_completed_courses_user_without_registrations(mock_site_context):
    """get_completed_courses returns empty list for user without registrations."""
    CourseFactory.create_batch(2)
    user = UserFactory()
    result = get_completed_courses(user)
    assert result == []


@pytest.mark.django_db
def test_get_completed_courses_no_completed(mock_site_context):
    """get_completed_courses returns empty list when no courses are completed."""
    user = UserFactory()
    course = CourseFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    result = get_completed_courses(user)
    assert result == []


@pytest.mark.django_db
def test_get_completed_courses_returns_completed(mock_site_context):
    """get_completed_courses returns only completed courses."""
    user = UserFactory()
    course_a = CourseFactory()
    course_b = CourseFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course_a)
    LearnerCourseRegistrationFactory(learner__user=user, course=course_b)

    # Complete course_a only
    course_progress_record(course_a, user, completed_time=timezone.now())

    result = get_completed_courses(user)
    assert result == [course_a]


# --- get_current_courses ---


@pytest.mark.django_db
def test_get_current_courses_anonymous_user(mock_site_context):
    """get_current_courses returns empty list for anonymous user."""
    CourseFactory.create_batch(2)
    result = get_current_courses(AnonymousUser())
    assert result == []


@pytest.mark.django_db
def test_get_current_courses_user_without_registrations(mock_site_context):
    """get_current_courses returns empty list for user without registrations."""
    CourseFactory.create_batch(2)
    user = UserFactory()
    result = get_current_courses(user)
    assert result == []


@pytest.mark.django_db
def test_get_current_courses_returns_non_completed_registered(mock_site_context):
    """get_current_courses returns registered courses that are not completed."""
    user = UserFactory()
    course: Course = CourseFactory()
    topic = TopicFactory(content="content")
    course.items.create(child=topic, order=0)
    LearnerCourseRegistrationFactory(learner__user=user, course=course)

    result = get_current_courses(user)
    assert len(result) == 1
    assert result[0] == course


@pytest.mark.django_db
def test_get_current_courses_excludes_completed(mock_site_context):
    """get_current_courses excludes courses that are completed."""
    user = UserFactory()
    course: Course = CourseFactory()
    topic = TopicFactory(content="content")
    course.items.create(child=topic, order=0)
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    course_progress_record(course, user, completed_time=timezone.now())

    result = get_current_courses(user)
    assert result == []


@pytest.mark.django_db
def test_get_current_courses_have_progress_percentage(mock_site_context):
    """get_current_courses attaches progress_percentage to each course."""
    user = UserFactory()
    course: Course = CourseFactory()
    topic = TopicFactory(content="content")
    course.items.create(child=topic, order=0)
    LearnerCourseRegistrationFactory(learner__user=user, course=course)

    result = get_current_courses(user)
    assert len(result) == 1
    assert result[0].progress_percentage == 0


# --- get_course_index deadline keys ---


def _policy(
    *,
    mark_overdue: bool = True,
    close_items: bool = False,
    grace_window: timedelta = timedelta(0),
) -> ResolvedDeadlinePolicy:
    return ResolvedDeadlinePolicy(
        mark_overdue=mark_overdue,
        close_items=close_items,
        end_course_access=False,
        notify_educators=False,
        grace_window=grace_window,
        after_access_ended=AfterAccessEnded.OUTLINE_AND_RESULTS,
        sources={},
    )


def _resolved(due_at: datetime | None) -> ResolvedDeadline:
    return ResolvedDeadline(due_at, DeadlineSource.CONTENT)


@pytest.mark.django_db
def test_get_course_index_rows_carry_the_collection_item_id_and_deadline(
    mock_site_context,
):
    user = UserFactory()
    course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    record = course_progress_record(course, user)
    item = collection_item_for(course, topic)
    due = datetime(2026, 3, 20, tzinfo=UTC)

    (row,) = get_course_index(
        user,
        course,
        can_access_content=True,
        course_progress=record,
        course_deadlines=CourseDeadlines(
            items={item.pk: _resolved(due)}, time_limit=NO_DEADLINE, zone=UTC_ZONE
        ),
        deadline_policy=_policy(),
        now=due + timedelta(days=1),
    )

    assert row["collection_item_id"] == item.pk
    assert row["due_at"] == due
    assert row["is_overdue"] is True


@pytest.mark.django_db
def test_get_course_index_row_is_not_overdue_before_the_due_instant(mock_site_context):
    user = UserFactory()
    course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    record = course_progress_record(course, user)
    item = collection_item_for(course, topic)
    due = datetime(2026, 3, 20, tzinfo=UTC)

    (row,) = get_course_index(
        user,
        course,
        can_access_content=True,
        course_progress=record,
        course_deadlines=CourseDeadlines(
            items={item.pk: _resolved(due)}, time_limit=NO_DEADLINE, zone=UTC_ZONE
        ),
        deadline_policy=_policy(),
        now=due - timedelta(days=1),
    )

    assert row["due_at"] == due
    assert row["is_overdue"] is False


@pytest.mark.django_db
def test_get_course_index_completed_row_is_not_overdue(mock_site_context):
    user = UserFactory()
    course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    topic_completion(course, user, topic, complete_time=timezone.now())
    record = course_progress_record(course, user)
    item = collection_item_for(course, topic)
    due = datetime(2026, 3, 20, tzinfo=UTC)

    (row,) = get_course_index(
        user,
        course,
        can_access_content=True,
        course_progress=record,
        course_deadlines=CourseDeadlines(
            items={item.pk: _resolved(due)}, time_limit=NO_DEADLINE, zone=UTC_ZONE
        ),
        deadline_policy=_policy(),
        now=due + timedelta(days=1),
    )

    assert row["status"] == "COMPLETE"
    assert row["is_overdue"] is False


@pytest.mark.django_db
def test_get_course_index_without_deadlines_carries_no_date(mock_site_context):
    user = UserFactory()
    course = CourseFactory()
    course.items.create(child=TopicFactory(), order=0)

    (row,) = get_course_index(user, course, can_access_content=True)

    assert row["due_at"] is None
    assert row["is_overdue"] is False


@pytest.mark.django_db
def test_get_course_index_part_rows_carry_no_due_at_but_their_children_do(
    mock_site_context,
):
    user = UserFactory()
    course = CourseFactory()
    part = CoursePartFactory()
    topic = TopicFactory()
    course.items.create(child=part, order=0)
    part.items.create(child=topic, order=0)
    record = course_progress_record(course, user)
    part_item = course.collection_items()[0]
    topic_item = collection_item_for(course, topic)
    due = datetime(2026, 3, 20, tzinfo=UTC)

    (part_row,) = get_course_index(
        user,
        course,
        can_access_content=True,
        course_progress=record,
        course_deadlines=CourseDeadlines(
            items={topic_item.pk: _resolved(due)},
            time_limit=NO_DEADLINE,
            zone=UTC_ZONE,
        ),
        deadline_policy=_policy(),
        now=due,
    )

    assert part_row["collection_item_id"] == part_item.pk
    assert "due_at" not in part_row
    assert part_row["children"][0]["due_at"] == due
    assert part_row["children"][0]["collection_item_id"] == topic_item.pk


@pytest.mark.django_db
def test_get_current_courses_stamps_the_card_organisation_from_the_record(
    mock_site_context,
):
    user = UserFactory()
    organisation = OrganisationFactory()
    course: Course = CourseFactory()
    LearnerCourseRegistrationFactory(
        learner__user=user, learner__organisation=organisation, course=course
    )
    course_progress_record(course, user)

    result = get_current_courses(user)

    assert result[0].card_organisation == organisation


@pytest.mark.django_db
def test_get_current_courses_stamps_no_card_organisation_without_a_record(
    mock_site_context,
):
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=CourseFactory())

    result = get_current_courses(user)

    assert result[0].card_organisation is None


@pytest.mark.django_db
def test_get_current_courses_query_count_does_not_grow_with_courses(
    mock_site_context, django_assert_max_num_queries
):
    user = UserFactory()
    for _ in range(6):
        course = CourseFactory()
        LearnerCourseRegistrationFactory(
            learner__user=user,
            learner__organisation=OrganisationFactory(),
            course=course,
        )
        course_progress_record(course, user)

    with django_assert_max_num_queries(GET_CURRENT_COURSES_MAX_QUERIES):
        get_current_courses(user)


@pytest.mark.django_db
def test_get_course_index_row_is_not_overdue_when_the_policy_does_not_mark_overdue(
    mock_site_context,
):
    user = UserFactory()
    course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    record = course_progress_record(course, user)
    item = collection_item_for(course, topic)
    due = datetime(2026, 3, 20, tzinfo=UTC)

    (row,) = get_course_index(
        user,
        course,
        can_access_content=True,
        course_progress=record,
        course_deadlines=CourseDeadlines(
            items={item.pk: _resolved(due)}, time_limit=NO_DEADLINE, zone=UTC_ZONE
        ),
        deadline_policy=_policy(mark_overdue=False),
        now=due + timedelta(days=1),
    )

    assert row["due_at"] == due
    assert row["is_overdue"] is False


def test_current_entry_finds_a_top_level_row():
    index = [{"title": "A"}, {"title": "B", "is_current": True}]

    assert current_entry(index) == {"title": "B", "is_current": True}


def test_current_entry_finds_a_row_nested_in_a_part():
    nested = {"title": "Inner", "is_current": True}
    index = [{"title": "A"}, {"title": "Part", "children": [{"title": "X"}, nested]}]

    assert current_entry(index) is nested


def test_current_entry_is_none_when_no_row_is_current():
    assert current_entry([{"title": "A", "children": [{"title": "B"}]}]) is None


def test_next_entry_is_the_top_level_row_after_the_current_one():
    index = [{"title": "A", "is_current": True}, {"title": "B"}]

    assert next_entry(index) == {"title": "B"}


def test_next_entry_steps_from_a_top_level_row_into_the_next_part():
    first_child = {"title": "Inner"}
    index = [
        {"title": "A", "is_current": True},
        {"title": "Part", "children": [first_child, {"title": "X"}]},
    ]

    assert next_entry(index) is first_child


def test_next_entry_steps_out_of_a_part_to_the_row_after_it():
    index = [
        {"title": "Part", "children": [{"title": "Inner", "is_current": True}]},
        {"title": "B"},
    ]

    assert next_entry(index) == {"title": "B"}


def test_next_entry_is_none_after_the_last_row():
    assert next_entry([{"title": "A"}, {"title": "B", "is_current": True}]) is None


def test_next_entry_is_none_when_no_row_is_current():
    assert next_entry([{"title": "A"}, {"title": "B"}]) is None


def test_previous_entry_steps_out_of_a_part_to_the_row_before_it():
    index = [
        {"title": "A"},
        {"title": "Part", "children": [{"title": "Inner", "is_current": True}]},
    ]

    assert previous_entry(index) == {"title": "A"}


def test_previous_entry_is_none_before_the_first_row():
    assert previous_entry([{"title": "A", "is_current": True}, {"title": "B"}]) is None


# --- Closing items ---


@pytest.mark.parametrize(
    ("child_statuses", "expected"),
    [
        ([CLOSED], CLOSED),
        ([CLOSED, CLOSED], CLOSED),
        ([COMPLETE, CLOSED], CLOSED),
        ([CLOSED, BLOCKED], CLOSED),
        ([CLOSED, READY], READY),
        ([COMPLETE, CLOSED, READY], IN_PROGRESS),
        ([CLOSED, IN_PROGRESS], IN_PROGRESS),
        ([CLOSED, FAILED], FAILED),
    ],
)
def test_derive_part_status_reads_closed_only_when_no_child_is_open(
    child_statuses, expected
):
    assert derive_part_status(child_statuses) == expected


def _closing_course(topic_count: int = 2):
    """A course of topics in order, a learner with a record, and the record's items."""
    user = UserFactory()
    course = CourseFactory()
    topics = [TopicFactory() for _ in range(topic_count)]
    for order, topic in enumerate(topics):
        course.items.create(child=topic, order=order)
    record = course_progress_record(course, user)
    return user, course, topics, record


def _closing_index(user, course, record, due_by_item, *, now, grace=timedelta(0)):
    return get_course_index(
        user,
        course,
        can_access_content=True,
        course_progress=record,
        course_deadlines=CourseDeadlines(
            items={pk: _resolved(due) for pk, due in due_by_item.items()},
            time_limit=NO_DEADLINE,
            zone=UTC_ZONE,
        ),
        deadline_policy=_policy(close_items=True, grace_window=grace),
        now=now,
    )


DUE = datetime(2026, 3, 20, 12, 0, tzinfo=UTC)


@pytest.mark.django_db
def test_a_closed_item_that_sequential_unlock_offers_reads_closed_with_a_url(
    mock_site_context,
):
    user, course, topics, record = _closing_course()
    item = collection_item_for(course, topics[0])

    first, second = _closing_index(
        user, course, record, {item.pk: DUE}, now=DUE + timedelta(days=1)
    )

    assert first["status"] == CLOSED
    assert first["is_closed"] is True
    assert first["closes_at"] == DUE
    assert first["url"]
    assert second["status"] == BLOCKED
    assert second["url"] is None


@pytest.mark.django_db
def test_an_item_inside_the_grace_window_stays_open_and_names_when_it_closes(
    mock_site_context,
):
    user, course, topics, record = _closing_course()
    item = collection_item_for(course, topics[0])
    grace = timedelta(days=3)

    first, _second = _closing_index(
        user, course, record, {item.pk: DUE}, now=DUE + timedelta(days=1), grace=grace
    )

    assert first["status"] == READY
    assert first["is_closed"] is False
    assert first["closes_at"] == DUE + grace


@pytest.mark.django_db
def test_an_item_that_sequential_unlock_withholds_stays_blocked_past_its_close_instant(
    mock_site_context,
):
    user, course, topics, record = _closing_course()
    second_item = collection_item_for(course, topics[1])

    _first, second = _closing_index(
        user, course, record, {second_item.pk: DUE}, now=DUE + timedelta(days=1)
    )

    assert second["status"] == BLOCKED
    assert second["url"] is None
    assert second["is_closed"] is False


@pytest.mark.django_db
def test_a_withheld_item_past_its_close_instant_names_no_close_instant(
    mock_site_context,
):
    """A locked row past its close instant used to carry a close instant, so the outline
    read "Closes <past date>." for it."""
    user, course, topics, record = _closing_course()
    second_item = collection_item_for(course, topics[1])

    _first, second = _closing_index(
        user,
        course,
        record,
        {second_item.pk: DUE},
        now=DUE + timedelta(days=10),
        grace=timedelta(days=3),
    )

    assert second["status"] == BLOCKED
    assert second["closes_at"] is None


@pytest.mark.django_db
def test_a_completed_item_past_its_close_instant_stays_complete(mock_site_context):
    user, course, topics, _record = _closing_course()
    topic_completion(course, user, topics[0], complete_time=timezone.now())
    record = course_progress_record(course, user)
    item = collection_item_for(course, topics[0])

    first, _second = _closing_index(
        user, course, record, {item.pk: DUE}, now=DUE + timedelta(days=1)
    )

    assert first["status"] == COMPLETE
    assert first["is_closed"] is False


@pytest.mark.django_db
def test_a_part_whose_open_children_are_all_closed_reads_closed(mock_site_context):
    user = UserFactory()
    course = CourseFactory()
    part = CoursePartFactory()
    topics = [TopicFactory(), TopicFactory()]
    course.items.create(child=part, order=0)
    for order, topic in enumerate(topics):
        part.items.create(child=topic, order=order)
    record = course_progress_record(course, user)
    due = {collection_item_for(course, topic).pk: DUE for topic in topics}

    (part_row,) = _closing_index(user, course, record, due, now=DUE + timedelta(days=1))

    assert [child["status"] for child in part_row["children"]] == [CLOSED, BLOCKED]
    assert part_row["status"] == CLOSED
    assert part_row["url"] is None


@pytest.mark.django_db
def test_closes_at_moves_with_a_learner_override_of_the_due_date(mock_site_context):
    user, course, topics, record = _closing_course()
    item = collection_item_for(course, topics[0])
    new_due = date(2026, 5, 1)
    learner_override(
        record,
        item,
        kind=DeadlineKind.FIXED,
        due_date=new_due,
        due_days_after_registration=None,
    )

    (first, _second) = get_course_index(
        user,
        course,
        can_access_content=True,
        course_progress=record,
        course_deadlines=course_deadlines(record),
        deadline_policy=_policy(close_items=True, grace_window=timedelta(days=2)),
        now=datetime(2026, 4, 1, tzinfo=UTC),
    )

    assert first["closes_at"].date() == new_due + timedelta(days=2)
    assert first["is_closed"] is False


def _ended_outline_course() -> tuple:
    """A learner with a course of part[done, todo], then a lone todo topic."""
    user = UserFactory()
    course = CourseFactory()
    part = CoursePartFactory()
    done, todo, lone = TopicFactory(), TopicFactory(), TopicFactory()
    course.items.create(child=part, order=0)
    part.items.create(child=done, order=0)
    part.items.create(child=todo, order=1)
    course.items.create(child=lone, order=1)
    record = course_progress_record(course, user)
    topic_completion(course, user, done, complete_time=timezone.now())
    return user, course, record


@pytest.mark.django_db
def test_access_ended_outline_marks_incomplete_rows_blocked_and_keeps_complete_urls(
    mock_site_context,
):
    user, course, record = _ended_outline_course()

    part_row, lone_row = get_course_index(
        user,
        course,
        can_access_content=False,
        course_progress=record,
        outline_mode=OutlineMode.ENDED,
    )

    done_row, todo_row = part_row["children"]
    assert (done_row["status"], todo_row["status"]) == (COMPLETE, BLOCKED)
    assert done_row["url"] is not None
    assert todo_row["url"] is None
    assert (lone_row["status"], lone_row["url"]) == (BLOCKED, None)


@pytest.mark.django_db
def test_access_ended_outline_links_a_part_to_its_first_complete_child(
    mock_site_context,
):
    user, course, record = _ended_outline_course()

    part_row, _lone_row = get_course_index(
        user,
        course,
        can_access_content=False,
        course_progress=record,
        outline_mode=OutlineMode.ENDED,
    )

    assert part_row["url"] == part_row["children"][0]["url"]


@pytest.mark.django_db
def test_access_ended_outline_leaves_a_part_without_complete_children_unlinked(
    mock_site_context,
):
    user = UserFactory()
    course = CourseFactory()
    part = CoursePartFactory()
    course.items.create(child=part, order=0)
    part.items.create(child=TopicFactory(), order=0)
    record = course_progress_record(course, user)

    (part_row,) = get_course_index(
        user,
        course,
        can_access_content=False,
        course_progress=record,
        outline_mode=OutlineMode.ENDED,
    )

    assert part_row["url"] is None


@pytest.mark.django_db
def test_paused_outline_marks_unfinished_rows_paused_and_links_no_row(
    mock_site_context: Site,
) -> None:
    user, course, record = _ended_outline_course()

    part_row, lone_row = get_course_index(
        user,
        course,
        can_access_content=False,
        course_progress=record,
        outline_mode=OutlineMode.PAUSED,
    )

    done_row, todo_row = part_row["children"]
    assert (done_row["status"], todo_row["status"]) == (COMPLETE, PAUSED)
    assert done_row["url"] is None
    assert todo_row["url"] is None
    assert (lone_row["status"], lone_row["url"]) == (BLOCKED, None)


@pytest.mark.django_db
def test_paused_part_reads_paused_and_links_nowhere(
    mock_site_context: Site,
) -> None:
    user, course, record = _ended_outline_course()

    part_row, _lone_row = get_course_index(
        user,
        course,
        can_access_content=False,
        course_progress=record,
        outline_mode=OutlineMode.PAUSED,
    )

    assert part_row["status"] == PAUSED
    assert part_row["url"] is None


@pytest.mark.django_db
def test_paused_rows_carry_no_deadline_keys(mock_site_context):
    user, course, record = _ended_outline_course()
    set_due_date(course, course.viewable_items()[1], due_date=date(2026, 5, 1))

    part_row, _lone_row = get_course_index(
        user,
        course,
        can_access_content=False,
        course_progress=record,
        course_deadlines=course_deadlines(record),
        deadline_policy=_policy(close_items=True),
        outline_mode=OutlineMode.PAUSED,
    )

    _done_row, todo_row = part_row["children"]
    assert todo_row["due_at"] is None
    assert todo_row["closes_at"] is None
    assert todo_row["deadline_tier"] is None


@pytest.mark.django_db
def test_paused_outline_keeps_a_row_sequential_unlock_withholds_blocked(
    mock_site_context,
):
    user = UserFactory()
    course = CourseFactory()
    first, second, third = TopicFactory(), TopicFactory(), TopicFactory()
    for order, topic in enumerate((first, second, third)):
        course.items.create(child=topic, order=order)
    record = course_progress_record(course, user)

    rows = get_course_index(
        user,
        course,
        can_access_content=False,
        course_progress=record,
        outline_mode=OutlineMode.PAUSED,
    )

    assert [row["status"] for row in rows] == [PAUSED, BLOCKED, BLOCKED]


@pytest.mark.parametrize(
    ("child_statuses", "expected"),
    [
        ([PAUSED, COMPLETE], PAUSED),
        ([PAUSED, BLOCKED], PAUSED),
        ([PAUSED, READY], READY),
        ([PAUSED, CLOSED], PAUSED),
    ],
)
def test_derive_part_status_reads_paused_when_nothing_is_open(child_statuses, expected):
    assert derive_part_status(child_statuses) == expected


@pytest.mark.django_db
def test_without_access_ended_outline_no_access_leaves_every_row_blocked(
    mock_site_context,
):
    user, course, record = _ended_outline_course()

    rows = get_course_index(
        user, course, can_access_content=False, course_progress=record
    )

    assert all(row["status"] == BLOCKED and row["url"] is None for row in rows)


TIER_NOW = datetime(2026, 3, 20, 10, 0, tzinfo=UTC)
KIRITIMATI = ZoneInfo("Pacific/Kiritimati")


def _tier(
    due_at: datetime,
    *,
    is_overdue: bool = False,
    is_closed: bool = False,
    zone: ZoneInfo = UTC_ZONE,
) -> DeadlineTier:
    return deadline_tier(
        due_at, is_overdue=is_overdue, is_closed=is_closed, now=TIER_NOW, zone=zone
    )


@pytest.mark.parametrize(
    ("due_at", "is_overdue", "is_closed", "expected"),
    [
        (TIER_NOW - timedelta(days=1), True, True, DeadlineTier.CLOSED),
        (TIER_NOW - timedelta(days=1), True, False, DeadlineTier.MISSED),
        (TIER_NOW + timedelta(hours=3), False, False, DeadlineTier.TODAY),
        (TIER_NOW, False, False, DeadlineTier.UPCOMING),
        (datetime(2026, 3, 21, 0, 0, tzinfo=UTC), False, False, DeadlineTier.UPCOMING),
        (TIER_NOW - timedelta(days=1), False, False, DeadlineTier.UPCOMING),
        (TIER_NOW + timedelta(days=5), False, False, DeadlineTier.UPCOMING),
    ],
)
def test_deadline_tier_ranks_closed_over_missed_over_today(
    due_at, is_overdue, is_closed, expected
):
    assert _tier(due_at, is_overdue=is_overdue, is_closed=is_closed) == expected


def test_deadline_tier_judges_today_in_the_site_zone():
    # In Kiritimati (UTC+14) "now" is already the 21st, and so is 20:00 UTC on the 20th.
    due_at = datetime(2026, 3, 20, 20, 0, tzinfo=UTC)

    assert _tier(due_at, zone=KIRITIMATI) == DeadlineTier.TODAY


def test_deadline_tier_is_upcoming_when_the_site_zone_dates_it_tomorrow():
    due_at = datetime(2026, 3, 20, 23, 0, tzinfo=UTC)

    assert _tier(due_at, zone=ZoneInfo("Pacific/Auckland")) == DeadlineTier.UPCOMING


@pytest.mark.django_db
def test_get_course_index_rows_carry_the_deadline_tier(mock_site_context):
    user = UserFactory()
    course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    record = course_progress_record(course, user)
    item = collection_item_for(course, topic)
    due = datetime(2026, 3, 20, tzinfo=UTC)

    (row,) = get_course_index(
        user,
        course,
        can_access_content=True,
        course_progress=record,
        course_deadlines=CourseDeadlines(
            items={item.pk: _resolved(due)}, time_limit=NO_DEADLINE, zone=UTC_ZONE
        ),
        deadline_policy=_policy(),
        now=due + timedelta(days=1),
    )

    assert row["deadline_tier"] == DeadlineTier.MISSED


@pytest.mark.django_db
def test_get_course_index_completed_row_has_no_deadline_tier(mock_site_context):
    user = UserFactory()
    course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    topic_completion(course, user, topic, complete_time=timezone.now())
    record = course_progress_record(course, user)
    item = collection_item_for(course, topic)
    due = datetime(2026, 3, 20, tzinfo=UTC)

    (row,) = get_course_index(
        user,
        course,
        can_access_content=True,
        course_progress=record,
        course_deadlines=CourseDeadlines(
            items={item.pk: _resolved(due)}, time_limit=NO_DEADLINE, zone=UTC_ZONE
        ),
        deadline_policy=_policy(),
        now=due + timedelta(days=1),
    )

    assert row["deadline_tier"] is None


@pytest.mark.django_db
def test_get_course_index_part_rows_carry_no_deadline_tier(mock_site_context):
    user = UserFactory()
    course = CourseFactory()
    part = CoursePartFactory()
    course.items.create(child=part, order=0)
    part.items.create(child=TopicFactory(), order=0)

    (part_row,) = get_course_index(user, course, can_access_content=True)

    assert "deadline_tier" not in part_row


@pytest.mark.django_db
def test_get_course_index_deadlines_add_no_queries(
    mock_site_context, django_assert_max_num_queries
):
    SiteTimeZoneConfigFactory(time_zone="Pacific/Kiritimati")
    user = UserFactory()
    course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    record = course_progress_record(course, user)
    item = collection_item_for(course, topic)
    deadlines = CourseDeadlines(
        items={item.pk: _resolved(TIER_NOW)}, time_limit=NO_DEADLINE, zone=KIRITIMATI
    )
    with CaptureQueriesContext(connection) as without:
        get_course_index(user, course, can_access_content=True, course_progress=record)

    with django_assert_max_num_queries(len(without)):
        get_course_index(
            user,
            course,
            can_access_content=True,
            course_progress=record,
            course_deadlines=deadlines,
            deadline_policy=_policy(),
            now=TIER_NOW,
        )


def _row(due_at: datetime, *, deadline_tier: DeadlineTier) -> dict:
    return {
        "title": "Quiz",
        "due_at": due_at,
        "is_overdue": False,
        "is_closed": False,
        "closes_at": None,
        "status": READY,
        "deadline_tier": deadline_tier,
    }


def _line_deadlines(time_limit_due: datetime | None = None) -> CourseDeadlines:
    return CourseDeadlines(
        items={},
        time_limit=_resolved(time_limit_due) if time_limit_due else NO_DEADLINE,
        zone=UTC_ZONE,
    )


def test_card_deadline_line_keeps_a_row_deadlines_tier():
    row = _row(TIER_NOW + timedelta(days=5), deadline_tier=DeadlineTier.UPCOMING)

    line = card_deadline_line([row], _line_deadlines(), _policy(), TIER_NOW)

    assert line.next is not None
    assert line.next.deadline_tier == DeadlineTier.UPCOMING


def test_card_deadline_line_gives_a_time_limit_due_later_today_the_today_tier():
    line = card_deadline_line(
        [], _line_deadlines(TIER_NOW + timedelta(hours=2)), _policy(), TIER_NOW
    )

    assert line.next is not None
    assert line.next.title == COURSE_DEADLINE_TITLE
    assert line.next.deadline_tier == DeadlineTier.TODAY


def test_next_deadline_card_prefers_the_missed_deadline_to_the_next_one():
    missed = _row(TIER_NOW - timedelta(days=2), deadline_tier=DeadlineTier.MISSED)
    coming = _row(TIER_NOW + timedelta(days=5), deadline_tier=DeadlineTier.UPCOMING)

    picked = next_deadline_card(
        [coming, missed], _line_deadlines(), _policy(), TIER_NOW
    )

    assert picked is not None
    assert picked.deadline_tier == DeadlineTier.MISSED
    assert picked.due_at == missed["due_at"]


def test_next_deadline_card_is_none_without_an_open_deadline():
    assert next_deadline_card([], _line_deadlines(), _policy(), TIER_NOW) is None


def test_card_deadline_line_marks_a_past_time_limit_as_missed():
    line = card_deadline_line(
        [], _line_deadlines(TIER_NOW - timedelta(days=2)), _policy(), TIER_NOW
    )

    assert line.missed is not None
    assert line.missed.deadline_tier == DeadlineTier.MISSED
    assert line.next is None


REFERENCE_QUERY_BOUND = 3


def _reference_part(
    course: Course, *children: Topic | Form, order: int = 0
) -> CoursePart:
    """Attach a new part holding `children` in order to `course` as reference material."""
    part: CoursePart = CoursePartFactory()
    CourseReferencePartFactory(course=course, course_part=part, order=order)
    for position, child in enumerate(children):
        ContentCollectionItemFactory(
            collection_object=part, child_object=child, order=position
        )
    return part


@pytest.mark.django_db
def test_course_reference_topics_orders_parts_and_topics(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()
    second_topic, first_topic = TopicFactory(), TopicFactory()
    later = _reference_part(course, second_topic, first_topic, order=1)
    earlier = _reference_part(course, TopicFactory(), order=0)

    result = course_reference_topics(course)

    assert [part.course_part for part in result] == [earlier, later]
    assert result[1].topics == [second_topic, first_topic]


@pytest.mark.django_db
def test_course_reference_topics_drops_a_non_topic_child(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()
    topic = TopicFactory()
    _reference_part(course, FormFactory(), topic)

    result = course_reference_topics(course)

    assert result[0].topics == [topic]


@pytest.mark.django_db
def test_course_reference_topics_drops_a_part_with_only_a_form(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()
    _reference_part(course, FormFactory())

    assert course_reference_topics(course) == []


@pytest.mark.django_db
def test_course_reference_topics_drops_a_part_with_no_items(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()
    _reference_part(course)

    assert course_reference_topics(course) == []


@pytest.mark.django_db
def test_course_reference_topics_ignores_a_part_of_another_course(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()
    _reference_part(CourseFactory(), TopicFactory())

    assert course_reference_topics(course) == []


@pytest.mark.django_db
def test_course_reference_topics_part_slug_narrows_to_that_part(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()
    _reference_part(course, TopicFactory(), order=0)
    wanted = _reference_part(course, TopicFactory(), order=1)

    result = course_reference_topics(course, part_slug=wanted.slug)

    assert [part.course_part for part in result] == [wanted]


@pytest.mark.django_db
@pytest.mark.parametrize(("parts", "topics"), [(1, 1), (3, 3)])
def test_course_reference_topics_query_count_does_not_grow_with_content(
    mock_site_context: Site,
    django_assert_max_num_queries: DjangoAssertNumQueries,
    parts: int,
    topics: int,
) -> None:
    course = CourseFactory()
    for order in range(parts):
        _reference_part(course, *[TopicFactory() for _ in range(topics)], order=order)

    with django_assert_max_num_queries(REFERENCE_QUERY_BOUND):
        course_reference_topics(course)


@pytest.fixture
def part_and_topic_course(
    mock_site_context: Site,
) -> tuple[Course, CoursePart, Topic, Topic, Topic]:
    course: Course = CourseFactory()
    part: CoursePart = CoursePartFactory()
    first: Topic = TopicFactory()
    second: Topic = TopicFactory()
    loose: Topic = TopicFactory()
    course.items.create(child=part, order=0)
    course.items.create(child=loose, order=1)
    part.items.create(child=first, order=0)
    part.items.create(child=second, order=1)
    return course, part, first, second, loose


@pytest.mark.django_db
def test_get_course_index_omits_a_retired_child_of_a_part(
    part_and_topic_course: tuple[Course, CoursePart, Topic, Topic, Topic],
) -> None:
    course, _, first, second, _ = part_and_topic_course
    retire(first)

    (part_row, _) = get_course_index(UserFactory(), course, can_access_content=False)

    assert [child["title"] for child in part_row["children"]] == [second.title]


@pytest.mark.django_db
def test_get_course_index_rows_carry_index_and_position(
    part_and_topic_course: tuple[Course, CoursePart, Topic, Topic, Topic],
) -> None:
    course, _, _, _, _ = part_and_topic_course

    part_row, loose_row = get_course_index(
        UserFactory(), course, can_access_content=False
    )

    assert [
        (c["index"], c["position"], c["child_position"]) for c in part_row["children"]
    ] == [(1, 1, 1), (2, 1, 2)]
    assert (loose_row["index"], loose_row["position"]) == (3, 2)
    assert part_row["position"] == 1


@pytest.mark.django_db
def test_get_course_index_omits_a_retired_part_and_numbers_the_rest_from_one(
    part_and_topic_course: tuple[Course, CoursePart, Topic, Topic, Topic],
) -> None:
    course, part, _, _, loose = part_and_topic_course
    user = UserFactory()
    record = course_progress_record(course, user)
    retire(part)

    (row,) = get_course_index(
        user, course, can_access_content=True, course_progress=record
    )

    assert row["title"] == loose.title
    assert row["url"].endswith("/1/")


@pytest.mark.django_db
def test_get_content_status_reads_a_part_as_complete_when_its_live_children_are(
    part_and_topic_course: tuple[Course, CoursePart, Topic, Topic, Topic],
) -> None:
    course, part, first, second, _ = part_and_topic_course
    user = UserFactory()
    retire(first)
    done = topic_completion(course, user, second, complete_time=timezone.now())
    part_item = ContentCollectionItem.objects.get(child_id=part.pk)
    second_item = ContentCollectionItem.objects.get(child_id=second.pk)

    status, _ = get_content_status(part_item, READY, {second_item.pk: done}, {})

    assert status == COMPLETE


@pytest.mark.django_db
def test_get_item_part_is_none_for_a_topic_in_a_retired_part(
    part_and_topic_course: tuple[Course, CoursePart, Topic, Topic, Topic],
) -> None:
    course, part, first, _, _ = part_and_topic_course
    retire(part)

    assert get_item_part(Course.objects.get(pk=course.pk), first) is None


@pytest.mark.django_db
def test_get_resume_index_counts_only_live_items(
    part_and_topic_course: tuple[Course, CoursePart, Topic, Topic, Topic],
) -> None:
    course, _, first, second, _ = part_and_topic_course
    user = UserFactory()
    record = course_progress_record(course, user)
    record.last_accessed_item = ContentCollectionItem.objects.get(child_id=second.pk)
    record.save()
    retire(first)

    assert get_resume_index(user, Course.objects.get(pk=course.pk)) == 1


@pytest.mark.django_db
def test_outstanding_items_is_empty_once_every_live_child_is_done(
    part_and_topic_course: tuple[Course, CoursePart, Topic, Topic, Topic],
) -> None:
    course, _, first, second, loose = part_and_topic_course
    user = UserFactory()
    retire(first)
    topic_completion(course, user, second, complete_time=timezone.now())
    topic_completion(course, user, loose, complete_time=timezone.now())
    record = course_progress_record(course, user)

    assert outstanding_items(record, Course.objects.get(pk=course.pk)) == []


@pytest.mark.django_db
def test_course_reference_topics_drops_a_retired_topic(mock_site_context: Site) -> None:
    course = CourseFactory()
    live: Topic = TopicFactory()
    gone: Topic = TopicFactory()
    _reference_part(course, gone, live)
    retire(gone)

    (part,) = course_reference_topics(course)

    assert part.topics == [live]


@pytest.mark.django_db
def test_course_reference_topics_drops_a_retired_part(mock_site_context: Site) -> None:
    course = CourseFactory()
    part = _reference_part(course, TopicFactory())
    retire(part)

    assert course_reference_topics(course) == []


@pytest.mark.django_db
def test_index_for_collection_item_is_the_reverse_of_get_collection_item_for_index(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()
    for order in range(3):
        course.items.create(child=TopicFactory(), order=order)
    placements = course.viewable_collection_items()

    indexes = [index_for_collection_item(course, item) for item in placements]

    assert indexes == [1, 2, 3]
    assert [get_collection_item_for_index(course, i) for i in indexes] == placements


@pytest.mark.django_db
def test_index_for_collection_item_is_none_for_a_placement_outside_the_course(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()
    other = CourseFactory()
    placement = other.items.create(child=TopicFactory(), order=0)

    assert index_for_collection_item(course, placement) is None


def _reached_row(status: str, title: str, url: str | None = "/item/") -> dict:
    return {"status": status, "title": title, "url": url}


def test_reached_entry_prefers_the_item_under_way():
    rows = [
        _reached_row(FAILED, "failed"),
        _reached_row(READY, "ready"),
        _reached_row(IN_PROGRESS, "under way"),
    ]

    assert reached_entry(rows) == rows[2]


def test_reached_entry_prefers_ready_over_a_quiz_awaiting_a_resit():
    rows = [_reached_row(FAILED, "failed"), _reached_row(READY, "ready")]

    assert reached_entry(rows) == rows[1]


def test_reached_entry_returns_a_failed_quiz_when_nothing_else_is_open():
    rows = [
        _reached_row(COMPLETE, "done"),
        _reached_row(FAILED, "failed"),
        _reached_row(BLOCKED, "locked"),
    ]

    assert reached_entry(rows) == rows[1]


def test_reached_entry_passes_over_a_quiz_with_no_attempts_left():
    spent = {**_reached_row(FAILED, "spent"), "out_of_attempts": True}
    resit = _reached_row(FAILED, "can re-sit")

    assert reached_entry([spent, resit]) == resit
    assert reached_entry([spent]) is None


def test_reached_entry_is_none_when_every_row_is_complete_or_blocked():
    rows = [_reached_row(COMPLETE, "done", None), _reached_row(BLOCKED, "locked", None)]

    assert reached_entry(rows) is None


def test_reached_entry_finds_a_row_inside_a_part():
    inside = _reached_row(READY, "inside a part")
    rows = [{"status": COMPLETE, "title": "part", "url": None, "children": [inside]}]

    assert reached_entry(rows) == inside


def test_reached_entry_passes_over_a_row_without_a_url():
    unopenable = _reached_row(IN_PROGRESS, "no url", None)
    openable = _reached_row(READY, "ready")

    assert reached_entry([unopenable, openable]) == openable


@pytest.mark.django_db
def test_outline_step_rows_pairs_each_row_with_its_part_and_lists_a_part_once(
    part_and_topic_course: tuple[Course, CoursePart, Topic, Topic, Topic],
) -> None:
    course, _, _, _, _ = part_and_topic_course
    rows = get_course_index(UserFactory(), course, can_access_content=False)

    steps = outline_step_rows(rows, (1, 2))

    assert [(row["index"], part is not None) for row, part in steps] == [
        (1, True),
        (2, False),
    ]
    assert steps[0][1] is rows[0]


@pytest.mark.django_db
def test_outline_step_rows_gives_a_top_level_row_no_part(
    part_and_topic_course: tuple[Course, CoursePart, Topic, Topic, Topic],
) -> None:
    course, _, _, _, _ = part_and_topic_course
    rows = get_course_index(UserFactory(), course, can_access_content=False)

    steps = outline_step_rows(rows, (2, 3))

    assert [(row["index"], part is not None) for row, part in steps] == [
        (2, True),
        (3, False),
    ]


@pytest.mark.django_db
def test_outline_step_rows_returns_nothing_for_an_index_that_is_not_a_row(
    part_and_topic_course: tuple[Course, CoursePart, Topic, Topic, Topic],
) -> None:
    course, _, _, _, _ = part_and_topic_course
    rows = get_course_index(UserFactory(), course, can_access_content=False)

    assert outline_step_rows(rows, (99, 1)) == []


def _learner_before_visit(
    course: Course, topics: list[Topic], current_index: int, before: str | None
) -> User:
    """A registered learner who finished every topic before the current one, with the
    current topic's progress row in the state ``before`` names (None: no row yet)."""
    user: User = UserFactory()
    register_user_for_course(course, user)
    course_progress_record(course, user)
    for earlier in topics[: current_index - 1]:
        topic_completion(course, user, earlier, complete_time=timezone.now())
    if before is not None:
        topic_completion(
            course,
            user,
            topics[current_index - 1],
            complete_time=timezone.now() if before == "complete" else None,
        )
    return user


@pytest.mark.django_db
@pytest.mark.parametrize("current_index", [1, 2, 3])
@pytest.mark.parametrize("before", [None, "started", "complete"])
def test_mark_current_started_equals_a_rebuild_after_the_visit(
    part_and_topic_course: tuple[Course, CoursePart, Topic, Topic, Topic],
    current_index: int,
    before: str | None,
) -> None:
    course, _, first, second, loose = part_and_topic_course
    topics = [first, second, loose]
    user = _learner_before_visit(course, topics, current_index, before)
    record = course_progress_for(user, course)
    assert record is not None
    rows = get_course_index(
        user, course, current_index, can_access_content=True, course_progress=record
    )
    TopicProgress.objects.get_or_create(
        course_progress=record,
        collection_item=collection_item_for(course, topics[current_index - 1]),
        defaults={"topic": topics[current_index - 1], "site_id": record.site_id},
    )
    rebuilt = get_course_index(
        user, course, current_index, can_access_content=True, course_progress=record
    )

    assert mark_current_started(rows) == rebuilt
