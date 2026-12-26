"""Seed (or re-seed) the user manual flows on changing learners' deadlines and pausing courses.

Builds, on the named site, in ``Your Brand``:

* the superuser ``demodev@email.com`` (password = email), on the site;
* the site time zone ``Africa/Johannesburg`` (as ``qa_create_deadlines_seed`` sets it);
* the course "Route Driver Certificate": four topics and a quiz, with course-default
  deadlines of 7, 14, 21, 28 and 40 days after registration and a 60-day time limit. The
  seed owns it, so no demo content is needed;
* the cohort ``Route Drivers Intake``, registered for the course, with six learners:

  - ``daniel.moyo@yourbrand.test``: two topics completed, the third due in 11 days;
  - ``lindiwe.mabaso@yourbrand.test``: one topic completed, the second due in 4 days;
  - ``marco.ferreira@yourbrand.test``: one topic completed, and their own deadline for the
    quiz, 50 days after registration;
  - ``sofia.lindberg@yourbrand.test``: two topics completed;
  - ``hassan.idris@yourbrand.test``: one topic completed;
  - ``naomi.becker@yourbrand.test``: the course completed.

The cohort, and so every learner, registered ``REGISTERED_DAYS_AGO`` days ago.

Every run wipes these learners' records (with their pauses, extensions, deadline overrides
and completions), form sittings, registrations and memberships, and the cohort's deadlines,
then rebuilds the state above. Users are found by email and the cohort by name, so a re-run
makes no second copy.

Every learner's password is ``testpass123``.

Usage:
    uv run python manage.py qa_create_manual_deadline_changes [--site-name DemoDev]
"""

from __future__ import annotations

from datetime import timedelta

