from django.apps import AppConfig


class BaseRolesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "freedom_ls.base_roles"
    label = "freedom_ls_base_roles"
    verbose_name = "Base roles"

    def ready(self) -> None:
        from freedom_ls.base_roles.registry import PERMISSIONS
        from freedom_ls.base_roles.roles import BASE_ROLES
        from freedom_ls.role_based_permissions.loader import register_role_definitions

        register_role_definitions(BASE_ROLES, PERMISSIONS)
