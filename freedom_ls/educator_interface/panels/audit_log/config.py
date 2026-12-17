"""The organisation-wide audit log section."""

from __future__ import annotations

from typing import cast

from panel_framework.views import ListViewConfig

from django.db.models import QuerySet
from django.http import HttpRequest

from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.educator_interface.panels.audit_log.data_tables import (
    AuditLogEntryTable,
    OrganisationAuditLogTable,
    _record_export,
)
from freedom_ls.educator_interface.panels.audit_log.scope import (
    sees_site_level_entries,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
    OrganisationSectionConfig,
)

__all__ = [
    "AuditLogConfig",
]


class AuditLogConfig(OrganisationSectionConfig, ListViewConfig):
    url_name = "audit-log"
    menu_label = "Audit log"
    icon = "notes"
    model = AuditLogEntry
    list_view = OrganisationAuditLogTable
    table_key = "audit_log"
    view_capability = "freedom_ls_audit_log.view_auditlogentry"
    # Entries are rows in a log, never pages of their own, so there is nothing to authorise per row.
    check_access_exempt_reason = "audit log entries have no instance pages"
    intro_template_name = "educator_interface/panels/audit_log_intro.html"

    @classmethod
    def get_intro_context(cls, request: HttpRequest) -> dict[str, object]:
        return {"site_level": sees_site_level_entries(request)}

    @classmethod
    def get_export_queryset(cls, request: HttpRequest) -> QuerySet:
        # Auditors get a bulk run's per-object entries, which the screen
        # folds under the run's summary row, so this starts from the
        # unexcluded table queryset.
        return AuditLogEntryTable.get_queryset(request).select_related("actor")

    @classmethod
    def get_export_scope_slug(cls, request: HttpRequest) -> str:
        return cast(OrganisationScopedRequest, request).organisation.slug

    @classmethod
    def before_export(cls, request: HttpRequest, rows: QuerySet) -> QuerySet:
        return _record_export(
            request,
            rows,
            table=cls.list_view,
            table_key=cls.table_key,
            scope="organisation",
            scope_label="",
        )
