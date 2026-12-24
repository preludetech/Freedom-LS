from __future__ import annotations

from datetime import date, time

import pytest

from django.core.exceptions import ValidationError

from freedom_ls.deadlines.forms import (
    DAYS_RANGE_MESSAGE,
    EXTENSION_DAYS_MESSAGE,
    FIXED_DATE_MESSAGE,
    RELATIVE_DAYS_MESSAGE,
    DeadlineValueForm,
    ExtendDeadlineForm,
    ReminderDaysField,
)
from freedom_ls.deadlines.models import DeadlineKind
from freedom_ls.deadlines.resolver import DeadlineValue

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


@pytest.mark.parametrize(
    ("data", "days", "requested_date"),
    [
        ({"extend_by": "days", "days": "3"}, 3, None),
        ({"extend_by": "date", "requested_date": "2026-04-01"}, None, date(2026, 4, 1)),
        ({"extend_by": "days", "days": "3", "requested_date": "x"}, 3, None),
        (
            {"extend_by": "date", "days": "-5", "requested_date": "2026-04-01"},
            None,
            date(2026, 4, 1),
        ),
        ({"days": "3", "requested_date": "2026-04-01"}, 3, None),
        (
            {
                "target": "course",
                "extend_by": "date",
                "days": "3",
                "requested_date": "2026-04-01",
            },
            3,
            None,
        ),
    ],
    ids=["days", "date", "date-dropped", "days-dropped", "no-way", "whole-course"],
)
def test_only_the_input_the_way_to_extend_uses_is_read(
    data: dict[str, str], days: int | None, requested_date: date | None
) -> None:
    form = _extend(**{"target": "time_limit", **data})

    assert form.errors == {}
    assert (form.cleaned_data["days"], form.cleaned_data["requested_date"]) == (
        days,
        requested_date,
    )


@pytest.mark.parametrize(
    ("data", "errors"),
    [
        (
            {"target": "time_limit", "requested_date": "2026-04-01"},
            {"days": [EXTENSION_DAYS_MESSAGE]},
        ),
        (
            {"target": "time_limit", "extend_by": "date", "days": "3"},
            {"requested_date": [FIXED_DATE_MESSAGE]},
        ),
        (
            {"target": "course", "extend_by": "date", "requested_date": "2026-04-01"},
            {"days": [EXTENSION_DAYS_MESSAGE]},
        ),
    ],
    ids=["days", "date", "whole-course"],
)
def test_the_input_the_way_to_extend_uses_is_required(
    data: dict[str, str], errors: dict[str, list[str]]
) -> None:
    assert _extend(**data).errors == errors


@pytest.mark.parametrize("days", ["0", "3651", "x"])
def test_days_outside_the_range_are_refused(days: str) -> None:
    assert "days" in _extend(target="course", days=days).errors


def test_a_target_outside_the_choices_is_refused() -> None:
    assert "target" in _extend(target="collection_item:nope", days="1").errors


def _value(*, is_time_limit: bool = False, **data: str) -> DeadlineValueForm:
    form = DeadlineValueForm(data, is_time_limit=is_time_limit, zone_name="UTC")
    form.is_valid()
    return form


