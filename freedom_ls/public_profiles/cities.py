"""The cities a profile may show: loading them from the bundled list, and
searching them."""

import gzip
import itertools
from collections.abc import Iterator
from pathlib import Path

from django.db import transaction
from django.db.models import Q, QuerySet

from freedom_ls.public_profiles.models import City

#: One city a line, tab-separated, in the order `_read_cities` reads.
CITIES_FILE = Path(__file__).resolve().parent / "data" / "cities.tsv.gz"

_BATCH_SIZE = 5000


def _read_cities(path: Path) -> Iterator[City]:
    with gzip.open(path, "rt", encoding="utf-8", newline="\n") as lines:
        for line in lines:
            geonames_id, name, ascii_name, region, country_code, population = (
                line.rstrip("\n").split("\t")
            )
            yield City(
                geonames_id=int(geonames_id),
                name=name,
                ascii_name=ascii_name,
                region=region,
                country_code=country_code,
                population=int(population),
            )


def load_cities(path: Path) -> int:
    """Add or update a `City` for each line of the file, and return how many it
    read. No row is deleted, because a profile may name a city GeoNames has
    since dropped."""
    loaded = 0
    with transaction.atomic():
        for batch in itertools.batched(_read_cities(path), _BATCH_SIZE, strict=False):
            City.objects.bulk_create(
                batch,
                update_conflicts=True,
                unique_fields=["geonames_id"],
                update_fields=[
                    "name",
                    "ascii_name",
                    "region",
                    "country_code",
                    "population",
                ],
            )
            loaded += len(batch)
    return loaded


def region_names(country: str) -> list[str]:
    """The names of the provinces or states `country` has cities in, in order. No
    country, no names."""
    if not country:
        return []
    return list(
        City.objects.filter(country_code=country)
        .exclude(region="")
        .order_by("region")
        .values_list("region", flat=True)
        .distinct()
    )


def search_cities(
    queryset: QuerySet[City], term: str, country: str = "", region: str = ""
) -> QuerySet[City]:
    """The cities of `country` whose name holds `term`, biggest first, only those
    of `region` when one is given. No country, no cities."""
    if not country:
        return queryset.none()
    if region:
        queryset = queryset.filter(region=region)
    return queryset.filter(
        Q(name__icontains=term) | Q(ascii_name__icontains=term),
        country_code=country,
    ).order_by("-population", "name", "pk")
