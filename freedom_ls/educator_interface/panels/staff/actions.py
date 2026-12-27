"""Staff role helpers, refusals and the actions on staff members and their roles."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import cast

from panel_framework.actions import (
    REFRESH_SUBMIT_NAME,
    ConfirmAction,
    ModalPanelAction,
    PanelAction,
    changed_response,
    denied_response,
    field_error_count,
    join_prose,
    refusal_response,
)
from panel_framework.context import PanelContext
from panel_framework.forms import ReasonForm

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Model, QuerySet
from django.http import (
    Http404,
    HttpRequest,
    HttpResponse,
    QueryDict,
)
from django.shortcuts import render
from django.urls import reverse

from freedom_ls.accounts.account_setup import (
    EmailInUseOnAnotherSite,
    lookup_user,
    match_or_create_user,
    send_account_setup_email,
)
from freedom_ls.accounts.models import User
from freedom_ls.accounts.search import MIN_TERM_LENGTH, term_condition
from freedom_ls.base.page_links import page_link
from freedom_ls.educator_interface.events import (
    STAFF_CHANGED,
)
from freedom_ls.educator_interface.forms import (
    STAFF_NAME_MAX_LENGTH,
    StaffEmailForm,
    StaffNamesForm,
)
from freedom_ls.educator_interface.panels.common.actions import (
    EducatorReasonMixin,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.staff.filters import may_see_staff_roles
from freedom_ls.educator_interface.role_changes import (
    Changeable,
    HeldRoles,
    OutsideChangeableError,
    ReviewedChanges,
    RoleScreen,
    apply_reviewed_changes,
    held_now,
    review_lines,
    reviewed_changes,
    reviewed_changes_from_post,
    role_screen_from_post,
)
from freedom_ls.educator_interface.staff import (
    RoleEntry,
    _cohort_label,
    current_role_entries,
)
from freedom_ls.educator_interface.user_display import email_below_name
from freedom_ls.learner_management.capabilities import _active_role_assignments, can
from freedom_ls.learner_management.models import (
    Cohort,
    StaffMember,
)
from freedom_ls.learner_management.queries import (
    ADD_STAFF_MEMBER,
    ASSIGN_COHORT_VIEWER,
    COHORT_ROLES,
    ORGANISATION_ROLES,
    cohorts_visible_to,
    has_staff_assignments,
    pickable_staff,
    role_includes,
    shown_cohort_role,
    staff_of,
)
from freedom_ls.learner_management.role_assignment import (
    ASSIGN,
    CHANGE_STAFF_MEMBER,
    GrantableRole,
    add_staff_member,
    deactivate_role,
    grantable_roles,
    is_last_organisation_admin,
    is_site_level_admin,
    set_staff_member_active,
)
from freedom_ls.learner_management.utils import (
    ensure_staff_member,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.exceptions import (
    RefusalReason,
    RoleChangeRefused,
)
from freedom_ls.role_based_permissions.loader import get_role_config
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment

__all__ = [
    "CHOOSE_ROLE_MESSAGE",
    "NAME_TOO_LONG_MESSAGE",
    "NOTHING_CHANGED_MESSAGE",
    "OTHER_SITE_MESSAGE",
    "OUTSIDE_CHANGEABLE_MESSAGE",
    "REFUSAL_MESSAGES",
    "SEARCH_LISTBOX_ID",
    "AddStaffMemberAction",
    "AddStaffMemberToCohortAction",
    "CohortLimitedRolesMixin",
    "CohortRoleAction",
    "DeactivateStaffMemberAction",
    "EditCohortRolesAction",
    "EditRolesAction",
    "ReactivateStaffMemberAction",
    "RemoveStaffFromCohortAction",
    "RoleChangeStepsMixin",
    "StaffMemberStateAction",
    "StaffRowMixin",
    "UnusablePersonError",
    "_organisation",
    "_refused",
    "changeable_roles",
    "grantable_roles_for",
    "has_grantable_roles",
    "holds_changeable_role",
    "role_entries_shown_to",
    "role_reach",
    "role_refusal_response",
    "roles_grantable_on",
    "staff_member_changed_response",
]


def grantable_roles_for(request: HttpRequest) -> list[GrantableRole]:
    """The grantor's grantable roles in the request's organisation, computed
    once and kept on the request, so every cell and action on a page reads
    the same list."""
    scoped = cast("OrganisationScopedRequest", request)
    cached = getattr(scoped, "grantable_roles", None)
    if cached is None:
        cached = grantable_roles(cast("User", scoped.user), scoped.organisation)
        scoped.grantable_roles = cached
    return cached


def roles_grantable_on(request: HttpRequest, cohort: Cohort) -> set[str]:
    """The role keys the grantor may give or take on this cohort."""
    return {
        grantable.role
        for grantable in grantable_roles_for(request)
        if grantable.cohorts is not None and cohort in grantable.cohorts
    }


def role_reach(request: HttpRequest, role: str) -> set[Cohort]:
    """The cohorts the grantor may give or take `role` on, inactive ones
    included, computed once per role and kept on the request."""
    scoped = cast("OrganisationScopedRequest", request)
    cached: dict[str, set[Cohort]] | None = getattr(scoped, "role_reach", None)
    if cached is None:
        cached = {}
        scoped.role_reach = cached
    if role not in cached:
        cached[role] = set(
            cohorts_visible_to(
                cast("User", scoped.user),
                scoped.organisation,
                capability=ASSIGN.format(role=role),
            )
        )
    return cached[role]


def role_entries_shown_to(
    request: HttpRequest, entries: list[RoleEntry]
) -> list[RoleEntry]:
    """The part of a person's roles the viewer may read. A viewer who may see
    staff roles reads them all. Anyone else reads a cohort role on the cohorts
    they may give it on, which that cohort's own Staff list already shows
    them, and no organisation role."""
    if may_see_staff_roles(request):
        return entries
    reach = {
        grantable.role: set(grantable.cohorts)
        for grantable in grantable_roles_for(request)
        if grantable.cohorts is not None
    }
    trimmed = (
        replace(
            entry,
            cohorts=tuple(c for c in entry.cohorts if c in reach.get(entry.role, ())),
        )
        for entry in entries
    )
    return [entry for entry in trimmed if entry.cohorts]


def has_grantable_roles(ctx: PanelContext) -> bool:
    """Whether the viewer may give any staff role here. The organisation-level
    can() is false for a cohort admin, so the per-entry actions ask this
    instead and assign_role / deactivate_role re-check each target."""
    return bool(grantable_roles_for(ctx.request))


def changeable_roles(request: HttpRequest) -> Changeable:
    """The organisation roles the viewer may give, when they may see staff
    roles, and the cohorts they may give both cohort roles on. Inactive
    cohorts are in it, so a role on one can still be removed. An
    organisation role the site's config leaves out is not in it."""
    organisation = cast("OrganisationScopedRequest", request).organisation
    config = get_role_config(organisation.site.name)
    organisation_roles = (
        frozenset(
            grantable.role
            for grantable in grantable_roles_for(request)
            if grantable.cohorts is None and grantable.role in config
        )
        if may_see_staff_roles(request)
        else frozenset()
    )
    cohorts = set.intersection(*(role_reach(request, role) for role in COHORT_ROLES))
    return Changeable(organisation_roles, frozenset(cohorts))


