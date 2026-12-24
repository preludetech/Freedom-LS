"""What the report on a removed part placement counts.

Deleting a part placement takes rows with it: the placement's own cascades, plus
whatever `part_placement_removed` receivers report. The report names each kind by
its model label, as Django's deletion collector gives it, with the noun to print.
An app built on top of content_engine registers its pairs from its
`AppConfig.ready()`, so content_engine names none of its models.
"""

from collections.abc import Iterable, Iterator
from contextlib import contextmanager

from django.apps import apps

_OWN_PAIR = (
    "freedom_ls_content_engine.CoursePartChildDueDate",
    "part child due date(s)",
)

_nouns: dict[str, str] = {}


def register_report_noun(model_label: str, noun: str) -> None:
    """Count deleted `model_label` rows in the report, as `noun`."""
    _nouns[model_label] = noun


def report_nouns() -> tuple[tuple[str, str], ...]:
    """The (model label, noun) pairs to print: the registered ones whose app is
    installed, in registration order, then content_engine's own."""
    installed = {app_config.label for app_config in apps.get_app_configs()}
    registered = (
        (label, noun)
        for label, noun in _nouns.items()
        if label.partition(".")[0] in installed
    )
    return (*registered, _OWN_PAIR)


@contextmanager
def use_report_nouns(pairs: Iterable[tuple[str, str]]) -> Iterator[None]:
    """Swap the registered pairs for `pairs`, and restore them afterwards."""
    global _nouns
    previous = _nouns
    _nouns = dict(pairs)
    try:
        yield
    finally:
        _nouns = previous
