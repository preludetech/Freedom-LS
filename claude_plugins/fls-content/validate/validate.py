# Bundled from freedom_ls/content_engine/validate.py — re-sync via /update_claude_plugin_fls_content
# Patches applied:
#   1. Imports: the FLS `freedom_ls.content_base.schema`, `freedom_ls.content_engine.schema` and
#      `freedom_ls.form_engine.schema` imports → one `from schema import (...)` block
#      (same-directory import; Python puts the script's own dir on sys.path when run as a script
#      via `uv run python .../validate.py`). `freedom_ls.form_engine.units` is not bundled:
#      the local _shuffle_units and _question_count stand in for its shuffle_units and
#      unit_question_counts, and _page_draw_errors calls them.
#   2. Added `if __name__ == "__main__":` entry point: reads a path from sys.argv, calls
#      validate(path), prints human-readable failures on ValueError, exits non-zero on error.
#   3. Fixed stale docstring usage line to the real uv invocation (never bare python/python3).
#   4. _load_allowed_access_types(): resolve the valid Course access types from the repo's
#      .fls-content.yaml, which always lives at the repo root (the current working directory).
#      The file is required: a missing or malformed .fls-content.yaml is a hard error (run
#      /fls-content:init to create it). When the file is present and parses but declares no
#      `access_types` key, a documented shipped base set is used. The vocabulary is injected
#      into schema.ALLOWED_ACCESS_TYPES before validating; the schema module owns no vocabulary
#      of its own. The `ignore:` list is read from the same file, on the same code path: validate()
#      and the __main__ "no content files" check call read_ignore_list(Path.cwd()), so the
#      repo-root file is the only source of both. read_ignore_list is unchanged from the FLS
#      copy; a missing file is already a hard error by the time it runs.
#      Re-apply all patches on every D4 re-sync.
"""
validate that a bunch of markdown files matches the given schema

from the command line run:
    uv run --no-project --with pydantic --with pyyaml --with python-frontmatter --with babel python validate.py /path/to/content/directory_or_item


The path can either be a file or a directory. if it is a directory then recurse over all files and validate each one.
"""

import functools
import itertools
import logging
import os.path
import re
import sys
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Self

import frontmatter
import schema  # Patch 4: module imported so access_types override can rebind ALLOWED_ACCESS_TYPES
import yaml
from pydantic import ValidationError
from schema import (  # Patch 1: same-directory import (was `from .schema import ...`)
    SCHEMAS,
    BaseBaseContentModel,
    Child,
    Condition,
    ContentType,
    Course,
    CoursePart,
    Disturbance,
    Form,
    FormContent,
    FormPage,
    FormQuestion,
    FormStrategy,
    QuestionType,
    Topic,
)

logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp"}


# Lines drawn around the problems in a validation report, for reading in a terminal.
HEADER_RULE = "=" * 80
PROBLEM_RULE = "-" * 80


class ContentProblem(str):
    """One problem's report text, with a `code` naming the fault."""

    code: str

    def __new__(cls, text: str, *, code: str) -> Self:
        problem = super().__new__(cls, text)
        problem.code = code
        return problem


class ContentValidationError(ValueError):
    """Content that cannot be saved. `problems` holds each cross-file problem found."""

    def __init__(self, report: str, problems: Sequence[ContentProblem] = ()) -> None:
        super().__init__(report)
        self.problems = list(problems)


def without_terminal_decoration(report: str) -> str:
    """An error's text without the rules and ❌ marks that suit only a terminal."""
    lines = [
        line.removeprefix("❌ ")
        for line in report.splitlines()
        if line not in (HEADER_RULE, PROBLEM_RULE)
    ]
    return "\n".join(lines).strip()


# Patch 4: the repo config file declaring deployment-specific authoring vocabulary.
_CONFIG_FILENAME = ".fls-content.yaml"

# Patch 4: documented base access-type vocabulary, used ONLY when the repo's .fls-content.yaml
# is present and parses but declares no `access_types` key (a legacy config predating that
# block). This base set mirrors the FLS shipped COURSE_ACCESS_BACKEND (free + application_gated).
# It is a default for the missing-key case, not the universal allowed set — a deployment on a
# different backend declares its own access_types.
_SHIPPED_ACCESS_TYPES: frozenset[str] = frozenset({"free", "application_gated"})


