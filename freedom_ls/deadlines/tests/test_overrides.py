from __future__ import annotations

from datetime import date, time, timedelta
from typing import cast

import pytest

from django.core.exceptions import ValidationError

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.deadlines.actions import DeadlineActionCode, DeadlineActionError
from freedom_ls.deadlines.factories import (
    CohortDeadlineOverrideFactory,
    LearnerDeadlineOverrideFactory,
)
from freedom_ls.deadlines.models import (
    CohortDeadlineOverride,
    DeadlineKind,
    LearnerDeadlineOverride,
)
from freedom_ls.deadlines.overrides import (
    clear_cohort_deadline_override,
    clear_learner_deadline_override,
    set_cohort_deadline_override,
    set_learner_deadline_override,
)
from freedom_ls.deadlines.resolver import (
    DeadlineSource,
    DeadlineValue,
    course_deadlines,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.tests.helpers import earlier_run_record
from freedom_ls.site_aware_models.factories import SiteTimeZoneConfigFactory
from freedom_ls.tests.audit_assertions import assert_entry

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("mock_site_context")]

FIXED = DeadlineValue(DeadlineKind.FIXED, due_date=date(2026, 5, 1))
LATER = DeadlineValue(DeadlineKind.FIXED, due_date=date(2026, 6, 1))
NO_DEADLINE = DeadlineValue(DeadlineKind.NONE)


def _item(course: Course, **fields: object) -> ContentCollectionItem:
    return cast(
        ContentCollectionItem,
        ContentCollectionItemFactory(
            collection_object=course,
            child_object=TopicFactory(title="Lift"),
            order=0,
            **fields,
        ),
    )


def _codes() -> list[str]:
    return list(
        AuditLogEntry.unscoped.order_by("created_at").values_list("action", flat=True)
    )


def test_setting_where_none_existed_writes_a_created_entry() -> None:
    course = cast(Course, CourseFactory())
    item = _item(course)
    record = cast(CourseProgress, CourseProgressFactory(course=course))
    actor = UserFactory()

    changed = set_learner_deadline_override(
        record, item, FIXED, actor=actor, reason=" Illness "
    )

    assert changed is True
    assert_entry(
        action="deadline_override.created",
        actor=actor,
        target=record.learner,
        target_label=record.learner.user.display_name,
        organisation=record.learner.organisation,
        subjects=[course],
        details={
            "course": course.title,
            "collection_item": "Lift",
            "value_before": None,
            "value_after": "fixed:2026-05-01",
        },
        reason="Illness",
    )


def test_a_new_value_writes_a_changed_entry_and_the_same_value_writes_nothing() -> None:
    record = cast(CourseProgress, CourseProgressFactory(course=CourseFactory()))
    actor = UserFactory()
    set_learner_deadline_override(record, None, FIXED, actor=actor)

    assert set_learner_deadline_override(record, None, LATER, actor=actor) is True
    assert set_learner_deadline_override(record, None, LATER, actor=actor) is False

    assert _codes() == ["deadline_override.created", "deadline_override.changed"]
    last = AuditLogEntry.unscoped.latest("created_at")
    assert last.details["value_before"] == "fixed:2026-05-01"
    assert last.details["value_after"] == "fixed:2026-06-01"
    assert LearnerDeadlineOverride.objects.get().due_date == date(2026, 6, 1)


def test_clearing_deletes_the_row_and_writes_a_deleted_entry() -> None:
    record = cast(CourseProgress, CourseProgressFactory(course=CourseFactory()))
    actor = UserFactory()
    set_learner_deadline_override(record, None, FIXED, actor=actor)

    assert clear_learner_deadline_override(record, None, actor=actor) is True
    assert clear_learner_deadline_override(record, None, actor=actor) is False

    assert not LearnerDeadlineOverride.objects.exists()
    assert _codes() == ["deadline_override.created", "deadline_override.deleted"]
    last = AuditLogEntry.unscoped.latest("created_at")
    assert last.details["value_before"] == "fixed:2026-05-01"
    assert last.details["value_after"] is None


