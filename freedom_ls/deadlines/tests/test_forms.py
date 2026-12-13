from __future__ import annotations

import pytest

from django.core.exceptions import ValidationError

from freedom_ls.deadlines.forms import ReminderDaysField

FIELD = ReminderDaysField(required=False)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", None),
        ("   ", None),
        ("none", []),
        ("None", []),
        ("7, 1", [7, 1]),
        ("3", [3]),
    ],
)
def test_the_text_is_read_as_inherit_none_or_a_list(text, expected) -> None:
    assert FIELD.clean(text) == expected


@pytest.mark.parametrize("text", ["0", "1, 1", "abc", "5, 4, 3, 2, 1", "-2", "1.5"])
def test_an_invalid_list_is_a_form_error(text) -> None:
    with pytest.raises(ValidationError):
        FIELD.clean(text)


@pytest.mark.parametrize(
    ("value", "text"), [(None, ""), ([], "none"), ([7, 1], "7, 1")]
)
def test_prepare_value_shows_what_to_type_back(value, text) -> None:
    assert FIELD.prepare_value(value) == text


@pytest.mark.parametrize("value", [None, [], [7, 1]])
def test_prepare_value_round_trips(value) -> None:
    assert FIELD.clean(FIELD.prepare_value(value)) == value
