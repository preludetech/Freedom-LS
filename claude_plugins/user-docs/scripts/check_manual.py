"""Check a user manual directory and print one line per problem.

Usage: check_manual.py <project-root> <manual-dir> [--role-table-audience <folder>]...

The manual is `index.md`, one folder per audience (each with its own `index.md` and task pages),
a `reference` folder (its own `index.md` and the concept pages, each listed in the index of every
audience its front matter names), and an `images` folder. The top `index.md` lists every page,
grouped by topic. Exit 0 when clean, 1 when problems were printed, 2 when the image size limit
is blank, missing or not a number or a flag is bad. A link or image outside the manual directory is a problem. Links and images
inside a fenced code block are not checked. Each `--role-table-audience` names an audience
folder whose task pages must carry the roles table. Standard library only.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

LIMIT_KEY = "Image size limit (KB)"
CONFIG_DIR = ".claude/user-docs"
FRONT_MATTER_KEYS = ["flow", "audience", "url_paths", "source_files", "captured"]
CONCEPT_FRONT_MATTER_KEYS = ["audience", "source_files", "captured"]
CONCEPT_KIND = "concept"
REFERENCE_FOLDER = "reference"
NOT_AUDIENCES = {"images", REFERENCE_FOLDER}
LINK_PATTERN = re.compile(r"(!?)\[[^\]]*\]\(\s*<?([^)\s>]*)>?(?:\s+[^)]*)?\)")
IMAGE_LINE_PATTERN = re.compile(r"!\[[^\]]*\]\([^)]*\)")
CAPTION_PATTERN = re.compile(r"^\*[^*].*\*$")
FENCE_PATTERN = re.compile(r"^\s*(```|~~~)")
EXTERNAL_PATTERN = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|#)")
STEP_PATTERN = re.compile(r"^(\d+)\. (.*)$")
SEE_LINK = r"\(see \[[^\]]*\]\(\s*<?([^)\s>#]+)[^)]*\)\)"
SEE_LINK_PATTERN = re.compile(SEE_LINK)
LINKED_STEP_PATTERN = re.compile(SEE_LINK + r"\.$")
QUOTES = "\"'"
SHARED_PAGE_KEY = "ends_on"
MAX_SHARED_DEPTH = 2
ROLES_HEADING = "## Who can do this"
ROLES_HEADER = "| Role | Can do this |"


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
    """Read the limit from config.local.md, or from config.md when that has none. Exit 2 when blank."""
    for name in ("config.local.md", "config.md"):
        value = config_limit_line(project_root / CONFIG_DIR / name)
        if not value:
            continue
        if not value.isdigit():
            sys.stderr.write(
                f"Error: '{LIMIT_KEY}' is not a whole number in {CONFIG_DIR}/{name}\n"
            )
            sys.exit(2)
        return int(value)
    sys.stderr.write(
        f"Error: '{LIMIT_KEY}' is blank or missing in {CONFIG_DIR}/config.md\n"
    )
    sys.exit(2)


def relative_to_root(path: Path, project_root: Path) -> str:
    return path.relative_to(project_root).as_posix()


def front_matter_lines(text: str) -> list[str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    found: list[str] = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        found.append(line)
    return found


def front_matter(text: str) -> dict[str, str]:
    """Return each top-level front-matter key with the text after its colon."""
    values: dict[str, str] = {}
    for line in front_matter_lines(text):
        key, separator, value = line.partition(":")
        if separator and line and not line[0].isspace():
            values[key.strip()] = unquoted(value.strip())
    return values


def unquoted(value: str) -> str:
    """Return `value` without one pair of matching YAML quotes around it."""
    if len(value) >= 2 and value[0] == value[-1] and value[0] in QUOTES:
        return value[1:-1]
    return value


def names_screen(screen: str, action: str) -> bool:
    """Return whether `action` names `screen` as whole words, ignoring case."""
    pattern = rf"(?<!\w){re.escape(screen.casefold())}(?!\w)"
    return re.search(pattern, action.casefold()) is not None


def front_matter_list(text: str, wanted: str) -> list[str]:
    """Return the `  - item` lines under the top-level key `wanted`."""
    items: list[str] = []
    inside = False
    for line in front_matter_lines(text):
        if line and not line[0].isspace():
            inside = line.partition(":")[0].strip() == wanted
        elif inside and line.strip().startswith("- "):
            items.append(line.strip()[2:].strip())
    return items


def required_front_matter_keys(values: dict[str, str]) -> list[str]:
    if values.get("kind") == CONCEPT_KIND:
        return CONCEPT_FRONT_MATTER_KEYS
    return FRONT_MATTER_KEYS


def outside_code_fences(text: str) -> str:
    """Return `text` with every fenced code block blanked, line numbers unchanged."""
    kept: list[str] = []
    fence = ""
    for line in text.splitlines():
        match = FENCE_PATTERN.match(line)
        if fence:
            if match and match.group(1) == fence:
                fence = ""
            kept.append("")
        elif match:
            fence = match.group(1)
            kept.append("")
        else:
            kept.append(line)
    return "\n".join(kept)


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


@dataclass(frozen=True)
class Step:
    number: str  # the marker as written, so a message can name the step the reader sees
    text: str  # the step's first paragraph, whitespace collapsed
    action: str  # `text` before the "(see [..](..))." tail; equal to `text` when there is none
    target: str | None  # the link a linked step sends the reader through, as written
    see_targets: tuple[
        str, ...
    ]  # every "(see [..](..))" link anywhere in the step, as written

    @property
    def is_one_sentence(self) -> bool:
        return ". " not in self.action


def build_step(number: str, lines: list[str]) -> Step:
    first_paragraph: list[str] = []
    for line in lines:
        if not line.strip():
            break
        first_paragraph.append(line.strip())
    text = " ".join(" ".join(first_paragraph).split())
    # A screenshot under the step means the step is written out in full, so it is never a link.
    has_image = any(IMAGE_LINE_PATTERN.search(line) for line in lines)
    see_targets = tuple(SEE_LINK_PATTERN.findall(" ".join(" ".join(lines).split())))
    tail = None if has_image else LINKED_STEP_PATTERN.search(text)
    if tail is None:
        return Step(number, text, text, None, see_targets)
    return Step(number, text, text[: tail.start()].rstrip(), tail.group(1), see_targets)


def steps(text: str) -> list[Step]:
    """Return each numbered list item that starts at the margin, in page order.

    A step keeps its blank and indented lines, and stops at the first non-blank line
    that does not start with whitespace. `text` has its code fences blanked already.
    """
    found: list[Step] = []
    number: str | None = None
    lines: list[str] = []
    for line in text.splitlines():
        marker = STEP_PATTERN.match(line)
        continues = number is not None and (not line.strip() or line[0].isspace())
        if marker or not continues:
            if number is not None:
                found.append(build_step(number, lines))
            number, lines = (
                (marker.group(1), [marker.group(2)]) if marker else (None, [])
            )
        else:
            lines.append(line)
    if number is not None:
        found.append(build_step(number, lines))
    return found


def audience_of(page: Path, manual_dir: Path) -> str:
    return page.relative_to(manual_dir).parts[0]


def linked_step_problems(
    task_pages: list[Path], manual_dir: Path, project_root: Path
) -> list[str]:
    """Check linked steps against the shared pages they link, and shared pages against each other."""
    found: list[str] = []
    manual_root = manual_dir.resolve()
    by_resolved = {page.resolve(): page for page in task_pages}
    texts = {
        resolved: page.read_text(encoding="utf-8")
        for resolved, page in by_resolved.items()
    }
    ends_on = {
        resolved: value
        for resolved, text in texts.items()
        if (value := front_matter(text).get(SHARED_PAGE_KEY))
    }
    page_steps = {
        resolved: steps(outside_code_fences(text)) for resolved, text in texts.items()
    }

    def shared_targets(resolved: Path) -> list[Path]:
        """Return the existing pages the page's linked steps send the reader through."""
        found_targets = (
            (by_resolved[resolved].parent / step.target).resolve()
            for step in page_steps[resolved]
            if step.target is not None
        )
        return [target for target in found_targets if target in by_resolved]

    def chain_depth(shared: Path, path: tuple[Path, ...] = ()) -> int:
        """Return how many shared pages deep a reader goes from a linked step to `shared`."""
        if shared in path:
            return MAX_SHARED_DEPTH + 1  # a cycle never ends, so it counts as too deep
        return 1 + max(
            (chain_depth(target, (*path, shared)) for target in shared_targets(shared)),
            default=0,
        )

    targeted: set[Path] = set()
    for resolved, page in by_resolved.items():
        label = relative_to_root(page, project_root)
        for position, step in enumerate(page_steps[resolved]):
            if step.target is None:
                for see_target in step.see_targets:
                    if (page.parent / see_target).resolve() in ends_on:
                        targeted.add((page.parent / see_target).resolve())
                        found.append(
                            f"{label}: step {step.number} links shared page {see_target} "
                            "but is not a linked step; end the step at the link"
                        )
                continue
            target = (page.parent / step.target).resolve()
            if target not in by_resolved:
                # A concept page or a missing page: the link check reports a dangling one.
                continue
            targeted.add(target)
            if target not in ends_on:
                # Only a bare linked step needs a shared page. A longer step that ends with a
                # link, such as a missing-permission note, is a cross-reference.
                if position == 0 or step.is_one_sentence:
                    found.append(
                        f"{label}: step {step.number} links {step.target}, which has no ends_on"
                    )
            elif not names_screen(ends_on[target], step.action):
                found.append(
                    f"{label}: step {step.number} links {step.target} "
                    f"but does not name {ends_on[target]}"
                )
        if any(
            chain_depth(target) > MAX_SHARED_DEPTH
            for target in shared_targets(resolved)
        ):
            found.append(f"{label}: shared pages nest more than two deep")

    for shared, shared_page in by_resolved.items():
        if shared not in ends_on:
            continue
        shared_label = relative_to_root(shared_page, project_root)
        if shared not in targeted:
            found.append(f"{shared_label}: no step links this shared page")
        shared_steps = page_steps[shared]
        if not shared_steps or shared_steps[0].target is not None:
            continue
        first = shared_steps[0].text.casefold()
        for other, other_page in by_resolved.items():
            if other == shared or audience_of(other_page, manual_root) != audience_of(
                shared_page, manual_root
            ):
                continue
            found.extend(
                f"{relative_to_root(other_page, project_root)}: step {step.number} "
                f"repeats the first step of {shared_label}; link it instead"
                for step in page_steps[other]
                if step.text.casefold() == first
            )
    return found


