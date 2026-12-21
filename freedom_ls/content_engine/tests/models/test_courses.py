"""Tests for the Course, CoursePart and CourseCategory models."""

from __future__ import annotations

import tempfile
import uuid
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple, cast

import pytest
import time_machine
from pytest_django.fixtures import DjangoAssertNumQueries

from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone

from freedom_ls.content_base.models import BaseContent
from freedom_ls.content_engine.factories import (
    ArticleFactory,
    ContentCollectionItemFactory,
    CourseCategoryFactory,
    CourseFactory,
    CoursePartFactory,
    FileFactory,
    TopicFactory,
)
from freedom_ls.content_engine.management.commands.content_save import (
    save_content_to_db,
    save_course,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    DifficultyLevel,
    File,
    PriceKind,
    Topic,
)
from freedom_ls.content_engine.models.courses import (
    part_holding,
    prefetch_collection_items,
)
from freedom_ls.content_engine.prices import CoursePrice
from freedom_ls.content_engine.schema import Course as CourseSchema
from freedom_ls.content_engine.validate import parse_single_file
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import Form
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.retire import retire

# CourseCategory: per-site uniqueness, Course ordering, and the dashboard_category FK.


@pytest.mark.django_db
def test_duplicate_slug_within_one_site_raises_integrity_error(mock_site_context):
    CourseCategoryFactory(slug="technical")

    with pytest.raises(IntegrityError), transaction.atomic():
        CourseCategoryFactory(slug="technical")


@pytest.mark.django_db
def test_duplicate_slug_across_two_sites_is_allowed(mock_site_context):
    CourseCategoryFactory(slug="technical")
    other_site = SiteFactory()

    second = CourseCategoryFactory(slug="technical", site=other_site)

    assert second.site == other_site


@pytest.mark.django_db
def test_courses_come_back_ordered_by_title_then_pk(mock_site_context):
    zebra = CourseFactory(title="Zebra")
    alpha_low = CourseFactory(title="Alpha", slug="alpha-1", id=uuid.UUID(int=1))
    alpha_high = CourseFactory(title="Alpha", slug="alpha-2", id=uuid.UUID(int=2))

    assert list(Course.objects.all()) == [alpha_low, alpha_high, zebra]


@pytest.mark.django_db
def test_deleting_a_category_nulls_dashboard_category_on_its_courses(
    mock_site_context,
):
    category = CourseCategoryFactory()
    course = CourseFactory(dashboard_category=category)

    category.delete()
    course.refresh_from_db()

    assert course.dashboard_category is None


# Tests for the collection_items()/collection_items_flat()/viewable_collection_items()
# trio on Course and CoursePart, and their positional relationship to the existing
# children()/children_flat()/viewable_items() accessors.


@pytest.mark.django_db
def test_viewable_collection_items_names_same_content_as_viewable_items(
    mock_site_context,
):
    """viewable_collection_items()[n].child is viewable_items()[n] at every position.

    The course player's 1-based index depends on this positional identity.
    """
    course: Course = CourseFactory(title="C", slug="c")
    part: CoursePart = CoursePartFactory(title="P", slug="p")
    inside_topic = TopicFactory(title="T1", slug="t1")
    inside_form = FormFactory(title="F1", slug="f1")
    direct_topic = TopicFactory(title="T2", slug="t2")

    course.items.create(child=part, order=0)
    part.items.create(child=inside_topic, order=0)
    part.items.create(child=inside_form, order=1)
    course.items.create(child=direct_topic, order=1)

    viewable_items = course.viewable_items()
    viewable_collection_items = course.viewable_collection_items()

    assert len(viewable_items) == len(viewable_collection_items)
    assert [ci.child for ci in viewable_collection_items] == viewable_items


@pytest.mark.django_db
def test_lesson_count_excludes_forms_and_parts(mock_site_context):
    course: Course = CourseFactory(title="C", slug="c")
    part: CoursePart = CoursePartFactory(title="P", slug="p")
    course.items.create(child=part, order=0)
    part.items.create(child=TopicFactory(title="T1", slug="t1"), order=0)
    part.items.create(child=FormFactory(title="F1", slug="f1"), order=1)
    course.items.create(child=TopicFactory(title="T2", slug="t2"), order=1)

    assert course.lesson_count() == 2


@pytest.mark.django_db
def test_includes_assessments_is_true_only_with_a_form_child(mock_site_context):
    with_form: Course = CourseFactory(title="A", slug="a")
    with_form.items.create(child=FormFactory(title="F", slug="f"), order=0)
    topics_only: Course = CourseFactory(title="B", slug="b")
    topics_only.items.create(child=TopicFactory(title="T", slug="t"), order=0)

    assert with_form.includes_assessments() is True
    assert topics_only.includes_assessments() is False


@pytest.mark.django_db
def test_children_unchanged_for_course_without_course_parts(mock_site_context):
    """children() still returns exactly the resolved children, with no CoursePart."""
    course: Course = CourseFactory(title="C", slug="c")
    topic = TopicFactory(title="T1", slug="t1")
    form = FormFactory(title="F1", slug="f1")

    course.items.create(child=topic, order=0)
    course.items.create(child=form, order=1)

    assert course.children() == [topic, form]


@pytest.mark.django_db
def test_children_unchanged_for_course_with_course_parts(mock_site_context):
    """children() still returns the top-level children only, including the CoursePart itself."""
    course: Course = CourseFactory(title="C", slug="c")
    part: CoursePart = CoursePartFactory(title="P", slug="p")
    inside_topic = TopicFactory(title="T1", slug="t1")
    direct_topic = TopicFactory(title="T2", slug="t2")

    course.items.create(child=part, order=0)
    part.items.create(child=inside_topic, order=0)
    course.items.create(child=direct_topic, order=1)

    assert course.children() == [part, direct_topic]


@pytest.mark.django_db
def test_children_flat_unchanged_for_course_with_course_parts(mock_site_context):
    """children_flat() still descends into CourseParts in order."""
    course: Course = CourseFactory(title="C", slug="c")
    part: CoursePart = CoursePartFactory(title="P", slug="p")
    inside_topic = TopicFactory(title="T1", slug="t1")
    direct_topic = TopicFactory(title="T2", slug="t2")

    course.items.create(child=part, order=0)
    part.items.create(child=inside_topic, order=0)
    course.items.create(child=direct_topic, order=1)

    assert course.children_flat() == [part, inside_topic, direct_topic]


