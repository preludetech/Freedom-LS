"""Tests for the educator bulk-action base: the organisation scope and the finished notification."""

from __future__ import annotations

import contextlib
import json
import re
import uuid
from collections.abc import Callable
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest
from panel_framework.bulk_actions import (
    BULK_ACTIONS,
    BulkCount,
    BulkResult,
)
from panel_framework.bulk_runs import (
    NOT_FOUND,
    report_finished,
    run_bulk_action,
    run_summary,
)
from panel_framework.models import BulkActionRun, RunStatus
from pytest_django.asserts import assertTemplateUsed

from django.contrib import messages
from django.contrib.sites.models import Site
from django.db.models import QuerySet
from django.http import Http404
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.comms.factories import NotificationFactory
from freedom_ls.comms.models import Notification
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.events import LEARNER_CHANGED
from freedom_ls.educator_interface.panels.cohort.bulk_actions import (
    RegisterCohortForCourseBulkAction,
)
from freedom_ls.educator_interface.panels.learner.bulk_actions import (
    DeactivateLearnersBulkAction,
    RegisterForCourseBulkAction,
)
from freedom_ls.educator_interface.tests.helpers import (
    _bulk_confirm,
    _bulk_learner,
    _bulk_post,
    _learners_bulk_url,
    course_per_reach_row,
)
from freedom_ls.learner_management.factories import (
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    Learner,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation

if TYPE_CHECKING:
    from django_tasks_db.models import DBTaskResult
    from pytest_django.fixtures import (
        DjangoCaptureOnCommitCallbacks,
        SettingsWrapper,
    )

    from django.test.client import _MonkeyPatchedWSGIResponse

GONE = "00000000-0000-0000-0000-000000000001"
DEACTIVATE = (
    f"{DeactivateLearnersBulkAction.__module__}.{DeactivateLearnersBulkAction.__name__}"
)


def _learner() -> Learner:
    return cast(Learner, LearnerFactory(organisation=OrganisationFactory()))


def _run_over(learner: Learner, *others: str) -> BulkActionRun:
    return cast(
        BulkActionRun,
        BulkActionRun.objects.create(
            site=learner.organisation.site,
            scope=learner.organisation,
            requested_by=UserFactory(superuser=True),
            action_path=DEACTIVATE,
            table_key="learners",
            action_name="deactivate",
            keys=[str(learner.pk), *others],
        ),
    )


@pytest.mark.django_db
def test_a_learner_of_another_organisation_is_not_touched(mock_site_context: Site):
    other = _learner()
    run = _run_over(_learner(), str(other.pk))

    result = run_bulk_action(str(run.pk), mock_site_context.pk)

    other.refresh_from_db()
    assert other.is_active is True
    assert BulkCount("skipped", NOT_FOUND, 1) in result.counts


@pytest.mark.django_db
def test_a_requester_who_lost_the_grant_skips_every_object_and_the_run_is_done(
    mock_site_context: Site,
):
    learner = _learner()
    run = _run_over(learner)
    run.requested_by = UserFactory(staff=True)
    run.save(update_fields=["requested_by"])

    result = run_bulk_action(str(run.pk), mock_site_context.pk)

    learner.refresh_from_db()
    run.refresh_from_db()
    assert (result.changed, learner.is_active, run.status) == (
        0,
        True,
        RunStatus.DONE,
    )
    assert [(item.status, item.count) for item in result.counts] == [("skipped", 1)]


def _notifications_for(run: BulkActionRun) -> list[tuple[int, str]]:
    return [
        (notification.user_id, notification.message)
        for notification in Notification._base_manager.filter(
            category="bulk_action.finished", object_id=str(run.pk)
        )
    ]


def _run_in_background(run: BulkActionRun, site: Site) -> None:
    """Run as the background task does: a finished run is reported back."""
    run_bulk_action(
        str(run.pk),
        site.pk,
        on_finished=lambda closed: report_finished(str(closed.pk), closed.site_id),
    )


@pytest.mark.django_db
def test_the_task_tells_the_requester_the_run_finished(
    mock_site_context: Site, django_capture_on_commit_callbacks
):
    run = _run_over(_learner(), GONE)

    with django_capture_on_commit_callbacks(execute=True):
        _run_in_background(run, mock_site_context)

    ((recipient, message),) = _notifications_for(run)
    assert recipient == run.requested_by_id
    # One learner changed and one skipped.
    assert re.findall(r"\d+", message) == ["1", "1"]


@pytest.mark.django_db
def test_the_task_tells_the_requester_where_a_failed_run_stopped(
    mock_site_context: Site, django_capture_on_commit_callbacks, monkeypatch
):
    def _explode(*args: object, **kwargs: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr("panel_framework.bulk_runs.run_apply", _explode)
    run = _run_over(_learner())

    with (
        django_capture_on_commit_callbacks(execute=True),
        pytest.raises(RuntimeError),
    ):
        _run_in_background(run, mock_site_context)

    ((recipient, message),) = _notifications_for(run)
    assert recipient == run.requested_by_id
    assert re.findall(r"\d+", message) == ["0", "1"]


@pytest.mark.django_db
def test_an_inline_run_raises_no_notification(
    mock_site_context: Site, django_capture_on_commit_callbacks
):
    run = _run_over(_learner())

    with django_capture_on_commit_callbacks(execute=True):
        run_bulk_action(str(run.pk), mock_site_context.pk)

    assert _notifications_for(run) == []


@pytest.mark.django_db
def test_an_unfinished_run_is_not_notified(
    mock_site_context: Site, django_capture_on_commit_callbacks
):
    run = _run_over(_learner())

    with django_capture_on_commit_callbacks(execute=True):
        report_finished(str(run.pk), mock_site_context.pk)

    assert _notifications_for(run) == []


@pytest.mark.django_db
def test_the_summary_counts_in_the_actions_own_noun(mock_site_context: Site):
    run = _run_over(_learner())
    run.status = RunStatus.DONE
    run.result = BulkResult(
        counts=[
            BulkCount("changed", "", 3),
            BulkCount("skipped", "already inactive", 2),
            BulkCount("skipped", NOT_FOUND, 1),
            BulkCount("failed", "error", 1),
        ],
        entries=[],
        left_out=0,
    ).to_json()

    summary = run_summary(run)

    assert "3 learners" in summary
    assert re.findall(r"\d+", summary) == ["3", "3", "1"]


@pytest.mark.django_db
@pytest.mark.parametrize("action_name", ["register_for_course", "add_to_cohort"])
def test_a_bulk_action_on_rows_that_left_the_scope_answers_the_unavailable_dialog(
    mock_site_context: Site, staff_client: Client, action_name: str
):
    """Ticked rows the educator can no longer see are a 404, like a single-row
    action on them, with the same body as for a row that never existed."""
    organisation = OrganisationFactory()
    elsewhere = _bulk_learner(organisation=OrganisationFactory())

    gone = _bulk_post(staff_client, organisation, action_name, [elsewhere])
    never = staff_client.post(
        _learners_bulk_url(organisation, action_name),
        {"keys": [str(uuid.uuid4())]},
        HTTP_HX_REQUEST="true",
    )

    assert gone.status_code == 404
    assertTemplateUsed(gone, "panel_framework/partials/action_unavailable.html")
    assert gone.content == never.content


def _task_rows() -> QuerySet[DBTaskResult]:
    from django_tasks_db.models import DBTaskResult

    return DBTaskResult.objects.filter(task_path__endswith="_run_bulk_action_task")


@pytest.mark.django_db
def test_bulk_confirmation_above_the_threshold_shows_only_the_total_and_runs_in_background(
    mock_site_context: Site, staff_client: Client, settings: SettingsWrapper
) -> None:
    settings.BULK_BACKGROUND_THRESHOLD = 2
    organisation = OrganisationFactory()
    learners = [_bulk_learner(organisation=organisation) for _ in range(2)]
    inactive = _bulk_learner(organisation=organisation, is_active=False)

    response = _bulk_post(
        staff_client, organisation, "deactivate", [*learners, inactive]
    )

    wording = response.context["wording"]
    assert re.findall(r"\d+", response.context["title"]) == ["3"]
    assert wording.skip_lines == []
    assert response.context["runs_in_request"] is False


@pytest.mark.django_db
def test_bulk_confirm_above_the_threshold_enqueues_one_task_and_keeps_the_reader_on_the_table(
    mock_site_context: Site,
    staff_client: Client,
    settings: SettingsWrapper,
    database_task_backend: None,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    settings.BULK_BACKGROUND_THRESHOLD = 2
    organisation = OrganisationFactory()
    learners = [_bulk_learner(organisation=organisation) for _ in range(3)]

    with django_capture_on_commit_callbacks(execute=True):
        response = _bulk_confirm(staff_client, organisation, "deactivate", learners)

    run = BulkActionRun.objects.get()
    trigger = json.loads(response["HX-Trigger"])
    assert response.status_code == 204
    assert "HX-Redirect" not in response
    assert "closeModal" in trigger
    assert trigger["bulkRunStarted"]["status_url"] == reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": organisation.slug,
            "path_string": f"learners/__runs/{run.pk}",
        },
    )
    assert trigger["bulkRunStarted"]["action"] == "deactivate"
    assert run.status == RunStatus.QUEUED
    assert _task_rows().count() == 1
    assert Learner.objects.filter(is_active=False).count() == 0


@pytest.mark.django_db
def test_bulk_confirm_above_the_threshold_without_javascript_returns_to_the_list(
    mock_site_context: Site,
    staff_client: Client,
    settings: SettingsWrapper,
    database_task_backend: None,
) -> None:
    settings.BULK_BACKGROUND_THRESHOLD = 2
    organisation = OrganisationFactory()
    learners = [_bulk_learner(organisation=organisation) for _ in range(3)]

    response = staff_client.post(
        _learners_bulk_url(organisation, "deactivate"),
        {
            "keys": [str(learner.pk) for learner in learners],
            "confirmed": "on",
            "expected_count": "3",
        },
        follow=True,
    )

    assert response.redirect_chain == [
        (
            reverse(
                "educator_interface:interface",
                kwargs={
                    "organisation_slug": organisation.slug,
                    "path_string": "learners",
                },
            ),
            303,
        )
    ]
    assert [message.level for message in response.context["messages"]] == [
        messages.INFO
    ]


@pytest.mark.django_db
def test_bulk_confirm_at_the_threshold_still_runs_inline(
    mock_site_context: Site,
    staff_client: Client,
    settings: SettingsWrapper,
    database_task_backend: None,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    settings.BULK_BACKGROUND_THRESHOLD = 3
    organisation = OrganisationFactory()
    learners = [_bulk_learner(organisation=organisation) for _ in range(3)]

    with django_capture_on_commit_callbacks(execute=True):
        response = _bulk_confirm(staff_client, organisation, "deactivate", learners)

    assert response.status_code == 200
    assert _task_rows().count() == 0
    assert Learner.objects.filter(is_active=False).count() == 3


def test_bulk_action_confirmation_title_is_a_question_naming_the_count() -> None:
    cleaned_data: dict[str, object] = {
        "cohort": Cohort(name="Cohort A"),
        "course": Course(title="Algebra"),
        "course_label": "Algebra",
        "days": 3,
    }

    # 1 and 12 are the singular and plural sides of each action's wording.
    wrong = {
        (action_class.__name__, count): title
        for action_class in BULK_ACTIONS.values()
        for count in (1, 12)
        for title in [action_class().confirmation_title(count, cleaned_data)]
        if not (title.endswith("?") and str(count) in title)
    }

    assert BULK_ACTIONS
    assert wrong == {}


@pytest.mark.django_db
@pytest.mark.parametrize(
    "action",
    [RegisterForCourseBulkAction, RegisterCohortForCourseBulkAction],
)
@pytest.mark.parametrize(
    ("row", "outcome"),
    [
        ("no_owner", contextlib.nullcontext()),
        ("owned", contextlib.nullcontext()),
        ("shared", contextlib.nullcontext()),
        ("held", pytest.raises(Http404)),
        ("unreached", pytest.raises(Http404)),
    ],
)
def test_a_bulk_register_picker_resolves_a_course_only_when_it_is_registerable(
    mock_site_context: Site,
    action: type[RegisterForCourseBulkAction | RegisterCohortForCourseBulkAction],
    row: str,
    outcome: contextlib.AbstractContextManager[object],
) -> None:
    organisation = OrganisationFactory()
    courses = course_per_reach_row(organisation)

    with outcome:
        action().resolve_target(organisation, {"course": str(courses[row].pk)})


# bulk run status, polled by the table a background run was started from.
# The route is the framework's; these cover its wiring into this interface
# (the organisation scope, the refresh event and the notification hooks).


def _run_for(user: User, organisation: Organisation, **fields: object) -> BulkActionRun:
    return BulkActionRun.objects.create(
        site=organisation.site,
        scope=organisation,
        requested_by=user,
        action_path=(
            f"{DeactivateLearnersBulkAction.__module__}."
            f"{DeactivateLearnersBulkAction.__name__}"
        ),
        table_key="learners",
        action_name="deactivate",
        keys=[str(LearnerFactory(organisation=organisation).pk) for _ in range(2)],
        **fields,
    )


def _run_status_url(organisation: Organisation, run: BulkActionRun) -> str:
    return reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": organisation.slug,
            "path_string": f"learners/__runs/{run.pk}",
        },
    )


