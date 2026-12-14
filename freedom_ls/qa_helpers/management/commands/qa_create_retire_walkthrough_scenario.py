"""Seed the browser-QA walkthrough for retiring removed content, BEFORE the
tester retires anything: learners whose records will point at content that a
later content save retires.

Needs the demo content loaded (the ``functionality-demo-*`` courses). Creates
(idempotently) on one site (default: FORCE_SITE_NAME, else DemoDev):

1. Learners ``zodwa.mthembu@yourbrand.test`` and
   ``hugo.lambert@yourbrand.test``
   (password equals the email), each individually registered on
   ``functionality-demo-shuffled-quiz`` with its first item, the topic
   "Planets and the sky", complete. So the "Shuffled quiz" at index 2 is open
   to them, and neither has sat it.
2. Cohort "Warehouse Induction Retire Review" in the Your Brand organisation, registered on
   ``functionality-demo-course-parts`` and ``functionality-demo-shuffled-quiz``,
   with members ``yusuf.karim@yourbrand.test`` and ``ingrid.olsen@yourbrand.test``
   (password equals the email).
3. Course Parts progress: both members have completed "Welcome" and "What to
   Expect"; Ingrid Olsen has also completed "Key Ideas", "Going Deeper" and
   "Summary" (every live topic, neither form).
4. One completed, scored sitting each of the "Shuffled quiz", sat through the
   app's own ``complete()`` (served paper, ``asked``, scores, progress
   recalculation). Yusuf Karim answers "What does the Moon orbit?" with "The Sun"
   and "What colour is the sky at midday?" with "Green" (both wrong) and every
   other question correctly; Ingrid Olsen answers everything correctly. If some of
   the quiz is already retired when this runs, the sitting is sat as it would
   have been before the retirement (see ``qa_create_retired_content_scenario``).

A re-run creates nothing twice and leaves completed sittings alone.

Usage:
    uv run python manage.py qa_create_retire_walkthrough_scenario
    uv run python manage.py qa_create_retire_walkthrough_scenario --site-name DemoDev
"""

from dataclasses import dataclass
from typing import cast
from uuid import UUID

import djclick as click