def holds_changeable_role(request: HttpRequest, entries: list[RoleEntry]) -> bool:
    """Whether any of these roles is one the viewer may change."""
    changeable = changeable_roles(request)
    return any(
        entry.role in changeable.organisation_roles
        or not changeable.cohorts.isdisjoint(entry.cohorts)
        for entry in entries
    )


#: The in-dialog message for each refusal the interface can show. NOT_PERMITTED is
#: the 403 denied fragment instead, and LAST_SITE_ADMIN cannot arise, because
#: site_admin is never granted or removed from here, so a KeyError on it is a bug.
REFUSAL_MESSAGES: dict[RefusalReason, str] = {
    RefusalReason.INACTIVE_USER: (
        "This person's account is turned off, so they can't be given a role."
    ),
    RefusalReason.SELF: (
        "You can't change your own roles. Ask another organisation admin."
    ),
    RefusalReason.LAST_ORGANISATION_ADMIN: (
        "{name} is this organisation's only organisation admin. "
        "Add another organisation admin first."
    ),
    RefusalReason.ALREADY_STAFF: "{name} is already on the staff here.",
    RefusalReason.INACTIVE_STAFF_MEMBER: (
        "{name} is an inactive staff member here. Use Reactivate staff member instead."
    ),
    RefusalReason.NOT_VISIBLE: (
        "No staff member you can add has this email. "
        "Ask an organisation admin to add them."
    ),
}

CHOOSE_ROLE_MESSAGE = "Choose a role on {cohort}."
LOST_STAFF_ACCESS_MESSAGE = "You no longer have staff access."
NAME_TOO_LONG_MESSAGE = "A name can be at most {length} characters."
NOTHING_CHANGED_MESSAGE = "Nothing has changed."
OUTSIDE_CHANGEABLE_MESSAGE = "One of the roles you chose is not yours to change."

SEARCH_LISTBOX_ID = "staff-search-listbox"
OTHER_SITE_MESSAGE = (
    "This address belongs to an account on another site. Use a different address."
)


def _organisation(ctx: PanelContext) -> Organisation:
    return cast("OrganisationScopedRequest", ctx.request).organisation


def _refused(ctx: PanelContext, message: str) -> HttpResponse:
    """The 422 message a staff dialog shows in place of its body."""
    return refusal_response(ctx, title="This change wasn't made", message=message)


def role_refusal_response(
    ctx: PanelContext, action: PanelAction, refused: RoleChangeRefused, name: str
) -> HttpResponse:
    """What a refused role change answers with: the 403 denied fragment for
    a missing capability, else a 422 message inside the dialog."""
    if refused.reason == RefusalReason.NOT_PERMITTED:
        return denied_response(ctx, action)
    return _refused(ctx, REFUSAL_MESSAGES[refused.reason].format(name=name))


def staff_member_changed_response(user: User, ctx: PanelContext) -> HttpResponse:
    """The changed response. When the change took away the actor's own access
    to the section the action was posted from (they removed their own
    Organisation admin on Staff), it also sends them to the first section
    they can still see. When none shows, they have no staff access left, so
    it sends them to the site home with a message saying so, since the
    educator root would 404 for them."""
    from panel_framework.views import first_visible_section

    from freedom_ls.educator_interface.views import interface_config

    response = changed_response({STAFF_CHANGED: [str(user.pk)]})
    request = ctx.request
    # Visibility answers cached earlier in this request predate the change.
    for cached in ("works_with_cohorts", "may_see_staff_roles"):
        vars(request).pop(cached, None)
    if ctx.config.is_visible(request) and ctx.config.is_available(request):
        return response
    landing = first_visible_section(interface_config, request)
    if landing is None:
        messages.info(request, LOST_STAFF_ACCESS_MESSAGE)
        response["HX-Redirect"] = page_link("dashboard")
    else:
        response["HX-Redirect"] = reverse(
            "educator_interface:interface",
            kwargs={
                "organisation_slug": cast(
                    "OrganisationScopedRequest", request
                ).organisation.slug,
                "path_string": landing.url_name,
            },
        )
    return response


