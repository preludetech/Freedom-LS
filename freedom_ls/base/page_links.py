"""Names for pages that apps built on top of this one serve.

The app that owns a page registers its URL name from its `AppConfig.ready()`,
so an app below it can link to the page without naming that app.
"""

from django.urls import NoReverseMatch, reverse

_url_names: dict[str, str] = {}


def register_page_link(name: str, url_name: str) -> None:
    """Have the page link `name` lead to `url_name`."""
    _url_names[name] = url_name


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
