"""Loading the city list into `City` rows, from small files written here."""

import gzip
from io import StringIO
from pathlib import Path

import pytest

from django.core.management import call_command

from freedom_ls.public_profiles import cities
from freedom_ls.public_profiles.factories import CityFactory
from freedom_ls.public_profiles.models import City

pytestmark = pytest.mark.django_db

CAPE_TOWN = ("1", "Cape Town", "Cape Town", "Western Cape", "ZA", "400")
ZURICH = ("2", "Zürich", "Zurich", "", "CH", "300")


def _city_file(path: Path, *rows: tuple[str, ...]) -> Path:
    text = "".join("\t".join(row) + "\n" for row in rows)
    path.write_bytes(gzip.compress(text.encode()))
    return path


def _stored() -> list[tuple[object, ...]]:
    return list(
        City.objects.order_by("pk").values_list(
            "geonames_id", "name", "ascii_name", "region", "country_code", "population"
        )
    )


def test_loading_the_same_file_twice_leaves_the_same_rows(tmp_path):
    path = _city_file(tmp_path / "cities.tsv.gz", CAPE_TOWN, ZURICH)

    cities.load_cities(path)
    first = _stored()

    assert cities.load_cities(path) == 2
    assert (
        _stored()
        == first
        == [
            (1, "Cape Town", "Cape Town", "Western Cape", "ZA", 400),
            (2, "Zürich", "Zurich", "", "CH", 300),
        ]
    )


def test_a_reload_updates_a_changed_row_and_keeps_a_missing_one(tmp_path):
    cities.load_cities(_city_file(tmp_path / "first.gz", CAPE_TOWN, ZURICH))

    cities.load_cities(_city_file(tmp_path / "second.gz", (*CAPE_TOWN[:-1], "500")))

    assert [(row[0], row[-1]) for row in _stored()] == [(1, 500), (2, 300)]


def test_the_command_loads_the_bundled_file_and_prints_the_count(tmp_path, monkeypatch):
    monkeypatch.setattr(
        cities, "CITIES_FILE", _city_file(tmp_path / "cities.tsv.gz", CAPE_TOWN)
    )
    out = StringIO()

    call_command("load_cities", stdout=out)

    assert "1" in out.getvalue()
    assert City.objects.count() == 1


def test_a_search_matches_either_name_in_one_country_biggest_first():
    small = CityFactory(name="Zürich Dorf", ascii_name="Zurich Dorf", population=1)
    big = CityFactory(name="Zürich", ascii_name="Zurich", population=9)
    CityFactory(name="Zürich", ascii_name="Zurich", country_code="US")

    found = cities.search_cities(City.objects.all(), "zurich", country=big.country_code)

    assert list(found) == [big, small]
    assert list(cities.search_cities(City.objects.all(), "zurich")) == []


def test_a_search_narrowed_to_a_province_leaves_out_the_others():
    inside = CityFactory(name="Springs", region="Gauteng")
    CityFactory(name="Springfontein", region="Free State")

    found = cities.search_cities(
        City.objects.all(), "spring", country="ZA", region="Gauteng"
    )

    assert list(found) == [inside]


def test_a_countrys_provinces_are_listed_once_each_by_name():
    CityFactory(region="Western Cape")
    CityFactory(region="Western Cape")
    CityFactory(region="Free State")
    CityFactory(region="")
    CityFactory(region="Texas", country_code="US")

    assert cities.region_names("ZA") == ["Free State", "Western Cape"]
    assert cities.region_names("") == []
