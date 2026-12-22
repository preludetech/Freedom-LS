"""Queries over audit log entries."""

from __future__ import annotations

from django.db.models import OuterRef, QuerySet, Subquery

from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.site_aware_models.models import SiteTimeZoneConfig


def with_site_zone(entries: QuerySet[AuditLogEntry]) -> QuerySet[AuditLogEntry]:
    """The entries with `site_zone_name`, the zone their site is set to or None, read in the
    same query. Describing a deadline change needs it, and an export describes its rows while
    it streams, when no request is left to cache the lookup."""
    return entries.annotate(
        site_zone_name=Subquery(
            SiteTimeZoneConfig._base_manager.filter(site=OuterRef("site")).values(
                "time_zone"
            )[:1]
        )
    )
