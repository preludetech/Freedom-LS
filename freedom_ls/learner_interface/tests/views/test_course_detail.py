"""Tests for the course detail page."""

from __future__ import annotations

import dataclasses
import itertools
import re
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import cast

import lxml.html
import pytest
import time_machine
from django_cotton.compiler_regex import CottonCompiler
from pytest_mock import MockerFixture

from django.contrib.auth.models import AnonymousUser
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.http import HttpResponse
from django.template import Context, Template
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseCategoryFactory,
    CourseFactory,
    CoursePartFactory,
    CourseReferencePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import (
    Course,
    CourseAudience,
    CoursePart,
    CourseVisibility,
)
from freedom_ls.content_engine.prices import CoursePrice
from freedom_ls.course_access.loader import get_course_access_backend
from freedom_ls.course_interest.factories import CourseInterestFactory
from freedom_ls.deadlines.factories import CourseDeadlineConfigFactory
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import FormStrategy
from freedom_ls.learner_interface.tests.helpers import (
    form_attempt,
    set_due_date,
    topic_completion,
)
from freedom_ls.learner_interface.utils import (
    BLOCKED,
    COMPLETE,
    FAILED,
    IN_PROGRESS,
    READY,
    derive_part_status,
    get_course_index,
)
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.revision.tests.helpers import (
    finish_topic,
    place_topic,
    question_testing_topic,
)
from freedom_ls.tests.app_guards import app_not_installed

# The wrapper the express-interest partial renders around its call to action.
EXPRESS_INTEREST_CTA = 'id="express-interest-cta-'


# Tests for the public course_detail view for anonymous users.
#
# Covers:
# - Anonymous GET of a free course detail → 200, CTA "Enrol for free" with access URL
# - Anonymous GET of a gated course detail → 200, CTA "Apply now" with apply URL
# - ToC items render as BLOCKED (no URLs) for anonymous viewers
# - Regression: no crash on application-gated course for anonymous user


@pytest.mark.django_db
def test_anonymous_free_course_detail_cta_label_is_enrol_for_free(
    mock_site_context, course_with_topic
):
    """Anonymous user on a free course detail page sees 'Enrol for free' CTA."""
    course = course_with_topic(access_type="free")
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)

    assert "Enrol for free" in response.content.decode()


@pytest.mark.django_db
def test_anonymous_free_course_detail_cta_href_is_access_url(
    mock_site_context, course_with_topic
):
    """Anonymous user on a free course detail page: CTA href points to initiate_course_access."""
    course = course_with_topic(access_type="free")
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)

    access_url = reverse(
        "learner_interface:initiate_course_access",
        kwargs={"course_slug": course.slug},
    )
    assert access_url in response.content.decode()


_DETAILS = {"email": "ada@example.com", "first_name": "Ada", "last_name": "Lovelace"}


def _gated_form_course() -> Course:
    return cast(
        Course,
        CourseFactory(
            access_config={"access_type": "application_gated"},
            application_form=FormFactory(strategy=FormStrategy.UNSCORED),
        ),
    )


def _details_post_url(course: Course) -> str:
    return reverse(
        "course_applications:applicant_details", kwargs={"course_slug": course.slug}
    )


@pytest.mark.django_db
def test_anonymous_gated_course_detail_returns_200(
    mock_site_context, course_with_topic
):
    """Anonymous GET of a gated course detail returns 200 — no crash, no login redirect.

    Regression test: ApplicationCourseAccessBackend.get_access previously crashed
    for anonymous users due to an unsafe application DB query.
    """
    course = course_with_topic(access_type="application_gated")
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)

    assert response.status_code == 200


@pytest.mark.django_db
def test_anonymous_gated_course_detail_cta_label_is_apply_now(
    mock_site_context, course_with_topic
):
    """Anonymous user on a gated course detail page sees 'Apply now' CTA."""
    course = course_with_topic(access_type="application_gated")
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)

    assert "Apply now" in response.content.decode()


@pytest.mark.django_db
def test_anonymous_gated_course_detail_cta_href_is_apply_url(
    mock_site_context, course_with_topic
):
    """Anonymous user on a gated course detail page: CTA href points to apply view."""
    course = course_with_topic(access_type="application_gated")
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)

    apply_url = reverse(
        "course_applications:apply", kwargs={"course_slug": course.slug}
    )
    assert apply_url in response.content.decode()


needs_course_applications = pytest.mark.skipif(
    app_not_installed("freedom_ls.course_applications"),
    reason="course_applications not installed",
)


@needs_course_applications
@pytest.mark.django_db
def test_anonymous_applicant_sees_view_my_application_on_the_course_page(
    mock_site_context, settings
):
    settings.REQUIRE_TERMS_ACCEPTANCE = False
    course = _gated_form_course()
    client = Client()
    posted = client.post(_details_post_url(course), _DETAILS)
    application_pk = re.findall(r"[0-9a-f-]{36}", posted["Location"])[0]

    response = client.get(_detail_url(course))

    status_url = reverse("course_applications:status", kwargs={"pk": application_pk})
    content = response.content.decode()
    assert "View my application" in content
    assert status_url in content


@needs_course_applications
@pytest.mark.django_db
def test_closed_application_shows_apply_again_with_a_link_to_the_previous_one(
    mock_site_context: Site,
) -> None:
    course = _gated_form_course()
    user = UserFactory()
    client = Client()
    client.force_login(user)
    apply_url = reverse(
        "course_applications:apply", kwargs={"course_slug": course.slug}
    )
    applied = client.get(apply_url)
    application_pk = re.findall(r"[0-9a-f-]{36}", applied["Location"])[0]
    client.post(reverse("course_applications:withdraw", kwargs={"pk": application_pk}))

    response = client.get(_detail_url(course))

    content = response.content.decode()
    status_url = reverse("course_applications:status", kwargs={"pk": application_pk})
    assert "Apply again" in content
    assert "View your previous application" in content
    assert status_url in content


@needs_course_applications
@pytest.mark.django_db
def test_gated_course_without_an_application_has_no_secondary_link(
    mock_site_context: Site,
) -> None:
    course = _gated_form_course()
    user = UserFactory()
    client = Client()
    client.force_login(user)

    response = client.get(_detail_url(course))

    assert "Apply now" in response.content.decode()
    assert "View your previous application" not in response.content.decode()


@needs_course_applications
@pytest.mark.django_db
def test_fresh_anonymous_visitor_still_sees_apply_now_on_a_gated_course_page(
    mock_site_context, settings
):
    settings.REQUIRE_TERMS_ACCEPTANCE = False
    course = _gated_form_course()
    Client().post(_details_post_url(course), _DETAILS)

    response = Client().get(_detail_url(course))

    content = response.content.decode()
    assert "Apply now" in content
    assert "View my application" not in content


@pytest.mark.django_db
def test_anonymous_gated_course_detail_shows_by_application(
    mock_site_context, course_with_topic
):
    """Anonymous gated course detail shows 'By application' near the CTA."""
    course = course_with_topic(access_type="application_gated")
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)

    assert "By application" in response.content.decode()


@pytest.mark.django_db
def test_anonymous_free_course_detail_toc_items_all_blocked(
    mock_site_context, course_with_topic
):
    """All ToC items are BLOCKED for an anonymous viewer on a free course."""
    course = course_with_topic(access_type="free")
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)

    assert response.status_code == 200
    children = response.context["children"]
    assert children, "Expected at least one ToC item"
    assert all(child["status"] == BLOCKED for child in children)


@pytest.mark.django_db
def test_anonymous_gated_course_detail_toc_items_all_blocked(
    mock_site_context, course_with_topic
):
    """All ToC items are BLOCKED for an anonymous viewer on a gated course."""
    course = course_with_topic(access_type="application_gated")
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)

    assert response.status_code == 200
    children = response.context["children"]
    assert children, "Expected at least one ToC item"
    assert all(child["status"] == BLOCKED for child in children)


@pytest.mark.django_db
def test_anonymous_free_course_detail_toc_items_have_no_url(
    mock_site_context, course_with_topic
):
    """BLOCKED ToC items for an anonymous viewer carry no URL."""
    course = course_with_topic(access_type="free")
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)

    children = response.context["children"]
    assert children, "Expected at least one ToC item"
    assert all(not child.get("url") for child in children)


# Tests for course_detail visibility behaviour (Task 4.1).
#
# Covers the three detail-page rules added for coming-soon / hidden courses:
#   * hidden + unregistered -> 404; hidden + registered -> 200 accessible.
#   * coming_soon detail renders the shared express-interest affordance (not the
#     generic enrol button), reflecting the user's current interest state.
#   * published detail unchanged (still renders the generic CTA).


