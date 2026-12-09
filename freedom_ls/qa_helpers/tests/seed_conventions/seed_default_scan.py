"""AST scan of the QA seed commands for a hardcoded default site."""

import ast
from pathlib import Path

COMMANDS_DIR = Path(__file__).parents[2] / "management" / "commands"
FALLBACK_SITE = "DemoDev"
SITE_PARAM_NAMES = {"site_name", "--site-name", "--site"}
FALLBACK_ORGANISATION_SLUG = "demodev"
ORGANISATION_PARAM_NAMES = {"--organisation-slug", "--org"}


def command_files() -> list[Path]:
    return sorted(
        path for path in COMMANDS_DIR.glob("*.py") if path.name != "__init__.py"
    )


def _is_click_call(node: ast.Call, names: set[str]) -> bool:
    func = node.func
    return isinstance(func, ast.Attribute) and func.attr in names


def _string_args(node: ast.Call) -> set[str]:
    return {
        arg.value
        for arg in node.args
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
    }


def _module_constants_bound_to(tree: ast.Module, literal: str) -> set[str]:
    return {
        target.id
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Constant)
        and node.value.value == literal
        for target in node.targets
        if isinstance(target, ast.Name)
    }


def _is_literal(value: ast.expr, constants: set[str], literal: str) -> bool:
    if isinstance(value, ast.Constant):
        return value.value == literal
    return isinstance(value, ast.Name) and value.id in constants


def _click_defaults_of(path: Path, param_names: set[str], literal: str) -> list[int]:
    tree = ast.parse(path.read_text())
    constants = _module_constants_bound_to(tree, literal)
    lines = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not _is_click_call(node, {"option", "argument"}):
            continue
        if not _string_args(node) & param_names:
            continue
        for keyword in node.keywords:
            if keyword.arg == "default" and _is_literal(
                keyword.value, constants, literal
            ):
                lines.append(node.lineno)
    return lines


def hardcoded_site_defaults(path: Path) -> list[int]:
    """Line numbers of click site options or arguments defaulting to DemoDev."""
    return _click_defaults_of(path, SITE_PARAM_NAMES, FALLBACK_SITE)


def hardcoded_organisation_defaults(path: Path) -> list[int]:
    """Line numbers of click organisation options defaulting to demodev."""
    return _click_defaults_of(
        path, ORGANISATION_PARAM_NAMES, FALLBACK_ORGANISATION_SLUG
    )


def fixed_site_constants(path: Path) -> list[int]:
    """Line numbers of a module-level SITE_NAME bound to DemoDev."""
    tree = ast.parse(path.read_text())
    return [
        node.lineno
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Constant)
        and node.value.value == FALLBACK_SITE
        and any(isinstance(t, ast.Name) and t.id == "SITE_NAME" for t in node.targets)
    ]


def fixed_organisation_constants(path: Path) -> list[int]:
    """Line numbers of a module-level name of any kind bound to demodev."""
    tree = ast.parse(path.read_text())
    return [
        node.lineno
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Constant)
        and node.value.value == FALLBACK_ORGANISATION_SLUG
    ]
