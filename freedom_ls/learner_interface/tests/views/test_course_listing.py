"""Tests for the course listing pages: the all-courses page, the course cards and the anonymous home page."""

from __future__ import annotations

import datetime
import re
from decimal import Decimal
from typing import cast

import lxml.html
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
from freedom_ls.content_engine.course_accent import PALETTE
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, CourseAudience, CourseVisibility
from freedom_ls.course_access.loader import get_course_access_backend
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


def _listed(response: HttpResponse, course: Course) -> Course:
    """This course as the all-courses view put it in its context."""
    [listed] = [c for c in response.context["all_courses"] if c.pk == course.pk]
    return cast(Course, listed)


def _stat_values(html: str, stat: str) -> list[str]:
    """The value shown in the named cell of the hero's stats strip, if it has one."""
    return [
        " ".join(cell.cssselect("p")[1].text_content().split())
        for cell in lxml.html.fromstring(html).cssselect(
            f'[data-testid="course-stat-{stat}"]'
        )
    ]


@pytest.mark.django_db
def test_all_courses_registered_unstarted_row_shows_zero_progress_and_a_details_link(
    mock_site_context, courses, logged_in_client
):
    """The shared <c-course-progress-bar> uses a native <progress>, which exposes
    its value to assistive tech through the value attribute. The details link is
    there in addition to the progress-linked title."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=courses[0])
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))

    assert response.status_code == 200
    assert _listed(response, courses[0]).progress_percentage == 0
    body = response.content.decode()
    assert "<progress" in body
    assert 'value="0"' in body
    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": courses[0].slug},
    )
    assert body.count(f'href="{detail_url}"') == 1


@pytest.mark.django_db
def test_all_courses_offers_a_button_only_on_the_course_the_learner_has_started(
    mock_site_context, logged_in_client
):
    user = UserFactory()
    started = CourseFactory(title="Course A", slug="course-a")
    started.items.create(child=TopicFactory(), order=0)
    CourseFactory(title="Course B", slug="course-b")
    course_progress_record(started, user, progress_percentage=40)

    response = logged_in_client(user).get(reverse("learner_interface:courses"))

    page = lxml.html.fromstring(response.content.decode())
    [button] = page.cssselect('[data-testid="course-primary-button"]')
    [row] = button.xpath("ancestor::article")
    [title_link] = row.cssselect("h3 a")
    assert button.get("data-action") == "continue"
    assert button.get("href") == title_link.get("href")
    assert button.get("href") == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": started.slug, "index": 1},
    )


@pytest.mark.django_db
def test_all_courses_lists_unregistered_courses_in_title_order_linking_to_their_detail_pages(
    mock_site_context, courses, logged_in_client
):
    """A not-registered row links to the detail page from its stretched title and
    from its details link, and shows no status and no progress bar."""
    # Created last, so creation order and title order differ.
    first_by_title = CourseFactory(title="Course 0", slug="course-0")
    client = logged_in_client(UserFactory())

    response = client.get(reverse("learner_interface:courses"))

    assert response.status_code == 200
    listed = list(response.context["all_courses"])
    assert [c.pk for c in listed] == [c.pk for c in [first_by_title, *courses]]
    assert all(c.accent_slot_key in PALETTE for c in listed)
    body = response.content.decode()
    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": courses[0].slug},
    )
    assert body.count(f'href="{detail_url}"') == 2
    assert 'data-testid="course-status-not_registered"' not in body
    assert "<progress" not in body
    title = lxml.html.fromstring(body).findtext(".//title")
    assert mock_site_context.name in title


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
    """Each enrolled state renders its own status, so a registered-but-unstarted
    course is distinguishable from an unregistered one, which shows no status at
    all."""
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

    assert 'data-testid="course-status-not_registered"' not in body
    for status in ("registered", "in_progress", "complete"):
        assert body.count(f'data-testid="course-status-{status}"') == 1


@pytest.mark.django_db
def test_all_courses_registered_row_links_to_next_up_item_and_names_it(
    mock_site_context, logged_in_client
):
    """A registered row's title links to its first item and names it as next up."""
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
    assert _listed(response, course).next_up_title == "Opening topic"
    assert "Opening topic" in body


@pytest.mark.django_db
def test_all_courses_next_up_names_the_page_inside_a_part_not_the_part(
    mock_site_context, logged_in_client
):
    """A course that opens with a part names the part's first page as next up."""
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

    assert _listed(response, course).next_up_title == "Page in part"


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
    assert _listed(response, course).next_up_title == "Current topic"


