"""Tests for the course listing pages: the all-courses page, the course cards and the anonymous home page."""

from __future__ import annotations

import datetime
import re
from decimal import Decimal
from typing import cast

import pytest
import time_machine

from django.contrib.auth.models import AnonymousUser
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.db.models import QuerySet
from django.http import HttpResponse
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import (
    SiteSignupPolicyFactory,
    UserFactory,
)
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, CourseAudience, CourseVisibility
from freedom_ls.course_interest.factories import CourseInterestFactory
from freedom_ls.course_recommendations.factories import RecommendedCourseFactory
from freedom_ls.deadlines.factories import (
    CourseDeadlineConfigFactory,
    CoursePauseFactory,
)
from freedom_ls.learner_interface.tests.helpers import (
    rendered_section,
    section_by_slug,
    topic_completion,
)
from freedom_ls.learner_interface.utils import (
    CourseListingEntry,
    CourseListingStatus,
    get_course_listing,
)
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.tests.app_guards import app_not_installed
from freedom_ls.tests.factories import SiteFactory

# Tests for the all_courses view at the context level.
#
# These exercise the status/annotation logic the view attaches to each course
# object it puts in the ``all_courses`` context: listing_status, progress
# percentage, accent slot, and the next_up_* annotations on registered and
# in-progress courses.


# The wrapper the express-interest partial renders around its call to action.
EXPRESS_INTEREST_CTA = 'id="express-interest-cta-'


@pytest.mark.django_db
def test_all_courses_started_course_has_progress_percentage(
    mock_site_context, courses, logged_in_client
):
    """Started courses in the all_courses view should have progress_percentage for progress bars."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=courses[0])
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    all_courses_list = list(response.context["all_courses"])
    started_course = next(c for c in all_courses_list if c.id == courses[0].id)
    # Real-value assertion: a freshly-registered course with no topic
    # completion has a progress percentage of 0. `hasattr` only proved the
    # attribute existed; this proves the annotation produced the right value.
    assert started_course.progress_percentage == 0


@pytest.mark.django_db
def test_all_courses_annotates_accent_slot_key(
    mock_site_context, courses, logged_in_client
):
    """Every course returned to the all_courses page has an ``accent_slot_key``."""
    user = UserFactory()
    client = logged_in_client(user)
    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200
    from freedom_ls.content_engine.course_accent import PALETTE

    all_courses_list = list(response.context["all_courses"])
    assert all_courses_list, "Expected at least one course in the catalogue"
    assert all(c.accent_slot_key in PALETTE for c in all_courses_list)


# Tests for the rendered HTML of all_courses rows.
#
# These assert on the markup the all_courses page produces for each
# registration state: status labels, preview/link affordances, progress-bar
# presence and value, and decorative status icons. The context-level
# status/annotation logic is covered by the context-level tests above.


def _coming_soon_course(*, slug: str, title: str) -> Course:
    """A coming-soon-visibility course with one topic item."""
    course: Course = CourseFactory(
        title=title, slug=slug, visibility=CourseVisibility.COMING_SOON
    )
    topic = TopicFactory(title=f"{slug}-t", slug=f"{slug}-topic", content="content")
    course.items.create(child=topic, order=0)
    return course


@pytest.mark.django_db
def test_all_courses_renders_four_distinct_status_labels(
    mock_site_context, courses, logged_in_client
):
    """Each enrolled state renders its own visible label, so a
    registered-but-unstarted course is distinguishable from an unregistered one,
    which shows no status at all. The old ambiguous "Not started" label is gone."""
    user = UserFactory()
    # courses[0] -> Not registered (left unregistered)
    # courses[1] -> Registered (enrolled, 0% progress)
    LearnerCourseRegistrationFactory(learner__user=user, course=courses[1])
    # courses[2] -> In progress (enrolled, >0% progress)
    LearnerCourseRegistrationFactory(learner__user=user, course=courses[2])
    course_progress_record(
        courses[2], user, progress_percentage=40, completed_time=None
    )
    # A fourth course -> Completed.
    completed = CourseFactory(title="Course D", slug="course-d")
    completed_topic = TopicFactory(title="Topic D", slug="topic-d", content="content")
    completed.items.create(child=completed_topic, order=0)
    LearnerCourseRegistrationFactory(learner__user=user, course=completed)
    course_progress_record(
        completed, user, progress_percentage=100, completed_time=timezone.now()
    )

    client = logged_in_client(user)
    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200
    body = response.content.decode()

    assert "Not registered" not in body  # rows carry no not-registered status
    assert "Registered" in body  # the registered-0% row (capital R, standalone)
    assert "In progress" in body
    assert "Completed" in body
    assert "Not started" not in body  # retired ambiguous label


@pytest.mark.django_db
def test_all_courses_not_registered_row_links_to_course_detail(
    mock_site_context, courses, logged_in_client
):
    """A not-registered course row renders a single link to the course_detail URL."""
    user = UserFactory()
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": courses[0].slug},
    )
    body = response.content.decode()
    assert detail_url in body


@pytest.mark.django_db
def test_all_courses_not_registered_row_has_no_progress_bar(
    mock_site_context, courses, logged_in_client
):
    """A not-registered course row does not render a progress bar."""
    user = UserFactory()
    # No registration — courses[0] is NOT_REGISTERED
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    body = response.content.decode()
    # The progress bar element is only present for registered/in-progress rows.
    # Locate the not-registered course section by its title and confirm no <progress>
    # appears in the page for the not-registered row.
    # (A simple check: if no courses are registered, NO progress bars exist.)
    assert "<progress" not in body


@pytest.mark.django_db
def test_all_courses_registered_row_links_to_next_up_item_and_names_it(
    mock_site_context, logged_in_client
):
    """A registered row's title links to its first item and shows "Next up: <title>"."""
    user = UserFactory()
    course = CourseFactory(title="Course A", slug="course-a")
    first = TopicFactory(title="Opening topic", slug="opening", content="content")
    course.items.create(child=first, order=0)
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))

    assert response.status_code == 200
    body = response.content.decode()
    item_url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    assert f'href="{item_url}"' in body
    assert "Next up: Opening topic" in body


@pytest.mark.django_db
def test_all_courses_next_up_names_the_page_inside_a_part_not_the_part(
    mock_site_context, logged_in_client
):
    """A course that opens with a part names the part's first page as "Next up"."""
    user = UserFactory()
    course = CourseFactory(title="Course A", slug="course-a")
    part = CoursePartFactory(title="Opening part")
    course.items.create(child=part, order=0)
    part.items.create(
        child=TopicFactory(title="Page in part", slug="page-in-part", content="x"),
        order=0,
    )
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))

    assert "Next up: Page in part" in response.content.decode()


@pytest.mark.django_db
def test_all_courses_registered_zero_percent_row_has_progress_value_zero(
    mock_site_context, courses, logged_in_client
):
    """A registered-0% row renders a progress bar reporting value='0'.

    The shared <c-course-progress-bar> uses a native <progress>, which exposes
    its value to assistive tech via the value attribute (implicit progressbar
    role) rather than an explicit aria-valuenow.
    """
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=courses[0])
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    body = response.content.decode()
    assert "<progress" in body
    assert 'value="0"' in body


@pytest.mark.django_db
def test_all_courses_in_progress_row_links_to_the_item_in_progress(
    mock_site_context, logged_in_client
):
    """An in-progress row links to the item the learner is partway through, not index 1."""
    user = UserFactory()
    course = CourseFactory(title="Course A", slug="course-a")
    done = TopicFactory(title="Finished topic", slug="finished", content="content")
    current = TopicFactory(title="Current topic", slug="current", content="content")
    course.items.create(child=done, order=0)
    course.items.create(child=current, order=1)
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    topic_completion(course, user, done, complete_time=timezone.now())
    topic_completion(course, user, current, complete_time=None)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))

    assert response.status_code == 200
    body = response.content.decode()
    item_url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": 2},
    )
    assert f'href="{item_url}"' in body
    assert "Next up: Current topic" in body


@pytest.mark.django_db
def test_all_courses_registered_course_without_items_links_to_course_home(
    mock_site_context, logged_in_client
):
    """With nothing to resume, a registered row's title links to the course home."""
    user = UserFactory()
    course = CourseFactory(title="Empty course", slug="empty-course")
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))

    assert response.status_code == 200
    body = response.content.decode()
    home_url = reverse(
        "learner_interface:course_home", kwargs={"course_slug": course.slug}
    )
    assert f'href="{home_url}"' in body
    assert "Next up:" not in body


