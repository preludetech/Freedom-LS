from __future__ import annotations

from collections.abc import Callable
from typing import cast

import pytest

from django.contrib.sites.models import Site
from django.core.exceptions import NON_FIELD_ERRORS
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.role_based_permissions.exceptions import RefusalReason
from freedom_ls.role_based_permissions.models import SiteRoleAssignment
from freedom_ls.role_based_permissions.utils import assign_site_role
from freedom_ls.tests.factories import SiteFactory

pytestmark = pytest.mark.django_db

CHANGELIST = "admin:freedom_ls_role_based_permissions_siteroleassignment_changelist"
ADD = "admin:freedom_ls_role_based_permissions_siteroleassignment_add"
CHANGE = "admin:freedom_ls_role_based_permissions_siteroleassignment_change"
DELETE = "admin:freedom_ls_role_based_permissions_siteroleassignment_delete"


def _site_admin(site: Site, *, staff: bool = True) -> User:
    user = cast(User, UserFactory(is_staff=staff))
    assign_site_role(user, "site_admin", site=site)
    return user


def _mark() -> set[object]:
    """The entries that exist now, so a test can read only what its request wrote."""
    return set(AuditLogEntry.unscoped.values_list("pk", flat=True))


def _entries_since(mark: set[object]) -> list[str]:
    return sorted(
        AuditLogEntry.unscoped.exclude(pk__in=mark).values_list("action", flat=True)
    )


