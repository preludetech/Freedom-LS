"""Who may read and triage content comments, asked once per request."""

from __future__ import annotations

from typing import cast

from django.http import HttpRequest

from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
    OrganisationSectionConfig,
)

__all__ = [
    "TRIAGE_CONTENT_COMMENTS",
    "may_triage_content_comments",
]

TRIAGE_CONTENT_COMMENTS = "freedom_ls_content_comments.triage_content_comments"


def _may_on_site(request: HttpRequest, capability: str) -> bool:
    organisation = cast(OrganisationScopedRequest, request).organisation
    return OrganisationSectionConfig.has_capability(
        request, capability, organisation.site
    )


def may_triage_content_comments(request: HttpRequest) -> bool:
    """Whether the viewer holds triage on the site of the organisation in
    view. A site role or a superuser is the only way to hold it."""
    return _may_on_site(request, TRIAGE_CONTENT_COMMENTS)