@pytest.fixture
def run_world(
    logged_in_client: Callable[[User], Client], mock_site_context: Site
) -> SimpleNamespace:
    organisation = OrganisationFactory()
    requester = cast(User, UserFactory(superuser=True))
    return SimpleNamespace(
        organisation=organisation,
        requester=requester,
        client=logged_in_client(requester),
        run=_run_for(requester, organisation),
    )


def _poll(world: SimpleNamespace) -> _MonkeyPatchedWSGIResponse:
    client: Client = world.client
    return client.get(
        _run_status_url(world.organisation, world.run), HTTP_HX_REQUEST="true"
    )


@pytest.mark.django_db
def test_an_unfinished_run_answers_204(run_world: SimpleNamespace) -> None:
    response = _poll(run_world)

    assert (response.status_code, response.content) == (204, b"")


@pytest.mark.django_db
def test_a_finished_run_answers_the_result_modal_and_refreshes_the_table(
    run_world: SimpleNamespace, mock_site_context: Site
) -> None:
    run_bulk_action(str(run_world.run.pk), mock_site_context.pk)

    response = _poll(run_world)

    assert response.status_code == 200
    assert response.context["result"].changed == 2
    assert json.loads(response["HX-Trigger"]) == {LEARNER_CHANGED: {"ids": []}}


