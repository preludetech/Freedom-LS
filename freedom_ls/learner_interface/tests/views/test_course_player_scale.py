"""A player step costs the same on a long course as on a short one."""

from __future__ import annotations

import pytest

from django.http import HttpResponse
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
# A boosted step renders the whole page, so its size includes the host project's own
# header and footer. This absolute cap fits FLS's shell only.
STEP_MAX_BYTES = 60 * 1024
# How much larger a step from a 20-part course may be than one from a one-part course.
# The outline sends only the rows a step changes, so the two differ by little more than
# their titles.
STEP_SIZE_GROWTH_BYTES = 2 * 1024

SHORT_COURSE = (1, 5)
LONG_COURSE = (20, 15)


def _course_of(parts: int, topics_per_part: int) -> Course:
    course: Course = CourseFactory()
    for part_number in range(parts):
        part = CoursePartFactory()
        course.items.create(child=part, order=part_number)
        for order in range(topics_per_part):
            part.items.create(child=TopicFactory(), order=order)
    return course


def _item_url(slug: str, index: int) -> str:
    return reverse(
        "learner_interface:view_course_item",
        kwargs={"course_slug": slug, "index": index},
    )


def _step_client(
    parts: int, topics_per_part: int
) -> tuple[Client, dict[str, str], str]:
    """A learner who has finished item 1, and the headers of a boosted step to item 2."""
    course = _course_of(parts, topics_per_part)
    user = UserFactory()
    LearnerCourseRegistrationFactory(learner__user=user, course=course)
    client = Client()
    client.force_login(user)
    client.get(_item_url(course.slug, 1))
    record = course_progress_for(user, course)
    assert record is not None
    TopicProgress.objects.filter(course_progress=record).update(
        complete_time=timezone.now()
    )
    headers = {
        "HX-Request": "true",
        "HX-Current-URL": "http://testserver" + _item_url(course.slug, 1),
        PLAYER_STATE_HEADER: player_state(course, record, OutlineMode.FULL),
    }
    return client, headers, _item_url(course.slug, 2)


def _step(parts: int, topics_per_part: int) -> HttpResponse:
    client, headers, url = _step_client(parts, topics_per_part)
    response: HttpResponse = client.get(url, headers=headers)
    assert response.status_code == 200
    return response


@pytest.mark.django_db
@pytest.mark.parametrize(("parts", "topics_per_part"), [SHORT_COURSE, LONG_COURSE])
def test_a_partial_step_stays_within_the_same_queries_on_any_course(
    mock_site_context, django_assert_max_num_queries, parts: int, topics_per_part: int
) -> None:
    client, headers, url = _step_client(parts, topics_per_part)

    with django_assert_max_num_queries(STEP_QUERY_BUDGET):
        response = client.get(url, headers=headers)

    assert response.status_code == 200


@pytest.mark.django_db
def test_a_partial_step_on_a_long_course_is_no_larger_than_on_a_short_one(
    mock_site_context,
) -> None:
    short = _step(*SHORT_COURSE)
    long = _step(*LONG_COURSE)

    assert len(long.content) - len(short.content) <= STEP_SIZE_GROWTH_BYTES


@pytest.mark.fls_internal
@pytest.mark.django_db
@pytest.mark.parametrize(("parts", "topics_per_part"), [SHORT_COURSE, LONG_COURSE])
def test_a_partial_step_stays_within_the_byte_budget_in_fls(
    mock_site_context, parts: int, topics_per_part: int
) -> None:
    response = _step(parts, topics_per_part)

    assert len(response.content) <= STEP_MAX_BYTES
