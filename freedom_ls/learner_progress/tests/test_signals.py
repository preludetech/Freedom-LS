from __future__ import annotations

from collections.abc import Callable
from typing import cast
from unittest.mock import patch
from uuid import UUID

import pytest

from django.apps import apps
from django.core import serializers
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem, Course, Topic
from freedom_ls.content_engine.signals import course_retirement_changed
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import FormProgress, FormQuestion
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import (
    deactivate_learner,
    move_between_cohorts,
    register_for_course,
    restart_course,
)
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    CohortMembership,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.signals import cohort_membership_moved
from freedom_ls.learner_management.utils import (
    deactivate_cohort_registration,
    register_cohort_for_course,
)
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.mark_moderation import moderate_mark
from freedom_ls.learner_progress.models import (
    CourseFormAttempt,
    CourseProgress,
    TopicProgress,
)
from freedom_ls.learner_progress.queries import (
    completed_form_item_ids,
    course_progress_for,
)
from freedom_ls.learner_progress.signals import _ensure_and_announce
from freedom_ls.learner_progress.tests.helpers import (
    age_updated_at,
    cohort_record,
    cohort_registration,
    course_progress_record,
    make_move_world,
)
from freedom_ls.learner_progress.tests.quiz_fixtures import ScoredQuiz, SitQuiz
from freedom_ls.tests.retire import retire
from freedom_ls.tests.site_context import drop_ambient_request


def _webhook_events():
    # Looked up by label: learner_management does not depend on webhooks.
    return apps.get_model("freedom_ls_webhooks", "WebhookEvent").objects.all()


# Contracts of the post_save receiver that recalculates course progress.
#
# test_models.py covers the happy path — and doubles as the proof that the
# receiver is connected at all. These pin the edges the receiver has to get right
# that a save() override used to get for free.


@pytest.fixture
def topic_placement(mock_site_context):
    """A record, and the collection item placing one topic in its course."""
    course = CourseFactory()
    record: CourseProgress = CourseProgressFactory(course=course)
    collection_item = ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=0
    )
    return record, collection_item


@pytest.mark.django_db
def test_creating_an_already_complete_row_does_not_recalculate(topic_placement):
    """A row that arrives complete never made a transition."""
    record, collection_item = topic_placement

    TopicProgressFactory(
        course_progress=record,
        collection_item=collection_item,
        topic=collection_item.child,
        complete_time=timezone.now(),
    )

    record.refresh_from_db()
    assert record.progress_percentage == 0


@pytest.mark.django_db
def test_completing_a_form_recalculates_once(mock_site_context, monkeypatch):
    """complete() saves more than once, but it announces the completion once.

    The recalculation hangs off form_engine's `form_attempt_completed`, not off
    post_save, so the repeated saves inside complete() cannot each trigger one.
    """
    from freedom_ls.learner_progress import signals

    course = CourseFactory()
    form = FormFactory(strategy="QUIZ")
    collection_item = ContentCollectionItemFactory(
        collection_object=course, child_object=form, order=0
    )
    record: CourseProgress = CourseProgressFactory(course=course)

    calls = []
    monkeypatch.setattr(
        signals,
        "recalculate_progress_percentage",
        lambda course_progress: calls.append(course_progress),
    )

    fp: FormProgress = CourseFormAttemptFactory(
        course_progress=record,
        collection_item=collection_item,
        form=form,
    ).form_progress
    fp.complete()

    assert calls == [record]


@pytest.mark.django_db
def test_completing_a_form_on_another_site_recalculates_its_course_progress(
    mock_site_context, monkeypatch
):
    """A sweep completes sittings with no request, so the current site is not theirs."""
    from freedom_ls.learner_progress import signals
    from freedom_ls.tests.factories import SiteFactory
    from freedom_ls.tests.site_context import site_context

    with site_context(SiteFactory()):
        course = CourseFactory()
        form = FormFactory(strategy="QUIZ")
        collection_item = ContentCollectionItemFactory(
            collection_object=course, child_object=form, order=0
        )
        record: CourseProgress = CourseProgressFactory(course=course)
        fp: FormProgress = CourseFormAttemptFactory(
            course_progress=record, collection_item=collection_item, form=form
        ).form_progress

    calls = []
    monkeypatch.setattr(
        signals,
        "recalculate_progress_percentage",
        lambda course_progress: calls.append(course_progress),
    )

    fp.complete()

    assert calls == [record]


@pytest.mark.django_db
def test_completing_a_form_sat_outside_a_course_recalculates_nothing(
    mock_site_context, monkeypatch
):
    """An attempt with no CourseFormAttempt has no percentage to move."""
    from freedom_ls.form_engine.factories import FormProgressFactory
    from freedom_ls.learner_progress import signals

    calls = []
    monkeypatch.setattr(
        signals,
        "recalculate_progress_percentage",
        lambda course_progress: calls.append(course_progress),
    )

    FormProgressFactory(form=FormFactory(strategy="QUIZ")).complete()

    assert calls == []


@pytest.mark.django_db
def test_queryset_update_does_not_recalculate(topic_placement):
    """post_save does not fire for queryset.update(), and callers are told so."""
    record, collection_item = topic_placement

    tp: TopicProgress = TopicProgressFactory(
        course_progress=record,
        collection_item=collection_item,
        topic=collection_item.child,
    )
    TopicProgress.objects.filter(pk=tp.pk).update(complete_time=timezone.now())

    record.refresh_from_db()
    assert record.progress_percentage == 0


@pytest.mark.django_db
def test_loaddata_does_not_recalculate(topic_placement):
    """A raw save writes exactly the fixture's rows and derives nothing extra.

    Passes with or without the receiver's `raw` guard today: the deserializer
    builds the instance with its completion time already set, so the transition
    check declines first. Pins the behaviour, not the guard.
    """
    record, collection_item = topic_placement

    tp: TopicProgress = TopicProgressFactory(
        course_progress=record,
        collection_item=collection_item,
        topic=collection_item.child,
    )
    tp.complete_time = timezone.now()
    serialized = serializers.serialize("json", [tp])
    TopicProgress.objects.filter(pk=tp.pk).delete()

    for deserialized in serializers.deserialize("json", serialized):
        deserialized.save()

    record.refresh_from_db()
    assert record.progress_percentage == 0


