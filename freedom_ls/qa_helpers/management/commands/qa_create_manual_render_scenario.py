"""Seed the browser-QA scenario for the user manual render bugs.

Builds, in organisation "QA Render Org" (slug ``qa-render-org``) on one site
(default: FORCE_SITE_NAME, else DemoDev), with the admin (demodev@email.com)
as its organisation admin. Every password equals the user's email.

1. Cohorts QA North, QA South, QA East and QA West. Course "QA Progress
   Course" (a topic, then a quiz allowing one attempt with a 50% pass mark),
   registered to QA North Cohort.
2. Two long-titled courses, each with one topic. Six learners with ordinary
   names and ~30-character emails, each in QA North and QA South and
   individually registered for both long-titled courses. "Long Email
   Learner", with a 60+ character email, in QA North.
3. In QA North, on QA Progress Course: Failed Only (one failed sitting, no
   attempts left), Opened Only (topic opened), No Records (no topic or quiz
   progress), Halfway (topic completed, quiz not sat).
4. Sipho Move, whose History is written through the real services: added to
   QA North; moved North -> South ("Changed shift"); moved South -> East
   ("Relocated"); given one extra attempt on the quiz; added to QA North again.
5. Staff with role assignments: North Admin (cohort_admin, QA North), East
   Admin (cohort_admin, QA East), Unrelated Admin (cohort_admin, QA West),
   North Viewer (cohort_viewer, QA North).
6. Quiet Learner in QA North, whose only History entry is an extra attempt.

Audit entries are append-only, so this does not run twice: when the
organisation already holds "QA North Cohort" it reports what exists and stops.

Usage:
    uv run python manage.py qa_create_manual_render_scenario
    uv run python manage.py qa_create_manual_render_scenario --site-name DemoDev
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
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import (
    add_to_cohort,
    move_between_cohorts,
    register_for_course,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
)
from freedom_ls.learner_management.utils import (
    ensure_staff_member,
    register_cohort_for_course,
)
from freedom_ls.learner_progress.extra_attempts import give_extra_attempts
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.learner_progress.utils import (
    ensure_course_progress_records_for_cohort_registration,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _collection_item_for,
    _get_site,
    _record_for,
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
    sit,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.role_based_permissions.utils import assign_object_role

ORGANISATION_NAME = "QA Render Org"
ORGANISATION_SLUG = "qa-render-org"
NORTH = "QA North Cohort"
SOUTH = "QA South Cohort"
EAST = "QA East Cohort"
WEST = "QA West Cohort"
COHORT_NAMES = (NORTH, SOUTH, EAST, WEST)

PROGRESS_COURSE_TITLE = "QA Progress Course"
PROGRESS_TOPIC_TITLE = "QA Progress Topic"
QUIZ = QuizSpec(
    "progress", "QA Progress Quiz", 1, pass_mark=50, slug_prefix="qa-render"
)
LONG_COURSE_TITLES = (
    "Workplace Health and Safety Fundamentals 2027",
    "Introduction to Customer Service Excellence 2027",
)

ORDINARY_LEARNERS = (
    PersonSpec("thabo.mokoena@example-mail.test", "Thabo", "Mokoena"),
    PersonSpec("lerato.dlamini@example-mail.test", "Lerato", "Dlamini"),
    PersonSpec("pieter.botha@example-mail.test", "Pieter", "Botha"),
    PersonSpec("ayesha.patel@example-mail.test", "Ayesha", "Patel"),
    PersonSpec("nomsa.khumalo@example-mail.test", "Nomsa", "Khumalo"),
    PersonSpec("johan.pretorius@example-mail.test", "Johan", "Pretorius"),
)
LONG_EMAIL = PersonSpec(
    "long.email.learner.with.a.very.long.address@example-mail-domain.test",
    "Long Email",
    "Learner",
)
FAILED_ONLY = PersonSpec("failed.only@qa.test", "Failed", "Only")
OPENED_ONLY = PersonSpec("opened.only@qa.test", "Opened", "Only")
NO_RECORDS = PersonSpec("no.records@qa.test", "No", "Records")
HALFWAY = PersonSpec("halfway@qa.test", "Half", "Way")
SIPHO = PersonSpec("sipho.move@qa.test", "Sipho", "Move")
QUIET = PersonSpec("quiet.learner@qa.test", "Quiet", "Learner")
STAFF = (
    (PersonSpec("north.admin@qa.test", "North", "Admin"), "cohort_admin", NORTH),
    (PersonSpec("east.admin@qa.test", "East", "Admin"), "cohort_admin", EAST),
    (
        PersonSpec("unrelated.admin@qa.test", "Unrelated", "Admin"),
        "cohort_admin",
        WEST,
    ),
    (PersonSpec("north.viewer@qa.test", "North", "Viewer"), "cohort_viewer", NORTH),
)
NORTH_PROGRESS_LEARNERS = (FAILED_ONLY, OPENED_ONLY, NO_RECORDS, HALFWAY)
PEOPLE = (
    *ORDINARY_LEARNERS,
    LONG_EMAIL,
    *NORTH_PROGRESS_LEARNERS,
    SIPHO,
    QUIET,
    *(person for person, _role, _cohort in STAFF),
)


def _refuse_emails_taken(site: Site) -> None:
    taken = sorted(
        User._base_manager.filter(
            email__in=[person.email for person in PEOPLE]
        ).values_list("email", flat=True)
    )
    if taken:
        raise click.ClickException(
            f"These emails already belong to users: {', '.join(taken)}."
        )


def _course_with_topic(
    site: Site, title: str, topic_title: str
) -> tuple[Course, Topic]:
    course = cast(
        Course,
        CourseFactory(
            title=title,
            description=f"QA render course: {title}.",
            file_path=file_path_for("qa-render", "courses", f"{title}.md"),
            site=site,
        ),
    )
    topic = cast(
        Topic,
        TopicFactory(
            title=topic_title,
            content="A short topic so the course has something to read.",
            file_path=file_path_for("qa-render", "topics", f"{topic_title}.md"),
            site=site,
        ),
    )
    ContentCollectionItemFactory(
        collection_object=course, child_object=topic, order=0, site=site
    )
    return course, topic


def _learner(organisation: Organisation, person: PersonSpec) -> Learner:
    user = create_user(person, organisation.site, password=person.email)
    return cast(
        Learner,
        LearnerFactory(user=user, organisation=organisation, site=organisation.site),
    )


def _north_record(
    learner: Learner, registration: CohortCourseRegistration
) -> CourseProgress:
    """The learner's record under QA North's registration, which stays after
    they leave the cohort."""
    ensure_course_progress_records_for_cohort_registration(registration)
    return CourseProgress._base_manager.get(
        learner=learner, cohort_registration=registration
    )


def _give_one(
    record: CourseProgress, course: Course, form: Form, admin: User, reason: str
) -> None:
    give_extra_attempts(
        record,
        _collection_item_for(course, form),
        actor=admin,
        count=1,
        reason=reason,
        start_now=False,
        expected_course_progress_id=record.pk,
    )


@click.command()
@seed_site_name_option(help="Site name to create the data on.")
def command(site_name: str) -> None:
    """Seed the manual render QA organisation, cohorts, courses and people."""
    site = _get_site(site_name)
    _pin_current_site(site)
    with _site_context(site):
        organisation = Organisation._base_manager.filter(
            site=site, slug=ORGANISATION_SLUG
        ).first()
        if (
            organisation is not None
            and Cohort._base_manager.filter(
                organisation=organisation, name=NORTH
            ).exists()
        ):
            click.secho("Scenario already exists; nothing created.", fg="yellow")
            _report(site, organisation)
            return
        with transaction.atomic():
            _refuse_emails_taken(site)
            organisation = _seed(site, organisation)
        _report(site, organisation)


def _seed(site: Site, organisation: Organisation | None) -> Organisation:
    admin = User._base_manager.get(email=ADMIN_EMAIL, site=site)
    if organisation is None:
        organisation = cast(
            Organisation,
            OrganisationFactory(
                site=site, name=ORGANISATION_NAME, slug=ORGANISATION_SLUG
            ),
        )
    ensure_staff_member(admin, organisation)
    assign_object_role(admin, organisation, "organisation_admin", assigned_by=admin)

    cohorts = {
        name: cast(
            Cohort,
            CohortFactory(site=site, organisation=organisation, name=name),
        )
        for name in COHORT_NAMES
    }
    north = cohorts[NORTH]

    course, topic = _course_with_topic(
        site, PROGRESS_COURSE_TITLE, PROGRESS_TOPIC_TITLE
    )
    quiz = create_quiz(QUIZ, site)
    ContentCollectionItemFactory(
        collection_object=course, child_object=quiz, order=1, site=site
    )
    register_cohort_for_course(north, course, actor=admin)
    north_registration = CohortCourseRegistration._base_manager.get(
        cohort=north, course=course
    )
    long_courses = [
        _course_with_topic(site, title, f"{title}: Introduction")[0]
        for title in LONG_COURSE_TITLES
    ]

    # 2. Ordinary learners in North and South, on both long courses.
    for person in ORDINARY_LEARNERS:
        learner = _learner(organisation, person)
        add_to_cohort(learner, north, actor=admin)
        add_to_cohort(learner, cohorts[SOUTH], actor=admin)
        for long_course in long_courses:
            register_for_course(learner, long_course, actor=admin)
    add_to_cohort(_learner(organisation, LONG_EMAIL), north, actor=admin)

    # 3. Progress states on QA Progress Course.
    progress_learners = {
        person.email: _learner(organisation, person)
        for person in NORTH_PROGRESS_LEARNERS
    }
    for learner in progress_learners.values():
        add_to_cohort(learner, north, actor=admin)
    ensure_course_progress_records_for_cohort_registration(north_registration)
    topic_item = _collection_item_for(course, topic)
    for person, complete in ((OPENED_ONLY, False), (HALFWAY, True)):
        record = _record_for(progress_learners[person.email].user, course)
        progress = TopicProgress._base_manager.create(
            site=site, course_progress=record, collection_item=topic_item, topic=topic
        )
        if complete:
            progress.complete_time = timezone.now()
            # save() fires the signal that recalculates the record's percentage.
            progress.save()
    recent = timezone.now().replace(microsecond=0) - timedelta(minutes=1)
    sit(
        SittingSpec(FAILED_ONLY, QUIZ, False, timedelta(hours=2)),
        progress_learners[FAILED_ONLY.email].user,
        course,
        quiz,
        recent,
        site,
    )

    # 4. Sipho's History, in order, through the real services.
    sipho = _learner(organisation, SIPHO)
    add_to_cohort(sipho, north, actor=admin)
    sipho_record = _north_record(sipho, north_registration)
    move_between_cohorts(
        sipho, north, cohorts[SOUTH], actor=admin, reason="Changed shift"
    )
    move_between_cohorts(
        sipho, cohorts[SOUTH], cohorts[EAST], actor=admin, reason="Relocated"
    )
    _give_one(sipho_record, course, quiz, admin, "Missed the exam through illness")
    add_to_cohort(sipho, north, actor=admin)

    # 5. Staff, through role assignments.
    for person, role, cohort_name in STAFF:
        user = create_user(person, site, password=person.email)
        ensure_staff_member(user, organisation)
        assign_object_role(user, cohorts[cohort_name], role, assigned_by=admin)

    # 6. Quiet Learner: a membership with no History entry, then one give.
    quiet = _learner(organisation, QUIET)
    CohortMembershipFactory(learner=quiet, cohort=north, site=site)
    _give_one(
        _north_record(quiet, north_registration), course, quiz, admin, "Late joiner"
    )
    return organisation


def _report(site: Site, organisation: Organisation) -> None:
    educator = f"/educator/organisations/{organisation.slug}"
    click.secho("\n--- Manual render QA data ---", fg="cyan", bold=True)
    click.echo(f"Site: {site.name} ({site.domain}) [id {site.pk}]")
    click.echo(f"Organisation: {organisation.name} slug={organisation.slug}")
    for cohort in Cohort._base_manager.filter(
        organisation=organisation, name__in=COHORT_NAMES
    ).order_by("name"):
        members = CohortMembership._base_manager.filter(cohort=cohort).count()
        click.echo(
            f"Cohort '{cohort.name}' pk={cohort.pk} members={members} "
            f"{educator}/cohorts/{cohort.pk}"
        )
    for course in Course._base_manager.filter(
        site=site, title__in=(PROGRESS_COURSE_TITLE, *LONG_COURSE_TITLES)
    ):
        click.echo(f"Course '{course.title}' pk={course.pk} slug={course.slug}")
    for person in PEOPLE:
        learner = (
            Learner._base_manager.filter(
                organisation=organisation, user__email=person.email
            )
            .select_related("user")
            .first()
        )
        where = (
            f"learner pk={learner.pk} {educator}/learners/{learner.pk}"
            if learner
            else "staff"
        )
        click.echo(
            f"{person.first_name} {person.last_name} <{person.email}> "
            f"password={person.email} {where}"
        )
