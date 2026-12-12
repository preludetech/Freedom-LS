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

from django.utils import timezone

from freedom_ls.learner_progress.factories import (
    CourseProgressFactory,
    TopicProgressFactory,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.qa_helpers.management.commands.qa_create_outline_render_scenario import (
    reset_record,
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
