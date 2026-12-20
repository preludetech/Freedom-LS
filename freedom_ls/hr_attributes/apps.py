from django.apps import AppConfig, apps


class HrAttributesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "freedom_ls.hr_attributes"
    label = "freedom_ls_hr_attributes"
    verbose_name = "HR attributes"

    def ready(self) -> None:
        if apps.is_installed("freedom_ls.educator_interface"):
            # Contributes the panel to the educator interface's pages.
            from freedom_ls.hr_attributes import educator_panels  # noqa: F401
