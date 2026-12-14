"""Contracts of the attempt resolver in attempts.py.

Every case here is asked of a `(course_progress, collection_item)` pair, because
that is the whole point of the module: a learner holding two records for one
course must not resume one record's attempt under the other.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import cast
from unittest.mock import patch

import pytest
import time_machine
from pytest_django.fixtures import DjangoAssertNumQueries

from django.contrib.sites.models import Site
from django.db import DatabaseError
from django.db.models import Model
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.form_engine.conditions import current_path
from freedom_ls.form_engine.enums import Disturbance
from freedom_ls.form_engine.factories import (
    FormDeclarationFactory,
    FormFactory,
    QuestionAnswerFactory,
)
from freedom_ls.form_engine.models import (
    CompletionReason,
    Form,
    FormDeclaration,
    FormProgress,
    FormQuestion,
    FormStrategy,
    QuestionAnswer,
    QuestionOption,
)
from freedom_ls.form_engine.served_paper import ensure_served_paper, served_child_ids
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
)
from freedom_ls.learner_progress.attempts import (
    START_REUSE_WINDOW,
    AttemptDecision,
    AttemptRefusal,
    AttemptRefused,
    ExtraAttempts,
    attempt_decision,
    attempt_standing,
    close_left_signed_sitting,
    completed_attempts,
    decide_attempt,
    extra_attempts_from,
    finalise_stale_incomplete,
    get_open_course_form_attempt,
    get_or_create_incomplete,
    latest_completed_attempts,
    load_attempt_standings,
    load_extra_attempts,
    sittings_at_placement,
    start_attempt,
    unused_extra_attempts,
)
from freedom_ls.learner_progress.disturbance import DisturbanceRule
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
    ExtraAttemptEntryFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.mark_moderation import moderate_mark
from freedom_ls.learner_progress.models import (
    CourseFormAttempt,
    CourseProgress,
    ExtraAttemptEntry,
    TopicProgress,
)
from freedom_ls.learner_progress.queries import EarlierRunError
from freedom_ls.learner_progress.tests.helpers import (
    concurrent_starts,
    course_progress_record,
    earlier_run_record,
)
from freedom_ls.learner_progress.tests.quiz_fixtures import ScoredQuiz, SitQuiz
from freedom_ls.tests.retire import retire


@pytest.fixture
def form_placement(mock_site_context):
    """A record, and the collection item placing one form in its course."""
    course = CourseFactory()
    record: CourseProgress = CourseProgressFactory(course=course)
    collection_item: ContentCollectionItem = ContentCollectionItemFactory(
        collection_object=course, child_object=FormFactory(), order=0
    )
    return record, collection_item


@pytest.mark.django_db
class TestGetOpenCourseFormAttempt:
    def test_the_open_row_is_returned(self, form_placement) -> None:
        record, collection_item = form_placement
        open_attempt = CourseFormAttemptFactory(
            course_progress=record,
            collection_item=collection_item,
            form=collection_item.child,
        )

        assert get_open_course_form_attempt(record, collection_item) == open_attempt

    def test_none_is_returned_when_every_attempt_is_complete(
        self, form_placement
    ) -> None:
        record, collection_item = form_placement
        CourseFormAttemptFactory(
            course_progress=record,
            collection_item=collection_item,
            form=collection_item.child,
            form_progress__completed_time=timezone.now(),
        )

        assert get_open_course_form_attempt(record, collection_item) is None


@pytest.mark.django_db
class TestGetOrCreateIncomplete:
    def test_a_learner_with_no_attempt_gets_a_fresh_one(self, form_placement) -> None:
        record, collection_item = form_placement

        attempt = get_or_create_incomplete(record, collection_item)

        assert attempt.user == record.learner.user
        assert attempt.form == collection_item.child
        assert attempt.completed_time is None

    def test_the_course_side_is_written_too(self, form_placement) -> None:
        """An attempt with no CourseFormAttempt counts toward no percentage."""
        record, collection_item = form_placement

        attempt = get_or_create_incomplete(record, collection_item)

        course_attempt = CourseFormAttempt.objects.get(form_progress=attempt)
        assert course_attempt.course_progress_id == record.pk
        assert course_attempt.collection_item_id == collection_item.pk

    def test_an_attempt_already_under_way_is_resumed(self, form_placement) -> None:
        record, collection_item = form_placement
        existing = CourseFormAttemptFactory(
            course_progress=record,
            collection_item=collection_item,
            form=collection_item.child,
        )

        attempt = get_or_create_incomplete(record, collection_item)

        assert attempt.pk == existing.form_progress_id
        assert FormProgress.objects.count() == 1

    def test_a_finished_attempt_is_left_alone(self, form_placement) -> None:
        """Re-sitting the form starts a new attempt rather than reopening the old."""
        record, collection_item = form_placement
        completed = CourseFormAttemptFactory(
            course_progress=record,
            collection_item=collection_item,
            form=collection_item.child,
            form_progress__completed_time=timezone.now(),
        )

        attempt = get_or_create_incomplete(record, collection_item)

        assert attempt.pk != completed.form_progress_id
        assert attempt.completed_time is None
        assert FormProgress.objects.count() == 2

    def test_the_most_recently_started_open_attempt_wins(self, form_placement) -> None:
        record, collection_item = form_placement
        older = CourseFormAttemptFactory(
            course_progress=record,
            collection_item=collection_item,
            form=collection_item.child,
        )
        FormProgress.objects.filter(pk=older.form_progress_id).update(
            start_time=timezone.now() - timedelta(seconds=10)
        )
        newer = CourseFormAttemptFactory(
            course_progress=record,
            collection_item=collection_item,
            form=collection_item.child,
        )

        attempt = get_or_create_incomplete(record, collection_item)

        assert attempt.pk == newer.form_progress_id

    def test_another_records_open_attempt_is_not_resumed(self, form_placement) -> None:
        """The isolation a (user, form) lookup cannot give: one learner, one course,
        two registrations, and an attempt that belongs to only one of them."""
        record, collection_item = form_placement
        cohort = CohortFactory(organisation=record.learner.organisation)
        CohortMembershipFactory(learner=record.learner, cohort=cohort)
        other_record: CourseProgress = CourseProgressFactory(
            learner=record.learner,
            course=record.course,
            learner_registration=None,
            cohort_registration=CohortCourseRegistrationFactory(
                cohort=cohort, course=record.course
            ),
        )
        theirs = CourseFormAttemptFactory(
            course_progress=other_record,
            collection_item=collection_item,
            form=collection_item.child,
        )

        attempt = get_or_create_incomplete(record, collection_item)

        assert attempt.pk != theirs.form_progress_id
        assert (
            CourseFormAttempt.objects.get(form_progress=attempt).course_progress_id
            == record.pk
        )

    def test_a_failed_course_side_write_leaves_no_orphan(self, form_placement) -> None:
        """Half a pair is worse than none: the FormProgress would be unfindable,
        and every answer written against it would count toward nothing."""
        record, collection_item = form_placement

        with (
            patch.object(
                CourseFormAttempt.objects,
                "create",
                side_effect=DatabaseError("the course side failed"),
            ),
            pytest.raises(DatabaseError),
        ):
            get_or_create_incomplete(record, collection_item)

        assert not FormProgress.objects.exists()


@pytest.mark.django_db
class TestFinaliseStaleIncomplete:
    def test_an_abandoned_submit_on_exit_attempt_is_completed(
        self, mock_site_context
    ) -> None:
        course = CourseFactory()
        record: CourseProgress = CourseProgressFactory(course=course)
        collection_item: ContentCollectionItem = ContentCollectionItemFactory(
            collection_object=course,
            child_object=FormFactory(submit_on_exit=True),
            order=0,
        )
        open_attempt = get_or_create_incomplete(record, collection_item)

        result = finalise_stale_incomplete(record, collection_item, disturbance=None)

        assert result is not None
        assert result.pk == open_attempt.pk
        open_attempt.refresh_from_db()
        assert open_attempt.completed_time is not None

    def test_a_never_opened_submit_on_exit_quiz_sitting_is_completed_with_a_served_paper(
        self, mock_site_context
    ) -> None:
        course = CourseFactory()
        record: CourseProgress = CourseProgressFactory(course=course)
        collection_item: ContentCollectionItem = ContentCollectionItemFactory(
            collection_object=course,
            child_object=FormFactory(submit_on_exit=True, strategy=FormStrategy.QUIZ),
            order=0,
        )
        open_attempt = get_or_create_incomplete(record, collection_item)

        finalise_stale_incomplete(record, collection_item, disturbance=None)

        open_attempt.refresh_from_db()
        assert open_attempt.completed_time is not None
        assert open_attempt.served_paper is not None

    def test_an_attempt_untouched_since_the_given_instant_stays_open(
        self, mock_site_context
    ) -> None:
        course = CourseFactory()
        record: CourseProgress = CourseProgressFactory(course=course)
        collection_item: ContentCollectionItem = ContentCollectionItemFactory(
            collection_object=course,
            child_object=FormFactory(submit_on_exit=True),
            order=0,
        )
        open_attempt = get_or_create_incomplete(record, collection_item)

        result = finalise_stale_incomplete(
            record,
            collection_item,
            kept_if_untouched_since=open_attempt.last_updated_time,
            disturbance=None,
        )

        assert result is None
        open_attempt.refresh_from_db()
        assert open_attempt.completed_time is None

    def test_a_save_on_exit_attempt_stays_open(self, form_placement) -> None:
        """Left open to be resumed later -- the default form_placement is save-on-exit."""
        record, collection_item = form_placement
        open_attempt = get_or_create_incomplete(record, collection_item)

        result = finalise_stale_incomplete(record, collection_item, disturbance=None)

        assert result is None
        open_attempt.refresh_from_db()
        assert open_attempt.completed_time is None

    def test_there_is_nothing_to_finalise_without_an_open_attempt(
        self, mock_site_context
    ) -> None:
        course = CourseFactory()
        record: CourseProgress = CourseProgressFactory(course=course)
        collection_item: ContentCollectionItem = ContentCollectionItemFactory(
            collection_object=course,
            child_object=FormFactory(submit_on_exit=True),
            order=0,
        )

        assert (
            finalise_stale_incomplete(record, collection_item, disturbance=None) is None
        )


@pytest.fixture
def submit_on_exit_placement(
    mock_site_context: object,
) -> tuple[CourseProgress, ContentCollectionItem]:
    course = CourseFactory()
    record: CourseProgress = CourseProgressFactory(course=course)
    collection_item: ContentCollectionItem = ContentCollectionItemFactory(
        collection_object=course,
        child_object=FormFactory(submit_on_exit=True),
        order=0,
    )
    return record, collection_item


@pytest.mark.django_db
class TestStartAttempt:
    def test_a_second_start_inside_the_window_reuses_the_open_sitting(
        self, submit_on_exit_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        """Two starts together (a double click, two tabs) used to score the first
        sitting as abandoned and open a second."""
        record, collection_item = submit_on_exit_placement
        first = start_attempt(record, collection_item, disturbance=None)

        second = start_attempt(record, collection_item, disturbance=None)

        assert second.pk == first.pk
        first.refresh_from_db()
        assert first.completed_time is None
        assert FormProgress.objects.count() == 1

    def test_a_start_inside_the_window_finalises_a_sitting_already_answered(
        self, submit_on_exit_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        """A learner who answered, left and pressed Start again is not a double click."""
        record, collection_item = submit_on_exit_placement
        first = start_attempt(record, collection_item, disturbance=None)
        QuestionAnswerFactory(form_progress=first)

        second = start_attempt(record, collection_item, disturbance=None)

        first.refresh_from_db()
        assert first.completed_time is not None
        assert second.pk != first.pk

    def test_a_start_after_the_window_finalises_the_old_sitting(
        self, submit_on_exit_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        record, collection_item = submit_on_exit_placement
        first = start_attempt(record, collection_item, disturbance=None)
        FormProgress.objects.filter(pk=first.pk).update(
            start_time=timezone.now() - START_REUSE_WINDOW - timedelta(seconds=1)
        )

        second = start_attempt(record, collection_item, disturbance=None)

        first.refresh_from_db()
        assert first.completed_time is not None
        assert second.pk != first.pk
        assert second.completed_time is None


def _unsaved_declaration(typed_name: str = "Thandi Nkosi") -> FormDeclaration:
    return FormDeclaration(
        declaration_text="I did this myself.",
        typed_name=typed_name,
        ip_address="203.0.113.7",
    )


@pytest.mark.django_db
class TestStartAttemptDeclaration:
    def test_a_declaration_on_a_new_record_creates_one_sitting_and_one_declaration(
        self, form_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        record, collection_item = form_placement

        sitting = start_attempt(
            record,
            collection_item,
            disturbance=None,
            declaration=_unsaved_declaration(),
        )

        assert FormProgress.objects.count() == 1
        declaration = FormDeclaration.objects.get()
        assert declaration.form_progress == sitting
        assert declaration.typed_name == "Thandi Nkosi"

    def test_the_declaration_shares_its_sittings_site(
        self, form_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        record, collection_item = form_placement

        sitting = start_attempt(
            record,
            collection_item,
            disturbance=None,
            declaration=_unsaved_declaration(),
        )

        assert FormDeclaration.objects.get().site_id == sitting.site_id

    def test_a_second_start_inside_the_window_adds_no_second_declaration(
        self, form_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        record, collection_item = form_placement
        first = start_attempt(
            record,
            collection_item,
            disturbance=None,
            declaration=_unsaved_declaration("First"),
        )

        second = start_attempt(
            record,
            collection_item,
            disturbance=None,
            declaration=_unsaved_declaration("Second"),
        )

        assert second.pk == first.pk
        assert FormDeclaration.objects.get().typed_name == "First"

    def test_a_signed_open_sitting_gets_no_second_declaration(
        self, form_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        record, collection_item = form_placement
        sitting = get_or_create_incomplete(record, collection_item)
        FormDeclarationFactory(form_progress=sitting, typed_name="Signed")
        FormProgress.objects.filter(pk=sitting.pk).update(
            start_time=timezone.now() - START_REUSE_WINDOW - timedelta(seconds=1)
        )

        start_attempt(
            record,
            collection_item,
            disturbance=None,
            declaration=_unsaved_declaration("New"),
        )

        assert FormDeclaration.objects.get().typed_name == "Signed"

    def test_a_declaration_signs_an_unanswered_open_sitting_instead_of_finalising_it(
        self, submit_on_exit_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        record, collection_item = submit_on_exit_placement
        sitting = get_or_create_incomplete(record, collection_item)
        FormProgress.objects.filter(pk=sitting.pk).update(
            start_time=timezone.now() - START_REUSE_WINDOW - timedelta(seconds=1)
        )

        signed = start_attempt(
            record,
            collection_item,
            disturbance=None,
            declaration=_unsaved_declaration(),
        )

        assert signed.pk == sitting.pk
        assert signed.completed_time is None
        assert FormDeclaration.objects.get().form_progress == signed

    def test_a_declaration_finalises_an_unsigned_answered_sitting_and_starts_a_signed_one(
        self, submit_on_exit_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        record, collection_item = submit_on_exit_placement
        old = get_or_create_incomplete(record, collection_item)
        QuestionAnswerFactory(form_progress=old)
        FormProgress.objects.filter(pk=old.pk).update(
            start_time=timezone.now() - START_REUSE_WINDOW - timedelta(seconds=1)
        )

        new = start_attempt(
            record,
            collection_item,
            disturbance=None,
            declaration=_unsaved_declaration(),
        )

        old.refresh_from_db()
        assert old.completed_time is not None
        assert new.pk != old.pk
        assert FormDeclaration.objects.get().form_progress == new

    def test_a_start_without_a_declaration_writes_none(
        self, form_placement: tuple[CourseProgress, ContentCollectionItem]
    ) -> None:
        record, collection_item = form_placement

        start_attempt(record, collection_item, disturbance=None)

        assert FormDeclaration.objects.exists() is False


@pytest.mark.django_db
class TestSittingsAtPlacement:
    def test_no_sitting_sets_neither_flag(self, form_placement) -> None:
        record, collection_item = form_placement

        sittings = sittings_at_placement(record, collection_item)

        assert (sittings.has_open, sittings.has_completed) == (False, False)

    def test_an_open_sitting_alone(self, form_placement) -> None:
        record, collection_item = form_placement
        CourseFormAttemptFactory(
            course_progress=record,
            collection_item=collection_item,
            form=collection_item.child,
        )

        sittings = sittings_at_placement(record, collection_item)

        assert (sittings.has_open, sittings.has_completed) == (True, False)

    def test_a_finished_sitting_alone(self, form_placement) -> None:
        record, collection_item = form_placement
        CourseFormAttemptFactory(
            course_progress=record,
            collection_item=collection_item,
            form=collection_item.child,
            form_progress__completed_time=timezone.now(),
        )

        sittings = sittings_at_placement(record, collection_item)

        assert (sittings.has_open, sittings.has_completed) == (False, True)

    def test_both_in_one_query(self, form_placement, django_assert_num_queries) -> None:
        record, collection_item = form_placement
        for completed_time in (None, timezone.now()):
            CourseFormAttemptFactory(
                course_progress=record,
                collection_item=collection_item,
                form=collection_item.child,
                form_progress__completed_time=completed_time,
            )

        with django_assert_num_queries(1):
            sittings = sittings_at_placement(record, collection_item)

        assert (sittings.has_open, sittings.has_completed) == (True, True)

    def test_another_records_sittings_do_not_count(self, form_placement) -> None:
        record, collection_item = form_placement
        other_record = CourseProgressFactory(course=record.course)
        CourseFormAttemptFactory(
            course_progress=other_record,
            collection_item=collection_item,
            form=collection_item.child,
            form_progress__completed_time=timezone.now(),
        )

        sittings = sittings_at_placement(record, collection_item)

        assert (sittings.has_open, sittings.has_completed) == (False, False)


@pytest.fixture
def scored_placement(
    course_with_scored_quiz: Callable[..., ScoredQuiz],
) -> tuple[CourseProgress, ContentCollectionItem, Form, FormQuestion, QuestionOption]:
    """A scored quiz in a course, with a learner's course progress record."""
    course, form, question, right, _wrong = course_with_scored_quiz()
    record: CourseProgress = CourseProgressFactory(course=course)
    collection_item = ContentCollectionItem.objects.get(
        collection_id=course.id, child_id=form.id
    )
    return record, collection_item, form, question, right


