# Bundled from freedom_ls/content_engine/schema.py — re-sync via /update_claude_plugin_fls_content
# NOTE: the form classes below (QuestionType, FormStrategy, Form, Condition, FormPage, QuestionOption,
#   FormContent, FormQuestion) mirror freedom_ls/form_engine/schema.py, NOT content_engine,
#   and the bounds helpers above FormQuestion mirror freedom_ls/form_engine/typed_answers.py.
#   This file bundles FIVE sources: content_base/schema.py, content_engine/schema.py,
#   content_engine/prices.py, form_engine/schema.py and form_engine/typed_answers.py. Check
#   every one on re-sync — a form_engine-only change still makes this file stale, and a
#   stale QuestionType or FormQuestion rejects valid content (extra="forbid").
# Patches applied:
#   1. Course._validate_icon_fields: body replaced with `return self` to drop the deferred
#      Django/icon import (from django.core.exceptions and from freedom_ls...icon_validation).
#      Keep the method present so the model shape is unchanged.
#   2. Course.access_config validation. The real schema declares access_config as an opaque
#      field and leaves all interpretation to the active COURSE_ACCESS_BACKEND
#      (validate_course_config). The standalone validator has no backend, so
#      Course._validate_access_config below catches author-time mistakes (unknown keys,
#      unrecognised access_type) offline. The valid access-type vocabulary is
#      DEPLOYMENT-SPECIFIC and is NOT hard-coded here — exactly like admonition_types, it is
#      owned by the repo's .fls-content.yaml (authoritative) and injected by validate.py into
#      ALLOWED_ACCESS_TYPES before validation. This module owns no vocabulary: when nothing has
#      been injected (None) only the structural rule is enforced. Re-apply on every re-sync.
#   3. FormQuestion.validate_bounds, and the typed_answers mirror above FormQuestion that it
#      calls. The rule is freedom_ls/form_engine/typed_answers.question_bounds_error: pure
#      stdlib apart from django.utils.dateparse's parse_date/parse_time, which are transcribed
#      here. That transcription has to stay exact — a stricter parser (plain
#      date.fromisoformat) rejects bounds that content_save accepts, e.g. `2010-1-1`. Without
#      this patch the validator PASSES content that content_save rejects. Re-apply on every
#      re-sync, and re-check the transcription when Django's dateparse changes.
#   4. Course.price and its rules. KIND_FIELDS, PriceError and price_errors are a fifth bundled source --
#      freedom_ls/content_engine/prices.py, not content_engine/schema.py -- copied verbatim
#      apart from importing list_currencies/get_currency_precision from babel.numbers
#      directly instead of through that module. _default_currency() is stubbed to always
#      return "": the standalone validator has no DEFAULT_CURRENCY setting, so an absent
#      `currency:` skips only the decimal-place half of the rule, same as content_engine's own
#      copy when that setting is unset. Re-apply on every re-sync.
"""
Schema for yaml structures like this:
"""

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from datetime import date, time, timedelta
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any, ClassVar, Literal, Self

from babel.numbers import get_currency_precision, list_currencies
from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictInt,
    ValidationInfo,
    field_validator,
    model_validator,
)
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


# The section slugs the dashboard reserves for its built-in sections. A
# CourseCategory may not take one of these, because the slug names the
# section's query parameter and its wrapper id.
RESERVED_SECTION_SLUGS = frozenset(
    {"in-progress", "recommended", "available", "coming-soon", "history"}
)

# The character set Django's `validate_slug` accepts. Defined here rather
# than imported from Django so this module still imports with no Django
# installed. Always applied with `.fullmatch()`: `.match()`/`.search()`
# don't anchor the end, and would let something like "bad slug!" through.
SLUG_PATTERN = re.compile(r"[A-Za-z0-9_-]+")


class QuestionType(StrEnum):
    """Question type enumeration."""

    MULTIPLE_CHOICE = "multiple_choice"
    CHECKBOXES = "checkboxes"
    SHORT_TEXT = "short_text"
    LONG_TEXT = "long_text"
    NUMBER = "number"
    FILE_UPLOAD = "file_upload"
    DATE = "date"
    TIME = "time"
    EMAIL = "email"
    URL = "url"
    PHONE = "phone"
    DROPDOWN = "dropdown"


class FormStrategy(StrEnum):
    """Form strategy enumeration."""

    CATEGORY_VALUE_SUM = "CATEGORY_VALUE_SUM"
    QUIZ = "QUIZ"
    UNSCORED = "UNSCORED"


class Disturbance(StrEnum):
    """What happens to a quiz sitting the learner left without submitting."""

    NONE = "none"
    AUTO_FAIL = "auto_fail"
    AUTO_MARK = "auto_mark"


class DifficultyLevel(StrEnum):
    """Course difficulty level enumeration (mirrors models.DifficultyLevel)."""

    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    ALL_LEVELS = "all_levels"


class CourseVisibility(StrEnum):
    """Course visibility lifecycle state (mirrors models.CourseVisibility)."""

    PUBLISHED = "published"
    COMING_SOON = "coming_soon"
    HIDDEN = "hidden"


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


class Topic(
    BaseContentModel,
    MarkdownContentModel,
    DueDateFields,
    PresenceRuleFields,
    MinimumLearningTimeFields,
    content_type=ContentType.TOPIC,
):
    pass


class Activity(
    BaseContentModel, MarkdownContentModel, content_type=ContentType.ACTIVITY
):
    level: int | None = Field(None, description="level 1 is easiest, 2 is harder, etc")


class CourseAudience(StrEnum):
    """Who may see an organisation course (mirrors models.CourseAudience)."""

    ORGANISATION_LEARNERS = "organisation_learners"
    PUBLIC = "public"


class ArticleVisibility(StrEnum):
    """Article visibility state (mirrors models.ArticleVisibility)."""

    PUBLISHED = "published"
    HIDDEN = "hidden"


def _invalid_slug_message(noun: str, slug: str, file_path: Path | None) -> str:
    return (
        f"Invalid {noun} slug '{slug}' in {file_path}: "
        "a slug may only contain letters, digits, hyphens and underscores."
    )


def _check_written_slug(
    noun: str, value: str | None, info: ValidationInfo
) -> str | None:
    # Runs only for a slug the file wrote, so the error is located at "slug".
    if value is not None and not SLUG_PATTERN.fullmatch(value):
        raise ValueError(_invalid_slug_message(noun, value, info.data.get("file_path")))
    return value