@pytest.mark.django_db
def test_viewable_items_unchanged_for_course_with_course_parts(mock_site_context):
    """viewable_items() still excludes CourseParts, derived through the new trio."""
    course: Course = CourseFactory(title="C", slug="c")
    part: CoursePart = CoursePartFactory(title="P", slug="p")
    inside_topic = TopicFactory(title="T1", slug="t1")
    direct_topic = TopicFactory(title="T2", slug="t2")

    course.items.create(child=part, order=0)
    part.items.create(child=inside_topic, order=0)
    course.items.create(child=direct_topic, order=1)

    assert course.viewable_items() == [inside_topic, direct_topic]


@pytest.mark.django_db
def test_collection_items_memoized_issues_one_items_query(
    mock_site_context, django_assert_num_queries
):
    """Two collection_items() calls on one instance issue only one round of queries.

    A single call issues two queries: the items query itself, plus one
    prefetch_related query resolving "child" for the one content type
    present. The second collection_items() call must add none.
    """
    course: Course = CourseFactory(title="C", slug="c")
    topic = TopicFactory(title="T1", slug="t1")
    course.items.create(child=topic, order=0)

    with django_assert_num_queries(2):
        course.collection_items()
        course.collection_items()


@pytest.mark.django_db
def test_course_part_collection_items_names_same_content_as_children(
    mock_site_context,
):
    """CoursePart.collection_items()[n].child is children()[n] at every position."""
    part: CoursePart = CoursePartFactory(title="P", slug="p")
    inside_topic = TopicFactory(title="T1", slug="t1")
    inside_form = FormFactory(title="F1", slug="f1")

    part.items.create(child=inside_topic, order=0)
    part.items.create(child=inside_form, order=1)

    assert [ci.child for ci in part.collection_items()] == part.children()


# Tests for new Course fields: learning_outcomes, difficulty, estimated_duration.
#
# Display methods, and the content-save round trip of the new fields.


# ---------------------------------------------------------------------------
# display_time_limit tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("days", "expected"), [(None, ""), (1, "1 day"), (90, "90 days")]
)
def test_display_time_limit_counts_the_days(
    mock_site_context, days: int | None, expected: str
):
    course = CourseFactory(time_limit_days=days)
    assert course.display_time_limit() == expected


# ---------------------------------------------------------------------------
# display_estimated_duration tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_display_estimated_duration_when_none_returns_empty_string(mock_site_context):
    """display_estimated_duration returns '' when field is None."""
    course = CourseFactory(estimated_duration=None)
    assert course.display_estimated_duration() == ""


@pytest.mark.django_db
def test_display_estimated_duration_when_zero_returns_empty_string(mock_site_context):
    """display_estimated_duration returns '' when field is zero timedelta."""
    course = CourseFactory(estimated_duration=timedelta(0))
    assert course.display_estimated_duration() == ""


@pytest.mark.django_db
def test_display_estimated_duration_two_hours(mock_site_context):
    """display_estimated_duration formats exactly 2 hours correctly."""
    course = CourseFactory(estimated_duration=timedelta(hours=2))
    assert course.display_estimated_duration() == "~2 hours"


@pytest.mark.django_db
def test_display_estimated_duration_one_hour(mock_site_context):
    """display_estimated_duration uses singular 'hour' for exactly 1 hour."""
    course = CourseFactory(estimated_duration=timedelta(hours=1))
    assert course.display_estimated_duration() == "~1 hour"


@pytest.mark.django_db
def test_display_estimated_duration_45_minutes(mock_site_context):
    """display_estimated_duration formats 45 minutes correctly."""
    course = CourseFactory(estimated_duration=timedelta(minutes=45))
    assert course.display_estimated_duration() == "~45 min"


@pytest.mark.django_db
def test_display_estimated_duration_one_hour_thirty_minutes(mock_site_context):
    """display_estimated_duration formats 1h30m correctly."""
    course = CourseFactory(estimated_duration=timedelta(hours=1, minutes=30))
    assert course.display_estimated_duration() == "~1 hour 30 min"


# ---------------------------------------------------------------------------
# get_difficulty_display tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_get_difficulty_display_blank_returns_empty_string(mock_site_context):
    """get_difficulty_display() returns '' when difficulty is blank."""
    course = CourseFactory(difficulty="")
    assert course.get_difficulty_display() == ""


@pytest.mark.django_db
def test_get_difficulty_display_beginner_returns_label(mock_site_context):
    """get_difficulty_display() returns 'Beginner' for BEGINNER choice."""
    course = CourseFactory(difficulty=DifficultyLevel.BEGINNER)
    assert course.get_difficulty_display() == "Beginner"


@pytest.mark.django_db
def test_get_difficulty_display_all_levels_returns_label(mock_site_context):
    """get_difficulty_display() returns 'All levels' for ALL_LEVELS choice."""
    course = CourseFactory(difficulty=DifficultyLevel.ALL_LEVELS)
    assert course.get_difficulty_display() == "All levels"


# ---------------------------------------------------------------------------
# A4 - Pydantic schema / content_save round-trip tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_content_save_round_trip_difficulty_dumps_as_string(
    mock_site_context, make_temp_file
):
    """save_with_uuid accepts difficulty as a bare string value, not an enum object."""
    content = """---
content_type: COURSE
title: Course With Difficulty
uuid: aaaaaaaa-bbbb-cccc-dddd-000000000001
difficulty: beginner
---
"""
    temp_file = make_temp_file(suffix=".md", content=content)
    parsed_items = parse_single_file(temp_file)
    assert len(parsed_items) == 1
    item = parsed_items[0]

    site = mock_site_context
    save_course(item, site, temp_file.parent)

    course = Course.objects.get(title="Course With Difficulty", site=site)
    assert course.difficulty == "beginner"


@pytest.mark.django_db
def test_content_save_round_trip_estimated_duration_dumps_as_timedelta(
    mock_site_context, make_temp_file
):
    """save_with_uuid accepts estimated_duration as a timedelta (from HH:MM:SS YAML string)."""
    content = """---
content_type: COURSE
title: Course With Duration
uuid: aaaaaaaa-bbbb-cccc-dddd-000000000002
estimated_duration: "1:30:00"
---
"""
    temp_file = make_temp_file(suffix=".md", content=content)
    parsed_items = parse_single_file(temp_file)
    assert len(parsed_items) == 1
    item = parsed_items[0]

    site = mock_site_context
    save_course(item, site, temp_file.parent)

    course = Course.objects.get(title="Course With Duration", site=site)
    assert course.estimated_duration == timedelta(hours=1, minutes=30)