def _started_with_a_paper(
    record: CourseProgress, collection_item: ContentCollectionItem
) -> FormProgress:
    attempt = get_or_create_incomplete(record, collection_item)
    ensure_served_paper(attempt)
    return attempt


@pytest.mark.django_db
def test_a_sitting_started_before_a_question_retires_still_serves_and_scores_it(
    scored_placement: tuple[
        CourseProgress, ContentCollectionItem, Form, FormQuestion, QuestionOption
    ],
) -> None:
    record, collection_item, _form, question, right = scored_placement
    attempt = _started_with_a_paper(record, collection_item)
    retire(question)

    path = current_path(attempt)
    QuestionAnswerFactory(
        form_progress=attempt, question=question
    ).selected_options.add(right)
    attempt.complete()

    attempt.refresh_from_db()
    assert path.has_question(question.id)
    assert attempt.scores == {"score": 1, "max_score": 1}


@pytest.mark.django_db
def test_a_sitting_started_after_a_question_retires_is_not_served_it(
    scored_placement: tuple[
        CourseProgress, ContentCollectionItem, Form, FormQuestion, QuestionOption
    ],
) -> None:
    record, collection_item, _form, question, _right = scored_placement
    retire(question)

    attempt = _started_with_a_paper(record, collection_item)

    assert question.id not in served_child_ids(attempt.served_paper)


