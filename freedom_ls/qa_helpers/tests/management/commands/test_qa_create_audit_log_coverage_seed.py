"""The audit log coverage seed loads and seeds in a project that leaves out hr_attributes."""

import ast
from pathlib import Path

import pytest
from pytest_mock import MockerFixture

from django.apps import apps
from django.contrib.sites.models import Site

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.qa_helpers.management.commands import (
    qa_create_audit_log_coverage_seed as seed,
)

pytestmark = [pytest.mark.dev_tooling]

HR_ATTRIBUTES = "freedom_ls.hr_attributes"


def _module_level_imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text())
    names: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
        elif isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
    return names


def test_seed_module_does_not_import_hr_attributes_at_load() -> None:
    """A module-level import breaks the command, even --help, where the app is not installed."""
    imports = _module_level_imports(Path(seed.__file__))

    assert not [name for name in imports if name.startswith(HR_ATTRIBUTES)]


@pytest.mark.django_db
def test_seeding_an_organisation_skips_job_titles_without_hr_attributes(
    mock_site_context: Site, mocker: MockerFixture
) -> None:
    from freedom_ls.hr_attributes.models import JobTitle

    installed = apps.is_installed
    mocker.patch.object(
        apps,
        "is_installed",
        side_effect=lambda name: name != HR_ATTRIBUTES and installed(name),
    )
    organisation = OrganisationFactory(site=mock_site_context)

    cohort = seed._seed_organisation(mock_site_context, organisation, seed.ORG_B)

    assert cohort.name == seed.ORG_B.cohort_name
    assert not JobTitle._base_manager.filter(organisation=organisation).exists()
