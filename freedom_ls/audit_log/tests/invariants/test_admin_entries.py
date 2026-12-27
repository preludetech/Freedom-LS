"""Admin actions in the apps below write the audit entries they should."""

from __future__ import annotations

import secrets

import pytest

from django.contrib.sites.models import Site
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import EmailAddressFactory, UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.webhooks.factories import WebhookEndpointFactory
from freedom_ls.webhooks.models import WebhookEndpoint


@pytest.mark.django_db
def test_an_email_address_edit_takes_the_users_site_and_stores_no_address(
    staff_client, mock_site_context
):
    address = EmailAddressFactory(
        verified=False, user__first_name="Ann", user__last_name="Lee"
    )

    staff_client.post(
        reverse("admin:account_emailaddress_change", args=[address.pk]),
        {"user": address.user.pk, "email": address.email, "verified": "on"},
    )

    [entry] = AuditLogEntry.objects.filter(action="record.changed")
    email = str(address.email)
    assert (
        entry.site_id,
        email in str(entry.details),
        email in entry.target_label,
    ) == (address.user.site_id, False, False)


_NO_CONSENT_ROWS = {
    "legal_consents-TOTAL_FORMS": "0",
    "legal_consents-INITIAL_FORMS": "0",
}


@pytest.mark.django_db
def test_a_user_admin_is_staff_flip_stores_old_and_new_under_the_display_name(
    mock_site_context,
    staff_client,
):
    """The entry's `target_label` is the display name: it used to be the email."""
    user = UserFactory(staff=False, first_name="Ann", last_name="Lee")
    url = reverse("admin:freedom_ls_accounts_user_change", args=[user.pk])

    staff_client.post(
        url,
        {
            "email": user.email,
            "first_name": "Ann",
            "last_name": "Lee",
            "is_staff": "on",
            "is_active": "on",
            **_NO_CONSENT_ROWS,
        },
    )

    entry = AuditLogEntry.objects.get(action="record.changed")
    (change,) = entry.details["fields"]
    assert (change["field"], change["old"], change["new"]) == ("is_staff", False, True)
    assert entry.target_label == "Ann Lee"


@pytest.mark.django_db
def test_a_user_admin_name_change_stores_the_field_name_only(
    mock_site_context, staff_client
):
    user = UserFactory(staff=False, first_name="Ann")
    url = reverse("admin:freedom_ls_accounts_user_change", args=[user.pk])

    staff_client.post(
        url,
        {
            "email": user.email,
            "first_name": "Bea",
            "is_active": "on",
            **_NO_CONSENT_ROWS,
        },
    )

    entry = AuditLogEntry.objects.get(action="record.changed")
    (change,) = entry.details["fields"]
    assert change["field"] == "first_name"
    assert not {"old", "new"} & set(change)


@pytest.mark.django_db
def test_a_password_change_saves_it_and_logs_the_field_with_no_value(
    mock_site_context, staff_client
):
    user = UserFactory(staff=False)
    new_password = secrets.token_urlsafe(16)

    staff_client.post(
        reverse("admin:freedom_ls_accounts_user_password_change", args=[user.pk]),
        {
            "usable_password": "true",  # pragma: allowlist secret
            "password1": new_password,
            "password2": new_password,
        },
    )

    user.refresh_from_db()
    entry = AuditLogEntry.objects.get(action="record.changed")
    assert user.check_password(new_password)
    assert entry.details["fields"] == [{"field": "password", "label": "Password"}]


def _post_make_verified(client: Client, *addresses) -> None:
    client.post(
        reverse("admin:account_emailaddress_changelist"),
        {
            "action": "make_verified",
            "_selected_action": [str(address.pk) for address in addresses],
        },
    )


@pytest.mark.django_db
def test_make_verified_writes_an_entry_only_for_the_addresses_it_changed(
    mock_site_context,
    staff_client,
):
    unverified = EmailAddressFactory(verified=False)
    verified = EmailAddressFactory(verified=True)

    _post_make_verified(staff_client, unverified, verified)

    [entry] = AuditLogEntry.objects.filter(action="record.changed")
    [summary] = AuditLogEntry.objects.filter(action="bulk_action.completed")
    assert (entry.target_object_id, entry.run_id, entry.details["fields"]) == (
        str(unverified.pk),
        summary.run_id,
        [{"field": "verified", "label": "Verified", "old": False, "new": True}],
    )
    assert summary.details["counts"]["changed"] == 1