def test_set_by_and_the_content_default_are_stamped() -> None:
    course = cast(Course, CourseFactory())
    item = _item(course, due_date=date(2026, 4, 1))
    record = cast(CourseProgress, CourseProgressFactory(course=course))
    actor = UserFactory()

    set_learner_deadline_override(record, item, FIXED, actor=actor, reason="Why")

    row = LearnerDeadlineOverride.objects.get()
    assert (row.set_by, row.reason, row.replaced_value) == (
        actor,
        "Why",
        "fixed:2026-04-01",
    )


def test_replaced_value_is_the_cohort_value_when_the_record_came_through_a_cohort() -> (
    None
):
    course = cast(Course, CourseFactory())
    item = _item(course, due_date=date(2026, 4, 1))
    registration = CohortCourseRegistrationFactory(course=course)
    learner = LearnerFactory(organisation=registration.cohort.organisation)
    CohortMembershipFactory(cohort=registration.cohort, learner=learner)
    CohortDeadlineOverrideFactory(
        cohort_registration=registration,
        collection_item=item,
        kind=DeadlineKind.RELATIVE,
        due_days_after_registration=10,
    )
    record = cast(
        CourseProgress,
        CourseProgressFactory(
            learner=learner,
            course=course,
            cohort_registration=registration,
            learner_registration=None,
        ),
    )

    set_learner_deadline_override(record, item, FIXED, actor=UserFactory())

    assert LearnerDeadlineOverride.objects.get().replaced_value == "relative:10"


def test_setting_an_override_on_an_earlier_run_is_refused() -> None:
    record = earlier_run_record(cohort=False)

    with pytest.raises(DeadlineActionError) as refusal:
        set_learner_deadline_override(record, None, FIXED, actor=UserFactory())

    assert refusal.value.code == DeadlineActionCode.RESTARTED
    assert not LearnerDeadlineOverride.objects.exists()


def test_clearing_an_override_on_an_earlier_run_is_refused() -> None:
    record = earlier_run_record(cohort=False)

    with pytest.raises(DeadlineActionError) as refusal:
        clear_learner_deadline_override(record, None, actor=UserFactory())

    assert refusal.value.code == DeadlineActionCode.RESTARTED


def test_a_fixed_value_with_no_date_is_refused_with_the_validation_error() -> None:
    record = cast(CourseProgress, CourseProgressFactory(course=CourseFactory()))

    with pytest.raises(DeadlineActionError) as caught:
        set_learner_deadline_override(
            record, None, DeadlineValue(DeadlineKind.FIXED), actor=UserFactory()
        )

    assert caught.value.code == DeadlineActionCode.INVALID_OVERRIDE
    assert isinstance(caught.value.__cause__, ValidationError)
    assert caught.value.__cause__.error_dict["due_date"][0].code == (
        "fixed_date_missing"
    )
    assert not LearnerDeadlineOverride.objects.exists()
    assert not AuditLogEntry.unscoped.exists()


def test_a_time_on_the_time_limit_row_is_refused() -> None:
    record = cast(CourseProgress, CourseProgressFactory(course=CourseFactory()))
    value = DeadlineValue(
        DeadlineKind.FIXED, due_date=date(2026, 5, 1), due_time=time(9)
    )

    with pytest.raises(DeadlineActionError) as caught:
        set_learner_deadline_override(record, None, value, actor=UserFactory())

    assert caught.value.code == DeadlineActionCode.INVALID_OVERRIDE
    assert isinstance(caught.value.__cause__, ValidationError)
    assert caught.value.__cause__.error_dict["due_time"][0].code == (
        "time_on_time_limit"
    )
    assert not LearnerDeadlineOverride.objects.exists()


