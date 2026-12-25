from __future__ import annotations

from pathlib import Path

import pytest

from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from rest_framework.response import Response
from rest_framework.test import APIClient

from freedom_ls.api.factories import ApiKeyFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def auth(mock_site_context) -> dict[str, str]:
    api_key = ApiKeyFactory(scopes=[])
    return {"Authorization": f"Bearer {api_key.issued_key}"}


def _cache_directives(response: Response) -> set[str]:
    return set(response["Cache-Control"].split(", "))


def test_schema_without_a_key_is_a_private_unstored_json_401():
    response = APIClient().get(reverse("api:schema"))

    assert response.status_code == 401
    assert _cache_directives(response) >= {"private", "no-store"}
    assert response["Content-Type"].startswith("application/json")
    assert set(response.json()) == {"detail", "code"}
    assert response.json()["code"] == "not_authenticated"


def test_schema_with_a_wrong_key_reports_authentication_failed(mock_site_context):
    response = APIClient().get(
        reverse("api:schema"), headers={"Authorization": "Bearer nonsense"}
    )

    assert response.status_code == 401
    assert response.json()["code"] == "authentication_failed"


def test_a_key_holding_no_scope_reads_the_private_schema_document(auth):
    response = APIClient().get(reverse("api:schema"), headers=auth)

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/vnd.oai.openapi+json")
    assert _cache_directives(response) >= {"private", "no-store"}
    document = response.json()
    assert document["components"]["securitySchemes"]["ApiKeyAuth"] == {
        "type": "http",
        "scheme": "bearer",
    }
    paths = document["paths"]
    users_parameters = {p["name"] for p in paths["/api/v1/users/"]["get"]["parameters"]}
    assert {"updated_since", "cursor", "page_size"} <= users_parameters
    user_filter_types = {
        path: parameter["schema"]["type"]
        for path in ("/api/v1/conversions/", "/api/v1/attribution-touches/")
        for parameter in paths[path]["get"]["parameters"]
        if parameter["name"] == "user"
    }
    assert user_filter_types == {
        "/api/v1/conversions/": "integer",
        "/api/v1/attribution-touches/": "integer",
    }


@override_settings(API_THROTTLE_RATE="1/min")
def test_schema_past_the_rate_is_429_with_retry_after(auth):
    APIClient().get(reverse("api:schema"), headers=auth)

    response = APIClient().get(reverse("api:schema"), headers=auth)

    assert response.status_code == 429
    assert "Retry-After" in response


def test_spectacular_validates_without_warnings(tmp_path: Path):
    call_command(
        "spectacular", "--validate", "--fail-on-warn", file=str(tmp_path / "s.json")
    )