@pytest.mark.django_db
def test_all_courses_in_progress_row_has_progress_value_above_zero(
    mock_site_context, courses, logged_in_client
):
    """An in-progress row renders a progress bar reporting its percentage as value.

    The shared <c-course-progress-bar> uses a native <progress>, whose value
    attribute carries the percentage to assistive tech.
    """
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=courses[0])
    course_progress_record(
        courses[0], user, progress_percentage=55, completed_time=None
    )
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    body = response.content.decode()
    assert "<progress" in body
    assert 'value="55"' in body


@pytest.mark.django_db
def test_all_courses_complete_row_links_to_course_finish(
    mock_site_context, courses, logged_in_client
):
    """A completed-course row links to the course_finish URL."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=courses[0])
    course_progress_record(
        courses[0], user, progress_percentage=100, completed_time=timezone.now()
    )
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    finish_url = reverse(
        "learner_interface:course_finish",
        kwargs={"course_slug": courses[0].slug},
    )
    body = response.content.decode()
    assert finish_url in body


@pytest.mark.django_db
def test_all_courses_complete_row_has_no_progress_bar(
    mock_site_context, courses, logged_in_client
):
    """A completed-course row does not render a progress bar."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=courses[0])
    course_progress_record(
        courses[0], user, progress_percentage=100, completed_time=timezone.now()
    )
    # Register and complete only courses[0]; courses[1] and [2] remain unregistered.
    # No registered-but-incomplete courses means no progress bars in the whole page.
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    body = response.content.decode()
    assert "<progress" not in body


@pytest.mark.django_db
def test_all_courses_status_icons_are_decorative(
    mock_site_context, courses, logged_in_client
):
    """Status icons are decorative: the icon backend always stamps the semantic
    slug as the svg's aria-label, so each status icon must be wrapped in an
    `aria-hidden="true"` element to keep that slug out of the accessibility tree.
    Status is conveyed by the adjacent visible text (WCAG 1.4.1), never the slug.
    """
    user = UserFactory()
    # In-progress and complete rows exercise the in_progress/complete icons.
    LearnerCourseRegistrationFactory(learner__user=user, course=courses[0])
    course_progress_record(
        courses[0], user, progress_percentage=40, completed_time=None
    )
    LearnerCourseRegistrationFactory(learner__user=user, course=courses[1])
    course_progress_record(
        courses[1], user, progress_percentage=100, completed_time=timezone.now()
    )
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    body = response.content.decode()
    # Every status-icon svg (which carries data-icon="<slug>") must sit directly
    # inside an aria-hidden wrapper.
    for slug in ("in_progress", "complete"):
        assert f'data-icon="{slug}"' in body, f"expected {slug} icon to render"
        assert re.search(rf'aria-hidden="true">\s*<svg[^>]*data-icon="{slug}"', body), (
            f"status icon {slug!r} is not wrapped in aria-hidden"
        )


@pytest.mark.django_db
def test_all_courses_registered_row_has_details_link(
    mock_site_context, courses, logged_in_client
):
    """A registered (0%) row renders an explicit "Details" link to course_detail,
    in addition to the progress-linked title."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=courses[0])
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": courses[0].slug},
    )
    body = response.content.decode()
    assert "Details" in body
    assert f'href="{detail_url}"' in body


@pytest.mark.django_db
def test_all_courses_complete_row_has_details_link(
    mock_site_context, courses, logged_in_client
):
    """A completed-course row renders an explicit "Details" link to course_detail,
    in addition to the finish-page title link."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=courses[0])
    course_progress_record(
        courses[0], user, progress_percentage=100, completed_time=timezone.now()
    )
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": courses[0].slug},
    )
    body = response.content.decode()
    assert "Details" in body
    assert f'href="{detail_url}"' in body


@pytest.mark.django_db
def test_all_courses_not_registered_row_has_details_link(
    mock_site_context, courses, logged_in_client
):
    """A not-registered row renders an explicit "Details" link in addition to
    the stretched title link — both resolve to the same course_detail URL."""
    user = UserFactory()
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": courses[0].slug},
    )
    body = response.content.decode()
    assert "Details" in body
    assert f'href="{detail_url}"' in body


@pytest.mark.django_db
def test_all_courses_coming_soon_row_has_details_link(mock_site_context):
    """A coming-soon row renders an explicit "Details" link alongside the
    "Coming soon" status eyebrow, in addition to the stretched title link."""
    course = _coming_soon_course(slug="cs-row", title="Coming Soon Row Course")
    client = Client()

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    detail_url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    body = response.content.decode()
    assert "Details" in body
    assert f'href="{detail_url}"' in body


@pytest.mark.django_db
def test_all_courses_details_link_renders_for_anonymous_visitor(
    mock_site_context, courses
):
    """The Details link renders on the all-courses page for an anonymous
    visitor, not just for authenticated ones."""
    client = Client()

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": courses[0].slug},
    )
    body = response.content.decode()
    assert "Details" in body
    assert f'href="{detail_url}"' in body


@pytest.mark.django_db
def test_all_courses_details_link_renders_for_authenticated_unregistered_visitor(
    mock_site_context, courses, logged_in_client
):
    """The Details link renders for an authenticated visitor with no
    registration for the course."""
    user = UserFactory()
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": courses[0].slug},
    )
    body = response.content.decode()
    assert "Details" in body
    assert f'href="{detail_url}"' in body


# Tests for the public all_courses view + access badge.
#
# Covers:
# - Anonymous access (no login redirect)
# - Free vs. application-gated badge labels in rendered rows
# - Anonymous rows suppress the "Not registered" eyebrow
# - Site isolation: courses on another site are absent


@pytest.mark.django_db
def test_all_courses_anonymous_lists_site_courses(mock_site_context):
    """Anonymous visitors see all site courses listed."""
    course = CourseFactory(title="Intro to Django", slug="intro-to-django")
    topic = TopicFactory(slug="t1", content="hi")
    course.items.create(child=topic, order=0)

    client = Client()
    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200
    assert "Intro to Django" in response.content.decode()


@pytest.mark.django_db
@override_settings(
    COURSE_ACCESS_BACKEND="freedom_ls.course_applications.backends.ApplicationCourseAccessBackend"
)
def test_all_courses_free_course_row_shows_free_badge(mock_site_context):
    """A free course row shows a 'Free' access badge for anonymous users."""
    from freedom_ls.course_access.loader import get_course_access_backend

    # override_settings already activated by decorator; re-clear so the correct
    # backend is resolved (the autouse fixture clears before the decorator runs).
    get_course_access_backend.cache_clear()

    # Default access_config is free (no access_type set)
    course = CourseFactory(title="Free Course", slug="free-course")
    topic = TopicFactory(slug="t-free", content="content")
    course.items.create(child=topic, order=0)

    client = Client()
    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200
    body = response.content.decode()
    assert "Free" in body
    assert "By application" not in body


@pytest.mark.django_db
@override_settings(
    COURSE_ACCESS_BACKEND="freedom_ls.course_applications.backends.ApplicationCourseAccessBackend"
)
def test_all_courses_gated_course_row_shows_by_application_badge(mock_site_context):
    """An application-gated course row shows 'By application' badge for anonymous users."""
    from freedom_ls.course_access.loader import get_course_access_backend

    # override_settings already activated by decorator; re-clear so the correct
    # backend is resolved (the autouse fixture clears before the decorator runs).
    get_course_access_backend.cache_clear()

    gated_course = CourseFactory(
        title="Gated Course",
        slug="gated-course",
        access_config={"access_type": "application_gated"},
    )
    topic = TopicFactory(slug="t-gated", content="content")
    gated_course.items.create(child=topic, order=0)

    client = Client()
    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200
    body = response.content.decode()
    assert "By application" in body
    assert "Free" not in body


@pytest.mark.django_db
def test_all_courses_anonymous_not_registered_row_has_no_not_registered_eyebrow(
    mock_site_context,
):
    """Anonymous not-registered rows do not render the 'Not registered' eyebrow text."""
    CourseFactory(title="Some Course", slug="some-course")

    client = Client()
    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200
    assert "Not registered" not in response.content.decode()


@pytest.mark.django_db
def test_all_courses_authenticated_not_registered_row_has_no_not_registered_eyebrow(
    mock_site_context,
):
    """Authenticated users see no 'Not registered' eyebrow on unregistered rows."""
    from freedom_ls.accounts.factories import UserFactory

    CourseFactory(title="Some Course", slug="some-course")
    user = UserFactory()
    client = Client()
    client.force_login(user)

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200
    assert "Not registered" not in response.content.decode()


