from __future__ import annotations

import copy
import io
import json
import re
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from unittest.mock import patch

import lxml.html
import pytest
import time_machine
from PIL import Image

from django.contrib.sites.models import Site
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.template.loader import render_to_string
from django.test import Client, RequestFactory, override_settings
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
from freedom_ls.content_engine.models import Course, CoursePart, CourseVisibility, Topic
from freedom_ls.content_engine.tests.helpers import collection_item_for
from freedom_ls.course_access.backends import (
    CourseAccessDecision,
    FreeOnlyCourseAccessBackend,
)
from freedom_ls.course_access.loader import get_course_access_backend
from freedom_ls.deadlines.factories import (
    CourseDeadlineConfigFactory,
    CoursePauseFactory,
)
from freedom_ls.deadlines.models import AfterAccessEnded, DeadlineKind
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
    FormStrategy,
    QuestionAnswer,
)
from freedom_ls.learner_interface.player_state import (
    PLAYER_STATE_HEADER,
    player_state,
)
from freedom_ls.learner_interface.presence import is_navigation
from freedom_ls.learner_interface.tests.helpers import (
    cohort_override,
    course_with_single_question_form,
    form_attempt,
    learner_override,
    learner_with_two_grants,
    set_due_date,
    topic_completion,
)
from freedom_ls.learner_interface.utils import (
    CourseListingStatus,
    OutlineMode,
    current_entry_status,
    get_completed_courses,
    get_course_index,
    get_course_listing,
    get_current_courses,
    get_item_part,
    get_resume_index,
    outstanding_items,
)
from freedom_ls.learner_interface.views import (
    _detail_cta_label,
    _ensure_player_course_progress,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
)
from freedom_ls.learner_management.tests.helpers import register_user_for_course
from freedom_ls.learner_progress.attempts import get_or_create_incomplete
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import (
    CourseFormAttempt,
    CourseProgress,
    TopicProgress,
)
from freedom_ls.learner_progress.queries import course_progress_for
from freedom_ls.learner_progress.tests.helpers import (
    age_updated_at,
    course_progress_record,
)
from freedom_ls.learner_progress.tests.quiz_fixtures import ScoredQuiz, SitQuiz
from freedom_ls.learner_progress.utils import ensure_course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.revision.factories import RevisionScheduleFactory
from freedom_ls.revision.tests.helpers import (
    finish_topic,
    place_topic,
    question_testing_topic,
)
from freedom_ls.site_aware_models.factories import SiteTimeZoneConfigFactory

# Tests for view_course_item with nested course structure.


@pytest.fixture
def course_with_nested_structure(mock_site_context, request):
    """
    Create a course with nested structure for testing flattened indices.

    Structure (URL indices in the viewable-only scheme):
      - CoursePart "Chapter 1" (no URL slot)
        - First content item (index 1)
        - Second content item (index 2)
      - Third content item (index 3, direct child of course)

    Can be parameterized with first_item_type to use Topic or Form.
    Returns dict with course and all content items.
    """
    first_item_type = getattr(request, "param", Topic)  # Default to Topic

    course: Course = CourseFactory(title="Test Course", slug="test-course")
    course_part: CoursePart = CoursePartFactory(title="Chapter 1", slug="chapter-1")

    if first_item_type == Topic:
        first_item = TopicFactory(
            title="First Topic",
            slug="first-topic",
            content="First item inside course part",
        )
    else:  # Form
        first_item = FormFactory(
            title="First Form",
            slug="first-form",
        )
        # Add a page to the form so it can be filled out
        FormPageFactory(
            form=first_item,
            title="Page 1",
            slug="page-1",
            order=0,
        )

    second_topic = TopicFactory(
        title="Second Topic",
        slug="second-topic",
        content="Second item inside course part",
    )

    third_topic = TopicFactory(
        title="Third Topic", slug="third-topic", content="Direct child of course"
    )

    # Build the structure
    course.items.create(child=course_part, order=0)
    course_part.items.create(child=first_item, order=0)
    course_part.items.create(child=second_topic, order=1)
    course.items.create(child=third_topic, order=1)

    return {
        "course": course,
        "course_part": course_part,
        "first_item": first_item,
        "second_item": second_topic,
        "third_item": third_topic,
    }


@pytest.fixture
def authenticated_client(mock_site_context, course_with_nested_structure):
    """Create an authenticated test client with a user registered for the test course."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(
        learner__user=user, course=course_with_nested_structure["course"]
    )
    client = Client()
    client.force_login(user)
    return client


@pytest.mark.django_db
def test_accessing_topic_inside_course_part_should_display_topic(
    course_with_nested_structure, authenticated_client
):
    """
    Test that clicking on a topic inside a course part actually displays that topic.

    Regression test for bug where view_course_item used course.children() (non-flattened)
    with indices from get_course_index() (flattened), causing wrong items to be displayed.
    """
    first_topic = course_with_nested_structure["first_item"]

    # The first viewable item is at index 1 (CoursePart no longer consumes a slot)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "test-course", "index": 1},
    )

    response = authenticated_client.get(url)

    # Should display the correct topic, not redirect
    assert response.status_code == 200, (
        f"Should return 200, not redirect. Got {response.status_code}"
    )
    assert "topic" in response.context, "Should have topic in context"
    actual_topic = response.context["topic"]
    assert actual_topic == first_topic, (
        f"Should display 'First Topic', but got '{actual_topic.title}'"
    )
    # Template binding check: the topic title must show up in the rendered
    # page, not only in the context dict.
    assert first_topic.title in response.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize("course_with_nested_structure", [Form], indirect=True)
def test_starting_form_inside_course_part_should_work(
    course_with_nested_structure, authenticated_client
):
    """
    Test that starting a form inside a course part works correctly.

    Ensures form_start view uses flattened indices like view_course_item.
    """
    first_form = course_with_nested_structure["first_item"]

    # The first viewable item is at index 1 (CoursePart no longer consumes a slot)
    url = reverse(
        "learner_interface:form_start",
        kwargs={"course_slug": "test-course", "index": 1},
    )

    response = authenticated_client.get(url, follow=True)

    # Should successfully handle the form
    assert response.status_code == 200
    assert "form" in response.context, "Should have form in context"
    actual_form = response.context["form"]
    assert actual_form == first_form, (
        f"Should work with 'First Form', but got '{actual_form.title}'"
    )
    # Template binding check.
    assert first_form.title in response.content.decode()


@pytest.mark.django_db
def test_view_course_item_anonymous_redirects_to_login(
    course_with_nested_structure, client
):
    """Anonymous user hitting view_course_item is redirected to login (login_required)."""
    # The first viewable item is at index 1 (CoursePart no longer consumes a slot)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "test-course", "index": 1},
    )
    response = client.get(url)
    assert response.status_code == 302
    assert "/login" in response.url


@pytest.mark.django_db
@pytest.mark.parametrize("course_with_nested_structure", [Form], indirect=True)
def test_form_start_anonymous_redirects_to_login(course_with_nested_structure, client):
    """Anonymous user hitting form_start is redirected to login (login_required)."""
    # The first viewable item is at index 1 (CoursePart no longer consumes a slot)
    url = reverse(
        "learner_interface:form_start",
        kwargs={"course_slug": "test-course", "index": 1},
    )
    response = client.get(url)
    assert response.status_code == 302
    assert "/login" in response.url


@pytest.mark.django_db
@pytest.mark.parametrize("course_with_nested_structure", [Form], indirect=True)
def test_form_complete_inside_course_part_should_work(
    course_with_nested_structure, authenticated_client
):
    """
    Test that viewing form completion page for a form inside a course part works.

    Ensures course_form_complete view uses flattened indices.
    """
    first_form = course_with_nested_structure["first_item"]
    form_attempt(
        course_with_nested_structure["course"],
        User.objects.get(),
        first_form,
        completed_time=timezone.now(),
    )

    # The first viewable item is at index 1 (CoursePart no longer consumes a slot)
    url = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": "test-course", "index": 1},
    )

    response = authenticated_client.get(url)

    # Should successfully display the form complete page
    assert response.status_code == 200
    assert "form" in response.context, "Should have form in context"
    actual_form = response.context["form"]
    assert actual_form == first_form, (
        f"Should display completion for 'First Form', but got '{actual_form.title}'"
    )
    # Template binding check.
    assert first_form.title in response.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize("course_with_nested_structure", [Form], indirect=True)
def test_a_learner_form_page_never_shows_the_answer_key(
    course_with_nested_structure, authenticated_client
):
    form = course_with_nested_structure["first_item"]
    for question_type in ("multiple_choice", "checkboxes", "dropdown"):
        question = FormQuestionFactory(
            form_page=form.pages.get(), type=question_type, order=0
        )
        QuestionOptionFactory(question=question, text="Right", correct=True, order=0)
        QuestionOptionFactory(question=question, text="Wrong", order=1)
    kwargs = {"course_slug": "test-course", "index": 1}
    authenticated_client.get(reverse("learner_interface:form_start", kwargs=kwargs))

    response = authenticated_client.get(
        reverse("learner_interface:form_fill_page", kwargs=kwargs | {"page_number": 1})
    )

    assert response.status_code == 200
    assert "Right" in response.content.decode()
    assert "Correct answer" not in response.content.decode()


@pytest.mark.django_db
def test_view_course_item_out_of_range_index_returns_404(
    course_with_nested_structure, authenticated_client
):
    """An index past the end of viewable_items returns 404, not 500."""
    course = course_with_nested_structure["course"]
    out_of_range = len(course.viewable_items()) + 1
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "test-course", "index": out_of_range},
    )
    response = authenticated_client.get(url)
    assert response.status_code == 404


@pytest.mark.django_db
def test_view_course_item_zero_index_returns_404(
    course_with_nested_structure, authenticated_client
):
    """index=0 returns 404 instead of indexing into the last item."""
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "test-course", "index": 0},
    )
    response = authenticated_client.get(url)
    assert response.status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("course_with_nested_structure", [Form], indirect=True)
def test_form_start_out_of_range_index_returns_404(
    course_with_nested_structure, authenticated_client
):
    """form_start with an out-of-range index returns 404."""
    course = course_with_nested_structure["course"]
    out_of_range = len(course.viewable_items()) + 1
    url = reverse(
        "learner_interface:form_start",
        kwargs={"course_slug": "test-course", "index": out_of_range},
    )
    response = authenticated_client.get(url)
    assert response.status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("course_with_nested_structure", [Form], indirect=True)
def test_course_form_complete_out_of_range_index_returns_404(
    course_with_nested_structure, authenticated_client
):
    """course_form_complete with an out-of-range index returns 404."""
    course = course_with_nested_structure["course"]
    out_of_range = len(course.viewable_items()) + 1
    url = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": "test-course", "index": out_of_range},
    )
    response = authenticated_client.get(url)
    assert response.status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("course_with_nested_structure", [Form], indirect=True)
def test_form_fill_page_out_of_range_index_returns_404(
    course_with_nested_structure, authenticated_client
):
    """form_fill_page with an out-of-range index returns 404."""
    course = course_with_nested_structure["course"]
    out_of_range = len(course.viewable_items()) + 1
    url = reverse(
        "learner_interface:form_fill_page",
        kwargs={
            "course_slug": "test-course",
            "index": out_of_range,
            "page_number": 1,
        },
    )
    response = authenticated_client.get(url)
    assert response.status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("course_with_nested_structure", [Form], indirect=True)
def test_form_fill_page_out_of_range_page_returns_404(
    course_with_nested_structure, authenticated_client
):
    """form_fill_page with a valid index but out-of-range page_number returns 404."""
    authenticated_client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": "test-course", "index": 1},
        )
    )
    url = reverse(
        "learner_interface:form_fill_page",
        kwargs={
            "course_slug": "test-course",
            "index": 1,
            "page_number": 999,
        },
    )
    response = authenticated_client.get(url)
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# GA4 course_started event
#
# view_course_item both stamps started_at and renders the page in the same
# response, so the event shows up in that response's own HTML rather than
# surviving in the session for a later page to emit.
# ---------------------------------------------------------------------------


@pytest.mark.django_db
@override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
def test_first_visit_to_a_course_emits_the_course_started_event(
    course_with_nested_structure, authenticated_client
):
    course = course_with_nested_structure["course"]
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "test-course", "index": 1},
    )

    response = authenticated_client.get(url)

    assert (
        """gtag('event', 'course_started', {"course_slug": "test-course", """
        f'"course_id": "{course.id}", "access_type": "free", '
        '"registration_source": "individual"})'
    ) in response.content.decode()


@pytest.mark.django_db
@override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
def test_revisiting_the_course_does_not_emit_the_event_again(
    course_with_nested_structure, authenticated_client
):
    first_url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "test-course", "index": 1},
    )
    second_url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "test-course", "index": 2},
    )
    authenticated_client.get(first_url)

    response = authenticated_client.get(second_url)

    assert "gtag('event'" not in response.content.decode()


# ---------------------------------------------------------------------------
# Course completion on the finish page: webhook and GA4 course_completed
#
# course_finish both records the completion and renders in the same response,
# so the GA4 event shows up in that response's own HTML rather than surviving
# in the session for a later page -- unlike a call site that redirects.
# ---------------------------------------------------------------------------


def _outstanding_course(slug: str) -> Course:
    course: Course = CourseFactory(slug=slug)
    topic = TopicFactory(title="Unread", slug=f"{slug}-topic", content="x")
    course.items.create(child=topic, order=0)
    return course


@pytest.mark.django_db
def test_completing_the_course_fires_the_course_completed_webhook_for_the_learner(
    mock_site_context, client
):
    """Finishing a course for the first time fires course.completed."""
    user = UserFactory(password="testpass")
    course = CourseFactory(slug="test-course")
    course_progress_record(course, user)

    with patch("freedom_ls.webhooks.events.fire_webhook_event") as mock_fire:
        _finish(client, user, course)

    mock_fire.assert_called_once()
    event_type, payload = mock_fire.call_args[0]
    assert event_type == "course.completed"
    assert payload["user_id"] == user.pk
    assert payload["user_email"] == user.email
    assert payload["course_id"] == str(course.id)
    assert payload["course_title"] == course.title
    assert "completed_time" in payload


@pytest.mark.django_db
def test_the_course_completed_payload_names_the_organisation_and_the_record(
    mock_site_context, client
):
    """A consumer has to know which of a learner's records completed."""
    user = UserFactory(password="testpass")
    course = CourseFactory(slug="payload-course")
    record = course_progress_record(course, user)

    with patch("freedom_ls.webhooks.events.fire_webhook_event") as mock_fire:
        _finish(client, user, course)

    payload = mock_fire.call_args[0][1]
    assert payload["organisation_id"] == str(record.learner.organisation_id)
    assert payload["course_progress_id"] == str(record.id)


@pytest.mark.django_db
def test_revisiting_the_finish_page_fires_no_course_completed_webhook(
    mock_site_context, client
):
    """If the course is already completed, no webhook event is fired."""
    user = UserFactory(password="testpass")
    course = CourseFactory(slug="test-course-2")
    record = course_progress_record(course, user)
    record.completed_time = timezone.now()
    record.save(update_fields=["completed_time"])

    with patch("freedom_ls.webhooks.events.fire_webhook_event") as mock_fire:
        _finish(client, user, course)

    mock_fire.assert_not_called()


@pytest.mark.django_db
def test_an_outstanding_item_withholds_the_course_completed_webhook(
    mock_site_context, client
):
    """A false completion cannot be taken back once integrators have heard it."""
    user = UserFactory(password="testpass")
    course = _outstanding_course("outstanding-course")
    course_progress_record(course, user)

    with patch("freedom_ls.webhooks.events.fire_webhook_event") as mock_fire:
        _finish(client, user, course)

    mock_fire.assert_not_called()


@pytest.mark.django_db
@override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
def test_completing_course_emits_the_course_completed_event(mock_site_context, client):
    user = UserFactory(password="testpass")
    course = CourseFactory(
        slug="ga-complete-course", access_config={"access_type": "free"}
    )
    course_progress_record(course, user)

    response = _finish(client, user, course)

    assert (
        """gtag('event', 'course_completed', {"course_slug": "ga-complete-course", """
        f'"course_id": "{course.id}", "access_type": "free", '
        '"registration_source": "individual"})'
    ) in response.content.decode()


@pytest.mark.django_db
@override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
def test_a_cohort_learner_completing_reports_the_cohort_source(
    mock_site_context, client
):
    user = UserFactory(password="testpass")
    course = CourseFactory(slug="ga-cohort-course")
    cohort = CohortFactory()
    CohortMembershipFactory(learner__user=user, cohort=cohort)
    CohortCourseRegistrationFactory(cohort=cohort, course=course, is_active=True)
    course_progress_record(course, user)

    response = _finish(client, user, course)

    assert '"registration_source": "cohort"})' in response.content.decode()


@pytest.mark.django_db
@override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
def test_revisiting_the_finish_page_does_not_emit_the_course_completed_event_again(
    mock_site_context, client
):
    user = UserFactory(password="testpass")
    course = CourseFactory(slug="ga-complete-course-2")
    record = course_progress_record(course, user)
    record.completed_time = timezone.now()
    record.save(update_fields=["completed_time"])

    response = _finish(client, user, course)

    assert "gtag('event'" not in response.content.decode()


@pytest.mark.django_db
@override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
def test_an_outstanding_item_withholds_the_course_completed_event(
    mock_site_context, client
):
    user = UserFactory(password="testpass")
    course = _outstanding_course("ga-outstanding-course")
    course_progress_record(course, user)

    response = _finish(client, user, course)

    assert "gtag('event'" not in response.content.decode()


# ---------------------------------------------------------------------------
# GA4 course_registered event from initiate_course_access
# ---------------------------------------------------------------------------


def _initiate_url(course_slug: str) -> str:
    return reverse(
        "learner_interface:initiate_course_access", kwargs={"course_slug": course_slug}
    )


@pytest.mark.django_db
def test_a_new_self_registration_records_the_course_registered_event(
    mock_site_context, logged_in_client, course_with_topic
):
    course = course_with_topic(access_type="free", slug="ga-register-course")
    client = logged_in_client(UserFactory())

    client.post(_initiate_url("ga-register-course"))

    assert client.session["google_analytics_events"] == [
        {
            "name": "course_registered",
            "params": {
                "course_slug": "ga-register-course",
                "course_id": str(course.id),
                "access_type": "free",
                "registration_method": "self_registration",
            },
        }
    ]


@pytest.mark.django_db
def test_an_existing_registration_records_no_course_registered_event(
    mock_site_context, site, logged_in_client, course_with_topic
):
    course = course_with_topic(access_type="free")
    user = UserFactory()
    LearnerCourseRegistrationFactory(
        learner__user=user,
        learner__organisation=get_default_organisation(site),
        course=course,
    )
    client = logged_in_client(user)

    client.post(_initiate_url(course.slug))

    assert "google_analytics_events" not in client.session


@pytest.mark.django_db
def test_reactivating_a_deactivated_registration_records_no_course_registered_event(
    mock_site_context, site, logged_in_client, course_with_topic
):
    course = course_with_topic(access_type="free")
    user = UserFactory()
    LearnerCourseRegistrationFactory(
        learner__user=user,
        learner__organisation=get_default_organisation(site),
        course=course,
        is_active=False,
    )
    client = logged_in_client(user)

    client.post(_initiate_url(course.slug))

    assert "google_analytics_events" not in client.session


# Tests for prev/next navigation in view_course_item under the viewable-only index scheme.


@pytest.fixture
def course_starting_with_part(mock_site_context):
    """
    Course shape:
      - CoursePart "Chapter 1" (no URL slot)
        - Topic "First" (index 1)
        - Topic "Second" (index 2)
      - Topic "Third" (index 3, direct child of course)
    """
    course: Course = CourseFactory(title="Course", slug="course-a")
    part: CoursePart = CoursePartFactory(title="Chapter 1", slug="part-a")
    first = TopicFactory(title="First", slug="first", content="first")
    second = TopicFactory(title="Second", slug="second", content="second")
    third = TopicFactory(title="Third", slug="third", content="third")

    course.items.create(child=part, order=0)
    part.items.create(child=first, order=0)
    part.items.create(child=second, order=1)
    course.items.create(child=third, order=1)

    return {
        "course": course,
        "first": first,
        "second": second,
        "third": third,
    }


@pytest.fixture
def two_part_course(mock_site_context):
    """
    Course shape:
      - CoursePart "P1"
        - Topic "P1-A" (index 1)
        - Topic "P1-B" (index 2)
      - CoursePart "P2"
        - Topic "P2-A" (index 3)
        - Topic "P2-B" (index 4)
    """
    course: Course = CourseFactory(title="MultiPart", slug="multi-part")
    p1: CoursePart = CoursePartFactory(title="P1", slug="p1")
    p2: CoursePart = CoursePartFactory(title="P2", slug="p2")
    p1a = TopicFactory(title="P1-A", slug="p1-a", content="p1a")
    p1b = TopicFactory(title="P1-B", slug="p1-b", content="p1b")
    p2a = TopicFactory(title="P2-A", slug="p2-a", content="p2a")
    p2b = TopicFactory(title="P2-B", slug="p2-b", content="p2b")

    course.items.create(child=p1, order=0)
    course.items.create(child=p2, order=1)
    p1.items.create(child=p1a, order=0)
    p1.items.create(child=p1b, order=1)
    p2.items.create(child=p2a, order=0)
    p2.items.create(child=p2b, order=1)

    return {
        "course": course,
        "p1a": p1a,
        "p1b": p1b,
        "p2a": p2a,
        "p2b": p2b,
    }


@pytest.fixture
def authenticated_client_for(mock_site_context):
    """Factory fixture: authenticated client registered for the given course.

    Every topic is marked complete, which clears the sequential-unlock gate for
    the whole course: these tests exercise prev/next index arithmetic across
    part boundaries, and would otherwise be unable to open anything past item 1.
    """

    def _make(course: Course) -> Client:
        user = UserFactory()
        record = course_progress_record(course, user)
        for collection_item in course.viewable_collection_items():
            TopicProgress.objects.create(
                site_id=record.site_id,
                course_progress=record,
                collection_item=collection_item,
                topic=collection_item.child,
                complete_time=timezone.now(),
            )
        client = Client()
        client.force_login(user)
        return client

    return _make


@pytest.mark.django_db
def test_first_viewable_item_has_no_previous_url(
    course_starting_with_part, authenticated_client_for
):
    """At index=1 of a course that begins with a CoursePart, previous_url is None."""
    course = course_starting_with_part["course"]
    client = authenticated_client_for(course)

    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.context["previous_url"] is None


@pytest.mark.django_db
def test_first_item_of_non_first_part_links_back_to_last_item_of_previous_part(
    two_part_course, authenticated_client_for
):
    """At index=3 (first item of P2), previous_url resolves to index=2 (last item of P1)."""
    course = two_part_course["course"]
    p1b = two_part_course["p1b"]
    client = authenticated_client_for(course)

    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 3},
    )
    response = client.get(url)

    assert response.status_code == 200
    expected_prev = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 2},
    )
    assert response.context["previous_url"] == expected_prev

    # Following the previous URL should render P1-B with no redirect chain.
    prev_response = client.get(response.context["previous_url"])
    assert prev_response.status_code == 200
    assert prev_response.context["topic"] == p1b


