"""Tests for the signal receivers in freedom_ls.reports.signals."""

from __future__ import annotations

import pytest

from django.core.cache import cache

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.form_engine.factories import FormProgressFactory
from freedom_ls.form_engine.models import FormProgress
from freedom_ls.form_engine.signals import form_attempt_moderated
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
)
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_progress.extra_attempts import extra_attempts_changed
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.reports.screen_cache import _cache_key
from freedom_ls.tests.factories import SiteFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _empty_cache():
    cache.clear()
    yield
    cache.clear()


def _warm(cohort: Cohort) -> str:
    key = _cache_key(cohort.site_id, cohort.pk, "report")
    cache.set(key, "cached")
    return key


def _send_moderated(attempt: FormProgress) -> None:
    form_attempt_moderated.send(
        sender=FormProgress, attempt=attempt, mark_moderation=None
    )


class TestForgetCohortsOnFormAttemptModerated:
    def test_every_cohort_of_the_learner_is_forgotten(self, mock_site_context):
        user = UserFactory()
        first, second = CohortFactory(), CohortFactory()
        for cohort in (first, second):
            CohortMembershipFactory(cohort=cohort, learner__user=user)
        keys = [_warm(first), _warm(second)]
        attempt = FormProgressFactory(user=user)

        _send_moderated(attempt)

        assert [cache.get(key) for key in keys] == [None, None]

    def test_a_cohort_the_learner_is_not_in_is_kept(self, mock_site_context):
        user = UserFactory()
        member_of = CohortFactory()
        CohortMembershipFactory(cohort=member_of, learner__user=user)
        other_cohort = CohortFactory()
        CohortMembershipFactory(cohort=other_cohort)
        other_key = _warm(other_cohort)
        _warm(member_of)

        _send_moderated(FormProgressFactory(user=user))

        assert cache.get(other_key) == "cached"

    def test_a_cohort_on_another_site_is_kept(self, mock_site_context):
        user = UserFactory()
        CohortMembershipFactory(cohort=CohortFactory(), learner__user=user)
        other_site = SiteFactory()
        other_key = _cache_key(other_site.pk, 1, "report")
        cache.set(other_key, "cached")

        _send_moderated(FormProgressFactory(user=user))

        assert cache.get(other_key) == "cached"

    def test_a_sitting_with_no_user_forgets_nothing(self, mock_site_context):
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort)
        key = _warm(cohort)

        _send_moderated(FormProgressFactory(user=None))

        assert cache.get(key) == "cached"


class TestForgetCohortsOnExtraAttemptsChanged:
    def test_every_cohort_of_the_learner_is_forgotten_inactive_memberships_included(
        self, mock_site_context
    ):
        course_progress = CourseProgressFactory()
        learner = course_progress.learner
        active, inactive = CohortFactory(), CohortFactory()
        CohortMembershipFactory(cohort=active, learner=learner)
        CohortMembershipFactory(cohort=inactive, learner=learner)
        learner.is_active = False
        learner.save()
        keys = [_warm(active), _warm(inactive)]

        extra_attempts_changed.send(
            sender=type(course_progress), course_progress=course_progress
        )

        assert [cache.get(key) for key in keys] == [None, None]

    def test_a_cohort_the_learner_is_not_in_is_kept(self, mock_site_context):
        course_progress = CourseProgressFactory()
        CohortMembershipFactory(cohort=CohortFactory(), learner=course_progress.learner)
        other_cohort = CohortFactory()
        CohortMembershipFactory(cohort=other_cohort)
        other_key = _warm(other_cohort)

        extra_attempts_changed.send(
            sender=type(course_progress), course_progress=course_progress
        )

        assert cache.get(other_key) == "cached"
