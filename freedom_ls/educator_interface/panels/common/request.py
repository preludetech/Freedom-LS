"""The organisation-scoped request type and the section config every organisation section extends."""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast

from panel_framework.scoping import ScopeConfig
from panel_framework.views import SectionConfigBase

from django.db.models import Model
from django.http import HttpRequest

from freedom_ls.learner_management.capabilities import can
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_management.queries import (
    VIEW_COHORT,
    VIEW_ORGANISATION_STAFF,
    active_organisation_admins,
    can_on_any,
)
from freedom_ls.learner_management.role_assignment import GrantableRole
from freedom_ls.organisations.models import Organisation

__all__ = [
    "OrganisationScopedRequest",
    "OrganisationSectionConfig",
]


class OrganisationScopedRequest(HttpRequest):
    """Typing-only view of a request after the framework has resolved and
    authorised an organisation onto it.

    The framework sets `organisation` (the scope's `request_attr`),
    `panel_scope_name`, `panel_url_kwargs`, `panel_accessible_scopes`,
    `panel_scope_config` and `panel_url_name`; the scope it enforces is
    whatever a config lists in required_request_attrs. So this class exists
    purely so the educator modules can type-check the attribute access
    without a type: ignore. Never instantiated; only used with cast().
    """

    organisation: Organisation
    panel_scope_name: str
    panel_url_kwargs: dict[str, str]
    panel_accessible_scopes: Sequence[Organisation]
    panel_scope_config: ScopeConfig
    panel_url_name: str
    path_string: str
    panel_announcement: str
    panel_extra_oob: list[str]
    grantable_roles: list[GrantableRole]
    role_reach: dict[str, set[Cohort]]

    may_see_staff_roles: bool
    works_with_cohorts: bool
    capability_answers: dict[tuple[str, type[Model], object], bool]
    _sees_site_level_entries: bool


class OrganisationSectionConfig(SectionConfigBase):
    """Shared by every section scoped to the organisation interface() resolves."""

    required_request_attrs = ("organisation",)

    @classmethod
    def get_scope(cls, request: HttpRequest) -> Model | None:
        return cast(OrganisationScopedRequest, request).organisation

    @classmethod
    def has_capability(
        cls, request: HttpRequest, capability: str, scope: Model
    ) -> bool:
        # A page asks the same question of the same scope once per action and
        # tab, and each answer costs queries. A read cannot change a grant, so
        # it answers once; a write re-asks, as it may have changed one.
        if request.method not in ("GET", "HEAD"):
            return can(request.user, capability, scope)
        scoped = cast(OrganisationScopedRequest, request)
        answers = getattr(scoped, "capability_answers", None)
        if answers is None:
            answers = scoped.capability_answers = {}
        key = (capability, type(scope), scope.pk)
        if key not in answers:
            answers[key] = can(request.user, capability, scope)
        return answers[key]

    @classmethod
    def is_visible(cls, request: HttpRequest) -> bool:
        # A section that names no capability is for people who work with the
        # organisation's cohorts; a role that only sees the staff list stops at Staff.
        if cls.view_capability is None:
            return cls._works_with_cohorts(request)
        return super().is_visible(request)

    @staticmethod
    def _works_with_cohorts(request: HttpRequest) -> bool:
        """Whether the viewer holds view_cohort here, answered once per
        request because every section without a capability asks."""
        scoped = cast(OrganisationScopedRequest, request)
        cached = getattr(scoped, "works_with_cohorts", None)
        if cached is None:
            cached = can_on_any(scoped.user, scoped.organisation, VIEW_COHORT)
            scoped.works_with_cohorts = cached
        return cached

    @classmethod
    def get_denied_context(
        cls, request: HttpRequest, capability: str | None, scope: Model | None
    ) -> dict[str, str]:
        organisation = cast(OrganisationScopedRequest, request).organisation
        who = f"Ask an organisation admin of {organisation.name}."
        if can(request.user, VIEW_ORGANISATION_STAFF, organisation):
            names = [
                admin.display_name for admin in active_organisation_admins(organisation)
            ]
            if names:
                who = (
                    f"Ask an organisation admin of {organisation.name}: "
                    f"{', '.join(names)}."
                )
        return {"who_to_ask": who}
