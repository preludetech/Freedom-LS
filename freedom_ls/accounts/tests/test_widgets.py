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


def test_default_render_is_a_password_input_with_one_show_hide_button() -> None:
    root = _parse(str(PasswordForm()["password"]))

    field_input = root.cssselect("input")[0]
    assert field_input.get("type") == "password"
    assert field_input.get("name") == "password"
    assert field_input.get("id") == "id_password"
    assert field_input.get("autocomplete") == "current-password"
    assert field_input.get("autocapitalize") == "none"
    assert field_input.get("autocorrect") == "off"
    assert field_input.get("spellcheck") == "false"
    assert field_input.get("x-ref") == "input"
    assert field_input.get("x-bind:type") == "inputType"
    (button,) = root.cssselect("button")
    assert button.get("type") == "button"
    assert button.get("x-cloak") is not None
    assert button.get("aria-controls") == "id_password"
    assert button.get("aria-label")
    assert [svg.get("data-icon") for svg in button.cssselect("svg")] == [
        "show_password",
        "hide_password",
    ]
    assert len(root.cssselect("span[aria-live='polite']")) == 1
    # A div would end an enclosing paragraph.
    assert root[0].tag == "span"
    assert root.cssselect("div") == []


def test_input_with_errors_names_the_error_it_is_described_by() -> None:
    form = _error_form()

    field_input = _password_input(str(form["password"]))

    assert field_input.get("aria-invalid") == "true"
    assert field_input.get("aria-describedby") == "id_password_error"


def test_bound_value_is_dropped_by_default() -> None:
    form = PasswordForm(data={"password": "hunter2"})  # pragma: allowlist secret

    field_input = _password_input(str(form["password"]))

    assert field_input.get("value") is None


def test_bound_value_is_kept_with_render_value() -> None:
    form = KeepValueForm(data={"password": "hunter2"})  # pragma: allowlist secret

    field_input = _password_input(str(form["password"]))

    assert field_input.get("value") == "hunter2"


def test_as_p_keeps_the_widget_inside_its_paragraph() -> None:
    root = _parse(PasswordForm().as_p())

    assert root.cssselect("p input") != []
    assert root.cssselect("p button") != []


def test_icons_render_with_a_django_templates_renderer() -> None:
    form = PasswordForm(renderer=DjangoTemplates())

    root = _parse(str(form["password"]))

    assert len(root.cssselect("button svg")) == 2
