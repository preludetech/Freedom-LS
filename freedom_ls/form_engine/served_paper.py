"""The paper one quiz sitting is served: its pages, their children and each
question's options, in the order the learner sees them.

Written once per sitting and never changed, so the sitting can be shown and
scored the same way however the form is edited afterwards.
"""

from __future__ import annotations

import secrets
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from random import Random
from typing import cast
from uuid import UUID

from django.db.models import prefetch_related_objects

from .conditions import SERVED_TREE_LOOKUPS, FormChild, ServedPage, ServedPaper
from .live_tree import live_children, live_options, live_pages, served_pages
from .models import (
    Form,
    FormPage,
    FormProgress,
    FormQuestion,
    FormStrategy,
    QuestionOption,
    latest_versions,
)
from .units import shuffle_units


def new_seed() -> int:
    """The seed a new served paper is shuffled from. Tests patch this, never `random`."""
    return secrets.randbits(63)


def _scope_rng(seed: int, scope: str) -> Random:
    # One private generator per scope, so editing one page or question
    # leaves every other scope's order unchanged for the same seed.
    return Random(f"{seed}:{scope}")  # noqa: S311 - ordering, not security


def shuffle_with_locks[T](
    items: Sequence[T], is_locked: Callable[[T], bool], rng: Random
) -> list[T]:
    """Locked items keep their index; the rest are shuffled into the free positions.

    Shuffling everything and swapping the locked ones back would bias where
    the free items land.
    """
    free_positions = [i for i, item in enumerate(items) if not is_locked(item)]
    free_items = [items[i] for i in free_positions]
    rng.shuffle(free_items)
    result = list(items)
    for position, item in zip(free_positions, free_items, strict=True):
        result[position] = item
    return result


def _served_options(
    question: FormQuestion, form: Form, seed: int
) -> list[QuestionOption]:
    options = live_options(question)
    if not form.shuffle_options:
        return options
    return shuffle_with_locks(
        options, lambda o: o.locked, _scope_rng(seed, f"options:{question.id}")
    )


def _unit_served_count(
    unit: Sequence[FormChild], served_counts: Mapping[UUID, int]
) -> int:
    # The highest count among the unit's questions, so a group with one
    # well-worn question is not drawn ahead of a group the learner has never had.
    return max(
        (
            served_counts.get(child.id, 0)
            for child in unit
            if isinstance(child, FormQuestion)
        ),
        default=0,
    )


def _drawn_units(
    units: list[list[FormChild]],
    page: FormPage,
    seed: int,
    served_counts: Mapping[UUID, int],
) -> list[list[FormChild]]:
    """The units a sitting is served from the page, in authored order.

    Units the learner has been served least come first: every unit of the
    lowest served count, then the next, while a whole level still fits. The
    first level that does not fit is sampled at random for the remainder.

    The draw has its own generator and reads only this page's units and their
    counts, so turning a shuffle knob on or off, or editing another page,
    leaves the drawn set unchanged for the same seed. Sorting the picked
    indices keeps authored order; the page shuffle, when it is on, reorders
    afterwards. A draw above the unit count serves every unit rather than
    refusing the sitting.
    """
    if page.draw is None:
        return units
    rng = _scope_rng(seed, f"draw:{page.id}")
    levels: dict[int, list[int]] = {}
    for index, unit in enumerate(units):
        levels.setdefault(_unit_served_count(unit, served_counts), []).append(index)
    remaining = min(page.draw, len(units))
    picked: list[int] = []
    for unit_served_count in sorted(levels):
        level = levels[unit_served_count]
        if len(level) > remaining:
            # Sampling a list of indices picks the same positions as sampling
            # range(n), so a draw whose units all share one served count
            # matches a plain sample of the page's units.
            picked += rng.sample(level, remaining)
            break
        picked += level
        remaining -= len(level)
    return [units[index] for index in sorted(picked)]


def _served_children(
    page: FormPage, form: Form, seed: int, served_counts: Mapping[UUID, int]
) -> list[FormChild]:
    units = _drawn_units(shuffle_units(live_children(page)), page, seed, served_counts)
    if form.shuffle_questions:
        _scope_rng(seed, f"page:{page.id}").shuffle(units)
    return [child for unit in units for child in unit]


