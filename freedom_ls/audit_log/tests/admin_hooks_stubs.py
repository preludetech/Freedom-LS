"""A site-aware stub model, its admin and a test admin site, so the audit
hooks are tested without borrowing a model from an app that depends on
`audit_log`."""

from __future__ import annotations

from unfold.admin import TabularInline
from unfold.sites import UnfoldAdminSite

from django.db import models
from django.urls import path

from freedom_ls.organisations.models import Organisation
from freedom_ls.site_aware_models.admin import SiteAwareModelAdmin
from freedom_ls.site_aware_models.models import SiteAwareModel

STUB_ADMIN_PREFIX = "stub-admin/"


class StubWidget(SiteAwareModel):
    name = models.CharField(max_length=120, verbose_name="widget name")
    colour = models.CharField(max_length=40, blank=True)
    size = models.CharField(
        max_length=10,
        blank=True,
        choices=[("s", "Small"), ("l", "Large")],
    )
    partner = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    note = models.CharField(max_length=120, blank=True)
    # DO_NOTHING and no constraint: deleting an organisation elsewhere in the
    # suite must not query this table, which exists only in these tests.
    organisation = models.ForeignKey(
        Organisation,
        null=True,
        blank=True,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        related_name="+",
    )

    class Meta:
        app_label = "freedom_ls_audit_log"

    def __str__(self) -> str:
        return self.name


class StubPart(SiteAwareModel):
    widget = models.ForeignKey(
        StubWidget, on_delete=models.CASCADE, related_name="parts"
    )
    label = models.CharField(max_length=120)

    class Meta:
        app_label = "freedom_ls_audit_log"
        verbose_name = "widget part"

    def __str__(self) -> str:
        return self.label


class StubPartInline(TabularInline):
    model = StubPart
    fields = ["label"]
    exclude = ["site"]
    extra = 0


class StubWidgetAdmin(SiteAwareModelAdmin):
    fields = ["name", "colour", "size", "partner", "note"]
    audit_value_fields = ("note", "size", "partner")
    inlines = [StubPartInline]
    list_display = ["name", "colour"]
    list_editable = ["colour"]


stub_admin_site = UnfoldAdminSite(name="stub_admin")
stub_admin_site.register(StubWidget, StubWidgetAdmin)

urlpatterns = [path(STUB_ADMIN_PREFIX, stub_admin_site.urls)]
