from django.apps import AppConfig


class RoleBasedPermissionsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "freedom_ls.role_based_permissions"
    label = "freedom_ls_role_based_permissions"
    verbose_name = "Role based permissions"

    def ready(self) -> None:
        from freedom_ls.role_based_permissions import checks  # noqa: F401
