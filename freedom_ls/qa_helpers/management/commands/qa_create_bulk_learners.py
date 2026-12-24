"""Add N learners to one organisation, to push it past BULK_BACKGROUND_THRESHOLD.

Each learner is a user on the organisation's site with a verified primary
EmailAddress and a Learner row; no email sent. By default there is no cohort and
no course registration. With --cohort-name the learners join that cohort (made
if missing) and --course-slug registers the cohort on each named course;
--count 0 then only makes and registers the cohort. With --pending (the default) the user is made the way an import makes
one (unusable password, never logged in), so the learners table shows them as
Pending; with --active they get the password testpass123.

Idempotent: an existing address is reused and put back into the asked state.

Usage:
    uv run python manage.py qa_create_bulk_learners --count 90
    uv run python manage.py qa_create_bulk_learners --count 90 --prefix qa.bg \
        --name "Bg Learner" --org my-org --site-name MySite
    uv run python manage.py qa_create_bulk_learners --num-learners 25 \
        --cohort-name "QA Large Cohort" --course-slug my-course
"""

from __future__ import annotations

from typing import cast

import djclick as click
from allauth.account.models import EmailAddress

from django.contrib.auth.hashers import make_password
from django.contrib.sites.models import Site
from django.db import transaction

from freedom_ls.accounts.account_setup import match_or_create_user
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
)
from freedom_ls.learner_management.queries import LearnerStatus, learner_status_q
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.seed_defaults import (
    SEED_ORGANISATION_DEFAULT_LABEL,
    seed_organisation,
    seed_site_name_option,
)

PASSWORD = "testpass123"  # noqa: S105  # pragma: allowlist secret  # dev-only QA credential


def _put_in_state(user: User, name: str, pending: bool, pw_hash: str) -> None:
    if pending:
        user.set_unusable_password()
        user.last_login = None
    else:
        user.password = pw_hash
    user.first_name = name
    user.last_name = ""
    user.is_active = True
    user.save(
        update_fields=["password", "last_login", "first_name", "last_name", "is_active"]
    )
    EmailAddress.objects.update_or_create(
        user=user, email=user.email, defaults={"verified": True, "primary": True}
    )


def _get_or_create_cohort(org: Organisation, name: str) -> Cohort:
    existing = Cohort._base_manager.filter(organisation=org, name=name).first()
    if existing is not None:
        return existing
    return cast(Cohort, CohortFactory(name=name, site=org.site, organisation=org))


def _add_to_cohort(cohort: Cohort, learner: Learner) -> None:
    if not CohortMembership._base_manager.filter(
        cohort=cohort, learner=learner
    ).exists():
        CohortMembershipFactory(cohort=cohort, learner=learner, site=cohort.site)


def _register_course(cohort: Cohort, slug: str) -> None:
    try:
        course = Course._base_manager.get(slug=slug, site=cohort.site)
    except Course.DoesNotExist as e:
        raise click.ClickException(
            f"Course '{slug}' not found on site '{cohort.site.name}'."
        ) from e
    if not CohortCourseRegistration._base_manager.filter(
        cohort=cohort, course=course
    ).exists():
        CohortCourseRegistrationFactory(course=course, cohort=cohort, site=cohort.site)


@click.command()
@click.option(
    "--count",
    "--num-learners",
    "count",
    type=int,
    required=True,
    help="How many learners.",
)
@click.option("--prefix", default="qa.bg", help="Email local-part prefix.")
@click.option("--name", default="Bg Learner", help="First-name prefix.")
@click.option(
    "--org",
    "org_slug",
    default=None,
    show_default=SEED_ORGANISATION_DEFAULT_LABEL,
    help="Organisation slug.",
)
@seed_site_name_option(help="Site name.")
@click.option("--pending/--active", default=True, help="Pending (default) or active.")
@click.option(
    "--cohort-name",
    default=None,
    help="Put the learners in this cohort, made if missing.",
)
@click.option(
    "--course-slug",
    multiple=True,
    help="Register the cohort on this course. Repeatable; needs --cohort-name.",
)
def command(
    count: int,
    prefix: str,
    name: str,
    org_slug: str | None,
    site_name: str,
    pending: bool,
    cohort_name: str | None,
    course_slug: tuple[str, ...],
) -> None:
    """Create COUNT learners prefixNNN@email.com in an organisation, optionally in a cohort."""
    if course_slug and cohort_name is None:
        raise click.ClickException("--course-slug needs --cohort-name.")
    try:
        site = Site.objects.get(name=site_name)
        org = seed_organisation(site, org_slug)
    except (Site.DoesNotExist, Organisation.DoesNotExist) as e:
        raise click.ClickException(str(e)) from e
    pw_hash = make_password(PASSWORD)
    created = 0
    with transaction.atomic():
        cohort = _get_or_create_cohort(org, cohort_name) if cohort_name else None
        if cohort is not None:
            for slug in course_slug:
                _register_course(cohort, slug)
        for n in range(1, count + 1):
            email = f"{prefix}{n:03d}@email.com"
            full_name = f"{name} {n:03d}"
            user, was_created = match_or_create_user(site, email, full_name, "")
            created += was_created
            _put_in_state(user, full_name, pending, pw_hash)
            learner = cast(
                Learner, LearnerFactory(user=user, organisation=org, site=org.site)
            )
            if cohort is not None:
                _add_to_cohort(cohort, learner)
    learners = Learner._base_manager.filter(organisation=org)
    ours = learners.filter(
        user__email__istartswith=prefix, user__email__endswith="@email.com"
    )
    shown = learners.filter(
        learner_status_q(LearnerStatus.ACTIVE) | learner_status_q(LearnerStatus.PENDING)
    )
    state = "pending" if pending else f"active, password {PASSWORD}"
    click.echo(f"users created this run: {created} ({state})")
    click.echo(
        f"{prefix}NNN learners: {ours.count()} "
        f"pending={ours.filter(learner_status_q(LearnerStatus.PENDING)).count()} "
        f"with cohort={ours.filter(cohortmembership__isnull=False).count()}"
    )
    click.echo(
        f"{org.slug} learners shown by default (Active+Pending): {shown.count()}"
    )
