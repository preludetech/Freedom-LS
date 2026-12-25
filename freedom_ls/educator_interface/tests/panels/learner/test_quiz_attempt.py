"""The attempt review page: educator_interface/panels/learner/quiz_attempt.py."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import Mock, patch
from uuid import UUID

import lxml.html
import pytest
import time_machine
from panel_framework.views import StatusBadge
from pytest_django.fixtures import DjangoAssertNumQueries

from django.db import connection
from django.http import HttpRequest
from django.template import Context, Template
from django.template.loader import render_to_string
from django.test import Client, RequestFactory
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.actions import get_audit_action
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.writer import subject_key
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.educator_interface.panels.common.attempt_status import (
    AttemptStatusLines,
)
from freedom_ls.educator_interface.panels.common.question_detail import (
    QUESTION_DETAIL_HIDDEN_NOTE,
    QUESTION_DETAIL_NEEDS_JAVASCRIPT_NOTE,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.learner.quick_view import (
    visible_earlier_runs,
    visible_registrations_with_progress,
)
from freedom_ls.educator_interface.panels.learner.quiz_attempt import (
    MODERATED_BADGE,
    QuestionVersionLine,
    QuizAttemptSummaryPanel,
    moderate_mark_action_url,
    openable_sitting_ids,
    quiz_attempt_paper_context,
    verdict_text,
)
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _get_quick_view,
    _grant,
    _header_of,
    _interface_url,
    _learner_page,
    _quick_view_url,
    organisation_admin_viewer,
)
from freedom_ls.form_engine.conditions import ServedPaper
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
    served_paper_of,
)
from freedom_ls.form_engine.models import (
    CompletionReason,
    DisturbanceKind,
    Form,
    FormContent,
    FormPage,
    FormProgress,
    FormQuestion,
    FormQuestionVersion,
    FormStrategy,
    QuestionAnswer,
    QuestionOption,
)
from freedom_ls.form_engine.tests.helpers import (
    VersionedQuiz,
    revise_to_version_two,
    versioned_quiz,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
)
from freedom_ls.learner_progress.mark_moderation import moderate_mark
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.tests.helpers import earlier_run_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.reports.tests.helpers import form_progress, quiz_form
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.retire import retire

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("mock_site_context")]


def _sitting(
    learner: Learner,
    *,
    strategy: str = FormStrategy.QUIZ,
    completed: bool = True,
    pass_percentage: int | None = 50,
    scores: dict[str, int] | None = None,
    title: str = "Safety quiz",
    course_title: str = "Aviation basics",
    **attempt_kwargs: object,
) -> FormProgress:
    attempt = CourseFormAttemptFactory(
        form=FormFactory(
            title=title, strategy=strategy, quiz_pass_percentage=pass_percentage
        ),
        course_progress=CourseProgressFactory(
            learner=learner, course=CourseFactory(title=course_title)
        ),
        form_progress__completed_time=timezone.now() if completed else None,
        form_progress__scores=scores or {"score": 2, "max_score": 3},
        **attempt_kwargs,
    )
    return cast(FormProgress, attempt.form_progress)


def _page(
    client: Client, organisation: Organisation, sitting: FormProgress
) -> lxml.html.HtmlElement:
    return _get_document(
        client, _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}")
    )


def _admin_client(
    organisation: Organisation, logged_in_client: Callable[[User], Client]
) -> Client:
    return logged_in_client(organisation_admin_viewer(organisation))


def _text(element: lxml.html.HtmlElement) -> str:
    return " ".join(element.text_content().split())


def test_an_organisation_admin_sees_the_quiz_the_learner_and_the_course(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Lovelace"
    )
    sitting = _sitting(learner)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, sitting
    )

    (heading,) = document.cssselect("#instance-title")
    assert "Safety quiz" in _text(heading)
    header = _text(_header_of(document))
    assert "Ada Lovelace" in header
    assert "Aviation basics" in header


def _summary_rows(
    organisation: Organisation,
    logged_in_client: Callable[[User], Client],
    sitting: FormProgress,
) -> dict[str, object]:
    """The Summary panel's values, by row name."""
    response = _admin_client(organisation, logged_in_client).get(
        _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}")
    )
    assert response.status_code == 200
    return {row["name"]: row["value"] for row in response.context["rows"]}


