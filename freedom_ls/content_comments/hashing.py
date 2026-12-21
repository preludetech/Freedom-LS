"""The hash of what an anchor shows, stored with each comment."""

from __future__ import annotations

import hashlib
import json

from django.db.models import prefetch_related_objects

from freedom_ls.content_comments.models import Anchor
from freedom_ls.content_engine.models import Course, CoursePart, Topic
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormQuestion,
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
        "children": [_child_source(child) for child in children],
    }


def _form_source(form: Form) -> Source:
    prefetch_related_objects(
        [form],
        "pages__text_items",
        "pages__questions__options",
    )
    pages = sorted(form.pages.all(), key=lambda page: (page.order, page.pk))
    return {
        "title": form.title,
        "subtitle": form.subtitle,
        "description": form.description,
        "content": form.content,
        "pages": [_page_source(page) for page in pages],
    }


def _source(anchor: Anchor | Course) -> Source:
    if isinstance(anchor, Form):
        return _form_source(anchor)
    if isinstance(anchor, FormPage):
        prefetch_related_objects([anchor], "text_items", "questions__options")
        return _page_source(anchor)
    if isinstance(anchor, CoursePart):
        return {
            "title": anchor.title,
            "subtitle": anchor.subtitle,
            "description": anchor.description,
        }
    if isinstance(anchor, Course | Topic):
        return {
            "title": anchor.title,
            "subtitle": anchor.subtitle,
            "description": anchor.description,
            "content": anchor.content,
        }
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
