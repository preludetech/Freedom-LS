"""Parts of the page shell that apps built on top of this one supply.

The page shell names places, such as `footer_links`. An app registers a template
of its own for a place from its `AppConfig.ready()`, so the shell names none of
the apps above this one. `{% page_parts "<place>" %}` renders them.
"""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass

from django.apps import apps


@dataclass(frozen=True)
class _Part:
    order: int
    app: str


_parts: dict[str, dict[str, _Part]] = {}


def register_page_part(place: str, template_name: str, order: int, *, app: str) -> None:
    """Render `template_name` at `place`, after the parts with a lower `order`,
    wherever `app` (an `AppConfig.name`) is installed."""
    _parts.setdefault(place, {})[template_name] = _Part(order, app)


@contextmanager
def use_page_parts(place: str, parts: Sequence[tuple[str, str]]) -> Iterator[None]:
    """Swap the parts of `place` for `(template_name, app)` pairs, rendered in the
    order given, and restore them afterwards. Other places keep theirs."""
    previous = _parts.get(place)
    _parts[place] = {
        template_name: _Part(order, app)
        for order, (template_name, app) in enumerate(parts)
    }
    try:
        yield
    finally:
        if previous is None:
            del _parts[place]
        else:
            _parts[place] = previous


def parts_for(place: str) -> list[str]:
    """The templates to render at `place`, in order."""
    registered = sorted(_parts.get(place, {}).items(), key=lambda item: item[1].order)
    return [name for name, part in registered if apps.is_installed(part.app)]
