"""Tests for the content_save command: loading content files into the database."""

from __future__ import annotations

import io
import re
import shutil
import tempfile
import threading
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import cast
from unittest.mock import Mock

import pytest
import time_machine
import yaml
from botocore.exceptions import EndpointConnectionError
from dulwich import porcelain
from PIL import Image

from django.contrib.contenttypes.models import ContentType as DjangoContentType
from django.contrib.sites.models import Site
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.db.models import Model
from django.test import override_settings
from django.test.utils import CaptureQueriesContext

from freedom_ls.content_base.models import BaseContent
from freedom_ls.content_engine.factories import (
    ContentRepoFactory,
    CourseCategoryFactory,
    CourseFactory,
    FileFactory,
    TopicFactory,
)
from freedom_ls.content_engine.image_cache import CACHE_DIR_NAME, ImageCache
from freedom_ls.content_engine.images import ImageEncodeDecision, ImageEncodeStatus
from freedom_ls.content_engine.management.commands import (
    content_save as content_save_module,
)
from freedom_ls.content_engine.management.commands.content_save import (
    IGNORED_BUT_UNCOMMITTED,
    PreservingDumper,
    SaveCounts,
    SaveRefusal,
    SourceCommit,
    _format_bytes,
    _format_image_decision_line,
    get_file_type_from_extension,
    markdown_translate,
    save_committed_content,
    save_content_to_db,
    save_course,
    save_course_part,
    save_file_to_db,
    save_form,
    save_form_content,
    save_form_page,
    save_form_question,
    save_topic,
    sync_reference_parts,
    update_file_with_uuid,
)
from freedom_ls.content_engine.models import (
    Activity,
    Article,
    ContentCollectionItem,
    ContentOwnership,
    ContentRepo,
    ContentSave,
    ContentSaveLock,
    ContentSaveSource,
    Course,
    CourseCategory,
    CoursePart,
    CoursePartChildDueDate,
    CourseReferencePart,
    File,
    FormQuestionCoursePart,
    FormQuestionTopic,
    PriceKind,
    Topic,
)
from freedom_ls.content_engine.placement_report import report_nouns
from freedom_ls.content_engine.signals import course_retirement_changed
from freedom_ls.content_engine.tests.helpers import write_organisation_course
from freedom_ls.content_engine.validate import (
    ContentValidationError,
    parse_single_file,
    resolve_author_path,
)
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormQuestion,
    FormQuestionVersion,
    QuestionOption,
)
from freedom_ls.form_engine.signals import form_questions_dropped
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.git_repos import (
    TOPIC_UUID,
    add_committed_submodule,
    add_linked_worktree,
    commit_all,
    init_repo,
)
from freedom_ls.tests.images import (
    break_png_chunk_crc,
    photographic_jpeg_bytes,
    png_bytes,
)
from freedom_ls.tests.retire import retire
from freedom_ls.tests.site_context import drop_ambient_request

# Loading ARTICLE markdown files from a content repo.


def _write_article(repo_dir: Path, relative: str, front_matter: str) -> Path:
    file_path = repo_dir / relative
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(f"---\n{front_matter}---\n\nBody text.\n")
    return file_path


def _front_matter(file_path: Path) -> dict:
    data = yaml.safe_load(file_path.read_text().split("---")[1])
    assert isinstance(data, dict)
    return data


@pytest.mark.django_db
def test_first_load_writes_the_uuid_back_and_stores_the_fields(
    site, mock_site_context, tmp_path
):
    file_path = _write_article(
        tmp_path,
        "writing/Launch Day.md",
        "content_type: ARTICLE\ntitle: Launch day\npublished_on: 2026-03-04\n"
        "author: Sam\nshow_date: false\nshow_author: true\n",
    )

    save_content_to_db(tmp_path, site.name)

    article = Article.objects.get(site=site)
    assert _front_matter(file_path)["uuid"] == str(article.id)
    assert (article.slug, article.title, article.author) == (
        "launch-day",
        "Launch day",
        "Sam",
    )
    assert (article.show_date, article.show_author) == (False, True)
    assert str(article.published_on) == "2026-03-04"


@pytest.mark.django_db
def test_second_load_changes_nothing_and_leaves_one_row(
    site, mock_site_context, tmp_path
):
    file_path = _write_article(
        tmp_path,
        "writing/launch/content.md",
        "content_type: ARTICLE\ntitle: Launch day\npublished_on: 2026-03-04\n",
    )
    save_content_to_db(tmp_path, site.name)
    first_bytes = file_path.read_bytes()

    save_content_to_db(tmp_path, site.name)

    assert file_path.read_bytes() == first_bytes
    assert Article.objects.filter(site=site).count() == 1
    assert Article.objects.get(site=site).slug == "launch"


@pytest.mark.django_db
def test_slug_held_by_another_uuid_is_refused_naming_the_owner(
    site, mock_site_context, tmp_path
):
    _write_article(
        tmp_path,
        "writing/launch.md",
        "content_type: ARTICLE\ntitle: Launch\npublished_on: 2026-03-04\n",
    )
    save_content_to_db(tmp_path, site.name)
    owner = Article.objects.get(site=site)
    _write_article(
        tmp_path,
        "other/launch.md",
        "content_type: ARTICLE\ntitle: Imposter\npublished_on: 2026-03-05\n",
    )

    with pytest.raises(ValueError, match=str(owner.id)):
        save_content_to_db(tmp_path, site.name)

    assert Article.objects.get(site=site).title == "Launch"


@pytest.mark.django_db
def test_removing_optional_fields_clears_the_stored_values(
    site, mock_site_context, tmp_path
):
    file_path = _write_article(
        tmp_path,
        "writing/launch.md",
        "content_type: ARTICLE\ntitle: Launch\npublished_on: 2026-03-04\n"
        "author: Sam\nshow_date: false\nshow_author: false\n",
    )
    save_content_to_db(tmp_path, site.name)
    uuid = _front_matter(file_path)["uuid"]
    _write_article(
        tmp_path,
        "writing/launch.md",
        f"content_type: ARTICLE\nuuid: {uuid}\ntitle: Launch\n"
        "published_on: 2026-03-04\n",
    )

    save_content_to_db(tmp_path, site.name)

    article = Article.objects.get(site=site)
    assert article.author == ""
    assert (article.show_date, article.show_author) == (None, None)


@pytest.mark.django_db
def test_article_inside_a_course_directory_loads_but_is_not_a_child(
    site, mock_site_context, tmp_path
):
    course_dir = tmp_path / "my-course"
    course_dir.mkdir()
    (course_dir / "course.md").write_text(
        "---\ncontent_type: COURSE\ntitle: My course\n---\n\nBody.\n"
    )
    _write_article(
        tmp_path,
        "my-course/loose.md",
        "content_type: ARTICLE\ntitle: Loose\npublished_on: 2026-03-04\n",
    )
    _write_article(
        tmp_path,
        "my-course/nested/content.md",
        "content_type: ARTICLE\ntitle: Nested\npublished_on: 2026-03-04\n",
    )

    save_content_to_db(tmp_path, site.name)

    assert set(Article.objects.filter(site=site).values_list("slug", flat=True)) == {
        "loose",
        "nested",
    }
    assert ContentCollectionItem.objects.count() == 0


@pytest.mark.django_db
def test_deleting_the_file_and_reloading_leaves_the_row(
    site, mock_site_context, tmp_path
):
    file_path = _write_article(
        tmp_path,
        "writing/launch.md",
        "content_type: ARTICLE\ntitle: Launch\npublished_on: 2026-03-04\n",
    )
    other = _write_article(
        tmp_path,
        "writing/keep.md",
        "content_type: ARTICLE\ntitle: Keep\npublished_on: 2026-03-04\n",
    )
    save_content_to_db(tmp_path, site.name)
    file_path.unlink()

    save_content_to_db(tmp_path, site.name)

    assert other.exists()
    assert set(Article.objects.filter(site=site).values_list("slug", flat=True)) == {
        "launch",
        "keep",
    }


@pytest.mark.django_db
def test_image_and_alt_text_are_stored_then_cleared_when_removed(
    site, mock_site_context, tmp_path
):
    file_path = _write_article(
        tmp_path,
        "writing/launch.md",
        "content_type: ARTICLE\ntitle: Launch\npublished_on: 2026-03-04\n"
        "image: photo.png\nimage_alt: A grey square\n",
    )
    save_content_to_db(tmp_path, site.name)
    article = Article.objects.get(site=site)
    assert (article.image, article.image_alt) == ("photo.png", "A grey square")
    uuid = _front_matter(file_path)["uuid"]
    _write_article(
        tmp_path,
        "writing/launch.md",
        f"content_type: ARTICLE\nuuid: {uuid}\ntitle: Launch\n"
        "published_on: 2026-03-04\n",
    )

    save_content_to_db(tmp_path, site.name)

    article = Article.objects.get(site=site)
    assert (article.image, article.image_alt) == ("", "")


@pytest.mark.django_db
def test_course_contents_get_ordered_correctly(site, mock_site_context):
    """Bug: save_content_to_db orders topics and forms incorrectly.
    If we have a folder containing:

    ```
    ├── course.md
    ├── 1. topic.md
    ├── 2. topic.md
    ├── 3. quiz
    │   ├── 1. page.yaml
    │   └── form.md
    ├── 4. topic.md
    ├── 5. quiz
    │   ├── 1. page.yaml
    │   └── form.md
    ```
    then the final course ordering should be:
    1. topic
    2. topic
    3. quiz
    4. topic
    5. quiz

    But currently it's incorrectly:
    1. topic
    2. topic
    4. topic
    3. quiz
    5. quiz
    """
    # SETUP: Create temporary directory structure
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        course_dir.mkdir()

        # Create course.md
        (course_dir / "course.md").write_text("""---
content_type: COURSE
title: Test Course
description: A test course
uuid: 00000000-0000-0000-0000-000000000001
---

Test course content
""")

        # Create 1. topic.md
        (course_dir / "1. topic.md").write_text("""---
content_type: TOPIC
title: Topic 1
description: First topic
uuid: 00000000-0000-0000-0000-000000000002
---

Topic 1 content
""")

        # Create 2. topic.md
        (course_dir / "2. topic.md").write_text("""---
content_type: TOPIC
title: Topic 2
description: Second topic
uuid: 00000000-0000-0000-0000-000000000003
---

Topic 2 content
""")

        # Create 3. quiz directory and files
        quiz_3_dir = course_dir / "3. quiz"
        quiz_3_dir.mkdir()
        (quiz_3_dir / "form.md").write_text("""---
content_type: FORM
strategy: QUIZ
title: Quiz 3
uuid: 00000000-0000-0000-0000-000000000004
quiz_show_incorrect: true
quiz_pass_percentage: 70
quiz_pass_percentage: 70
---
""")
        (quiz_3_dir / "1. page.yaml").write_text("""---
content_type: FORM_PAGE
title: Page 1
description: First page
uuid: 00000000-0000-0000-0000-000000000005
---
question: Test question?
type: multiple_choice
required: true
options:
  - text: Option 1
    value: opt1
    uuid: 00000000-0000-0000-0000-000000000006
  - text: Option 2
    value: opt2
    uuid: 00000000-0000-0000-0000-000000000007
uuid: 00000000-0000-0000-0000-000000000008
""")

        # Create 4. topic.md
        (course_dir / "4. topic.md").write_text("""---
content_type: TOPIC
title: Topic 4
description: Fourth topic
uuid: 00000000-0000-0000-0000-000000000009
---

Topic 4 content
""")

        # Create 5. quiz directory and files
        quiz_5_dir = course_dir / "5. quiz"
        quiz_5_dir.mkdir()
        (quiz_5_dir / "form.md").write_text("""---
content_type: FORM
strategy: QUIZ
title: Quiz 5
uuid: 00000000-0000-0000-0000-00000000000a
quiz_show_incorrect: true
quiz_pass_percentage: 70
quiz_pass_percentage: 70
---
""")
        (quiz_5_dir / "1. page.yaml").write_text("""---
content_type: FORM_PAGE
title: Page 1
description: First page
uuid: 00000000-0000-0000-0000-00000000000b
---
question: Test question?
type: multiple_choice
required: true
options:
  - text: Option 1
    value: opt1
    uuid: 00000000-0000-0000-0000-00000000000c
  - text: Option 2
    value: opt2
    uuid: 00000000-0000-0000-0000-00000000000d
uuid: 00000000-0000-0000-0000-00000000000e
""")

        # EXECUTE: Save content to database
        save_content_to_db(course_dir, site.name)

        # VERIFY: Get the course and its children in order
        course = Course.objects.get(title="Test Course", site=site)
        children = course.items.all().order_by("order")

        # Should have 5 children
        assert children.count() == 5, f"Expected 5 children, got {children.count()}"

        # Verify the order
        expected_order = [
            ("Topic 1", Topic),
            ("Topic 2", Topic),
            ("Quiz 3", Form),
            ("Topic 4", Topic),
            ("Quiz 5", Form),
        ]

        for i, (expected_title, expected_model) in enumerate(expected_order):
            child_item = children[i]
            # Get the actual content object
            actual_content = child_item.child

            assert child_item.order == i, (
                f"Child {i} should have order={i}, got {child_item.order}"
            )
            assert isinstance(actual_content, expected_model), (
                f"Child {i} should be {expected_model.__name__}, "
                f"got {type(actual_content).__name__}"
            )
            assert actual_content.title == expected_title, (
                f"Child {i} should have title '{expected_title}', "
                f"got '{actual_content.title}'"
            )


@pytest.mark.django_db
def test_directory_topic_is_discovered_as_child(site, mock_site_context):
    """A topic laid out as a directory with a content.md is linked as a child.

    ```
    ├── course.md
    ├── 1. intro/
    │   └── content.md
    ├── 2. topic.md
    ├── 3. quiz/
    │   ├── form.md
    │   └── 1. page.yaml
    ```
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        course_dir.mkdir()

        (course_dir / "course.md").write_text("""---
content_type: COURSE
title: Test Course
description: A test course
uuid: 10000000-0000-0000-0000-000000000001
---

Test course content
""")

        # 1. intro is a directory-based topic with a content.md
        intro_dir = course_dir / "1. intro"
        intro_dir.mkdir()
        (intro_dir / "content.md").write_text("""---
content_type: TOPIC
title: Intro
description: Directory-based topic
uuid: 10000000-0000-0000-0000-000000000002
---

Intro content
""")

        # 2. topic is a flat topic file (still supported)
        (course_dir / "2. topic.md").write_text("""---
content_type: TOPIC
title: Topic 2
description: Flat topic
uuid: 10000000-0000-0000-0000-000000000003
---

Topic 2 content
""")

        # 3. quiz is a form directory
        quiz_dir = course_dir / "3. quiz"
        quiz_dir.mkdir()
        (quiz_dir / "form.md").write_text("""---
content_type: FORM
strategy: QUIZ
title: Quiz 3
uuid: 10000000-0000-0000-0000-000000000004
quiz_show_incorrect: true
quiz_pass_percentage: 70
quiz_pass_percentage: 70
---
""")
        (quiz_dir / "1. page.yaml").write_text("""---
content_type: FORM_PAGE
title: Page 1
uuid: 10000000-0000-0000-0000-000000000005
---
question: Test question?
type: multiple_choice
required: true
options:
  - text: Option 1
    value: opt1
    uuid: 10000000-0000-0000-0000-000000000006
  - text: Option 2
    value: opt2
    uuid: 10000000-0000-0000-0000-000000000007
uuid: 10000000-0000-0000-0000-000000000008
""")

        save_content_to_db(course_dir, site.name)

        course = Course.objects.get(title="Test Course", site=site)
        children = course.items.all().order_by("order")

        assert children.count() == 3, f"Expected 3 children, got {children.count()}"

        expected_order = [
            ("Intro", Topic),
            ("Topic 2", Topic),
            ("Quiz 3", Form),
        ]
        for i, (expected_title, expected_model) in enumerate(expected_order):
            child_item = children[i]
            actual_content = child_item.child
            assert child_item.order == i
            assert isinstance(actual_content, expected_model)
            assert actual_content.title == expected_title

        # The directory topic's file_path points at its content.md.
        intro = Topic.objects.get(title="Intro", site=site)
        assert intro.file_path == "1. intro/content.md"


@pytest.mark.django_db
def test_directory_topic_local_image_resolves_relative_to_content(
    site, mock_site_context
):
    """An image in a topic's own images/ resolves relative to its content.md."""
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        course_dir.mkdir()

        (course_dir / "course.md").write_text("""---
content_type: COURSE
title: Image Course
uuid: 20000000-0000-0000-0000-000000000001
---
""")

        intro_dir = course_dir / "1. intro"
        intro_dir.mkdir()
        (intro_dir / "content.md").write_text("""---
content_type: TOPIC
title: Intro
uuid: 20000000-0000-0000-0000-000000000002
---

<c-picture src="images/pic.svg"></c-picture>
""")
        images_dir = intro_dir / "images"
        images_dir.mkdir()
        (images_dir / "pic.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg"></svg>'
        )

        save_content_to_db(course_dir, site.name)

        intro = Topic.objects.get(title="Intro", site=site)
        # The src is written relative to content.md; it resolves to the path
        # relative to the course root, which is where the file was uploaded.
        assert (
            intro.calculate_path_from_root("images/pic.svg")
            == "1. intro/images/pic.svg"
        )
        assert File.objects.filter(
            site=site, file_path="1. intro/images/pic.svg"
        ).exists()


@pytest.mark.django_db
def test_course_part_directory_not_mistaken_for_topic(site, mock_site_context):
    """A COURSE_PART directory containing topic files is still discovered as the
    part, regardless of file ordering, and keeps its topics as children.

    ```
    ├── course.md
    ├── 01. Part One/
    │   ├── 01. welcome.md       (flat topic, sorts before part.yaml)
    │   ├── 02. deep/content.md  (directory topic)
    │   └── part.yaml
    ```
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        course_dir.mkdir()

        (course_dir / "course.md").write_text("""---
content_type: COURSE
title: Parts Course
uuid: 30000000-0000-0000-0000-000000000001
---
""")

        part_dir = course_dir / "01. Part One"
        part_dir.mkdir()
        (part_dir / "part.yaml").write_text("""---
content_type: COURSE_PART
title: Part One
uuid: 30000000-0000-0000-0000-000000000002
""")
        (part_dir / "01. welcome.md").write_text("""---
content_type: TOPIC
title: Welcome
uuid: 30000000-0000-0000-0000-000000000003
---

Welcome content
""")
        deep_dir = part_dir / "02. deep"
        deep_dir.mkdir()
        (deep_dir / "content.md").write_text("""---
content_type: TOPIC
title: Going Deeper
uuid: 30000000-0000-0000-0000-000000000004
---

Deep content
""")

        save_content_to_db(course_dir, site.name)

        course = Course.objects.get(title="Parts Course", site=site)
        course_children = course.items.all().order_by("order")
        assert course_children.count() == 1
        part_child = course_children[0].child
        assert isinstance(part_child, CoursePart)
        assert part_child.title == "Part One"

        part = CoursePart.objects.get(title="Part One", site=site)
        part_children = part.items.all().order_by("order")
        assert [c.child.title for c in part_children] == ["Welcome", "Going Deeper"]


def _write_intro_topic_with_image(
    course_dir: Path,
    *,
    course_uuid: str,
    topic_uuid: str,
    image_name: str,
    image_bytes: bytes,
) -> None:
    """A one-topic course whose topic carries a single image in its own images/."""
    course_dir.mkdir()
    (course_dir / "course.md").write_text(f"""---
content_type: COURSE
title: Image Course
uuid: {course_uuid}
---
""")
    intro_dir = course_dir / "1. intro"
    intro_dir.mkdir()
    (intro_dir / "content.md").write_text(f"""---
content_type: TOPIC
title: Intro
uuid: {topic_uuid}
---

<c-picture src="images/{image_name}"></c-picture>
""")
    images_dir = intro_dir / "images"
    images_dir.mkdir()
    (images_dir / image_name).write_bytes(image_bytes)


def _distinguishable_webp_bytes() -> bytes:
    """A tiny, valid WebP that optimising the JPEG fixture below could never produce."""
    buf = io.BytesIO()
    Image.new("RGB", (3, 3), (1, 2, 3)).save(buf, format="WEBP", lossless=True)
    return buf.getvalue()


@pytest.mark.django_db
def test_jpeg_image_is_stored_as_optimised_webp(site, mock_site_context):
    """A JPEG is re-encoded to WebP; its path and author-facing filename are untouched."""
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        _write_intro_topic_with_image(
            course_dir,
            course_uuid="40000000-0000-0000-0000-000000000001",
            topic_uuid="40000000-0000-0000-0000-000000000002",
            image_name="photo.jpg",
            image_bytes=photographic_jpeg_bytes(),
        )

        save_content_to_db(course_dir, site.name)

        file_obj = File.objects.get(site=site, file_path="1. intro/images/photo.jpg")
        assert file_obj.mime_type == "image/webp"
        assert str(file_obj.file.name).endswith(".webp")
        assert file_obj.file_path == "1. intro/images/photo.jpg"
        assert file_obj.original_filename == "photo.jpg"


@pytest.mark.django_db
def test_repeated_save_produces_identical_stored_bytes(site, mock_site_context):
    """The second run serves the cache the first one wrote instead of re-encoding, and the stored bytes match either way."""
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        _write_intro_topic_with_image(
            course_dir,
            course_uuid="41000000-0000-0000-0000-000000000001",
            topic_uuid="41000000-0000-0000-0000-000000000002",
            image_name="photo.jpg",
            image_bytes=photographic_jpeg_bytes(),
        )

        save_content_to_db(course_dir, site.name)
        first_bytes = File.objects.get(
            site=site, file_path="1. intro/images/photo.jpg"
        ).file.read()

        save_content_to_db(course_dir, site.name)
        second_bytes = File.objects.get(
            site=site, file_path="1. intro/images/photo.jpg"
        ).file.read()

        assert first_bytes == second_bytes


@pytest.mark.django_db
def test_second_run_serves_a_planted_cache_entry_through_to_storage(
    site, mock_site_context
):
    """Replacing the cached WebP with a distinguishable file proves a hit is served all the way to `File`, not only reconstructed as a decision."""
    jpeg_source = photographic_jpeg_bytes()
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        _write_intro_topic_with_image(
            course_dir,
            course_uuid="41100000-0000-0000-0000-000000000001",
            topic_uuid="41100000-0000-0000-0000-000000000002",
            image_name="photo.jpg",
            image_bytes=jpeg_source,
        )

        save_content_to_db(course_dir, site.name)

        stored_webp = course_dir / "1. intro" / "images" / CACHE_DIR_NAME / "photo.webp"
        planted = _distinguishable_webp_bytes()
        stored_webp.write_bytes(planted)

        save_content_to_db(course_dir, site.name)

        file_obj = File.objects.get(site=site, file_path="1. intro/images/photo.jpg")
        assert file_obj.file.read() == planted


@pytest.mark.django_db
def test_cache_hit_prints_the_same_image_lines_as_the_first_encode(
    site, mock_site_context, capsys
):
    """A hit reconstructs the same decision a fresh encode produced, so the lines an author reads about the image don't change."""
    jpeg_source = photographic_jpeg_bytes()
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        _write_intro_topic_with_image(
            course_dir,
            course_uuid="41200000-0000-0000-0000-000000000001",
            topic_uuid="41200000-0000-0000-0000-000000000002",
            image_name="photo.jpg",
            image_bytes=jpeg_source,
        )

        save_content_to_db(course_dir, site.name)
        first_output = capsys.readouterr().out

        save_content_to_db(course_dir, site.name)
        second_output = capsys.readouterr().out

        # The per-image decision and byte-count lines are the ones
        # save_file_to_db indents; the leading action line ("Created" versus
        # "Updated") legitimately differs between the two runs.
        first_image_lines = [
            line for line in first_output.splitlines() if line.startswith("  ")
        ]
        second_image_lines = [
            line for line in second_output.splitlines() if line.startswith("  ")
        ]
        assert first_image_lines
        assert first_image_lines == second_image_lines


@pytest.mark.django_db
def test_only_the_first_run_reports_optimised_files_to_commit(
    site, mock_site_context, capsys
):
    """The commit reminder names _optimised/ only for a run that changed it; an unchanged tree leaves nothing new to commit."""
    jpeg_source = photographic_jpeg_bytes()
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        _write_intro_topic_with_image(
            course_dir,
            course_uuid="41300000-0000-0000-0000-000000000001",
            topic_uuid="41300000-0000-0000-0000-000000000002",
            image_name="photo.jpg",
            image_bytes=jpeg_source,
        )

        save_content_to_db(course_dir, site.name)
        first_output = capsys.readouterr().out

        save_content_to_db(course_dir, site.name)
        second_output = capsys.readouterr().out

        assert f"{CACHE_DIR_NAME}/" in first_output
        assert f"{CACHE_DIR_NAME}/" not in second_output


@pytest.mark.django_db
def test_upgrade_run_removes_the_superseded_jpg_object_from_storage(
    site, mock_site_context, django_capture_on_commit_callbacks
):
    """A .jpg stored before this feature shipped is gone once a run converts it to .webp."""
    jpeg_source = photographic_jpeg_bytes()
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        _write_intro_topic_with_image(
            course_dir,
            course_uuid="42000000-0000-0000-0000-000000000001",
            topic_uuid="42000000-0000-0000-0000-000000000002",
            image_name="photo.jpg",
            image_bytes=jpeg_source,
        )

        pre_existing = File.objects.create(
            site=site,
            file_path="1. intro/images/photo.jpg",
            file_type=File.FileType.IMAGE,
            original_filename="photo.jpg",
            mime_type="image/jpeg",
        )
        pre_existing.file.save("photo.jpg", ContentFile(jpeg_source), save=True)
        storage = pre_existing.file.storage
        old_name = pre_existing.file.name

        with django_capture_on_commit_callbacks(execute=True):
            save_content_to_db(course_dir, site.name)

        assert storage.exists(old_name) is False


@pytest.mark.django_db
def test_superseded_jpg_object_survives_a_run_that_never_commits(
    site, mock_site_context, django_capture_on_commit_callbacks
):
    """The superseded object outlives the run itself, so a rollback cannot strand a File row.

    Capturing the callbacks without executing them is the shape of a run
    that raises after this file: save_content_to_db is atomic, so the row
    goes back to naming photo.jpg, and that object has to still be there.
    """
    jpeg_source = photographic_jpeg_bytes()
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        _write_intro_topic_with_image(
            course_dir,
            course_uuid="45000000-0000-0000-0000-000000000001",
            topic_uuid="45000000-0000-0000-0000-000000000002",
            image_name="photo.jpg",
            image_bytes=jpeg_source,
        )

        pre_existing = File.objects.create(
            site=site,
            file_path="1. intro/images/photo.jpg",
            file_type=File.FileType.IMAGE,
            original_filename="photo.jpg",
            mime_type="image/jpeg",
        )
        pre_existing.file.save("photo.jpg", ContentFile(jpeg_source), save=True)
        storage = pre_existing.file.storage
        old_name = pre_existing.file.name

        with django_capture_on_commit_callbacks(execute=False):
            save_content_to_db(course_dir, site.name)

        assert storage.exists(old_name) is True


@pytest.mark.django_db
def test_corrupt_image_is_stored_unchanged_and_run_completes(site, mock_site_context):
    """A corrupt image cannot be decoded, so its source bytes are stored as-is and the run does not abort."""
    corrupt = break_png_chunk_crc(png_bytes())
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        _write_intro_topic_with_image(
            course_dir,
            course_uuid="43000000-0000-0000-0000-000000000001",
            topic_uuid="43000000-0000-0000-0000-000000000002",
            image_name="broken.png",
            image_bytes=corrupt,
        )

        save_content_to_db(course_dir, site.name)

        file_obj = File.objects.get(site=site, file_path="1. intro/images/broken.png")
        assert file_obj.file.read() == corrupt


@pytest.mark.django_db
def test_svg_image_is_stored_byte_identical(site, mock_site_context):
    """An SVG passes through by suffix alone, byte for byte."""
    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg"></svg>'
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        _write_intro_topic_with_image(
            course_dir,
            course_uuid="44000000-0000-0000-0000-000000000001",
            topic_uuid="44000000-0000-0000-0000-000000000002",
            image_name="pic.svg",
            image_bytes=svg_bytes,
        )

        save_content_to_db(course_dir, site.name)

        file_obj = File.objects.get(site=site, file_path="1. intro/images/pic.svg")
        assert file_obj.file.read() == svg_bytes


# ---------------------------------------------------------------------------
# Explicit children lists and application forms
# ---------------------------------------------------------------------------


COURSE_UUID = "20000000-0000-0000-0000-000000000001"


def _write_topic(directory: Path, name: str, title: str, uuid: str) -> None:
    (directory / name).write_text(f"""---
content_type: TOPIC
title: {title}
uuid: {uuid}
---

{title} content
""")


def _write_application_form(directory: Path) -> None:
    directory.mkdir()
    (directory / "form.md").write_text("""---
content_type: FORM
strategy: UNSCORED
title: Application form
uuid: 20000000-0000-0000-0000-000000000010
---

Tell us about yourself.
""")
    (directory / "1. about-you.yaml").write_text("""---
content_type: FORM_PAGE
title: About you
uuid: 20000000-0000-0000-0000-000000000011
---
question: What is your name?
type: short_text
required: true
uuid: 20000000-0000-0000-0000-000000000012
""")


@pytest.mark.django_db
def test_an_explicit_children_list_is_honoured_in_the_order_it_names(
    site, mock_site_context
):
    """An author who writes a `children:` list is choosing the order. Resolving
    those paths against the directory that declares them is what makes the list
    usable at all.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        course_dir.mkdir()
        _write_topic(
            course_dir, "1. alpha.md", "Alpha", "20000000-0000-0000-0000-000000000002"
        )
        _write_topic(
            course_dir, "2. beta.md", "Beta", "20000000-0000-0000-0000-000000000003"
        )
        (course_dir / "course.md").write_text(f"""---
content_type: COURSE
title: Ordered Course
uuid: {COURSE_UUID}
children:
  - path: 2. beta.md
  - path: 1. alpha.md
---
""")

        save_content_to_db(course_dir, site.name)

        course = Course.objects.get(title="Ordered Course", site=site)
        titles = [item.child.title for item in course.items.all().order_by("order")]
        assert titles == ["Beta", "Alpha"]


@pytest.mark.django_db
def test_a_children_entry_naming_a_missing_file_fails_the_load(site, mock_site_context):
    """A silently dropped child is a course missing content nobody notices."""
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        course_dir.mkdir()
        _write_topic(
            course_dir, "1. alpha.md", "Alpha", "20000000-0000-0000-0000-000000000002"
        )
        (course_dir / "course.md").write_text(f"""---
content_type: COURSE
title: Broken Course
uuid: {COURSE_UUID}
children:
  - path: 9. nowhere.md
---
""")

        with pytest.raises(ValueError, match="Broken Course"):
            save_content_to_db(course_dir, site.name)


@pytest.mark.django_db
def test_a_failed_load_leaves_no_course_behind(site, mock_site_context):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        course_dir.mkdir()
        _write_topic(
            course_dir, "1. alpha.md", "Alpha", "20000000-0000-0000-0000-000000000002"
        )
        (course_dir / "course.md").write_text(f"""---
content_type: COURSE
title: Broken Course
uuid: {COURSE_UUID}
children:
  - path: 9. nowhere.md
---
""")

        with pytest.raises(ValueError, match=re.escape("9. nowhere.md")):
            save_content_to_db(course_dir, site.name)

        assert Course.objects.filter(title="Broken Course").exists() is False


@pytest.mark.django_db
def test_a_course_binds_the_application_form_its_access_config_names(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        _write_application_form(root / "application_form")
        course_dir = root / "gated_course"
        course_dir.mkdir()
        _write_topic(
            course_dir,
            "1. welcome.md",
            "Welcome",
            "20000000-0000-0000-0000-000000000002",
        )
        (course_dir / "course.md").write_text(f"""---
content_type: COURSE
title: Gated Course
uuid: {COURSE_UUID}
access_config:
  access_type: application_gated
  application_form: ../application_form/form.md
---
""")

        save_content_to_db(root, site.name)

        course = Course.objects.get(title="Gated Course", site=site)
        assert course.application_form == Form.objects.get(title="Application form")


@pytest.mark.django_db
def test_removing_the_access_config_key_unbinds_the_form(site, mock_site_context):
    """Otherwise an author who deletes the line is left with a course still
    demanding an application nothing in the content asks for.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        _write_application_form(root / "application_form")
        course_dir = root / "gated_course"
        course_dir.mkdir()
        course_file = course_dir / "course.md"
        _write_topic(
            course_dir,
            "1. welcome.md",
            "Welcome",
            "20000000-0000-0000-0000-000000000002",
        )
        course_file.write_text(f"""---
content_type: COURSE
title: Gated Course
uuid: {COURSE_UUID}
access_config:
  access_type: application_gated
  application_form: ../application_form/form.md
---
""")
        save_content_to_db(root, site.name)

        course_file.write_text(f"""---
content_type: COURSE
title: Gated Course
uuid: {COURSE_UUID}
access_config:
  access_type: free
---
""")
        save_content_to_db(root, site.name)

        course = Course.objects.get(title="Gated Course", site=site)
        assert course.application_form is None


