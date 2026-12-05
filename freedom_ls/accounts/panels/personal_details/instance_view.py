"""The Personal details page: one stack of panels for the user's own row."""

from __future__ import annotations

from panel_framework.panels import Panel, PanelStack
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
    """The profile picture on top, Name and Password side by side from `lg`
    below it, and the email addresses under them."""

    title = "Personal details"
    template_name = "accounts/panels/personal_details_stack.html"
    children = {
        "profile-picture": ProfilePicturePanel,
        "name": NamePanel,
        PASSWORD_PANEL: PasswordPanel,
        EMAIL_ADDRESSES_PANEL: EmailAddressesPanel,
    }
    paired = ("name", PASSWORD_PANEL)

    def get_context_data(self) -> dict[str, object]:
        context = super().get_context_data()
        leading: list[Panel] = []
        paired: list[Panel] = []
        trailing: list[Panel] = []
        for child in self.get_children():
            if child.ctx.name in self.paired:
                paired.append(child)
            elif paired:
                trailing.append(child)
            else:
                leading.append(child)
        context["leading"] = leading
        context["paired"] = paired
        context["trailing"] = trailing
        return context


class PersonalDetailsInstanceView(InstanceView):
    panel = PersonalDetailsStack
