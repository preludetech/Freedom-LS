"""Seed (or re-seed) the deadlines frontend QA run: §0.3 of the deadlines-1 QA plan.

Builds, on the named site:

* the superuser ``demodev@email.com`` (password = email);
* one ``SiteTimeZoneConfig``: ``Africa/Johannesburg``, zone label hidden;
* ``Your Brand`` > ``Warehouse Induction Cohort`` with an active
  ``CohortCourseRegistration`` for the parts course and no cohort deadline overrides;
* nine verified learners (password = email):

  - ``tumelo.sithole@yourbrand.test``: cohort member, parts-course record created
    2026-03-01 10:00 UTC;
  - ``anele.zulu@yourbrand.test``: individual registration for the parts course, its
    record created 100 days before now; plus an individual registration for the plain course;
  - ``megan.pretorius@yourbrand.test``: an individual parts-course registration whose record
    is dated now again on every run;
  - ``jabu.mkhize@yourbrand.test``: no registrations or memberships at all;
  - ``ruth.kgosana@yourbrand.test``: individual parts-course registration, its record
    created 100 days before now;
  - four learners with an individual parts-course registration, the record created 10 days
    before now and "Welcome" completed 9 days before now, whose states are made through
    the pause and extension services with the superuser as actor:

    - ``kabelo.moloi@yourbrand.test``: paused 2 days ago with a planned resume 5 days
      from today; "What to Expect" is also completed and "Knowledge Check" holds an open
      attempt;
    - ``zanele.cele@yourbrand.test``: paused 2 days ago with no planned resume;
    - ``henri.joubert@yourbrand.test``: paused 6 days ago and resumed 3 days ago, so its
      deadlines moved by 3 days;
    - ``farai.chikwanha@yourbrand.test``: two extensions on "Key Ideas" (7 and 5 days) and
      one whole-course extension of 2 days.

Every run deletes and rebuilds the deadline config rows it owns (the cohort's, the
cohort registration's and the learners' registrations'), then produces these states:

* solo / parts: close_items on with a three-day grace window and access ending off;
  "Course Feedback" carries a fixed override due yesterday, so it is inside its grace
  window; "Welcome", "What to Expect" and "Key Ideas" are closed (the learners registered
  long ago, so even Welcome's three-days-after-registration deadline is past);
  "Knowledge Check" is a closed form with an open attempt;
* cohort / parts: access ending on with ``outline_and_results``, so the course is ended
  and "Welcome" is a completed item that stays linked;
* solo / plain: access ending on with ``nothing`` and a fixed time-limit override ten
  days ago, so the course is ended with nothing to open;
* restored / parts: access ending on, past the 90-day limit, restored by a fixed
  time-limit override 30 days from now;
* fresh / parts: no config rows, so nothing is due and nothing is closed.

Every run also strips the five original learners' learner deadline overrides, topic progress,
course form attempts and form sittings, and zeroes their records' percentage, start,
completion and resume pointer, so nothing is completed. The four pause and extension learners are deleted along with
their records and rebuilt, so their pauses and extensions are rebuilt too, unless all four
already hold their records: audit entries, notifications and webhook events are
append-only, so the pauses and extensions are made once and a later run leaves those four
learners as they are.

The parts course is the seeded Warehouse Induction course and the plain course the seeded
Receiving Goods course; the command builds (or re-sets) both itself.

Re-running is idempotent and resets the deadlines learners only.

Usage:
    uv run python manage.py qa_create_deadlines_seed [--site-name DemoDev]
"""

from datetime import UTC, date, datetime, timedelta
from typing import cast
from zoneinfo import ZoneInfo

import djclick as click
from allauth.account.models import EmailAddress

