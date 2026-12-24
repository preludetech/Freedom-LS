#!/usr/bin/env python3
# ruff: noqa: T201
"""Check that a project's units use only the units below them.

The project lists its units once, lowest first, in `pyproject.toml`:

    [tool.layers]
    root = "myproject"                # directory that holds the units; default "."
    order = ["base", "accounts", ["people", "products"], "crm"]
    known_breaches = ["people/merge.py -> crm"]    # optional, only during a cleanup

A unit is a module or package under `root`, named by its dotted path from there
(`people`, `cplib.store`). Units inside one inner list are peers: none may import another.
Because the order is declared, a loop between units cannot pass.

What counts as a link from a file to a unit:

- any import of the unit, at the top of the file or inside a function;
- a string of the form `"<unit>.<Name>"`, such as a model named by its label. The
  unit's last name is used (`people.Person`). `strings = false` turns this off.

Two keys widen this. Both are off unless set:

    label_prefix = "myproject_"       # default ""
    read = ["labels", "dotted", "urls", "templates"]

`label_prefix` is what a project puts before a unit's last name to make its label, so
the string that counts is `"<label_prefix><unit>.<Name>"` (`myproject_people.Person`).

`read` names what else counts. It reads Django's kinds of name:

- `labels`: a whole string that is a label (`myproject_people`), or a label and any
  name, permission names included (`myproject_people.view_person`);
- `dotted`: a whole string that is a dotted path into a unit
  (`myproject.people.models`);
- `urls`: `<unit>:<name>`, in Python and templates;
- `templates`: a tag library, included or extended template, static file or cotton
  component that lives in another unit, named in a template or in a Python string. A
  name the using unit has too is no link, and a name several other units have counts
  as the lowest of them.

With `urls` or `templates` on, the `.html` and `.txt` files under a unit's
`templates/` are read too, comments excepted, and the strings in them count as the
strings in Python do.

Test files, factories and `conftest.py` are held to the same order as the rest of
their unit. Directories named in `skip` (default: `migrations`) are not read.

`prefix` is the dotted name imports use for `root`. It defaults to `root` with dots,
and to nothing when `root` is ".".

`known_breaches` lists `<file> -> <unit>` links that are allowed for now, with the
file path relative to `root`. A listed link that no longer exists fails the check,
so the list only shrinks.

Usage:
    python check_layers.py [PROJECT_ROOT]

Prints one line per problem and exits 1, or prints nothing and exits 0.
Stdlib only. A project may keep a copy of this file beside its tests.
"""

from __future__ import annotations

import ast
import os
import re
import sys
import tomllib
from pathlib import Path
from typing import NamedTuple

ALWAYS_SKIP = {".git", ".venv", "venv", "node_modules", "__pycache__", ".claude"}
READABLE = ("labels", "dotted", "urls", "templates")
LABEL = re.compile(r"(\w+)(?:\.(\w+))?")
DOTTED = re.compile(r"\w+(?:\.\w+)+")
URL_NAME = re.compile(r"(\w+):[\w:-]+")
TEMPLATE_COMMENT = re.compile(
    r"\{%\s*comment\b.*?\{%\s*endcomment\s*%\}|\{#[^\n]*?#\}|<!--.*?-->", re.DOTALL
)
# Names hold no quotes or spaces. Matching only such strings, and leaving the closing
# quote unread, finds a name quoted inside a quoted attribute or after an apostrophe.
QUOTED = re.compile(r"""(["'])([^"'\s]+)(?=\1)""")
LOAD_TAG = re.compile(r"\{%-?\s*load\s+([^%]+?)\s*-?%\}")
COTTON_TAG = re.compile(r"<c-([\w.-]+)")

Target = tuple[int, str, str]  # line number, unit named, what named it


# A NamedTuple, so that a test can load this file without adding it to `sys.modules`.
class Names(NamedTuple):
    """What code may call a unit, and which of those forms the project asks for."""

    labels: dict[str, str]  # a unit's last name -> the unit
    levels: dict[str, int]
    units: list[str]  # longest first
    dotted: str  # what imports put before a unit, with its dot
    label_prefix: str
    strings: bool
    read: set[str]
    # The units that have each template, static file and tag library.
    files: dict[str, set[str]]
    libraries: dict[str, set[str]]


