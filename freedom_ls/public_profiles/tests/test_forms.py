"""What the work experience form takes as a pair of dates."""

from datetime import UTC, date, datetime

import pytest

from django import forms

from freedom_ls.public_profiles.factories import CityFactory, PublicProfileFactory
from freedom_ls.public_profiles.forms import (
    AboutForm,
    LinksForm,
    PlaceForm,
    WorkExperienceForm,
)
from freedom_ls.public_profiles.models import PublicProfile
from freedom_ls.public_profiles.publishing import switch_off

END_BEFORE_START = "end_before_start"


@pytest.fixture(autouse=True)
def mid_year(time_machine) -> None:
    # Mid-year, so the month after the current one is in a year on offer.
    time_machine.move_to(datetime(2026, 6, 15, 12, tzinfo=UTC), tick=False)


def _form(**overrides: str) -> WorkExperienceForm:
    return WorkExperienceForm(
        data={
            "job_title": "Farm hand",
            "organisation_name": "Family Farm",
            "started_on_0": "1",
            "started_on_1": "2022",
            "ended_on_0": "2",
            "ended_on_1": "2025",
            **overrides,
        }
    )


def _codes(form: forms.BaseForm) -> dict[str, list[str]]:
    return {
        field: [error.code for error in errors]
        for field, errors in form.errors.as_data().items()
    }


@pytest.mark.django_db
def test_dates_become_the_first_of_their_months():
    form = _form()

    assert form.is_valid()
    assert form.cleaned_data["started_on"] == date(2022, 1, 1)
    assert form.cleaned_data["ended_on"] == date(2025, 2, 1)


@pytest.mark.django_db
@pytest.mark.parametrize("field", ["started_on", "ended_on"])
@pytest.mark.parametrize("half", ["0", "1"])
def test_half_a_date_is_refused(field, half):
    form = _form(**{f"{field}_{half}": ""})

    assert _codes(form) == {field: ["date_incomplete"]}


@pytest.mark.django_db
def test_an_end_date_is_needed_unless_the_box_is_ticked():
    form = _form(ended_on_0="", ended_on_1="")

    assert _codes(form) == {"ended_on": ["end_required"]}


@pytest.mark.django_db
def test_an_organisation_name_is_needed_unless_self_employed_is_ticked():
    form = _form(organisation_name="")

    assert _codes(form) == {"organisation_name": ["organisation_required"]}


@pytest.mark.django_db
def test_ticking_self_employed_drops_a_posted_organisation_name():
    form = _form(self_employed="on")

    assert form.is_valid()
    assert form.cleaned_data["organisation_name"] == ""


@pytest.mark.django_db
def test_a_ticked_box_drops_a_posted_end_date():
    form = _form(works_here_now="on")

    assert form.is_valid()
    assert form.cleaned_data["ended_on"] is None


@pytest.mark.django_db
def test_the_current_month_passes_on_both_dates():
    form = _form(
        started_on_0="6", started_on_1="2026", ended_on_0="6", ended_on_1="2026"
    )

    assert form.is_valid()


@pytest.mark.django_db
def test_the_month_after_the_current_one_is_refused_on_either_date():
    form = _form(
        started_on_0="7", started_on_1="2026", ended_on_0="7", ended_on_1="2026"
    )

    assert _codes(form) == {
        "started_on": ["date_in_future"],
        "ended_on": ["date_in_future"],
    }


@pytest.mark.django_db
def test_an_end_the_month_before_its_start_is_refused():
    form = _form(
        started_on_0="3", started_on_1="2025", ended_on_0="2", ended_on_1="2025"
    )

    assert _codes(form) == {"ended_on": [END_BEFORE_START]}


def test_years_run_from_this_one_back_seventy():
    widget = WorkExperienceForm().fields["started_on"].widget.widgets[1]

    years = [value for value, _ in widget.choices if value != ""]

    assert years == list(range(2026, 1955, -1))


@pytest.mark.django_db
@pytest.mark.parametrize("country", ["NA", ""])
def test_a_city_outside_the_chosen_country_is_refused(mock_site_context, country):
    city = CityFactory(country_code="ZA")

    form = PlaceForm(
        {"country": country, "city": str(city.pk)}, instance=PublicProfileFactory()
    )

    assert not form.is_valid()
    assert [error.code for error in form.errors.as_data()["city"]] == [
        "city_not_in_country"
    ]


@pytest.mark.django_db
def test_a_city_outside_the_chosen_province_is_refused(mock_site_context):
    CityFactory(region="Free State")
    city = CityFactory(region="Western Cape")

    form = PlaceForm(
        {"country": "ZA", "region": "Free State", "city": str(city.pk)},
        instance=PublicProfileFactory(),
    )

    assert _codes(form) == {"city": ["city_not_in_region"]}


@pytest.mark.django_db
def test_a_province_of_another_country_is_refused(mock_site_context):
    CityFactory(region="Texas", country_code="US")
    city = CityFactory(region="Western Cape")

    form = PlaceForm(
        {"country": "ZA", "region": "Texas", "city": str(city.pk)},
        instance=PublicProfileFactory(),
    )

    assert _codes(form) == {"region": ["invalid_choice"]}


@pytest.mark.django_db
def test_a_city_of_the_chosen_country_fills_in_its_province(mock_site_context):
    city = CityFactory(region="Western Cape", country_code="ZA")

    form = PlaceForm(
        {"country": "ZA", "city": str(city.pk)}, instance=PublicProfileFactory()
    )

    assert form.is_valid(), form.errors
    assert form.cleaned_data["city"] == city
    assert form.cleaned_data["region"] == "Western Cape"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("form_class", "field", "value"),
    [
        (AboutForm, "blurb", "Hello"),
        (PlaceForm, "country", "ZA"),
        (LinksForm, "website_url", "https://ada.example"),
    ],
)
def test_a_save_started_before_a_switch_off_leaves_the_page_off(
    mock_site_context, form_class, field, value
):
    profile = PublicProfileFactory(is_on=True)
    read_while_on = PublicProfile.objects.get(pk=profile.pk)
    form = form_class({field: value}, instance=read_while_on)
    assert form.is_valid()
    switch_off(profile)

    form.save()

    stored = PublicProfile.objects.get(pk=profile.pk)
    assert (getattr(stored, field), stored.is_on) == (value, False)
