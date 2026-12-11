"""Seed audit log entries whose subjects name people, for the Audit log's
Who/Target columns and the learner and cohort History tabs.

Every entry the product writes goes through its real writer:
give_extra_attempts, revoke_extra_attempts, moderate_mark,
record_question_view (surface attempt_review), the learner Messages panel's
view_conversation action (a real htmx GET, so conversation.viewed is written
by the view), approve_application, reject_application and
force_delete_learners. The writer's record_entry and record_run_summary are
called directly only for the shapes no product code writes: an entry in the
old shape, a two-person entry, a bulk run and a cohort entry.

Builds, in the site's default organisation:

- course "Audit subjects QA course" holding "Audit subjects quiz" (2
  attempts, pass mark 80%), registered to cohort "QA Target cohort"
- learners Ada Lovelace and Maximiliana Wilhelmina Fotheringham-Smythe, both
  in QA Target cohort, each with one failed sitting
- Ada: extra attempts given then revoked, a mark moderated, the attempt's
  paper viewed, and her conversation with tutor Quinn Tutor opened by the admin
- Maximiliana: extra attempts given
- Gone Learner: extra attempts given, then the Learner force deleted
- course "Audit subjects QA application course": Grace Hopper's application
  approved, an applicant with no account rejected
- a bulk run of three entries and its summary
- qa-auditor@example.com, a staff member with cohort_viewer on "QA Auditor
  cohort" (Maximiliana only)

Audit entries are append-only, so this refuses to run twice: it stops when
"QA Target cohort" already exists in the organisation.

Usage:
    uv run python manage.py qa_create_audit_log_subjects_scenario
    uv run python manage.py qa_create_audit_log_subjects_scenario --organisation-slug demodev
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import cast
from uuid import uuid4

import djclick as click

from django.contrib import admin
from django.contrib.sites.models import Site
from django.db import transaction
from django.test import Client, RequestFactory
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.writer import record_entry, record_run_summary
from freedom_ls.comms.factories import ConversationFactory, MessageFactory
from freedom_ls.comms.models import Conversation
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
)
from freedom_ls.content_engine.models import Course, CourseVisibility
from freedom_ls.course_applications.factories import CourseApplicationFactory
from freedom_ls.course_applications.models import CourseApplication
from freedom_ls.course_applications.transitions import (
    approve_application,
    reject_application,
)
from freedom_ls.educator_interface.panels.learner.quiz_attempt import (
    QuizAttemptConfig,
)
from freedom_ls.form_engine.models import Form, FormProgress, FormQuestion
from freedom_ls.learner_management.capabilities import record_question_view
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.utils import (
    ensure_staff_member,
    register_cohort_for_course,
)
from freedom_ls.learner_progress.extra_attempts import (
    give_extra_attempts,
    revoke_extra_attempts,
)
from freedom_ls.learner_progress.force_delete import force_delete_learners
from freedom_ls.learner_progress.mark_moderation import moderate_mark
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import course_progress_for
from freedom_ls.learner_progress.utils import (
    ensure_course_progress_record,
    ensure_course_progress_records_for_cohort_registration,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _collection_item_for,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_seed_attempt_status import (
    ADMIN_EMAIL,
    PASSWORD,
    PersonSpec,
    QuizSpec,
    SittingSpec,
    create_quiz,
    create_user,
    file_path_for,
    sit,
)
from freedom_ls.qa_helpers.seed_defaults import (
    SEED_ORGANISATION_DEFAULT_LABEL,
    default_seed_site,
    seed_organisation,
)
from freedom_ls.role_based_permissions.utils import assign_object_role

COHORT_NAME = "QA Target cohort"
AUDITOR_COHORT_NAME = "QA Auditor cohort"
COURSE_TITLE = "Audit subjects QA course"
COURSE_SLUG = "audit-subjects-qa-course"
APPLICATION_COURSE_TITLE = "Audit subjects QA application course"
APPLICATION_COURSE_SLUG = "audit-subjects-qa-application-course"
REASON = "QA: audit log subjects scenario"
REJECTION_MESSAGE = "Thank you for applying. The course is full this term."
QUIZ = QuizSpec(
    "subjects",
    "Audit subjects quiz",
    max_attempts=2,
    pass_mark=80,
    slug_prefix="audit-subjects-qa",
)

ADA = PersonSpec("ada@example.com", "Ada", "Lovelace")
MAXIMILIANA = PersonSpec(
    "maximiliana@example.com", "Maximiliana Wilhelmina", "Fotheringham-Smythe"
)
GONE = PersonSpec("gone@example.com", "Gone", "Learner")
GRACE = PersonSpec("grace@example.com", "Grace", "Hopper")
TUTOR = PersonSpec("qa-tutor@example.com", "Quinn", "Tutor")
AUDITOR = PersonSpec("qa-auditor@example.com", "Quentin", "Auditor")
PEOPLE = (ADA, MAXIMILIANA, GONE, GRACE, TUTOR, AUDITOR)


def _refuse_rerun(organisation: Organisation) -> None:
    if Cohort._base_manager.filter(
        organisation=organisation, name=COHORT_NAME
    ).exists():
        raise click.ClickException(
            f"{COHORT_NAME!r} already exists in {organisation.slug}; audit entries "
            "are append-only, so this command does not run twice."
        )
    taken = sorted(
        User._base_manager.filter(
            email__in=[person.email for person in PEOPLE]
        ).values_list("email", flat=True)
    )
    if taken:
        raise click.ClickException(f"These users already exist: {', '.join(taken)}.")


def _course(site: Site, title: str, slug: str, **fields: object) -> Course:
    return cast(
        Course,
        CourseFactory(
            title=title,
            slug=slug,
            description=f"{title}: seeded for the audit log QA.",
            file_path=file_path_for("courses", f"{slug}.md"),
            site=site,
            **fields,
        ),
    )


def _learner(person: PersonSpec, organisation: Organisation) -> Learner:
    user = create_user(person, organisation.site)
    return cast(
        Learner,
        LearnerFactory(user=user, organisation=organisation, site=organisation.site),
    )


def _record(learner: Learner, course: Course) -> CourseProgress:
    record = course_progress_for(learner.user, course)
    if record is None:
        raise click.ClickException(f"{learner.user.email} has no record on {course}.")
    return record


def _give(
    learner: Learner, course: Course, form: Form, admin_user: User, count: int
) -> None:
    record = _record(learner, course)
    give_extra_attempts(
        record,
        _collection_item_for(course, form),
        actor=admin_user,
        count=count,
        reason=REASON,
        start_now=False,
        expected_course_progress_id=record.pk,
    )


def _open_conversation(
    site: Site, admin_user: User, learner: Learner, conversation: Conversation
) -> None:
    """Open the conversation the way the Messages tab does: an htmx GET to
    the panel's view_conversation action, which writes conversation.viewed."""
    path = reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": learner.organisation.slug,
            "path_string": f"learners/{learner.pk}/__tabs/messages",
        },
    )
    client = Client(HTTP_HOST=site.domain)
    client.force_login(admin_user)
    response = client.get(
        f"{path}/__panels/others/__actions/view_conversation",
        {"conversation": str(conversation.pk)},
        HTTP_HX_REQUEST="true",
    )
    if response.status_code != 200:
        raise click.ClickException(
            f"Opening the conversation returned {response.status_code}."
        )


