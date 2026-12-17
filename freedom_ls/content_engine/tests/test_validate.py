"""Tests for the content scanner and its cross-file validation."""

import tempfile
from pathlib import Path

import pytest

from freedom_ls.content_engine.validate import (
    IGNORED_PROBLEM,
    auto_discovered_children,
    content_key,
    disturbance_warnings,
    explanation_warnings,
    get_all_files,
    is_ignored,
    parse_single_file,
    read_ignore_list,
    validate,
    validate_application_form_declarations,
    validate_children_lists,
    validate_disturbance_placements,
    validate_due_date_placements,
    validate_form_conditions,
    validate_form_draw,
    validate_form_section_placement,
    validate_form_shuffle,
    validate_question_sections,
    validate_reference_lists,
)

# Tests for the content scanner: file discovery and cross-file validation
# of an article's `image` path.


def test_get_all_files_skips_widget_declarations(tmp_path: Path) -> None:
    """Widget declarations live in the dot-prefixed `.claude/` directory,
    which is never scanned as content."""
    # Arrange
    (tmp_path / "course.md").write_text("---\ncontent_type: COURSE\ntitle: X\n---\n")
    widgets_dir = tmp_path / ".claude" / "fls-content" / "widgets"
    widgets_dir.mkdir(parents=True)
    (widgets_dir / "c-foo.md").write_text("# `c-foo`\n\n**Allowed attributes:** none\n")

    # Act
    found = get_all_files(tmp_path)

    # Assert
    assert found == [tmp_path / "course.md"]


def _write(path: Path, content: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return path


def _article(path: Path, image: str | None = None) -> Path:
    image_line = f"image: {image}\nimage_alt: A cover\n" if image else ""
    return _write(
        path,
        f"---\ncontent_type: ARTICLE\ntitle: An Article\n"
        f"published_on: 2026-01-02\n{image_line}---\nBody\n",
    )


def test_missing_article_image_fails_naming_file_path_and_field(tmp_path: Path):
    _article(tmp_path / "post.md", image="images/missing.png")

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    message = str(exc_info.value)
    assert "post.md" in message
    assert "images/missing.png" in message
    assert "Field: image" in message


def test_article_image_that_exists_passes(tmp_path: Path):
    _write(tmp_path / "images" / "cover.png", "png")
    _article(tmp_path / "post.md", image="images/cover.png")

    validate(tmp_path)


def test_article_image_under_an_underscore_directory_fails(tmp_path: Path):
    _write(tmp_path / "_drafts" / "cover.png", "png")
    _article(tmp_path / "post.md", image="_drafts/cover.png")

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    assert "_drafts/cover.png" in str(exc_info.value)


def test_article_image_that_is_not_an_image_fails(tmp_path: Path):
    _write(tmp_path / "handout.pdf", "pdf")
    _article(tmp_path / "post.md", image="handout.pdf")

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    message = str(exc_info.value)
    assert "handout.pdf" in message
    assert "Field: image" in message
    assert "not an image" in message


def test_article_image_pointing_at_a_content_file_fails(tmp_path: Path):
    _article(tmp_path / "other.md")
    _article(tmp_path / "post.md", image="other.md")

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    assert "not an image" in str(exc_info.value)


def test_article_image_path_with_parent_segments_resolves(tmp_path: Path):
    _write(tmp_path / "shared" / "cover.png", "png")
    _article(tmp_path / "posts" / "post.md", image="../shared/cover.png")

    validate(tmp_path)


def test_topic_image_key_is_not_checked(tmp_path: Path):
    _write(
        tmp_path / "topic.md",
        "---\ncontent_type: TOPIC\ntitle: A Topic\nimage: missing.png\n---\nBody\n",
    )

    validate(tmp_path)


def test_validating_the_article_file_alone_skips_the_image_check(tmp_path: Path):
    article = _article(tmp_path / "post.md", image="images/missing.png")

    validate(article)


# Cross-file validation of a course's `categories`/`dashboard_category` references.


def _write_in_directory(directory: Path, name: str, content: str) -> None:
    (directory / name).write_text(content)


def _course_dir(repo_dir: Path, name: str = "data-literacy") -> Path:
    """A course's own subdirectory, matching how content is actually authored."""
    course_dir = repo_dir / name
    course_dir.mkdir()
    return course_dir


def test_unknown_category_slug_fails_with_file_slug_and_declared_set():
    """A course naming an undeclared slug in categories fails, naming the file, the slug and the declared set."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            repo_dir,
            "course_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: start-here
    title: Start here
  - slug: technical
    title: Technical
""",
        )
        _write_in_directory(
            _course_dir(repo_dir),
            "course.md",
            """---
content_type: COURSE
title: Data Literacy
categories:
  - tecnical
---
""",
        )

        with pytest.raises(ValueError, match="Validation failed") as exc_info:
            validate(repo_dir)

        message = str(exc_info.value)
        assert "course.md" in message
        assert "tecnical" in message
        assert "start-here" in message
        assert "technical" in message


def test_unknown_dashboard_category_fails_naming_file_slug_and_declared_set():
    """An undeclared dashboard_category fails the same way as an undeclared categories entry."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            repo_dir,
            "course_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
""",
        )
        _write_in_directory(
            _course_dir(repo_dir),
            "course.md",
            """---
content_type: COURSE
title: Data Literacy
categories:
  - technical
dashboard_category: leadership
---
""",
        )

        with pytest.raises(ValueError, match="Validation failed") as exc_info:
            validate(repo_dir)

        message = str(exc_info.value)
        assert "course.md" in message
        assert "leadership" in message
        assert "technical" in message


def test_dashboard_category_outside_own_categories_fails():
    """A dashboard_category not among the course's own categories fails, naming both."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            repo_dir,
            "course_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
  - slug: leadership
    title: Leadership
""",
        )
        _write_in_directory(
            _course_dir(repo_dir),
            "course.md",
            """---
content_type: COURSE
title: Data Literacy
categories:
  - technical
dashboard_category: leadership
---
""",
        )

        with pytest.raises(ValueError, match="Validation failed") as exc_info:
            validate(repo_dir)

        message = str(exc_info.value)
        assert "course.md" in message
        assert "leadership" in message
        assert "technical" in message


def test_omitting_dashboard_category_with_two_or_more_categories_fails_naming_candidates():
    """Two or more categories with no dashboard_category fails and lists the candidates."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            repo_dir,
            "course_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
  - slug: leadership
    title: Leadership
""",
        )
        _write_in_directory(
            _course_dir(repo_dir),
            "course.md",
            """---
content_type: COURSE
title: Data Literacy
categories:
  - technical
  - leadership
---
""",
        )

        with pytest.raises(ValueError, match="Validation failed") as exc_info:
            validate(repo_dir)

        message = str(exc_info.value)
        assert "course.md" in message
        assert "technical" in message
        assert "leadership" in message


def test_retired_category_key_fails_naming_both_replacements():
    """A course still using the retired category key fails, naming categories and dashboard_category."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            _course_dir(repo_dir),
            "course.md",
            """---
content_type: COURSE
title: Data Literacy
category: Technical
---
""",
        )

        with pytest.raises(ValueError, match="Validation failed") as exc_info:
            validate(repo_dir)

        message = str(exc_info.value)
        assert "categories" in message
        assert "dashboard_category" in message


def test_two_course_categories_declarations_fail_naming_both_files():
    """Two COURSE_CATEGORIES declarations in one repo fail, naming both files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            repo_dir,
            "course_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
""",
        )
        _write_in_directory(
            repo_dir,
            "other_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: leadership
    title: Leadership
""",
        )

        with pytest.raises(ValueError, match="Validation failed") as exc_info:
            validate(repo_dir)

        message = str(exc_info.value)
        assert "course_categories.yaml" in message
        assert "other_categories.yaml" in message


def test_duplicate_category_slug_fails_naming_the_slug_and_file():
    """Two entries sharing a slug fail, naming the slug and the file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            repo_dir,
            "course_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
  - slug: technical
    title: Technical Again
""",
        )

        with pytest.raises(ValueError, match="Validation failed") as exc_info:
            validate(repo_dir)

        message = str(exc_info.value)
        assert "technical" in message
        assert "course_categories.yaml" in message


def test_duplicate_category_uuid_fails_naming_the_uuid_and_both_slugs():
    """Two entries sharing a uuid fail, naming the uuid and both slugs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        shared_uuid = "10000000-0000-0000-0000-000000000099"
        _write_in_directory(
            repo_dir,
            "course_categories.yaml",
            f"""---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
    uuid: {shared_uuid}
  - slug: leadership
    title: Leadership
    uuid: {shared_uuid}
""",
        )

        with pytest.raises(ValueError, match="Validation failed") as exc_info:
            validate(repo_dir)

        message = str(exc_info.value)
        assert shared_uuid in message
        assert "technical" in message
        assert "leadership" in message


def test_invalid_category_slug_fails_naming_the_slug_and_file():
    """An entry whose slug is not a valid slug fails, naming the slug and the file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            repo_dir,
            "course_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: "bad slug!"
    title: Bad
""",
        )

        with pytest.raises(ValueError, match="Validation failed") as exc_info:
            validate(repo_dir)

        message = str(exc_info.value)
        assert "bad slug!" in message
        assert "course_categories.yaml" in message


def test_reserved_category_slug_fails_naming_the_reserved_set():
    """An entry whose slug is a reserved section slug fails and lists the reserved set."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            repo_dir,
            "course_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: recommended
    title: Recommended
""",
        )

        with pytest.raises(ValueError, match="Validation failed") as exc_info:
            validate(repo_dir)

        message = str(exc_info.value)
        assert "recommended" in message


def test_category_file_inside_course_directory_fails():
    """A COURSE_CATEGORIES file inside a course directory fails, naming the file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        course_dir = repo_dir / "courses" / "data-literacy"
        course_dir.mkdir(parents=True)
        _write_in_directory(
            course_dir,
            "course.md",
            """---
content_type: COURSE
title: Data Literacy
---
""",
        )
        _write_in_directory(
            course_dir,
            "course_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
""",
        )

        with pytest.raises(ValueError, match="Validation failed") as exc_info:
            validate(repo_dir)

        message = str(exc_info.value)
        assert "course_categories.yaml" in message
        assert "repo root" in message


def test_category_file_after_referencing_courses_validates():
    """A category file appearing later in the sorted file walk still satisfies the courses that reference it."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            _course_dir(repo_dir),
            "course.md",
            """---
content_type: COURSE
title: Data Literacy
categories:
  - technical
---
""",
        )
        _write_in_directory(
            repo_dir,
            "zz_course_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
""",
        )

        validate(repo_dir)


def test_five_bad_courses_produce_five_messages_in_one_run():
    """Five courses each naming an undeclared category all fail together, in one run."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            repo_dir,
            "course_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
""",
        )
        for index in range(5):
            _write_in_directory(
                _course_dir(repo_dir, f"course-{index}"),
                "course.md",
                f"""---
content_type: COURSE
title: Course {index}
categories:
  - not-a-real-category-{index}
---
""",
            )

        with pytest.raises(ValueError, match="Validation failed") as exc_info:
            validate(repo_dir)

        message = str(exc_info.value)
        for index in range(5):
            assert f"not-a-real-category-{index}" in message
        assert message.count("❌ Unknown category") == 5


def test_omitting_both_new_keys_passes():
    """A course with no categories and no dashboard_category is the catch-all, not an error."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            _course_dir(repo_dir),
            "course.md",
            """---
content_type: COURSE
title: Data Literacy
---
""",
        )

        validate(repo_dir)


def test_one_category_with_no_dashboard_category_passes():
    """A course with exactly one category and no dashboard_category resolves via the shorthand."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        _write_in_directory(
            repo_dir,
            "course_categories.yaml",
            """---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
""",
        )
        _write_in_directory(
            _course_dir(repo_dir),
            "course.md",
            """---
content_type: COURSE
title: Data Literacy
categories:
  - technical
