from django.apps import AppConfig


class TikTokPixelAppConfig(AppConfig):
    name = "freedom_ls.tiktok_pixel"
    label = "freedom_ls_tiktok_pixel"
    verbose_name = "TikTok pixel"

    def ready(self) -> None:
        from freedom_ls.base.analytics_events import register_platform_app
        from freedom_ls.base.page_parts import register_page_part
        from freedom_ls.tiktok_pixel import checks  # noqa: F401

        register_platform_app(self.name)
        register_page_part(
            "head_pixels",
            "tiktok_pixel/partials/shell_head_pixels.html",
            30,
            app=self.name,
        )
        register_page_part(
            "analytics_events",
            "tiktok_pixel/partials/shell_analytics_events.html",
            30,
            app=self.name,
        )
