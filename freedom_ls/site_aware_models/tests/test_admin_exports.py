"""Tests for the shared CSV export format, widgets and resource base, and the
audit entry an admin export writes."""

from __future__ import annotations

import codecs
import csv
import io
from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import ClassVar

import pytest
from tablib import Dataset

from django.urls import reverse

from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.base.csv_safety import FORMULA_TRIGGERS
from freedom_ls.site_aware_models.admin_exports import (
    FormulaSafeCSV,
    IsoDateTimeWidget,
    IsoDateWidget,
    SpreadsheetBooleanWidget,
)
from freedom_ls.site_aware_models.tests.admin_export_stubs import (
    StubExportRow,
    StubExportRowAdmin,
    stub_export_admin_site,
)

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.urls("freedom_ls.site_aware_models.tests.admin_export_stubs"),
]


@pytest.fixture
def rows(mock_site_context) -> list[StubExportRow]:
    return [
        StubExportRow.objects.create(name="Sprocket", colour="red"),
        StubExportRow.objects.create(name="Cog", colour="red"),
        StubExportRow.objects.create(name="Gear", colour="blue"),
    ]


def _export_url(site: str = "stub_export_admin") -> str:
    return reverse(f"{site}:freedom_ls_site_aware_models_stubexportrow_export")


def _changelist_url(site: str = "stub_export_admin") -> str:
    return reverse(f"{site}:freedom_ls_site_aware_models_stubexportrow_changelist")


def _entry() -> AuditLogEntry:
    return AuditLogEntry.objects.get(action="record.exported")


def test_export_button_writes_the_count_filter_and_search_flag(staff_client, rows):
    staff_client.get(_export_url(), {"colour": "red", "q": "Sprocket"})

    assert _entry().details == {
        "via": "django_admin",
        "model": "stub export row",
        "count": 1,
        "filters": {"colour": "red"},
        "filter_labels": [{"label": "Colour", "value": "red"}],
        "search": True,
    }


def test_the_search_text_appears_nowhere_in_the_entry(staff_client, rows):
    staff_client.get(_export_url(), {"q": "Sprocket"})

    entry = _entry()
    stored = [entry.details, entry.target_label, entry.description]
    assert "Sprocket" not in str(stored)


def test_a_parameter_that_is_not_a_declared_filter_is_not_stored(staff_client, rows):
    staff_client.get(_export_url(), {"colour": "red", "email": "a@example.com"})

    assert _entry().details["filters"] == {"colour": "red"}


def test_the_entry_belongs_to_the_site_and_has_no_organisation(
    staff_client, rows, mock_site_context
):
    staff_client.get(_export_url())

    entry = _entry()
    assert (entry.target_label, entry.organisation) == (
        entry.site.name,
        None,
    )


def test_the_entry_names_the_acting_user(staff_client, rows):
    staff_client.get(_export_url())

    assert _entry().actor is not None


def test_the_export_action_writes_the_selected_row_count(staff_client, rows):
    staff_client.post(
        _changelist_url(),
        {
            "action": "export_admin_action",
            "_selected_action": [str(rows[0].pk), str(rows[2].pk)],
        },
    )

    assert _entry().details == {
        "via": "django_admin",
        "model": "stub export row",
        "count": 2,
        "filters": {},
        "filter_labels": [],
        "search": False,
    }


def test_the_export_action_stores_no_filters_from_the_changelist_url(
    staff_client, rows
):
    staff_client.post(
        f"{_changelist_url()}?colour=red",
        {
            "action": "export_admin_action",
            "_selected_action": [str(rows[0].pk)],
        },
    )

    details = _entry().details
    assert (details["count"], details["filters"], details["filter_labels"]) == (
        1,
        {},
        [],
    )


def test_the_export_action_over_all_matching_rows_stores_the_filters(
    staff_client, rows
):
    staff_client.post(
        f"{_changelist_url()}?colour=red&q=o",
        {
            "action": "export_admin_action",
            "_selected_action": [str(rows[0].pk)],
            "select_across": "1",
        },
    )

    details = _entry().details
    assert (
        details["count"],
        details["filters"],
        details["filter_labels"],
        details["search"],
    ) == (2, {"colour": "red"}, [{"label": "Colour", "value": "red"}], True)


def test_the_export_action_on_picked_rows_stores_no_search(staff_client, rows):
    staff_client.post(
        f"{_changelist_url()}?q=o",
        {
            "action": "export_admin_action",
            "_selected_action": [str(rows[0].pk)],
        },
    )

    assert _entry().details["search"] is False


class _RangeFilter:
    """A filter reading two parameters, whose form submits both, filled or not."""

    title = "created at"
    used_parameters: ClassVar[dict[str, object]] = {}

    def expected_parameters(self) -> list[str]:
        return ["created_from", "created_to"]

    def choices(self, changelist: object) -> list[dict[str, object]]:
        return [{"form": object()}]


@pytest.mark.parametrize(
    ("query", "filters", "labels"),
    [
        ({"created_from": "", "created_to": ""}, {}, []),
        (
            {"created_from": "2026-01-01", "created_to": ""},
            {"created_from": "2026-01-01"},
            [{"label": "Created at", "value": "2026-01-01"}],
        ),
    ],
)
def test_a_parameter_left_blank_is_not_a_filter(
    rf, monkeypatch, query, filters, labels
):
    model_admin = StubExportRowAdmin(StubExportRow, stub_export_admin_site)
    changelist = SimpleNamespace(filter_specs=[_RangeFilter()])
    monkeypatch.setattr(
        model_admin, "get_changelist_instance", lambda request: changelist
    )
    request = rf.get("/", query)

    assert (
        model_admin._declared_filter_values(request),
        model_admin._active_filter_labels(request),
    ) == (filters, labels)