def _detail_url(course: Course) -> str:
    return reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )


@pytest.mark.django_db
def test_hidden_course_unregistered_user_gets_404(
    mock_site_context, course_with_topic, logged_in_client
):
    course = course_with_topic(visibility=CourseVisibility.HIDDEN, slug="hidden-course")
    client = logged_in_client(UserFactory())

    response = client.get(_detail_url(course))

    assert response.status_code == 404


@pytest.mark.django_db
def test_organisation_course_detail_gets_404_for_a_learner_outside_the_audience(
    mock_site_context, course_with_topic, logged_in_client
):
    course = course_with_topic(slug="org-course")
    course.organisations.add(OrganisationFactory())
    client = logged_in_client(LearnerFactory().user)

    response = client.get(_detail_url(course))

    assert response.status_code == 404


@pytest.mark.django_db
def test_organisation_course_home_gets_404_for_a_learner_outside_the_audience(
    mock_site_context, course_with_topic, logged_in_client
):
    course = course_with_topic(slug="org-course")
    course.organisations.add(OrganisationFactory())
    client = logged_in_client(LearnerFactory().user)

    response = client.get(
        reverse("learner_interface:course_home", kwargs={"course_slug": course.slug})
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_organisation_course_detail_gets_200_for_a_learner_in_the_organisation(
    mock_site_context, course_with_topic, logged_in_client
):
    course = course_with_topic(slug="org-course")
    organisation = OrganisationFactory()
    course.organisations.add(organisation)
    client = logged_in_client(LearnerFactory(organisation=organisation).user)

    response = client.get(_detail_url(course))

    assert response.status_code == 200


@pytest.mark.django_db
def test_hidden_course_registered_user_gets_200(
    mock_site_context, course_with_topic, logged_in_client
):
    course = course_with_topic(visibility=CourseVisibility.HIDDEN, slug="hidden-course")
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    client = logged_in_client(user)

    response = client.get(_detail_url(course))

    assert response.status_code == 200


def _anonymous_client(
    course: Course, logged_in_client: Callable[[User], Client]
) -> Client:
    return Client()


def _unregistered_client(
    course: Course, logged_in_client: Callable[[User], Client]
) -> Client:
    return logged_in_client(UserFactory())


def _registered_client(
    course: Course, logged_in_client: Callable[[User], Client]
) -> Client:
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    return logged_in_client(user)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("make_client", "shows_copy"),
    [
        pytest.param(_registered_client, False, id="registered"),
        pytest.param(_unregistered_client, True, id="unregistered"),
        pytest.param(_anonymous_client, True, id="anonymous"),
    ],
)
def test_free_course_detail_acquisition_copy_is_for_non_registered_visitors_only(
    mock_site_context,
    course_with_topic,
    logged_in_client,
    make_client,
    shows_copy,
):
    course = course_with_topic(access_type="free")
    client = make_client(course, logged_in_client)

    body = client.get(_detail_url(course)).content.decode()

    assert ("Free · open to everyone" in body) is shows_copy
    assert ("One click. No credit card." in body) is shows_copy


@pytest.mark.django_db
def test_hidden_course_removed_learner_gets_404(
    mock_site_context, course_with_topic, logged_in_client
):
    """A deactivated learner's active registration grants nothing: the hidden
    course 404s again, exactly as it would for an unregistered user."""
    course = course_with_topic(visibility=CourseVisibility.HIDDEN, slug="hidden-course")
    learner = LearnerFactory(is_active=False)
    LearnerCourseRegistrationFactory(learner=learner, course=course, is_active=True)
    client = logged_in_client(learner.user)

    response = client.get(_detail_url(course))

    assert response.status_code == 404


@pytest.mark.django_db
def test_hidden_course_registered_through_two_organisations_gets_200(
    mock_site_context, course_with_topic, logged_in_client
):
    """A learner can hold two registrations for one course, one per
    organisation. The detail page must still render, not 500."""
    course = course_with_topic(visibility=CourseVisibility.HIDDEN, slug="hidden-course")
    user = UserFactory()
    LearnerCourseRegistrationFactory(
        learner__user=user,
        course=course,
        is_active=True,
        learner__organisation=OrganisationFactory(),
    )
    LearnerCourseRegistrationFactory(
        learner__user=user,
        course=course,
        is_active=True,
        learner__organisation=OrganisationFactory(),
    )
    client = logged_in_client(user)

    response = client.get(_detail_url(course))

    assert response.status_code == 200
    assert course.title in response.content.decode()


@pytest.mark.django_db
def test_coming_soon_detail_renders_express_interest_not_enrol(
    mock_site_context, course_with_topic, logged_in_client
):
    course = course_with_topic(
        visibility=CourseVisibility.COMING_SOON, slug="coming-soon-course"
    )
    client = logged_in_client(UserFactory())

    response = client.get(_detail_url(course))
    body = response.content.decode()

    assert response.status_code == 200
    assert "I'm interested" in body
    assert "Enrol & start" not in body


@pytest.mark.django_db
def test_coming_soon_detail_default_state_is_not_interested(
    mock_site_context, course_with_topic, logged_in_client
):
    course = course_with_topic(
        visibility=CourseVisibility.COMING_SOON, slug="coming-soon-course"
    )
    client = logged_in_client(UserFactory())

    response = client.get(_detail_url(course))
    body = response.content.decode()

    assert "I'm interested" in body
    assert "Remove interest" not in body


@pytest.mark.django_db
def test_coming_soon_detail_interested_state_when_interest_exists(
    mock_site_context, course_with_topic, logged_in_client
):
    course = course_with_topic(
        visibility=CourseVisibility.COMING_SOON, slug="coming-soon-course"
    )
    user = UserFactory()
    CourseInterestFactory(user=user, course=course)
    client = logged_in_client(user)

    response = client.get(_detail_url(course))
    body = response.content.decode()

    assert "Remove interest" in body
    assert "I'm interested" not in body


@pytest.mark.django_db
def test_coming_soon_registered_user_gets_generic_cta_not_express_interest(
    mock_site_context, course_with_topic, logged_in_client
):
    """A registered learner on a coming-soon course keeps the normal registered CTA.

    coming_soon exempts already-registered learners, so the detail page must not
    show the express-interest control (which would bounce / hide their content).
    """
    course = course_with_topic(
        visibility=CourseVisibility.COMING_SOON, slug="coming-soon-course"
    )
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    client = logged_in_client(user)

    response = client.get(_detail_url(course))
    body = response.content.decode()

    assert response.status_code == 200
    assert EXPRESS_INTEREST_CTA not in body


@pytest.mark.django_db
def test_published_detail_renders_generic_cta(
    mock_site_context, course_with_topic, logged_in_client
):
    course = course_with_topic(
        visibility=CourseVisibility.PUBLISHED, slug="published-course"
    )
    client = logged_in_client(UserFactory())

    response = client.get(_detail_url(course))
    body = response.content.decode()

    # The free backend's acquisition CTA for an unregistered learner on a
    # published course is "Enrol for free"; the express-interest affordance must
    # not appear for a published course.
    assert response.status_code == 200
    assert "Enrol for free" in body
    assert EXPRESS_INTEREST_CTA not in body


@pytest.mark.django_db
def test_hidden_course_unregistered_user_gets_200_with_visibility_override(
    mock_site_context, course_with_topic, logged_in_client
):
    course = course_with_topic(visibility=CourseVisibility.HIDDEN, slug="hidden-course")
    client = logged_in_client(UserFactory())

    with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True):
        get_course_access_backend.cache_clear()
        response = client.get(_detail_url(course))

    assert response.status_code == 200


@pytest.mark.django_db
def test_coming_soon_detail_shows_generic_cta_with_visibility_override(
    mock_site_context, course_with_topic, logged_in_client
):
    """With the override on, a coming-soon course looks fully published: the
    generic enrol CTA renders instead of the express-interest affordance."""
    course = course_with_topic(
        visibility=CourseVisibility.COMING_SOON, slug="coming-soon-course"
    )
    client = logged_in_client(UserFactory())

    with override_settings(OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE=True):
        get_course_access_backend.cache_clear()
        response = client.get(_detail_url(course))
    body = response.content.decode()

    assert response.status_code == 200
    assert EXPRESS_INTEREST_CTA not in body


# The course detail hero shows a chip naming the course's dashboard_category.


