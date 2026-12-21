import ast
from pathlib import Path

FLS_ROOT = Path(__file__).resolve().parents[3]
PHRASE = "not passed"


def _is_test_or_migration(path: Path) -> bool:
    parts = path.relative_to(FLS_ROOT).parts
    return (
        "tests" in parts
        or "migrations" in parts
        or path.name.startswith("test_")
        or path.name == "conftest.py"
    )


def _docstring_nodes(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(
            node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef
        ):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                ids.add(id(first.value))
    return ids


def _python_file_says_not_passed(path: Path) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings = _docstring_nodes(tree)
    return any(
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
        and PHRASE in node.value.lower()
        for node in ast.walk(tree)
    )


def test_no_learner_copy_says_not_passed() -> None:
    """A failed attempt reads "failed" in every template and string, never "not passed"."""
    offenders: list[str] = []
    for path in sorted(FLS_ROOT.rglob("*")):
        if path.suffix not in {".py", ".html"} or _is_test_or_migration(path):
            continue
        if path.suffix == ".html":
            says_it = PHRASE in path.read_text(encoding="utf-8").lower()
        else:
            says_it = _python_file_says_not_passed(path)
        if says_it:
            offenders.append(str(path.relative_to(FLS_ROOT)))

    assert not offenders, f'"not passed" found in: {offenders}'
