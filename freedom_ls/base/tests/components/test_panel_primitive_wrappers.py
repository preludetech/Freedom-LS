"""FLS's panel-primitive wrappers render exactly what the component they stand in for rendered."""

from __future__ import annotations

import re
from datetime import UTC, datetime

import pytest
from django_cotton.compiler_regex import CottonCompiler
from lxml import html as lxml_html

from django.core.paginator import Paginator
from django.template import Context, Template
from django.test import RequestFactory
from django.utils import timezone

_cotton_compiler = CottonCompiler()


def _normalised(source: str, **context: object) -> str:
    rendered = Template(_cotton_compiler.process(source)).render(Context(context))
    fragment = lxml_html.fragment_fromstring(rendered, create_parent="div")
    text = re.sub(r"\s+", " ", lxml_html.tostring(fragment, encoding="unicode")).strip()
    # An end-of-file newline in a wrapper file trails the rendered output as one space.
    return re.sub(r" </div>$", "</div>", text)


def _pair(name: str, attributes: str = "", body: str = "Text") -> tuple[str, str]:
    return (
        f"<c-panel-{name} {attributes}>{body}</c-panel-{name}>",
        f"<c-{name} {attributes}>{body}</c-{name}>",
    )


CHIP_PAIRS = {
    "chip-warning": _pair("chip", 'variant="warning"'),
    "chip-xs": _pair("chip", 'size="xs"'),
    "chip-class": _pair("chip", 'class="shrink-0"'),
    "chip-data-attribute": _pair("chip", 'data-tone="ok"'),
}


BUTTON_PAIRS = {
    "button-secondary": _pair("button", 'variant="secondary"', "Go"),
    "button-small": _pair("button", 'size="small"', "Go"),
    "button-href": _pair("button", 'href="/x/"', "Go"),
    "button-loading": _pair("button", 'loading="true" loading_text="Wait"', "Go"),
    "button-dropdown": _pair("button", 'dropdown="true"', "Go"),
    "button-dropdown-error-tone": _pair("button", 'dropdown="true" tone="error"', "Go"),
    "button-icons": _pair("button", 'icon_left="user" icon_right="next"', "Go"),
    "button-disabled": _pair("button", 'disabled="disabled"', "Go"),
    "button-htmx-attribute": _pair("button", 'hx-post="/x/" class="w-full"', "Go"),
    "button-form-and-aria-props": _pair(
        "button",
        'type="submit" form="f" id="i" name="n" value="v" '
        'autofocus="true" aria_label="L" aria_describedby="d"',
        "Go",
    ),
    "button-group-right-with-class": _pair(
        "button-group", 'variant="right" class="ms-auto"', "Go"
    ),
}


ITEMS = '<c-panel-button dropdown="true">Edit</c-panel-button>'
ORIGINAL_ITEMS = '<c-button dropdown="true">Edit</c-button>'

DROPDOWN_PAIRS = {
    "dropdown-menu-secondary-trigger": (
        '<c-panel-dropdown-menu aria_label="More actions" trigger_variant="secondary" '
        f'trigger_size="small" panel_class="fixed w-64">{ITEMS}</c-panel-dropdown-menu>',
        '<c-dropdown-menu aria_label="More actions" trigger_class="btn btn-secondary btn-sm" '
        f'panel_class="fixed w-64">{ORIGINAL_ITEMS}</c-dropdown-menu>',
    ),
    "dropdown-menu-default-trigger": (
        f"<c-panel-dropdown-menu>{ITEMS}</c-panel-dropdown-menu>",
        f"<c-dropdown-menu>{ORIGINAL_ITEMS}</c-dropdown-menu>",
    ),
    "dropdown-menu-variant-without-size": (
        f'<c-panel-dropdown-menu trigger_variant="ghost">{ITEMS}</c-panel-dropdown-menu>',
        f'<c-dropdown-menu trigger_class="btn btn-ghost">{ORIGINAL_ITEMS}</c-dropdown-menu>',
    ),
    "dropdown-menu-trigger-class-wins-over-variant": (
        f'<c-panel-dropdown-menu trigger_class="flex w-full" trigger_variant="ghost">{ITEMS}</c-panel-dropdown-menu>',
        f'<c-dropdown-menu trigger_class="flex w-full">{ORIGINAL_ITEMS}</c-dropdown-menu>',
    ),
    "dropdown-menu-trigger-prop": (
        f'<c-panel-dropdown-menu trigger="Options" menu_label="Sort by" class="ms-2">{ITEMS}</c-panel-dropdown-menu>',
        f'<c-dropdown-menu trigger="Options" menu_label="Sort by" class="ms-2">{ORIGINAL_ITEMS}</c-dropdown-menu>',
    ),
    "dropdown-menu-trigger-slot": (
        '<c-panel-dropdown-menu><c-slot name="trigger">More <b>v</b></c-slot>'
        f"{ITEMS}</c-panel-dropdown-menu>",
        '<c-dropdown-menu><c-slot name="trigger">More <b>v</b></c-slot>'
        f"{ORIGINAL_ITEMS}</c-dropdown-menu>",
    ),
    "dropdown-menu-separator": (
        f"<c-panel-dropdown-menu>{ITEMS}<c-panel-dropdown-menu-separator />"
        f"{ITEMS}</c-panel-dropdown-menu>",
        f"<c-dropdown-menu>{ORIGINAL_ITEMS}<c-dropdown-menu-separator />"
        f"{ORIGINAL_ITEMS}</c-dropdown-menu>",
    ),
}


