"""Seed the browser-QA scenario for the version line on the attempt review's Paper panel.

Builds on ``qa_create_question_versions_scenario`` (run it first; this command
runs it when "QA Versioned Course" is missing) and adds, on one site (default:
DemoDev):

1. Q1 of "QA Versioned Quiz" revised twice more, so its latest version is 4.
   Sitting S1 (``versions-learner@email.com``) stays pinned to version 1.
2. "QA Version Line Quiz" - QUIZ, pass mark 50, placed in "QA Versioned
   Course". One page, three multiple-choice questions, each saved as version 1
   with commit ``0123456789abcdef0123456789abcdef01234567``:

   - QA "Which side is the green navigation light on?" (Right correct, Left)
   - QB "What does QNH set the altimeter to read?" (Altitude correct, Height)
   - QC "What is the transponder code for radio failure?" (7600 correct, 7700)

   Then:

   - S3: ``versions-learner@email.com`` answers all three correctly and
     completes it (served paper written).
   - S4: ``versions-learner-3@email.com`` answers all three and completes it;
     its ``served_paper`` and ``asked`` are then cleared, as for a sitting
     finished before served papers were recorded.
   - QB is retired, and its wording changed and saved as version 2.

3. ``qa-version-nonholder@example.com`` (Nina NonHolder): ``cohort_viewer`` on
   the cohort "QA Version Line Cohort", whose members are the three versions
   learners. They open those learners' attempt reviews without holding
   ``view_course_questions``, like ``qa-no-questions@example.com`` in
   ``qa_create_mark_moderation_scenario``.

Every version is written by ``save_question_version``; every sitting goes
through ``get_or_create_incomplete``, ``ensure_served_paper``, ``save_answers``
and ``complete()``. Passwords equal the email address.

A re-run creates nothing twice: Q1 is revised only up to version 4, and the
quiz with its sittings is built only when the quiz does not exist yet.

Usage:
    uv run python manage.py qa_create_version_line_scenario
    uv run python manage.py qa_create_version_line_scenario --site-name DemoDev
"""

from typing import cast

import djclick as click

