from django.contrib import admin

from freedom_ls.content_comments.models import ContentComment
from freedom_ls.site_aware_models.admin import ReadOnlyAdminMixin, SiteAwareModelAdmin


@admin.register(ContentComment)
class ContentCommentAdmin(ReadOnlyAdminMixin, SiteAwareModelAdmin):
    """Every comment on the site, for reading. Comments are written only by
    the educator panels."""

    list_display = ["course", "kind", "reason", "status", "author", "created_at"]
    list_select_related = ["course", "author", "organisation", "content_type"]
    list_filter = ["status", "kind", "reason"]
    search_fields = ["text", "course__title"]
