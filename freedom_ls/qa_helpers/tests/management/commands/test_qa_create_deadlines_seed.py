"""The deadlines seed strips the QA learners' overrides and completions, dates the fresh
learner's record as of now, and leaves other learners' rows alone."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from pytest_mock import MockerFixture

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.utils import timezone

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.models import ContentCollectionItem, Course, CoursePart
from freedom_ls.deadlines.factories import (
    CohortDeadlineOverrideFactory,
    LearnerDeadlineOverrideFactory,
)
from freedom_ls.deadlines.loader import get_deadline_policy
from freedom_ls.deadlines.models import (
    AfterAccessEnded,
    CohortDeadlineConfig,
    CohortDeadlineOverride,
    CoursePause,
    DeadlineExtension,
    LearnerCourseRegistrationDeadlineConfig,
    LearnerDeadlineOverride,
)
from freedom_ls.deadlines.queries import open_pause
from freedom_ls.deadlines.resolver import course_deadlines
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_progress.factories import (
    CourseProgressFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_deadlines_seed import (
    COHORT_NAME,
    PEOPLE_NAMES,
)
from freedom_ls.qa_helpers.seeded_courses import (
    ensure_warehouse_induction_course,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation
from freedom_ls.site_aware_models.models import SiteTimeZoneConfig

pytestmark = pytest.mark.dev_tooling


@pytest.fixture
def qa_site(mock_site_context) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


@pytest.mark.django_db
def test_seed_strips_qa_residue_and_spares_other_learners(qa_site):
    parts = ensure_warehouse_induction_course(qa_site)
    organisation = ensure_your_brand_organisation(qa_site)
    cohort_registration = CohortCourseRegistrationFactory(
        cohort=CohortFactory(organisation=organisation, name=COHORT_NAME),
        course=parts,
    )
    cohort_override = CohortDeadlineOverrideFactory(
        cohort_registration=cohort_registration
    )

    fresh = LearnerFactory(
        user=UserFactory(email="megan.pretorius@yourbrand.test"),
        organisation=organisation,
    )
    old_record = CourseProgressFactory(learner=fresh, course=parts)
    old_registration = old_record.learner_registration
    learner_override = LearnerDeadlineOverrideFactory(course_progress=old_record)
    completion = TopicProgressFactory(
        course_progress=old_record, complete_time=timezone.now()
    )

    bystander_record = CourseProgressFactory(course=parts)
    bystander_override = LearnerDeadlineOverrideFactory(
        course_progress=bystander_record
    )

    call_command("qa_create_deadlines_seed")

    assert not CohortDeadlineOverride._base_manager.filter(
        pk=cohort_override.pk
    ).exists()
    assert not LearnerDeadlineOverride._base_manager.filter(
        pk=learner_override.pk
    ).exists()
    assert not TopicProgress._base_manager.filter(pk=completion.pk).exists()
    assert LearnerCourseRegistration._base_manager.filter(
        pk=old_registration.pk
    ).exists()
    assert LearnerDeadlineOverride._base_manager.filter(
        pk=bystander_override.pk
    ).exists()

    fresh_record = CourseProgress._base_manager.get(
        learner__user__email="megan.pretorius@yourbrand.test", course=parts
    )
    assert timezone.now() - fresh_record.created_at < timedelta(minutes=1)
    cohort_record = CourseProgress._base_manager.get(
        learner__user__email="tumelo.sithole@yourbrand.test", course=parts
    )
    assert cohort_record.cohort_registration == cohort_registration
    assert cohort_record.created_at == datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    assert not CourseProgress._base_manager.filter(
        learner__user__email="jabu.mkhize@yourbrand.test"
    ).exists()
    config = SiteTimeZoneConfig._base_manager.get(site=qa_site)
    assert config.time_zone == "Africa/Johannesburg"


def _seed_record(email: str, course: Course) -> CourseProgress:
    return CourseProgress._base_manager.get(learner__user__email=email, course=course)


def _item_deadline(record: CourseProgress, title: str) -> datetime | None:
    item = next(
        item
        for item in record.course.viewable_collection_items()
        if getattr(item.child, "title", None) == title
    )
    return course_deadlines(record).items[item.pk].due_at


PAUSE_AND_EXTENSION_EMAILS = (
    "kabelo.moloi@yourbrand.test",
    "zanele.cele@yourbrand.test",
    "henri.joubert@yourbrand.test",
    "farai.chikwanha@yourbrand.test",
)


def _assert_the_policies_resolve(parts: Course, plain: Course) -> None:
    policy = get_deadline_policy()
    solo = policy.resolve(_seed_record("anele.zulu@yourbrand.test", parts))
    assert solo.close_items is True
    assert solo.grace_window == timedelta(days=3)
    assert solo.end_course_access is False
    cohort = policy.resolve(_seed_record("tumelo.sithole@yourbrand.test", parts))
    assert cohort.end_course_access is True
    assert cohort.after_access_ended == AfterAccessEnded.OUTLINE_AND_RESULTS
    solo_plain = policy.resolve(_seed_record("anele.zulu@yourbrand.test", plain))
    assert solo_plain.end_course_access is True
    assert solo_plain.after_access_ended == AfterAccessEnded.NOTHING
    fresh = policy.resolve(_seed_record("megan.pretorius@yourbrand.test", parts))
    assert fresh.close_items is False
    assert fresh.end_course_access is False

    restored = _seed_record("ruth.kgosana@yourbrand.test", parts)
    restored_limit = course_deadlines(restored).time_limit.due_at
    assert restored_limit is not None
    assert restored_limit - timezone.now() > timedelta(days=29)
    assert policy.resolve(restored).end_course_access is True
    ended = course_deadlines(_seed_record("anele.zulu@yourbrand.test", plain))
    assert ended.time_limit.due_at is not None
    assert ended.time_limit.due_at < timezone.now()


def _assert_the_overrides_attempt_and_completion(parts: Course) -> None:
    solo = _seed_record("anele.zulu@yourbrand.test", parts)
    feedback = LearnerDeadlineOverride._base_manager.get(
        course_progress=solo, collection_item__isnull=False
    )
    assert feedback.collection_item is not None
    assert getattr(feedback.collection_item.child, "title", None) == "Course Feedback"
    attempt = solo.form_attempts.get()
    assert attempt.form_progress.completed_time is None
    assert attempt.collection_item is not None
    assert getattr(attempt.collection_item.child, "title", None) == "Knowledge Check"
    cohort = _seed_record("tumelo.sithole@yourbrand.test", parts)
    welcome = TopicProgress._base_manager.get(course_progress=cohort)
    assert welcome.topic.title == "Welcome"
    assert welcome.complete_time is not None


def _assert_the_people_are_named_and_in_your_brand() -> None:
    your_brand = Organisation._base_manager.get(name="Your Brand")
    assert Cohort._base_manager.get(name=COHORT_NAME).organisation == your_brand
    assert (
        Learner._base_manager.filter(user__email__in=list(PEOPLE_NAMES))
        .exclude(organisation=your_brand)
        .count()
        == 0
    )

    users = list(User.objects.filter(email__in=list(PEOPLE_NAMES)))
    assert all(user.first_name and user.last_name for user in users)
    assert (
        identities_that_read_as_test_data(
            users, Cohort._base_manager.filter(name=COHORT_NAME)
        )
        == []
    )


def _assert_the_pauses_and_extensions_hold(course: Course) -> None:
    now = timezone.now()
    paused = _seed_record("kabelo.moloi@yourbrand.test", course)
    paused_open = open_pause(paused, now)
    assert paused_open is not None
    assert paused_open.planned_resume_on is not None
    assert timedelta(days=1) < now - paused_open.started_at < timedelta(days=3)
    assert course_deadlines(paused, now=now).pause == paused_open
    assert paused.form_attempts.count() == 1
    assert paused.topic_progress.count() == 2

    no_resume = _seed_record("zanele.cele@yourbrand.test", course)
    no_resume_pause = open_pause(no_resume, timezone.now())
    assert no_resume_pause is not None
    assert no_resume_pause.planned_resume_on is None

    resumed = _seed_record("henri.joubert@yourbrand.test", course)
    assert open_pause(resumed, now) is None
    pause = CoursePause._base_manager.get(course_progress=resumed)
    assert pause.ended_at is not None
    assert pause.paused_days(now, course_deadlines(resumed).zone) == 3

    extended = _seed_record("farai.chikwanha@yourbrand.test", course)
    assert open_pause(extended, timezone.now()) is None

    extended = _seed_record("farai.chikwanha@yourbrand.test", course)
    assert sorted(
        DeadlineExtension._base_manager.filter(course_progress=extended).values_list(
            "days", flat=True
        )
    ) == [2, 5, 7]

    extended = _seed_record("farai.chikwanha@yourbrand.test", course)
    key_ideas_due = _item_deadline(extended, "Key Ideas")
    assert key_ideas_due is not None
    assert timedelta(days=27) < key_ideas_due - extended.created_at < timedelta(days=29)

    assert CoursePause._base_manager.count() == 3


def _assert_each_pause_and_extension_learner_keeps_one_aged_record(
    course: Course,
) -> None:
    now = timezone.now()
    records = {
        email: list(
            CourseProgress._base_manager.filter(
                learner__user__email=email, course=course
            )
        )
        for email in PAUSE_AND_EXTENSION_EMAILS
    }
    assert {email: len(found) for email, found in records.items()} == dict.fromkeys(
        PAUSE_AND_EXTENSION_EMAILS, 1
    )
    young = [
        email
        for email, (record,) in records.items()
        if now - record.created_at <= timedelta(days=9)
    ]
    assert young == []
    unaged_welcome = [
        email
        for email, (record,) in records.items()
        if not record.topic_progress.filter(
            topic__title="Welcome", complete_time__lt=now - timedelta(days=8)
        ).exists()
    ]
    assert unaged_welcome == []


def _row_counts() -> tuple[int, ...]:
    return (
        Course._base_manager.count(),
        CoursePart._base_manager.count(),
        ContentCollectionItem._base_manager.count(),
        AuditLogEntry._base_manager.count(),
        LearnerCourseRegistration._base_manager.count(),
    )


@pytest.mark.django_db
def test_two_runs_build_the_documented_people_policies_and_pauses(qa_site):
    call_command("qa_create_deadlines_seed")

    parts = Course._base_manager.get(slug="warehouse-induction")
    plain = Course._base_manager.get(slug="receiving-goods")
    _assert_the_policies_resolve(parts, plain)
    _assert_the_overrides_attempt_and_completion(parts)
    _assert_the_people_are_named_and_in_your_brand()
    counts = _row_counts()

    call_command("qa_create_deadlines_seed")

    assert _row_counts() == counts
    assert Course._base_manager.filter(slug="warehouse-induction").count() == 1
    assert CohortDeadlineConfig._base_manager.count() == 1
    assert LearnerCourseRegistrationDeadlineConfig._base_manager.count() == 3
    assert LearnerDeadlineOverride._base_manager.count() == 3
    assert (
        LearnerDeadlineOverride._base_manager.filter(
            course_progress__learner__user__email="anele.zulu@yourbrand.test",
            collection_item__isnull=True,
        ).count()
        == 1
    )
    emails = list(PEOPLE_NAMES)
    assert User.objects.filter(email__in=emails).count() == len(emails)
    assert Cohort._base_manager.filter(name=COHORT_NAME).count() == 1
    _assert_the_pauses_and_extensions_hold(parts)
    _assert_each_pause_and_extension_learner_keeps_one_aged_record(parts)


@pytest.mark.django_db
def test_a_run_that_fails_while_pausing_leaves_the_next_run_to_build_the_pauses(
    qa_site, mocker: MockerFixture
):
    mocker.patch(
        "freedom_ls.qa_helpers.management.commands.qa_create_deadlines_seed.pause_course",
        side_effect=RuntimeError("pause failed"),
    )
    with pytest.raises(RuntimeError):
        call_command("qa_create_deadlines_seed")
    mocker.stopall()

    call_command("qa_create_deadlines_seed")

    assert CoursePause._base_manager.count() == 3
