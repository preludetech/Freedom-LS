"""Seed the browser-QA scenario for moderating a quiz mark.

Creates, idempotently, on one site (default: FORCE_SITE_NAME, else DemoDev):

1. "Private Pilot Ground Theory": a topic, the Airmanship Knowledge Check, then a topic that stays locked
   until the knowledge check is passed. The check is a QUIZ with pass mark 80 and five
   questions: four option-backed (one correct option each) and one long-text
   question with no correct option, which counts toward the maximum score and
   never scores.
2. Three learners in the cohort "Private Pilot Theory Cohort", each with one completed check
   sitting made through the product's own attempt, serving and completion code:

   - ``mara.jacobs@yourbrand.test``: 3/5 (60%), failed, one question short of
     the pass mark, so the topic after the quiz is locked.
   - ``pieter.venter@yourbrand.test``: 4/5 (80%), passed.
   - ``fiona.ferreira@yourbrand.test`` (Fiona Fresh): 3/5 (60%), failed, the learner
     the user manual moderates. Every run clears her sitting's mark
     moderations, so it is unmoderated again and keeps its pk. The audit log
     entries and notifications a moderation wrote stay as history.

3. Staff, each holding a role on the Your Brand organisation unless noted:

   - ``moses.banda@yourbrand.test``: ``mark_moderator`` only.
   - ``quentin.abrahams@yourbrand.test``: ``question_bank_viewer`` on the
     organisation and ``cohort_viewer`` on the cohort, so it sees the paper
     and the learners but not the control to change a mark.
   - ``sam.khumalo@yourbrand.test`` (Sam Khumalo): ``mark_moderator`` AND a learner
     in the cohort with one completed 3/5 check sitting, to try moderating
     their own mark.
   - ``nora.petersen@yourbrand.test`` (Nora Petersen): ``cohort_viewer`` on
     the cohort only, so they open the attempt reviews without
     ``view_course_questions``.
   - the admin (``demodev@email.com``): ``organisation_admin``.

Passwords equal the email address. A learner who already has sittings on the
course gets no new one, so a re-run creates nothing twice.

Usage:
    uv run python manage.py qa_create_mark_moderation_scenario
    uv run python manage.py qa_create_mark_moderation_scenario --site-name DemoDev
"""

from datetime import timedelta
from typing import cast
from unittest import mock

import djclick as click

