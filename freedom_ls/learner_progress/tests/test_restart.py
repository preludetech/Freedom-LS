"""Restarting a learner's course: the new run, the untouched earlier run and
the readers that must resolve to the new one."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

import pytest
import time_machine
from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks, SettingsWrapper

from django.apps import apps
from django.contrib.sites.models import Site
from django.db.models import RestrictedError
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.form_engine.enums import CompletionReason
from freedom_ls.form_engine.factories import FormFactory, QuestionAnswerFactory
from freedom_ls.form_engine.models import Form, FormProgress
from freedom_ls.form_engine.sweeps import complete_expired_sittings
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import (
    CourseAlreadyRestartedError,
    CourseRestartError,
    add_to_cohort,
    deactivate_registration,
    move_between_cohorts,
    register_for_course,
    restart_course,
    self_register,
)
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
    RunStartReason,
)
from freedom_ls.learner_management.queries import (
    CourseNotOpenError,
    learner_for_course,
    members_keeping_access,
    other_grants_for,
)
from freedom_ls.learner_management.signals import registration_restarted
from freedom_ls.learner_management.utils import is_registered_for_course
from freedom_ls.learner_progress.attempts import load_extra_attempts
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
    ExtraAttemptEntryFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.learner_progress.queries import (
    course_progress_by_course_for,
    course_progress_for,
)
from freedom_ls.learner_progress.tests.quiz_fixtures import ScoredQuiz
from freedom_ls.learner_progress.utils import ensure_course_progress_record
from freedom_ls.tests.retire import retire

pytestmark = pytest.mark.django_db


def _row(
    model: type[CourseProgress | TopicProgress | FormProgress], pk: object
) -> object:
    return model._base_manager.filter(pk=pk).values().get()


def _earlier_run_row(pk: object) -> object:
    """A record's row without `updated_at`, which a restart moves on the run it
    closes so integrators syncing on it see the run is no longer current."""
    row = CourseProgress._base_manager.filter(pk=pk).values().get()
    del row["updated_at"]
    return row


def _row_of(model: type[CohortCourseRegistration], pk: object) -> object:
    return model._base_manager.filter(pk=pk).values().get()


class _World:
    """A learner with a completed individual run."""

    def __init__(self) -> None:
        self.learner: Learner = LearnerFactory()
        self.course: Course = CourseFactory()
        self.actor: User = UserFactory()
        self.registration = LearnerCourseRegistrationFactory(
            learner=self.learner, course=self.course
        )
        self.record = CourseProgressFactory(
            learner=self.learner,
            course=self.course,
            learner_registration=self.registration,
            progress_percentage=100,
            completed_time=timezone.now(),
        )
        self.topic_progress = TopicProgressFactory(
            course_progress=self.record, complete_time=timezone.now()
        )


@pytest.fixture
def world(mock_site_context: Site) -> _World:
    return _World()


def _restart(world: _World, reason: str = "Fresh start") -> LearnerCourseRegistration:
    return restart_course(world.learner, world.course, actor=world.actor, reason=reason)


def test_restart_leaves_the_earlier_runs_rows_unchanged(world: _World) -> None:
    before_record = _earlier_run_row(world.record.pk)
    before_topic = _row(TopicProgress, world.topic_progress.pk)

    _restart(world)

    assert _earlier_run_row(world.record.pk) == before_record
    assert _row(TopicProgress, world.topic_progress.pk) == before_topic


def test_restart_supersedes_the_earlier_registration_without_deactivating_it(
    world: _World,
) -> None:
    new = _restart(world)

    world.registration.refresh_from_db()
    assert world.registration.superseded_at is not None
    assert world.registration.is_active is True
    assert new.previous_learner_registration_id == world.registration.pk
    assert new.start_reason == RunStartReason.RESTARTED
    assert new.restart_reason == "Fresh start"
    assert new.started_by == world.actor


def test_every_resolver_returns_the_new_run_at_zero_percent(world: _World) -> None:
    new = _restart(world)
    user = world.learner.user

    resolved = learner_for_course(user, world.course)
    by_course = course_progress_by_course_for(user, [world.course])
    single = course_progress_for(user, world.course)

    assert resolved is not None
    assert resolved.registration.pk == new.pk
    assert single is not None
    assert single.learner_registration_id == new.pk
    assert single.progress_percentage == 0
    assert by_course[world.course.pk].pk == single.pk


def test_a_second_restart_supersedes_the_first_restart_registration(
    world: _World,
) -> None:
    first = _restart(world)

    second = _restart(world, "Again")

    first.refresh_from_db()
    assert first.superseded_at is not None
    assert second.previous_learner_registration_id == first.pk


def test_a_restart_naming_a_run_already_restarted_refuses_and_changes_nothing(
    world: _World,
) -> None:
    first = _restart(world)

    with pytest.raises(CourseAlreadyRestartedError):
        restart_course(
            world.learner,
            world.course,
            actor=world.actor,
            reason="Again",
            expected_registration_id=world.registration.pk,
        )

    first.refresh_from_db()
    assert first.superseded_at is None
    assert LearnerCourseRegistration._base_manager.count() == 2


def _no_run(world: _World) -> None:
    TopicProgress._base_manager.filter(pk=world.topic_progress.pk).delete()
    CourseProgress._base_manager.filter(pk=world.record.pk).delete()
    LearnerCourseRegistration._base_manager.filter(pk=world.registration.pk).delete()


def _another_learner_holds_the_run(world: _World) -> None:
    other = LearnerFactory(user=world.learner.user)
    world.learner = other


def _inactive_registration(world: _World) -> None:
    world.registration.is_active = False
    world.registration.save(update_fields=["is_active"])


def _inactive_learner(world: _World) -> None:
    world.learner.is_active = False
    world.learner.save(update_fields=["is_active"])


def _retired_course(world: _World) -> None:
    retire(world.course)


@pytest.mark.parametrize(
    ("arrange", "reason", "error"),
    [
        (_no_run, "Fresh start", CourseRestartError),
        (_another_learner_holds_the_run, "Fresh start", CourseRestartError),
        (_inactive_registration, "Fresh start", CourseRestartError),
        (_inactive_learner, "Fresh start", CourseRestartError),
        (lambda world: None, "   ", CourseRestartError),
        (_retired_course, "Fresh start", CourseNotOpenError),
    ],
    ids=[
        "no_run",
        "other_learner_row",
        "inactive_registration",
        "inactive_learner",
        "blank_reason",
        "retired_course",
    ],
)
def test_restart_refusals_change_nothing(
    world: _World,
    arrange: Callable[[_World], None],
    reason: str,
    error: type[Exception],
) -> None:
    arrange(world)
    before = LearnerCourseRegistration._base_manager.count()

    with pytest.raises(error):
        _restart(world, reason)

    assert LearnerCourseRegistration._base_manager.count() == before
    assert not LearnerCourseRegistration._base_manager.filter(
        superseded_at__isnull=False
    ).exists()


def test_a_restart_under_another_sites_context_refuses_and_changes_nothing(
    world: _World, settings: SettingsWrapper
) -> None:
    from freedom_ls.tests.factories import SiteFactory
    from freedom_ls.tests.site_context import site_context

    with site_context(SiteFactory()), pytest.raises(CourseRestartError):
        _restart(world)

    world.registration.refresh_from_db()
    assert world.registration.superseded_at is None


def test_restart_writes_one_audit_entry_with_actor_and_reason(world: _World) -> None:
    _restart(world, "Needs another go")

    entry = AuditLogEntry.objects.get(action="registration.restarted")
    assert entry.actor == world.actor
    assert entry.reason == "Needs another go"
    assert entry.details["previous_course_progress_id"] == str(world.record.pk)


def test_restart_fires_no_registration_added_webhook_or_notification(
    world: _World, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    notification = apps.get_model("freedom_ls_comms", "Notification")
    event = apps.get_model("freedom_ls_webhooks", "WebhookEvent")

    with django_capture_on_commit_callbacks(execute=True):
        _restart(world)

    assert not event.objects.filter(
        event_type__in=["registration.added", "registration.deactivated"]
    ).exists()
    assert not notification.objects.filter(category="course.registered").exists()


def test_a_receiver_that_raises_rolls_the_restart_back(world: _World) -> None:
    def explode(**kwargs: object) -> None:
        raise RuntimeError("receiver failed")

    registration_restarted.connect(explode, weak=False, dispatch_uid="test_explode")
    try:
        with pytest.raises(RuntimeError):
            _restart(world)
    finally:
        registration_restarted.disconnect(dispatch_uid="test_explode")

    world.registration.refresh_from_db()
    assert world.registration.superseded_at is None
    assert LearnerCourseRegistration._base_manager.count() == 1


def test_registering_a_restarted_learner_changes_nothing(world: _World) -> None:
    _restart(world)

    assert register_for_course(world.learner, world.course) is False


def test_register_after_deactivation_reactivates_the_restart_registration(
    world: _World,
) -> None:
    new = _restart(world)
    deactivate_registration(world.learner, world.course)

    reactivated = register_for_course(world.learner, world.course)

    new.refresh_from_db()
    world.registration.refresh_from_db()
    assert reactivated is True
    assert new.is_active is True
    assert world.registration.is_active is True


def test_deactivating_deactivates_the_restart_registration_not_the_superseded_one(
    world: _World,
) -> None:
    new = _restart(world)

    deactivate_registration(world.learner, world.course)

    new.refresh_from_db()
    world.registration.refresh_from_db()
    assert new.is_active is False
    assert world.registration.is_active is True


def test_self_register_reactivates_the_restart_registration(world: _World) -> None:
    new = _restart(world)
    deactivate_registration(world.learner, world.course)

    self_register(world.learner.user, world.learner.organisation, world.course)

    new.refresh_from_db()
    assert new.is_active is True
    assert LearnerCourseRegistration._base_manager.count() == 2


def test_an_earlier_registration_cannot_be_deleted_on_its_own(world: _World) -> None:
    _restart(world)
    TopicProgress._base_manager.filter(pk=world.topic_progress.pk).delete()
    CourseProgress._base_manager.filter(pk=world.record.pk).delete()

    with pytest.raises(RestrictedError):
        world.registration.delete()


class _CohortWorld:
    """Two members of one cohort, each with a record under its registration."""

    def __init__(self) -> None:
        self.course: Course = CourseFactory()
        self.actor: User = UserFactory()
        self.learner: Learner = LearnerFactory()
        self.other: Learner = LearnerFactory(organisation=self.learner.organisation)
        self.cohort = CohortFactory(organisation=self.learner.organisation)
        CohortMembershipFactory(cohort=self.cohort, learner=self.learner)
        CohortMembershipFactory(cohort=self.cohort, learner=self.other)
        self.registration = CohortCourseRegistrationFactory(
            cohort=self.cohort, course=self.course
        )
        self.record = CourseProgressFactory(
            learner=self.learner,
            course=self.course,
            learner_registration=None,
            cohort_registration=self.registration,
            progress_percentage=60,
        )
        self.other_record = CourseProgressFactory(
            learner=self.other,
            course=self.course,
            learner_registration=None,
            cohort_registration=self.registration,
            progress_percentage=30,
        )

    def restart(self, reason: str = "Fresh start") -> LearnerCourseRegistration:
        return restart_course(
            self.learner, self.course, actor=self.actor, reason=reason
        )


@pytest.fixture
def cohort_world(mock_site_context: Site) -> _CohortWorld:
    return _CohortWorld()


def _resolved_record(world: _CohortWorld) -> CourseProgress:
    record = course_progress_for(world.learner.user, world.course)
    assert record is not None
    return record


def test_cohort_restart_leaves_the_cohort_registration_and_other_members_unchanged(
    cohort_world: _CohortWorld,
) -> None:
    registration_before = _row_of(
        CohortCourseRegistration, cohort_world.registration.pk
    )
    other_before = _row(CourseProgress, cohort_world.other_record.pk)
    record_before = _earlier_run_row(cohort_world.record.pk)

    cohort_world.restart()

    assert (
        _row_of(CohortCourseRegistration, cohort_world.registration.pk)
        == registration_before
    )
    assert _row(CourseProgress, cohort_world.other_record.pk) == other_before
    assert _earlier_run_row(cohort_world.record.pk) == record_before


def test_cohort_restart_links_the_restart_registration_to_the_cohort_registration(
    cohort_world: _CohortWorld,
) -> None:
    registration = cohort_world.restart()

    assert registration.previous_cohort_registration == cohort_world.registration
    assert registration.previous_learner_registration is None
    assert registration.start_reason == RunStartReason.RESTARTED


def test_every_resolver_returns_the_restart_record_for_a_cohort_learner(
    cohort_world: _CohortWorld,
) -> None:
    registration = cohort_world.restart()

    resolved = learner_for_course(cohort_world.learner.user, cohort_world.course)
    record = _resolved_record(cohort_world)
    by_course = course_progress_by_course_for(
        cohort_world.learner.user, [cohort_world.course]
    )

    assert resolved is not None
    assert resolved.registration == registration
    assert record.learner_registration == registration
    assert record.progress_percentage == 0
    assert by_course[cohort_world.course.pk] == record


def test_the_restart_run_stays_current_after_joining_a_second_cohort(
    cohort_world: _CohortWorld,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    registration = cohort_world.restart()
    second = CohortFactory(organisation=cohort_world.learner.organisation)
    CohortCourseRegistrationFactory(cohort=second, course=cohort_world.course)

    with django_capture_on_commit_callbacks(execute=True):
        add_to_cohort(cohort_world.learner, second)

    resolved = learner_for_course(cohort_world.learner.user, cohort_world.course)
    assert resolved is not None
    assert resolved.registration == registration
    assert _resolved_record(cohort_world).learner_registration == registration
    assert (
        course_progress_by_course_for(cohort_world.learner.user, [cohort_world.course])[
            cohort_world.course.pk
        ].learner_registration
        == registration
    )


def test_a_second_cohort_restart_supersedes_the_first_and_the_cohort_run_stays_closed(
    cohort_world: _CohortWorld,
) -> None:
    first = cohort_world.restart()
    second = cohort_world.restart("Again")

    first.refresh_from_db()
    assert first.superseded_at is not None
    assert second.previous_learner_registration == first
    resolved = learner_for_course(cohort_world.learner.user, cohort_world.course)
    assert resolved is not None
    assert resolved.registration == second


@pytest.mark.parametrize("individual_is_active", [True, False])
def test_a_cohort_restart_supersedes_an_individual_registration_the_learner_also_holds(
    cohort_world: _CohortWorld, individual_is_active: bool
) -> None:
    individual = LearnerCourseRegistrationFactory(
        learner=cohort_world.learner,
        course=cohort_world.course,
        is_active=individual_is_active,
    )

    registration = cohort_world.restart()

    individual.refresh_from_db()
    assert individual.superseded_at is not None
    assert list(
        LearnerCourseRegistration._base_manager.filter(
            learner=cohort_world.learner,
            course=cohort_world.course,
            superseded_at__isnull=True,
        )
    ) == [registration]


def test_a_cohort_move_carries_nothing_from_the_closed_record(
    cohort_world: _CohortWorld,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    destination = CohortFactory(organisation=cohort_world.learner.organisation)
    destination_registration = CohortCourseRegistrationFactory(
        cohort=destination, course=cohort_world.course
    )
    registration = cohort_world.restart()
    restart_record = _resolved_record(cohort_world)

    with django_capture_on_commit_callbacks(execute=True):
        move_between_cohorts(cohort_world.learner, cohort_world.cohort, destination)

    cohort_world.record.refresh_from_db()
    assert cohort_world.record.cohort_registration == cohort_world.registration
    assert cohort_world.record.progress_percentage == 60
    restart_record.refresh_from_db()
    assert restart_record.learner_registration == registration
    assert restart_record.cohort_registration is None
    assert not CourseProgress._base_manager.filter(
        pk=cohort_world.record.pk, cohort_registration=destination_registration
    ).exists()


def test_members_keeping_access_names_a_restarted_cohort_learner(
    cohort_world: _CohortWorld,
) -> None:
    cohort_world.restart()

    assert cohort_world.learner in members_keeping_access(cohort_world.registration)
    assert cohort_world.other not in members_keeping_access(cohort_world.registration)
    assert other_grants_for(cohort_world.learner, cohort_world.course) == [
        cohort_world.cohort
    ]


def test_deactivating_the_restart_registration_removes_access_while_in_the_cohort(
    cohort_world: _CohortWorld,
) -> None:
    cohort_world.restart()
    assert is_registered_for_course(cohort_world.learner.user, cohort_world.course)

    deactivate_registration(cohort_world.learner, cohort_world.course)

    assert not is_registered_for_course(cohort_world.learner.user, cohort_world.course)
    assert cohort_world.other.user in _users_registered(cohort_world)


def _users_registered(world: _CohortWorld) -> list[User]:
    return [
        learner.user
        for learner in (world.learner, world.other)
        if is_registered_for_course(learner.user, world.course)
    ]


def _deactivate_the_cohort(world: _CohortWorld) -> None:
    world.cohort.is_active = False
    world.cohort.save(update_fields=["is_active"])


def _deactivate_the_cohort_registration(world: _CohortWorld) -> None:
    world.registration.is_active = False
    world.registration.save(update_fields=["is_active"])


def _remove_from_the_cohort(world: _CohortWorld) -> None:
    CohortMembership._base_manager.filter(
        learner=world.learner, cohort=world.cohort
    ).delete()


@pytest.mark.parametrize(
    "change",
    [
        _deactivate_the_cohort,
        _deactivate_the_cohort_registration,
        _remove_from_the_cohort,
    ],
    ids=["cohort", "cohort_registration", "membership"],
)
def test_ending_the_cohort_grant_leaves_the_restarted_learner_as_they_were(
    cohort_world: _CohortWorld, change: Callable[[_CohortWorld], None]
) -> None:
    registration = cohort_world.restart()

    change(cohort_world)

    assert is_registered_for_course(cohort_world.learner.user, cohort_world.course)
    resolved = learner_for_course(cohort_world.learner.user, cohort_world.course)
    assert resolved is not None
    assert resolved.registration == registration


class _TimedQuizWorld:
    """A learner part-way through a timed quiz, with the sitting still open."""

    def __init__(self, scored_quiz: ScoredQuiz) -> None:
        self.course, self.form, self.question, self.right, _ = scored_quiz
        Form.objects.filter(pk=self.form.pk).update(time_limit_minutes=30)
        self.learner: Learner = LearnerFactory()
        self.registration = LearnerCourseRegistrationFactory(
            learner=self.learner, course=self.course
        )
        self.record = CourseProgressFactory(
            learner=self.learner,
            course=self.course,
            learner_registration=self.registration,
            progress_percentage=0,
        )
        attempt = CourseFormAttemptFactory(
            course_progress=self.record,
            collection_item=ContentCollectionItem.objects.get(
                collection_id=self.course.pk, child_id=self.form.pk
            ),
            form=self.form,
        )
        self.sitting: FormProgress = attempt.form_progress
        answer = QuestionAnswerFactory(
            form_progress=self.sitting, question=self.question
        )
        answer.selected_options.add(self.right)

    def restart(self) -> LearnerCourseRegistration:
        return restart_course(
            self.learner, self.course, actor=UserFactory(), reason="Fresh start"
        )


@pytest.fixture
def timed_quiz_world(
    course_with_scored_quiz: Callable[..., ScoredQuiz],
) -> _TimedQuizWorld:
    return _TimedQuizWorld(course_with_scored_quiz())


def test_a_restart_completes_the_open_sitting_of_the_earlier_run_with_a_score(
    timed_quiz_world: _TimedQuizWorld,
) -> None:
    timed_quiz_world.restart()

    sitting = FormProgress._base_manager.get(pk=timed_quiz_world.sitting.pk)
    assert sitting.completion_reason == CompletionReason.COURSE_RESTARTED
    assert sitting.completed_time is not None
    assert sitting.scores == {"score": 1, "max_score": 1}
    assert sitting.answers.count() == 1


def test_closing_the_open_sitting_leaves_the_earlier_run_row_as_it_was(
    timed_quiz_world: _TimedQuizWorld,
) -> None:
    before = _earlier_run_row(timed_quiz_world.record.pk)

    timed_quiz_world.restart()

    assert _earlier_run_row(timed_quiz_world.record.pk) == before


def test_the_sweep_changes_nothing_on_an_earlier_run_after_a_restart(
    timed_quiz_world: _TimedQuizWorld,
) -> None:
    timed_quiz_world.restart()
    sitting_before = _row(FormProgress, timed_quiz_world.sitting.pk)
    record_before = _row(CourseProgress, timed_quiz_world.record.pk)

    with time_machine.travel(timezone.now() + timedelta(hours=3), tick=False):
        sweep = complete_expired_sittings()

    assert sweep.completed == 0
    assert _row(FormProgress, timed_quiz_world.sitting.pk) == sitting_before
    assert _row(CourseProgress, timed_quiz_world.record.pk) == record_before


def test_a_sitting_the_learner_already_finished_keeps_its_reason(
    timed_quiz_world: _TimedQuizWorld,
) -> None:
    timed_quiz_world.sitting.complete()

    timed_quiz_world.restart()

    sitting = FormProgress._base_manager.get(pk=timed_quiz_world.sitting.pk)
    assert sitting.completion_reason == CompletionReason.LEARNER_SUBMITTED


def test_a_restart_starts_a_run_with_no_extra_attempts_and_keeps_the_earlier_runs(
    world: _World,
) -> None:
    placement = ContentCollectionItemFactory(
        collection_object=world.course, child_object=FormFactory(max_attempts=2)
    )
    ExtraAttemptEntryFactory(
        course_progress=world.record, collection_item=placement, count=2
    )

    new_registration = _restart(world)

    new_run = ensure_course_progress_record(
        world.learner, world.course, new_registration
    )
    assert (
        load_extra_attempts(world.record, placement).count,
        load_extra_attempts(new_run, placement).count,
    ) == (2, 0)