class Article(BaseContentModel, MarkdownContentModel, content_type=ContentType.ARTICLE):
    slug: str | None = None
    published_on: date
    author: str | None = None
    visibility: ArticleVisibility = ArticleVisibility.PUBLISHED
    show_date: bool | None = None
    show_author: bool | None = None
    image_alt: str | None = Field(
        None, description="Alt text for the image; empty when it is decorative"
    )

    @field_validator("category", mode="before")
    @classmethod
    def _course_only_field(cls, value: str | None, info: ValidationInfo) -> str | None:
        # A before-validator only runs when the key is present, so a file that
        # never wrote the key is untouched.
        raise ValueError(
            f"'{info.field_name}' is not an article field. It belongs to courses; "
            "remove it from this article."
        )

    @field_validator("slug")
    @classmethod
    def _check_slug(cls, value: str | None, info: ValidationInfo) -> str | None:
        return _check_written_slug("article", value, info)

    @model_validator(mode="after")
    def _image_needs_alt(self) -> "Article":
        # An image without alt text is invisible to a screen reader. An explicit
        # empty string is the author saying the image is decorative.
        if self.image and self.image_alt is None:
            raise schema_refusal(
                "image_without_alt",
                f"Article {self.file_path} has an image but no image_alt. "
                'Describe the image, or write image_alt: "" if it is decorative.',
            )
        return self

    @model_validator(mode="after")
    def _derive_and_check_slug(self) -> "Article":
        if self.slug is None:
            name_source = (
                self.file_path.parent.name
                if self.file_path.name == "content.md"
                else self.file_path.stem
            )
            self.slug = slugify(name_source)
        if not SLUG_PATTERN.fullmatch(self.slug):
            raise schema_refusal(
                "invalid_derived_slug",
                _invalid_slug_message("article", self.slug, self.file_path),
            )
        return self


class PartChildDueDate(PlacementDueDate):
    """One child of a placed part, with the deadline this placement gives it. The path is
    relative to the directory holding the part's part.yaml."""

    @model_validator(mode="after")
    def _carries_one_value(self) -> Self:
        if not self.holds_due_value():
            raise schema_refusal(
                "empty_part_child_entry",
                f"{self.path}: set a due key or no_due_date; an entry without either does nothing",
            )
        return self


class Child(PlacementDueDate):
    """A children: entry of a course or part."""

    children: list[PartChildDueDate] | None = Field(
        None, description="Due dates for the children of a placed part"
    )


class CourseCategoryEntry(BaseModel):
    """One row of `course_categories.yaml`."""

    model_config = ConfigDict(extra="forbid")

    slug: str
    title: str
    description: str | None = Field(
        None,
        description=(
            "Inline Markdown: **bold**, *italic*, `code` and [links](url). "
            "Headings, lists and HTML are not shown."
        ),
    )
    show_on_dashboard: bool = True
    uuid: str | None = None


class CourseCategories(
    BaseBaseContentModel, content_type=ContentType.COURSE_CATEGORIES
):
    """The single, site-wide declaration of every `CourseCategory`, in display order."""

    categories: list[CourseCategoryEntry]

    def derive_content_type(self, data):
        # A second `---` document in course_categories.yaml omits
        # content_type, and parse_yaml_file falls back to this method on the
        # first document. Without it, that fallback raises AttributeError
        # before the duplicate-declaration check is ever reached.
        return ContentType.COURSE_CATEGORIES

    @model_validator(mode="after")
    def _validate_entries(self) -> "CourseCategories":
        errors: list[tuple[str, str]] = []  # (code, message)

        slug_counts = Counter(entry.slug for entry in self.categories)
        for slug, count in slug_counts.items():
            if count > 1:
                errors.append(
                    (
                        "duplicate_category_slug",
                        f"Duplicate category slug '{slug}' in {self.file_path}: "
                        "every entry needs its own slug.",
                    )
                )

        uuid_slugs: dict[str, list[str]] = defaultdict(list)
        for entry in self.categories:
            if entry.uuid is not None:
                uuid_slugs[entry.uuid].append(entry.slug)
        for entry_uuid, slugs in uuid_slugs.items():
            if len(slugs) > 1:
                errors.append(
                    (
                        "duplicate_category_uuid",
                        f"Duplicate category uuid '{entry_uuid}' in {self.file_path}, "
                        f"shared by slugs {slugs}: an entry copied without clearing "
                        "its uuid loads as one row overwriting the other.",
                    )
                )

        for entry in self.categories:
            if not SLUG_PATTERN.fullmatch(entry.slug):
                errors.append(
                    (
                        "invalid_category_slug",
                        f"Invalid category slug '{entry.slug}' in {self.file_path}: "
                        "a slug may only contain letters, digits, hyphens and underscores.",
                    )
                )
            if entry.slug in RESERVED_SECTION_SLUGS:
                errors.append(
                    (
                        "reserved_category_slug",
                        f"Category slug '{entry.slug}' in {self.file_path} is reserved "
                        f"for the dashboard's built-in sections: {sorted(RESERVED_SECTION_SLUGS)}.",
                    )
                )

        if errors:
            # Every fault is reported at once; the error's type is the first one's code.
            raise schema_refusal(
                errors[0][0], "\n".join(message for _, message in errors)
            )
        return self


# Patch 2: the access-type vocabulary is deployment-specific (it comes from the active
# COURSE_ACCESS_BACKEND) and is therefore NOT hard-coded here — the same way admonition_types
# are not hard-coded in this validator. validate.py injects the set at runtime from the repo's
# .fls-content.yaml `access_types` (authoritative). That config is required and read from the
# repo root; a missing/malformed file is a hard error, and a config with no `access_types` key
# uses a documented shipped base set. While this is None, _validate_access_config enforces only
# the structural rule (no value check). validate.py always injects a set before validating.
ALLOWED_ACCESS_TYPES: frozenset[str] | None = None


# Patch 4: bundled verbatim from freedom_ls/content_engine/prices.py (kind -> the fields it
# requires, and the fields it may also carry).
KIND_FIELDS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "fixed": (frozenset({"amount"}), frozenset({"currency", "tax_note"})),
    "range": (
        frozenset({"low_amount"}),
        frozenset({"high_amount", "currency", "tax_note"}),
    ),
    "discounted": (
        frozenset({"amount", "sale_amount"}),
        frozenset({"sale_ends_on", "currency", "tax_note"}),
    ),
    "on_request": (frozenset(), frozenset()),
}

