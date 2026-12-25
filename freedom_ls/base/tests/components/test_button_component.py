"""Tests for the <c-button /> cotton component's loading prop."""

import lxml.html
from django_cotton.compiler_regex import CottonCompiler
from lxml.html import HtmlElement

from django.template import Context, Template

_cotton_compiler = CottonCompiler()


class TestButtonLoadingProp:
    """Tests for the loading indicator behavior of <c-button />."""

    def _render(self, template_string: str) -> HtmlElement:
        processed = _cotton_compiler.process(template_string)
        rendered = Template(processed).render(Context())
        return lxml.html.fromstring(f"<div>{rendered}</div>")

    def _loading_labels(self, root: HtmlElement) -> list[str]:
        return [str(label) for label in root.xpath(".//@data-loading-label")]

    def test_a_plain_button_has_no_busy_state_and_is_no_menu_item(self) -> None:
        result = self._render("<c-button>Save</c-button>")

        assert self._loading_labels(result) == []
        assert "Save" in result.text_content()
        assert not result.xpath(".//*[@role='menuitem']")

    def test_loading_true_adds_a_labelled_busy_state_and_keeps_the_content(
        self,
    ) -> None:
        result = self._render('<c-button loading="true">Save</c-button>')

        [label] = self._loading_labels(result)
        assert label
        assert "Save" in result.text_content()

    def test_loading_span_carries_its_text_as_data_loading_label(self) -> None:
        result = self._render(
            '<c-button loading="true" loading_text="Deleting…">Delete</c-button>'
        )

        [busy] = result.xpath(".//*[@data-loading-label]")
        assert busy.get("data-loading-label") == "Deleting…"
        assert busy.text_content().strip() == "Deleting…"

    def test_loading_with_icon_left(self) -> None:
        result = self._render(
            '<c-button loading="true" icon_left="check">Save</c-button>'
        )

        assert len(self._loading_labels(result)) == 1
        assert result.xpath(".//*[@data-icon='check']")

    def test_dropdown_button_does_not_have_loading(self) -> None:
        """Loading prop only applies to standard buttons, not dropdown items."""
        result = self._render(
            '<c-button dropdown="true" loading="true">Item</c-button>'
        )

        assert self._loading_labels(result) == []
        assert "Item" in result.text_content()
