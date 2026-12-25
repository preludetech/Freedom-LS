"""Tests for the CSV export on the user admin."""

from __future__ import annotations

import csv
import io

import pytest
from allauth.account.models import EmailAddress

from django.contrib.auth.models import Permission
from django.http import HttpResponse
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import EmailAddressFactory, UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.accounts.resources import USER_EXPORT_FIELDS, UserResource

APP_LABEL = "freedom_ls_accounts"


@pytest.fixture
def staff_client(mock_site_context, db):
    """Staff user with permission to view users."""
    user = UserFactory(staff=True)
    permission = Permission.objects.get(
        content_type__app_label=APP_LABEL, codename="view_user"
    )
    user.user_permissions.add(permission)
    client = Client()
    client.force_login(user)
    return client


def _export_selected(
    client: Client, model_name: str, pks: list[str], query: str = ""
) -> HttpResponse:
    response: HttpResponse = client.post(
        reverse(f"admin:{APP_LABEL}_{model_name}_changelist") + query,
        {
            "action": "export_admin_action",
            "select_across": "1",
            "index": "0",
            "_selected_action": pks,
        },
    )
    return response


def _rows(response: HttpResponse) -> tuple[list[str], list[list[str]]]:
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    return rows[0], rows[1:]


def _cell(response: HttpResponse, user: User, column: str) -> str:
    """The value in `column` of the row exported for `user`."""
    header, rows = _rows(response)
    (row,) = [r for r in rows if r[header.index("email")] == user.email]
    return row[header.index(column)]


def _export_user(client: Client, user: User) -> HttpResponse:
    return _export_selected(client, "user", [str(user.pk)])


@pytest.mark.django_db
def test_export_of_a_new_user_has_the_whitelisted_columns_and_no_password(
    staff_client: Client,
) -> None:
    user = UserFactory(last_login=None, last_active=None)
    assert not EmailAddress.objects.filter(user=user).exists()

    response = _export_user(staff_client, user)

    header, _ = _rows(response)
    body = response.content.decode("utf-8-sig")
    assert header == list(USER_EXPORT_FIELDS)
    assert "password" not in body
    assert user.password not in body
    assert _cell(response, user, "email_verified") == "FALSE"
    assert _cell(response, user, "created_at") == user.created_at.isoformat()
    assert _cell(response, user, "last_login") == ""
    assert _cell(response, user, "last_active") == ""


@pytest.mark.django_db
def test_email_verified_is_true_for_a_verified_address(staff_client):
    user = UserFactory()
    EmailAddressFactory(user=user)

    response = _export_user(staff_client, user)

    assert _cell(response, user, "email_verified") == "TRUE"


@pytest.mark.django_db
def test_email_verified_matches_the_address_ignoring_case(staff_client):
    user = UserFactory(email="Mixed.Case@example.com")
    EmailAddressFactory(user=user, email="mixed.case@example.com")

    response = _export_user(staff_client, user)

    assert _cell(response, user, "email_verified") == "TRUE"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("verified", "other_address"),
    [(False, False), (True, True)],
    ids=["unverified_address", "verified_different_address"],
)
def test_email_verified_is_false_without_a_verified_matching_address(
    staff_client, verified, other_address
):
    user = UserFactory()
    EmailAddressFactory(
        user=user,
        verified=verified,
        email="elsewhere@example.com" if other_address else user.email,
    )

    response = _export_user(staff_client, user)

    assert _cell(response, user, "email_verified") == "FALSE"


@pytest.mark.django_db
def test_boolean_columns_read_true_or_false(staff_client: Client) -> None:
    active = UserFactory(is_active=True, is_staff=False)
    staff = UserFactory(is_active=False, is_staff=True)

    response = _export_selected(staff_client, "user", [str(active.pk), str(staff.pk)])

    assert [
        _cell(response, user, column)
        for user in (active, staff)
        for column in ("is_active", "is_staff")
    ] == ["TRUE", "FALSE", "FALSE", "TRUE"]


def test_last_active_follows_last_login_in_the_export_fields() -> None:
    assert USER_EXPORT_FIELDS.index("last_active") == (
        USER_EXPORT_FIELDS.index("last_login") + 1
    )


def test_resource_has_no_credential_or_permission_fields():
    for name in ("password", "is_superuser", "groups", "user_permissions"):
        assert name not in UserResource.fields


def test_export_fields_do_not_name_the_profile_picture():
    assert "profile_picture" not in USER_EXPORT_FIELDS
    assert "profile_picture" not in UserResource.fields


@pytest.mark.django_db
def test_export_of_a_user_with_a_picture_has_no_storage_key(staff_client):
    user = UserFactory(with_profile_picture=True)

    response = _export_user(staff_client, user)

    body = response.content.decode("utf-8-sig")
    assert "profile_picture" not in body
    assert user.profile_picture.name not in body