class StaffRowMixin(PanelAction):
    """An action on one staff member, named by the `user` parameter and read
    through staff_of, so a missing, malformed or non-staff value is a 404."""

    row_param = "user"

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[User]:
        return staff_of(_organisation(ctx))

    def _staff_member(self, ctx: PanelContext) -> User:
        return cast(User, self.get_row_object(ctx))


class RoleChangeStepsMixin(PanelAction):
    """The role screen, review and save steps of a dialog that changes one
    person's roles. The step is the posted `step`: `review` (role screen to
    review), `back` (review to role screen) or `save`. A subclass names the
    person with `_person` and, when the viewer's reach is not the
    organisation's, what they may change on that person with `_changeable`. It
    calls `_dispatch_step` from its own `handle_confirmed_submit`, because
    ReasonMixin, listed first in the bases, defines that method too and would
    otherwise shadow this one.

    `get_context_data` rebuilds the current step from the posted values, so a
    422 re-render of the review step stays on the review step."""

    template_name = "educator_interface/modal/edit_roles.html"
    #: Whether the role screen is limited to one cohort, with no Add cohort and
    #: no "No role" option.
    cohort_limited = False
    #: The posted steps that answer with the dialog body for that step. `save`
    #: is not among them: it writes.
    rendered_steps: frozenset[str] = frozenset({"review", "back"})
    get_reason_form: Callable[[PanelContext, Mapping[str, str] | None], ReasonForm]

    def _person(self, ctx: PanelContext) -> User:
        raise NotImplementedError

    def _changeable(self, ctx: PanelContext, user: User) -> Changeable:
        """What the viewer may change anywhere in the organisation."""
        return changeable_roles(ctx.request)

    def _dialog_title(self, ctx: PanelContext, user: User) -> str:
        return f"Edit roles for {user.display_name}"

    def _account_context(self, ctx: PanelContext, user: User) -> dict[str, object]:
        """What every step also shows about who the person is."""
        return {}

    def _input_error(
        self, ctx: PanelContext, user: User, changeable: Changeable
    ) -> str:
        """A sentence for a posted value that has to be fixed on the role
        screen before the changes are reviewed or saved, or an empty string."""
        return ""

    def _joins_staff(self, ctx: PanelContext, user: User) -> bool:
        """Whether a save with no role changes still does something: it adds
        the person to the staff with no roles."""
        return False

    def _empty_changes_step(
        self,
        ctx: PanelContext,
        user: User,
        changeable: Changeable,
        held: HeldRoles,
        screen: RoleScreen,
        changes: ReviewedChanges,
    ) -> dict[str, object]:
        """The step for a role screen that asks for no change."""
        if self._joins_staff(ctx, user):
            return self._review_step(ctx, user, held, screen, changes)
        return self._screen_step(
            ctx, user, changeable, held, screen, NOTHING_CHANGED_MESSAGE
        )

    @staticmethod
    def _posted_step(ctx: PanelContext) -> str:
        return ctx.request.POST.get("step", "") if ctx.request.method == "POST" else ""

    def _organisation_rows(
        self,
        ctx: PanelContext,
        changeable: Changeable,
        ticked: frozenset[str],
        shown: set[str],
    ) -> list[dict[str, object]]:
        """A checkbox per organisation role the viewer may change, and a
        disabled, ticked one per role they may only see. A role they may
        neither change nor see is left out."""
        config = get_role_config(_organisation(ctx).site.name)
        return [
            {
                "value": role,
                "display_name": config[role].display_name,
                "description": config[role].description,
                "checked": role in ticked or role not in changeable.organisation_roles,
                "read_only": role not in changeable.organisation_roles,
            }
            for role in ORGANISATION_ROLES
            if role in changeable.organisation_roles or role in shown
        ]

    def _cohort_rows(
        self,
        ctx: PanelContext,
        changeable: Changeable,
        screen: RoleScreen,
        shown: dict[Cohort, set[str]],
    ) -> list[dict[str, object]]:
        """A row per cohort role on the screen, with a role choice, and a
        read-only one per cohort role the viewer may see but not change, by
        cohort name. A row set to no role has an empty `role`."""
        config = get_role_config(_organisation(ctx).site.name)
        rows = [
            (cohort, role, False) for cohort, role in screen.cohort_rows.items()
        ] + [
            (cohort, role, True)
            for cohort, held_roles in shown.items()
            if cohort not in changeable.cohorts
            and (role := shown_cohort_role(held_roles))
        ]
        return [
            {
                "pk": str(cohort.pk),
                "name": _cohort_label(cohort),
                "role": role or "",
                "role_name": config[role].display_name if role else "",
                "read_only": read_only,
            }
            for cohort, role, read_only in sorted(rows, key=lambda row: row[0].name)
        ]

    def _cohort_choices(self, changeable: Changeable) -> list[dict[str, str]]:
        """The active cohorts the viewer may give both cohort roles on, for the
        Add cohort search, by name."""
        return [
            {"pk": str(cohort.pk), "name": _cohort_label(cohort)}
            for cohort in sorted(changeable.cohorts, key=lambda c: c.name)
            if cohort.is_active
        ]

    def _inclusion(self, ctx: PanelContext) -> dict[str, object]:
        """Which organisation roles include which, for the role screen to show
        while an including role is ticked. `includers` maps each organisation
        role to the roles that include it, and `cohort_admin_includers` lists
        the organisation roles that include Cohort admin, each as its role key
        and display name, in staff role order."""
        site_name = _organisation(ctx).site.name
        config = get_role_config(site_name)

        def including(other: str) -> list[dict[str, str]]:
            return [
                {"role": role, "name": config[role].display_name}
                for role in ORGANISATION_ROLES
                if role_includes(site_name, role, other)
            ]

        return {
            "includers": {role: including(role) for role in ORGANISATION_ROLES},
            "cohort_admin_includers": including("cohort_admin"),
        }

    def _screen_step(
        self,
        ctx: PanelContext,
        user: User,
        changeable: Changeable,
        held: HeldRoles,
        screen: RoleScreen | None,
        error: str = "",
    ) -> dict[str, object]:
        """The role screen: opened on what `user` holds now, or on `screen`
        when the viewer has already set it. It lists the roles the viewer may
        see; those outside `changeable` show read-only."""
        config = get_role_config(_organisation(ctx).site.name)
        if screen is None:
            screen = RoleScreen(
                organisation_roles=held.organisation & changeable.organisation_roles,
                cohort_rows={
                    cohort: shown
                    for cohort in changeable.cohorts
                    if (
                        shown := shown_cohort_role(
                            held.cohorts.get(cohort, frozenset())
                        )
                    )
                },
            )
        shown_organisation: set[str] = set()
        shown_cohorts: dict[Cohort, set[str]] = {}
        entries = (
            [] if user._state.adding else current_role_entries(user, _organisation(ctx))
        )
        for entry in role_entries_shown_to(ctx.request, entries):
            if entry.target == "organisation":
                shown_organisation.add(entry.role)
            for cohort in entry.cohorts:
                shown_cohorts.setdefault(cohort, set()).add(entry.role)
        cohort_rows = self._cohort_rows(ctx, changeable, screen, shown_cohorts)
        return {
            "step": "screen",
            "dialog_title": self._dialog_title(ctx, user),
            "action_url": self.get_action_url(ctx),
            "person": user,
            "error_message": error,
            "organisation_roles": self._organisation_rows(
                ctx, changeable, screen.organisation_roles, shown_organisation
            ),
            "cohort_rows": [row for row in cohort_rows if not row["read_only"]],
            "read_only_cohort_rows": [row for row in cohort_rows if row["read_only"]],
            "cohort_choices": self._cohort_choices(changeable),
            "role_inclusion": self._inclusion(ctx),
            "cohort_limited": self.cohort_limited,
            "cohort_role_options": [
                (role, config[role].display_name)
                for role in reversed(COHORT_ROLES)
                if role in config
            ],
        }

    def _review_step(
        self,
        ctx: PanelContext,
        user: User,
        held: HeldRoles,
        screen: RoleScreen,
        changes: ReviewedChanges,
        error: str = "",
    ) -> dict[str, object]:
        added, deactivated = review_lines(changes, held, _organisation(ctx))
        viewer = cast("User", ctx.request.user)
        return {
            "step": "review",
            "dialog_title": f"Review changes for {user.display_name}",
            "action_url": self.get_action_url(ctx),
            "person": user,
            "error_message": error,
            "added": added,
            "deactivated": deactivated,
            # A role given to a deactivated staff member is recorded but gives
            # no access until they are reactivated.
            "waits_for_reactivation": bool(added)
            and not user._state.adding
            and StaffMember.objects.filter(
                organisation=_organisation(ctx), user=user, is_active=False
            ).exists(),
            "leaves_no_organisation_admin": is_site_level_admin(
                viewer, _organisation(ctx).site
            )
            and self._unticks_last_organisation_admin(ctx, user, changes),
            "is_self": user == viewer,
            "joins_staff": changes.is_empty(),
            "screen_inputs": screen.as_inputs(),
            "reviewed_inputs": changes.as_inputs(),
        }

    @staticmethod
    def _unticks_last_organisation_admin(
        ctx: PanelContext, user: User, changes: ReviewedChanges
    ) -> bool:
        """Whether the changes take Organisation admin from the one person who
        holds it."""
        return changes.organisation_roles.get(
            "organisation_admin"
        ) is False and is_last_organisation_admin(_organisation(ctx), user)

    @staticmethod
    def _posted_screen(post: QueryDict, changeable: Changeable) -> RoleScreen | None:
        """The posted role screen, or None when it names something the viewer
        may not change."""
        try:
            return role_screen_from_post(post, changeable)
        except OutsideChangeableError:
            return None

    def get_context_data(self, ctx: PanelContext) -> dict[str, object]:
        context = super().get_context_data(ctx)
        user = self._person(ctx)
        return (
            context
            | {"replaces_step": self._posted_step(ctx) in {"review", "back"}}
            | self._account_context(ctx, user)
            | self._step_context(ctx, user)
        )

    def _step_context(self, ctx: PanelContext, user: User) -> dict[str, object]:
        changeable = self._changeable(ctx, user)
        held = held_now(user, _organisation(ctx))
        step = self._posted_step(ctx)
        post = ctx.request.POST
        try:
            if step in {"review", "save"} and (
                error := self._input_error(ctx, user, changeable)
            ):
                return self._screen_step(
                    ctx,
                    user,
                    changeable,
                    held,
                    self._posted_screen(post, changeable),
                    error,
                )
            if step == "save":
                screen = role_screen_from_post(post, changeable)
                changes = reviewed_changes_from_post(post, changeable)
                return self._review_step(ctx, user, held, screen, changes)
            if step == "review":
                screen = role_screen_from_post(post, changeable)
                changes = reviewed_changes(screen, held, changeable)
                if changes.is_empty():
                    return self._empty_changes_step(
                        ctx, user, changeable, held, screen, changes
                    )
                # A site-level admin can always reach the organisation, so they
                # are warned on the review step instead of refused.
                if not is_site_level_admin(
                    cast("User", ctx.request.user), _organisation(ctx).site
                ) and self._unticks_last_organisation_admin(ctx, user, changes):
                    return self._screen_step(
                        ctx,
                        user,
                        changeable,
                        held,
                        screen,
                        REFUSAL_MESSAGES[RefusalReason.LAST_ORGANISATION_ADMIN].format(
                            name=user.display_name
                        ),
                    )
                return self._review_step(ctx, user, held, screen, changes)
            if step == "back":
                screen = role_screen_from_post(post, changeable)
                return self._screen_step(ctx, user, changeable, held, screen)
        except OutsideChangeableError:
            return self._screen_step(
                ctx, user, changeable, held, None, OUTSIDE_CHANGEABLE_MESSAGE
            )
        return self._screen_step(ctx, user, changeable, held, None)

    def _render_step(self, ctx: PanelContext) -> HttpResponse:
        """The posted step as a dialog body: 422 when it carries an error."""
        context = self.get_context_data(ctx)
        return render(
            ctx.request,
            self.template_name,
            context,
            status=422 if context["error_message"] else 200,
        )

    def _dispatch_step(self, ctx: PanelContext) -> HttpResponse:
        step = self._posted_step(ctx)
        if step in self.rendered_steps:
            return self._render_step(ctx)
        if step == "save":
            return self._save(ctx)
        raise Http404("No such step")

    def _apply(self, ctx: PanelContext, user: User, changes: ReviewedChanges) -> User:
        """Writes the reviewed changes and returns the person they were
        written for."""
        apply_reviewed_changes(
            cast("User", ctx.request.user),
            user,
            _organisation(ctx),
            changes,
            ctx.reason,
        )
        return user

    def _save(self, ctx: PanelContext) -> HttpResponse:
        user = self._person(ctx)
        changeable = self._changeable(ctx, user)
        try:
            changes = reviewed_changes_from_post(ctx.request.POST, changeable)
        except OutsideChangeableError:
            # What the viewer may change can have shrunk since the review.
            return denied_response(ctx, self)
        if self._input_error(ctx, user, changeable):
            return self._render_step(ctx)
        if changes.is_empty() and not self._joins_staff(ctx, user):
            return _refused(ctx, NOTHING_CHANGED_MESSAGE)
        try:
            saved = self._apply(ctx, user, changes)
        except RoleChangeRefused as refused:
            if refused.reason == RefusalReason.NOT_PERMITTED:
                return role_refusal_response(ctx, self, refused, user.display_name)
            message = REFUSAL_MESSAGES[refused.reason].format(name=user.display_name)
            context = {
                **self.get_context_data(ctx),
                "error_message": message,
                "reason_form": self.get_reason_form(ctx, ctx.request.POST),
            }
            return render(ctx.request, self.template_name, context, status=422)
        return staff_member_changed_response(saved, ctx)


