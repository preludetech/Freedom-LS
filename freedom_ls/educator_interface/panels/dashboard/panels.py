"""The dashboard's figures, their gather and the lazy panel that renders them."""

from __future__ import annotations

import dataclasses
import statistics
from collections import defaultdict
from datetime import datetime
from functools import cached_property
from typing import cast
from uuid import UUID

from panel_framework.actions import PanelAction
from panel_framework.lazy_panels import LazyBodyPanel
from panel_framework.panels import entry_count_text
from panel_framework.tables import list_page_links
from panel_framework.views import StatusBadge

from django.core.paginator import Page, Paginator
from django.db.models import Count, Prefetch, QuerySet

from freedom_ls.educator_interface.avatars import learner_avatars
from freedom_ls.educator_interface.panels.cohort.config import CreateCohortAction
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.learner_management.capabilities import can
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
)
from freedom_ls.learner_management.queries import (
    cohort_learner_count,
    cohorts_visible_to,
    courses_visible_to,
)
from freedom_ls.reports.config import config as reports_config
from freedom_ls.reports.report_data import (
    ATTENTION_LIST_MAX,
    AtRiskFlag,
    CohortProgressData,
    over_limit_message,
)
from freedom_ls.reports.screen_cache import cached_cohort_progress_many

#: The query parameter that carries the Needs attention list's page number.
ATTENTION_PAGE_PARAM = "attention-page"

__all__ = [
    "ATTENTION_PAGE_PARAM",
    "CohortFlags",
    "CohortGather",
    "CohortProgressRow",
    "DashboardPanel",
    "ExcludedCohort",
    "FlaggedLearnerRow",
    "GatheredFigures",
    "InlineFigures",
    "_average_progress",
    "_cohort_rows",
    "_flagged_learner_rows",
    "_gather_visible",
    "gathered_figures",
    "inline_figures",
    "visible_active_cohorts",
]


@dataclasses.dataclass(frozen=True)
class InlineFigures:
    """The two dashboard tiles that need no gather."""

    learner_count: int
    cohort_count: int


@dataclasses.dataclass(frozen=True)
class CohortFlags:
    """One cohort's view of a flagged learner."""

    cohort: Cohort
    completion_percentage: int
    has_any_progress: bool
    flags: list[AtRiskFlag]


@dataclasses.dataclass(frozen=True)
class FlaggedLearnerRow:
    """A learner flagged in at least one visible cohort, with each cohort's detail."""

    learner_id: UUID
    full_name: str
    sort_key: tuple[str, str]
    lowest_completion: int
    cohorts: list[CohortFlags]


@dataclasses.dataclass(frozen=True)
class CohortProgressRow:
    cohort: Cohort
    mean_completion: int | None
    learner_count: int
    # None for a cohort over the report size limit, which has no gather.
    flagged_count: int | None
    # Shown in the progress bar's place for a cohort over the report size limit.
    over_limit_badge: StatusBadge | None = None


@dataclasses.dataclass(frozen=True)
class ExcludedCohort:
    """A visible cohort over the report size limit, left out of the gathered figures."""

    cohort: Cohort
    learner_count: int

    @property
    def message(self) -> str:
        return over_limit_message(
            self.cohort.name, self.learner_count, reports_config.REPORTS_MAX_LEARNERS
        )


@dataclasses.dataclass(frozen=True)
class GatheredFigures:
    average_progress: int | None
    # Distinct flagged learners, across every page.
    attention_count: int
    # One page of the flagged learners, ATTENTION_LIST_MAX to a page, lowest
    # completion first.
    attention_page: Page[FlaggedLearnerRow]
    cohort_rows: list[CohortProgressRow]
    excluded: list[ExcludedCohort]
    # The oldest gather behind the figures; None when no cohort was gathered.
    figures_as_of: datetime | None


type CohortGather = tuple[Cohort, CohortProgressData]


def visible_active_cohorts(request: OrganisationScopedRequest) -> QuerySet[Cohort]:
    """The active cohorts the user may see, which scope every dashboard figure.

    Each cohort's active course registrations come along, so an attention row
    can name the courses a flagged cohort is registered for without a query
    per row.
    """
    return (
        cohorts_visible_to(request.user, request.organisation)
        .filter(is_active=True)
        .prefetch_related(
            Prefetch(
                "course_registrations",
                queryset=CohortCourseRegistration.objects.filter(is_active=True)
                .select_related("course")
                .prefetch_related("course__organisations"),
            )
        )
        .order_by("name")
    )


def inline_figures(cohorts: list[Cohort]) -> InlineFigures:
    learners = CohortMembership.objects.filter(
        cohort__in=cohorts, learner__is_active=True
    ).aggregate(n=Count("learner_id", distinct=True))["n"]
    return InlineFigures(learner_count=learners, cohort_count=len(cohorts))


def _gather_visible(
    cohorts: list[Cohort],
) -> tuple[list[CohortGather], list[ExcludedCohort]]:
    gathers = cached_cohort_progress_many(cohorts)
    return (
        [
            (cohort, gathers.gathered[cohort.pk])
            for cohort in cohorts
            if cohort.pk in gathers.gathered
        ],
        [
            ExcludedCohort(cohort, cohort_learner_count(cohort))
            for cohort in cohorts
            if cohort.pk in gathers.refused
        ],
    )


def _average_progress(gathers: list[CohortGather]) -> int | None:
    """Each learner once, at the mean of their completion across the cohorts gathered."""
    completions: dict[UUID, list[int]] = defaultdict(list)
    for _cohort, data in gathers:
        for learner in data.learners:
            completions[learner.learner_id].append(learner.completion_percentage)
    if not completions:
        return None
    return round(
        statistics.fmean(statistics.fmean(values) for values in completions.values())
    )