@pytest.mark.django_db
def test_middle_of_part_prev_and_next_are_adjacent_viewables(
    two_part_course, authenticated_client_for
):
    """At index=2, previous_url ends with index=1 and next_url ends with index=3."""
    course = two_part_course["course"]
    client = authenticated_client_for(course)

    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 2},
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.context["previous_url"] == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    assert response.context["next_url"] == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 3},
    )


@pytest.mark.django_db
def test_last_item_of_part_next_links_to_first_item_of_next_part(
    two_part_course, authenticated_client_for
):
    """At index=2 (last of P1), next_url is index=3 and renders P2-A directly (no redirect)."""
    course = two_part_course["course"]
    p2a = two_part_course["p2a"]
    client = authenticated_client_for(course)

    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 2},
    )
    response = client.get(url)
    next_url = response.context["next_url"]

    expected_next = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 3},
    )
    assert next_url == expected_next

    # Direct GET on next_url renders P2-A with status 200 (no redirect plumbing).
    next_response = client.get(next_url)
    assert next_response.status_code == 200
    assert next_response.context["topic"] == p2a


@pytest.mark.django_db
def test_last_item_of_course_has_no_next_url(two_part_course, authenticated_client_for):
    """At index=4 (last viewable item), next_url is None."""
    course = two_part_course["course"]
    client = authenticated_client_for(course)

    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 4},
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.context["next_url"] is None


@pytest.fixture
def topic_then_form_course(mock_site_context):
    """
    Course shape:
      - Topic "Intro" (index 1)
      - Form "Feedback" (index 2)
    """
    course: Course = CourseFactory(title="Topic then form", slug="topic-then-form")
    topic = TopicFactory(title="Intro", slug="intro", content="intro")
    form = FormFactory(title="Feedback", slug="feedback")

    ContentCollectionItemFactory(collection_object=course, child_object=topic, order=0)
    ContentCollectionItemFactory(collection_object=course, child_object=form, order=1)

    return {"course": course, "topic": topic, "form": form}


@pytest.fixture
def client_on_completed_form(topic_then_form_course):
    """A learner who has finished the intro topic and sat the form at index 2.

    The intro topic has to be completed or the sequential-unlock gate redirects
    the form away before the start page ever renders.
    """
    course = topic_then_form_course["course"]
    user = UserFactory()
    register_user_for_course(course, user)
    topic_completion(
        course, user, topic_then_form_course["topic"], complete_time=timezone.now()
    )
    form_attempt(
        course, user, topic_then_form_course["form"], completed_time=timezone.now()
    )

    client = Client()
    client.force_login(user)
    return client


@pytest.mark.django_db
def test_form_item_previous_url_points_at_the_preceding_item(
    topic_then_form_course, client_on_completed_form
):
    """The form start page gets the same previous_url a topic at index 2 would."""
    course = topic_then_form_course["course"]

    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 2},
    )
    response = client_on_completed_form.get(url)

    assert response.status_code == 200
    assert response.context["previous_url"] == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )


@pytest.mark.django_db
def test_completed_form_start_page_renders_a_previous_button(
    topic_then_form_course, client_on_completed_form
):
    """The form footer offers the way back, as every topic footer does."""
    course = topic_then_form_course["course"]

    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 2},
    )
    response = client_on_completed_form.get(url)

    assert 'data-testid="previous-button"' in response.content.decode()


@pytest.mark.django_db
def test_first_item_form_start_page_has_no_previous_button(mock_site_context):
    """A form at index 1 has nothing behind it, so the footer offers no way back."""
    form = FormFactory(title="Only item", slug="only-item")
    course: Course = CourseFactory(title="Form first", slug="form-first")
    ContentCollectionItemFactory(collection_object=course, child_object=form, order=0)
    user = UserFactory()
    register_user_for_course(course, user)

    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    assert 'data-testid="previous-button"' not in response.content.decode()


@pytest.mark.django_db
def test_form_completion_page_previous_url_points_at_the_preceding_item(
    topic_then_form_course, client_on_completed_form
):
    """Previous means the previous course item here too, not the form's own start page."""
    course = topic_then_form_course["course"]

    url = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 2},
    )
    response = client_on_completed_form.get(url)

    assert response.status_code == 200
    assert response.context["previous_url"] == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    assert 'data-testid="previous-button"' in response.content.decode()


@pytest.mark.django_db
def test_form_completion_page_footer_is_boosted_like_the_rest_of_the_player(
    topic_then_form_course, client_on_completed_form
):
    """The completion page shares the player's footer, so it swaps rather than reloads."""
    course = topic_then_form_course["course"]

    url = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 2},
    )
    response = client_on_completed_form.get(url)

    assert 'hx-select-oob="#course-toc-region"' in response.content.decode()


@pytest.mark.django_db
def test_first_item_form_completion_page_has_no_previous_button(mock_site_context):
    """A form at index 1 has nothing behind it, so its completion page offers no way back."""
    form = FormFactory(title="Only item", slug="only-item-complete")
    course: Course = CourseFactory(title="Form first", slug="form-first-complete")
    ContentCollectionItemFactory(collection_object=course, child_object=form, order=0)
    user = UserFactory()
    register_user_for_course(course, user)
    form_attempt(course, user, form, completed_time=timezone.now())

    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.context["previous_url"] is None
    assert 'data-testid="previous-button"' not in response.content.decode()


# Tests for the player breadcrumb trail's first crumb destination.


def _breadcrumb_nav(html: str) -> str:
    """Extract the breadcrumb <nav>...</nav> block from a rendered player page."""
    match = re.search(r'<nav aria-label="Breadcrumb">.*?</nav>', html, flags=re.DOTALL)
    assert match is not None, "breadcrumb <nav> not found in response"
    return match.group(0)


@pytest.mark.django_db
def test_first_crumb_links_to_course_detail_not_item_one(mock_site_context):
    course = CourseFactory(title="Breadcrumb Course", slug="breadcrumb-course")
    topic = TopicFactory(title="Only Topic", slug="only-topic", content="x")
    course.items.create(child=topic, order=0)
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)

    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "breadcrumb-course", "index": 1},
    )
    response = client.get(url)
    assert response.status_code == 200

    nav_html = _breadcrumb_nav(response.content.decode())

    course_detail_url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": "breadcrumb-course"}
    )
    item_one_url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "breadcrumb-course", "index": 1},
    )

    assert f'href="{course_detail_url}"' in nav_html
    assert f'href="{item_one_url}"' not in nav_html


# Tests for the resume redirect, last-accessed recording, and player helpers.


@pytest.fixture
def course_structure(mock_site_context):
    """Course: part "Chapter 1" [topic A (1), topic B (2)] + top-level topic C (3)."""
    course = CourseFactory(title="Resume Course", slug="resume-course")
    part = CoursePartFactory(title="Chapter 1", slug="chapter-1")
    topic_a = TopicFactory(title="Topic A", slug="topic-a", content="A")
    topic_b = TopicFactory(title="Topic B", slug="topic-b", content="B")
    topic_c = TopicFactory(title="Topic C", slug="topic-c", content="C")
    course.items.create(child=part, order=0)
    part.items.create(child=topic_a, order=0)
    part.items.create(child=topic_b, order=1)
    course.items.create(child=topic_c, order=1)
    return {
        "course": course,
        "part": part,
        "topic_a": topic_a,
        "topic_b": topic_b,
        "topic_c": topic_c,
    }


@pytest.fixture
def enrolled_user(mock_site_context, course_structure):
    user = UserFactory()
    LearnerCourseRegistrationFactory(
        learner__user=user, course=course_structure["course"]
    )
    return user


def complete_topics(course, user, *topics):
    """Clear the sequential-unlock gate ahead of the item a test wants to open.

    These tests are about breadcrumbs, titles and resume bookkeeping, not about
    gating, so they open items further in than a learner with no progress could
    reach on their own.
    """
    for topic in topics:
        topic_completion(course, user, topic, complete_time=timezone.now())


# --- get_resume_index ---------------------------------------------------------


@pytest.mark.django_db
def test_resume_index_no_progress_returns_one(course_structure, enrolled_user):
    assert get_resume_index(enrolled_user, course_structure["course"]) == 1


@pytest.mark.django_db
def test_resume_index_null_item_returns_one(course_structure, enrolled_user):
    course_progress_record(course_structure["course"], enrolled_user)
    assert get_resume_index(enrolled_user, course_structure["course"]) == 1


@pytest.mark.django_db
def test_resume_index_maps_stored_item_to_its_index(course_structure, enrolled_user):
    cp = course_progress_record(course_structure["course"], enrolled_user)
    cp.last_accessed_item = collection_item_for(
        course_structure["course"], course_structure["topic_b"]
    )
    cp.save()
    # Topic B is the second viewable item.
    assert get_resume_index(enrolled_user, course_structure["course"]) == 2


@pytest.mark.django_db
def test_resume_index_stored_item_no_longer_viewable_falls_back(
    course_structure, enrolled_user
):
    cp = course_progress_record(course_structure["course"], enrolled_user)
    cp.last_accessed_item = collection_item_for(
        course_structure["course"], course_structure["topic_b"]
    )
    cp.save()
    # Remove topic B from the course; it is no longer viewable.
    course_structure["part"].items.filter(
        child_id=course_structure["topic_b"].pk
    ).delete()
    assert get_resume_index(enrolled_user, course_structure["course"]) == 1


# --- get_item_part ------------------------------------------------------------


@pytest.mark.django_db
def test_get_item_part_returns_containing_part(course_structure):
    part = get_item_part(course_structure["course"], course_structure["topic_a"])
    assert part == course_structure["part"]


@pytest.mark.django_db
def test_get_item_part_top_level_item_returns_none(course_structure):
    assert (
        get_item_part(course_structure["course"], course_structure["topic_c"]) is None
    )


# --- current-item marking in get_course_index ---------------------------------


@pytest.mark.django_db
def test_get_course_index_marks_current_item(course_structure, enrolled_user):
    children = get_course_index(
        user=enrolled_user,
        course=course_structure["course"],
        current_index=2,
        can_access_content=True,
    )
    part_dict = children[0]
    assert part_dict["contains_current"] is True
    # Topic B is the second child of the part and the current item.
    assert part_dict["children"][1]["is_current"] is True
    assert part_dict["children"][0]["is_current"] is False
    # Top-level topic C is index 3, not current.
    assert children[1]["is_current"] is False


@pytest.mark.django_db
def test_current_entry_status_reads_a_row_nested_inside_a_part(
    course_structure, enrolled_user
):
    """The player's gate reads its answer off this row, and items inside a part
    are one level further down than the loop's own iteration."""
    children = get_course_index(
        user=enrolled_user,
        course=course_structure["course"],
        current_index=2,
        can_access_content=True,
    )

    assert current_entry_status(children) == "BLOCKED"


@pytest.mark.django_db
def test_current_entry_status_is_none_when_no_row_is_current(
    course_structure, enrolled_user
):
    """Callers read None as "not blocked", so it must only arise with no current row."""
    children = get_course_index(
        user=enrolled_user,
        course=course_structure["course"],
        can_access_content=True,
    )

    assert current_entry_status(children) is None


# --- view_course_item records last-accessed item ------------------------------


@pytest.mark.django_db
def test_viewing_topic_records_last_accessed_item(course_structure, enrolled_user):
    client = Client()
    client.force_login(enrolled_user)
    complete_topics(
        course_structure["course"], enrolled_user, course_structure["topic_a"]
    )
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "resume-course", "index": 2},
    )
    response = client.get(url)
    assert response.status_code == 200
    cp = course_progress_record(course_structure["course"], enrolled_user)
    assert cp.last_accessed_item == collection_item_for(
        course_structure["course"], course_structure["topic_b"]
    )


# --- course_home redirector ---------------------------------------------------


@pytest.mark.django_db
def test_course_home_enrolled_no_progress_redirects_to_item_one(
    course_structure, enrolled_user
):
    client = Client()
    client.force_login(enrolled_user)
    url = reverse(
        "learner_interface:course_home", kwargs={"course_slug": "resume-course"}
    )
    response = client.get(url)
    assert response.status_code == 302
    assert response.url == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "resume-course", "index": 1},
    )


@pytest.mark.django_db
def test_course_home_enrolled_with_progress_redirects_to_last_item(
    course_structure, enrolled_user
):
    cp = course_progress_record(course_structure["course"], enrolled_user)
    cp.last_accessed_item = collection_item_for(
        course_structure["course"], course_structure["topic_c"]
    )
    cp.save()
    client = Client()
    client.force_login(enrolled_user)
    url = reverse(
        "learner_interface:course_home", kwargs={"course_slug": "resume-course"}
    )
    response = client.get(url)
    assert response.status_code == 302
    assert response.url == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "resume-course", "index": 3},
    )


@pytest.mark.django_db
def test_course_home_unenrolled_redirects_to_detail(course_structure):
    user = UserFactory()
    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:course_home", kwargs={"course_slug": "resume-course"}
    )
    response = client.get(url)
    assert response.status_code == 302
    assert response.url == reverse(
        "learner_interface:course_detail", kwargs={"course_slug": "resume-course"}
    )


@pytest.mark.django_db
def test_course_home_anonymous_redirects_to_login(course_structure, client):
    url = reverse(
        "learner_interface:course_home", kwargs={"course_slug": "resume-course"}
    )
    response = client.get(url)
    assert response.status_code == 302
    assert "/login" in response.url


@pytest.mark.django_db
def test_course_home_never_renders_start_page(course_structure, enrolled_user):
    """The bare URL is always a 302, never a 200 HTML start page."""
    client = Client()
    client.force_login(enrolled_user)
    url = reverse(
        "learner_interface:course_home", kwargs={"course_slug": "resume-course"}
    )
    response = client.get(url)
    assert response.status_code == 302


# --- initiate_course_access lands in the player -------------------------------


# --- view_form GET does not mint a spurious FormProgress ---------------------


@pytest.mark.django_db
def test_viewing_form_does_not_create_form_progress(mock_site_context):
    """A bare GET of a form item must not fabricate an in-progress attempt.

    Resume is driven by CourseProgress.last_accessed_item, not FormProgress
    timestamps, so view_form must not touch FormProgress on GET.
    """
    course = CourseFactory(title="Form Course", slug="form-course")
    form = FormFactory(title="A Form", slug="a-form")
    FormPageFactory(form=form, title="Page 1", slug="page-1", order=0)
    course.items.create(child=form, order=0)
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)

    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "form-course", "index": 1},
    )
    response = client.get(url)
    assert response.status_code == 200
    assert not CourseFormAttempt.objects.filter(
        course_progress__learner__user=user,
        form_progress__form=form,
    ).exists()
    # But the form IS recorded as the resume target.
    cp = course_progress_record(course, user)
    assert cp.last_accessed_item == collection_item_for(course, form)


# --- breadcrumb + page title -------------------------------------------------


@pytest.mark.django_db
def test_breadcrumb_includes_part_when_item_in_part(course_structure, enrolled_user):
    client = Client()
    client.force_login(enrolled_user)
    # Item index 1 is Topic A, inside the "Chapter 1" part.
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "resume-course", "index": 1},
    )
    response = client.get(url)
    html = response.content.decode()
    # The part title appears in the breadcrumb trail.
    assert "Chapter 1" in html
    # The current item is exposed as the current page (non-linked).
    assert 'aria-current="page"' in html
    assert response.context["current_part"] == course_structure["part"]


@pytest.mark.django_db
def test_breadcrumb_drops_part_when_item_top_level(course_structure, enrolled_user):
    client = Client()
    client.force_login(enrolled_user)
    complete_topics(
        course_structure["course"],
        enrolled_user,
        course_structure["topic_a"],
        course_structure["topic_b"],
    )
    # Item index 3 is Topic C, a top-level item with no part.
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "resume-course", "index": 3},
    )
    response = client.get(url)
    assert response.context["current_part"] is None


@pytest.mark.django_db
def test_page_title_is_item_course_site(course_structure, enrolled_user):
    client = Client()
    client.force_login(enrolled_user)
    complete_topics(
        course_structure["course"],
        enrolled_user,
        course_structure["topic_a"],
        course_structure["topic_b"],
    )
    # Item index 3 (top-level, no part): "{item} — {course} — {site}".
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "resume-course", "index": 3},
    )
    html = client.get(url).content.decode()
    assert "Topic C — Resume Course —" in html


@pytest.mark.django_db
def test_page_title_includes_part_when_present(course_structure, enrolled_user):
    client = Client()
    client.force_login(enrolled_user)
    # Item index 1 (Topic A inside Chapter 1): part sits between item and course.
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "resume-course", "index": 1},
    )
    html = client.get(url).content.decode()
    assert "Topic A — Chapter 1 — Resume Course —" in html


@pytest.mark.django_db
def test_initiate_course_access_lands_on_item_url(course_structure):
    user = UserFactory()
    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:initiate_course_access",
        kwargs={"course_slug": "resume-course"},
    )
    response = client.get(url, follow=True)
    # Final landing URL is a concrete item URL, not a rendered start page.
    final_url, _status = response.redirect_chain[-1]
    assert final_url == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "resume-course", "index": 1},
    )


# --- query-count guard --------------------------------------------------------


@pytest.mark.django_db
def test_player_page_query_count_is_bounded(
    course_structure, enrolled_user, django_assert_max_num_queries
):
    """Pin the player page's query budget so regressions stay visible.

    The player chrome assembles the outline, breadcrumb part lookup, progress,
    and per-item status. The budget is independent of item count because the
    page (a) walks the course tree once -- ``Course.children`` /
    ``CoursePart.children`` memoize per instance, so the repeated chrome
    traversals share one resolution -- and (b) bulk-fetches all topic/form
    progress into maps via ``_fetch_player_progress_maps`` instead of one query
    per item. The ceiling is 62, well below what a reintroduced full traversal
    or a per-item progress N+1 would cost. See
    ``test_player_page_query_count_does_not_grow_with_items``, which holds a
    course three times the size to two queries more.

    62 is the cold number of a first visit, which writes the topic's row and marks the
    open topic In progress in the outline it already built; a revisit costs the same. It
    includes one retired-child check per content type the deadline resolver meets, and
    the presence middleware's lookup of the learner's last interaction, which every
    learner page navigation makes. Some of these queries are served from caches that
    outlive a single test -- the header asks whether this user may enter the
    educator interface, and Django caches content types for the process -- so
    the same page costs fewer once an earlier test has warmed them. The ceiling is
    the cold number rather than the warm one: a max that only holds on a warm cache
    fails whenever this test runs early. Both numbers are far enough below a
    per-item regression for either to catch one.
    """
    client = Client()
    client.force_login(enrolled_user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "resume-course", "index": 1},
    )
    with django_assert_max_num_queries(62):
        response = client.get(url)
    assert response.status_code == 200


@pytest.fixture
def big_course(mock_site_context):
    """Course with a 10-topic part plus 3 top-level forms (13 viewable items).

    Used to prove the player's query budget does not grow per item: a per-item
    progress N+1 or a re-traversal would blow past the same ceiling the tiny
    4-item fixture lives under.
    """
    course = CourseFactory(title="Big Course", slug="big-course")
    part = CoursePartFactory(title="Big Chapter", slug="big-chapter")
    course.items.create(child=part, order=0)
    for n in range(10):
        topic = TopicFactory(title=f"BT {n}", slug=f"bt-{n}", content="x")
        part.items.create(child=topic, order=n)
    for n in range(3):
        form = FormFactory(title=f"BF {n}", slug=f"bf-{n}")
        course.items.create(child=form, order=n + 1)
    return course


@pytest.mark.django_db
def test_player_page_query_count_does_not_grow_with_items(
    big_course, django_assert_max_num_queries
):
    """Nine extra items cost one extra query per outline build, not nine.

    The bulk per-item fetches (topic/form progress, deadlines) scale with the
    course's structure, not with item count read at request time. Seven more
    topics in the part cost nothing. The forms cost one query per outline build,
    not three: the retired-child checks run once per content type, and this
    fixture has forms where the 4-item one above has only topics. A per-item
    progress N+1 (or a per-caller re-traversal) would put it well above this
    ceiling instead.

    The learner has no progress yet, so this is a first visit: it writes the topic's
    row and marks the open topic In progress in the outline it already built. The
    forms add one query, so the ceiling is the test above's 62 plus 1. 63 is the cold
    number -- see the test above's docstring for why the
    budget is the cold figure rather than the warm one.
    """
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=big_course)
    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "big-course", "index": 1},
    )
    with django_assert_max_num_queries(63):
        response = client.get(url)
    assert response.status_code == 200


@pytest.mark.django_db
def test_get_course_index_status_semantics_preserved(mock_site_context):
    """Bulk-fetched progress yields the same per-item statuses + next_status flow.

    Covers every status value and the next_status propagation (an untouched item
    after a READY one becomes BLOCKED; completed/failed/in-progress items are
    independent of next_status).
    """
    course = CourseFactory(title="Status Course", slug="status-course")
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    now = timezone.now()

    topic_complete = TopicFactory(title="T complete", slug="t-complete", content="x")
    topic_ready = TopicFactory(title="T ready", slug="t-ready", content="x")
    topic_blocked = TopicFactory(title="T blocked", slug="t-blocked", content="x")
    topic_in_progress = TopicFactory(title="T wip", slug="t-wip", content="x")
    quiz_passed = FormFactory(
        title="Q passed",
        slug="q-passed",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=80,
    )
    quiz_failed = FormFactory(
        title="Q failed",
        slug="q-failed",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=80,
    )
    form_done = FormFactory(title="F done", slug="f-done")
    form_untouched = FormFactory(title="F untouched", slug="f-untouched")

    ordered = [
        topic_complete,
        topic_ready,
        topic_blocked,
        topic_in_progress,
        quiz_passed,
        quiz_failed,
        form_done,
        form_untouched,
    ]
    for order, item in enumerate(ordered):
        course.items.create(child=item, order=order)

    topic_completion(course, user, topic_complete, complete_time=now)
    topic_completion(course, user, topic_in_progress)
    form_attempt(
        course,
        user,
        quiz_passed,
        completed_time=now,
        scores={"score": 8, "max_score": 10},
    )
    form_attempt(
        course,
        user,
        quiz_failed,
        completed_time=now,
        scores={"score": 5, "max_score": 10},
    )
    form_attempt(course, user, form_done, completed_time=now)

    children = get_course_index(user=user, course=course, can_access_content=True)
    statuses = [c["status"] for c in children]
    assert statuses == [
        "COMPLETE",
        "READY",
        "BLOCKED",
        "IN_PROGRESS",
        "COMPLETE",
        "FAILED",
        "COMPLETE",
        "READY",
    ]


@pytest.mark.django_db
def test_checkbox_quiz_ticking_every_option_blocks_navigation_as_failed(
    mock_site_context,
):
    """Regression test for the exact-match scoring fix: a checkbox quiz answered by
    ticking every option used to score 100% and read COMPLETE; it must now read
    FAILED and block progression via `next_status`."""
    course = CourseFactory(title="Checkbox Course", slug="checkbox-course")
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)

    quiz = FormFactory(
        title="Checkbox quiz",
        slug="checkbox-quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=70,
    )
    topic_after = TopicFactory(
        title="After the quiz", slug="after-the-quiz", content="x"
    )
    course.items.create(child=quiz, order=0)
    course.items.create(child=topic_after, order=1)

    page = FormPageFactory(form=quiz, order=0)
    question = FormQuestionFactory(form_page=page, type="checkboxes", order=0)
    correct_1 = QuestionOptionFactory(question=question, correct=True, order=0)
    correct_2 = QuestionOptionFactory(question=question, correct=True, order=1)
    wrong_1 = QuestionOptionFactory(question=question, correct=False, order=2)
    wrong_2 = QuestionOptionFactory(question=question, correct=False, order=3)

    form_progress = form_attempt(course, user, quiz)
    answer = QuestionAnswerFactory(form_progress=form_progress, question=question)
    answer.selected_options.add(correct_1, correct_2, wrong_1, wrong_2)
    form_progress.complete()

    children = get_course_index(user=user, course=course, can_access_content=True)
    statuses = [c["status"] for c in children]
    assert statuses == ["FAILED", "BLOCKED"]


