"""Tests for carrying deadline overrides over when a re-sync moves a collection item."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from functools import partial
from pathlib import Path
from uuid import UUID

import pytest
import time_machine

from django.contrib.sites.models import Site
from django.db import connection
from django.test.utils import CaptureQueriesContext

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.management.commands.content_save import (
    save_content_to_db,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    Topic,
)
from freedom_ls.content_engine.moved_children import MovedChild, moved_children
from freedom_ls.content_engine.signals import collection_items_synced
from freedom_ls.content_engine.tests.helpers import collection_item_for
from freedom_ls.deadlines.factories import (
    CohortCourseRegistrationDeadlineConfigFactory,
    CohortDeadlineConfigFactory,
    CohortDeadlineOverrideFactory,
    CoursePauseFactory,
    DeadlineExtensionFactory,
    DeadlineReminderFactory,
    LearnerCourseRegistrationDeadlineConfigFactory,
    LearnerDeadlineOverrideFactory,
)
from freedom_ls.deadlines.models import (
    AfterAccessEnded,
    CohortDeadlineOverride,
    CoursePause,
    DeadlineExtension,
    DeadlineKind,
    DeadlineReminder,
    DeadlineReminderKind,
    DeadlineSwitch,
    ExtensionTarget,
    LearnerCourseRegistrationDeadlineConfig,
    LearnerDeadlineOverride,
)
from freedom_ls.deadlines.resolver import course_deadlines
from freedom_ls.deadlines.signals import (
    carry_over_deadline_overrides,
    delete_deadlines_on_removed_part_topics,
)
from freedom_ls.deadlines.tasks import remind_deadlines
from freedom_ls.deadlines.tests.helpers import (
    write_course,
    write_part,
    write_topic,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    LearnerCourseRegistration,
)
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.site_aware_models.tests.site_context import drop_ambient_request
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.retire import retire

PART_A = "01. A"
PART_B = "02. B"
PART_C = "03. C"


def _load(root: Path, site: Site) -> None:
    drop_ambient_request()
    save_content_to_db(root, site.name)


def _row_in_part(topic: Topic, part_title: str) -> ContentCollectionItem:
    return ContentCollectionItem._base_manager.get(
        child_id=topic.pk, course_part__title=part_title
    )


def _topic() -> Topic:
    topic: Topic = Topic.objects.get(title="moving")
    return topic


def _first_load_with_overrides(
    root: Path, site: Site
) -> tuple[ContentCollectionItem, CohortDeadlineOverride, LearnerDeadlineOverride]:
    """Load a topic in part A and put a cohort and a learner override on its row."""
    write_course(root)
    part_a = write_part(root, PART_A)
    write_part(root, PART_B)
    write_part(root, PART_C)
    write_topic(part_a, "moving")
    save_content_to_db(root, site.name)

    course = Course.objects.get()
    old_row = _row_in_part(_topic(), PART_A)
    cohort_override: CohortDeadlineOverride = CohortDeadlineOverrideFactory(
        cohort_registration=CohortCourseRegistrationFactory(course=course),
        collection_item=old_row,
    )
    learner_override: LearnerDeadlineOverride = LearnerDeadlineOverrideFactory(
        course_progress=CourseProgressFactory(course=course),
        collection_item=old_row,
    )
    return old_row, cohort_override, learner_override


def _move_topic_to_part_b(root: Path) -> None:
    (root / PART_A / "moving.md").rename(root / PART_B / "moving.md")


def _item_of(
    override: CohortDeadlineOverride | LearnerDeadlineOverride | DeadlineExtension,
) -> UUID | None:
    model = type(override)
    return model._base_manager.get(pk=override.pk).collection_item_id


@pytest.mark.django_db
def test_moving_a_topic_carries_both_override_models_to_the_new_row(
    site, mock_site_context, tmp_path
):
    old_row, cohort_override, learner_override = _first_load_with_overrides(
        tmp_path, site
    )
    _move_topic_to_part_b(tmp_path)

    _load(tmp_path, site)

    new_row = _row_in_part(_topic(), PART_B)
    assert new_row.pk != old_row.pk
    assert _item_of(cohort_override) == new_row.pk
    assert _item_of(learner_override) == new_row.pk
    assert ContentCollectionItem._base_manager.filter(pk=old_row.pk).exists()


@pytest.mark.django_db
def test_a_topic_moved_out_of_a_part_that_becomes_reference_keeps_its_overrides(
    site, mock_site_context, tmp_path
):
    _, cohort_override, learner_override = _first_load_with_overrides(tmp_path, site)
    write_topic(tmp_path / PART_A, "staying")
    _move_topic_to_part_b(tmp_path)
    (tmp_path / "reference").mkdir()
    (tmp_path / PART_A).rename(tmp_path / "reference" / PART_A)
    course_file = tmp_path / "course.md"
    course_file.write_text(
        course_file.read_text().removesuffix("---\n")
        + f"reference:\n  - path: reference/{PART_A}/part.yaml\n---\n"
    )

    _load(tmp_path, site)

    new_row = _row_in_part(_topic(), PART_B)
    assert _item_of(cohort_override) == new_row.pk
    assert _item_of(learner_override) == new_row.pk


@pytest.mark.django_db
def test_moving_a_topic_back_carries_the_overrides_to_the_row_it_left(
    site, mock_site_context, tmp_path
):
    """The way back reuses the row the first move left behind, so no row is created."""
    old_row, cohort_override, learner_override = _first_load_with_overrides(
        tmp_path, site
    )
    _move_topic_to_part_b(tmp_path)
    _load(tmp_path, site)
    (tmp_path / PART_B / "moving.md").rename(tmp_path / PART_A / "moving.md")

    _load(tmp_path, site)

    assert _row_in_part(_topic(), PART_A).pk == old_row.pk
    assert _item_of(cohort_override) == old_row.pk
    assert _item_of(learner_override) == old_row.pk


@pytest.mark.django_db
def test_every_extension_on_the_stale_and_the_returned_to_row_ends_on_the_new_row(
    site, mock_site_context, tmp_path
):
    old_row, _, learner_override = _first_load_with_overrides(tmp_path, site)
    record = learner_override.course_progress
    extend = partial(
        DeadlineExtensionFactory,
        site=site,
        course_progress=record,
        target_kind=ExtensionTarget.COLLECTION_ITEM,
    )
    carried_with_the_first_move = extend(collection_item=old_row)
    _move_topic_to_part_b(tmp_path)
    _load(tmp_path, site)
    stale_after_move = extend(collection_item=_row_in_part(_topic(), PART_B))
    already_there = extend(collection_item=old_row)
    (tmp_path / PART_B / "moving.md").rename(tmp_path / PART_A / "moving.md")

    _load(tmp_path, site)

    assert {
        _item_of(row)
        for row in (carried_with_the_first_move, stale_after_move, already_there)
    } == {old_row.pk}


@pytest.mark.django_db
def test_another_sites_extension_is_never_carried(site, mock_site_context, tmp_path):
    old_row, _, learner_override = _first_load_with_overrides(tmp_path, site)
    other_site_extension = DeadlineExtensionFactory(
        site=SiteFactory(),
        course_progress=learner_override.course_progress,
        target_kind=ExtensionTarget.COLLECTION_ITEM,
        collection_item=old_row,
    )
    _move_topic_to_part_b(tmp_path)

    _load(tmp_path, site)

    assert _item_of(other_site_extension) == old_row.pk


@pytest.mark.django_db
def test_an_override_already_on_the_row_a_topic_returns_to_stays_put(
    site, mock_site_context, tmp_path
):
    """Set on the stale row between loads, so the one on the row it left cannot move
    without clashing; the load succeeds and leaves both where they are."""
    old_row, cohort_override, learner_override = _first_load_with_overrides(
        tmp_path, site
    )
    _move_topic_to_part_b(tmp_path)
    _load(tmp_path, site)
    new_row = _row_in_part(_topic(), PART_B)
    later_cohort_override = CohortDeadlineOverrideFactory(
        site=site,
        cohort_registration=cohort_override.cohort_registration,
        collection_item=old_row,
    )
    later_learner_override = LearnerDeadlineOverrideFactory(
        site=site,
        course_progress=learner_override.course_progress,
        collection_item=old_row,
    )
    (tmp_path / PART_B / "moving.md").rename(tmp_path / PART_A / "moving.md")

    _load(tmp_path, site)

    assert _item_of(later_cohort_override) == old_row.pk
    assert _item_of(later_learner_override) == old_row.pk
    assert _item_of(cohort_override) == new_row.pk
    assert _item_of(learner_override) == new_row.pk


@pytest.mark.django_db
def test_a_reload_without_a_move_leaves_the_overrides(
    site, mock_site_context, tmp_path
):
    old_row, cohort_override, learner_override = _first_load_with_overrides(
        tmp_path, site
    )

    _load(tmp_path, site)

    assert _item_of(cohort_override) == old_row.pk
    assert _item_of(learner_override) == old_row.pk


@pytest.mark.django_db
def test_a_topic_placed_in_two_parts_on_purpose_keeps_its_overrides(
    site, mock_site_context, tmp_path
):
    old_row, cohort_override, learner_override = _first_load_with_overrides(
        tmp_path, site
    )
    write_part(tmp_path, PART_B, children=[f"../{PART_A}/moving.md"])

    _load(tmp_path, site)

    assert _row_in_part(_topic(), PART_B).pk != old_row.pk
    assert _item_of(cohort_override) == old_row.pk
    assert _item_of(learner_override) == old_row.pk


@pytest.mark.django_db
def test_reloading_one_part_of_a_double_placement_keeps_the_other_parts_overrides(
    site, mock_site_context, tmp_path
):
    """The topic sits in part A and, on purpose, in part B, and the overrides are on part
    B's row. Part B is not in a part-A-only load, so its row is not taken to be left
    behind."""
    _, cohort_override, learner_override = _first_load_with_overrides(tmp_path, site)
    write_part(tmp_path, PART_B, children=[f"../{PART_A}/moving.md"])
    _load(tmp_path, site)
    row_b = _row_in_part(_topic(), PART_B)
    for override in (cohort_override, learner_override):
        type(override)._base_manager.filter(pk=override.pk).update(
            collection_item=row_b
        )

    _load(tmp_path / PART_A, site)

    assert _item_of(cohort_override) == row_b.pk
    assert _item_of(learner_override) == row_b.pk


@pytest.mark.django_db
def test_a_child_with_two_stale_rows_keeps_its_overrides(
    site, mock_site_context, tmp_path
):
    old_row, cohort_override, learner_override = _first_load_with_overrides(
        tmp_path, site
    )
    second_stale_row = ContentCollectionItem.objects.create(
        site=site,
        collection=CoursePart.objects.get(title=PART_B),
        child=_topic(),
        order=0,
    )
    (tmp_path / PART_A / "moving.md").rename(tmp_path / PART_C / "moving.md")

    _load(tmp_path, site)

    assert _row_in_part(_topic(), PART_C).pk not in {old_row.pk, second_stale_row.pk}
    assert _item_of(cohort_override) == old_row.pk
    assert _item_of(learner_override) == old_row.pk


@pytest.mark.django_db
def test_another_sites_row_for_the_same_child_is_never_moved(
    site, mock_site_context, tmp_path
):
    old_row, cohort_override, learner_override = _first_load_with_overrides(
        tmp_path, site
    )
    other_site = SiteFactory(name="Other", domain="other.example")
    other_row = ContentCollectionItem._base_manager.create(
        site=other_site,
        collection_type=old_row.collection_type,
        collection_id=old_row.collection_id,
        child_type=old_row.child_type,
        child_id=old_row.child_id,
        order=5,
    )
    other_override = CohortDeadlineOverrideFactory(
        site=other_site,
        cohort_registration=cohort_override.cohort_registration,
        collection_item=other_row,
    )
    _move_topic_to_part_b(tmp_path)

    _load(tmp_path, site)

    new_row = _row_in_part(_topic(), PART_B)
    assert _item_of(cohort_override) == new_row.pk
    assert _item_of(learner_override) == new_row.pk
    assert _item_of(other_override) == other_row.pk


@pytest.mark.django_db
def test_a_receiver_that_raises_rolls_the_move_back(site, mock_site_context, tmp_path):
    old_row, cohort_override, learner_override = _first_load_with_overrides(
        tmp_path, site
    )
    _move_topic_to_part_b(tmp_path)

    def failing_receiver(**kwargs: object) -> None:
        raise RuntimeError("receiver failed")

    collection_items_synced.connect(failing_receiver, weak=False)
    try:
        with pytest.raises(RuntimeError, match="receiver failed"):
            _load(tmp_path, site)
    finally:
        collection_items_synced.disconnect(failing_receiver)

    assert _item_of(cohort_override) == old_row.pk
    assert _item_of(learner_override) == old_row.pk


def _receiver_query_count(root: Path, site: Site, topic_count: int) -> int:
    """The receiver's own queries for a first load of one course, one part, N topics."""
    write_course(root)
    part = write_part(root, PART_A)
    for index in range(topic_count):
        write_topic(part, f"topic-{index}")
    _load(root, site)
    rows = list(ContentCollectionItem._base_manager.filter(site=site))
    loaded = {(row.collection_type_id, row.collection_id) for row in rows}
    with CaptureQueriesContext(connection) as queries:
        carry_over_deadline_overrides(
            sender=ContentCollectionItem,
            site=site,
            moved=moved_children(site, rows, loaded),
        )
    return len(queries)