from django.contrib.sites.models import Site

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.form_engine.models import Form, FormProgress, FormQuestion
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _add_member,
    _get_or_create_user,
    _get_site,
    _record_for,
    _register,
    _register_cohort,
)
from freedom_ls.qa_helpers.management.commands.qa_create_retired_content_scenario import (
    PARTS_COURSE_SLUG,
    QUIZ_COURSE_SLUG,
    QuizOverrides,
    _complete_topic,
    _course,
    _placements,
    _sit_quiz_before_retirement,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation

COHORT_NAME = "Warehouse Induction Retire Review"

QUIZ_ID = UUID("e8106459-1707-4d4a-bd01-a4069a01e162")
QUIZ_FIRST_TOPIC_ID = UUID("9645097a-d7e2-4fcd-88a1-3f79a3d4ed92")
MOON_QUESTION_ID = UUID("a10c7751-cd64-449f-a1ca-aa851cfab3b7")
SKY_QUESTION_ID = UUID("6101eb66-18ce-42c1-9966-33ac61fe00da")

WELCOME_ID = UUID("0eb87da8-da75-48ee-9477-25a497526ca2")
WHAT_TO_EXPECT_ID = UUID("bf056825-d56f-4407-a6a2-4442ef4f2938")
KEY_IDEAS_ID = UUID("bc4c9f84-01a3-4edd-b376-cbc9df2b12a4")
GOING_DEEPER_ID = UUID("1fd4eae7-7d07-4c9b-8fdd-8c8a1fd26286")
SUMMARY_ID = UUID("7c0504dd-cf92-4216-8579-8025703a143b")

# Individually registered learners who have not sat the quiz yet: (email, first, last).
FRESH_LEARNERS: list[tuple[str, str, str]] = [
    ("zodwa.mthembu@yourbrand.test", "Zodwa", "Mthembu"),
    ("hugo.lambert@yourbrand.test", "Hugo", "Lambert"),
]


@dataclass(frozen=True)
class CohortLearner:
    email: str
    first_name: str
    last_name: str
    topic_ids: tuple[UUID, ...]
    # question uuid -> option texts chosen instead of the correct ones.
    wrong_answers: dict[UUID, tuple[str, ...]]


COHORT_LEARNERS = [
    CohortLearner(
        email="yusuf.karim@yourbrand.test",
        first_name="Yusuf",
        last_name="Karim",
        topic_ids=(WELCOME_ID, WHAT_TO_EXPECT_ID),
        wrong_answers={
            MOON_QUESTION_ID: ("The Sun",),
            SKY_QUESTION_ID: ("Green",),
        },
    ),
    CohortLearner(
        email="ingrid.olsen@yourbrand.test",
        first_name="Ingrid",
        last_name="Olsen",
        topic_ids=(
            WELCOME_ID,
            WHAT_TO_EXPECT_ID,
            KEY_IDEAS_ID,
            GOING_DEEPER_ID,
            SUMMARY_ID,
        ),
        wrong_answers={},
    ),
]


def _placement(course: Course, child_id: UUID) -> ContentCollectionItem:
    """The placement of the content with this uuid in `course`, retired or not."""
    for item in _placements(course):
        if item.child_id == child_id:
            return item
    raise click.ClickException(f"No item {child_id} placed in '{course.slug}'.")


def _shuffled_quiz(course: Course) -> Form:
    form = _placement(course, QUIZ_ID).child
    if not isinstance(form, Form):
        raise click.ClickException(f"Item {QUIZ_ID} in '{course.slug}' is not a form.")
    return form


def _question_texts(wrong_answers: dict[UUID, tuple[str, ...]]) -> QuizOverrides:
    """The wrong answers keyed by the question text the sitting step matches on."""
    return {
        FormQuestion._base_manager.get(pk=question_id).question: options
        for question_id, options in wrong_answers.items()
    }


def _get_or_create_cohort(site: Site, organisation: Organisation) -> Cohort:
    existing: Cohort | None = Cohort.objects.filter(
        name=COHORT_NAME, site=site, organisation=organisation
    ).first()
    if existing is not None:
        return existing
    return cast(
        Cohort, CohortFactory(name=COHORT_NAME, site=site, organisation=organisation)
    )


def _seed_fresh_learner(
    person: tuple[str, str, str],
    quiz_course: Course,
    quiz: Form,
    site: Site,
    organisation: Organisation,
) -> User:
    email, first_name, last_name = person
    user, _created = _get_or_create_user(site, email, first_name, last_name)
    _register(user, quiz_course, site, organisation=organisation)
    record = _record_for(user, quiz_course)
    _complete_topic(record, _placement(quiz_course, QUIZ_FIRST_TOPIC_ID))
    if FormProgress.objects.filter(user=user, form=quiz).exists():
        click.secho(
            f"{email} already has a sitting of '{quiz.title}'; clear it with "
            "qa_clear_form_sittings before testing a first sitting.",
            fg="yellow",
        )
    return user


def _seed_cohort_learner(
    spec: CohortLearner,
    cohort: Cohort,
    parts_course: Course,
    quiz_course: Course,
    quiz: Form,
    site: Site,
) -> tuple[User, FormProgress]:
    user, _created = _get_or_create_user(
        site, spec.email, spec.first_name, spec.last_name
    )
    _add_member(user, cohort, site)
    record = _record_for(user, parts_course)
    for topic_id in spec.topic_ids:
        _complete_topic(record, _placement(parts_course, topic_id))
    sitting = _sit_quiz_before_retirement(
        user, quiz_course, quiz, _question_texts(spec.wrong_answers), site
    )
    return user, sitting


def _print_records(user: User) -> None:
    for record in CourseProgress._base_manager.filter(
        learner__user=user
    ).select_related("course"):
        click.echo(
            f"  CourseProgress {record.pk}  '{record.course.title}'  "
            f"{record.progress_percentage}%"
        )


@click.command()
@seed_site_name_option(help="Site name to create the data on.")
def command(site_name: str) -> None:
    """Seed learners for the retire-removed-content browser walkthrough."""
    site = _get_site(site_name)
    parts_course = _course(PARTS_COURSE_SLUG, site)
    quiz_course = _course(QUIZ_COURSE_SLUG, site)
    quiz = _shuffled_quiz(quiz_course)

    organisation = ensure_your_brand_organisation(site)

    fresh = [
        _seed_fresh_learner(person, quiz_course, quiz, site, organisation)
        for person in FRESH_LEARNERS
    ]

    cohort = _get_or_create_cohort(site, organisation)
    for course in (parts_course, quiz_course):
        _register_cohort(cohort, course, site)
    seated = [
        _seed_cohort_learner(spec, cohort, parts_course, quiz_course, quiz, site)
        for spec in COHORT_LEARNERS
    ]

    click.secho("\n--- Retire walkthrough QA data ---", fg="cyan", bold=True)
    click.secho(f"Site: {site.name} ({site.domain}) [id {site.pk}]", fg="cyan")
    for user in fresh:
        click.secho(f"\n{user.email} / {user.email}  user pk={user.pk}", fg="green")
        _print_records(user)
    click.secho(
        f"\nCohort: '{cohort.name}'  pk={cohort.pk}  "
        f"/educator/organisations/{cohort.organisation.slug}/cohorts/{cohort.pk}",
        fg="cyan",
    )
    for user, sitting in seated:
        click.secho(f"\n{user.email} / {user.email}  user pk={user.pk}", fg="green")
        _print_records(user)
        click.echo(
            f"  Quiz sitting FormProgress pk={sitting.pk}  "
            f"completed={sitting.completed_time}  scores={sitting.scores}  "
            f"answers={sitting.answers.count()}  "
            f"served_paper={'yes' if sitting.served_paper else 'no'}"
        )
