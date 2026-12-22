from collections.abc import Callable

from django.contrib import admin
from django.contrib.admin import AdminSite
from django.http import HttpRequest
from django.utils.html import format_html_join

from freedom_ls.site_aware_models.admin import GuardedSiteAwareModelAdmin

from .models import Organisation

#: Read-only summaries other apps add to the Organisation change page. Each one
#: takes the organisation and returns a row of HTML.
#:
#: This is the seam an app uses to put facts about an organisation's own
#: objects on its page. The wiring can only run in that direction:
#: ``organisations`` sits below every app that owns such objects
#: (docs/app_structure.md) and must stay installable without them, so it cannot
#: import their models. The list is read on every request, so an app appending
#: from its own admin module at import time reaches the registered admin.
ORGANISATION_SUMMARIES: list[Callable[[Organisation], str]] = []

SUMMARIES_FIELD = "contributed_summaries"


@admin.register(Organisation)
class OrganisationAdmin(GuardedSiteAwareModelAdmin):
    list_display = ["name", "slug"]
    search_fields = ["name"]
    ordering = ["name"]
    readonly_fields = ["slug", SUMMARIES_FIELD]
    fields = ["name", "slug", SUMMARIES_FIELD]
    # @claude: GuardedSiteAwareModelAdmin combines Unfold's ModelAdmin with
    # guardian's GuardedModelAdmin. The admin_guardian resource warns this pairing
    # isn't guaranteed by either package (overlapping templates/hooks) — someone
    # needs to manually load this model's guardian object-permissions page in the
    # browser and confirm it renders correctly under the unfold theme before this
    # comment can be removed.

    def __init__(self, model: type[Organisation], admin_site: AdminSite) -> None:
        super().__init__(model, admin_site)
        # guardian's change-page template always draws an "Object permissions"
        # button. The permissions page needs change permission, which is refused
        # here, so use the plain change page.
        self.change_form_template = "admin/change_form.html"

    @admin.display(description="Related")
    def contributed_summaries(self, obj: Organisation) -> str:
        # One block per summary, rather than a separator: a separator would
        # have to be marked safe, and there is nothing here worth reaching for
        # mark_safe over. Each summary escapes its own content already.
        return format_html_join(
            "",
            "<div>{}</div>",
            ((summary(obj),) for summary in ORGANISATION_SUMMARIES),
        )

    def get_fields(
        self, request: HttpRequest, obj: Organisation | None = None
    ) -> list[str | list[str] | tuple[str, ...]]:
        """Drop the summaries row when no app has contributed a summary."""
        fields = list(super().get_fields(request, obj))
        if ORGANISATION_SUMMARIES:
            return fields
        return [field for field in fields if field != SUMMARIES_FIELD]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(
        self, request: HttpRequest, obj: Organisation | None = None
    ) -> bool:
        return False

    def has_delete_permission(
        self, request: HttpRequest, obj: Organisation | None = None
    ) -> bool:
        return False
