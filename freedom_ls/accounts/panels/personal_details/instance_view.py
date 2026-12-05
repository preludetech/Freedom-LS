"""The Personal details page: one stack of panels for the user's own row."""

from __future__ import annotations

from panel_framework.panels import PanelStack
from panel_framework.views import InstanceView

from .panels import (
    EmailAddressesPanel,
    NamePanel,
    PasswordPanel,
    ProfilePicturePanel,
)

#: The names of the panels that replaced allauth's email and change-password
#: pages, which redirect to them.
EMAIL_ADDRESSES_PANEL = "email-addresses"
PASSWORD_PANEL = "password"  # noqa: S105  # pragma: allowlist secret (a panel name)


class PersonalDetailsStack(PanelStack):
    title = "Personal details"
    children = {
        "name": NamePanel,
        "profile-picture": ProfilePicturePanel,
        EMAIL_ADDRESSES_PANEL: EmailAddressesPanel,
        PASSWORD_PANEL: PasswordPanel,
    }


class PersonalDetailsInstanceView(InstanceView):
    panel = PersonalDetailsStack
