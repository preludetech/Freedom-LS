"""Seed a two-item course, a topic then a form, for the course-player form QA.

Idempotently creates, on one site (default: FORCE_SITE_NAME, else DemoDev):

1. ``QA Form Course`` (slug ``qa-form-course``): published and free, two items
   in one level (no parts): the topic ``Form Lead-in`` (one plain paragraph,
   no minimum learning time), then the QUIZ form ``QA Quick Form``.
2. ``QA Quick Form``: one page holding one required single-choice question
   with three options, one of them correct.
3. ``thandiwe.mokoena@yourbrand.test`` (shared with ``qa_create_outline_render_scenario``):
   registered on the course with no progress at all.

Each run puts the learner back in that starting state on this course only: it
deletes the learner's ``FormProgress`` rows for ``QA Quick Form`` (their
``CourseFormAttempt`` rows cascade with them), the ``TopicProgress`` rows of
the learner's ``QA Form Course`` record, and clears that record's timings. It
deletes nothing else.

The login convention in this project is password == email address.

Usage:
    uv run python manage.py qa_create_form_course_scenario [--site-name DemoDev]
"""

from typing import cast

import djclick as click

from django.contrib.sites.models import Site

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormProgress,
    FormQuestion,
    FormStrategy,
    QuestionOption,
    QuestionType,
)
from freedom_ls.qa_helpers.management.commands.qa_create_dashboard_paging_fixtures import (
    _get_or_create_user,
    _get_site,
    _register,
)
from freedom_ls.qa_helpers.management.commands.qa_create_outline_render_scenario import (
    OUTLINE_EMAIL,
    OUTLINE_FIRST_NAME,
    OUTLINE_LAST_NAME,
    _ensure_course,
    _place,
    reset_record,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option

COURSE_SLUG = "qa-form-course"
COURSE_TITLE = "QA Form Course"

TOPIC_SLUG = f"{COURSE_SLUG}-form-lead-in"
TOPIC_TITLE = "Form Lead-in"
TOPIC_CONTENT = (
    "This short topic leads into the quick form that follows. Read it, then "
    "move on to the form."
)

FORM_SLUG = "qa-quick-form"
FORM_TITLE = "QA Quick Form"
PAGE_SLUG = "qa-quick-form-page"
PAGE_TITLE = "QA Quick Form Page"
QUESTION_TEXT = "Which colour is the sky on a clear day?"
OPTIONS: list[tuple[str, bool]] = [("Blue", True), ("Green", False), ("Red", False)]


def _ensure_form(site: Site) -> Form:
    """The QUIZ form with one page and one required single-choice question."""
    fields = {
        "title": FORM_TITLE,
        "strategy": FormStrategy.QUIZ,
        "quiz_show_incorrect": True,
        "quiz_pass_percentage": 50,
    }
    form: Form | None = Form.objects.filter(slug=FORM_SLUG, site=site).first()
    if form is None:
        form = cast(Form, FormFactory(slug=FORM_SLUG, site=site, **fields))
    else:
        for name, value in fields.items():
            setattr(form, name, value)
        form.save(update_fields=list(fields.keys()))

    page: FormPage | None = FormPage.objects.filter(form=form, site=site).first()
    if page is None:
        page = cast(
            FormPage,
            FormPageFactory(
                form=form, title=PAGE_TITLE, slug=PAGE_SLUG, order=0, site=site
            ),
        )

    question: FormQuestion | None = FormQuestion.objects.filter(
        form_page=page, site=site
    ).first()
    if question is None:
        question = cast(
            FormQuestion,
            FormQuestionFactory(
                form_page=page,
                question=QUESTION_TEXT,
                type=QuestionType.MULTIPLE_CHOICE,
                required=True,
                order=0,
                site=site,
            ),
        )

    for order, (text, correct) in enumerate(OPTIONS):
        value = str(order + 1)
        if not QuestionOption.objects.filter(
            question=question, value=value, site=site
        ).exists():
            QuestionOptionFactory(
                question=question,
                text=text,
                value=value,
                order=order,
                correct=correct,
                site=site,
            )
    return form


def reset_form_attempts(user: User, form: Form) -> None:
    """Delete ``user``'s attempts at ``form``; their course attempt rows cascade."""
    rows = FormProgress._base_manager.filter(user=user, form=form)
    for row in rows:
        click.echo(
            f"  removing FormProgress {row.pk} [{row.site_id}] form={row.form_id} "
            f"completed_time={row.completed_time}"
        )
    click.echo(f"  removed: {rows.delete()}")


@click.command()
@seed_site_name_option()
def command(site_name: str) -> None:
    """Seed the topic-then-form course and register the outline learner with no progress."""
    site = _get_site(site_name)

    course = _ensure_course(
        site,
        slug=COURSE_SLUG,
        title=COURSE_TITLE,
        category=None,
        topics=[(TOPIC_SLUG, TOPIC_TITLE, TOPIC_CONTENT)],
    )
    form = _ensure_form(site)
    _place(site, course=course, child=form, order=1)

    user = _get_or_create_user(
        site, OUTLINE_EMAIL, OUTLINE_FIRST_NAME, OUTLINE_LAST_NAME
    )
    record = _register(user, course, site)
    click.echo(f"User {user.pk} {OUTLINE_EMAIL}: record {record.pk}")
    reset_form_attempts(user, form)
    reset_record(record)

    # Re-query: viewable_items() memoises, and the form was placed after
    # _ensure_course returned.
    course = Course.objects.get(pk=course.pk)
    click.secho("\n--- Summary ---", fg="cyan", bold=True)
    click.secho(f"Site:   {site.name} ({site.domain})", fg="cyan")
    click.secho(f"Login:  {OUTLINE_EMAIL} / {OUTLINE_EMAIL}", fg="cyan", bold=True)
    click.secho(
        f"Course: {course.pk} {course.title!r} [slug: {course.slug}]", fg="cyan"
    )
    for index, item in enumerate(course.viewable_items(), start=1):
        click.secho(
            f"  /courses/{course.slug}/{index}/  {type(item).__name__} "
            f"{item.pk} {item.title!r}",
            fg="green",
        )
    click.secho(
        f"Record {record.pk}: {record.progress_percentage}% "
        f"started_at={record.started_at}",
        fg="cyan",
    )
