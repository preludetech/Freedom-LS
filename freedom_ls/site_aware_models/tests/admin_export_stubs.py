"""Site-aware stub models, with admins and test admin sites, so this app's
admin, forms, filters, factories, slugs and manager are tested on models of
their own."""

from __future__ import annotations

from unfold.sites import UnfoldAdminSite

from django.db import models
from django.urls import path

from freedom_ls.site_aware_models.admin import (
    ReadOnlyAdminMixin,
    SiteAwareExportModelAdmin,
    SiteAwareModelAdmin,
    SiteTimeZoneConfigAdmin,
)
from freedom_ls.site_aware_models.admin_exports import SiteAwareModelResource
from freedom_ls.site_aware_models.admin_filters import (
    CompletionListFilter,
    InclusiveRangeDateTimeFilter,
)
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


class StubTimedRow(SiteAwareModel):
    completed_time = models.DateTimeField(null=True, blank=True)

    class Meta:
        app_label = "freedom_ls_site_aware_models"


class StubNamedRow(SiteAwareModel):
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=120)
    # A field no form renders, which validation must go on excluding.
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "freedom_ls_site_aware_models"
        constraints = [
            models.UniqueConstraint(
                fields=["site", "category", "name"], name="unique_stub_named_row"
            ),
        ]


class StubSluggedRow(SiteAwareModel):
    slug = models.SlugField(max_length=50)

    class Meta:
        app_label = "freedom_ls_site_aware_models"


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


class StubCompletionFilter(CompletionListFilter):
    completion_field = "completed_time"


class StubTimedRowAdmin(SiteAwareModelAdmin):
    list_filter = [
        StubCompletionFilter,
        ("completed_time", InclusiveRangeDateTimeFilter),
    ]
    list_filter_submit = True


stub_export_admin_site = UnfoldAdminSite(name="stub_export_admin")
stub_export_admin_site.register(StubExportRow, StubExportRowAdmin)

read_only_stub_export_admin_site = UnfoldAdminSite(name="read_only_stub_export_admin")
read_only_stub_export_admin_site.register(StubExportRow, StubReadOnlyExportRowAdmin)

editable_stub_admin_site = UnfoldAdminSite(name="editable_stub_admin")
editable_stub_admin_site.register(StubExportRow, StubEditableExportRowAdmin)
editable_stub_admin_site.register(SiteTimeZoneConfig, SiteTimeZoneConfigAdmin)

filtered_stub_admin_site = UnfoldAdminSite(name="filtered_stub_admin")
filtered_stub_admin_site.register(StubTimedRow, StubTimedRowAdmin)

urlpatterns = [
    path(STUB_EXPORT_ADMIN_PREFIX, stub_export_admin_site.urls),
    path(
        "read-only-" + STUB_EXPORT_ADMIN_PREFIX, read_only_stub_export_admin_site.urls
    ),
    path("editable-stub-admin/", editable_stub_admin_site.urls),
    path("filtered-stub-admin/", filtered_stub_admin_site.urls),
]
