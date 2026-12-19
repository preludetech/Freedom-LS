"""Seed (or re-seed) the educator deadline management QA run (deadlines-6).

Builds, on the named site, in ``Your Brand``, on the parts course (slug
``functionality-demo-course-parts``, 90-day time limit, content-default deadlines of 3, 7, 14,
21 and 30 days after registration on Welcome, What to Expect, Key Ideas, Knowledge Check and
Course Feedback):

* the superuser ``demodev@email.com`` (password = email), on the site;
* the site time zone ``Africa/Johannesburg`` (as ``qa_create_deadlines_seed`` sets it);
* ``Night Shift Induction Cohort`` (cohort A), registered for the course, with five learners
  and one staff member who is also a learner:

  - ``sipho.ndlovu@yourbrand.test`` (L1), ``ayanda.khumalo@yourbrand.test`` (L2) and
    ``precious.mokoena@yourbrand.test`` (L3): no activity;
  - ``thabo.nkosi@yourbrand.test`` (L4): "Welcome" completed;
  - ``naledi.mahlangu@yourbrand.test`` (L5): every item completed and the course finished;
  - ``mandla.zwane@yourbrand.test``: a learner in the cohort with no activity, and its
    ``cohort_admin``;

* ``Day Shift Induction Cohort`` (cohort B), registered, with ``bongani.mthembu@yourbrand.test``
  (L6, no activity);
* ``Weekend Shift Induction Cohort`` (cohort C), registered, with no learners;
* ``kagiso.dube@yourbrand.test`` (L7): a learner in Your Brand registered for nothing;
* ``nomsa.shabalala@yourbrand.test``: an individual registration whose deadline config lets
  the learner pause the course themselves (two pauses of up to 14 days);
* staff: ``johan.pretorius@yourbrand.test`` (``cohort_admin`` on cohort A),
  ``fatima.ebrahim@yourbrand.test`` (``cohort_viewer`` on cohort A) and
  ``grace.okoye@yourbrand.test`` (``mark_moderator`` on Your Brand: sees the organisation's
  learners and cohorts but holds no deadline permission). Every other role grant these staff
  hold is deactivated.

Every learner record on the course is dated ``REGISTERED_DAYS_AGO`` days ago, so "Welcome" is
past due and the other four items and the time limit are in the future.

Every run wipes the seeded learners' records (with their pauses, extensions, deadline overrides
and completions), form sittings, individual registrations and memberships, the three cohorts'
deadline configs and cohort deadline overrides, and any membership of the three cohorts held by
a learner the seed does not own, then rebuilds the state above. Users are found by email and
cohorts by name, so a re-run makes no second copy.

All passwords are ``testpass123`` except the superuser's.

Usage:
    uv run python manage.py qa_create_educator_deadlines_scenario [--site-name DemoDev]
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import cast

import djclick as click

from django.contrib.sites.models import Site
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.deadlines.factories import (
    LearnerCourseRegistrationDeadlineConfigFactory,
)
from freedom_ls.deadlines.models import (
    CohortCourseRegistrationDeadlineConfig,
    CohortDeadlineConfig,
    CohortDeadlineOverride,
    DeadlineSwitch,
)
from freedom_ls.form_engine.models import Form, FormProgress
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.signals import recalculate_progress_percentage
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_deadlines_seed import (
    WELCOME_ID,
    _check_content_defaults,
    _delete,
    _ensure_time_zone,
    _get_course,
    _get_site,
    _individual_registration,
    _item_with_child,
    _learner,
    _record_for,
    _set_created_at,
    _wipe_enrolment,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_create_single_org_educator import (
    PASSWORD,
    _drop_other_grants,
    _ensure_consents,
    _ensure_user,
)
from freedom_ls.qa_helpers.management.commands.qa_set_item_completion import (
    _complete_form,
    _complete_topic,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.site_aware_models.models import SiteTimeZoneConfig

SUPERUSER_EMAIL = "demodev@email.com"
COURSE_SLUG = "functionality-demo-course-parts"
REGISTERED_DAYS_AGO = 5
COHORT_A = "Night Shift Induction Cohort"
COHORT_B = "Day Shift Induction Cohort"
COHORT_C = "Weekend Shift Induction Cohort"
SELF_PAUSE_MAX_PAUSES = 2
SELF_PAUSE_MAX_DAYS = 14


@dataclass(frozen=True)
class Person:
    email: str
    first_name: str
    last_name: str
    label: str


L1 = Person("sipho.ndlovu@yourbrand.test", "Sipho", "Ndlovu", "L1, no activity")
L2 = Person("ayanda.khumalo@yourbrand.test", "Ayanda", "Khumalo", "L2, no activity")
L3 = Person("precious.mokoena@yourbrand.test", "Precious", "Mokoena", "L3, no activity")
L4 = Person("thabo.nkosi@yourbrand.test", "Thabo", "Nkosi", "L4, Welcome completed")
L5 = Person(
    "naledi.mahlangu@yourbrand.test", "Naledi", "Mahlangu", "L5, course completed"
)
L6 = Person("bongani.mthembu@yourbrand.test", "Bongani", "Mthembu", "L6, cohort B")
L7 = Person("kagiso.dube@yourbrand.test", "Kagiso", "Dube", "L7, not registered")
SELF_PAUSER = Person(
    "nomsa.shabalala@yourbrand.test",
    "Nomsa",
    "Shabalala",
    "individual registration, may pause herself",
)
STAFF_LEARNER = Person(
    "mandla.zwane@yourbrand.test",
    "Mandla",
    "Zwane",
    "cohort_admin on cohort A and a learner in it",
)
COHORT_ADMIN = Person(
    "johan.pretorius@yourbrand.test", "Johan", "Pretorius", "cohort_admin on cohort A"
)
COHORT_VIEWER = Person(
    "fatima.ebrahim@yourbrand.test", "Fatima", "Ebrahim", "cohort_viewer on cohort A"
)
NO_DEADLINE_STAFF = Person(
    "grace.okoye@yourbrand.test",
    "Grace",
    "Okoye",
    "mark_moderator on Your Brand (no deadline permission)",
)

COHORT_A_LEARNERS = (L1, L2, L3, L4, L5, STAFF_LEARNER)
LEARNERS = (*COHORT_A_LEARNERS, L6, L7, SELF_PAUSER)
STAFF_GRANTS = (
    (COHORT_ADMIN, "cohort_admin"),
    (COHORT_VIEWER, "cohort_viewer"),
    (STAFF_LEARNER, "cohort_admin"),
)


def _ensure_person(site: Site, person: Person) -> User:
    user = _ensure_user(
        site, person.email, person.first_name, person.last_name, PASSWORD
    )
    if user.site_id != site.pk:
        user.site = site
        user.save(update_fields=["site"])
    _ensure_consents(site, user)
    return user


def _ensure_registered_cohort(
    site: Site, organisation: Organisation, name: str, course: Course
) -> CohortCourseRegistration:
    cohort = Cohort._base_manager.filter(
        site=site, organisation=organisation, name=name
    ).first()
    if cohort is None:
        cohort = cast(
            Cohort, CohortFactory(site=site, organisation=organisation, name=name)
        )
    if not cohort.is_active:
        cohort.is_active = True
        cohort.save()
    registration = CohortCourseRegistration._base_manager.filter(
        cohort=cohort, course=course
    ).first()
    if registration is None:
        registration = cast(
            CohortCourseRegistration,
            CohortCourseRegistrationFactory(
                site=site, cohort=cohort, course=course, is_active=True
            ),
        )
    elif not registration.is_active:
        registration.is_active = True
        registration.save()
    return registration


def _clear_cohort_deadlines(registrations: list[CohortCourseRegistration]) -> None:
    cohorts = [registration.cohort for registration in registrations]
    for label, queryset in (
        (
            "Cohort deadline overrides",
            CohortDeadlineOverride._base_manager.filter(
                cohort_registration__in=registrations
            ),
        ),
        (
            "Cohort deadline configs",
            CohortDeadlineConfig._base_manager.filter(cohort__in=cohorts),
        ),
        (
            "Cohort registration deadline configs",
            CohortCourseRegistrationDeadlineConfig._base_manager.filter(
                cohort_registration__in=registrations
            ),
        ),
    ):
        click.echo(f"{label} removed: {_delete(queryset)}")


def _remove_stray_memberships(cohorts: list[Cohort], seeded: list[User]) -> None:
    """Memberships of the seed's cohorts held by learners the seed does not own."""
    strays = CohortMembership._base_manager.filter(cohort__in=cohorts).exclude(
        learner__user__in=seeded
    )
    for membership in strays.select_related("learner__user", "cohort", "site"):
        click.echo(
            f"Removing stray membership {membership.pk} [{membership.site.name}]: "
            f"{membership.learner.user.email} in {membership.cohort.name}"
        )
    click.echo(f"Stray memberships removed: {_delete(strays)}")


