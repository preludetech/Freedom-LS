"""
Tests for the bundled standalone validator (fls-content/validate/validate.py).

The validator is invoked as a subprocess via uv to prove it runs without Django.
All sample content trees are built under pytest's tmp_path — no committed fixture files.
"""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

pytestmark = pytest.mark.dev_tooling

# Absolute path to the bundled validator script.
VALIDATE_SCRIPT = Path(__file__).parent.parent / "validate.py"

# uv invocation: isolated ephemeral env (--no-project) with only the listed deps.
# --no-project is required to prove Django-freedom: without it, uv discovers the
# FLS pyproject.toml and layers deps on top of the full project environment, making
# Django importable even in a "clean" subprocess.
UV_BASE = [
    "uv",
    "run",
    "--no-project",
    "--with",
    "pydantic",
    "--with",
    "pyyaml",
    "--with",
    "python-frontmatter",
    "--with",
    "babel",
]
UV_CMD = [*UV_BASE, "python", str(VALIDATE_SCRIPT)]

# Cap subprocess runtime so a cold uv cache fetching deps can't hang the suite.
_SUBPROCESS_TIMEOUT = 120


def _clean_env() -> dict[str, str]:
    """Minimal env: PATH so uv can find python, HOME for its cache, no Django settings."""
    return {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", tempfile.gettempdir()),
    }


@pytest.fixture(scope="session", autouse=True)
def _require_validator_env() -> None:
    """Skip these subprocess tests if the bundled validator's uv env can't be built.

    The tests shell out to `uv run --no-project --with …`, which needs `uv` on PATH
    and the three deps resolvable (cached or via network). `--disable-socket` only
    covers the pytest process, not the subprocess, so on a cold cache without network
    this would otherwise hang or fail opaquely. Probe once and skip with a clear reason.
    """
    try:
        probe = subprocess.run(
            [*UV_BASE, "python", "-c", "import pydantic, yaml, frontmatter, babel"],
            capture_output=True,
            text=True,
            env=_clean_env(),
            timeout=_SUBPROCESS_TIMEOUT,
        )
    except FileNotFoundError:
        pytest.skip("`uv` is not installed or not on PATH")
    except subprocess.TimeoutExpired:
        pytest.skip(
            "Timed out building the bundled validator env "
            "(uv could not resolve pydantic/pyyaml/python-frontmatter offline)"
        )
    if probe.returncode != 0:
        pytest.skip(
            "Bundled validator env unavailable — uv could not resolve "
            f"pydantic/pyyaml/python-frontmatter.\nstderr: {probe.stderr.strip()}"
        )