REMAINING_PAIRS = {
    "callout-warning": _pair(
        "callout", 'tone="warning" title="Heading" data-testid="x"'
    ),
    "callout-caller-margin": _pair("callout", 'class="mt-2"'),
    "callout-defaults": _pair("callout"),
    "back-link-href-and-htmx": _pair(
        "back-link", 'href="/x/" hx-get="/x/" hx-target="#main"'
    ),
    "page-narrow-flush": _pair("page", 'width="narrow" flush="true"'),
    "page-default-with-class": _pair("page", 'class="extra"'),
    "date": ('<c-panel-date :value="today" />', '<c-date :value="today" />'),
    "date-short": (
        '<c-panel-date :value="today" short />',
        '<c-date :value="today" short />',
    ),
    "datetime": (
        '<c-panel-datetime :value="moment" />',
        '<c-datetime :value="moment" />',
    ),
    "icon": ('<c-panel-icon name="close" />', '<c-icon name="close" />'),
    "icon-class-and-label": (
        '<c-panel-icon name="search" class="size-4" aria_label="Search" />',
        '<c-icon name="search" class="size-4" aria_label="Search" />',
    ),
}


def _differing(pairs: dict[str, tuple[str, str]], **context: object) -> list[str]:
    return [
        name
        for name, (wrapper, original) in pairs.items()
        if _normalised(wrapper, **context) != _normalised(original, **context)
    ]


def test_a_remaining_primitive_wrapper_renders_what_the_component_rendered() -> None:
    differing = _differing(
        REMAINING_PAIRS,
        today=timezone.localdate(),
        moment=datetime(2026, 11, 3, 7, 37, tzinfo=UTC),
    )

    assert differing == []


PAGINATION_PROPS = (
    ':page_obj="page_obj" base_url="/t/" table_id="tbl" sort_by="name" '
    'sort_order="desc" search_query="x y" extra_params="k=v" '
    'page_param_name="p" push_url="true" page_url="/here/" class="mt-2"'
)
PAGINATION_PAIRS = [
    pytest.param(
        f"<c-panel-pagination {PAGINATION_PROPS} />",
        f"<c-pagination {PAGINATION_PROPS} />",
        id="pagination-page-object",
    ),
    pytest.param(
        '<c-panel-pagination :page_obj="page_obj" base_url="/t/" />',
        '<c-pagination :page_obj="page_obj" base_url="/t/" />',
        id="pagination-page-object-defaults",
    ),
    pytest.param(
        '<c-panel-pagination :page_obj="page_obj" :links="links" base_url="/t/" '
        'table_id="tbl" page_url="/here/" />',
        '<c-pagination :page_obj="page_obj" :links="links" base_url="/t/" '
        'table_id="tbl" page_url="/here/" />',
        id="pagination-links",
    ),
]


def _links(number: int, num_pages: int) -> dict[str, object]:
    def changes(page: int) -> dict[str, int]:
        return {"page": page}

    return {
        "previous": {"changes": changes(number - 1)} if number > 1 else None,
        "next": {"changes": changes(number + 1)} if number < num_pages else None,
        "pages": [
            {"number": n, "current": n == number, "changes": changes(n)}
            for n in range(1, num_pages + 1)
        ]
        + [{"number": None}],
    }


@pytest.mark.parametrize("number", [1, 4, 7], ids=["first", "middle", "last"])
@pytest.mark.parametrize(("wrapper", "original"), PAGINATION_PAIRS)
def test_a_pagination_wrapper_renders_what_pagination_rendered(
    wrapper: str, original: str, number: int
) -> None:
    context = {
        "page_obj": Paginator(list(range(70)), 10).page(number),
        "links": _links(number, 7),
        "request": RequestFactory().get("/t/", {"sort": "name"}),
    }

    assert _normalised(wrapper, **context) == _normalised(original, **context)


def test_a_wrapper_renders_what_the_component_it_replaces_rendered() -> None:
    differing = _differing({**CHIP_PAIRS, **BUTTON_PAIRS, **DROPDOWN_PAIRS})

    assert differing == []
