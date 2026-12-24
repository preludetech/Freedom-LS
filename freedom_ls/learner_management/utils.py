from __future__ import annotations

from typing import TYPE_CHECKING, cast

from django.db import transaction
from django.db.models import OuterRef

from freedom_ls.audit_log.writer import record_entry

if TYPE_CHECKING:
    from collections.abc import Mapping

    from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
    from django.contrib.sites.models import Site

    from freedom_ls.accounts.models import User
    from freedom_ls.base.json_types import JSONValue
    from freedom_ls.content_engine.models import Course
    from freedom_ls.learner_management.models import (
        Cohort,
        CohortCourseRegistration,
        Learner,
        StaffMember,
    )
    from freedom_ls.organisations.models import Organisation

    type RequestUser = User | AnonymousUser | AbstractBaseUser


def is_registered_for_course(user: RequestUser, course: Course) -> bool:
    """Check if user is registered for the course (directly or via cohort).

    Extracted from learner_interface.utils.get_is_registered so that
    course_access.backends can call it without creating a dependency cycle
    (learner_interface → course_access would be cyclic).

    learner_interface.get_is_registered delegates to this function.
    """
    from freedom_ls.learner_management.models import LearnerCourseRegistration
    from freedom_ls.learner_management.queries import (
        LEARNER_REGISTRATION_GRANTS_ACCESS,
        access_granting_cohort_registrations,
        closed_for_learner_expression,
    )

    if not user.is_authenticated:
        return False
    direct = LearnerCourseRegistration.objects.filter(
        LEARNER_REGISTRATION_GRANTS_ACCESS, learner__user=user, course=course
    ).exists()
    if direct:
        return True
    # Both cohort conditions must sit in one filter() call: several conditions
    # on a multi-valued relation within one filter() apply to the same joined
    # row, but split across two calls they can match different rows of the
    # cohort's memberships -- so a cohort holding this user's deactivated Learner
    # alongside a second, active Learner would otherwise grant access.
    cohort = (
        access_granting_cohort_registrations()
        .filter(
            ~closed_for_learner_expression(
                OuterRef("cohort__cohortmembership__learner"), OuterRef("pk")
            ),
            cohort__cohortmembership__learner__user=cast("User", user),
            cohort__cohortmembership__learner__is_active=True,
            course=course,
        )
        .exists()
    )
    return cohort


def ensure_learner(user: User, organisation: Organisation) -> Learner:
    """The Learner row for `user` in `organisation`, created active if missing.
    Never reactivates an existing row: a deactivated learner stays deactivated
    until staff explicitly reactivate them, so a self-registration or any other
    caller cannot silently undo that decision.

    _base_manager, not objects: SiteAwareManager.get_queryset() ANDs the
    ambient thread-local site onto every lookup when a request exists, and
    the organisation being handled here is not always the Site the current
    request is for. Using the site-aware manager would make the lookup half
    of get_or_create miss an existing row under a foreign ambient site,
    attempting a second INSERT and hitting unique_learner_per_organisation
    instead of finding the row that already exists.
    """
    from freedom_ls.learner_management.models import Learner

    learner, _ = Learner._base_manager.get_or_create(
        site=organisation.site,
        user=user,
        organisation=organisation,
        defaults={"is_active": True},
    )
    return learner


def get_or_create_staff_member(
    user: User, organisation: Organisation, *, is_active: bool = True
) -> tuple[StaffMember, bool]:
    """The StaffMember row for `user` here, created if missing. Never
    reactivates an existing row: a deactivated staff member stays
    deactivated until someone explicitly reactivates them, so a fresh grant
    cannot silently undo that decision. `is_active` only applies to a row
    created here.

    _base_manager, not objects: SiteAwareManager.get_queryset() ANDs the
    ambient thread-local site onto every lookup when a request exists, and
    the organisation being handled here is not always the Site the current
    request is for. Using the site-aware manager would make the lookup half
    of get_or_create miss an existing row under a foreign ambient site,
    attempting a second INSERT and hitting unique_staff_member_per_organisation
    instead of finding the row that already exists. `site` comes from the
    organisation, never from request input.
    """
    from freedom_ls.learner_management.models import StaffMember

    return StaffMember._base_manager.get_or_create(
        site=organisation.site,
        user=user,
        organisation=organisation,
        defaults={"is_active": is_active},
    )


