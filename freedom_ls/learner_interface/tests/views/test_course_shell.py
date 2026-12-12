"""The course layout renders course player pages in the panel framework's shell."""

from __future__ import annotations

import datetime

import lxml.html
import pytest
import time_machine

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.factories import CourseDeadlineConfigFactory
from freedom_ls.deadlines.models import AfterAccessEnded
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.learner_interface.tests.helpers import form_attempt
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.tests.shell_page import assert_renders_one_shell

REGISTERED_AT = datetime.datetime(2026, 3, 1, 10, 0, tzinfo=datetime.UTC)
AFTER_END = datetime.datetime(2026, 9, 1, 10, 0, tzinfo=datetime.UTC)

_PENDING_COURSE_COMPLETED = {"name": "course_completed", "params": {}}


@pytest.fixture
def course_and_learner(mock_site_context: object) -> tuple[Course, User]:
    course: Course = CourseFactory(slug="shell-course")
    course.items.create(child=TopicFactory(slug="shell-topic"), order=0)
    user: User = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    return course, user


def _topic_url(course: Course) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )


@pytest.mark.django_db
def test_a_course_topic_page_renders_one_shell(
    course_and_learner: tuple[Course, User],
) -> None:
    course, user = course_and_learner
    client = Client()
    client.force_login(user)

    html = client.get(_topic_url(course)).content.decode()

    assert_renders_one_shell(html)


@pytest.mark.django_db
def test_a_course_topic_page_names_the_outline_and_its_toggle(
    course_and_learner: tuple[Course, User],
) -> None:
    course, user = course_and_learner
    client = Client()
    client.force_login(user)

    page = lxml.html.fromstring(client.get(_topic_url(course)).content.decode())

    wrapper = page.cssselect('[data-storage-key="sidebar-course-toc"]')
    assert len(wrapper) == 1
    assert wrapper[0].get("data-mobile-only") is None
    assert len(page.cssselect('dialog[aria-label="Course outline"]')) == 1
    assert len(page.cssselect('button[aria-label="Open course outline"]')) == 1


@pytest.mark.django_db
def test_a_course_topic_page_keeps_the_page_on_a_403_or_404(
    course_and_learner: tuple[Course, User],
) -> None:
    """The shell wrapper carries data-htmx-no-reload, so a learner's request
    that gets a plain 403 or 404 does not reload the page and lose a half-filled
    form."""
    course, user = course_and_learner
    client = Client()
    client.force_login(user)

    page = lxml.html.fromstring(client.get(_topic_url(course)).content.decode())

    wrapper = page.cssselect('[data-storage-key="sidebar-course-toc"]')
    assert [element.get("data-htmx-no-reload") for element in wrapper] == [""]


@pytest.mark.django_db
@time_machine.travel(AFTER_END, tick=False)
def test_a_page_with_no_outline_is_mobile_only_and_has_no_toggle(
    mock_site_context: object,
) -> None:
    course: Course = CourseFactory(time_limit_days=30)
    form = FormFactory()
    course.items.create(child=form, order=0)
    CourseDeadlineConfigFactory(
        course=course,
        end_course_access="on",
        after_access_ended=AfterAccessEnded.NOTHING,
    )
    user: User = UserFactory()
    course_progress_record(course, user, created_at=REGISTERED_AT)
    form_attempt(course, user, form, completed_time=REGISTERED_AT)
    client = Client()
    client.force_login(user)

    response = client.get(
        reverse(
            "learner_interface:course_form_complete",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    page = lxml.html.fromstring(response.content.decode())
    assert response.context["hide_outline_panel"] is True
    wrapper = page.cssselect('[data-storage-key="sidebar-course-toc"]')
    assert [element.get("data-mobile-only") for element in wrapper] == ["true"]
    assert not page.cssselect('button[aria-label="Open course outline"]')


@pytest.mark.django_db
def test_a_recorded_event_renders_once_inside_interface_main_on_an_htmx_request(
    course_and_learner: tuple[Course, User], settings: object
) -> None:
    course, user = course_and_learner
    client = Client()
    client.force_login(user)
    settings.GOOGLE_ANALYTICS_MEASUREMENT_ID = "G-TEST"
    session = client.session
    session["google_analytics_events"] = [_PENDING_COURSE_COMPLETED]
    session.save()

    response = client.get(
        _topic_url(course),
        HTTP_HX_REQUEST="true",
        HTTP_HX_BOOSTED="true",
        HTTP_HX_TARGET="interface-main",
    )

    page = lxml.html.fromstring(response.content.decode())
    inside = [
        script
        for script in page.cssselect("#interface-main script")
        if "course_completed" in (script.text or "")
    ]
    assert len(inside) == 1
    assert response.content.decode().count("course_completed") == 1
