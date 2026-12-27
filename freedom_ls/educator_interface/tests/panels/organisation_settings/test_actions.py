"""Saving the organisation's name, bio and logos from the organisation settings panels."""

from __future__ import annotations

import io
from collections.abc import Callable
from typing import TYPE_CHECKING, cast

import lxml.html
import pytest
from PIL import Image
from pytest_django import DjangoCaptureOnCommitCallbacks

from django.contrib import messages
from django.contrib.messages import get_messages
from django.contrib.sites.models import Site
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpResponse
from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.educator_interface.events import ORGANISATION_CHANGED
from freedom_ls.educator_interface.forms import LOGO_LABELS
from freedom_ls.educator_interface.panels.organisation_settings.actions import (
    LOGO_FALLBACKS,
)
from freedom_ls.educator_interface.tests.helpers import (
    _audit_log_document,
    _audit_log_rows,
    _interface_url,
    _lines_by_testid,
    _post,
    png_bytes,
)
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.forms import INVALID_IMAGE_MESSAGE
from freedom_ls.organisations.models import LOGO_FIELD_NAMES, Organisation
from freedom_ls.tests.factories import SiteFactory

if TYPE_CHECKING:
    from django.test.client import _MonkeyPatchedWSGIResponse


def _edit_url(organisation: Organisation) -> str:
    return _interface_url(
        organisation.slug, "organisation-settings/__actions/edit_about"
    )


def _toast_levels(response: _MonkeyPatchedWSGIResponse) -> list[int]:
    return [message.level for message in get_messages(response.wsgi_request)]


def _entries(organisation: Organisation) -> list[AuditLogEntry]:
    return list(
        AuditLogEntry.unscoped.filter(
            organisation=organisation, action="organisation.changed"
        )
    )


def _assert_form_swapped_in(
    response: HttpResponse, form_id: str, field: str, value: str
) -> None:
    """The response redraws the form holding `value`, over any earlier error."""
    document = lxml.html.fromstring(f"<div>{response.content.decode()}</div>")
    (form,) = document.cssselect(f"form#{form_id}")
    assert form.fields[field].strip() == value
    assert "HX-Reswap" not in response.headers


