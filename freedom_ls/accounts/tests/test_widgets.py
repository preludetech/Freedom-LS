import pytest
from lxml import html as lxml_html

from django import forms
from django.forms.renderers import DjangoTemplates

from freedom_ls.accounts.widgets import ShowHidePasswordInput


class PasswordForm(forms.Form):
    password = forms.CharField(
        widget=ShowHidePasswordInput(attrs={"autocomplete": "current-password"})
    )


class KeepValueForm(forms.Form):
    password = forms.CharField(widget=ShowHidePasswordInput(render_value=True))


def _parse(markup: str):
    return lxml_html.fragment_fromstring(markup, create_parent="root")


def _error_form() -> PasswordForm:
    form = PasswordForm(data={"password": ""})
    form.full_clean()
    return form


def _password_input(markup: str):
    return _parse(markup).cssselect("input")[0]


class TestInput:
    def test_input_is_a_password_input_with_its_own_attributes(self) -> None:
        field_input = _password_input(str(PasswordForm()["password"]))

        assert field_input.get("type") == "password"
        assert field_input.get("name") == "password"
        assert field_input.get("id") == "id_password"
        assert field_input.get("autocomplete") == "current-password"

    def test_input_carries_the_show_hide_attributes(self) -> None:
        field_input = _password_input(str(PasswordForm()["password"]))

        assert field_input.get("autocapitalize") == "none"
        assert field_input.get("autocorrect") == "off"
        assert field_input.get("spellcheck") == "false"
        assert field_input.get("x-ref") == "input"
        assert field_input.get("x-bind:type") == "inputType"

    def test_input_with_errors_names_the_error_it_is_described_by(self) -> None:
        form = _error_form()

        field_input = _password_input(str(form["password"]))

        assert field_input.get("aria-invalid") == "true"
        assert field_input.get("aria-describedby") == "id_password_error"

    def test_bound_value_is_dropped_by_default(self) -> None:
        form = PasswordForm(data={"password": "hunter2"})  # pragma: allowlist secret

        field_input = _password_input(str(form["password"]))

        assert field_input.get("value") is None

    def test_bound_value_is_kept_with_render_value(self) -> None:
        form = KeepValueForm(data={"password": "hunter2"})  # pragma: allowlist secret

        field_input = _password_input(str(form["password"]))

        assert field_input.get("value") == "hunter2"


class TestButton:
    def test_one_button_controls_the_input(self) -> None:
        root = _parse(str(PasswordForm()["password"]))

        buttons = root.cssselect("button")

        assert len(buttons) == 1
        assert buttons[0].get("type") == "button"
        assert buttons[0].get("x-cloak") is not None
        assert buttons[0].get("aria-controls") == "id_password"
        assert buttons[0].get("aria-label") == "Show password"

    def test_button_holds_both_icons(self) -> None:
        root = _parse(str(PasswordForm()["password"]))

        icons = [svg.get("data-icon") for svg in root.cssselect("button svg")]

        assert icons == ["show_password", "hide_password"]

    def test_polite_live_region_sits_beside_the_input(self) -> None:
        root = _parse(str(PasswordForm()["password"]))

        assert len(root.cssselect("span[aria-live='polite']")) == 1


class TestMarkup:
    def test_wrapper_is_a_span_and_output_holds_no_div(self) -> None:
        root = _parse(str(PasswordForm()["password"]))

        assert root[0].tag == "span"
        assert root.cssselect("div") == []

    def test_as_p_keeps_the_widget_inside_its_paragraph(self) -> None:
        root = _parse(PasswordForm().as_p())

        assert root.cssselect("p input") != []
        assert root.cssselect("p button") != []

    @pytest.mark.parametrize("renderer", [None, DjangoTemplates()])
    def test_icons_render_whichever_renderer_the_form_passes(
        self, renderer: DjangoTemplates | None
    ) -> None:
        form = PasswordForm(renderer=renderer)

        root = _parse(str(form["password"]))

        assert len(root.cssselect("button svg")) == 2