@pytest.mark.django_db
def test_all_courses_site_isolation(mock_site_context):
    """A course on another site is absent from the anonymous catalogue."""
    other_site = Site.objects.create(name="OtherSite", domain="other.example.com")

    # Course on our site (mock_site_context site)
    CourseFactory(title="Our Course", slug="our-course")

    # Course on another site — override the site after creation
    other_course = CourseFactory(title="Other Site Course", slug="other-site-course")
    other_course.site = other_site
    other_course.save()

    client = Client()
    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200
    body = response.content.decode()
    assert "Our Course" in body
    assert "Other Site Course" not in body


# Unit tests for the get_course_listing helper (Task A1).
#
# Tests cover every classification branch of the helper:
#   - not registered
#   - registered with 0% progress (CourseProgress row exists)
#   - registered with missing CourseProgress row (still 0% → Registered)
#   - in progress (>0%, completed_time is None)
#   - complete (completed_time set)
#   - cross-site isolation (a course on a different site must not appear)
#   - anonymous users respect filter_visible (hidden courses not leaked)


@pytest.mark.django_db
def test_unregistered_course_has_not_registered_status(mock_site_context):
    """A course with no registration is classified as NOT_REGISTERED with 0% progress."""
    user = UserFactory()
    course = CourseFactory()

    entries = get_course_listing(user)

    assert len(entries) == 1
    entry = entries[0]
    assert entry.course == course
    assert entry.status == CourseListingStatus.NOT_REGISTERED
    assert entry.progress_percentage == 0


@pytest.mark.django_db
def test_registered_zero_percent_course_has_registered_status(mock_site_context):
    """A registered course with a 0% CourseProgress row is classified as REGISTERED."""
    user = UserFactory()
    course = CourseFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    course_progress_record(course, user, progress_percentage=0)

    entries = get_course_listing(user)

    assert len(entries) == 1
    entry = entries[0]
    assert entry.course == course
    assert entry.status == CourseListingStatus.REGISTERED
    assert entry.progress_percentage == 0


@pytest.mark.django_db
def test_registered_missing_progress_row_has_registered_status(mock_site_context):
    """A registered course with no CourseProgress row is treated as 0% → REGISTERED."""
    user = UserFactory()
    course = CourseFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    # Deliberately no CourseProgressFactory call — row is absent.

    entries = get_course_listing(user)

    assert len(entries) == 1
    entry = entries[0]
    assert entry.course == course
    assert entry.status == CourseListingStatus.REGISTERED
    assert entry.progress_percentage == 0


@pytest.mark.django_db
def test_in_progress_course_has_in_progress_status(mock_site_context):
    """A registered course with >0% progress and no completed_time is IN_PROGRESS."""
    user = UserFactory()
    course = CourseFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    course_progress_record(course, user, progress_percentage=50, completed_time=None)

    entries = get_course_listing(user)

    assert len(entries) == 1
    entry = entries[0]
    assert entry.course == course
    assert entry.status == CourseListingStatus.IN_PROGRESS
    assert entry.progress_percentage == 50


@pytest.mark.django_db
def test_completed_course_has_complete_status(mock_site_context):
    """A registered course with completed_time set is classified as COMPLETE."""
    user = UserFactory()
    course = CourseFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    course_progress_record(
        course, user, progress_percentage=100, completed_time=timezone.now()
    )

    entries = get_course_listing(user)

    assert len(entries) == 1
    entry = entries[0]
    assert entry.course == course
    assert entry.status == CourseListingStatus.COMPLETE
    assert entry.progress_percentage == 100


@pytest.mark.django_db
def test_course_on_different_site_excluded_from_listing(mock_site_context):
    """A course belonging to a different site must not appear in the listing.

    This proves that cross-site data does not leak through get_all_courses(),
    get_course_registrations(), or the CourseProgress read.
    """
    user = UserFactory()
    current_site_course = CourseFactory()

    # Create a course on a completely different site (outside mock_site_context).
    other_site = SiteFactory(name="OtherSite")
    other_site_course = CourseFactory(site=other_site)

    entries = get_course_listing(user)

    entry_courses = [e.course for e in entries]
    assert current_site_course in entry_courses
    assert other_site_course not in entry_courses


@pytest.mark.django_db
def test_anonymous_listing_excludes_hidden_courses(mock_site_context):
    """The anonymous branch routes through filter_visible, so a hidden course
    is excluded while a published course is listed."""
    published = CourseFactory(visibility=CourseVisibility.PUBLISHED)
    hidden = CourseFactory(visibility=CourseVisibility.HIDDEN)

    entries = get_course_listing(AnonymousUser())

    entry_courses = [e.course for e in entries]
    assert published in entry_courses
    assert hidden not in entry_courses


@pytest.mark.django_db
def test_get_course_listing_returns_course_listing_entries(mock_site_context):
    """get_course_listing returns a list of CourseListingEntry instances."""
    user = UserFactory()
    CourseFactory()

    entries = get_course_listing(user)

    assert isinstance(entries, list)
    assert all(isinstance(e, CourseListingEntry) for e in entries)


@pytest.mark.django_db
def test_multiple_courses_all_classified_independently(mock_site_context):
    """With three courses in different states, each is classified correctly."""
    user = UserFactory()

    not_registered_course = CourseFactory()

    registered_course = CourseFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=registered_course)

    complete_course = CourseFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=complete_course)
    course_progress_record(
        complete_course, user, progress_percentage=100, completed_time=timezone.now()
    )

    entries = get_course_listing(user)
    by_course = {e.course.id: e for e in entries}

    assert (
        by_course[not_registered_course.id].status == CourseListingStatus.NOT_REGISTERED
    )
    assert by_course[registered_course.id].status == CourseListingStatus.REGISTERED
    assert by_course[complete_course.id].status == CourseListingStatus.COMPLETE


@pytest.mark.django_db
def test_anonymous_user_respects_visible_courses_filter(mock_site_context):
    """Anonymous branch of get_course_listing must honour the visible_courses argument.

    A backend that overrides filter_visible to hide a course must not leak that
    course to anonymous visitors. Previously the anonymous branch unconditionally
    iterated get_all_courses(), ignoring visible_courses entirely.
    """
    visible_course = CourseFactory()
    hidden_course = CourseFactory()

    # Simulate a backend whose filter_visible drops hidden_course.
    visible_qs: QuerySet[Course] = Course.objects.filter(pk=visible_course.pk)

    anon = AnonymousUser()
    entries = get_course_listing(anon, visible_courses=visible_qs)

    entry_courses = [e.course for e in entries]
    assert visible_course in entry_courses
    assert hidden_course not in entry_courses


@pytest.mark.django_db
def test_authenticated_listing_query_count_does_not_scale_with_courses(
    mock_site_context,
):
    """The authenticated listing must not issue registration queries per course.

    Regression guard: the access badge comes from the config-only
    backend.get_access_badge (no per-user queries), so the query count for a
    large catalogue must equal that of a small one.
    """
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    user = UserFactory()

    CourseFactory()
    with CaptureQueriesContext(connection) as few:
        get_course_listing(user)
    few_count = len(few.captured_queries)

    for _ in range(9):
        CourseFactory()
    with CaptureQueriesContext(connection) as many:
        get_course_listing(user)
    many_count = len(many.captured_queries)

    # 1 course vs 10 courses must issue the same number of queries — a per-course
    # backend.get_access would have added ~2 registration exists() queries each.
    assert many_count == few_count


# Tests for coming-soon / hidden visibility in the discovery listings (Task 4.2).
#
# Covers the dashboard "Available courses" grid and the all-courses row list:
#   * a coming-soon course appears in discovery as an ordinary card/row — a plain
#     link to the course detail page carrying a "Coming soon" chip — with NO
#     express-interest CTA and NO enrol control (the CTA lives only on the course
#     detail page).
#   * a hidden course is dropped from discovery for an unregistered user but
#     still appears on the dashboard for a registered user (registered lists
#     bypass filter_visible).
#   * the public home page (anonymous GET /) drops hidden courses while still
#     showing published and coming-soon courses (the anonymous filter_visible
#     branch excludes only HIDDEN).


@pytest.mark.django_db
def test_all_courses_coming_soon_is_plain_detail_link_no_cta(
    mock_site_context, course_with_topic, logged_in_client
):
    """A coming-soon course lists as an ordinary row: a "Coming soon" chip and a
    plain link to the course detail page, with no express-interest CTA."""
    course_with_topic(
        visibility=CourseVisibility.COMING_SOON, slug="cs", title="Coming Soon Course"
    )
    client = logged_in_client(UserFactory())

    response = client.get(reverse("learner_interface:courses"))
    body = response.content.decode()

    detail_url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": "cs"}
    )
    assert response.status_code == 200
    assert "Coming soon" in body
    assert f'href="{detail_url}"' in body
    assert EXPRESS_INTEREST_CTA not in body


