from django.contrib import admin

from freedom_ls.content_comments.models import ContentComment, ContentCommentReply
from freedom_ls.site_aware_models.admin import (
    ReadOnlyAdminMixin,
    ReadOnlyInline,
    SiteAwareModelAdmin,
)


class ContentCommentReplyInline(ReadOnlyInline):
    model = ContentCommentReply


@admin.register(ContentComment)
class ContentCommentAdmin(ReadOnlyAdminMixin, SiteAwareModelAdmin):
    """Every comment on the site, for reading. Comments are written only by
    the educator panels."""

    list_display = ["course", "kind", "reason", "status", "author", "created_at"]
    list_select_related = ["course", "author", "organisation", "content_type"]
    list_filter = ["status", "kind", "reason"]
    search_fields = ["text", "course__title"]
    inlines = [ContentCommentReplyInline]


@admin.register(ContentCommentReply)
class ContentCommentReplyAdmin(ReadOnlyAdminMixin, SiteAwareModelAdmin):
    """Every reply on the site, for reading."""

    list_display = ["comment", "author", "organisation", "created_at"]
    list_select_related = ["comment", "author", "organisation"]
    search_fields = ["text"]
