"""Regenerate the place data bundled with `public_profiles` from GeoNames dumps.

`--source` is a directory holding the dumps, downloaded from
https://download.geonames.org/export/dump/: `countryInfo.txt`, `admin1CodesASCII.txt` and
`cities500.txt` (unzipped from `cities500.zip`). The script writes `countries.json` (country
code to name, in name order), `cities.tsv.gz` (one city a line: GeoNames id, name, ASCII name,
region name, country code and population, in id order) and `manifest.json` (where the data came
from, when it was built and its licence). GeoNames data is licensed CC BY 4.0.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import unicodedata
from collections.abc import Container, Iterable
from datetime import UTC, date, datetime
from pathlib import Path

DEFAULT_OUTPUT = (
    Path(__file__).resolve().parents[1] / "freedom_ls" / "public_profiles" / "data"
)
COUNTRY_FILE = "countryInfo.txt"
REGION_FILE = "admin1CodesASCII.txt"
CITY_FILE = "cities500.txt"
SOURCE_FILES = [COUNTRY_FILE, REGION_FILE, CITY_FILE]

# GeoNames still lists these, but ISO 3166-1 has withdrawn them: nobody lives there now.
DISSOLVED_COUNTRY_CODES = frozenset({"AN", "CS"})

_COUNTRY_CODE = re.compile(r"[A-Z]{2}")
_NAME_COLUMN = 4
_CITY_COLUMNS = 19
_NUMBER = re.compile(r"[0-9]+")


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


def parse_regions(lines: Iterable[str]) -> dict[str, str]:
    """`{"CC.code": name}`, from the rows of `admin1CodesASCII.txt`."""
    regions: dict[str, str] = {}
    for number, line in enumerate(lines, start=1):
        columns = line.rstrip("\r\n").split("\t")
        name = columns[1].strip() if len(columns) > 1 else ""
        if not name or not name.isprintable():
            raise ValueError(f"{REGION_FILE} line {number} is not a region: {line!r}")
        regions[columns[0]] = name
    return regions


def parse_cities(
    lines: Iterable[str], regions: dict[str, str], countries: Container[str]
) -> list[tuple[str, str, str, str, str, str]]:
    """One `(id, name, ascii name, region name, country code, population)` row for each
    city of a country in `countries`, in id order, from the rows of `cities500.txt`."""
    cities: list[tuple[str, str, str, str, str, str]] = []
    for number, line in enumerate(lines, start=1):
        columns = line.rstrip("\r\n").split("\t")
        if len(columns) != _CITY_COLUMNS:
            raise ValueError(f"{CITY_FILE} line {number} is not a city: {line!r}")
        geonames_id, name, ascii_name = columns[0], columns[1], columns[2]
        country, region_code, population = columns[8], columns[10], columns[14]
        if not (
            _NUMBER.fullmatch(geonames_id)
            and name.strip()
            and name.isprintable()
            and ascii_name.isprintable()
            and _NUMBER.fullmatch(population)
        ):
            raise ValueError(f"{CITY_FILE} line {number} is not a city: {line!r}")
        if country in countries:
            region = regions.get(f"{country}.{region_code}", "")
            cities.append((geonames_id, name, ascii_name, region, country, population))
    return sorted(cities, key=lambda city: int(city[0]))


def pack_cities(cities: list[tuple[str, str, str, str, str, str]]) -> bytes:
    text = "".join("\t".join(city) + "\n" for city in cities)
    # No timestamp in the header, so unchanged input gives the same bytes.
    return gzip.compress(text.encode(), mtime=0)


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
    for name in SOURCE_FILES:
        if not (source / name).is_file():
            print(f"{source / name} not found. Download it from GeoNames first.")
            return 1

    with (source / COUNTRY_FILE).open(encoding="utf-8") as lines:
        countries = parse_countries(lines)
    with (source / REGION_FILE).open(encoding="utf-8") as lines:
        regions = parse_regions(lines)
    with (source / CITY_FILE).open(encoding="utf-8") as lines:
        cities = parse_cities(lines, regions, countries)
    files = {
        "countries.json": serialise(countries).encode(),
        "cities.tsv.gz": pack_cities(cities),
        "manifest.json": serialise(
            build_manifest(SOURCE_FILES, datetime.now(tz=UTC).date())
        ).encode(),
    }

    output.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (output / name).write_bytes(content)
    print(f"countries: {len(countries)}, cities: {len(cities)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
