"""The forms of the public profile section."""

import hashlib

from django import forms
from django.core.exceptions import ValidationError
from django.db import models

from freedom_ls.public_profiles.handles import is_available, validate_handle_format
from freedom_ls.public_profiles.models import PublicProfile
from freedom_ls.public_profiles.social_links import SOCIAL_LINKS, SocialUrlField


class AboutForm(forms.ModelForm):
    class Meta:
        model = PublicProfile
        fields = ["blurb", "open_to_work"]
        labels = {"blurb": "Blurb", "open_to_work": "Open to work"}


_LINKS_BY_FIELD = {link.field_name: link for link in SOCIAL_LINKS}


def _social_url_field(model_field: models.Field, **kwargs: object) -> SocialUrlField:
    return SocialUrlField(_LINKS_BY_FIELD[model_field.name])


class LinksForm(forms.ModelForm):
    class Meta:
        model = PublicProfile
        fields = list(_LINKS_BY_FIELD)
        formfield_callback = _social_url_field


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