# How each kind reads inside an error message. Every message sits beside the
# field it belongs to (under an admin input, or after a YAML key), so messages
# never name their own field.
KIND_PHRASES: dict[str, str] = {
    "fixed": "a fixed price",
    "range": "a range price",
    "discounted": "a discounted price",
    "on_request": "an on-request price",
}

_PRICE_AMOUNT_FIELDS = ("amount", "sale_amount", "low_amount", "high_amount")

# Mirror the Course price amount columns, so an amount that passes these rules
# is always stored exactly as written.
AMOUNT_MAX_DIGITS = 12
AMOUNT_DECIMAL_PLACES = 3


class PriceError(str):
    """One price field's error message, with a `code` naming the fault."""

    code: str

    def __new__(cls, text: str, *, code: str) -> Self:
        error = super().__new__(cls, text)
        error.code = code
        return error


def price_errors(
    kind: str,
    *,
    amount: Decimal | None = None,
    sale_amount: Decimal | None = None,
    sale_ends_on: date | None = None,
    low_amount: Decimal | None = None,
    high_amount: Decimal | None = None,
    currency: str = "",
    tax_note: str = "",
) -> dict[str, PriceError]:
    """Patch 4: bundled verbatim from freedom_ls/content_engine/prices.py.

    Every price rule, keyed by the author-facing field name it belongs to.
    Currency is never required here -- each caller resolves a default
    currency before calling, and reports a still-missing currency itself.
    Rules run in order and a field keeps its first error only, so a field
    that is both stray for the kind and numerically invalid reports the
    stray message rather than being overwritten by the amount checks.
    """
    values: dict[str, object] = {
        "amount": amount,
        "sale_amount": sale_amount,
        "sale_ends_on": sale_ends_on,
        "low_amount": low_amount,
        "high_amount": high_amount,
        "currency": currency,
        "tax_note": tax_note,
    }
    required, optional = KIND_FIELDS[kind]
    allowed = required | optional
    errors: dict[str, PriceError] = {}

    for field in required:
        if values[field] is None:
            errors.setdefault(
                field,
                PriceError(f"Required for {KIND_PHRASES[kind]}.", code="required"),
            )

    for field, value in values.items():
        if field in allowed or value in (None, ""):
            continue
        errors.setdefault(
            field, PriceError(f"Not used by {KIND_PHRASES[kind]}.", code="not_used")
        )

    currency_valid = bool(currency) and currency in list_currencies()
    if currency and not currency_valid:
        errors.setdefault(
            "currency",
            PriceError(
                f"{currency!r} is not a recognised currency code.",
                code="unknown_currency",
            ),
        )

    # Collect the amounts that pass finiteness and positivity, so the
    # ordering rules below never compare against a NaN (which raises) or an
    # amount already reported invalid.
    finite_amounts: dict[str, Decimal] = {}
    for field in _PRICE_AMOUNT_FIELDS:
        value = values[field]
        if not isinstance(value, Decimal):
            continue
        if not value.is_finite():
            errors.setdefault(
                field, PriceError("Must be a finite number.", code="not_finite")
            )
            continue
        if value <= 0:
            errors.setdefault(
                field, PriceError("Must be greater than zero.", code="not_positive")
            )
            continue
        if value >= Decimal(10) ** (AMOUNT_MAX_DIGITS - AMOUNT_DECIMAL_PLACES):
            errors.setdefault(field, PriceError("Too large.", code="too_large"))
            continue
        if decimal_places_used(value) > AMOUNT_DECIMAL_PLACES:
            errors.setdefault(
                field,
                PriceError(
                    f"Can have at most {AMOUNT_DECIMAL_PLACES} decimal places.",
                    code="too_many_decimal_places",
                ),
            )
            continue
        finite_amounts[field] = value
        if currency_valid and decimal_places_used(value) > get_currency_precision(
            currency
        ):
            errors.setdefault(
                field,
                PriceError(
                    f"Has more decimal places than {currency} allows.",
                    code="currency_precision",
                ),
            )

    if (
        "sale_amount" in finite_amounts
        and "amount" in finite_amounts
        and finite_amounts["sale_amount"] >= finite_amounts["amount"]
    ):
        errors.setdefault(
            "sale_amount",
            PriceError(
                "Must be less than the full amount.", code="sale_not_below_amount"
            ),
        )
    if (
        "low_amount" in finite_amounts
        and "high_amount" in finite_amounts
        and finite_amounts["low_amount"] >= finite_amounts["high_amount"]
    ):
        errors.setdefault(
            "high_amount",
            PriceError(
                "Must be greater than the low amount.", code="high_not_above_low"
            ),
        )

    return errors


def slugify(value: str) -> str:
    """Turn text into a slug the way Django's `slugify` does.

    Transcribed rather than imported so this module still imports with no
    Django installed.
    """
    normalised = unicodedata.normalize("NFKC", str(value))
    cleaned = re.sub(r"[^\w\s-]", "", normalised).strip().lower()
    return re.sub(r"[-\s]+", "-", cleaned)


def _require_quoted_amount(value: object) -> object:
    """Refuse a bare YAML number, so a price amount is never read through float.

    `yaml.safe_load` resolves an unquoted `amount: 1499.00` to a float before
    pydantic ever sees it, and a float can't round-trip a currency amount
    exactly. Requiring a quoted string means the amount reaches `Decimal`
    from the author's own digits.
    """
    if not isinstance(value, str):
        raise ValueError('write amounts as quoted strings, e.g. "1499.00"')
    return value


Amount = Annotated[Decimal, BeforeValidator(_require_quoted_amount)]


