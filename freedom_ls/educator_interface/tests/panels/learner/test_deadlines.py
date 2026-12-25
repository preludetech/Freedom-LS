"""The learner course page's Deadlines panel: educator_interface/panels/learner/deadlines.py."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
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
from freedom_ls.deadlines.capabilities import CHANGE_DEADLINES, VIEW_DEADLINES
from freedom_ls.deadlines.factories import (
    CohortDeadlineOverrideFactory,
    CoursePauseFactory,
    LearnerDeadlineOverrideFactory,
    SiteDeadlineConfigFactory,
)
from freedom_ls.deadlines.models import DeadlineKind
from freedom_ls.deadlines.resolver import (
    CourseDeadlines,
    DeadlineSource,
    ResolvedDeadline,
)
from freedom_ls.educator_interface.panels.learner.deadline_actions import (
    NO_DEADLINE_TEXT,
    SOURCE_LABELS,
)
from freedom_ls.educator_interface.panels.learner.deadlines import (
    LearnerCourseDeadlinesTable,
    deadline_rows,
)
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _interface_url,
)
from freedom_ls.learner_management.capabilities import roles_granting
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
    assert row[2] == SOURCE_LABELS[DeadlineSource.CONTENT]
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
    assert row[2] == SOURCE_LABELS[DeadlineSource.COHORT_REGISTRATION]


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
    assert row[2] == SOURCE_LABELS[DeadlineSource.LEARNER]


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
    assert row[:3] == [
        "Thrust",
        NO_DEADLINE_TEXT,
        SOURCE_LABELS[DeadlineSource.LEARNER],
    ]


def test_an_item_with_no_deadline_gets_no_row(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory()
    _item(course, "Undated", 0)
    record = _record(_learner(organisation), course)
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)

    document = _get_document(client, _url(organisation, record))

    assert _panel_rows(document) == [[LearnerCourseDeadlinesTable.empty_message]]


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

    # The status cell is empty unless the item is overdue.
    flagged = {row[0]: bool(row[4]) for row in _panel_rows(document)}
    assert flagged == {"Late": True, "Done": False, "Future": False}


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

    (row,) = deadline_rows(
        deadlines, {item_id: "Lift"}, set(), NOW, course_complete=False
    )

    assert "3 days" in row.shift_text


def test_a_passed_time_limit_is_not_overdue_once_the_course_is_complete() -> None:
    deadlines = CourseDeadlines(
        items={},
        time_limit=ResolvedDeadline(
            due_at=NOW - timedelta(days=1), source=DeadlineSource.CONTENT
        ),
        zone=ZoneInfo("UTC"),
    )

    (row,) = deadline_rows(deadlines, {}, set(), NOW, course_complete=True)

    assert row.is_overdue is False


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


def _pause_line(document: lxml.html.HtmlElement) -> str:
    (line,) = document.cssselect("[data-testid=pause-line]")
    return " ".join(line.text_content().split())


def _is_paused(document: lxml.html.HtmlElement) -> bool:
    (line,) = document.cssselect("[data-testid=pause-line]")
    return bool(line.get("data-paused") == "true")


def _policy_values(
    logged_in_client: Callable[[User], Client],
    organisation: Organisation,
    record: CourseProgress,
) -> list[str]:
    """The pause policy panel's values: may pause, pauses allowed, longest
    pause and pauses used."""
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)
    response = client.get(_url(organisation, record))
    assert response.status_code == 200
    return [row.value for row in response.context["policy_rows"]]


def _pause_notes(document: lxml.html.HtmlElement) -> list[str | None]:
    """Which of the lines about staff pauses and the limit the page shows."""
    return [
        note.get("data-testid")
        for note in document.cssselect("[data-testid^=pause-note-]")
    ]


def _paused_page(
    logged_in_client: Callable[[User], Client],
    role: str = "organisation_admin",
    **pause: object,
) -> lxml.html.HtmlElement:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation), CourseFactory())
    CoursePauseFactory(course_progress=record, **pause)
    client = _client_with_role(logged_in_client, role, organisation)
    return _get_document(client, _url(organisation, record))


def test_a_paused_course_shows_since_the_start_with_the_zone(
    logged_in_client: Callable[[User], Client],
) -> None:
    started = datetime(2026, 3, 9, 8, 30, tzinfo=UTC)

    document = _paused_page(logged_in_client, started_at=started, reason="")

    assert "9 Mar 2026, 08:30 UTC" in _pause_line(document)


def test_the_pause_start_shows_in_the_site_zone_not_utc(
    logged_in_client: Callable[[User], Client],
) -> None:
    """The pause start used to print in UTC while the deadlines beside it read in the
    site zone."""
    SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    started = datetime(2026, 3, 9, 8, 30, tzinfo=UTC)

    document = _paused_page(logged_in_client, started_at=started, reason="")

    assert "9 Mar 2026, 10:30 SAST" in _pause_line(document)


def test_a_planned_resume_shows_its_date_with_no_time(
    logged_in_client: Callable[[User], Client],
) -> None:
    document = _paused_page(
        logged_in_client, planned_resume_on=date(2099, 3, 20), reason=""
    )

    line = _pause_line(document)
    assert "20 Mar 2099" in line
    assert "20 Mar 2099," not in line


def test_a_pause_with_no_recorded_actor_reads_system(
    logged_in_client: Callable[[User], Client],
) -> None:
    document = _paused_page(logged_in_client, started_by=None)

    assert "System" in _pause_line(document)


def test_a_pause_names_the_educator_who_made_it(
    logged_in_client: Callable[[User], Client],
) -> None:
    educator = cast(User, UserFactory(first_name="Grace", last_name="Hopper"))

    document = _paused_page(logged_in_client, started_by=educator)

    assert "Grace Hopper" in _pause_line(document)


def test_the_pause_reason_shows_to_a_holder_of_change_deadlines(
    logged_in_client: Callable[[User], Client],
) -> None:
    document = _paused_page(logged_in_client, reason="Surgery")

    assert "Surgery" in _pause_line(document)


def test_the_pause_reason_is_hidden_from_a_viewer_without_change_deadlines(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    record = _record(_learner(organisation, cohort), CourseFactory())
    CoursePauseFactory(course_progress=record, reason="Surgery")
    client = _client_with_role(logged_in_client, "cohort_viewer", cohort)

    document = _get_document(client, _url(organisation, record))

    assert "Surgery" not in document.text_content()
    assert _is_paused(document)
    assert _pause_notes(document) == ["pause-note-staff"]


def test_a_viewer_on_their_own_record_is_told_what_staff_can_do(
    logged_in_client: Callable[[User], Client],
) -> None:
    """Holding change_deadlines does not let anyone pause their own course past the
    limit."""
    organisation = OrganisationFactory()
    user = cast(User, UserFactory(staff=True))
    assign_object_role(user, organisation, "organisation_admin")
    learner = cast(Learner, LearnerFactory(organisation=organisation, user=user))
    record = _record(learner, CourseFactory())
    client = logged_in_client(user)

    document = _get_document(client, _url(organisation, record))

    assert _pause_notes(document) == ["pause-note-staff"]


def test_a_course_that_is_not_paused_says_so(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation), CourseFactory())
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)

    document = _get_document(client, _url(organisation, record))

    assert not _is_paused(document)


def test_the_policy_shows_the_limits_and_the_pauses_used(
    logged_in_client: Callable[[User], Client],
) -> None:
    SiteDeadlineConfigFactory(learners_may_pause="on", max_pauses=3, max_pause_days=14)
    organisation = OrganisationFactory()
    record = _record(_learner(organisation), CourseFactory())
    CoursePauseFactory(
        course_progress=record,
        started_at=NOW - timedelta(days=10),
        ended_at=NOW - timedelta(days=9),
    )
    client = _client_with_role(logged_in_client, "organisation_admin", organisation)

    response = client.get(_url(organisation, record))

    assert [row.value for row in response.context["policy_rows"]] == [
        "Yes",
        "3",
        "14 days",
        "1",
    ]
    document = lxml.html.fromstring(response.content.decode())
    assert _pause_notes(document) == ["pause-note-you"]


def test_learners_may_not_pause_when_the_pause_count_has_no_limit(
    logged_in_client: Callable[[User], Client],
) -> None:
    SiteDeadlineConfigFactory(learners_may_pause="on", max_pauses=0)
    organisation = OrganisationFactory()
    record = _record(_learner(organisation), CourseFactory())
    may_pause, *_ = _policy_values(logged_in_client, organisation, record)

    assert may_pause == "No"


def test_pauses_used_counts_staff_pauses_when_learners_may_not_pause(
    logged_in_client: Callable[[User], Client],
) -> None:
    """Pauses used counts the record's pauses whatever the self-pause setting. It used
    to read 0 on a course where learners may not pause, even after a staff pause."""
    SiteDeadlineConfigFactory(learners_may_pause="off")
    organisation = OrganisationFactory()
    record = _record(_learner(organisation), CourseFactory())
    CoursePauseFactory(
        course_progress=record,
        started_at=NOW - timedelta(days=10),
        ended_at=NOW - timedelta(days=9),
    )
    *_, pauses_used = _policy_values(logged_in_client, organisation, record)

    assert pauses_used == "1"


def test_a_policy_with_no_limits_says_no_limit(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation), CourseFactory())
    _, allowed, longest, _ = _policy_values(logged_in_client, organisation, record)

    assert (allowed, longest) == ("No limit", "No limit")
