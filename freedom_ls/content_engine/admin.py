from collections.abc import Sequence

from unfold.widgets import UnfoldAdminPasswordWidget

from django.contrib import admin
from django.contrib.admin.utils import model_ngettext
from django.db.models import QuerySet
from django.http import HttpRequest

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