class FixedPrice(BaseModel):
    """A single amount. `kind: "fixed"`."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["fixed"]
    amount: Amount
    currency: str | None = None
    tax_note: str | None = Field(None, max_length=100)

    @model_validator(mode="after")
    def _validate(self) -> "FixedPrice":
        _validate_price(self)
        return self


class RangePrice(BaseModel):
    """A low-high span, with no single amount. `kind: "range"`.

    Leave out `high_amount` for an open-ended price that reads "From X".
    """

    model_config = ConfigDict(extra="forbid")

    kind: Literal["range"]
    low_amount: Amount
    high_amount: Amount | None = None
    currency: str | None = None
    tax_note: str | None = Field(None, max_length=100)

    @model_validator(mode="after")
    def _validate(self) -> "RangePrice":
        _validate_price(self)
        return self


class DiscountedPrice(BaseModel):
    """An original amount and a sale amount, with an optional sale end date.

    `kind: "discounted"`.
    """

    model_config = ConfigDict(extra="forbid")

    kind: Literal["discounted"]
    amount: Amount
    sale_amount: Amount
    sale_ends_on: date | None = None
    currency: str | None = None
    tax_note: str | None = Field(None, max_length=100)

    @model_validator(mode="after")
    def _validate(self) -> "DiscountedPrice":
        _validate_price(self)
        return self


class OnRequestPrice(BaseModel):
    """No amount is published; a visitor is told to ask. `kind: "on_request"`."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["on_request"]


def _default_currency() -> str:
    """Patch 4: stubbed -- the standalone validator has no DEFAULT_CURRENCY setting.

    An absent `currency:` therefore always skips the decimal-place half of
    `price_errors`, the same as content_engine's own copy when that setting
    is unset.
    """
    return ""


def _validate_price(price: "FixedPrice | RangePrice | DiscountedPrice") -> None:
    """Run the shared price rules against one submodel's own fields.

    `price_errors` is keyed by the same author-facing field names these
    submodels use, so the dump can be passed straight through. An absent
    `currency` resolves to `DEFAULT_CURRENCY` first, matching how
    `Course.clean()` and `content_save` resolve it.
    """
    fields = price.model_dump(exclude_none=True)
    if "currency" not in fields:
        fields["currency"] = _default_currency()
    errors = price_errors(**fields)
    if errors:
        raise ValueError(
            "; ".join(f"{field}: {message}" for field, message in errors.items())
        )


# Module level: pydantic would turn an underscore name in a class body into a
# private attribute. `no_due_date` lives on `PlacementDueDate`, not in
# `DUE_DATE_FIELD_NAMES`, so it is named separately.
_REFERENCE_ENTRY_REJECTED_KEYS = (
    *sorted(DUE_DATE_FIELD_NAMES),
    "no_due_date",
    "children",
)


class ReferenceEntry(BaseModel):
    """One entry of a course's reference: list. It names a part and nothing else."""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _takes_only_a_path(cls, data: object) -> object:
        if not isinstance(data, Mapping):
            raise ValueError(
                f"a reference entry is a mapping with a path key, not {data!r}; "
                "write `- path: <part.yaml>`"
            )
        for key in _REFERENCE_ENTRY_REJECTED_KEYS:
            if key in data:
                raise ValueError(f"{key}: a reference entry takes only path")
        return data

    path: Path = Field(..., description="Path to the reference part's part.yaml")


