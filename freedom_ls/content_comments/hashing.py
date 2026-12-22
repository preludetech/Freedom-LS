"""The hash of what an anchor shows, stored with each comment."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal

from django.db.models import prefetch_related_objects

from freedom_ls.content_comments.models import Anchor
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormQuestion,
    FormStrategy,
    QuestionOption,
)

type Source = dict[str, object]


def _option_source(option: QuestionOption) -> Source:
    return {
        "text": option.text,
        "correct": option.correct,
        "retired": option.is_retired,
    }


def _child_source(child: FormContent | FormQuestion) -> Source:
    if isinstance(child, FormContent):
        return {"content": child.content}
    options = sorted(child.options.all(), key=lambda option: (option.order, option.pk))
    return {
        "question": child.question,
        "explanation": child.explanation,
        "type": child.type,
        "required": child.required,
        "retired": child.is_retired,
        "options": [_option_source(option) for option in options],
    }


def _condition_source(option: QuestionOption | None) -> Source | None:
    """The answer a page depends on, as the Preview words it."""
    if option is None:
        return None
    return {"question": option.question.question, "option": option.text}


def _page_source(page: FormPage) -> Source:
    """The page's own fields, then each child in order. Retired questions and
    options are included because the Preview shows them. Children are ordered
    by `order` then pk, so two with an equal order never swap the hash."""
    children: list[FormContent | FormQuestion] = [
        *page.text_items.all(),
        *page.questions.all(),
    ]
    children.sort(key=lambda child: (child.order, child.pk))
    return {
        "title": page.title,
        "subtitle": page.subtitle,
        "description": page.description,
        "draw": page.draw,
        "condition": _condition_source(page.condition_option),
        "children": [_child_source(child) for child in children],
    }


def _quiz_settings(form: Form) -> Source | None:
    """The settings a quiz's Preview lists. No other form shows them."""
    if form.strategy != FormStrategy.QUIZ:
        return None
    return {
        "pass_percentage": form.quiz_pass_percentage,
        "max_attempts": form.max_attempts,
        "retry_wait_minutes": form.retry_wait_minutes,
        "show_incorrect": form.quiz_show_incorrect,
        "submit_on_exit": form.submit_on_exit,
        "disturbance": form.disturbance,
        "shuffle_pages": form.shuffle_pages,
        "shuffle_questions": form.shuffle_questions,
        "shuffle_options": form.shuffle_options,
    }


def _form_source(form: Form) -> Source:
    prefetch_related_objects(
        [form],
        "pages__text_items",
        "pages__questions__options",
        "pages__condition_option__question",
    )
    pages = sorted(form.pages.all(), key=lambda page: (page.order, page.pk))
    return {
        "title": form.title,
        "subtitle": form.subtitle,
        "description": form.description,
        "content": form.content,
        "time_limit_minutes": form.time_limit_minutes,
        "quiz_settings": _quiz_settings(form),
        "pages": [_page_source(page) for page in pages],
    }


def _amount(value: Decimal | None) -> str | None:
    """A price without trailing zeros: the database adds them on storing it."""
    return None if value is None else str(value.normalize())


def _course_details_source(course: Course) -> Source:
    """What the course details page shows beside the course's own text. The
    price is hashed as authored, so a sale running out is not an edit. The
    lesson count is left out: it follows from the course's items."""
    category = course.dashboard_category
    duration = course.estimated_duration
    ends_on = course.price_sale_ends_on
    return {
        "category": category.title if category and not category.is_retired else None,
        "learning_outcomes": course.learning_outcomes,
        "difficulty": course.difficulty,
        "estimated_duration": duration.total_seconds() if duration else None,
        "time_limit_days": course.time_limit_days,
        "price": {
            "kind": course.price_kind,
            "currency": course.price_currency,
            "amount": _amount(course.price_amount),
            "sale_amount": _amount(course.price_sale_amount),
            "sale_ends_on": ends_on.isoformat() if ends_on else None,
            "low_amount": _amount(course.price_low_amount),
            "high_amount": _amount(course.price_high_amount),
            "tax_note": course.price_tax_note,
        },
    }


def _source(anchor: Anchor | Course) -> Source:
    if isinstance(anchor, Form):
        return _form_source(anchor)
    if isinstance(anchor, FormPage):
        prefetch_related_objects(
            [anchor],
            "text_items",
            "questions__options",
            "condition_option__question",
        )
        return _page_source(anchor)
    if isinstance(anchor, Course | Topic):
        source: Source = {
            "title": anchor.title,
            "subtitle": anchor.subtitle,
            "description": anchor.description,
            "content": anchor.content,
        }
        if isinstance(anchor, Course):
            source["details"] = _course_details_source(anchor)
        return source
    raise TypeError(f"Cannot hash a {type(anchor).__name__}.")


def content_hash(anchor: Anchor | Course) -> str:
    """The sha256 of the anchor's source fields, as a hex digest.

    The fields are serialised as JSON with sorted keys, never concatenated,
    so moving text from one field to another changes the hash. Slugs, file
    paths, timestamps and `meta` are left out: a re-import can change them
    without changing what an educator reads.
    """
    payload = json.dumps(_source(anchor), sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()
