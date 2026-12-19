"""Seed the browser-QA scenario for giving learners extra quiz attempts.

Creates on one site (default: FORCE_SITE_NAME, else DemoDev), in the Your Brand organisation:

1. Course "Ground school refresher" with four quizzes, each with a pass mark
   of 80%:

   ============================  ============  ===================
   Quiz                          max_attempts  retry_wait_minutes
   ============================  ============  ===================
   Navigation assessment         2             none
   Meteorology assessment        3             [60]
   Air law assessment            0             [60]
   Human performance assessment  2             none
   ============================  ============  ===================

2. Cohort "Ground school refresher cohort", registered on the course, with these
   learners (every password equals the email):

   * Sam Dlamini -- failed Navigation assessment twice: 2 of 2 used.
   * Wren Fraser -- failed Meteorology assessment once, a minute ago, and
     Air law assessment once.
   * Pat Nkosi -- passed Navigation assessment on the first sitting.
   * Gail Peters -- failed Navigation assessment twice, was given 3 extra attempts, then
     failed once more (2 unused); failed Human performance assessment once.
   * Rae Jacobs -- failed Navigation assessment twice, was given 1 extra attempt,
     then had the course restarted.
   * Stan Naidoo -- an organisation admin who is also a learner in the cohort,
     at 2 of 2 used on Navigation assessment.

3. Vic Moyo, a staff member whose role cannot change learner
   registrations.

The admin (demodev@email.com) gives the extra attempts and restarts the course.
Sittings are real ``FormProgress`` rows made by the helpers in
``qa_seed_attempt_status``.

Audit entries are append-only, so a second run writes nothing: when the course, the
cohort and every person already exist it reports that the scenario is already seeded.
A run that finds only some of them deletes what it owns and builds it again in the
same transaction.

Usage:
    uv run python manage.py qa_create_extra_attempts_scenario
    uv run python manage.py qa_create_extra_attempts_scenario --site-name DemoDev
"""

from datetime import timedelta
from typing import cast

import djclick as click

