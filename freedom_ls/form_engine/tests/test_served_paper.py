"""The served paper written once when a quiz sitting starts."""

from __future__ import annotations

from collections import Counter
from collections.abc import MutableSequence
from datetime import timedelta
from itertools import permutations
from random import Random
from typing import cast
from uuid import UUID

import pytest
from pytest_django.fixtures import DjangoAssertNumQueries

from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.form_engine import served_paper as served_paper_module
from freedom_ls.form_engine.conditions import ServedPaper
from freedom_ls.form_engine.enums import CompletionReason
from freedom_ls.form_engine.factories import (
    FormContentFactory,
    FormFactory,
    FormPageFactory,
    FormProgressFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
    served_paper_of,
    served_papers_over_seeds,
)
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormProgress,
    FormQuestion,
    FormStrategy,
    QuestionOption,
    save_question_version,
)
from freedom_ls.form_engine.served_paper import (
    build_served_paper,
    ensure_served_paper,
    served_child_ids,
    served_counts_for,
    shuffle_with_locks,
)
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.retire import retire
from freedom_ls.tests.site_context import site_context


@pytest.fixture
def quiz_form(mock_site_context: object) -> Form:
    form: Form = FormFactory(strategy=FormStrategy.QUIZ)
    page_one = FormPageFactory(form=form, order=0)
    page_two = FormPageFactory(form=form, order=1)
    FormContentFactory(form_page=page_one, order=0)
    question = FormQuestionFactory(form_page=page_one, order=1)
    QuestionOptionFactory(question=question, order=0)
    QuestionOptionFactory(question=question, order=1)
    FormQuestionFactory(form_page=page_two, order=0, type="short_text")
    return form


@pytest.mark.django_db
def test_build_served_paper_lists_pages_children_and_options_in_authored_order(
    quiz_form: Form,
) -> None:
    page_one, page_two = quiz_form.pages.all()
    content = page_one.text_items.get()
    question = page_one.questions.get()
    option_one, option_two = question.options.all()
    unanswerable = page_two.questions.get()

    paper = build_served_paper(quiz_form)

    assert paper["pages"] == [
        {"id": str(page_one.id), "children": [str(content.id), str(question.id)]},
        {"id": str(page_two.id), "children": [str(unanswerable.id)]},
    ]
    assert paper["options"] == {
        str(question.id): [str(option_one.id), str(option_two.id)]
    }


@pytest.mark.django_db
def test_build_served_paper_gives_a_question_without_options_no_entry(
    quiz_form: Form,
) -> None:
    question_without_options = quiz_form.pages.all()[1].questions.get()

    paper = build_served_paper(quiz_form)

    assert str(question_without_options.id) not in paper["options"]


@pytest.mark.django_db
def test_build_served_paper_seed_is_a_non_negative_int_below_two_to_the_63(
    quiz_form: Form,
) -> None:
    paper = build_served_paper(quiz_form)

    assert 0 <= paper["seed"] < 2**63


@pytest.mark.django_db
def test_ensure_served_paper_writes_for_an_open_quiz_sitting(quiz_form: Form) -> None:
    progress = FormProgressFactory(form=quiz_form)

    ensure_served_paper(progress)

    stored = FormProgress.objects.get(pk=progress.pk).served_paper
    assert stored is not None
    assert progress.served_paper == stored
    assert [page["id"] for page in stored["pages"]] == [
        str(page.id) for page in quiz_form.pages.all()
    ]


@pytest.mark.django_db
def test_ensure_served_paper_does_nothing_for_a_non_quiz_form(
    mock_site_context,
) -> None:
    form = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
    FormPageFactory(form=form)
    progress = FormProgressFactory(form=form)

    ensure_served_paper(progress)

    assert FormProgress.objects.get(pk=progress.pk).served_paper is None


@pytest.mark.django_db
def test_ensure_served_paper_does_nothing_for_a_completed_sitting(
    quiz_form: Form,
) -> None:
    progress = FormProgressFactory(form=quiz_form, completed_time=timezone.now())

    ensure_served_paper(progress)

    assert FormProgress.objects.get(pk=progress.pk).served_paper is None


@pytest.mark.django_db
def test_ensure_served_paper_leaves_an_existing_paper_unchanged(
    quiz_form: Form,
) -> None:
    existing = served_paper_of([])
    progress = FormProgressFactory(form=quiz_form, served_paper=existing)

    ensure_served_paper(progress)

    assert FormProgress.objects.get(pk=progress.pk).served_paper == existing


@pytest.mark.django_db
def test_ensure_served_paper_keeps_the_first_paper_when_two_requests_race(
    quiz_form: Form,
) -> None:
    progress = FormProgressFactory(form=quiz_form)
    first = FormProgress.objects.get(pk=progress.pk)
    second = FormProgress.objects.get(pk=progress.pk)

    ensure_served_paper(first)
    ensure_served_paper(second)

    stored = FormProgress.objects.get(pk=progress.pk).served_paper
    assert first.served_paper == stored
    assert second.served_paper == stored


