"""Restarting a learner's course: the new run, the untouched earlier run and
the readers that must resolve to the new one."""

from __future__ import annotations

import pytest

from django.apps import apps
from django.db.models import RestrictedError
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import (
    CourseRestartError,
    deactivate_registration,
    register_for_course,
    restart_course,
    self_register,
)
from freedom_ls.learner_management.models import (
    Learner,
    LearnerCourseRegistration,
    RunStartReason,
)
from freedom_ls.learner_management.queries import (
    CourseNotOpenError,
    learner_for_course,
)
from freedom_ls.learner_management.signals import registration_restarted
from freedom_ls.learner_progress.factories import (
    CourseProgressFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.learner_progress.queries import (
    course_progress_by_course_for,
    course_progress_for,
)
from freedom_ls.tests.retire import retire

pytestmark = pytest.mark.django_db


def _row(model: type[CourseProgress] | type[TopicProgress], pk: object) -> object:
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
def world(mock_site_context) -> _World:
    return _World()


def _restart(world: _World, reason: str = "Fresh start") -> LearnerCourseRegistration:
    return restart_course(world.learner, world.course, actor=world.actor, reason=reason)


def test_restart_leaves_the_earlier_runs_rows_unchanged(world: _World) -> None:
    before_record = _row(CourseProgress, world.record.pk)
    before_topic = _row(TopicProgress, world.topic_progress.pk)

    _restart(world)

    assert _row(CourseProgress, world.record.pk) == before_record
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


def _cohort_run(world: _World) -> None:
    LearnerCourseRegistration._base_manager.filter(pk=world.registration.pk).update(
        is_active=False
    )
    cohort = CohortFactory(organisation=world.learner.organisation)
    CohortMembershipFactory(cohort=cohort, learner=world.learner)
    CohortCourseRegistrationFactory(cohort=cohort, course=world.course)


@pytest.mark.parametrize(
    ("arrange", "reason", "error"),
    [
        (_no_run, "Fresh start", CourseRestartError),
        (_another_learner_holds_the_run, "Fresh start", CourseRestartError),
        (_inactive_registration, "Fresh start", CourseRestartError),
        (_inactive_learner, "Fresh start", CourseRestartError),
        (lambda world: None, "   ", CourseRestartError),
        (_retired_course, "Fresh start", CourseNotOpenError),
        (_cohort_run, "Fresh start", CourseRestartError),
    ],
    ids=[
        "no_run",
        "other_learner_row",
        "inactive_registration",
        "inactive_learner",
        "blank_reason",
        "retired_course",
        "cohort_run",
    ],
)
def test_restart_refusals_change_nothing(world: _World, arrange, reason, error) -> None:
    arrange(world)
    before = LearnerCourseRegistration._base_manager.count()

    with pytest.raises(error):
        _restart(world, reason)

    assert LearnerCourseRegistration._base_manager.count() == before
    assert not LearnerCourseRegistration._base_manager.filter(
        superseded_at__isnull=False
    ).exists()


def test_a_restart_under_another_sites_context_refuses_and_changes_nothing(
    world: _World, settings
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
    world: _World, django_capture_on_commit_callbacks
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
