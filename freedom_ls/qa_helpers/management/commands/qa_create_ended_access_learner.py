"""Seed a learner whose course access ended under a policy that keeps no outline.

Mirrors the Playwright scenario
``test_a_page_with_no_outline_takes_no_desktop_column_and_does_not_overflow``
as development data, on the named site (default FORCE_SITE_NAME, else DemoDev):

* ``QA Ended Access Course`` (slug ``qa-ended-access-course``): a 30-day time limit, one
  form item, and a ``CourseDeadlineConfig`` with end_course_access on and
  after_access_ended ``nothing``;
* ``qa.ended@email.com`` / ``testpass123``: a login-ready learner in the site's default
  organisation, registered on that course with a progress record dated a year back and
  a completed attempt at the form a year back.

The access window (registration + 30 days) closed eleven months ago, so the form's
results page renders with ``hide_outline_panel`` set.

Idempotent: re-running refreshes the course, the config and the dates. It deletes
nothing.

Usage:
    uv run python manage.py qa_create_ended_access_learner [SITE_NAME]
"""

from __future__ import annotations

from datetime import timedelta
from typing import cast

import djclick as click
from allauth.account.models import EmailAddress

from django.contrib.contenttypes.models import ContentType as DjangoContentType
from django.contrib.sites.models import Site
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import LegalConsentFactory, UserFactory
from freedom_ls.accounts.legal_docs import get_legal_doc
from freedom_ls.accounts.models import LegalConsent, User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CourseVisibility,
)
from freedom_ls.deadlines.models import (
    AfterAccessEnded,
    CourseDeadlineConfig,
    DeadlineSwitch,
)
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_management.factories import (
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Learner, LearnerCourseRegistration
from freedom_ls.learner_progress.attempts import ensure_attempt
from freedom_ls.learner_progress.factories import CourseProgressFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_argument

PASSWORD = "testpass123"  # noqa: S105  # pragma: allowlist secret  # dev-only QA credential
LEARNER_EMAIL = "qa.ended@email.com"
COURSE_SLUG = "qa-ended-access-course"
COURSE_TITLE = "QA Ended Access Course"
FORM_SLUG = "qa-ended-access-form"
FORM_TITLE = "QA Ended Access Form"
TIME_LIMIT_DAYS = 30
REGISTERED_DAYS_AGO = 365


def _get_site(site_name: str) -> Site:
    try:
        return Site.objects.get(name=site_name)
    except Site.DoesNotExist as e:
        available = list(Site.objects.values_list("name", flat=True))
        raise click.ClickException(
            f"Site '{site_name}' not found. Available: {available}"
        ) from e


def _user(site: Site) -> User:
    """A login-ready user: password PASSWORD, verified email, legal consents given."""
    user: User | None = User._base_manager.filter(email=LEARNER_EMAIL).first()
    if user is None:
        user = cast(
            User,
            UserFactory(
                site=site,
                email=LEARNER_EMAIL,
                first_name="Eddie",
                last_name="Ended",
                password=PASSWORD,
            ),
        )
    else:
        user.is_active = True
        user.set_password(PASSWORD)
        user.save(update_fields=["is_active", "password"])
    EmailAddress.objects.update_or_create(
        user=user, email=LEARNER_EMAIL, defaults={"verified": True, "primary": True}
    )
    for doc_type in ("terms", "privacy"):
        if LegalConsent._base_manager.filter(
            user=user, site=site, document_type=doc_type
        ).exists():
            continue
        doc = get_legal_doc(site, doc_type)
        LegalConsentFactory(
            site=site,
            user=user,
            document_type=doc_type,
            document_version=doc.version if doc else "1.0",
            git_hash=doc.git_hash if doc else "qa",
        )
    return user


def _course(site: Site) -> Course:
    course: Course | None = Course._base_manager.filter(
        site=site, slug=COURSE_SLUG
    ).first()
    if course is None:
        course = cast(
            Course,
            CourseFactory(
                site=site,
                slug=COURSE_SLUG,
                title=COURSE_TITLE,
                description="QA course whose access window has ended.",
                content=f"## {COURSE_TITLE}\n\nA QA course whose access has ended.\n",
            ),
        )
    course.title = COURSE_TITLE
    course.time_limit_days = TIME_LIMIT_DAYS
    course.visibility = CourseVisibility.PUBLISHED
    course.access_config = {"access_type": "free"}
    course.save(
        update_fields=["title", "time_limit_days", "visibility", "access_config"]
    )
    CourseDeadlineConfig._base_manager.update_or_create(
        course=course,
        defaults={
            "site": site,
            "end_course_access": DeadlineSwitch.ON,
            "after_access_ended": AfterAccessEnded.NOTHING,
        },
    )
    return course


def _form_placement(site: Site, course: Course) -> ContentCollectionItem:
    form: Form | None = Form._base_manager.filter(site=site, slug=FORM_SLUG).first()
    if form is None:
        form = cast(Form, FormFactory(site=site, slug=FORM_SLUG, title=FORM_TITLE))
    item: ContentCollectionItem | None = ContentCollectionItem._base_manager.filter(
        site=site,
        collection_type=DjangoContentType.objects.get_for_model(Course),
        collection_id=course.pk,
        child_type=DjangoContentType.objects.get_for_model(Form),
        child_id=form.pk,
    ).first()
    if item is None:
        item = cast(
            ContentCollectionItem,
            ContentCollectionItemFactory(
                site=site, collection_object=course, child_object=form, order=0
            ),
        )
    return item


def _record(site: Site, user: User, course: Course) -> CourseProgress:
    default_org = get_default_organisation(site)
    learner = cast(
        Learner,
        LearnerFactory(user=user, organisation=default_org, site=default_org.site),
    )
    registration: LearnerCourseRegistration | None = (
        LearnerCourseRegistration._base_manager.filter(
            superseded_at__isnull=True, learner=learner, course=course
        ).first()
    )
    if registration is None:
        registration = cast(
            LearnerCourseRegistration,
            LearnerCourseRegistrationFactory(
                site=site, learner=learner, course=course, is_active=True
            ),
        )
    elif not registration.is_active:
        registration.is_active = True
        registration.save(update_fields=["is_active"])
    record: CourseProgress | None = CourseProgress._base_manager.filter(
        learner=learner, course=course, learner_registration=registration
    ).first()
    if record is None:
        record = cast(
            CourseProgress,
            CourseProgressFactory(
                site=site,
                learner=learner,
                course=course,
                learner_registration=registration,
            ),
        )
    return record


@click.command()
@seed_site_name_argument()
def command(site_name: str) -> None:
    """Seed a learner whose course access ended under a no-outline policy.

    SITE_NAME is the site to create data on (default: FORCE_SITE_NAME, else DemoDev).
    """
    site = _get_site(site_name)
    user = _user(site)
    course = _course(site)
    placement = _form_placement(site, course)
    record = _record(site, user, course)

    long_ago = timezone.now() - timedelta(days=REGISTERED_DAYS_AGO)
    # The access window counts from the record's created_at; auto_now_add only
    # applies on insert, so a plain update moves it back.
    CourseProgress._base_manager.filter(pk=record.pk).update(created_at=long_ago)
    attempt = ensure_attempt(record, placement)
    attempt.completed_time = long_ago
    attempt.save(update_fields=["completed_time"])

    results_path = reverse(
        "learner_interface:course_form_complete",
        kwargs={"course_slug": course.slug, "index": 1},
    )
    click.secho("--- Ended access learner ---", fg="cyan", bold=True)
    click.echo(f"SITE {site.name} ({site.domain})")
    click.echo(f"LOGIN {LEARNER_EMAIL} / {PASSWORD}  user_pk={user.pk}")
    click.echo(
        f"COURSE '{course.title}' slug={course.slug} pk={course.pk} "
        f"time_limit_days={TIME_LIMIT_DAYS} after_access_ended=nothing"
    )
    click.echo(
        f"RECORD pk={record.pk} created_at={long_ago:%Y-%m-%d} "
        f"attempt pk={attempt.pk} completed={long_ago:%Y-%m-%d}"
    )
    click.echo(f"OUTLINE-HIDDEN PAGE {results_path}")
