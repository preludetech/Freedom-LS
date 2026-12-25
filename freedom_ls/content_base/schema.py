import re
from datetime import date, time
from enum import StrEnum
from pathlib import Path
from typing import Any, ClassVar, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError


class ContentType(StrEnum):
    """Content type enumeration."""

    TOPIC = "TOPIC"
    ACTIVITY = "ACTIVITY"
    ARTICLE = "ARTICLE"
    FORM = "FORM"
    COURSE = "COURSE"
    COURSE_PART = "COURSE_PART"
    COURSE_CATEGORIES = "COURSE_CATEGORIES"
    FORM_PAGE = "FORM_PAGE"
    FORM_QUESTION = "FORM_QUESTION"
    FORM_CONTENT = "FORM_CONTENT"


def schema_refusal(code: str, message: str) -> PydanticCustomError:
    """A refusal whose error type is `code`.

    Pydantic puts "Value error, " before a plain ValueError's message and nothing
    before a custom error's, so it is added here to keep every report's wording.
    """
    return PydanticCustomError(code, f"Value error, {message}")


class BaseBaseContentModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    meta: dict[str, Any] | None = Field(
        None, description="Optional metadata as key-value pairs"
    )
    tags: list[str] = Field(default_factory=list, description="Optional list of tags")
    content_type: ContentType = Field(..., description="Type of content")
    file_path: Path = Field(..., description="Path to the content file")
    uuid: str | None = Field(None, description="Optional unique identifier")

    _registry: ClassVar[dict[ContentType, type["BaseBaseContentModel"]]] = {}

    @field_validator("tags", mode="before")
    @classmethod
    def _null_tags_mean_no_tags(cls, value: list[str] | None) -> list[str]:
        """A bare `tags:` key in front matter parses as None, not a list."""
        return [] if value is None else value

    def __init_subclass__(cls, content_type: ContentType | None = None, **kwargs):
        super().__init_subclass__(**kwargs)
        if content_type is not None:
            BaseBaseContentModel._registry[content_type] = cls


class BaseContentModel(BaseBaseContentModel):
    title: str = Field(..., description="Title of the content item")
    subtitle: str | None = Field(None, description="Optional subtitle")
    description: str | None = Field(None, description="Optional description")

    category: str | None = Field(
        None, description="Optional category for this activity"
    )
    image: str | None = Field(
        None, description="Path to the image, relative to this file"
    )


class MarkdownContentModel(BaseModel):
    content: str | None = Field(None, description="Markdown content body")


_DUE_TIME = re.compile(r"\d{2}:\d{2}")


class DueDateFields(BaseModel):
    """The deadline a child file carries: a fixed date, or days after the learner's registration
    date, either with an optional time of day. Pure pydantic so the offline validator shares it."""

    due_date: date | None = Field(None, description="Fixed due date (YAML date)")
    due_time: time | None = Field(None, description='Time of day, 24-hour "HH:MM"')
    due_days_after_registration: int | None = Field(
        None, ge=0, strict=True, description="Days after the registration date"
    )

    def _due_date_subject(self) -> Path | None:
        """What an error names: the declaring file. A children: entry has no file of its own
        and names its path instead."""
        return getattr(self, "file_path", None)

    def sets_a_due_key(self) -> bool:
        return any(getattr(self, name) is not None for name in DUE_DATE_FIELD_NAMES)

    @field_validator("due_date", mode="before")
    @classmethod
    def _due_date_is_a_date(cls, value: object) -> object:
        # PyYAML parses `2026-03-14 00:00:00` as a datetime and pydantic's lax date would
        # accept it; a due date never carries a time of its own, that is what due_time is for.
        if value is not None and type(value) is not date:
            raise ValueError(
                "due_date must be a date such as 2026-03-14, without a time"
            )
        return value

    @field_validator("due_time", mode="before")
    @classmethod
    def _due_time_is_quoted(cls, value: object) -> object:
        # An unquoted 17:00 is a YAML sexagesimal integer (1020), which pydantic would read
        # as seconds after midnight. Only the quoted string says what the author meant.
        if value is not None and not (
            isinstance(value, str) and _DUE_TIME.fullmatch(value)
        ):
            raise ValueError('due_time must be a quoted 24-hour time such as "17:00"')
        return value

    @model_validator(mode="after")
    def _one_kind_of_due_date(self) -> Self:
        file_path = self._due_date_subject()
        if self.due_date is not None and self.due_days_after_registration is not None:
            raise schema_refusal(
                "due_date_and_days_after",
                f"{file_path}: set due_date or due_days_after_registration, not both",
            )
        if (
            self.due_time is not None
            and self.due_date is None
            and self.due_days_after_registration is None
        ):
            raise schema_refusal(
                "due_time_without_date",
                f"{file_path}: due_time needs due_date or due_days_after_registration",
            )
        return self


DUE_DATE_FIELD_NAMES = frozenset(DueDateFields.model_fields)


