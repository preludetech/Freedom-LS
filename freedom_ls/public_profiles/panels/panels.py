"""The panels of the public profile section."""

from typing import cast

from panel_framework.actions import PanelAction
from panel_framework.panels import FormPanel, Panel
from panel_framework.views import StatusBadge

from django.urls import reverse

from freedom_ls.public_profiles.models import PublicProfile

from .actions import (
    ABOUT_CHANGED,
    CHANGE_OWN_PUBLIC_PROFILE,
    LINKS_CHANGED,
    PUBLICATION_CHANGED,
    ChangeLinkAction,
    EditAboutAction,
    EditLinksAction,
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


class LinksPanel(FormPanel):
    title = "Links"
    model = PublicProfile
    capability = CHANGE_OWN_PUBLIC_PROFILE
    refresh_events = (LINKS_CHANGED,)

    def get_actions(self) -> list[PanelAction]:
        return [EditLinksAction(cast(PublicProfile, self.instance))]
