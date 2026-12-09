"""Seed a course that exercises minimum learning time, without loading demo content.

Builds the same items as the ``Functionality Demo - minimum learning time`` demo course
straight into the database, so a project that cannot run ``content_save ./demo_content``
(it would retire the project's own content) can still walk the feature:

1. "Explicit minimum" -- a topic with ``minimum_learning_minutes=1``.
2. "Estimated minimum" -- a topic with ``minimum_learning_estimated=True``; its estimate
   is worked out from its text the way ``content_save`` does (no audio clip).
3. "Part with a total" -- a part with ``minimum_learning_minutes=2`` holding the topics
   "First" and "Last", neither with a minimum of its own.
4. "Part ending in a quiz" -- a part with ``minimum_learning_estimated=True`` holding the
   topic "Read" and a quiz with ``minimum_course_learning_minutes=4``.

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

from typing import cast

import djclick as click

from django.contrib.sites.models import Site

from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.management.commands.content_save import (
    estimated_learning_seconds,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    Topic,
)
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormQuestion,
    FormStrategy,
    QuestionType,
)
from freedom_ls.learner_progress.learning_time import (
    part_learning_seconds,
    part_minimum_seconds,
    quiz_minimum_seconds,
    topic_learning_seconds,
    topic_minimum_seconds,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.qa_helpers.management.commands.qa_create_form_question_types import (
    LEARNER_EMAIL,
    _get_learner,
    _get_site,
)
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _add_options,
    _record_for,
    _register,
)
from freedom_ls.qa_helpers.management.commands.qa_create_report_course import (
    _lay_out_course,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option

COURSE_TITLE = "QA minimum learning time"
COURSE_SLUG = "qa-minimum-learning-time"
COURSE_ACCESS_CONFIG: dict[str, str] = {"access_type": "free"}

EXPLICIT_TOPIC_SLUG = "qa-mlt-explicit-minimum"
ESTIMATED_TOPIC_SLUG = "qa-mlt-estimated-minimum"
FIRST_TOPIC_SLUG = "qa-mlt-first"
LAST_TOPIC_SLUG = "qa-mlt-last"
READ_TOPIC_SLUG = "qa-mlt-read"
TOTAL_PART_SLUG = "qa-mlt-part-with-a-total"
QUIZ_PART_SLUG = "qa-mlt-part-ending-in-a-quiz"
QUIZ_SLUG = "qa-mlt-quiz"

EXPLICIT_MINUTES = 1
PART_TOTAL_MINUTES = 2
QUIZ_COURSE_MINUTES = 4

# Active learning time recorded per topic by --record-learning-time, in seconds.
LEARNING_SECONDS: dict[str, int] = {
    EXPLICIT_TOPIC_SLUG: 70,
    ESTIMATED_TOPIC_SLUG: 70,
    FIRST_TOPIC_SLUG: 50,
    LAST_TOPIC_SLUG: 40,
    READ_TOPIC_SLUG: 15,
}

ESTIMATED_TEXT = """\
This topic's minimum is not typed in. It is worked out from the text on the page, at
200 words a minute, so the countdown grows when the text does.

Learning takes time, and time spent well is rarely wasted. A page that asks you to stop
and think is asking for the minutes that thinking takes. When a course leaves out the
pause, the learner supplies it anyway, or skips the idea. A minimum gives the pause a
floor.

Some pages teach by showing and some by telling. Telling is quick to write and quick to
skim. A learner can scroll through a long page in seconds without taking in a sentence
of it. The estimate cannot tell reading from scrolling. It only tells how long a careful
reader needs, and it holds the page open for that long.

That is a blunt tool and it is meant to be. It does not check understanding. A quiz does
that. What the minimum does is make sure the learner was present for at least as long as
the material takes to go through, which is the thing an auditor asks about when they ask
for evidence of time on task.

