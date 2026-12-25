"""Tests for the content schemas that validate authored markdown and YAML."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError
from pydantic_core import ErrorDetails

from django.test import override_settings
from django.utils.text import slugify as django_slugify

from freedom_ls.content_engine.schema import (
    Article,
    Child,
    Course,
    CourseCategories,
    CourseCategoryEntry,
    CoursePart,
    DiscountedPrice,
    FixedPrice,
    OnRequestPrice,
    PartChildDueDate,
    RangePrice,
    ReferenceEntry,
    Topic,
    slugify,
)
from freedom_ls.content_engine.validate import parse_single_file

# Validation of the ARTICLE schema: slug derivation and rejected fields.


def _article(file_path: str, **overrides: object) -> Article:
    fields: dict[str, object] = {
        "content_type": "ARTICLE",
        "title": "My Article",
        "published_on": date(2026, 1, 2),
        "file_path": Path(file_path),
    }
    fields.update(overrides)
    return Article.model_validate(fields)


def test_slug_defaults_to_the_file_stem():
    article = _article("blog/1. My Article.md")

    assert article.slug == "1-my-article"


def test_slug_defaults_to_the_parent_directory_for_content_md():
    article = _article("blog/Launch Day/content.md")

    assert article.slug == "launch-day"


def test_a_written_slug_is_kept():
    article = _article("blog/whatever.md", slug="kept_slug")

    assert article.slug == "kept_slug"


def test_a_written_bad_slug_is_rejected_naming_the_file():
    with pytest.raises(ValidationError, match=r"blog/bad\.md"):
        _article("blog/bad.md", slug="bad slug!")


def test_a_written_bad_slug_error_is_located_at_the_slug_field():
    with pytest.raises(ValidationError) as excinfo:
        _article("blog/bad.md", slug="bad slug!")

    assert excinfo.value.errors()[0]["loc"] == ("slug",)


def test_a_derived_empty_slug_is_rejected_naming_the_file():
    with pytest.raises(ValidationError) as excinfo:
        _article("blog/!!!.md")

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("invalid_derived_slug", ())
    assert "blog/!!!.md" in error["msg"]


def test_published_on_is_required():
    with pytest.raises(ValidationError) as excinfo:
        Article.model_validate(
            {
                "content_type": "ARTICLE",
                "title": "No date",
                "file_path": Path("blog/no-date.md"),
            }
        )

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("missing", ("published_on",))


def test_coming_soon_visibility_is_rejected_naming_the_allowed_values():
    with pytest.raises(ValidationError) as excinfo:
        _article("blog/soon.md", visibility="coming_soon")

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("enum", ("visibility",))
    assert "published" in error["msg"]
    assert "hidden" in error["msg"]


def test_category_is_rejected_on_an_article():
    with pytest.raises(ValidationError) as excinfo:
        _article("blog/x.md", category="something")

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("value_error", ("category",))


def test_image_with_alt_text_is_accepted():
    article = _article("blog/x.md", image="photo.png", image_alt="A grey square")

    assert (article.image, article.image_alt) == ("photo.png", "A grey square")


def test_image_without_alt_text_is_rejected_naming_the_file():
    with pytest.raises(ValidationError) as excinfo:
        _article("blog/x.md", image="photo.png")

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("image_without_alt", ())
    assert "blog/x.md" in error["msg"]


def test_empty_alt_text_marks_the_image_decorative_and_is_accepted():
    article = _article("blog/x.md", image="photo.png", image_alt="")

    assert article.image_alt == ""


def test_empty_image_needs_no_alt_text():
    article = _article("blog/x.md", image="")

    assert not article.image


@pytest.mark.parametrize(
    "value",
    [
        "1. My Article",
        "Hello, World!",
        "  Spaced  out  ",
        "Café Déjà Vu",
        "a_b-c",
        "!!!",
    ],
)
def test_slugify_matches_djangos(value: str):
    assert slugify(value) == django_slugify(value, allow_unicode=True)


def test_slugify_numbered_title():
    assert slugify("1. My Article") == "1-my-article"


# The authored COURSE_CATEGORIES declaration and the Course schema's two replacement keys.


def _course_categories(**overrides):
    data = {
        "content_type": "COURSE_CATEGORIES",
        "file_path": Path("course_categories.yaml"),
        "categories": [
            {
                "slug": "start-here",
                "title": "Start here",
                "description": "New? Begin with these.",
                "show_on_dashboard": True,
            },
            {
                "slug": "technical",
                "title": "Technical",
                "description": "Hands-on, tool-specific courses.",
            },
        ],
    }
    data.update(overrides)
    return data


def _course(**overrides):
    data = {
        "content_type": "COURSE",
        "file_path": Path("courses/demo/course.md"),
        "title": "Demo course",
    }
    data.update(overrides)
    return data


def test_course_categories_declaration_validates():
    declaration = CourseCategories.model_validate(_course_categories())

    assert [entry.slug for entry in declaration.categories] == [
        "start-here",
        "technical",
    ]


def test_show_on_dashboard_defaults_to_true():
    declaration = CourseCategories.model_validate(_course_categories())

    assert declaration.categories[1].show_on_dashboard is True


def test_course_single_category_shorthand_validates():
    course = Course.model_validate(_course(categories=["technical"]))

    assert course.categories == ["technical"]
    assert course.dashboard_category is None


def test_course_multiple_categories_with_explicit_dashboard_category_validates():
    course = Course.model_validate(
        _course(categories=["technical", "start-here"], dashboard_category="technical")
    )

    assert course.categories == ["technical", "start-here"]
    assert course.dashboard_category == "technical"


def test_shared_with_beside_organisations_is_accepted():
    course = Course.model_validate(
        _course(organisations=["northwind"], shared_with=["harbour"])
    )

    assert course.shared_with == ["harbour"]


@pytest.mark.parametrize(
    ("overrides", "error_type", "named"),
    [
        ({"shared_with": ["harbour"]}, "shared_with_without_organisations", ""),
        (
            {"organisations": ["northwind"], "shared_with": ["northwind"]},
            "shared_with_names_owner",
            "northwind",
        ),
        (
            {"organisations": ["northwind"], "shared_with": ["harbour", "harbour"]},
            "shared_with_repeats",
            "harbour",
        ),
    ],
    ids=["no_owner", "names_an_owner", "repeated"],
)
def test_bad_shared_with_is_rejected_naming_the_file(overrides, error_type, named):
    with pytest.raises(ValidationError) as exc_info:
        Course.model_validate(_course(**overrides))

    error = exc_info.value.errors()[0]
    assert (error["type"], error["loc"]) == (error_type, ())
    assert named in error["msg"]
    assert "courses/demo/course.md" in error["msg"]


def test_retired_category_key_fails_naming_both_replacements():
    with pytest.raises(ValidationError) as exc_info:
        Course.model_validate(_course(category="Technical"))

    error = exc_info.value.errors()[0]
    assert (error["type"], error["loc"]) == ("value_error", ("category",))
    assert "categories" in error["msg"]
    assert "dashboard_category" in error["msg"]


def test_duplicate_slug_fails_naming_slug_and_file():
    categories = _course_categories()
    categories["categories"].append({"slug": "start-here", "title": "Start here again"})

    with pytest.raises(ValidationError) as exc_info:
        CourseCategories.model_validate(categories)

    error = exc_info.value.errors()[0]
    assert error["type"] == "duplicate_category_slug"
    assert "start-here" in error["msg"]
    assert "course_categories.yaml" in error["msg"]


def test_duplicate_uuid_fails_naming_uuid_and_both_slugs():
    categories = _course_categories()
    shared_uuid = "5c1f0a3e-7c2b-4a91-9f0d-2d6a1b83e4c7"
    categories["categories"][0]["uuid"] = shared_uuid
    categories["categories"][1]["uuid"] = shared_uuid

    with pytest.raises(ValidationError) as exc_info:
        CourseCategories.model_validate(categories)

    error = exc_info.value.errors()[0]
    assert error["type"] == "duplicate_category_uuid"
    assert shared_uuid in error["msg"]
    assert "start-here" in error["msg"]
    assert "technical" in error["msg"]


def test_invalid_slug_fails_naming_slug_and_file():
    categories = _course_categories()
    categories["categories"][0]["slug"] = "bad slug!"

    with pytest.raises(ValidationError) as exc_info:
        CourseCategories.model_validate(categories)

    error = exc_info.value.errors()[0]
    assert error["type"] == "invalid_category_slug"
    assert "bad slug!" in error["msg"]
    assert "course_categories.yaml" in error["msg"]


def test_reserved_slug_fails_naming_slug_and_reserved_set():
    categories = _course_categories()
    categories["categories"][0]["slug"] = "available"

    with pytest.raises(ValidationError) as exc_info:
        CourseCategories.model_validate(categories)

    error = exc_info.value.errors()[0]
    assert error["type"] == "reserved_category_slug"
    assert "available" in error["msg"]
    assert "recommended" in error["msg"]  # part of the reserved set listed


def test_resolve_dashboard_category_returns_explicit_value():
    course = Course.model_validate(
        _course(categories=["technical", "start-here"], dashboard_category="technical")
    )

    assert course.resolve_dashboard_category() == "technical"


def test_resolve_dashboard_category_resolves_single_entry_shorthand():
    course = Course.model_validate(_course(categories=["technical"]))

    assert course.resolve_dashboard_category() == "technical"


def test_resolve_dashboard_category_is_none_with_no_categories():
    course = Course.model_validate(_course())

    assert course.resolve_dashboard_category() is None


def test_resolve_dashboard_category_is_none_with_multiple_categories_and_no_explicit_choice():
    course = Course.model_validate(_course(categories=["technical", "start-here"]))

    assert course.resolve_dashboard_category() is None


def test_course_categories_entry_forbids_unknown_keys():
    with pytest.raises(ValidationError):
        CourseCategoryEntry.model_validate(
            {"slug": "technical", "title": "Technical", "unexpected": "oops"}
        )


# Tests for the `price:` frontmatter field on the Course content schema.


def _parse_refusal(path: Path) -> ErrorDetails:
    """The first schema error behind a file's refusal, which names that file."""
    with pytest.raises(ValueError, match=re.escape(str(path))) as excinfo:
        parse_single_file(path)

    cause = excinfo.value.__cause__
    assert isinstance(cause, ValidationError)
    return cause.errors()[0]


