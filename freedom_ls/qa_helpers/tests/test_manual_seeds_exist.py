import re
from pathlib import Path

import pytest

from django.core.management import get_commands

pytestmark = [pytest.mark.dev_tooling, pytest.mark.fls_internal]

USER_DOCS = Path(__file__).parents[3] / ".claude" / "user-docs"
COMMAND_TOKEN = re.compile(
    r"manage\.py\s+([a-z][a-z0-9_]*)|call_command\(\s*[\"']([a-z][a-z0-9_]*)[\"']"
)


def _commands_named_in(path: Path) -> set[str]:
    return {
        first or second for first, second in COMMAND_TOKEN.findall(path.read_text())
    }


@pytest.mark.parametrize("doc_name", ["flows.md", "config.md"])
def test_every_command_the_manual_names_exists(doc_name: str) -> None:
    named = _commands_named_in(USER_DOCS / doc_name)

    assert named
    assert named - set(get_commands()) == set()