class Course(BaseContentModel, content_type=ContentType.COURSE):
    """
    You can think of this as a folder. It contains an ordered list of child content.
    """

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    slug: str | None = None

    children: list[Child] = Field(
        default_factory=list,
        description="List of child content references",
    )

    reference: list[ReferenceEntry] = Field(
        default_factory=list,
        description="Parts offered as reference material, outside the learning path",
    )

    content: str | None = Field(None, description="Markdown content body")

    categories: list[str] = Field(
        default_factory=list,
        description="Slugs of the CourseCategory rows this course belongs to",
    )
    dashboard_category: str | None = Field(
        None,
        description=(
            "Slug of the one category the dashboard places this course in. "
            "Required when categories has more than one entry."
        ),
    )

    organisations: list[str] = Field(
        default_factory=list,
        description="Slugs of the organisations this course belongs to, resolved per site at load.",
    )
    audience: CourseAudience = Field(
        CourseAudience.ORGANISATION_LEARNERS,
        description="Who may see an organisation course: its organisations' learners, or everyone.",
    )
    shared_with: list[str] = Field(
        default_factory=list,
        description=(
            "Slugs of other organisations the owning organisations share this "
            "course with, resolved per site at load."
        ),
    )

    icon: str | None = Field(
        None,
        description=(
            "A registered semantic icon name, or a literal glyph "
            "name (e.g. 'drone') resolved against the active icon set."
        ),
    )
    icon_fallback: str | None = Field(
        None,
        description=(
            "Optional explicit '<iconset>:<name>' reference (e.g. "
            "'phosphor:drone') used only when 'icon' fails to resolve in the "
            "active icon set."
        ),
    )

    learning_outcomes: list[str] = Field(
        default_factory=list,
        description="Ordered 'what you'll learn' outcomes",
    )
    difficulty: DifficultyLevel | None = Field(
        None,
        description="Course difficulty level",
    )
    visibility: CourseVisibility | None = Field(
        CourseVisibility.PUBLISHED,
        description="Course visibility lifecycle state",
    )
    table_of_contents_in_development: bool = Field(
        False,
        description=(
            "Hide the course's table-of-contents surfaces while it is being "
            "built. Independent of visibility: a published course open for "
            "applications may still be under construction."
        ),
    )
    estimated_duration: timedelta | None = Field(
        None,
        description="Estimated time to complete",
    )
    time_limit_days: int | None = Field(
        None,
        ge=1,
        strict=True,
        description="Days after the registration date the whole course is due",
    )
    # Any is correct here: access_config is an opaque, backend-owned JSON blob whose
    # keys are unknown to the schema layer — mirrors the existing `meta: dict[str, Any]`.
    access_config: dict[str, Any] | None = Field(
        None,
        description=(
            "Opaque per-course access configuration passed verbatim to the active "
            "course-access backend. The schema layer does not interpret its keys."
        ),
    )
    price: FixedPrice | RangePrice | DiscountedPrice | OnRequestPrice | None = Field(
        None, discriminator="kind", description="What the course costs. Display only."
    )

    @field_validator("slug")
    @classmethod
    def _check_slug(cls, value: str | None, info: ValidationInfo) -> str | None:
        return _check_written_slug("course", value, info)

    @field_validator("category", mode="before")
    @classmethod
    def _category_is_retired(cls, value: str | None) -> str | None:
        # A before-validator on an inherited field only runs when the key is
        # present in the input, so a file that never wrote `category:` is
        # untouched -- only one that still carries the retired key fails.
        raise ValueError(
            "'category' is no longer a course field. Use 'categories' (a list "
            "of category slugs), and 'dashboard_category' when there is more "
            "than one."
        )

    @model_validator(mode="after")
    def _validate_shared_with(self) -> "Course":
        if not self.shared_with:
            return self
        if not self.organisations:
            raise schema_refusal(
                "shared_with_without_organisations",
                f"shared_with in {self.file_path} needs organisations: a course "
                "with no owning organisation is already available to every "
                "organisation. Remove shared_with or add organisations:.",
            )
        owners = sorted(set(self.shared_with) & set(self.organisations))
        if owners:
            raise schema_refusal(
                "shared_with_names_owner",
                f"shared_with in {self.file_path} names owning organisations "
                f"{owners}; an owning organisation already reaches its own "
                f"course. Remove {owners} from shared_with.",
            )
        repeated = sorted(
            slug for slug, count in Counter(self.shared_with).items() if count > 1
        )
        if repeated:
            raise schema_refusal(
                "shared_with_repeats",
                f"shared_with in {self.file_path} names {repeated} more than "
                "once. List each organisation once.",
            )
        return self

    def resolve_dashboard_category(self) -> str | None:
        """The slug the dashboard should place this course under, or None.

        An explicit `dashboard_category` wins. Otherwise a single entry in
        `categories` resolves as the shorthand; two or more with no explicit
        choice, or none at all, both resolve to None. The validator (step 4)
        is what tells those two None cases apart and reports the former --
        this method's caller, the loader, doesn't need to.
        """
        if self.dashboard_category is not None:
            return self.dashboard_category
        if len(self.categories) == 1:
            return self.categories[0]
        return None

    @model_validator(mode="after")
    def _validate_access_config(self) -> "Course":
        """Patch 2: catch access_config mistakes offline.

        The real schema leaves access_config interpretation to the active
        COURSE_ACCESS_BACKEND. The standalone validator has no backend, so this
        catches author-time mistakes offline.

        Structural rule (always enforced): absent/empty config defaults to "free";
        only the `access_type` and `application_form` keys are permitted, and
        `application_form` must be a non-empty path string.

        Value rule (enforced only when the deployment vocabulary has been injected):
        `access_type` must be one of ALLOWED_ACCESS_TYPES. That set is owned by the
        repo's .fls-content.yaml `access_types` and injected by validate.py — it is
        never hard-coded here. While it is None (e.g. schema imported without
        validate.py), the value is not checked.

        Which access_type an application_form belongs with is deliberately not
        checked: the gating access type is named by the deployment's backend, which
        this validator has no view of. The deployment refuses the mismatch at load.
        """
        raw = self.access_config
        if not raw:
            return self

        allowed_keys = {"access_type", "application_form"}
        extra_keys = set(raw.keys()) - allowed_keys
        if extra_keys:
            raise ValueError(
                f"access_config has unknown key(s) in {self.file_path}: "
                f"{sorted(extra_keys)!r}. Allowed keys: {sorted(allowed_keys)!r}"
            )

        if "application_form" in raw:
            form_path = raw["application_form"]
            if not isinstance(form_path, str) or not form_path.strip():
                raise ValueError(
                    f"access_config has an invalid application_form="
                    f"{form_path!r} in {self.file_path}. Expected a path to a "
                    f"FORM file, relative to course.md."
                )

        access_type = raw.get("access_type", "free")
        if ALLOWED_ACCESS_TYPES is not None and access_type not in ALLOWED_ACCESS_TYPES:
            raise ValueError(
                f"access_config has invalid access_type={access_type!r} in "
                f"{self.file_path}. Valid values for this content repo: "
                f"{sorted(ALLOWED_ACCESS_TYPES)!r}. (The valid set is declared in "
                f".fls-content.yaml `access_types`, mirroring the deployment's "
                f"COURSE_ACCESS_BACKEND.)"
            )
        return self

    @model_validator(mode="after")
    def _validate_icon_fields(self) -> "Course":
        """Mirror the Django-side validation on the schema."""
        # Patch 1: stub — the original body imports Django and freedom_ls.content_engine.icon_validation,
        # which are unavailable in the standalone bundled validator. The icon field itself is still
        # declared above; structural validation (type, extra="forbid") still runs. Icon-semantic
        # validation (valid icon name against the active icon set) requires the FLS host and is
        # intentionally skipped here. Re-apply this stub on every D4 re-sync.
        return self


class CoursePart(
    BaseContentModel,
    PresenceRuleFields,
    MinimumLearningTimeFields,
    content_type=ContentType.COURSE_PART,
):
    """
    A part of a course, this could represent a chapter or a similar. It may contain multiple topics and forms.
    """

    model_config = ConfigDict(extra="forbid")

    children: list[Child] = Field(
        default_factory=list,
        description="List of child content references",
    )

    # content: Optional[str] = Field(None, description="Markdown content body")


SECTIONS_DESCRIPTION = (
    "Paths to the part.yaml or topic markdown files this tests, "
    "relative to this file's directory"
)


def _reject_bare_sections(value: object) -> object:
    """A `sections:` key with no value, such as one whose every entry is
    commented out, would otherwise clear the list without saying so."""
    if value is None:
        raise ValueError(
            "sections: has no entries. Write `sections: []` for none; on a "
            "question, remove the key to use the form's list."
        )
    return value


def _check_group(value: str | None) -> str | None:
    """A blank or padded group name is almost always a typo, and two
    spellings of one name would split a keep-together group silently."""
    if value is None:
        return None
    if not value.strip():
        raise schema_refusal(
            "empty_group",
            "group is empty. Give it a name, or remove the key.",
        )
    if value != value.strip():
        raise schema_refusal(
            "padded_group",
            f'group "{value}" has leading or trailing spaces. Remove them.',
        )
    return value


GROUP_DESCRIPTION = (
    "Keep-together group: children of one page sharing this name stay "
    "together, in authored order, when the page's questions shuffle. QUIZ forms only"
)

# One year. A longer wait overflows the datetime it is added to.
MAX_RETRY_WAIT_MINUTES = 525_600


