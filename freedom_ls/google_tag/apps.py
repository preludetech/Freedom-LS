from django.apps import AppConfig


class GoogleTagAppConfig(AppConfig):
    name = "freedom_ls.google_tag"
    label = "freedom_ls_google_tag"
    verbose_name = "Google tag"

    def ready(self) -> None:
        from freedom_ls.base.analytics_events import register_platform_app
        from freedom_ls.base.page_parts import register_page_part
        from freedom_ls.google_tag import checks  # noqa: F401

        register_platform_app(self.name)
        register_page_part(
            "head_analytics",
            "google_tag/partials/shell_head_analytics.html",
            10,
            app=self.name,
        )
        register_page_part(
            "analytics_events",
            "google_tag/partials/shell_analytics_events.html",
            10,
            app=self.name,
        )