@pytest.mark.django_db
def test_recalculate_progress_percentage_catches_up_a_bulk_written_record(
    topic_placement,
):
    """The escape hatch bulk writers are told to call.

    Rows written already complete never fire the transition the receiver
    watches for, so a seeder or an import has to ask for the recalculation
    itself. Same result the receiver would have produced.
    """
    from freedom_ls.learner_progress.signals import recalculate_progress_percentage

    record, collection_item = topic_placement
    TopicProgressFactory(
        course_progress=record,
        collection_item=collection_item,
        topic=collection_item.child,
        complete_time=timezone.now(),
    )
    record.refresh_from_db()
    assert record.progress_percentage == 0

    recalculate_progress_percentage(record)

    record.refresh_from_db()
    assert record.progress_percentage == 100


@pytest.fixture
def form_placement(mock_site_context):
    """A record, and the collection item placing one quiz in its course."""
    course = CourseFactory()
    record: CourseProgress = CourseProgressFactory(course=course)
    form = FormFactory(strategy="QUIZ")
    collection_item = ContentCollectionItemFactory(
        collection_object=course, child_object=form, order=0
    )
    return record, collection_item, form


@pytest.mark.django_db
def test_deleting_a_completed_topic_row_recalculates(
    topic_placement, django_capture_on_commit_callbacks
):
    """Removing a completion takes it out of the stored percentage."""
    from freedom_ls.learner_progress.signals import recalculate_progress_percentage

    record, collection_item = topic_placement
    tp: TopicProgress = TopicProgressFactory(
        course_progress=record,
        collection_item=collection_item,
        topic=collection_item.child,
        complete_time=timezone.now(),
    )
    recalculate_progress_percentage(record)

    with django_capture_on_commit_callbacks(execute=True):
        TopicProgress.objects.filter(pk=tp.pk).delete()

    record.refresh_from_db()
    assert record.progress_percentage == 0


@pytest.mark.django_db
@pytest.mark.parametrize("deleted", ["form_progress", "course_attempt"])
def test_deleting_a_completed_form_attempt_recalculates(
    form_placement, django_capture_on_commit_callbacks, deleted
):
    """Deleting either half of a finished sitting takes it out of the percentage."""
    from freedom_ls.learner_progress.models import CourseFormAttempt
    from freedom_ls.learner_progress.signals import recalculate_progress_percentage

    record, collection_item, form = form_placement
    attempt: CourseFormAttempt = CourseFormAttemptFactory(
        course_progress=record,
        collection_item=collection_item,
        form=form,
        form_progress__completed_time=timezone.now(),
    )
    recalculate_progress_percentage(record)
    record.refresh_from_db()
    assert record.progress_percentage == 100

    with django_capture_on_commit_callbacks(execute=True):
        if deleted == "form_progress":
            FormProgress.objects.filter(pk=attempt.form_progress_id).delete()
        else:
            CourseFormAttempt.objects.filter(pk=attempt.pk).delete()

    record.refresh_from_db()
    assert record.progress_percentage == 0


@pytest.mark.django_db
def test_deleting_a_record_with_its_rows_recalculates_nothing(
    topic_placement, django_capture_on_commit_callbacks, monkeypatch
):
    """A record deleted along with its rows has no percentage left to fix."""
    from freedom_ls.learner_progress import signals

    record, collection_item = topic_placement
    TopicProgressFactory(
        course_progress=record,
        collection_item=collection_item,
        topic=collection_item.child,
        complete_time=timezone.now(),
    )
    calls = []
    monkeypatch.setattr(
        signals,
        "recalculate_progress_percentage",
        lambda course_progress: calls.append(course_progress),
    )

    with django_capture_on_commit_callbacks(execute=True):
        CourseProgress.objects.filter(pk=record.pk).delete()

    assert calls == []


@pytest.mark.django_db
def test_deleting_an_unfinished_topic_row_recalculates_nothing(
    topic_placement, django_capture_on_commit_callbacks, monkeypatch
):
    """A row that never completed was never counted."""
    from freedom_ls.learner_progress import signals

    record, collection_item = topic_placement
    tp: TopicProgress = TopicProgressFactory(
        course_progress=record,
        collection_item=collection_item,
        topic=collection_item.child,
    )
    calls = []
    monkeypatch.setattr(
        signals,
        "recalculate_progress_percentage",
        lambda course_progress: calls.append(course_progress),
    )

    with django_capture_on_commit_callbacks(execute=True):
        TopicProgress.objects.filter(pk=tp.pk).delete()

    assert calls == []


