"""Seed the browser-QA data set for restarting a learner's course.

Run ``content_save ./demo_content DemoDev`` first. In the Your Brand
organisation this builds, through the services the
educator interface uses (``register_for_course``, ``add_to_cohort``,
``register_cohort_for_course``, ``deactivate_registration``):

* C1, ``functionality-demo-show-end-with-quiz`` (two topics, two quizzes), with
  a time limit set on its end quiz (the fifth item).
* C2, ``functionality-demo-course-parts``.
* Individual C1 registrations: Ada (100%, passed quizzes), Ben (50%: a failed
  then a passed sitting of the mid quiz), Cleo (untouched), Gia (75%, an open
  timed end quiz sitting with one answer saved, started now), Hal
  (deactivated), Ivy (part way on C1 and C2).
* Cohort "Winter Intake" (K1) on C1 with Dev (100%), Eve (part way) and Finn
  (not started); cohort "Night School" (K2) on C1 with no members.
* A cohort-only educator holding ``cohort_viewer`` on K1.
* Deadline config and a 30-day relative time-limit override on Ben's C1 run;
  deadline config on K1 and a 45-day relative override on K1's C1 registration.
* A webhook endpoint subscribed to every event type, at an ``.invalid`` host so
  deliveries are logged and never reach anyone.

Every persona's password is PASSWORD, with a verified primary EmailAddress.

Idempotent: a re-run adds nothing already there and restarts Gia's timed
sitting clock. Claire Dubois is kept restartable: when her C1 run has been
restarted, a re-run removes the restarted run's registration and progress record
and reopens her original run. Any other learner whose C1 run has been restarted
is left alone, so a re-run never writes progress onto a restarted run.

Usage:
    uv run python manage.py qa_create_course_restart_scenario
    uv run python manage.py qa_create_course_restart_scenario --time-limit 10
"""

from __future__ import annotations

from typing import cast
from uuid import UUID

import djclick as click
from allauth.account.models import EmailAddress