@pytest.mark.django_db
def test_content_save_round_trip_learning_outcomes_saves_as_list(
    mock_site_context, make_temp_file
):
    """save_with_uuid accepts learning_outcomes as a list of strings."""
    content = """---
content_type: COURSE
title: Course With Outcomes
uuid: aaaaaaaa-bbbb-cccc-dddd-000000000003
learning_outcomes:
  - Understand A
  - Recognise B
  - Author C
---
"""
    temp_file = make_temp_file(suffix=".md", content=content)
    parsed_items = parse_single_file(temp_file)
    assert len(parsed_items) == 1
    item = parsed_items[0]

    site = mock_site_context
    save_course(item, site, temp_file.parent)

    course = Course.objects.get(title="Course With Outcomes", site=site)
    assert course.learning_outcomes == ["Understand A", "Recognise B", "Author C"]


@pytest.mark.django_db
def test_content_save_round_trip_course_without_new_fields_saves_cleanly(
    mock_site_context, make_temp_file
):
    """Existing courses without the new fields save cleanly (no errors, no placeholders)."""
    content = """---
content_type: COURSE
title: Old Style Course
uuid: aaaaaaaa-bbbb-cccc-dddd-000000000004
---
"""
    temp_file = make_temp_file(suffix=".md", content=content)
    parsed_items = parse_single_file(temp_file)
    assert len(parsed_items) == 1
    item = parsed_items[0]

    site = mock_site_context
    save_course(item, site, temp_file.parent)

    course = Course.objects.get(title="Old Style Course", site=site)
    assert course.difficulty == ""
    assert course.estimated_duration is None
    assert course.learning_outcomes == []


# Tests for Course price fields, the DB constraint, clean() and current_price().


@pytest.mark.django_db
def test_fixed_price_round_trips(mock_site_context) -> None:
    course = CourseFactory(
        price_kind=PriceKind.FIXED,
        price_amount=Decimal("1499.000"),
        price_currency="ZAR",
    )
    course.refresh_from_db()

    assert course.price_kind == PriceKind.FIXED
    assert course.price_amount == Decimal("1499.000")
    assert course.price_currency == "ZAR"


@pytest.mark.django_db
def test_range_price_round_trips(mock_site_context) -> None:
    course = CourseFactory(
        price_kind=PriceKind.RANGE,
        price_low_amount=Decimal("1200.000"),
        price_high_amount=Decimal("3000.000"),
        price_currency="ZAR",
    )
    course.refresh_from_db()

    assert course.price_kind == PriceKind.RANGE
    assert course.price_low_amount == Decimal("1200.000")
    assert course.price_high_amount == Decimal("3000.000")


@pytest.mark.django_db
def test_open_ended_range_price_round_trips(mock_site_context) -> None:
    course = CourseFactory(
        price_kind=PriceKind.RANGE,
        price_low_amount=Decimal("500.000"),
        price_currency="ZAR",
    )
    course.refresh_from_db()

    assert course.price_kind == PriceKind.RANGE
    assert course.price_low_amount == Decimal("500.000")
    assert course.price_high_amount is None


@pytest.mark.django_db
def test_clean_passes_for_an_open_ended_range_price(mock_site_context) -> None:
    course = CourseFactory.build(
        price_kind=PriceKind.RANGE,
        price_low_amount=Decimal("500.000"),
        price_currency="ZAR",
    )

    course.clean()


@pytest.mark.django_db
def test_range_price_without_a_low_amount_is_rejected(mock_site_context) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        CourseFactory(
            price_kind=PriceKind.RANGE,
            price_high_amount=Decimal("500.000"),
            price_currency="ZAR",
        )


@pytest.mark.django_db
def test_discounted_price_round_trips(mock_site_context) -> None:
    course = CourseFactory(
        price_kind=PriceKind.DISCOUNTED,
        price_amount=Decimal("1499.000"),
        price_sale_amount=Decimal("999.000"),
        price_sale_ends_on=date(2026, 12, 31),
        price_currency="ZAR",
    )
    course.refresh_from_db()

    assert course.price_kind == PriceKind.DISCOUNTED
    assert course.price_amount == Decimal("1499.000")
    assert course.price_sale_amount == Decimal("999.000")
    assert course.price_sale_ends_on == date(2026, 12, 31)


# ---------------------------------------------------------------------------
# CheckConstraint: course_price_fields_match_kind
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_fixed_price_rejects_a_stray_low_amount(mock_site_context) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        CourseFactory(
            price_kind=PriceKind.FIXED,
            price_amount=Decimal("100.000"),
            price_currency="ZAR",
            price_low_amount=Decimal("50.000"),
        )


@pytest.mark.django_db
def test_fixed_price_rejects_a_non_positive_amount(mock_site_context) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        CourseFactory(
            price_kind=PriceKind.FIXED,
            price_amount=Decimal("0.000"),
            price_currency="ZAR",
        )


@pytest.mark.django_db
def test_fixed_price_rejects_a_blank_currency(mock_site_context) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        CourseFactory(
            price_kind=PriceKind.FIXED,
            price_amount=Decimal("100.000"),
            price_currency="",
        )


@pytest.mark.django_db
def test_range_price_rejects_low_not_below_high(mock_site_context) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        CourseFactory(
            price_kind=PriceKind.RANGE,
            price_low_amount=Decimal("100.000"),
            price_high_amount=Decimal("100.000"),
            price_currency="ZAR",
        )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("kind", "fields"),
    [
        (PriceKind.FIXED, {}),
        (PriceKind.DISCOUNTED, {"price_amount": Decimal("100.000")}),
        (PriceKind.DISCOUNTED, {"price_sale_amount": Decimal("50.000")}),
    ],
    ids=["fixed-no-amount", "discounted-no-sale", "discounted-no-original"],
)
def test_a_missing_required_amount_is_rejected(
    mock_site_context, kind: PriceKind, fields: dict[str, Decimal]
) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        CourseFactory(price_kind=kind, price_currency="ZAR", **fields)


@pytest.mark.django_db
def test_discounted_price_rejects_sale_not_below_original(mock_site_context) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        CourseFactory(
            price_kind=PriceKind.DISCOUNTED,
            price_amount=Decimal("100.000"),
            price_sale_amount=Decimal("100.000"),
            price_currency="ZAR",
        )