def test_a_learner_submitted_sitting_shows_its_reason_and_no_time_limit_row(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(LearnerFactory(organisation=organisation))

    rows = _summary_rows(organisation, logged_in_client, sitting)

    assert rows["completion_reason"] == CompletionReason.LEARNER_SUBMITTED.label
    assert "time_limit" not in rows


def test_a_time_expired_sitting_shows_its_reason_and_the_limit_recorded_on_it(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(
        LearnerFactory(organisation=organisation),
        form_progress__completion_reason=CompletionReason.TIME_EXPIRED,
        form_progress__time_limit_minutes=45,
    )
    Form.objects.filter(pk=sitting.form_id).update(time_limit_minutes=90)

    rows = _summary_rows(organisation, logged_in_client, sitting)

    assert rows["completion_reason"] == CompletionReason.TIME_EXPIRED.label
    assert rows["time_limit"] == "45 minutes"


@pytest.mark.parametrize(
    "reason",
    [CompletionReason.DISTURBED_FAIL, CompletionReason.DISTURBED_MARK],
)
def test_a_disturbed_sitting_shows_its_reason_label(
    logged_in_client: Callable[[User], Client],
    reason: CompletionReason,
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(
        LearnerFactory(organisation=organisation),
        form_progress__completion_reason=reason,
    )

    rows = _summary_rows(organisation, logged_in_client, sitting)

    assert rows["completion_reason"] == reason.label


def test_a_disturbed_sitting_shows_what_triggered_it_and_when(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(
        LearnerFactory(organisation=organisation),
        form_progress__completion_reason=CompletionReason.DISTURBED_FAIL,
        form_progress__disturbance_kind=DisturbanceKind.AUTO_EXIT,
        form_progress__disturbed_at=timezone.now(),
    )

    rows = _summary_rows(organisation, logged_in_client, sitting)

    assert rows["triggered_by"] == DisturbanceKind.AUTO_EXIT.label
    assert rows["disturbed_at"]


def test_the_disturbance_time_reads_the_same_on_the_review_and_the_learners_result(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(
        LearnerFactory(organisation=organisation),
        form_progress__completion_reason=CompletionReason.DISTURBED_FAIL,
        form_progress__disturbance_kind=DisturbanceKind.AUTO_EXIT,
        form_progress__disturbed_at=datetime(2026, 3, 1, 22, 30, tzinfo=UTC),
    )

    with timezone.override("Africa/Johannesburg"):
        review = _page(
            _admin_client(organisation, logged_in_client), organisation, sitting
        )
        note = lxml.html.fromstring(
            render_to_string(
                "learner_interface/partials/disturbance_note.html",
                {"form_progress": sitting},
            )
        )

    (note_time,) = note.cssselect("time")
    # The sitting's start and completion times are in the panel too.
    (review_time,) = [
        element
        for element in review.cssselect("section[data-panel='summary'] time")
        if element.get("datetime") == note_time.get("datetime")
    ]
    assert review_time.get("x-data") == "localTime"
    assert note_time.get("x-data") == "localTime"
    assert _text(review_time) == _text(note_time)


def test_a_summary_time_row_with_no_value_shows_a_dash() -> None:
    panel = QuizAttemptSummaryPanel.__new__(QuizAttemptSummaryPanel)
    panel.request = RequestFactory().get("/")

    row = panel._time_row("Completed", None)

    assert row == {"label": "Completed", "value": "-", "kind": "text"}


def test_an_undisturbed_sitting_shows_neither_disturbance_row(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(LearnerFactory(organisation=organisation))

    rows = _summary_rows(organisation, logged_in_client, sitting)

    assert "triggered_by" not in rows
    assert "disturbed_at" not in rows


def _header_context(
    organisation: Organisation,
    logged_in_client: Callable[[User], Client],
    sitting: FormProgress,
) -> tuple[list[str], StatusBadge | None]:
    """The page header's figures and badge."""
    response = _admin_client(organisation, logged_in_client).get(
        _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}")
    )
    assert response.status_code == 200
    main = response.context["main"]
    return [stat.value for stat in main["stats"]], main["status_badge"]


def test_the_header_stats_read_the_stored_score_and_the_verdict(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(
        LearnerFactory(organisation=organisation),
        pass_percentage=50,
        scores={"score": 2, "max_score": 3},
    )

    stats, _ = _header_context(organisation, logged_in_client, sitting)

    assert stats == ["2/3", "67%", verdict_text(True, 50)]


def test_a_quiz_with_no_pass_mark_reads_no_pass_mark_in_the_header_and_the_summary(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(LearnerFactory(organisation=organisation), pass_percentage=None)

    stats, _ = _header_context(organisation, logged_in_client, sitting)
    rows = _summary_rows(organisation, logged_in_client, sitting)

    assert stats[-1] == verdict_text(None, None)
    assert rows["pass_mark"] == verdict_text(None, None)


def test_an_unreadable_score_reads_not_scored_in_the_header_not_no_pass_mark(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(
        LearnerFactory(organisation=organisation),
        pass_percentage=60,
        scores={"score": 0, "max_score": 0},
    )

    stats, _ = _header_context(organisation, logged_in_client, sitting)

    assert stats[-1] == verdict_text(None, 60)


def test_the_quick_view_of_an_unreadable_score_reads_not_scored(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(
        LearnerFactory(organisation=organisation),
        pass_percentage=60,
        scores={"score": 0, "max_score": 0},
    )

    response = _get_quick_view(
        _admin_client(organisation, logged_in_client),
        organisation,
        f"quiz-attempts/{sitting.pk}",
    )

    text = _text(lxml.html.fromstring(response.content.decode()))
    assert "Result Not scored" in text
    assert "No pass mark" not in text


def test_the_back_link_returns_to_the_learner_course_page(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Lovelace"
    )
    sitting = _sitting(learner)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, sitting
    )

    (link,) = document.cssselect("#breadcrumbs a")
    assert "Aviation basics" in _text(link)
    assert link.get("href") == _interface_url(
        organisation.slug,
        f"learner-courses/{sitting.course_attempt.course_progress_id}",
    )


def test_a_course_another_organisation_owns_names_its_owner_in_the_subtitle(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    owner = OrganisationFactory(name="Acme Training")
    learner = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Lovelace"
    )
    sitting = _sitting(learner)
    course = sitting.course_attempt.course_progress.course
    course.organisations.add(owner)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, sitting
    )

    header = _text(_header_of(document))
    assert "Ada Lovelace" in header
    assert "Aviation basics" in header
    assert "Acme Training" in header


def _outside_cohort(organisation: Organisation) -> tuple[User, FormProgress]:
    """A cohort educator, and a learner who is in no cohort they hold."""
    educator = cast(User, UserFactory(staff=True))
    assign_object_role(
        educator, CohortFactory(organisation=organisation), "cohort_admin"
    )
    return educator, _sitting(LearnerFactory(organisation=organisation))


def _through_hidden_cohort(organisation: Organisation) -> tuple[User, FormProgress]:
    """A cohort educator, and a visible learner whose course came through a
    cohort the educator cannot see."""
    visible = CohortFactory(organisation=organisation)
    hidden = CohortFactory(organisation=organisation)
    educator = cast(User, UserFactory(staff=True))
    assign_object_role(educator, visible, "cohort_admin")
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=visible, learner=learner)
    CohortMembershipFactory(cohort=hidden, learner=learner)
    course = CourseFactory(title="Aviation basics")
    registration = CohortCourseRegistrationFactory(cohort=hidden, course=course)
    attempt = CourseFormAttemptFactory(
        form=FormFactory(strategy=FormStrategy.QUIZ),
        course_progress=CourseProgressFactory(
            learner=learner,
            course=course,
            learner_registration=None,
            cohort_registration=registration,
        ),
        form_progress__completed_time=timezone.now(),
        form_progress__scores={"score": 2, "max_score": 3},
    )
    return educator, cast(FormProgress, attempt.form_progress)


def _other_organisations_educator(
    organisation: Organisation,
) -> tuple[User, FormProgress]:
    return (
        organisation_admin_viewer(OrganisationFactory()),
        _sitting(LearnerFactory(organisation=organisation)),
    )


def _without_view_learner(organisation: Organisation) -> tuple[User, FormProgress]:
    educator = cast(User, UserFactory(staff=True))
    assign_object_role(educator, organisation, "organisation_staff_viewer")
    return educator, _sitting(LearnerFactory(organisation=organisation))


def _not_a_quiz(organisation: Organisation) -> tuple[User, FormProgress]:
    return organisation_admin_viewer(organisation), _sitting(
        LearnerFactory(organisation=organisation),
        strategy=FormStrategy.CATEGORY_VALUE_SUM,
    )


def _in_progress(organisation: Organisation) -> tuple[User, FormProgress]:
    return organisation_admin_viewer(organisation), _sitting(
        LearnerFactory(organisation=organisation), completed=False
    )


def _without_a_course_attempt(organisation: Organisation) -> tuple[User, FormProgress]:
    learner = LearnerFactory(organisation=organisation)
    sitting = _sitting(learner)
    sitting.course_attempt.delete()
    return organisation_admin_viewer(organisation), FormProgress.objects.get(
        pk=sitting.pk
    )


def _sat_by_someone_else(organisation: Organisation) -> tuple[User, FormProgress]:
    sitting = _sitting(LearnerFactory(organisation=organisation))
    sitting.user = UserFactory()
    sitting.save()
    return organisation_admin_viewer(organisation), sitting


@pytest.mark.parametrize(
    "build",
    [
        _outside_cohort,
        _through_hidden_cohort,
        _other_organisations_educator,
        _without_view_learner,
        _not_a_quiz,
        _in_progress,
        _without_a_course_attempt,
        _sat_by_someone_else,
    ],
)
@pytest.mark.parametrize("suffix", ["", "/__quick-view"])
def test_a_sitting_the_educator_may_not_open_is_a_404(
    build: Callable[[Organisation], tuple[User, FormProgress]],
    suffix: str,
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    educator, sitting = build(organisation)

    response = logged_in_client(educator).get(
        _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}{suffix}"),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


def _sitting_on_record(record: CourseProgress) -> FormProgress:
    attempt = CourseFormAttemptFactory(
        form=FormFactory(strategy=FormStrategy.QUIZ),
        course_progress=record,
        form_progress__completed_time=timezone.now(),
        form_progress__scores={"score": 2, "max_score": 3},
    )
    return cast(FormProgress, attempt.form_progress)


@pytest.mark.parametrize("suffix", ["", "/__quick-view"])
@pytest.mark.parametrize("cohort", [False, True])
def test_an_earlier_runs_sitting_opens_as_the_courses_tab_links_it(
    cohort: bool,
    suffix: str,
    logged_in_client: Callable[[User], Client],
) -> None:
    """The review page and quick view answered 404 for a sitting on an earlier
    run, though the Courses tab linked it."""
    record = earlier_run_record(cohort=cohort)
    sitting = _sitting_on_record(record)
    organisation = record.learner.organisation

    response = _admin_client(organisation, logged_in_client).get(
        _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}{suffix}"),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200


@pytest.mark.parametrize("suffix", ["", "/__quick-view"])
def test_an_earlier_runs_sitting_through_a_hidden_cohort_is_a_404(
    suffix: str,
    logged_in_client: Callable[[User], Client],
) -> None:
    record = earlier_run_record(cohort=True)
    sitting = _sitting_on_record(record)
    organisation = record.learner.organisation
    visible = CohortFactory(organisation=organisation)
    CohortMembershipFactory(cohort=visible, learner=record.learner)
    educator = cast(User, UserFactory(staff=True))
    assign_object_role(educator, visible, "cohort_admin")

    response = logged_in_client(educator).get(
        _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}{suffix}"),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


def test_the_bare_section_path_is_a_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()

    response = _admin_client(organisation, logged_in_client).get(
        _interface_url(organisation.slug, "quiz-attempts")
    )

    assert response.status_code == 404


def _scoped_request(organisation: Organisation, viewer: User) -> HttpRequest:
    request = HttpRequest()
    request.user = viewer
    cast(OrganisationScopedRequest, request).organisation = organisation
    return request


def test_openable_sitting_ids_costs_no_more_queries_for_twenty_sittings_than_for_two(
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    organisation = OrganisationFactory()
    viewer = organisation_admin_viewer(organisation)
    learner = LearnerFactory(organisation=organisation)
    course_progress = CourseProgressFactory(learner=learner)
    form = FormFactory(strategy=FormStrategy.QUIZ)

    def sit(count: int) -> list[FormProgress]:
        return [
            CourseFormAttemptFactory(
                form=form,
                course_progress=course_progress,
                form_progress__completed_time=timezone.now(),
            ).form_progress
            for _ in range(count)
        ]

    two = sit(2)
    with django_assert_max_num_queries(17) as bound:
        openable_sitting_ids(
            cast(OrganisationScopedRequest, _scoped_request(organisation, viewer)),
            [s.pk for s in two],
        )
    twenty = two + sit(18)

    with django_assert_max_num_queries(len(bound.captured_queries)):
        opened = openable_sitting_ids(
            cast(OrganisationScopedRequest, _scoped_request(organisation, viewer)),
            [s.pk for s in twenty],
        )

    assert len(opened) == 20


def test_the_page_stays_under_its_query_bound(
    logged_in_client: Callable[[User], Client],
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(LearnerFactory(organisation=organisation))
    client = _admin_client(organisation, logged_in_client)
    url = _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}")

    # The attempt's facts are looked up once per request, not once each for
    # the title, the back link and the subtitle. Binding the paper panel asks
    # whether the viewer may use its moderate-mark action, and binding the
    # summary panel asks the same of its give-extra-attempts action; each
    # costs the capability lookup. The Administration menu asks whether the
    # viewer may change the organisation's settings, which costs one more.
    with django_assert_max_num_queries(55):
        response = client.get(url)

    assert response.status_code == 200


def test_the_quick_view_stays_under_its_query_bound(
    logged_in_client: Callable[[User], Client],
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(LearnerFactory(organisation=organisation))
    client = _admin_client(organisation, logged_in_client)
    # The first request in a fresh process fills the ContentType and Site
    # caches with extra lookups, so the bound only holds once they are warm.
    _get_quick_view(client, organisation, f"quiz-attempts/{sitting.pk}")

    with django_assert_max_num_queries(35):
        response = _get_quick_view(client, organisation, f"quiz-attempts/{sitting.pk}")

    assert response.status_code == 200


NOW = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
WAIT_MINUTES = 60


def _limited_sittings(
    organisation: Organisation,
    *,
    sittings: int,
    max_attempts: int = 3,
    retry_wait_minutes: list[int] | None = None,
    last_completed: datetime = NOW - timedelta(days=1),
) -> list[FormProgress]:
    """`sittings` failed sittings of an attempt-limited quiz, oldest first,
    the last completed at `last_completed`."""
    record = CourseProgressFactory(
        learner=LearnerFactory(organisation=organisation),
        course=CourseFactory(title="Aviation basics"),
    )
    quiz = quiz_form("Safety quiz", 60)
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=quiz, order=0
    )
    Form.objects.filter(pk=quiz.pk).update(
        max_attempts=max_attempts, retry_wait_minutes=retry_wait_minutes or []
    )
    return [
        form_progress(
            record,
            quiz,
            completed_time=last_completed - timedelta(days=sittings - 1 - index),
            scores={"score": 0, "max_score": 4},
        )
        for index in range(sittings)
    ]


@time_machine.travel(NOW, tick=False)
def test_a_waiting_learner_shows_the_standing_and_when_the_next_attempt_opens(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    (sitting,) = _limited_sittings(
        organisation,
        sittings=1,
        retry_wait_minutes=[WAIT_MINUTES],
        last_completed=NOW - timedelta(minutes=10),
    )

    rows = _summary_rows(organisation, logged_in_client, sitting)

    assert rows["attempts_standing"].startswith("1 of 3")
    assert "next_attempt_opens" in rows


@time_machine.travel(NOW, tick=False)
def test_a_learner_with_no_attempts_left_shows_the_standing_and_no_opening_time(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sittings = _limited_sittings(organisation, sittings=3)

    rows = _summary_rows(organisation, logged_in_client, sittings[-1])

    assert rows["attempts_standing"].startswith("3 of 3")
    assert "next_attempt_opens" not in rows


@time_machine.travel(NOW, tick=False)
def test_reviewing_an_earlier_sitting_shows_the_learners_standing_now(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sittings = _limited_sittings(organisation, sittings=3)

    rows = _summary_rows(organisation, logged_in_client, sittings[0])

    assert rows["attempts_standing"].startswith("3 of 3")


@time_machine.travel(NOW, tick=False)
def test_a_sitting_on_a_run_a_restart_closed_has_no_standing_row(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    (sitting,) = _limited_sittings(
        organisation,
        sittings=1,
        retry_wait_minutes=[WAIT_MINUTES],
        last_completed=NOW - timedelta(minutes=10),
    )
    record = sitting.course_attempt.course_progress
    restart_course(record.learner, record.course, actor=UserFactory(), reason="Retake")

    rows = _summary_rows(organisation, logged_in_client, sitting)

    assert "attempts_standing" not in rows
    assert "next_attempt_opens" not in rows


def test_a_quiz_that_is_not_attempt_limited_has_no_standing_row(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(LearnerFactory(organisation=organisation))

    rows = _summary_rows(organisation, logged_in_client, sitting)

    assert "attempts_standing" not in rows
    assert "next_attempt_opens" not in rows


def test_a_sitting_whose_placement_was_removed_has_no_standing_row(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    (sitting,) = _limited_sittings(organisation, sittings=1)
    ContentCollectionItem.objects.filter(form_attempts__form_progress=sitting).delete()

    rows = _summary_rows(organisation, logged_in_client, sitting)

    assert "attempts_standing" not in rows


def test_an_attempt_limit_adds_at_most_one_query_to_the_page(
    logged_in_client: Callable[[User], Client],
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    organisation = OrganisationFactory()
    (sitting,) = _limited_sittings(
        organisation, sittings=1, retry_wait_minutes=[WAIT_MINUTES]
    )
    client = _admin_client(organisation, logged_in_client)
    url = _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}")
    Form.objects.filter(pk=sitting.form_id).update(
        max_attempts=0, retry_wait_minutes=[]
    )
    with CaptureQueriesContext(connection) as unlimited:
        assert client.get(url).status_code == 200
    Form.objects.filter(pk=sitting.form_id).update(
        max_attempts=3, retry_wait_minutes=[WAIT_MINUTES]
    )

    with django_assert_max_num_queries(len(unlimited) + 1):
        response = client.get(url)

    assert response.status_code == 200


@time_machine.travel(NOW, tick=False)
def test_the_next_attempt_time_reads_the_same_on_the_review_page_and_the_course_page(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    (sitting,) = _limited_sittings(
        organisation,
        sittings=1,
        retry_wait_minutes=[WAIT_MINUTES],
        last_completed=NOW - timedelta(minutes=10),
    )
    client = _admin_client(organisation, logged_in_client)

    rows = _summary_rows(organisation, logged_in_client, sitting)
    review_time = lxml.html.fromstring(str(rows["next_attempt_opens"]))
    course_page = _get_document(
        client,
        _interface_url(
            organisation.slug,
            f"learner-courses/{sitting.course_attempt.course_progress_id}",
        ),
    )
    # The table row and its card each carry the time.
    course_times = course_page.cssselect(
        "#learner_course_quizzes-table [data-testid='next-attempt-opens'] time"
    )

    assert {t.get("datetime") for t in course_times} == {review_time.get("datetime")}


def _form_page(**kwargs: object) -> FormPage:
    return cast(FormPage, FormPageFactory(**kwargs))


def _paper_sitting(
    organisation: Organisation, form: Form, **progress_kwargs: object
) -> FormProgress:
    attempt = CourseFormAttemptFactory(
        form=form,
        course_progress=CourseProgressFactory(
            learner=LearnerFactory(organisation=organisation)
        ),
        form_progress__completed_time=timezone.now(),
        **{
            f"form_progress__{key}": value
            for key, value in {
                "scores": {"score": 0, "max_score": 0},
                **progress_kwargs,
            }.items()
        },
    )
    return cast(FormProgress, attempt.form_progress)


def _question(
    page: FormPage, text: str, order: int, options: list[tuple[str, bool]]
) -> tuple[FormQuestion, list[QuestionOption]]:
    question = cast(
        FormQuestion,
        FormQuestionFactory(
            form_page=page, question=text, order=order, type="multiple_choice"
        ),
    )
    return question, [
        cast(
            QuestionOption,
            QuestionOptionFactory(
                question=question, text=name, correct=correct, order=i
            ),
        )
        for i, (name, correct) in enumerate(options)
    ]


def _answer(
    sitting: FormProgress, question: FormQuestion, *chosen: QuestionOption
) -> QuestionAnswer:
    answer = cast(
        QuestionAnswer,
        QuestionAnswerFactory(form_progress=sitting, question=question),
    )
    answer.selected_options.add(*chosen)
    return answer


def _quiz() -> Form:
    return cast(Form, FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50))


def _paper_url(organisation: Organisation, sitting: FormProgress) -> str:
    return _interface_url(
        organisation.slug, f"quiz-attempts/{sitting.pk}/__panels/paper"
    )


def _holder_client(
    organisation: Organisation, logged_in_client: Callable[[User], Client]
) -> Client:
    """A client for an organisation admin who also holds the question bank
    viewer role."""
    viewer = organisation_admin_viewer(organisation)
    _grant(viewer, "question_bank_viewer", organisation)
    return logged_in_client(viewer)


def _paper_region(
    client: Client, organisation: Organisation, sitting: FormProgress
) -> lxml.html.HtmlElement:
    """The paper as the htmx fetch the skeleton makes returns it."""
    response = client.get(
        f"{_paper_url(organisation, sitting)}?loaded=1", HTTP_HX_REQUEST="true"
    )
    assert response.status_code == 200
    return lxml.html.fromstring(response.content.decode())


def _paper_text(
    client: Client, organisation: Organisation, sitting: FormProgress
) -> str:
    return _text(_paper_region(client, organisation, sitting))


def _question_views() -> list[AuditLogEntry]:
    return list(AuditLogEntry.unscoped.filter(action="question.viewed"))


def test_the_paper_follows_the_served_order_and_leaves_out_what_was_not_served(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    first = _form_page(form=form, title="Alpha page", order=1)
    second = _form_page(form=form, title="Beta page", order=2)
    q_a, (a_1, a_2) = _question(
        first, "Question A", 1, [("A one", True), ("A two", False)]
    )
    q_b, _ = _question(first, "Question B", 2, [("B one", True), ("B two", False)])
    q_c, (c_1,) = _question(second, "Question C", 1, [("C one", True)])
    sitting = _paper_sitting(
        organisation,
        form,
        served_paper=served_paper_of(
            [(second, [q_c]), (first, [q_a])],
            {q_c: [c_1], q_a: [a_2, a_1]},
        ),
    )
    _answer(sitting, q_a, a_1)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )
    text = _text(region)

    assert text.index("Beta page") < text.index("Question C")
    assert text.index("Question C") < text.index("Alpha page")
    assert text.index("Alpha page") < text.index("Question A")
    assert text.index("A two") < text.index("A one")
    assert "Question B" not in text
    assert str(q_b.id) not in text
    assert str(q_a.id) not in text
    assert region.cssselect(f"#question-{q_a.id}")
    assert not region.cssselect(f"#question-{q_b.id}")
    assert region.cssselect("[data-testid='paper-predates-note']") == []


@pytest.mark.parametrize(
    ("asked_only", "left_out_shown"),
    [(True, False), (False, True)],
    ids=["asked-only", "neither"],
)
def test_a_sitting_without_a_served_paper_says_it_predates_the_record(
    logged_in_client: Callable[[User], Client], asked_only: bool, left_out_shown: bool
) -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    page = _form_page(form=form, title="Only page", order=1)
    q_a, _ = _question(page, "Question A", 1, [("A one", True)])
    _question(page, "Question B", 2, [("B one", True)])
    sitting = _paper_sitting(
        organisation,
        form,
        asked={"pages": [str(page.id)], "questions": [str(q_a.id)], "content": []}
        if asked_only
        else None,
    )

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )
    text = _text(region)

    assert len(region.cssselect("[data-testid='paper-predates-note']")) == 1
    assert "Question A" in text
    assert ("Question B" in text) is left_out_shown


def test_a_served_item_deleted_since_shows_the_missing_note_and_no_stale_score_note(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    page = _form_page(form=form, title="Only page", order=1)
    q_a, (a_1,) = _question(page, "Question A", 1, [("A one", True)])
    q_b, (b_1,) = _question(page, "Question B", 2, [("B one", True)])
    sitting = _paper_sitting(
        organisation,
        form,
        served_paper=served_paper_of([(page, [q_a, q_b])], {q_a: [a_1], q_b: [b_1]}),
    )
    q_b.delete()

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert len(region.cssselect("[data-testid='paper-deleted-items-note']")) == 1
    assert region.cssselect("[data-testid='paper-changed-note']") == []


def _verdicts(region: lxml.html.HtmlElement) -> list[tuple[str | None, str | None]]:
    """Each question's verdict and whether it was answered, in paper order."""
    return [
        (line.get("data-verdict"), line.get("data-answered"))
        for line in region.cssselect("[data-testid='question-verdict']")
    ]


@pytest.mark.parametrize(
    ("chosen", "verdict", "answered", "learner_marks"),
    [
        ([0], "correct", "true", 1),
        ([1], "incorrect", "true", 1),
        ([], "incorrect", "false", 0),
    ],
    ids=["correct", "incorrect", "unanswered"],
)
def test_each_question_shows_its_verdict(
    logged_in_client: Callable[[User], Client],
    chosen: list[int],
    verdict: str,
    answered: str,
    learner_marks: int,
) -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    page = _form_page(form=form, order=1)
    question, options = _question(
        page, "Question A", 1, [("A one", True), ("A two", False)]
    )
    sitting = _paper_sitting(
        organisation,
        form,
        served_paper=served_paper_of([(page, [question])], {question: options}),
    )
    _answer(sitting, question, *[options[index] for index in chosen])

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert _verdicts(region) == [(verdict, answered)]
    assert (
        len(region.cssselect("[data-testid='answer-mark'][data-mark='learner']"))
        == learner_marks
    )


def test_a_free_text_question_shows_the_answer_and_not_marked(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    page = _form_page(form=form, order=1)
    question = cast(
        FormQuestion,
        FormQuestionFactory(form_page=page, question="Explain", type="long_text"),
    )
    sitting = _paper_sitting(
        organisation, form, served_paper=served_paper_of([(page, [question])])
    )
    QuestionAnswerFactory(
        form_progress=sitting, question=question, text_answer="Because lift"
    )

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert "Because lift" in _text(region)
    assert _verdicts(region) == [("not_marked", "true")]


def test_the_paper_has_no_form_fields(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    page = _form_page(form=form, order=1)
    choice, options = _question(page, "Question A", 1, [("A one", True)])
    dropdown = cast(
        FormQuestion,
        FormQuestionFactory(form_page=page, question="Pick", type="dropdown", order=2),
    )
    free_text = cast(
        FormQuestion,
        FormQuestionFactory(
            form_page=page, question="Explain", type="long_text", order=3
        ),
    )
    sitting = _paper_sitting(
        organisation,
        form,
        served_paper=served_paper_of(
            [(page, [choice, dropdown, free_text])], {choice: options, dropdown: []}
        ),
    )
    _answer(sitting, choice, *options)
    QuestionAnswerFactory(
        form_progress=sitting, question=free_text, text_answer="Because lift"
    )

    paper = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert paper.cssselect("input, select, textarea") == []


def _disturbed_paper(
    organisation: Organisation,
    logged_in_client: Callable[[User], Client],
    reason: CompletionReason,
) -> lxml.html.HtmlElement:
    form = _quiz()
    page = _form_page(form=form, order=1)
    question, (one, two) = _question(
        page, "Question A", 1, [("A one", True), ("A two", False)]
    )
    sitting = _paper_sitting(
        organisation,
        form,
        served_paper=served_paper_of([(page, [question])], {question: [one, two]}),
        scores={"score": 1, "max_score": 1},
        completion_reason=reason,
        disturbance_kind=DisturbanceKind.LOGOUT,
        disturbed_at=timezone.now(),
    )
    _answer(sitting, question, one)
    return _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )


def test_an_auto_failed_sitting_shows_the_marks_are_not_counted_note(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()

    region = _disturbed_paper(
        organisation, logged_in_client, CompletionReason.DISTURBED_FAIL
    )

    assert len(region.cssselect("[data-testid='disturbed-fail-note']")) == 1
    assert region.cssselect("[data-testid='paper-changed-note']") == []


def test_a_disturbed_but_marked_sitting_shows_no_not_counted_note(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()

    region = _disturbed_paper(
        organisation, logged_in_client, CompletionReason.DISTURBED_MARK
    )

    assert region.cssselect("[data-testid='disturbed-fail-note']") == []


def test_a_correct_option_changed_after_submission_shows_the_stale_score_note(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    page = _form_page(form=form, order=1)
    question, (one, two) = _question(
        page, "Question A", 1, [("A one", True), ("A two", False)]
    )
    sitting = _paper_sitting(
        organisation,
        form,
        served_paper=served_paper_of([(page, [question])], {question: [one, two]}),
        scores={"score": 1, "max_score": 1},
    )
    _answer(sitting, question, one)
    one.correct = False
    one.save()
    two.correct = True
    two.save()

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert len(region.cssselect("[data-testid='paper-changed-note']")) == 1


def test_a_correct_option_added_after_submission_marks_the_question_incorrect(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    page = _form_page(form=form, order=1)
    question, (one, two) = _question(
        page, "Question A", 1, [("A one", True), ("A two", False)]
    )
    sitting = _paper_sitting(
        organisation,
        form,
        served_paper=served_paper_of([(page, [question])], {question: [one, two]}),
        scores={"score": 1, "max_score": 1},
    )
    _answer(sitting, question, one)
    QuestionOptionFactory(question=question, text="A three", correct=True, order=2)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert len(region.cssselect("[data-testid='paper-changed-note']")) == 1
    assert _verdicts(region) == [("incorrect", "true")]


def test_a_retired_correct_option_left_off_the_paper_neither_marks_nor_lists() -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    page = _form_page(form=form, order=1)
    question, (kept, gone) = _question(
        page, "Question A", 1, [("A one", True), ("A two", True)]
    )
    question.type = "checkboxes"
    question.save()
    retire(gone)
    sitting = _paper_sitting(
        organisation,
        form,
        served_paper=served_paper_of([(page, [question])], {question: [kept]}),
        scores={"score": 1, "max_score": 1},
    )
    _answer(sitting, question, kept)

    context = quiz_attempt_paper_context(sitting)

    marks = cast("dict", context["question_marks"])
    assert marks[question.id].verdict == "correct"
    assert context["options_added_since"] == {}
    assert context["score_outdated"] is False


def test_an_option_added_after_submission_is_listed_last_and_labelled(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    page = _form_page(form=form, order=1)
    question, (one, two) = _question(
        page, "Question A", 1, [("A one", True), ("A two", False)]
    )
    sitting = _paper_sitting(
        organisation,
        form,
        served_paper=served_paper_of([(page, [question])], {question: [two, one]}),
    )
    _answer(sitting, question, one)
    QuestionOptionFactory(question=question, text="A three", correct=True, order=2)

    paper = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    rows = paper.cssselect("[data-testid='answer-option']")
    assert [row.text_content().split()[:2] for row in rows] == [
        ["A", "two"],
        ["A", "one"],
        ["A", "three"],
    ]
    assert [
        [mark.get("data-mark") for mark in row.cssselect("[data-testid='answer-mark']")]
        for row in rows
    ] == [[], ["learner", "correct"], ["correct"]]
    assert [
        len(row.cssselect("[data-testid='added-option-mark']")) for row in rows
    ] == [0, 0, 1]


def _sized_sitting(
    organisation: Organisation, page_count: int, questions_per_page: int
) -> FormProgress:
    form = _quiz()
    served: list[tuple[FormPage, list[FormQuestion | FormContent]]] = []
    options: dict[FormQuestion, list[QuestionOption]] = {}
    for number in range(page_count):
        page = _form_page(form=form, order=number)
        children: list[FormQuestion | FormContent] = []
        for index in range(questions_per_page):
            question, question_options = _question(
                page,
                f"Question {number}-{index}",
                index,
                [("Yes", True), ("No", False)],
            )
            children.append(question)
            options[question] = question_options
        served.append((page, children))
    sitting = _paper_sitting(
        organisation, form, served_paper=served_paper_of(served, options)
    )
    for question, question_options in options.items():
        _answer(sitting, question, question_options[0])
    return sitting


def test_a_thirty_question_paper_costs_no_more_queries_than_a_three_question_one(
    logged_in_client: Callable[[User], Client],
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    organisation = OrganisationFactory()
    client = _holder_client(organisation, logged_in_client)
    small = _sized_sitting(organisation, 1, 3)
    large = _sized_sitting(organisation, 3, 10)
    with CaptureQueriesContext(connection) as baseline:
        _paper_region(client, organisation, small)

    with django_assert_max_num_queries(len(baseline)):
        region = _paper_region(client, organisation, large)

    assert "Question 2-9" in region.text_content()


def test_the_quick_view_shows_the_title_the_subtitle_six_rows_and_no_link_in_its_body(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Lovelace"
    )
    sitting = _sitting(learner)

    response = _get_quick_view(
        _admin_client(organisation, logged_in_client),
        organisation,
        f"quiz-attempts/{sitting.pk}",
    )

    assert response.status_code == 200
    document = lxml.html.fromstring(response.content.decode())
    (frame,) = document.cssselect("[data-quick-view-title]")
    title = frame.get("data-quick-view-title")
    assert title.startswith("Safety quiz")
    assert "1" in title
    assert frame.get("data-quick-view-subtitle") == "Ada Lovelace"
    assert len(document.cssselect("dt")) == 6
    # The quick view header's "Open full page" icon is the one link to the
    # review page. The body used to add a second one.
    assert document.cssselect("a") == []


def test_the_quick_view_of_a_quiz_with_no_pass_mark_says_so(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(LearnerFactory(organisation=organisation), pass_percentage=None)

    response = _get_quick_view(
        _admin_client(organisation, logged_in_client),
        organisation,
        f"quiz-attempts/{sitting.pk}",
    )

    document = lxml.html.fromstring(response.content.decode())
    (result,) = document.cssselect("[data-testid='quick-view-result']")
    assert result.get("data-result") == "no-pass-mark"
    assert len(document.cssselect("[data-testid='no-pass-mark']")) == 1


def test_a_quick_view_request_that_is_not_htmx_redirects_to_the_page(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting(LearnerFactory(organisation=organisation))
    page = _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}")

    response = _admin_client(organisation, logged_in_client).get(f"{page}/__quick-view")

    assert response.status_code == 302
    assert response["Location"] == page


def _gated_sitting(organisation: Organisation) -> tuple[FormProgress, Form]:
    form = _quiz()
    page = _form_page(form=form, order=1)
    question, options = _question(
        page, "Secret question", 1, [("Hidden option", True), ("Other option", False)]
    )
    sitting = _paper_sitting(
        organisation,
        form,
        served_paper=served_paper_of([(page, [question])], {question: options}),
    )
    _answer(sitting, question, options[0])
    return sitting, form


def test_the_pages_first_render_holds_the_skeleton_and_no_question_text_for_a_holder(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, _ = _gated_sitting(organisation)

    response = _holder_client(organisation, logged_in_client).get(
        _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}")
    )

    content = response.content.decode()
    assert lxml.html.fromstring(content).cssselect("[hx-get*='loaded=1']")
    assert "Secret question" not in content
    assert "Hidden option" not in content
    assert _question_views() == []


def test_a_holders_htmx_load_shows_the_paper_and_logs_one_view(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, form = _gated_sitting(organisation)

    text = _paper_text(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    (entry,) = _question_views()
    assert "Secret question" in text
    assert "Hidden option" in text
    assert entry.target == sitting
    assert entry.organisation == organisation
    assert subject_key(sitting.course_attempt.course_progress.learner) in entry.subjects
    assert entry.details == {
        "surface": "attempt_review",
        "forms": [{"id": str(form.pk), "title": form.title}],
    }


def test_the_logged_view_is_listed_on_the_learners_history_tab(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, _ = _gated_sitting(organisation)
    client = _holder_client(organisation, logged_in_client)
    _paper_region(client, organisation, sitting)

    history = _learner_page(
        client, sitting.course_attempt.course_progress.learner, "history"
    ).text_content()

    assert get_audit_action("question.viewed").label in history


def test_a_sitting_of_a_learner_in_another_organisation_does_not_open_under_this_one(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, _ = _gated_sitting(OrganisationFactory())

    response = _holder_client(organisation, logged_in_client).get(
        f"{_paper_url(organisation, sitting)}?loaded=1", HTTP_HX_REQUEST="true"
    )

    assert response.status_code == 404
    assert _question_views() == []


def test_a_non_holder_sees_the_hidden_note_and_nothing_is_logged(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, _ = _gated_sitting(organisation)

    region = _paper_region(
        _admin_client(organisation, logged_in_client), organisation, sitting
    )
    text = _text(region)

    assert QUESTION_DETAIL_HIDDEN_NOTE in text
    assert "Secret question" not in text
    assert "Hidden option" not in text
    assert _question_views() == []


def test_a_plain_get_by_a_holder_shows_no_paper_and_logs_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, _ = _gated_sitting(organisation)

    response = _holder_client(organisation, logged_in_client).get(
        f"{_paper_url(organisation, sitting)}?loaded=1"
    )

    content = response.content.decode()
    assert QUESTION_DETAIL_NEEDS_JAVASCRIPT_NOTE in content
    assert "Secret question" not in content
    assert _question_views() == []


def test_a_superuser_sees_the_paper_and_it_is_logged(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, _ = _gated_sitting(organisation)

    text = _paper_text(
        logged_in_client(cast(User, UserFactory(superuser=True))),
        organisation,
        sitting,
    )

    assert "Secret question" in text
    assert len(_question_views()) == 1


def test_the_header_stats_and_summary_are_the_same_for_a_holder_and_a_non_holder(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, _ = _gated_sitting(organisation)

    holder_page = _page(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )
    admin_page = _page(
        _admin_client(organisation, logged_in_client), organisation, sitting
    )

    assert _text(_header_of(holder_page)) == _text(_header_of(admin_page))
    assert _text(holder_page.cssselect("section[data-panel='summary']")[0]) == _text(
        admin_page.cssselect("section[data-panel='summary']")[0]
    )


def _sitting_on_version_one(
    organisation: Organisation,
    *,
    source_commit: str = "c1",
    from_migration: bool = False,
) -> tuple[VersionedQuiz, FormProgress]:
    """A sitting that chose version 1's correct option, before any revision."""
    quiz = versioned_quiz(source_commit, from_migration)
    sitting = _paper_sitting(
        organisation,
        quiz.form,
        served_paper=quiz.paper,
        scores={"score": 1, "max_score": 1},
    )
    _answer(sitting, quiz.question, quiz.right)
    return quiz, sitting


def _sitting_answered_on_version_one(organisation: Organisation) -> FormProgress:
    """A sitting that chose version 1's correct option, after the question was
    revised to version 2 with the other option correct."""
    quiz, sitting = _sitting_on_version_one(organisation)
    revise_to_version_two(quiz)
    return sitting


def _version_rows(
    region: lxml.html.HtmlElement,
) -> list[tuple[str | None, str | None, str | None]]:
    """Each version row's number, retired flag and badge tone."""
    return [
        (
            row.get("data-version"),
            row.get("data-retired"),
            row.cssselect("[data-tone]")[0].get("data-tone"),
        )
        for row in region.cssselect('[data-testid="question-version"]')
    ]


CURRENT_ROW = ("1", "false", "success")
SUPERSEDED_ROW = ("1", "false", "warning")
RETIRED_ROW = ("1", "true", "muted")
NOT_RECORDED_ROW = ("", "false", "muted")
RETIRED_NOT_RECORDED_ROW = ("", "true", "muted")


def test_a_sitting_on_the_latest_version_reads_current(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    _, sitting = _sitting_on_version_one(organisation)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert _version_rows(region) == [CURRENT_ROW]


def test_a_sitting_on_a_revised_question_reads_superseded_and_keeps_its_wording(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting_answered_on_version_one(organisation)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert _version_rows(region) == [SUPERSEDED_ROW]
    # The badge names the newest version.
    assert (
        "2"
        in region.cssselect('[data-testid="question-version"] [data-tone]')[
            0
        ].text_content()
    )
    assert "Original wording" in region.text_content()
    assert "Original right" in region.text_content()


def test_a_sitting_without_a_served_paper_reads_version_not_recorded_on_every_question(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    page = _form_page(form=form, order=1)
    _question(page, "Question A", 1, [("A one", True)])
    _question(page, "Question B", 2, [("B one", True)])
    sitting = _paper_sitting(organisation, form)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert _version_rows(region) == [NOT_RECORDED_ROW] * 2
    assert len(region.cssselect("[data-testid='paper-predates-note']")) == 1


def test_a_served_question_with_no_pinned_version_reads_version_not_recorded(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    quiz = versioned_quiz()
    paper = cast(ServedPaper, {**quiz.paper, "versions": {}})
    sitting = _paper_sitting(organisation, quiz.form, served_paper=paper)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert _version_rows(region) == [NOT_RECORDED_ROW]


def _sitting_without_paper_answered_on_version_one(
    organisation: Organisation,
) -> tuple[VersionedQuiz, FormProgress]:
    """A sitting with no served paper whose answer records version 1, the way
    the version backfill left older sittings."""
    quiz = versioned_quiz()
    sitting = _paper_sitting(
        organisation, quiz.form, scores={"score": 1, "max_score": 1}
    )
    answer = _answer(sitting, quiz.question, quiz.right)
    answer.question_version = FormQuestionVersion.objects.get(question=quiz.question)
    answer.save()
    return quiz, sitting


def test_a_sitting_without_a_served_paper_reads_the_version_its_answer_records(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    quiz, sitting = _sitting_without_paper_answered_on_version_one(organisation)
    revise_to_version_two(quiz)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert _version_rows(region) == [SUPERSEDED_ROW]
    text = _text(region)
    assert "Original wording" in text
    assert "Revised wording" not in text
    assert "Original right" in text
    assert _verdicts(region) == [("correct", "true")]
    (row,) = region.cssselect('[data-testid="question-version"]')
    assert row.cssselect("time")
    assert row.cssselect("code")[0].text_content() == "c1"


def test_an_unanswered_question_on_a_sitting_without_a_served_paper_reads_version_not_recorded(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    quiz, sitting = _sitting_without_paper_answered_on_version_one(organisation)
    _question(quiz.question.form_page, "Unanswered", 1, [("U one", True)])

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert _version_rows(region) == [CURRENT_ROW, NOT_RECORDED_ROW]


def test_a_retired_question_on_a_sitting_without_a_served_paper_reads_its_answered_version(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    quiz, sitting = _sitting_without_paper_answered_on_version_one(organisation)
    retire(quiz.question)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert _version_rows(region) == [RETIRED_ROW]


def test_a_non_holder_sees_no_version_line(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting_answered_on_version_one(organisation)

    region = _paper_region(
        _admin_client(organisation, logged_in_client), organisation, sitting
    )

    assert region.cssselect('[data-testid="question-version"]') == []
    assert region.cssselect("[data-version]") == []


def test_a_retired_question_with_a_newer_version_reads_retired_and_keeps_its_paper(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    quiz, sitting = _sitting_on_version_one(organisation)
    revise_to_version_two(quiz)
    retire(quiz.question)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert _version_rows(region) == [RETIRED_ROW]
    text = _text(region)
    assert "Original wording" in text
    assert "Original right" in text
    assert _verdicts(region) == [("correct", "true")]


def test_a_retired_question_with_no_served_paper_reads_version_not_recorded_retired(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    page = _form_page(form=form, order=1)
    question, _ = _question(page, "Question A", 1, [("A one", True)])
    sitting = _paper_sitting(organisation, form)
    retire(question)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert _version_rows(region) == [RETIRED_NOT_RECORDED_ROW]


def test_a_non_holder_sees_no_retired_state_on_a_retired_question(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    quiz, sitting = _sitting_on_version_one(organisation)
    retire(quiz.question)

    region = _paper_region(
        _admin_client(organisation, logged_in_client), organisation, sitting
    )

    assert region.cssselect('[data-testid="question-version"]') == []
    assert region.cssselect("[data-retired]") == []


def test_a_holders_load_of_a_versioned_sitting_logs_one_question_view(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    _, sitting = _sitting_on_version_one(organisation)

    _paper_region(_holder_client(organisation, logged_in_client), organisation, sitting)

    assert len(_question_views()) == 1


def test_the_latest_version_lookup_adds_exactly_one_query_to_the_paper(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    client = _holder_client(organisation, logged_in_client)
    sitting = _sitting_answered_on_version_one(organisation)
    _paper_region(client, organisation, sitting)
    with CaptureQueriesContext(connection) as with_lookup:
        _paper_region(client, organisation, sitting)

    with (
        patch(
            "freedom_ls.educator_interface.panels.learner.quiz_attempt.latest_versions",
            return_value={},
        ),
        CaptureQueriesContext(connection) as without_lookup,
    ):
        _paper_region(client, organisation, sitting)

    assert len(with_lookup) == len(without_lookup) + 1


def test_the_question_quick_view_does_not_look_up_latest_versions(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    quiz, sitting = _sitting_on_version_one(organisation)
    lookup = Mock()

    with patch(
        "freedom_ls.educator_interface.panels.learner.quiz_attempt.latest_versions",
        lookup,
    ):
        _question_quick_view(
            _holder_client(organisation, logged_in_client),
            organisation,
            sitting,
            quiz.question,
        )

    lookup.assert_not_called()


def test_the_paper_shows_the_wording_of_the_version_the_sitting_was_served(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting_answered_on_version_one(organisation)

    text = _paper_text(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert "Original wording" in text
    assert "Original right" in text
    assert "Revised wording" not in text


def test_the_paper_marks_the_answer_on_the_version_the_sitting_was_served(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting = _sitting_answered_on_version_one(organisation)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert _verdicts(region) == [("correct", "true")]


def test_a_sitting_on_a_revised_question_lists_no_option_added_since() -> None:
    organisation = OrganisationFactory()
    sitting = _sitting_answered_on_version_one(organisation)

    context = quiz_attempt_paper_context(sitting)

    assert context["options_added_since"] == {}


def test_a_sitting_of_an_earlier_run_opens_when_the_earlier_runs_are_shown(
    mock_site_context: object,
) -> None:
    earlier = earlier_run_record(cohort=False)
    organisation = earlier.learner.organisation
    sitting = CourseFormAttemptFactory(
        course_progress=earlier,
        form=FormFactory(strategy=FormStrategy.QUIZ),
        form_progress__user=earlier.learner.user,
        form_progress__completed_time=timezone.now(),
    ).form_progress
    request = cast(
        OrganisationScopedRequest,
        _scoped_request(organisation, organisation_admin_viewer(organisation)),
    )
    current = visible_registrations_with_progress(earlier.learner, request)
    earlier_runs = visible_earlier_runs(earlier.learner, request)

    without = openable_sitting_ids(
        request, [sitting.pk], shown_registrations={earlier.learner.pk: current}
    )
    with_earlier = openable_sitting_ids(
        request,
        [sitting.pk],
        shown_registrations={earlier.learner.pk: [*current, *earlier_runs]},
    )

    assert (without, with_earlier) == (set(), {sitting.pk})


def _moderator_client(
    organisation: Organisation, logged_in_client: Callable[[User], Client]
) -> Client:
    """A client for an organisation admin who may moderate marks and see
    question detail."""
    viewer = organisation_admin_viewer(organisation)
    _grant(viewer, "question_bank_viewer", organisation)
    _grant(viewer, "mark_moderator", organisation)
    return logged_in_client(viewer)


def _marked_sitting(
    organisation: Organisation,
) -> tuple[FormProgress, FormQuestion, FormQuestion]:
    """A sitting with one question marked wrong and one the system does not
    mark, stored as 0 of 2."""
    form = _quiz()
    page = _form_page(form=form, order=1)
    marked, (_right, wrong) = _question(
        page, "Marked question", 1, [("Right", True), ("Wrong", False)]
    )
    unmarked, _ = _question(page, "Unmarked question", 2, [("Only", False)])
    sitting = _paper_sitting(organisation, form, scores={"score": 0, "max_score": 2})
    _answer(sitting, marked, wrong)
    return sitting, marked, unmarked


def _moderate(
    sitting: FormProgress,
    question: FormQuestion,
    *,
    awarded: bool,
    reason: str = "The marker overlooked it.",
    expected_current_id: UUID | None = None,
) -> None:
    moderate_mark(
        sitting=sitting,
        question=question,
        awarded=awarded,
        moderator=cast(User, UserFactory()),
        reason=reason,
        expected_current_id=expected_current_id,
    )


def _question_quick_view(
    client: Client,
    organisation: Organisation,
    sitting: FormProgress,
    question: FormQuestion | str,
) -> lxml.html.HtmlElement:
    response = client.get(
        _quick_view_url(organisation.slug, f"quiz-attempts/{sitting.pk}"),
        {"question": str(getattr(question, "id", question))},
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    return lxml.html.fromstring(response.content.decode())


def test_a_moderated_sitting_shows_the_system_score_and_a_moderated_badge_in_the_header(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(organisation)
    _moderate(sitting, marked, awarded=True)

    stats, badge = _header_context(organisation, logged_in_client, sitting)

    assert badge == MODERATED_BADGE
    assert stats[0] == "1/2"
    assert stats[-1] == "0/2"


def test_an_unmoderated_sitting_has_no_system_score_or_moderated_badge(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, _, _ = _marked_sitting(organisation)

    stats, badge = _header_context(organisation, logged_in_client, sitting)

    assert badge is None
    # Score, percentage and result, with no system score after them.
    assert len(stats) == 3


def test_the_summary_lists_the_system_result_of_a_moderated_sitting_only(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(organisation)
    before = _summary_rows(organisation, logged_in_client, sitting)
    _moderate(sitting, marked, awarded=True)

    after = _summary_rows(organisation, logged_in_client, sitting)

    assert "system_result" not in before
    assert after["system_result"] == verdict_text(False, 50)


def test_each_question_carries_its_effective_and_its_system_verdict(
    mock_site_context: object,
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, unmarked = _marked_sitting(organisation)
    _moderate(sitting, marked, awarded=True)

    marks = quiz_attempt_paper_context(sitting)["question_marks"]

    assert isinstance(marks, dict)
    assert (marks[marked.id].verdict, marks[marked.id].system_verdict) == (
        "correct",
        "incorrect",
    )
    assert marks[marked.id].mark_moderation is not None
    assert (marks[unmarked.id].verdict, marks[unmarked.id].system_verdict) == (
        "not_marked",
        "not_marked",
    )
    assert marks[unmarked.id].mark_moderation is None


def _verdict_lines(region: lxml.html.HtmlElement) -> dict[str, lxml.html.HtmlElement]:
    return {
        line.xpath("ancestor::div[starts-with(@id, 'question-')]")[0].get("id"): line
        for line in region.cssselect("[data-testid='question-verdict']")
    }


def _svg_bodies(element: lxml.html.HtmlElement) -> list[str]:
    return [
        "".join(
            lxml.html.tostring(child, encoding="unicode")
            for child in svg.iterchildren()
        )
        for svg in element.cssselect("svg")
    ]


def _icon_body(name: str) -> str:
    html = Template(f'{{% load icon_tags %}}{{% icon "{name}" %}}').render(Context())
    (body,) = _svg_bodies(lxml.html.fromstring(html))
    return body


def test_a_marked_question_offers_its_mark_details_to_a_moderator_and_never_an_unmarked_one(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, unmarked = _marked_sitting(organisation)

    lines = _verdict_lines(
        _paper_region(
            _moderator_client(organisation, logged_in_client), organisation, sitting
        )
    )

    marked_buttons = lines[f"question-{marked.id}"].cssselect("a")
    (button,) = marked_buttons
    assert "1" in button.get("aria-label")
    glyphs = _svg_bodies(button)
    assert _icon_body("mark_details") in glyphs
    assert _icon_body("quick_view") not in glyphs
    assert button.get("href").endswith(f"#question-{marked.id}")
    assert lines[f"question-{unmarked.id}"].cssselect("a") == []


def test_a_viewer_who_cannot_moderate_sees_no_button_on_an_unmoderated_question(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(organisation)

    lines = _verdict_lines(
        _paper_region(
            _holder_client(organisation, logged_in_client), organisation, sitting
        )
    )

    assert lines[f"question-{marked.id}"].cssselect("a") == []


def test_a_moderated_question_shows_its_badge_and_button_to_a_viewer_who_cannot_moderate(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(organisation)
    _moderate(sitting, marked, awarded=True)

    line = _verdict_lines(
        _paper_region(
            _holder_client(organisation, logged_in_client), organisation, sitting
        )
    )[f"question-{marked.id}"]

    assert line.get("data-verdict") == "correct"
    assert len(line.cssselect("[data-testid='moderated-badge']")) == 1
    assert len(line.cssselect("a")) == 1


def test_a_moderation_alone_does_not_raise_the_outdated_note(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(organisation)
    _moderate(sitting, marked, awarded=True)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    assert region.cssselect("[data-testid='paper-changed-note']") == []


def _mark_rows(view: lxml.html.HtmlElement) -> list[tuple[str | None, str | None]]:
    """Which marks the question quick view lists, and how each reads."""
    return [
        (row.get("data-mark"), row.get("data-verdict"))
        for row in view.cssselect("[data-testid='mark-row']")
    ]


def test_the_question_quick_view_shows_one_mark_when_unmoderated(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(organisation)

    view = _question_quick_view(
        _moderator_client(organisation, logged_in_client), organisation, sitting, marked
    )

    assert _mark_rows(view) == [("current", "incorrect")]
    assert "Marked question" in _text(view)
    assert view.cssselect("[data-testid='mark-history-row']") == []


def test_the_question_quick_view_shows_the_system_and_moderated_marks_and_the_history(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(organisation)
    _moderate(sitting, marked, awarded=True, reason="First reason")
    first = sitting.mark_moderations.get()
    _moderate(
        sitting,
        marked,
        awarded=False,
        reason="Second reason",
        expected_current_id=first.pk,
    )

    view = _question_quick_view(
        _moderator_client(organisation, logged_in_client), organisation, sitting, marked
    )

    assert _mark_rows(view) == [("system", "incorrect"), ("moderated", "incorrect")]
    newest, oldest = view.cssselect("[data-testid='mark-history-row']")
    assert (newest.get("data-current"), newest.get("data-set-back")) == ("true", "true")
    assert "Second reason" in _text(newest)
    assert (
        oldest.get("data-current"),
        oldest.get("data-set-back"),
        oldest.get("data-awarded"),
    ) == ("false", "false", "true")
    assert "First reason" in _text(oldest)


def test_a_reason_is_escaped_in_the_question_quick_view(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(organisation)
    _moderate(sitting, marked, awarded=True, reason="<script>alert(1)</script>")

    view = _question_quick_view(
        _moderator_client(organisation, logged_in_client), organisation, sitting, marked
    )

    assert view.cssselect("script") == []
    assert "<script>alert(1)</script>" in _text(view)


def test_the_question_quick_view_withholds_everything_without_question_detail(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(organisation)
    _moderate(sitting, marked, awarded=True, reason="Secret reason")

    view = _question_quick_view(
        _admin_client(organisation, logged_in_client), organisation, sitting, marked
    )

    assert _text(view) == QUESTION_DETAIL_HIDDEN_NOTE


@pytest.mark.parametrize(
    "question", ["not-a-uuid", "00000000-0000-0000-0000-000000000000"]
)
def test_an_unknown_question_is_a_404_on_the_question_quick_view(
    logged_in_client: Callable[[User], Client], question: str
) -> None:
    organisation = OrganisationFactory()
    sitting, _, _ = _marked_sitting(organisation)

    response = _moderator_client(organisation, logged_in_client).get(
        _quick_view_url(organisation.slug, f"quiz-attempts/{sitting.pk}"),
        {"question": question},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


def test_a_question_of_another_sitting_is_a_404_on_the_question_quick_view(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, _, _ = _marked_sitting(organisation)
    _, foreign, _ = _marked_sitting(organisation)

    response = _moderator_client(organisation, logged_in_client).get(
        _quick_view_url(organisation.slug, f"quiz-attempts/{sitting.pk}"),
        {"question": str(foreign.id)},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


def test_a_sitting_the_viewer_cannot_open_is_a_404_on_the_question_quick_view(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(OrganisationFactory())

    response = _moderator_client(organisation, logged_in_client).get(
        _quick_view_url(organisation.slug, f"quiz-attempts/{sitting.pk}"),
        {"question": str(marked.id)},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404


def _moderate_triggers(view: lxml.html.HtmlElement) -> list[lxml.html.HtmlElement]:
    return cast(
        "list[lxml.html.HtmlElement]",
        view.cssselect("[hx-get*='__actions/moderate-mark']"),
    )


def test_the_question_quick_view_offers_award_mark_for_a_question_marked_wrong(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(organisation)

    view = _question_quick_view(
        _moderator_client(organisation, logged_in_client), organisation, sitting, marked
    )

    (trigger,) = _moderate_triggers(view)
    assert "Award" in trigger.get("aria-label")
    assert "1" in trigger.get("aria-label")
    assert trigger.get("hx-get") == (
        f"{moderate_mark_action_url(organisation, sitting)}?question={marked.id}"
    )


def test_the_question_quick_view_offers_remove_mark_for_a_question_marked_right(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(organisation)
    _moderate(sitting, marked, awarded=True)

    view = _question_quick_view(
        _moderator_client(organisation, logged_in_client), organisation, sitting, marked
    )

    (trigger,) = _moderate_triggers(view)
    assert "Remove" in trigger.get("aria-label")


def test_the_question_quick_view_offers_no_trigger_without_the_moderating_capability(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, marked, _ = _marked_sitting(organisation)
    viewer = organisation_admin_viewer(organisation)
    _grant(viewer, "question_bank_viewer", organisation)

    view = _question_quick_view(logged_in_client(viewer), organisation, sitting, marked)

    assert _moderate_triggers(view) == []


def test_the_question_quick_view_offers_no_trigger_for_a_question_the_system_does_not_mark(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    sitting, _, unmarked = _marked_sitting(organisation)

    view = _question_quick_view(
        _moderator_client(organisation, logged_in_client),
        organisation,
        sitting,
        unmarked,
    )

    assert _moderate_triggers(view) == []


def test_a_version_row_shows_the_saved_date_and_the_short_commit(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    commit = "0123456789abcdef0123456789abcdef01234567"  # pragma: allowlist secret
    quiz, sitting = _sitting_on_version_one(organisation, source_commit=commit)
    saved_at = FormQuestionVersion.objects.get(question=quiz.question).saved_at

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    row = region.cssselect('[data-testid="question-version"]')[0]
    (time_element,) = row.cssselect("time")
    assert time_element.get("datetime") == saved_at.isoformat(timespec="seconds")
    (code_element,) = row.cssselect("code")
    assert code_element.text_content() == commit[:7]
    assert code_element.get("title") == commit


@pytest.mark.parametrize("from_migration", [False, True])
def test_a_version_row_with_a_blank_commit_shows_the_date_and_no_commit(
    logged_in_client: Callable[[User], Client], from_migration: bool
) -> None:
    organisation = OrganisationFactory()
    _, sitting = _sitting_on_version_one(
        organisation, source_commit="", from_migration=from_migration
    )

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    row = region.cssselect('[data-testid="question-version"]')[0]
    assert _version_rows(region) == [CURRENT_ROW]
    assert len(row.cssselect("time")) == 1
    assert row.cssselect("code") == []


def test_a_version_row_with_no_pinned_version_shows_no_date_and_no_commit(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    form = _quiz()
    page = _form_page(form=form, order=1)
    _question(page, "Question A", 1, [("A one", True)])
    sitting = _paper_sitting(organisation, form)

    region = _paper_region(
        _holder_client(organisation, logged_in_client), organisation, sitting
    )

    row = region.cssselect('[data-testid="question-version"]')[0]
    assert row.cssselect("time") == []
    assert row.cssselect("code") == []


def test_the_quick_view_times_are_left_for_the_browser_to_put_in_its_own_zone(
    logged_in_client: Callable[[User], Client],
) -> None:
    """Started and Completed in the quick view were printed in the server zone,
    where the review page's summary converts them in the browser."""
    organisation = OrganisationFactory()
    sitting = _sitting(
        LearnerFactory(organisation=organisation),
    )

    response = _get_quick_view(
        _admin_client(organisation, logged_in_client),
        organisation,
        f"quiz-attempts/{sitting.pk}",
    )

    quick_view = lxml.html.fromstring(response.content.decode())
    started, completed = [
        quick_view.cssselect(f"[data-testid='{name}'] time[x-data='localTime']")
        for name in ("quick-view-started", "quick-view-completed")
    ]
    assert [t.get("datetime") for t in started] == [
        sitting.start_time.astimezone(UTC).isoformat(timespec="seconds")
    ]
    assert [t.get("datetime") for t in completed] == [
        cast(datetime, sitting.completed_time)
        .astimezone(UTC)
        .isoformat(timespec="seconds")
    ]


def test_the_next_attempt_time_in_a_status_cell_is_left_for_the_browser_to_convert() -> (
    None
):
    """The Quiz results cell printed "Next attempt opens" in the server zone."""
    lines = AttemptStatusLines(
        first_line="1 of 3 used",
        opens_at=datetime(2026, 12, 18, 17, 21, tzinfo=UTC),
    )

    cell = lxml.html.fromstring(
        render_to_string(
            "educator_interface/partials/attempt_status_lines.html", {"lines": lines}
        )
    )

    (opens,) = cell.cssselect("time[x-data='localTime']")
    assert opens.get("datetime") == "2026-12-18T17:21:00+00:00"


def test_the_saved_time_of_a_question_version_is_left_for_the_browser_to_convert() -> (
    None
):
    """The paper printed a version's "Saved" time in the server zone."""
    question = Mock(id=UUID(int=1))
    line = QuestionVersionLine(
        badge=StatusBadge("success", "Current"),
        saved_at=datetime(2026, 12, 18, 17, 13, tzinfo=UTC),
        source_commit="",
        number=1,
        retired=False,
    )

    row = lxml.html.fromstring(
        render_to_string(
            "educator_interface/partials/quiz_attempt_version.html",
            {"question": question, "question_versions": {question.id: line}},
        )
    )

    (saved,) = row.cssselect("time[x-data='localTime']")
    assert saved.get("datetime") == "2026-12-18T17:13:00+00:00"
