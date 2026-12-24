"""The pause and resume actions: educator_interface/panels/learner/deadline_actions.py."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import lxml.html
import pytest
import time_machine
from panel_framework.context import PanelContext

from django.test import Client, RequestFactory
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import REASON_LENGTH, AuditLogEntry
from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.deadlines.factories import (
    CoursePauseFactory,
    DeadlineExtensionFactory,
    LearnerDeadlineOverrideFactory,
)
from freedom_ls.deadlines.forms import DAYS_RANGE_MESSAGE
from freedom_ls.deadlines.models import (
    CoursePause,
    DeadlineExtension,
    DeadlineKind,
    ExtensionTarget,
    LearnerDeadlineOverride,
)
from freedom_ls.deadlines.resolver import (
    CourseDeadlines,
    DeadlineLayer,
    DeadlineSource,
    DeadlineValue,
    ResolvedDeadline,
    course_deadlines,
)
from freedom_ls.educator_interface.events import LEARNER_CHANGED
from freedom_ls.educator_interface.panels.learner.deadline_actions import (
    INHERITED_PLACES,
    NO_DEADLINE_TEXT,
    NOT_OFFERED_MESSAGE,
    STALE_MESSAGE,
    ResumeCourse,
    default_line,
)
from freedom_ls.educator_interface.panels.learner.learner_course import (
    LearnerCourseConfig,
)
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _grant,
    _interface_url,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import (
    Cohort,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.site_aware_models.factories import SiteTimeZoneConfigFactory
from freedom_ls.tests.panel_triggers import trigger_url

if TYPE_CHECKING:
    from django.test.client import _MonkeyPatchedWSGIResponse

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("mock_site_context")]

NOW = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)


@dataclass
class Page:
    """One learner's course page, and the pause and resume actions on it."""

    organisation: Organisation
    learner: Learner
    record: CourseProgress

    @property
    def page_url(self) -> str:
        return _interface_url(
            self.organisation.slug, f"learner-courses/{self.record.pk}"
        )

    def url(self, action: str) -> str:
        return f"{self.page_url}/__panels/pause/__actions/{action}"

    def state(self, client: Client, action: str = "pause_course") -> str:
        """The `deadline_state` a dialog opened now carries."""
        dialog = lxml.html.fromstring(self.open(client, action).content.decode())
        (field,) = dialog.cssselect("input[name=deadline_state]")
        return str(field.get("value"))

    def open(self, client: Client, action: str) -> _MonkeyPatchedWSGIResponse:
        return client.get(self.url(action), HTTP_HX_REQUEST="true")

    def post(
        self, client: Client, action: str, *, state: str | None = None, **fields: str
    ) -> _MonkeyPatchedWSGIResponse:
        if state is None:
            state = self.state(client, action)
        return client.post(
            self.url(action),
            {"deadline_state": state, **fields},
            HTTP_HX_REQUEST="true",
        )


def _page(cohort: Cohort | None = None) -> Page:
    organisation = cohort.organisation if cohort else OrganisationFactory()
    learner = cast(Learner, LearnerFactory(organisation=organisation))
    if cohort is not None:
        CohortMembershipFactory(cohort=cohort, learner=learner)
    record = cast(
        CourseProgress, CourseProgressFactory(learner=learner, course=CourseFactory())
    )
    return Page(organisation, learner, record)


def _client(
    logged_in_client: Callable[[User], Client],
    role: str,
    target: Organisation | Cohort,
) -> Client:
    user = cast(User, UserFactory(staff=True))
    _grant(user, role, target)
    return logged_in_client(user)


def _admin(page: Page, logged_in_client: Callable[[User], Client]) -> Client:
    return _client(logged_in_client, "organisation_admin", page.organisation)


def _buttons(document: lxml.html.HtmlElement) -> list[str]:
    return [
        trigger_url(trigger).rsplit("/", 1)[-1]
        for trigger in document.xpath("//*[@hx-get]")
        if "/__panels/pause/__actions/" in trigger_url(trigger)
    ]


def _retire_course(page: Page) -> None:
    Course._base_manager.filter(pk=page.record.course_id).update(
        retired_at=timezone.now()
    )


def _deactivate_registration(page: Page) -> None:
    LearnerCourseRegistration.objects.filter(
        pk=page.record.learner_registration_id
    ).update(is_active=False)


def _deactivate_learner(page: Page) -> None:
    Learner.objects.filter(pk=page.learner.pk).update(is_active=False)


def test_pause_writes_the_row_the_entry_and_the_notification(
    logged_in_client: Callable[[User], Client],
    django_capture_on_commit_callbacks: Callable[..., AbstractContextManager[list]],
) -> None:
    page = _page()
    client = _admin(page, logged_in_client)

    with django_capture_on_commit_callbacks(execute=True):
        response = page.post(client, "pause_course", reason="Surgery")

    assert response.status_code == 204
    assert json.loads(response["HX-Trigger"])[LEARNER_CHANGED] == {
        "ids": [str(page.learner.pk), str(page.record.pk)]
    }
    (pause,) = CoursePause.objects.filter(course_progress=page.record)
    assert (pause.reason, pause.planned_resume_on) == ("Surgery", None)
    assert AuditLogEntry.unscoped.filter(action="course.paused").count() == 1
    assert Notification.objects.filter(user=page.learner.user).count() == 1


