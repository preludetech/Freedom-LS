"""Seed the browser-QA data set for educator-interface learner administration.

Four courses (published, hidden, coming soon and a hidden one for Northwind
Logistics), the Your Brand and Northwind Logistics organisations beside the
site's default organisation, five cohorts (one inactive), the
learners (active, nameless, pending, deactivated, cohort-less, default-org,
other-site) with their course progress records, and the educator personas.

Every persona except the pending one has its own email address as password and
a verified primary EmailAddress. Idempotent: re-running reuses existing rows,
moves the pending learner back to the seeded address and gives a renamed cohort
its seeded name back.

Usage:
    uv run python manage.py qa_create_learner_administration_scenario
    uv run python manage.py qa_create_learner_administration_scenario --site-name DemoDev
"""

from __future__ import annotations

from typing import cast

import djclick as click
from allauth.account.models import EmailAddress

from django.contrib.sites.models import Site
from django.utils.text import slugify

from freedom_ls.accounts.account_setup import (
    change_pending_email,
    is_pending,
    match_or_create_user,
)
from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import SiteSignupPolicy, User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CourseVisibility,
)
from freedom_ls.dev_tools.demo_organisations import ensure_northwind_logistics
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import deactivate_learner
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands.qa_create_cohort_administration_scenario import (
    _ensure_cohort,
    _ensure_cohort_registration,
    _ensure_member,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_set_item_completion import (
    _complete_form,
    _complete_topic,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation
from freedom_ls.role_based_permissions.utils import assign_object_role

PUB_COURSE = ("Workplace Communication", "workplace-communication")
HID_COURSE = ("Project Management Basics", "project-management-basics")
SOON_COURSE = ("Data Analysis Essentials", "data-analysis-essentials")
OTHER_COURSE = ("Warehouse Safety Induction", "warehouse-safety-induction")

COHORT_A = "Morning Cohort"
COHORT_B = "Weekend Cohort"
COHORT_C = "Graduate Programme"
# The name the user manual gives that cohort when it documents renaming one.
COHORT_C_RENAMED = "Graduate Programme 2027"
COHORT_OLD = "Autumn Intake"
COHORT_S = "Depot Trainees"

ORG_ADMIN_EMAIL = "oliver.grant@yourbrand.test"
PENDING_EMAIL = "paul.ferreira@yourbrand.test"
PENDING_NAME = ("Paul", "Ferreira")
EMAIL_DOMAIN = "@yourbrand.test"


def _ensure_course(
    site: Site,
    title: str,
    visibility: str,
    topics: int,
    slug: str | None = None,
) -> Course:
    """The course with this slug (the slug of its title by default), and its topics.

    Topics are found by their placement in the course, so a re-run adds none.
    """
    slug = slug or slugify(title)
    course: Course | None = Course._base_manager.filter(site=site, slug=slug).first()
    if course is None:
        course = cast(
            Course,
            CourseFactory(site=site, title=title, slug=slug, visibility=visibility),
        )
    elif course.visibility != visibility:
        course.visibility = visibility
        course.save(update_fields=["visibility"])
    for n in range(1, topics + 1):
        if ContentCollectionItem._base_manager.filter(
            site=site, collection_id=course.pk, order=n - 1
        ).exists():
            continue
        topic = TopicFactory(
            site=site, title=f"{title}: Lesson {n}", slug=f"{slug}-lesson-{n}"
        )
        ContentCollectionItemFactory(
            site=site, collection_object=course, child_object=topic, order=n - 1
        )
    return course


def _ensure_user(site: Site, email: str, first_name: str, last_name: str) -> User:
    """A login-ready user: password = email, verified primary EmailAddress."""
    user: User | None = User._base_manager.filter(email=email).first()
    if user is None:
        user = cast(
            User,
            UserFactory(
                site=site, email=email, first_name=first_name, last_name=last_name
            ),
        )
    else:
        user.is_active = True
        user.first_name = first_name
        user.last_name = last_name
        user.set_password(email)
        user.save(update_fields=["is_active", "first_name", "last_name", "password"])
    EmailAddress.objects.update_or_create(
        user=user, email=email, defaults={"verified": True, "primary": True}
    )
    return user


def _restore_pending_email(org: Organisation) -> None:
    """Put the pending learner back on the seeded address after a run changed it,
    so that the address is not seeded a second time as a new person."""
    first_name, last_name = PENDING_NAME
    learner: Learner | None = (
        Learner._base_manager.filter(
            organisation=org, user__first_name=first_name, user__last_name=last_name
        )
        .exclude(user__email=PENDING_EMAIL)
        .select_related("user")
        .first()
    )
    if learner is not None and is_pending(learner.user):
        change_pending_email(learner.user, PENDING_EMAIL)


def _restore_cohort_name(org: Organisation) -> None:
    """Give the renamed cohort its seeded name back, so that the seed does not
    create a second cohort beside it."""
    cohorts = Cohort._base_manager.filter(organisation=org)
    if not cohorts.filter(name=COHORT_C).exists():
        cohorts.filter(name=COHORT_C_RENAMED).update(name=COHORT_C)


def _ensure_individual_registration(
    site: Site, learner: Learner, course: Course
) -> LearnerCourseRegistration:
    reg: LearnerCourseRegistration | None = (
        LearnerCourseRegistration._base_manager.filter(
            superseded_at__isnull=True, learner=learner, course=course
        ).first()
    )
    if reg is None:
        reg = cast(
            LearnerCourseRegistration,
            LearnerCourseRegistrationFactory(
                site=site, learner=learner, course=course, is_active=True
            ),
        )
    return reg


def _ensure_progress(
    site: Site,
    learner: Learner,
    course: Course,
    cohort_registration: CohortCourseRegistration,
    percentage: int,
) -> CourseProgress:
    """The record for this learner under this cohort registration, with about
    `percentage` of the course's items completed.

    The completions are real, so the record's percentage is recalculated from
    them and a re-run completes nothing new.

    The membership signal normally mints the row on commit; a record without a
    membership (ben under Cohort A) is built by the factory.
    """
    progress: CourseProgress | None = CourseProgress._base_manager.filter(
        learner=learner, cohort_registration=cohort_registration
    ).first()
    if progress is None:
        progress = cast(
            CourseProgress,
            CourseProgressFactory(
                site=site,
                learner=learner,
                course=course,
                learner_registration=None,
                cohort_registration=cohort_registration,
            ),
        )
    _complete_share_of_items(site, progress, course, percentage)
    progress.refresh_from_db()
    return progress


def _complete_share_of_items(
    site: Site, record: CourseProgress, course: Course, percentage: int
) -> None:
    """Complete the first items of the course that make up `percentage` of it,
    at least one."""
    items = list(course.viewable_collection_items())
    count = max(1, round(len(items) * percentage / 100))
    for item in items[:count]:
        if isinstance(item.child, Form):
            _complete_form(site, record, item)
        else:
            _complete_topic(site, record, item)


def _seed(site: Site) -> None:
    pub = _ensure_course(
        site, PUB_COURSE[0], CourseVisibility.PUBLISHED, 3, slug=PUB_COURSE[1]
    )
    hid = _ensure_course(
        site, HID_COURSE[0], CourseVisibility.HIDDEN, 1, slug=HID_COURSE[1]
    )
    soon = _ensure_course(
        site, SOON_COURSE[0], CourseVisibility.COMING_SOON, 1, slug=SOON_COURSE[1]
    )
    other = _ensure_course(
        site, OTHER_COURSE[0], CourseVisibility.HIDDEN, 1, slug=OTHER_COURSE[1]
    )

    north = ensure_your_brand_organisation(site)
    south = ensure_northwind_logistics(site)
    default_org = get_default_organisation(site)

    cohort_a = _ensure_cohort(site, north, COHORT_A)
    cohort_b = _ensure_cohort(site, north, COHORT_B)
    _restore_cohort_name(north)
    cohort_c = _ensure_cohort(site, north, COHORT_C)
    cohort_old = _ensure_cohort(site, north, COHORT_OLD, is_active=False)
    cohort_s = _ensure_cohort(site, south, COHORT_S)

    a_pub = _ensure_cohort_registration(site, cohort_a, pub)
    _ensure_cohort_registration(site, cohort_a, hid)
    b_pub = _ensure_cohort_registration(site, cohort_b, pub)
    _ensure_cohort_registration(site, cohort_c, hid)
    _ensure_cohort_registration(site, cohort_old, pub)
    _ensure_cohort_registration(site, cohort_s, other)

    ada = _ensure_user(site, "amara.nkosi@yourbrand.test", "Amara", "Nkosi")
    nameless = _ensure_user(site, "t.hughes@yourbrand.test", "", "")
    _restore_pending_email(north)
    pending, _ = match_or_create_user(site, PENDING_EMAIL, *PENDING_NAME)
    ben = _ensure_user(site, "ben.carter@yourbrand.test", "Ben", "Carter")
    pick = _ensure_user(site, "patrick.lombard@yourbrand.test", "Patrick", "Lombard")
    old = _ensure_user(site, "olga.petrova@yourbrand.test", "Olga", "Petrova")
    removed = _ensure_user(site, "rachel.dube@yourbrand.test", "Rachel", "Dube")
    solo = _ensure_user(site, "solomon.khumalo@yourbrand.test", "Solomon", "Khumalo")
    dflt = _ensure_user(site, "deirdre.walsh@yourbrand.test", "Deirdre", "Walsh")
    south_user = _ensure_user(site, "sipho.zulu@yourbrand.test", "Sipho", "Zulu")
    other_site = Site.objects.exclude(pk=site.pk).order_by("name").first()
    if other_site is None:
        raise click.ClickException(
            "No second Site exists for the learner who belongs to another site."
        )
    away = _ensure_user(other_site, "avery.collins@yourbrand.test", "Avery", "Collins")

    for user in (ada, nameless, pending, removed):
        _ensure_member(site, cohort_a, user)
    _ensure_member(site, cohort_b, ben)
    _ensure_member(site, cohort_b, pick)
    _ensure_member(site, cohort_old, old)
    _ensure_member(site, cohort_s, south_user)

    removed_learner = Learner._base_manager.get(user=removed, organisation=north)
    deactivate_learner(removed_learner)

    solo_learner = cast(
        Learner, LearnerFactory(user=solo, organisation=north, site=north.site)
    )
    _ensure_individual_registration(site, solo_learner, pub)
    dflt_learner = cast(
        Learner,
        LearnerFactory(user=dflt, organisation=default_org, site=default_org.site),
    )
    _ensure_individual_registration(site, dflt_learner, pub)

    ada_learner = Learner._base_manager.get(user=ada, organisation=north)
    ben_learner = Learner._base_manager.get(user=ben, organisation=north)
    _ensure_progress(site, ada_learner, pub, a_pub, 40)
    _ensure_progress(site, ben_learner, pub, b_pub, 10)
    _ensure_progress(site, ben_learner, pub, a_pub, 70)

    org_admin = _ensure_user(site, ORG_ADMIN_EMAIL, "Oliver", "Grant")
    assign_object_role(org_admin, north, "organisation_admin")
    cohort_admin = _ensure_user(site, "colin.fraser@yourbrand.test", "Colin", "Fraser")
    assign_object_role(cohort_admin, cohort_a, "cohort_admin")
    assign_object_role(cohort_admin, cohort_b, "cohort_admin")
    cohort_viewer = _ensure_user(site, "vanessa.moyo@yourbrand.test", "Vanessa", "Moyo")
    assign_object_role(cohort_viewer, cohort_a, "cohort_viewer")
    south_admin = _ensure_user(site, "sidney.naidoo@yourbrand.test", "Sidney", "Naidoo")
    assign_object_role(south_admin, south, "organisation_admin")

    policy: SiteSignupPolicy | None = SiteSignupPolicy.objects.filter(site=site).first()
    if policy is not None and policy.additional_registration_forms:
        click.secho(
            f"Cleared SiteSignupPolicy.additional_registration_forms "
            f"{policy.additional_registration_forms}",
            fg="yellow",
        )
        policy.additional_registration_forms = []
        policy.save(update_fields=["additional_registration_forms"])

    _report(
        [pub, hid, soon, other],
        [north, south, default_org],
        [cohort_a, cohort_b, cohort_c, cohort_old, cohort_s],
        away,
    )


def _report(
    courses: list[Course],
    orgs: list[Organisation],
    cohorts: list[Cohort],
    away: User,
) -> None:
    click.secho("--- Learner administration QA data ---", fg="cyan", bold=True)
    for c in courses:
        click.echo(f"COURSE {c.title!r} pk={c.pk} visibility={c.visibility}")
    for o in orgs:
        click.echo(f"ORG {o.name!r} pk={o.pk} slug={o.slug} default={o.is_default}")
    for cohort in cohorts:
        cohort.refresh_from_db()
        members = CohortMembership._base_manager.filter(cohort=cohort)
        regs = CohortCourseRegistration._base_manager.filter(cohort=cohort)
        click.echo(
            f"COHORT {cohort.name!r} pk={cohort.pk} active={cohort.is_active} "
            f"members={sorted(members.values_list('learner__user__email', flat=True))} "
            f"courses={sorted(regs.values_list('course__title', flat=True))}"
        )
    for learner in (
        Learner._base_manager.filter(user__email__endswith=EMAIL_DOMAIN)
        .select_related("user", "organisation")
        .order_by("user__email")
    ):
        click.echo(
            f"LEARNER {learner.user.email} pk={learner.pk} "
            f"org={learner.organisation.slug} active={learner.is_active}"
        )
    for p in (
        CourseProgress._base_manager.filter(learner__user__email__endswith=EMAIL_DOMAIN)
        .select_related("learner__user", "course", "cohort_registration__cohort")
        .order_by("learner__user__email", "course__title")
    ):
        grant = (
            p.cohort_registration.cohort.name if p.cohort_registration else "individual"
        )
        click.echo(
            f"PROGRESS {p.learner.user.email} {p.course.title} via {grant} "
            f"pct={p.progress_percentage} last_accessed={p.last_accessed_time}"
        )
    click.echo(f"AWAY {away.email} site={away.site.name}")


@click.command()
@seed_site_name_option()
def command(site_name: str) -> None:
    """Seed courses, organisations, cohorts, learners and personas for learner administration QA."""
    try:
        site = Site.objects.get(name=site_name)
    except Site.DoesNotExist as e:
        raise click.ClickException(f"Site '{site_name}' not found.") from e
    _pin_current_site(site)
    with _site_context(site):
        _seed(site)