@pytest.mark.django_db
def test_an_application_form_path_pointing_at_a_topic_fails_the_load(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        course_dir = root / "gated_course"
        course_dir.mkdir()
        _write_topic(
            course_dir,
            "1. welcome.md",
            "Welcome",
            "20000000-0000-0000-0000-000000000002",
        )
        (course_dir / "course.md").write_text(f"""---
content_type: COURSE
title: Gated Course
uuid: {COURSE_UUID}
access_config:
  access_type: application_gated
  application_form: 1. welcome.md
---
""")

        with pytest.raises(ContentValidationError) as exc_info:
            save_content_to_db(root, site.name)

    assert [p.code for p in exc_info.value.problems] == ["application_form_not_loaded"]


# Loading COURSE_CATEGORIES declarations and course category/dashboard_category references.


def _read_yaml_document(file_path: Path) -> dict:
    with open(file_path, encoding="utf-8") as f:
        content = f.read()
    sections = [s.strip() for s in content.split("---") if s.strip()]
    data = yaml.safe_load(sections[0])
    assert isinstance(data, dict)
    return data


@pytest.mark.django_db
def test_uuid_write_back_touches_only_entries_lacking_one(site, mock_site_context):
    """A first load writes a uuid into every entry that lacked one; an untouched second load is byte-identical."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        existing_uuid = "10000000-0000-0000-0000-000000000001"
        (repo_dir / "course_categories.yaml").write_text(f"""---
content_type: COURSE_CATEGORIES
categories:
  - slug: start-here
    title: Start here
    uuid: {existing_uuid}
  - slug: technical
    title: Technical
""")

        save_content_to_db(repo_dir, site.name)

        first_load_data = _read_yaml_document(repo_dir / "course_categories.yaml")
        entries = first_load_data["categories"]
        assert entries[0]["uuid"] == existing_uuid
        assert entries[0]["slug"] == "start-here"
        assert entries[1]["uuid"] is not None
        assert entries[1]["slug"] == "technical"

        first_load_bytes = (repo_dir / "course_categories.yaml").read_bytes()

        save_content_to_db(repo_dir, site.name)

        second_load_bytes = (repo_dir / "course_categories.yaml").read_bytes()
        assert second_load_bytes == first_load_bytes
        assert CourseCategory.objects.filter(site=site).count() == 2


@pytest.mark.django_db
def test_authored_slug_survives_a_title_edit(site, mock_site_context):
    """A category's authored slug is not re-derived from its title, unlike every other content type."""
    category_uuid = "20000000-0000-0000-0000-000000000001"
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        categories_file = repo_dir / "course_categories.yaml"
        categories_file.write_text(f"""---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical Skills
    uuid: {category_uuid}
""")
        save_content_to_db(repo_dir, site.name)

        categories_file.write_text(f"""---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical Skills, Revised
    uuid: {category_uuid}
""")
        save_content_to_db(repo_dir, site.name)

        category = CourseCategory.objects.get(site=site, id=category_uuid)
        assert category.slug == "technical"
        assert category.title == "Technical Skills, Revised"
        assert CourseCategory.objects.filter(site=site).count() == 1


@pytest.mark.django_db
def test_slug_rename_on_a_fixed_uuid_renames_the_row(site, mock_site_context):
    """Renaming an entry's slug while its uuid stays put renames the existing row rather than creating a second."""
    category_uuid = "30000000-0000-0000-0000-000000000001"
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        categories_file = repo_dir / "course_categories.yaml"
        categories_file.write_text(f"""---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
    uuid: {category_uuid}
""")
        save_content_to_db(repo_dir, site.name)

        categories_file.write_text(f"""---
content_type: COURSE_CATEGORIES
categories:
  - slug: engineering
    title: Technical
    uuid: {category_uuid}
""")
        save_content_to_db(repo_dir, site.name)

        assert CourseCategory.objects.filter(site=site).count() == 1
        category = CourseCategory.objects.get(site=site, id=category_uuid)
        assert category.slug == "engineering"


@pytest.mark.django_db
def test_order_follows_list_position_and_changes_on_reorder(site, mock_site_context):
    first_uuid = "40000000-0000-0000-0000-000000000001"
    second_uuid = "40000000-0000-0000-0000-000000000002"
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        categories_file = repo_dir / "course_categories.yaml"
        categories_file.write_text(f"""---
content_type: COURSE_CATEGORIES
categories:
  - slug: alpha
    title: Alpha
    uuid: {first_uuid}
  - slug: beta
    title: Beta
    uuid: {second_uuid}
""")
        save_content_to_db(repo_dir, site.name)

        alpha = CourseCategory.objects.get(site=site, id=first_uuid)
        beta = CourseCategory.objects.get(site=site, id=second_uuid)
        assert alpha.order == 0
        assert beta.order == 1

        categories_file.write_text(f"""---
content_type: COURSE_CATEGORIES
categories:
  - slug: beta
    title: Beta
    uuid: {second_uuid}
  - slug: alpha
    title: Alpha
    uuid: {first_uuid}
""")
        save_content_to_db(repo_dir, site.name)

        alpha.refresh_from_db()
        beta.refresh_from_db()
        assert beta.order == 0
        assert alpha.order == 1


@pytest.mark.django_db
def test_single_category_shorthand_loads_both_fields(site, mock_site_context):
    """A course declaring one category and no dashboard_category loads with both set."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        (repo_dir / "course_categories.yaml").write_text("""---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
""")
        course_dir = repo_dir / "demo_course"
        course_dir.mkdir()
        (course_dir / "course.md").write_text("""---
content_type: COURSE
title: Demo Course
categories:
  - technical
uuid: 50000000-0000-0000-0000-000000000001
---
""")

        save_content_to_db(repo_dir, site.name)

        course = Course.objects.get(site=site, title="Demo Course")
        assert [c.slug for c in course.categories.all()] == ["technical"]
        assert course.dashboard_category.slug == "technical"


@pytest.mark.django_db
def test_dropping_a_category_slug_and_reloading_removes_that_membership(
    site, mock_site_context
):
    """A course's category set is replaced by a reload, not merged into."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        (repo_dir / "course_categories.yaml").write_text("""---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
  - slug: start-here
    title: Start here
""")
        course_dir = repo_dir / "demo_course"
        course_dir.mkdir()
        (course_dir / "course.md").write_text("""---
content_type: COURSE
title: Demo Course
categories:
  - technical
  - start-here
dashboard_category: technical
uuid: 60000000-0000-0000-0000-000000000001
---
""")
        save_content_to_db(repo_dir, site.name)
        course = Course.objects.get(site=site, title="Demo Course")
        assert {c.slug for c in course.categories.all()} == {"technical", "start-here"}

        (course_dir / "course.md").write_text("""---
content_type: COURSE
title: Demo Course
categories:
  - technical
dashboard_category: technical
uuid: 60000000-0000-0000-0000-000000000001
---
""")
        save_content_to_db(repo_dir, site.name)
        course.refresh_from_db()
        assert {c.slug for c in course.categories.all()} == {"technical"}


@pytest.mark.django_db
def test_loose_category_file_in_a_course_directory_is_not_adopted_as_a_child(
    site, mock_site_context
):
    """save_content_to_db called directly does not adopt a stray category file as a course child."""
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "demo_course"
        course_dir.mkdir()
        (course_dir / "course.md").write_text("""---
content_type: COURSE
title: Demo Course
uuid: 70000000-0000-0000-0000-000000000001
---
""")
        (course_dir / "1. topic.md").write_text("""---
content_type: TOPIC
title: Topic One
uuid: 70000000-0000-0000-0000-000000000002
---

Topic content
""")
        # A loose declaration file, inside the course directory rather than
        # the repo root -- content_validate rejects this location (step 4),
        # but save_content_to_db is also called directly and must not treat
        # it as a child of the course it happens to sit beside.
        (course_dir / "course_categories.yaml").write_text("""---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
""")

        save_content_to_db(course_dir, site.name)

        course = Course.objects.get(site=site, title="Demo Course")
        children_titles = [item.child.title for item in course.items.all()]
        assert children_titles == ["Topic One"]
        # The category row is still saved -- only child adoption is skipped.
        assert CourseCategory.objects.filter(site=site, slug="technical").exists()


@pytest.mark.django_db
def test_a_failure_later_in_the_load_leaves_no_course_with_a_partial_category_set(
    site, mock_site_context, mocker
):
    """save_content_to_db is atomic: a failure anywhere rolls back every category assignment too."""
    mocker.patch.object(
        ContentCollectionItem.objects,
        "update_or_create",
        side_effect=RuntimeError("forced failure for the atomicity test"),
    )
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        (repo_dir / "course_categories.yaml").write_text("""---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
""")
        course_dir = repo_dir / "demo_course"
        course_dir.mkdir()
        (course_dir / "course.md").write_text("""---
content_type: COURSE
title: Demo Course
categories:
  - technical
uuid: 80000000-0000-0000-0000-000000000001
---
""")
        (course_dir / "1. topic.md").write_text("""---
content_type: TOPIC
title: Topic One
uuid: 80000000-0000-0000-0000-000000000002
---

Topic content
""")

        with pytest.raises(RuntimeError):
            save_content_to_db(repo_dir, site.name)

        assert not Course.objects.filter(site=site).exists()
        assert not CourseCategory.objects.filter(site=site).exists()


@pytest.mark.django_db
def test_two_sites_get_their_own_rows_reusing_slugs_and_titles():
    """Two sites with their own declarations, reusing each other's slugs, get their own rows."""
    site_a = SiteFactory()
    site_b = SiteFactory()

    with tempfile.TemporaryDirectory() as tmpdir_a:
        repo_a = Path(tmpdir_a)
        (repo_a / "course_categories.yaml").write_text("""---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical (Site A)
""")
        save_content_to_db(repo_a, site_a.name)

    with tempfile.TemporaryDirectory() as tmpdir_b:
        repo_b = Path(tmpdir_b)
        (repo_b / "course_categories.yaml").write_text("""---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical (Site B)
""")
        save_content_to_db(repo_b, site_b.name)

    category_a = CourseCategory._base_manager.get(site=site_a, slug="technical")
    category_b = CourseCategory._base_manager.get(site=site_b, slug="technical")
    assert category_a.id != category_b.id
    assert category_a.title == "Technical (Site A)"
    assert category_b.title == "Technical (Site B)"
    assert CourseCategory._base_manager.filter(site=site_b).count() == 1


@pytest.mark.django_db
def test_loading_one_declaration_into_two_sites_fails_on_duplicate_primary_key():
    """Pinning a pre-existing limit of the content loader: a shared uuid cannot serve two sites in one database."""
    site_a = SiteFactory()
    site_b = SiteFactory()
    category_uuid = "90000000-0000-0000-0000-000000000001"

    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        (repo_dir / "course_categories.yaml").write_text(f"""---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Technical
    uuid: {category_uuid}
""")
        save_content_to_db(repo_dir, site_a.name)

        with pytest.raises(IntegrityError):
            save_content_to_db(repo_dir, site_b.name)


def _read_category_entries(file_path: Path) -> list[dict]:
    documents = list(yaml.safe_load_all(file_path.read_text(encoding="utf-8")))
    assert len(documents) == 1
    entries = documents[0]["categories"]
    assert isinstance(entries, list)
    return entries


@pytest.mark.django_db
def test_triple_dash_inside_a_description_loads_the_whole_description(
    site, mock_site_context
):
    """A `---` in a value is prose, not a document separator: the row keeps the full description."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        (repo_dir / "course_categories.yaml").write_text("""---
content_type: COURSE_CATEGORIES
categories:
  - slug: reference
    title: Reference
    description: Deep dive --- for advanced learners.
    uuid: a0000000-0000-0000-0000-000000000001
""")

        save_content_to_db(repo_dir, site.name)

        category = CourseCategory.objects.get(site=site, slug="reference")
        assert category.description == "Deep dive --- for advanced learners."


@pytest.mark.django_db
def test_uuid_write_back_keeps_a_description_containing_a_triple_dash(
    site, mock_site_context
):
    """Minting a uuid must not split the file at a `---` that sits inside a value."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        categories_file = repo_dir / "course_categories.yaml"
        categories_file.write_text("""---
content_type: COURSE_CATEGORIES
categories:
  - slug: reference
    title: Reference
    description: Deep dive --- for advanced learners.
""")

        save_content_to_db(repo_dir, site.name)

        entries = _read_category_entries(categories_file)
        assert entries[0]["description"] == "Deep dive --- for advanced learners."
        assert entries[0]["uuid"] is not None


@pytest.mark.django_db
def test_uuid_less_entry_whose_slug_is_taken_on_the_site_is_refused_with_an_authoring_error(
    site, mock_site_context
):
    """A slug already owned by another row on this site is an authoring error naming the slug, file and owning uuid."""
    existing = CourseCategoryFactory(site=site, slug="start-here", title="Start here")
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        (repo_dir / "course_categories.yaml").write_text("""---
content_type: COURSE_CATEGORIES
categories:
  - slug: start-here
    title: Start here, again
""")

        with pytest.raises(ValueError, match="start-here") as excinfo:
            save_content_to_db(repo_dir, site.name)

    message = str(excinfo.value)
    assert "course_categories.yaml" in message
    assert str(existing.id) in message
    existing.refresh_from_db()
    assert existing.title == "Start here"
    assert CourseCategory.objects.filter(site=site).count() == 1


@pytest.mark.django_db
def test_uuid_entry_renamed_onto_a_slug_owned_by_another_row_is_refused(
    site, mock_site_context
):
    """Renaming an entry onto a slug that a different uuid owns is refused rather than overwriting that row."""
    CourseCategoryFactory(site=site, slug="technical", title="Technical")
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        (repo_dir / "course_categories.yaml").write_text("""---
content_type: COURSE_CATEGORIES
categories:
  - slug: technical
    title: Engineering
    uuid: b0000000-0000-0000-0000-000000000001
""")

        with pytest.raises(ValueError, match="technical"):
            save_content_to_db(repo_dir, site.name)

    assert CourseCategory.objects.get(site=site, slug="technical").title == "Technical"


# Tests for the `price:` frontmatter field going through `save_course`.


def _save(make_temp_file, mock_site_context, content: str) -> Course:
    temp_file = make_temp_file(".md", content)
    (item,) = parse_single_file(temp_file)
    save_course(item, mock_site_context, temp_file.parent)
    return cast(Course, Course.objects.get(site=mock_site_context, title=item.title))


# ---------------------------------------------------------------------------
# Each kind saves
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_fixed_price_saves(make_temp_file, mock_site_context) -> None:
    content = """---
content_type: COURSE
title: Fixed Price Save Course
price:
  kind: fixed
  amount: "1499.00"
  currency: ZAR
---
"""
    course = _save(make_temp_file, mock_site_context, content)

    assert course.price_kind == PriceKind.FIXED
    assert course.price_amount == Decimal("1499.00")
    assert course.price_currency == "ZAR"


@pytest.mark.django_db
def test_range_price_saves(make_temp_file, mock_site_context) -> None:
    content = """---
content_type: COURSE
title: Range Price Save Course
price:
  kind: range
  low_amount: "1200.00"
  high_amount: "3000.00"
  currency: ZAR
---
"""
    course = _save(make_temp_file, mock_site_context, content)

    assert course.price_kind == PriceKind.RANGE
    assert course.price_low_amount == Decimal("1200.00")
    assert course.price_high_amount == Decimal("3000.00")


@pytest.mark.django_db
def test_discounted_price_saves(make_temp_file, mock_site_context) -> None:
    content = """---
content_type: COURSE
title: Discounted Price Save Course
price:
  kind: discounted
  amount: "1499.00"
  sale_amount: "999.00"
  sale_ends_on: 2026-12-31
  currency: ZAR
  tax_note: incl. VAT
---
"""
    course = _save(make_temp_file, mock_site_context, content)

    assert course.price_kind == PriceKind.DISCOUNTED
    assert course.price_amount == Decimal("1499.00")
    assert course.price_sale_amount == Decimal("999.00")
    assert course.price_sale_ends_on == date(2026, 12, 31)
    assert course.price_tax_note == "incl. VAT"


@pytest.mark.django_db
def test_on_request_price_saves(make_temp_file, mock_site_context) -> None:
    content = """---
content_type: COURSE
title: On Request Price Save Course
price:
  kind: on_request
---
"""
    course = _save(make_temp_file, mock_site_context, content)

    assert course.price_kind == PriceKind.ON_REQUEST
    assert course.price_currency == ""


# ---------------------------------------------------------------------------
# Switching kind clears stale columns
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_switching_from_range_to_fixed_clears_low_and_high_amounts(
    make_temp_file, mock_site_context
) -> None:
    range_content = """---
content_type: COURSE
title: Switching Kind Course
uuid: aaaaaaaa-bbbb-cccc-dddd-000000000010
price:
  kind: range
  low_amount: "1200.00"
  high_amount: "3000.00"
  currency: ZAR
---
"""
    temp_file = make_temp_file(".md", range_content)
    (item,) = parse_single_file(temp_file)
    save_course(item, mock_site_context, temp_file.parent)

    course = Course.objects.get(site=mock_site_context, title="Switching Kind Course")
    assert course.price_low_amount == Decimal("1200.00")

    fixed_content = """---
content_type: COURSE
title: Switching Kind Course
uuid: aaaaaaaa-bbbb-cccc-dddd-000000000010
price:
  kind: fixed
  amount: "1499.00"
  currency: ZAR
---
"""
    temp_file_2 = make_temp_file(".md", fixed_content)
    (item_2,) = parse_single_file(temp_file_2)
    save_course(item_2, mock_site_context, temp_file_2.parent)

    course.refresh_from_db()
    assert course.price_kind == PriceKind.FIXED
    assert course.price_amount == Decimal("1499.00")
    assert course.price_low_amount is None
    assert course.price_high_amount is None


@pytest.mark.django_db
def test_dropping_high_amount_makes_the_range_open_ended(
    make_temp_file, mock_site_context
) -> None:
    closed = """---
content_type: COURSE
title: Opening Range Course
uuid: aaaaaaaa-bbbb-cccc-dddd-000000000020
price:
  kind: range
  low_amount: "1200.00"
  high_amount: "3000.00"
  currency: ZAR
---
"""
    open_ended = """---
content_type: COURSE
title: Opening Range Course
uuid: aaaaaaaa-bbbb-cccc-dddd-000000000020
price:
  kind: range
  low_amount: "1200.00"
  currency: ZAR
---
"""
    _save(make_temp_file, mock_site_context, closed)
    course = _save(make_temp_file, mock_site_context, open_ended)

    assert course.price_kind == PriceKind.RANGE
    assert course.price_low_amount == Decimal("1200.00")
    assert course.price_high_amount is None


# ---------------------------------------------------------------------------
# Absent price: leaves the stored value; `price: null` clears it
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_absent_price_key_keeps_an_admin_set_price(
    make_temp_file, mock_site_context
) -> None:
    content = """---
content_type: COURSE
title: No Price Key Course
uuid: aaaaaaaa-bbbb-cccc-dddd-000000000011
---
"""
    temp_file = make_temp_file(".md", content)
    (item,) = parse_single_file(temp_file)
    save_course(item, mock_site_context, temp_file.parent)

    course = Course.objects.get(site=mock_site_context, title="No Price Key Course")
    course.price_kind = PriceKind.FIXED
    course.price_amount = Decimal("500.00")
    course.price_currency = "ZAR"
    course.save()

    temp_file_2 = make_temp_file(".md", content)
    (item_2,) = parse_single_file(temp_file_2)
    save_course(item_2, mock_site_context, temp_file_2.parent)

    course.refresh_from_db()
    assert course.price_kind == PriceKind.FIXED
    assert course.price_amount == Decimal("500.00")


@pytest.mark.django_db
def test_explicit_null_price_clears_all_eight_columns(
    make_temp_file, mock_site_context
) -> None:
    content = """---
content_type: COURSE
title: Null Price Course
uuid: aaaaaaaa-bbbb-cccc-dddd-000000000012
---
"""
    temp_file = make_temp_file(".md", content)
    (item,) = parse_single_file(temp_file)
    save_course(item, mock_site_context, temp_file.parent)

    course = Course.objects.get(site=mock_site_context, title="Null Price Course")
    course.price_kind = PriceKind.FIXED
    course.price_amount = Decimal("500.00")
    course.price_currency = "ZAR"
    course.save()

    null_price_content = """---
content_type: COURSE
title: Null Price Course
uuid: aaaaaaaa-bbbb-cccc-dddd-000000000012
price: null
---
"""
    temp_file_2 = make_temp_file(".md", null_price_content)
    (item_2,) = parse_single_file(temp_file_2)
    save_course(item_2, mock_site_context, temp_file_2.parent)

    course.refresh_from_db()
    assert course.price_kind == ""
    assert course.price_amount is None
    assert course.price_sale_amount is None
    assert course.price_sale_ends_on is None
    assert course.price_low_amount is None
    assert course.price_high_amount is None
    assert course.price_currency == ""
    assert course.price_tax_note == ""


# ---------------------------------------------------------------------------
# Currency resolution
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_blank_currency_takes_default_currency(
    make_temp_file, mock_site_context
) -> None:
    content = """---
content_type: COURSE
title: Default Currency Save Course
price:
  kind: fixed
  amount: "1499.00"
---
"""
    with override_settings(DEFAULT_CURRENCY="ZAR"):
        course = _save(make_temp_file, mock_site_context, content)

    assert course.price_currency == "ZAR"


@pytest.mark.django_db
def test_missing_currency_with_no_default_raises_naming_the_file(
    make_temp_file, mock_site_context
) -> None:
    content = """---
content_type: COURSE
title: No Currency No Default Course
price:
  kind: fixed
  amount: "1499.00"
---
"""
    temp_file = make_temp_file(".md", content)
    (item,) = parse_single_file(temp_file)

    with (
        override_settings(DEFAULT_CURRENCY=None),
        pytest.raises(ContentValidationError) as excinfo,
    ):
        save_course(item, mock_site_context, temp_file.parent)

    assert [p.code for p in excinfo.value.problems] == ["currency_missing"]
    assert str(temp_file) in str(excinfo.value)


# Unit tests for content_save's author-facing image formatting helpers.
#
# No database: both helpers take plain values, and the decisions here are
# constructed by hand rather than run through `optimise_image`.


@pytest.mark.parametrize(
    ("num_bytes", "expected"),
    [
        (0, "0 B"),
        (999, "999 B"),
        (1024, "1.0 KB"),
        (10240, "10 KB"),
        (120832, "118 KB"),
        (421888, "412 KB"),
        (5348147, "5.1 MB"),
        (2147483648, "2.0 GB"),
    ],
    ids=[
        "zero_bytes",
        "just_under_a_kb",
        "exactly_one_kb",
        "ten_kb_no_decimal",
        "118_kb",
        "412_kb",
        "5_point_1_mb",
        "two_gb",
    ],
)
def test_format_bytes_renders_human_readable_size(num_bytes, expected):
    assert _format_bytes(num_bytes) == expected


@pytest.mark.parametrize(
    ("decision", "expected"),
    [
        (
            ImageEncodeDecision(
                status=ImageEncodeStatus.OPTIMISED,
                source_format="JPEG",
                source_size=(4032, 3024),
                data=b"x",
                suffix=".webp",
                mime_type="image/webp",
                lossless=False,
                stored_size=(1600, 1200),
                error=None,
            ),
            "JPEG 4032x3024 -> WebP lossy 1600x1200",
        ),
        (
            ImageEncodeDecision(
                status=ImageEncodeStatus.OPTIMISED,
                source_format="PNG",
                source_size=(1840, 1120),
                data=b"x",
                suffix=".webp",
                mime_type="image/webp",
                lossless=True,
                stored_size=(1600, 974),
                error=None,
            ),
            "PNG 1840x1120 -> WebP lossless 1600x974",
        ),
        (
            ImageEncodeDecision(
                status=ImageEncodeStatus.PASSTHROUGH,
                source_format="SVG",
                source_size=None,
                data=None,
                suffix=None,
                mime_type=None,
                lossless=None,
                stored_size=None,
                error=None,
            ),
            "SVG, passthrough.",
        ),
        (
            ImageEncodeDecision(
                status=ImageEncodeStatus.PASSTHROUGH,
                source_format="GIF",
                source_size=(800, 600),
                data=None,
                suffix=None,
                mime_type=None,
                lossless=None,
                stored_size=None,
                error=None,
            ),
            "GIF 800x600, passthrough.",
        ),
        (
            ImageEncodeDecision(
                status=ImageEncodeStatus.KEPT_SOURCE,
                source_format="PNG",
                source_size=(200, 120),
                data=None,
                suffix=None,
                mime_type=None,
                lossless=None,
                stored_size=None,
                error=None,
            ),
            "PNG 200x120, re-encode not smaller, kept source.",
        ),
        (
            ImageEncodeDecision(
                status=ImageEncodeStatus.UNDECODABLE,
                source_format=None,
                source_size=None,
                data=None,
                suffix=None,
                mime_type=None,
                lossless=None,
                stored_size=None,
                error="ValueError: not enough image data",
            ),
            "could not decode.",
        ),
        (
            ImageEncodeDecision(
                status=ImageEncodeStatus.UNDECODABLE,
                source_format="PNG",
                source_size=(100, 100),
                data=None,
                suffix=None,
                mime_type=None,
                lossless=None,
                stored_size=None,
                error="SyntaxError: broken PNG file",
            ),
            "PNG 100x100, could not decode.",
        ),
    ],
    ids=[
        "optimised_lossy_jpeg",
        "optimised_lossless_png",
        "passthrough_svg_no_dimensions",
        "passthrough_animated_gif_with_dimensions",
        "kept_source_names_the_reason",
        "undecodable_before_format_known",
        "undecodable_after_format_known",
    ],
)
def test_format_image_decision_line_from_decision_alone(decision, expected):
    assert _format_image_decision_line(decision) == expected


# Test UUID handling in content_save.py


def test_preserving_dumper_uses_literal_style_for_html_content():
    """Test that PreservingDumper correctly uses literal block style for multi-line strings with HTML.

    This tests whether the custom YAML dumper properly handles strings containing:
    - Newlines
    - HTML/XML tags with angle brackets
    - Quoted attributes

    The dumper should output these using literal block style (|) not quoted strings.
    """
    # Create content similar to what's in the demo file
    content_with_html = (
        "Considering blah blah, answer the following:\n"
        "<c-picture  \n"
        '   src="../images/graph1.drawio.svg"\n'
        '   alt="Graph example"\n'
        '   title="Example of a graph"\n'
        "   />\n"
        "  Blah blah"
    )

    data = {
        "content_type": "FORM_CONTENT",
        "content": content_with_html,
        "uuid": "9c4265c5-9178-47b8-9a9d-074e69e34a40",
    }

    # Dump using PreservingDumper
    result = yaml.dump(
        data, Dumper=PreservingDumper, default_flow_style=False, allow_unicode=True
    )

    # THE BUG: PreservingDumper should use literal block style (|) for multi-line strings,
    # but it's actually outputting quoted strings with \n escapes instead!
    assert "content: |" in result, (
        f"PreservingDumper should use literal block style (|) for multi-line strings.\n"
        f"Instead it's using quoted strings with \\n escapes.\n"
        f"Got:\n{result}"
    )

    # Should NOT use quoted string format
    assert 'content: "' not in result, (
        f"Content should not use quoted string format.\nGot:\n{result}"
    )

    # HTML tags should appear literally, not escaped
    assert "<c-picture" in result
    assert 'src="../images/graph1.drawio.svg"' in result


@pytest.mark.django_db
def test_form_page_with_uuid_no_duplicates_on_multiple_saves(
    mock_site_context, make_temp_file
):
    """Test that saving a FormPage with same UUID multiple times doesn't create duplicates."""
    form = FormFactory()

    # Create a temporary yaml file for a FormPage without UUID
    yaml_content = {
        "content_type": "FORM_PAGE",
        "title": "Test Form Page",
        "subtitle": "Test Subtitle",
    }
    file_content = "---\n" + yaml.dump(yaml_content)
    temp_file = make_temp_file(suffix=".yaml", content=file_content)

    # Parse and save the first time
    parsed_items = parse_single_file(temp_file)
    assert len(parsed_items) == 1
    item1 = parsed_items[0]

    # Verify no UUID initially
    assert item1.uuid is None

    # Save to database (should create UUID and update file)
    initial_count = FormPage.objects.count()
    page1 = save_form_page(item1, form, mock_site_context, temp_file.parent, order=0)

    assert FormPage.objects.count() == initial_count + 1
    created_uuid = page1.id

    # Verify file was updated with UUID
    with open(temp_file) as f:
        updated_content = yaml.safe_load(f.read().split("---")[1])
        assert "uuid" in updated_content
        assert updated_content["uuid"] == str(created_uuid)

    # Parse the file again (should now have UUID)
    parsed_items2 = parse_single_file(temp_file)
    assert len(parsed_items2) == 1
    item2 = parsed_items2[0]

    # Verify UUID is now present
    assert item2.uuid is not None
    assert item2.uuid == str(created_uuid)

    # Save again (should update, not create new)
    page2 = save_form_page(item2, form, mock_site_context, temp_file.parent, order=0)

    # Assert UUID unchanged and no duplicates
    assert FormPage.objects.count() == initial_count + 1
    assert page2.id == created_uuid

    # Verify file UUID hasn't changed
    with open(temp_file) as f:
        final_content = yaml.safe_load(f.read().split("---")[1])
        assert final_content["uuid"] == str(created_uuid)


@pytest.mark.django_db
def test_saving_form_questions_and_text_adds_uuids_to_file(
    mock_site_context, make_temp_file
):
    """Test that saving form questions and text adds UUIDs to the file."""
    form = FormFactory()

    # Create YAML with form page, question, and text
    original_yaml = """---
content_type: FORM_PAGE
title: Test Page
---
content_type: FORM_QUESTION
question: What is your favorite color?
type: multiple_choice
required: true
options:
  - text: Red
    value: 1
  - text: Blue
    value: 2
---
content_type: FORM_CONTENT
content: This is some instructional text
"""

    temp_file = make_temp_file(suffix=".yaml", content=original_yaml)

    # Parse and save
    parsed = parse_single_file(temp_file)
    assert len(parsed) == 3

    # Verify no UUIDs initially
    assert parsed[0].uuid is None
    assert parsed[1].uuid is None
    assert parsed[2].uuid is None

    # Save to database

    page = save_form_page(parsed[0], form, mock_site_context, temp_file.parent, order=0)
    question, _options, _saved = save_form_question(
        parsed[1], page, mock_site_context, temp_file.parent, order=0
    )
    text = save_form_content(
        parsed[2], page, mock_site_context, temp_file.parent, order=1
    )

    # Read file back
    with open(temp_file) as f:
        result = f.read()

    # Parse sections
    sections = result.split("---")[1:]  # Skip empty first element
    page_data = yaml.safe_load(sections[0])
    question_data = yaml.safe_load(sections[1])
    text_data = yaml.safe_load(sections[2])

    # Verify UUIDs were added
    assert "uuid" in page_data
    assert page_data["uuid"] == str(page.id)

    assert "uuid" in question_data
    assert question_data["uuid"] == str(question.id)

    assert "uuid" in text_data
    assert text_data["uuid"] == str(text.id)

    # Verify original content is preserved
    assert page_data["title"] == "Test Page"
    assert question_data["question"] == "What is your favorite color?"
    assert question_data["type"] == "multiple_choice"
    assert len(question_data["options"]) == 2
    assert text_data["content"] == "This is some instructional text"


@pytest.mark.django_db
def test_saving_form_question_options_saves_uuids_to_file(
    mock_site_context, make_temp_file
):
    """Test that saving a form question with options preserves the options correctly and adds UUID."""
    form = FormFactory()

    # Create YAML with form page and question with options
    original_yaml = """---
content_type: FORM_PAGE
title: Test Page
---
content_type: FORM_QUESTION
question: What is your favorite programming language?
type: multiple_choice
required: true
category: Programming
options:
  - text: Python
    value: 1
  - text: JavaScript
    value: 2
  - text: Rust
    value: 3
"""

    temp_file = make_temp_file(suffix=".yaml", content=original_yaml)

    # Parse and save
    parsed = parse_single_file(temp_file)
    assert len(parsed) == 2

    # Verify no UUIDs initially
    assert parsed[0].uuid is None
    assert parsed[1].uuid is None

    # Save to database
    page = save_form_page(parsed[0], form, mock_site_context, temp_file.parent, order=0)
    question, _options, _saved = save_form_question(
        parsed[1], page, mock_site_context, temp_file.parent, order=0
    )

    # Read file back
    with open(temp_file) as f:
        result = f.read()

    # Parse sections
    sections = result.split("---")[1:]  # Skip empty first element
    # page_data = yaml.safe_load(sections[0])
    question_data = yaml.safe_load(sections[1])

    # Verify UUIDs were added
    # OPTIONS DO HAVE UUIDS
    # Get the options from the database
    from freedom_ls.form_engine.models import QuestionOption

    db_options = list(
        QuestionOption.objects.filter(question=question).order_by("order")
    )

    # Assert each option has the correct UUID matching the database
    assert len(question_data["options"]) == len(db_options)
    for idx, option in enumerate(question_data["options"]):
        assert "uuid" in option
        assert option["uuid"] == str(db_options[idx].id)


@pytest.mark.django_db
def test_yaml_dump_does_not_add_excessive_whitespace(mock_site_context, make_temp_file):
    """Test that yaml.dump doesn't add blank lines when updating multi-document file with UUIDs."""
    form = FormFactory()

    # Create original multi-document YAML with specific compact format
    original_yaml = "---\ncontent_type: FORM_PAGE\ntitle: Test Page\n---\ncontent_type: FORM_CONTENT\ncontent: Some text\n"
    temp_file = make_temp_file(suffix=".yaml", content=original_yaml)

    # Save to add UUIDs
    parsed = parse_single_file(temp_file)
    page = save_form_page(parsed[0], form, mock_site_context, temp_file.parent, order=0)
    save_form_content(parsed[1], page, mock_site_context, temp_file.parent, order=0)

    # Read back
    with open(temp_file) as f:
        result = f.read()

    # Parse to get UUIDs
    sections = result.split("---")[1:]  # Skip empty first element
    section1_data = yaml.safe_load(sections[0])
    section2_data = yaml.safe_load(sections[1])

    # Expected: compact YAML with no blank lines
    expected_result = f"---\ncontent_type: FORM_PAGE\ntitle: Test Page\nuuid: {section1_data['uuid']}\n---\ncontent: Some text\ncontent_type: FORM_CONTENT\nuuid: {section2_data['uuid']}\n"

    assert result == expected_result, (
        f"YAML formatting incorrect.\nExpected:\n{expected_result!r}\nGot:\n{result!r}"
    )


@pytest.mark.django_db
def test_yaml_dump_doesnt_reformat_multi_line_text_fields(
    mock_site_context, make_temp_file
):
    """Test that yaml.dump preserves multi-line text formatting."""
    form = FormFactory()

    # Create YAML with multi-line text field
    original_yaml = """---
content_type: FORM_PAGE
title: Test Page
---
content_type: FORM_CONTENT
content: |
  hello there
  this is a multi-line
  string
"""

    temp_file = make_temp_file(suffix=".yaml", content=original_yaml)

    # Save the content
    parsed = parse_single_file(temp_file)
    page = save_form_page(parsed[0], form, mock_site_context, temp_file.parent, order=0)
    save_form_content(parsed[1], page, mock_site_context, temp_file.parent, order=0)

    # Read back
    with open(temp_file) as f:
        result = f.read()

    # Parse to get UUIDs
    sections = result.split("---")[1:]
    section2_data = yaml.safe_load(sections[1])

    # Verify multi-line text is preserved (using literal block style, not quoted)
    # Accept both | and |- as valid literal block styles
    assert "content: |" in result, (
        f"Multi-line text should use literal block style (|), got:\n{result!r}"
    )

    # Verify the parsed content is correct (multi-line text preserved)
    # Note: |- style strips trailing newline, which is acceptable
    assert (
        section2_data["content"]
        in [
            "hello there\nthis is a multi-line\nstring\n",  # | style (keeps trailing newline)
            "hello there\nthis is a multi-line\nstring",  # |- style (strips trailing newline)
        ]
    ), f"Multi-line text content incorrect: {section2_data['content']!r}"

    # Verify no extra blank lines were added (should have exactly 2 sections)
    assert len([s for s in sections if s.strip()]) == 2, (
        "Should have exactly 2 YAML sections"
    )


@pytest.mark.django_db
def test_yaml_dump_preserves_multi_line_content_with_html_tags(
    mock_site_context, make_temp_file
):
    """Test that yaml.dump preserves multi-line text with HTML/XML tags using literal block style.

    This tests the bug where content with HTML tags gets converted from:
        content: |
          Text here
          <c-picture src="..." />
          More text

    To the incorrect format:
        content: "Text here\\n<c-picture src=\\"...\\" />\\nMore text"
    """
    form = FormFactory()

    # Create YAML with multi-line content containing HTML-like tags
    original_yaml = """---
content_type: FORM_PAGE
title: Test Page
---
content_type: FORM_CONTENT
content: |
  Considering blah blah, answer the following:
  <c-picture
     src="../images/graph1.drawio.svg"
     alt="Graph example"
     title="Example of a graph"
     />
  Blah blah
"""

    temp_file = make_temp_file(suffix=".yaml", content=original_yaml)

    # Save the content
    parsed = parse_single_file(temp_file)
    page = save_form_page(parsed[0], form, mock_site_context, temp_file.parent, order=0)
    save_form_content(parsed[1], page, mock_site_context, temp_file.parent, order=0)

    # Read back
    with open(temp_file) as f:
        result = f.read()

    # Parse to get UUIDs
    sections = result.split("---")[1:]
    section2_data = yaml.safe_load(sections[1])

    # The key assertion: multi-line content with HTML tags should NOT be quoted
    # It should use the literal block style (|)
    assert "content: |" in result, (
        f"Multi-line text with HTML tags should use literal block style (|), "
        f"not quoted strings with \\n escapes.\nGot:\n{result!r}"
    )

    # Verify it does NOT use the incorrect quoted format with \n escapes
    assert 'content: "' not in result, (
        f"Content should not use quoted string format with \\n escapes.\nGot:\n{result!r}"
    )

    # Verify the actual HTML tag is preserved on its own lines, not escaped
    assert "<c-picture" in result, (
        f"HTML tag should be preserved literally, not escaped.\nGot:\n{result!r}"
    )
    assert 'src="../images/graph1.drawio.svg"' in result, (
        f"HTML attributes should be preserved literally.\nGot:\n{result!r}"
    )

    # Verify the parsed content is correct (newlines preserved, not escaped)
    # The content should contain the HTML tag and newlines should be actual newlines, not \n escapes
    assert "Considering blah blah, answer the following:" in section2_data["content"]
    assert "<c-picture" in section2_data["content"]
    assert 'src="../images/graph1.drawio.svg"' in section2_data["content"]
    assert "Blah blah" in section2_data["content"]

    # Most importantly, verify that newlines in the content are real newlines
    # If they were escaped as \n, the parsed content wouldn't have real newlines
    assert "\n" in section2_data["content"], (
        f"Content should contain actual newlines, not escaped \\n sequences.\n"
        f"Got:\n{section2_data['content']!r}"
    )


@pytest.mark.django_db
def test_updating_question_options_preserves_other_sections_multi_line_format(
    mock_site_context, make_temp_file
):
    """Test that adding UUIDs to question options preserves multi-line formatting in other sections.

    This exposes the REAL bug! When update_file_with_option_uuids is called:
    1. It reads the entire file and splits all sections
    2. It strips all sections: `sections = [s.strip() for s in sections]`
    3. It finds the question section and re-dumps it with option UUIDs
    4. It reconstructs the ENTIRE file from the sections list

    The problem: Other sections that have `content: |` multi-line formatting
    are NOT re-dumped, they're just the stripped original text. But when the
    file is reconstructed, those sections are embedded in a fresh yaml.dump()
    of the ENTIRE sections list... NO WAIT, that's not right.

    Actually looking at the code more carefully - it joins the sections as strings,
    not as yaml objects. So the sections that weren't touched should retain their
    format. Unless...

    The bug must be that PreservingDumper is NOT properly preserving multi-line
    strings with special characters like < and >.
    """
    form = FormFactory()

    # Create YAML where question has UUID but options don't, and there's
    # multi-line content in another section
    original_yaml = """---
content_type: FORM_PAGE
title: Test Page
uuid: d5f43271-9465-496d-925d-61118963ad9e
---
content_type: FORM_CONTENT
content: |
  Considering blah blah, answer the following:
  <c-picture
     src="../images/graph1.drawio.svg"
     alt="Graph example"
     title="Example of a graph"
     />
  Blah blah
uuid: 9c4265c5-9178-47b8-9a9d-074e69e34a40
---
content_type: FORM_QUESTION
question: What is your answer?
type: multiple_choice
required: true
uuid: 5e8405d4-2333-49cb-b4fd-9406d3f64b9c
options:
  - text: Option A
    value: a
  - text: Option B
    value: b
"""

    temp_file = make_temp_file(suffix=".yaml", content=original_yaml)

    # Parse
    parsed = parse_single_file(temp_file)
    assert len(parsed) == 3

    # All have UUIDs except the options
    assert parsed[0].uuid == "d5f43271-9465-496d-925d-61118963ad9e"
    assert parsed[1].uuid == "9c4265c5-9178-47b8-9a9d-074e69e34a40"
    assert parsed[2].uuid == "5e8405d4-2333-49cb-b4fd-9406d3f64b9c"
    assert all(opt.uuid is None for opt in parsed[2].options)

    # Save to database - the question has UUID but options don't,
    # so update_file_with_option_uuids will be called
    page = save_form_page(parsed[0], form, mock_site_context, temp_file.parent, order=0)
    save_form_content(parsed[1], page, mock_site_context, temp_file.parent, order=0)
    save_form_question(parsed[2], page, mock_site_context, temp_file.parent, order=1)

    # Read the file back
    with open(temp_file) as f:
        result = f.read()

    # THE BUG: The FormContent section should STILL have literal block style
    assert "content: |" in result, (
        f"Multi-line text with HTML tags should use literal block style (|), "
        f"but got quoted strings with \\n escapes instead.\nGot:\n{result!r}"
    )

    # Verify it does NOT use the incorrect quoted format with \n escapes
    assert 'content: "' not in result, (
        f"Content should not use quoted string format with \\n escapes.\nGot:\n{result!r}"
    )

    # Verify the actual HTML tag is preserved on its own lines, not escaped
    assert "<c-picture" in result, (
        f"HTML tag should be preserved literally, not escaped.\nGot:\n{result!r}"
    )
    assert 'src="../images/graph1.drawio.svg"' in result, (
        f"HTML attributes should be preserved literally.\nGot:\n{result!r}"
    )


def test_markdown_translate_shorthand_with_title_emits_title_attr():
    """markdown_translate converts ![[file|text]] to c-picture with a title attr, no caption."""
    result = markdown_translate("![[graph.png | Example of a graph]]")
    assert 'title="Example of a graph"' in result
    assert "caption=" not in result
    assert '<c-picture src="graph.png"' in result


def test_markdown_translate_shorthand_without_title_emits_no_title_attr():
    """markdown_translate converts ![[file]] to c-picture without a title attribute."""
    result = markdown_translate("![[graph.png]]")
    assert "caption=" not in result
    assert "title=" not in result
    assert '<c-picture src="graph.png"' in result


def test_markdown_translate_strips_whitespace_around_title():
    """markdown_translate trims whitespace from the title slot."""
    result = markdown_translate("![[graph.png |  Some title  ]]")
    assert 'title="Some title"' in result


# Tests for Form.submit_on_exit schema (content-loading) validation.


def _write_quiz_course(course_dir: Path, *, submit_on_exit_line: str) -> None:
    """Write a minimal quiz course whose form.md frontmatter optionally carries
    a ``submit_on_exit`` line (``submit_on_exit_line`` is inserted verbatim
    before the closing ``---``; pass "" to omit the key entirely)."""
    course_dir.mkdir()
    (course_dir / "course.md").write_text("""---
content_type: COURSE
title: Submit On Exit Course
description: A test course
uuid: aaaaaaaa-0000-0000-0000-000000000001
---
""")

    quiz_dir = course_dir / "1. quiz"
    quiz_dir.mkdir()
    (quiz_dir / "form.md").write_text(f"""---
content_type: FORM
strategy: QUIZ
title: Submit On Exit Quiz
uuid: aaaaaaaa-0000-0000-0000-000000000002
quiz_show_incorrect: true
quiz_pass_percentage: 70
quiz_pass_percentage: 70
{submit_on_exit_line}---
""")
    (quiz_dir / "1. page.yaml").write_text("""---
content_type: FORM_PAGE
title: Page 1
uuid: aaaaaaaa-0000-0000-0000-000000000003
---
question: Test question?
type: multiple_choice
required: true
options:
  - text: Option 1
    value: opt1
    uuid: aaaaaaaa-0000-0000-0000-000000000004
  - text: Option 2
    value: opt2
    uuid: aaaaaaaa-0000-0000-0000-000000000005
uuid: aaaaaaaa-0000-0000-0000-000000000006
""")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("submit_on_exit_line", "expected"),
    [
        pytest.param("submit_on_exit: true\n", True, id="explicit_true"),
        pytest.param("", False, id="absent_defaults_to_false"),
    ],
)
def test_schema_submit_on_exit_loads_from_frontmatter(
    site, mock_site_context, submit_on_exit_line, expected
):
    """A form.md's submit_on_exit frontmatter loads onto Form.submit_on_exit,
    defaulting to False when the key is absent."""
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "test_course"
        _write_quiz_course(course_dir, submit_on_exit_line=submit_on_exit_line)
        save_content_to_db(course_dir, site.name)

    form = Form.objects.get(title="Submit On Exit Quiz", site=site)
    assert form.submit_on_exit is expected


