from django.apps import AppConfig


class ContentEngineIntegrationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "freedom_ls.content_engine_integration"
    label = "freedom_ls_content_engine_integration"
    verbose_name = "Content engine integration"

    def ready(self) -> None:
        from freedom_ls.comms.notification_urls import register_notification_url
        from freedom_ls.content_engine_integration import receivers  # noqa: F401

        register_notification_url(
            "content_repo_save.finished",
            "freedom_ls.content_engine_integration.notification_urls.content_repo_page_url",
        )
