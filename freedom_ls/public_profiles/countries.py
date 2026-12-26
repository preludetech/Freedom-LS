"""The countries a profile may show, read from the bundled list."""

import functools
import json
from pathlib import Path

_COUNTRIES_FILE = Path(__file__).resolve().parent / "data" / "countries.json"


@functools.cache
def _countries() -> dict[str, str]:
    # Code to name. The file holds them in name order.
    countries: dict[str, str] = json.loads(_COUNTRIES_FILE.read_text(encoding="utf-8"))
    return countries


def country_choices() -> list[tuple[str, str]]:
    """One `(code, name)` pair per country, sorted by name."""
    return list(_countries().items())


def country_name(code: str) -> str:
    """The country's name, empty for no code or one that is not on offer."""
    return _countries().get(code, "")


def country_codes() -> frozenset[str]:
    return frozenset(_countries())
