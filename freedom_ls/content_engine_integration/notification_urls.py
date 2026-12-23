"""Where a notification about a content repo save opens."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.urls import reverse

if TYPE_CHECKING:
    from freedom_ls.content_engine.models import ContentRepoSave


def content_repo_page_url(save: ContentRepoSave) -> str:
    """The repo's admin page, where the save's outcome is listed."""
    return reverse(
        "admin:freedom_ls_content_engine_contentrepo_change",
        args=[save.content_repo_id],
    )
