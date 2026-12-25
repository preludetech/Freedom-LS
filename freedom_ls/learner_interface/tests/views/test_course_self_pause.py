"""A learner pausing and resuming a course from the course player.

Course detail holds the course's details and its CTA only, so none of this shows there."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import cast

import lxml.html
import pytest
import time_machine

from django.contrib import messages
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages import get_messages
from django.contrib.sites.models import Site
from django.core.exceptions import NON_FIELD_ERRORS
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.course_access.backends import (
    CourseAccessDecision,
    FreeOnlyCourseAccessBackend,
)
from freedom_ls.deadlines.actions import DeadlineActionCode
from freedom_ls.deadlines.factories import (
    CoursePauseFactory,
    OrganisationDeadlineConfigFactory,
    SiteDeadlineConfigFactory,
)
from freedom_ls.deadlines.models import CoursePause
from freedom_ls.deadlines.self_pause import used_up_message
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.tests.helpers import register_user_for_course
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory

NOW = datetime(2026, 9, 1, 10, 0, tzinfo=UTC)


def _allow_pausing(max_pauses: int = 3, max_pause_days: int = 0) -> None:
    SiteDeadlineConfigFactory(
        learners_may_pause="on", max_pauses=max_pauses, max_pause_days=max_pause_days
    )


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


def _home(course: Course) -> str:
    return reverse("learner_interface:course_home", kwargs={"course_slug": course.slug})


def _item(course: Course) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )


def _pause_url(course: Course) -> str:
    return reverse(
        "learner_interface:course_pause", kwargs={"course_slug": course.slug}
    )


def _resume_url(course: Course) -> str:
    return reverse(
        "learner_interface:course_resume", kwargs={"course_slug": course.slug}
    )


HTMX = {"HX-Request": "true"}


class ContentWithheldBackend(FreeOnlyCourseAccessBackend):
    """The free backend with content withdrawn from everyone, as a downstream
    subscription backend would do for a lapsed learner."""

    def get_access(
        self, *, user: User | AnonymousUser, course: Course
    ) -> CourseAccessDecision:
        return replace(
            super().get_access(user=user, course=course), can_access_content=False
        )


WITHHELD = override_settings(COURSE_ACCESS_BACKEND=f"{__name__}.ContentWithheldBackend")


CONTROLS = ("course-pause-link", "course-resume-error", "course-pause-form")


def _assert_no_pause_controls(html: str) -> None:
    for control in CONTROLS:
        assert control not in html, control


@pytest.mark.django_db
class TestCourseDetailHasNoControls:
    @pytest.mark.parametrize("state", ["fresh", "own_pause", "staff_pause", "used_up"])
    def test_course_detail_never_shows_a_pause_or_resume_control(
        self, mock_site_context: Site, state: str
    ) -> None:
        _allow_pausing(max_pauses=1)
        course = _course()
        user, client = _learner(course)
        record = CourseProgress.objects.get(course=course)
        if state == "own_pause":
            CoursePauseFactory(course_progress=record, started_by=user)
        elif state == "staff_pause":
            CoursePauseFactory(course_progress=record, started_by=UserFactory())
        elif state == "used_up":
            CoursePauseFactory(
                course_progress=record,
                started_at=datetime(2026, 1, 1, tzinfo=UTC),
                ended_at=datetime(2026, 1, 5, tzinfo=UTC),
            )

        html = client.get(_detail(course)).content.decode()

        _assert_no_pause_controls(html)
        assert 'data-testid="pause-refusal"' not in html

    def test_course_detail_creates_no_record(self, mock_site_context: Site) -> None:
        _allow_pausing()
        course = _course()
        user = register_user_for_course(course)
        CourseProgress._base_manager.filter(course=course).delete()
        client = Client()
        client.force_login(user)

        client.get(_detail(course))

        assert not CourseProgress._base_manager.filter(course=course).exists()


@pytest.mark.django_db
class TestPlayerPauseLink:
    def test_shows_the_link_at_the_bottom_of_the_outline(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        html = client.get(_item(course)).content.decode()

        [link] = lxml.html.fromstring(html).cssselect("#course-pause-link a")
        assert link.get("href").startswith(_pause_url(course) + "?next=")
        assert html.index('id="course-pause-link"') > html.index(
            'id="course-toc-region"'
        )

    def test_at_the_limit_shows_the_count_copy_and_no_link(
        self, mock_site_context: Site
    ) -> None:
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

        response = client.get(_item(course))

        html = response.content.decode()
        assert response.context["self_pause"].refusal == used_up_message(3)
        assert 'data-testid="pause-refusal"' in html
        assert not lxml.html.fromstring(html).cssselect("#course-pause-link a")

    def test_with_one_pause_allowed_shows_the_only_pause_copy(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing(max_pauses=1)
        course = _course()
        _, client = _learner(course)
        CoursePauseFactory(
            course_progress=CourseProgress.objects.get(course=course),
            started_at=datetime(2026, 1, 1, tzinfo=UTC),
            ended_at=datetime(2026, 1, 5, tzinfo=UTC),
        )

        response = client.get(_item(course))

        assert response.context["self_pause"].refusal == used_up_message(1)
        assert 'data-testid="pause-refusal"' in response.content.decode()

    @pytest.mark.parametrize(
        "config",
        [
            {"learners_may_pause": "off", "max_pauses": 3},
            {"learners_may_pause": "on", "max_pauses": 0},
        ],
    )
    def test_shows_nothing_when_self_pause_is_not_enabled(
        self, mock_site_context: Site, config: dict[str, object]
    ) -> None:
        SiteDeadlineConfigFactory(**config)
        course = _course()
        _, client = _learner(course)

        html = client.get(_item(course)).content.decode()

        _assert_no_pause_controls(html)

    def test_shows_nothing_with_the_default_policy(
        self, mock_site_context: Site
    ) -> None:
        course = _course()
        _, client = _learner(course)

        html = client.get(_item(course)).content.decode()

        _assert_no_pause_controls(html)

    def test_shows_nothing_for_a_complete_course(self, mock_site_context: Site) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course, completed_time=NOW)

        html = client.get(_item(course)).content.decode()

        _assert_no_pause_controls(html)

    def test_a_learner_who_has_not_started_sees_the_link_and_can_pause(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course, started_at=None)

        html = client.get(_pause_url(course)).content.decode()
        response = client.post(_pause_url(course), {"reason": "Holiday"})

        assert 'name="reason"' in html
        assert response.status_code == 302
        assert CoursePause._base_manager.count() == 1

    def test_a_registered_learner_with_no_record_gets_one_and_can_pause(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        user = register_user_for_course(course)
        CourseProgress._base_manager.filter(course=course).delete()
        client = Client()
        client.force_login(user)

        response = client.post(_pause_url(course), {"reason": "Holiday"})

        assert CourseProgress._base_manager.filter(course=course).count() == 1
        assert response.status_code == 302
        assert CoursePause._base_manager.count() == 1


@pytest.mark.django_db
class TestCoursePauseGet:
    def test_serves_the_pause_page_with_the_outline(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        response = client.get(_pause_url(course))

        html = response.content.decode()
        assert response.status_code == 200
        assert "learner_interface/course_pause.html" in [
            t.name for t in response.templates
        ]
        assert 'id="course-toc-region"' in html
        assert 'name="reason"' in html

    def test_cancel_links_back_to_a_same_site_next(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        html = client.get(
            _pause_url(course) + f"?next={_item(course)}"
        ).content.decode()

        assert _cancel_href(html) == _item(course)

    def test_cancel_ignores_an_off_site_next(self, mock_site_context: Site) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        html = client.get(
            _pause_url(course) + "?next=https://example.com/"
        ).content.decode()

        assert 'href="https://example.com/"' not in html
        assert 'value="https://example.com/"' not in html
        assert _cancel_href(html) == _home(course)

    def test_redirects_to_the_course_home_when_the_learner_may_not_pause(
        self, mock_site_context: Site
    ) -> None:
        course = _course()
        _, client = _learner(course)

        response = client.get(_pause_url(course))

        assert (response.status_code, response["Location"]) == (302, _home(course))


@pytest.mark.django_db
class TestCoursePausePost:
    def test_with_htmx_pauses_and_redirects_with_a_toast(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        user, client = _learner(course)

        response = client.post(_pause_url(course), {"reason": "Holiday"}, headers=HTMX)

        pause = CoursePause._base_manager.get()
        assert (response.status_code, response["HX-Redirect"]) == (204, _home(course))
        assert (pause.reason, pause.started_by) == ("Holiday", user)
        assert [m.level for m in get_messages(response.wsgi_request)] == [
            messages.SUCCESS
        ]

    def test_without_htmx_redirects_plainly(self, mock_site_context: Site) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        response = client.post(_pause_url(course), {"reason": "Holiday"})

        assert (response.status_code, response["Location"]) == (302, _home(course))

    def test_a_whitespace_reason_is_a_field_error_and_keeps_the_input(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        response = client.post(_pause_url(course), {"reason": "   "}, headers=HTMX)

        html = response.content.decode()
        assert response.status_code == 422
        assert 'id="reason-error"' in html
        assert response.context["form"].has_error("reason", code="required")
        assert CoursePause._base_manager.count() == 0

    def test_a_service_refusal_is_an_error_callout_that_keeps_the_input(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course, completed_time=NOW)

        response = client.post(_pause_url(course), {"reason": "Holiday"}, headers=HTMX)

        html = response.content.decode()
        assert response.status_code == 422
        assert response.context["form"].has_error(
            NON_FIELD_ERRORS, code=DeadlineActionCode.COMPLETE
        )
        assert 'role="alert"' in html
        assert ">Holiday</textarea>" in html

    def test_a_second_post_while_paused_is_refused_and_leaves_one_pause(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course)
        client.post(_pause_url(course), {"reason": "Holiday"}, headers=HTMX)

        response = client.post(_pause_url(course), {"reason": "Again"}, headers=HTMX)

        assert response.status_code == 422
        assert response.context["form"].has_error(
            NON_FIELD_ERRORS, code=DeadlineActionCode.ALREADY_PAUSED
        )
        assert CoursePause._base_manager.count() == 1

    def test_the_default_policy_refuses_the_post(self, mock_site_context: Site) -> None:
        course = _course()
        _, client = _learner(course)

        response = client.post(_pause_url(course), {"reason": "Holiday"}, headers=HTMX)

        assert response.status_code == 422
        assert response.context["form"].has_error(
            NON_FIELD_ERRORS, code=DeadlineActionCode.NOT_ENABLED
        )

    def test_anonymous_is_sent_to_login(self, mock_site_context: Site) -> None:
        course = _course()

        response = Client().post(_pause_url(course), {"reason": "Holiday"})

        assert response.status_code == 302
        assert "login" in response["Location"]

    def test_a_user_with_no_registration_gets_404(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        client = Client()
        client.force_login(UserFactory())

        response = client.post(_pause_url(course), {"reason": "Holiday"})

        assert response.status_code == 404

    def test_a_retired_course_gets_404_and_is_not_paused(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course)
        Course.objects.filter(pk=course.pk).update(retired_at=timezone.now())

        response = client.post(_pause_url(course), {"reason": "Holiday"})

        assert response.status_code == 404
        assert not CoursePause._base_manager.exists()

    def test_the_record_paused_is_the_requesting_users(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        user, client = _learner(course)
        other, _ = _learner(course)

        client.post(_pause_url(course), {"reason": "Holiday"})

        pause = CoursePause._base_manager.get()
        assert pause.course_progress.learner.user == user
        assert pause.course_progress.learner.user != other


@pytest.mark.django_db
class TestPauseFormLimits:
    @time_machine.travel(NOW, tick=False)
    def test_shows_the_pauses_left_and_the_maximum_length(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing(max_pauses=3, max_pause_days=30)
        course = _course()
        _, client = _learner(course)
        CoursePauseFactory(
            course_progress=CourseProgress.objects.get(course=course),
            started_at=datetime(2026, 1, 1, tzinfo=UTC),
            ended_at=datetime(2026, 1, 5, tzinfo=UTC),
        )

        html = client.get(_pause_url(course)).content.decode()

        assert "2 of 3" in _testid_text(html, "pauses-left")
        assert "30 days" in _testid_text(html, "pause-max-length")

    def test_shows_only_the_count_without_a_maximum_length(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing(max_pauses=3)
        course = _course()
        _, client = _learner(course)

        html = client.get(_pause_url(course)).content.decode()

        assert "3 of 3" in _testid_text(html, "pauses-left")
        assert 'data-testid="pause-max-length"' not in html
        assert 'data-resumes="manually"' in html

    @time_machine.travel(NOW, tick=False)
    def test_the_date_input_is_bounded_and_explains_the_blank_date(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing(max_pause_days=30)
        course = _course()
        _, client = _learner(course)

        html = client.get(_pause_url(course)).content.decode()

        assert 'name="planned_resume_on"' in html
        assert 'min="2026-09-02"' in html
        assert 'max="2026-10-01"' in html
        assert 'data-resumes="on-date"' in html
        assert "1 Oct 2026" in html

    @time_machine.travel(NOW, tick=False)
    def test_a_blank_date_pauses_until_the_latest_date(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing(max_pause_days=30)
        course = _course()
        _, client = _learner(course)

        client.post(_pause_url(course), {"reason": "Holiday"}, headers=HTMX)

        assert CoursePause._base_manager.get().planned_resume_on == date(2026, 10, 1)

    @time_machine.travel(NOW, tick=False)
    def test_a_late_date_is_refused_keeping_the_input_and_refreshing_the_limits(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing(max_pauses=3, max_pause_days=30)
        course = _course()
        _, client = _learner(course)
        record = CourseProgress.objects.get(course=course)

        client.get(_pause_url(course))
        CoursePauseFactory(
            course_progress=record,
            started_at=datetime(2026, 1, 1, tzinfo=UTC),
            ended_at=datetime(2026, 1, 5, tzinfo=UTC),
        )
        response = client.post(
            _pause_url(course),
            {"reason": "Holiday", "planned_resume_on": "2026-10-02"},
            headers=HTMX,
        )

        html = response.content.decode()
        assert response.status_code == 422
        assert response.context["form"].has_error(
            NON_FIELD_ERRORS, code=DeadlineActionCode.RESUME_DATE_TOO_LATE
        )
        assert "1 Oct 2026" in response.context["form"].non_field_errors()[0]
        assert 'role="alert"' in html
        assert ">Holiday</textarea>" in html
        assert 'value="2026-10-02"' in html
        assert "2 of 3" in _testid_text(html, "pauses-left")


def _testid_text(html: str, testid: str) -> str:
    [node] = lxml.html.fromstring(html).cssselect(f'[data-testid="{testid}"]')
    return " ".join(node.text_content().split())


def _cancel_href(html: str) -> str:
    [link] = lxml.html.fromstring(html).cssselect('[data-testid="pause-cancel"]')
    return str(link.get("href"))


def _paused_by(course: Course, *, own: bool, **pause_fields: object) -> Client:
    """A learner on `course` with an open pause: their own, or one staff started."""
    user, client = _learner(course)
    CoursePauseFactory(
        course_progress=CourseProgress.objects.get(course=course),
        started_by=user if own else UserFactory(),
        reason="private reason",
        **pause_fields,
    )
    return client


def _text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


@pytest.mark.django_db
class TestPausedPanel:
    def test_the_own_pause_panel_offers_resume_and_hides_the_reason(
        self, mock_site_context: Site
    ) -> None:
        course = _course()
        client = _paused_by(course, own=True)

        html = client.get(_item(course)).content.decode()

        assert 'data-testid="course-paused-panel"' in html
        assert 'data-testid="paused-by-educator"' not in html
        assert f'hx-post="{_resume_url(course)}"' in html
        assert 'id="course-resume-error"' in html
        assert "private reason" not in html
        assert 'id="course-pause-link"' not in html

    def test_the_own_pause_panel_names_the_planned_resume_date(
        self, mock_site_context: Site
    ) -> None:
        course = _course()
        client = _paused_by(course, own=True, planned_resume_on=date(2099, 1, 5))

        text = _text(client.get(_item(course)).content.decode())

        assert "5 Jan 2099" in text

    def test_a_staff_pause_panel_has_no_button_and_hides_the_reason(
        self, mock_site_context: Site
    ) -> None:
        course = _course()
        client = _paused_by(course, own=False)

        html = client.get(_item(course)).content.decode()

        assert 'data-testid="paused-by-educator"' in html
        assert f'hx-post="{_resume_url(course)}"' not in html
        assert "course-resume-error" not in html
        assert "private reason" not in html


@pytest.mark.django_db
class TestCourseResume:
    def test_with_htmx_ends_the_pause_and_toasts_the_days_moved(
        self, mock_site_context: Site
    ) -> None:
        course = _course()
        client = _paused_by(
            course, own=True, started_at=timezone.now() - timedelta(days=2, hours=1)
        )

        response = client.post(_resume_url(course), headers=HTMX)

        pause = CoursePause._base_manager.get()
        assert (response.status_code, response["HX-Redirect"]) == (204, _home(course))
        assert pause.ended_at is not None
        [toast] = get_messages(response.wsgi_request)
        assert toast.level == messages.SUCCESS
        assert "3 days" in str(toast)

    def test_a_staff_pause_is_refused_with_the_refusal_as_the_body(
        self, mock_site_context: Site
    ) -> None:
        course = _course()
        client = _paused_by(course, own=False)

        response = client.post(_resume_url(course), headers=HTMX)

        assert response.status_code == 422
        assert CoursePause._base_manager.get().ended_at is None

    def test_nothing_paused_redirects_and_queues_no_message(
        self, mock_site_context: Site
    ) -> None:
        course = _course()
        _, client = _learner(course)

        response = client.post(_resume_url(course), headers=HTMX)

        assert (response.status_code, response["HX-Redirect"]) == (204, _home(course))
        assert list(get_messages(response.wsgi_request)) == []

    def test_get_is_not_allowed(self, mock_site_context: Site) -> None:
        course = _course()
        _, client = _learner(course)

        assert client.get(_resume_url(course)).status_code == 405

    def test_anonymous_is_sent_to_login(self, mock_site_context: Site) -> None:
        course = _course()

        response = Client().post(_resume_url(course))

        assert response.status_code == 302
        assert "login" in response["Location"]

    def test_a_user_with_no_registration_gets_404(
        self, mock_site_context: Site
    ) -> None:
        course = _course()
        client = Client()
        client.force_login(UserFactory())

        assert client.post(_resume_url(course)).status_code == 404

    def test_a_retired_course_gets_404_and_stays_paused(
        self, mock_site_context: Site
    ) -> None:
        course = _course()
        client = _paused_by(course, own=True)
        Course.objects.filter(pk=course.pk).update(retired_at=timezone.now())

        assert client.post(_resume_url(course), headers=HTMX).status_code == 404
        assert CoursePause._base_manager.get().ended_at is None


@pytest.mark.django_db
def test_two_organisations_follow_their_own_policy(mock_site_context: Site) -> None:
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

    allowed_html = clients["allowing"].get(_item(courses["allowing"])).content.decode()
    refused_html = clients["refusing"].get(_item(courses["refusing"])).content.decode()
    allowed_post = clients["allowing"].post(
        _pause_url(courses["allowing"]), {"reason": "Holiday"}, headers=HTMX
    )
    refused_post = clients["refusing"].post(
        _pause_url(courses["refusing"]), {"reason": "Holiday"}, headers=HTMX
    )

    assert 'id="course-pause-link"' in allowed_html
    assert 'id="course-pause-link"' not in refused_html
    assert (allowed_post.status_code, refused_post.status_code) == (204, 422)


@pytest.mark.django_db
class TestContentWithheld:
    @WITHHELD
    def test_the_pause_page_sends_the_learner_to_course_detail(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        response = client.get(_pause_url(course))

        assert (response.status_code, response["Location"]) == (302, _detail(course))

    @WITHHELD
    def test_a_pause_post_redirects_to_course_detail_and_writes_nothing(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        _, client = _learner(course)

        response = client.post(_pause_url(course), {"reason": "Holiday"}, headers=HTMX)

        assert (response.status_code, response["HX-Redirect"]) == (204, _detail(course))
        assert not CoursePause._base_manager.exists()

    @WITHHELD
    def test_a_registered_learner_with_no_record_gets_none(
        self, mock_site_context: Site
    ) -> None:
        _allow_pausing()
        course = _course()
        user = register_user_for_course(course)
        client = Client()
        client.force_login(user)

        client.get(_pause_url(course))

        assert not CourseProgress._base_manager.filter(course=course).exists()

    @WITHHELD
    def test_a_resume_post_with_nothing_paused_redirects_to_course_detail(
        self, mock_site_context: Site
    ) -> None:
        course = _course()
        _, client = _learner(course)

        response = client.post(_resume_url(course), headers=HTMX)

        assert (response.status_code, response["HX-Redirect"]) == (204, _detail(course))
