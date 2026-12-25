"""Tests for the hr_attributes list admins."""

from __future__ import annotations

import pytest

from django.contrib import messages
from django.contrib.messages import get_messages
from django.urls import reverse

from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.hr_attributes"):
    pytest.skip("hr_attributes not installed", allow_module_level=True)

from freedom_ls.hr_attributes.factories import (
    DepartmentFactory,
    JobTitleFactory,
    LearnerHRAttributesFactory,
    LocationFactory,
)
from freedom_ls.hr_attributes.models import (
    OrganisationHRSettings,
)

CASES = [
    pytest.param(JobTitleFactory, "jobtitle", "job_title", id="job_title"),
    pytest.param(DepartmentFactory, "department", "department", id="department"),
    pytest.param(LocationFactory, "location", "location", id="location"),
]


def _url(model_name: str, view: str, *args: object) -> str:
    return reverse(f"admin:freedom_ls_hr_attributes_{model_name}_{view}", args=args)


def _changelist_names(response) -> set[str]:
    return {entry.name for entry in response.context["cl"].result_list}


def _message_level_and_count(response) -> tuple[int, str]:
    """The level of the one message the action left, and the count it opens with."""
    [message] = get_messages(response.wsgi_request)
    return message.level, message.message.split()[0]


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_changelist_loads(staff_client, factory_class, model_name, field):
    # Arrange
    entry = factory_class()

    # Act
    response = staff_client.get(_url(model_name, "changelist"))

    # Assert
    assert response.status_code == 200
    assert _changelist_names(response) == {entry.name}


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_organisation_filter_narrows_to_that_organisation(
    staff_client, factory_class, model_name, field
):
    # Arrange
    wanted = factory_class()
    factory_class()

    # Act
    response = staff_client.get(
        _url(model_name, "changelist"),
        {"organisation__id__exact": wanted.organisation.pk},
    )

    # Assert
    assert _changelist_names(response) == {wanted.name}


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_inactive_filter_narrows_to_inactive_entries(
    staff_client, factory_class, model_name, field
):
    # Arrange
    inactive = factory_class(is_active=False)
    factory_class(is_active=True)

    # Act
    response = staff_client.get(
        _url(model_name, "changelist"), {"is_active__exact": "0"}
    )

    # Assert
    assert _changelist_names(response) == {inactive.name}


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_deactivate_action_deactivates_the_selected_entries(
    staff_client, factory_class, model_name, field
):
    # Arrange
    first, second = factory_class(), factory_class()

    # Act
    response = staff_client.post(
        _url(model_name, "changelist"),
        {"action": "deactivate_selected", "_selected_action": [first.pk, second.pk]},
        follow=True,
    )

    # Assert
    first.refresh_from_db()
    second.refresh_from_db()
    assert (first.is_active, second.is_active) == (False, False)
    assert _message_level_and_count(response) == (messages.INFO, "2")


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_activate_action_activates_the_selected_entries(
    staff_client, factory_class, model_name, field
):
    # Arrange
    first = factory_class(is_active=False)
    second = factory_class(is_active=False)

    # Act
    response = staff_client.post(
        _url(model_name, "changelist"),
        {"action": "activate_selected", "_selected_action": [first.pk, second.pk]},
        follow=True,
    )

    # Assert
    first.refresh_from_db()
    second.refresh_from_db()
    assert (first.is_active, second.is_active) == (True, True)
    assert _message_level_and_count(response) == (messages.INFO, "2")


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_delete_of_a_held_entry_is_refused_and_names_the_attributes_row(
    staff_client, factory_class, model_name, field
):
    # Arrange
    entry = factory_class()
    attributes = LearnerHRAttributesFactory(**{field: entry})

    # Act
    response = staff_client.post(_url(model_name, "delete", entry.pk), {"post": "yes"})

    # Assert
    assert response.status_code == 200
    assert type(entry).objects.filter(pk=entry.pk).exists()
    assert str(attributes) in str(response.context["protected"])


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_delete_of_an_unused_entry_deletes_it(
    staff_client, factory_class, model_name, field
):
    # Arrange
    entry = factory_class()

    # Act
    staff_client.post(_url(model_name, "delete", entry.pk), {"post": "yes"})

    # Assert
    assert not type(entry).objects.filter(pk=entry.pk).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_add_form_with_a_case_variant_duplicate_creates_no_row(
    staff_client, factory_class, model_name, field
):
    # Arrange
    existing = factory_class(name="Finance")
    organisation = existing.organisation
    OrganisationFactory()

    # Act
    response = staff_client.post(
        _url(model_name, "add"),
        {"organisation": organisation.pk, "name": "FINANCE", "is_active": "on"},
    )

    # Assert
    assert response.status_code == 200
    assert type(existing).objects.count() == 1
    assert response.context["adminform"].form.has_error("name", code="duplicate_name")


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_change_page_keeps_the_organisation_of_an_existing_entry(
    staff_client, factory_class, model_name, field
):
    # Arrange
    entry = factory_class(name="Finance")
    original_organisation = entry.organisation
    LearnerHRAttributesFactory(**{field: entry})
    other_organisation = OrganisationFactory()

    # Act
    response = staff_client.post(
        _url(model_name, "change", entry.pk),
        {"organisation": other_organisation.pk, "name": "Finance", "is_active": "on"},
    )

    # Assert
    assert response.status_code == 302
    entry.refresh_from_db()
    assert entry.organisation == original_organisation


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_change_page_refuses_renaming_to_a_case_variant_duplicate(
    staff_client, factory_class, model_name, field
):
    # Arrange
    existing = factory_class(name="Finance")
    entry = factory_class(organisation=existing.organisation, name="Operations")

    # Act
    response = staff_client.post(
        _url(model_name, "change", entry.pk),
        {"name": "FINANCE", "is_active": "on"},
    )

    # Assert
    assert response.status_code == 200
    entry.refresh_from_db()
    assert entry.name == "Operations"
    assert response.context["adminform"].form.has_error("name", code="duplicate_name")