class EditRolesAction(
    EducatorReasonMixin, RoleChangeStepsMixin, StaffRowMixin, ModalPanelAction
):
    """Sets every organisation role and cohort role of one staff member in a
    single save, from their row: the role screen, a review of what will be
    added and deactivated, then the save."""

    label = "Edit roles"
    action_name = "edit_roles"
    variant = "secondary"
    renders_in_footer = False

    def has_permission(self, ctx: PanelContext) -> bool:
        return has_grantable_roles(ctx)

    def permission_object(self, ctx: PanelContext) -> Model | None:
        return _organisation(ctx)

    def _person(self, ctx: PanelContext) -> User:
        return self._staff_member(ctx)

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        return self._dispatch_step(ctx)


class CohortLimitedRolesMixin(RoleChangeStepsMixin):
    """The role screen limited to one cohort, `ctx.instance`: that cohort's
    role choice alone, with no organisation roles, no Add cohort and no "No
    role" option."""

    cohort_limited = True

    def _changeable(self, ctx: PanelContext, user: User) -> Changeable:
        cohort = cast(Cohort, ctx.instance)
        grantable = roles_grantable_on(ctx.request, cohort)
        return Changeable(
            frozenset(),
            frozenset({cohort}) if set(COHORT_ROLES) <= grantable else frozenset(),
        )

    def _organisation_rows(
        self,
        ctx: PanelContext,
        changeable: Changeable,
        ticked: frozenset[str],
        shown: set[str],
    ) -> list[dict[str, object]]:
        return []

    def _cohort_choices(self, changeable: Changeable) -> list[dict[str, str]]:
        return []

    def _cohort_rows(
        self,
        ctx: PanelContext,
        changeable: Changeable,
        screen: RoleScreen,
        shown: dict[Cohort, set[str]],
    ) -> list[dict[str, object]]:
        cohort_key = str(cast(Cohort, ctx.instance).pk)
        return [
            row
            for row in super()._cohort_rows(ctx, changeable, screen, shown)
            if row["pk"] == cohort_key
        ]