---
""",
        )

        validate(repo_dir)


# Cross-file validation of the path a content widget points at.


def _write_widget_file(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return path


def _widget_article(path: Path, slug: str | None = None, body: str = "") -> Path:
    slug_line = f"slug: {slug}\n" if slug else ""
    return _write_widget_file(
        path,
        f"---\ncontent_type: ARTICLE\ntitle: An Article\n"
        f"published_on: 2026-01-02\n{slug_line}---\n{body}\n",
    )


def _topic(path: Path, body: str = "") -> Path:
    return _write_widget_file(
        path, f"---\ncontent_type: TOPIC\ntitle: A Topic\n---\n{body}\n"
    )


def _course(path: Path, body: str = "") -> Path:
    return _write_widget_file(
        path, f"---\ncontent_type: COURSE\ntitle: A Course\n---\n{body}\n"
    )


def _declaration_quiz(directory: Path, declared: bool) -> None:
    declaration = "requires_declaration: true\n" if declared else ""
    _write_widget_file(
        directory / "form.md",
        "---\ncontent_type: FORM\ntitle: Signed quiz\nstrategy: QUIZ\n"
        f"quiz_show_incorrect: true\nquiz_pass_percentage: 70\n{declaration}---\n",
    )


def _course_naming_application_form(path: Path, form_path: str) -> None:
    _write_widget_file(
        path,
        "---\ncontent_type: COURSE\ntitle: Gated\naccess_config:\n"
        f"  access_type: application_gated\n  application_form: {form_path}\n---\n",
    )


def _application_form_declaration_errors(directory: Path) -> list[str]:
    parsed = [
        item
        for file_path in get_all_files(directory)
        if file_path.suffix in {".md", ".yaml", ".yml"}
        for item in parse_single_file(file_path)
    ]
    return validate_application_form_declarations(parsed)


@pytest.mark.dev_tooling
def test_an_application_form_that_requires_a_declaration_fails(
    tmp_path: Path,
) -> None:
    _declaration_quiz(tmp_path / "application", declared=True)
    _course_naming_application_form(
        tmp_path / "course" / "course.md", "../application/form.md"
    )

    (error,) = _application_form_declaration_errors(tmp_path)

    assert "course.md" in error
    assert "../application/form.md" in error
    assert "requires_declaration" in error


@pytest.mark.dev_tooling
def test_an_application_form_without_a_declaration_passes(tmp_path: Path) -> None:
    _declaration_quiz(tmp_path / "application", declared=False)
    _course_naming_application_form(
        tmp_path / "course" / "course.md", "../application/form.md"
    )

    assert _application_form_declaration_errors(tmp_path) == []


@pytest.mark.dev_tooling
def test_a_declaration_quiz_no_course_names_as_its_application_form_passes(
    tmp_path: Path,
) -> None:
    _declaration_quiz(tmp_path / "quiz", declared=True)

    assert _application_form_declaration_errors(tmp_path) == []


@pytest.mark.parametrize(
    "widget", ["c-article-link", "c-article-card", "c-course-card"]
)
def test_broken_widget_path_fails_naming_file_and_path(tmp_path: Path, widget: str):
    _topic(tmp_path / "topic.md", f'<{widget} path="missing/thing.md"></{widget}>')

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    message = str(exc_info.value)
    assert "topic.md" in message
    assert "missing/thing.md" in message
    assert "no content file at this path" in message
    assert f"{widget} path" in message


@pytest.mark.parametrize("widget", ["c-article-link", "c-article-card"])
def test_article_widget_pointing_at_a_topic_fails(tmp_path: Path, widget: str):
    _topic(tmp_path / "target.md")
    _topic(tmp_path / "topic.md", f'<{widget} path="target.md"></{widget}>')

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    message = str(exc_info.value)
    assert "topic.md" in message
    assert "not an ARTICLE" in message


def test_course_card_pointing_at_an_article_fails(tmp_path: Path):
    _widget_article(tmp_path / "post.md")
    _topic(tmp_path / "topic.md", '<c-course-card path="post.md"></c-course-card>')

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    message = str(exc_info.value)
    assert "post.md" in message
    assert "not a COURSE" in message


def test_duplicate_article_slugs_fail_naming_both_files(tmp_path: Path):
    _widget_article(tmp_path / "first.md", slug="same-slug")
    _widget_article(tmp_path / "second.md", slug="same-slug")

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    message = str(exc_info.value)
    assert "same-slug" in message
    assert "first.md" in message
    assert "second.md" in message


def test_duplicate_course_slugs_fail_naming_both_files(tmp_path: Path):
    _write_widget_file(
        tmp_path / "first" / "course.md",
        "---\ncontent_type: COURSE\ntitle: First\nslug: onboarding\n---\n",
    )
    _write_widget_file(
        tmp_path / "second" / "course.md",
        "---\ncontent_type: COURSE\ntitle: Second\nslug: onboarding\n---\n",
    )

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    message = str(exc_info.value)
    assert "Duplicate course slug 'onboarding'" in message
    assert "first" in message
    assert "second" in message


def test_valid_tree_with_all_three_widgets_passes(tmp_path: Path):
    _widget_article(tmp_path / "blog" / "post.md", slug="post")
    _course(tmp_path / "course" / "course.md")
    _topic(
        tmp_path / "topic.md",
        '<c-article-link path="blog/post.md"></c-article-link>\n\n'
        '<c-article-card path="./blog/../blog/post.md"></c-article-card>\n\n'
        '<c-course-card path="course/course.md"></c-course-card>',
    )

    validate(tmp_path)


# How `tags` is read off a content file.


def test_frontmatter_without_tags_key_parses_to_empty_list(make_temp_file):
    content = """---
content_type: TOPIC
title: Topic Without Tags
---
"""
    temp_file = make_temp_file(suffix=".md", content=content)
    parsed_items = parse_single_file(temp_file)

    assert len(parsed_items) == 1
    assert parsed_items[0].tags == []


def test_frontmatter_with_a_bare_tags_key_parses_to_empty_list(make_temp_file):
    """YAML reads a valueless `tags:` as None; it means "no tags", not invalid."""
    content = """---
