"""The learner course page's Deadlines panel: educator_interface/panels/learner/deadlines.py."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import cast
from uuid import uuid4
from zoneinfo import ZoneInfo

import lxml.html
import pytest
import time_machine

from django.contrib.auth.models import Permission
from django.contrib.sites.models import Site
from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem, Course, Topic
from freedom_ls.deadlines.factories import (
    CohortDeadlineOverrideFactory,
    LearnerDeadlineOverrideFactory,
)
from freedom_ls.deadlines.models import DeadlineKind
from freedom_ls.deadlines.resolver import (
    CourseDeadlines,
    DeadlineSource,
    ResolvedDeadline,
)
from freedom_ls.educator_interface.panels.learner.deadlines import deadline_rows
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _interface_url,
)
from freedom_ls.learner_management.capabilities import (
    CHANGE_DEADLINES,
    VIEW_DEADLINES,
    roles_granting,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.tests.helpers import earlier_run_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.reports.tests.helpers import topic_progress
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.site_aware_models.factories import SiteTimeZoneConfigFactory

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("mock_site_context")]

NOW = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)
PANEL = "#learner_course_deadlines-table"


def _learner(organisation: Organisation, cohort: Cohort | None = None) -> Learner:
    learner = cast(
        Learner,
        LearnerFactory(
            organisation=organisation,
            user__first_name="Ada",
            user__last_name="Lovelace",
        ),
    )
    if cohort is not None:
        CohortMembershipFactory(cohort=cohort, learner=learner)
    return learner


def _item(
    course: Course, title: str, order: int, **due: object
) -> ContentCollectionItem:
    return cast(
        ContentCollectionItem,
        ContentCollectionItemFactory(
            collection_object=course,
            child_object=TopicFactory(title=title),
            order=order,
            **due,
        ),
    )


def _record(learner: Learner, course: Course) -> CourseProgress:
    return cast(CourseProgress, CourseProgressFactory(learner=learner, course=course))


def _client_with_role(
    logged_in_client: Callable[[User], Client],
    role: str,
    target: Organisation | Cohort,
) -> Client:
    user = cast(User, UserFactory(staff=True))
    assign_object_role(user, target, role)
    return logged_in_client(user)


def _url(organisation: Organisation, record: CourseProgress) -> str:
    return _interface_url(organisation.slug, f"learner-courses/{record.pk}")


def _panel_rows(document: lxml.html.HtmlElement) -> list[list[str]]:
    return [
        [" ".join(cell.text_content().split()) for cell in row.cssselect("td")]
        for row in document.cssselect(f"{PANEL} table tbody tr")
    ]


def test_the_deadline_permissions_are_granted_to_the_expected_roles(
    mock_site_context: Site,
) -> None:
    assert roles_granting(VIEW_DEADLINES, mock_site_context) == {
        "site_admin",
        "organisation_admin",
        "cohort_admin",
        "cohort_viewer",
    }
    assert roles_granting(CHANGE_DEADLINES, mock_site_context) == {
        "site_admin",
        "organisation_admin",
        "cohort_admin",
    }


def test_the_deadline_permission_rows_exist_after_migrate() -> None:
    codenames = set(
        Permission.objects.filter(
            content_type__app_label="freedom_ls_deadlines"
        ).values_list("codename", flat=True)
    )

    assert {"view_deadlines", "change_deadlines"} <= codenames


def test_a_content_default_shows_the_course_default_source(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory()
    _item(course, "Lift", 0, due_date=date(2026, 3, 20))
    record = _record(_learner(organisation), course)
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)

    document = _get_document(client, _url(organisation, record))

    (row,) = _panel_rows(document)
    assert row[0] == "Lift"
    assert row[2] == "Course default"
    assert row[1] == "20 Mar 2026, 23:59 UTC"


def test_a_cohort_override_shows_the_cohort_source(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    registration = CohortCourseRegistrationFactory(cohort=cohort)
    item = _item(registration.course, "Drag", 0, due_date=date(2026, 3, 20))
    CohortDeadlineOverrideFactory(
        cohort_registration=registration,
        collection_item=item,
        kind=DeadlineKind.FIXED,
        due_date=date(2026, 3, 25),
        due_days_after_registration=None,
    )
    learner = _learner(organisation, cohort)
    record = cast(
        CourseProgress,
        CourseProgressFactory(
            learner=learner,
            course=registration.course,
            cohort_registration=registration,
            learner_registration=None,
        ),
    )
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)

    document = _get_document(client, _url(organisation, record))

    (row,) = _panel_rows(document)
    assert row[2] == "Cohort"


def test_a_learner_override_shows_the_this_learner_source(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory()
    item = _item(course, "Thrust", 0, due_date=date(2026, 3, 20))
    record = _record(_learner(organisation), course)
    LearnerDeadlineOverrideFactory(
        course_progress=record,
        collection_item=item,
        kind=DeadlineKind.FIXED,
        due_date=date(2026, 3, 22),
        due_days_after_registration=None,
    )
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)

    document = _get_document(client, _url(organisation, record))

    (row,) = _panel_rows(document)
    assert row[2] == "This learner"


def test_an_override_to_no_deadline_still_gets_a_row(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory()
    item = _item(course, "Thrust", 0, due_date=date(2026, 3, 20))
    record = _record(_learner(organisation), course)
    LearnerDeadlineOverrideFactory(
        course_progress=record,
        collection_item=item,
        kind=DeadlineKind.NONE,
        due_days_after_registration=None,
    )
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)

    document = _get_document(client, _url(organisation, record))

    (row,) = _panel_rows(document)
    assert row[:3] == ["Thrust", "No deadline", "This learner"]


def test_an_item_with_no_deadline_gets_no_row(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory()
    _item(course, "Undated", 0)
    record = _record(_learner(organisation), course)
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)

    document = _get_document(client, _url(organisation, record))

    assert _panel_rows(document) == [["No deadlines."]]


def test_the_time_limit_follows_the_items(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory(time_limit_days=30)
    _item(course, "Lift", 0, due_date=date(2026, 3, 20))
    record = _record(_learner(organisation), course)
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)

    document = _get_document(client, _url(organisation, record))

    assert [row[0] for row in _panel_rows(document)] == ["Lift", "Time limit"]


def test_times_are_in_the_site_zone_with_its_name(
    logged_in_client: Callable[[User], Client],
) -> None:
    SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    organisation = OrganisationFactory()
    course = CourseFactory()
    _item(course, "Lift", 0, due_date=date(2026, 3, 20))
    record = _record(_learner(organisation), course)
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)

    document = _get_document(client, _url(organisation, record))

    (row,) = _panel_rows(document)
    assert "SAST" in row[1]


def test_a_past_incomplete_item_is_overdue_and_a_completed_one_is_not(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory()
    _item(course, "Late", 0, due_date=date(2026, 3, 1))
    done = _item(course, "Done", 1, due_date=date(2026, 3, 1))
    _item(course, "Future", 2, due_date=date(2026, 3, 30))
    record = _record(_learner(organisation), course)
    topic_progress(record, cast(Topic, done.child), complete_time=NOW)
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)

    with time_machine.travel(NOW, tick=False):
        document = _get_document(client, _url(organisation, record))

    statuses = {row[0]: row[4] for row in _panel_rows(document)}
    assert statuses == {"Late": "Overdue", "Done": "", "Future": ""}


def test_a_shifted_deadline_names_the_shift_in_days() -> None:
    item_id = uuid4()
    resolved = ResolvedDeadline(
        due_at=datetime(2026, 3, 20, 23, 59, tzinfo=UTC),
        source=DeadlineSource.CONTENT,
        shift_days=3,
    )
    deadlines = CourseDeadlines(
        items={item_id: resolved},
        time_limit=ResolvedDeadline(due_at=None, source=None),
        zone=ZoneInfo("UTC"),
    )

    (row,) = deadline_rows(deadlines, {item_id: "Lift"}, set(), NOW)

    assert row.shift_text == "moved by 3 days"


def test_a_cohort_viewer_sees_the_panel_on_a_learner_of_their_cohort(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    course = CourseFactory()
    _item(course, "Lift", 0, due_date=date(2026, 3, 20))
    record = _record(_learner(organisation, cohort), course)
    client = _client_with_role(logged_in_client, "cohort_viewer", cohort)

    document = _get_document(client, _url(organisation, record))

    assert document.cssselect(PANEL)
    assert [row[0] for row in _panel_rows(document)] == ["Lift"]


def test_a_viewer_without_view_deadlines_gets_no_panel(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory()
    _item(course, "Lift", 0, due_date=date(2026, 3, 20))
    record = _record(_learner(organisation), course)
    client = _client_with_role(logged_in_client, "mark_moderator", organisation)

    document = _get_document(client, _url(organisation, record))

    assert not document.cssselect(PANEL)


def test_a_cohort_admin_of_another_cohort_gets_404_for_the_page(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    own = CohortFactory(organisation=organisation)
    other = CohortFactory(organisation=organisation)
    course = CourseFactory()
    record = _record(_learner(organisation, own), course)
    client = _client_with_role(logged_in_client, "cohort_admin", other)

    assert client.get(_url(organisation, record)).status_code == 404


def test_an_earlier_run_page_shows_its_own_deadlines(
    logged_in_client: Callable[[User], Client],
) -> None:
    course = CourseFactory()
    _item(course, "Lift", 0, due_date=date(2026, 3, 20))
    earlier = earlier_run_record(cohort=False, course=course)
    organisation = earlier.learner.organisation
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)

    document = _get_document(client, _url(organisation, earlier))

    assert [row[0] for row in _panel_rows(document)] == ["Lift"]