def test_fixed_price_parses_from_frontmatter(make_temp_file) -> None:
    content = """---
content_type: COURSE
title: Fixed Price Course
price:
  kind: fixed
  amount: "1499.00"
  currency: ZAR
---
"""
    temp_file = make_temp_file(".md", content)
    (item,) = parse_single_file(temp_file)

    assert isinstance(item.price, FixedPrice)
    assert item.price.kind == "fixed"
    assert item.price.amount == Decimal("1499.00")
    assert item.price.currency == "ZAR"


def test_range_price_parses_from_frontmatter(make_temp_file) -> None:
    content = """---
content_type: COURSE
title: Range Price Course
price:
  kind: range
  low_amount: "1200.00"
  high_amount: "3000.00"
  currency: ZAR
---
"""
    temp_file = make_temp_file(".md", content)
    (item,) = parse_single_file(temp_file)

    assert isinstance(item.price, RangePrice)
    assert item.price.low_amount == Decimal("1200.00")
    assert item.price.high_amount == Decimal("3000.00")


def test_open_ended_range_price_parses_from_frontmatter(make_temp_file) -> None:
    content = """---
content_type: COURSE
title: Open Range Price Course
price:
  kind: range
  low_amount: "500.00"
  currency: ZAR
---
"""
    temp_file = make_temp_file(".md", content)
    (item,) = parse_single_file(temp_file)

    assert isinstance(item.price, RangePrice)
    assert item.price.low_amount == Decimal("500.00")
    assert item.price.high_amount is None