content_type: TOPIC
title: Topic With A Bare Tags Key
tags:
---
"""
    temp_file = make_temp_file(suffix=".md", content=content)
    parsed_items = parse_single_file(temp_file)

    assert len(parsed_items) == 1
    assert parsed_items[0].tags == []


def _activity(path: Path) -> Path:
    return _write_widget_file(
        path, "---\ncontent_type: ACTIVITY\ntitle: An Activity\n---\nBody\n"
    )


def _part(path: Path) -> Path:
    return _write_widget_file(
        path, "---\ncontent_type: COURSE_PART\ntitle: A Part\n---\n"
    )


def _course_with_entries(path: Path, entries: list[str]) -> Path:
    """A course whose children are the given `path` values, each with a due date."""
    lines = "".join(
        f"  - path: {entry}\n    due_days_after_registration: 3\n" for entry in entries
    )
    return _write_widget_file(
        path, f"---\ncontent_type: COURSE\ntitle: A Course\nchildren:\n{lines}---\n"
    )


def _placement_errors(directory: Path) -> list[str]:
    parsed = [
        item
        for file_path in get_all_files(directory)
        for item in parse_single_file(file_path)
    ]
    return validate_due_date_placements(parsed)


@pytest.mark.parametrize(
    ("filename", "make_child"),
    [
        ("activity.md", _activity),
        ("article.md", _widget_article),
        ("part.yaml", _part),
    ],
)
def test_due_keys_on_a_non_topic_non_form_entry_fail_naming_file_entry_and_path(
    tmp_path: Path, filename: str, make_child
):
    make_child(tmp_path / filename)
    _course_with_entries(tmp_path / "course.md", [filename])

    errors = _placement_errors(tmp_path)

    assert len(errors) == 1
    assert "course.md" in errors[0]
    assert "children[0]" in errors[0]
    assert filename in errors[0]


def test_two_bad_entries_give_two_messages(tmp_path: Path):
    _activity(tmp_path / "activity.md")
    _widget_article(tmp_path / "article.md")
    _course_with_entries(tmp_path / "course.md", ["activity.md", "article.md"])

    errors = _placement_errors(tmp_path)

    assert len(errors) == 2


def test_due_keys_on_a_topic_entry_pass(tmp_path: Path):
    _topic(tmp_path / "topic.md")
    _course_with_entries(tmp_path / "course.md", ["topic.md"])

    assert _placement_errors(tmp_path) == []


def test_a_non_topic_entry_without_due_keys_passes(tmp_path: Path):
    _activity(tmp_path / "activity.md")
    _write_widget_file(
        tmp_path / "course.md",
        "---\ncontent_type: COURSE\ntitle: A Course\nchildren:\n"
        "  - path: activity.md\n---\n",
    )

    assert _placement_errors(tmp_path) == []


def test_a_bad_entry_naming_nothing_gives_no_message_here(tmp_path: Path):
    _course_with_entries(tmp_path / "course.md", ["missing.md"])

    assert _placement_errors(tmp_path) == []


def test_validate_lists_a_due_date_on_an_activity_entry_in_the_report(tmp_path: Path):
    _activity(tmp_path / "activity.md")
    _course_with_entries(tmp_path / "course.md", ["activity.md"])

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    assert "Invalid due date placement" in str(exc_info.value)
    assert "activity.md" in str(exc_info.value)


def _course_placing_part(
    path: Path, part_path: str, nested: list[str], part_dir_prefix: str = ""
) -> Path:
    """A course placing the part at `part_path`, with a nested children: entry per path."""
    lines = "".join(
        f"      - path: {entry}\n        due_days_after_registration: 3\n"
        for entry in nested
    )
    return _write_widget_file(
        path,
        "---\ncontent_type: COURSE\ntitle: A Course\nchildren:\n"
        f"  - path: {part_dir_prefix}{part_path}\n    children:\n{lines}---\n",
    )


def _part_listing(path: Path, children: list[str]) -> Path:
    lines = "".join(f"  - path: {child}\n" for child in children)
    return _write_widget_file(
        path,
        f"---\ncontent_type: COURSE_PART\ntitle: A Part\nchildren:\n{lines}---\n",
    )


def test_a_nested_list_naming_the_parts_children_passes(tmp_path: Path) -> None:
    _topic(tmp_path / "part" / "intro.md")
    _part_listing(tmp_path / "part" / "part.yaml", ["intro.md"])
    _course_placing_part(tmp_path / "course.md", "part/part.yaml", ["intro.md"])

    assert _placement_errors(tmp_path) == []


def test_a_nested_list_on_an_auto_discovered_part_passes(tmp_path: Path) -> None:
    _topic(tmp_path / "part" / "intro.md")
    _write_widget_file(
        tmp_path / "part" / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: A Part\n---\n",
    )
    _course_placing_part(tmp_path / "course.md", "part/part.yaml", ["intro.md"])

    assert _placement_errors(tmp_path) == []


def test_a_nested_list_in_a_part_yaml_entry_fails(tmp_path: Path) -> None:
    _topic(tmp_path / "intro.md")
    _write_widget_file(
        tmp_path / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: A Part\nchildren:\n"
        "  - path: intro.md\n    children:\n"
        "      - path: intro.md\n        due_days_after_registration: 3\n---\n",
    )

    errors = _placement_errors(tmp_path)

    assert len(errors) == 1
    assert "a nested children: list in a part.yaml entry" in errors[0]
    assert "children[0].children" in errors[0]


def test_a_nested_list_on_a_topic_entry_fails(tmp_path: Path) -> None:
    _topic(tmp_path / "topic.md")
    _course_placing_part(tmp_path / "course.md", "topic.md", ["x.md"])

    errors = _placement_errors(tmp_path)

    assert len(errors) == 1
    assert "a nested children: list on a TOPIC placement" in errors[0]


def test_a_nested_path_naming_nothing_in_a_listed_part_lists_the_parts_children(
    tmp_path: Path,
) -> None:
    _topic(tmp_path / "part" / "intro.md")
    _topic(tmp_path / "part" / "sub" / "deeper.md")
    _part_listing(tmp_path / "part" / "part.yaml", ["intro.md", "sub/deeper.md"])
    _course_placing_part(tmp_path / "course.md", "part/part.yaml", ["missing.md"])

    errors = _placement_errors(tmp_path)

    assert len(errors) == 1
    assert "the part has no child at this path" in errors[0]
    assert "children[0].children[0]" in errors[0]
    assert "missing.md" in errors[0]
    assert "intro.md, sub/deeper.md" in errors[0]


def test_a_nested_path_naming_nothing_in_an_auto_discovered_part_lists_its_children(
    tmp_path: Path,
) -> None:
    _topic(tmp_path / "part" / "01-intro" / "content.md")
    _write_widget_file(
        tmp_path / "part" / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: A Part\n---\n",
    )
    _course_placing_part(tmp_path / "course.md", "part/part.yaml", ["missing.md"])

    errors = _placement_errors(tmp_path)

    assert len(errors) == 1
    assert "01-intro/content.md" in errors[0]


def test_a_nested_path_naming_a_part_fails(tmp_path: Path) -> None:
    _part_listing(tmp_path / "part" / "part.yaml", ["inner/part.yaml"])
    _part(tmp_path / "part" / "inner" / "part.yaml")
    _course_placing_part(tmp_path / "course.md", "part/part.yaml", ["inner/part.yaml"])

    errors = _placement_errors(tmp_path)

    assert len(errors) == 1
    assert "this child is a COURSE_PART" in errors[0]


def test_a_nested_path_naming_an_activity_fails(tmp_path: Path) -> None:
    _activity(tmp_path / "part" / "act.md")
    _part_listing(tmp_path / "part" / "part.yaml", ["act.md"])
    _course_placing_part(tmp_path / "course.md", "part/part.yaml", ["act.md"])

    errors = _placement_errors(tmp_path)

    assert len(errors) == 1
    assert "this child is a ACTIVITY" in errors[0]


def test_a_child_named_twice_in_a_nested_list_fails(tmp_path: Path) -> None:
    _topic(tmp_path / "part" / "intro.md")
    _part_listing(tmp_path / "part" / "part.yaml", ["intro.md"])
    _course_placing_part(
        tmp_path / "course.md", "part/part.yaml", ["intro.md", "intro.md"]
    )

    errors = _placement_errors(tmp_path)

    assert len(errors) == 1
    assert "this child is named twice" in errors[0]
    assert "children[0].children[1]" in errors[0]


def _sibling_part(tmp_path: Path) -> None:
    """A part in a directory beside the course's, outside what the course's run parses."""
    _topic(tmp_path / "shared" / "part" / "intro.md")
    _activity(tmp_path / "shared" / "part" / "act.md")
    _part_listing(tmp_path / "shared" / "part" / "part.yaml", ["intro.md", "act.md"])


def test_a_nested_list_on_a_part_outside_the_validated_directory_passes(
    tmp_path: Path,
) -> None:
    _sibling_part(tmp_path)
    _course_placing_part(
        tmp_path / "course" / "course.md", "../shared/part/part.yaml", ["intro.md"]
    )

    assert _placement_errors(tmp_path / "course") == []


def test_a_nested_path_naming_nothing_in_a_part_outside_the_directory_fails(
    tmp_path: Path,
) -> None:
    _sibling_part(tmp_path)
    _course_placing_part(
        tmp_path / "course" / "course.md", "../shared/part/part.yaml", ["missing.md"]
    )

    errors = _placement_errors(tmp_path / "course")

    assert len(errors) == 1
    assert "the part has no child at this path" in errors[0]
    assert "intro.md, act.md" in errors[0]


def test_a_nested_path_naming_an_activity_outside_the_directory_fails(
    tmp_path: Path,
) -> None:
    _sibling_part(tmp_path)
    _course_placing_part(
        tmp_path / "course" / "course.md", "../shared/part/part.yaml", ["act.md"]
    )

    errors = _placement_errors(tmp_path / "course")

    assert len(errors) == 1
    assert "this child is a ACTIVITY" in errors[0]


def test_a_due_date_on_an_activity_outside_the_directory_fails(tmp_path: Path) -> None:
    _activity(tmp_path / "shared" / "act.md")
    _course_with_entries(tmp_path / "course" / "course.md", ["../shared/act.md"])

    errors = _placement_errors(tmp_path / "course")

    assert len(errors) == 1
    assert "a due date on a ACTIVITY placement" in errors[0]


def _multi_document_file(path: Path) -> Path:
    """A YAML file whose first document is a form page and whose last is a part."""
    return _write_widget_file(
        path,
        "---\ncontent_type: FORM_PAGE\ntitle: A Page\n"
        "---\ncontent_type: COURSE_PART\ntitle: A Part\n",
    )


def test_a_multi_document_file_reads_the_same_inside_and_outside_the_directory(
    tmp_path: Path,
) -> None:
    """The loader keeps a file's last document, so the validator reads that one whether
    the file was parsed in this run or read from disk for the entry."""
    _multi_document_file(tmp_path / "inside" / "multi.yaml")
    _course_with_entries(tmp_path / "inside" / "course.md", ["multi.yaml"])
    _multi_document_file(tmp_path / "shared" / "multi.yaml")
    _course_with_entries(tmp_path / "outside" / "course.md", ["../shared/multi.yaml"])

    inside = _placement_errors(tmp_path / "inside")
    outside = _placement_errors(tmp_path / "outside")

    assert len(inside) == len(outside) == 1
    assert "a due date on a COURSE_PART placement" in inside[0]
    assert "a due date on a COURSE_PART placement" in outside[0]


def _broken_topic(path: Path) -> Path:
    return _write_widget_file(path, "---\ncontent_type: TOPIC\n---\nNo title.\n")


def test_a_broken_file_beside_an_auto_discovered_part_is_one_placement_error(
    tmp_path: Path,
) -> None:
    """The broken file is reported on the course entry, not raised: when the part lives
    outside the validated directory nothing else would mention it."""
    _topic(tmp_path / "shared" / "part" / "intro.md")
    _broken_topic(tmp_path / "shared" / "part" / "broken.md")
    _write_widget_file(
        tmp_path / "shared" / "part" / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: A Part\n---\n",
    )
    _course_placing_part(
        tmp_path / "course" / "course.md", "../shared/part/part.yaml", ["intro.md"]
    )

    errors = _placement_errors(tmp_path / "course")

    assert len(errors) == 1
    assert "a file beside the part does not parse" in errors[0]
    assert "broken.md" in errors[0]


def test_validate_keeps_its_report_when_a_file_beside_a_part_is_broken(
    tmp_path: Path,
) -> None:
    _topic(tmp_path / "part" / "intro.md")
    _broken_topic(tmp_path / "part" / "broken.md")
    _write_widget_file(
        tmp_path / "part" / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: A Part\n---\n",
    )
    _activity(tmp_path / "activity.md")
    _course_placing_part(tmp_path / "course.md", "part/part.yaml", ["intro.md"])
    _course_with_entries(tmp_path / "other.md", ["activity.md"])

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    report = str(exc_info.value)
    assert "broken.md" in report
    assert "a due date on a ACTIVITY placement" in report


def _children_list_errors(directory: Path) -> list[str]:
    parsed = [
        item
        for file_path in get_all_files(directory)
        for item in parse_single_file(file_path)
    ]
    return validate_children_lists(parsed)


def test_a_course_naming_the_same_part_twice_fails(tmp_path: Path) -> None:
    _topic(tmp_path / "part" / "intro.md")
    _part_listing(tmp_path / "part" / "part.yaml", ["intro.md"])
    _write_widget_file(
        tmp_path / "course.md",
        "---\ncontent_type: COURSE\ntitle: A Course\nchildren:\n"
        "  - path: part/part.yaml\n  - path: ./part/part.yaml\n---\n",
    )

    errors = _children_list_errors(tmp_path)

    assert len(errors) == 1
    assert "Invalid children list" in errors[0]
    assert "course.md" in errors[0]
    assert "children[1]" in errors[0]
    assert "this child is named twice" in errors[0]


def test_a_part_naming_the_same_topic_twice_fails(tmp_path: Path) -> None:
    _topic(tmp_path / "part" / "intro.md")
    _part_listing(tmp_path / "part" / "part.yaml", ["intro.md", "intro.md"])

    errors = _children_list_errors(tmp_path)

    assert len(errors) == 1
    assert "part.yaml" in errors[0]
    assert "children[1]" in errors[0]


def test_one_file_placed_by_two_collections_passes(tmp_path: Path) -> None:
    _topic(tmp_path / "shared.md")
    _part_listing(tmp_path / "part" / "part.yaml", ["../shared.md"])
    _write_widget_file(
        tmp_path / "course.md",
        "---\ncontent_type: COURSE\ntitle: A Course\nchildren:\n"
        "  - path: shared.md\n  - path: part/part.yaml\n---\n",
    )

    assert _children_list_errors(tmp_path) == []


def test_validate_lists_a_child_named_twice_in_the_report(tmp_path: Path) -> None:
    _topic(tmp_path / "intro.md")
    _write_widget_file(
        tmp_path / "course.md",
        "---\ncontent_type: COURSE\ntitle: A Course\nchildren:\n"
        "  - path: intro.md\n  - path: intro.md\n---\n",
    )

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    assert "this child is named twice" in str(exc_info.value)


def test_several_nested_rules_in_one_file_give_one_message_each(tmp_path: Path) -> None:
    _topic(tmp_path / "part" / "intro.md")
    _activity(tmp_path / "part" / "act.md")
    _part_listing(tmp_path / "part" / "part.yaml", ["intro.md", "act.md"])
    _course_placing_part(
        tmp_path / "course.md",
        "part/part.yaml",
        ["missing.md", "act.md", "intro.md", "intro.md"],
    )

    errors = _placement_errors(tmp_path)

    assert len(errors) == 3


def test_auto_discovered_children_skips_what_the_walk_skips(tmp_path: Path) -> None:
    _topic(tmp_path / "01-topic-dir" / "content.md")
    _write_widget_file(
        tmp_path / "02-form-dir" / "form.md",
        "---\ncontent_type: FORM\ntitle: A Form\nstrategy: UNSCORED\n---\n",
    )
    _topic(tmp_path / "03-loose.md")
    _topic(tmp_path / "_draft" / "content.md")
    _write_widget_file(
        tmp_path / "course_categories.yaml",
        "---\ncontent_type: COURSE_CATEGORIES\ncategories:\n  - slug: a\n    title: A\n---\n",
    )
    part_file = _write_widget_file(
        tmp_path / "part.yaml", "---\ncontent_type: COURSE_PART\ntitle: A Part\n---\n"
    )

    found = auto_discovered_children(part_file)

    assert found == [
        (tmp_path / "01-topic-dir" / "content.md").resolve(),
        (tmp_path / "02-form-dir" / "form.md").resolve(),
        (tmp_path / "03-loose.md").resolve(),
    ]


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("part.yaml", "---\ncontent_type: COURSE_PART\ntitle: A Part\n---\n"),
        ("topic.md", "---\ncontent_type: TOPIC\ntitle: A Topic\n---\n"),
        ("broken.md", "---\ncontent_type: [unclosed\n---\n"),
    ],
)
def test_course_auto_discovery_adopts_nothing_from_reference_directory(
    tmp_path: Path, name: str, content: str
) -> None:
    course_file = _course(tmp_path / "course.md")
    _write_widget_file(tmp_path / "reference" / name, content)
    _topic(tmp_path / "01-topic.md")

    found = auto_discovered_children(course_file, is_course=True)

    assert found == [(tmp_path / "01-topic.md").resolve()]


def test_part_auto_discovery_still_adopts_reference_subdirectory(
    tmp_path: Path,
) -> None:
    part_file = _write_widget_file(
        tmp_path / "part.yaml", "---\ncontent_type: COURSE_PART\ntitle: A Part\n---\n"
    )
    _topic(tmp_path / "reference" / "content.md")

    found = auto_discovered_children(part_file)

    assert found == [(tmp_path / "reference" / "content.md").resolve()]


# Cross-file validation of a course's `reference:` list.


def _reference_list_errors(directory: Path) -> list[str]:
    parsed = [
        item
        for file_path in get_all_files(directory)
        for item in parse_single_file(file_path)
    ]
    return validate_reference_lists(parsed)


def _course_with_lists(
    path: Path, *, children: list[str], reference: list[str]
) -> Path:
    """A course with the given children: and reference: paths. A child named intro.md
    is written beside the course as a topic."""
    if "intro.md" in children:
        _topic(path.parent / "intro.md")
    child_lines = "".join(f"  - path: {c}\n" for c in children)
    reference_lines = "".join(f"  - path: {r}\n" for r in reference)
    children_block = f"children:\n{child_lines}"
    return _write_widget_file(
        path,
        "---\ncontent_type: COURSE\ntitle: A Course\n"
        f"{children_block}reference:\n{reference_lines}---\n",
    )


def test_a_part_named_twice_in_a_reference_list_fails(tmp_path: Path) -> None:
    _part(tmp_path / "glossary" / "part.yaml")
    _course_with_lists(
        tmp_path / "course.md",
        children=["intro.md"],
        reference=["glossary/part.yaml", "./glossary/part.yaml"],
    )

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 1
    assert "Invalid reference list" in errors[0]
    assert "course.md" in errors[0]
    assert "reference[1]" in errors[0]
    assert "this part is named twice" in errors[0]


def test_a_reference_part_that_is_an_explicit_child_fails(tmp_path: Path) -> None:
    _part(tmp_path / "glossary" / "part.yaml")
    _course_with_lists(
        tmp_path / "course.md",
        children=["glossary/part.yaml"],
        reference=["glossary/part.yaml"],
    )

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 1
    assert "Invalid reference list" in errors[0]
    assert "reference[0]" in errors[0]
    assert "this part is also one of the course's children" in errors[0]


def test_a_reference_part_that_is_an_auto_discovered_child_fails(
    tmp_path: Path,
) -> None:
    _part(tmp_path / "glossary" / "part.yaml")
    _write_widget_file(
        tmp_path / "course.md",
        "---\ncontent_type: COURSE\ntitle: A Course\n"
        "reference:\n  - path: glossary/part.yaml\n---\n",
    )

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 1
    assert "reference[0]" in errors[0]
    assert "auto-discovery also makes it a child" in errors[0]
    assert "Move the part into the reference/ directory" in errors[0]
    assert "children: or under reference:, not both" not in errors[0]


def test_a_reference_entry_naming_a_topic_fails_naming_its_type(
    tmp_path: Path,
) -> None:
    _topic(tmp_path / "topic.md")
    _course_with_lists(
        tmp_path / "course.md", children=["intro.md"], reference=["topic.md"]
    )

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 1
    assert "Invalid reference list" in errors[0]
    assert "reference[0]" in errors[0]
    assert "this file is a TOPIC, not a COURSE_PART" in errors[0]


def test_a_reference_entry_naming_nothing_fails(tmp_path: Path) -> None:
    _course_with_lists(
        tmp_path / "course.md", children=["intro.md"], reference=["missing/part.yaml"]
    )

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 1
    assert "Invalid reference list" in errors[0]
    assert "reference[0]" in errors[0]
    assert "no file at this path" in errors[0]


def test_a_reference_entry_naming_an_ignored_path_fails(tmp_path: Path) -> None:
    _part(tmp_path / "drafts" / "part.yaml")
    _course_with_lists(
        tmp_path / "course.md", children=["intro.md"], reference=["drafts/part.yaml"]
    )
    ignore = frozenset({content_key(tmp_path / "drafts")})
    parsed = parse_single_file(tmp_path / "course.md")

    errors = validate_reference_lists(parsed, ignore=ignore)

    assert len(errors) == 1
    assert "Invalid reference list" in errors[0]
    assert "reference[0]" in errors[0]
    assert IGNORED_PROBLEM in errors[0]


@pytest.mark.parametrize("skipped", ["_drafts", ".hidden"])
def test_a_reference_entry_under_a_skipped_folder_fails(
    tmp_path: Path, skipped: str
) -> None:
    _part(tmp_path / skipped / "Glossary" / "part.yaml")
    _course_with_lists(
        tmp_path / "course.md",
        children=["intro.md"],
        reference=[f"{skipped}/Glossary/part.yaml"],
    )
    parsed = parse_single_file(tmp_path / "course.md")

    errors = validate_reference_lists(parsed)

    assert len(errors) == 1
    assert "reference[0]" in errors[0]
    assert "content_save skips this part" in errors[0]


def test_a_reference_part_outside_the_loaded_root_fails(tmp_path: Path) -> None:
    _part(tmp_path / "shared" / "Glossary" / "part.yaml")
    course_file = _course_with_lists(
        tmp_path / "course" / "course.md",
        children=["intro.md"],
        reference=["../shared/Glossary/part.yaml"],
    )
    parsed = parse_single_file(course_file)

    errors = validate_reference_lists(parsed, loaded_root=tmp_path / "course")

    assert len(errors) == 1
    assert "reference[0]" in errors[0]
    assert "sits outside the directory content_save was given" in errors[0]


def test_a_reference_part_outside_the_validated_path_passes_without_loaded_root(
    tmp_path: Path,
) -> None:
    _part(tmp_path / "shared" / "Glossary" / "part.yaml")
    course_file = _course_with_lists(
        tmp_path / "course" / "course.md",
        children=["intro.md"],
        reference=["../shared/Glossary/part.yaml"],
    )

    assert validate_reference_lists(parse_single_file(course_file)) == []


def test_a_distinct_reference_part_outside_the_learning_path_passes(
    tmp_path: Path,
) -> None:
    _part(tmp_path / "glossary" / "part.yaml")
    _course_with_lists(
        tmp_path / "course.md", children=["intro.md"], reference=["glossary/part.yaml"]
    )

    assert _reference_list_errors(tmp_path) == []


def test_validate_lists_a_repeated_reference_part_in_the_report(tmp_path: Path) -> None:
    _part(tmp_path / "glossary" / "part.yaml")
    _course_with_lists(
        tmp_path / "course.md",
        children=["intro.md"],
        reference=["glossary/part.yaml", "glossary/part.yaml"],
    )

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    assert "this part is named twice" in str(exc_info.value)


_DUE_TOPIC = "---\ncontent_type: TOPIC\ntitle: A Topic\n{key}---\n"
_CHILD_FILES = {
    "ACTIVITY": "---\ncontent_type: ACTIVITY\ntitle: An Activity\n---\nBody\n",
    "FORM": "---\ncontent_type: FORM\ntitle: A Form\nstrategy: UNSCORED\n---\n",
    "COURSE_PART": "---\ncontent_type: COURSE_PART\ntitle: Inner\n---\n",
}


def _reference_course(directory: Path, part_path: str = "glossary/part.yaml") -> Path:
    return _course_with_lists(
        directory / "course.md", children=["intro.md"], reference=[part_path]
    )


@pytest.mark.parametrize("child_type", sorted(_CHILD_FILES))
def test_a_reference_part_holding_a_non_topic_child_fails(
    tmp_path: Path, child_type: str
) -> None:
    child_name = "inner/part.yaml" if child_type == "COURSE_PART" else "child.md"
    _part_listing(tmp_path / "glossary" / "part.yaml", [child_name])
    _write_widget_file(tmp_path / "glossary" / child_name, _CHILD_FILES[child_type])
    _reference_course(tmp_path)

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 1
    assert "Invalid reference list" in errors[0]
    assert "reference[0]" in errors[0]
    assert f"the part's child {child_name} is a {child_type}" in errors[0]


@pytest.mark.parametrize(
    "due_key",
    ["due_date: 2026-03-14\n", "due_days_after_registration: 3\n"],
)
def test_a_reference_part_topic_with_a_due_key_fails(
    tmp_path: Path, due_key: str
) -> None:
    _part_listing(tmp_path / "glossary" / "part.yaml", ["topic.md"])
    _write_widget_file(
        tmp_path / "glossary" / "topic.md", _DUE_TOPIC.format(key=due_key)
    )
    _reference_course(tmp_path)

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 1
    assert "Invalid reference list" in errors[0]
    assert "reference[0]" in errors[0]
    assert "the part's topic topic.md sets a due date" in errors[0]


def test_a_reference_part_children_entry_with_a_due_key_fails(tmp_path: Path) -> None:
    _topic(tmp_path / "glossary" / "topic.md")
    _write_widget_file(
        tmp_path / "glossary" / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: A Part\nchildren:\n"
        "  - path: topic.md\n    due_days_after_registration: 3\n---\n",
    )
    _reference_course(tmp_path)

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 1
    assert "reference[0]" in errors[0]
    assert "the part's children: entry topic.md sets a due date" in errors[0]


@pytest.mark.parametrize(
    ("child_name", "child_content", "problem"),
    [
        (
            "child.md",
            _CHILD_FILES["ACTIVITY"],
            "the part's child child.md is a ACTIVITY",
        ),
        (
            "topic.md",
            _DUE_TOPIC.format(key="due_date: 2026-03-14\n"),
            "the part's topic topic.md sets a due date",
        ),
    ],
)
def test_a_reference_part_outside_the_validated_path_is_checked(
    tmp_path: Path, child_name: str, child_content: str, problem: str
) -> None:
    _part_listing(tmp_path / "shared" / "part.yaml", [child_name])
    _write_widget_file(tmp_path / "shared" / child_name, child_content)
    _reference_course(tmp_path / "course_dir", "../shared/part.yaml")

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path / "course_dir")

    assert problem in str(exc_info.value)


def test_a_children_entry_due_key_in_a_part_outside_the_validated_path_fails(
    tmp_path: Path,
) -> None:
    _topic(tmp_path / "shared" / "topic.md")
    _write_widget_file(
        tmp_path / "shared" / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: A Part\nchildren:\n"
        "  - path: topic.md\n    due_date: 2026-03-14\n---\n",
    )
    _reference_course(tmp_path / "course_dir", "../shared/part.yaml")

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path / "course_dir")

    assert "the part's children: entry topic.md sets a due date" in str(exc_info.value)


def test_a_reference_part_children_entry_with_no_due_date_fails_naming_the_key(
    tmp_path: Path,
) -> None:
    _topic(tmp_path / "glossary" / "topic.md")
    _write_widget_file(
        tmp_path / "glossary" / "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: A Part\nchildren:\n"
        "  - path: topic.md\n    no_due_date: true\n---\n",
    )
    _reference_course(tmp_path)

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 1
    assert "the part's children: entry topic.md carries no_due_date" in errors[0]


def test_a_repeated_reference_part_still_has_its_children_checked(
    tmp_path: Path,
) -> None:
    _part_listing(tmp_path / "glossary" / "part.yaml", ["child.md"])
    _write_widget_file(tmp_path / "glossary" / "child.md", _CHILD_FILES["ACTIVITY"])
    _course_with_lists(
        tmp_path / "course.md",
        children=["intro.md"],
        reference=["glossary/part.yaml", "./glossary/part.yaml"],
    )

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 2
    assert "the part's child child.md is a ACTIVITY" in errors[0]
    assert "this part is named twice" in errors[1]


def test_a_missing_child_of_a_reference_part_outside_the_validated_path_is_reported(
    tmp_path: Path,
) -> None:
    _part_listing(tmp_path / "shared" / "part.yaml", ["missing.md"])
    _reference_course(tmp_path / "course_dir", "../shared/part.yaml")

    errors = _reference_list_errors(tmp_path / "course_dir")

    assert len(errors) == 1
    assert "the part's child missing.md is missing or does not parse" in errors[0]


def test_a_part_in_the_reference_directory_that_the_list_does_not_name_fails(
    tmp_path: Path,
) -> None:
    _part(tmp_path / "reference" / "glossary" / "part.yaml")
    _part(tmp_path / "reference" / "regs" / "part.yaml")
    _reference_course(tmp_path, "reference/glossary/part.yaml")

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 1
    assert "Invalid reference list" in errors[0]
    assert "reference/regs/part.yaml" in errors[0]
    assert "not listed under reference:" in errors[0]


def test_a_part_in_the_reference_directory_of_a_course_with_no_list_fails(
    tmp_path: Path,
) -> None:
    _part(tmp_path / "reference" / "regs" / "part.yaml")
    _course(tmp_path / "course.md")

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 1
    assert "reference/regs/part.yaml" in errors[0]


def test_a_file_beside_a_reference_part_that_does_not_parse_is_reported(
    tmp_path: Path,
) -> None:
    _part(tmp_path / "shared" / "part.yaml")
    _write_widget_file(
        tmp_path / "shared" / "broken.md", "---\ncontent_type: [unclosed\n---\n"
    )
    _reference_course(tmp_path / "course_dir", "../shared/part.yaml")

    errors = _reference_list_errors(tmp_path / "course_dir")

    assert len(errors) == 1
    assert "a file beside the part does not parse" in errors[0]


def test_a_topic_in_a_learning_path_part_and_a_reference_part_passes(
    tmp_path: Path,
) -> None:
    _topic(tmp_path / "shared" / "topic.md")
    _part_listing(tmp_path / "learn" / "part.yaml", ["../shared/topic.md"])
    _part_listing(tmp_path / "glossary" / "part.yaml", ["../shared/topic.md"])
    _topic(tmp_path / "intro.md")
    _write_widget_file(
        tmp_path / "course.md",
        "---\ncontent_type: COURSE\ntitle: A Course\n"
        "children:\n  - path: learn/part.yaml\n"
        "reference:\n  - path: glossary/part.yaml\n---\n",
    )

    assert _reference_list_errors(tmp_path) == []


def test_a_reference_part_placed_by_another_course_with_a_due_list_passes(
    tmp_path: Path,
) -> None:
    _topic(tmp_path / "shared" / "topic.md")
    _part_listing(tmp_path / "shared" / "part.yaml", ["topic.md"])
    _write_widget_file(
        tmp_path / "placing" / "course.md",
        "---\ncontent_type: COURSE\ntitle: Placing\nchildren:\n"
        "  - path: ../shared/part.yaml\n    children:\n"
        "      - path: topic.md\n        due_days_after_registration: 5\n---\n",
    )
    _topic(tmp_path / "referencing" / "intro.md")
    _course_with_lists(
        tmp_path / "referencing" / "course.md",
        children=["intro.md"],
        reference=["../shared/part.yaml"],
    )

    assert _reference_list_errors(tmp_path) == []


def test_a_bad_part_listed_by_two_courses_reports_once_per_course(
    tmp_path: Path,
) -> None:
    _part_listing(tmp_path / "shared" / "part.yaml", ["child.md"])
    _write_widget_file(tmp_path / "shared" / "child.md", _CHILD_FILES["ACTIVITY"])
    for name in ("one", "two"):
        _topic(tmp_path / name / "intro.md")
        _course_with_lists(
            tmp_path / name / "course.md",
            children=["intro.md"],
            reference=["../shared/part.yaml"],
        )

    errors = _reference_list_errors(tmp_path)

    assert len(errors) == 2
    assert sum("one/course.md" in e for e in errors) == 1
    assert sum("two/course.md" in e for e in errors) == 1


def test_a_bad_part_named_twice_in_one_course_reports_once(tmp_path: Path) -> None:
    _part_listing(tmp_path / "glossary" / "part.yaml", ["child.md"])
    _write_widget_file(tmp_path / "glossary" / "child.md", _CHILD_FILES["ACTIVITY"])
    _course_with_lists(
        tmp_path / "course.md",
        children=["intro.md"],
        reference=["glossary/part.yaml", "glossary/part.yaml"],
    )

    errors = _reference_list_errors(tmp_path)

    assert len([e for e in errors if "is a ACTIVITY" in e]) == 1


# Cross-file validation of a form's `when` conditions.


def _gated_form(
    directory: Path,
    pages: dict[str, str],
    strategy: str = "UNSCORED",
    quiz_fields: str = "",
) -> Path:
    """A form directory holding form.md and one page file per entry in `pages`."""
    form_dir = directory / "a-form"
    _write_widget_file(
        form_dir / "form.md",
        f"---\ncontent_type: FORM\ntitle: A Form\nstrategy: {strategy}\n"
        f"{quiz_fields}---\n",
    )
    for name, body in pages.items():
        _write_widget_file(form_dir / name, body)
    return form_dir


def _page(title: str, sections: str = "", when: str = "") -> str:
    return f"---\ncontent_type: FORM_PAGE\ntitle: {title}\n{when}---\n{sections}"


_PAYER_QUESTION = """question: Who pays?
slug: employer_pays
type: multiple_choice
options:
  - text: "Yes"
    value: "yes"
  - text: "No"
    value: "no"
