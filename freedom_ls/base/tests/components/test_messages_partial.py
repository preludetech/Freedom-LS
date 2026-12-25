"""Tests for the `partials/messages.html` template.

Behavioural checks only — these intentionally do NOT assert on Tailwind
class names. They verify ARIA wiring, severity routing into the two live
regions, and the OOB attribute switching between full-page and HTMX modes.
"""

from __future__ import annotations

import re

import pytest

from django.contrib.messages import constants as message_constants
from django.contrib.messages.storage.base import Message
from django.template.loader import render_to_string
from django.utils.html import format_html

from freedom_ls.base.middleware import PERSISTENT_TAG


def _without_templates(html: str) -> str:
    """The rendered partial minus the empty cards page JS clones."""
    return re.sub(r"<template\b.*?</template>", "", html, flags=re.S)


def _make_messages() -> list[Message]:
    return [
        Message(level=message_constants.SUCCESS, message="Saved"),
        Message(level=message_constants.INFO, message="Heads up"),
        Message(level=message_constants.WARNING, message="Careful"),
        Message(level=message_constants.ERROR, message="Boom"),
        Message(level=message_constants.DEBUG, message="Debug detail"),
    ]


@pytest.mark.django_db
def test_full_page_toasts_sit_in_live_regions_routed_by_severity(
    mock_site_context: object,
) -> None:
    html = render_to_string("partials/messages.html", {"messages": _make_messages()})

    assert 'id="toast-container"' in html
    assert 'role="status"' in html
    assert 'role="alert"' in html
    assert 'aria-live="polite"' in html
    assert 'aria-live="assertive"' in html

    # The live region containers must not carry aria-atomic, only the toasts do
    # (Bootstrap pitfall).
    polite_region = re.search(r'<div id="toast-region-polite"[^>]*>', html)
    assertive_region = re.search(r'<div id="toast-region-assertive"[^>]*>', html)
    assert polite_region is not None
    assert assertive_region is not None
    assert "aria-atomic" not in polite_region.group(0)
    assert "aria-atomic" not in assertive_region.group(0)

    toasts = _without_templates(html)
    assert len(re.findall(r'id="toast-[0-9a-f]+"', toasts)) == 5
    assert toasts.count('aria-atomic="true"') == 5
    # The dismiss control is icon-only, so its label is its only name.
    buttons = re.findall(r"<button\b[^>]*>", toasts)
    assert len(buttons) == 5
    for button in buttons:
        assert re.search(r'aria-label="[^"]+"', button) is not None
    assert "data-toast-text" not in toasts
    assert "hx-swap-oob" not in html

    polite_match = re.search(
        r'id="toast-region-polite"[^>]*>(.*?)</div>\s*<div id="toast-region-assertive"',
        html,
        re.DOTALL,
    )
    assertive_match = re.search(
        r'id="toast-region-assertive"[^>]*>(.*?)</div>\s*</div>',
        html,
        re.DOTALL,
    )
    assert polite_match is not None
    assert assertive_match is not None
    polite = polite_match.group(1)
    assertive = assertive_match.group(1)

    assert "Saved" in polite
    assert "Heads up" in polite
    assert "Careful" in polite
    assert "Debug detail" in polite
    assert "Boom" not in polite

    assert "Boom" in assertive
    assert "Saved" not in assertive
    assert "Heads up" not in assertive