@pytest.mark.django_db
def test_ensure_served_paper_does_not_touch_last_updated_time(
    quiz_form: Form,
) -> None:
    progress = FormProgressFactory(form=quiz_form)
    FormProgress.objects.filter(pk=progress.pk).update(
        last_updated_time=timezone.now() - timedelta(days=3)
    )
    progress.refresh_from_db()
    before = progress.last_updated_time

    ensure_served_paper(progress)

    assert FormProgress.objects.get(pk=progress.pk).last_updated_time == before


@pytest.mark.django_db
def test_served_child_ids_holds_every_child_from_every_page_as_uuids(
    quiz_form: Form,
) -> None:
    page_one, page_two = quiz_form.pages.all()
    content = page_one.text_items.get()
    question = page_one.questions.get()
    unanswerable = page_two.questions.get()
    paper = served_paper_of(
        [(page_two, [unanswerable]), (page_one, [content, question])]
    )

    assert served_child_ids(paper) == frozenset(
        {content.id, question.id, unanswerable.id}
    )


class _ReversingRandom(Random):
    def shuffle(self, x: MutableSequence[object]) -> None:
        x.reverse()


_LOCK_LAYOUTS = [
    pytest.param(["a", "b", "c", "d"], [], id="none-locked"),
    pytest.param(["a", "b", "c", "d"], [0, 1, 2, 3], id="all-locked"),
    pytest.param(["a", "b", "c", "d"], [0, 1, 3], id="one-free"),
    pytest.param(["a", "b", "c", "d"], [0], id="lock-at-first-index"),
    pytest.param(["a", "b", "c", "d"], [3], id="lock-at-last-index"),
    pytest.param(["a", "b", "c", "d", "e"], [1, 2], id="two-adjacent-locks"),
    pytest.param(["a", "b", "c", "d", "e"], [2], id="lock-in-the-middle"),
]


@pytest.mark.parametrize("seed", range(200))
@pytest.mark.parametrize(("items", "locked_positions"), _LOCK_LAYOUTS)
def test_shuffle_with_locks_keeps_locked_items_at_their_index(
    items: list[str], locked_positions: list[int], seed: int
) -> None:
    locked = {items[i] for i in locked_positions}

    result = shuffle_with_locks(items, lambda item: item in locked, Random(seed))  # noqa: S311

    assert sorted(result) == sorted(items)
    assert [result[i] for i in locked_positions] == [items[i] for i in locked_positions]


def test_shuffle_with_locks_fills_the_free_positions_in_shuffled_order() -> None:
    result = shuffle_with_locks(
        ["a", "L", "b", "c"], lambda item: item == "L", _ReversingRandom()
    )

    assert result == ["c", "L", "b", "a"]


def _count_orders_of_three_free_items(seeds: range) -> Counter[tuple[str, ...]]:
    return Counter(
        tuple(shuffle_with_locks(["a", "b", "c"], lambda _: False, Random(seed)))  # noqa: S311
        for seed in seeds
    )


@pytest.mark.parametrize("order", list(permutations(["a", "b", "c"])))
def test_shuffle_with_locks_gives_each_order_of_three_free_items_evenly(
    order: tuple[str, ...],
) -> None:
    counts = _count_orders_of_three_free_items(range(6000))

    assert 800 <= counts[order] <= 1200


