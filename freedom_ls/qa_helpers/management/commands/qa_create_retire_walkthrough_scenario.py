"""Seed the browser-QA walkthrough for retiring removed content: learners whose
records point at content that the seed then retires.

Builds three warehouse-training courses of its own (see ``retirement_content``) and
creates (idempotently) on one site (default: FORCE_SITE_NAME, else DemoDev):

1. Learners ``zodwa.mthembu@yourbrand.test`` and ``hugo.lambert@yourbrand.test``
   (password equals the email), each individually registered on "Stock Handling"
   with its first topic, "Receiving Deliveries", complete. So the "Stock Handling
   Quiz" is open to them, and neither has sat it.
2. Cohort "Warehouse Induction Retire Review" in the Your Brand organisation,
   registered on all three courses, with members ``yusuf.karim@yourbrand.test``,
   ``ingrid.olsen@yourbrand.test`` and ``thandi.nkosi@yourbrand.test`` (password
   equals the email).
3. Topic progress: Yusuf Karim has completed two topics of "Forklift Operator Induction"
   and two of "Cold Store Procedures"; Ingrid Olsen three topics of the first (the
   last one, "Charging the Battery", is retired afterwards) and six of the second.
4. One completed, scored sitting each of the "Stock Handling Quiz" for the three
   members, sat through the app's own ``complete()`` (served paper, ``asked``,
   scores, progress recalculation). Yusuf Karim and Thandi Nkosi answer "Where do
   damaged goods go?" with "Back on the shelf" (wrong) and every other question
   correctly; Ingrid Olsen answers everything correctly.
5. Then, with one ``retired_at`` stamp, the seed retires "Cold Store Procedures"
   and everything in it, the topic "Charging the Battery", the question "Where do
   damaged goods go?" with its options, and the option "As high as the racking
   allows".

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
    QuizOverrides,
    _complete_topic,
    _placements,
    _sit_quiz_before_retirement,
)
from freedom_ls.qa_helpers.retirement import written_before_retirement
from freedom_ls.qa_helpers.retirement_content import (
    BEFORE_YOU_DRIVE_ID,
    CHARGING_THE_BATTERY_ID,
    COLD_STORE_TOPIC_IDS,
    DAMAGED_GOODS_QUESTION_ID,
    LOAD_LIMITS_ID,
    RECEIVING_DELIVERIES_ID,
    STOCK_QUIZ_ID,
    SeedOwnedContent,
    apply_shared_retirement,
    build_seed_owned_content,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation

COHORT_NAME = "Warehouse Induction Retire Review"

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
    course_one_topic_ids: tuple[UUID, ...]
    course_three_topic_ids: tuple[UUID, ...]
    # question uuid -> option texts chosen instead of the correct ones.
    wrong_answers: dict[UUID, tuple[str, ...]]


COHORT_LEARNERS = [
    CohortLearner(
        email="yusuf.karim@yourbrand.test",
        first_name="Yusuf",
        last_name="Karim",
        course_one_topic_ids=(BEFORE_YOU_DRIVE_ID, LOAD_LIMITS_ID),
        course_three_topic_ids=COLD_STORE_TOPIC_IDS[:2],
        wrong_answers={DAMAGED_GOODS_QUESTION_ID: ("Back on the shelf",)},
    ),
    CohortLearner(
        email="ingrid.olsen@yourbrand.test",
        first_name="Ingrid",
        last_name="Olsen",
        course_one_topic_ids=(
            BEFORE_YOU_DRIVE_ID,
            LOAD_LIMITS_ID,
            CHARGING_THE_BATTERY_ID,
        ),
        course_three_topic_ids=COLD_STORE_TOPIC_IDS[:6],
        wrong_answers={},
    ),
    CohortLearner(
        email="thandi.nkosi@yourbrand.test",
        first_name="Thandi",
        last_name="Nkosi",
        course_one_topic_ids=(),
        course_three_topic_ids=(),
        wrong_answers={DAMAGED_GOODS_QUESTION_ID: ("Back on the shelf",)},
    ),
]


def _placement(course: Course, child_id: UUID) -> ContentCollectionItem:
    """The placement of the content with this uuid in `course`, retired or not."""
    for item in _placements(course):
        if item.child_id == child_id:
            return item
    raise click.ClickException(f"No item {child_id} placed in '{course.slug}'.")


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


def _complete_topics(
    record: CourseProgress, course: Course, topic_ids: tuple[UUID, ...]
) -> None:
    for topic_id in topic_ids:
        _complete_topic(record, _placement(course, topic_id))


def _enrol_fresh_learner(
    person: tuple[str, str, str],
    course: Course,
    site: Site,
    organisation: Organisation,
) -> User:
    email, first_name, last_name = person
    user, _created = _get_or_create_user(site, email, first_name, last_name)
    _register(user, course, site, organisation=organisation)
    return user


def _write_fresh_learner_work(user: User, course: Course) -> None:
    _complete_topics(_record_for(user, course), course, (RECEIVING_DELIVERIES_ID,))
    quiz = _stock_quiz(course)
    if FormProgress.objects.filter(user=user, form=quiz).exists():
        click.secho(
            f"{user.email} already has a sitting of '{quiz.title}'; clear it with "
            "qa_clear_form_sittings before testing a first sitting.",
            fg="yellow",
        )


def _enrol_cohort_learner(spec: CohortLearner, cohort: Cohort, site: Site) -> User:
    user, _created = _get_or_create_user(
        site, spec.email, spec.first_name, spec.last_name
    )
    _add_member(user, cohort, site)
    return user


def _write_cohort_learner_work(
    spec: CohortLearner, user: User, content: SeedOwnedContent, site: Site
) -> FormProgress:
    _complete_topics(
        _record_for(user, content.course_one),
        content.course_one,
        spec.course_one_topic_ids,
    )
    _complete_topics(
        _record_for(user, content.course_three),
        content.course_three,
        spec.course_three_topic_ids,
    )
    return _sit_quiz_before_retirement(
        user,
        content.course_two,
        _stock_quiz(content.course_two),
        _question_texts(spec.wrong_answers),
        site,
    )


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
    """Seed three courses and learners, then retire part of the content."""
    site = _get_site(site_name)
    content = build_seed_owned_content(site)
    organisation = ensure_your_brand_organisation(site)
    cohort = _get_or_create_cohort(site, organisation)
    for course in content.courses:
        _register_cohort(cohort, course, site)
    # Registrations create the progress records on commit, so they are made first.
    fresh = [
        _enrol_fresh_learner(person, content.course_two, site, organisation)
        for person in FRESH_LEARNERS
    ]
    members = [_enrol_cohort_learner(spec, cohort, site) for spec in COHORT_LEARNERS]
    with written_before_retirement(content.courses):
        for user in fresh:
            _write_fresh_learner_work(user, content.course_two)
        seated = [
            (user, _write_cohort_learner_work(spec, user, content, site))
            for spec, user in zip(COHORT_LEARNERS, members, strict=True)
        ]
    retired_at = apply_shared_retirement(content)

    click.secho("\n--- Retire walkthrough QA data ---", fg="cyan", bold=True)
    click.secho(f"Site: {site.name} ({site.domain}) [id {site.pk}]", fg="cyan")
    click.secho(
        "Courses: "
        + ", ".join(f"'{course.title}'" for course in content.courses)
        + f"\nRetired at {retired_at}: course '{content.course_three.title}' and "
        "everything in it, the topic 'Charging the Battery', the question "
        "'Where do damaged goods go?' with its options, and the option "
        "'As high as the racking allows'.",
        fg="cyan",
    )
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