def test_discounted_price_parses_from_frontmatter(make_temp_file) -> None:
    content = """---
content_type: COURSE
title: Discounted Price Course
price:
  kind: discounted
  amount: "1499.00"
  sale_amount: "999.00"
  sale_ends_on: 2026-12-31
  currency: ZAR
  tax_note: incl. VAT
---
"""
    temp_file = make_temp_file(".md", content)
    (item,) = parse_single_file(temp_file)

    assert isinstance(item.price, DiscountedPrice)
    assert item.price.sale_amount == Decimal("999.00")
    assert item.price.sale_ends_on == date(2026, 12, 31)
    assert item.price.tax_note == "incl. VAT"


def test_on_request_price_parses_from_frontmatter(make_temp_file) -> None:
    content = """---
content_type: COURSE
title: On Request Price Course
price:
  kind: on_request
---
"""
    temp_file = make_temp_file(".md", content)
    (item,) = parse_single_file(temp_file)

    assert isinstance(item.price, OnRequestPrice)
    assert item.price.kind == "on_request"


def test_absent_price_key_is_none(make_temp_file) -> None:
    content = """---
content_type: COURSE
title: No Price Course
---
"""
    temp_file = make_temp_file(".md", content)
    (item,) = parse_single_file(temp_file)

    assert item.price is None