def build_served_paper(
    form: Form, served_counts: Mapping[UUID, int] | None = None
) -> ServedPaper:
    """The paper a sitting starting now is served, shuffled as the form's knobs say.

    `served_counts` maps a child id to how often the learner has been served
    it; drawing pages prefer the least served. Without it the draw is random.
    """
    served_counts = served_counts or {}
    prefetch_related_objects([form], *SERVED_TREE_LOOKUPS)
    seed = new_seed()
    page_rows = served_pages(form)
    if form.shuffle_pages:
        _scope_rng(seed, "pages").shuffle(page_rows)
    pages: list[ServedPage] = []
    options: dict[str, list[str]] = {}
    served_questions: list[FormQuestion] = []
    for page in page_rows:
        children = _served_children(page, form, seed, served_counts)
        pages.append({"id": str(page.id), "children": [str(c.id) for c in children]})
        for child in children:
            if isinstance(child, FormQuestion):
                served_questions.append(child)
                option_ids = [str(o.id) for o in _served_options(child, form, seed)]
                if option_ids:
                    options[str(child.id)] = option_ids
    versions = latest_versions(q.id for q in served_questions)
    # The seed drives the one-time draw and shuffle when the paper is written.
    # `random.sample` and `random.shuffle` output is not stable across Python
    # versions, so nothing rebuilds a paper from it; the stored lists are the record.
    return {
        "seed": seed,
        "pages": pages,
        "options": options,
        "versions": {
            str(q.id): str(versions[q.id].id)
            for q in served_questions
            if q.id in versions
        },
    }


def served_child_ids(served_paper: ServedPaper) -> frozenset[UUID]:
    """Every content block and question id the paper serves, on any page."""
    return frozenset(
        UUID(child_id)
        for page in served_paper["pages"]
        for child_id in page["children"]
    )


def _reached_child_ids(paper: ServedPaper, furthest_page_id: UUID) -> set[UUID]:
    """The children listed on the served paper's reached pages.

    `furthest_page_id` is the last reached page; pages are read in the
    served paper's stored order.
    """
    reached: set[UUID] = set()
    for page in paper["pages"]:
        reached.update(UUID(child_id) for child_id in page["children"])
        if page["id"] == str(furthest_page_id):
            return reached
    # The served paper does not list the page, so nothing says how far the sitting got.
    return set()


def served_counts_for(form_progress: FormProgress) -> dict[UUID, int]:
    """How many of the user's earlier sittings of this form listed each child
    (question or content) on a reached page.

    A child counts once per sitting, answered or not and however the sitting
    ended. History is the user's across course restarts and extra attempts,
    so it is keyed on user and form and never on a course run. A sitting
    with no user has no history.
    """
    if form_progress.user_id is None:
        return {}
    # _base_manager, because the housekeeping sweep completes sittings with no
    # request site to filter by.
    earlier = (
        FormProgress._base_manager.filter(
            user_id=form_progress.user_id,
            form_id=form_progress.form_id,
            served_paper__isnull=False,
            furthest_page__isnull=False,
        )
        .exclude(pk=form_progress.pk)
        .values_list("served_paper", "furthest_page_id")
    )
    counts: Counter[UUID] = Counter()
    for paper, furthest_page_id in earlier:
        counts.update(_reached_child_ids(cast("ServedPaper", paper), furthest_page_id))
    return dict(counts)


def ensure_served_paper(form_progress: FormProgress) -> None:
    """Write the sitting's served paper if it is an open quiz sitting without one."""
    if (
        form_progress.served_paper is not None
        or form_progress.completed_time is not None
        or form_progress.form.strategy != FormStrategy.QUIZ
    ):
        return
    form = form_progress.form
    # Prefetch before looking for a drawing page: reading the pages first
    # would cost every quiz sitting a query of its own.
    prefetch_related_objects([form], *SERVED_TREE_LOOKUPS)
    draws = any(page.draw is not None for page in live_pages(form))
    served_counts = served_counts_for(form_progress) if draws else None
    # Conditional on the column still being null, then re-read: two requests
    # racing on a sitting's first page both end up holding the first writer's paper.
    # _base_manager, because the housekeeping sweep completes sittings with no request
    # site to filter by.
    FormProgress._base_manager.filter(
        pk=form_progress.pk, served_paper__isnull=True
    ).update(served_paper=build_served_paper(form, served_counts))
    form_progress.served_paper = FormProgress._base_manager.values_list(
        "served_paper", flat=True
    ).get(pk=form_progress.pk)
