"""Which audit entries an organisation's Audit log may read."""

from __future__ import annotations

from typing import cast

from django.contrib.sites.models import Site
from django.db.models import Q, QuerySet
from django.http import HttpRequest

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.learner_management.role_assignment import is_site_level_admin
from freedom_ls.site_aware_models.models import get_cached_site

__all__ = [
    "organisation_entries",
    "sees_site_level_entries",
]


def sees_site_level_entries(request: HttpRequest) -> bool:
    """Whether the viewer is a site-level admin, who also reads the site's
    entries that belong to no organisation."""
    # Asked once per request: the table, the Who filter and the intro all read it.
    scoped = cast(OrganisationScopedRequest, request)
    cached: bool | None = getattr(scoped, "_sees_site_level_entries", None)
    if cached is None:
        cached = is_site_level_admin(
            cast(User, request.user), cast(Site, get_cached_site(request))
        )
        scoped._sees_site_level_entries = cached
    return cached


def organisation_entries(request: HttpRequest) -> QuerySet[AuditLogEntry]:
    """The request organisation's entries, plus the site's site-level entries
    for a site-level admin. The manager is site-aware, so another site's
    entries never appear."""
    organisation = cast(OrganisationScopedRequest, request).organisation
    condition = Q(organisation=organisation)
    if sees_site_level_entries(request):
        condition |= Q(organisation__isnull=True)
    return AuditLogEntry.objects.filter(condition)
