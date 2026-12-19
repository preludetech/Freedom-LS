"""Seed the "Safe Lifting at Work" course that exercises minimum learning time.

The course comes from ``seeded_courses.ensure_safe_lifting_course``, built straight into
the database, so a project that cannot run ``content_save ./demo_content`` (it would
retire the project's own content) can still walk the feature:

1. "Assessing a Load" -- a topic with ``minimum_learning_minutes=1``.
2. "The Safe Lifting Technique" -- a topic with ``minimum_learning_estimated=True``; its
   estimate is worked out from its text the way ``content_save`` does (no audio clip).
3. "Lifting and Carrying" -- a part with ``minimum_learning_minutes=2`` holding two
   topics, neither with a minimum of its own.
4. "Reporting and Review" -- a part with ``minimum_learning_estimated=True`` holding a
   topic and a quiz with ``minimum_course_learning_minutes=4``.

No item carries a presence rule. The learner ``demodev@email.com`` must already exist; it
is registered on the course. The login convention in this project is password == email
address. Idempotent: a second run resets each item's minimum settings.

With ``--record-learning-time`` the learner's live record also gets active learning time
on every topic (``LEARNING_SECONDS``), written as the learner interface's time tracking
writes it: a ``TopicProgress`` row per placement, its ``learning_seconds`` set with a
queryset ``update()``. No item is marked complete and the quiz is not touched. The
counters are set, not added to, so a re-run leaves the same totals.

Usage:
    uv run python manage.py qa_create_minimum_learning_time_course
    uv run python manage.py qa_create_minimum_learning_time_course --record-learning-time
"""

import djclick as click

from django.contrib.sites.models import Site

from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    Topic,
)
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_progress.learning_time import (
    part_learning_seconds,
    part_minimum_seconds,
    quiz_minimum_seconds,
    topic_learning_seconds,
    topic_minimum_seconds,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.qa_helpers import seeded_courses
from freedom_ls.qa_helpers.management.commands.qa_create_form_question_types import (
    LEARNER_EMAIL,
    _get_learner,
    _get_site,
)
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _record_for,
    _register,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option

# Active learning time recorded per topic by --record-learning-time, in seconds.
LEARNING_SECONDS: dict[str, int] = {
    seeded_courses.SAFE_LIFTING_EXPLICIT_SLUG: 70,
    seeded_courses.SAFE_LIFTING_ESTIMATED_SLUG: 70,
    seeded_courses.SAFE_LIFTING_FIRST_SLUG: 50,
    seeded_courses.SAFE_LIFTING_LAST_SLUG: 40,
    seeded_courses.SAFE_LIFTING_READ_SLUG: 15,
}


def _item_index(course: Course, child: Topic | Form) -> int:
    """The item's 1-based position in the course's viewable items, as its URL uses."""
    for i, item in enumerate(course.viewable_items()):
        if item.pk == child.pk and type(item) is type(child):
            return i + 1
    raise click.ClickException(
        f"'{child.slug}' is not a viewable item of course '{course.slug}'."
    )


def _record_learning_time(
    record: CourseProgress, course: Course, site: Site
) -> list[tuple[ContentCollectionItem, Topic]]:
    """Set each topic placement's learning time to its LEARNING_SECONDS value.

    The row is created as opening the topic creates it, and the counter is
    written with update(), as the time tracking writes it, so no completion,
    touch time or progress recalculation moves.
    """
    recorded: list[tuple[ContentCollectionItem, Topic]] = []
    for collection_item in course.viewable_collection_items():
        topic = collection_item.child
        if not isinstance(topic, Topic) or topic.slug not in LEARNING_SECONDS:
            continue
        TopicProgress.objects.get_or_create(
            course_progress=record,
            collection_item=collection_item,
            defaults={"site": site, "topic": topic},
        )
        TopicProgress.objects.filter(
            course_progress=record, collection_item=collection_item
        ).update(learning_seconds=LEARNING_SECONDS[topic.slug])
        recorded.append((collection_item, topic))
    return recorded


@click.command()
@seed_site_name_option(help="Site name to create the data on.")
@click.option(
    "--record-learning-time",
    is_flag=True,
    help="Also record active learning time on every topic for the learner.",
)
def command(site_name: str, record_learning_time: bool) -> None:
    """Seed the minimum learning time QA course and register the learner."""
    site = _get_site(site_name)
    learner = _get_learner(site)

    course = seeded_courses.ensure_safe_lifting_course(site)
    _register(learner, course, site)
    explicit = Topic.objects.get(
        slug=seeded_courses.SAFE_LIFTING_EXPLICIT_SLUG, site=site
    )
    estimated = Topic.objects.get(
        slug=seeded_courses.SAFE_LIFTING_ESTIMATED_SLUG, site=site
    )
    total_part = CoursePart.objects.get(
        slug=seeded_courses.SAFE_LIFTING_TOTAL_PART_SLUG, site=site
    )
    quiz_part = CoursePart.objects.get(
        slug=seeded_courses.SAFE_LIFTING_QUIZ_PART_SLUG, site=site
    )
    quiz = Form.objects.get(slug=seeded_courses.SAFE_LIFTING_QUIZ_SLUG, site=site)

    click.secho("\n--- Minimum learning time course ---", fg="cyan", bold=True)
    click.secho(f"Site:   {site.name} ({site.domain}) [id {site.pk}]", fg="cyan")
    click.secho(f"Login:  {LEARNER_EMAIL} / {LEARNER_EMAIL}", fg="green", bold=True)
    click.secho(f"Course: {course.title}  [slug: {course.slug}]", fg="cyan", bold=True)
    for topic in (explicit, estimated):
        click.secho(
            f"  {_item_index(course, topic)}. {topic.title}  "
            f"minimum={topic_minimum_seconds(topic)}s",
            fg="green",
        )
    for part in (total_part, quiz_part):
        click.secho(
            f"  {part.title}  minimum={part_minimum_seconds(course, part)}s", fg="green"
        )
    click.secho(
        f"  {_item_index(course, quiz)}. {quiz.title}  "
        f"course minimum={quiz_minimum_seconds(quiz)}s",
        fg="green",
    )

    if not record_learning_time:
        return
    record = _record_for(learner, course)
    recorded = _record_learning_time(record, course, site)
    click.secho(
        f"\nLearning time recorded on record {record.pk}:", fg="cyan", bold=True
    )
    for collection_item, topic in recorded:
        click.secho(
            f"  {topic.title}: {topic_learning_seconds(record, collection_item)}s",
            fg="green",
        )
    for part in (total_part, quiz_part):
        click.secho(
            f"  {part.title} (part total): {part_learning_seconds(record, part)}s",
            fg="green",
        )
