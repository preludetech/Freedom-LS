"""Whether a dotted path points at code the project has installed."""

from django.apps import apps


def dotted_path_is_installed(dotted: str) -> bool:
    """False when `dotted` points into a freedom_ls app that isn't installed.

    A path outside FLS counts as installed: a project's own code belongs to no
    FLS app, and importing it is what shows whether it is there.
    """
    if not dotted.startswith("freedom_ls."):
        return True
    return apps.get_containing_app_config(dotted.rsplit(".", 1)[0]) is not None
