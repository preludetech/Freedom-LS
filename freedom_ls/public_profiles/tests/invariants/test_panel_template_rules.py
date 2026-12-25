"""The panel template rules, applied to this app's templates and panel modules."""

from collections.abc import Callable
from pathlib import Path

import pytest
from panel_framework.testing import template_rules

import freedom_ls.public_profiles as public_profiles

APP_ROOT = Path(public_profiles.__file__).resolve().parent
TEMPLATES_DIR = APP_ROOT / "templates"
PYTHON_FILES = sorted((APP_ROOT / "panels").glob("*.py"))

RULES: dict[str, Callable[[], list[str]]] = {
    "safe-filter": lambda: template_rules.files_using_safe(TEMPLATES_DIR),
    "control-links": lambda: template_rules.hand_styled_control_links(
        TEMPLATES_DIR, ()
    ),
    "tables": lambda: template_rules.hand_written_tables(TEMPLATES_DIR, ()),
    "anchors": lambda: template_rules.anchors_without_classes(TEMPLATES_DIR, ()),
    "touch-heights": lambda: template_rules.hand_written_touch_heights(
        TEMPLATES_DIR, "button", "btn", "dropdown-menu"
    ),
    "button-sizes": lambda: template_rules.buttons_setting_their_own_size(
        TEMPLATES_DIR, ("button", "panel-button", "modal-trigger")
    ),
    "inline-forms": lambda: template_rules.inline_forms_outside_a_form_panel(
        TEMPLATES_DIR
    ),
    "chevrons": lambda: template_rules.expand_chevrons_that_do_not_turn(TEMPLATES_DIR),
    "alerts": lambda: template_rules.hand_drawn_alerts(TEMPLATES_DIR, frozenset()),
    "request-errors": lambda: template_rules.request_error_holders(
        TEMPLATES_DIR, frozenset()
    ),
    "modal-triggers": lambda: (
        template_rules.python_files_setting_the_modal_trigger_by_hand(PYTHON_FILES)
    ),
}


@pytest.mark.parametrize("rule", sorted(RULES))
def test_the_app_keeps_the_panel_template_rule(rule: str) -> None:
    assert RULES[rule]() == []
