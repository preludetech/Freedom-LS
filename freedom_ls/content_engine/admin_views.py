"""Admin pages that start a save of a content repo's branch and list its saves."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from unfold.widgets import UnfoldAdminTextInputWidget, UnfoldBooleanWidget

from django import forms
from django.contrib import messages
from django.contrib.admin.utils import unquote
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import reverse

from freedom_ls.content_engine.content_repo_saves import (
    in_flight_save,
    start_content_repo_save,
)
from freedom_ls.content_engine.models import ContentRepo, ContentRepoSave
from freedom_ls.site_aware_models.admin import admin_page_context

if TYPE_CHECKING:
    from freedom_ls.accounts.models import User
    from freedom_ls.content_engine.admin import ContentRepoAdmin

SAVES_SHOWN = 20


class SaveContentForm(forms.Form):
    branch = forms.CharField(
        max_length=255,
        widget=UnfoldAdminTextInputWidget,
        help_text=(
            "The repo's default branch is filled in. Any branch of the repo works; "
            "a tag does not."
        ),
    )
    allow_course_retire = forms.BooleanField(
        required=False,
        label="Allow retiring courses",
        widget=UnfoldBooleanWidget,
        help_text=(
            "Retiring a course closes it to every learner. Leave this unticked and a "
            "save that would retire a course stops with an error instead."
        ),
    )


def _repo_or_404(
    request: HttpRequest, object_id: str, model_admin: ContentRepoAdmin
) -> ContentRepo:
    # The admin queryset is filtered to the host's site, so another site's repo is a 404.
    repo: ContentRepo = get_object_or_404(
        model_admin.get_queryset(request), pk=unquote(object_id)
    )
    return repo


def _change_url(repo: ContentRepo) -> str:
    return reverse("admin:freedom_ls_content_engine_contentrepo_change", args=[repo.pk])


def saves_context(request: HttpRequest, repo: ContentRepo) -> dict[str, object]:
    """The repo's newest saves and the URL that renders just their list."""
    saves: list[ContentRepoSave] = list(
        repo.content_repo_saves.select_related("requested_by").order_by(
            "-requested_at"
        )[:SAVES_SHOWN]
    )
    return {
        "saves": saves,
        "region_url": reverse(
            "admin:freedom_ls_content_engine_contentrepo_saves", args=[repo.pk]
        ),
    }


def save_content_view(
    request: HttpRequest, object_id: str, *, model_admin: ContentRepoAdmin
) -> HttpResponse:
    """GET shows the form, POST starts the save.

    admin_view checks only is_staff, and this URL can be typed by hand, so the
    change permission is checked here.
    """
    repo = _repo_or_404(request, object_id, model_admin)
    if not model_admin.has_change_permission(request, repo):
        raise PermissionDenied
    form = SaveContentForm(
        request.POST or None, initial={"branch": repo.default_branch}
    )
    if request.method == "POST" and form.is_valid():
        branch = form.cleaned_data["branch"]
        save = start_content_repo_save(
            repo,
            branch,
            allow_course_retire=form.cleaned_data["allow_course_retire"],
            requested_by=cast("User", request.user),
        )
        if save is None:
            _warn_save_in_flight(request, repo, model_admin)
        else:
            model_admin.message_user(
                request,
                f"The save of {branch} has started. Its outcome shows in the Saves "
                "list below.",
            )
        return redirect(_change_url(repo))
    return TemplateResponse(
        request,
        "admin/content_engine/contentrepo/save_content.html",
        {
            "form": form,
            "repo": repo,
            "site_name": repo.site.name,
            "cancel_url": _change_url(repo),
            **admin_page_context(request, model_admin, "Save content"),
        },
        status=422 if form.errors else 200,
    )


def _warn_save_in_flight(
    request: HttpRequest, repo: ContentRepo, model_admin: ContentRepoAdmin
) -> None:
    other = in_flight_save(repo.site)
    which = (
        f"A save from the \u201c{other.content_repo.name}\u201d repo is"
        if other
        else "A save is"
    )
    model_admin.message_user(
        request,
        f"Nothing was started. {which} already running on this site. "
        "Wait for it to finish, then save again.",
        level=messages.WARNING,
    )


def partial_saves_region(
    request: HttpRequest, object_id: str, *, model_admin: ContentRepoAdmin
) -> TemplateResponse:
    """Just the Saves list, for the page to swap in."""
    repo = _repo_or_404(request, object_id, model_admin)
    if not model_admin.has_view_permission(request, repo):
        raise PermissionDenied
    return TemplateResponse(
        request,
        "admin/content_engine/contentrepo/saves_region.html",
        saves_context(request, repo),
    )
