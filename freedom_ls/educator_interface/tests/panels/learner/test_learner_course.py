"""The learner course page: educator_interface/panels/learner/learner_course.py."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import uuid4

import lxml.html
import pytest
import time_machine
from pytest_django.fixtures import DjangoAssertNumQueries

from django.test import Client
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.content_engine.tests.helpers import collection_item_for
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.educator_interface.panels.learner.learner_course import _quiz_row
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _get_quick_view,
    _header_of,
    _interface_url,
    organisation_admin_viewer,
)
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormProgress,
    FormQuestion,
    FormStrategy,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Learner, LearnerCourseRegistration
from freedom_ls.learner_progress.attempts import AttemptDecision
from freedom_ls.learner_progress.factories import (
    AutoExitFactory,
    CourseFormAttemptFactory,
    CourseProgressFactory,
    ExtraAttemptEntryFactory,
)
from freedom_ls.learner_progress.mark_moderation import moderate_mark
from freedom_ls.learner_progress.models import (
    AutoExit,
    AutoExitTrigger,
    CourseProgress,
    ExtraAttemptEntry,
    PresenceExit,
)
from freedom_ls.learner_progress.tests.helpers import earlier_run_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.reports.report_data import QuizResult
from freedom_ls.reports.tests.helpers import form_progress, quiz_form, topic_progress
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.panel_triggers import trigger_url

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("mock_site_context")]

# Includes the pause panel's policy resolution and pause count, and the Registration
# panel's look-up of the run the learner's work is recorded under, which cost the same
# whatever the number of quizzes.
PAGE_QUERY_BOUND = 68
NOW = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
WAIT_MINUTES = 60


def _warm_process_caches(client: Client, url: str) -> None:
    """Render the page once so the ContentType and Site caches are filled. They
    outlive a test, so without this a query budget would depend on which test ran
    first."""
    client.get(url)


def _learner(organisation: Organisation) -> Learner:
    return cast(
        Learner,
        LearnerFactory(
            organisation=organisation,
            user__first_name="Ada",
            user__last_name="Lovelace",
        ),
    )


def _quiz_in(course: Course, title: str, pass_percentage: int | None = 50) -> Form:
    quiz = quiz_form(title, pass_percentage)
    ContentCollectionItemFactory(
        collection_object=course,
        child_object=quiz,
        order=course.items.count(),
    )
    return quiz


def _record(learner: Learner, title: str = "Aviation basics") -> CourseProgress:
    return cast(
        CourseProgress,
        CourseProgressFactory(learner=learner, course=CourseFactory(title=title)),
    )


def _sit(
    record: CourseProgress, quiz: Form, score: int, *, days_ago: int = 0
) -> object:
    return form_progress(
        record,
        quiz,
        completed_time=timezone.now() - timedelta(days=days_ago),
        scores={"score": score, "max_score": 4},
    )


def _admin_client(
    organisation: Organisation, logged_in_client: Callable[[User], Client]
) -> Client:
    return logged_in_client(organisation_admin_viewer(organisation))


def _url(organisation: Organisation, record: CourseProgress, suffix: str = "") -> str:
    return _interface_url(organisation.slug, f"learner-courses/{record.pk}{suffix}")


def _page(
    client: Client, organisation: Organisation, record: CourseProgress
) -> lxml.html.HtmlElement:
    return _get_document(client, _url(organisation, record))


def _text(element: lxml.html.HtmlElement) -> str:
    return " ".join(element.text_content().split())


def _panel(document: lxml.html.HtmlElement, region_id: str) -> lxml.html.HtmlElement:
    (region,) = document.cssselect(f"#{region_id}")
    return region


def _table_rows(region: lxml.html.HtmlElement) -> list[list[str]]:
    return [
        [_text(cell) for cell in row.cssselect("td")]
        for row in region.cssselect("table tbody tr")
    ]


def test_the_heading_is_the_course_and_the_subtitle_names_the_learner_and_registration(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    header = _text(_header_of(document))
    assert _text(document.cssselect("#instance-title")[0]) == "Aviation basics"
    assert "Ada Lovelace · Individual registration" in header


def test_a_cohort_registration_names_the_cohort_in_the_subtitle(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    learner = _learner(organisation)
    cohort = CohortFactory(organisation=organisation, name="Group A")
    CohortMembershipFactory(cohort=cohort, learner=learner)
    registration = CohortCourseRegistrationFactory(cohort=cohort)
    record = cast(
        CourseProgress,
        CourseProgressFactory(
            learner=learner,
            course=registration.course,
            cohort_registration=registration,
            learner_registration=None,
        ),
    )

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert "Ada Lovelace · via Group A" in _text(_header_of(document))


def test_the_back_link_returns_to_the_learners_courses_tab(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    learner = _learner(organisation)
    record = _record(learner)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    (link,) = document.cssselect("#breadcrumbs a")
    assert _text(link) == "Back to Ada Lovelace"
    assert link.get("href") == _interface_url(
        organisation.slug, f"learners/{learner.pk}/__tabs/courses"
    )


def test_the_figures_panel_shows_the_badges_and_the_four_figures(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    topic = TopicFactory(title="Lift")
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=topic, order=0
    )
    quiz = _quiz_in(record.course, "Safety quiz")
    topic_progress(record, topic, complete_time=timezone.now())
    _sit(record, quiz, 0)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    text = _text(document)
    assert "Failed most recent quiz" in text
    (figures,) = document.cssselect("section[data-panel='figures']")
    assert [_text(term) for term in figures.cssselect("dl dt")] == [
        "Progress",
        "Items completed",
        "Quizzes passed",
        "Last completed",
    ]
    assert "1 of 2" in text
    assert "0 of 1" in text


def test_a_quiz_row_shows_attempts_best_latest_pass_mark_and_result(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    quiz = _quiz_in(record.course, "Safety quiz", 60)
    _sit(record, quiz, 3, days_ago=2)
    _sit(record, quiz, 2, days_ago=1)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    quiz_row = _table_rows(_panel(document, "learner_course_quizzes-table"))[0]
    assert quiz_row[-7] == "Safety quiz"
    assert quiz_row[-6:-4] == ["2", "75%"]
    assert quiz_row[-4].startswith("50% · ")
    assert quiz_row[-3:-1] == ["60%", "Failed"]


def _capped_quiz_with_two_failed_sittings(
    organisation: Organisation, max_attempts: int | None
) -> CourseProgress:
    record = _record(_learner(organisation))
    quiz = _quiz_in(record.course, "Safety quiz", 60)
    if max_attempts is not None:
        Form.objects.filter(pk=quiz.pk).update(max_attempts=max_attempts)
    _sit(record, quiz, 0, days_ago=2)
    _sit(record, quiz, 0, days_ago=1)
    return record


def _record_with_a_spent_and_a_waiting_quiz(
    organisation: Organisation,
) -> CourseProgress:
    record = _record(_learner(organisation))
    spent = _quiz_in(record.course, "Spent quiz", 60)
    Form.objects.filter(pk=spent.pk).update(max_attempts=3)
    for days_ago in (3, 2, 1):
        _sit(record, spent, 0, days_ago=days_ago)
    waiting = _quiz_in(record.course, "Waiting quiz", 60)
    Form.objects.filter(pk=waiting.pk).update(
        max_attempts=3, retry_wait_minutes=[WAIT_MINUTES]
    )
    form_progress(
        record,
        waiting,
        completed_time=NOW - timedelta(minutes=10),
        scores={"score": 0, "max_score": 4},
    )
    return record


def _quiz_row_cell(region: lxml.html.HtmlElement, title: str) -> lxml.html.HtmlElement:
    (row,) = [
        row
        for row in region.cssselect("table tbody tr")
        if _text(row.cssselect("td")[-7]) == title
    ]
    return row.cssselect("td")[-6]


def _card_attempt_values(region: lxml.html.HtmlElement) -> list[str]:
    return [
        _text(term.getnext())
        for term in region.cssselect("dl dt")
        if _text(term) == "Attempts"
    ]


@time_machine.travel(NOW, tick=False)
def test_the_attempts_cell_of_a_spent_quiz_shows_the_badge_and_no_left_line(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record_with_a_spent_and_a_waiting_quiz(organisation)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    cell = _quiz_row_cell(
        _panel(document, "learner_course_quizzes-table"), "Spent quiz"
    )
    assert _text(cell) == "3 of 3 used No attempts left"


@time_machine.travel(NOW, tick=False)
def test_the_attempts_cell_of_a_waiting_quiz_shows_left_and_when_the_next_attempt_opens(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record_with_a_spent_and_a_waiting_quiz(organisation)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    cell = _quiz_row_cell(
        _panel(document, "learner_course_quizzes-table"), "Waiting quiz"
    )
    (opens,) = cell.cssselect("time")
    assert _text(cell).startswith("1 of 3 used 2 left Next attempt opens ")
    assert (
        opens.get("datetime")
        == (NOW + timedelta(minutes=WAIT_MINUTES - 10)).isoformat()
    )


@time_machine.travel(NOW, tick=False)
def test_the_quiz_cards_show_the_spent_badge_and_the_waiting_line(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record_with_a_spent_and_a_waiting_quiz(organisation)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, "learner_course_quizzes-table")
    values = _card_attempt_values(region)
    assert [value for value in values if value.startswith("3 of 3 used")] == [
        "3 of 3 used No attempts left"
    ]
    (waiting,) = [value for value in values if value.startswith("1 of 3 used")]
    assert waiting.startswith("1 of 3 used 2 left Next attempt opens ")


@time_machine.travel(NOW, tick=False)
def test_the_attempts_values_are_never_joined_with_a_dash(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record_with_a_spent_and_a_waiting_quiz(organisation)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, "learner_course_quizzes-table")
    for title in ("Spent quiz", "Waiting quiz"):
        text = _text(_quiz_row_cell(region, title))
        assert " - " not in text
        assert "\u2014" not in text


def _quiz_result(attempt_status: AttemptDecision | None) -> QuizResult:
    return QuizResult(
        form_id=uuid4(),
        title="Safety quiz",
        latest_score=0,
        latest_max_score=4,
        latest_percentage=0,
        passed=False,
        attempt_count=2,
        completed_at=None,
        pass_percentage=60,
        attempts=[],
        attempt_status=attempt_status,
    )


def test_a_capped_quiz_row_reads_used_of_the_cap_and_how_many_are_left() -> None:
    row = _quiz_row(_quiz_result(AttemptDecision(used=2, max_attempts=3, left=1)), {})

    assert row.attempt_status_lines is not None
    assert (
        row.attempt_status_lines.first_line,
        row.attempt_status_lines.left_text,
    ) == (
        "2 of 3 used",
        "1 left",
    )


def test_a_quiz_that_is_not_attempt_limited_row_reads_the_plain_count() -> None:
    row = _quiz_row(_quiz_result(None), {})

    assert row.attempt_status_lines is not None
    assert (
        row.attempt_status_lines.first_line,
        row.attempt_status_lines.left_text,
    ) == (
        "2",
        None,
    )


def test_the_attempts_cell_of_a_capped_quiz_shows_used_and_left(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 3)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    quiz_row = _table_rows(_panel(document, "learner_course_quizzes-table"))[0]
    assert quiz_row[-6] == "2 of 3 used 1 left"


def test_the_attempts_cell_reads_the_raised_count_after_an_extra_attempt(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    ExtraAttemptEntryFactory(
        course_progress=record,
        collection_item=collection_item_for(
            record.course, Form.objects.get(title="Safety quiz")
        ),
        count=1,
    )

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    quiz_row = _table_rows(_panel(document, "learner_course_quizzes-table"))[0]
    assert quiz_row[-6] == "2 of 3 used 1 left"


def test_the_attempts_cell_of_a_quiz_with_no_cap_shows_the_plain_count(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, None)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    quiz_row = _table_rows(_panel(document, "learner_course_quizzes-table"))[0]
    assert quiz_row[-6] == "2"


def test_the_quiz_card_labels_the_attempts_with_used_of_the_cap(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 3)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, "learner_course_quizzes-table")
    (term,) = [dt for dt in region.cssselect("dl dt") if _text(dt) == "Attempts"]
    assert "2 of 3 used" in _text(term.getnext())


def test_an_attempt_rows_attempts_cell_is_empty(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 3)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    attempt_row = _table_rows(_panel(document, "learner_course_quizzes-table"))[1]
    assert attempt_row[-6] == ""


def test_a_quizs_attempts_are_child_rows_oldest_first_with_their_marks(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    quiz = _quiz_in(record.course, "Safety quiz", 60)
    _sit(record, quiz, 3, days_ago=2)
    _sit(record, quiz, 2, days_ago=1)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    rows = _table_rows(_panel(document, "learner_course_quizzes-table"))[1:]
    assert [(row[-7], row[-4].split(" · ")[0], row[-2]) for row in rows] == [
        ("Attempt 1", "75% (3/4)", "Passed"),
        ("Attempt 2", "50% (2/4)", "Failed"),
    ]


def test_the_quiz_table_starts_with_every_quiz_collapsed(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _sit(record, _quiz_in(record.course, "Safety quiz"), 4)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, "learner_course_quizzes-table")
    (toggle,) = region.cssselect("table button[aria-controls]")
    assert toggle.get("aria-label") == "Safety quiz"
    assert region.cssselect("[data-child-rows-collapsed] table")


def test_an_attempt_row_opens_the_attempt_in_the_quick_view(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    sitting = _sit(record, _quiz_in(record.course, "Safety quiz"), 4)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    attempt_url = _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}")
    (trigger,) = document.cssselect("table a[aria-label='Attempt 1 of Safety quiz']")
    assert (trigger.get("href"), trigger_url(trigger)) == (
        attempt_url,
        f"{attempt_url}/__quick-view",
    )


def test_a_quiz_whose_latest_attempt_failed_is_listed_first(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _sit(record, _quiz_in(record.course, "Passed quiz"), 4)
    _sit(record, _quiz_in(record.course, "Failed quiz"), 0)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, "learner_course_quizzes-table")
    assert [
        toggle.get("aria-label")
        for toggle in region.cssselect("table button[aria-controls]")
    ] == ["Failed quiz", "Passed quiz"]


def test_a_quiz_without_a_pass_mark_reads_a_dash_and_shows_no_result(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _sit(record, _quiz_in(record.course, "Practice quiz", None), 2)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    quiz_row = _table_rows(_panel(document, "learner_course_quizzes-table"))[0]
    assert quiz_row[-3:-1] == ["—", ""]
    assert "None" not in quiz_row


def test_the_quiz_table_footer_counts_quizzes_not_attempts(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    quiz = _quiz_in(record.course, "Safety quiz")
    _sit(record, quiz, 1, days_ago=1)
    _sit(record, quiz, 4)
    _sit(record, _quiz_in(record.course, "Second quiz"), 4)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert "2 quizzes" in _text(_panel(document, "learner_course_quizzes-table"))


def test_a_course_with_no_attempts_says_so_in_the_quiz_table(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert "No quiz attempts yet." in _text(
        _panel(document, "learner_course_quizzes-table")
    )


def test_completed_items_are_listed_newest_first(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    older, newer = TopicFactory(title="Lift"), TopicFactory(title="Drag")
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=older, order=0
    )
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=newer, order=1
    )
    topic_progress(record, older, complete_time=timezone.now() - timedelta(days=3))
    topic_progress(record, newer, complete_time=timezone.now())

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, "learner_course_completed-table")
    assert [row[0] for row in _table_rows(region)] == ["Drag", "Lift"]
    assert "2 completed items" in _text(region)


def test_the_quick_view_shows_the_course_the_learner_and_no_link_in_its_body(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _sit(record, _quiz_in(record.course, "Safety quiz"), 4)

    response = _get_quick_view(
        _admin_client(organisation, logged_in_client),
        organisation,
        f"learner-courses/{record.pk}",
    )

    assert response.status_code == 200
    body = lxml.html.fromstring(response.content.decode())
    (frame,) = body.cssselect("[data-quick-view-title]")
    assert frame.get("data-quick-view-title") == "Aviation basics"
    assert frame.get("data-quick-view-subtitle") == (
        "Ada Lovelace · Individual registration"
    )
    assert [
        _text(row) for row in body.cssselect("[data-testid='quick-view-quiz']")
    ] == ["Safety quiz Latest 100% Passed"]
    # The action triggers are the body's only anchors: none opens the page.
    assert body.cssselect("a:not([aria-haspopup='dialog'])") == []


def test_a_record_of_a_learner_in_another_organisation_is_a_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(OrganisationFactory()))

    response = _admin_client(organisation, logged_in_client).get(
        _url(organisation, record)
    )

    assert response.status_code == 404


def test_a_record_made_through_a_cohort_the_educator_cannot_see_is_a_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    learner = _learner(organisation)
    seen, hidden = (
        CohortFactory(organisation=organisation),
        CohortFactory(organisation=organisation),
    )
    CohortMembershipFactory(cohort=seen, learner=learner)
    CohortMembershipFactory(cohort=hidden, learner=learner)
    registration = CohortCourseRegistrationFactory(cohort=hidden)
    record = CourseProgressFactory(
        learner=learner,
        course=registration.course,
        cohort_registration=registration,
        learner_registration=None,
    )
    viewer = cast(User, UserFactory(staff=True))
    assign_object_role(viewer, seen, "cohort_viewer")

    response = logged_in_client(viewer).get(_url(organisation, record))

    assert response.status_code == 404


def test_the_bare_section_path_is_a_404(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()

    response = _admin_client(organisation, logged_in_client).get(
        _interface_url(organisation.slug, "learner-courses")
    )

    assert response.status_code == 404


def test_the_page_costs_no_more_queries_for_twenty_attempts_than_for_two(
    logged_in_client: Callable[[User], Client],
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    quiz = _quiz_in(record.course, "Safety quiz")
    client = _admin_client(organisation, logged_in_client)
    _sit(record, quiz, 1, days_ago=30)
    _sit(record, quiz, 2, days_ago=29)
    _warm_process_caches(client, _url(organisation, record))
    with django_assert_max_num_queries(PAGE_QUERY_BOUND):
        client.get(_url(organisation, record))
    for day in range(18):
        _sit(record, quiz, 3, days_ago=day)

    with django_assert_max_num_queries(PAGE_QUERY_BOUND):
        response = client.get(_url(organisation, record))

    assert response.status_code == 200


@pytest.mark.parametrize("cohort", [False, True])
def test_an_earlier_runs_page_shows_that_runs_attempt_and_opens_it(
    logged_in_client: Callable[[User], Client], cohort: bool
) -> None:
    course = CourseFactory(title="Algebra")
    quiz = _quiz_in(course, "Unit quiz")
    earlier = earlier_run_record(cohort=cohort, course=course)
    organisation = earlier.learner.organisation
    sitting = _sit(earlier, quiz, 1)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, earlier
    )

    attempt_url = _interface_url(organisation.slug, f"quiz-attempts/{sitting.pk}")
    (trigger,) = document.cssselect("table a[aria-label='Attempt 1 of Unit quiz']")
    assert trigger.get("href") == attempt_url


def test_the_current_runs_page_after_a_restart_leaves_out_the_earlier_runs_attempts(
    logged_in_client: Callable[[User], Client],
) -> None:
    course = CourseFactory(title="Algebra")
    quiz = _quiz_in(course, "Unit quiz")
    earlier = earlier_run_record(cohort=False, course=course)
    organisation = earlier.learner.organisation
    _sit(earlier, quiz, 1)
    current = CourseProgress.objects.exclude(pk=earlier.pk).get(
        learner=earlier.learner, course=course
    )

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, current
    )

    assert not document.cssselect("table a[aria-label='Attempt 1 of Unit quiz']")


def test_an_earlier_runs_page_names_its_run_and_carries_the_earlier_run_badge(
    logged_in_client: Callable[[User], Client],
) -> None:
    """An earlier run's page used to look the same as the current run's."""
    course = CourseFactory(title="Algebra")
    earlier = earlier_run_record(cohort=False, course=course)
    organisation = earlier.learner.organisation

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, earlier
    )

    figures = _text(document.cssselect("main")[0])
    assert "Earlier run" in figures
    assert "Run 1" in figures


def test_the_current_run_after_a_restart_names_its_run_without_the_earlier_run_badge(
    logged_in_client: Callable[[User], Client],
) -> None:
    course = CourseFactory(title="Algebra")
    earlier = earlier_run_record(cohort=False, course=course)
    organisation = earlier.learner.organisation
    current = CourseProgress.objects.exclude(pk=earlier.pk).get(
        learner=earlier.learner, course=course
    )

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, current
    )

    figures = _text(document.cssselect("main")[0])
    assert "Run 2" in figures
    assert "Earlier run" not in figures


def test_a_single_run_page_shows_no_run_text_and_no_earlier_run_badge(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    figures = _text(document.cssselect("main")[0])
    assert "Run 1" not in figures
    assert "Earlier run" not in figures


LEARNING_TIME_NOTE = (
    "Learning time counts active time on topics only. Idle time, paused time "
    "and time on quizzes are not counted."
)


def _recording_record(learner: Learner) -> tuple[CourseProgress, Form]:
    """A course whose first topic sets a 10 minute minimum, a second topic
    with none, then a quiz that needs 30 minutes across the course."""
    record = _record(learner)
    timed = TopicFactory(title="Lift", minimum_learning_minutes=10)
    plain = TopicFactory(title="Drag")
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=timed, order=0
    )
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=plain, order=1
    )
    quiz = _quiz_in(record.course, "Safety quiz")
    quiz.minimum_course_learning_minutes = 30
    quiz.save()
    topic_progress(record, plain, learning_seconds=None)
    topic_progress(record, timed, learning_seconds=300, complete_time=None)
    return record, quiz


def test_the_learning_time_panel_lists_each_topic_in_course_order(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record, _quiz = _recording_record(_learner(organisation))

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, "learner_course_learning_time-table")
    assert _table_rows(region) == [
        ["Lift", "5 minutes", "10 minutes"],
        ["Drag", "Not recorded", "None"],
    ]
    assert "2 items" in _text(region)
    (section,) = document.cssselect("section[data-panel='learning_time']")
    assert LEARNING_TIME_NOTE in _text(section)


def test_a_part_with_a_minimum_shows_its_row_before_its_topics_marked_as_a_part(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    part = CoursePartFactory(title="Part with a total", minimum_learning_minutes=2)
    before = TopicFactory(title="Before the part")
    first = TopicFactory(title="Part first")
    second = TopicFactory(title="Part second")
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=before, order=0
    )
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=part, order=1
    )
    ContentCollectionItemFactory(collection_object=part, child_object=first, order=0)
    ContentCollectionItemFactory(collection_object=part, child_object=second, order=1)
    topic_progress(record, before, learning_seconds=10)
    topic_progress(record, first, learning_seconds=45)
    topic_progress(record, second, learning_seconds=30)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, "learner_course_learning_time-table")
    assert _table_rows(region) == [
        ["Before the part", "10 seconds", "None"],
        ["Part with a total Part", "1 minute 15 seconds", "2 minutes"],
        ["Part first", "45 seconds", "None"],
        ["Part second", "30 seconds", "None"],
    ]
    assert len(region.cssselect("tbody tr:nth-child(2) .chip")) == 1
    assert len(region.cssselect("tbody .chip")) == 1


def test_a_part_with_no_recorded_topic_time_keeps_its_place_in_course_order(
    logged_in_client: Callable[[User], Client],
) -> None:
    """A part none of whose topics had time recorded used to be listed after
    every topic row instead of where it sits in the course."""
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    loose = TopicFactory(title="Loose topic")
    part = CoursePartFactory(title="Empty part", minimum_learning_minutes=2)
    unvisited = TopicFactory(title="Unvisited")
    last = TopicFactory(title="Last topic")
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=loose, order=0
    )
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=part, order=1
    )
    ContentCollectionItemFactory(
        collection_object=part, child_object=unvisited, order=0
    )
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=last, order=2
    )
    topic_progress(record, loose, learning_seconds=10)
    topic_progress(record, last, learning_seconds=20)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, "learner_course_learning_time-table")
    assert _table_rows(region) == [
        ["Loose topic", "10 seconds", "None"],
        ["Empty part Part", "0 seconds", "2 minutes"],
        ["Last topic", "20 seconds", "None"],
    ]


def test_a_course_without_part_minimums_shows_topic_rows_only(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record, _quiz = _recording_record(_learner(organisation))

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, "learner_course_learning_time-table")
    assert region.cssselect("tbody .chip") == []


def test_the_learning_time_panel_sits_between_progress_and_quiz_results(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record, _quiz = _recording_record(_learner(organisation))

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert [
        section.get("data-panel")
        for section in document.cssselect("main section[data-panel]")
    ][:7] == [
        "figures",
        "registration",
        "pause",
        "deadlines",
        "extensions",
        "learning_time",
        "quizzes",
    ]


def test_the_figures_show_learning_time_with_the_quiz_minimum_under_it(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record, _quiz = _recording_record(_learner(organisation))

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    (figures,) = document.cssselect("section[data-panel='figures']")
    assert "Learning time 5 minutes Quiz minimum 30 minutes" in _text(figures)


def test_the_figures_are_an_inline_definition_list_in_body_text_size(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record, _quiz = _recording_record(_learner(organisation))
    topic = TopicFactory(title="Weights")
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=topic, order=0
    )
    topic_progress(record, topic, complete_time=timezone.now())

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    (figures,) = document.cssselect("section[data-panel='figures']")
    assert not figures.cssselect(".panel-stat-tile, [class*='panel-stat']")
    assert [_text(term) for term in figures.cssselect("dl dt")] == [
        "Progress",
        "Items completed",
        "Quizzes passed",
        "Learning time",
        "Last completed",
    ]
    last_completed = figures.cssselect("dl dd")[-1]
    assert "Weights" in _text(last_completed)
    (definition_list,) = figures.cssselect("dl")
    markup = lxml.html.tostring(definition_list, encoding="unicode")
    for size in ("text-2xl", "text-xl", "text-lg"):
        assert size not in markup


def test_the_quick_view_shows_learning_time_against_the_quiz_minimum(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record, _quiz = _recording_record(_learner(organisation))

    response = _get_quick_view(
        _admin_client(organisation, logged_in_client),
        organisation,
        f"learner-courses/{record.pk}",
    )

    body = lxml.html.fromstring(response.content.decode())
    assert "Learning time 5 minutes of 30 minutes" in _text(body)


def test_a_course_that_records_no_learning_time_shows_none_of_it(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _sit(record, _quiz_in(record.course, "Safety quiz"), 4)
    client = _admin_client(organisation, logged_in_client)

    document = _page(client, organisation, record)
    quick_view = _get_quick_view(
        client, organisation, f"learner-courses/{record.pk}"
    ).content.decode()

    assert document.cssselect("section[data-panel='learning_time']") == []
    assert "Learning time" not in _text(document)
    assert "Learning time" not in quick_view


def _moderated_sitting(record: CourseProgress, quiz: Form) -> FormProgress:
    """A sitting the system scored 0 of 1, then a moderator awarded the one
    question, so the effective mark is 1 of 1 and the quiz passes."""
    page = FormPageFactory(form=quiz, order=1)
    question = cast(
        FormQuestion,
        FormQuestionFactory(
            form_page=page, question="Q", order=1, type="multiple_choice"
        ),
    )
    QuestionOptionFactory(question=question, text="Right", correct=True, order=0)
    wrong = QuestionOptionFactory(
        question=question, text="Wrong", correct=False, order=1
    )
    sitting = cast(
        FormProgress,
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 1},
        ),
    )
    QuestionAnswerFactory(
        form_progress=sitting, question=question
    ).selected_options.add(wrong)
    moderate_mark(
        sitting=sitting,
        question=question,
        awarded=True,
        moderator=cast(User, UserFactory()),
        reason="The marker overlooked it.",
        expected_current_id=None,
    )
    return sitting


def _attempt_quick_view_text(
    client: Client, organisation: Organisation, sitting: FormProgress
) -> str:
    response = _get_quick_view(client, organisation, f"quiz-attempts/{sitting.pk}")
    return _text(lxml.html.fromstring(response.content.decode()))


def test_a_moderated_quiz_and_attempt_show_the_effective_result_and_a_moderated_badge(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _moderated_sitting(record, _quiz_in(record.course, "Safety quiz", 60))

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    quiz_row, attempt_row = _table_rows(
        _panel(document, "learner_course_quizzes-table")
    )
    assert quiz_row[-2] == "Passed"
    assert attempt_row[-2] == "Passed"
    assert "100% (1/1)" in attempt_row[-4]
    assert "Moderated" in attempt_row[-4]
    assert "system 0/1" in attempt_row[-4]
    assert "Moderated" in quiz_row[-4]
    assert "system 0%" in quiz_row[-4]


def test_an_unmoderated_quiz_and_attempt_show_no_moderated_badge(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _sit(record, _quiz_in(record.course, "Safety quiz"), 4)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, "learner_course_quizzes-table")
    assert "Moderated" not in _text(region)
    assert "system" not in _text(region)


def test_the_attempt_quick_view_shows_the_effective_result_and_a_moderated_badge(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    sitting = _moderated_sitting(record, _quiz_in(record.course, "Safety quiz", 60))

    text = _attempt_quick_view_text(
        _admin_client(organisation, logged_in_client), organisation, sitting
    )

    assert "Passed" in text
    assert "1/1" in text
    assert "Moderated" in text
    assert "System score 0/1" in text


def test_the_attempt_quick_view_of_an_unmoderated_sitting_shows_no_moderated_badge(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    sitting = _sit(record, _quiz_in(record.course, "Safety quiz"), 4)

    text = _attempt_quick_view_text(
        _admin_client(organisation, logged_in_client), organisation, sitting
    )

    assert "Moderated" not in text
    assert "System score" not in text


GIVE_BUTTON = "a[aria-haspopup='dialog'][hx-get*='__actions/give_extra_attempts']"


def _give_buttons(document: lxml.html.HtmlElement) -> list[lxml.html.HtmlElement]:
    """The table's Give extra attempts buttons."""
    return cast(
        list[lxml.html.HtmlElement],
        document.cssselect(f"#learner_course_quizzes-table table {GIVE_BUTTON}"),
    )


