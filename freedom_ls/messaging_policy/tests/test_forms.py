"""The messaging settings form and its Use default label."""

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
    MessagingSettingsForm,
    default_lines,
    describe_default,
)
from freedom_ls.messaging_policy.inherited import InheritedValue
from freedom_ls.messaging_policy.models import FLAG_NAMES
from freedom_ls.organisations.factories import OrganisationFactory


def test_the_default_names_the_platform_default() -> None:
    assert (
        describe_default([InheritedValue("closed", "settings", "", "")])
        == "Closed (platform default)"
    )


def test_the_default_names_the_site() -> None:
    assert describe_default([InheritedValue("open", "site", "", "")]) == "Open (site)"


@pytest.mark.parametrize(
    ("layer", "expected"),
    [
        ("organisation", "Open (organisation Acme)"),
        ("cohort", "Open (cohort Acme)"),
    ],
)
def test_the_default_names_the_record_that_supplied_the_value(
    layer: str, expected: str
) -> None:
    assert describe_default([InheritedValue("open", layer, "Acme", "")]) == expected


def test_contexts_that_agree_read_as_one_value_with_the_source_they_share() -> None:
    values = [
        InheritedValue("open", "organisation", "Acme", "Cohort A"),
        InheritedValue("open", "organisation", "Acme", "Cohort B"),
    ]

    assert describe_default(values) == "Open (organisation Acme)"
    assert default_lines(values) == []


def test_contexts_that_agree_on_value_but_not_source_name_no_source() -> None:
    values = [
        InheritedValue("open", "cohort", "Cohort A", "Cohort A"),
        InheritedValue("open", "site", "", "Cohort B"),
    ]

    assert describe_default(values) == "Open"
    assert default_lines(values) == []


def test_contexts_that_disagree_give_no_single_default_and_list_each_context() -> None:
    values = [
        InheritedValue("open", "cohort", "Cohort A", "Cohort A"),
        InheritedValue("closed", "settings", "", "Cohort B"),
    ]

    assert describe_default(values) == ""
    assert default_lines(values) == [
        "Cohort A: Open (cohort)",
        "Cohort B: Closed (platform default)",
    ]


def test_a_context_line_names_another_record_that_supplied_its_value() -> None:
    values = [
        InheritedValue("open", "organisation", "Acme", "Cohort A"),
        InheritedValue("closed", "settings", "", "Cohort B"),
    ]

    assert default_lines(values) == [
        "Cohort A: Open (organisation Acme)",
        "Cohort B: Closed (platform default)",
    ]


def test_a_registration_context_line_does_not_repeat_its_own_name() -> None:
    values = [
        InheritedValue("closed", "settings", "", "Own course"),
        InheritedValue(
            "open",
            "registration",
            "Cohort course via Cohort A",
            "Cohort course via Cohort A",
        ),
    ]

    assert default_lines(values) == [
        "Own course: Closed (platform default)",
        "Cohort course via Cohort A: Open (registration)",
    ]


@pytest.mark.django_db
def test_the_form_starts_at_use_default_for_an_owner_with_no_row(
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
    assert dict(field.choices) == {
        "inherit": "Use default",
        "open": "Open",
        "closed": "Closed",
    }
    assert form.defaults["learner_to_educator"] == "Closed (site)"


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
        choices=[("inherit", "Use default"), ("open", "Open"), ("closed", "Closed")],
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
    html = _row("Open (site)")
    document = lxml.html.fromstring(html)

    assert "Default: Open (site)" in document.text_content()
    (label,) = document.cssselect("label[for=id_learner_to_educator]")
    assert label.text_content() == "Current setting for Flag"
    (select,) = document.cssselect("select#id_learner_to_educator")
    assert [option.text for option in select.cssselect("option")] == [
        "Use default",
        "Open",
        "Closed",
    ]
    assert select.cssselect("option[selected]")[0].get("value") == "inherit"
    assert document.cssselect("button") == []
    assert document.cssselect("input[type=radio]") == []


def test_a_record_name_with_markup_renders_escaped_in_the_default() -> None:
    html = _row(
        describe_default(
            [InheritedValue("open", "cohort", "<script>alert(1)</script>", "")]
        )
    )

    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_a_cohort_named_with_markup_renders_escaped_in_the_per_context_list() -> None:
    values = [
        InheritedValue(
            "open", "cohort", "<script>alert(1)</script>", "<script>alert(1)</script>"
        ),
        InheritedValue("closed", "settings", "", "Cohort B"),
    ]

    html = _row(describe_default(values), default_lines(values))

    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;: Open" in html
    assert "Cohort B: Closed (platform default)" in html