def test_pause_with_a_planned_resume_and_no_reason_stores_both(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _page()
    client = _admin(page, logged_in_client)
    resume = (datetime.now(UTC) + timedelta(days=5)).date()

    response = page.post(client, "pause_course", planned_resume_on=resume.isoformat())

    assert response.status_code == 204
    pause = CoursePause.objects.get(course_progress=page.record)
    assert (pause.reason, pause.planned_resume_on) == ("", resume)


def test_a_planned_resume_of_today_answers_422_with_the_service_message(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _page()
    client = _admin(page, logged_in_client)

    with time_machine.travel(NOW, tick=False):
        response = page.post(
            client, "pause_course", planned_resume_on=date(2026, 3, 10).isoformat()
        )

    assert response.status_code == 422
    assert "Pick a resume date after today." in response.content.decode()
    assert not CoursePause.objects.exists()


def test_a_refused_pause_keeps_the_form_and_the_date_entered(
    logged_in_client: Callable[[User], Client],
) -> None:
    """A submit the service refuses re-renders the form with the message and the date
    the educator typed. It used to swap the form for a message dialog with only Close."""
    page = _page()
    client = _admin(page, logged_in_client)

    with time_machine.travel(NOW, tick=False):
        response = page.post(
            client, "pause_course", planned_resume_on=date(2026, 3, 10).isoformat()
        )

    dialog = lxml.html.fromstring(response.content.decode())
    (field,) = dialog.cssselect("form input[name=planned_resume_on]")
    assert field.get("value") == "2026-03-10"
    (summary,) = dialog.cssselect("form [data-error-summary]")
    assert "Pick a resume date after today." in summary.text_content()


def test_the_pause_dialog_labels_the_date_with_the_site_zone(
    logged_in_client: Callable[[User], Client],
) -> None:
    SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    page = _page()

    dialog = lxml.html.fromstring(
        page.open(_admin(page, logged_in_client), "pause_course").content.decode()
    )

    (date_input,) = dialog.cssselect("input[name=planned_resume_on]")
    assert date_input.get("type") == "date"
    assert "Africa/Johannesburg" in dialog.text_content()


def test_pause_shows_only_when_not_paused_and_resume_only_when_paused(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _page()
    client = _admin(page, logged_in_client)

    before = _buttons(_get_document(client, page.page_url))
    CoursePauseFactory(course_progress=page.record)
    after = _buttons(_get_document(client, page.page_url))

    assert (before, after) == (["pause_course"], ["resume_course"])


def test_resume_ends_the_pause_and_writes_the_entry(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _page()
    pause = CoursePauseFactory(course_progress=page.record, reason="")
    client = _admin(page, logged_in_client)

    response = page.post(client, "resume_course", reason="Back")

    assert response.status_code == 204
    pause.refresh_from_db()
    assert (pause.ended_at is not None, pause.ended_reason) == (True, "Back")
    assert AuditLogEntry.unscoped.filter(action="course.resumed").count() == 1


def _cohort_record_page() -> Page:
    """A page whose record runs under its cohort's registration for the course."""
    cohort = cast(Cohort, CohortFactory())
    learner = cast(Learner, LearnerFactory(organisation=cohort.organisation))
    CohortMembershipFactory(cohort=cohort, learner=learner)
    course = CourseFactory()
    record = cast(
        CourseProgress,
        CourseProgressFactory(
            learner=learner,
            course=course,
            cohort_registration=CohortCourseRegistrationFactory(
                cohort=cohort, course=course
            ),
            learner_registration=None,
        ),
    )
    return Page(cohort.organisation, learner, record)


def _deactivate_cohort(page: Page) -> None:
    Cohort.objects.filter(cohortmembership__learner=page.learner).update(
        is_active=False
    )


@pytest.mark.parametrize(
    ("make_page", "change", "lead"),
    [
        (_page, None, "resume-gives-access"),
        (_cohort_record_page, None, "resume-gives-access"),
        (_page, _deactivate_learner, "resume-ends-pause"),
        (_page, _deactivate_registration, "resume-ends-pause"),
        (_page, _retire_course, "resume-ends-pause"),
    ],
    ids=[
        "active",
        "active-cohort",
        "inactive-learner",
        "inactive-registration",
        "retired-course",
    ],
)
def test_the_resume_dialog_states_the_access_and_the_days_the_deadlines_move(
    make_page: Callable[[], Page],
    change: Callable[[Page], None] | None,
    lead: str,
    logged_in_client: Callable[[User], Client],
) -> None:
    page = make_page()
    CoursePauseFactory(course_progress=page.record, started_at=NOW - timedelta(days=3))
    if change is not None:
        change(page)
    client = _admin(page, logged_in_client)

    with time_machine.travel(NOW, tick=False):
        response = page.open(client, "resume_course")

    dialog = lxml.html.fromstring(response.content.decode())
    leads = dialog.cssselect("p[data-testid^=resume-]")
    assert [element.get("data-testid") for element in leads] == [lead]
    (deadlines,) = dialog.cssselect("li[data-testid=resume-deadlines]")
    assert "3 days" in deadlines.text_content()


def test_resuming_under_an_inactive_cohort_gives_no_access(rf: RequestFactory) -> None:
    """The learner course page of such a record does not open, so the action is asked
    directly."""
    page = _cohort_record_page()
    CoursePauseFactory(course_progress=page.record)
    _deactivate_cohort(page)
    ctx = PanelContext(
        request=rf.get(page.page_url),
        instance=CourseProgress.objects.get(pk=page.record.pk),
        config=LearnerCourseConfig,
        base_url=page.page_url,
        name="pause",
    )

    assert ResumeCourse().get_confirm_context(ctx)["regains_access"] is False


def test_neither_button_shows_on_a_completed_course(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _page()
    CourseProgress.objects.filter(pk=page.record.pk).update(completed_time=NOW)

    document = _get_document(_admin(page, logged_in_client), page.page_url)

    assert _buttons(document) == []


def test_neither_button_shows_on_an_earlier_run(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _page()
    restart_course(
        page.learner,
        page.record.course,
        actor=cast(User, UserFactory(staff=True)),
        reason="Retake",
    )
    client = _admin(page, logged_in_client)

    document = _get_document(client, page.page_url)

    assert _buttons(document) == []


def test_neither_button_shows_on_the_viewers_own_learner(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _page()
    _grant(page.learner.user, "organisation_admin", page.organisation)

    document = _get_document(logged_in_client(page.learner.user), page.page_url)

    assert _buttons(document) == []


def test_a_forced_submit_on_a_completed_course_answers_422(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _page()
    client = _admin(page, logged_in_client)
    state = page.state(client)
    CourseProgress.objects.filter(pk=page.record.pk).update(completed_time=NOW)

    response = page.post(client, "pause_course", state=state, reason="x")

    assert response.status_code == 422
    assert not CoursePause.objects.exists()


def test_a_forced_resume_when_not_paused_answers_422(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _page()
    client = _admin(page, logged_in_client)

    response = client.post(
        page.url("resume_course"), {"deadline_state": ":"}, HTTP_HX_REQUEST="true"
    )

    assert response.status_code == 422
    assert not AuditLogEntry.unscoped.filter(action="course.resumed").exists()


def test_a_pause_submitted_after_another_tab_paused_answers_422_stale(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _page()
    client = _admin(page, logged_in_client)
    state = page.state(client)
    CoursePauseFactory(course_progress=page.record)

    response = page.post(client, "pause_course", state=state, reason="x")

    assert response.status_code == 422
    assert STALE_MESSAGE in response.content.decode()
    assert CoursePause.objects.count() == 1


def test_a_cohort_viewer_submitting_gets_403(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory())
    page = _page(cohort)
    client = _client(logged_in_client, "cohort_viewer", cohort)

    response = client.post(
        page.url("pause_course"), {"deadline_state": ":"}, HTTP_HX_REQUEST="true"
    )

    assert response.status_code == 403
    assert not CoursePause.objects.exists()


def test_a_cohort_admin_of_another_cohort_gets_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    own = CohortFactory(organisation=organisation)
    other = CohortFactory(organisation=organisation)
    page = _page(own)
    client = _client(logged_in_client, "cohort_admin", other)

    response = client.post(
        page.url("pause_course"), {"deadline_state": ":"}, HTTP_HX_REQUEST="true"
    )

    assert response.status_code == 404
    assert not CoursePause.objects.exists()


def test_a_cohort_admin_pauses_and_resumes_a_learner_of_their_cohort(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory())
    page = _page(cohort)
    client = _client(logged_in_client, "cohort_admin", cohort)

    paused = page.post(client, "pause_course", reason="Leave")
    resumed = page.post(client, "resume_course")

    assert (paused.status_code, resumed.status_code) == (204, 204)
    pause = CoursePause.objects.get(course_progress=page.record)
    assert pause.ended_at is not None
    assert set(
        AuditLogEntry.unscoped.filter(
            action__in=["course.paused", "course.resumed"]
        ).values_list("action", flat=True)
    ) == {"course.paused", "course.resumed"}


# Extend deadline

DUE = date(2026, 3, 20)


@dataclass
class ExtendPage:
    """A learner course page whose course has a dated item and a time limit."""

    page: Page
    item: ContentCollectionItem

    def url(self, action: str = "extend_deadline") -> str:
        return f"{self.page.page_url}/__panels/deadlines/__actions/{action}"

    def open(
        self, client: Client, deadline: str | None = None
    ) -> _MonkeyPatchedWSGIResponse:
        action = "extend_deadline" if deadline is None else "extend_deadline_row"
        suffix = "" if deadline is None else f"?deadline={deadline}"
        return client.get(self.url(action) + suffix, HTTP_HX_REQUEST="true")

    def state(self, client: Client) -> str:
        dialog = lxml.html.fromstring(self.open(client).content.decode())
        (field,) = dialog.cssselect("input[name=deadline_state]")
        return str(field.get("value"))

    def post(
        self, client: Client, *, state: str | None = None, **fields: str
    ) -> _MonkeyPatchedWSGIResponse:
        if state is None:
            state = self.state(client)
        return client.post(
            self.url(),
            {"deadline_state": state, **fields},
            HTTP_HX_REQUEST="true",
        )

    @property
    def item_target(self) -> str:
        return f"collection_item:{self.item.pk}"

    def deadlines(self) -> CourseDeadlines:
        return course_deadlines(self.page.record)


def _extend_page(cohort: Cohort | None = None) -> ExtendPage:
    organisation = cohort.organisation if cohort else OrganisationFactory()
    learner = cast(Learner, LearnerFactory(organisation=organisation))
    if cohort is not None:
        CohortMembershipFactory(cohort=cohort, learner=learner)
    course = CourseFactory(time_limit_days=30)
    item = cast(
        ContentCollectionItem,
        ContentCollectionItemFactory(
            collection_object=course,
            child_object=TopicFactory(title="Lift"),
            order=0,
            due_date=DUE,
        ),
    )
    record = cast(CourseProgress, CourseProgressFactory(learner=learner, course=course))
    return ExtendPage(Page(organisation, learner, record), item)


def _moved(before: ResolvedDeadline, after: ResolvedDeadline) -> timedelta:
    assert before.due_at is not None
    assert after.due_at is not None
    return after.due_at - before.due_at


@pytest.mark.parametrize("target", ["course", "time_limit", "item"])
def test_each_target_kind_by_days_writes_one_extension_the_entry_and_the_notification(
    logged_in_client: Callable[[User], Client],
    django_capture_on_commit_callbacks: Callable[..., AbstractContextManager[list]],
    target: str,
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)
    before = extend.deadlines()

    with django_capture_on_commit_callbacks(execute=True):
        response = extend.post(
            client,
            target=extend.item_target if target == "item" else target,
            days="5",
            reason="Ill",
        )

    assert response.status_code == 204
    (extension,) = DeadlineExtension.objects.filter(course_progress=extend.page.record)
    assert (extension.days, extension.reason) == (5, "Ill")
    assert AuditLogEntry.unscoped.filter(action="deadline.extended").count() == 1
    assert Notification.objects.filter(user=extend.page.learner.user).count() == 1
    after = extend.deadlines()
    item_moved = _moved(before.items[extend.item.pk], after.items[extend.item.pk])
    limit_moved = _moved(before.time_limit, after.time_limit)
    assert item_moved == (timedelta(days=5) if target != "time_limit" else timedelta(0))
    assert limit_moved == (timedelta(days=5) if target != "item" else timedelta(0))


def test_the_panel_shows_the_extension_row_and_the_reason_to_a_change_holder(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)
    extend.post(client, target="time_limit", days="5", reason="Surgery")

    text = _get_document(client, extend.page.page_url).text_content()

    assert "Time limit" in text
    assert "5 days" in text
    assert "Surgery" in text


def test_a_cohort_viewer_sees_the_extension_but_not_its_reason(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory())
    extend = _extend_page(cohort)
    DeadlineExtensionFactory(
        course_progress=extend.page.record, days=4, reason="Surgery"
    )
    client = _client(logged_in_client, "cohort_viewer", cohort)

    document = _get_document(client, extend.page.page_url)

    (table,) = document.cssselect("#learner_course_extensions-table")
    assert "4 days" in table.text_content()
    assert "Surgery" not in document.text_content()


def test_a_date_for_an_item_becomes_the_right_number_of_days(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = extend.post(
        client,
        target=extend.item_target,
        extend_by="date",
        requested_date=date(2026, 3, 25).isoformat(),
    )

    assert response.status_code == 204
    extension = DeadlineExtension.objects.get()
    assert (extension.days, extension.requested_date) == (5, date(2026, 3, 25))


def test_a_date_on_or_before_the_current_deadline_answers_422_with_the_service_message(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = extend.post(
        client,
        target=extend.item_target,
        extend_by="date",
        requested_date=DUE.isoformat(),
    )

    assert response.status_code == 422
    assert "Pick a date after the current deadline." in response.content.decode()
    assert not DeadlineExtension.objects.exists()


def test_a_leftover_date_is_dropped_when_the_whole_course_is_extended(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = extend.post(
        client,
        target="course",
        extend_by="date",
        days="5",
        requested_date=date(2026, 4, 1).isoformat(),
    )

    assert response.status_code == 204
    extension = DeadlineExtension.objects.get()
    assert (extension.days, extension.requested_date) == (5, None)


def test_two_submits_of_the_same_dialog_add_one_extension(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)
    state = extend.state(client)

    first = extend.post(client, state=state, target="time_limit", days="2")
    second = extend.post(client, state=state, target="time_limit", days="2")

    assert (first.status_code, second.status_code) == (204, 422)
    assert STALE_MESSAGE in second.content.decode()
    assert DeadlineExtension.objects.count() == 1


def test_the_preview_follows_the_target_and_the_way_to_extend(
    logged_in_client: Callable[[User], Client],
) -> None:
    SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    def preview(**fields: str) -> lxml.html.HtmlElement:
        response = extend.post(client, preview="1", **fields)
        assert response.status_code == 200
        return lxml.html.fromstring(response.content.decode())

    def now_and_after(element: lxml.html.HtmlElement) -> list[str]:
        return [value.text_content().strip() for value in element.cssselect("dd")]

    by_days = preview(target=extend.item_target, days="3")
    by_date = preview(
        target=extend.item_target,
        extend_by="date",
        days="3",
        requested_date=date(2026, 3, 25).isoformat(),
    )
    whole_course = preview(target="course", extend_by="date", days="4")
    incomplete = preview(target=extend.item_target, extend_by="date", days="3")

    before = "20 Mar 2026, 23:59 SAST"
    assert now_and_after(by_days) == [before, "23 Mar 2026, 23:59 SAST"]
    assert now_and_after(by_date) == [before, "25 Mar 2026, 23:59 SAST"]
    assert now_and_after(whole_course) == []
    (moved,) = whole_course.cssselect("[data-testid=extend-preview-course]")
    assert "4 days" in moved.text_content()
    assert incomplete.text_content().strip() == ""
    assert not DeadlineExtension.objects.exists()


def test_the_preview_line_does_not_inherit_the_forms_disabled_submit(
    logged_in_client: Callable[[User], Client],
) -> None:
    """The preview line opts out of the form's hx-disabled-elt.

    It used to inherit ``find button[type='submit']``, which matches nothing
    inside the line, so htmx logged a console error on every preview request.
    """
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = extend.post(client, preview="1", target=extend.item_target, days="3")

    preview = lxml.html.fromstring(response.content.decode())
    assert preview.get("id") == "extend-preview"
    assert preview.get("hx-disabled-elt") == "unset"


def test_the_row_dialog_opens_on_its_row_and_a_stranger_id_is_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    dialog = lxml.html.fromstring(
        extend.open(client, str(extend.item.pk)).content.decode()
    )
    stranger = extend.open(client, str(uuid4()))

    (selected,) = dialog.cssselect("select[name=target] option[selected]")
    assert selected.get("value") == extend.item_target
    assert stranger.status_code == 404


def test_row_triggers_carry_distinct_accessible_names(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    document = _get_document(client, extend.page.page_url)

    names = [
        element.get("aria-label")
        for element in document.cssselect(
            "#learner_course_deadlines-table a[aria-haspopup='dialog'][hx-get]"
        )
        if (element.get("aria-label") or "").startswith("Extend deadline")
    ]
    assert sorted(set(names)) == [
        "Extend deadline for Lift",
        "Extend deadline for Time limit",
    ]


def test_a_cohort_viewer_gets_no_extend_trigger(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory())
    extend = _extend_page(cohort)
    client = _client(logged_in_client, "cohort_viewer", cohort)

    document = _get_document(client, extend.page.page_url)

    assert "Extend deadline" not in document.text_content()


def test_a_cohort_admin_extends_for_a_learner_of_their_cohort(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory())
    extend = _extend_page(cohort)
    client = _client(logged_in_client, "cohort_admin", cohort)

    response = extend.post(client, target="time_limit", days="2")

    assert response.status_code == 204


# Revoke extension


@dataclass
class RevokePage:
    """A learner course page whose record holds extensions the Revoke action reaches."""

    extend: ExtendPage

    def url(self) -> str:
        return (
            f"{self.extend.page.page_url}/__panels/extensions/__actions/"
            "revoke_extension"
        )

    def open(
        self, client: Client, extension: DeadlineExtension | str
    ) -> _MonkeyPatchedWSGIResponse:
        pk = extension if isinstance(extension, str) else extension.pk
        return client.get(f"{self.url()}?extension={pk}", HTTP_HX_REQUEST="true")

    def post(
        self,
        client: Client,
        extension: DeadlineExtension | str,
        **fields: str,
    ) -> _MonkeyPatchedWSGIResponse:
        pk = extension if isinstance(extension, str) else extension.pk
        dialog = lxml.html.fromstring(self.open(client, extension).content.decode())
        (state,) = dialog.cssselect("input[name=deadline_state]")
        return client.post(
            self.url(),
            {
                "extension": str(pk),
                "deadline_state": str(state.get("value")),
                **fields,
            },
            HTTP_HX_REQUEST="true",
        )


def _revoke_page(
    cohort: Cohort | None = None, **extension_fields: object
) -> tuple[RevokePage, DeadlineExtension]:
    extend = _extend_page(cohort)
    fields = {"target_kind": ExtensionTarget.TIME_LIMIT, "days": 5, **extension_fields}
    if fields["target_kind"] == ExtensionTarget.COLLECTION_ITEM:
        fields["collection_item"] = extend.item
    extension = cast(
        DeadlineExtension,
        DeadlineExtensionFactory(course_progress=extend.page.record, **fields),
    )
    return RevokePage(extend), extension


def test_revoking_moves_the_deadline_back_and_keeps_the_row_marked_revoked(
    logged_in_client: Callable[[User], Client],
    django_capture_on_commit_callbacks: Callable[..., AbstractContextManager[list]],
) -> None:
    revoke, extension = _revoke_page()
    client = _admin(revoke.extend.page, logged_in_client)
    before = revoke.extend.deadlines().time_limit

    with django_capture_on_commit_callbacks(execute=True):
        response = revoke.post(client, extension, reason="Mistake")

    assert response.status_code == 204
    assert json.loads(response["HX-Trigger"])[LEARNER_CHANGED] == {
        "ids": [str(revoke.extend.page.learner.pk), str(revoke.extend.page.record.pk)]
    }
    extension.refresh_from_db()
    assert extension.is_revoked
    assert _moved(before, revoke.extend.deadlines().time_limit) == timedelta(days=-5)
    assert AuditLogEntry.unscoped.filter(action="deadline.revoked").count() == 1
    assert Notification.objects.filter(category="deadline.revoked").count() == 1


def test_a_revoked_row_shows_a_badge_who_and_when_and_no_trigger(
    logged_in_client: Callable[[User], Client],
) -> None:
    revoke, extension = _revoke_page()
    client = _admin(revoke.extend.page, logged_in_client)
    revoke.post(client, extension)

    document = _get_document(client, revoke.extend.page.page_url)

    (table,) = document.cssselect("#learner_course_extensions-table")
    text = table.text_content()
    assert "Revoked" in text
    assert "Revoked by" in text
    assert not [
        element
        for element in table.cssselect("a[aria-haspopup='dialog'][hx-get]")
        if "Revoke" in (element.get("aria-label") or "")
    ]


def test_only_an_unrevoked_row_has_a_trigger_named_for_its_days_and_target(
    logged_in_client: Callable[[User], Client],
) -> None:
    revoke, kept = _revoke_page(days=3)
    DeadlineExtensionFactory(
        course_progress=kept.course_progress,
        target_kind=ExtensionTarget.TIME_LIMIT,
        days=2,
        revoked_at=NOW,
    )
    client = _admin(revoke.extend.page, logged_in_client)

    document = _get_document(client, revoke.extend.page.page_url)

    names = [
        element.get("aria-label")
        for element in document.cssselect(
            "#learner_course_extensions-table a[aria-haspopup='dialog'][hx-get]"
        )
        if (element.get("aria-label") or "").startswith("Revoke")
    ]
    assert set(names) == {"Revoke 3 days extension on Time limit"}


def _no_deadline_now(extend: ExtendPage) -> None:
    LearnerDeadlineOverrideFactory(
        course_progress=extend.page.record,
        collection_item=extend.item,
        kind=DeadlineKind.NONE,
    )


def _test_ids(dialog: lxml.html.HtmlElement) -> set[str]:
    return {
        str(element.get("data-testid"))
        for element in dialog.cssselect("[data-testid^=revoke-]")
    }


def _revoke_dialog(
    revoke: RevokePage,
    extension: DeadlineExtension,
    client: Client,
    *,
    at: datetime = NOW,
) -> lxml.html.HtmlElement:
    with time_machine.travel(at, tick=False):
        response = revoke.open(client, extension)
    return lxml.html.fromstring(response.content.decode())


def test_the_dialog_previews_the_restored_deadline_with_its_zone(
    logged_in_client: Callable[[User], Client],
) -> None:
    SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    revoke, extension = _revoke_page(
        target_kind=ExtensionTarget.COLLECTION_ITEM, days=3
    )
    client = _admin(revoke.extend.page, logged_in_client)

    dialog = _revoke_dialog(revoke, extension, client)

    assert _test_ids(dialog) == {"revoke-lead-deadline", "revoke-preview"}
    (preview,) = dialog.cssselect("[data-testid=revoke-preview]")
    assert [value.text_content().strip() for value in preview.cssselect("dd")] == [
        "23 Mar 2026, 23:59 SAST",
        "20 Mar 2026, 23:59 SAST",
    ]
    assert dialog.text_content().count("20 Mar 2026") == 1
    assert "Revoke the 3 days extension on Lift?" in dialog.text_content()


def test_the_dialog_says_when_the_item_becomes_overdue(
    logged_in_client: Callable[[User], Client],
) -> None:
    revoke, extension = _revoke_page(
        target_kind=ExtensionTarget.COLLECTION_ITEM, days=3
    )
    client = _admin(revoke.extend.page, logged_in_client)

    dialog = _revoke_dialog(
        revoke, extension, client, at=datetime(2026, 3, 21, 12, 0, tzinfo=UTC)
    )

    (overdue,) = dialog.cssselect("li[data-testid=revoke-overdue]")
    assert "Lift" in overdue.text_content()


@pytest.mark.parametrize(
    ("target", "lead"),
    [
        (ExtensionTarget.COLLECTION_ITEM, "revoke-lead-deadline"),
        (ExtensionTarget.COURSE, "revoke-lead-course"),
    ],
    ids=["one-deadline-with-no-date-now", "whole-course"],
)
def test_the_dialog_without_a_restored_date_shows_only_its_lead(
    target: ExtensionTarget,
    lead: str,
    logged_in_client: Callable[[User], Client],
) -> None:
    revoke, extension = _revoke_page(target_kind=target, days=3)
    if target == ExtensionTarget.COLLECTION_ITEM:
        _no_deadline_now(revoke.extend)
    client = _admin(revoke.extend.page, logged_in_client)

    dialog = _revoke_dialog(revoke, extension, client)

    assert _test_ids(dialog) == {lead}
    (lead_line,) = dialog.cssselect(f"[data-testid={lead}]")
    assert "3 days" in lead_line.text_content()


def test_a_second_revoke_of_the_same_row_is_refused(
    logged_in_client: Callable[[User], Client],
) -> None:
    revoke, extension = _revoke_page()
    client = _admin(revoke.extend.page, logged_in_client)
    state = lxml.html.fromstring(revoke.open(client, extension).content.decode())
    (field,) = state.cssselect("input[name=deadline_state]")
    revoke.post(client, extension)

    response = client.post(
        revoke.url(),
        {"extension": str(extension.pk), "deadline_state": str(field.get("value"))},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404
    assert AuditLogEntry.unscoped.filter(action="deadline.revoked").count() == 1


def test_an_extension_of_another_record_answers_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    revoke, _extension = _revoke_page()
    stranger = DeadlineExtensionFactory(days=2)
    client = _admin(revoke.extend.page, logged_in_client)

    assert revoke.open(client, stranger).status_code == 404
    assert revoke.open(client, str(uuid4())).status_code == 404
    assert revoke.open(client, "not-a-uuid").status_code == 404


def test_a_forced_revoke_on_a_completed_course_answers_422(
    logged_in_client: Callable[[User], Client],
) -> None:
    revoke, extension = _revoke_page()
    client = _admin(revoke.extend.page, logged_in_client)
    state = lxml.html.fromstring(revoke.open(client, extension).content.decode())
    (field,) = state.cssselect("input[name=deadline_state]")
    CourseProgress.objects.filter(pk=revoke.extend.page.record.pk).update(
        completed_time=NOW
    )

    response = client.post(
        revoke.url(),
        {"extension": str(extension.pk), "deadline_state": str(field.get("value"))},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 422
    extension.refresh_from_db()
    assert not extension.is_revoked


def test_an_empty_reason_is_accepted(
    logged_in_client: Callable[[User], Client],
) -> None:
    revoke, extension = _revoke_page()
    client = _admin(revoke.extend.page, logged_in_client)

    response = revoke.post(client, extension)

    assert response.status_code == 204
    extension.refresh_from_db()
    assert extension.revoked_reason == ""


def test_a_cohort_viewer_gets_no_revoke_trigger_and_a_post_is_403(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory())
    revoke, extension = _revoke_page(cohort)
    client = _client(logged_in_client, "cohort_viewer", cohort)

    document = _get_document(client, revoke.extend.page.page_url)
    response = client.post(
        revoke.url(),
        {"extension": str(extension.pk), "deadline_state": ":"},
        HTTP_HX_REQUEST="true",
    )

    assert "Revoke" not in document.cssselect("#learner_course_extensions-table")[
        0
    ].text_content().replace("Revoked", "")
    assert response.status_code == 403
    extension.refresh_from_db()
    assert not extension.is_revoked


def test_a_cohort_admin_revokes_for_a_learner_of_their_cohort(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory())
    revoke, extension = _revoke_page(cohort)
    client = _client(logged_in_client, "cohort_admin", cohort)

    response = revoke.post(client, extension)

    assert response.status_code == 204


def test_a_cohort_admin_of_another_cohort_cannot_revoke_and_gets_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    own = CohortFactory(organisation=organisation)
    other = CohortFactory(organisation=organisation)
    revoke, extension = _revoke_page(own)
    client = _client(logged_in_client, "cohort_admin", other)

    response = client.post(
        revoke.url(),
        {"extension": str(extension.pk), "deadline_state": ":"},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404
    extension.refresh_from_db()
    assert not extension.is_revoked


def _set_url(extend: ExtendPage) -> str:
    return extend.url("set_deadline")


def _open_set(
    client: Client, extend: ExtendPage, deadline: str
) -> _MonkeyPatchedWSGIResponse:
    return client.get(f"{_set_url(extend)}?deadline={deadline}", HTTP_HX_REQUEST="true")


def _post_set(
    client: Client, extend: ExtendPage, deadline: str, **fields: str
) -> _MonkeyPatchedWSGIResponse:
    return client.post(
        _set_url(extend), {"deadline": deadline, **fields}, HTTP_HX_REQUEST="true"
    )


def test_the_set_deadline_dialog_opens_on_inherit_with_each_time_after_its_date(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = _open_set(client, extend, str(extend.item.pk))

    dialog = lxml.html.fromstring(response.content.decode())
    assert "Deadline override" in dialog.text_content()
    (default,) = dialog.cssselect("[data-testid=deadline-default]")
    assert INHERITED_PLACES[DeadlineSource.CONTENT] in default.text_content()
    assert "20 Mar 2026" in default.text_content()
    radios = dialog.cssselect("input[type=radio][name=choice]")
    assert radios[0].get("value") == "default"
    assert "Current setting" in dialog.text_content()
    # The optional time used to sit above the required number of days.
    assert [field.get("name") for field in dialog.cssselect("input[name^=due_]")] == [
        "due_date",
        "due_days_after_registration",
        "due_time",
    ]


def test_the_time_limit_dialog_has_no_time_field_and_names_the_inherited_days(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    dialog = lxml.html.fromstring(
        _open_set(client, extend, "time_limit").content.decode()
    )

    assert not dialog.cssselect("input[name=due_time]")
    (default,) = dialog.cssselect("[data-testid=deadline-default]")
    assert INHERITED_PLACES[DeadlineSource.CONTENT] in default.text_content()
    assert "30 days" in default.text_content()


@pytest.mark.parametrize(
    ("layers", "source", "value"),
    [
        (
            [
                DeadlineLayer(
                    DeadlineSource.COHORT_REGISTRATION,
                    DeadlineValue(DeadlineKind.FIXED, due_date=date(2026, 4, 2)),
                ),
                DeadlineLayer(
                    DeadlineSource.CONTENT,
                    DeadlineValue(DeadlineKind.FIXED, due_date=date(2026, 3, 20)),
                ),
            ],
            DeadlineSource.COHORT_REGISTRATION,
            "2 Apr 2026",
        ),
        (
            [
                DeadlineLayer(DeadlineSource.COHORT_REGISTRATION, None),
                DeadlineLayer(
                    DeadlineSource.CONTENT,
                    DeadlineValue(DeadlineKind.FIXED, due_date=date(2026, 3, 20)),
                ),
            ],
            DeadlineSource.CONTENT,
            "20 Mar 2026",
        ),
        (
            [DeadlineLayer(DeadlineSource.CONTENT, None)],
            DeadlineSource.CONTENT,
            NO_DEADLINE_TEXT,
        ),
    ],
    ids=["from-the-cohort", "from-the-course", "no-layer-holds-a-value"],
)
def test_the_inherited_line_names_the_place_and_the_value(
    layers: list[DeadlineLayer], source: DeadlineSource, value: str
) -> None:
    line = default_line(layers)

    assert INHERITED_PLACES[source] in line
    assert value in line


def test_saving_a_fixed_date_sets_the_override_and_the_row_reads_this_learner(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = _post_set(
        client,
        extend,
        str(extend.item.pk),
        choice="fixed",
        due_date="2026-04-02",
        reason="Illness",
    )

    assert response.status_code == 204
    assert json.loads(response["HX-Trigger"])[LEARNER_CHANGED] == {
        "ids": [str(extend.page.learner.pk), str(extend.page.record.pk)]
    }
    override = LearnerDeadlineOverride.objects.get()
    assert (override.due_date, override.reason) == (date(2026, 4, 2), "Illness")
    (row,) = [
        row
        for row in _get_document(client, extend.page.page_url).cssselect(
            "#learner_course_deadlines-table tr"
        )
        if "Lift" in row.text_content()
    ]
    assert "2 Apr 2026" in row.text_content()
    assert "This learner" in row.text_content()


def test_the_dialog_opens_on_the_current_override_and_shows_its_reason(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)
    _post_set(
        client,
        extend,
        "time_limit",
        choice="relative",
        due_days_after_registration="5",
        reason="Part time",
    )

    dialog = lxml.html.fromstring(
        _open_set(client, extend, "time_limit").content.decode()
    )

    (checked,) = dialog.cssselect("input[name=choice][checked]")
    assert checked.get("value") == "relative"
    (days,) = dialog.cssselect("input[name=due_days_after_registration]")
    assert days.get("value") == "5"
    assert (
        "Part time"
        in dialog.cssselect("[data-testid=override-reason]")[0].text_content()
    )


def test_inherit_deletes_the_override(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)
    _post_set(client, extend, str(extend.item.pk), choice="none")

    response = _post_set(client, extend, str(extend.item.pk), choice="default")

    assert response.status_code == 204
    assert not LearnerDeadlineOverride.objects.exists()
    assert (
        AuditLogEntry.unscoped.filter(action="deadline_override.deleted").count() == 1
    )


def test_saving_the_same_value_closes_the_dialog_with_no_event_and_no_entry(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)
    _post_set(client, extend, str(extend.item.pk), choice="none")

    response = _post_set(client, extend, str(extend.item.pk), choice="none")

    assert response.status_code == 204
    assert LEARNER_CHANGED not in json.loads(response["HX-Trigger"])
    assert (
        AuditLogEntry.unscoped.filter(action__startswith="deadline_override").count()
        == 1
    )


def test_the_save_button_leaves_the_checking_to_the_server(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = _open_set(client, extend, str(extend.item.pk))

    dialog = lxml.html.fromstring(response.content.decode())
    (button,) = dialog.cssselect("button[type=submit]")
    assert button.get("formnovalidate") is not None


def test_an_invalid_value_answers_422_and_stays_beside_its_error(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = _post_set(
        client,
        extend,
        str(extend.item.pk),
        choice="relative",
        due_days_after_registration="-5",
        reason="Typed reason",
    )

    assert response.status_code == 422
    dialog = lxml.html.fromstring(response.content.decode())
    (days,) = dialog.cssselect("input[name=due_days_after_registration]")
    assert days.get("value") == "-5"
    (error,) = dialog.cssselect("#id_due_days_after_registration_error")
    assert DAYS_RANGE_MESSAGE in error.text_content()
    assert dialog.text_content().count(DAYS_RANGE_MESSAGE) == 1
    assert "Typed reason" in response.content.decode()
    assert not LearnerDeadlineOverride.objects.exists()


def test_a_stranger_id_answers_404_on_get_and_post(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)
    stranger = str(uuid4())

    assert _open_set(client, extend, stranger).status_code == 404
    assert _open_set(client, extend, "nonsense").status_code == 404
    assert _post_set(client, extend, stranger, choice="none").status_code == 404
    assert not LearnerDeadlineOverride.objects.exists()


@pytest.mark.parametrize(
    ("reason", "count"),
    [("", "1"), ("x" * (REASON_LENGTH + 1), "2")],
    ids=["deadline", "deadline_and_reason"],
)
def test_a_failed_set_deadline_without_javascript_focuses_a_summary_of_every_field(
    logged_in_client: Callable[[User], Client],
    reason: str,
    count: str,
) -> None:
    """The dialog used to re-open with no message at its top and Cancel focused."""
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = client.post(
        _set_url(extend),
        {
            "deadline": str(extend.item.pk),
            "choice": "relative",
            "due_days_after_registration": "-5",
            "reason": reason,
            "next": extend.page.page_url,
        },
    )

    assert response.status_code == 422
    document = lxml.html.fromstring(response.content.decode())
    (summary,) = document.cssselect("#app-modal [data-error-summary]")
    assert re.findall(r"\d+", summary.text_content()) == [count]
    # The discard prompt stays hidden, so its button is not a focus target.
    assert [
        element
        for element in document.cssselect("#app-modal [autofocus]")
        if not element.xpath("ancestor::*[@data-discard-prompt]")
    ] == [summary]
    (days,) = document.cssselect("input[name=due_days_after_registration]")
    assert days.get("value") == "-5"
    assert not LearnerDeadlineOverride.objects.exists()


def test_set_deadline_triggers_carry_distinct_accessible_names(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    document = _get_document(client, extend.page.page_url)

    names = [
        element.get("aria-label")
        for element in document.cssselect(
            "#learner_course_deadlines-table a[aria-haspopup='dialog'][hx-get]"
        )
        if (element.get("aria-label") or "").startswith("Set deadline")
    ]
    assert sorted(set(names)) == [
        "Set deadline for Lift",
        "Set deadline for Time limit",
    ]


def test_a_cohort_viewer_sees_the_rows_and_the_pause_line_but_no_trigger_or_reason(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory())
    extend = _extend_page(cohort)
    CoursePauseFactory(course_progress=extend.page.record, reason="Surgery")
    LearnerDeadlineOverrideFactory(
        course_progress=extend.page.record,
        collection_item=extend.item,
        kind="none",
        due_days_after_registration=None,
        reason="Illness",
    )
    client = _client(logged_in_client, "cohort_viewer", cohort)

    document = _get_document(client, extend.page.page_url)
    response = _post_set(client, extend, str(extend.item.pk), choice="default")

    text = document.text_content()
    assert "Lift" in text
    assert "Paused since" in text
    for hidden in (
        "Pause course",
        "Resume course",
        "Extend deadline",
        "Revoke",
        "Set deadline",
        "Surgery",
        "Illness",
    ):
        assert not re.search(rf"\b{hidden}\b", text)
    assert response.status_code == 403


def test_a_cohort_admin_of_another_cohort_gets_404_on_set_deadline(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    own = CohortFactory(organisation=organisation)
    other = CohortFactory(organisation=organisation)
    extend = _extend_page(own)
    client = _client(logged_in_client, "cohort_admin", other)

    response = _post_set(client, extend, str(extend.item.pk), choice="none")

    assert response.status_code == 404
    assert not LearnerDeadlineOverride.objects.exists()


def _deadline_triggers(client: Client, page: Page) -> set[str]:
    """The names of the deadline actions the learner course page has buttons for."""
    return {
        trigger_url(trigger).rsplit("/", 1)[-1].split("?")[0]
        for trigger in _get_document(client, page.page_url).xpath("//*[@hx-get]")
        if "/__actions/" in trigger_url(trigger)
    } & {
        "pause_course",
        "resume_course",
        "extend_deadline",
        "extend_deadline_row",
        "set_deadline",
        "revoke_extension",
    }


def test_the_course_page_of_a_retired_course_offers_only_revoke(
    logged_in_client: Callable[[User], Client],
) -> None:
    revoke, _extension = _revoke_page()
    page = revoke.extend.page
    client = _admin(page, logged_in_client)
    live = _deadline_triggers(client, page)

    _retire_course(page)

    assert live == {
        "pause_course",
        "extend_deadline",
        "extend_deadline_row",
        "set_deadline",
        "revoke_extension",
    }
    assert _deadline_triggers(client, page) == {"revoke_extension"}


def test_a_pause_on_a_retired_course_can_be_ended_from_the_course_page(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _page()
    CoursePauseFactory(course_progress=page.record)
    _retire_course(page)
    client = _admin(page, logged_in_client)

    triggers = _deadline_triggers(client, page)
    response = page.post(client, "resume_course")

    assert triggers == {"resume_course"}
    assert response.status_code == 204
    assert AuditLogEntry.unscoped.filter(action="course.resumed").exists()


def test_an_extension_on_a_retired_course_can_be_revoked(
    logged_in_client: Callable[[User], Client],
) -> None:
    revoke, extension = _revoke_page()
    _retire_course(revoke.extend.page)
    client = _admin(revoke.extend.page, logged_in_client)

    response = revoke.post(client, extension)

    assert response.status_code == 204
    extension.refresh_from_db()
    assert extension.is_revoked


@pytest.mark.parametrize(
    ("panel", "action", "fields"),
    [
        ("pause", "pause_course", {}),
        ("deadlines", "extend_deadline", {"target": "course", "days": "5"}),
        (
            "deadlines",
            "extend_deadline_row",
            {"deadline": "time_limit", "target": "time_limit", "days": "5"},
        ),
        ("deadlines", "set_deadline", {"deadline": "time_limit", "choice": "none"}),
    ],
)
def test_the_course_page_refuses_a_new_change_on_a_retired_course(
    panel: str,
    action: str,
    fields: dict[str, str],
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _extend_page().page
    _retire_course(page)
    client = _admin(page, logged_in_client)

    response = client.post(
        f"{page.page_url}/__panels/{panel}/__actions/{action}",
        {"deadline_state": ":", **fields},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 422
    assert NOT_OFFERED_MESSAGE in response.content.decode()
    assert not CoursePause.objects.exists()
    assert not DeadlineExtension.objects.exists()
    assert not LearnerDeadlineOverride.objects.exists()


INACTIVE = pytest.mark.parametrize(
    "deactivate",
    [_deactivate_registration, _deactivate_learner],
    ids=["deactivated-registration", "inactive-learner"],
)


@INACTIVE
def test_the_course_page_offers_no_extend_or_pause_when_inactive(
    deactivate: Callable[[Page], None],
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _extend_page().page
    deactivate(page)
    client = _admin(page, logged_in_client)

    assert _deadline_triggers(client, page) == {"set_deadline"}


def test_the_course_page_refuses_a_pause_for_an_inactive_learner(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _extend_page().page
    _deactivate_learner(page)
    client = _admin(page, logged_in_client)

    response = client.post(
        f"{page.page_url}/__panels/pause/__actions/pause_course",
        {"deadline_state": ":"},
        HTTP_HX_REQUEST="true",
    )

    assert NOT_OFFERED_MESSAGE in response.content.decode()
    assert not CoursePause.objects.exists()
