"""Tests for the course details panel."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

import lxml.html
import pytest

from django.contrib.sites.models import Site
from django.db.models import Field
from django.test import Client
from django.utils.text import capfirst

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseCategoryFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course as CourseModel
from freedom_ls.educator_interface.panels.course.panels import CourseDetailsPanel
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _interface_url,
    organisation_admin_viewer,
)
from freedom_ls.organisations.factories import OrganisationFactory


def test_course_details_panel_does_not_edit_visibility() -> None:
    """The educator course details panel never exposes visibility for editing."""
    assert "visibility" not in CourseDetailsPanel.fields


def _registration_panels(document: lxml.html.HtmlElement) -> list[str | None]:
    return [
        section.get("data-panel")
        for section in document.cssselect(
            "section[data-panel='cohorts'], section[data-panel='learners']"
        )
    ]


def _course_details_rows(client: Client, course: CourseModel) -> dict[str, str]:
    """Each row of the Details panel, its value by its label."""
    organisation = OrganisationFactory()
    document = _get_document(
        client, _interface_url(organisation.slug, f"courses/{course.pk}")
    )
    (panel,) = document.cssselect("section[data-panel='details']")
    return {
        row.cssselect("dt")[0].text_content().strip(): " ".join(
            row.cssselect("dd")[0].text_content().split()
        )
        for row in panel.cssselect("dl > div")
    }


def _label(field: str) -> str:
    """The label the Details panel gives a course field's row."""
    if field in CourseDetailsPanel.labels:
        return CourseDetailsPanel.labels[field]
    model_field = CourseModel._meta.get_field(field)
    assert isinstance(model_field, Field)
    return capfirst(str(model_field.verbose_name))


@pytest.mark.django_db
def test_course_details_show_each_set_field_with_the_learner_label(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course = CourseFactory(
        title="Algebra",
        subtitle="Start here",
        difficulty="beginner",
        estimated_duration=timedelta(hours=2),
        time_limit_days=90,
        learning_outcomes=["Solve equations", "Plot graphs"],
        dashboard_category=CourseCategoryFactory(title="Maths"),
    )
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=0
    )

    rows = _course_details_rows(staff_client, course)

    assert {
        field: rows[_label(field)]
        for field in (
            "subtitle",
            "dashboard_category",
            "get_difficulty_display",
            "display_estimated_duration",
            "display_time_limit",
            "lesson_count",
        )
    } == {
        "subtitle": "Start here",
        "dashboard_category": "Maths",
        "get_difficulty_display": "Beginner",
        "display_estimated_duration": "~2 hours",
        "display_time_limit": "90 days",
        "lesson_count": "1",
    }
    assert rows[_label("get_visibility_display")] == course.get_visibility_display()
    outcomes = rows[_label("learning_outcomes")]
    assert "Solve equations" in outcomes
    assert "Plot graphs" in outcomes


@pytest.mark.django_db
def test_course_details_list_each_learning_outcome_on_its_own(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    """An outcome can hold a comma, so joining them with commas would lose
    where one ends and the next begins."""
    organisation = OrganisationFactory()
    course = CourseFactory(learning_outcomes=["Read, write and speak", "Plan"])

    document = _get_document(
        staff_client, _interface_url(organisation.slug, f"courses/{course.pk}")
    )
    (panel,) = document.cssselect("section[data-panel='details']")

    items = [
        li.text_content().strip() for li in panel.cssselect("ul li > span:last-child")
    ]
    assert items == ["Read, write and speak", "Plan"]


@pytest.mark.django_db
def test_course_details_leave_out_rows_without_a_value(
    mock_site_context: Site, staff_client: Client
) -> None:
    course = CourseFactory(
        subtitle="",
        estimated_duration=None,
        time_limit_days=None,
        learning_outcomes=[],
    )

    rows = _course_details_rows(staff_client, course)

    for field in (
        "subtitle",
        "display_estimated_duration",
        "display_time_limit",
        "learning_outcomes",
    ):
        assert _label(field) not in rows
    assert rows[_label("lesson_count")] == "0"


@pytest.mark.django_db
def test_course_details_lesson_count_reads_the_number_of_topics(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    course = CourseFactory()
    for order in range(3):
        ContentCollectionItemFactory(
            collection_object=course, child_object=TopicFactory(), order=order
        )

    assert _course_details_rows(staff_client, course)[_label("lesson_count")] == "3"


@pytest.mark.django_db
def test_a_content_maintainers_overview_has_no_registration_panels(
    content_maintainer: Client,
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory()
    course.organisations.add(organisation)
    base = _interface_url(organisation.slug, f"courses/{course.pk}")

    overview = _get_document(content_maintainer, f"{base}/__tabs/overview")
    statuses = {
        panel: content_maintainer.get(
            f"{base}/__tabs/overview/__panels/{panel}"
        ).status_code
        for panel in ("cohorts", "learners")
    }

    assert _registration_panels(overview) == []
    assert statuses == {"cohorts": 404, "learners": 404}


@pytest.mark.django_db
def test_an_organisation_admins_overview_keeps_the_registration_panels(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = OrganisationFactory()
    course = CourseFactory()
    course.organisations.add(organisation)
    client = logged_in_client(organisation_admin_viewer(organisation))
    base = _interface_url(organisation.slug, f"courses/{course.pk}")

    overview = _get_document(client, f"{base}/__tabs/overview")

    assert _registration_panels(overview) == ["cohorts", "learners"]
