"""educator_interface runtime modules never import an app that contributes
panels to its pages: the contributor imports the host, never the reverse."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

import freedom_ls.educator_interface

FORBIDDEN_APPS = ("freedom_ls.messaging_policy", "freedom_ls.hr_attributes")


def _imported_modules(path: Path) -> set[str]:
    """Every module an Import or ImportFrom statement in this file names."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.add(node.module)
            modules.update(f"{node.module}.{alias.name}" for alias in node.names)
    return modules


def _runtime_files() -> list[Path]:
    app_dir = Path(freedom_ls.educator_interface.__file__).parent
    return [
        path
        for path in app_dir.rglob("*.py")
        if "migrations" not in path.parts and "tests" not in path.parts
    ]


@pytest.mark.parametrize("app", FORBIDDEN_APPS)
def test_no_runtime_module_under_educator_interface_imports(app: str) -> None:
    offenders = [
        str(path)
        for path in _runtime_files()
        if any(m == app or m.startswith(f"{app}.") for m in _imported_modules(path))
    ]

    assert not offenders, f"These files import {app}: {offenders}"