def _load_allowed_access_types() -> None:
    """Inject the valid Course access_config access types into schema.ALLOWED_ACCESS_TYPES.

    The repo's `.fls-content.yaml` always lives at the repo root (the current working
    directory), so it is read directly — never searched for. The file is required: a missing
    or unreadable/malformed config is a hard error (the author must run /fls-content:init).
    When the file is present and parses, its `access_types` list is authoritative; when it
    declares no `access_types` key, the documented shipped base set is used.
    """
    config_path = Path.cwd() / _CONFIG_FILENAME
    if not config_path.is_file():
        raise ValueError(
            f"\n❌ No {_CONFIG_FILENAME} found at the repo root ({Path.cwd()}).\n"
            f"   Run /fls-content:init to create it."
        )
    try:
        with open(config_path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    except (OSError, yaml.YAMLError) as e:
        raise ValueError(
            f"\n❌ Could not read {_CONFIG_FILENAME} at the repo root ({config_path}).\n"
            f"   Fix the file or re-run /fls-content:init.\nError: {e!s}"
        ) from e
    access_types = data.get("access_types") if isinstance(data, dict) else None
    if isinstance(access_types, list) and access_types:
        schema.ALLOWED_ACCESS_TYPES = frozenset(str(t) for t in access_types)
    else:
        schema.ALLOWED_ACCESS_TYPES = _SHIPPED_ACCESS_TYPES


def is_skipped_path(path: Path) -> bool:
    """Whether a file or directory is skipped when scanning for content.

    Names starting with `_` or `.` are skipped, along with everything inside such
    directories.
    """
    return path.name.startswith("_") or path.name.startswith(".")


IGNORED_PROBLEM = (
    "content_save skips this file: it is in the .fls-content.yaml ignore list"
)
IGNORED_FIX = "Remove this entry, or remove the line from ignore: in .fls-content.yaml."

CONFIG_FILE_NAME = ".fls-content.yaml"
_GLOB_CHARACTERS = frozenset("*?[")


def _ignore_entry(entry: object, root: Path) -> Path:
    """One ignore: entry as a resolved key, or ValueError when it is not a plain
    relative path inside the content repo."""
    where = f"{root / CONFIG_FILE_NAME}"
    if not isinstance(entry, str):
        raise ValueError(
            f"\n❌ Invalid ignore entry {entry!r} in {where}\n"
            "Each ignore: entry must be a string path."
        )
    cleaned = entry.removeprefix("./").rstrip("/")
    problem = None
    if not cleaned:
        problem = "it is empty"
    elif cleaned == ".":
        problem = "it names the whole repo"
    elif cleaned.startswith("/"):
        problem = "it is an absolute path"
    elif ".." in cleaned.split("/"):
        problem = "it has a .. component"
    elif _GLOB_CHARACTERS & set(cleaned):
        problem = "wildcards are not supported"
    if problem:
        raise ValueError(
            f"\n❌ Invalid ignore entry {entry!r} in {where}\n"
            f"Problem: {problem}.\n"
            "Write each entry as a file or folder path relative to the repo root."
        )
    return content_key(root / cleaned)


def read_ignore_list(root: Path) -> frozenset[Path]:
    """The paths a content repo's .fls-content.yaml lists under ignore:, as absolute paths.

    No file, or no ignore: key, gives an empty set. The file comes from a checkout, so
    it is parsed with safe_load and can never construct Python objects.
    """
    config_file = root / CONFIG_FILE_NAME
    if not config_file.is_file():
        return frozenset()
    try:
        data = yaml.safe_load(config_file.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ValueError(f"\n❌ Cannot read {config_file}\nError: {e!s}") from e
    if not isinstance(data, dict) or data.get("ignore") is None:
        return frozenset()
    entries = data["ignore"]
    if not isinstance(entries, list):
        raise ValueError(
            f"\n❌ Invalid ignore: in {config_file}\n"
            "ignore: must be a list of strings, each a path relative to the repo root."
        )
    return frozenset(_ignore_entry(entry, root) for entry in entries)


def is_ignored(file_path: Path, ignore: frozenset[Path]) -> bool:
    """Whether the path, or a folder above it, is in the ignore list."""
    if not ignore:
        return False
    # Compared by path component, so ignoring "docs" never ignores "docs-old".
    key = content_key(file_path)
    return key in ignore or any(parent in ignore for parent in key.parents)


def content_key(file_path: Path | str) -> Path:
    """The normalised key every content_by_path entry and lookup uses.

    A path written by an author and a path produced by the directory scan reach
    the same file by different routes, so both have to be resolved before either
    is used as a key.
    """
    return Path(file_path).resolve()


def resolve_author_path(declaring_file: Path | str, author_path: Path | str) -> Path:
    """An author-written path, relative to the file that declares it."""
    return content_key(Path(declaring_file).parent / author_path)


def _visible_entries(directory: Path, ignore: frozenset[Path]) -> Iterator[Path]:
    """The entries of a directory the loader reads, in name order: not skipped by name
    (the same rule as get_all_files) and not ignored."""
    for entry in sorted(directory.iterdir()):
        if not is_skipped_path(entry) and not is_ignored(entry, ignore):
            yield entry


# The directory beside a course file that holds its reference parts.
REFERENCE_DIR_NAME = "reference"


def auto_discovered_children(
    collection_file: Path,
    *,
    ignore: frozenset[Path] = frozenset(),
    is_course: bool = False,
) -> list[Path]:
    """The children a collection without a children: list gets: every content file and
    content directory beside it, in name order, skipping what the directory walk skips
    and what the ignore list names, course_categories.yaml and articles. A course also
    skips its reference directory. Resolved keys, as the loader stores them."""
    found: list[Path] = []
    for item in _visible_entries(collection_file.parent, ignore):
        # A course's reference parts are attached by its reference: list, never as
        # children. Skipped before anything in it is read, so a broken file there
        # cannot fail the course.
        if is_course and item.is_dir() and item.name == REFERENCE_DIR_NAME:
            continue
        if item.is_file() and item.suffix in [".md", ".yaml", ".yml"]:
            if item != collection_file:
                # A loose course_categories.yaml in a course directory belongs at the
                # repo root, so it is never adopted as a child. An article is loaded in
                # its own pass and is never a collection child.
                parsed = parse_single_file(item)
                if parsed and parsed[0].content_type in (
                    ContentType.COURSE_CATEGORIES,
                    ContentType.ARTICLE,
                ):
                    continue
                found.append(content_key(item))
        elif item.is_dir():
            # A subdirectory is either a child collection/form (form.md/course.md/
            # part.yaml) or a topic directory (content.md). Collection and form roles
            # take priority because a COURSE_PART directory also contains topic files.
            collection_child: Path | None = None
            topic_file: Path | None = None
            for f in _visible_entries(item, ignore):
                if not (f.is_file() and f.suffix in [".md", ".yaml", ".yml"]):
                    continue
                parsed = parse_single_file(f)
                if not parsed:
                    continue
                content_type = parsed[0].content_type
                if content_type in (ContentType.COURSE_CATEGORIES, ContentType.ARTICLE):
                    continue
                if content_type in (
                    ContentType.FORM,
                    ContentType.COURSE,
                    ContentType.COURSE_PART,
                ):
                    collection_child = f
                    break
                if (
                    content_type in (ContentType.TOPIC, ContentType.ACTIVITY)
                    and topic_file is None
                ):
                    topic_file = f
            main_file = collection_child or topic_file
            if main_file:
                found.append(content_key(main_file))
    return found


def is_loader_skipped(
    file_path: Path, base_path: Path, *, ignore: frozenset[Path] = frozenset()
) -> bool:
    """Whether the directory walk from base_path leaves this file out.

    Only the directories between base_path and the file count, so a base_path
    that itself sits under a skipped name is still walked.
    """
    if file_path.name in ("README.md", "CLAUDE.md") or file_path.name.endswith("~"):
        return True
    if is_skipped_path(file_path) or is_ignored(file_path, ignore):
        return True
    try:
        relative_path = file_path.relative_to(base_path)
    except ValueError:
        return False
    return any(
        parent.name and is_skipped_path(parent) for parent in relative_path.parents
    )


def get_all_files(path: Path, *, ignore: frozenset[Path] = frozenset()) -> list[Path]:
    """
    if path points to a regular file, then return it

    if path is a directory, then recursively find all the files inside it, and return a list of paths

    don't include any files that:
    - are named README.md
    - have names starting with an _ or .
    - are included in directories with names starting with an _ or . (recursive)
    - are in the ignore list, or inside a folder in it
    """

    if path.is_file():
        return [] if is_ignored(path, ignore) else [path]
    elif path.is_dir():
        # Recursively find all files, excluding those that match skip criteria
        return sorted(
            [
                f
                for f in path.rglob("*")
                if f.is_file() and not is_loader_skipped(f, path, ignore=ignore)
            ]
        )
    else:
        return []


def split_yaml_documents(content: str) -> list[str]:
    """Split a multi-document YAML string on its `---` separator lines.

    Only a `---` on a line of its own separates documents; the same three
    characters inside a value (an em dash typed as `---` in a description)
    are prose and stay put. A bare `content.split("---")` cut those values in
    half on both read and write, which is why the reader and every uuid
    writer in content_save share this.

    Returns each document stripped, with empty documents dropped.
    """
    return [
        section.strip()
        for section in re.split(r"^---[ \t]*$", content, flags=re.MULTILINE)
        if section.strip()
    ]


def validate_yaml_section(data, path, section_num=None):
    """
    Validate a single YAML section/document.

    Args:
        data: The parsed YAML data (dict)
        path: The file path being validated
        section_num: Optional section number for error messages

    Returns:
        The validated model instance
    """
    section_label = f"section {section_num} of " if section_num else ""

    if not isinstance(data, dict):
        raise ValueError(f"YAML {section_label}{path} is not a valid object")

    # Get the content_type field, and figure out which model to use
    content_type = data.get("content_type")

    if content_type is None:
        raise ValueError(f"No content_type field found in {section_label}{path}")

    model = SCHEMAS.get(content_type)
    if model is None:
        raise ValueError(
            f"Unknown content_type '{content_type}' in {section_label}{path}"
        )

    # Inject the file path into the data
    data["file_path"] = path

    # Use pydantic to validate the data structure and return the instance
    try:
        return model.model_validate(data)
    except ValidationError as e:
        # Build a user-friendly error message
        location = f"{section_label}{path}"
        error_lines = [f"\n❌ Validation failed in {location}"]
        error_lines.append(f"Content type: {content_type}")
        error_lines.append("\nErrors found:")

        for error in e.errors():
            field_path = " -> ".join(str(loc) for loc in error["loc"])
            message = error["msg"]

            # Format the error in a user-friendly way
            error_lines.append(f"  • Field: {field_path}")
            error_lines.append(f"    Problem: {message}")

            # Show the actual value if available
            if "input" in error:
                error_lines.append(f"    Given value: {error['input']}")

            error_lines.append("")  # Blank line between errors

        raise ValueError("\n".join(error_lines)) from e


def parse_yaml_file(path):
    """
    Parse and validate a .yaml or .yml file.
    Each file can contain multiple YAML documents separated by ---

    Returns:
        list: List of validated pydantic model instances
    """
    try:
        with open(path, encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError as e:
        raise ValueError(f"\n❌ File not found: {path}") from e
    except PermissionError as e:
        raise ValueError(f"\n❌ Permission denied when reading: {path}") from e
    except UnicodeDecodeError as e:
        raise ValueError(
            f"\n❌ File encoding error in {path}\n"
            f"The file is not valid UTF-8. Please ensure it's saved with UTF-8 encoding."
        ) from e
    except Exception as e:
        raise ValueError(f"\n❌ Error reading file {path}: {e!s}") from e

    # Split content by --- to get individual YAML documents
    sections = split_yaml_documents(content)

    if not sections:
        raise ValueError(f"\n❌ No YAML content found in {path}")

    results = []
    first_model = None

    # Validate each YAML document
    for idx, section in enumerate(sections, start=1):
        try:
            data = yaml.safe_load(section)
        except yaml.YAMLError as e:
            # Build a user-friendly error message for YAML parsing errors
            section_label = f"section {idx} of " if len(sections) > 1 else ""
            error_lines = [f"\n❌ YAML parsing failed in {section_label}{path}"]
            error_lines.append(f"\nYAML Error: {e!s}")

            # Show a preview of the problematic section (first 5 lines)
            section_preview = "\n".join(section.split("\n")[:5])
            error_lines.append("\nSection preview:")
            error_lines.append(section_preview)
            if len(section.split("\n")) > 5:
                error_lines.append("...")

            raise ValueError("\n".join(error_lines)) from e

        if first_model:
            data["content_type"] = data.get(
                "content_type", first_model.derive_content_type(data)
            )

        current_model = validate_yaml_section(
            data, path, section_num=idx if len(sections) > 1 else None
        )
        results.append(current_model)
        first_model = first_model or current_model

    return results


def parse_markdown_file(path):
    """
    Parse and validate a markdown file's YAML frontmatter.

    Returns:
        list: List containing a single validated pydantic model instance
    """
    # Load the yaml frontmatter
    try:
        post = frontmatter.load(path)
    except FileNotFoundError as e:
        raise ValueError(f"\n❌ File not found: {path}") from e
    except PermissionError as e:
        raise ValueError(f"\n❌ Permission denied when reading: {path}") from e
    except yaml.YAMLError as e:
        raise ValueError(
            f"\n❌ YAML frontmatter parsing failed in {path}\n"
            f"\nYAML Error: {e!s}\n"
            f"\nPlease check the frontmatter section at the top of your markdown file."
        ) from e
    except UnicodeDecodeError as e:
        raise ValueError(
            f"\n❌ File encoding error in {path}\n"
            f"The file is not valid UTF-8. Please ensure it's saved with UTF-8 encoding."
        ) from e
    except Exception as e:
        raise ValueError(
            f"\n❌ Error reading markdown file {path}\nError: {e!s}"
        ) from e

    data = post.metadata

    # Include the markdown content
    data["content"] = post.content

    # Validate the frontmatter
    model = validate_yaml_section(data, path)
    return [model]


def parse_single_file(path):
    """
    Parse and validate a single file based on its extension.
    - .yaml/.yml files: parse each YAML document (separated by ---)
    - .md files: parse the frontmatter

    Returns:
        list: List of validated pydantic model instances
    """
    if path.suffix in [".yaml", ".yml"]:
        return parse_yaml_file(path)
    else:
        return parse_markdown_file(path)


def validate_yaml_file(path):
    """
    Validate a .yaml or .yml file.
    Each file can contain multiple YAML documents separated by ---
    """
    try:
        results = parse_yaml_file(path)
        logger.info(
            f"✓ {path} validated successfully ({len(results)} section{'s' if len(results) > 1 else ''})"
        )
    except ValueError:
        # Re-raise ValueError as-is (already has user-friendly message)
        raise
    except Exception as e:
        logger.error(f"Unexpected error while validating {path}: {e!s}")
        raise


def validate_markdown_file(path):
    """
    Validate a markdown file's YAML frontmatter.
    """
    try:
        parse_markdown_file(path)
        logger.info(f"✓ {path} validated successfully")
    except ValueError:
        # Re-raise ValueError as-is (already has user-friendly message)
        raise
    except Exception as e:
        logger.error(f"Unexpected error while validating {path}: {e!s}")
        raise


def validate_single_file(path):
    """
    Validate a single file based on its extension.
    - .yaml/.yml files: validate each YAML document (separated by ---)
    - .md files: validate the frontmatter
    """
    if path.suffix in [".yaml", ".yml"]:
        validate_yaml_file(path)
    else:
        validate_markdown_file(path)


def _category_reference_error(
    file_path: Path,
    header: str,
    field: str,
    problem: str,
    given_value: str,
    declared: dict[str, Path],
    fix: str,
    list_label: str = "Categories declared in this repo",
    *,
    code: str,
) -> ContentProblem:
    """Build the course-side category error block.

    Shared by the four checks in `validate_category_references` that report a
    course's `categories`/`dashboard_category` against the declared set:
    unknown slug in `categories`, unknown `dashboard_category`,
    `dashboard_category` outside the course's own `categories`, and a missing
    `dashboard_category` with two or more `categories`.
    """
    lines = [f"\n❌ {header} in {file_path}", "Content type: COURSE", ""]
    lines.append(f"  • Field: {field}")
    lines.append(f"    Problem: {problem}")
    lines.append(f"    Given value: {given_value!r}")
    lines.append("")

    if declared:
        declaring_files = sorted(
            {str(declaring_path) for declaring_path in declared.values()}
        )
        lines.append(f"    {list_label} ({', '.join(declaring_files)}):")
        for slug in sorted(declared):
            lines.append(f"      {slug}")
    else:
        lines.append(f"    {list_label}: none")

    lines.append("")
    lines.append(f"    {fix}")
    return ContentProblem("\n".join(lines), code=code)


def validate_category_references(all_parsed: list) -> list[ContentProblem]:
    """Resolve every course's category references against the declared set.

    `validate()`'s per-file pass validates each file in isolation and can't
    see whether a slug a course names is actually declared anywhere -- a
    `course_categories.yaml` appearing later in the sorted file walk than the
    courses that reference it still has to satisfy them. This pass runs once
    every file's parsed items are available, so file order doesn't matter.

    Returns every error found, never just the first, so an author with five
    typos gets five lines rather than five runs.
    """
    errors: list[ContentProblem] = []

    declarations = [
        item
        for item in all_parsed
        if item.content_type == ContentType.COURSE_CATEGORIES
    ]

    if len(declarations) > 1:
        declaring_files = ", ".join(str(d.file_path) for d in declarations)
        errors.append(
            ContentProblem(
                f"\n❌ Multiple COURSE_CATEGORIES declarations found: {declaring_files}. "
                "A content repo may declare its categories only once.",
                code="multiple_category_declarations",
            )
        )

    declared: dict[str, Path] = {}
    for declaration in declarations:
        for entry in declaration.categories:
            declared.setdefault(entry.slug, declaration.file_path)

    collection_dirs = {
        item.file_path.parent
        for item in all_parsed
        if item.content_type in (ContentType.COURSE, ContentType.COURSE_PART)
    }
    for declaration in declarations:
        if set(declaration.file_path.parents) & collection_dirs:
            errors.append(
                ContentProblem(
                    f"\n❌ COURSE_CATEGORIES declaration inside a course directory: "
                    f"{declaration.file_path}. Move it to the repo root.",
                    code="category_declaration_in_course",
                )
            )

    unknown_fix = (
        "Fix the slug, or add an entry declaring it in course_categories.yaml."
    )

    for item in all_parsed:
        if item.content_type != ContentType.COURSE:
            continue

        for index, slug in enumerate(item.categories):
            if slug not in declared:
                errors.append(
                    _category_reference_error(
                        item.file_path,
                        header="Unknown category",
                        field=f"categories[{index}]",
                        problem="no category is declared with this slug in this content repo",
                        given_value=slug,
                        declared=declared,
                        fix=unknown_fix,
                        code="unknown_category",
                    )
                )

        dashboard_category = item.dashboard_category
        if dashboard_category:
            if dashboard_category not in declared:
                errors.append(
                    _category_reference_error(
                        item.file_path,
                        header="Unknown category",
                        field="dashboard_category",
                        problem="no category is declared with this slug in this content repo",
                        given_value=dashboard_category,
                        declared=declared,
                        fix=unknown_fix,
                        code="unknown_dashboard_category",
                    )
                )
            elif dashboard_category not in item.categories:
                errors.append(
                    _category_reference_error(
                        item.file_path,
                        header="dashboard_category not in categories",
                        field="dashboard_category",
                        problem=(
                            f"'{dashboard_category}' is not one of this course's "
                            f"categories {sorted(item.categories)}: the dashboard "
                            "category has to be one the course belongs to"
                        ),
                        given_value=dashboard_category,
                        declared=declared,
                        fix="Add it to categories, or change dashboard_category to one already listed there.",
                        code="dashboard_category_not_in_categories",
                    )
                )
        elif len(item.categories) >= 2:
            candidates = {
                slug: declared.get(slug, item.file_path) for slug in item.categories
            }
            errors.append(
                _category_reference_error(
                    item.file_path,
                    header="dashboard_category is required",
                    field="dashboard_category",
                    problem=(
                        "this course belongs to two or more categories, so "
                        "dashboard_category must name which one the dashboard uses"
                    ),
                    given_value="(not set)",
                    declared=candidates,
                    fix="Set dashboard_category to one of the candidates listed above.",
                    list_label="Candidates",
                    code="dashboard_category_required",
                )
            )

    return errors


_WIDGET_TAG_PATTERN = re.compile(
    r'<c-(article-link|article-card|course-card)\b[^>]*?\bpath="([^"]*)"'
)

_ARTICLE_WIDGETS = {"article-link", "article-card"}


def _reference_error(
    file_path: Path,
    content_type: ContentType,
    field: str,
    path: str,
    problem: str,
    fix: str,
    header: str = "Broken widget reference",
    resolved: Path | None = None,
    *,
    code: str,
) -> ContentProblem:
    """Build the error block for a path that does not resolve.

    Same header/field/problem/given-value/fix layout as
    `_category_reference_error`, without its declared-list section. A
    `resolved` path adds a line under the given value, so the path as written
    and as resolved both show.
    """
    lines = [
        f"\n❌ {header} in {file_path}",
        f"Content type: {content_type}",
        "",
        f"  • Field: {field}",
        f"    Problem: {problem}",
        f"    Given value: {path!r}",
    ]
    if resolved is not None:
        lines.append(f"    Resolved to: {resolved}")
    lines += ["", f"    {fix}"]
    return ContentProblem("\n".join(lines), code=code)


def validate_widget_references(all_parsed: list) -> list[ContentProblem]:
    """Check every widget `path` in a body against the parsed content files.

    Paths resolve relative to the file holding the widget. Also reports two
    article files, or two course files, that resolve to the same slug, since both
    would claim one URL.
    """
    errors: list[ContentProblem] = []
    by_path = {os.path.normpath(item.file_path): item for item in all_parsed}

    for item in all_parsed:
        body = getattr(item, "content", None)
        if not body:
            continue
        for widget, path in _WIDGET_TAG_PATTERN.findall(body):
            field = f"c-{widget} path"
            target = by_path.get(os.path.normpath(item.file_path.parent / path))
            if target is None:
                errors.append(
                    _reference_error(
                        item.file_path,
                        item.content_type,
                        field,
                        path,
                        problem="no content file at this path",
                        fix="Fix the path. It is relative to this file and must end in the target's file name.",
                        code="widget_target_missing",
                    )
                )
            elif (
                widget in _ARTICLE_WIDGETS
                and target.content_type != ContentType.ARTICLE
            ):
                errors.append(
                    _reference_error(
                        item.file_path,
                        item.content_type,
                        field,
                        path,
                        problem=f"this file is a {target.content_type}, not an ARTICLE",
                        fix="Point the widget at an ARTICLE file.",
                        code="widget_target_not_article",
                    )
                )
            elif widget == "course-card" and target.content_type != ContentType.COURSE:
                errors.append(
                    _reference_error(
                        item.file_path,
                        item.content_type,
                        field,
                        path,
                        problem=f"this file is a {target.content_type}, not a COURSE",
                        fix="Point the widget at a COURSE file.",
                        code="widget_target_not_course",
                    )
                )

    for content_type, noun in (
        (ContentType.ARTICLE, "article"),
        (ContentType.COURSE, "course"),
    ):
        files_by_slug: dict[str, list[Path]] = {}
        for item in all_parsed:
            # A course file may leave its slug out; content_save derives one.
            if item.content_type == content_type and item.slug is not None:
                files_by_slug.setdefault(item.slug, []).append(item.file_path)
        for slug, files in sorted(files_by_slug.items()):
            if len(files) > 1:
                errors.append(
                    ContentProblem(
                        f"\n❌ Duplicate {noun} slug '{slug}': "
                        f"{', '.join(str(f) for f in files)}. "
                        "Give one of them a different slug.",
                        code=f"duplicate_{noun}_slug",
                    )
                )

    return errors


_DUE_DATE_CHILD_TYPES = frozenset({ContentType.TOPIC, ContentType.FORM})
_placement_error = functools.partial(
    _reference_error, header="Invalid due date placement"
)


def _direct_entry_errors(
    item: Course | CoursePart, index: int, entry: Child, target: BaseBaseContentModel
) -> list[ContentProblem]:
    """A due date belongs to a topic or form placement."""
    if entry.holds_due_value() and target.content_type not in _DUE_DATE_CHILD_TYPES:
        return [
            _placement_error(
                item.file_path,
                item.content_type,
                f"children[{index}]",
                str(entry.path),
                problem=f"a due date on a {target.content_type} placement",
                fix="Only a TOPIC or FORM placement takes due keys or no_due_date.",
                code="due_date_on_wrong_type",
            )
        ]
    return []


def collection_children(
    collection: Course | CoursePart, *, ignore: frozenset[Path] = frozenset()
) -> list[tuple[Path, Child | None]]:
    """The collection's children as (resolved key, entry) pairs: the listed entries, else
    the auto-discovered files, which have no entry. The one rule for what a collection
    holds, shared by the validator and the loader so the two never disagree. The ignore
    list only narrows auto-discovery: every listed entry is kept, and an ignored one is
    reported by validate_children_lists."""
    if collection.children:
        return [
            (resolve_author_path(collection.file_path, child.path), child)
            for child in collection.children
        ]
    return [
        (path, None)
        for path in auto_discovered_children(
            collection.file_path,
            ignore=ignore,
            is_course=isinstance(collection, Course),
        )
    ]


def _shown_relative_to(path: Path, directory: Path) -> str:
    """A resolved key as an author would write it under the part's directory."""
    base = content_key(directory)
    return str(path.relative_to(base)) if path.is_relative_to(base) else str(path)


# A child named twice in one children: list, top-level or nested.
_NAMED_TWICE = {
    "problem": "this child is named twice",
    "fix": "Name each child once.",
    "code": "child_repeated",
}


def _repeated_indices(paths: Sequence[Path]) -> set[int]:
    """The positions whose path already appeared earlier in the list."""
    seen: set[Path] = set()
    repeated: set[int] = set()
    for index, path in enumerate(paths):
        if path in seen:
            repeated.add(index)
        seen.add(path)
    return repeated


class _ParsedByPath:
    """The parsed items by resolved key, reaching outside the validated path when an entry
    does. A course may place a part from a sibling directory; validating the course's
    directory alone must still check the part's nested list, so a key not parsed in this
    run is parsed from disk on first use. A file that does not exist, or does not parse,
    gives None: the unknown-child check and the file's own validation own those."""

    def __init__(
        self,
        all_parsed: Sequence[BaseBaseContentModel],
        *,
        ignore: frozenset[Path] = frozenset(),
    ) -> None:
        self._ignore = ignore
        self._items = {content_key(item.file_path): item for item in all_parsed}
        self._read: set[Path] = set()
        self._children: dict[Path, list[Path]] = {}

    def get(self, key: Path) -> BaseBaseContentModel | None:
        if key not in self._items and key not in self._read:
            self._read.add(key)
            if key.is_file():
                try:
                    parsed = parse_single_file(key)
                except ValueError:
                    parsed = []
                # The last document wins, as it does in __init__ and in the loader.
                for item in parsed:
                    self._items[content_key(item.file_path)] = item
        return self._items.get(key)

    def was_read_from_disk(self, key: Path) -> bool:
        """Whether the key sits outside the validated path, so get() read it itself."""
        return key in self._read

    def children_of(self, part: CoursePart) -> list[Path]:
        """The part's children as resolved keys, listed or auto-discovered. Auto-discovery
        parses every file beside the part, so the walk happens once per part however many
        courses place it. Raises ValueError when a file beside the part does not parse."""
        key = content_key(part.file_path)
        if key not in self._children:
            self._children[key] = [
                path for path, _ in collection_children(part, ignore=self._ignore)
            ]
        return self._children[key]


def _nested_list_errors(
    item: Course | CoursePart,
    index: int,
    entry: Child,
    target: BaseBaseContentModel,
    by_path: _ParsedByPath,
) -> list[ContentProblem]:
    """A nested children: list belongs on a course's placement of a part and names the
    part's topics and forms, each once."""
    field = f"children[{index}].children"
    error = functools.partial(_placement_error, item.file_path, item.content_type)
    if isinstance(item, CoursePart):
        return [
            error(
                field,
                str(entry.path),
                problem="a nested children: list in a part.yaml entry",
                fix="Set the part's child dates in part.yaml's own children: list.",
                code="nested_list_in_part",
            )
        ]
    if not isinstance(target, CoursePart):
        return [
            error(
                field,
                str(entry.path),
                problem=f"a nested children: list on a {target.content_type} placement",
                fix="Only a placed part takes a nested children: list.",
                code="nested_list_on_non_part",
            )
        ]
    # The part may sit outside the validated path, where the per-file pass never saw its
    # siblings, so a file that does not parse is reported here rather than lost.
    try:
        part_children = by_path.children_of(target)
    except ValueError as e:
        return [
            error(
                field,
                str(entry.path),
                problem=f"a file beside the part does not parse: {e}",
                fix="Fix that file first.",
                code="unparsable_file_beside_part",
            )
        ]
    known = set(part_children)
    listed = ", ".join(
        _shown_relative_to(p, target.file_path.parent) for p in part_children
    )
    errors: list[ContentProblem] = []
    nested_entries = entry.children or []
    resolved_paths = [
        resolve_author_path(target.file_path, nested.path) for nested in nested_entries
    ]
    repeated = _repeated_indices(resolved_paths)
    for nested_index, (nested, resolved) in enumerate(
        zip(nested_entries, resolved_paths, strict=True)
    ):
        nested_field = f"{field}[{nested_index}]"
        child = by_path.get(resolved)
        if resolved not in known:
            errors.append(
                error(
                    nested_field,
                    str(nested.path),
                    problem="the part has no child at this path",
                    fix=(
                        f"The part's children are: {listed}. "
                        "Paths are relative to the part's directory."
                    ),
                    code="nested_child_unknown",
                )
            )
        elif child is not None and child.content_type not in _DUE_DATE_CHILD_TYPES:
            errors.append(
                error(
                    nested_field,
                    str(nested.path),
                    problem=f"this child is a {child.content_type}",
                    fix="Name the part's topics and forms.",
                    code="nested_child_wrong_type",
                )
            )
        elif nested_index in repeated:
            errors.append(error(nested_field, str(nested.path), **_NAMED_TWICE))
    return errors


def validate_children_lists(
    all_parsed: Sequence[BaseBaseContentModel],
    *,
    ignore: frozenset[Path] = frozenset(),
) -> list[ContentProblem]:
    """Check that no course or part names the same child twice in its children: list.

    The loader keeps one row per child of a collection, so a second entry would silently
    replace the first's order and dates. Paths are resolved the way the loader resolves
    them, so two spellings of one file count as one child. An entry naming an ignored
    path is an error too: content_save would skip the file it names.
    """
    errors: list[ContentProblem] = []
    for item in all_parsed:
        if not isinstance(item, (Course, CoursePart)):
            continue
        entries = item.children or []
        repeated = _repeated_indices(
            [resolve_author_path(item.file_path, entry.path) for entry in entries]
        )
        errors.extend(
            _reference_error(
                item.file_path,
                item.content_type,
                f"children[{index}]",
                str(entries[index].path),
                _NAMED_TWICE["problem"],
                _NAMED_TWICE["fix"],
                header="Invalid children list",
                code=_NAMED_TWICE["code"],
            )
            for index in sorted(repeated)
        )
        errors.extend(
            _reference_error(
                item.file_path,
                item.content_type,
                f"children[{index}]",
                str(entry.path),
                IGNORED_PROBLEM,
                IGNORED_FIX,
                header="Invalid children list",
                code="child_ignored",
            )
            for index, entry in enumerate(entries)
            if is_ignored(resolve_author_path(item.file_path, entry.path), ignore)
        )
    return errors


_reference_list_error = functools.partial(
    _reference_error, header="Invalid reference list"
)
_PART_NAMED_TWICE = {
    "problem": "this part is named twice",
    "fix": "Name each part once.",
    "code": "part_repeated",
}


def _learning_path_keys(course: Course, ignore: frozenset[Path]) -> set[Path]:
    try:
        return {path for path, _ in collection_children(course, ignore=ignore)}
    except ValueError:
        # Auto-discovery met a file that does not parse. That file's own validation
        # reports it, and the loader stops on it, so the overlap check is skipped.
        return set()


def _reference_part_errors(
    error: Callable[..., ContentProblem], part: CoursePart, by_path: _ParsedByPath
) -> list[ContentProblem]:
    """A reference part holds topics, and nothing in it carries a due date."""
    # The part may sit outside the validated path, where the per-file pass never saw its
    # siblings, so a file that does not parse is reported here rather than raised.
    try:
        children = by_path.children_of(part)
    except ValueError as e:
        return [
            error(
                problem=f"a file beside the part does not parse: {e}",
                fix="Fix that file first.",
                code="unparsable_file_beside_part",
            )
        ]
    errors: list[ContentProblem] = []
    for key in children:
        child = by_path.get(key)
        shown = _shown_relative_to(key, part.file_path.parent)
        if child is None:
            # Inside the validated path the unknown-child check and the file's own
            # validation report this. Nothing else looks at a part outside it.
            if by_path.was_read_from_disk(content_key(part.file_path)):
                errors.append(
                    error(
                        problem=f"the part's child {shown} is missing or does not parse",
                        fix="Fix the part's children: list or that file first.",
                        code="reference_child_missing",
                    )
                )
            continue
        if child.content_type != ContentType.TOPIC:
            errors.append(
                error(
                    problem=f"the part's child {shown} is a {child.content_type}",
                    fix="A reference part holds topics only.",
                    code="reference_child_not_topic",
                )
            )
        elif isinstance(child, Topic) and child.sets_a_due_key():
            errors.append(
                error(
                    problem=f"the part's topic {shown} sets a due date",
                    fix="Remove the due keys from the topic file; reference material has no deadline.",
                    code="reference_topic_due_date",
                )
            )
    errors.extend(
        error(
            problem=f"the part's children: entry {entry.path} sets a due date",
            fix="Remove the due keys from part.yaml; reference material has no deadline.",
            code="reference_entry_due_date",
        )
        for entry in part.children or []
        if entry.sets_a_due_key()
    )
    errors.extend(
        error(
            problem=(
                f"the part's children: entry {entry.path} carries no_due_date, "
                "which a reference part does not need"
            ),
            fix="Remove no_due_date from part.yaml; reference material has no deadline.",
            code="reference_entry_no_due_date",
        )
        for entry in part.children or []
        if entry.no_due_date
    )
    return errors


def _unlisted_reference_part_errors(
    course: Course, attached: set[Path], ignore: frozenset[Path]
) -> list[ContentProblem]:
    """Auto-discovery skips the course's reference directory, so a part there that
    neither list names is loaded but belongs to nothing, and nothing else would say
    so. `attached` holds the keys the course's reference: and children: lists name."""
    course_dir = content_key(course.file_path).parent
    return [
        _reference_list_error(
            course.file_path,
            course.content_type,
            "reference",
            str(part_file.relative_to(course_dir)),
            problem="this part is in reference/ but not listed under reference:",
            fix="Add the part to the reference: list, or move it out of reference/.",
            code="reference_part_unlisted",
        )
        for part_file in sorted((course_dir / REFERENCE_DIR_NAME).rglob("part.yaml"))
        if content_key(part_file) not in attached
        and not is_ignored(part_file, ignore)
        and not is_loader_skipped(content_key(part_file), course_dir)
    ]


def validate_reference_lists(
    all_parsed: Sequence[BaseBaseContentModel],
    *,
    ignore: frozenset[Path] = frozenset(),
    loaded_root: Path | None = None,
) -> list[ContentProblem]:
    """Check every course's reference: list against the files it names.

    A reference part sits outside the learning path, so it may not also be a child of the
    course, it must be a part file the loader reads, and it holds topics with no due dates.
    Without loaded_root, a part beyond the validated path is read from disk, as a
    single-directory validate run needs. content_save passes the path it loads: it links
    only parts it loads with the course.
    """
    errors: list[ContentProblem] = []
    # Reads from disk when a part sits outside the validated path, so validating one
    # course directory gives the same answer as loading the whole tree.
    by_path = _ParsedByPath(all_parsed, ignore=ignore)
    for course in all_parsed:
        if not isinstance(course, Course):
            continue
        keys = [resolve_author_path(course.file_path, e.path) for e in course.reference]
        repeated = _repeated_indices(keys)
        learning_path = _learning_path_keys(course, ignore)
        errors.extend(
            _unlisted_reference_part_errors(course, {*keys, *learning_path}, ignore)
        )
        for index, (entry, key) in enumerate(zip(course.reference, keys, strict=True)):
            error = functools.partial(
                _reference_list_error,
                course.file_path,
                course.content_type,
                f"reference[{index}]",
                str(entry.path),
            )
            if index in repeated:
                errors.append(error(**_PART_NAMED_TWICE))
            if key in learning_path and not course.children:
                errors.append(
                    error(
                        problem=(
                            "this part sits beside course.md, and the course has no "
                            "children: list, so auto-discovery also makes it a child"
                        ),
                        fix=(
                            "Move the part into the reference/ directory beside "
                            "course.md, or write a children: list that leaves it out."
                        ),
                        code="reference_part_auto_child",
                    )
                )
            elif key in learning_path:
                errors.append(
                    error(
                        problem="this part is also one of the course's children",
                        fix="List the part under children: or under reference:, not both.",
                        code="reference_part_listed_child",
                    )
                )
            if not key.is_file():
                errors.append(
                    error(
                        problem="no file at this path",
                        fix="Point the entry at a part.yaml; paths are relative to course.md.",
                        code="reference_no_file",
                    )
                )
                continue
            # The loader skips an ignored file, so the entry would name a part that is
            # never loaded.
            if is_ignored(key, ignore):
                errors.append(
                    error(
                        problem=IGNORED_PROBLEM,
                        fix=IGNORED_FIX,
                        code="reference_ignored",
                    )
                )
                continue
            # The skip rule looks only at names below the directory content_save is
            # given, so the walk's base is the deepest directory holding both files.
            base = Path(os.path.commonpath([content_key(course.file_path).parent, key]))
            if is_loader_skipped(key, base):
                errors.append(
                    error(
                        problem="content_save skips this part: a name on its path starts with _ or .",
                        fix="Move the part to a folder content_save reads: no name on its path may start with _ or .",
                        code="reference_skipped",
                    )
                )
                continue
            if loaded_root is not None and not key.is_relative_to(
                content_key(loaded_root)
            ):
                errors.append(
                    error(
                        problem="this part is not loaded with the course: it sits outside the directory content_save was given",
                        fix="Load a directory that holds both the course and the part.",
                        code="reference_outside_loaded",
                    )
                )
                continue
            target = by_path.get(key)
            if target is None:
                # A file that does not parse: its own validation reports it.
                continue
            if not isinstance(target, CoursePart):
                errors.append(
                    error(
                        problem=f"this file is a {target.content_type}, not a COURSE_PART",
                        fix="Point the entry at a part.yaml.",
                        code="reference_not_a_part",
                    )
                )
            elif index not in repeated:
                errors.extend(_reference_part_errors(error, target, by_path))
    return errors


def validate_due_date_placements(
    all_parsed: Sequence[BaseBaseContentModel],
    *,
    ignore: frozenset[Path] = frozenset(),
) -> list[ContentProblem]:
    """Check every children: entry that sets a due date against the file it names.

    An entry whose path names nothing is left to the unknown-child check.
    """
    errors: list[ContentProblem] = []
    # Keyed by content_key, not normpath: an entry's path is resolved the way the loader
    # resolves it, so the two agree on every file.
    by_path = _ParsedByPath(all_parsed, ignore=ignore)
    for item in all_parsed:
        if not isinstance(item, (Course, CoursePart)):
            continue
        for index, entry in enumerate(item.children or []):
            target = by_path.get(resolve_author_path(item.file_path, entry.path))
            if target is None:
                continue
            errors.extend(_direct_entry_errors(item, index, entry, target))
            if entry.children is not None:
                errors.extend(_nested_list_errors(item, index, entry, target, by_path))
    return errors


def _disturbance_backed(form: Form, part: CoursePart | None) -> bool:
    """Whether a presence timeout applies to the form at one placement. The form speaks for
    itself when it states a timeout, and 0 switches the part's rule off for it. Otherwise
    the part holding the placement decides."""
    if form.presence_timeout_seconds is not None:
        return form.presence_timeout_seconds > 0
    return bool(part and part.presence_timeout_seconds)


def _disturbance_error(form: Form, path: Path | str) -> ContentProblem:
    return ContentProblem(
        f"{form.file_path}: disturbance is {form.disturbance.value} but no presence "
        f"timeout applies at {path}; set presence_timeout_seconds on the form or its part",
        code="disturbance_without_timeout",
    )


def _is_ruled_quiz(item: BaseBaseContentModel | None) -> bool:
    return (
        isinstance(item, Form)
        and item.strategy == FormStrategy.QUIZ
        and item.disturbance != Disturbance.NONE
    )


def validate_disturbance_placements(
    all_parsed: Sequence[BaseBaseContentModel],
    *,
    ignore: frozenset[Path] = frozenset(),
) -> list[ContentProblem]:
    """One error per placement of a quiz with a disturbance rule that no presence timeout
    backs: without a timeout nothing ever notices the learner has gone.

    A form directly under a course has no part to supply a timeout. A nested children:
    list on a course entry adds no placement of its own, because the part it belongs to
    is walked in its own right. A ruled quiz placed nowhere is checked against its own
    value alone.
    """
    errors: list[ContentProblem] = []
    by_path = _ParsedByPath(all_parsed, ignore=ignore)
    placed: set[Path] = set()
    reported: set[tuple[Path, Path]] = set()
    for item in all_parsed:
        if not isinstance(item, (Course, CoursePart)):
            continue
        part = item if isinstance(item, CoursePart) else None
        holder = content_key(item.file_path)
        try:
            children = collection_children(item, ignore=ignore)
        except ValueError:
            # A file beside the collection does not parse; that file's own
            # validation reports it.
            continue
        for key, _entry in children:
            form = by_path.get(key)
            if not isinstance(form, Form) or not _is_ruled_quiz(form):
                continue
            placed.add(key)
            if (key, holder) in reported:
                continue
            reported.add((key, holder))
            if not _disturbance_backed(form, part):
                errors.append(_disturbance_error(form, item.file_path))
    for item in all_parsed:
        if (
            isinstance(item, Form)
            and _is_ruled_quiz(item)
            and content_key(item.file_path) not in placed
            and not _disturbance_backed(item, None)
        ):
            errors.append(_disturbance_error(item, item.file_path))
    return errors


def disturbance_warnings(all_parsed: Sequence[BaseBaseContentModel]) -> list[str]:
    """One line per quiz that sets disturbance: none beside submit_on_exit. The
    alias still applies there, which the author may not expect. An omitted
    disturbance is the default and draws nothing."""
    return [
        f"{item.file_path}: submit_on_exit is deprecated on quizzes and still ends "
        "the sitting as auto_mark; remove it, or set disturbance to auto_fail or "
        "auto_mark"
        for item in all_parsed
        if isinstance(item, Form)
        and item.strategy == FormStrategy.QUIZ
        and "disturbance" in item.model_fields_set
        and item.disturbance == Disturbance.NONE
        and item.submit_on_exit
    ]


_CHOICE_QUESTION_TYPES = {
    QuestionType.MULTIPLE_CHOICE,
    QuestionType.DROPDOWN,
    QuestionType.CHECKBOXES,
}

_FormSection = FormPage | FormContent | FormQuestion

SectionsDeclarer = Form | FormQuestion


def effective_sections(
    question: FormQuestion, form: Form
) -> tuple[SectionsDeclarer, list[Path]]:
    """The file that declares the sections a question tests, and the paths as written.

    A question that sets the key uses its own list, [] included; one that
    does not inherits the form's. The two files share a directory, so a
    path means the same thing at either level.
    """
    if "sections" in question.model_fields_set:
        return question, question.sections or []
    return form, form.sections or []


def section_error(
    declarer: SectionsDeclarer,
    index: int,
    path: Path,
    resolved: Path,
    problem: str,
    fix: str,
    *,
    code: str,
) -> ContentProblem:
    """The error block for one bad entry in a sections: list."""
    field = f"sections[{index}]"
    if isinstance(declarer, FormQuestion):
        field = f"{form_section_label(declarer, 0)} → {field}"
    return _reference_error(
        declarer.file_path,
        declarer.content_type,
        field,
        str(path),
        problem,
        fix,
        header="Invalid section reference",
        resolved=resolved,
        code=code,
    )


_SECTION_TYPES = frozenset({ContentType.COURSE_PART, ContentType.TOPIC})

SECTION_FILE_FIX = (
    "Name a part's part.yaml or a topic's markdown file; paths are relative "
    "to this file's directory."
)
SECTION_REPEATED_FIX = "Name each section once."
SECTION_OUTSIDE_FIX = "Load a directory that holds both the form and the section."
SECTION_SKIPPED_FIX = (
    "Move the section to a file content_save reads: no name on its path may "
    "start with _ or ."
)


def validate_question_sections(
    all_parsed: Sequence[BaseBaseContentModel],
    *,
    loaded_root: Path | None = None,
    ignore: frozenset[Path] = frozenset(),
) -> list[ContentProblem]:
    """Check every sections: list, on a form and on each question that sets its own.

    Without loaded_root, a target beyond the validated path is read from disk,
    as a single-directory validate run needs. content_save passes the path it
    loads: it links only rows it loads in the same run. Every error is reported.
    """
    lookup: Callable[[Path], BaseBaseContentModel | None]
    if loaded_root is None:
        lookup = _ParsedByPath(all_parsed, ignore=ignore).get
    else:
        lookup = {content_key(item.file_path): item for item in all_parsed}.get
    errors: list[ContentProblem] = []
    for declarer in all_parsed:
        if not isinstance(declarer, (Form, FormQuestion)) or not declarer.sections:
            continue
        keys = [resolve_author_path(declarer.file_path, p) for p in declarer.sections]
        repeated = _repeated_indices(keys)
        for index, (given, key) in enumerate(zip(declarer.sections, keys, strict=True)):
            fault = _section_problem(declarer, key, lookup, loaded_root, ignore)
            if fault is None and index in repeated:
                fault = (
                    "section_repeated",
                    "this section is named twice",
                    SECTION_REPEATED_FIX,
                )
            if fault is not None:
                code, problem, fix = fault
                errors.append(
                    section_error(declarer, index, given, key, problem, fix, code=code)
                )
    return errors


def _section_problem(
    declarer: SectionsDeclarer,
    key: Path,
    lookup: Callable[[Path], BaseBaseContentModel | None],
    loaded_root: Path | None,
    ignore: frozenset[Path] = frozenset(),
) -> tuple[str, str, str] | None:
    """The code, problem and fix for one sections: target, or None when it is a section."""
    if not key.is_file():
        return ("section_no_file", "no file at this path", SECTION_FILE_FIX)
    # Checked before is_loader_skipped, which is not given the ignore list: it would
    # report the name rule as the reason.
    if is_ignored(key, ignore):
        return ("section_ignored", IGNORED_PROBLEM, IGNORED_FIX)
    # The walk's base is the deepest directory holding both files: the skip
    # rule looks only at names below the directory content_save is given.
    base = Path(os.path.commonpath([content_key(declarer.file_path).parent, key]))
    if is_loader_skipped(key, base):
        return (
            "section_skipped",
            "content_save skips this file: a name on its path starts with _ or .",
            SECTION_SKIPPED_FIX,
        )
    target = lookup(key)
    if (
        target is None
        and loaded_root is not None
        and not key.is_relative_to(content_key(loaded_root))
    ):
        return (
            "section_outside_loaded",
            "this file is not loaded with the form: it sits outside "
            "the directory content_save was given",
            SECTION_OUTSIDE_FIX,
        )
    if target is None:
        return (
            "section_not_section_file",
            "this file is not a part or topic file",
            SECTION_FILE_FIX,
        )
    if target.content_type not in _SECTION_TYPES:
        return (
            "section_wrong_type",
            f"its content_type is {target.content_type}, not TOPIC or COURSE_PART",
            SECTION_FILE_FIX,
        )
    return None


def _form_error(
    file_path: Path,
    target: str,
    problem: str,
    fix: str,
    field: str = "when",
    header: str = "Invalid condition",
    *,
    code: str,
) -> ContentProblem:
    """Build the error block for an invalid `when`, a duplicated `slug`, a
    bad shuffle setting or a bad draw.

    Same header/field/problem/fix layout as `_reference_error`.
    """
    return ContentProblem(
        "\n".join(
            [
                f"\n❌ {header} in {file_path}",
                "",
                f"  • Field: {target} → {field}",
                f"    Problem: {problem}",
                "",
                f"    {fix}",
            ]
        ),
        code=code,
    )


def form_section_label(item: _FormSection, block_number: int) -> str:
    """How an error names a form page, question or content block."""
    if isinstance(item, FormPage):
        return f'page "{item.title}"'
    if isinstance(item, FormQuestion):
        return f'question "{item.question}"'
    return f"content block {block_number}"


_FormChildSection = FormContent | FormQuestion


@dataclass(frozen=True)
class _PageSections:
    page: FormPage | None  # None only for a page file with no FORM_PAGE section
    # The page file's sections in file order, each with the label error
    # messages name it by.
    sections: list[tuple[_FormSection, str]]

    @property
    def children(self) -> list[tuple[_FormChildSection, str]]:
        return [(s, label) for s, label in self.sections if not isinstance(s, FormPage)]


@dataclass(frozen=True)
class _FormPages:
    form: Form
    pages: list[_PageSections]


def _form_pages(all_parsed: Sequence[BaseBaseContentModel]) -> list[_FormPages]:
    """Each form with its page files' sections, labelled.

    Page order is the one content_save assigns: the page files sorted as
    paths, so `10. x.yaml` comes before `2. y.yaml`. Content blocks are
    numbered per page file, as form_section_label names them.
    """
    forms = {
        item.file_path.parent: item for item in all_parsed if isinstance(item, Form)
    }
    sections_by_file: dict[Path, list[_FormSection]] = {}
    for item in all_parsed:
        if isinstance(item, (FormPage, FormContent, FormQuestion)):
            sections_by_file.setdefault(item.file_path, []).append(item)

    result: list[_FormPages] = []
    for form_dir, form in forms.items():
        pages: list[_PageSections] = []
        for page_file in sorted(f for f in sections_by_file if f.parent == form_dir):
            block_number = 0
            labelled: list[tuple[_FormSection, str]] = []
            page: FormPage | None = None
            for item in sections_by_file[page_file]:
                if isinstance(item, FormContent):
                    block_number += 1
                if isinstance(item, FormPage):
                    page = item
                labelled.append((item, form_section_label(item, block_number)))
            pages.append(_PageSections(page=page, sections=labelled))
        result.append(_FormPages(form=form, pages=pages))
    return result


def explanation_warnings(all_parsed: Sequence[BaseBaseContentModel]) -> list[str]:
    """One line per scored choice question that names sections and explains nothing.

    A warning, not an error: the question still works in revision, the
    learner just gets no reason with the answer.
    """
    warnings: list[str] = []
    for form_pages in _form_pages(all_parsed):
        for page in form_pages.pages:
            for item, label in page.sections:
                if not isinstance(item, FormQuestion):
                    continue
                if item.type not in _CHOICE_QUESTION_TYPES:
                    continue
                if not any(option.correct for option in item.options or []):
                    continue
                if not effective_sections(item, form_pages.form)[1]:
                    continue
                if item.explanation:
                    continue
                warnings.append(
                    f"{item.file_path}: {label} names sections and has a correct "
                    "option but no explanation, so a learner revising it sees no "
                    "reason with the answer."
                )
    return warnings


def _slug_owners(
    pages: list[_PageSections],
) -> tuple[dict[str, tuple[int, FormQuestion]], list[ContentProblem]]:
    """Map each declared slug to its first question and page index, plus an
    error for every later question that reuses a slug."""
    owners: dict[str, tuple[int, FormQuestion]] = {}
    errors: list[ContentProblem] = []
    for page_index, page in enumerate(pages):
        for item, label in page.sections:
            if not isinstance(item, FormQuestion) or item.slug is None:
                continue
            if item.slug in owners:
                first_file = owners[item.slug][1].file_path
                errors.append(
                    _form_error(
                        item.file_path,
                        label,
                        f'slug "{item.slug}" is declared twice: in {first_file} '
                        f"and {item.file_path}.",
                        "Give each question its own slug.",
                        field="slug",
                        code="question_slug_repeated",
                    )
                )
            else:
                owners[item.slug] = (page_index, item)
    return owners, errors


def _condition_problem(
    condition: Condition,
    page_index: int,
    slug_owner: dict[str, tuple[int, FormQuestion]],
) -> tuple[str, str, str] | None:
    """The code, problem and fix for the first rule the condition breaks, or None."""
    source_slug = condition.question
    if source_slug not in slug_owner:
        declared = ", ".join(sorted(slug_owner)) or "none"
        return (
            "condition_unknown_source",
            f'when.question names "{source_slug}", which no question in this '
            "form has as its slug.",
            f"Declared slugs: {declared}.",
        )
    source_index, source = slug_owner[source_slug]
    if source_index >= page_index:
        return (
            "condition_source_not_earlier",
            f'when.question names "{source_slug}", which is on this page or a '
            "later one.",
            "A condition's source has to be on an earlier page.",
        )
    if source.type not in _CHOICE_QUESTION_TYPES:
        return (
            "condition_source_not_choice",
            f'when.question names "{source_slug}", a {source.type} question.',
            "A source has to be a multiple_choice, dropdown or checkboxes question.",
        )
    is_checkboxes = source.type == QuestionType.CHECKBOXES
    if condition.equals is not None and is_checkboxes:
        return (
            "condition_equals_on_checkboxes",
            f'when.equals cannot test "{source_slug}", a checkboxes question.',
            "Use includes.",
        )
    if condition.includes is not None and not is_checkboxes:
        return (
            "condition_includes_on_single_choice",
            f'when.includes cannot test "{source_slug}", a {source.type} question.',
            "Use equals.",
        )
    values = [str(option.value) for option in source.options or []]
    if condition.literal not in values:
        key = "equals" if condition.equals is not None else "includes"
        return (
            "condition_unknown_value",
            f'when.{key} names "{condition.literal}", which is not a value of '
            f'"{source_slug}".',
            f"Its values: {', '.join(values)}.",
        )
    return None


def validate_form_section_placement(
    all_parsed: Sequence[BaseBaseContentModel], *, check_form_folder: bool = True
) -> list[ContentProblem]:
    """Flag form sections content_save would never save, one error per file.

    A page file is saved only from a folder that holds a FORM, and its content
    blocks and questions only when the file has a FORM_PAGE section.
    `check_form_folder=False` skips the folder rule, for a run on one file whose
    form file was not read.
    """
    form_dirs = {item.file_path.parent for item in all_parsed if isinstance(item, Form)}
    sections_by_file: dict[Path, list[_FormSection]] = {}
    for item in all_parsed:
        if isinstance(item, (FormPage, FormContent, FormQuestion)):
            sections_by_file.setdefault(item.file_path, []).append(item)
    errors: list[ContentProblem] = []
    for file_path, sections in sections_by_file.items():
        first = sections[0]
        target = form_section_label(first, 1)
        if check_form_folder and file_path.parent not in form_dirs:
            errors.append(
                _form_error(
                    file_path,
                    target,
                    "this folder holds no FORM, so content_save never saves this file.",
                    "Move the file into a form's folder, or add a FORM file to this folder.",
                    field="content_type",
                    header="Form section outside a form",
                    code="section_outside_form",
                )
            )
        elif not any(isinstance(section, FormPage) for section in sections):
            errors.append(
                _form_error(
                    file_path,
                    target,
                    "the file has no FORM_PAGE section, so content_save never saves "
                    "its content blocks or questions.",
                    "Add a FORM_PAGE section at the top of the file.",
                    field="content_type",
                    header="Form section outside a page",
                    code="section_outside_page",
                )
            )
    return errors


def validate_form_conditions(
    all_parsed: Sequence[BaseBaseContentModel],
) -> list[ContentProblem]:
    """Check every `when` against the questions the same form declares earlier.

    Every error is reported, never just the first.
    """
    errors: list[ContentProblem] = []
    for form_pages in _form_pages(all_parsed):
        form = form_pages.form
        gated: list[tuple[int, _FormSection, Condition, str]] = []
        for page_index, page in enumerate(form_pages.pages):
            for item, label in page.sections:
                if item.when is not None:
                    gated.append((page_index, item, item.when, label))
        if form.strategy == FormStrategy.QUIZ:
            if gated:
                _, first, _, target = gated[0]
                errors.append(
                    _form_error(
                        first.file_path,
                        target,
                        "when is not allowed in a QUIZ form.",
                        "Remove it, or change the form's strategy.",
                        code="condition_in_quiz",
                    )
                )
            continue
        slug_owner, duplicate_errors = _slug_owners(form_pages.pages)
        errors.extend(duplicate_errors)
        for page_index, item, condition, target in gated:
            fault = _condition_problem(condition, page_index, slug_owner)
            if fault is not None:
                code, problem, fix = fault
                errors.append(
                    _form_error(item.file_path, target, problem, fix, code=code)
                )
    return errors


def _shuffle_error(
    item: _FormChildSection,
    label: str,
    problem: str,
    fix: str,
    field: str,
    *,
    code: str,
) -> ContentProblem:
    return _form_error(
        item.file_path,
        label,
        problem,
        fix,
        field=field,
        header="Invalid shuffle setting",
        code=code,
    )


def _locked_option_errors(
    child: _FormChildSection, label: str, form: Form
) -> list[ContentProblem]:
    """One error per locked option on a question of a form that never shuffles
    its options. A content block has no options.

    Only a QUIZ form can shuffle its options, so on any other form the one fix
    is to remove locked.
    """
    if not isinstance(child, FormQuestion) or form.shuffle_options:
        return []
    if form.strategy == FormStrategy.QUIZ:
        reason = "shuffle_options is off for this form, so it never moves."
        fix = "Set shuffle_options: true in the form front matter, or remove locked."
        code = "locked_option_shuffle_off"
    else:
        reason = f"options only shuffle on QUIZ forms (this form is {form.strategy})."
        fix = "Remove locked."
        code = "locked_option_not_quiz"
    return [
        _shuffle_error(
            child,
            label,
            f'option "{option.text}" is locked, but {reason}',
            fix,
            "options",
            code=code,
        )
        for option in child.options or []
        if option.locked
    ]


def _first_member_of_each_group(
    children: list[tuple[_FormChildSection, str]],
) -> dict[str, tuple[_FormChildSection, str]]:
    """The first (child, label) of each distinct group on the page, by group."""
    first: dict[str, tuple[_FormChildSection, str]] = {}
    for child, label in children:
        if child.group:
            first.setdefault(child.group, (child, label))
    return first


def _split_group_errors(
    children: list[tuple[_FormChildSection, str]],
) -> list[ContentProblem]:
    """One error per group that opens a second run on this page, naming the
    first child after its first run."""
    errors: list[ContentProblem] = []
    ended_by: dict[
        str, str
    ] = {}  # group -> label of the child that ended its first run
    reported: set[str] = set()
    runs = [
        list(run) for _, run in itertools.groupby(children, key=lambda c: c[0].group)
    ]
    for run, next_run in itertools.pairwise([*runs, []]):
        child, label = run[0]
        group = child.group
        if not group:
            continue
        if group not in ended_by:
            if next_run:
                ended_by[group] = next_run[0][1]
        elif group not in reported:
            errors.append(
                _shuffle_error(
                    child,
                    label,
                    f'group "{group}" is split: {ended_by[group]} sits between '
                    "its members.",
                    f"Move the members together, or give {ended_by[group]} the "
                    "same group.",
                    "group",
                    code="group_split",
                )
            )
            reported.add(group)
    return errors


def _group_layout_errors(form_pages: _FormPages) -> list[list[ContentProblem]]:
    """Per page, in page order, the errors that make its groups malformed: a
    group split by another child, or a group used on an earlier page.

    Units are formed from consecutive runs of one group, so a page with any of
    these has no well-formed units. Returns exactly one list per page, empty
    for a page with no FORM_PAGE section and for every page of a non-QUIZ
    form, since only QUIZ forms group.
    """
    is_quiz = form_pages.form.strategy == FormStrategy.QUIZ
    first_page_of_group: dict[str, tuple[int, str]] = {}  # group -> (index, title)
    result: list[list[ContentProblem]] = []
    for page_index, page in enumerate(form_pages.pages):
        page_errors: list[ContentProblem] = []
        result.append(page_errors)
        if not is_quiz or page.page is None:
            continue
        children = page.children
        page_errors.extend(_split_group_errors(children))
        # A group repeats within a page; one cross-page error per later page is enough.
        for group, (child, label) in _first_member_of_each_group(children).items():
            first_index, first_title = first_page_of_group.setdefault(
                group, (page_index, page.page.title)
            )
            if first_index != page_index:
                page_errors.append(
                    _shuffle_error(
                        child,
                        label,
                        f'group "{group}" is used on page "{first_title}" '
                        f'and page "{page.page.title}". A group stays on one page.',
                        "Rename one of the groups, or move its members onto one page.",
                        "group",
                        code="group_on_two_pages",
                    )
                )
    return result


def validate_form_shuffle(
    all_parsed: Sequence[BaseBaseContentModel],
) -> list[ContentProblem]:
    """Check group and locked against the form's strategy and shuffle knobs.

    Every error is reported, never just the first.
    """
    errors: list[ContentProblem] = []
    for form_pages in _form_pages(all_parsed):
        form = form_pages.form
        is_quiz = form.strategy == FormStrategy.QUIZ
        layout = _group_layout_errors(form_pages)
        for page, page_layout_errors in zip(form_pages.pages, layout, strict=True):
            for child, label in page.children:
                errors.extend(_locked_option_errors(child, label, form))
                if child.group and not is_quiz:
                    errors.append(
                        _shuffle_error(
                            child,
                            label,
                            "group is only allowed on QUIZ forms (this form is "
                            f"{form.strategy}).",
                            "Remove group, or change the form's strategy to QUIZ.",
                            "group",
                            code="group_not_quiz",
                        )
                    )
            errors.extend(page_layout_errors)
    return errors


def _shuffle_units(
    children: list[tuple[_FormChildSection, str]],
) -> list[list[tuple[_FormChildSection, str]]]:
    """A run of children sharing a group is one unit; every other child is its own."""
    units: list[list[tuple[_FormChildSection, str]]] = []
    for group, run in itertools.groupby(children, key=lambda c: c[0].group):
        members = list(run)
        units.extend([members] if group else [[member] for member in members])
    return units


def validate_application_form_declarations(
    all_parsed: Sequence[BaseBaseContentModel],
) -> list[ContentProblem]:
    """A form a course names as its application_form cannot ask for a declaration:
    the application flow mints its own sittings, anonymous applicants included,
    so no signature step would run."""
    forms_by_path = {
        content_key(item.file_path): item
        for item in all_parsed
        if isinstance(item, Form)
    }
    errors: list[ContentProblem] = []
    for course in all_parsed:
        if not isinstance(course, Course):
            continue
        author_path = (course.access_config or {}).get("application_form")
        if author_path is None:
            continue
        form_path = resolve_author_path(course.file_path, author_path)
        form = forms_by_path.get(form_path)
        if form is not None and form.requires_declaration:
            errors.append(
                ContentProblem(
                    f"{course.file_path}: application_form {author_path} names a form "
                    f"({form.file_path}) with requires_declaration: true. The application "
                    "flow never shows a declaration page. Name a form without "
                    "requires_declaration, or remove requires_declaration from that form.",
                    code="application_form_requires_declaration",
                )
            )
    return errors


def _draw_error(
    item: _FormSection,
    label: str,
    problem: str,
    fix: str,
    field: str,
    *,
    code: str,
) -> ContentProblem:
    return _form_error(
        item.file_path,
        label,
        problem,
        fix,
        field=field,
        header="Invalid draw",
        code=code,
    )


def _question_count(unit: list[tuple[_FormChildSection, str]]) -> int:
    return sum(isinstance(child, FormQuestion) for child, _ in unit)


def _page_draw_errors(page: _PageSections, form: Form) -> list[ContentProblem]:
    """The draw errors of one page that has a draw and well-formed groups."""
    draw_page = page.page
    if draw_page is None or draw_page.draw is None:
        return []
    page_label = form_section_label(draw_page, 0)
    if form.strategy != FormStrategy.QUIZ:
        return [
            _draw_error(
                draw_page,
                page_label,
                f"draw is only allowed on QUIZ forms (this form is {form.strategy}).",
                "Remove draw, or change the form's strategy to QUIZ.",
                "draw",
                code="draw_not_quiz",
            )
        ]
    errors: list[ContentProblem] = []
    units = _shuffle_units(page.children)
    if draw_page.draw > len(units):
        errors.append(
            _draw_error(
                draw_page,
                page_label,
                f"draw is {draw_page.draw}, but this page has {len(units)} "
                "questions or groups to draw from.",
                f"Lower draw to {len(units)} or less, or add questions to the page.",
                "draw",
                code="draw_above_unit_count",
            )
        )
    for unit in units:
        if _question_count(unit) == 0:
            child, label = unit[0]
            errors.append(
                _draw_error(
                    child,
                    label,
                    f"{label} has no question to travel with on a drawing page.",
                    "Put it in a group with the questions it introduces.",
                    "group",
                    code="draw_unit_without_question",
                )
            )
    with_questions = [unit for unit in units if _question_count(unit) > 0]
    if with_questions:
        first = with_questions[0]
        differing = next(
            (u for u in with_questions if _question_count(u) != _question_count(first)),
            None,
        )
        if differing is not None:
            errors.append(
                _draw_error(
                    draw_page,
                    page_label,
                    "questions and groups on a drawing page must each hold the "
                    f"same number of questions; {first[0][1]} holds "
                    f"{_question_count(first)} and {differing[0][1]} holds "
                    f"{_question_count(differing)}.",
                    "Split the page so each page's questions or groups are the "
                    "same size.",
                    "draw",
                    code="draw_uneven_units",
                )
            )
    return errors


def validate_form_draw(
    all_parsed: Sequence[BaseBaseContentModel],
) -> list[ContentProblem]:
    """Check each drawing page against its form's strategy and its units.

    Every error is reported, never just the first. A page whose groups are
    malformed is skipped: the shuffle pass reports it, and its units cannot
    be counted.
    """
    errors: list[ContentProblem] = []
    for form_pages in _form_pages(all_parsed):
        form = form_pages.form
        layout = _group_layout_errors(form_pages)
        for page, page_layout_errors in zip(form_pages.pages, layout, strict=True):
            if page.page is None or page.page.draw is None or page_layout_errors:
                continue
            errors.extend(_page_draw_errors(page, form))
    return errors


def validate_article_images(
    all_parsed: list, all_file_paths: list[Path]
) -> list[ContentProblem]:
    """Check every article's `image` against the files the loader would save.

    The path is relative to the article file. Files under `_` and `.` directories
    are never loaded, so an image there is reported rather than found on disk.
    A path without an image extension is reported too: the loader would not save
    it as an image, so the article would show none.
    """
    errors: list[ContentProblem] = []
    saved = {os.path.normpath(path) for path in all_file_paths}
    for item in all_parsed:
        if item.content_type != ContentType.ARTICLE or not item.image:
            continue
        if Path(item.image).suffix.lower() not in IMAGE_EXTENSIONS:
            code = "image_not_an_image"
            problem = "this file is not an image"
            fix = "Point it at an image file (.jpg, .png, .webp, ...)."
        elif os.path.normpath(item.file_path.parent / item.image) not in saved:
            code = "image_not_found"
            problem = "no file at this path"
            fix = "Fix the path. It is relative to this article's file."
        else:
            continue
        errors.append(
            _reference_error(
                item.file_path,
                item.content_type,
                field="image",
                path=item.image,
                problem=problem,
                fix=fix,
                header="Broken image reference",
                code=code,
            )
        )
    return errors


def validate(path):
    """
    Validate all content files in a directory or a single file.

    Args:
        path: Path to a file or directory to validate

    Raises:
        ContentValidationError: If a file or a cross-file rule fails
        ValueError: If the path does not exist or cannot be scanned
    """
    path = Path(path)

    # 1. Make sure the path exists
    if not path.exists():
        raise ValueError(f"\n❌ Path does not exist: {path}")

    # Patch 4: pick up the repo's deployment-specific access-type vocabulary from the
    # repo-root .fls-content.yaml (required; hard-errors if missing or malformed).
    _load_allowed_access_types()
    # Patch 4: the files and folders content_save leaves out come from the same file.
    ignore = read_ignore_list(Path.cwd())

    # 2. get a list of all the file paths
    try:
        all_file_paths = get_all_files(path, ignore=ignore)
    except Exception as e:
        raise ValueError(f"\n❌ Error scanning directory {path}\nError: {e!s}") from e

    # Check if we found any content files
    content_files = [f for f in all_file_paths if f.suffix in [".md", ".yaml", ".yml"]]
    if not content_files:
        logger.warning(f"No content files (.md, .yaml, .yml) found in {path}")
        return

    # 3. validate each file path (only .md and .yaml files), keeping every
    # parsed item so validate_category_references can resolve references
    # across files regardless of the order the walk visited them in.
    parse_errors: list[str] = []
    all_parsed = []
    for file_path in all_file_paths:
        if file_path.suffix in [".md", ".yaml", ".yml"]:
            try:
                items = parse_single_file(file_path)
            except ValueError as e:
                # Collect errors but continue validating other files
                parse_errors.append(str(e))
                continue

            all_parsed.extend(items)
            if file_path.suffix in [".yaml", ".yml"]:
                logger.info(
                    f"✓ {file_path} validated successfully "
                    f"({len(items)} section{'s' if len(items) > 1 else ''})"
                )
            else:
                logger.info(f"✓ {file_path} validated successfully")

    # 4. cross-file pass: resolve every course's category references now
    # that every file's parsed items are available
    problems: list[ContentProblem] = [
        *validate_category_references(all_parsed),
        *validate_widget_references(all_parsed),
        *validate_children_lists(all_parsed, ignore=ignore),
        *validate_reference_lists(all_parsed, ignore=ignore),
        *validate_due_date_placements(all_parsed, ignore=ignore),
        *validate_disturbance_placements(all_parsed, ignore=ignore),
        *validate_form_conditions(all_parsed),
        *validate_form_shuffle(all_parsed),
        *validate_application_form_declarations(all_parsed),
        *validate_form_section_placement(all_parsed, check_form_folder=path.is_dir()),
        *validate_form_draw(all_parsed),
        *validate_question_sections(all_parsed, ignore=ignore),
    ]
    # A single-file run has no sibling files to resolve an image against.
    if path.is_dir():
        problems.extend(validate_article_images(all_parsed, all_file_paths))

    for message in explanation_warnings(all_parsed):
        logger.warning(message)
    for message in disturbance_warnings(all_parsed):
        logger.warning(message)

    # Report all failures at the end
    failures = [*parse_errors, *problems]
    if failures:
        error_report = ["\n" + HEADER_RULE]
        count = len(failures)
        plural = "problem" if count == 1 else "problems"
        error_report.append(f"❌ Validation failed: {count} {plural}:")
        error_report.append(HEADER_RULE)

        for error_msg in failures:
            error_report.append(error_msg)
            error_report.append(PROBLEM_RULE)

        raise ContentValidationError("\n".join(error_report), problems)


# Patch 2: standalone CLI entry point.
# The original validate.py has no __main__ block (FLS invokes it via the
# content_validate management command). This shim lets the bundled copy run
# directly via uv: `uv run --no-project --with pydantic --with pyyaml --with python-frontmatter --with babel
# python validate.py <path>`. --no-project is required to run in a truly isolated
# env without the FLS project's Django dependency tree.
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(
            "Usage: uv run --no-project --with pydantic --with pyyaml --with python-frontmatter --with babel "
            "python validate.py <path>",
            file=sys.stderr,
        )
        sys.exit(1)

    target = Path(sys.argv[1])
    try:
        validate(target)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"\n❌ Unexpected error: {exc!s}", file=sys.stderr)
        sys.exit(2)

    # validate() returns without raising when no content files match — otherwise
    # indistinguishable from a real pass. Surface it so a wrong/typo'd path can't
    # read as "validated".
    content_files = (
        [
            f
            for f in get_all_files(target, ignore=read_ignore_list(Path.cwd()))
            if f.suffix in [".md", ".yaml", ".yml"]
        ]
        if target.exists()
        else []
    )
    if not content_files:
        print(
            f"\n⚠ No content files (.md, .yaml, .yml) found under {target}. "
            "Nothing was validated — check the path.",
            file=sys.stderr,
        )
        sys.exit(3)

    print(f"✓ Validation passed for {target}")
    sys.exit(0)
