"""Seed a learner who has submitted a non-quiz form with a file, for the form answers flow.

Builds the Incident Reporting course in Your Brand, registers Naledi Mokoena on it
and gives her one completed Incident Report: a short and a long text answer, a
choice, an attached photo, and the optional follow-up question skipped.

Idempotent: a re-run rebuilds the sitting, so the learner always has exactly one.

Usage:
    uv run python manage.py qa_create_form_answers_scenario
    uv run python manage.py qa_create_form_answers_scenario --site-name DemoDev
"""

from datetime import timedelta
from pathlib import Path
from typing import cast

import djclick as click

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.form_engine.factories import (
    QuestionAnswerFactory,
    QuestionAnswerFileFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormProgress,
    FormQuestion,
    QuestionAnswer,
)
from freedom_ls.learner_progress.factories import CourseFormAttemptFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import course_progress_for
from freedom_ls.qa_helpers.answers import pin_to_latest_versions
from freedom_ls.qa_helpers.management.commands.qa_create_report_course import (
    _get_site,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.seeded_courses import ensure_incident_reporting

LEARNER_EMAIL = "naledi.mokoena@yourbrand.test"
PHOTO_NAME = "damaged-pallet-bay-3.png"
PHOTO = Path(__file__).parents[2] / "fixtures" / "seeded_courses" / "damaged-carton.png"
TEXT_ANSWERS = {
    "Where did it happen?": "Loading bay 3",
    "Describe what happened.": (
        "A pallet of cartons slid off the forks while I was reversing out of the "
        "bay. Nobody was near it, but two cartons split open."
    ),
}
CHOICE_ANSWER = "No one"
SKIPPED_QUESTION = "What should change so it does not happen again?"


def _question(form: Form, text: str) -> FormQuestion:
    return cast(
        FormQuestion, FormQuestion.objects.get(form_page__form=form, question=text)
    )


def _write_sitting(site: Site, course: Course, form: Form, user: User) -> FormProgress:
    record = cast(CourseProgress, course_progress_for(user, course))
    # Deleting the sitting takes its attempt, answers and file with it.
    FormProgress.objects.filter(user=user, form=form).delete()
    placing = ContentCollectionItem.objects.get(
        site=site,
        child_type=ContentType.objects.get_for_model(Form),
        child_id=form.pk,
    )
    attempt = CourseFormAttemptFactory(
        course_progress=record, form=form, collection_item=placing, site=site
    )
    sitting = cast(FormProgress, attempt.form_progress)

    def answer(question_text: str, **fields: str) -> QuestionAnswer:
        return cast(
            QuestionAnswer,
            QuestionAnswerFactory(
                form_progress=sitting,
                question=_question(form, question_text),
                site=site,
                **fields,
            ),
        )

    answers = [answer(text, text_answer=body) for text, body in TEXT_ANSWERS.items()]
    choice = answer("Was anyone hurt?")
    choice.selected_options.add(choice.question.options.get(text=CHOICE_ANSWER))
    photo = answer("Attach a photo of the scene.")
    QuestionAnswerFileFactory(
        answer=photo,
        original_filename=PHOTO_NAME,
        file=ContentFile(PHOTO.read_bytes(), name=PHOTO_NAME),
        site=site,
    )
    pin_to_latest_versions([*answers, choice, photo])
    sitting.complete()
    sitting.start_time = timezone.now() - timedelta(days=3, minutes=12)
    sitting.completed_time = timezone.now() - timedelta(days=3)
    sitting.save()
    return sitting


@click.command()
@seed_site_name_option()
def command(site_name: str) -> None:
    """Create or reset the Incident Reporting course and Naledi Mokoena's report."""
    site = _get_site(site_name)
    course, form = ensure_incident_reporting(site)
    call_command(
        "qa_create_fresh_course_learners",
        site.name,
        "--email",
        LEARNER_EMAIL,
        "--course-slug",
        course.slug,
    )
    user = User.objects.get(email=LEARNER_EMAIL)
    sitting = _write_sitting(site, course, form, user)
    click.secho(
        f"{user.email} submitted '{form.title}' ({sitting.pk}) on {course.title}, "
        f"leaving '{SKIPPED_QUESTION}' unanswered.",
        fg="green",
    )
