"""Plugin files FLS's tests read, found through the project's config.

The ds and sdd plugins may live outside this repository, and CI has no copy of them, so a test
that needs one skips when its directory is missing.
"""

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FLS_DEV_CONFIG = REPO_ROOT / ".claude/fls-dev/config.md"


def configured_path(config: Path, key: str) -> Path:
    """The path a `- <key>: <path>` line in `config` names; a relative one is from the repo root."""
    match = re.search(
        rf"^- {re.escape(key)}:[ \t]*(\S+)", config.read_text(), re.MULTILINE
    )
    assert match is not None, f"no `{key}` line in {config}"
    return REPO_ROOT / match.group(1)  # joining an absolute path keeps it absolute


def plugin_directory(key: str, config: Path = FLS_DEV_CONFIG) -> Path:
    directory = configured_path(config, key)
    if not directory.is_dir():
        # allow_module_level lets one helper skip at import time and inside a test.
        pytest.skip(
            f"{directory} is missing: set `{key}` under ## Plugins in .claude/fls-dev/config.md",
            allow_module_level=True,
        )
    return directory
