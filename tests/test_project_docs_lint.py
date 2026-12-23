"""The project docs describe the code as it is, not work that is still to come."""

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.fls_internal

REPO_ROOT = Path(__file__).resolve().parents[1]
PROJECT_DOCS = (
    "docs/api.md",
    "docs/app_conventions.md",
    "docs/deployment-security-checklist.md",
    "docs/how tos/*.md",
    "docs/product/*.md",
)
FUTURE_WORK = re.compile(
    r"\b(not yet|later specs?|planned|will be added|in (the )?future"
    r"|coming soon|roadmap|todo)\b",
    re.IGNORECASE,
)
ALLOW_MARKER = "<!-- docs-lint: allow -->"


def future_work_lines(root: Path) -> list[str]:
    """Each offending line under `root`, as "<relative path>:<line>: <text>"."""
    found: list[str] = []
    for pattern in PROJECT_DOCS:
        for path in sorted(root.glob(pattern)):
            relative = path.relative_to(root)
            lines = path.read_text(encoding="utf-8").splitlines()
            for number, line in enumerate(lines, start=1):
                if line.rstrip().endswith(ALLOW_MARKER):
                    continue
                if FUTURE_WORK.search(line):
                    found.append(f"{relative}:{number}: {line}")
    return found


def _plant(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_no_project_doc_talks_about_future_work() -> None:
    assert future_work_lines(REPO_ROOT) == []


@pytest.mark.parametrize(
    ("name", "text", "expected"),
    [
        pytest.param(
            "docs/api.md",
            "# API\nThis is planned.\n",
            "docs/api.md:2: This is planned.",
            id="lower-case",
        ),
        pytest.param(
            "docs/api.md",
            "TODO: paging\n",
            "docs/api.md:1: TODO: paging",
            id="upper-case",
        ),
        pytest.param(
            "docs/api.md",
            "```python\n# coming soon\n```\n",
            "docs/api.md:2: # coming soon",
            id="fenced-block",
        ),
        pytest.param(
            "docs/how tos/x.md",
            "See the roadmap.\n",
            "docs/how tos/x.md:1: See the roadmap.",
            id="how-to",
        ),
        pytest.param(
            "docs/product/x.md",
            "Not yet available.\n",
            "docs/product/x.md:1: Not yet available.",
            id="product-doc",
        ),
    ],
)
def test_a_planted_line_is_reported(
    tmp_path: Path, name: str, text: str, expected: str
) -> None:
    _plant(tmp_path, name, text)

    assert future_work_lines(tmp_path) == [expected]


def test_a_line_ending_in_the_allow_marker_is_not_reported(tmp_path: Path) -> None:
    _plant(tmp_path, "docs/api.md", f"The planned end date. {ALLOW_MARKER}\n")

    assert future_work_lines(tmp_path) == []


@pytest.mark.parametrize("name", ["docs/user_manual/x.md", "docs/app_structure.md"])
def test_a_doc_outside_the_linted_set_is_not_reported(
    tmp_path: Path, name: str
) -> None:
    _plant(tmp_path, name, "This is planned.\n")

    assert future_work_lines(tmp_path) == []
