import pytest

from django.contrib.admin.models import ADDITION, LogEntry
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.tests.admin_hooks_stubs import StubWidget

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.urls("freedom_ls.audit_log.tests.admin_hooks_stubs"),
]


@pytest.fixture
def admin_client(mock_site_context) -> Client:
    client = Client()
    client.force_login(UserFactory(superuser=True))
    return client


def _add_url() -> str:
    return reverse("stub_admin:freedom_ls_audit_log_stubwidget_add")


def _entries() -> list[AuditLogEntry]:
    return list(AuditLogEntry.objects.filter(action="record.created"))


def test_adding_a_row_writes_one_record_created_entry(admin_client):
    admin_client.post(_add_url(), {"name": "Sprocket", "colour": "red"})

    [entry] = _entries()
    widget = StubWidget.objects.get()
    assert (entry.target_object_id, entry.target_label) == (
        str(widget.pk),
        "Sprocket",
    )


def test_the_entry_names_the_admin_the_model_and_the_fields_set(admin_client):
    admin_client.post(_add_url(), {"name": "Sprocket", "colour": "red"})

    [entry] = _entries()
    assert entry.details == {
        "via": "django_admin",
        "model": "stub widget",
        "fields": [
            {"field": "name", "label": "Widget name"},
            {"field": "colour", "label": "Colour"},
        ],
    }


def test_the_entry_names_the_acting_user(admin_client):
    admin_client.post(_add_url(), {"name": "Sprocket"})

    [entry] = _entries()
    assert entry.actor is not None


def test_the_description_ends_in_the_django_admin(admin_client):
    admin_client.post(_add_url(), {"name": "Sprocket", "colour": "red"})

    [entry] = _entries()
    assert entry.description == "Widget name; Colour in the Django admin"


def test_djangos_own_log_entry_is_still_written(admin_client):
    admin_client.post(_add_url(), {"name": "Sprocket"})

    assert LogEntry.objects.filter(action_flag=ADDITION).count() == 1


def test_an_invalid_form_writes_nothing(admin_client):
    admin_client.post(_add_url(), {"name": ""})

    assert (_entries(), StubWidget.objects.count()) == ([], 0)