@pytest.mark.django_db
def test_a_first_loads_carry_over_cost_does_not_grow_with_the_rows(
    site, mock_site_context, tmp_path
):
    """Every row of a first load is new, and the receiver used to look its course up and
    rebuild the whole item tree once per row."""
    small = _receiver_query_count(tmp_path / "small", site, topic_count=3)
    large = _receiver_query_count(tmp_path / "large", site, topic_count=9)

    assert small == large


@pytest.mark.django_db
def test_removing_one_of_two_placements_keeps_an_override_on_a_retired_topic(
    site: Site, mock_site_context: Site
) -> None:
    course: Course = CourseFactory()
    part: CoursePart = CoursePartFactory()
    topic: Topic = TopicFactory()
    part.items.create(child=topic, order=0)
    course.items.create(child=part, order=0)
    second = course.items.create(child=part, order=1)
    item = ContentCollectionItem.objects.get(collection_id=part.pk, child_id=topic.pk)
    override = LearnerDeadlineOverrideFactory(
        course_progress=CourseProgressFactory(course=course), collection_item=item
    )
    retire(topic)
    second.delete()

    delete_deadlines_on_removed_part_topics(
        sender=ContentCollectionItem, site=site, course=course, part=part
    )

    assert LearnerDeadlineOverride.objects.filter(pk=override.pk).exists()


