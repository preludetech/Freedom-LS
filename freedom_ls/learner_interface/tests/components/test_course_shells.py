"""Tests for the <c-course-card-shell /> eyebrow slot and the exam runner shell."""

import lxml.html
import pytest
from django_cotton.compiler_regex import CottonCompiler

from django.template import Context, Template
from django.template.loader import render_to_string
from django.test import RequestFactory

_cotton_compiler = CottonCompiler()


def _render(component: str, eyebrow: str) -> str:
    processed = _cotton_compiler.process(
        f'<c-{component} accent_slot_key="1" icon="" icon_fallback="" title="T">'
        f'<c-slot name="eyebrow">{eyebrow}</c-slot>'
        "<h3>T</h3>"
        f"</c-{component}>"
    )
    return Template(processed).render(Context({}))


@pytest.mark.django_db
def test_card_shell_skips_the_eyebrow_wrapper_for_a_whitespace_slot(
    mock_site_context,
):
    result = _render("course-card-shell", "\n    \n")

    [title] = lxml.html.fromstring(result).cssselect("h3")
    assert title.getprevious() is None


@pytest.mark.django_db
def test_card_shell_wraps_an_eyebrow_with_text(mock_site_context):
    result = _render("course-card-shell", "<p>Registered</p>")

    [title] = lxml.html.fromstring(result).cssselect("h3")
    wrapper = title.getprevious()
    assert wrapper.tag == "div"
    assert [child.text for child in wrapper] == ["Registered"]


@pytest.mark.django_db
def test_exam_runner_base_renders_no_footer(mock_site_context):
    request = RequestFactory().get("/")

    body = render_to_string("learner_interface/_exam_runner_base.html", request=request)

    assert "<footer" not in body