@click.command()
@click.option(
    "--organisation-slug", default=None, show_default=SEED_ORGANISATION_DEFAULT_LABEL
)
def command(organisation_slug: str | None) -> None:
    """Seed people-subject audit entries for the Audit log and History tabs."""
    organisation = seed_organisation(default_seed_site(), organisation_slug)
    site = organisation.site
    _pin_current_site(site)
    started = timezone.now()
    admin_user = User._base_manager.get(email=ADMIN_EMAIL, site=site)
    with _site_context(site):
        with transaction.atomic():
            _refuse_rerun(organisation)
            gone = _seed(site, organisation, admin_user)
        # In its own transaction once the seed has committed: the on-commit
        # receivers of Gone Learner's registration read the learner.
        _force_delete(gone, admin_user)
    _report(site, organisation, started)


def _force_delete(learner: Learner, admin_user: User) -> None:
    """Force delete the learner the way the admin action does, leaving the
    entries that name them pointing at nothing."""
    request = RequestFactory().post("/")
    request.user = admin_user
    force_delete_learners(
        [learner],
        actor=admin_user,
        reason=REASON,
        request=request,
        admin_site=admin.site,
    )


def _seed(site: Site, organisation: Organisation, admin_user: User) -> Learner:
    """Everything but the force delete; returns Gone Learner."""

    course = _course(site, COURSE_TITLE, COURSE_SLUG)
    form = create_quiz(QUIZ, site)
    ContentCollectionItemFactory(
        collection_object=course, child_object=form, order=0, site=site
    )

    ada = _learner(ADA, organisation)
    maximiliana = _learner(MAXIMILIANA, organisation)
    gone = _learner(GONE, organisation)
    cohort = cast(
        Cohort, CohortFactory(name=COHORT_NAME, organisation=organisation, site=site)
    )
    for learner in (ada, maximiliana):
        CohortMembershipFactory(learner=learner, cohort=cohort, site=site)
    register_cohort_for_course(cohort, course, actor=admin_user)
    ensure_course_progress_records_for_cohort_registration(
        CohortCourseRegistration.objects.get(cohort=cohort, course=course)
    )
    gone_registration = cast(
        LearnerCourseRegistration,
        LearnerCourseRegistrationFactory(learner=gone, course=course, site=site),
    )
    ensure_course_progress_record(gone, course, gone_registration)

    recent = timezone.now().replace(microsecond=0) - timedelta(minutes=5)
    sittings: dict[str, FormProgress] = {}
    for person, learner in ((ADA, ada), (MAXIMILIANA, maximiliana), (GONE, gone)):
        sittings[person.email] = sit(
            SittingSpec(person, QUIZ, passed=False, took=timedelta(minutes=6)),
            learner.user,
            course,
            form,
            recent,
            site,
        )

    # 2. Ada: give, then revoke.
    _give(ada, course, form, admin_user, 2)
    ada_record = _record(ada, course)
    revoke_extra_attempts(
        ada_record,
        _collection_item_for(course, form),
        actor=admin_user,
        count=1,
        reason=REASON,
        expected_course_progress_id=ada_record.pk,
    )

    # 3. A moderated mark on Ada's sitting: her first answer, marked correct.
    ada_sitting = sittings[ADA.email]
    question = (
        FormQuestion.objects.filter(form_page__form=form).order_by("order").first()
    )
    if question is None:
        raise click.ClickException(f"{form.title} has no questions.")
    moderate_mark(
        sitting=ada_sitting,
        question=question,
        awarded=True,
        moderator=admin_user,
        reason=REASON,
        expected_current_id=None,
    )

    # 4. The attempt review's question view, then the conversation opened.
    record_question_view(
        actor=admin_user,
        target=ada_sitting,
        target_label=QuizAttemptConfig.get_instance_label(ada_sitting),
        organisation=organisation,
        subjects=[ada],
        details={
            "surface": "attempt_review",
            "forms": [{"id": str(form.pk), "title": form.title}],
        },
    )
    tutor = create_user(TUTOR, site)
    ensure_staff_member(tutor, organisation)
    assign_object_role(tutor, cohort, "cohort_viewer", assigned_by=admin_user)
    conversation = cast(Conversation, ConversationFactory(between=(tutor, ada.user)))
    MessageFactory(
        conversation=conversation, sender=tutor, body="How is the quiz going, Ada?"
    )
    MessageFactory(
        conversation=conversation, sender=ada.user, body="I need another try."
    )
    _open_conversation(site, admin_user, ada, conversation)

    # 5. The long-name learner.
    _give(maximiliana, course, form, admin_user, 1)

    # 6. An entry in the old shape: no details.
    record_entry(
        action="extra_attempts.given",
        actor=admin_user,
        target=ada_record,
        target_label="Old quiz, extra attempts",
        organisation=organisation,
        subjects=(ada,),
    )

    # 7. A non-person target naming two learners.
    record_entry(
        action="registration.added",
        actor=admin_user,
        target=course,
        target_label="Two-person entry",
        organisation=organisation,
        subjects=(ada, maximiliana),
        details={"course": course.title},
    )

    # 8. Gone Learner: an entry now; the learner is force deleted after commit.
    _give(gone, course, form, admin_user, 1)

    # 9. Applications: Grace approved, an applicant with no account rejected.
    application_course = _course(
        site,
        APPLICATION_COURSE_TITLE,
        APPLICATION_COURSE_SLUG,
        access_config={"access_type": "application_gated"},
        visibility=CourseVisibility.PUBLISHED,
    )
    grace = _learner(GRACE, organisation)
    approve_application(
        cast(
            CourseApplication,
            CourseApplicationFactory(
                user=grace.user,
                course=application_course,
                organisation=organisation,
                site=site,
            ),
        ),
        actor=admin_user,
    )
    reject_application(
        cast(
            CourseApplication,
            CourseApplicationFactory(
                anonymous=True,
                course=application_course,
                organisation=organisation,
                site=site,
            ),
        ),
        actor=admin_user,
        message=REJECTION_MESSAGE,
    )

    # 10. A bulk run of three entries and its summary.
    run_id = uuid4()
    for learner in (ada, maximiliana, ada):
        record_entry(
            action="registration.added",
            actor=admin_user,
            target=course,
            target_label=f"{course.title} registration",
            organisation=organisation,
            subjects=(learner,),
            details={"course": course.title},
            run_id=run_id,
        )
    record_run_summary(
        action="bulk_action.completed",
        run_id=run_id,
        organisation=organisation,
        actor=admin_user,
        counts={"changed": 3, "skipped": 0, "failed": 0},
        reason=REASON,
        bulk_action="registration.added",
    )

    # 11. The auditor: view_learner on a cohort Ada is not in, so Ada shows as
    # an unlinked chip. The demodev role config's audit_reader would grant the
    # Audit log without view_learner, but other sites' role configs lack it,
    # so it is not assigned here.
    auditor = create_user(AUDITOR, site)
    auditor_cohort = cast(
        Cohort,
        CohortFactory(name=AUDITOR_COHORT_NAME, organisation=organisation, site=site),
    )
    CohortMembershipFactory(learner=maximiliana, cohort=auditor_cohort, site=site)
    ensure_staff_member(auditor, organisation)
    assign_object_role(auditor, auditor_cohort, "cohort_viewer", assigned_by=admin_user)

    # 12. An entry for the cohort's History tab.
    record_entry(
        action="extra_attempts.given",
        actor=admin_user,
        target=course,
        target_label="Cohort quiz, extra attempts",
        organisation=organisation,
        subjects=(cohort, ada),
    )
    return gone


