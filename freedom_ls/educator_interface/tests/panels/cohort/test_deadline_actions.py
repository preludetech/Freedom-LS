"""The cohort Courses tab's Edit deadlines and Extend for cohort actions and Deadlines column:
educator_interface/panels/cohort/deadline_actions.py."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, cast

import lxml.html
import pytest
from panel_framework.bulk_runs import run_bulk_action
from panel_framework.models import BulkActionRun, RunStatus
from pytest_django.fixtures import SettingsWrapper

from django.test import Client
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import REASON_LENGTH, AuditLogEntry
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CourseVisibility,
)
from freedom_ls.deadlines.actions import DeadlineActionCode, DeadlineActionError
from freedom_ls.deadlines.factories import (
    CohortDeadlineOverrideFactory,
    LearnerDeadlineOverrideFactory,
)
from freedom_ls.deadlines.forms import DAYS_RANGE_MESSAGE
from freedom_ls.deadlines.models import (
    CohortDeadlineOverride,
    DeadlineExtension,
    DeadlineKind,
)
from freedom_ls.deadlines.overrides import set_cohort_deadline_override
from freedom_ls.deadlines.resolver import (
    DeadlineSource,
    DeadlineValue,
    course_deadlines,
)
from freedom_ls.educator_interface.events import COHORT_CHANGED, REGISTRATION_CHANGED
from freedom_ls.educator_interface.panels.cohort import deadline_actions
from freedom_ls.educator_interface.panels.cohort.deadline_actions import (
    BACKGROUND_LINE,
)
from freedom_ls.educator_interface.panels.learner.bulk_actions import (
    ExtendDeadlineBulkAction,
)
from freedom_ls.educator_interface.panels.learner.deadline_actions import (
    INHERITED_PLACES,
)
from freedom_ls.educator_interface.tests.helpers import (
    _cohort_url,
    _grant,
    _list_items,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
)
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.tests.helpers import earlier_run_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.retire import retire

if TYPE_CHECKING:
    from django.test.client import _MonkeyPatchedWSGIResponse

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("mock_site_context")]

DUE = date(2026, 3, 20)


@dataclass
class CohortCourse:
    """A cohort registered for a course with two dated items and a time limit."""

    cohort: Cohort
    registration: CohortCourseRegistration
    course: Course
    first: ContentCollectionItem
    second: ContentCollectionItem

    def url(self, action: str = "edit_cohort_deadlines") -> str:
        return _cohort_url(
            self.cohort.organisation, self.cohort, f"/__tabs/courses/__actions/{action}"
        )

    def open(self, client: Client) -> _MonkeyPatchedWSGIResponse:
        return client.get(
            f"{self.url()}?registration={self.registration.pk}", HTTP_HX_REQUEST="true"
        )

    def post(self, client: Client, **fields: str) -> _MonkeyPatchedWSGIResponse:
        return client.post(
            self.url(),
            {"registration": str(self.registration.pk), **fields},
            HTTP_HX_REQUEST="true",
        )

    def add_learner(self, **progress: object) -> CourseProgress:
        learner = cast(Learner, LearnerFactory(organisation=self.cohort.organisation))
        CohortMembershipFactory(cohort=self.cohort, learner=learner)
        return cast(
            CourseProgress,
            CourseProgressFactory(
                learner=learner,
                course=self.course,
                cohort_registration=self.registration,
                learner_registration=None,
                **progress,
            ),
        )


def _item(course: Course, title: str, order: int) -> ContentCollectionItem:
    return cast(
        ContentCollectionItem,
        ContentCollectionItemFactory(
            collection_object=course,
            child_object=TopicFactory(title=title),
            order=order,
            due_date=DUE,
        ),
    )


def _cohort_course(cohort: Cohort | None = None) -> CohortCourse:
    cohort = cohort or cast(Cohort, CohortFactory(organisation=OrganisationFactory()))
    course = cast(Course, CourseFactory(time_limit_days=30))
    registration = cast(
        CohortCourseRegistration,
        CohortCourseRegistrationFactory(cohort=cohort, course=course),
    )
    return CohortCourse(
        cohort,
        registration,
        course,
        _item(course, "Lift", 0),
        _item(course, "Shift", 1),
    )


def _client(
    logged_in_client: Callable[[User], Client], role: str, target: Cohort
) -> Client:
    user = cast(User, UserFactory(staff=True))
    _grant(user, role, target if role.startswith("cohort_") else target.organisation)
    return logged_in_client(user)


def _admin(
    cohort_course: CohortCourse, logged_in_client: Callable[[User], Client]
) -> Client:
    return _client(logged_in_client, "organisation_admin", cohort_course.cohort)


def _override_entries() -> list[str]:
    return list(
        AuditLogEntry.unscoped.filter(action__startswith="deadline_override.")
        .order_by("created_at")
        .values_list("action", flat=True)
    )


def _prefix(item: ContentCollectionItem | None) -> str:
    return "time_limit" if item is None else f"item_{item.pk}"


def _fields(cohort_course: CohortCourse, **by_item: dict[str, str]) -> dict[str, str]:
    """A posted dialog: every row on "Inherit" unless `by_item` sets it, keyed
    "first", "second" or "time_limit"."""
    items = {
        "first": cohort_course.first,
        "second": cohort_course.second,
        "time_limit": None,
    }
    fields: dict[str, str] = {}
    for name, item in items.items():
        values = by_item.get(name, {"choice": "default"})
        fields.update({f"{_prefix(item)}-{key}": v for key, v in values.items()})
    return fields


def _affected_items(response: _MonkeyPatchedWSGIResponse) -> list[str]:
    """The text of each line under the dialog's rows about who the save affects."""
    dialog = lxml.html.fromstring(response.content.decode())
    (affected,) = dialog.cssselect("[data-testid=deadline-affected]")
    return [item.text_content() for item in affected.cssselect("li")]