from django.contrib.sites.models import Site
from django.db import transaction
from django.http import QueryDict
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import ContentCollectionItem, Course
from freedom_ls.deadlines.factories import (
    CohortDeadlineConfigFactory,
    CohortDeadlineOverrideFactory,
    LearnerCourseRegistrationDeadlineConfigFactory,
    LearnerDeadlineOverrideFactory,
)
from freedom_ls.deadlines.models import (
    CohortDeadlineConfig,
    CohortDeadlineOverride,
    DeadlineKind,
    DeadlineSwitch,
    LearnerCourseRegistrationDeadlineConfig,
    LearnerDeadlineOverride,
)
from freedom_ls.form_engine.enums import OPTION_QUESTION_TYPES
from freedom_ls.form_engine.models import Form, FormProgress, FormQuestion
from freedom_ls.form_engine.queries import form_questions
from freedom_ls.learner_interface.utils import outstanding_items
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.learner_actions import (
    add_to_cohort,
    deactivate_registration,
    register_for_course,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
    RunStartReason,
)
from freedom_ls.learner_management.utils import (
    ensure_staff_member,
    register_cohort_for_course,
)
from freedom_ls.learner_progress.attempts import get_or_create_incomplete
from freedom_ls.learner_progress.models import CourseFormAttempt, CourseProgress
from freedom_ls.learner_progress.queries import course_progress_for
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_cohort_administration_scenario import (
    _ensure_cohort,
)
from freedom_ls.qa_helpers.management.commands.qa_create_dev_org_baseline import (
    _course,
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
from freedom_ls.webhooks.config import config as webhooks_config
from freedom_ls.webhooks.factories import WebhookEndpointFactory
from freedom_ls.webhooks.models import WebhookEndpoint

PASSWORD = "qa-password-123"  # noqa: S105  # pragma: allowlist secret  # dev-only QA credential
ADMIN_EMAIL = "demodev@email.com"
C1_SLUG = "functionality-demo-show-end-with-quiz"
C2_SLUG = "functionality-demo-course-parts"
# Items are found by the content uuid in the demo files' front matter, so a
# title change in the demo content does not break the seed.
TOPIC_1, MID_QUIZ, TOPIC_2, END_QUIZ = (
    UUID("4d833e14-c954-4879-80c3-d841528fa2da"),
    UUID("9d27cbca-7111-4571-8389-3399645f73d5"),
    UUID("af88edc9-edd6-4f81-b0d5-7ea452f3fcd2"),
    UUID("14d26cf3-4f47-4814-8eeb-eacfa1ef09d0"),
)
C1_ALL = (TOPIC_1, MID_QUIZ, TOPIC_2, END_QUIZ)
C2_PART_WAY = (
    UUID("0eb87da8-da75-48ee-9477-25a497526ca2"),
    UUID("bf056825-d56f-4407-a6a2-4442ef4f2938"),
)
K1_NAME, K2_NAME = "Winter Intake", "Night School"
EDUCATOR_EMAIL = "kim.tanaka@yourbrand.test"
WEBHOOK_DESCRIPTION = "Learning records sync: all events"
# .invalid is reserved (RFC 2606) and never resolves: deliveries are logged, never sent.
WEBHOOK_URL = "https://records.yourbrand.example.invalid/learning-events"
LEARNER_DEADLINE_DAYS = 30
COHORT_DEADLINE_DAYS = 45
REASON = "Winter intake onboarding"

#: letter -> (email, first name, last name).
LEARNERS = {
    "a": ("ada.nwosu@yourbrand.test", "Ada", "Nwosu"),
    "b": ("ben.kruger@yourbrand.test", "Ben", "Kruger"),
    "c": ("claire.dubois@yourbrand.test", "Claire", "Dubois"),
    "d": ("dev.kapoor@yourbrand.test", "Dev", "Kapoor"),
    "e": ("eve.hansen@yourbrand.test", "Eve", "Hansen"),
    "f": ("finn.murphy@yourbrand.test", "Finn", "Murphy"),
    "g": ("gia.bianchi@yourbrand.test", "Gia", "Bianchi"),
    "h": ("hal.jensen@yourbrand.test", "Hal", "Jensen"),
    "i": ("isaac.cohen@yourbrand.test", "Isaac", "Cohen"),
}
LEARNER_EMAILS = [email for email, _first, _last in LEARNERS.values()]


def _user(site: Site, email: str, first: str, last: str) -> User:
    """A login-ready user: password PASSWORD, verified primary EmailAddress."""
    user: User | None = User._base_manager.filter(email=email).first()
    if user is None:
        user = cast(
            User,
            UserFactory(
                site=site,
                email=email,
                first_name=first,
                last_name=last,
                password=PASSWORD,
            ),
        )
    else:
        user.is_active = True
        user.set_password(PASSWORD)
        user.save(update_fields=["is_active", "password"])
    EmailAddress.objects.update_or_create(
        user=user, email=email, defaults={"verified": True, "primary": True}
    )
    return user


def _learner(site: Site, org: Organisation, letter: str) -> Learner:
    email, first, last = LEARNERS[letter]
    user = _user(site, email, first, last)
    return cast(Learner, LearnerFactory(user=user, organisation=org, site=org.site))


def _was_restarted(learner: Learner, course: Course) -> bool:
    return LearnerCourseRegistration._base_manager.filter(
        learner=learner, course=course, start_reason=RunStartReason.RESTARTED
    ).exists()


def _reopen_original_run(learner: Learner, course: Course) -> None:
    """Undo the learner's restarts of the course, newest first, until the run the
    seed registered is current again."""
    while True:
        restarted = LearnerCourseRegistration._base_manager.filter(
            learner=learner,
            course=course,
            start_reason=RunStartReason.RESTARTED,
            superseded_at__isnull=True,
        ).first()
        if restarted is None:
            return
        previous = restarted.previous_learner_registration
        with transaction.atomic():
            CourseProgress._base_manager.filter(learner_registration=restarted).delete()
            restarted.delete()
            if previous is not None:
                previous.superseded_at = None
                previous.save(update_fields=["superseded_at"])


def _items(
    course: Course, content_ids: tuple[UUID, ...]
) -> list[ContentCollectionItem]:
    """The course's viewable items whose content has these uuids, in the order given."""
    by_id = {item.child_id: item for item in course.viewable_collection_items()}
    missing = [str(content_id) for content_id in content_ids if content_id not in by_id]
    if missing:
        raise click.ClickException(
            f"{course.slug} has no item(s) with content uuid {missing}. "
            f"Items: {[str(content_id) for content_id in by_id]}"
        )
    return [by_id[content_id] for content_id in content_ids]


def _record(learner: Learner, course: Course) -> CourseProgress:
    record = course_progress_for(learner.user, course)
    if record is None:
        raise click.ClickException(
            f"{learner.user.email} has no record on {course.slug}."
        )
    return record


def _completed_sittings(record: CourseProgress, item: ContentCollectionItem) -> int:
    return CourseFormAttempt._base_manager.filter(
        course_progress=record,
        collection_item=item,
        form_progress__completed_time__isnull=False,
    ).count()


def _progress(
    site: Site,
    learner: Learner,
    course: Course,
    content_ids: tuple[UUID, ...],
    *,
    finish: bool = False,
) -> CourseProgress:
    """Complete the items with these content uuids in order (quizzes passed), skipping done ones."""
    record = _record(learner, course)
    for item in _items(course, content_ids):
        if isinstance(item.child, Form):
            if not _completed_sittings(record, item):
                _complete_form(site, record, item)
        else:
            _complete_topic(site, record, item)
    record.refresh_from_db()
    if (
        finish
        and record.completed_time is None
        and not outstanding_items(record, course)
    ):
        record.completed_time = timezone.now()
        record.save(update_fields=["completed_time"])
    return record


def _choice_questions(form: Form) -> list[FormQuestion]:
    return [q for q in form_questions(form) if q.type in OPTION_QUESTION_TYPES]


def _fail_sitting(record: CourseProgress, item: ContentCollectionItem) -> FormProgress:
    """Open a sitting the way start_attempt does, answer every choice question
    wrongly and complete it, so it is scored as a failed submission."""
    sitting = get_or_create_incomplete(record, item)
    questions = _choice_questions(cast(Form, item.child))
    post_data = QueryDict(mutable=True)
    for question in questions:
        wrong = question.options.filter(correct__isnull=True).first() or (
            question.options.exclude(correct=True).first()
        )
        if wrong is not None:
            post_data.setlist(f"question_{question.id}", [str(wrong.pk)])
    sitting.save_answers(questions, post_data)
    sitting.complete()
    sitting.refresh_from_db()
    return sitting


def _open_timed_sitting(
    record: CourseProgress, item: ContentCollectionItem
) -> FormProgress:
    """An open sitting started now with one answer saved. An open sitting from an
    earlier run of this command has its clock restarted rather than expiring."""
    FormProgress._base_manager.filter(
        course_attempt__course_progress=record,
        course_attempt__collection_item=item,
        completed_time__isnull=True,
    ).update(start_time=timezone.now())
    sitting = get_or_create_incomplete(record, item)
    # start_time is auto_now_add, so it is set through the queryset.
    FormProgress._base_manager.filter(pk=sitting.pk).update(start_time=timezone.now())
    sitting.refresh_from_db()
    if not sitting.answers.exists():
        question = _choice_questions(cast(Form, item.child))[0]
        correct = question.options.filter(correct=True).first()
        post_data = QueryDict(mutable=True)
        post_data.setlist(
            f"question_{question.id}", [str(correct.pk)] if correct else []
        )
        sitting.save_answers([question], post_data)
    return sitting


def _deadlines(
    site: Site,
    admin: User,
    ben: Learner,
    c1: Course,
    k1: Cohort,
    k1_reg: CohortCourseRegistration,
) -> None:
    ben_reg = LearnerCourseRegistration._base_manager.get(
        learner=ben, course=c1, superseded_at__isnull=True
    )
    if not LearnerCourseRegistrationDeadlineConfig._base_manager.filter(
        learner_registration=ben_reg
    ).exists():
        LearnerCourseRegistrationDeadlineConfigFactory(
            site=site, learner_registration=ben_reg, mark_overdue=DeadlineSwitch.ON
        )
    ben_record = _record(ben, c1)
    if not LearnerDeadlineOverride._base_manager.filter(
        course_progress=ben_record, collection_item__isnull=True
    ).exists():
        LearnerDeadlineOverrideFactory(
            site=site,
            course_progress=ben_record,
            kind=DeadlineKind.RELATIVE,
            due_days_after_registration=LEARNER_DEADLINE_DAYS,
            set_by=admin,
            reason=REASON,
        )
    if not CohortDeadlineConfig._base_manager.filter(cohort=k1).exists():
        CohortDeadlineConfigFactory(
            site=site, cohort=k1, mark_overdue=DeadlineSwitch.ON
        )
    if not CohortDeadlineOverride._base_manager.filter(
        cohort_registration=k1_reg, collection_item__isnull=True
    ).exists():
        CohortDeadlineOverrideFactory(
            site=site,
            cohort_registration=k1_reg,
            kind=DeadlineKind.RELATIVE,
            due_days_after_registration=COHORT_DEADLINE_DAYS,
            set_by=admin,
            reason=REASON,
        )


def _webhook(site: Site) -> WebhookEndpoint:
    event_types = [value for value, _label in webhooks_config.WEBHOOK_EVENT_TYPES]
    endpoint = WebhookEndpoint._base_manager.filter(
        site=site, description=WEBHOOK_DESCRIPTION
    ).first()
    if endpoint is None:
        return cast(
            WebhookEndpoint,
            WebhookEndpointFactory(
                site=site,
                url=WEBHOOK_URL,
                description=WEBHOOK_DESCRIPTION,
                event_types=event_types,
            ),
        )
    endpoint.event_types = event_types
    endpoint.is_active = True
    endpoint.save(update_fields=["event_types", "is_active"])
    return endpoint


def _seed(site: Site, time_limit: int) -> None:
    org = ensure_your_brand_organisation(site)
    admin = User._base_manager.get(email=ADMIN_EMAIL)
    c1 = _course(site, C1_SLUG)
    c2 = _course(site, C2_SLUG)
    end_quiz = cast(Form, _items(c1, (END_QUIZ,))[0].child)
    Form._base_manager.filter(pk=end_quiz.pk).update(time_limit_minutes=time_limit)

    learners = {letter: _learner(site, org, letter) for letter in LEARNERS}
    k1 = _ensure_cohort(site, org, K1_NAME)
    k2 = _ensure_cohort(site, org, K2_NAME)
    register_cohort_for_course(k1, c1, actor=admin, reason=REASON)
    register_cohort_for_course(k2, c1, actor=admin, reason=REASON)
    k1_reg = CohortCourseRegistration._base_manager.get(cohort=k1, course=c1)
    for letter in "def":
        add_to_cohort(learners[letter], k1, actor=admin, reason=REASON)

    _reopen_original_run(learners["c"], c1)

    hal = learners["h"]
    if not LearnerCourseRegistration._base_manager.filter(
        learner=hal, course=c1
    ).exists():
        register_for_course(hal, c1, actor=admin, reason=REASON)
        deactivate_registration(hal, c1, actor=admin, reason=REASON)
    for letter in "abcgi":
        register_for_course(learners[letter], c1, actor=admin, reason=REASON)
    register_for_course(learners["i"], c2, actor=admin, reason=REASON)

    def fresh(letter: str) -> bool:
        if _was_restarted(learners[letter], c1):
            click.secho(
                f"  {LEARNERS[letter][1]}'s C1 run was restarted; left alone.",
                fg="yellow",
            )
            return False
        return True

    for letter in "ad":
        if fresh(letter):
            _progress(site, learners[letter], c1, C1_ALL, finish=True)
    if fresh("b"):
        record = _progress(site, learners["b"], c1, (TOPIC_1,))
        mid = _items(c1, (MID_QUIZ,))[0]
        # First sitting failed, second passed: one failed attempt on record, and
        # the pass carries Ben half way.
        if _completed_sittings(record, mid) == 0:
            failed = _fail_sitting(record, mid)
            click.echo(f"  Ben failed FormProgress {failed.pk}: {failed.scores}")
        if _completed_sittings(record, mid) == 1:
            _complete_form(site, record, mid)
    if fresh("e"):
        _progress(site, learners["e"], c1, (TOPIC_1,))
    if fresh("g"):
        record = _progress(site, learners["g"], c1, (TOPIC_1, MID_QUIZ, TOPIC_2))
        sitting = _open_timed_sitting(record, _items(c1, (END_QUIZ,))[0])
        click.echo(f"  Gia open FormProgress {sitting.pk} started {sitting.start_time}")
    if fresh("i"):
        _progress(site, learners["i"], c1, (TOPIC_1, MID_QUIZ))
    if not _was_restarted(learners["i"], c2):
        _progress(site, learners["i"], c2, C2_PART_WAY)

    _deadlines(site, admin, learners["b"], c1, k1, k1_reg)

    educator = _user(site, EDUCATOR_EMAIL, "Kim", "Tanaka")
    ensure_staff_member(educator, org)
    assign_object_role(educator, k1, "cohort_viewer", assigned_by=admin)

    endpoint = _webhook(site)
    _report(site, org, c1, c2, end_quiz, learners, k1, k2, educator, endpoint)


def _report(
    site: Site,
    org: Organisation,
    c1: Course,
    c2: Course,
    end_quiz: Form,
    learners: dict[str, Learner],
    k1: Cohort,
    k2: Cohort,
    educator: User,
    endpoint: WebhookEndpoint,
) -> None:
    end_quiz.refresh_from_db()
    click.secho("\n--- Course restart scenario ---", fg="cyan", bold=True)
    click.secho(
        f"Site {site.name}; organisation {org.name} (/educator/organisations/{org.slug}/)",
        fg="cyan",
    )
    click.secho(
        f"C1 {c1.title} [{c1.pk}] ({c1.slug}); timed quiz '{end_quiz.title}' {end_quiz.time_limit_minutes} min",
        fg="cyan",
    )
    click.secho(f"C2 {c2.title} [{c2.pk}] ({c2.slug})", fg="cyan")
    click.secho(f"Cohorts: {k1.name} [{k1.pk}], {k2.name} [{k2.pk}]", fg="cyan")
    for letter, learner in learners.items():
        rows = []
        for course in (c1, c2):
            record = course_progress_for(learner.user, course)
            if record is not None:
                rows.append(f"{course.slug} {record.progress_percentage}%")
        regs = LearnerCourseRegistration._base_manager.filter(
            learner=learner
        ).select_related("course")
        reg_text = ", ".join(
            f"{r.course.slug}:{'active' if r.is_active else 'inactive'}" for r in regs
        )
        click.secho(
            f"{letter.upper()} {learner.user.email} learner [{learner.pk}] user [{learner.user.pk}] "
            f"| {'; '.join(rows) or 'no record'} | individual: {reg_text or 'none'}",
            fg="green",
        )
    click.secho(
        f"Educator {educator.email} [{educator.pk}] cohort_viewer on {k1.name}",
        fg="green",
    )
    click.secho(
        f"Webhook {endpoint.pk} {endpoint.url} ({len(endpoint.event_types)} event types)",
        fg="green",
    )
    click.secho(f"All passwords: {PASSWORD}", fg="green")


@click.command()
@seed_site_name_option(help="Site the scenario lives on.")
@click.option(
    "--time-limit", default=5, show_default=True, help="Minutes on C1's timed quiz."
)
def command(site_name: str, time_limit: int) -> None:
    """Seed the course restart QA scenario."""
    try:
        site = Site.objects.get(name=site_name)
    except Site.DoesNotExist as error:
        raise click.ClickException(str(error)) from error
    _pin_current_site(site)
    with _site_context(site):
        _seed(site, time_limit)
