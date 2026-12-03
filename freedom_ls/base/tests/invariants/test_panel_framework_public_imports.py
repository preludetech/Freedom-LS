"""FLS imports only public names from the panel framework package.

A name is public when its module lists it in `__all__`, or when it is itself a
submodule of the package (`from panel_framework import tables`). Importing
anything else couples FLS to internals the package may rename or move.
"""

from __future__ import annotations

import ast
import importlib
import sys
import types
from dataclasses import dataclass
from pathlib import Path

import pytest

from freedom_ls.base.theming import FREEDOM_LS_PACKAGE_DIR

pytestmark = pytest.mark.fls_internal

REPO_ROOT: Path = FREEDOM_LS_PACKAGE_DIR.parent
SCANNED_DIRS: tuple[Path, ...] = (REPO_ROOT / "freedom_ls", REPO_ROOT / "config")
PACKAGE = "panel_framework"


@dataclass(frozen=True)
class PrivateImport:
    path: Path
    line: int
    module: str
    name: str
    reason: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: from {self.module} import {self.name} ({self.reason})"


def _is_package_module(module: str) -> bool:
    return module == PACKAGE or module.startswith(f"{PACKAGE}.")


def _is_submodule(module: str, name: str) -> bool:
    try:
        importlib.import_module(f"{module}.{name}")
    except ImportError:
        return False
    return True


def find_private_imports(paths: list[Path]) -> list[PrivateImport]:
    """Every `from panel_framework[.x] import name` in `paths` whose name is not public."""
    found: list[PrivateImport] = []
    for path in paths:
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.level != 0:
                continue
            if node.module is None or not _is_package_module(node.module):
                continue
            exported: list[str] | None = getattr(
                importlib.import_module(node.module), "__all__", None
            )
            for alias in node.names:
                if exported is None:
                    reason = "module defines no __all__"
                elif alias.name not in exported:
                    reason = "not in the module's __all__"
                else:
                    continue
                if _is_submodule(node.module, alias.name):
                    continue
                found.append(
                    PrivateImport(path, node.lineno, node.module, alias.name, reason)
                )
    return found


def _python_files() -> list[Path]:
    return sorted(p for root in SCANNED_DIRS for p in root.rglob("*.py"))


def test_scan_reports_name_missing_from_all(tmp_path: Path) -> None:
    """A host importing a name its framework module leaves out of `__all__` is reported."""
    host = tmp_path / "host.py"
    host.write_text(
        "from panel_framework.tables import DataTable\n"
        "from panel_framework.tables import _not_a_public_name\n"
    )

    found = find_private_imports([host])

    assert [(f.line, f.module, f.name) for f in found] == [
        (2, "panel_framework.tables", "_not_a_public_name")
    ]


def test_scan_reports_module_without_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A framework module that defines no `__all__` has no public names to import."""
    monkeypatch.setitem(
        sys.modules, "panel_framework.no_all_stub", types.ModuleType("stub")
    )
    host = tmp_path / "host.py"
    host.write_text("from panel_framework.no_all_stub import thing\n")

    found = find_private_imports([host])

    assert [(f.module, f.name) for f in found] == [
        ("panel_framework.no_all_stub", "thing")
    ]


def test_scan_accepts_submodule_import(tmp_path: Path) -> None:
    """`from panel_framework import tables` names a submodule, which is public."""
    host = tmp_path / "host.py"
    host.write_text("from panel_framework import tables\n")

    assert find_private_imports([host]) == []


def test_fls_imports_only_public_panel_framework_names() -> None:
    """FLS code imports no panel_framework name outside the module's `__all__`."""
    found = find_private_imports(_python_files())

    assert not found, "private panel_framework imports:\n" + "\n".join(map(str, found))