@pytest.mark.django_db
def test_on_request_price_rejects_a_stray_currency(mock_site_context) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        CourseFactory(price_kind=PriceKind.ON_REQUEST, price_currency="ZAR")


@pytest.mark.django_db
def test_no_price_rejects_a_stray_amount(mock_site_context) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        CourseFactory(price_kind="", price_amount=Decimal("100.000"))


# ---------------------------------------------------------------------------
# Course.clean()
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_clean_fills_a_blank_currency_from_the_default(mock_site_context) -> None:
    course = CourseFactory.build(
        price_kind=PriceKind.FIXED, price_amount=Decimal("100.000")
    )

    with override_settings(DEFAULT_CURRENCY="ZAR"):
        course.clean()

    assert course.price_currency == "ZAR"


@pytest.mark.django_db
def test_clean_errors_when_currency_missing_and_no_default(mock_site_context) -> None:
    course = CourseFactory.build(
        price_kind=PriceKind.FIXED, price_amount=Decimal("100.000")
    )

    with (
        override_settings(DEFAULT_CURRENCY=None),
        pytest.raises(ValidationError) as excinfo,
    ):
        course.clean()

    assert "price_currency" in excinfo.value.message_dict


@pytest.mark.django_db
def test_clean_errors_on_a_stray_field_for_the_kind(mock_site_context) -> None:
    course = CourseFactory.build(
        price_kind=PriceKind.ON_REQUEST, price_amount=Decimal("100.000")
    )

    with pytest.raises(ValidationError) as excinfo:
        course.clean()

    assert "price_amount" in excinfo.value.message_dict


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("fields", "field_name", "message"),
    [
        (
            {"price_kind": PriceKind.ON_REQUEST, "price_currency": "ZAR"},
            "price_currency",
            "Not used by an on-request price.",
        ),
        (
            {
                "price_kind": PriceKind.FIXED,
                "price_amount": Decimal("100.000"),
                "price_low_amount": Decimal("50.000"),
                "price_currency": "ZAR",
            },
            "price_low_amount",
            "Not used by a fixed price.",
        ),
        (
            {"price_kind": PriceKind.DISCOUNTED, "price_currency": "ZAR"},
            "price_amount",
            "Required for a discounted price.",
        ),
        (
            {
                "price_kind": PriceKind.DISCOUNTED,
                "price_amount": Decimal("100.000"),
                "price_sale_amount": Decimal("150.000"),
                "price_currency": "ZAR",
            },
            "price_sale_amount",
            "Must be less than the full amount.",
        ),
        (
            {
                "price_kind": PriceKind.RANGE,
                "price_low_amount": Decimal("300.000"),
                "price_high_amount": Decimal("100.000"),
                "price_currency": "ZAR",
            },
            "price_high_amount",
            "Must be greater than the low amount.",
        ),
    ],
    ids=["stray-currency", "stray-low-amount", "missing-amount", "sale", "range"],
)
def test_clean_errors_are_worded_for_the_admin(
    mock_site_context, fields: dict[str, object], field_name: str, message: str
) -> None:
    """Each error sits under its own admin input, so it names neither that
    field nor a raw kind value."""
    course = CourseFactory.build(**fields)

    with pytest.raises(ValidationError) as excinfo:
        course.clean()

    assert excinfo.value.message_dict[field_name] == [message]


@pytest.mark.django_db
def test_clean_errors_when_price_fields_set_without_a_kind(mock_site_context) -> None:
    course = CourseFactory.build(
        price_kind="", price_amount=Decimal("100.000"), price_currency="ZAR"
    )

    with pytest.raises(ValidationError) as excinfo:
        course.clean()

    assert "price_kind" in excinfo.value.message_dict


@pytest.mark.django_db
@pytest.mark.parametrize("field_name", ["price_amount", "price_low_amount"])
def test_clean_errors_when_a_zero_amount_is_set_without_a_kind(
    mock_site_context, field_name: str
) -> None:
    course = CourseFactory.build(price_kind="", **{field_name: Decimal("0")})

    with pytest.raises(ValidationError) as excinfo:
        course.clean()

    assert "price_kind" in excinfo.value.message_dict


@pytest.mark.django_db
def test_clean_passes_for_a_course_with_no_price(mock_site_context) -> None:
    course = CourseFactory.build()

    course.clean()


# ---------------------------------------------------------------------------
# Course.current_price()
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_current_price_is_none_when_no_price_is_set(mock_site_context) -> None:
    course = CourseFactory()

    assert course.current_price() is None


@pytest.mark.django_db
def test_current_price_for_a_fixed_price(mock_site_context) -> None:
    course = CourseFactory(
        price_kind=PriceKind.FIXED,
        price_amount=Decimal("1499.000"),
        price_currency="ZAR",
        price_tax_note="incl. VAT",
    )

    price = course.current_price()

    assert price == CoursePrice(
        kind=PriceKind.FIXED,
        currency="ZAR",
        amount=Decimal("1499.000"),
        tax_note="incl. VAT",
    )


@pytest.mark.django_db
def test_current_price_for_a_range_price(mock_site_context) -> None:
    course = CourseFactory(
        price_kind=PriceKind.RANGE,
        price_low_amount=Decimal("1200.000"),
        price_high_amount=Decimal("3000.000"),
        price_currency="ZAR",
    )

    price = course.current_price()

    assert price == CoursePrice(
        kind=PriceKind.RANGE,
        currency="ZAR",
        low_amount=Decimal("1200.000"),
        high_amount=Decimal("3000.000"),
    )


@pytest.mark.django_db
def test_current_price_for_on_request(mock_site_context) -> None:
    course = CourseFactory(price_kind=PriceKind.ON_REQUEST)

    price = course.current_price()

    assert price == CoursePrice(kind=PriceKind.ON_REQUEST)


@pytest.mark.django_db
def test_current_price_discount_is_live_on_the_sale_end_date(
    mock_site_context,
) -> None:
    course = CourseFactory(
        price_kind=PriceKind.DISCOUNTED,
        price_amount=Decimal("1499.000"),
        price_sale_amount=Decimal("999.000"),
        price_sale_ends_on=date(2026, 12, 31),
        price_currency="ZAR",
    )

    with time_machine.travel("2026-12-31T23:00:00Z", tick=False):
        price = course.current_price()

    assert price == CoursePrice(
        kind=PriceKind.DISCOUNTED,
        currency="ZAR",
        amount=Decimal("1499.000"),
        sale_amount=Decimal("999.000"),
        sale_ends_on=date(2026, 12, 31),
    )