def _card_give_buttons(document: lxml.html.HtmlElement) -> list[lxml.html.HtmlElement]:
    return cast(
        list[lxml.html.HtmlElement],
        document.cssselect(
            f"#learner_course_quizzes-table [data-item-footer] {GIVE_BUTTON}"
        ),
    )


def test_a_failed_capped_quiz_row_offers_extra_attempts_named_for_the_quiz(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    placement = collection_item_for(
        record.course, Form.objects.get(title="Safety quiz")
    )

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    (button,) = _give_buttons(document)
    assert button.get("aria-label") == "Give extra attempts at Safety quiz"
    assert (trigger_url(button)).endswith(f"?placement={placement.pk}")
    assert [card.get("aria-label") for card in _card_give_buttons(document)] == [
        "Give extra attempts at Safety quiz"
    ]


def test_an_attempt_row_offers_no_extra_attempts() -> None:
    row = _quiz_row(_quiz_result(None), {})

    assert [child.give_placement_id for child in row.children] == []
    assert row.give_placement_id is None


def test_a_quiz_that_does_not_limit_attempts_offers_no_extra_attempts(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, None)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert _give_buttons(document) == []


def test_a_passed_quiz_offers_no_extra_attempts(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    quiz = _quiz_in(record.course, "Safety quiz", 60)
    Form.objects.filter(pk=quiz.pk).update(max_attempts=2)
    _sit(record, quiz, 4)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert _give_buttons(document) == []


def test_an_earlier_run_offers_no_extra_attempts(
    logged_in_client: Callable[[User], Client],
) -> None:
    course = CourseFactory(title="Algebra")
    quiz = _quiz_in(course, "Unit quiz")
    Form.objects.filter(pk=quiz.pk).update(max_attempts=2)
    earlier = earlier_run_record(cohort=False, course=course)
    _sit(earlier, quiz, 0)
    _sit(earlier, quiz, 0)
    organisation = earlier.learner.organisation

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, earlier
    )

    assert _table_rows(_panel(document, "learner_course_quizzes-table")) != []
    assert _give_buttons(document) == []


def test_the_learners_own_run_offers_no_extra_attempts(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    viewer = organisation_admin_viewer(organisation)
    record = _record(
        cast(Learner, LearnerFactory(organisation=organisation, user=viewer))
    )
    quiz = _quiz_in(record.course, "Safety quiz", 60)
    Form.objects.filter(pk=quiz.pk).update(max_attempts=2)
    _sit(record, quiz, 0)
    _sit(record, quiz, 0)

    document = _page(logged_in_client(viewer), organisation, record)

    assert _give_buttons(document) == []


def test_a_viewer_without_the_capability_sees_no_extra_attempts_button(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    viewer = cast(User, UserFactory(staff=True))
    assign_object_role(viewer, organisation, "mark_moderator")

    document = _page(logged_in_client(viewer), organisation, record)

    assert _give_buttons(document) == []


def test_a_give_from_a_row_reloads_the_page_with_the_raised_count(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    placement = collection_item_for(
        record.course, Form.objects.get(title="Safety quiz")
    )
    client = _admin_client(organisation, logged_in_client)

    response = client.post(
        _url(organisation, record, "/__panels/quizzes/__actions/give_extra_attempts"),
        {
            "placement": str(placement.pk),
            "course_progress": str(record.pk),
            "count": "1",
            "reason": "Power cut",
        },
        HTTP_HX_REQUEST="true",
    )

    document = _page(client, organisation, record)
    quiz_row = _table_rows(_panel(document, "learner_course_quizzes-table"))[0]
    assert response.status_code == 204
    assert quiz_row[-6] == "2 of 3 used 1 left"


def _quiz_page_with_failed_quizzes(
    organisation: Organisation, quiz_count: int
) -> CourseProgress:
    record = _record(_learner(organisation))
    for number in range(quiz_count):
        quiz = _quiz_in(record.course, f"Quiz {number}", 60)
        Form.objects.filter(pk=quiz.pk).update(max_attempts=2)
        _sit(record, quiz, 0, days_ago=2)
        _sit(record, quiz, 0, days_ago=1)
    return record


@pytest.mark.parametrize("quiz_count", [2, 10])
def test_the_page_with_extra_attempts_buttons_holds_one_query_bound_for_any_quiz_count(
    logged_in_client: Callable[[User], Client],
    django_assert_max_num_queries: DjangoAssertNumQueries,
    quiz_count: int,
) -> None:
    organisation = OrganisationFactory()
    record = _quiz_page_with_failed_quizzes(organisation, quiz_count)
    client = _admin_client(organisation, logged_in_client)
    _warm_process_caches(client, _url(organisation, record))

    with django_assert_max_num_queries(PAGE_QUERY_BOUND):
        response = client.get(_url(organisation, record))

    assert response.status_code == 200
    assert len(_give_buttons(lxml.html.fromstring(response.content))) == quiz_count


EXTRA_ATTEMPTS_TABLE = "learner_course_extra_attempts-table"
EXTRA_ATTEMPTS_QUERY_BOUND = PAGE_QUERY_BOUND + 1


def _give(
    record: CourseProgress,
    quiz_title: str,
    *,
    count: int = 1,
    kind: str = ExtraAttemptEntry.Kind.GIVEN,
    reason: str = "Power cut",
    waives_wait_after: int | None = None,
    minutes_ago: int = 0,
) -> ExtraAttemptEntry:
    entry = cast(
        ExtraAttemptEntry,
        ExtraAttemptEntryFactory(
            course_progress=record,
            collection_item=collection_item_for(
                record.course, Form.objects.get(title=quiz_title)
            ),
            count=count,
            kind=kind,
            reason=reason,
            waives_wait_after=waives_wait_after,
            actor_label="Grace Hopper",
        ),
    )
    # The plain base manager: the model's own manager refuses updates, and
    # only this setup backdates a row.
    ExtraAttemptEntry._base_manager.filter(pk=entry.pk).update(
        created_at=timezone.now() - timedelta(minutes=minutes_ago)
    )
    return entry


def test_the_extra_attempts_panel_is_hidden_with_no_entries_and_shown_with_one(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    client = _admin_client(organisation, logged_in_client)

    before = _page(client, organisation, record)
    _give(record, "Safety quiz")
    after = _page(client, organisation, record)

    assert before.cssselect("section[data-panel='extra_attempts']") == []
    assert len(after.cssselect("section[data-panel='extra_attempts']")) == 1


def test_the_extra_attempts_table_switches_to_cards_on_the_same_width_as_quiz_results(
    logged_in_client: Callable[[User], Client],
) -> None:
    """The extra attempts table used to stay a cramped table at tablet width
    while the quiz results table above it had already become cards."""
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    _give(record, "Safety quiz")

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    for table in ("learner_course_quizzes-table", EXTRA_ATTEMPTS_TABLE):
        region = _panel(document, table)
        assert region.cssselect("[data-table-layout].\\@container"), table


def test_the_extra_attempts_panel_sits_straight_after_quiz_results(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    _give(record, "Safety quiz")

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert [
        section.get("data-panel")
        for section in document.cssselect("main section[data-panel]")
    ][-3:] == ["quizzes", "extra_attempts", "completed"]


def test_the_extra_attempts_panel_has_one_row_per_placement_with_its_entries_newest_first(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    _give(record, "Safety quiz", count=2, reason="Older give", minutes_ago=30)
    _give(
        record,
        "Safety quiz",
        kind=ExtraAttemptEntry.Kind.REVOKED,
        reason="Newer revoke",
        minutes_ago=10,
    )

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, EXTRA_ATTEMPTS_TABLE)
    rows = _table_rows(region)
    assert [row[0] for row in rows] == ["Safety quiz", "Revoked", "Given"]
    assert rows[0][1] == "1"
    assert "1 by Grace Hopper" in rows[1][-2]
    assert "Newer revoke" in rows[1][-2]
    assert "2 by Grace Hopper" in rows[2][-2]
    assert "Older give" in rows[2][-2]
    assert len(region.cssselect("table time")) == 2


def test_a_give_that_let_them_start_now_says_so_and_one_that_did_not_does_not(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    _give(record, "Safety quiz", reason="Ended wait", waives_wait_after=2)
    _give(record, "Safety quiz", reason="Kept wait", minutes_ago=5)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    _quiz, ended, kept = _table_rows(_panel(document, EXTRA_ATTEMPTS_TABLE))
    assert "Ended wait" in ended[-2]
    assert "Let them start now" in ended[-2]
    assert "Kept wait" in kept[-2]
    assert "Let them start now" not in kept[-2]


def test_an_earlier_runs_extra_attempts_panel_lists_its_entries(
    logged_in_client: Callable[[User], Client],
) -> None:
    course = CourseFactory(title="Algebra")
    quiz = _quiz_in(course, "Unit quiz")
    Form.objects.filter(pk=quiz.pk).update(max_attempts=2)
    earlier = earlier_run_record(cohort=False, course=course)
    _sit(earlier, quiz, 0)
    _give(earlier, "Unit quiz", reason="Before the restart")
    organisation = earlier.learner.organisation

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, earlier
    )

    rows = _table_rows(_panel(document, EXTRA_ATTEMPTS_TABLE))
    assert [row[0] for row in rows] == ["Unit quiz", "Given"]
    assert "Before the restart" in rows[1][-2]


@pytest.mark.parametrize("quiz_count", [2, 10])
def test_the_page_with_extra_attempts_keeps_the_quiz_page_bound_plus_one(
    logged_in_client: Callable[[User], Client],
    django_assert_max_num_queries: DjangoAssertNumQueries,
    quiz_count: int,
) -> None:
    organisation = OrganisationFactory()
    record = _quiz_page_with_failed_quizzes(organisation, quiz_count)
    for number in range(quiz_count):
        _give(record, f"Quiz {number}")
    client = _admin_client(organisation, logged_in_client)
    _warm_process_caches(client, _url(organisation, record))

    with django_assert_max_num_queries(EXTRA_ATTEMPTS_QUERY_BOUND):
        response = client.get(_url(organisation, record))

    document = lxml.html.fromstring(response.content)
    assert response.status_code == 200
    assert len(_table_rows(_panel(document, EXTRA_ATTEMPTS_TABLE))) == 2 * quiz_count


REVOKE_BUTTON = f"#{EXTRA_ATTEMPTS_TABLE} table a[aria-haspopup='dialog'][hx-get*='__actions/revoke_extra_attempts']"


def _revoke_buttons(document: lxml.html.HtmlElement) -> list[lxml.html.HtmlElement]:
    return cast(list[lxml.html.HtmlElement], document.cssselect(REVOKE_BUTTON))


def test_the_unused_column_follows_the_unused_rule_and_the_revoke_button_names_the_quiz(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    placement = collection_item_for(
        record.course, Form.objects.get(title="Safety quiz")
    )
    _give(record, "Safety quiz", count=3)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, EXTRA_ATTEMPTS_TABLE)
    quiz_row = _table_rows(region)[0]
    (button,) = _revoke_buttons(document)
    assert region.cssselect("thead th")[2].text_content().strip() == "Unused"
    assert quiz_row[:3] == ["Safety quiz", "3", "3"]
    assert button.get("aria-label") == "Revoke extra attempts at Safety quiz"
    assert (trigger_url(button)).endswith(f"?placement={placement.pk}")


def test_the_extra_attempts_cards_leave_out_empty_rows_and_hold_revoke_in_the_footer(
    logged_in_client: Callable[[User], Client],
) -> None:
    """On a phone the quiz card showed an empty Details row and a labelled
    Actions row holding Revoke, and each entry card showed "-" for Extra
    attempts and Unused plus an empty Actions row."""
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    _give(record, "Safety quiz", reason="Power cut")

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    region = _panel(document, EXTRA_ATTEMPTS_TABLE)
    quiz_card, entry_card = region.cssselect("li.panel-data-table-card")
    assert [_text(term) for term in quiz_card.cssselect("dt")] == [
        "Extra attempts",
        "Unused",
    ]
    assert entry_card.cssselect("dt") == []
    (button,) = quiz_card.cssselect("[data-item-footer] a[aria-haspopup='dialog']")
    assert button.get("aria-label") == "Revoke extra attempts at Safety quiz"
    assert "1 by Grace Hopper" in _text(entry_card)
    assert "Power cut" in _text(entry_card)


def test_the_unused_column_leaves_out_extra_attempts_the_learner_used(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    _give(record, "Safety quiz", count=3)
    _sit(record, Form.objects.get(title="Safety quiz"), 0)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert _table_rows(_panel(document, EXTRA_ATTEMPTS_TABLE))[0][:3] == [
        "Safety quiz",
        "3",
        "2",
    ]


def test_no_revoke_button_shows_when_every_extra_attempt_is_used(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _capped_quiz_with_two_failed_sittings(organisation, 2)
    _give(record, "Safety quiz")
    _sit(record, Form.objects.get(title="Safety quiz"), 0)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert _table_rows(_panel(document, EXTRA_ATTEMPTS_TABLE))[0][2] == "0"
    assert _revoke_buttons(document) == []


def test_an_earlier_run_offers_no_revoke_button(
    logged_in_client: Callable[[User], Client],
) -> None:
    course = CourseFactory(title="Algebra")
    quiz = _quiz_in(course, "Unit quiz")
    Form.objects.filter(pk=quiz.pk).update(max_attempts=2)
    earlier = earlier_run_record(cohort=False, course=course)
    _sit(earlier, quiz, 0)
    _sit(earlier, quiz, 0)
    _give(earlier, "Unit quiz", count=2)
    organisation = earlier.learner.organisation

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, earlier
    )

    assert _table_rows(_panel(document, EXTRA_ATTEMPTS_TABLE))[0][2] == "2"
    assert _revoke_buttons(document) == []


def test_the_learners_own_run_offers_no_revoke_button(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    viewer = organisation_admin_viewer(organisation)
    record = _record(
        cast(Learner, LearnerFactory(organisation=organisation, user=viewer))
    )
    quiz = _quiz_in(record.course, "Safety quiz", 60)
    Form.objects.filter(pk=quiz.pk).update(max_attempts=2)
    _sit(record, quiz, 0)
    _sit(record, quiz, 0)
    _give(record, "Safety quiz", count=2)

    document = _page(logged_in_client(viewer), organisation, record)

    assert _revoke_buttons(document) == []


@pytest.mark.parametrize("quiz_count", [2, 10])
def test_the_page_with_revoke_buttons_keeps_the_extra_attempts_query_bound(
    logged_in_client: Callable[[User], Client],
    django_assert_max_num_queries: DjangoAssertNumQueries,
    quiz_count: int,
) -> None:
    organisation = OrganisationFactory()
    record = _quiz_page_with_failed_quizzes(organisation, quiz_count)
    for number in range(quiz_count):
        _give(record, f"Quiz {number}")
    client = _admin_client(organisation, logged_in_client)
    _warm_process_caches(client, _url(organisation, record))

    with django_assert_max_num_queries(EXTRA_ATTEMPTS_QUERY_BOUND):
        response = client.get(_url(organisation, record))

    assert response.status_code == 200
    assert len(_revoke_buttons(lxml.html.fromstring(response.content))) == quiz_count


def _figures_text(document: lxml.html.HtmlElement) -> str:
    (main,) = document.cssselect("main")
    return _text(main)


def test_the_figures_panel_shows_paused_for_a_paused_run_to_a_deadline_holder(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    CoursePauseFactory(course_progress=record)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert "Paused" in _figures_text(document)


def test_the_figures_panel_shows_no_paused_badge_to_a_viewer_without_view_deadlines(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    CoursePauseFactory(course_progress=record)
    viewer = cast(User, UserFactory(staff=True))
    assign_object_role(viewer, organisation, "mark_moderator")

    document = _page(logged_in_client(viewer), organisation, record)

    assert "Paused" not in _figures_text(document)


def test_the_figures_panel_shows_no_paused_badge_for_a_run_that_is_not_paused(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert "Paused" not in _figures_text(document)


AUTO_EXITS_TABLE = "learner_course_auto_exits-table"


def _auto_exit(
    record: CourseProgress, *, minutes_ago: int = 5, **fields: object
) -> AutoExit:
    return cast(
        AutoExit,
        AutoExitFactory(
            course_progress=record,
            last_interaction_at=timezone.now() - timedelta(minutes=minutes_ago),
            **fields,
        ),
    )


def test_the_automatic_exits_panel_is_hidden_with_no_exits_and_shown_with_one(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    client = _admin_client(organisation, logged_in_client)

    before = _page(client, organisation, record)
    _auto_exit(record)
    after = _page(client, organisation, record)

    assert before.cssselect("section[data-panel='auto_exits']") == []
    assert len(after.cssselect("section[data-panel='auto_exits']")) == 1


def test_the_automatic_exits_panel_sits_between_learning_time_and_quiz_results(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _auto_exit(record)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    panels = [
        section.get("data-panel")
        for section in document.cssselect("main section[data-panel]")
    ]
    assert panels.index("auto_exits") + 1 == panels.index("quizzes")


def test_the_automatic_exits_panel_lists_this_runs_exits_newest_first(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _auto_exit(record, minutes_ago=60, exit=PresenceExit.DASHBOARD)
    _auto_exit(record, minutes_ago=10, exit=PresenceExit.LOGOUT)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    rows = _table_rows(_panel(document, AUTO_EXITS_TABLE))
    assert [row[2] for row in rows] == ["Sign out", "Dashboard"]


def test_the_automatic_exits_panel_leaves_out_another_learners_exits(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _auto_exit(record, exit=PresenceExit.DASHBOARD)
    other = _record(_learner(organisation), title="Other course")
    _auto_exit(other, exit=PresenceExit.LOGOUT)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    rows = _table_rows(_panel(document, AUTO_EXITS_TABLE))
    assert [row[2] for row in rows] == ["Dashboard"]


def test_the_automatic_exits_panel_leaves_out_the_learners_earlier_run(
    logged_in_client: Callable[[User], Client],
) -> None:
    earlier = earlier_run_record(cohort=False)
    current = CourseProgress.objects.exclude(pk=earlier.pk).get(
        learner=earlier.learner, course=earlier.course
    )
    _auto_exit(earlier, exit=PresenceExit.LOGOUT)
    _auto_exit(current, exit=PresenceExit.DASHBOARD)
    client = logged_in_client(organisation_admin_viewer(earlier.learner.organisation))

    document = _page(client, earlier.learner.organisation, current)

    rows = _table_rows(_panel(document, AUTO_EXITS_TABLE))
    assert [row[2] for row in rows] == ["Dashboard"]


def test_an_automatic_exit_row_reads_in_words(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation), title="Safety course")
    _auto_exit(
        record,
        collection_item__collection_object=record.course,
        collection_item__child_object=TopicFactory(title="Start here"),
        trigger=AutoExitTrigger.SERVER_CHECK,
        timeout_seconds=150,
        warning_seconds=60,
    )

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    (row,) = _table_rows(_panel(document, AUTO_EXITS_TABLE))
    assert row[0] == "Safety course - Start here"
    assert row[2:4] == ["Dashboard", "Server check"]
    assert row[5:] == ["2 minutes 30 seconds", "1 minute"]


def test_an_automatic_exit_whose_page_is_gone_reads_removed_page(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    auto_exit = _auto_exit(record)
    assert auto_exit.collection_item is not None
    auto_exit.collection_item.delete()

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    (row,) = _table_rows(_panel(document, AUTO_EXITS_TABLE))
    assert row[0] == "Removed page"


def test_the_automatic_exits_table_switches_to_cards_on_a_narrow_container(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _auto_exit(record)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert _panel(document, AUTO_EXITS_TABLE).cssselect(
        "[data-table-layout].\\@container"
    )


FORM_ANSWERS_TABLE = "learner_course_form_answers-table"


def _form_sitting(
    record: CourseProgress,
    *,
    title: str = "Intake form",
    strategy: str = FormStrategy.UNSCORED,
    started_days_ago: int = 0,
    completed: bool = True,
) -> FormProgress:
    started = timezone.now() - timedelta(days=started_days_ago)
    attempt = CourseFormAttemptFactory(
        form=FormFactory(title=title, strategy=strategy),
        course_progress=record,
        form_progress__start_time=started,
        form_progress__completed_time=started if completed else None,
    )
    return cast(FormProgress, attempt.form_progress)


def test_the_form_answers_panel_is_hidden_with_no_sittings_and_shown_with_one(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    client = _admin_client(organisation, logged_in_client)

    before = _page(client, organisation, record)
    _form_sitting(record)
    after = _page(client, organisation, record)

    assert before.cssselect("section[data-panel='form_answers']") == []
    assert len(after.cssselect("section[data-panel='form_answers']")) == 1


def test_the_form_answers_panel_sits_after_quiz_results(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _form_sitting(record)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    panels = [
        section.get("data-panel")
        for section in document.cssselect("main section[data-panel]")
    ]
    assert panels.index("quizzes") + 1 == panels.index("form_answers")


def test_the_form_answers_panel_lists_this_runs_non_quiz_sittings_newest_first(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _form_sitting(record, title="Older form", started_days_ago=3)
    _form_sitting(record, title="Newer form", started_days_ago=1, completed=False)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    rows = _table_rows(_panel(document, FORM_ANSWERS_TABLE))
    assert [row[0] for row in rows] == ["Newer form", "Older form"]
    assert rows[0][2] == "Not completed"
    assert rows[1][2] != "Not completed"


def test_a_form_answers_row_links_to_the_answers_page(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    sitting = _form_sitting(record)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    (link,) = _panel(document, FORM_ANSWERS_TABLE).cssselect("tbody a")
    assert link.get("href") == _interface_url(
        organisation.slug, f"form-answers/{sitting.pk}"
    )


def test_the_form_answers_panel_leaves_out_quiz_sittings_and_other_runs(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    learner = _learner(organisation)
    record = _record(learner)
    _form_sitting(record, title="Intake form")
    _form_sitting(record, title="A quiz", strategy=FormStrategy.QUIZ)
    _form_sitting(_record(learner, title="Other course"), title="Other run form")

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    rows = _table_rows(_panel(document, FORM_ANSWERS_TABLE))
    assert [row[0] for row in rows] == ["Intake form"]


def test_the_form_answers_table_switches_to_cards_on_a_narrow_container(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    _form_sitting(record)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert _panel(document, FORM_ANSWERS_TABLE).cssselect(
        "[data-table-layout].\\@container"
    )


@pytest.mark.parametrize(
    ("role", "paused", "expected"),
    [
        ("organisation_admin", True, True),
        ("organisation_admin", False, False),
        ("mark_moderator", True, False),
    ],
)
def test_the_quick_view_shows_a_paused_badge_only_for_a_paused_run_to_a_deadline_holder(
    logged_in_client: Callable[[User], Client],
    role: str,
    paused: bool,
    expected: bool,
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    if paused:
        CoursePauseFactory(course_progress=record)
    viewer = cast(User, UserFactory(staff=True))
    assign_object_role(viewer, organisation, role)

    response = _get_quick_view(
        logged_in_client(viewer), organisation, f"learner-courses/{record.pk}"
    )

    assert response.status_code == 200
    text = _text(lxml.html.fromstring(response.content))
    assert ("Paused" in text) is expected


DEADLINES_REGION = "learner_course_deadlines-table"


def _deadlines_panel_refresh(
    client: Client, organisation: Organisation, record: CourseProgress
) -> lxml.html.HtmlElement:
    """The Deadlines panel's answer to the refresh a registration change fires."""
    url = f"{_url(organisation, record)}/__panels/deadlines"
    response = client.get(url, HTTP_HX_REQUEST="true", HTTP_HX_TARGET=DEADLINES_REGION)
    assert response.status_code == 200
    (actions,) = lxml.html.fromstring(response.content).cssselect(
        f"#{DEADLINES_REGION}-actions[hx-swap-oob]"
    )
    return actions


@pytest.mark.parametrize(("is_active", "offers_extend"), [(True, True), (False, False)])
def test_a_refresh_of_the_deadlines_table_replaces_its_header_buttons(
    logged_in_client: Callable[[User], Client],
    is_active: bool,
    offers_extend: bool,
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    LearnerCourseRegistration.objects.filter(pk=record.learner_registration_id).update(
        is_active=is_active
    )

    actions = _deadlines_panel_refresh(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    assert ("Extend deadline" in _text(actions)) is offers_extend


def test_the_page_holds_one_set_of_deadline_header_buttons_and_none_out_of_band(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    (actions,) = document.cssselect(f"#{DEADLINES_REGION}-actions")
    assert actions.get("hx-swap-oob") is None
    assert "Extend deadline" in _text(actions)


@pytest.mark.parametrize("panel", ["quizzes", "extra_attempts", "form_answers"])
def test_a_table_with_attempt_controls_refreshes_when_the_registration_changes(
    logged_in_client: Callable[[User], Client], panel: str
) -> None:
    organisation = OrganisationFactory()
    record = _quiz_page_with_failed_quizzes(organisation, 1)
    _give(record, "Quiz 0")
    _form_sitting(record)

    document = _page(
        _admin_client(organisation, logged_in_client), organisation, record
    )

    (section,) = document.cssselect(
        f"section[hx-get='{_url(organisation, record)}/__panels/{panel}']"
    )
    assert "registrationChanged from:body" in str(section.get("hx-trigger"))


def test_a_form_answers_row_has_no_link_when_the_registration_is_inactive(
    logged_in_client: Callable[[User], Client],
) -> None:
    organisation = OrganisationFactory()
    record = _record(_learner(organisation))
    sitting = _form_sitting(record, title="Intake form")
    LearnerCourseRegistration.objects.filter(pk=record.learner_registration_id).update(
        is_active=False
    )
    client = _admin_client(organisation, logged_in_client)

    document = _page(client, organisation, record)

    region = _panel(document, FORM_ANSWERS_TABLE)
    answers_url = _interface_url(organisation.slug, f"form-answers/{sitting.pk}")
    assert client.get(answers_url).status_code == 404
    assert [row[0] for row in _table_rows(region)] == ["Intake form"]
    assert region.cssselect("tbody a") == []
