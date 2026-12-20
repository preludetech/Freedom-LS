"""Seed (or re-seed) two learners holding deadline changes on a retired course.

For the educator deadline management QA run (deadlines-6, test 6.6). Builds, on the named site:

* the course "Loading Bay Safety" (slug ``loading-bay-safety``, fixed uuid, built from factories
  and owned by this seed alone), with a 30-day time limit and content-default deadlines of 3, 7
  and 14 days after registration on "Dock Leveller Checks", "Vehicle Restraints" and
  "Pedestrian Routes";
* the superuser ``demodev@email.com`` (password = email), the actor of every change;
* the site time zone ``Africa/Johannesburg`` (as ``qa_create_deadlines_seed`` sets it);
* in ``Your Brand``, two learners with an individual registration for the course, the record
  created ``REGISTERED_DAYS_AGO`` days ago, made through the deadline services:

  - ``lerato.mabena@yourbrand.test``: one whole-course extension of 3 days, granted 4 days ago;
    not paused;
  - ``musa.khoza@yourbrand.test``: one extension of 2 days on "Vehicle Restraints", granted
    3 days ago, and a pause started 2 days ago with no planned resume;

* then the course is retired whole (the course and everything under it, one ``retired_at``
  stamp), as a content save does.

Every run clears the course's retire stamps, wipes the two learners' records (with their pauses
and extensions), registrations and memberships, rebuilds the state above and retires the course
again, so the pause and the extensions always come before the retirement. Users are found by
email and the course by uuid, so a re-run makes no second copy.

Passwords are ``testpass123`` except the superuser's.

Usage:
    uv run python manage.py qa_create_retired_course_deadlines_scenario [--site-name DemoDev]
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid5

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
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.deadlines.actions import extend_deadline, pause_course
from freedom_ls.deadlines.models import CoursePause, DeadlineExtension, ExtensionTarget
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_deadlines_seed import (
    _ensure_time_zone,
    _get_site,
    _individual_registration,
    _learner,
    _record_for,
    _set_created_at,
    _wipe_enrolment,
)
from freedom_ls.qa_helpers.management.commands.qa_create_single_org_educator import (
    PASSWORD,
    _ensure_consents,
    _ensure_user,
)
from freedom_ls.qa_helpers.retirement import course_rows, retire
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation

SUPERUSER_EMAIL = "demodev@email.com"
SEED_REASON = "Learner request"
REGISTERED_DAYS_AGO = 10
TIME_LIMIT_DAYS = 30

_NAMESPACE = UUID("8f3a1c64-2b7d-4e59-a0c1-6d2f9e4b7a13")


def _id(name: str) -> UUID:
    """A fixed uuid for a row, derived from its name so it never changes between runs."""
    return uuid5(_NAMESPACE, name)


COURSE_ID = _id("course/loading-bay-safety")
COURSE_TITLE = "Loading Bay Safety"
COURSE_SLUG = "loading-bay-safety"
VEHICLE_RESTRAINTS = "Vehicle Restraints"
# (title, days after registration the item is due).
TOPICS = (
    ("Dock Leveller Checks", 3),
    (VEHICLE_RESTRAINTS, 7),
    ("Pedestrian Routes", 14),
)


@dataclass(frozen=True)
class Person:
    email: str
    first_name: str
    last_name: str
    label: str


EXTENDED = Person(
    "lerato.mabena@yourbrand.test",
    "Lerato",
    "Mabena",
    "whole-course extension of 3 days, not paused",
)
PAUSED = Person(
    "musa.khoza@yourbrand.test",
    "Musa",
    "Khoza",
    f"2-day extension on {VEHICLE_RESTRAINTS}, paused before retirement",
)
LEARNERS = (EXTENDED, PAUSED)


def _ensure_course(site: Site) -> Course:
    """The seed's course, built whole on the first run and found by uuid after that."""
    existing = Course._base_manager.select_related("site").filter(pk=COURSE_ID).first()
    if existing is not None:
        if existing.site_id != site.pk:
            raise click.ClickException(
                f"'{COURSE_TITLE}' already belongs to the site '{existing.site.name}'. "
                f"Run this seed with --site-name '{existing.site.name}'."
            )
        return existing
    with transaction.atomic():
        course = CourseFactory(
            id=COURSE_ID,
            title=COURSE_TITLE,
            slug=COURSE_SLUG,
            description="Working safely where trucks load and unload.",
            file_path=f"{COURSE_SLUG}/course.md",
            time_limit_days=TIME_LIMIT_DAYS,
            site=site,
        )
        for order, (title, due_days) in enumerate(TOPICS):
            topic_slug = f"{COURSE_SLUG}-{title.lower().replace(' ', '-')}"
            topic = TopicFactory(
                id=_id(f"topic/{topic_slug}"),
                title=title,
                slug=topic_slug,
                content=f"{title}: what you need to know at the loading bay.",
                file_path=f"{COURSE_SLUG}/{topic_slug}.md",
                site=site,
            )
            ContentCollectionItemFactory(
                collection_object=course,
                child_object=topic,
                order=order,
                due_days_after_registration=due_days,
                site=site,
            )
    return Course._base_manager.get(pk=COURSE_ID)


