"""Shared checks for the tests that keep a plugin free of names it must not carry."""

from __future__ import annotations

import re
from pathlib import Path

TEXT_SUFFIXES = frozenset({".md", ".py", ".sh", ".js", ".jsx", ".json", ".svg"})


def banned_names(text: str, banned: dict[str, re.Pattern[str]]) -> list[str]:
    return [label for label, pattern in banned.items() if pattern.search(text)]


def text_files(root: Path) -> list[Path]:
    return sorted(
        path
        for path in root.rglob("*")
        if path.is_file()
        and path.suffix in TEXT_SUFFIXES
        and "__pycache__" not in path.parts
    )


def files_naming_a_banned_name(
    root: Path, banned: dict[str, re.Pattern[str]]
) -> dict[str, list[str]]:
    found = {
        path.relative_to(root).as_posix(): banned_names(
            path.read_text(encoding="utf-8"), banned
        )
        for path in text_files(root)
    }
    return {name: labels for name, labels in found.items() if labels}


def assert_no_file_names_a_banned_name(
    root: Path, banned: dict[str, re.Pattern[str]], exceptions: dict[str, str]
) -> None:
    found = files_naming_a_banned_name(root, banned)

    assert {
        name: labels for name, labels in found.items() if name not in exceptions
    } == {}


def assert_every_exception_still_names_one(
    root: Path, banned: dict[str, re.Pattern[str]], exceptions: dict[str, str]
) -> None:
    assert sorted(exceptions) == sorted(
        name for name in files_naming_a_banned_name(root, banned) if name in exceptions
    )
