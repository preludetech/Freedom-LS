"""Names for pages that apps built on top of this one serve.

The app that owns a page registers its URL name from its `AppConfig.ready()`,
so an app below it can link to the page without naming that app.
"""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager

from django.urls import NoReverseMatch, reverse

_url_names: dict[str, str] = {}


def register_page_link(name: str, url_name: str) -> None:
    """Have the page link `name` lead to `url_name`."""
    _url_names[name] = url_name


@contextmanager
def use_page_links(links: Mapping[str, str]) -> Iterator[None]:
    """Swap the whole registry for `links`, and restore it afterwards."""
    global _url_names
    previous = _url_names
    _url_names = dict(links)
    try:
        yield
    finally:
        _url_names = previous


def page_link(name: str, **kwargs: object) -> str:
    """The URL of the page called `name`.

    Raises `NoReverseMatch` when no app registered the name or the project does
    not serve its URL.
    """
    try:
        url_name = _url_names[name]
    except KeyError as error:
        raise NoReverseMatch(f"No page link is registered as {name!r}.") from error
    return reverse(url_name, kwargs=kwargs)
