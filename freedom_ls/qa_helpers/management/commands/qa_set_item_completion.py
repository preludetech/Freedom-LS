"""Complete, or undo the completion of, named course items for one learner.

Works on the record the learner interface writes to (``course_progress_for``), so a
learner with both a cohort and an individual registration gets the one the player uses.

* ``--action complete``: a topic gets a ``TopicProgress`` with ``complete_time`` now; a
  form gets its open course attempt answered with every correct option (so a quiz is
  passed) and completed through ``FormProgress.complete()`` (so it is scored as a real
  submission), or a new attempt built and completed when none is open.
* ``--action undo``: deletes the learner's ``TopicProgress`` rows for a topic, or every
  ``FormProgress`` sitting (open or completed, cascading to its ``CourseFormAttempt``) for
  a form, at that placement, printing each row first. The record's percentage is
  recalculated, and its course ``completed_time`` cleared when it drops below 100%.

``--completed-at`` (with ``complete``) dates each newly completed item at that ISO
datetime instead of now, and moves its ``start_time`` to ten minutes earlier, so work can
be placed before a course's ``retired_at``. A form sitting is still completed through
``complete()`` and then re-dated.

``--course-progress`` names the record to write to instead, for a learner holding two runs
of one course (say two cohort registrations) whose other run ``course_progress_for`` picks.
It must belong to that learner and course.

``--finish-course`` (with ``complete``) then stamps the record's course ``completed_time``
when ``outstanding_items`` is empty, as the course finish page does, but without firing
the ``course.completed`` webhook. The stamp takes the ``--completed-at`` time when one is
given, and the record's ``created_at`` and ``started_at`` move back before it when later.

Items are matched by title among the course's viewable items (parts flattened). On a
retired course, whose items are all retired with it, they are matched among the retired
ones, and the record's percentage is measured against them: the progress signals count
only live items, so they would write 0%.

Usage:
    uv run python manage.py qa_set_item_completion \\
        --learner megan.pretorius@yourbrand.test \\
        --course-slug functionality-demo-course-parts \\
        --item "Welcome" --item "Knowledge Check" --action complete
    ... --action undo
"""

from datetime import datetime, timedelta
from typing import cast

import djclick as click

from django.contrib.sites.models import Site
from django.db.models import Q
from django.http import QueryDict
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem, Course, Topic
from freedom_ls.form_engine.enums import OPTION_QUESTION_TYPES
from freedom_ls.form_engine.models import Form, FormProgress
from freedom_ls.form_engine.queries import form_questions
from freedom_ls.learner_interface.utils import outstanding_items
from freedom_ls.learner_progress.factories import CourseFormAttemptFactory
from freedom_ls.learner_progress.models import (
    CourseFormAttempt,
    CourseProgress,
    TopicProgress,
)
from freedom_ls.learner_progress.queries import (
    completed_collection_item_ids,
    course_progress_for,
)
from freedom_ls.learner_progress.signals import recalculate_progress_percentage
from freedom_ls.learner_progress.utils import calculate_course_progress_percentage
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option

COMPLETE = "complete"
UNDO = "undo"
START_BEFORE_COMPLETION = timedelta(minutes=10)


def _store_percentage(record: CourseProgress, course: Course) -> None:
    """Rewrite the record's percentage, counting a retired course's retired items."""
    if not course.is_retired:
        recalculate_progress_percentage(record)
        return
    percentage = calculate_course_progress_percentage(
        course, completed_collection_item_ids(record), include_retired=True
    )
    # update() skips auto_now, so the stamp is explicit.
    CourseProgress._base_manager.filter(pk=record.pk).update(
        progress_percentage=percentage, updated_at=timezone.now()
    )
    record.progress_percentage = percentage


def _parse_completed_at(value: str | None) -> datetime | None:
    if value is None:
        return None
    message = f"--completed-at {value!r} is not an ISO datetime."
    try:
        parsed = parse_datetime(value)
    except ValueError as e:
        raise click.ClickException(message) from e
    if parsed is None:
        raise click.ClickException(message)
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed)
    return parsed