def test_a_fixed_date_with_no_time_ends_at_the_last_microsecond_of_the_local_day() -> (
    None
):
    # Europe/London changes offset on 2026-03-29.
    SiteTimeZoneConfigFactory(time_zone="Europe/London")
    course = cast(Course, CourseFactory())
    item = _item(course)
    record = cast(CourseProgress, CourseProgressFactory(course=course))
    value = DeadlineValue(DeadlineKind.FIXED, due_date=date(2026, 3, 29))

    set_learner_deadline_override(record, item, value, actor=UserFactory())

    resolved = course_deadlines(record).items[item.pk]
    assert resolved.source == DeadlineSource.LEARNER
    assert resolved.due_at is not None
    local = resolved.due_at.astimezone(resolved.due_at.tzinfo)
    assert (local.date(), local.time()) == (date(2026, 3, 29), time.max)
    assert resolved.due_at.utcoffset() == timedelta(hours=1)


def test_an_override_of_none_reads_back_as_no_deadline() -> None:
    course = cast(Course, CourseFactory())
    item = _item(course, due_date=date(2026, 4, 1))
    record = cast(CourseProgress, CourseProgressFactory(course=course))

    set_learner_deadline_override(record, item, NO_DEADLINE, actor=UserFactory())

    assert course_deadlines(record).items[item.pk].due_at is None
    assert LearnerDeadlineOverrideFactory._meta.model.objects.get().kind == "none"


def test_setting_a_cohort_override_writes_a_cohort_entry_and_the_row() -> None:
    course = cast(Course, CourseFactory())
    item = _item(course)
    registration = CohortCourseRegistrationFactory(course=course)
    actor = UserFactory()

    changed = set_cohort_deadline_override(
        registration, item, FIXED, actor=actor, reason=" Term moved "
    )

    assert changed is True
    row = CohortDeadlineOverride.objects.get()
    assert (row.cohort_registration, row.collection_item) == (registration, item)
    assert (row.set_by, row.reason) == (actor, "Term moved")
    assert_entry(
        action="deadline_override.created",
        actor=actor,
        target=registration.cohort,
        target_label=registration.cohort.name,
        organisation=registration.cohort.organisation,
        reason="Term moved",
        details={
            "course": course.title,
            "collection_item": "Lift",
            "value_before": None,
            "value_after": FIXED.canonical(),
        },
    )


def test_setting_the_value_a_cohort_row_already_holds_changes_nothing() -> None:
    course = cast(Course, CourseFactory())
    item = _item(course)
    registration = CohortCourseRegistrationFactory(course=course)
    set_cohort_deadline_override(registration, item, FIXED, actor=UserFactory())

    changed = set_cohort_deadline_override(
        registration, item, FIXED, actor=UserFactory()
    )

    assert changed is False
    assert _codes() == ["deadline_override.created"]


def test_changing_and_clearing_a_cohort_override_write_their_own_entries() -> None:
    course = cast(Course, CourseFactory())
    registration = CohortCourseRegistrationFactory(course=course)

    set_cohort_deadline_override(registration, None, FIXED, actor=UserFactory())
    set_cohort_deadline_override(registration, None, LATER, actor=UserFactory())
    cleared = clear_cohort_deadline_override(registration, None, actor=UserFactory())
    again = clear_cohort_deadline_override(registration, None, actor=UserFactory())

    assert (cleared, again) == (True, False)
    assert _codes() == [
        "deadline_override.created",
        "deadline_override.changed",
        "deadline_override.deleted",
    ]
    assert not CohortDeadlineOverride.objects.exists()


def test_a_cohort_override_beats_the_content_default_for_a_learner_and_a_later_joiner() -> (
    None
):
    course = cast(Course, CourseFactory())
    item = _item(course, due_date=date(2026, 4, 1))
    registration = CohortCourseRegistrationFactory(course=course)
    set_cohort_deadline_override(registration, item, FIXED, actor=UserFactory())

    learner = LearnerFactory(organisation=registration.cohort.organisation)
    CohortMembershipFactory(cohort=registration.cohort, learner=learner)
    record = cast(
        CourseProgress,
        CourseProgressFactory(
            learner=learner,
            course=course,
            cohort_registration=registration,
            learner_registration=None,
        ),
    )

    resolved = course_deadlines(record).items[item.pk]
    assert resolved.source == DeadlineSource.COHORT_REGISTRATION
    assert resolved.due_at is not None
    assert resolved.due_at.date() == FIXED.due_date