from django.contrib.sites.models import Site
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem, Course, Topic
from freedom_ls.deadlines.actions import (
    extend_deadline,
    pause_course,
    resume_course,
)
from freedom_ls.deadlines.models import (
    AfterAccessEnded,
    CohortCourseRegistrationDeadlineConfig,
    CohortDeadlineConfig,
    CohortDeadlineOverride,
    DeadlineKind,
    DeadlineSwitch,
    ExtensionTarget,
    LearnerCourseRegistrationDeadlineConfig,
    LearnerDeadlineOverride,
)
from freedom_ls.form_engine.models import Form, FormProgress
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import (
    CourseFormAttempt,
    CourseProgress,
    TopicProgress,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_set_item_completion import _items
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.seeded_courses import (
    ensure_receiving_goods_course,
    ensure_warehouse_induction_course,
)
from freedom_ls.qa_helpers.your_brand import (
    YOUR_BRAND_NAME,
    ensure_your_brand_organisation,
)
from freedom_ls.site_aware_models.factories import SiteTimeZoneConfigFactory
from freedom_ls.site_aware_models.models import SiteTimeZoneConfig

SUPERUSER_EMAIL = "demodev@email.com"
TIME_ZONE = "Africa/Johannesburg"
ORG_NAME = YOUR_BRAND_NAME
COHORT_NAME = "Warehouse Induction Cohort"
COHORT_EMAIL = "tumelo.sithole@yourbrand.test"
SOLO_EMAIL = "anele.zulu@yourbrand.test"
FRESH_EMAIL = "megan.pretorius@yourbrand.test"
NONE_EMAIL = "jabu.mkhize@yourbrand.test"
RESTORED_EMAIL = "ruth.kgosana@yourbrand.test"
PAUSED_EMAIL = "kabelo.moloi@yourbrand.test"
PAUSED_OPEN_EMAIL = "zanele.cele@yourbrand.test"
RESUMED_EMAIL = "henri.joubert@yourbrand.test"
EXTENDED_EMAIL = "farai.chikwanha@yourbrand.test"
PAUSE_RECORD_AGE = timedelta(days=10)
WELCOME_COMPLETED_AGO = timedelta(days=9)
SEED_REASON = "Learner request"
GRACE_WINDOW = timedelta(days=3)
COHORT_REG_DATE = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
SOLO_DAYS_AGO = 100

WELCOME = "Welcome"
WHAT_TO_EXPECT = "What to Expect"
KEY_IDEAS = "Key Ideas"
KNOWLEDGE_CHECK = "Knowledge Check"
COURSE_FEEDBACK = "Course Feedback"

#: (email, first name, last name) of every learner the seed makes.
PEOPLE_NAMES: dict[str, tuple[str, str]] = {
    COHORT_EMAIL: ("Tumelo", "Sithole"),
    SOLO_EMAIL: ("Anele", "Zulu"),
    FRESH_EMAIL: ("Megan", "Pretorius"),
    NONE_EMAIL: ("Jabu", "Mkhize"),
    RESTORED_EMAIL: ("Ruth", "Kgosana"),
    PAUSED_EMAIL: ("Kabelo", "Moloi"),
    PAUSED_OPEN_EMAIL: ("Zanele", "Cele"),
    RESUMED_EMAIL: ("Henri", "Joubert"),
    EXTENDED_EMAIL: ("Farai", "Chikwanha"),
}


def _get_site(site_name: str) -> Site:
    try:
        return Site.objects.get(name=site_name)
    except Site.DoesNotExist as e:
        available = list(Site.objects.values_list("name", flat=True))
        raise click.ClickException(
            f"Site '{site_name}' not found. Available: {available}"
        ) from e


def _ensure_user(email: str, site: Site, superuser: bool = False) -> User:
    """A login-ready user: password = email, verified primary address, on `site`."""
    first_name, last_name = PEOPLE_NAMES.get(email, ("", ""))
    user = User._base_manager.filter(email=email).first()
    if user is None:
        user = cast(User, UserFactory(email=email, site=site, superuser=superuser))
        click.echo(f"Created user {email} (pk {user.pk}).")
    if first_name:
        user.first_name = first_name
        user.last_name = last_name
    user.site = site
    user.is_active = True
    user.is_staff = superuser
    user.is_superuser = superuser
    user.set_password(email)
    user.save()
    EmailAddress.objects.update_or_create(
        user=user, email=email, defaults={"verified": True, "primary": True}
    )
    return user


def _ensure_time_zone(site: Site) -> SiteTimeZoneConfig:
    config = SiteTimeZoneConfig._base_manager.filter(site=site).first()
    if config is None:
        return cast(
            SiteTimeZoneConfig,
            SiteTimeZoneConfigFactory(
                site=site, time_zone=TIME_ZONE, show_time_zone_to_learners=False
            ),
        )
    config.time_zone = TIME_ZONE
    config.show_time_zone_to_learners = False
    config.save()
    return config


def _ensure_cohort_registration(site: Site, course: Course) -> CohortCourseRegistration:
    organisation = ensure_your_brand_organisation(site)
    cohort = Cohort._base_manager.filter(
        site=site, organisation=organisation, name=COHORT_NAME
    ).first()
    if cohort is None:
        cohort = cast(
            Cohort,
            CohortFactory(site=site, organisation=organisation, name=COHORT_NAME),
        )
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
    deleted = CohortDeadlineOverride._base_manager.filter(
        cohort_registration=registration
    ).delete()
    click.echo(f"Cohort deadline overrides removed: {deleted}")
    return registration


def _learner(user: User, organisation: Organisation, site: Site) -> Learner:
    return cast(
        Learner, LearnerFactory(user=user, organisation=organisation, site=site)
    )


def _record_for(
    learner: Learner,
    course: Course,
    site: Site,
    learner_registration: LearnerCourseRegistration | None = None,
    cohort_registration: CohortCourseRegistration | None = None,
) -> CourseProgress:
    """The record the registration's signal minted, or a factory-built one if it is missing."""
    record = CourseProgress._base_manager.filter(
        learner=learner,
        course=course,
        learner_registration=learner_registration,
        cohort_registration=cohort_registration,
    ).first()
    if record is None:
        record = cast(
            CourseProgress,
            CourseProgressFactory(
                site=site,
                learner=learner,
                course=course,
                learner_registration=learner_registration,
                cohort_registration=cohort_registration,
            ),
        )
    return record


def _individual_registration(
    learner: Learner, course: Course, site: Site
) -> LearnerCourseRegistration:
    registration = LearnerCourseRegistration._base_manager.filter(
        superseded_at__isnull=True, learner=learner, course=course
    ).first()
    if registration is None:
        return cast(
            LearnerCourseRegistration,
            LearnerCourseRegistrationFactory(
                site=site, learner=learner, course=course, is_active=True
            ),
        )
    if not registration.is_active:
        registration.is_active = True
        registration.save()
    return registration


def _set_created_at(record: CourseProgress, when: datetime) -> None:
    # auto_now_add overwrites created_at on insert, so write the column directly.
    CourseProgress._base_manager.filter(pk=record.pk).update(created_at=when)
    record.refresh_from_db()


def _strip_progress(users: list[User]) -> None:
    """Remove every completion, sitting and learner override the users hold."""
    records = CourseProgress._base_manager.filter(learner__user__in=users)
    for label, queryset in (
        (
            "Learner deadline overrides",
            LearnerDeadlineOverride._base_manager.filter(course_progress__in=records),
        ),
        (
            "Topic progress",
            TopicProgress._base_manager.filter(course_progress__in=records),
        ),
        (
            "Course form attempts",
            CourseFormAttempt._base_manager.filter(course_progress__in=records),
        ),
        ("Form sittings", FormProgress._base_manager.filter(user__in=users)),
    ):
        click.echo(f"{label} removed: {_delete(queryset)}")
    records.update(
        progress_percentage=0,
        started_at=None,
        completed_time=None,
        last_accessed_time=None,
        last_accessed_item=None,
    )


def _delete(queryset: QuerySet) -> tuple[int, dict[str, int]]:
    return queryset.delete()


def _local_today() -> date:
    return timezone.now().astimezone(ZoneInfo(TIME_ZONE)).date()


def _delete_owned_configs(
    cohort_registration: CohortCourseRegistration, users: list[User]
) -> None:
    """Remove the config rows the seed owns so each run rebuilds them from scratch."""
    for label, queryset in (
        (
            "Cohort deadline configs",
            CohortDeadlineConfig._base_manager.filter(
                cohort=cohort_registration.cohort
            ),
        ),
        (
            "Cohort registration deadline configs",
            CohortCourseRegistrationDeadlineConfig._base_manager.filter(
                cohort_registration=cohort_registration
            ),
        ),
        (
            "Learner registration deadline configs",
            LearnerCourseRegistrationDeadlineConfig._base_manager.filter(
                learner_registration__learner__user__in=users
            ),
        ),
    ):
        click.echo(f"{label} removed: {_delete(queryset)}")


def _item_titled(course: Course, title: str) -> ContentCollectionItem:
    return _items(course, (title,))[0]


def _fixed_override(
    record: CourseProgress,
    site: Site,
    due: date,
    collection_item: ContentCollectionItem | None = None,
) -> LearnerDeadlineOverride:
    return LearnerDeadlineOverride._base_manager.create(
        site=site,
        course_progress=record,
        collection_item=collection_item,
        kind=DeadlineKind.FIXED,
        due_date=due,
    )


def _open_attempt(
    record: CourseProgress, item: ContentCollectionItem, site: Site
) -> CourseFormAttempt:
    form = item.child
    if not isinstance(form, Form):
        raise click.ClickException(f"Item '{item}' is not a form.")
    sitting = FormProgress._base_manager.create(
        site=site, form=form, user=record.learner.user
    )
    return CourseFormAttempt._base_manager.create(
        site=site, course_progress=record, collection_item=item, form_progress=sitting
    )


def _complete_topic(
    record: CourseProgress, item: ContentCollectionItem, site: Site, when: datetime
) -> TopicProgress:
    return TopicProgress._base_manager.create(
        site=site,
        course_progress=record,
        topic=cast(Topic, item.child),
        collection_item=item,
        complete_time=when,
    )


def _wipe_enrolment(user: User) -> None:
    """Delete the user's records, then registrations and memberships (PROTECT order)."""
    click.echo(
        f"{user.email} records removed: "
        f"{_delete(CourseProgress._base_manager.filter(learner__user=user))}"
    )
    click.echo(
        f"{user.email} registrations removed: "
        f"{_delete(LearnerCourseRegistration._base_manager.filter(learner__user=user))}"
    )
    click.echo(
        f"{user.email} memberships removed: "
        f"{_delete(CohortMembership._base_manager.filter(learner__user=user))}"
    )


def _seed_states(
    site: Site,
    parts: Course,
    cohort_registration: CohortCourseRegistration,
    cohort_learner: Learner,
    cohort_record: CourseProgress,
    solo_parts: tuple[LearnerCourseRegistration, CourseProgress],
    solo_plain: tuple[LearnerCourseRegistration, CourseProgress],
    restored: tuple[LearnerCourseRegistration, CourseProgress],
) -> None:
    """Config rows, overrides and progress that produce the closed and ended states."""
    today = _local_today()

    CohortDeadlineConfig._base_manager.create(
        site=site,
        cohort=cohort_registration.cohort,
        end_course_access=DeadlineSwitch.ON,
        after_access_ended=AfterAccessEnded.OUTLINE_AND_RESULTS,
    )
    _complete_topic(cohort_record, _item_titled(parts, WELCOME), site, timezone.now())

    solo_parts_registration, solo_parts_record = solo_parts
    LearnerCourseRegistrationDeadlineConfig._base_manager.create(
        site=site,
        learner_registration=solo_parts_registration,
        close_items=DeadlineSwitch.ON,
        grace_window=GRACE_WINDOW,
        end_course_access=DeadlineSwitch.OFF,
    )
    _fixed_override(
        solo_parts_record,
        site,
        today - timedelta(days=1),
        _item_titled(parts, COURSE_FEEDBACK),
    )
    _open_attempt(solo_parts_record, _item_titled(parts, KNOWLEDGE_CHECK), site)

    solo_plain_registration, solo_plain_record = solo_plain
    LearnerCourseRegistrationDeadlineConfig._base_manager.create(
        site=site,
        learner_registration=solo_plain_registration,
        end_course_access=DeadlineSwitch.ON,
        after_access_ended=AfterAccessEnded.NOTHING,
    )
    _fixed_override(solo_plain_record, site, today - timedelta(days=10))

    restored_registration, restored_record = restored
    LearnerCourseRegistrationDeadlineConfig._base_manager.create(
        site=site,
        learner_registration=restored_registration,
        end_course_access=DeadlineSwitch.ON,
    )
    _fixed_override(restored_record, site, today + timedelta(days=30))


def _existing_pause_records(
    parts: Course, users: dict[str, User]
) -> dict[str, CourseProgress] | None:
    """Each pause and extension learner's record, or none unless all four have one."""
    records = {
        email: CourseProgress._base_manager.filter(
            learner__user=user, course=parts
        ).first()
        for email, user in users.items()
    }
    found = {email: record for email, record in records.items() if record is not None}
    return found if len(found) == len(users) else None


def _seed_pause_and_extension_states(
    site: Site,
    parts: Course,
    organisation: Organisation,
    users: dict[str, User],
    actor: User,
) -> dict[str, CourseProgress]:
    """Four learners whose pauses and extensions come from the real services, with
    explicit clocks so the states are the same age on every run."""
    now = timezone.now()
    today = _local_today()
    records: dict[str, CourseProgress] = {}
    for email, user in users.items():
        _wipe_enrolment(user)
        learner = _learner(user, organisation, site)
        registration = _individual_registration(learner, parts, site)
        record = _record_for(learner, parts, site, learner_registration=registration)
        _set_created_at(record, now - PAUSE_RECORD_AGE)
        _complete_topic(
            record,
            _item_titled(parts, WELCOME),
            site,
            now - WELCOME_COMPLETED_AGO,
        )
        records[email] = record

    paused = records[PAUSED_EMAIL]
    _complete_topic(paused, _item_titled(parts, WHAT_TO_EXPECT), site, now)
    _open_attempt(paused, _item_titled(parts, KNOWLEDGE_CHECK), site)
    pause_course(
        paused,
        actor=actor,
        reason=SEED_REASON,
        planned_resume_on=today + timedelta(days=5),
        now=now - timedelta(days=2),
    )
    pause_course(
        records[PAUSED_OPEN_EMAIL],
        actor=actor,
        reason=SEED_REASON,
        now=now - timedelta(days=2),
    )
    resumed = records[RESUMED_EMAIL]
    pause_course(resumed, actor=actor, reason=SEED_REASON, now=now - timedelta(days=6))
    resume_course(resumed, actor=actor, reason=SEED_REASON, now=now - timedelta(days=3))

    extended = records[EXTENDED_EMAIL]
    key_ideas = _item_titled(parts, KEY_IDEAS)
    for days in (7, 5):
        extend_deadline(
            extended,
            actor=actor,
            reason=SEED_REASON,
            target_kind=ExtensionTarget.COLLECTION_ITEM,
            collection_item=key_ideas,
            days=days,
            now=now,
        )
    extend_deadline(
        extended,
        actor=actor,
        reason=SEED_REASON,
        target_kind=ExtensionTarget.COURSE,
        days=2,
        now=now,
    )
    return records


@click.command()
@seed_site_name_option(help="Site the data belongs to.")
# One transaction: a later run skips the pause and extension learners once their records
# exist, so a run that fails part way must leave none behind.
@transaction.atomic
def command(site_name: str) -> None:
    """Seed the deadlines QA run on SITE_NAME."""
    site = _get_site(site_name)
    parts = ensure_warehouse_induction_course(site)
    plain = ensure_receiving_goods_course(site)

    superuser = _ensure_user(SUPERUSER_EMAIL, site, superuser=True)
    tz_config = _ensure_time_zone(site)
    cohort_registration = _ensure_cohort_registration(site, parts)
    organisation = cohort_registration.cohort.organisation

    cohort_user = _ensure_user(COHORT_EMAIL, site)
    solo_user = _ensure_user(SOLO_EMAIL, site)
    fresh_user = _ensure_user(FRESH_EMAIL, site)
    none_user = _ensure_user(NONE_EMAIL, site)
    restored_user = _ensure_user(RESTORED_EMAIL, site)

    pause_users = {
        email: _ensure_user(email, site)
        for email in (PAUSED_EMAIL, PAUSED_OPEN_EMAIL, RESUMED_EMAIL, EXTENDED_EMAIL)
    }
    seeded_users = [cohort_user, solo_user, fresh_user, none_user, restored_user]
    pause_records = _existing_pause_records(parts, pause_users)
    if pause_records is None:
        seeded_users += pause_users.values()
    _strip_progress(seeded_users)
    _delete_owned_configs(cohort_registration, seeded_users)
    _wipe_enrolment(none_user)

    cohort_learner = _learner(cohort_user, organisation, site)
    if not CohortMembership._base_manager.filter(
        learner=cohort_learner, cohort=cohort_registration.cohort
    ).exists():
        CohortMembershipFactory(
            site=site, learner=cohort_learner, cohort=cohort_registration.cohort
        )
    cohort_record = _record_for(
        cohort_learner, parts, site, cohort_registration=cohort_registration
    )
    _set_created_at(cohort_record, COHORT_REG_DATE)

    solo_learner = _learner(solo_user, organisation, site)
    solo_parts = _individual_registration(solo_learner, parts, site)
    solo_record = _record_for(
        solo_learner, parts, site, learner_registration=solo_parts
    )
    _set_created_at(solo_record, timezone.now() - timedelta(days=SOLO_DAYS_AGO))
    solo_plain = _individual_registration(solo_learner, plain, site)
    solo_plain_record = _record_for(
        solo_learner, plain, site, learner_registration=solo_plain
    )

    fresh_learner = _learner(fresh_user, organisation, site)
    fresh_registration = _individual_registration(fresh_learner, parts, site)
    fresh_record = _record_for(
        fresh_learner, parts, site, learner_registration=fresh_registration
    )
    _set_created_at(fresh_record, timezone.now())

    restored_learner = _learner(restored_user, organisation, site)
    restored_registration = _individual_registration(restored_learner, parts, site)
    restored_record = _record_for(
        restored_learner, parts, site, learner_registration=restored_registration
    )
    _set_created_at(restored_record, timezone.now() - timedelta(days=SOLO_DAYS_AGO))

    _seed_states(
        site,
        parts,
        cohort_registration,
        cohort_learner,
        cohort_record,
        (solo_parts, solo_record),
        (solo_plain, solo_plain_record),
        (restored_registration, restored_record),
    )

    pauses_built_now = pause_records is None
    if pause_records is None:
        pause_records = _seed_pause_and_extension_states(
            site, parts, organisation, pause_users, superuser
        )

    click.echo(f"\nSite time zone: {tz_config.pk} {tz_config}")
    click.echo(
        f"Cohort {cohort_registration.cohort.pk}; "
        f"cohort registration {cohort_registration.pk}"
    )
    for label, record in (
        ("cohort / parts", cohort_record),
        ("solo / parts", solo_record),
        ("solo / plain", solo_plain_record),
        ("restored / parts", restored_record),
        ("fresh / parts", fresh_record),
        *((f"{email} / parts", record) for email, record in pause_records.items()),
    ):
        click.echo(
            f"{label}: CourseProgress {record.pk} created_at {record.created_at}"
        )
    if not pauses_built_now:
        click.echo(
            "The pause and extension learners are left as an earlier run built them; "
            "the ages below count from the day of that run."
        )
    click.echo(
        f"{PAUSED_EMAIL}: paused 2 days ago, planned resume 5 days from today; "
        '"What to Expect" completed, "Knowledge Check" has an open attempt\n'
        f"{PAUSED_OPEN_EMAIL}: paused 2 days ago, no planned resume\n"
        f"{RESUMED_EMAIL}: paused 6 days ago, resumed 3 days ago (shift 3 days)\n"
        f'{EXTENDED_EMAIL}: "Key Ideas" extended by 7 and 5 days, whole course by 2 days'
    )
    click.echo("All passwords equal the email address.")
