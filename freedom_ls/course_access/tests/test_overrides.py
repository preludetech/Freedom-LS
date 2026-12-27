"""Tests for the shared course-access override-reading helpers."""

from __future__ import annotations

import pytest

from django.contrib.auth.models import AnonymousUser
from django.test import override_settings

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course, CourseVisibility
from freedom_ls.course_access.backends import FreeOnlyCourseAccessBackend
from freedom_ls.course_access.loader import get_course_access_backend
from freedom_ls.course_access.overrides import (
    is_coming_soon_for_display,
)
from freedom_ls.course_access.tests.stand_in_backends import (
    STAND_IN_GATED_ACCESS_TYPE,
    STAND_IN_GATED_BADGE,
    STAND_IN_GATED_CTA_LABEL,
)
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory


@pytest.mark.django_db
class TestIsComingSoonForDisplay:
    def test_true_for_coming_soon_course_when_override_off(
        self, mock_site_context
    ) -> None:
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)

        with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=False):
            assert is_coming_soon_for_display(course) is True

    def test_false_for_coming_soon_course_when_override_on(
        self, mock_site_context
    ) -> None:
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)

        with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True):
            assert is_coming_soon_for_display(course) is False

    def test_false_for_published_course(self, mock_site_context) -> None:
        course = CourseFactory(visibility=CourseVisibility.PUBLISHED)

        with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=False):
            assert is_coming_soon_for_display(course) is False


@pytest.mark.django_db
@pytest.mark.usefixtures("stand_in_gated_backend")
class TestAccessOverrideOnGatedCourse:
    def test_the_override_gives_free_answers_and_writes_nothing(
        self, mock_site_context
    ):
        course = CourseFactory(
            access_config={"access_type": STAND_IN_GATED_ACCESS_TYPE},
            visibility=CourseVisibility.PUBLISHED,
        )
        with override_settings(
            OVERRIDE_COURSE_ACCESS_TO_FREE=True,
        ):
            backend = get_course_access_backend()
            accessible_for_free = backend.is_accessible_for_free(course=course)
            badge = backend.get_access_badge(course=course)
            decision = backend.get_access(user=UserFactory(), course=course)

        assert accessible_for_free is True
        assert badge == FreeOnlyCourseAccessBackend().get_access_badge(course=course)
        assert decision.can_self_register is True
        assert decision.is_accessible_for_free is True
        course.refresh_from_db()
        assert course.access_config == {"access_type": STAND_IN_GATED_ACCESS_TYPE}
        assert course.visibility == CourseVisibility.PUBLISHED

    def test_is_accessible_for_free_false_when_override_off(self, mock_site_context):
        course = CourseFactory(
            access_config={"access_type": STAND_IN_GATED_ACCESS_TYPE}
        )
        with override_settings(
            OVERRIDE_COURSE_ACCESS_TO_FREE=False,
        ):
            backend = get_course_access_backend()
            result = backend.is_accessible_for_free(course=course)

        assert result is False

    def test_get_access_badge_is_the_inner_backends_when_override_off(
        self, mock_site_context
    ):
        course = CourseFactory(
            access_config={"access_type": STAND_IN_GATED_ACCESS_TYPE}
        )
        with override_settings(
            OVERRIDE_COURSE_ACCESS_TO_FREE=False,
        ):
            backend = get_course_access_backend()
            badge = backend.get_access_badge(course=course)

        assert badge == STAND_IN_GATED_BADGE

    def test_unregistered_get_access_is_the_inner_backends_when_override_off(
        self, mock_site_context
    ):
        course = CourseFactory(
            access_config={"access_type": STAND_IN_GATED_ACCESS_TYPE}
        )
        with override_settings(
            OVERRIDE_COURSE_ACCESS_TO_FREE=False,
        ):
            decision = get_course_access_backend().get_access(
                user=UserFactory(), course=course
            )

        assert decision.cta_label == STAND_IN_GATED_CTA_LABEL
        assert decision.is_accessible_for_free is False

    def test_registered_learner_can_access_content_when_override_on(
        self, mock_site_context
    ):
        course = CourseFactory(
            access_config={"access_type": STAND_IN_GATED_ACCESS_TYPE}
        )
        user = UserFactory()
        LearnerCourseRegistrationFactory(
            learner__user=user, course=course, is_active=True
        )
        with override_settings(
            OVERRIDE_COURSE_ACCESS_TO_FREE=True,
        ):
            decision = get_course_access_backend().get_access(user=user, course=course)

        assert decision.cta_label == "Continue"
        assert decision.can_access_content is True


@pytest.mark.django_db
@pytest.mark.usefixtures("stand_in_gated_backend")
class TestVisibilityInterceptTakesPriorityOverAccessOverride:
    """Visibility intercepts (coming_soon/hidden) still short-circuit get_access
    when only the access override is on and the visibility override is off —
    the access override must not bypass an unregistered visitor's visibility gate.
    """

    def test_hidden_course_still_closed_when_only_access_override_on(
        self, mock_site_context
    ):
        course = CourseFactory(
            visibility=CourseVisibility.HIDDEN,
            access_config={"access_type": STAND_IN_GATED_ACCESS_TYPE},
        )
        with override_settings(
            OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=False,
            OVERRIDE_COURSE_ACCESS_TO_FREE=True,
        ):
            decision = get_course_access_backend().get_access(
                user=UserFactory(), course=course
            )

        assert decision.can_access_content is False
        assert decision.can_self_register is False
        assert decision.cta_label is None

    def test_coming_soon_course_still_intercepted_when_only_access_override_on(
        self, mock_site_context
    ):
        course = CourseFactory(
            visibility=CourseVisibility.COMING_SOON,
            access_config={"access_type": STAND_IN_GATED_ACCESS_TYPE},
        )
        with override_settings(
            OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=False,
            OVERRIDE_COURSE_ACCESS_TO_FREE=True,
        ):
            decision = get_course_access_backend().get_access(
                user=UserFactory(), course=course
            )

        assert decision.cta_label == "I'm interested"