@pytest.mark.django_db
def test_all_courses_registered_course_without_items_links_to_course_home(
    mock_site_context, logged_in_client
):
    """With nothing to resume, a registered row's title links to the course home, and
    the row has no button."""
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
    assert _listed(response, course).next_up_title == ""
    assert 'data-testid="course-primary-button"' not in body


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
def test_all_courses_complete_row_links_to_finish_and_detail_with_no_progress_bar(
    mock_site_context, courses, logged_in_client
):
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
    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": courses[0].slug},
    )
    body = response.content.decode()
    assert finish_url in body
    assert body.count(f'href="{detail_url}"') == 1
    # The other two courses are unregistered, so no row has a bar.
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
def test_all_courses_coming_soon_row_has_details_link(mock_site_context):
    """A coming-soon row renders a second link in addition to the stretched
    title link."""
    course = _coming_soon_course(slug="cs-row", title="Coming Soon Row Course")
    client = Client()

    response = client.get(reverse("learner_interface:courses"))
    assert response.status_code == 200

    detail_url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    body = response.content.decode()
    assert body.count(f'href="{detail_url}"') == 2


@pytest.mark.django_db
def test_all_courses_lists_courses_to_an_anonymous_visitor_with_named_details_links(
    mock_site_context, courses
):
    response = Client().get(reverse("learner_interface:courses"))

    assert response.status_code == 200
    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": courses[0].slug},
    )
    body = response.content.decode()
    assert courses[0].title in body
    assert body.count(f'href="{detail_url}"') == 2
    assert 'data-testid="course-status-not_registered"' not in body
    assert re.search(rf'<span class="sr-only">[^<]*{courses[0].title}</span>', body)


@pytest.mark.django_db
@override_settings(
    COURSE_ACCESS_BACKEND="freedom_ls.course_applications.backends.ApplicationCourseAccessBackend"
)
def test_all_courses_free_course_row_shows_free_badge(mock_site_context):
    """A free course row shows the backend's free access badge to anonymous users."""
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
    badge = _listed(response, course).access_badge
    assert badge == get_course_access_backend().get_access_badge(course=course)
    assert badge.label in body


@pytest.mark.django_db
@override_settings(
    COURSE_ACCESS_BACKEND="freedom_ls.course_applications.backends.ApplicationCourseAccessBackend"
)
def test_all_courses_gated_course_row_shows_by_application_badge(mock_site_context):
    """An application-gated course row shows the backend's gated badge to
    anonymous users."""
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
    backend = get_course_access_backend()
    badge = _listed(response, gated_course).access_badge
    assert badge == backend.get_access_badge(course=gated_course)
    assert badge != backend.get_access_badge(course=CourseFactory())
    assert badge.label in body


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


# Unit tests for the get_course_listing helper.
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


# Tests for coming-soon / hidden visibility in the discovery listings.
#
# A coming-soon course appears as an ordinary card or row with no express-interest
# control, which lives only on the course detail page. A hidden course is dropped
# for an unregistered user but kept for a registered one, because registered
# lists bypass filter_visible.


@pytest.mark.django_db
def test_all_courses_coming_soon_is_plain_detail_link_no_cta(
    mock_site_context, course_with_topic, logged_in_client
):
    """A coming-soon course lists as an ordinary row: a coming-soon chip and a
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
    assert 'data-testid="course-status-coming_soon"' in body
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
    """A coming-soon course lists as an ordinary card: a coming-soon chip, links to
    the course detail page from its title and its details link, and no
    express-interest CTA. Its section links to the whole catalogue."""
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
    assert 'data-testid="course-status-coming_soon"' in body
    # Twice in the card grid and twice in the row list.
    assert body.count(f'href="{detail_url}"') == 4
    assert EXPRESS_INTEREST_CTA not in body
    assert rendered_section(response, "coming-soon").browse_all_url == reverse(
        "learner_interface:courses"
    )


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
    coming-soon chip and no express-interest CTA."""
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
    assert 'data-testid="course-status-coming_soon"' in body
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
def test_dashboard_hidden_absent_for_anonymous(mock_site_context, course_with_topic):
    """A hidden course must never appear on the public home page for an anonymous
    visitor. The anonymous filter_visible branch excludes HIDDEN."""
    course_with_topic(
        visibility=CourseVisibility.HIDDEN, slug="hid", title="Hidden Course"
    )

    response = Client().get(reverse("learner_interface:dashboard"))

    assert "Hidden Course" not in response.content.decode()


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
    assert 'data-testid="course-status-coming_soon"' not in body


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
    assert 'data-testid="course-status-coming_soon"' not in body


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
    assert 'data-testid="course-status-coming_soon"' not in body