# ---------------------------------------------------------------------------
# Validation rules
# ---------------------------------------------------------------------------


def test_bare_number_amount_is_rejected(make_temp_file) -> None:
    content = """---
content_type: COURSE
title: Unquoted Amount Course
price:
  kind: fixed
  amount: 1499.00
  currency: ZAR
---
"""
    temp_file = make_temp_file(".md", content)

    error = _parse_refusal(temp_file)

    assert (error["type"], error["loc"]) == (
        "value_error",
        ("price", "fixed", "amount"),
    )


def test_unknown_kind_gives_union_tag_invalid(make_temp_file) -> None:
    content = """---
content_type: COURSE
title: Unknown Kind Course
price:
  kind: subscription
  amount: "1499.00"
---
"""
    temp_file = make_temp_file(".md", content)

    error = _parse_refusal(temp_file)

    assert (error["type"], error["loc"]) == ("union_tag_invalid", ("price",))


def test_extra_key_on_a_kind_is_rejected(make_temp_file) -> None:
    content = """---
content_type: COURSE
title: Extra Key Course
price:
  kind: fixed
  amount: "1499.00"
  currency: ZAR
  frobnicate: true
---
"""
    temp_file = make_temp_file(".md", content)

    error = _parse_refusal(temp_file)

    assert (error["type"], error["loc"]) == (
        "extra_forbidden",
        ("price", "fixed", "frobnicate"),
    )


def test_currency_on_on_request_is_rejected(make_temp_file) -> None:
    content = """---
content_type: COURSE
title: On Request With Currency Course
price:
  kind: on_request
  currency: ZAR
---
"""
    temp_file = make_temp_file(".md", content)

    error = _parse_refusal(temp_file)

    assert (error["type"], error["loc"]) == (
        "extra_forbidden",
        ("price", "on_request", "currency"),
    )


@override_settings(DEFAULT_CURRENCY=None)
def test_decimal_places_check_is_skipped_with_no_currency_and_no_default(
    make_temp_file,
) -> None:
    """An amount with three decimal places and no currency anywhere passes.

    `price_errors` only checks decimal places against a currency it can look
    up the precision for; with no `currency:` and `DEFAULT_CURRENCY` unset,
    that half of the rule is skipped.
    """
    content = """---
content_type: COURSE
title: No Currency Course
price:
  kind: fixed
  amount: "1499.123"
---
"""
    temp_file = make_temp_file(".md", content)
    (item,) = parse_single_file(temp_file)

    assert item.price.amount == Decimal("1499.123")


@override_settings(DEFAULT_CURRENCY="JPY")
def test_decimal_places_check_uses_the_default_currency_when_absent(
    make_temp_file,
) -> None:
    """A JPY amount with a fractional yen fails even though `currency:` is absent."""
    content = """---
content_type: COURSE
title: Default Currency Course
price:
  kind: fixed
  amount: "1500.50"
---
"""
    temp_file = make_temp_file(".md", content)

    error = _parse_refusal(temp_file)

    assert (error["type"], error["loc"]) == ("value_error", ("price", "fixed"))
    assert "amount:" in error["msg"]


def test_amount_too_large_for_the_column_fails_validation(make_temp_file) -> None:
    content = """---
content_type: COURSE
title: Too Large Course
price:
  kind: fixed
  amount: "1000000000"
  currency: IDR
---
"""
    temp_file = make_temp_file(".md", content)

    error = _parse_refusal(temp_file)

    assert (error["type"], error["loc"]) == ("value_error", ("price", "fixed"))
    assert "amount:" in error["msg"]