@pytest.mark.django_db
def test_children_memoized_second_call_issues_no_queries(course_structure):
    """Course.children() caches per instance: a warmed call hits the DB zero times."""
    course = course_structure["course"]
    first = course.children()
    with CaptureQueriesContext(connection) as ctx:
        second = course.children()
    assert len(ctx.captured_queries) == 0
    assert [type(c) for c in second] == [type(c) for c in first]


@pytest.mark.django_db
def test_get_course_index_unregistered_user_skips_progress_queries(mock_site_context):
    """An authenticated-but-unregistered user reads no progress rows (all BLOCKED)."""
    course = CourseFactory(title="Closed Course", slug="closed-course")
    topic = TopicFactory(title="Locked", slug="locked", content="x")
    form = FormFactory(title="Locked form", slug="locked-form")
    course.items.create(child=topic, order=0)
    course.items.create(child=form, order=1)
    user = UserFactory()  # not registered for the course

    with CaptureQueriesContext(connection) as ctx:
        children = get_course_index(user=user, course=course, can_access_content=False)

    assert [c["status"] for c in children] == ["BLOCKED", "BLOCKED"]
    sql = " ".join(q["sql"].lower() for q in ctx.captured_queries)
    assert "learner_progress_topicprogress" not in sql
    assert "form_engine_formprogress" not in sql


# The course player enforces sequential unlock server-side, not just in the TOC.
#
# The TOC has always drawn a locked item as unlinked text, but the item's own URL
# was unguarded: a learner who failed a gating quiz could type the address and get
# the content, and the visit recorded progress that flipped the entry out of
# "Locked" for good. These tests pin the URL to what the TOC shows.


GATED_COURSE_SLUG = "gated-course"


@pytest.fixture
def gated_course(mock_site_context) -> dict:
    """topic_intro (1) -> quiz (2, pass 80) -> topic_after (3) -> form_four (4)."""
    course = CourseFactory(title="Gated Course", slug=GATED_COURSE_SLUG)
    topic_intro = TopicFactory(title="Intro", slug="intro", content="intro")
    quiz = FormFactory(
        title="Gating quiz",
        slug="gating-quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=80,
    )
    topic_after = TopicFactory(title="After", slug="after", content="after")
    form_four = FormFactory(
        title="Closing quiz",
        slug="closing-quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=80,
    )
    course.items.create(child=topic_intro, order=0)
    course.items.create(child=quiz, order=1)
    course.items.create(child=topic_after, order=2)
    course.items.create(child=form_four, order=3)

    page = FormPageFactory(form=quiz, order=0)
    question = FormQuestionFactory(form_page=page, type="checkboxes", order=0)
    right = QuestionOptionFactory(question=question, correct=True, order=0)
    wrong = QuestionOptionFactory(question=question, correct=False, order=1)

    closing_page = FormPageFactory(form=form_four, order=0)
    closing_question = FormQuestionFactory(
        form_page=closing_page, type="checkboxes", order=0
    )
    QuestionOptionFactory(question=closing_question, correct=True, order=0)

    return {
        "course": course,
        "topic_intro": topic_intro,
        "quiz": quiz,
        "quiz_right_option": right,
        "quiz_wrong_option": wrong,
        "topic_after": topic_after,
        "form_four": form_four,
        "closing_page": closing_page,
        "closing_question": closing_question,
    }


@pytest.fixture
def gated_learner(mock_site_context, gated_course, client):
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=gated_course["course"])
    client.force_login(user)
    return user


def _complete_topic(course, user, topic: Topic) -> None:
    topic_completion(course, user, topic, complete_time=timezone.now())


def _sit_gating_quiz(user, gated_course: dict, *, correct: bool) -> None:
    """One completed sitting of the gating quiz, scored by the real marker."""
    option = gated_course["quiz_right_option" if correct else "quiz_wrong_option"]
    form_progress = form_attempt(gated_course["course"], user, gated_course["quiz"])
    answer = QuestionAnswerFactory(
        form_progress=form_progress, question=option.question
    )
    answer.selected_options.add(option)
    form_progress.complete()


def _gated_item_url(index: int) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": GATED_COURSE_SLUG, "index": index},
    )


# --- the reported bug ---------------------------------------------------------


@pytest.mark.django_db
def test_failed_gating_quiz_leaves_the_next_item_unreachable_by_url(
    gated_course, gated_learner, client
):
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    response = client.get(_gated_item_url(3))

    # Assert
    assert response.url == _gated_item_url(2)


@pytest.mark.django_db
def test_a_refused_item_records_no_topic_progress(gated_course, gated_learner, client):
    """The visit used to create the row that flipped the TOC entry to In progress."""
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    client.get(_gated_item_url(3))

    # Assert
    assert not TopicProgress.objects.filter(
        course_progress=course_progress_record(gated_course["course"], gated_learner),
        collection_item=collection_item_for(
            gated_course["course"], gated_course["topic_after"]
        ),
    ).exists()


@pytest.mark.django_db
def test_a_refused_item_does_not_become_the_resume_target(
    gated_course, gated_learner, client
):
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)
    client.get(_gated_item_url(2))

    # Act
    client.get(_gated_item_url(3))

    # Assert
    progress = course_progress_record(gated_course["course"], gated_learner)
    assert progress.last_accessed_item == collection_item_for(
        gated_course["course"], gated_course["quiz"]
    )


@pytest.mark.django_db
def test_passing_the_gating_quiz_makes_the_next_item_reachable(
    gated_course, gated_learner, client
):
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=True)

    # Act
    response = client.get(_gated_item_url(3))

    # Assert
    assert response.status_code == 200


# --- the guard must not over-block --------------------------------------------


@pytest.mark.django_db
def test_the_first_item_is_always_reachable(gated_course, gated_learner, client):
    """A learner with no progress at all still has somewhere to start."""
    # Act
    response = client.get(_gated_item_url(1))

    # Assert
    assert response.status_code == 200


@pytest.mark.django_db
def test_a_failed_quiz_item_stays_reachable_so_it_can_be_retried(
    gated_course, gated_learner, client
):
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    response = client.get(_gated_item_url(2))

    # Assert
    assert response.status_code == 200


@pytest.mark.django_db
def test_work_already_completed_survives_a_later_failed_re_sit(
    gated_course, gated_learner, client
):
    """Failing a re-sit withholds what comes next; it does not revoke what is done."""
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=True)
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_after"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    response = client.get(_gated_item_url(3))

    # Assert
    assert response.status_code == 200


@pytest.mark.django_db
def test_marking_a_topic_complete_unlocks_the_next_item(
    gated_course, gated_learner, client
):
    """The topic page's Next button is a mark-complete POST, so the ordinary way
    forward has to keep working."""
    # Arrange
    client.post(_gated_item_url(1), {"mark_complete": ""})

    # Act
    response = client.get(_gated_item_url(2))

    # Assert
    assert response.status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("index", "expected_status"), [(1, 200), (2, 200), (3, 302), (4, 302)]
)
def test_url_reachability_matches_the_locked_state_in_the_index(
    gated_course, gated_learner, client, index, expected_status
):
    """The bug was a disagreement between the two, so the agreement is the fix."""
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    response = client.get(_gated_item_url(index))

    # Assert
    assert response.status_code == expected_status


@pytest.mark.django_db
def test_resuming_to_a_now_locked_item_lands_on_the_reached_item(
    gated_course, gated_learner, client
):
    """A learner who roamed freely before the guard existed has a stale resume
    pointer, and must not be bounced between the redirector and the guard."""
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)
    stale_pointer = course_progress_record(gated_course["course"], gated_learner)
    stale_pointer.last_accessed_item = collection_item_for(
        gated_course["course"], gated_course["topic_after"]
    )
    stale_pointer.save(update_fields=["last_accessed_item"])

    # Act
    response = client.get(
        reverse(
            "learner_interface:course_home", kwargs={"course_slug": GATED_COURSE_SLUG}
        ),
        follow=True,
    )

    # Assert
    assert response.redirect_chain[-1][0] == _gated_item_url(2)


# --- the locked notice ---------------------------------------------------------


def _toast_regions_text(response) -> str:
    document = lxml.html.fromstring(response.content)
    return " ".join(
        document.xpath(f"string(//*[@id='toast-region-{region}'])")
        for region in ("polite", "assertive")
    )


@pytest.mark.django_db
def test_a_locked_topic_lands_on_the_reached_item_with_a_notice_naming_both(
    gated_course, gated_learner, client
):
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    response = client.get(_gated_item_url(3), follow=True)

    # Assert
    notice = lxml.html.fromstring(response.content).xpath(
        "//*[@data-testid='locked-item-notice']"
    )
    assert response.redirect_chain[-1][0] == _gated_item_url(2)
    assert len(notice) == 1
    text = " ".join(notice[0].text_content().split())
    assert "After is locked." in text
    assert "Finish the items before it first. You're on Gating quiz." in text


@pytest.mark.django_db
def test_the_locked_notice_is_not_also_a_toast(gated_course, gated_learner, client):
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    response = client.get(_gated_item_url(3), follow=True)

    # Assert
    assert "is locked" not in _toast_regions_text(response)


@pytest.mark.django_db
def test_an_htmx_request_to_the_target_shows_the_locked_notice_and_no_toast(
    gated_course, gated_learner, client
):
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)
    client.get(_gated_item_url(3))

    # Act
    response = client.get(_gated_item_url(2), HTTP_HX_REQUEST="true")

    # Assert
    body = response.content.decode()
    assert body.count('data-testid="locked-item-notice"') == 1
    assert "hx-swap-oob" not in body


@pytest.mark.django_db
def test_a_queued_locked_message_shows_as_a_notice_on_the_next_full_page(
    gated_course, gated_learner, client
):
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)
    client.get(_gated_item_url(4))

    # Act
    response = client.get(_gated_item_url(2))

    # Assert
    assert b'data-testid="locked-item-notice"' in response.content
    assert b"Closing quiz is locked." in response.content


@pytest.mark.django_db
def test_a_locked_item_title_renders_escaped_in_the_notice(
    gated_course, gated_learner, client
):
    # Arrange
    gated_course["topic_after"].title = "<script>alert(1)</script>"
    gated_course["topic_after"].save(update_fields=["title"])
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    response = client.get(_gated_item_url(3), follow=True)

    # Assert
    assert b"<script>alert(1)</script>" not in response.content
    assert b"&lt;script&gt;alert(1)&lt;/script&gt; is locked." in response.content


@pytest.mark.django_db
def test_the_course_detail_fallback_queues_no_notice(
    gated_course, gated_learner, client
):
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    with patch("freedom_ls.learner_interface.views.reached_entry", return_value=None):
        response = client.get(_gated_item_url(3), follow=True)

    # Assert
    assert response.redirect_chain[-1][0] == reverse(
        "learner_interface:course_detail", kwargs={"course_slug": GATED_COURSE_SLUG}
    )
    assert b"locked-item-notice" not in response.content


def _cap_gating_quiz(gated_course: dict, max_attempts: int) -> None:
    gated_course["quiz"].max_attempts = max_attempts
    gated_course["quiz"].save(update_fields=["max_attempts"])


@pytest.mark.django_db
def test_a_quiz_failed_with_no_attempts_left_is_marked_out_of_attempts(
    gated_course, gated_learner
):
    # Arrange
    _cap_gating_quiz(gated_course, 1)
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    children = get_course_index(
        user=gated_learner, course=gated_course["course"], can_access_content=True
    )

    # Assert
    assert (children[1]["status"], children[1]["out_of_attempts"]) == ("FAILED", True)


@pytest.mark.django_db
def test_a_quiz_failed_with_attempts_left_is_not_out_of_attempts(
    gated_course, gated_learner
):
    # Arrange
    _cap_gating_quiz(gated_course, 2)
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    children = get_course_index(
        user=gated_learner, course=gated_course["course"], can_access_content=True
    )

    # Assert
    assert (children[1]["status"], children[1]["out_of_attempts"]) == ("FAILED", False)


@pytest.mark.django_db
def test_a_locked_item_behind_a_quiz_with_no_attempts_left_goes_to_course_detail(
    gated_course, gated_learner, client
):
    # Arrange
    _cap_gating_quiz(gated_course, 1)
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    response = client.get(_gated_item_url(3), follow=True)

    # Assert
    assert response.redirect_chain[-1][0] == reverse(
        "learner_interface:course_detail", kwargs={"course_slug": GATED_COURSE_SLUG}
    )
    assert b"locked-item-notice" not in response.content


# --- the form runner ----------------------------------------------------------


@pytest.mark.django_db
def test_a_locked_form_cannot_be_started(gated_course, gated_learner, client):
    """form_start mints the attempt, so it is the door that flips a locked quiz
    to In progress."""
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": GATED_COURSE_SLUG, "index": 4},
        )
    )

    # Assert
    assert not CourseFormAttempt.objects.filter(
        course_progress=course_progress_record(gated_course["course"], gated_learner),
        collection_item=collection_item_for(
            gated_course["course"], gated_course["form_four"]
        ),
    ).exists()


@pytest.mark.django_db
def test_a_locked_form_page_saves_no_answers(gated_course, gated_learner, client):
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    client.post(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={"course_slug": GATED_COURSE_SLUG, "index": 4, "page_number": 1},
        ),
        {f"question_{gated_course['closing_question'].id}": "1"},
    )

    # Assert
    assert not QuestionAnswer.objects.filter(
        question=gated_course["closing_question"]
    ).exists()


@pytest.mark.django_db
def test_the_results_of_a_failed_attempt_stay_readable(
    gated_course, gated_learner, client
):
    """A learner may always read the score of a sitting they actually made."""
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    # Act
    response = client.get(
        reverse(
            "learner_interface:course_form_complete",
            kwargs={"course_slug": GATED_COURSE_SLUG, "index": 2},
        )
    )

    # Assert
    assert response.status_code == 200


# --- the form runner enforces course access too --------------------------------


@pytest.fixture
def outsider(mock_site_context, gated_course, client):
    """Signed in, but never registered for the course."""
    user = UserFactory()
    client.force_login(user)
    return user


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("url_name", "kwargs"),
    [
        ("form_start", {"course_slug": GATED_COURSE_SLUG, "index": 2}),
        (
            "form_fill_page",
            {"course_slug": GATED_COURSE_SLUG, "index": 2, "page_number": 1},
        ),
        ("course_form_complete", {"course_slug": GATED_COURSE_SLUG, "index": 2}),
    ],
)
def test_an_unregistered_learner_is_turned_away_from_the_form_runner(
    gated_course, outsider, client, url_name, kwargs
):
    """The TOC hides these links, and until now the URLs were unguarded."""
    # Act
    response = client.get(reverse(f"learner_interface:{url_name}", kwargs=kwargs))

    # Assert
    assert response.url == reverse(
        "learner_interface:course_detail", kwargs={"course_slug": GATED_COURSE_SLUG}
    )


@pytest.mark.django_db
def test_an_unregistered_learner_cannot_submit_and_exit(gated_course, outsider, client):
    # Act
    response = client.post(
        reverse(
            "learner_interface:form_submit_and_exit",
            kwargs={"course_slug": GATED_COURSE_SLUG, "index": 2},
        )
    )

    # Assert
    assert response.url == reverse(
        "learner_interface:course_detail", kwargs={"course_slug": GATED_COURSE_SLUG}
    )


@pytest.mark.django_db
def test_an_unregistered_learner_cannot_save_and_exit(gated_course, outsider, client):
    # Act
    response = client.post(
        reverse(
            "learner_interface:form_save_and_exit",
            kwargs={"course_slug": GATED_COURSE_SLUG, "index": 2},
        )
    )

    # Assert
    assert response.url == reverse(
        "learner_interface:course_detail", kwargs={"course_slug": GATED_COURSE_SLUG}
    )


@pytest.mark.django_db
def test_an_unregistered_learner_starting_a_form_creates_no_attempt(
    gated_course, outsider, client
):
    # Act
    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": GATED_COURSE_SLUG, "index": 2},
        )
    )

    # Assert
    assert not CourseFormAttempt.objects.filter(
        form_progress__form=gated_course["quiz"],
        course_progress__learner__user=outsider,
    ).exists()


@pytest.mark.django_db
def test_an_unregistered_learner_is_404d_by_a_hidden_course(
    gated_course, outsider, client
):
    """Hidden courses must not leak their existence through a 302-vs-404 split."""
    # Arrange
    course = gated_course["course"]
    course.visibility = CourseVisibility.HIDDEN
    course.save()

    # Act
    response = client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": GATED_COURSE_SLUG, "index": 2},
        )
    )

    # Assert
    assert response.status_code == 404


@pytest.mark.django_db
def test_a_registered_learner_still_reaches_the_form_runner(
    gated_course, gated_learner, client
):
    """The access gate must not turn away the learners it is there to admit."""
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])

    # Act
    response = client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": GATED_COURSE_SLUG, "index": 2},
        )
    )

    # Assert
    assert response.status_code == 302
    assert "fill_form" in response.url


# --- the same lock, one level down ---------------------------------------------

PARTED_COURSE_SLUG = "parted-course"


@pytest.fixture
def parted_course(mock_site_context) -> dict:
    """topic (1) -> quiz (2, pass 80) -> part "Core Concepts" [topic (3), topic (4)].

    The shape the second reproduction came from: the whole part reads Locked in
    the index, and the bug was that the items inside it stayed reachable by URL.
    """
    course = CourseFactory(title="Parted Course", slug=PARTED_COURSE_SLUG)
    topic_intro = TopicFactory(title="Opening", slug="opening", content="opening")
    quiz = FormFactory(
        title="Gating quiz",
        slug="parted-gating-quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=80,
    )
    part = CoursePartFactory(title="Core Concepts", slug="core-concepts")
    inside_first = TopicFactory(title="2.1", slug="two-one", content="two one")
    inside_second = TopicFactory(title="2.2", slug="two-two", content="two two")

    course.items.create(child=topic_intro, order=0)
    course.items.create(child=quiz, order=1)
    course.items.create(child=part, order=2)
    part.items.create(child=inside_first, order=0)
    part.items.create(child=inside_second, order=1)

    page = FormPageFactory(form=quiz, order=0)
    question = FormQuestionFactory(form_page=page, type="checkboxes", order=0)
    right = QuestionOptionFactory(question=question, correct=True, order=0)
    wrong = QuestionOptionFactory(question=question, correct=False, order=1)

    return {
        "course": course,
        "topic_intro": topic_intro,
        "quiz": quiz,
        "quiz_right_option": right,
        "quiz_wrong_option": wrong,
        "inside_first": inside_first,
        "inside_second": inside_second,
    }


@pytest.fixture
def parted_learner(mock_site_context, parted_course, client):
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=parted_course["course"])
    client.force_login(user)
    return user


@pytest.mark.django_db
def test_an_item_inside_a_locked_part_is_unreachable_by_url(
    parted_course, parted_learner, client
):
    # Arrange
    _complete_topic(
        parted_course["course"], parted_learner, parted_course["topic_intro"]
    )
    _sit_gating_quiz(parted_learner, parted_course, correct=False)

    # Act
    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": PARTED_COURSE_SLUG, "index": 3},
        )
    )

    # Assert
    assert response.status_code == 302
    assert response.url == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": PARTED_COURSE_SLUG, "index": 2},
    )
    assert not TopicProgress.objects.filter(
        course_progress=course_progress_record(parted_course["course"], parted_learner),
        collection_item=collection_item_for(
            parted_course["course"], parted_course["inside_first"]
        ),
    ).exists()


NEAR_MISS_COURSE_SLUG = "near-miss-course"


@pytest.fixture
def near_miss_course(mock_site_context, client) -> dict:
    """topic (1) -> quiz (2, pass 90) -> topic (3), with the quiz sat at 85%.

    A score that clears a fixed 80% threshold but not the quiz's own pass mark is
    what pulls the start page's buttons and the gate apart.
    """
    course = CourseFactory(title="Near Miss", slug=NEAR_MISS_COURSE_SLUG)
    topic_intro = TopicFactory(title="Opening", slug="near-opening", content="opening")
    quiz = FormFactory(
        title="Strict quiz",
        slug="strict-quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=90,
    )
    topic_after = TopicFactory(title="Closing", slug="near-closing", content="closing")
    course.items.create(child=topic_intro, order=0)
    course.items.create(child=quiz, order=1)
    course.items.create(child=topic_after, order=2)

    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    client.force_login(user)

    _complete_topic(course, user, topic_intro)
    form_attempt(
        course,
        user,
        quiz,
        completed_time=timezone.now(),
        scores={"score": 17, "max_score": 20},
    )

    return {"course": course, "quiz": quiz, "topic_after": topic_after, "user": user}


def _near_miss_item_url(index: int) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": NEAR_MISS_COURSE_SLUG, "index": index},
    )


@pytest.mark.django_db
def test_a_failed_quiz_start_page_offers_a_retry_and_no_way_forward(
    near_miss_course, client
):
    """The start page's buttons are drawn from the same verdict as the gate.

    The quiz's own page is where a learner lands after failing, so a Next button
    here would send them at an item the gate then turns them away from.
    """
    # Act
    response = client.get(_near_miss_item_url(2))

    # Assert
    content = response.content.decode()
    assert 'data-testid="try-again-button"' in content
    assert 'data-testid="next-button"' not in content
    assert f'href="{_near_miss_item_url(3)}"' not in content


@pytest.mark.django_db
def test_the_item_after_a_near_miss_quiz_is_locked(near_miss_course, client):
    """The gate's half of the same verdict, so the two are pinned together."""
    # Act
    response = client.get(_near_miss_item_url(3))

    # Assert
    assert response.status_code == 302
    assert response.url == _near_miss_item_url(2)


@pytest.mark.django_db
def test_a_passed_quiz_start_page_leads_on_to_the_next_item(
    gated_course, gated_learner, client
):
    """The other half of the same verdict: an 80% pass mark met at 100% moves on."""
    # Arrange
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=True)

    # Act
    response = client.get(_gated_item_url(2))

    # Assert
    content = response.content.decode()
    assert 'data-testid="next-button"' in content
    assert 'data-testid="try-again-button"' not in content


# The course outline and the stored percentage agree on what a placement's status is.
#
# Two read paths used to answer "is this form placement done" from different
# sittings: the outline read the latest *started* attempt, while the percentage and
# the finish page read the latest *completed* one. A learner who passed a quiz and
# then began a retry they never finished put an open attempt at the head of the
# outline's ordering, so the outline called the placement unfinished -- and, because
# the outline is what the player gates on, re-locked the rest of a course they had
# already unlocked -- while the percentage beside it still counted it done.


RETRY_COURSE_SLUG = "retry-course"