def _flagged_learner_rows(gathers: list[CohortGather]) -> list[FlaggedLearnerRow]:
    by_learner: dict[UUID, FlaggedLearnerRow] = {}
    for cohort, data in gathers:
        for learner in data.learners:
            if not learner.flags:
                continue
            entry = CohortFlags(
                cohort,
                learner.completion_percentage,
                learner.has_any_progress,
                learner.flags,
            )
            row = by_learner.get(learner.learner_id)
            by_learner[learner.learner_id] = (
                FlaggedLearnerRow(
                    learner.learner_id,
                    learner.full_name,
                    learner.sort_key,
                    learner.completion_percentage,
                    [entry],
                )
                if row is None
                else dataclasses.replace(
                    row,
                    lowest_completion=min(
                        row.lowest_completion, learner.completion_percentage
                    ),
                    cohorts=[*row.cohorts, entry],
                )
            )
    return sorted(
        by_learner.values(), key=lambda row: (row.lowest_completion, row.sort_key)
    )


def _over_limit_badge() -> StatusBadge:
    limit = reports_config.REPORTS_MAX_LEARNERS
    return StatusBadge(tone="warning", label=f"Over the {limit} learner limit")


def _cohort_rows(
    gathers: list[CohortGather], excluded: list[ExcludedCohort]
) -> list[CohortProgressRow]:
    rows = [
        CohortProgressRow(
            cohort,
            data.mean_completion,
            data.cohort_size,
            sum(1 for learner in data.learners if learner.flags),
        )
        for cohort, data in gathers
    ]
    # A cohort over the report size limit is a row like the rest, with a
    # warning where its progress bar would be.
    rows.extend(
        CohortProgressRow(
            entry.cohort, None, entry.learner_count, None, _over_limit_badge()
        )
        for entry in excluded
    )
    # A cohort with no mean, empty or over the limit, sorts after every
    # cohort that has one.
    return sorted(
        rows,
        key=lambda row: (
            row.mean_completion is None,
            row.mean_completion or 0,
            row.cohort.name,
        ),
    )


def gathered_figures(
    cohorts: list[Cohort], attention_page: str | None = None
) -> GatheredFigures:
    """The dashboard figures that need each cohort's progress gather.

    `attention_page` is the raw page number of the Needs attention list; an
    absent or bad one gives the first page, one past the end the last.
    """
    gathers, excluded = _gather_visible(cohorts)
    flagged = _flagged_learner_rows(gathers)
    return GatheredFigures(
        average_progress=_average_progress(gathers),
        attention_count=len(flagged),
        attention_page=Paginator(flagged, ATTENTION_LIST_MAX).get_page(attention_page),
        cohort_rows=_cohort_rows(gathers, excluded),
        excluded=excluded,
        figures_as_of=min(
            (data.generated_at for _cohort, data in gathers), default=None
        ),
    )


class DashboardCreateCohortAction(CreateCohortAction):
    """Create cohort, without "Add and add another": adding another would
    leave "no cohorts" showing behind the dialog."""

    submit_buttons = [{"label": "Add", "variant": "primary", "loading_text": "Adding…"}]


class DashboardPanel(LazyBodyPanel):
    """The organisation dashboard: the inline tiles at once, the gathered figures lazily."""

    title = "Reporting"
    load_label = "Load the figures"
    template_name = "educator_interface/panels/dashboard.html"
    region_template_name = "educator_interface/panels/dashboard_region.html"
    skeleton_shape = "row"

    @cached_property
    def visible_cohorts(self) -> list[Cohort]:
        # Evaluated once per request: the empty check, the inline tiles and the
        # gathered figures all read the same list.
        return list(
            visible_active_cohorts(cast("OrganisationScopedRequest", self.request))
        )

    def get_actions(self) -> list[PanelAction]:
        return [DashboardCreateCohortAction()]

    def get_context_data(self) -> dict[str, object]:
        request = cast("OrganisationScopedRequest", self.request)
        cohorts = self.visible_cohorts
        context = super().get_context_data()
        context.update(
            cohorts=cohorts,
            inline=inline_figures(cohorts),
            # Chooses the empty state's message. Whether Create cohort shows
            # is the action's own permission check.
            is_organisation_admin=can(
                request.user,
                "freedom_ls_learner_management.change_cohort",
                request.organisation,
            ),
        )
        return context

    def get_loaded_context(self) -> dict[str, object]:
        request = cast("OrganisationScopedRequest", self.request)
        figures = gathered_figures(
            self.visible_cohorts, request.GET.get(ATTENTION_PAGE_PARAM)
        )
        attention_rows = list(figures.attention_page)
        course_ids = {
            registration.course_id
            for row in attention_rows
            for entry in row.cohorts
            for registration in entry.cohort.course_registrations.all()
        }
        return {
            "figures": figures,
            # The course page 404s for a course outside this set, so a name
            # outside it stays plain text.
            "visible_course_ids": set(
                courses_visible_to(request.user, request.organisation)
                .filter(pk__in=course_ids)
                .values_list("pk", flat=True)
            ),
            "avatars": learner_avatars(row.learner_id for row in attention_rows),
            "attention_entry_count": entry_count_text(
                figures.attention_page, "learner flagged", "learners flagged"
            ),
            "attention_pagination": list_page_links(
                figures.attention_page, ATTENTION_PAGE_PARAM
            ),
        }
