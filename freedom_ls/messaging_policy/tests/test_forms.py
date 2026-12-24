"""The messaging settings form and what it says each flag inherits."""

from __future__ import annotations

import lxml.html
import pytest
from pytest_django.fixtures import SettingsWrapper

from django import forms
from django.contrib.sites.models import Site
from django.http import QueryDict
from django.template.loader import render_to_string

from freedom_ls.messaging_policy.factories import (
    OrganisationMessagingConfigFactory,
    SiteMessagingConfigFactory,
)
from freedom_ls.messaging_policy.forms import (
    CHOICE_LABELS,
    INHERITED_PLACES,
    MessagingSettingsForm,
    default_lines,
    describe_default,
)
from freedom_ls.messaging_policy.inherited import InheritedValue
from freedom_ls.messaging_policy.models import FLAG_NAMES, MessagingFlag
from freedom_ls.organisations.factories import OrganisationFactory


@pytest.mark.parametrize(
    "layer", ["registration", "cohort", "organisation", "site", "settings"]
)
def test_the_default_names_the_place_and_the_value(layer: str) -> None:
    line = describe_default([InheritedValue("open", layer, "")])

    assert INHERITED_PLACES[layer] in line
    assert CHOICE_LABELS[MessagingFlag.OPEN] in line


def test_contexts_inheriting_from_one_kind_of_place_count_as_one_place() -> None:
    values = [
        InheritedValue("open", "cohort", "Cohort A"),
        InheritedValue("open", "cohort", "Cohort B"),
    ]

    assert describe_default(values) == describe_default(values[:1])
    assert default_lines(values) == []


def test_contexts_that_agree_from_different_places_name_neither() -> None:
    values = [
        InheritedValue("open", "cohort", "Cohort A"),
        InheritedValue("open", "site", "Cohort B"),
    ]

    line = describe_default(values)

    assert CHOICE_LABELS[MessagingFlag.OPEN] in line
    assert INHERITED_PLACES["cohort"] not in line
    assert INHERITED_PLACES["site"] not in line
    assert default_lines(values) == []


def test_contexts_that_disagree_give_no_single_default_and_list_each_context() -> None:
    values = [
        InheritedValue("open", "cohort", "Cohort A"),
        InheritedValue("closed", "settings", "Cohort B"),
    ]

    assert describe_default(values) == ""
    first, second = default_lines(values)
    for line, value in zip((first, second), values, strict=True):
        assert value.context in line
        assert CHOICE_LABELS[MessagingFlag(value.value)] in line
        assert INHERITED_PLACES[value.source] in line


@pytest.mark.django_db
def test_the_form_starts_at_inherit_for_an_owner_with_no_row(
    mock_site_context: Site,
) -> None:
    form = MessagingSettingsForm(OrganisationFactory(), FLAG_NAMES)

    assert {flag: form.fields[flag].initial for flag in FLAG_NAMES} == dict.fromkeys(
        FLAG_NAMES, "inherit"
    )


@pytest.mark.django_db
def test_the_form_starts_at_the_owners_stored_choice(mock_site_context: Site) -> None:
    organisation = OrganisationFactory()
    OrganisationMessagingConfigFactory(
        organisation=organisation, learner_to_educator="closed"
    )

    form = MessagingSettingsForm(organisation, FLAG_NAMES)

    assert form.fields["learner_to_educator"].initial == "closed"
    assert form.fields["learner_to_cohort_peer"].initial == "inherit"


@pytest.mark.django_db
def test_each_flag_is_a_select_of_three_plain_choices_with_its_default_beside_it(
    mock_site_context: Site, settings: SettingsWrapper
) -> None:
    SiteMessagingConfigFactory(learner_to_educator="closed")

    form = MessagingSettingsForm(OrganisationFactory(), FLAG_NAMES)

    field = form["learner_to_educator"].field
    assert isinstance(field.widget, forms.Select)
    assert list(dict(field.choices)) == ["inherit", "open", "closed"]
    line = form.defaults["learner_to_educator"]
    assert INHERITED_PLACES["site"] in line
    assert CHOICE_LABELS[MessagingFlag.CLOSED] in line


@pytest.mark.django_db
def test_a_value_outside_the_three_choices_is_invalid(mock_site_context: Site) -> None:
    data = QueryDict("", mutable=True)
    data.update(dict.fromkeys(FLAG_NAMES, "open"))
    data["learner_to_educator"] = "maybe"

    form = MessagingSettingsForm(OrganisationFactory(), FLAG_NAMES, data)

    assert not form.is_valid()
    assert list(form.errors) == ["learner_to_educator"]


class _FlagForm(forms.Form):
    learner_to_educator = forms.ChoiceField(
        label="Flag",
        choices=[("inherit", "Inherit"), ("open", "Open"), ("closed", "Closed")],
        initial="inherit",
    )


def _row(default: str = "", lines: list[str] | None = None) -> str:
    return render_to_string(
        "messaging_policy/partials/messaging_setting_row.html",
        {
            "field": _FlagForm()["learner_to_educator"],
            "default": default,
            "default_lines": lines or [],
        },
    )


def test_a_row_is_its_label_its_default_and_a_current_setting_select() -> None:
    html = _row("supplied default")
    document = lxml.html.fromstring(html)

    (default,) = document.cssselect("[data-default]")
    assert "supplied default" in default.text_content()
    assert document.cssselect("[data-default-lines]") == []
    (label,) = document.cssselect("label[for=id_learner_to_educator]")
    assert label.text_content() == "Current setting for Flag"
    (select,) = document.cssselect("select#id_learner_to_educator")
    assert [option.text for option in select.cssselect("option")] == [
        "Inherit",
        "Open",
        "Closed",
    ]
    assert select.cssselect("option[selected]")[0].get("value") == "inherit"
    assert document.cssselect("button") == []
    assert document.cssselect("input[type=radio]") == []


def test_a_cohort_named_with_markup_renders_escaped_in_the_per_context_list() -> None:
    values = [
        InheritedValue("open", "cohort", "<script>alert(1)</script>"),
        InheritedValue("closed", "settings", "Cohort B"),
    ]

    html = _row(describe_default(values), default_lines(values))

    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    lines = lxml.html.fromstring(html).cssselect("[data-default-lines] li")
    assert len(lines) == len(values)