# A course names the form its applicants fill in inside its `access_config`, as a
# path relative to its own `course.md`. The schema carries the config through
# untouched; the access backend validates the key and the loader resolves the path.


def _course_data(**extra: object) -> dict[str, object]:
    return {
        "content_type": "COURSE",
        "file_path": "courses/data-science/course.md",
        "title": "Data science",
        **extra,
    }


def test_a_course_with_a_valid_slug_validates():
    course = Course.model_validate(_course_data(slug="data-science_101"))

    assert course.slug == "data-science_101"


def test_a_course_with_an_invalid_slug_is_rejected_naming_a_course_slug():
    with pytest.raises(ValidationError) as excinfo:
        Course.model_validate(_course_data(slug="bad slug!"))

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("value_error", ("slug",))
    assert "course slug" in error["msg"]
    assert "'bad slug!'" in error["msg"]


def test_a_course_may_name_an_application_form():
    course = Course.model_validate(
        _course_data(
            access_config={
                "access_type": "application_gated",
                "application_form": "../forms/application/form.md",
            }
        )
    )

    assert course.access_config == {
        "access_type": "application_gated",
        "application_form": "../forms/application/form.md",
    }


def test_a_course_need_not_name_an_application_form():
    course = Course.model_validate(_course_data())

    assert course.access_config is None


def test_a_top_level_application_form_is_refused():
    """The key belongs under access_config. `extra="forbid"` is what stops the
    older top-level spelling being silently ignored.
    """
    with pytest.raises(ValidationError):
        Course.model_validate(_course_data(application_form="../forms/form.md"))


def test_an_unknown_key_is_still_refused():
    """`extra="forbid"` is what turns an author's typo into a load failure rather
    than a silently ignored line.
    """
    with pytest.raises(ValidationError):
        Course.model_validate(_course_data(aplication_form="../forms/form.md"))


# Course.access_config on the content schema.


def test_course_schema_access_config_defaults_to_none():
    """Course schema access_config defaults to None when absent."""
    schema = Course.model_validate(
        {
            "content_type": "COURSE",
            "file_path": "test/course.yaml",
            "title": "Test Course",
        }
    )
    assert schema.access_config is None


# time_limit_days on a course file.


def _timed_course(**overrides: object) -> Course:
    fields: dict[str, object] = {
        "content_type": "COURSE",
        "title": "Timed course",
        "file_path": Path("timed/course.md"),
    }
    fields.update(overrides)
    return Course.model_validate(fields)


def test_time_limit_days_accepts_a_whole_number_of_days() -> None:
    assert _timed_course(time_limit_days=90).time_limit_days == 90


@pytest.mark.parametrize("value", [0, -5, "90", 1.5])
def test_time_limit_days_rejects_what_is_not_a_positive_integer(value: object) -> None:
    with pytest.raises(ValidationError) as excinfo:
        _timed_course(time_limit_days=value)

    assert excinfo.value.errors()[0]["loc"] == ("time_limit_days",)


def test_a_topic_file_carries_due_date_fields() -> None:
    topic = Topic.model_validate(
        {
            "content_type": "TOPIC",
            "title": "Intro",
            "file_path": Path("timed/intro.md"),
            "due_date": date(2026, 3, 14),
            "due_time": "17:00",
        }
    )

    assert topic.due_date == date(2026, 3, 14)


def _presence_topic(**fields: object) -> Topic:
    return Topic.model_validate(
        {
            "content_type": "TOPIC",
            "title": "Intro",
            "file_path": Path("timed/intro.md"),
            **fields,
        }
    )


def test_a_topic_file_carries_a_presence_rule() -> None:
    topic = _presence_topic(
        presence_timeout_seconds=150,
        presence_warning_seconds=30,
        presence_exit="logout",
    )

    assert (
        topic.presence_timeout_seconds,
        topic.presence_warning_seconds,
        topic.presence_exit,
    ) == (150, 30, "logout")


def test_a_topic_without_a_presence_rule_leaves_its_keys_unset() -> None:
    topic = _presence_topic()

    assert topic.presence_timeout_seconds is None