def _start_course_before(record: CourseProgress, completed_at: datetime) -> None:
    """Move the record's registration and first-access times before `completed_at`,
    so a backdated course completion does not come before the record began."""
    start = completed_at - START_BEFORE_COMPLETION
    # created_at is auto_now_add, so only an update() can move it back.
    records = CourseProgress._base_manager.filter(pk=record.pk)
    records.filter(created_at__gt=start).update(created_at=start)
    records.filter(Q(started_at__isnull=True) | Q(started_at__gt=start)).update(
        started_at=start
    )
    record.refresh_from_db(fields=["created_at", "started_at"])


def _get_record(
    user: User, course: Course, course_progress_pk: str | None
) -> CourseProgress:
    """The record to write to: the named one, else the one the learner interface uses."""
    if course_progress_pk is None:
        record = course_progress_for(user, course)
        if record is None:
            raise click.ClickException(
                f"{user.email} has no live record for {course.slug}."
            )
        return record
    record = (
        CourseProgress._base_manager.filter(
            pk=course_progress_pk, course=course, learner__user=user
        )
        .select_related("learner__organisation", "course")
        .first()
    )
    if record is None:
        raise click.ClickException(
            f"No CourseProgress {course_progress_pk} for {user.email} on {course.slug}."
        )
    return record


def _get_site(site_name: str) -> Site:
    try:
        return Site.objects.get(name=site_name)
    except Site.DoesNotExist as e:
        available = list(Site.objects.values_list("name", flat=True))
        raise click.ClickException(
            f"Site '{site_name}' not found. Available: {available}"
        ) from e


def _items(course: Course, titles: tuple[str, ...]) -> list[ContentCollectionItem]:
    by_title = {
        str(getattr(item.child, "title", "")): item
        for item in course.viewable_collection_items(include_retired=course.is_retired)
    }
    missing = [title for title in titles if title not in by_title]
    if missing:
        raise click.ClickException(
            f"{course.slug} has no item(s) {missing}. Items: {list(by_title)}"
        )
    return [by_title[title] for title in titles]


def _complete_topic(
    site: Site,
    record: CourseProgress,
    item: ContentCollectionItem,
    completed_at: datetime | None = None,
) -> None:
    progress, created = TopicProgress._base_manager.get_or_create(
        course_progress=record,
        collection_item=item,
        defaults={"site": site, "topic": cast(Topic, item.child)},
    )
    if progress.complete_time is None:
        progress.complete_time = completed_at or timezone.now()
        # save() fires the signal that recalculates the record's percentage.
        progress.save()
        if completed_at is not None:
            # start_time is auto_now_add, so only an update() can move it back.
            TopicProgress._base_manager.filter(pk=progress.pk).update(
                start_time=completed_at - START_BEFORE_COMPLETION
            )
    click.echo(
        f"  TopicProgress {progress.pk} complete_time {progress.complete_time}"
        f"{' (created)' if created else ''}"
    )


def _answer_correctly(sitting: FormProgress) -> None:
    """Select every correct option on the form's choice questions, so a quiz with a pass
    mark is passed (a failed quiz does not complete its placement)."""
    questions = [
        question
        for question in form_questions(sitting.form)
        if question.type in OPTION_QUESTION_TYPES
    ]
    post_data = QueryDict(mutable=True)
    for question in questions:
        post_data.setlist(
            f"question_{question.id}",
            [str(option.pk) for option in question.options.filter(correct=True)],
        )
    rejected = sitting.save_answers(questions, post_data)
    click.echo(
        f"  Answered {len(questions)} choice question(s) correctly"
        f"{f'; rejected {list(rejected)}' if rejected else ''}"
    )


def _complete_form(
    site: Site,
    record: CourseProgress,
    item: ContentCollectionItem,
    completed_at: datetime | None = None,
) -> None:
    attempt = (
        CourseFormAttempt._base_manager.filter(
            course_progress=record,
            collection_item=item,
            form_progress__completed_time__isnull=True,
        )
        .select_related("form_progress")
        .first()
    )
    if attempt is None:
        attempt = cast(
            CourseFormAttempt,
            CourseFormAttemptFactory(
                site=site,
                course_progress=record,
                form=cast(Form, item.child),
                collection_item=item,
            ),
        )
        click.echo(f"  Built attempt {attempt.pk}")
    sitting: FormProgress = attempt.form_progress
    _answer_correctly(sitting)
    # complete() scores the sitting and fires the signal that moves the percentage.
    sitting.complete()
    if completed_at is not None:
        # start_time is auto_now_add and complete() stamps now, so re-date both.
        FormProgress._base_manager.filter(pk=sitting.pk).update(
            start_time=completed_at - START_BEFORE_COMPLETION,
            completed_time=completed_at,
        )
        sitting.refresh_from_db()
    click.echo(
        f"  FormProgress {sitting.pk} completed {sitting.completed_time} "
        f"scores {sitting.scores}"
    )


