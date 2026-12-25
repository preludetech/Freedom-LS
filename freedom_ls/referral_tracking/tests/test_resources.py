"""Tests for the CSV export on the referral-tracking admins."""

from __future__ import annotations

import codecs
import csv
import io

import pytest

from django.contrib.auth.models import Permission
from django.http import HttpResponse
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.referral_tracking.factories import (
    AttributionTouchFactory,
    ConversionFactory,
    FirstTouchCountFactory,
    ReferralCodeFactory,
    ReferralCodeHitFactory,
    SignupAttributionFactory,
)

APP_LABEL = "freedom_ls_referral_tracking"


@pytest.fixture
def staff_client(mock_site_context, db):
    """Staff user with permission to view every referral-tracking model."""
    user = UserFactory(staff=True)
    permissions = Permission.objects.filter(
        content_type__app_label=APP_LABEL,
        codename__in=[
            "view_signupattribution",
            "view_firsttouchcount",
            "view_referralcode",
            "view_referralcodehit",
            "view_attributiontouch",
            "view_conversion",
        ],
    )
    user.user_permissions.add(*permissions)
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def unprivileged_staff_client(mock_site_context, db):
    """Staff user with no permission on either referral-tracking model."""
    user = UserFactory(staff=True)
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


@pytest.mark.django_db
def test_signup_attribution_export_is_a_safe_csv_of_every_field(staff_client):
    row = SignupAttributionFactory(
        utm_campaign="=1+1",
        referer="https://example.com/a,b",
        referral_code="mrbeast",
    )

    response = _export_selected(staff_client, "signupattribution", [str(row.pk)])

    assert response.content.startswith(codecs.BOM_UTF8)
    assert '"https://example.com/a,b"' in response.content.decode("utf-8-sig")
    header, (values,) = _rows(response)
    assert values[header.index("utm_campaign")] == "'=1+1"
    assert values[header.index("referer")] == "https://example.com/a,b"
    assert values[header.index("referral_code")] == "mrbeast"
    assert values[header.index("signed_up_at")] == row.signed_up_at.isoformat()
    assert values[header.index("user")] == row.user.email
    assert "gclid" in header
    assert "client_ip" in header
    assert "user_agent" in header
    assert "site" not in header


@pytest.mark.django_db
def test_export_action_on_filtered_changelist_returns_only_matching_rows(
    staff_client,
):
    kept = SignupAttributionFactory(utm_source="google")
    SignupAttributionFactory(utm_source="direct")

    response = _export_selected(
        staff_client, "signupattribution", [str(kept.pk)], "?utm_source=google"
    )

    assert response["Content-Type"].startswith("text/csv")
    _, rows = _rows(response)
    assert len(rows) == 1
    assert b"direct" not in response.content


@pytest.mark.django_db
def test_export_button_downloads_the_filtered_changelist(staff_client):
    SignupAttributionFactory(utm_source="google")
    SignupAttributionFactory(utm_source="direct")

    response = staff_client.get(
        reverse(f"admin:{APP_LABEL}_signupattribution_export") + "?utm_source=google"
    )

    assert response["Content-Type"].startswith("text/csv")
    _, rows = _rows(response)
    assert len(rows) == 1