from django.contrib.sites.models import Site
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.form_engine.models import (
    FormStrategy,
    MarkModeration,
    QuestionType,
)
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.signals import recalculate_progress_percentage
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_attempt_review_scenario import (
    AnswerPlan,
    BuiltForm,
    FormSpec,
    OptionSpec,
    PageSpec,
    PersonSpec,
    QuestionSpec,
    _build_form,
    _ensure_cohort,
    _has_sittings,
    _sit,
    _sittings_of,
    _verdict,
)
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _add_member,
    _get_or_create_user,
    _get_site,
    _register_cohort,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_create_quiz_progression_block import (
    _complete_topic,
    _get_or_create_topic,
    _item_index,
)
from freedom_ls.qa_helpers.management.commands.qa_create_report_course import (
    _lay_out_course,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation
from freedom_ls.reports.screen_cache import forget_cohort
from freedom_ls.role_based_permissions.utils import assign_object_role

ADMIN_EMAIL = "demodev@email.com"
COURSE_TITLE = "Private Pilot Ground Theory"
COURSE_SLUG = "private-pilot-ground-theory"
COHORT_NAME = "Private Pilot Theory Cohort"
FILE_PATH_ROOT = "ground_theory"

FIRST_TOPIC_TITLE = "Ground Theory: Introduction"
FIRST_TOPIC_SLUG = "ground-theory-introduction"
NEXT_TOPIC_TITLE = "Ground Theory: Flight Planning"
NEXT_TOPIC_SLUG = "ground-theory-flight-planning"

LEARNER = PersonSpec("Failing learner", "mara.jacobs@yourbrand.test", "Mara", "Jacobs")
PASSER = PersonSpec(
    "Passing learner", "pieter.venter@yourbrand.test", "Pieter", "Venter"
)
MODERATOR = PersonSpec("Mark moderator", "moses.banda@yourbrand.test", "Moses", "Banda")
QUESTION_VIEWER = PersonSpec(
    "Question viewer", "quentin.abrahams@yourbrand.test", "Quentin", "Abrahams"
)
FRESH = PersonSpec(
    "Fresh learner", "fiona.ferreira@yourbrand.test", "Fiona", "Ferreira"
)
SELF_MODERATOR = PersonSpec(
    "Self-moderating learner", "sam.khumalo@yourbrand.test", "Sam", "Khumalo"
)
NO_QUESTIONS_VIEWER = PersonSpec(
    "Cohort viewer without questions",
    "nora.petersen@yourbrand.test",
    "Nora",
    "Petersen",
)


def _mc(slot: str, text: str, correct: str, *wrong: str) -> QuestionSpec:
    return QuestionSpec(
        slot,
        text,
        QuestionType.MULTIPLE_CHOICE,
        (OptionSpec(correct, True), *(OptionSpec(option) for option in wrong)),
    )


QUIZ_M = FormSpec(
    title="Airmanship Knowledge Check",
    slug="airmanship-knowledge-check",
    strategy=FormStrategy.QUIZ,
    quiz_pass_percentage=80,
    file_path_root=FILE_PATH_ROOT,
    pages=(
        PageSpec(
            title="Airmanship questions",
            questions=(
                _mc("q1", "Which instrument shows altitude?", "Altimeter", "Compass"),
                _mc(
                    "q2",
                    "What does VFR stand for?",
                    "Visual Flight Rules",
                    "Voluntary Flight Rules",
                ),
                _mc(
                    "q3", "Which cloud brings thunderstorms?", "Cumulonimbus", "Cirrus"
                ),
                _mc(
                    "q4",
                    "Which word confirms a message was received?",
                    "Roger",
                    "Mayday",
                ),
                QuestionSpec(
                    "q5",
                    "Describe how you would brief a passenger before take-off.",
                    QuestionType.LONG_TEXT,
                ),
            ),
        ),
    ),
)

BRIEFING = "Point out the exits and the seat belt."
# Three of the four option-backed questions right: 3/5 is 60%, one mark short
# of the 80% pass mark. The long-text question never scores.
LEARNER_PLAN: AnswerPlan = {
    "q1": ("Altimeter",),
    "q2": ("Visual Flight Rules",),
    "q3": ("Cumulonimbus",),
    "q4": ("Mayday",),
    "q5": BRIEFING,
}
PASSER_PLAN: AnswerPlan = {**LEARNER_PLAN, "q4": ("Roger",)}
SITTING_PLANS: tuple[tuple[PersonSpec, AnswerPlan], ...] = (
    (LEARNER, LEARNER_PLAN),
    (PASSER, PASSER_PLAN),
    (SELF_MODERATOR, LEARNER_PLAN),
    (FRESH, LEARNER_PLAN),
)


def _get_or_create_course(site: Site) -> Course:
    existing: Course | None = Course.objects.filter(slug=COURSE_SLUG, site=site).first()
    if existing is not None:
        return existing
    return cast(
        Course,
        CourseFactory(
            title=COURSE_TITLE,
            slug=COURSE_SLUG,
            description="Ground theory for private pilot candidates.",
            file_path=f"{FILE_PATH_ROOT}/courses/{COURSE_SLUG}.md",
            site=site,
        ),
    )


@click.command()
@seed_site_name_option(help="Site name to create the data on.")
def command(site_name: str) -> None:
    """Seed the mark-moderation browser-QA course, learners, sittings and staff."""
    site = _get_site(site_name)
    _pin_current_site(site)
    with _site_context(site):
        _seed_and_report(site)


def _seed_and_report(site: Site) -> None:
    organisation = ensure_your_brand_organisation(site)
    admin = User.objects.get(email=ADMIN_EMAIL)
    assign_object_role(admin, organisation, "organisation_admin", assigned_by=admin)

    quiz = _build_quiz_before_the_sittings(site)
    first_topic = _get_or_create_topic(
        site, FIRST_TOPIC_TITLE, FIRST_TOPIC_SLUG, "# Introduction\n"
    )
    next_topic = _get_or_create_topic(
        site,
        NEXT_TOPIC_TITLE,
        NEXT_TOPIC_SLUG,
        "# Flight planning\n\nVisible only once the knowledge check is passed.\n",
    )
    course = _get_or_create_course(site)
    # Every link is written before any viewable_items() read: the course
    # memoizes its children per instance.
    _lay_out_course(course, [first_topic, quiz.form, next_topic], site)
    course = Course.objects.get(pk=course.pk)

    cohort = _ensure_cohort(site, organisation, COHORT_NAME)
    _register_cohort(cohort, course, site)
    users: dict[str, User] = {}
    for spec in (
        LEARNER,
        PASSER,
        MODERATOR,
        QUESTION_VIEWER,
        SELF_MODERATOR,
        NO_QUESTIONS_VIEWER,
        FRESH,
    ):
        users[spec.label], _created = _get_or_create_user(
            site, spec.email, spec.first_name, spec.last_name
        )
    for spec, plan in SITTING_PLANS:
        user = users[spec.label]
        _add_member(user, cohort, site)
        _complete_topic(user, course, first_topic, site)
        if not _has_sittings(user, course):
            _sit(user, course, quiz, plan, site, started_days_ago=1)
    _clear_mark_moderations(users[FRESH.label], course, cohort, site)

    assign_object_role(
        users[MODERATOR.label], organisation, "mark_moderator", assigned_by=admin
    )
    assign_object_role(
        users[QUESTION_VIEWER.label],
        organisation,
        "question_bank_viewer",
        assigned_by=admin,
    )
    assign_object_role(
        users[QUESTION_VIEWER.label], cohort, "cohort_viewer", assigned_by=admin
    )
    assign_object_role(
        users[SELF_MODERATOR.label], organisation, "mark_moderator", assigned_by=admin
    )
    assign_object_role(
        users[NO_QUESTIONS_VIEWER.label], cohort, "cohort_viewer", assigned_by=admin
    )

    _report(site, organisation, course, quiz, users, cohort, next_topic)


def _build_quiz_before_the_sittings(site: Site) -> BuiltForm:
    """Build the quiz with the clock set two days back, so its saved question
    versions predate the sittings, which begin a day ago.

    A saved version is immutable (a database trigger refuses any update) and
    its saved_at is set on insert, so the only way to date it earlier is to
    insert it earlier.
    """
    built_at = timezone.now() - timedelta(days=2)
    with mock.patch.object(timezone, "now", return_value=built_at):
        return _build_form(QUIZ_M, site)


def _clear_mark_moderations(
    user: User, course: Course, cohort: Cohort, site: Site
) -> None:
    """Put the learner's sittings back to the system's marks, in place."""
    moderated = [
        sitting
        for sitting in _sittings_of(user, course)
        if MarkModeration.objects.filter(form_progress=sitting).exists()
    ]
    if not moderated:
        return
    for sitting in moderated:
        MarkModeration.objects.filter(form_progress=sitting).delete()
        sitting.moderated_scores = None
        sitting.save(update_fields=["moderated_scores"])
    for record in CourseProgress.objects.filter(learner__user=user, course=course):
        recalculate_progress_percentage(record, include_earlier_run=True)
    forget_cohort(site.pk, cohort.pk)


def _report(
    site: Site,
    organisation: Organisation,
    course: Course,
    quiz: BuiltForm,
    users: dict[str, User],
    cohort: Cohort,
    next_topic: Topic,
) -> None:
    click.secho("\n--- Mark moderation data ---", fg="cyan", bold=True)
    click.echo(f"Site: {site.name} ({site.domain}) [id {site.pk}]")
    click.echo(
        f"Organisation: {organisation.name} /educator/organisations/{organisation.slug}/"
    )
    click.echo(f"Course: '{course.title}' /courses/{course.slug}/")
    click.echo(
        f"  The knowledge check is item {_item_index(course, quiz.form)}; the topic after it is "
        f"item {_item_index(course, next_topic)} (locked until the knowledge check is passed)"
    )
    click.echo(f"Cohort: '{cohort.name}' pk={cohort.pk}")
    for label, user in users.items():
        click.secho(f"{label}: {user.email} / {user.email}", fg="green")
    for spec, _plan in SITTING_PLANS:
        for sitting in _sittings_of(users[spec.label], course):
            click.echo(
                f"{spec.label} knowledge check sitting {sitting.pk}: {_verdict(sitting)}\n"
                f"  /educator/organisations/{organisation.slug}/quiz-attempts/{sitting.pk}"
            )