@pytest.mark.django_db
class TestFreeOnlyBackendIgnoresTheAccessOverride:
    """Only the wrapper applies the access override, never the inner backend."""

    def test_unregistered_free_course_unaffected_when_override_on(
        self, mock_site_context
    ):
        course = CourseFactory(access_config={"access_type": "free"})
        with override_settings(OVERRIDE_COURSE_ACCESS_TO_FREE=True):
            decision = FreeOnlyCourseAccessBackend().get_access(
                user=UserFactory(), course=course
            )

        assert decision.cta_label == "Enrol for free"
        assert decision.can_self_register is True
        assert decision.enrolment_summary == "Free · open"

    def test_registered_free_course_unaffected_when_override_on(
        self, mock_site_context
    ):
        course = CourseFactory(access_config={"access_type": "free"})
        user = UserFactory()
        LearnerCourseRegistrationFactory(
            learner__user=user, course=course, is_active=True
        )
        with override_settings(OVERRIDE_COURSE_ACCESS_TO_FREE=True):
            decision = FreeOnlyCourseAccessBackend().get_access(
                user=user, course=course
            )

        assert decision.cta_label == "Continue"
        assert decision.can_access_content is True


@pytest.mark.django_db
@pytest.mark.usefixtures("stand_in_gated_backend")
class TestAccessTypeOnGatedCourse:
    def test_access_type_is_free_when_override_on(self, mock_site_context):
        course = CourseFactory(
            access_config={"access_type": STAND_IN_GATED_ACCESS_TYPE}
        )
        with override_settings(
            OVERRIDE_COURSE_ACCESS_TO_FREE=True,
        ):
            backend = get_course_access_backend()
            result = backend.get_access_type(course=course)

        assert result == "free"

    def test_access_type_is_the_inner_backends_when_override_off(
        self, mock_site_context
    ):
        course = CourseFactory(
            access_config={"access_type": STAND_IN_GATED_ACCESS_TYPE}
        )
        with override_settings(
            OVERRIDE_COURSE_ACCESS_TO_FREE=False,
        ):
            backend = get_course_access_backend()
            result = backend.get_access_type(course=course)

        assert result == STAND_IN_GATED_ACCESS_TYPE


@pytest.mark.django_db
class TestGetAccessVisibilityOverride:
    def test_coming_soon_get_access_delegates_to_inner_when_override_on(
        self, mock_site_context
    ):
        course = CourseFactory(
            visibility=CourseVisibility.COMING_SOON,
            access_config={"access_type": "free"},
        )
        with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True):
            decision = get_course_access_backend().get_access(
                user=UserFactory(), course=course
            )

        # The inner (free) backend's own decision, not the coming-soon intercept.
        assert decision.cta_label == "Enrol for free"
        assert decision.can_self_register is True

    def test_coming_soon_get_access_intercepted_when_override_off(
        self, mock_site_context
    ):
        course = CourseFactory(
            visibility=CourseVisibility.COMING_SOON,
            access_config={"access_type": "free"},
        )
        with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=False):
            decision = get_course_access_backend().get_access(
                user=UserFactory(), course=course
            )

        assert decision.cta_label == "I'm interested"

    def test_hidden_get_access_delegates_to_inner_when_override_on_and_writes_nothing(
        self, mock_site_context
    ):
        course = CourseFactory(
            visibility=CourseVisibility.HIDDEN,
            access_config={"access_type": "free"},
        )
        with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True):
            decision = get_course_access_backend().get_access(
                user=UserFactory(), course=course
            )

        assert decision.cta_label == "Enrol for free"
        assert decision.can_self_register is True
        course.refresh_from_db()
        assert course.visibility == CourseVisibility.HIDDEN
        assert course.access_config == {"access_type": "free"}

    def test_hidden_get_access_intercepted_when_override_off(self, mock_site_context):
        course = CourseFactory(
            visibility=CourseVisibility.HIDDEN,
            access_config={"access_type": "free"},
        )
        with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=False):
            decision = get_course_access_backend().get_access(
                user=UserFactory(), course=course
            )

        assert decision.can_access_content is False
        assert decision.can_self_register is False


@pytest.mark.django_db
class TestFilterVisibleVisibilityOverride:
    def test_hidden_course_included_for_anonymous_when_override_on(
        self, mock_site_context
    ):
        course = CourseFactory(visibility=CourseVisibility.HIDDEN)
        with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True):
            result = get_course_access_backend().filter_visible(
                user=AnonymousUser(), courses=Course.objects.all()
            )

        assert result.filter(pk=course.pk).exists()
