"""Filling organisation logo fields from fixture files."""

from __future__ import annotations

from pathlib import Path

import pytest

from django.core.files.base import ContentFile

from freedom_ls.dev_tools.organisation_logos import fill_empty_logos, logo_fixtures
from freedom_ls.organisations.models import Organisation

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def logo_file(tmp_path: Path) -> Path:
    path = tmp_path / "acme-logo.png"
    path.write_bytes(b"fixture")
    return path


@pytest.fixture
def organisation(mock_site_context) -> Organisation:
    created: Organisation = Organisation.objects.create(
        site=mock_site_context, name="Acme", slug="acme"
    )
    return created


def test_logo_fixtures_names_each_field_after_its_file():
    directory = Path("/somewhere")

    assert logo_fixtures(directory, "acme") == (
        ("logo", directory / "acme-logo.png"),
        ("logo_on_dark", directory / "acme-logo-on-dark.png"),
        ("profile_logo", directory / "acme-profile-logo.png"),
    )


def test_an_empty_field_is_filled(organisation, logo_file):
    fill_empty_logos(organisation, [("logo", logo_file)])

    organisation.refresh_from_db()
    assert organisation.logo.read() == b"fixture"


def test_a_set_field_is_left_alone(organisation, logo_file):
    organisation.logo.save("mine.png", ContentFile(b"mine"), save=True)
    kept = organisation.logo.name

    fill_empty_logos(organisation, [("logo", logo_file)])

    organisation.refresh_from_db()
    assert organisation.logo.name == kept
