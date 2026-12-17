from __future__ import annotations

import pytest

from django.core.exceptions import ValidationError

from freedom_ls.deadlines.forms import (
    COURSE_DATE_MESSAGE,
    DAYS_OR_DATE_MESSAGE,
    ExtendDeadlineForm,
    ReminderDaysField,
)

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


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("1, 1", 'Enter each number only once, such as "7, 1".'),
        ("0", 'Use whole numbers of 1 or more, such as "7, 1".'),
        ("1, 2, 3, 4, 5", "Enter at most 4 numbers."),
    ],
)
def test_a_list_error_names_the_problem_and_the_fix(text, message) -> None:
    """The errors used to read as fragments ("The days before holds no number
    twice.") and never said what to type instead."""
    with pytest.raises(ValidationError) as caught:
        FIELD.clean(text)
    assert caught.value.messages == [message]


CHOICES = [("course", "Whole course"), ("time_limit", "Time limit")]


def _extend(**data: str) -> ExtendDeadlineForm:
    form = ExtendDeadlineForm(data, target_choices=CHOICES)
    form.is_valid()
    return form


def test_extending_by_days_is_valid() -> None:
    form = _extend(target="time_limit", days="5")

    assert form.is_valid()
    assert form.cleaned_data["days"] == 5


def test_extending_to_a_date_is_valid_for_the_time_limit() -> None:
    assert _extend(target="time_limit", requested_date="2026-04-01").is_valid()


@pytest.mark.parametrize("data", [{}, {"days": "3", "requested_date": "2026-04-01"}])
def test_exactly_one_of_days_and_date_is_required(data) -> None:
    form = _extend(target="time_limit", **data)

    assert form.errors["__all__"] == [DAYS_OR_DATE_MESSAGE]


def test_a_date_for_the_whole_course_is_refused() -> None:
    form = _extend(target="course", requested_date="2026-04-01")

    assert form.errors["requested_date"] == [COURSE_DATE_MESSAGE]


@pytest.mark.parametrize("days", ["0", "3651", "x"])
def test_days_outside_the_range_are_refused(days: str) -> None:
    assert "days" in _extend(target="course", days=days).errors


def test_a_target_outside_the_choices_is_refused() -> None:
    assert "target" in _extend(target="collection_item:nope", days="1").errors
