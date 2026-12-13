from django.apps import AppConfig

from freedom_ls.icons.mappings import ICON_SETS
from freedom_ls.icons.registry import register_names

ICONTEST_NAMES: dict[str, dict[str, str]] = {
    "icontest_badge": {
        set_name: set_config.mapping["achievement"]
        for set_name, set_config in ICON_SETS.items()
    }
}


class IcontestConfig(AppConfig):
    """A reusable app that registers its own icon name from ready()."""

    name = "freedom_ls.icons.tests.registering_app"
    label = "icontest"

    def ready(self) -> None:
        register_names("icontest", ICONTEST_NAMES)
