"""`can`, the single capability check every permission decision in the
educator interface answers through, and the audit write for a view of
question detail.

It reads role assignments and the role config, never guardian rows, so a
config change or a fresh grant takes effect immediately, with nothing to
re-sync. Inside a read request the site and organisation levels are read once
and a request sees the grants as they were when it first asked; a write, and
code outside a request, read them afresh on every call. `queries.py` reuses the private builders below to build the
queryset twin of each step, so the two can never disagree.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.db.models import CharField, Exists, Model, OuterRef, Q, QuerySet
from django.db.models.functions import Cast
from django.http import HttpRequest

from freedom_ls.audit_log.writer import record_entry
from freedom_ls.base.json_types import JSONValue
from freedom_ls.learner_management.models import (
    Cohort,
    CohortMembership,
    Learner,
    StaffMember,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import organisation_of
from freedom_ls.role_based_permissions.loader import get_role_config
from freedom_ls.role_based_permissions.models import (
    ObjectRoleAssignment,
    SiteRoleAssignment,
)
from freedom_ls.site_aware_models.models import (
    _thread_locals,
    get_cached_site,
    site_of,
)

if TYPE_CHECKING:
    from django.contrib.auth.models import AbstractBaseUser, AnonymousUser

    from freedom_ls.accounts.models import User

    type RequestUser = User | AnonymousUser | AbstractBaseUser
    type Holder = User | OuterRef


VIEW_COURSE_QUESTIONS = "freedom_ls_content_engine.view_course_questions"
MODERATE_QUIZ_MARKS = "freedom_ls_form_engine.moderate_quiz_marks"
VIEW_DEADLINES = "freedom_ls_deadlines.view_deadlines"
CHANGE_DEADLINES = "freedom_ls_deadlines.change_deadlines"


def roles_granting(capability: str, site: Site) -> frozenset[str]:
    """The role keys on `site` whose permissions include `capability`."""
    config = get_role_config(site.name)
    return frozenset(
        key for key, role in config.items() if capability in role.permissions
    )


def _current_site() -> Site | None:
    """The site of the current request, or None with no request in scope.

    organisations_accessible_to and all_cohorts_visible_to have no scope
    object of their own to take a site from. They must not call
    Site.objects.get_current(): this project never sets SITE_ID, so that
    raises outside tests, where mock_site_context patches it. This resolves
    the site the same way fire_webhook_event does, and is the same
    request-site SiteAwareManager already filters these querysets by.
    """
    request = getattr(_thread_locals, "request", None)
    if request is None:
        return None
    site = get_cached_site(request)
    return site if isinstance(site, Site) else None


def _site_of(scope: Model) -> Site:
    """The site a scope object belongs to. A Site is its own site.

    Raises for a scope kind can() has no rule for, matching
    _organisation_of: an unsupported scope is a bug in the caller.
    """
    if isinstance(scope, (Site, Organisation, Cohort, Learner)):
        return site_of(scope)
    raise TypeError(f"can() has no site rule for {type(scope).__name__}")


def _organisation_of(scope: Model) -> Organisation | None:
    """The organisation a scope object belongs to, or None for a Site.

    Raises for a scope kind can() has no rule for, rather than denying
    silently: an unsupported scope is a bug in the caller, not a request to
    refuse.
    """
    if isinstance(scope, (Site, Organisation, Cohort, Learner)):
        return organisation_of(scope)
    raise TypeError(f"can() has no organisation rule for {type(scope).__name__}")


def _site_grants(
    user: Holder, roles: frozenset[str], site: Site
) -> QuerySet[SiteRoleAssignment]:
    """Active site-level grants of any of `roles` on `site`."""
    return SiteRoleAssignment.objects.filter(
        user=user, site=site, role__in=roles, is_active=True
    )


def _active_role_assignments(
    model: type[Model], roles: frozenset[str]
) -> QuerySet[ObjectRoleAssignment]:
    """Active object-level grants of any of `roles` on instances of `model`.

    The one place the assignment-table join is written.
    """
    return ObjectRoleAssignment.objects.filter(
        role__in=roles,
        is_active=True,
        content_type=ContentType.objects.get_for_model(model),
    )


def _grant_exists(model: type[Model], user: Holder, roles: frozenset[str]) -> Exists:
    """An Exists() matching an active grant of `roles` on the outer row.

    `object_id` is a CharField and every target here has a UUID primary
    key, so the join casts the outer pk to text rather than the other way
    round. Shared by _granted_organisations and _granted_cohorts, which each
    embed this in their own model's queryset -- .objects itself has to stay
    on the concrete model for the ORM to know which table to query.
    """
    return Exists(
        _active_role_assignments(model, roles).filter(
            Q(user=user), object_id=Cast(OuterRef("pk"), output_field=CharField())
        )
    )


def _staff_organisations(user: Holder) -> QuerySet:
    """The organisations `user` holds an active StaffMember row in.

    The gate every organisation or cohort grant is checked against: a role
    assignment alone is not enough, because deactivating this row must
    switch off the grants it covers without touching the assignments
    themselves. A site-level grant never needs this -- _site_grants stays
    ungated.
    """
    return StaffMember.objects.filter(user=user, is_active=True).values(
        "organisation_id"
    )


@dataclass(frozen=True)
class RoleGrants:
    """One user's active grants on one site at the site and organisation levels.

    Holds every role key, not one capability's roles, so a single load answers
    every capability. An organisation pk is text because
    ObjectRoleAssignment.object_id is a CharField.
    """

    site_roles: frozenset[str]
    organisation_roles: frozenset[tuple[str, str]]


def _staff_organisation_ids_as_text(user: Holder) -> QuerySet:
    """The gate of _staff_organisations, with each organisation pk cast to
    text to match ObjectRoleAssignment.object_id."""
    return _staff_organisations(user).values(
        organisation_text=Cast("organisation_id", output_field=CharField())
    )


def _load_role_grants(user: User, site: Site) -> RoleGrants:
    """Read `user`'s site and organisation grants on `site`, in two queries."""
    every_role = frozenset(get_role_config(site.name))
    site_roles = _site_grants(user, every_role, site).values_list("role", flat=True)
    organisation_roles = (
        _active_role_assignments(Organisation, every_role)
        .filter(user=user, object_id__in=_staff_organisation_ids_as_text(user))
        .values_list("role", "object_id")
    )
    return RoleGrants(frozenset(site_roles), frozenset(organisation_roles))