@pytest.mark.django_db
def test_chip_shows_the_dashboard_category_title(mock_site_context, course_with_topic):
    category = CourseCategoryFactory(title="Data literacy")
    course = course_with_topic(access_type="free", dashboard_category=category)
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)

    html = response.content.decode()
    assert 'data-testid="course-category-chip"' in html
    assert "Data literacy" in html


@pytest.mark.django_db
def test_chip_absent_when_dashboard_category_is_null(
    mock_site_context, course_with_topic
):
    course = course_with_topic(access_type="free")
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)

    assert 'data-testid="course-category-chip"' not in response.content.decode()


# Behaviour tests for the ``table_of_contents_in_development`` course flag.
#
# Covers the three TOC surfaces on the course detail page (Lessons stat card,
# "This course includes" panel, "Course content" section) being omitted while
# a course's contents are still being built.


@pytest.mark.django_db
def test_toc_in_development_hides_all_three_surfaces(
    mock_site_context, course_with_topic
):
    """Flag on, no assessments, no certificate: no TOC surface renders at all."""
    course = course_with_topic(
        access_type="free", table_of_contents_in_development=True
    )
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)
    content = response.content.decode()

    assert response.status_code == 200
    assert course.title in content
    assert "Lessons" not in content
    assert "This course includes" not in content
    assert "Course content" not in content


@pytest.mark.django_db
def test_toc_in_development_with_assessments_shows_only_assessments_line(
    mock_site_context, course_with_topic
):
    """Flag on with assessments: panel shows only 'Includes assessments'."""
    from freedom_ls.form_engine.factories import FormFactory

    course = course_with_topic(
        access_type="free", table_of_contents_in_development=True
    )
    course.items.create(child=FormFactory(), order=1)
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)
    content = response.content.decode()

    assert response.status_code == 200
    assert "This course includes" in content
    assert "Includes assessments" in content
    assert "Lessons" not in content
    assert "1 lesson" not in content
    assert "Course content" not in content


@pytest.mark.django_db
def test_toc_in_development_off_shows_all_three_surfaces(
    mock_site_context, course_with_topic
):
    """Flag omitted (default False): page renders exactly as before — all three surfaces present."""
    course = course_with_topic(access_type="free")
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    response = client.get(url)
    content = response.content.decode()

    assert response.status_code == 200
    assert "Lessons" in content
    assert "This course includes" in content
    assert "1 lesson" in content
    assert "Course content" in content


# Tests for where the course-price component is placed: the course card, the
# course row, the course page's stats strip and its sign-up panel.
#
# Per project conventions: no CSS class assertions. We assert on the
# component's ``data-testid`` and on visible text.

PRICE_TESTID = 'data-testid="course-price"'


def _priced(course_with_topic, **kwargs: object) -> Course:
    return cast(
        "Course",
        course_with_topic(
            price_kind="fixed",
            price_amount=Decimal("1499.00"),
            price_currency="ZAR",
            **kwargs,
        ),
    )


def _priced_coming_soon(*, slug: str, title: str) -> Course:
    course: Course = CourseFactory(
        title=title,
        slug=slug,
        visibility=CourseVisibility.COMING_SOON,
        price_kind="fixed",
        price_amount=Decimal("1499.00"),
        price_currency="ZAR",
    )
    topic = TopicFactory(title=f"{slug}-t", slug=f"{slug}-topic", content="content")
    course.items.create(child=topic, order=0)
    return course


@pytest.mark.django_db
def test_dashboard_card_shows_price_to_anonymous_visitor(
    mock_site_context, course_with_topic
):
    _priced(course_with_topic)
    client = Client()

    response = client.get(reverse("learner_interface:dashboard"))

    assert PRICE_TESTID in response.content.decode()


@pytest.mark.django_db
def test_dashboard_card_shows_price_to_signed_in_not_registered_visitor(
    mock_site_context, course_with_topic, logged_in_client
):
    _priced(course_with_topic)
    client = logged_in_client(UserFactory())

    response = client.get(reverse("learner_interface:dashboard"))

    assert PRICE_TESTID in response.content.decode()


@pytest.mark.django_db
def test_dashboard_card_hides_price_for_registered_learner(
    mock_site_context, course_with_topic, logged_in_client
):
    course = _priced(course_with_topic)
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))

    assert PRICE_TESTID not in response.content.decode()


@pytest.mark.django_db
def test_dashboard_card_shows_price_for_coming_soon_course(mock_site_context):
    _priced_coming_soon(slug="coming-soon-priced", title="Coming Soon Priced")
    client = Client()

    response = client.get(reverse("learner_interface:dashboard"))

    assert PRICE_TESTID in response.content.decode()


@pytest.mark.django_db
def test_dashboard_card_with_no_price_shows_no_price_component(
    mock_site_context, course_with_topic
):
    course_with_topic()
    client = Client()

    response = client.get(reverse("learner_interface:dashboard"))

    assert PRICE_TESTID not in response.content.decode()


@pytest.mark.django_db
def test_all_courses_row_shows_price_to_anonymous_visitor(
    mock_site_context, course_with_topic
):
    _priced(course_with_topic)
    client = Client()

    response = client.get(reverse("learner_interface:courses"))

    assert PRICE_TESTID in response.content.decode()


@pytest.mark.django_db
def test_all_courses_row_shows_price_to_signed_in_not_registered_visitor(
    mock_site_context, course_with_topic, logged_in_client
):
    _priced(course_with_topic)
    client = logged_in_client(UserFactory())

    response = client.get(reverse("learner_interface:courses"))

    assert PRICE_TESTID in response.content.decode()


@pytest.mark.django_db
def test_all_courses_row_hides_price_for_registered_learner(
    mock_site_context, course_with_topic, logged_in_client
):
    course = _priced(course_with_topic)
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:courses"))

    assert PRICE_TESTID not in response.content.decode()


@pytest.mark.django_db
def test_all_courses_row_shows_price_for_coming_soon_course(mock_site_context):
    _priced_coming_soon(slug="coming-soon-priced-row", title="Coming Soon Priced Row")
    client = Client()

    response = client.get(reverse("learner_interface:courses"))

    assert PRICE_TESTID in response.content.decode()


@pytest.mark.django_db
def test_all_courses_row_with_no_price_shows_no_price_component(
    mock_site_context, course_with_topic
):
    course_with_topic()
    client = Client()

    response = client.get(reverse("learner_interface:courses"))

    assert PRICE_TESTID not in response.content.decode()


@pytest.mark.django_db
def test_course_detail_shows_price_twice_for_anonymous_visitor(
    mock_site_context, course_with_topic
):
    """The stats-strip cell and the sign-up panel each render their own
    price, so an anonymous (not-registered) visitor sees two."""
    course = _priced(course_with_topic)
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    body = client.get(url).content.decode()

    assert body.count(PRICE_TESTID) == 2


@pytest.mark.django_db
def test_course_detail_shows_price_once_for_registered_learner(
    mock_site_context, course_with_topic, logged_in_client
):
    """The sign-up panel price is withheld once registered, so only the
    stats-strip cell remains."""
    course = _priced(course_with_topic)
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    client = logged_in_client(user)

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    body = client.get(url).content.decode()

    assert body.count(PRICE_TESTID) == 1


@pytest.mark.django_db
def test_course_detail_application_gated_priced_course_still_shows_apply_cta(
    mock_site_context, course_with_topic
):
    course = _priced(course_with_topic, access_type="application_gated")
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    body = client.get(url).content.decode()

    assert "By application" in body
    assert "Apply now" in body
    assert PRICE_TESTID in body


@pytest.mark.django_db
def test_course_detail_with_no_price_shows_no_price_component(
    mock_site_context, course_with_topic
):
    course = course_with_topic()
    client = Client()

    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    body = client.get(url).content.decode()

    assert PRICE_TESTID not in body


# Tests for the <c-course-price /> cotton component.
#
# Renders the component through a template string with a ``CoursePrice`` in the
# context, the same pattern ``test_button_component.py`` and
# ``test_error_page_component.py`` use for other cotton components.

_cotton_compiler = CottonCompiler()


def _render(template_string: str, price: CoursePrice) -> str:
    processed = _cotton_compiler.process(template_string)
    t = Template(processed)
    return t.render(Context({"price": price}))


FIXED = CoursePrice(kind="fixed", currency="ZAR", amount=Decimal("1499.00"))


RANGE = CoursePrice(
    kind="range",
    currency="ZAR",
    low_amount=Decimal("1200.00"),
    high_amount=Decimal("3000.00"),
)


OPEN_RANGE = CoursePrice(kind="range", currency="ZAR", low_amount=Decimal("500.00"))


DISCOUNTED = CoursePrice(
    kind="discounted",
    currency="ZAR",
    amount=Decimal("1499.00"),
    sale_amount=Decimal("999.00"),
)


