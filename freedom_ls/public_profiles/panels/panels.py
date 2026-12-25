"""The panels of the public profile section."""

from typing import cast

from panel_framework.actions import PanelAction
from panel_framework.panels import (
    EditableListPanel,
    EditableListSummary,
    FormPanel,
    InstanceDetailsPanel,
    Panel,
)
from panel_framework.views import StatusBadge

from django.db.models import Model, QuerySet
from django.urls import reverse

from freedom_ls.public_profiles.countries import country_name
from freedom_ls.public_profiles.forms import ProfileLinkForm, WorkExperienceForm
from freedom_ls.public_profiles.models import (
    ProfileLink,
    PublicProfile,
    WorkExperience,
)

from .actions import (
    ABOUT_CHANGED,
    CHANGE_OWN_PUBLIC_PROFILE,
    LINKS_CHANGED,
    OTHER_LINKS_CHANGED,
    PLACE_CHANGED,
    PUBLICATION_CHANGED,
    WORK_EXPERIENCE_CHANGED,
    ChangeLinkAction,
    EditAboutAction,
    EditLinksAction,
    EditPlaceAction,
    SwitchOffAction,
    SwitchOnAction,
)


class LinkAndVisibilityPanel(Panel):
    """Whether the page is on, its link, and the controls that change both."""

    title = "Link and visibility"
    model = PublicProfile
    capability = CHANGE_OWN_PUBLIC_PROFILE
    refresh_events = (PUBLICATION_CHANGED,)
    template_name = "public_profiles/panels/link_and_visibility.html"

    def get_actions(self) -> list[PanelAction]:
        return [SwitchOnAction(), SwitchOffAction(), ChangeLinkAction()]

    def get_context_data(self) -> dict[str, object]:
        profile = cast(PublicProfile, self.instance)
        has_name = bool(profile.public_name)
        if not profile.is_on:
            badge = StatusBadge(tone="muted", label="Off")
        elif has_name:
            badge = StatusBadge(tone="success", label="On")
        else:
            badge = StatusBadge(tone="warning", label="Hidden")
        link = ""
        if profile.is_on and has_name:
            current = profile.handles.get(is_current=True)
            link = self.request.build_absolute_uri(
                reverse("public_profiles:profile", kwargs={"handle": current.handle})
            )
        return {
            **super().get_context_data(),
            "badge": badge,
            "link": link,
            "is_hidden": profile.is_on and not has_name,
            "needs_name": not profile.is_on and not has_name,
            "preview_url": "" if profile.is_on else reverse("public_profiles:preview"),
            "personal_details_url": reverse(
                "accounts:account_profile",
                kwargs={"path_string": "personal-details"},
            ),
        }


class AboutPanel(FormPanel):
    title = "About"
    model = PublicProfile
    capability = CHANGE_OWN_PUBLIC_PROFILE
    refresh_events = (ABOUT_CHANGED,)

    def get_actions(self) -> list[PanelAction]:
        return [EditAboutAction(cast(PublicProfile, self.instance))]


class PlacePanel(InstanceDetailsPanel):
    title = "Place"
    model = PublicProfile
    capability = CHANGE_OWN_PUBLIC_PROFILE
    refresh_events = (PLACE_CHANGED,)
    template_name = "public_profiles/panels/place.html"

    def get_actions(self) -> list[PanelAction]:
        return [EditPlaceAction(cast(PublicProfile, self.instance))]

    def get_rows(self) -> list[dict[str, object]]:
        profile = cast(PublicProfile, self.instance)
        country = country_name(profile.country) or self.empty_value_display
        region = profile.region or self.empty_value_display
        city = profile.city.name if profile.city else self.empty_value_display
        return [
            self.detail_row("Country", country),
            self.detail_row("Province", region),
            self.detail_row("City", city),
            self.detail_row("Willing to move", profile.willing_to_move, "boolean"),
        ]


class WorkExperiencePanel(EditableListPanel):
    title = "Work experience"
    model = PublicProfile
    capability = CHANGE_OWN_PUBLIC_PROFILE
    form_class = WorkExperienceForm
    parent_field = "profile"
    noun = "work experience"
    empty_message = (
        "No work experience yet. Add your jobs, internships and volunteering."
    )
    refresh_events = (WORK_EXPERIENCE_CHANGED,)

    def get_entries(self) -> QuerySet[WorkExperience]:
        profile = cast(PublicProfile, self.instance)
        return WorkExperience.objects.filter(profile=profile).in_order()

    def get_summary(self, entry: Model) -> EditableListSummary:
        job = cast(WorkExperience, entry)
        return EditableListSummary(
            title=job.job_title,
            detail=f"{job.organisation_label}, {job.period}",
            body=job.description,
        )


class LinksPanel(FormPanel):
    title = "Links"
    model = PublicProfile
    capability = CHANGE_OWN_PUBLIC_PROFILE
    refresh_events = (LINKS_CHANGED,)

    def get_actions(self) -> list[PanelAction]:
        return [EditLinksAction(cast(PublicProfile, self.instance))]


class OtherLinksPanel(EditableListPanel):
    title = "Other links"
    model = PublicProfile
    capability = CHANGE_OWN_PUBLIC_PROFILE
    form_class = ProfileLinkForm
    parent_field = "profile"
    noun = "link"
    empty_message = (
        "No other links yet. Add a portfolio, a video or anything else you want "
        "to show."
    )
    refresh_events = (OTHER_LINKS_CHANGED,)

    def get_entries(self) -> QuerySet[ProfileLink]:
        profile = cast(PublicProfile, self.instance)
        return ProfileLink.objects.filter(profile=profile).in_order()

    def get_summary(self, entry: Model) -> EditableListSummary:
        link = cast(ProfileLink, entry)
        return EditableListSummary(title=link.label, detail=link.url)