@pytest.mark.django_db
def test_export_url_returns_403_without_view_permission(unprivileged_staff_client):
    SignupAttributionFactory()

    response = unprivileged_staff_client.get(
        reverse(f"admin:{APP_LABEL}_signupattribution_export")
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_export_action_is_offered_to_a_viewer(staff_client):
    SignupAttributionFactory()

    response = staff_client.get(
        reverse(f"admin:{APP_LABEL}_signupattribution_changelist")
    )

    assert b"export_admin_action" in response.content


@pytest.mark.django_db
def test_first_touch_count_export_escapes_and_writes_iso_day(staff_client):
    row = FirstTouchCountFactory(utm_campaign="=1+1", referral_code="mrbeast")

    response = _export_selected(staff_client, "firsttouchcount", [str(row.pk)])

    assert response["Content-Type"].startswith("text/csv")
    header, (values,) = _rows(response)
    assert values[header.index("day")] == row.day.isoformat()
    assert values[header.index("utm_campaign")] == "'=1+1"
    assert values[header.index("referral_code")] == "mrbeast"


@pytest.mark.django_db
def test_referral_code_export_writes_the_code_and_omits_site(
    staff_client, mock_site_context
):
    row = ReferralCodeFactory(code="mrbeast")

    response = _export_selected(staff_client, "referralcode", [str(row.pk)])

    header, (values,) = _rows(response)
    assert values[header.index("code")] == "mrbeast"
    assert "site" not in header


@pytest.mark.django_db
@pytest.mark.parametrize(("flag", "expected"), [(True, "TRUE"), (False, "FALSE")])
def test_referral_code_export_writes_is_active_as_a_spreadsheet_boolean(
    staff_client, mock_site_context, flag, expected
):
    row = ReferralCodeFactory(is_active=flag)

    response = _export_selected(staff_client, "referralcode", [str(row.pk)])

    header, (values,) = _rows(response)
    assert values[header.index("is_active")] == expected


@pytest.mark.django_db
def test_referral_code_hit_export_writes_the_code_text(staff_client, mock_site_context):
    hit = ReferralCodeHitFactory()

    response = _export_selected(staff_client, "referralcodehit", [str(hit.pk)])

    header, (values,) = _rows(response)
    assert values[header.index("referral_code")] == hit.referral_code.code


CONVERSION_COLUMNS = [
    "id",
    "user",
    "kind",
    "target_label",
    "occurred_at",
    "first_referral_code",
    "first_touch__occurred_at",
    "last_referral_code",
    "last_touch__occurred_at",
    "window_days",
]


@pytest.mark.django_db
def test_conversion_export_without_touches_holds_exactly_the_listed_columns(
    staff_client,
):
    row = ConversionFactory(first_referral_code='=HYPERLINK("http://x","y")')

    response = _export_selected(staff_client, "conversion", [str(row.pk)])

    header, (values,) = _rows(response)
    assert header == CONVERSION_COLUMNS
    assert values[header.index("user")] == row.user.email
    assert values[header.index("first_touch__occurred_at")] == ""
    assert values[header.index("first_referral_code")].startswith("'=")


@pytest.mark.django_db
def test_conversion_export_writes_the_touch_timestamps(staff_client):
    first = AttributionTouchFactory(referral_code="ALPHA")
    last = AttributionTouchFactory(user=first.user, referral_code="BETA")
    row = ConversionFactory(
        user=first.user,
        first_touch=first,
        last_touch=last,
        first_referral_code="ALPHA",
        last_referral_code="BETA",
    )

    response = _export_selected(staff_client, "conversion", [str(row.pk)])

    header, (values,) = _rows(response)
    assert values[header.index("first_touch__occurred_at")] == (
        first.occurred_at.isoformat()
    )
    assert values[header.index("last_touch__occurred_at")] == (
        last.occurred_at.isoformat()
    )


@pytest.mark.django_db
def test_conversion_export_after_filtering_holds_only_matching_rows(staff_client):
    kept = ConversionFactory(first_referral_code="ALPHA")
    ConversionFactory(first_referral_code="OTHER")

    response = staff_client.get(
        reverse(f"admin:{APP_LABEL}_conversion_export") + "?code_in_play=ALPHA"
    )

    _, rows = _rows(response)
    assert len(rows) == 1
    assert str(kept.pk) in rows[0]


@pytest.mark.django_db
def test_touch_export_writes_user_as_email_and_escapes_the_code(staff_client):
    row = AttributionTouchFactory(referral_code="=1+1")

    response = _export_selected(staff_client, "attributiontouch", [str(row.pk)])

    header, (values,) = _rows(response)
    assert values[header.index("user")] == row.user.email
    assert values[header.index("referral_code")] == "'=1+1"
