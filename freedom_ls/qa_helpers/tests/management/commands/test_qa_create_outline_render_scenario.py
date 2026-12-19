"""The outline render seed deletes data: only the topic rows of the record it resets.

qa_helpers is otherwise untested developer tooling. This seed is the exception
because each re-run deletes its learners' TopicProgress rows; a wrong lookup
would delete someone else's.
"""

from __future__ import annotations

from typing import cast

import pytest

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from django.contrib.sites.models import Site
from django.core.management import call_command
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CourseCategory,
    Topic,
)
from freedom_ls.deadlines.models import CoursePause
from freedom_ls.learner_progress.factories import (
    CourseProgressFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.qa_helpers.management.commands.qa_create_outline_render_scenario import (
    reset_record,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    TEST_DATA_PATTERN,
    identities_that_read_as_test_data,
)

pytestmark = [pytest.mark.fls_internal, pytest.mark.dev_tooling]


@pytest.mark.django_db
def test_reset_record_clears_only_its_own_progress(mock_site_context) -> None:
    now = timezone.now()
    record = cast(
        CourseProgress,
        CourseProgressFactory(
            site=mock_site_context,
            progress_percentage=40,
            started_at=now,
            last_accessed_time=now,
        ),
    )
    bystander = cast(CourseProgress, CourseProgressFactory(site=mock_site_context))
    TopicProgressFactory(site=mock_site_context, course_progress=record)
    kept = TopicProgressFactory(site=mock_site_context, course_progress=bystander)

    reset_record(record)

    assert not TopicProgress._base_manager.filter(course_progress=record).exists()
    assert TopicProgress._base_manager.filter(pk=kept.pk).exists()
    assert record.progress_percentage == 0
    assert record.started_at is None
    assert record.last_accessed_time is None
    assert record.last_accessed_item is None


OUTLINE_EMAIL = "thandiwe.mokoena@yourbrand.test"
PAUSED_EMAIL = "hendrik.pretorius@yourbrand.test"


@pytest.fixture
def seed_site(mock_site_context: Site) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site


@pytest.mark.django_db
def test_the_courses_categories_and_learners_carry_workplace_names(
    seed_site: Site,
) -> None:
    call_command("qa_create_outline_render_scenario")

    assert dict(Course.objects.values_list("slug", "title")) == {
        "warehouse-safety-essentials": "Warehouse Safety Essentials",
        "compliance-refresher": "Compliance Refresher",
        "partner-onboarding": "Partner Onboarding",
    }
    assert set(CourseCategory.objects.values_list("slug", flat=True)) == {
        "regulated-training",
        "partner-programmes",
    }
    assert set(User.objects.values_list("email", flat=True)) == {
        OUTLINE_EMAIL,
        PAUSED_EMAIL,
    }


@pytest.mark.django_db
def test_a_rerun_adds_no_users_courses_categories_or_topics(seed_site: Site) -> None:
    call_command("qa_create_outline_render_scenario")
    counts = (
        User.objects.count(),
        Course.objects.count(),
        CourseCategory.objects.count(),
        Topic.objects.count(),
        ContentCollectionItem.objects.count(),
    )

    call_command("qa_create_outline_render_scenario")

    assert counts == (
        User.objects.count(),
        Course.objects.count(),
        CourseCategory.objects.count(),
        Topic.objects.count(),
        ContentCollectionItem.objects.count(),
    )


@pytest.mark.django_db
def test_nothing_the_seed_built_reads_as_test_data(seed_site: Site) -> None:
    call_command("qa_create_outline_render_scenario")

    assert (
        identities_that_read_as_test_data(
            User.objects.all(),
            courses=Course.objects.all(),
            topics=Topic.objects.all(),
        )
        == []
    )
    assert not [
        title
        for title in CourseCategory.objects.values_list("title", flat=True)
        if TEST_DATA_PATTERN.search(title)
    ]
    assert not CoursePause.objects.filter(reason__contains="QA").exists()