When the countdown ends, Next opens.
"""

TOPICS: dict[str, tuple[str, str]] = {
    EXPLICIT_TOPIC_SLUG: (
        "Explicit minimum",
        "This topic has a fixed minimum of one minute. Next stays closed and counts "
        "down; when the clock reaches zero, Next opens.",
    ),
    ESTIMATED_TOPIC_SLUG: ("Estimated minimum", ESTIMATED_TEXT),
    FIRST_TOPIC_SLUG: (
        "First",
        "This topic has no minimum of its own, so Next is open straight away. Its part "
        "counts the time spent on every topic in the part together.",
    ),
    LAST_TOPIC_SLUG: (
        "Last",
        "This is the last topic of the part, so the part total is checked here.",
    ),
    READ_TOPIC_SLUG: (
        "Read",
        "This topic sets no minimum of its own. Its part's minimum is the sum of its "
        "topics' estimates, checked when the quiz starts.",
    ),
}


def _get_or_create_course(site: Site) -> Course:
    existing: Course | None = Course.objects.filter(slug=COURSE_SLUG, site=site).first()
    if existing is not None:
        return existing
    return cast(
        Course,
        CourseFactory(
            title=COURSE_TITLE,
            slug=COURSE_SLUG,
            description="QA course: topics, parts and a quiz with minimum learning time.",
            access_config=COURSE_ACCESS_CONFIG,
            site=site,
        ),
    )


def _build_topic(
    site: Site,
    slug: str,
    minutes: int | None = None,
    estimated: bool = False,
) -> Topic:
    title, content = TOPICS[slug]
    topic: Topic | None = Topic.objects.filter(slug=slug, site=site).first()
    if topic is None:
        topic = cast(Topic, TopicFactory(title=title, slug=slug, site=site))
    topic.content = content
    topic.minimum_learning_minutes = minutes
    topic.minimum_learning_estimated = estimated
    topic.estimated_learning_seconds = estimated_learning_seconds(content, "", site)
    topic.save(
        update_fields=[
            "content",
            "minimum_learning_minutes",
            "minimum_learning_estimated",
            "estimated_learning_seconds",
        ]
    )
    return topic


def _build_part(
    site: Site,
    slug: str,
    title: str,
    minutes: int | None = None,
    estimated: bool = False,
) -> CoursePart:
    part: CoursePart | None = CoursePart.objects.filter(slug=slug, site=site).first()
    if part is None:
        part = cast(CoursePart, CoursePartFactory(title=title, slug=slug, site=site))
    part.minimum_learning_minutes = minutes
    part.minimum_learning_estimated = estimated
    part.save(update_fields=["minimum_learning_minutes", "minimum_learning_estimated"])
    return part


def _build_quiz(site: Site) -> Form:
    form: Form | None = Form.objects.filter(slug=QUIZ_SLUG, site=site).first()
    if form is None:
        form = cast(
            Form,
            FormFactory(
                title="Quiz",
                slug=QUIZ_SLUG,
                strategy=FormStrategy.QUIZ,
                quiz_show_incorrect=True,
                site=site,
            ),
        )
        page = cast(
            FormPage,
            FormPageFactory(
                form=form,
                title="Question",
                slug=f"{QUIZ_SLUG}-page-1",
                order=0,
                site=site,
            ),
        )
        question = cast(
            FormQuestion,
            FormQuestionFactory(
                form_page=page,
                question="Did the quiz wait for the course minimum?",
                type=QuestionType.MULTIPLE_CHOICE,
                required=True,
                order=0,
                site=site,
            ),
        )
        _add_options(question, [("Yes", True), ("No", False)], site)
    form.quiz_pass_percentage = 50
    form.minimum_course_learning_minutes = QUIZ_COURSE_MINUTES
    form.save(update_fields=["quiz_pass_percentage", "minimum_course_learning_minutes"])
    return form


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

    course = _get_or_create_course(site)
    explicit = _build_topic(site, EXPLICIT_TOPIC_SLUG, minutes=EXPLICIT_MINUTES)
    estimated = _build_topic(site, ESTIMATED_TOPIC_SLUG, estimated=True)
    total_part = _build_part(
        site, TOTAL_PART_SLUG, "Part with a total", minutes=PART_TOTAL_MINUTES
    )
    quiz_part = _build_part(
        site, QUIZ_PART_SLUG, "Part ending in a quiz", estimated=True
    )
    quiz = _build_quiz(site)
    # Every link is written before any viewable_items() read: Course.children()
    # is memoized per instance, so a link created after a read reports stale.
    _lay_out_course(course, [explicit, estimated, total_part, quiz_part], site)
    _lay_out_course(
        total_part,
        [_build_topic(site, FIRST_TOPIC_SLUG), _build_topic(site, LAST_TOPIC_SLUG)],
        site,
    )
    _lay_out_course(quiz_part, [_build_topic(site, READ_TOPIC_SLUG), quiz], site)
    course = Course.objects.get(pk=course.pk)
    _register(learner, course, site)

    click.secho("\n--- Minimum learning time QA course ---", fg="cyan", bold=True)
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