def parsed_arguments(arguments: list[str]) -> tuple[Path, Path, list[str]]:
    """Return the project root, the manual directory and the role-table audience folders."""
    parser = argparse.ArgumentParser(prog="check_manual.py", allow_abbrev=False)
    parser.add_argument("project_root", type=Path)
    parser.add_argument("manual_dir", type=Path)
    parser.add_argument(
        "--role-table-audience", action="append", default=[], type=str, metavar="FOLDER"
    )
    parsed = parser.parse_args(arguments)
    return parsed.project_root, parsed.manual_dir, parsed.role_table_audience


def has_roles_table(text: str) -> bool:
    """Return whether the roles heading is followed by the roles table header, outside code."""
    lines = outside_code_fences(text).splitlines()
    for number, line in enumerate(lines):
        if line.strip() != ROLES_HEADING:
            continue
        following = next(
            (" ".join(item.split()) for item in lines[number + 1 :] if item.strip()), ""
        )
        if following == ROLES_HEADER:
            return True
    return False


def roles_table_problems(pages: list[Path], project_root: Path) -> list[str]:
    """Report each of `pages` whose roles heading is missing or has no roles table under it."""
    return [
        f"{relative_to_root(page, project_root)}: lacks the roles table"
        for page in pages
        if not has_roles_table(page.read_text(encoding="utf-8"))
    ]


