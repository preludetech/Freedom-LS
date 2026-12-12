"""Seed the course-outline and dashboard-category render QA scenario.

Idempotently creates, on one site (default: FORCE_SITE_NAME, else DemoDev):

1. ``QA Outline Course`` (slug ``qa-outline-course``): published and free, five
   topics in one level (no parts), ``Outline One`` .. ``Outline Five``, each a
   paragraph of plain content with no minimum learning time.
2. ``qa.outline@example.com``: registered on it with no progress at all. Its
   progress record sits at 0% with no start, no resume pointer and no
   ``TopicProgress`` rows.
3. ``qa.paused@example.com``: registered on it with ``Outline One`` complete
   and an open ``CoursePause`` on the progress record.
4. ``QA Markdown Category``: shown on the dashboard, an inline-Markdown
   description, holding the free published course ``QA Markdown Course``.
5. ``QA Hostile Category``: shown on the dashboard, a description of raw HTML,
   a script tag and a ``javascript:`` link, holding ``QA Hostile Course``.

Neither learner is registered on the two category courses, so both courses stay
in the discovery pool: a registered course drops out of the category sections.

Each run puts the two learners back in their starting state. Opening a topic in
the browser writes a ``TopicProgress`` row and a resume pointer, so the run
deletes the learners' topic rows on ``QA Outline Course`` and clears the
record's timings before rebuilding them. It deletes nothing else.

The login convention in this project is password == email address.

Usage:
    uv run python manage.py qa_create_outline_render_scenario [--site-name DemoDev]
"""

from dataclasses import dataclass
from datetime import timedelta
from typing import cast

import djclick as click

from django.contrib.contenttypes.models import ContentType as DjangoContentType
from django.contrib.sites.models import Site
from django.utils import timezone