class Form(
    BaseContentModel,
    MarkdownContentModel,
    DueDateFields,
    PresenceRuleFields,
    content_type=ContentType.FORM,
):
    """
    A form file will be in a directory containing all the different form pages. Ensure that there are form pages in the directory.

    A form page is a yaml file, the first object defined will have the FORM_PAGE content type
    """

    strategy: FormStrategy = Field(..., description="Strategy for form scoring")
    quiz_show_incorrect: bool | None = Field(
        None,
        description="Required if strategy is QUIZ. Should incorrect answers be shown after completion?",
    )
    quiz_pass_percentage: int | None = Field(
        None,
        ge=0,
        le=100,
        description="Required if strategy is QUIZ. Percentage (0-100) required to pass the quiz",
    )

    sections: list[Path] | None = Field(None, description=SECTIONS_DESCRIPTION)
    _sections_not_bare = field_validator("sections", mode="before")(
        _reject_bare_sections
    )

    submit_on_exit: bool = Field(
        False,
        description="If True, leaving the test mid-attempt finalises and scores it. Default False.",
    )
    shuffle_pages: bool = Field(
        False,
        description="QUIZ only. If True, each sitting serves the pages in a random order. Default False.",
    )
    shuffle_questions: bool = Field(
        False,
        description="QUIZ only. If True, each sitting serves each page's questions in a random order. Default False.",
    )
    shuffle_options: bool = Field(
        False,
        description="QUIZ only. If True, each sitting serves each question's options in a random order. Default False.",
    )
    time_limit_minutes: int | None = Field(
        default=None,
        gt=0,
        description="QUIZ only. Minutes a learner has to finish a sitting, counted from when it starts. Default none.",
    )
    disturbance: Disturbance = Field(
        Disturbance.NONE,
        description=(
            "QUIZ only. What happens to a sitting the learner leaves without submitting: "
            "`auto_fail` completes it as a fail, `auto_mark` scores the answers given, "
            "`none` leaves it open. Default none."
        ),
    )
    minimum_course_learning_minutes: int | None = Field(
        default=None,
        gt=0,
        description=(
            "QUIZ only. Minutes of learning time the learner must have spent on the course "
            "before a new sitting may start. Default none."
        ),
    )
    requires_declaration: bool = Field(
        False,
        description="QUIZ only. If True, the learner signs a declaration before every attempt. Default False.",
    )
    max_attempts: StrictInt = Field(
        default=0,
        ge=0,
        le=32767,
        description=(
            "QUIZ only. The most sittings a learner may complete at one placement of the quiz. "
            "0 (default) means no limit."
        ),
    )
    retry_wait_minutes: list[StrictInt] = Field(
        default=[],
        description=(
            "QUIZ only. Minutes a learner waits after a failed sitting before the next one may start. "
            "Entry N applies after the Nth failed sitting, and the last entry repeats for every failure "
            "after the list runs out. Each entry is from 1 to 525600 (one year). Default none (no wait)."
        ),
    )
    declaration_text: str = Field(
        "",
        description=(
            "QUIZ only, with requires_declaration. The declaration the learner signs. "
            "Leave out to use the site's default text."
        ),
    )

    @model_validator(mode="after")
    def validate_quiz_fields(self):
        """Validate that quiz fields are set correctly based on strategy."""
        if self.strategy == FormStrategy.QUIZ:
            # If QUIZ strategy, both fields must be provided
            if self.quiz_show_incorrect is None:
                raise ValueError(
                    f"quiz_show_incorrect is required when strategy is QUIZ (in {self.file_path})"
                )
            if self.quiz_pass_percentage is None:
                raise ValueError(
                    f"quiz_pass_percentage is required when strategy is QUIZ (in {self.file_path})"
                )
            if self.disturbance == Disturbance.AUTO_FAIL and not (
                self.quiz_pass_percentage
            ):
                raise schema_refusal(
                    "auto_fail_without_pass_mark",
                    f"disturbance is auto_fail, so set quiz_pass_percentage above 0 (in {self.file_path})",
                )
        else:
            # If not QUIZ strategy, these fields should not be set
            if self.quiz_show_incorrect is not None:
                raise ValueError(
                    f"quiz_show_incorrect should only be set when strategy is QUIZ (in {self.file_path})"
                )
            if self.quiz_pass_percentage is not None:
                raise ValueError(
                    f"quiz_pass_percentage should only be set when strategy is QUIZ (in {self.file_path})"
                )
            knobs = {
                "shuffle_pages": self.shuffle_pages,
                "shuffle_questions": self.shuffle_questions,
                "shuffle_options": self.shuffle_options,
                "time_limit_minutes": self.time_limit_minutes,
                "minimum_course_learning_minutes": self.minimum_course_learning_minutes,
                "requires_declaration": self.requires_declaration,
                "max_attempts": self.max_attempts,
                "retry_wait_minutes": self.retry_wait_minutes,
                "declaration_text": self.declaration_text,
                "disturbance": self.disturbance != Disturbance.NONE,
            }
            for name, is_on in knobs.items():
                if is_on:
                    raise schema_refusal(
                        "quiz_only_key",
                        f"{name} should only be set when strategy is QUIZ (in {self.file_path})",
                    )
        if any(wait < 1 for wait in self.retry_wait_minutes):
            raise ValueError(
                f"retry_wait_minutes entries must be at least 1 (in {self.file_path})"
            )
        if any(wait > MAX_RETRY_WAIT_MINUTES for wait in self.retry_wait_minutes):
            raise schema_refusal(
                "retry_wait_too_long",
                f"retry_wait_minutes entries must be at most {MAX_RETRY_WAIT_MINUTES} (one year) (in {self.file_path})",
            )
        if (
            "retry_wait_minutes" in self.model_fields_set
            and not self.retry_wait_minutes
        ):
            raise ValueError(
                f"retry_wait_minutes must not be an empty list; remove the key for no wait (in {self.file_path})"
            )
        if self.declaration_text and not self.requires_declaration:
            raise schema_refusal(
                "declaration_text_without_declaration",
                f"declaration_text should only be set when requires_declaration is true (in {self.file_path})",
            )
        return self