@pytest.mark.django_db
def test_all_courses_coming_soon_no_cta_even_when_interested(
    mock_site_context, course_with_topic, logged_in_client
):
    """The listing never shows the express-interest CTA, even for a learner who
    has already expressed interest (that control lives only on the detail page)."""
    course = course_with_topic(
        visibility=CourseVisibility.COMING_SOON, slug="cs", title="Coming Soon Course"
    )
    user = UserFactory()
    CourseInterestFactory(user=user, course=course)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    body = response.content.decode()

    assert EXPRESS_INTEREST_CTA not in body


@pytest.mark.django_db
def test_all_courses_hidden_course_absent_for_unregistered(
    mock_site_context, course_with_topic, logged_in_client
):
    course_with_topic(
        visibility=CourseVisibility.HIDDEN, slug="hid", title="Hidden Course"
    )
    client = logged_in_client(UserFactory())

    response = client.get(reverse("learner_interface:courses"))

    assert "Hidden Course" not in response.content.decode()


@pytest.mark.django_db
def test_all_courses_hidden_course_absent_for_removed_learner(
    mock_site_context, course_with_topic, logged_in_client
):
    """A deactivated learner's active registration grants nothing, so filter_visible
    must drop the hidden course exactly as it would for an unregistered user."""
    course = course_with_topic(
        visibility=CourseVisibility.HIDDEN, slug="hid", title="Hidden Course"
    )
    learner = LearnerFactory(is_active=False)
    LearnerCourseRegistrationFactory(learner=learner, course=course, is_active=True)
    client = logged_in_client(learner.user)

    response = client.get(reverse("learner_interface:courses"))

    assert "Hidden Course" not in response.content.decode()


@pytest.mark.django_db
def test_all_courses_coming_soon_registered_keeps_registered_status(
    mock_site_context, course_with_topic, logged_in_client
):
    """A learner registered for a coming-soon course keeps their registered listing
    status — coming-soon exempts registered users, so no express-interest CTA."""
    course = course_with_topic(
        visibility=CourseVisibility.COMING_SOON, slug="cs", title="Coming Soon Course"
    )
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))
    body = response.content.decode()

    assert response.status_code == 200
    assert "Coming Soon Course" in body
    assert EXPRESS_INTEREST_CTA not in body


@pytest.mark.django_db
def test_dashboard_coming_soon_is_plain_detail_link_no_cta(
    mock_site_context, course_with_topic, logged_in_client
):
    """A coming-soon course lists as an ordinary card: a "Coming soon" chip and a
    plain link to the course detail page, with no express-interest CTA."""
    course_with_topic(
        visibility=CourseVisibility.COMING_SOON, slug="cs", title="Coming Soon Course"
    )
    client = logged_in_client(UserFactory())

    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    detail_url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": "cs"}
    )
    assert response.status_code == 200
    assert "Coming soon" in body
    assert f'href="{detail_url}"' in body
    assert EXPRESS_INTEREST_CTA not in body


@pytest.mark.django_db
def test_dashboard_coming_soon_no_cta_even_when_interested(
    mock_site_context, course_with_topic, logged_in_client
):
    """The dashboard never shows the express-interest CTA, even for a learner who
    has already expressed interest (that control lives only on the detail page)."""
    course = course_with_topic(
        visibility=CourseVisibility.COMING_SOON, slug="cs", title="Coming Soon Course"
    )
    user = UserFactory()
    CourseInterestFactory(user=user, course=course)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    assert EXPRESS_INTEREST_CTA not in body


@pytest.mark.django_db
def test_dashboard_recommended_coming_soon_is_plain_detail_link_no_cta(
    mock_site_context, course_with_topic, logged_in_client
):
    """A recommended coming-soon course renders as a plain detail-link card with a
    "Coming soon" chip and no express-interest CTA."""
    course = course_with_topic(
        visibility=CourseVisibility.COMING_SOON, slug="cs", title="Coming Soon Course"
    )
    user = UserFactory()
    RecommendedCourseFactory(user=user, course=course)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    detail_url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": "cs"}
    )
    assert "Coming soon" in body
    assert f'href="{detail_url}"' in body
    assert EXPRESS_INTEREST_CTA not in body


@pytest.mark.django_db
def test_dashboard_hidden_recommended_absent_for_unregistered(
    mock_site_context, course_with_topic, logged_in_client
):
    """A hidden recommended course must not leak as a card for an unregistered
    user — recommendations bypass the available-courses filter_visible pass, so
    the dashboard view must drop hidden-and-unregistered recommendations."""
    course = course_with_topic(
        visibility=CourseVisibility.HIDDEN, slug="hid", title="Hidden Recommended"
    )
    user = UserFactory()
    RecommendedCourseFactory(user=user, course=course)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))

    assert "Hidden Recommended" not in response.content.decode()


@pytest.mark.django_db
def test_dashboard_hidden_recommended_present_for_registered(
    mock_site_context, course_with_topic, logged_in_client
):
    """A hidden recommended course the user IS registered for still appears —
    the "registered keeps access" rule wins over the hidden exclusion."""
    course = course_with_topic(
        visibility=CourseVisibility.HIDDEN, slug="hid", title="Hidden Recommended"
    )
    user = UserFactory()
    RecommendedCourseFactory(user=user, course=course)
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))

    assert "Hidden Recommended" in response.content.decode()


@pytest.mark.django_db
def test_dashboard_hidden_absent_for_unregistered(
    mock_site_context, course_with_topic, logged_in_client
):
    course_with_topic(
        visibility=CourseVisibility.HIDDEN, slug="hid", title="Hidden Course"
    )
    client = logged_in_client(UserFactory())

    response = client.get(reverse("learner_interface:dashboard"))

    assert "Hidden Course" not in response.content.decode()


@pytest.mark.django_db
def test_dashboard_hidden_present_for_registered_user(
    mock_site_context, course_with_topic, logged_in_client
):
    course = course_with_topic(
        visibility=CourseVisibility.HIDDEN, slug="hid", title="Hidden Course"
    )
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))

    assert "Hidden Course" in response.content.decode()


@pytest.mark.django_db
def test_dashboard_shows_published_course_for_anonymous(
    mock_site_context, course_with_topic
):
    """Positive control: the anonymous public home page renders published courses
    in its discovery grid, so the hidden-course absence assertion below is
    meaningful (the grid is not simply empty)."""
    course_with_topic(
        visibility=CourseVisibility.PUBLISHED, slug="pub", title="Published Course"
    )

    response = Client().get(reverse("learner_interface:dashboard"))

    assert response.status_code == 200
    assert "Published Course" in response.content.decode()


@pytest.mark.django_db
def test_dashboard_hidden_absent_for_anonymous(mock_site_context, course_with_topic):
    """A hidden course must never appear on the public home page for an anonymous
    visitor — the anonymous filter_visible branch excludes HIDDEN."""
    course_with_topic(
        visibility=CourseVisibility.HIDDEN, slug="hid", title="Hidden Course"
    )

    response = Client().get(reverse("learner_interface:dashboard"))

    assert "Hidden Course" not in response.content.decode()


@pytest.mark.django_db
def test_dashboard_coming_soon_present_for_anonymous(
    mock_site_context, course_with_topic
):
    """A coming-soon course still appears on the public home page for an anonymous
    visitor, in the Coming soon section — the exclusion is specific to HIDDEN."""
    course = course_with_topic(
        visibility=CourseVisibility.COMING_SOON, slug="cs", title="Coming Soon Course"
    )

    response = Client().get(reverse("learner_interface:dashboard"))

    assert rendered_section(response, "coming-soon").courses == [course]
    assert "Coming Soon Course" in response.content.decode()


@pytest.mark.django_db
def test_all_courses_coming_soon_shows_no_chip_for_anonymous_with_override(
    mock_site_context, course_with_topic
):
    """Anonymous branch of get_course_listing: with the override on, a
    coming-soon course looks like an ordinary published course in the catalogue."""
    course_with_topic(
        visibility=CourseVisibility.COMING_SOON,
        slug="cs",
        title="Preview Launch Course",
    )

    with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True):
        response = Client().get(reverse("learner_interface:courses"))
    body = response.content.decode()

    assert response.status_code == 200
    assert "Preview Launch Course" in body
    assert "Coming soon" not in body


@pytest.mark.django_db
def test_all_courses_coming_soon_shows_no_chip_for_authenticated_with_override(
    mock_site_context, course_with_topic, logged_in_client
):
    """Authenticated branch of get_course_listing: with the override on, a
    coming-soon course looks like an ordinary published course in the catalogue."""
    course_with_topic(
        visibility=CourseVisibility.COMING_SOON,
        slug="cs",
        title="Preview Launch Course",
    )
    client = logged_in_client(UserFactory())

    with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True):
        response = client.get(reverse("learner_interface:courses"))
    body = response.content.decode()

    assert response.status_code == 200
    assert "Preview Launch Course" in body
    assert "Coming soon" not in body


