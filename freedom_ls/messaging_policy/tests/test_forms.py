"""The messaging settings form and its Use default label."""

from __future__ import annotations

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
    describe_default,
)
from freedom_ls.messaging_policy.inherited import InheritedValue
from freedom_ls.messaging_policy.models import FLAG_NAMES
from freedom_ls.organisations.factories import OrganisationFactory


def test_the_default_label_names_the_platform_default() -> None:
    assert (
        describe_default([InheritedValue("closed", "settings", "", "")])
        == "Use default: Closed, from the platform default"
    )


def test_the_default_label_names_the_site_settings() -> None:
    assert (
        describe_default([InheritedValue("open", "site", "", "")])
        == "Use default: Open, from the site settings"
    )


@pytest.mark.parametrize(
    ("layer", "expected"),
    [
        ("organisation", "Use default: Open, from organisation Acme"),
        ("cohort", "Use default: Open, from cohort Acme"),
    ],
)
def test_the_default_label_names_the_record_that_supplied_the_value(
    layer: str, expected: str
) -> None:
    assert describe_default([InheritedValue("open", layer, "Acme", "")]) == expected


def test_the_default_label_names_each_context_of_an_owner_with_several() -> None:
    label = describe_default(
        [
            InheritedValue("open", "cohort", "Cohort A", "Course 1"),
            InheritedValue("closed", "settings", "", "Course 2"),
        ]
    )

    assert label == (
        "Use default: Course 1: Open, from cohort Cohort A; "
        "Course 2: Closed, from the platform default"
    )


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
def test_the_use_default_choice_carries_the_inherited_value(
    mock_site_context: Site, settings: SettingsWrapper
) -> None:
    SiteMessagingConfigFactory(learner_to_educator="closed")

    form = MessagingSettingsForm(OrganisationFactory(), FLAG_NAMES)

    choices = dict(form["learner_to_educator"].field.choices)
    assert choices["inherit"] == "Use default: Closed, from the site settings"
    assert choices["open"] == "Open"
    assert choices["closed"] == "Closed"


@pytest.mark.django_db
def test_a_value_outside_the_three_choices_is_invalid(mock_site_context: Site) -> None:
    data = QueryDict("", mutable=True)
    data.update(dict.fromkeys(FLAG_NAMES, "open"))
    data["learner_to_educator"] = "maybe"

    form = MessagingSettingsForm(OrganisationFactory(), FLAG_NAMES, data)

    assert not form.is_valid()
    assert list(form.errors) == ["learner_to_educator"]


def test_a_record_name_with_markup_renders_escaped_in_the_radio_label() -> None:
    class _Form(forms.Form):
        learner_to_educator = forms.ChoiceField(
            label="Flag",
            widget=forms.RadioSelect,
            choices=[
                (
                    "inherit",
                    describe_default(
                        [
                            InheritedValue(
                                "open", "cohort", "<script>alert(1)</script>", ""
                            )
                        ]
                    ),
                )
            ],
        )

    html = render_to_string(
        "messaging_policy/partials/messaging_setting_row.html",
        {"field": _Form()["learner_to_educator"], "note": ""},
    )

    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
