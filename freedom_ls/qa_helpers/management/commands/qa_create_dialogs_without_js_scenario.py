"""Seed the browser-QA data set for panel-framework dialogs without JavaScript.

Run ``create_demo_data --yes`` (DemoDev, demodev@email.com, the default
organisation with "Cohort 2025.03.04" holding 50 learners and the empty
"Cohort 2025.04.06") and ``content_save demo_content DemoDev`` first. This
command then builds, idempotently, in ``--organisation-slug`` (the site's default
organisation when it is not given):

* The QA admin (demodev@email.com) gets an active StaffMember row,
  site_admin and organisation_admin, and a profile picture when it has none.
* Learners with a direct registration on one course, enough for the course's
  learners table to reach ``--num-learners`` rows. Twelve of the first names
  share "Mar", so a narrowing by name still spans more than one page.
* Two cohort staff on the staffed cohort: one cohort_admin, one
  cohort_viewer, so "Change role", "Change cohorts" and "Remove from cohort"
  are offered on their rows. The second cohort stays the move destination.
* Two learners who are not staff and share "Quill" in their surnames:
  candidates for the "Add staff member" / "Add role" search. A re-run takes
  away what an earlier QA pass gave them: their active roles on the
  organisation and its cohorts are deactivated and their StaffMember rows in
  the organisation deleted.
* A plain learner with no role at all, for the 403 checks.
* Aisha Mokoena in the staffed cohort with one message from its
  cohort_admin, so the QA admin sees that conversation under "Other educator
  conversations" on her Messages tab. The message has a fixed client key, so a
  re-run sends nothing new.

Every created user's password is their own email address, with a verified
primary EmailAddress. Re-running resets names and passwords and tops up rather
than duplicating.

Usage:
    uv run python manage.py qa_create_dialogs_without_js_scenario
    uv run python manage.py qa_create_dialogs_without_js_scenario --site-name DemoDev \
        --course-slug functionality-demo-show-end-with-quiz --num-learners 24
"""

from __future__ import annotations

import uuid

import djclick as click
from PIL import Image

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.core.files.base import ContentFile
from django.db import transaction