class Condition(BaseModel):
    """`when:` on a page, question or content block."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(
        ...,
        description="The slug of the source question, on an earlier page of this form",
    )
    equals: str | None = Field(
        None,
        description="For a multiple_choice or dropdown source: the option value that must be selected",
    )
    includes: str | None = Field(
        None,
        description="For a checkboxes source: an option value that must be among those selected",
    )

    @field_validator("equals", "includes", mode="before")
    @classmethod
    def _literal_as_str(cls, value: object) -> str | None:
        # yaml.safe_load reads an unquoted yes/no/on/off as a bool, so a bool here
        # is almost always an author who meant the word. The option values it is
        # compared against are strings (QuestionOption.value), so an int is one too.
        if isinstance(value, bool):
            raise ValueError(
                "Unquoted yes/no/on/off/true/false are read as booleans. Quote the "
                'value exactly as you wrote it, e.g. equals: "yes", so it is '
                "compared as text."
            )
        if value is None:
            return None
        return str(value)

    @model_validator(mode="after")
    def _exactly_one_test(self) -> "Condition":
        if (self.equals is None) == (self.includes is None):
            raise ValueError("when needs exactly one of equals or includes.")
        return self

    @property
    def literal(self) -> str:
        """The option value the condition tests, whichever key carried it."""
        return self.equals if self.equals is not None else str(self.includes)


WHEN_DESCRIPTION = (
    "Show this only when an earlier answer matches: question (a slug) plus "
    "exactly one of equals or includes"
)


class FormPage(BaseContentModel, content_type=ContentType.FORM_PAGE):
    """A page within a form."""

    when: Condition | None = Field(None, description=WHEN_DESCRIPTION)
    draw: int | None = Field(
        None,
        ge=1,
        description=(
            "Serve this many of the page's questions or groups to each attempt, drawn at "
            "random. QUIZ forms only. Leave out to serve every one."
        ),
    )

    @field_validator("draw", mode="before")
    @classmethod
    def _draw_is_a_whole_number(cls, value: object) -> object:
        # Runs only when the key is present, so None here is a bare `draw:`,
        # which would otherwise switch the draw off without saying so. YAML reads
        # `true` as a bool and `2.0` as a float, and lax int parsing accepts both.
        if value is None:
            raise schema_refusal(
                "draw_without_value",
                "draw: has no value. Write the number of questions or groups to draw, "
                "or remove the key to serve them all.",
            )
        if isinstance(value, bool | float):
            raise schema_refusal(
                "draw_not_whole",
                "draw must be a whole number of questions or groups, such as draw: 5.",
            )
        return value

    def derive_content_type(self, data):
        if "content" in data:
            return ContentType.FORM_CONTENT
        if "question" in data:
            return ContentType.FORM_QUESTION


class QuestionOption(BaseModel):
    """A single option for a form question."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., description="Display text for the option")
    value: int | str = Field(..., description="Value associated with this option")
    uuid: str | None = Field(None, description="Unique identifier for the option")

    correct: bool | None = Field(
        None, description="Used in Quizzes: Is this the correct answer?"
    )
    locked: bool = Field(
        False,
        description="Used in shuffled quizzes: keep this option at its authored position",
    )


class FormContent(BaseBaseContentModel, content_type=ContentType.FORM_CONTENT):
    content: str = Field(..., description="Text")
    when: Condition | None = Field(None, description=WHEN_DESCRIPTION)
    group: str | None = Field(None, max_length=100, description=GROUP_DESCRIPTION)
    _group_is_clean = field_validator("group")(_check_group)


# ---------------------------------------------------------------------------
# Hand-ported mirror of freedom_ls/form_engine/typed_answers.py.
#
# Not a bundled copy of a schema module like the rest of this file. The rule below is
# `question_bounds_error`, which lives in typed_answers.py and is shared by the pydantic
# schema and `FormQuestion.clean()`. Without it this validator passes content that
# content_save rejects: decimal_places on a short_text question, an unparseable date
# bound, min/max on a checkboxes question.
#
# `parsed_date` down to `question_bounds_error` are a verbatim copy of typed_answers.py
# — diff them line for line on re-sync. Only `parse_date` and `parse_time` are written
# here; the originals are django.utils.dateparse's, and this file imports no Django.
# ---------------------------------------------------------------------------

# Django 6.0 `dateparse` transcribed, quirks included. `date.fromisoformat` alone would
# reject the non-zero-padded `2010-1-1` that content_save accepts, so this validator
# would fail content that saves cleanly — the exact bug class the bundle exists to
# avoid. The permissive regex fallback is what buys that back. Two behaviours the
# callers below depend on: a malformed string returns None, and a well-formed but
# impossible date like `2025-02-30` raises ValueError. Written out positionally rather
# than Django's `**kw` splat, which mypy rejects; the results are identical.
#
# Both stand-ins delegate to `fromisoformat`, whose accepted grammar widened in Python
# 3.11. This file already requires 3.11+ (StrEnum), so that is not a new constraint —
# but it is now a semantic one rather than a syntactic one.
_DATE_RE = re.compile(r"(?P<year>\d{4})-(?P<month>\d{1,2})-(?P<day>\d{1,2})$")

_TIME_RE = re.compile(
    r"(?P<hour>\d{1,2}):(?P<minute>\d{1,2})"
    r"(?::(?P<second>\d{1,2})(?:[.,](?P<microsecond>\d{1,6})\d{0,6})?)?$"
)


def parse_date(value: str) -> date | None:
    """Stand-in for `django.utils.dateparse.parse_date`."""
    try:
        return date.fromisoformat(value)
    except ValueError:
        match = _DATE_RE.match(value)
        if match is None:
            return None
        return date(int(match["year"]), int(match["month"]), int(match["day"]))


def parse_time(value: str) -> time | None:
    """Stand-in for `django.utils.dateparse.parse_time`.

    An aware time is never useful here, so any offset `fromisoformat` picked up is
    dropped, exactly as the Django original does.
    """
    try:
        return time.fromisoformat(value).replace(tzinfo=None)
    except ValueError:
        match = _TIME_RE.match(value)
        if match is None:
            return None
        microsecond = match["microsecond"]
        return time(
            int(match["hour"]),
            int(match["minute"]),
            int(match["second"] or 0),
            int(microsecond.ljust(6, "0")) if microsecond else 0,
        )


def parsed_date(text: str) -> date | None:
    """`text` as a date, or None when it does not parse.

    `dateparse.parse_date` returns None for a malformed string like "banana"
    but raises `ValueError` for a well-formed, impossible one like
    "2025-02-30". Catching it here means both failures reach the same `None`
    branch in every caller.
    """
    try:
        return parse_date(text)
    except ValueError:
        return None


def parsed_time(text: str) -> time | None:
    """`text` as a time, or None when it does not parse. See `parsed_date`."""
    try:
        return parse_time(text)
    except ValueError:
        return None


# HTML's "valid floating-point number" grammar, so the server accepts exactly
# what `<input type="number">` submits and no more. `int()` takes `1_0` and
# surrounding whitespace; `Decimal()` takes those plus `nan` and `Infinity`.
# None of them can be typed into a number input, so none may reach a stored
# answer either.
_NUMBER = re.compile(r"-?\d+(\.\d+)?([eE][+-]?\d+)?")


