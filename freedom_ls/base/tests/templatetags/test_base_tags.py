"""The message filters that tell a callout message from a toast and split its title."""

from __future__ import annotations

import pytest

from django.contrib.messages import constants as message_constants
from django.contrib.messages.storage.base import Message

from freedom_ls.base.middleware import AUTO_EXIT_TAG, LOCKED_ITEM_TAG
from freedom_ls.base.templatetags.base_tags import (
    callout_body,
    callout_title,
    is_callout_message,
    toast_style,
)


def _message(text: str, extra_tags: str = "") -> Message:
    return Message(message_constants.WARNING, text, extra_tags=extra_tags)


def test_callout_title_is_the_text_before_the_first_newline() -> None:
    assert callout_title(_message("Quiz is locked.\nFinish the rest.")) == (
        "Quiz is locked."
    )


def test_callout_title_is_empty_when_there_is_no_newline() -> None:
    assert callout_title(_message("Just one line")) == ""


def test_callout_body_is_the_text_after_the_first_newline() -> None:
    assert callout_body(_message("Quiz is locked.\nFinish the rest.")) == (
        "Finish the rest."
    )


def test_callout_body_is_the_whole_message_when_there_is_no_newline() -> None:
    assert callout_body(_message("Just one line")) == "Just one line"


@pytest.mark.parametrize(
    ("extra_tags", "expected"),
    [(LOCKED_ITEM_TAG, True), (AUTO_EXIT_TAG, True), ("", False)],
)
def test_is_callout_message_is_true_only_for_callout_tags(
    extra_tags: str, expected: bool
) -> None:
    message = Message(message_constants.INFO, "text", extra_tags=extra_tags)

    assert is_callout_message(message) is expected


@pytest.mark.parametrize(
    ("level", "region", "icon_class", "icon"),
    [
        (message_constants.ERROR, "assertive", "text-error", "error"),
        (message_constants.WARNING, "polite", "text-warning", "warning"),
        (message_constants.SUCCESS, "polite", "text-success", "success"),
        (message_constants.DEBUG, "polite", "text-muted", "info"),
        (message_constants.INFO, "polite", "text-primary", "info"),
    ],
)
def test_toast_style_for_each_severity(
    level: int, region: str, icon_class: str, icon: str
) -> None:
    style = toast_style(Message(level, "Text"))

    assert (style.region, style.icon_class, style.icon) == (region, icon_class, icon)


def test_toast_style_of_a_severity_name_matches_that_of_a_message() -> None:
    assert toast_style("error") == toast_style(Message(message_constants.ERROR, "x"))


def test_toast_style_ignores_the_persistent_tag() -> None:
    message = Message(message_constants.WARNING, "Text", extra_tags="persistent")

    assert toast_style(message).severity == "warning"