def ensure_staff_member(
    user: User, organisation: Organisation, *, is_active: bool = True
) -> StaffMember:
    """Get or create the StaffMember recording that a user helps run
    an organisation's learners. Idempotent; see get_or_create_staff_member."""
    return get_or_create_staff_member(user, organisation, is_active=is_active)[0]


def learner_webhook_payload(learner: Learner) -> dict[str, object]:
    """The fields every learner event's payload opens with."""
    user = learner.user
    return {
        "user_id": user.pk,
        "user_email": user.email,
        "organisation_id": str(learner.organisation_id),
        "learner_id": str(learner.pk),
    }


def fire_webhook_event_on_commit(
    event_type: str, payload: dict[str, object], site: Site
) -> None:
    """Every learner-management event fires once the transaction it belongs
    to has committed, so an integrator never hears about a rolled-back change."""
    from freedom_ls.webhooks.events import fire_webhook_event

    transaction.on_commit(lambda: fire_webhook_event(event_type, payload, site=site))


def announce_cohort_registration_change(
    registration: CohortCourseRegistration, event_type: str
) -> None:
    """Tell integrators a cohort registration changed, under the same
    `cohort_registration.*` code the audit entry carries. Called only by a
    change, never by a no-op save."""
    cohort = registration.cohort
    fire_webhook_event_on_commit(
        event_type,
        {
            "organisation_id": str(cohort.organisation_id),
            "cohort_id": str(cohort.pk),
            "course_id": str(registration.course_id),
            "course_title": registration.course.title,
        },
        cohort.site,
    )


def record_cohort_entry(
    cohort: Cohort,
    action: str,
    actor: User | None,
    *,
    reason: str = "",
    details: Mapping[str, JSONValue] | None = None,
) -> None:
    """Write an entry whose target is the cohort, labelled by its name and
    scoped to its organisation."""
    record_entry(
        action=action,
        actor=actor,
        target=cohort,
        target_label=cohort.name,
        organisation=cohort.organisation,
        reason=reason,
        details=details,
    )


def register_cohort_for_course(
    cohort: Cohort, course: Course, *, actor: User | None = None, reason: str = ""
) -> bool:
    """Register the cohort for the course, reactivating an inactive
    registration; False when it already held an active registration.

    Reuses the row the unique constraint allows per cohort and course,
    and saves through save() so the post_save fan-out mints a course
    progress record for every member the row does not yet cover.
    """
    from freedom_ls.learner_management.models import Cohort, CohortCourseRegistration
    from freedom_ls.learner_management.queries import require_course_open_to

    require_course_open_to(course, cohort.organisation)
    with transaction.atomic():
        # Locked so two overlapping calls cannot each find no active
        # registration and each write an entry and a webhook for the one change.
        Cohort._base_manager.select_for_update().get(pk=cohort.pk)
        # _base_manager with an explicit site, as ensure_learner does: the
        # site-aware manager only fills site from an ambient request, and this
        # runs from commands and tests as well as views.
        registration, created = CohortCourseRegistration._base_manager.get_or_create(
            site=cohort.site, cohort=cohort, course=course
        )
        reactivated = not created and not registration.is_active
        if reactivated:
            registration.is_active = True
            registration.save(update_fields=["is_active"])
        if created or reactivated:
            code = (
                "cohort_registration.added"
                if created
                else "cohort_registration.reactivated"
            )
            announce_cohort_registration_change(registration, code)
            record_cohort_entry(
                cohort, code, actor, reason=reason, details={"course": course.title}
            )
    return created or reactivated


def deactivate_cohort_registration(
    registration: CohortCourseRegistration,
    *,
    actor: User | None = None,
    reason: str = "",
) -> bool:
    """Deactivate the registration; False when it was already inactive.
    Reversible: the row and every course progress record it minted stay."""
    from freedom_ls.learner_management.models import CohortCourseRegistration

    with transaction.atomic():
        # The caller's instance may be stale: two overlapping requests would
        # each see it active and each write an entry and a webhook for the
        # one change, so the stored row decides.
        stored = CohortCourseRegistration._base_manager.select_for_update().get(
            pk=registration.pk
        )
        was_active = stored.is_active
        registration.is_active = False
        registration.save(update_fields=["is_active"])
        if was_active:
            announce_cohort_registration_change(
                registration, "cohort_registration.deactivated"
            )
            record_cohort_entry(
                registration.cohort,
                "cohort_registration.deactivated",
                actor,
                reason=reason,
                details={"course": registration.course.title},
            )
    return was_active