REMINDER_DUE_AT = datetime(2026, 11, 3, 23, 59, tzinfo=UTC)


def _carry(
    site: Site, stale: ContentCollectionItem, new_row: ContentCollectionItem
) -> None:
    carry_over_deadline_overrides(
        sender=ContentCollectionItem,
        site=site,
        moved=[MovedChild(course=Course.objects.get(), stale=stale, new_row=new_row)],
    )


def _reminder_item(reminder: DeadlineReminder) -> UUID | None:
    return DeadlineReminder._base_manager.get(pk=reminder.pk).collection_item_id


@pytest.mark.django_db
def test_moving_a_topic_carries_its_reminder_rows_to_the_new_row(
    site, mock_site_context, tmp_path
):
    old_row, _, learner_override = _first_load_with_overrides(tmp_path, site)
    reminder = DeadlineReminderFactory(
        site=site,
        course_progress=learner_override.course_progress,
        collection_item=old_row,
    )
    _move_topic_to_part_b(tmp_path)

    _load(tmp_path, site)

    assert _reminder_item(reminder) == _row_in_part(_topic(), PART_B).pk


@pytest.mark.django_db
def test_a_moved_placement_does_not_remind_again_for_the_same_deadline(
    site, mock_site_context, tmp_path, django_capture_on_commit_callbacks
):
    old_row, _, learner_override = _first_load_with_overrides(tmp_path, site)
    record = learner_override.course_progress
    due = date(2026, 11, 3)
    now = datetime(2026, 11, 10, 10, 0, tzinfo=UTC)
    ContentCollectionItem._base_manager.filter(pk=old_row.pk).update(due_date=due)
    LearnerDeadlineOverride._base_manager.filter(pk=learner_override.pk).delete()
    with (
        time_machine.travel(now, tick=False),
        django_capture_on_commit_callbacks(execute=True),
    ):
        remind_deadlines.call(record.site_id, [str(record.pk)])
    assert Notification._base_manager.count() == 1
    _move_topic_to_part_b(tmp_path)
    _load(tmp_path, site)
    new_row = _row_in_part(_topic(), PART_B)
    ContentCollectionItem._base_manager.filter(pk=old_row.pk).update(due_date=None)
    ContentCollectionItem._base_manager.filter(pk=new_row.pk).update(due_date=due)

    with (
        time_machine.travel(now, tick=False),
        django_capture_on_commit_callbacks(execute=True),
    ):
        remind_deadlines.call(record.site_id, [str(record.pk)])

    assert Notification._base_manager.count() == 1


