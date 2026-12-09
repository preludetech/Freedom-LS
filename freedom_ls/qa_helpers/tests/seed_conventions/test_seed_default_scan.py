"""No QA seed command hardcodes DemoDev or demodev as a default."""

from pathlib import Path

import pytest

from freedom_ls.qa_helpers.tests.seed_conventions.seed_default_scan import (
    command_files,
    fixed_organisation_constants,
    fixed_site_constants,
    hardcoded_organisation_defaults,
    hardcoded_site_defaults,
)

pytestmark = pytest.mark.dev_tooling


@pytest.mark.parametrize("path", command_files(), ids=lambda path: path.name)
def test_site_option_does_not_default_to_demodev(path: Path) -> None:
    assert hardcoded_site_defaults(path) == []


@pytest.mark.parametrize("path", command_files(), ids=lambda path: path.name)
def test_command_has_no_fixed_site_name_constant(path: Path) -> None:
    assert fixed_site_constants(path) == []


@pytest.mark.parametrize("path", command_files(), ids=lambda path: path.name)
def test_organisation_slug_option_does_not_default_to_demodev(path: Path) -> None:
    assert hardcoded_organisation_defaults(path) == []


@pytest.mark.parametrize("path", command_files(), ids=lambda path: path.name)
def test_command_has_no_fixed_organisation_slug_constant(path: Path) -> None:
    assert fixed_organisation_constants(path) == []
