"""Admin pages that start a save of a content repo's branch and list its saves."""

from __future__ import annotations

from datetime import datetime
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
from django.utils import timezone
from django.utils.formats import date_format

from freedom_ls.comms.notify import mark_notifications_read
from freedom_ls.content_engine.content_repo_saves import (
    IN_FLIGHT_STATUSES,
    in_flight_save,
    is_stalled,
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


STALLED_KEY = "stalled"


def _when(value: datetime | None) -> str:
    return date_format(timezone.localtime(value), "DATETIME_FORMAT") if value else ""


def _when_ending_sentence(value: datetime | None) -> str:
    # A time such as "2:34 p.m." already ends in a full stop; "noon" does not.
    return f"{_when(value).removesuffix('.')}."


def status_key(save: ContentRepoSave, now: datetime) -> str:
    """What the status line shows for the save: its status, or "stalled"."""
    return STALLED_KEY if is_stalled(save, now) else str(save.status)


def status_line(save: ContentRepoSave | None, now: datetime) -> str:
    """The sentence read out to assistive technology about the latest save."""
    if save is None:
        return ""
    key = status_key(save, now)
    if key == STALLED_KEY:
        return f"Saving {save.branch} is taking longer than expected."
    if key == ContentRepoSave.Status.PENDING:
        return f"Save of {save.branch} is waiting to start."
    if key == ContentRepoSave.Status.RUNNING:
        return (
            f"Saving {save.branch} (started {_when(save.started_at)}). "
            "This list updates by itself."
        )
    if key == ContentRepoSave.Status.SUCCEEDED:
        return (
            f"Latest save succeeded: {save.branch} at {save.commit[:7]}, "
            f"{_when_ending_sentence(save.finished_at)} {save.created_count} created, "
            f"{save.updated_count} updated, {save.retired_count} retired, "
            f"{save.unretired_count} un-retired."
        )
    return (
        f"Latest save failed: {save.branch}, "
        f"{_when_ending_sentence(save.finished_at)} The reason is in the list."
    )


def _mark_own_finished_saves_read(
    request: HttpRequest, saves: list[ContentRepoSave]
) -> None:
    """Seeing a save's outcome is what the notification about it was for."""
    for save in saves:
        starter = save.requested_by
        if (
            starter is not None
            and starter.pk == request.user.pk
            and save.status not in IN_FLIGHT_STATUSES
        ):
            mark_notifications_read(user=starter, target=save, site_id=save.site_id)


def saves_context(request: HttpRequest, repo: ContentRepo) -> dict[str, object]:
    """The repo's newest saves, the URL that renders just their list and the polling state.

    The region polls while a listed save is in flight and not stalled, so the
    response that shows the outcome carries no polling attributes.
    """
    now = timezone.now()
    saves: list[ContentRepoSave] = list(
        repo.content_repo_saves.select_related("requested_by").order_by(
            "-requested_at"
        )[:SAVES_SHOWN]
    )
    _mark_own_finished_saves_read(request, saves)
    stalled_ids = {save.pk for save in saves if is_stalled(save, now)}
    latest = saves[0] if saves else None
    key = status_key(latest, now) if latest else ""
    return {
        "saves": saves,
        "region_url": reverse(
            "admin:freedom_ls_content_engine_contentrepo_saves", args=[repo.pk]
        ),
        "stalled_ids": stalled_ids,
        "polling": any(
            save.status in IN_FLIGHT_STATUSES and save.pk not in stalled_ids
            for save in saves
        ),
        "status_key": key,
        "status_text": status_line(latest, now),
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
    context = saves_context(request, repo)
    # The status line sits outside the region; it is rewritten out of band only
    # when it says something new, so assistive technology is not interrupted.
    context["send_status_line"] = (
        request.GET.get("shown_status") != context["status_key"]
    )
    return TemplateResponse(
        request,
        "admin/content_engine/contentrepo/saves_region.html",
        context,
    )
