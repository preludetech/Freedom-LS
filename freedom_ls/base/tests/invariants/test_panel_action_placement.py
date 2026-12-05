"""Where FLS's own panel actions render.

A panel's add/create action (Add, Create, Register, Import, New) sits in the
panel header beside the heading, never in the footer under the list. The rule
is the framework's (`action_rules`); this module feeds it every action class
FLS defines.
"""

from __future__ import annotations

import importlib
import pkgutil

from panel_framework.actions import PanelAction
from panel_framework.testing import action_rules

import freedom_ls


def _fls_panel_actions() -> list[type[PanelAction]]:
    for module in pkgutil.walk_packages(freedom_ls.__path__, "freedom_ls."):
        parts = module.name.split(".")
        if "panels" in parts and "tests" not in parts:
            importlib.import_module(module.name)
    return [
        cls
        for cls in action_rules.subclasses_of(PanelAction)
        if cls.__module__.startswith("freedom_ls.")
    ]


def test_every_fls_add_action_renders_in_the_panel_header() -> None:
    actions = _fls_panel_actions()

    assert actions
    assert action_rules.add_actions_not_in_header(actions) == []