def _levels(order: list[str | list[str]]) -> dict[str, int]:
    levels: dict[str, int] = {}
    for level, entry in enumerate(order):
        for unit in [entry] if isinstance(entry, str) else entry:
            if unit in levels:
                raise ValueError(f"[tool.layers] order lists `{unit}` twice")
            levels[unit] = level
    return levels


def _unit_of(module: str, units: list[str]) -> str | None:
    """The unit a dotted module name belongs to. `units` is longest first."""
    for unit in units:
        if module == unit or module.startswith(unit + "."):
            return unit
    return None


def _imports(node: ast.AST, module: str, is_package: bool) -> list[str]:
    """The dotted names an import statement names, a relative import resolved."""
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if not isinstance(node, ast.ImportFrom):
        return []
    base = node.module or ""
    if node.level:
        package = module.split(".") if is_package else module.split(".")[:-1]
        parent = package[: len(package) - (node.level - 1)]
        base = ".".join([*parent, *([node.module] if node.module else [])])
    return [f"{base}.{alias.name}" for alias in node.names]


def _index(root: Path, names: Names) -> None:
    """Record each unit's templates, static files and tag libraries by the name code
    uses for them."""
    for unit in names.units:
        directory = root / unit.replace(".", "/")
        for folder in ("templates", "static"):
            for path in (directory / folder).rglob("*"):
                if path.is_file():
                    name = path.relative_to(directory / folder).as_posix()
                    names.files.setdefault(name, set()).add(unit)
        for path in (directory / "templatetags").glob("*.py"):
            if path.stem != "__init__":
                names.libraries.setdefault(path.stem, set()).add(unit)


def _owner(owners: set[str], unit: str, names: Names) -> str | None:
    """The unit that `unit` links to by using a name these units have."""
    if not owners or unit in owners:
        return None
    return min(owners, key=lambda owner: (names.levels[owner], owner))


def _string_targets(value: str, unit: str, names: Names) -> list[str]:
    """The units a whole string names."""
    found: list[str | None] = []
    label = LABEL.fullmatch(value)
    if label and label[1].startswith(names.label_prefix):
        model = names.strings and label[2] is not None and label[2][0].isupper()
        if model or "labels" in names.read:
            found.append(names.labels.get(label[1][len(names.label_prefix) :]))
    dotted_path = DOTTED.fullmatch(value) and value.startswith(names.dotted)
    if "dotted" in names.read and dotted_path:
        found.append(_unit_of(value[len(names.dotted) :], names.units))
    if "urls" in names.read and (url := URL_NAME.fullmatch(value)):
        found.append(names.labels.get(url[1]))
    if "templates" in names.read:
        found.append(_owner(names.files.get(value, set()), unit, names))
    return [other for other in found if other]


def _python_targets(
    tree: ast.Module, module: str, is_package: bool, unit: str, names: Names
) -> list[Target]:
    targets: list[Target] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                targets += [
                    (node.lineno, other, f'"{node.value}"')
                    for other in _string_targets(node.value, unit, names)
                ]
            continue
        for name in _imports(node, names.dotted + module, is_package):
            if not name.startswith(names.dotted):
                continue
            other = _unit_of(name[len(names.dotted) :], names.units)
            if other:
                targets.append((node.lineno, other, f"import {name}"))
    return targets


def _template_targets(text: str, unit: str, names: Names) -> list[Target]:
    # A comment keeps its newlines, so the line numbers after it hold.
    text = TEMPLATE_COMMENT.sub(lambda comment: "\n" * comment[0].count("\n"), text)

    def line(match: re.Match[str]) -> int:
        return text.count("\n", 0, match.start()) + 1

    targets: list[Target] = []
    for match in QUOTED.finditer(text):
        targets += [
            (line(match), other, f'"{match[2]}"')
            for other in _string_targets(match[2], unit, names)
        ]
    if "templates" not in names.read:
        return targets
    for match in LOAD_TAG.finditer(text):
        words = match[1].split()
        # `{% load a b from library %}` loads one library, named last.
        for library in words[-1:] if "from" in words else words:
            other = _owner(names.libraries.get(library, set()), unit, names)
            if other:
                targets.append((line(match), other, f"{{% load {library} %}}"))
    for match in COTTON_TAG.finditer(text):
        path = match[1].replace(".", "/")
        owners: set[str] = set()
        for spelling in (path, path.replace("-", "_")):
            for file in (f"cotton/{spelling}.html", f"cotton/{spelling}/index.html"):
                owners |= names.files.get(file, set())
        other = _owner(owners, unit, names)
        if other:
            targets.append((line(match), other, f"<c-{match[1]}>"))
    return targets


