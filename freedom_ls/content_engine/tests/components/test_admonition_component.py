"""Tests for the c-admonition component rendered through the markdown pipeline."""

from __future__ import annotations

import lxml.html
import pytest

from freedom_ls.content_engine.tests.components.helpers import render

pytestmark = pytest.mark.django_db


def test_task_items_in_a_checklist_render_as_disabled_checkboxes(
    mock_site_context: object,
) -> None:
    result = render(
        '<c-admonition type="checklist">\n'
        "- [ ] Back up your data\n"
        "- [x] Confirm the target environment\n"
        "</c-admonition>"
    )

    boxes = lxml.html.fromstring(result).xpath("//input[@type='checkbox']")
    assert [("disabled" in b.attrib, "checked" in b.attrib) for b in boxes] == [
        (True, False),
        (True, True),
    ]
    assert "[ ]" not in result
    assert "[x]" not in result