@pytest.mark.django_db
def test_dashboard_recommended_coming_soon_shows_no_chip_with_override(
    mock_site_context, course_with_topic, logged_in_client
):
    """_annotate_recommendations: with the override on, a recommended coming-soon
    course's card carries no coming-soon chip."""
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
    assert 'data-testid="course-status-coming_soon"' not in body


@pytest.fixture
def course_with_topics(mock_site_context):
    course = CourseFactory(title="Course X", slug="course-x")
    for i in range(3):
        topic = TopicFactory(title=f"Topic {i}", slug=f"topic-x-{i}", content="content")
        course.items.create(child=topic, order=i)
    return course


@pytest.mark.django_db
def test_registered_zero_progress_card_links_to_the_first_item_and_the_detail_page(
    mock_site_context, course_with_topics, logged_in_client
):
    """A registered course with no progress renders the Registered card with an
    empty progress bar, so it anchors next to in-progress cards in a mixed grid
    row. It never links to registration, which would be a no-op redirect."""
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course_with_topics)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    url_kwargs = {"course_slug": course_with_topics.slug}
    first_item_url = reverse(
        "learner_interface:view_course_item", kwargs={**url_kwargs, "index": 1}
    )
    detail_url = reverse("learner_interface:course_detail", kwargs=url_kwargs)
    register_url = reverse(
        "learner_interface:initiate_course_access", kwargs=url_kwargs
    )
    assert 'data-testid="course-status-registered"' in body
    assert 'data-testid="course-status-in_progress"' not in body
    assert 'value="0"' in body
    assert "0%" in body
    assert first_item_url in body
    assert body.count(f'href="{detail_url}"') == 2
    assert register_url not in body


@pytest.mark.django_db
def test_in_progress_card_when_progress_above_zero(
    mock_site_context, course_with_topics, logged_in_client
):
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
    assert 'data-testid="course-status-in_progress"' in body
    assert body.count(f'href="{detail_url}"') == 2


@pytest.mark.django_db
def test_complete_card_for_completed_course(
    mock_site_context, course_with_topics, logged_in_client
):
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
    assert 'data-testid="course-status-complete"' in body
    assert body.count(f'href="{detail_url}"') == 2


@pytest.mark.django_db
def test_not_registered_card_shows_its_status_and_links_to_course_detail(
    mock_site_context, course_with_topics, logged_in_client
):
    """A recommended (unregistered) course is told apart from a
    registered-but-unstarted one."""
    user = UserFactory()
    RecommendedCourseFactory(user=user, course=course_with_topics)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))
    body = response.content.decode()

    detail_url = reverse(
        "learner_interface:course_detail",
        kwargs={"course_slug": course_with_topics.slug},
    )
    assert 'data-testid="course-status-not_registered"' in body
    # The title link and the details link, in the card grid and in the row list.
    assert body.count(f'href="{detail_url}"') == 4


@pytest.mark.django_db
def test_course_detail_for_an_unregistered_learner(
    mock_site_context, course_with_topics, logged_in_client
):
    client = logged_in_client(UserFactory())
    url_kwargs = {"course_slug": course_with_topics.slug}

    response = client.get(reverse("learner_interface:course_detail", kwargs=url_kwargs))

    assert response.status_code == 200
    body = response.content.decode()
    assert course_with_topics.title in body
    assert all(child.title in body for child in course_with_topics.children())
    title = lxml.html.fromstring(body).findtext(".//title")
    assert title.strip() == course_with_topics.title
    assert (
        reverse("learner_interface:initiate_course_access", kwargs=url_kwargs) in body
    )
    assert _detail_back_link_href(body) == reverse("learner_interface:dashboard")
    assert response.context["lesson_count"] == 3
    [lessons] = _stat_values(body, "lessons")
    assert lessons.startswith("3 ")
    assert _stat_values(body, "level") == []
    assert _stat_values(body, "duration") == []
    assert 'data-testid="course-learning-outcomes"' not in body