@pytest.fixture
def retry_course(mock_site_context) -> dict:
    """topic_intro (1) -> quiz (2, pass 80) -> topic_after (3)."""
    course = CourseFactory(title="Retry Course", slug=RETRY_COURSE_SLUG)
    topic_intro = TopicFactory(title="Intro", slug="retry-intro", content="intro")
    quiz = FormFactory(
        title="Retry quiz",
        slug="retry-quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=80,
    )
    topic_after = TopicFactory(title="After", slug="retry-after", content="after")
    course.items.create(child=topic_intro, order=0)
    course.items.create(child=quiz, order=1)
    course.items.create(child=topic_after, order=2)

    page = FormPageFactory(form=quiz, order=0)
    question = FormQuestionFactory(form_page=page, type="checkboxes", order=0)
    right = QuestionOptionFactory(question=question, correct=True, order=0)
    wrong = QuestionOptionFactory(question=question, correct=False, order=1)

    return {
        "course": course,
        "topic_intro": topic_intro,
        "quiz": quiz,
        "right": right,
        "wrong": wrong,
        "topic_after": topic_after,
    }


@pytest.fixture
def retry_learner(mock_site_context, retry_course, client):
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=retry_course["course"])
    client.force_login(user)
    return user


def _sit_retry_quiz(user, retry_course: dict, *, correct: bool) -> None:
    """One completed sitting of the quiz, scored by the real marker."""
    option = retry_course["right" if correct else "wrong"]
    attempt = form_attempt(retry_course["course"], user, retry_course["quiz"])
    answer = QuestionAnswerFactory(form_progress=attempt, question=option.question)
    answer.selected_options.add(option)
    attempt.complete()


def _begin_retry(user, retry_course: dict) -> None:
    """A fresh sitting the learner walks away from without finishing."""
    form_attempt(retry_course["course"], user, retry_course["quiz"])


def _statuses(user, retry_course: dict) -> list[str]:
    return [
        child["status"]
        for child in get_course_index(
            user=user, course=retry_course["course"], can_access_content=True
        )
    ]


# --- the reported bug ---------------------------------------------------------


@pytest.mark.django_db
def test_an_abandoned_retry_leaves_a_passed_quiz_complete_in_the_outline(
    retry_course, retry_learner
):
    # Arrange
    topic_completion(
        retry_course["course"],
        retry_learner,
        retry_course["topic_intro"],
        complete_time=timezone.now(),
    )
    _sit_retry_quiz(retry_learner, retry_course, correct=True)

    # Act
    _begin_retry(retry_learner, retry_course)

    # Assert
    assert _statuses(retry_learner, retry_course) == ["COMPLETE", "COMPLETE", "READY"]


@pytest.mark.django_db
def test_an_abandoned_retry_does_not_relock_the_item_after_a_passed_quiz(
    retry_course, retry_learner, client
):
    """The outline is what the player gates on, so a re-lock is a real lockout."""
    # Arrange
    topic_completion(
        retry_course["course"],
        retry_learner,
        retry_course["topic_intro"],
        complete_time=timezone.now(),
    )
    _sit_retry_quiz(retry_learner, retry_course, correct=True)
    _begin_retry(retry_learner, retry_course)

    # Act
    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": RETRY_COURSE_SLUG, "index": 3},
        )
    )

    # Assert
    assert response.status_code == 200


@pytest.mark.django_db
def test_the_outline_and_the_finish_page_agree_about_a_passed_quiz(
    retry_course, retry_learner
):
    # Arrange
    topic_completion(
        retry_course["course"],
        retry_learner,
        retry_course["topic_intro"],
        complete_time=timezone.now(),
    )
    _sit_retry_quiz(retry_learner, retry_course, correct=True)
    _begin_retry(retry_learner, retry_course)
    record = course_progress_record(retry_course["course"], retry_learner)
    record.refresh_from_db()

    # Act
    still_to_do = outstanding_items(record, retry_course["course"])

    # Assert
    quiz_status = _statuses(retry_learner, retry_course)[1]
    assert quiz_status == "COMPLETE"
    assert [entry.content for entry in still_to_do] == [retry_course["topic_after"]]
    assert record.progress_percentage == 67


# --- the statuses this must not change ----------------------------------------


@pytest.mark.django_db
def test_a_first_sitting_still_in_flight_reads_in_progress(retry_course, retry_learner):
    # Arrange / Act
    _begin_retry(retry_learner, retry_course)

    # Assert
    assert _statuses(retry_learner, retry_course)[1:] == ["IN_PROGRESS", "BLOCKED"]


@pytest.mark.django_db
def test_a_failed_sitting_still_reads_failed(retry_course, retry_learner):
    # Arrange / Act
    _sit_retry_quiz(retry_learner, retry_course, correct=False)

    # Assert
    assert _statuses(retry_learner, retry_course)[1:] == ["FAILED", "BLOCKED"]


@pytest.mark.django_db
def test_a_retry_of_a_failed_quiz_still_reads_in_progress(retry_course, retry_learner):
    # Arrange
    _sit_retry_quiz(retry_learner, retry_course, correct=False)

    # Act
    _begin_retry(retry_learner, retry_course)

    # Assert
    assert _statuses(retry_learner, retry_course)[1:] == ["IN_PROGRESS", "BLOCKED"]


@pytest.mark.django_db
def test_a_pass_after_a_fail_still_reads_complete(retry_course, retry_learner):
    # Arrange
    _sit_retry_quiz(retry_learner, retry_course, correct=False)

    # Act
    _sit_retry_quiz(retry_learner, retry_course, correct=True)

    # Assert
    assert _statuses(retry_learner, retry_course)[1:] == ["COMPLETE", "READY"]


@pytest.mark.django_db
def test_an_abandoned_retry_of_a_form_with_no_pass_mark_still_reads_complete(
    mock_site_context,
):
    """A survey has no bar to clear, so finishing one is enough however often it is reopened."""
    # Arrange
    course = CourseFactory(title="Survey Course", slug="survey-course")
    survey = FormFactory(title="Survey", slug="survey", quiz_pass_percentage=None)
    topic_after = TopicFactory(title="After", slug="survey-after", content="after")
    course.items.create(child=survey, order=0)
    course.items.create(child=topic_after, order=1)
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    form_attempt(course, user, survey, completed_time=timezone.now())

    # Act
    form_attempt(course, user, survey)

    # Assert
    children = get_course_index(user=user, course=course, can_access_content=True)
    assert [child["status"] for child in children] == ["COMPLETE", "READY"]


# A course is complete when every item in it is, so the finish page must not stamp
# a completion while any topic is unread or any quiz is unpassed -- one never sat as
# much as one sat and failed.


def _finish(client, user, course):
    client.force_login(user)
    return client.get(
        reverse("learner_interface:course_finish", kwargs={"course_slug": course.slug})
    )


@pytest.mark.django_db
def test_finish_page_does_not_complete_a_course_with_a_failed_quiz(
    mock_site_context, client, course_with_scored_quiz, sit_quiz
):
    """A learner who failed the course's quiz is not marked as having completed it."""
    user = UserFactory()
    course, form, question, _right, wrong = course_with_scored_quiz(
        slug="finish-failed"
    )
    progress: CourseProgress = CourseProgressFactory(
        learner__user=user, course=course, completed_time=None
    )
    sit_quiz(progress, form, question, wrong)

    _finish(client, user, course)

    progress.refresh_from_db()
    assert progress.completed_time is None


@pytest.mark.django_db
def test_finish_page_completes_a_course_once_the_quiz_is_passed(
    mock_site_context, client, course_with_scored_quiz, sit_quiz
):
    """Passing the retry lets the finish page record the completion."""
    user = UserFactory()
    course, form, question, right, wrong = course_with_scored_quiz(slug="finish-passed")
    progress: CourseProgress = CourseProgressFactory(
        learner__user=user, course=course, completed_time=None
    )
    sit_quiz(progress, form, question, wrong)
    sit_quiz(progress, form, question, right)

    _finish(client, user, course)

    progress.refresh_from_db()
    assert progress.completed_time is not None


@pytest.mark.django_db
def test_finish_page_completing_a_course_advances_updated_at(
    mock_site_context: Site,
    client: Client,
    course_with_scored_quiz: Callable[..., ScoredQuiz],
    sit_quiz: SitQuiz,
) -> None:
    user = UserFactory()
    course, form, question, right, _wrong = course_with_scored_quiz(
        slug="finish-updated"
    )
    progress: CourseProgress = CourseProgressFactory(
        learner__user=user, course=course, completed_time=None
    )
    sit_quiz(progress, form, question, right)
    past = age_updated_at(progress)

    _finish(client, user, course)

    progress.refresh_from_db()
    assert progress.updated_at > past


@pytest.mark.django_db
def test_finish_page_still_renders_for_a_course_with_a_failed_quiz(
    mock_site_context, client, course_with_scored_quiz, sit_quiz
):
    """Withholding the completion must not take the page away from the learner."""
    user = UserFactory()
    course, form, question, _right, wrong = course_with_scored_quiz(
        slug="finish-renders"
    )
    progress: CourseProgress = CourseProgressFactory(
        learner__user=user, course=course, completed_time=None
    )
    sit_quiz(progress, form, question, wrong)

    response = _finish(client, user, course)

    assert response.status_code == 200


@pytest.mark.django_db
def test_finish_page_names_the_unpassed_quiz_and_links_to_its_retry(
    mock_site_context, client, course_with_scored_quiz, sit_quiz
):
    """A withheld completion has to say what is left, not congratulate the learner."""
    user = UserFactory()
    course, form, question, _right, wrong = course_with_scored_quiz(slug="finish-names")
    progress: CourseProgress = CourseProgressFactory(
        learner__user=user, course=course, completed_time=None
    )
    sit_quiz(progress, form, question, wrong)

    content = _finish(client, user, course).content.decode()

    assert "Congratulations" not in content
    assert "finish the item below" in content  # one item, so no "items"
    assert form.title in content
    assert "Retry quiz" in content
    assert (
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
        in content
    )


@pytest.mark.django_db
def test_finish_page_congratulates_once_the_quiz_is_passed(
    mock_site_context, client, course_with_scored_quiz, sit_quiz
):
    """Passing the retry earns the completion copy and the completion date."""
    user = UserFactory()
    course, form, question, right, wrong = course_with_scored_quiz(
        slug="finish-congratulates"
    )
    progress: CourseProgress = CourseProgressFactory(
        learner__user=user, course=course, completed_time=None
    )
    sit_quiz(progress, form, question, wrong)
    sit_quiz(progress, form, question, right)

    content = _finish(client, user, course).content.decode()

    assert "Congratulations" in content
    assert 'data-testid="outstanding-items"' not in content
    assert "Completed:" in content


@pytest.mark.django_db
def test_finish_page_does_not_complete_a_course_with_a_never_sat_quiz(
    mock_site_context, client, course_with_scored_quiz
):
    """A quiz the learner never opened withholds the completion as firmly as one they failed."""
    user = UserFactory()
    course, _form, _question, _right, _wrong = course_with_scored_quiz(
        slug="finish-never-sat"
    )
    progress: CourseProgress = CourseProgressFactory(
        learner__user=user, course=course, completed_time=None
    )

    _finish(client, user, course)

    progress.refresh_from_db()
    assert progress.completed_time is None


@pytest.mark.django_db
def test_finish_page_does_not_complete_a_course_with_an_unread_topic(
    mock_site_context, client
):
    """Completion counts every item, not only the quizzes."""
    user = UserFactory()
    course = CourseFactory(title="Unread", slug="finish-unread-topic")
    topic = TopicFactory(title="Key Ideas", slug="finish-key-ideas", content="x")
    course.items.create(child=topic, order=0)
    progress: CourseProgress = CourseProgressFactory(
        learner__user=user, course=course, completed_time=None
    )

    _finish(client, user, course)

    progress.refresh_from_db()
    assert progress.completed_time is None


@pytest.mark.django_db
def test_finish_page_names_a_never_sat_quiz_and_offers_to_start_it(
    mock_site_context, client, course_with_scored_quiz
):
    """A quiz never sat is offered as a start, not as a retry of nothing.

    It is offered through the read-only start screen rather than form_start,
    which mints an attempt on GET -- see the test below.
    """
    user = UserFactory()
    course, form, _question, _right, _wrong = course_with_scored_quiz(
        slug="finish-start-quiz"
    )
    CourseProgressFactory(learner__user=user, course=course, completed_time=None)

    content = _finish(client, user, course).content.decode()

    assert "Congratulations" not in content
    assert form.title in content
    assert "Start quiz" in content
    assert "Retry quiz" not in content
    assert (
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
        in content
    )


@pytest.mark.django_db
def test_the_offer_to_start_a_quiz_does_not_go_through_a_writing_view(
    mock_site_context, client, course_with_scored_quiz
):
    """Following the offer must not sit the quiz on the learner's behalf.

    form_start mints a FormProgress and a CourseFormAttempt on GET, so
    offering it for a quiz never sat would let merely following the link and
    backing out leave an empty attempt behind -- which a submit-on-exit form
    later finalises into a zero-score sitting the learner never took.
    """
    user = UserFactory()
    course, form, _question, _right, _wrong = course_with_scored_quiz(
        slug="finish-start-quiz-no-write"
    )
    CourseProgressFactory(learner__user=user, course=course, completed_time=None)

    response = _finish(client, user, course)
    offered = response.context["outstanding_items"][0].url
    client.get(offered)

    assert not FormProgress.objects.filter(form=form).exists()
    assert not CourseFormAttempt.objects.exists()


@pytest.mark.django_db
def test_finish_page_names_an_unread_topic_and_links_to_it(mock_site_context, client):
    """An outstanding topic is named and linked, the same as an outstanding quiz."""
    user = UserFactory()
    course = CourseFactory(title="Unread", slug="finish-names-topic")
    topic = TopicFactory(title="Going Deeper", slug="finish-going-deeper", content="x")
    course.items.create(child=topic, order=0)
    CourseProgressFactory(learner__user=user, course=course, completed_time=None)

    content = _finish(client, user, course).content.decode()

    assert "Congratulations" not in content
    assert topic.title in content
    assert (
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
        in content
    )


@pytest.mark.django_db
def test_finish_page_offers_to_start_an_unfinished_survey(mock_site_context, client):
    """A form with no pass mark is started, not retried and not "passed"."""
    from freedom_ls.learner_interface.tests.helpers import (
        course_with_single_question_form,
    )

    user = UserFactory()
    course = course_with_single_question_form("Survey", "finish-survey")
    CourseProgressFactory(learner__user=user, course=course, completed_time=None)

    content = _finish(client, user, course).content.decode()

    assert "Congratulations" not in content
    assert "Start form" in content
    assert "Start quiz" not in content


# The player's writes land in the resolved course progress record, and only there.
#
# A learner can hold two registrations for one course, and therefore two records.
# Everything the player writes -- the resume pointer, topic completions, form
# attempts -- has to land in the one the registration order resolves to, and must
# leave the other alone.


BACKEND_PATH = (
    "freedom_ls.learner_interface.tests.views.test_course_player"
    ".ContentWithoutRegistrationBackend"
)


class ContentWithoutRegistrationBackend(FreeOnlyCourseAccessBackend):
    """A downstream-shaped backend that opens content to everyone.

    Core FLS cannot produce a learner with content access and no registration --
    every ``can_access_content=True`` branch is gated on one -- so the read-only
    degradation can only be exercised through a backend like this.
    """

    def get_access(self, *, user, course) -> CourseAccessDecision:
        return CourseAccessDecision(
            cta_label=None,
            cta_url=None,
            can_self_register=False,
            can_access_content=True,
        )


def _item_url(course: Course, index: int) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": index},
    )


def _mark_complete(client, course: Course, index: int) -> None:
    """Complete the item at `index`, which is what unlocks the one after it."""
    client.post(_item_url(course, index), {"mark_complete": "1"})


def _course_with_titled_topics(*titles: str) -> Course:
    course: Course = CourseFactory()
    for order, title in enumerate(titles):
        topic = TopicFactory(title=title)
        ContentCollectionItemFactory(
            collection_object=course, child_object=topic, order=order
        )
    return course


# ---------------------------------------------------------------------------
# Degradation: content access without a registration
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_player_renders_for_a_learner_with_no_registration(
    mock_site_context, client
):
    """A backend may open content to an unregistered learner; the player must cope."""
    course = _course_with_titled_topics("Only Topic")
    user = UserFactory()
    client.force_login(user)

    with override_settings(COURSE_ACCESS_BACKEND=BACKEND_PATH):
        get_course_access_backend.cache_clear()
        response = client.get(_item_url(course, 1))

    assert response.status_code == 200


@pytest.mark.django_db
def test_no_progress_is_written_for_a_learner_with_no_registration(
    mock_site_context, client
):
    """Nothing grants the course, so nothing may be recorded against it."""
    course = _course_with_titled_topics("Only Topic")
    user = UserFactory()
    client.force_login(user)

    with override_settings(COURSE_ACCESS_BACKEND=BACKEND_PATH):
        get_course_access_backend.cache_clear()
        client.get(_item_url(course, 1))

    assert not CourseProgress.objects.exists()
    assert not TopicProgress.objects.exists()


@pytest.mark.django_db
def test_the_player_reports_that_progress_cannot_be_recorded(mock_site_context, client):
    """The templates hide the completion control off this flag."""
    course = _course_with_titled_topics("Only Topic")
    user = UserFactory()
    client.force_login(user)

    with override_settings(COURSE_ACCESS_BACKEND=BACKEND_PATH):
        get_course_access_backend.cache_clear()
        response = client.get(_item_url(course, 1))

    assert response.context["can_record_progress"] is False


@pytest.mark.django_db
def test_marking_complete_without_a_registration_is_a_404(mock_site_context, client):
    """There is nowhere to record the completion, so the POST must not succeed."""
    course = _course_with_titled_topics("Only Topic")
    user = UserFactory()
    client.force_login(user)

    with override_settings(COURSE_ACCESS_BACKEND=BACKEND_PATH):
        get_course_access_backend.cache_clear()
        response = client.post(_item_url(course, 1), {"mark_complete": "1"})

    assert response.status_code == 404


@pytest.mark.django_db
def test_a_registered_learner_can_record_progress(mock_site_context, client):
    """The same flag is True on the ordinary path, so the control is offered."""
    course = _course_with_titled_topics("Only Topic")
    user = UserFactory()
    course_progress_record(course, user)
    client.force_login(user)

    response = client.get(_item_url(course, 1))

    assert response.context["can_record_progress"] is True


# ---------------------------------------------------------------------------
# The resume pointer and the started_at stamp
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_resume_pointer_records_the_collection_item(mock_site_context, client):
    """The pointer names a position in the course, not the content it resolves to."""
    course = _course_with_titled_topics("First", "Second")
    user = UserFactory()
    record = course_progress_record(course, user)
    client.force_login(user)
    _mark_complete(client, course, 1)

    client.get(_item_url(course, 2))

    record.refresh_from_db()
    assert record.last_accessed_item == course.viewable_collection_items()[1]


@pytest.mark.django_db
def test_a_topic_placed_twice_resumes_to_the_position_visited(
    mock_site_context, client
):
    """Two placements of one topic are two positions, and resume must tell them apart."""
    course: Course = CourseFactory()
    topic = TopicFactory(title="Repeated Topic")
    filler = TopicFactory(title="Filler")
    ContentCollectionItemFactory(collection_object=course, child_object=topic, order=0)
    ContentCollectionItemFactory(collection_object=course, child_object=filler, order=1)
    second_placement = ContentCollectionItemFactory(
        collection_object=course, child_object=topic, order=2
    )
    user = UserFactory()
    record = course_progress_record(course, user)
    client.force_login(user)
    _mark_complete(client, course, 1)
    _mark_complete(client, course, 2)

    client.get(_item_url(course, 3))

    record.refresh_from_db()
    assert record.last_accessed_item == second_placement


@pytest.mark.django_db
def test_started_at_is_stamped_on_first_content_access(mock_site_context, client):
    """Registration mints the record; opening the content is what starts it."""
    course = _course_with_titled_topics("Only Topic")
    user = UserFactory()
    record = course_progress_record(course, user)
    assert record.started_at is None
    client.force_login(user)

    client.get(_item_url(course, 1))

    record.refresh_from_db()
    assert record.started_at is not None


@pytest.mark.django_db
def test_a_visit_advances_updated_at(mock_site_context: Site, client: Client) -> None:
    course = _course_with_titled_topics("Only Topic")
    user = UserFactory()
    record = course_progress_record(course, user)
    past = age_updated_at(record)
    client.force_login(user)

    client.get(_item_url(course, 1))

    record.refresh_from_db()
    assert record.updated_at > past


@pytest.mark.django_db
def test_started_at_is_not_re_stamped_on_a_later_visit(mock_site_context, client):
    """ "Started" is the first visit, so a second visit must leave it alone."""
    course = _course_with_titled_topics("First", "Second")
    user = UserFactory()
    record = course_progress_record(course, user)
    client.force_login(user)
    client.get(_item_url(course, 1))
    record.refresh_from_db()
    first_stamp = record.started_at

    client.get(_item_url(course, 2))

    record.refresh_from_db()
    assert record.started_at == first_stamp


@pytest.mark.django_db
def test_a_percentage_recalculation_does_not_bump_last_accessed_time(
    mock_site_context, client
):
    """last_accessed_time is the player's to write; a background write is not a visit."""
    course = _course_with_titled_topics("Only Topic")
    user = UserFactory()
    record = course_progress_record(course, user)
    client.force_login(user)
    client.get(_item_url(course, 1))
    record.refresh_from_db()
    visited_at = record.last_accessed_time

    record.progress_percentage = 50
    record.save(update_fields=["progress_percentage"])

    record.refresh_from_db()
    assert record.last_accessed_time == visited_at


# ---------------------------------------------------------------------------
# One learner, two grants
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_completing_an_item_moves_only_the_resolved_records_percentage(
    mock_site_context, client
):
    """The cohort registration wins, so only the cohort record's percentage moves."""
    course = _course_with_titled_topics("Only Topic")
    user, cohort_record, individual_record = learner_with_two_grants(course)
    client.force_login(user)

    client.post(_item_url(course, 1), {"mark_complete": "1"})

    cohort_record.refresh_from_db()
    individual_record.refresh_from_db()
    assert cohort_record.progress_percentage == 100
    assert individual_record.progress_percentage == 0


@pytest.mark.django_db
def test_the_unresolved_record_keeps_no_resume_pointer(mock_site_context, client):
    """The individual record is a separate pass; visiting the course is not its visit."""
    course = _course_with_titled_topics("Only Topic")
    user, _cohort_record, individual_record = learner_with_two_grants(course)
    client.force_login(user)

    client.post(_item_url(course, 1), {"mark_complete": "1"})

    individual_record.refresh_from_db()
    assert individual_record.last_accessed_item is None


@pytest.mark.django_db
def test_the_unresolved_record_is_never_started(mock_site_context, client):
    """started_at belongs to the pass the learner actually made."""
    course = _course_with_titled_topics("Only Topic")
    user, _cohort_record, individual_record = learner_with_two_grants(course)
    client.force_login(user)

    client.post(_item_url(course, 1), {"mark_complete": "1"})

    individual_record.refresh_from_db()
    assert individual_record.started_at is None