class _RoleGrantsRequest(HttpRequest):
    """Typing-only view of a request that holds the role grants loaded during
    it. Never instantiated; only used with cast()."""

    role_grants: dict[tuple[int, int], RoleGrants]


def _role_grants(user: User, site: Site) -> RoleGrants:
    """The RoleGrants for `user` on `site`, loaded once per read request.

    A read cannot change a grant, so a GET or HEAD keeps what it loaded. A
    write loads afresh on every call: the staff actions grant, revoke or
    deactivate and then ask can() again in the same POST. With no request,
    or a stand-in that is not an HttpRequest, nothing is kept, so a grant
    made between two calls always counts.
    """
    request = getattr(_thread_locals, "request", None)
    if not isinstance(request, HttpRequest) or request.method not in ("GET", "HEAD"):
        return _load_role_grants(user, site)
    held = cast(_RoleGrantsRequest, request)
    loaded = getattr(held, "role_grants", None)
    if loaded is None:
        loaded = held.role_grants = {}
    key = (user.pk, site.pk)
    if key not in loaded:
        loaded[key] = _load_role_grants(user, site)
    return loaded[key]


def _granted_organisations(
    user: Holder, roles: frozenset[str], *, gated: bool = True
) -> QuerySet[Organisation]:
    """Organisations `user` holds an active grant of `roles` on, gated on an
    active StaffMember for each one unless `gated` is False."""
    organisations = Organisation.objects.filter(
        _grant_exists(Organisation, user, roles)
    )
    if gated:
        organisations = organisations.filter(pk__in=_staff_organisations(user))
    return organisations


def _granted_cohorts(
    user: Holder, roles: frozenset[str], *, gated: bool = True
) -> QuerySet[Cohort]:
    """Cohorts `user` holds an active grant of `roles` on, gated on an active
    StaffMember for the cohort's organisation unless `gated` is False."""
    cohorts = Cohort.objects.filter(_grant_exists(Cohort, user, roles))
    if gated:
        cohorts = cohorts.filter(organisation_id__in=_staff_organisations(user))
    return cohorts


def can(user: RequestUser, capability: str, scope: Model) -> bool:
    """Whether `user` may exercise `capability` on `scope`.

    Resolves in order: superuser, a site-level grant, an organisation-level
    grant, then a cohort-level grant covering `scope` itself or, for a
    Learner, through a CohortMembership. A grant on a container covers
    everything inside it -- nothing is written onto the children it covers,
    so a container built after the grant is covered just the same. `can`
    ignores the scope object's own is_active.

    The site and organisation levels are read once per read request; a write
    reads them afresh.
    """
    if not user.is_authenticated or not user.is_active:
        return False
    user = cast("User", user)
    if user.is_superuser:
        return True
    site = _site_of(scope)
    roles = roles_granting(capability, site)
    if not roles:
        return False
    grants = _role_grants(user, site)
    if roles & grants.site_roles:
        return True
    organisation = _organisation_of(scope)
    if organisation is None:
        return False
    organisation_pk = str(organisation.pk)
    if any((role, organisation_pk) in grants.organisation_roles for role in roles):
        return True
    cohorts = _granted_cohorts(user, roles)
    if isinstance(scope, Cohort):
        return cohorts.filter(pk=scope.pk).exists()
    if isinstance(scope, Learner):
        return CohortMembership.objects.filter(
            learner=scope, cohort__in=cohorts
        ).exists()
    return False


def _can_on_organisation(
    user: RequestUser, capability: str, organisation: Organisation
) -> bool:
    """Whether `user` holds `capability` on `organisation` itself.

    Always asked of the organisation, never of a cohort or learner inside
    it, so a cohort-level grant of the capability can never pass.
    """
    return can(user, capability, organisation)


def can_view_course_questions(user: RequestUser, organisation: Organisation) -> bool:
    """Whether `user` may see question detail in `organisation`."""
    return _can_on_organisation(user, VIEW_COURSE_QUESTIONS, organisation)


def can_moderate_quiz_marks(user: RequestUser, organisation: Organisation) -> bool:
    """Whether `user` may moderate quiz marks in `organisation`."""
    return _can_on_organisation(user, MODERATE_QUIZ_MARKS, organisation)


def record_question_view(
    *,
    actor: User,
    target: Model,
    target_label: str,
    organisation: Organisation | None,
    subjects: Iterable[Model] = (),
    details: dict[str, JSONValue],
) -> None:
    """Write the audit entry for one view of question detail.

    Every surface that shows question detail writes through here, so the
    action code and the shape of `details` cannot drift between them.
    """
    record_entry(
        action="question.viewed",
        actor=actor,
        target=target,
        target_label=target_label,
        organisation=organisation,
        subjects=subjects,
        details=details,
    )