def _unretire(course: Course) -> int:
    """Clear the retire stamp of the course and everything under it, so the learners' state
    is written against a live course and the retirement that follows comes after it."""
    cleared = 0
    with transaction.atomic():
        for rows in course_rows(course).rows:
            cleared += rows.filter(retired_at__isnull=False).update(retired_at=None)
    return cleared


def _item(course: Course, title: str) -> ContentCollectionItem:
    for item in course.viewable_collection_items():
        if item.child is not None and item.child.title == title:
            return item
    raise click.ClickException(f"No item '{title}' in '{course.slug}'.")


def _ensure_person(site: Site, person: Person) -> User:
    user = _ensure_user(
        site, person.email, person.first_name, person.last_name, PASSWORD
    )
    if user.site_id != site.pk:
        user.site = site
        user.save(update_fields=["site"])
    _ensure_consents(site, user)
    return user


def _enrol(
    site: Site, user: User, organisation: Organisation, course: Course, when: datetime
) -> tuple[Learner, CourseProgress]:
    _wipe_enrolment(user)
    learner = _learner(user, organisation, site)
    if not learner.is_active:
        learner.is_active = True
        learner.save()
    registration = _individual_registration(learner, course, site)
    record = _record_for(learner, course, site, learner_registration=registration)
    _set_created_at(record, when)
    return learner, record


@click.command()
@seed_site_name_option(help="Site the data belongs to.")
def command(site_name: str) -> None:
    """Seed two learners with deadline changes on a retired course on SITE_NAME."""
    site = _get_site(site_name)
    course = _ensure_course(site)
    click.echo(f"Retire stamps cleared on {course.slug}: {_unretire(course)}")
    course = Course._base_manager.get(pk=COURSE_ID)

    superuser = _ensure_user(
        site, SUPERUSER_EMAIL, "Amara", "Okafor", SUPERUSER_EMAIL, superuser=True
    )
    tz_config = _ensure_time_zone(site)
    organisation = ensure_your_brand_organisation(site)

    now = timezone.now()
    registered_at = now - timedelta(days=REGISTERED_DAYS_AGO)
    learners: dict[Person, Learner] = {}
    records: dict[Person, CourseProgress] = {}
    for person in LEARNERS:
        user = _ensure_person(site, person)
        learners[person], records[person] = _enrol(
            site, user, organisation, course, registered_at
        )

    extend_deadline(
        records[EXTENDED],
        actor=superuser,
        reason=SEED_REASON,
        target_kind=ExtensionTarget.COURSE,
        days=3,
        now=now - timedelta(days=4),
    )
    extend_deadline(
        records[PAUSED],
        actor=superuser,
        reason=SEED_REASON,
        target_kind=ExtensionTarget.COLLECTION_ITEM,
        collection_item=_item(course, VEHICLE_RESTRAINTS),
        days=2,
        now=now - timedelta(days=3),
    )
    pause_course(
        records[PAUSED],
        actor=superuser,
        reason=SEED_REASON,
        now=now - timedelta(days=2),
    )

    retired_at = retire([course_rows(course)])
    course = Course._base_manager.get(pk=COURSE_ID)

    base = f"/educator/organisations/{organisation.slug}"
    click.secho("\n--- Retired course deadlines scenario ---", fg="cyan", bold=True)
    click.echo(f"Site: {site.name} ({site.domain}); time zone {tz_config}")
    click.echo(f"Organisation: {organisation.name} [{organisation.slug}]")
    click.echo(
        f"Course: {course.title} [{course.slug}] pk {course.pk}; "
        f"time limit {course.time_limit_days} days; retired at {retired_at} "
        f"(is_retired={course.is_retired})"
    )
    for person in LEARNERS:
        record = records[person]
        extensions = DeadlineExtension._base_manager.filter(
            course_progress=record, revoked_at__isnull=True
        ).count()
        open_pauses = CoursePause._base_manager.filter(
            course_progress=record, ended_at__isnull=True
        ).count()
        click.echo(
            f"{person.email} ({person.label}): learner {learners[person].pk}; "
            f"record {record.pk} created {record.created_at:%Y-%m-%d %H:%M}; "
            f"{extensions} active extension(s), {open_pauses} open pause(s); "
            f"page {base}/learners/{learners[person].pk}; "
            f"course page {base}/learner-courses/{record.pk}"
        )
    click.echo(f"Passwords: {PASSWORD} (superuser: {SUPERUSER_EMAIL})")