from freedom_ls.accounts.images import PROFILE_PICTURE_SIDE, encode_profile_picture
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.panels.course.data_tables import (
    CourseLearnerRegistrationDataTable,
)
from freedom_ls.learner_management.factories import CohortMembershipFactory
from freedom_ls.learner_management.models import (
    Cohort,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
    StaffMember,
)
from freedom_ls.learner_management.utils import ensure_learner
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_dashboard_paging_fixtures import (
    _get_course,
    _get_or_create_user,
    _register,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_create_profile_picture_messaging_scenario import (
    _ensure_admin_staff,
    _send,
)
from freedom_ls.qa_helpers.seed_defaults import seed_organisation, seed_site_name_option
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment
from freedom_ls.role_based_permissions.utils import (
    assign_object_role,
    deactivate_object_role,
)

ADMIN_EMAIL = "demodev@email.com"
EMAIL_DOMAIN = "example.com"
PICTURE_COLOUR = (30, 144, 255)

#: Twelve first names sharing "Mar", then fillers. Surnames are distinct.
LEARNER_NAMES: tuple[tuple[str, str], ...] = (
    ("Marcus", "Abara"),
    ("Maria", "Bennett"),
    ("Marta", "Castillo"),
    ("Martin", "Dlamini"),
    ("Marjorie", "Evans"),
    ("Mariam", "Farouk"),
    ("Marlon", "Gumede"),
    ("Margot", "Hill"),
    ("Marisol", "Ibarra"),
    ("Marco", "Jansen"),
    ("Marika", "Kowalski"),
    ("Mark", "Lindqvist"),
    ("Aisha", "Mokoena"),
    ("Ben", "Naidoo"),
    ("Chloe", "Oduya"),
    ("Daniel", "Pillay"),
    ("Esther", "Quinn"),
    ("Femi", "Roberts"),
    ("Grace", "Sithole"),
    ("Hugo", "Tanaka"),
    ("Isla", "Umeh"),
    ("Jonah", "Visser"),
    ("Kemi", "Williams"),
    ("Liam", "Xaba"),
)

#: (first, last, cohort role) for the staffed cohort.
COHORT_STAFF: tuple[tuple[str, str, str], ...] = (
    ("Priya", "Staffordshire", "cohort_admin"),
    ("Tomas", "Staffelbach", "cohort_viewer"),
)
CANDIDATES: tuple[tuple[str, str], ...] = (
    ("Zephyrine", "Quillfeather"),
    ("Barnaby", "Quillon"),
)
PLAIN_LEARNER: tuple[str, str] = ("Nolan", "Noaccess")
#: The learner the staffed cohort's cohort_admin has written to.
MESSAGED_LEARNER: tuple[str, str] = ("Aisha", "Mokoena")
OVERSIGHT_MESSAGE = "Hi Aisha, how are you finding the course so far?"
OVERSIGHT_MESSAGE_KEY = uuid.UUID("5e0c7a2b-41d9-4f3a-8b6e-2c9d1f7a4e58")


def _email(first: str, last: str) -> str:
    return f"qa.dlg.{first.lower()}.{last.lower()}@{EMAIL_DOMAIN}"


def _ensure_picture(user: User) -> str:
    """Give `user` a solid square picture unless they already have one."""
    if user.profile_picture:
        return f"kept {user.profile_picture.name}"
    image = Image.new(
        "RGB", (PROFILE_PICTURE_SIDE, PROFILE_PICTURE_SIDE), PICTURE_COLOUR
    )
    user.profile_picture.save(
        "picture.webp", ContentFile(encode_profile_picture(image))
    )
    return f"uploaded {user.profile_picture.name}"


def _cohort(site: Site, organisation: Organisation, name: str) -> Cohort:
    cohort: Cohort | None = Cohort._base_manager.filter(
        site=site, organisation=organisation, name=name
    ).first()
    if cohort is None:
        raise click.ClickException(
            f"Cohort '{name}' not found in '{organisation.slug}'. "
            "Run create_demo_data --yes first."
        )
    return cohort


def _clear_staff_access(user: User, organisation: Organisation) -> None:
    """Return `user` to a non-staff candidate in `organisation`: deactivate
    their active roles on it and its cohorts, delete their StaffMember rows."""
    targets: list[Organisation | Cohort] = [
        organisation,
        *Cohort._base_manager.filter(organisation=organisation),
    ]
    by_key = {
        (ContentType.objects.get_for_model(target).pk, str(target.pk)): target
        for target in targets
    }
    grants = ObjectRoleAssignment._base_manager.filter(user=user, is_active=True)
    for grant in grants:
        target = by_key.get((grant.content_type_id, grant.object_id))
        if target is None:
            continue
        click.secho(
            f"Deactivating {grant.role} on {target} for {user.email}", fg="yellow"
        )
        deactivate_object_role(user, target, grant.role)
    deleted = StaffMember._base_manager.filter(
        user=user, organisation=organisation
    ).delete()
    if deleted[0]:
        click.secho(f"Deleted StaffMember rows of {user.email}: {deleted}", fg="yellow")


def _ensure_member(site: Site, learner: Learner, cohort: Cohort) -> None:
    if not CohortMembership._base_manager.filter(
        learner=learner, cohort=cohort
    ).exists():
        CohortMembershipFactory(site=site, learner=learner, cohort=cohort)


def _learner_rows(
    course: Course, organisation: Organisation
) -> list[LearnerCourseRegistration]:
    return list(
        LearnerCourseRegistration._base_manager.filter(
            course=course,
            learner__organisation=organisation,
            superseded_at__isnull=True,
        )
        .select_related("learner__user")
        .order_by("learner__user__first_name", "learner__user__last_name")
    )


@click.command()
@seed_site_name_option("--site-name", "site_name")
@click.option("--organisation-slug", default=None)
@click.option(
    "--course-slug", default="functionality-demo-show-end-with-quiz", show_default=True
)
@click.option("--num-learners", default=24, type=int, show_default=True)
@click.option("--staffed-cohort", default="Cohort 2025.03.04", show_default=True)
@click.option("--second-cohort", default="Cohort 2025.04.06", show_default=True)
def command(
    site_name: str,
    organisation_slug: str | None,
    course_slug: str,
    num_learners: int,
    staffed_cohort: str,
    second_cohort: str,
) -> None:
    """Seed the dialogs-without-JavaScript QA data set."""
    if not 0 < num_learners <= len(LEARNER_NAMES):
        raise click.ClickException(f"--num-learners must be 1..{len(LEARNER_NAMES)}.")
    site = Site.objects.get(name=site_name)
    organisation = seed_organisation(site, organisation_slug)
    course = _get_course(site, course_slug)
    staffed = _cohort(site, organisation, staffed_cohort)
    second = _cohort(site, organisation, second_cohort)
    admin = User._base_manager.filter(site=site, email=ADMIN_EMAIL).first()
    if admin is None:
        raise click.ClickException(
            f"No {ADMIN_EMAIL} on site '{site.name}'. Run create_demo_data --yes first."
        )

    _pin_current_site(site)
    with _site_context(site), transaction.atomic():
        _ensure_admin_staff(site, admin, organisation)
        click.echo(f"Admin picture: {_ensure_picture(admin)}")

        for first, last in LEARNER_NAMES[:num_learners]:
            _register(
                _get_or_create_user(site, _email(first, last), first, last),
                course,
                site,
                organisation,
            )

        staff: list[tuple[User, str]] = []
        for first, last, role in COHORT_STAFF:
            user = _get_or_create_user(site, _email(first, last), first, last)
            assign_object_role(user, staffed, role, assigned_by=admin)
            staff.append((user, role))

        candidates: list[Learner] = []
        for first, last in CANDIDATES:
            user = _get_or_create_user(site, _email(first, last), first, last)
            _clear_staff_access(user, organisation)
            candidates.append(ensure_learner(user, organisation))
        plain = ensure_learner(
            _get_or_create_user(site, _email(*PLAIN_LEARNER), *PLAIN_LEARNER),
            organisation,
        )

        messaged = ensure_learner(
            _get_or_create_user(site, _email(*MESSAGED_LEARNER), *MESSAGED_LEARNER),
            organisation,
        )
        _ensure_member(site, messaged, staffed)
        educator = staff[0][0]
        conversation = _send(
            site, educator, messaged.user, OVERSIGHT_MESSAGE, OVERSIGHT_MESSAGE_KEY
        )

    rows = _learner_rows(course, organisation)
    page_size = CourseLearnerRegistrationDataTable.get_page_size()
    base = f"/educator/organisations/{organisation.slug}"
    click.secho("\n--- Dialogs without JavaScript QA data ---", fg="cyan", bold=True)
    click.echo(f"Site: {site.name} [{site.pk}]  Organisation: {organisation.slug}")
    click.echo(f"Admin: {ADMIN_EMAIL} picture={admin.profile_picture.name}")
    click.echo(
        f"Course: {course.title} [{course.slug}] pk={course.pk}: {len(rows)} direct "
        f"registrations, page_size={page_size}, pages={-(-len(rows) // page_size)}"
    )
    for position, registration in enumerate(rows, start=1):
        user = registration.learner.user
        click.echo(
            f"  p{(position - 1) // page_size + 1} {user.first_name} {user.last_name} "
            f"<{user.email}> learner={registration.learner.pk} active={registration.is_active}"
        )
    click.echo(f"Staffed cohort: {staffed.name} pk={staffed.pk}")
    for user, role in staff:
        click.echo(f"  {role}: {user.first_name} {user.last_name} <{user.email}>")
    click.echo(f"Second cohort: {second.name} pk={second.pk}")
    for learner in candidates:
        click.echo(
            f"Candidate: {learner.user.first_name} {learner.user.last_name} <{learner.user.email}> learner={learner.pk}"
        )
    click.echo(f"Plain learner: {plain.user.email} learner={plain.pk}")
    click.echo(
        f"Conversation {conversation.pk}: {educator.email} -> {messaged.user.email} "
        f"(learner={messaged.pk}, member of {staffed.name})"
    )
    click.echo(f"Course page: {base}/courses/{course.pk}")
    click.echo(f"Cohort page: {base}/cohorts/{staffed.pk}")
    click.echo(f"Staff: {base}/staff")
    click.echo(f"Oversight tab: {base}/learners/{messaged.pk}/__tabs/messages")
