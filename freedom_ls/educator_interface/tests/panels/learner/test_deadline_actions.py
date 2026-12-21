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

from django.test import Client
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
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
from freedom_ls.deadlines.forms import COURSE_DATE_MESSAGE
from freedom_ls.deadlines.models import (
    CoursePause,
    DeadlineExtension,
    ExtensionTarget,
    LearnerDeadlineOverride,
)
from freedom_ls.deadlines.resolver import (
    CourseDeadlines,
    ResolvedDeadline,
    course_deadlines,
)
from freedom_ls.educator_interface.events import LEARNER_CHANGED
from freedom_ls.educator_interface.panels.learner.deadline_actions import (
    NOT_OFFERED_MESSAGE,
    STALE_MESSAGE,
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
    CohortCourseRegistration,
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
        client, target=extend.item_target, requested_date=date(2026, 3, 25).isoformat()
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
        client, target=extend.item_target, requested_date=DUE.isoformat()
    )

    assert response.status_code == 422
    assert "Pick a date after the current deadline." in response.content.decode()
    assert not DeadlineExtension.objects.exists()


def test_a_date_for_the_whole_course_is_a_form_error(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = extend.post(
        client, target="course", requested_date=date(2026, 4, 1).isoformat()
    )

    assert response.status_code == 422
    assert COURSE_DATE_MESSAGE in response.content.decode()
    assert not DeadlineExtension.objects.exists()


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


def test_the_preview_names_the_zone_on_both_values(
    logged_in_client: Callable[[User], Client],
) -> None:
    SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = extend.post(client, preview="1", target=extend.item_target, days="3")

    assert response.status_code == 200
    text = " ".join(
        lxml.html.fromstring(response.content.decode()).text_content().split()
    )
    assert text == "Now: 20 Mar 2026, 23:59 SAST. After: 23 Mar 2026, 23:59 SAST."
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
        "ids": [str(revoke.extend.page.learner.pk)]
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


def test_the_dialog_previews_the_restored_deadline_with_its_zone(
    logged_in_client: Callable[[User], Client],
) -> None:
    SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    revoke, extension = _revoke_page(
        target_kind=ExtensionTarget.COLLECTION_ITEM, days=3
    )
    client = _admin(revoke.extend.page, logged_in_client)

    dialog = lxml.html.fromstring(revoke.open(client, extension).content.decode())

    (preview,) = dialog.cssselect("[data-testid=revoke-preview]")
    assert " ".join(preview.text_content().split()) == (
        "Now: 23 Mar 2026, 23:59 SAST. After: 20 Mar 2026, 23:59 SAST."
    )
    assert "Revoke the 3 days extension on Lift?" in dialog.text_content()


def test_the_dialog_says_when_the_item_becomes_overdue(
    logged_in_client: Callable[[User], Client],
) -> None:
    revoke, extension = _revoke_page(
        target_kind=ExtensionTarget.COLLECTION_ITEM, days=3
    )
    client = _admin(revoke.extend.page, logged_in_client)

    with time_machine.travel(datetime(2026, 3, 21, 12, 0, tzinfo=UTC), tick=False):
        dialog = lxml.html.fromstring(revoke.open(client, extension).content.decode())

    assert "Lift becomes overdue." in dialog.text_content()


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


def test_the_set_deadline_dialog_shows_the_default_and_use_default_first(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = _open_set(client, extend, str(extend.item.pk))

    dialog = lxml.html.fromstring(response.content.decode())
    assert "Deadline override" in dialog.text_content()
    (default,) = dialog.cssselect("[data-testid=deadline-default]")
    assert default.text_content() == "Default: 20 Mar 2026 (Course default)"
    radios = dialog.cssselect("input[type=radio][name=choice]")
    assert radios[0].get("value") == "default"
    assert "Current setting" in dialog.text_content()


def test_the_time_limit_dialog_has_no_time_field_and_names_the_relative_default(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    dialog = lxml.html.fromstring(
        _open_set(client, extend, "time_limit").content.decode()
    )

    assert not dialog.cssselect("input[name=due_time]")
    (default,) = dialog.cssselect("[data-testid=deadline-default]")
    assert default.text_content() == (
        "Default: 30 days after registration (Course default)"
    )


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
        "ids": [str(extend.page.learner.pk)]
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


def test_use_default_deletes_the_override(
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


def test_a_fixed_choice_without_a_date_answers_422_with_the_field_error(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    client = _admin(extend.page, logged_in_client)

    response = _post_set(
        client, extend, str(extend.item.pk), choice="fixed", reason="Typed reason"
    )

    assert response.status_code == 422
    content = response.content.decode()
    assert "A fixed deadline needs a date." in content
    assert "Typed reason" in content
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


@dataclass
class CardPage:
    """A learner's Courses tab and the registration deadline actions on its rows."""

    page: Page
    registration: LearnerCourseRegistration

    def url(self, action: str, registration_id: object | None = None) -> str:
        learner = self.page.learner
        pk = registration_id or self.registration.pk
        return (
            _interface_url(
                learner.organisation.slug,
                f"learners/{learner.pk}/__tabs/courses/__panels/courses/"
                f"__actions/{action}",
            )
            + f"?registration={pk}"
        )


def _card_page(cohort: Cohort | None = None) -> CardPage:
    page = _page(cohort)
    return CardPage(
        page, cast(LearnerCourseRegistration, page.record.learner_registration)
    )


def test_extend_from_the_card_writes_one_extension_on_the_current_record_with_two_registrations(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    card = CardPage(
        extend.page,
        cast(LearnerCourseRegistration, extend.page.record.learner_registration),
    )
    learner = card.page.learner
    cohort = cast(Cohort, CohortFactory(organisation=card.page.organisation))
    CohortMembershipFactory(cohort=cohort, learner=learner)
    cohort_registration = CohortCourseRegistrationFactory(
        cohort=cohort, course=card.page.record.course
    )
    cohort_record = cast(
        CourseProgress,
        CourseProgressFactory(
            learner=learner,
            course=card.page.record.course,
            learner_registration=None,
            cohort_registration=cohort_registration,
        ),
    )
    client = _admin(card.page, logged_in_client)
    url = card.url("registration_extend_deadline")
    dialog = lxml.html.fromstring(
        client.get(url, HTTP_HX_REQUEST="true").content.decode()
    )
    (state,) = dialog.cssselect("input[name=deadline_state]")

    response = client.post(
        url,
        {
            "deadline_state": state.get("value"),
            "registration": str(card.registration.pk),
            "target": "course",
            "days": "5",
        },
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 204
    assert DeadlineExtension.objects.filter(course_progress=cohort_record).count() == 1
    assert not DeadlineExtension.objects.filter(
        course_progress=card.page.record
    ).exists()


def test_the_card_extend_dialog_offers_the_whole_course_and_the_time_limit_by_days(
    logged_in_client: Callable[[User], Client],
) -> None:
    extend = _extend_page()
    registration = cast(
        LearnerCourseRegistration, extend.page.record.learner_registration
    )
    card = CardPage(extend.page, registration)
    client = _admin(extend.page, logged_in_client)

    dialog = lxml.html.fromstring(
        client.get(
            card.url("registration_extend_deadline"), HTTP_HX_REQUEST="true"
        ).content.decode()
    )

    options = [
        str(option.get("value"))
        for option in dialog.cssselect("select[name=target] option")
    ]
    assert options == ["course", "time_limit"]
    assert not dialog.cssselect("[name=requested_date]")


def test_pause_and_resume_from_the_card_use_the_current_record(
    logged_in_client: Callable[[User], Client],
) -> None:
    card = _card_page()
    client = _admin(card.page, logged_in_client)
    pause_url = card.url("registration_pause_course")
    dialog = lxml.html.fromstring(
        client.get(pause_url, HTTP_HX_REQUEST="true").content.decode()
    )
    (state,) = dialog.cssselect("input[name=deadline_state]")

    response = client.post(
        pause_url,
        {
            "deadline_state": state.get("value"),
            "registration": str(card.registration.pk),
        },
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 204
    assert CoursePause.objects.filter(course_progress=card.page.record).count() == 1
    resume = client.get(card.url("registration_resume_course"), HTTP_HX_REQUEST="true")
    assert resume.status_code == 200


def _retire_course(page: Page) -> None:
    Course._base_manager.filter(pk=page.record.course_id).update(
        retired_at=timezone.now()
    )


def _card_text(client: Client, card: CardPage) -> str:
    learner = card.page.learner
    url = _interface_url(
        learner.organisation.slug, f"learners/{learner.pk}/__tabs/courses"
    )
    (row,) = _get_document(client, url).cssselect("table tbody tr")
    return str(row.text_content())


def test_the_card_offers_extend_and_pause_on_a_live_course_but_not_a_retired_one(
    logged_in_client: Callable[[User], Client],
) -> None:
    card = _card_page()
    client = _admin(card.page, logged_in_client)
    live = _card_text(client, card)

    _retire_course(card.page)
    retired = _card_text(client, card)

    assert "Extend deadline" in live
    assert "Pause course" in live
    assert "Retired" in retired
    assert "Extend deadline" not in retired
    assert "Pause course" not in retired


def test_the_card_still_offers_resume_on_a_retired_course_that_is_paused(
    logged_in_client: Callable[[User], Client],
) -> None:
    card = _card_page()
    CoursePauseFactory(course_progress=card.page.record)
    _retire_course(card.page)
    client = _admin(card.page, logged_in_client)

    text = _card_text(client, card)
    resume = client.get(card.url("registration_resume_course"), HTTP_HX_REQUEST="true")

    assert "Resume course" in text
    assert "Extend deadline" not in text
    assert NOT_OFFERED_MESSAGE not in resume.content.decode()


@pytest.mark.parametrize(
    "action", ["registration_extend_deadline", "registration_pause_course"]
)
def test_the_card_refuses_extend_and_pause_on_a_retired_course(
    action: str, logged_in_client: Callable[[User], Client]
) -> None:
    card = _card_page()
    _retire_course(card.page)
    client = _admin(card.page, logged_in_client)

    response = client.post(
        card.url(action),
        {
            "deadline_state": ":",
            "registration": str(card.registration.pk),
            "target": "course",
            "days": "5",
        },
        HTTP_HX_REQUEST="true",
    )

    assert NOT_OFFERED_MESSAGE in response.content.decode()
    assert not CoursePause.objects.exists()
    assert not DeadlineExtension.objects.exists()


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


def test_a_registration_of_another_learner_answers_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    card = _card_page()
    stranger = _card_page()
    client = _admin(card.page, logged_in_client)

    response = client.get(
        card.url("registration_extend_deadline", stranger.registration.pk),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


def _registration_through_another_cohort(
    page: Page,
) -> tuple[Cohort, CohortCourseRegistration]:
    """The page's learner in a second cohort, registered through it for a new course,
    with a record of that course."""
    cohort = cast(Cohort, CohortFactory(organisation=page.organisation))
    CohortMembershipFactory(cohort=cohort, learner=page.learner)
    course = CourseFactory()
    registration = cast(
        CohortCourseRegistration,
        CohortCourseRegistrationFactory(cohort=cohort, course=course),
    )
    CourseProgressFactory(
        learner=page.learner,
        course=course,
        learner_registration=None,
        cohort_registration=registration,
    )
    return cohort, registration


def test_a_registration_through_a_cohort_the_educator_cannot_see_answers_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    own = cast(Cohort, CohortFactory(organisation=OrganisationFactory()))
    card = _card_page(own)
    _other, hidden = _registration_through_another_cohort(card.page)
    client = _client(logged_in_client, "cohort_admin", own)

    response = client.get(
        card.url("registration_pause_course", hidden.pk), HTTP_HX_REQUEST="true"
    )

    assert response.status_code == 404


def _deactivate_registration(page: Page) -> None:
    LearnerCourseRegistration.objects.filter(
        pk=page.record.learner_registration_id
    ).update(is_active=False)


def _deactivate_learner(page: Page) -> None:
    Learner.objects.filter(pk=page.learner.pk).update(is_active=False)


INACTIVE = pytest.mark.parametrize(
    "deactivate",
    [_deactivate_registration, _deactivate_learner],
    ids=["deactivated-registration", "inactive-learner"],
)


@INACTIVE
def test_the_card_offers_no_extend_or_pause_when_inactive(
    deactivate: Callable[[Page], None],
    logged_in_client: Callable[[User], Client],
) -> None:
    card = _card_page()
    deactivate(card.page)
    client = _admin(card.page, logged_in_client)

    text = _card_text(client, card)

    assert "Extend deadline" not in text
    assert "Pause course" not in text


def test_the_course_page_offers_no_extend_or_pause_for_an_inactive_learner(
    logged_in_client: Callable[[User], Client],
) -> None:
    page = _extend_page().page
    _deactivate_learner(page)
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