class EditCohortRolesAction(CohortLimitedRolesMixin, EditRolesAction):
    """Edit roles limited to one cohort, from the cohort's Staff panel."""

    action_name = "edit_cohort_roles"

    def permission_object(self, ctx: PanelContext) -> Model | None:
        return ctx.instance

    def has_permission(self, ctx: PanelContext) -> bool:
        return ctx.instance is not None and bool(
            roles_grantable_on(ctx.request, cast(Cohort, ctx.instance))
        )

    def _dialog_title(self, ctx: PanelContext, user: User) -> str:
        return f"Edit roles for {user.display_name} on {_cohort_label(cast(Cohort, ctx.instance))}"


class UnusablePersonError(Exception):
    """The posted address cannot be used. `response` says why."""

    def __init__(self, response: HttpResponse) -> None:
        super().__init__()
        self.response = response


class AddStaffMemberAction(EducatorReasonMixin, RoleChangeStepsMixin, ModalPanelAction):
    """Adds a staff member in a dialog of steps: look up the address, set the
    roles on the same role screen as Edit roles, review, save. The person is
    the account the posted `email` matches, or a new one that the save
    creates, and every post matches the address again, so what the viewer may
    pick is checked at every step. Nothing is written until the save."""

    label = "Add staff member"
    variant = "primary"
    renders_in_header = True
    action_name = "add_staff_member"
    creates_record = True
    capability = ADD_STAFF_MEMBER
    template_name = "educator_interface/modal/add_staff_member.html"
    rendered_steps = frozenset({"lookup", "review", "back"})
    SEARCH_RESULT_LIMIT = 8

    def permission_object(self, ctx: PanelContext) -> Model | None:
        return _organisation(ctx)

    def has_permission(self, ctx: PanelContext) -> bool:
        """A viewer with nothing to grant is refused on every request, the
        search refresh included."""
        return super().has_permission(ctx) and bool(self._grantable(ctx))

    def _may_add_anyone(self, ctx: PanelContext) -> bool:
        """Whether this viewer may add any email address to the staff, not
        only the people they may pick."""
        return can(cast("User", ctx.request.user), ADD_STAFF_MEMBER, _organisation(ctx))

    def _grantable(self, ctx: PanelContext) -> list[GrantableRole]:
        return grantable_roles_for(ctx.request)

    def _dialog_title(self, ctx: PanelContext, user: User | None = None) -> str:
        return "Add a staff member"

    def _email_context(
        self, ctx: PanelContext, form: StaffEmailForm
    ) -> dict[str, object]:
        return {
            "step": "email",
            "dialog_title": self._dialog_title(ctx),
            "form": form,
            "field_error_count": field_error_count(form),
            "action_url": self.get_action_url(ctx),
            "search_url": self.get_action_url(ctx),
            "listbox_id": SEARCH_LISTBOX_ID,
            "searches_pickable_only": not self._may_add_anyone(ctx),
            "results": [],
            "needs_term": True,
            "term": "",
            "refresh_name": REFRESH_SUBMIT_NAME,
        }

    def _email_step(
        self, ctx: PanelContext, form: StaffEmailForm, status: int = 200
    ) -> HttpResponse:
        return render(
            ctx.request,
            self.template_name,
            self._email_context(ctx, form),
            status=status,
        )

    def _search_context(self, ctx: PanelContext, term: str) -> dict[str, object]:
        """The matches for the typed term: up to ``SEARCH_RESULT_LIMIT`` of
        the people this viewer may pick."""
        context: dict[str, object] = {
            "step": "search",
            "term": term,
            "listbox_id": SEARCH_LISTBOX_ID,
            "searches_pickable_only": not self._may_add_anyone(ctx),
            "needs_term": len(term) < MIN_TERM_LENGTH,
            "results": [],
            "truncated": False,
        }
        if context["needs_term"]:
            return context
        fetched = list(
            pickable_staff(cast("User", ctx.request.user), _organisation(ctx)).filter(
                term_condition(term, include_email=True)
            )[: self.SEARCH_RESULT_LIMIT + 1]
        )
        context["results"] = [
            {
                "pk": user.pk,
                "display_name": user.display_name,
                "email": user.email,
                "email_below_name": email_below_name(user),
            }
            for user in fetched[: self.SEARCH_RESULT_LIMIT]
        ]
        context["truncated"] = len(fetched) > self.SEARCH_RESULT_LIMIT
        return context

    def _refresh_context(self, ctx: PanelContext) -> dict[str, object]:
        """The email step with the matches for the posted `q` listed and the
        typed text kept. Nothing is looked up or written."""
        term = ctx.request.POST.get("q", "").strip()
        form = StaffEmailForm(initial={"email": term})
        return {
            **self._email_context(ctx, form),
            **self._search_context(ctx, term),
            "step": "email",
        }

    def get_context_data(self, ctx: PanelContext) -> dict[str, object]:
        request = ctx.request
        if request.method != "POST":
            if "q" in request.GET:
                return self._search_context(ctx, request.GET["q"].strip())
            return self._email_context(ctx, StaffEmailForm())
        if REFRESH_SUBMIT_NAME in request.POST:
            return self._refresh_context(ctx)
        try:
            return super().get_context_data(ctx)
        except UnusablePersonError:
            return self._email_context(ctx, StaffEmailForm())

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        try:
            self._person(ctx)
        except UnusablePersonError as unusable:
            return unusable.response
        return self._dispatch_step(ctx)

    def _other_site_response(self, ctx: PanelContext, email: str) -> HttpResponse:
        form = StaffEmailForm({"email": email})
        form.is_valid()
        form.add_error("email", ValidationError(OTHER_SITE_MESSAGE, code="other_site"))
        return self._email_step(ctx, form, status=422)

    def _match(self, ctx: PanelContext, email: str) -> User | HttpResponse | None:
        """The account for `email`, None when there is none yet, or the
        response that says why the address cannot be used. Someone who may
        add staff looks up any address; anyone else matches only the people
        they may pick, with one message for every miss so the answer never
        reveals whether an account exists."""
        organisation = _organisation(ctx)
        actor = cast("User", ctx.request.user)
        if not self._may_add_anyone(ctx):
            user = (
                pickable_staff(actor, organisation).filter(email__iexact=email).first()
            )
            if user is None:
                return _refused(ctx, REFUSAL_MESSAGES[RefusalReason.NOT_VISIBLE])
            return user
        try:
            user = lookup_user(organisation.site, email)
        except EmailInUseOnAnotherSite:
            return self._other_site_response(ctx, email)
        return user

    @staticmethod
    def _posted_email(ctx: PanelContext) -> str:
        """The address the dialog carries. The hidden `email` is filled by
        script as the person types in `q`; without script it stays empty on
        the lookup and the typed address is in `q`."""
        post = ctx.request.POST
        return (post.get("email") or post.get("q", "")).strip()

    def _person(self, ctx: PanelContext) -> User:
        """The matched account, or an unsaved one for an address with no
        account yet, carrying the posted names. Raises UnusablePersonError
        with the response for an address that is not valid or not the
        viewer's to use."""
        email = self._posted_email(ctx)
        email_form = StaffEmailForm({"email": email})
        if not email_form.is_valid():
            raise UnusablePersonError(self._email_step(ctx, email_form, status=422))
        matched = self._match(ctx, email_form.cleaned_data["email"])
        if isinstance(matched, HttpResponse):
            raise UnusablePersonError(matched)
        if matched is not None:
            return matched
        names = StaffNamesForm(ctx.request.POST)
        names.is_valid()
        return User(
            site=_organisation(ctx).site,
            email=email_form.cleaned_data["email"],
            first_name=names.cleaned_data.get("first_name", ""),
            last_name=names.cleaned_data.get("last_name", ""),
        )

    def _account_context(self, ctx: PanelContext, user: User) -> dict[str, object]:
        return {
            "email": user.email,
            "account_secondary": email_below_name(user),
            "new_account": user._state.adding,
            "names_form": StaffNamesForm(ctx.request.POST),
        }

    def _input_error(
        self, ctx: PanelContext, user: User, changeable: Changeable
    ) -> str:
        if user._state.adding and not StaffNamesForm(ctx.request.POST).is_valid():
            return NAME_TOO_LONG_MESSAGE.format(length=STAFF_NAME_MAX_LENGTH)
        return ""

    def _has_staff_row(self, ctx: PanelContext, user: User) -> bool:
        return (
            not user._state.adding
            and StaffMember.objects.filter(
                organisation=_organisation(ctx), user=user
            ).exists()
        )

    def _joins_staff(self, ctx: PanelContext, user: User) -> bool:
        """Whether the person has no StaffMember row and holds no staff role
        here, so a save with nothing ticked adds them to the staff."""
        return (
            not self.cohort_limited
            and not self._has_staff_row(ctx, user)
            and (
                user._state.adding
                or not has_staff_assignments(user, _organisation(ctx))
            )
        )

    def _empty_changes_step(
        self,
        ctx: PanelContext,
        user: User,
        changeable: Changeable,
        held: HeldRoles,
        screen: RoleScreen,
        changes: ReviewedChanges,
    ) -> dict[str, object]:
        """Someone who holds roles but has no StaffMember row is listed as
        inactive, and adding them again with nothing ticked would switch those
        roles on without naming them, so it is refused as inactive."""
        if (
            not self.cohort_limited
            and not self._has_staff_row(ctx, user)
            and not self._joins_staff(ctx, user)
        ):
            return self._screen_step(
                ctx,
                user,
                changeable,
                held,
                screen,
                REFUSAL_MESSAGES[RefusalReason.INACTIVE_STAFF_MEMBER].format(
                    name=user.display_name
                ),
            )
        return super()._empty_changes_step(ctx, user, changeable, held, screen, changes)

    def _save(self, ctx: PanelContext) -> HttpResponse:
        try:
            return super()._save(ctx)
        except EmailInUseOnAnotherSite:
            # Another site can take the address after this request matched it.
            return self._other_site_response(ctx, self._posted_email(ctx))

    def _apply(self, ctx: PanelContext, user: User, changes: ReviewedChanges) -> User:
        """Creates the account when there is none, writes the changes in the
        same transaction and sends the setup email for a new account. With
        no role changes it adds the person to the staff with no roles."""
        organisation = _organisation(ctx)
        grantor = cast("User", ctx.request.user)
        with transaction.atomic():
            saved, created = match_or_create_user(
                organisation.site, user.email, user.first_name, user.last_name
            )
            if changes.is_empty():
                add_staff_member(grantor, saved, organisation)
            else:
                apply_reviewed_changes(
                    grantor, saved, organisation, changes, ctx.reason
                )
            if created:
                send_account_setup_email(saved, organisation.name)
        return saved


