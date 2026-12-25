"""
Schema for yaml structures like this:
"""

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Mapping
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from freedom_ls.content_base.schema import (
    DUE_DATE_FIELD_NAMES,
    BaseBaseContentModel,
    BaseContentModel,
    ContentType,
    DueDateFields,
    MarkdownContentModel,
    MinimumLearningTimeFields,
    PlacementDueDate,
    PresenceRuleFields,
    schema_refusal,
)
from freedom_ls.content_engine.prices import price_errors

# The section slugs the dashboard reserves for its built-in sections. A
# CourseCategory may not take one of these, because the slug names the
# section's query parameter and its wrapper id. The dashboard mirrors this
# set as `learner_interface.dashboard_sections.BuiltInSection` and a test
# keeps the two equal; the offline validator copies it and runs with no
# Django -- so it stays a plain module constant rather than a Django choice.
RESERVED_SECTION_SLUGS = frozenset(
    {"in-progress", "recommended", "available", "coming-soon", "history"}
)

# The character set Django's `validate_slug` accepts. Defined here rather
# than imported from Django so this module still imports with no Django
# installed, which the offline validator relies on. Always applied with
# `.fullmatch()`: `.match()`/`.search()` don't anchor the end, and would let
# something like "bad slug!" through.
SLUG_PATTERN = re.compile(r"[A-Za-z0-9_-]+")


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


class DifficultyLevel(StrEnum):
    """Course difficulty level enumeration (mirrors models.DifficultyLevel)."""

    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    ALL_LEVELS = "all_levels"


class CourseAudience(StrEnum):
    """Who may see an organisation course (mirrors models.CourseAudience)."""

    ORGANISATION_LEARNERS = "organisation_learners"
    PUBLIC = "public"


class CourseVisibility(StrEnum):
    """Course visibility lifecycle state (mirrors models.CourseVisibility)."""

    PUBLISHED = "published"
    COMING_SOON = "coming_soon"
    HIDDEN = "hidden"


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
    """`DEFAULT_CURRENCY` when the project has set one, else `""`.

    A separate function, rather than inlining the setting lookup in
    `_validate_price`, so the bundled offline validator has one line to
    patch: it has no settings, so its copy always returns `""`.
    """
    from freedom_ls.content_engine.config import config

    return config.DEFAULT_CURRENCY or ""


def _validate_price(price: FixedPrice | RangePrice | DiscountedPrice) -> None:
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
    def _validate_icon_fields(self) -> "Course":
        """Mirror the Django-side validation on the schema."""
        from django.core.exceptions import ValidationError

        from freedom_ls.content_engine.icon_validation import (
            validate_course_icon_fields,
        )

        try:
            validate_course_icon_fields(self.icon or "", self.icon_fallback or "")
        except ValidationError as exc:
            # Re-raise as a pydantic-friendly ValueError so the same content
            # validation tooling that handles other schema errors can pick
            # this up.
            raise ValueError(
                f"Invalid course icon fields in {self.file_path}: "
                f"{exc.message_dict if hasattr(exc, 'message_dict') else exc}"
            ) from exc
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
