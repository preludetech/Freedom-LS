from django.apps import AppConfig


class AuditLogAppConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "freedom_ls.audit_log"
    label = "freedom_ls_audit_log"
    verbose_name = "Audit log"

    def ready(self) -> None:
        from freedom_ls.audit_log import checks  # noqa: F401
        from freedom_ls.audit_log.admin_hooks import AuditAdminRecorder
        from freedom_ls.site_aware_models.audited_admin import register_admin_recorder

        register_admin_recorder(AuditAdminRecorder())
