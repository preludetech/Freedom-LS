"""Only the icons registry decides whether a string is a semantic icon name."""

import ast
from pathlib import Path

import pytest

FREEDOM_LS = Path(__file__).resolve().parents[1] / "freedom_ls"
NAME = "SEMANTIC_ICON_NAMES"
ALLOWED_FILES = {
    Path("icons/semantic_names.py"),
    Path("icons/registry.py"),
}
ALLOWED_FUNCTIONS = {Path("icons/checks.py"): {"check_mapping_keys"}}


def _name_reads(tree: ast.AST) -> list[tuple[int, str | None]]:
    """Each read of the name as (line, enclosing top-level function name)."""
    found: list[tuple[int, str | None]] = []
    for top in ast.iter_child_nodes(tree):
        owner = top.name if isinstance(top, ast.FunctionDef) else None
        for node in ast.walk(top):
            if (isinstance(node, ast.Name) and node.id == NAME) or (
                isinstance(node, ast.Attribute) and node.attr == NAME
            ):
                found.append((node.lineno, owner))
    return found


def name_reads(root: Path) -> list[str]:
    """Each disallowed read under `root`, as "<relative path>:<line>"."""
    found: list[str] = []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if "tests" in relative.parts or relative in ALLOWED_FILES:
            continue
        allowed = ALLOWED_FUNCTIONS.get(relative, set())
        for line, owner in _name_reads(ast.parse(path.read_text(), filename=str(path))):
            if owner not in allowed:
                found.append(f"{relative}:{line}")
    return found


def test_no_module_outside_the_registry_reads_the_built_in_name_set() -> None:
    assert name_reads(FREEDOM_LS) == []


@pytest.mark.parametrize(
    "source",
    [
        "from freedom_ls.icons.semantic_names import SEMANTIC_ICON_NAMES\n"
        "ok = 'x' in SEMANTIC_ICON_NAMES\n",
        "import m\nok = m.SEMANTIC_ICON_NAMES\n",
    ],
)
def test_a_planted_read_is_reported(tmp_path: Path, source: str) -> None:
    (tmp_path / "module.py").write_text(source)

    found = name_reads(tmp_path)

    assert found
    assert all(entry.startswith("module.py:") for entry in found)


def test_a_read_in_a_tests_directory_is_ignored(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("x = SEMANTIC_ICON_NAMES\n")

    assert name_reads(tmp_path) == []


CONFIGURING_ICONS_DOC = (
    FREEDOM_LS.parent
    / "claude_plugins/fls-dev/skills/icon-usage/resources/configuring-icons.md"
)


@pytest.mark.parametrize("number", range(9, 18))
def test_the_icon_configuration_doc_names_every_host_facing_check(
    number: int,
) -> None:
    assert f"icons.E{number:03d}" in CONFIGURING_ICONS_DOC.read_text()
