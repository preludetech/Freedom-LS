"""How the educator interface finds, authorises and remembers its organisation."""

from __future__ import annotations

from typing import cast

from panel_framework.scoping import ScopeConfig, resolve_scope

from django.contrib.auth.base_user import AbstractBaseUser
from django.http import HttpRequest

from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.learner_management.queries import organisations_accessible_to
from freedom_ls.organisations.forms import OrganisationCreateForm
from freedom_ls.organisations.models import Organisation

__all__ = [
    "EDUCATOR_SCOPE",
    "INTERFACE_URL_NAME",
    "may_create_organisation",
    "resolve_organisation",
]

INTERFACE_URL_NAME = "educator_interface:interface"


def may_create_organisation(user: AbstractBaseUser) -> bool:
    """Only a superuser creates an organisation: no role grants it."""
    return bool(getattr(user, "is_superuser", False))


EDUCATOR_SCOPE = ScopeConfig(
    model=Organisation,
    accessible_to=organisations_accessible_to,
    request_attr="organisation",
    url_kwarg="organisation_slug",
    # Sessions already hold this key, so renaming it would drop every
    # signed-in educator's remembered organisation.
    session_key="educator_interface_last_organisation_slug",
    may_create=may_create_organisation,
    create_form_class=OrganisationCreateForm,
    create_url_name="educator_interface:scope_create",
)


def resolve_organisation(
    request: HttpRequest, organisation_slug: str
) -> OrganisationScopedRequest:
    """Resolve and authorise the organisation in the URL for a page that
    lives outside the panel interface, such as a file download.

    Selecting an organisation is an authorisation decision, not a filter:
    unlike Site, which is derived from the request host and cannot be
    forged, an organisation comes from user-supplied URL input. "No such
    slug" and "slug exists but you have no access" both 404 identically; a
    403 would confirm the slug is real and let an attacker enumerate a
    Site's organisation names.
    """
    resolve_scope(
        request, EDUCATOR_SCOPE, organisation_slug, url_name=INTERFACE_URL_NAME
    )
    return cast(OrganisationScopedRequest, request)
