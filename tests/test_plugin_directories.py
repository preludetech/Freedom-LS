"""Tests for `tests/plugin_directories.py`."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.plugin_directories import REPO_ROOT, configured_path, plugin_directory

pytestmark = pytest.mark.dev_tooling


def write_config(tmp_path: Path, body: str) -> Path:
    config = tmp_path / "config.md"
    config.write_text(body, encoding="utf-8")
    return config


def test_relative_value_resolves_under_the_repo_root(tmp_path: Path) -> None:
    # Arrange
    config = write_config(tmp_path, "## Plugins\n\n- ds directory: claude_plugins/ds\n")

    # Act
    path = configured_path(config, "ds directory")

    # Assert
    assert path == REPO_ROOT / "claude_plugins/ds"


def test_absolute_value_stays_absolute(tmp_path: Path) -> None:
    # Arrange
    config = write_config(tmp_path, "- sdd directory: /opt/plugins/sdd\n")

    # Act
    path = configured_path(config, "sdd directory")

    # Assert
    assert path == Path("/opt/plugins/sdd")


def test_missing_directory_skips_with_the_key_in_the_message(tmp_path: Path) -> None:
    # Arrange
    config = write_config(tmp_path, f"- ds directory: {tmp_path / 'absent'}\n")

    # Act
    with pytest.raises(pytest.skip.Exception) as skipped:
        plugin_directory("ds directory", config)

    # Assert
    assert "ds directory" in str(skipped.value)


def test_existing_directory_is_returned(tmp_path: Path) -> None:
    # Arrange
    config = write_config(tmp_path, f"- ds directory: {tmp_path}\n")

    # Act
    directory = plugin_directory("ds directory", config)

    # Assert
    assert directory == tmp_path


def test_config_without_the_key_fails(tmp_path: Path) -> None:
    # Arrange
    config = write_config(tmp_path, "- sdd directory: x\n")

    # Act / Assert
    with pytest.raises(AssertionError, match="ds directory"):
        plugin_directory("ds directory", config)
