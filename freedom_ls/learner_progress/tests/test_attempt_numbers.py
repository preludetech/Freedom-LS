"""Contracts of the attempt numbering in attempt_numbers.py."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

import pytest

from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.form_engine.factories import FormFactory, FormProgressFactory
from freedom_ls.form_engine.models import FormProgress, FormStrategy
from freedom_ls.learner_progress.attempt_numbers import (
    attempt_number_of,
    attempt_numbers,
    completed_sitting_ids_of,
)
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.learner_progress.tests.quiz_fixtures import ScoredQuiz, SitQuiz


@pytest.mark.django_db
class TestAttemptNumbers:
    def test_numbers_start_at_one_in_the_order_given(
        self, mock_site_context: object
    ) -> None:
        first, second = FormProgressFactory.build(), FormProgressFactory.build()

        assert attempt_numbers([first.pk, second.pk]) == {first.pk: 1, second.pk: 2}


@pytest.mark.django_db
class TestAttemptNumberOf:
    @pytest.fixture
    def sittings(
        self,
        course_with_scored_quiz: Callable[..., ScoredQuiz],
        sit_quiz: SitQuiz,
    ) -> list[FormProgress]:
        course, form, question, right, _wrong = course_with_scored_quiz()
        record = course_progress_record(course, UserFactory())
        now = timezone.now()
        sittings = [sit_quiz(record, form, question, right) for _ in range(3)]
        for days, sitting in zip((3, 2, 1), sittings, strict=True):
            sitting.completed_time = now - timedelta(days=days)
            sitting.save(update_fields=["completed_time"])
        return sittings

    @pytest.mark.parametrize(
        ("index", "expected"),
        [(0, 1), (1, 2), (2, 3)],
        ids=["first", "second", "third"],
    )
    def test_a_sitting_is_numbered_by_its_place_among_the_completed_ones(
        self, sittings: list[FormProgress], index: int, expected: int
    ) -> None:
        assert attempt_number_of(sittings[index]) == expected

    def test_completed_sitting_ids_are_oldest_first(
        self, sittings: list[FormProgress]
    ) -> None:
        assert completed_sitting_ids_of(sittings[2]) == [s.pk for s in sittings]

    def test_a_sitting_with_no_course_form_attempt_has_no_number(
        self, mock_site_context
    ) -> None:
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        sitting = FormProgressFactory(form=quiz, completed_time=timezone.now())

        assert attempt_number_of(sitting) is None
        assert completed_sitting_ids_of(sitting) == []
