"""The learner course page's registration actions and the quick view's buttons:
educator_interface/panels/learner/course_registration_actions.py."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import cast

import lxml.html
import pytest

from django.http import HttpResponse
from django.test import Client
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.educator_interface.events import LEARNER_CHANGED, REGISTRATION_CHANGED
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _get_quick_view,
    _interface_url,
    organisation_admin_viewer,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import LearnerCourseRegistration
from freedom_ls.learner_management.queries import learner_for_course
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.utils import ensure_course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.panel_triggers import trigger_url
from freedom_ls.tests.retire import retired

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("mock_site_context")]

ClientFor = Callable[[User], Client]

PANEL = "__panels/registration"


def _individual_record(**registration_fields: object) -> CourseProgress:
    organisation = cast(Organisation, OrganisationFactory())
    learner = LearnerFactory(organisation=organisation)
    course = CourseFactory()
    registration = LearnerCourseRegistrationFactory(
        learner=learner, course=course, **registration_fields
    )
    return cast(
        CourseProgress,
        CourseProgressFactory(
            learner=learner, course=course, learner_registration=registration
        ),
    )


def _cohort_record() -> CourseProgress:
    organisation = cast(Organisation, OrganisationFactory())
    learner = LearnerFactory(organisation=organisation)
    cohort = CohortFactory(organisation=organisation, name="Night class")
    CohortMembershipFactory(cohort=cohort, learner=learner)
    course = CourseFactory(title="Algebra")
    registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
    return cast(
        CourseProgress,
        CourseProgressFactory(
            learner=learner,
            course=course,
            learner_registration=None,
            cohort_registration=registration,
        ),
    )


def _admin(record: CourseProgress, logged_in_client: ClientFor) -> Client:
    return logged_in_client(organisation_admin_viewer(record.learner.organisation))


def _url(record: CourseProgress, suffix: str = "") -> str:
    return _interface_url(
        record.learner.organisation.slug, f"learner-courses/{record.pk}{suffix}"
    )


def _action_url(record: CourseProgress, action: str) -> str:
    return _url(record, f"/{PANEL}/__actions/{action}")


def _action_names(element: lxml.html.HtmlElement) -> list[str]:
    return [
        str(trigger_url(trigger)).split("/__actions/")[-1]
        for trigger in element.cssselect("a[aria-haspopup='dialog'][hx-get]")
    ]


def _registration_panel(
    client: Client, record: CourseProgress
) -> list[lxml.html.HtmlElement]:
    document = _get_document(client, _url(record))
    return list(document.cssselect("section[data-panel='registration']"))


def _quick_view(client: Client, record: CourseProgress) -> lxml.html.HtmlElement:
    response = _get_quick_view(
        client, record.learner.organisation, f"learner-courses/{record.pk}"
    )
    assert response.status_code == 200
    return lxml.html.fromstring(response.content.decode())


def _post(client: Client, url: str, **data: str) -> HttpResponse:
    return cast(HttpResponse, client.post(url, data, HTTP_HX_REQUEST="true"))


def test_the_registration_panel_offers_restart_messaging_and_deactivate(
    logged_in_client: ClientFor,
) -> None:
    record = _individual_record()
    client = _admin(record, logged_in_client)

    (panel,) = _registration_panel(client, record)

    text = " ".join(panel.text_content().split())
    assert "Registered through Individual registration" in text
    assert _action_names(panel) == [
        "restart_course",
        "registration_messaging_settings",
        "deactivate_registration",
    ]
    assert not any(
        "?" in str(trigger_url(t)) for t in panel.cssselect("a[aria-haspopup='dialog']")
    )


def test_a_cohort_run_offers_only_restart(logged_in_client: ClientFor) -> None:
    record = _cohort_record()
    client = _admin(record, logged_in_client)

    (panel,) = _registration_panel(client, record)

    assert "Night class" in panel.text_content()
    assert _action_names(panel) == ["restart_course"]


def test_a_viewer_who_may_take_no_action_sees_no_registration_panel(
    logged_in_client: ClientFor,
) -> None:
    record = _individual_record()
    viewer = cast(User, UserFactory(staff=True))
    cohort = CohortFactory(organisation=record.learner.organisation)
    CohortMembershipFactory(cohort=cohort, learner=record.learner)
    assign_object_role(viewer, cohort, "cohort_viewer")
    client = logged_in_client(viewer)

    assert _registration_panel(client, record) == []
    assert client.get(_url(record, f"/{PANEL}")).status_code == 404


def test_an_inactive_registration_opens_with_the_inactive_badge_and_reactivate(
    logged_in_client: ClientFor,
) -> None:
    record = _individual_record(is_active=False)
    client = _admin(record, logged_in_client)

    document = _get_document(client, _url(record))

    (figures,) = document.cssselect("section[data-panel='figures']")
    assert "Inactive" in figures.text_content()
    assert "Earlier run" not in figures.text_content()
    (panel,) = document.cssselect("section[data-panel='registration']")
    assert _action_names(panel) == ["reactivate_registration"]
    assert "Inactive" in _quick_view(client, record).text_content()


def test_deactivating_from_the_page_names_the_learner_and_record_and_still_opens(
    logged_in_client: ClientFor,
) -> None:
    record = _individual_record()
    client = _admin(record, logged_in_client)

    response = _post(client, _action_url(record, "deactivate_registration"))

    assert response.status_code == 204
    ids = [str(record.learner_id), str(record.pk)]
    events = json.loads(response["HX-Trigger"])
    assert events[REGISTRATION_CHANGED] == {"ids": ids}
    assert events[LEARNER_CHANGED] == {"ids": ids}
    refreshed = client.get(_url(record, f"/{PANEL}"), HTTP_HX_REQUEST="true")
    assert _action_names(lxml.html.fromstring(refreshed.content.decode())) == [
        "reactivate_registration"
    ]


def test_restarting_from_the_page_leaves_an_earlier_run_with_no_registration_panel(
    logged_in_client: ClientFor,
) -> None:
    record = _individual_record()
    client = _admin(record, logged_in_client)

    response = _post(
        client,
        _action_url(record, "restart_course"),
        reason="Fresh start",
        current_registration=str(record.learner_registration_id),
    )

    assert response.status_code == 204
    assert _registration_panel(client, record) == []
    refreshed = client.get(_url(record, f"/{PANEL}"), HTTP_HX_REQUEST="true")
    assert refreshed.status_code == 200
    (section,) = lxml.html.fromstring(refreshed.content.decode()).cssselect(
        "section[data-panel='registration']"
    )
    assert section.get("hidden") is not None
    assert _action_names(section) == []


@pytest.mark.parametrize(
    "action",
    ["restart_course", "deactivate_registration", "registration_messaging_settings"],
)
def test_a_dialog_left_open_over_a_restart_is_refused_and_changes_nothing(
    action: str, logged_in_client: ClientFor
) -> None:
    record = _individual_record()
    client = _admin(record, logged_in_client)
    restart_course(
        record.learner, record.course, actor=UserFactory(), reason="Fresh start"
    )

    opened = client.get(_action_url(record, action), HTTP_HX_REQUEST="true")
    submitted = _post(
        client,
        _action_url(record, action),
        reason="Again",
        current_registration=str(record.learner_registration_id),
        learner_to_course_peer="",
    )

    assert opened.status_code == 422
    assert submitted.status_code == 422
    assert (
        LearnerCourseRegistration.objects.filter(
            learner=record.learner, is_active=True, superseded_at__isnull=True
        ).count()
        == 1
    )
    assert LearnerCourseRegistration.objects.filter(learner=record.learner).count() == 2


def test_reactivate_on_a_superseded_registration_is_refused(
    logged_in_client: ClientFor,
) -> None:
    record = _individual_record(is_active=False, superseded_at=timezone.now())
    client = _admin(record, logged_in_client)

    response = _post(client, _action_url(record, "reactivate_registration"))

    assert response.status_code == 422
    assert not LearnerCourseRegistration.objects.get(
        pk=record.learner_registration_id
    ).is_active


def test_another_organisations_record_is_refused(logged_in_client: ClientFor) -> None:
    record = _individual_record(is_active=False)
    other = _individual_record()
    client = _admin(other, logged_in_client)

    response = client.get(
        _interface_url(other.learner.organisation.slug, f"learner-courses/{record.pk}")
    )

    assert response.status_code == 404


def test_the_quick_view_offers_every_page_action_in_order(
    logged_in_client: ClientFor,
) -> None:
    record = _individual_record()
    client = _admin(record, logged_in_client)

    frame = _quick_view(client, record)

    (group,) = frame.cssselect("[data-testid='quick-view-actions']")
    assert _action_names(group) == [
        "extend_deadline",
        "pause_course",
        "restart_course",
        "registration_messaging_settings",
        "deactivate_registration",
    ]
    document = _get_document(client, _url(record))
    page_urls = {
        str(trigger_url(t))
        for t in document.cssselect("a[aria-haspopup='dialog'][hx-get]")
    }
    assert {
        str(trigger_url(t))
        for t in group.cssselect("a[aria-haspopup='dialog'][hx-get]")
    } <= page_urls


def test_the_quick_view_of_an_earlier_run_has_no_buttons(
    logged_in_client: ClientFor,
) -> None:
    record = _individual_record()
    client = _admin(record, logged_in_client)
    restart_course(
        record.learner, record.course, actor=UserFactory(), reason="Fresh start"
    )

    frame = _quick_view(client, record)

    assert frame.cssselect("[data-testid='quick-view-actions']") == []


def test_the_quick_view_refetches_on_learner_and_registration_changes(
    logged_in_client: ClientFor,
) -> None:
    record = _individual_record()
    client = _admin(record, logged_in_client)

    frame = _quick_view(client, record)

    (root,) = frame.xpath("descendant-or-self::*[@data-refresh-events]")
    assert set(root.get("data-refresh-events").split()) == {
        LEARNER_CHANGED,
        REGISTRATION_CHANGED,
    }


def _quick_view_actions(client: Client, record: CourseProgress) -> list[str]:
    return _action_names(_quick_view(client, record))


def test_a_paused_run_offers_resume_in_place_of_pause(
    logged_in_client: ClientFor,
) -> None:
    record = _individual_record()
    CoursePauseFactory(course_progress=record)
    client = _admin(record, logged_in_client)

    names = _quick_view_actions(client, record)

    assert names[:2] == ["extend_deadline", "resume_course"]
    assert "pause_course" not in names


@pytest.mark.parametrize(
    ("paused", "expected"),
    [
        (True, ["resume_course"]),
        (False, []),
    ],
)
def test_a_retired_course_offers_no_restart_or_new_deadline_change(
    logged_in_client: ClientFor, paused: bool, expected: list[str]
) -> None:
    record = _individual_record()
    if paused:
        CoursePauseFactory(course_progress=record)
    retired(record.course)
    client = _admin(record, logged_in_client)

    assert _quick_view_actions(client, record) == [
        *expected,
        "registration_messaging_settings",
        "deactivate_registration",
    ]


def test_only_the_cohort_run_the_work_is_recorded_under_offers_restart(
    logged_in_client: ClientFor,
) -> None:
    record = _cohort_record()
    learner = record.learner
    other_cohort = CohortFactory(organisation=learner.organisation)
    CohortMembershipFactory(cohort=other_cohort, learner=learner)
    other_registration = CohortCourseRegistrationFactory(
        cohort=other_cohort, course=record.course
    )
    other = ensure_course_progress_record(learner, record.course, other_registration)
    resolved = learner_for_course(learner.user, record.course)
    assert resolved is not None
    client = _admin(record, logged_in_client)

    offering = [
        candidate.cohort_registration_id
        for candidate in (record, other)
        if "restart_course" in _quick_view_actions(client, candidate)
    ]

    assert offering == [resolved.registration.pk]


def test_an_inactive_registration_of_an_unavailable_course_offers_no_reactivate(
    logged_in_client: ClientFor,
) -> None:
    record = _individual_record(is_active=False)
    record.course.organisations.set([cast(Organisation, OrganisationFactory())])
    client = _admin(record, logged_in_client)

    assert _quick_view_actions(client, record) == []
    assert _registration_panel(client, record) == []
