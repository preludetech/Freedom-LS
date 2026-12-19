"""Seed a course of three quizzes under a presence-timed part, one per disturbance setting.

Mirrors the part of the seeded ``loading-dock-safety`` course that holds quizzes: a
CoursePart with ``presence_timeout_seconds=150`` and the ``dashboard`` presence exit, whose
quizzes inherit that rule. The three quizzes cover the disturbance settings a browser QA run
needs side by side:

1. "Manual Handling Assessment" -- ``disturbance=auto_mark``.
2. "Working at Height Assessment" -- ``submit_on_exit=True`` with ``disturbance`` left at its default
   (``none``), as a content file with no ``disturbance`` key saves it.
3. "Fire Safety Assessment" -- ``disturbance=auto_fail``, ``max_attempts=2``,
   ``retry_wait_minutes=[5]``.

Each quiz has a pass mark of 50 and two pages of one single-choice question each. The
course outline unlocks items in order, so quiz 2 opens once quiz 1 is passed, and so on.

Optionally (``--cohort-name``) a cohort in the Your Brand organisation is created
holding the learner and registered on ``--cohort-course-slug``, so the educator cohort
report for that course can be produced.

The learner ``david.botha@yourbrand.test`` is created if missing and registered on the
course. Idempotent.

Usage:
    uv run python manage.py qa_create_disturbance_quizzes
    uv run python manage.py qa_create_disturbance_quizzes \
        --cohort-name "Timed Quiz Practice Cohort" \
        --cohort-course-slug loading-dock-safety
"""

from dataclasses import dataclass, field
from typing import cast

import djclick as click

from django.contrib.sites.models import Site

from freedom_ls.accounts.models import User
from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import CourseFactory, CoursePartFactory
from freedom_ls.content_engine.models import Course, CoursePart
from freedom_ls.form_engine.enums import Disturbance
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
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.models import Cohort, CohortMembership
from freedom_ls.qa_helpers.management.commands.qa_create_form_question_types import (
    _get_site,
)
from freedom_ls.qa_helpers.management.commands.qa_create_fresh_course_learners import (
    _ensure_user,
)
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _add_member,
    _add_options,
    _item_index,
    _register,
    _register_cohort,
)
from freedom_ls.qa_helpers.management.commands.qa_create_report_course import (
    _lay_out_course,
)
from freedom_ls.qa_helpers.question_versions import save_missing_question_versions
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.seeded_courses import (
    LOADING_DOCK_SLUG,
    ensure_loading_dock_course,
)
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation

LEARNER_EMAIL = "david.botha@yourbrand.test"

COURSE_TITLE = "Timed Quiz Practice"
COURSE_SLUG = "timed-quiz-practice"
COURSE_ACCESS_CONFIG: dict[str, str] = {"access_type": "free"}

PART_TITLE = "Site Safety Assessments"
PART_SLUG = "site-safety-assessments"
PRESENCE_TIMEOUT_SECONDS = 150

PASS_PERCENTAGE = 50

# Each page's single question: the first option is the correct one.
PAGES: list[tuple[str, str, list[tuple[str, bool]]]] = [
    (
        "Hazard Identification",
        "Who should you tell first when you spot a hazard on site?",
        [("The site supervisor", True), ("Nobody until the end of the shift", False)],
    ),
    (
        "Emergency Procedures",
        "Where do you go when the fire alarm sounds?",
        [("The nearest assembly point", True), ("Back to your desk", False)],
    ),
]


@dataclass(frozen=True)
class QuizSpec:
    title: str
    slug: str
    disturbance: Disturbance = Disturbance.NONE
    submit_on_exit: bool = False
    max_attempts: int = 0
    retry_wait_minutes: list[int] = field(default_factory=list)


QUIZZES: list[QuizSpec] = [
    QuizSpec(
        title="Manual Handling Assessment",
        slug="manual-handling-assessment",
        disturbance=Disturbance.AUTO_MARK,
    ),
    QuizSpec(
        title="Working at Height Assessment",
        slug="working-at-height-assessment",
        submit_on_exit=True,
    ),
    QuizSpec(
        title="Fire Safety Assessment",
        slug="fire-safety-assessment",
        disturbance=Disturbance.AUTO_FAIL,
        max_attempts=2,
        retry_wait_minutes=[5],
    ),
]


def _get_learner(site: Site) -> User:
    """The flow's learner persona, created or refreshed to active."""
    return _ensure_user(site, LEARNER_EMAIL, None)


def _get_or_create_course(site: Site) -> Course:
    existing: Course | None = Course.objects.filter(slug=COURSE_SLUG, site=site).first()
    if existing is not None:
        if existing.title != COURSE_TITLE:
            existing.title = COURSE_TITLE
            existing.save(update_fields=["title"])
        return existing
    return cast(
        Course,
        CourseFactory(
            title=COURSE_TITLE,
            slug=COURSE_SLUG,
            description="Short assessments for site staff, taken under a timed part.",
            access_config=COURSE_ACCESS_CONFIG,
            site=site,
        ),
    )


def _get_or_create_part(site: Site) -> CoursePart:
    part: CoursePart | None = CoursePart.objects.filter(
        slug=PART_SLUG, site=site
    ).first()
    if part is None:
        part = cast(
            CoursePart, CoursePartFactory(title=PART_TITLE, slug=PART_SLUG, site=site)
        )
    part.presence_timeout_seconds = PRESENCE_TIMEOUT_SECONDS
    part.presence_exit = PresenceExit.DASHBOARD
    part.save(update_fields=["presence_timeout_seconds", "presence_exit"])
    return part