@pytest.mark.django_db
def test_oob_toasts_are_each_wrapped_in_a_carrier_appending_to_their_region(
    mock_site_context: object,
) -> None:
    html = render_to_string(
        "partials/messages.html", {"messages": _make_messages(), "oob": True}
    )

    assert 'id="toast-container"' not in html
    assert 'id="toast-region-polite"' not in html
    assert 'id="toast-region-assertive"' not in html
    assert "data-toast-template" not in html
    # Four polite (success, info, warning, debug) and one assertive (error).
    assert html.count('hx-swap-oob="beforeend:#toast-region-polite"') == 4
    assert html.count('hx-swap-oob="beforeend:#toast-region-assertive"') == 1

    ids = re.findall(r'id="(toast-[0-9a-f]+)"', html)
    assert len(ids) == 5
    assert len(set(ids)) == 5

    # With `beforeend:`, HTMX appends the carrier's children and drops the
    # carrier, so `hx-swap-oob` on the toast itself would lose the toast's own
    # element and every attribute on it.
    toast_elements = re.findall(r'<div\b[^>]*\bid="toast-[0-9a-f]+"[^>]*>', html)
    assert len(toast_elements) == 5
    for tag in toast_elements:
        assert "hx-swap-oob" not in tag

    carriers = re.findall(
        r'<div[^>]*\bhx-swap-oob="[^"]+"[^>]*>\s*(<div\b[^>]*>)',
        html,
    )
    assert len(carriers) == 5
    for first_child in carriers:
        assert re.search(r'\bid="toast-[0-9a-f]+"', first_child), (
            f"Carrier's first child is not a toast: {first_child}"
        )
        assert 'x-data="toast"' in first_child
        assert "data-severity=" in first_child
        assert 'aria-atomic="true"' in first_child


def _warning(text: str = "Careful", extra_tags: str = "") -> Message:
    return Message(message_constants.WARNING, text, extra_tags=extra_tags)


@pytest.mark.django_db
class TestPersistentAndLinkToasts:
    @pytest.mark.parametrize("oob", [False, True])
    def test_a_persistent_warning_carries_data_persistent(
        self, mock_site_context: object, oob: bool
    ) -> None:
        html = render_to_string(
            "partials/messages.html",
            {"messages": [_warning(extra_tags=PERSISTENT_TAG)], "oob": oob},
        )

        assert "data-persistent" in html

    @pytest.mark.parametrize("oob", [False, True])
    def test_an_untagged_warning_does_not(
        self, mock_site_context: object, oob: bool
    ) -> None:
        html = render_to_string(
            "partials/messages.html",
            {"messages": [_warning()], "oob": oob},
        )

        assert "data-persistent" not in html

    def test_a_format_html_message_renders_its_link(
        self, mock_site_context: object
    ) -> None:
        message = Message(
            message_constants.INFO,
            format_html('See <a href="{}">the course</a>', "/c/"),
        )

        html = render_to_string("partials/messages.html", {"messages": [message]})

        assert '<a href="/c/">the course</a>' in html

    def test_a_plain_string_message_renders_escaped(
        self, mock_site_context: object
    ) -> None:
        message = Message(
            message_constants.INFO, '<script>alert(1)</script> <a href="/x">x</a>'
        )

        html = render_to_string("partials/messages.html", {"messages": [message]})

        assert "<script>alert(1)</script>" not in html
        assert '<a href="/x">' not in html
        assert "&lt;script&gt;" in html


@pytest.mark.django_db
class TestBrowserRaisedToastTemplates:
    SEVERITY_REGIONS = {
        "debug": "polite",
        "info": "polite",
        "success": "polite",
        "warning": "polite",
        "error": "assertive",
    }

    def test_each_severity_has_an_empty_card_template_outside_both_regions(
        self, mock_site_context: object
    ) -> None:
        html = render_to_string("partials/messages.html", {"messages": []})

        container = html[html.index('id="toast-container"') :]
        polite_start = container.index('id="toast-region-polite"')
        assertive_start = container.index('id="toast-region-assertive"')
        for severity, region in self.SEVERITY_REGIONS.items():
            marker = f'data-toast-template="{severity}" data-region="{region}"'
            assert html.count(marker) == 1
            position = container.index(marker)
            # Templates follow both regions, so a live region never holds them.
            assert position > polite_start
            assert position > assertive_start
        assert "toastHost" in html
        assert "show-toast.window" in html

        templates = re.findall(
            r"<template data-toast-template.*?</template>", html, re.S
        )
        assert len(templates) == 5
        for template in templates:
            assert 'x-data="toast"' in template
            assert re.search(r"<p[^>]*data-toast-text[^>]*>\s*</p>", template)