def test_a_topic_refuses_an_inconsistent_presence_rule() -> None:
    with pytest.raises(ValidationError) as excinfo:
        _presence_topic(presence_warning_seconds=30)

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("presence_rule_without_timeout", ())
    assert "timed/intro.md" in error["msg"]


def test_a_topic_file_carries_a_minimum_learning_time() -> None:
    topic = _presence_topic(minimum_learning_minutes=5)

    assert topic.minimum_learning_minutes == 5


def test_a_topic_file_carries_the_estimated_minimum_switch() -> None:
    topic = _presence_topic(minimum_learning_estimated=True)

    assert topic.minimum_learning_estimated is True


def test_a_topic_without_a_minimum_learning_time_leaves_the_rule_off() -> None:
    topic = _presence_topic()

    assert (topic.minimum_learning_minutes, topic.minimum_learning_estimated) == (
        None,
        False,
    )


def test_a_topic_refuses_minutes_together_with_the_estimate_switch() -> None:
    with pytest.raises(ValidationError) as excinfo:
        _presence_topic(minimum_learning_minutes=5, minimum_learning_estimated=True)

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("two_minimum_learning_rules", ())
    assert "timed/intro.md" in error["msg"]


def test_course_audience_defaults_to_organisation_learners():
    course = Course.model_validate(_course())

    assert course.audience == "organisation_learners"
    assert course.organisations == []


def test_course_audience_and_organisations_validate():
    course = Course.model_validate(_course(audience="public", organisations=["acme"]))

    assert course.audience == "public"
    assert course.organisations == ["acme"]


def test_course_audience_outside_the_choices_is_rejected():
    with pytest.raises(ValidationError):
        Course.model_validate(_course(audience="everyone"))


def test_a_children_entry_accepts_due_keys() -> None:
    entry = Child.model_validate(
        {"path": "intro.md", "due_days_after_registration": 5, "due_time": "09:00"}
    )

    assert entry.due_days_after_registration == 5


def test_a_children_entry_refuses_overrides() -> None:
    with pytest.raises(ValidationError) as excinfo:
        Child.model_validate({"path": "intro.md", "overrides": {"title": "x"}})

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("extra_forbidden", ("overrides",))


@pytest.mark.parametrize(
    "fields",
    [
        {"due_date": date(2026, 3, 14)},
        {"due_days_after_registration": 5},
        {"due_days_after_registration": 5, "due_time": "09:00"},
        {"no_due_date": True},
    ],
)
def test_a_part_child_entry_accepts_one_kind_of_value(
    fields: dict[str, object],
) -> None:
    entry = PartChildDueDate.model_validate({"path": "intro.md", **fields})

    assert entry.holds_due_value()


def test_a_part_child_entry_with_no_value_is_refused_naming_its_path() -> None:
    with pytest.raises(ValidationError) as excinfo:
        PartChildDueDate.model_validate({"path": "intro.md"})

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("empty_part_child_entry", ())
    assert "intro.md" in error["msg"]


def test_a_part_child_entry_with_no_due_date_and_a_due_key_is_refused() -> None:
    with pytest.raises(ValidationError) as excinfo:
        PartChildDueDate.model_validate(
            {"path": "intro.md", "no_due_date": True, "due_days_after_registration": 2}
        )

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("no_due_date_with_due_keys", ())


def test_a_children_entry_accepts_a_nested_children_list() -> None:
    entry = Child.model_validate(
        {
            "path": "part/part.yaml",
            "children": [{"path": "intro.md", "due_days_after_registration": 5}],
        }
    )

    assert entry.children is not None
    assert entry.children[0].due_days_after_registration == 5


def test_a_course_reference_list_parses_to_reference_entries() -> None:
    course = Course.model_validate(
        _course_data(reference=[{"path": "glossary/part.yaml"}, {"path": "faq.yaml"}])
    )

    assert course.reference == [
        ReferenceEntry(path=Path("glossary/part.yaml")),
        ReferenceEntry(path=Path("faq.yaml")),
    ]


@pytest.mark.parametrize("extra", [{}, {"reference": []}])
def test_an_omitted_or_empty_reference_list_is_empty(extra: dict[str, object]) -> None:
    course = Course.model_validate(_course_data(**extra))

    assert course.reference == []