test_data = [
    (
        "tutorial/02-understanding-the-graph-commits-and-checkout.md",
        "images/graph1.drawio.svg",
        "tutorial/images/graph1.drawio.svg",
    ),
    (
        "functionality_demo_course/3. quiz/1. page.yaml",
        "../images/graph1.drawio.svg",
        "functionality_demo_course/images/graph1.drawio.svg",
    ),
]


@pytest.mark.django_db
@pytest.mark.parametrize(("self_path", "other_path", "result"), test_data)
def test_all(self_path, other_path, result, mock_site_context):
    form: Form = FormFactory(title="Test Form")
    form.file_path = self_path
    form.save()

    expected = form.calculate_path_from_root(other_path)
    assert expected == result


# How `tags` is read off a content file, and what a reimport does to it.


_TOPIC_UUID = "11111111-1111-4111-8111-111111111111"


def _topic_file(make_temp_file, tags_line: str):
    return make_temp_file(
        suffix=".md",
        content=(
            "---\n"
            "content_type: TOPIC\n"
            "title: Reimported Topic\n"
            f"uuid: {_TOPIC_UUID}\n"
            f"{tags_line}"
            "---\n"
        ),
    )


def _import(path, site):
    return save_topic(parse_single_file(path)[0], site, path.parent)


@pytest.mark.django_db
def test_reimport_without_a_tags_key_keeps_the_stored_tags(
    site, mock_site_context, make_temp_file
):
    """A file that says nothing about tags must not clear them, as with meta."""
    path = _topic_file(make_temp_file, tags_line="")
    topic = _import(path, site)
    Topic.objects.filter(pk=topic.pk).update(tags=["curated-in-the-admin"])

    reimported = _import(path, site)

    assert reimported.tags == ["curated-in-the-admin"]


@pytest.mark.django_db
def test_reimport_with_an_empty_tags_key_clears_the_stored_tags(
    site, mock_site_context, make_temp_file
):
    """An explicit empty list is how a file says "this has no tags"."""
    path = _topic_file(make_temp_file, tags_line="tags: []\n")
    topic = _import(path, site)
    Topic.objects.filter(pk=topic.pk).update(tags=["curated-in-the-admin"])

    reimported = _import(path, site)

    assert reimported.tags == []


@pytest.mark.django_db
def test_reimport_replaces_the_stored_tags_with_the_files_own(
    site, mock_site_context, make_temp_file
):
    """A file listing tags is authoritative over whatever the admin curated."""
    path = _topic_file(make_temp_file, tags_line="tags: [python, advanced]\n")
    topic = _import(path, site)
    Topic.objects.filter(pk=topic.pk).update(tags=["curated-in-the-admin"])

    reimported = _import(path, site)

    assert reimported.tags == ["python", "advanced"]


# ---------------------------------------------------------------------------
# Due date defaults and the course time limit
# ---------------------------------------------------------------------------

_TIMED_TOPIC_UUID = "20000000-0000-0000-0000-000000000021"
_PART_A_UUID = "20000000-0000-0000-0000-000000000022"
_PART_B_UUID = "20000000-0000-0000-0000-000000000023"


def _write_timed_course(course_dir: Path, topic_front_matter: str) -> None:
    """A course with two parts that both place the same topic file."""
    course_dir.mkdir()
    shared = course_dir / "shared.md"
    shared.write_text(f"""---
content_type: TOPIC
title: Shared topic
uuid: {_TIMED_TOPIC_UUID}
{topic_front_matter}---

Body
""")
    (course_dir / "course.md").write_text(f"""---
content_type: COURSE
title: Timed course
uuid: {COURSE_UUID}
time_limit_days: 60
children:
  - path: part-a/part.yaml
  - path: part-b/part.yaml
---
""")
    for name, part_uuid in (("part-a", _PART_A_UUID), ("part-b", _PART_B_UUID)):
        part_dir = course_dir / name
        part_dir.mkdir()
        (part_dir / "part.yaml").write_text(f"""---
content_type: COURSE_PART
title: {name}
uuid: {part_uuid}
children:
  - path: ../shared.md
""")


def _shared_topic_items() -> list[ContentCollectionItem]:
    topic = Topic.objects.get(id=_TIMED_TOPIC_UUID)
    return list(ContentCollectionItem.objects.filter(child_id=topic.id))


@pytest.mark.django_db
def test_due_columns_land_on_every_collection_item_of_a_file(site, mock_site_context):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "timed"
        _write_timed_course(
            course_dir, 'due_days_after_registration: 14\ndue_time: "17:00"\n'
        )

        save_content_to_db(course_dir, site.name)

        items = _shared_topic_items()
        assert len(items) == 2
        for item in items:
            assert item.due_days_after_registration == 14
            assert item.due_time == time(17, 0)
            assert item.due_date is None