@pytest.mark.django_db
class TestRecalculationMovesUpdatedAt:
    def _complete_topic(
        self, record: CourseProgress, collection_item: ContentCollectionItem
    ) -> None:
        TopicProgressFactory(
            course_progress=record,
            collection_item=collection_item,
            topic=collection_item.child,
            complete_time=timezone.now(),
        )

    def test_a_changed_percentage_advances_updated_at_and_not_last_accessed_time(
        self, topic_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        from freedom_ls.learner_progress.signals import (
            recalculate_progress_percentage,
        )

        record, collection_item = topic_placement
        visited_at = timezone.now()
        CourseProgress._base_manager.filter(pk=record.pk).update(
            last_accessed_time=visited_at
        )
        self._complete_topic(record, collection_item)
        past = age_updated_at(record)
        record = CourseProgress.objects.get(pk=record.pk)

        recalculate_progress_percentage(record)

        record.refresh_from_db()
        assert (
            record.progress_percentage,
            record.updated_at > past,
            record.last_accessed_time,
        ) == (100, True, visited_at)

    def test_an_unchanged_percentage_leaves_updated_at(
        self, topic_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        from freedom_ls.learner_progress.signals import (
            recalculate_progress_percentage,
        )

        record, _ = topic_placement
        past = age_updated_at(record)
        record = CourseProgress.objects.get(pk=record.pk)

        recalculate_progress_percentage(record)

        record.refresh_from_db()
        assert record.updated_at == past

    def test_a_stale_instance_still_writes_the_recalculated_percentage(
        self, topic_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        from freedom_ls.learner_progress.signals import (
            recalculate_progress_percentage,
        )

        record, _ = topic_placement
        CourseProgress._base_manager.filter(pk=record.pk).update(progress_percentage=55)
        assert record.progress_percentage == 0

        recalculate_progress_percentage(record)

        record.refresh_from_db()
        assert record.progress_percentage == 0


# Records are minted from registrations, by the receivers in signals.py.
#
# The receivers defer their work to `transaction.on_commit`, which a test's
# rolled-back transaction never reaches, so every test that expects a record
# drives them through `django_capture_on_commit_callbacks`.


@pytest.mark.django_db
class TestRegistrationMintsARecord:
    def test_registering_a_learner_creates_one_record(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        learner = LearnerFactory()
        course = CourseFactory()

        with django_capture_on_commit_callbacks(execute=True):
            registration = LearnerCourseRegistrationFactory(
                learner=learner, course=course
            )

        records = CourseProgress.objects.filter(learner=learner, course=course)
        assert records.count() == 1
        assert records.get().learner_registration_id == registration.pk

    def test_registering_a_cohort_creates_one_record_per_active_member(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        cohort = CohortFactory()
        course = CourseFactory()
        member = CohortMembershipFactory(cohort=cohort)
        CohortMembershipFactory(
            cohort=cohort,
            learner=LearnerFactory(organisation=cohort.organisation, is_active=False),
        )

        with django_capture_on_commit_callbacks(execute=True):
            registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)

        records = CourseProgress.objects.filter(cohort_registration=registration)
        assert [record.learner_id for record in records] == [member.learner_id]

    def test_adding_a_member_to_a_registered_cohort_creates_a_record(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        cohort = CohortFactory()
        registration = CohortCourseRegistrationFactory(cohort=cohort)

        with django_capture_on_commit_callbacks(execute=True):
            membership = CohortMembershipFactory(cohort=cohort)

        assert CourseProgress.objects.filter(
            learner=membership.learner, cohort_registration=registration
        ).exists()

    def test_adding_a_member_to_an_inactive_registration_creates_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        """A withdrawn cohort registration grants nothing to a new member."""
        cohort = CohortFactory()
        CohortCourseRegistrationFactory(cohort=cohort, is_active=False)

        with django_capture_on_commit_callbacks(execute=True):
            CohortMembershipFactory(cohort=cohort)

        assert not CourseProgress.objects.exists()

    def test_registering_a_learner_inactive_creates_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        """An import of a past enrolment grants nothing, and announces nothing."""
        with (
            patch(
                "freedom_ls.webhooks.events.fire_webhook_event_for_site"
            ) as mock_fire,
            django_capture_on_commit_callbacks(execute=True),
        ):
            LearnerCourseRegistrationFactory(is_active=False)

        assert not CourseProgress.objects.exists()
        mock_fire.assert_not_called()

    def test_registering_a_cohort_inactive_creates_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        """The same rule on the cohort side, members already in place or not."""
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort)

        with django_capture_on_commit_callbacks(execute=True):
            CohortCourseRegistrationFactory(cohort=cohort, is_active=False)

        assert not CourseProgress.objects.exists()

    def test_activating_an_inactive_registration_creates_the_record(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        """The record is withheld until the registration grants access, not for good."""
        registration = LearnerCourseRegistrationFactory(is_active=False)

        with django_capture_on_commit_callbacks(execute=True):
            registration.is_active = True
            registration.save()

        assert (
            CourseProgress.objects.filter(learner_registration=registration).count()
            == 1
        )


@pytest.mark.django_db
class TestReRegistrationChangesNothing:
    """Registering again is a no-op, so a returning learner keeps their work."""

    def test_saving_the_registration_again_creates_no_second_record(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            registration = LearnerCourseRegistrationFactory()
        record = CourseProgress.objects.get(learner_registration=registration)
        CourseProgress.objects.filter(pk=record.pk).update(progress_percentage=42)

        with django_capture_on_commit_callbacks(execute=True):
            registration.save()

        assert CourseProgress.objects.count() == 1
        record.refresh_from_db()
        assert record.progress_percentage == 42

    def test_reactivating_a_registration_creates_no_second_record(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            registration = LearnerCourseRegistrationFactory()
        record = CourseProgress.objects.get(learner_registration=registration)
        CourseProgress.objects.filter(pk=record.pk).update(progress_percentage=42)

        registration.is_active = False
        registration.save()
        with django_capture_on_commit_callbacks(execute=True):
            registration.is_active = True
            registration.save()

        assert CourseProgress.objects.count() == 1
        record.refresh_from_db()
        assert record.progress_percentage == 42

    def test_re_adding_a_cohort_member_creates_no_second_record(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        cohort = CohortFactory()
        CohortCourseRegistrationFactory(cohort=cohort)
        with django_capture_on_commit_callbacks(execute=True):
            membership = CohortMembershipFactory(cohort=cohort)
        record = CourseProgress.objects.get(learner=membership.learner)
        CourseProgress.objects.filter(pk=record.pk).update(progress_percentage=42)

        with django_capture_on_commit_callbacks(execute=True):
            membership.save()

        assert CourseProgress.objects.count() == 1
        record.refresh_from_db()
        assert record.progress_percentage == 42


@pytest.mark.django_db
class TestNothingRetiresARecord:
    """Removal and deactivation are access decisions; the work stays recorded."""

    def test_deleting_a_membership_leaves_the_record(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        cohort = CohortFactory()
        CohortCourseRegistrationFactory(cohort=cohort)
        with django_capture_on_commit_callbacks(execute=True):
            membership = CohortMembershipFactory(cohort=cohort)

        with django_capture_on_commit_callbacks(execute=True):
            CohortMembership.objects.filter(pk=membership.pk).delete()

        assert CourseProgress.objects.filter(learner=membership.learner).exists()

    def test_deactivating_a_registration_leaves_the_record(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            registration = LearnerCourseRegistrationFactory()
        record = CourseProgress.objects.get(learner_registration=registration)
        CourseProgress.objects.filter(pk=record.pk).update(progress_percentage=42)

        with django_capture_on_commit_callbacks(execute=True):
            registration.is_active = False
            registration.save()

        record.refresh_from_db()
        assert record.progress_percentage == 42

    def test_deactivating_a_learner_leaves_the_record(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            registration = LearnerCourseRegistrationFactory()
        record = CourseProgress.objects.get(learner_registration=registration)

        with django_capture_on_commit_callbacks(execute=True):
            learner = registration.learner
            learner.is_active = False
            learner.save()

        assert CourseProgress.objects.filter(pk=record.pk).exists()


@pytest.mark.django_db
class TestRawSavesCreateNothing:
    """A fixture load writes exactly its own rows; deriving records from one
    would invent data the fixture author did not ask for."""

    def test_raw_learner_registration_creates_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        registration: LearnerCourseRegistration = LearnerCourseRegistrationFactory()
        serialized = serializers.serialize("json", [registration])
        LearnerCourseRegistration.objects.filter(pk=registration.pk).delete()

        with django_capture_on_commit_callbacks(execute=True):
            for deserialized in serializers.deserialize("json", serialized):
                deserialized.save()

        assert not CourseProgress.objects.exists()

    def test_raw_cohort_registration_creates_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort)
        registration: CohortCourseRegistration = CohortCourseRegistrationFactory(
            cohort=cohort
        )
        serialized = serializers.serialize("json", [registration])
        CohortCourseRegistration.objects.filter(pk=registration.pk).delete()

        with django_capture_on_commit_callbacks(execute=True):
            for deserialized in serializers.deserialize("json", serialized):
                deserialized.save()

        assert not CourseProgress.objects.exists()

    def test_raw_membership_creates_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        cohort = CohortFactory()
        CohortCourseRegistrationFactory(cohort=cohort)
        membership: CohortMembership = CohortMembershipFactory(cohort=cohort)
        serialized = serializers.serialize("json", [membership])
        CohortMembership.objects.filter(pk=membership.pk).delete()

        with django_capture_on_commit_callbacks(execute=True):
            for deserialized in serializers.deserialize("json", serialized):
                deserialized.save()

        assert not CourseProgress.objects.exists()


@pytest.mark.django_db
class TestCourseRegisteredWebhook:
    def test_the_record_exists_before_the_event_fires(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        """An integrator handed a course_progress_id can read the row it names."""
        readable_records: list[int] = []

        with (
            patch(
                "freedom_ls.webhooks.events.fire_webhook_event_for_site",
                side_effect=lambda *args: readable_records.append(
                    CourseProgress.objects.count()
                ),
            ),
            django_capture_on_commit_callbacks(execute=True),
        ):
            LearnerCourseRegistrationFactory()

        assert readable_records == [1]

    def test_the_event_carries_the_organisation_and_the_record(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with (
            patch(
                "freedom_ls.webhooks.events.fire_webhook_event_for_site"
            ) as mock_fire,
            django_capture_on_commit_callbacks(execute=True),
        ):
            registration = LearnerCourseRegistrationFactory()

        record = CourseProgress.objects.get(learner_registration=registration)
        _, payload, _ = mock_fire.call_args.args
        assert payload["organisation_id"] == str(registration.learner.organisation_id)
        assert payload["course_progress_id"] == str(record.id)

    def test_the_record_is_still_created_with_no_ambient_request(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        """A management command has no request for the site-aware manager to read."""
        learner = LearnerFactory()
        course = CourseFactory()
        registration = LearnerCourseRegistration(learner=learner, course=course)
        registration.site = mock_site_context
        # Not monkeypatch.delattr: monkeypatch can tear down after
        # mock_site_context and would then put its Mock request back on the
        # thread for every later test. mock_site_context's own teardown leaves
        # the thread with no request either way.
        drop_ambient_request()

        with django_capture_on_commit_callbacks(execute=True):
            registration.save()

        assert CourseProgress._base_manager.filter(
            learner_registration=registration
        ).exists()


@pytest.mark.django_db
class TestCourseRegisteredNotification:
    def test_a_factory_created_active_registration_notifies_once(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        learner = LearnerFactory()
        course = CourseFactory()

        with django_capture_on_commit_callbacks(execute=True):
            LearnerCourseRegistrationFactory(learner=learner, course=course)

        notifications = Notification._base_manager.filter(
            user=learner.user, category="course.registered"
        )
        assert notifications.count() == 1
        assert notifications.get().data == {"course_title": course.title}

    def test_a_self_registration_notifies_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            LearnerCourseRegistrationFactory(self_registered=True)

        assert not Notification._base_manager.exists()

    def test_a_self_registration_still_fires_the_webhook(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with (
            patch("freedom_ls.webhooks.events.fire_webhook_event_for_site") as fire,
            django_capture_on_commit_callbacks(execute=True),
        ):
            LearnerCourseRegistrationFactory(self_registered=True)

        assert fire.call_args.args[0] == "registration.added"

    def test_reactivating_a_registration_notifies_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            registration = LearnerCourseRegistrationFactory()
        Notification._base_manager.all().delete()

        registration.is_active = False
        registration.save()
        with django_capture_on_commit_callbacks(execute=True):
            registration.is_active = True
            registration.save()

        assert not Notification._base_manager.exists()

    def test_deactivating_a_registration_notifies_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            registration = LearnerCourseRegistrationFactory()
        Notification._base_manager.all().delete()

        with django_capture_on_commit_callbacks(execute=True):
            registration.is_active = False
            registration.save()

        assert not Notification._base_manager.exists()

    def test_an_inactive_create_notifies_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            LearnerCourseRegistrationFactory(is_active=False)

        assert not Notification._base_manager.exists()

    def test_a_raw_save_notifies_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        registration: LearnerCourseRegistration = LearnerCourseRegistrationFactory()
        Notification._base_manager.all().delete()
        serialized = serializers.serialize("json", [registration])
        LearnerCourseRegistration.objects.filter(pk=registration.pk).delete()

        with django_capture_on_commit_callbacks(execute=True):
            for deserialized in serializers.deserialize("json", serialized):
                deserialized.save()

        assert not Notification._base_manager.exists()

    def test_a_cohort_registration_notifies_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort)

        with django_capture_on_commit_callbacks(execute=True):
            CohortCourseRegistrationFactory(cohort=cohort)

        assert not Notification._base_manager.exists()

    def test_a_notification_write_failure_does_not_stop_the_registration(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with (
            patch(
                "freedom_ls.comms.models.Notification.objects.create",
                side_effect=RuntimeError,
            ),
            django_capture_on_commit_callbacks(execute=True),
        ):
            registration = LearnerCourseRegistrationFactory()

        assert LearnerCourseRegistration.objects.filter(pk=registration.pk).exists()

    def test_a_webhook_failure_does_not_stop_the_notification(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        """raise_notification runs before fire_webhook_event, so the notification
        is already written by the time a webhook failure happens."""
        registration = LearnerCourseRegistrationFactory()

        with (
            patch(
                "freedom_ls.webhooks.events.fire_webhook_event_for_site",
                side_effect=RuntimeError,
            ),
            pytest.raises(RuntimeError),
            django_capture_on_commit_callbacks(execute=True),
        ):
            _ensure_and_announce(registration, announce=True, created=True)

        assert Notification._base_manager.filter(
            user=registration.learner.user, category="course.registered"
        ).exists()


@pytest.mark.django_db
class TestReactivationAnnouncesTheRegistration:
    """A reactivation fires `registration.reactivated` for integrators and raises no
    notification: the person who reactivated it, or the learner themselves, is
    already looking at the result."""

    @pytest.fixture
    def deactivated_registration(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> LearnerCourseRegistration:
        """An inactive row loaded fresh from the database, with the creation
        notification already cleared."""
        with django_capture_on_commit_callbacks(execute=True):
            registration = LearnerCourseRegistrationFactory()
        Notification._base_manager.all().delete()
        LearnerCourseRegistration.objects.filter(pk=registration.pk).update(
            is_active=False
        )
        return cast(
            LearnerCourseRegistration,
            LearnerCourseRegistration.objects.get(pk=registration.pk),
        )

    def test_register_for_course_records_the_event_and_no_notification(
        self, deactivated_registration, django_capture_on_commit_callbacks
    ) -> None:
        with (
            patch("freedom_ls.webhooks.events.fire_webhook_event_for_site") as fire,
            django_capture_on_commit_callbacks(execute=True),
        ):
            register_for_course(
                deactivated_registration.learner, deactivated_registration.course
            )

        assert [call.args[0] for call in fire.call_args_list] == [
            "registration.reactivated"
        ]
        assert not Notification._base_manager.exists()

    def test_the_self_registration_view_records_the_event_and_no_notification(
        self,
        mock_site_context,
        logged_in_client,
        course_with_topic,
        django_capture_on_commit_callbacks,
    ) -> None:
        course = course_with_topic(access_type="free")
        client = logged_in_client(UserFactory())
        url = reverse(
            "learner_interface:initiate_course_access",
            kwargs={"course_slug": course.slug},
        )
        with django_capture_on_commit_callbacks(execute=True):
            client.post(url)
        LearnerCourseRegistration.objects.update(is_active=False)
        Notification._base_manager.all().delete()

        with (
            patch("freedom_ls.webhooks.events.fire_webhook_event_for_site") as fire,
            django_capture_on_commit_callbacks(execute=True),
        ):
            client.post(url)

        assert [call.args[0] for call in fire.call_args_list] == [
            "registration.reactivated"
        ]
        assert not Notification._base_manager.exists()

    def test_saving_the_reactivated_instance_again_records_nothing(
        self, deactivated_registration, django_capture_on_commit_callbacks
    ) -> None:
        deactivated_registration.is_active = True
        with django_capture_on_commit_callbacks(execute=True):
            deactivated_registration.save()

        with (
            patch("freedom_ls.webhooks.events.fire_webhook_event_for_site") as fire,
            django_capture_on_commit_callbacks(execute=True),
        ):
            deactivated_registration.save()

        fire.assert_not_called()

    def test_a_no_op_save_of_an_active_registration_records_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        registration = LearnerCourseRegistrationFactory()
        registration = LearnerCourseRegistration.objects.get(pk=registration.pk)

        with (
            patch("freedom_ls.webhooks.events.fire_webhook_event") as fire,
            django_capture_on_commit_callbacks(execute=True),
        ):
            registration.save()

        fire.assert_not_called()

    def test_creating_a_staff_registration_still_notifies(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            registration = LearnerCourseRegistrationFactory()

        assert (
            Notification._base_manager.filter(
                user=registration.learner.user, category="course.registered"
            ).count()
            == 1
        )

    def test_creating_a_self_registration_still_notifies_nothing(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            LearnerCourseRegistrationFactory(self_registered=True)

        assert not Notification._base_manager.exists()


# Webhook events fired when a learner course registration is created or saved.


# transaction=True so that on_commit hooks for webhook event delivery fire under test
@pytest.mark.django_db(transaction=True)
class TestCourseRegisteredWebhookEvent:
    def test_creating_a_registration_fires_registration_added_with_the_full_payload(
        self, mock_site_context: object
    ) -> None:
        """Creating a new LearnerCourseRegistration fires registration.added."""
        with patch(
            "freedom_ls.webhooks.events.fire_webhook_event_for_site"
        ) as mock_fire:
            registration = LearnerCourseRegistrationFactory()

        record = CourseProgress.objects.get(learner_registration=registration)
        mock_fire.assert_called_once_with(
            "registration.added",
            {
                "user_id": registration.learner.user_id,
                "user_email": registration.learner.user.email,
                "course_id": str(registration.course_id),
                "course_title": registration.course.title,
                "registered_at": registration.registered_at.isoformat(),
                "organisation_id": str(registration.learner.organisation_id),
                "course_progress_id": str(record.id),
            },
            registration.site_id,
        )

    def test_saving_an_existing_registration_does_not_fire_the_event_again(
        self, mock_site_context: object
    ) -> None:
        """Saving an existing LearnerCourseRegistration does not fire the event again."""
        registration = LearnerCourseRegistrationFactory()

        with patch(
            "freedom_ls.webhooks.events.fire_webhook_event_for_site"
        ) as mock_fire:
            registration.is_active = False
            registration.save()

        assert not {"registration.added", "registration.reactivated"} & {
            call.args[0] for call in mock_fire.call_args_list
        }

    def test_deactivating_a_loaded_registration_fires_registration_deactivated(
        self, mock_site_context: object
    ) -> None:
        """A registration turned off outside deactivate_registration -- the
        admin, a command, an import -- is announced all the same."""
        created = LearnerCourseRegistrationFactory()
        registration = LearnerCourseRegistration.objects.get(pk=created.pk)
        learner = registration.learner

        with patch("freedom_ls.webhooks.events.fire_webhook_event") as mock_fire:
            registration.is_active = False
            registration.save()

        mock_fire.assert_called_once_with(
            "registration.deactivated",
            {
                "user_id": learner.user.pk,
                "user_email": learner.user.email,
                "organisation_id": str(learner.organisation_id),
                "learner_id": str(learner.pk),
                "course_id": str(registration.course_id),
                "course_title": registration.course.title,
            },
            site=learner.site,
        )


@pytest.mark.django_db(transaction=True)
class TestCohortRegistrationWebhookEvents:
    def test_registering_a_cohort_fires_no_learner_registration_event(
        self, mock_site_context: object
    ) -> None:
        cohort = CohortFactory()
        course = CourseFactory()

        register_cohort_for_course(cohort, course)

        assert (
            not _webhook_events()
            .filter(event_type__startswith="registration.")
            .exists()
        )

    def test_deactivating_a_cohort_registration_fires_no_learner_registration_event(
        self, mock_site_context: object
    ) -> None:
        registration = CohortCourseRegistrationFactory()
        _webhook_events().delete()

        deactivate_cohort_registration(registration)

        assert (
            not _webhook_events()
            .filter(event_type__startswith="registration.")
            .exists()
        )


@pytest.mark.django_db
class TestReRegisteringACohort:
    def test_a_member_who_joined_while_inactive_gets_a_record(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        registration = CohortCourseRegistrationFactory(is_active=False)
        member = CohortMembershipFactory(cohort=registration.cohort)

        with django_capture_on_commit_callbacks(execute=True):
            register_cohort_for_course(registration.cohort, registration.course)

        assert CourseProgress.objects.filter(
            learner=member.learner, cohort_registration=registration
        ).exists()

    def test_an_existing_record_keeps_its_progress(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            registration = CohortCourseRegistrationFactory()
            member = CohortMembershipFactory(cohort=registration.cohort)
        deactivate_cohort_registration(registration)
        record = CourseProgress.objects.get(
            learner=member.learner, cohort_registration=registration
        )
        completed_time = timezone.now()
        CourseProgress.objects.filter(pk=record.pk).update(
            progress_percentage=50, completed_time=completed_time
        )

        with django_capture_on_commit_callbacks(execute=True):
            register_cohort_for_course(registration.cohort, registration.course)

        record.refresh_from_db()
        assert (record.progress_percentage, record.completed_time) == (
            50,
            completed_time,
        )


@pytest.mark.django_db
def test_completing_a_user_less_sitting_recalculates_nothing(
    mock_site_context, monkeypatch
):
    """A sitting with no user has no course attempt, so no progress moves."""
    from freedom_ls.form_engine.factories import FormProgressFactory
    from freedom_ls.learner_progress import signals

    calls = []
    monkeypatch.setattr(
        signals,
        "recalculate_progress_percentage",
        lambda course_progress: calls.append(course_progress),
    )

    FormProgressFactory(user=None).complete()

    assert calls == []


@pytest.mark.django_db
class TestDeactivatingALearner:
    def test_every_course_progress_record_is_kept(
        self, mock_site_context, django_capture_on_commit_callbacks
    ) -> None:
        with django_capture_on_commit_callbacks(execute=True):
            registration = LearnerCourseRegistrationFactory()
        learner = registration.learner
        before = CourseProgress.objects.filter(learner=learner).count()

        deactivate_learner(learner)

        assert (
            before,
            CourseProgress.objects.filter(learner=learner).count(),
        ) == (1, 1)


@pytest.mark.django_db
class TestCarryingCourseProgressOnMove:
    def test_a_record_with_nothing_at_the_destination_is_repointed(
        self, mock_site_context
    ):
        world = make_move_world()
        course = CourseFactory()
        _, record = cohort_record(world, world.source, course, 40)
        destination_registration = cohort_registration(world.destination, course)

        move_between_cohorts(world.learner, world.source, world.destination)

        record.refresh_from_db()
        assert record.cohort_registration_id == destination_registration.pk

    def test_repointing_a_record_advances_its_updated_at(self, mock_site_context):
        world = make_move_world()
        course = CourseFactory()
        _, record = cohort_record(world, world.source, course, 40)
        cohort_registration(world.destination, course)
        past = age_updated_at(record)

        move_between_cohorts(world.learner, world.source, world.destination)

        record.refresh_from_db()
        assert record.updated_at > past

    def test_swapping_two_records_advances_both_updated_at(self, mock_site_context):
        world = make_move_world()
        course = CourseFactory()
        _, ahead = cohort_record(world, world.source, course, 80)
        _, behind = cohort_record(world, world.destination, course, 20)
        ahead_past = age_updated_at(ahead)
        behind_past = age_updated_at(behind)

        move_between_cohorts(world.learner, world.source, world.destination)

        ahead.refresh_from_db()
        behind.refresh_from_db()
        assert (ahead.updated_at > ahead_past, behind.updated_at > behind_past) == (
            True,
            True,
        )

    def test_a_clash_where_the_source_is_further_along_swaps_the_registrations(
        self, mock_site_context
    ):
        world = make_move_world()
        course = CourseFactory()
        source_registration, ahead = cohort_record(world, world.source, course, 80)
        destination_registration, behind = cohort_record(
            world, world.destination, course, 20
        )

        move_between_cohorts(world.learner, world.source, world.destination)

        ahead.refresh_from_db()
        behind.refresh_from_db()
        assert (ahead.cohort_registration_id, behind.cohort_registration_id) == (
            destination_registration.pk,
            source_registration.pk,
        )

    def test_a_clash_where_the_destination_is_further_along_leaves_both(
        self, mock_site_context
    ):
        world = make_move_world()
        course = CourseFactory()
        source_registration, behind = cohort_record(world, world.source, course, 20)
        destination_registration, ahead = cohort_record(
            world, world.destination, course, 80
        )

        move_between_cohorts(world.learner, world.source, world.destination)

        behind.refresh_from_db()
        ahead.refresh_from_db()
        assert (behind.cohort_registration_id, ahead.cohort_registration_id) == (
            source_registration.pk,
            destination_registration.pk,
        )

    def test_a_tied_clash_leaves_both(self, mock_site_context):
        world = make_move_world()
        course = CourseFactory()
        source_registration, source_record = cohort_record(
            world, world.source, course, 50
        )
        destination_registration, destination_record = cohort_record(
            world, world.destination, course, 50
        )

        move_between_cohorts(world.learner, world.source, world.destination)

        source_record.refresh_from_db()
        destination_record.refresh_from_db()
        assert (
            source_record.cohort_registration_id,
            destination_record.cohort_registration_id,
        ) == (source_registration.pk, destination_registration.pk)

    def test_a_course_only_the_source_grants_keeps_its_record_in_place(
        self, mock_site_context
    ):
        world = make_move_world()
        source_registration, record = cohort_record(
            world, world.source, CourseFactory(), 40
        )

        move_between_cohorts(world.learner, world.source, world.destination)

        record.refresh_from_db()
        assert record.cohort_registration_id == source_registration.pk

    def test_a_record_under_an_inactive_source_registration_stays_in_place(
        self, mock_site_context
    ):
        world = make_move_world()
        course = CourseFactory()
        source_registration, record = cohort_record(
            world, world.source, course, 40, registration_active=False
        )
        cohort_registration(world.destination, course)

        move_between_cohorts(world.learner, world.source, world.destination)

        record.refresh_from_db()
        assert record.cohort_registration_id == source_registration.pk

    def test_a_course_only_the_destination_grants_gets_a_fresh_record_on_commit(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        world = make_move_world()
        course = CourseFactory()
        registration = cohort_registration(world.destination, course)

        with django_capture_on_commit_callbacks(execute=True):
            move_between_cohorts(world.learner, world.source, world.destination)

        assert CourseProgress.objects.filter(
            learner=world.learner, cohort_registration=registration
        ).exists()

    def test_a_carried_record_leaves_no_duplicate_after_commit(
        self, mock_site_context, django_capture_on_commit_callbacks
    ):
        world = make_move_world()
        course = CourseFactory()
        cohort_record(world, world.source, course, 40)
        cohort_registration(world.destination, course)

        with django_capture_on_commit_callbacks(execute=True):
            move_between_cohorts(world.learner, world.source, world.destination)

        assert (
            CourseProgress.objects.filter(learner=world.learner, course=course).count()
            == 1
        )

    def test_a_failing_receiver_rolls_back_both_memberships(self, mock_site_context):
        world = make_move_world()

        def fail(**kwargs: object) -> None:
            raise RuntimeError("receiver failed")

        cohort_membership_moved.connect(fail, weak=False)
        try:
            with pytest.raises(RuntimeError):
                move_between_cohorts(world.learner, world.source, world.destination)
        finally:
            cohort_membership_moved.disconnect(fail)

        assert list(
            CohortMembership.objects.filter(learner=world.learner).values_list(
                "cohort_id", flat=True
            )
        ) == [world.source.pk]


def _course_with_two_topics_one_completed() -> tuple[
    Course, CourseProgress, Topic, Topic
]:
    course = cast(Course, CourseFactory())
    record: CourseProgress = CourseProgressFactory(course=course)
    kept, retiring = cast(Topic, TopicFactory()), cast(Topic, TopicFactory())
    for order, topic in enumerate((kept, retiring)):
        ContentCollectionItemFactory(
            collection_object=course, child_object=topic, order=order
        )
    kept_item = ContentCollectionItem.objects.get(child_id=kept.pk)
    TopicProgressFactory(
        course_progress=record,
        collection_item=kept_item,
        topic=kept,
        complete_time=timezone.now(),
    )
    CourseProgress._base_manager.filter(pk=record.pk).update(progress_percentage=50)
    return course, record, kept, retiring


@pytest.mark.django_db
def test_retiring_a_topic_recalculates_the_course_percentage_of_each_record(
    mock_site_context: object,
) -> None:
    course, record, _, retiring = _course_with_two_topics_one_completed()
    retire(retiring)

    course_retirement_changed.send(sender=Course, site=course.site, course=course)

    record.refresh_from_db()
    assert record.progress_percentage == 100


@pytest.mark.django_db
def test_a_course_left_with_nothing_to_complete_keeps_its_stored_percentage_and_completed_time(
    mock_site_context: object,
) -> None:
    course, record, kept, retiring = _course_with_two_topics_one_completed()
    finished_at = timezone.now()
    CourseProgress._base_manager.filter(pk=record.pk).update(
        progress_percentage=100, completed_time=finished_at
    )
    retire(kept)
    retire(retiring)

    course_retirement_changed.send(sender=Course, site=course.site, course=course)

    record.refresh_from_db()
    assert (record.progress_percentage, record.completed_time) == (100, finished_at)


def _individual_run() -> CourseProgress:
    registration = LearnerCourseRegistrationFactory()
    return cast(
        "CourseProgress", CourseProgress.objects.get(learner_registration=registration)
    )


def _cohort_run() -> CourseProgress:
    learner = LearnerFactory()
    cohort = CohortFactory(organisation=learner.organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    registration = CohortCourseRegistrationFactory(cohort=cohort)
    return cast(
        "CourseProgress",
        CourseProgress.objects.get(learner=learner, cohort_registration=registration),
    )


@pytest.mark.parametrize(
    ("make_run", "previous_kind"),
    [(_individual_run, "learner"), (_cohort_run, "cohort")],
)
# transaction=True so that on_commit hooks fire and mint the records
@pytest.mark.django_db(transaction=True)
def test_a_restart_fires_one_webhook_with_every_payload_field(
    mock_site_context: object,
    make_run: Callable[[], CourseProgress],
    previous_kind: str,
) -> None:
    previous_record = make_run()
    learner = previous_record.learner
    previous_id = (
        previous_record.learner_registration_id
        or previous_record.cohort_registration_id
    )
    actor = UserFactory()

    with patch("freedom_ls.webhooks.events.fire_webhook_event") as mock_fire:
        new = restart_course(
            learner, previous_record.course, actor=actor, reason="Fresh start"
        )

    new_record = CourseProgress.objects.get(learner_registration=new)
    mock_fire.assert_called_once_with(
        "registration.restarted",
        {
            "user_id": learner.user_id,
            "user_email": learner.user.email,
            "organisation_id": str(learner.organisation_id),
            "learner_id": str(learner.pk),
            "course_id": str(previous_record.course_id),
            "course_title": previous_record.course.title,
            "previous_registration_id": str(previous_id),
            "previous_registration_kind": previous_kind,
            "previous_course_progress_id": str(previous_record.pk),
            "registration_id": str(new.pk),
            "course_progress_id": str(new_record.pk),
            "registered_at": new.registered_at.isoformat(),
            "reason": "Fresh start",
            "actor_id": str(actor.pk),
        },
        site=learner.site,
    )


# transaction=True so that on_commit hooks fire and mint the records
@pytest.mark.django_db(transaction=True)
def test_a_restart_by_staff_notifies_the_learner_once(
    mock_site_context: object,
) -> None:
    previous_record = _individual_run()

    restart_course(
        previous_record.learner,
        previous_record.course,
        actor=UserFactory(),
        reason="Again",
    )

    notifications = Notification.objects.filter(category="course.restarted")
    assert [(n.user, n.data) for n in notifications] == [
        (previous_record.learner.user, {"course_title": previous_record.course.title})
    ]


# transaction=True so that on_commit hooks fire and mint the records
@pytest.mark.django_db(transaction=True)
def test_a_restart_by_the_learner_raises_no_notification_and_still_fires_the_webhook(
    mock_site_context: object,
) -> None:
    previous_record = _individual_run()
    learner = previous_record.learner

    with patch("freedom_ls.webhooks.events.fire_webhook_event") as mock_fire:
        restart_course(
            learner, previous_record.course, actor=learner.user, reason="Again"
        )

    assert not Notification.objects.filter(category="course.restarted").exists()
    mock_fire.assert_called_once()


# transaction=True so that on_commit hooks fire and mint the records
@pytest.mark.django_db(transaction=True)
def test_reactivating_a_restart_registration_fires_registration_reactivated(
    mock_site_context: object,
) -> None:
    previous_record = _individual_run()
    new = restart_course(
        previous_record.learner,
        previous_record.course,
        actor=UserFactory(),
        reason="Again",
    )
    new.is_active = False
    new.save(update_fields=["is_active"])
    new = LearnerCourseRegistration.objects.get(pk=new.pk)
    new.is_active = True

    with patch("freedom_ls.webhooks.events.fire_webhook_event_for_site") as mock_fire:
        new.save(update_fields=["is_active"])

    assert [c.args[0] for c in mock_fire.call_args_list] == ["registration.reactivated"]


# transaction=True so that on_commit hooks fire and mint the records
@pytest.mark.django_db(transaction=True)
def test_completing_the_new_run_fires_course_completed_with_the_new_records_id(
    mock_site_context: object, client: object
) -> None:
    previous_record = _individual_run()
    learner = previous_record.learner
    CourseProgress.objects.filter(pk=previous_record.pk).update(
        completed_time=timezone.now()
    )
    new = restart_course(
        learner, previous_record.course, actor=UserFactory(), reason="Again"
    )
    new_record = CourseProgress.objects.get(learner_registration=new)
    client.force_login(learner.user)

    with patch("freedom_ls.webhooks.events.fire_webhook_event") as mock_fire:
        client.get(
            reverse(
                "learner_interface:course_finish",
                kwargs={"course_slug": previous_record.course.slug},
            )
        )

    event_type, payload = mock_fire.call_args.args
    assert (event_type, payload["course_progress_id"]) == (
        "course.completed",
        str(new_record.pk),
    )


@pytest.mark.django_db
def test_a_content_change_recalculates_the_current_run_and_leaves_the_earlier_run(
    mock_site_context: object,
) -> None:
    course, earlier, kept, retiring = _course_with_two_topics_one_completed()
    restart_course(earlier.learner, course, actor=UserFactory(), reason="Fresh start")
    current = course_progress_for(earlier.learner.user, course)
    assert current is not None
    TopicProgressFactory(
        course_progress=current,
        collection_item=ContentCollectionItem.objects.get(child_id=kept.pk),
        topic=kept,
        complete_time=timezone.now(),
    )
    before = CourseProgress._base_manager.filter(pk=earlier.pk).values().get()
    retire(retiring)

    course_retirement_changed.send(sender=Course, site=course.site, course=course)

    current.refresh_from_db()
    assert current.progress_percentage == 100
    assert CourseProgress._base_manager.filter(pk=earlier.pk).values().get() == before


@pytest.fixture
def failed_quiz_before_a_topic(
    course_with_scored_quiz: Callable[..., ScoredQuiz], sit_quiz: SitQuiz
) -> tuple[CourseProgress, FormProgress, FormQuestion, ContentCollectionItem]:
    """A course of a quiz then a topic, with the learner's failed sitting of the quiz."""
    course, form, question, _right, wrong = course_with_scored_quiz(pass_percentage=60)
    topic_item = cast(
        "ContentCollectionItem",
        ContentCollectionItemFactory(
            collection_object=course, child_object=TopicFactory(), order=1
        ),
    )
    record = course_progress_record(course, UserFactory())
    sitting = sit_quiz(record, form, question, wrong)
    return record, sitting, question, topic_item


def _moderate_the_question(
    sitting: FormProgress, question: FormQuestion, *, awarded: bool
) -> None:
    current = sitting.current_mark_moderations().get(question.id)
    moderate_mark(
        sitting=sitting,
        question=question,
        awarded=awarded,
        moderator=UserFactory(),
        reason="The marker overlooked a correct answer.",
        expected_current_id=current.pk if current else None,
    )


def _finished_item_ids(record: CourseProgress) -> set[UUID]:
    return completed_form_item_ids(
        CourseFormAttempt.objects.filter(course_progress=record).select_related(
            "form_progress__form"
        )
    )


@pytest.mark.django_db
class TestCourseProgressFollowsAMarkModeration:
    def test_a_fail_moderated_to_a_pass_completes_the_item_and_raises_the_percentage(
        self,
        failed_quiz_before_a_topic: tuple[
            CourseProgress, FormProgress, FormQuestion, ContentCollectionItem
        ],
        django_capture_on_commit_callbacks: Callable,
    ) -> None:
        record, sitting, question, _topic_item = failed_quiz_before_a_topic
        quiz_item_id = CourseFormAttempt.objects.get(
            form_progress=sitting
        ).collection_item_id
        record.refresh_from_db()
        assert quiz_item_id not in _finished_item_ids(record)
        assert record.progress_percentage == 0

        with django_capture_on_commit_callbacks(execute=True):
            _moderate_the_question(sitting, question, awarded=True)

        record.refresh_from_db()
        assert quiz_item_id in _finished_item_ids(record)
        assert record.progress_percentage == 50

    def test_a_pass_moderated_to_a_fail_reverses_both_and_keeps_the_completed_time(
        self,
        failed_quiz_before_a_topic: tuple[
            CourseProgress, FormProgress, FormQuestion, ContentCollectionItem
        ],
        django_capture_on_commit_callbacks: Callable,
    ) -> None:
        record, sitting, question, _topic_item = failed_quiz_before_a_topic
        with django_capture_on_commit_callbacks(execute=True):
            _moderate_the_question(sitting, question, awarded=True)
        completed_time = timezone.now()
        CourseProgress.objects.filter(pk=record.pk).update(
            completed_time=completed_time
        )

        with django_capture_on_commit_callbacks(execute=True):
            _moderate_the_question(sitting, question, awarded=False)

        record.refresh_from_db()
        assert _finished_item_ids(record) == set()
        assert record.progress_percentage == 0
        assert record.completed_time == completed_time

    def test_a_mark_moderation_on_an_earlier_runs_sitting_recalculates_that_run_only(
        self,
        failed_quiz_before_a_topic: tuple[
            CourseProgress, FormProgress, FormQuestion, ContentCollectionItem
        ],
        django_capture_on_commit_callbacks: Callable,
    ) -> None:
        earlier_record, sitting, question, _topic_item = failed_quiz_before_a_topic
        registration = restart_course(
            earlier_record.learner,
            earlier_record.course,
            actor=UserFactory(),
            reason="Fresh start",
        )
        current_record = CourseProgress.objects.get(learner_registration=registration)
        CourseProgress.objects.filter(pk=current_record.pk).update(
            progress_percentage=30
        )

        with django_capture_on_commit_callbacks(execute=True):
            _moderate_the_question(sitting, question, awarded=True)

        earlier_record.refresh_from_db()
        current_record.refresh_from_db()
        assert earlier_record.progress_percentage == 50
        assert current_record.progress_percentage == 30
