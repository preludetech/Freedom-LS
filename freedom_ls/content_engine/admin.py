from collections.abc import Sequence
from functools import partial

from unfold.decorators import action as unfold_action
from unfold.widgets import UnfoldAdminPasswordWidget

from django.contrib import admin
from django.contrib.admin.utils import model_ngettext, unquote
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import redirect
from django.urls import URLPattern, path, reverse

from freedom_ls.content_engine.admin_views import (
    partial_saves_region,
    save_content_view,
    saves_context,
)
from freedom_ls.content_engine.models import ContentRepo
from freedom_ls.content_engine.retirable import RETIRABLE_MODELS
from freedom_ls.site_aware_models.admin import SiteAwareModelAdmin
from freedom_ls.site_aware_models.forms import ConstraintValidationFormMixin


def _live_row_counts(content_repo: ContentRepo) -> list[str]:
    """One line per kind of content the repo owns live rows of.

    The repo name is in each line because a bulk delete lists several repos.
    """
    lines: list[str] = []
    for model in RETIRABLE_MODELS:
        count = content_repo.live_rows(model).count()
        if count:
            noun = model_ngettext(model._meta, count)
            lines.append(f"{content_repo.name} repo: {count} live {noun}")
    return lines


class ContentRepoForm(ConstraintValidationFormMixin):
    class Meta:
        model = ContentRepo
        fields = ["name", "clone_url", "default_branch", "content_path", "token"]

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        if "token" not in self.fields:
            # Django drops every field for a user who may only view.
            return
        has_token = bool(self.instance.token)
        # The stored token stays out of the form, so it cannot reach the page and a
        # blank submission does not count as a change.
        self.initial["token"] = ""
        # new-password stops a browser filling in the staff member's own password.
        self.fields["token"].widget = UnfoldAdminPasswordWidget(
            attrs={"autocomplete": "new-password"}
        )
        self.fields["token"].help_text = (
            "A token is set. Leave blank to keep it."
            if has_token
            else "No token is set."
        )

    def clean_token(self) -> str:
        return self.cleaned_data["token"] or self.instance.token or ""


@admin.register(ContentRepo)
class ContentRepoAdmin(SiteAwareModelAdmin):
    form = ContentRepoForm
    list_display = [
        "name",
        "clone_url",
        "default_branch",
        "content_path",
        "token_status",
    ]
    readonly_fields = ["token_status"]
    actions_detail = ["open_save_content"]
    change_form_outer_after_template = "admin/content_engine/contentrepo/saves.html"

    @admin.display(description="Token")
    def token_status(self, obj: ContentRepo) -> str:
        return "Set" if obj.token else "Not set"

    def get_fields(
        self, request: HttpRequest, obj: ContentRepo | None = None
    ) -> list[str]:
        # Django prints a field's stored value to a user who may only view, so that
        # user gets the status in place of the token.
        can_edit = obj is None or self.has_change_permission(request, obj)
        return [
            "name",
            "clone_url",
            "default_branch",
            "content_path",
            "token" if can_edit else "token_status",
        ]

    def get_deleted_objects(
        self, objs: Sequence[ContentRepo] | QuerySet[ContentRepo], request: HttpRequest
    ) -> tuple[list[str], dict[str, int], set[str], list[str]]:
        protected = [line for repo in objs for line in _live_row_counts(repo)]
        if protected:
            return [], {}, set(), protected
        deleted: tuple[list[str], dict[str, int], set[str], list[str]] = (
            super().get_deleted_objects(objs, request)
        )
        return deleted

    @unfold_action(
        description="Save content", url_path="save-content", permissions=["change"]
    )
    def open_save_content(
        self, request: HttpRequest, object_id: str
    ) -> HttpResponseRedirect:
        # Named apart from the confirmation page's route: Unfold names an action's
        # route after the method, and two routes of one name shadow each other.
        return redirect(
            reverse(
                "admin:freedom_ls_content_engine_contentrepo_save_content",
                args=[object_id],
            )
        )

    def get_urls(self) -> list[URLPattern]:
        custom = [
            path(
                "<path:object_id>/save/",
                self.admin_site.admin_view(
                    partial(save_content_view, model_admin=self)
                ),
                name="freedom_ls_content_engine_contentrepo_save_content",
            ),
            path(
                "<path:object_id>/saves/",
                self.admin_site.admin_view(
                    partial(partial_saves_region, model_admin=self)
                ),
                name="freedom_ls_content_engine_contentrepo_saves",
            ),
        ]
        return custom + list(super().get_urls())

    def change_view(
        self,
        request: HttpRequest,
        object_id: str,
        form_url: str = "",
        extra_context: dict[str, object] | None = None,
    ) -> HttpResponse:
        repo = self.get_object(request, unquote(object_id))
        if repo is not None:
            extra_context = {**(extra_context or {}), **saves_context(request, repo)}
        response: HttpResponse = super().change_view(
            request, object_id, form_url, extra_context
        )
        return response
