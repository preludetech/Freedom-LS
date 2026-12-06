"""collect_images.sh renames one page's captures into the manual's images directory."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from tests._script_trees import run_command

pytestmark = pytest.mark.dev_tooling

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "claude_plugins/user-docs/scripts/collect_images.sh"
)
SOURCE = "qa-screenshots"
IMAGES = "docs/user_manual/images"
STEM = "learner-continue-a-course"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    (root / SOURCE).mkdir(parents=True)
    (root / IMAGES).mkdir(parents=True)
    return root


def write_captures(project: Path, names: list[str]) -> None:
    """Write each capture with a modification time one second after the previous one."""
    for position, name in enumerate(names):
        path = project / SOURCE / name
        path.write_bytes(name.encode())
        os.utime(path, (1_000_000 + position, 1_000_000 + position))


def collect(
    project: Path, *args: str, source: str = SOURCE, images: str = IMAGES
) -> subprocess.CompletedProcess[str]:
    return run_command(
        [str(SCRIPT), source, images, *args],
        project,
        {**os.environ, "CLAUDE_PROJECT_DIR": str(project)},
    )


def test_captures_are_renamed_into_the_stem_and_step_pattern(project: Path) -> None:
    write_captures(project, ["a.png", "b.png"])

    result = collect(project, STEM, "1", "2")

    assert result.returncode == 0, result.stderr
    assert (project / IMAGES / f"{STEM}-01.png").read_bytes() == b"a.png"
    assert (project / IMAGES / f"{STEM}-02.png").read_bytes() == b"b.png"
    assert not (project / SOURCE / "a.png").exists()
    assert len(result.stdout.strip().splitlines()) == 2


def test_capture_order_follows_modification_time_not_name(project: Path) -> None:
    write_captures(project, ["z-first.png", "a-second.png"])

    result = collect(project, STEM, "1", "2")

    assert result.returncode == 0, result.stderr
    assert (project / IMAGES / f"{STEM}-01.png").read_bytes() == b"z-first.png"
    assert (project / IMAGES / f"{STEM}-02.png").read_bytes() == b"a-second.png"


def test_a_step_list_with_a_gap_names_files_by_step_number(project: Path) -> None:
    write_captures(project, ["a.png", "b.png"])

    result = collect(project, STEM, "1", "3")

    assert result.returncode == 0, result.stderr
    assert (project / IMAGES / f"{STEM}-01.png").exists()
    assert (project / IMAGES / f"{STEM}-03.png").exists()
    assert not (project / IMAGES / f"{STEM}-02.png").exists()


def test_a_same_stem_file_with_another_extension_is_deleted(project: Path) -> None:
    write_captures(project, ["a.png"])
    (project / IMAGES / f"{STEM}-01.jpg").write_bytes(b"old")
    (project / IMAGES / f"{STEM}-02.jpg").write_bytes(b"other step")

    result = collect(project, STEM, "1")

    assert result.returncode == 0, result.stderr
    assert not (project / IMAGES / f"{STEM}-01.jpg").exists()
    assert (project / IMAGES / f"{STEM}-02.jpg").exists()


def test_an_existing_png_is_replaced(project: Path) -> None:
    write_captures(project, ["a.png"])
    (project / IMAGES / f"{STEM}-01.png").write_bytes(b"old")

    result = collect(project, STEM, "1")

    assert result.returncode == 0, result.stderr
    assert (project / IMAGES / f"{STEM}-01.png").read_bytes() == b"a.png"


def test_a_non_png_file_and_a_symlink_stay_in_the_source(project: Path) -> None:
    write_captures(project, ["a.png"])
    (project / SOURCE / "notes.txt").write_text("keep")
    (project / SOURCE / "link.png").symlink_to(project / SOURCE / "a.png")

    result = collect(project, STEM, "1")

    assert result.returncode == 0, result.stderr
    assert (project / SOURCE / "notes.txt").read_text() == "keep"
    assert (project / SOURCE / "link.png").is_symlink()
    assert (project / IMAGES / f"{STEM}-01.png").read_bytes() == b"a.png"


def test_a_call_with_no_steps_is_refused(project: Path) -> None:
    write_captures(project, ["a.png"])

    result = collect(project, STEM)

    assert result.returncode == 1
    assert (project / SOURCE / "a.png").exists()


def test_a_count_mismatch_is_refused_and_moves_nothing(project: Path) -> None:
    write_captures(project, ["a.png", "b.png"])

    result = collect(project, STEM, "1")

    assert result.returncode == 1
    assert (project / SOURCE / "a.png").exists()
    assert (project / SOURCE / "b.png").exists()
    assert list((project / IMAGES).iterdir()) == []


def test_an_images_directory_outside_the_root_is_refused(
    project: Path, tmp_path: Path
) -> None:
    write_captures(project, ["a.png"])

    result = collect(project, STEM, "1", images="../outside")

    assert result.returncode == 1
    assert (project / SOURCE / "a.png").exists()
    assert not (tmp_path / "outside").exists()


def test_an_absolute_source_is_refused(project: Path, tmp_path: Path) -> None:
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "a.png").write_bytes(b"not yours")

    result = collect(project, STEM, "1", source=str(outside))

    assert result.returncode == 1
    assert (outside / "a.png").exists()


@pytest.mark.parametrize("stem", ["Learner-Page", "learner/page", "../x", ""])
def test_a_stem_outside_lowercase_letters_digits_and_hyphens_is_refused(
    project: Path, stem: str
) -> None:
    write_captures(project, ["a.png"])

    result = collect(project, stem, "1")

    assert result.returncode == 1
    assert (project / SOURCE / "a.png").exists()


@pytest.mark.parametrize("step", ["0", "100", "x", "-1", "1.5"])
def test_a_step_outside_one_to_ninety_nine_is_refused(project: Path, step: str) -> None:
    write_captures(project, ["a.png"])

    result = collect(project, STEM, step)

    assert result.returncode == 1
    assert (project / SOURCE / "a.png").exists()


def set_aside(
    project: Path, name: str, source: str = SOURCE
) -> subprocess.CompletedProcess[str]:
    return run_command(
        [str(SCRIPT), "--set-aside", source, name],
        project,
        {**os.environ, "CLAUDE_PROJECT_DIR": str(project)},
    )


def test_set_aside_moves_each_capture_into_the_named_subfolder(project: Path) -> None:
    write_captures(project, ["a.png", "b.png"])

    result = set_aside(project, "earlier-my-flow")

    assert result.returncode == 0, result.stderr
    assert (project / SOURCE / "earlier-my-flow/a.png").read_bytes() == b"a.png"
    assert (project / SOURCE / "earlier-my-flow/b.png").read_bytes() == b"b.png"
    assert not (project / SOURCE / "a.png").exists()


def test_set_aside_leaves_other_files_and_subfolders(project: Path) -> None:
    write_captures(project, ["a.png"])
    (project / SOURCE / "notes.txt").write_text("keep")
    (project / SOURCE / "bugs-other").mkdir()
    (project / SOURCE / "bugs-other/old.png").write_bytes(b"old")

    result = set_aside(project, "earlier-my-flow")

    assert result.returncode == 0, result.stderr
    assert (project / SOURCE / "notes.txt").exists()
    assert (project / SOURCE / "bugs-other/old.png").exists()


def test_set_aside_with_no_captures_succeeds(project: Path) -> None:
    result = set_aside(project, "earlier-my-flow")

    assert result.returncode == 0, result.stderr
    assert result.stdout == ""


def test_collect_succeeds_after_a_stray_capture_is_set_aside(project: Path) -> None:
    write_captures(project, ["stray.png"])
    set_aside(project, "earlier-my-flow")
    write_captures(project, ["a.png"])

    result = collect(project, STEM, "1")

    assert result.returncode == 0, result.stderr
    assert (project / IMAGES / f"{STEM}-01.png").read_bytes() == b"a.png"


@pytest.mark.parametrize("name", ["../out", "Has Space", "a/b", ""])
def test_set_aside_refuses_a_name_outside_lowercase_letters_digits_and_hyphens(
    project: Path, name: str
) -> None:
    write_captures(project, ["a.png"])

    result = set_aside(project, name)

    assert result.returncode == 1
    assert (project / SOURCE / "a.png").exists()


def test_set_aside_refuses_a_source_outside_the_root(project: Path) -> None:
    result = set_aside(project, "earlier-my-flow", source="../elsewhere")

    assert result.returncode == 1
    assert "inside the project root" in result.stderr