ON_REQUEST = CoursePrice(kind="on_request")


class TestFixedPrice:
    def test_compact_shows_formatted_amount(self) -> None:
        result = _render('<c-course-price :price="price" />', FIXED)
        assert FIXED.formatted_amount in result

    def test_full_shows_formatted_amount(self) -> None:
        result = _render('<c-course-price :price="price" variant="full" />', FIXED)
        assert FIXED.formatted_amount in result

    def test_compact_omits_tax_note(self) -> None:
        priced = CoursePrice(
            kind="fixed",
            currency="ZAR",
            amount=Decimal("1499.00"),
            tax_note="incl. VAT",
        )
        result = _render('<c-course-price :price="price" />', priced)
        assert "incl. VAT" not in result

    def test_full_shows_tax_note_when_set(self) -> None:
        priced = CoursePrice(
            kind="fixed",
            currency="ZAR",
            amount=Decimal("1499.00"),
            tax_note="incl. VAT",
        )
        result = _render('<c-course-price :price="price" variant="full" />', priced)
        assert "incl. VAT" in result


class TestRangePrice:
    def test_compact_shows_from_low_amount(self) -> None:
        result = _render('<c-course-price :price="price" />', RANGE)
        assert f"From {RANGE.formatted_low_amount}" in result
        assert RANGE.formatted_high_amount not in result

    def test_full_shows_low_and_high_amount(self) -> None:
        result = _render('<c-course-price :price="price" variant="full" />', RANGE)
        assert RANGE.formatted_low_amount in result
        assert RANGE.formatted_high_amount in result


class TestOpenEndedRangePrice:
    def test_compact_shows_from_low_amount(self) -> None:
        result = _render('<c-course-price :price="price" />', OPEN_RANGE)
        assert f"From {OPEN_RANGE.formatted_low_amount}" in result

    def test_full_shows_from_low_amount_with_no_upper_end(self) -> None:
        result = _render('<c-course-price :price="price" variant="full" />', OPEN_RANGE)
        assert f"From {OPEN_RANGE.formatted_low_amount}" in result
        assert "\N{EN DASH}" not in result


class TestDiscountedPrice:
    def test_compact_shows_original_and_sale_amount(self) -> None:
        result = _render('<c-course-price :price="price" />', DISCOUNTED)
        assert DISCOUNTED.formatted_amount in result
        assert DISCOUNTED.formatted_sale_amount in result

    def test_compact_has_sr_only_original_price_label(self) -> None:
        result = _render('<c-course-price :price="price" />', DISCOUNTED)
        assert "sr-only" in result
        assert "Original price:" in result

    def test_compact_has_sr_only_now_label(self) -> None:
        result = _render('<c-course-price :price="price" />', DISCOUNTED)
        assert "Now:" in result

    def test_full_shows_tax_note_when_set(self) -> None:
        priced = CoursePrice(
            kind="discounted",
            currency="ZAR",
            amount=Decimal("1499.00"),
            sale_amount=Decimal("999.00"),
            tax_note="incl. VAT",
        )
        result = _render('<c-course-price :price="price" variant="full" />', priced)
        assert "incl. VAT" in result


class TestOnRequestPrice:
    def test_compact_shows_price_on_request(self) -> None:
        result = _render('<c-course-price :price="price" />', ON_REQUEST)
        assert "Price on request" in result

    def test_full_shows_price_on_request(self) -> None:
        result = _render('<c-course-price :price="price" variant="full" />', ON_REQUEST)
        assert "Price on request" in result


@pytest.mark.django_db
def test_course_part_children_have_status_and_url(mock_site_context):
    """Test that CoursePart children have proper status and url fields."""
    # Create a course with a CoursePart that contains children
    course: Course = CourseFactory(title="Test Course", slug="test-course")
    course_part: CoursePart = CoursePartFactory(title="Chapter 1", slug="chapter-1")
    topic = TopicFactory(title="Topic 1", slug="topic-1", content="Test content")
    form = FormFactory(title="Quiz 1", slug="quiz-1")

    # Add course part as child of course
    course.items.create(child=course_part, order=0)

    # Add topic and form as children of course part
    course_part.items.create(child=topic, order=0)
    course_part.items.create(child=form, order=1)

    # Create a user and register them for the course
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)

    # Get the course index
    children = get_course_index(user=user, course=course, can_access_content=True)

    # Find the course part in the children
    course_part_dict = children[0]

    assert course_part_dict["type"] == "COURSE_PART"
    assert "children" in course_part_dict
    assert len(course_part_dict["children"]) == 2

    # Check that children have url and status
    topic_dict = course_part_dict["children"][0]
    assert topic_dict["title"] == "Topic 1"
    assert topic_dict["type"] == "TOPIC"
    assert "url" in topic_dict, "CoursePart child should have url"
    assert "status" in topic_dict, "CoursePart child should have status"
    assert topic_dict["status"] == READY  # First item should be READY
    assert topic_dict["url"] is not None  # Should have a URL

    form_dict = course_part_dict["children"][1]
    assert form_dict["title"] == "Quiz 1"
    assert form_dict["type"] == "FORM"
    assert "url" in form_dict
    assert "status" in form_dict
    assert form_dict["status"] == BLOCKED  # Second item should be BLOCKED


@pytest.mark.django_db
def test_course_part_status_based_on_children(mock_site_context):
    """Test that CoursePart status is calculated based on its children."""
    # Create a course with a CoursePart
    course: Course = CourseFactory(title="Test Course", slug="test-course")
    course_part: CoursePart = CoursePartFactory(title="Chapter 1", slug="chapter-1")
    topic = TopicFactory(title="Topic 1", slug="topic-1", content="Test content")

    course.items.create(child=course_part, order=0)
    course_part.items.create(child=topic, order=0)

    # Create a user and register them
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)

    # Get the course index
    children = get_course_index(user=user, course=course, can_access_content=True)
    course_part_dict = children[0]

    # CoursePart should have READY status if first child is READY
    assert course_part_dict["status"] == READY
    # CoursePart URL should point to the READY child's URL
    topic_child_dict = course_part_dict["children"][0]
    assert course_part_dict["url"] == topic_child_dict["url"]


@pytest.mark.django_db
def test_course_part_row_url_resolves_to_first_viewable_child_index(mock_site_context):
    """A CoursePart's TOC row url must point to its first viewable child's URL."""
    course: Course = CourseFactory(title="Multi", slug="multi")
    p1: CoursePart = CoursePartFactory(title="P1", slug="p1")
    p2: CoursePart = CoursePartFactory(title="P2", slug="p2")
    p1a = TopicFactory(title="P1A", slug="p1a")
    p1b = TopicFactory(title="P1B", slug="p1b")
    p2a = TopicFactory(title="P2A", slug="p2a")

    course.items.create(child=p1, order=0)
    course.items.create(child=p2, order=1)
    p1.items.create(child=p1a, order=0)
    p1.items.create(child=p1b, order=1)
    p2.items.create(child=p2a, order=0)

    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    # Complete all viewable items so every item has a non-BLOCKED status (and thus a URL).
    now = timezone.now()
    for topic in (p1a, p1b, p2a):
        topic_completion(course, user, topic, complete_time=now)

    children = get_course_index(user=user, course=course, can_access_content=True)

    # Independent oracle: viewable order is [p1a, p1b, p2a] -> indices [1, 2, 3].
    viewable_order = course.viewable_items()
    p1_first_child_idx = viewable_order.index(p1a) + 1
    p2_first_child_idx = viewable_order.index(p2a) + 1

    p1_dict = children[0]
    p2_dict = children[1]

    expected_p1_url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": p1_first_child_idx},
    )
    expected_p2_url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": p2_first_child_idx},
    )

    assert p1_dict["url"] == expected_p1_url
    assert p2_dict["url"] == expected_p2_url


