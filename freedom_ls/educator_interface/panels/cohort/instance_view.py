"""The cohort page: its settings and overview stacks, tab set and instance view."""

from __future__ import annotations

from typing import cast

from panel_framework.actions import PanelAction
from panel_framework.panels import PanelStack, TabSet
from panel_framework.views import InstanceView, StatusBadge

from freedom_ls.educator_interface.events import COHORT_CHANGED
from freedom_ls.educator_interface.forms import CohortForm
from freedom_ls.educator_interface.panels.cohort.actions import (
    EditCohortAction,
    cohort_state_actions,
)
from freedom_ls.educator_interface.panels.cohort.data_table_panels import (
    CohortCoursesPanel,
    CohortHistoryPanel,
    CohortLearnersPanel,
)
from freedom_ls.educator_interface.panels.cohort.panels import (
    CohortCourseCompletionPanel,
    CohortDetailsPanel,
    CohortStaffPanel,
    CohortStatusPanel,
)
from freedom_ls.educator_interface.panels.cohort.report_panels import (
    CohortNeedsAttentionPanel,
    CohortReportStack,
)
from freedom_ls.educator_interface.panels.common.badges import inactive_badge
from freedom_ls.learner_management.models import Cohort

__all__ = [
    "CohortInstanceView",
    "CohortOverviewStack",
    "CohortSettingsStack",
    "CohortTabSet",
]


class CohortSettingsStack(PanelStack):
    """The cohort's Settings tab: one panel per job, so the staff and the
    cohort's status each have their own card."""

    title = "Settings"
    refresh_events = (COHORT_CHANGED,)
    children = {
        "staff": CohortStaffPanel,
        "status": CohortStatusPanel,
    }


class CohortOverviewStack(PanelStack):
    title = "Overview"
    refresh_events = (COHORT_CHANGED,)
    children = {
        "details": CohortDetailsPanel,
        "completion": CohortCourseCompletionPanel,
        "attention": CohortNeedsAttentionPanel,
    }


class CohortTabSet(TabSet):
    title = "Cohort sections"
    children = {
        "overview": CohortOverviewStack,
        "learners": CohortLearnersPanel,
        "courses": CohortCoursesPanel,
        "report": CohortReportStack,
        "settings": CohortSettingsStack,
        "history": CohortHistoryPanel,
    }


class CohortInstanceView(InstanceView):
    panel = CohortTabSet
    header_refresh_events = (COHORT_CHANGED,)

    def get_status_badge(self) -> StatusBadge | None:
        return inactive_badge(cast(Cohort, self.instance).is_active)

    def get_actions(self) -> list[PanelAction]:
        # The actions keep their instance-level URLs.
        return [self._edit_action(), *cohort_state_actions()]

    def get_title_actions(self) -> list[PanelAction]:
        return [self._edit_action()]

    def get_header_actions(self) -> list[PanelAction]:
        # The Settings tab draws the state actions' triggers.
        return []

    def _edit_action(self) -> EditCohortAction:
        # The instance already carries its own organisation, so the success
        # URL needs nothing from the request.
        cohort = cast(Cohort, self.instance)
        return EditCohortAction(
            form_class=CohortForm,
            form_title=f"Edit {cohort}",
            instance=cohort,
            success_events=(COHORT_CHANGED,),
        )