def _progress_snapshot() -> dict[str, list[dict[str, object]]]:
    snapshot: dict[str, list[dict[str, object]]] = {
        model.__name__: list(model._base_manager.order_by("pk").values())
        for model in (FormProgress, QuestionAnswer, CourseFormAttempt, TopicProgress)
    }
    snapshot["selected_options"] = [
        {
            "answer": answer.pk,
            "options": sorted(o.pk for o in answer.selected_options.all()),
        }
        for answer in QuestionAnswer.objects.order_by("pk")
    ]
    return snapshot


def _retire_all(*rows: Model) -> None:
    for row in rows:
        retire(row)


@pytest.mark.django_db
def test_retiring_a_topic_form_question_and_option_leaves_progress_rows_unchanged(
    scored_placement: tuple[
        CourseProgress, ContentCollectionItem, Form, FormQuestion, QuestionOption
    ],
    sit_quiz: SitQuiz,
) -> None:
    record, _collection_item, form, question, right = scored_placement
    sit_quiz(record, form, question, right)
    topic = TopicFactory()
    record.course.items.create(child=topic, order=5)
    TopicProgressFactory(course_progress=record, topic=topic)
    before = _progress_snapshot()

    _retire_all(topic, form, question, right)

    assert _progress_snapshot() == before


@pytest.fixture
def timed_save_on_exit_placement(
    mock_site_context: object,
) -> tuple[CourseProgress, ContentCollectionItem]:
    """A placement whose quiz saves on exit and has a 30 minute time limit."""
    course = CourseFactory()
    record: CourseProgress = CourseProgressFactory(course=course)
    collection_item: ContentCollectionItem = ContentCollectionItemFactory(
        collection_object=course,
        child_object=FormFactory(
            strategy=FormStrategy.QUIZ, submit_on_exit=False, time_limit_minutes=30
        ),
        order=0,
    )
    return record, collection_item


def _started_minutes_ago(sitting: FormProgress, minutes: int) -> None:
    FormProgress.objects.filter(pk=sitting.pk).update(
        start_time=timezone.now() - timedelta(minutes=minutes)
    )


@pytest.mark.django_db
class TestTimedSittings:
    def test_a_start_on_an_expired_sitting_completes_it_as_time_expired(
        self,
        timed_save_on_exit_placement: tuple[CourseProgress, ContentCollectionItem],
    ) -> None:
        record, collection_item = timed_save_on_exit_placement
        first = get_or_create_incomplete(record, collection_item)
        _started_minutes_ago(first, 31)

        second = start_attempt(record, collection_item, disturbance=None)

        first.refresh_from_db()
        assert first.completion_reason == CompletionReason.TIME_EXPIRED
        assert second.pk != first.pk
        assert second.completed_time is None

    def test_an_expired_sitting_is_not_reused_inside_the_reuse_window(
        self,
        timed_save_on_exit_placement: tuple[CourseProgress, ContentCollectionItem],
    ) -> None:
        """A one minute limit that lapsed seconds ago is also a fresh start."""
        record, collection_item = timed_save_on_exit_placement
        Form.objects.filter(pk=cast("Form", collection_item.child).pk).update(
            time_limit_minutes=1
        )
        first = get_or_create_incomplete(record, collection_item)
        FormProgress.objects.filter(pk=first.pk).update(
            start_time=timezone.now() - timedelta(seconds=61)
        )

        second = start_attempt(record, collection_item, disturbance=None)

        first.refresh_from_db()
        assert first.completion_reason == CompletionReason.TIME_EXPIRED
        assert second.pk != first.pk

    def test_a_course_pause_does_not_keep_an_expired_sitting_open(
        self,
        timed_save_on_exit_placement: tuple[CourseProgress, ContentCollectionItem],
    ) -> None:
        record, collection_item = timed_save_on_exit_placement
        first = get_or_create_incomplete(record, collection_item)
        _started_minutes_ago(first, 31)

        second = start_attempt(
            record,
            collection_item,
            kept_if_untouched_since=timezone.now() + timedelta(hours=1),
            disturbance=None,
        )

        first.refresh_from_db()
        assert first.completion_reason == CompletionReason.TIME_EXPIRED
        assert second.pk != first.pk

    def test_an_unexpired_save_on_exit_sitting_is_still_resumed(
        self,
        timed_save_on_exit_placement: tuple[CourseProgress, ContentCollectionItem],
    ) -> None:
        record, collection_item = timed_save_on_exit_placement
        first = get_or_create_incomplete(record, collection_item)
        _started_minutes_ago(first, 5)

        second = start_attempt(record, collection_item, disturbance=None)

        assert second.pk == first.pk
        assert second.completed_time is None

    def test_close_left_signed_sitting_completes_an_expired_sitting(
        self,
        timed_save_on_exit_placement: tuple[CourseProgress, ContentCollectionItem],
    ) -> None:
        record, collection_item = timed_save_on_exit_placement
        first = get_or_create_incomplete(record, collection_item)
        FormDeclarationFactory(form_progress=first)
        _started_minutes_ago(first, 31)

        left_open = close_left_signed_sitting(record, collection_item, disturbance=None)

        first.refresh_from_db()
        assert left_open is None
        assert first.completion_reason == CompletionReason.TIME_EXPIRED


