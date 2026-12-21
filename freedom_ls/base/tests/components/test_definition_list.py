"""Tests for the learner-side <c-definition-list /> and <c-definition-row /> pair."""

import lxml.html
from django_cotton.compiler_regex import CottonCompiler
from lxml.html import HtmlElement

from django.template import Context, Template

_cotton_compiler = CottonCompiler()


def _list(template_string: str) -> HtmlElement:
    rendered = Template(_cotton_compiler.process(template_string)).render(Context())
    [dl] = lxml.html.fromstring(f"<div>{rendered}</div>").xpath("./*")
    return dl


def test_the_list_is_a_dl_with_a_dt_and_dd_per_row() -> None:
    dl = _list(
        "<c-definition-list>"
        '<c-definition-row label="Questions">12</c-definition-row>'
        '<c-definition-row label="Pages">3</c-definition-row>'
        "</c-definition-list>"
    )

    pairs = [
        (dt.text_content().strip(), dt.getnext().text_content().strip())
        for dt in dl.xpath("./div/dt")
    ]
    assert (dl.tag, pairs) == ("dl", [("Questions", "12"), ("Pages", "3")])


def test_the_value_slot_may_hold_markup() -> None:
    dl = _list(
        '<c-definition-list><c-definition-row label="Attempts">'
        '1 of 4 used <span data-testid="badge">Passed</span>'
        "</c-definition-row></c-definition-list>"
    )

    assert dl.xpath("./div/dd/span[@data-testid='badge']")


def test_attrs_and_class_pass_through_on_the_list() -> None:
    dl = _list(
        '<c-definition-list class="mt-4" data-testid="settings"></c-definition-list>'
    )

    assert dl.get("data-testid") == "settings"
    assert "mt-4" in dl.get("class").split()


def test_attrs_pass_through_on_the_row() -> None:
    dl = _list(
        '<c-definition-list><c-definition-row label="Pages" data-testid="row">'
        "3</c-definition-row></c-definition-list>"
    )

    assert dl.xpath("./div")[0].get("data-testid") == "row"
