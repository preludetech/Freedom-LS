from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from functools import reduce
from operator import or_
from typing import TYPE_CHECKING, Literal, NamedTuple, cast

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db.models import (
    CharField,
    Count,
    Exists,
    Model,
    OuterRef,
    Q,
    QuerySet,
    TextChoices,
)
from django.db.models.functions import Cast

from freedom_ls.accounts.account_setup import is_pending, pending_user_q
from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course, CourseAudience, CourseVisibility
from freedom_ls.learner_management.account_uses import registered_account_uses
from freedom_ls.learner_management.capabilities import (
    MODERATE_QUIZ_MARKS as MODERATE_QUIZ_MARKS,
)
from freedom_ls.learner_management.capabilities import (
    VIEW_COURSE_QUESTIONS as VIEW_COURSE_QUESTIONS,
)
from freedom_ls.learner_management.capabilities import (
    _active_role_assignments,
    _current_site,
    _granted_cohorts,
    _granted_organisations,
    _site_grants,
    _staff_organisations,
    can,
    roles_granting,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    ImportStatus,
    Learner,
    LearnerCourseRegistration,
    LearnerImport,
    RunStartReason,
    StaffMember,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.loader import get_role_config
from freedom_ls.role_based_permissions.models import (
    ObjectRoleAssignment,
    SiteRoleAssignment,
    SystemRoleAssignment,
)

if TYPE_CHECKING:
    from uuid import UUID

    from django.contrib.auth.models import AbstractBaseUser, AnonymousUser
    from django.contrib.sites.models import Site
    from django.db.models import QuerySet

    type RequestUser = User | AnonymousUser | AbstractBaseUser

#: The roles the educator interface grants and lists. A fixed tuple: a
#: downstream site may add roles to its config, but none of them has an
#: assign_ capability, so none can be offered or shown here.
STAFF_ROLES: tuple[str, ...] = (
    "organisation_admin",
    "organisation_staff_viewer",
    "organisation_staff_roles_viewer",
    "question_bank_viewer",
    "mark_moderator",
    "cohort_admin",
    "cohort_viewer",
)
#: The staff roles given on the organisation itself rather than on a cohort.
ORGANISATION_ROLES: tuple[str, ...] = (
    "organisation_admin",
    "organisation_staff_viewer",
    "organisation_staff_roles_viewer",
    "question_bank_viewer",
    "mark_moderator",
)

type RoleTarget = Literal["organisation", "cohort"]


def role_target(role: str) -> RoleTarget:
    """Where a staff role is held: on the organisation or on a cohort."""
    return "organisation" if role in ORGANISATION_ROLES else "cohort"


#: The staff roles given on a cohort.
COHORT_ROLES: tuple[str, ...] = tuple(
    role for role in STAFF_ROLES if role_target(role) == "cohort"
)


def shown_cohort_role(held: Collection[str]) -> str | None:
    """The one cohort role a person is shown as holding on a cohort, given the
    cohort roles they hold there. Cohort admin includes Cohort viewer, so
    holding both reads as Cohort admin."""
    if "cohort_admin" in held:
        return "cohort_admin"
    for role in COHORT_ROLES:
        if role in held:
            return role
    return None


def role_includes(site_name: str | None, role: str, other: str) -> bool:
    """Whether `role` permits everything `other` does and more. Read from the
    permissions alone, so a site's own role config gets the same answer; a
    role with no permissions is included in nothing, and a role the config
    leaves out neither includes nor is included."""
    config = get_role_config(site_name)
    if role not in config or other not in config:
        return False
    mine, theirs = config[role].permissions, config[other].permissions
    return bool(theirs) and theirs < mine


COURSE_NOT_OPEN_MESSAGE = "This course is not open to the organisation."
COURSE_RETIRED_MESSAGE = "This course is retired and takes no new registrations."

VIEW_ORGANISATION = "freedom_ls_organisations.view_organisation"
CHANGE_ORGANISATION_SETTINGS = "freedom_ls_organisations.change_organisation_settings"
VIEW_COHORT = "freedom_ls_learner_management.view_cohort"
VIEW_ORGANISATION_STAFF = "freedom_ls_learner_management.view_organisation_staff"
VIEW_ORGANISATION_STAFF_ROLES = (
    "freedom_ls_learner_management.view_organisation_staff_roles"
)
VIEW_LEARNER = "freedom_ls_learner_management.view_learner"
VIEW_CONVERSATION = "freedom_ls_comms.view_conversation"
ADD_LEARNER = "freedom_ls_learner_management.add_learner"
ADD_STAFF_MEMBER = "freedom_ls_learner_management.add_staffmember"
ASSIGN_COHORT_VIEWER = "freedom_ls_role_based_permissions.assign_cohort_viewer"
ADD_COHORTMEMBERSHIP = "freedom_ls_learner_management.add_cohortmembership"
DELETE_COHORTMEMBERSHIP = "freedom_ls_learner_management.delete_cohortmembership"
CHANGE_LEARNER = "freedom_ls_learner_management.change_learner"
CHANGE_COHORT = "freedom_ls_learner_management.change_cohort"
CHANGE_USER = "freedom_ls_accounts.change_user"
ADD_COHORTCOURSEREGISTRATION = (
    "freedom_ls_learner_management.add_cohortcourseregistration"
)
CHANGE_COHORTCOURSEREGISTRATION = (
    "freedom_ls_learner_management.change_cohortcourseregistration"
)
ADD_LEARNERCOURSEREGISTRATION = (
    "freedom_ls_learner_management.add_learnercourseregistration"
)
CHANGE_LEARNERCOURSEREGISTRATION = (
    "freedom_ls_learner_management.change_learnercourseregistration"
)
BULK_MANAGE_LEARNERS = "freedom_ls_learner_management.bulk_manage_learners"


class ResolvedRegistration(NamedTuple):
    """Which Learner the work lands under, and the registration that decided it.

    The two travel together so no caller can resolve one and re-derive the
    other with a subtly different order.
    """

    learner: Learner
    registration: LearnerCourseRegistration | CohortCourseRegistration


#: A registration no restart has followed. Every lookup of "the learner's
#: registration for this course" carries it, so two runs never match one key.
NOT_SUPERSEDED = Q(superseded_at__isnull=True)

#: An individual registration grants access while it and its Learner are both
#: active and no restart has followed it.
LEARNER_REGISTRATION_GRANTS_ACCESS = (
    Q(is_active=True, learner__is_active=True) & NOT_SUPERSEDED
)

#: A cohort registration grants access while it and its cohort are both active. The
#: staff member's own activity is tested where the staff member is looked up: see held_by_active_staff_member.
COHORT_REGISTRATION_GRANTS_ACCESS = Q(is_active=True, cohort__is_active=True)


def closed_for_learner_expression(
    learner: OuterRef | Learner | UUID,
    cohort_registration: OuterRef | CohortCourseRegistration | UUID,
) -> Q:
    """True where a restart registration of this learner replaces this cohort registration.

    That is a restart registration whose previous link is this cohort
    registration, and equally the learner's current restart registration for
    the same course, which wins over a cohort the learner joined after the
    restart. The cohort registration stays active for every other member; for
    this learner it no longer grants access or carries a run.
    """
    # _base_manager: a subquery has no request site. It is keyed on the learner
    # and the cohort registration, so it cannot match across sites.
    linked = Exists(
        LearnerCourseRegistration._base_manager.filter(
            Q(learner=learner, previous_cohort_registration=cohort_registration)
        )
    )
    # One filter() call, so both conditions land on the same joined row.
    same_course_restart = Exists(
        CohortCourseRegistration._base_manager.filter(
            Q(
                pk=cohort_registration,
                course__learner_registrations__learner=learner,
                course__learner_registrations__superseded_at__isnull=True,
                course__learner_registrations__start_reason=RunStartReason.RESTARTED,
            )
        )
    )
    return Q(linked) | Q(same_course_restart)


def closed_cohort_registration_pairs(
    learner_ids: Iterable[UUID],
) -> set[tuple[UUID, UUID]]:
    """(learner id, cohort registration id) pairs closed by a restart, for bulk readers.

    Every restart registration counts, superseded or not: a cohort run stays
    closed after the restart registration that closed it is itself restarted.
    Callers pass learner ids they already scoped to their own site and
    organisation; this adds no scoping of its own.
    """
    return set(
        LearnerCourseRegistration._base_manager.filter(
            learner_id__in=list(learner_ids), previous_cohort_registration__isnull=False
        ).values_list("learner_id", "previous_cohort_registration_id")
    )


def replaced_cohort_registration_pairs(
    learner_ids: Iterable[UUID],
    registrations: Iterable[CohortCourseRegistration],
) -> set[tuple[UUID, UUID]]:
    """(learner id, cohort registration id) pairs where a restart registration
    replaces the cohort registration, for bulk readers: the pairs a restart
    closed, plus every given registration whose course the learner holds a
    current restart registration for, including a cohort joined after the
    restart.

    The learners are members of the cohorts the registrations belong to. Same
    scoping as `closed_cohort_registration_pairs`.
    """
    learner_ids = list(learner_ids)
    registrations = list(registrations)
    registration_ids = {registration.pk for registration in registrations}
    pairs = {
        pair
        for pair in closed_cohort_registration_pairs(learner_ids)
        if pair[1] in registration_ids
    }
    restarted = set(
        LearnerCourseRegistration._base_manager.filter(
            NOT_SUPERSEDED,
            learner_id__in=learner_ids,
            start_reason=RunStartReason.RESTARTED,
        ).values_list("learner_id", "course_id")
    )
    pairs.update(
        (learner_id, registration.pk)
        for learner_id, course_id in restarted
        for registration in registrations
        if registration.course_id == course_id
    )
    return pairs


def run_numbers(
    registrations: Iterable[LearnerCourseRegistration | CohortCourseRegistration],
) -> dict[UUID, int]:
    """Each registration's run number: its position along the previous links
    of its chain, oldest run 1. Give it one learner's registrations for one
    or more courses, the whole of each chain.

    Reads only the link ids, so it costs no query. A link to a registration
    outside the given ones counts as one earlier run, which is right for a
    cohort run the caller left out, as a cohort run always starts its chain.
    """
    registrations = list(registrations)
    by_id = {registration.pk: registration for registration in registrations}
    numbers: dict[UUID, int] = {}
    for registration in registrations:
        number = 1
        current: LearnerCourseRegistration | CohortCourseRegistration | None = (
            registration
        )
        while isinstance(current, LearnerCourseRegistration):
            previous_id = (
                current.previous_learner_registration_id
                or current.previous_cohort_registration_id
            )
            if previous_id is None:
                break
            number += 1
            current = by_id.get(previous_id)
        numbers[registration.pk] = number
    return numbers


def held_by_active_staff_member(member_filter: Q) -> Q:
    """Both staff conditions in one Q, so they land on one membership join.

    Split across two filter() calls, a cohort holding both a removed and an
    active Learner for the same user would leak access through the removed one.
    """
    return member_filter & Q(cohort__cohortmembership__learner__is_active=True)


def access_granting_cohort_registrations() -> QuerySet[CohortCourseRegistration]:
    """Cohort registrations that give their members course access.

    Every access read and every course-peer read goes through this, so no read
    site can honour CohortCourseRegistration.is_active and forget
    Cohort.is_active. The course progress fan-out in learner_progress
    deliberately does not: it reads the registration's flag alone, so an
    inactive cohort's members keep their records and reports, and
    reactivating needs no catch-up.
    """
    return CohortCourseRegistration.objects.filter(COHORT_REGISTRATION_GRANTS_ACCESS)


def _closed_for_member() -> Q:
    """closed_for_learner_expression for the member learner joined on a cohort
    registration query, so a restarted learner's closed cohort run grants
    nothing."""
    return closed_for_learner_expression(
        OuterRef("cohort__cohortmembership__learner"), OuterRef("pk")
    )


def is_registered_for_course_expression(user: RequestUser) -> Q:
    """Build a Q expression marking courses this user is registered for.

    Queryset-level mirror of is_registered_for_course, so the wrapper's
    filter_visible and the per-row check stay in lockstep. Combining two
    Exists() with ``|`` yields a Q-compatible expression usable in both
    ``annotate()`` and ``exclude()``.

    The ``Exists()`` subqueries reference ``OuterRef("pk")``, so this must be
    embedded in a queryset of courses (its pk is the registration target).

    Example::

        courses.annotate(
            _is_registered=is_registered_for_course_expression(user)
        ).exclude(Q(visibility=CourseVisibility.HIDDEN) & Q(_is_registered=False))
    """
    # Lazy import inside the body — mirrors is_registered_for_course (utils.py),
    # which imports these models locally to avoid a module-load import cycle.
    from freedom_ls.learner_management.models import LearnerCourseRegistration

    return Exists(
        LearnerCourseRegistration.objects.filter(
            LEARNER_REGISTRATION_GRANTS_ACCESS,
            course=OuterRef("pk"),
            learner__user=user,
        )
    ) | Exists(
        access_granting_cohort_registrations().filter(
            held_by_active_staff_member(
                Q(cohort__cohortmembership__learner__user=cast("User", user))
            ),
            ~_closed_for_member(),
            course=OuterRef("pk"),
        )
    )


def user_id_of_learner(learner_id: UUID) -> int:
    """The user behind a Learner, whatever the ambient site: for receivers and tasks."""
    user_id: int = Learner._base_manager.values_list("user_id", flat=True).get(
        pk=learner_id
    )
    return user_id


def registered_course_pairs(
    site_id: int, user_ids: Iterable[int], course_ids: Iterable[UUID] | None = None
) -> set[tuple[int, UUID]]:
    """Every (user_id, course_id) these users are registered for, by the dashboard's own test.

    `course_ids` narrows the answer to those courses; None means every course.

    _base_manager with an explicit site: this runs from tasks and receivers with
    no request, and must give the same answer with one.
    """
    ids = list(user_ids)
    individual = LearnerCourseRegistration._base_manager.filter(
        LEARNER_REGISTRATION_GRANTS_ACCESS, site_id=site_id, learner__user_id__in=ids
    )
    through_cohort = CohortCourseRegistration._base_manager.filter(
        COHORT_REGISTRATION_GRANTS_ACCESS,
        held_by_active_staff_member(
            Q(cohort__cohortmembership__learner__user_id__in=ids)
        ),
        ~_closed_for_member(),
        site_id=site_id,
    )
    if course_ids is not None:
        courses = list(course_ids)
        individual = individual.filter(course_id__in=courses)
        through_cohort = through_cohort.filter(course_id__in=courses)
    return set(individual.values_list("learner__user_id", "course_id")) | set(
        through_cohort.values_list(
            "cohort__cohortmembership__learner__user_id", "course_id"
        )
    )


def is_organisation_course_expression() -> Exists:
    # The through table rather than a join on `organisations`, so the
    # predicate adds no rows to the course queryset it is embedded in.
    return Exists(Course.organisations.through.objects.filter(course_id=OuterRef("pk")))


def open_to_everyone_expression() -> Q:
    """The half both audience rules share, and the embed card's whole rule: a
    course that belongs to no organisation, or one that is public, is open
    whoever is asking."""
    return ~is_organisation_course_expression() | Q(audience=CourseAudience.PUBLIC)


def in_audience_expression(user: RequestUser, *, registered: Q | None = None) -> Q:
    """Courses this user may see: every course open to everyone, and for a
    signed-in user the courses of the organisations they hold an active
    Learner row in, plus any course they are registered for, so a change to
    a course's organisations never strands a learner mid-course.

    ``registered`` stands in for the registration clause when the caller has
    already annotated it onto the queryset, so its subqueries are not built
    a second time."""
    if not user.is_authenticated:
        return open_to_everyone_expression()
    own_organisation_learner = Exists(
        Learner.objects.filter(
            user=user, is_active=True, organisation__courses=OuterRef("pk")
        )
    )
    if registered is None:
        registered = is_registered_for_course_expression(user)
    return open_to_everyone_expression() | own_organisation_learner | registered


def _through_has_organisation(
    through: type[Model], organisation: Organisation
) -> Exists:
    # The through table rather than a join, so the predicate adds no rows
    # to the course queryset it is embedded in. The through tables carry
    # no site manager; the outer Course queryset is site-filtered, and the
    # loader resolves every slug on the course's own site, so a row here
    # never pairs a course with another site's organisation.
    return Exists(
        through._base_manager.filter(
            course_id=OuterRef("pk"), organisation=organisation
        )
    )


def open_to_organisation_expression(organisation: Organisation) -> Q:
    """Courses open to this organisation: every course that is not an
    organisation_learners organisation course (so every public one too),
    plus the organisation's own and those an owning organisation has shared
    with it.

    The expression only ever widens: learner self-join of public courses goes
    through the same gate, so it must keep accepting every public course.

    It deliberately differs from available_to_organisation_expression:
    another organisation's public course is open for a registration to be
    held, but not available to this organisation's educators."""
    return (
        open_to_everyone_expression()
        | Q(_through_has_organisation(Course.organisations.through, organisation))
        | Q(_through_has_organisation(Course.shared_with.through, organisation))
    )


def available_to_organisation_expression(organisation: Organisation) -> Q:
    """Courses this organisation's educators may list, preview and register
    for: a course with no owning organisation, one it owns, or one an owning
    organisation has shared with it. Audience plays no part: a public course
    is open to every learner but reaches other organisations' educators only
    through a course share."""
    return (
        ~is_organisation_course_expression()
        | Q(_through_has_organisation(Course.organisations.through, organisation))
        | Q(_through_has_organisation(Course.shared_with.through, organisation))
    )


def _course_matches(course: Course, expression: Q) -> bool:
    # _base_manager, not objects: the course was already fetched through the
    # site-aware manager and the filter is on its pk alone, so no row from
    # another site can match. The base manager lets the check run where no
    # request has pinned a site: the admin's clean(), a background rule run.
    return Course._base_manager.filter(pk=course.pk).filter(expression).exists()


def is_in_audience(user: RequestUser, course: Course) -> bool:
    """Single-course form of in_audience_expression, evaluated through the
    same expression so the two cannot drift."""
    return _course_matches(course, in_audience_expression(user))


def is_course_open_to_organisation(course: Course, organisation: Organisation) -> bool:
    """Single-course form of open_to_organisation_expression."""
    return _course_matches(course, open_to_organisation_expression(organisation))


def is_course_available_to_organisation(
    course: Course, organisation: Organisation
) -> bool:
    """Single-course form of available_to_organisation_expression."""
    return _course_matches(course, available_to_organisation_expression(organisation))


class CourseNotOpenError(ValueError):
    """An organisation_learners organisation course that the organisation
    neither owns nor has had shared with it. A ValueError so the registration
    paths' callers that catch that still do."""


class LearnerDeactivatedError(ValueError):
    """Self-registration refused because staff deactivated the learner in this
    organisation. Only staff reactivate a Learner, so the message names who
    to contact."""

    def __init__(self, organisation: Organisation) -> None:
        self.organisation = organisation
        super().__init__(
            f"Your access through {organisation.name} is paused. "
            "Contact them to restore it."
        )


class CourseRetiredError(CourseNotOpenError):
    """Raised when a registration is asked for on a retired course."""


def require_course_open_to(course: Course, organisation: Organisation) -> None:
    """The service-function form of the refusal, for every path that creates
    or reactivates a registration. A retired course is refused first."""
    if course.is_retired:
        raise CourseRetiredError(COURSE_RETIRED_MESSAGE)
    if not is_course_open_to_organisation(course, organisation):
        raise CourseNotOpenError(COURSE_NOT_OPEN_MESSAGE)


def validate_course_open_to(course: Course, organisation: Organisation) -> None:
    """The clean() form of the refusal: a ValidationError on `course`."""
    if course.is_retired:
        raise ValidationError({"course": COURSE_RETIRED_MESSAGE})
    if not is_course_open_to_organisation(course, organisation):
        raise ValidationError({"course": COURSE_NOT_OPEN_MESSAGE})


def _individual_registrations(
    user: User, course: Course
) -> QuerySet[LearnerCourseRegistration]:
    """The user's non-superseded individual registrations for the course, in
    the order latest_registration documents."""
    return (
        LearnerCourseRegistration.objects.filter(
            NOT_SUPERSEDED, learner__user=user, course=course
        )
        .select_related("learner__organisation")
        .order_by("-is_active", "-learner__is_active", "-registered_at")
    )


def latest_registration(user: User, course: Course) -> LearnerCourseRegistration | None:
    """Most recent active registration, else most recent of any status.

    A learner can hold more than one registration for the same course, one
    per organisation. Callers that need a single row rather than the full
    set order by ``(-is_active, -learner__is_active, -registered_at)`` in one
    query: a descending boolean sorts every active row ahead of every
    inactive one, so recency only breaks ties within whichever group is
    present.

    ``learner__is_active`` sits second rather than being filtered on. The
    access checks require both flags, so sorting on both in that order puts
    an access-granting row first whenever one exists -- without it, a user
    holding an active registration through a live Learner and another
    through a deactivated one would resolve to whichever was registered later,
    and the record keying their work could land under the deactivated Learner.
    Filtering instead would cut a deactivated learner off from their own
    registration, which the individual branch deliberately still reaches.
    """
    return _individual_registrations(user, course).first()


def learner_for_course(user: User, course: Course) -> ResolvedRegistration | None:
    """Which Learner a piece of work for this (user, course) lands under, and
    the registration that decided it.

    A restart registration wins over everything, active or not, so a
    deactivated one never hands the learner a fresh, unlinked run under a
    cohort. Otherwise a cohort registration wins over an individual one,
    except one a restart has closed for this learner. Where a learner holds
    two cohort registrations for one course, the tiebreak below picks one
    deterministically -- without it a learner in two cohorts that both hold
    an active registration for this course would land on whichever record
    the query planner happened to return.
    """
    # One read serves the restart check and the fallback below, in the order
    # latest_registration documents.
    individual = list(_individual_registrations(user, course))
    restart_registration = next(
        (r for r in individual if r.start_reason == RunStartReason.RESTARTED), None
    )
    if restart_registration is not None:
        return ResolvedRegistration(restart_registration.learner, restart_registration)

    cohort_registration = (
        access_granting_cohort_registrations()
        .filter(
            ~_closed_for_member(),
            course=course,
            cohort__cohortmembership__learner__user=user,
            cohort__cohortmembership__learner__is_active=True,
        )
        .select_related("cohort__organisation")
        .order_by("-is_active", "-registered_at")
        .first()
    )
    if cohort_registration is not None:
        # .first(), not .get(): CohortMembership.clean() forbids a
        # cross-organisation membership, but factories never call
        # full_clean(), so a test-built row can link a Learner the
        # site-aware manager below cannot see. Falling through to the
        # individual branch is the safe answer there.
        learner = (
            Learner.objects.filter(
                user=user,
                is_active=True,
                cohortmembership__cohort_id=cohort_registration.cohort_id,
            )
            .select_related("organisation")
            .first()
        )
        if learner is not None:
            return ResolvedRegistration(learner, cohort_registration)

    if not individual:
        return None
    return ResolvedRegistration(individual[0].learner, individual[0])


def organisation_for_learner_course(user: User, course: Course) -> Organisation | None:
    """The organisation a learner is studying this course through.

    Re-expressed on top of learner_for_course so the two can never disagree
    on the tiebreak. This returns learner.organisation where the old cohort
    branch returned cohort.organisation -- the same organisation, since
    CohortMembership.clean() forbids a cross-organisation membership.
    """
    resolved = learner_for_course(user, course)
    return resolved.learner.organisation if resolved is not None else None


def own_organisation_for_course(user: User, course: Course) -> Organisation | None:
    """The earliest of the user's active Learner rows in one of the course's
    organisations, or None when they hold none."""
    learner = (
        Learner.objects.filter(user=user, is_active=True, organisation__courses=course)
        .select_related("organisation")
        .order_by("created_at")
        .first()
    )
    return learner.organisation if learner is not None else None


def _resolved_or_none[ModelT: Model](
    user: RequestUser, everything: QuerySet[ModelT]
) -> QuerySet[ModelT] | None:
    """The prologue every visibility helper below shares: `.none()` for an
    inactive or anonymous user, `everything` for a superuser, or `None` to
    tell the caller to keep resolving through role assignments.
    """
    if not user.is_authenticated or not user.is_active:
        return everything.none()
    if cast("User", user).is_superuser:
        return everything
    return None


class _EntryRoles(NamedTuple):
    site: frozenset[str]  # view_organisation | view_cohort, for _site_grants
    organisation: frozenset[str]  # site | view_organisation_staff
    cohort: frozenset[str]  # view_cohort


def _educator_entry_roles(site: Site) -> _EntryRoles:
    """The role keys on `site` that admit their holder to an organisation's
    educator interface, split by the level they are granted at."""
    cohort_roles = roles_granting(VIEW_COHORT, site)
    site_roles = roles_granting(VIEW_ORGANISATION, site) | cohort_roles
    return _EntryRoles(
        site=site_roles,
        organisation=site_roles | roles_granting(VIEW_ORGANISATION_STAFF, site),
        cohort=cohort_roles,
    )


def organisations_accessible_to(user: RequestUser) -> QuerySet[Organisation]:
    """Organisations this user may enter.

    Union of four paths: an organisation-level role granting
    freedom_ls_organisations.view_organisation, an organisation-level role
    granting view_organisation_staff (which lets its holder see the staff
    list and nothing else), an organisation-level role granting view_cohort
    (cohorts_visible_to already shows its holder every cohort in the
    organisation), or a role assignment on any cohort inside the organisation
    granting view_cohort. A site-level role granting view_organisation or
    view_cohort admits the user to every organisation on the site. The cohort
    halves are load-bearing -- without them, an educator holding only
    cohort-scoped grants, or a role whose only reach is view_cohort, would
    have no way to reach an organisation-scoped interface at all.
    """
    resolved = _resolved_or_none(user, Organisation.objects.all())
    if resolved is not None:
        return resolved.order_by("name")
    user = cast("User", user)

    site = _current_site()
    if site is None:
        return Organisation.objects.none()

    roles = _educator_entry_roles(site)
    if _site_grants(user, roles.site, site).exists():
        return Organisation.objects.filter(site=site).order_by("name")

    return Organisation.objects.filter(
        Q(pk__in=_granted_organisations(user, roles.organisation).values("pk"))
        | Q(pk__in=_granted_cohorts(user, roles.cohort).values("organisation_id"))
    ).order_by("name")


def organisations_with_role_without_staff_membership(
    user: RequestUser,
) -> QuerySet[Organisation]:
    """Organisations where `user` holds a role that would let them enter the
    educator interface, but has no active StaffMember row, so can() ignores
    the role.

    The same organisation- and cohort-level role paths as
    organisations_accessible_to, without its StaffMember gate. A site-level
    role is never gated, so it never puts an organisation here.
    """
    resolved = _resolved_or_none(user, Organisation.objects.none())
    if resolved is not None:
        return resolved
    user = cast("User", user)

    site = _current_site()
    if site is None:
        return Organisation.objects.none()

    roles = _educator_entry_roles(site)
    return Organisation.objects.filter(
        Q(
            pk__in=_granted_organisations(user, roles.organisation, gated=False).values(
                "pk"
            )
        )
        | Q(
            pk__in=_granted_cohorts(user, roles.cohort, gated=False).values(
                "organisation_id"
            )
        ),
        site=site,
    ).exclude(pk__in=_staff_organisations(user))


def roles_without_staff_membership(
    user: RequestUser, organisation: Organisation
) -> list[str]:
    """Display names of the roles `user` holds in `organisation`, on it or on a cohort
    in it, that its missing StaffMember row leaves without effect. Sorted, no repeats."""
    holder = cast("User", user)
    roles = _educator_entry_roles(organisation.site)
    cohort_ids = [
        str(pk)
        for pk in Cohort.objects.filter(organisation=organisation).values_list(
            "pk", flat=True
        )
    ]
    held = set(
        _active_role_assignments(Organisation, roles.organisation)
        .filter(user=holder, object_id=str(organisation.pk))
        .values_list("role", flat=True)
    ) | set(
        _active_role_assignments(Cohort, roles.cohort)
        .filter(user=holder, object_id__in=cohort_ids)
        .values_list("role", flat=True)
    )
    config = get_role_config(organisation.site.name)
    return sorted({config[role].display_name for role in held if role in config})


def cohorts_visible_to(
    user: RequestUser,
    organisation: Organisation,
    *,
    capability: str = VIEW_COHORT,
) -> QuerySet[Cohort]:
    """Cohorts within this organisation visible to this user: every cohort
    for a role holder whose role grants `capability` at site or organisation
    level, otherwise only the ones carrying a role assignment of their own.
    The capability defaults to view_cohort; passing another answers "which
    cohorts may this user do that to".

    "An organisation role grants every cohort inside it" is an implication no
    row on the covered cohorts themselves can express -- nothing is written
    onto them when the organisation grant is made -- so it is resolved here,
    by checking the organisation itself, rather than by writing a row per
    cohort at grant time.
    """
    within = Cohort.objects.filter(organisation=organisation)
    resolved = _resolved_or_none(user, within)
    if resolved is not None:
        return resolved
    user = cast("User", user)

    roles = roles_granting(capability, organisation.site)
    if (
        _site_grants(user, roles, organisation.site).exists()
        or _granted_organisations(user, roles).filter(pk=organisation.pk).exists()
    ):
        return within
    return within.filter(pk__in=_granted_cohorts(user, roles).values("pk"))


def all_cohorts_visible_to(user: RequestUser) -> QuerySet[Cohort]:
    """Every cohort this user may see, across every organisation.

    The organisation-unscoped sibling of cohorts_visible_to, for surfaces that
    have no organisation in scope to pass it -- the Django admin, which is
    site-wide. The two must stay in lockstep: same two paths, same answer for
    any one cohort.
    """
    resolved = _resolved_or_none(user, Cohort.objects.all())
    if resolved is not None:
        return resolved
    user = cast("User", user)

    site = _current_site()
    if site is None:
        return Cohort.objects.none()

    roles = roles_granting(VIEW_COHORT, site)
    if _site_grants(user, roles, site).exists():
        return Cohort.objects.filter(site=site)
    return Cohort.objects.filter(
        Q(organisation__in=_granted_organisations(user, roles))
        | Q(pk__in=_granted_cohorts(user, roles).values("pk"))
    )


def courses_visible_to(
    user: RequestUser, organisation: Organisation
) -> QuerySet[Course]:
    """Courses this user may see in this organisation: every published
    course available to it, plus any course a visible cohort or learner holds
    a registration for, active or not. A hidden or coming-soon course, or one
    that is no longer available to this organisation, shows only through such
    a registration. A course owned by other organisations and not shared with
    this one shows only through such a registration, superusers included."""
    # Subqueries, not joins: CourseDataTable annotates Count() over the same
    # relations, and a filter join would narrow those counts.
    through_cohorts = CohortCourseRegistration.objects.filter(
        cohort__in=cohorts_visible_to(user, organisation)
    ).values("course_id")
    through_learners = LearnerCourseRegistration.objects.filter(
        learner__in=learners_visible_to(user, organisation)
    ).values("course_id")
    held = Q(pk__in=through_cohorts) | Q(pk__in=through_learners)
    available = available_to_organisation_expression(organisation)
    resolved = _resolved_or_none(user, Course.objects.filter(available | held))
    if resolved is not None:
        return resolved
    return Course.objects.filter(
        (available & Q(visibility=CourseVisibility.PUBLISHED)) | held
    )


def registerable_courses(organisation: Organisation) -> QuerySet[Course]:
    """Live published and hidden courses available to the organisation, by
    title; coming-soon and retired courses cannot be registered for."""
    return (
        Course.objects.not_retired()
        .filter(available_to_organisation_expression(organisation))
        .exclude(visibility=CourseVisibility.COMING_SOON)
        .order_by("title")
    )


def registerable_courses_for(cohort: Cohort) -> QuerySet[Course]:
    """Registerable courses available to the cohort's organisation that the cohort
    holds no active registration for. A course with an inactive registration
    is offered, and registering it reactivates that row."""
    return registerable_courses(cohort.organisation).exclude(
        cohort_registrations__in=cohort.course_registrations.filter(is_active=True)
    )


def registerable_courses_for_learner(learner: Learner) -> QuerySet[Course]:
    """Registerable courses available to the learner's organisation that the learner
    holds no active individual registration for. A course with an inactive
    registration is offered. A superseded registration is an earlier run, so
    it does not count, active or not."""
    return registerable_courses(learner.organisation).exclude(
        learner_registrations__in=learner.learnercourseregistration_set.filter(
            NOT_SUPERSEDED, is_active=True
        )
    )


def members_keeping_access(
    registration: CohortCourseRegistration,
) -> QuerySet[Learner]:
    """Active members of the registration's cohort who still reach its
    course once the registration is withdrawn: through an active individual
    registration, or through another cohort whose registration grants
    access."""
    other_cohorts = (
        access_granting_cohort_registrations()
        .filter(course_id=registration.course_id)
        .exclude(pk=registration.pk)
        .values("cohort_id")
    )
    # Both learnercourseregistration conditions sit in one Q so they bind to
    # the same registration row.
    return (
        Learner.objects.filter(
            is_active=True, cohortmembership__cohort_id=registration.cohort_id
        )
        .filter(
            Q(
                learnercourseregistration__course_id=registration.course_id,
                learnercourseregistration__is_active=True,
                learnercourseregistration__superseded_at__isnull=True,
            )
            | Q(cohortmembership__cohort_id__in=other_cohorts)
        )
        .select_related("user")
        .distinct()
        .order_by("user__first_name", "user__last_name")
    )


def other_grants_for(
    learner: Learner, course: Course, *, excluding: Cohort | None = None
) -> list[Cohort]:
    """Cohorts the learner belongs to, other than `excluding`, whose
    access-granting registration is for `course`, ordered by name."""
    granting = access_granting_cohort_registrations().filter(course=course)
    cohorts = Cohort.objects.filter(
        cohortmembership__learner=learner, pk__in=granting.values("cohort_id")
    )
    if excluding is not None:
        cohorts = cohorts.exclude(pk=excluding.pk)
    return list(cohorts.distinct().order_by("name"))


def _courses_granted_by(cohort: Cohort) -> QuerySet[Course]:
    return Course.objects.filter(
        pk__in=access_granting_cohort_registrations()
        .filter(cohort=cohort)
        .values("course_id")
    ).order_by("title")


def _courses_reached(learner: Learner, *, excluding: Cohort | None = None) -> set[UUID]:
    """Ids of the courses the learner reaches through an active individual
    registration or a cohort they belong to other than `excluding`."""
    held_individually = LearnerCourseRegistration.objects.filter(
        NOT_SUPERSEDED, learner=learner, is_active=True
    ).values_list("course_id", flat=True)
    through_cohorts = access_granting_cohort_registrations().filter(
        cohort__cohortmembership__learner=learner
    )
    if excluding is not None:
        through_cohorts = through_cohorts.exclude(cohort=excluding)
    return set(held_individually) | set(
        through_cohorts.values_list("course_id", flat=True)
    )


def courses_losing_access(
    learner: Learner, removing: Cohort, adding: Cohort | None = None
) -> list[Course]:
    """Courses the learner stops reaching when `removing` stops covering them,
    ordered by title. A course is kept when an active individual registration
    holds it, when another cohort the learner belongs to still grants it, or
    when `adding` (the cohort they move into) grants it."""
    kept = _courses_reached(learner, excluding=removing)
    if adding is not None:
        kept |= set(
            access_granting_cohort_registrations()
            .filter(cohort=adding)
            .values_list("course_id", flat=True)
        )
    return [course for course in _courses_granted_by(removing) if course.pk not in kept]


def courses_lost_by_any(learners: QuerySet[Learner], removing: Cohort) -> list[Course]:
    """Courses at least one of `learners` stops reaching when `removing` stops
    covering them, ordered by title. The rule per learner is
    `courses_losing_access`'s; every learner's other registrations are read
    in a fixed number of queries, so a bulk confirmation costs the same for
    one learner as for hundreds."""
    ids = list(learners.values_list("pk", flat=True))
    granted = list(_courses_granted_by(removing))
    if not ids or not granted:
        return []
    granted_ids = [course.pk for course in granted]
    reached: set[tuple[UUID, UUID]] = set(
        LearnerCourseRegistration.objects.filter(
            NOT_SUPERSEDED,
            learner_id__in=ids,
            course_id__in=granted_ids,
            is_active=True,
        ).values_list("learner_id", "course_id")
    )
    memberships: list[tuple[UUID, UUID]] = list(
        CohortMembership.objects.filter(learner_id__in=ids)
        .exclude(cohort=removing)
        .values_list("learner_id", "cohort_id")
    )
    courses_by_cohort: dict[UUID, set[UUID]] = {}
    for cohort_id, course_id in (
        access_granting_cohort_registrations()
        .filter(
            cohort_id__in={cohort_id for _, cohort_id in memberships},
            course_id__in=granted_ids,
        )
        .values_list("cohort_id", "course_id")
    ):
        courses_by_cohort.setdefault(cohort_id, set()).add(course_id)
    for learner_id, cohort_id in memberships:
        reached.update(
            (learner_id, course_id)
            for course_id in courses_by_cohort.get(cohort_id, ())
        )
    return [
        course
        for course in granted
        if any((learner_id, course.pk) not in reached for learner_id in ids)
    ]


def learners_keeping_access_count(learners: QuerySet[Learner], course: Course) -> int:
    """How many of `learners` still reach `course` through a cohort they
    belong to, in one query. The per-learner answer is `other_grants_for`."""
    granting = access_granting_cohort_registrations().filter(course=course)
    return (
        learners.filter(cohortmembership__cohort_id__in=granting.values("cohort_id"))
        .distinct()
        .count()
    )


def courses_gaining_access(learner: Learner, adding: Cohort) -> list[Course]:
    """Courses `adding` grants that the learner does not reach today, ordered
    by title. A course already held by an active individual registration or
    granted by a cohort the learner belongs to is not new to them."""
    reached = _courses_reached(learner)
    return [
        course for course in _courses_granted_by(adding) if course.pk not in reached
    ]


class CohortCounts(NamedTuple):
    """The two figures every cohort surface shows side by side."""

    learners: int
    courses: int


def cohort_counts(cohort: Cohort) -> CohortCounts:
    """Members whose Learner is still active in the organisation, and
    courses the cohort holds an active registration for, in one query.
    Every surface showing a cohort's counts reads this."""
    learners, courses = (
        Cohort.objects.filter(pk=cohort.pk)
        .annotate(
            active_learners=Count(
                "cohortmembership",
                filter=Q(cohortmembership__learner__is_active=True),
                distinct=True,
            ),
            active_courses=Count(
                "course_registrations",
                filter=Q(course_registrations__is_active=True),
                distinct=True,
            ),
        )
        .values_list("active_learners", "active_courses")
        .get()
    )
    return CohortCounts(learners=learners, courses=courses)


def cohort_learner_count(cohort: Cohort) -> int:
    """Members of this cohort whose Learner is still active in the
    organisation."""
    return cohort_counts(cohort).learners


def cohort_course_count(cohort: Cohort) -> int:
    """Courses this cohort holds an active registration for."""
    return cohort_counts(cohort).courses


def cohort_is_empty(cohort: Cohort) -> bool:
    """No memberships and no registrations at all. A membership whose
    Learner.is_active is False and a registration whose
    CohortCourseRegistration.is_active is False both count, because
    deleting the cohort would cascade them away."""
    return (
        not Cohort.objects.filter(pk=cohort.pk)
        .filter(
            Q(cohortmembership__isnull=False) | Q(course_registrations__isnull=False)
        )
        .exists()
    )


def import_into_cohort_in_progress(cohort: Cohort) -> bool:
    """Whether a learner import into the cohort is previewed, queued or
    running. Deleting the cohort under it would turn it into an import into
    the organisation, which is not what the importer confirmed."""
    return LearnerImport.objects.filter(
        cohort=cohort,
        status__in=[ImportStatus.PREVIEWED, ImportStatus.QUEUED, ImportStatus.RUNNING],
    ).exists()


def can_view_cohort(user: RequestUser, cohort: Cohort) -> bool:
    """Whether this user may see one cohort, by either path.

    Expressed through all_cohorts_visible_to rather than repeating its two
    branches, so a per-object check can never disagree with the queryset that
    populates a list or a dropdown.
    """
    return all_cohorts_visible_to(user).filter(pk=cohort.pk).exists()


def visible_learners_expression(user: User, roles: frozenset[str], site: Site) -> Q:
    """Q on a Learner queryset: rows `user` reaches through an active grant of `roles`.

    A site grant reaches every row on the site and is never gated; an organisation
    or cohort grant counts only through an active StaffMember, which the
    _granted_* builders already enforce. The cohort branch goes through pk__in on
    CohortMembership rather than a join, so no caller needs distinct().
    """
    if _site_grants(user, roles, site).exists():
        return Q(site=site)
    return Q(organisation__in=_granted_organisations(user, roles)) | Q(
        pk__in=CohortMembership.objects.filter(
            site=site, cohort__in=_granted_cohorts(user, roles)
        ).values("learner_id")
    )


class LearnerStatus(TextChoices):
    ACTIVE = "active", "Active"
    PENDING = "pending", "Pending"
    INACTIVE = "inactive", "Inactive"


def learner_status(learner: Learner) -> LearnerStatus:
    if not learner.is_active:
        return LearnerStatus.INACTIVE
    if is_pending(learner.user):
        return LearnerStatus.PENDING
    return LearnerStatus.ACTIVE


def learner_status_q(status: LearnerStatus) -> Q:
    """The queryset twin of learner_status, on a Learner queryset."""
    pending = pending_user_q("user__")
    if status == LearnerStatus.INACTIVE:
        return Q(is_active=False)
    if status == LearnerStatus.PENDING:
        return Q(is_active=True) & pending
    return Q(is_active=True) & ~pending


def learners_visible_to(
    user: RequestUser, organisation: Organisation, *, include_inactive: bool = False
) -> QuerySet[Learner]:
    """Learners this person may see within an organisation.

    Every learner in the organisation for a role holder whose role grants
    view_learner at site or organisation level; otherwise only the members of
    cohorts that same role granted them, within this organisation. A
    per-cohort role assignment says nothing about people outside that cohort,
    so widening it to cover every learner in the organisation would hand a
    cohort-scoped educator the whole organisation's roster; only a
    site/organisation-level grant sees both.

    Deactivated learners are left out unless `include_inactive` is set.
    """
    # is_active sits outside the visibility Q: a deactivated learner must not
    # reappear just because they still hold a membership in a granted cohort,
    # or still belong to the organisation.
    within = Learner.objects.filter(organisation=organisation)
    if not include_inactive:
        within = within.filter(is_active=True)
    resolved = _resolved_or_none(user, within)
    if resolved is not None:
        return resolved
    user = cast("User", user)

    roles = roles_granting(VIEW_LEARNER, organisation.site)
    return within.filter(visible_learners_expression(user, roles, organisation.site))


def can_on_any(user: RequestUser, organisation: Organisation, capability: str) -> bool:
    """Whether `capability` holds for the organisation or for at least one of
    its cohorts, the test for offering an action that acts on many learners."""
    return (
        can(user, capability, organisation)
        or cohorts_visible_to(user, organisation, capability=capability).exists()
    )


def learners_permitted_for(
    user: RequestUser, organisation: Organisation, capability: str
) -> QuerySet[Learner]:
    """Learners the user may apply `capability` to: every visible learner for
    an organisation-level grant, otherwise the members of the cohorts that
    grant it."""
    visible = learners_visible_to(user, organisation, include_inactive=True)
    if can(user, capability, organisation):
        return visible
    cohorts = cohorts_visible_to(user, organisation, capability=capability)
    return visible.filter(cohortmembership__cohort__in=cohorts).distinct()


def can_view_any_learner(user: User, site: Site) -> bool:
    """Whether the user is a superuser or holds an active role granting
    VIEW_LEARNER on the site, an organisation or a cohort. Built from the grant
    builders educators_of uses, so organisation and cohort roles count only
    with an active StaffMember row."""
    if user.is_superuser:
        return True
    roles = roles_granting(VIEW_LEARNER, site)
    return (
        _site_grants(user, roles, site).exists()
        or _granted_organisations(user, roles).filter(site=site).exists()
        or _granted_cohorts(user, roles).filter(site=site).exists()
    )


def educators_of(
    learner: Learner,
    *,
    roles: frozenset[str] | None = None,
    through_cohorts: QuerySet | None = None,
    through_organisation_and_site: bool = True,
) -> QuerySet[User]:
    """Active users who are educators of this learner, the inverse of
    learners_visible_to minus its superuser branch.

    `roles` defaults to every role granting VIEW_LEARNER on the learner's site; a
    caller may narrow it to a subset. `through_cohorts` (a values("pk") queryset)
    restricts the cohort branch to those cohorts, and `through_organisation_and_site`
    False drops the organisation and site branches. Narrowing can only remove users,
    so every narrowed answer is a subset of the full one.

    Built from the same grant builders as the forward direction, so a change to the
    gate changes both directions at once. Like the forward direction it ignores the
    learner's own User.is_active and does not exclude the learner's own user.
    """
    from freedom_ls.accounts.models import User

    if not learner.is_active:
        return User.objects.none()
    site = learner.site
    if roles is None:
        roles = roles_granting(VIEW_LEARNER, site)
    # Each _granted_* queryset is the direct argument of an Exists, and inside it
    # _grant_exists and _staff_organisations sit one level deeper, so the User row
    # under test is two levels up. Wrapping a builder in a further subquery would
    # silently move `holder` one level too high.
    holder = OuterRef(OuterRef("pk"))
    cohorts = _granted_cohorts(holder, roles).filter(
        site=site, cohortmembership__learner=learner
    )
    if through_cohorts is not None:
        cohorts = cohorts.filter(pk__in=through_cohorts)
    condition: Q | Exists = Exists(cohorts)
    if through_organisation_and_site:
        condition |= Exists(_site_grants(OuterRef("pk"), roles, site)) | Exists(
            _granted_organisations(holder, roles).filter(
                site=site, pk=learner.organisation_id
            )
        )
    return User.objects.filter(site=site, is_active=True).filter(condition)


def colleagues_of(user: User, site: Site) -> QuerySet[User]:
    """Active users, other than `user`, holding an organisation- or cohort-scoped
    VIEW_LEARNER-granting role in an organisation where `user` holds one too.

    A site-scoped role makes nobody a colleague, because one site can hold
    unrelated organisations. Both sides go through the StaffMember gate,
    which the _granted_* builders enforce.
    """
    from freedom_ls.accounts.models import User

    roles = roles_granting(VIEW_LEARNER, site)
    shared = Organisation.objects.filter(site=site).filter(
        Q(pk__in=_granted_organisations(user, roles).values("pk"))
        | Q(pk__in=_granted_cohorts(user, roles).values("organisation_id"))
    )
    # Two separate Exists, each wrapping a builder directly, for the nesting reason
    # educators_of explains.
    holder = OuterRef(OuterRef("pk"))
    holds_role_there = Exists(
        _granted_organisations(holder, roles).filter(pk__in=shared.values("pk"))
    ) | Exists(
        _granted_cohorts(holder, roles).filter(organisation__in=shared.values("pk"))
    )
    return (
        User.objects.filter(site=site, is_active=True)
        .exclude(pk=user.pk)
        .filter(holds_role_there)
    )


def is_in_cohort_expression(site: Site, cohorts: QuerySet) -> Exists:
    """Exists() for a Learner queryset: the outer row is a member of one of `cohorts`
    (a values() queryset of cohort ids) that is active. An inactive cohort links
    no peers, whichever cohorts the caller passes."""
    return Exists(
        CohortMembership.objects.filter(
            site=site,
            learner=OuterRef("pk"),
            cohort__in=cohorts,
            cohort__is_active=True,
        )
    )


def holds_registration_for_any_expression(
    site: Site | None, courses: QuerySet | list[str]
) -> Q:
    """Q for a Learner queryset: the outer row holds an active registration for one
    of `courses` (a values() queryset of course ids, or a list of them), individually
    or through an active cohort it belongs to.

    With `site=None` no site condition is added: the site-aware manager already
    scopes the subqueries to the current site.

    Both cohort conditions sit in one filter() call, for the reason
    is_registered_for_course_expression gives: split across two calls, the
    membership and the registration could match different cohorts.
    """
    site_condition = {} if site is None else {"site": site}
    return Exists(
        LearnerCourseRegistration.objects.filter(
            NOT_SUPERSEDED,
            learner=OuterRef("pk"),
            course__in=courses,
            is_active=True,
            **site_condition,
        )
    ) | Exists(
        access_granting_cohort_registrations().filter(
            course__in=courses,
            cohort__cohortmembership__learner=OuterRef("pk"),
            **site_condition,
        )
    )


def registrations_of(
    learner: Learner,
) -> tuple[QuerySet[LearnerCourseRegistration], QuerySet[CohortCourseRegistration]]:
    """This learner's active registrations by each path: its own, and those of the
    active cohorts it is a member of. Returned separately because each kind carries its
    own configuration."""
    site = learner.site
    return (
        LearnerCourseRegistration.objects.filter(
            NOT_SUPERSEDED, site=site, learner=learner, is_active=True
        ),
        access_granting_cohort_registrations().filter(
            site=site, cohort__cohortmembership__learner=learner
        ),
    )


def peers_through(
    learner: Learner,
    *,
    cohorts: QuerySet,
    own_courses: QuerySet,
    cohort_courses: QuerySet,
) -> QuerySet[Learner]:
    """Other users' active Learner rows in this learner's organisation that are
    members of one of `cohorts`, or hold an active registration for one of
    `own_courses` or `cohort_courses` (each a values() queryset of ids).

    peers_of passes every cohort and course the learner has; a caller that has
    filtered them, by configuration say, passes the survivors and gets the same
    composition, so the two cannot drift. Course peers are restricted to the
    organisation: a course may belong to organisations, but most belong to
    none and are shared across the site, so without this a client's learners
    would see another client's. All three conditions sit in one
    filter() call, for the reason holds_registration_for_any_expression gives.
    """
    site = learner.site
    return (
        Learner.objects.filter(
            site=site, organisation_id=learner.organisation_id, is_active=True
        )
        .exclude(user_id=learner.user_id)
        .filter(
            is_in_cohort_expression(site, cohorts)
            | holds_registration_for_any_expression(site, own_courses)
            | holds_registration_for_any_expression(site, cohort_courses)
        )
    )


def peers_of(learner: Learner) -> QuerySet[Learner]:
    """Other users' active Learner rows in this learner's organisation that share
    an active cohort with it, or share a course both hold an active registration
    for."""
    if not learner.is_active:
        return Learner.objects.none()
    cohorts = CohortMembership.objects.filter(
        site=learner.site, learner=learner
    ).values("cohort_id")
    own, through_cohorts = registrations_of(learner)
    return peers_through(
        learner,
        cohorts=cohorts,
        own_courses=own.values("course_id"),
        cohort_courses=through_cohorts.values("course_id"),
    )


def site_level_admins(site: Site) -> QuerySet[User]:
    """Users who reach every organisation on the site without a staff row:
    superusers and active site_admin holders. The one definition both the
    last-admin locks and the staff list read."""
    from freedom_ls.accounts.models import User

    return User.objects.filter(
        Q(is_superuser=True)
        | Exists(
            SiteRoleAssignment.objects.filter(
                user=OuterRef("pk"), site=site, role="site_admin", is_active=True
            )
        )
    )


def active_organisation_admins(organisation: Organisation) -> QuerySet[User]:
    """Active organisation_admin role holders currently helping run this
    organisation, ordered by name.

    Gated on an active StaffMember the same way can() gates every
    organisation- or cohort-level grant: a deactivated staff member must not be
    named as someone to ask just because their role assignment is still
    active.
    """
    from freedom_ls.accounts.models import User

    grants = _active_role_assignments(
        Organisation, frozenset({"organisation_admin"})
    ).filter(object_id=str(organisation.pk))
    staff = StaffMember.objects.filter(organisation=organisation, is_active=True)
    return (
        User.objects.filter(is_active=True)
        .filter(pk__in=grants.values("user_id"))
        .filter(pk__in=staff.values("user_id"))
        .order_by("first_name", "last_name")
    )


def staff_assignments(organisation: Organisation) -> QuerySet[ObjectRoleAssignment]:
    """Active staff-role assignments on the organisation itself or on any
    of its cohorts, active cohorts and inactive alike. Built from the
    assignment rows rather than StaffMember rows."""
    roles = frozenset(STAFF_ROLES)
    cohort_keys = (
        Cohort.objects.filter(organisation=organisation)
        .annotate(key=Cast("pk", output_field=CharField()))
        .values("key")
    )
    return _active_role_assignments(Organisation, roles).filter(
        object_id=str(organisation.pk)
    ) | _active_role_assignments(Cohort, roles).filter(object_id__in=cohort_keys)


def has_staff_assignments(user: User, organisation: Organisation) -> bool:
    """Whether `user` holds any active staff role in the organisation,
    whether or not a StaffMember row lets it count."""
    return staff_assignments(organisation).filter(user=user).exists()


def staff_of(organisation: Organisation) -> QuerySet[User]:
    """Everyone on the organisation's staff: the users with a StaffMember
    row here, active or not, together with everyone holding a staff role
    here. Inactive accounts stay listed; they still hold the row or the
    role. A site admin or superuser is here only through a row or a role,
    never through their site-level access. _base_manager, because the
    organisation handled is not always the Site the current request is for,
    and the site-aware manager would hide its rows."""
    from freedom_ls.accounts.models import User

    members = StaffMember._base_manager.filter(organisation=organisation)
    return User.objects.filter(
        Q(pk__in=members.values("user_id"))
        | Q(pk__in=staff_assignments(organisation).values("user_id"))
    ).order_by("first_name", "last_name", "email", "pk")


@dataclass(frozen=True)
class CohortEducator:
    """One person who reaches this cohort through a staff role: the role,
    its display name, and whether it is held on the cohort or on the whole
    organisation. A person's row has `role` and `target` of their cohort role
    when they hold one, otherwise of the first organisation role; its display
    name lists every role that reaches the cohort."""

    user: User
    role: str
    display_name: str
    target: RoleTarget


def _educators_through(
    model: type[Model], key: object, cohort: Cohort, target: RoleTarget
) -> list[CohortEducator]:
    """The active holders of roles granting view_cohort on one `model` row,
    gated on an active StaffMember the same way can() gates every grant.

    The roles come from the site's config, as every other grant lookup
    reads them, so a downstream role that grants view_cohort is listed and
    an assignment of a role the config no longer names is left out."""
    roles = get_role_config(cohort.site.name)
    assignments = list(
        _active_role_assignments(model, roles_granting(VIEW_COHORT, cohort.site))
        .filter(object_id=str(key))
        .select_related("user")
    )
    member_user_ids = set(
        StaffMember.objects.filter(
            organisation=cohort.organisation,
            is_active=True,
            user_id__in=[assignment.user_id for assignment in assignments],
        ).values_list("user_id", flat=True)
    )
    return [
        CohortEducator(
            user=assignment.user,
            role=assignment.role,
            display_name=roles[assignment.role].display_name,
            target=target,
        )
        for assignment in assignments
        if assignment.user.is_active and assignment.user_id in member_user_ids
    ]


def _staff_role_rank(role: str) -> int:
    """A role's place in STAFF_ROLES; a role outside it sorts after them."""
    return STAFF_ROLES.index(role) if role in STAFF_ROLES else len(STAFF_ROLES)


def _one_row_per_person(
    educators: list[CohortEducator], cohort: Cohort
) -> list[CohortEducator]:
    """One row per person, labelled with every role that reaches the cohort.
    A person holding a role on the cohort gets their shown cohort role
    first, then each organisation role in STAFF_ROLES order; the row's role
    and target stay the cohort role, which is all that is edited here. A
    person reaching the cohort only through organisation roles gets one row
    naming them all in STAFF_ROLES order."""
    config = get_role_config(cohort.site.name)
    by_person: dict[object, list[CohortEducator]] = {}
    for educator in educators:
        by_person.setdefault(educator.user.pk, []).append(educator)
    rows: list[CohortEducator] = []
    for held in by_person.values():
        user = held[0].user
        cohort_roles = {e.role for e in held if e.target == "cohort"}
        organisation_roles = sorted(
            {e.role for e in held if e.target != "cohort"}, key=_staff_role_rank
        )
        if cohort_roles:
            role = shown_cohort_role(cohort_roles) or min(
                cohort_roles, key=_staff_role_rank
            )
            shown = [role, *organisation_roles]
            target: RoleTarget = "cohort"
        else:
            role = organisation_roles[0]
            shown = organisation_roles
            target = "organisation"
        rows.append(
            CohortEducator(
                user=user,
                role=role,
                display_name=", ".join(config[r].display_name for r in shown),
                target=target,
            )
        )
    return rows


def cohort_educators(cohort: Cohort) -> list[CohortEducator]:
    """Everyone who reaches this cohort through a staff role granting
    view_cohort: assignments on the cohort and on its organisation, one row
    per person. A person holding a role on the cohort has it first (Cohort
    admin when they hold both), then their organisation roles; a person
    holding only organisation roles has one row naming them all. Ordered by name, then the cohort's own rows before the
    organisation's, then role. A site-level admin appears only through such a
    role."""
    educators = _one_row_per_person(
        _educators_through(Cohort, cohort.pk, cohort, "cohort")
        + _educators_through(
            Organisation, cohort.organisation_id, cohort, "organisation"
        ),
        cohort,
    )
    educators.sort(
        key=lambda educator: (
            educator.user.first_name,
            educator.user.last_name,
            educator.target != "cohort",
            educator.role,
        )
    )
    return educators


def _active_staff_user_ids(organisation: Organisation) -> QuerySet:
    """The ids of the organisation's active staff members. _base_manager,
    because the organisation handled is not always the Site the current
    request is for, and the site-aware manager would hide its rows."""
    return StaffMember._base_manager.filter(
        organisation=organisation, is_active=True
    ).values("user_id")


def _visible_staff_user_ids(actor: User, organisation: Organisation) -> QuerySet:
    active = _active_staff_user_ids(organisation)
    if can(actor, VIEW_ORGANISATION_STAFF, organisation):
        return active
    cohorts = cohorts_visible_to(actor, organisation, capability=ASSIGN_COHORT_VIEWER)
    cohort_keys = cohorts.annotate(key=Cast("pk", output_field=CharField())).values(
        "key"
    )
    cohort_roles = frozenset(STAFF_ROLES) - frozenset(ORGANISATION_ROLES)
    return (
        _active_role_assignments(Cohort, cohort_roles)
        .filter(object_id__in=cohort_keys, user_id__in=active)
        .values("user_id")
    )


def _people(actor: User, organisation: Organisation, user_ids: Q) -> QuerySet[User]:
    """Active accounts on the organisation's site matching `user_ids`,
    without the actor, by name. `site` is filtered by hand: the user
    model's manager does not narrow by the request's site."""
    from freedom_ls.accounts.models import User

    return (
        User.objects.filter(user_ids, site=organisation.site, is_active=True)
        .exclude(pk=actor.pk)
        .order_by("first_name", "last_name", "email", "pk")
    )


def visible_staff(actor: User, organisation: Organisation) -> QuerySet[User]:
    """The staff whose names `actor` may see here: everyone active on the
    staff for a holder of view_organisation_staff, otherwise the active staff
    holding a role on a cohort the actor may give cohort_viewer on."""
    return _people(
        actor, organisation, Q(pk__in=_visible_staff_user_ids(actor, organisation))
    )


def pickable_staff(actor: User, organisation: Organisation) -> QuerySet[User]:
    """Who `actor` may pick when adding staff: their visible staff, plus
    the organisation's active learners for someone who may add staff."""
    user_ids = Q(pk__in=_visible_staff_user_ids(actor, organisation))
    if can(actor, ADD_STAFF_MEMBER, organisation):
        learners = Learner.objects.filter(organisation=organisation, is_active=True)
        user_ids |= Q(pk__in=learners.values("user_id"))
    return _people(actor, organisation, user_ids)


# The rules for who may change a learner's account. Each read goes through
# _base_manager: one account spans every site of the installation, so a record
# on any site counts. Each rule is one query on the user's row, so a check made
# inside a transaction reads current data.


def _system_access_q() -> Q:
    return (
        Q(is_staff=True)
        | Q(is_superuser=True)
        | Q(Exists(SystemRoleAssignment._base_manager.filter(user=OuterRef("pk"))))
    )


def _account_matches(learner: Learner, condition: Q) -> bool:
    return User._base_manager.filter(condition, pk=learner.user_id).exists()


def account_has_system_access(learner: Learner) -> bool:
    """Whether the learner's account is staff, superuser or holds a system role.

    Inactive roles count: reactivating a record restores its access.
    """
    return _account_matches(learner, _system_access_q())


def account_used_elsewhere(learner: Learner) -> bool:
    """Whether the learner's account reaches beyond the learner's organisation:
    system access, a site role, a learner or staff record in another
    organisation, a role on anything but this organisation and its cohorts, or
    a use another app registered in `account_uses`.

    Inactive records count: reactivating one restores its access.
    """
    user = OuterRef("pk")
    cohort_keys = (
        Cohort._base_manager.filter(organisation_id=learner.organisation_id)
        .annotate(key=Cast("pk", output_field=CharField()))
        .values("key")
    )
    own_targets = Q(
        content_type=ContentType.objects.get_for_model(Organisation),
        object_id=str(learner.organisation_id),
    ) | Q(
        content_type=ContentType.objects.get_for_model(Cohort),
        object_id__in=cohort_keys,
    )
    return _account_matches(
        learner,
        _system_access_q()
        | Q(Exists(SiteRoleAssignment._base_manager.filter(user=user)))
        | Q(
            Exists(
                Learner._base_manager.filter(user=user).exclude(
                    organisation_id=learner.organisation_id
                )
            )
        )
        | Q(
            Exists(
                StaffMember._base_manager.filter(user=user).exclude(
                    organisation_id=learner.organisation_id
                )
            )
        )
        | Q(
            Exists(
                ObjectRoleAssignment._base_manager.filter(user=user).exclude(
                    own_targets
                )
            )
        )
        | reduce(or_, registered_account_uses(learner), Q()),
    )


def account_holds_staff_role(learner: Learner) -> bool:
    """Whether the learner's account is staff anywhere, in this organisation or
    another: system access, a staff record or any role.

    Inactive records count: reactivating one restores its access.
    """
    user = OuterRef("pk")
    return _account_matches(
        learner,
        _system_access_q()
        | Q(Exists(SiteRoleAssignment._base_manager.filter(user=user)))
        | Q(Exists(StaffMember._base_manager.filter(user=user)))
        | Q(Exists(ObjectRoleAssignment._base_manager.filter(user=user))),
    )


def may_change_any_account(actor: RequestUser, learner: Learner) -> bool:
    """Whether `actor` may change accounts on the learner's site.

    Asked of the site, not the learner: an account spans organisations, so a
    grant on one organisation must not reach it.
    """
    return can(actor, CHANGE_USER, learner.organisation.site)


def may_edit_learner_name(actor: RequestUser, learner: Learner) -> bool:
    """Whether `actor` may change the name on the learner's account."""
    return may_change_any_account(actor, learner) or (
        can(actor, CHANGE_LEARNER, learner) and not account_used_elsewhere(learner)
    )


def may_change_learner_email(actor: RequestUser, learner: Learner) -> bool:
    """Whether `actor` may change the email on the learner's account.

    Says nothing about whether the account is still pending, the only state in
    which its email can change: callers check that.
    """
    if may_change_any_account(actor, learner):
        return cast("User", actor).is_superuser or not account_has_system_access(
            learner
        )
    return (
        can(actor, CHANGE_LEARNER, learner)
        and not account_used_elsewhere(learner)
        and not account_holds_staff_role(learner)
    )
