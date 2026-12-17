"""How the educator interface finds, authorises and remembers its organisation."""

from __future__ import annotations

from typing import cast

from panel_framework.scoping import ScopeConfig, resolve_scope

from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import Model
from django.http import HttpRequest

from freedom_ls.base.exceptions import RoleWithoutStaffMember
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.learner_management.queries import (
    organisations_accessible_to,
    organisations_with_role_without_staff_membership,
    roles_without_staff_membership,
)
from freedom_ls.organisations.forms import OrganisationCreateForm
from freedom_ls.organisations.models import Organisation

__all__ = [
    "EDUCATOR_SCOPE",
    "INTERFACE_URL_NAME",
    "may_create_organisation",
    "organisation_initials",
    "organisation_mark_url",
    "resolve_organisation",
]

INTERFACE_URL_NAME = "educator_interface:interface"


def may_create_organisation(user: AbstractBaseUser) -> bool:
    """Only a superuser creates an organisation: no role grants it."""
    return bool(getattr(user, "is_superuser", False))


def organisation_mark_url(scope: Model) -> str | None:
    """The image the switcher draws beside an organisation's name: the same
    one <c-organisation-mark> draws, its profile logo, else its logo. None
    leaves the switcher drawing `organisation_initials`."""
    organisation = cast(Organisation, scope)
    for field in (organisation.profile_logo, organisation.logo):
        if field:
            return field.url
    return None


def refuse_role_without_staff_member(request: HttpRequest, slug: str | None) -> None:
    """Explain a refusal to someone whose role here is switched off by a missing
    StaffMember row. Anyone else gets the framework's 404, so a slug the user
    holds no role in still cannot be told apart from one that does not exist."""
    organisations = organisations_with_role_without_staff_membership(request.user)
    if slug is not None:
        organisations = organisations.filter(slug=slug)
    organisation = organisations.select_related("site").order_by("name").first()
    if organisation is None:
        return
    raise RoleWithoutStaffMember(
        organisation.name,
        roles_without_staff_membership(request.user, organisation),
    )


def organisation_initials(scope: Model) -> str | None:
    """The letters the switcher draws for an organisation with no logo: the
    same ones <c-organisation-mark> draws. None, for a name with no
    letters, makes the switcher draw its unknown icon, as the mark does."""
    return cast(Organisation, scope).initials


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
    image_url_of=organisation_mark_url,
    refuse=refuse_role_without_staff_member,
    initials_of=organisation_initials,
)


def resolve_organisation(
    request: HttpRequest, organisation_slug: str
) -> OrganisationScopedRequest:
    """Resolve and authorise the organisation in the URL for a page that
    lives outside the panel interface, such as a file download.

    Selecting an organisation is an authorisation decision, not a filter:
    unlike Site, which is derived from the request host and cannot be
    forged, an organisation comes from user-supplied URL input. "No such
    slug" and "slug exists but you have no role in it" both 404 identically,
    so a Site's organisation names cannot be enumerated. A slug where the
    user holds a role without staff membership raises RoleWithoutStaffMember,
    which names only an organisation the user already has a role in.
    """
    resolve_scope(
        request, EDUCATOR_SCOPE, organisation_slug, url_name=INTERFACE_URL_NAME
    )
    return cast(OrganisationScopedRequest, request)