from django.contrib.sites.models import Site
from django.db import transaction
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.form_engine.models import Form, FormProgress
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.utils import (
    ensure_staff_member,
    register_cohort_for_course,
)
from freedom_ls.learner_progress.extra_attempts import give_extra_attempts
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import course_progress_for
from freedom_ls.learner_progress.utils import (
    ensure_course_progress_records_for_cohort_registration,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _collection_item_for,
    _get_site,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_seed_attempt_status import (
    ADMIN_EMAIL,
    PersonSpec,
    QuizSpec,
    SittingSpec,
    create_quiz,
    create_user,
    file_path_for,
    report_delete,
    sit,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation
from freedom_ls.role_based_permissions.utils import assign_object_role

PASS_MARK = 80
SLUG_PREFIX = "ground-school-refresher"
COURSE_TITLE = "Ground school refresher"
COURSE_SLUG = "ground-school-refresher"
COHORT_NAME = "Ground school refresher cohort"
REASON = "Extra attempts scenario"


def _quiz(
    label: str, title: str, max_attempts: int, retry_wait_minutes: tuple[int, ...] = ()
) -> QuizSpec:
    return QuizSpec(
        label,
        title,
        max_attempts,
        retry_wait_minutes,
        pass_mark=PASS_MARK,
        slug_prefix=SLUG_PREFIX,
    )


CAPPED = _quiz("capped", "Navigation assessment", 2)
CAPPED_WITH_WAIT = _quiz("capped-wait", "Meteorology assessment", 3, (60,))
WAIT_ONLY = _quiz("wait-only", "Air law assessment", 0, (60,))
SECOND_CAPPED = _quiz("second-capped", "Human performance assessment", 2)
QUIZZES = (CAPPED, CAPPED_WITH_WAIT, WAIT_ONLY, SECOND_CAPPED)


def _person(first_name: str, last_name: str) -> PersonSpec:
    return PersonSpec(
        f"{first_name.lower()}.{last_name.lower()}@yourbrand.test",
        first_name,
        last_name,
    )


SPENT = _person("Sam", "Dlamini")
WAITING = _person("Wren", "Fraser")
PASSED = _person("Pat", "Nkosi")
GIVEN = _person("Gail", "Peters")
RESTARTED = _person("Rae", "Jacobs")
STAFF = _person("Stan", "Naidoo")
VIEWER = _person("Vic", "Moyo")
LEARNERS = (SPENT, WAITING, PASSED, GIVEN, RESTARTED, STAFF)
PEOPLE = (*LEARNERS, VIEWER)


def _sitting(
    person: PersonSpec,
    quiz: QuizSpec,
    passed: bool,
    days_before: int,
    took_minutes: int = 6,
) -> SittingSpec:
    return SittingSpec(
        person,
        quiz,
        passed,
        timedelta(days=days_before),
        timedelta(minutes=took_minutes),
    )


def _two_failures(person: PersonSpec) -> tuple[SittingSpec, ...]:
    return (
        _sitting(person, CAPPED, False, 5),
        _sitting(person, CAPPED, False, 4),
    )


SITTINGS_BEFORE_ACTIONS = (
    *_two_failures(SPENT),
    SittingSpec(WAITING, CAPPED_WITH_WAIT, False, took=timedelta(minutes=5)),
    SittingSpec(WAITING, WAIT_ONLY, False, took=timedelta(minutes=4)),
    _sitting(PASSED, CAPPED, True, 3),
    *_two_failures(GIVEN),
    *_two_failures(RESTARTED),
    *_two_failures(STAFF),
)
SITTINGS_AFTER_GIVE = (
    _sitting(GIVEN, CAPPED, False, 2),
    _sitting(GIVEN, SECOND_CAPPED, False, 1),
)


def _refuse_emails_taken_on_another_site(site: Site) -> None:
    """Stop before anything changes when an email belongs to a user on another
    site: email is unique across sites, so the user could not be created, and
    deleting it would destroy another site's data."""
    taken = sorted(
        User._base_manager.filter(email__in=[person.email for person in PEOPLE])
        .exclude(site=site)
        .values_list("email", flat=True)
    )
    if taken:
        raise click.ClickException(
            f"These emails belong to users on another site: {', '.join(taken)}."
        )


def _is_seeded(site: Site) -> bool:
    """Whether the course, the cohort and every person a previous run made all exist."""
    emails = [person.email for person in PEOPLE]
    return (
        Course._base_manager.filter(site=site, slug=COURSE_SLUG).exists()
        and Cohort._base_manager.filter(site=site, name=COHORT_NAME).exists()
        and User._base_manager.filter(site=site, email__in=emails).count()
        == len(emails)
    )


def _teardown(site: Site) -> None:
    """Delete every record a previous run made, children before PROTECTed parents."""
    click.secho("Removing the previous run's records", fg="yellow")
    courses = Course._base_manager.filter(site=site, slug=COURSE_SLUG)
    forms = Form._base_manager.filter(
        site=site, slug__in=[quiz.slug for quiz in QUIZZES]
    )
    report_delete("sittings", FormProgress._base_manager.filter(form__in=forms))
    report_delete(
        "course progress", CourseProgress._base_manager.filter(course__in=courses)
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
    report_delete(
        "users",
        User._base_manager.filter(
            site=site, email__in=[person.email for person in PEOPLE]
        ),
    )


def _create_course(site: Site) -> tuple[Course, dict[str, Form]]:
    course = cast(
        Course,
        CourseFactory(
            title=COURSE_TITLE,
            slug=COURSE_SLUG,
            description="A course for giving learners extra quiz attempts.",
            file_path=file_path_for("courses", f"{COURSE_SLUG}.md"),
            site=site,
        ),
    )
    forms: dict[str, Form] = {}
    for order, spec in enumerate(QUIZZES):
        forms[spec.label] = create_quiz(spec, site)
        ContentCollectionItemFactory(
            collection_object=course,
            child_object=forms[spec.label],
            order=order,
            site=site,
        )
    return course, forms


@click.command()
@seed_site_name_option(help="Site name to create the data on.")
def command(site_name: str) -> None:
    """Seed the extra attempts QA course, cohort, learners and sittings."""
    site = _get_site(site_name)
    _pin_current_site(site)
    with _site_context(site), transaction.atomic():
        _refuse_emails_taken_on_another_site(site)
        if _is_seeded(site):
            click.echo(
                f"The extra attempts scenario is already seeded on {site.name}: "
                f"{COURSE_SLUG!r} exists and audit entries are append-only."
            )
            return
        _teardown(site)
        _seed_and_report(site)


def _seed_and_report(site: Site) -> None:
    organisation = ensure_your_brand_organisation(site)
    admin = User.objects.get(email=ADMIN_EMAIL)
    course, forms = _create_course(site)
    users = {
        person.email: create_user(person, site, password=person.email)
        for person in PEOPLE
    }
    learners = {
        person.email: cast(
            Learner,
            LearnerFactory(
                user=users[person.email], organisation=organisation, site=site
            ),
        )
        for person in LEARNERS
    }
    cohort = cast(
        Cohort, CohortFactory(name=COHORT_NAME, organisation=organisation, site=site)
    )
    for learner in learners.values():
        CohortMembershipFactory(learner=learner, cohort=cohort, site=site)
    register_cohort_for_course(cohort, course, actor=admin)
    # Registrations mint their course progress records on commit, which this
    # transaction only reaches after the sittings that need them; ensuring
    # them now is idempotent, so the on-commit fan-out then finds them made.
    ensure_course_progress_records_for_cohort_registration(
        CohortCourseRegistration.objects.get(cohort=cohort, course=course)
    )

    recent = timezone.now().replace(microsecond=0) - timedelta(minutes=1)

    def sit_all(specs: tuple[SittingSpec, ...]) -> None:
        for spec in specs:
            sit(
                spec,
                users[spec.person.email],
                course,
                forms[spec.quiz.label],
                recent,
                site,
            )

    sit_all(SITTINGS_BEFORE_ACTIONS)
    _give(course, users[GIVEN.email], 3, admin)
    sit_all(SITTINGS_AFTER_GIVE)
    _give(course, users[RESTARTED.email], 1, admin)
    restart_course(learners[RESTARTED.email], course, actor=admin, reason=REASON)

    for person, role, scope in (
        (STAFF, "organisation_admin", organisation),
        (VIEWER, "cohort_viewer", cohort),
    ):
        ensure_staff_member(users[person.email], organisation)
        assign_object_role(users[person.email], scope, role, assigned_by=admin)

    _report(site, organisation, course, cohort, learners)


def _give(course: Course, user: User, count: int, admin: User) -> None:
    """Give `count` extra attempts at the first quiz on the learner's current run."""
    record = course_progress_for(user, course)
    if record is None:
        raise click.ClickException(f"{user.email} has no record on {course.slug}.")
    give_extra_attempts(
        record,
        _collection_item_for(course, Form.objects.get(slug=CAPPED.slug)),
        actor=admin,
        count=count,
        reason=REASON,
        start_now=False,
        expected_course_progress_id=record.pk,
    )


def _report(
    site: Site,
    organisation: Organisation,
    course: Course,
    cohort: Cohort,
    learners: dict[str, Learner],
) -> None:
    educator = f"/educator/organisations/{organisation.slug}"
    click.secho("\n--- Extra attempts data ---", fg="cyan", bold=True)
    click.echo(f"Site: {site.name} ({site.domain}) [id {site.pk}]")
    click.echo(f"Organisation: {organisation.name} slug={organisation.slug}")
    click.echo(f"Course: '{course.title}' pk={course.pk}")
    click.echo(f"Cohort: '{cohort.name}' pk={cohort.pk} {educator}/cohorts/{cohort.pk}")
    for person in PEOPLE:
        click.secho(f"\n{person.email} / {person.email}", fg="green")
        learner = learners.get(person.email)
        if learner is None:
            click.echo("  staff member, not a learner")
            continue
        record = course_progress_for(learner.user, course)
        if record is not None:
            click.echo(f"  learner course page: {educator}/learner-courses/{record.pk}")
        latest = (
            FormProgress.objects.filter(
                user=learner.user,
                course_attempt__course_progress__course=course,
                completed_time__isnull=False,
            )
            .order_by("-completed_time")
            .first()
        )
        if latest is not None:
            click.echo(f"  latest review page: {educator}/quiz-attempts/{latest.pk}")
