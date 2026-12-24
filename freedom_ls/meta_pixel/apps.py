from django.apps import AppConfig


class MetaPixelAppConfig(AppConfig):
    name = "freedom_ls.meta_pixel"
    label = "freedom_ls_meta_pixel"
    verbose_name = "Meta pixel"

    def ready(self) -> None:
        from freedom_ls.base.analytics_events import register_platform_app
        from freedom_ls.base.page_parts import register_page_part
        from freedom_ls.meta_pixel import checks  # noqa: F401

        register_platform_app(self.name)
        register_page_part(
            "head_pixels",
            "meta_pixel/partials/shell_head_pixels.html",
            20,
            app=self.name,
        )
        register_page_part(
            "analytics_events",
            "meta_pixel/partials/shell_analytics_events.html",
            20,
            app=self.name,
        )