class PlacementDueDate(DueDateFields):
    """A children: entry's own deadline: the due keys set one for this placement alone,
    no_due_date says there is none here, and neither leaves the child file's value in
    place."""

    model_config = ConfigDict(extra="forbid")

    path: Path = Field(..., description="Path to the child content file")
    no_due_date: bool = Field(False, description="No deadline for this placement")

    def _due_date_subject(self) -> Path | None:
        return self.path

    def holds_due_value(self) -> bool:
        """Whether the entry replaces the child file's value: any due key, or no_due_date."""
        return self.no_due_date or self.sets_a_due_key()

    @model_validator(mode="after")
    def _no_due_date_stands_alone(self) -> Self:
        # no_due_date says there is no deadline here; a due key beside it says the opposite.
        if self.no_due_date and self.sets_a_due_key():
            raise schema_refusal(
                "no_due_date_with_due_keys",
                f"{self.path}: no_due_date takes no due keys",
            )
        return self


class PresenceExit(StrEnum):
    """Where a learner is sent when the presence rule lapses (mirrors enums.PresenceExit)."""

    DASHBOARD = "dashboard"
    LOGOUT = "logout"


# WCAG 2.2.1: a person gets at least 20 seconds to respond to a time limit.
MIN_PRESENCE_WARNING_SECONDS = 20
DEFAULT_PRESENCE_WARNING_SECONDS = 60


class PresenceRuleFields(BaseModel):
    """The presence rule a content file carries: how often the learner must interact with the
    page, how long before the end they are warned, and where they go when it lapses. An absent
    key stays None so its column stays NULL; the defaults apply when the rule is resolved. Pure
    pydantic so the offline validator shares it."""

    presence_timeout_seconds: int | None = Field(
        None,
        ge=0,
        description=(
            "Seconds the learner may go without interacting with the page before they are "
            "taken away from it. 0 turns an enclosing rule off"
        ),
    )
    presence_warning_seconds: int | None = Field(
        None,
        gt=0,
        description=(
            "Seconds before the end of the timeout at which the learner is warned "
            f"(default {DEFAULT_PRESENCE_WARNING_SECONDS}, at least "
            f"{MIN_PRESENCE_WARNING_SECONDS}, below the timeout)"
        ),
    )
    presence_exit: PresenceExit | None = Field(
        None,
        description='Where the learner goes when the rule lapses: "dashboard" (default) or "logout"',
    )

    def _presence_rule_subject(self) -> Path | None:
        return getattr(self, "file_path", None)

    @model_validator(mode="after")
    def _presence_rule_is_consistent(self) -> Self:
        file_path = self._presence_rule_subject()
        timeout = self.presence_timeout_seconds
        extras = (
            self.presence_warning_seconds is not None or self.presence_exit is not None
        )
        if timeout is None and extras:
            raise schema_refusal(
                "presence_rule_without_timeout",
                f"{file_path}: presence_warning_seconds and presence_exit need "
                "presence_timeout_seconds; set it, or remove them",
            )
        if timeout == 0 and extras:
            raise schema_refusal(
                "presence_rule_while_off",
                f"{file_path}: presence_timeout_seconds is 0 (off), so remove "
                "presence_warning_seconds and presence_exit",
            )
        if timeout:
            warning = self.presence_warning_seconds or DEFAULT_PRESENCE_WARNING_SECONDS
            if warning < MIN_PRESENCE_WARNING_SECONDS:
                raise schema_refusal(
                    "presence_warning_too_short",
                    f"{file_path}: presence_warning_seconds is {warning}, so set it to "
                    f"at least {MIN_PRESENCE_WARNING_SECONDS}",
                )
            if warning >= timeout:
                raise schema_refusal(
                    "presence_warning_not_below_timeout",
                    f"{file_path}: presence_timeout_seconds is {timeout}, so set "
                    f"presence_warning_seconds below {timeout} (and at least "
                    f"{MIN_PRESENCE_WARNING_SECONDS})",
                )
        return self


PRESENCE_FIELD_NAMES = frozenset(PresenceRuleFields.model_fields)


class MinimumLearningTimeFields(BaseModel):
    """The minimum learning time a topic or course part asks for: explicit minutes, or the
    learning-time estimate. Absent keys leave the rule off. Pure pydantic so the offline
    validator shares it."""

    minimum_learning_minutes: int | None = Field(
        None,
        gt=0,
        description=(
            "Minutes of learning time the learner must spend before this can be "
            "completed. Set this or minimum_learning_estimated, not both"
        ),
    )
    minimum_learning_estimated: bool = Field(
        False,
        description=(
            "Take the minimum from the learning-time estimate of the text and audio. "
            "Set this or minimum_learning_minutes, not both"
        ),
    )

    @model_validator(mode="after")
    def _minimum_learning_time_is_one_rule(self) -> Self:
        if (
            self.minimum_learning_minutes is not None
            and self.minimum_learning_estimated
        ):
            raise schema_refusal(
                "two_minimum_learning_rules",
                f"{getattr(self, 'file_path', None)}: minimum_learning_minutes and "
                "minimum_learning_estimated are both set; set minimum_learning_minutes "
                "or minimum_learning_estimated, not both",
            )
        return self


MINIMUM_LEARNING_TIME_FIELD_NAMES = frozenset(MinimumLearningTimeFields.model_fields)


# SCHEMAS is automatically built via __init_subclass__
SCHEMAS = BaseContentModel._registry
