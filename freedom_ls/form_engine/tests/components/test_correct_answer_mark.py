"""Tests for the <c-correct-answer-mark /> cotton component."""

from django_cotton.compiler_regex import CottonCompiler

from django.template import Context, Template

_cotton_compiler = CottonCompiler()


def _render(attrs: str = "") -> str:
    processed = _cotton_compiler.process(f"<c-correct-answer-mark {attrs} />")
    return Template(processed).render(Context({}))


def test_option_text_is_appended_to_the_correct_answer_mark() -> None:
    html = _render('option_text="Paris"')

    assert "Paris" in html


def test_icon_only_keeps_the_correct_words_for_screen_readers_only() -> None:
    html = _render('icon_only="true"')

    assert '<span class="sr-only">Correct answer</span>' in html


def test_icon_only_keeps_the_wrong_choice_words_for_screen_readers_only() -> None:
    html = _render('wrong_choice="true" icon_only="true"')

    assert '<span class="sr-only">Your answer</span>' in html
