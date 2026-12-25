"""Complete and undo the named items' completion for the named learner."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import cast

import djclick as click
import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import FormProgress
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.qa_helpers.retirement import course_rows, retire

pytestmark = pytest.mark.dev_tooling


@pytest.fixture
def qa_site(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


def _complete(record: CourseProgress, *titles: str) -> None:
    call_command(
        "qa_set_item_completion",
        "--learner",
        record.learner.user.email,
        "--course-slug",
        record.course.slug,
        *[arg for title in titles for arg in ("--item", title)],
        "--action",
        "complete",
    )


@pytest.mark.django_db
def test_undo_removes_only_the_named_items_of_the_named_learner(qa_site: Site) -> None:
    course = cast(Course, CourseFactory(slug="qa-completion-course"))
    for title in ("Intro", "Outro"):
        ContentCollectionItemFactory(
            collection_object=course, child_object=TopicFactory(title=title)
        )
    ContentCollectionItemFactory(
        collection_object=course, child_object=FormFactory(title="Quiz")
    )
    record = cast(CourseProgress, CourseProgressFactory(course=course))
    bystander = cast(CourseProgress, CourseProgressFactory(course=course))
    _complete(record, "Intro", "Outro", "Quiz")
    _complete(bystander, "Intro", "Quiz")

    call_command(
        "qa_set_item_completion",
        "--learner",
        record.learner.user.email,
        "--course-slug",
        course.slug,
        "--item",
        "Intro",
        "--item",
        "Quiz",
        "--action",
        "undo",
    )

    titles = set(
        TopicProgress._base_manager.filter(course_progress=record).values_list(
            "topic__title", flat=True
        )
    )
    assert titles == {"Outro"}
    assert not FormProgress._base_manager.filter(user=record.learner.user).exists()
    assert TopicProgress._base_manager.filter(course_progress=bystander).count() == 1
    assert FormProgress._base_manager.filter(user=bystander.learner.user).count() == 1
    record.refresh_from_db()
    assert 0 < record.progress_percentage < 100


@pytest.mark.django_db
def test_finish_course_stamps_the_course_at_the_given_completion_time(
    qa_site: Site,
) -> None:
    """The course completion was stamped now, after a backdated item's time."""
    course = cast(Course, CourseFactory(slug="qa-completion-course"))
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(title="Intro")
    )
    record = cast(CourseProgress, CourseProgressFactory(course=course))
    completed_at = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)

    call_command(
        "qa_set_item_completion",
        "--learner",
        record.learner.user.email,
        "--course-slug",
        course.slug,
        "--item",
        "Intro",
        "--action",
        "complete",
        "--completed-at",
        completed_at.isoformat(),
        "--finish-course",
    )

    record.refresh_from_db()
    assert record.completed_time == completed_at
    assert record.created_at < completed_at
    assert record.started_at is not None
    assert record.started_at < completed_at


@pytest.mark.django_db
def test_a_completion_time_is_refused_with_undo(qa_site: Site) -> None:
    """--completed-at was silently ignored when undoing."""
    course = cast(Course, CourseFactory(slug="qa-completion-course"))
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(title="Intro")
    )
    record = cast(CourseProgress, CourseProgressFactory(course=course))

    with pytest.raises(click.ClickException, match="--completed-at"):
        call_command(
            "qa_set_item_completion",
            "--learner",
            record.learner.user.email,
            "--course-slug",
            course.slug,
            "--item",
            "Intro",
            "--action",
            "undo",
            "--completed-at",
            "2026-12-01T10:00:00+00:00",
        )


@pytest.mark.django_db
def test_a_completion_time_that_is_not_a_real_date_is_refused(qa_site: Site) -> None:
    """A well-formed but impossible date crashed with a traceback."""
    course = cast(Course, CourseFactory(slug="qa-completion-course"))
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(title="Intro")
    )
    record = cast(CourseProgress, CourseProgressFactory(course=course))

    with pytest.raises(click.ClickException, match="2026-02-30T10:00"):
        call_command(
            "qa_set_item_completion",
            "--learner",
            record.learner.user.email,
            "--course-slug",
            course.slug,
            "--item",
            "Intro",
            "--action",
            "complete",
            "--completed-at",
            "2026-02-30T10:00",
        )

    assert not TopicProgress._base_manager.filter(course_progress=record).exists()


@pytest.mark.django_db
def test_an_item_of_a_retired_course_can_be_completed(qa_site: Site) -> None:
    """A retired course had no live items, so no item title matched."""
    course = cast(Course, CourseFactory(slug="qa-completion-course"))
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(title="Intro")
    )
    record = cast(CourseProgress, CourseProgressFactory(course=course))
    retire([course_rows(course)])
    completed_at = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)

    call_command(
        "qa_set_item_completion",
        "--learner",
        record.learner.user.email,
        "--course-slug",
        course.slug,
        "--item",
        "Intro",
        "--action",
        "complete",
        "--completed-at",
        completed_at.isoformat(),
    )

    progress = TopicProgress._base_manager.get(course_progress=record)
    assert progress.complete_time == completed_at


@pytest.mark.django_db
def test_completing_on_a_retired_course_measures_the_percentage_against_its_items(
    qa_site: Site,
) -> None:
    """A retired course has no live items, so the recalculation wrote 0%."""
    course = cast(Course, CourseFactory(slug="qa-completion-course"))
    for title in ("Intro", "Outro"):
        ContentCollectionItemFactory(
            collection_object=course, child_object=TopicFactory(title=title)
        )
    record = cast(CourseProgress, CourseProgressFactory(course=course))
    retire([course_rows(course)])

    _complete(record, "Intro")

    record.refresh_from_db()
    assert record.progress_percentage == 50