@pytest.mark.django_db
def test_dashboard_available_coming_soon_shows_no_chip_with_override(
    mock_site_context, course_with_topic, logged_in_client
):
    """With the override on, nothing is coming soon: the course discovers as an
    ordinary card in Available courses, and no Coming soon section renders."""
    course = course_with_topic(
        visibility=CourseVisibility.COMING_SOON,
        slug="cs",
        title="Preview Launch Course",
    )
    client = logged_in_client(UserFactory())

    with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True):
        response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    assert response.status_code == 200
    assert rendered_section(response, "available").courses == [course]
    assert section_by_slug(response, "coming-soon") is None
    assert "Preview Launch Course" in body
    assert "Coming soon" not in body


@pytest.mark.django_db
def test_dashboard_recommended_coming_soon_shows_no_chip_with_override(
    mock_site_context, course_with_topic, logged_in_client
):
    """_annotate_recommendations: with the override on, a recommended coming-soon
    course's card carries no "Coming soon" chip."""
    course = course_with_topic(
        visibility=CourseVisibility.COMING_SOON,
        slug="cs",
        title="Preview Launch Course",
    )
    user = UserFactory()
    RecommendedCourseFactory(user=user, course=course)
    client = logged_in_client(user)

    with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True):
        response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    assert "Preview Launch Course" in body
    assert "Coming soon" not in body


# Tests for the three course-card variants and the course-detail view.
#
# Per project conventions: no CSS class assertions. We assert on
# content the user sees (course title, eyebrow text, "Next up:" line) and
# on which partial got included.


@pytest.fixture
def course_with_topics(mock_site_context):
    course = CourseFactory(title="Course X", slug="course-x")
    for i in range(3):
        topic = TopicFactory(title=f"Topic {i}", slug=f"topic-x-{i}", content="content")
        course.items.create(child=topic, order=i)
    return course


@pytest.mark.django_db
def test_registered_card_for_zero_progress(
    mock_site_context, course_with_topics, logged_in_client
):
    """A registered course with progress_percentage == 0 renders the
    Registered card variant, not the In progress one. The old ambiguous
    "Not started" label (shared with unregistered courses) is retired."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course_with_topics)
    # No progress => percentage stays 0.
    client = logged_in_client(user)
    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()
    assert 'data-testid="course-status-registered"' in body
    assert 'data-testid="course-status-in_progress"' not in body
    assert "Not started" not in body  # retired label


@pytest.mark.django_db
def test_registered_card_shows_empty_progress_bar(
    mock_site_context, course_with_topics, logged_in_client
):
    """The Registered card always renders an empty (0%) progress bar so it
    visually anchors next to in-progress cards in a mixed grid row."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course_with_topics)
    client = logged_in_client(user)
    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()
    assert "Registered" in body
    assert 'value="0"' in body
    assert "0%" in body


@pytest.mark.django_db
def test_in_progress_card_when_progress_above_zero(
    mock_site_context, course_with_topics, logged_in_client
):
    """A course whose first topic is complete (>0 progress) renders the
    In progress card with the Next up line."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course_with_topics)
    # Mark first topic complete to push progress >0%.
    first_topic = course_with_topics.children()[0]
    topic_completion(
        course_with_topics, user, first_topic, complete_time=timezone.now()
    )
    # Recompute progress on CourseProgress (the helper expects this row).
    course_progress_record(course_with_topics, user, progress_percentage=33)

    client = logged_in_client(user)
    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()
    assert 'data-testid="course-status-in_progress"' in body


@pytest.mark.django_db
def test_complete_card_for_completed_course(
    mock_site_context, course_with_topics, logged_in_client
):
    """A completed course renders the Completed eyebrow."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course_with_topics)
    course_progress_record(course_with_topics, user, completed_time=timezone.now())
    client = logged_in_client(user)
    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()
    assert "Completed" in body


@pytest.mark.django_db
def test_not_registered_card_shows_not_registered_label(
    mock_site_context, course_with_topics, logged_in_client
):
    """A recommended (unregistered) course on the dashboard shows the
    "Not registered" status — distinct from a registered-but-unstarted
    course — instead of the old ambiguous "Not started"."""
    user = UserFactory()
    RecommendedCourseFactory(user=user, course=course_with_topics)
    client = logged_in_client(user)
    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()
    assert "Not registered" in body
    assert "Not started" not in body


@pytest.mark.django_db
def test_course_detail_returns_200_for_authenticated_user(
    mock_site_context, course_with_topics, logged_in_client
):
    user = UserFactory()
    client = logged_in_client(user)
    response = client.get(
        reverse(
            "learner_interface:course_detail",
            kwargs={"course_slug": course_with_topics.slug},
        )
    )
    assert response.status_code == 200
    body = response.content.decode()
    assert course_with_topics.title in body
    # ToC items render.
    assert all(child.title in body for child in course_with_topics.children())


@pytest.mark.django_db
def test_course_detail_enrol_cta_links_to_initiate_course_access_when_unregistered(
    mock_site_context, course_with_topics, logged_in_client
):
    """The CTA for an unregistered user links to the initiate_course_access URL."""
    user = UserFactory()
    client = logged_in_client(user)
    response = client.get(
        reverse(
            "learner_interface:course_detail",
            kwargs={"course_slug": course_with_topics.slug},
        )
    )
    body = response.content.decode()
    register_url = reverse(
        "learner_interface:initiate_course_access",
        kwargs={"course_slug": course_with_topics.slug},
    )
    assert register_url in body


@pytest.mark.django_db
def test_course_detail_has_start_button_when_registered_zero_progress(
    mock_site_context, course_with_topics, logged_in_client
):
    """A registered learner with 0 progress lands on the detail page
    and sees a Start course button pointing to the first item."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course_with_topics)
    client = logged_in_client(user)
    response = client.get(
        reverse(
            "learner_interface:course_detail",
            kwargs={"course_slug": course_with_topics.slug},
        )
    )
    body = response.content.decode()
    first_item_url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course_with_topics.slug, "index": 1},
    )
    assert "Start course" in body
    assert first_item_url in body


def _detail_back_link_href(body: str) -> str | None:
    assert 'aria-label="Breadcrumb"' not in body
    anchors = re.findall(r"<a\b([^>]*)>(.*?)</a>", body, flags=re.DOTALL)
    texts = [re.sub(r"<[^>]+>", "", inner).strip() for _, inner in anchors]
    assert "All courses" not in texts
    for (attrs, _), text in zip(anchors, texts, strict=True):
        if text == "Back":
            href = re.search(r'href="([^"]*)"', attrs)
            return href.group(1) if href else None
    return None


@pytest.mark.django_db
def test_course_detail_offers_a_back_link_to_the_dashboard(
    mock_site_context, course_with_topics, logged_in_client
):
    client = logged_in_client(UserFactory())
    url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": course_with_topics.slug},
    )

    href = _detail_back_link_href(client.get(url).content.decode())

    assert href == reverse("learner_interface:dashboard")


@pytest.mark.django_db
def test_course_detail_offers_an_anonymous_visitor_a_back_link_to_the_dashboard(
    mock_site_context, course_with_topics
):
    url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": course_with_topics.slug},
    )

    href = _detail_back_link_href(Client().get(url).content.decode())

    assert href == reverse("learner_interface:dashboard")


@pytest.mark.django_db
def test_course_detail_renders_lesson_count_in_stats(
    mock_site_context, course_with_topics, logged_in_client
):
    """The detail page stats strip always shows the lesson count."""
    user = UserFactory()
    client = logged_in_client(user)
    response = client.get(
        reverse(
            "learner_interface:course_detail",
            kwargs={"course_slug": course_with_topics.slug},
        )
    )
    body = response.content.decode()
    # course_with_topics has 3 topics
    assert "3 lesson" in body


@pytest.mark.django_db
@pytest.mark.parametrize(
    "label", ["Beginner", "Intermediate", "Advanced", "All levels"]
)
def test_course_detail_omits_difficulty_when_not_set(
    mock_site_context, course_with_topics, label, logged_in_client
):
    """When difficulty is not set, no difficulty display value renders."""
    user = UserFactory()
    client = logged_in_client(user)
    response = client.get(
        reverse(
            "learner_interface:course_detail",
            kwargs={"course_slug": course_with_topics.slug},
        )
    )
    body = response.content.decode()
    assert label not in body


@pytest.mark.django_db
def test_course_detail_omits_duration_when_not_set(
    mock_site_context, course_with_topics, logged_in_client
):
    """When estimated_duration is not set, the detail page shows no duration."""
    user = UserFactory()
    client = logged_in_client(user)
    response = client.get(
        reverse(
            "learner_interface:course_detail",
            kwargs={"course_slug": course_with_topics.slug},
        )
    )
    body = response.content.decode()
    # The duration stat is omitted entirely — its "Duration" label never renders.
    assert "Duration" not in body


@pytest.mark.django_db
def test_course_detail_omits_learning_outcomes_section_when_not_set(
    mock_site_context, course_with_topics, logged_in_client
):
    """When learning_outcomes is empty, the 'What you'll learn' section is absent."""
    user = UserFactory()
    client = logged_in_client(user)
    response = client.get(
        reverse(
            "learner_interface:course_detail",
            kwargs={"course_slug": course_with_topics.slug},
        )
    )
    body = response.content.decode()
    assert "What you'll learn" not in body