def audience_folders(manual_dir: Path) -> list[Path]:
    return sorted(
        folder
        for folder in manual_dir.iterdir()
        if folder.is_dir() and folder.name not in NOT_AUDIENCES
    )


def reference_problems(
    manual_dir: Path,
    audiences: list[Path],
    reference_pages: list[Path],
    listed_by_index: dict[Path, set[Path]],
    project_root: Path,
) -> list[str]:
    """Check each reference page is listed where its `audience` says, and nowhere else."""
    found: list[str] = []
    audience_names = {folder.name for folder in audiences}
    reference_index = manual_dir / REFERENCE_FOLDER / "index.md"
    named_by: dict[Path, list[str]] = {}
    for page in reference_pages:
        label = relative_to_root(page, project_root)
        text = page.read_text(encoding="utf-8")
        if front_matter(text).get("kind") != CONCEPT_KIND:
            found.append(
                f"{label}: page in {REFERENCE_FOLDER}/ needs kind: {CONCEPT_KIND}"
            )
        if page.resolve() not in listed_by_index.get(reference_index, set()):
            found.append(f"{label}: not listed in {REFERENCE_FOLDER}/index.md")
        named = front_matter_list(text, "audience")
        named_by[page.resolve()] = named
        for audience in named:
            if audience not in audience_names:
                found.append(f"{label}: audience {audience} is not an audience folder")
            elif page.resolve() not in listed_by_index.get(
                manual_dir / audience / "index.md", set()
            ):
                found.append(f"{label}: not listed in the {audience} index")
    for folder in audiences:
        index = folder / "index.md"
        for target in sorted(listed_by_index.get(index, set())):
            if target in named_by and folder.name not in named_by[target]:
                found.append(
                    f"{relative_to_root(index, project_root)}: lists "
                    f"{target.relative_to(manual_dir.resolve()).as_posix()}, "
                    f"whose audience does not name {folder.name}"
                )
    return found


