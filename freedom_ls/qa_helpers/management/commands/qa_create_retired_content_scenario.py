"""Seed the browser-QA scenario for retired content: two learners whose sittings
chose an option that the seed then retires.

Builds three warehouse-training courses of its own (see ``retirement_content``) and
creates (idempotently) on one site (default: FORCE_SITE_NAME, else DemoDev):

1. Cohort "Night Shift Stock Team" in the Your Brand organisation, registered on all
   three courses, with members ``pieter.vanwyk@yourbrand.test`` and
   ``amara.osei@yourbrand.test`` (password equals the email).
2. One completed, scored sitting each of the "Stock Handling Quiz", sat through the
   app's own ``complete()`` (served paper, ``asked``, scores, progress
   recalculation). Pieter van Wyk answers "How many pallets high may you stack in
   aisle C?" with "As high as the racking allows" (wrong); Amara Osei answers
   everything correctly.
3. Then, with one ``retired_at`` stamp, the seed retires "Cold Store Procedures"
   and everything in it, the topic "Charging the Battery", the question "Where do
   damaged goods go?" with its options, and the option "As high as the racking
   allows". The question Pieter van Wyk answered stays live.

A re-run creates nothing twice and leaves completed sittings alone. The seed shares
its content with ``qa_create_retire_walkthrough_scenario`` and can run before or after
it.

Usage:
    uv run python manage.py qa_create_retired_content_scenario
    uv run python manage.py qa_create_retired_content_scenario --site-name DemoDev
"""

from dataclasses import dataclass
from typing import cast
from uuid import UUID

import djclick as click