@pytest.mark.django_db
def test_the_completion_is_recorded_against_the_resolved_record(
    mock_site_context, client
):
    """One TopicProgress row, and it hangs off the cohort record."""
    course = _course_with_titled_topics("Only Topic")
    user, cohort_record, _individual_record = learner_with_two_grants(course)
    client.force_login(user)

    client.post(_item_url(course, 1), {"mark_complete": "1"})

    completions = TopicProgress.objects.filter(complete_time__isnull=False)
    assert [c.course_progress_id for c in completions] == [cohort_record.id]


@pytest.mark.django_db
def test_marking_a_complete_topic_again_keeps_its_first_completion_time(
    mock_site_context, client
):
    course = _course_with_titled_topics("Only Topic")
    user = UserFactory()
    register_user_for_course(course, user)
    first_completion = datetime(2026, 1, 1, 10, 0, tzinfo=UTC)
    completion = topic_completion(
        course, user, course.viewable_items()[0], complete_time=first_completion
    )
    client.force_login(user)

    client.post(_item_url(course, 1), {"mark_complete": "1"})

    completion.refresh_from_db()
    assert completion.complete_time == first_completion


@pytest.mark.django_db
def test_the_finish_page_mints_the_record_a_bare_registration_never_had(
    mock_site_context, client
):
    """Every player entry point self-heals, the finish page included.

    A registration made before course progress records existed has no record
    until the learner opens the course. Reaching the finish page directly --
    a bookmark, or the back button after the completion redirect -- has to
    mint it too, or the page 404s on a registration that plainly grants the
    course.
    """
    course = _course_with_titled_topics("Only Topic")
    user = UserFactory()
    register_user_for_course(course, user)
    CourseProgress.objects.all().delete()
    assert not CourseProgress.objects.exists()
    client.force_login(user)

    response = client.get(
        reverse("learner_interface:course_finish", kwargs={"course_slug": course.slug})
    )

    assert response.status_code == 200
    assert CourseProgress.objects.filter(learner__user=user, course=course).count() == 1


# ---------------------------------------------------------------------------
# One user, two organisations
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_finishing_the_course_in_one_organisation_leaves_the_others_completed_time_and_resume_pointer_untouched(
    mock_site_context, client
):
    """A person studying the same course through two organisations holds two
    Learner rows and therefore two records. Finishing under the registration
    order resolves to must not stamp completed_time or the resume pointer
    onto the other organisation's record -- each organisation's pass is its
    own."""
    course = _course_with_titled_topics("Only Topic")
    user = UserFactory()
    other_registration = LearnerCourseRegistrationFactory(
        learner__user=user,
        course=course,
        learner__organisation=OrganisationFactory(),
    )
    resolved_registration = LearnerCourseRegistrationFactory(
        learner__user=user,
        course=course,
        learner__organisation=OrganisationFactory(),
    )
    other_record = ensure_course_progress_record(
        other_registration.learner, course, other_registration
    )
    ensure_course_progress_record(
        resolved_registration.learner, course, resolved_registration
    )
    client.force_login(user)
    # Stamps last_accessed_item on whichever record the registration order
    # resolves to -- the more recently registered one, per learner_for_course.
    _mark_complete(client, course, 1)

    client.get(
        reverse("learner_interface:course_finish", kwargs={"course_slug": course.slug})
    )

    other_record.refresh_from_db()
    assert other_record.completed_time is None
    assert other_record.last_accessed_item is None


# ---------------------------------------------------------------------------
# Form attempts are scoped to the record and the placement
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_an_open_attempt_under_another_record_is_not_resumed(
    mock_site_context, client, course_with_scored_quiz
):
    """An attempt started under one registration must never be resumed under another."""
    course, form, _question, _right, _wrong = course_with_scored_quiz()
    user, cohort_record, individual_record = learner_with_two_grants(course)
    get_or_create_incomplete(individual_record, collection_item_for(course, form))
    client.force_login(user)

    client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert CourseFormAttempt.objects.filter(course_progress=cohort_record).count() == 1


@pytest.mark.django_db
def test_the_start_screen_ignores_an_attempt_under_another_record(
    mock_site_context, client, course_with_scored_quiz, sit_quiz
):
    """A sitting made under the other registration is not this record's history."""
    course, form, question, right, _wrong = course_with_scored_quiz()
    user, _cohort_record, individual_record = learner_with_two_grants(course)
    sit_quiz(individual_record, form, question, right)
    client.force_login(user)

    response = client.get(_item_url(course, 1))

    assert list(response.context["completed_form_progress"]) == []


@pytest.mark.django_db
def test_two_placements_of_one_form_keep_separate_attempts(
    mock_site_context, client, course_with_scored_quiz, sit_quiz
):
    """Answering a quiz at one position says nothing about the same quiz elsewhere."""
    course, form, question, right, _wrong = course_with_scored_quiz()
    user = UserFactory()
    record = course_progress_record(course, user)
    sit_quiz(record, form, question, right)
    ContentCollectionItemFactory(collection_object=course, child_object=form, order=1)
    client.force_login(user)

    response = client.get(_item_url(course, 2))

    assert list(response.context["completed_form_progress"]) == []


@pytest.mark.django_db
def test_a_completed_attempt_in_another_course_is_not_this_courses_history(
    mock_site_context, client, course_with_scored_quiz, sit_quiz
):
    """The same form placed in two courses is answered separately in each."""
    course, form, question, right, _wrong = course_with_scored_quiz()
    other_course: Course = CourseFactory()
    ContentCollectionItemFactory(
        collection_object=other_course, child_object=form, order=0
    )
    user = UserFactory()
    other_record = course_progress_record(other_course, user)
    course_progress_record(course, user)
    sit_quiz(other_record, form, question, right)
    client.force_login(user)

    response = client.get(_item_url(course, 1))

    assert list(response.context["completed_form_progress"]) == []


# Every learner-facing figure is read off the resolved course progress record.
#
# These read paths fail silently: pointed at the wrong record they render a
# perfectly plausible page at a perfectly plausible percentage. So each test here
# asserts *whose* data reached the page, never that the page loaded.


def _course_with_slugged_topics(
    title: str, slug: str, count: int
) -> tuple[Course, list[Topic]]:
    course: Course = CourseFactory(title=title, slug=slug)
    topics: list[Topic] = []
    for n in range(count):
        topic: Topic = TopicFactory(
            title=f"{title} {n}", slug=f"{slug}-{n}", content="x"
        )
        course.items.create(child=topic, order=n)
        topics.append(topic)
    return course, topics


def _quiz(title: str, slug: str) -> Form:
    """A one-question quiz with a pass mark, so a wrong answer is a real fail."""
    quiz: Form = FormFactory(
        title=title,
        slug=slug,
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=80,
    )
    page = FormPageFactory(form=quiz, order=0)
    question = FormQuestionFactory(form_page=page, type="multiple_choice", order=0)
    QuestionOptionFactory(question=question, text="Right", correct=True, order=0)
    QuestionOptionFactory(question=question, text="Wrong", correct=False, order=1)
    return quiz


# --- get_resume_index ---------------------------------------------------------


@pytest.mark.django_db
def test_resume_index_reads_the_resolved_records_pointer(mock_site_context):
    """Two records, two pointers: the cohort one is the one the learner resumes at."""
    course, topics = _course_with_slugged_topics("Resume", "resume-scoping", 3)
    user, cohort_record, individual_record = learner_with_two_grants(course)
    cohort_record.last_accessed_item = collection_item_for(course, topics[1])
    cohort_record.save(update_fields=["last_accessed_item"])
    individual_record.last_accessed_item = collection_item_for(course, topics[2])
    individual_record.save(update_fields=["last_accessed_item"])

    assert get_resume_index(user, course) == 2


# --- _fetch_player_progress_maps / get_content_status -------------------------


@pytest.mark.django_db
def test_a_topic_placed_twice_shows_independent_status_at_each_position(
    mock_site_context,
):
    """Completing the first placement must not complete the second.

    The progress maps key on the collection item; a topic-keyed map would read
    both positions as COMPLETE off the one completion.
    """
    course: Course = CourseFactory(title="Twice", slug="twice")
    topic = TopicFactory(title="Repeated", slug="repeated", content="x")
    course.items.create(child=topic, order=0)
    course.items.create(child=topic, order=1)
    user: User = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    first_placement, _second_placement = course.viewable_collection_items()
    TopicProgressFactory(
        course_progress=course_progress_record(course, user),
        collection_item=first_placement,
        topic=topic,
        complete_time=timezone.now(),
    )

    children = get_course_index(user=user, course=course, can_access_content=True)

    assert [child["status"] for child in children] == ["COMPLETE", "READY"]


@pytest.mark.django_db
def test_a_topic_placed_twice_inside_a_part_shows_independent_status(
    mock_site_context,
):
    """The same, one level down -- the branch get_content_status recurses into."""
    course: Course = CourseFactory(title="Twice in a part", slug="twice-part")
    part = CoursePartFactory(title="Chapter", slug="twice-chapter")
    topic = TopicFactory(title="Repeated", slug="repeated-nested", content="x")
    course.items.create(child=part, order=0)
    part.items.create(child=topic, order=0)
    part.items.create(child=topic, order=1)
    user: User = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    first_placement, _second_placement = course.viewable_collection_items()
    TopicProgressFactory(
        course_progress=course_progress_record(course, user),
        collection_item=first_placement,
        topic=topic,
        complete_time=timezone.now(),
    )

    children = get_course_index(user=user, course=course, can_access_content=True)

    assert [child["status"] for child in children[0]["children"]] == [
        "COMPLETE",
        "READY",
    ]


@pytest.mark.django_db
def test_the_outline_reads_the_resolved_records_completions(mock_site_context):
    """A completion recorded against the other record leaves the outline untouched."""
    course, topics = _course_with_slugged_topics("Outline", "outline-scoping", 2)
    user, _cohort_record, individual_record = learner_with_two_grants(course)
    TopicProgressFactory(
        course_progress=individual_record,
        collection_item=collection_item_for(course, topics[0]),
        topic=topics[0],
        complete_time=timezone.now(),
    )

    children = get_course_index(user=user, course=course, can_access_content=True)

    assert [child["status"] for child in children] == ["READY", "BLOCKED"]


# --- outstanding_items --------------------------------------------------------


@pytest.mark.django_db
def test_a_quiz_failed_in_another_course_does_not_withhold_this_completion(
    mock_site_context,
):
    """The same quiz can be placed in two courses; only this course's sitting counts."""
    quiz = _quiz("Shared quiz", "shared-quiz")
    this_course: Course = CourseFactory(title="This", slug="this-course")
    this_course.items.create(child=quiz, order=0)
    other_course: Course = CourseFactory(title="Other", slug="other-course")
    other_course.items.create(child=quiz, order=0)
    user: User = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=this_course)
    LearnerCourseRegistrationFactory(learner__user=user, course=other_course)

    form_attempt(
        other_course,
        user,
        quiz,
        completed_time=timezone.now(),
        scores={"score": 0, "max_score": 1},
    )
    form_attempt(
        this_course,
        user,
        quiz,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 1},
    )

    record = course_progress_for(user, this_course)
    assert record is not None
    assert outstanding_items(record, this_course) == []


@pytest.mark.django_db
def test_a_fail_under_the_other_record_does_not_withhold_this_completion(
    mock_site_context,
):
    """One course, two records: only the resolved record's sittings are read."""
    course: Course = CourseFactory(title="Two grants quiz", slug="two-grants-quiz")
    quiz = _quiz("Gate", "gate-quiz")
    course.items.create(child=quiz, order=0)
    _user, cohort_record, individual_record = learner_with_two_grants(course)
    placement = collection_item_for(course, quiz)
    CourseFormAttemptFactory(
        course_progress=individual_record,
        collection_item=placement,
        form=quiz,
        form_progress__completed_time=timezone.now(),
        form_progress__scores={"score": 0, "max_score": 1},
    )
    CourseFormAttemptFactory(
        course_progress=cohort_record,
        collection_item=placement,
        form=quiz,
        form_progress__completed_time=timezone.now(),
        form_progress__scores={"score": 1, "max_score": 1},
    )

    assert outstanding_items(cohort_record, course) == []


@pytest.mark.django_db
def test_passing_one_placement_of_a_twice_placed_quiz_leaves_the_other_unpassed(
    mock_site_context,
):
    """Each placement is sat on its own, so a pass at one position cannot clear
    a fail at the other -- the learner still has that position to get right."""
    course: Course = CourseFactory(title="Twice", slug="twice-placed-quiz")
    quiz = _quiz("Repeated", "repeated-quiz")
    first_placement = course.items.create(child=quiz, order=0)
    second_placement = course.items.create(child=quiz, order=1)
    user: User = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    record = course_progress_record(course, user)

    CourseFormAttemptFactory(
        course_progress=record,
        collection_item=second_placement,
        form=quiz,
        form_progress__completed_time=timezone.now(),
        form_progress__scores={"score": 0, "max_score": 1},
    )
    CourseFormAttemptFactory(
        course_progress=record,
        collection_item=first_placement,
        form=quiz,
        form_progress__completed_time=timezone.now(),
        form_progress__scores={"score": 1, "max_score": 1},
    )

    assert [entry.index for entry in outstanding_items(record, course)] == [2]


@pytest.mark.django_db
def test_a_never_sat_placement_of_a_twice_placed_quiz_is_outstanding(mock_site_context):
    """Passing one placement leaves the other to sit, not to skip.

    The completion this withholds is the one QA caught being stamped at 88%
    with the second placement still reading "Not started".
    """
    course: Course = CourseFactory(title="Twice unsat", slug="twice-placed-unsat")
    quiz = _quiz("Repeated unsat", "repeated-unsat-quiz")
    first_placement = course.items.create(child=quiz, order=0)
    course.items.create(child=quiz, order=1)
    user: User = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    record = course_progress_record(course, user)

    CourseFormAttemptFactory(
        course_progress=record,
        collection_item=first_placement,
        form=quiz,
        form_progress__completed_time=timezone.now(),
        form_progress__scores={"score": 1, "max_score": 1},
    )

    assert [entry.index for entry in outstanding_items(record, course)] == [2]


@pytest.mark.django_db
def test_a_retry_is_only_offered_where_there_is_a_sitting_to_retry(mock_site_context):
    """The two kinds of outstanding quiz are told apart, so the page can word each one."""
    course: Course = CourseFactory(title="Retry flag", slug="retry-flag-course")
    failed = _quiz("Failed", "retry-flag-failed")
    untouched = _quiz("Untouched", "retry-flag-untouched")
    failed_placement = course.items.create(child=failed, order=0)
    course.items.create(child=untouched, order=1)
    user: User = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    record = course_progress_record(course, user)

    CourseFormAttemptFactory(
        course_progress=record,
        collection_item=failed_placement,
        form=failed,
        form_progress__completed_time=timezone.now(),
        form_progress__scores={"score": 0, "max_score": 1},
    )

    assert [
        (entry.index, entry.is_retry) for entry in outstanding_items(record, course)
    ] == [
        (1, True),
        (2, False),
    ]


@pytest.mark.django_db
def test_an_unread_topic_is_outstanding_alongside_the_quizzes(mock_site_context):
    """A course is complete when every item is, so a topic withholds it too."""
    course: Course = CourseFactory(title="Mixed", slug="outstanding-mixed")
    topic: Topic = TopicFactory(
        title="Read me", slug="outstanding-read-me", content="x"
    )
    quiz = _quiz("Gate", "outstanding-gate")
    course.items.create(child=topic, order=0)
    quiz_placement = course.items.create(child=quiz, order=1)
    user: User = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    record = course_progress_record(course, user)

    CourseFormAttemptFactory(
        course_progress=record,
        collection_item=quiz_placement,
        form=quiz,
        form_progress__completed_time=timezone.now(),
        form_progress__scores={"score": 1, "max_score": 1},
    )

    assert [entry.content for entry in outstanding_items(record, course)] == [topic]


# --- the three listings -------------------------------------------------------


@pytest.mark.django_db
def test_completed_courses_follow_the_resolved_record(mock_site_context):
    """A completion on the losing record must not mark the course finished."""
    course, _topics = _course_with_slugged_topics("Listing", "listing-completion", 1)
    user, _cohort_record, individual_record = learner_with_two_grants(course)
    individual_record.completed_time = timezone.now()
    individual_record.save(update_fields=["completed_time"])

    assert get_completed_courses(user) == []


@pytest.mark.django_db
def test_a_course_completed_on_the_resolved_record_is_listed_once(mock_site_context):
    """Two records for one course, one row in the history -- not two."""
    course, _topics = _course_with_slugged_topics("Listing", "listing-once", 1)
    user, cohort_record, _individual_record = learner_with_two_grants(course)
    cohort_record.completed_time = timezone.now()
    cohort_record.save(update_fields=["completed_time"])

    assert get_completed_courses(user) == [course]


@pytest.mark.django_db
def test_current_courses_show_the_resolved_records_percentage(mock_site_context):
    course, _topics = _course_with_slugged_topics("Listing", "listing-current", 1)
    user, cohort_record, individual_record = learner_with_two_grants(course)
    cohort_record.progress_percentage = 40
    cohort_record.save(update_fields=["progress_percentage"])
    individual_record.progress_percentage = 90
    individual_record.save(update_fields=["progress_percentage"])

    current = get_current_courses(user)

    assert [c.progress_percentage for c in current] == [40]


@pytest.mark.django_db
def test_a_course_completed_on_the_losing_record_stays_in_current_courses(
    mock_site_context,
):
    """Still in progress under the registration the learner is studying through."""
    course, _topics = _course_with_slugged_topics("Listing", "listing-still-current", 1)
    user, _cohort_record, individual_record = learner_with_two_grants(course)
    individual_record.completed_time = timezone.now()
    individual_record.save(update_fields=["completed_time"])

    assert get_current_courses(user) == [course]


@pytest.mark.django_db
def test_the_all_courses_listing_shows_the_resolved_records_percentage(
    mock_site_context,
):
    course, _topics = _course_with_slugged_topics("Listing", "listing-all-courses", 1)
    user, cohort_record, individual_record = learner_with_two_grants(course)
    cohort_record.progress_percentage = 25
    cohort_record.save(update_fields=["progress_percentage"])
    individual_record.progress_percentage = 100
    individual_record.completed_time = timezone.now()
    individual_record.save(update_fields=["progress_percentage", "completed_time"])

    entries = [entry for entry in get_course_listing(user) if entry.course == course]

    assert len(entries) == 1
    assert entries[0].progress_percentage == 25
    assert entries[0].status == CourseListingStatus.IN_PROGRESS


# --- _detail_cta_label --------------------------------------------------------


@pytest.mark.django_db
def test_a_registered_learner_who_never_opened_the_course_is_offered_start(
    mock_site_context,
):
    """The record exists from registration, so row-existence cannot mean "started"."""
    course, _topics = _course_with_slugged_topics("CTA", "cta-start", 1)
    user: User = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    record = course_progress_record(course, user)

    assert record.progress_percentage == 0
    assert record.started_at is None
    assert _detail_cta_label(record) == "Start course"


@pytest.mark.django_db
def test_the_cta_reads_the_resolved_records_progress(mock_site_context):
    """Progress on the losing record must not turn Start into Continue."""
    course, _topics = _course_with_slugged_topics("CTA", "cta-continue", 1)
    user, _cohort_record, individual_record = learner_with_two_grants(course)
    individual_record.progress_percentage = 60
    individual_record.save(update_fields=["progress_percentage"])

    assert _detail_cta_label(course_progress_for(user, course)) == "Start course"


# --- the completion page's Started row ----------------------------------------


@pytest.mark.django_db
def test_course_finish_dates_the_start_from_content_access_not_registration(
    mock_site_context,
):
    """The registration is old; the learner began this month. The page says this month.

    ``created_at`` is the registration date, so binding the row to it would
    label the wrong day -- and Django resolves a wrong attribute name to the
    empty string rather than raising, so nothing else catches it.
    """
    course, _topics = _course_with_slugged_topics("Finish", "finish-started", 1)
    user: User = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    record = course_progress_record(course, user)
    registered_at = timezone.now() - timezone.timedelta(days=400)
    CourseProgress.objects.filter(pk=record.pk).update(created_at=registered_at)
    began_at = timezone.now()
    record.started_at = began_at
    record.save(update_fields=["started_at"])

    client = Client()
    client.force_login(user)
    body = client.get(
        reverse("learner_interface:course_finish", kwargs={"course_slug": course.slug})
    ).content.decode()

    summary = re.sub(r"\s+", " ", body)
    started = re.search(r"Started:</span> <span>(.*?)</span>", summary)
    assert started is not None
    assert display_date(began_at) in started.group(1)
    assert display_date(registered_at) not in summary


@pytest.mark.django_db
def test_course_finish_omits_the_started_row_when_nothing_was_recorded(
    mock_site_context,
):
    """A null start renders no row at all, never a labelled blank."""
    course, _topics = _course_with_slugged_topics("Finish", "finish-no-start", 1)
    user: User = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    record = course_progress_record(course, user)
    assert record.started_at is None

    client = Client()
    client.force_login(user)
    body = client.get(
        reverse("learner_interface:course_finish", kwargs={"course_slug": course.slug})
    ).content.decode()

    assert "Course Summary" in body
    assert "Started:" not in body


# --- the topic player's mark-complete button ----------------------------------


@pytest.mark.django_db
def test_a_learner_with_no_record_is_offered_no_mark_complete_button(
    mock_site_context, settings
):
    """Read-only degradation: nothing to write to, so no button that cannot work."""
    from freedom_ls.course_access.loader import get_course_access_backend

    course, _topics = _course_with_slugged_topics("Degraded", "degraded-topic", 2)
    user: User = UserFactory()  # never registered -- no record can be resolved
    settings.COURSE_ACCESS_BACKEND = (
        "freedom_ls.learner_interface.tests.views.test_course_player"
        ".ContentWithoutRegistrationBackend"
    )
    get_course_access_backend.cache_clear()

    client = Client()
    client.force_login(user)
    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    get_course_access_backend.cache_clear()

    assert response.status_code == 200
    assert response.context["can_record_progress"] is False
    assert 'name="mark_complete"' not in response.content.decode()


@pytest.mark.django_db
def test_a_registered_learner_is_offered_the_mark_complete_button(mock_site_context):
    """The positive control -- otherwise the absence test above proves nothing."""
    course, _topics = _course_with_slugged_topics("Recorded", "recorded-topic", 2)
    user: User = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)

    client = Client()
    client.force_login(user)
    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert response.context["can_record_progress"] is True
    assert 'name="mark_complete"' in response.content.decode()


def _setup_cohort_registration(user, course):
    """Set up user in a cohort registered for a course. Returns the registration."""
    cohort = CohortFactory(name="Test Cohort")
    CohortMembershipFactory(learner__user=user, cohort=cohort)
    return CohortCourseRegistrationFactory(cohort=cohort, course=course)


# The co-branding chip the resolved organisation feeds into the course
# player's TOC header.
#
# organisation_for_learner_course itself is tested next to the other query
# helpers, in learner_management/tests/test_queries.py.


def _logo_upload(name: str = "logo.png") -> SimpleUploadedFile:
    buf = io.BytesIO()
    Image.new("RGB", (200, 100)).save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


def _chip(response) -> str:
    """The rendered co-branding chip, on its own.

    Scoped to the element rather than searched across the whole player page,
    where decorative attributes such as aria-hidden appear on nearly every
    icon in the chrome and would satisfy the assertions by accident.
    """
    document = lxml.html.fromstring(response.content)
    elements = document.cssselect("#course-organisation-chip")
    assert elements, "no #course-organisation-chip in the response"
    return str(lxml.html.tostring(elements[0], encoding="unicode"))