# The attempt limit: how many completed sittings a placement allows.

DECIDED_AT = datetime(2030, 1, 1, 12, 0, 0, tzinfo=UTC)

CappedPlacement = tuple[
    CourseProgress, ContentCollectionItem, Form, FormQuestion, QuestionOption
]


@pytest.fixture
def capped_placement(
    course_with_scored_quiz: Callable[..., ScoredQuiz],
) -> CappedPlacement:
    """A scored quiz that allows two sittings, with a learner's record."""
    course, form, question, right, _wrong = course_with_scored_quiz()
    Form.objects.filter(pk=form.pk).update(max_attempts=2)
    form.refresh_from_db()
    record: CourseProgress = CourseProgressFactory(course=course)
    return _placement(record, course, form, question, right)


@pytest.fixture
def committed_capped_placement(
    course_with_scored_quiz: Callable[..., ScoredQuiz],
) -> CappedPlacement:
    """The same placement for a test that commits. The record is the one the
    registration signal mints on commit, so a second record is never inserted
    for the same registration."""
    course, form, question, right, _wrong = course_with_scored_quiz()
    Form.objects.filter(pk=form.pk).update(max_attempts=2)
    form.refresh_from_db()
    record = course_progress_record(course, UserFactory())
    return _placement(record, course, form, question, right)


def _placement(
    record: CourseProgress,
    course: Course,
    form: Form,
    question: FormQuestion,
    right: QuestionOption,
) -> CappedPlacement:
    collection_item = ContentCollectionItem.objects.get(
        collection_id=course.id, child_id=form.id
    )
    return record, collection_item, form, question, right


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("sittings", "left", "refusal"),
    [
        (0, 2, None),
        (1, 1, None),
        (2, 0, AttemptRefusal.NO_ATTEMPTS_LEFT),
    ],
)
def test_attempt_decision_counts_completed_sittings_against_the_cap(
    capped_placement: CappedPlacement,
    sit_quiz: SitQuiz,
    sittings: int,
    left: int,
    refusal: AttemptRefusal | None,
) -> None:
    record, collection_item, form, question, _right = capped_placement
    wrong = question.options.get(correct=False)
    for _ in range(sittings):
        sit_quiz(record, form, question, wrong)

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert (decision.used, decision.left, decision.refusal) == (
        sittings,
        left,
        refusal,
    )


def _decision_table_sittings(
    record: CourseProgress,
    form: Form,
    question: FormQuestion,
    right: QuestionOption,
    outcomes: list[tuple[bool, int]],
    sit_quiz: SitQuiz,
) -> list[FormProgress]:
    """Sittings finished `minutes` before DECIDED_AT, answered right or wrong,
    reloaded newest first with their form, as the rule reads them."""
    wrong = question.options.get(correct=False)
    sittings = []
    for passed, minutes in outcomes:
        sitting = sit_quiz(record, form, question, right if passed else wrong)
        FormProgress.objects.filter(pk=sitting.pk).update(
            completed_time=DECIDED_AT - timedelta(minutes=minutes)
        )
        sittings.append(sitting.pk)
    return list(
        FormProgress.objects.filter(pk__in=sittings)
        .select_related("form")
        .order_by("-completed_time")
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("max_attempts", "waits", "outcomes", "expected"),
    [
        pytest.param(0, [], [(False, 5)], (1, None, None, None), id="not-limited"),
        pytest.param(2, [], [(False, 5)], (1, 1, None, None), id="under-the-cap"),
        pytest.param(
            2,
            [],
            [(False, 60), (True, 5)],
            (2, 0, AttemptRefusal.PASSED, None),
            id="passed-on-the-last-allowed-sitting",
        ),
        pytest.param(
            2,
            [],
            [(False, 60), (False, 5)],
            (2, 0, AttemptRefusal.NO_ATTEMPTS_LEFT, None),
            id="cap-reached",
        ),
        pytest.param(
            0,
            [10],
            [(False, 5)],
            (1, None, AttemptRefusal.WAITING, DECIDED_AT + timedelta(minutes=5)),
            id="waiting",
        ),
        pytest.param(0, [10], [(False, 20)], (1, None, None, None), id="wait-over"),
        pytest.param(
            3,
            [10],
            [(False, 5)],
            (1, 2, AttemptRefusal.WAITING, DECIDED_AT + timedelta(minutes=5)),
            id="cap-and-wait",
        ),
    ],
)
def test_the_decision_over_loaded_sittings_matches_the_decision_over_the_record(
    course_with_scored_quiz: Callable[..., ScoredQuiz],
    sit_quiz: SitQuiz,
    max_attempts: int,
    waits: list[int],
    outcomes: list[tuple[bool, int]],
    expected: tuple[int, int | None, AttemptRefusal | None, datetime | None],
) -> None:
    course, form, question, right, _wrong = course_with_scored_quiz()
    Form.objects.filter(pk=form.pk).update(
        max_attempts=max_attempts, retry_wait_minutes=waits
    )
    form.refresh_from_db()
    record: CourseProgress = CourseProgressFactory(course=course)
    collection_item = ContentCollectionItem.objects.get(
        collection_id=course.id, child_id=form.id
    )
    sittings = _decision_table_sittings(
        record, form, question, right, outcomes, sit_quiz
    )

    from_sittings = decide_attempt(form, sittings, DECIDED_AT)
    from_record = attempt_decision(record, collection_item, form, DECIDED_AT)

    for decision in (from_sittings, from_record):
        assert (
            decision.used,
            decision.left,
            decision.refusal,
            decision.opens_at,
        ) == expected


@pytest.mark.django_db
def test_deciding_over_loaded_sittings_runs_no_query(
    capped_placement: CappedPlacement,
    sit_quiz: SitQuiz,
    django_assert_num_queries: DjangoAssertNumQueries,
) -> None:
    record, _collection_item, form, question, _right = capped_placement
    wrong = question.options.get(correct=False)
    sit_quiz(record, form, question, wrong)
    sittings = list(
        FormProgress.objects.filter(course_attempt__course_progress=record)
        .select_related("form")
        .order_by("-completed_time")
    )

    with django_assert_num_queries(0):
        decide_attempt(form, sittings, DECIDED_AT)


@pytest.mark.django_db
def test_a_sitting_with_no_verdict_counts_toward_the_cap(
    course_with_scored_quiz: Callable[..., ScoredQuiz], sit_quiz: SitQuiz
) -> None:
    course, form, question, right, _wrong = course_with_scored_quiz(
        pass_percentage=None
    )
    Form.objects.filter(pk=form.pk).update(max_attempts=1)
    form.refresh_from_db()
    record: CourseProgress = CourseProgressFactory(course=course)
    collection_item = ContentCollectionItem.objects.get(
        collection_id=course.id, child_id=form.id
    )
    sit_quiz(record, form, question, right)

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert decision.refusal == AttemptRefusal.NO_ATTEMPTS_LEFT


@pytest.mark.django_db
def test_a_quiz_without_a_cap_reports_its_sittings_and_no_refusal(
    scored_placement: tuple[
        CourseProgress, ContentCollectionItem, Form, FormQuestion, QuestionOption
    ],
    sit_quiz: SitQuiz,
) -> None:
    record, collection_item, form, question, right = scored_placement
    sit_quiz(record, form, question, right)
    sit_quiz(record, form, question, right)

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert (decision.used, decision.left, decision.refusal) == (2, None, None)