"""

_DIET_QUESTION = """question: Dietary needs?
slug: dietary_needs
type: checkboxes
options:
  - text: Vegan
    value: vegan
  - text: Halal
    value: halal
"""

_NAME_QUESTION = "question: Full name?\nslug: full_name\ntype: short_text\n"


def _when(question: str, key: str, literal: str) -> str:
    return f'when:\n  question: {question}\n  {key}: "{literal}"\n'


def _condition_errors(directory: Path) -> list[str]:
    parsed = [
        item
        for file_path in get_all_files(directory)
        if file_path.suffix in {".md", ".yaml", ".yml"}
        for item in parse_single_file(file_path)
    ]
    return validate_form_conditions(parsed)


def test_a_valid_condition_passes(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page(
                "First", f"---\n{_PAYER_QUESTION}---\n{_DIET_QUESTION}"
            ),
            "2. second.yaml": _page(
                "Second",
                f"---\nquestion: Why?\ntype: short_text\n{_when('employer_pays', 'equals', 'yes')}"
                f"---\ncontent: Note\n{_when('dietary_needs', 'includes', 'vegan')}",
                when=_when("employer_pays", "equals", "no"),
            ),
        },
    )

    assert _condition_errors(tmp_path) == []


def test_a_slug_declared_twice_fails_naming_both_files(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page("First", f"---\n{_PAYER_QUESTION}"),
            "2. second.yaml": _page("Second", f"---\n{_PAYER_QUESTION}"),
        },
    )

    (error,) = _condition_errors(tmp_path)

    assert 'slug "employer_pays" is declared twice' in error
    assert "1. first.yaml" in error
    assert "2. second.yaml" in error


def test_an_unknown_slug_fails_listing_the_declared_slugs(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page("First", f"---\n{_PAYER_QUESTION}"),
            "2. second.yaml": _page(
                "Second", when=_when("employer_pay", "equals", "yes")
            ),
        },
    )

    (error,) = _condition_errors(tmp_path)

    assert "2. second.yaml" in error
    assert 'page "Second" → when' in error
    assert 'when.question names "employer_pay"' in error
    assert "Declared slugs: employer_pays." in error


def test_a_source_on_the_same_page_fails(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page(
                "First",
                f"---\n{_PAYER_QUESTION}---\nquestion: Why?\ntype: short_text\n"
                f"{_when('employer_pays', 'equals', 'yes')}",
            ),
        },
    )

    (error,) = _condition_errors(tmp_path)

    assert 'question "Why?" → when' in error
    assert "which is on this page or a later one" in error
    assert "A condition's source has to be on an earlier page." in error


def test_a_source_on_a_later_page_fails(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page(
                "First", when=_when("employer_pays", "equals", "yes")
            ),
            "2. second.yaml": _page("Second", f"---\n{_PAYER_QUESTION}"),
        },
    )

    (error,) = _condition_errors(tmp_path)

    assert "1. first.yaml" in error
    assert "which is on this page or a later one" in error


def test_a_source_that_is_not_a_choice_question_fails(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page("First", f"---\n{_NAME_QUESTION}"),
            "2. second.yaml": _page("Second", when=_when("full_name", "equals", "x")),
        },
    )

    (error,) = _condition_errors(tmp_path)

    assert 'when.question names "full_name", a short_text question.' in error
    assert "multiple_choice, dropdown or checkboxes" in error


def test_equals_on_a_checkboxes_source_fails(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page("First", f"---\n{_DIET_QUESTION}"),
            "2. second.yaml": _page(
                "Second", when=_when("dietary_needs", "equals", "vegan")
            ),
        },
    )

    (error,) = _condition_errors(tmp_path)

    assert 'when.equals cannot test "dietary_needs", a checkboxes question.' in error
    assert "Use includes." in error


def test_includes_on_a_multiple_choice_source_fails(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page("First", f"---\n{_PAYER_QUESTION}"),
            "2. second.yaml": _page(
                "Second", when=_when("employer_pays", "includes", "yes")
            ),
        },
    )

    (error,) = _condition_errors(tmp_path)

    assert (
        'when.includes cannot test "employer_pays", a multiple_choice question.'
        in error
    )
    assert "Use equals." in error


def test_a_literal_that_is_not_an_option_value_fails_listing_the_values(
    tmp_path: Path,
) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page("First", f"---\n{_PAYER_QUESTION}"),
            "2. second.yaml": _page(
                "Second", when=_when("employer_pays", "equals", "yse")
            ),
        },
    )

    (error,) = _condition_errors(tmp_path)

    assert 'when.equals names "yse", which is not a value of "employer_pays".' in error
    assert "Its values: yes, no." in error


def test_a_condition_in_a_quiz_form_fails(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page("First", f"---\n{_PAYER_QUESTION}"),
            "2. second.yaml": _page(
                "Second", when=_when("employer_pays", "equals", "yes")
            ),
        },
        strategy="QUIZ",
        quiz_fields="quiz_show_incorrect: true\nquiz_pass_percentage: 50\n",
    )

    (error,) = _condition_errors(tmp_path)

    assert "2. second.yaml" in error
    assert 'page "Second" → when' in error
    assert "when is not allowed in a QUIZ form." in error


def test_a_content_block_with_a_bad_condition_is_named_by_position(
    tmp_path: Path,
) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page("First", f"---\n{_PAYER_QUESTION}"),
            "2. second.yaml": _page(
                "Second",
                f"---\ncontent: One\n---\ncontent: Two\n{_when('nope', 'equals', 'x')}",
            ),
        },
    )

    (error,) = _condition_errors(tmp_path)

    assert "content block 2 → when" in error


def test_a_form_with_three_faults_reports_three_errors(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page(
                "First", f"---\n{_PAYER_QUESTION}---\n{_NAME_QUESTION}"
            ),
            "2. second.yaml": _page(
                "Second",
                f"---\nquestion: A?\ntype: short_text\n{_when('nope', 'equals', 'x')}"
                f"---\nquestion: B?\ntype: short_text\n{_when('full_name', 'equals', 'x')}",
                when=_when("employer_pays", "equals", "yse"),
            ),
        },
    )

    assert len(_condition_errors(tmp_path)) == 3


def test_page_ten_sorts_before_page_two_so_its_question_is_an_earlier_source(
    tmp_path: Path,
) -> None:
    _gated_form(
        tmp_path,
        {
            "10. later-number.yaml": _page("Ten", f"---\n{_PAYER_QUESTION}"),
            "2. earlier-number.yaml": _page(
                "Two", when=_when("employer_pays", "equals", "yes")
            ),
        },
    )

    assert _condition_errors(tmp_path) == []


def test_page_two_cannot_source_from_page_ten(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "10. later-number.yaml": _page(
                "Ten", when=_when("employer_pays", "equals", "yes")
            ),
            "2. earlier-number.yaml": _page("Two", f"---\n{_PAYER_QUESTION}"),
        },
    )

    (error,) = _condition_errors(tmp_path)

    assert "10. later-number.yaml" in error
    assert "which is on this page or a later one" in error


def test_validate_lists_an_invalid_condition_in_the_report(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page("First", f"---\n{_PAYER_QUESTION}"),
            "2. second.yaml": _page(
                "Second", when=_when("employer_pay", "equals", "yes")
            ),
        },
    )

    with pytest.raises(ValueError, match="Invalid condition"):
        validate(tmp_path)


@pytest.mark.fls_internal
def test_the_shipped_demo_content_has_no_condition_errors() -> None:
    demo_content = Path(__file__).resolve().parents[3] / "demo_content"

    assert _condition_errors(demo_content) == []


def test_validation_header_counts_problems(tmp_path: Path) -> None:
    _topic(tmp_path / "intro.md")
    _write_widget_file(
        tmp_path / "course.md",
        "---\ncontent_type: COURSE\ntitle: A Course\nchildren:\n"
        "  - path: intro.md\n  - path: intro.md\n  - path: intro.md\n---\n",
    )

    with pytest.raises(ValueError, match="Validation failed") as exc_info:
        validate(tmp_path)

    message = str(exc_info.value)
    assert message.count("Name each child once.") == 2
    assert "Validation failed: 2 problems:" in message


def test_validation_header_names_a_single_problem(tmp_path: Path) -> None:
    _topic(tmp_path / "intro.md")
    _write_widget_file(
        tmp_path / "course.md",
        "---\ncontent_type: COURSE\ntitle: A Course\nchildren:\n"
        "  - path: intro.md\n  - path: intro.md\n---\n",
    )

    with pytest.raises(ValueError, match="Validation failed: 1 problem:"):
        validate(tmp_path)


def _quiz(
    directory: Path,
    *,
    name: str = "quiz",
    form_sections: str = "",
    question_sections: str = "",
) -> Path:
    """A quiz form directory holding one question; each argument is a verbatim
    `sections:` line, or "" to omit the key at that level."""
    quiz_dir = directory / name
    _write_widget_file(
        quiz_dir / "form.md",
        "---\ncontent_type: FORM\nstrategy: QUIZ\ntitle: Quiz\n"
        "quiz_show_incorrect: true\nquiz_pass_percentage: 70\n"
        f"{form_sections}\n---\n",
    )
    _write_widget_file(
        quiz_dir / "1. page.yaml",
        "---\ncontent_type: FORM_PAGE\ntitle: Page\n---\n"
        f"question: What is a part?\ntype: short_text\n{question_sections}\n",
    )
    return quiz_dir


def _topic_file(path: Path) -> Path:
    return _write_widget_file(path, "---\ncontent_type: TOPIC\ntitle: A Topic\n---\n")


def _section_errors(directory: Path, *, loaded_root: Path | None = None) -> list[str]:
    parsed = [
        item
        for file_path in get_all_files(directory)
        if file_path.suffix in (".md", ".yaml", ".yml")
        for item in parse_single_file(file_path)
    ]
    return validate_question_sections(parsed, loaded_root=loaded_root)


def test_a_question_naming_a_missing_file_fails_naming_file_question_and_paths(
    tmp_path: Path,
):
    _quiz(tmp_path, question_sections="sections: [../nowhere.md]")

    errors = _section_errors(tmp_path)

    assert len(errors) == 1
    assert "1. page.yaml" in errors[0]
    assert 'question "What is a part?"' in errors[0]
    assert "sections[0]" in errors[0]
    assert "'../nowhere.md'" in errors[0]
    assert f"Resolved to: {tmp_path / 'nowhere.md'}" in errors[0]
    assert "no file at this path" in errors[0]


def _other_form(path: Path) -> Path:
    return _quiz(path.parent.parent, name=path.parent.name) / "form.md"


@pytest.mark.parametrize(
    ("filename", "make_target"),
    [
        ("course.md", _course),
        ("activity.md", _activity),
        ("other/form.md", _other_form),
    ],
)
def test_a_question_naming_a_non_section_file_fails_naming_its_type(
    tmp_path: Path, filename: str, make_target
):
    make_target(tmp_path / filename)
    _quiz(tmp_path, question_sections=f"sections: [../{filename}]")

    errors = [e for e in _section_errors(tmp_path) if "Resolved to" in e]

    assert len(errors) == 1
    assert "its content_type is" in errors[0]
    assert "not TOPIC or COURSE_PART" in errors[0]


def test_a_path_listed_twice_in_one_list_fails_at_the_second_entry(tmp_path: Path):
    _topic_file(tmp_path / "topic.md")
    _quiz(tmp_path, question_sections="sections: [../topic.md, ../topic.md]")

    errors = _section_errors(tmp_path)

    assert len(errors) == 1
    assert "sections[1]" in errors[0]
    assert "named twice" in errors[0]


def test_a_form_default_error_is_reported_against_the_form_file(tmp_path: Path):
    _quiz(tmp_path, form_sections="sections: [../nowhere.md]")

    errors = _section_errors(tmp_path)

    assert len(errors) == 1
    assert "form.md" in errors[0]
    assert "question" not in errors[0]
    assert "sections[0]" in errors[0]


def test_a_question_override_error_is_reported_against_the_question(tmp_path: Path):
    _topic_file(tmp_path / "topic.md")
    _quiz(
        tmp_path,
        form_sections="sections: [../topic.md]",
        question_sections="sections: [../nowhere.md]",
    )

    errors = _section_errors(tmp_path)

    assert len(errors) == 1
    assert "1. page.yaml" in errors[0]
    assert 'question "What is a part?"' in errors[0]


def test_two_bad_paths_are_both_reported(tmp_path: Path):
    _quiz(tmp_path, question_sections="sections: [../one.md, ../two.md]")

    errors = _section_errors(tmp_path)

    assert len(errors) == 2


def test_valid_part_and_topic_targets_pass(tmp_path: Path):
    _topic_file(tmp_path / "topic.md")
    _part(tmp_path / "part.yaml")
    _quiz(tmp_path, question_sections="sections: [../topic.md, ../part.yaml]")

    assert _section_errors(tmp_path) == []


def test_a_target_outside_the_validated_path_passes_validate(tmp_path: Path):
    _topic_file(tmp_path / "topic.md")
    quiz_dir = _quiz(tmp_path, question_sections="sections: [../topic.md]")

    validate(quiz_dir)


def test_a_wrongly_typed_target_outside_the_validated_path_fails_validate(
    tmp_path: Path,
):
    _course(tmp_path / "course.md")
    quiz_dir = _quiz(tmp_path, question_sections="sections: [../course.md]")

    with pytest.raises(ValueError, match="its content_type is COURSE"):
        validate(quiz_dir)


def test_a_target_outside_the_loaded_directory_fails_without_read_outside(
    tmp_path: Path,
):
    _topic_file(tmp_path / "topic.md")
    quiz_dir = _quiz(tmp_path, question_sections="sections: [../topic.md]")

    errors = _section_errors(quiz_dir, loaded_root=quiz_dir)

    assert len(errors) == 1
    assert "outside the directory" in errors[0]


@pytest.mark.parametrize("loaded", [False, True])
def test_a_target_that_is_not_a_content_file_fails_in_both_modes(
    tmp_path: Path, loaded: bool
) -> None:
    (tmp_path / "diagram.png").write_bytes(b"not really a png")
    _quiz(tmp_path, question_sections="sections: [../diagram.png]")

    errors = _section_errors(tmp_path, loaded_root=tmp_path if loaded else None)

    assert len(errors) == 1
    assert "not a part or topic file" in errors[0]
    assert "outside the directory" not in errors[0]


def test_a_target_that_does_not_parse_outside_the_validated_path_fails(
    tmp_path: Path,
) -> None:
    _write_widget_file(tmp_path / "broken.md", "---\ncontent_type: TOPIC\n---\n")
    quiz_dir = _quiz(tmp_path, question_sections="sections: [../broken.md]")

    errors = _section_errors(quiz_dir)

    assert len(errors) == 1
    assert "not a part or topic file" in errors[0]


@pytest.mark.parametrize("loaded", [False, True])
def test_a_target_the_loader_skips_fails_in_both_modes(
    tmp_path: Path, loaded: bool
) -> None:
    _topic_file(tmp_path / "_drafts" / "topic.md")
    _quiz(tmp_path, question_sections="sections: [../_drafts/topic.md]")

    errors = _section_errors(tmp_path, loaded_root=tmp_path if loaded else None)

    assert len(errors) == 1
    assert "content_save skips this file" in errors[0]
    assert "outside the directory" not in errors[0]


# Cross-file validation of a form's `group` and `locked` settings.

_QUIZ_FIELDS = "quiz_show_incorrect: true\nquiz_pass_percentage: 50\n"


def _quiz_question(
    text: str, group: str | None = None, locked_option: bool = False
) -> str:
    group_line = f"group: {group}\n" if group else ""
    locked_line = "    locked: true\n" if locked_option else ""
    return (
        f"---\nquestion: {text}\ntype: multiple_choice\n{group_line}"
        f'options:\n  - text: "Yes"\n    value: "yes"\n    correct: true\n'
        f'{locked_line}  - text: "No"\n    value: "no"\n'
    )


def _quiz_content(text: str, group: str | None = None) -> str:
    group_line = f"group: {group}\n" if group else ""
    return f"---\ncontent: {text}\n{group_line}"


def _quiz_with_pages(
    directory: Path, pages: list[str], quiz_fields: str = _QUIZ_FIELDS
) -> None:
    _gated_form(
        directory,
        {
            f"{i}. page.yaml": _page(f"Page {i}", body)
            for i, body in enumerate(pages, 1)
        },
        strategy="QUIZ",
        quiz_fields=quiz_fields,
    )


def _shuffle_errors(directory: Path) -> list[str]:
    parsed = [
        item
        for file_path in get_all_files(directory)
        if file_path.suffix in {".md", ".yaml", ".yml"}
        for item in parse_single_file(file_path)
    ]
    return validate_form_shuffle(parsed)


def test_group_on_a_non_quiz_form_fails_naming_the_strategy(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page(
                "First", "---\nquestion: Name?\ntype: short_text\ngroup: a\n"
            )
        },
    )

    (error,) = _shuffle_errors(tmp_path)

    assert "Invalid shuffle setting" in error
    assert "group is only allowed on QUIZ forms (this form is UNSCORED)." in error
    assert "Remove group, or change the form's strategy to QUIZ." in error


def test_locked_option_on_a_non_quiz_form_fails(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. first.yaml": _page(
                "First",
                "---\nquestion: Pick\ntype: multiple_choice\noptions:\n"
                '  - text: "Yes"\n    value: "yes"\n    locked: true\n',
            )
        },
    )

    (error,) = _shuffle_errors(tmp_path)

    assert (
        'option "Yes" is locked, but options only shuffle on QUIZ forms '
        "(this form is UNSCORED)." in error
    )
    assert "Remove locked." in error
    assert "shuffle_options: true" not in error


def test_locked_option_with_shuffle_options_off_fails_naming_the_fix(
    tmp_path: Path,
) -> None:
    _quiz_with_pages(tmp_path, [_quiz_question("Q1", locked_option=True)])

    (error,) = _shuffle_errors(tmp_path)

    assert 'option "Yes" is locked, but shuffle_options is off for this form' in error
    assert "Set shuffle_options: true in the form front matter" in error


def test_locked_option_with_shuffle_options_on_passes(tmp_path: Path) -> None:
    _quiz_with_pages(
        tmp_path,
        [_quiz_question("Q1", locked_option=True)],
        quiz_fields=_QUIZ_FIELDS + "shuffle_options: true\n",
    )

    assert _shuffle_errors(tmp_path) == []


def test_group_on_two_pages_fails_naming_both_page_titles(tmp_path: Path) -> None:
    _quiz_with_pages(tmp_path, [_quiz_question("Q1", "a"), _quiz_question("Q2", "a")])

    (error,) = _shuffle_errors(tmp_path)

    assert 'group "a" is used on page "Page 1" and page "Page 2".' in error
    assert "A group stays on one page." in error


def test_group_on_three_pages_gives_one_error_per_later_page(tmp_path: Path) -> None:
    _quiz_with_pages(tmp_path, [_quiz_question(f"Q{i}", "a") for i in range(3)])

    errors = _shuffle_errors(tmp_path)

    assert len(errors) == 2


def test_split_group_fails_naming_the_child_between_its_members(
    tmp_path: Path,
) -> None:
    _quiz_with_pages(
        tmp_path,
        [_quiz_question("Q1", "a") + _quiz_question("Q2") + _quiz_question("Q3", "a")],
    )

    (error,) = _shuffle_errors(tmp_path)

    assert 'group "a" is split: question "Q2" sits between its members.' in error
    assert 'give question "Q2" the same group' in error


def test_split_group_reports_once_however_many_runs_follow(tmp_path: Path) -> None:
    _quiz_with_pages(
        tmp_path,
        [
            _quiz_question("Q1", "a")
            + _quiz_question("Q2")
            + _quiz_question("Q3", "a")
            + _quiz_question("Q4")
            + _quiz_question("Q5", "a")
        ],
    )

    errors = _shuffle_errors(tmp_path)

    assert len(errors) == 1


def test_several_errors_in_one_form_are_all_reported(tmp_path: Path) -> None:
    _quiz_with_pages(
        tmp_path,
        [
            _quiz_question("Q1", "a", locked_option=True)
            + _quiz_question("Q2")
            + _quiz_question("Q3", "a"),
            _quiz_question("Q4", "a"),
        ],
    )

    errors = _shuffle_errors(tmp_path)

    assert len(errors) == 3


def test_one_member_group_passes(tmp_path: Path) -> None:
    _quiz_with_pages(tmp_path, [_quiz_question("Q1", "a") + _quiz_question("Q2")])

    assert _shuffle_errors(tmp_path) == []


def test_group_with_shuffle_questions_off_passes(tmp_path: Path) -> None:
    _quiz_with_pages(tmp_path, [_quiz_question("Q1", "a") + _quiz_question("Q2", "a")])

    assert _shuffle_errors(tmp_path) == []


def test_group_with_no_content_block_passes(tmp_path: Path) -> None:
    _quiz_with_pages(
        tmp_path,
        [_quiz_question("Q1", "a") + _quiz_question("Q2", "a") + _quiz_question("Q3")],
        quiz_fields=_QUIZ_FIELDS + "shuffle_questions: true\n",
    )

    assert _shuffle_errors(tmp_path) == []


def test_group_starting_with_a_question_passes(tmp_path: Path) -> None:
    _quiz_with_pages(
        tmp_path,
        [_quiz_question("Q1", "a") + _quiz_content("Note", "a")],
        quiz_fields=_QUIZ_FIELDS + "shuffle_questions: true\n",
    )

    assert _shuffle_errors(tmp_path) == []


def test_validate_lists_a_shuffle_error_in_the_report(tmp_path: Path) -> None:
    _quiz_with_pages(tmp_path, [_quiz_question("Q1", locked_option=True)])

    with pytest.raises(ValueError, match="Invalid shuffle setting"):
        validate(tmp_path)


def _ignore_file(root: Path, text: str) -> None:
    (root / ".fls-content.yaml").write_text(text)


def test_read_ignore_list_without_a_config_file_is_empty(tmp_path: Path) -> None:
    assert read_ignore_list(tmp_path) == frozenset()


def test_read_ignore_list_without_an_ignore_key_is_empty(tmp_path: Path) -> None:
    _ignore_file(tmp_path, "other: 1\n")

    assert read_ignore_list(tmp_path) == frozenset()


def test_read_ignore_list_returns_file_and_folder_entries_as_absolute_paths(
    tmp_path: Path,
) -> None:
    _ignore_file(tmp_path, "ignore:\n  - drafts/old.md\n  - docs\n")

    ignored = read_ignore_list(tmp_path)

    assert ignored == {
        content_key(tmp_path / "drafts" / "old.md"),
        content_key(tmp_path / "docs"),
    }


def test_read_ignore_list_strips_a_leading_dot_slash_and_trailing_slash(
    tmp_path: Path,
) -> None:
    _ignore_file(tmp_path, "ignore:\n  - ./docs/\n")

    assert read_ignore_list(tmp_path) == {content_key(tmp_path / "docs")}


@pytest.mark.parametrize(
    "entry",
    [
        "/etc/passwd",
        "../outside",
        "docs/../x",
        "*.md",
        "docs?",
        "[ab]",
        "''",
        "./",
        ".",
    ],
)
def test_read_ignore_list_rejects_a_malformed_entry(tmp_path: Path, entry: str) -> None:
    _ignore_file(tmp_path, f"ignore:\n  - {entry}\n")

    with pytest.raises(ValueError, match=r"\.fls-content\.yaml"):
        read_ignore_list(tmp_path)


def test_read_ignore_list_error_names_the_bad_entry(tmp_path: Path) -> None:
    _ignore_file(tmp_path, "ignore:\n  - docs\n  - ../outside\n")

    with pytest.raises(ValueError, match=r"\.\./outside"):
        read_ignore_list(tmp_path)


def test_read_ignore_list_rejects_an_ignore_key_that_is_not_a_list(
    tmp_path: Path,
) -> None:
    _ignore_file(tmp_path, "ignore: docs\n")

    with pytest.raises(ValueError, match="list of strings"):
        read_ignore_list(tmp_path)


def test_read_ignore_list_rejects_a_python_object_tag(tmp_path: Path) -> None:
    _ignore_file(tmp_path, "ignore: !!python/object/apply:os.getcwd []\n")

    with pytest.raises(ValueError, match=r"\.fls-content\.yaml"):
        read_ignore_list(tmp_path)


def test_ignoring_a_folder_does_not_ignore_a_folder_sharing_its_prefix(
    tmp_path: Path,
) -> None:
    ignore = frozenset({content_key(tmp_path / "docs")})

    assert is_ignored(tmp_path / "docs-old" / "a.md", ignore) is False


def test_ignoring_a_folder_ignores_files_below_it(tmp_path: Path) -> None:
    ignore = frozenset({content_key(tmp_path / "docs")})

    assert is_ignored(tmp_path / "docs" / "deep" / "a.md", ignore) is True


def test_an_ignored_file_and_an_ignored_folder_are_absent_from_get_all_files(
    tmp_path: Path,
) -> None:
    _topic(tmp_path / "keep.md")
    _topic(tmp_path / "drafts.md")
    _topic(tmp_path / "docs" / "inner.md")
    ignore = frozenset(
        {content_key(tmp_path / "drafts.md"), content_key(tmp_path / "docs")}
    )

    found = get_all_files(tmp_path, ignore=ignore)

    assert found == [tmp_path / "keep.md"]


def test_an_ignored_file_given_directly_is_absent_from_get_all_files(
    tmp_path: Path,
) -> None:
    _topic(tmp_path / "drafts" / "a.md")
    ignore = frozenset({content_key(tmp_path / "drafts")})

    found = get_all_files(tmp_path / "drafts" / "a.md", ignore=ignore)

    assert found == []


def test_an_ignored_child_is_left_out_of_auto_discovery(tmp_path: Path) -> None:
    _course(tmp_path / "course.md")
    _topic(tmp_path / "keep.md")
    _topic(tmp_path / "drafts.md")
    _topic(tmp_path / "folder" / "content.md")
    ignore = frozenset(
        {content_key(tmp_path / "drafts.md"), content_key(tmp_path / "folder")}
    )

    found = auto_discovered_children(tmp_path / "course.md", ignore=ignore)

    assert found == [content_key(tmp_path / "keep.md")]


def test_an_explicit_children_entry_naming_an_ignored_path_fails(
    tmp_path: Path,
) -> None:
    _topic(tmp_path / "drafts.md")
    _write_widget_file(
        tmp_path / "course.md",
        "---\ncontent_type: COURSE\ntitle: A Course\nchildren:\n"
        "  - path: drafts.md\n---\n",
    )
    ignore = frozenset({content_key(tmp_path / "drafts.md")})
    parsed = parse_single_file(tmp_path / "course.md")

    errors = validate_children_lists(parsed, ignore=ignore)

    assert len(errors) == 1
    assert "Invalid children list" in errors[0]
    assert IGNORED_PROBLEM in errors[0]
    assert "children[0]" in errors[0]


def test_a_sections_target_naming_an_ignored_path_fails_with_the_ignore_message(
    tmp_path: Path,
) -> None:
    _topic_file(tmp_path / "topic.md")
    _quiz(tmp_path, question_sections="sections: [../topic.md]")
    ignore = frozenset({content_key(tmp_path / "topic.md")})
    parsed = [
        item
        for file_path in get_all_files(tmp_path, ignore=ignore)
        if file_path.suffix in (".md", ".yaml", ".yml")
        for item in parse_single_file(file_path)
    ]

    errors = validate_question_sections(parsed, ignore=ignore)

    assert len(errors) == 1
    assert IGNORED_PROBLEM in errors[0]
    assert "starts with _ or ." not in errors[0]


def test_an_image_reference_to_an_ignored_file_fails_as_a_missing_file(
    tmp_path: Path,
) -> None:
    _write(tmp_path / "images" / "cover.png", "png")
    _article(tmp_path / "post.md", image="images/cover.png")
    ignore = frozenset({content_key(tmp_path / "images" / "cover.png")})

    with pytest.raises(ValueError, match="Field: image"):
        validate(tmp_path, ignore=ignore)


def _parsed(directory: Path) -> list:
    return [
        item
        for file_path in get_all_files(directory)
        if file_path.suffix in {".md", ".yaml", ".yml"}
        for item in parse_single_file(file_path)
    ]


_PAGELESS_QUESTION = "---\ncontent_type: FORM_QUESTION\n" + _NAME_QUESTION


def test_form_sections_in_a_form_page_file_are_placed(tmp_path: Path) -> None:
    form_dir = _gated_form(
        tmp_path, {"1. page.yaml": _page("Page", f"---\n{_NAME_QUESTION}")}
    )

    assert validate_form_section_placement(_parsed(form_dir)) == []


def test_a_page_file_with_no_form_page_section_is_an_error(tmp_path: Path) -> None:
    form_dir = _gated_form(tmp_path, {"1. page.yaml": _PAGELESS_QUESTION})

    errors = validate_form_section_placement(_parsed(form_dir))

    assert len(errors) == 1
    assert "1. page.yaml" in errors[0]
    assert 'question "Full name?"' in errors[0]
    assert "no FORM_PAGE section" in errors[0]


def test_a_form_page_outside_a_form_folder_is_an_error(tmp_path: Path) -> None:
    _write_widget_file(tmp_path / "loose" / "1. page.yaml", _page("Loose"))

    errors = validate_form_section_placement(_parsed(tmp_path / "loose"))

    assert len(errors) == 1
    assert 'page "Loose"' in errors[0]
    assert "no FORM" in errors[0]


def test_the_form_folder_check_can_be_skipped_for_a_single_file_run(
    tmp_path: Path,
) -> None:
    _write_widget_file(tmp_path / "loose" / "1. page.yaml", _page("Loose"))

    errors = validate_form_section_placement(
        _parsed(tmp_path / "loose"), check_form_folder=False
    )

    assert errors == []


def test_validating_one_page_file_of_a_form_does_not_flag_its_folder(
    tmp_path: Path,
) -> None:
    form_dir = _gated_form(
        tmp_path, {"1. page.yaml": _page("Page", f"---\n{_NAME_QUESTION}")}
    )

    validate(form_dir / "1. page.yaml")


# Cross-file validation of a drawing page's `draw`.


def _draw_errors(directory: Path) -> list[str]:
    return validate_form_draw(_parsed(directory))


def _drawing_page(draw: int, sections: str, title: str = "Page 1") -> str:
    return _page(title, sections, when=f"draw: {draw}\n")


def _quiz_form_with_drawing_page(directory: Path, draw: int, sections: str) -> None:
    _gated_form(
        directory,
        {"1. page.yaml": _drawing_page(draw, sections)},
        strategy="QUIZ",
        quiz_fields=_QUIZ_FIELDS,
    )


@pytest.mark.parametrize("strategy", ["CATEGORY_VALUE_SUM", "UNSCORED"])
def test_draw_on_a_non_quiz_form_fails_naming_the_strategy(
    tmp_path: Path, strategy: str
) -> None:
    _gated_form(
        tmp_path,
        {"1. page.yaml": _drawing_page(1, "---\nquestion: Name?\ntype: short_text\n")},
        strategy=strategy,
    )

    (error,) = _draw_errors(tmp_path)

    assert "Invalid draw" in error
    assert f"draw is only allowed on QUIZ forms (this form is {strategy})." in error
    assert "Remove draw, or change the form's strategy to QUIZ." in error
    assert 'page "Page 1" → draw' in error


def test_draw_above_the_unit_count_fails_naming_both_numbers(tmp_path: Path) -> None:
    _quiz_form_with_drawing_page(
        tmp_path, 3, _quiz_question("Q1") + _quiz_question("Q2")
    )

    (error,) = _draw_errors(tmp_path)

    assert "draw is 3, but this page has 2 questions or groups to draw from." in error
    assert "Lower draw to 2 or less, or add questions to the page." in error
    assert 'page "Page 1" → draw' in error


def test_a_loose_content_block_on_a_drawing_page_fails(tmp_path: Path) -> None:
    _quiz_form_with_drawing_page(
        tmp_path, 1, _quiz_content("Intro") + _quiz_question("Q1")
    )

    (error,) = _draw_errors(tmp_path)

    assert "content block 1 has no question to travel with on a drawing page." in error
    assert "Put it in a group with the questions it introduces." in error
    assert "content block 1 → group" in error


def test_a_group_of_content_only_on_a_drawing_page_fails(tmp_path: Path) -> None:
    _quiz_form_with_drawing_page(
        tmp_path,
        1,
        _quiz_content("Intro", "a") + _quiz_question("Q1") + _quiz_question("Q2"),
    )

    (error,) = _draw_errors(tmp_path)

    assert "content block 1 has no question to travel with" in error


def test_a_group_beside_a_single_question_fails_naming_both_sizes(
    tmp_path: Path,
) -> None:
    _quiz_form_with_drawing_page(
        tmp_path,
        1,
        _quiz_question("Q1", "a") + _quiz_question("Q2", "a") + _quiz_question("Q3"),
    )

    (error,) = _draw_errors(tmp_path)

    assert (
        "questions and groups on a drawing page must each hold the same number of "
        'questions; question "Q1" holds 2 and question "Q3" holds 1.'
    ) in error
    assert (
        "Split the page so each page's questions or groups are the same size." in error
    )
    assert 'page "Page 1" → draw' in error


@pytest.mark.parametrize(
    ("draw", "sections"),
    [
        (2, _quiz_question("Q1") + _quiz_question("Q2") + _quiz_question("Q3")),
        (
            2,
            _quiz_content("Intro A", "a")
            + _quiz_question("Q1", "a")
            + _quiz_content("Intro B", "b")
            + _quiz_question("Q2", "b"),
        ),
        (3, _quiz_question("Q1") + _quiz_question("Q2") + _quiz_question("Q3")),
    ],
    ids=["single questions", "groups with content blocks", "draw equals unit count"],
)
def test_a_well_formed_drawing_page_passes(
    tmp_path: Path, draw: int, sections: str
) -> None:
    _quiz_form_with_drawing_page(tmp_path, draw, sections)

    assert _draw_errors(tmp_path) == []


def test_a_mixed_size_and_a_loose_content_block_are_reported_in_one_run(
    tmp_path: Path,
) -> None:
    _quiz_form_with_drawing_page(
        tmp_path,
        1,
        _quiz_content("Intro")
        + _quiz_question("Q1", "a")
        + _quiz_question("Q2", "a")
        + _quiz_question("Q3"),
    )

    errors = _draw_errors(tmp_path)

    assert len(errors) == 2
    assert any("has no question to travel with" in e for e in errors)
    assert any("must each hold the same number of questions" in e for e in errors)


def test_errors_on_two_pages_of_one_form_are_both_reported(tmp_path: Path) -> None:
    _gated_form(
        tmp_path,
        {
            "1. page.yaml": _drawing_page(5, _quiz_question("Q1"), "Page 1"),
            "2. page.yaml": _drawing_page(5, _quiz_question("Q2"), "Page 2"),
        },
        strategy="QUIZ",
        quiz_fields=_QUIZ_FIELDS,
    )

    errors = _draw_errors(tmp_path)

    assert len(errors) == 2
    assert 'page "Page 1" → draw' in errors[0]
    assert 'page "Page 2" → draw' in errors[1]


def test_a_split_group_on_a_drawing_page_reports_only_the_shuffle_error(
    tmp_path: Path,
) -> None:
    _quiz_form_with_drawing_page(
        tmp_path,
        5,
        _quiz_question("Q1", "a") + _quiz_question("Q2") + _quiz_question("Q3", "a"),
    )

    assert _draw_errors(tmp_path) == []
    assert len(_shuffle_errors(tmp_path)) == 1


def test_a_group_on_two_pages_skips_the_draw_check_of_the_later_page(
    tmp_path: Path,
) -> None:
    _gated_form(
        tmp_path,
        {
            "1. page.yaml": _page("Page 1", _quiz_question("Q1", "a")),
            "2. page.yaml": _drawing_page(5, _quiz_question("Q2", "a"), "Page 2"),
        },
        strategy="QUIZ",
        quiz_fields=_QUIZ_FIELDS,
    )

    assert _draw_errors(tmp_path) == []


def test_a_drawing_quiz_page_with_when_fails_with_the_condition_message(
    tmp_path: Path,
) -> None:
    _gated_form(
        tmp_path,
        {
            "1. page.yaml": _page("Page 1", _quiz_question("Q1")),
            "2. page.yaml": _page(
                "Page 2",
                _quiz_question("Q2"),
                when="draw: 1\n" + _when("q1", "equals", "yes"),
            ),
        },
        strategy="QUIZ",
        quiz_fields=_QUIZ_FIELDS,
    )

    errors = validate_form_conditions(_parsed(tmp_path))

    assert errors
    assert all("Invalid condition" in e for e in errors)


def test_validate_lists_a_draw_error_in_the_report(tmp_path: Path) -> None:
    _quiz_form_with_drawing_page(tmp_path, 3, _quiz_question("Q1"))

    with pytest.raises(ValueError, match="Invalid draw"):
        validate(tmp_path)


_TOPIC_FILE = "---\ncontent_type: TOPIC\ntitle: A Topic\n---\n"


def _explained_question(
    *,
    question_type: str = "multiple_choice",
    correct: bool = True,
    sections: str = "sections: [../topic.md]\n",
    explanation: str = "",
) -> str:
    correct_line = "    correct: true\n" if correct else ""
    explanation_line = f"explanation: {explanation}\n" if explanation else ""
    return (
        f"---\nquestion: Pick one\ntype: {question_type}\n{sections}"
        f"{explanation_line}"
        f'options:\n  - text: "Yes"\n    value: "yes"\n{correct_line}'
        f'  - text: "No"\n    value: "no"\n'
    )


def _warnings_for(directory: Path, question: str) -> list[str]:
    _write_widget_file(directory / "topic.md", _TOPIC_FILE)
    _quiz_with_pages(directory, [question])
    parsed = [
        item
        for file_path in get_all_files(directory)
        if file_path.suffix in {".md", ".yaml", ".yml"}
        for item in parse_single_file(file_path)
    ]
    return explanation_warnings(parsed)


def test_a_scored_choice_question_with_sections_and_no_explanation_warns(
    tmp_path: Path,
) -> None:
    (warning,) = _warnings_for(tmp_path, _explained_question())

    assert 'question "Pick one"' in warning
    assert "no explanation" in warning


@pytest.mark.parametrize(
    "question",
    [
        _explained_question(explanation="Because yes."),
        _explained_question(sections=""),
        _explained_question(correct=False),
        _explained_question(question_type="short_text"),
    ],
    ids=["explained", "no-sections", "no-correct-option", "free-text"],
)
def test_other_questions_draw_no_explanation_warning(
    tmp_path: Path, question: str
) -> None:
    assert _warnings_for(tmp_path, question) == []


@pytest.mark.dev_tooling
def test_validate_does_not_raise_when_the_only_finding_is_a_warning(
    tmp_path: Path,
) -> None:
    _write_widget_file(tmp_path / "topic.md", _TOPIC_FILE)
    _quiz_with_pages(tmp_path, [_explained_question()])

    validate(tmp_path)


def _ruled_form(
    directory: Path,
    name: str = "quiz",
    *,
    timeout: int | None = None,
    extra: str = "",
) -> None:
    """A quiz form directory with `disturbance: auto_mark` and an optional timeout."""
    timeout_line = (
        f"presence_timeout_seconds: {timeout}\n" if timeout is not None else ""
    )
    _write_widget_file(
        directory / name / "form.md",
        "---\ncontent_type: FORM\ntitle: Quiz\nstrategy: QUIZ\n"
        "quiz_show_incorrect: true\nquiz_pass_percentage: 70\n"
        f"disturbance: auto_mark\n{timeout_line}{extra}---\n",
    )


def _timed_part(
    directory: Path,
    name: str = "part",
    *,
    timeout: int | None = 600,
    children: list[str] | None = None,
) -> None:
    timeout_line = (
        f"presence_timeout_seconds: {timeout}\n" if timeout is not None else ""
    )
    listing = (
        "children:\n" + "".join(f"  - path: {c}\n" for c in children)
        if children
        else ""
    )
    _write_widget_file(
        directory / name / "part.yaml",
        f"---\ncontent_type: COURSE_PART\ntitle: A Part\n{timeout_line}{listing}---\n",
    )


def _parse_all(directory: Path) -> list:
    return [
        item
        for file_path in get_all_files(directory)
        if file_path.suffix in {".md", ".yaml", ".yml"}
        for item in parse_single_file(file_path)
    ]


def _disturbance_errors(directory: Path) -> list[str]:
    return validate_disturbance_placements(_parse_all(directory))


def test_a_ruled_quiz_in_a_part_with_no_timeout_errors(tmp_path: Path) -> None:
    _course(tmp_path / "course.md")
    _timed_part(tmp_path, timeout=None)
    _ruled_form(tmp_path / "part")

    (error,) = _disturbance_errors(tmp_path)

    assert "disturbance is auto_mark" in error
    assert "part.yaml" in error


def test_a_timeout_on_the_form_passes(tmp_path: Path) -> None:
    _course(tmp_path / "course.md")
    _timed_part(tmp_path, timeout=None)
    _ruled_form(tmp_path / "part", timeout=300)

    assert _disturbance_errors(tmp_path) == []


def test_a_timeout_on_the_part_passes(tmp_path: Path) -> None:
    _course(tmp_path / "course.md")
    _timed_part(tmp_path, timeout=600)
    _ruled_form(tmp_path / "part")

    assert _disturbance_errors(tmp_path) == []


def test_a_form_timeout_of_zero_under_a_timed_part_errors(tmp_path: Path) -> None:
    _course(tmp_path / "course.md")
    _timed_part(tmp_path, timeout=600)
    _ruled_form(tmp_path / "part", timeout=0)

    assert len(_disturbance_errors(tmp_path)) == 1


def test_a_form_placed_in_two_parts_errors_for_the_untimed_part_only(
    tmp_path: Path,
) -> None:
    _ruled_form(tmp_path, "shared")
    _course(tmp_path / "course" / "course.md")
    _timed_part(tmp_path, "timed", timeout=600, children=["../shared/form.md"])
    _timed_part(tmp_path, "untimed", timeout=None, children=["../shared/form.md"])
    _write_widget_file(
        tmp_path / "course" / "course.md",
        "---\ncontent_type: COURSE\ntitle: A Course\nchildren:\n"
        "  - path: ../timed/part.yaml\n  - path: ../untimed/part.yaml\n---\n",
    )

    (error,) = _disturbance_errors(tmp_path)

    assert "untimed" in error


def test_a_form_directly_under_a_course_with_no_timeout_names_the_course(
    tmp_path: Path,
) -> None:
    _course(tmp_path / "course.md")
    _ruled_form(tmp_path)

    (error,) = _disturbance_errors(tmp_path)

    assert "course.md" in error


def test_a_form_in_a_parts_nested_children_list_resolves_to_that_part(
    tmp_path: Path,
) -> None:
    _ruled_form(tmp_path / "part")
    _timed_part(tmp_path, timeout=None, children=["quiz/form.md"])
    _course_placing_part(tmp_path / "course.md", "part/part.yaml", ["quiz/form.md"])

    (error,) = _disturbance_errors(tmp_path)

    assert "part.yaml" in error


def test_a_ruled_form_with_no_placement_is_checked_on_its_own_value(
    tmp_path: Path,
) -> None:
    _ruled_form(tmp_path, timeout=None)

    (error,) = _disturbance_errors(tmp_path)

    assert "quiz/form.md" in error


def test_a_ruled_form_with_no_placement_and_a_timeout_passes(tmp_path: Path) -> None:
    _ruled_form(tmp_path, timeout=300)

    assert _disturbance_errors(tmp_path) == []


@pytest.mark.parametrize(
    ("fields", "warns"),
    [
        ("disturbance: none\nsubmit_on_exit: true\n", True),
        ("submit_on_exit: true\n", False),
        ("disturbance: none\n", False),
    ],
    ids=["explicit-none", "implicit-default", "no-submit-on-exit"],
)
def test_disturbance_none_warns_only_beside_submit_on_exit(
    tmp_path: Path, fields: str, warns: bool
) -> None:
    _write_widget_file(
        tmp_path / "quiz" / "form.md",
        "---\ncontent_type: FORM\ntitle: Quiz\nstrategy: QUIZ\n"
        f"quiz_show_incorrect: true\nquiz_pass_percentage: 70\n{fields}---\n",
    )

    assert bool(disturbance_warnings(_parse_all(tmp_path))) is warns


def test_the_disturbance_none_warning_says_submit_on_exit_still_applies(
    tmp_path: Path,
) -> None:
    _write_widget_file(
        tmp_path / "quiz" / "form.md",
        "---\ncontent_type: FORM\ntitle: Quiz\nstrategy: QUIZ\n"
        "quiz_show_incorrect: true\nquiz_pass_percentage: 70\n"
        "disturbance: none\nsubmit_on_exit: true\n---\n",
    )

    (warning,) = disturbance_warnings(_parse_all(tmp_path))

    assert warning.endswith(
        "submit_on_exit is deprecated on quizzes and still ends the sitting as "
        "auto_mark; remove it, or set disturbance to auto_fail or auto_mark"
    )
