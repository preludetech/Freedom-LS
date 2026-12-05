"""The shipped minimum-learning-time demo course loads with every rule in place.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
"""

from __future__ import annotations

import pytest

from django.contrib.sites.models import Site

from freedom_ls.content_engine.models import (
    Course,
    CoursePart,
    File,
    Topic,
)
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_progress.learning_time import (
    is_recording_course,
    part_minimum_seconds,
    quiz_minimum_seconds,
    topic_minimum_seconds,
)

pytestmark = pytest.mark.fls_internal

COURSE_TITLE = "Functionality Demo - minimum learning time"


def _topic(title: str, site: Site) -> Topic:
    topic: Topic = Topic.objects.get(title=title, site=site)
    return topic


def _part(title: str, site: Site) -> CoursePart:
    part: CoursePart = CoursePart.objects.get(title=title, site=site)
    return part


@pytest.mark.django_db
def test_demo_course_loads_with_each_rule_in_its_column(
    site: Site,
    loaded_demo_content: Site,
    mock_site_context: object,
) -> None:
    explicit = _topic("Explicit minimum", site)
    estimated = _topic("Estimated minimum", site)
    first = _topic("First", site)
    part_with_total = _part("Part with a total", site)
    part_ending_in_quiz = _part("Part ending in a quiz", site)
    quiz = Form.objects.get(title="Quiz", site=site)

    assert Course.objects.filter(title=COURSE_TITLE, site=site).exists()
    assert (explicit.minimum_learning_minutes, explicit.minimum_learning_estimated) == (
        1,
        False,
    )
    assert (
        estimated.minimum_learning_minutes,
        estimated.minimum_learning_estimated,
    ) == (
        None,
        True,
    )
    assert (first.minimum_learning_minutes, first.minimum_learning_estimated) == (
        None,
        False,
    )
    assert part_with_total.minimum_learning_minutes == 2
    assert part_with_total.minimum_learning_estimated is False
    assert part_ending_in_quiz.minimum_learning_minutes is None
    assert part_ending_in_quiz.minimum_learning_estimated is True
    assert quiz.minimum_course_learning_minutes == 4


@pytest.mark.django_db
def test_estimated_topic_outlasts_its_audio_clip(
    site: Site,
    loaded_demo_content: Site,
    mock_site_context: object,
) -> None:
    estimated = _topic("Estimated minimum", site)
    clip = File.objects.get(
        site=site,
        file_path__endswith="02. estimated-minimum/romeo.mp3",
        file_type=File.FileType.AUDIO,
    )

    assert clip.duration_seconds is not None
    assert estimated.estimated_learning_seconds > clip.duration_seconds


@pytest.mark.django_db
def test_demo_course_records_learning_time_and_resolves_each_minimum(
    site: Site,
    loaded_demo_content: Site,
    mock_site_context: object,
) -> None:
    course = Course.objects.get(title=COURSE_TITLE, site=site)
    read = _topic("Read", site)

    assert is_recording_course(course)
    assert topic_minimum_seconds(_topic("Explicit minimum", site)) == 60
    assert topic_minimum_seconds(_topic("First", site)) is None
    assert part_minimum_seconds(course, _part("Part with a total", site)) == 120
    assert read.estimated_learning_seconds > 0
    assert (
        part_minimum_seconds(course, _part("Part ending in a quiz", site))
        == read.estimated_learning_seconds
    )
    assert quiz_minimum_seconds(Form.objects.get(title="Quiz", site=site)) == 240


@pytest.mark.django_db
def test_demo_course_intro_says_learning_time_counts_only_while_active(
    site: Site,
    loaded_demo_content: Site,
    mock_site_context: object,
) -> None:
    """The intro used to claim the clock never stops for inactivity.

    Learning time stops counting once the learner has been idle, so the intro
    must say it only counts while they are active on the page.
    """
    course = Course.objects.get(title=COURSE_TITLE, site=site)
    content = " ".join(course.content.split()).lower()

    assert "never stops" not in content
    assert "only counts while you're active on the page" in content


@pytest.mark.django_db
def test_read_topic_sets_no_minimum_of_its_own(
    site: Site,
    loaded_demo_content: Site,
    mock_site_context: object,
) -> None:
    """Read used to set its own estimated minimum, so it gated its own Next.

    Only its part sets a minimum; Read's estimate feeds that part total, which
    is checked when the quiz starts.
    """
    course = Course.objects.get(title=COURSE_TITLE, site=site)
    read = _topic("Read", site)

    assert read.minimum_learning_estimated is False
    assert read.minimum_learning_minutes is None
    assert topic_minimum_seconds(read) is None
    assert (
        part_minimum_seconds(course, _part("Part ending in a quiz", site))
        == read.estimated_learning_seconds
    )
