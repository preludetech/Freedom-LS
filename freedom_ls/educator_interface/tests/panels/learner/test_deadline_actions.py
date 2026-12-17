"""The pause and resume actions: educator_interface/panels/learner/deadline_actions.py."""

from __future__ import annotations

import json
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, cast

import lxml.html
import pytest
import time_machine

from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.deadlines.models import CoursePause
from freedom_ls.educator_interface.events import LEARNER_CHANGED
from freedom_ls.educator_interface.panels.learner.deadline_actions import (
    STALE_MESSAGE,
)
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _grant,
    _interface_url,
)
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.site_aware_models.factories import SiteTimeZoneConfigFactory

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
        str(url).rsplit("/", 1)[-1]
        for url in document.xpath("//@hx-get")
        if "/__panels/pause/__actions/" in str(url)
    ]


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
        "ids": [str(page.learner.pk)]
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


def test_the_resume_dialog_states_the_days_the_deadlines_move(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _page()
    CoursePauseFactory(course_progress=page.record, started_at=NOW - timedelta(days=3))
    client = _admin(page, logged_in_client)

    with time_machine.travel(NOW, tick=False):
        response = page.open(client, "resume_course")

    text = lxml.html.fromstring(response.content.decode()).text_content()
    assert "move forward by 3 days" in " ".join(text.split())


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