@pytest.mark.django_db
def test_course_detail_has_start_button_when_registered_zero_progress(
    mock_site_context, course_with_topics, logged_in_client
):
    """A registered learner with 0 progress lands on the detail page
    and sees a button pointing to the first item."""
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
    assert response.context["start_url"] == first_item_url
    assert response.context["cta_label"]
    assert f'href="{first_item_url}"' in body


def _detail_back_link_href(body: str) -> str | None:
    assert 'aria-label="Breadcrumb"' not in body
    [link] = lxml.html.fromstring(body).cssselect('a[x-data="historyBackLink"]')
    return str(link.get("href"))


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
def test_course_detail_shows_the_optional_details_when_set(
    mock_site_context, logged_in_client
):
    course = CourseFactory(
        difficulty="beginner",
        estimated_duration=datetime.timedelta(hours=2),
        learning_outcomes=["Tie a bowline"],
    )

    response = logged_in_client(UserFactory()).get(
        reverse("learner_interface:course_detail", kwargs={"course_slug": course.slug})
    )
    body = response.content.decode()

    assert _stat_values(body, "level") == [course.get_difficulty_display()]
    assert _stat_values(body, "duration") == [course.display_estimated_duration()]
    [outcomes] = lxml.html.fromstring(body).cssselect(
        '[data-testid="course-learning-outcomes"]'
    )
    assert "Tie a bowline" in outcomes.text_content()


# The anonymous home page is checked by template name and structural hooks: a
# downstream project is invited to shadow these templates whole, so their wording
# is not FLS's to pin.

ANONYMOUS_HERO_TEMPLATE = "learner_interface/partials/anonymous_hero.html"


@pytest.mark.django_db
def test_anonymous_dashboard_offers_the_catalogue_and_login_and_no_learner_content(
    mock_site_context,
):
    response = Client().get(reverse("learner_interface:dashboard"))

    body = response.content.decode()
    assert ANONYMOUS_HERO_TEMPLATE in [t.name for t in response.templates]
    assert f'href="{reverse("learner_interface:courses")}"' in body
    assert f'href="{reverse("account_login")}"' in body
    assert 'id="dashboard-greeting"' not in body
    assert 'id="current-courses"' not in body
    assert 'id="learning-history"' not in body
    assert 'data-testid="in-progress-empty-no-registrations"' not in body
    # A session holding no application drafts gets no applications panel.
    assert 'id="applications-page"' not in body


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
    """Each draft row links to its status page and names no applicant."""
    settings.REQUIRE_TERMS_ACCEPTANCE = False
    client = Client()
    first = _start_anonymous_application(client, _gated_form_course("Cartography"))
    second = _start_anonymous_application(client, _gated_form_course("Metallurgy"))

    body = client.get(reverse("learner_interface:dashboard")).content.decode()

    assert 'id="applications-page"' in body
    assert "Cartography" in body
    assert "Metallurgy" in body
    for pk in (first, second):
        status_url = reverse("course_applications:status", kwargs={"pk": pk})
        assert f'href="{status_url}"' in body
    assert "Ada" not in body
    assert "ada@example.com" not in body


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

    assert 'id="applications-page"' not in body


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
def test_all_courses_resolves_each_registered_courses_progress_once_within_budget(
    mock_site_context, logged_in_client, django_assert_max_num_queries
):
    """The listing resolves every record in bulk; the next-up walk reuses them."""
    from unittest.mock import patch

    user = UserFactory()
    _three_registered_courses_with_topics(user)
    client = logged_in_client(user)
    _clear_process_caches()

    with (
        patch("freedom_ls.learner_interface.utils.course_progress_for") as resolve_one,
        django_assert_max_num_queries(ALL_COURSES_MAX_QUERIES),
    ):
        response = client.get(reverse("learner_interface:courses"))

    assert response.status_code == 200
    resolve_one.assert_not_called()
    assert [bool(c.next_up_title) for c in response.context["all_courses"]] == [
        True
    ] * 3


@pytest.mark.django_db
def test_all_courses_row_shows_the_byline_and_difficulty(mock_site_context):
    course = CourseFactory(audience=CourseAudience.PUBLIC, difficulty="advanced")
    course.organisations.add(OrganisationFactory(name="Owner Academy"))

    html = Client().get(reverse("learner_interface:courses")).content.decode()

    assert "Owner Academy" in html
    assert html.count('data-testid="organisation-byline"') == 1
    assert course.get_difficulty_display() in html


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
def test_all_courses_row_with_an_empty_eyebrow_draws_no_eyebrow_line(
    mock_site_context, logged_in_client
):
    # Signed in and not registered, so no status chip or access badge; free,
    # with no organisation or difficulty, so nothing on the left either.
    CourseFactory(audience=CourseAudience.PUBLIC, difficulty="")

    html = logged_in_client(UserFactory()).get(reverse("learner_interface:courses"))

    body = html.content.decode()
    assert 'data-testid="course-row-eyebrow"' not in body
    assert 'data-testid="organisation-byline"' not in body