def _build_quiz(site: Site, spec: QuizSpec) -> Form:
    """The quiz with its two pages, its settings reset to the spec on every run."""
    form: Form | None = Form.objects.filter(slug=spec.slug, site=site).first()
    if form is None:
        form = cast(
            Form,
            FormFactory(
                title=spec.title,
                slug=spec.slug,
                strategy=FormStrategy.QUIZ,
                quiz_show_incorrect=True,
                site=site,
            ),
        )
        for order, (page_title, question_text, options) in enumerate(PAGES):
            page = cast(
                FormPage,
                FormPageFactory(
                    form=form,
                    title=page_title,
                    slug=f"{spec.slug}-page-{order + 1}",
                    order=order,
                    site=site,
                ),
            )
            question = cast(
                FormQuestion,
                FormQuestionFactory(
                    form_page=page,
                    question=question_text,
                    type=QuestionType.MULTIPLE_CHOICE,
                    required=True,
                    order=0,
                    site=site,
                ),
            )
            _add_options(question, options, site)
    save_missing_question_versions(form)
    form.quiz_pass_percentage = PASS_PERCENTAGE
    form.disturbance = spec.disturbance
    form.submit_on_exit = spec.submit_on_exit
    form.max_attempts = spec.max_attempts
    form.retry_wait_minutes = spec.retry_wait_minutes
    form.save(
        update_fields=[
            "quiz_pass_percentage",
            "disturbance",
            "submit_on_exit",
            "max_attempts",
            "retry_wait_minutes",
        ]
    )
    return form


def _cohort_course(site: Site, course_slug: str) -> Course | None:
    """The seeded Loading Dock Safety course, built when asked for; any other slug must exist."""
    if course_slug == LOADING_DOCK_SLUG:
        return ensure_loading_dock_course(site)
    return Course.objects.filter(slug=course_slug, site=site).first()


def _build_cohort(site: Site, name: str, course_slug: str) -> Cohort:
    course = _cohort_course(site, course_slug)
    if course is None:
        raise click.ClickException(
            f"Course '{course_slug}' not found on site '{site.name}'."
        )
    organisation = ensure_your_brand_organisation(site)
    cohort = cast(
        Cohort,
        Cohort.objects.filter(name=name, site=site, organisation=organisation).first()
        or CohortFactory(name=name, site=site, organisation=organisation),
    )
    _add_member(_get_learner(site), cohort, site)
    _register_cohort(cohort, course, site)
    return cohort


@click.command()
@seed_site_name_option(help="Site name to create the data on.")
@click.option(
    "--cohort-name",
    default=None,
    help="Also create this cohort holding the learner (default: no cohort).",
)
@click.option(
    "--cohort-course-slug",
    default=LOADING_DOCK_SLUG,
    help="Course the cohort is registered on; the default is built when asked for.",
)
def command(site_name: str, cohort_name: str | None, cohort_course_slug: str) -> None:
    """Seed the disturbance quizzes course and register the learner."""
    site = _get_site(site_name)
    learner = _get_learner(site)

    course = _get_or_create_course(site)
    part = _get_or_create_part(site)
    forms = [_build_quiz(site, spec) for spec in QUIZZES]
    # Every link is written before any viewable_items() read: Course.children()
    # is memoized per instance, so a link created after a read reports stale.
    _lay_out_course(course, [part], site)
    _lay_out_course(part, forms, site)
    course = Course.objects.get(pk=course.pk)
    _register(learner, course, site, organisation=ensure_your_brand_organisation(site))

    click.secho("\n--- Disturbance quizzes QA course ---", fg="cyan", bold=True)
    click.secho(f"Site:   {site.name} ({site.domain}) [id {site.pk}]", fg="cyan")
    click.secho(f"Login:  {LEARNER_EMAIL}", fg="green", bold=True)
    click.secho(f"Course: {course.title}  [slug: {course.slug}]", fg="cyan", bold=True)
    click.secho(
        f"Part:   {part.title}  presence_timeout_seconds="
        f"{part.presence_timeout_seconds} presence_exit={part.presence_exit}",
        fg="cyan",
    )
    for form in forms:
        index = _item_index(course, form)
        click.secho(
            f"  {index}. {form.title}  -> /courses/{course.slug}/{index}/  "
            f"disturbance={form.disturbance} submit_on_exit={form.submit_on_exit} "
            f"max_attempts={form.max_attempts} "
            f"retry_wait_minutes={form.retry_wait_minutes} "
            f"pass={form.quiz_pass_percentage}",
            fg="green",
        )

    if cohort_name:
        cohort = _build_cohort(site, cohort_name, cohort_course_slug)
        members = CohortMembership.objects.filter(cohort=cohort, site=site).count()
        click.secho(
            f"\nCohort: {cohort.name} (pk={cohort.pk}) members={members} "
            f"course={cohort_course_slug}",
            fg="cyan",
            bold=True,
        )
        click.secho(
            f"Panel:  /educator/organisations/{cohort.organisation.slug}"
            f"/cohorts/{cohort.pk}",
            fg="cyan",
        )