def test_the_dialog_lists_each_dated_item_and_the_time_limit_with_its_default(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)

    response = cohort_course.open(client)

    assert response.status_code == 200
    dialog = lxml.html.fromstring(response.content.decode())
    rows = dialog.cssselect("[data-testid=cohort-deadline-row]")
    assert [
        row.cssselect("[data-testid=deadline-item]")[0].text_content() for row in rows
    ] == [
        "Lift",
        "Shift",
        "Time limit",
    ]
    inherited = [
        row.cssselect("[data-testid=deadline-default]")[0].text_content()
        for row in rows
    ]
    course = INHERITED_PLACES[DeadlineSource.CONTENT]
    assert course in inherited[0]
    assert "20 Mar 2026" in inherited[0]
    assert course in inherited[2]
    assert "30 days" in inherited[2]
    first_choices = rows[0].cssselect("input[type=radio]")
    assert first_choices[0].get("value") == "default"
    assert dialog.cssselect("[data-modal-size=wide]")


def test_an_organisation_admin_sets_one_item_for_current_and_later_learners(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    existing = cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)

    response = cohort_course.post(
        client,
        reason="Term moved",
        **_fields(
            cohort_course,
            first={"choice": "fixed", "due_date": "2026-04-02"},
        ),
    )

    assert response.status_code == 204
    trigger = json.loads(response["HX-Trigger"])
    assert trigger[COHORT_CHANGED] == {"ids": [str(cohort_course.cohort.pk)]}
    assert trigger[REGISTRATION_CHANGED] == {
        "ids": [str(cohort_course.registration.pk)]
    }
    override = CohortDeadlineOverride.objects.get()
    assert (override.collection_item, override.due_date) == (
        cohort_course.first,
        date(2026, 4, 2),
    )
    later = cohort_course.add_learner()
    for record in (existing, later):
        resolved = course_deadlines(record).items[cohort_course.first.pk]
        assert resolved.source == DeadlineSource.COHORT_REGISTRATION
    assert _override_entries() == ["deadline_override.created"]


