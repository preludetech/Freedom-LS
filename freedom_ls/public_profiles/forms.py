"""The forms of the public profile section."""

import functools
import hashlib
from collections.abc import Mapping
from typing import cast

from panel_framework.forms import SearchChoiceField

from django import forms
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import models
from django.utils import timezone
from django.utils.datastructures import MultiValueDict

from freedom_ls.public_profiles.cities import region_names, search_cities
from freedom_ls.public_profiles.countries import country_choices
from freedom_ls.public_profiles.handles import is_available, validate_handle_format
from freedom_ls.public_profiles.models import (
    City,
    ProfileLink,
    PublicProfile,
    WorkExperience,
)
from freedom_ls.public_profiles.month_year import MonthYearField
from freedom_ls.public_profiles.social_links import (
    SOCIAL_LINKS,
    SocialLink,
    SocialUrlField,
)


class _ProfileForm(forms.ModelForm):
    """A form for some of the profile's fields. It saves only those, so a page
    switched off while the form was being saved stays off."""

    def save(self, commit: bool = True) -> PublicProfile:
        profile = cast(PublicProfile, super().save(commit=False))
        if commit:
            profile.save(update_fields=[*self.fields, "updated_at"])
        return profile


class AboutForm(_ProfileForm):
    class Meta:
        model = PublicProfile
        fields = ["blurb", "open_to_work"]
        labels = {"blurb": "Blurb", "open_to_work": "Open to work"}


def _country_options() -> list[tuple[str, str]]:
    return [("", "---------"), *country_choices()]


class PlaceForm(_ProfileForm):
    # The choices live on the form, not the model, so a change to the bundled
    # list needs no migration.
    country = forms.ChoiceField(
        label="Country", choices=_country_options, required=False
    )
    region = forms.ChoiceField(
        label="Province",
        required=False,
        error_messages={"invalid_choice": "Choose a province in the selected country."},
    )
    city = SearchChoiceField(
        City.objects.all(),
        label="City",
        search=search_cities,
        search_with=("country", "region"),
        required=False,
        help_text="If your town is not listed, choose the nearest one.",
    )

    class Meta:
        model = PublicProfile
        fields = ["country", "region", "city", "willing_to_move"]
        labels = {"willing_to_move": "Willing to move"}

    def __init__(
        self,
        data: Mapping[str, object] | None = None,
        files: MultiValueDict[str, UploadedFile] | None = None,
        *,
        instance: PublicProfile | None = None,
        initial: dict[str, object] | None = None,
    ) -> None:
        super().__init__(data, files, instance=instance, initial=initial)
        city = cast(SearchChoiceField, self.fields["city"])
        # None when the query a search sends does not name the field.
        country = self["country"].value() or ""
        province = cast(forms.ChoiceField, self.fields["region"])
        if country:
            province.choices = [
                ("", "---------"),
                *((name, name) for name in region_names(country)),
            ]
        else:
            province.choices = [("", "Choose a country first.")]
        # Only the search is narrowed. The field keeps every city, so a city from
        # outside the country or province is shown back by name beside its error.
        city.search = functools.partial(
            search_cities, country=country, region=self["region"].value() or ""
        )
        if not country:
            city.no_results_message = "Choose a country first."

    def clean(self) -> dict[str, object]:
        cleaned = super().clean() or {}
        city = cleaned.get("city")
        if not city or "country" not in cleaned:
            return cleaned
        if city.country_code != cleaned["country"]:
            self.add_error(
                "city",
                ValidationError(
                    "Choose a town in the selected country.",
                    code="city_not_in_country",
                ),
            )
        # A refused province is not in `cleaned`, and already has its own error.
        elif "region" in cleaned:
            if not cleaned["region"]:
                cleaned["region"] = city.region
            elif city.region != cleaned["region"]:
                self.add_error(
                    "city",
                    ValidationError(
                        "Choose a town in the selected province.",
                        code="city_not_in_region",
                    ),
                )
        return cleaned


def _clears_fields_checkbox(*names: str) -> forms.CheckboxInput:
    """A checkbox whose script disables and clears the named controls while it
    is ticked."""
    return forms.CheckboxInput(
        attrs={
            "x-data": "clearsFields",
            "x-on:change": "sync",
            "data-clears": " ".join(names),
        }
    )