@pytest.mark.parametrize(
    ("is_time_limit", "data", "expected"),
    [
        (
            False,
            {
                "choice": "default",
                "due_date": "x",
                "due_time": "x",
                "due_days_after_registration": "-5",
            },
            None,
        ),
        (
            False,
            {
                "choice": "none",
                "due_date": "x",
                "due_time": "x",
                "due_days_after_registration": "-5",
            },
            DeadlineValue(DeadlineKind.NONE),
        ),
        (
            False,
            {
                "choice": "fixed",
                "due_date": "2026-05-01",
                "due_days_after_registration": "-5",
            },
            DeadlineValue(DeadlineKind.FIXED, due_date=date(2026, 5, 1)),
        ),
        (
            False,
            {
                "choice": "relative",
                "due_date": "x",
                "due_days_after_registration": "14",
            },
            DeadlineValue(DeadlineKind.RELATIVE, due_days_after_registration=14),
        ),
        (
            True,
            {
                "choice": "relative",
                "due_date": "x",
                "due_time": "x",
                "due_days_after_registration": "14",
            },
            DeadlineValue(DeadlineKind.RELATIVE, due_days_after_registration=14),
        ),
    ],
    ids=["inherit", "no-deadline", "fixed", "relative", "time-limit"],
)
def test_an_input_the_choice_does_not_use_is_ignored(
    is_time_limit: bool, data: dict[str, str], expected: DeadlineValue | None
) -> None:
    form = _value(is_time_limit=is_time_limit, **data)

    assert form.errors == {}
    assert form.cleaned_data["value"] == expected


@pytest.mark.parametrize(
    ("choice", "field"),
    [("fixed", "due_date"), ("fixed", "due_time"), ("relative", "due_time")],
)
def test_an_unreadable_input_the_choice_uses_is_an_error(
    choice: str, field: str
) -> None:
    data = {"choice": choice, "due_date": "2026-05-01", field: "x"}
    data["due_days_after_registration"] = "1"

    assert field in _value(**data).errors


def test_a_fixed_date_with_a_time_gives_a_fixed_value() -> None:
    form = _value(choice="fixed", due_date="2026-05-01", due_time="09:30")

    assert form.cleaned_data["value"] == DeadlineValue(
        DeadlineKind.FIXED, due_date=date(2026, 5, 1), due_time=time(9, 30)
    )


def test_a_fixed_date_without_a_time_leaves_the_time_unset() -> None:
    assert _value(choice="fixed", due_date="2026-05-01").cleaned_data[
        "value"
    ] == DeadlineValue(DeadlineKind.FIXED, due_date=date(2026, 5, 1))


def test_days_after_registration_give_a_relative_value() -> None:
    form = _value(choice="relative", due_days_after_registration="14")

    assert form.cleaned_data["value"] == DeadlineValue(
        DeadlineKind.RELATIVE, due_days_after_registration=14
    )


@pytest.mark.parametrize("days", ["-5", "3651", "5000000", "abc"])
def test_days_after_registration_out_of_range_are_refused(days: str) -> None:
    form = _value(choice="relative", due_days_after_registration=days)

    assert form.errors["due_days_after_registration"] == [DAYS_RANGE_MESSAGE]


def test_a_fixed_date_more_than_ten_years_ahead_is_refused() -> None:
    form = _value(choice="fixed", due_date="9999-12-31")

    assert "due_date" in form.errors


def test_no_deadline_gives_a_none_value() -> None:
    assert _value(choice="none").cleaned_data["value"] == DeadlineValue(
        DeadlineKind.NONE
    )


def test_a_fixed_choice_without_a_date_is_a_field_error() -> None:
    assert _value(choice="fixed").errors["due_date"] == [FIXED_DATE_MESSAGE]


def test_a_relative_choice_without_days_is_a_field_error() -> None:
    assert _value(choice="relative").errors["due_days_after_registration"] == [
        RELATIVE_DAYS_MESSAGE
    ]


def test_the_time_limit_form_has_no_time_field() -> None:
    form = DeadlineValueForm(None, is_time_limit=True, zone_name="UTC")

    assert "due_time" not in form.fields


def test_the_time_label_names_the_site_zone() -> None:
    form = DeadlineValueForm(None, is_time_limit=False, zone_name="SAST")

    assert form.fields["due_time"].label == (
        "Time (defaults to end of day, 23:59 SAST)"
    )


def test_inherit_is_the_first_choice() -> None:
    form = DeadlineValueForm(None, is_time_limit=False, zone_name="UTC")

    assert next(value for value, _ in form.fields["choice"].choices) == "default"
