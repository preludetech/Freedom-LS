"""How another app adds to an educator interface page: a panel on a stack, a row
action on a cohort's course-registration row, or an action on the learner course
page's Registration panel."""

from __future__ import annotations

from typing import NamedTuple

from panel_framework.actions import PanelAction
from panel_framework.panels import Panel

from django.core.exceptions import ImproperlyConfigured

__all__ = [
    "COHORT_REGISTRATION_ROW_ACTIONS",
    "LEARNER_COURSE_REGISTRATION_ACTIONS",
    "RowTrigger",
    "contribute_panel",
    "contributed_row_triggers",
]

#: Actions other apps add to course registrations. Each action carries its own
#: permission check and row lookup; the host instantiates one per request.
COHORT_REGISTRATION_ROW_ACTIONS: list[type[PanelAction]] = []
#: Footer actions of the learner course page's Registration panel, also offered in
#: its quick view. The page's instance, `ctx.instance`, is a CourseProgress.
LEARNER_COURSE_REGISTRATION_ACTIONS: list[type[PanelAction]] = []


class RowTrigger(NamedTuple):
    label: str
    url: str
    row_param: str


def contribute_panel(stack: type[Panel], name: str, panel: type[Panel]) -> None:
    """Add another app's panel to a host stack, after the stack's own panels.

    The name is the panel's URL segment, so it must never change once shipped. Call it
    from AppConfig.ready(), which runs before system checks read the stack's children.
    """
    if name in stack.children:
        raise ImproperlyConfigured(
            f"{stack.__name__} already has a panel called {name!r}."
        )
    stack.children[name] = panel


def contributed_row_triggers(
    available: list[PanelAction],
    contributed: list[type[PanelAction]],
    row_action_urls: dict[str, str],
) -> list[RowTrigger]:
    """One trigger per available action of the `contributed` classes. A cell
    template cannot look a URL up by a variable action name, so the panel hands
    it these instead of `row_action_urls`."""
    return [
        RowTrigger(action.label, row_action_urls[action.action_name], action.row_param)
        for action in available
        if isinstance(action, tuple(contributed))
        and action.row_param is not None
        and action.action_name in row_action_urls
    ]
