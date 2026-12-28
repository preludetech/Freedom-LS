"""The panel framework's callout rules, run over every FLS app's templates."""

from __future__ import annotations

from pathlib import Path

from panel_framework.testing import template_rules

import freedom_ls

# Block callouts draw a box, so they do not sit inside a table row or a field.
BLOCK_CALLOUTS = ("panel-callout", "panel-callout-form", "panel-callout-page")

TEMPLATE_ROOTS = sorted(
    root
    for package in freedom_ls.__path__
    for root in Path(package).glob("*/templates")
)


def test_no_block_callout_sits_in_a_row_or_a_field() -> None:
    offenders = [
        f"{root.parent.name}: {offender}"
        for root in TEMPLATE_ROOTS
        for offender in template_rules.block_callouts_in_rows_or_fields(
            root, BLOCK_CALLOUTS
        )
    ]

    assert offenders == [], (
        "a message in a table cell, row, list or field is <c-panel-callout-text>"
    )


def test_no_template_writes_its_own_request_error_holder() -> None:
    offenders = [
        f"{root.parent.name}: {offender}"
        for root in TEMPLATE_ROOTS
        for offender in template_rules.request_error_holders(root, frozenset())
    ]

    assert offenders == [], (
        "a failed request shows in panel_framework/partials/request_error.html: "
        "include it, never write a [data-request-error] element"
    )
