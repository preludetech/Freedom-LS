"""The panel template rules, applied to this app's templates and panel modules."""

from collections.abc import Callable
from pathlib import Path

import panel_framework
import pytest
from panel_framework.testing import template_rules

import freedom_ls.public_profiles as public_profiles

APP_ROOT = Path(public_profiles.__file__).resolve().parent
TEMPLATES_DIR = APP_ROOT / "templates"
PYTHON_FILES = sorted((APP_ROOT / "panels").glob("*.py"))
DIALOGS = tuple(sorted((TEMPLATES_DIR / "public_profiles" / "modal").glob("*.html")))
FRAMEWORK_TEMPLATES_DIR = Path(panel_framework.__file__).resolve().parent / "templates"
# The public page is not a panel page. Its record links take the brand's classes,
# which the panel rule for control links rejects, and a link inside a sentence
# takes no class, which the anchor rule rejects.
NON_PANEL_TEMPLATES = ("public_profiles/public_profile.html",)

RULES: dict[str, Callable[[], list[str]]] = {
    "safe-filter": lambda: template_rules.files_using_safe(TEMPLATES_DIR),
    "control-links": lambda: template_rules.hand_styled_control_links(
        TEMPLATES_DIR, NON_PANEL_TEMPLATES
    ),
    "tables": lambda: template_rules.hand_written_tables(TEMPLATES_DIR, ()),
    "anchors": lambda: template_rules.anchors_without_classes(
        TEMPLATES_DIR, NON_PANEL_TEMPLATES
    ),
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
    "dialog-button-groups": lambda: template_rules.dialogs_using_a_button_group(
        DIALOGS, "button-group"
    ),
    "dialog-parts": lambda: template_rules.dialogs_missing_a_part(
        DIALOGS, FRAMEWORK_TEMPLATES_DIR, ()
    ),
    "dialog-footer-in-body": lambda: (
        template_rules.dialogs_with_a_footer_inside_the_body(
            DIALOGS, FRAMEWORK_TEMPLATES_DIR
        )
    ),
    "dialog-padding": lambda: template_rules.dialogs_padding_their_own_body(
        DIALOGS, ()
    ),
    "dialog-footers": lambda: [
        problem
        for path in DIALOGS
        for problem in template_rules.dialog_footer_problems(path)
    ],
    "dialog-hand-written-parts": lambda: [
        offender
        for pattern in template_rules.forbidden_in_dialogs("button").values()
        for offender in template_rules.dialogs_matching(DIALOGS, pattern)
    ],
    "dialog-plain-post": lambda: template_rules.dialog_forms_that_cannot_post_plainly(
        DIALOGS
    ),
    "dialog-loading-text": lambda: template_rules.loading_texts_ending_in_three_dots(
        DIALOGS
    ),
    "dialog-disabled-elements": lambda: (
        template_rules.dialogs_disabling_more_than_their_submit_buttons(DIALOGS, ())
    ),
    "dialog-find-forms": lambda: template_rules.requesting_elements_inside_a_find_form(
        DIALOGS
    ),
}


@pytest.mark.parametrize("rule", sorted(RULES))
def test_the_app_keeps_the_panel_template_rule(rule: str) -> None:
    assert RULES[rule]() == []


def test_the_dialog_rules_have_a_dialog_to_read() -> None:
    assert DIALOGS