@pytest.mark.django_db
def test_removing_the_due_fields_clears_the_columns_on_the_next_sync(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "timed"
        _write_timed_course(course_dir, "due_date: 2026-03-14\n")
        save_content_to_db(course_dir, site.name)
        assert {item.due_date for item in _shared_topic_items()} == {date(2026, 3, 14)}

        _write_timed_course_topic_only(course_dir, "")
        save_content_to_db(course_dir, site.name)

        for item in _shared_topic_items():
            assert item.due_date is None
            assert item.due_time is None
            assert item.due_days_after_registration is None


def _write_timed_course_topic_only(course_dir: Path, topic_front_matter: str) -> None:
    (course_dir / "shared.md").write_text(f"""---
content_type: TOPIC
title: Shared topic
uuid: {_TIMED_TOPIC_UUID}
{topic_front_matter}---

Body
""")


def _write_course_with_entry_dates(
    course_dir: Path, course_entry: str, part_entry: str, topic_front_matter: str
) -> None:
    """A course whose own entry and whose part's entry both place shared.md; the entry
    lines are written under their `- path:` line. An existing directory is rewritten."""
    shutil.rmtree(course_dir, ignore_errors=True)
    _write_timed_course(course_dir, topic_front_matter)
    (course_dir / "course.md").write_text(f"""---
content_type: COURSE
title: Timed course
uuid: {COURSE_UUID}
children:
  - path: part-a/part.yaml
  - path: shared.md
{course_entry}---
""")
    (course_dir / "part-a" / "part.yaml").write_text(f"""---
content_type: COURSE_PART
title: part-a
uuid: {_PART_A_UUID}
children:
  - path: ../shared.md
{part_entry}""")
    (course_dir / "part-b").joinpath("part.yaml").unlink()
    (course_dir / "part-b").rmdir()


def _item_in(collection: Course | CoursePart) -> ContentCollectionItem:
    item: ContentCollectionItem = ContentCollectionItem.objects.get(
        collection_id=collection.id, child_id=_TIMED_TOPIC_UUID
    )
    return item


FILE_DATES = 'due_days_after_registration: 14\ndue_time: "17:00"\n'


@pytest.mark.django_db
def test_a_course_entry_sets_its_own_placement_and_leaves_the_part_placement(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "timed"
        _write_course_with_entry_dates(
            course_dir, "    due_date: 2026-05-01\n", "", FILE_DATES
        )

        save_content_to_db(course_dir, site.name)

        course_row = _item_in(Course.objects.get(id=COURSE_UUID))
        part_row = _item_in(CoursePart.objects.get(id=_PART_A_UUID))
        assert course_row.due_date == date(2026, 5, 1)
        assert course_row.due_days_after_registration is None
        assert part_row.due_days_after_registration == 14
        assert part_row.due_time == time(17, 0)


@pytest.mark.django_db
def test_a_part_entry_beats_the_child_file_value(site, mock_site_context):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "timed"
        _write_course_with_entry_dates(
            course_dir, "", "    due_date: 2026-06-01\n", FILE_DATES
        )

        save_content_to_db(course_dir, site.name)

        part_row = _item_in(CoursePart.objects.get(id=_PART_A_UUID))
        assert part_row.due_date == date(2026, 6, 1)
        assert part_row.due_days_after_registration is None


@pytest.mark.django_db
def test_an_entry_offset_is_not_given_the_child_files_time_of_day(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "timed"
        _write_course_with_entry_dates(
            course_dir, "    due_days_after_registration: 3\n", "", FILE_DATES
        )

        save_content_to_db(course_dir, site.name)

        course_row = _item_in(Course.objects.get(id=COURSE_UUID))
        assert course_row.due_days_after_registration == 3
        assert course_row.due_time is None


@pytest.mark.django_db
def test_no_due_date_on_an_entry_writes_the_flag_and_clears_the_columns(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "timed"
        _write_course_with_entry_dates(
            course_dir, "    no_due_date: true\n", "", FILE_DATES
        )

        save_content_to_db(course_dir, site.name)

        course_row = _item_in(Course.objects.get(id=COURSE_UUID))
        assert course_row.no_due_date is True
        assert course_row.due_days_after_registration is None
        assert course_row.due_time is None


@pytest.mark.django_db
def test_removing_an_entrys_keys_restores_the_file_value_and_clears_the_flag(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "timed"
        _write_course_with_entry_dates(
            course_dir, "    no_due_date: true\n", "", FILE_DATES
        )
        save_content_to_db(course_dir, site.name)

        _write_course_with_entry_dates(course_dir, "", "", FILE_DATES)
        save_content_to_db(course_dir, site.name)

        course_row = _item_in(Course.objects.get(id=COURSE_UUID))
        assert course_row.no_due_date is False
        assert course_row.due_days_after_registration == 14
        assert course_row.due_time == time(17, 0)


@pytest.mark.django_db
def test_an_auto_discovered_placement_takes_the_file_columns_and_no_flag(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "timed"
        course_dir.mkdir()
        (course_dir / "shared.md").write_text(f"""---
content_type: TOPIC
title: Shared topic
uuid: {_TIMED_TOPIC_UUID}
{FILE_DATES}---

Body
""")
        (course_dir / "course.md").write_text(f"""---
content_type: COURSE
title: Timed course
uuid: {COURSE_UUID}
---
""")

        save_content_to_db(course_dir, site.name)

        course_row = _item_in(Course.objects.get(id=COURSE_UUID))
        assert course_row.no_due_date is False
        assert course_row.due_days_after_registration == 14
        assert course_row.due_time == time(17, 0)


@pytest.mark.django_db
def test_a_form_file_sets_its_collection_item_columns(site, mock_site_context):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "timed_form"
        course_dir.mkdir()
        form_dir = course_dir / "1. survey"
        form_dir.mkdir()
        (form_dir / "form.md").write_text("""---
content_type: FORM
strategy: UNSCORED
title: Survey
uuid: 20000000-0000-0000-0000-000000000031
due_days_after_registration: 30
---
""")
        (form_dir / "1. page.yaml").write_text("""---
content_type: FORM_PAGE
title: Page
uuid: 20000000-0000-0000-0000-000000000032
---
question: Name?
type: short_text
uuid: 20000000-0000-0000-0000-000000000033
""")
        (course_dir / "course.md").write_text(f"""---
content_type: COURSE
title: Survey course
uuid: {COURSE_UUID}
---
""")

        save_content_to_db(course_dir, site.name)

        form = Form.objects.get(title="Survey")
        (item,) = ContentCollectionItem.objects.filter(child_id=form.id)
        assert item.due_days_after_registration == 30


@pytest.mark.django_db
def test_time_limit_days_saves_and_an_absent_key_leaves_it_null(
    make_temp_file, mock_site_context
) -> None:
    timed = _save(
        make_temp_file,
        mock_site_context,
        "---\ncontent_type: COURSE\ntitle: Timed\ntime_limit_days: 90\n---\n",
    )
    untimed = _save(
        make_temp_file,
        mock_site_context,
        "---\ncontent_type: COURSE\ntitle: Untimed\n---\n",
    )

    assert timed.time_limit_days == 90
    assert untimed.time_limit_days is None


@pytest.mark.django_db
def test_removing_time_limit_days_clears_it_on_the_next_load(
    make_temp_file, mock_site_context
) -> None:
    timed = _save(
        make_temp_file,
        mock_site_context,
        "---\ncontent_type: COURSE\ntitle: Timed\ntime_limit_days: 90\n---\n",
    )

    reloaded = _save(
        make_temp_file,
        mock_site_context,
        f"---\ncontent_type: COURSE\ntitle: Timed\nuuid: {timed.id}\n---\n",
    )

    assert reloaded.pk == timed.pk
    assert reloaded.time_limit_days is None


@pytest.mark.django_db
def test_a_topic_file_with_due_fields_saves_without_a_topic_column(
    make_temp_file, mock_site_context
) -> None:
    temp_file = make_temp_file(
        ".md",
        "---\ncontent_type: TOPIC\ntitle: Dated\ndue_date: 2026-03-14\n---\n\nBody\n",
    )
    (item,) = parse_single_file(temp_file)

    topic = save_topic(item, mock_site_context, temp_file.parent)

    assert topic.title == "Dated"


@pytest.mark.django_db
def test_organisation_slugs_resolve_to_the_sites_organisations(site, mock_site_context):
    alpha = OrganisationFactory(name="Alpha", slug="alpha")
    beta = OrganisationFactory(name="Beta", slug="beta")
    OrganisationFactory(name="Gamma", slug="gamma")
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        write_organisation_course(
            repo_dir, "organisations:\n  - alpha\n  - beta\naudience: public\n"
        )

        save_content_to_db(repo_dir, site.name)

    course = Course.objects.get(site=site, title="Org Course")
    assert set(course.organisations.all()) == {alpha, beta}
    assert course.audience == "public"


@pytest.mark.django_db
def test_unknown_organisation_slug_fails_naming_slug_file_and_valid_slugs(
    site, mock_site_context
):
    OrganisationFactory(name="Alpha", slug="alpha")
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        write_organisation_course(repo_dir, "organisations:\n  - nope\n")

        with pytest.raises(ContentValidationError) as excinfo:
            save_content_to_db(repo_dir, site.name)

    assert [p.code for p in excinfo.value.problems] == ["unknown_organisation"]
    message = str(excinfo.value)
    assert "nope" in message
    assert "course.md" in message
    assert "alpha" in message


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("frontmatter", "field"),
    [
        ("organisations:\n  - harbour-college\n", "organisations"),
        (
            "organisations:\n  - alpha\nshared_with:\n  - harbour-college\n",
            "shared_with",
        ),
    ],
)
def test_unknown_organisation_slug_creates_the_organisation_when_debug_is_on(
    site, mock_site_context, settings, frontmatter: str, field: str
):
    settings.DEBUG = True
    OrganisationFactory(name="Alpha", slug="alpha")
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        write_organisation_course(repo_dir, frontmatter)

        save_content_to_db(repo_dir, site.name)

    created = Organisation._base_manager.get(site=site, slug="harbour-college")
    course = Course.objects.get(site=site, title="Org Course")
    assert created.name == "Harbour College"
    assert created in getattr(course, field).all()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("slug", "name"),
    [
        ("harbour-college", "Harbour College"),
        ("north_campus", "North Campus"),
        ("o-neil-2nd", "O Neil 2nd"),
    ],
)
def test_created_organisation_name_is_the_slug_with_each_word_capitalised(
    site, mock_site_context, settings, slug: str, name: str
):
    settings.DEBUG = True
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        write_organisation_course(repo_dir, f"organisations:\n  - {slug}\n")

        save_content_to_db(repo_dir, site.name)

    assert Organisation._base_manager.get(site=site, slug=slug).name == name


@pytest.mark.django_db
def test_derived_name_held_by_another_organisation_is_refused(
    site, mock_site_context, settings
):
    settings.DEBUG = True
    OrganisationFactory(name="Harbour College", slug="harbour")
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        write_organisation_course(repo_dir, "organisations:\n  - harbour-college\n")

        with pytest.raises(SaveRefusal) as excinfo:
            save_content_to_db(repo_dir, site.name)

    assert excinfo.value.code == "organisation_name_taken"
    message = str(excinfo.value)
    assert "harbour-college" in message
    assert "course.md" in message
    assert "Harbour College" in message
    assert "harbour)" in message


@pytest.mark.django_db
def test_organisation_created_before_a_later_failure_is_rolled_back(
    site, mock_site_context, settings
):
    settings.DEBUG = True
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        write_organisation_course(repo_dir, "organisations:\n  - harbour-college\n")
        second_dir = repo_dir / "second_course"
        second_dir.mkdir()
        (second_dir / "course.md").write_text(
            "---\ncontent_type: COURSE\ntitle: Second Course\n"
            "uuid: 70000000-0000-0000-0000-000000000002\n"
            "organisations:\n  - harbour_college\n---\n"
        )

        with pytest.raises(SaveRefusal) as excinfo:
            save_content_to_db(repo_dir, site.name)

    assert excinfo.value.code == "organisation_name_taken"

    assert not Organisation._base_manager.filter(
        site=site, slug__in=["harbour-college", "harbour_college"]
    ).exists()


@pytest.mark.django_db
def test_existing_organisation_slug_is_linked_without_creating_another(
    site, mock_site_context, settings
):
    settings.DEBUG = True
    existing = OrganisationFactory(name="Some Other Name", slug="harbour-college")
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        write_organisation_course(repo_dir, "organisations:\n  - harbour-college\n")

        save_content_to_db(repo_dir, site.name)

    course = Course.objects.get(site=site, title="Org Course")
    assert list(course.organisations.all()) == [existing]
    assert not Organisation._base_manager.filter(
        site=site, name="Harbour College"
    ).exists()


@pytest.mark.django_db
def test_reloading_with_the_organisations_key_removed_clears_the_links(
    site, mock_site_context
):
    OrganisationFactory(name="Alpha", slug="alpha")
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        course_file = write_organisation_course(repo_dir, "organisations:\n  - alpha\n")
        save_content_to_db(repo_dir, site.name)
        course = Course.objects.get(site=site, title="Org Course")
        assert course.organisations.count() == 1

        course_file.write_text("""---
content_type: COURSE
title: Org Course
uuid: 70000000-0000-0000-0000-000000000001
---
""")
        save_content_to_db(repo_dir, site.name)

    assert course.organisations.count() == 0


@pytest.mark.django_db
def test_shared_with_slugs_resolve_to_the_sites_organisations(site, mock_site_context):
    OrganisationFactory(name="Alpha", slug="alpha")
    beta = OrganisationFactory(name="Beta", slug="beta")
    OrganisationFactory(name="Gamma", slug="gamma")
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        write_organisation_course(
            repo_dir, "organisations:\n  - alpha\nshared_with:\n  - beta\n"
        )

        save_content_to_db(repo_dir, site.name)

    course = Course.objects.get(site=site, title="Org Course")
    assert set(course.shared_with.all()) == {beta}


@pytest.mark.django_db
def test_unknown_shared_with_slug_fails_naming_key_slug_file_and_valid_slugs(
    site, mock_site_context
):
    OrganisationFactory(name="Alpha", slug="alpha")
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        write_organisation_course(
            repo_dir, "organisations:\n  - alpha\nshared_with:\n  - nope\n"
        )

        with pytest.raises(ContentValidationError) as excinfo:
            save_content_to_db(repo_dir, site.name)

    assert [p.code for p in excinfo.value.problems] == ["unknown_organisation"]
    message = str(excinfo.value)
    assert "shared_with" in message
    assert "nope" in message
    assert "course.md" in message
    assert "alpha" in message


@pytest.mark.django_db
def test_shared_with_slug_of_another_sites_organisation_fails(site, mock_site_context):
    OrganisationFactory(name="Alpha", slug="alpha")
    OrganisationFactory(name="Elsewhere", slug="elsewhere", site=SiteFactory())
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        write_organisation_course(
            repo_dir, "organisations:\n  - alpha\nshared_with:\n  - elsewhere\n"
        )

        with pytest.raises(ContentValidationError) as excinfo:
            save_content_to_db(repo_dir, site.name)

    assert [p.code for p in excinfo.value.problems] == ["unknown_organisation"]
    message = str(excinfo.value)
    assert "shared_with" in message
    assert "elsewhere" in message


@pytest.mark.django_db
def test_reloading_with_a_shared_with_entry_removed_drops_that_share(
    site, mock_site_context
):
    OrganisationFactory(name="Alpha", slug="alpha")
    beta = OrganisationFactory(name="Beta", slug="beta")
    OrganisationFactory(name="Gamma", slug="gamma")
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        course_file = write_organisation_course(
            repo_dir,
            "organisations:\n  - alpha\nshared_with:\n  - beta\n  - gamma\n",
        )
        save_content_to_db(repo_dir, site.name)
        course = Course.objects.get(site=site, title="Org Course")
        course_file.write_text("""---
content_type: COURSE
title: Org Course
uuid: 70000000-0000-0000-0000-000000000001
organisations:
  - alpha
shared_with:
  - beta
---
""")
        save_content_to_db(repo_dir, site.name)

    assert set(course.shared_with.all()) == {beta}


@pytest.mark.django_db
def test_reloading_with_the_shared_with_key_removed_clears_every_share(
    site, mock_site_context
):
    OrganisationFactory(name="Alpha", slug="alpha")
    OrganisationFactory(name="Beta", slug="beta")
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        course_file = write_organisation_course(
            repo_dir, "organisations:\n  - alpha\nshared_with:\n  - beta\n"
        )
        save_content_to_db(repo_dir, site.name)
        course = Course.objects.get(site=site, title="Org Course")
        assert course.shared_with.count() == 1
        course_file.write_text("""---
content_type: COURSE
title: Org Course
uuid: 70000000-0000-0000-0000-000000000001
organisations:
  - alpha
---
""")
        save_content_to_db(repo_dir, site.name)

    assert course.shared_with.count() == 0


@pytest.mark.django_db
def test_a_course_without_the_keys_defaults_to_organisation_learners(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_dir = Path(tmpdir)
        write_organisation_course(repo_dir)

        save_content_to_db(repo_dir, site.name)

    course = Course.objects.get(site=site, title="Org Course")
    assert course.audience == "organisation_learners"
    assert course.organisations.count() == 0


def _write_course_with_dated_entries(course_dir: Path, entries: dict[str, str]) -> None:
    """A course whose children are the given files, each entry carrying a due offset.

    The values are the full text of each child file.
    """
    course_dir.mkdir()
    for name, text in entries.items():
        (course_dir / name).write_text(text)
    lines = "".join(
        f"  - path: {name}\n    due_days_after_registration: 3\n" for name in entries
    )
    (course_dir / "course.md").write_text(
        f"---\ncontent_type: COURSE\ntitle: Dated course\nuuid: {COURSE_UUID}\n"
        f"children:\n{lines}---\n"
    )


def _run_content_save(course_dir: Path, site: Site) -> None:
    """The whole command, which validates before it writes anything.

    The command loads only committed content, so the tree is committed first.
    """
    init_repo(course_dir)
    commit_all(course_dir)
    drop_ambient_request()
    call_command("content_save", str(course_dir), site.name)


_ACTIVITY_FILE = "---\ncontent_type: ACTIVITY\ntitle: An Activity\n---\nBody\n"
_ARTICLE_FILE = "---\ncontent_type: ARTICLE\ntitle: An Article\npublished_on: 2026-01-02\n---\nBody\n"
_PART_FILE = "---\ncontent_type: COURSE_PART\ntitle: A Part\n---\n"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("filename", "text"),
    [
        ("activity.md", _ACTIVITY_FILE),
        ("article.md", _ARTICLE_FILE),
        ("part.yaml", _PART_FILE),
    ],
)
def test_a_due_key_on_a_non_topic_non_form_entry_fails_the_load_and_writes_nothing(
    site, mock_site_context, filename: str, text: str
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "dated"
        _write_course_with_dated_entries(course_dir, {filename: text})

        with pytest.raises(ContentValidationError) as exc_info:
            _run_content_save(course_dir, site)

    assert [p.code for p in exc_info.value.problems] == ["due_date_on_wrong_type"]
    assert filename in str(exc_info.value)
    assert ContentCollectionItem.objects.count() == 0


@pytest.mark.django_db
def test_two_bad_entries_fail_the_load_with_one_error_listing_both(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "dated"
        _write_course_with_dated_entries(
            course_dir, {"activity.md": _ACTIVITY_FILE, "article.md": _ARTICLE_FILE}
        )

        with pytest.raises(ContentValidationError) as exc_info:
            _run_content_save(course_dir, site)

    assert [p.code for p in exc_info.value.problems] == ["due_date_on_wrong_type"] * 2
    assert "activity.md" in str(exc_info.value)
    assert "article.md" in str(exc_info.value)


_INTRO_UUID = "20000000-0000-0000-0000-000000000041"
_SECOND_UUID = "20000000-0000-0000-0000-000000000042"
_OTHER_COURSE_UUID = "20000000-0000-0000-0000-000000000002"
_NESTED_PART_UUID = "20000000-0000-0000-0000-000000000043"


def _write_nested_course(course_dir: Path, nested: str) -> None:
    """A course placing one part, whose part.yaml lists two topics and the shared topic
    one directory up. `nested` is the course entry's children: block, indented to sit
    under the part's `- path:` line."""
    shutil.rmtree(course_dir, ignore_errors=True)
    part_dir = course_dir / "part"
    part_dir.mkdir(parents=True)
    for directory, name, topic_uuid in (
        (part_dir, "intro", _INTRO_UUID),
        (part_dir, "second", _SECOND_UUID),
        (course_dir, "shared", _TIMED_TOPIC_UUID),
    ):
        (directory / f"{name}.md").write_text(f"""---
content_type: TOPIC
title: {name}
uuid: {topic_uuid}
---

Body
""")
    (part_dir / "part.yaml").write_text(f"""---
content_type: COURSE_PART
title: Part
uuid: {_NESTED_PART_UUID}
children:
  - path: intro.md
  - path: second.md
  - path: ../shared.md
""")
    (course_dir / "course.md").write_text(f"""---
content_type: COURSE
title: Nested course
uuid: {COURSE_UUID}
children:
  - path: part/part.yaml
{nested}---
""")


NESTED_BOTH = """    children:
      - path: intro.md
        due_date: 2026-05-01
        due_time: "09:30"
      - path: second.md
        no_due_date: true
"""
NESTED_INTRO_ONLY = """    children:
      - path: intro.md
        due_days_after_registration: 7
"""


def _part_placement() -> ContentCollectionItem:
    placement: ContentCollectionItem = ContentCollectionItem.objects.get(
        collection_id=COURSE_UUID, child_id=_NESTED_PART_UUID
    )
    return placement


def _child_due_dates() -> dict[str, CoursePartChildDueDate]:
    return {
        value.collection_item.child.title: value
        for value in CoursePartChildDueDate.objects.select_related("collection_item")
    }


@pytest.mark.django_db
def test_a_nested_list_writes_one_row_per_named_child(site, mock_site_context):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "nested"
        _write_nested_course(course_dir, NESTED_BOTH)

        save_content_to_db(course_dir, site.name)

        values = _child_due_dates()
        assert set(values) == {"intro", "second"}
        intro = values["intro"]
        assert intro.part_collection_item == _part_placement()
        assert intro.site == site
        assert intro.due_date == date(2026, 5, 1)
        assert intro.due_time == time(9, 30)
        assert intro.due_days_after_registration is None
        assert intro.no_due_date is False
        assert values["second"].no_due_date is True


@pytest.mark.django_db
def test_a_nested_path_reaching_up_a_directory_names_the_same_child(
    site, mock_site_context
):
    nested = """    children:
      - path: ../shared.md
        due_days_after_registration: 2
"""
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "nested"
        _write_nested_course(course_dir, nested)

        save_content_to_db(course_dir, site.name)

        (value,) = CoursePartChildDueDate.objects.all()
        assert value.collection_item.child_id == uuid.UUID(_TIMED_TOPIC_UUID)
        assert value.collection_item.collection_id == uuid.UUID(_NESTED_PART_UUID)


@pytest.mark.django_db
def test_dropping_one_nested_entry_deletes_that_row_and_keeps_the_other(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "nested"
        _write_nested_course(course_dir, NESTED_BOTH)
        save_content_to_db(course_dir, site.name)

        _write_nested_course(course_dir, NESTED_INTRO_ONLY)
        save_content_to_db(course_dir, site.name)

        values = _child_due_dates()
        assert set(values) == {"intro"}
        assert values["intro"].due_days_after_registration == 7
        assert values["intro"].due_date is None


@pytest.mark.django_db
def test_dropping_the_whole_nested_list_deletes_both_rows(site, mock_site_context):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "nested"
        _write_nested_course(course_dir, NESTED_BOTH)
        save_content_to_db(course_dir, site.name)

        _write_nested_course(course_dir, "")
        save_content_to_db(course_dir, site.name)

        assert CoursePartChildDueDate.objects.count() == 0


@pytest.mark.django_db
def test_a_course_that_stops_placing_the_part_loses_its_child_rows(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "nested"
        _write_nested_course(course_dir, NESTED_BOTH)
        save_content_to_db(course_dir, site.name)
        stale_placement = _part_placement()

        (course_dir / "course.md").write_text(f"""---
content_type: COURSE
title: Nested course
uuid: {COURSE_UUID}
children:
  - path: shared.md
---
""")
        save_content_to_db(course_dir, site.name)

        # The sync keeps the placement row it no longer names; its values must not.
        assert ContentCollectionItem.objects.filter(pk=stale_placement.pk).exists()
        assert CoursePartChildDueDate.objects.count() == 0


@pytest.mark.django_db
def test_a_broken_nested_list_sends_nothing_to_storage(
    site, mock_site_context, monkeypatch
):
    """Called directly, without the command's validate(), as fixtures and downstream
    projects do: the load still checks placements before anything reaches storage."""
    sent: list[Path] = []
    monkeypatch.setattr(
        "freedom_ls.content_engine.management.commands.content_save.save_file_to_db",
        lambda file_path, *args: sent.append(file_path),
    )
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "nested"
        _write_nested_course(
            course_dir,
            "    children:\n      - path: nowhere.md\n        no_due_date: true\n",
        )
        (course_dir / "picture.png").write_bytes(b"")

        with pytest.raises(ContentValidationError) as exc_info:
            save_content_to_db(course_dir, site.name)

    assert [p.code for p in exc_info.value.problems] == ["nested_child_unknown"]
    assert sent == []


@pytest.mark.django_db
def test_resyncing_an_unchanged_nested_list_keeps_the_same_rows(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "nested"
        _write_nested_course(course_dir, NESTED_BOTH)
        save_content_to_db(course_dir, site.name)
        before = set(CoursePartChildDueDate.objects.values_list("pk", flat=True))

        save_content_to_db(course_dir, site.name)

        assert (
            set(CoursePartChildDueDate.objects.values_list("pk", flat=True)) == before
        )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("nested", "code"),
    [
        (
            "    children:\n      - path: nowhere.md\n        no_due_date: true\n",
            "nested_child_unknown",
        ),
        (
            "    children:\n      - path: intro.md\n        no_due_date: true\n"
            "      - path: intro.md\n        no_due_date: true\n",
            "child_repeated",
        ),
    ],
)
def test_a_broken_nested_list_fails_the_load_naming_the_path(
    site, mock_site_context, nested: str, code: str
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "nested"
        _write_nested_course(course_dir, nested)

        with pytest.raises(ContentValidationError) as excinfo:
            _run_content_save(course_dir, site)

    assert [p.code for p in excinfo.value.problems] == [code]
    assert CoursePartChildDueDate.objects.count() == 0


@pytest.mark.django_db
def test_a_course_placing_the_same_part_twice_fails_the_load(site, mock_site_context):
    """Both entries would land on one row, so the second's dates would silently replace
    the first's; the load refuses instead."""
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "nested"
        _write_nested_course(
            course_dir,
            NESTED_INTRO_ONLY + "  - path: part/part.yaml\n    children:\n"
            "      - path: intro.md\n        no_due_date: true\n",
        )

        with pytest.raises(ContentValidationError) as excinfo:
            _run_content_save(course_dir, site)

    assert [p.code for p in excinfo.value.problems] == ["child_repeated"]
    assert "children[1]" in str(excinfo.value)
    assert ContentCollectionItem.objects.count() == 0
    assert CoursePartChildDueDate.objects.count() == 0


@pytest.mark.django_db
def test_a_second_course_placing_the_part_without_a_nested_list_gets_no_rows(
    site, mock_site_context
):
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "nested"
        _write_nested_course(course_dir, NESTED_BOTH)
        (course_dir / "other.md").write_text(f"""---
content_type: COURSE
title: Other course
uuid: {_OTHER_COURSE_UUID}
children:
  - path: part/part.yaml
---
""")

        save_content_to_db(course_dir, site.name)

        owners = set(
            CoursePartChildDueDate.objects.values_list(
                "part_collection_item__collection_id", flat=True
            )
        )
        assert owners == {uuid.UUID(COURSE_UUID)}


_GATE_FORM_UUID = "30000000-0000-0000-0000-000000000001"
_GATE_SOURCE_PAGE_UUID = "30000000-0000-0000-0000-000000000002"
_GATE_SOURCE_QUESTION_UUID = "30000000-0000-0000-0000-000000000003"
_GATE_PAGE_UUID = "30000000-0000-0000-0000-000000000004"
_GATE_QUESTION_UUID = "30000000-0000-0000-0000-000000000005"
_GATE_CONTENT_UUID = "30000000-0000-0000-0000-000000000006"


def _write_gated_form(
    directory: Path,
    *,
    when: str = "",
    slug: str = "employed",
    explanation: str = "",
) -> None:
    """A two-page form whose second page, a question and a text block all name
    the first page's question in `when`. Options carry no uuid, so every call
    followed by an import re-creates them.
    """
    directory.mkdir(exist_ok=True)
    (directory / "form.md").write_text(f"""---
content_type: FORM
strategy: UNSCORED
title: Gated form
uuid: {_GATE_FORM_UUID}
---
""")
    slug_line = f"slug: {slug}\n" if slug else ""
    if explanation:
        slug_line += f"explanation: {explanation}\n"
    (directory / "1. source.yaml").write_text(f"""---
content_type: FORM_PAGE
title: Source
uuid: {_GATE_SOURCE_PAGE_UUID}
---
question: Are you employed?
type: multiple_choice
uuid: {_GATE_SOURCE_QUESTION_UUID}
{slug_line}options:
  - text: "Yes"
    value: "yes"
  - text: "No"
    value: "no"
""")
    when_block = (
        f'when:\n  question: {slug}\n  equals: "yes"\n' if when == "all" else ""
    )
    (directory / "2. gated.yaml").write_text(f"""---
content_type: FORM_PAGE
title: Gated
uuid: {_GATE_PAGE_UUID}
{when_block}---
question: Where do you work?
type: short_text
uuid: {_GATE_QUESTION_UUID}
{when_block}---
content: Thanks for telling us.
uuid: {_GATE_CONTENT_UUID}
{when_block}""")


@pytest.mark.django_db
def test_when_points_each_gated_row_at_the_option_this_import_saved(
    site, mock_site_context, tmp_path
):
    _write_gated_form(tmp_path / "gated", when="all")

    save_content_to_db(tmp_path, site.name)

    yes = QuestionOption.objects.get(
        question_id=_GATE_SOURCE_QUESTION_UUID, value="yes"
    )
    assert FormPage.objects.get(id=_GATE_PAGE_UUID).condition_option == yes
    assert FormQuestion.objects.get(id=_GATE_QUESTION_UUID).condition_option == yes
    assert FormContent.objects.get(id=_GATE_CONTENT_UUID).condition_option == yes


@pytest.mark.django_db
def test_removing_when_clears_the_stored_condition(site, mock_site_context, tmp_path):
    _write_gated_form(tmp_path / "gated", when="all")
    save_content_to_db(tmp_path, site.name)

    _write_gated_form(tmp_path / "gated")
    save_content_to_db(tmp_path, site.name)

    assert FormPage.objects.get(id=_GATE_PAGE_UUID).condition_option is None
    assert FormQuestion.objects.get(id=_GATE_QUESTION_UUID).condition_option is None
    assert FormContent.objects.get(id=_GATE_CONTENT_UUID).condition_option is None


@pytest.mark.django_db
def test_reimporting_the_same_when_follows_options_re_created_without_a_uuid(
    site, mock_site_context, tmp_path
):
    _write_gated_form(tmp_path / "gated", when="all")
    save_content_to_db(tmp_path, site.name)
    first_option_id = FormPage.objects.get(id=_GATE_PAGE_UUID).condition_option_id

    _write_gated_form(tmp_path / "gated", when="all")
    save_content_to_db(tmp_path, site.name)

    page = FormPage.objects.get(id=_GATE_PAGE_UUID)
    assert page.condition_option_id != first_option_id
    assert page.condition_option is not None
    assert page.condition_option.question_id == uuid.UUID(_GATE_SOURCE_QUESTION_UUID)
    assert page.condition_option.value == "yes"


@pytest.mark.django_db
def test_the_question_slug_is_written_and_then_cleared(
    site, mock_site_context, tmp_path
):
    _write_gated_form(tmp_path / "gated")
    save_content_to_db(tmp_path, site.name)
    written = FormQuestion.objects.get(id=_GATE_SOURCE_QUESTION_UUID).slug

    _write_gated_form(tmp_path / "gated", slug="")
    save_content_to_db(tmp_path, site.name)

    assert written == "employed"
    assert FormQuestion.objects.get(id=_GATE_SOURCE_QUESTION_UUID).slug == ""


@pytest.mark.django_db
def test_the_question_explanation_is_written(site, mock_site_context, tmp_path) -> None:
    _write_gated_form(tmp_path / "gated", explanation="Because of **reasons**.")

    save_content_to_db(tmp_path, site.name)

    question = FormQuestion.objects.get(id=_GATE_SOURCE_QUESTION_UUID)
    assert question.explanation == "Because of **reasons**."


@pytest.mark.django_db
def test_removing_the_explanation_clears_it(site, mock_site_context, tmp_path) -> None:
    _write_gated_form(tmp_path / "gated", explanation="Because.")
    save_content_to_db(tmp_path, site.name)

    _write_gated_form(tmp_path / "gated")
    save_content_to_db(tmp_path, site.name)

    assert FormQuestion.objects.get(id=_GATE_SOURCE_QUESTION_UUID).explanation == ""


@pytest.mark.django_db
def test_a_when_naming_no_saved_option_stops_the_import(
    site, mock_site_context, tmp_path
):
    _write_gated_form(tmp_path / "gated", when="all", slug="employed")
    gated = tmp_path / "gated" / "2. gated.yaml"
    gated.write_text(
        gated.read_text().replace("question: employed", "question: nobody")
    )

    with pytest.raises(ValueError, match="nobody = yes"):
        save_content_to_db(tmp_path, site.name)


def test_a_when_block_survives_the_uuid_rewrite_of_its_file(make_temp_file):
    temp_file = make_temp_file(
        ".yaml",
        """---
content_type: FORM_PAGE
title: Gated
---
question: Where do you work?
type: short_text
when:
  question: employed
  equals: "yes"
""",
    )

    update_file_with_uuid(temp_file, uuid.UUID(_GATE_PAGE_UUID))
    parsed = parse_single_file(temp_file)

    assert parsed[0].uuid == _GATE_PAGE_UUID
    assert parsed[1].when is not None
    assert parsed[1].when.question == "employed"
    assert parsed[1].when.literal == "yes"


def _write_part_with_quiz(directory: Path, *, sections_line: str) -> None:
    """A part with one topic and a quiz form beside them. The quiz's single
    question carries `sections_line` verbatim; pass "" to omit the key."""
    quiz_dir = directory / "03. knowledge-check"
    quiz_dir.mkdir(parents=True)
    (directory / "part.yaml").write_text("""---
content_type: COURSE_PART
title: Core Concepts
---
""")
    topic_dir = directory / "01. key-ideas"
    topic_dir.mkdir()
    (topic_dir / "content.md").write_text("""---
content_type: TOPIC
title: Key Ideas
---

Key ideas content
""")
    (quiz_dir / "form.md").write_text("""---
content_type: FORM
strategy: QUIZ
title: Knowledge check
quiz_show_incorrect: true
quiz_pass_percentage: 70
quiz_pass_percentage: 70
---
""")
    (quiz_dir / "1. page.yaml").write_text(f"""---
content_type: FORM_PAGE
title: Page 1
---
question: What is a part?
type: short_text
{sections_line}
""")


def _section_rows() -> tuple[list[str], list[str]]:
    topics = [
        row.topic.title for row in FormQuestionTopic.objects.select_related("topic")
    ]
    parts = [
        row.course_part.title
        for row in FormQuestionCoursePart.objects.select_related("course_part")
    ]
    return topics, parts


@pytest.mark.django_db
def test_a_question_naming_a_topic_stores_it(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_quiz(
        tmp_path, sections_line="sections:\n  - ../01. key-ideas/content.md"
    )

    save_content_to_db(tmp_path, site.name)

    assert _section_rows() == (["Key Ideas"], [])


@pytest.mark.django_db
def test_a_question_naming_a_part_stores_it(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_quiz(tmp_path, sections_line="sections:\n  - ../part.yaml")

    save_content_to_db(tmp_path, site.name)

    assert _section_rows() == ([], ["Core Concepts"])


@pytest.mark.django_db
def test_a_question_naming_a_topic_and_a_part_stores_both(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_quiz(
        tmp_path,
        sections_line="sections:\n  - ../01. key-ideas/content.md\n  - ../part.yaml",
    )

    save_content_to_db(tmp_path, site.name)

    assert _section_rows() == (["Key Ideas"], ["Core Concepts"])


@pytest.mark.django_db
def test_a_question_without_sections_stores_none(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_quiz(tmp_path, sections_line="")

    save_content_to_db(tmp_path, site.name)

    assert FormQuestion.objects.count() == 1
    assert _section_rows() == ([], [])


@pytest.mark.django_db
def test_a_question_naming_a_missing_file_raises_naming_file_question_and_path(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_quiz(tmp_path, sections_line="sections:\n  - ../nowhere.md")

    with pytest.raises(ValueError, match="nowhere") as error:
        save_content_to_db(tmp_path, site.name)

    message = str(error.value)
    assert "1. page.yaml" in message
    assert "What is a part?" in message
    assert "../nowhere.md" in message


@pytest.mark.django_db
def test_a_question_naming_a_course_file_raises(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_quiz(tmp_path, sections_line="sections:\n  - ../course.md")
    (tmp_path / "course.md").write_text("""---
content_type: COURSE
title: A course
---
""")

    with pytest.raises(ContentValidationError) as exc_info:
        save_content_to_db(tmp_path, site.name)

    assert [p.code for p in exc_info.value.problems] == ["section_wrong_type"]
    assert "../course.md" in str(exc_info.value)


@pytest.mark.django_db
def test_sections_are_stored_on_the_loading_site_only(
    mock_site_context: Site,
) -> None:
    site_a = SiteFactory()
    site_b = SiteFactory()
    sections_line = "sections:\n  - ../01. key-ideas/content.md"
    with tempfile.TemporaryDirectory() as tmpdir_a:
        _write_part_with_quiz(Path(tmpdir_a), sections_line=sections_line)
        save_content_to_db(Path(tmpdir_a), site_a.name)
    with tempfile.TemporaryDirectory() as tmpdir_b:
        _write_part_with_quiz(Path(tmpdir_b), sections_line=sections_line)
        save_content_to_db(Path(tmpdir_b), site_b.name)

    rows = FormQuestionTopic.objects.select_related("question", "topic")

    assert rows.count() == 2
    assert all(row.question.site_id == row.topic.site_id for row in rows)
    assert {row.topic.site_id for row in rows} == {site_a.id, site_b.id}


def _write_part_with_default_sections_quiz(
    directory: Path, *, form_sections_line: str, question_sections_line: str
) -> None:
    """A part with two topics and a quiz whose form.md carries `form_sections_line`
    and whose single question carries `question_sections_line`; "" omits a key."""
    _write_part_with_quiz(directory, sections_line=question_sections_line)
    (directory / "02. more-ideas").mkdir(exist_ok=True)
    (directory / "02. more-ideas" / "content.md").write_text("""---
content_type: TOPIC
title: More Ideas
---

More ideas content
""")
    (directory / "03. knowledge-check" / "form.md").write_text(f"""---
content_type: FORM
strategy: QUIZ
title: Knowledge check
quiz_show_incorrect: true
quiz_pass_percentage: 70
quiz_pass_percentage: 70
{form_sections_line}
---
""")


_DEFAULT_KEY_IDEAS = "sections:\n  - ../01. key-ideas/content.md"
_OWN_MORE_IDEAS = "sections:\n  - ../02. more-ideas/content.md"


@pytest.mark.django_db
def test_a_question_without_the_key_inherits_the_form_default(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_default_sections_quiz(
        tmp_path,
        form_sections_line="sections: [../01. key-ideas/content.md]",
        question_sections_line="",
    )

    save_content_to_db(tmp_path, site.name)

    assert _section_rows() == (["Key Ideas"], [])


@pytest.mark.django_db
def test_a_question_with_empty_sections_gets_none_under_a_form_default(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_default_sections_quiz(
        tmp_path,
        form_sections_line="sections: [../01. key-ideas/content.md]",
        question_sections_line="sections: []",
    )

    save_content_to_db(tmp_path, site.name)

    assert FormQuestion.objects.count() == 1
    assert _section_rows() == ([], [])


@pytest.mark.django_db
def test_a_question_list_replaces_the_form_default_rather_than_merging(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_default_sections_quiz(
        tmp_path,
        form_sections_line="sections: [../01. key-ideas/content.md]",
        question_sections_line=_OWN_MORE_IDEAS,
    )

    save_content_to_db(tmp_path, site.name)

    assert _section_rows() == (["More Ideas"], [])


def _edit_in_place(path: Path, old: str, new: str) -> None:
    """Edit a file the loader has already written a uuid into (and so
    re-serialised), so a reload sees the same rows."""
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))


_QUIZ_DIR = "03. knowledge-check"


@pytest.mark.django_db
def test_reloading_after_removing_a_path_from_a_question_drops_that_section(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_quiz(
        tmp_path,
        sections_line="sections:\n  - ../01. key-ideas/content.md\n  - ../part.yaml",
    )
    save_content_to_db(tmp_path, site.name)
    _edit_in_place(tmp_path / _QUIZ_DIR / "1. page.yaml", "- ../part.yaml\n", "")

    save_content_to_db(tmp_path, site.name)

    assert FormQuestion.objects.count() == 1
    assert _section_rows() == (["Key Ideas"], [])


@pytest.mark.django_db
def test_reloading_after_removing_the_question_key_falls_back_to_the_default(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_default_sections_quiz(
        tmp_path,
        form_sections_line="sections: [../01. key-ideas/content.md]",
        question_sections_line=_OWN_MORE_IDEAS,
    )
    save_content_to_db(tmp_path, site.name)
    _edit_in_place(
        tmp_path / _QUIZ_DIR / "1. page.yaml",
        "sections:\n- ../02. more-ideas/content.md\n",
        "",
    )

    save_content_to_db(tmp_path, site.name)

    assert FormQuestion.objects.count() == 1
    assert _section_rows() == (["Key Ideas"], [])


@pytest.mark.django_db
def test_reloading_after_changing_the_form_default_rewrites_the_sections(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_default_sections_quiz(
        tmp_path,
        form_sections_line="sections: [../01. key-ideas/content.md]",
        question_sections_line="",
    )
    save_content_to_db(tmp_path, site.name)
    _edit_in_place(tmp_path / _QUIZ_DIR / "form.md", "01. key-ideas", "02. more-ideas")

    save_content_to_db(tmp_path, site.name)

    assert FormQuestion.objects.count() == 1
    assert _section_rows() == (["More Ideas"], [])


@pytest.mark.django_db
def test_a_question_first_loaded_without_a_uuid_keeps_its_sections_on_reload(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_quiz(tmp_path, sections_line=_DEFAULT_KEY_IDEAS)
    save_content_to_db(tmp_path, site.name)

    save_content_to_db(tmp_path, site.name)

    assert FormQuestion.objects.count() == 1
    assert _section_rows() == (["Key Ideas"], [])


@pytest.mark.django_db
def test_an_unplaced_quiz_in_a_sibling_directory_loads_with_its_sections(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    course_dir = tmp_path / "course"
    course_dir.mkdir()
    _write_part_with_default_sections_quiz(
        course_dir,
        form_sections_line="sections: [../course/01. key-ideas/content.md]",
        question_sections_line="",
    )
    shutil.move(course_dir / "03. knowledge-check", tmp_path / "quiz")

    save_content_to_db(tmp_path, site.name)

    assert Form.objects.count() == 1
    assert _section_rows() == (["Key Ideas"], [])


@pytest.mark.django_db
def test_a_bad_section_path_leaves_nothing_written(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_quiz(tmp_path, sections_line="sections:\n  - ../nowhere.md")

    with pytest.raises(ValueError, match="nowhere"):
        save_content_to_db(tmp_path, site.name)

    assert Topic.objects.count() == 0
    assert CoursePart.objects.count() == 0
    assert Form.objects.count() == 0
    assert FormQuestion.objects.count() == 0
    assert FormQuestionTopic.objects.count() == 0
    assert FormQuestionCoursePart.objects.count() == 0


@pytest.mark.django_db
def test_two_bad_section_paths_are_both_in_the_message(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_quiz(
        tmp_path, sections_line="sections:\n  - ../one.md\n  - ../two.md"
    )

    with pytest.raises(ValueError, match=r"\.\./one\.md") as error:
        save_content_to_db(tmp_path, site.name)

    assert "../one.md" in str(error.value)
    assert "../two.md" in str(error.value)


@pytest.mark.django_db
def test_a_section_outside_the_loaded_directory_fails_the_load(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_quiz(
        tmp_path, sections_line="sections:\n  - ../01. key-ideas/content.md"
    )

    with pytest.raises(ContentValidationError) as exc_info:
        save_content_to_db(tmp_path / "03. knowledge-check", site.name)

    assert [p.code for p in exc_info.value.problems] == ["section_outside_loaded"]
    assert FormQuestion.objects.count() == 0


@pytest.mark.django_db
def test_section_writes_do_not_grow_with_the_question_count(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_part_with_quiz(tmp_path, sections_line=_DEFAULT_KEY_IDEAS)
    for number in (2, 3, 4):
        (tmp_path / "03. knowledge-check" / f"{number}. page.yaml").write_text(f"""---
content_type: FORM_PAGE
title: Page {number}
---
question: Question {number}?
type: short_text
{_DEFAULT_KEY_IDEAS}
""")
    tables = (FormQuestionTopic._meta.db_table, FormQuestionCoursePart._meta.db_table)

    with CaptureQueriesContext(connection) as queries:
        save_content_to_db(tmp_path, site.name)

    section_queries = [
        q for q in queries.captured_queries if any(t in q["sql"] for t in tables)
    ]
    assert len(section_queries) <= 6
    assert _section_rows() == (["Key Ideas"] * 4, [])


@pytest.mark.parametrize("extension", [".mp3", ".wav", ".ogg", ".m4a", ".flac", ".aac"])
def test_get_file_type_from_extension_types_every_audio_extension_as_audio(
    extension: str,
) -> None:
    assert get_file_type_from_extension(Path(f"clip{extension}")) == File.FileType.AUDIO


_SHUFFLE_FORM_UUID = "40000000-0000-0000-0000-000000000001"
_SHUFFLE_PAGE_UUID = "40000000-0000-0000-0000-000000000002"
_SHUFFLE_QUESTION_UUID = "40000000-0000-0000-0000-000000000003"
_SHUFFLE_CONTENT_UUID = "40000000-0000-0000-0000-000000000004"
_SHUFFLE_OPTION_UUID = "40000000-0000-0000-0000-000000000005"


def _write_shuffle_quiz(directory: Path, *, authored: bool) -> None:
    """A one-page quiz that sets every shuffle field when `authored`, and
    leaves each one out of the files when not."""
    directory.mkdir(exist_ok=True)
    knob_lines = (
        "shuffle_pages: true\nshuffle_questions: true\nshuffle_options: true\n"
        if authored
        else ""
    )
    group_line = "group: reading\n" if authored else ""
    locked_line = "    locked: true\n" if authored else ""
    (directory / "form.md").write_text(f"""---
content_type: FORM
strategy: QUIZ
title: Shuffled quiz
uuid: {_SHUFFLE_FORM_UUID}
quiz_show_incorrect: true
quiz_pass_percentage: 70
quiz_pass_percentage: 70
{knob_lines}---
""")
    (directory / "1. page.yaml").write_text(f"""---
content_type: FORM_PAGE
title: Page
uuid: {_SHUFFLE_PAGE_UUID}
---
question: Pick one
type: multiple_choice
uuid: {_SHUFFLE_QUESTION_UUID}
{group_line}options:
  - text: "A"
    value: "a"
    uuid: {_SHUFFLE_OPTION_UUID}
{locked_line}    correct: true
  - text: "B"
    value: "b"
---
content: Read this first
uuid: {_SHUFFLE_CONTENT_UUID}
{group_line}""")


def _shuffle_values() -> dict[str, object]:
    form = Form.objects.get(id=_SHUFFLE_FORM_UUID)
    return {
        "shuffle_pages": form.shuffle_pages,
        "shuffle_questions": form.shuffle_questions,
        "shuffle_options": form.shuffle_options,
        "locked": QuestionOption.objects.get(id=_SHUFFLE_OPTION_UUID).locked,
        "question_group": FormQuestion.objects.get(id=_SHUFFLE_QUESTION_UUID).group,
        "content_group": FormContent.objects.get(id=_SHUFFLE_CONTENT_UUID).group,
    }


_SHUFFLE_FIELDS = {
    "shuffle_pages": (True, False),
    "shuffle_questions": (True, False),
    "shuffle_options": (True, False),
    "locked": (True, False),
    "question_group": ("reading", ""),
    "content_group": ("reading", ""),
}


@pytest.mark.django_db
@pytest.mark.parametrize("field", list(_SHUFFLE_FIELDS))
def test_a_saved_quiz_stores_the_shuffle_fields(
    site: Site,
    mock_site_context: object,
    tmp_path: Path,
    field: str,
) -> None:
    _write_shuffle_quiz(tmp_path / "quiz", authored=True)

    save_content_to_db(tmp_path, site.name)

    assert _shuffle_values()[field] == _SHUFFLE_FIELDS[field][0]


@pytest.mark.django_db
@pytest.mark.parametrize("field", list(_SHUFFLE_FIELDS))
def test_removing_a_shuffle_field_resets_it_on_the_next_save(
    site: Site,
    mock_site_context: object,
    tmp_path: Path,
    field: str,
) -> None:
    _write_shuffle_quiz(tmp_path / "quiz", authored=True)
    save_content_to_db(tmp_path, site.name)

    _write_shuffle_quiz(tmp_path / "quiz", authored=False)
    save_content_to_db(tmp_path, site.name)

    assert _shuffle_values()[field] == _SHUFFLE_FIELDS[field][1]


BEEP_MP3 = Path(__file__).parents[2] / "fixtures" / "beep.mp3"
BEEP_SECONDS = 1.0448979591836736


def _save_one_file(site: Site, base: Path, relative_path: str) -> None:
    save_file_to_db(base / relative_path, site, base, ImageCache(base))


@pytest.mark.django_db
def test_a_new_mp3_stores_its_duration(
    site: Site, mock_site_context: object, tmp_path: Path
) -> None:
    (tmp_path / "clip.mp3").write_bytes(BEEP_MP3.read_bytes())

    _save_one_file(site, tmp_path, "clip.mp3")

    stored = File.objects.get(file_path="clip.mp3")
    assert stored.duration_seconds == pytest.approx(BEEP_SECONDS)


@pytest.mark.django_db
def test_resaving_an_mp3_replaces_a_stale_duration(
    site: Site, mock_site_context: object, tmp_path: Path
) -> None:
    FileFactory(
        file_path="audio/clip.mp3",
        file_type=File.FileType.AUDIO,
        duration_seconds=999.0,
    )
    (tmp_path / "audio").mkdir()
    (tmp_path / "audio" / "clip.mp3").write_bytes(BEEP_MP3.read_bytes())

    _save_one_file(site, tmp_path, "audio/clip.mp3")

    stored = File.objects.get(file_path="audio/clip.mp3")
    assert stored.duration_seconds == pytest.approx(BEEP_SECONDS)


@pytest.mark.django_db
def test_a_file_that_is_no_longer_audio_loses_its_duration(
    site: Site, mock_site_context: object, tmp_path: Path
) -> None:
    FileFactory(
        file_path="notes.txt", file_type=File.FileType.AUDIO, duration_seconds=12.0
    )
    (tmp_path / "notes.txt").write_text("plain notes")

    _save_one_file(site, tmp_path, "notes.txt")

    stored = File.objects.get(file_path="notes.txt")
    assert stored.file_type != File.FileType.AUDIO
    assert stored.duration_seconds is None


@pytest.mark.django_db
@pytest.mark.parametrize(
    "unreadable_bytes",
    [BEEP_MP3.read_bytes()[:4], b""],
    ids=["truncated", "zero-byte"],
)
def test_an_unreadable_mp3_stores_no_duration_warns_and_the_run_continues(
    site: Site,
    mock_site_context: object,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    unreadable_bytes: bytes,
) -> None:
    (tmp_path / "broken.mp3").write_bytes(unreadable_bytes)
    (tmp_path / "good.mp3").write_bytes(BEEP_MP3.read_bytes())

    _save_one_file(site, tmp_path, "broken.mp3")
    _save_one_file(site, tmp_path, "good.mp3")

    output = capsys.readouterr().out
    assert File.objects.get(file_path="broken.mp3").duration_seconds is None
    lines = output.splitlines()
    # One line reports each save; the unreadable file gets a warning line as well.
    assert sum("broken.mp3" in line for line in lines) == 2
    assert sum("good.mp3" in line for line in lines) == 1
    assert File.objects.get(file_path="good.mp3").duration_seconds == pytest.approx(
        BEEP_SECONDS
    )


_REFERENCE_UUIDS = {
    "glossary": "20000000-0000-0000-0000-000000000051",
    "faq": "20000000-0000-0000-0000-000000000052",
}


def _write_intro_topic(course_dir: Path) -> None:
    """The one learning path child of a reference course. A course with no children:
    entries auto-discovers every part beside it, which would place the reference parts."""
    (course_dir / "intro.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Intro\n---\n\nBody\n"
    )


def _write_course_with_reference(course_dir: Path, order: list[str]) -> None:
    """A course whose learning path is one intro topic and whose reference: list names
    the parts in `order`."""
    shutil.rmtree(course_dir, ignore_errors=True)
    course_dir.mkdir(parents=True)
    _write_intro_topic(course_dir)
    for name, part_uuid in _REFERENCE_UUIDS.items():
        part_dir = course_dir / name
        part_dir.mkdir()
        (part_dir / "part.yaml").write_text(
            f"---\ncontent_type: COURSE_PART\ntitle: {name}\nuuid: {part_uuid}\n"
        )
    entries = "".join(f"  - path: {name}/part.yaml\n" for name in order)
    (course_dir / "course.md").write_text(
        f"---\ncontent_type: COURSE\ntitle: Reference course\nuuid: {COURSE_UUID}\n"
        f"children:\n  - path: intro.md\nreference:\n{entries}---\n"
    )


def _reference_titles_in_order() -> list[str]:
    return [
        row.course_part.title
        for row in CourseReferencePart.objects.select_related("course_part")
    ]


@pytest.mark.django_db
def test_a_reference_list_writes_one_row_per_entry_in_list_order(
    site: Site, mock_site_context: Site
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "reference"
        _write_course_with_reference(course_dir, ["glossary", "faq"])

        save_content_to_db(course_dir, site.name)

    assert _reference_titles_in_order() == ["glossary", "faq"]
    assert {row.site for row in CourseReferencePart.objects.all()} == {site}
    assert {row.course_id for row in CourseReferencePart.objects.all()} == {
        uuid.UUID(COURSE_UUID)
    }


@pytest.mark.django_db
def test_reordering_the_reference_list_and_reloading_reorders_the_rows(
    site: Site, mock_site_context: Site
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "reference"
        _write_course_with_reference(course_dir, ["glossary", "faq"])
        save_content_to_db(course_dir, site.name)

        _write_course_with_reference(course_dir, ["faq", "glossary"])
        save_content_to_db(course_dir, site.name)

    assert _reference_titles_in_order() == ["faq", "glossary"]


@pytest.mark.django_db
def test_reloading_unchanged_files_keeps_the_same_reference_rows(
    site: Site, mock_site_context: Site
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "reference"
        _write_course_with_reference(course_dir, ["glossary", "faq"])
        save_content_to_db(course_dir, site.name)
        before = list(CourseReferencePart.objects.values_list("pk", "order"))

        save_content_to_db(course_dir, site.name)

    assert list(CourseReferencePart.objects.values_list("pk", "order")) == before


def _write_second_reference_course(course_dir: Path) -> None:
    """A second course, with its own reference part, in a directory of its own."""
    course_dir.mkdir(parents=True)
    _write_intro_topic(course_dir)
    part_dir = course_dir / "appendix"
    part_dir.mkdir()
    (part_dir / "part.yaml").write_text(
        "---\ncontent_type: COURSE_PART\ntitle: appendix\n"
        "uuid: 20000000-0000-0000-0000-000000000053\n"
    )
    (course_dir / "course.md").write_text(
        "---\ncontent_type: COURSE\ntitle: Second course\n"
        "uuid: 20000000-0000-0000-0000-000000000002\n"
        "children:\n  - path: intro.md\nreference:\n  - path: appendix/part.yaml\n---\n"
    )


@pytest.mark.django_db
def test_removing_an_entry_from_the_reference_list_deletes_its_row_on_reload(
    site: Site, mock_site_context: Site
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "reference"
        _write_course_with_reference(course_dir, ["glossary", "faq"])
        save_content_to_db(course_dir, site.name)

        _write_course_with_reference(course_dir, ["faq"])
        save_content_to_db(course_dir, site.name)

    assert _reference_titles_in_order() == ["faq"]
    assert CourseReferencePart.objects.get().order == 0


@pytest.mark.django_db
def test_removing_the_reference_key_deletes_every_row_on_reload(
    site: Site, mock_site_context: Site
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "reference"
        _write_course_with_reference(course_dir, ["glossary", "faq"])
        save_content_to_db(course_dir, site.name)

        (course_dir / "course.md").write_text(
            f"---\ncontent_type: COURSE\ntitle: Reference course\nuuid: {COURSE_UUID}\n"
            "children: []\n---\n"
        )
        save_content_to_db(course_dir, site.name)

    assert not CourseReferencePart.objects.exists()


@pytest.mark.django_db
def test_a_course_missing_from_a_later_load_keeps_its_reference_rows(
    site: Site, mock_site_context: Site
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        first_dir = Path(tmpdir) / "first"
        second_dir = Path(tmpdir) / "second"
        _write_course_with_reference(first_dir, ["glossary", "faq"])
        _write_second_reference_course(second_dir)
        save_content_to_db(first_dir, site.name)

        save_content_to_db(second_dir, site.name)

    assert sorted(
        CourseReferencePart.objects.values_list("course_part__title", flat=True)
    ) == ["appendix", "faq", "glossary"]


@pytest.mark.django_db
def test_a_reference_path_that_was_not_loaded_raises_and_writes_nothing(
    site: Site, mock_site_context: Site
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "reference"
        outside_dir = Path(tmpdir) / "outside"
        outside_dir.mkdir()
        (outside_dir / "part.yaml").write_text(
            "---\ncontent_type: COURSE_PART\ntitle: outside\n"
            "uuid: 20000000-0000-0000-0000-000000000054\n"
        )
        _write_course_with_reference(course_dir, ["glossary"])
        (course_dir / "course.md").write_text(
            f"---\ncontent_type: COURSE\ntitle: Reference course\nuuid: {COURSE_UUID}\n"
            "children:\n  - path: intro.md\nreference:\n  - path: glossary/part.yaml\n"
            "  - path: ../outside/part.yaml\n---\n"
        )

        with pytest.raises(ContentValidationError) as exc_info:
            save_content_to_db(course_dir, site.name)

    assert [p.code for p in exc_info.value.problems] == ["reference_outside_loaded"]
    assert not CourseReferencePart.objects.exists()
    assert not Course.objects.exists()


@pytest.mark.django_db
def test_a_reference_part_in_another_source_path_raises_and_writes_nothing(
    site: Site, mock_site_context: Site
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "reference"
        shared_dir = Path(tmpdir) / "shared"
        (shared_dir / "Glossary").mkdir(parents=True)
        (shared_dir / "Glossary" / "part.yaml").write_text(
            "---\ncontent_type: COURSE_PART\ntitle: shared\n"
            "uuid: 20000000-0000-0000-0000-000000000055\n"
        )
        _write_course_with_reference(course_dir, ["glossary"])
        (course_dir / "course.md").write_text(
            f"---\ncontent_type: COURSE\ntitle: Reference course\nuuid: {COURSE_UUID}\n"
            "children:\n  - path: intro.md\nreference:\n"
            "  - path: ../shared/Glossary/part.yaml\n---\n"
        )

        with pytest.raises(ContentValidationError) as exc_info:
            save_content_to_db([course_dir, shared_dir], site.name)

    assert [p.code for p in exc_info.value.problems] == ["reference_outside_loaded"]
    assert not CourseReferencePart.objects.exists()
    assert not Course.objects.exists()


@pytest.mark.django_db
def test_a_reference_entry_naming_a_file_that_is_not_a_part_raises(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    course_file = tmp_path / "course.md"
    course_file.write_text(
        f"---\ncontent_type: COURSE\ntitle: Reference course\nuuid: {COURSE_UUID}\n"
        "children: []\nreference:\n  - path: topic.md\n---\n"
    )
    schema_item = parse_single_file(course_file)[0]
    course = CourseFactory.create(title="Reference course")
    topic = TopicFactory.create()

    with pytest.raises(ContentValidationError) as exc_info:
        sync_reference_parts(
            site,
            [(course, schema_item)],
            {resolve_author_path(course_file, "topic.md"): topic},
        )

    assert [p.code for p in exc_info.value.problems] == ["reference_not_a_part"]
    assert not CourseReferencePart.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("entries", "code"),
    [
        (
            ["glossary/part.yaml", "glossary/part.yaml"],
            "part_repeated",
        ),
        (["topic.md"], "reference_not_a_part"),
    ],
)
def test_a_bad_reference_list_raises_before_any_write(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    entries: list[str],
    code: str,
) -> None:
    _write_course_with_reference(tmp_path, ["glossary"])
    (tmp_path / "topic.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: A Topic\n"
        "uuid: 20000000-0000-0000-0000-000000000063\n---\n\nBody\n"
    )
    listed = "".join(f"  - path: {entry}\n" for entry in entries)
    (tmp_path / "course.md").write_text(
        f"---\ncontent_type: COURSE\ntitle: Reference course\nuuid: {COURSE_UUID}\n"
        f"children:\n  - path: intro.md\nreference:\n{listed}---\n"
    )

    with pytest.raises(ContentValidationError) as exc_info:
        save_content_to_db(tmp_path, site.name)

    assert "reference[" in str(exc_info.value)
    assert [p.code for p in exc_info.value.problems] == [code]
    assert not Course.objects.exists()
    assert not CourseReferencePart.objects.exists()


@pytest.mark.django_db
def test_a_reference_part_that_is_also_a_child_raises_before_any_write(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_course_with_reference(tmp_path, ["glossary"])
    (tmp_path / "course.md").write_text(
        f"---\ncontent_type: COURSE\ntitle: Reference course\nuuid: {COURSE_UUID}\n"
        "children:\n  - path: glossary/part.yaml\n"
        "reference:\n  - path: glossary/part.yaml\n---\n"
    )

    with pytest.raises(ContentValidationError) as exc_info:
        save_content_to_db(tmp_path, site.name)

    assert [p.code for p in exc_info.value.problems] == ["reference_part_listed_child"]
    assert not Course.objects.exists()
    assert not CourseReferencePart.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("part_yaml", "child_file", "code"),
    [
        (
            "children:\n  - path: child.md\n",
            "---\ncontent_type: ACTIVITY\ntitle: An Activity\n---\n\nBody\n",
            "reference_child_not_topic",
        ),
        (
            "children:\n  - path: child.md\n",
            "---\ncontent_type: TOPIC\ntitle: A Topic\ndue_date: 2026-03-14\n---\n\nBody\n",
            "reference_topic_due_date",
        ),
        (
            "children:\n  - path: child.md\n    due_days_after_registration: 3\n",
            "---\ncontent_type: TOPIC\ntitle: A Topic\n---\n\nBody\n",
            "reference_entry_due_date",
        ),
    ],
)
def test_a_bad_reference_part_raises_before_any_write(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    part_yaml: str,
    child_file: str,
    code: str,
) -> None:
    _write_course_with_reference(tmp_path, ["glossary"])
    (tmp_path / "glossary" / "child.md").write_text(child_file)
    (tmp_path / "glossary" / "part.yaml").write_text(
        "---\ncontent_type: COURSE_PART\ntitle: glossary\n"
        f"uuid: {_REFERENCE_UUIDS['glossary']}\n{part_yaml}"
    )

    with pytest.raises(ContentValidationError) as exc_info:
        save_content_to_db(tmp_path, site.name)

    assert "reference[0]" in str(exc_info.value)
    assert [p.code for p in exc_info.value.problems] == [code]
    assert "child.md" in str(exc_info.value)
    assert not Course.objects.exists()
    assert not CourseReferencePart.objects.exists()


_MOVING_PART_UUID = "20000000-0000-0000-0000-000000000061"
_MOVING_TOPIC_UUID = "20000000-0000-0000-0000-000000000062"


def _write_course_placing_or_referencing_part(
    course_dir: Path, course_uuid: str, *, reference: bool
) -> None:
    """A course holding one part that has one topic with a due date on its placement.
    The part sits under reference: when `reference` is true, else under children:. A
    separate intro topic is always placed, so children: is never empty and the course
    does not fall back to auto-discovering the part."""
    shutil.rmtree(course_dir, ignore_errors=True)
    part_dir = course_dir / "part"
    part_dir.mkdir(parents=True)
    (course_dir / "intro.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Intro\n"
        "uuid: 20000000-0000-0000-0000-000000000064\n---\n\nBody\n"
    )
    (part_dir / "topic.md").write_text(
        f"---\ncontent_type: TOPIC\ntitle: Moving topic\nuuid: {_MOVING_TOPIC_UUID}\n"
        "---\n\nBody\n"
    )
    (part_dir / "part.yaml").write_text(
        f"---\ncontent_type: COURSE_PART\ntitle: Moving part\nuuid: {_MOVING_PART_UUID}\n"
        "children:\n  - path: topic.md\n"
    )
    if reference:
        lists = "children:\n  - path: intro.md\nreference:\n  - path: part/part.yaml\n"
    else:
        lists = (
            "children:\n  - path: intro.md\n  - path: part/part.yaml\n    children:\n"
            "      - path: topic.md\n        due_days_after_registration: 5\n"
        )
    (course_dir / "course.md").write_text(
        f"---\ncontent_type: COURSE\ntitle: Course {course_uuid[-1]}\n"
        f"uuid: {course_uuid}\n{lists}---\n"
    )


_SECOND_COURSE_UUID = "20000000-0000-0000-0000-000000000063"


def _moving_part_placements(course_uuid: str) -> list[ContentCollectionItem]:
    return list(
        ContentCollectionItem.objects.filter(
            collection_id=course_uuid, child_id=_MOVING_PART_UUID
        )
    )


@pytest.mark.django_db
def test_moving_a_part_to_reference_deletes_its_placement_and_child_due_dates(
    site: Site, mock_site_context: Site
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "moving"
        _write_course_placing_or_referencing_part(
            course_dir, COURSE_UUID, reference=False
        )
        save_content_to_db(course_dir, site.name)
        assert CoursePartChildDueDate.objects.count() == 1

        _write_course_placing_or_referencing_part(
            course_dir, COURSE_UUID, reference=True
        )
        save_content_to_db(course_dir, site.name)

    assert _moving_part_placements(COURSE_UUID) == []
    assert not CoursePartChildDueDate.objects.exists()
    assert CourseReferencePart.objects.get().course_part_id == uuid.UUID(
        _MOVING_PART_UUID
    )


@pytest.mark.django_db
def test_moving_a_part_to_reference_reports_the_course_part_and_counts(
    site: Site, mock_site_context: Site, capsys: pytest.CaptureFixture[str]
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "moving"
        _write_course_placing_or_referencing_part(
            course_dir, COURSE_UUID, reference=False
        )
        save_content_to_db(course_dir, site.name)
        capsys.readouterr()

        _write_course_placing_or_referencing_part(
            course_dir, COURSE_UUID, reference=True
        )
        save_content_to_db(course_dir, site.name)

    output = capsys.readouterr().out
    noun = dict(report_nouns())["freedom_ls_content_engine.CoursePartChildDueDate"]
    assert "course.md" in output
    assert "part/part.yaml" in output
    assert f"1 {noun}" in output


@pytest.mark.django_db
def test_the_moved_part_is_not_among_the_course_items(
    site: Site, mock_site_context: Site
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "moving"
        _write_course_placing_or_referencing_part(
            course_dir, COURSE_UUID, reference=False
        )
        save_content_to_db(course_dir, site.name)
        _write_course_placing_or_referencing_part(
            course_dir, COURSE_UUID, reference=True
        )
        save_content_to_db(course_dir, site.name)

    assert Course.objects.get(pk=COURSE_UUID).children() == [
        Topic.objects.get(title="Intro")
    ]


@pytest.mark.django_db
def test_another_courses_placement_of_the_moved_part_survives(
    site: Site, mock_site_context: Site
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        first_dir = Path(tmpdir) / "first"
        second_dir = Path(tmpdir) / "second"
        for directory, course_uuid in (
            (first_dir, COURSE_UUID),
            (second_dir, _SECOND_COURSE_UUID),
        ):
            _write_course_placing_or_referencing_part(
                directory, course_uuid, reference=False
            )
            save_content_to_db(directory, site.name)
        _write_course_placing_or_referencing_part(
            first_dir, COURSE_UUID, reference=True
        )
        save_content_to_db(first_dir, site.name)

    assert _moving_part_placements(COURSE_UUID) == []
    assert len(_moving_part_placements(_SECOND_COURSE_UUID)) == 1
    assert (
        CoursePartChildDueDate.objects.get().part_collection_item.collection_id
        == uuid.UUID(_SECOND_COURSE_UUID)
    )


@pytest.mark.django_db
def test_a_second_unchanged_load_prints_no_removal_line(
    site: Site, mock_site_context: Site, capsys: pytest.CaptureFixture[str]
) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "moving"
        _write_course_placing_or_referencing_part(
            course_dir, COURSE_UUID, reference=False
        )
        save_content_to_db(course_dir, site.name)
        _write_course_placing_or_referencing_part(
            course_dir, COURSE_UUID, reference=True
        )
        save_content_to_db(course_dir, site.name)
        capsys.readouterr()

        save_content_to_db(course_dir, site.name)

    assert "part/part.yaml" not in capsys.readouterr().out


@pytest.mark.django_db
def test_a_load_that_fails_after_the_cleanup_prints_no_removal_line(
    site: Site,
    mock_site_context: Site,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_after_the_cleanup(**kwargs: object) -> None:
        raise RuntimeError("fails after the cleanup")

    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "moving"
        _write_course_placing_or_referencing_part(
            course_dir, COURSE_UUID, reference=False
        )
        save_content_to_db(course_dir, site.name)
        _write_course_placing_or_referencing_part(
            course_dir, COURSE_UUID, reference=True
        )
        capsys.readouterr()
        monkeypatch.setattr(ContentSave.objects, "create", fail_after_the_cleanup)

        with pytest.raises(RuntimeError, match="fails after the cleanup"):
            save_content_to_db(course_dir, site.name, source_commits=[])

    assert "part/part.yaml" not in capsys.readouterr().out
    assert len(_moving_part_placements(COURSE_UUID)) == 1


# The command loads only committed content.


def _save_from_repo(repo_dir: Path, site: Site) -> None:
    drop_ambient_request()
    call_command("content_save", str(repo_dir), site.name, "--traceback")


@pytest.mark.django_db
def test_a_clean_committed_repo_saves(site, mock_site_context, committed_content_repo):
    _save_from_repo(committed_content_repo, site)

    assert Topic.objects.filter(title="A Topic").exists()


def _modify(repo: Path) -> None:
    (repo / "topic.md").write_text("changed\n")


def _stage(repo: Path) -> None:
    (repo / "topic.md").write_text("changed\n")
    porcelain.add(str(repo), paths=[str(repo / "topic.md")])


def _delete(repo: Path) -> None:
    (repo / "topic.md").unlink()


def _add_untracked(repo: Path) -> None:
    (repo / "new.md").write_text("new\n")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("change", "listed"),
    [
        (_modify, "modified  topic.md"),
        (_stage, "staged  topic.md"),
        (_delete, "deleted  topic.md"),
        (_add_untracked, "untracked  new.md"),
    ],
)
def test_an_uncommitted_file_is_refused_and_listed_with_its_kind(
    site, mock_site_context, committed_content_repo, change, listed: str
):
    change(committed_content_repo)

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(committed_content_repo, site)

    assert exc_info.value.code == "uncommitted_content"
    assert listed in str(exc_info.value)
    assert Topic.objects.count() == 0


@pytest.mark.django_db
def test_an_uncommitted_file_saves_when_debug_is_on(
    site, mock_site_context, committed_content_repo, settings
):
    settings.DEBUG = True
    (committed_content_repo / "topic.md").write_text(
        f"---\ncontent_type: TOPIC\ntitle: Edited Topic\nuuid: {TOPIC_UUID}\n---\n\nBody.\n"
    )

    _save_from_repo(committed_content_repo, site)

    assert Topic.objects.filter(title="Edited Topic").exists()


@pytest.mark.django_db
def test_a_path_outside_any_repo_is_refused(site, mock_site_context, tmp_path: Path):
    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(tmp_path, site)

    assert exc_info.value.code == "not_a_git_repo"
    assert Topic.objects.count() == 0


@pytest.mark.django_db
def test_a_repo_with_no_commits_is_refused(site, mock_site_context, tmp_path: Path):
    init_repo(tmp_path / "empty")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(tmp_path / "empty", site)

    assert exc_info.value.code == "no_commits"
    assert Topic.objects.count() == 0


@pytest.fixture
def repo_with_courses_directory(committed_content_repo: Path) -> Path:
    """The committed repo plus a committed `courses/` subdirectory holding a topic."""
    (committed_content_repo / "courses").mkdir()
    (committed_content_repo / "courses" / "intro.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Intro Topic\n"
        "uuid: 10000000-0000-0000-0000-000000000002\n---\n\nIntro.\n"
    )
    commit_all(committed_content_repo)
    return committed_content_repo


@pytest.mark.django_db
def test_a_subdirectory_saves_while_a_file_elsewhere_in_the_repo_is_dirty(
    site, mock_site_context, repo_with_courses_directory
):
    (repo_with_courses_directory / "topic.md").write_text("changed\n")

    _save_from_repo(repo_with_courses_directory / "courses", site)

    assert Topic.objects.filter(title="Intro Topic").exists()


@pytest.mark.django_db
def test_a_dirty_file_under_the_subdirectory_is_refused(
    site, mock_site_context, repo_with_courses_directory
):
    (repo_with_courses_directory / "courses" / "new.md").write_text("new\n")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(repo_with_courses_directory / "courses", site)

    assert exc_info.value.code == "uncommitted_content"
    assert "courses/new.md" in str(exc_info.value)
    assert Topic.objects.count() == 0


@pytest.mark.django_db
def test_a_linked_worktree_saves(
    site, mock_site_context, committed_content_repo, tmp_path: Path
):
    worktree_dir = tmp_path / "linked_worktree"
    add_linked_worktree(committed_content_repo, worktree_dir)

    _save_from_repo(worktree_dir, site)

    assert Topic.objects.filter(title="A Topic").exists()


@pytest.mark.django_db
def test_a_gitignored_file_the_scanner_skips_does_not_block(
    site, mock_site_context, committed_content_repo
):
    (committed_content_repo / ".gitignore").write_text("_drafts/\n")
    commit_all(committed_content_repo)
    (committed_content_repo / "_drafts").mkdir()
    (committed_content_repo / "_drafts" / "wip.md").write_text("work in progress\n")

    _save_from_repo(committed_content_repo, site)

    assert Topic.objects.filter(title="A Topic").exists()


_FORM_WITH_UUID = (
    "---\ncontent_type: FORM\nstrategy: CATEGORY_VALUE_SUM\ntitle: A Form\n"
    "uuid: 10000000-0000-0000-0000-0000000000c0\n---\n"
)
_PAGE_HEADER = (
    "---\ncontent_type: FORM_PAGE\ntitle: A Page\n"
    "uuid: 10000000-0000-0000-0000-0000000000c1\n---\n"
)

_NO_UUID_CASES = {
    "topic": (
        "topic.md",
        "---\ncontent_type: TOPIC\ntitle: A Topic\n---\n\nBody.\n",
        'TOPIC "A Topic"',
    ),
    "activity": (
        "activity.md",
        "---\ncontent_type: ACTIVITY\ntitle: An Activity\n---\n\nBody.\n",
        'ACTIVITY "An Activity"',
    ),
    "article": (
        "article.md",
        "---\ncontent_type: ARTICLE\ntitle: An Article\npublished_on: 2026-01-02\n---\n\nBody.\n",
        'ARTICLE "An Article"',
    ),
    "course": (
        "course.md",
        "---\ncontent_type: COURSE\ntitle: A Course\n---\n",
        'COURSE "A Course"',
    ),
    "course_part": (
        "part.yaml",
        "---\ncontent_type: COURSE_PART\ntitle: A Part\n---\n",
        'COURSE_PART "A Part"',
    ),
    "form": (
        "form.md",
        "---\ncontent_type: FORM\nstrategy: CATEGORY_VALUE_SUM\ntitle: A Form\n---\n",
        'FORM "A Form"',
    ),
    "form_page": (
        "page.yaml",
        "---\ncontent_type: FORM_PAGE\ntitle: A Page\n---\n",
        'page "A Page"',
    ),
    "form_content": (
        "page.yaml",
        _PAGE_HEADER + "content: Read this\n",
        "content block 1",
    ),
    "form_question": (
        "page.yaml",
        _PAGE_HEADER + "question: Which colour?\ntype: short_text\n",
        'question "Which colour?"',
    ),
    "option": (
        "page.yaml",
        _PAGE_HEADER + "question: Which colour?\ntype: multiple_choice\n"
        "uuid: 10000000-0000-0000-0000-0000000000a1\n"
        "options:\n  - text: Red\n    value: 1\n"
        "    uuid: 10000000-0000-0000-0000-0000000000a2\n"
        "  - text: Blue\n    value: 2\n",
        'option 2 of question "Which colour?"',
    ),
    "category_entry": (
        "course_categories.yaml",
        "---\ncontent_type: COURSE_CATEGORIES\ncategories:\n"
        "  - slug: first\n    title: First\n    uuid: 10000000-0000-0000-0000-0000000000b1\n"
        "  - slug: second\n    title: Second\n",
        'category 2 ("Second")',
    ),
}


def _commit_tree(directory: Path, files: dict[str, str]) -> Path:
    directory.mkdir(exist_ok=True)
    for name, text in files.items():
        (directory / name).write_text(text)
    init_repo(directory)
    commit_all(directory)
    return directory


def _tree_snapshot(directory: Path) -> dict[str, str]:
    return {
        str(path.relative_to(directory)): path.read_text()
        for path in sorted(directory.rglob("*"))
        if path.is_file() and ".git" not in path.relative_to(directory).parts
    }


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("filename", "text", "description"),
    list(_NO_UUID_CASES.values()),
    ids=list(_NO_UUID_CASES),
)
def test_a_missing_uuid_is_refused_and_named(
    site, mock_site_context, tmp_path: Path, filename: str, text: str, description: str
):
    files = {filename: text}
    if filename == "page.yaml":
        # A page file is only saved from a folder that holds a FORM.
        files["form.md"] = _FORM_WITH_UUID
    repo = _commit_tree(tmp_path / "repo", files)

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(repo, site)

    assert exc_info.value.code == "missing_uuids"
    assert filename in str(exc_info.value)
    assert description in str(exc_info.value)


@pytest.mark.django_db
def test_several_missing_uuids_come_back_in_one_message(
    site, mock_site_context, tmp_path: Path
):
    repo = _commit_tree(
        tmp_path / "repo",
        {
            "topic.md": _NO_UUID_CASES["topic"][1],
            "activity.md": _NO_UUID_CASES["activity"][1],
        },
    )

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(repo, site)

    assert exc_info.value.code == "missing_uuids"
    assert re.search(r"\b2\b", str(exc_info.value))
    assert 'TOPIC "A Topic"' in str(exc_info.value)
    assert 'ACTIVITY "An Activity"' in str(exc_info.value)


@pytest.mark.django_db
def test_a_refusal_for_missing_uuids_changes_nothing(
    site, mock_site_context, tmp_path: Path
):
    repo = _commit_tree(
        tmp_path / "repo",
        {"topic.md": _NO_UUID_CASES["topic"][1], "logo.png": "not an image\n"},
    )
    before = _tree_snapshot(repo)

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(repo, site)

    assert exc_info.value.code == "missing_uuids"
    assert _tree_snapshot(repo) == before
    assert Topic.objects.count() == 0
    assert File.objects.count() == 0


@pytest.mark.django_db
def test_generate_uuids_writes_the_uuids_into_the_files(
    site, mock_site_context, tmp_path: Path
):
    repo = _commit_tree(tmp_path / "repo", {"topic.md": _NO_UUID_CASES["topic"][1]})
    drop_ambient_request()

    call_command("content_save", str(repo), site.name, "--generate-uuids")

    assert str(Topic.objects.get(title="A Topic").id) in (repo / "topic.md").read_text()


@pytest.mark.django_db
def test_a_dirty_tree_without_uuids_reports_only_the_dirty_tree(
    site, mock_site_context, tmp_path: Path
):
    repo = _commit_tree(tmp_path / "repo", {"topic.md": _NO_UUID_CASES["topic"][1]})
    (repo / "new.md").write_text("new\n")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(repo, site)

    assert exc_info.value.code == "uncommitted_content"


_SECOND_TOPIC_UUID = "10000000-0000-0000-0000-000000000002"
_THIRD_TOPIC_UUID = "10000000-0000-0000-0000-000000000003"


def _topic_text(title: str, topic_uuid: str | None) -> str:
    uuid_line = f"uuid: {topic_uuid}\n" if topic_uuid else ""
    return f"---\ncontent_type: TOPIC\ntitle: {title}\n{uuid_line}---\n\nBody.\n"


def _save_from_repos(
    site: Site, *paths: Path | str, content_repo: ContentRepo | None = None
) -> None:
    drop_ambient_request()
    options = ["--content-repo", content_repo.name] if content_repo else []
    call_command(
        "content_save", *(str(p) for p in paths), site.name, "--traceback", *options
    )


@pytest.mark.django_db
def test_three_source_paths_load_as_one_save(site, mock_site_context, tmp_path: Path):
    first = _commit_tree(
        tmp_path / "first", {"first.md": _topic_text("First", TOPIC_UUID)}
    )
    second = _commit_tree(
        tmp_path / "second", {"second.md": _topic_text("Second", _SECOND_TOPIC_UUID)}
    )
    third = _commit_tree(
        tmp_path / "third", {"third.md": _topic_text("Third", _THIRD_TOPIC_UUID)}
    )

    _save_from_repos(site, first, second, third)

    assert set(Topic.objects.values_list("title", flat=True)) == {
        "First",
        "Second",
        "Third",
    }


@pytest.mark.django_db
def test_the_same_path_twice_is_refused_before_the_git_check(
    site, mock_site_context, committed_content_repo: Path
):
    (committed_content_repo / "new.md").write_text("new\n")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repos(site, committed_content_repo, committed_content_repo)

    assert exc_info.value.code == "source_path_repeated"
    assert Topic.objects.count() == 0


@pytest.mark.django_db
def test_a_path_inside_another_is_refused_before_the_git_check(
    site, mock_site_context, committed_content_repo: Path
):
    inner = committed_content_repo / "inner"
    inner.mkdir()
    (inner / "new.md").write_text("new\n")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repos(site, committed_content_repo, inner)

    assert exc_info.value.code == "source_path_nested"


@pytest.mark.django_db
def test_a_missing_source_path_is_refused(
    site, mock_site_context, committed_content_repo: Path, tmp_path: Path
):
    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repos(site, committed_content_repo, tmp_path / "nowhere")

    assert exc_info.value.code == "source_path_missing"
    assert Topic.objects.count() == 0


@pytest.mark.django_db
def test_a_validation_failure_in_the_second_path_writes_nothing_from_the_first(
    site, mock_site_context, tmp_path: Path
):
    first = _commit_tree(
        tmp_path / "first", {"topic.md": _topic_text("First", TOPIC_UUID)}
    )
    second = _commit_tree(
        tmp_path / "second",
        {"broken.md": "---\ncontent_type: NOT_A_TYPE\ntitle: Broken\n---\n"},
    )

    with pytest.raises(ContentValidationError) as exc_info:
        _save_from_repos(site, first, second)

    assert str(second) in str(exc_info.value)
    assert str(first) not in str(exc_info.value)

    assert Topic.objects.count() == 0


@pytest.mark.django_db
def test_a_database_failure_in_the_second_path_rolls_back_the_first(
    site, mock_site_context, tmp_path: Path
):
    owner = tmp_path / "owner"
    _write_article(
        owner,
        "launch.md",
        "content_type: ARTICLE\ntitle: Launch\npublished_on: 2026-03-04\n",
    )
    save_content_to_db(owner, site.name)
    first = _commit_tree(
        tmp_path / "first", {"topic.md": _topic_text("First", TOPIC_UUID)}
    )
    imposter = tmp_path / "imposter"
    _write_article(
        imposter,
        "launch.md",
        "content_type: ARTICLE\ntitle: Imposter\npublished_on: 2026-03-05\n",
    )

    with pytest.raises(ValueError, match="launch"):
        save_content_to_db([first, imposter], site.name)

    assert Topic.objects.count() == 0


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("relative", "text"),
    [
        ("topic.md", None),
        ("logo.png", "not an image\n"),
    ],
    ids=["content file", "uploaded file"],
)
def test_the_same_relative_path_in_two_paths_is_refused_naming_both(
    site, mock_site_context, tmp_path: Path, relative: str, text: str | None
):
    # The run needs a content file even when the clash is between uploaded files.
    first = _commit_tree(
        tmp_path / "first",
        {relative: text or _topic_text("First", TOPIC_UUID)}
        | ({"intro.md": _topic_text("Intro", _THIRD_TOPIC_UUID)} if text else {}),
    )
    second = _commit_tree(
        tmp_path / "second",
        {relative: text or _topic_text("Second", _SECOND_TOPIC_UUID)},
    )

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repos(site, first, second)

    assert exc_info.value.code == "duplicate_relative_path"
    message = str(exc_info.value)
    assert relative in message
    assert str(first) in message
    assert str(second) in message
    assert Topic.objects.count() == 0
    assert File.objects.count() == 0


@pytest.mark.django_db
def test_each_path_writes_image_manifests_under_its_own_tree(
    site, mock_site_context, tmp_path: Path
):
    for name, topic_uuid in (("first", TOPIC_UUID), ("second", _SECOND_TOPIC_UUID)):
        directory = tmp_path / name
        directory.mkdir()
        (directory / f"{name}.md").write_text(
            _topic_text(name.title(), topic_uuid).rstrip("\n")
            + f'\n\n<c-picture src="{name}.jpg"></c-picture>\n'
        )
        (directory / f"{name}.jpg").write_bytes(photographic_jpeg_bytes())
        init_repo(directory)
        commit_all(directory)

    _save_from_repos(site, tmp_path / "first", tmp_path / "second")

    assert (tmp_path / "first" / CACHE_DIR_NAME).is_dir()
    assert (tmp_path / "second" / CACHE_DIR_NAME).is_dir()


@pytest.mark.django_db
def test_missing_uuids_in_two_paths_come_back_in_one_message_grouped_by_path(
    site, mock_site_context, tmp_path: Path
):
    first = _commit_tree(tmp_path / "first", {"topic.md": _NO_UUID_CASES["topic"][1]})
    second = _commit_tree(
        tmp_path / "second", {"activity.md": _NO_UUID_CASES["activity"][1]}
    )

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repos(site, first, second)

    assert exc_info.value.code == "missing_uuids"
    message = str(exc_info.value)
    assert re.search(r"\b2\b", message)
    assert f"{first}: topic.md" in message
    assert f"{second}: activity.md" in message
    assert Topic.objects.count() == 0


@pytest.mark.django_db
def test_dirty_files_in_two_paths_come_back_in_one_refusal_grouped_by_path(
    site, mock_site_context, tmp_path: Path
):
    first = _commit_tree(
        tmp_path / "first", {"topic.md": _topic_text("First", TOPIC_UUID)}
    )
    second = _commit_tree(
        tmp_path / "second", {"topic.md": _topic_text("Second", _SECOND_TOPIC_UUID)}
    )
    (first / "one.md").write_text("one\n")
    (second / "two.md").write_text("two\n")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repos(site, first, second)

    assert exc_info.value.code == "uncommitted_content"
    message = str(exc_info.value)
    assert re.search(r"\b2\b", message)
    assert str(first) in message
    assert "one.md" in message
    assert str(second) in message
    assert "two.md" in message


@pytest.fixture
def repo_with_gitignored_course_file(committed_content_repo: Path) -> Path:
    """A committed repo with `courses/`, a committed intro topic and a gitignored `secret.md`."""
    (committed_content_repo / ".gitignore").write_text("secret.md\n")
    (committed_content_repo / "courses").mkdir()
    (committed_content_repo / "courses" / "intro.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Intro Topic\n"
        "uuid: 10000000-0000-0000-0000-000000000002\n---\n\nIntro.\n"
    )
    commit_all(committed_content_repo)
    (committed_content_repo / "courses" / "secret.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Secret\n"
        "uuid: 10000000-0000-0000-0000-000000000003\n---\n\nSecret.\n"
    )
    return committed_content_repo


@pytest.mark.django_db
def test_a_gitignored_content_file_is_refused_as_untracked_gitignored(
    site, mock_site_context, repo_with_gitignored_course_file
):
    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(repo_with_gitignored_course_file / "courses", site)

    assert exc_info.value.code == "uncommitted_content"
    assert "untracked (gitignored)  courses/secret.md" in str(exc_info.value)
    assert Topic.objects.count() == 0


@pytest.mark.django_db
def test_a_gitignored_content_file_is_refused_for_a_relative_source_path(
    site, mock_site_context, repo_with_gitignored_course_file, monkeypatch
):
    monkeypatch.chdir(repo_with_gitignored_course_file)

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(Path("courses"), site)

    assert exc_info.value.code == "uncommitted_content"
    assert "untracked (gitignored)  courses/secret.md" in str(exc_info.value)


@pytest.mark.django_db
def test_an_uncommitted_config_file_at_the_repo_root_is_refused_under_the_root_heading(
    site, mock_site_context, repo_with_courses_directory
):
    (repo_with_courses_directory / ".fls-content.yaml").write_text("a: 1\n")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(repo_with_courses_directory / "courses", site)

    assert exc_info.value.code == "uncommitted_content"
    message = str(exc_info.value)
    root = repo_with_courses_directory.resolve()
    assert re.search(
        rf"{re.escape(str(root))}\n\s+untracked\s+\.fls-content\.yaml", message
    )


@pytest.mark.django_db
def test_a_modified_config_file_is_refused_under_the_root_heading(
    site, mock_site_context, repo_with_courses_directory
):
    (repo_with_courses_directory / ".fls-content.yaml").write_text("a: 1\n")
    commit_all(repo_with_courses_directory)
    (repo_with_courses_directory / ".fls-content.yaml").write_text("a: 2\n")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(repo_with_courses_directory / "courses", site)

    assert exc_info.value.code == "uncommitted_content"
    assert "modified  .fls-content.yaml" in str(exc_info.value)


@pytest.mark.django_db
def test_a_gitignored_config_file_is_refused_as_untracked_gitignored(
    site, mock_site_context, repo_with_courses_directory
):
    (repo_with_courses_directory / ".gitignore").write_text(".fls-content.yaml\n")
    commit_all(repo_with_courses_directory)
    (repo_with_courses_directory / ".fls-content.yaml").write_text("a: 1\n")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(repo_with_courses_directory / "courses", site)

    assert exc_info.value.code == "uncommitted_content"
    assert "untracked (gitignored)  .fls-content.yaml" in str(exc_info.value)


@pytest.mark.django_db
def test_a_config_file_is_listed_once_when_the_source_path_is_the_repo_root(
    site, mock_site_context, committed_content_repo
):
    (committed_content_repo / ".fls-content.yaml").write_text("a: 1\n")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(committed_content_repo, site)

    assert exc_info.value.code == "uncommitted_content"
    assert str(exc_info.value).count(".fls-content.yaml") == 1


@pytest.mark.django_db
def test_a_config_file_is_listed_once_for_two_paths_in_one_repo(
    site, mock_site_context, repo_with_courses_directory
):
    (repo_with_courses_directory / "more").mkdir()
    (repo_with_courses_directory / "more" / "extra.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Extra\n"
        "uuid: 10000000-0000-0000-0000-000000000004\n---\n\nExtra.\n"
    )
    commit_all(repo_with_courses_directory)
    (repo_with_courses_directory / ".fls-content.yaml").write_text("a: 1\n")

    with pytest.raises(SaveRefusal) as exc_info:
        call_command(
            "content_save",
            str(repo_with_courses_directory / "courses"),
            str(repo_with_courses_directory / "more"),
            site.name,
            "--traceback",
        )

    assert exc_info.value.code == "uncommitted_content"
    assert str(exc_info.value).count(".fls-content.yaml") == 1


@pytest.mark.django_db
def test_twenty_five_dirty_files_show_twenty_and_a_count_of_the_rest(
    site, mock_site_context, committed_content_repo
):
    for number in range(25):
        (committed_content_repo / f"new_{number:02d}.md").write_text("new\n")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(committed_content_repo, site)

    assert exc_info.value.code == "uncommitted_content"
    message = str(exc_info.value)
    assert re.findall(r"new_\d\d\.md", message) == [
        f"new_{number:02d}.md" for number in range(20)
    ]
    assert re.search(r"\b25\b", message)
    assert re.search(r"\b5\b", message)


def _topic_at(directory: Path, name: str, topic_uuid: str) -> Path:
    return _commit_tree(directory, {name: _topic_text(name, topic_uuid)})


@pytest.mark.django_db
def test_a_run_over_two_paths_records_each_path_with_its_commit(
    site, mock_site_context, tmp_path: Path
):
    first = _topic_at(tmp_path / "first", "first.md", TOPIC_UUID)
    second = _topic_at(tmp_path / "second", "second.md", _SECOND_TOPIC_UUID)
    (second / "courses").mkdir()
    (second / "courses" / "inner.md").write_text(
        _topic_text("Inner", _THIRD_TOPIC_UUID)
    )
    first_sha = commit_all(first)
    second_sha = commit_all(second)

    _save_from_repos(site, first, second / "courses")

    content_save = ContentSave.objects.get()
    sources = [
        (source.order, source.repo_path, source.commit)
        for source in content_save.sources.order_by("order")
    ]
    assert sources == [(0, "", first_sha), (1, "courses", second_sha)]


@pytest.mark.django_db
@pytest.mark.parametrize("generate_uuids", [True, False])
def test_the_record_stores_whether_uuids_were_generated(
    site, mock_site_context, committed_content_repo, generate_uuids: bool
):
    drop_ambient_request()
    flags = ["--generate-uuids"] if generate_uuids else []

    call_command(
        "content_save", str(committed_content_repo), site.name, *flags, "--traceback"
    )

    assert ContentSave.objects.get().generate_uuids is generate_uuids


@pytest.mark.django_db
def test_a_save_that_fails_while_writing_leaves_no_record(
    site, mock_site_context, committed_content_repo, monkeypatch
):
    def fail_to_write(*args: object, **kwargs: object) -> None:
        raise RuntimeError("write failed")

    monkeypatch.setattr(
        "freedom_ls.content_engine.management.commands.content_save.save_topic",
        fail_to_write,
    )

    with pytest.raises(RuntimeError, match="write failed"):
        _save_from_repo(committed_content_repo, site)

    assert ContentSave.objects.count() == 0


@pytest.mark.django_db
def test_save_content_to_db_without_source_commits_records_nothing(
    site, mock_site_context, committed_content_repo
):
    save_content_to_db(committed_content_repo, site.name)

    assert ContentSave.objects.count() == 0


IGNORED_TOPIC_UUID = "10000000-0000-0000-0000-0000000000a1"


def _write_ignored_content(repo_dir: Path) -> None:
    """Commit a `.fls-content.yaml` ignoring `drafts/` and `notes.md`, both holding topics.

    The topics would be saved if the list were not read.
    """
    (repo_dir / ".fls-content.yaml").write_text("ignore:\n  - drafts\n  - notes.md\n")
    (repo_dir / "drafts").mkdir()
    (repo_dir / "drafts" / "draft.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Draft Topic\n"
        "uuid: 10000000-0000-0000-0000-0000000000a2\n---\n\nDraft.\n"
    )
    (repo_dir / "notes.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Notes Topic\n"
        f"uuid: {IGNORED_TOPIC_UUID}\n---\n\nNotes.\n"
    )
    commit_all(repo_dir)


@pytest.mark.django_db
def test_the_command_saves_neither_an_ignored_file_nor_an_ignored_folder(
    site, mock_site_context, committed_content_repo
):
    _write_ignored_content(committed_content_repo)

    _save_from_repo(committed_content_repo, site)

    assert set(Topic.objects.values_list("title", flat=True)) == {"A Topic"}


@pytest.mark.django_db
def test_a_direct_save_saves_neither_an_ignored_file_nor_an_ignored_folder(
    site, mock_site_context, committed_content_repo
):
    _write_ignored_content(committed_content_repo)

    save_content_to_db(committed_content_repo, site.name)

    assert set(Topic.objects.values_list("title", flat=True)) == {"A Topic"}


@pytest.mark.django_db
def test_a_direct_save_does_not_auto_discover_an_ignored_child(
    site, mock_site_context, tmp_path: Path
):
    repo_dir = tmp_path / "repo"
    init_repo(repo_dir)
    course_dir = repo_dir / "course"
    (course_dir / "skipped").mkdir(parents=True)
    (course_dir / "Course.md").write_text(
        "---\ncontent_type: COURSE\ntitle: A Course\n"
        "uuid: 10000000-0000-0000-0000-0000000000b1\n---\n"
    )
    (course_dir / "kept.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Kept\n"
        "uuid: 10000000-0000-0000-0000-0000000000b2\n---\n"
    )
    (course_dir / "skipped" / "skipped.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Skipped\n"
        "uuid: 10000000-0000-0000-0000-0000000000b3\n---\n"
    )
    (repo_dir / ".fls-content.yaml").write_text("ignore:\n  - course/skipped\n")
    commit_all(repo_dir)

    save_content_to_db(repo_dir, site.name)

    assert set(Topic.objects.values_list("title", flat=True)) == {"Kept"}


@pytest.mark.django_db
def test_a_children_entry_naming_an_ignored_path_fails_the_command(
    site, mock_site_context, committed_content_repo
):
    (committed_content_repo / "Course.md").write_text(
        "---\ncontent_type: COURSE\ntitle: A Course\n"
        "uuid: 10000000-0000-0000-0000-0000000000b4\n"
        "children:\n  - path: notes.md\n---\n"
    )
    _write_ignored_content(committed_content_repo)

    with pytest.raises(ContentValidationError) as exc_info:
        _save_from_repo(committed_content_repo, site)

    assert [p.code for p in exc_info.value.problems] == ["child_ignored"]
    assert "notes.md" in str(exc_info.value)

    assert Course.objects.count() == 0


@pytest.mark.django_db
def test_a_malformed_ignore_entry_is_refused_before_the_git_check_naming_the_entry(
    site, mock_site_context, committed_content_repo
):
    (committed_content_repo / ".fls-content.yaml").write_text("ignore:\n  - /abs\n")
    (committed_content_repo / "topic.md").write_text("changed\n")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(committed_content_repo, site)

    assert exc_info.value.code == "invalid_ignore_entry"
    assert "'/abs'" in str(exc_info.value)
    assert ".fls-content.yaml" in str(exc_info.value)


@pytest.mark.django_db
def test_an_ignored_file_with_uncommitted_changes_is_refused_with_the_marker(
    site, mock_site_context, committed_content_repo
):
    _write_ignored_content(committed_content_repo)
    (committed_content_repo / "notes.md").write_text("changed\n")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(committed_content_repo, site)

    assert exc_info.value.code == "uncommitted_content"
    assert f"modified  notes.md  {IGNORED_BUT_UNCOMMITTED}" in str(exc_info.value)


@pytest.mark.django_db
def test_a_gitignored_file_on_the_ignore_list_does_not_block(
    site, mock_site_context, committed_content_repo
):
    (committed_content_repo / ".gitignore").write_text("notes.md\n")
    _write_ignored_content(committed_content_repo)

    _save_from_repo(committed_content_repo, site)

    assert Topic.objects.filter(title="A Topic").exists()


@pytest.mark.django_db
def test_a_missing_config_file_ignores_nothing(
    site, mock_site_context, committed_content_repo
):
    (committed_content_repo / "notes.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: Notes Topic\n"
        f"uuid: {IGNORED_TOPIC_UUID}\n---\n\nNotes.\n"
    )
    commit_all(committed_content_repo)

    _save_from_repo(committed_content_repo, site)

    assert set(Topic.objects.values_list("title", flat=True)) == {
        "A Topic",
        "Notes Topic",
    }


@pytest.mark.django_db
def test_a_committed_symlink_to_a_file_outside_the_repo_saves(
    site, mock_site_context, tmp_path: Path, committed_content_repo
):
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"shared image")
    (committed_content_repo / "img.png").symlink_to(outside)
    commit_all(committed_content_repo)

    _save_from_repo(committed_content_repo, site)

    assert Topic.objects.filter(title="A Topic").exists()


@pytest.mark.django_db
def test_a_source_path_holding_a_submodule_is_refused_naming_the_submodule(
    site, mock_site_context, committed_content_repo
):
    add_committed_submodule(committed_content_repo, "assets")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(committed_content_repo, site)

    assert exc_info.value.code == "git_submodules"
    message = str(exc_info.value)
    assert "  assets" in message
    assert Topic.objects.count() == 0


@pytest.mark.django_db
def test_an_ignored_source_path_is_refused(
    site, mock_site_context, committed_content_repo
):
    _write_ignored_content(committed_content_repo)

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(committed_content_repo / "drafts", site)

    assert exc_info.value.code == "source_path_ignored"
    assert "drafts" in str(exc_info.value)
    assert Topic.objects.count() == 0


@pytest.mark.django_db
def test_an_ignored_file_given_as_the_source_path_is_refused(
    site, mock_site_context, committed_content_repo
):
    _write_ignored_content(committed_content_repo)

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(committed_content_repo / "notes.md", site)

    assert exc_info.value.code == "source_path_ignored"
    assert Topic.objects.count() == 0


@pytest.mark.django_db
def test_an_ignore_entry_naming_the_whole_repo_is_refused(
    site, mock_site_context, committed_content_repo
):
    (committed_content_repo / ".fls-content.yaml").write_text("ignore:\n  - .\n")
    commit_all(committed_content_repo)

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(committed_content_repo, site)

    assert exc_info.value.code == "invalid_ignore_entry"
    assert "'.'" in str(exc_info.value)


@pytest.mark.django_db
def test_a_source_path_with_no_content_files_is_refused(
    site, mock_site_context, committed_content_repo
):
    (committed_content_repo / "images").mkdir()
    (committed_content_repo / "images" / "notes.txt").write_text("no content\n")
    commit_all(committed_content_repo)

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repo(committed_content_repo / "images", site)

    assert exc_info.value.code == "no_content_files"
    assert ContentSave.objects.count() == 0


@pytest.mark.django_db
def test_a_form_question_in_a_page_file_without_a_form_page_fails_validation(
    site, mock_site_context, committed_content_repo
):
    form_dir = committed_content_repo / "a-form"
    form_dir.mkdir()
    (form_dir / "form.md").write_text(
        "---\ncontent_type: FORM\ntitle: A Form\nstrategy: UNSCORED\n"
        "uuid: 10000000-0000-0000-0000-0000000000c1\n---\n"
    )
    (form_dir / "1. page.yaml").write_text(
        "---\ncontent_type: FORM_QUESTION\nquestion: Full name?\n"
        "slug: full_name\ntype: short_text\n"
    )
    commit_all(committed_content_repo)

    with pytest.raises(ContentValidationError) as exc_info:
        _save_from_repo(committed_content_repo, site)

    assert [p.code for p in exc_info.value.problems] == ["section_outside_page"]
    assert Topic.objects.count() == 0


@pytest.mark.django_db(transaction=True)
def test_the_removal_report_is_printed_after_the_load_commits(
    site: Site, mock_site_context: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    printed_inside_a_transaction: list[bool] = []

    def record_echo(message: str) -> None:
        printed_inside_a_transaction.append(connection.in_atomic_block)

    with tempfile.TemporaryDirectory() as tmpdir:
        course_dir = Path(tmpdir) / "moving"
        _write_course_placing_or_referencing_part(
            course_dir, COURSE_UUID, reference=False
        )
        save_content_to_db(course_dir, site.name)
        _write_course_placing_or_referencing_part(
            course_dir, COURSE_UUID, reference=True
        )
        monkeypatch.setattr(
            "freedom_ls.content_engine.management.commands.content_save.click.echo",
            record_echo,
        )

        save_content_to_db(course_dir, site.name)

    assert printed_inside_a_transaction == [False, False, False]


_DRAW_FORM_UUID = "40000000-0000-0000-0000-000000000001"
_DRAW_PAGE_UUID = "40000000-0000-0000-0000-000000000002"


def _write_quiz_with_draw(directory: Path, *, draw: int | None) -> None:
    directory.mkdir(exist_ok=True)
    (directory / "form.md").write_text(f"""---
content_type: FORM
strategy: QUIZ
quiz_show_incorrect: true
quiz_pass_percentage: 70
title: Drawn quiz
uuid: {_DRAW_FORM_UUID}
---
""")
    draw_line = f"draw: {draw}\n" if draw is not None else ""
    (directory / "1. page.yaml").write_text(f"""---
content_type: FORM_PAGE
title: Pool
uuid: {_DRAW_PAGE_UUID}
{draw_line}---
question: Which one?
type: multiple_choice
options:
  - text: "A"
    value: "a"
    correct: true
  - text: "B"
    value: "b"
""")


@pytest.mark.django_db
def test_a_page_draw_is_stored_and_then_cleared(site, mock_site_context, tmp_path):
    _write_quiz_with_draw(tmp_path / "quiz", draw=2)
    save_content_to_db(tmp_path, site.name)
    assert FormPage.objects.get(id=_DRAW_PAGE_UUID).draw == 2

    _write_quiz_with_draw(tmp_path / "quiz", draw=None)
    save_content_to_db(tmp_path, site.name)

    assert FormPage.objects.get(id=_DRAW_PAGE_UUID).draw is None


_BANK_FORM_UUIDS = {
    "a": "40000000-0000-0000-0000-00000000000a",
    "b": "40000000-0000-0000-0000-00000000000b",
}
_BANK_QUESTION_UUIDS = {
    "one": "40000000-0000-0000-0000-000000000001",
    "two": "40000000-0000-0000-0000-000000000002",
}
_BANK_PAGE_UUIDS = {
    "a": "40000000-0000-0000-0000-0000000000a1",
    "b": "40000000-0000-0000-0000-0000000000b1",
}


def _write_bank_form(directory: Path, form: str, questions: list[str]) -> None:
    """A one-page form `form` holding the questions named in `questions`."""
    directory.mkdir(exist_ok=True)
    (directory / "form.md").write_text(f"""---
content_type: FORM
strategy: UNSCORED
title: Form {form}
uuid: {_BANK_FORM_UUIDS[form]}
---
""")
    body = "".join(
        f"""---
question: Question {name}?
type: multiple_choice
uuid: {_BANK_QUESTION_UUIDS[name]}
options:
  - text: "Yes"
    value: "yes"
    correct: true
  - text: "No"
    value: "no"
"""
        for name in questions
    )
    (directory / "1. page.yaml").write_text(f"""---
content_type: FORM_PAGE
title: Page {form}
uuid: {_BANK_PAGE_UUIDS[form]}
{body}""")


def _dropped_question_ids() -> set[uuid.UUID]:
    return set(
        FormQuestion._base_manager.filter(
            dropped_from_source_at__isnull=False
        ).values_list("pk", flat=True)
    )


@pytest.fixture
def dropped_signal_ids() -> Iterator[list[list[uuid.UUID]]]:
    received: list[list[uuid.UUID]] = []

    def collect(
        sender: object, question_ids: list[uuid.UUID], **kwargs: object
    ) -> None:
        received.append(question_ids)

    form_questions_dropped.connect(collect)
    yield received
    form_questions_dropped.disconnect(collect)


@pytest.mark.django_db
def test_a_question_removed_from_its_file_is_marked_dropped(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_bank_form(tmp_path / "a", "a", ["one", "two"])
    save_content_to_db(tmp_path, site.name)
    _write_bank_form(tmp_path / "a", "a", ["one"])

    save_content_to_db(tmp_path, site.name)

    assert _dropped_question_ids() == {uuid.UUID(_BANK_QUESTION_UUIDS["two"])}


@pytest.mark.django_db
def test_a_question_restored_to_its_file_is_unmarked(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_bank_form(tmp_path / "a", "a", ["one", "two"])
    save_content_to_db(tmp_path, site.name)
    _write_bank_form(tmp_path / "a", "a", ["one"])
    save_content_to_db(tmp_path, site.name)
    _write_bank_form(tmp_path / "a", "a", ["one", "two"])

    save_content_to_db(tmp_path, site.name)

    assert _dropped_question_ids() == set()


@pytest.mark.django_db
def test_a_question_moved_between_two_form_files_is_not_marked(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_bank_form(tmp_path / "a", "a", ["one", "two"])
    _write_bank_form(tmp_path / "b", "b", [])
    save_content_to_db(tmp_path, site.name)
    _write_bank_form(tmp_path / "a", "a", ["one"])
    _write_bank_form(tmp_path / "b", "b", ["two"])

    save_content_to_db(tmp_path, site.name)

    assert _dropped_question_ids() == set()


@pytest.mark.django_db
def test_loading_one_form_does_not_mark_another_forms_questions(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_bank_form(tmp_path / "a", "a", ["one"])
    _write_bank_form(tmp_path / "b", "b", ["two"])
    save_content_to_db(tmp_path, site.name)

    save_content_to_db(tmp_path / "a", site.name)

    assert _dropped_question_ids() == set()


@pytest.mark.django_db
def test_the_dropped_signal_carries_the_dropped_question_ids(
    site: Site, mock_site_context: Site, tmp_path: Path, dropped_signal_ids
) -> None:
    _write_bank_form(tmp_path / "a", "a", ["one", "two"])
    save_content_to_db(tmp_path, site.name)
    _write_bank_form(tmp_path / "a", "a", ["one"])

    save_content_to_db(tmp_path, site.name)

    assert dropped_signal_ids == [[uuid.UUID(_BANK_QUESTION_UUIDS["two"])]]


@pytest.mark.django_db
def test_a_saved_quiz_stores_the_declaration_keys(
    site: Site, mock_site_context: object, tmp_path: Path
) -> None:
    quiz_dir = tmp_path / "declared quiz"
    quiz_dir.mkdir()
    (quiz_dir / "form.md").write_text(f"""---
content_type: FORM
strategy: QUIZ
title: Declared quiz
uuid: {_SHUFFLE_FORM_UUID}
quiz_show_incorrect: true
quiz_pass_percentage: 70
requires_declaration: true
declaration_text: I did this myself.
---
""")

    save_content_to_db(tmp_path, site.name)

    form = Form.objects.get(id=_SHUFFLE_FORM_UUID)
    assert (form.requires_declaration, form.declaration_text) == (
        True,
        "I did this myself.",
    )


@pytest.mark.django_db
def test_removing_the_declaration_keys_resets_them_on_the_next_save(
    site: Site, mock_site_context: object, tmp_path: Path
) -> None:
    quiz_dir = tmp_path / "declared quiz"
    quiz_dir.mkdir()
    form_md = quiz_dir / "form.md"
    form_md.write_text(f"""---
content_type: FORM
strategy: QUIZ
title: Declared quiz
uuid: {_SHUFFLE_FORM_UUID}
quiz_show_incorrect: true
quiz_pass_percentage: 70
requires_declaration: true
declaration_text: I did this myself.
---
""")
    save_content_to_db(tmp_path, site.name)

    form_md.write_text(f"""---
content_type: FORM
strategy: QUIZ
title: Declared quiz
uuid: {_SHUFFLE_FORM_UUID}
quiz_show_incorrect: true
quiz_pass_percentage: 70
---
""")
    save_content_to_db(tmp_path, site.name)

    form = Form.objects.get(id=_SHUFFLE_FORM_UUID)
    assert (form.requires_declaration, form.declaration_text) == (False, "")


@pytest.mark.django_db
def test_a_removed_forms_question_is_retired_without_being_marked_dropped(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    dropped_signal_ids: list[list[uuid.UUID]],
) -> None:
    """One run drops a question from a form that stays and removes another form whole.

    Both questions retire. Only the one whose form was loaded is marked dropped
    and announced, so the removed form's question keeps its revision rows.
    """
    one, two = (uuid.UUID(_BANK_QUESTION_UUIDS[name]) for name in ("one", "two"))
    _write_bank_form(tmp_path / "a", "a", ["one"])
    _write_bank_form(tmp_path / "b", "b", ["two"])
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    _write_bank_form(tmp_path / "a", "a", [])
    shutil.rmtree(tmp_path / "b")

    save_content_to_db(tmp_path, site.name, retire_missing=True)

    retired = set(
        FormQuestion._base_manager.filter(retired_at__isnull=False).values_list(
            "pk", flat=True
        )
    )
    assert (retired, _dropped_question_ids(), dropped_signal_ids) == (
        {one, two},
        {one},
        [[one]],
    )


# Retiring rows a save run no longer finds in the source.

RETIRED_AT_RUN = datetime(2026, 5, 1, 9, 30, tzinfo=UTC)
LATER_RUN = datetime(2026, 5, 2, 9, 30, tzinfo=UTC)

CATEGORY_UUID = "50000000-0000-0000-0000-000000000001"
ARTICLE_UUID = "50000000-0000-0000-0000-000000000002"
SOLO_COURSE_UUID = "50000000-0000-0000-0000-000000000003"
MAIN_COURSE_UUID = "50000000-0000-0000-0000-000000000004"
LOOSE_TOPIC_UUID = "50000000-0000-0000-0000-000000000005"
LOOSE_ACTIVITY_UUID = "50000000-0000-0000-0000-000000000006"
PART_UUID = "50000000-0000-0000-0000-000000000007"
PART_TOPIC_UUID = "50000000-0000-0000-0000-000000000008"
FORM_UUID = "50000000-0000-0000-0000-000000000009"
PAGE_UUID = "50000000-0000-0000-0000-00000000000a"
FORM_CONTENT_UUID = "50000000-0000-0000-0000-00000000000b"
QUESTION_UUID = "50000000-0000-0000-0000-00000000000c"
OPTION_A_UUID = "50000000-0000-0000-0000-00000000000d"
OPTION_B_UUID = "50000000-0000-0000-0000-00000000000e"


def _form_page_yaml(
    *, with_content: bool = True, with_question: bool = True, with_option_b: bool = True
) -> str:
    option_b = (
        f"  - text: Blue\n    value: 2\n    uuid: {OPTION_B_UUID}\n"
        if with_option_b
        else ""
    )
    question = (
        "---\ncontent_type: FORM_QUESTION\nquestion: Favourite colour?\n"
        f"type: multiple_choice\nrequired: true\nuuid: {QUESTION_UUID}\noptions:\n"
        f"  - text: Red\n    value: 1\n    uuid: {OPTION_A_UUID}\n{option_b}"
        if with_question
        else ""
    )
    content = (
        f"---\ncontent_type: FORM_CONTENT\ncontent: Read first\nuuid: {FORM_CONTENT_UUID}\n"
        if with_content
        else ""
    )
    return (
        f"---\ncontent_type: FORM_PAGE\ntitle: Page\nuuid: {PAGE_UUID}\n"
        f"{content}{question}"
    )


def _write_source_with_one_of_each(root: Path, **page_flags: bool) -> None:
    """A source holding one row of every retirable model, each from its own file where
    the model allows it."""
    (root / "categories.yaml").write_text(
        "---\ncontent_type: COURSE_CATEGORIES\ncategories:\n"
        f"  - slug: tech\n    title: Tech\n    uuid: {CATEGORY_UUID}\n"
    )
    (root / "article.md").write_text(
        f"---\ncontent_type: ARTICLE\ntitle: News\npublished_on: 2026-03-04\n"
        f"uuid: {ARTICLE_UUID}\n---\n\nBody text.\n"
    )
    (root / "handout.txt").write_text("Handout text")
    (root / "loose_topic.md").write_text(
        f"---\ncontent_type: TOPIC\ntitle: Loose topic\nuuid: {LOOSE_TOPIC_UUID}\n---\n\nText\n"
    )
    (root / "loose_activity.md").write_text(
        f"---\ncontent_type: ACTIVITY\ntitle: Loose activity\nuuid: {LOOSE_ACTIVITY_UUID}\n"
        "---\n\nText\n"
    )
    (root / "solo").mkdir(exist_ok=True)
    (root / "solo" / "course.md").write_text(
        f"---\ncontent_type: COURSE\ntitle: Solo course\nuuid: {SOLO_COURSE_UUID}\n---\n"
    )
    main = root / "main"
    (main / "01. Part").mkdir(parents=True, exist_ok=True)
    (main / "course.md").write_text(
        f"---\ncontent_type: COURSE\ntitle: Main course\nuuid: {MAIN_COURSE_UUID}\n---\n"
    )
    (main / "01. Part" / "part.yaml").write_text(
        f"---\ncontent_type: COURSE_PART\ntitle: Part\nuuid: {PART_UUID}\n"
    )
    _write_topic(main / "01. Part", "01. inside.md", "Inside", PART_TOPIC_UUID)
    (root / "form").mkdir(exist_ok=True)
    (root / "form" / "form.md").write_text(
        f"---\ncontent_type: FORM\nstrategy: UNSCORED\ntitle: Survey\nuuid: {FORM_UUID}\n"
        "---\n\nIntro\n"
    )
    (root / "form" / "1. page.yaml").write_text(_form_page_yaml(**page_flags))


def _remove_path(*parts: str) -> Callable[[Path], None]:
    def remove(root: Path) -> None:
        target = root.joinpath(*parts)
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()

    return remove


def _rewrite_form_page(**page_flags: bool) -> Callable[[Path], None]:
    def rewrite(root: Path) -> None:
        (root / "form" / "1. page.yaml").write_text(_form_page_yaml(**page_flags))

    return rewrite


# Each case removes one thing from the source and names the row that goes with it.
REMOVALS = {
    "course": (Course, {"pk": SOLO_COURSE_UUID}, _remove_path("solo")),
    "course_part": (CoursePart, {"pk": PART_UUID}, _remove_path("main", "01. Part")),
    "topic": (Topic, {"pk": LOOSE_TOPIC_UUID}, _remove_path("loose_topic.md")),
    "activity": (
        Activity,
        {"pk": LOOSE_ACTIVITY_UUID},
        _remove_path("loose_activity.md"),
    ),
    "article": (Article, {"pk": ARTICLE_UUID}, _remove_path("article.md")),
    "form": (Form, {"pk": FORM_UUID}, _remove_path("form")),
    "form_page": (FormPage, {"pk": PAGE_UUID}, _remove_path("form", "1. page.yaml")),
    "form_content": (
        FormContent,
        {"pk": FORM_CONTENT_UUID},
        _rewrite_form_page(with_content=False),
    ),
    "form_question": (
        FormQuestion,
        {"pk": QUESTION_UUID},
        _rewrite_form_page(with_question=False),
    ),
    "question_option": (
        QuestionOption,
        {"pk": OPTION_B_UUID},
        _rewrite_form_page(with_option_b=False),
    ),
    "course_category": (
        CourseCategory,
        {"pk": CATEGORY_UUID},
        _remove_path("categories.yaml"),
    ),
    "file": (File, {"file_path": "handout.txt"}, _remove_path("handout.txt")),
}
REMOVAL_CASES = [
    pytest.param(model, lookup, remove, id=name)
    for name, (model, lookup, remove) in REMOVALS.items()
]


@pytest.mark.django_db
@pytest.mark.parametrize(("model", "lookup", "remove"), REMOVAL_CASES)
def test_save_run_retires_a_row_missing_from_the_source_at_the_run_time(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    model: type[BaseContent] | type[QuestionOption] | type[File],
    lookup: dict[str, object],
    remove: Callable[[Path], None],
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    remove(tmp_path)

    with time_machine.travel(RETIRED_AT_RUN, tick=False):
        save_content_to_db(
            tmp_path, site.name, retire_missing=True, allow_course_retire=True
        )

    row = model._base_manager.get(site=site, **lookup)
    assert (row.retired_at, row.updated_at) == (RETIRED_AT_RUN, RETIRED_AT_RUN)


@pytest.mark.django_db
@pytest.mark.parametrize(("model", "lookup", "remove"), REMOVAL_CASES)
def test_save_run_makes_a_retired_row_live_when_it_returns_to_the_source(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    model: type[BaseContent] | type[QuestionOption] | type[File],
    lookup: dict[str, object],
    remove: Callable[[Path], None],
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    remove(tmp_path)
    save_content_to_db(
        tmp_path, site.name, retire_missing=True, allow_course_retire=True
    )
    assert model._base_manager.get(site=site, **lookup).is_retired

    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert model._base_manager.get(site=site, **lookup).retired_at is None


@pytest.mark.django_db
def test_save_run_keeps_a_row_live_when_any_one_source_path_names_it(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    _write_topic(first, "one.md", "One", LOOSE_TOPIC_UUID)
    _write_topic(second, "two.md", "Two", PART_TOPIC_UUID)

    save_content_to_db([first, second], site.name, retire_missing=True)
    save_content_to_db([first, second], site.name, retire_missing=True)

    assert Topic._base_manager.filter(retired_at__isnull=False).count() == 0


@pytest.mark.django_db
def test_save_run_leaves_retired_at_alone_when_an_identical_run_repeats(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    _remove_path("loose_topic.md")(tmp_path)
    with time_machine.travel(RETIRED_AT_RUN, tick=False):
        save_content_to_db(tmp_path, site.name, retire_missing=True)

    with time_machine.travel(LATER_RUN, tick=False):
        save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert Topic._base_manager.get(pk=LOOSE_TOPIC_UUID).retired_at == RETIRED_AT_RUN


@pytest.mark.django_db
def test_save_run_without_retire_missing_retires_nothing(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name)
    _remove_path("loose_topic.md")(tmp_path)

    save_content_to_db(tmp_path, site.name)

    assert Topic._base_manager.get(pk=LOOSE_TOPIC_UUID).retired_at is None


@pytest.mark.django_db
def test_save_run_that_fails_after_the_sweep_leaves_every_retired_at_as_it_was(
    site: Site, mock_site_context: Site, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    _remove_path("loose_topic.md")(tmp_path)
    monkeypatch.setattr(
        ContentSaveSource.objects,
        "bulk_create",
        Mock(side_effect=RuntimeError("storage went away")),
    )

    with pytest.raises(RuntimeError, match="storage went away"):
        save_content_to_db(
            tmp_path,
            site.name,
            retire_missing=True,
            source_commits=[SourceCommit(path=tmp_path, repo_path="", commit="abc")],
        )

    assert Topic._base_manager.get(pk=LOOSE_TOPIC_UUID).retired_at is None


@pytest.mark.django_db
def test_save_run_applies_a_returning_rows_content_change_in_the_run_that_un_retires_it(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    _remove_path("loose_topic.md")(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    _write_topic(tmp_path, "loose_topic.md", "Renamed topic", LOOSE_TOPIC_UUID)

    save_content_to_db(tmp_path, site.name, retire_missing=True)

    topic = Topic._base_manager.get(pk=LOOSE_TOPIC_UUID)
    assert (topic.retired_at, topic.title) == (None, "Renamed topic")


def _save_one_of_each_then_drop_the_solo_course(site: Site, root: Path) -> None:
    _write_source_with_one_of_each(root)
    save_content_to_db(root, site.name, retire_missing=True)
    _remove_path("solo")(root)


@pytest.mark.django_db
def test_run_missing_a_live_course_is_refused_naming_its_title_and_uuid(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _save_one_of_each_then_drop_the_solo_course(site, tmp_path)

    with pytest.raises(SaveRefusal) as exc_info:
        save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert exc_info.value.code == "course_retire"
    assert f"Solo course ({SOLO_COURSE_UUID})" in str(exc_info.value)
    assert "Main course" not in str(exc_info.value)


@pytest.mark.django_db
def test_run_missing_a_live_course_is_refused_before_any_write(
    site: Site, mock_site_context: Site, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _save_one_of_each_then_drop_the_solo_course(site, tmp_path)
    (tmp_path / "new_topic.md").write_text(
        "---\ncontent_type: TOPIC\ntitle: New topic\n---\n\nText\n"
    )
    before = (tmp_path / "new_topic.md").read_text()
    sent: list[Path] = []
    monkeypatch.setattr(
        "freedom_ls.content_engine.management.commands.content_save.save_file_to_db",
        lambda file_path, *args: sent.append(file_path),
    )

    with pytest.raises(SaveRefusal) as exc_info:
        save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert exc_info.value.code == "course_retire"
    assert (
        Topic._base_manager.filter(title="New topic").count(),
        sent,
        (tmp_path / "new_topic.md").read_text(),
        Course._base_manager.get(pk=SOLO_COURSE_UUID).retired_at,
    ) == (0, [], before, None)


@pytest.mark.django_db
def test_run_missing_a_live_course_retires_it_when_course_retire_is_allowed(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _save_one_of_each_then_drop_the_solo_course(site, tmp_path)

    save_content_to_db(
        tmp_path, site.name, retire_missing=True, allow_course_retire=True
    )

    assert Course._base_manager.get(pk=SOLO_COURSE_UUID).is_retired


@pytest.mark.django_db
def test_run_missing_only_an_already_retired_course_is_not_refused(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _save_one_of_each_then_drop_the_solo_course(site, tmp_path)
    save_content_to_db(
        tmp_path, site.name, retire_missing=True, allow_course_retire=True
    )

    save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert Course._base_manager.get(pk=SOLO_COURSE_UUID).is_retired


@pytest.mark.django_db
def test_run_without_retire_missing_does_not_refuse_a_missing_course(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _save_one_of_each_then_drop_the_solo_course(site, tmp_path)

    save_content_to_db(tmp_path, site.name)

    assert Course._base_manager.get(pk=SOLO_COURSE_UUID).retired_at is None


@pytest.mark.django_db
def test_run_that_sweeps_a_course_the_guard_missed_is_refused_and_rolled_back(
    site: Site, mock_site_context: Site, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _save_one_of_each_then_drop_the_solo_course(site, tmp_path)
    monkeypatch.setattr(
        "freedom_ls.content_engine.management.commands.content_save._refuse_course_retire",
        lambda site, sources, content_repo=None: None,
    )

    with pytest.raises(SaveRefusal) as exc_info:
        save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert exc_info.value.code == "course_retire"
    assert "Solo course" in str(exc_info.value)
    assert Course._base_manager.get(pk=SOLO_COURSE_UUID).retired_at is None


def _count_line(output: str) -> str:
    return next(line for line in output.splitlines() if line.startswith("Retired:"))


def _retirement_counts(output: str) -> list[str]:
    """Each count on the count line, with the models it names."""
    return re.findall(r"[\w-]+: \d+(?: \([^)]*\))?", _count_line(output))


@pytest.mark.django_db
def test_run_reports_each_retired_and_un_retired_model_with_its_count(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    _remove_path("loose_topic.md")(tmp_path)
    capsys.readouterr()
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    first_counts = _retirement_counts(capsys.readouterr().out)
    _write_topic(tmp_path, "loose_topic.md", "Loose topic", LOOSE_TOPIC_UUID)
    _remove_path("loose_activity.md")(tmp_path)

    save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert (first_counts, _retirement_counts(capsys.readouterr().out)) == (
        ["Retired: 1 (Topic 1)", "Un-retired: 0"],
        ["Retired: 1 (Activity 1)", "Un-retired: 1 (Topic 1)"],
    )


@pytest.mark.django_db
def test_run_names_models_in_retirable_order_when_several_are_retired(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    capsys.readouterr()
    _remove_path("loose_activity.md")(tmp_path)
    _remove_path("loose_topic.md")(tmp_path)

    save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert _retirement_counts(capsys.readouterr().out) == [
        "Retired: 2 (Topic 1, Activity 1)",
        "Un-retired: 0",
    ]


@pytest.mark.django_db
def test_identical_second_run_reports_nothing_retired_or_un_retired(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    capsys.readouterr()

    save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert _count_line(capsys.readouterr().out) == "Retired: 0. Un-retired: 0."


@pytest.mark.django_db
def test_run_that_rolls_back_prints_no_retire_count_line(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _save_one_of_each_then_drop_the_solo_course(site, tmp_path)
    capsys.readouterr()

    with pytest.raises(SaveRefusal) as exc_info:
        save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert exc_info.value.code == "course_retire"
    assert "Retired:" not in capsys.readouterr().out


@pytest.mark.django_db
def test_run_without_retire_missing_prints_no_retire_count_line(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_source_with_one_of_each(tmp_path)

    save_content_to_db(tmp_path, site.name)

    assert "Retired:" not in capsys.readouterr().out


def _write_imposter_article(tmp_path: Path) -> None:
    _write_article(
        tmp_path,
        "other/launch.md",
        "content_type: ARTICLE\ntitle: Imposter\npublished_on: 2026-03-05\n",
    )


def _write_category_reusing_start_here_slug(tmp_path: Path) -> None:
    (tmp_path / "course_categories.yaml").write_text(
        "---\ncontent_type: COURSE_CATEGORIES\ncategories:\n"
        "  - slug: start-here\n    title: Start here, again\n"
    )


def _save_launch_article(site: Site, tmp_path: Path) -> None:
    _write_article(
        tmp_path,
        "writing/launch.md",
        "content_type: ARTICLE\ntitle: Launch\npublished_on: 2026-03-04\n",
    )
    save_content_to_db(tmp_path, site.name)


@pytest.mark.django_db
def test_article_slug_refusal_names_a_retired_owner(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _save_launch_article(site, tmp_path)
    retire(Article._base_manager.get(site=site))
    _write_imposter_article(tmp_path)

    with pytest.raises(ContentValidationError) as exc_info:
        save_content_to_db(tmp_path, site.name)

    assert [p.code for p in exc_info.value.problems] == ["slug_taken"]
    assert "Article" in str(exc_info.value)
    assert "retired" in str(exc_info.value)


@pytest.mark.django_db
def test_article_slug_refusal_for_a_live_owner_omits_retired(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _save_launch_article(site, tmp_path)
    _write_imposter_article(tmp_path)

    with pytest.raises(ContentValidationError) as exc_info:
        save_content_to_db(tmp_path, site.name)

    assert [p.code for p in exc_info.value.problems] == ["slug_taken"]
    assert "Article" in str(exc_info.value)
    assert "retired" not in str(exc_info.value)


@pytest.mark.django_db
def test_category_slug_refusal_names_a_retired_owner(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    owner = CourseCategoryFactory(slug="start-here", title="Start here")
    retire(CourseCategory._base_manager.get(pk=owner.pk))
    _write_category_reusing_start_here_slug(tmp_path)

    with pytest.raises(ContentValidationError) as exc_info:
        save_content_to_db(tmp_path, site.name)

    assert [p.code for p in exc_info.value.problems] == ["category_slug_taken"]
    assert "CourseCategory" in str(exc_info.value)
    assert "retired" in str(exc_info.value)


@pytest.mark.django_db
def test_category_slug_refusal_for_a_live_owner_omits_retired(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    CourseCategoryFactory(slug="start-here", title="Start here")
    _write_category_reusing_start_here_slug(tmp_path)

    with pytest.raises(ContentValidationError) as exc_info:
        save_content_to_db(tmp_path, site.name)

    assert [p.code for p in exc_info.value.problems] == ["category_slug_taken"]
    assert "CourseCategory" in str(exc_info.value)
    assert "retired" not in str(exc_info.value)


@pytest.fixture
def retirement_signal_courses() -> Iterator[list[uuid.UUID]]:
    """The pk of the course each `course_retirement_changed` send names."""
    sent: list[uuid.UUID] = []

    def receiver(sender: type[Course], course: Course, **kwargs: object) -> None:
        sent.append(course.pk)

    course_retirement_changed.connect(receiver, weak=False)
    yield sent
    course_retirement_changed.disconnect(receiver)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "remove",
    [
        pytest.param(_remove_path("main", "01. Part", "01. inside.md"), id="topic"),
        pytest.param(_remove_path("main", "01. Part"), id="part_with_its_topic"),
    ],
)
def test_run_sends_the_retirement_signal_once_for_the_course_of_a_retired_row(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    retirement_signal_courses: list[uuid.UUID],
    remove: Callable[[Path], None],
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    retirement_signal_courses.clear()
    remove(tmp_path)

    save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert retirement_signal_courses == [uuid.UUID(MAIN_COURSE_UUID)]


@pytest.mark.django_db
def test_run_sends_the_retirement_signal_for_the_course_of_a_topic_inside_a_retired_part(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    retirement_signal_courses: list[uuid.UUID],
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    retirement_signal_courses.clear()
    (tmp_path / "main" / "01. Part" / "part.yaml").unlink()

    save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert retirement_signal_courses == [uuid.UUID(MAIN_COURSE_UUID)]


@pytest.mark.django_db
def test_run_sends_the_retirement_signal_for_the_course_of_an_un_retired_topic(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    retirement_signal_courses: list[uuid.UUID],
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    _remove_path("main", "01. Part", "01. inside.md")(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    retirement_signal_courses.clear()
    _write_topic(
        tmp_path / "main" / "01. Part", "01. inside.md", "Inside", PART_TOPIC_UUID
    )

    save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert retirement_signal_courses == [uuid.UUID(MAIN_COURSE_UUID)]


@pytest.mark.django_db
def test_run_sends_no_retirement_signal_when_a_topic_outside_every_course_retires(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    retirement_signal_courses: list[uuid.UUID],
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)
    _remove_path("loose_topic.md")(tmp_path)

    save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert retirement_signal_courses == []


@pytest.mark.django_db
def test_run_sends_no_retirement_signal_when_nothing_changes(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    retirement_signal_courses: list[uuid.UUID],
) -> None:
    _write_source_with_one_of_each(tmp_path)
    save_content_to_db(tmp_path, site.name, retire_missing=True)

    save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert retirement_signal_courses == []


def _committed_repo_with_course_and_topic(directory: Path) -> Path:
    directory.mkdir()
    (directory / "solo").mkdir()
    (directory / "solo" / "course.md").write_text(
        f"---\ncontent_type: COURSE\ntitle: Solo course\nuuid: {SOLO_COURSE_UUID}\n---\n"
    )
    (directory / "loose_topic.md").write_text(
        _topic_text("Loose topic", LOOSE_TOPIC_UUID)
    )
    init_repo(directory)
    commit_all(directory)
    return directory


@pytest.mark.django_db
def test_command_retires_a_deleted_committed_file_and_prints_the_count_line(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = _committed_repo_with_course_and_topic(tmp_path / "repo")
    _save_from_repos(site, repo)
    (repo / "loose_topic.md").unlink()
    commit_all(repo)
    capsys.readouterr()

    _save_from_repos(site, repo)

    assert Topic._base_manager.get(pk=LOOSE_TOPIC_UUID).is_retired
    assert _retirement_counts(capsys.readouterr().out) == [
        "Retired: 1 (Topic 1)",
        "Un-retired: 0",
    ]


@pytest.mark.django_db
def test_command_run_missing_a_course_is_refused_without_a_count_line(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = _committed_repo_with_course_and_topic(tmp_path / "repo")
    _save_from_repos(site, repo)
    shutil.rmtree(repo / "solo")
    commit_all(repo)
    capsys.readouterr()

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repos(site, repo)

    assert exc_info.value.code == "course_retire"
    assert "Retired:" not in capsys.readouterr().out
    assert not Course._base_manager.get(pk=SOLO_COURSE_UUID).is_retired


@pytest.mark.django_db
def test_command_run_missing_a_course_with_the_flag_retires_the_course(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    repo = _committed_repo_with_course_and_topic(tmp_path / "repo")
    _save_from_repos(site, repo)
    shutil.rmtree(repo / "solo")
    commit_all(repo)
    drop_ambient_request()

    call_command(
        "content_save", str(repo), site.name, "--allow-course-retire", "--traceback"
    )

    assert Course._base_manager.get(pk=SOLO_COURSE_UUID).is_retired


@pytest.mark.django_db
def test_save_run_keeps_both_options_of_a_question_live_when_they_share_a_value(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_source_with_one_of_each(tmp_path)
    page = tmp_path / "form" / "1. page.yaml"
    page.write_text(page.read_text().replace("value: 2", "value: 1"))

    save_content_to_db(tmp_path, site.name, retire_missing=True)
    save_content_to_db(tmp_path, site.name, retire_missing=True)

    assert [
        option.is_retired
        for option in QuestionOption._base_manager.filter(
            pk__in=[OPTION_A_UUID, OPTION_B_UUID]
        )
    ] == [False, False]


def _save_topic(
    make_temp_file: Callable[[str, str], Path],
    mock_site_context: Site,
    front_matter: str,
) -> Topic:
    temp_file = make_temp_file(
        ".md",
        f"---\ncontent_type: TOPIC\ntitle: Timed topic\n{front_matter}---\nBody\n",
    )
    (item,) = parse_single_file(temp_file)
    return cast(Topic, save_topic(item, mock_site_context, temp_file.parent))


_PRESENCE_KEYS = (
    "presence_timeout_seconds: 150\npresence_warning_seconds: 30\n"
    "presence_exit: logout\n"
)


@pytest.mark.django_db
def test_topic_presence_columns_save(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    topic = _save_topic(make_temp_file, mock_site_context, _PRESENCE_KEYS)

    assert (
        topic.presence_timeout_seconds,
        topic.presence_warning_seconds,
        topic.presence_exit,
    ) == (150, 30, "logout")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("kept_keys", "expected"),
    [
        (
            "presence_timeout_seconds: 150\npresence_exit: logout\n",
            (150, None, "logout"),
        ),
        (
            "presence_timeout_seconds: 150\npresence_warning_seconds: 30\n",
            (150, 30, None),
        ),
        ("", (None, None, None)),
    ],
)
def test_removing_a_presence_key_clears_its_column_on_the_next_load(
    make_temp_file: Callable[[str, str], Path],
    mock_site_context: Site,
    kept_keys: str,
    expected: tuple[int | None, int | None, str | None],
) -> None:
    topic = _save_topic(make_temp_file, mock_site_context, _PRESENCE_KEYS)

    reloaded = _save_topic(
        make_temp_file, mock_site_context, kept_keys + f"uuid: {topic.id}\n"
    )

    assert reloaded.pk == topic.pk
    assert (
        reloaded.presence_timeout_seconds,
        reloaded.presence_warning_seconds,
        reloaded.presence_exit,
    ) == expected


@pytest.mark.django_db
def test_topic_minimum_learning_minutes_column_saves(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    topic = _save_topic(
        make_temp_file, mock_site_context, "minimum_learning_minutes: 7\n"
    )

    assert topic.minimum_learning_minutes == 7


@pytest.mark.django_db
def test_topic_minimum_learning_estimated_column_saves(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    topic = _save_topic(
        make_temp_file, mock_site_context, "minimum_learning_estimated: true\n"
    )

    assert topic.minimum_learning_estimated is True


@pytest.mark.django_db
def test_removing_the_minimum_learning_minutes_key_clears_its_column(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    topic = _save_topic(
        make_temp_file, mock_site_context, "minimum_learning_minutes: 7\n"
    )

    reloaded = _save_topic(make_temp_file, mock_site_context, f"uuid: {topic.id}\n")

    assert (reloaded.pk, reloaded.minimum_learning_minutes) == (topic.pk, None)


@pytest.mark.django_db
def test_removing_the_minimum_learning_estimated_key_clears_its_column(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    topic = _save_topic(
        make_temp_file, mock_site_context, "minimum_learning_estimated: true\n"
    )

    reloaded = _save_topic(make_temp_file, mock_site_context, f"uuid: {topic.id}\n")

    assert (reloaded.pk, reloaded.minimum_learning_estimated) == (topic.pk, False)


def _save_part(
    make_temp_file: Callable[[str, str], Path],
    mock_site_context: Site,
    front_matter: str,
) -> CoursePart:
    temp_file = make_temp_file(
        ".yaml", f"content_type: COURSE_PART\ntitle: Timed part\n{front_matter}"
    )
    (item,) = parse_single_file(temp_file)
    return cast(CoursePart, save_course_part(item, mock_site_context, temp_file.parent))


_PRESENCE_REMOVAL_CASES = [
    (
        "presence_timeout_seconds: 150\npresence_exit: logout\n",
        (150, None, "logout"),
    ),
    (
        "presence_timeout_seconds: 150\npresence_warning_seconds: 30\n",
        (150, 30, None),
    ),
    ("", (None, None, None)),
]


@pytest.mark.django_db
def test_part_presence_columns_save(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    part = _save_part(make_temp_file, mock_site_context, _PRESENCE_KEYS)

    assert (
        part.presence_timeout_seconds,
        part.presence_warning_seconds,
        part.presence_exit,
    ) == (150, 30, "logout")


@pytest.mark.django_db
@pytest.mark.parametrize(("kept_keys", "expected"), _PRESENCE_REMOVAL_CASES)
def test_removing_a_presence_key_from_a_part_clears_its_column(
    make_temp_file: Callable[[str, str], Path],
    mock_site_context: Site,
    kept_keys: str,
    expected: tuple[int | None, int | None, str | None],
) -> None:
    part = _save_part(make_temp_file, mock_site_context, _PRESENCE_KEYS)

    reloaded = _save_part(
        make_temp_file, mock_site_context, kept_keys + f"uuid: {part.id}\n"
    )

    assert reloaded.pk == part.pk
    assert (
        reloaded.presence_timeout_seconds,
        reloaded.presence_warning_seconds,
        reloaded.presence_exit,
    ) == expected


@pytest.mark.django_db
def test_part_minimum_learning_minutes_column_saves(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    part = _save_part(
        make_temp_file, mock_site_context, "minimum_learning_minutes: 30\n"
    )

    assert part.minimum_learning_minutes == 30


@pytest.mark.django_db
def test_part_minimum_learning_estimated_column_saves(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    part = _save_part(
        make_temp_file, mock_site_context, "minimum_learning_estimated: true\n"
    )

    assert part.minimum_learning_estimated is True


@pytest.mark.django_db
def test_removing_the_minimum_learning_minutes_key_from_a_part_clears_its_column(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    part = _save_part(
        make_temp_file, mock_site_context, "minimum_learning_minutes: 30\n"
    )

    reloaded = _save_part(make_temp_file, mock_site_context, f"uuid: {part.id}\n")

    assert (reloaded.pk, reloaded.minimum_learning_minutes) == (part.pk, None)


@pytest.mark.django_db
def test_removing_the_minimum_learning_estimated_key_from_a_part_clears_its_column(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    part = _save_part(
        make_temp_file, mock_site_context, "minimum_learning_estimated: true\n"
    )

    reloaded = _save_part(make_temp_file, mock_site_context, f"uuid: {part.id}\n")

    assert (reloaded.pk, reloaded.minimum_learning_estimated) == (part.pk, False)


@pytest.mark.django_db
def test_form_presence_columns_save(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    form = _save_quiz(
        make_temp_file, mock_site_context, _QUIZ_FRONT_MATTER + _PRESENCE_KEYS
    )

    assert (
        form.presence_timeout_seconds,
        form.presence_warning_seconds,
        form.presence_exit,
    ) == (150, 30, "logout")


@pytest.mark.django_db
@pytest.mark.parametrize(("kept_keys", "expected"), _PRESENCE_REMOVAL_CASES)
def test_removing_a_presence_key_from_a_form_clears_its_column(
    make_temp_file: Callable[[str, str], Path],
    mock_site_context: Site,
    kept_keys: str,
    expected: tuple[int | None, int | None, str | None],
) -> None:
    form = _save_quiz(
        make_temp_file, mock_site_context, _QUIZ_FRONT_MATTER + _PRESENCE_KEYS
    )

    reloaded = _save_quiz(
        make_temp_file,
        mock_site_context,
        _QUIZ_FRONT_MATTER + kept_keys + f"uuid: {form.id}\n",
    )

    assert reloaded.pk == form.pk
    assert (
        reloaded.presence_timeout_seconds,
        reloaded.presence_warning_seconds,
        reloaded.presence_exit,
    ) == expected


def _save_quiz(
    make_temp_file: Callable[[str, str], Path],
    mock_site_context: Site,
    front_matter: str,
) -> Form:
    temp_file = make_temp_file(".md", f"---\ncontent_type: FORM\n{front_matter}---\n")
    (item,) = parse_single_file(temp_file)
    return cast(Form, save_form(item, mock_site_context, temp_file.parent))


_QUIZ_FRONT_MATTER = (
    "title: Timed quiz\nstrategy: QUIZ\nquiz_show_incorrect: true\n"
    "quiz_pass_percentage: 70\n"
)


@pytest.mark.django_db
def test_form_time_limit_minutes_saves(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    form = _save_quiz(
        make_temp_file,
        mock_site_context,
        _QUIZ_FRONT_MATTER + "time_limit_minutes: 45\n",
    )

    assert form.time_limit_minutes == 45


@pytest.mark.django_db
def test_removing_time_limit_minutes_clears_it_on_the_next_load(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    timed = _save_quiz(
        make_temp_file,
        mock_site_context,
        _QUIZ_FRONT_MATTER + "time_limit_minutes: 45\n",
    )

    reloaded = _save_quiz(
        make_temp_file, mock_site_context, _QUIZ_FRONT_MATTER + f"uuid: {timed.id}\n"
    )

    assert reloaded.pk == timed.pk
    assert reloaded.time_limit_minutes is None


@pytest.mark.django_db
def test_form_minimum_course_learning_minutes_saves(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    form = _save_quiz(
        make_temp_file,
        mock_site_context,
        _QUIZ_FRONT_MATTER + "minimum_course_learning_minutes: 90\n",
    )

    assert form.minimum_course_learning_minutes == 90


@pytest.mark.django_db
def test_removing_minimum_course_learning_minutes_clears_it_on_the_next_load(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    gated = _save_quiz(
        make_temp_file,
        mock_site_context,
        _QUIZ_FRONT_MATTER + "minimum_course_learning_minutes: 90\n",
    )

    reloaded = _save_quiz(
        make_temp_file, mock_site_context, _QUIZ_FRONT_MATTER + f"uuid: {gated.id}\n"
    )

    assert reloaded.pk == gated.pk
    assert reloaded.minimum_course_learning_minutes is None


@pytest.mark.django_db
def test_removing_max_attempts_resets_it_on_the_next_load(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    capped = _save_quiz(
        make_temp_file, mock_site_context, _QUIZ_FRONT_MATTER + "max_attempts: 3\n"
    )
    assert capped.max_attempts == 3

    reloaded = _save_quiz(
        make_temp_file, mock_site_context, _QUIZ_FRONT_MATTER + f"uuid: {capped.id}\n"
    )

    assert reloaded.pk == capped.pk
    assert reloaded.max_attempts == 0


@pytest.mark.django_db
def test_removing_retry_wait_minutes_resets_it_on_the_next_load(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    waiting = _save_quiz(
        make_temp_file,
        mock_site_context,
        _QUIZ_FRONT_MATTER + "retry_wait_minutes: [5, 10]\n",
    )
    assert waiting.retry_wait_minutes == [5, 10]

    reloaded = _save_quiz(
        make_temp_file, mock_site_context, _QUIZ_FRONT_MATTER + f"uuid: {waiting.id}\n"
    )

    assert reloaded.pk == waiting.pk
    assert reloaded.retry_wait_minutes == []


@pytest.mark.django_db
def test_removing_disturbance_resets_it_on_the_next_load(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    ruled = _save_quiz(
        make_temp_file,
        mock_site_context,
        _QUIZ_FRONT_MATTER + "disturbance: auto_fail\n",
    )
    assert ruled.disturbance == "auto_fail"

    reloaded = _save_quiz(
        make_temp_file, mock_site_context, _QUIZ_FRONT_MATTER + f"uuid: {ruled.id}\n"
    )

    assert reloaded.pk == ruled.pk
    assert reloaded.disturbance == "none"


# Question versions.

_VERSIONED_QUESTION_UUID = "50000000-0000-0000-0000-000000000001"


def _write_versioned_form(
    repo_dir: Path, question_text: str = "Pick one?", correct_option: int | None = None
) -> None:
    correct = {correct_option: "    correct: true\n"}
    form_dir = repo_dir / "form"
    form_dir.mkdir(parents=True, exist_ok=True)
    (form_dir / "form.md").write_text(
        "---\ncontent_type: FORM\nstrategy: QUIZ\ntitle: Versioned\nquiz_show_incorrect: true\nquiz_pass_percentage: 70\n"
        "uuid: 50000000-0000-0000-0000-000000000002\n---\n"
    )
    (form_dir / "1. page.yaml").write_text(
        f"""---
content_type: FORM_PAGE
title: Page 1
uuid: 50000000-0000-0000-0000-000000000003
---
question: {question_text}
type: multiple_choice
required: true
slug: pick_one
options:
  - text: Option 1
    value: opt1
    uuid: 50000000-0000-0000-0000-000000000004
{correct.get(1, "")}  - text: Option 2
    value: opt2
    uuid: 50000000-0000-0000-0000-000000000005
{correct.get(2, "")}uuid: {_VERSIONED_QUESTION_UUID}
"""
    )


@pytest.fixture
def versioned_form_repo(tmp_path: Path) -> Path:
    repo_dir = tmp_path / "versioned_repo"
    init_repo(repo_dir)
    _write_versioned_form(repo_dir)
    return repo_dir


@pytest.mark.django_db
def test_command_run_stores_the_source_commit_on_version_one(
    site, mock_site_context, versioned_form_repo
):
    sha = commit_all(versioned_form_repo)

    _save_from_repo(versioned_form_repo, site)

    version = FormQuestionVersion.unfiltered.get(question_id=_VERSIONED_QUESTION_UUID)
    assert (version.number, version.source_commit) == (1, sha)


@pytest.mark.django_db
def test_changed_question_gets_version_two_with_the_new_commit(
    site, mock_site_context, versioned_form_repo
):
    commit_all(versioned_form_repo)
    _save_from_repo(versioned_form_repo, site)
    _write_versioned_form(versioned_form_repo, "Pick another?")
    new_sha = commit_all(versioned_form_repo)

    _save_from_repo(versioned_form_repo, site)

    version = FormQuestionVersion.unfiltered.get(
        question_id=_VERSIONED_QUESTION_UUID, number=2
    )
    assert (version.question_text, version.source_commit) == ("Pick another?", new_sha)


@pytest.mark.django_db
def test_second_run_on_unchanged_content_reports_no_revisions(
    site, mock_site_context, versioned_form_repo, capsys
):
    commit_all(versioned_form_repo)
    _save_from_repo(versioned_form_repo, site)
    capsys.readouterr()

    _save_from_repo(versioned_form_repo, site)

    assert "0 new, 0 revised, 1 unchanged" in capsys.readouterr().out


@pytest.mark.django_db
def test_direct_save_stores_an_empty_source_commit(
    site, mock_site_context, versioned_form_repo
):
    save_content_to_db(versioned_form_repo, site.name)

    version = FormQuestionVersion.unfiltered.get(question_id=_VERSIONED_QUESTION_UUID)
    assert version.source_commit == ""


@pytest.mark.django_db
def test_run_that_raises_after_writing_questions_leaves_no_version(
    site, mock_site_context, versioned_form_repo, monkeypatch
):
    def fail(*args: object, **kwargs: object) -> None:
        raise RuntimeError("fails after the questions")

    monkeypatch.setattr(ContentSave.objects, "create", fail)

    with pytest.raises(RuntimeError, match="fails after the questions"):
        save_content_to_db(versioned_form_repo, site.name, source_commits=[])

    assert not FormQuestionVersion.unfiltered.exists()


@pytest.mark.django_db
def test_summary_and_revised_lines_print_as_specified(
    site, mock_site_context, versioned_form_repo, capsys
):
    commit_all(versioned_form_repo)
    _save_from_repo(versioned_form_repo, site)
    _write_versioned_form(versioned_form_repo, "Pick another?")
    commit_all(versioned_form_repo)
    capsys.readouterr()

    _save_from_repo(versioned_form_repo, site)

    lines = capsys.readouterr().out.splitlines()
    assert any(line.endswith("0 new, 1 revised, 0 unchanged") for line in lines)
    assert any(
        line.startswith("  ") and line.endswith("(pick_one): v1 → v2 (question)")
        for line in lines
    )


@pytest.mark.django_db
def test_moving_correct_to_another_option_clears_it_on_the_first(
    site, mock_site_context, versioned_form_repo
):
    _write_versioned_form(versioned_form_repo, correct_option=1)
    save_content_to_db(versioned_form_repo, site.name)
    _write_versioned_form(versioned_form_repo, correct_option=2)

    save_content_to_db(versioned_form_repo, site.name)

    version = FormQuestionVersion.unfiltered.get(
        question_id=_VERSIONED_QUESTION_UUID, number=2
    )
    assert [row.value for row in version.option_rows() if row.correct] == ["opt2"]


def _estimate_for(
    make_temp_file: Callable[[str, str], Path], site: Site, body: str
) -> int:
    temp_file = make_temp_file(
        ".md", f"---\ncontent_type: TOPIC\ntitle: Estimated topic\n---\n{body}\n"
    )
    (item,) = parse_single_file(temp_file)
    topic = cast(Topic, save_topic(item, site, temp_file.parent))
    return topic.estimated_learning_seconds


def _audio_tag_for(path: str) -> str:
    return f'<c-audio-clip src="{path}"></c-audio-clip>'


@pytest.mark.django_db
def test_four_hundred_words_estimate_as_one_hundred_twenty_seconds(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    assert _estimate_for(make_temp_file, mock_site_context, "word " * 400) == 120


@pytest.mark.django_db
def test_tags_and_their_attribute_text_are_not_counted_as_reading(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    body = (
        '<c-picture src="a.png" title="one two three four five six"></c-picture> '
        + "word " * 200
    )

    assert _estimate_for(make_temp_file, mock_site_context, body) == 60


@pytest.mark.django_db
def test_an_audio_tag_adds_its_files_duration_rounded_up(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    FileFactory(
        file_path="clip.mp3", file_type=File.FileType.AUDIO, duration_seconds=10.2
    )

    assert (
        _estimate_for(make_temp_file, mock_site_context, _audio_tag_for("clip.mp3"))
        == 11
    )


@pytest.mark.django_db
def test_an_unresolved_src_adds_nothing(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    assert (
        _estimate_for(make_temp_file, mock_site_context, _audio_tag_for("missing.mp3"))
        == 0
    )


@pytest.mark.django_db
def test_an_image_src_adds_nothing(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    FileFactory(
        file_path="pic.png", file_type=File.FileType.IMAGE, duration_seconds=30.0
    )

    assert (
        _estimate_for(make_temp_file, mock_site_context, _audio_tag_for("pic.png")) == 0
    )


@pytest.mark.django_db
def test_an_audio_file_with_no_duration_adds_nothing(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    FileFactory(
        file_path="clip.mp3", file_type=File.FileType.AUDIO, duration_seconds=None
    )

    assert (
        _estimate_for(make_temp_file, mock_site_context, _audio_tag_for("clip.mp3"))
        == 0
    )


@pytest.mark.django_db
def test_an_audio_file_on_another_site_adds_nothing(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    other_site = SiteFactory(name="other.example.com", domain="other.example.com")
    File.objects.create(
        site=other_site,
        file_path="clip.mp3",
        file_type=File.FileType.AUDIO,
        duration_seconds=30.0,
        original_filename="clip.mp3",
        mime_type="audio/mpeg",
        file=ContentFile(b"x", name="clip.mp3"),
    )

    assert (
        _estimate_for(make_temp_file, mock_site_context, _audio_tag_for("clip.mp3"))
        == 0
    )


@pytest.mark.django_db
def test_an_empty_topic_estimates_zero(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    assert _estimate_for(make_temp_file, mock_site_context, "") == 0


@pytest.mark.django_db
def test_resaving_after_the_text_changes_replaces_the_estimate(
    make_temp_file: Callable[[str, str], Path], mock_site_context: Site
) -> None:
    temp_file = make_temp_file(
        ".md", f"---\ncontent_type: TOPIC\ntitle: Changing\n---\n{'word ' * 400}\n"
    )
    (item,) = parse_single_file(temp_file)
    topic = cast(Topic, save_topic(item, mock_site_context, temp_file.parent))
    temp_file.write_text(
        f"---\ncontent_type: TOPIC\ntitle: Changing\nuuid: {topic.id}\n---\n"
        f"{'word ' * 200}\n"
    )
    (item,) = parse_single_file(temp_file)

    resaved = cast(Topic, save_topic(item, mock_site_context, temp_file.parent))

    assert resaved.estimated_learning_seconds == 60


def _write_course(repo_dir: Path, directory: str, front_matter: str) -> Path:
    course_file = repo_dir / directory / "course.md"
    course_file.parent.mkdir(parents=True, exist_ok=True)
    course_file.write_text(f"---\ncontent_type: COURSE\n{front_matter}---\n")
    return course_file


@pytest.mark.django_db
def test_a_course_front_matter_slug_survives_a_title_change(
    site, mock_site_context, tmp_path
):
    course_file = _write_course(tmp_path, "intro", "title: Intro\nslug: my-intro\n")
    save_content_to_db(tmp_path, site.name)
    course_uuid = _front_matter(course_file)["uuid"]

    _write_course(
        tmp_path,
        "intro",
        f"title: Intro, Revised\nslug: my-intro\nuuid: {course_uuid}\n",
    )
    save_content_to_db(tmp_path, site.name)

    course = Course.objects.get(site=site, id=course_uuid)
    assert course.title == "Intro, Revised"
    assert course.slug == "my-intro"


@pytest.mark.django_db
def test_a_course_slug_another_course_holds_is_refused(
    site, mock_site_context, tmp_path
):
    _write_course(tmp_path, "first", "title: First\nslug: taken\n")
    save_content_to_db(tmp_path, site.name)
    owner = Course.objects.get(site=site)
    _write_course(tmp_path, "second", "title: Second\nslug: taken\n")

    with pytest.raises(ContentValidationError) as exc_info:
        save_content_to_db(tmp_path, site.name)

    assert [p.code for p in exc_info.value.problems] == ["slug_taken"]
    assert "'taken'" in str(exc_info.value)
    assert str(owner.id) in str(exc_info.value)

    assert list(Course.objects.filter(site=site)) == [owner]


@pytest.mark.django_db
def test_an_existing_course_without_a_slug_keeps_its_slug_and_the_file_gains_it(
    site, mock_site_context, tmp_path, django_capture_on_commit_callbacks
):
    course = CourseFactory(site=site, title="Old title", slug="held-slug")
    course_file = _write_course(
        tmp_path, "intro", f"title: A New Title\nuuid: {course.id}\n"
    )

    with django_capture_on_commit_callbacks(execute=True):
        save_content_to_db(tmp_path, site.name)

    course.refresh_from_db()
    assert course.slug == "held-slug"
    assert _front_matter(course_file)["slug"] == "held-slug"


@pytest.mark.django_db
def test_a_new_course_without_a_slug_derives_one_and_the_file_gains_uuid_and_slug(
    site, mock_site_context, tmp_path, django_capture_on_commit_callbacks
):
    course_file = _write_course(tmp_path, "intro", "title: Brand New Course\n")

    with django_capture_on_commit_callbacks(execute=True):
        save_content_to_db(tmp_path, site.name)

    course = Course.objects.get(site=site)
    assert course.slug == "brand-new-course"
    front_matter = _front_matter(course_file)
    assert front_matter["slug"] == "brand-new-course"
    assert front_matter["uuid"] == str(course.id)


@pytest.mark.django_db
def test_without_generate_uuids_a_course_file_missing_its_slug_is_left_as_it_is(
    site, mock_site_context, tmp_path
):
    course = CourseFactory(site=site, title="Old title", slug="held-slug")
    course_file = _write_course(
        tmp_path, "intro", f"title: A New Title\nuuid: {course.id}\n"
    )
    before = course_file.read_text()

    save_content_to_db(tmp_path, site.name, generate_uuids=False)

    course.refresh_from_db()
    assert course.slug == "held-slug"
    assert course_file.read_text() == before


@pytest.mark.django_db
def test_a_derived_course_slug_steps_aside_for_one_a_later_file_writes(
    site, mock_site_context, tmp_path
):
    _write_course(tmp_path, "a-derived", "title: Safety Basics\n")
    _write_course(tmp_path, "b-written", "title: Other\nslug: safety-basics\n")

    save_content_to_db(tmp_path, site.name)

    assert Course.objects.get(site=site, title="Other").slug == "safety-basics"
    assert Course.objects.get(site=site, title="Safety Basics").slug == (
        "safety-basics-2"
    )


@pytest.mark.django_db
def test_a_derived_course_slug_steps_aside_for_one_a_later_source_writes(
    site, mock_site_context, tmp_path
):
    _write_course(tmp_path / "first", "derived", "title: Safety Basics\n")
    _write_course(tmp_path / "second", "written", "title: Other\nslug: safety-basics\n")

    save_content_to_db([tmp_path / "first", tmp_path / "second"], site.name)

    assert Course.objects.get(site=site, title="Other").slug == "safety-basics"
    assert Course.objects.get(site=site, title="Safety Basics").slug == (
        "safety-basics-2"
    )


@pytest.mark.django_db
def test_a_load_that_fails_writes_no_slug_into_a_course_file(
    site, mock_site_context, tmp_path, django_capture_on_commit_callbacks
):
    CourseFactory(site=site, slug="taken")
    derived_file = _write_course(tmp_path / "first", "derived", "title: Fresh Course\n")
    _write_course(tmp_path / "second", "written", "title: Clash\nslug: taken\n")

    with (
        django_capture_on_commit_callbacks(execute=True),
        pytest.raises(ContentValidationError) as exc_info,
    ):
        save_content_to_db([tmp_path / "first", tmp_path / "second"], site.name)

    assert [p.code for p in exc_info.value.problems] == ["slug_taken"]
    assert "slug" not in _front_matter(derived_file)


@pytest.mark.django_db
def test_a_course_title_with_no_ascii_letters_derives_a_slug_the_next_load_accepts(
    site, mock_site_context, tmp_path, django_capture_on_commit_callbacks
):
    course_file = _write_course(tmp_path, "intro", "title: Основы безопасности\n")

    with django_capture_on_commit_callbacks(execute=True):
        save_content_to_db(tmp_path, site.name)
    with django_capture_on_commit_callbacks(execute=True):
        save_content_to_db(tmp_path, site.name)

    course = Course.objects.get(site=site)
    assert course.slug == "course"
    assert _front_matter(course_file)["slug"] == "course"


@pytest.mark.django_db
def test_a_course_file_with_an_uppercase_uuid_loads_again_after_its_slug_is_written(
    site, mock_site_context, tmp_path, django_capture_on_commit_callbacks
):
    course_uuid = "4D833E14-C954-4879-80C3-D841528FA2DA"
    _write_course(tmp_path, "intro", f"title: Intro\nuuid: {course_uuid}\n")

    with django_capture_on_commit_callbacks(execute=True):
        save_content_to_db(tmp_path, site.name)
    save_content_to_db(tmp_path, site.name)

    assert Course.objects.get(site=site).slug == "intro"


def _owner_of(site: Site, row: Model) -> ContentRepo | None:
    ownership = ContentOwnership._base_manager.filter(
        site=site,
        content_type=DjangoContentType.objects.get_for_model(row),
        object_id=row.pk,
    ).first()
    return ownership.content_repo if ownership else None


def _write_loose_topic_source(root: Path, topic_uuid: str, title: str) -> Path:
    root.mkdir(exist_ok=True)
    _write_topic(root, "topic.md", title, topic_uuid)
    return root


def _save_as(
    site: Site, content_repo: ContentRepo | None, *paths: Path, **options: bool
) -> None:
    save_content_to_db(
        list(paths),
        site.name,
        retire_missing=True,
        allow_course_retire=True,
        content_repo=content_repo,
        **options,
    )


@pytest.mark.django_db
@pytest.mark.parametrize(("model", "lookup", "remove"), REMOVAL_CASES)
def test_save_as_a_content_repo_makes_it_the_owner_of_the_row_it_wrote(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    model: type[Model],
    lookup: dict[str, object],
    remove: Callable[[Path], None],
) -> None:
    content_repo = ContentRepoFactory()
    _write_source_with_one_of_each(tmp_path)

    _save_as(site, content_repo, tmp_path)

    assert _owner_of(site, model._base_manager.get(site=site, **lookup)) == content_repo


@pytest.mark.django_db
@pytest.mark.parametrize(("model", "lookup", "remove"), REMOVAL_CASES)
def test_save_as_a_content_repo_retires_a_row_of_its_own_that_left_its_tree(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    model: type[Model],
    lookup: dict[str, object],
    remove: Callable[[Path], None],
) -> None:
    content_repo = ContentRepoFactory()
    _write_source_with_one_of_each(tmp_path)
    _save_as(site, content_repo, tmp_path)
    remove(tmp_path)

    _save_as(site, content_repo, tmp_path)

    assert model._base_manager.get(site=site, **lookup).is_retired


@pytest.mark.django_db
@pytest.mark.parametrize("earlier_owner", ["another_repo", "no_repo"])
@pytest.mark.parametrize(("model", "lookup", "remove"), REMOVAL_CASES)
def test_save_as_a_content_repo_leaves_live_rows_it_does_not_own_alone(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    model: type[Model],
    lookup: dict[str, object],
    remove: Callable[[Path], None],
    earlier_owner: str,
) -> None:
    other_repo = ContentRepoFactory() if earlier_owner == "another_repo" else None
    everything = tmp_path / "everything"
    everything.mkdir()
    _write_source_with_one_of_each(everything)
    _save_as(site, other_repo, everything)
    unrelated = _write_loose_topic_source(
        tmp_path / "unrelated", _SECOND_TOPIC_UUID, "Unrelated"
    )

    _save_as(site, ContentRepoFactory(), unrelated)

    assert model._base_manager.get(site=site, **lookup).retired_at is None


@pytest.mark.django_db
def test_two_content_repos_saved_in_turn_keep_each_others_rows_live(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    first_repo, second_repo = ContentRepoFactory(), ContentRepoFactory()
    first = _write_loose_topic_source(tmp_path / "first", TOPIC_UUID, "First")
    second = _write_loose_topic_source(
        tmp_path / "second", _SECOND_TOPIC_UUID, "Second"
    )

    _save_as(site, first_repo, first)
    _save_as(site, second_repo, second)
    _save_as(site, first_repo, first)
    _save_as(site, second_repo, second)

    assert Topic._base_manager.filter(retired_at__isnull=True).count() == 2


@pytest.mark.django_db
def test_save_as_a_content_repo_takes_over_a_row_that_had_no_owner(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    content_repo = ContentRepoFactory()
    source = _write_loose_topic_source(tmp_path / "source", TOPIC_UUID, "Topic")
    _save_as(site, None, source)

    _save_as(site, content_repo, source)

    assert _owner_of(site, Topic._base_manager.get(pk=TOPIC_UUID)) == content_repo


@pytest.mark.django_db
def test_saving_the_same_source_as_the_same_repo_twice_leaves_one_ownership_per_row(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    content_repo = ContentRepoFactory()
    source = tmp_path / "source"
    source.mkdir()
    _write_source_with_one_of_each(source)

    _save_as(site, content_repo, source)
    first_count = ContentOwnership._base_manager.filter(site=site).count()
    _save_as(site, content_repo, source)

    assert ContentOwnership._base_manager.filter(site=site).count() == first_count


@pytest.mark.django_db
def test_whole_site_save_after_a_repo_save_keeps_owners_and_retires_site_wide(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    content_repo = ContentRepoFactory()
    source = tmp_path / "source"
    source.mkdir()
    _write_topic(source, "one.md", "One", TOPIC_UUID)
    _write_topic(source, "two.md", "Two", _SECOND_TOPIC_UUID)
    _save_as(site, content_repo, source)
    (source / "two.md").unlink()

    save_content_to_db(
        source,
        site.name,
        retire_missing=True,
        source_commits=[SourceCommit(path=source, repo_path="", commit="abc")],
    )

    assert (
        _owner_of(site, Topic._base_manager.get(pk=TOPIC_UUID)),
        Topic._base_manager.get(pk=_SECOND_TOPIC_UUID).is_retired,
        ContentSave.objects.get().content_repo,
    ) == (content_repo, True, None)


@pytest.mark.django_db
def test_save_as_a_content_repo_that_fails_after_the_claim_leaves_no_ownership(
    site: Site, mock_site_context: Site, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _write_loose_topic_source(tmp_path / "source", TOPIC_UUID, "Topic")
    monkeypatch.setattr(
        ContentSaveSource.objects,
        "bulk_create",
        Mock(side_effect=RuntimeError("storage went away")),
    )

    with pytest.raises(RuntimeError, match="storage went away"):
        save_content_to_db(
            source,
            site.name,
            retire_missing=True,
            content_repo=ContentRepoFactory(),
            source_commits=[SourceCommit(path=source, repo_path="", commit="abc")],
        )

    assert ContentOwnership._base_manager.count() == 0


@pytest.mark.django_db
def test_save_as_a_content_repo_of_another_site_is_refused(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    other_site = SiteFactory(name="Other site")
    foreign_repo = ContentRepoFactory(site=other_site, name="Foreign repo")
    source = _write_loose_topic_source(tmp_path / "source", TOPIC_UUID, "Topic")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_as(site, foreign_repo, source)

    assert exc_info.value.code == "foreign_content_repo"
    assert "Foreign repo" in str(exc_info.value)
    assert (site.name in str(exc_info.value), Topic._base_manager.count()) == (True, 0)


@pytest.mark.django_db
def test_command_refuses_an_unknown_content_repo_and_lists_the_sites_repos(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    ContentRepoFactory(name="Zebra")
    ContentRepoFactory(name="Algebra")
    source = _commit_tree(tmp_path / "source", {"t.md": _topic_text("T", TOPIC_UUID)})

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repos(site, source, content_repo=ContentRepo(name="Missing"))

    assert exc_info.value.code == "unknown_content_repo"
    message = str(exc_info.value)
    assert (
        "Missing" in message,
        message.index("Algebra") < message.index("Zebra"),
    ) == (True, True)


@pytest.mark.django_db
def test_command_refuses_a_content_repo_named_only_on_another_site_without_listing_it(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    ContentRepoFactory(site=SiteFactory(name="Other site"), name="Elsewhere")
    source = _commit_tree(tmp_path / "source", {"t.md": _topic_text("T", TOPIC_UUID)})

    with pytest.raises(SaveRefusal) as exc_info:
        _save_from_repos(site, source, content_repo=ContentRepo(name="Elsewhere"))

    assert exc_info.value.code == "unknown_content_repo"
    assert str(exc_info.value).count("Elsewhere") == 1


@pytest.mark.django_db
def test_command_gives_every_row_of_two_source_paths_the_one_owner(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    content_repo = ContentRepoFactory()
    first = _commit_tree(tmp_path / "first", {"a.md": _topic_text("A", TOPIC_UUID)})
    second = _commit_tree(
        tmp_path / "second", {"b.md": _topic_text("B", _SECOND_TOPIC_UUID)}
    )

    _save_from_repos(site, first, second, content_repo=content_repo)

    assert {_owner_of(site, topic) for topic in Topic._base_manager.all()} == {
        content_repo
    }


@pytest.mark.django_db
def test_command_records_the_content_repo_on_the_content_save(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    content_repo = ContentRepoFactory()
    source = _commit_tree(tmp_path / "source", {"t.md": _topic_text("T", TOPIC_UUID)})

    _save_from_repos(site, source, content_repo=content_repo)

    assert ContentSave.objects.get().content_repo == content_repo


@pytest.mark.django_db
def test_command_output_does_not_contain_the_content_repos_token(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    content_repo = ContentRepoFactory(token="s3cret-token")
    source = _commit_tree(tmp_path / "source", {"t.md": _topic_text("T", TOPIC_UUID)})

    _save_from_repos(site, source, content_repo=content_repo)

    captured = capsys.readouterr()
    assert "s3cret-token" not in captured.out + captured.err


def _write_image_source(root: Path, content: bytes) -> Path:
    (root / "images").mkdir(parents=True)
    (root / "images" / "a.png").write_bytes(content)
    return root


@pytest.mark.django_db
@pytest.mark.parametrize(("model", "lookup", "remove"), REMOVAL_CASES)
def test_save_as_a_content_repo_refuses_a_live_row_another_repo_owns(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    model: type[Model],
    lookup: dict[str, object],
    remove: Callable[[Path], None],
) -> None:
    repo_a = ContentRepoFactory(name="Repo A")
    _write_source_with_one_of_each(tmp_path)
    _save_as(site, repo_a, tmp_path)
    row = model._base_manager.get(site=site, **lookup)

    with pytest.raises(SaveRefusal) as exc_info:
        _save_as(site, ContentRepoFactory(name="Repo B"), tmp_path)

    assert exc_info.value.code == "foreign_owned_rows"
    message = str(exc_info.value)
    named = row.file_path if isinstance(row, File) else str(row.pk)
    assert (named in message, "Repo A" in message) == (True, True)


@pytest.mark.django_db
def test_save_as_a_content_repo_refuses_a_foreign_row_before_writing_anything(
    site: Site, mock_site_context: Site, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo_a = ContentRepoFactory()
    first = _write_loose_topic_source(tmp_path / "first", TOPIC_UUID, "First")
    _save_as(site, repo_a, first)
    second = _write_loose_topic_source(tmp_path / "second", TOPIC_UUID, "First")
    _write_topic(second, "new.md", "New", _SECOND_TOPIC_UUID)
    ownership_before = list(
        ContentOwnership._base_manager.values_list("object_id", "content_repo_id")
    )
    sent: list[Path] = []
    monkeypatch.setattr(
        "freedom_ls.content_engine.management.commands.content_save.save_file_to_db",
        lambda file_path, *args: sent.append(file_path),
    )

    with pytest.raises(SaveRefusal) as exc_info:
        _save_as(site, ContentRepoFactory(), second)

    assert exc_info.value.code == "foreign_owned_rows"
    assert (
        Topic._base_manager.filter(pk=_SECOND_TOPIC_UUID).count(),
        sent,
        list(
            ContentOwnership._base_manager.values_list("object_id", "content_repo_id")
        ),
    ) == (0, [], ownership_before)


@pytest.mark.django_db
def test_save_as_a_content_repo_refuses_a_file_another_repo_owns_and_keeps_its_bytes(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    repo_a = ContentRepoFactory(name="Repo A")
    _save_as(site, repo_a, _write_image_source(tmp_path / "a", b"bytes of a"))
    stored = File._base_manager.get(site=site, file_path="images/a.png")
    name, data = stored.file.name, stored.file.read()

    with pytest.raises(SaveRefusal) as exc_info:
        _save_as(
            site,
            ContentRepoFactory(),
            _write_image_source(tmp_path / "b", b"bytes of b"),
        )

    assert exc_info.value.code == "foreign_owned_rows"
    assert "images/a.png" in str(exc_info.value)
    after = File._base_manager.get(site=site, file_path="images/a.png")
    assert ("Repo A" in str(exc_info.value), after.file.name, after.file.read()) == (
        True,
        name,
        data,
    )


@pytest.mark.django_db
def test_save_as_a_content_repo_matches_an_upper_case_uuid_to_the_owned_row(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    first = _write_loose_topic_source(tmp_path / "first", TOPIC_UUID, "First")
    _save_as(site, ContentRepoFactory(name="Repo A"), first)
    second = _write_loose_topic_source(tmp_path / "second", TOPIC_UUID.upper(), "First")

    with pytest.raises(SaveRefusal) as exc_info:
        _save_as(site, ContentRepoFactory(), second)

    assert exc_info.value.code == "foreign_owned_rows"
    assert "Repo A" in str(exc_info.value)


@pytest.mark.django_db
def test_a_row_retired_by_one_repo_is_live_and_owned_by_the_repo_that_saves_it(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    repo_a, repo_b = ContentRepoFactory(), ContentRepoFactory()
    source = _write_loose_topic_source(tmp_path / "source", TOPIC_UUID, "Topic")
    other = _write_loose_topic_source(tmp_path / "other", _SECOND_TOPIC_UUID, "Other")
    _save_as(site, repo_a, source)
    _save_as(site, repo_a, other)
    assert Topic._base_manager.get(pk=TOPIC_UUID).is_retired

    _save_as(site, repo_b, source)

    topic = Topic._base_manager.get(pk=TOPIC_UUID)
    assert (topic.retired_at, _owner_of(site, topic)) == (None, repo_b)


def _save_guarded_as(
    site: Site, content_repo: ContentRepo | None, source: Path, **options: bool
) -> None:
    save_content_to_db(
        source, site.name, retire_missing=True, content_repo=content_repo, **options
    )


@pytest.mark.django_db
def test_course_retire_guard_refuses_a_missing_course_the_repo_owns(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    content_repo = ContentRepoFactory()
    _write_source_with_one_of_each(tmp_path)
    _save_guarded_as(site, content_repo, tmp_path)
    _remove_path("solo")(tmp_path)

    with pytest.raises(SaveRefusal) as exc_info:
        _save_guarded_as(site, content_repo, tmp_path)

    assert exc_info.value.code == "course_retire"
    assert Course._base_manager.get(pk=SOLO_COURSE_UUID).retired_at is None


@pytest.mark.django_db
@pytest.mark.parametrize("earlier_owner", ["another_repo", "no_repo"])
def test_course_retire_guard_ignores_a_course_the_repo_does_not_own(
    site: Site, mock_site_context: Site, tmp_path: Path, earlier_owner: str
) -> None:
    other_repo = ContentRepoFactory() if earlier_owner == "another_repo" else None
    everything = tmp_path / "everything"
    everything.mkdir()
    _write_source_with_one_of_each(everything)
    _save_guarded_as(site, other_repo, everything)
    unrelated = _write_loose_topic_source(
        tmp_path / "unrelated", _SECOND_TOPIC_UUID, "Unrelated"
    )

    _save_guarded_as(site, ContentRepoFactory(), unrelated)

    assert Course._base_manager.get(pk=SOLO_COURSE_UUID).retired_at is None


@pytest.mark.django_db
def test_allow_course_retire_lets_a_repo_retire_a_course_it_owns(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    content_repo = ContentRepoFactory()
    _write_source_with_one_of_each(tmp_path)
    _save_guarded_as(site, content_repo, tmp_path)
    _remove_path("solo")(tmp_path)

    _save_guarded_as(site, content_repo, tmp_path, allow_course_retire=True)

    assert Course._base_manager.get(pk=SOLO_COURSE_UUID).is_retired


@pytest.mark.django_db
def test_whole_site_save_is_not_refused_for_rows_a_repo_owns(
    site: Site, mock_site_context: Site, tmp_path: Path
) -> None:
    _write_source_with_one_of_each(tmp_path)
    _save_as(site, ContentRepoFactory(), tmp_path)

    _save_as(site, None, tmp_path)

    assert Topic._base_manager.get(pk=LOOSE_TOPIC_UUID).retired_at is None


@pytest.mark.django_db
def test_save_committed_content_saves_a_committed_repo_as_its_content_repo(
    site: Site, mock_site_context: Site, committed_content_repo: Path
) -> None:
    # Arrange
    content_repo = ContentRepoFactory()
    # Act
    save_committed_content(
        [str(committed_content_repo)],
        site,
        generate_uuids=False,
        allow_course_retire=False,
        content_repo=content_repo,
    )
    # Assert
    assert [t.pk for t in content_repo.live_rows(Topic)] == [uuid.UUID(TOPIC_UUID)]


@pytest.mark.django_db
def test_save_content_to_db_accepts_a_site_as_well_as_its_name(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
) -> None:
    # Arrange
    _write_article(
        tmp_path,
        "topic.md",
        f"content_type: TOPIC\ntitle: A Topic\nuuid: {TOPIC_UUID}\n",
    )
    # Act
    by_site = save_content_to_db(tmp_path, site)
    by_name = save_content_to_db(tmp_path, site.name)
    # Assert
    assert (by_site.created, by_name.created, by_name.updated) == (1, 0, 1)
    assert Topic.objects.filter(title="A Topic").count() == 1


NEW_TOPIC_UUID = "30000000-0000-0000-0000-0000000000a1"


@pytest.mark.django_db
def test_save_run_reports_each_row_once_as_created_updated_retired_or_unretired(
    site: Site,
    mock_site_context: Site,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Arrange
    # MEDIA_ROOT is tmp_path, so the source sits in a folder of its own.
    source = tmp_path / "source"
    source.mkdir()
    _write_source_with_one_of_each(source)
    first = save_content_to_db(source, site.name, retire_missing=True)
    _remove_path("loose_topic.md")(source)
    save_content_to_db(source, site.name, retire_missing=True)
    _write_topic(source, "loose_topic.md", "Loose topic", LOOSE_TOPIC_UUID)
    _write_topic(source, "new_topic.md", "New topic", NEW_TOPIC_UUID)
    _remove_path("loose_activity.md")(source)
    capsys.readouterr()
    # Act
    counts = save_content_to_db(source, site.name, retire_missing=True)
    # Assert
    everything_at_first = first.created
    assert counts == SaveCounts(
        created=1,
        updated=everything_at_first - 2,
        retired=1,
        unretired=1,
    )
    assert _retirement_counts(capsys.readouterr().out) == [
        "Retired: 1 (Activity 1)",
        "Un-retired: 1 (Topic 1)",
    ]


@pytest.mark.django_db(transaction=True)
def test_a_save_waits_while_another_save_on_the_site_holds_the_lock(
    site, mock_site_context
) -> None:
    # Arrange
    lock_held = threading.Event()
    release = threading.Event()
    finished = threading.Event()

    def hold_the_lock() -> None:
        try:
            with transaction.atomic():
                ContentSaveLock.objects.bulk_create(
                    [ContentSaveLock(site=site)], ignore_conflicts=True
                )
                ContentSaveLock.objects.select_for_update().get(site=site)
                lock_held.set()
                release.wait(timeout=10)
        finally:
            connection.close()

    def second_save() -> None:
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                save_content_to_db(Path(tmpdir), site.name)
            finished.set()
        finally:
            connection.close()

    holder = threading.Thread(target=hold_the_lock)
    holder.start()
    assert lock_held.wait(timeout=10)
    saver = threading.Thread(target=second_save)
    # Act
    saver.start()
    finished_while_held = finished.wait(timeout=1)
    release.set()
    holder.join(timeout=10)
    saver.join(timeout=10)
    # Assert
    assert not finished_while_held
    assert finished.is_set()


@pytest.mark.django_db
def test_a_save_that_fails_after_writing_a_changed_image_leaves_the_old_bytes_and_no_new_object(
    site: Site,
    mock_site_context: object,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = FileSystemStorage(location=str(tmp_path / "media"))
    monkeypatch.setattr(File._meta.get_field("file"), "storage", storage)
    source = tmp_path / "src"
    source.mkdir()
    (source / "pic.png").write_bytes(png_bytes(20, 20))
    save_content_to_db(source, site.name)
    recorded = File.objects.get(file_path="pic.png").file.name
    with storage.open(recorded) as stored:
        old_bytes = stored.read()
    objects_before = sorted(storage.listdir("content_engine")[1])

    (source / "pic.png").write_bytes(png_bytes(30, 30))
    real_write_source = content_save_module._write_source

    def write_then_fail(*args: object, **kwargs: object) -> object:
        real_write_source(*args, **kwargs)
        raise RuntimeError("storage fell over")

    monkeypatch.setattr(content_save_module, "_write_source", write_then_fail)
    with pytest.raises(RuntimeError, match="storage fell over"):
        save_content_to_db(source, site.name)

    assert sorted(storage.listdir("content_engine")[1]) == objects_before
    with storage.open(recorded) as stored:
        assert stored.read() == old_bytes


@pytest.mark.django_db
def test_an_unreachable_storage_during_cleanup_does_not_hide_why_the_save_failed(
    site: Site,
    mock_site_context: object,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = FileSystemStorage(location=str(tmp_path / "media"))
    monkeypatch.setattr(File._meta.get_field("file"), "storage", storage)
    source = tmp_path / "src"
    source.mkdir()
    (source / "pic.png").write_bytes(png_bytes(20, 20))
    real_write_source = content_save_module._write_source

    def write_then_fail(*args: object, **kwargs: object) -> object:
        real_write_source(*args, **kwargs)
        raise ValueError("two topics share a slug")

    def unreachable(name: str) -> None:
        raise EndpointConnectionError(endpoint_url="https://s3.example.com")

    monkeypatch.setattr(content_save_module, "_write_source", write_then_fail)
    monkeypatch.setattr(storage, "delete", unreachable)

    with pytest.raises(ValueError, match="two topics share a slug"):
        save_content_to_db(source, site.name)


@pytest.mark.django_db(transaction=True)
def test_an_error_after_the_save_committed_keeps_the_media_it_stored(
    site: Site,
    mock_site_context: object,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = FileSystemStorage(location=str(tmp_path / "media"))
    monkeypatch.setattr(File._meta.get_field("file"), "storage", storage)
    source = tmp_path / "src"
    source.mkdir()
    (source / "pic.png").write_bytes(png_bytes(20, 20))
    real_write_source = content_save_module._write_source

    def refuse_write() -> None:
        raise PermissionError("the course file is read-only")

    def write_then_register_a_failing_callback(
        *args: object, **kwargs: object
    ) -> object:
        result = real_write_source(*args, **kwargs)
        transaction.on_commit(refuse_write)
        return result

    monkeypatch.setattr(
        content_save_module, "_write_source", write_then_register_a_failing_callback
    )

    with pytest.raises(PermissionError):
        save_content_to_db(source, site.name)

    assert storage.exists(File.objects.get(file_path="pic.png").file.name)
