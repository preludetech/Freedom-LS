"""Seed a long course and a short one for comparing the cost of a player step.

Idempotently creates, on one site (default: FORCE_SITE_NAME, else DemoDev):

1. ``Warehouse Operations Programme`` (slug ``warehouse-operations-programme``):
   published and free, ``--parts`` parts (default 20) of ``--topics`` topics each
   (default 15).
2. ``Forklift Safety Basics`` (slug ``forklift-safety-basics``): one part of five
   topics, the same shape at the small end.
3. ``nomvula.khumalo@yourbrand.test``: registered on both courses, with no progress.

The login convention in this project is password == email address.

Usage:
    uv run python manage.py qa_create_large_course_player [--site-name DemoDev]
        [--parts 20] [--topics 15]
"""

from typing import cast

import djclick as click

from django.contrib.sites.models import Site

from freedom_ls.content_engine.factories import CourseFactory, CoursePartFactory
from freedom_ls.content_engine.models import Course, CoursePart, CourseVisibility
from freedom_ls.qa_helpers.management.commands.qa_create_dashboard_paging_fixtures import (
    _get_or_create_user,
    _get_site,
    _register,
)
from freedom_ls.qa_helpers.management.commands.qa_create_outline_render_scenario import (
    _ensure_topic,
    _place,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option

LARGE_COURSE_SLUG = "warehouse-operations-programme"
LARGE_COURSE_TITLE = "Warehouse Operations Programme"
SMALL_COURSE_SLUG = "forklift-safety-basics"
SMALL_COURSE_TITLE = "Forklift Safety Basics"
SMALL_COURSE_TOPICS = 5

LEARNER_EMAIL = "nomvula.khumalo@yourbrand.test"
LEARNER_FIRST_NAME = "Nomvula"
LEARNER_LAST_NAME = "Khumalo"


def _ensure_course(site: Site, *, slug: str, title: str) -> Course:
    fields = {
        "title": title,
        "description": f"{title}, seeded to compare the cost of a player step.",
        "content": f"# {title}\n\nA course of parts and topics.",
        "access_config": {"access_type": "free"},
        "visibility": CourseVisibility.PUBLISHED,
    }
    course: Course | None = Course.objects.filter(slug=slug, site=site).first()
    if course is None:
        return cast(Course, CourseFactory(slug=slug, site=site, **fields))
    for name, value in fields.items():
        setattr(course, name, value)
    course.save(update_fields=list(fields.keys()))
    return course


def _ensure_part(site: Site, *, slug: str, title: str) -> CoursePart:
    part: CoursePart | None = CoursePart.objects.filter(slug=slug, site=site).first()
    if part is None:
        return cast(CoursePart, CoursePartFactory(slug=slug, title=title, site=site))
    part.title = title
    part.save(update_fields=["title"])
    return part


def _ensure_parts_of_topics(
    site: Site, *, slug: str, title: str, parts: int, topics: int
) -> Course:
    """The course ``slug`` holding ``parts`` parts of ``topics`` topics each."""
    course = _ensure_course(site, slug=slug, title=title)
    for part_number in range(1, parts + 1):
        part = _ensure_part(
            site,
            slug=f"{slug}-module-{part_number}",
            title=f"{title}, module {part_number}",
        )
        _place(site, course=course, child=part, order=part_number)
        for topic_number in range(1, topics + 1):
            topic = _ensure_topic(
                site,
                slug=f"{slug}-module-{part_number}-lesson-{topic_number}",
                title=f"Module {part_number}, lesson {topic_number}",
                content=f"A short lesson, number {topic_number} of module {part_number}.",
            )
            _place(site, course=part, child=topic, order=topic_number)
    # Re-query: the instance memoises the items it had before the placements.
    return cast(Course, Course.objects.get(pk=course.pk))


@click.command()
@seed_site_name_option()
@click.option(
    "--parts", default=20, show_default=True, help="Parts in the long course."
)
@click.option(
    "--topics", default=15, show_default=True, help="Topics in each part of it."
)
def command(site_name: str, parts: int, topics: int) -> None:
    """Seed a long course, a short one and a learner registered on both."""
    site = _get_site(site_name)
    large = _ensure_parts_of_topics(
        site,
        slug=LARGE_COURSE_SLUG,
        title=LARGE_COURSE_TITLE,
        parts=parts,
        topics=topics,
    )
    small = _ensure_parts_of_topics(
        site,
        slug=SMALL_COURSE_SLUG,
        title=SMALL_COURSE_TITLE,
        parts=1,
        topics=SMALL_COURSE_TOPICS,
    )
    learner = _get_or_create_user(
        site, LEARNER_EMAIL, LEARNER_FIRST_NAME, LEARNER_LAST_NAME
    )
    for course in (large, small):
        record = _register(learner, course, site)
        click.echo(
            f"Course {course.pk} {course.slug}: {len(course.viewable_items())} items; "
            f"record {record.pk}"
        )
    click.echo(f"Login: {LEARNER_EMAIL} / {LEARNER_EMAIL}")