@pytest.mark.django_db
def test_a_second_make_verified_on_the_same_addresses_writes_nothing(
    mock_site_context, staff_client
):
    address = EmailAddressFactory(verified=False)
    _post_make_verified(staff_client, address)
    written = AuditLogEntry.objects.count()

    _post_make_verified(staff_client, address)

    assert AuditLogEntry.objects.count() == written


@pytest.mark.django_db
def test_disabling_a_users_password_writes_an_entry_naming_the_field(
    mock_site_context, staff_client
):
    user = UserFactory()

    staff_client.post(
        reverse("admin:freedom_ls_accounts_user_password_change", args=[user.pk]),
        {
            "usable_password": "false",  # pragma: allowlist secret
            "unset-password": "1",
        },
    )

    user.refresh_from_db()
    [entry] = AuditLogEntry.objects.filter(action="record.changed")
    assert (
        user.has_usable_password(),
        [field["field"] for field in entry.details["fields"]],
    ) == (False, ["password"])


def _post_endpoint_action(
    client: Client, action: str, *endpoints: WebhookEndpoint
) -> None:
    client.post(
        reverse("admin:freedom_ls_webhooks_webhookendpoint_changelist"),
        {"action": action, "_selected_action": [str(e.pk) for e in endpoints]},
    )


@pytest.mark.django_db
def test_enabling_an_endpoint_logs_the_changed_fields_without_their_values(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    endpoint = WebhookEndpointFactory(
        is_active=False,
        disabled_at=timezone.now(),
        failure_count=5,
    )

    _post_endpoint_action(staff_client, "enable_endpoints", endpoint)

    [entry] = AuditLogEntry.objects.filter(action="record.changed")
    assert entry.details["fields"] == [
        {"field": "is_active", "label": "Is active"},
        {"field": "disabled_at", "label": "Disabled at"},
        {"field": "failure_count", "label": "Failure count"},
    ]


@pytest.mark.django_db
class TestEndpointBulkActionAudit:
    def test_only_the_endpoints_the_action_changed_get_an_entry(
        self, mock_site_context: Site, staff_client: Client
    ) -> None:
        changed = WebhookEndpointFactory(is_active=False, failure_count=0)
        unchanged = WebhookEndpointFactory(
            is_active=True, disabled_at=None, failure_count=0
        )

        _post_endpoint_action(staff_client, "enable_endpoints", changed, unchanged)

        [entry] = AuditLogEntry.objects.filter(action="record.changed")
        [summary] = AuditLogEntry.objects.filter(action="bulk_action.completed")
        assert (entry.target_object_id, entry.run_id, summary.run_id) == (
            str(changed.pk),
            summary.run_id,
            entry.run_id,
        )
        assert summary.details["counts"]["changed"] == 1

    def test_a_second_run_on_the_same_endpoints_writes_nothing(
        self, mock_site_context: Site, staff_client: Client
    ) -> None:
        endpoint = WebhookEndpointFactory(is_active=True, failure_count=3)
        _post_endpoint_action(staff_client, "disable_endpoints", endpoint)
        written = AuditLogEntry.objects.count()

        _post_endpoint_action(staff_client, "disable_endpoints", endpoint)

        assert AuditLogEntry.objects.count() == written


@pytest.mark.django_db
def test_the_entry_names_the_site_and_actor_and_has_no_organisation(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    """An export's entry: the filters and whether a search was used, never the
    search text."""
    user = UserFactory(staff=True, email="sprocket@example.com")

    staff_client.get(
        reverse("admin:freedom_ls_accounts_user_export"),
        {"is_staff__exact": "1", "q": "sprocket"},
    )

    entry = AuditLogEntry.objects.get(action="record.exported")
    assert (entry.target_label, entry.organisation) == (entry.site.name, None)
    assert entry.actor is not None
    assert entry.details == {
        "via": "django_admin",
        "model": str(user._meta.verbose_name),
        "count": 1,
        "filters": {"is_staff__exact": "1"},
        "filter_labels": [{"label": "Is staff", "value": "Yes"}],
        "search": True,
    }
    assert "sprocket" not in str([entry.target_label, entry.description])
