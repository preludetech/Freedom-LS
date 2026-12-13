from django.apps import AppConfig


class IconsConfig(AppConfig):
    name = "freedom_ls.icons"
    verbose_name = "Icons"

    def ready(self) -> None:
        from django.core.signals import setting_changed

        from freedom_ls.icons import checks  # noqa: F401

        setting_changed.connect(_clear_on_setting_change)


_OTHER_SETTINGS = {"STATICFILES_DIRS", "STATICFILES_FINDERS", "DEBUG"}


def _clear_on_setting_change(*, setting: str, **kwargs: object) -> None:
    """Drop cached icon data when a setting that feeds it changes."""
    from freedom_ls.icons.backend import get_icon_backend
    from freedom_ls.icons.config import DEPRECATED_SETTINGS
    from freedom_ls.icons.loader import clear_cache

    if (
        setting.startswith("SEMANTIC_ICONS_")
        or setting in DEPRECATED_SETTINGS.values()
        or setting in _OTHER_SETTINGS
    ):
        clear_cache()
        get_icon_backend.cache_clear()
