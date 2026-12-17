"""An organisation renamed through its admin writes a `record.changed` entry."""

import pytest

from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.organisations.factories import OrganisationFactory


@pytest.mark.django_db
def test_renaming_an_organisation_writes_a_record_changed_entry(mock_site_context):
    organisation = OrganisationFactory(name="Acme")
    client = Client()
    client.force_login(UserFactory(superuser=True))
    url = reverse(
        "admin:freedom_ls_organisations_organisation_change", args=[organisation.pk]
    )
    # Apps that contribute inlines to the page each need their management form posted.
    management = {
        f"{inline.formset.prefix}-{name}": inline.formset.management_form[name].value()
        for inline in client.get(url).context["inline_admin_formsets"]
        for name in inline.formset.management_form.fields
    }

    client.post(url, {"name": "Acme Ltd", **management})

    [entry] = AuditLogEntry.objects.filter(action="record.changed")
    assert (entry.target_label, entry.organisation_id, entry.details["fields"]) == (
        "Acme Ltd",
        organisation.pk,
        [{"field": "name", "label": "Name", "old": "Acme", "new": "Acme Ltd"}],
    )
