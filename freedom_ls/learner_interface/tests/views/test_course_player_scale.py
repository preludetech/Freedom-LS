"""A player step costs the same on a long course as on a short one."""

from __future__ import annotations

import pytest

from django.test import Client
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import (
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.learner_interface.player_state import (
    PLAYER_STATE_HEADER,
    player_state,
)
from freedom_ls.learner_interface.utils import OutlineMode
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.learner_progress.models import TopicProgress
from freedom_ls.learner_progress.queries import course_progress_for

# The same bound for every course size, set at the player page's first-visit budget: a
# step from a 20-part course costs what one from a one-part course does, so a query per
# part or per item would break it.
STEP_QUERY_BUDGET = 63
STEP_MAX_BYTES = 60 * 1024


def _course_of(parts: int, topics_per_part: int) -> Course:
    course: Course = CourseFactory()
    for part_number in range(parts):
        part = CoursePartFactory()
        course.items.create(child=part, order=part_number)
        for order in range(topics_per_part):
            part.items.create(child=TopicFactory(), order=order)
    return course


@pytest.mark.django_db
@pytest.mark.parametrize(("parts", "topics_per_part"), [(1, 5), (20, 15)])
def test_a_partial_step_stays_within_the_same_queries_and_size_on_any_course(
    mock_site_context, django_assert_max_num_queries, parts: int, topics_per_part: int
) -> None:
    course = _course_of(parts, topics_per_part)
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    client = Client()
    client.force_login(user)
    slug = course.slug
    client.get(
        reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": slug, "index": 1},
        )
    )
    record = course_progress_for(user, course)
    assert record is not None
    TopicProgress.objects.filter(course_progress=record).update(
        complete_time=timezone.now()
    )
    headers = {
        "HX-Request": "true",
        "HX-Current-URL": "http://testserver"
        + reverse(
            "learner_interface:view_course_item",
            kwargs={"course_slug": slug, "index": 1},
        ),
        PLAYER_STATE_HEADER: player_state(course, record, OutlineMode.FULL),
    }

    with django_assert_max_num_queries(STEP_QUERY_BUDGET):
        response = client.get(
            reverse(
                "learner_interface:view_course_item",
                kwargs={"course_slug": slug, "index": 2},
            ),
            headers=headers,
        )

    assert response.status_code == 200
    assert len(response.content) <= STEP_MAX_BYTES
