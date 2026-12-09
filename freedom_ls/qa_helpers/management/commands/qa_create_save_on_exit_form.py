"""Seed a one-form course whose form saves (rather than submits) when the learner leaves.

The form has ``submit_on_exit=False``, no time limit and no disturbance rule, so the
runner's "Leave and save" exit keeps the open attempt for the learner to resume. It
has two pages so a saved attempt can be left part-way through:

1. Page 1: one optional short text question.
2. Page 2: one optional short text question and one optional number question.

Every question is optional so a page can be left blank, or half filled, and still be
moved past with Next.

The learner ``demodev@email.com`` must already exist; it is registered on the course.
The login convention in this project is password == email address. Idempotent: a
re-run resets the form's settings and question wording to the values below.

Usage:
    uv run python manage.py qa_create_save_on_exit_form
    uv run python manage.py qa_create_save_on_exit_form --site-name DemoDev
"""

from dataclasses import dataclass
from typing import cast

import djclick as click

from django.contrib.sites.models import Site

from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.enums import Disturbance
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormProgress,
    FormQuestion,
    FormStrategy,
    QuestionType,
)
from freedom_ls.qa_helpers.management.commands.qa_create_form_question_types import (
    LEARNER_EMAIL,
    _get_learner,
    _get_site,
)
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _item_index,
    _register,
)
from freedom_ls.qa_helpers.management.commands.qa_create_report_course import (
    _lay_out_course,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option

COURSE_TITLE = "QA save-on-exit form"
COURSE_SLUG = "qa-save-on-exit-form"
COURSE_DESCRIPTION = (
    "QA course whose only item is a two-page form that saves the attempt when the "
    "learner leaves, so it can be resumed."
)
COURSE_ACCESS_CONFIG: dict[str, str] = {"access_type": "free"}

FORM_TITLE = "QA save-on-exit form"
FORM_SLUG = "qa-save-on-exit-form-form"


@dataclass(frozen=True)
class QuestionSpec:
    """One planned question: its text and type. Every question is optional."""

    question: str
    type: QuestionType


@dataclass(frozen=True)
class PageSpec:
    """One planned page and its questions, in order."""

    title: str
    slug: str
    questions: tuple[QuestionSpec, ...]


PAGE_PLAN: list[PageSpec] = [
    PageSpec(
        title="About you",
        slug="qa-save-on-exit-page-1",
        questions=(QuestionSpec("What should we call you?", QuestionType.SHORT_TEXT),),
    ),
    PageSpec(
        title="Your setup",
        slug="qa-save-on-exit-page-2",
        questions=(
            QuestionSpec("Which city do you work from?", QuestionType.SHORT_TEXT),
            QuestionSpec("How many hours a week can you study?", QuestionType.NUMBER),
        ),
    ),
]


def _get_or_create_course(site: Site) -> Course:
    """Create the course, or refresh an existing one's title/access config."""
    existing: Course | None = Course.objects.filter(slug=COURSE_SLUG, site=site).first()
    if existing is not None:
        existing.title = COURSE_TITLE
        existing.access_config = COURSE_ACCESS_CONFIG
        existing.save(update_fields=["title", "access_config"])
        return existing
    return cast(
        Course,
        CourseFactory(
            title=COURSE_TITLE,
            slug=COURSE_SLUG,
            description=COURSE_DESCRIPTION,
            access_config=COURSE_ACCESS_CONFIG,
            site=site,
        ),
    )


def _get_or_create_form(site: Site) -> Form:
    """Create the form, or put an existing one's exit settings back."""
    settings: dict[str, object] = {
        "strategy": FormStrategy.UNSCORED,
        "submit_on_exit": False,
        "time_limit_minutes": None,
        "disturbance": Disturbance.NONE,
    }
    existing: Form | None = Form.objects.filter(slug=FORM_SLUG, site=site).first()
    if existing is not None:
        Form.objects.filter(pk=existing.pk).update(**settings)
        existing.refresh_from_db()
        return existing
    return cast(
        Form, FormFactory(title=FORM_TITLE, slug=FORM_SLUG, site=site, **settings)
    )


def _sync_page(form: Form, order: int, spec: PageSpec, site: Site) -> FormPage:
    page: FormPage | None = FormPage.objects.filter(
        form=form, slug=spec.slug, site=site
    ).first()
    if page is None:
        page = cast(
            FormPage,
            FormPageFactory(
                form=form, title=spec.title, slug=spec.slug, order=order, site=site
            ),
        )
    for q_order, q_spec in enumerate(spec.questions):
        question: FormQuestion | None = FormQuestion.objects.filter(
            form_page=page, order=q_order, site=site
        ).first()
        if question is None:
            FormQuestionFactory(
                form_page=page,
                question=q_spec.question,
                type=q_spec.type,
                required=False,
                order=q_order,
                site=site,
            )
        else:
            question.question = q_spec.question
            question.type = q_spec.type
            question.required = False
            question.save(update_fields=["question", "type", "required"])
    # Drop anything a previous, longer plan left behind on this page.
    FormQuestion.objects.filter(form_page=page, site=site).exclude(
        order__in=range(len(spec.questions))
    ).delete()
    return page


@click.command()
@seed_site_name_option(help="Site name to create the data on.")
def command(site_name: str) -> None:
    """Seed the save-on-exit form course and register the learner."""
    site = _get_site(site_name)
    learner = _get_learner(site)

    course = _get_or_create_course(site)
    form = _get_or_create_form(site)
    pages = [
        _sync_page(form, order, spec, site) for order, spec in enumerate(PAGE_PLAN)
    ]
    # Every link is written before any viewable_items() read: Course.children()
    # is memoized per instance, so a link created after a read reports stale.
    _lay_out_course(course, [form], site)
    course = cast(Course, Course.objects.get(pk=course.pk))

    _register(learner, course, site)

    form_index = _item_index(course, form)
    attempts = FormProgress.objects.filter(form=form, user=learner).count()

    click.secho("\n--- Save-on-exit form QA course ---", fg="cyan", bold=True)
    click.secho(f"Site:   {site.name} ({site.domain}) [id {site.pk}]", fg="cyan")
    click.secho(f"Login:  {LEARNER_EMAIL} / {LEARNER_EMAIL}", fg="green", bold=True)
    click.secho(f"Course: {course.title}  [slug: {course.slug}]", fg="cyan", bold=True)
    click.secho(f"  visibility={course.visibility}", fg="cyan")
    click.secho(f"  access_config={course.access_config}", fg="cyan")
    click.secho(f"  start page -> /courses/{course.slug}/{form_index}/", fg="green")
    click.secho(
        f"  runner     -> /courses/{course.slug}/{form_index}/fill_form/1",
        fg="green",
    )
    click.secho("\nForm configuration:", fg="cyan", bold=True)
    click.echo(f"  slug              : {form.slug}")
    click.echo(f"  strategy          : {form.strategy}")
    click.echo(f"  submit_on_exit    : {form.submit_on_exit}")
    click.echo(f"  time_limit_minutes: {form.time_limit_minutes}")
    click.echo(f"  disturbance       : {form.disturbance}")
    for number, page in enumerate(pages, start=1):
        click.secho(f"  Page {number}: {page.title}", fg="green")
        for question in page.questions.order_by("order"):
            click.echo(
                f"    {question.question_number()}. [{question.type}] "
                f"required={question.required}  {question.question}"
            )
    click.echo(f"  FormProgress rows for {learner.email}: {attempts}")