def check(project_root: Path) -> list[str]:
    """The problems found, one line each. Empty when the order holds."""
    pyproject = project_root / "pyproject.toml"
    text = pyproject.read_text() if pyproject.is_file() else ""
    config = tomllib.loads(text).get("tool", {}).get("layers")
    if not config:
        return [f"{pyproject}: no [tool.layers] table"]
    root = (project_root / config.get("root", ".")).resolve()
    default_prefix = "" if root == project_root.resolve() else config.get("root", "")
    prefix = config.get("prefix", default_prefix.strip("/").replace("/", "."))
    dotted = f"{prefix}." if prefix else ""
    levels = _levels(config["order"])
    units = sorted(levels, key=len, reverse=True)
    read = set(config.get("read", []))
    if unknown := read - set(READABLE):
        raise ValueError(
            f"[tool.layers] read has `{sorted(unknown)[0]}`: "
            f"it takes {', '.join(READABLE)}"
        )
    names = Names(
        labels={unit.rsplit(".", 1)[-1]: unit for unit in units},
        levels=levels,
        units=units,
        dotted=dotted,
        label_prefix=config.get("label_prefix", ""),
        strings=config.get("strings", True),
        read=read,
        files={},
        libraries={},
    )
    if "templates" in read:
        _index(root, names)
    skip = ALWAYS_SKIP | set(config.get("skip", ["migrations"]))
    known = set(config.get("known_breaches", []))
    parents = {unit.rpartition(".")[0] for unit in units}
    unplaced: set[str] = set()

    problems: list[str] = []
    used: set[str] = set()
    for directory, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in skip)
        for filename in sorted(filenames):
            path = Path(directory) / filename
            relative = path.relative_to(root)
            if filename.endswith(".py"):
                is_package = filename == "__init__.py"
                parts = (
                    relative.parent.parts
                    if is_package
                    else relative.with_suffix("").parts
                )
                module = ".".join(parts)
                unit = _unit_of(module, units)
                if unit is None:
                    # A module or package that sits beside a unit has to be given a
                    # place.
                    for depth in range(1, len(parts) + 1):
                        beside = ".".join(parts[:depth])
                        holds_units = any(u.startswith(beside + ".") for u in units)
                        if ".".join(parts[: depth - 1]) in parents and not holds_units:
                            unplaced.add(beside)
                            break
                    continue
                try:
                    tree = ast.parse(path.read_text(), filename=str(path))
                except SyntaxError as error:
                    problems.append(f"{relative}:{error.lineno}: cannot be parsed")
                    continue
                targets = _python_targets(tree, module, is_package, unit, names)
            elif filename.endswith((".html", ".txt")) and read & {"urls", "templates"}:
                unit = _unit_of(".".join(relative.parent.parts), units)
                if unit is None:
                    continue
                inside = relative.parts[len(unit.split(".")) :]
                if inside[0] != "templates":
                    continue
                targets = _template_targets(path.read_text(), unit, names)
            else:
                continue
            for line, other, what in sorted(set(targets)):
                if other == unit or levels[other] < levels[unit]:
                    continue
                breach = f"{relative.as_posix()} -> {other}"
                if breach in known:
                    used.add(breach)
                    continue
                how = "is beside" if levels[other] == levels[unit] else "is above"
                problems.append(
                    f"{relative}:{line}: `{unit}` uses `{other}`, which {how} it ({what})"
                )
    problems += [
        f"`{name}` is not in the [tool.layers] order: give it a place"
        for name in sorted(unplaced)
    ]
    problems += [
        f"known_breaches: `{breach}` no longer exists: delete the line"
        for breach in sorted(known - used)
    ]
    return problems


def main() -> int:
    if sys.argv[1:2] in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    project_root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    problems = check(project_root)
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