@pytest.mark.django_db
def test_a_stale_reminder_already_on_the_new_row_stays_behind(
    site, mock_site_context, tmp_path
):
    old_row, _, learner_override = _first_load_with_overrides(tmp_path, site)
    record = learner_override.course_progress
    _move_topic_to_part_b(tmp_path)
    _load(tmp_path, site)
    new_row = _row_in_part(_topic(), PART_B)
    on_new_row = DeadlineReminderFactory(
        site=site,
        course_progress=record,
        collection_item=new_row,
        due_at=REMINDER_DUE_AT,
    )
    stale = DeadlineReminderFactory(
        site=site,
        course_progress=record,
        collection_item=old_row,
        due_at=REMINDER_DUE_AT,
    )

    _carry(site, old_row, new_row)

    assert (_reminder_item(stale), _reminder_item(on_new_row)) == (
        old_row.pk,
        new_row.pk,
    )


@pytest.mark.django_db
def test_a_stale_reminder_with_a_different_due_instant_moves_to_the_new_row(
    site, mock_site_context, tmp_path
):
    old_row, _, learner_override = _first_load_with_overrides(tmp_path, site)
    record = learner_override.course_progress
    _move_topic_to_part_b(tmp_path)
    _load(tmp_path, site)
    new_row = _row_in_part(_topic(), PART_B)
    DeadlineReminderFactory(
        site=site,
        course_progress=record,
        collection_item=new_row,
        due_at=REMINDER_DUE_AT,
    )
    stale = DeadlineReminderFactory(
        site=site,
        course_progress=record,
        collection_item=old_row,
        due_at=REMINDER_DUE_AT - timedelta(days=2),
        kind=DeadlineReminderKind.MISSED,
    )

    _carry(site, old_row, new_row)

    assert _reminder_item(stale) == new_row.pk