def _join(
    site: Site, learner: Learner, registration: CohortCourseRegistration
) -> CourseProgress:
    CohortMembershipFactory(site=site, learner=learner, cohort=registration.cohort)
    return _record_for(
        learner, registration.course, site, cohort_registration=registration
    )


def _complete_everything(site: Site, record: CourseProgress, course: Course) -> None:
    for item in course.viewable_collection_items():
        if isinstance(item.child, Form):
            _complete_form(site, record, item)
        else:
            _complete_topic(site, record, item)
    recalculate_progress_percentage(record)
    record.refresh_from_db()
    record.completed_time = timezone.now()
    record.save(update_fields=["completed_time"])


@click.command()
@seed_site_name_option(help="Site the data belongs to.")
def command(site_name: str) -> None:
    """Seed the educator deadline management QA run on SITE_NAME."""
    site = _get_site(site_name)
    course = _get_course(site, COURSE_SLUG, site_name)
    _check_content_defaults(course)
    _pin_current_site(site)

    superuser = _ensure_user(
        site, SUPERUSER_EMAIL, "Amara", "Okafor", SUPERUSER_EMAIL, superuser=True
    )
    if superuser.site_id != site.pk:
        superuser.site = site
        superuser.save(update_fields=["site"])
    tz_config = _ensure_time_zone(site)
    organisation = ensure_your_brand_organisation(site)

    users = {person: _ensure_person(site, person) for person in LEARNERS}
    staff = {
        person: _ensure_person(site, person)
        for person in (COHORT_ADMIN, COHORT_VIEWER, NO_DEADLINE_STAFF)
    }
    learner_users = list(users.values())

    click.echo(
        "Form sittings removed: "
        f"{_delete(FormProgress._base_manager.filter(user__in=learner_users))}"
    )
    for user in learner_users:
        _wipe_enrolment(user)

    registrations = [
        _ensure_registered_cohort(site, organisation, name, course)
        for name in (COHORT_A, COHORT_B, COHORT_C)
    ]
    cohort_a, cohort_b, _cohort_c = registrations
    _clear_cohort_deadlines(registrations)
    _remove_stray_memberships(
        [registration.cohort for registration in registrations], learner_users
    )

    learners: dict[Person, Learner] = {}
    for person, user in users.items():
        learner = _learner(user, organisation, site)
        if not learner.is_active:
            learner.is_active = True
            learner.save()
        learners[person] = learner

    registered_at = timezone.now() - timedelta(days=REGISTERED_DAYS_AGO)
    records: dict[Person, CourseProgress] = {
        person: _join(site, learners[person], cohort_a) for person in COHORT_A_LEARNERS
    }
    records[L6] = _join(site, learners[L6], cohort_b)
    pause_registration = _individual_registration(learners[SELF_PAUSER], course, site)
    LearnerCourseRegistrationDeadlineConfigFactory(
        site=site,
        learner_registration=pause_registration,
        learners_may_pause=DeadlineSwitch.ON,
        max_pauses=SELF_PAUSE_MAX_PAUSES,
        max_pause_days=SELF_PAUSE_MAX_DAYS,
    )
    records[SELF_PAUSER] = _record_for(
        learners[SELF_PAUSER], course, site, learner_registration=pause_registration
    )
    for record in records.values():
        _set_created_at(record, registered_at)

    _complete_topic(site, records[L4], _item_with_child(course, WELCOME_ID))
    recalculate_progress_percentage(records[L4])
    _complete_everything(site, records[L5], course)

    with _site_context(site):
        for person, role in STAFF_GRANTS:
            user = staff.get(person) or users[person]
            dropped = _drop_other_grants(user, cohort_a.cohort, role)
            assign_object_role(user, cohort_a.cohort, role)
            click.echo(f"{person.email}: {role} on {COHORT_A}; dropped {dropped}")
        moderator = staff[NO_DEADLINE_STAFF]
        dropped = _drop_other_grants(moderator, organisation, "mark_moderator")
        assign_object_role(moderator, organisation, "mark_moderator")
        click.echo(
            f"{moderator.email}: mark_moderator on {organisation.name}; dropped {dropped}"
        )

    _report(site, organisation, course, registrations, records, learners, tz_config)


