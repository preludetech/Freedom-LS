"""The organisation settings section's configuration."""

from __future__ import annotations

from typing import cast

from panel_framework.scoping import ScopeDenied
from panel_framework.views import ObjectViewConfig

from django.db.models import Model
from django.http import HttpRequest

from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
    OrganisationSectionConfig,
)
from freedom_ls.educator_interface.panels.organisation_settings.instance_view import (
    OrganisationSettingsInstanceView,
)
from freedom_ls.learner_management.capabilities import can
from freedom_ls.learner_management.queries import CHANGE_ORGANISATION_SETTINGS
from freedom_ls.organisations.models import Organisation

__all__ = [
    "OrganisationSettingsConfig",
]


class OrganisationSettingsConfig(OrganisationSectionConfig, ObjectViewConfig):
    url_name = "organisation-settings"
    menu_label = "Organisation settings"
    icon = "settings"
    model = Organisation
    instance_view = OrganisationSettingsInstanceView
    view_capability = CHANGE_ORGANISATION_SETTINGS

    @classmethod
    def get_object(cls, request: HttpRequest) -> Model:
        return cast(OrganisationScopedRequest, request).organisation

    @classmethod
    def authorise_instance(cls, request: HttpRequest, instance: Model) -> None:
        if not can(request.user, CHANGE_ORGANISATION_SETTINGS, instance):
            raise ScopeDenied
