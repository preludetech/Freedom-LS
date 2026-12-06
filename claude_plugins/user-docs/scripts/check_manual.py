"""Check a user manual directory and print one line per problem.

Usage: check_manual.py <project-root> <manual-dir>

The manual is `index.md`, one folder per audience (each with its own `index.md` and pages), and
an `images` folder. Exit 0 when clean, 1 when problems were printed, 2 when the image size limit
is blank or missing. Standard library only.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

LIMIT_KEY = "Image size limit (KB)"
FRONT_MATTER_KEYS = ["flow", "audience", "url_paths", "source_files", "captured"]
CONCEPT_FRONT_MATTER_KEYS = ["audience", "source_files", "captured"]
CONCEPT_KIND = "concept"
LINK_PATTERN = re.compile(r"(!?)\[[^\]]*\]\(\s*<?([^)\s>]*)>?(?:\s+[^)]*)?\)")
IMAGE_LINE_PATTERN = re.compile(r"!\[[^\]]*\]\([^)]*\)")
CAPTION_PATTERN = re.compile(r"^\*[^*].*\*$")
EXTERNAL_PATTERN = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|#)")


def config_limit_line(config_file: Path) -> str | None:
    """Return the text after the limit key in `config_file`, or None when the key is absent."""
    if not config_file.is_file():
        return None
    prefix = f"- {LIMIT_KEY}:"
    for line in config_file.read_text(encoding="utf-8").splitlines():
        if line.startswith(prefix):
            return line[len(prefix) :].strip()
    return None


def image_size_limit_kb(project_root: Path) -> int:
    """Read the limit from config.local.md, falling back to config.md. Exit 2 when blank."""
    config_dir = project_root / ".claude/user-docs"
    for name in ("config.local.md", "config.md"):
        value = config_limit_line(config_dir / name)
        if value is not None:
            break
    else:
        value = ""
    if not value.isdigit():
        sys.stderr.write(
            f"Error: '{LIMIT_KEY}' is blank or missing in .claude/user-docs/config.md\n"
        )
        sys.exit(2)
    return int(value)


def relative_to_root(path: Path, project_root: Path) -> str:
    return path.relative_to(project_root).as_posix()


def front_matter(text: str) -> dict[str, str]:
    """Return each top-level front-matter key with the text after its colon."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    values: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, separator, value = line.partition(":")
        if separator and not line[0].isspace():
            values[key.strip()] = value.strip()
    return values


def required_front_matter_keys(values: dict[str, str]) -> list[str]:
    if values.get("kind") == CONCEPT_KIND:
        return CONCEPT_FRONT_MATTER_KEYS
    return FRONT_MATTER_KEYS


def link_targets(text: str) -> list[tuple[bool, str]]:
    """Return (is_image, target) for each internal link, without any #fragment."""
    targets: list[tuple[bool, str]] = []
    for match in LINK_PATTERN.finditer(text):
        target = match.group(2)
        if not target or EXTERNAL_PATTERN.match(target):
            continue
        targets.append((match.group(1) == "!", target.split("#", 1)[0]))
    return targets


def caption_problems(label: str, text: str) -> list[str]:
    lines = text.splitlines()
    found: list[str] = []
    for number, line in enumerate(lines, start=1):
        if not IMAGE_LINE_PATTERN.search(line):
            continue
        directly_under = lines[number].strip() if number < len(lines) else ""
        if CAPTION_PATTERN.match(directly_under):
            # With no blank line the caption joins the image's paragraph and renders beside it.
            found.append(f"{label}:{number}: caption needs a blank line above it")
            continue
        following = next((text.strip() for text in lines[number:] if text.strip()), "")
        if not CAPTION_PATTERN.match(following):
            found.append(f"{label}:{number}: image has no caption line under it")
    return found


def audience_folders(manual_dir: Path) -> list[Path]:
    return sorted(
        folder
        for folder in manual_dir.iterdir()
        if folder.is_dir() and folder.name != "images"
    )


def problems(manual_dir: Path, limit_kb: int, project_root: Path) -> list[str]:
    found: list[str] = []
    audiences = audience_folders(manual_dir)
    indexes = [manual_dir / "index.md"] + [folder / "index.md" for folder in audiences]
    pages = [
        page
        for folder in audiences
        for page in sorted(folder.rglob("*.md"))
        if page not in indexes
    ]
    images_dir = manual_dir / "images"
    images = sorted(images_dir.rglob("*")) if images_dir.is_dir() else []
    images = [image for image in images if image.is_file()]

    linked: set[Path] = set()
    listed_by_index: dict[Path, set[Path]] = {}
    for md_file in [index for index in indexes if index.is_file()] + pages:
        text = md_file.read_text(encoding="utf-8")
        label = relative_to_root(md_file, project_root)
        resolved_targets: set[Path] = set()
        for is_image, target in link_targets(text):
            resolved = (md_file.parent / target).resolve()
            resolved_targets.add(resolved)
            if not resolved.exists():
                kind = "image" if is_image else "link"
                found.append(f"{label}: {kind} does not resolve: {target}")
        linked |= resolved_targets
        listed_by_index[md_file] = resolved_targets
        found.extend(caption_problems(label, text))

    for page in pages:
        label = relative_to_root(page, project_root)
        if page.resolve() not in listed_by_index.get(page.parent / "index.md", set()):
            found.append(f"{label}: not listed in its audience index")
        values = front_matter(page.read_text(encoding="utf-8"))
        found.extend(
            f"{label}: front matter lacks {key}"
            for key in required_front_matter_keys(values)
            if key not in values
        )

    for image in images:
        label = relative_to_root(image, project_root)
        if image.resolve() not in linked:
            found.append(f"{label}: no page links this image")
        size_kb = -(-image.stat().st_size // 1024)
        if size_kb > limit_kb:
            found.append(f"{label}: {size_kb} KB is over the {limit_kb} KB limit")
    return found


def main(arguments: list[str]) -> int:
    project_root = Path(arguments[0]).resolve()
    manual_dir = Path(arguments[1]).resolve()
    found = problems(manual_dir, image_size_limit_kb(project_root), project_root)
    for line in found:
        sys.stdout.write(f"{line}\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
