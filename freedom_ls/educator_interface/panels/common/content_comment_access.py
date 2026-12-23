"""Who may read and triage content comments, asked once per request."""

from __future__ import annotations

from typing import cast

from django.http import HttpRequest

from freedom_ls.content_comments.models import ContentComment
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
    OrganisationSectionConfig,
)
from freedom_ls.learner_management.capabilities import VIEW_COURSE_QUESTIONS

__all__ = [
    "TRIAGE_CONTENT_COMMENTS",
    "is_withheld",
    "may_triage_content_comments",
    "may_view_quiz_comments",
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


def may_view_quiz_comments(request: HttpRequest) -> bool:
    """Asked of the site, never of the organisation in the URL: an
    organisation-level grant of view_course_questions must not open quiz
    comments from every organisation."""
    return _may_on_site(request, VIEW_COURSE_QUESTIONS)


def is_withheld(request: HttpRequest, comment: ContentComment) -> bool:
    """Whether the viewer may not read `comment`: it is about a quiz and they
    do not hold view_course_questions on the site. Needs the comment's
    `is_quiz_comment`, set by `attach_anchor_facts`."""
    return comment.is_quiz_comment and not may_view_quiz_comments(request)