class AddStaffMemberToCohortAction(CohortLimitedRolesMixin, AddStaffMemberAction):
    """Add a staff member on a cohort's page, with the cohort fixed and a role
    on it required. It renders in the Settings tab's Staff panel header,
    beside the heading."""

    capability = ASSIGN_COHORT_VIEWER

    def permission_object(self, ctx: PanelContext) -> Model | None:
        return ctx.instance

    def is_offered(self, ctx: PanelContext) -> bool:
        # Someone who may add anyone needs nobody to pick from: they can type
        # an email address.
        return (
            self._may_add_anyone(ctx)
            or pickable_staff(
                cast("User", ctx.request.user), _organisation(ctx)
            ).exists()
        )

    def _grantable(self, ctx: PanelContext) -> list[GrantableRole]:
        cohort = cast(Cohort, ctx.instance)
        return [
            grantable
            for grantable in grantable_roles_for(ctx.request)
            if grantable.cohorts is not None and cohort in grantable.cohorts
        ]

    def _dialog_title(self, ctx: PanelContext, user: User | None = None) -> str:
        return f"Add a staff member to {cast(Cohort, ctx.instance)}"

    def _input_error(
        self, ctx: PanelContext, user: User, changeable: Changeable
    ) -> str:
        cohort = cast(Cohort, ctx.instance)
        if ctx.request.POST.get(f"cohort_role_{cohort.pk}") not in COHORT_ROLES:
            return CHOOSE_ROLE_MESSAGE.format(cohort=_cohort_label(cohort))
        return super()._input_error(ctx, user, changeable)

    def _cohort_rows(
        self,
        ctx: PanelContext,
        changeable: Changeable,
        screen: RoleScreen,
        shown: dict[Cohort, set[str]],
    ) -> list[dict[str, object]]:
        """The cohort's row, with no role chosen when the person holds none
        there yet."""
        cohort = cast(Cohort, ctx.instance)
        rows = super()._cohort_rows(ctx, changeable, screen, shown)
        if rows:
            return rows
        return [
            {
                "pk": str(cohort.pk),
                "name": _cohort_label(cohort),
                "role": "",
                "role_name": "",
                "read_only": False,
            }
        ]