class WorkExperienceForm(forms.ModelForm):
    # Each is refused blank until the checkbox above it is ticked.
    no_optional_marker = ("organisation_name", "ended_on")

    self_employed = forms.BooleanField(
        label="Self-employed",
        required=False,
        widget=_clears_fields_checkbox("organisation_name"),
    )
    started_on = MonthYearField(label="Start date")
    works_here_now = forms.BooleanField(
        label="I work here now",
        required=False,
        # A MultiWidget names its selects name_0 and name_1.
        widget=_clears_fields_checkbox("ended_on_0", "ended_on_1"),
    )
    ended_on = MonthYearField(label="End date", required=False)

    class Meta:
        model = WorkExperience
        fields = [
            "job_title",
            "organisation_name",
            "started_on",
            "ended_on",
            "description",
        ]
        labels = {
            "job_title": "Job title",
            "organisation_name": "Organisation name",
            "description": "Description",
        }

    field_order = [
        "job_title",
        "self_employed",
        "organisation_name",
        "started_on",
        "works_here_now",
        "ended_on",
        "description",
    ]

    def get_initial_for_field(self, field: forms.Field, field_name: str) -> object:
        if field_name == "works_here_now":
            # A stored entry with no end date is a current job.
            return not self.instance._state.adding and self.instance.ended_on is None
        if field_name == "self_employed":
            # A stored entry with no organisation name is self-employed work.
            return (
                not self.instance._state.adding and not self.instance.organisation_name
            )
        return super().get_initial_for_field(field, field_name)

    def clean(self) -> dict[str, object]:
        cleaned = super().clean() or {}
        if cleaned.get("self_employed"):
            cleaned["organisation_name"] = ""
        # A refused name is not in `cleaned`, and already has its own error.
        elif cleaned.get("organisation_name") == "":
            self.add_error(
                "organisation_name",
                ValidationError(
                    "Enter an organisation name, or tick “Self-employed”.",
                    code="organisation_required",
                ),
            )
        if cleaned.get("works_here_now"):
            cleaned["ended_on"] = None
        elif "ended_on" in cleaned and cleaned["ended_on"] is None:
            self.add_error(
                "ended_on",
                ValidationError(
                    "Enter an end date, or tick “I work here now”.",
                    code="end_required",
                ),
            )
        # Every date is the first of its month, so comparing them compares months.
        this_month = timezone.localdate().replace(day=1)
        for name in ("started_on", "ended_on"):
            chosen = cleaned.get(name)
            if chosen and chosen > this_month:
                self.add_error(
                    name,
                    ValidationError(
                        "Enter a month that is not in the future.",
                        code="date_in_future",
                    ),
                )
        started_on, ended_on = cleaned.get("started_on"), cleaned.get("ended_on")
        if started_on and ended_on and ended_on < started_on:
            self.add_error(
                "ended_on",
                ValidationError(
                    "Enter an end date in or after the start month.",
                    code="end_before_start",
                ),
            )
        return cleaned


_LINKS_BY_FIELD = {link.field_name: link for link in SOCIAL_LINKS}


def _social_url_field(model_field: models.Field, **kwargs: object) -> SocialUrlField:
    return SocialUrlField(_LINKS_BY_FIELD[model_field.name])


class LinksForm(_ProfileForm):
    class Meta:
        model = PublicProfile
        fields = list(_LINKS_BY_FIELD)
        formfield_callback = _social_url_field


# The address of a link the person labels themselves: any host.
_OTHER_LINK = SocialLink("url", "Address", (), "a web", "example.com")


class ProfileLinkForm(forms.ModelForm):
    url = SocialUrlField(_OTHER_LINK, required=True)

    class Meta:
        model = ProfileLink
        fields = ["label", "url"]
        labels = {"label": "Label"}


HANDLE_UNAVAILABLE_MESSAGE = "That link is not available. Try another."


def handle_unavailable_error() -> ValidationError:
    """One error for a taken, held or reserved handle, so the form does not say
    which it was."""
    return ValidationError(HANDLE_UNAVAILABLE_MESSAGE, code="handle_unavailable")


class HandleInput(forms.TextInput):
    """A text box with the fixed start of the page's address in front of it."""

    template_name = "public_profiles/widgets/handle_input.html"

    def __init__(self, address: str) -> None:
        super().__init__(attrs={"autocapitalize": "none", "spellcheck": "false"})
        self.address = address

    def get_context(
        self, name: str, value: object, attrs: dict[str, object] | None
    ) -> dict[str, object]:
        context = super().get_context(name, value, attrs)
        context["widget"]["address"] = self.address
        return context


class HandleForm(forms.Form):
    handle = forms.CharField(label="Your link")

    def __init__(
        self,
        data: dict[str, str] | None = None,
        *,
        profile: PublicProfile,
        address: str,
        initial: dict[str, str] | None = None,
    ) -> None:
        super().__init__(data, initial=initial)
        self.profile = profile
        self.fields["handle"].widget = HandleInput(address)

    def clean_handle(self) -> str:
        handle = str(self.cleaned_data["handle"]).lower()
        validate_handle_format(handle)
        if not is_available(self.profile, handle):
            raise handle_unavailable_error()
        return handle


class _CurrentValueField(forms.CharField):
    """A hidden field that re-renders with this request's value, never the one
    posted."""

    widget = forms.HiddenInput

    def bound_data(self, data: object, initial: object) -> object:
        return initial


class SwitchOnForm(HandleForm):
    #: Names the text the dialog showed. A digest, because a browser may post
    #: line breaks changed.
    consent_digest = _CurrentValueField(required=False)

    def __init__(
        self,
        data: dict[str, str] | None = None,
        *,
        profile: PublicProfile,
        address: str,
        consent_text: str,
        initial: dict[str, str] | None = None,
    ) -> None:
        digest = hashlib.sha256(consent_text.encode()).hexdigest()
        super().__init__(
            data,
            profile=profile,
            address=address,
            initial={**(initial or {}), "consent_digest": digest},
        )

    def clean(self) -> dict[str, object]:
        cleaned = super().clean() or {}
        if cleaned.get("consent_digest") != self.initial["consent_digest"]:
            raise ValidationError(
                "The text below has changed. Read it, then switch on.",
                code="consent_text_changed",
            )
        return cleaned