@pytest.fixture
def player_response(mock_site_context, course_with_topic, logged_in_client):
    """The player's first item, for a learner registered through `organisation`."""

    def _get(organisation):
        course = course_with_topic()
        user = UserFactory()
        LearnerCourseRegistrationFactory(
            learner__user=user, course=course, learner__organisation=organisation
        )
        response = logged_in_client(user).get(
            reverse(
                "learner_interface:view_course_item",
                kwargs={"course_slug": course.slug, "index": 1},
            )
        )
        assert response.status_code == 200
        response.course = course
        return response

    return _get


@pytest.mark.django_db
class TestCourseOrganisationChip:
    """The resolved organisation reaches the player's TOC header as a chip:
    the logo when there is one, an initials monogram otherwise, with the
    organisation's name rendered as text beside it."""

    def test_logo_renders_with_the_organisation_name(self, player_response):
        organisation = OrganisationFactory(name="Acme Corp", logo=_logo_upload())

        chip = _chip(player_response(organisation))

        assert organisation.logo.url in chip
        assert "Acme Corp" in chip

    def test_logo_is_decorative_because_the_name_is_already_text(self, player_response):
        """Labelling the mark as well would announce the organisation twice."""
        organisation = OrganisationFactory(name="Acme Corp", logo=_logo_upload())

        chip = _chip(player_response(organisation))

        assert 'alt=""' in chip

    def test_chip_renders_above_the_course_title(self, player_response):
        """Co-branding sits above the title, not below it. Compared as sibling
        order inside the outline header, so restyling either element does not
        change what this asserts."""
        organisation = OrganisationFactory(name="Acme Corp", logo=_logo_upload())

        response = player_response(organisation)

        document = lxml.html.fromstring(response.content)
        chip = document.cssselect("#course-organisation-chip")[0]
        header = chip.getparent()
        titles = [
            element
            for element in header.iterchildren("p")
            if (element.text or "").strip() == response.course.title
        ]
        assert titles, "no course-title paragraph in the outline header"
        siblings = list(header)
        assert siblings.index(chip) < siblings.index(titles[0])

    def test_initials_monogram_renders_when_organisation_has_no_logo(
        self, player_response
    ):
        organisation = OrganisationFactory(name="Beta School")

        chip = _chip(player_response(organisation))

        assert organisation.initials in chip
        assert "Beta School" in chip

    def test_monogram_is_hidden_from_assistive_technology(self, player_response):
        """It repeats the name rendered beside it."""
        organisation = OrganisationFactory(name="Beta School")

        chip = _chip(player_response(organisation))

        assert 'aria-hidden="true"' in chip

    def test_no_chip_for_the_sites_default_organisation(
        self, mock_site_context, player_response
    ):
        """The default organisation stands for the site itself, which the
        surrounding chrome already brands — co-branding it would repeat that."""
        organisation = get_default_organisation(mock_site_context)
        organisation.name = "Renamed Away From The Site"
        organisation.save()

        response = player_response(organisation)

        document = lxml.html.fromstring(response.content)
        assert not document.cssselect("#course-organisation-chip")
        assert "Renamed Away From The Site" not in response.content.decode()


# --- Deadlines and missed deadlines in the player sidebar ---


def _player_html(client: Client, course: Course, index: int = 1) -> str:
    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": index},
        )
    )
    assert response.status_code == 200
    return response.content.decode()


@pytest.fixture
def due_course(mock_site_context):
    """A course of two topics, a registered learner and the learner's logged-in client."""
    course = CourseFactory()
    first, second = TopicFactory(), TopicFactory()
    course.items.create(child=first, order=0)
    course.items.create(child=second, order=1)
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    return course, first, second, user, client


@pytest.mark.django_db
def test_sidebar_shows_a_missed_deadline_for_a_past_due_topic(due_course):
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2020, 1, 1))

    text = " ".join(re.sub(r"<[^>]+>", " ", _player_html(client, course)).split())

    assert re.search(r"Missed deadline (· )?1 Jan 2020", text)
    assert "Deadline 1 Jan 2020" not in text
    assert "Overdue" not in text


@pytest.mark.django_db
def test_finish_page_outline_shows_the_same_missed_deadline_as_the_player(due_course):
    course, _first, second, user, client = due_course
    SiteTimeZoneConfigFactory(show_time_zone_to_learners=True)
    set_due_date(course, second, due_date=date(2020, 1, 1))

    html = _finish(client, user, course).content.decode()
    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())

    assert re.search(r"Missed deadline (· )?1 Jan 2020", text)
    assert 'data-show-zone="true"' in html


@pytest.mark.django_db
def test_sidebar_labels_the_date_deadline(due_course):
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2999, 1, 1))

    text = " ".join(re.sub(r"<[^>]+>", " ", _player_html(client, course)).split())

    assert "1 Jan 2999" in _toc_text(_player_html(client, course))
    assert "Due " not in text


@pytest.mark.django_db
def test_sidebar_shows_a_relative_deadline_in_the_site_zone(due_course):
    SiteTimeZoneConfigFactory(time_zone="Africa/Johannesburg")
    course, _first, second, user, client = due_course
    set_due_date(course, second, due_days_after_registration=14)
    course_progress_record(
        course, user, created_at=datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    )

    assert 'datetime="2026-03-15T21:59:59+00:00"' in _player_html(client, course)


@pytest.mark.django_db
def test_sidebar_data_show_zone_is_false_when_the_site_has_no_row(due_course):
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2999, 1, 1))

    assert 'data-show-zone="false"' in _player_html(client, course)


@pytest.mark.django_db
def test_sidebar_shows_a_learner_registered_after_a_fixed_date_a_missed_deadline(
    due_course,
):
    course, _first, second, user, client = due_course
    set_due_date(course, second, due_date=date(2026, 3, 20))
    course_progress_record(
        course, user, created_at=datetime(2026, 4, 1, 10, 0, tzinfo=UTC)
    )

    assert "Missed deadline" in _player_html(client, course)


@pytest.mark.django_db
def test_sidebar_shows_a_part_child_its_deadline(mock_site_context):
    course = CourseFactory()
    part = CoursePartFactory()
    course.items.create(child=part, order=0)
    topic = TopicFactory()
    part.items.create(child=topic, order=0)
    user = UserFactory()
    set_due_date(course, topic, due_date=date(2999, 1, 1))
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)

    assert "1 Jan 2999" in _player_html(client, course)


@pytest.mark.django_db
@pytest.mark.parametrize("show_label", [True, False])
def test_sidebar_data_show_zone_follows_the_site_setting(due_course, show_label):
    SiteTimeZoneConfigFactory(show_time_zone_to_learners=show_label)
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2999, 1, 1))

    html = _player_html(client, course)

    assert f'data-show-zone="{str(show_label).lower()}"' in html


@pytest.mark.django_db
def test_sidebar_clears_the_deadline_when_the_topic_is_completed(due_course):
    course, first, _second, user, client = due_course
    set_due_date(course, first, due_date=date(2020, 1, 1))
    topic_completion(course, user, first, complete_time=timezone.now())

    html = _player_html(client, course, index=2)

    assert "Missed deadline" not in html
    assert "1 Jan 2020" not in html


@pytest.mark.django_db
def test_sidebar_shows_a_future_deadline_without_the_missed_deadline_word(due_course):
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2999, 1, 1))

    html = _player_html(client, course)

    assert "1 Jan 2999" in html
    assert "Missed deadline" not in html


@pytest.mark.django_db
def test_player_page_query_count_with_deadlines_does_not_grow_with_items(
    mock_site_context, django_assert_max_num_queries
):
    course = CourseFactory()
    for order in range(60):
        course.items.create(child=TopicFactory(), order=order)
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )

    with django_assert_max_num_queries(76):
        response = client.get(url)

    assert response.status_code == 200


# --- Cohort deadline overrides in the player sidebar ---


@pytest.fixture
def overridden_player(due_course):
    """A two-topic course whose second topic is due in 2020, with a cohort learner's client
    and an individual learner's client."""
    course, _first, second, _user, individual_client = due_course
    item = set_due_date(course, second, due_date=date(2020, 1, 1))
    cohort_user, cohort_record, _ = learner_with_two_grants(course)
    cohort_client = Client()
    cohort_client.force_login(cohort_user)
    return course, item, cohort_record, cohort_client, individual_client


@pytest.mark.django_db
def test_sidebar_cohort_override_beats_the_content_default(overridden_player):
    course, item, record, client, _ = overridden_player
    cohort_override(
        record,
        item,
        kind=DeadlineKind.FIXED,
        due_date=date(2999, 1, 1),
        due_days_after_registration=None,
    )

    html = _player_html(client, course)

    assert "1 Jan 2999" in html
    assert "Missed deadline" not in html


@pytest.mark.django_db
def test_sidebar_none_override_removes_the_date(overridden_player):
    course, item, record, client, _ = overridden_player
    cohort_override(
        record, item, kind=DeadlineKind.NONE, due_days_after_registration=None
    )

    html = _player_html(client, course)

    assert "1 Jan 2020" not in html
    assert "Missed deadline" not in html


@pytest.mark.django_db
def test_sidebar_individual_registration_ignores_the_cohort_override(
    overridden_player,
):
    course, item, record, _, individual_client = overridden_player
    cohort_override(
        record, item, kind=DeadlineKind.NONE, due_days_after_registration=None
    )

    html = _player_html(individual_client, course)

    assert "1 Jan 2020" in html
    assert "Missed deadline" in html


# --- Learner deadline overrides in the player sidebar ---


@pytest.mark.django_db
def test_sidebar_learner_override_beats_the_cohort_override_and_the_default(
    overridden_player,
):
    course, item, record, client, _ = overridden_player
    cohort_override(
        record,
        item,
        kind=DeadlineKind.FIXED,
        due_date=date(2030, 1, 1),
        due_days_after_registration=None,
    )
    learner_override(
        record,
        item,
        kind=DeadlineKind.FIXED,
        due_date=date(2999, 1, 1),
        due_days_after_registration=None,
    )

    html = _player_html(client, course)

    assert "1 Jan 2999" in html
    assert "1 Jan 2030" not in html
    assert "Missed deadline" not in html


@pytest.mark.django_db
def test_sidebar_learner_none_override_removes_the_date(overridden_player):
    course, item, record, client, _ = overridden_player
    learner_override(
        record, item, kind=DeadlineKind.NONE, due_days_after_registration=None
    )

    html = _player_html(client, course)

    assert "1 Jan 2020" not in html
    assert "Missed deadline" not in html


# --- The mark_overdue switch in the player ---


def _header_deadline_text(html: str) -> str:
    """The text of the item header's deadline labels, empty when it has none.

    The decorative dot between the word and the date is dropped, as a screen
    reader drops it, so the assertions read the copy alone.
    """
    nodes = lxml.html.fromstring(html).cssselect('[data-testid="player-item-deadline"]')
    if not nodes:
        return ""
    for hidden in nodes[0].cssselect('[aria-hidden="true"]'):
        if hidden.text_content().strip() == "·":
            hidden.drop_tree()
    return " ".join(nodes[0].text_content().split())


@pytest.mark.django_db
def test_player_keeps_the_missed_deadline_word_when_mark_overdue_is_inherited(
    due_course,
):
    course, first, _second, _user, client = due_course
    set_due_date(course, first, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course)

    html = _player_html(client, course)

    assert _header_deadline_text(html).startswith("Missed deadline 1 Jan 2020")
    assert "Missed deadline" in html


@pytest.mark.django_db
def test_player_toc_and_header_keep_the_date_but_drop_the_missed_word_when_mark_overdue_is_off(
    due_course,
):
    course, first, _second, _user, client = due_course
    set_due_date(course, first, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, mark_overdue="off")

    html = _player_html(client, course)
    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())

    assert "Missed deadline" not in html
    assert _header_deadline_text(html).startswith("Deadline 1 Jan 2020")
    assert "Deadline 1 Jan 2020" in text


# --- Closing items ---

CLOSED_NOTICE = "Ask your educator if you need more time."
BEFORE_CLOSE = datetime(2020, 1, 2, 12, 0, tzinfo=UTC)
AFTER_CLOSE = datetime(2020, 1, 10, 12, 0, tzinfo=UTC)


def _visible_text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def _toc_text(html: str) -> str:
    """The visible text of the course outline panel."""
    nodes = lxml.html.fromstring(html).cssselect("#course-toc-region")
    return " ".join(nodes[0].text_content().split())


@pytest.fixture
def closing_topic_course(due_course):
    """due_course whose first topic was due on 1 Jan 2020 and closes with a three-day grace."""
    course, first, second, user, client = due_course
    set_due_date(course, first, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(
        course=course, close_items="on", grace_window=timedelta(days=3)
    )
    return course, first, second, user, client


@pytest.mark.django_db
def test_header_line_reads_deadline_with_the_full_date_for_an_upcoming_item(
    due_course,
):
    course, first, _second, _user, client = due_course
    set_due_date(course, first, due_date=date(2999, 1, 1))

    assert _header_deadline_text(_player_html(client, course)).startswith(
        "Deadline 1 Jan 2999"
    )


@pytest.mark.django_db
@time_machine.travel(datetime(2020, 1, 1, 8, 0, tzinfo=UTC), tick=False)
def test_header_line_reads_deadline_today_for_an_item_due_today(due_course):
    course, first, _second, _user, client = due_course
    set_due_date(course, first, due_date=date(2020, 1, 1))

    assert _header_deadline_text(_player_html(client, course)).startswith(
        "Deadline today 1 Jan 2020"
    )


@pytest.mark.django_db
def test_header_line_reads_missed_deadline_for_a_past_due_item(due_course):
    course, first, _second, _user, client = due_course
    set_due_date(course, first, due_date=date(2020, 1, 1))

    assert _header_deadline_text(_player_html(client, course)).startswith(
        "Missed deadline 1 Jan 2020"
    )


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_header_line_reads_closed_with_the_close_time_on_the_closed_item_page(
    closing_topic_course,
):
    course, _first, _second, _user, client = closing_topic_course

    html = _player_html(client, course)

    assert CLOSED_NOTICE in html
    assert _header_deadline_text(html).startswith("Closed 4 Jan 2020")


@pytest.mark.django_db
def test_header_line_is_absent_for_a_completed_item(due_course):
    course, first, _second, user, client = due_course
    set_due_date(course, first, due_date=date(2020, 1, 1))
    topic_completion(course, user, first, complete_time=timezone.now())

    assert _header_deadline_text(_player_html(client, course)) == ""


@pytest.mark.django_db
def test_header_deadline_line_precedes_the_page_title_and_header_extra_holds_no_deadline(
    due_course,
):
    course, first, _second, _user, client = due_course
    set_due_date(course, first, due_date=date(2020, 1, 1))

    html = _player_html(client, course)

    assert html.index('data-testid="player-item-deadline"') < html.index(
        'id="page-title"'
    )
    line = lxml.html.fromstring(html).cssselect('[data-testid="player-item-deadline"]')
    assert len(line) == 1
    assert line[0].getparent().cssselect("#page-title")


@pytest.mark.django_db
def test_header_line_never_says_due_or_overdue(due_course):
    course, first, _second, _user, client = due_course
    set_due_date(course, first, due_date=date(2020, 1, 1))

    text = _header_deadline_text(_player_html(client, course))

    assert "Due" not in text
    assert "Overdue" not in text


@pytest.mark.django_db
@time_machine.travel(BEFORE_CLOSE, tick=False)
def test_a_topic_inside_the_grace_window_opens_and_the_outline_says_when_it_closes(
    closing_topic_course,
):
    course, _first, _second, _user, client = closing_topic_course

    html = _player_html(client, course)

    assert CLOSED_NOTICE not in html
    assert "Closes 4 Jan 2020" in _header_deadline_text(html)
    assert "Closes 4 Jan 2020" in (_outline_deadline(html) or "")


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_a_topic_past_its_close_instant_opens_as_a_closed_notice(closing_topic_course):
    course, _first, _second, user, client = closing_topic_course

    html = _player_html(client, course)
    record = course_progress_record(course, user)

    assert "Closed on 4 Jan 2020 ." in _visible_text(html)
    assert CLOSED_NOTICE in html
    assert record.last_accessed_item is None
    assert record.last_accessed_time is None
    assert record.started_at is None


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_the_closed_notice_sits_in_the_reading_column(closing_topic_course):
    course, _first, _second, _user, client = closing_topic_course

    html = _player_html(client, course)
    [notice] = lxml.html.fromstring(html).cssselect('[data-testid="item-closed"]')

    assert CLOSED_NOTICE in notice.text_content()
    assert {"mx-auto", "max-w-reading"} <= set(notice.get("class").split())


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_the_closed_notice_is_not_a_callout(closing_topic_course):
    course, _first, _second, _user, client = closing_topic_course

    html = _player_html(client, course)
    [notice] = lxml.html.fromstring(html).cssselect('[data-testid="item-closed"]')
    content = notice.getparent()

    assert "Closed on 4 Jan 2020." in " ".join(notice.text_content().split())
    assert not [
        node
        for node in content.iter()
        if "callout" in (node.get("class") or "").split()
    ]


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_a_closed_topic_row_reads_closed_in_the_outline_and_keeps_its_link(
    closing_topic_course,
):
    course, _first, _second, _user, client = closing_topic_course

    toc = _toc_text(_player_html(client, course))

    assert "Closed 4 Jan" in toc
    assert "Missed deadline" not in toc


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_a_closed_topic_notice_has_next_but_no_completion_control(
    closing_topic_course,
):
    course, _first, _second, _user, client = closing_topic_course

    html = _player_html(client, course)

    assert 'name="mark_complete"' not in html


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_the_item_after_a_closed_one_stays_locked(closing_topic_course):
    course, _first, _second, _user, client = closing_topic_course

    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 2},
        )
    )

    assert response.status_code == 302
    assert response.url == reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_a_locked_row_past_its_close_instant_shows_no_closed_word(
    closing_topic_course,
):
    """A row sequential unlock withheld drew a Closed word beside its Locked text."""
    course, _first, second, _user, client = closing_topic_course
    set_due_date(course, second, due_date=date(2020, 1, 1))

    html = _player_html(client, course)
    rows_text = _toc_text(html).replace(_outline_deadline(html) or "", "")

    assert rows_text.count("Closed 4 Jan") == 1


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_a_completed_topic_past_its_close_instant_still_opens(closing_topic_course):
    course, first, _second, user, client = closing_topic_course
    topic_completion(course, user, first, complete_time=timezone.now())

    html = _player_html(client, course)

    assert CLOSED_NOTICE not in html


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_nothing_closes_while_close_items_is_off(due_course):
    course, first, _second, _user, client = due_course
    set_due_date(course, first, due_date=date(2020, 1, 1))

    html = _player_html(client, course)

    assert CLOSED_NOTICE not in html
    assert "Closed" not in _toc_text(html)


@pytest.fixture
def closing_form_course(mock_site_context):
    """A one-form course whose form closed on 1 Jan 2020, a learner and their client."""
    course = course_with_single_question_form("Closing Course", "closing-course")
    form = course.viewable_items()[0]
    set_due_date(course, form, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, close_items="on")
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    return course, form, user, client


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_a_form_past_its_close_instant_opens_as_a_closed_notice(closing_form_course):
    course, _form, user, client = closing_form_course

    html = _player_html(client, course)
    record = course_progress_record(course, user)

    assert CLOSED_NOTICE in html
    assert record.last_accessed_item is None
    assert record.started_at is None


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_a_closed_form_cannot_be_started(closing_form_course):
    course, form, _user, client = closing_form_course

    response = client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert response.url == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    assert not FormProgress.objects.filter(form=form).exists()


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
@pytest.mark.parametrize("method", ["get", "post"])
def test_a_closed_form_page_is_refused_and_writes_nothing(closing_form_course, method):
    course, form, _user, client = closing_form_course
    question = form.pages.get().questions.get()

    response = getattr(client, method)(
        reverse(
            "learner_interface:form_fill_page",
            kwargs={"course_slug": course.slug, "index": 1, "page_number": 1},
        ),
        *([{f"question_{question.id}": "1"}] if method == "post" else []),
    )

    assert response.url == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    assert not FormProgress.objects.filter(form=form).exists()
    assert not QuestionAnswer.objects.filter(question=question).exists()


