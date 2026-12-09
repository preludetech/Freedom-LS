"""AST scan of the QA seed commands for a hardcoded default site."""

import ast
from pathlib import Path

COMMANDS_DIR = Path(__file__).parent.parent / "management" / "commands"
FALLBACK_SITE = "DemoDev"
SITE_PARAM_NAMES = {"site_name", "--site-name", "--site"}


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


def _module_constants_bound_to_fallback(tree: ast.Module) -> set[str]:
    return {
        target.id
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Constant)
        and node.value.value == FALLBACK_SITE
        for target in node.targets
        if isinstance(target, ast.Name)
    }


def _is_fallback(value: ast.expr, constants: set[str]) -> bool:
    if isinstance(value, ast.Constant):
        return value.value == FALLBACK_SITE
    return isinstance(value, ast.Name) and value.id in constants


def hardcoded_site_defaults(path: Path) -> list[int]:
    """Line numbers of click site options or arguments defaulting to DemoDev."""
    tree = ast.parse(path.read_text())
    constants = _module_constants_bound_to_fallback(tree)
    lines = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not _is_click_call(node, {"option", "argument"}):
            continue
        if not _string_args(node) & SITE_PARAM_NAMES:
            continue
        for keyword in node.keywords:
            if keyword.arg == "default" and _is_fallback(keyword.value, constants):
                lines.append(node.lineno)
    return lines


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
