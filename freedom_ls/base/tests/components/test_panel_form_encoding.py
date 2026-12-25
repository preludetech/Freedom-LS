"""The panel framework's modal and inline record forms, as FLS renders them, send
files only when the form has a file field."""

from __future__ import annotations

from collections.abc import Callable

import lxml.html
import pytest

from django import forms
from django.template.loader import render_to_string


class _TextFieldsForm(forms.Form):
    name = forms.CharField()


class _FileFieldForm(forms.Form):
    attachment = forms.FileField()


def _modal_form(form: forms.Form) -> str:
    return render_to_string(
        "panel_framework/modal/form.html",
        {
            "form": form,
            "form_title": "Add",
            "action_url": "/x",
            "submit_buttons": [{"label": "Save", "variant": "primary"}],
        },
    )


def _inline_form(form: forms.Form) -> str:
    return render_to_string(
        "panel_framework/partials/inline_record_form.html",
        {"form": form, "action_url": "/x", "form_id": "stub-form"},
    )


@pytest.mark.parametrize("render", [_modal_form, _inline_form])
@pytest.mark.parametrize(
    ("form_class", "encoding"),
    [(_TextFieldsForm, None), (_FileFieldForm, "multipart/form-data")],
)
def test_a_form_is_multipart_only_when_it_has_a_file_field(
    render: Callable[[forms.Form], str],
    form_class: type[forms.Form],
    encoding: str | None,
) -> None:
    markup = render(form_class())

    [form] = lxml.html.fromstring(f"<div>{markup}</div>").xpath(".//form")
    assert (form.get("enctype"), form.get("hx-encoding")) == (encoding, encoding)
