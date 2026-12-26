"""Tests for `scripts/generate_place_data.py`, on a small source written here."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from scripts.generate_place_data import (
    main,
    parse_cities,
    parse_countries,
    parse_regions,
)

pytestmark = pytest.mark.dev_tooling


def country_line(code: str, name: str) -> str:
    """A `countryInfo.txt` row: tab-separated, the code first and the name fifth."""
    return "\t".join([code, f"{code}X", "000", code, name, "Capital"])


SOURCE_LINES = [
    "# Comment lines carry no country.",
    "#ISO\tISO3\tISO-Numeric\tfips\tCountry\tCapital",
    country_line("ZW", "Zimbabwe"),
    country_line("AT", "Austria"),
    country_line("CI", "Côte d'Ivoire"),
    country_line("CY", "Cyprus"),
    # Dissolved countries that GeoNames still lists.
    country_line("CS", "Serbia and Montenegro"),
    country_line("AN", "Netherlands Antilles"),
]


def city_line(
    geonames_id: int,
    name: str,
    *,
    country: str = "AT",
    region_code: str = "09",
    population: int = 1000,
) -> str:
    """A `cities500.txt` row: nineteen tab-separated columns."""
    columns = [""] * 19
    columns[0] = str(geonames_id)
    columns[1] = name
    columns[2] = f"{name} ascii"
    columns[8] = country
    columns[10] = region_code
    columns[14] = str(population)
    return "\t".join(columns)


REGION_LINES = ["AT.09\tVienna\tVienna\t2761367"]
CITY_LINES = [
    city_line(20, "Wien", population=1_691_468),
    city_line(3, "Nowhere", region_code=""),
    city_line(100, "Unlisted region", region_code="77"),
    # A country the list leaves out.
    city_line(5, "Belgrade", country="CS"),
]


def write_source(source: Path) -> None:
    source.mkdir()
    for name, lines in [
        ("countryInfo.txt", SOURCE_LINES),
        ("admin1CodesASCII.txt", REGION_LINES),
        ("cities500.txt", CITY_LINES),
    ]:
        (source / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_cities_carry_their_region_name_and_come_in_id_order() -> None:
    rows = parse_cities(CITY_LINES, parse_regions(REGION_LINES), {"AT"})

    assert rows == [
        ("3", "Nowhere", "Nowhere ascii", "", "AT", "1000"),
        ("20", "Wien", "Wien ascii", "Vienna", "AT", "1691468"),
        ("100", "Unlisted region", "Unlisted region ascii", "", "AT", "1000"),
    ]


@pytest.mark.parametrize(
    "line",
    [
        "1\tonly two columns",
        city_line(1, " "),
        city_line(1, "Town", population=-1),
    ],
)
def test_a_row_that_is_not_a_city_stops_the_build(line: str) -> None:
    with pytest.raises(ValueError, match="cities500"):
        parse_cities([line], {}, {"AT"})


def test_two_builds_of_the_same_source_give_the_same_city_file(tmp_path: Path) -> None:
    source = tmp_path / "source"
    write_source(source)

    for output in ("first", "second"):
        assert main(["--source", str(source), "--output", str(tmp_path / output)]) == 0

    first = (tmp_path / "first" / "cities.tsv.gz").read_bytes()
    assert first == (tmp_path / "second" / "cities.tsv.gz").read_bytes()
    assert gzip.decompress(first).decode().splitlines()[0].split("\t")[:2] == [
        "3",
        "Nowhere",
    ]


def test_the_countries_that_exist_are_read_in_name_order() -> None:
    countries = parse_countries(SOURCE_LINES)

    assert list(countries.items()) == [
        ("AT", "Austria"),
        ("CI", "Côte d'Ivoire"),
        ("CY", "Cyprus"),
        ("ZW", "Zimbabwe"),
    ]


@pytest.mark.parametrize(
    "line",
    ["ZZ\tonly two columns", country_line("zz", "Lower"), country_line("ZZ", " ")],
)
def test_a_row_that_is_not_a_country_stops_the_build(line: str) -> None:
    with pytest.raises(ValueError, match="countryInfo"):
        parse_countries([line])


def test_the_script_writes_the_country_list_and_names_its_source(
    tmp_path: Path,
) -> None:
    source, output = tmp_path / "source", tmp_path / "data"
    write_source(source)

    assert main(["--source", str(source), "--output", str(output)]) == 0

    countries = json.loads((output / "countries.json").read_text(encoding="utf-8"))
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert countries == parse_countries(SOURCE_LINES)
    assert (manifest["source"], manifest["licence"]) == ("GeoNames", "CC BY 4.0")
    assert manifest["files"] == [
        "countryInfo.txt",
        "admin1CodesASCII.txt",
        "cities500.txt",
    ]


def test_a_source_without_the_dump_writes_nothing(tmp_path: Path) -> None:
    output = tmp_path / "data"

    assert main(["--source", str(tmp_path), "--output", str(output)]) == 1

    assert not output.exists()
