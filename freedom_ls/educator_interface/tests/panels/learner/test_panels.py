"""The learner page's panels: educator_interface/panels/learner/panels.py.

The Courses panel's cards and register trigger, and the Settings tab's name and
account panels.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from typing import cast

import lxml.html
import pytest
from pytest_django.fixtures import DjangoAssertNumQueries

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.base.date_display import display_date
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Topic
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.educator_interface.tests.helpers import (
    FAILED_QUIZ_REASON,
    IDLE_REASON,
    _get_document,
    _interface_url,
    _learner_page,
    _org_admin,
    _region_text,
    _shared_and_own_course_world,
    _shared_by_notes,
    cohort_with_idle_and_failed_learners,
    organisation_admin_viewer,
)
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import learner_for_course
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.tests.helpers import (
    course_progress_record,
    earlier_run_record,
)
from freedom_ls.learner_progress.utils import ensure_course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.reports.tests.helpers import (
    form_progress,
    quiz_form,
    topic_progress,
)
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.panel_triggers import trigger_url
from freedom_ls.tests.retire import retired

PLANNED_RESUME = date(2099, 1, 15)


@pytest.fixture(autouse=True)
def _site_context(mock_site_context):
    """Every test here builds site-aware objects and assigns roles."""


def _courses_panel_html(client: Client, organisation_slug: str, learner: object) -> str:
    response = client.get(
        reverse(
            "educator_interface:interface",
            kwargs={
                "organisation_slug": organisation_slug,
                "path_string": f"learners/{learner.pk}/__tabs/courses/__panels/courses",
            },
        )
    )
    assert response.status_code == 200
    return str(response.content.decode())


def _courses_panel(client: Client, organisation_slug: str, learner: object) -> str:
    return " ".join(
        lxml.html.fromstring(_courses_panel_html(client, organisation_slug, learner))
        .text_content()
        .split()
    )


def _viewer_without_view_deadlines(organisation: Organisation) -> User:
    """A staff member who reaches the learner pages but may not see deadlines."""
    viewer = cast(User, UserFactory(staff=True))
    assign_object_role(viewer, organisation, "mark_moderator")
    return viewer


def _paused_record(
    title: str = "Algebra", planned_resume_on: date | None = PLANNED_RESUME
) -> CourseProgress:
    record = course_progress_record(CourseFactory(title=title), UserFactory())
    CoursePauseFactory(course_progress=record, planned_resume_on=planned_resume_on)
    return record


def _started_record(title: str) -> CourseProgress:
    """A course progress record with one of the course's two topics completed."""
    course = CourseFactory(title=title)
    done = TopicFactory()
    ContentCollectionItemFactory(collection_object=course, child_object=done, order=0)
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=1
    )
    record = course_progress_record(course, UserFactory())
    topic_progress(record, done, complete_time=timezone.now())
    return record