class CohortRoleAction(StaffRowMixin, ModalPanelAction):
    """An action on one person's roles on this cohort, named by the `user`
    parameter. The assignments are re-read on every request; a person with
    none here is a 404 that the action route answers with its unavailable
    fragment."""

    variant = "secondary"
    renders_in_footer = False

    def permission_object(self, ctx: PanelContext) -> Model | None:
        return ctx.instance

    def has_permission(self, ctx: PanelContext) -> bool:
        return ctx.instance is not None and bool(self._grantable(ctx))

    def _grantable(self, ctx: PanelContext) -> set[str]:
        return roles_grantable_on(ctx.request, cast(Cohort, ctx.instance))

    def _assignments(self, ctx: PanelContext) -> list[ObjectRoleAssignment]:
        """Every cohort role the person holds on this cohort, active only."""
        assignments = list(
            _active_role_assignments(Cohort, frozenset(COHORT_ROLES)).filter(
                user=self._staff_member(ctx),
                object_id=str(cast(Cohort, ctx.instance).pk),
            )
        )
        if not assignments:
            raise Http404("No cohort role held")
        return assignments


def _role_rank(role: str) -> int:
    """Cohort admin before Cohort viewer, as the roles are read everywhere else."""
    return 0 if role == "cohort_admin" else 1