@pytest.mark.django_db
def test_a_second_placement_of_the_form_starts_from_zero(
    capped_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, _collection_item, form, question, right = capped_placement
    sit_quiz(record, form, question, right)
    other_course = CourseFactory()
    other_item: ContentCollectionItem = ContentCollectionItemFactory(
        collection_object=other_course, child_object=form, order=0
    )
    other_record: CourseProgress = CourseProgressFactory(
        course=other_course, learner=record.learner
    )

    decision = attempt_decision(other_record, other_item, form, DECIDED_AT)

    assert decision.used == 0


@pytest.mark.django_db
def test_a_new_record_for_the_same_learner_and_course_starts_from_zero(
    capped_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, question, right = capped_placement
    sit_quiz(record, form, question, right)
    new_record: CourseProgress = CourseProgressFactory(course=record.course)

    decision = attempt_decision(new_record, collection_item, form, DECIDED_AT)

    assert decision.used == 0


@pytest.mark.django_db
def test_a_pass_at_an_attempt_limited_quiz_reports_passed(
    capped_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, question, right = capped_placement
    sit_quiz(record, form, question, right)

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert decision.refusal == AttemptRefusal.PASSED


@pytest.mark.django_db
def test_a_pass_as_the_last_allowed_sitting_reports_passed_not_no_attempts_left(
    capped_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, question, right = capped_placement
    wrong = question.options.get(correct=False)
    sit_quiz(record, form, question, wrong)
    sit_quiz(record, form, question, right)

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert decision.refusal == AttemptRefusal.PASSED


@pytest.mark.django_db
def test_a_pass_at_a_quiz_with_neither_key_reports_no_refusal(
    scored_placement: tuple[
        CourseProgress, ContentCollectionItem, Form, FormQuestion, QuestionOption
    ],
    sit_quiz: SitQuiz,
) -> None:
    record, collection_item, form, question, right = scored_placement
    sit_quiz(record, form, question, right)

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert decision.refusal is None


@pytest.mark.django_db
def test_start_attempt_at_the_cap_raises_and_writes_nothing(
    capped_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, question, _right = capped_placement
    wrong = question.options.get(correct=False)
    sit_quiz(record, form, question, wrong)
    sit_quiz(record, form, question, wrong)
    written = (
        FormProgress.objects.count(),
        CourseFormAttempt.objects.count(),
        FormDeclaration.objects.count(),
    )

    with pytest.raises(AttemptRefused) as refused:
        start_attempt(
            record,
            collection_item,
            disturbance=None,
            declaration=_unsaved_declaration(),
        )

    assert refused.value.decision.refusal == AttemptRefusal.NO_ATTEMPTS_LEFT
    assert (
        FormProgress.objects.count(),
        CourseFormAttempt.objects.count(),
        FormDeclaration.objects.count(),
    ) == written


@pytest.mark.django_db
def test_start_attempt_at_the_cap_returns_an_open_sitting(
    capped_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, question, _right = capped_placement
    wrong = question.options.get(correct=False)
    sit_quiz(record, form, question, wrong)
    sit_quiz(record, form, question, wrong)
    open_sitting = get_or_create_incomplete(record, collection_item)

    resumed = start_attempt(record, collection_item, disturbance=None)

    assert resumed.pk == open_sitting.pk


def _stale_last_sitting(
    capped_placement: CappedPlacement, sit_quiz: SitQuiz
) -> FormProgress:
    """One sitting completed of two allowed, and the second open, answered and
    past the reuse window on a submit-on-exit form."""
    record, collection_item, form, question, _right = capped_placement
    wrong = question.options.get(correct=False)
    Form.objects.filter(pk=form.pk).update(submit_on_exit=True)
    sit_quiz(record, form, question, wrong)
    stale = get_or_create_incomplete(record, collection_item)
    QuestionAnswerFactory(form_progress=stale, question=question)
    FormProgress.objects.filter(pk=stale.pk).update(
        start_time=timezone.now() - START_REUSE_WINDOW - timedelta(seconds=1)
    )
    return stale


@pytest.mark.django_db
def test_start_attempt_counts_the_stale_sitting_it_completes(
    capped_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, *_ = capped_placement
    stale = _stale_last_sitting(capped_placement, sit_quiz)

    with pytest.raises(AttemptRefused):
        start_attempt(record, collection_item, disturbance=None)

    stale.refresh_from_db()
    assert stale.completed_time is not None


# transaction=True: the starts run in two threads, each on its own connection
@pytest.mark.django_db(transaction=True)
def test_two_concurrent_starts_for_the_last_sitting_create_one_sitting(
    mock_site_context: object,
    committed_capped_placement: CappedPlacement,
    sit_quiz: SitQuiz,
) -> None:
    record, collection_item, form, question, _right = committed_capped_placement
    wrong = question.options.get(correct=False)
    sit_quiz(record, form, question, wrong)
    sittings_before = FormProgress.objects.count()

    concurrent_starts(record, collection_item)

    assert FormProgress.objects.count() == sittings_before + 1


# transaction=True: the starts run in two threads, each on its own connection
@pytest.mark.django_db(transaction=True)
def test_two_concurrent_starts_after_the_last_sitting_went_stale_are_both_refused(
    mock_site_context: object,
    committed_capped_placement: CappedPlacement,
    sit_quiz: SitQuiz,
) -> None:
    record, collection_item, *_ = committed_capped_placement
    stale = _stale_last_sitting(committed_capped_placement, sit_quiz)
    sittings_before = FormProgress.objects.count()

    outcomes = concurrent_starts(record, collection_item)

    stale.refresh_from_db()
    assert [type(outcome) for outcome in outcomes] == [AttemptRefused] * 2
    assert FormProgress.objects.count() == sittings_before
    assert stale.completed_time is not None


# The wait after a failed sitting.

WAITS = [10, 30, 60]


@pytest.fixture
def waiting_placement(
    course_with_scored_quiz: Callable[..., ScoredQuiz],
) -> CappedPlacement:
    """A scored quiz with no cap that makes a learner wait 10, 30, then 60 minutes."""
    course, form, question, right, _wrong = course_with_scored_quiz()
    Form.objects.filter(pk=form.pk).update(retry_wait_minutes=WAITS)
    form.refresh_from_db()
    record: CourseProgress = CourseProgressFactory(course=course)
    return _placement(record, course, form, question, right)


def _sit_at(
    sit_quiz: SitQuiz,
    placement: CappedPlacement,
    *,
    passed: bool,
    completed: datetime,
) -> FormProgress:
    """A sitting completed at `completed`, answered right or wrong."""
    record, _collection_item, form, question, right = placement
    option = right if passed else question.options.get(correct=False)
    sitting = sit_quiz(record, form, question, option)
    FormProgress.objects.filter(pk=sitting.pk).update(completed_time=completed)
    return sitting


def _fail_failures_ending_at(
    sit_quiz: SitQuiz,
    placement: CappedPlacement,
    failures: int,
    last_completed: datetime,
) -> None:
    for index in range(failures):
        _sit_at(
            sit_quiz,
            placement,
            passed=False,
            completed=last_completed - timedelta(days=failures - 1 - index),
        )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("failures", "wait_minutes"),
    [(1, 10), (2, 30), (3, 60), (4, 60)],
)
def test_the_nth_failure_waits_the_nth_entry_and_the_last_entry_repeats(
    waiting_placement: CappedPlacement,
    sit_quiz: SitQuiz,
    failures: int,
    wait_minutes: int,
) -> None:
    record, collection_item, form, *_ = waiting_placement
    _fail_failures_ending_at(sit_quiz, waiting_placement, failures, DECIDED_AT)

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert decision.refusal == AttemptRefusal.WAITING
    assert decision.opens_at == DECIDED_AT + timedelta(minutes=wait_minutes)


@pytest.mark.django_db
def test_a_wait_with_no_time_left_is_open(
    waiting_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, *_ = waiting_placement
    _sit_at(
        sit_quiz,
        waiting_placement,
        passed=False,
        completed=DECIDED_AT - timedelta(minutes=WAITS[0]),
    )

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert (decision.refusal, decision.opens_at) == (None, None)


@pytest.mark.django_db
def test_a_waiver_skips_the_wait_only_while_the_completed_count_matches(
    waiting_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, *_ = waiting_placement
    _sit_at(sit_quiz, waiting_placement, passed=False, completed=DECIDED_AT)
    waived = ExtraAttempts(waives_wait_after=frozenset({1}))

    sittings = list(completed_attempts(record, collection_item))
    before = decide_attempt(form, sittings, DECIDED_AT, waived)
    _sit_at(sit_quiz, waiting_placement, passed=False, completed=DECIDED_AT)
    sittings = list(completed_attempts(record, collection_item))
    after = decide_attempt(form, sittings, DECIDED_AT, waived)

    assert (before.refusal, before.wait_ends) == (None, None)
    assert after.refusal is AttemptRefusal.WAITING
    assert after.opens_at == DECIDED_AT + timedelta(minutes=WAITS[1])


@pytest.mark.django_db
def test_a_waived_wait_still_running_reads_as_already_ended(
    waiting_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, *_ = waiting_placement
    _sit_at(sit_quiz, waiting_placement, passed=False, completed=DECIDED_AT)
    sittings = list(completed_attempts(record, collection_item))

    waived = decide_attempt(
        form, sittings, DECIDED_AT, ExtraAttempts(waives_wait_after=frozenset({1}))
    )
    not_waived = decide_attempt(form, sittings, DECIDED_AT)

    assert (waived.wait_ends, waived.wait_already_ended) == (None, True)
    assert not_waived.wait_already_ended is False


@pytest.mark.django_db
def test_a_waived_wait_that_has_run_out_does_not_read_as_already_ended(
    waiting_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, *_ = waiting_placement
    _sit_at(sit_quiz, waiting_placement, passed=False, completed=DECIDED_AT)
    sittings = list(completed_attempts(record, collection_item))
    later = DECIDED_AT + timedelta(minutes=WAITS[0] + 1)

    decision = decide_attempt(
        form, sittings, later, ExtraAttempts(waives_wait_after=frozenset({1}))
    )

    assert decision.wait_already_ended is False


@pytest.mark.django_db
def test_wait_ends_is_kept_under_no_attempts_left_while_a_wait_runs(
    waiting_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, *_ = waiting_placement
    Form.objects.filter(pk=form.pk).update(max_attempts=1)
    form.refresh_from_db()
    _sit_at(sit_quiz, waiting_placement, passed=False, completed=DECIDED_AT)

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert decision.refusal is AttemptRefusal.NO_ATTEMPTS_LEFT
    assert decision.wait_ends == DECIDED_AT + timedelta(minutes=WAITS[0])


@pytest.mark.django_db
def test_wait_ends_is_none_once_the_wait_has_passed(
    waiting_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, *_ = waiting_placement
    _sit_at(
        sit_quiz,
        waiting_placement,
        passed=False,
        completed=DECIDED_AT - timedelta(minutes=WAITS[0]),
    )

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert decision.wait_ends is None


@pytest.mark.django_db
def test_deciding_with_a_running_wait_and_a_waiver_runs_no_query(
    waiting_placement: CappedPlacement,
    sit_quiz: SitQuiz,
    django_assert_num_queries: DjangoAssertNumQueries,
) -> None:
    record, collection_item, form, *_ = waiting_placement
    _sit_at(sit_quiz, waiting_placement, passed=False, completed=DECIDED_AT)
    sittings = list(completed_attempts(record, collection_item))

    with django_assert_num_queries(0):
        decide_attempt(form, sittings, DECIDED_AT, ExtraAttempts())


@pytest.mark.django_db
def test_remaining_seconds_rounds_a_fraction_up(
    waiting_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, *_ = waiting_placement
    _sit_at(
        sit_quiz,
        waiting_placement,
        passed=False,
        completed=DECIDED_AT - timedelta(minutes=WAITS[0]) + timedelta(seconds=0.4),
    )

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert decision.remaining_seconds == 1


@pytest.mark.django_db
def test_a_latest_sitting_with_no_verdict_ends_the_wait(
    course_with_scored_quiz: Callable[..., ScoredQuiz], sit_quiz: SitQuiz
) -> None:
    course, form, question, right, _wrong = course_with_scored_quiz(
        pass_percentage=None
    )
    Form.objects.filter(pk=form.pk).update(retry_wait_minutes=WAITS)
    form.refresh_from_db()
    record: CourseProgress = CourseProgressFactory(course=course)
    placement = _placement(record, course, form, question, right)
    sit_quiz(record, form, question, right)

    decision = attempt_decision(record, placement[1], form, DECIDED_AT)

    assert decision.refusal is None


@pytest.mark.django_db
def test_a_cap_and_a_wait_both_due_report_no_attempts_left_with_no_opening_time(
    waiting_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, *_ = waiting_placement
    Form.objects.filter(pk=form.pk).update(max_attempts=1)
    form.refresh_from_db()
    _sit_at(sit_quiz, waiting_placement, passed=False, completed=DECIDED_AT)

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert (decision.refusal, decision.opens_at) == (
        AttemptRefusal.NO_ATTEMPTS_LEFT,
        None,
    )


@pytest.mark.django_db
def test_failures_are_counted_per_placement(
    waiting_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, _collection_item, form, question, right = waiting_placement
    _fail_failures_ending_at(
        sit_quiz, waiting_placement, 2, DECIDED_AT - timedelta(days=5)
    )
    other_course = CourseFactory()
    other_item: ContentCollectionItem = ContentCollectionItemFactory(
        collection_object=other_course, child_object=form, order=0
    )
    other_record: CourseProgress = CourseProgressFactory(
        course=other_course, learner=record.learner
    )
    other_placement = (other_record, other_item, form, question, right)
    _sit_at(sit_quiz, other_placement, passed=False, completed=DECIDED_AT)

    decision = attempt_decision(other_record, other_item, form, DECIDED_AT)

    assert decision.opens_at == DECIDED_AT + timedelta(minutes=WAITS[0])


@pytest.mark.django_db
def test_failures_are_counted_per_course_progress_record(
    waiting_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, question, right = waiting_placement
    _fail_failures_ending_at(
        sit_quiz, waiting_placement, 2, DECIDED_AT - timedelta(days=5)
    )
    new_record: CourseProgress = CourseProgressFactory(course=record.course)
    new_placement = (new_record, collection_item, form, question, right)
    _sit_at(sit_quiz, new_placement, passed=False, completed=DECIDED_AT)

    decision = attempt_decision(new_record, collection_item, form, DECIDED_AT)

    assert decision.opens_at == DECIDED_AT + timedelta(minutes=WAITS[0])


@pytest.mark.django_db
def test_a_time_expired_failure_starts_the_wait_at_its_expiry(
    waiting_placement: CappedPlacement,
) -> None:
    record, collection_item, form, *_ = waiting_placement
    Form.objects.filter(pk=form.pk).update(time_limit_minutes=5)
    form.refresh_from_db()
    sitting = get_or_create_incomplete(record, collection_item)
    started = DECIDED_AT - timedelta(hours=1)
    FormProgress.objects.filter(pk=sitting.pk).update(start_time=started)
    sitting = FormProgress.objects.get(pk=sitting.pk)

    with time_machine.travel(DECIDED_AT):
        assert sitting.complete_if_expired(timezone.now())

    expiry = started + timedelta(minutes=5)
    decision = attempt_decision(
        record, collection_item, form, expiry + timedelta(minutes=1)
    )
    assert decision.opens_at == expiry + timedelta(minutes=WAITS[0])


@pytest.mark.django_db
def test_start_attempt_during_a_wait_raises_and_writes_nothing(
    waiting_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, *_ = waiting_placement
    _sit_at(sit_quiz, waiting_placement, passed=False, completed=timezone.now())
    written = (FormProgress.objects.count(), CourseFormAttempt.objects.count())

    with pytest.raises(AttemptRefused) as refused:
        start_attempt(record, collection_item, disturbance=None)

    assert refused.value.decision.refusal == AttemptRefusal.WAITING
    assert (
        FormProgress.objects.count(),
        CourseFormAttempt.objects.count(),
    ) == written


@pytest.mark.django_db
@pytest.mark.parametrize("cohort", [False, True])
@pytest.mark.parametrize(
    "write",
    [
        get_or_create_incomplete,
        partial(start_attempt, disturbance=None),
        partial(close_left_signed_sitting, disturbance=None),
    ],
    ids=["get_or_create_incomplete", "start_attempt", "close_left_signed_sitting"],
)
def test_an_attempt_write_to_an_earlier_run_raises_and_writes_nothing(
    mock_site_context: object,
    write: Callable[[CourseProgress, ContentCollectionItem], object],
    cohort: bool,
) -> None:
    course = CourseFactory()
    collection_item = ContentCollectionItemFactory(
        collection_object=course, child_object=FormFactory(), order=0
    )
    earlier = earlier_run_record(cohort=cohort, course=course)

    with pytest.raises(EarlierRunError):
        write(earlier, collection_item)

    assert not CourseFormAttempt._base_manager.filter(course_progress=earlier).exists()
    assert not FormProgress._base_manager.exists()


# Shared by the away-sitting tests: one timeline and rule, so each test only
# picks the instant it starts a new sitting at.

LAST_INTERACTION = datetime(2030, 1, 1, 12, 0, 0, tzinfo=UTC)
PRESENCE_TIMEOUT = 100
# A 100 second timeout is 10 + min(100 // 4, 5) = 15 seconds of tolerance.
AWAY_INSTANT = LAST_INTERACTION + timedelta(seconds=PRESENCE_TIMEOUT)
PAST_TOLERANCE = AWAY_INSTANT + timedelta(seconds=20)
AUTO_FAIL_RULE = DisturbanceRule(
    outcome=Disturbance.AUTO_FAIL, timeout_seconds=PRESENCE_TIMEOUT
)


def _open_ruled_sitting(placement: CappedPlacement) -> FormProgress:
    """An open sitting whose last interaction was `LAST_INTERACTION`, stored with
    the presence timeout it was begun under."""
    record, collection_item, form, *_ = placement
    attempt: CourseFormAttempt = CourseFormAttemptFactory(
        course_progress=record,
        collection_item=collection_item,
        form=form,
        last_interaction_at=LAST_INTERACTION,
        presence_timeout_seconds=PRESENCE_TIMEOUT,
    )
    return attempt.form_progress


@pytest.mark.django_db
def test_start_attempt_completes_an_away_sitting_before_counting_it(
    capped_placement: CappedPlacement,
) -> None:
    record, collection_item, form, *_ = capped_placement
    Form.objects.filter(pk=form.pk).update(max_attempts=1)
    away = _open_ruled_sitting(capped_placement)

    with time_machine.travel(PAST_TOLERANCE), pytest.raises(AttemptRefused) as refused:
        start_attempt(record, collection_item, disturbance=AUTO_FAIL_RULE)

    away.refresh_from_db()
    assert away.completion_reason == CompletionReason.DISTURBED_FAIL
    assert refused.value.decision.refusal == AttemptRefusal.NO_ATTEMPTS_LEFT


@pytest.mark.django_db
def test_the_retry_wait_after_an_away_sitting_runs_from_the_away_instant(
    waiting_placement: CappedPlacement,
) -> None:
    record, collection_item, *_ = waiting_placement
    _open_ruled_sitting(waiting_placement)

    with time_machine.travel(PAST_TOLERANCE), pytest.raises(AttemptRefused) as refused:
        start_attempt(record, collection_item, disturbance=AUTO_FAIL_RULE)

    assert refused.value.decision.opens_at == AWAY_INSTANT + timedelta(minutes=WAITS[0])


@pytest.mark.django_db
def test_close_left_signed_sitting_completes_an_away_sitting(
    capped_placement: CappedPlacement,
) -> None:
    record, collection_item, *_ = capped_placement
    away = _open_ruled_sitting(capped_placement)

    with time_machine.travel(PAST_TOLERANCE):
        left_open = close_left_signed_sitting(
            record, collection_item, disturbance=AUTO_FAIL_RULE
        )

    away.refresh_from_db()
    assert left_open is None
    assert away.completion_reason == CompletionReason.DISTURBED_FAIL


@pytest.mark.django_db
def test_a_sitting_a_pause_interrupted_is_resumed_not_completed_as_away(
    capped_placement: CappedPlacement,
) -> None:
    record, collection_item, *_ = capped_placement
    sitting = _open_ruled_sitting(capped_placement)

    with time_machine.travel(PAST_TOLERANCE):
        resumed = start_attempt(
            record,
            collection_item,
            kept_if_untouched_since=LAST_INTERACTION + timedelta(seconds=30),
            disturbance=AUTO_FAIL_RULE,
        )

    assert resumed.pk == sitting.pk
    assert resumed.completed_time is None


@pytest.mark.django_db
def test_finalise_stale_incomplete_leaves_a_ruled_sitting_open(
    submit_on_exit_placement: tuple[CourseProgress, ContentCollectionItem],
) -> None:
    record, collection_item = submit_on_exit_placement
    sitting = get_or_create_incomplete(record, collection_item)

    result = finalise_stale_incomplete(
        record, collection_item, disturbance=AUTO_FAIL_RULE
    )

    sitting.refresh_from_db()
    assert result is None
    assert sitting.completed_time is None


@pytest.mark.django_db
def test_a_moderated_pass_on_the_latest_sitting_reports_passed(
    capped_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, question, _right = capped_placement
    sitting = sit_quiz(record, form, question, question.options.get(correct=False))
    assert attempt_decision(record, collection_item, form, DECIDED_AT).refusal is None

    moderate_mark(
        sitting=sitting,
        question=question,
        awarded=True,
        moderator=UserFactory(),
        reason="The marker overlooked a correct answer.",
        expected_current_id=None,
    )

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)
    assert decision.refusal == AttemptRefusal.PASSED


@pytest.mark.django_db
def test_a_mark_moderation_on_an_older_sitting_changes_the_wait_tier(
    waiting_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, question, _right = waiting_placement
    last_completed = DECIDED_AT - timedelta(minutes=1)
    older = _sit_at(
        sit_quiz,
        waiting_placement,
        passed=False,
        completed=last_completed - timedelta(days=1),
    )
    _sit_at(sit_quiz, waiting_placement, passed=False, completed=last_completed)
    before = attempt_decision(record, collection_item, form, DECIDED_AT)
    assert before.opens_at == last_completed + timedelta(minutes=WAITS[1])

    moderate_mark(
        sitting=older,
        question=question,
        awarded=True,
        moderator=UserFactory(),
        reason="The marker overlooked a correct answer.",
        expected_current_id=None,
    )

    after = attempt_decision(record, collection_item, form, DECIDED_AT)
    assert after.opens_at == last_completed + timedelta(minutes=WAITS[0])


def _entry(kind: ExtraAttemptEntry.Kind, count: int) -> ExtraAttemptEntry:
    return ExtraAttemptEntry(kind=kind, count=count)


def test_extra_attempts_are_the_given_total_minus_the_revoked() -> None:
    entries = [
        _entry(ExtraAttemptEntry.Kind.GIVEN, 3),
        _entry(ExtraAttemptEntry.Kind.REVOKED, 1),
        _entry(ExtraAttemptEntry.Kind.GIVEN, 2),
    ]

    assert extra_attempts_from(entries).count == 4


def test_extra_attempts_never_fall_below_zero() -> None:
    entries = [_entry(ExtraAttemptEntry.Kind.REVOKED, 2)]

    assert extra_attempts_from(entries).count == 0


def test_extra_attempts_collect_every_wait_waiver() -> None:
    entries = [
        ExtraAttemptEntry(
            kind=ExtraAttemptEntry.Kind.GIVEN, count=1, waives_wait_after=2
        ),
        ExtraAttemptEntry(kind=ExtraAttemptEntry.Kind.GIVEN, count=1),
        ExtraAttemptEntry(
            kind=ExtraAttemptEntry.Kind.GIVEN, count=1, waives_wait_after=3
        ),
    ]

    assert extra_attempts_from(entries).waives_wait_after == frozenset({2, 3})


@pytest.mark.django_db
def test_load_extra_attempts_reads_one_placement_in_one_query(
    capped_placement: CappedPlacement, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    record, collection_item, _form, _question, _right = capped_placement
    ExtraAttemptEntryFactory(
        course_progress=record, collection_item=collection_item, count=2
    )
    ExtraAttemptEntryFactory(course_progress=record, count=4)

    with django_assert_num_queries(1):
        extra = load_extra_attempts(record, collection_item)

    assert extra.count == 2


@pytest.mark.django_db
def test_extra_attempts_clear_no_attempts_left_and_raise_the_allowance(
    capped_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, question, _right = capped_placement
    wrong = question.options.get(correct=False)
    for _ in range(2):
        sit_quiz(record, form, question, wrong)
    ExtraAttemptEntryFactory(
        course_progress=record, collection_item=collection_item, count=1
    )

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert (decision.used, decision.max_attempts, decision.left, decision.refusal) == (
        2,
        3,
        1,
        None,
    )


@pytest.mark.django_db
def test_a_revoke_back_to_zero_restores_no_attempts_left(
    capped_placement: CappedPlacement, sit_quiz: SitQuiz
) -> None:
    record, collection_item, form, question, _right = capped_placement
    wrong = question.options.get(correct=False)
    for _ in range(2):
        sit_quiz(record, form, question, wrong)
    for kind in (ExtraAttemptEntry.Kind.GIVEN, ExtraAttemptEntry.Kind.REVOKED):
        ExtraAttemptEntryFactory(
            course_progress=record, collection_item=collection_item, kind=kind
        )

    decision = attempt_decision(record, collection_item, form, DECIDED_AT)

    assert decision.refusal is AttemptRefusal.NO_ATTEMPTS_LEFT


@pytest.mark.django_db
def test_extra_attempts_are_ignored_when_the_form_has_no_cap(
    course_with_scored_quiz: Callable[..., ScoredQuiz],
) -> None:
    _course, form, _question, _right, _wrong = course_with_scored_quiz()

    decision = decide_attempt(form, [], DECIDED_AT, ExtraAttempts(count=3))

    assert (decision.max_attempts, decision.left) == (0, None)


@pytest.mark.django_db
def test_deciding_with_extra_attempts_runs_no_query(
    capped_placement: CappedPlacement,
    django_assert_num_queries: DjangoAssertNumQueries,
) -> None:
    _record, _collection_item, form, _question, _right = capped_placement

    with django_assert_num_queries(0):
        decide_attempt(form, [], DECIDED_AT, ExtraAttempts(count=2))


@pytest.mark.django_db
def test_the_decision_over_the_record_costs_one_query_more_for_extra_attempts(
    capped_placement: CappedPlacement, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    record, collection_item, form, _question, _right = capped_placement

    with django_assert_num_queries(2):
        attempt_decision(record, collection_item, form, DECIDED_AT)


def _capped_quiz_in(course: Course, order: int) -> Form:
    form: Form = FormFactory(strategy=FormStrategy.QUIZ, max_attempts=2)
    ContentCollectionItemFactory(
        collection_object=course, child_object=form, order=order
    )
    return form


def _course_with_sat_quizzes(quiz_count: int) -> CourseProgress:
    course: Course = CourseFactory()
    record: CourseProgress = CourseProgressFactory(course=course)
    for order in range(quiz_count):
        form = _capped_quiz_in(course, order)
        CourseFormAttemptFactory(
            course_progress=record,
            form=form,
            collection_item=ContentCollectionItem.objects.get(
                collection_id=course.pk, child_id=form.pk
            ),
            form_progress__completed_time=DECIDED_AT - timedelta(hours=1),
            form_progress__scores={"score": 0, "max_score": 1},
        )
    return record


@pytest.mark.django_db
@pytest.mark.parametrize("quiz_count", [2, 10])
def test_load_attempt_standings_costs_the_same_queries_for_any_quiz_count(
    mock_site_context: Site,
    django_assert_max_num_queries: DjangoAssertNumQueries,
    quiz_count: int,
) -> None:
    record = _course_with_sat_quizzes(quiz_count)

    with django_assert_max_num_queries(3):
        standings = load_attempt_standings(record, DECIDED_AT)

    assert len(standings) == quiz_count


@pytest.mark.django_db
def test_a_standing_reads_the_sittings_and_extra_attempts_at_its_placement(
    mock_site_context: Site,
) -> None:
    record = _course_with_sat_quizzes(1)
    placement = ContentCollectionItem.objects.get(collection_id=record.course_id)
    ExtraAttemptEntryFactory(course_progress=record, collection_item=placement, count=2)

    standing = load_attempt_standings(record, DECIDED_AT)[placement.pk]

    assert (standing.decision.used, standing.decision.max_attempts) == (1, 4)
    assert (standing.extra.count, standing.has_open) == (2, False)


@pytest.mark.django_db
def test_a_standing_has_open_while_a_sitting_is_unfinished(
    mock_site_context: Site,
) -> None:
    record = _course_with_sat_quizzes(1)
    placement = ContentCollectionItem.objects.get(collection_id=record.course_id)
    CourseFormAttemptFactory(
        course_progress=record,
        form=placement.child,
        collection_item=placement,
        form_progress__completed_time=None,
    )

    standing = load_attempt_standings(record, DECIDED_AT)[placement.pk]

    assert (standing.has_open, standing.decision.used) == (True, 1)


@pytest.mark.django_db
def test_a_placement_with_extra_attempts_and_no_sitting_has_a_standing(
    mock_site_context: Site,
) -> None:
    course: Course = CourseFactory()
    record: CourseProgress = CourseProgressFactory(course=course)
    form = _capped_quiz_in(course, 0)
    placement = ContentCollectionItem.objects.get(collection_id=course.pk)
    ExtraAttemptEntryFactory(course_progress=record, collection_item=placement, count=1)

    standing = load_attempt_standings(record, DECIDED_AT)[placement.pk]

    assert standing.form == form
    assert (standing.decision.used, standing.decision.max_attempts) == (0, 3)
    assert standing.has_open is False


@pytest.mark.django_db
def test_a_placement_with_no_sitting_and_no_entry_has_no_standing(
    mock_site_context: Site,
) -> None:
    course: Course = CourseFactory()
    record: CourseProgress = CourseProgressFactory(course=course)
    _capped_quiz_in(course, 0)

    assert load_attempt_standings(record, DECIDED_AT) == {}


@pytest.mark.parametrize(
    ("left", "extra", "has_open", "expected"),
    [
        (2, 3, False, 2),
        (2, 3, True, 1),
        (5, 3, False, 3),
        (0, 3, False, 0),
        (0, 3, True, 0),
    ],
    ids=["one used", "open sitting", "unspent give", "all used", "nothing left"],
)
def test_unused_extra_attempts_are_capped_by_the_attempts_left(
    left: int, extra: int, has_open: bool, expected: int
) -> None:
    decision = AttemptDecision(used=0, max_attempts=0, left=left)

    assert unused_extra_attempts(decision, ExtraAttempts(count=extra), has_open) == (
        expected
    )


@pytest.mark.django_db
def test_a_standing_reports_the_unused_extra_attempts(
    mock_site_context: Site,
) -> None:
    record = _course_with_sat_quizzes(1)
    placement = ContentCollectionItem.objects.get(collection_id=record.course_id)
    ExtraAttemptEntryFactory(course_progress=record, collection_item=placement, count=3)

    standing = load_attempt_standings(record, DECIDED_AT)[placement.pk]

    # Cap 2 plus 3 extra, one sitting used: four left, all three extra unspent.
    assert standing.unused == 3


@pytest.mark.django_db
def test_attempt_standing_matches_the_run_wide_standing_for_a_placement(
    mock_site_context: Site,
) -> None:
    record = _course_with_sat_quizzes(2)
    placement = ContentCollectionItem.objects.filter(
        collection_id=record.course_id
    ).first()
    assert placement is not None
    ExtraAttemptEntryFactory(course_progress=record, collection_item=placement, count=1)

    single = attempt_standing(record, placement, DECIDED_AT)

    assert single == load_attempt_standings(record, DECIDED_AT)[placement.pk]


@pytest.mark.django_db
def test_attempt_standing_exists_for_a_placement_with_no_sitting_and_no_entry(
    mock_site_context: Site,
) -> None:
    course: Course = CourseFactory()
    record: CourseProgress = CourseProgressFactory(course=course)
    form = _capped_quiz_in(course, 0)
    placement = ContentCollectionItem.objects.get(collection_id=course.pk)

    standing = attempt_standing(record, placement, DECIDED_AT)

    assert (standing.form, standing.unused, standing.has_open) == (form, 0, False)


@pytest.mark.django_db
def test_latest_completed_attempts_keeps_the_newest_finished_attempt_per_placement(
    mock_site_context: Site,
) -> None:
    course = CourseFactory()
    first, second = FormFactory(), FormFactory()
    first_item = course.items.create(child=first, order=0)
    second_item = course.items.create(child=second, order=1)
    user = UserFactory()
    record = course_progress_record(course, user)
    early = datetime(2026, 1, 1, tzinfo=UTC)

    def sit(
        form: Form, item: ContentCollectionItem, completed_time: datetime | None
    ) -> FormProgress:
        return cast(
            "FormProgress",
            CourseFormAttemptFactory(
                course_progress=record,
                collection_item=item,
                form=form,
                form_progress__completed_time=completed_time,
            ).form_progress,
        )

    sit(first, first_item, early)
    newest = sit(first, first_item, early + timedelta(days=1))
    sit(second, second_item, None)
    CourseFormAttemptFactory(
        course_progress=course_progress_record(course, UserFactory()),
        collection_item=second_item,
        form=second,
        form_progress__completed_time=early,
    )

    latest = latest_completed_attempts(record)

    assert latest == {first_item.pk: newest}