import djclick as click

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.db import transaction
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.deadlines.models import DeadlineKind, LearnerDeadlineOverride
from freedom_ls.deadlines.overrides import set_learner_deadline_override
from freedom_ls.deadlines.queries import canonical_beneath
from freedom_ls.deadlines.resolver import DeadlineValue
from freedom_ls.form_engine.models import FormProgress
from freedom_ls.learner_management.models import CohortCourseRegistration, Learner
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.signals import recalculate_progress_percentage
from freedom_ls.qa_helpers.management.commands.qa_create_deadlines_seed import (
    _delete,
    _ensure_time_zone,
    _get_site,
    _learner,
    _set_created_at,
    _wipe_enrolment,
)
from freedom_ls.qa_helpers.management.commands.qa_create_educator_deadlines_scenario import (
    SUPERUSER_EMAIL,
    Person,
    _clear_cohort_deadlines,
    _complete_everything,
    _ensure_person,
    _ensure_registered_cohort,
    _join,
    _remove_stray_memberships,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
)
from freedom_ls.qa_helpers.management.commands.qa_create_single_org_educator import (
    _ensure_user,
)
from freedom_ls.qa_helpers.management.commands.qa_set_item_completion import (
    _complete_topic,
)
from freedom_ls.qa_helpers.retirement_content import (
    CourseSpec,
    QuizSpec,
    _build_course,
    _id,
    _question,
    _topics,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation

COHORT_NAME = "Route Drivers Intake"
REGISTERED_DAYS_AGO = 10
TIME_LIMIT_DAYS = 60
#: Days after registration, for each item in course order.
ITEM_DUE_DAYS = (7, 14, 21, 28, 40)
QUIZ_OVERRIDE_DAYS = 50
QUIZ_OVERRIDE_REASON = "Away for training during the assessment week"

ROUTE_DRIVER_COURSE = CourseSpec(
    id=_id("course/route-driver-certificate"),
    title="Route Driver Certificate",
    slug="route-driver-certificate",
    description="What every new route driver learns before their first solo delivery round.",
    topics=_topics(
        (_id("topic/route-driver/vehicle-checks"), "Vehicle Checks"),
        (_id("topic/route-driver/planning-a-route"), "Planning a Route"),
        (_id("topic/route-driver/loading-the-van"), "Loading the Van"),
        (_id("topic/route-driver/handing-over"), "Handing Over a Delivery"),
    ),
    quiz=QuizSpec(
        id=_id("form/route-driver-assessment"),
        title="Route Driver Assessment",
        slug="route-driver-assessment",
        questions=(
            _question(
                "route-driver-walk-round",
                "When do you walk round the van and check it?",
                "Before every shift",
                "Once a week",
                "Only after a fault",
            ),
            _question(
                "route-driver-loading-order",
                "Which parcels do you load first?",
                "The ones for the last stop",
                "The ones for the first stop",
            ),
        ),
    ),
)

DANIEL = Person("daniel.moyo@yourbrand.test", "Daniel", "Moyo", "2 topics completed")
LINDIWE = Person(
    "lindiwe.mabaso@yourbrand.test", "Lindiwe", "Mabaso", "1 topic completed"
)
MARCO = Person(
    "marco.ferreira@yourbrand.test", "Marco", "Ferreira", "own deadline for the quiz"
)
SOFIA = Person(
    "sofia.lindberg@yourbrand.test", "Sofia", "Lindberg", "2 topics completed"
)
HASSAN = Person("hassan.idris@yourbrand.test", "Hassan", "Idris", "1 topic completed")
NAOMI = Person("naomi.becker@yourbrand.test", "Naomi", "Becker", "course completed")

#: Each learner and how many topics they have completed. Naomi Becker completes everything.
TOPICS_COMPLETED = {DANIEL: 2, LINDIWE: 1, MARCO: 1, SOFIA: 2, HASSAN: 1}
LEARNERS = (*TOPICS_COMPLETED, NAOMI)


def _ensure_course(site: Site) -> Course:
    course = (
        Course._base_manager.select_related("site")
        .filter(pk=ROUTE_DRIVER_COURSE.id)
        .first()
    )
    if course is None:
        with transaction.atomic():
            _build_course(ROUTE_DRIVER_COURSE, site)
        course = Course._base_manager.get(pk=ROUTE_DRIVER_COURSE.id)
    elif course.site_id != site.pk:
        raise click.ClickException(
            f"{course.title} already belongs to the site '{course.site.name}'."
        )
    if course.time_limit_days != TIME_LIMIT_DAYS:
        course.time_limit_days = TIME_LIMIT_DAYS
        course.save(update_fields=["time_limit_days"])
    for item, days in zip(
        course.viewable_collection_items(), ITEM_DUE_DAYS, strict=True
    ):
        ContentCollectionItem._base_manager.filter(pk=item.pk).update(
            due_days_after_registration=days
        )
    return course


def _seed_progress(
    site: Site,
    registration: CohortCourseRegistration,
    records: dict[Person, CourseProgress],
    actor: User,
) -> None:
    course = registration.course
    items = list(course.viewable_collection_items())
    registered_at = timezone.now() - timedelta(days=REGISTERED_DAYS_AGO)
    # auto_now_add overwrites registered_at on insert, so write the column directly.
    CohortCourseRegistration._base_manager.filter(pk=registration.pk).update(
        registered_at=registered_at
    )
    for record in records.values():
        _set_created_at(record, registered_at)
    for person, count in TOPICS_COMPLETED.items():
        for position, item in enumerate(items[:count], start=1):
            _complete_topic(
                site,
                records[person],
                item,
                completed_at=registered_at + timedelta(days=2 * position),
            )
        recalculate_progress_percentage(records[person])
    _complete_everything(site, records[NAOMI], course)
    _override_quiz_deadline(records[MARCO], items[-1], actor)


def _override_quiz_deadline(
    record: CourseProgress, item: ContentCollectionItem, actor: User
) -> None:
    """Give the record its own quiz deadline. Audit entries are append-only, so the
    entry is written once: a re-run that finds it saves the override row alone."""
    logged = AuditLogEntry.unscoped.filter(
        site=record.site,
        action="deadline_override.created",
        target_content_type=ContentType.objects.get_for_model(Learner),
        target_object_id=str(record.learner_id),
        reason=QUIZ_OVERRIDE_REASON,
    ).exists()
    if not logged:
        set_learner_deadline_override(
            record,
            item,
            DeadlineValue(
                kind=DeadlineKind.RELATIVE,
                due_days_after_registration=QUIZ_OVERRIDE_DAYS,
            ),
            actor=actor,
            reason=QUIZ_OVERRIDE_REASON,
        )
        return
    override = LearnerDeadlineOverride(
        site=record.site,
        course_progress=record,
        collection_item=item,
        kind=DeadlineKind.RELATIVE,
        due_days_after_registration=QUIZ_OVERRIDE_DAYS,
        set_by=actor,
        reason=QUIZ_OVERRIDE_REASON,
    )
    override.replaced_value = canonical_beneath(override)
    override.save()


@click.command()
@seed_site_name_option(help="Site the data belongs to.")
def command(site_name: str) -> None:
    """Seed the user manual's deadline and pause flows on SITE_NAME."""
    site = _get_site(site_name)
    _pin_current_site(site)
    superuser = _ensure_user(
        site, SUPERUSER_EMAIL, "Amara", "Okafor", SUPERUSER_EMAIL, superuser=True
    )
    _ensure_time_zone(site)
    organisation = ensure_your_brand_organisation(site)
    course = _ensure_course(site)

    users = {person: _ensure_person(site, person) for person in LEARNERS}
    sittings = FormProgress._base_manager.filter(user__in=users.values())
    click.echo(f"Form sittings removed: {_delete(sittings)}")
    for user in users.values():
        _wipe_enrolment(user)
    registration = _ensure_registered_cohort(site, organisation, COHORT_NAME, course)
    _clear_cohort_deadlines([registration])
    _remove_stray_memberships([registration.cohort], list(users.values()))

    records: dict[Person, CourseProgress] = {}
    for person, user in users.items():
        learner = _learner(user, organisation, site)
        if not learner.is_active:
            learner.is_active = True
            learner.save()
        records[person] = _join(site, learner, registration)
    _seed_progress(site, registration, records, superuser)

    base = f"/educator/organisations/{organisation.slug}"
    click.secho("\n--- Manual deadline changes ---", fg="cyan", bold=True)
    click.echo(
        f"Cohort {COHORT_NAME}: {base}/cohorts/{registration.cohort_id}/__tabs/courses"
    )
    for person, record in records.items():
        click.echo(
            f"{person.first_name} {person.last_name} ({person.label}): "
            f"{base}/learners/{record.learner_id} and {base}/learner-courses/{record.pk}"
        )