ORGANISATION_CHANGE_URL_NAME = "admin:freedom_ls_organisations_organisation_change"


@pytest.mark.django_db
def test_organisation_change_page_carries_no_hr_settings_inline(staff_client):
    # Arrange
    organisation = OrganisationFactory()

    # Act
    response = staff_client.get(
        reverse(ORGANISATION_CHANGE_URL_NAME, args=[organisation.pk])
    )

    # Assert
    assert OrganisationHRSettings not in {
        inline.formset.model for inline in response.context["inline_admin_formsets"]
    }


def _post_action(client, model_name: str, action: str, *entries) -> None:
    client.post(
        _url(model_name, "changelist"),
        {"action": action, "_selected_action": [entry.pk for entry in entries]},
    )


def _changed_entries() -> list[AuditLogEntry]:
    return list(AuditLogEntry.objects.filter(action="record.changed"))


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_deactivating_writes_an_entry_only_for_the_rows_it_changed(
    staff_client, factory_class, model_name, field
):
    active = factory_class(is_active=True)
    already_inactive = factory_class(is_active=False)

    _post_action(
        staff_client, model_name, "deactivate_selected", active, already_inactive
    )

    [entry] = _changed_entries()
    assert (entry.target_object_id, entry.details["fields"]) == (
        str(active.pk),
        [{"field": "is_active", "label": "Is active", "old": True, "new": False}],
    )


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_a_bulk_change_writes_a_summary_sharing_the_entries_run(
    staff_client, factory_class, model_name, field
):
    organisation = OrganisationFactory()
    first = factory_class(is_active=True, organisation=organisation)
    second = factory_class(is_active=True, organisation=organisation)

    _post_action(staff_client, model_name, "deactivate_selected", first, second)

    entries = _changed_entries()
    [summary] = AuditLogEntry.objects.filter(action="bulk_action.completed")
    assert (
        {entry.run_id for entry in entries},
        summary.details["counts"]["changed"],
        summary.organisation,
    ) == ({summary.run_id}, 2, organisation)


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_a_second_deactivation_of_the_same_rows_writes_nothing(
    staff_client, factory_class, model_name, field
):
    entry = factory_class(is_active=True)
    _post_action(staff_client, model_name, "deactivate_selected", entry)
    written = AuditLogEntry.objects.count()

    _post_action(staff_client, model_name, "deactivate_selected", entry)

    assert AuditLogEntry.objects.count() == written


@pytest.mark.django_db
@pytest.mark.parametrize(("factory_class", "model_name", "field"), CASES)
def test_activating_stores_old_and_new_for_is_active(
    staff_client, factory_class, model_name, field
):
    entry = factory_class(is_active=False)

    _post_action(staff_client, model_name, "activate_selected", entry)

    [written] = _changed_entries()
    [item] = written.details["fields"]
    assert (item["old"], item["new"]) == (False, True)