@pytest.mark.django_db
class TestLearnerCoursesPanel:
    def test_a_registration_through_a_cohort_the_viewer_cannot_see_is_hidden(
        self, logged_in_client
    ):
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation)
        visible = CohortFactory(organisation=organisation, name="Visible group")
        hidden = CohortFactory(organisation=organisation, name="Hidden group")
        CohortMembershipFactory(cohort=visible, learner=learner)
        CohortMembershipFactory(cohort=hidden, learner=learner)
        CohortCourseRegistrationFactory(
            cohort=visible, course=CourseFactory(title="Algebra")
        )
        CohortCourseRegistrationFactory(
            cohort=hidden, course=CourseFactory(title="Secret Course")
        )
        educator = UserFactory(staff=True)
        assign_object_role(educator, visible, "cohort_admin")

        text = _courses_panel(logged_in_client(educator), organisation.slug, learner)

        assert "Algebra" in text
        assert "via Visible group" in text
        assert "Secret Course" not in text
        assert "Hidden group" not in text

    def test_the_course_cards_are_ordered_by_title_whatever_the_registration_kind(
        self, logged_in_client
    ):
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(
            learner=learner, course=CourseFactory(title="Zoology")
        )
        cohort = CohortFactory(organisation=learner.organisation)
        CohortMembershipFactory(cohort=cohort, learner=learner)
        CohortCourseRegistrationFactory(
            cohort=cohort, course=CourseFactory(title="Algebra")
        )

        text = _courses_panel(
            logged_in_client(_org_admin(learner.organisation)),
            learner.organisation.slug,
            learner,
        )

        assert text.index("Algebra") < text.index("Zoology")

    def test_a_retired_course_shows_the_retired_badge_in_its_row_and_its_card(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(
            learner=learner, course=CourseFactory(title="Algebra")
        )
        course = CourseFactory(title="Geometry")
        LearnerCourseRegistrationFactory(learner=learner, course=course)
        retired(course)

        document = lxml.html.fromstring(
            _courses_panel_html(
                logged_in_client(_org_admin(learner.organisation)),
                learner.organisation.slug,
                learner,
            )
        )

        (row_badge,) = document.cssselect("tbody [data-testid='retired-badge']")
        (card_badge,) = document.cssselect(
            "ul[data-row-cards] [data-testid='retired-badge']"
        )
        assert row_badge.text_content().strip() == "Retired"
        assert card_badge.text_content().strip() == "Retired"

    def test_a_live_course_shows_no_retired_badge(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(
            learner=learner, course=CourseFactory(title="Algebra")
        )

        document = lxml.html.fromstring(
            _courses_panel_html(
                logged_in_client(_org_admin(learner.organisation)),
                learner.organisation.slug,
                learner,
            )
        )

        assert document.cssselect("[data-testid='retired-badge']") == []

    def test_a_retired_course_through_a_cohort_offers_no_restart_in_its_row_or_card(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation)
        cohort = CohortFactory(organisation=organisation)
        CohortMembershipFactory(cohort=cohort, learner=learner)
        CohortCourseRegistrationFactory(
            cohort=cohort, course=CourseFactory(title="Algebra")
        )
        retired_course = CourseFactory(title="Geometry")
        CohortCourseRegistrationFactory(cohort=cohort, course=retired_course)
        retired(retired_course)

        document = lxml.html.fromstring(
            _courses_panel_html(
                logged_in_client(_org_admin(organisation)), organisation.slug, learner
            )
        )

        restart_labels = [
            button.get("aria-label")
            for button in document.cssselect("a, button")
            if button.get("aria-label", "").startswith("Restart ")
        ]
        assert sorted(restart_labels) == ["Restart Algebra"] * 2
        assert len(document.cssselect("ul[data-row-cards] li")) == 2
        assert len(document.cssselect("ul[data-row-cards] [data-item-footer]")) == 1

    def test_a_course_granted_by_two_cohorts_offers_restart_only_on_the_resolved_registrations_row(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        """Restart course used to show on both cohorts' rows for one course, and
        both opened the same dialog, naming a cohort other than the row clicked.
        """
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation)
        course = CourseFactory(title="Algebra")
        cohorts = [
            CohortFactory(organisation=organisation, name=name)
            for name in ("Intake A", "Intake B")
        ]
        for cohort in cohorts:
            CohortMembershipFactory(cohort=cohort, learner=learner)
            CohortCourseRegistrationFactory(cohort=cohort, course=course)
        resolved = learner_for_course(learner.user, course)
        assert resolved is not None
        resolved_registration = resolved.registration
        assert isinstance(resolved_registration, CohortCourseRegistration)
        document = lxml.html.fromstring(
            _courses_panel_html(
                logged_in_client(_org_admin(organisation)), organisation.slug, learner
            )
        )

        (trigger,) = _restart_triggers(document.cssselect("table")[0])
        row = next(
            ancestor for ancestor in trigger.iterancestors() if ancestor.tag == "tr"
        )
        assert resolved_registration.cohort.name in row.text_content()
        assert len(_restart_triggers(document)) == 2
        assert len(document.cssselect("ul[data-row-cards] li")) == 2
        assert len(document.cssselect("ul[data-row-cards] [data-item-footer]")) == 1

    def test_a_retired_course_with_an_individual_registration_keeps_its_registration_actions(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        learner = LearnerFactory()
        course = CourseFactory(title="Geometry")
        LearnerCourseRegistrationFactory(learner=learner, course=course)
        retired(course)

        document = lxml.html.fromstring(
            _courses_panel_html(
                logged_in_client(_org_admin(learner.organisation)),
                learner.organisation.slug,
                learner,
            )
        )

        (row,) = document.cssselect("tbody tr")
        labels = [
            button.get("aria-label")
            for button in row.cssselect("td:last-child a, td:last-child button")
        ]
        assert labels == ["Deactivate Geometry", "Messaging settings for Geometry"]

    def test_the_course_cards_list_shows_no_list_markers(self, logged_in_client):
        """The theme bullets bare lists, so each course card had a stray marker."""
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(learner=learner, course=CourseFactory())
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        (card_list,) = document.cssselect("ul[data-row-cards]")
        assert "list-none" in card_list.get("class").split()

    def test_two_registrations_render_two_rows_under_the_six_column_headings(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        learner = LearnerFactory()
        for title in ("Algebra", "Geometry"):
            LearnerCourseRegistrationFactory(
                learner=learner, course=CourseFactory(title=title)
            )
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        (table,) = document.cssselect("table")
        headings = [th.text_content().strip() for th in table.cssselect("thead th")]
        assert headings == [
            "Course",
            "Status",
            "Progress",
            "Items",
            "Last completed",
            "Actions",
        ]
        assert len(table.cssselect("tbody tr")) == 2

    def test_the_courses_table_has_a_caption_naming_the_learner(self, logged_in_client):
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(learner=learner, course=CourseFactory())
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        (caption,) = document.cssselect("table caption")
        assert caption.text_content().strip() == (
            f"Courses for {learner.user.display_name}"
        )

    def test_each_registration_is_also_a_card_with_the_same_labelled_values(
        self, logged_in_client
    ):
        learner = LearnerFactory()
        for title in ("Algebra", "Geometry"):
            LearnerCourseRegistrationFactory(
                learner=learner, course=CourseFactory(title=title)
            )
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        cards = document.cssselect("ul[data-row-cards] > li")
        assert len(cards) == 2
        labels = [dt.text_content().strip() for dt in cards[0].cssselect("dt")]
        assert labels == ["Status", "Progress", "Items", "Last completed"]
        assert "Algebra" in cards[0].text_content()

    def test_the_course_cell_holds_the_title_and_how_the_learner_is_registered(
        self, logged_in_client
    ):
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(
            learner=learner, course=CourseFactory(title="Algebra")
        )
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        cell = document.cssselect("tbody tr td")[0]
        assert " ".join(cell.text_content().split()) == "Algebra Individual"

    def test_the_progress_cell_names_its_bar_after_the_course(self, logged_in_client):
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(
            learner=learner, course=CourseFactory(title="Algebra")
        )
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        (bar,) = document.cssselect("tbody progress")
        assert bar.get("aria-label") == "Algebra progress"

    def test_the_progress_bar_has_a_fixed_width_so_a_wide_status_cell_cannot_squeeze_it(
        self, logged_in_client
    ):
        """The bar sat bare in an auto-sized column and shrank to about 22px
        beside the Status column's flag reason sentence."""
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(
            learner=learner, course=CourseFactory(title="Algebra")
        )
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        (bar,) = document.cssselect("tbody progress")
        wrapper = bar.getparent().getparent()
        assert "w-32" in wrapper.get("class", "").split()

    def test_the_items_cell_reads_completed_of_total(self, logged_in_client):
        course = CourseFactory(title="Algebra")
        done = TopicFactory()
        ContentCollectionItemFactory(
            collection_object=course, child_object=done, order=0
        )
        ContentCollectionItemFactory(
            collection_object=course, child_object=TopicFactory(), order=1
        )
        record = course_progress_record(course, UserFactory())
        topic_progress(record, done, complete_time=timezone.now())
        learner = record.learner
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        items_cell = document.cssselect("tbody tr td")[3]
        assert items_cell.text_content().strip() == "1 of 2"

    def test_the_last_completed_cell_names_the_item_and_the_date(
        self, logged_in_client
    ):
        course = CourseFactory(title="Algebra")
        topic = TopicFactory(title="Fractions")
        ContentCollectionItemFactory(
            collection_object=course, child_object=topic, order=0
        )
        record = course_progress_record(course, UserFactory())
        topic_progress(record, topic, complete_time=timezone.now())
        learner = record.learner
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        last_cell = document.cssselect("tbody tr td")[4]
        assert last_cell.text_content().strip().startswith("Fractions, ")

    def test_a_started_course_links_its_name_to_the_learner_course_page(
        self, logged_in_client
    ):
        record = _started_record("Algebra")
        learner = record.learner
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        (link,) = document.cssselect("table a[data-testid='learner-course-link']")
        assert link.text_content().strip() == "Algebra"
        assert link.get("href") == _interface_url(
            learner.organisation.slug, f"learner-courses/{record.pk}"
        )

    def test_a_started_course_has_a_quick_view_trigger_beside_its_name(
        self, logged_in_client
    ):
        record = _started_record("Algebra")
        learner = record.learner
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        (trigger,) = document.cssselect("table [aria-label='Quick view: Algebra']")
        assert trigger_url(trigger) == _interface_url(
            learner.organisation.slug, f"learner-courses/{record.pk}/__quick-view"
        )

    def test_a_course_with_a_progress_record_but_nothing_completed_is_plain_text_without_view_deadlines(
        self, logged_in_client
    ):
        """Registering mints a course progress record, so having one does not
        make a course started. The name was a link with a quick view button
        while the Status column said "Not started". A viewer who may see
        deadlines does get the link, because the page holds them."""
        course = CourseFactory(title="Algebra")
        ContentCollectionItemFactory(
            collection_object=course, child_object=TopicFactory(), order=0
        )
        learner = course_progress_record(course, UserFactory()).learner
        client = logged_in_client(_viewer_without_view_deadlines(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        assert document.cssselect("table a[data-testid='learner-course-link']") == []
        assert document.cssselect("table [aria-label='Quick view: Algebra']") == []

    def test_a_course_whose_only_activity_is_a_failed_quiz_links_its_name(
        self, logged_in_client
    ):
        """A failed quiz leaves the course at "Not started", and the learner
        course page is the only place its attempt shows."""
        course = CourseFactory(title="Algebra")
        quiz = quiz_form("Unit quiz", 50)
        ContentCollectionItemFactory(
            collection_object=course, child_object=quiz, order=0
        )
        record = course_progress_record(course, UserFactory())
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 0, "max_score": 2},
        )
        learner = record.learner
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        (link,) = document.cssselect("table a[data-testid='learner-course-link']")
        (trigger,) = document.cssselect("table [aria-label='Quick view: Algebra']")
        course_url = _interface_url(
            learner.organisation.slug, f"learner-courses/{record.pk}"
        )
        assert (link.get("href"), trigger_url(trigger)) == (
            course_url,
            f"{course_url}/__quick-view",
        )

    def test_a_course_not_started_is_plain_text_with_no_link(self, logged_in_client):
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(
            learner=learner, course=CourseFactory(title="Algebra")
        )
        client = logged_in_client(_org_admin(learner.organisation))

        html = _courses_panel_html(client, learner.organisation.slug, learner)

        assert "Algebra" in html
        assert not lxml.html.fromstring(html).cssselect("a[href*='learner-courses']")

    def test_the_tab_holds_one_table_and_no_quiz_or_completed_item_detail(
        self, logged_in_client
    ):
        course = CourseFactory(title="Algebra")
        quiz = quiz_form("Unit quiz", 50)
        ContentCollectionItemFactory(
            collection_object=course, child_object=quiz, order=0
        )
        record = course_progress_record(course, UserFactory())
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 2, "max_score": 2},
        )
        learner = record.learner
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        assert len(document.cssselect("table")) == 1
        assert not document.cssselect(
            "section[aria-labelledby], details:not(.side-panel-menu)"
        )

    def test_a_learner_with_no_registrations_gets_the_empty_message(
        self, logged_in_client
    ):
        learner = LearnerFactory()
        client = logged_in_client(_org_admin(learner.organisation))

        text = _courses_panel(client, learner.organisation.slug, learner)

        assert "Not registered on any courses yet" in text

    def test_the_tab_costs_no_more_queries_for_twenty_attempts_than_for_two(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        def tab_queries(count: int) -> int:
            course = CourseFactory()
            quiz = quiz_form(f"Quiz of {count}", 50)
            ContentCollectionItemFactory(
                collection_object=course, child_object=quiz, order=0
            )
            record = course_progress_record(course, UserFactory())
            now = timezone.now()
            for index in range(count):
                form_progress(
                    record,
                    quiz,
                    completed_time=now - timedelta(minutes=count - index),
                    scores={"score": 1, "max_score": 2},
                )
            learner = record.learner
            client = logged_in_client(_org_admin(learner.organisation))
            # Both measurements start from a cold content-type cache, so the
            # first call does not pay a lookup the second one gets for free.
            ContentType.objects.clear_cache()
            with CaptureQueriesContext(connection) as queries:
                _courses_panel_html(client, learner.organisation.slug, learner)
            return len(queries)

        assert tab_queries(20) <= tab_queries(2)

    def test_the_tab_costs_the_same_queries_for_four_courses_as_for_one(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        def tab_queries(course_count: int) -> int:
            user = UserFactory()
            for number in range(course_count):
                course = CourseFactory()
                part = CoursePartFactory()
                ContentCollectionItemFactory(
                    collection_object=course, child_object=part, order=0
                )
                ContentCollectionItemFactory(
                    collection_object=part, child_object=TopicFactory(), order=0
                )
                ContentCollectionItemFactory(
                    collection_object=part,
                    child_object=quiz_form(f"Quiz {course_count}-{number}", 50),
                    order=1,
                )
                ContentCollectionItemFactory(
                    collection_object=course, child_object=TopicFactory(), order=1
                )
                record = course_progress_record(course, user)
            learner = record.learner
            client = logged_in_client(_org_admin(learner.organisation))
            ContentType.objects.clear_cache()
            with CaptureQueriesContext(connection) as queries:
                _courses_panel_html(client, learner.organisation.slug, learner)
            return len(queries)

        assert tab_queries(4) <= tab_queries(1)

    def _recording_course_record(
        self, *, minimum_minutes: int | None = 10
    ) -> tuple[CourseProgress, Topic]:
        course = CourseFactory(title="Timed course")
        timed: Topic = TopicFactory(title="Timed topic", minimum_learning_minutes=10)
        ContentCollectionItemFactory(
            collection_object=course, child_object=timed, order=0
        )
        if minimum_minutes is not None:
            quiz = quiz_form("Gated quiz", 50)
            quiz.minimum_course_learning_minutes = minimum_minutes
            quiz.save()
            ContentCollectionItemFactory(
                collection_object=course, child_object=quiz, order=1
            )
        return course_progress_record(course, UserFactory()), timed

    def test_a_recording_course_shows_the_total_against_the_quiz_minimum(
        self, logged_in_client
    ):
        record, timed = self._recording_course_record(minimum_minutes=30)
        topic_progress(record, timed, learning_seconds=600)
        learner = record.learner
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        headings = [th.text_content().strip() for th in document.cssselect("th")]
        cells = [" ".join(td.text_content().split()) for td in document.cssselect("td")]
        assert "Learning time" in headings
        assert "10 minutes of 30 minutes" in cells

    def test_a_recording_course_with_only_learning_time_links_its_name(
        self, logged_in_client
    ):
        record, timed = self._recording_course_record()
        topic_progress(record, timed, learning_seconds=60, complete_time=None)
        learner = record.learner
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        (link,) = document.cssselect("table a[data-testid='learner-course-link']")
        assert link.get("href") == _interface_url(
            learner.organisation.slug, f"learner-courses/{record.pk}"
        )

    def test_a_learner_with_no_recording_course_sees_no_learning_time(
        self, logged_in_client
    ):
        course = CourseFactory()
        topic = TopicFactory()
        ContentCollectionItemFactory(
            collection_object=course, child_object=topic, order=0
        )
        record = course_progress_record(course, UserFactory())
        topic_progress(record, topic, complete_time=timezone.now())
        learner = record.learner
        client = logged_in_client(_org_admin(learner.organisation))

        text = _courses_panel(client, learner.organisation.slug, learner)

        assert "Learning time" not in text
        assert "Idle time" not in text

    def test_a_course_with_nothing_completed_says_so_once(self, logged_in_client):
        learner = LearnerFactory()
        course = CourseFactory(title="Algebra")
        ContentCollectionItemFactory(
            collection_object=course, child_object=TopicFactory(), order=0
        )
        LearnerCourseRegistrationFactory(learner=learner, course=course)
        client = logged_in_client(_org_admin(learner.organisation))

        text = _courses_panel(client, learner.organisation.slug, learner)

        assert "Nothing completed yet" in text
        assert "Not started" in text
        assert "No recorded activity" not in text


@pytest.mark.django_db
def test_the_learner_settings_tab_offers_every_learner_action_to_an_org_admin(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    page_url = _interface_url(organisation.slug, f"learners/{learner.pk}")

    document = _get_document(staff_client, f"{page_url}/__tabs/settings")

    (name,) = document.cssselect("section[data-panel='name']")
    (account,) = document.cssselect("section[data-panel='account']")
    labels = [
        button.text_content().strip() for button in account.cssselect("footer .btn")
    ]
    # The name is a field with Save on its own panel. Resend setup email is
    # offered only while the learner is pending. Add to cohort and Register
    # for a course sit with the cohorts and the courses.
    assert name.cssselect("form#learner-name-form")
    assert labels == ["Deactivate"]


@pytest.mark.django_db
def test_the_settings_tab_name_section_shows_the_email_above_the_name_form(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation, user__email="ada@example.com")
    page_url = _interface_url(organisation.slug, f"learners/{learner.pk}")

    document = _get_document(staff_client, f"{page_url}/__tabs/settings")

    (name,) = document.cssselect("section[data-panel='name']")
    (row,) = name.cssselect("dl > div")
    (label,) = row.cssselect("dt")
    (value,) = row.cssselect("dd")
    (form,) = name.cssselect("form#learner-name-form")
    assert label.text_content().strip() == "Email"
    assert value.text_content().strip() == "ada@example.com"
    assert form not in row.iterancestors()
    assert row not in form.iterancestors()
    assert list(name.iter()).index(row) < list(name.iter()).index(form)


@pytest.mark.django_db
def test_the_name_panel_email_row_uses_the_full_width_and_sits_apart_from_the_form(
    staff_client: Client,
):
    """The email row used to sit in a two-column stacked grid, so a long address got half
    the panel, and the list touched the first name label below it."""
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation, user__email="ada@example.com")
    page_url = _interface_url(organisation.slug, f"learners/{learner.pk}")

    document = _get_document(staff_client, f"{page_url}/__tabs/settings")

    (name,) = document.cssselect("section[data-panel='name']")
    (definition_list,) = name.cssselect("dl")
    classes = definition_list.get("class").split()
    assert not any(c.startswith(("grid-cols-2", "md:grid-cols")) for c in classes)
    # The panel body spaces the row from the form with its own gap.
    assert "gap-3" in definition_list.getparent().get("class").split()


@pytest.mark.django_db
def test_a_refused_rename_swaps_only_the_form_and_the_panel_keeps_its_email(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation, user__email="ada@example.com")
    page_url = _interface_url(organisation.slug, f"learners/{learner.pk}")

    response = staff_client.post(
        f"{page_url}/__actions/edit_name",
        {"first_name": "x" * 201, "last_name": "Lovelace"},
        HTTP_HX_REQUEST="true",
    )

    fragment = response.content.decode()
    assert response.status_code == 422
    assert "learner-name-form" in fragment
    assert "ada@example.com" not in fragment
    document = _get_document(staff_client, f"{page_url}/__tabs/settings")
    (value,) = document.cssselect("section[data-panel='name'] dl dd")
    assert value.text_content().strip() == "ada@example.com"


@pytest.mark.django_db
def test_a_viewer_who_may_not_rename_the_learner_sees_no_name_panel_or_email_row(
    role_holder_client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation, user__email="ada@example.com")
    page_url = _interface_url(organisation.slug, f"learners/{learner.pk}")

    document = _get_document(
        role_holder_client(organisation), f"{page_url}/__tabs/settings"
    )

    assert not document.cssselect("section[data-panel='name']")
    assert not document.xpath("//dd[contains(., 'ada@example.com')]")


@pytest.mark.django_db
def test_register_for_a_course_sits_on_the_learners_courses_tab(staff_client: Client):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    page_url = _interface_url(organisation.slug, f"learners/{learner.pk}")

    document = _get_document(staff_client, f"{page_url}/__tabs/courses")

    (panel,) = document.cssselect("section[data-panel='courses']")
    labels = [
        button.text_content().strip() for button in panel.cssselect("header .btn")
    ]
    assert labels == ["Register for a course"]
    assert panel.cssselect("footer") == []


@pytest.mark.django_db
def test_the_courses_tab_shows_the_recomputed_percentage_not_the_stored_one(
    staff_client: Client,
):
    course = CourseFactory(title="Algebra")
    done_topic = TopicFactory()
    open_topic = TopicFactory()
    ContentCollectionItemFactory(
        collection_object=course, child_object=done_topic, order=0
    )
    ContentCollectionItemFactory(
        collection_object=course, child_object=open_topic, order=1
    )
    record = course_progress_record(course, UserFactory(), progress_percentage=90)
    topic_progress(record, done_topic, complete_time=timezone.now())

    document = _learner_page(staff_client, record.learner, "courses")

    text = _region_text(document)
    assert "50%" in text
    assert "90%" not in text


@pytest.mark.django_db
def test_the_courses_tab_says_nothing_completed_for_a_registration_without_activity(
    staff_client: Client,
):
    learner = LearnerFactory(organisation=OrganisationFactory())
    LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Algebra")
    )

    document = _learner_page(staff_client, learner, "courses")

    assert "Nothing completed yet" in _region_text(document)


@pytest.mark.django_db
def test_learner_courses_tab_names_the_owner_of_a_shared_course_only(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
):
    """A course card on the learner's Courses tab titled a shared course with
    its bare title."""
    organisation, own, shared = _shared_and_own_course_world()
    learner = LearnerFactory(organisation=organisation)
    LearnerCourseRegistrationFactory(learner=learner, course=shared)
    LearnerCourseRegistrationFactory(learner=learner, course=own)
    client = logged_in_client(organisation_admin_viewer(organisation))

    document = _get_document(
        client,
        _interface_url(organisation.slug, f"learners/{learner.pk}/__tabs/courses"),
    )

    (table,) = document.cssselect("table")
    assert _shared_by_notes(table) == ["Shared by Northwind Logistics"]


@pytest.mark.django_db
class TestFlagReasonsOnTheCoursesTab:
    def test_an_idle_learner_shows_not_started_alone(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        cohort, idle, _failed = cohort_with_idle_and_failed_learners()
        client = logged_in_client(_org_admin(cohort.organisation))

        text = _courses_panel(client, cohort.organisation.slug, idle)

        assert "Not started" in text
        assert "No recorded activity" not in text
        assert IDLE_REASON not in text

    def test_a_learner_who_failed_a_quiz_shows_the_badge_without_its_reason(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        cohort, _idle, failed = cohort_with_idle_and_failed_learners()
        client = logged_in_client(_org_admin(cohort.organisation))

        text = _courses_panel(client, cohort.organisation.slug, failed)

        assert "Failed most recent quiz" in text
        assert FAILED_QUIZ_REASON not in text


@pytest.mark.django_db
def test_a_learner_with_a_spent_quiz_shows_the_badge_and_a_reason_naming_it(
    logged_in_client: Callable[[User], Client],
) -> None:
    cohort, _idle, failed = cohort_with_idle_and_failed_learners()
    Form.objects.filter(title="Unit quiz").update(max_attempts=1)
    client = logged_in_client(_org_admin(cohort.organisation))

    text = _courses_panel(client, cohort.organisation.slug, failed)

    assert "No attempts left" in text
    assert "No attempts left at Unit quiz." in text


def _rows(client: Client, learner: Learner) -> list[lxml.html.HtmlElement]:
    document = lxml.html.fromstring(
        _courses_panel_html(client, learner.organisation.slug, learner)
    )
    (table,) = document.cssselect("table")
    return list(table.cssselect("tbody tr"))


def _deactivate(registration: LearnerCourseRegistration) -> None:
    registration.is_active = False
    registration.save(update_fields=["is_active"])


@pytest.mark.django_db
class TestInactiveRegistrationsOnTheCoursesTab:
    def test_an_inactive_registration_with_a_record_shows_the_inactive_badge_and_its_progress(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        record = CourseProgressFactory(
            course=CourseFactory(title="Algebra"), progress_percentage=40
        )
        _deactivate(record.learner_registration)
        client = logged_in_client(_org_admin(record.learner.organisation))

        (row,) = _rows(client, record.learner)

        assert row.cssselect("[data-testid='inactive-badge']")
        assert "Inactive" in row.text_content()
        assert row.cssselect("a[data-testid='learner-course-link']")
        assert row.cssselect("[aria-label='Algebra progress']")

    def test_an_inactive_registration_without_a_record_has_empty_progress_and_no_course_link(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        registration = LearnerCourseRegistrationFactory(
            course=CourseFactory(title="Algebra"), is_active=False
        )
        client = logged_in_client(_org_admin(registration.learner.organisation))

        (row,) = _rows(client, registration.learner)

        assert "Algebra" in row.text_content()
        assert row.cssselect("a[data-testid='learner-course-link']") == []
        # The row used to show a 0% bar, "0 of N" and "Nothing completed yet".
        assert (
            row.cssselect("[role='progressbar'], [aria-label='Algebra progress']") == []
        )
        assert " of " not in row.text_content()
        assert "Nothing completed yet" not in row.text_content()
        document = row.getroottree().getroot()
        (card,) = document.cssselect("ul[data-row-cards] li")
        assert card.cssselect("[aria-label='Algebra progress']") == []
        assert "Nothing completed yet" not in card.text_content()
        assert " of " not in card.text_content()

    def test_a_course_with_an_inactive_individual_and_an_active_cohort_registration_lists_both_current_first(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        learner = LearnerFactory()
        course = CourseFactory(title="Algebra")
        LearnerCourseRegistrationFactory(
            learner=learner, course=course, is_active=False
        )
        cohort = CohortFactory(organisation=learner.organisation, name="Group A")
        CohortMembershipFactory(cohort=cohort, learner=learner)
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
        client = logged_in_client(_org_admin(learner.organisation))

        current_row, inactive_row = _rows(client, learner)

        assert "via Group A" in current_row.text_content()
        assert "Inactive" not in current_row.text_content()
        assert "Individual" in inactive_row.text_content()
        assert "Inactive" in inactive_row.text_content()

    def test_a_superseded_inactive_registration_shows_only_as_an_earlier_run(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        earlier = earlier_run_record(cohort=False)
        _deactivate(earlier.learner_registration)
        client = logged_in_client(_org_admin(earlier.learner.organisation))

        current_row, earlier_row = _rows(client, earlier.learner)

        assert "Earlier run" in earlier_row.text_content()
        assert "Inactive" not in earlier_row.text_content()
        assert "Inactive" not in current_row.text_content()

    def test_rows_of_one_course_are_ordered_current_inactive_earlier(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        learner = LearnerFactory()
        course = CourseFactory(title="Algebra")
        LearnerCourseRegistrationFactory(
            learner=learner, course=course, superseded_at=timezone.now()
        )
        LearnerCourseRegistrationFactory(
            learner=learner, course=course, is_active=False
        )
        cohort = CohortFactory(organisation=learner.organisation, name="Group A")
        CohortMembershipFactory(cohort=cohort, learner=learner)
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
        client = logged_in_client(_org_admin(learner.organisation))

        current_row, inactive_row, earlier_row = _rows(client, learner)

        assert "via Group A" in current_row.text_content()
        assert "Earlier run" not in current_row.text_content()
        assert "Inactive" in inactive_row.text_content()
        assert "Earlier run" in earlier_row.text_content()

    @pytest.mark.parametrize("count", [1, 4])
    def test_the_tab_renders_inactive_registrations_inside_one_query_bound(
        self,
        logged_in_client: Callable[[User], Client],
        django_assert_max_num_queries: DjangoAssertNumQueries,
        count: int,
    ) -> None:
        learner = LearnerFactory()
        for _ in range(count):
            LearnerCourseRegistrationFactory(learner=learner, is_active=False)
        client = logged_in_client(_org_admin(learner.organisation))

        with django_assert_max_num_queries(70):
            rows = _rows(client, learner)

        assert len(rows) == count


@pytest.mark.django_db
class TestEarlierRunsOnTheCoursesTab:
    @pytest.mark.parametrize("cohort", [False, True])
    def test_a_restart_lists_the_current_run_then_the_earlier_run(
        self, logged_in_client: Callable[[User], Client], cohort: bool
    ) -> None:
        earlier = earlier_run_record(cohort=cohort)
        learner = earlier.learner
        client = logged_in_client(_org_admin(learner.organisation))

        current_row, earlier_row = _rows(client, learner)

        assert "Earlier run" not in current_row.text_content()
        assert "Run 2" in current_row.text_content()
        assert "Staff restart" in current_row.text_content()
        assert "Earlier run" in earlier_row.text_content()
        assert "Run 1" in earlier_row.text_content()
        assert "Registered" in earlier_row.text_content()

    def test_a_restart_row_shows_its_reason_under_a_reason_label(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        earlier = earlier_run_record(cohort=False)
        client = logged_in_client(_org_admin(earlier.learner.organisation))

        current_row, earlier_row = _rows(client, earlier.learner)

        assert "Reason: Fresh start" in " ".join(current_row.text_content().split())
        assert "Reason" not in earlier_row.text_content()

    def test_an_earlier_run_shows_labelled_started_and_closed_dates(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        earlier = earlier_run_record(cohort=False)
        client = logged_in_client(_org_admin(earlier.learner.organisation))

        _current_row, earlier_row = _rows(client, earlier.learner)

        assert len(earlier_row.cssselect("p:contains('Started:') time")) == 1
        assert len(earlier_row.cssselect("p:contains('Closed:') time")) == 1

    def test_a_course_with_one_run_shows_no_run_number_or_start_reason(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        learner = LearnerFactory()
        LearnerCourseRegistrationFactory(learner=learner, course=CourseFactory())
        client = logged_in_client(_org_admin(learner.organisation))

        (row,) = _rows(client, learner)

        text = row.text_content()
        assert "Run " not in text
        assert "Registered" not in text
        assert "Earlier run" not in text

    def test_an_earlier_cohort_run_shows_its_closed_records_progress_and_links_its_page(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        """A cohort run closed by a restart used to read as 0% with no link
        to its page, because its record was dropped as closed before the details
        were built."""
        course = CourseFactory(title="Algebra")
        quiz = quiz_form("Unit quiz", 50)
        ContentCollectionItemFactory(
            collection_object=course, child_object=quiz, order=0
        )
        earlier = earlier_run_record(cohort=True, course=course)
        learner = earlier.learner
        form_progress(
            earlier,
            quiz,
            user=learner.user,
            completed_time=timezone.now(),
            scores={"score": 1, "max_score": 2},
        )
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        earlier_row = document.cssselect("table")[0].cssselect("tbody tr")[1]
        assert "Nothing completed yet" not in earlier_row.text_content()
        (link,) = earlier_row.cssselect("a[data-testid='learner-course-link']")
        assert link.get("href").endswith(f"learner-courses/{earlier.pk}")

    def test_an_earlier_run_links_to_its_own_learner_course_page(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        course = CourseFactory(title="Algebra")
        quiz = quiz_form("Unit quiz", 50)
        ContentCollectionItemFactory(
            collection_object=course, child_object=quiz, order=0
        )
        earlier = earlier_run_record(cohort=False, course=course)
        learner = earlier.learner
        form_progress(
            earlier,
            quiz,
            user=learner.user,
            completed_time=timezone.now(),
            scores={"score": 1, "max_score": 2},
        )
        client = logged_in_client(_org_admin(learner.organisation))

        _current_row, earlier_row = _rows(client, learner)

        (link,) = earlier_row.cssselect("a[data-testid='learner-course-link']")
        assert link.get("href").endswith(f"learner-courses/{earlier.pk}")

    def test_an_earlier_cohort_run_through_a_cohort_the_viewer_cannot_see_is_not_listed(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation)
        hidden = CohortFactory(organisation=organisation, name="Hidden group")
        visible = CohortFactory(organisation=organisation, name="Visible group")
        for cohort in (hidden, visible):
            CohortMembershipFactory(cohort=cohort, learner=learner)
        course = CourseFactory(title="Algebra")
        CohortCourseRegistrationFactory(cohort=hidden, course=course)
        restart_course(learner, course, actor=UserFactory(), reason="Fresh start")
        educator = UserFactory(staff=True)
        assign_object_role(educator, visible, "cohort_admin")

        text = _courses_panel(logged_in_client(educator), organisation.slug, learner)

        assert "Hidden group" not in text
        assert "Earlier run" not in text

    def test_the_tab_stays_inside_its_query_bound_for_a_learner_with_three_runs(
        self,
        logged_in_client: Callable[[User], Client],
        django_assert_max_num_queries: DjangoAssertNumQueries,
    ) -> None:
        earlier = earlier_run_record(cohort=False)
        learner = earlier.learner
        restart_course(learner, earlier.course, actor=UserFactory(), reason="Again")
        client = logged_in_client(_org_admin(learner.organisation))

        with django_assert_max_num_queries(70):
            rows = _rows(client, learner)

        assert len(rows) == 3


def _restart_triggers(document: lxml.html.HtmlElement) -> list[lxml.html.HtmlElement]:
    return [
        button
        for button in document.cssselect("a[aria-haspopup='dialog'][hx-get]")
        if "restart_course" in (trigger_url(button))
    ]


@pytest.mark.django_db
class TestRestartTriggerOnTheCoursesTab:
    def test_each_current_run_has_one_trigger_naming_its_course(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        learner = LearnerFactory()
        for title in ("Algebra", "Biology"):
            LearnerCourseRegistrationFactory(
                learner=learner, course=CourseFactory(title=title)
            )
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        table_triggers = _restart_triggers(document.cssselect("table")[0])
        assert sorted(t.get("aria-label") for t in table_triggers) == [
            "Restart Algebra",
            "Restart Biology",
        ]

    def test_a_restarted_learner_at_zero_percent_still_has_the_trigger(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        earlier = earlier_run_record(cohort=False)
        learner = earlier.learner
        client = logged_in_client(_org_admin(learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(client, learner.organisation.slug, learner)
        )

        (trigger,) = _restart_triggers(document.cssselect("table")[0])
        assert trigger.get("aria-label") == f"Restart {earlier.course.title}"

    def test_an_earlier_run_row_has_no_trigger(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        earlier = earlier_run_record(cohort=False)
        client = logged_in_client(_org_admin(earlier.learner.organisation))

        _current_row, earlier_row = _rows(client, earlier.learner)

        assert _restart_triggers(earlier_row) == []


@pytest.mark.django_db
class TestDeadlinesOnTheCoursesTab:
    def _record_due(self, title: str, due: date) -> CourseProgress:
        course = CourseFactory(title=title)
        ContentCollectionItemFactory(
            collection_object=course,
            child_object=TopicFactory(),
            order=0,
            due_date=due,
        )
        return course_progress_record(course, UserFactory())

    def test_a_deadline_holder_sees_the_next_deadline_with_its_zone(
        self, logged_in_client
    ):
        record = self._record_due("Algebra", date(2099, 3, 1))
        learner = record.learner
        client = logged_in_client(_org_admin(learner.organisation))

        text = _courses_panel(client, learner.organisation.slug, learner)

        assert "Next deadline" in text
        assert "2099" in text
        assert "UTC" in text
        assert "Overdue" not in text

    def test_an_unmet_deadline_that_has_passed_shows_the_overdue_badge(
        self, logged_in_client
    ):
        record = self._record_due("Algebra", date(2001, 3, 1))
        learner = record.learner
        client = logged_in_client(_org_admin(learner.organisation))

        text = _courses_panel(client, learner.organisation.slug, learner)

        assert "Overdue" in text

    def test_a_cohort_viewer_sees_a_paused_run_with_its_resume_date(
        self, logged_in_client
    ):
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation)
        cohort = CohortFactory(organisation=organisation)
        CohortMembershipFactory(cohort=cohort, learner=learner)
        course = CourseFactory(title="Algebra")
        registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
        record = ensure_course_progress_record(learner, course, registration)
        CoursePauseFactory(course_progress=record, planned_resume_on=PLANNED_RESUME)
        viewer = cast(User, UserFactory(staff=True))
        assign_object_role(viewer, cohort, "cohort_viewer")

        text = _courses_panel(logged_in_client(viewer), organisation.slug, learner)

        assert "Paused" in text
        assert f"Resumes {display_date(PLANNED_RESUME)}" in text

    def test_a_pause_with_no_planned_resume_says_so(self, logged_in_client):
        learner = _paused_record(planned_resume_on=None).learner
        client = logged_in_client(_org_admin(learner.organisation))

        text = _courses_panel(client, learner.organisation.slug, learner)

        assert "Paused" in text
        assert "No resume date" in text

    def test_a_viewer_without_view_deadlines_sees_no_summary_and_no_paused_badge(
        self, logged_in_client
    ):
        record = _paused_record()
        learner = record.learner
        client = logged_in_client(_viewer_without_view_deadlines(learner.organisation))

        text = _courses_panel(client, learner.organisation.slug, learner)

        assert "Algebra" in text
        assert "Paused" not in text
        assert "Resumes" not in text
        assert "Next deadline" not in text

    def test_a_run_with_no_activity_links_for_a_deadline_holder_only(
        self, logged_in_client
    ):
        learner = course_progress_record(
            CourseFactory(title="Algebra"), UserFactory()
        ).learner
        slug = learner.organisation.slug

        holder = lxml.html.fromstring(
            _courses_panel_html(
                logged_in_client(_org_admin(learner.organisation)), slug, learner
            )
        )
        other = lxml.html.fromstring(
            _courses_panel_html(
                logged_in_client(_viewer_without_view_deadlines(learner.organisation)),
                slug,
                learner,
            )
        )

        assert holder.cssselect("table a[data-testid='learner-course-link']")
        assert other.cssselect("table a[data-testid='learner-course-link']") == []

    def test_a_registration_with_no_progress_record_says_so_to_a_deadline_holder_only(
        self, logged_in_client
    ):
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation)
        LearnerCourseRegistrationFactory(learner=learner, course=CourseFactory())

        holder = _courses_panel(
            logged_in_client(_org_admin(organisation)), organisation.slug, learner
        )
        other = _courses_panel(
            logged_in_client(_viewer_without_view_deadlines(organisation)),
            organisation.slug,
            learner,
        )

        assert "No progress record" in holder
        assert "No progress record" not in other

    def test_the_tab_costs_no_more_queries_for_five_registrations_than_for_two(
        self,
        logged_in_client: Callable[[User], Client],
        django_assert_max_num_queries: DjangoAssertNumQueries,
    ) -> None:
        def build(count: int) -> tuple[Client, Learner]:
            user = UserFactory()
            for number in range(count):
                course = CourseFactory(title=f"Course {count}-{number}")
                ContentCollectionItemFactory(
                    collection_object=course,
                    child_object=TopicFactory(),
                    order=0,
                    due_date=date(2099, 3, 1),
                )
                record = course_progress_record(course, user)
                CoursePauseFactory(course_progress=record)
            learner = record.learner
            return logged_in_client(_org_admin(learner.organisation)), learner

        client, learner = build(2)
        ContentType.objects.clear_cache()
        with CaptureQueriesContext(connection) as queries:
            _courses_panel_html(client, learner.organisation.slug, learner)
        client, learner = build(5)
        ContentType.objects.clear_cache()

        with django_assert_max_num_queries(len(queries)):
            _courses_panel_html(client, learner.organisation.slug, learner)


def _action_labels(row: lxml.html.HtmlElement) -> list[str]:
    """The accessible names of the buttons in a row's actions cell, in order."""
    return [
        str(button.get("aria-label") or button.text_content()).strip()
        for button in row.cssselect("td:last-child a, td:last-child button")
    ]


def _card_action_labels(document: lxml.html.HtmlElement) -> list[list[str]]:
    """The accessible names in each course card's footer, a card with none giving []."""
    return [
        [
            str(button.get("aria-label") or button.text_content()).strip()
            for button in card.cssselect(
                "[data-item-footer] a, [data-item-footer] button"
            )
        ]
        for card in document.cssselect("ul[data-row-cards] > li")
    ]


@pytest.mark.django_db
class TestRegistrationActionsOnTheCoursesTab:
    def test_a_current_individual_run_offers_every_registration_action_that_applies(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        record = CourseProgressFactory(course=CourseFactory(title="Algebra"))
        client = logged_in_client(_org_admin(record.learner.organisation))

        (row,) = _rows(client, record.learner)

        assert _action_labels(row) == [
            "Restart Algebra",
            "Deactivate Algebra",
            "Extend deadline for Algebra",
            "Pause Algebra",
            "Messaging settings for Algebra",
        ]

    def test_a_current_run_through_a_cohort_offers_restart_extend_and_pause_only(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        organisation = OrganisationFactory()
        learner = LearnerFactory(organisation=organisation)
        cohort = CohortFactory(organisation=organisation)
        CohortMembershipFactory(cohort=cohort, learner=learner)
        course = CourseFactory(title="Algebra")
        registration = CohortCourseRegistrationFactory(cohort=cohort, course=course)
        CourseProgressFactory(
            learner=learner,
            course=course,
            learner_registration=None,
            cohort_registration=registration,
        )
        client = logged_in_client(_org_admin(organisation))

        (row,) = _rows(client, learner)

        assert _action_labels(row) == [
            "Restart Algebra",
            "Extend deadline for Algebra",
            "Pause Algebra",
        ]

    def test_a_paused_run_offers_resume_in_place_of_pause(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        record = CourseProgressFactory(course=CourseFactory(title="Algebra"))
        CoursePauseFactory(course_progress=record)
        client = logged_in_client(_org_admin(record.learner.organisation))

        (row,) = _rows(client, record.learner)

        labels = _action_labels(row)
        assert "Resume Algebra" in labels
        assert "Pause Algebra" not in labels

    def test_a_paused_retired_course_offers_resume_but_no_extend_or_pause(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        course = CourseFactory(title="Algebra")
        record = CourseProgressFactory(course=course)
        CoursePauseFactory(course_progress=record)
        retired(course)
        client = logged_in_client(_org_admin(record.learner.organisation))

        (row,) = _rows(client, record.learner)

        assert _action_labels(row) == [
            "Deactivate Algebra",
            "Resume Algebra",
            "Messaging settings for Algebra",
        ]

    def test_an_unpaused_retired_course_offers_neither_extend_nor_pause(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        course = CourseFactory(title="Algebra")
        record = CourseProgressFactory(course=course)
        retired(course)
        client = logged_in_client(_org_admin(record.learner.organisation))

        (row,) = _rows(client, record.learner)

        assert _action_labels(row) == [
            "Deactivate Algebra",
            "Messaging settings for Algebra",
        ]

    def test_an_inactive_individual_registration_with_a_record_offers_reactivate_only(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        record = CourseProgressFactory(course=CourseFactory(title="Algebra"))
        _deactivate(record.learner_registration)
        client = logged_in_client(_org_admin(record.learner.organisation))

        (row,) = _rows(client, record.learner)

        assert _action_labels(row) == ["Reactivate Algebra"]

    def test_an_inactive_individual_registration_without_a_record_offers_reactivate_only(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        registration = LearnerCourseRegistrationFactory(
            course=CourseFactory(title="Algebra"), is_active=False
        )
        client = logged_in_client(_org_admin(registration.learner.organisation))

        (row,) = _rows(client, registration.learner)

        assert _action_labels(row) == ["Reactivate Algebra"]

    def test_an_inactive_registration_of_a_course_the_organisation_cannot_use_offers_nothing(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        learner = LearnerFactory()
        course = CourseFactory(title="Algebra")
        course.organisations.set([OrganisationFactory()])
        LearnerCourseRegistrationFactory(
            learner=learner, course=course, is_active=False
        )
        client = logged_in_client(_org_admin(learner.organisation))

        (row,) = _rows(client, learner)

        assert _action_labels(row) == []

    def test_a_closed_cohort_registration_offers_no_action(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        earlier = earlier_run_record(cohort=True)
        client = logged_in_client(_org_admin(earlier.learner.organisation))

        rows = [
            row
            for row in _rows(client, earlier.learner)
            if "Earlier run" in row.text_content()
        ]

        (earlier_row,) = rows
        assert _action_labels(earlier_row) == []

    def test_a_run_with_no_record_offers_no_deadline_action(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        registration = LearnerCourseRegistrationFactory(
            course=CourseFactory(title="Algebra")
        )
        client = logged_in_client(_org_admin(registration.learner.organisation))

        (row,) = _rows(client, registration.learner)

        assert _action_labels(row) == [
            "Restart Algebra",
            "Deactivate Algebra",
            "Messaging settings for Algebra",
        ]

    def test_a_completed_course_offers_no_deadline_action(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        record = CourseProgressFactory(
            course=CourseFactory(title="Algebra"), completed_time=timezone.now()
        )
        client = logged_in_client(_org_admin(record.learner.organisation))

        (row,) = _rows(client, record.learner)

        labels = _action_labels(row)
        assert not [label for label in labels if label.startswith(("Extend", "Pause"))]

    def test_an_earlier_run_offers_no_action(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        earlier = earlier_run_record(cohort=False)
        client = logged_in_client(_org_admin(earlier.learner.organisation))

        _current_row, earlier_row = _rows(client, earlier.learner)

        assert "Earlier run" in earlier_row.text_content()
        assert _action_labels(earlier_row) == []

    def test_the_viewers_own_learner_page_offers_no_deadline_action(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        record = CourseProgressFactory(course=CourseFactory(title="Algebra"))
        viewer = cast(User, record.learner.user)
        viewer.is_staff = True
        viewer.save(update_fields=["is_staff"])
        assign_object_role(viewer, record.learner.organisation, "organisation_admin")
        client = logged_in_client(viewer)

        (row,) = _rows(client, record.learner)

        labels = _action_labels(row)
        assert not [label for label in labels if label.startswith(("Extend", "Pause"))]

    def test_a_row_with_no_action_has_no_card_footer_and_a_row_with_actions_has_one(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        earlier = earlier_run_record(cohort=False)
        client = logged_in_client(_org_admin(earlier.learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(
                client, earlier.learner.organisation.slug, earlier.learner
            )
        )

        with_actions, without = _card_action_labels(document)
        assert with_actions
        assert without == []

    def test_the_card_footer_holds_one_set_of_actions_in_one_actions_wrapper(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        record = CourseProgressFactory(course=CourseFactory(title="Algebra"))
        client = logged_in_client(_org_admin(record.learner.organisation))

        document = lxml.html.fromstring(
            _courses_panel_html(
                client, record.learner.organisation.slug, record.learner
            )
        )

        (footer,) = document.cssselect("ul[data-row-cards] [data-item-footer]")
        assert len(footer.cssselect(".panel-data-table-actions")) == 1

    def test_deactivating_an_active_individual_row_makes_the_registration_inactive(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        record = CourseProgressFactory(course=CourseFactory(title="Algebra"))
        learner = record.learner
        client = logged_in_client(_org_admin(learner.organisation))
        (row,) = _rows(client, learner)
        (trigger,) = [
            button
            for button in row.cssselect("a, button")
            if button.get("aria-label") == "Deactivate Algebra"
        ]

        response = client.post(
            trigger_url(trigger),
            {"registration": str(record.learner_registration_id), "reason": ""},
            HTTP_HX_REQUEST="true",
        )

        assert response.status_code == 204
        record.learner_registration.refresh_from_db()
        assert record.learner_registration.is_active is False

    def test_reactivating_an_inactive_individual_row_makes_the_registration_active(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        registration = LearnerCourseRegistrationFactory(
            course=CourseFactory(title="Algebra"), is_active=False
        )
        client = logged_in_client(_org_admin(registration.learner.organisation))
        (row,) = _rows(client, registration.learner)
        (trigger,) = [
            button
            for button in row.cssselect("a, button")
            if button.get("aria-label") == "Reactivate Algebra"
        ]

        response = client.post(
            trigger_url(trigger),
            {"registration": str(registration.pk), "reason": ""},
            HTTP_HX_REQUEST="true",
        )

        assert response.status_code == 204
        registration.refresh_from_db()
        assert registration.is_active is True

    def test_the_overview_tab_holds_details_and_cohorts_only(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        record = CourseProgressFactory(course=CourseFactory(title="Algebra"))
        client = logged_in_client(_org_admin(record.learner.organisation))

        document = _learner_page(client, record.learner, "overview")

        assert document.cssselect("[data-testid='registration-row']") == []
        assert "Registrations" not in [
            heading.text_content().strip() for heading in document.cssselect("h2")
        ]