@pytest.mark.django_db
def test_a_finished_run_marks_its_notification_read(
    run_world: SimpleNamespace, mock_site_context: Site
) -> None:
    run_bulk_action(str(run_world.run.pk), mock_site_context.pk)
    notification = NotificationFactory(
        user=run_world.requester,
        category="bulk_action.finished",
        target=run_world.run,
        data={"summary": "Deactivate finished: 2 learners changed."},
    )

    _poll(run_world)

    notification.refresh_from_db()
    assert notification.read_at is not None


@pytest.mark.django_db
def test_an_unfinished_run_leaves_its_notification_unread(
    run_world: SimpleNamespace,
) -> None:
    notification = NotificationFactory(
        user=run_world.requester,
        category="bulk_action.finished",
        target=run_world.run,
        data={"summary": "s"},
    )

    _poll(run_world)

    notification.refresh_from_db()
    assert notification.read_at is None


@pytest.mark.django_db
def test_a_run_is_a_404_for_another_user_of_the_organisation(
    run_world: SimpleNamespace, logged_in_client: Callable[[User], Client]
) -> None:
    other = cast(User, UserFactory(superuser=True))

    response = logged_in_client(other).get(
        _run_status_url(run_world.organisation, run_world.run)
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_a_run_is_a_404_through_another_organisations_slug(
    run_world: SimpleNamespace,
) -> None:
    elsewhere = OrganisationFactory()

    response = run_world.client.get(_run_status_url(elsewhere, run_world.run))

    assert response.status_code == 404