class RemoveStaffFromCohortAction(EducatorReasonMixin, CohortRoleAction):
    """Takes every cohort role off a staff member on this cohort alone."""

    label = "Remove from cohort"
    action_name = "remove_staff_from_cohort"
    template_name = (
        "educator_interface/modal/remove_staff_from_cohort_confirmation.html"
    )

    def get_context_data(self, ctx: PanelContext) -> dict[str, object]:
        assignments = self._assignments(ctx)
        cohort = cast(Cohort, ctx.instance)
        roles = get_role_config(cohort.site.name)
        held = {assignment.role for assignment in assignments}
        context = super().get_context_data(ctx)
        context.update(
            {
                "staff_member": self._staff_member(ctx),
                "role_display_names": join_prose(
                    [roles[role].display_name for role in sorted(held, key=_role_rank)]
                ),
                "cohort": cohort,
                "confirm_url": self.get_action_url(ctx),
            }
        )
        return context

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        assignments = self._assignments(ctx)
        if not {assignment.role for assignment in assignments} <= self._grantable(ctx):
            return denied_response(ctx, self)
        user = self._staff_member(ctx)
        try:
            with transaction.atomic():
                for assignment in assignments:
                    deactivate_role(
                        cast("User", ctx.request.user),
                        user,
                        assignment.role,
                        cast(Cohort, ctx.instance),
                        reason=ctx.reason,
                    )
        except RoleChangeRefused as refused:
            return role_refusal_response(ctx, self, refused, user.display_name)
        return staff_member_changed_response(user, ctx)


class StaffMemberStateAction(StaffRowMixin, ConfirmAction):
    """Flips one staff member's StaffMember row, named by the `user`
    parameter, after confirmation. Renders per row, never in the header."""

    renders_in_footer = False
    capability = CHANGE_STAFF_MEMBER

    def permission_object(self, ctx: PanelContext) -> Model | None:
        return _organisation(ctx)

    def _row(self, user: User, organisation: Organisation) -> StaffMember | None:
        return StaffMember.objects.filter(user=user, organisation=organisation).first()


class DeactivateStaffMemberAction(EducatorReasonMixin, StaffMemberStateAction):
    label = "Deactivate staff member"
    action_name = "deactivate"
    confirm_label = "Deactivate"
    loading_text = "Deactivating…"
    template_name = "educator_interface/modal/deactivate_staff_member_confirmation.html"

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        organisation = _organisation(ctx)
        user = self._staff_member(ctx)
        return {
            "staff_member": user,
            "organisation": organisation,
            "last_organisation_admin": is_last_organisation_admin(organisation, user),
            "grantor_is_site_level": is_site_level_admin(
                cast("User", ctx.request.user), organisation.site
            ),
        }

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        organisation = _organisation(ctx)
        user = self._staff_member(ctx)
        row = self._row(user, organisation)
        if row is None or not row.is_active:
            raise Http404("The staff member is already inactive")
        try:
            set_staff_member_active(
                cast("User", ctx.request.user),
                row,
                False,
                reason=ctx.reason,
            )
        except RoleChangeRefused as refused:
            return role_refusal_response(ctx, self, refused, user.display_name)
        return staff_member_changed_response(user, ctx)


class ReactivateStaffMemberAction(StaffMemberStateAction):
    label = "Reactivate staff member"
    action_name = "reactivate"
    confirm_label = "Reactivate"
    loading_text = "Reactivating…"
    template_name = "educator_interface/modal/reactivate_staff_member_confirmation.html"

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        user = self._staff_member(ctx)
        entries = current_role_entries(user, _organisation(ctx))
        return {
            "staff_member": user,
            "roles": join_prose(
                [f"{entry.display_name} on {entry.scope}" for entry in entries]
            ),
        }

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        organisation = _organisation(ctx)
        user = self._staff_member(ctx)
        row = self._row(user, organisation)
        if row is not None and row.is_active:
            raise Http404("The staff member is already active")
        try:
            with transaction.atomic():
                # A staff member with no row has no access, so the row is created
                # inactive and reactivated below rather than created active:
                # set_staff_member_active is the one path that checks
                # the actor's capability, locks the row and writes the entry,
                # and it only writes for a real change.
                row = row or ensure_staff_member(user, organisation, is_active=False)
                set_staff_member_active(cast("User", ctx.request.user), row, True)
        except RoleChangeRefused as refused:
            return role_refusal_response(ctx, self, refused, user.display_name)
        return staff_member_changed_response(user, ctx)