def _report(site: Site, organisation: Organisation, started: datetime) -> None:
    educator = f"/educator/organisations/{organisation.slug}"
    click.secho("\n--- Audit log subjects QA data ---", fg="cyan", bold=True)
    click.echo(f"Site: {site.name} ({site.domain}) [id {site.pk}]")
    click.echo(f"Organisation: {organisation.name} slug={organisation.slug}")
    click.echo(f"Audit log: {educator}/audit-log")
    for person in PEOPLE:
        user = User._base_manager.get(email=person.email)
        learner = Learner._base_manager.filter(
            user=user, organisation=organisation
        ).first()
        line = f"{person.first_name} {person.last_name} | {person.email} / {PASSWORD} | user pk={user.pk}"
        if learner is not None:
            line += f" | learner pk={learner.pk} {educator}/learners/{learner.pk}"
        click.echo(line)
    for cohort in Cohort._base_manager.filter(
        organisation=organisation, name__in=[COHORT_NAME, AUDITOR_COHORT_NAME]
    ):
        click.echo(
            f"Cohort '{cohort.name}' pk={cohort.pk} {educator}/cohorts/{cohort.pk}"
        )
    for course in Course._base_manager.filter(
        site=site, slug__in=[COURSE_SLUG, APPLICATION_COURSE_SLUG]
    ):
        click.echo(f"Course '{course.title}' pk={course.pk} slug={course.slug}")
    for sitting in FormProgress._base_manager.filter(
        form__slug=QUIZ.slug, form__site=site
    ).select_related("user"):
        owner = sitting.user.email if sitting.user else "-"
        click.echo(
            f"Sitting pk={sitting.pk} {owner} {educator}/quiz-attempts/{sitting.pk}"
        )
    for application in CourseApplication._base_manager.filter(
        course__slug=APPLICATION_COURSE_SLUG, course__site=site
    ):
        click.echo(
            f"Application pk={application.pk} state={application.state} "
            f"user={application.user_id}"
        )
    click.secho("\nEntries written:", bold=True)
    for entry in AuditLogEntry.unscoped.filter(
        organisation=organisation, created_at__gte=started
    ).order_by("created_at"):
        click.echo(
            f"  {entry.pk} {entry.action} | {entry.target_label!r} | "
            f"subjects={entry.subjects} run_id={entry.run_id}"
        )
