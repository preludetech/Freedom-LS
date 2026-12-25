"""Tests for `scripts/generate_place_data.py`, on a small source written here."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.generate_place_data import main, parse_countries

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
    source.mkdir()
    (source / "countryInfo.txt").write_text("\n".join(SOURCE_LINES), encoding="utf-8")

    assert main(["--source", str(source), "--output", str(output)]) == 0

    countries = json.loads((output / "countries.json").read_text(encoding="utf-8"))
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert countries == parse_countries(SOURCE_LINES)
    assert (manifest["source"], manifest["licence"]) == ("GeoNames", "CC BY 4.0")
    assert manifest["files"] == ["countryInfo.txt"]


def test_a_source_without_the_dump_writes_nothing(tmp_path: Path) -> None:
    output = tmp_path / "data"

    assert main(["--source", str(tmp_path), "--output", str(output)]) == 1

    assert not output.exists()