@pytest.mark.django_db
def test_consecutive_viewable_items_have_dense_indices(mock_site_context):
    """URLs of consecutive viewable items in the TOC differ by exactly 1 in index."""
    course: Course = CourseFactory(title="Dense", slug="dense")
    p1: CoursePart = CoursePartFactory(title="P1", slug="p1")
    p2: CoursePart = CoursePartFactory(title="P2", slug="p2")
    p1a = TopicFactory(title="P1A", slug="p1a")
    p1b = TopicFactory(title="P1B", slug="p1b")
    p2a = TopicFactory(title="P2A", slug="p2a")
    direct = TopicFactory(title="Direct", slug="direct")

    course.items.create(child=p1, order=0)
    course.items.create(child=p2, order=1)
    course.items.create(child=direct, order=2)
    p1.items.create(child=p1a, order=0)
    p1.items.create(child=p1b, order=1)
    p2.items.create(child=p2a, order=0)

    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    # Complete all viewable items so every viewable row has a URL we can compare.
    now = timezone.now()
    for topic in (p1a, p1b, p2a, direct):
        topic_completion(course, user, topic, complete_time=now)

    children = get_course_index(user=user, course=course, can_access_content=True)

    # Flatten viewable rows in URL-order: each part's children, then direct items.
    flat_rows = []
    for row in children:
        if "children" in row:
            flat_rows.extend(row["children"])
        else:
            flat_rows.append(row)

    indices = [int(row["url"].rstrip("/").rsplit("/", 1)[-1]) for row in flat_rows]
    diffs = [b - a for a, b in itertools.pairwise(indices)]
    assert diffs == [1] * len(diffs)
    # Sanity check: we actually had multiple rows to compare.
    assert len(indices) >= 2


@pytest.mark.django_db
def test_course_part_url_resumes_at_in_progress_child(mock_site_context):
    """When a part has a completed child and an in-progress child, the part row routes to in-progress."""
    course: Course = CourseFactory(title="Resume", slug="resume")
    part: CoursePart = CoursePartFactory(title="Chapter", slug="chapter")
    first = TopicFactory(title="First", slug="first", content="first")
    second = TopicFactory(title="Second", slug="second", content="second")
    third = TopicFactory(title="Third", slug="third", content="third")

    course.items.create(child=part, order=0)
    part.items.create(child=first, order=0)
    part.items.create(child=second, order=1)
    part.items.create(child=third, order=2)

    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    # First item completed; second item started but not complete.
    topic_completion(course, user, first, complete_time=timezone.now())
    topic_completion(course, user, second, complete_time=None)

    children = get_course_index(user=user, course=course, can_access_content=True)
    part_dict = children[0]

    second_index = course.viewable_items().index(second) + 1
    expected_url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": second_index},
    )
    assert part_dict["status"] == IN_PROGRESS
    assert part_dict["url"] == expected_url


@pytest.mark.django_db
def test_course_part_url_skips_completed_first_child_to_first_ready(mock_site_context):
    """The part row routes past a completed child to the first one still open.

    Routing and labelling are separate questions: the row links to the READY
    child, but a part with work already behind it reads as in progress.
    """
    course: Course = CourseFactory(title="ReadyAfter", slug="ready-after")
    part: CoursePart = CoursePartFactory(title="Chapter", slug="chapter")
    first = TopicFactory(title="First", slug="first", content="first")
    second = TopicFactory(title="Second", slug="second", content="second")

    course.items.create(child=part, order=0)
    part.items.create(child=first, order=0)
    part.items.create(child=second, order=1)

    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    # Complete first item; second item has no progress (becomes READY).
    topic_completion(course, user, first, complete_time=timezone.now())

    children = get_course_index(user=user, course=course, can_access_content=True)
    part_dict = children[0]

    second_index = course.viewable_items().index(second) + 1
    expected_url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": second_index},
    )
    assert part_dict["status"] == IN_PROGRESS
    assert part_dict["url"] == expected_url


@pytest.mark.parametrize(
    ("child_statuses", "expected"),
    [
        ([], BLOCKED),
        ([COMPLETE, COMPLETE], COMPLETE),
        ([COMPLETE, COMPLETE, COMPLETE, READY], IN_PROGRESS),
        ([READY, COMPLETE], IN_PROGRESS),
        ([COMPLETE, IN_PROGRESS, BLOCKED], IN_PROGRESS),
        ([COMPLETE, FAILED, BLOCKED], FAILED),
        ([COMPLETE, BLOCKED], BLOCKED),
        ([READY, BLOCKED], READY),
        ([BLOCKED, BLOCKED], BLOCKED),
    ],
)
def test_derive_part_status_precedence(child_statuses, expected):
    """The whole precedence table, without the cost of building a course."""
    assert derive_part_status(child_statuses) == expected


@pytest.mark.django_db
def test_course_part_partly_complete_reads_as_in_progress(mock_site_context):
    """A part with some children complete and one not started reads "In progress".

    The part row must never be labelled from the one child it links to: with
    three children complete and a fourth not, that reads "Not started" directly
    above three rows reading "Completed".
    """
    course: Course = CourseFactory(title="Partly", slug="partly")
    part: CoursePart = CoursePartFactory(title="Core Concepts", slug="core-concepts")
    done = [
        TopicFactory(title=f"Done {n}", slug=f"done-{n}", content="x") for n in range(3)
    ]
    outstanding = TopicFactory(title="Outstanding", slug="outstanding", content="x")

    course.items.create(child=part, order=0)
    for order, topic in enumerate([*done, outstanding]):
        part.items.create(child=topic, order=order)

    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    for topic in done:
        topic_completion(course, user, topic, complete_time=timezone.now())

    children = get_course_index(user=user, course=course, can_access_content=True)
    part_dict = children[0]

    assert [child["status"] for child in part_dict["children"]] == [
        COMPLETE,
        COMPLETE,
        COMPLETE,
        READY,
    ]
    assert part_dict["status"] == IN_PROGRESS

    outstanding_index = course.viewable_items().index(outstanding) + 1
    assert part_dict["url"] == reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": outstanding_index},
    )


@pytest.mark.django_db
def test_course_part_with_a_later_completion_reads_as_in_progress(mock_site_context):
    """The inverse ordering: the open child comes first, the completed one after."""
    course: Course = CourseFactory(title="LaterDone", slug="later-done")
    part: CoursePart = CoursePartFactory(title="Chapter", slug="chapter")
    first = TopicFactory(title="First", slug="first", content="x")
    second = TopicFactory(title="Second", slug="second", content="x")

    course.items.create(child=part, order=0)
    part.items.create(child=first, order=0)
    part.items.create(child=second, order=1)

    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    topic_completion(course, user, second, complete_time=timezone.now())

    children = get_course_index(user=user, course=course, can_access_content=True)
    part_dict = children[0]

    assert part_dict["status"] == IN_PROGRESS


@pytest.mark.django_db
def test_empty_course_part_row_has_no_url(mock_site_context):
    """A CoursePart with no viewable children gets url=None."""
    course: Course = CourseFactory(title="WithEmpty", slug="with-empty")
    empty_part: CoursePart = CoursePartFactory(title="Empty", slug="empty")
    course.items.create(child=empty_part, order=0)

    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)

    children = get_course_index(user=user, course=course, can_access_content=True)

    assert children[0]["url"] is None


@pytest.mark.django_db
def test_course_part_holding_a_failed_quiz_reads_as_needing_a_retry(mock_site_context):
    """A part whose only open work is a re-sit routes to it instead of locking.

    The quiz itself stays reachable so it can be retried, so a part row drawn as
    BLOCKED with no url would deny what its own child allows.
    """
    course: Course = CourseFactory(title="Retry", slug="retry")
    part: CoursePart = CoursePartFactory(title="Chapter", slug="chapter")
    first = TopicFactory(title="First", slug="first", content="first")
    quiz = FormFactory(
        title="Quiz",
        slug="quiz",
        strategy=FormStrategy.QUIZ,
        quiz_pass_percentage=80,
    )
    after = TopicFactory(title="After", slug="after", content="after")

    course.items.create(child=part, order=0)
    part.items.create(child=first, order=0)
    part.items.create(child=quiz, order=1)
    part.items.create(child=after, order=2)

    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    topic_completion(course, user, first, complete_time=timezone.now())
    form_attempt(
        course,
        user,
        quiz,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 2},
    )

    children = get_course_index(user=user, course=course, can_access_content=True)
    part_dict = children[0]

    quiz_index = course.viewable_items().index(quiz) + 1
    expected_url = reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": quiz_index},
    )
    assert part_dict["status"] == FAILED
    assert part_dict["url"] == expected_url


# The outline's course-part rows are what a screen reader walks, so the
# accessible text of each is asserted on the rendered markup.


def _outline_part_buttons(logged_in_client, user, course) -> list[str]:
    """The markup of every course-part toggle button in the player's outline."""
    response = logged_in_client(user).get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    content = response.content.decode()
    outline = content.split('<nav aria-label="Course outline">')[1].split("</nav>")[0]
    return re.findall(
        r'<button x-on:click="toggleExpanded".*?</button>', outline, re.DOTALL
    )


