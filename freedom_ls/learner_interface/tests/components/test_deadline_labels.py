"""Tests for the shared deadline copy partials and the deadline label component."""

from __future__ import annotations

import re
from datetime import timedelta
from types import SimpleNamespace

import lxml.html
from django_cotton.compiler_regex import CottonCompiler

from django.template import Context, Template
from django.template.loader import render_to_string
from django.utils import timezone


def _closing_child(tier: str = "MISSED", is_closed: bool = False) -> SimpleNamespace:
    return SimpleNamespace(
        due_at=timezone.now() - timedelta(days=1),
        closes_at=timezone.now() + timedelta(days=2),
        is_closed=is_closed,
        is_overdue=True,
        status="INCOMPLETE",
        deadline_tier=tier,
    )


def test_date_text_holds_only_the_tier_date() -> None:
    html = render_to_string(
        "learner_interface/partials/deadline_labels.html#date-text",
        {"child": _closing_child(), "show_time_zone_to_learners": False},
    )

    assert 'data-testid="deadline-label"' not in html
    assert html.count("<time") == 1


def test_closes_label_is_its_own_deadline_label_in_the_due_tier() -> None:
    for layout in ("inline", "stacked", "minimal"):
        html = render_to_string(
            "learner_interface/partials/deadline_labels.html#closes-label",
            {
                "child": _closing_child(tier="TODAY"),
                "layout": layout,
                "show_time_zone_to_learners": False,
            },
        )

        assert html.count('data-testid="deadline-label"') == 1
        assert f'data-layout="{layout}"' in html
        assert 'data-tier="TODAY"' in html
        assert _icon(html) == "locked"


def test_closes_label_uses_the_lock_icon() -> None:
    closes = _render_component(
        '<c-deadline-label tier="MISSED" closes="true" layout="stacked">4 Jan</c-deadline-label>'
    )
    closed = _render_component(
        '<c-deadline-label tier="CLOSED" layout="stacked">4 Jan</c-deadline-label>'
    )
    missed = _render_component(
        '<c-deadline-label tier="MISSED" layout="stacked">4 Jan</c-deadline-label>'
    )

    assert (_icon(closes), _icon(closed), _icon(missed)) == (
        "locked",
        "locked",
        "warning",
    )


def test_closes_label_is_absent_once_the_item_has_closed() -> None:
    html = render_to_string(
        "learner_interface/partials/deadline_labels.html#closes-label",
        {
            "child": _closing_child(tier="CLOSED", is_closed=True),
            "layout": "stacked",
            "show_time_zone_to_learners": False,
        },
    )

    assert html.strip() == ""


_cotton_compiler = CottonCompiler()


def _render_component(markup: str) -> str:
    return Template(_cotton_compiler.process(markup)).render(Context({}))


def _render_label(layout: str, tier: str = "MISSED", detail: str = "Welcome") -> str:
    return _render_component(
        f'<c-deadline-label tier="{tier}" detail="{detail}" layout="{layout}">'
        "Jan 31, 2024</c-deadline-label>"
    )


def _visible_text(html: str) -> str:
    without_sr_only = re.sub(r'<span class="sr-only">.*?</span>', " ", html, flags=re.S)
    return " ".join(re.sub(r"<[^>]+>", " ", without_sr_only).split())


def _label(html: str) -> lxml.html.HtmlElement:
    """The one deadline label in the rendered markup."""
    [label] = lxml.html.fromstring(f"<div>{html}</div>").cssselect(
        '[data-testid="deadline-label"]'
    )
    return label


def _icon(html: str) -> str:
    [icon] = _label(html).cssselect("svg")
    return str(icon.get("data-icon"))


def test_every_layout_names_its_tier_and_shows_the_tier_icon() -> None:
    for layout in ("inline", "stacked", "minimal"):
        html = _render_label(layout)

        label = _label(html)
        assert (label.get("data-layout"), label.get("data-tier")) == (layout, "MISSED")
        assert _icon(html) == "warning"


def test_inline_and_stacked_show_the_detail_before_the_date() -> None:
    for layout in ("inline", "stacked"):
        text = _visible_text(_render_label(layout))

        assert text.index("Welcome") < text.index("Jan 31, 2024")


def test_minimal_shows_the_date_and_keeps_the_words_for_screen_readers() -> None:
    html = _render_label("minimal", tier="CLOSED", detail="")

    assert _visible_text(html) == "Jan 31, 2024"
    assert '<span class="sr-only">Closed</span>' in html


def test_minimal_without_a_date_shows_the_main_text() -> None:
    html = _render_component('<c-deadline-label tier="CLOSED" layout="minimal" />')

    assert "sr-only" not in html
    assert _visible_text(html)


def test_today_word_changes_the_words_of_a_deadline_due_today() -> None:
    plain = _render_component('<c-deadline-label tier="TODAY">4 Jan</c-deadline-label>')
    today = _render_component(
        '<c-deadline-label tier="TODAY" today_word="true">4 Jan</c-deadline-label>'
    )

    assert _label(today).get("data-tier") == "TODAY"
    assert _visible_text(today) != _visible_text(plain)


def test_access_ended_shows_a_lock_beside_the_date() -> None:
    html = _render_component(
        '<c-deadline-label tier="ACCESS_ENDED" layout="stacked">May 30</c-deadline-label>'
    )

    assert _label(html).get("data-tier") == "ACCESS_ENDED"
    assert _icon(html) == "locked"
    assert "May 30" in _visible_text(html)
