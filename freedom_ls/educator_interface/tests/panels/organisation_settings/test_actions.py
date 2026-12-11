"""Saving the organisation's bio from the About panel."""

from __future__ import annotations

import lxml.html
import pytest

from django.test import Client

from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.educator_interface.tests.helpers import (
    _audit_log_document,
    _audit_log_rows,
    _interface_url,
    _post,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation


def _edit_url(organisation: Organisation) -> str:
    return _interface_url(
        organisation.slug, "organisation-settings/__actions/edit_about"
    )


def _entries(organisation: Organisation) -> list[AuditLogEntry]:
    return list(
        AuditLogEntry.unscoped.filter(
            organisation=organisation, action="organisation.changed"
        )
    )


@pytest.mark.django_db
def test_saving_the_bio_stores_it_and_answers_200_with_a_toast(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory(bio="Old bio")

    response = _post(staff_client, _edit_url(organisation), {"bio": "New bio"})

    organisation.refresh_from_db()
    assert response.status_code == 200
    assert "About saved" in response.content.decode()
    assert organisation.bio == "New bio"


@pytest.mark.django_db
def test_saving_the_bio_writes_one_entry_with_the_old_and_new_text(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory(bio="Old bio")

    _post(staff_client, _edit_url(organisation), {"bio": "New bio"})

    (entry,) = _entries(organisation)
    assert entry.target_label == organisation.name
    assert entry.details == {
        "fields": [{"field": "bio", "label": "Bio", "old": "Old bio", "new": "New bio"}]
    }


@pytest.mark.django_db
def test_the_entry_is_shown_on_the_organisation_audit_log(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory(bio="Old bio")
    _post(staff_client, _edit_url(organisation), {"bio": "New bio"})

    rows = _audit_log_rows(_audit_log_document(staff_client, organisation))

    assert any("Organisation settings changed" in " ".join(row) for row in rows)


@pytest.mark.django_db
def test_a_save_that_changes_nothing_writes_no_entry(staff_client: Client) -> None:
    organisation = OrganisationFactory(bio="Same bio")

    response = _post(staff_client, _edit_url(organisation), {"bio": "Same bio"})

    assert response.status_code == 200
    assert _entries(organisation) == []


@pytest.mark.django_db
def test_a_bio_over_500_characters_answers_422_with_the_error_and_keeps_the_bio(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory(bio="Old bio")

    response = _post(staff_client, _edit_url(organisation), {"bio": "x" * 501})

    organisation.refresh_from_db()
    document = lxml.html.fromstring(f"<div>{response.content.decode()}</div>")
    (error,) = document.cssselect(
        "form#organisation-about-form [role=alert]:not([hidden])"
    )
    assert response.status_code == 422
    assert "500 characters" in error.text_content()
    assert organisation.bio == "Old bio"
    assert _entries(organisation) == []


@pytest.mark.django_db
def test_a_500_character_bio_with_windows_line_breaks_saves_counted_as_single_characters(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory(bio="")
    bio = "\r\n".join(["x" * 99] * 5)

    response = _post(staff_client, _edit_url(organisation), {"bio": bio})

    organisation.refresh_from_db()
    assert response.status_code == 200
    assert organisation.bio == "\n".join(["x" * 99] * 5)


@pytest.mark.django_db
def test_a_posted_name_is_ignored(staff_client: Client) -> None:
    organisation = OrganisationFactory(name="Original name", bio="Old bio")

    _post(
        staff_client,
        _edit_url(organisation),
        {"bio": "New bio", "name": "Renamed"},
    )

    organisation.refresh_from_db()
    assert organisation.name == "Original name"
    assert organisation.bio == "New bio"