@pytest.mark.django_db
def test_saving_the_bio_stores_it_with_a_toast_and_one_audit_entry(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory(bio="Old bio")

    response = _post(staff_client, _edit_url(organisation), {"bio": "New bio"})

    organisation.refresh_from_db()
    assert response.status_code == 200
    assert _toast_levels(response) == [messages.SUCCESS]
    assert organisation.bio == "New bio"
    assert ORGANISATION_CHANGED not in response.headers.get("HX-Trigger", "")
    _assert_form_swapped_in(response, "organisation-about-form", "bio", "New bio")
    (entry,) = _entries(organisation)
    assert entry.target_label == organisation.name
    assert entry.details == {
        "fields": [{"field": "bio", "label": "Bio", "old": "Old bio", "new": "New bio"}]
    }
    (row,) = _audit_log_rows(_audit_log_document(staff_client, organisation))
    assert str(organisation.name) in " ".join(row)


@pytest.mark.django_db
def test_a_save_that_changes_nothing_writes_no_entry(
    mock_site_context: Site, staff_client: Client
) -> None:
    organisation = OrganisationFactory(bio="Same bio")

    response = _post(staff_client, _edit_url(organisation), {"bio": "Same bio"})

    assert response.status_code == 200
    assert _entries(organisation) == []


@pytest.mark.django_db
def test_a_bio_over_500_characters_answers_422_with_the_error_and_keeps_the_bio(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory(bio="Old bio")

    response = _post(staff_client, _edit_url(organisation), {"bio": "x" * 501})

    organisation.refresh_from_db()
    document = lxml.html.fromstring(f"<div>{response.content.decode()}</div>")
    assert response.status_code == 422
    assert document.cssselect("form#organisation-about-form [role=alert]:not([hidden])")
    assert response.context["form"].has_error("bio", code="max_length")
    assert organisation.bio == "Old bio"
    assert _entries(organisation) == []


@pytest.mark.django_db
def test_a_500_character_bio_with_windows_line_breaks_saves_counted_as_single_characters(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory(bio="")
    bio = "\r\n".join(["x" * 99] * 5)

    response = _post(staff_client, _edit_url(organisation), {"bio": bio})

    organisation.refresh_from_db()
    assert response.status_code == 200
    assert organisation.bio == "\n".join(["x" * 99] * 5)


@pytest.mark.django_db
def test_a_posted_name_is_ignored(
    mock_site_context: Site, staff_client: Client
) -> None:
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


LOGOS_PANEL = "organisation-settings/__tabs/profile/__panels/logos"


def _change_url(organisation: Organisation, field_name: str) -> str:
    return _interface_url(
        organisation.slug, f"{LOGOS_PANEL}/__actions/change_{field_name}"
    )


def _remove_url(organisation: Organisation, field_name: str) -> str:
    return _interface_url(
        organisation.slug, f"{LOGOS_PANEL}/__actions/remove_{field_name}"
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
        element.text_content().strip()
        for element in document.cssselect(f"[role=alert]#id_{field_name}_error")
    ]


def _logo_with_stored_file(
    organisation: Organisation, field_name: str, filename: str = "old.png"
) -> str:
    getattr(organisation, field_name).save(filename, ContentFile(png_bytes()))
    return str(getattr(_stored_organisation(organisation), field_name).name)


def _change_dialog_shows(
    client: Client, organisation: Organisation, field_name: str
) -> dict[str, object]:
    response = client.get(_change_url(organisation, field_name))
    document = lxml.html.fromstring(f"<div>{response.content.decode()}</div>")
    return {
        "status": response.status_code,
        "file input": bool(
            document.cssselect(f"[data-drop-zone] input[type=file][name={field_name}]")
        ),
        "requirements": bool(document.cssselect("[data-logo-requirements]")),
        "stored": response.context["example_is_stored"],
        "examples": [
            any(
                f"example-logos/{field_name}.png" in (img.get("src") or "")
                for img in example.cssselect("img")
            )
            for example in document.cssselect("[data-logo-example]")
        ],
    }


@pytest.mark.django_db
def test_each_change_dialog_lists_the_requirements_and_shows_the_example(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    shown = {
        field_name: _change_dialog_shows(staff_client, organisation, field_name)
        for field_name in LOGO_FIELD_NAMES
    }

    assert shown == {
        field_name: {
            "status": 200,
            "file input": True,
            "requirements": True,
            "stored": False,
            "examples": [True],
        }
        for field_name in LOGO_FIELD_NAMES
    }


@pytest.mark.django_db
def test_the_change_dialog_shows_the_stored_logo_when_there_is_one(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    _logo_with_stored_file(organisation, "logo")
    stored_url = _stored_organisation(organisation).logo.url

    response = staff_client.get(_change_url(organisation, "logo"))

    document = lxml.html.fromstring(f"<div>{response.content.decode()}</div>")
    (example,) = document.cssselect("[data-logo-example]")
    assert response.context["example_is_stored"] is True
    assert stored_url in [img.get("src") for img in example.cssselect("img")]


@pytest.mark.django_db
@pytest.mark.parametrize("field_name", LOGO_FIELD_NAMES)
def test_choosing_a_file_stores_it_in_that_logo_field_only_and_records_it(
    mock_site_context: Site, staff_client: Client, field_name: str
) -> None:
    organisation = OrganisationFactory()

    response = _post_files(
        staff_client, _change_url(organisation, field_name), {field_name: _png_upload()}
    )

    stored = _stored_organisation(organisation)
    assert response.status_code == 200
    assert _toast_levels(response) == [messages.SUCCESS]
    assert ORGANISATION_CHANGED in response["HX-Trigger"]
    assert "closeModal" in response["HX-Trigger"]
    assert bool(getattr(stored, field_name))
    assert [name for name in LOGO_FIELD_NAMES if getattr(stored, name)] == [field_name]
    (entry,) = _entries(organisation)
    assert entry.details == {
        "fields": [
            {"field": field_name, "label": LOGO_LABELS[field_name], "change": "set"}
        ]
    }
    # The entry holds neither the file nor its name.
    assert "mark.png" not in str(entry.details)


@pytest.mark.django_db
@pytest.mark.parametrize("field_name", LOGO_FIELD_NAMES)
def test_replacing_a_logo_with_another_extension_deletes_the_old_object(
    mock_site_context: Site,
    staff_client: Client,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    field_name: str,
) -> None:
    organisation = OrganisationFactory()
    old_name = _logo_with_stored_file(organisation, field_name)
    storage = getattr(organisation, field_name).storage

    with django_capture_on_commit_callbacks(execute=True):
        _post_files(
            staff_client,
            _change_url(organisation, field_name),
            {field_name: SimpleUploadedFile("new.jpg", _jpeg(), "image/jpeg")},
        )

    new_name = getattr(_stored_organisation(organisation), field_name).name
    assert new_name.endswith(".jpg")
    assert storage.exists(new_name)
    assert not storage.exists(old_name)


@pytest.mark.django_db
@pytest.mark.parametrize("field_name", LOGO_FIELD_NAMES)
def test_a_text_file_answers_422_inside_the_dialog_and_saves_nothing(
    mock_site_context: Site, staff_client: Client, field_name: str
) -> None:
    organisation = OrganisationFactory()

    response = _post_files(
        staff_client,
        _change_url(organisation, field_name),
        {field_name: SimpleUploadedFile("notes.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 422
    assert _field_errors(response, field_name) == [INVALID_IMAGE_MESSAGE]
    assert not getattr(_stored_organisation(organisation), field_name)
    assert _entries(organisation) == []


@pytest.mark.django_db
def test_saving_with_no_file_asks_for_one(
    mock_site_context: Site, staff_client: Client
) -> None:
    organisation = OrganisationFactory()

    response = _post_files(staff_client, _change_url(organisation, "logo"), {})

    assert response.status_code == 422
    assert response.context["form"].has_error("logo", code="required")
    assert len(_field_errors(response, "logo")) == 1


@pytest.mark.django_db
def test_saving_with_no_file_over_a_stored_logo_asks_for_one_and_records_nothing(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    old_name = _logo_with_stored_file(organisation, "logo")

    response = _post_files(staff_client, _change_url(organisation, "logo"), {})

    assert response.status_code == 422
    form = response.context["form"]
    assert form.errors["logo"] == [form.fields["logo"].error_messages["required"]]
    assert len(_field_errors(response, "logo")) == 1
    assert _stored_organisation(organisation).logo.name == old_name
    assert _entries(organisation) == []


@pytest.mark.django_db
def test_the_remove_confirm_names_the_logo(
    mock_site_context: Site, staff_client: Client
) -> None:
    field_name = "logo"
    organisation = OrganisationFactory()
    _logo_with_stored_file(organisation, field_name)

    response = staff_client.get(_remove_url(organisation, field_name))

    assert response.status_code == 200
    document = lxml.html.fromstring(f"<div>{response.content.decode()}</div>")
    title = document.get_element_by_id("app-modal-title").text_content()
    assert LOGO_LABELS[field_name].lower() in title.lower()
    assert _lines_by_testid(response)["logo-fallback"] == [LOGO_FALLBACKS[field_name]]


@pytest.mark.django_db
@pytest.mark.parametrize("field_name", LOGO_FIELD_NAMES)
def test_confirming_remove_clears_the_logo_deletes_its_object_and_records_it(
    mock_site_context: Site,
    staff_client: Client,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    field_name: str,
) -> None:
    organisation = OrganisationFactory()
    old_name = _logo_with_stored_file(organisation, field_name)
    storage = getattr(organisation, field_name).storage

    with django_capture_on_commit_callbacks(execute=True):
        response = _post(staff_client, _remove_url(organisation, field_name), {})

    assert response.status_code == 200
    assert "closeModal" in response["HX-Trigger"]
    assert ORGANISATION_CHANGED in response["HX-Trigger"]
    assert not getattr(_stored_organisation(organisation), field_name)
    assert not storage.exists(old_name)
    (entry,) = _entries(organisation)
    assert entry.details["fields"][0]["change"] == "cleared"


@pytest.mark.django_db
@pytest.mark.parametrize("action", ["change", "remove"])
def test_a_failed_audit_write_keeps_the_stored_logo_and_its_object(
    mock_site_context: Site,
    staff_client: Client,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    monkeypatch: pytest.MonkeyPatch,
    action: str,
) -> None:
    organisation = OrganisationFactory()
    old_name = _logo_with_stored_file(organisation, "logo")
    storage = organisation.logo.storage

    def failing_record_entry(**kwargs: object) -> None:
        raise RuntimeError

    monkeypatch.setattr(
        "freedom_ls.educator_interface.panels.organisation_settings.actions.record_entry",
        failing_record_entry,
    )
    staff_client.raise_request_exception = False
    with django_capture_on_commit_callbacks(execute=True):
        if action == "change":
            _post_files(
                staff_client,
                _change_url(organisation, "logo"),
                {"logo": SimpleUploadedFile("new.jpg", _jpeg(), "image/jpeg")},
            )
        else:
            _post(staff_client, _remove_url(organisation, "logo"), {})

    assert _stored_organisation(organisation).logo.name == old_name
    assert storage.exists(old_name)


@pytest.mark.django_db
def test_remove_is_not_offered_for_an_empty_logo(
    mock_site_context: Site, staff_client: Client
) -> None:
    organisation = OrganisationFactory()

    page = staff_client.get(
        _interface_url(organisation.slug, LOGOS_PANEL)
    ).content.decode()

    assert "remove_logo" not in page


@pytest.mark.django_db
@pytest.mark.parametrize("persona", ["cohort_admin", "other_organisation_admin"])
def test_change_and_remove_refuse_anyone_without_the_organisations_settings(
    mock_site_context: Site,
    logged_in_client: Callable[..., Client],
    persona: str,
) -> None:
    organisation = OrganisationFactory()
    _logo_with_stored_file(organisation, "logo")
    target = (
        CohortFactory(organisation=organisation)
        if persona == "cohort_admin"
        else OrganisationFactory()
    )
    role = "cohort_admin" if persona == "cohort_admin" else "organisation_admin"
    user = UserFactory(staff=True)
    assign_role(UserFactory(superuser=True), user, role, target)
    client = logged_in_client(user)

    assert client.get(_change_url(organisation, "logo")).status_code == 404
    assert _post(client, _remove_url(organisation, "logo"), {}).status_code == 404
    assert _stored_organisation(organisation).logo


@pytest.mark.django_db
def test_the_change_dialog_opened_without_javascript_closes_back_to_the_page(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    page = _interface_url(organisation.slug, "organisation-settings/__tabs/profile")
    field_name = LOGO_FIELD_NAMES[0]

    response = staff_client.get(f"{_change_url(organisation, field_name)}?next={page}")

    document = lxml.html.fromstring(response.content.decode())
    (dialog,) = document.cssselect("#app-modal[open][data-server-open]")
    (form,) = dialog.cssselect("form[method='post'][action]")
    assert [i.get("value") for i in form.cssselect("input[name='next']")] == [page]
    links = dialog.cssselect("a[href]")
    assert len(links) == 2
    assert {link.get("href") for link in links} == {page}


def _name_url(organisation: Organisation) -> str:
    return _interface_url(
        organisation.slug, "organisation-settings/__actions/edit_name"
    )


def _rename_entries(organisation: Organisation) -> list[AuditLogEntry]:
    return list(
        AuditLogEntry.unscoped.filter(
            organisation=organisation, action="organisation.renamed"
        )
    )


@pytest.mark.django_db
def test_renaming_changes_the_name_keeps_the_slug_and_writes_one_entry(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory(name="Old name")
    slug = organisation.slug

    response = _post(staff_client, _name_url(organisation), {"name": "New name"})

    organisation.refresh_from_db()
    assert response.status_code == 200
    assert _toast_levels(response) == [messages.SUCCESS]
    assert ORGANISATION_CHANGED in response.headers.get("HX-Trigger", "")
    assert (organisation.name, organisation.slug) == ("New name", slug)
    _assert_form_swapped_in(response, "organisation-name-form", "name", "New name")
    (entry,) = _rename_entries(organisation)
    assert entry.details == {"old": "Old name", "new": "New name"}
    assert entry.target_label == "New name"
    assert entry.organisation == organisation


@pytest.mark.django_db
def test_saving_the_same_name_writes_no_entry(
    mock_site_context: Site, staff_client: Client
) -> None:
    organisation = OrganisationFactory(name="Same name")

    response = _post(staff_client, _name_url(organisation), {"name": "Same name"})

    assert response.status_code == 200
    assert _rename_entries(organisation) == []


@pytest.mark.django_db
def test_a_name_another_organisation_holds_answers_422_with_a_field_error(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    OrganisationFactory(name="Taken")
    organisation = OrganisationFactory(name="Mine")

    response = _post(staff_client, _name_url(organisation), {"name": "Taken"})

    organisation.refresh_from_db()
    assert response.status_code == 422
    assert response.context["form"].has_error("name", code="unique")
    assert organisation.name == "Mine"
    assert _rename_entries(organisation) == []


@pytest.mark.django_db
def test_a_name_held_on_another_site_saves(
    mock_site_context: Site, staff_client: Client
) -> None:
    OrganisationFactory(name="Elsewhere", site=SiteFactory())
    organisation = OrganisationFactory(name="Mine")

    response = _post(staff_client, _name_url(organisation), {"name": "Elsewhere"})

    organisation.refresh_from_db()
    assert response.status_code == 200
    assert organisation.name == "Elsewhere"


@pytest.mark.django_db
@pytest.mark.parametrize("persona", ["cohort_admin", "other_organisation_admin"])
def test_the_name_panel_and_action_refuse_anyone_without_the_organisations_settings(
    mock_site_context: Site,
    logged_in_client: Callable[..., Client],
    persona: str,
) -> None:
    organisation = OrganisationFactory(name="Mine")
    target = (
        CohortFactory(organisation=organisation)
        if persona == "cohort_admin"
        else OrganisationFactory()
    )
    role = "cohort_admin" if persona == "cohort_admin" else "organisation_admin"
    user = UserFactory(staff=True)
    assign_role(UserFactory(superuser=True), user, role, target)
    client = logged_in_client(user)

    page = client.get(_interface_url(organisation.slug, "organisation-settings"))
    response = _post(client, _name_url(organisation), {"name": "Hijacked"})

    organisation.refresh_from_db()
    assert page.status_code == 404
    assert response.status_code == 404
    assert organisation.name == "Mine"