@pytest.mark.django_db
@time_machine.travel(BEFORE_CLOSE, tick=False)
def test_a_form_before_its_close_instant_can_be_started(closing_form_course):
    course, form, _user, client = closing_form_course
    set_due_date(course, form, due_date=date(2020, 1, 5))

    response = client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert "fill_form" in response.url
    assert FormProgress.objects.filter(form=form).exists()


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_a_completed_form_past_its_close_instant_opens_and_shows_its_results(
    closing_form_course,
):
    course, form, user, client = closing_form_course
    form_attempt(course, user, form, completed_time=timezone.now())

    html = _player_html(client, course)
    results = client.get(
        reverse(
            "learner_interface:course_form_complete",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert CLOSED_NOTICE not in html
    assert results.status_code == 200


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_the_outline_and_the_gate_agree_that_an_item_is_closed(closing_form_course):
    course, _form, _user, client = closing_form_course

    toc = _toc_text(_player_html(client, course))
    refused = client.get(
        reverse(
            "learner_interface:form_start",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert "Closed 1 Jan" in toc
    assert refused.status_code == 302


@pytest.mark.django_db
def test_outline_missed_deadline_icon_is_hidden_from_assistive_technology(
    due_course,
):
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2020, 1, 1))

    html = _player_html(client, course)

    row = _outline_row(html, str(second.title))
    [icon] = row.cssselect('[data-testid="outline-row-date"] svg')
    assert any(
        ancestor.get("aria-hidden") == "true" for ancestor in icon.iterancestors()
    )
    assert 'aria-label="warning"' not in html


@pytest.mark.django_db
def test_outline_shows_in_progress_chip_and_date_on_a_started_form_with_a_deadline(
    mock_site_context,
):
    course = course_with_single_question_form("Started Course", "started-course")
    form = course.viewable_items()[0]
    set_due_date(course, form, due_date=date(2999, 1, 1))
    user = UserFactory()
    form_attempt(course, user, form)
    client = Client()
    client.force_login(user)

    row = _outline_row(_player_html(client, course), str(form.title))

    assert len(row.cssselect('[data-testid="outline-row-in-progress"]')) == 1
    assert len(row.cssselect('[data-testid="outline-row-date"]')) == 1


IN_PROGRESS_CHIP = '[data-testid="outline-row-in-progress"]'


@pytest.fixture
def chip_outline_course(mock_site_context):
    """A course of a topic then a form, a registered learner and the learner's logged-in client."""
    course = CourseFactory()
    topic, form = TopicFactory(), FormFactory()
    course.items.create(child=topic, order=0)
    course.items.create(child=form, order=1)
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    return course, topic, form, user, client


def _player_outline_chips(
    client: Client, course: Course, selector: str
) -> list[lxml.html.HtmlElement]:
    html = _player_html(client, course)
    outline = lxml.html.fromstring(html).cssselect("#course-toc-region nav")[0]
    return list(outline.cssselect(selector))


@pytest.mark.django_db
def test_outline_shows_in_progress_on_a_form_with_an_open_attempt(
    chip_outline_course,
):
    course, _topic, form, user, client = chip_outline_course
    form_attempt(course, user, form)

    [chip] = _player_outline_chips(client, course, IN_PROGRESS_CHIP)

    assert "In progress" in chip.text_content()


@pytest.mark.django_db
def test_outline_shows_no_in_progress_chip_on_a_form_not_started(
    chip_outline_course,
):
    course, _topic, _form, _user, client = chip_outline_course

    assert _player_outline_chips(client, course, IN_PROGRESS_CHIP) == []


@pytest.mark.django_db
def test_outline_shows_no_in_progress_chip_on_a_completed_form(
    chip_outline_course,
):
    course, _topic, form, user, client = chip_outline_course
    form_attempt(course, user, form, completed_time=timezone.now())

    assert _player_outline_chips(client, course, IN_PROGRESS_CHIP) == []


@pytest.mark.django_db
def test_outline_shows_no_in_progress_chip_on_an_opened_topic(
    chip_outline_course,
):
    course, topic, _form, user, client = chip_outline_course
    topic_completion(course, user, topic, complete_time=None)

    assert _player_outline_chips(client, course, IN_PROGRESS_CHIP) == []


@pytest.mark.django_db
def test_outline_in_progress_chip_does_not_add_queries(
    chip_outline_course, django_assert_max_num_queries
):
    course, _topic, form, user, client = chip_outline_course
    with django_assert_max_num_queries(80) as baseline:
        _player_html(client, course)
    form_attempt(course, user, form)

    with django_assert_max_num_queries(len(baseline.captured_queries)):
        html = _player_html(client, course)

    assert "outline-row-in-progress" in html


TODAY_MOMENT = datetime(2026, 3, 15, 8, 0, tzinfo=UTC)


def _outline_row(html: str, title: str) -> lxml.html.HtmlElement:
    """The outline `<li>` whose own row line holds `title`."""
    outline = lxml.html.fromstring(html).cssselect("#course-toc-region nav")[0]
    rows = [
        row
        for row in outline.iter("li")
        if any(
            title in (span.text_content()) for span in row.cssselect("span.truncate")
        )
    ]
    assert rows, f"no outline row titled {title!r}"
    return rows[-1]


def _row_text(row: lxml.html.HtmlElement) -> str:
    return " ".join(row.text_content().split())


def _visible_row_text(row: lxml.html.HtmlElement) -> str:
    row = copy.deepcopy(row)
    for hidden in row.cssselect(".sr-only"):
        hidden.drop_tree()
    return _row_text(row)


@pytest.fixture
def titled_due_course(mock_site_context):
    """A course of three titled topics and a registered learner, who opens the first."""
    course = CourseFactory()
    topics = [
        TopicFactory(title="Current Topic"),
        TopicFactory(title="Dated Topic"),
        TopicFactory(title="Plain Topic"),
    ]
    for order, topic in enumerate(topics):
        course.items.create(child=topic, order=order)
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    return course, topics, user, client


@pytest.mark.django_db
def test_a_missed_row_shows_its_date_in_the_same_li_as_its_title(titled_due_course):
    course, topics, _user, client = titled_due_course
    set_due_date(course, topics[1], due_date=date(2020, 1, 1))

    row = _outline_row(_player_html(client, course, 1), "Dated Topic")

    assert _visible_row_text(row).endswith("1 Jan 2020")
    assert "Missed deadline" in _row_text(row)
    assert row.cssselect(".sr-only")


@pytest.mark.django_db
def test_a_missed_row_names_the_missed_deadline_only_for_assistive_technology(
    titled_due_course,
):
    course, topics, _user, client = titled_due_course
    set_due_date(course, topics[1], due_date=date(2020, 1, 1))

    row = _outline_row(_player_html(client, course, 1), "Dated Topic")
    sr_only = [node.text_content().strip() for node in row.cssselect(".sr-only")]

    assert "Missed deadline" in sr_only
    assert "Missed deadline" not in _visible_row_text(row)


@pytest.mark.django_db
def test_a_row_with_mark_overdue_off_shows_a_muted_date_without_the_missed_word(
    titled_due_course,
):
    course, topics, _user, client = titled_due_course
    set_due_date(course, topics[1], due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, mark_overdue="off")

    row = _outline_row(_player_html(client, course, 1), "Dated Topic")

    assert _visible_row_text(row).endswith("1 Jan 2020")
    assert "Missed deadline" not in _row_text(row)


@pytest.mark.django_db
@time_machine.travel(TODAY_MOMENT, tick=False)
def test_a_row_due_later_today_reads_today_with_no_time(titled_due_course):
    course, topics, _user, client = titled_due_course
    set_due_date(course, topics[1], due_date=date(2026, 3, 15))

    row = _outline_row(_player_html(client, course, 1), "Dated Topic")

    assert _visible_row_text(row).endswith("Today")
    assert row.cssselect("time")[0].text_content() == "Today"
    assert "23:59" not in _row_text(row)


@pytest.mark.django_db
@time_machine.travel(TODAY_MOMENT, tick=False)
def test_a_row_due_today_at_a_set_time_reads_today_and_the_time(titled_due_course):
    course, topics, _user, client = titled_due_course
    set_due_date(course, topics[1], due_date=date(2026, 3, 15), due_time=time(9, 0))

    row = _outline_row(_player_html(client, course, 1), "Dated Topic")

    assert _visible_row_text(row).endswith("Today, 09:00 UTC")
    assert 'data-timed="true"' in lxml.html.tostring(row, encoding="unicode")


@pytest.mark.django_db
def test_an_upcoming_row_names_the_deadline_for_assistive_technology(
    titled_due_course,
):
    course, topics, _user, client = titled_due_course
    set_due_date(course, topics[1], due_date=date(2999, 1, 1))

    row = _outline_row(_player_html(client, course, 1), "Dated Topic")
    sr_only = [node.text_content().strip() for node in row.cssselect(".sr-only")]

    assert "Deadline" in sr_only
    assert "Deadline" not in _visible_row_text(row)


@pytest.mark.django_db
@time_machine.travel(TODAY_MOMENT, tick=False)
def test_a_row_due_today_names_the_deadline_for_assistive_technology(
    titled_due_course,
):
    course, topics, _user, client = titled_due_course
    set_due_date(course, topics[1], due_date=date(2026, 3, 15))

    row = _outline_row(_player_html(client, course, 1), "Dated Topic")
    sr_only = [node.text_content().strip() for node in row.cssselect(".sr-only")]

    assert "Deadline" in sr_only


@pytest.mark.django_db
@time_machine.travel(BEFORE_CLOSE, tick=False)
def test_a_missed_row_in_its_grace_window_shows_only_its_due_date(titled_due_course):
    course, topics, _user, client = titled_due_course
    set_due_date(course, topics[1], due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(
        course=course, close_items="on", grace_window=timedelta(days=3)
    )

    row = _outline_row(_player_html(client, course, 1), "Dated Topic")

    labels = row.cssselect('[data-testid="deadline-label"]')

    assert _visible_row_text(row).endswith("1 Jan")
    assert len(labels) == 1
    assert "Closes" not in row.text_content()


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_a_closed_row_shows_its_close_date_and_names_closed_for_screen_readers(
    titled_due_course,
):
    course, topics, _user, client = titled_due_course
    set_due_date(course, topics[0], due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(
        course=course, close_items="on", grace_window=timedelta(days=3)
    )

    row = _outline_row(_player_html(client, course, 1), "Current Topic")

    assert _visible_row_text(row).endswith("4 Jan")
    assert "Closed" in " ".join(
        row.cssselect('[data-testid="outline-row-date"] .sr-only')[0]
        .text_content()
        .split()
    )


@pytest.mark.django_db
def test_a_dated_row_puts_its_date_beside_the_title_on_the_row_line(titled_due_course):
    course, topics, _user, client = titled_due_course
    set_due_date(course, topics[1], due_date=date(2020, 1, 1))

    row = _outline_row(_player_html(client, course, 1), "Dated Topic")
    title_span = row.cssselect("span.truncate")[0]
    after_title = title_span.getnext()

    assert not title_span.cssselect("time")
    assert after_title is not None
    assert after_title.cssselect("time")
    assert after_title.getparent() is title_span.getparent()


@pytest.mark.django_db
def test_a_completed_row_shows_no_date(titled_due_course):
    course, topics, user, client = titled_due_course
    set_due_date(course, topics[0], due_date=date(2020, 1, 1))
    topic_completion(course, user, topics[0], complete_time=timezone.now())

    row = _outline_row(_player_html(client, course, 1), "Current Topic")

    assert not row.cssselect("time")


@pytest.mark.django_db
def test_a_course_part_row_shows_no_date_while_its_dated_child_does(
    mock_site_context,
):
    course = CourseFactory()
    part = CoursePartFactory(title="Part One")
    course.items.create(child=part, order=0)
    topic = TopicFactory(title="Part Child")
    part.items.create(child=topic, order=0)
    other = TopicFactory(title="Elsewhere")
    course.items.create(child=other, order=1)
    set_due_date(course, topic, due_date=date(2020, 1, 1))
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)

    html = _player_html(client, course, 1)
    part_button = lxml.html.fromstring(html).cssselect(
        "#course-toc-region nav li button"
    )[0]

    assert not part_button.cssselect("time")
    assert _visible_row_text(_outline_row(html, "Part Child")).endswith("1 Jan 2020")


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_a_locked_row_past_its_close_reads_locked_and_never_closed(mock_site_context):
    course = CourseFactory()
    first = TopicFactory(title="First Topic")
    locked = TopicFactory(title="Locked Topic")
    course.items.create(child=first, order=0)
    course.items.create(child=locked, order=1)
    set_due_date(course, locked, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, close_items="on")
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)

    row = _outline_row(_player_html(client, course, 1), "Locked Topic")

    assert "Locked" in _row_text(row)
    assert "Closed" not in _row_text(row)


@pytest.mark.django_db
def test_the_outline_text_never_says_due_or_overdue(titled_due_course):
    course, topics, _user, client = titled_due_course
    set_due_date(course, topics[1], due_date=date(2020, 1, 1))
    set_due_date(course, topics[1], due_date=date(2999, 1, 1))

    toc = _toc_text(_player_html(client, course, 1))

    assert "Due" not in toc
    assert "Overdue" not in toc


def _outline_deadline(html: str) -> str | None:
    """The text of the outline panel's deadline, None when absent."""
    nodes = lxml.html.fromstring(html).cssselect('[data-testid="outline-deadline"]')
    return " ".join(nodes[0].text_content().split()) if nodes else None


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 4, 1, 10, 0, tzinfo=UTC), tick=False)
def test_outline_deadline_names_an_upcoming_deadline(due_course):
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2999, 1, 1))

    deadline = _outline_deadline(_player_html(client, course))

    assert deadline is not None
    assert deadline.startswith(f"Deadline {second.title}")
    assert "1 Jan 2999" in deadline
    assert "Next deadline" not in deadline


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 4, 1, 10, 0, tzinfo=UTC), tick=False)
def test_outline_deadline_reads_deadline_today_for_a_deadline_due_today(due_course):
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2026, 4, 1))

    deadline = _outline_deadline(_player_html(client, course))

    assert deadline is not None
    assert deadline.startswith(f"Deadline today {second.title}")
    assert "1 Apr 2026" in deadline


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 4, 1, 10, 0, tzinfo=UTC), tick=False)
def test_outline_deadline_names_a_missed_deadline_ahead_of_the_next_one(due_course):
    course, first, second, _user, client = due_course
    set_due_date(course, first, due_date=date(2999, 1, 1))
    set_due_date(course, second, due_date=date(2020, 1, 1))

    deadline = _outline_deadline(_player_html(client, course))

    assert deadline is not None
    assert deadline.startswith(f"Missed deadline {second.title}")
    assert "1 Jan 2020" in deadline
    assert "1 Jan 2999" not in deadline


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_outline_deadline_reads_closed_for_a_closed_item(closing_topic_course):
    course, first, _second, _user, client = closing_topic_course

    deadline = _outline_deadline(_player_html(client, course))

    assert deadline is not None
    assert deadline.startswith(f"Closed {first.title}")
    assert "4 Jan 2020" in deadline


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 4, 1, 10, 0, tzinfo=UTC), tick=False)
def test_outline_deadline_names_a_missed_deadline_once_for_assistive_technology(
    due_course,
):
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2020, 1, 1))

    deadline = lxml.html.fromstring(_player_html(client, course)).cssselect(
        '[data-testid="outline-deadline"]'
    )[0]

    assert deadline.text_content().count("Missed deadline") == 1
    assert not deadline.cssselect(".sr-only")


@pytest.mark.django_db
@time_machine.travel(BEFORE_CLOSE, tick=False)
def test_outline_deadline_says_when_a_deadline_in_its_grace_window_closes(
    closing_topic_course,
):
    course, _first, _second, _user, client = closing_topic_course

    deadline = _outline_deadline(_player_html(client, course))

    assert deadline is not None
    assert deadline.startswith("Missed deadline")
    assert "Closes 4 Jan 2020" in deadline


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 9, 1, 10, 0, tzinfo=UTC), tick=False)
def test_outline_deadline_names_the_time_limit_as_course(mock_site_context):
    course = CourseFactory(time_limit_days=30)
    course.items.create(child=TopicFactory(), order=0)
    user = UserFactory()
    course_progress_record(
        course, user, created_at=datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    )
    client = Client()
    client.force_login(user)

    deadline = _outline_deadline(_player_html(client, course))

    assert deadline is not None
    assert deadline.startswith("Missed deadline Course")
    assert "31 Mar 2026" in deadline


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 9, 1, 10, 0, tzinfo=UTC), tick=False)
def test_outline_deadline_reads_deadline_for_a_past_deadline_not_marked_overdue(
    due_course,
):
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, mark_overdue="off")

    deadline = _outline_deadline(_player_html(client, course))

    assert deadline is not None
    assert deadline.startswith(f"Deadline {second.title}")
    assert "Missed deadline" not in deadline


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 4, 1, 10, 0, tzinfo=UTC), tick=False)
def test_outline_deadline_is_plain_text_without_a_border_tint_or_chip(due_course):
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2020, 1, 1))

    [deadline] = lxml.html.fromstring(_player_html(client, course)).cssselect(
        '[data-testid="outline-deadline"]'
    )

    for node in deadline.iter():
        classes = (node.get("class") or "").split()
        assert not [name for name in classes if name.startswith(("border", "bg-"))]
    deadline_html = lxml.html.tostring(deadline, encoding="unicode")
    assert not re.search(r'class="[^"]*\bchip', deadline_html)
    assert "c-chip" not in deadline_html


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 4, 1, 10, 0, tzinfo=UTC), tick=False)
def test_the_outline_rows_and_item_header_draw_no_chip(due_course):
    course, first, second, _user, client = due_course
    set_due_date(course, first, due_date=date(2020, 1, 1))
    set_due_date(course, second, due_date=date(2999, 1, 1))

    document = lxml.html.fromstring(_player_html(client, course))
    nodes = document.cssselect(
        '[data-testid="outline-row-date"], [data-testid="player-item-deadline"]'
    )

    assert len(nodes) >= 2
    for node in nodes:
        node_html = lxml.html.tostring(node, encoding="unicode")
        assert not re.search(r'class="[^"]*\bchip', node_html)
        assert "c-chip" not in node_html


@pytest.mark.django_db
def test_no_outline_deadline_for_a_course_without_deadlines(due_course):
    course, _first, _second, _user, client = due_course

    assert _outline_deadline(_player_html(client, course)) is None


@pytest.mark.django_db
def test_no_outline_deadline_for_a_completed_course(due_course):
    course, _first, second, user, client = due_course
    set_due_date(course, second, due_date=date(2999, 1, 1))
    record = course_progress_record(course, user)
    record.completed_time = timezone.now()
    record.save(update_fields=["completed_time"])

    assert _outline_deadline(_player_html(client, course)) is None


def _ended_time_limit_course(after_access_ended: str) -> tuple:
    """A time-limited course of two topics whose access ended under its policy."""
    course = CourseFactory(time_limit_days=30)
    first = TopicFactory()
    course.items.create(child=first, order=0)
    course.items.create(child=TopicFactory(), order=1)
    CourseDeadlineConfigFactory(
        course=course,
        end_course_access="on",
        after_access_ended=after_access_ended,
    )
    user = UserFactory()
    course_progress_record(
        course, user, created_at=datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    )
    client = Client()
    client.force_login(user)
    return course, first, user, client


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 9, 1, 10, 0, tzinfo=UTC), tick=False)
def test_no_outline_deadline_once_access_has_ended_under_outline_and_results(
    mock_site_context,
):
    course, first, user, client = _ended_time_limit_course(
        AfterAccessEnded.OUTLINE_AND_RESULTS
    )
    topic_completion(
        course, user, first, complete_time=datetime(2026, 3, 2, tzinfo=UTC)
    )

    html = _player_html(client, course)

    assert _toc_text(html)
    assert _outline_deadline(html) is None


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 9, 1, 10, 0, tzinfo=UTC), tick=False)
def test_results_page_draws_no_outline_deadline_once_access_has_ended_under_nothing(
    mock_site_context,
):
    course = CourseFactory(time_limit_days=30)
    form = FormFactory()
    course.items.create(child=form, order=0)
    CourseDeadlineConfigFactory(
        course=course,
        end_course_access="on",
        after_access_ended=AfterAccessEnded.NOTHING,
    )
    user = UserFactory()
    course_progress_record(
        course, user, created_at=datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    )
    form_attempt(course, user, form, completed_time=datetime(2026, 3, 2, tzinfo=UTC))
    client = Client()
    client.force_login(user)

    response = client.get(
        reverse(
            "learner_interface:course_form_complete",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    assert response.status_code == 200
    assert _outline_deadline(response.content.decode()) is None


@pytest.mark.django_db
def test_outline_deadline_is_inside_the_outline_region_swapped_by_htmx(due_course):
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2999, 1, 1))

    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        ),
        HTTP_HX_REQUEST="true",
    )

    region = lxml.html.fromstring(response.content.decode()).cssselect(
        "#course-toc-region"
    )
    assert region
    assert region[0].cssselect('[data-testid="outline-deadline"]')


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 4, 1, 10, 0, tzinfo=UTC), tick=False)
def test_outline_deadline_names_the_same_deadline_as_the_dashboard_deadline_line(
    due_course,
):
    course, _first, second, _user, client = due_course
    set_due_date(course, second, due_date=date(2999, 1, 1))

    deadline = _outline_deadline(_player_html(client, course))
    dashboard = lxml.html.fromstring(
        client.get(reverse("learner_interface:dashboard")).content.decode()
    )
    line = " ".join(
        dashboard.cssselect('[data-testid="course-deadline-line"]')[0]
        .text_content()
        .split()
    )

    assert deadline is not None
    assert str(second.title) in deadline
    assert str(second.title) in line
    assert "1 Jan 2999" in deadline
    assert "1 Jan" in line


@pytest.mark.django_db
@time_machine.travel(datetime(2026, 4, 1, 10, 0, tzinfo=UTC), tick=False)
def test_outline_panel_text_never_says_due_or_overdue(due_course):
    course, first, second, _user, client = due_course
    set_due_date(course, first, due_date=date(2999, 1, 1))
    set_due_date(course, second, due_date=date(2020, 1, 1))

    toc = _toc_text(_player_html(client, course))

    assert "Next deadline" in toc or "Missed deadline" in toc
    assert "Due" not in toc
    assert "Overdue" not in toc


@pytest.mark.django_db
def test_outline_course_part_chevron_points_up_while_open(
    course_with_nested_structure, authenticated_client
):
    """An open course part in the outline showed a right chevron. It must be the
    down chevron turned up, the same disclosure pattern the panel framework uses."""
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": "test-course", "index": 1},
    )

    html = authenticated_client.get(url).content.decode()

    buttons = lxml.html.fromstring(html).cssselect(
        '#course-toc-region li[x-data="coursePart"] > button'
    )
    assert buttons
    for button in buttons:
        assert button.cssselect('[data-icon="collapse"]') == []
        [icon] = button.cssselect('[data-icon="expand"]')
        rotating = [
            ancestor
            for ancestor in icon.iterancestors()
            if "rotate-180" in ancestor.get("x-bind:class", "")
            and "expanded" in ancestor.get("x-bind:class", "")
        ]
        assert rotating


def _outline_with_bank(
    *, schedule_due_in: timedelta | None = None, finish: bool = True
) -> tuple[Course, lxml.html.HtmlElement]:
    """The outline panel of a topic page, for a learner whose course has one revision question."""
    course: Course = CourseFactory()
    topic, _ = place_topic(course)
    question = question_testing_topic(topic)
    user: User = UserFactory()
    record = course_progress_record(course, user)
    if finish:
        finish_topic(record, topic)
    if schedule_due_in is not None:
        RevisionScheduleFactory(
            user=user, question=question, due=timezone.now() + schedule_due_in
        )
    client = Client()
    client.force_login(user)
    url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    region = lxml.html.fromstring(client.get(url).content.decode()).cssselect(
        "#course-toc-region"
    )[0]
    return course, region


@pytest.mark.django_db
def test_outline_panel_shows_the_revision_entry_with_the_due_count(
    mock_site_context,
) -> None:
    course, region = _outline_with_bank()

    entry = region.cssselect('[data-testid="revision-link"] a')[0]

    assert entry.get("href") == reverse(
        "learner_interface:course_revision", kwargs={"course_slug": course.slug}
    )
    assert " ".join(entry.text_content().split()) == "Revision 1 due"


@pytest.mark.django_db
def test_outline_revision_entry_sits_under_the_table_of_contents(
    mock_site_context,
) -> None:
    _, region = _outline_with_bank()

    order = [
        element.get("aria-label")
        for element in region.cssselect("nav")
        if element.get("aria-label") in {"Course outline", "Revision"}
    ]

    assert order == ["Course outline", "Revision"]


@pytest.mark.django_db
def test_outline_revision_entry_uses_the_sidebar_eyebrow_style(
    mock_site_context,
) -> None:
    # The sidebar's sections share one look: an eyebrow link like "Reference",
    # set apart by space alone, with no row style, divider or icon of its own.
    _, region = _outline_with_bank()

    nav = region.cssselect('[data-testid="revision-link"]')[0]
    link = nav.cssselect("a")[0]
    [label] = link.xpath('.//span[normalize-space(text())="Revision"]')

    assert "border-t" not in nav.get("class", "").split()
    assert link.cssselect("svg") == []
    assert {"text-xs", "font-semibold", "uppercase", "tracking-wide"} <= set(
        label.get("class", "").split()
    )
    assert link.cssselect('[data-testid="revision-due-badge"]')


@pytest.mark.django_db
def test_outline_revision_entry_reads_zero_due_when_nothing_is_due(
    mock_site_context,
) -> None:
    _, region = _outline_with_bank(schedule_due_in=timedelta(days=5))

    entry = region.cssselect('[data-testid="revision-link"]')[0]

    assert "0 due" in entry.text_content()


@pytest.mark.django_db
def test_outline_has_no_revision_entry_before_a_section_is_finished(
    mock_site_context,
) -> None:
    _, region = _outline_with_bank(finish=False)

    assert region.cssselect('[data-testid="revision-link"]') == []


# --- A topic's first visit reads In progress in its own outline ---


def _item_response(client: Client, course: Course, index: int):
    return client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": index},
        )
    )


def _topic_rows(course: Course, user: User, topic: Topic):
    return TopicProgress.objects.filter(
        course_progress=course_progress_record(course, user),
        collection_item=collection_item_for(course, topic),
    )


