"""Tests for the course details context and hero partial shared by the learner
page and the educator preview."""

from __future__ import annotations

import lxml.html
import pytest

from django.template.loader import render_to_string

from freedom_ls.content_engine.course_details import course_details_context
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.organisations.factories import OrganisationFactory

HERO_TEMPLATE = "content_engine/partials/course_details_hero.html"


def _course_with_topics(count: int) -> Course:
    course: Course = CourseFactory()
    for order in range(count):
        course.items.create(child=TopicFactory(), order=order)
    return course


def _render_hero(course: Course, **extra: object) -> str:
    context = {
        **course_details_context(course),
        "course": course,
        "extra_stats": [],
        "in_modal": False,
        **extra,
    }
    return render_to_string(HERO_TEMPLATE, context)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("topic_count", "label"),
    [(0, "0 lessons"), (1, "1 lesson"), (2, "2 lessons")],
)
def test_lesson_count_label_pluralises(
    mock_site_context, topic_count: int, label: str
) -> None:
    course = _course_with_topics(topic_count)

    context = course_details_context(course)

    assert context["lesson_count"] == topic_count
    assert context["lesson_count_label"] == label


@pytest.mark.django_db
def test_includes_assessments_reflects_a_form_child(mock_site_context) -> None:
    with_form = _course_with_topics(1)
    with_form.items.create(child=FormFactory(), order=5)

    assert course_details_context(with_form)["includes_assessments"] is True
    assert (
        course_details_context(_course_with_topics(1))["includes_assessments"] is False
    )


@pytest.mark.django_db
def test_organisation_is_the_single_non_default_organisation(
    mock_site_context,
) -> None:
    course = CourseFactory()
    organisation = OrganisationFactory()
    course.organisations.add(organisation)

    assert course_details_context(course)["organisation"] == organisation


@pytest.mark.django_db
def test_organisation_is_none_for_a_multi_organisation_course(
    mock_site_context,
) -> None:
    course = CourseFactory()
    course.organisations.add(OrganisationFactory(), OrganisationFactory())

    assert course_details_context(course)["organisation"] is None


@pytest.mark.django_db
def test_hero_renders_each_extra_stat(mock_site_context) -> None:
    course = _course_with_topics(1)

    html = _render_hero(
        course,
        extra_stats=[{"icon": "check", "label": "Enrolment", "value": "Open to all"}],
    )

    assert "Enrolment" in html
    assert "Open to all" in html


@pytest.mark.django_db
@pytest.mark.parametrize(("in_modal", "layout"), [(False, "page"), (True, "modal")])
def test_hero_layout_follows_whether_it_is_in_a_modal(
    mock_site_context, in_modal: bool, layout: str
) -> None:
    html = _render_hero(_course_with_topics(1), in_modal=in_modal)

    (hero,) = lxml.html.fromstring(html).xpath("//*[@data-testid='course-hero']")
    assert hero.get("data-layout") == layout