RUN_STARTED = datetime(2026, 3, 1, 9, 0, tzinfo=UTC)
RESTARTED = datetime(2026, 4, 10, 9, 0, tzinfo=UTC)
CHECKED = datetime(2026, 4, 11, 9, 0, tzinfo=UTC)


def _course_with_a_topic() -> tuple[Course, ContentCollectionItem]:
    course: Course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    return course, collection_item_for(course, topic)


def _restart_individual_run(
    course: Course,
) -> tuple[LearnerCourseRegistration, LearnerCourseRegistration]:
    learner = LearnerFactory()
    with time_machine.travel(RUN_STARTED, tick=False):
        registration: LearnerCourseRegistration = LearnerCourseRegistrationFactory(
            learner=learner, course=course
        )
    LearnerCourseRegistrationDeadlineConfigFactory(
        learner_registration=registration,
        mark_overdue=DeadlineSwitch.ON,
        grace_window=timedelta(days=2),
        after_access_ended=AfterAccessEnded.NOTHING,
        max_pauses=3,
    )
    with time_machine.travel(RESTARTED, tick=False):
        restart = restart_course(
            learner, course, actor=UserFactory(), reason="Fresh start"
        )
    return registration, restart


def _restart_cohort_run(
    course: Course,
) -> tuple[CohortCourseRegistration, LearnerCourseRegistration, Cohort]:
    learner = LearnerFactory()
    cohort: Cohort = CohortFactory(organisation=learner.organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    with time_machine.travel(RUN_STARTED, tick=False):
        registration: CohortCourseRegistration = CohortCourseRegistrationFactory(
            cohort=cohort, course=course
        )
        CourseProgressFactory(
            learner=learner,
            course=course,
            learner_registration=None,
            cohort_registration=registration,
        )
    with time_machine.travel(RESTARTED, tick=False):
        restart = restart_course(
            learner, course, actor=UserFactory(), reason="Fresh start"
        )
    return registration, restart, cohort


def _record_of(registration: LearnerCourseRegistration) -> CourseProgress:
    return CourseProgress._base_manager.get(learner_registration=registration)


@pytest.mark.django_db
def test_an_individual_restart_copies_the_earlier_registrations_config(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()

    _, restart = _restart_individual_run(course)

    config = restart.deadline_config
    assert (
        config.mark_overdue,
        config.grace_window,
        config.after_access_ended,
        config.max_pauses,
        config.close_items,
    ) == (
        DeadlineSwitch.ON,
        timedelta(days=2),
        AfterAccessEnded.NOTHING,
        3,
        DeadlineSwitch.INHERIT,
    )


@pytest.mark.django_db
def test_an_individual_restart_without_a_config_creates_none(
    mock_site_context: Site,
) -> None:
    learner = LearnerFactory()
    registration = LearnerCourseRegistrationFactory(learner=learner)

    restart = restart_course(
        learner, registration.course, actor=UserFactory(), reason="Fresh start"
    )

    assert not LearnerCourseRegistrationDeadlineConfig._base_manager.filter(
        learner_registration=restart
    ).exists()


@pytest.mark.django_db
def test_a_cohort_restart_writes_the_cohort_config_under_the_registrations(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()
    learner = LearnerFactory()
    cohort = CohortFactory(organisation=learner.organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
    CohortDeadlineConfigFactory(
        cohort=cohort,
        mark_overdue=DeadlineSwitch.ON,
        close_items=DeadlineSwitch.ON,
        grace_window=timedelta(days=1),
    )
    CohortCourseRegistrationDeadlineConfigFactory(
        cohort_registration=registration,
        close_items=DeadlineSwitch.OFF,
        grace_window=timedelta(days=5),
    )

    restart = restart_course(learner, course, actor=UserFactory(), reason="Fresh start")

    config = restart.deadline_config
    assert (config.mark_overdue, config.close_items, config.grace_window) == (
        DeadlineSwitch.ON,
        DeadlineSwitch.OFF,
        timedelta(days=5),
    )


@pytest.mark.django_db
def test_a_later_edit_to_the_cohort_config_does_not_reach_the_restarted_learner(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()
    learner = LearnerFactory()
    cohort = CohortFactory(organisation=learner.organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    CohortCourseRegistrationFactory(cohort=cohort, course=course)
    cohort_config = CohortDeadlineConfigFactory(
        cohort=cohort, mark_overdue=DeadlineSwitch.ON
    )
    restart = restart_course(learner, course, actor=UserFactory(), reason="Fresh start")

    cohort_config.mark_overdue = DeadlineSwitch.OFF
    cohort_config.save()

    restart.deadline_config.refresh_from_db()
    assert restart.deadline_config.mark_overdue == DeadlineSwitch.ON


@pytest.mark.django_db
def test_a_relative_deadline_of_an_individual_run_counts_from_the_restart(
    mock_site_context: Site,
) -> None:
    course, item = _course_with_a_topic()
    item.due_days_after_registration = 7
    item.save()
    _, restart = _restart_individual_run(course)

    due = course_deadlines(_record_of(restart), now=CHECKED).items[item.pk].due_at

    assert due is not None
    assert due.date() == RESTARTED.date() + timedelta(days=7)


@pytest.mark.django_db
def test_a_cohort_relative_override_counts_from_the_restart(
    mock_site_context: Site,
) -> None:
    course, item = _course_with_a_topic()
    learner = LearnerFactory()
    cohort = CohortFactory(organisation=learner.organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    with time_machine.travel(RUN_STARTED, tick=False):
        registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
        CourseProgressFactory(
            learner=learner,
            course=course,
            learner_registration=None,
            cohort_registration=registration,
        )
    CohortDeadlineOverrideFactory(
        cohort_registration=registration,
        collection_item=item,
        due_days_after_registration=7,
    )
    with time_machine.travel(RESTARTED, tick=False):
        restart = restart_course(
            learner, course, actor=UserFactory(), reason="Fresh start"
        )

    due = course_deadlines(_record_of(restart), now=CHECKED).items[item.pk].due_at

    assert due is not None
    assert due.date() == RESTARTED.date() + timedelta(days=7)


@pytest.mark.django_db
def test_a_cohort_absolute_override_carries_unchanged_with_the_actor_as_setter(
    mock_site_context: Site,
) -> None:
    course, item = _course_with_a_topic()
    learner = LearnerFactory()
    cohort = CohortFactory(organisation=learner.organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
    CohortDeadlineOverrideFactory(
        cohort_registration=registration,
        collection_item=item,
        kind=DeadlineKind.FIXED,
        due_date=date(2026, 6, 30),
        due_days_after_registration=None,
        reason="Exam week",
    )
    actor = UserFactory()

    restart = restart_course(learner, course, actor=actor, reason="Fresh start")

    carried = LearnerDeadlineOverride._base_manager.get(
        course_progress=_record_of(restart)
    )
    assert (
        carried.collection_item,
        carried.kind,
        carried.due_date,
        carried.set_by,
        carried.reason,
    ) == (item, DeadlineKind.FIXED, date(2026, 6, 30), actor, "Exam week")


@pytest.mark.django_db
def test_the_earlier_runs_pauses_and_extensions_stay_on_it(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()
    learner = LearnerFactory()
    registration = LearnerCourseRegistrationFactory(learner=learner, course=course)
    earlier = CourseProgressFactory(
        learner=learner, course=course, learner_registration=registration
    )
    pause = CoursePauseFactory(course_progress=earlier)
    extension = DeadlineExtensionFactory(course_progress=earlier)

    restart_course(learner, course, actor=UserFactory(), reason="Fresh start")

    assert (
        CoursePause._base_manager.filter(course_progress=earlier).get() == pause,
        DeadlineExtension._base_manager.filter(course_progress=earlier).get()
        == extension,
        CoursePause._base_manager.count(),
        DeadlineExtension._base_manager.count(),
    ) == (True, True, 1, 1)