def problems(
    manual_dir: Path,
    limit_kb: int,
    project_root: Path,
    role_table_audiences: list[str],
) -> list[str]:
    found: list[str] = []
    audiences = audience_folders(manual_dir)
    reference_dir = manual_dir / REFERENCE_FOLDER
    indexes = [manual_dir / "index.md", reference_dir / "index.md"] + [
        folder / "index.md" for folder in audiences
    ]
    task_pages = [
        page
        for folder in audiences
        for page in sorted(folder.rglob("*.md"))
        if page not in indexes
    ]
    reference_pages = [
        page
        for page in (
            sorted(reference_dir.rglob("*.md")) if reference_dir.is_dir() else []
        )
        if page not in indexes
    ]
    pages = task_pages + reference_pages
    images_dir = manual_dir / "images"
    images = sorted(images_dir.rglob("*")) if images_dir.is_dir() else []
    images = [image for image in images if image.is_file()]

    manual_root = manual_dir.resolve()
    linked: set[Path] = set()
    listed_by_index: dict[Path, set[Path]] = {}
    for md_file in [index for index in indexes if index.is_file()] + pages:
        text = outside_code_fences(md_file.read_text(encoding="utf-8"))
        label = relative_to_root(md_file, project_root)
        resolved_targets: set[Path] = set()
        for is_image, target in link_targets(text):
            resolved = (md_file.parent / target).resolve()
            resolved_targets.add(resolved)
            kind = "image" if is_image else "link"
            if not resolved.is_relative_to(manual_root):
                found.append(f"{label}: {kind} leaves the manual: {target}")
            elif not resolved.exists():
                found.append(f"{label}: {kind} does not resolve: {target}")
        linked |= resolved_targets
        listed_by_index[md_file] = resolved_targets
        found.extend(caption_problems(label, text))

    top_index = indexes[0]
    for index in indexes:
        label = relative_to_root(index, project_root)
        if not index.is_file():
            found.append(f"{label}: index is missing")
        elif (
            index != top_index
            and top_index.is_file()
            and index.resolve() not in listed_by_index[top_index]
        ):
            found.append(f"{label}: not listed in index.md")

    for page in task_pages:
        label = relative_to_root(page, project_root)
        if page.resolve() not in listed_by_index.get(page.parent / "index.md", set()):
            found.append(f"{label}: not listed in its audience index")
        if front_matter(page.read_text(encoding="utf-8")).get("kind") == CONCEPT_KIND:
            found.append(f"{label}: concept page belongs in {REFERENCE_FOLDER}/")
    found.extend(
        reference_problems(
            manual_dir, audiences, reference_pages, listed_by_index, project_root
        )
    )
    found.extend(linked_step_problems(task_pages, manual_dir, project_root))
    found.extend(
        roles_table_problems(
            [
                page
                for page in task_pages
                if audience_of(page, manual_root) in role_table_audiences
            ],
            project_root,
        )
    )
    if top_index.is_file():
        found.extend(
            f"{relative_to_root(page, project_root)}: not listed in index.md"
            for page in pages
            if page.resolve() not in listed_by_index[top_index]
        )
    for page in pages:
        label = relative_to_root(page, project_root)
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
    root_argument, manual_argument, role_table_audiences = parsed_arguments(arguments)
    project_root = root_argument.resolve()
    manual_dir = manual_argument.resolve()
    folder_names = {folder.name for folder in audience_folders(manual_dir)}
    for value in role_table_audiences:
        if value not in folder_names:
            sys.stderr.write(
                f"Error: --role-table-audience {value} is not an audience folder\n"
            )
            return 2
    found = problems(
        manual_dir,
        image_size_limit_kb(project_root),
        project_root,
        role_table_audiences,
    )
    for line in found:
        sys.stdout.write(f"{line}\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