@pytest.mark.django_db
def test_registered_card_does_not_link_to_register_url(
    mock_site_context, course_with_topics, logged_in_client
):
    """A registered learner's card never links to the registration URL —
    registering again would be a no-op redirect. Registered courses render
    the progress card (no preview modal), so the register link is absent."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course_with_topics)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    register_url = reverse(
        "learner_interface:initiate_course_access",
        kwargs={"course_slug": course_with_topics.slug},
    )
    assert register_url not in body


@pytest.mark.django_db
def test_registered_zero_progress_card_links_title_to_first_item(
    mock_site_context, course_with_topics, logged_in_client
):
    """A registered 0-progress course renders the progress card (not a modal):
    the "Registered" eyebrow, a 0% progress bar, and a title that links
    straight to the first course item via the "Next up" target."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course_with_topics)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    first_item_url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course_with_topics.slug, "index": 1},
    )
    assert "Registered" in body
    assert 'value="0"' in body
    assert first_item_url in body


@pytest.mark.django_db
def test_not_registered_card_links_to_course_detail(
    mock_site_context, course_with_topics, logged_in_client
):
    """A not-registered course card links to the course_detail URL (not a modal)."""
    user = UserFactory()
    RecommendedCourseFactory(user=user, course=course_with_topics)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": course_with_topics.slug},
    )
    assert detail_url in body


@pytest.mark.django_db
def test_registered_zero_progress_card_shows_details_link(
    mock_site_context, course_with_topics, logged_in_client
):
    """The Registered (0%) card includes an explicit "Details" link to
    course_detail, distinct from the progress-aware title link."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course_with_topics)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": course_with_topics.slug},
    )
    assert "Details" in body
    assert f'href="{detail_url}"' in body


@pytest.mark.django_db
def test_in_progress_card_shows_details_link(
    mock_site_context, course_with_topics, logged_in_client
):
    """The In-progress card includes an explicit "Details" link to
    course_detail."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course_with_topics)
    first_topic = course_with_topics.children()[0]
    topic_completion(
        course_with_topics, user, first_topic, complete_time=timezone.now()
    )
    course_progress_record(course_with_topics, user, progress_percentage=33)

    client = logged_in_client(user)
    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": course_with_topics.slug},
    )
    assert "Details" in body
    assert f'href="{detail_url}"' in body


@pytest.mark.django_db
def test_complete_card_shows_details_link(
    mock_site_context, course_with_topics, logged_in_client
):
    """The Completed card includes an explicit "Details" link to
    course_detail."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course_with_topics)
    course_progress_record(
        course_with_topics, user, progress_percentage=100, completed_time=timezone.now()
    )

    client = logged_in_client(user)
    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": course_with_topics.slug},
    )
    assert "Details" in body
    assert f'href="{detail_url}"' in body


@pytest.mark.django_db
def test_not_registered_card_shows_explicit_details_link(
    mock_site_context, course_with_topics, logged_in_client
):
    """The Not-registered card already stretches its title link to
    course_detail; an explicit "Details" affordance is also present and
    resolves to the identical URL (two occurrences of the same href)."""
    user = UserFactory()
    RecommendedCourseFactory(user=user, course=course_with_topics)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": course_with_topics.slug},
    )
    assert "Details" in body
    assert body.count(f'href="{detail_url}"') >= 2


@pytest.mark.django_db
def test_coming_soon_card_shows_details_link(mock_site_context, logged_in_client):
    """The Coming-soon card includes an explicit "Details" link to
    course_detail."""
    course = _coming_soon_course(slug="cs-details", title="Coming Soon Course")
    client = logged_in_client(UserFactory())

    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    detail_url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    assert "Details" in body
    assert f'href="{detail_url}"' in body


# Tests for the anonymous home page variant.
#
# They cover:
# - Anonymous GET / returns 200 (no login redirect)
# - Anonymous home renders the anonymous hero with a link to the catalogue
# - Anonymous home does NOT show authenticated-only content
# - Anonymous home offers login / sign-up routes (un-parameterised, no next=)
# - Anonymous GET / asks the backend for its panels, so a session holding
#   application drafts sees them and any other visitor sees none
# - Authenticated dashboard unchanged (hero absent for auth user)
#
# The assertions key on template names and structural hooks rather than on the
# copy itself. A downstream project is invited to shadow these templates whole,
# so their wording is not FLS's to pin.

ANONYMOUS_HERO_TEMPLATE = "learner_interface/partials/anonymous_hero.html"


@pytest.mark.django_db
def test_anonymous_dashboard_renders_the_anonymous_hero(mock_site_context):
    """Anonymous home page shows the hero in place of a personalised greeting."""
    client = Client()
    response = client.get(reverse("learner_interface:dashboard"))
    assert ANONYMOUS_HERO_TEMPLATE in [t.name for t in response.templates]


@pytest.mark.django_db
def test_anonymous_dashboard_contains_browse_all_courses_cta(mock_site_context):
    """The anonymous hero routes visitors to the course catalogue."""
    client = Client()
    response = client.get(reverse("learner_interface:dashboard"))
    courses_url = reverse("learner_interface:courses")
    assert ANONYMOUS_HERO_TEMPLATE in [t.name for t in response.templates]
    assert f'href="{courses_url}"' in response.content.decode()


@pytest.mark.django_db
def test_anonymous_dashboard_does_not_show_the_authenticated_greeting(
    mock_site_context,
):
    """Anonymous home page must not show the personalised greeting block."""
    client = Client()
    response = client.get(reverse("learner_interface:dashboard"))
    assert 'id="dashboard-greeting"' not in response.content.decode()


@pytest.mark.django_db
def test_anonymous_dashboard_does_not_show_in_progress_section(mock_site_context):
    """Anonymous home page must not show the 'In Progress' courses section."""
    client = Client()
    response = client.get(reverse("learner_interface:dashboard"))
    assert 'id="current-courses"' not in response.content.decode()


@pytest.mark.django_db
def test_anonymous_dashboard_does_not_show_learning_history(mock_site_context):
    """Anonymous home page must not show the 'Learning History' section."""
    client = Client()
    response = client.get(reverse("learner_interface:dashboard"))
    assert 'id="learning-history"' not in response.content.decode()


@pytest.mark.django_db
def test_anonymous_dashboard_does_not_show_unenrolled_placeholder(mock_site_context):
    """Anonymous home page must not show the no-registrations placeholder."""
    client = Client()
    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()
    assert 'data-testid="in-progress-empty-no-registrations"' not in body


@pytest.mark.django_db
def test_anonymous_dashboard_shows_login_link(mock_site_context):
    """Anonymous home page header offers a route to the login page."""
    client = Client()
    response = client.get(reverse("learner_interface:dashboard"))
    login_url = reverse("account_login")
    assert f'href="{login_url}"' in response.content.decode()


@pytest.mark.django_db
def test_anonymous_dashboard_shows_signup_when_allowed(mock_site_context):
    """Sign up route appears when the site allows signups."""
    SiteSignupPolicyFactory(allow_signups=True)
    client = Client()
    response = client.get(reverse("learner_interface:dashboard"))
    signup_url = reverse("account_signup")
    assert f'href="{signup_url}"' in response.content.decode()


@pytest.mark.django_db
def test_anonymous_dashboard_hides_signup_when_disallowed(mock_site_context):
    """Sign up route is hidden when the site disallows signups."""
    SiteSignupPolicyFactory(allow_signups=False)
    client = Client()
    response = client.get(reverse("learner_interface:dashboard"))
    signup_url = reverse("account_signup")
    assert f'href="{signup_url}"' not in response.content.decode()


@pytest.mark.django_db
def test_authenticated_dashboard_does_not_show_hero(mock_site_context):
    """Authenticated dashboard shows the greeting, never the anonymous hero."""
    user = UserFactory(first_name="Ada")
    client = Client()
    client.force_login(user)
    response = client.get(reverse("learner_interface:dashboard"))
    assert 'id="dashboard-greeting"' in response.content.decode()
    assert ANONYMOUS_HERO_TEMPLATE not in [t.name for t in response.templates]


needs_course_applications = pytest.mark.skipif(
    app_not_installed("freedom_ls.course_applications"),
    reason="course_applications not installed",
)

_APPLICANT_DETAILS = {
    "email": "ada@example.com",
    "first_name": "Ada",
    "last_name": "Lovelace",
}


def _gated_form_course(title: str) -> Course:
    from freedom_ls.form_engine.factories import FormFactory
    from freedom_ls.form_engine.models import FormStrategy

    return cast(
        Course,
        CourseFactory(
            title=title,
            access_config={"access_type": "application_gated"},
            application_form=FormFactory(strategy=FormStrategy.UNSCORED),
        ),
    )


def _post_applicant_details(client: Client, course: Course) -> HttpResponse:
    return cast(
        HttpResponse,
        client.post(
            reverse(
                "course_applications:applicant_details",
                kwargs={"course_slug": course.slug},
            ),
            _APPLICANT_DETAILS,
        ),
    )


def _start_anonymous_application(client: Client, course: Course) -> str:
    """Post the details step for the course and return the new application's pk."""
    response = _post_applicant_details(client, course)
    return str(re.findall(r"[0-9a-f-]{36}", response["Location"])[0])


