"""An admin recorder that keeps what it is handed, for tests of what an admin
sends to the registered recorder."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass

import pytest

from django.contrib.sites.models import Site
from django.db.models import Model
from django.http import HttpRequest

from freedom_ls.base.json_types import JSONValue
from freedom_ls.site_aware_models.audited_admin import use_admin_recorder


@dataclass
class Recorded:
    action: str
    label: str
    fields: list[JSONValue] | None
    inlines: list[JSONValue] | None
    in_bulk_run: bool


@dataclass
class Exported:
    model: type[Model]
    count: int
    filters: dict[str, JSONValue]
    filter_labels: list[JSONValue]
    search: bool


class StubRecorder:
    def __init__(self) -> None:
        self.objects: list[Recorded] = []
        self.exports: list[Exported] = []
        self._in_bulk_run = False

    def record_object(
        self,
        *,
        request: HttpRequest,
        action: str,
        obj: Model,
        label: str,
        organisation: Model | None,
        subjects: Sequence[Model],
        site: Site | None,
        fields: list[JSONValue] | None,
        inlines: list[JSONValue] | None,
    ) -> None:
        self.objects.append(Recorded(action, label, fields, inlines, self._in_bulk_run))

    @contextmanager
    def bulk_run(self, request: HttpRequest) -> Iterator[None]:
        self._in_bulk_run = True
        try:
            yield
        finally:
            self._in_bulk_run = False

    def record_export(
        self,
        *,
        request: HttpRequest,
        site: Site,
        model: type[Model],
        count: int,
        filters: dict[str, JSONValue],
        filter_labels: list[JSONValue],
        search: bool,
    ) -> None:
        self.exports.append(Exported(model, count, filters, filter_labels, search))

    def default_organisation(self, obj: Model) -> Model | None:
        return None


@pytest.fixture
def recorder() -> Iterator[StubRecorder]:
    stub = StubRecorder()
    with use_admin_recorder(stub):
        yield stub
