"""Assertions shared by the tests of pages that render in the panel framework's
shell inside FLS's own document."""

from __future__ import annotations

import lxml.html


def is_after(
    later: lxml.html.HtmlElement,
    earlier: lxml.html.HtmlElement,
) -> bool:
    """Whether `later` comes after `earlier` in document order."""
    root = later.getroottree().getroot()
    order = {element: position for position, element in enumerate(root.iter())}
    return order[later] > order[earlier]


def count_scripts_containing(page: lxml.html.HtmlElement, fragment: str) -> int:
    """The number of `<script src>` elements whose `src` contains `fragment`."""
    return sum(
        1 for script in page.cssselect("script[src]") if fragment in script.get("src")
    )


def assert_renders_one_shell(html: str) -> None:
    """A shell page inside FLS's own document: one of everything the two
    documents could each have brought, and the page's only <main> is the shell's."""
    page = lxml.html.fromstring(html)
    assert page.cssselect("header.header")
    mains = page.cssselect("main")
    assert [main.get("id") for main in mains] == ["interface-main"]
    footers = page.cssselect("body > footer")
    assert len(footers) == 1
    assert is_after(footers[0], mains[0])
    for src_fragment in ("htmx", "alpinejs/csp", "shell-components.js"):
        assert count_scripts_containing(page, src_fragment) == 1, src_fragment
    for element_id in (
        "toast-region-polite",
        "toast-region-assertive",
        "scope-announcer",
    ):
        assert len(page.cssselect(f"#{element_id}")) == 1, element_id
    assert not page.cssselect("#interface-main #scope-announcer")
