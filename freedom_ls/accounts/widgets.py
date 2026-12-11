from __future__ import annotations

from django import forms
from django.forms.renderers import BaseRenderer, get_default_renderer
from django.template.loader import get_template
from django.utils.safestring import SafeString

_SHOW_HIDE_INPUT_ATTRS: dict[str, str | bool] = {
    "autocapitalize": "none",
    "autocorrect": "off",
    "spellcheck": "false",
    "x-ref": "input",
    "x-bind:type": "inputType",
}


class ShowHidePasswordInput(forms.PasswordInput):
    """A password input with a button that shows and hides the typed password."""

    wrapper_template_name = "accounts/widgets/show_hide_password.html"

    def build_attrs(
        self,
        base_attrs: dict[str, str | bool],
        extra_attrs: dict[str, str | bool] | None = None,
    ) -> dict[str, str | bool]:
        # Added after the caller's attrs so no form can drop them.
        return {
            **super().build_attrs(base_attrs, extra_attrs),
            **_SHOW_HIDE_INPUT_ATTRS,
        }

    def render(
        self,
        name: str,
        value: object,
        attrs: dict[str, str | bool] | None = None,
        renderer: BaseRenderer | None = None,
    ) -> SafeString:
        # The input renders through the form's renderer so every attribute
        # comes out as Django writes it. The wrapper renders through the project
        # engine, which has the Cotton loader <c-icon> needs and the form's
        # default renderer lacks.
        input_html = (
            (renderer or get_default_renderer())
            .get_template(self.template_name)
            .render(self.get_context(name, value, attrs))
        )
        # The stubs type the template's output as str.
        return SafeString(  # nosec B703 B308  # the template engine has already escaped this output
            get_template(self.wrapper_template_name).render(
                {
                    "input": input_html,
                    "input_id": self.build_attrs(self.attrs, attrs).get("id", ""),
                }
            )
        )
