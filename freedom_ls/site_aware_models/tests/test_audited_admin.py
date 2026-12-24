"""Every admin change, bulk run and export reaches the registered admin
recorder, and none goes through while no recorder is registered."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass

import pytest

from django.contrib.auth import get_user_model
from django.contrib.sites.models import Site
from django.core.exceptions import ImproperlyConfigured
from django.db.models import Model
from django.http import HttpRequest
from django.test import Client, RequestFactory
from django.urls import reverse

from freedom_ls.base.json_types import JSONValue
from freedom_ls.site_aware_models.audited_admin import (
    admin_recorder,
    audited_bulk_change,
    use_admin_recorder,
)
from freedom_ls.site_aware_models.models import SiteTimeZoneConfig
from freedom_ls.site_aware_models.tests.admin_export_stubs import (
    StubExportRow,
    editable_stub_admin_site,
)

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.urls("freedom_ls.site_aware_models.tests.admin_export_stubs"),
]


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


@pytest.fixture
def admin_client(mock_site_context) -> Client:
    client = Client()
    client.force_login(
        get_user_model().objects.create_superuser("admin@example.com", "password")
    )
    return client


@pytest.fixture
def config(mock_site_context) -> SiteTimeZoneConfig:
    # Factory-free: the row under test is the only one the site may hold.
    config: SiteTimeZoneConfig = SiteTimeZoneConfig.objects.create(time_zone="UTC")
    return config


@pytest.fixture
def row(mock_site_context) -> StubExportRow:
    row: StubExportRow = StubExportRow.objects.create(name="Sprocket", colour="red")
    return row


def _url(model: str, view: str, *args: object) -> str:
    return reverse(
        f"editable_stub_admin:freedom_ls_site_aware_models_{model}_{view}", args=args
    )


def _config_data(time_zone: str) -> dict[str, str]:
    return {"time_zone": time_zone, "show_time_zone_to_learners": "on"}


def test_an_add_records_the_fields_and_their_values(admin_client, recorder):
    admin_client.post(
        _url("sitetimezoneconfig", "add"), _config_data("Africa/Johannesburg")
    )

    config = SiteTimeZoneConfig.objects.get()
    assert recorder.objects == [
        Recorded(
            action="record.created",
            label=str(config),
            fields=[
                {
                    "field": "time_zone",
                    "label": "Time zone",
                    "value": "Africa/Johannesburg",
                },
                {
                    "field": "show_time_zone_to_learners",
                    "label": "Show time zone to learners",
                    "value": True,
                },
            ],
            inlines=None,
            in_bulk_run=False,
        )
    ]


def test_a_change_records_old_and_new_values(admin_client, recorder, config):
    admin_client.post(
        _url("sitetimezoneconfig", "change", config.pk),
        _config_data("Africa/Johannesburg"),
    )

    [recorded] = recorder.objects
    assert (recorded.action, recorded.fields, recorded.inlines) == (
        "record.changed",
        [
            {
                "field": "time_zone",
                "label": "Time zone",
                "old": "UTC",
                "new": "Africa/Johannesburg",
            },
            {
                "field": "show_time_zone_to_learners",
                "label": "Show time zone to learners",
                "old": False,
                "new": True,
            },
        ],
        [],
    )


def test_a_delete_records_no_fields(admin_client, recorder, config):
    label = str(config)

    admin_client.post(_url("sitetimezoneconfig", "delete", config.pk), {"post": "yes"})

    assert recorder.objects == [
        Recorded("record.deleted", label, None, None, in_bulk_run=False)
    ]


def test_delete_selected_records_each_row_inside_a_bulk_run(
    admin_client, recorder, row
):
    admin_client.post(
        _url("stubexportrow", "changelist"),
        {"action": "delete_selected", "_selected_action": [str(row.pk)], "post": "yes"},
    )

    assert recorder.objects == [
        Recorded("record.deleted", "Sprocket", None, None, in_bulk_run=True)
    ]


def test_a_list_editable_save_records_only_the_changed_row(admin_client, recorder, row):
    unchanged = StubExportRow.objects.create(name="Cog", colour="red")

    admin_client.post(
        _url("stubexportrow", "changelist"),
        {
            "form-TOTAL_FORMS": "2",
            "form-INITIAL_FORMS": "2",
            "form-0-id": str(row.pk),
            "form-0-colour": "blue",
            "form-1-id": str(unchanged.pk),
            "form-1-colour": "red",
            "_save": "Save",
        },
    )

    assert recorder.objects == [
        Recorded(
            "record.changed",
            "Sprocket",
            [{"field": "colour", "label": "Colour", "old": "red", "new": "blue"}],
            [],
            in_bulk_run=True,
        )
    ]


def test_an_audited_bulk_change_records_only_the_changed_row(
    admin_client, recorder, row
):
    StubExportRow.objects.create(name="Cog", colour="blue")
    request = RequestFactory().post("/")
    model_admin = editable_stub_admin_site.get_model_admin(StubExportRow)
    rows = StubExportRow.objects.all()

    with audited_bulk_change(model_admin, request, rows, ["colour"]):
        rows.update(colour="blue")

    assert recorder.objects == [
        Recorded(
            "record.changed",
            "Sprocket",
            [{"field": "colour", "label": "Colour", "old": "red", "new": "blue"}],
            [],
            in_bulk_run=True,
        )
    ]


def test_an_export_records_the_count_filters_and_search(admin_client, recorder, row):
    admin_client.get(
        _url("stubexportrow", "export"), {"colour": "red", "q": "Sprocket"}
    )

    assert recorder.exports == [
        Exported(
            model=StubExportRow,
            count=1,
            filters={"colour": "red"},
            filter_labels=[{"label": "Colour", "value": "red"}],
            search=True,
        )
    ]


def test_a_change_with_no_recorder_raises_and_leaves_the_row(admin_client, config):
    with use_admin_recorder(None), pytest.raises(ImproperlyConfigured):
        admin_client.post(
            _url("sitetimezoneconfig", "change", config.pk),
            _config_data("Africa/Johannesburg"),
        )

    config.refresh_from_db()
    assert config.time_zone == "UTC"


def test_use_admin_recorder_restores_the_previous_recorder_after_an_error(recorder):
    with pytest.raises(RuntimeError), use_admin_recorder(None):
        raise RuntimeError

    assert admin_recorder() is recorder