@pytest.mark.django_db
def test_course_part_toggle_hides_its_chevron_from_assistive_technology(
    mock_site_context, logged_in_client
):
    """State is conveyed by aria-expanded, so the expand/collapse icons never reach a screen reader."""
    course: Course = CourseFactory(title="Chevron", slug="chevron")
    part: CoursePart = CoursePartFactory(title="Chapter One", slug="chapter-one")
    course.items.create(child=TopicFactory(title="Landing", slug="landing"), order=0)
    course.items.create(child=part, order=1)
    part.items.create(child=TopicFactory(title="Inner", slug="inner"), order=0)
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)

    (button,) = _outline_part_buttons(logged_in_client, user, course)

    element = lxml.html.fromstring(button)
    chevrons = element.xpath('.//svg[@data-icon="expand" or @data-icon="collapse"]')
    assert chevrons
    assert all(
        svg.xpath('ancestor-or-self::*[@aria-hidden="true"]') for svg in chevrons
    )
    assert element.get("x-bind:aria-expanded")
    for hidden in element.xpath('.//*[@aria-hidden="true"]'):
        hidden.getparent().remove(hidden)
    announced_text = element.text_content()
    announced_labels = " ".join(element.xpath(".//@aria-label"))
    assert "Chapter One" in announced_text
    assert not re.search(r"expand|collapse", announced_text, re.IGNORECASE)
    assert not re.search(r"expand|collapse", announced_labels, re.IGNORECASE)


@pytest.mark.django_db
def test_course_part_row_announces_in_progress_over_completed_children(
    mock_site_context, logged_in_client
):
    """A part with three finished children and one outstanding is announced "In progress"."""
    course: Course = CourseFactory(title="Announce", slug="announce")
    part: CoursePart = CoursePartFactory(title="Core Concepts", slug="core-concepts")
    done = [
        TopicFactory(title=f"Done {n}", slug=f"done-{n}", content="x") for n in range(3)
    ]
    outstanding = TopicFactory(title="Outstanding", slug="outstanding", content="x")
    course.items.create(child=TopicFactory(title="Landing", slug="landing"), order=0)
    course.items.create(child=part, order=1)
    for order, topic in enumerate([*done, outstanding]):
        part.items.create(child=topic, order=order)
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)
    for topic in done:
        topic_completion(course, user, topic, complete_time=timezone.now())

    response = logged_in_client(user).get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": course.slug, "index": 1},
        )
    )
    outline = (
        response.content.decode()
        .split('<nav aria-label="Course outline">')[1]
        .split("</nav>")[0]
    )
    (button,) = re.findall(
        r'<button x-on:click="toggleExpanded".*?</button>', outline, re.DOTALL
    )
    button_text = " ".join(re.sub(r"<[^>]+>", " ", button).split())

    assert re.search(r"In progress.*Core Concepts", button_text)
    assert "Not started" not in button_text
    assert outline.count(">Completed<") == 3


# --- Deadlines stay off the course detail page ---


@pytest.fixture
def due_topic_course(mock_site_context):
    """A course holding one topic, a registered learner and the learner's logged-in client."""
    course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    user = UserFactory()
    client = Client()
    client.force_login(user)
    return course, topic, user, client


def _detail_html(client: Client, course: Course) -> str:
    response = client.get(
        reverse("learner_interface:course_detail", kwargs={"course_slug": course.slug})
    )
    assert response.status_code == 200
    return response.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "due_date", [date(2020, 1, 1), date(2999, 1, 1)], ids=["missed", "upcoming"]
)
def test_detail_outline_shows_a_registered_learner_no_deadline(
    due_topic_course, due_date: date
):
    """Deadlines show in the course player only; the outline reads the same for everyone."""
    course, topic, user, client = due_topic_course
    set_due_date(course, topic, due_date=due_date)
    course_progress_record(course, user)

    html = _detail_html(client, course)

    assert "<time" not in html
    assert "Missed deadline" not in html
    assert "Deadline" not in html
    assert "Overdue" not in html


@pytest.mark.django_db
def test_detail_outline_shows_a_part_child_no_deadline(mock_site_context):
    course = CourseFactory()
    part = CoursePartFactory()
    course.items.create(child=part, order=0)
    topic = TopicFactory()
    part.items.create(child=topic, order=0)
    user = UserFactory()
    set_due_date(course, topic, due_date=date(2020, 1, 1))
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)

    html = _detail_html(client, course)

    assert "<time" not in html
    assert "Missed deadline" not in html


@pytest.mark.django_db
def test_detail_outline_shows_a_visitor_no_deadline(due_topic_course):
    course, topic, _user, _client = due_topic_course
    set_due_date(course, topic, due_date=date(2020, 1, 1))

    html = _detail_html(Client(), course)

    assert "<time" not in html
    assert "Missed deadline" not in html


# --- The course detail outline: closed status for screen readers, no deadline information ---

AFTER_CLOSE = datetime(2020, 1, 10, 12, 0, tzinfo=UTC)
CLOSED_STATUS = '<span class="sr-only">Closed</span>'


def _without_sr_only(html: str) -> str:
    """The page with its screen-reader-only text removed, so a check reads what is on screen."""
    return re.sub(r'<span class="sr-only">[^<]*</span>', "", html)


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_detail_outline_marks_a_closed_topic_closed_without_a_date(due_topic_course):
    """The status agrees with the player's: a closed item reads Closed, not Not started."""
    course, topic, user, client = due_topic_course
    set_due_date(course, topic, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, close_items="on")
    course_progress_record(course, user)

    html = _detail_html(client, course)

    assert CLOSED_STATUS in html
    assert '<span class="sr-only">Not started</span>' not in html
    assert "Closed" not in _without_sr_only(html)
    assert "<time" not in html


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_detail_outline_marks_a_closed_failed_quiz_closed(mock_site_context):
    course = CourseFactory()
    form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=70)
    course.items.create(child=form, order=0)
    user = UserFactory()
    set_due_date(course, form, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, close_items="on")
    form_attempt(
        course,
        user,
        form,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 2},
    )
    client = Client()
    client.force_login(user)

    html = _detail_html(client, course)

    assert CLOSED_STATUS in html
    assert "Needs retry" not in html


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_detail_outline_marks_a_part_whose_child_closed_closed(mock_site_context):
    course = CourseFactory()
    part = CoursePartFactory()
    course.items.create(child=part, order=0)
    topic = TopicFactory()
    part.items.create(child=topic, order=0)
    user = UserFactory()
    set_due_date(course, topic, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, close_items="on")
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)

    html = _detail_html(client, course)

    assert html.count(CLOSED_STATUS) == 2
    visible_text = re.sub(r"<[^>]+>", " ", _without_sr_only(html))
    assert "Closed" not in visible_text
    assert "<time" not in html


# --- Course time limit on the stats strip ---


def _stats_strip_text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


@pytest.fixture
def time_limit_course(due_topic_course):
    """A 90-day time limit course and a learner registered on 1 Mar 2026."""
    course, _topic, user, client = due_topic_course
    course.time_limit_days = 90
    course.save()
    record = course_progress_record(
        course, user, created_at=datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    )
    return course, record, client


@pytest.mark.django_db
@pytest.mark.parametrize(
    "now",
    [datetime(2026, 4, 1, 10, 0, tzinfo=UTC), datetime(2026, 9, 1, 10, 0, tzinfo=UTC)],
    ids=["before_the_end", "after_the_end"],
)
def test_course_detail_shows_a_learner_the_time_limit_as_a_duration(
    time_limit_course, now: datetime
):
    course, _record, client = time_limit_course

    with time_machine.travel(now, tick=False):
        text = _stats_strip_text(_detail_html(client, course))

    assert "Time limit 90 days" in text
    assert "30 May 2026" not in text
    assert "Finish by" not in text
    assert "Time limit ended" not in text
    assert "Overdue" not in text
    assert "Missed deadline" not in text


@pytest.mark.django_db
def test_course_detail_shows_the_time_limit_once_the_course_is_complete(
    time_limit_course,
):
    course, record, client = time_limit_course
    record.completed_time = datetime(2026, 3, 20, 10, 0, tzinfo=UTC)
    record.save()

    assert "Time limit 90 days" in _stats_strip_text(_detail_html(client, course))


@pytest.mark.django_db
def test_course_detail_shows_a_visitor_the_time_limit(mock_site_context):
    course = CourseFactory(time_limit_days=90)

    assert "Time limit 90 days" in _stats_strip_text(_detail_html(Client(), course))


@pytest.mark.django_db
def test_course_detail_shows_a_one_day_time_limit_in_the_singular(mock_site_context):
    course = CourseFactory(time_limit_days=1)

    assert "Time limit 1 day " in _stats_strip_text(_detail_html(Client(), course))