def run_validator(
    path: Path, repo_root: Path | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the bundled validator against *path* in a clean environment.

    The validator reads `.fls-content.yaml` from its working directory (the repo root),
    never by searching. *repo_root* sets that working directory; it defaults to the
    target's parent, which is the test repo root (``tmp_path``) for every scenario here.
    """
    cwd = repo_root if repo_root is not None else path.parent
    return subprocess.run(
        [*UV_CMD, str(path)],
        capture_output=True,
        text=True,
        env=_clean_env(),
        cwd=str(cwd),
        timeout=_SUBPROCESS_TIMEOUT,
    )


def write_valid_topic(directory: Path, name: str = "01. intro.md") -> Path:
    """Write a minimal valid TOPIC markdown file."""
    path = directory / name
    path.write_text(
        "---\ncontent_type: TOPIC\ntitle: Introduction\n---\n\nSome body content.\n",
        encoding="utf-8",
    )
    return path


def write_valid_course(directory: Path) -> Path:
    """Write a minimal valid COURSE role file (course.md)."""
    path = directory / "course.md"
    path.write_text(
        "---\ncontent_type: COURSE\ntitle: My Course\n---\n",
        encoding="utf-8",
    )
    return path


def write_valid_form(directory: Path) -> Path:
    """Write a minimal valid FORM role file (form.md)."""
    path = directory / "form.md"
    path.write_text(
        "---\n"
        "content_type: FORM\n"
        "title: My Quiz\n"
        "strategy: QUIZ\n"
        "quiz_show_incorrect: true\n"
        "quiz_pass_percentage: 70\n"
        "---\n",
        encoding="utf-8",
    )
    return path


def write_course_with_access(directory: Path, access_block: str) -> Path:
    """Write a COURSE role file whose frontmatter includes the given access block.

    *access_block* is raw YAML inserted into the frontmatter (e.g.
    "access_config:\n  access_type: free\n").
    """
    path = directory / "course.md"
    path.write_text(
        f"---\ncontent_type: COURSE\ntitle: My Course\n{access_block}---\n",
        encoding="utf-8",
    )
    return path


def write_repo_config(directory: Path, access_types: list[str]) -> Path:
    """Write a .fls-content.yaml declaring the repo's valid access_types."""
    path = directory / ".fls-content.yaml"
    body = "access_types:\n" + "".join(f"  - {t}\n" for t in access_types)
    path.write_text(body, encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def _repo_root_config(tmp_path: Path) -> None:
    """Give every test a repo-root `.fls-content.yaml` (the validator requires one).

    The validator reads it from its working directory, which `run_validator` sets to the
    target's parent — i.e. ``tmp_path``. Tests that exercise specific access-type behaviour
    overwrite or delete this file.
    """
    write_repo_config(tmp_path, ["free", "application_gated"])


def test_valid_sample_tree_exits_zero(tmp_path: Path) -> None:
    """A tiny valid TOPIC + COURSE + FORM tree under tmp_path must exit 0."""
    course_dir = tmp_path / "my-course"
    course_dir.mkdir()

    topic_dir = course_dir / "01. topics"
    topic_dir.mkdir()

    form_dir = course_dir / "02. quiz"
    form_dir.mkdir()

    write_valid_course(course_dir)
    write_valid_topic(topic_dir)
    write_valid_form(form_dir)

    result = run_validator(course_dir)
    assert result.returncode == 0, (
        f"Expected exit 0 for valid tree.\nstdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_course_validates_without_django(tmp_path: Path) -> None:
    """A COURSE file must validate without Django installed (icon stub works)."""
    write_valid_course(tmp_path)
    result = run_validator(tmp_path / "course.md")
    assert result.returncode == 0, (
        f"COURSE validation raised unexpectedly (icon stub may be broken).\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


@pytest.mark.parametrize(
    ("description", "content"),
    [
        (
            "missing_required_field_title",
            # TOPIC without the required 'title' field
            "---\ncontent_type: TOPIC\n---\n\nBody content.\n",
        ),
        (
            "unknown_field_extra_forbid",
            # TOPIC with an unknown field — extra="forbid" should reject it
            "---\n"
            "content_type: TOPIC\n"
            "title: Test\n"
            "totally_unknown_field: oops\n"
            "---\n"
            "\nBody.\n",
        ),
        (
            "wrong_type_for_field",
            # TOPIC with tags as a string instead of a list[str]
            "---\ncontent_type: TOPIC\ntitle: Test\ntags: not-a-list\n---\n\nBody.\n",
        ),
    ],
)
def test_broken_sample_exits_nonzero(
    tmp_path: Path, description: str, content: str
) -> None:
    """Deliberately broken content files must cause the validator to exit non-zero."""
    bad_file = tmp_path / f"broken_{description}.md"
    bad_file.write_text(content, encoding="utf-8")

    result = run_validator(bad_file)
    assert result.returncode != 0, (
        f"Expected non-zero exit for broken sample '{description}'.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_broken_sample_output_is_human_readable(tmp_path: Path) -> None:
    """The error output for a broken file must be human-readable, not a raw traceback."""
    bad_file = tmp_path / "missing_title.md"
    bad_file.write_text(
        "---\ncontent_type: TOPIC\n---\n\nBody.\n",
        encoding="utf-8",
    )
    result = run_validator(bad_file)
    assert result.returncode != 0

    # The output should describe the problem, not dump a Python traceback.
    combined = result.stdout + result.stderr
    assert "Traceback" not in combined, (
        f"Validator output contains a raw Python traceback:\n{combined}"
    )
    # Should contain something human-readable about the failure.
    assert len(combined.strip()) > 0, "Validator produced no output for a broken file"


def test_empty_directory_exits_nonzero(tmp_path: Path) -> None:
    """A directory with no content files must not report success."""
    empty = tmp_path / "no-content"
    empty.mkdir()
    # README.md is skipped by the validator's file filter, so this dir has zero
    # content files — a typo'd path should not read as "validated".
    (empty / "README.md").write_text("# ignored\n", encoding="utf-8")

    result = run_validator(empty)
    assert result.returncode != 0, (
        f"Expected non-zero exit for a directory with no content files.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_widget_declarations_are_not_validated(tmp_path: Path) -> None:
    """A declaration under `.claude/fls-content/widgets/` has no frontmatter, so the run
    only exits clean if the scanner never treats it as content."""
    write_valid_course(tmp_path)
    widgets_dir = tmp_path / ".claude" / "fls-content" / "widgets"
    widgets_dir.mkdir(parents=True)
    (widgets_dir / "c-foo.md").write_text(
        "# `c-foo`\n\n**Allowed attributes:** none\n", encoding="utf-8"
    )

    result = run_validator(tmp_path, repo_root=tmp_path)

    assert result.returncode == 0, (
        f"Expected exit 0.\nstdout: {result.stdout}\nstderr: {result.stderr}"
    )


def _build_golden_tree(root: Path) -> None:
    """
    Build a small, correctly-converted content tree:
    a COURSE with a numbered TOPIC subdirectory and a numbered FORM subdirectory.
    Role files named per convention, no uuid fields.
    This is the shape the content-formatter agent is instructed to produce.
    """
    # Course role file (no uuid, no icon)
    (root / "course.md").write_text(
        "---\n"
        "content_type: COURSE\n"
        "title: Getting Started\n"
        "description: A short intro course.\n"
        "---\n"
        "\nWelcome to this course.\n",
        encoding="utf-8",
    )

    # Numbered topic subdirectory
    topic_dir = root / "01. introduction"
    topic_dir.mkdir()
    (topic_dir / "01. overview.md").write_text(
        "---\n"
        "content_type: TOPIC\n"
        "title: Overview\n"
        "---\n"
        "\n"
        "# What You Will Learn\n"
        "\n"
        "This topic covers the basics.\n",
        encoding="utf-8",
    )

    # Numbered form subdirectory
    form_dir = root / "02. check-your-knowledge"
    form_dir.mkdir()
    (form_dir / "form.md").write_text(
        "---\n"
        "content_type: FORM\n"
        "title: Check Your Knowledge\n"
        "strategy: QUIZ\n"
        "quiz_show_incorrect: true\n"
        "quiz_pass_percentage: 80\n"
        "---\n",
        encoding="utf-8",
    )


def test_golden_converted_structure_exits_zero(tmp_path: Path) -> None:
    """
    The golden correctly-converted structure must pass validation (exit 0).
    This ties the target shape documented in skills/agent to the actual schema.
    """
    golden_root = tmp_path / "golden-course"
    golden_root.mkdir()
    _build_golden_tree(golden_root)

    result = run_validator(golden_root)
    assert result.returncode == 0, (
        f"Golden converted structure failed validation.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_golden_structure_idempotent(tmp_path: Path) -> None:
    """
    Running the validator twice on the golden structure must produce the same
    result — structure-level idempotency.
    """
    golden_root = tmp_path / "golden-idempotent"
    golden_root.mkdir()
    _build_golden_tree(golden_root)

    result1 = run_validator(golden_root)
    result2 = run_validator(golden_root)

    assert result1.returncode == 0, (
        f"First run failed.\nstdout: {result1.stdout}\nstderr: {result1.stderr}"
    )
    assert result2.returncode == 0, (
        f"Second run failed.\nstdout: {result2.stdout}\nstderr: {result2.stderr}"
    )
    assert result1.stdout == result2.stdout, (
        "Validator output changed between runs (not idempotent)."
    )


# ---------------------------------------------------------------------------
# access_config validation
# ---------------------------------------------------------------------------


def test_course_no_access_config_exits_zero(tmp_path: Path) -> None:
    """A COURSE with no access_config is valid (defaults to free)."""
    write_course_with_access(tmp_path, "")
    result = run_validator(tmp_path / "course.md")
    assert result.returncode == 0, (
        f"Course without access_config should validate.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


@pytest.mark.parametrize("access_type", ["free", "application_gated"])
def test_course_shipped_access_types_exit_zero(
    tmp_path: Path, access_type: str
) -> None:
    """A config that declares no `access_types` key falls back to the shipped vocabulary.

    The FLS shipped set (free, application_gated) must validate via that fallback, even
    though the repo config here declares no access_types of its own.
    """
    (tmp_path / ".fls-content.yaml").write_text(
        "admonition_types:\n  - note\n", encoding="utf-8"
    )
    write_course_with_access(
        tmp_path, f"access_config:\n  access_type: {access_type}\n"
    )
    result = run_validator(tmp_path / "course.md")
    assert result.returncode == 0, (
        f"access_type={access_type!r} should be valid by default.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_course_application_form_exits_zero(tmp_path: Path) -> None:
    """A gated course names its application form inside access_config."""
    write_course_with_access(
        tmp_path,
        "access_config:\n"
        "  access_type: application_gated\n"
        "  application_form: ../application_form/form.md\n",
    )
    result = run_validator(tmp_path / "course.md")
    assert result.returncode == 0, (
        f"An access_config naming an application_form should validate.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_course_empty_application_form_exits_nonzero(tmp_path: Path) -> None:
    """An application_form with no path is a typo, not a course with no form."""
    write_course_with_access(
        tmp_path,
        "access_config:\n  access_type: application_gated\n  application_form: ''\n",
    )
    result = run_validator(tmp_path / "course.md")
    assert result.returncode != 0, (
        f"An empty application_form should fail validation.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    combined = result.stdout + result.stderr
    assert "application_form=''" in combined
    assert "Traceback" not in combined, (
        f"Validator output contains a raw traceback:\n{combined}"
    )


def test_course_unknown_access_config_key_exits_nonzero(tmp_path: Path) -> None:
    """An unknown key under access_config is rejected."""
    write_course_with_access(
        tmp_path, "access_config:\n  access_type: free\n  price: 50\n"
    )
    result = run_validator(tmp_path / "course.md")
    assert result.returncode != 0, (
        f"Unknown access_config key should fail validation.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    combined = result.stdout + result.stderr
    assert "['price']" in combined
    assert "Traceback" not in combined, (
        f"Validator output contains a raw traceback:\n{combined}"
    )


def test_course_invalid_access_type_exits_nonzero(tmp_path: Path) -> None:
    """An access_type outside the deployment vocabulary is rejected."""
    write_course_with_access(tmp_path, "access_config:\n  access_type: paid\n")
    result = run_validator(tmp_path / "course.md")
    assert result.returncode != 0, (
        f"Invalid access_type should fail validation.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    combined = result.stdout + result.stderr
    assert "access_type='paid'" in combined
    assert "Traceback" not in combined, (
        f"Validator output contains a raw traceback:\n{combined}"
    )


def test_repo_config_narrows_access_types(tmp_path: Path) -> None:
    """A .fls-content.yaml declaring only `free` rejects application_gated courses."""
    write_repo_config(tmp_path, ["free"])
    write_course_with_access(
        tmp_path, "access_config:\n  access_type: application_gated\n"
    )
    result = run_validator(tmp_path / "course.md")
    assert_validator_fails(
        result, "access_type='application_gated'", "['free']", file="course.md"
    )


def test_repo_config_admits_custom_access_type(tmp_path: Path) -> None:
    """A .fls-content.yaml declaring a custom type accepts a course using it."""
    write_repo_config(tmp_path, ["free", "subscription"])
    write_course_with_access(tmp_path, "access_config:\n  access_type: subscription\n")
    result = run_validator(tmp_path / "course.md")
    assert result.returncode == 0, (
        f"A custom access_type declared in .fls-content.yaml should validate.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_malformed_repo_config_fails(tmp_path: Path) -> None:
    """A malformed .fls-content.yaml is a hard error, not a silent fallback."""
    (tmp_path / ".fls-content.yaml").write_text(
        "access_types: [free\n  broken: : :\n", encoding="utf-8"
    )
    write_course_with_access(tmp_path, "access_config:\n  access_type: free\n")
    result = run_validator(tmp_path / "course.md")
    assert result.returncode != 0, (
        f"A malformed .fls-content.yaml should fail validation.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    combined = result.stdout + result.stderr
    assert "Traceback" not in combined, (
        f"Validator output contains a raw traceback:\n{combined}"
    )


def test_missing_repo_config_fails(tmp_path: Path) -> None:
    """A missing repo-root .fls-content.yaml is a hard error pointing at /fls-content:init."""
    (tmp_path / ".fls-content.yaml").unlink()  # remove the autouse default
    write_course_with_access(tmp_path, "access_config:\n  access_type: free\n")
    result = run_validator(tmp_path / "course.md")
    assert result.returncode != 0, (
        f"A missing .fls-content.yaml should fail validation.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    combined = result.stdout + result.stderr
    assert "Traceback" not in combined, (
        f"Validator output contains a raw traceback:\n{combined}"
    )
    assert "/fls-content:init" in combined, (
        f"Missing-config error should tell the author to run /fls-content:init.\n{combined}"
    )


# ---------------------------------------------------------------------------
# table_of_contents_in_development
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("visibility_block", ["", "visibility: coming_soon\n"])
def test_toc_in_development_exits_zero_for_any_visibility(
    tmp_path: Path, visibility_block: str
) -> None:
    """The flag is independent of visibility, including the default (published).

    An application-gated course can be open for applications while its contents
    are still being written, so the flag must not be coupled to visibility.
    """
    (tmp_path / "course.md").write_text(
        "---\n"
        "content_type: COURSE\n"
        "title: Open For Applications\n"
        f"{visibility_block}"
        "table_of_contents_in_development: true\n"
        "access_config:\n"
        "  access_type: application_gated\n"
        "---\n",
        encoding="utf-8",
    )
    result = run_validator(tmp_path / "course.md")
    assert result.returncode == 0, (
        f"table_of_contents_in_development must not be constrained by visibility.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def write_course_categories(directory: Path, body: str) -> Path:
    """Write a COURSE_CATEGORIES declaration whose `categories:` list is *body*."""
    path = directory / "course_categories.yaml"
    path.write_text(
        f"---\ncontent_type: COURSE_CATEGORIES\ncategories:\n{body}---\n",
        encoding="utf-8",
    )
    return path


def write_categorised_course(directory: Path, category_block: str) -> Path:
    """Write a COURSE role file whose frontmatter includes the given category block."""
    path = directory / "course.md"
    path.write_text(
        f"---\ncontent_type: COURSE\ntitle: My Course\n{category_block}---\n",
        encoding="utf-8",
    )
    return path


@pytest.fixture
def declared_categories(tmp_path: Path) -> Path:
    """Declare `start-here` and `assessment` at the test repo root."""
    return write_course_categories(
        tmp_path,
        "  - slug: start-here\n    title: Start here\n"
        "  - slug: assessment\n    title: Assessment\n",
    )


def reported_fields(result: subprocess.CompletedProcess[str]) -> list[str]:
    """The location each problem in the output is filed under, in order."""
    found = re.findall(r"• Field:(.*)", result.stdout + result.stderr)
    return [location.strip() for location in found]


def assert_validator_fails(
    result: subprocess.CompletedProcess[str],
    *values: str,
    file: str,
    field: str | None = None,
) -> None:
    """The run failed on *file* at *field*, named each of *values*, and did not
    spill a traceback."""
    combined = result.stdout + result.stderr
    assert result.returncode != 0, (
        f"Expected validation to fail.\nstdout: {result.stdout}\nstderr: {result.stderr}"
    )
    assert f"/{file}" in combined, f"Expected {file!r} to be named.\n{combined}"
    if field is not None:
        assert field in reported_fields(result), combined
    for value in values:
        assert value in combined, f"Expected {value!r} in the output.\n{combined}"
    assert "Traceback" not in combined, (
        f"Validator output contains a raw traceback:\n{combined}"
    )


def test_single_category_needs_no_dashboard_category(
    tmp_path: Path, declared_categories: Path
) -> None:
    """One entry in `categories` resolves as the dashboard category on its own."""
    course_dir = tmp_path / "my-course"
    course_dir.mkdir()
    write_categorised_course(course_dir, "categories:\n  - start-here\n")

    result = run_validator(tmp_path, repo_root=tmp_path)
    assert result.returncode == 0, (
        f"A course with a single declared category should validate.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_two_categories_with_dashboard_category_validates(
    tmp_path: Path, declared_categories: Path
) -> None:
    """Two categories plus an explicit `dashboard_category` is valid."""
    course_dir = tmp_path / "my-course"
    course_dir.mkdir()
    write_categorised_course(
        course_dir,
        "categories:\n  - start-here\n  - assessment\ndashboard_category: start-here\n",
    )

    result = run_validator(tmp_path, repo_root=tmp_path)
    assert result.returncode == 0, (
        f"Two categories with an explicit dashboard_category should validate.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_two_categories_without_dashboard_category_fails(
    tmp_path: Path, declared_categories: Path
) -> None:
    """Two categories and no `dashboard_category` leaves the dashboard no choice to make."""
    course_dir = tmp_path / "my-course"
    course_dir.mkdir()
    write_categorised_course(
        course_dir, "categories:\n  - start-here\n  - assessment\n"
    )

    assert_validator_fails(
        run_validator(tmp_path, repo_root=tmp_path),
        "start-here",
        "assessment",
        file="my-course/course.md",
        field="dashboard_category",
    )


def test_dashboard_category_outside_categories_fails(
    tmp_path: Path, declared_categories: Path
) -> None:
    """`dashboard_category` has to be one of the course's own `categories`."""
    course_dir = tmp_path / "my-course"
    course_dir.mkdir()
    write_categorised_course(
        course_dir,
        "categories:\n  - start-here\ndashboard_category: assessment\n",
    )

    assert_validator_fails(
        run_validator(tmp_path, repo_root=tmp_path),
        "'assessment'",
        "['start-here']",
        file="my-course/course.md",
        field="dashboard_category",
    )


def test_undeclared_category_slug_fails(
    tmp_path: Path, declared_categories: Path
) -> None:
    """A slug no `course_categories.yaml` declares is caught across files."""
    course_dir = tmp_path / "my-course"
    course_dir.mkdir()
    write_categorised_course(course_dir, "categories:\n  - nonexistent\n")

    assert_validator_fails(
        run_validator(tmp_path, repo_root=tmp_path),
        "'nonexistent'",
        file="my-course/course.md",
        field="categories[0]",
    )


def test_category_declared_after_the_course_in_walk_order_still_resolves(
    tmp_path: Path, declared_categories: Path
) -> None:
    """The cross-file pass runs after the whole walk, so file order cannot matter.

    `aaa-course/` sorts before `course_categories.yaml`, so the course is parsed
    first and its slug can only resolve once every file has been read.
    """
    course_dir = tmp_path / "aaa-course"
    course_dir.mkdir()
    write_categorised_course(course_dir, "categories:\n  - assessment\n")

    result = run_validator(tmp_path, repo_root=tmp_path)
    assert result.returncode == 0, (
        f"A course parsed before the declaration should still resolve.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_duplicate_category_slug_fails(tmp_path: Path) -> None:
    """Every entry needs its own slug."""
    write_course_categories(
        tmp_path,
        "  - slug: start-here\n    title: Start here\n"
        "  - slug: start-here\n    title: Start again\n",
    )

    assert_validator_fails(
        run_validator(tmp_path, repo_root=tmp_path),
        "'start-here'",
        file="course_categories.yaml",
    )


def test_reserved_category_slug_fails(tmp_path: Path) -> None:
    """The dashboard's built-in section slugs are not available to categories."""
    write_course_categories(tmp_path, "  - slug: history\n    title: History\n")

    assert_validator_fails(
        run_validator(tmp_path, repo_root=tmp_path),
        "'history'",
        file="course_categories.yaml",
    )


def test_second_categories_declaration_fails(tmp_path: Path) -> None:
    """A repo declares its categories exactly once."""
    write_course_categories(tmp_path, "  - slug: start-here\n    title: Start here\n")
    other = tmp_path / "elsewhere"
    other.mkdir()
    write_course_categories(other, "  - slug: assessment\n    title: Assessment\n")

    assert_validator_fails(
        run_validator(tmp_path, repo_root=tmp_path),
        str(other / "course_categories.yaml"),
        file="course_categories.yaml",
    )


def test_categories_declared_inside_a_course_directory_fails(tmp_path: Path) -> None:
    """The declaration belongs at the repo root, not inside a course."""
    course_dir = tmp_path / "my-course"
    course_dir.mkdir()
    write_valid_course(course_dir)
    write_course_categories(course_dir, "  - slug: start-here\n    title: Start here\n")

    assert_validator_fails(
        run_validator(tmp_path, repo_root=tmp_path),
        file="my-course/course_categories.yaml",
    )


def test_retired_singular_category_field_fails(tmp_path: Path) -> None:
    """A leftover `category:` on a course names its replacement in the error."""
    course_dir = tmp_path / "my-course"
    course_dir.mkdir()
    write_categorised_course(course_dir, "category: start-here\n")

    assert_validator_fails(
        run_validator(tmp_path, repo_root=tmp_path),
        "'categories'",
        file="my-course/course.md",
        field="category",
    )


def test_em_dash_in_a_value_does_not_split_the_document(tmp_path: Path) -> None:
    """Only a `---` alone on its line separates YAML documents.

    A `---` written inside a description used to be treated as a separator,
    cutting the value in half and leaving the tail as a bogus second document.
    """
    path = tmp_path / "01. page.yaml"
    path.write_text(
        "---\n"
        "content_type: FORM_PAGE\n"
        "title: A Page\n"
        "description: >-\n"
        "  A dash written in prose\n"
        "  ---\n"
        "  should not split this file.\n"
        "---\n",
        encoding="utf-8",
    )

    result = run_validator(path)
    assert result.returncode == 0, (
        f"A `---` inside a value should stay part of that value.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


# FORM_QUESTION types and bounds


def write_question_page(tmp_path: Path, question_block: str) -> Path:
    """Write a FORM_PAGE yaml whose later documents are *question_block*.

    The page header is the first document; a later document carrying a `question`
    key is read as FORM_QUESTION, which is how an authored form page is shaped.
    """
    path = tmp_path / "01. questions.yaml"
    path.write_text(
        "---\ncontent_type: FORM_PAGE\ntitle: Questions\n---\n" + question_block,
        encoding="utf-8",
    )
    return path


def test_every_question_type_validates(tmp_path: Path) -> None:
    """All twelve question types are accepted, named one by one.

    The types are listed literally rather than derived, so adding a member to the
    live QuestionType without re-syncing this bundle fails here. `extra="forbid"`
    plus a strict enum means a stale copy rejects content that saves cleanly.
    """
    types = [
        "multiple_choice",
        "checkboxes",
        "short_text",
        "long_text",
        "number",
        "file_upload",
        "date",
        "time",
        "email",
        "url",
        "phone",
        "dropdown",
    ]
    block = "".join(f"---\nquestion: Q {t}\ntype: {t}\n" for t in types)

    result = run_validator(write_question_page(tmp_path, block))
    assert result.returncode == 0, (
        f"Every question type should validate.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_bounds_and_decimal_places_are_accepted(tmp_path: Path) -> None:
    """min, max and decimal_places are known fields on the types that take them."""
    block = (
        "---\nquestion: Birth date\ntype: date\nmin: '1900-01-01'\nmax: '2010-12-31'\n"
        "---\nquestion: Years\ntype: number\nmin: 0\nmax: 70\ndecimal_places: 2\n"
        "---\nquestion: Preferred time\ntype: time\nmin: '09:00'\nmax: '17:00'\n"
    )

    result = run_validator(write_question_page(tmp_path, block))
    assert result.returncode == 0, (
        f"Bounds and decimal_places should be accepted.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_unquoted_date_bound_validates(tmp_path: Path) -> None:
    """An unquoted date bound reaches the model as a date and is coerced to str."""
    block = "---\nquestion: Birth date\ntype: date\nmin: 1900-01-01\n"

    result = run_validator(write_question_page(tmp_path, block))
    assert result.returncode == 0, (
        f"An unquoted date bound should validate.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_non_zero_padded_date_bound_validates(tmp_path: Path) -> None:
    """`content_save` accepts a bound whose month and day are not zero-padded.

    Django's parse_date falls back to a permissive regex when date.fromisoformat
    refuses `2010-1-1`. A stdlib-only port of the bounds check would reject this
    here and pass it there — a validator that fails content which saves cleanly,
    which is the whole failure this bundle exists to avoid.
    """
    block = "---\nquestion: Birth date\ntype: date\nmin: 2010-1-1\n"

    result = run_validator(write_question_page(tmp_path, block))
    assert result.returncode == 0, (
        f"A non-zero-padded date bound should validate.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_decimal_places_on_a_short_text_question_fails(tmp_path: Path) -> None:
    """Decimal places mean nothing on a question that has no numeric answer."""
    block = "---\nquestion: Why?\ntype: short_text\ndecimal_places: 2\n"

    result = run_validator(write_question_page(tmp_path, block))
    assert_validator_fails(
        result, "decimal_places", "short_text", file="01. questions.yaml"
    )


def test_min_on_a_checkboxes_question_fails(tmp_path: Path) -> None:
    """A bound needs a type with an order; checkboxes has none."""
    block = "---\nquestion: Pick some\ntype: checkboxes\nmin: '5'\n"

    result = run_validator(write_question_page(tmp_path, block))
    assert_validator_fails(result, "min/max", file="01. questions.yaml")


def test_min_that_does_not_parse_as_a_date_fails(tmp_path: Path) -> None:
    """A bound that does not parse as its own type is an authoring mistake."""
    block = "---\nquestion: Birth date\ntype: date\nmin: banana\n"

    result = run_validator(write_question_page(tmp_path, block))
    assert_validator_fails(result, '"banana"', file="01. questions.yaml")


def test_unquoted_time_bound_that_still_parses_fails(tmp_path: Path) -> None:
    """An unquoted `17:00` is read by YAML as the integer 1020 — i.e. 10:20.

    It parses, so nothing downstream would complain; it just means a different
    time than the author wrote. The shape check is the only thing that catches a
    mistake which silently changes meaning rather than failing.
    """
    block = "---\nquestion: Preferred time\ntype: time\nmax: 17:00\n"

    result = run_validator(write_question_page(tmp_path, block))
    assert_validator_fails(result, '"1020"', file="01. questions.yaml")


def test_a_number_bound_finer_than_the_allowed_decimal_places_fails(
    tmp_path: Path,
) -> None:
    """A bound may not be finer-grained than the answers it is bounding."""
    block = "---\nquestion: Years\ntype: number\nmax: '70.5'\n"

    result = run_validator(write_question_page(tmp_path, block))
    assert_validator_fails(result, '"70.5"', file="01. questions.yaml")


# Shuffle knobs, locked options and keep-together groups


def write_shuffle_form(
    directory: Path, strategy_block: str = "", page_block: str = ""
) -> Path:
    """Write a form directory whose form header and page body are given as YAML."""
    form_dir = directory / "quiz"
    form_dir.mkdir(parents=True)
    (form_dir / "form.md").write_text(
        f"---\ncontent_type: FORM\ntitle: Quiz\n{strategy_block}---\n",
        encoding="utf-8",
    )
    (form_dir / "1. page.yaml").write_text(
        f"---\ncontent_type: FORM_PAGE\ntitle: Page\n---\n{page_block}",
        encoding="utf-8",
    )
    return form_dir


QUIZ_HEADER = "strategy: QUIZ\nquiz_show_incorrect: true\nquiz_pass_percentage: 50\n"


def test_shuffle_knobs_group_and_locked_validate_on_a_quiz(tmp_path: Path) -> None:
    form_dir = write_shuffle_form(
        tmp_path,
        QUIZ_HEADER
        + "shuffle_pages: true\nshuffle_questions: true\nshuffle_options: true\n",
        "---\ncontent: Read this first.\ngroup: reading\n"
        "---\nquestion: Pick one\ntype: multiple_choice\ngroup: reading\n"
        "options:\n  - text: A\n    value: a\n    correct: true\n"
        "  - text: None of the above\n    value: z\n    locked: true\n",
    )

    result = run_validator(form_dir)

    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("knob", "value"),
    [
        ("shuffle_pages", "true"),
        ("shuffle_questions", "true"),
        ("shuffle_options", "true"),
        ("max_attempts", "3"),
        ("retry_wait_minutes", "[5]"),
    ],
)
def test_a_quiz_knob_on_a_non_quiz_form_fails(
    tmp_path: Path, knob: str, value: str
) -> None:
    form_dir = write_shuffle_form(
        tmp_path, f"strategy: CATEGORY_VALUE_SUM\n{knob}: {value}\n"
    )

    result = run_validator(form_dir)

    assert_validator_fails(result, f" {knob} ", file="quiz/form.md")


def test_a_quiz_with_attempt_limit_and_retry_waits_validates(tmp_path: Path) -> None:
    form_dir = write_shuffle_form(
        tmp_path, QUIZ_HEADER + "max_attempts: 3\nretry_wait_minutes: [60, 525600]\n"
    )

    result = run_validator(form_dir)

    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("header", "field", "value"),
    [
        ("retry_wait_minutes: [0]", "", " retry_wait_minutes "),
        ("retry_wait_minutes: [-5]", "", " retry_wait_minutes "),
        ("retry_wait_minutes: [525601]", "", "525600"),
        ("retry_wait_minutes: [true]", "retry_wait_minutes -> 0", "True"),
        ("retry_wait_minutes: [1.5]", "retry_wait_minutes -> 0", "1.5"),
        ("retry_wait_minutes: []", "", " retry_wait_minutes "),
        ("max_attempts: 32768", "max_attempts", "32767"),
    ],
)
def test_an_invalid_attempt_limit_or_retry_wait_fails(
    tmp_path: Path, header: str, field: str, value: str
) -> None:
    form_dir = write_shuffle_form(tmp_path, QUIZ_HEADER + header + "\n")

    result = run_validator(form_dir)

    assert_validator_fails(result, value, file="quiz/form.md", field=field)


@pytest.mark.parametrize("group", ["''", "' padded '"])
def test_a_blank_or_padded_group_fails(tmp_path: Path, group: str) -> None:
    form_dir = write_shuffle_form(
        tmp_path,
        QUIZ_HEADER,
        f"---\nquestion: Why?\ntype: short_text\ngroup: {group}\n",
    )

    result = run_validator(form_dir)

    assert_validator_fails(result, file="quiz/1. page.yaml", field="group")


def test_a_group_on_a_non_quiz_form_fails(tmp_path: Path) -> None:
    form_dir = write_shuffle_form(
        tmp_path,
        "strategy: CATEGORY_VALUE_SUM\n",
        "---\nquestion: Why?\ntype: short_text\ngroup: reading\n",
    )

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        "CATEGORY_VALUE_SUM",
        file="quiz/1. page.yaml",
        field='question "Why?" → group',
    )


def test_a_locked_option_with_shuffle_options_off_fails(tmp_path: Path) -> None:
    form_dir = write_shuffle_form(
        tmp_path,
        QUIZ_HEADER,
        "---\nquestion: Pick one\ntype: multiple_choice\n"
        "options:\n  - text: A\n    value: a\n    correct: true\n"
        "  - text: None of the above\n    value: z\n    locked: true\n",
    )

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        '"None of the above"',
        "shuffle_options: true",
        file="quiz/1. page.yaml",
        field='question "Pick one" → options',
    )


def test_a_locked_option_on_a_non_quiz_form_says_to_remove_locked(
    tmp_path: Path,
) -> None:
    form_dir = write_shuffle_form(
        tmp_path,
        "strategy: CATEGORY_VALUE_SUM\n",
        "---\nquestion: Pick one\ntype: multiple_choice\n"
        "options:\n  - text: A\n    value: a\n"
        "  - text: None of the above\n    value: z\n    locked: true\n",
    )

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        '"None of the above"',
        "CATEGORY_VALUE_SUM",
        file="quiz/1. page.yaml",
        field='question "Pick one" → options',
    )
    assert "shuffle_options: true" not in result.stdout + result.stderr


def test_a_split_group_fails(tmp_path: Path) -> None:
    form_dir = write_shuffle_form(
        tmp_path,
        QUIZ_HEADER + "shuffle_questions: true\n",
        "---\nquestion: First?\ntype: short_text\ngroup: reading\n"
        "---\nquestion: Between?\ntype: short_text\n"
        "---\nquestion: Last?\ntype: short_text\ngroup: reading\n",
    )

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        '"reading"',
        '"Between?"',
        file="quiz/1. page.yaml",
        field='question "Last?" → group',
    )


def test_a_group_on_two_pages_fails(tmp_path: Path) -> None:
    form_dir = write_shuffle_form(
        tmp_path,
        QUIZ_HEADER + "shuffle_questions: true\n",
        "---\nquestion: First?\ntype: short_text\ngroup: reading\n",
    )
    (form_dir / "2. other.yaml").write_text(
        "---\ncontent_type: FORM_PAGE\ntitle: Other\n---\n"
        "question: Second?\ntype: short_text\ngroup: reading\n",
        encoding="utf-8",
    )

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        '"reading"',
        '"Page"',
        '"Other"',
        file="quiz/2. other.yaml",
        field='question "Second?" → group',
    )


# ---------------------------------------------------------------------------
# price
# ---------------------------------------------------------------------------


def write_course_with_price(directory: Path, price_block: str) -> Path:
    """Write a COURSE role file whose frontmatter includes the given price block.

    *price_block* is raw YAML inserted into the frontmatter (e.g.
    "price:\n  kind: fixed\n  amount: \"1499.00\"\n").
    """
    path = directory / "course.md"
    path.write_text(
        f"---\ncontent_type: COURSE\ntitle: My Course\n{price_block}---\n",
        encoding="utf-8",
    )
    return path


def test_spec_example_price_frontmatter_validates(tmp_path: Path) -> None:
    """The discounted price example given in the spec validates cleanly."""
    result = run_validator(
        write_course_with_price(
            tmp_path,
            "price:\n"
            "  kind: discounted\n"
            '  amount: "1499.00"\n'
            '  sale_amount: "999.00"\n'
            "  sale_ends_on: 2026-12-31\n"
            "  currency: ZAR\n"
            "  tax_note: incl. VAT\n",
        )
    )
    assert result.returncode == 0, (
        f"The spec's example price frontmatter should validate.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_open_ended_range_price_validates(tmp_path: Path) -> None:
    """A range with a low amount and no high amount reads as "From X"."""
    result = run_validator(
        write_course_with_price(
            tmp_path,
            'price:\n  kind: range\n  low_amount: "500.00"\n  currency: ZAR\n',
        )
    )
    assert result.returncode == 0, (
        f"An open-ended range price should validate.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_price_unknown_currency_fails(tmp_path: Path) -> None:
    """An unrecognised currency code is rejected."""
    result = run_validator(
        write_course_with_price(
            tmp_path,
            'price:\n  kind: fixed\n  amount: "100.00"\n  currency: ZZZ\n',
        )
    )
    assert_validator_fails(result, "'ZZZ'", file="course.md", field="price -> fixed")


def test_price_too_many_decimal_places_with_explicit_currency_fails(
    tmp_path: Path,
) -> None:
    """JPY has no minor units, so half a yen is rejected."""
    result = run_validator(
        write_course_with_price(
            tmp_path,
            'price:\n  kind: fixed\n  amount: "1500.50"\n  currency: JPY\n',
        )
    )
    assert_validator_fails(
        result, "amount:", "JPY", file="course.md", field="price -> fixed"
    )


def test_price_amount_too_large_for_the_column_fails(tmp_path: Path) -> None:
    """The amount column holds at most nine digits before the decimal point."""
    result = run_validator(
        write_course_with_price(
            tmp_path,
            'price:\n  kind: fixed\n  amount: "1000000000"\n  currency: IDR\n',
        )
    )
    assert_validator_fails(result, "amount:", file="course.md", field="price -> fixed")


def test_price_more_decimal_places_than_the_column_fails(tmp_path: Path) -> None:
    """CLF allows four decimal places, but the amount column stores only three."""
    result = run_validator(
        write_course_with_price(
            tmp_path,
            'price:\n  kind: fixed\n  amount: "0.1234"\n  currency: CLF\n',
        )
    )
    assert_validator_fails(
        result, "amount:", " 3 ", file="course.md", field="price -> fixed"
    )


def test_price_sale_not_below_original_fails(tmp_path: Path) -> None:
    """A sale_amount that is not less than amount is an authoring mistake."""
    result = run_validator(
        write_course_with_price(
            tmp_path,
            "price:\n"
            "  kind: discounted\n"
            '  amount: "100.00"\n'
            '  sale_amount: "100.00"\n'
            "  currency: ZAR\n",
        )
    )
    assert_validator_fails(
        result, "sale_amount:", file="course.md", field="price -> discounted"
    )


def test_price_low_not_below_high_fails(tmp_path: Path) -> None:
    """A low_amount that is not less than high_amount is an authoring mistake."""
    result = run_validator(
        write_course_with_price(
            tmp_path,
            "price:\n"
            "  kind: range\n"
            '  low_amount: "100.00"\n'
            '  high_amount: "100.00"\n'
            "  currency: ZAR\n",
        )
    )
    assert_validator_fails(
        result, "high_amount:", file="course.md", field="price -> range"
    )


def test_price_bare_number_amount_fails(tmp_path: Path) -> None:
    """An unquoted amount is read through YAML's float parser -- refused."""
    result = run_validator(
        write_course_with_price(
            tmp_path,
            "price:\n  kind: fixed\n  amount: 100.00\n  currency: ZAR\n",
        )
    )
    assert_validator_fails(result, file="course.md", field="price -> fixed -> amount")


def test_price_unknown_kind_fails(tmp_path: Path) -> None:
    """A `kind` outside the four known shapes fails the discriminated union."""
    result = run_validator(
        write_course_with_price(
            tmp_path,
            'price:\n  kind: subscription\n  amount: "100.00"\n',
        )
    )
    assert result.returncode != 0, (
        f"An unknown price kind should fail validation.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    combined = result.stdout + result.stderr
    assert "Traceback" not in combined, (
        f"Validator output contains a raw traceback:\n{combined}"
    )


def test_price_currency_on_on_request_fails(tmp_path: Path) -> None:
    """`on_request` carries no currency -- extra="forbid" rejects it."""
    result = run_validator(
        write_course_with_price(
            tmp_path, "price:\n  kind: on_request\n  currency: ZAR\n"
        )
    )
    assert result.returncode != 0, (
        f"A currency on an on_request price should fail validation.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    combined = result.stdout + result.stderr
    assert "Traceback" not in combined, (
        f"Validator output contains a raw traceback:\n{combined}"
    )


def test_price_no_currency_and_three_decimal_places_passes(tmp_path: Path) -> None:
    """With no currency anywhere, the standalone validator skips the decimal check."""
    result = run_validator(
        write_course_with_price(
            tmp_path, 'price:\n  kind: fixed\n  amount: "1499.123"\n'
        )
    )
    assert result.returncode == 0, (
        f"A price with no currency should skip the decimal-place check.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def write_article(directory: Path, name: str, extra: str = "", body: str = "") -> Path:
    """Write an ARTICLE file with the given extra frontmatter lines and body."""
    path = directory / name
    path.write_text(
        "---\ncontent_type: ARTICLE\ntitle: An Article\n"
        f"published_on: 2026-01-15\n{extra}---\n\n{body}\n",
        encoding="utf-8",
    )
    return path


def make_content_tree(tmp_path: Path) -> Path:
    """Return an empty `content` directory beside the test's repo-root config."""
    content = tmp_path / "content"
    content.mkdir()
    return content


def test_tree_with_articles_and_all_widgets_passes(tmp_path: Path) -> None:
    """Two articles and a course using every widget validate cleanly."""
    content = make_content_tree(tmp_path)
    write_article(content, "first-article.md")
    write_article(content, "second-article.md")
    course_dir = content / "my-course"
    course_dir.mkdir()
    write_valid_course(course_dir)
    (content / "landing.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Landing\n---\n\n"
        '<c-article-link path="first-article.md"></c-article-link>\n\n'
        '<c-article-card path="second-article.md"></c-article-card>\n\n'
        '<c-course-card path="my-course/course.md"></c-course-card>\n',
        encoding="utf-8",
    )

    result = run_validator(content)

    assert result.returncode == 0, (
        f"Articles and widgets should validate.\n"
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )


def test_broken_course_card_path_fails_and_names_the_path(tmp_path: Path) -> None:
    """A c-course-card pointing at no file fails and the output names the path."""
    content = make_content_tree(tmp_path)
    (content / "landing.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Landing\n---\n\n"
        '<c-course-card path="missing/course.md"></c-course-card>\n',
        encoding="utf-8",
    )

    result = run_validator(content)

    assert result.returncode != 0
    assert "missing/course.md" in result.stdout + result.stderr


def test_duplicate_article_slugs_fail(tmp_path: Path) -> None:
    """Two articles resolving to the same slug fail validation."""
    content = make_content_tree(tmp_path)
    write_article(content, "one.md", extra="slug: shared\n")
    write_article(content, "two.md", extra="slug: shared\n")

    result = run_validator(content)

    assert result.returncode != 0
    assert "shared" in result.stdout + result.stderr


def test_duplicate_course_slugs_fail(tmp_path: Path) -> None:
    """Two course files declaring the same slug fail validation."""
    content = make_content_tree(tmp_path)
    for name in ("first", "second"):
        directory = content / name
        directory.mkdir()
        write_course_with_access(directory, "slug: onboarding\n")

    result = run_validator(content)

    assert result.returncode != 0
    assert "'onboarding'" in result.stdout + result.stderr


def test_article_with_category_fails(tmp_path: Path) -> None:
    """`category` belongs to courses, so an article carrying it is rejected."""
    content = make_content_tree(tmp_path)
    write_article(content, "categorised.md", extra="category: general\n")

    result = run_validator(content)

    assert result.returncode != 0
    assert "category" in result.stdout + result.stderr


def test_article_with_image_and_alt_passes(tmp_path: Path) -> None:
    """An article may carry an image when it also says what the image shows."""
    content = make_content_tree(tmp_path)
    (content / "pic.png").write_bytes(b"png")
    write_article(content, "pictured.md", extra="image: pic.png\nimage_alt: A chart\n")

    result = run_validator(content)

    assert result.returncode == 0, result.stdout + result.stderr


def test_article_with_image_and_empty_alt_passes(tmp_path: Path) -> None:
    """An empty `image_alt` marks the image as decorative and is accepted."""
    content = make_content_tree(tmp_path)
    (content / "pic.png").write_bytes(b"png")
    write_article(content, "pictured.md", extra='image: pic.png\nimage_alt: ""\n')

    result = run_validator(content)

    assert result.returncode == 0, result.stdout + result.stderr


def test_article_image_without_alt_fails(tmp_path: Path) -> None:
    """An article image with no `image_alt` is rejected."""
    content = make_content_tree(tmp_path)
    write_article(content, "pictured.md", extra="image: pic.png\n")

    result = run_validator(content)

    assert result.returncode != 0
    assert "image_alt" in result.stdout + result.stderr


def test_article_image_missing_file_fails(tmp_path: Path) -> None:
    """An article image path that matches no file in the tree is rejected."""
    content = make_content_tree(tmp_path)
    write_article(
        content, "pictured.md", extra="image: missing.png\nimage_alt: A chart\n"
    )

    result = run_validator(content)

    assert_validator_fails(result, file="content/pictured.md", field="image")


def test_article_image_not_an_image_file_fails(tmp_path: Path) -> None:
    """An article image path without an image extension is rejected."""
    content = make_content_tree(tmp_path)
    (content / "notes.txt").write_text("not an image")
    write_article(
        content, "pictured.md", extra="image: notes.txt\nimage_alt: A chart\n"
    )

    result = run_validator(content)

    assert_validator_fails(result, file="content/pictured.md", field="image")


def write_course_with_children(directory: Path, children_block: str) -> Path:
    """Write a COURSE file whose frontmatter ends with the given `children:` block."""
    path = directory / "course.md"
    path.write_text(
        f"---\ncontent_type: COURSE\ntitle: My Course\n{children_block}---\n",
        encoding="utf-8",
    )
    return path


def write_part_tree(content: Path) -> Path:
    """Write a `part/` directory holding a part.yaml, a topic, a form and a nested part."""
    part = content / "part"
    (part / "02. sub").mkdir(parents=True)
    (part / "part.yaml").write_text(
        "content_type: COURSE_PART\ntitle: A Part\n", encoding="utf-8"
    )
    write_valid_topic(part, "01. intro.md")
    (part / "03. quiz.md").write_text(
        "---\ncontent_type: FORM\ntitle: Quiz\nstrategy: QUIZ\n"
        "quiz_show_incorrect: true\nquiz_pass_percentage: 70\n---\n",
        encoding="utf-8",
    )
    (part / "02. sub" / "part.yaml").write_text(
        "content_type: COURSE_PART\ntitle: Sub Part\n", encoding="utf-8"
    )
    return part


def test_due_key_on_a_topic_entry_validates(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    write_valid_topic(content, "intro.md")
    write_course_with_children(
        content, "children:\n- path: intro.md\n  due_days_after_registration: 3\n"
    )

    result = run_validator(content)

    assert result.returncode == 0, result.stdout + result.stderr


def test_course_placing_a_part_with_a_nested_list_validates(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    write_part_tree(content)
    write_course_with_children(
        content,
        "children:\n- path: part/part.yaml\n  children:\n"
        "  - path: 01. intro.md\n    due_date: 2026-03-14\n"
        "  - path: 03. quiz.md\n    no_due_date: true\n",
    )

    result = run_validator(content)

    assert result.returncode == 0, result.stdout + result.stderr


def test_overrides_on_an_entry_fails(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    write_valid_topic(content, "intro.md")
    write_course_with_children(
        content, "children:\n- path: intro.md\n  overrides:\n    title: Other\n"
    )

    result = run_validator(content)

    assert_validator_fails(
        result, file="content/course.md", field="children -> 0 -> overrides"
    )


def test_no_due_date_beside_a_due_key_fails(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    write_valid_topic(content, "intro.md")
    write_course_with_children(
        content,
        "children:\n- path: intro.md\n  no_due_date: true\n"
        "  due_days_after_registration: 3\n",
    )

    result = run_validator(content)

    assert_validator_fails(
        result,
        "intro.md:",
        "no_due_date",
        file="content/course.md",
        field="children -> 0",
    )


def test_keyless_nested_entry_fails(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    write_part_tree(content)
    write_course_with_children(
        content,
        "children:\n- path: part/part.yaml\n  children:\n  - path: 01. intro.md\n",
    )

    result = run_validator(content)

    assert_validator_fails(
        result,
        "01. intro.md:",
        file="content/course.md",
        field="children -> 0 -> children -> 0",
    )


def test_due_key_on_an_activity_entry_fails(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    (content / "task.md").write_text(
        "---\ncontent_type: ACTIVITY\ntitle: Task\n---\n", encoding="utf-8"
    )
    write_course_with_children(
        content, "children:\n- path: task.md\n  due_days_after_registration: 3\n"
    )

    result = run_validator(content)

    assert_validator_fails(
        result, " ACTIVITY ", "task.md", file="content/course.md", field="children[0]"
    )


def test_due_key_on_an_article_entry_fails(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    write_article(content, "news.md")
    write_course_with_children(
        content, "children:\n- path: news.md\n  due_days_after_registration: 3\n"
    )

    result = run_validator(content)

    assert_validator_fails(
        result, " ARTICLE ", "news.md", file="content/course.md", field="children[0]"
    )


def test_due_key_on_a_part_entry_fails(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    write_part_tree(content)
    write_course_with_children(
        content, "children:\n- path: part/part.yaml\n  no_due_date: true\n"
    )

    result = run_validator(content)

    assert_validator_fails(
        result,
        " COURSE_PART ",
        "part/part.yaml",
        file="content/course.md",
        field="children[0]",
    )


def test_nested_list_on_a_topic_entry_fails(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    write_valid_topic(content, "intro.md")
    write_course_with_children(
        content,
        "children:\n- path: intro.md\n  children:\n"
        "  - path: other.md\n    no_due_date: true\n",
    )

    result = run_validator(content)

    assert_validator_fails(
        result,
        " TOPIC ",
        "intro.md",
        file="content/course.md",
        field="children[0].children",
    )


def test_nested_list_in_a_part_yaml_entry_fails(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    part = write_part_tree(content)
    (part / "part.yaml").write_text(
        "content_type: COURSE_PART\ntitle: A Part\nchildren:\n"
        "- path: 02. sub/part.yaml\n  children:\n"
        "  - path: x.md\n    no_due_date: true\n",
        encoding="utf-8",
    )

    result = run_validator(content)

    assert_validator_fails(
        result, "02. sub/part.yaml", file="part/part.yaml", field="children[0].children"
    )


def test_nested_path_naming_nothing_in_the_part_lists_the_parts_children(
    tmp_path: Path,
) -> None:
    content = make_content_tree(tmp_path)
    write_part_tree(content)
    write_course_with_children(
        content,
        "children:\n- path: part/part.yaml\n  children:\n"
        "  - path: 09. missing.md\n    no_due_date: true\n",
    )

    result = run_validator(content)

    assert_validator_fails(
        result,
        "09. missing.md",
        "01. intro.md",
        "03. quiz.md",
        file="content/course.md",
        field="children[0].children[0]",
    )


def test_nested_path_naming_nothing_in_a_part_outside_the_directory_fails(
    tmp_path: Path,
) -> None:
    """A course placing a part from a sibling directory is checked against that part even
    though only the course's directory is validated."""
    content = make_content_tree(tmp_path)
    write_part_tree(content)
    course_dir = content / "placement"
    course_dir.mkdir()
    write_course_with_children(
        course_dir,
        "children:\n- path: ../part/part.yaml\n  children:\n"
        "  - path: 09. missing.md\n    no_due_date: true\n",
    )

    result = run_validator(course_dir, repo_root=tmp_path)

    assert_validator_fails(
        result,
        "01. intro.md",
        file="content/placement/course.md",
        field="children[0].children[0]",
    )


def test_a_child_named_twice_in_a_course_fails(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    write_valid_topic(content, "intro.md")
    write_course_with_children(
        content, "children:\n- path: intro.md\n- path: ./intro.md\n"
    )

    result = run_validator(content)

    assert_validator_fails(
        result, "intro.md", file="content/course.md", field="children[1]"
    )


def test_nested_path_naming_a_part_fails(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    write_part_tree(content)
    write_course_with_children(
        content,
        "children:\n- path: part/part.yaml\n  children:\n"
        "  - path: 02. sub/part.yaml\n    no_due_date: true\n",
    )

    result = run_validator(content)

    assert_validator_fails(
        result,
        " COURSE_PART",
        "02. sub/part.yaml",
        file="content/course.md",
        field="children[0].children[0]",
    )


def test_nested_list_naming_the_same_child_twice_fails(tmp_path: Path) -> None:
    content = make_content_tree(tmp_path)
    write_part_tree(content)
    write_course_with_children(
        content,
        "children:\n- path: part/part.yaml\n  children:\n"
        "  - path: 01. intro.md\n    no_due_date: true\n"
        "  - path: 01. intro.md\n    due_date: 2026-03-14\n",
    )

    result = run_validator(content)

    assert_validator_fails(
        result,
        "01. intro.md",
        file="content/course.md",
        field="children[0].children[1]",
    )


DEMO_CONTENT = Path(__file__).resolve().parents[4] / "demo_content"


def _copy_demo_content(tmp_path: Path) -> Path:
    """Copy the shipped demo tree beside a config naming the shipped access types."""
    write_repo_config(tmp_path, ["free", "application_gated"])
    content = tmp_path / "demo_content"
    shutil.copytree(DEMO_CONTENT, content)
    return content


# ---------------------------------------------------------------------------
# due dates and the course time limit
# ---------------------------------------------------------------------------


def write_topic_with_front_matter(directory: Path, extra: str) -> Path:
    path = directory / "01. intro.md"
    path.write_text(
        f"---\ncontent_type: TOPIC\ntitle: Intro\n{extra}---\n\nBody\n",
        encoding="utf-8",
    )
    return path


def write_form_with_front_matter(directory: Path, extra: str) -> Path:
    path = directory / "form.md"
    path.write_text(
        f"---\ncontent_type: FORM\ntitle: Quiz\nstrategy: UNSCORED\n{extra}---\n",
        encoding="utf-8",
    )
    return path


def test_topic_with_a_due_date_and_time_validates(tmp_path: Path) -> None:
    result = run_validator(
        write_topic_with_front_matter(
            tmp_path, 'due_date: 2026-03-14\ndue_time: "17:00"\n'
        )
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_form_with_due_days_after_registration_validates(tmp_path: Path) -> None:
    result = run_validator(
        write_form_with_front_matter(tmp_path, "due_days_after_registration: 21\n")
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_course_with_a_time_limit_validates(tmp_path: Path) -> None:
    path = tmp_path / "course.md"
    path.write_text(
        "---\ncontent_type: COURSE\ntitle: Timed\ntime_limit_days: 90\n---\n",
        encoding="utf-8",
    )

    result = run_validator(path)

    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("extra", "field", "value"),
    [
        ("due_date: 2026-03-14 00:00:00\n", "due_date", "2026-03-14"),
        ("due_time: 17:00\ndue_days_after_registration: 1\n", "due_time", '"17:00"'),
        ('due_time: "17:00"\n', "", " due_time "),
        (
            "due_date: 2026-03-14\ndue_days_after_registration: 3\n",
            "",
            " due_days_after_registration",
        ),
        ("due_days_after_registration: -1\n", "due_days_after_registration", "-1"),
        ('due_days_after_registration: "14"\n', "due_days_after_registration", "14"),
    ],
)
def test_topic_with_an_invalid_due_field_fails_naming_the_field(
    tmp_path: Path, extra: str, field: str, value: str
) -> None:
    result = run_validator(write_topic_with_front_matter(tmp_path, extra))

    assert_validator_fails(result, value, file="01. intro.md", field=field)


def test_form_with_an_invalid_due_field_fails(tmp_path: Path) -> None:
    result = run_validator(
        write_form_with_front_matter(tmp_path, "due_days_after_registration: -2\n")
    )

    assert_validator_fails(result, file="form.md", field="due_days_after_registration")


@pytest.mark.parametrize("value", ["0", '"90"'])
def test_course_with_an_invalid_time_limit_fails(tmp_path: Path, value: str) -> None:
    path = tmp_path / "course.md"
    path.write_text(
        f"---\ncontent_type: COURSE\ntitle: Timed\ntime_limit_days: {value}\n---\n",
        encoding="utf-8",
    )

    result = run_validator(path)

    assert_validator_fails(result, file="course.md", field="time_limit_days")


@pytest.mark.fls_internal
def test_the_shipped_demo_content_passes(tmp_path: Path) -> None:
    content = _copy_demo_content(tmp_path)

    result = run_validator(content, repo_root=tmp_path)

    assert result.returncode == 0, (
        f"The demo tree should validate.\nstdout: {result.stdout}\nstderr: {result.stderr}"
    )


@pytest.mark.fls_internal
def test_a_broken_course_card_path_in_the_demo_content_fails(tmp_path: Path) -> None:
    content = _copy_demo_content(tmp_path)
    article = (
        content / "functionality_demo_articles" / "getting-started-with-articles.md"
    )
    article.write_text(
        article.read_text(encoding="utf-8").replace(
            "../functionality_demo_price_fixed/course.md",
            "../no_such_demo/course.md",
        ),
        encoding="utf-8",
    )

    result = run_validator(content, repo_root=tmp_path)

    assert result.returncode != 0
    assert "no_such_demo/course.md" in result.stdout + result.stderr


def write_gated_form(directory: Path, source_slug: str) -> Path:
    """An UNSCORED form whose second page is gated on the first page's question."""
    form_dir = directory / "a-form"
    form_dir.mkdir()
    (form_dir / "form.md").write_text(
        "---\ncontent_type: FORM\ntitle: A Form\nstrategy: UNSCORED\n---\n",
        encoding="utf-8",
    )
    (form_dir / "1. first.yaml").write_text(
        "---\ncontent_type: FORM_PAGE\ntitle: First\n---\n"
        "question: Who pays?\nslug: employer_pays\ntype: multiple_choice\n"
        'options:\n  - text: "Yes"\n    value: "yes"\n  - text: "No"\n    value: "no"\n',
        encoding="utf-8",
    )
    (form_dir / "2. second.yaml").write_text(
        "---\ncontent_type: FORM_PAGE\ntitle: Second\n"
        f'when:\n  question: {source_slug}\n  equals: "yes"\n---\n',
        encoding="utf-8",
    )
    return form_dir


def test_a_valid_gated_form_validates(tmp_path: Path) -> None:
    result = run_validator(write_gated_form(tmp_path, "employer_pays"))

    assert result.returncode == 0, result.stdout + result.stderr


def test_a_condition_naming_an_unknown_slug_fails(tmp_path: Path) -> None:
    result = run_validator(write_gated_form(tmp_path, "employer_pay"))

    assert_validator_fails(
        result,
        '"employer_pay"',
        "employer_pays",
        file="a-form/2. second.yaml",
        field='page "Second" → when',
    )


def test_validation_header_counts_problems(tmp_path: Path) -> None:
    content = tmp_path / "content"
    content.mkdir()
    (content / "intro.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Intro\n---\n\nBody.\n", encoding="utf-8"
    )
    (content / "course.md").write_text(
        "---\ncontent_type: COURSE\ntitle: A Course\nchildren:\n"
        "  - path: intro.md\n  - path: intro.md\n  - path: intro.md\n---\n",
        encoding="utf-8",
    )

    result = run_validator(content)

    assert reported_fields(result) == ["children[1]", "children[2]"]
    assert "2 problems" in result.stdout + result.stderr


def write_sections_form(
    directory: Path, form_sections: str = "", question_sections: str = ""
) -> Path:
    """Write a form directory with one question, a part and a topic beside it."""
    form_dir = directory / "quiz"
    form_dir.mkdir(parents=True)
    (form_dir / "form.md").write_text(
        "---\ncontent_type: FORM\ntitle: Quiz\nstrategy: CATEGORY_VALUE_SUM\n"
        f"{form_sections}---\n",
        encoding="utf-8",
    )
    (form_dir / "1. page.yaml").write_text(
        "---\ncontent_type: FORM_PAGE\ntitle: Page\n"
        f"---\nquestion: Which topic?\ntype: short_text\n{question_sections}",
        encoding="utf-8",
    )
    (form_dir / "part.yaml").write_text(
        "---\ncontent_type: COURSE_PART\ntitle: A Part\n---\n", encoding="utf-8"
    )
    (form_dir / "topic.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: A Topic\n---\n\nBody.\n", encoding="utf-8"
    )
    return form_dir


def test_valid_sections_on_form_and_question_exit_zero(tmp_path: Path) -> None:
    """Sections naming a part and a topic validate, on a form and on a question."""
    form_dir = write_sections_form(
        tmp_path, "sections: [part.yaml]\n", "sections: [topic.md]\n"
    )

    result = run_validator(form_dir)

    assert result.returncode == 0, result.stdout + result.stderr


def test_section_path_with_no_file_fails(tmp_path: Path) -> None:
    """A sections entry with no file behind it names the question and the path."""
    form_dir = write_sections_form(tmp_path, question_sections="sections: [gone.md]\n")

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        "gone.md",
        file="quiz/1. page.yaml",
        field='question "Which topic?" → sections[0]',
    )


def test_section_naming_a_form_fails(tmp_path: Path) -> None:
    """A sections entry must be a part or a topic, not another content type."""
    form_dir = write_sections_form(tmp_path, "sections: [form.md]\n")

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        " FORM",
        "COURSE_PART",
        file="quiz/form.md",
        field="sections[0]",
    )


def test_section_named_twice_fails(tmp_path: Path) -> None:
    """The same section named twice in one list is rejected."""
    form_dir = write_sections_form(
        tmp_path, question_sections="sections: [topic.md, topic.md]\n"
    )

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        "topic.md",
        file="quiz/1. page.yaml",
        field='question "Which topic?" → sections[1]',
    )


def test_section_in_sibling_directory_is_checked(tmp_path: Path) -> None:
    """A target outside the validated directory is read from disk and type-checked."""
    form_dir = write_sections_form(tmp_path, "sections: [../other/form.md]\n")
    other = tmp_path / "other"
    other.mkdir()
    (other / "form.md").write_text(
        "---\ncontent_type: FORM\ntitle: Other\nstrategy: CATEGORY_VALUE_SUM\n---\n",
        encoding="utf-8",
    )

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        str(other / "form.md"),
        " FORM",
        file="quiz/form.md",
        field="sections[0]",
    )


def test_section_topic_in_sibling_directory_passes(tmp_path: Path) -> None:
    """A topic beside the validated directory is an accepted section."""
    form_dir = write_sections_form(tmp_path, "sections: [../other/topic.md]\n")
    other = tmp_path / "other"
    other.mkdir()
    (other / "topic.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Other\n---\n\nBody.\n", encoding="utf-8"
    )

    result = run_validator(form_dir)

    assert result.returncode == 0, result.stdout + result.stderr


# A course's reference: list.

_PART_FILE = "---\ncontent_type: COURSE_PART\ntitle: A Part\n---\n"
_TOPIC_FILE = "---\ncontent_type: TOPIC\ntitle: A Topic\n---\n"


def _course_dir(tmp_path: Path) -> Path:
    course_dir = tmp_path / "course_dir"
    course_dir.mkdir()
    return course_dir


def _write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def write_reference_course(
    directory: Path, *, children: list[str] | None, reference_block: str
) -> Path:
    """A course.md with an optional children: list and a literal reference: block."""
    children_block = ""
    if children is not None:
        children_block = "children:\n" + "".join(f"  - path: {c}\n" for c in children)
    return _write(
        directory / "course.md",
        f"---\ncontent_type: COURSE\ntitle: A Course\n{children_block}"
        f"{reference_block}---\n",
    )


def _reference_block(*paths: str) -> str:
    return "reference:\n" + "".join(f"  - path: {p}\n" for p in paths)


def _part_listing(path: Path, children: list[str]) -> Path:
    listed = "".join(f"  - path: {c}\n" for c in children)
    return _write(
        path,
        f"---\ncontent_type: COURSE_PART\ntitle: A Part\nchildren:\n{listed}---\n",
    )


@pytest.mark.parametrize(
    "key",
    [
        "due_date: 2026-03-14",
        "due_time: '09:00'",
        "due_days_after_registration: 3",
        "no_due_date: true",
        "children: []",
    ],
)
def test_reference_entry_with_a_due_key_or_children_fails(
    tmp_path: Path, key: str
) -> None:
    course_dir = _course_dir(tmp_path)
    _write(course_dir / "glossary" / "part.yaml", _PART_FILE)
    write_reference_course(
        course_dir,
        children=None,
        reference_block=f"reference:\n  - path: glossary/part.yaml\n    {key}\n",
    )

    result = run_validator(course_dir)

    assert_validator_fails(
        result,
        f" {key.split(':')[0]}:",
        file="course_dir/course.md",
        field="reference -> 0",
    )


def test_bare_string_reference_entry_fails(tmp_path: Path) -> None:
    course_dir = _course_dir(tmp_path)
    write_reference_course(
        course_dir,
        children=None,
        reference_block="reference:\n  - glossary/part.yaml\n",
    )

    result = run_validator(course_dir)

    assert_validator_fails(
        result,
        "'glossary/part.yaml'",
        file="course_dir/course.md",
        field="reference -> 0",
    )


def test_reference_key_in_a_part_file_fails(tmp_path: Path) -> None:
    course_dir = _course_dir(tmp_path)
    _write(
        course_dir / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: A Part\n"
        "reference:\n  - path: other/part.yaml\n---\n",
    )

    result = run_validator(course_dir)

    assert_validator_fails(result, file="course_dir/part.yaml", field="reference")


def test_reference_directory_is_not_auto_discovered_as_course_children(
    tmp_path: Path,
) -> None:
    course_dir = _course_dir(tmp_path)
    write_reference_course(
        course_dir,
        children=None,
        reference_block=_reference_block("reference/part.yaml"),
    )
    write_valid_topic(course_dir)
    _write(course_dir / "reference" / "part.yaml", _PART_FILE)

    result = run_validator(course_dir)

    assert result.returncode == 0, result.stdout + result.stderr


def test_reference_part_under_a_skipped_folder_fails(tmp_path: Path) -> None:
    course_dir = _course_dir(tmp_path)
    _write(course_dir / "_drafts" / "Glossary" / "part.yaml", _PART_FILE)
    write_reference_course(
        course_dir,
        children=["01. intro.md"],
        reference_block=_reference_block("_drafts/Glossary/part.yaml"),
    )
    write_valid_topic(course_dir)

    result = run_validator(course_dir)

    assert_validator_fails(
        result,
        "_drafts/Glossary/part.yaml",
        file="course_dir/course.md",
        field="reference[0]",
    )


def test_part_named_twice_in_a_reference_list_fails(tmp_path: Path) -> None:
    course_dir = _course_dir(tmp_path)
    _write(course_dir / "glossary" / "part.yaml", _PART_FILE)
    write_reference_course(
        course_dir,
        children=["01. intro.md"],
        reference_block=_reference_block("glossary/part.yaml", "./glossary/part.yaml"),
    )
    write_valid_topic(course_dir)

    result = run_validator(course_dir)

    assert_validator_fails(
        result,
        "'glossary/part.yaml'",
        file="course_dir/course.md",
        field="reference[1]",
    )


@pytest.mark.parametrize("explicit_children", [True, False])
def test_reference_part_that_is_also_a_child_fails(
    tmp_path: Path, explicit_children: bool
) -> None:
    course_dir = _course_dir(tmp_path)
    _write(course_dir / "glossary" / "part.yaml", _PART_FILE)
    write_reference_course(
        course_dir,
        children=["glossary/part.yaml"] if explicit_children else None,
        reference_block=_reference_block("glossary/part.yaml"),
    )

    result = run_validator(course_dir)

    assert_validator_fails(
        result, "glossary/part.yaml", file="course_dir/course.md", field="reference[0]"
    )


def test_reference_entry_naming_nothing_fails(tmp_path: Path) -> None:
    course_dir = _course_dir(tmp_path)
    write_valid_topic(course_dir)
    write_reference_course(
        course_dir,
        children=["01. intro.md"],
        reference_block=_reference_block("missing/part.yaml"),
    )

    result = run_validator(course_dir)

    assert_validator_fails(
        result, "missing/part.yaml", file="course_dir/course.md", field="reference[0]"
    )


def test_reference_entry_naming_an_ignored_path_fails(tmp_path: Path) -> None:
    course_dir = _course_dir(tmp_path)
    write_valid_topic(course_dir)
    _write(tmp_path / "shared" / "drafts" / "part.yaml", _PART_FILE)
    write_reference_course(
        course_dir,
        children=["01. intro.md"],
        reference_block=_reference_block("../shared/drafts/part.yaml"),
    )
    write_ignore_list(tmp_path, ["shared/drafts"])

    result = run_validator(course_dir)

    assert_validator_fails(
        result, ".fls-content.yaml", file="course_dir/course.md", field="reference[0]"
    )


def test_reference_entry_naming_a_topic_fails(tmp_path: Path) -> None:
    course_dir = _course_dir(tmp_path)
    write_valid_topic(course_dir)
    _write(course_dir / "topic.md", _TOPIC_FILE)
    write_reference_course(
        course_dir,
        children=["01. intro.md"],
        reference_block=_reference_block("topic.md"),
    )

    result = run_validator(course_dir)

    assert_validator_fails(
        result,
        " TOPIC",
        "COURSE_PART",
        file="course_dir/course.md",
        field="reference[0]",
    )


@pytest.mark.parametrize(
    ("child_name", "child_type", "child_content"),
    [
        (
            "child.md",
            "ACTIVITY",
            "---\ncontent_type: ACTIVITY\ntitle: An Activity\nlevel: 1\n---\n\nBody.\n",
        ),
        ("child.md", "FORM", None),
        ("inner/part.yaml", "COURSE_PART", _PART_FILE),
    ],
)
def test_reference_part_holding_a_non_topic_child_fails(
    tmp_path: Path, child_name: str, child_type: str, child_content: str | None
) -> None:
    course_dir = _course_dir(tmp_path)
    write_valid_topic(course_dir)
    _part_listing(course_dir / "glossary" / "part.yaml", [child_name])
    if child_content is None:
        write_valid_form(course_dir / "glossary")
        (course_dir / "glossary" / "form.md").rename(
            course_dir / "glossary" / child_name
        )
    else:
        _write(course_dir / "glossary" / child_name, child_content)
    write_reference_course(
        course_dir,
        children=["01. intro.md"],
        reference_block=_reference_block("glossary/part.yaml"),
    )

    result = run_validator(course_dir)

    assert_validator_fails(
        result,
        child_name,
        f" {child_type}",
        file="course_dir/course.md",
        field="reference[0]",
    )


def test_reference_part_topic_with_a_due_key_fails(tmp_path: Path) -> None:
    course_dir = _course_dir(tmp_path)
    write_valid_topic(course_dir)
    _part_listing(course_dir / "glossary" / "part.yaml", ["topic.md"])
    _write(
        course_dir / "glossary" / "topic.md",
        "---\ncontent_type: TOPIC\ntitle: A Topic\ndue_days_after_registration: 3\n---\n",
    )
    write_reference_course(
        course_dir,
        children=["01. intro.md"],
        reference_block=_reference_block("glossary/part.yaml"),
    )

    result = run_validator(course_dir)

    assert_validator_fails(
        result, "topic.md", file="course_dir/course.md", field="reference[0]"
    )


def test_reference_part_children_entry_with_a_due_key_fails(tmp_path: Path) -> None:
    course_dir = _course_dir(tmp_path)
    write_valid_topic(course_dir)
    _write(course_dir / "glossary" / "topic.md", _TOPIC_FILE)
    _write(
        course_dir / "glossary" / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: A Part\nchildren:\n"
        "  - path: topic.md\n    due_days_after_registration: 3\n---\n",
    )
    write_reference_course(
        course_dir,
        children=["01. intro.md"],
        reference_block=_reference_block("glossary/part.yaml"),
    )

    result = run_validator(course_dir)

    assert_validator_fails(
        result,
        "topic.md",
        "part.yaml",
        file="course_dir/course.md",
        field="reference[0]",
    )


def test_reference_part_outside_the_validated_path_is_checked(tmp_path: Path) -> None:
    course_dir = _course_dir(tmp_path)
    write_valid_topic(course_dir)
    _part_listing(tmp_path / "shared" / "part.yaml", ["topic.md"])
    _write(
        tmp_path / "shared" / "topic.md",
        "---\ncontent_type: TOPIC\ntitle: A Topic\ndue_days_after_registration: 3\n---\n",
    )
    write_reference_course(
        course_dir,
        children=["01. intro.md"],
        reference_block=_reference_block("../shared/part.yaml"),
    )

    result = run_validator(course_dir)

    assert_validator_fails(
        result, "topic.md", file="course_dir/course.md", field="reference[0]"
    )


def write_ignore_list(directory: Path, entries: list[str]) -> None:
    """Add an ignore: list to the repo-root .fls-content.yaml."""
    config = directory / ".fls-content.yaml"
    config.write_text(
        config.read_text(encoding="utf-8")
        + "ignore:\n"
        + "".join(f"  - {entry}\n" for entry in entries),
        encoding="utf-8",
    )


def write_invalid_topic(path: Path) -> None:
    """Write a TOPIC file the validator rejects: it has no title."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\ncontent_type: TOPIC\n---\n\nBody.\n", encoding="utf-8")


def test_ignored_invalid_file_does_not_fail_validation(tmp_path: Path) -> None:
    """A file listed under ignore: is never parsed, so its errors are not reported."""
    course_dir = tmp_path / "course"
    course_dir.mkdir()
    write_course_with_children(course_dir, "")
    write_invalid_topic(course_dir / "broken.md")
    write_ignore_list(tmp_path, ["course/broken.md"])

    result = run_validator(course_dir)

    assert result.returncode == 0, result.stdout + result.stderr


def test_invalid_file_fails_when_it_is_not_ignored(tmp_path: Path) -> None:
    """The same tree without the ignore: entry fails on the invalid file."""
    course_dir = tmp_path / "course"
    course_dir.mkdir()
    write_course_with_children(course_dir, "")
    write_invalid_topic(course_dir / "broken.md")

    result = run_validator(course_dir)

    assert result.returncode != 0


def test_ignored_folder_does_not_fail_validation(tmp_path: Path) -> None:
    """Every file inside a folder listed under ignore: is left out."""
    course_dir = tmp_path / "course"
    course_dir.mkdir()
    write_course_with_children(course_dir, "")
    write_invalid_topic(course_dir / "drafts" / "broken.md")
    write_ignore_list(tmp_path, ["./course/drafts/"])

    result = run_validator(course_dir)

    assert result.returncode == 0, result.stdout + result.stderr


def test_ignoring_a_folder_does_not_ignore_a_sibling_with_a_longer_name(
    tmp_path: Path,
) -> None:
    """Entries match by path component: ignoring docs leaves docs-old validated."""
    write_invalid_topic(tmp_path / "docs-old" / "broken.md")
    write_ignore_list(tmp_path, ["docs"])

    result = run_validator(tmp_path / "docs-old")

    assert result.returncode != 0


def test_tree_whose_only_content_file_is_ignored_reports_no_content_files(
    tmp_path: Path,
) -> None:
    """With every content file ignored there is nothing to validate, and the run says so."""
    content_dir = tmp_path / "content"
    content_dir.mkdir()
    write_valid_topic(content_dir)
    write_ignore_list(tmp_path, ["content/01. intro.md"])

    result = run_validator(content_dir)

    assert result.returncode == 3
    assert str(content_dir) in result.stderr


def test_an_ignored_file_given_directly_is_not_validated(tmp_path: Path) -> None:
    """A file in the ignore list is skipped even when it is the path given."""
    content_dir = tmp_path / "content"
    content_dir.mkdir()
    write_valid_topic(content_dir)
    write_ignore_list(tmp_path, ["content"])

    result = run_validator(content_dir / "01. intro.md", repo_root=tmp_path)

    assert result.returncode == 3
    assert str(content_dir / "01. intro.md") in result.stderr


def test_children_entry_naming_an_ignored_path_fails(tmp_path: Path) -> None:
    """A children: entry keeps pointing at a file content_save skips, which is an error."""
    course_dir = tmp_path / "course"
    course_dir.mkdir()
    write_course_with_children(course_dir, "children:\n  - path: topic.md\n")
    write_valid_topic(course_dir, "topic.md")
    write_ignore_list(tmp_path, ["course/topic.md"])

    result = run_validator(course_dir)

    assert_validator_fails(
        result, ".fls-content.yaml", file="course/course.md", field="children[0]"
    )


def test_sections_target_naming_an_ignored_path_fails(tmp_path: Path) -> None:
    """A sections: target in the ignore list is reported with the ignore-list reason."""
    form_dir = write_sections_form(tmp_path, "sections: [topic.md]\n")
    write_ignore_list(tmp_path, [f"{form_dir.name}/topic.md"])

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        ".fls-content.yaml",
        file="quiz/form.md",
        field="sections[0]",
    )


@pytest.mark.parametrize(
    "entry",
    ["/etc/passwd", "../outside", "docs/*.md", "docs/?", "docs/[ab]", "''", "."],
)
def test_malformed_ignore_entry_fails_naming_the_entry(
    tmp_path: Path, entry: str
) -> None:
    """An absolute, parent-relative, wildcard or empty entry is rejected by name."""
    write_valid_topic(tmp_path)
    write_ignore_list(tmp_path, [entry])

    result = run_validator(tmp_path / "01. intro.md")

    assert_validator_fails(
        result, f"'{entry.strip(chr(39))}'", file=".fls-content.yaml"
    )


def test_image_reference_to_an_ignored_file_fails_as_a_missing_file(
    tmp_path: Path,
) -> None:
    """An ignored image is absent from the saved files, so the article's image is missing."""
    article_dir = tmp_path / "articles"
    article_dir.mkdir()
    (article_dir / "cover.png").write_bytes(b"png")
    write_article(article_dir, "article.md", extra='image: cover.png\nimage_alt: ""\n')
    write_ignore_list(tmp_path, ["articles/cover.png"])

    result = run_validator(article_dir)

    assert_validator_fails(
        result, "'cover.png'", file="articles/article.md", field="image"
    )


def test_config_without_an_ignore_key_ignores_nothing(tmp_path: Path) -> None:
    """A repo config with no ignore: key leaves every file validated."""
    write_invalid_topic(tmp_path / "broken.md")

    result = run_validator(tmp_path, repo_root=tmp_path)

    assert result.returncode != 0
    assert "broken.md" in result.stdout + result.stderr


def test_page_file_without_a_form_page_section_fails(tmp_path: Path) -> None:
    """A question in a page file with no FORM_PAGE section is never saved, so it fails."""
    form_dir = tmp_path / "a-form"
    form_dir.mkdir()
    (form_dir / "form.md").write_text(
        "---\ncontent_type: FORM\ntitle: A Form\nstrategy: UNSCORED\n---\n"
    )
    (form_dir / "1. page.yaml").write_text(
        "---\ncontent_type: FORM_QUESTION\nquestion: Full name?\n"
        "slug: full_name\ntype: short_text\n"
    )

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        "FORM_PAGE",
        file="a-form/1. page.yaml",
        field='question "Full name?" → content_type',
    )


# Drawing pages: draw serves some of a page's questions or groups per sitting


def _draw_question(text: str, group: str = "") -> str:
    group_line = f"group: {group}\n" if group else ""
    return f"---\nquestion: {text}\ntype: short_text\n{group_line}"


def _write_draw_form(
    directory: Path, draw: str, page_block: str, header: str = QUIZ_HEADER
) -> Path:
    form_dir = write_shuffle_form(directory, header, page_block)
    (form_dir / "1. page.yaml").write_text(
        f"---\ncontent_type: FORM_PAGE\ntitle: Page\ndraw: {draw}\n---\n{page_block}",
        encoding="utf-8",
    )
    return form_dir


def test_a_draw_within_the_questions_on_the_page_validates(tmp_path: Path) -> None:
    form_dir = _write_draw_form(
        tmp_path, "1", _draw_question("One?") + _draw_question("Two?")
    )

    result = run_validator(form_dir)

    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("draw", ["", "true", "2.0", "0"])
def test_a_bare_boolean_decimal_or_zero_draw_fails(tmp_path: Path, draw: str) -> None:
    form_dir = _write_draw_form(tmp_path, draw, _draw_question("One?"))

    result = run_validator(form_dir)

    assert result.returncode != 0
    assert "Traceback" not in result.stdout + result.stderr


def test_a_draw_above_the_number_of_questions_fails(tmp_path: Path) -> None:
    form_dir = _write_draw_form(
        tmp_path, "3", _draw_question("One?") + _draw_question("Two?")
    )

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        " 3,",
        " 2 ",
        file="quiz/1. page.yaml",
        field='page "Page" → draw',
    )


def test_a_draw_on_a_non_quiz_form_fails(tmp_path: Path) -> None:
    form_dir = _write_draw_form(
        tmp_path,
        "1",
        _draw_question("One?"),
        header="strategy: CATEGORY_VALUE_SUM\n",
    )

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        "CATEGORY_VALUE_SUM",
        file="quiz/1. page.yaml",
        field='page "Page" → draw',
    )


def test_groups_of_different_sizes_on_a_drawing_page_fail(tmp_path: Path) -> None:
    form_dir = _write_draw_form(
        tmp_path,
        "1",
        _draw_question("A1?", "a")
        + _draw_question("A2?", "a")
        + _draw_question("B1?", "b"),
    )

    result = run_validator(form_dir)

    assert_validator_fails(
        result,
        '"A1?"',
        '"B1?"',
        file="quiz/1. page.yaml",
        field='page "Page" → draw',
    )


def test_a_content_block_with_no_question_on_a_drawing_page_fails(
    tmp_path: Path,
) -> None:
    form_dir = _write_draw_form(
        tmp_path, "1", "---\ncontent: A loose passage.\n" + _draw_question("One?")
    )

    result = run_validator(form_dir)

    assert_validator_fails(
        result, file="quiz/1. page.yaml", field="content block 1 → group"
    )


def test_part_in_reference_directory_not_listed_fails(tmp_path: Path) -> None:
    """A part under reference/ that the reference: list does not name belongs to nothing."""
    course_dir = tmp_path / "course"
    _write(
        course_dir / "reference" / "glossary" / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: Glossary\n---\n",
    )
    _write(
        course_dir / "reference" / "regs" / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: Regulations\n---\n",
    )
    write_reference_course(
        course_dir,
        children=None,
        reference_block=_reference_block("reference/glossary/part.yaml"),
    )

    result = run_validator(course_dir)

    assert_validator_fails(
        result, "reference/regs/part.yaml", file="course/course.md", field="reference"
    )


def test_reference_part_child_with_no_due_date_fails(tmp_path: Path) -> None:
    """Reference material has no deadline, so no_due_date on its entry is an error."""
    course_dir = tmp_path / "course"
    (course_dir / "glossary").mkdir(parents=True)
    write_valid_topic(course_dir / "glossary", "topic.md")
    _write(
        course_dir / "glossary" / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: Glossary\nchildren:\n"
        "  - path: topic.md\n    no_due_date: true\n---\n",
    )
    write_reference_course(
        course_dir,
        children=None,
        reference_block=_reference_block("glossary/part.yaml"),
    )

    result = run_validator(course_dir)

    assert_validator_fails(
        result, "topic.md", "no_due_date", file="course/course.md", field="reference[0]"
    )


def test_missing_child_of_reference_part_outside_validated_path_fails(
    tmp_path: Path,
) -> None:
    """A reference part outside the validated path is read from disk, children included."""
    content = tmp_path / "content"
    _part_listing(content / "shared" / "part.yaml", ["missing.md"])
    write_reference_course(
        content / "course",
        children=None,
        reference_block=_reference_block("../shared/part.yaml"),
    )

    result = run_validator(content / "course", repo_root=tmp_path)

    assert_validator_fails(
        result, "missing.md", file="content/course/course.md", field="reference[0]"
    )


def test_choice_question_with_sections_and_no_explanation_warns_but_passes(
    tmp_path: Path,
) -> None:
    """A missing explanation is a warning: the run still passes."""
    form_dir = tmp_path / "bank"
    form_dir.mkdir()
    write_valid_topic(form_dir, "topic.md")
    write_valid_form(form_dir)
    _write(
        form_dir / "1. page.yaml",
        "---\ncontent_type: FORM_PAGE\ntitle: Page\n---\n"
        "question: Pick one\ntype: multiple_choice\nsections: [topic.md]\n"
        'options:\n  - text: "Yes"\n    value: "yes"\n    correct: true\n'
        '  - text: "No"\n    value: "no"\n',
    )

    result = run_validator(form_dir)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "1. page.yaml" in result.stderr
    assert '"Pick one"' in result.stderr


PRESENCE_KEYS = "presence_timeout_seconds: 300\npresence_warning_seconds: 30\npresence_exit: logout\n"


def write_presence_file(directory: Path, content_type: str, keys: str) -> Path:
    """Write a TOPIC, COURSE_PART or FORM file carrying the given presence keys."""
    if content_type == "FORM":
        return write_shuffle_form(directory, "strategy: CATEGORY_VALUE_SUM\n" + keys)
    suffix = "md" if content_type == "TOPIC" else "yaml"
    path = directory / f"item.{suffix}"
    path.write_text(
        f"---\ncontent_type: {content_type}\ntitle: Item\n{keys}---\n",
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize("content_type", ["TOPIC", "COURSE_PART", "FORM"])
def test_presence_keys_are_accepted(tmp_path: Path, content_type: str) -> None:
    path = write_presence_file(tmp_path, content_type, PRESENCE_KEYS)

    result = run_validator(path)

    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("content_type", ["TOPIC", "COURSE_PART", "FORM"])
def test_a_presence_warning_without_a_timeout_fails(
    tmp_path: Path, content_type: str
) -> None:
    path = write_presence_file(tmp_path, content_type, "presence_warning_seconds: 30\n")

    result = run_validator(path)

    name = "quiz/form.md" if content_type == "FORM" else path.name
    assert_validator_fails(result, "presence_timeout_seconds", file=name)