def _undo(record: CourseProgress, item: ContentCollectionItem) -> None:
    if isinstance(item.child, Form):
        sittings = FormProgress._base_manager.filter(
            course_attempt__course_progress=record,
            course_attempt__collection_item=item,
        )
        for sitting in sittings:
            click.echo(
                f"  Removing FormProgress {sitting.pk} [{sitting.site_id}] completed "
                f"{sitting.completed_time}"
            )
        click.echo(f"  Removed: {sittings.delete()}")
        return
    progress_rows = TopicProgress._base_manager.filter(
        course_progress=record, collection_item=item
    )
    for progress in progress_rows:
        click.echo(
            f"  Removing TopicProgress {progress.pk} complete_time {progress.complete_time}"
        )
    click.echo(f"  Removed: {progress_rows.delete()}")


@click.command()
@click.option("--learner", "email", required=True, help="Learner email.")
@click.option("--course-slug", required=True, help="Course slug.")
@click.option(
    "--item", "titles", multiple=True, required=True, help="Item title (repeatable)."
)
@click.option("--action", type=click.Choice([COMPLETE, UNDO]), required=True)
@click.option(
    "--completed-at",
    default=None,
    help="ISO datetime to date newly completed items and a --finish-course stamp at "
    "(default: now). Only with --action complete.",
)
@click.option(
    "--finish-course",
    is_flag=True,
    default=False,
    help="After completing, stamp the course completed_time if nothing is outstanding "
    "(as the finish page does, without its webhook).",
)
@click.option(
    "--course-progress",
    "course_progress_pk",
    default=None,
    help="CourseProgress pk to write to (default: the record the learner interface "
    "uses). Must belong to the learner and course.",
)
@seed_site_name_option(help="Site the course lives on.")
def command(
    email: str,
    course_slug: str,
    titles: tuple[str, ...],
    action: str,
    completed_at: str | None,
    finish_course: bool,
    course_progress_pk: str | None,
    site_name: str,
) -> None:
    """Complete or undo named items of COURSE_SLUG for one learner."""
    if completed_at is not None and action != COMPLETE:
        raise click.ClickException("--completed-at only applies to --action complete.")
    completion_time = _parse_completed_at(completed_at)
    site = _get_site(site_name)
    user = User._base_manager.filter(email=email).first()
    if user is None:
        raise click.ClickException(f"No user with email '{email}'.")
    course = Course._base_manager.filter(site=site, slug=course_slug).first()
    if course is None:
        raise click.ClickException(f"Course '{course_slug}' not on '{site_name}'.")
    record = _get_record(user, course, course_progress_pk)
    click.echo(f"Record {record.pk} ({email} / {course_slug}) on {site.name}")

    for item in _items(course, titles):
        click.secho(
            f"{action}: {getattr(item.child, 'title', '')!r} (placement {item.pk})",
            fg="cyan",
        )
        if action == UNDO:
            _undo(record, item)
        elif isinstance(item.child, Form):
            _complete_form(site, record, item, completion_time)
        else:
            _complete_topic(site, record, item, completion_time)

    _store_percentage(record, course)
    if record.progress_percentage < 100 and record.completed_time is not None:
        click.echo(f"Clearing course completed_time {record.completed_time}")
        record.completed_time = None
        record.save(update_fields=["completed_time"])
    if finish_course and action == COMPLETE and record.completed_time is None:
        still_to_do = outstanding_items(record, course)
        if still_to_do:
            click.secho(f"Not finished; outstanding: {still_to_do}", fg="yellow")
        else:
            record.completed_time = completion_time or timezone.now()
            record.save(update_fields=["completed_time"])
            if completion_time is not None:
                _start_course_before(record, completion_time)
    click.secho(
        f"Record {record.pk} now {record.progress_percentage}%, "
        f"completed_time {record.completed_time}",
        fg="green",
    )
