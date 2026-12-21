"""The learner page's cohorts, registrations and history data table panels."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from typing import cast

from panel_framework.actions import PanelAction
from panel_framework.panels import DataTablePanel

from django.db.models import OuterRef, QuerySet, Subquery
from django.http import HttpRequest

from freedom_ls.audit_log.writer import subject_key
from freedom_ls.educator_interface.events import (
    COHORT_CHANGED,
    LEARNER_CHANGED,
)
from freedom_ls.educator_interface.panels.audit_log.data_table_panels import (
    HistoryPanel,
)
from freedom_ls.educator_interface.panels.cohort.data_tables import (
    LearnerCohortDataTable,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.learner.actions import (
    AddToCohortAction,
    MoveToCohortAction,
    RemoveFromCohortAction,
)
from freedom_ls.learner_management.models import (
    CohortMembership,
    Learner,
)
from freedom_ls.learner_management.queries import (
    DELETE_COHORTMEMBERSHIP,
    cohorts_visible_to,
)

__all__ = [
    "LearnerCohortsPanel",
    "LearnerHistoryPanel",
]


class LearnerCohortsPanel(DataTablePanel):
    title = "Cohorts"
    data_table = LearnerCohortDataTable
    table_key = "cohorts"
    refresh_events = (LEARNER_CHANGED, COHORT_CHANGED)

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        joined_at = Subquery(
            CohortMembership.objects.filter(
                cohort=OuterRef("pk"), learner=self.instance
            ).values("created_at")[:1]
        )
        queryset: QuerySet = (
            super()
            .get_queryset(request)
            .filter(cohortmembership__learner=self.instance)
        )
        annotated: QuerySet = queryset.annotate(joined_at=joined_at)
        return annotated

    def get_actions(self) -> list[PanelAction]:
        # Add to cohort sits in the panel header, above the cohorts it
        # changes; the row actions
        # render per row through row_action_urls.
        return [AddToCohortAction(), RemoveFromCohortAction(), MoveToCohortAction()]

    def get_context_data(self) -> dict[str, object]:
        request = cast(OrganisationScopedRequest, self.request)
        context = super().get_context_data()
        # A grant on only some of the learner's cohorts shows Remove on
        # those rows alone, and an inactive cohort offers nothing.
        context["membership_param"] = "cohort"
        context["membership_row_ids"] = set(
            cohorts_visible_to(
                request.user,
                request.organisation,
                capability=DELETE_COHORTMEMBERSHIP,
            )
            .filter(is_active=True)
            .values_list("pk", flat=True)
        )
        return context


@dataclass(frozen=True)
class HistoryScope:
    """Which of a learner's History entries the viewer reads.

    An organisation-wide reader reads them all. Anyone else reads only the
    entries that also name a cohort where they may read the audit log.
    """

    organisation_wide: bool
    cohort_keys: tuple[str, ...] = ()


class LearnerHistoryPanel(HistoryPanel):
    model = Learner
    export_scope = "learner"
    refresh_events = (LEARNER_CHANGED,)
    empty_message = (
        "No history for this learner yet. Actions such as moving or "
        "deactivating them are recorded here."
    )

    def has_permission(self, request: HttpRequest) -> bool:
        """A learner's History opens for whoever may read the organisation's
        audit log, and for a cohort admin of a cohort the learner belongs to,
        whose grant reaches the learner through the cohort membership. The
        second reads only the entries about their own cohorts."""
        learner = cast(Learner, self.instance)
        return self.ctx.config.has_capability(
            request, self.capability, learner.organisation
        ) or self.ctx.config.has_capability(request, self.capability, learner)

    def get_context_data(self) -> dict[str, object]:
        context = super().get_context_data()
        context[
            "history_filtered_to_cohorts"
        ] = not self.history_scope.organisation_wide
        return context

    @cached_property
    def history_scope(self) -> HistoryScope:
        # Read by the queryset and the export, so the permission and cohort
        # lookups run once per request.
        request = self.ctx.request
        organisation = cast(Learner, self.instance).organisation
        if self.ctx.config.has_capability(request, self.capability, organisation):
            return HistoryScope(organisation_wide=True)
        cohorts = cohorts_visible_to(
            request.user, organisation, capability=self.capability
        )
        return HistoryScope(
            organisation_wide=False,
            cohort_keys=tuple(subject_key(cohort) for cohort in cohorts),
        )

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        rows = super().get_queryset(request)
        scope = self.history_scope
        if scope.organisation_wide:
            return rows
        return rows.filter(subjects__overlap=list(scope.cohort_keys))

    @property
    def scope_label(self) -> str:
        return cast(Learner, self.instance).user.display_name