@pytest.mark.django_db
def test_course_detail_shows_no_time_limit_cell_without_a_time_limit(
    due_topic_course,
):
    course, _topic, user, client = due_topic_course
    course_progress_record(course, user)

    assert "Time limit" not in _detail_html(client, course)


def _detail_response(course: Course) -> HttpResponse:
    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    return cast(HttpResponse, Client().get(url))


def _hero_between_byline_and_chip(html: str) -> str:
    start = html.index('data-testid="organisation-byline"')
    return html[start : html.index('data-testid="course-category-chip"', start)]


@pytest.mark.django_db
def test_context_organisation_is_the_named_organisation_for_a_single_organisation(
    mock_site_context,
):
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    organisation = OrganisationFactory()
    course.organisations.add(organisation)

    response = _detail_response(course)

    assert response.context["organisation"] == organisation


@pytest.mark.django_db
def test_context_organisation_is_none_for_a_multi_organisation_course(
    mock_site_context,
):
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(OrganisationFactory(), OrganisationFactory())

    response = _detail_response(course)

    assert response.context["organisation"] is None


@pytest.mark.django_db
def test_single_organisation_course_shows_byline_and_card_to_anonymous_visitor(
    mock_site_context,
):
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(OrganisationFactory(name="Solo Academy"))

    html = _detail_response(course).content.decode()

    assert html.count('data-testid="organisation-byline"') == 1
    assert html.count('data-testid="course-organisation-card"') == 1


@pytest.mark.django_db
def test_multi_organisation_course_shows_no_byline_or_card(mock_site_context):
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(OrganisationFactory(), OrganisationFactory())

    html = _detail_response(course).content.decode()

    assert 'data-testid="organisation-byline"' not in html
    assert 'data-testid="course-organisation-card"' not in html


@pytest.mark.django_db
def test_default_organisation_course_shows_no_byline_or_card(mock_site_context):
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(Organisation.objects.get(is_default=True))

    html = _detail_response(course).content.decode()

    assert 'data-testid="organisation-byline"' not in html
    assert 'data-testid="course-organisation-card"' not in html


@pytest.mark.django_db
def test_organisation_card_shows_the_bio_when_set(mock_site_context):
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(OrganisationFactory(bio="We teach carpentry."))

    html = _detail_response(course).content.decode()

    assert 'data-testid="course-organisation-bio"' in html
    assert "We teach carpentry." in html


@pytest.mark.django_db
def test_organisation_card_omits_the_bio_paragraph_when_empty(mock_site_context):
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(OrganisationFactory(bio=""))

    html = _detail_response(course).content.decode()

    assert 'data-testid="course-organisation-card"' in html
    assert 'data-testid="course-organisation-bio"' not in html


@pytest.mark.django_db
def test_organisation_bio_markup_is_escaped(mock_site_context):
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(OrganisationFactory(bio="Learn <b>bold</b> things"))

    html = _detail_response(course).content.decode()

    assert "Learn &lt;b&gt;bold&lt;/b&gt; things" in html
    assert "<b>bold</b>" not in html


@pytest.mark.django_db
def test_organisation_bio_newline_renders_a_line_break(mock_site_context):
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(OrganisationFactory(bio="First line\nSecond line"))

    html = _detail_response(course).content.decode()

    assert "First line<br>Second line" in html


@pytest.mark.django_db
def test_hero_byline_is_not_a_link(mock_site_context):
    course = CourseFactory(audience=CourseAudience.PUBLIC)
    course.organisations.add(OrganisationFactory())
    course.dashboard_category = CourseCategoryFactory()
    course.save()

    html = _detail_response(course).content.decode()

    assert "<a" not in _hero_between_byline_and_chip(html)


@pytest.mark.django_db
def test_detail_page_query_count_does_not_grow_with_items(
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
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )

    # The policy is resolved for a registered learner; with close_items off, the
    # deadlines themselves are not, since no row could read Closed.
    # The ContentType cache outlives a test, so fill it first: the count must not
    # depend on whether an earlier test in this process already did.
    ContentType.objects.get_for_model(Organisation)
    ContentType.objects.get_for_model(Cohort)
    with django_assert_max_num_queries(45):
        response = client.get(url)

    assert response.status_code == 200


# ---------------------------------------------------------------------------
# A learner whose access ended
# ---------------------------------------------------------------------------

ACCESS_ENDED_AT = datetime(2026, 9, 1, 10, 0, tzinfo=UTC)


def _ended_learner_detail(client: Client, **course_fields: object) -> Course:
    """A 30-day course whose policy ends access, for a learner registered in March."""
    course = cast(Course, CourseFactory(time_limit_days=30, **course_fields))
    course.items.create(child=TopicFactory(), order=0)
    CourseDeadlineConfigFactory(course=course, end_course_access="on")
    user = UserFactory()
    course_progress_record(
        course, user, created_at=datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    )
    client.force_login(user)
    return course


def _detail_response_as(client: Client, course: Course) -> HttpResponse:
    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    return cast(HttpResponse, client.get(url))


@pytest.mark.django_db
@time_machine.travel(ACCESS_ENDED_AT, tick=False)
def test_an_ended_learner_is_told_their_access_ended(mock_site_context, client):
    course = _ended_learner_detail(client)

    text = " ".join(
        re.sub(
            r"<[^>]+>", " ", _detail_response_as(client, course).content.decode()
        ).split()
    )

    assert (
        "Your access to this course ended on 31 Mar 2026, 23:59 UTC . "
        "Your progress is saved. Ask your educator to restore it." in text
    )


@pytest.mark.django_db
@time_machine.travel(ACCESS_ENDED_AT, tick=False)
def test_an_ended_learner_is_offered_no_start_continue_or_register_action(
    mock_site_context, client
):
    course = _ended_learner_detail(client)

    response = _detail_response_as(client, course)

    assert response.context["start_url"] is None
    assert response.context["cta_label"] is None
    assert "Start course" not in response.content.decode()


@pytest.mark.django_db
@time_machine.travel(ACCESS_ENDED_AT, tick=False)
def test_an_ended_learner_still_reaches_a_hidden_course(mock_site_context, client):
    course = _ended_learner_detail(client, visibility=CourseVisibility.HIDDEN)

    assert _detail_response_as(client, course).status_code == 200


@pytest.mark.django_db
@time_machine.travel(AFTER_CLOSE, tick=False)
def test_detail_outline_shows_no_deadline_label_on_a_closed_row(due_topic_course):
    course, topic, user, client = due_topic_course
    set_due_date(course, topic, due_date=date(2020, 1, 1))
    CourseDeadlineConfigFactory(course=course, close_items="on")
    course_progress_record(course, user)

    html = _detail_html(client, course)
    outline = lxml.html.fromstring(html).cssselect("nav[aria-label='Course outline']")[
        0
    ]
    row = outline.cssselect("li")[0]

    assert outline.cssselect('[data-testid="outline-row-date"]') == []
    assert outline.cssselect('[data-testid="deadline-label"]') == []
    assert row.cssselect("span.truncate")[0].getnext() is None


# --- The course detail outline: In progress chip on a started form ---

IN_PROGRESS_CHIP = '[data-testid="outline-row-in-progress"]'


def _detail_outline_chips(
    client: Client, course: Course, selector: str
) -> list[lxml.html.HtmlElement]:
    html = _detail_html(client, course)
    outline = lxml.html.fromstring(html).cssselect("nav[aria-label='Course outline']")[
        0
    ]
    return list(outline.cssselect(selector))


@pytest.fixture
def started_form_course(mock_site_context):
    """A one-form course, a registered learner and the learner's logged-in client."""
    course = CourseFactory()
    form = FormFactory()
    course.items.create(child=form, order=0)
    user = UserFactory()
    course_progress_record(course, user)
    client = Client()
    client.force_login(user)
    return course, form, user, client


@pytest.mark.django_db
def test_detail_outline_shows_in_progress_on_a_form_with_an_open_attempt(
    started_form_course,
):
    course, form, user, client = started_form_course
    form_attempt(course, user, form)

    [chip] = _detail_outline_chips(client, course, IN_PROGRESS_CHIP)

    assert "In progress" in chip.text_content()


@pytest.mark.django_db
def test_detail_outline_shows_no_in_progress_chip_on_a_form_not_started(
    started_form_course,
):
    course, _form, _user, client = started_form_course

    assert _detail_outline_chips(client, course, IN_PROGRESS_CHIP) == []


