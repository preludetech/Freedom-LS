"""Where the notifications of a category lead.

The app that owns the page registers its URL builder from its
`AppConfig.ready()`, so a category names no app above this one. A builder is the
dotted path of a function that takes a notification's target and returns a URL
or None.
"""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager

from freedom_ls.base.notification_categories import NotificationCategory
from freedom_ls.comms.installed_paths import dotted_path_is_installed

_builders: dict[str, str] = {}


def register_notification_url(category_key: str, builder: str) -> None:
    """Have notifications of the category `category_key` lead where `builder` says."""
    _builders[category_key] = builder


@contextmanager
def use_notification_urls(builders: Mapping[str, str]) -> Iterator[None]:
    """Swap the whole registry for `builders`, and restore it afterwards."""
    global _builders
    previous = _builders
    _builders = dict(builders)
    try:
        yield
    finally:
        _builders = previous


def notification_url_builder(category: NotificationCategory) -> str | None:
    """The category's own `url_builder`, else the registered one when its app is
    installed, else None."""
    if category.url_builder is not None:
        return category.url_builder
    builder = _builders.get(category.key)
    if builder is None or not dotted_path_is_installed(builder):
        return None
    return builder