@pytest.mark.parametrize(
    "key",
    [
        "due_date",
        "due_time",
        "due_days_after_registration",
        "no_due_date",
        "children",
    ],
)
def test_a_reference_entry_with_a_due_key_or_children_is_refused_naming_the_key(
    key: str,
) -> None:
    with pytest.raises(ValidationError) as excinfo:
        ReferenceEntry.model_validate({"path": "glossary/part.yaml", key: 1})

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("value_error", ())
    assert f"{key}:" in error["msg"]


def test_a_bare_string_reference_entry_is_refused_naming_the_entry() -> None:
    with pytest.raises(ValidationError) as excinfo:
        Course.model_validate(_course_data(reference=["glossary/part.yaml"]))

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("value_error", ("reference", 0))
    assert "'glossary/part.yaml'" in error["msg"]


def test_a_reference_key_on_a_part_is_refused() -> None:
    with pytest.raises(ValidationError) as excinfo:
        CoursePart.model_validate(
            {
                "content_type": "COURSE_PART",
                "title": "Part",
                "file_path": Path("part/part.yaml"),
                "reference": [{"path": "glossary/part.yaml"}],
            }
        )

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("extra_forbidden", ("reference",))


def _presence_part(**fields: object) -> CoursePart:
    return CoursePart.model_validate(
        {
            "content_type": "COURSE_PART",
            "title": "Part",
            "file_path": Path("timed/part.yaml"),
            **fields,
        }
    )


def test_a_part_file_carries_a_minimum_learning_time() -> None:
    part = _presence_part(minimum_learning_minutes=30)

    assert part.minimum_learning_minutes == 30


def test_a_part_file_carries_the_estimated_minimum_switch() -> None:
    part = _presence_part(minimum_learning_estimated=True)

    assert part.minimum_learning_estimated is True


def test_a_part_refuses_minutes_together_with_the_estimate_switch() -> None:
    with pytest.raises(ValidationError) as excinfo:
        _presence_part(minimum_learning_minutes=5, minimum_learning_estimated=True)

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == ("two_minimum_learning_rules", ())
    assert "timed/part.yaml" in error["msg"]


def test_a_part_file_carries_a_presence_rule() -> None:
    part = _presence_part(
        presence_timeout_seconds=150,
        presence_warning_seconds=30,
        presence_exit="logout",
    )

    assert (
        part.presence_timeout_seconds,
        part.presence_warning_seconds,
        part.presence_exit,
    ) == (150, 30, "logout")


@pytest.mark.parametrize(
    "fields",
    [
        {"presence_timeout_seconds": 0},
        {"presence_timeout_seconds": 21, "presence_warning_seconds": 20},
    ],
)
def test_a_part_accepts_an_off_or_minimal_presence_rule(
    fields: dict[str, object],
) -> None:
    part = _presence_part(**fields)

    assert part.presence_timeout_seconds == fields["presence_timeout_seconds"]


@pytest.mark.parametrize(
    ("fields", "error_type", "value"),
    [
        ({"presence_warning_seconds": 30}, "presence_rule_without_timeout", ""),
        ({"presence_exit": "logout"}, "presence_rule_without_timeout", ""),
        (
            {"presence_timeout_seconds": 0, "presence_warning_seconds": 30},
            "presence_rule_while_off",
            "",
        ),
        (
            {"presence_timeout_seconds": 120, "presence_warning_seconds": 19},
            "presence_warning_too_short",
            "20",
        ),
        (
            {"presence_timeout_seconds": 120, "presence_warning_seconds": 120},
            "presence_warning_not_below_timeout",
            "120",
        ),
        ({"presence_timeout_seconds": 60}, "presence_warning_not_below_timeout", "60"),
    ],
)
def test_a_part_refuses_an_inconsistent_presence_rule(
    fields: dict[str, object], error_type: str, value: str
) -> None:
    with pytest.raises(ValidationError) as excinfo:
        _presence_part(**fields)

    error = excinfo.value.errors()[0]
    assert (error["type"], error["loc"]) == (error_type, ())
    assert value in error["msg"]
