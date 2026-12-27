from django.apps import AppConfig


class CommsConfig(AppConfig):
    name = "freedom_ls.comms"
    label = "freedom_ls_comms"
    verbose_name = "Notifications"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from freedom_ls.base.page_parts import register_page_part
        from freedom_ls.base.setting_caches import clear_on_setting_change
        from freedom_ls.comms import checks  # noqa: F401
        from freedom_ls.comms.messaging_loader import get_messaging_policy

        clear_on_setting_change(
            get_messaging_policy, "MESSAGING_POLICY", "INSTALLED_APPS"
        )

        register_page_part(
            "head_scripts", "comms/partials/shell_script.html", 10, app=self.name
        )
        register_page_part(
            "header_signed_in",
            "comms/partials/shell_header_buttons.html",
            10,
            app=self.name,
        )