def test_a_site_admin_with_is_staff_and_no_model_permission_opens_the_page(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    client = logged_in_client(_site_admin(mock_site_context))

    assert client.get(reverse(CHANGELIST)).status_code == 200


def test_a_superuser_opens_the_page(staff_client: Client) -> None:
    assert staff_client.get(reverse(CHANGELIST)).status_code == 200


def test_a_site_admin_without_is_staff_cannot_reach_the_admin(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    client = logged_in_client(_site_admin(mock_site_context, staff=False))

    response = client.get(reverse(CHANGELIST))

    assert response.status_code == 302


def test_a_content_maintainer_with_is_staff_cannot_open_the_page(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    maintainer = UserFactory(is_staff=True)
    assign_site_role(maintainer, "content_maintainer", site=mock_site_context)

    response = logged_in_client(maintainer).get(reverse(CHANGELIST))

    assert response.status_code == 403


def test_a_site_admin_row_is_absent_from_the_list_and_its_change_page_is_not_found(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    admin_user = _site_admin(mock_site_context)
    other_admin = UserFactory(email="other-admin@example.com")
    assign_site_role(other_admin, "site_admin", site=mock_site_context)
    row = SiteRoleAssignment.objects.get(user=other_admin, role="site_admin")
    client = logged_in_client(admin_user)

    listing = client.get(reverse(CHANGELIST))
    detail = client.get(reverse(CHANGE, args=[row.pk]))

    assert b"other-admin@example.com" not in listing.content
    assert detail.status_code == 302  # the admin answers a missing row with a redirect


def test_assigning_a_user_writes_one_role_entry_and_no_record_entry(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    grantor = _site_admin(mock_site_context)
    person = UserFactory()
    mark = _mark()

    response = logged_in_client(grantor).post(reverse(ADD), {"user": person.pk})

    assert response.status_code == 302
    assert SiteRoleAssignment.objects.filter(
        user=person, role="content_maintainer", is_active=True
    ).exists()
    assert _entries_since(mark) == ["role.assigned"]


def test_deactivating_and_reactivating_each_write_one_role_entry(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    grantor = _site_admin(mock_site_context)
    person = UserFactory()
    assign_site_role(person, "content_maintainer", site=mock_site_context)
    row = SiteRoleAssignment.objects.get(user=person, role="content_maintainer")
    client = logged_in_client(grantor)
    mark = _mark()

    client.post(reverse(CHANGE, args=[row.pk]), {})
    row.refresh_from_db()
    deactivated = (row.is_active, _entries_since(mark))
    mark = _mark()
    client.post(reverse(CHANGE, args=[row.pk]), {"is_active": "on"})
    row.refresh_from_db()

    assert deactivated == (False, ["role.deactivated"])
    assert (row.is_active, _entries_since(mark)) == (True, ["role.assigned"])


def test_changing_your_own_role_shows_a_form_error_and_writes_nothing(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    superuser = UserFactory(superuser=True)
    assign_site_role(superuser, "content_maintainer", site=mock_site_context)
    row = SiteRoleAssignment.objects.get(user=superuser, role="content_maintainer")
    mark = _mark()

    response = logged_in_client(superuser).post(reverse(CHANGE, args=[row.pk]), {})

    row.refresh_from_db()
    assert response.status_code == 200
    assert response.context["adminform"].form.has_error(
        NON_FIELD_ERRORS, code=RefusalReason.SELF
    )
    assert row.is_active
    assert _entries_since(mark) == []


def test_assigning_to_an_inactive_user_is_not_offered_and_writes_nothing(
    staff_client: Client,
) -> None:
    inactive = UserFactory(is_active=False)
    mark = _mark()

    response = staff_client.post(reverse(ADD), {"user": inactive.pk})

    assert response.status_code == 200
    assert not SiteRoleAssignment.objects.filter(user=inactive).exists()
    assert _entries_since(mark) == []


def test_the_user_field_lists_the_sites_active_users_by_name_and_no_others(
    staff_client: Client,
) -> None:
    UserFactory(first_name="Zed", last_name="Last", email="zed@example.com")
    UserFactory(first_name="Abe", last_name="First", email="abe@example.com")
    UserFactory(email="inactive@example.com", is_active=False)
    UserFactory(email="elsewhere@example.com", site=SiteFactory())

    form = staff_client.get(reverse(ADD)).context["adminform"].form
    labels = [label for _, label in form.fields["user"].choices if _]

    assert [label for label in labels if label.startswith(("Abe", "Zed"))] == [
        "Abe First (abe@example.com)",
        "Zed Last (zed@example.com)",
    ]
    assert not any("inactive@" in label or "elsewhere@" in label for label in labels)


def test_the_user_field_is_alphabetical_by_label_when_a_user_has_no_name(
    staff_client: Client,
) -> None:
    """A user with no name is labelled by email, yet was listed above every named
    user because the empty first name sorted first. Letter case is ignored."""
    UserFactory(first_name="zed", last_name="Last", email="order-1@example.com")
    UserFactory(first_name="", last_name="", email="Mia@order.example.com")
    UserFactory(first_name="", last_name="bell", email="order-2@example.com")
    UserFactory(first_name="Abe", last_name="First", email="order-3@example.com")

    form = staff_client.get(reverse(ADD)).context["adminform"].form
    labels = [label for _, label in form.fields["user"].choices if "order" in label]

    assert labels == [
        "Abe First (order-3@example.com)",
        "bell (order-2@example.com)",
        "Mia@order.example.com (Mia@order.example.com)",
        "zed Last (order-1@example.com)",
    ]


def test_a_posted_role_is_ignored_and_the_row_is_a_content_maintainer(
    staff_client: Client,
) -> None:
    person = UserFactory()

    staff_client.post(reverse(ADD), {"user": person.pk, "role": "site_admin"})

    assert list(
        SiteRoleAssignment.objects.filter(user=person).values_list("role", flat=True)
    ) == ["content_maintainer"]


def test_delete_is_refused(mock_site_context: Site, staff_client: Client) -> None:
    person = UserFactory()
    assign_site_role(person, "content_maintainer", site=mock_site_context)
    row = SiteRoleAssignment.objects.get(user=person, role="content_maintainer")

    response = staff_client.post(reverse(DELETE, args=[row.pk]), {"post": "yes"})

    assert response.status_code == 403
    assert SiteRoleAssignment.objects.filter(pk=row.pk).exists()
