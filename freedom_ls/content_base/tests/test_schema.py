# Guards the content-type schema registry against silent gaps.
#
# If nothing ever imports a consumer app's `schema.py` module before this runs,
# that app's content types register no schema — no error, no warning, just
# content validation quietly treating `.yaml` files declaring them as
# unrecognised. This test iterates the enum, so it adds no dependency on either
# consumer app.

from datetime import UTC, date, datetime, time

import pytest
from pydantic import ValidationError

from freedom_ls.content_base.schema import (
    SCHEMAS,
    ContentType,
    DueDateFields,
    MinimumLearningTimeFields,
    PlacementDueDate,
    PresenceRuleFields,
)


def test_every_content_type_has_a_registered_schema() -> None:
    assert set(ContentType) == set(SCHEMAS)


class _DueFile(DueDateFields):
    """DueDateFields plus the file_path its error messages name."""

    file_path: str = "topics/intro.md"


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({}, (None, None, None)),
        ({"due_date": date(2026, 3, 14)}, (date(2026, 3, 14), None, None)),
        (
            {"due_date": date(2026, 3, 14), "due_time": "17:00"},
            (date(2026, 3, 14), time(17, 0), None),
        ),
        ({"due_days_after_registration": 0}, (None, None, 0)),
        (
            {"due_days_after_registration": 14, "due_time": "09:30"},
            (None, time(9, 30), 14),
        ),
    ],
)
def test_valid_due_date_shapes_are_accepted(
    fields: dict[str, object], expected: tuple[date | None, time | None, int | None]
) -> None:
    parsed = _DueFile.model_validate(fields)

    assert (
        parsed.due_date,
        parsed.due_time,
        parsed.due_days_after_registration,
    ) == expected


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"due_date": datetime(2026, 3, 14, 0, 0, tzinfo=UTC)}, "without a time"),
        ({"due_date": "2026-03-14"}, "without a time"),
        ({"due_time": 1020, "due_days_after_registration": 1}, "quoted 24-hour time"),
        ({"due_time": "5pm", "due_days_after_registration": 1}, "quoted 24-hour time"),
        ({"due_time": "25:99", "due_days_after_registration": 1}, "time"),
        ({"due_days_after_registration": -1}, "greater than or equal to 0"),
        ({"due_days_after_registration": "14"}, "valid integer"),
        (
            {"due_date": date(2026, 3, 14), "due_days_after_registration": 3},
            "topics/intro.md: set due_date or due_days_after_registration, not both",
        ),
        (
            {"due_time": "17:00"},
            "topics/intro.md: due_time needs due_date or due_days_after_registration",
        ),
    ],
)
def test_invalid_due_date_shapes_are_refused(
    fields: dict[str, object], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        _DueFile.model_validate(fields)


@pytest.mark.parametrize(
    "fields",
    [
        {"due_date": date(2026, 3, 14)},
        {"due_date": date(2026, 3, 14), "due_time": "17:00"},
        {"due_days_after_registration": 7},
        {"no_due_date": True},
    ],
)
def test_a_placement_accepts_a_due_value(fields: dict[str, object]) -> None:
    entry = PlacementDueDate.model_validate({"path": "topics/intro.md", **fields})

    assert entry.holds_due_value() is True


def test_a_bare_placement_holds_no_due_value() -> None:
    entry = PlacementDueDate.model_validate({"path": "topics/intro.md"})

    assert entry.holds_due_value() is False


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        (
            {"no_due_date": True, "due_days_after_registration": 3},
            "topics/intro.md: no_due_date takes no due keys",
        ),
        (
            {"no_due_date": True, "due_date": date(2026, 3, 14)},
            "topics/intro.md: no_due_date takes no due keys",
        ),
        (
            {"due_date": date(2026, 3, 14), "due_days_after_registration": 3},
            "topics/intro.md: set due_date or due_days_after_registration, not both",
        ),
        (
            {"due_time": "17:00"},
            "topics/intro.md: due_time needs due_date or due_days_after_registration",
        ),
    ],
)
def test_a_placement_with_a_contradictory_due_value_is_refused(
    fields: dict[str, object], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        PlacementDueDate.model_validate({"path": "topics/intro.md", **fields})


class _PresenceFile(PresenceRuleFields):
    """PresenceRuleFields plus the file_path its error messages name."""

    file_path: str = "topics/intro.md"


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"presence_timeout_seconds": 0},
        {"presence_timeout_seconds": 21, "presence_warning_seconds": 20},
        {"presence_timeout_seconds": 150},
        {"presence_timeout_seconds": 150, "presence_exit": "logout"},
    ],
)
def test_valid_presence_rules_are_accepted(fields: dict[str, object]) -> None:
    parsed = _PresenceFile.model_validate(fields)

    assert parsed.presence_timeout_seconds == fields.get("presence_timeout_seconds")


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"presence_warning_seconds": 30}, "need presence_timeout_seconds"),
        ({"presence_exit": "logout"}, "need presence_timeout_seconds"),
        (
            {"presence_timeout_seconds": 0, "presence_warning_seconds": 30},
            "presence_timeout_seconds is 0",
        ),
        (
            {"presence_timeout_seconds": 0, "presence_exit": "dashboard"},
            "presence_timeout_seconds is 0",
        ),
        (
            {"presence_timeout_seconds": 120, "presence_warning_seconds": 19},
            "at least 20",
        ),
        (
            {"presence_timeout_seconds": 120, "presence_warning_seconds": 120},
            "below 120",
        ),
        (
            {"presence_timeout_seconds": 120, "presence_warning_seconds": 200},
            "below 120",
        ),
        ({"presence_timeout_seconds": 60}, "below 60"),
        ({"presence_timeout_seconds": 20}, "below 20"),
        (
            {"presence_timeout_seconds": 120, "presence_exit": "elsewhere"},
            "presence_exit",
        ),
    ],
)
def test_invalid_presence_rules_are_refused(
    fields: dict[str, object], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        _PresenceFile.model_validate(fields)


def test_a_presence_error_names_the_file() -> None:
    with pytest.raises(ValidationError, match=r"topics/intro\.md: "):
        _PresenceFile.model_validate({"presence_exit": "logout"})


class _MinimumLearningFile(MinimumLearningTimeFields):
    """MinimumLearningTimeFields plus the file_path its error messages name."""

    file_path: str = "topics/intro.md"


@pytest.mark.parametrize(
    ("fields", "minutes", "estimated"),
    [
        ({}, None, False),
        ({"minimum_learning_minutes": 5}, 5, False),
        ({"minimum_learning_estimated": True}, None, True),
    ],
)
def test_valid_minimum_learning_time_rules_are_accepted(
    fields: dict[str, object], minutes: int | None, estimated: bool
) -> None:
    parsed = _MinimumLearningFile.model_validate(fields)

    assert (parsed.minimum_learning_minutes, parsed.minimum_learning_estimated) == (
        minutes,
        estimated,
    )


def test_minutes_with_the_estimate_switch_are_refused_naming_both_keys_and_the_file() -> (
    None
):
    with pytest.raises(
        ValidationError,
        match=r"topics/intro\.md: minimum_learning_minutes and minimum_learning_estimated",
    ):
        _MinimumLearningFile.model_validate(
            {"minimum_learning_minutes": 5, "minimum_learning_estimated": True}
        )


@pytest.mark.parametrize("minutes", [0, -3])
def test_non_positive_minimum_learning_minutes_are_refused(minutes: int) -> None:
    with pytest.raises(ValidationError, match="minimum_learning_minutes"):
        _MinimumLearningFile.model_validate({"minimum_learning_minutes": minutes})
