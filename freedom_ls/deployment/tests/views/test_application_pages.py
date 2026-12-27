"""What the course page and the dashboard show about a learner's applications."""

from __future__ import annotations

import re
from typing import cast

import pytest

from django.contrib.sites.models import Site
from django.http import HttpResponse
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import FormStrategy
from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.course_applications"):
    pytest.skip("course_applications not installed", allow_module_level=True)
if app_not_installed("freedom_ls.learner_interface"):
    pytest.skip("learner_interface not installed", allow_module_level=True)

from freedom_ls.course_applications.factories import CourseApplicationFactory
from freedom_ls.learner_interface.utils import BLOCKED

_APPLICANT_DETAILS = {
    "email": "ada@example.com",
    "first_name": "Ada",
    "last_name": "Lovelace",
}


def _gated_form_course(title: str = "Gated Course") -> Course:
    return cast(
        Course,
        CourseFactory(
            title=title,
            access_config={"access_type": "application_gated"},
            application_form=FormFactory(strategy=FormStrategy.UNSCORED),
        ),
    )


def _details_post_url(course: Course) -> str:
    return reverse(
        "course_applications:applicant_details", kwargs={"course_slug": course.slug}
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


def _detail_url(course: Course) -> str:
    return reverse(
        "learner_interface:course_detail", kwargs={"course_slug": course.slug}
    )


@pytest.mark.django_db
def test_course_detail_offers_an_anonymous_visitor_the_application_for_a_gated_course(
    mock_site_context, course_with_topic
):
    """The access backend must not query applications for an anonymous user."""
    course = course_with_topic(access_type="application_gated")

    response = Client().get(_detail_url(course))

    apply_url = reverse(
        "course_applications:apply", kwargs={"course_slug": course.slug}
    )
    children = response.context["children"]
    assert response.status_code == 200
    assert apply_url in response.content.decode()
    assert response.context["cta_label"]
    assert children, "Expected at least one ToC item"
    assert all(child["status"] == BLOCKED for child in children)


@pytest.mark.django_db
def test_anonymous_applicant_sees_view_my_application_on_the_course_page(
    mock_site_context, settings
):
    settings.REQUIRE_TERMS_ACCEPTANCE = False
    course = _gated_form_course()
    client = Client()
    posted = client.post(_details_post_url(course), _APPLICANT_DETAILS)
    application_pk = re.findall(r"[0-9a-f-]{36}", posted["Location"])[0]

    response = client.get(_detail_url(course))

    status_url = reverse("course_applications:status", kwargs={"pk": application_pk})
    content = response.content.decode()
    assert response.context["start_url"] == status_url
    assert status_url in content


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
    assert response.context["start_url"] == apply_url
    assert response.context["secondary_cta_url"] == status_url
    assert response.context["secondary_cta_label"]
    assert f'href="{status_url}"' in content


@pytest.mark.django_db
def test_gated_course_without_an_application_has_no_secondary_link(
    mock_site_context: Site,
) -> None:
    course = _gated_form_course()
    user = UserFactory()
    client = Client()
    client.force_login(user)

    response = client.get(_detail_url(course))

    assert response.context["start_url"] == reverse(
        "course_applications:apply", kwargs={"course_slug": course.slug}
    )
    assert response.context["secondary_cta_url"] is None


@pytest.mark.django_db
def test_fresh_anonymous_visitor_is_still_offered_the_application_on_a_gated_course(
    mock_site_context, settings
):
    settings.REQUIRE_TERMS_ACCEPTANCE = False
    course = _gated_form_course()
    Client().post(_details_post_url(course), _APPLICANT_DETAILS)

    response = Client().get(_detail_url(course))

    assert response.context["start_url"] == reverse(
        "course_applications:apply", kwargs={"course_slug": course.slug}
    )


@pytest.mark.django_db
def test_dashboard_with_active_application_shows_status_link(
    mock_site_context, logged_in_client, course_with_topic
):
    """Dashboard shows the status link for an in-flight application."""
    course = course_with_topic(access_type="application_gated")
    user = UserFactory()
    application = CourseApplicationFactory(user=user, course=course)
    client = logged_in_client(user)

    response = client.get(reverse("learner_interface:dashboard"))

    assert response.status_code == 200
    body = response.content.decode()
    status_url = reverse("course_applications:status", kwargs={"pk": application.pk})
    assert status_url in body


@pytest.mark.django_db
def test_anonymous_dashboard_lists_the_drafts_the_session_holds(
    mock_site_context, settings
):
    """Each draft row links to its status page and names no applicant."""
    settings.REQUIRE_TERMS_ACCEPTANCE = False
    client = Client()
    # A session holding no drafts gets no applications panel.
    before = client.get(reverse("learner_interface:dashboard")).content.decode()
    assert 'id="applications-page"' not in before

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
