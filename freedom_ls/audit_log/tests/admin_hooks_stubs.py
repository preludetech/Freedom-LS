"""A site-aware stub model, its admin and a test admin site, so the audit
hooks are tested without borrowing a model from an app that depends on
`audit_log`."""

from __future__ import annotations

from unfold.sites import UnfoldAdminSite

from django.db import models
from django.urls import path

from freedom_ls.site_aware_models.admin import SiteAwareModelAdmin
from freedom_ls.site_aware_models.models import SiteAwareModel

STUB_ADMIN_PREFIX = "stub-admin/"


class StubWidget(SiteAwareModel):
    name = models.CharField(max_length=120, verbose_name="widget name")
    colour = models.CharField(max_length=40, blank=True)

    class Meta:
        app_label = "freedom_ls_audit_log"

    def __str__(self) -> str:
        return self.name


class StubWidgetAdmin(SiteAwareModelAdmin):
    fields = ["name", "colour"]


stub_admin_site = UnfoldAdminSite(name="stub_admin")
stub_admin_site.register(StubWidget, StubWidgetAdmin)

urlpatterns = [path(STUB_ADMIN_PREFIX, stub_admin_site.urls)]