def test_a_failure_on_the_second_row_saves_none_of_the_rows(
    logged_in_client: Callable[[User], Client],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)
    calls: list[ContentCollectionItem | None] = []

    def refuse_the_second(
        registration: CohortCourseRegistration,
        item: ContentCollectionItem | None,
        value: DeadlineValue,
        **kwargs: object,
    ) -> bool:
        calls.append(item)
        if len(calls) == 2:
            raise DeadlineActionError(
                "That deadline cannot be set.",
                code=DeadlineActionCode.INVALID_OVERRIDE,
            )
        return set_cohort_deadline_override(registration, item, value, **kwargs)

    monkeypatch.setattr(
        deadline_actions, "set_cohort_deadline_override", refuse_the_second
    )

    response = cohort_course.post(
        client,
        **_fields(
            cohort_course,
            first={"choice": "fixed", "due_date": "2026-04-02"},
            second={"choice": "fixed", "due_date": "2026-04-03"},
        ),
    )

    assert response.status_code == 422
    assert len(calls) == 2
    assert response.content.decode().count("That deadline cannot be set.") == 1
    assert not CohortDeadlineOverride.objects.exists()
    assert not _override_entries()


def test_an_invalid_row_re_renders_with_its_error_and_saves_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)

    response = cohort_course.post(
        client,
        **_fields(
            cohort_course,
            first={"choice": "fixed", "due_date": "2026-04-02"},
            second={"choice": "relative", "due_days_after_registration": "-5"},
        ),
    )

    assert response.status_code == 422
    dialog = lxml.html.fromstring(response.content.decode())
    name = f"{_prefix(cohort_course.second)}-due_days_after_registration"
    (days,) = dialog.cssselect(f"input[name={name}]")
    assert days.get("value") == "-5"
    (error,) = dialog.cssselect(f"#id_{name}_error")
    assert DAYS_RANGE_MESSAGE in error.text_content()
    assert dialog.text_content().count(DAYS_RANGE_MESSAGE) == 1
    (button,) = dialog.cssselect("button[type=submit]")
    assert button.get("formnovalidate") is not None
    # Over htmx the field takes focus, so no summary is drawn.
    assert not dialog.cssselect("[data-error-summary]")
    assert not CohortDeadlineOverride.objects.exists()