@pytest.mark.django_db
def test_build_served_paper_shuffles_options_but_keeps_locked_ones_and_authored_pages(
    quiz_form: Form, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(served_paper_module, "new_seed", lambda: 12345)
    quiz_form.shuffle_options = True
    quiz_form.save()
    page_one = quiz_form.pages.all()[0]
    question = page_one.questions.get()
    question.options.all().delete()
    options = [
        QuestionOptionFactory(question=question, order=i, locked=(i == 1))
        for i in range(5)
    ]
    quiz_form = Form.objects.get(pk=quiz_form.pk)
    authored_children = [str(c.id) for c in page_one.children()]
    authored_pages = [str(p.id) for p in quiz_form.pages.all()]

    paper = build_served_paper(quiz_form)

    served = paper["options"][str(question.id)]
    assert sorted(served) == sorted(str(o.id) for o in options)
    assert served[1] == str(options[1].id)
    assert [p["id"] for p in paper["pages"]] == authored_pages
    assert paper["pages"][0]["children"] == authored_children


@pytest.mark.django_db
def test_build_served_paper_with_every_knob_off_creates_no_random_generator(
    quiz_form: Form, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*args: object, **kwargs: object) -> Random:
        raise AssertionError("a Random was created with every shuffle knob off")

    monkeypatch.setattr(served_paper_module, "Random", refuse)
    question = quiz_form.pages.all()[0].questions.get()
    authored = [str(o.id) for o in question.options.all()]

    paper = build_served_paper(quiz_form)

    assert paper["options"][str(question.id)] == authored


@pytest.mark.django_db
def test_build_served_paper_option_order_ignores_options_added_to_another_question(
    quiz_form: Form, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(served_paper_module, "new_seed", lambda: 777)
    quiz_form.shuffle_options = True
    quiz_form.save()
    page_one = quiz_form.pages.all()[0]
    question_a = page_one.questions.get()
    question_b = FormQuestionFactory(form_page=page_one, order=2)
    for i in range(6):
        QuestionOptionFactory(question=question_a, order=10 + i)
    QuestionOptionFactory(question=question_b, order=0)
    before = build_served_paper(Form.objects.get(pk=quiz_form.pk))

    QuestionOptionFactory(question=question_b, order=1)
    after = build_served_paper(Form.objects.get(pk=quiz_form.pk))

    assert after["options"][str(question_a.id)] == before["options"][str(question_a.id)]


@pytest.fixture
def five_page_form(mock_site_context: object) -> Form:
    form: Form = FormFactory(strategy=FormStrategy.QUIZ, shuffle_pages=True)
    for i in range(5):
        page = FormPageFactory(form=form, order=i)
        question = FormQuestionFactory(form_page=page, order=0)
        for j in range(3):
            QuestionOptionFactory(question=question, order=j)
    return form


def _served_page_indexes(form: Form) -> list[int]:
    authored = [str(p.id) for p in form.pages.all()]
    paper = build_served_paper(form)
    return [authored.index(page["id"]) for page in paper["pages"]]


@pytest.mark.django_db
@pytest.mark.parametrize("seed", [1, 2, 3, 99, 12345])
def test_build_served_paper_with_shuffle_pages_lists_every_page_once(
    five_page_form: Form, monkeypatch: pytest.MonkeyPatch, seed: int
) -> None:
    monkeypatch.setattr(served_paper_module, "new_seed", lambda: seed)
    authored = [str(p.id) for p in five_page_form.pages.all()]

    paper = build_served_paper(five_page_form)

    assert sorted(p["id"] for p in paper["pages"]) == sorted(authored)


@pytest.mark.django_db
def test_build_served_paper_with_shuffle_pages_orders_pages_from_the_seed(
    five_page_form: Form, monkeypatch: pytest.MonkeyPatch
) -> None:
    def served_for(seed: int) -> list[int]:
        monkeypatch.setattr(served_paper_module, "new_seed", lambda: seed)
        return _served_page_indexes(five_page_form)

    orders = {seed: served_for(seed) for seed in range(10)}

    assert all(served_for(seed) == order for seed, order in orders.items())
    assert len({tuple(order) for order in orders.values()}) > 1
    assert any(order != list(range(5)) for order in orders.values())


@pytest.mark.django_db
def test_build_served_paper_page_order_ignores_the_shuffle_options_knob(
    five_page_form: Form, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(served_paper_module, "new_seed", lambda: 99)
    off = _served_page_indexes(five_page_form)
    five_page_form.shuffle_options = True
    five_page_form.save()

    on = _served_page_indexes(Form.objects.get(pk=five_page_form.pk))

    assert on == off


@pytest.mark.django_db
def test_build_served_paper_option_order_ignores_the_shuffle_pages_knob(
    five_page_form: Form, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(served_paper_module, "new_seed", lambda: 99)
    five_page_form.shuffle_options = True
    five_page_form.save()
    form = Form.objects.get(pk=five_page_form.pk)
    pages_on = build_served_paper(form)["options"]
    form.shuffle_pages = False
    form.save()

    pages_off = build_served_paper(Form.objects.get(pk=form.pk))["options"]

    assert pages_off == pages_on


@pytest.fixture
def grouped_page_form(mock_site_context: object) -> Form:
    form: Form = FormFactory(strategy=FormStrategy.QUIZ, shuffle_questions=True)
    page = FormPageFactory(form=form, order=0)
    for i, group in enumerate(["", "g", "g", "g", "", "", "h", "h", ""]):
        FormQuestionFactory(form_page=page, order=i, group=group, question=f"q{i}")
    return form


def _served_questions(form: Form) -> list[str]:
    paper = build_served_paper(Form.objects.get(pk=form.pk))
    by_id = {str(q.id): q.question for q in FormQuestion.objects.all()}
    return [by_id[child_id] for child_id in paper["pages"][0]["children"]]


@pytest.mark.django_db
@pytest.mark.parametrize("seed", range(30))
def test_build_served_paper_with_shuffle_questions_keeps_a_group_together_in_order(
    grouped_page_form: Form, monkeypatch: pytest.MonkeyPatch, seed: int
) -> None:
    monkeypatch.setattr(served_paper_module, "new_seed", lambda: seed)

    served = _served_questions(grouped_page_form)

    start = served.index("q1")
    assert served[start : start + 3] == ["q1", "q2", "q3"]
    start = served.index("q6")
    assert served[start : start + 2] == ["q6", "q7"]
    assert sorted(served) == sorted(f"q{i}" for i in range(9))


@pytest.mark.django_db
def test_build_served_paper_with_shuffle_questions_off_keeps_a_group_in_authored_order(
    grouped_page_form: Form, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(served_paper_module, "new_seed", lambda: 5)
    grouped_page_form.shuffle_questions = False
    grouped_page_form.save()

    served = _served_questions(grouped_page_form)

    assert served == [f"q{i}" for i in range(9)]


@pytest.mark.django_db
def test_build_served_paper_adding_a_question_to_one_page_leaves_other_pages_unchanged(
    mock_site_context: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(served_paper_module, "new_seed", lambda: 31)
    form: Form = FormFactory(
        strategy=FormStrategy.QUIZ, shuffle_pages=True, shuffle_questions=True
    )
    pages = [FormPageFactory(form=form, order=i) for i in range(3)]
    for page in pages:
        for i in range(6):
            FormQuestionFactory(form_page=page, order=i)
    before = build_served_paper(Form.objects.get(pk=form.pk))

    FormQuestionFactory(form_page=pages[0], order=6)
    after = build_served_paper(Form.objects.get(pk=form.pk))

    assert [p["id"] for p in after["pages"]] == [p["id"] for p in before["pages"]]
    before_children = {p["id"]: p["children"] for p in before["pages"]}
    after_children = {p["id"]: p["children"] for p in after["pages"]}
    assert after_children[str(pages[1].id)] == before_children[str(pages[1].id)]
    assert after_children[str(pages[2].id)] == before_children[str(pages[2].id)]


@pytest.mark.django_db
def test_build_served_paper_with_every_knob_on_serves_permutations_of_the_authored_lists(
    mock_site_context: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(served_paper_module, "new_seed", lambda: 8)
    form: Form = FormFactory(
        strategy=FormStrategy.QUIZ,
        shuffle_pages=True,
        shuffle_questions=True,
        shuffle_options=True,
    )
    for p in range(3):
        page = FormPageFactory(form=form, order=p)
        for q in range(4):
            question = FormQuestionFactory(form_page=page, order=q)
            for o in range(4):
                QuestionOptionFactory(question=question, order=o)
    form = Form.objects.get(pk=form.pk)
    authored_pages = [str(p.id) for p in form.pages.all()]
    authored_children = {
        str(p.id): [str(c.id) for c in p.children()] for p in form.pages.all()
    }
    authored_options = {
        str(q.id): [str(o.id) for o in q.options.all()]
        for q in FormQuestion.objects.all()
    }

    paper = build_served_paper(form)

    assert sorted(p["id"] for p in paper["pages"]) == sorted(authored_pages)
    for served_page in paper["pages"]:
        assert sorted(served_page["children"]) == sorted(
            authored_children[served_page["id"]]
        )
    assert paper["options"].keys() == authored_options.keys()
    for question_id, option_ids in paper["options"].items():
        assert sorted(option_ids) == sorted(authored_options[question_id])


def _drawing_page_form(
    *, units: int, draw: int | None, grouped: bool = False, **knobs: bool
) -> tuple[Form, FormPage]:
    """A QUIZ form with one page of `units` single questions, or of `units`
    groups (a content block then two questions) when `grouped`."""
    form: Form = FormFactory(strategy=FormStrategy.QUIZ, **knobs)
    page: FormPage = FormPageFactory(form=form, order=0, draw=draw)
    order = 0
    for unit in range(units):
        group = f"g{unit}" if grouped else ""
        if grouped:
            FormContentFactory(form_page=page, order=order, group=group)
            order += 1
        for _ in range(2 if grouped else 1):
            question = FormQuestionFactory(form_page=page, order=order, group=group)
            QuestionOptionFactory(question=question, order=0)
            order += 1
    return form, page


def _paper_children(
    form: Form, seed: int, served_counts: dict[UUID, int] | None = None
) -> list[str]:
    (paper,) = served_papers_over_seeds(
        Form.objects.get(pk=form.pk), range(seed, seed + 1), served_counts
    )
    return paper["pages"][0]["children"]


@pytest.fixture
def retiring_quiz(mock_site_context: object) -> Form:
    """A quiz of two pages: the second page is retired, and so are one content
    block, one question and one option of the first."""
    form: Form = FormFactory(strategy=FormStrategy.QUIZ)
    page = FormPageFactory(form=form, order=0)
    FormContentFactory(form_page=page, order=0)
    retire(cast("FormContent", FormContentFactory(form_page=page, order=1)))
    live_question = FormQuestionFactory(form_page=page, order=2)
    QuestionOptionFactory(question=live_question, order=0)
    retire(
        cast("QuestionOption", QuestionOptionFactory(question=live_question, order=1))
    )
    retire(cast("FormQuestion", FormQuestionFactory(form_page=page, order=3)))
    retire(cast("FormPage", FormPageFactory(form=form, order=1)))
    return form


def _served_child_and_option_ids(paper: ServedPaper) -> tuple[set[str], set[str]]:
    child_ids = {c for page in paper["pages"] for c in page["children"]}
    option_ids = {o for ids in paper["options"].values() for o in ids}
    return child_ids, option_ids


@pytest.mark.django_db
def test_build_served_paper_omits_a_retired_page_child_and_option(
    retiring_quiz: Form,
) -> None:
    retired_page = FormPage.objects.get(retired_at__isnull=False)
    retired_children = {
        str(row.id)
        for model in (FormContent, FormQuestion)
        for row in model.objects.filter(retired_at__isnull=False)
    }
    retired_option = QuestionOption.objects.get(retired_at__isnull=False)

    paper = build_served_paper(retiring_quiz)

    child_ids, option_ids = _served_child_and_option_ids(paper)
    assert str(retired_page.id) not in {p["id"] for p in paper["pages"]}
    assert not child_ids & retired_children
    assert str(retired_option.id) not in option_ids
    assert (len(paper["pages"]), len(child_ids), len(option_ids)) == (1, 2, 1)


@pytest.mark.django_db
def test_build_served_paper_serves_a_group_without_its_retired_member(
    mock_site_context: object,
) -> None:
    form: Form = FormFactory(strategy=FormStrategy.QUIZ, shuffle_questions=True)
    page = FormPageFactory(form=form, order=0)
    first = FormQuestionFactory(form_page=page, order=0, group="pair")
    retire(
        cast("FormQuestion", FormQuestionFactory(form_page=page, order=1, group="pair"))
    )
    third = FormQuestionFactory(form_page=page, order=2, group="pair")

    paper = build_served_paper(form)

    assert paper["pages"][0]["children"] == [str(first.id), str(third.id)]


@pytest.mark.django_db
def test_build_served_paper_drops_a_group_with_no_live_member(
    mock_site_context: object,
) -> None:
    form: Form = FormFactory(strategy=FormStrategy.QUIZ, shuffle_questions=True)
    page = FormPageFactory(form=form, order=0)
    retire(
        cast("FormQuestion", FormQuestionFactory(form_page=page, order=0, group="pair"))
    )
    retire(
        cast("FormQuestion", FormQuestionFactory(form_page=page, order=1, group="pair"))
    )
    kept = FormQuestionFactory(form_page=page, order=2)

    paper = build_served_paper(form)

    assert paper["pages"][0]["children"] == [str(kept.id)]


@pytest.mark.django_db
@pytest.mark.parametrize("seed", range(20))
def test_a_drawing_page_serves_exactly_draw_questions_in_authored_order(
    mock_site_context: object, seed: int
) -> None:
    form, page = _drawing_page_form(units=6, draw=3)
    authored = [str(c.id) for c in page.children()]

    served = _paper_children(form, seed)

    assert len(served) == 3
    assert served == sorted(served, key=authored.index)


@pytest.mark.django_db
@pytest.mark.parametrize("seed", range(20))
def test_a_drawing_page_of_groups_serves_draw_groups_whole_content_first(
    mock_site_context: object, seed: int
) -> None:
    form, page = _drawing_page_form(units=5, draw=2, grouped=True)
    authored = [str(c.id) for c in page.children()]
    group_ids = [authored[i : i + 3] for i in range(0, 15, 3)]

    served = _paper_children(form, seed)

    served_groups = [served[0:3], served[3:6]]
    assert len(served) == 6
    assert all(group in group_ids for group in served_groups)
    assert served_groups == sorted(served_groups, key=group_ids.index)


@pytest.mark.django_db
def test_options_hold_an_entry_for_each_drawn_question_and_none_for_an_undrawn_one(
    mock_site_context: object,
) -> None:
    form, page = _drawing_page_form(units=6, draw=2)
    (paper,) = served_papers_over_seeds(Form.objects.get(pk=form.pk), range(4, 5))

    drawn = set(paper["pages"][0]["children"])
    all_ids = {str(c.id) for c in page.children()}
    assert set(paper["options"]) == drawn
    assert not (all_ids - drawn) & set(paper["options"])


@pytest.mark.django_db
def test_every_unit_of_a_drawing_page_is_drawn_over_a_range_of_seeds(
    mock_site_context: object,
) -> None:
    form, page = _drawing_page_form(units=5, draw=2)

    papers = served_papers_over_seeds(Form.objects.get(pk=form.pk), range(60))

    drawn = {child for paper in papers for child in paper["pages"][0]["children"]}
    assert drawn == {str(c.id) for c in page.children()}


@pytest.mark.django_db
@pytest.mark.parametrize(
    "knob", ["shuffle_questions", "shuffle_pages", "shuffle_options"]
)
def test_the_drawn_set_ignores_each_shuffle_knob(
    mock_site_context: object, knob: str
) -> None:
    form, _ = _drawing_page_form(units=8, draw=3)
    per_seed_before = [set(_paper_children(form, seed)) for seed in range(10)]

    setattr(form, knob, True)
    form.save()

    per_seed_after = [set(_paper_children(form, seed)) for seed in range(10)]
    assert per_seed_after == per_seed_before


@pytest.mark.django_db
def test_the_drawn_set_ignores_another_pages_children(
    mock_site_context: object,
) -> None:
    form, _ = _drawing_page_form(units=8, draw=3)
    other = FormPageFactory(form=form, order=1)
    FormQuestionFactory(form_page=other, order=0)
    before = [set(_paper_children(form, seed)) for seed in range(10)]

    FormQuestionFactory(form_page=other, order=1)

    assert [set(_paper_children(form, seed)) for seed in range(10)] == before


@pytest.mark.django_db
def test_a_draw_above_the_unit_count_serves_every_unit(
    mock_site_context: object,
) -> None:
    form, page = _drawing_page_form(units=3, draw=10)

    served = _paper_children(form, 1)

    assert served == [str(c.id) for c in page.children()]


@pytest.mark.django_db
def test_a_page_with_no_draw_serves_every_child(mock_site_context: object) -> None:
    form, page = _drawing_page_form(units=4, draw=None)

    assert _paper_children(form, 1) == [str(c.id) for c in page.children()]


@pytest.mark.django_db
@pytest.mark.parametrize("seed", range(20))
def test_build_served_paper_with_every_shuffle_on_serves_no_retired_id(
    mock_site_context: object, monkeypatch: pytest.MonkeyPatch, seed: int
) -> None:
    monkeypatch.setattr(served_paper_module, "new_seed", lambda: seed)
    form: Form = FormFactory(
        strategy=FormStrategy.QUIZ,
        shuffle_pages=True,
        shuffle_questions=True,
        shuffle_options=True,
    )
    for p in range(3):
        page = FormPageFactory(form=form, order=p)
        for q in range(4):
            question = FormQuestionFactory(form_page=page, order=q)
            for o in range(4):
                QuestionOptionFactory(question=question, order=o)
    retire(FormPage.objects.get(form=form, order=1))
    retire(FormQuestion.objects.get(form_page__form=form, form_page__order=0, order=2))
    retire(
        QuestionOption.objects.get(
            question__form_page__form=form,
            question__form_page__order=0,
            question__order=0,
            order=1,
        )
    )
    retired_ids = {
        str(row.id)
        for model in (FormPage, FormQuestion, QuestionOption)
        for row in model.objects.filter(retired_at__isnull=False)
    }
    form = Form.objects.get(pk=form.pk)

    paper = build_served_paper(form)

    child_ids, option_ids = _served_child_and_option_ids(paper)
    page_ids = {p["id"] for p in paper["pages"]}
    assert not retired_ids & (child_ids | option_ids | page_ids)
    assert len(page_ids) == 2


@pytest.mark.django_db
def test_build_served_paper_leaves_out_a_live_page_whose_children_are_all_retired(
    mock_site_context: object,
) -> None:
    form: Form = FormFactory(strategy=FormStrategy.QUIZ)
    kept_page = FormPageFactory(form=form, order=0)
    FormQuestionFactory(form_page=kept_page, order=0)
    emptied_page = FormPageFactory(form=form, order=1)
    retire(cast("FormQuestion", FormQuestionFactory(form_page=emptied_page, order=0)))
    authored_empty = FormPageFactory(form=form, order=2)

    paper = build_served_paper(form)

    assert [page["id"] for page in paper["pages"]] == [
        str(kept_page.id),
        str(authored_empty.id),
    ]


def _save_versions(form: Form) -> dict[str, str]:
    """Save a version of every question the form holds; question id -> version id."""
    saved: dict[str, str] = {}
    for question in FormQuestion.objects.filter(form_page__form=form):
        result = save_question_version(question, list(question.options.all()), "c1")
        assert result.version is not None
        saved[str(question.id)] = str(result.version.id)
    return saved


@pytest.mark.django_db
def test_build_served_paper_pins_every_served_question_to_its_latest_version(
    quiz_form: Form,
) -> None:
    saved = _save_versions(quiz_form)

    paper = build_served_paper(Form.objects.get(pk=quiz_form.pk))

    assert paper["versions"] == saved
    assert len(saved) == 2


@pytest.mark.django_db
def test_build_served_paper_pins_a_question_that_has_no_options(
    quiz_form: Form,
) -> None:
    question_without_options = quiz_form.pages.all()[1].questions.get()
    saved = _save_versions(quiz_form)

    paper = build_served_paper(Form.objects.get(pk=quiz_form.pk))

    assert (
        paper["versions"][str(question_without_options.id)]
        == saved[str(question_without_options.id)]
    )


@pytest.mark.django_db
def test_build_served_paper_gives_a_question_with_no_version_no_entry(
    quiz_form: Form,
) -> None:
    paper = build_served_paper(Form.objects.get(pk=quiz_form.pk))

    assert paper["versions"] == {}


@pytest.mark.django_db
def test_build_served_paper_pins_every_question_when_questions_are_shuffled(
    grouped_page_form: Form,
) -> None:
    saved = _save_versions(grouped_page_form)

    paper = build_served_paper(Form.objects.get(pk=grouped_page_form.pk))

    assert paper["versions"] == saved


@pytest.mark.django_db
def test_build_served_paper_pins_every_question_of_a_keep_together_group(
    mock_site_context: object,
) -> None:
    form, _page = _drawing_page_form(units=2, draw=None, grouped=True)
    saved = _save_versions(form)

    paper = build_served_paper(Form.objects.get(pk=form.pk))

    assert paper["versions"] == saved
    assert len(saved) == 4


@pytest.mark.django_db
def test_build_served_paper_pins_only_the_questions_a_draw_serves(
    mock_site_context: object,
) -> None:
    form, _page = _drawing_page_form(units=5, draw=2)
    _save_versions(form)

    paper = build_served_paper(Form.objects.get(pk=form.pk))

    assert set(paper["versions"]) == set(paper["pages"][0]["children"])
    assert len(paper["versions"]) == 2


def _questions(page: FormPage) -> list[FormQuestion]:
    return [c for c in page.children() if isinstance(c, FormQuestion)]


@pytest.mark.django_db
@pytest.mark.parametrize("seed", range(10))
def test_a_draw_serves_the_units_the_learner_has_not_been_served(
    mock_site_context: object, seed: int
) -> None:
    form, page = _drawing_page_form(units=6, draw=3)
    a, b, c, d, e, f = _questions(page)

    served = _paper_children(form, seed, {a.id: 1, b.id: 1, c.id: 1})

    assert served == [str(d.id), str(e.id), str(f.id)]


@pytest.mark.django_db
def test_a_draw_fills_whole_levels_then_samples_the_first_level_that_does_not_fit(
    mock_site_context: object,
) -> None:
    form, page = _drawing_page_form(units=5, draw=3)
    a, b, c, d, e = _questions(page)

    papers = served_papers_over_seeds(
        Form.objects.get(pk=form.pk), range(60), {b.id: 1, c.id: 1, d.id: 1, e.id: 2}
    )

    drawn = [set(paper["pages"][0]["children"]) for paper in papers]
    assert all(str(a.id) in children for children in drawn)
    assert {str(b.id), str(c.id), str(d.id)} <= set().union(*drawn)
    assert all(str(e.id) not in children for children in drawn)


@pytest.mark.django_db
@pytest.mark.parametrize("seed", range(10))
def test_a_group_counts_as_its_most_served_question(
    mock_site_context: object, seed: int
) -> None:
    form, page = _drawing_page_form(units=2, draw=1, grouped=True)
    one_a, one_b, two_a, two_b = _questions(page)

    served = _paper_children(
        form, seed, {one_a.id: 2, one_b.id: 0, two_a.id: 1, two_b.id: 1}
    )

    assert str(two_a.id) in served
    assert str(one_a.id) not in served


@pytest.mark.django_db
@pytest.mark.parametrize("seed", range(10))
def test_a_question_missing_from_the_served_counts_counts_as_never_served(
    mock_site_context: object, seed: int
) -> None:
    form, page = _drawing_page_form(units=6, draw=3)
    a, b, c, d, e, f = _questions(page)

    served = _paper_children(form, seed, {a.id: 1, b.id: 1, c.id: 1})

    assert set(served) == {str(d.id), str(e.id), str(f.id)}


@pytest.mark.django_db
@pytest.mark.parametrize("served_counts", [None, {}])
def test_a_draw_with_no_history_still_draws_every_unit_over_seeds(
    mock_site_context: object, served_counts: dict[UUID, int] | None
) -> None:
    form, page = _drawing_page_form(units=5, draw=2)

    papers = served_papers_over_seeds(
        Form.objects.get(pk=form.pk), range(60), served_counts
    )

    drawn = {child for paper in papers for child in paper["pages"][0]["children"]}
    assert drawn == {str(c.id) for c in page.children()}


def _two_page_form() -> tuple[Form, list[FormPage], list[FormQuestion]]:
    form: Form = FormFactory(strategy=FormStrategy.QUIZ)
    pages: list[FormPage] = [FormPageFactory(form=form, order=o) for o in range(2)]
    questions: list[FormQuestion] = [
        FormQuestionFactory(form_page=page, order=0) for page in pages
    ]
    return form, pages, questions


def _earlier_sitting(
    user: object,
    form: Form,
    served: list[tuple[FormPage, list[FormQuestion]]],
    furthest_page: FormPage | None,
    **fields: object,
) -> FormProgress:
    """A sitting of the form whose served paper lists these children."""
    sitting: FormProgress = FormProgressFactory(
        user=user,
        form=form,
        served_paper=served_paper_of(served),
        furthest_page=furthest_page,
        **fields,
    )
    return sitting


def _new_sitting(user: object, form: Form) -> FormProgress:
    sitting: FormProgress = FormProgressFactory(user=user, form=form)
    return sitting


@pytest.mark.django_db
def test_a_question_counts_once_for_each_earlier_sitting_that_listed_it(
    mock_site_context: object,
) -> None:
    form, (page_one, _), (question, _) = _two_page_form()
    user = UserFactory()
    for _ in range(2):
        _earlier_sitting(user, form, [(page_one, [question])], page_one)

    counts = served_counts_for(_new_sitting(user, form))

    assert counts == {question.id: 2}


@pytest.mark.django_db
def test_pages_after_the_furthest_page_reached_are_not_counted(
    mock_site_context: object,
) -> None:
    form, (page_one, page_two), (q_one, q_two) = _two_page_form()
    user = UserFactory()
    _earlier_sitting(
        user, form, [(page_one, [q_one]), (page_two, [q_two])], furthest_page=page_one
    )

    counts = served_counts_for(_new_sitting(user, form))

    assert counts == {q_one.id: 1}


@pytest.mark.django_db
def test_reached_pages_follow_the_served_papers_stored_order(
    mock_site_context: object,
) -> None:
    form, (page_one, page_two), (q_one, q_two) = _two_page_form()
    user = UserFactory()
    _earlier_sitting(
        user, form, [(page_two, [q_two]), (page_one, [q_one])], furthest_page=page_two
    )

    counts = served_counts_for(_new_sitting(user, form))

    assert counts == {q_two.id: 1}


@pytest.mark.django_db
def test_a_sitting_that_never_reached_a_page_counts_nothing(
    mock_site_context: object,
) -> None:
    form, (page_one, _), (question, _) = _two_page_form()
    user = UserFactory()
    _earlier_sitting(user, form, [(page_one, [question])], furthest_page=None)

    assert served_counts_for(_new_sitting(user, form)) == {}


@pytest.mark.django_db
def test_a_sitting_whose_served_paper_omits_its_furthest_page_counts_nothing(
    mock_site_context: object,
) -> None:
    form, (page_one, page_two), (question, _) = _two_page_form()
    user = UserFactory()
    _earlier_sitting(user, form, [(page_one, [question])], furthest_page=page_two)

    assert served_counts_for(_new_sitting(user, form)) == {}


@pytest.mark.django_db
@pytest.mark.parametrize(
    "ended",
    [
        {"completed_time": None},
        {
            "completed_time": timezone.now(),
            "completion_reason": CompletionReason.LEARNER_SUBMITTED,
        },
        {
            "completed_time": timezone.now(),
            "completion_reason": CompletionReason.TIME_EXPIRED,
        },
        {
            "completed_time": timezone.now(),
            "completion_reason": CompletionReason.COURSE_RESTARTED,
        },
    ],
    ids=["open", "submitted", "time_expired", "course_restarted"],
)
def test_a_sitting_counts_its_reached_pages_however_it_ended(
    mock_site_context: object, ended: dict[str, object]
) -> None:
    form, (page_one, _), (question, _) = _two_page_form()
    user = UserFactory()
    _earlier_sitting(user, form, [(page_one, [question])], page_one, **ended)

    counts = served_counts_for(_new_sitting(user, form))

    assert counts == {question.id: 1}


@pytest.mark.django_db
def test_another_users_sitting_of_the_form_does_not_count(
    mock_site_context: object,
) -> None:
    form, (page_one, _), (question, _) = _two_page_form()
    _earlier_sitting(UserFactory(), form, [(page_one, [question])], page_one)

    assert served_counts_for(_new_sitting(UserFactory(), form)) == {}


@pytest.mark.django_db
def test_the_same_users_sitting_of_another_form_does_not_count(
    mock_site_context: object,
) -> None:
    form, _, _ = _two_page_form()
    other_form, (other_page, _), (other_question, _) = _two_page_form()
    user = UserFactory()
    _earlier_sitting(user, other_form, [(other_page, [other_question])], other_page)

    assert served_counts_for(_new_sitting(user, form)) == {}


@pytest.mark.django_db
def test_the_sittings_own_served_paper_is_not_counted(
    mock_site_context: object,
) -> None:
    form, (page_one, _), (question, _) = _two_page_form()
    own = _earlier_sitting(UserFactory(), form, [(page_one, [question])], page_one)

    assert served_counts_for(own) == {}


@pytest.mark.django_db
def test_a_sitting_with_no_user_has_no_history_and_costs_no_query(
    mock_site_context: object, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    form, (page_one, _), (question, _) = _two_page_form()
    _earlier_sitting(UserFactory(), form, [(page_one, [question])], page_one)
    sitting = FormProgressFactory(user=None, form=form)

    with django_assert_num_queries(0):
        counts = served_counts_for(sitting)

    assert counts == {}


@pytest.mark.django_db
def test_earlier_sittings_count_when_no_site_is_active() -> None:
    with site_context(SiteFactory()):
        form, (page_one, _), (question, _) = _two_page_form()
        user = UserFactory()
        _earlier_sitting(user, form, [(page_one, [question])], page_one)
        sitting = _new_sitting(user, form)

    counts = served_counts_for(sitting)

    assert counts == {question.id: 1}


PLAIN_SITTING_QUERIES = 7


def _six_unit_drawing_form() -> tuple[Form, list[FormQuestion]]:
    form, page = _drawing_page_form(units=6, draw=3)
    return form, _questions(page)


def _sit_with_seed(
    monkeypatch: pytest.MonkeyPatch, sitting: FormProgress, seed: int
) -> list[str]:
    monkeypatch.setattr(served_paper_module, "new_seed", lambda: seed)
    ensure_served_paper(sitting)
    assert sitting.served_paper is not None
    return list(sitting.served_paper["pages"][0]["children"])


@pytest.mark.django_db
@pytest.mark.parametrize("seed", range(10))
def test_a_resit_is_served_the_units_the_earlier_sitting_did_not_list(
    mock_site_context: object, monkeypatch: pytest.MonkeyPatch, seed: int
) -> None:
    form, (a, b, c, d, e, f) = _six_unit_drawing_form()
    page = a.form_page
    user = UserFactory()
    _earlier_sitting(user, form, [(page, [a, b, c])], page)

    served = _sit_with_seed(monkeypatch, _new_sitting(user, form), seed)

    assert served == [str(d.id), str(e.id), str(f.id)]


@pytest.mark.django_db
def test_a_sitting_with_no_user_draws_at_random_whatever_other_users_were_served(
    mock_site_context: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    form, (a, b, c, *_rest) = _six_unit_drawing_form()
    page = a.form_page
    _earlier_sitting(UserFactory(), form, [(page, [a, b, c])], page)

    papers = [
        _sit_with_seed(monkeypatch, FormProgressFactory(user=None, form=form), seed)
        for seed in range(60)
    ]

    assert {child for paper in papers for child in paper} == {
        str(question.id) for question in page.children()
    }


@pytest.mark.django_db
def test_a_quiz_with_no_drawing_page_runs_no_history_query(
    mock_site_context: object, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    form, _ = _drawing_page_form(units=6, draw=None)
    sitting = _new_sitting(UserFactory(), form)

    with django_assert_num_queries(PLAIN_SITTING_QUERIES):
        ensure_served_paper(sitting)


@pytest.mark.django_db
def test_a_quiz_with_a_drawing_page_runs_one_history_query_more(
    mock_site_context: object, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    form, _ = _drawing_page_form(units=6, draw=3)
    sitting = _new_sitting(UserFactory(), form)

    with django_assert_num_queries(PLAIN_SITTING_QUERIES + 1):
        ensure_served_paper(sitting)
