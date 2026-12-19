"""Create (or reset) login-ready learners registered on courses, with no form attempts.

For QA of a course's quizzes from a clean start: each learner is active, has a
verified primary email (allauth), is registered individually on every given
course in the Your Brand organisation, and owns no ``FormProgress`` for any
form in those courses. Re-running resets an existing learner to that state:
their attempts on those courses' forms are deleted (printed first, with the
cascade counts). Nothing outside the given courses is touched.

A password is set only when the learner is created, or when ``--password`` is
passed. A re-run without it leaves an existing learner's password alone. The
default password is a development-only value, never a real credential.

Usage:
    uv run python manage.py qa_create_fresh_course_learners DemoDev \
        --email qa-learner-a@example.com --email qa-learner-b@example.com \
        --course-slug functionality-demo-shuffled-quiz \
        --course-slug functionality-demo-show-end-with-quiz
"""

from typing import cast

import djclick as click
from allauth.account.models import EmailAddress

from django.contrib.sites.models import Site

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.models import Form, FormProgress
from freedom_ls.qa_helpers.management.commands.qa_create_dashboard_paging_fixtures import (
    _get_course,
    _get_site,
    _register,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_argument

DEV_PASSWORD = "testpass123"  # noqa: S105  # pragma: allowlist secret  # dev-only QA credential


def _name_from_email(email: str) -> tuple[str, str]:
    """First and last name from the email's local part, title-cased.

    ``rory.flynn@x.test`` gives ("Rory", "Flynn"); a local part with no dot is
    the first name alone.
    """
    first, _, last = email.split("@", 1)[0].partition(".")
    return first.title(), last.replace(".", " ").title()


def _ensure_user(site: Site, email: str, password: str | None) -> User:
    """The learner, created or refreshed to active.

    An existing learner's password changes only when ``password`` is given. A new
    learner gets ``password``, or the development password when it is ``None``.
    """
    existing: User | None = User.objects.filter(email=email).first()
    if existing is not None:
        if existing.site_id != site.pk:
            raise click.ClickException(
                f"User '{email}' exists on site id {existing.site_id}, "
                f"not '{site.name}'."
            )
        existing.is_active = True
        update_fields = ["is_active"]
        if password is not None:
            existing.set_password(password)
            update_fields.append("password")
        existing.save(update_fields=update_fields)
        user = existing
    else:
        first_name, last_name = _name_from_email(email)
        user = cast(
            User,
            UserFactory(
                email=email,
                first_name=first_name,
                last_name=last_name,
                is_active=True,
                password=password or DEV_PASSWORD,
                site=site,
            ),
        )
    EmailAddress.objects.update_or_create(
        user=user,
        email=user.email,
        defaults={"verified": True, "primary": True},
    )
    return user


def _course_forms(courses: list[Course]) -> list[Form]:
    return [
        item
        for course in courses
        for item in course.viewable_items()
        if isinstance(item, Form)
    ]


def _clear_form_progress(user: User, forms: list[Form]) -> None:
    """Print, delete and confirm the user's FormProgress rows on these forms."""
    rows = FormProgress.objects.filter(user=user, form__in=forms).select_related("form")
    found = list(rows)
    click.echo(f"  FormProgress rows found: {len(found)}")
    for row in found:
        click.echo(
            f"    removing {row.pk} form={row.form.slug} "
            f"completed={row.completed_time} site_id={row.site_id}"
        )
    if found:
        total, per_model = rows.delete()
        click.echo(f"    deleted {total} row(s): {per_model}")
    remaining = FormProgress.objects.filter(user=user, form__in=forms).count()
    click.echo(f"  FormProgress rows remaining: {remaining}")


@click.command()
@seed_site_name_argument()
@click.option("--email", "emails", multiple=True, required=True, help="Repeatable.")
@click.option(
    "--course-slug", "course_slugs", multiple=True, required=True, help="Repeatable."
)
@click.option(
    "--password",
    default=None,
    help=f"Set the password, also on an existing learner. New learners get {DEV_PASSWORD}.",
)
def command(
    site_name: str,
    emails: tuple[str, ...],
    course_slugs: tuple[str, ...],
    password: str | None,
) -> None:
    """Create or reset learners registered on courses with no form attempts."""
    site = _get_site(site_name)
    courses = [_get_course(site, slug) for slug in course_slugs]
    forms = _course_forms(courses)
    click.secho(f"Site: {site.name} ({site.domain})", fg="cyan", bold=True)
    click.echo("Forms in scope: " + ", ".join(form.slug for form in forms))

    for email in emails:
        user = _ensure_user(site, email, password)
        click.secho(f"\nLearner {email} (pk {user.pk})", fg="green", bold=True)
        for course in courses:
            _register(user, course, site)
            click.echo(f"  registered on {course.title} ({course.slug})")
        _clear_form_progress(user, forms)
