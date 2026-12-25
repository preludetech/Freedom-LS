"""The public profile section's page: one stack of panels for the user's own
profile."""

from panel_framework.panels import PanelStack
from panel_framework.views import InstanceView

from .panels import AboutPanel, LinkAndVisibilityPanel, LinksPanel


class PublicProfileStack(PanelStack):
    children = {
        "link_and_visibility": LinkAndVisibilityPanel,
        "about": AboutPanel,
        "links": LinksPanel,
    }


class PublicProfileInstanceView(InstanceView):
    panel = PublicProfileStack