@pytest.mark.django_db
def test_current_price_discount_becomes_fixed_the_day_after_it_ends(
    mock_site_context,
) -> None:
    course = CourseFactory(
        price_kind=PriceKind.DISCOUNTED,
        price_amount=Decimal("1499.000"),
        price_sale_amount=Decimal("999.000"),
        price_sale_ends_on=date(2026, 12, 31),
        price_currency="ZAR",
        price_tax_note="incl. VAT",
    )

    with time_machine.travel("2027-01-01T00:00:00Z", tick=False):
        price = course.current_price()

    assert price == CoursePrice(
        kind=PriceKind.FIXED,
        currency="ZAR",
        amount=Decimal("1499.000"),
        tax_note="incl. VAT",
    )


@pytest.mark.django_db
def test_current_price_discount_with_no_end_date_never_expires(
    mock_site_context,
) -> None:
    course = CourseFactory(
        price_kind=PriceKind.DISCOUNTED,
        price_amount=Decimal("1499.000"),
        price_sale_amount=Decimal("999.000"),
        price_currency="ZAR",
    )

    with time_machine.travel("2099-01-01T00:00:00Z", tick=False):
        price = course.current_price()

    assert price.kind == PriceKind.DISCOUNTED


@pytest.mark.django_db
def test_current_price_runs_no_queries(
    mock_site_context, django_assert_num_queries
) -> None:
    course = CourseFactory(
        price_kind=PriceKind.FIXED,
        price_amount=Decimal("1499.000"),
        price_currency="ZAR",
    )

    with django_assert_num_queries(0):
        course.current_price()


# Tests for Course.viewable_items().


@pytest.mark.django_db
def test_viewable_items_excludes_course_part_sentinels(mock_site_context):
    """viewable_items() returns only Topic/Form items in order, never CoursePart."""
    course: Course = CourseFactory(title="C", slug="c")
    part: CoursePart = CoursePartFactory(title="P", slug="p")
    inside_topic = TopicFactory(title="T1", slug="t1")
    inside_form = FormFactory(title="F1", slug="f1")
    direct_topic = TopicFactory(title="T2", slug="t2")

    course.items.create(child=part, order=0)
    part.items.create(child=inside_topic, order=0)
    part.items.create(child=inside_form, order=1)
    course.items.create(child=direct_topic, order=1)

    result = course.viewable_items()

    assert result == [inside_topic, inside_form, direct_topic]
    assert not any(isinstance(item, CoursePart) for item in result)


@pytest.mark.django_db
def test_viewable_items_matches_children_flat_filtered(mock_site_context):
    """viewable_items() preserves the relative order of children_flat() minus CourseParts."""
    course: Course = CourseFactory(title="C", slug="c")
    part: CoursePart = CoursePartFactory(title="P", slug="p")
    inside_topic = TopicFactory(title="T1", slug="t1")
    direct_topic = TopicFactory(title="T2", slug="t2")

    course.items.create(child=part, order=0)
    part.items.create(child=inside_topic, order=0)
    course.items.create(child=direct_topic, order=1)

    expected = [c for c in course.children_flat() if not isinstance(c, CoursePart)]
    assert course.viewable_items() == expected


@pytest.mark.django_db
def test_viewable_items_empty_when_only_empty_part(mock_site_context):
    """A course whose only child is an empty CoursePart returns an empty list."""
    course: Course = CourseFactory(title="C", slug="c")
    part: CoursePart = CoursePartFactory(title="P", slug="p")
    course.items.create(child=part, order=0)

    assert course.viewable_items() == []


# Tests for importing the visibility field on Course via the content pipeline.


@pytest.mark.django_db
class TestCourseVisibilityContentImport:
    """Importing a course file persists visibility through the Pydantic schema."""

    def test_import_coming_soon_persists_coming_soon(
        self, mock_site_context, make_temp_file
    ):
        """A course file with visibility: coming_soon imports as a coming_soon course."""
        content = """---
content_type: COURSE
title: Coming Soon Imported Course
uuid: bbbbbbbb-cccc-dddd-eeee-000000000001
visibility: coming_soon
---
"""
        temp_file = make_temp_file(suffix=".md", content=content)
        parsed_items = parse_single_file(temp_file)
        assert len(parsed_items) == 1

        save_course(parsed_items[0], mock_site_context, temp_file.parent)

        course = Course.objects.get(
            title="Coming Soon Imported Course", site=mock_site_context
        )
        assert course.visibility == "coming_soon"

    def test_import_hidden_persists_hidden(self, mock_site_context, make_temp_file):
        """A course file with visibility: hidden imports as a hidden course."""
        content = """---
content_type: COURSE
title: Hidden Imported Course
uuid: bbbbbbbb-cccc-dddd-eeee-000000000004
visibility: hidden
---
"""
        temp_file = make_temp_file(suffix=".md", content=content)
        parsed_items = parse_single_file(temp_file)
        assert len(parsed_items) == 1

        save_course(parsed_items[0], mock_site_context, temp_file.parent)

        course = Course.objects.get(
            title="Hidden Imported Course", site=mock_site_context
        )
        assert course.visibility == "hidden"

    def test_import_without_visibility_defaults_to_published(
        self, mock_site_context, make_temp_file
    ):
        """A course file omitting visibility defaults to published via the schema default."""
        content = """---
content_type: COURSE
title: No Visibility Imported Course
uuid: bbbbbbbb-cccc-dddd-eeee-000000000002
---
"""
        temp_file = make_temp_file(suffix=".md", content=content)
        parsed_items = parse_single_file(temp_file)
        assert len(parsed_items) == 1

        save_course(parsed_items[0], mock_site_context, temp_file.parent)

        course = Course.objects.get(
            title="No Visibility Imported Course", site=mock_site_context
        )
        assert course.visibility == "published"

    def test_import_invalid_visibility_is_rejected(self, make_temp_file):
        """A course file with an invalid visibility value is rejected by the schema."""
        content = """---
content_type: COURSE
title: Bad Visibility Course
uuid: bbbbbbbb-cccc-dddd-eeee-000000000003
visibility: nonsense
---
"""
        temp_file = make_temp_file(suffix=".md", content=content)
        with pytest.raises(ValueError, match="visibility"):
            parse_single_file(temp_file)


