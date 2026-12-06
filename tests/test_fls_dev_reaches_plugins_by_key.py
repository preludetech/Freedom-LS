"""fls-dev names no other plugin's location.

It reaches `sdd`, `ds` and `xpkg` by skill or agent name, or through a key under `## Plugins`
in `.claude/fls-dev/config.md`, so a project may keep those plugins anywhere.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.dev_tooling

REPO_ROOT = Path(__file__).resolve().parents[1]
FLS_DEV = REPO_ROOT / "claude_plugins" / "fls-dev"
TEXT_SUFFIXES = frozenset({".md", ".py", ".sh", ".json"})

OTHER_PLUGIN_PATH = re.compile(
    r"claude_plugins/(?!fls-dev\b|fls-content\b)[\w-]+|\.\./(?:\.\./)?[a-z-]+/scripts"
)

# A file that still names another plugin's directory, and why.
EXCEPTIONS = {
    "resources/plan_review_plugin_portability.md": (
        "names the plugin directories of this repo as the files a plan may edit"
    ),
}


def _offenders() -> list[str]:
    return [
        f"{path.relative_to(REPO_ROOT)}:{number}"
        for path in sorted(FLS_DEV.rglob("*"))
        if path.is_file()
        and path.suffix in TEXT_SUFFIXES
        and str(path.relative_to(FLS_DEV)) not in EXCEPTIONS
        for number, line in enumerate(path.read_text().splitlines(), start=1)
        if OTHER_PLUGIN_PATH.search(line)
    ]


def test_no_fls_dev_file_names_another_plugins_path() -> None:
    assert _offenders() == []
