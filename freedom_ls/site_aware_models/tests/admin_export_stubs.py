"""A site-aware stub model with export admins and test admin sites, so the
admin's audit hooks are tested without borrowing a model from a downstream app."""

from __future__ import annotations

from unfold.sites import UnfoldAdminSite

from django.db import models
from django.urls import path

from freedom_ls.site_aware_models.admin import (
    ReadOnlyAdminMixin,
    SiteAwareExportModelAdmin,
    SiteTimeZoneConfigAdmin,
)
from freedom_ls.site_aware_models.admin_exports import SiteAwareModelResource
from freedom_ls.site_aware_models.models import SiteAwareModel, SiteTimeZoneConfig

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


class StubEditableExportRowAdmin(StubExportRowAdmin):
    audit_value_fields = ("colour",)
    list_editable = ["colour"]


stub_export_admin_site = UnfoldAdminSite(name="stub_export_admin")
stub_export_admin_site.register(StubExportRow, StubExportRowAdmin)

read_only_stub_export_admin_site = UnfoldAdminSite(name="read_only_stub_export_admin")
read_only_stub_export_admin_site.register(StubExportRow, StubReadOnlyExportRowAdmin)

editable_stub_admin_site = UnfoldAdminSite(name="editable_stub_admin")
editable_stub_admin_site.register(StubExportRow, StubEditableExportRowAdmin)
editable_stub_admin_site.register(SiteTimeZoneConfig, SiteTimeZoneConfigAdmin)

urlpatterns = [
    path(STUB_EXPORT_ADMIN_PREFIX, stub_export_admin_site.urls),
    path(
        "read-only-" + STUB_EXPORT_ADMIN_PREFIX, read_only_stub_export_admin_site.urls
    ),
    path("editable-stub-admin/", editable_stub_admin_site.urls),
]