# Tests for the Course.table_of_contents_in_development flag.


@pytest.mark.parametrize("visibility", ["published", "coming_soon", "hidden"])
def test_schema_flag_true_is_valid_for_every_visibility(visibility: str) -> None:
    """The flag composes freely with every visibility state."""
    schema = CourseSchema.model_validate(
        {
            "content_type": "COURSE",
            "file_path": "test/course.yaml",
            "title": "In Development",
            "visibility": visibility,
            "table_of_contents_in_development": True,
        }
    )
    assert schema.table_of_contents_in_development is True


def test_schema_flag_true_is_valid_with_default_visibility() -> None:
    """Omitting visibility defaults to published, which still accepts the flag.

    This is the application-gated case: applications are open while the
    course's contents are still being written.
    """
    schema = CourseSchema.model_validate(
        {
            "content_type": "COURSE",
            "file_path": "test/course.yaml",
            "title": "Open For Applications",
            "access_config": {"access_type": "application_gated"},
            "table_of_contents_in_development": True,
        }
    )
    assert schema.visibility == "published"
    assert schema.table_of_contents_in_development is True


def test_schema_flag_defaults_to_false() -> None:
    """table_of_contents_in_development defaults to False when omitted."""
    schema = CourseSchema.model_validate(
        {
            "content_type": "COURSE",
            "file_path": "test/course.yaml",
            "title": "Default Flag Course",
        }
    )
    assert schema.table_of_contents_in_development is False


# ---------------------------------------------------------------------------
# Django model field + schema<->model reconciliation
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_content_save_persists_toc_in_development_flag(site, mock_site_context):
    """A published course carrying the flag saves without error.

    Visibility is omitted so it defaults to published -- the shape that used
    to be rejected at load time.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "in_development_course"
        course_dir.mkdir()

        (course_dir / "course.md").write_text(
            """---
content_type: COURSE
title: In Development Course
table_of_contents_in_development: true
uuid: 00000000-0000-0000-0000-000000000030
---

