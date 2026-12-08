"""Factories for learner_progress models."""

from datetime import timedelta

import factory

from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.form_engine.factories import FormFactory, FormProgressFactory
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_progress.models import (
    AutoExit,
    AutoExitTrigger,
    CourseFormAttempt,
    CourseProgress,
    ExtraAttemptEntry,
    LastInteraction,
    TopicProgress,
)
from freedom_ls.site_aware_models.factories import SiteAwareFactory


class CourseProgressFactory(SiteAwareFactory):
    """Factory for creating CourseProgress instances.

    Builds the record directly rather than registering a learner and waiting
    for the signal receivers: they defer their work to transaction.on_commit,
    which never runs inside a test's rolled-back transaction.

    The default grant is an individual registration for this same learner and
    course, so the pairing clean() guards holds without the caller arranging
    it. For a cohort-granted record pass ``cohort_registration=...`` together
    with ``learner_registration=None``.
    """

    class Meta:
        model = CourseProgress

    learner = factory.SubFactory(LearnerFactory)
    course = factory.SubFactory(CourseFactory)
    learner_registration = factory.SubFactory(
        LearnerCourseRegistrationFactory,
        learner=factory.SelfAttribute("..learner"),
        course=factory.SelfAttribute("..course"),
    )


class TopicProgressFactory(SiteAwareFactory):
    """Factory for creating TopicProgress instances.

    ``topic`` drives the placement: the collection item is built to place that
    topic in the record's course, so ``TopicProgressFactory(topic=t)`` stays
    coherent. Pass ``collection_item=None`` for an orphaned row -- one whose
    placement has since been deleted -- or pass both to place a topic that is
    already in a collection.
    """

    class Meta:
        model = TopicProgress

    course_progress = factory.SubFactory(CourseProgressFactory)
    topic = factory.SubFactory(TopicFactory)
    collection_item = factory.SubFactory(
        ContentCollectionItemFactory,
        collection_object=factory.SelfAttribute("..course_progress.course"),
        child_object=factory.SelfAttribute("..topic"),
        site=factory.SelfAttribute("..site"),
    )


class CourseFormAttemptFactory(SiteAwareFactory):
    """Factory for creating CourseFormAttempt instances.

    Builds the `form_engine` attempt too, since a course-side row without one is
    not a state the application can reach. ``form`` drives both halves: the
    attempt is at that form, and the collection item places it in the record's
    course, so ``CourseFormAttemptFactory(form=f)`` stays coherent.

    Pass ``collection_item=None`` for an orphaned attempt -- one whose placement
    has since been deleted. Pass ``form_progress__completed_time`` and
    ``form_progress__scores`` to seed a finished sitting.
    """

    class Meta:
        model = CourseFormAttempt
        exclude = ("form",)

    #: Not a field on the model -- it exists so both sub-factories below can
    #: agree on one form without the caller naming it twice.
    form = factory.SubFactory(FormFactory)

    course_progress = factory.SubFactory(CourseProgressFactory)
    form_progress = factory.SubFactory(
        FormProgressFactory,
        form=factory.SelfAttribute("..form"),
        user=factory.SelfAttribute("..course_progress.learner.user"),
        site=factory.SelfAttribute("..site"),
    )
    collection_item = factory.SubFactory(
        ContentCollectionItemFactory,
        collection_object=factory.SelfAttribute("..course_progress.course"),
        child_object=factory.SelfAttribute("..form"),
        site=factory.SelfAttribute("..site"),
    )


class LastInteractionFactory(SiteAwareFactory):
    """A learner's last interaction, by default on no enforced page (no rule)."""

    class Meta:
        model = LastInteraction

    user = factory.SubFactory(UserFactory)
    last_interaction_at = factory.LazyFunction(timezone.now)


class AutoExitFactory(SiteAwareFactory):
    """One recorded auto exit from a 150 second rule on a topic placement."""

    class Meta:
        model = AutoExit

    course_progress = factory.SubFactory(CourseProgressFactory)
    collection_item = factory.SubFactory(
        ContentCollectionItemFactory,
        collection_object=factory.SelfAttribute("..course_progress.course"),
        child_object=factory.SubFactory(TopicFactory),
        site=factory.SelfAttribute("..site"),
    )
    last_interaction_at = factory.LazyFunction(
        lambda: timezone.now() - timedelta(minutes=5)
    )
    exited_at = factory.LazyAttribute(
        lambda o: o.last_interaction_at + timedelta(seconds=o.timeout_seconds)
    )
    observed_at = factory.LazyAttribute(lambda o: o.exited_at)
    timeout_seconds = 150
    warning_seconds = 60
    exit = PresenceExit.DASHBOARD
    trigger = AutoExitTrigger.CLIENT_COUNTDOWN


class ExtraAttemptEntryFactory(SiteAwareFactory):
    """Factory for creating ExtraAttemptEntry instances.

    The placement defaults to a form placed in the record's course. Pass
    ``kind=ExtraAttemptEntry.Kind.REVOKED`` for a revoke.
    """

    class Meta:
        model = ExtraAttemptEntry

    course_progress = factory.SubFactory(CourseProgressFactory)
    collection_item = factory.SubFactory(
        ContentCollectionItemFactory,
        collection_object=factory.SelfAttribute("..course_progress.course"),
        child_object=factory.SubFactory(FormFactory),
    )
    kind = ExtraAttemptEntry.Kind.GIVEN
    count = 1
    reason = "Lost connection mid-quiz"
    actor = factory.SubFactory(UserFactory)
    actor_label = factory.LazyAttribute(
        lambda o: o.actor.display_name if o.actor else ""
    )