def test_a_blank_value_that_is_a_selected_choice_is_a_filter(staff_client, rows):
    StubExportRow.objects.create(name="Plain", colour="")

    staff_client.get(_export_url(), {"colour": ""})

    details = _entry().details
    assert (details["count"], details["filters"]) == (1, {"colour": ""})


def test_an_export_of_zero_rows_still_writes(staff_client, mock_site_context):
    staff_client.get(_export_url())

    assert _entry().details["count"] == 0


def test_a_read_only_export_admin_writes_too(staff_client, rows):
    staff_client.get(_export_url("read_only_stub_export_admin"))

    assert _entry().details["count"] == 3


def test_the_entry_gives_the_count_filters_search_and_where(staff_client, rows):
    staff_client.get(_export_url(), {"colour": "red", "q": "o"})

    details = _entry().details
    assert (
        details["count"],
        details["filter_labels"],
        details["search"],
        details["via"],
    ) == (2, [{"label": "Colour", "value": "red"}], True, "django_admin")


class _FormOnlyFilter:
    """A filter whose choices are one form and carry no ``selected`` flag, as
    Unfold's related dropdown filter yields them. Its parameter value is a
    list, as Django's field filters store it."""

    def __init__(self, value: str | None, lookup_choices: list[tuple[int, str]] | None):
        self.lookup_kwarg = "course__id__exact"
        self.used_parameters = {} if value is None else {self.lookup_kwarg: [value]}
        if lookup_choices is not None:
            self.lookup_choices = lookup_choices

    def choices(self, changelist: object) -> list[dict[str, object]]:
        return [{"form": object()}]


def test_a_filter_whose_choices_lack_selected_is_worded_from_the_related_text():
    filter_spec = _FormOnlyFilter("2", [(1, "Algebra"), (2, "Geometry")])

    assert StubExportRowAdmin._selected_choice_text(filter_spec, object()) == "Geometry"


def test_a_filter_whose_choices_lack_selected_and_text_falls_back_to_none():
    for filter_spec in (
        _FormOnlyFilter("9", [(1, "Algebra")]),
        _FormOnlyFilter("2", None),
        _FormOnlyFilter(None, [(1, "Algebra")]),
    ):
        assert StubExportRowAdmin._selected_choice_text(filter_spec, object()) is None


def _rows(body: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(body.removeprefix("\ufeff"))))


@pytest.mark.parametrize("trigger", sorted(FORMULA_TRIGGERS))
def test_formula_safe_csv_escapes_header_starting_with_trigger(trigger: str) -> None:
    dataset = Dataset(headers=[f"{trigger}header", "count"])
    dataset.append(["a", 2])

    header, _ = _rows(FormulaSafeCSV().export_data(dataset))

    assert header == [f"'{trigger}header", "count"]


def test_formula_safe_csv_leaves_header_without_trigger_unchanged() -> None:
    dataset = Dataset(headers=["name", "count"])
    dataset.append(["a", 2])

    header, _ = _rows(FormulaSafeCSV().export_data(dataset))

    assert header == ["name", "count"]


def test_formula_safe_csv_escapes_body_cell_when_header_is_plain() -> None:
    dataset = Dataset(headers=["name", "count"])
    dataset.append(["=1+1", 2])

    _, row = _rows(FormulaSafeCSV().export_data(dataset))

    assert row == ["'=1+1", "2"]


def test_formula_safe_csv_escapes_body_cell_after_leading_whitespace() -> None:
    dataset = Dataset(headers=["name", "count"])
    dataset.append([" =1+1", 2])

    _, row = _rows(FormulaSafeCSV().export_data(dataset))

    assert row == ["' =1+1", "2"]


def test_formula_safe_csv_starts_with_utf8_bom() -> None:
    dataset = Dataset(headers=["a"])
    dataset.append(["b"])

    body = FormulaSafeCSV().export_data(dataset)

    assert body.encode("utf-8").startswith(codecs.BOM_UTF8)


def test_formula_safe_csv_leaves_non_string_cells_untouched() -> None:
    dataset = Dataset(headers=["none", "negative"])
    dataset.append([None, -5])

    _, row = _rows(FormulaSafeCSV().export_data(dataset))

    assert row == ["", "-5"]


def test_iso_datetime_widget_renders_isoformat_with_offset() -> None:
    value = datetime(2026, 9, 9, 12, 30, 0, tzinfo=UTC)

    assert IsoDateTimeWidget().render(value) == "2026-09-09T12:30:00+00:00"


def test_iso_datetime_widget_renders_none_as_empty() -> None:
    assert IsoDateTimeWidget().render(None) == ""


def test_iso_date_widget_renders_isoformat() -> None:
    assert IsoDateWidget().render(date(2026, 9, 9)) == "2026-09-09"


def test_iso_date_widget_renders_none_as_empty() -> None:
    assert IsoDateWidget().render(None) == ""


@pytest.mark.parametrize(
    ("value", "expected"),
    [(True, "TRUE"), (False, "FALSE"), (None, "")],
)
def test_spreadsheet_boolean_widget_renders_text_booleans(
    value: bool | None, expected: str
) -> None:
    assert SpreadsheetBooleanWidget().render(value) == expected
