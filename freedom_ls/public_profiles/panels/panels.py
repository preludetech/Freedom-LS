"""The panels of the public profile section."""

from typing import cast

from panel_framework.actions import PanelAction
from panel_framework.panels import FormPanel

from freedom_ls.public_profiles.models import PublicProfile

from .actions import ABOUT_CHANGED, CHANGE_OWN_PUBLIC_PROFILE, EditAboutAction


class AboutPanel(FormPanel):
    title = "About"
    model = PublicProfile
    capability = CHANGE_OWN_PUBLIC_PROFILE
    refresh_events = (ABOUT_CHANGED,)

    def get_actions(self) -> list[PanelAction]:
        return [EditAboutAction(cast(PublicProfile, self.instance))]
