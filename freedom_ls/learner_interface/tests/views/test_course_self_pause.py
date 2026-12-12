"""A learner pausing a course from its detail page."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import cast

import pytest
import time_machine

from django.contrib.messages import get_messages
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.factories import (
    CourseDeadlineConfigFactory,
    CoursePauseFactory,
    OrganisationDeadlineConfigFactory,
    SiteDeadlineConfigFactory,
)
from freedom_ls.deadlines.models import CoursePause
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.tests.helpers import register_user_for_course
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory

NOW = datetime(2026, 9, 1, 10, 0, tzinfo=UTC)


def _allow_pausing(max_pauses: int = 3) -> None:
    SiteDeadlineConfigFactory(learners_may_pause="on", max_pauses=max_pauses)


def _course() -> Course:
    course = CourseFactory()
    course.items.create(child=TopicFactory(), order=0)
    return cast(Course, course)


def _learner(course: Course, **record_fields: object) -> tuple[User, Client]:
    user = UserFactory()
    course_progress_record(course, user, **record_fields)
    client = Client()
    client.force_login(user)
    return cast(User, user), client


def _detail(course: Course) -> str:
    return reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )


def _pause_url(course: Course) -> str:
    return reverse(
        "learner_interface:course_pause", kwargs={"course_slug": course.slug}
    )


HTMX = {"HX-Request": "true"}


@pytest.mark.django_db
class TestCourseDetailControl:
    def test_shows_the_control_when_the_learner_may_pause(self, mock_site_context):
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        html = client.get(_detail(course)).content.decode()

        assert "Pause course" in html
        assert 'id="course-pause-control"' in html

    def test_at_the_limit_shows_the_count_copy_and_no_button(self, mock_site_context):
        _allow_pausing(max_pauses=3)
        course = _course()
        _, client = _learner(course)
        record = CourseProgress.objects.get(course=course)
        for _ in range(3):
            CoursePauseFactory(
                course_progress=record,
                started_at=datetime(2026, 1, 1, tzinfo=UTC),
                ended_at=datetime(2026, 1, 5, tzinfo=UTC),
            )

        html = client.get(_detail(course)).content.decode()

        assert "You have used all 3 of your pauses." in html
        assert "Pause course" not in html

    def test_with_one_pause_allowed_shows_the_only_pause_copy(self, mock_site_context):
        _allow_pausing(max_pauses=1)
        course = _course()
        _, client = _learner(course)
        CoursePauseFactory(
            course_progress=CourseProgress.objects.get(course=course),
            started_at=datetime(2026, 1, 1, tzinfo=UTC),
            ended_at=datetime(2026, 1, 5, tzinfo=UTC),
        )

        html = client.get(_detail(course)).content.decode()

        assert "You have used your only pause." in html

    @pytest.mark.parametrize(
        "config",
        [
            {"learners_may_pause": "off", "max_pauses": 3},
            {"learners_may_pause": "on", "max_pauses": 0},
        ],
    )
    def test_shows_nothing_when_self_pause_is_not_enabled(
        self, mock_site_context, config
    ):
        SiteDeadlineConfigFactory(**config)
        course = _course()
        _, client = _learner(course)

        html = client.get(_detail(course)).content.decode()

        assert "Pause course" not in html
        assert "course-pause-control" not in html

    def test_shows_nothing_with_the_default_policy(self, mock_site_context):
        course = _course()
        _, client = _learner(course)

        html = client.get(_detail(course)).content.decode()

        assert "course-pause-control" not in html

    def test_shows_nothing_for_a_paused_course(self, mock_site_context):
        _allow_pausing()
        course = _course()
        _, client = _learner(course)
        CoursePauseFactory(course_progress=CourseProgress.objects.get(course=course))

        html = client.get(_detail(course)).content.decode()

        assert "course-pause-control" not in html

    @time_machine.travel(NOW, tick=False)
    def test_shows_nothing_once_access_has_ended(self, mock_site_context):
        _allow_pausing()
        course = CourseFactory(time_limit_days=30)
        course.items.create(child=TopicFactory(), order=0)
        CourseDeadlineConfigFactory(course=course, end_course_access="on")
        _, client = _learner(course, created_at=datetime(2026, 3, 1, 10, 0, tzinfo=UTC))

        html = client.get(_detail(course)).content.decode()

        assert "course-pause-control" not in html

    def test_shows_nothing_for_a_complete_course(self, mock_site_context):
        _allow_pausing()
        course = _course()
        _, client = _learner(course, completed_time=NOW)

        html = client.get(_detail(course)).content.decode()

        assert "course-pause-control" not in html

    def test_shows_nothing_to_an_anonymous_visitor(self, mock_site_context):
        _allow_pausing()
        course = _course()

        html = Client().get(_detail(course)).content.decode()

        assert "course-pause-control" not in html

    def test_shows_nothing_to_an_unregistered_user(self, mock_site_context):
        _allow_pausing()
        course = _course()
        client = Client()
        client.force_login(UserFactory())

        html = client.get(_detail(course)).content.decode()

        assert "course-pause-control" not in html

    def test_a_learner_who_has_not_started_sees_the_control_and_can_pause(
        self, mock_site_context
    ):
        _allow_pausing()
        course = _course()
        _, client = _learner(course, started_at=None)

        html = client.get(_detail(course)).content.decode()
        response = client.post(_pause_url(course), {"reason": "Holiday"})

        assert "Pause course" in html
        assert response.status_code == 302
        assert CoursePause._base_manager.count() == 1

    def test_a_registered_learner_with_no_record_gets_one_and_can_pause(
        self, mock_site_context
    ):
        _allow_pausing()
        course = _course()
        user = register_user_for_course(course)
        client = Client()
        client.force_login(user)
        assert not CourseProgress._base_manager.filter(course=course).exists()

        html = client.get(_detail(course)).content.decode()

        assert CourseProgress._base_manager.filter(course=course).count() == 1
        assert "Start course" in html
        assert "Pause course" in html
        assert client.post(_pause_url(course), {"reason": "Holiday"}).status_code == 302


@pytest.mark.django_db
class TestCoursePauseGet:
    def test_with_htmx_serves_the_form(self, mock_site_context):
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        response = client.get(_pause_url(course), headers=HTMX)

        assert response.status_code == 200
        assert 'name="reason"' in response.content.decode()

    def test_cancel_serves_the_control(self, mock_site_context):
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        html = client.get(
            _pause_url(course) + "?cancel=1", headers=HTMX
        ).content.decode()

        assert "Pause course" in html
        assert 'name="reason"' not in html

    def test_serves_the_control_when_the_learner_may_not_pause(self, mock_site_context):
        course = _course()
        _, client = _learner(course)

        html = client.get(_pause_url(course), headers=HTMX).content.decode()

        assert 'name="reason"' not in html
        assert 'id="course-pause-control"' in html

    def test_without_htmx_redirects_to_course_detail(self, mock_site_context):
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        response = client.get(_pause_url(course))

        assert (response.status_code, response["Location"]) == (302, _detail(course))


@pytest.mark.django_db
class TestCoursePausePost:
    def test_with_htmx_pauses_and_redirects_with_a_toast(self, mock_site_context):
        _allow_pausing()
        course = _course()
        user, client = _learner(course)

        response = client.post(_pause_url(course), {"reason": "Holiday"}, headers=HTMX)

        pause = CoursePause._base_manager.get()
        assert (response.status_code, response["HX-Redirect"]) == (204, _detail(course))
        assert (pause.reason, pause.started_by) == ("Holiday", user)
        assert [str(m) for m in get_messages(response.wsgi_request)] == [
            "You paused this course."
        ]

    def test_without_htmx_redirects_plainly(self, mock_site_context):
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        response = client.post(_pause_url(course), {"reason": "Holiday"})

        assert (response.status_code, response["Location"]) == (302, _detail(course))

    def test_a_whitespace_reason_is_a_field_error_and_keeps_the_input(
        self, mock_site_context
    ):
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        response = client.post(_pause_url(course), {"reason": "   "}, headers=HTMX)

        html = response.content.decode()
        assert response.status_code == 422
        assert 'id="reason-error"' in html
        assert "Give a reason." in html
        assert CoursePause._base_manager.count() == 0

    def test_a_service_refusal_is_an_error_callout_that_keeps_the_input(
        self, mock_site_context
    ):
        _allow_pausing()
        course = _course()
        _, client = _learner(course, completed_time=NOW)

        response = client.post(_pause_url(course), {"reason": "Holiday"}, headers=HTMX)

        html = response.content.decode()
        assert response.status_code == 422
        assert "This course is complete." in html
        assert 'role="alert"' in html
        assert ">Holiday</textarea>" in html

    def test_a_second_post_while_paused_is_refused_and_leaves_one_pause(
        self, mock_site_context
    ):
        _allow_pausing()
        course = _course()
        _, client = _learner(course)
        client.post(_pause_url(course), {"reason": "Holiday"}, headers=HTMX)

        response = client.post(_pause_url(course), {"reason": "Again"}, headers=HTMX)

        assert response.status_code == 422
        assert "This course is already paused." in response.content.decode()
        assert CoursePause._base_manager.count() == 1

    def test_the_default_policy_refuses_the_post(self, mock_site_context):
        course = _course()
        _, client = _learner(course)

        response = client.post(_pause_url(course), {"reason": "Holiday"}, headers=HTMX)

        assert response.status_code == 422
        assert (
            "pause this course yourself. Ask your educator."
            in response.content.decode()
        )

    def test_anonymous_is_sent_to_login(self, mock_site_context):
        course = _course()

        response = Client().post(_pause_url(course), {"reason": "Holiday"})

        assert response.status_code == 302
        assert "login" in response["Location"]

    def test_a_user_with_no_registration_gets_404(self, mock_site_context):
        _allow_pausing()
        course = _course()
        client = Client()
        client.force_login(UserFactory())

        response = client.post(_pause_url(course), {"reason": "Holiday"})

        assert response.status_code == 404

    def test_the_record_paused_is_the_requesting_users(self, mock_site_context):
        _allow_pausing()
        course = _course()
        user, client = _learner(course)
        other, _ = _learner(course)

        client.post(_pause_url(course), {"reason": "Holiday"})

        pause = CoursePause._base_manager.get()
        assert pause.course_progress.learner.user == user
        assert pause.course_progress.learner.user != other


@pytest.mark.django_db
def test_two_organisations_follow_their_own_policy(mock_site_context):
    allowing, refusing = OrganisationFactory(), OrganisationFactory()
    OrganisationDeadlineConfigFactory(
        organisation=allowing, learners_may_pause="on", max_pauses=2
    )
    OrganisationDeadlineConfigFactory(
        organisation=refusing, learners_may_pause="off", max_pauses=2
    )
    clients = {}
    courses = {}
    for name, organisation in (("allowing", allowing), ("refusing", refusing)):
        course = _course()
        learner = LearnerFactory(organisation=organisation)
        LearnerCourseRegistrationFactory(learner=learner, course=course, is_active=True)
        client = Client()
        client.force_login(learner.user)
        clients[name], courses[name] = client, course

    allowed_html = (
        clients["allowing"].get(_detail(courses["allowing"])).content.decode()
    )
    refused_html = (
        clients["refusing"].get(_detail(courses["refusing"])).content.decode()
    )
    allowed_post = clients["allowing"].post(
        _pause_url(courses["allowing"]), {"reason": "Holiday"}, headers=HTMX
    )
    refused_post = clients["refusing"].post(
        _pause_url(courses["refusing"]), {"reason": "Holiday"}, headers=HTMX
    )

    assert "Pause course" in allowed_html
    assert "course-pause-control" not in refused_html
    assert (allowed_post.status_code, refused_post.status_code) == (204, 422)