from django.contrib.sites.models import Site
from django.core.management import call_command
from django.db import transaction
from django.http import QueryDict
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.paths import interface_path
from freedom_ls.form_engine.conditions import current_path
from freedom_ls.form_engine.models import (
    Form,
    FormProgress,
    FormQuestion,
    FormQuestionVersion,
    FormStrategy,
    QuestionType,
    save_question_version,
)
from freedom_ls.form_engine.page_flow import resolve_page
from freedom_ls.form_engine.served_paper import ensure_served_paper
from freedom_ls.learner_progress.attempts import get_or_create_incomplete
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands.qa_create_attempt_review_scenario import (
    FormSpec,
    OptionSpec,
    PageSpec,
    QuestionSpec,
    _create_form,
    _ensure_cohort,
    _place_forms,
)
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _add_member,
    _collection_item_for,
    _get_or_create_user,
    _get_site,
    _item_index,
    _record_for,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_create_question_versions_scenario import (
    COURSE_SLUG,
    FILE_PATH_ROOT,
    LEARNER_2_EMAIL,
    LEARNER_3_EMAIL,
    LEARNER_EMAIL,
    QUIZ,
    SURVEY,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.role_based_permissions.utils import assign_object_role

ADMIN_EMAIL = "demodev@email.com"
NONHOLDER_EMAIL = "qa-version-nonholder@example.com"
COHORT_NAME = "QA Version Line Cohort"
SOURCE_COMMIT = "0123456789abcdef0123456789abcdef01234567"  # pragma: allowlist secret

# Q1 of "QA Versioned Quiz" by version number, after the base scenario's v1 and v2.
Q1_REVISIONS = {
    3: "What is the minimum reserve fuel for a day VFR flight?",
    4: "What is the minimum fuel reserve for a day VFR flight?",
}

LINE_QUIZ = FormSpec(
    title="QA Version Line Quiz",
    slug="qa-version-line-quiz",
    strategy=FormStrategy.QUIZ,
    quiz_pass_percentage=50,
    file_path_root=FILE_PATH_ROOT,
    pages=(
        PageSpec(
            title="Lights, altimetry and codes",
            questions=(
                QuestionSpec(
                    "qa",
                    "Which side is the green navigation light on?",
                    QuestionType.MULTIPLE_CHOICE,
                    (OptionSpec("Right", True), OptionSpec("Left")),
                ),
                QuestionSpec(
                    "qb",
                    "What does QNH set the altimeter to read?",
                    QuestionType.MULTIPLE_CHOICE,
                    (OptionSpec("Altitude", True), OptionSpec("Height")),
                ),
                QuestionSpec(
                    "qc",
                    "What is the transponder code for radio failure?",
                    QuestionType.MULTIPLE_CHOICE,
                    (OptionSpec("7600", True), OptionSpec("7700")),
                ),
            ),
        ),
    ),
)
QB_REVISED = "What does setting QNH make the altimeter read?"
# Correct answers, by slot: S3 and S4 both answer every question correctly.
LINE_ANSWERS = {"qa": "Right", "qb": "Altitude", "qc": "7600"}


def _questions(form: Form) -> list[FormQuestion]:
    """The form's questions in authored order, retired ones included."""
    return list(
        FormQuestion._base_manager.filter(form_page__form=form)
        .select_related("form_page")
        .order_by("form_page__order", "order")
    )


def _latest_number(question: FormQuestion) -> int:
    latest = (
        FormQuestionVersion.unfiltered.filter(question=question)
        .order_by("-number")
        .first()
    )
    return latest.number if latest else 0


def _save_version(question: FormQuestion, commit: str) -> None:
    saved = save_question_version(question, list(question.options.all()), commit)
    number = saved.version.number if saved.version else saved.previous_number
    click.echo(f"  Version {number} of '{question.question}'")


def _revise(question: FormQuestion, wording: str, commit: str) -> None:
    question.question = wording
    question.save(update_fields=["question"])
    _save_version(question, commit)


def _revise_q1_to_four(site: Site) -> None:
    quiz = Form.objects.get(slug=QUIZ.slug, site=site)
    q1 = _questions(quiz)[0]
    for number, wording in Q1_REVISIONS.items():
        if _latest_number(q1) < number:
            _revise(q1, wording, "")
    click.echo(f"Q1 of '{quiz.title}' latest version: {_latest_number(q1)}")


def _sit(user: User, course: Course, form: Form) -> FormProgress:
    """Sit `form` as the learner: serve it, answer page 1 correctly, complete."""
    record = _record_for(user, course)
    sitting = get_or_create_incomplete(record, _collection_item_for(course, form))
    ensure_served_paper(sitting)
    path = current_path(sitting)
    current = resolve_page(path, 1)
    sitting.record_page_reached(1, path)
    slots = [q.slot for page in LINE_QUIZ.pages for q in page.questions]
    post_data = QueryDict(mutable=True)
    for slot, question in zip(slots, _questions(form), strict=True):
        option = question.options.get(text=LINE_ANSWERS[slot])
        post_data[f"question_{question.id}"] = str(option.pk)
    rejected = sitting.save_answers(current.questions, post_data)
    if rejected:
        raise click.ClickException(f"Answers rejected: {list(rejected)}")
    sitting.complete()
    sitting.refresh_from_db()
    return sitting


def _seed_line_quiz(site: Site, course: Course, learner: User, learner_3: User) -> None:
    if Form.objects.filter(slug=LINE_QUIZ.slug, site=site).exists():
        click.echo(f"'{LINE_QUIZ.title}' exists; left as it is.")
        return
    click.secho(f"Creating '{LINE_QUIZ.title}'", fg="green")
    with transaction.atomic():
        line_quiz = _create_form(LINE_QUIZ, site)
        placed = [
            Form.objects.get(slug=spec.slug, site=site) for spec in (QUIZ, SURVEY)
        ]
        _place_forms(course, [*placed, line_quiz], site)
        # The course memoizes its item tree per instance: re-read it.
        course = Course.objects.get(pk=course.pk)
        for question in _questions(line_quiz):
            _save_version(question, SOURCE_COMMIT)
        s3 = _sit(learner, course, line_quiz)
        s4 = _sit(learner_3, course, line_quiz)
        for sitting in (s3, s4):
            if sitting.scores is None or sitting.scores["score"] != 3:
                raise click.ClickException(
                    f"Sitting {sitting.pk} scored {sitting.scores}, expected 3/3."
                )
        # S4 stands for a sitting finished before served papers were recorded.
        FormProgress.objects.filter(pk=s4.pk).update(served_paper=None, asked=None)
        qb = _questions(line_quiz)[1]
        qb.retired_at = timezone.now()
        qb.save(update_fields=["retired_at"])
        _revise(qb, QB_REVISED, SOURCE_COMMIT)


def _seed_nonholder(site: Site, organisation: Organisation, users: list[User]) -> User:
    admin = User.objects.get(email=ADMIN_EMAIL)
    cohort = _ensure_cohort(site, organisation, COHORT_NAME)
    for user in users:
        _add_member(user, cohort, site)
    nonholder, _created = _get_or_create_user(
        site, NONHOLDER_EMAIL, "Nina", "NonHolder"
    )
    assign_object_role(nonholder, cohort, "cohort_viewer", assigned_by=admin)
    return nonholder


def _first_sitting(user: User, form: Form) -> FormProgress:
    sitting = (
        FormProgress.objects.filter(user=user, form=form).order_by("start_time").first()
    )
    if sitting is None:
        raise click.ClickException(f"{user.email} has no sitting of '{form.title}'.")
    return cast(FormProgress, sitting)


def _describe(label: str, organisation: Organisation, sitting: FormProgress) -> None:
    click.secho(f"{label}: FormProgress {sitting.pk}", fg="cyan")
    click.echo(
        f"  completed={sitting.completed_time is not None} scores={sitting.scores} "
        f"served_paper={'set' if sitting.served_paper else 'None'}"
    )
    answers = sitting.answers.select_related("question_version").order_by(
        "question__order"
    )
    for answer in answers:
        version = answer.question_version
        click.echo(f"  answer pinned to v{version.number if version else '-'}")
    click.echo(
        "  review: " + interface_path(organisation, f"quiz-attempts/{sitting.pk}")
    )


def _report_versions(form: Form) -> None:
    for question in _questions(form):
        retired = " RETIRED" if question.retired_at else ""
        click.echo(f"  Live{retired}: '{question.question}'")
        for version in FormQuestionVersion.unfiltered.filter(
            question=question
        ).order_by("number"):
            click.echo(
                f"    v{version.number}: '{version.question_text}' "
                f"commit={version.source_commit or '-'}"
            )


def _report(
    site: Site,
    organisation: Organisation,
    course: Course,
    learner: User,
    learner_3: User,
    nonholder: User,
) -> None:
    quiz = Form.objects.get(slug=QUIZ.slug, site=site)
    line_quiz = Form.objects.get(slug=LINE_QUIZ.slug, site=site)
    quiz_index = _item_index(course, quiz)
    line_index = _item_index(course, line_quiz)

    click.secho(f"\nSite: {site.name} ({site.domain})", fg="yellow", bold=True)
    click.echo(f"Organisation: {organisation.name} slug={organisation.slug}")
    click.secho(f"Course '{course.title}' slug={course.slug}", fg="yellow")
    click.secho(f"Quiz '{quiz.title}' index={quiz_index}", fg="yellow")
    click.echo(f"  learner results: /courses/{course.slug}/{quiz_index}/complete")
    _report_versions(quiz)
    _describe(f"S1 ({learner.email})", organisation, _first_sitting(learner, quiz))
    click.secho(f"Quiz '{line_quiz.title}' index={line_index}", fg="yellow")
    click.echo(f"  start: /courses/{course.slug}/{line_index}/")
    _report_versions(line_quiz)
    _describe(f"S3 ({learner.email})", organisation, _first_sitting(learner, line_quiz))
    _describe(
        f"S4 ({learner_3.email})", organisation, _first_sitting(learner_3, line_quiz)
    )
    click.echo(
        f"\nNon-holder: {nonholder.email} / {nonholder.email} "
        f"(cohort_viewer on '{COHORT_NAME}')"
    )
    click.echo(
        f"Logins (password = email): {learner.email}, {learner_3.email}, "
        f"{nonholder.email}"
    )


@click.command()
@seed_site_name_option(help="Site name to create the data on.")
def command(site_name: str) -> None:
    """Seed the version-line browser-QA scenario."""
    site = _get_site(site_name)
    _pin_current_site(site)
    with _site_context(site):
        if not Course.objects.filter(slug=COURSE_SLUG, site=site).exists():
            call_command("qa_create_question_versions_scenario", site_name=site_name)
        organisation = get_default_organisation(site)
        course = Course.objects.get(slug=COURSE_SLUG, site=site)
        learner = User.objects.get(email=LEARNER_EMAIL)
        learner_2 = User.objects.get(email=LEARNER_2_EMAIL)
        learner_3 = User.objects.get(email=LEARNER_3_EMAIL)
        _revise_q1_to_four(site)
        _seed_line_quiz(site, course, learner, learner_3)
        nonholder = _seed_nonholder(site, organisation, [learner, learner_2, learner_3])
        course = Course.objects.get(pk=course.pk)
        _report(site, organisation, course, learner, learner_3, nonholder)
