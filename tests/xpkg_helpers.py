"""Shared plumbing for the tests of the extracted-packages plugin scripts."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
XPKG_SCRIPTS = REPO_ROOT / "claude_plugins" / "extracted-packages" / "scripts"


def package_section(name: str, **keys: str | Path) -> str:
    """One `### <name>` block; a keyword's underscores become spaces in the key."""
    lines = [f"### {name}", ""]
    lines += [f"- {key.replace('_', ' ')}: {value}" for key, value in keys.items()]
    return "\n".join(lines) + "\n"


def write_config(project: Path, file_name: str, *sections: str) -> None:
    config_dir = project / ".claude" / "xpkg"
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / file_name).write_text(
        "# Extracted Packages Configuration\n\n## Packages\n\n" + "\n".join(sections)
    )


def make_package_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    (path / "pyproject.toml").write_text("[project]\nname = 'example-package'\n")
    return path
