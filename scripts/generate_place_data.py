"""Regenerate the place data bundled with `public_profiles` from GeoNames dumps.

`--source` is a directory holding the dumps, downloaded from
https://download.geonames.org/export/dump/: `countryInfo.txt`. The script writes
`countries.json` (country code to name, in name order) and `manifest.json` (where the data came
from, when it was built and its licence). GeoNames data is licensed CC BY 4.0.
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections.abc import Iterable
from datetime import UTC, date, datetime
from pathlib import Path

DEFAULT_OUTPUT = (
    Path(__file__).resolve().parents[1] / "freedom_ls" / "public_profiles" / "data"
)
COUNTRY_FILE = "countryInfo.txt"

# GeoNames still lists these, but ISO 3166-1 has withdrawn them: nobody lives there now.
DISSOLVED_COUNTRY_CODES = frozenset({"AN", "CS"})

_COUNTRY_CODE = re.compile(r"[A-Z]{2}")
_NAME_COLUMN = 4


def parse_countries(lines: Iterable[str]) -> dict[str, str]:
    """`{code: name}` in name order, from the rows of `countryInfo.txt`."""
    countries: dict[str, str] = {}
    for number, line in enumerate(lines, start=1):
        if line.startswith("#") or not line.strip():
            continue
        columns = line.rstrip("\r\n").split("\t")
        code = columns[0]
        name = columns[_NAME_COLUMN].strip() if len(columns) > _NAME_COLUMN else ""
        if not _COUNTRY_CODE.fullmatch(code) or not name or not name.isprintable():
            raise ValueError(f"{COUNTRY_FILE} line {number} is not a country: {line!r}")
        if code not in DISSOLVED_COUNTRY_CODES:
            countries[code] = name
    return dict(sorted(countries.items(), key=lambda item: _sort_key(item[1])))


def _sort_key(name: str) -> str:
    # Accent-folded, so an accented first letter sorts with its plain one and not after Z.
    folded = unicodedata.normalize("NFKD", name)
    return "".join(ch for ch in folded if not unicodedata.combining(ch)).casefold()


def build_manifest(files: list[str], built_on: date) -> dict[str, object]:
    return {
        "source": "GeoNames",
        "url": "https://download.geonames.org/export/dump/",
        "files": files,
        "date": built_on.isoformat(),
        "licence": "CC BY 4.0",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
    }


def serialise(data: dict[str, object] | dict[str, str]) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    source: Path = args.source
    output: Path = args.output
    country_file = source / COUNTRY_FILE
    if not country_file.is_file():
        print(f"{country_file} not found. Download it from GeoNames first.")
        return 1

    with country_file.open(encoding="utf-8") as lines:
        countries = parse_countries(lines)
    files = {
        "countries.json": serialise(countries),
        "manifest.json": serialise(
            build_manifest([COUNTRY_FILE], datetime.now(tz=UTC).date())
        ),
    }

    output.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (output / name).write_text(text, encoding="utf-8")
    print(f"countries: {len(countries)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