@pytest.mark.django_db
def test_all_courses_row_with_a_difficulty_draws_the_eyebrow_line(
    mock_site_context, logged_in_client
):
    CourseFactory(audience=CourseAudience.PUBLIC, difficulty="advanced")

    html = logged_in_client(UserFactory()).get(reverse("learner_interface:courses"))

    assert 'data-testid="course-row-eyebrow"' in html.content.decode()


def _priced_row_html() -> str:
    CourseFactory(
        audience=CourseAudience.PUBLIC,
        price_kind="fixed",
        price_amount=Decimal("1499.00"),
        price_currency="ZAR",
    )
    return Client().get(reverse("learner_interface:courses")).content.decode()


@pytest.mark.django_db
def test_all_courses_registered_row_names_its_status_once_and_no_study_organisation(
    mock_site_context, logged_in_client
):
    user = UserFactory()
    course = CourseFactory(title="Studied course")
    LearnerCourseRegistrationFactory(
        learner__user=user,
        learner__organisation=OrganisationFactory(name="Study Academy"),
        course=course,
    )
    course_progress_record(course, user)

    response = logged_in_client(user).get(reverse("learner_interface:courses"))

    html = response.content.decode()
    assert "Studied course" in html
    assert "Study Academy" not in html
    [status] = lxml.html.fromstring(html).cssselect('[data-testid^="course-status-"]')
    assert status.cssselect('svg[data-icon="in_progress"]')


@pytest.mark.django_db
def test_all_courses_row_shows_the_price_once(mock_site_context):
    html = _priced_row_html()

    assert html.count('data-testid="course-price"') == 1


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
    assert not _listed(response, course).next_up_title
    assert 'data-testid="course-primary-button"' not in html


def _paused_all_courses_page(
    logged_in_client, **pause_fields
) -> tuple[Course, HttpResponse]:
    user = UserFactory()
    course: Course = CourseFactory()
    course.items.create(child=TopicFactory(), order=0)
    record = course_progress_record(course, user)
    CoursePauseFactory(course_progress=record, **pause_fields)
    response = logged_in_client(user).get(reverse("learner_interface:courses"))
    return course, cast(HttpResponse, response)


def _paused_status_text(response: HttpResponse) -> str:
    [status] = lxml.html.fromstring(response.content.decode()).cssselect(
        '[data-testid="course-status-paused"]'
    )
    return " ".join(status.text_content().split())


@pytest.mark.django_db
@time_machine.travel(
    datetime.datetime(2026, 9, 1, 10, 0, tzinfo=datetime.UTC), tick=False
)
def test_all_courses_row_says_paused_until_the_planned_resume(
    mock_site_context, logged_in_client
):
    _course, response = _paused_all_courses_page(
        logged_in_client,
        started_at=datetime.datetime(2026, 8, 31, 10, 0, tzinfo=datetime.UTC),
        planned_resume_on=datetime.date(2026, 12, 12),
    )

    status = _paused_status_text(response)
    assert "12 Dec" in status
    assert "2026" not in status
    assert 'data-testid="course-primary-button"' not in response.content.decode()


@pytest.mark.django_db
@time_machine.travel(
    datetime.datetime(2026, 9, 1, 10, 0, tzinfo=datetime.UTC), tick=False
)
def test_all_courses_paused_row_without_a_planned_resume_links_to_the_detail_page(
    mock_site_context, logged_in_client
):
    course, response = _paused_all_courses_page(
        logged_in_client,
        started_at=datetime.datetime(2026, 8, 31, 10, 0, tzinfo=datetime.UTC),
    )
    html = response.content.decode()

    assert not re.search(r"\d", _paused_status_text(response))
    detail = reverse("learner_interface:course_detail", args=[course.slug])
    home = reverse("learner_interface:course_home", args=[course.slug])
    assert f'href="{detail}"' in html
    assert f'href="{home}"' not in html
    assert not getattr(_listed(response, course), "next_up_title", "")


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