@needs_course_applications
@pytest.mark.django_db
def test_anonymous_dashboard_lists_the_drafts_the_session_holds(
    mock_site_context, settings
):
    settings.REQUIRE_TERMS_ACCEPTANCE = False
    first = _gated_form_course("Cartography")
    second = _gated_form_course("Metallurgy")
    client = Client()
    _start_anonymous_application(client, first)
    _start_anonymous_application(client, second)

    body = client.get(reverse("learner_interface:dashboard")).content.decode()

    assert "Your applications" in body
    assert "Cartography" in body
    assert "Metallurgy" in body


@needs_course_applications
@pytest.mark.django_db
def test_anonymous_dashboard_draft_row_links_details_to_its_status_url(
    mock_site_context, settings
):
    settings.REQUIRE_TERMS_ACCEPTANCE = False
    client = Client()
    pk = _start_anonymous_application(client, _gated_form_course("Cartography"))

    body = client.get(reverse("learner_interface:dashboard")).content.decode()

    status_url = reverse("course_applications:status", kwargs={"pk": pk})
    assert "Details" in body
    assert "Continue application" not in body
    assert f'href="{status_url}"' in body


@needs_course_applications
@pytest.mark.django_db
def test_anonymous_dashboard_shows_no_name_or_email_of_the_applicant(
    mock_site_context, settings
):
    settings.REQUIRE_TERMS_ACCEPTANCE = False
    client = Client()
    _start_anonymous_application(client, _gated_form_course("Cartography"))

    body = client.get(reverse("learner_interface:dashboard")).content.decode()

    assert "Ada" not in body
    assert "ada@example.com" not in body


@needs_course_applications
@pytest.mark.django_db
def test_anonymous_dashboard_without_a_session_map_shows_no_applications_heading(
    mock_site_context,
):
    body = Client().get(reverse("learner_interface:dashboard")).content.decode()

    assert "Your applications" not in body


@needs_course_applications
@pytest.mark.django_db
def test_anonymous_dashboard_omits_a_submitted_application(mock_site_context, settings):
    settings.REQUIRE_TERMS_ACCEPTANCE = False
    course = CourseFactory(
        title="Cartography", access_config={"access_type": "application_gated"}
    )
    client = Client()
    _post_applicant_details(client, course)

    body = client.get(reverse("learner_interface:dashboard")).content.decode()

    assert "Your applications" not in body


@needs_course_applications
@pytest.mark.django_db
def test_paging_the_applications_panel_returns_the_panel_alone(
    mock_site_context, logged_in_client
):
    """A swap of the panel's own page never pays for, or carries, the rest of the dashboard."""
    client = logged_in_client(UserFactory())
    # Applying to a gated course without a form submits the application outright.
    for title in ("Cartography", "Metallurgy", "Astronomy", "Botany"):
        course = CourseFactory(
            title=title, access_config={"access_type": "application_gated"}
        )
        client.post(
            reverse("course_applications:apply", kwargs={"course_slug": course.slug})
        )

    response = client.get(
        reverse("learner_interface:dashboard") + "?page_applications=2",
        HTTP_HX_REQUEST="true",
        HTTP_HX_TARGET="applications-page",
    )
    body = response.content.decode()

    assert response.status_code == 200
    assert 'id="applications-page"' in body
    assert "<h1" not in body
    assert 'id="section-page-available"' not in body
    # Newest first, three per page: the oldest application alone fills page two.
    assert "Cartography" in body
    assert "Botany" not in body
    assert 'id="applications-status"' in body
    assert 'hx-swap-oob="true"' in body
    assert "Your applications: showing 4 to 4 of 4" in body


# Measured with three registered courses; the next-up walk still fetches each
# course's own progress maps, and each course's access decision checks its
# audience, so the count grows with registrations, but never re-resolves the
# record the listing already holds. Counted with the ContentType and Site caches
# cleared, so the number does not depend on which tests ran first.
ALL_COURSES_MAX_QUERIES = 40


def _clear_process_caches() -> None:
    """Empty the ContentType and Site caches so a query count holds in any test order."""
    ContentType.objects.clear_cache()
    Site.objects.clear_cache()


def _three_registered_courses_with_topics(user: User) -> None:
    for letter in "ABC":
        course = CourseFactory(
            title=f"Course {letter}", slug=f"course-{letter.lower()}"
        )
        course.items.create(child=TopicFactory(content="content"), order=0)
        LearnerCourseRegistrationFactory(learner__user=user, course=course)


@pytest.mark.django_db
def test_all_courses_resolves_each_registered_courses_progress_once(
    mock_site_context, logged_in_client
):
    """The listing resolves every record in bulk; the next-up walk reuses them."""
    from unittest.mock import patch

    user = UserFactory()
    _three_registered_courses_with_topics(user)
    client = logged_in_client(user)

    with patch("freedom_ls.learner_interface.utils.course_progress_for") as resolve_one:
        response = client.get(reverse("learner_interface:courses"))

    assert response.status_code == 200
    resolve_one.assert_not_called()
    assert response.content.decode().count("Next up:") >= 3


@pytest.mark.django_db
def test_all_courses_query_count_stays_within_budget(
    mock_site_context, logged_in_client, django_assert_max_num_queries
):
    user = UserFactory()
    _three_registered_courses_with_topics(user)
    client = logged_in_client(user)
    _clear_process_caches()

    with django_assert_max_num_queries(ALL_COURSES_MAX_QUERIES):
        response = client.get(reverse("learner_interface:courses"))

    assert response.status_code == 200


@pytest.mark.django_db
def test_all_courses_row_names_the_single_organisation(mock_site_context):
    owned = CourseFactory(title="Owned course", audience=CourseAudience.PUBLIC)
    owned.organisations.add(OrganisationFactory(name="Owner Academy"))

    response = Client().get(reverse("learner_interface:courses"))

    assert "Owner Academy" in response.content.decode()


@pytest.mark.django_db
def test_all_courses_row_names_no_organisation_for_a_course_with_several(
    mock_site_context,
):
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(
        OrganisationFactory(name="First Academy"),
        OrganisationFactory(name="Second Academy"),
    )

    html = Client().get(reverse("learner_interface:courses")).content.decode()

    assert "First Academy" not in html
    assert "Second Academy" not in html


@pytest.mark.django_db
def test_all_courses_row_names_no_organisation_for_the_default_organisation(
    mock_site_context,
):
    default = get_default_organisation(mock_site_context)
    default.name = "Site Default Academy"
    default.save()
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(default)

    html = Client().get(reverse("learner_interface:courses")).content.decode()

    assert "Site Default Academy" not in html


@pytest.mark.django_db
def test_all_courses_rows_name_no_study_organisation(
    mock_site_context, logged_in_client
):
    user = UserFactory()
    studied = CourseFactory(title="Studied course")
    LearnerCourseRegistrationFactory(
        learner__user=user,
        learner__organisation=OrganisationFactory(name="Study Academy"),
        course=studied,
    )
    course_progress_record(studied, user)

    response = logged_in_client(user).get(reverse("learner_interface:courses"))

    html = response.content.decode()
    assert "Studied course" in html
    assert "Study Academy" not in html