from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseCategoryFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CourseCategory,
    CourseVisibility,
    Topic,
)
from freedom_ls.deadlines.factories import CoursePauseFactory
from freedom_ls.deadlines.models import CoursePause
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.qa_helpers.management.commands.qa_create_dashboard_paging_fixtures import (
    _get_or_create_user,
    _get_site,
    _register,
)
from freedom_ls.qa_helpers.management.commands.qa_set_item_completion import (
    _complete_topic,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option

OUTLINE_COURSE_SLUG = "qa-outline-course"
OUTLINE_COURSE_TITLE = "QA Outline Course"
OUTLINE_TOPIC_TITLES = [
    "Outline One",
    "Outline Two",
    "Outline Three",
    "Outline Four",
    "Outline Five",
]

OUTLINE_EMAIL = "qa.outline@example.com"
PAUSED_EMAIL = "qa.paused@example.com"
PAUSE_REASON = "QA outline render: learner on leave."


@dataclass(frozen=True)
class CategorySpec:
    slug: str
    title: str
    order: int
    description: str
    course_slug: str
    course_title: str


MARKDOWN_CATEGORY = CategorySpec(
    slug="qa-markdown-category",
    title="QA Markdown Category",
    order=70,
    description=(
        "These are regulated. **IMPORTANT:** read the *rules* and the "
        "[guide](https://example.com) first. Use snake_case_names."
    ),
    course_slug="qa-markdown-course",
    course_title="QA Markdown Course",
)

HOSTILE_CATEGORY = CategorySpec(
    slug="qa-hostile-category",
    title="QA Hostile Category",
    order=71,
    description=(
        "# Heading <script>alert(1)</script> <img src=x onerror=alert(1)> "
        "[click](javascript:alert(1))"
    ),
    course_slug="qa-hostile-course",
    course_title="QA Hostile Course",
)


def _ensure_topic(site: Site, *, slug: str, title: str, content: str) -> Topic:
    """A topic keyed on (slug, site), with no minimum learning time."""
    fields = {
        "title": title,
        "content": content,
        "minimum_learning_minutes": None,
        "minimum_learning_estimated": False,
    }
    topic: Topic | None = Topic.objects.filter(slug=slug, site=site).first()
    if topic is None:
        return cast(Topic, TopicFactory(slug=slug, site=site, **fields))
    for name, value in fields.items():
        setattr(topic, name, value)
    topic.save(update_fields=list(fields.keys()))
    return topic


def _place(site: Site, *, course: Course, child: Topic | Form, order: int) -> None:
    """Place a topic or form in a course at a fixed position."""
    item: ContentCollectionItem | None = ContentCollectionItem.objects.filter(
        collection_type=DjangoContentType.objects.get_for_model(course),
        collection_id=course.pk,
        child_type=DjangoContentType.objects.get_for_model(child),
        child_id=child.pk,
        site=site,
    ).first()
    if item is None:
        ContentCollectionItemFactory(
            collection_object=course, child_object=child, site=site, order=order
        )
    elif item.order != order:
        item.order = order
        item.save(update_fields=["order"])


def _ensure_course(
    site: Site,
    *,
    slug: str,
    title: str,
    category: CourseCategory | None,
    topics: list[tuple[str, str, str]],
) -> Course:
    """A published, free course holding ``topics`` (slug, title, content) in order."""
    fields = {
        "title": title,
        "description": f"{title}, seeded for the outline and category render QA.",
        "content": f"# {title}\n\nA short QA course.",
        "access_config": {"access_type": "free"},
        "visibility": CourseVisibility.PUBLISHED,
        "dashboard_category": category,
    }
    course: Course | None = Course.objects.filter(slug=slug, site=site).first()
    if course is None:
        course = cast(Course, CourseFactory(slug=slug, site=site, **fields))
    else:
        for name, value in fields.items():
            setattr(course, name, value)
        course.save(update_fields=list(fields.keys()))
    course.categories.set([category] if category is not None else [])
    for order, (topic_slug, topic_title, content) in enumerate(topics):
        topic = _ensure_topic(site, slug=topic_slug, title=topic_title, content=content)
        _place(site, course=course, child=topic, order=order)
    # Re-query: viewable_items() memoises, so the instance above would keep
    # reporting the outline it had before the topics were placed.
    return cast(Course, Course.objects.get(pk=course.pk))


def _ensure_category(site: Site, spec: CategorySpec) -> CourseCategory:
    fields = {
        "title": spec.title,
        "order": spec.order,
        "description": spec.description,
        "show_on_dashboard": True,
        "retired_at": None,
    }
    category: CourseCategory | None = CourseCategory.objects.filter(
        slug=spec.slug, site=site
    ).first()
    if category is None:
        return cast(
            CourseCategory, CourseCategoryFactory(slug=spec.slug, site=site, **fields)
        )
    for name, value in fields.items():
        setattr(category, name, value)
    category.save(update_fields=list(fields.keys()))
    return category


def reset_record(record: CourseProgress) -> None:
    """Put a progress record back to untouched: no topic rows, no timings, 0%.

    Only this record's own ``TopicProgress`` rows are deleted.
    """
    rows = TopicProgress._base_manager.filter(course_progress=record)
    for row in rows:
        click.echo(
            f"  removing TopicProgress {row.pk} [{row.site_id}] {row.topic_id} "
            f"complete_time={row.complete_time}"
        )
    click.echo(f"  removed: {rows.delete()}")
    CourseProgress._base_manager.filter(pk=record.pk).update(
        started_at=None,
        last_accessed_time=None,
        last_accessed_item=None,
        progress_percentage=0,
        completed_time=None,
    )
    record.refresh_from_db()


def _ensure_open_pause(
    site: Site, record: CourseProgress, started_days_ago: int
) -> CoursePause:
    """The record's open pause with no planned resume day, created when it has none."""
    existing: CoursePause | None = CoursePause._base_manager.filter(
        course_progress=record, ended_at__isnull=True
    ).first()
    if existing is not None:
        if existing.planned_resume_on is not None:
            existing.planned_resume_on = None
            existing.save(update_fields=["planned_resume_on"])
        return existing
    return cast(
        CoursePause,
        CoursePauseFactory(
            site=site,
            course_progress=record,
            started_at=timezone.now() - timedelta(days=started_days_ago),
            reason=PAUSE_REASON,
        ),
    )


@click.command()
@seed_site_name_option()
def command(site_name: str) -> None:
    """Seed the outline course, its two learners and the two QA categories."""
    site = _get_site(site_name)
    now = timezone.now()

    course = _ensure_course(
        site,
        slug=OUTLINE_COURSE_SLUG,
        title=OUTLINE_COURSE_TITLE,
        category=None,
        topics=[
            (
                f"{OUTLINE_COURSE_SLUG}-{title.lower().replace(' ', '-')}",
                title,
                f"This is {title}, a plain paragraph of QA content with no "
                "minimum learning time.",
            )
            for title in OUTLINE_TOPIC_TITLES
        ],
    )
    click.echo(f"Course {course.pk} {course.slug} {course.title!r}")
    items = list(course.viewable_collection_items())
    for item in items:
        click.echo(f"  item {item.pk} order={item.order} {item.child}")

    outline_user = _get_or_create_user(site, OUTLINE_EMAIL, "Quinn", "Outline")
    outline_record = _register(outline_user, course, site)
    click.echo(f"User {outline_user.pk} {OUTLINE_EMAIL}: record {outline_record.pk}")
    reset_record(outline_record)

    paused_user = _get_or_create_user(site, PAUSED_EMAIL, "Pat", "Paused")
    paused_record = _register(paused_user, course, site)
    click.echo(f"User {paused_user.pk} {PAUSED_EMAIL}: record {paused_record.pk}")
    reset_record(paused_record)
    _complete_topic(site, paused_record, items[0])
    TopicProgress._base_manager.filter(course_progress=paused_record).update(
        start_time=now - timedelta(days=4), complete_time=now - timedelta(days=4)
    )
    CourseProgress._base_manager.filter(pk=paused_record.pk).update(
        started_at=now - timedelta(days=4),
        last_accessed_time=now - timedelta(days=4),
        last_accessed_item=items[0],
    )
    paused_record.refresh_from_db()
    pause = _ensure_open_pause(site, paused_record, started_days_ago=2)
    click.echo(
        f"  {paused_record.progress_percentage}% complete; pause {pause.pk} "
        f"started {pause.started_at:%Y-%m-%d} ended_at={pause.ended_at}"
    )

    for spec in (MARKDOWN_CATEGORY, HOSTILE_CATEGORY):
        category = _ensure_category(site, spec)
        held = _ensure_course(
            site,
            slug=spec.course_slug,
            title=spec.course_title,
            category=category,
            topics=[
                (
                    f"{spec.course_slug}-lesson",
                    f"{spec.course_title} lesson",
                    f"The only lesson in {spec.course_title}.",
                )
            ],
        )
        click.echo(
            f"Category {category.pk} {category.slug}: course {held.pk} {held.slug}"
        )