@pytest.mark.django_db
def test_detail_outline_shows_no_in_progress_chip_on_a_completed_form(
    started_form_course,
):
    course, form, user, client = started_form_course
    form_attempt(course, user, form, completed_time=timezone.now())

    assert _detail_outline_chips(client, course, IN_PROGRESS_CHIP) == []


@pytest.mark.django_db
def test_detail_outline_shows_no_in_progress_chip_on_an_opened_topic(
    due_topic_course,
):
    course, topic, user, client = due_topic_course
    topic_completion(course, user, topic, complete_time=None)

    assert _detail_outline_chips(client, course, IN_PROGRESS_CHIP) == []


@pytest.mark.django_db
def test_detail_outline_in_progress_chip_does_not_add_queries(
    started_form_course, django_assert_max_num_queries
):
    course, form, user, client = started_form_course
    url = reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )
    ContentType.objects.get_for_model(Organisation)
    ContentType.objects.get_for_model(Cohort)
    with django_assert_max_num_queries(45) as baseline:
        client.get(url)
    form_attempt(course, user, form)

    with django_assert_max_num_queries(len(baseline.captured_queries)):
        response = client.get(url)

    assert response.status_code == 200
    assert b"outline-row-in-progress" in response.content


# ---------------------------------------------------------------------------
# The Reference sub-section of Course content
# ---------------------------------------------------------------------------


def _reference_course(
    part_titles: list[str], *, course: Course | None = None
) -> Course:
    """A course with one reference part per title, each holding one topic."""
    course = course or cast(Course, CourseFactory())
    for order, title in enumerate(part_titles):
        part = CoursePartFactory(title=title)
        ContentCollectionItemFactory(
            collection_object=part, child_object=TopicFactory(), order=0
        )
        CourseReferencePartFactory(course=course, course_part=part, order=order)
    return course


def _reference_section(client: Client, course: Course) -> list[lxml.html.HtmlElement]:
    page = lxml.html.fromstring(_detail_response_as(client, course).content.decode())
    return list(page.cssselect('[data-testid="course-reference-outline"]'))


def _part_titles(section: lxml.html.HtmlElement) -> list[str]:
    return [
        button.cssselect("span.truncate")[0].text_content().strip()
        for button in section.cssselect('li[x-data="coursePart"] > button')
    ]


@pytest.mark.django_db
def test_detail_shows_reference_parts_as_outline_rows_without_links(
    mock_site_context: Site, client: Client
) -> None:
    course = _reference_course(["Glossary", "Cheat sheets"])

    (section,) = _reference_section(client, course)

    assert _part_titles(section) == ["Glossary", "Cheat sheets"]
    assert section.cssselect('nav[aria-label="Reference"]')
    assert section.cssselect("a") == []
    assert "registered learners" not in section.text_content()


@pytest.mark.django_db
def test_detail_puts_reference_inside_the_course_content_section(
    mock_site_context: Site, client: Client
) -> None:
    course = _reference_course(["Glossary"])

    (section,) = _reference_section(client, course)

    enclosing = section.getparent()
    assert enclosing.tag == "section"
    assert enclosing.cssselect("h2")[0].text_content().strip() == "Course content"
    assert section.cssselect("h2") == []


@pytest.mark.django_db
def test_detail_links_reference_topics_for_a_registered_learner(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    course = _reference_course(["Glossary"])
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course, is_active=True)

    (section,) = _reference_section(logged_in_client(user), course)

    [link] = section.cssselect("a")
    assert "/reference/" in link.get("href")


@pytest.mark.django_db
@time_machine.travel(ACCESS_ENDED_AT, tick=False)
def test_detail_shows_reference_parts_for_an_ended_learner_with_no_outline(
    mock_site_context: Site, client: Client
) -> None:
    course = _ended_learner_detail(client)
    _reference_course(["Glossary"], course=course)

    (section,) = _reference_section(client, course)

    assert _part_titles(section) == ["Glossary"]
    assert section.cssselect("a") == []


@pytest.mark.django_db
def test_detail_shows_no_reference_section_without_reference_parts(
    mock_site_context: Site, client: Client
) -> None:
    course = CourseFactory()

    assert _reference_section(client, course) == []


@pytest.mark.django_db
def test_detail_shows_no_reference_section_for_empty_parts(
    mock_site_context: Site, client: Client
) -> None:
    course = CourseFactory()
    CourseReferencePartFactory(course=course, course_part=CoursePartFactory())

    assert _reference_section(client, course) == []


@pytest.mark.django_db
def test_detail_shows_no_reference_section_for_parts_holding_no_topics(
    mock_site_context: Site, client: Client
) -> None:
    course = CourseFactory()
    part = CoursePartFactory()
    ContentCollectionItemFactory(
        collection_object=part, child_object=FormFactory(), order=0
    )
    CourseReferencePartFactory(course=course, course_part=part)

    assert _reference_section(client, course) == []


@pytest.mark.django_db
def test_detail_shows_no_reference_section_while_the_outline_is_in_development(
    mock_site_context: Site, client: Client
) -> None:
    course = _reference_course(
        ["Glossary"],
        course=cast(Course, CourseFactory(table_of_contents_in_development=True)),
    )

    assert _reference_section(client, course) == []


@pytest.mark.django_db
def test_detail_does_not_link_reference_topics_for_an_anonymous_visitor_a_backend_lets_in(
    mock_site_context: Site, client: Client, mocker: MockerFixture
) -> None:
    """The reference pages need a signed-in learner, so a backend that grants an
    anonymous request content access still gets the titles alone."""
    course = _reference_course(["Glossary"])
    backend = get_course_access_backend()
    granted = dataclasses.replace(
        backend.get_access(user=AnonymousUser(), course=course),
        can_access_content=True,
    )
    mocker.patch.object(backend, "get_access_for_request", return_value=granted)

    (section,) = _reference_section(client, course)

    assert _part_titles(section) == ["Glossary"]
    assert section.cssselect("a") == []


@pytest.mark.django_db
def test_detail_page_shows_nothing_about_revision_to_a_learner_with_due_questions(
    mock_site_context,
) -> None:
    course = CourseFactory()
    topic, _ = place_topic(course)
    question_testing_topic(topic)
    user = UserFactory()
    finish_topic(course_progress_record(course, user), topic)
    client = Client()
    client.force_login(user)

    html = _detail_html(client, course)

    assert "revision" not in html.lower()


# --- The detail page's call-to-action target ---


@pytest.fixture
def three_topic_course(mock_site_context):
    """A course of three topics and a registered learner with its logged-in client."""
    course = CourseFactory()
    topics = [TopicFactory() for _ in range(3)]
    for order, topic in enumerate(topics):
        course.items.create(child=topic, order=order)
    user = UserFactory()
    client = Client()
    client.force_login(user)
    return course, topics, user, client


def _cta_link(client: Client, course: Course, label: str) -> lxml.html.HtmlElement:
    """The detail page's link whose text is `label`."""
    document = lxml.html.fromstring(_detail_html(client, course))
    (link,) = [
        link
        for link in document.cssselect("a")
        if " ".join(link.text_content().split()) == label
    ]
    return link


def _item_url(course: Course, index: int) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": course.slug, "index": index},
    )


@pytest.mark.django_db
def test_continue_opens_the_reached_collection_item(three_topic_course):
    course, topics, user, client = three_topic_course
    topic_completion(course, user, topics[0], complete_time=timezone.now())
    record = course_progress_record(course, user)
    record.progress_percentage = 33
    record.save(update_fields=["progress_percentage"])

    link = _cta_link(client, course, "Continue")

    assert link.get("href") == _item_url(course, 2)


@pytest.mark.django_db
def test_start_course_opens_the_first_item(three_topic_course):
    course, _topics, user, client = three_topic_course
    course_progress_record(course, user)

    link = _cta_link(client, course, "Start course")

    assert link.get("href") == _item_url(course, 1)


@pytest.mark.django_db
def test_review_course_opens_the_first_item(three_topic_course):
    course, _topics, user, client = three_topic_course
    record = course_progress_record(course, user)
    record.progress_percentage = 100
    record.completed_time = timezone.now()
    record.save(update_fields=["progress_percentage", "completed_time"])

    link = _cta_link(client, course, "Review course")

    assert link.get("href") == _item_url(course, 1)


@pytest.mark.django_db
def test_start_course_on_a_course_with_no_items_opens_course_home(
    mock_site_context,
):
    course = CourseFactory()
    user = UserFactory()
    client = Client()
    client.force_login(user)
    course_progress_record(course, user)

    link = _cta_link(client, course, "Start course")

    assert link.get("href") == reverse(
        "learner_interface:course_home", kwargs={"course_slug": course.slug}
    )
