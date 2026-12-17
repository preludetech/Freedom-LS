"""A site-aware stub model with export admins and a test admin site, so the
export audit hook is tested without borrowing a model from a downstream app."""

from __future__ import annotations

from unfold.sites import UnfoldAdminSite

from django.db import models
from django.urls import path

from freedom_ls.site_aware_models.admin import (
    ReadOnlyAdminMixin,
    SiteAwareExportModelAdmin,
)
from freedom_ls.site_aware_models.admin_exports import SiteAwareModelResource
from freedom_ls.site_aware_models.models import SiteAwareModel

STUB_EXPORT_ADMIN_PREFIX = "stub-export-admin/"


class StubExportRow(SiteAwareModel):
    name = models.CharField(max_length=120)
    email = models.CharField(max_length=120, blank=True)
    colour = models.CharField(max_length=40, blank=True)

    class Meta:
        app_label = "freedom_ls_site_aware_models"

    def __str__(self) -> str:
        return self.name


class StubExportRowResource(SiteAwareModelResource):
    class Meta(SiteAwareModelResource.Meta):
        model = StubExportRow
        fields = ("name", "colour")


class StubExportRowAdmin(SiteAwareExportModelAdmin):
    resource_classes = [StubExportRowResource]
    list_display = ["name", "colour"]
    list_filter = ["colour"]
    search_fields = ["name"]


class StubReadOnlyExportRowAdmin(ReadOnlyAdminMixin, StubExportRowAdmin):
    pass


stub_export_admin_site = UnfoldAdminSite(name="stub_export_admin")
stub_export_admin_site.register(StubExportRow, StubExportRowAdmin)

read_only_stub_export_admin_site = UnfoldAdminSite(name="read_only_stub_export_admin")
read_only_stub_export_admin_site.register(StubExportRow, StubReadOnlyExportRowAdmin)

urlpatterns = [
    path(STUB_EXPORT_ADMIN_PREFIX, stub_export_admin_site.urls),
    path(
        "read-only-" + STUB_EXPORT_ADMIN_PREFIX, read_only_stub_export_admin_site.urls
    ),
]
