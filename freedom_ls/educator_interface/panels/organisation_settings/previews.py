"""What the logo previews draw: an organisation's logos as the learner side
would show them, or the example organisation's when a dialog has none to
show."""

from __future__ import annotations

from dataclasses import dataclass

from django.templatetags.static import static

from freedom_ls.organisations.models import LOGO_FIELD_NAMES, Organisation

__all__ = [
    "EXAMPLE_ORGANISATION_NAME",
    "LogoImage",
    "OrganisationPreview",
    "example_preview",
    "organisation_preview",
]

EXAMPLE_ORGANISATION_NAME = "Your Brand"


@dataclass(frozen=True)
class LogoImage:
    url: str


@dataclass(frozen=True)
class OrganisationPreview:
    """The parts of an organisation the learner components read. Never the
    site's default organisation, so a component that hides itself for the
    default still draws the preview."""

    name: str
    initials: str | None
    logo: LogoImage | None
    logo_on_dark: LogoImage | None
    profile_logo: LogoImage | None
    is_default: bool = False


def organisation_preview(organisation: Organisation) -> OrganisationPreview:
    images = {
        name: LogoImage(getattr(organisation, name).url)
        if getattr(organisation, name)
        else None
        for name in LOGO_FIELD_NAMES
    }
    return OrganisationPreview(
        name=organisation.name,
        initials=organisation.initials,
        logo=images["logo"],
        logo_on_dark=images["logo_on_dark"],
        profile_logo=images["profile_logo"],
    )


def example_preview() -> OrganisationPreview:
    """The "Your Brand" organisation the user manual is drawn with."""
    images = {
        name: LogoImage(static(f"educator_interface/img/example-logos/{name}.png"))
        for name in LOGO_FIELD_NAMES
    }
    return OrganisationPreview(
        name=EXAMPLE_ORGANISATION_NAME,
        initials="YB",
        logo=images["logo"],
        logo_on_dark=images["logo_on_dark"],
        profile_logo=images["profile_logo"],
    )
