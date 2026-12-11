"""Saving the organisation's bio and logos from the organisation settings panels."""

from __future__ import annotations

import io
from typing import TYPE_CHECKING, cast

import lxml.html
import pytest
from panel_framework.actions import CHOOSE_AGAIN_MESSAGE
from PIL import Image

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpResponse
from django.test import Client

from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.educator_interface.events import ORGANISATION_CHANGED
from freedom_ls.educator_interface.tests.helpers import (
    _audit_log_document,
    _audit_log_rows,
    _interface_url,
    _post,
    png_bytes,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.forms import INVALID_IMAGE_MESSAGE
from freedom_ls.organisations.models import LOGO_FIELD_NAMES, Organisation

if TYPE_CHECKING:
    from django.test.client import _MonkeyPatchedWSGIResponse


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
def test_saving_the_bio_fires_no_organisation_changed_event(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory(bio="Old bio")

    response = _post(staff_client, _edit_url(organisation), {"bio": "New bio"})

    assert ORGANISATION_CHANGED not in response.headers.get("HX-Trigger", "")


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


def _jpeg() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (64, 32)).save(buffer, format="JPEG")
    return buffer.getvalue()


def _logos_url(organisation: Organisation) -> str:
    return _interface_url(
        organisation.slug, "organisation-settings/__actions/edit_logos"
    )


def _png_upload(name: str = "mark.png") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, png_bytes(), content_type="image/png")


def _post_files(
    client: Client, url: str, data: dict[str, object]
) -> _MonkeyPatchedWSGIResponse:
    return client.post(url, data, HTTP_HX_REQUEST="true")


def _stored_organisation(organisation: Organisation) -> Organisation:
    return cast(Organisation, Organisation.objects.get(pk=organisation.pk))


def _field_errors(response: HttpResponse, field_name: str) -> list[str]:
    document = lxml.html.fromstring(f"<div>{response.content.decode()}</div>")
    return [
        element.text_content()
        for element in document.cssselect(
            f"form#organisation-logos-form [role=alert]#id_{field_name}_error"
        )
    ]


def _logo_with_stored_file(
    organisation: Organisation, field_name: str, filename: str = "old.png"
) -> str:
    getattr(organisation, field_name).save(filename, ContentFile(png_bytes()))
    return str(getattr(_stored_organisation(organisation), field_name).name)


@pytest.mark.django_db
@pytest.mark.parametrize("field_name", LOGO_FIELD_NAMES)
def test_choosing_a_file_stores_it_in_that_logo_field_only(
    staff_client: Client, field_name: str
) -> None:
    organisation = OrganisationFactory()

    response = _post_files(
        staff_client, _logos_url(organisation), {field_name: _png_upload()}
    )

    stored = _stored_organisation(organisation)
    assert response.status_code == 200
    assert "Logos saved" in response.content.decode()
    assert ORGANISATION_CHANGED in response["HX-Trigger"]
    assert bool(getattr(stored, field_name))
    assert [name for name in LOGO_FIELD_NAMES if getattr(stored, name)] == [field_name]


@pytest.mark.django_db
@pytest.mark.parametrize("field_name", LOGO_FIELD_NAMES)
def test_replacing_a_logo_with_another_extension_deletes_the_old_object(
    staff_client: Client, field_name: str
) -> None:
    organisation = OrganisationFactory()
    old_name = _logo_with_stored_file(organisation, field_name)
    storage = getattr(organisation, field_name).storage

    _post_files(
        staff_client,
        _logos_url(organisation),
        {field_name: SimpleUploadedFile("new.jpg", _jpeg(), "image/jpeg")},
    )

    new_name = getattr(_stored_organisation(organisation), field_name).name
    assert new_name.endswith(".jpg")
    assert storage.exists(new_name)
    assert not storage.exists(old_name)


@pytest.mark.django_db
@pytest.mark.parametrize("field_name", LOGO_FIELD_NAMES)
def test_ticking_remove_clears_the_logo_and_deletes_its_object(
    staff_client: Client, field_name: str
) -> None:
    organisation = OrganisationFactory()
    old_name = _logo_with_stored_file(organisation, field_name)
    storage = getattr(organisation, field_name).storage

    response = _post_files(
        staff_client, _logos_url(organisation), {f"{field_name}-clear": "on"}
    )

    assert response.status_code == 200
    assert not getattr(_stored_organisation(organisation), field_name)
    assert not storage.exists(old_name)


@pytest.mark.django_db
@pytest.mark.parametrize("field_name", LOGO_FIELD_NAMES)
def test_a_text_file_answers_422_beside_its_field_and_asks_for_the_others_again(
    staff_client: Client, field_name: str
) -> None:
    organisation = OrganisationFactory()
    others = [name for name in LOGO_FIELD_NAMES if name != field_name]
    data: dict[str, object] = {
        field_name: SimpleUploadedFile("notes.txt", b"hello", "text/plain"),
        **{name: _png_upload() for name in others},
    }

    response = _post_files(staff_client, _logos_url(organisation), data)

    stored = _stored_organisation(organisation)
    assert response.status_code == 422
    assert _field_errors(response, field_name) == [INVALID_IMAGE_MESSAGE]
    for name in others:
        assert _field_errors(response, name) == [CHOOSE_AGAIN_MESSAGE]
    assert not any(getattr(stored, name) for name in LOGO_FIELD_NAMES)
    assert _entries(organisation) == []


@pytest.mark.django_db
def test_a_save_writes_one_entry_naming_each_set_and_cleared_logo_and_no_file_bytes(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    _logo_with_stored_file(organisation, "profile_logo")

    _post_files(
        staff_client,
        _logos_url(organisation),
        {"logo": _png_upload(), "profile_logo-clear": "on"},
    )

    (entry,) = _entries(organisation)
    assert entry.details == {
        "fields": [
            {"field": "logo", "label": "Logo for light backgrounds", "change": "set"},
            {"field": "profile_logo", "label": "Profile logo", "change": "cleared"},
        ]
    }
    assert "mark.png" not in str(entry.details)


@pytest.mark.django_db
def test_a_save_that_changes_no_logo_writes_no_entry(staff_client: Client) -> None:
    organisation = OrganisationFactory()

    response = _post_files(staff_client, _logos_url(organisation), {})

    assert response.status_code == 200
    assert _entries(organisation) == []