Body
"""
        )

        save_content_to_db(course_dir, site.name)

        course = Course.objects.get(title="In Development Course", site=site)
        assert course.table_of_contents_in_development is True


# Tests for Course.iso_estimated_duration() — ISO-8601 duration serialiser.
#
# TDD: written before the method is implemented.


@pytest.mark.django_db
def test_iso_estimated_duration_returns_empty_string_when_unset(mock_site_context):
    """iso_estimated_duration() returns '' when estimated_duration is None."""
    course = CourseFactory(estimated_duration=None)
    assert course.iso_estimated_duration() == ""


@pytest.mark.django_db
def test_iso_estimated_duration_returns_empty_string_for_zero(mock_site_context):
    """iso_estimated_duration() returns '' for a zero timedelta."""
    course = CourseFactory(estimated_duration=timedelta(0))
    assert course.iso_estimated_duration() == ""


@pytest.mark.django_db
def test_iso_estimated_duration_returns_empty_string_for_sub_minute(mock_site_context):
    """A non-zero duration under 30s rounds to 0 minutes and must return ''.

    Guards against emitting the malformed bare prefix "PT" (invalid ISO-8601),
    which would leak into the course JSON-LD timeRequired field.
    """
    course = CourseFactory(estimated_duration=timedelta(seconds=20))
    assert course.iso_estimated_duration() == ""


@pytest.mark.django_db
def test_iso_estimated_duration_returns_empty_string_for_thirty_seconds(
    mock_site_context,
):
    """30s rounds to 0 whole minutes (banker's rounding) and must return ''."""
    course = CourseFactory(estimated_duration=timedelta(seconds=30))
    assert course.iso_estimated_duration() == ""


@pytest.mark.django_db
def test_iso_estimated_duration_hours_only(mock_site_context):
    """iso_estimated_duration() returns 'PT2H' for exactly 2 hours."""
    course = CourseFactory(estimated_duration=timedelta(hours=2))
    assert course.iso_estimated_duration() == "PT2H"


@pytest.mark.django_db
def test_iso_estimated_duration_minutes_only(mock_site_context):
    """iso_estimated_duration() returns 'PT45M' for 45 minutes."""
    course = CourseFactory(estimated_duration=timedelta(minutes=45))
    assert course.iso_estimated_duration() == "PT45M"


@pytest.mark.django_db
def test_iso_estimated_duration_hours_and_minutes(mock_site_context):
    """iso_estimated_duration() returns 'PT1H30M' for 1 hour 30 minutes."""
    course = CourseFactory(estimated_duration=timedelta(hours=1, minutes=30))
    assert course.iso_estimated_duration() == "PT1H30M"


@pytest.mark.django_db
def test_iso_estimated_duration_large_duration(mock_site_context):
    """iso_estimated_duration() handles 3 hours 15 minutes correctly."""
    course = CourseFactory(estimated_duration=timedelta(hours=3, minutes=15))
    assert course.iso_estimated_duration() == "PT3H15M"


@pytest.mark.django_db
def test_single_organisation_is_none_for_a_course_with_none(mock_site_context) -> None:
    course = CourseFactory()

    assert course.single_organisation() is None


@pytest.mark.django_db
def test_single_organisation_is_none_for_a_course_with_several(
    mock_site_context,
) -> None:
    course = CourseFactory()
    course.organisations.add(OrganisationFactory(), OrganisationFactory())

    assert course.single_organisation() is None


@pytest.mark.django_db
def test_single_organisation_is_none_for_the_default_organisation_alone(
    mock_site_context,
) -> None:
    course = CourseFactory()
    course.organisations.add(get_default_organisation(mock_site_context))

    assert course.single_organisation() is None


@pytest.mark.django_db
def test_single_organisation_is_the_one_non_default_organisation(
    mock_site_context,
) -> None:
    course = CourseFactory()
    organisation = OrganisationFactory()
    course.organisations.add(organisation)

    assert course.single_organisation() == organisation


@pytest.mark.django_db
def test_single_organisation_reads_prefetched_organisations_without_a_query(
    mock_site_context, django_assert_num_queries
) -> None:
    course = CourseFactory()
    organisation = OrganisationFactory()
    course.organisations.add(organisation)
    prefetched = Course.objects.prefetch_related("organisations").get(pk=course.pk)

    with django_assert_num_queries(0):
        named = prefetched.single_organisation()

    assert named == organisation


@pytest.mark.django_db
def test_single_organisation_without_a_prefetch_gives_the_same_answer(
    mock_site_context,
) -> None:
    course = CourseFactory()
    organisation = OrganisationFactory()
    course.organisations.add(organisation)

    assert Course.objects.get(pk=course.pk).single_organisation() == organisation


def test_a_collection_item_has_a_no_due_date_flag_and_no_overrides_field() -> None:
    field_names = {field.name for field in ContentCollectionItem._meta.get_fields()}

    assert "no_due_date" in field_names
    assert "overrides" not in field_names


@pytest.mark.django_db
def test_course_owned_by_another_organisation_names_it_as_the_sharer(
    mock_site_context,
):
    viewing = OrganisationFactory(name="Harbour College")
    course = CourseFactory(title="Workplace Safety Essentials")
    course.organisations.add(OrganisationFactory(name="Northwind Logistics"))

    assert course.shared_by(viewing) == "Northwind Logistics"
    assert (
        course.label_for(viewing) == "Workplace Safety Essentials (Northwind Logistics)"
    )


@pytest.mark.django_db
def test_course_with_several_other_owners_names_all_of_them_comma_separated(
    mock_site_context,
):
    viewing = OrganisationFactory(name="Harbour College")
    course = CourseFactory(title="Safety")
    course.organisations.add(
        OrganisationFactory(name="Northwind Logistics"),
        OrganisationFactory(name="Acme Training"),
    )

    assert course.shared_by(viewing) == "Acme Training, Northwind Logistics"


@pytest.mark.django_db
def test_course_the_viewing_organisation_owns_shows_its_title_alone(
    mock_site_context,
):
    viewing = OrganisationFactory(name="Harbour College")
    course = CourseFactory(title="Safety")
    course.organisations.add(viewing, OrganisationFactory(name="Northwind Logistics"))

    assert course.shared_by(viewing) is None
    assert course.label_for(viewing) == "Safety"


@pytest.mark.django_db
def test_course_with_no_owning_organisation_shows_its_title_alone(mock_site_context):
    course = CourseFactory(title="Safety")

    assert course.shared_by(OrganisationFactory()) is None
    assert course.label_for(OrganisationFactory()) == "Safety"


@pytest.mark.django_db
def test_shared_by_reads_prefetched_organisations_without_a_query(
    mock_site_context, django_assert_num_queries
):
    viewing = OrganisationFactory()
    course = CourseFactory()
    course.organisations.add(OrganisationFactory(name="Northwind Logistics"))
    prefetched = Course.objects.prefetch_related("organisations").get(pk=course.pk)

    with django_assert_num_queries(0):
        assert prefetched.shared_by(viewing) == "Northwind Logistics"


class _Outline(NamedTuple):
    course: Course
    part: CoursePart
    before: Topic
    inside: Topic
    after: Topic
    quiz: Form


def _course_with_part_between_topics() -> _Outline:
    course: Course = CourseFactory()
    part: CoursePart = CoursePartFactory()
    before = TopicFactory()
    inside = TopicFactory()
    after = TopicFactory()
    quiz = FormFactory()
    course.items.create(child=before, order=0)
    course.items.create(child=part, order=1)
    part.items.create(child=inside, order=0)
    part.items.create(child=quiz, order=1)
    course.items.create(child=after, order=2)
    return _Outline(course, part, before, inside, after, quiz)


@pytest.mark.django_db
def test_children_flat_skips_a_retired_topic(mock_site_context: object) -> None:
    course, part, before, inside, after, quiz = _course_with_part_between_topics()
    retire(inside)

    assert course.children_flat() == [before, part, quiz, after]


@pytest.mark.django_db
def test_children_flat_skips_a_retired_part_and_the_children_under_it(
    mock_site_context: object,
) -> None:
    course, part, before, _, after, _ = _course_with_part_between_topics()
    retire(part)

    assert course.children_flat() == [before, after]


@pytest.mark.django_db
def test_viewable_items_skips_a_retired_child_and_the_children_of_a_retired_part(
    mock_site_context: object,
) -> None:
    course, part, before, _, after, _ = _course_with_part_between_topics()
    retire(part)

    assert course.viewable_items() == [before, after]


@pytest.mark.django_db
def test_lesson_count_does_not_count_a_retired_topic(mock_site_context: object) -> None:
    course, _, _, inside, _, _ = _course_with_part_between_topics()
    retire(inside)

    assert course.lesson_count() == 2


@pytest.mark.django_db
def test_includes_assessments_is_false_once_the_only_form_is_retired(
    mock_site_context: object,
) -> None:
    course, _, _, _, _, quiz = _course_with_part_between_topics()
    retire(quiz)

    assert course.includes_assessments() is False


@pytest.mark.django_db
def test_collection_items_still_returns_a_retired_child(
    mock_site_context: object,
) -> None:
    course, part, before, inside, after, quiz = _course_with_part_between_topics()
    retire(before)
    retire(inside)

    assert [item.child for item in course.collection_items()] == [before, part, after]
    assert part.children() == [inside, quiz]


@pytest.mark.django_db
def test_include_retired_returns_every_child_in_order(
    mock_site_context: object,
) -> None:
    course, part, before, inside, after, quiz = _course_with_part_between_topics()
    retire(before)
    retire(part)

    assert [item.child for item in course.collection_items_flat(True)] == [
        before,
        part,
        inside,
        quiz,
        after,
    ]
    assert course.viewable_items(include_retired=True) == [
        before,
        inside,
        quiz,
        after,
    ]


@pytest.mark.django_db
def test_children_flat_keeps_a_collection_item_whose_child_is_gone(
    mock_site_context: object,
) -> None:
    course: Course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    Topic.objects.filter(pk=topic.pk).delete()

    assert [item.child for item in course.collection_items_flat()] == [None]


RETIRABLE_FACTORIES = [
    CourseFactory,
    CourseCategoryFactory,
    ArticleFactory,
    TopicFactory,
    FileFactory,
]


@pytest.mark.django_db
def test_is_retired_follows_retired_at(mock_site_context: object) -> None:
    topic: Topic = TopicFactory()

    assert (topic.is_retired, retire(topic).is_retired) == (False, True)


@pytest.mark.django_db
@pytest.mark.parametrize("factory", RETIRABLE_FACTORIES)
def test_not_retired_returns_the_live_rows_and_leaves_out_a_retired_one(
    mock_site_context: object, factory: Callable[[], BaseContent | File]
) -> None:
    live = factory()
    retired = retire(factory())
    model = type(live)

    assert list(model.objects.not_retired()) == [live]
    assert set(model.objects.all()) == {live, retired}


@pytest.mark.django_db
def test_label_for_marks_a_retired_course_when_asked(mock_site_context: object) -> None:
    course = retire(cast(Course, CourseFactory(title="Safety")))

    assert course.label_for(OrganisationFactory(), mark_retired=True) == (
        "Safety (Retired)"
    )


@pytest.mark.django_db
def test_label_for_leaves_a_retired_course_unmarked_by_default(
    mock_site_context: object,
) -> None:
    course = retire(cast(Course, CourseFactory(title="Safety")))

    assert course.label_for(OrganisationFactory()) == "Safety"


@pytest.mark.django_db
def test_label_for_leaves_a_live_course_unmarked_when_asked(
    mock_site_context: object,
) -> None:
    course = CourseFactory(title="Safety")

    assert course.label_for(OrganisationFactory(), mark_retired=True) == "Safety"


@pytest.mark.django_db
def test_label_for_puts_the_retired_mark_after_the_owners(
    mock_site_context: object,
) -> None:
    course = cast(Course, CourseFactory(title="Safety"))
    course.organisations.add(OrganisationFactory(name="Northwind Logistics"))
    retire(course)

    assert (
        course.label_for(OrganisationFactory(), mark_retired=True)
        == "Safety (Northwind Logistics) (Retired)"
    )


# prefetch_collection_items: filling the collection_items() memo for many collections at once.


def _course_with_part(
    part_title: str,
) -> tuple[Course, CoursePart, list[Topic | Form]]:
    course: Course = CourseFactory()
    first: Topic = TopicFactory()
    part: CoursePart = CoursePartFactory(title=part_title)
    nested: Form = FormFactory()
    last: Topic = TopicFactory()
    ContentCollectionItemFactory(collection_object=course, child_object=first, order=0)
    ContentCollectionItemFactory(collection_object=course, child_object=part, order=1)
    ContentCollectionItemFactory(collection_object=part, child_object=nested, order=0)
    ContentCollectionItemFactory(collection_object=course, child_object=last, order=2)
    return course, part, [first, nested, last]


@pytest.mark.django_db
def test_a_prefetched_course_lists_its_viewable_items_without_a_query(
    mock_site_context: Site, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    course_a, _, _ = _course_with_part("Part A")
    course_b, _, _ = _course_with_part("Part B")
    prefetch_collection_items([course_a, course_b])

    with django_assert_num_queries(0):
        course_b.viewable_items()


@pytest.mark.django_db
def test_a_part_nested_in_a_prefetched_course_lists_its_items_without_a_query(
    mock_site_context: Site, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    course_a, _, _ = _course_with_part("Part A")
    course_b, _, _ = _course_with_part("Part B")
    prefetch_collection_items([course_a, course_b])
    (part,) = [
        item.child
        for item in course_a.collection_items()
        if isinstance(item.child, CoursePart)
    ]

    with django_assert_num_queries(0):
        part.collection_items()


@pytest.mark.django_db
def test_a_prefetched_course_lists_its_viewable_items_in_order(
    mock_site_context: Site,
) -> None:
    course_a, _, expected = _course_with_part("Part A")
    course_b, _, _ = _course_with_part("Part B")
    prefetch_collection_items([course_a, course_b])

    assert course_a.viewable_items() == expected


@pytest.mark.django_db
def test_a_prefetched_course_with_no_items_has_an_empty_list(
    mock_site_context: Site, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    course: Course = CourseFactory()
    prefetch_collection_items([course])

    with django_assert_num_queries(0):
        assert course.collection_items() == []


@pytest.mark.django_db
def test_part_holding_finds_each_placements_own_part(mock_site_context: object) -> None:
    course = CourseFactory()
    first_part = CoursePartFactory()
    second_part = CoursePartFactory()
    course.items.create(child=first_part, order=0)
    course.items.create(child=second_part, order=1)
    topic = TopicFactory()
    first_placement = first_part.items.create(child=topic, order=0)
    second_placement = second_part.items.create(child=topic, order=0)
    placed = Course.objects.get(pk=course.pk)

    assert (
        part_holding(placed, first_placement),
        part_holding(placed, second_placement),
    ) == (first_part, second_part)


@pytest.mark.django_db
def test_part_holding_a_course_level_placement_is_none(
    mock_site_context: object,
) -> None:
    course = CourseFactory()
    placement = course.items.create(child=TopicFactory(), order=0)

    assert part_holding(Course.objects.get(pk=course.pk), placement) is None


@pytest.mark.django_db
def test_walking_a_course_costs_the_same_queries_whatever_its_part_count(
    mock_site_context: object, django_assert_max_num_queries: DjangoAssertNumQueries
) -> None:
    course = CourseFactory()
    for number in range(8):
        part = CoursePartFactory()
        course.items.create(child=part, order=number)
        part.items.create(child=TopicFactory(), order=0)
        part.items.create(child=TopicFactory(), order=1)
    placed = Course.objects.get(pk=course.pk)

    with django_assert_max_num_queries(6):
        titles = [item.child.title for item in placed.viewable_collection_items()]

    assert len(titles) == 16


@pytest.mark.django_db
def test_viewable_items_follow_an_item_added_to_a_part_on_the_same_instance(
    mock_site_context: object,
) -> None:
    course = CourseFactory()
    part = CoursePartFactory()
    course.items.create(child=part, order=0)
    part.items.create(child=TopicFactory(), order=0)
    placed = Course.objects.get(pk=course.pk)
    assert len(placed.viewable_collection_items()) == 1

    placed_part = placed.collection_items()[0].child
    part.items.create(child=TopicFactory(), order=1)
    del placed_part._collection_items_cache

    assert len(placed.viewable_collection_items()) == 2


@pytest.mark.django_db
def test_viewable_items_drop_a_topic_retired_on_the_same_instance(
    mock_site_context: object,
) -> None:
    course = CourseFactory()
    topic = TopicFactory()
    course.items.create(child=topic, order=0)
    placed = Course.objects.get(pk=course.pk)
    assert len(placed.viewable_collection_items()) == 1

    placed.collection_items()[0].child.retired_at = timezone.now()

    assert placed.viewable_collection_items() == []
