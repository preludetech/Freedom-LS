"""Rules about extra attempts that hold across the whole code base."""

from __future__ import annotations

import ast
import re
from pathlib import Path

FLS_ROOT = Path(__file__).resolve().parents[3]
ALLOWANCE_SUM = re.compile(r"max_attempts\s*\+")
CHANGING_CALLS = {"update", "bulk_update", "delete", "save"}


def _source_files() -> list[Path]:
    return [
        path
        for path in FLS_ROOT.rglob("*.py")
        if "tests" not in path.relative_to(FLS_ROOT).parts
        and "migrations" not in path.relative_to(FLS_ROOT).parts
    ]


def test_the_allowance_sum_is_written_only_in_the_attempt_rule() -> None:
    offenders = sorted(
        str(path.relative_to(FLS_ROOT))
        for path in _source_files()
        if ALLOWANCE_SUM.search(path.read_text())
    )

    assert offenders == ["learner_progress/attempts.py"]


def _changes_extra_attempts_entries(path: Path) -> list[int]:
    source = path.read_text()
    lines = []
    for node in ast.walk(ast.parse(source)):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in CHANGING_CALLS
        ):
            receiver = ast.get_source_segment(source, node.func.value) or ""
            if "ExtraAttemptEntry" in receiver or "extra_attempt_entries" in receiver:
                lines.append(node.lineno)
    return lines


def test_no_code_updates_or_deletes_an_extra_attempts_entry() -> None:
    offenders = {
        str(path.relative_to(FLS_ROOT)): lines
        for path in _source_files()
        if (lines := _changes_extra_attempts_entries(path))
    }

    assert offenders == {}
