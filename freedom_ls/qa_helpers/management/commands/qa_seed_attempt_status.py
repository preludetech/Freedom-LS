"""Seed the browser-QA scenario for the educator attempt status work: the
Attempts cell, the No attempts left at-risk flag and the attempt review page's
current standing.

Creates on one site (default: FORCE_SITE_NAME, else DemoDev), in the site's default organisation:

1. Course "Flight deck procedures", placing six quizzes in order, each with a pass
   mark of 50%:

   =========================  ============  ===================
   Quiz                       max_attempts  retry_wait_minutes
   =========================  ============  ===================
   Instrument interpretation  3             none
   Radio procedures           3             [600]
   Pre-flight checks          3             none
   Emergency procedures       1             none
   Annual recertification     0             [600]
   Aviation safety awareness  0             none
   =========================  ============  ===================

2. Course "Aviation safety basics": one topic ("Reporting safety concerns"), no quiz.
3. Cohort "Flight deck procedures intake", registered on Flight deck procedures.
4. Three learners in the cohort (password ``testpass123``, email verified):

   * Zinhle Mabuza -- also registered individually on Aviation safety basics;
     Instrument interpretation 3 failed, Radio procedures 1 failed a minute
     ago, Pre-flight checks 2 failed, Emergency procedures 1 passed, Annual
     recertification 1 failed a minute ago, Aviation safety awareness 2 failed.
   * Marcus Whitfield -- one passed sitting at Pre-flight checks.
   * Priya Venkat -- one failed sitting at Radio procedures a minute ago.

5. The admin (demodev@email.com) as organisation admin of the default
   organisation.

Every sitting is a real ``FormProgress`` with its ``CourseFormAttempt``: opened
with ``get_or_create_incomplete`` (the call ``start_attempt`` makes), served
its paper, answered, finished with ``FormProgress.complete()`` so the score is
the one the product writes, then backdated. A failed sitting answers every
question wrongly (0%), a passed one every question rightly (100%).

Idempotent: each run first deletes everything it owns -- the two courses,
their quizzes and topic, every sitting and progress record on them, the cohort
and the three users -- and builds it again in the same transaction, so the
"a minute ago" sittings are always fresh and a failed run leaves the last one
in place.

Usage:
    uv run python manage.py qa_seed_attempt_status
    uv run python manage.py qa_seed_attempt_status --site-name DemoDev
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import cast

import djclick as click
from allauth.account.models import EmailAddress

from django.contrib.sites.models import Site
from django.db import transaction
from django.db.models import Model, QuerySet
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem, Course, Topic
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormProgress,
    FormQuestion,
    FormStrategy,
    QuestionAnswer,
    QuestionType,
)
from freedom_ls.form_engine.served_paper import ensure_served_paper
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.utils import register_cohort_for_course
from freedom_ls.learner_progress.attempts import get_or_create_incomplete
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.learner_progress.utils import (
    ensure_course_progress_record,
    ensure_course_progress_records_for_cohort_registration,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _collection_item_for,
    _get_site,
    _item_index,
    _record_for,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.site_aware_models.time_zones import site_time_zone

ADMIN_EMAIL = "demodev@email.com"
PASSWORD = "testpass123"  # noqa: S105  # pragma: allowlist secret  # dev-only QA credential
PASS_MARK = 50
FILE_PATH_ROOT = "qa/attempt_status"

ATTEMPT_COURSE_TITLE = "Flight deck procedures"
ATTEMPT_COURSE_SLUG = "flight-deck-procedures"
PLAIN_COURSE_TITLE = "Aviation safety basics"
PLAIN_COURSE_SLUG = "aviation-safety-basics"
PLAIN_TOPIC_TITLE = "Reporting safety concerns"
PLAIN_TOPIC_SLUG = "reporting-safety-concerns"
COHORT_NAME = "Flight deck procedures intake"


@dataclass(frozen=True)
class QuizSpec:
    label: str
    title: str
    max_attempts: int
    retry_wait_minutes: tuple[int, ...] = ()
    pass_mark: int = PASS_MARK
    slug_prefix: str = ATTEMPT_COURSE_SLUG

    @property
    def slug(self) -> str:
        return f"{self.slug_prefix}-{self.label}-quiz"


SPENT = QuizSpec("instruments", "Instrument interpretation", 3)
WAITING = QuizSpec("radio", "Radio procedures", 3, (600,))
OPEN = QuizSpec("checks", "Pre-flight checks", 3)
PASSED_ON_LAST = QuizSpec("emergency", "Emergency procedures", 1)
WAIT_ONLY = QuizSpec("recertification", "Annual recertification", 0, (600,))
UNLIMITED = QuizSpec("safety", "Aviation safety awareness", 0)
QUIZZES = (SPENT, WAITING, OPEN, PASSED_ON_LAST, WAIT_ONLY, UNLIMITED)

# (question, correct option, wrong options) -- the same two questions on every quiz.
QUESTIONS = (
    (
        "Which instrument shows the aircraft's altitude?",
        "Altimeter",
        ("Airspeed indicator", "Heading indicator"),
    ),
    (
        "Which squawk code signals a radio failure?",
        "7600",
        ("7700", "7500"),
    ),
)


@dataclass(frozen=True)
class PersonSpec:
    email: str
    first_name: str
    last_name: str


ASHA = PersonSpec("zinhle.mabuza@yourbrand.test", "Zinhle", "Mabuza")
BEN = PersonSpec("marcus.whitfield@yourbrand.test", "Marcus", "Whitfield")
CARA = PersonSpec("priya.venkat@yourbrand.test", "Priya", "Venkat")
PEOPLE = (ASHA, BEN, CARA)


@dataclass(frozen=True)
class SittingSpec:
    """One completed sitting: who, where, the verdict, and when it finished
    (an offset back from the run's "a minute ago" instant)."""

    person: PersonSpec
    quiz: QuizSpec
    passed: bool
    before_recent: timedelta = timedelta(0)
    took: timedelta = timedelta(minutes=7)


SITTINGS = (
    SittingSpec(ASHA, SPENT, False, timedelta(days=9, hours=2), timedelta(minutes=9)),
    SittingSpec(ASHA, SPENT, False, timedelta(days=8, hours=5), timedelta(minutes=6)),
    SittingSpec(ASHA, SPENT, False, timedelta(days=7, hours=3), timedelta(minutes=8)),
    SittingSpec(ASHA, WAITING, False),
    SittingSpec(ASHA, OPEN, False, timedelta(days=5, hours=4), timedelta(minutes=11)),
    SittingSpec(ASHA, OPEN, False, timedelta(days=4, hours=1), timedelta(minutes=5)),
    SittingSpec(
        ASHA, PASSED_ON_LAST, True, timedelta(days=6, hours=6), timedelta(minutes=10)
    ),
    SittingSpec(ASHA, WAIT_ONLY, False, took=timedelta(minutes=4)),
    SittingSpec(
        ASHA, UNLIMITED, False, timedelta(days=3, hours=2), timedelta(minutes=7)
    ),
    SittingSpec(
        ASHA, UNLIMITED, False, timedelta(days=2, hours=7), timedelta(minutes=6)
    ),
    SittingSpec(BEN, OPEN, True, timedelta(days=1, hours=3), timedelta(minutes=8)),
    SittingSpec(CARA, WAITING, False, took=timedelta(minutes=5)),
)


def file_path_for(*parts: str) -> str:
    """A plausible source-file path; the admin requires one to save a row."""
    return "/".join([FILE_PATH_ROOT, *parts])


def report_delete(label: str, queryset: QuerySet[Model]) -> None:
    rows = list(queryset)
    for row in rows:
        click.echo(f"  removing {label} pk={row.pk} '{row}'")
    if rows:
        total, per_model = queryset.delete()
        click.echo(f"  -> {label}: {total} rows deleted {per_model}")


def _refuse_emails_taken_on_another_site(site: Site) -> None:
    """Stop before anything changes when a learner's email belongs to a user on
    another site: email is unique across sites, so seeding could not create the
    learner, and deleting that user would destroy another site's data."""
    emails = [person.email for person in PEOPLE]
    taken = sorted(
        User._base_manager.filter(email__in=emails)
        .exclude(site=site)
        .values_list("email", flat=True)
    )
    if taken:
        raise click.ClickException(
            f"These emails belong to users on another site: {', '.join(taken)}."
        )


def _teardown(site: Site) -> None:
    """Delete every record a previous run made, children before PROTECTed parents."""
    click.secho("Removing the previous run's records", fg="yellow")
    courses = Course._base_manager.filter(
        site=site, slug__in=(ATTEMPT_COURSE_SLUG, PLAIN_COURSE_SLUG)
    )
    forms = Form._base_manager.filter(
        site=site, slug__in=[quiz.slug for quiz in QUIZZES]
    )
    topics = Topic._base_manager.filter(site=site, slug=PLAIN_TOPIC_SLUG)
    emails = [person.email for person in PEOPLE]
    report_delete("sittings", FormProgress._base_manager.filter(form__in=forms))
    report_delete(
        "course progress", CourseProgress._base_manager.filter(course__in=courses)
    )
    report_delete(
        "topic progress", TopicProgress._base_manager.filter(topic__in=topics)
    )
    report_delete(
        "learner registrations",
        LearnerCourseRegistration._base_manager.filter(course__in=courses),
    )
    report_delete(
        "cohort registrations",
        CohortCourseRegistration._base_manager.filter(course__in=courses),
    )
    report_delete("cohorts", Cohort._base_manager.filter(site=site, name=COHORT_NAME))
    report_delete(
        "course items",
        ContentCollectionItem._base_manager.filter(
            collection_id__in=list(courses.values_list("pk", flat=True))
        ),
    )
    report_delete("courses", courses)
    report_delete("quizzes", forms)
    report_delete("topics", topics)
    report_delete("users", User._base_manager.filter(site=site, email__in=emails))


def create_quiz(spec: QuizSpec, site: Site) -> Form:
    form = cast(
        Form,
        FormFactory(
            title=spec.title,
            slug=spec.slug,
            strategy=FormStrategy.QUIZ,
            file_path=file_path_for(spec.slug, "form.md"),
            quiz_pass_percentage=spec.pass_mark,
            quiz_show_incorrect=True,
            max_attempts=spec.max_attempts,
            retry_wait_minutes=list(spec.retry_wait_minutes),
            site=site,
        ),
    )
    page_slug = f"{spec.slug}-page-1"
    page = cast(
        FormPage,
        FormPageFactory(
            form=form,
            title="Instruments and radio",
            slug=page_slug,
            file_path=file_path_for(spec.slug, f"{page_slug}.md"),
            order=1,
            site=site,
        ),
    )
    for order, (text, correct, wrong) in enumerate(QUESTIONS, start=1):
        question = cast(
            FormQuestion,
            FormQuestionFactory(
                form_page=page,
                question=text,
                type=QuestionType.MULTIPLE_CHOICE,
                required=True,
                file_path=file_path_for(spec.slug, page_slug, f"q{order}.md"),
                order=order,
                site=site,
            ),
        )
        for option_order, option_text in enumerate((correct, *wrong)):
            QuestionOptionFactory(
                question=question,
                text=option_text,
                value=str(option_order + 1),
                order=option_order,
                correct=option_text == correct,
                site=site,
            )
    return form


def _create_courses(site: Site) -> tuple[Course, dict[str, Form], Course, Topic]:
    attempt_course = cast(
        Course,
        CourseFactory(
            title=ATTEMPT_COURSE_TITLE,
            slug=ATTEMPT_COURSE_SLUG,
            description="Instruments, radio, checks and emergencies for new flight deck crew.",
            file_path=file_path_for("courses", f"{ATTEMPT_COURSE_SLUG}.md"),
            site=site,
        ),
    )
    forms: dict[str, Form] = {}
    for order, spec in enumerate(QUIZZES):
        forms[spec.label] = create_quiz(spec, site)
        ContentCollectionItemFactory(
            collection_object=attempt_course,
            child_object=forms[spec.label],
            order=order,
            site=site,
        )
    plain_course = cast(
        Course,
        CourseFactory(
            title=PLAIN_COURSE_TITLE,
            slug=PLAIN_COURSE_SLUG,
            description="How crew report a safety concern, and what happens next.",
            file_path=file_path_for("courses", f"{PLAIN_COURSE_SLUG}.md"),
            site=site,
        ),
    )
    topic = cast(
        Topic,
        TopicFactory(
            title=PLAIN_TOPIC_TITLE,
            slug=PLAIN_TOPIC_SLUG,
            content="Report a concern as soon as you notice it, through the safety reporting form.",
            file_path=file_path_for("topics", f"{PLAIN_TOPIC_SLUG}.md"),
            site=site,
        ),
    )
    ContentCollectionItemFactory(
        collection_object=plain_course, child_object=topic, order=0, site=site
    )
    return attempt_course, forms, plain_course, topic


def create_user(person: PersonSpec, site: Site, password: str = PASSWORD) -> User:
    user = cast(
        User,
        UserFactory(
            email=person.email,
            first_name=person.first_name,
            last_name=person.last_name,
            password=password,
            site=site,
        ),
    )
    EmailAddress.objects.update_or_create(
        user=user, email=user.email, defaults={"verified": True, "primary": True}
    )
    return user


def _answer_all(sitting: FormProgress, *, correctly: bool, site: Site) -> None:
    for question in FormQuestion.objects.filter(form_page__form=sitting.form):
        options = question.options.filter(correct=correctly).order_by("order")[:1]
        answer = cast(
            QuestionAnswer,
            QuestionAnswerFactory(form_progress=sitting, question=question, site=site),
        )
        answer.selected_options.set(options)


def sit(
    spec: SittingSpec,
    user: User,
    course: Course,
    form: Form,
    recent: datetime,
    site: Site,
) -> FormProgress:
    """One completed sitting through the product's attempt and completion code,
    then backdated to the spec's times."""
    record = _record_for(user, course)
    sitting = get_or_create_incomplete(record, _collection_item_for(course, form))
    ensure_served_paper(sitting)
    sitting.refresh_from_db()
    _answer_all(sitting, correctly=spec.passed, site=site)
    sitting.complete()
    completed = recent - spec.before_recent
    # start_time and last_updated_time are auto fields, so backdating goes
    # through the queryset.
    FormProgress._base_manager.filter(pk=sitting.pk).update(
        start_time=completed - spec.took,
        last_updated_time=completed,
        completed_time=completed,
    )
    sitting.refresh_from_db()
    if sitting.passed() != spec.passed:
        raise click.ClickException(
            f"{user.email} at '{form.title}' scored {sitting.quiz_percentage()}%, "
            f"expected {'a pass' if spec.passed else 'a fail'}."
        )
    return sitting


@click.command()
@seed_site_name_option(help="Site name to create the data on.")
def command(site_name: str) -> None:
    """Seed the flight deck courses, cohort, learners and sittings."""
    site = _get_site(site_name)
    _pin_current_site(site)
    with _site_context(site), transaction.atomic():
        _refuse_emails_taken_on_another_site(site)
        _teardown(site)
        _seed_and_report(site)


def _seed_and_report(site: Site) -> None:
    organisation = get_default_organisation(site)
    admin = User.objects.get(email=ADMIN_EMAIL)
    assign_object_role(admin, organisation, "organisation_admin", assigned_by=admin)

    attempt_course, forms, plain_course, _topic = _create_courses(site)
    users = {person.email: create_user(person, site) for person in PEOPLE}
    learners = {
        email: cast(
            Learner, LearnerFactory(user=user, organisation=organisation, site=site)
        )
        for email, user in users.items()
    }
    cohort = cast(
        Cohort, CohortFactory(name=COHORT_NAME, organisation=organisation, site=site)
    )
    for learner in learners.values():
        CohortMembershipFactory(learner=learner, cohort=cohort, site=site)
    register_cohort_for_course(cohort, attempt_course, actor=admin)
    plain_registration = cast(
        LearnerCourseRegistration,
        LearnerCourseRegistrationFactory(
            learner=learners[ASHA.email], course=plain_course, site=site
        ),
    )
    # Registrations mint their course progress records on commit, which this
    # transaction only reaches after the sittings that need them; ensuring
    # them now is idempotent, so the on-commit fan-out then finds them made.
    ensure_course_progress_records_for_cohort_registration(
        CohortCourseRegistration.objects.get(cohort=cohort, course=attempt_course)
    )
    ensure_course_progress_record(
        learners[ASHA.email], plain_course, plain_registration
    )

    recent = timezone.now().replace(microsecond=0) - timedelta(minutes=1)
    for spec in SITTINGS:
        sit(
            spec,
            users[spec.person.email],
            attempt_course,
            forms[spec.quiz.label],
            recent,
            site,
        )

    _report(site, organisation, attempt_course, plain_course, cohort, learners, recent)


def _report(
    site: Site,
    organisation: Organisation,
    attempt_course: Course,
    plain_course: Course,
    cohort: Cohort,
    learners: dict[str, Learner],
    recent: datetime,
) -> None:
    zone = site_time_zone(site)
    educator = f"/educator/organisations/{organisation.slug}"
    click.secho("\n--- Flight deck procedures data ---", fg="cyan", bold=True)
    click.echo(f"Site: {site.name} ({site.domain}) [id {site.pk}], zone {zone}")
    click.echo(f"Organisation: {organisation.name} slug={organisation.slug}")
    click.echo(
        f"Course: '{attempt_course.title}' pk={attempt_course.pk} "
        f"/courses/{attempt_course.slug}/"
    )
    for spec in QUIZZES:
        form = Form.objects.get(slug=spec.slug, site=site)
        index = _item_index(attempt_course, form)
        click.echo(
            f"  item {index}: '{form.title}' pk={form.pk} pass%={form.quiz_pass_percentage} "
            f"max_attempts={form.max_attempts} retry_wait_minutes={form.retry_wait_minutes}"
        )
    click.echo(
        f"Course: '{plain_course.title}' pk={plain_course.pk} /courses/{plain_course.slug}/"
    )
    click.echo(f"Cohort: '{cohort.name}' pk={cohort.pk} {educator}/cohorts/{cohort.pk}")
    click.echo(
        f"'A minute ago' instant: {recent.isoformat()} UTC = "
        f"{recent.astimezone(zone).isoformat()} {zone}"
    )
    for email, learner in learners.items():
        user = learner.user
        click.secho(
            f"\n{user.first_name} {user.last_name} | {email} / {PASSWORD} | "
            f"user pk={user.pk} | learner pk={learner.pk} | "
            f"{educator}/learners/{learner.pk}",
            fg="green",
        )
        sittings = FormProgress.objects.filter(
            user=user, course_attempt__course_progress__course=attempt_course
        ).select_related("form", "course_attempt__course_progress")
        for sitting in sittings.order_by("form__title", "completed_time"):
            completed = cast(datetime, sitting.completed_time)
            click.echo(
                f"  sitting {sitting.pk} '{sitting.form.title}' "
                f"{sitting.quiz_percentage()}% {'PASS' if sitting.passed() else 'FAIL'} "
                f"completed {completed.isoformat()} "
                f"record={sitting.course_attempt.course_progress.pk}"
            )
