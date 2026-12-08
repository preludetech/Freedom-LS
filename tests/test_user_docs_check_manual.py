"""check_manual.sh prints one line per problem in a manual directory and exits non-zero on any."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from tests._script_trees import run_command, write_tree

pytestmark = pytest.mark.dev_tooling

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "claude_plugins/user-docs/scripts/check_manual.sh"
)
MANUAL = "docs/user_manual"
CONFIG = ".claude/user-docs/config.md"
LIMIT_LINE = "- Image size limit (KB): 1\n"
KEYS = ["flow", "audience", "url_paths", "source_files", "captured"]


def front_matter(skip: str = "") -> str:
    lines = [f"{key}: x" for key in KEYS if key != skip]
    return "---\n" + "\n".join(lines) + "\n---\n"


def page(body: str = "# How to do it\n", skip: str = "") -> str:
    return front_matter(skip) + body


def concept(
    audiences: tuple[str, ...] = ("learner", "educator"), body: str = "# About it\n"
) -> str:
    listed = "".join(f"  - {audience}\n" for audience in audiences)
    return (
        f"---\nkind: concept\naudience:\n{listed}source_files:\n  - x\ncaptured: x\n---\n"
        + body
    )


REFERENCE_LINE = "\n## Reference\n\n- [About it](../reference/about-it.md)\n"


CLEAN_FILES = {
    CONFIG: LIMIT_LINE,
    f"{MANUAL}/index.md": (
        "# Manual\n\n## Starting\n\n- [About it](reference/about-it.md)\n\n"
        "#### Start and finish\n\n1. [Part one](learner/part-one.md)\n"
        "2. [Part two](learner/part-two.md)\n\n"
        "## By role\n\n- [Learner](learner/index.md)\n- [Educator](educator/index.md)\n"
        "- [Reference](reference/index.md)\n"
    ),
    f"{MANUAL}/learner/index.md": (
        "# Learner\n\n- [Part one](part-one.md)\n- [Part two](part-two.md)\n"
        + REFERENCE_LINE
    ),
    f"{MANUAL}/learner/part-one.md": page(
        "# How to start\n\n![Start](../images/a.png)\n\n*As Learner: the start page*\n\n"
        "[Part two](part-two.md#top) [Site](https://example.com) [Mail](mailto:a@b.c) [Up](#top)\n"
    ),
    f"{MANUAL}/learner/part-two.md": page(),
    f"{MANUAL}/educator/index.md": "# Educator\n\nNothing here yet.\n" + REFERENCE_LINE,
    f"{MANUAL}/reference/index.md": "# Reference\n\n- [About it](about-it.md)\n",
    f"{MANUAL}/reference/about-it.md": concept(),
    f"{MANUAL}/images/a.png": "x",
}


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    write_tree(root, CLEAN_FILES)
    return root


def check(
    project: Path, directory: str = MANUAL, *flags: str
) -> subprocess.CompletedProcess[str]:
    return run_command(
        [str(SCRIPT), directory, *flags],
        project,
        {**os.environ, "CLAUDE_PROJECT_DIR": str(project)},
    )


def lines(result: subprocess.CompletedProcess[str]) -> list[str]:
    return result.stdout.strip().splitlines()


def test_clean_manual_passes_with_no_output(project: Path) -> None:
    result = check(project)

    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout == ""


def test_dangling_link_is_reported(project: Path) -> None:
    write_tree(project, {f"{MANUAL}/learner/part-two.md": page("[Gone](gone.md)\n")})

    result = check(project)

    assert result.returncode == 1
    assert lines(result) == [
        f"{MANUAL}/learner/part-two.md: link does not resolve: gone.md"
    ]


def test_link_that_leaves_the_manual_is_reported(project: Path) -> None:
    write_tree(
        project,
        {
            "upstream/manual/learner/page.md": "# Upstream\n",
            f"{MANUAL}/learner/part-two.md": page(
                "[Upstream](../../../upstream/manual/learner/page.md)\n"
            ),
        },
    )

    result = check(project)

    assert result.returncode == 1
    assert lines(result) == [
        f"{MANUAL}/learner/part-two.md: link leaves the manual: "
        "../../../upstream/manual/learner/page.md"
    ]


def test_upstream_flow_key_is_accepted(project: Path) -> None:
    write_tree(
        project,
        {
            f"{MANUAL}/learner/part-two.md": page().replace(
                "captured: x\n", "captured: x\nupstream_flow: x\n"
            )
        },
    )

    result = check(project)

    assert result.returncode == 0, result.stdout + result.stderr


def test_dangling_image_is_reported(project: Path) -> None:
    write_tree(
        project,
        {f"{MANUAL}/learner/part-two.md": page("![x](../images/gone.png)\n\n*Cap*\n")},
    )

    result = check(project)

    assert lines(result) == [
        f"{MANUAL}/learner/part-two.md: image does not resolve: ../images/gone.png"
    ]


def test_page_missing_from_the_top_index_is_reported(project: Path) -> None:
    write_tree(
        project,
        {
            f"{MANUAL}/learner/part-three.md": page(),
            f"{MANUAL}/learner/index.md": (
                "# Learner\n\n- [Part one](part-one.md)\n- [Part two](part-two.md)\n"
                "- [Part three](part-three.md)\n" + REFERENCE_LINE
            ),
        },
    )

    result = check(project)

    assert result.returncode == 1
    assert lines(result) == [f"{MANUAL}/learner/part-three.md: not listed in index.md"]


def test_page_missing_from_its_audience_index_is_reported(project: Path) -> None:
    top = (project / MANUAL / "index.md").read_text()
    write_tree(
        project,
        {
            f"{MANUAL}/learner/extra.md": page(),
            f"{MANUAL}/index.md": top + "- [Extra](learner/extra.md)\n",
        },
    )

    result = check(project)

    assert lines(result) == [
        f"{MANUAL}/learner/extra.md: not listed in its audience index"
    ]


def test_orphan_image_is_reported(project: Path) -> None:
    write_tree(project, {f"{MANUAL}/images/orphan.png": "x"})

    result = check(project)

    assert lines(result) == [f"{MANUAL}/images/orphan.png: no page links this image"]


@pytest.mark.parametrize("key", KEYS)
def test_missing_front_matter_key_is_reported(project: Path, key: str) -> None:
    write_tree(project, {f"{MANUAL}/learner/part-two.md": page(skip=key)})

    result = check(project)

    assert lines(result) == [f"{MANUAL}/learner/part-two.md: front matter lacks {key}"]


def test_image_without_caption_line_is_reported(project: Path) -> None:
    write_tree(
        project,
        {
            f"{MANUAL}/learner/part-one.md": page(
                "# How to start\n\n![Start](../images/a.png)\n\nNot a caption\n"
            )
        },
    )

    result = check(project)

    assert lines(result) == [
        f"{MANUAL}/learner/part-one.md:10: image has no caption line under it"
    ]


def test_caption_directly_under_its_image_is_reported(project: Path) -> None:
    write_tree(
        project,
        {
            f"{MANUAL}/learner/part-one.md": page(
                "# How to start\n\n![Start](../images/a.png)\n*As Learner: the start*\n"
            )
        },
    )

    result = check(project)

    assert lines(result) == [
        f"{MANUAL}/learner/part-one.md:10: caption needs a blank line above it"
    ]


def test_reference_page_needs_no_flow_or_url_paths(project: Path) -> None:
    result = check(project)

    assert result.returncode == 0, result.stdout
    assert result.stdout == ""


def test_reference_page_missing_a_key_is_reported(project: Path) -> None:
    write_tree(
        project,
        {
            f"{MANUAL}/reference/about-it.md": (
                "---\nkind: concept\naudience:\n  - learner\n  - educator\ncaptured: x\n"
                "---\n# About it\n"
            )
        },
    )

    result = check(project)

    assert lines(result) == [
        f"{MANUAL}/reference/about-it.md: front matter lacks source_files"
    ]


def test_concept_page_in_an_audience_folder_is_reported(project: Path) -> None:
    write_tree(project, {f"{MANUAL}/learner/part-two.md": concept(("learner",))})

    result = check(project)

    assert lines(result) == [
        f"{MANUAL}/learner/part-two.md: concept page belongs in reference/"
    ]


def test_task_page_in_reference_is_reported(project: Path) -> None:
    write_tree(project, {f"{MANUAL}/reference/about-it.md": page()})

    result = check(project)

    assert (
        f"{MANUAL}/reference/about-it.md: page in reference/ needs kind: concept"
        in (lines(result))
    )


def test_reference_page_missing_from_the_reference_index_is_reported(
    project: Path,
) -> None:
    write_tree(project, {f"{MANUAL}/reference/index.md": "# Reference\n"})

    result = check(project)

    assert lines(result) == [
        f"{MANUAL}/reference/about-it.md: not listed in reference/index.md"
    ]


def test_reference_page_missing_from_an_audience_index_is_reported(
    project: Path,
) -> None:
    write_tree(project, {f"{MANUAL}/educator/index.md": "# Educator\n"})

    result = check(project)

    assert lines(result) == [
        f"{MANUAL}/reference/about-it.md: not listed in the educator index"
    ]


def test_reference_page_naming_an_unknown_audience_is_reported(project: Path) -> None:
    write_tree(
        project,
        {f"{MANUAL}/reference/about-it.md": concept(("learner", "educator", "guest"))},
    )

    result = check(project)

    assert lines(result) == [
        f"{MANUAL}/reference/about-it.md: audience guest is not an audience folder"
    ]


def test_audience_index_listing_a_reference_page_for_another_audience_is_reported(
    project: Path,
) -> None:
    write_tree(project, {f"{MANUAL}/reference/about-it.md": concept(("learner",))})

    result = check(project)

    assert lines(result) == [
        f"{MANUAL}/educator/index.md: lists reference/about-it.md, "
        "whose audience does not name educator"
    ]


def test_oversize_image_is_reported(project: Path) -> None:
    (project / MANUAL / "images/a.png").write_bytes(b"x" * 2048)

    result = check(project)

    assert lines(result) == [f"{MANUAL}/images/a.png: 2 KB is over the 1 KB limit"]


def test_local_config_overrides_the_limit(project: Path) -> None:
    (project / MANUAL / "images/a.png").write_bytes(b"x" * 2048)
    write_tree(
        project, {".claude/user-docs/config.local.md": "- Image size limit (KB): 5\n"}
    )

    result = check(project)

    assert result.returncode == 0, result.stdout


def test_blank_limit_exits_two_naming_the_key(project: Path) -> None:
    write_tree(project, {CONFIG: "- Image size limit (KB):\n"})

    result = check(project)

    assert result.returncode == 2
    assert "Image size limit (KB)" in result.stderr


def test_manual_directory_outside_the_project_is_refused(
    project: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "elsewhere"
    outside.mkdir()

    result = check(project, str(outside))

    assert result.returncode == 2
    assert "inside the project root" in result.stderr


def test_blank_local_limit_falls_back_to_the_shared_config(project: Path) -> None:
    write_tree(
        project, {".claude/user-docs/config.local.md": "- Image size limit (KB):\n"}
    )

    result = check(project)

    assert result.returncode == 0, result.stdout + result.stderr


def test_non_numeric_local_limit_names_the_local_file(project: Path) -> None:
    write_tree(
        project, {".claude/user-docs/config.local.md": "- Image size limit (KB): big\n"}
    )

    result = check(project)

    assert result.returncode == 2
    assert ".claude/user-docs/config.local.md" in result.stderr


def test_missing_top_index_is_reported(project: Path) -> None:
    (project / MANUAL / "index.md").unlink()

    result = check(project)

    assert f"{MANUAL}/index.md: index is missing" in lines(result)


@pytest.mark.parametrize("folder", ["educator", "reference"])
def test_missing_folder_index_is_reported(project: Path, folder: str) -> None:
    (project / MANUAL / folder / "index.md").unlink()

    result = check(project)

    assert f"{MANUAL}/{folder}/index.md: index is missing" in lines(result)


@pytest.mark.parametrize(
    ("link", "folder"),
    [
        ("- [Educator](educator/index.md)\n", "educator"),
        ("- [Reference](reference/index.md)\n", "reference"),
    ],
)
def test_index_the_top_index_does_not_link_is_reported(
    project: Path, link: str, folder: str
) -> None:
    top_index = project / MANUAL / "index.md"
    top_index.write_text(top_index.read_text().replace(link, ""))

    result = check(project)

    assert lines(result) == [f"{MANUAL}/{folder}/index.md: not listed in index.md"]


@pytest.mark.parametrize("fence", ["```", "~~~"])
def test_links_and_images_inside_a_code_fence_are_ignored(
    project: Path, fence: str
) -> None:
    example = f"{fence}markdown\n![x](missing.png)\n[y](missing.md)\n{fence}\n"
    write_tree(project, {f"{MANUAL}/learner/part-two.md": page("# How\n\n" + example)})

    result = check(project)

    assert result.returncode == 0, result.stdout


def test_a_link_after_a_closed_code_fence_is_still_checked(project: Path) -> None:
    body = "# How\n\n```\n[y](inside.md)\n```\n\n[Gone](gone.md)\n"
    write_tree(project, {f"{MANUAL}/learner/part-two.md": page(body)})

    result = check(project)

    assert lines(result) == [
        f"{MANUAL}/learner/part-two.md: link does not resolve: gone.md"
    ]


SHARED = f"{MANUAL}/learner/shared.md"
LINKING = f"{MANUAL}/learner/part-two.md"


def shared_page(ends_on: str | None = "Save") -> str:
    extra = f"ends_on: {ends_on}\n" if ends_on else ""
    return page("# Shared\n\n1. Open it.\n").replace(
        "captured: x\n", f"captured: x\n{extra}"
    )


def list_page(project: Path, audience: str, stem: str) -> None:
    """List `<audience>/<stem>.md` in the top index and in its audience index."""
    for index, target in (
        (f"{MANUAL}/index.md", f"{audience}/{stem}.md"),
        (f"{MANUAL}/{audience}/index.md", f"{stem}.md"),
    ):
        path = project / index
        path.write_text(path.read_text() + f"- [{stem}]({target})\n")


def with_shared_page(project: Path, shared: str, linking_body: str) -> None:
    """Add a listed learner page `shared.md` and make `part-two.md` hold `linking_body`."""
    list_page(project, "learner", "shared")
    write_tree(project, {SHARED: shared, LINKING: page(linking_body)})


@pytest.mark.parametrize("name", ["Save", "**Save**"])
def test_linked_step_naming_the_target_ends_on_is_clean(
    project: Path, name: str
) -> None:
    with_shared_page(
        project, shared_page(), f"1. Click {name} (see [Shared](shared.md)).\n"
    )

    result = check(project)

    assert result.returncode == 0, result.stdout


def test_linked_step_to_a_page_without_ends_on_is_reported(project: Path) -> None:
    with_shared_page(
        project, shared_page(None), "1. Click Save (see [Shared](shared.md)).\n"
    )

    result = check(project)

    assert lines(result) == [f"{LINKING}: step 1 links shared.md, which has no ends_on"]


def test_linked_step_that_does_not_name_ends_on_is_reported(project: Path) -> None:
    with_shared_page(
        project, shared_page(), "1. Click Done (see [Shared](shared.md)).\n"
    )

    result = check(project)

    assert lines(result) == [
        f"{LINKING}: step 1 links shared.md but does not name Save"
    ]


def test_ends_on_held_only_by_the_link_title_does_not_count(project: Path) -> None:
    with_shared_page(
        project, shared_page(), "1. Click Done (see [Save it](shared.md)).\n"
    )

    result = check(project)

    assert lines(result) == [
        f"{LINKING}: step 1 links shared.md but does not name Save"
    ]


def test_step_with_an_image_under_it_is_not_a_linked_step(project: Path) -> None:
    body = (
        "1. Click Done (see [Shared](shared.md)).\n\n"
        "   ![Done](../images/a.png)\n\n   *As Learner: done*\n"
    )
    with_shared_page(project, shared_page(None), body)

    result = check(project)

    assert result.returncode == 0, result.stdout


def test_linked_step_to_a_missing_page_reports_only_the_dangling_link(
    project: Path,
) -> None:
    write_tree(project, {LINKING: page("1. Click Save (see [Gone](gone.md)).\n")})

    result = check(project)

    assert lines(result) == [f"{LINKING}: link does not resolve: gone.md"]


def test_linked_step_inside_a_code_fence_is_ignored(project: Path) -> None:
    body = "```markdown\n1. Click Done (see [Shared](shared.md)).\n```\n"
    with_shared_page(project, shared_page(), body)

    result = check(project)

    assert lines(result) == [f"{SHARED}: no step links this shared page"]


def test_a_two_digit_step_marker_is_named_in_full(project: Path) -> None:
    body = "10. Click Done (see [Shared](shared.md)).\n"
    with_shared_page(project, shared_page(), body)

    result = check(project)

    assert lines(result) == [
        f"{LINKING}: step 10 links shared.md but does not name Save"
    ]


def test_missing_permission_note_linking_a_page_without_ends_on_is_clean(
    project: Path,
) -> None:
    body = (
        "1. Open it.\n\n2. Select **Award**. Without the role you see no **Award**. "
        "Ask an admin to give you the role (see [Shared](shared.md)).\n"
    )
    with_shared_page(project, shared_page(None), body)

    result = check(project)

    assert result.returncode == 0, result.stdout


def test_later_one_sentence_step_linking_a_page_without_ends_on_is_reported(
    project: Path,
) -> None:
    body = "1. Open it.\n\n2. Click Save (see [Shared](shared.md)).\n"
    with_shared_page(project, shared_page(None), body)

    result = check(project)

    assert lines(result) == [f"{LINKING}: step 2 links shared.md, which has no ends_on"]


def test_linked_step_to_a_reference_page_is_clean(project: Path) -> None:
    body = "1. Read the roles (see [About it](../reference/about-it.md)).\n"
    write_tree(project, {LINKING: page(body)})

    result = check(project)

    assert result.returncode == 0, result.stdout


def test_linked_step_that_leaves_the_manual_reports_only_that(project: Path) -> None:
    target = "../../../upstream/manual/learner/page.md"
    write_tree(
        project,
        {
            "upstream/manual/learner/page.md": "# Upstream\n",
            LINKING: page(f"1. Open it (see [Upstream]({target})).\n"),
        },
    )

    result = check(project)

    assert lines(result) == [f"{LINKING}: link leaves the manual: {target}"]


NOT_LINKED = (
    "links shared page shared.md but is not a linked step; end the step at the link"
)


@pytest.mark.parametrize(
    "body",
    [
        "1. Click Save (see [Shared](shared.md)). The page lists every save.\n",
        "1. Click Save (see [Shared](shared.md)).\n\n"
        "   ![Save](../images/a.png)\n\n   *As Learner: saved*\n",
    ],
    ids=["sentence-after-link", "screenshot"],
)
def test_step_linking_a_shared_page_that_is_not_a_linked_step_is_reported(
    project: Path, body: str
) -> None:
    with_shared_page(project, shared_page(), body)

    result = check(project)

    assert lines(result) == [f"{LINKING}: step 1 {NOT_LINKED}"]


@pytest.mark.parametrize("ends_on", ['"Save"', "'Save'"])
def test_quoted_ends_on_is_matched_without_its_quotes(
    project: Path, ends_on: str
) -> None:
    with_shared_page(
        project, shared_page(ends_on), "1. Click Save (see [Shared](shared.md)).\n"
    )

    result = check(project)

    assert result.returncode == 0, result.stdout


def test_ends_on_capitalised_in_the_step_is_matched(project: Path) -> None:
    with_shared_page(
        project,
        shared_page("quick view"),
        "1. Quick view the attempt (see [Shared](shared.md)).\n",
    )

    result = check(project)

    assert result.returncode == 0, result.stdout


def test_ends_on_inside_a_longer_word_does_not_count(project: Path) -> None:
    with_shared_page(
        project, shared_page("Report"), "1. Open Reports (see [Shared](shared.md)).\n"
    )

    result = check(project)

    assert lines(result) == [
        f"{LINKING}: step 1 links shared.md but does not name Report"
    ]


def add_shared_pages(project: Path, pages: dict[str, str]) -> None:
    """Add listed learner pages named by file stem, each holding the given body."""
    for stem, body in pages.items():
        list_page(project, "learner", stem)
        write_tree(
            project,
            {
                f"{MANUAL}/learner/{stem}.md": page(body).replace(
                    "captured: x\n", "captured: x\nends_on: Save\n"
                )
            },
        )


def link_to(stem: str, number: int = 1) -> str:
    return f"{number}. Click Save (see [Shared]({stem}.md)).\n"


def test_shared_page_no_step_links_is_reported(project: Path) -> None:
    with_shared_page(project, shared_page(), "# Part two\n")

    result = check(project)

    assert lines(result) == [f"{SHARED}: no step links this shared page"]


def test_chain_two_shared_pages_deep_is_clean(project: Path) -> None:
    add_shared_pages(project, {"inner": "1. Open it.\n", "outer": link_to("inner")})
    write_tree(project, {LINKING: page(link_to("outer"))})

    result = check(project)

    assert result.returncode == 0, result.stdout


def test_chain_three_shared_pages_deep_is_reported(project: Path) -> None:
    add_shared_pages(
        project,
        {
            "deepest": "1. Open it.\n",
            "inner": link_to("deepest"),
            "outer": link_to("inner"),
        },
    )
    write_tree(project, {LINKING: page(link_to("outer"))})

    result = check(project)

    assert lines(result) == [f"{LINKING}: shared pages nest more than two deep"]


def test_cycle_of_two_shared_pages_is_reported(project: Path) -> None:
    add_shared_pages(project, {"one": link_to("two"), "two": link_to("one")})
    write_tree(project, {LINKING: page(link_to("one"))})

    result = check(project)

    assert f"{LINKING}: shared pages nest more than two deep" in lines(result)


def test_third_level_from_a_later_step_of_a_shared_page_is_reported(
    project: Path,
) -> None:
    add_shared_pages(
        project,
        {
            "deepest": "1. Open it.\n",
            "inner": link_to("deepest"),
            "outer": "1. Start.\n2. Go on.\n" + link_to("inner", 3),
        },
    )
    write_tree(project, {LINKING: page(link_to("outer"))})

    result = check(project)

    assert lines(result) == [f"{LINKING}: shared pages nest more than two deep"]


def test_page_with_two_too_deep_steps_is_reported_once(project: Path) -> None:
    add_shared_pages(
        project,
        {
            "deepest": "1. Open it.\n",
            "inner": link_to("deepest"),
            "outer": link_to("inner"),
        },
    )
    write_tree(project, {LINKING: page(link_to("outer") + link_to("outer", 2))})

    result = check(project)

    assert lines(result) == [f"{LINKING}: shared pages nest more than two deep"]


def test_step_copying_the_first_step_of_a_shared_page_is_reported(
    project: Path,
) -> None:
    with_shared_page(project, shared_page(), "1. Open it.\n")

    result = check(project)

    assert sorted(lines(result)) == sorted(
        [
            f"{SHARED}: no step links this shared page",
            f"{LINKING}: step 1 repeats the first step of {SHARED}; link it instead",
        ]
    )


def test_same_first_step_in_another_audience_is_not_reported(project: Path) -> None:
    with_shared_page(project, shared_page(), link_to("shared"))
    write_tree(project, {f"{MANUAL}/educator/other.md": page("1. Open it.\n")})
    for index, target in (
        (f"{MANUAL}/index.md", "educator/other.md"),
        (f"{MANUAL}/educator/index.md", "other.md"),
    ):
        path = project / index
        path.write_text(path.read_text() + f"- [Other]({target})\n")

    result = check(project)

    assert result.returncode == 0, result.stdout


def test_shared_page_whose_first_step_is_a_linked_step_is_not_reported(
    project: Path,
) -> None:
    add_shared_pages(project, {"inner": "1. Open it.\n", "outer": link_to("inner")})
    write_tree(project, {LINKING: page(link_to("outer") + link_to("inner", 2))})

    result = check(project)

    assert result.returncode == 0, result.stdout


ROLES_TABLE = (
    "## Who can do this\n\n| Role | Can do this |\n| --- | --- |\n| Admin | Yes |\n"
)
ROLES_FLAG = "--role-table-audience"
ROLES_PROBLEM = "lacks the roles table"


def add_task_page(project: Path, audience: str, stem: str, body: str) -> str:
    """Add a listed task page to an audience folder and return its path from the project root."""
    list_page(project, audience, stem)
    name = f"{MANUAL}/{audience}/{stem}.md"
    write_tree(project, {name: page(body)})
    return name


@pytest.mark.parametrize(
    "body",
    [
        "# Task\n",
        "# Task\n\n## Who can do this\n\n| Person | Can do this |\n| --- | --- |\n",
        "# Task\n\n## Who can do this\n\nAnyone with access.\n",
        "# Task\n\n```\n" + ROLES_TABLE + "```\n",
    ],
    ids=["no-heading", "other-header", "prose", "in-code-fence"],
)
def test_task_page_without_the_roles_table_is_reported_when_asked(
    project: Path, body: str
) -> None:
    name = add_task_page(project, "educator", "task", body)

    result = check(project, MANUAL, ROLES_FLAG, "educator")

    assert result.returncode == 1
    assert lines(result) == [f"{name}: {ROLES_PROBLEM}"]


def test_task_page_without_the_roles_table_is_clean_without_the_flag(
    project: Path,
) -> None:
    add_task_page(project, "educator", "task", "# Task\n")

    result = check(project)

    assert result.returncode == 0, result.stdout


def test_task_page_with_a_padded_roles_header_is_clean(project: Path) -> None:
    body = (
        "# Task\n\n## Who can do this\n\n|  Role   |   Can do this  |\n| --- | --- |\n"
    )
    add_task_page(project, "educator", "task", body)

    result = check(project, MANUAL, ROLES_FLAG, "educator")

    assert result.returncode == 0, result.stdout


def test_flag_checks_only_the_folder_it_names(project: Path) -> None:
    add_task_page(project, "learner", "task", "# Task\n")

    result = check(project, MANUAL, ROLES_FLAG, "educator")

    assert result.returncode == 0, result.stdout


def test_wrapper_accepts_zero_one_and_two_flags(project: Path) -> None:
    learner = add_task_page(project, "learner", "task", "# Task\n")
    educator = add_task_page(project, "educator", "task", "# Task\n")

    assert check(project).returncode == 0
    assert lines(check(project, MANUAL, ROLES_FLAG, "educator")) == [
        f"{educator}: {ROLES_PROBLEM}"
    ]
    both = check(project, MANUAL, ROLES_FLAG, "educator", ROLES_FLAG, "learner")
    assert f"{educator}: {ROLES_PROBLEM}" in lines(both)
    assert f"{learner}: {ROLES_PROBLEM}" in lines(both)


@pytest.mark.parametrize(
    "flags",
    [[ROLES_FLAG], ["--unknown"]],
    ids=["flag-without-value", "unknown-flag"],
)
def test_bad_flag_exits_two_with_usage(project: Path, flags: list[str]) -> None:
    result = check(project, MANUAL, *flags)

    assert result.returncode == 2
    assert "usage:" in result.stderr


@pytest.mark.parametrize(
    "value", ["nowhere", "images", "reference", "../educator", "-x"]
)
def test_value_that_is_not_an_audience_folder_exits_two(
    project: Path, value: str
) -> None:
    result = check(project, MANUAL, f"{ROLES_FLAG}={value}")

    assert result.returncode == 2
    assert result.stderr.strip() == (
        f"Error: {ROLES_FLAG} {value} is not an audience folder"
    )


def test_flag_given_before_the_manual_directory_exits_two_with_usage(
    project: Path,
) -> None:
    result = check(project, ROLES_FLAG, "educator", MANUAL)

    assert result.returncode == 2
    assert result.stderr.startswith("Usage: check_manual.sh <manual-dir>")