@pytest.mark.parametrize(
    ("reason", "count"),
    [("", "2"), ("x" * (REASON_LENGTH + 1), "3")],
    ids=["rows", "rows_and_reason"],
)
def test_a_failed_save_without_javascript_focuses_a_summary_counting_every_field(
    logged_in_client: Callable[[User], Client],
    reason: str,
    count: str,
) -> None:
    """The dialog used to re-open at its top with no message, leaving a row's error
    out of sight."""
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)

    response = client.post(
        cohort_course.url(),
        {
            "registration": str(cohort_course.registration.pk),
            "next": _cohort_url(
                cohort_course.cohort.organisation,
                cohort_course.cohort,
                "/__tabs/courses",
            ),
            "reason": reason,
            **_fields(
                cohort_course,
                first={"choice": "fixed", "due_date": ""},
                second={"choice": "relative", "due_days_after_registration": "-5"},
            ),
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
    name = f"{_prefix(cohort_course.second)}-due_days_after_registration"
    (days,) = document.cssselect(f"input[name={name}]")
    assert days.get("value") == "-5"
    assert not CohortDeadlineOverride.objects.exists()


def test_an_unchanged_row_writes_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    CohortDeadlineOverrideFactory(
        cohort_registration=cohort_course.registration,
        collection_item=cohort_course.first,
        kind=DeadlineKind.FIXED,
        due_date=date(2026, 4, 2),
        due_time=None,
        due_days_after_registration=None,
    )
    client = _admin(cohort_course, logged_in_client)

    response = cohort_course.post(
        client,
        **_fields(cohort_course, first={"choice": "fixed", "due_date": "2026-04-02"}),
    )

    assert response.status_code == 204
    assert not _override_entries()


def test_inherit_removes_the_cohort_override(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    CohortDeadlineOverrideFactory(
        cohort_registration=cohort_course.registration,
        collection_item=cohort_course.first,
        kind=DeadlineKind.NONE,
        due_date=None,
        due_time=None,
        due_days_after_registration=None,
    )
    client = _admin(cohort_course, logged_in_client)

    response = cohort_course.post(client, **_fields(cohort_course))

    assert response.status_code == 204
    assert not CohortDeadlineOverride.objects.exists()
    assert _override_entries() == ["deadline_override.deleted"]


@pytest.mark.parametrize("keeping", [0, 1, 2])
def test_the_dialog_counts_current_learners_and_those_with_their_own_override(
    logged_in_client: Callable[[User], Client], keeping: int
) -> None:
    cohort_course = _cohort_course()
    for _ in range(3 - keeping):
        cohort_course.add_learner()
    for _ in range(keeping):
        LearnerDeadlineOverrideFactory(
            course_progress=cohort_course.add_learner(),
            collection_item=cohort_course.first,
            kind=DeadlineKind.NONE,
            due_date=None,
            due_time=None,
            due_days_after_registration=None,
        )
    client = _admin(cohort_course, logged_in_client)

    items = _affected_items(cohort_course.open(client))

    # The last item is there for every cohort, so only the counted ones are checked.
    counted = [re.findall(r"\d+", item) for item in items[:-1]]
    assert counted == ([["3"], [str(keeping)]] if keeping else [["3"]])


def test_a_learner_who_left_the_cohort_is_not_counted_as_a_current_learner(
    logged_in_client: Callable[[User], Client],
) -> None:
    """A learner removed from the cohort whose run still points at the cohort's
    registration used to be counted, and her override counted as a cohort learner's."""
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    leaver = cohort_course.add_learner()
    LearnerDeadlineOverrideFactory(
        course_progress=leaver,
        collection_item=cohort_course.first,
        kind=DeadlineKind.NONE,
        due_date=None,
        due_time=None,
        due_days_after_registration=None,
    )
    CohortMembership.objects.get(
        cohort=cohort_course.cohort, learner=leaver.learner
    ).delete()
    client = _admin(cohort_course, logged_in_client)

    items = _affected_items(cohort_course.open(client))

    assert [re.findall(r"\d+", item) for item in items[:-1]] == [["1"]]


def test_a_learner_whose_run_was_closed_by_a_restart_is_not_counted(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    closed = earlier_run_record(cohort=True)
    registration = closed.cohort_registration
    assert registration is not None
    other = CohortCourse(
        registration.cohort,
        registration,
        registration.course,
        cohort_course.first,
        cohort_course.second,
    )
    client = _admin(other, logged_in_client)

    response = other.open(client)

    assert response.status_code == 422
    assert "Nothing to change" in response.content.decode()


def test_with_no_current_learners_the_dialog_refuses_and_a_submit_saves_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    client = _admin(cohort_course, logged_in_client)

    opened = cohort_course.open(client)
    posted = cohort_course.post(
        client,
        **_fields(cohort_course, first={"choice": "fixed", "due_date": "2026-04-02"}),
    )

    for response in (opened, posted):
        assert response.status_code == 422
        text = response.content.decode()
        assert "Nothing to change" in text
        assert (
            f"No learners are registered through this cohort for "
            f"{cohort_course.course.title} yet." in text
        )
    assert not CohortDeadlineOverride.objects.exists()


def test_the_courses_tab_reads_course_default_or_how_many_the_cohort_sets(
    logged_in_client: Callable[[User], Client],
) -> None:
    plain = _cohort_course()
    client = _admin(plain, logged_in_client)
    other_course = cast(Course, CourseFactory())
    other = cast(
        CohortCourseRegistration,
        CohortCourseRegistrationFactory(cohort=plain.cohort, course=other_course),
    )
    for item in (plain.first, plain.second):
        CohortDeadlineOverrideFactory(
            cohort_registration=plain.registration,
            collection_item=item,
            kind=DeadlineKind.NONE,
            due_date=None,
            due_time=None,
            due_days_after_registration=None,
        )

    document = lxml.html.fromstring(
        client.get(
            _cohort_url(plain.cohort.organisation, plain.cohort, "/__tabs/courses")
        ).content.decode()
    )

    cells = {
        title: row.cssselect("[data-testid=cohort-deadlines]")[0].text_content()
        for row in document.cssselect("tbody tr")
        if row.cssselect("[data-testid=cohort-deadlines]")
        for title in (plain.course.title, other.course.title)
        if title in row.text_content()
    }
    assert cells == {
        plain.course.title: "2 set for this cohort",
        other.course.title: "Course default",
    }


def test_both_deadline_triggers_sit_in_the_table_actions_wrapper(
    logged_in_client: Callable[[User], Client],
) -> None:
    """The "Extend for cohort" label used to break over two lines on a tablet: the
    triggers sat outside the wrapper that keeps a cell's button labels on one line."""
    cohort_course = _cohort_course()
    client = _admin(cohort_course, logged_in_client)

    document = lxml.html.fromstring(
        client.get(
            _cohort_url(
                cohort_course.cohort.organisation,
                cohort_course.cohort,
                "/__tabs/courses",
            )
        ).content.decode()
    )

    triggers = document.cssselect(
        'tbody .panel-data-table-actions [hx-get*="deadlines"]'
    )
    assert [trigger.get("hx-get").split("&next=")[0] for trigger in triggers] == [
        f"{cohort_course.url(action)}?registration={cohort_course.registration.pk}"
        for action in ("edit_cohort_deadlines", EXTEND_ACTION)
    ]


def test_the_deadlines_cell_is_empty_without_view_deadlines(
    logged_in_client: Callable[[User], Client],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from freedom_ls.deadlines.capabilities import VIEW_DEADLINES
    from freedom_ls.educator_interface.panels.cohort import data_table_panels
    from freedom_ls.learner_management.capabilities import can

    cohort_course = _cohort_course()
    client = _admin(cohort_course, logged_in_client)
    monkeypatch.setattr(
        data_table_panels,
        "can",
        lambda user, capability, scope: (
            False if capability == VIEW_DEADLINES else can(user, capability, scope)
        ),
    )

    body = client.get(
        _cohort_url(
            cohort_course.cohort.organisation, cohort_course.cohort, "/__tabs/courses"
        )
    ).content.decode()

    assert "cohort-deadlines" not in body


def test_the_courses_tab_has_no_deadlines_column_without_view_deadlines(
    logged_in_client: Callable[[User], Client],
) -> None:
    """A viewer without view_deadlines used to get a Deadlines header over
    empty cells."""
    cohort_course = _cohort_course()
    client = _client(logged_in_client, "mark_moderator", cohort_course.cohort)

    document = lxml.html.fromstring(
        client.get(
            _cohort_url(
                cohort_course.cohort.organisation,
                cohort_course.cohort,
                "/__tabs/courses",
            )
        ).content.decode()
    )

    headers = [" ".join(th.text_content().split()) for th in document.cssselect("th")]
    assert "Course" in headers
    assert "Deadlines" not in headers


def test_a_cohort_admin_of_another_cohort_gets_404_on_edit_deadlines(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    own = cast(Cohort, CohortFactory(organisation=organisation))
    other = cast(Cohort, CohortFactory(organisation=organisation))
    cohort_course = _cohort_course(own)
    cohort_course.add_learner()
    client = _client(logged_in_client, "cohort_admin", other)

    opened = cohort_course.open(client)
    posted = cohort_course.post(
        client,
        **_fields(cohort_course, first={"choice": "fixed", "due_date": "2026-04-02"}),
    )

    assert (opened.status_code, posted.status_code) == (404, 404)
    assert not CohortDeadlineOverride.objects.exists()


def test_a_cohort_viewer_cannot_edit_deadlines(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _client(logged_in_client, "cohort_viewer", cohort_course.cohort)

    response = cohort_course.post(
        client,
        **_fields(cohort_course, first={"choice": "fixed", "due_date": "2026-04-02"}),
    )

    assert response.status_code == 403
    assert not CohortDeadlineOverride.objects.exists()


def test_an_inactive_cohort_refuses_a_submit_and_an_inactive_registration_is_a_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)
    cohort_course.cohort.is_active = False
    cohort_course.cohort.save()

    refused = cohort_course.post(
        client,
        **_fields(cohort_course, first={"choice": "fixed", "due_date": "2026-04-02"}),
    )

    assert refused.status_code == 422
    assert not CohortDeadlineOverride.objects.exists()

    cohort_course.cohort.is_active = True
    cohort_course.cohort.save()
    cohort_course.registration.is_active = False
    cohort_course.registration.save()

    assert cohort_course.open(client).status_code == 404


EXTEND_ACTION = "extend_deadlines_for_cohort"
EXTEND_FIELDS = {"target": "time_limit", "days": "2", "reason": "Strike"}


def _extend_get(
    cohort_course: CohortCourse, client: Client
) -> _MonkeyPatchedWSGIResponse:
    return client.get(
        f"{cohort_course.url(EXTEND_ACTION)}?registration={cohort_course.registration.pk}",
        HTTP_HX_REQUEST="true",
    )


def _extend_post(
    cohort_course: CohortCourse, client: Client, **fields: str
) -> _MonkeyPatchedWSGIResponse:
    return client.post(
        cohort_course.url(EXTEND_ACTION),
        {"registration": str(cohort_course.registration.pk), **fields},
        HTTP_HX_REQUEST="true",
    )


def _confirm_extend(
    cohort_course: CohortCourse, client: Client
) -> _MonkeyPatchedWSGIResponse:
    return _extend_post(cohort_course, client, confirmed="1", **EXTEND_FIELDS)


def _text(response: _MonkeyPatchedWSGIResponse) -> str:
    return " ".join(
        lxml.html.fromstring(response.content.decode()).text_content().split()
    )


def _extended_learner_ids() -> set[object]:
    return set(
        DeadlineExtension.objects.values_list("course_progress__learner_id", flat=True)
    )


def test_extend_for_cohort_opens_the_form_with_the_course_as_text(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)

    response = _extend_get(cohort_course, client)

    assert response.status_code == 200
    dialog = lxml.html.fromstring(response.content.decode())
    assert cohort_course.course.title in dialog.text_content()
    assert {
        field.get("name") for field in dialog.cssselect("input, select, textarea")
    } >= {
        "target",
        "days",
        "reason",
        "registration",
    }
    assert not dialog.cssselect("[name=course]")


def test_extend_for_cohort_previews_who_changes_before_it_runs(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    cohort_course.add_learner()
    cohort_course.add_learner(completed_time=timezone.now())
    client = _admin(cohort_course, logged_in_client)

    response = _extend_post(cohort_course, client, **EXTEND_FIELDS)

    assert response.status_code == 200
    text = _text(response)
    assert (
        f"Extend {cohort_course.course.title} deadlines by 2 days for 2 learners?"
        in text
    )
    assert len(lxml.html.fromstring(response.content.decode()).cssselect("ul")) == 1
    items = _list_items(response)
    assert items[0].startswith("1 ")
    assert any("2 days" in item for item in items[1:])
    assert not DeadlineExtension.objects.exists()


def test_a_background_extend_for_cohort_lists_the_background_line_last(
    logged_in_client: Callable[[User], Client], settings: SettingsWrapper
) -> None:
    settings.BULK_BACKGROUND_THRESHOLD = 1
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)

    response = _extend_post(cohort_course, client, **EXTEND_FIELDS)

    items = _list_items(response)
    assert any("2 days" in item for item in items[:-1])
    assert items[-1] == BACKGROUND_LINE


def test_an_invalid_extend_for_cohort_re_renders_the_form_with_its_error(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)

    response = _extend_post(
        cohort_course, client, confirmed="1", **{**EXTEND_FIELDS, "days": "0"}
    )

    assert response.status_code == 422
    assert "Give between 1 and" in response.content.decode()
    assert not BulkActionRun.objects.for_site(cohort_course.cohort.site_id).exists()


def test_extend_for_cohort_extends_every_active_learner_registered_through_it(
    logged_in_client: Callable[[User], Client],
    django_capture_on_commit_callbacks: Callable[..., AbstractContextManager[list]],
) -> None:
    cohort_course = _cohort_course()
    current = [cohort_course.add_learner() for _ in range(2)]
    inactive = cohort_course.add_learner()
    inactive.learner.is_active = False
    inactive.learner.save()
    client = _admin(cohort_course, logged_in_client)

    with django_capture_on_commit_callbacks(execute=True):
        response = _confirm_extend(cohort_course, client)

    assert response.status_code == 200
    assert "2 learners changed." in _text(response)
    trigger = json.loads(response["HX-Trigger"])
    assert trigger[COHORT_CHANGED] == {"ids": [str(cohort_course.cohort.pk)]}
    assert trigger[REGISTRATION_CHANGED] == {
        "ids": [str(cohort_course.registration.pk)]
    }
    assert _extended_learner_ids() == {record.learner_id for record in current}
    entries = AuditLogEntry.unscoped.filter(action="deadline.extended")
    assert entries.count() == 2
    assert {entry.reason for entry in entries} == {"Strike"}
    run = BulkActionRun.objects.for_site(cohort_course.cohort.site_id).get()
    assert run.table_key == "cohort_courses"
    assert run.scope == cohort_course.cohort.organisation
    assert run.action_path == (
        f"{ExtendDeadlineBulkAction.__module__}.{ExtendDeadlineBulkAction.__qualname__}"
    )
    assert set(run.keys) == {str(record.learner_id) for record in current}


def test_a_learner_who_joins_the_cohort_after_extend_for_cohort_has_no_extension(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)
    _confirm_extend(cohort_course, client)

    later = cohort_course.add_learner()

    assert not DeadlineExtension.objects.filter(course_progress=later).exists()


@pytest.mark.django_db(transaction=True)
def test_a_background_extend_for_cohort_is_polled_by_its_requester_only(
    logged_in_client: Callable[[User], Client],
    settings: SettingsWrapper,
    database_task_backend: None,
) -> None:
    settings.BULK_BACKGROUND_THRESHOLD = 1
    cohort_course = _cohort_course()
    for _ in range(2):
        # The membership's commit hook creates the progress record.
        CohortMembershipFactory(
            cohort=cohort_course.cohort,
            learner=LearnerFactory(organisation=cohort_course.cohort.organisation),
        )
    client = _admin(cohort_course, logged_in_client)

    response = _confirm_extend(cohort_course, client)

    run = BulkActionRun.objects.for_site(cohort_course.cohort.site_id).get()
    assert run.status == RunStatus.QUEUED
    (poller,) = lxml.html.fromstring(response.content.decode()).cssselect("[hx-get]")
    status_url = poller.get("hx-get")
    assert status_url.endswith(f"/__tabs/courses/__runs/{run.pk}")
    assert poller.get("hx-trigger") == "every 2s"
    assert poller.get("hx-target") == "#app-modal-body"
    assert not DeadlineExtension.objects.exists()
    assert client.get(status_url, HTTP_HX_REQUEST="true").status_code == 204

    run_bulk_action(str(run.pk), run.site_id)

    polled = client.get(status_url, HTTP_HX_REQUEST="true")
    assert polled.status_code == 200
    assert "2 learners changed." in _text(polled)
    assert DeadlineExtension.objects.count() == 2
    other = _admin(cohort_course, logged_in_client)
    assert other.get(status_url, HTTP_HX_REQUEST="true").status_code == 404


def test_extend_for_cohort_with_no_current_learners_refuses(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    client = _admin(cohort_course, logged_in_client)

    opened = _extend_get(cohort_course, client)
    confirmed = _confirm_extend(cohort_course, client)

    for response in (opened, confirmed):
        assert response.status_code == 422
        text = _text(response)
        assert "Nothing to change" in text
        assert (
            "No learners are registered through this cohort for "
            f"{cohort_course.course.title} yet." in text
        )
    assert not BulkActionRun.objects.for_site(cohort_course.cohort.site_id).exists()


def test_the_courses_tab_offers_extend_for_cohort_to_an_admin(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    client = _admin(cohort_course, logged_in_client)

    body = client.get(
        _cohort_url(
            cohort_course.cohort.organisation, cohort_course.cohort, "/__tabs/courses"
        )
    ).content.decode()

    assert f"__actions/{EXTEND_ACTION}?registration=" in body


def test_a_cohort_viewer_sees_no_extend_for_cohort_and_a_forced_submit_is_403(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _client(logged_in_client, "cohort_viewer", cohort_course.cohort)

    body = client.get(
        _cohort_url(
            cohort_course.cohort.organisation, cohort_course.cohort, "/__tabs/courses"
        )
    ).content.decode()
    response = _confirm_extend(cohort_course, client)

    assert EXTEND_ACTION not in body
    assert response.status_code == 403
    assert not DeadlineExtension.objects.exists()


def test_extend_for_cohort_is_not_offered_on_an_inactive_cohort_or_registration(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)
    cohort_course.cohort.is_active = False
    cohort_course.cohort.save()

    refused = _confirm_extend(cohort_course, client)

    assert refused.status_code == 422
    assert not DeadlineExtension.objects.exists()

    cohort_course.cohort.is_active = True
    cohort_course.cohort.save()
    cohort_course.registration.is_active = False
    cohort_course.registration.save()

    assert _extend_get(cohort_course, client).status_code == 404


@pytest.mark.parametrize("action", ["edit_cohort_deadlines", EXTEND_ACTION])
def test_the_courses_tab_offers_no_deadline_action_on_a_retired_course(
    logged_in_client: Callable[[User], Client], action: str
) -> None:
    cohort_course = _cohort_course()
    client = _admin(cohort_course, logged_in_client)
    retire(cohort_course.course)

    body = client.get(
        _cohort_url(
            cohort_course.cohort.organisation, cohort_course.cohort, "/__tabs/courses"
        )
    ).content.decode()

    assert f"__actions/{action}?registration=" not in body


@pytest.mark.parametrize("action", ["edit_cohort_deadlines", EXTEND_ACTION])
def test_a_deadline_action_on_a_retired_course_is_a_404(
    logged_in_client: Callable[[User], Client], action: str
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)
    retire(cohort_course.course)

    response = client.get(
        f"{cohort_course.url(action)}?registration={cohort_course.registration.pk}",
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


def test_extend_for_cohort_on_a_coming_soon_course_is_a_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort_course = _cohort_course()
    cohort_course.add_learner()
    client = _admin(cohort_course, logged_in_client)
    Course.objects.filter(pk=cohort_course.course.pk).update(
        visibility=CourseVisibility.COMING_SOON
    )

    assert _extend_get(cohort_course, client).status_code == 404