def _report(
    site: Site,
    organisation: Organisation,
    course: Course,
    registrations: list[CohortCourseRegistration],
    records: dict[Person, CourseProgress],
    learners: dict[Person, Learner],
    tz_config: SiteTimeZoneConfig,
) -> None:
    base = f"/educator/organisations/{organisation.slug}"
    click.secho("\n--- Educator deadlines scenario ---", fg="cyan", bold=True)
    click.echo(f"Site: {site.name} ({site.domain}); time zone {tz_config}")
    click.echo(f"Organisation: {organisation.name} [{organisation.slug}]")
    click.echo(f"Course: {course.title} [{course.slug}] pk {course.pk}")
    for registration in registrations:
        cohort = registration.cohort
        members = CohortMembership._base_manager.filter(cohort=cohort).count()
        click.echo(
            f"Cohort {cohort.name}: pk {cohort.pk}, registration {registration.pk}, "
            f"{members} member(s); courses tab {base}/cohorts/{cohort.pk}/__tabs/courses"
        )
    for person, learner in learners.items():
        record = records.get(person)
        state = (
            f"record {record.pk} {record.progress_percentage}% "
            f"created {record.created_at:%Y-%m-%d %H:%M} "
            f"completed {record.completed_time}; "
            f"course page {base}/learner-courses/{record.pk}"
            if record
            else "no record"
        )
        click.echo(
            f"{person.email} ({person.label}): learner {learner.pk}; {state}; "
            f"page {base}/learners/{learner.pk}"
        )
    click.echo(f"Learners list: {base}/learners")
    click.echo(f"Passwords: {PASSWORD} (superuser: {SUPERUSER_EMAIL})")