@pytest.mark.django_db
def test_view_course_item_first_visit_to_a_topic_reads_in_progress(due_course):
    course, first, second, user, client = due_course
    topic_completion(course, user, first, complete_time=timezone.now())
    set_due_date(course, second, due_date=date(2999, 1, 1))

    response = _item_response(client, course, 2)

    assert current_entry_status(response.context["course_index"]) == "IN_PROGRESS"
    assert response.context["next_deadline_card"].due_at.year == 2999


@pytest.mark.django_db
def test_view_course_item_first_visit_to_the_first_topic_reads_in_progress(
    due_course,
):
    course, _first, _second, _user, client = due_course

    response = _item_response(client, course, 1)

    assert current_entry_status(response.context["course_index"]) == "IN_PROGRESS"


@pytest.mark.django_db
def test_view_course_item_blocked_topic_writes_no_topic_progress(
    gated_course, gated_learner, client
):
    _complete_topic(gated_course["course"], gated_learner, gated_course["topic_intro"])
    _sit_gating_quiz(gated_learner, gated_course, correct=False)

    response = client.get(_gated_item_url(3))

    assert response.status_code == 302
    assert not _topic_rows(
        gated_course["course"], gated_learner, gated_course["topic_after"]
    ).exists()


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_view_course_item_closed_topic_writes_no_topic_progress(closing_topic_course):
    course, first, _second, user, client = closing_topic_course

    html = _player_html(client, course)

    assert CLOSED_NOTICE in html
    assert not _topic_rows(course, user, first).exists()


@pytest.mark.django_db
def test_view_course_item_revisit_builds_the_outline_once(
    due_course, django_assert_max_num_queries
):
    course, first, _second, user, client = due_course
    topic_completion(course, user, first)

    with django_assert_max_num_queries(64):
        response = _item_response(client, course, 1)

    assert response.status_code == 200


@pytest.mark.django_db
def test_player_outline_is_inside_the_boost_wrapper(mock_site_context):
    course: Course = CourseFactory()
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=0
    )
    user = UserFactory()
    register_user_for_course(course, user)
    client = Client()
    client.force_login(user)

    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )

    page = lxml.html.fromstring(response.content.decode())
    [outline] = page.cssselect('#course-toc-region nav[aria-label="Course outline"]')
    wrappers = [a for a in outline.iterancestors() if a.get("hx-boost") == "true"]
    assert [w.get("hx-target") for w in wrappers] == ["#interface-main"]
    [status] = page.cssselect("#player-status")
    assert status.get("x-data") == "playerSteps"
    assert not [a for a in status.iterancestors() if a.get("id") == "interface-main"]
    assert not [a for a in status.iterancestors() if a.get("id") == "course-toc-region"]
    assert page.cssselect("#interface-main #main-content[tabindex='-1']")


OUTLINE_TEMPLATE = "learner_interface/partials/course_minimal_toc.html"


@pytest.fixture
def outline_course(mock_site_context):
    """A course with a part of two topics followed by a loose topic, and a registered learner."""
    course: Course = CourseFactory()
    part: CoursePart = CoursePartFactory()
    course.items.create(child=part, order=0)
    course.items.create(child=TopicFactory(), order=1)
    part.items.create(child=TopicFactory(), order=0)
    part.items.create(child=TopicFactory(), order=1)
    user = UserFactory()
    register_user_for_course(course, user)
    client = Client()
    client.force_login(user)
    return course, user, client


def _normalised(element: lxml.html.HtmlElement) -> str:
    return " ".join(lxml.html.tostring(element, encoding="unicode").split())


def _alone(partial: str, course: Course, child: dict, **flags: bool) -> str:
    """One outline partial rendered on its own, as a single normalised element."""
    html = render_to_string(
        f"{OUTLINE_TEMPLATE}#{partial}",
        {"course": course, "child": child, **flags},
    )
    return _normalised(lxml.html.fragment_fromstring(html))


def _player_page(client: Client, course: Course) -> lxml.html.HtmlElement:
    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    return lxml.html.fromstring(response.content.decode())


def _index(course: Course, user: User) -> list[dict]:
    return get_course_index(user, course, can_access_content=True, current_index=1)


@pytest.mark.django_db
def test_outline_item_row_alone_matches_the_row_in_the_full_outline(outline_course):
    course, user, client = outline_course
    loose = _index(course, user)[1]

    [in_page] = _player_page(client, course).cssselect(f"#outline-row-{loose['index']}")

    assert _alone("outline-item-row", course, loose, row_ids=True) == _normalised(
        in_page
    )


@pytest.mark.django_db
def test_outline_part_header_alone_matches_the_header_in_the_full_outline(
    outline_course,
):
    course, user, client = outline_course
    page = _player_page(client, course)
    part = _index(course, user)[0]

    [in_page] = page.cssselect(f"#outline-part-{part['position']}")

    assert _alone("outline-part-header", course, part, row_ids=True) == _normalised(
        in_page
    )


@pytest.mark.django_db
def test_outline_part_child_row_alone_matches_the_row_in_the_full_outline(
    outline_course,
):
    course, user, client = outline_course
    second = _index(course, user)[0]["children"][1]

    [in_page] = _player_page(client, course).cssselect(
        f"#outline-row-{second['index']}"
    )

    assert _alone("outline-part-child-row", course, second, row_ids=True) == (
        _normalised(in_page)
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("partial", "row"),
    [
        ("outline-item-row", lambda rows: rows[1]),
        ("outline-part-header", lambda rows: rows[0]),
        ("outline-part-child-row", lambda rows: rows[0]["children"][0]),
    ],
)
def test_outline_partial_with_oob_carries_hx_swap_oob(outline_course, partial, row):
    course, user, _ = outline_course

    html = render_to_string(
        f"{OUTLINE_TEMPLATE}#{partial}",
        {"course": course, "child": row(_index(course, user)), "oob": True},
    )

    assert lxml.html.fragment_fromstring(html).get("hx-swap-oob") == "true"


@pytest.mark.django_db
def test_player_outline_rows_and_part_headers_have_ids(outline_course):
    course, _, client = outline_course

    page = _player_page(client, course)

    assert sorted(
        e.get("id")
        for e in page.cssselect("[id^='outline-row-'], [id^='outline-part-']")
    ) == [
        "outline-part-1",
        "outline-row-1",
        "outline-row-2",
        "outline-row-3",
    ]


@pytest.mark.django_db
def test_player_page_ids_are_unique(outline_course):
    course, _, client = outline_course

    ids = [e.get("id") for e in _player_page(client, course).cssselect("[id]")]

    assert len(ids) == len(set(ids))


@pytest.mark.django_db
def test_course_detail_outline_has_no_row_ids(outline_course):
    course, _, client = outline_course

    response = client.get(
        reverse("learner_interface:course_detail", kwargs={"course_slug": course.slug})
    )

    page = lxml.html.fromstring(response.content.decode())
    assert not page.cssselect("[id^='outline-row-'], [id^='outline-part-']")


@pytest.mark.django_db
def test_course_reference_outlines_have_no_row_ids_and_the_page_ids_are_unique(
    outline_course,
):
    course, _, client = outline_course

    response = client.get(
        reverse(
            "learner_interface:course_reference", kwargs={"course_slug": course.slug}
        )
    )

    page = lxml.html.fromstring(response.content.decode())
    reference_navs = page.cssselect(
        'nav[aria-label="Reference topics"], nav[aria-label="Reference"]'
    )
    ids = [e.get("id") for e in page.cssselect("[id]")]
    assert not [e for nav in reference_navs for e in nav.cssselect("[id^='outline-']")]
    assert len(ids) == len(set(ids))


STEP_ROW_PREFIX = "outline-row-"
STEP_WRAPPERS = [
    "outline-header",
    "outline-reference",
    "outline-revision",
    "outline-pause",
]


@pytest.fixture
def step_course(mock_site_context):
    """Two parts of two and one topics, then a loose topic: indices 1-2, 3 and 4."""
    course: Course = CourseFactory()
    first_part: CoursePart = CoursePartFactory()
    second_part: CoursePart = CoursePartFactory()
    course.items.create(child=first_part, order=0)
    course.items.create(child=second_part, order=1)
    course.items.create(child=TopicFactory(), order=2)
    first_part.items.create(child=TopicFactory(), order=0)
    first_part.items.create(child=TopicFactory(), order=1)
    second_part.items.create(child=TopicFactory(), order=0)
    user = UserFactory()
    register_user_for_course(course, user)
    client = Client()
    client.force_login(user)
    return course, user, client


def _complete_all(course: Course, user: User) -> None:
    """Every topic done, so no step is held back by sequential unlock."""
    for topic in course.viewable_items():
        _complete_topic(course, user, topic)


def _step_url(course: Course, index: int) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": index},
    )


def _step_headers(
    course: Course, user: User, left: int, **overrides: str
) -> dict[str, str]:
    record = course_progress_for(user, course)
    assert record is not None
    headers = {
        "HX-Request": "true",
        "HX-Current-URL": f"http://testserver{_step_url(course, left)}",
        PLAYER_STATE_HEADER: player_state(course, record, OutlineMode.FULL),
    }
    headers.update(overrides)
    return headers


def _step(
    course: Course, user: User, client: Client, left: int, to: int, **overrides: str
):
    """Open the left item, then boost-step to another the way the page's controls do."""
    client.get(_step_url(course, left))
    return client.get(
        _step_url(course, to), headers=_step_headers(course, user, left, **overrides)
    )


def _step_page(response) -> lxml.html.HtmlElement:
    return lxml.html.fromstring(response.content.decode())


def _row_ids(page: lxml.html.HtmlElement) -> list[str]:
    return sorted(
        e.get("id")
        for e in page.cssselect(f"[id^='{STEP_ROW_PREFIX}']")
        if e.get("hx-swap-oob") == "true"
    )


def _part_header_ids(page: lxml.html.HtmlElement) -> list[str]:
    return sorted(e.get("id") for e in page.cssselect("[id^='outline-part-']"))


@pytest.mark.django_db
class TestPartialStep:
    @pytest.mark.parametrize(
        ("left", "to", "rows", "parts"),
        [
            (1, 2, ["outline-row-1", "outline-row-2"], ["outline-part-1"]),
            (
                2,
                3,
                ["outline-row-2", "outline-row-3"],
                ["outline-part-1", "outline-part-2"],
            ),
            (3, 4, ["outline-row-3", "outline-row-4"], ["outline-part-2"]),
            (4, 3, ["outline-row-3", "outline-row-4"], ["outline-part-2"]),
        ],
    )
    def test_a_step_returns_the_two_rows_and_their_part_headers_only(
        self, step_course, left, to, rows, parts
    ):
        course, user, client = step_course
        _complete_all(course, user)

        page = _step_page(_step(course, user, client, left, to))

        assert page.cssselect("title")
        assert page.cssselect("#interface-main")
        assert not page.cssselect("#course-toc-region")
        assert [e.get("id") for e in page.cssselect("[hx-swap-oob]")][:4] == (
            STEP_WRAPPERS
        )
        assert _row_ids(page) == rows
        assert _part_header_ids(page) == parts

    def test_the_row_stepped_to_is_current_and_the_row_left_links_back(
        self, step_course
    ):
        course, user, client = step_course
        _complete_all(course, user)

        page = _step_page(_step(course, user, client, 1, 2))

        [stepped_to] = page.cssselect("#outline-row-2")
        assert stepped_to.cssselect('[aria-current="page"]')
        [left] = page.cssselect("#outline-row-1")
        assert not left.cssselect('[aria-current="page"]')
        assert left.cssselect(f'a[href="{_step_url(course, 1)}"]')

    def test_a_part_header_holding_the_current_item_opens_itself(self, step_course):
        course, user, client = step_course
        _complete_all(course, user)

        page = _step_page(_step(course, user, client, 2, 3))

        [entered] = page.cssselect("#outline-part-2")
        assert entered.get("data-contains-current") == "true"
        assert entered.get("x-init") == "openForCurrent"
        [left] = page.cssselect("#outline-part-1")
        assert left.get("data-contains-current") is None

    def test_a_mark_complete_post_followed_to_the_next_item_shows_the_item_complete(
        self, step_course
    ):
        course, user, client = step_course
        client.get(_step_url(course, 1))

        response = client.post(
            _step_url(course, 1),
            {"mark_complete": ""},
            follow=True,
            headers=_step_headers(course, user, 1),
        )

        page = _step_page(response)
        assert response.redirect_chain[-1][0] == _step_url(course, 2)
        assert _row_ids(page) == ["outline-row-1", "outline-row-2"]
        [completed] = page.cssselect("#outline-row-1")
        assert "Completed" in completed.text_content()

    def test_an_item_url_without_htmx_returns_the_full_page(self, step_course):
        course, user, client = step_course
        _complete_all(course, user)

        response = client.get(_step_url(course, 2))

        page = _step_page(response)
        assert page.cssselect("#course-toc-region")
        assert page.cssselect("#outline-row-2 [aria-current='page']")
        assert page.cssselect("#interface-main")

    def test_a_mark_complete_post_without_htmx_redirects_to_the_next_full_page(
        self, step_course
    ):
        course, _user, client = step_course
        client.get(_step_url(course, 1))

        response = client.post(_step_url(course, 1), {"mark_complete": ""}, follow=True)

        page = _step_page(response)
        assert response.redirect_chain[-1][0] == _step_url(course, 2)
        assert page.cssselect("#course-toc-region")
        assert page.cssselect("#outline-row-2 [aria-current='page']")

    @pytest.mark.parametrize(
        "overrides",
        [
            {"HX-History-Restore-Request": "true"},
            {PLAYER_STATE_HEADER: "0:FULL"},
            {PLAYER_STATE_HEADER: ""},
            {"HX-Current-URL": "http://testserver/courses/another-course/1/"},
            {"HX-Current-URL": "http://testserver/courses/"},
            {"HX-Current-URL": "http://testserver/not/a/page/"},
        ],
        ids=[
            "history restore",
            "stale state",
            "empty state",
            "other course",
            "non-item url",
            "unknown url",
        ],
    )
    def test_a_request_that_cannot_be_matched_returns_the_full_page(
        self, step_course, overrides
    ):
        course, user, client = step_course
        _complete_all(course, user)

        page = _step_page(_step(course, user, client, 1, 2, **overrides))

        assert page.cssselect("#course-toc-region")
        assert page.cssselect("#outline-row-2 [aria-current='page']")

    def test_a_request_without_a_player_state_header_returns_the_full_page(
        self, step_course
    ):
        course, user, client = step_course
        _complete_all(course, user)
        client.get(_step_url(course, 1))
        headers = _step_headers(course, user, 1)
        del headers[PLAYER_STATE_HEADER]

        page = _step_page(client.get(_step_url(course, 2), headers=headers))

        assert page.cssselect("#course-toc-region")

    def test_stepping_to_the_item_already_open_returns_the_full_page(self, step_course):
        course, user, client = step_course
        _complete_all(course, user)

        page = _step_page(_step(course, user, client, 2, 2))

        assert page.cssselect("#course-toc-region")

    def test_a_current_url_index_past_the_end_of_the_course_returns_the_full_page(
        self, step_course
    ):
        course, user, client = step_course
        _complete_all(course, user)
        client.get(_step_url(course, 1))
        headers = _step_headers(course, user, 99)

        page = _step_page(client.get(_step_url(course, 2), headers=headers))

        assert page.cssselect("#course-toc-region")

    def test_a_reference_page_step_returns_the_full_page(self, step_course):
        course, user, client = step_course
        _complete_all(course, user)
        client.get(_step_url(course, 1))

        response = client.get(
            reverse(
                "learner_interface:course_reference",
                kwargs={"course_slug": course.slug},
            ),
            headers=_step_headers(course, user, 1),
        )

        assert not _row_ids(_step_page(response))

    def test_a_paused_learner_gets_the_full_page(self, step_course):
        course, user, client = step_course
        _complete_all(course, user)
        client.get(_step_url(course, 1))
        headers = _step_headers(course, user, 1)
        CoursePauseFactory(course_progress=course_progress_for(user, course))

        page = _step_page(client.get(_step_url(course, 2), headers=headers))

        assert not _row_ids(page)

    def test_a_step_after_the_course_content_changed_returns_the_full_page(
        self, step_course
    ):
        course, user, client = step_course
        _complete_all(course, user)
        client.get(_step_url(course, 1))
        headers = _step_headers(course, user, 1)
        course.items.create(child=TopicFactory(), order=3)

        page = _step_page(client.get(_step_url(course, 2), headers=headers))

        assert page.cssselect("#course-toc-region")

    def test_a_step_that_submits_a_left_sitting_returns_the_full_page(
        self, mock_site_context
    ):
        """Submitting the sitting unlocks the item after the form, a row the step
        would not send."""
        course: Course = CourseFactory()
        form = FormFactory(submit_on_exit=True)
        course.items.create(child=TopicFactory(), order=0)
        course.items.create(child=form, order=1)
        course.items.create(child=TopicFactory(), order=2)
        user = UserFactory()
        register_user_for_course(course, user)
        client = Client()
        client.force_login(user)
        _complete_topic(course, user, course.viewable_items()[0])
        client.get(_step_url(course, 1))
        form_attempt(course, user, form)

        page = _step_page(
            client.get(_step_url(course, 2), headers=_step_headers(course, user, 1))
        )

        [unlocked] = page.cssselect("#course-toc-region #outline-row-3")
        assert unlocked.cssselect(f'a[href="{_step_url(course, 3)}"]')

    def test_a_locked_item_redirects_instead_of_returning_rows(
        self, gated_course, gated_learner, client
    ):
        course = gated_course["course"]
        _complete_topic(course, gated_learner, gated_course["topic_intro"])
        _sit_gating_quiz(gated_learner, gated_course, correct=False)
        record = course_progress_for(gated_learner, course)
        assert record is not None

        response = client.get(
            _gated_item_url(3),
            headers={
                "HX-Request": "true",
                "HX-Current-URL": f"http://testserver{_gated_item_url(1)}",
                PLAYER_STATE_HEADER: player_state(course, record, OutlineMode.FULL),
            },
        )

        assert response.status_code == 302

    def test_the_response_varies_on_the_step_headers(self, step_course):
        course, user, client = step_course
        _complete_all(course, user)

        response = _step(course, user, client, 1, 2)

        assert {h.strip() for h in response["Vary"].split(",")} >= {
            "HX-Request",
            "HX-Current-URL",
            "HX-History-Restore-Request",
            PLAYER_STATE_HEADER,
        }

    def test_the_footer_and_outline_wrappers_carry_the_player_state(self, step_course):
        course, user, client = step_course
        _complete_all(course, user)
        response = client.get(_step_url(course, 1))
        record = course_progress_for(user, course)
        assert record is not None

        page = _step_page(response)

        state = player_state(course, record, OutlineMode.FULL)
        for scope in ("#interface-main", "#course-toc-region"):
            [nav] = [
                e
                for e in page.cssselect(f"{scope} [hx-boost='true']")
                if e.get("hx-headers")
            ]
            assert json.loads(nav.get("hx-headers")) == {PLAYER_STATE_HEADER: state}

    @override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
    def test_analytics_events_still_render_inside_the_main_column(self, step_course):
        course, user, client = step_course
        _complete_all(course, user)
        _ensure_player_course_progress(user, course)

        page = _step_page(
            client.get(_step_url(course, 2), headers=_step_headers(course, user, 1))
        )

        assert not page.cssselect("#course-toc-region")
        [main] = page.cssselect("#interface-main")
        assert "course_started" in lxml.html.tostring(main, encoding="unicode")

    def test_a_partial_step_counts_as_a_navigation(self, step_course):
        course, user, _client = step_course
        _complete_all(course, user)
        request = RequestFactory().get(
            _step_url(course, 2),
            headers=_step_headers(course, user, 1) | {"HX-Boosted": "true"},
        )

        assert is_navigation(request)

    def test_a_partial_step_stays_inside_the_query_budget(
        self, step_course, django_assert_max_num_queries
    ):
        course, user, client = step_course
        _complete_all(course, user)
        client.get(_step_url(course, 1))

        with django_assert_max_num_queries(78):
            response = client.get(
                _step_url(course, 2), headers=_step_headers(course, user, 1)
            )

        assert response.status_code == 200


def _is_busy_control(control: lxml.html.HtmlElement) -> bool:
    """Whether a control carries the c-button busy label, so `data-busy` can show it."""
    return bool(control.cssselect('span[data-loading-label="Loading..."]'))


@pytest.mark.django_db
def test_previous_and_next_show_the_busy_label(
    two_part_course, authenticated_client_for
):
    course = two_part_course["course"]
    client = authenticated_client_for(course)

    response = client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 2},
        )
    )

    page = lxml.html.fromstring(response.content.decode())
    [previous] = page.cssselect('[data-testid="previous-button"]')
    next_controls = [
        a for a in page.cssselect("#interface-main a.btn") if "Next" in a.text_content()
    ]
    assert _is_busy_control(previous)
    assert next_controls
    assert all(_is_busy_control(a) for a in next_controls)


@pytest.mark.django_db
def test_mark_complete_button_shows_the_busy_label(mock_site_context):
    course: Course = CourseFactory()
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=0
    )
    user = UserFactory()
    register_user_for_course(course, user)
    client = Client()
    client.force_login(user)

    page = _player_page(client, course)

    [button] = page.cssselect("button[name='mark_complete']")
    assert _is_busy_control(button)


@pytest.mark.django_db
def test_form_start_page_footer_buttons_show_the_busy_label(
    topic_then_form_course, client_on_completed_form
):
    course = topic_then_form_course["course"]

    response = client_on_completed_form.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 2},
        )
    )

    page = lxml.html.fromstring(response.content.decode())
    controls = page.cssselect("#interface-main .btn")
    assert controls
    assert all(_is_busy_control(c) for c in controls)


@pytest.mark.django_db
def test_form_completion_page_footer_buttons_show_the_busy_label(
    topic_then_form_course, client_on_completed_form
):
    course = topic_then_form_course["course"]

    response = client_on_completed_form.get(
        reverse(
            "learner_interface:course_form_complete",
            kwargs={"course_slug": course.slug, "index": 2},
        )
    )

    page = lxml.html.fromstring(response.content.decode())
    controls = page.cssselect("#interface-main .btn")
    assert controls
    assert all(_is_busy_control(c) for c in controls)


@pytest.mark.django_db
def test_player_status_is_the_live_region_and_the_sync_element(mock_site_context):
    course: Course = CourseFactory()
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=0
    )
    user = UserFactory()
    register_user_for_course(course, user)
    client = Client()
    client.force_login(user)

    page = _player_page(client, course)

    [status] = page.cssselect("#player-status")
    assert status.get("role") == "status"
    assert status.get("aria-live") == "polite"
    [outline] = page.cssselect('#course-toc-region nav[aria-label="Course outline"]')
    [wrapper] = [a for a in outline.iterancestors() if a.get("hx-boost") == "true"]
    assert wrapper.get("hx-sync") == "#player-status:drop"


@pytest.mark.django_db
def test_outline_links_carry_the_busy_look_class(
    two_part_course, authenticated_client_for
):
    course = two_part_course["course"]
    client = authenticated_client_for(course)

    page = _player_page(client, course)

    links = page.cssselect("#course-toc-region nav a")
    assert links
    assert all("[&[data-busy]]:animate-pulse" in a.get("class", "") for a in links)