def parsed_number(text: str) -> Decimal | None:
    """`text` as a number, or None when it does not parse."""
    if not _NUMBER.fullmatch(text):
        return None
    return Decimal(text)


def decimal_places_used(value: Decimal) -> int:
    """How many decimal places `value` is written to.

    Normalised first, so `7.50` counts as one place rather than two -- it is
    the same number as `7.5`, and counting the written zero would reject a
    value the question's own limit allows.
    """
    exponent = value.normalize().as_tuple().exponent
    # A non-integer exponent is NaN or Infinity, which `parsed_number` refuses.
    if not isinstance(exponent, int):
        return 0
    return max(0, -exponent)


# A time bound has to be written HH:MM, with seconds optional. Anything else
# that `parse_time` happens to accept — a bare "1020" from an unquoted YAML
# time — means a different time than the author wrote.
_TIME_BOUND = re.compile(r"\d{1,2}:\d{2}(:\d{2})?")


def question_bounds_error(
    question_type: str, min_text: str, max_text: str, decimal_places: int
) -> str | None:
    """Why this question's `min`, `max` and `decimal_places` do not go together.

    Shared by the pydantic schema, which judges an authored content file, and
    `FormQuestion.clean()`, which judges the admin. A bound set by hand is then
    held to the same rule as one written in YAML, and neither route can leave
    an unparseable bound sitting inert in the page's HTML.
    """
    if decimal_places and question_type != QuestionType.NUMBER:
        return f"decimal_places is only valid on number questions, not {question_type}"

    if not min_text and not max_text:
        return None

    parsers: dict[str, Callable[[str], date | time | Decimal | None]] = {
        QuestionType.DATE: parsed_date,
        QuestionType.TIME: parsed_time,
        QuestionType.NUMBER: parsed_number,
    }
    parse = parsers.get(question_type)
    if parse is None:
        return (
            f"min/max are only valid on date, time or number questions, "
            f"not {question_type}"
        )

    for name, bound in (("min", min_text), ("max", max_text)):
        if not bound:
            continue
        value = parse(bound)
        if value is None:
            return f'{name} "{bound}" is not a valid {question_type}'
        if question_type == QuestionType.TIME and not _TIME_BOUND.fullmatch(bound):
            return (
                f'{name} "{bound}" is not written as HH:MM — quote it in the '
                f"YAML, or it is read as a number"
            )
        if isinstance(value, Decimal) and decimal_places_used(value) > decimal_places:
            return f'{name} "{bound}" has more decimal places than this question allows'
    return None


class FormQuestion(BaseBaseContentModel, content_type=ContentType.FORM_QUESTION):
    """
    A question in a form page.

    example:
    ```
    question: Can your child tolerate looking at and being near a variety of foods?
    type: multiple_choice
    required: True
    category: SEE - Visual Tolerance
    options:
        - text: Refuses to look at or be near unfamiliar foods
          value: 1
        - text: Will look at but shows distress with unfamiliar foods nearby
          value: 2
        - text: Tolerates looking at various foods but won't interact
          value: 3
        - text: Comfortable with various foods visually, some interaction
          value: 4
        - text: No visual food aversions; curious about all foods
          value: 5
    ```
    """

    question: str = Field(..., description="The question text")
    slug: str | None = Field(
        None,
        pattern=r"^[a-z0-9_]+$",
        max_length=100,
        description=(
            "Reference name other pages' `when` uses to name this question. "
            "Lowercase letters, digits and underscores; unique within the form"
        ),
    )
    when: Condition | None = Field(None, description=WHEN_DESCRIPTION)
    group: str | None = Field(None, max_length=100, description=GROUP_DESCRIPTION)
    _group_is_clean = field_validator("group")(_check_group)
    sections: list[Path] | None = Field(None, description=SECTIONS_DESCRIPTION)
    _sections_not_bare = field_validator("sections", mode="before")(
        _reject_bare_sections
    )
    type: QuestionType = Field(
        ...,
        description=(
            "Question type (multiple_choice, checkboxes, short_text, long_text, "
            "number, file_upload, date, time, email, url, phone, dropdown)"
        ),
    )
    required: bool = Field(True, description="Whether the question is required")
    category: str | None = Field(None, description="Question category")
    options: list[QuestionOption] | None = Field(
        None, description="Options for multiple choice questions"
    )
    explanation: str | None = Field(
        None,
        description=(
            "Markdown shown after the question is answered in revision: why the "
            "correct answer is correct. Never refer to an option by its letter or "
            "position, because options are shuffled."
        ),
    )
    min: str = Field(
        "",
        description=(
            "Inclusive lower bound for a date, time or number question "
            "(YYYY-MM-DD, HH:MM, or a plain number)"
        ),
    )
    max: str = Field(
        "",
        description=(
            "Inclusive upper bound for a date, time or number question "
            "(YYYY-MM-DD, HH:MM, or a plain number)"
        ),
    )
    decimal_places: int = Field(
        0,
        ge=0,
        description=(
            "How many decimal places a number answer may be written to. "
            "0, the default, is whole numbers only"
        ),
    )

    @field_validator("min", "max", mode="before")
    @classmethod
    def _coerce_bound_to_str(cls, value: object) -> str:
        """`yaml.safe_load` resolves an unquoted `min: 0` to an int and an
        unquoted `min: 1930-01-01` to a `datetime.date`. Both must arrive as
        str: the model field is a `CharField`, and `extra="forbid"` means the
        two sides have to line up exactly.
        """
        if value is None:
            return ""
        return str(value)

    @model_validator(mode="after")
    def validate_bounds(self) -> "FormQuestion":
        """`min`, `max` and `decimal_places` only mean anything on the types
        that have an order, and only when they parse as that type.

        The rule itself lives in `typed_answers.question_bounds_error`, shared
        with `FormQuestion.clean()`, so an authoring mistake is judged the same
        way wherever it is made. What this validator adds is the file name: an
        author finds out at `content_save`, with the file called out, rather
        than leaving a respondent to discover it.
        """
        error = question_bounds_error(
            self.type, self.min, self.max, self.decimal_places
        )
        if error is not None:
            raise ValueError(f"{error} (in {self.file_path})")
        return self


# SCHEMAS is automatically built via __init_subclass__
SCHEMAS = BaseContentModel._registry
