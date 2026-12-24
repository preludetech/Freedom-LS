from django.apps import AppConfig


class EducatorInterfaceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "freedom_ls.educator_interface"
    label = "freedom_ls_educator_interface"
    verbose_name = "Educator interface"

    def ready(self) -> None:
        from freedom_ls.base.analytics_events import register_pixel_free_namespace
        from freedom_ls.base.page_links import register_page_link
        from freedom_ls.base.page_parts import register_page_part
        from freedom_ls.comms.notification_urls import register_notification_url

        builders = "freedom_ls.educator_interface.notification_urls"
        register_notification_url(
            "deadline.learners_missed", f"{builders}.missed_deadlines_url"
        )
        register_notification_url(
            "bulk_action.finished", f"{builders}.bulk_run_table_url"
        )

        register_pixel_free_namespace("educator_interface")
        register_page_link("educator_page", "educator_interface:interface")
        register_page_part(
            "user_menu",
            "educator_interface/partials/shell_user_menu_item.html",
            20,
            app=self.name,
        )
