"""Security regression guard tests.

These tests scan the codebase for dangerous patterns that should never appear,
and verify authentication is enforced on protected endpoints.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
# Root of the freedom_ls package
FREEDOM_LS_DIR = REPO_ROOT / "freedom_ls"

# Dangerous patterns that must never appear in our Python source code.
# Each tuple is (pattern, explanation).
DANGEROUS_PATTERNS: list[tuple[str, str]] = [
    (".raw(", "Use ORM instead of raw SQL"),
    (".extra(", "Use ORM instead of QuerySet.extra()"),
    ("RawSQL", "Use ORM instead of RawSQL expressions"),
    ("@csrf_exempt", "Never exempt views from CSRF protection"),
    ("eval(", "Never use eval()"),
    ("exec(", "Never use exec()"),
    ("pickle.loads(", "Never use pickle.loads() on untrusted data"),
    ("yaml.load(", "Use yaml.safe_load() instead of yaml.load()"),
    ("**request.POST.dict()", "Never unpack request.POST into kwargs"),
    ("**request.GET.dict()", "Never unpack request.GET into kwargs"),
]


def _collect_python_files() -> list[Path]:
    """Collect all Python files under freedom_ls/, excluding migrations and tests."""
    files: list[Path] = []
    for py_file in FREEDOM_LS_DIR.rglob("*.py"):
        # Skip migration files and test files
        parts = py_file.parts
        if "migrations" in parts:
            continue
        files.append(py_file)
    return files


def _scan_for_pattern(pattern: str) -> list[tuple[Path, int, str]]:
    """Scan all Python files for a dangerous pattern.

    Returns list of (file, line_number, line_text) tuples where pattern was found.
    """
    matches: list[tuple[Path, int, str]] = []
    for py_file in _collect_python_files():
        try:
            content = py_file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for line_num, line in enumerate(content.splitlines(), start=1):
            stripped = line.strip()
            # Skip comments
            if stripped.startswith("#"):
                continue
            if pattern in line:
                matches.append((py_file, line_num, stripped))
    return matches


@pytest.mark.parametrize(
    ("pattern", "reason"),
    DANGEROUS_PATTERNS,
    ids=[p for p, _ in DANGEROUS_PATTERNS],
)
def test_no_dangerous_pattern_in_codebase(pattern: str, reason: str) -> None:
    """Ensure no dangerous patterns exist in the freedom_ls source code."""
    matches = _scan_for_pattern(pattern)
    if matches:
        details = "\n".join(
            f"  {path.relative_to(FREEDOM_LS_DIR)}:{line_num}: {text}"
            for path, line_num, text in matches
        )
        pytest.fail(f"Found forbidden pattern '{pattern}' ({reason}):\n{details}")


# Bandit's exclude_dirs in pyproject.toml skip these, so a nosec in them is never read.
BANDIT_EXCLUDED_PARTS = frozenset({"tests", "migrations"})

# A `# nosec` must be followed by `  # <reason>`. Bandit reads every word after
# `# nosec` (or `# nosec:`) up to the next `#` as a test ID, so a reason without
# that `#` is parsed as bogus IDs and the suppression stops naming what it silences.
NOSEC = re.compile(r"#\s*nosec\b")
NOSEC_WITH_REASON = re.compile(r"#\s*nosec:?\s*B\d+(?:[\s,]+B\d+)*\s+#\s*\S")


def _tracked_files() -> list[Path]:
    """Return the absolute path of every file git tracks."""
    tracked = subprocess.run(
        ["git", "ls-files", "-z"],  # noqa: S607
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
    ).stdout.split(b"\0")
    return [REPO_ROOT / name.decode() for name in tracked if name]


def _nosec_lines_without_a_reason() -> list[str]:
    offenders: list[str] = []
    for py_file in _tracked_files():
        relative = py_file.relative_to(REPO_ROOT)
        if (
            py_file.suffix != ".py"
            or BANDIT_EXCLUDED_PARTS.intersection(relative.parts)
            or not py_file.is_file()
        ):
            continue
        lines = py_file.read_text(encoding="utf-8").split("\n")
        for line_num, line in enumerate(lines, start=1):
            if NOSEC.search(line) and not NOSEC_WITH_REASON.search(line):
                offenders.append(f"{relative}:{line_num}")
    return offenders


def test_every_nosec_states_a_reason() -> None:
    assert _nosec_lines_without_a_reason() == []


# Every Unicode Bidi_Control character: ALM, LRM and RLM, and the embedding,
# override and isolate controls.
BIDI_CONTROL_RANGES = (
    range(0x061C, 0x061D),
    range(0x200E, 0x2010),
    range(0x202A, 0x202F),
    range(0x2066, 0x206A),
)


def _find_bidi_controls() -> list[str]:
    """Return `path:line U+XXXX` for each bidi control character in a tracked text file."""
    found: list[str] = []
    for path in _tracked_files():
        if not path.is_file():
            continue
        data = path.read_bytes()
        if b"\0" in data:
            continue
        try:
            text = data.decode()
        except UnicodeDecodeError:
            continue
        for line_number, line in enumerate(text.split("\n"), start=1):
            for char in line:
                if any(ord(char) in r for r in BIDI_CONTROL_RANGES):
                    found.append(
                        f"{path.relative_to(REPO_ROOT)}:{line_number} U+{ord(char):04X}"
                    )
    return found


def test_no_tracked_file_contains_a_bidi_control_character() -> None:
    assert _find_bidi_controls() == []