@pytest.mark.django_db
def test_all_courses_row_shows_the_byline(mock_site_context):
    course = CourseFactory(audience=CourseAudience.PUBLIC, difficulty="advanced")
    course.organisations.add(OrganisationFactory(name="Owner Academy"))

    html = Client().get(reverse("learner_interface:courses")).content.decode()

    assert html.count('data-testid="organisation-byline"') == 1


@pytest.mark.django_db
def test_all_courses_row_shows_the_difficulty(mock_site_context):
    course = CourseFactory(audience=CourseAudience.PUBLIC, difficulty="advanced")
    course.organisations.add(OrganisationFactory(name="Owner Academy"))

    html = Client().get(reverse("learner_interface:courses")).content.decode()

    assert "Advanced" in html


@pytest.mark.django_db
def test_all_courses_row_without_organisation_or_difficulty_shows_neither(
    mock_site_context,
):
    CourseFactory(audience=CourseAudience.PUBLIC, difficulty="")

    html = Client().get(reverse("learner_interface:courses")).content.decode()

    assert 'data-testid="organisation-byline"' not in html
    assert "Beginner" not in html
    assert "Advanced" not in html


@pytest.mark.django_db
def test_all_courses_row_with_an_empty_eyebrow_draws_no_eyebrow_line(
    mock_site_context, logged_in_client
):
    # Signed in and not registered, so no status chip or access badge; free,
    # with no organisation or difficulty, so nothing on the left either.
    CourseFactory(audience=CourseAudience.PUBLIC, difficulty="")

    html = logged_in_client(UserFactory()).get(reverse("learner_interface:courses"))

    assert "items-start justify-between" not in html.content.decode()


@pytest.mark.django_db
def test_all_courses_row_with_a_difficulty_draws_the_eyebrow_line(
    mock_site_context, logged_in_client
):
    CourseFactory(audience=CourseAudience.PUBLIC, difficulty="advanced")

    html = logged_in_client(UserFactory()).get(reverse("learner_interface:courses"))

    assert "items-start justify-between" in html.content.decode()


@pytest.mark.django_db
def test_all_courses_details_link_name_ends_with_the_course_title(mock_site_context):
    CourseFactory(audience=CourseAudience.PUBLIC, title="Zebra Handling")

    html = Client().get(reverse("learner_interface:courses")).content.decode()

    assert re.search(
        r"Details\s*<span class=\"sr-only\"> for Zebra Handling</span>", html
    )


STATUS_CHIP = re.compile(
    r'<span[^>]*class="[^"]*\bchip\b[^"]*"[^>]*data-testid="course-status-[^"]*"'
    r'|<span[^>]*data-testid="course-status-[^"]*"[^>]*class="[^"]*\bchip\b[^"]*"'
)


def _registered_course_row_html(logged_in_client) -> str:
    user = UserFactory()
    course = CourseFactory(title="Registered course")
    LearnerCourseRegistrationFactory(
        learner__user=user,
        learner__organisation=OrganisationFactory(),
        course=course,
    )
    course_progress_record(course, user)
    response = cast(
        HttpResponse, logged_in_client(user).get(reverse("learner_interface:courses"))
    )
    return response.content.decode()


def _priced_row_html() -> str:
    CourseFactory(
        audience=CourseAudience.PUBLIC,
        price_kind="fixed",
        price_amount=Decimal("1499.00"),
        price_currency="ZAR",
    )
    return Client().get(reverse("learner_interface:courses")).content.decode()


@pytest.mark.django_db
def test_all_courses_row_shows_its_status_as_one_chip(
    mock_site_context, logged_in_client
):
    html = _registered_course_row_html(logged_in_client)

    assert len(STATUS_CHIP.findall(html)) == 1


@pytest.mark.django_db
def test_all_courses_row_status_chip_holds_the_status_icon(
    mock_site_context, logged_in_client
):
    html = _registered_course_row_html(logged_in_client)

    chip = re.search(
        r'data-testid="course-status-[^"]*".*?(?:In progress|Registered)',
        html,
        re.DOTALL,
    )
    assert chip is not None
    assert "<svg" in chip.group(0)


@pytest.mark.django_db
def test_all_courses_row_shows_the_price_once(mock_site_context):
    html = _priced_row_html()

    assert html.count('data-testid="course-price"') == 1


@pytest.mark.django_db
def test_all_courses_row_shows_the_price_as_a_chip(mock_site_context):
    html = _priced_row_html()

    assert re.search(
        r'class="[^"]*\bchip-muted\b[^"]*"[^>]*>\s*<span data-testid="course-price"',
        html,
    )


@pytest.mark.django_db
def test_all_courses_row_shows_the_price_line_nowhere(mock_site_context):
    html = _priced_row_html()

    assert '<p class="text-sm font-semibold">' not in html


@pytest.mark.django_db
@time_machine.travel(
    datetime.datetime(2026, 9, 1, 10, 0, tzinfo=datetime.UTC), tick=False
)
def test_all_courses_row_says_access_ended_and_links_to_the_detail_page(
    mock_site_context, logged_in_client
):
    user = UserFactory()
    course = CourseFactory(time_limit_days=30)
    course.items.create(child=TopicFactory(), order=0)
    CourseDeadlineConfigFactory(course=course, end_course_access="on")
    course_progress_record(
        course,
        user,
        created_at=datetime.datetime(2026, 3, 1, 10, 0, tzinfo=datetime.UTC),
    )

    response = logged_in_client(user).get(reverse("learner_interface:courses"))

    html = response.content.decode()
    detail = reverse("learner_interface:course_detail", args=[course.slug])
    home = reverse("learner_interface:course_home", args=[course.slug])
    assert 'data-testid="course-status-access_ended"' in html
    assert f'href="{detail}"' in html
    assert f'href="{home}"' not in html
    assert "Next up" not in html


def _paused_all_courses_page(
    logged_in_client, **pause_fields
) -> tuple[CourseFactory, str]:
    user = UserFactory()
    course = CourseFactory()
    course.items.create(child=TopicFactory(), order=0)
    record = course_progress_record(course, user)
    CoursePauseFactory(course_progress=record, **pause_fields)
    response = logged_in_client(user).get(reverse("learner_interface:courses"))
    return course, response.content.decode()


@pytest.mark.django_db
@time_machine.travel(
    datetime.datetime(2026, 9, 1, 10, 0, tzinfo=datetime.UTC), tick=False
)
def test_all_courses_row_says_paused_until_the_planned_resume(
    mock_site_context, logged_in_client
):
    _course, html = _paused_all_courses_page(
        logged_in_client,
        started_at=datetime.datetime(2026, 8, 31, 10, 0, tzinfo=datetime.UTC),
        planned_resume_on=datetime.date(2026, 12, 12),
    )

    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
    assert 'data-testid="course-status-paused"' in html
    assert "Paused until 12 Dec" in text
    assert "Paused until 12 Dec," not in text


@pytest.mark.django_db
@time_machine.travel(
    datetime.datetime(2026, 9, 1, 10, 0, tzinfo=datetime.UTC), tick=False
)
def test_all_courses_row_without_a_planned_resume_says_paused(
    mock_site_context, logged_in_client
):
    _course, html = _paused_all_courses_page(
        logged_in_client,
        started_at=datetime.datetime(2026, 8, 31, 10, 0, tzinfo=datetime.UTC),
    )

    assert 'data-testid="course-status-paused"' in html
    assert "Paused until" not in html


@pytest.mark.django_db
def test_all_courses_paused_row_links_to_the_detail_page_with_no_next_up(
    mock_site_context, logged_in_client
):
    course, html = _paused_all_courses_page(logged_in_client)

    detail = reverse("learner_interface:course_detail", args=[course.slug])
    home = reverse("learner_interface:course_home", args=[course.slug])
    assert f'href="{detail}"' in html
    assert f'href="{home}"' not in html
    assert "Next up" not in html


# A paused course adds one fixed read of the record's pauses and the site zone it needs,
# whatever the number of paused courses; the paused courses skip the next-up walk.
ALL_COURSES_WITH_PAUSES_MAX_QUERIES = ALL_COURSES_MAX_QUERIES + 3


@pytest.mark.django_db
def test_all_courses_query_count_holds_with_a_paused_course_among_several(
    mock_site_context, logged_in_client, django_assert_max_num_queries
):
    user = UserFactory()
    _three_registered_courses_with_topics(user)
    for slug in ("course-a", "course-b"):
        CoursePauseFactory(
            course_progress=course_progress_record(Course.objects.get(slug=slug), user)
        )
    client = logged_in_client(user)
    _clear_process_caches()

    with django_assert_max_num_queries(ALL_COURSES_WITH_PAUSES_MAX_QUERIES):
        response = client.get(reverse("learner_interface:courses"))

    assert 'data-testid="course-status-paused"' in response.content.decode()