from django.contrib.sites.models import Site
from django.db.models import Model
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.form_engine.factories import QuestionAnswerFactory
from freedom_ls.form_engine.models import (
    Form,
    FormProgress,
    FormQuestion,
    QuestionAnswer,
    QuestionOption,
)
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_progress.attempts import ensure_attempt, latest_attempt
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _add_member,
    _get_or_create_user,
    _get_site,
    _record_for,
    _register_cohort,
)
from freedom_ls.qa_helpers.retirement import written_before_retirement
from freedom_ls.qa_helpers.retirement_content import (
    STACK_HEIGHT_QUESTION_ID,
    STOCK_QUIZ_ID,
    SeedOwnedContent,
    apply_shared_retirement,
    build_seed_owned_content,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation

COHORT_NAME = "Night Shift Stock Team"

# question text -> option texts chosen instead of the correct ones.
QuizOverrides = dict[str, tuple[str, ...]]


@dataclass(frozen=True)
class LearnerSpec:
    email: str
    first_name: str
    last_name: str
    # question uuid -> option texts chosen instead of the correct ones.
    wrong_answers: dict[UUID, tuple[str, ...]]


LEARNERS = [
    LearnerSpec(
        email="pieter.vanwyk@yourbrand.test",
        first_name="Pieter",
        last_name="van Wyk",
        wrong_answers={STACK_HEIGHT_QUESTION_ID: ("As high as the racking allows",)},
    ),
    LearnerSpec(
        email="amara.osei@yourbrand.test",
        first_name="Amara",
        last_name="Osei",
        wrong_answers={},
    ),
]


def _placements(collection: Model) -> list[ContentCollectionItem]:
    """Every placement under a course, parts flattened, retired children included."""
    items: list[ContentCollectionItem] = []
    for item in ContentCollectionItem._base_manager.filter(
        collection_id=collection.pk
    ).order_by("order"):
        child = item.child
        if child is None:
            continue
        if getattr(child, "content_type", None) == "COURSE_PART":
            items.extend(_placements(child))
        else:
            items.append(item)
    return items


def _placement(course: Course, child_id: UUID) -> ContentCollectionItem:
    """The placement of the content with this uuid in `course`, retired or not."""
    for item in _placements(course):
        if item.child_id == child_id:
            return item
    raise click.ClickException(f"No item {child_id} placed in '{course.slug}'.")


def _complete_topic(record: CourseProgress, item: ContentCollectionItem) -> None:
    """Complete a topic the way the player does: a save that sets complete_time,
    so the post_save receiver recalculates the record's percentage."""
    topic_progress, _created = TopicProgress._base_manager.get_or_create(
        course_progress=record,
        collection_item=item,
        defaults={"site_id": record.site_id, "topic": item.child},
    )
    if topic_progress.complete_time is None:
        topic_progress.complete_time = timezone.now()
        topic_progress.save()


def _sit_quiz_before_retirement(
    user: User, course: Course, form: Form, overrides: QuizOverrides, site: Site
) -> FormProgress:
    """A completed sitting of `form` that was served and answered every row the
    form has, retired ones included. Idempotent.

    Must run inside ``written_before_retirement`` when the form may be retired: a new
    sitting is never served retired rows, so they have to be live while it is sat.
    """
    record = _record_for(user, course)
    collection_item = next(
        item for item in _placements(course) if item.child_id == form.pk
    )
    existing = latest_attempt(record, collection_item)
    if existing is not None and existing.completed_time is not None:
        return existing

    form = Form.objects.get(pk=form.pk)
    sitting = ensure_attempt(record, collection_item)
    questions = FormQuestion._base_manager.filter(form_page__form=form).order_by(
        "form_page__order", "order"
    )
    for question in questions:
        options = list(
            QuestionOption._base_manager.filter(question=question).order_by("order")
        )
        wanted = overrides.get(question.question)
        if wanted is None:
            chosen = [option for option in options if option.correct]
        else:
            chosen = [option for option in options if option.text in wanted]
        if not chosen or (wanted is not None and len(chosen) != len(wanted)):
            raise click.ClickException(
                f"Could not pick options {wanted} for '{question.question}'."
            )
        answer: QuestionAnswer | None = QuestionAnswer.objects.filter(
            form_progress=sitting, question=question
        ).first()
        if answer is None:
            answer = cast(
                QuestionAnswer,
                QuestionAnswerFactory(
                    form_progress=sitting, question=question, site=site
                ),
            )
        answer.selected_options.set(chosen)
    sitting.form = form
    sitting.complete()
    sitting.refresh_from_db()
    return sitting


def _stock_quiz(course: Course) -> Form:
    form = _placement(course, STOCK_QUIZ_ID).child
    if not isinstance(form, Form):
        raise click.ClickException(
            f"Item {STOCK_QUIZ_ID} in '{course.slug}' is not a form."
        )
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


def _enrol(spec: LearnerSpec, cohort: Cohort, site: Site) -> User:
    user, _created = _get_or_create_user(
        site, spec.email, spec.first_name, spec.last_name
    )
    _add_member(user, cohort, site)
    return user


def _write_work(
    spec: LearnerSpec, user: User, content: SeedOwnedContent, site: Site
) -> FormProgress:
    return _sit_quiz_before_retirement(
        user,
        content.course_two,
        _stock_quiz(content.course_two),
        _question_texts(spec.wrong_answers),
        site,
    )


@click.command()
@seed_site_name_option(help="Site name to create the data on.")
def command(site_name: str) -> None:
    """Seed two learners whose sittings chose an option, then retire it."""
    site = _get_site(site_name)
    content = build_seed_owned_content(site)
    organisation = ensure_your_brand_organisation(site)
    cohort = _get_or_create_cohort(site, organisation)
    for course in content.courses:
        _register_cohort(cohort, course, site)
    # Registrations create the progress records on commit, so they are made first.
    members = [_enrol(spec, cohort, site) for spec in LEARNERS]
    with written_before_retirement(content.courses):
        sittings = [
            (user, _write_work(spec, user, content, site))
            for spec, user in zip(LEARNERS, members, strict=True)
        ]
    retired_at = apply_shared_retirement(content)

    click.secho("\n--- Retired content QA data ---", fg="cyan", bold=True)
    click.secho(f"Site: {site.name} ({site.domain}) [id {site.pk}]", fg="cyan")
    click.secho(
        f"Retired at {retired_at}: course '{content.course_three.title}' and "
        "everything in it, the topic 'Charging the Battery', the question "
        "'Where do damaged goods go?' with its options, and the option "
        "'As high as the racking allows'.",
        fg="cyan",
    )
    click.secho(
        f"Cohort: '{cohort.name}'  pk={cohort.pk}  "
        f"/educator/organisations/{cohort.organisation.slug}/cohorts/{cohort.pk}",
        fg="cyan",
    )
    for user, sitting in sittings:
        click.secho(f"\n{user.email} / {user.email}  user pk={user.pk}", fg="green")
        for record in CourseProgress._base_manager.filter(
            learner__user=user
        ).select_related("course"):
            click.echo(
                f"  CourseProgress {record.pk}  '{record.course.title}'  "
                f"{record.progress_percentage}%"
            )
        click.echo(
            f"  Quiz sitting FormProgress pk={sitting.pk}  "
            f"completed={sitting.completed_time}  scores={sitting.scores}  "
            f"answers={sitting.answers.count()}  "
            f"served_paper={'yes' if sitting.served_paper else 'no'}"
        )
