"""Admin tests — `LegalConsent` is fully read-only, yet a user force delete carries it."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from urllib.parse import urljoin

import pytest
from lxml import html

from django.contrib import admin
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, RequestFactory
from django.urls import reverse

from freedom_ls.accounts.admin import UserAdmin
from freedom_ls.accounts.factories import (
    EmailAddressFactory,
    LegalConsentFactory,
    UserFactory,
)
from freedom_ls.accounts.models import LegalConsent, User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.base.csv_safety import UTF8_BOM
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.site_context import site_context


@pytest.fixture
def staff_client(mock_site_context, db):
    user = UserFactory(superuser=True)
    client = Client()
    client.force_login(user)
    return client


@pytest.mark.django_db
def test_legal_consent_admin_add_returns_403(staff_client):
    response = staff_client.get(reverse("admin:freedom_ls_accounts_legalconsent_add"))
    assert response.status_code == 403


@pytest.mark.django_db
def test_legal_consent_admin_change_does_not_persist_modification(
    staff_client, mock_site_context
):
    user = UserFactory()
    consent = LegalConsentFactory(user=user, git_hash="abc123")
    url = reverse("admin:freedom_ls_accounts_legalconsent_change", args=[consent.pk])

    response = staff_client.post(
        url,
        {
            "user": str(user.pk),
            "document_type": "privacy",
            "document_version": "9.9",
            "git_hash": "TAMPERED",
            "consent_method": "signup_checkbox",
        },
    )

    consent.refresh_from_db()
    assert consent.document_version == "1.0"
    assert consent.git_hash == "abc123"
    # 200 (re-render) or 403 (denied) is acceptable; 302 (saved + redirect)
    # is NOT.
    assert response.status_code != 302


@pytest.mark.django_db
def test_legal_consent_admin_delete_keeps_row(staff_client, mock_site_context):
    user = UserFactory()
    consent = LegalConsentFactory(user=user, git_hash="abc123")

    url = reverse("admin:freedom_ls_accounts_legalconsent_delete", args=[consent.pk])
    response = staff_client.post(url, {"post": "yes"})

    assert LegalConsent.objects.filter(pk=consent.pk).exists()
    assert response.status_code == 403


@pytest.mark.django_db
def test_user_admin_stock_delete_url_answers_403_for_a_superuser(
    staff_client: Client,
) -> None:
    user = UserFactory()
    url = reverse("admin:freedom_ls_accounts_user_delete", args=[user.pk])

    response = staff_client.post(url, {"post": "yes"})

    assert response.status_code == 403
    assert User.objects.filter(pk=user.pk).exists()


@pytest.mark.django_db
def test_user_changelist_has_no_delete_selected_action(staff_client: Client) -> None:
    UserFactory()

    response = staff_client.get(reverse("admin:freedom_ls_accounts_user_changelist"))

    choices = response.context["action_form"].fields["action"].choices
    assert "delete_selected" not in dict(choices)


@pytest.mark.django_db
def test_user_change_form_context_refuses_delete(staff_client: Client) -> None:
    user = UserFactory()

    response = staff_client.get(
        reverse("admin:freedom_ls_accounts_user_change", args=[user.pk])
    )

    assert response.context["has_delete_permission"] is False


@pytest.mark.django_db
def test_user_changelist_offers_the_export_action_and_button(staff_client):
    response = staff_client.get(reverse("admin:freedom_ls_accounts_user_changelist"))

    assert b"export_admin_action" in response.content
    assert reverse("admin:freedom_ls_accounts_user_export").encode() in response.content


@pytest.mark.django_db
def test_user_export_honours_the_changelist_filter(staff_client):
    plain = UserFactory(staff=False)

    response = staff_client.get(
        reverse("admin:freedom_ls_accounts_user_export") + "?is_staff__exact=1"
    )

    assert response["Content-Type"].startswith("text/csv")
    body = response.content.decode("utf-8-sig")
    assert plain.email not in body
    assert len(body.strip().splitlines()) == 2


@pytest.mark.django_db
def test_user_export_is_a_formula_safe_csv_for_staff_with_view_permission(
    mock_site_context,
):
    staff = UserFactory(staff=True)
    staff.user_permissions.add(Permission.objects.get(codename="view_user"))
    UserFactory(first_name="=1+1")
    client = Client()
    client.force_login(staff)

    response = client.get(reverse("admin:freedom_ls_accounts_user_export"))

    assert response.status_code == 200
    assert response["Content-Disposition"].startswith("attachment")
    body = response.content.decode("utf-8")
    assert body.startswith(UTF8_BOM)
    assert "'=1+1" in body


@pytest.mark.django_db
def test_user_export_returns_403_without_any_accounts_permission(mock_site_context):
    user = UserFactory(staff=True)
    client = Client()
    client.force_login(user)

    response = client.get(reverse("admin:freedom_ls_accounts_user_export"))

    assert response.status_code == 403


@pytest.mark.django_db
def test_user_export_omits_users_on_another_site(staff_client, site):
    other_site = SiteFactory()
    with site_context(other_site):
        other = UserFactory()

    response = staff_client.get(reverse("admin:freedom_ls_accounts_user_export"))

    assert other.email not in response.content.decode("utf-8-sig")


@pytest.fixture
def other_site_email_address(db):
    with site_context(SiteFactory()):
        return EmailAddressFactory(verified=False)


@pytest.mark.django_db
def test_email_address_changelist_omits_addresses_on_another_site(
    staff_client, other_site_email_address
):
    own = EmailAddressFactory()

    response = staff_client.get(reverse("admin:account_emailaddress_changelist"))

    content = response.content.decode()
    assert own.email in content
    assert other_site_email_address.email not in content


@pytest.mark.django_db
def test_email_address_change_view_hides_an_address_on_another_site(
    staff_client, other_site_email_address
):
    response = staff_client.get(
        reverse("admin:account_emailaddress_change", args=[other_site_email_address.pk])
    )

    assert response.status_code == 302
    assert response.url == reverse("admin:index")


@pytest.mark.django_db
def test_email_address_verify_action_skips_an_address_on_another_site(
    staff_client, other_site_email_address
):
    staff_client.post(
        reverse("admin:account_emailaddress_changelist"),
        {
            "action": "make_verified",
            "_selected_action": [other_site_email_address.pk],
        },
    )

    other_site_email_address.refresh_from_db()
    assert other_site_email_address.verified is False


@pytest.mark.django_db
def test_user_admin_change_form_post_leaves_the_stored_picture_unchanged(staff_client):
    user = UserFactory(with_profile_picture=True)
    stored_name = user.profile_picture.name
    url = reverse("admin:freedom_ls_accounts_user_change", args=[user.pk])

    staff_client.post(
        url,
        {
            "email": user.email,
            "first_name": "Changed",
            "last_name": "",
            "is_active": "on",
            "profile_picture": SimpleUploadedFile(
                "evil.png", b"not an image", content_type="image/png"
            ),
        },
    )

    user = User._base_manager.get(pk=user.pk)
    assert user.profile_picture.name == stored_name


@pytest.mark.django_db
def test_user_changelist_sorts_on_last_active(staff_client: Client) -> None:
    older = UserFactory(last_active=datetime(2020, 1, 1, tzinfo=UTC))
    newer = UserFactory(last_active=datetime(2025, 1, 1, tzinfo=UTC))
    column = UserAdmin.list_display.index("last_active")

    response = staff_client.get(
        reverse("admin:freedom_ls_accounts_user_changelist"), {"o": f"-{column + 1}"}
    )

    ordered = [u.pk for u in response.context["cl"].result_list]
    assert ordered.index(newer.pk) < ordered.index(older.pk)


@pytest.mark.django_db
def test_user_change_form_post_leaves_last_active_unchanged(
    staff_client: Client,
) -> None:
    stamp = datetime(2020, 1, 1, tzinfo=UTC)
    user = UserFactory(last_active=stamp)
    url = reverse("admin:freedom_ls_accounts_user_change", args=[user.pk])

    staff_client.post(
        url,
        {
            "email": user.email,
            "first_name": "",
            "last_name": "",
            "is_active": "on",
            "last_active": "2030-01-01 00:00:00",
        },
    )

    user = User._base_manager.get(pk=user.pk)
    assert user.last_active == stamp


@pytest.mark.django_db
def test_user_change_page_links_to_the_password_change_form(staff_client):
    user = UserFactory()
    change_url = reverse("admin:freedom_ls_accounts_user_change", args=[user.pk])
    password_url = reverse(
        "admin:freedom_ls_accounts_user_password_change", args=[user.pk]
    )

    response = staff_client.get(change_url)

    (href,) = html.fromstring(response.content).xpath(
        "//div[contains(concat(' ', normalize-space(@class), ' '), ' field-password ')]"
        "//a/@href"
    )
    assert urljoin(change_url, href) == password_url


@pytest.mark.django_db
def test_user_password_change_form_refuses_mismatched_passwords(staff_client):
    user = UserFactory()
    old_hash = user.password
    new_password = secrets.token_urlsafe(16)

    response = staff_client.post(
        reverse("admin:freedom_ls_accounts_user_password_change", args=[user.pk]),
        {"password1": new_password, "password2": new_password + "x"},
    )

    assert response.status_code == 200
    assert "password2" in response.context["form"].errors
    user.refresh_from_db()
    assert user.password == old_hash


@pytest.mark.django_db
def test_user_password_change_form_saves_matching_passwords(staff_client):
    user = UserFactory()
    new_password = secrets.token_urlsafe(16)

    staff_client.post(
        reverse("admin:freedom_ls_accounts_user_password_change", args=[user.pk]),
        {"password1": new_password, "password2": new_password},
    )

    user.refresh_from_db()
    assert user.check_password(new_password)


@pytest.mark.django_db
def test_user_changelist_refuses_a_password_lookup(staff_client: Client) -> None:
    response = staff_client.get(
        reverse("admin:freedom_ls_accounts_user_changelist")
        + "?password__startswith=pbkdf2"
    )

    assert response.status_code == 400


@pytest.mark.django_db
def test_user_export_refuses_a_password_lookup(staff_client: Client) -> None:
    response = staff_client.get(
        reverse("admin:freedom_ls_accounts_user_export")
        + "?password__startswith=pbkdf2"
    )

    assert response.status_code == 400


@pytest.mark.django_db
def test_user_add_view_marks_post_passwords_sensitive(mock_site_context) -> None:
    request = RequestFactory().get(reverse("admin:freedom_ls_accounts_user_add"))
    request.user = UserFactory(superuser=True)

    UserAdmin(User, admin.site).add_view(request)

    assert request.sensitive_post_parameters == "__ALL__"


@pytest.mark.django_db
def test_user_add_page_creates_a_user_from_the_add_fieldsets(staff_client):
    password = secrets.token_urlsafe(16)
    add_url = reverse("admin:freedom_ls_accounts_user_add")

    response = staff_client.post(
        add_url,
        {
            "email": "new-admin-user@example.com",
            "password1": password,
            "password2": password,
            "is_active": "on",
            "legal_consents-TOTAL_FORMS": "0",
            "legal_consents-INITIAL_FORMS": "0",
        },
    )

    assert response.status_code == 302
    user = User.objects.get(email="new-admin-user@example.com")
    assert user.check_password(password)


@pytest.mark.django_db
def test_admin_login_page_renders_unfold_password_toggle(
    client: Client, mock_site_context
) -> None:
    response = client.get(reverse("admin:login"))

    page = html.fromstring(response.content)
    toggles = page.xpath(
        '//div[@x-data="{ showPassword: false }"]//input[@name="password"]'
    )
    assert len(toggles) == 1
    assert toggles[0].get("autocomplete") == "current-password"
    assert not page.xpath("//*[@x-data='showHidePassword']")
    assert page.xpath(
        "//link[contains(@href, 'accounts/css/admin_password_toggle.css')]"
    )


@pytest.mark.django_db
def test_admin_user_forms_render_no_fls_show_hide_widget(staff_client: Client) -> None:
    user = UserFactory()

    for url in (
        reverse("admin:freedom_ls_accounts_user_add"),
        reverse("admin:freedom_ls_accounts_user_change", args=[user.pk]),
    ):
        page = html.fromstring(staff_client.get(url).content)
        assert not page.xpath("//*[@x-data='showHidePassword']")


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
def test_a_user_admin_is_staff_flip_stores_old_and_new(staff_client):
    user = UserFactory(staff=False)
    url = reverse("admin:freedom_ls_accounts_user_change", args=[user.pk])

    staff_client.post(
        url,
        {
            "email": user.email,
            "is_staff": "on",
            "is_active": "on",
            **_NO_CONSENT_ROWS,
        },
    )

    entry = AuditLogEntry.objects.get(action="record.changed")
    (change,) = entry.details["fields"]
    assert (change["field"], change["old"], change["new"]) == ("is_staff", False, True)


@pytest.mark.django_db
def test_a_user_admin_entry_names_the_user_by_display_name_not_email(staff_client):
    """`record.changed` for a user used to carry the email as `target_label`."""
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
    assert entry.target_label == "Ann Lee"


@pytest.mark.django_db
def test_a_user_admin_name_change_stores_the_field_name_only(staff_client):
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
def test_a_password_change_writes_record_changed_naming_password_with_no_value(
    staff_client,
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

    entry = AuditLogEntry.objects.get(action="record.changed")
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
def test_a_second_make_verified_on_the_same_addresses_writes_nothing(staff_client):
    address = EmailAddressFactory(verified=False)
    _post_make_verified(staff_client, address)
    written = AuditLogEntry.objects.count()

    _post_make_verified(staff_client, address)

    assert AuditLogEntry.objects.count() == written


@pytest.mark.django_db
def test_disabling_a_users_password_writes_an_entry_naming_the_field(staff_client):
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
