"""How to fetch a sitting's applicant along with the sitting.

An app built on top of form_engine that links its own rows to a sitting
registers the `select_related` path from FormProgress to the applicant from its
`AppConfig.ready()`, so form_engine names none of its models.
"""

from collections.abc import Iterable, Iterator
from contextlib import contextmanager

from django.apps import apps

# Each path, with the `AppConfig.name` of the app that owns the relation.
_paths: dict[str, str] = {}


def register_applicant_path(path: str, *, app: str) -> None:
    """Fetch `path` with a sitting wherever `app` is installed."""
    _paths[path] = app


def applicant_paths() -> tuple[str, ...]:
    """The registered paths whose app is installed, in registration order."""
    return tuple(path for path, app in _paths.items() if apps.is_installed(app))


@contextmanager
def use_applicant_paths(paths: Iterable[tuple[str, str]]) -> Iterator[None]:
    """Swap the registered (path, app) pairs for `paths`, and restore them afterwards."""
    global _paths
    previous = _paths
    _paths = dict(paths)
    try:
        yield
    finally:
        _paths = previous
