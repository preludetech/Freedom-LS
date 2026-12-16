"""Seed the records the deactivated-learner self-registration QA needs.

Run ``qa_create_dev_org_baseline`` first: it seeds the default organisation's
Dan (deactivated), Aaron (active) and Quinn (inactive registration on
standard-markdown-demo-finance), and demodev@email.com as admin. On top of
that this builds, idempotently:

* Course P (``functionality-demo-reference-material``) and Quinn's course
  (``standard-markdown-demo-finance``): demo courses in no organisation, set
  published, free and audience public, so "Enrol for free" shows.
* "QA Org A" and "QA Org B": two non-default organisations.
* qa.twoorg@email.com / testpass123: verified primary email, terms and
  privacy consents, a deactivated Learner in QA Org A and an active Learner
  in QA Org B.
* Course S (qa-twoorg-course-s): audience organisation_learners, owned by A and B.
* Course T (qa-twoorg-course-t): audience public, owned by A only.
* Course U (qa-twoorg-course-u): audience organisation_learners, owned by A only.

S, T and U are free and published, with three topics each. The command
creates and never deletes: a registration or a default-organisation Learner
left by an earlier QA run is printed as STRAY for the caller to clear.

Usage:
    uv run python manage.py qa_create_deactivated_self_registration_scenario
    uv run python manage.py qa_create_deactivated_self_registration_scenario --site-name DemoDev
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

import djclick as click

from django.contrib.sites.models import Site

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course, CourseAudience, CourseVisibility
from freedom_ls.learner_management.learner_actions import (
    deactivate_learner,
    reactivate_learner,
)
from freedom_ls.learner_management.models import Learner, LearnerCourseRegistration
from freedom_ls.learner_management.utils import ensure_learner
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import ensure_organisation, get_default_organisation
from freedom_ls.qa_helpers.management.commands.qa_create_browsable_course import (
    _ensure_item,
    _get_or_create_topic,
)
from freedom_ls.qa_helpers.management.commands.qa_create_dev_org_baseline import (
    ADMIN_EMAIL,
    PASSWORD,
    SECOND_COURSE,
    _course,
    _user,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_create_single_org_educator import (
    _ensure_consents,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option

COURSE_P = "functionality-demo-reference-material"
QUINN_COURSE = SECOND_COURSE
TWOORG_EMAIL = "qa.twoorg@email.com"
ORG_A = "QA Org A"
ORG_B = "QA Org B"
FREE = {"access_type": "free"}
PUBLIC_DEMO_LEARNERS = ("qa.dan@email.com", "qa.aaron@email.com")


@dataclass(frozen=True)
class _CourseSpec:
    key: str
    title: str
    audience: CourseAudience
    owners: tuple[str, ...]

    @property
    def slug(self) -> str:
        return f"qa-twoorg-course-{self.key}"


COURSE_SPECS = (
    _CourseSpec(
        "s",
        "QA Two-Org Course S (A and B, organisation learners)",
        CourseAudience.ORGANISATION_LEARNERS,
        (ORG_A, ORG_B),
    ),
    _CourseSpec(
        "t", "QA Two-Org Course T (A, public)", CourseAudience.PUBLIC, (ORG_A,)
    ),
    _CourseSpec(
        "u",
        "QA Two-Org Course U (A, organisation learners)",
        CourseAudience.ORGANISATION_LEARNERS,
        (ORG_A,),
    ),
)
TOPIC_TITLES = ("Welcome", "Key Ideas", "Wrap Up")


def _open_public_free(course: Course) -> list[str]:
    """Published, free and public; returns the fields it had to change."""
    wanted: dict[str, object] = {
        "visibility": CourseVisibility.PUBLISHED,
        "audience": CourseAudience.PUBLIC,
        "access_config": FREE,
    }
    changed = [f for f, v in wanted.items() if getattr(course, f) != v]
    for field in changed:
        setattr(course, field, wanted[field])
    if changed:
        course.save(update_fields=changed)
    return changed


def _scenario_course(
    site: Site, spec: _CourseSpec, orgs: dict[str, Organisation]
) -> Course:
    course: Course | None = Course._base_manager.filter(
        site=site, slug=spec.slug
    ).first()
    fields: dict[str, object] = {
        "title": spec.title,
        "visibility": CourseVisibility.PUBLISHED,
        "audience": spec.audience,
        "access_config": FREE,
    }
    if course is None:
        course = cast(
            Course,
            CourseFactory(
                site=site,
                slug=spec.slug,
                description=f"QA course {spec.key.upper()} for self-registration QA.",
                **fields,
            ),
        )
    else:
        for field, value in fields.items():
            setattr(course, field, value)
        course.save(update_fields=list(fields))
    course.organisations.set([orgs[name] for name in spec.owners])
    for order, title in enumerate(TOPIC_TITLES):
        topic = _get_or_create_topic(
            site,
            slug=f"{spec.slug}-topic-{order + 1}",
            title=title,
            content=f"# {title}\n\nTopic {order + 1} of QA course {spec.key.upper()}.\n",
        )
        _ensure_item(site, collection=course, child=topic, order=order)
    return course


def _learner_in(user: User, org: Organisation, *, active: bool, admin: User) -> Learner:
    learner = ensure_learner(user, org)
    if learner.is_active and not active:
        deactivate_learner(learner, actor=admin, reason="QA: two-organisation learner")
    elif not learner.is_active and active:
        reactivate_learner(learner, actor=admin, reason="QA: two-organisation learner")
    learner.refresh_from_db()
    return learner


def _strays(
    site: Site, user: User, courses: list[Course], course_p: Course
) -> list[str]:
    strays: list[str] = []
    default_learner = Learner._base_manager.filter(
        user=user, organisation=get_default_organisation(site)
    ).first()
    if default_learner is not None:
        strays.append(f"default-organisation Learner pk={default_learner.pk}")
    regs = LearnerCourseRegistration._base_manager.filter(
        learner__user=user, course__in=courses
    ).select_related("course")
    strays += [f"{user.email} registration pk={r.pk} on {r.course.slug}" for r in regs]
    for reg in LearnerCourseRegistration._base_manager.filter(
        learner__user__email__in=PUBLIC_DEMO_LEARNERS, course=course_p
    ).select_related("learner__user"):
        strays.append(
            f"{reg.learner.user.email} registration pk={reg.pk} on {course_p.slug} "
            f"active={reg.is_active}"
        )
    return strays


def _seed(site: Site) -> None:
    admin = User._base_manager.get(email=ADMIN_EMAIL)
    course_p = _course(site, COURSE_P)
    quinn_course = _course(site, QUINN_COURSE)
    for course in (course_p, quinn_course):
        changed = _open_public_free(course)
        click.echo(f"DEMO COURSE {course.slug!r} {course.title!r} changed={changed}")

    orgs = {name: ensure_organisation(site, name)[0] for name in (ORG_A, ORG_B)}
    user = _user(site, TWOORG_EMAIL, "Tamsin", "Twoorg")
    consents = _ensure_consents(site, user)
    learner_a = _learner_in(user, orgs[ORG_A], active=False, admin=admin)
    learner_b = _learner_in(user, orgs[ORG_B], active=True, admin=admin)

    courses = [_scenario_course(site, spec, orgs) for spec in COURSE_SPECS]

    click.secho(
        "--- Deactivated self-registration QA scenario ---", fg="cyan", bold=True
    )
    for org in orgs.values():
        click.echo(f"ORG {org.name!r} slug={org.slug} pk={org.pk}")
    click.echo(f"USER {user.email} / {PASSWORD} pk={user.pk} consents_added={consents}")
    for learner in (learner_a, learner_b):
        click.echo(
            f"LEARNER pk={learner.pk} org={learner.organisation.name!r} "
            f"active={learner.is_active}"
        )
    for course in courses:
        owners = sorted(course.organisations.values_list("name", flat=True))
        click.echo(
            f"COURSE {course.slug!r} {course.title!r} pk={course.pk} "
            f"audience={course.audience} owners={owners} url=/courses/{course.slug}/"
        )
    for stray in _strays(site, user, courses, course_p):
        click.secho(f"STRAY {stray}", fg="yellow")


@click.command()
@seed_site_name_option()
def command(site_name: str) -> None:
    site = Site.objects.filter(name=site_name).first()
    if site is None:
        raise click.ClickException(f"Site {site_name!r} not found.")
    _pin_current_site(site)
    with _site_context(site):
        _seed(site)
